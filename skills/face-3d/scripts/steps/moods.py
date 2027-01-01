"""moods: how this face moves. 53 personal shapes; every filmed mood followed in its own frame; lids, lips, teeth and chin put in order."""
import json
import os
import re
from types import SimpleNamespace
import cv2
import numpy as np
import scipy.sparse as sp
from scipy.interpolate import PchipInterpolator
from scipy.optimize import lsq_linear
from scipy.spatial import cKDTree
import flow
from anatomy import (BROW, FOREHEAD, IRIS_Z, LIDS, LIP_IN_LO, LIP_IN_UP, LIP_OUT_LO, LIP_OUT_UP, LIPS, LOWER, OVAL, UPPER, fade)
from core import normals, project, rays
from project import ASSETS, EYE_R, NS, NSKIN, yaw_pitch
from shapes import Face, blink_fix, blinked, personal

NEEDS = ['frames.json', 'cams.npz', 'head.npz']
MAKES = ['moods.npz']
HEAD = True
FINE = 75.  # all errors are counted in 1/75 cm on the face, whatever the picture size
EDGE = [9, 8, 107, 336, *FOREHEAD]
SLIDE = [(.8, 60), (.6, 40), (.45, 30), (.35, 22), (.35, 18)]  # rounds of the free movement: stiffness cm, believed distance


def args(parser):
    """options of this step"""
    parser.add_argument('--only', help='only these moods, comma between them; the others stay as they are in moods.npz')


# ---------- what is known before a mood is looked at ----------
def world(P):
    """head, anatomy, personal shapes and the places of the 468 face points on them"""
    H, A = P.head(), flow.anatomy(P)
    V = H['V'].astype(float)
    face = Face(A, V)
    E, half = personal(face)
    tri, bary = H['mp_tri'], H['mp_bary'].astype(float)
    at = lambda X: (X[..., tri, :] * bary[..., None]).sum(-2)
    w = np.ones(468)
    w[LIDS], w[LIPS], w[OVAL], w[BROW] = 4., 3., .08, 2.
    w *= np.where(np.isin(np.arange(468), LIDS + LIPS), 1, H['mp_ok'])
    N = normals(V[:NS], A.skin)
    n = N[tri].sum(1)
    n[LIDS + LIPS] = 0, 0, 1
    M = SimpleNamespace(P=P, A=A, V=V, face=face, E=E, half=half, tri=tri, bary=bary, at=at, w=w, L=at(V), LE=at(E),
                        N=n / np.linalg.norm(n, axis=1, keepdims=True),
                        eyes=H['eye_c'], cams=P.cams(), look=np.array([k.startswith('eyeLook') for k in A.ex]))
    M.area = face.bend.M / np.median(face.bend.M[:9409])
    M.small = np.clip(M.area, .1, 1)                                             # single points on tiny faces would pull too weakly
    d_brow = cKDTree(M.L[BROW]).query(V[:NS])[0]
    # where the calm frame of the clip is the zero of the movement
    M.calm_part = fade(A.d_eye, .9, 2.2) * fade(A.d_lip, .8, 2.3) * fade(d_brow, .5, 2.1)
    M.bone = (flow.bone_region(A)[np.minimum(tri, NSKIN - 1)] * bary).sum(1)
    K = len(A.ex)
    M.pair = np.zeros((K, K))                                                    # both sides do about the same
    for k, name in enumerate(A.ex):
        j = A.ix.get(name[:-1] + 'R') if name.endswith('_L') else None
        if j is not None:
            M.pair[np.ix_([k, j], [k, j])] += [[1, -1], [-1, 1]]
    for a, b in (('jawLeft', 'jawRight'), ('mouthLeft', 'mouthRight')):
        M.pair[np.ix_([A.ix[a], A.ix[b]], [A.ix[a], A.ix[b]])] += 1
    return M


def limits(M, names, side):
    """upper limit of every shape for one mood. What a front picture cannot show (jaw forwards) stays small without a side frame"""
    top = np.ones(len(M.A.ex))
    for k, n in enumerate(M.A.ex):
        if n in ('mouthClose', 'jawForward') or n.startswith('cheekPuff'):
            top[k] = .6
        if n == 'jawForward' and not side:
            top[k] = .06
        if n.startswith(('mouthSmile', 'mouthStretch')):                         # many people smile wider than the average head
            top[k] = 1.4
        if M.look[k] or any(n.startswith(x) for x in names):
            top[k] = 0
    return top


class Shot:
    """one photo of an expression with its camera, detector points and the size of 1/75 cm in pixels"""

    def __init__(s, M, clip, idx):
        """loads the photo and finds its camera"""
        P = M.P
        s.clip, s.idx, s.photo = clip, int(idx), P.frame(clip, idx)
        s.p, s.c = flow.landmarks(P, clip, idx), M.cams.get(clip, int(idx))
        s.firm = 4. if s.c else .5                                               # a camera of the head step is trusted, a mere start is not
        s.blind = s.p is None and s.c is not None  # from the side the detector often sees no face: the skin alone counts
        if s.blind:
            s.p = project(M.L, s.c)[:, :2]
        if s.photo is None or s.p is None:
            s.c = None
        # not placed by the head step: a start from the points, lens of the clip
        if s.c is None and s.p is not None and s.photo is not None:
            near = [M.cams.row(k) for k in range(len(M.cams)) if str(M.cams.a['clip'][k]) == clip]
            bone = np.setdiff1d(flow.BONE, np.where(M.w[:468] == 0)[0])
            s.c = flow.start(M.L[bone], s.p[bone], near[0], max(s.photo.shape[:2]) / 3840) if near else None
        s.ok, s.traces, s.shift = s.c is not None, {}, np.zeros((468, 2))
        if s.ok:
            s.c = {k: s.c[k] for k in flow.KEEP}
            s.from_side = abs(yaw_pitch(s.c)[0]) > 35
            s.anchor = project(M.L, s.c)[:, :2]

    def unit(s):
        """pixels per 1/75 cm at the face"""
        return s.c['f'] / abs(s.c['R'][2] @ [0, 0, 8] + s.c['t'][2]) / FINE

    def marks(s):
        """detector points without the error that the same detector makes on the calm frame"""
        return s.p[:468] - s.shift * s.unit()


# ---------- shape numbers and camera from points ----------
def join(M, s, *lists):
    """several sets of points of one shot (X, E, pixels, weights) as one, with the bony places of the face held where its camera had them"""
    held = (M.L, np.zeros_like(M.LE), s.anchor, s.firm * M.bone)
    X, E, x, w = zip(*lists, held)
    return s, np.concatenate(X), np.concatenate(E, 1), np.concatenate(x), np.concatenate(w)


def solve(M, parts, w, top, l1, l2, pair=1., rounds=25, sigma=8., free=0):
    """cameras of all shots together with one set of shape numbers. parts: (shot, X, E, pixels, weights).
    The first `free` rounds move only the camera"""
    m, K = 6 * len(parts), len(top)
    w = w.copy()
    for k in range(rounds):
        H, g, total = np.zeros((m + K, m + K)), np.zeros(m + K), 0.
        for q, (s, X, E, x, wt) in enumerate(parts):
            p, J, Y = flow.jac(X + np.tensordot(w, E, 1), s.c)
            u = s.unit()
            r, J = (x - p) / u, J / u
            # lips of a laugh are more than a centimetre away at first, and general shapes never fit a person to a millimetre:
            # with a narrow tolerance the whole movement would count as an error, and nothing would be left of it
            wide = max(3., 14 * .78 ** max(k - free, 0)) if free else 1.
            b = wt / (1 + (np.linalg.norm(r, axis=1) / (sigma * wide)) ** 2)
            turn = np.stack([np.cross(np.eye(3)[a], Y - s.c['t']) for a in range(3)], 2)
            G = np.zeros((len(X), 2, m + K))
            G[:, :, 6 * q:6 * q + 3], G[:, :, 6 * q + 3:6 * q + 6] = J @ turn, J
            if k >= free:
                G[:, :, m:] = np.einsum('nij,mnj->nim', J, E @ s.c['R'].T, optimize=True)
            G = (G * np.sqrt(b)[:, None, None]).reshape(-1, m + K)
            H += G.T @ G
            g += G.T @ (r * np.sqrt(b)[:, None]).ravel()
            total += max(b.sum(), 1)
        H[m:, m:] += 4 * total * (l2 * np.eye(K) + pair * M.pair)
        H[:m, :m] += 1e-3 * np.eye(m)
        g[m:] -= total * (4 * l2 * w + 8 * l1 + 4 * pair * M.pair @ w)
        C = np.linalg.cholesky(H + 1e-8 * np.trace(H) / len(H) * np.eye(len(H)))
        lo, hi = np.r_[np.full(m, -np.inf), -w], np.r_[np.full(m, np.inf), top - w + 1e-9]
        d = lsq_linear(C.T, np.linalg.solve(C, g), (np.minimum(lo, hi - 1e-9), hi), max_iter=40).x
        for q, part in enumerate(parts):
            c = part[0].c
            c['R'], c['t'] = flow.rot(d[6 * q:6 * q + 3]) @ c['R'], c['t'] + d[6 * q + 3:6 * q + 6]
        w = np.clip(w + d[m:], 0, top)
    return w


def seen(M, s):
    """how well a shot sees each of the 468 points, 0-1"""
    if s.blind:
        return np.zeros(468)
    ray = s.c['R'].T @ -s.c['t'] - M.L
    return np.clip(((M.N * ray).sum(1) / np.linalg.norm(ray, axis=1) - .2) / .4, 0, 1)


def gaze(M, s):
    """direction of both eyes from the iris points: [L, R] x [yaw, pitch] in degrees, + = to the person's left, up"""
    out = []
    for k, i in enumerate((473, 468)):
        o, d = rays(s.p[i][None], s.c)
        a = o - M.eyes[k]
        b = d[0] @ a
        x = a + d[0] * (-b - np.sqrt(max(b * b - a @ a + IRIS_Z ** 2, 0)))
        out.append([np.degrees(np.arctan2(x[0], x[2])), np.degrees(np.arcsin(np.clip(x[1] / np.linalg.norm(x), -1, 1)))])
    return np.array(out)


def look_shapes(M, g):
    """numbers of the eight eyeLook shapes for a gaze"""
    w = np.zeros(len(M.A.ex))
    for (yaw, pitch), side in zip(g, 'LR'):
        out = yaw if side == 'L' else -yaw
        w[M.A.ix[('eyeLookOut_' if out > 0 else 'eyeLookIn_') + side]] = min(abs(out) / 35, 1)
        w[M.A.ix[('eyeLookUp_' if pitch > 0 else 'eyeLookDown_') + side]] = min(abs(pitch) / 30, 1)
    return w


# ---------- free movement of the skin ----------
def to_ray(X, px, c):
    """shortest movement that brings X onto the view rays of the pixels"""
    o, d = rays(px, c)
    return o + d * ((X - o) * d).sum(1, keepdims=True) - X


def curve(q, n=200):
    """smooth line through detector points, n points in even steps"""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    k = np.r_[True, np.diff(s) > 1e-6]
    return PchipInterpolator(s[k], q[k])(np.linspace(0, s[-1], n))


def lid_state(s, side):
    """lid lines of one eye in the photo, from the outer to the inner corner -> upper, lower, opening / width"""
    p = s.marks()
    u, l = curve(s.traces.get('lid_up_' + side, p[UPPER[side]])), curve(s.traces.get('lid_lo_' + side, p[LOWER[side]]))
    return u, l, abs(u - l)[:, 1].max() / np.linalg.norm(u[-1] - u[0])


def lip_state(s):
    """edges of the mouth opening in the photo -> upper, lower, opening / width"""
    p = s.marks()
    if 'lip_line' in s.traces:
        u = l = curve(s.traces['lip_line'])
    else:
        u, l = curve(s.traces.get('lip_up', p[LIP_IN_UP])), curve(s.traces.get('lip_lo', p[LIP_IN_LO]))
    return u, l, np.linalg.norm(u - l, axis=1)[20:-20].mean() / np.linalg.norm(u[-1] - u[0])


def edges(M, s, X, B, W, T, shut, sealed, weight=30.):
    """lid edges and lip line go to the lines seen in the photo; adds to the weights W and the wanted movements T.
    B: the head by shape numbers alone. The corners of the mouth go at most .45 cm further than there, else the skin beside them folds"""
    A, p = M.A, project(X[:NS], s.c)[:, :2]

    def put(v, d, w):
        """one more wish for the points v"""
        W[v] += w
        T[v] += w * d
    for side in 'RL':
        e = A.eye[side]
        u, l, _ = lid_state(s, side)
        if side in shut:
            u = l = (u + l) / 2
        rows = e.ring[e.r0:e.r0 + 3]
        for cols, line, sign in ((e.cu[1:-1], u, 1), (e.cl[1:-1], l, -1)):
            q = p[rows[:, cols]]
            v = rows[(q[..., 1] * sign).argmax(0), cols]                         # the edge that the camera sees
            q = p[v]
            share = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[p[e.ring[e.r0 + 1][[0]]], q], axis=0), axis=1))][1:]
            share = share / (share[-1] + np.linalg.norm(q[-1] - q[-2]))
            line = line[::-1]                                                    # columns run from the inner corner outwards
            aim = .7 * line[cKDTree(line).query(q)[1]] + .3 * line[np.round(share * (len(line) - 1)).astype(int)]
            d = to_ray(X[v], aim, s.c)
            for r in range(e.r0 - 1, e.r0 + 3):
                put(e.ring[r][cols], d, weight * (1. if r >= e.r0 else .3))
        for col, end in ((e.cu[0], -1), (e.cu[-1], 0)):
            v = e.ring[e.r0 + 1][[col]]
            put(rows[:, col], np.repeat(to_ray(X[v], (u[end] + l[end])[None] / 2, s.c), 3, 0), .5 * weight)
    u, l, _ = lip_state(s)
    if sealed:
        u = l = (u + l) / 2
    m, rows = A.mouth, A.lip_mid
    corner, most = project(B[rows[3, m.up[[-1, 0]]]], s.c)[:, :2], .45 * FINE * s.unit()
    too_far = lambda q, c: int((np.linalg.norm(q - c, axis=1) < most).argmax())
    first, last = max(too_far(u, corner[0]), too_far(l, corner[0])), max(too_far(u[::-1], corner[1]), too_far(l[::-1], corner[1]))
    if first + last < 100:
        u, l = curve(u[first:len(u) - last]), curve(l[first:len(l) - last])
    for cols, line, sign in ((m.up[1:-1], u, 1), (m.lo[1:-1], l, -1)):
        q = p[rows[:, cols]]
        k = (q[..., 1] * sign).argmax(0)
        v = rows[k, cols]
        way = np.cumsum(np.linalg.norm(np.diff(p[np.r_[rows[3, m.up[0]], v, rows[3, m.up[-1]]]], axis=0), axis=1))
        share = np.round(way[:-1] / way[-1] * (len(line) - 1)).astype(int)       # the lip also stretches along its line
        aim = .6 * line[cKDTree(line).query(p[v])[1]] + .4 * line[::-1][share]
        d = to_ray(X[v], aim, s.c)
        for r in (-1, 0, 1):
            put(rows[np.clip(k + r, 0, len(rows) - 1), cols], d, .6 * weight)
    for col, end in ((m.up[0], -1), (m.up[-1], 0)):                              # corners of the mouth: gently, a hard pull folds the skin
        v = rows[3, col]
        put(rows[2:5, col], np.repeat(to_ray(X[[v]], (u[end] + l[end])[None] / 2, s.c), 3, 0), .4 * weight)


def points(M, s, X, W, T, ids, weight):
    """single detector points pull at the skin around them"""
    ids = np.array([i for i in ids if M.w[i] > 0])
    d = to_ray(M.at(X)[ids], s.marks()[ids], s.c)
    w = weight * M.bary[ids] * seen(M, s)[ids, None] / M.small[M.tri[ids]]
    for c in range(3):
        np.add.at(W, M.tri[ids, c], w[:, c])
        np.add.at(T, M.tri[ids, c], w[:, c, None] * d)


def glide(M, W, T, u, ell, hold=.004):
    """next step of the free movement u; skull, ears and scalp are held"""
    h = sp.diags((hold + 50 * M.face.still) * M.face.bend.M)
    return M.face.bend.solve(W, T, u, ell, 0., h, -(h @ u))


# ---------- one mood ----------
def follow(M, shots, tex, no=(), one=False, calm=False):
    """the head in the photo of a mood: shape numbers first, then the free movement of the skin.
    calm: only lids and brows may differ from the head at rest.
    -> X all points, B by shape numbers alone, w, conf (0-1), shut eyes, sealed lips"""
    top, pair = limits(M, no, any(s.from_side for s in shots)), .1 if one else 1.
    if calm:
        top *= [n.startswith(('eye', 'brow')) for n in M.A.ex]
    lm = lambda s: join(M, s, (M.L, M.LE, s.marks(), M.w * seen(M, s)))
    w = solve(M, [lm(s) for s in shots], np.zeros(len(top)), top, .4, .1, pair, 25, free=4)
    main = shots[0]
    look = look_shapes(M, gaze(M, main))
    V0, L0 = M.V + np.tensordot(look, M.E, 1), M.L + np.tensordot(look, M.LE, 1)
    X = V0 + np.tensordot(w, M.E, 1)
    flows = lambda X, k: [(s, *flow.dense(tex[s.from_side], X, s.c, s.photo, min(1., k / s.unit()), M.skip))
                          for s in shots if tex.get(s.from_side)]
    keep = np.array(sorted({*LIDS, *LIPS, *BROW, *EDGE}))

    def off(w):
        """how far lips and brows are from the detector's points, cm"""
        i = [j for j in (*LIPS, *BROW) if M.w[j] > 0]
        p = project(L0[i] + np.tensordot(w, M.LE[:, i], 1), main.c)[:, :2]
        return float(np.linalg.norm(p - main.marks()[i], axis=1).mean() / main.unit() / FINE)
    first, before = (w, [dict(s.c) for s in shots]), off(w)
    for k in range(6):                                                           # the same with the pattern of the skin
        parts = [join(M, s, (V0[i], M.E[:, i], x, c * M.area[i] * np.where(M.face.still[i] > .5, .6, 1)),
                      (L0[keep], M.LE[:, keep], s.marks()[keep], (.75 * M.w * seen(M, s))[keep]))
                 for s, i, x, c in flows(X, .25 if k < 3 else .5)]
        if not parts:
            break
        w = solve(M, parts, w, top, .3, .05, pair, 6, 10.)
        X = V0 + np.tensordot(w, M.E, 1)
    if off(w) > 1.4 * before + .04 and not calm:                                  # a laughing skin no longer looks like the calm one: the
        w = first[0]                                                             # pattern led astray, the points alone are better
        for s, c in zip(shots, first[1]):
            s.c = c
        X = V0 + np.tensordot(w, M.E, 1)
    shut = {side for side in 'LR' if lid_state(main, side)[2] < .085}
    sealed = lip_state(main)[2] < .035
    B, u, conf = X.copy(), np.zeros((NS, 3)), 0.
    for k, (ell, far) in enumerate(SLIDE):
        W, T = np.zeros(NS), np.zeros((NS, 3))
        for s, i, x, c in flows(X, .25 if k < 2 else .5):
            e = np.linalg.norm(project(X[i], s.c)[:, :2] - x, axis=1) / s.unit()
            c = c ** 1.5 / (1 + (e / far) ** 2)
            W[i] += c
            T[i] += c[:, None] * to_ray(X[i], x, s.c)
            if s is main:
                conf = float(np.median(c[(M.A.d_eye[i] > .6) & (M.A.gen[i, 2] > 6)])) if len(i) else 0.
        for s in shots:
            points(M, s, X, W, T, sorted({*LIP_OUT_UP, *LIP_OUT_LO}), 7.5)
            points(M, s, X, W, T, BROW, [8, 8, 5, 3, 2][k])
        edges(M, main, X, B, W, T, shut, sealed)
        T /= np.maximum(W, 1e-9)[:, None]
        X = B.copy()
        X[:NS] += u + glide(M, W, T, u, ell)
        X = M.face.on_ball(X)
        u = X[:NS] - B[:NS]
    return SimpleNamespace(X=X, B=B, w=w, look=look, conf=conf, shut=shut, sealed=sealed, gaze=gaze(M, main), shots=shots)


def jaw_of(M, D, w):
    """turn of the jaw from the skin over the chin, without what lips and cheeks do to it -> degrees, sideways, forwards (cm)"""
    A, f = M.A, M.face
    zone = np.where(f.chin_zone()[0] > .5)[0]
    ix = [A.ix[n] for n in ('jawOpen', 'jawLeft', 'jawRight', 'jawForward')]
    other = w.copy()
    other[ix] = 0
    d = (D[zone] - np.tensordot(other, M.E[:, zone], 1))[:, :2]
    teeth = lambda k: float(abs(M.E[A.ix[k]][19247:21451]).mean(0).max())
    side, ahead = w[ix[1]] * teeth('jawLeft') - w[ix[2]] * teeth('jawRight'), w[ix[3]] * teeth('jawForward')
    o = f.open_skin[zone][:, :2]
    return float(np.clip(((d - [side, 0]) * o).sum() / (o * o).sum(), 0, 1.05)) * f.jaw_open, side, ahead


def bite(M, s, jaw):
    """turn of the jaw from the lower front teeth in the photo: where their edge is, or below the lip that hides them -> degrees, word"""
    f, (u, l, _) = M.face, lip_state(s)
    cm = s.unit() * FINE
    mid = np.arange(75, 126, 5)
    if np.median(np.linalg.norm(u[mid] - l[mid], axis=1)) < .35 * cm:
        return jaw[0], 'chin'
    down = (l[mid] - u[mid]).mean(0)
    down /= np.linalg.norm(down)
    lab = cv2.cvtColor(cv2.GaussianBlur(s.photo, (0, 0), max(.02 * cm, .5)), cv2.COLOR_BGR2LAB).astype(float)
    at = lambda q: cv2.remap(lab, q[..., 0].astype(np.float32), q[..., 1].astype(np.float32), cv2.INTER_LINEAR).reshape(q.shape[:-1] + (3,))
    lip, skin = (np.median(at(l[mid] + down * d * cm), 0) for d in (.25, 1.6))
    step = np.arange(-.1, 1.6, .02)
    c = at(l[mid][:, None] - down * step[None, :, None] * cm)
    room = np.linalg.norm(u[mid] - l[mid], axis=1)[:, None] / cm
    tooth = (c[..., 1] < min(lip[1], skin[1]) - 1) & (c[..., 0] > .45 * skin[0]) & (step < room - .1)
    edge = []
    for row, far in zip(tooth, room[:, 0]):
        k = np.where(row)[0]
        k = k[np.cumsum(np.r_[0, np.diff(k) > 2]) == 0] if len(k) else k        # the lowest unbroken stretch
        if len(k) > 3 and step[k[0]] < .25 and step[k[-1]] < far - .15:
            edge.append(step[k[-1]])
    seen = len(edge) >= .5 * len(mid)
    high = np.median(edge) if seen else 0.
    turn = np.arange(0, 1.05 * f.jaw_open, .25)
    tip = np.array([(project(f.turn_jaw(M.V[f.tips], a, *jaw[1:]), s.c)[:, :2].mean(0) - l[mid].mean(0)) @ down for a in turn]) / cm
    a = float(turn[abs(tip + high).argmin()])
    if seen:
        return (a, 'teeth') if abs(a - jaw[0]) < 10 else (jaw[0], 'chin')
    return (max(a, jaw[0]), 'chin') if a < jaw[0] + 6 else (jaw[0], 'chin')


def clean(M, X, w, jaw, shut=(), sealed=False, eye=None, turn=None):
    """lids on the ball, chin on the jawbone, teeth behind the lips, no ripples -> X, faults"""
    f = M.face
    X = f.unfold(f.spikes(X))
    X = f.on_ball(f.teeth(X, jaw))
    for side in shut:
        X = f.shut(X, side)
    X = f.smooth(f.nose(f.chin(X, jaw)), np.tensordot(w, M.E[:, :NS], 1))
    if turn is not None:  # on the page a mood looks straight ahead: the lids give up what they did for the look
        goal = {}
        for side, (_, pitch) in zip('LR', turn):
            if side in shut:
                continue
            X = f.turn_lids(X, side, -pitch, -(.6 if pitch > 0 else .92) * pitch)  # the lower lid follows a look upwards less
            goal[side] = f.height(X, side)
        for _ in range(3):                                                       # sliding on the ball pulls them back a little: turn again
            X = f.on_ball(X)
            for side in goal:
                up, low = [np.degrees((g - h) / 1.6) for g, h in zip(goal[side], f.height(X, side))]
                X = f.turn_lids(X, side, up, low, (0, 0))
        X = f.on_ball(X)
    if sealed and eye is not None:
        X = f.level_lips(X, eye)
    X, _ = f.off_teeth(f.flatten(X))
    X, _ = f.off_teeth(f.throat(f.seal(f.unfold(X), sealed)))
    X, _ = f.pocket(f.mend(X))
    for side in shut:
        X = f.shut(X, side)
    return f.carry(X)


def check(M, D, fix, name=''):
    """what a mood must not do -> list of faults in words"""
    f, V, out = M.face, M.V, []
    X = V + D
    for side in 'LR':
        a = f.opening(blinked(X, side, 1., M.blinks, M.half, fix, f.own), side)
        if a > .02:
            out.append('%s lids stay %.2f cm open in a blink' % (dict(L='left', R='right')[side], a))
        deep = 0.
        for b in (0, .35, .5, .7, 1):
            q = blinked(X, side, b, M.blinks, M.half, fix, f.own)[np.unique(M.A.eye[side].ring[M.A.eye[side].r0:])]
            _, r, k = f.ball[side].polar(q)
            deep = max(deep, float(np.percentile(k - r, 98)))
        if deep > .03:
            out.append('%s lid %.2f cm inside the eyeball' % (dict(L='left', R='right')[side], deep))
    left = f.off_teeth(X, 1)[1]
    if left > 25:
        out.append('teeth show through the skin (%d places)' % left)
    left = f.pocket(X, 1)[1]
    if left > 8:
        out.append('the inside of the mouth shows through the skin (%d places)' % left)
    torn = f.holes(X)
    if torn > 500:
        out.append('the skin around the mouth is folded over (%d places)' % torn)
    r = f.spots(X)
    if abs(r).max() > .32:
        out.append('a spot stands out by %.2f cm at %s' % (abs(r).max(), np.round(V[abs(r).argmax()], 1).tolist()))
    n = len(f.folds(X))
    if n > 150:
        out.append('%d faces of the skin are turned over' % n)
    far = np.linalg.norm(D[:9409], axis=1).max()
    if far > 6.5:
        out.append('skin moves %.1f cm' % far)
    return out


def recipe(M, table, k):
    """shape numbers of a mood that was not filmed"""
    w = np.zeros(len(M.A.ex))
    for n, x in table.get(k, {}).get('recipe', {}).items():
        for i in ([M.A.ix[n]] if n in M.A.ix else [M.A.ix[n + '_L'], M.A.ix[n + '_R']]):
            w[i] = x
    return w


def by_numbers(M, w):
    """a mood from shape numbers alone, cleaned"""
    X = M.V + np.tensordot(w, M.E, 1)
    X[EYE_R.stop:] = M.V[EYE_R.stop:]
    jaw = (float(w[M.A.ix['jawOpen']]) * M.face.jaw_open, *jaw_of(M, X[:NS] - M.V[:NS], w)[1:])
    shut = [s for s in 'LR' if w[M.A.ix['eyeBlink_' + s]] > .97]
    return clean(M, X, w, jaw, shut, M.face.gap(X) < .02), jaw


def folds_traced(M, name, X):
    """folds that Claude traced in the frame of a mood: a soft valley with round shoulders. Never found automatically"""
    folder, f = M.P.p('traces'), M.face
    for file in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        t = json.load(open(os.path.join(folder, file))) if re.fullmatch(r'fold_\w+\.json', file) else {}
        if t.get('mood') != name:
            continue
        C = np.array(t['X'], float)
        n = np.linspace(0, 1, len(C))
        d, i = cKDTree(C).query(M.V[:9409])
        deep = min(float(M.P.tune('moods', name, {}).get(file[:-5], .09)), .15)
        h = deep * np.sin(np.pi * n[i].clip(.02, .98)) ** .5 * (-np.exp(-(d / .13) ** 2) + .45 * np.exp(-((d - .34) / .2) ** 2))
        X = X.copy()
        X[:9409] += (h * (d < 1.))[:, None] * normals(X[:NS], M.A.skin)[:9409]
        print('trace  %s: valley of %.2f cm in %s' % (file[:-5], deep, name))
    return X


def lines_of(M, s, name):
    """lid and lip lines that Claude traced in this very frame replace the detector"""
    folder = M.P.p('traces')
    for file in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if re.fullmatch(r'(lid_(up|lo)_[LR]|lip_(line|up|lo))\.json', file):
            t = json.load(open(os.path.join(folder, file)))
            if (t['clip'], t['frame']) == (s.clip, s.idx):
                q, p = np.array(t['px'], float), s.p[UPPER[file[-6]] if file.startswith('lid') else LIP_IN_UP]
                s.traces[file[:-5]] = q if np.linalg.norm(q[0] - p[0]) < np.linalg.norm(q[-1] - p[0]) else q[::-1]


def calm_of(M, m):
    """the same clip with a calm face: fitted once, its photo is the skin that the moods are compared with"""
    rest = M.P.index()['moods'].get('neutral')
    if m['calm'] == m['idx'] and rest and rest['clip'] == m['clip']:              # no frame can be the calm partner of itself
        m = dict(m, calm=rest['calm'])
    key = (m['clip'], m['calm'], str(m.get('side_calm')))
    if key in M.calms:
        return M.calms[key]
    s = Shot(M, m['clip'], m['calm'])
    M.calms[key] = None
    if not s.ok or s.blind:
        return None
    r = follow(M, [s], {}, calm=True)                                            # its photo then becomes the skin of this very shape
    X = M.V + np.tensordot(r.w + r.look, M.E, 1)
    p = project(M.at(X), s.c)[:, :2]
    shift = np.clip((s.p[:468] - p) / s.unit(), -.25 * FINE, .25 * FINE)         # what the detector gets wrong on this face
    shift[sorted({*LIDS, *LIPS, *BROW, *OVAL})] = 0
    tex = {False: flow.Texture(M.A).add(s.photo, r.X, s.c).done()}
    side = m.get('side_calm') or next(([f['clip'], f['idx']] for f in M.P.index()['frames'] if m.get('side') and f['clip'] == m['side'][0]
                                       and f['mood'] in (None, 'calm', 'neutral') and abs(f['yaw'] or 0) > 35), None)
    q = Shot(M, *side) if side else SimpleNamespace(ok=False)
    if q.ok:
        tex[True] = flow.Texture(M.A).add(q.photo, M.V, q.c).done()
    s.shift = shift
    M.calms[key] = SimpleNamespace(u=r.X[:NS] - M.V[:NS], shift=shift, tex=tex, conf=r.conf)
    e = np.linalg.norm(p - s.p[:468], axis=1)[M.w == 1] / s.unit() / FINE
    print('calm   clip %s frame %d: detector points off by %.2f cm, lids open %.2f and %.2f cm'
          % (m['clip'], m['calm'], np.median(e), *(M.face.opening(r.X, q) for q in 'LR')))
    return M.calms[key]


def from_frame(M, name, m, table):
    """one filmed mood -> list of attempts (D, how, w, jaw), best first"""
    calm, own = calm_of(M, m), M.P.tune('moods', name, {})
    shots = [Shot(M, m['clip'], m['idx'])]
    if not shots[0].ok or shots[0].blind or calm is None:
        return None
    if m.get('side'):
        s = Shot(M, *m['side'])
        shots += [s] * bool(s.ok and s.from_side)
    for s in shots:
        s.shift = calm.shift * (not s.from_side)
        lines_of(M, s, name)
    t = table.get(name, {})
    r = follow(M, shots, calm.tex, t.get('not', []), 'one' in t)
    r.shut = set(own.get('shut', r.shut))
    r.sealed = own.get('sealed', r.sealed)
    eye = shots[0].c['R'].T @ -shots[0].c['t']
    turn = None if own.get('gaze') else r.gaze
    out = []
    for how, X in (('frame', r.X), ('numbers', r.B)):
        D = X[:NS] - M.V[:NS]
        if how == 'frame':
            D = D - M.calm_part[:, None] * calm.u
        D *= (1 - M.face.still)[:, None]
        jaw = jaw_of(M, D, r.w)
        turned, r.by = bite(M, shots[0], jaw) if not (r.sealed or shots[0].from_side) else (jaw[0], 'chin')
        jaw = (float(own.get('jaw', turned)), *jaw[1:])
        Y = M.V.copy()
        Y[:NS] += D
        out.append((how, lambda Y=Y, jaw=jaw: clean(M, Y, r.w, jaw, r.shut, r.sealed, eye, turn), jaw))
    return r, out


# ---------- the step ----------
def run(P, o):
    """all moods in the order of assets/moods.json; writes moods.npz"""
    P.need(*NEEDS)
    P.same_head()
    table = json.load(open(os.path.join(ASSETS, 'moods.json')))
    filmed = P.index().get('moods', {})
    names = ['neutral'] + [k for k in table['order'] if k != 'neutral'] + [k for k in filmed if k not in table]
    M = world(P)
    M.skip = np.r_[np.zeros(9409, bool), np.ones(NSKIN - 9409, bool)] | M.A.nostril[:NSKIN]
    M.calms, M.blinks = {}, [M.E[M.A.ix['eyeBlink_' + s]] for s in 'LR']
    zero = np.zeros_like(M.V)
    left = [(s, M.face.opening(blinked(M.V, s, 1., M.blinks, M.half, zero, M.face.own), s)) for s in 'LR']
    print('shapes 53 personal shapes, lids in a blink: %s' % ', '.join('%s %.3f cm open' % q for q in left))
    old = dict(np.load(P.w('moods.npz'))) if o.only and os.path.exists(P.w('moods.npz')) else None
    only = o.only.split(',') if o.only else names
    out, pictures = {'neutral': SimpleNamespace(D=zero, fix=zero, source='frame', gaze=np.zeros((2, 2)))}, []
    for k in names[1:]:
        if old is not None and k not in only and k in old['names']:
            j = list(old['names']).index(k)
            out[k] = SimpleNamespace(D=old['D'][j].astype(float), fix=old['blink_fix'][j].astype(float),
                                     source=str(old['source'][j]), gaze=old['gaze'][j])
            continue
        out[k], row = one_mood(M, k, filmed.get(k), table)
        pictures.append((k, row))
    st = str(P.head()['stamp'])
    np.savez_compressed(P.w('moods.npz'), stamp=st, names=np.array(names), D=np.stack([out[k].D for k in names]).astype(np.float32),
                        ex_names=np.array(M.A.ex), ex=M.E.astype(np.float32), blink_mid=M.half.astype(np.float32),
                        blink_fix=np.stack([out[k].fix for k in names]).astype(np.float32),
                        gaze=np.stack([out[k].gaze for k in names]).astype(np.float32),
                        source=np.array([out[k].source for k in names]))
    sheets(P, M, out, pictures)
    lost = [k for k in names if out[k].source == 'recipe']
    if lost:
        print('ASK   not filmed or not usable: %s. They are general movements on this face. Film them for the own ones: %s'
              % (', '.join(lost), '; '.join('"%s"' % table[k]['say'] for k in lost if k in table)))
    print('NEXT  look at moods.jpg and moods_blink.jpg, then: face3d.py hair')


def one_mood(M, k, m, table):
    """a mood from its frame, from its shape numbers, or from the recipe: the first that passes the checks"""
    own, P = M.P.tune('moods', k, {}), M.P
    P.renew('moods', k + ':', k + ' (')
    got = from_frame(M, k, m, table) if m and own.get('source') != 'recipe' else None
    gz = np.zeros((2, 2))
    tries, r = [], None
    if got:
        r, tries = got
        gz = r.gaze if own.get('gaze') else gz
        if own.get('source') == 'numbers' or r.conf < .05:
            tries = tries[1:]
    for how, make, jaw in tries:
        X = folds_traced(M, k, make())
        D = float(own.get('strength', 1.)) * (X - M.V)
        D[abs(D).max(1) < 2e-4] = 0
        fix = blink_fix(M.face, D, M.blinks)
        bad = check(M, D, fix)
        big = ' '.join('%s %.2f' % (M.A.ex[i], r.w[i]) for i in np.argsort(-r.w)[:6] if r.w[i] > .05)
        state = 'lids ' + ('shut ' + ''.join(sorted(r.shut)) if r.shut else 'open')
        state += ', lips shut' * bool(r.sealed) + ', with a side view' * (len(r.shots) > 1)
        print('%-10s %-8s picture agrees %.2f, jaw %.1f deg by the %s, %s: %s' % (k, how, r.conf, jaw[0], r.by, state, big))
        if not bad:
            if how == 'numbers':
                P.guess('moods', '%s: fine folds and exact lips (only the general shapes fitted to the frame)' % k)
            return SimpleNamespace(D=D, fix=fix, source='frame', gaze=gz), (r.shots[0], X)
        print('WARN  %s from %s: %s' % (k, how, '; '.join(bad)))
    w = recipe(M, table, k)
    X, jaw = by_numbers(M, w)
    D = float(own.get('strength', 1.)) * (X - M.V)
    D[abs(D).max(1) < 2e-4] = 0
    fix = blink_fix(M.face, D, M.blinks)
    bad = check(M, D, fix)
    print('%-10s recipe   %s' % (k, '; '.join(bad)))
    P.guess('moods', k + ' (general movement, not filmed)')
    return SimpleNamespace(D=D, fix=fix, source='recipe', gaze=np.zeros((2, 2))), (None, X)


# ---------- pictures ----------
def sheets(P, M, out, pictures):
    """per mood: photo, drawn head in the same camera, clay from the front and from the side; lids at 0, .35, .7 and 1 of a blink"""
    A, cells, H = M.A, [], 460
    for k, (s, X) in pictures:
        X = M.V + out[k].D
        clay = lambda y: flow.clay(A, X, flow.view(y, 0, size=(800, 1000), cm=27))
        front = lambda y: cv2.resize(clay(y), (int(.8 * H), H), interpolation=cv2.INTER_AREA)
        row = [front(0), front(40)]
        if s is not None:
            z = H / (flow.box_of(M.V[:6706], s.c, 1., .08)[3])
            b = flow.box_of(M.V[:6706], s.c, z, .08)
            im = cv2.resize(s.photo, (int(s.c['w'] * z), int(s.c['h'] * z)), interpolation=cv2.INTER_AREA)
            im = im[b[1]:b[1] + b[3], b[0]:b[0] + b[2]]
            tex = next((c.tex[False] for c in M.calms.values() if c), None)
            o = tex.draw(X, s.c, z, b, im)[0].clip(0, 255).astype(np.uint8)
            row = [cv2.resize(q, (int(q.shape[1] * H / q.shape[0]), H)) for q in (im, o)] + row
        cv2.putText(row[0], k, (10, 30), 0, .9, (0, 0, 0), 5, cv2.LINE_AA)
        cv2.putText(row[0], k, (10, 30), 0, .9, (255, 255, 255), 2, cv2.LINE_AA)
        cells.append(row)
    if cells:
        P.sheet('moods', [sum(cells[i:i + 2], []) for i in range(0, len(cells), 2)], 3000)
    rows = []
    for k in out:
        X, row = M.V + out[k].D, []
        for b in (0, .35, .7, 1.):
            Y = X
            for q, side in enumerate('LR'):
                Y = blinked(Y, side, b, M.blinks, M.half, out[k].fix, M.face.own)
            c = M.V[A.eye['L'].loop].mean(0) / 2 + M.V[A.eye['R'].loop].mean(0) / 2
            row.append(flow.clay(A, Y, flow.view(0, 0, size=(620, 210), cm=3.9, centre=c)))
        cv2.putText(row[0], k, (8, 24), 0, .7, (255, 255, 255), 2, cv2.LINE_AA)
        rows.append(row)
    P.sheet('moods_blink', rows, 2500)
