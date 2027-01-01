"""Step skin: the person's own skin without light and shine, from about forty frames laid on the frozen head.

Order: choose frames, lay them on the map, find the light of each frame, slow colour, fine detail, closed lids,
holes and seam, relief and gloss, room light, sheet. Colours are linear; most work is done on their logarithm."""
import os
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

import cv2
import numpy as np
from scipy.optimize import least_squares, nnls
from scipy.spatial import cKDTree

import bake
from bake import LUMA, bleed, blur, grow, lerp, mblur, ramp, size
from core import normals, project
from project import EYE_L, EYE_R, NSKIN, SEG, Stop, fit, srgb, write_json, yaw_pitch

NEEDS = ['cams.npz', 'head.npz', 'frames.json', 'full', 'mask']
MAKES = ['tex/face_albedo.png', 'tex/head_albedo.png', 'tex/face_normal.png', 'tex/head_normal.png', 'tex/face_rough.png',
         'tex/head_rough.png', 'tex/face_cover.png', 'tex/head_cover.png', 'look/skin.json', 'light.npz']
HEAD = True
THREADS = 4
SMALL = 768                                       # face map for light and slow colour; the back of the head has half of it
WORK = 2048                                       # face map for lining up the views
SLOW, FINE = .23, .05                             # cm: slower than SLOW is skin tone, finer than FINE comes from one single frame
DEPTH = .033                                      # cm of relief for one unit of log brightness: pores of .02-.1 mm
LIDS = ([33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7, 33],
        [263, 466, 388, 387, 386, 385, 384, 398, 362, 382, 381, 380, 374, 373, 390, 249, 263])          # person's right, left
BROWS = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46, 70], [300, 293, 334, 296, 336, 285, 295, 282, 283, 276, 300]
LIP_OUT = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146, 61]
LIP_IN = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308, 324, 318, 402, 317, 14, 87, 178, 88, 95, 78]
UP_SHAPES, LOW_SHAPES = ('brow', 'eyeWide', 'eyeBlink', 'eyeSquint'), ('mouth', 'jawOpen', 'cheekPuff')


def args(p):
    """options of the step"""
    p.add_argument('--fast', action='store_true', help='half the frames and a 2048 map: a first look')


def threads(f, items):
    """runs f over the items on a few threads and keeps the order"""
    with ThreadPoolExecutor(THREADS) as e:
        return list(e.map(f, items))


class Body:
    """the frozen head and everything measured on it that the sub-steps share"""
    def __init__(s, P):
        """reads the head and prepares faces, map corners and face points"""
        h, ict = P.head(), P.ict()
        s.P, s.V, s.ict = P, h['V'].astype(float), ict
        s.F = bake.tris(ict['f'][(ict['mat'] <= 1) & (ict['f'].max(1) < bake.NS)])
        s.Fs = s.F[(s.F < NSKIN).all(1)]
        s.N = normals(s.V[:NSKIN], s.Fs)
        s.tri, s.bary, s.ok = h['mp_tri'], h['mp_bary'].astype(float), h['mp_ok']
        s.L = s.points(s.V)
        s.lay = [bake.layout(ict, s.V, 0, SMALL), bake.layout(ict, s.V, 1, SMALL // 2)]
        s.eye = [s.L[i].mean(0) for i in LIDS]

    def points(s, V):
        """the 468 face points on a head in any pose"""
        return (V[s.tri] * s.bary[..., None]).sum(1)

    def line(s, ids, n=10):
        """dense points along a line of face points"""
        p, a = s.L[ids], np.linspace(0, 1, n, endpoint=False)[:, None, None]
        return np.concatenate([(p[:-1] * (1 - a) + p[1:] * a).reshape(-1, 3), p[-1:]])

    def near(s, lay, *lines):
        """cm from every texel to the nearest of some lines"""
        d = np.full(lay['ok'].shape, 99., np.float32)
        d[lay['ok']] = cKDTree(np.concatenate(lines)).query(lay['pos'][lay['ok']], workers=4)[0]
        return d

    def area(s, lay, ids):
        """texels inside a closed line of face points; empty on the map that does not hold them"""
        q = np.flatnonzero(lay['ok'])
        d, i = cKDTree(lay['pos'].reshape(-1, 3)[q]).query(s.L[ids])
        m = np.zeros(lay['ok'].shape, np.uint8)
        if np.median(d) < .15:
            cv2.fillPoly(m, [np.stack([q[i] % lay['res'], q[i] // lay['res']], 1).astype(np.int32)], 1)
        return m > 0

    def eye_far(s, lay):
        """distance to the middle of the nearer eye in units of about 1 cm, wider sideways than up and down"""
        return np.min([np.linalg.norm((lay['pos'] - c) * [.75, 1.15, .8], axis=2) for c in s.eye], 0).astype(np.float32)


# ---------- 1. frames

def focus(P, B, f, cam):
    """how much fine structure the skin facing the camera shows: decides between frames from the same side"""
    im = P.frame(f['clip'], f['idx'])
    if im is None:
        return -1.
    p, e = project(B.V[:9409], cam), -cam['R'].T @ cam['t'] - B.V[:9409]
    q = (e * B.N[:9409]).sum(1) / np.linalg.norm(e, axis=1) > .75
    q &= (p[:, 0] > 0) & (p[:, 0] < cam['w']) & (p[:, 1] > 0) & (p[:, 1] < cam['h'])
    if q.sum() < 200:
        return -1.
    (x0, y0), (x1, y1) = p[q, :2].min(0).astype(int), p[q, :2].max(0).astype(int)
    a = cv2.cvtColor(im[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    U = max(cam['w'], cam['h']) / 3840
    d = cv2.GaussianBlur(a, (0, 0), .8 * U + .3) - cv2.GaussianBlur(a, (0, 0), 2.4 * U + .3)
    return float(np.median(abs(d)) / max(np.median(a), 8))


def choose(P, B, cams, n):
    """the sharpest calm frames spread over all directions; frames kept for checking and their neighbours stay out"""
    held = {(f['clip'], f['idx'] + k) for f in P.index()['frames'] if f['hold'] for k in range(-3, 4)}
    drop = {str(x) for x in P.tune('skin', 'drop', [])}                          # "c1:120" = leave this frame out
    pool = P.frames('skin') + [f for f in P.frames('shape') if 'skin' not in f['use']]
    pool = [f for f in pool if f"{f['clip']}:{f['idx']}" not in drop]
    pool = [f for f in pool if cams.get(f['clip'], f['idx']) and (f['clip'], f['idx']) not in held]
    pool = own_light(P, cams, pool)
    if len(pool) < 8:
        raise Stop(f'only {len(pool)} frames with a solved camera can be used for the skin',
                   'Please film clip 1 again: soft light from the front, phone 30 cm away, slowly from ear to ear.')
    sharp = threads(lambda f: focus(P, B, f, cams.get(f['clip'], f['idx'])), pool)
    bins = {}
    for f, s in zip(pool, sharp):
        y, p = yaw_pitch(cams.get(f['clip'], f['idx']))
        bonus = 1. if 'skin' in f['use'] else .7
        bins.setdefault((round(y / 12), round(p / 12)), []).append((s * bonus, f['clip'], f['idx']))
    bins = [sorted(b, reverse=True) for b in bins.values()]
    order = sorted((rank, -b[rank][0], b[rank]) for b in bins for rank in range(len(b)))
    out = [dict(clip=c, idx=i, sharp=s, cam=cams.get(c, i)) for _, _, (s, c, i) in order[:n] if s > 0]
    calm(P, out)
    for v in out:
        v['brow'] = brow_way(P, B, v)
    return out


def own_light(P, cams, pool, near=25):
    """the clips that were filmed for the skin have soft light. Frames of the others (a walk through a room with coloured lamps) only
    fill the directions that no skin clip shows"""
    own = {f['clip'] for f in pool if 'skin' in f['use']}
    good = [f for f in pool if f['clip'] in own]
    if len(good) < 8 or len(good) == len(pool):
        return pool
    seen = np.array([yaw_pitch(cams.get(f['clip'], f['idx'])) for f in good])
    gap = [f for f in pool if f['clip'] not in own
           and np.hypot(*(seen - yaw_pitch(cams.get(f['clip'], f['idx']))).T).min() > near]
    print(f"      skin from {', '.join(sorted(own))}; {len(pool) - len(good) - len(gap)} frames of other clips left out (other light), "
          f"{len(gap)} fill directions that are missing")
    return good + gap


def brow_way(P, B, v):
    """how far each brow stands in one frame from its place on the head, in pixels: (x of the middle, shift there, change per cm)
    for the right and the left one. People move their brows all the time while they film; half a centimetre is usual and makes another
    face"""
    q, a = marks(P, v['clip'], v['idx'], v['cam']), project(B.L, v['cam'])
    out = []
    for ids, sx in zip(BROWS, (-1, 1)):
        if q is None or yaw_pitch(v['cam'])[0] * sx < -35:                       # turned away: the detector guesses
            out.append(None)
            continue
        x, cm = B.L[ids[:-1], 0], v['cam']['f'] / a[ids[:-1], 2:]
        d = np.clip((q - a[:, :2])[ids[:-1]] / cm, -1, 1) * cm
        J = np.stack([np.ones(len(x)), x - x.mean()], 1)
        out.append((x.mean(), *np.linalg.solve(J.T @ J + np.diag([0, 6.]), J.T @ d)))
    return out


def settle_brows(P, B, lay, T, W, views):
    """the detector is up to half a centimetre wrong in blurred and turned frames. So the brows of all frames are laid on their common
    picture once more, by their darkness: shift and slope per frame and side go into v['brow'], with a trust 0-1 as the last number"""
    size_ = .05
    for side, ids in enumerate(BROWS):
        near = lay['ok'] & (B.near(lay, B.line(ids)) < 1.1) & (B.near(lay, B.line(LIDS[side])) > .25)
        X = lay['pos'][near]
        lo, hi = X[:, :2].min(0), X[:, :2].max(0)
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0], size_), np.arange(lo[1], hi[1], size_))
        far, at = cKDTree(X[:, :2]).query(np.stack([gx, gy], -1))
        inside = (far < 2 * size_).astype(np.float32)
        L = np.log(np.maximum(T[:, near] @ LUMA, 1e-4))[:, at].astype(np.float32)
        M = np.minimum(W[:, near][:, at] / .15, 1).astype(np.float32) * inside
        L = np.stack([np.where(m > 0, a - (a * m).sum() / max(m.sum(), 1), 0) for a, m in zip(L, M)])
        L = np.stack([cv2.GaussianBlur(a, (0, 0), 1.6) for a in L])
        mid = float(B.L[ids[:-1], 0].mean())
        moves = [(dx, dy, s) for dx in np.arange(-.24, .25, .08) for dy in np.arange(-.6, .61, .06) for s in (-.2, -.1, 0, .1, .2)]
        best = [((0, 0, 0), 0.)] * len(views)

        def moved(k, move):
            """picture and weight of the brow of view k, taken from a place dx, dy + slope * x beside"""
            A = np.float32([[1, 0, move[0] / size_], [move[2], 1, move[1] / size_ - move[2] * (mid - lo[0]) / size_]])
            return [cv2.warpAffine(a[k], A, a.shape[:0:-1], flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP) for a in (L, M)]

        def align(k):
            """the move of view k that agrees best with the common picture, and the agreement (correlation)"""
            top = ((0, 0, 0), 0.)
            if M[k].sum() < .4 * inside.sum():
                return top
            for move in moves:
                a, m = moved(k, move)
                m = m * sure
                n = max(m.sum(), 1)
                a, b = a - (a * m).sum() / n, ref - (ref * m).sum() / n
                like = float((a * b * m).sum() / np.sqrt((a * a * m).sum() * (b * b * m).sum() + 1e-9))
                like -= .15 * (move[1] ** 2 + move[0] ** 2)                      # of two equal answers the smaller move
                if like > top[1]:
                    top = (move, like)
            return top

        for turn in range(3):
            now = [moved(k, best[k][0]) for k in range(len(views))]
            m = np.stack([b * (1 if turn == 0 else max(best[k][1], .05) ** 4) for k, (_, b) in enumerate(now)])
            ref = percentile(np.stack([a for a, _ in now])[..., None], m, .5)[..., 0].astype(np.float32)
            sure = (m.sum(0) > .1 * m.sum(0).max()).astype(np.float32)
            best = threads(align, range(len(views)))
        likes = np.array([b[1] for b in best])
        if (likes > .7).sum() < 4:                                                 # very fair brows: nothing to hold on to
            continue
        X = B.L[ids[:-1]].mean(0)
        for v, ((dx, dy, s), like) in zip(views, best):
            a = project(np.array([X, X + [.1, 0, 0], X + [0, .1, 0]]), v['cam'])[:, :2]
            J = ((a[1:] - a[0]) / .1).T
            old = v['brow'][side] or (mid, np.zeros(2), np.zeros(2))
            v['brow'][side] = (old[0], old[1] + J @ [dx, dy], old[2] + J @ [0, s], float(ramp(.45, .85, np.float32(like))) * .97 + .03)
        way = np.array([b[0][1] for b in best])[likes > .7]
        print(f"      {('right', 'left')[side]} brow: {(likes > .7).sum()} of {len(views)} frames agree, "
              f"moved by up to {abs(way).max():.2f} cm")


def brow_zone(B, lay):
    """how much a texel moves with the right and with the left brow, 0-1; the lids and the top of the forehead stay"""
    if 'brow' not in lay:
        lid = ramp(.15, .5, B.near(lay, *[B.line(i) for i in LIDS]))
        lay['brow'] = np.stack([ramp(1.5, .5, B.near(lay, B.line(i))) * lid for i in BROWS], -1).astype(np.float32)
    return lay['brow']


def calm(P, views):
    """how far brows and lids (up) and mouth (low) of a frame are from the usual calm face: 1 = calm, towards 0 = moved"""
    trk = {c: P.track(c) for c in {v['clip'] for v in views}}
    val = {}
    for v in views:
        z = trk[v['clip']]
        k = np.flatnonzero(z['i'] == v['idx'])
        for part, names in (('up', UP_SHAPES), ('low', LOW_SHAPES)):
            q = [j for j, n in enumerate(z['n']) if str(n).startswith(names)]
            val[(v['clip'], v['idx'], part)] = z['b'][k[0], q] if len(k) else None
    for part in ('up', 'low'):
        a = [val[(v['clip'], v['idx'], part)] for v in views]
        mid = np.median([x for x in a if x is not None] or [[0]], 0)
        for v, x in zip(views, a):
            v[part] = .8 if x is None else 1 / (1 + (abs(x - mid).max() / .15) ** 2)


# ---------- 2. frames on a small map

def lay_frame(P, lay, V, v, cam=None):
    """one frame on the map: pixel x, y, weight on clear skin, weight on the person, cosine. Burnt pixels count nothing"""
    x, y, c, vis, res = bake.view(lay, V, cam or v['cam'])
    for k, way in enumerate(v.get('brow') or [] if 'brow' in lay else []): # the brow of this frame is brought to its place on the head
        if way is not None:
            f = lay['brow'][..., k]
            along = lay['pos'][..., 0] - np.float32(way[0])
            x, y = (a + f * (np.float32(way[1][j]) + np.float32(way[2][j]) * along) for j, a in enumerate((x, y)))
            if len(way) > 3:
                vis = vis * (1 - f * (1 - np.float32(way[3])))                    # a frame whose brow does not fit is hardly used there
    a, m = bake.allowed(P, v['clip'], v['idx']), bake.picture(P, 'mask', v['clip'], v['idx'])
    q = v['cam']['w'] / a.shape[1] if a is not None else 1
    w = np.clip((c - .2) / .5, 0, 1) ** 1.5 * np.minimum(res / v['px'], 1.7) ** 2 * vis
    on = w if m is None else w * (cv2.remap(m, x - .5, y - .5, cv2.INTER_LINEAR) > 200)
    ok = w if a is None else w * (cv2.remap(a, x / q - .5, y / q - .5, cv2.INTER_LINEAR) > 242)
    return x, y, ok.astype(np.float32), on.astype(np.float32), c


def stack(P, lay, V, views):
    """linear colour (k,r,r,3), weight on skin (k,r,r), weight on the person (k,r,r), votes for hair, cloth and any class (3,r,r)"""
    def one(v):
        """one frame on the map"""
        x, y, ok, on, _ = lay_frame(P, lay, V, v)
        im, s = P.frame(v['clip'], v['idx']), bake.picture(P, 'seg', v['clip'], v['idx'])
        k = max(1, int(lay['cm'] * v['px']))
        im = cv2.resize(im, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA)
        t = P.linear(cv2.remap(im, x / k - .5, y / k - .5, cv2.INTER_LINEAR), v['clip'])
        keep = (t.max(-1) < .95) & (t.max(-1) > .002)
        c = None if s is None else cv2.remap(s, x - .5, y - .5, cv2.INTER_NEAREST)
        return t, ok * keep, on * keep, c
    k, r = len(views), lay['res']
    T, W, A = np.zeros((k, r, r, 3), np.float32), np.zeros((k, r, r), np.float32), np.zeros((k, r, r), np.float32)
    votes = np.zeros((3, r, r), np.float32)
    for j, (t, ok, on, c) in enumerate(threads(one, views)):
        T[j], W[j], A[j] = t, ok, on
        if c is not None:
            votes += np.stack([on * (c == SEG['hair']), on * (c == SEG['cloth']), on])
    return T, W, A, votes


# ---------- 3. light

def flat_lids(B, r=1.75):
    """copy of the head with one smooth sheet over the eyes. The crease of the model is deeper than the real one;
    dividing by its shadow would paint a pale ring round the eye"""
    V, sp = B.V.copy(), bake.sp
    E = np.unique(np.sort(np.concatenate([B.Fs[:, [0, 1]], B.Fs[:, [1, 2]], B.Fs[:, [2, 0]]]), 1), axis=0)
    A = sp.coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(NSKIN,) * 2).tocsr()
    G = sp.eye(NSKIN) - sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    H = (G.T @ G).tocsr()
    d = np.min([np.linalg.norm((V[:NSKIN] - c) * [.78, 1.12, .55], axis=1) for c in B.eye], 0)
    a, b = np.where(d < r)[0], np.where(d >= r)[0]
    V[a] = bake.splu((H[a][:, a] + 1e-6 * sp.eye(len(a))).tocsc()).solve(-(H[a][:, b] @ V[b]))
    return V


def lamps(X, y, w, R, reg=.02):
    """strengths of the soft lamps (all >= 0) that explain the brightness y of skin points. Shine only makes brighter,
    so points brighter than expected count less than darker ones"""
    q = w > .02
    if q.sum() < 300:
        return None
    X, y, w, r = X[q], y[q], w[q], 1.
    m = max(y.mean() * .1, 1e-5)
    for _ in range(4):
        u = np.sqrt(w * r)[:, None]
        G = (X * u).T @ (X * u) / len(y) + reg * X.mean() ** 2 * R
        c = np.linalg.cholesky(G + 1e-9 * np.eye(len(R)))
        l = nnls(c.T, np.linalg.solve(c, (X * u).T @ (y * u[:, 0]) / len(y)))[0]
        p = np.maximum(X @ l, m)
        e = (y - p) / p
        r = np.where(e > 0, 1 / (1 + (e / .10) ** 2), 1 / (1 + (e / .22) ** 2))
    return l


def percentile(R, W, q):
    """weighted percentile over the views (first axis), each colour channel alone; 0 where nothing was seen"""
    o = np.argsort(R, 0)
    w = np.cumsum(np.take_along_axis(np.repeat(W[..., None], R.shape[-1], -1), o, 0), 0)
    k = (w >= q * np.maximum(w[-1:], 1e-9)).argmax(0)
    v = np.take_along_axis(np.take_along_axis(R, o, 0), k[None], 0)[0]
    return np.where(w[-1] > 1e-6, v, 0)


def solve_light(B, lay, T, W, basis, C, fit, rounds=5):
    """light of every view (k,48,3) together with a smooth skin colour all views agree on (median .5 per channel)"""
    K, J, rng = len(T), basis.shape[1], np.random.default_rng(0)
    at = np.flatnonzero(fit)
    s = rng.choice(at, 16000, replace=len(at) < 16000)
    tri, bar = lay['tri'].reshape(-1, 3)[s], lay['bary'].reshape(-1, 3)[s]
    X = sum(basis[np.minimum(tri[:, k], NSKIN - 1)] * bar[:, k, None, None] for k in range(3)).astype(float)
    Y, Ws, pos = T.reshape(K, -1, 3)[:, s].astype(float), W.reshape(K, -1)[:, s], lay['pos'].reshape(-1, 3)[s]
    g = np.exp(8 * (C @ C.T - 1))
    np.fill_diagonal(g, 0)
    R = np.diag(g.sum(1)) - g + .03 * np.eye(J)
    d, i = cKDTree(pos).query(np.concatenate([pos, pos * [-1, 1, 1]]), k=60, workers=4)
    A, l = np.full((len(s), 3), .5), np.zeros((K, J, 3))
    for _ in range(rounds):
        jobs = [(k, c) for k in range(K) for c in range(3)]
        for (k, c), v in zip(jobs, threads(lambda a: lamps(X[..., a[1]] * A[:, a[1], None], Y[a[0], :, a[1]], Ws[a[0]], R), jobs)):
            l[k, :, c] = 0 if v is None else v
        E = np.maximum(np.einsum('njc,kjc->knc', X, l), 1e-5)
        w = Ws ** 2 * (E.mean(2) > .2 * np.median(E.mean(2), 1)[:, None])
        a = percentile(Y / E, w, .40)
        a = np.log(np.maximum(a / np.maximum(np.median(a, 0), 1e-6) * .5, .05))
        g = (w.sum(0) > .1)[i] * np.exp(-(d / .9) ** 2)
        a = (a[i] * g[..., None]).sum(1) / np.maximum(g.sum(1), 1e-6)[:, None]
        a = .5 * (a[:len(s)] + a[len(s):])                       # both halves of a face have nearly the same pigment
        a[(g.sum(1).reshape(2, -1) < .5).any(0)] = np.log(.5)
        m = a.mean(1, keepdims=True)
        A = np.exp(np.log(.5) + .35 * (m - np.median(m)) + .8 * ((a - m) - np.median(a - m, 0)))          # light explains most slow changes
    seen = Ws > .1
    bad = np.median(abs(Y / E / np.maximum(A, .01) - 1)[seen])
    return l, float(bad)


def room_light(l, C):
    """the light of one view as nine numbers per channel in the head frame (bake.sh9), without the head's own shadow"""
    D, n = bake.sphere(256), bake.sphere(200)
    L = np.exp(9 * (D @ C.T - 1))
    I = np.clip(n @ D.T, 0, None) @ (L / L.sum(0)) @ l
    X = bake.sh9(n)
    return np.linalg.solve(X.T @ X + 1e-3 * np.eye(9), X.T @ I)


# ---------- 4. slow colour and hair

def feather(w, s):
    """weights that fade towards the border of what one frame shows, so that no frame ends in an edge"""
    return w * np.clip(blur((w > 0).astype(np.float32), s) * 2 - 1, 0, 1)


def slow_colour(lay, T, W, E):
    """log colour without light that the views agree on: 42nd percentile, below the middle because shine only brightens.
    In the second round every view is first pulled to the common slow colour, which removes the borders between views"""
    W = np.stack([feather(w, .25 / lay['cm']) for w in W])
    R = np.stack([np.log(np.maximum(t, 1e-3)) - np.log(lerp(lay, e) + 1 * ~lay['ok'][..., None]) for t, e in zip(T, E)])
    a = percentile(R, W ** 2, .42)
    for k in range(len(R)):
        R[k] -= mblur(R[k] - a, W[k], .46 / lay['cm'])
    return percentile(R, W ** 2, .42).astype(np.float32), W.sum(0)


def hair_zone(B):
    """cm inside (+) or outside (-) the area where most people have hair, per outer skin vertex; ears are outside"""
    g = B.ict['v'][:NSKIN].astype(float)
    q = ((g[:, 1] > 8.6 - .25 * np.clip(g[:, 2], 0, 9)) | (g[:, 2] < -1.5)) & (g[:, 1] > -4.5)
    q &= ~((g[:, 2] > 5) & (g[:, 1] < 8.3))
    q &= ~((abs(g[:, 0]) > 6.8) & (g[:, 1] < 4) & (g[:, 2] > -3))
    return np.where(q, cKDTree(g[~q]).query(g)[0], -cKDTree(g[q]).query(g)[0])


def hair_marks(B, lay, A, seen, votes, med):
    """per texel: what speaks for hair before looking at colour (0-1), colour and streakiness (4 numbers), and the areas that matter"""
    z, pos, cm = lerp(lay, hair_zone(B)), lay['pos'], lay['cm']
    see = (seen > .05) & lay['ok']
    trust = np.clip(blur(votes[2], .1 / cm) / 2., 0, 1)
    v = trust * blur(votes[0] / np.maximum(votes[2], 1e-3), .1 / cm) + (1 - trust) * (.5 + .4 * np.tanh(z / 3))
    r = np.where(see[..., None], A - med, 0)
    l = r @ LUMA
    rough = np.sqrt(mblur((l - mblur(l, see, .12 / cm)) ** 2, see, .15 / cm))
    X = np.dstack([mblur(r, see, .08 / cm), np.log(rough + .01)])
    part = B.near(lay, B.line(LIP_OUT), *[B.line(i) for i in LIDS + BROWS]) < .7
    front = (pos[..., 2] > B.L[[33, 263], 2].mean() - 1.) & (pos[..., 1] < B.L[[105, 334], 1].mean() + .5)
    low = (pos[..., 1] < B.L[[61, 291], 1].mean()) & (pos[..., 2] > B.L[[127, 356], 2].mean() - .5)
    lobes_ = grow(bake.ears(lay), 1)
    v = np.where(lobes_, np.minimum(v, .15), v)
    return dict(z=z, v=v, X=X, see=see, ban=part | front | low | (z < -5), skin=~part & ~low & ~lobes_)


def hair_maps(B, lays, slows, votes, med):
    """how sure a texel is hair of the head (0-1), for both maps. The class pictures (else the usual hair zone) give the start; then the
    colour and the streakiness of this person's own hair and skin are learned from the sure places and decide the doubtful ones"""
    M = [hair_marks(B, lay, a, seen, v, med) for lay, (a, seen), v in zip(lays, slows, votes)]
    h, split = [m['v'] for m in M], 0.
    step = [max(1, int((lays[1]['cm'] / lay['cm']) ** 2)) for lay in lays]                  # equal areas count equally
    for _ in range(5):
        a = np.concatenate([m['X'][m['see'] & (q > .8) & (m['z'] > .3) & ~m['ban']][::n] for m, q, n in zip(M, h, step)])
        b = np.concatenate([m['X'][m['see'] & (q < .2) & (m['z'] < -.8) & m['skin']][::n] for m, q, n in zip(M, h, step)])
        if min(len(a), len(b)) < 300:
            break
        ma, mb = np.median(a, 0), np.median(b, 0)
        w = np.linalg.solve(np.cov(a.T) * .5 + np.cov(b.T) * .5 + np.eye(4) * .01, ma - mb)
        # hair against skin in standard deviations; the limit lies nearer to skin: thin hair counts
        split = float(np.sqrt((ma - mb) @ w))
        k = np.clip((split - 1) / 1.5, 0, 1)
        h = [np.where(m['ban'], 0, 1 / (1 + np.exp(-(6 * (m['v'] - .5) * (1 - .6 * k * m['see'])
                                                     + k * np.clip((m['X'] - mb * .68 - ma * .32) @ w, -5, 5) * m['see'])))) for m in M]
    out = []
    for lay, m, q in zip(lays, M, h):
        s = ((q > .5) & lay['ok']).astype(np.uint8)
        k = lambda c: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(c / lay['cm']) + 1,) * 2)
        s = cv2.morphologyEx(cv2.morphologyEx(s, cv2.MORPH_OPEN, k(.05)), cv2.MORPH_CLOSE, k(.35)) * ~m['ban']
        lab = cv2.connectedComponents(s)[1]
        deep = np.unique(lab[(m['z'] > 1.2) & (s > 0)])
        s = np.isin(lab, deep[deep > 0]) & lay['ok']
        out.append(blur(grow(s, max(1, int(.13 / lay['cm']))).astype(np.float32), .08 / lay['cm']) * lay['ok'])
    return out, split


# ---------- 5. fine detail

class Fuse:
    """lines the views up on one map against their own mean, in rounds. Flow repairs the last tenths of a millimetre of camera and shape.
    The mean gives the structure of 1-5 mm; what is finer comes from one single frame per place, because a mean of many washes pores out"""
    def __init__(s, P, B, lay, views, E, slow, known):
        """E = light of every view, slow = slow colour, known = where it was measured"""
        s.P, s.B, s.lay, s.views, s.slow, s.known = P, B, lay, views, slow.astype(np.float32), known.astype(np.float32)
        s.E, s.r, s.cm = E, lay['res'], lay['cm']
        s.ref = s.mean = s.locks = None
        s.up = ramp(2.0, 3.6, lay['pos'][..., 1])                # upper face: brows and lids decide whether a frame is calm there
        small = {k: lay[k][::8, ::8] for k in ('pos', 'nrm', 'ok')} | {'Fall': lay['Fall']}
        s.box = [s.find_box(bake.view(small, B.V, v['cam'])[3]) for v in views]

    def find_box(s, vis):
        """part of the map that one view can see"""
        y, x = np.where(vis)
        if len(y) < 20:
            return None
        return slice(max(y.min() - 2, 0) * 8, min(y.max() + 3, s.r // 8) * 8), slice(max(x.min() - 2, 0) * 8,
                                                                                     min(x.max() + 3, s.r // 8) * 8)

    def feat(s, t, m):
        """brightness without its slow part: what the flow compares"""
        l = t @ LUMA
        return l - mblur(l, m, .20 / s.cm)

    def one(s, k, sharp):
        """view k on the map: log colour without light, weight, pixel places, what to subtract, scores"""
        b, v = s.box[k], s.views[k]
        if b is None:
            return None
        lay = {n: s.lay[n][b] for n in ('pos', 'nrm', 'ok', 'tri', 'bary', 'brow')} | {'Fall': s.lay['Fall'], 'V': s.B.V}
        x, y, w, _, _ = lay_frame(s.P, lay, s.B.V, v)
        im = s.P.frame(v['clip'], v['idx'])
        soft = cv2.GaussianBlur(im, (0, 0), .7)
        light = lerp(lay, np.log(s.E[k]))
        look = lambda x, y, how: np.log(np.maximum(s.P.linear(cv2.remap(soft, x - .5, y - .5, how, borderMode=cv2.BORDER_REPLICATE),
                                                              v['clip']), 1e-3))
        t = look(x, y, cv2.INTER_LINEAR)
        m = (w > 0) & (t.max(-1) < -.05)
        w = w * (s.up[b] * v['up'] + (1 - s.up[b]) * v['low'])
        t = t - light
        score = None
        if s.ref is not None:
            ref = s.ref[b]
            f = np.where(m, s.feat(t, m.astype(np.float32)), ref)
            eight = lambda a: np.clip(a / .35 * 127 + 128, 0, 255).astype(np.uint8)
            dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
            dis.setFinestScale(1)
            dis.setPatchSize(12)
            dis.setPatchStride(4)
            fl = mblur(dis.calc(eight(ref), eight(f), None), m + 1e-3, 7.)
            gy, gx = np.mgrid[:t.shape[0], :t.shape[1]].astype(np.float32)
            move = lambda a: cv2.remap(a, gx + fl[..., 0], gy + fl[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            m = m & (move(m.astype(np.float32)) > .99)
            x, y = move(x), move(y)
            t = look(x, y, cv2.INTER_CUBIC) - light
            w = w * m / (1 + (np.hypot(fl[..., 0], fl[..., 1]) / 22.) ** 4)
        else:
            w = w * m
        n = s.slow.shape[0]
        grab = lambda a: size(a, s.r)[b]
        known = grab(s.known)
        cor = mblur(t - grab(s.slow), m * known + 1e-6, .40 / s.cm)
        t = t - cor
        w = feather(w, .15 / s.cm)
        if s.ref is not None:
            q = m.astype(np.float32)
            f = s.feat(t, q)
            g = lambda a: blur(a * q, .35 / s.cm)
            fr, rr, ff = g(f * ref), g(ref * ref) + 1e-5, g(f * f) + 1e-5
            ncc, gain = fr / np.sqrt(rr * ff), np.clip(fr / rr, .2, 1.6)
            w = w * np.clip(ncc - .35, 0, 1) ** 2 * gain ** sharp
            score = (float(np.median(ncc[m])), float(np.median(np.hypot(fl[..., 0], fl[..., 1])[m]))) if m.any() else None
            d = (t - s.mean[b]) @ LUMA
            # shine is brighter: lean to the darker side
            w = w * np.where(d > 0, 1 / (1 + (d / .08) ** 2), 1 / (1 + (d / .16) ** 2))
        if s.locks is not None:
            for area, best in s.locks:
                w = w * (1 - area[b] * (.97 if best != k else 0))
        return b, t.astype(np.float32), w.astype(np.float32), x, y, light + cor, score

    def round(s, sharp, power):
        """one pass over all views: new mean, new weights; returns median likeness and median shift in texels"""
        S0, S1, lock, out = np.zeros((s.r, s.r), np.float32), np.zeros((s.r, s.r, 3), np.float32), Lock(), []
        s.W = np.zeros((len(s.views), s.r // 2, s.r // 2), np.float32)

        def job(k):
            """adds one view to the sums"""
            r = s.one(k, sharp)
            if r is None:
                return
            b, t, w, _, _, _, score = r
            with lock:
                S0[b] += w ** power
                S1[b] += w[..., None] ** power * t
                s.W[k][b[0].start // 2:b[0].stop // 2, b[1].start // 2:b[1].stop // 2] = w[::2, ::2]
                out.append(score)
        threads(job, range(len(s.views)))
        least = np.full(S0.shape, 1e-6, np.float32)
        for area, _ in s.locks or []:                         # where the chosen frame has a gap the others fill it, light as they are
            least *= (1 - .97 * area) ** power
        s.seen = S0 > least
        s.mean = S1 / np.maximum(S0, least * 1e-3)[..., None]
        s.ref = np.where(s.seen, s.feat(np.where(s.seen[..., None], s.mean, 0), s.seen.astype(np.float32)), 0).astype(np.float32)
        q = [a for a in out if a]
        return np.median(q, 0).round(2) if q else (0, 0)

    def lock(s, areas):
        """brows, lips and the like come from one single calm frame: never half of one smile and half of another. From close up no frame
        sees a whole brow, so a second one takes what the first does not see well, with a soft change between the two"""
        s.locks, first = [], []
        for a in areas:
            whole = (a > .5).sum()
            for turn in (0, 1):
                q = a[::2, ::2] > .5
                if turn and q.sum() * 4 < .05 * whole:
                    break
                seen = (s.W[:, q] > 0).mean(1)
                k = int((s.W[:, q].mean(1) * (seen > .85 * seen.max())).argmax())
                w, got = s.W[k], s.W[k][q & (s.W[k] > 0)]
                well = ramp(0, .6 * np.median(got) if len(got) else 1, w)
                well = size(blur(well.astype(np.float32), .10 / s.cm / 2), s.r)
                s.locks.append((a * well, k))
                a = a * (1 - well)
                if not turn:
                    first.append((s.views[k]['clip'], s.views[k]['idx']))
        return first

    def fine(s, res):
        """the finest band at full size, each place from its best frame, soft changes 2 mm wide; also the share of places that have one"""
        n = s.r // 2
        W = np.stack([blur(w, .20 / s.cm / 2) for w in s.W])
        best, top = W.argmax(0), W.max(0)
        q = res // s.r
        out, sure = np.zeros((res, res, 3), np.float32), np.zeros((res, res), np.float32)
        lock = Lock()
        H = np.stack([blur(((best == k) & (top > 1e-4)).astype(np.float32), .06 / s.cm / 2) * (s.W[k] > 0) for k in range(len(W))])
        H /= np.maximum(H.sum(0), 1e-3)

        def job(k):
            """adds the fine detail of one view where it is the chosen one"""
            if H[k].max() < .02:
                return
            b, t, w, x, y, sub, _ = s.one(k, 0)
            ys, xs = np.where(H[k] > .01)
            pad = int(.2 / s.cm)
            c = [slice(max(ys.min() * 2 - pad, b[0].start), min(ys.max() * 2 + pad, b[0].stop)),
                 slice(max(xs.min() * 2 - pad, b[1].start), min(xs.max() * 2 + pad, b[1].stop))]
            i = tuple(slice(a.start - o.start, a.stop - o.start) for a, o in zip(c, b))
            big = lambda a, how=cv2.INTER_LINEAR: cv2.resize(a, ((c[1].stop - c[1].start) * q, (c[0].stop - c[0].start) * q),
                                                             interpolation=how)
            v = s.views[k]
            im = cv2.remap(s.P.frame(v['clip'], v['idx']), big(x[i]) - .5, big(y[i]) - .5, cv2.INTER_LANCZOS4,
                           borderMode=cv2.BORDER_REPLICATE)
            d = np.log(np.maximum(s.P.linear(im, v['clip']), 1e-3)) - big(sub[i])
            m = big((w[i] > 0).astype(np.float32))
            d = (d - mblur(d, m, FINE / s.cm * q)) * m[..., None]
            h = big(size(H[k], s.r)[c[0], c[1]]) * m
            o = tuple(slice(a.start * q, a.stop * q) for a in c)
            with lock:
                out[o] += d * h[..., None]
                sure[o] += h
        threads(job, range(len(W)))
        return out, np.clip(sure, 0, 1), len(np.unique(best[top > 1e-4]))


# ---------- 6. closed lids

def shapes(P, B):
    """the 53 expression shapes: the person's own when the moods step has made them for this head, else the general ones"""
    f = P.p('work', 'moods.npz')
    if os.path.exists(f):
        z = np.load(f)
        if str(z['stamp']) == P.head()['stamp'] and 'ex' in z.files:
            return [str(n) for n in z['ex_names']], z['ex'].astype(float)
    return [str(n) for n in B.ict['ex']], B.ict['E'].astype(float)


def marks(P, clip, idx, cam):
    """the detector's 468 points of one frame in pixels, None when it saw no face"""
    z = P.track(clip)
    k = np.flatnonzero(z['i'] == idx)
    return z['p'][k[0], :468, :2].astype(float) * [cam['w'], cam['h']] if len(k) else None


def pnp(B, p, lens, use):
    """camera of one frame from face points alone; good to 1-2 mm"""
    K = np.array([[lens['f'], 0, lens['cx']], [0, lens['f'], lens['cy']], [0, 0, 1.]])
    q = cv2.undistortImagePoints(p[use][:, None], K, np.array([lens['k1'], 0, 0, 0.]))[:, 0] if lens['k1'] else p[use]
    ok, r, t = cv2.solvePnP(B.L[use], q, K, None, flags=cv2.SOLVEPNP_SQPNP)
    flip = np.diag([1., -1, -1])
    return {**lens, 'R': flip @ cv2.Rodrigues(r)[0], 't': (flip @ t).ravel()}


def pose_shut(P, B, cams, clip, idx, views):
    """head with closed eyes as in one frame: camera and strengths of the lid, brow and cheek shapes, fitted to the face points"""
    lens = cams.get(clip, idx)
    p = marks(P, clip, idx, lens or views[0]['cam'])
    if p is None:
        return None
    lid = np.zeros(468, bool)
    lid[LIDS[0] + LIDS[1]] = True
    U = max(views[0]['cam']['w'], views[0]['cam']['h']) / 3840
    far = lambda q, a, b: np.linalg.norm(q[a] - q[b])
    gap = lambda q: np.array([far(q, 386, 374) / far(q, 263, 362), far(q, 159, 145) / far(q, 33, 133)])
    here, usual_gap = gap(p), []
    off = []                                       # where the detector puts its points on this person, measured on calm frontal views
    for v in sorted(views, key=lambda v: abs(yaw_pitch(v['cam'])[0]))[:7]:
        q, a = marks(P, v['clip'], v['idx'], v['cam']), project(B.L, v['cam'])
        if q is not None:
            off.append((q - a[:, :2]) * a[:, 2:] / v['cam']['f'])
            usual_gap.append(gap(q))
    off = np.median(off, 0) * np.where(lid[:, None], .5, 1) if off else np.zeros((468, 2))
    cam = lens or pnp(B, p, {k: views[0]['cam'][k] for k in ('f', 'k1', 'cx', 'cy', 'w', 'h')}, B.ok & ~lid)
    names, S = shapes(P, B)
    pick = [k for k, n in enumerate(names) if n.startswith(('eyeBlink', 'eyeSquint', 'brow', 'cheekSquint', 'mouthPress', 'mouthSmile',
                                                            'jawOpen'))]
    L = np.stack([(S[k][B.tri] * B.bary[..., None]).sum(1) for k in pick])
    w = np.where(lid, 1.6, 1.) * B.ok
    p = p - off * cam['f'] / project(B.L, cam)[:, 2:]
    # the frame was chosen because the eyes are shut
    usual = np.array([.95 if names[k].startswith('eyeBlink') else 0. for k in pick])
    r0 = cv2.Rodrigues(cam['R'])[0].ravel()
    free = 1. if lens is None else .15             # a solved camera is only touched up

    def camera(x):
        """the camera turned and moved by the first six numbers"""
        return {**cam, 'R': cv2.Rodrigues(r0 + x[:3] * .01)[0], 't': cam['t'] + x[3:6] * [.1, .1, .4]}

    def error(x, firm=.8):
        """distance of the face points, and how far the movement is from the usual one"""
        e = (project(B.L + np.tensordot(x[6:], L, 1), camera(x))[:, :2] - p) * w[:, None] / (8 * U)
        return np.r_[e.ravel(), x[:6] * .1 / free, (x[6:] - usual) * np.where(usual > 0, firm, .8)]
    lo, hi = np.r_[[-40.] * 6, [0.] * len(pick)], np.r_[[40.] * 6, [1.2] * len(pick)]
    x0 = np.r_[np.zeros(6), [.8 if names[k].startswith('eyeBlink') else .05 for k in pick]]
    fit_ = lambda x, firm: least_squares(error, x, loss='soft_l1', bounds=(lo, hi), args=(firm,)).x
    x = fit_(x0, .8)
    err = np.median(np.linalg.norm(error(x)[:936].reshape(-1, 2)[B.ok] * 8 * U, axis=1))
    # half open, or squeezed together so that the lid skin is folded. The detector leaves a gap also between lids that are really shut,
    # so the gap is compared with the open eyes of the same person
    shut = 1 - here / np.maximum(np.median(usual_gap, 0), 1e-6) if usual_gap else np.ones(2)
    if err > 30 * U or min(shut) < .6:
        return None
    x = fit_(x, 15.)                               # the detector leaves a gap between shut lids; the head must have none
    return B.V + np.tensordot(x[6:], S[pick], 1), camera(x), float(err), shut


def light_known(P, B, lay, basis, C, t, w, slow, known):
    """light of one more frame when the skin colour is already known"""
    s = np.flatnonzero((w > .1) & known)
    if len(s) < 2000:
        return None
    s = np.random.default_rng(1).choice(s, 12000)
    tri, bar = lay['tri'].reshape(-1, 3)[s], lay['bary'].reshape(-1, 3)[s]
    X = sum(basis[tri[:, k]] * bar[:, k, None, None] for k in range(3)).astype(float) * np.exp(slow.reshape(-1, 3)[s])[:, None]
    g = np.exp(8 * (C @ C.T - 1))
    np.fill_diagonal(g, 0)
    R = np.diag(g.sum(1)) - g + .03 * np.eye(len(C))
    l = [lamps(X[..., c], t.reshape(-1, 3)[s, c].astype(float), w.ravel()[s], R) for c in range(3)]
    return None if any(a is None for a in l) else np.stack(l, 1)


def closed_lids(P, B, cams, lay, basis, C, views, fuse, slow, known):
    """skin of the closed lids from the frame with shut eyes: log colour without light, and where it was seen; None if not filmed"""
    m = P.index().get('moods', {}).get('shut')
    given = str(P.tune('skin', 'shut', '') or '')                                # 415, or c2:415 for a frame of another clip
    if given:
        m = dict(clip=given.split(':')[0] if ':' in given else m['clip'] if m else 'c2', idx=int(given.split(':')[-1]))
    if not m or P.frame(m['clip'], m['idx']) is None:
        return None
    got = pose_shut(P, B, cams, m['clip'], m['idx'], views)
    if got is None:
        P.warn(f"the frame with closed eyes ({m['clip']} {m['idx']}) could not be fitted: set another with tune.skin.shut")
        return None
    V, cam, err, shut = got
    print(f"      closed eyes: frame {m['clip']} {m['idx']}, points {err:.1f} px, lids shut {shut[0]:.2f} left {shut[1]:.2f} right")
    v = dict(m, cam=cam, px=views[0]['px'], up=1., low=1.)
    pos = bake.place(dict(lay), V)
    x, y, w, on, c = lay_frame(P, pos, V, v)
    look = lambda x, y, how: P.linear(cv2.remap(cv2.GaussianBlur(P.frame(m['clip'], m['idx']), (0, 0), .7), x - .5, y - .5, how), m['clip'])
    far = B.eye_far(lay)
    t = look(x, y, cv2.INTER_LINEAR)
    l = light_known(P, B, lay, basis, C, t, w * (far > 1.9), slow, known)
    if l is None:
        return None
    E = np.einsum('vjc,jc->vc', basis, l)
    light = lerp(lay, np.log(np.maximum(E, .2 * np.median(E, 0))))
    seen = (on > 0) & (c > .12)
    ring = seen & known & (far > 1.3) & (far < 3.2)
    t = np.log(np.maximum(t, 1e-3)) - light
    f = np.where(ring, fuse.feat(t, seen.astype(np.float32)), fuse.ref)
    eight = lambda a: np.clip(a / .3 * 127 + 128, 0, 255).astype(np.uint8)
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    fl = mblur(dis.calc(eight(fuse.ref), eight(f), None), ring + 1e-4, .45 / lay['cm'])        # the ring round the eye moves the lids along
    gy, gx = np.mgrid[:t.shape[0], :t.shape[1]].astype(np.float32)
    move = lambda a: cv2.remap(a, gx + fl[..., 0], gy + fl[..., 1], cv2.INTER_LINEAR)
    seen = move(seen.astype(np.float32)) > .99
    t = np.log(np.maximum(look(move(x), move(y), cv2.INTER_LANCZOS4), 1e-3)) - light
    side = lay['pos'][..., 0] > 0
    for one in (side, ~side):                      # the light under each brow is a little different: every eye is levelled alone
        q = ring & seen & one
        t[one] -= np.median((t - slow)[q], 0) if q.sum() > 200 else 0
    up, low = B.near(lay, *[B.line(i[:9]) for i in LIDS]), B.near(lay, *[B.line(i[8:]) for i in LIDS])
    # only the upper lid is hidden while open
    return t.astype(np.float32), seen * ramp(1.55, 1.15, far) * ramp(.04, .20, low - up) * ramp(.03, .12, up)


# ---------- 7. one clean map

def loose_hair(lay, A, seen, hair):
    """single hairs that hang from the hairline or stand in the sideburns: dark streaks close to the hair, added to the hair map"""
    cm = lay['cm']
    d = np.minimum((A - mblur(A, seen, .20 / cm)) @ LUMA + .05, 0) * seen
    dark = blur(-d, .09 / cm)
    d = np.zeros(hair.shape, np.float32) if hair.max() < .5 else cv2.distanceTransform((hair < .5).astype(np.uint8), cv2.DIST_L2, 5) * cm
    m = ((dark > ramp(0, 1.8, d) * .05 + .015) & (d < 1.8) & (hair.max() > .5) & lay['ok'] & ~bake.ears(lay)) | (hair > .5)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(.12 / cm) + 1,) * 2)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, k)
    lab = cv2.connectedComponents(m)[1]
    m = np.isin(lab, np.unique(lab[(hair > .5)])) & (lab > 0)
    return np.maximum(hair, blur(grow(m, int(.07 / cm) + 1).astype(np.float32), .05 / cm)) * lay['ok']


def brows(B, lay, l, red, seen):
    """where the brows really are: the dark hair near the detector's points, which sit up to 3 mm beside it. l, red = brightness and
    redness against skin: shade under a brow is redder than skin, hair is not. Below the points only 3 mm
    count: the bone throws shade there"""
    out = np.zeros(l.shape, np.float32)
    lid = B.near(lay, *[B.line(i) for i in LIDS])
    for ids in BROWS:
        shape = B.area(lay, ids).astype(np.float32)
        upper, lower = B.near(lay, B.line(ids[:5])), B.near(lay, B.line(ids[5:]))
        around = seen & (lid > .75) & ((shape > 0) | (upper < .75) & (upper < lower) | (lower < .3))
        dark = np.percentile(l[around], 10) if around.sum() > 200 else 0
        if dark < -.25:                           # else very fair brows: the points must do
            m = (around & (l < np.clip(.58 * dark, -.85, -.2)) & (red < .22)).astype(np.uint8)
            for how, size_ in ((cv2.MORPH_OPEN, .05), (cv2.MORPH_CLOSE, .15)):
                m = cv2.morphologyEx(m, how, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(size_ / lay['cm']) | 1,) * 2))
            edge = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
            cv2.drawContours(m, edge, -1, 1, -1)                                    # no windows in a brow
            n, tag, stat, _ = cv2.connectedComponentsWithStats(m)
            big = [k for k in range(1, n) if stat[k, 4] > .15 * stat[1:, 4].max()]
            shape = np.isin(tag, big).astype(np.float32)
        out = np.maximum(out, shape)
    return blur(grow(out > .5, max(1, int(.03 / lay['cm']))).astype(np.float32), .06 / lay['cm'])


def regions(B, lay, ao, hair, seen, A, med):
    """masks (0-1) of the places that need their own treatment, and where the frames can be believed. A = log colour of the mean views"""
    y, ok = lay['pos'][..., 1], lay['ok']
    r = dict(far=B.eye_far(lay), lid=B.near(lay, *[B.line(i) for i in LIDS]), ao=lerp(lay, ao),
             hair=loose_hair(lay, A, seen, size(hair, lay['res'])))
    r['eye'] = B.area(lay, LIDS[0]) | B.area(lay, LIDS[1])
    rim, inner = B.near(lay, B.line(LIP_IN)), B.area(lay, LIP_IN)
    r['lip'] = blur(B.area(lay, LIP_OUT).astype(np.float32), .05 / lay['cm'])
    r['ear'] = np.clip(blur(bake.ears(lay).astype(np.float32), .15 / lay['cm']), 0, 1) * ok
    chin = B.V[B.ict['lm'][:17]]
    k = np.polyfit(chin[:, 2], chin[:, 1], 1)                                   # the jaw as a line seen from the side: below it is neck
    r['neck'] = ramp(-.4, 1.4, np.polyval(k, lay['pos'][..., 2]) - .1 - y) * (1 - r['ear']) * ok
    l = blur(np.where(seen, (A - med) @ LUMA, 0), .03 / lay['cm'])
    red = blur(np.where(seen, (A - med)[..., 0] - (A - med)[..., 2], 0), .05 / lay['cm'])
    r['brow'] = brows(B, lay, l, red, seen) if lay['tile'] == 0 else np.zeros(ok.shape, np.float32)
    nose = np.min([np.linalg.norm(lay['pos'] - B.L[i], axis=2) for i in (2, 98, 327, 97, 326)], 0)
    core = ramp(.46, .14, r['ao']) * (nose < 1.4)
    hole = np.maximum(core, ramp(-.65, -1.1, l) * grow(core > .5, int(.4 / lay['cm'])))
    r['nostril'] = cv2.morphologyEx(hole.astype(np.float32), cv2.MORPH_CLOSE, np.ones((int(.12 / lay['cm']) | 1,) * 2))
    gap = grow((l < -.75) & (rim < .35) & (r['lip'] > .1), int(.04 / lay['cm']) + 1)                # the dark line between the lips
    v = ok & seen & (r['hair'] < .25) & (r['ao'] > .40) & ~r['eye'] & (r['lid'] > .16) & ~inner & (rim > .07) & ~gap & (r['nostril'] < .1)
    thick = lambda c: cv2.morphologyEx(v.astype(np.uint8), cv2.MORPH_OPEN, np.ones((int(c / lay['cm']) | 1,) * 2)) > 0
    r['valid'] = np.where(r['neck'] > .5, thick(.8), thick(.25))                # no slivers
    edge = cv2.distanceTransform(np.pad(ok, 1).astype(np.uint8), cv2.DIST_L2, 5)[1:-1, 1:-1] * lay['cm']
    r['keep'] = feather(r['valid'].astype(np.float32), .14 / lay['cm']) * ramp(.02, .30, edge)
    return r


def bend(x, a, k=1.):
    """keeps small differences (times k) and bends large ones so that they never pass a"""
    return a * np.tanh(k * x / a)


def split(d):
    """difference in log colour -> brightness (h,w,1) and the rest"""
    l = (d @ LUMA)[..., None]
    return l, d - l


def slow_map(B, lays, reg, A, med):
    """slow colour of both maps without holes, seams and left-over shade, and the measured slow colour as it was"""
    lap = bake.laplacian(B.V[:NSKIN], B.Fs)
    S = []
    for a, r, lay in zip(A, reg, lays):            # lips and brows are blurred apart from the skin, else their dark runs into it
        own, s = np.maximum(r['lip'], r['brow']), SLOW / lay['cm']
        k = own[..., None]
        S.append(mblur(a, r['valid'] * (own < .05), s) * (1 - k) + mblur(a, r['valid'] * (own > .4), s) * k)
    got, all_ = [bake.gather(lay, s, r['valid'].astype(np.float32)) for s, r, lay in zip(S, reg, lays)], 0
    all_ = sum(bake.gather(lay, s, lay['ok'].astype(np.float32))[1] for s, lay in zip(S, lays))
    w = got[0][1] + got[1][1]
    val = (got[0][0] + got[1][0]) / np.maximum(w, 1e-9)[:, None]
    share = np.clip(w / np.maximum(all_, 1e-9), 0, 1)
    weight = np.where(share > .25, share * 40, 1e-6)
    fine, wide = bake.spread(lap, val, weight, 3.), bake.spread(lap, val, weight, 260.)
    pale = np.maximum((fine - wide) @ LUMA - .10, 0) * .8                        # a crease divided by too deep a shadow
    out = []
    for lay, r, s in zip(lays, reg, S):
        k = r['keep'][..., None]
        s = (s - lerp(lay, pale)[..., None]) * k + lerp(lay, fine - pale[:, None]) * (1 - k)
        out.append(tone(lay, r, s, med))
    return out, S


def tone(lay, r, s, med):
    """what is left of the light in the slow colour is pressed down; real differences (red nose, pale lids, stubble) stay"""
    cm, ok = lay['cm'], lay['ok'].astype(np.float32)
    own = np.maximum(r['lip'], r['brow'])[..., None]                             # lips and brows differ for a good reason
    calm = ok * (own[..., 0] < .05)
    a, b = mblur(s, calm, .55 / cm), mblur(s, calm, 1.3 / cm)
    l0, c0 = split(b - med)
    l1, c1 = split(a - b)
    l2, c2 = split(s - a)
    neck, ear = r['neck'][..., None], r['ear'][..., None]
    face = bend(l0, .26, .75) + bend(c0, .16, .9)
    n = bend(l0, .12, .5) + bend(c0, .05, .5) + np.float32([0, -.02, -.02])
    e = bend(l0, .20, .5) + bend(c0, .10, .6) + np.float32([.02, -.05, -.04])
    even = med + face * (1 - neck) * (1 - ear) + n * neck + e * ear * (1 - neck)
    even = even + bend(l1, .16, .8) + bend(c1, .08, .8) + bend(l2, .075, .6) + bend(c2, .035, .5)
    lip = med + np.clip(l0 + l1 + l2, -2.2, .2) + c0 + c1 + c2
    s = even * (1 - own) + lip * own
    dim = (.5 * ramp(.75, .40, r['ao']) * (1 - own[..., 0]))[..., None]          # hollows: colour measured in the dark is weak
    l, c = split(s - med)
    s = med + l + c * (1 - dim)
    zone = ramp(2.5, 1.5, r['far'])[..., None] * (1 - r['brow'][..., None])      # round the eyes light is hardest to remove
    ring = np.median(s[(r['far'] > 2.) & (r['far'] < 2.9) & (r['hair'] < .1) & (r['brow'] < .1)], 0) if (r['far'] < 2.5).any() else med
    l, c = split(s - ring)
    return (s * (1 - zone) + (ring + bend(l, .14, .8) + bend(c, .06, .6)) * zone).astype(np.float32)


def special(lay, r, s, med, lids):
    """upper lids from the closed eyes, dark nostrils, inner lips, scalp under the hair"""
    if lids is not None:
        t, m = lids
        low = mblur(t, m > .05, .10 / lay['cm'])
        l, c = split(low - s)
        s = s + (bend(l, .16, .7) + bend(c, .06, .5)) * m[..., None]
    rim = (ramp(.12, .02, r['lid']) * (r['far'] < 2))[..., None]
    s = s + rim * np.float32([.02, -.16, -.13])                                  # the edge of a lid is redder
    n = blur(r['nostril'], .06 / lay['cm'])[..., None]
    s = s * (1 - n) + (med + np.float32([-1.55, -1.95, -1.90])) * n
    k = ramp(.3, .95, blur(r['hair'], .35 / lay['cm']))[..., None] * .85
    return s * (1 - k) + (.5 * s + .5 * med + np.float32([-.11, -.10, -.08])) * k


def unfold(lay, r, d):
    """(brightness to take away, share of colour to keep) that takes the lines of folded lid skin out of the detail d: the frames show them
    where the
    lid was at that moment, the head makes its own. Long dark lines only, pores and spots are too small to be touched"""
    zone = ramp(2.3, 1.7, r['far']) * (1 - r['brow']) * ramp(-.25, .05,
                                                             lay['pos'][..., 1] - np.interp(lay['pos'][..., 0], *lay['eye_line']))
    x = blur((d @ LUMA).astype(np.float32), .025 / lay['cm'])
    disc = lambda cm: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(cm / lay['cm']) | 1,) * 2)
    line = ramp(.025, .06, cv2.morphologyEx(x, cv2.MORPH_CLOSE, disc(.26)) - x) * zone
    k = np.clip(blur(cv2.dilate(line, disc(.24)), .05 / lay['cm']), 0, 1)        # the line with the pale halo that the band filter gives it
    return x * k, 1 - .85 * k


def detail_map(lay, r, F, S, fine, sure, lids, patch):
    """everything finer than SLOW at full size: measured where frames show clear skin, else the person's own cheek grain. Also the
    share that is measured"""
    res = fine.shape[0]
    m = r['valid'].astype(np.float32)
    mid = (mblur(np.where(F.seen[..., None], F.mean, 0), m, FINE / lay['cm']) - S) * m[..., None]
    if lids is not None:
        t, m = lids
        q = (m > .02).astype(np.float32)
        d = mblur(t, q, .02 / lay['cm']) - mblur(t, q, .16 / lay['cm'])
        mid = mid * (1 - m[..., None]) + (d * .8) * m[..., None]
    l, c = split(mid)
    keep = np.maximum(r['keep'], 0 if lids is None else lids[1])
    own = np.maximum(r['lip'], r['brow'])[..., None]
    # folds get their dark from the shape
    deep = (.12 + .33 * ramp(.45, .85, r['ao']) * ramp(1.6, 2.6, r['far']))[..., None]
    l = np.where(l > 0, bend(l, .06, .8), bend(l, deep, 1.)) * (1 - own) + l * own
    calm = (.04 + .12 * ramp(1.4, 2.2, r['far']))[..., None]                     # no orange lines in the folds of the lids
    mid = l + bend(c, .16, 1.) * own + bend(c, calm, 1.) * (1 - own)
    big = lambda a: size(a, res)
    k = big(keep) * sure * big(ramp(.16, .34, r['lid']) * (1 if lids is None else 1 - lids[1]))
    out = np.dstack([big(mid[..., j]) for j in range(3)]) * big(keep)[..., None]
    l, c = split(fine)
    l = np.where(l > .11, .11 + (l - .11) * .15, l)                              # small burnt points of shine
    out += (l + bend(c, .10, .7)) * k[..., None]
    if 'eye_line' in lay:
        less, colour = unfold(lay, r, np.dstack([size(out[..., j], lay['res']) for j in range(3)]))
        l, c = split(out)
        out = l - big(less)[..., None] + c * big(colour)[..., None]
    if patch is not None:
        step = max(1, round(lay['cm'] * lay['res'] / res / patch[1]))            # the back of the head has larger texels
        p = patch[0] if step < 2 else cv2.resize(patch[0], None, fx=1 / step, fy=1 / step, interpolation=cv2.INTER_AREA)
        out += bake.tile_random(p, res, 3 + lay['tile']) * np.sqrt(np.clip(1 - k * k, 0,
                                                                           1))[..., None] * big(lay['ok'].astype(np.float32))[..., None]
    return out, k


def own_grain(lay, r, F, fine, sure):
    """endless patch of the person's own cheek: skin finer than 1.2 mm. None when no clean cheek was seen"""
    res = fine.shape[0]
    m = (F.seen & r['valid']).astype(np.float32)
    mid = mblur(F.mean, m, FINE / lay['cm']) - mblur(F.mean, m, .12 / lay['cm'])
    d = fine + np.dstack([size(mid[..., j], res) for j in range(3)])
    y, z = lay['pos'][..., 1], lay['pos'][..., 2]
    good = r['valid'] & (r['keep'] > .95) & (r['far'] > 2.4) & (z > 2)
    good &= (r['lip'] < .01) & (r['neck'] < .05) & (r['ear'] < .01) & (r['brow'] < .01)
    good &= y > F.B.L[[61, 291], 1].mean()                                       # above the beard
    good = size(good.astype(np.float32), res) * sure > .97
    p = bake.quilt(np.clip(d, -.3, .16), good)
    return None if p is None else (p - p.mean((0, 1)), lay['cm'] * lay['res'] / res)


def relief(lay, r, d, strength, level=None):
    """pores and lines are darker, so darkness is read as depth: normal map (BGR, green up), roughness (8 bit), level used"""
    res = d.shape[0]
    cm = lay['cm'] * lay['res'] / res
    h = d @ LUMA
    h = cv2.GaussianBlur(h, (0, 0), .55) - cv2.GaussianBlur(h, (0, 0), .032 / cm + .6)
    h = np.clip(h, -.09, .07)
    big = lambda a: size(a.astype(np.float32), res)
    soft = (1 - .9 * big(np.maximum(r['hair'], r['brow'] * .8))) * (1 - .4 * big(ramp(1.5, 1.1, r['far'])))
    gx, gy = cv2.Sobel(h, cv2.CV_32F, 1, 0) / 8, cv2.Sobel(h, cv2.CV_32F, 0, 1) / 8
    if level is None:                             # soft videos show weak pores: bring the slope of the cheek to a usual one, at most x 2
        q = big((r['keep'] > .95) & (r['far'] > 2.4) & (r['lip'] < .01) & (r['neck'] < .05) & (r['hair'] < .02)) > .9
        level = DEPTH / cm * float(np.clip(.115 / max(DEPTH / cm * np.sqrt((gx[q] ** 2 + gy[q] ** 2).mean()), 1e-6), .5,
                                           2)) if q.sum() > 1000 else DEPTH / cm
        level *= cm
    k = level / cm * strength * soft
    n = np.dstack([np.ones_like(gx), gy * k, -gx * k])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    x, y = big(lay['pos'][..., 0]), big(lay['pos'][..., 1])
    top, tip = lay['brow_y'] + 1.8, lay['tip_y']
    rough = .56 - .07 * np.exp(-((x / 3.) ** 2 + ((y - top) / 2.5) ** 2)) - .10 * np.exp(-((x / 1.5) ** 2 + ((y - tip) / 2.2) ** 2))
    rough = rough - .14 * big(r['lip']) + .12 * big(r['hair']) - .05 * np.clip(h / .06, -1, 1)
    return np.clip(n * 127.5 + 128, 0, 255).astype(np.uint8), np.clip(rough * 255, 0, 255).astype(np.uint8), level


# ---------- 8. level, check, sheet

def skin_level(P, med, E):
    """colour of the lit cheek against white paper: this fixes how light the skin is. Exposure is the phone's choice, so the brightness
    is only a careful guess and kept inside what skin can have"""
    skin = np.exp(med) * np.median(np.percentile(E[:, :9409], 90, axis=1), 0)
    l = float(skin @ [.2126, .7152, .0722])
    skin = skin * np.clip(l, .05, .40) / l * P.tune('skin', 'level', 1.)
    rg, gb = skin[0] / skin[1], skin[1] / skin[2]
    if not (1.15 < rg < 2.9 and 1.0 < gb < 2.3):
        P.warn(f'skin colour {skin.round(2)} is unusual (red/green {rg:.2f}, green/blue {gb:.2f}): coloured light or a screen nearby? '
               'A clip by the window in daylight would cure it')
        skin = np.array([skin[1] * np.clip(rg, 1.15, 2.9), skin[1], skin[1] / np.clip(gb, 1.0, 2.3)])
    return skin


def drawing(B):
    """triangles and corner UV for the software picture: skin and eyeballs"""
    F, uv = bake.skin_faces(B.ict)
    eyes = bake.tris(B.ict['f'][(B.ict['f'][:, 0] >= EYE_L.start) & (B.ict['f'][:, 0] < EYE_R.stop)])
    return np.concatenate([F, eyes]), np.concatenate([uv, np.full((len(eyes), 3, 2), [9.5, .5])])


def held_out(P, B, cams, views, E, albedo, r, lay, med, skin):
    """the finished skin against frames that were not used: light from the nearest used view, one brightness factor, nothing else"""
    F, uv = drawing(B)
    used = {(v['clip'], v['idx'] + k) for v in views for k in range(-3, 4)}
    rest = [f for f in P.index()['frames'] if cams.get(f['clip'], f['idx']) and f['mood'] is None and {'skin', 'shape'} & set(f['use'])]
    rest = [f for f in rest if (f['clip'], f['idx']) not in used]
    own = {f['clip'] for f in P.frames('skin')} or {v['clip'] for v in views}    # a clip with another light says nothing about the skin
    held = [f for f in rest if f['clip'] in own]
    other = [f for f in rest if f['clip'] not in own and f['hold']]
    at = lambda c: np.array(yaw_pitch(c))
    far = lambda f, w: np.hypot(*(at(cams.get(f['clip'], f['idx'])) - w)) - 8 * f['hold']
    rows, errs = [], []
    if not held:
        return rows, errs
    want = [min(held, key=lambda f: far(f, w)) for w in ((0, 0), (45, 0), (-45, 0), (0, 25), (0, -20))]
    want += [min(other, key=lambda f: far(f, (0, 0)))] if other else []
    want = [f for k, f in enumerate(want) if f not in want[:k]]
    tex = {t: cv2.cvtColor((srgb(a) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR) for t, a in enumerate(albedo)}
    small = np.dstack([size(albedo[0][..., c], lay['res']) for c in range(3)])
    calm = r['valid'] & (r['keep'] > .9) & (r['lip'] < .01) & (r['brow'] < .01) & (r['far'] > 1.8) & (r['neck'] < .05) & (r['ear'] < .01)
    calm &= lay['pos'][..., 1] < B.L[[33, 263], 1].mean()
    for f in want:
        cam = cams.get(f['clip'], f['idx'])
        k = min(range(len(views)), key=lambda k: np.hypot(*(at(cam) - at(views[k]['cam']))) + 40 * (views[k]['clip'] != f['clip']))
        light = E[k] * np.exp(med) / skin
        t, w = bake.sample(P, lay, B.V, cam, f['clip'], f['idx'])
        if t is None:
            continue
        model = small * lerp(lay, light)
        q = calm & (w > .45) & (t.max(-1) < .95)
        gain, tone = 1., None
        if q.sum() > 500:
            ratio = t[q] / np.maximum(model[q], 1e-4)
            gain = float(np.median(ratio @ np.float32([.2126, .7152, .0722])))
            tone = np.median(ratio, 0) / gain - 1
            errs.append((dict(f, own=f['clip'] in own), tone, float(np.median(abs(ratio.mean(1) / gain - 1)))))
        shade = np.concatenate([light, np.tile(np.median(light, 0) * .8, (len(B.V) - NSKIN, 1))]) * gain
        z = 620 / max(cam['w'], cam['h'])
        pic = bake.soft_render(B.V, F, uv, tex, cam, z, shade)
        photo = fit(P.frame(f['clip'], f['idx']), pic.shape[0])[:, :pic.shape[1]]
        diff = np.clip((pic.astype(float) - photo) * 1.5 + 128, 0, 255).astype(np.uint8)
        diff[(pic == 0).all(2)] = 128
        p = project(B.L[[10, 152, 127, 356]], cam, z)
        x0, x1, y0, y1 = p[:, 0].min(), p[:, 0].max(), p[:, 1].min(), p[:, 1].max()
        c = slice(max(0, int(y0 - 40)), int(y1 + 30)), slice(max(0, int(x0 - 40)), int(x1 + 40))
        rows.append((f, [a[c] for a in (photo, pic, diff)], shade, cam))
    return rows, errs


def close_up(P, B, albedo, row, n=1000):
    """cheek of one held-out frame at full size, photo beside the finished map"""
    f, _, shade, cam = row
    F, uv = drawing(B)
    e = -cam['R'].T @ cam['t']
    side = max((50, 280), key=lambda i: (e - B.L[i]) @ B.N[cKDTree(B.V[:NSKIN]).query(B.L[i])[1]] / np.linalg.norm(e - B.L[i]))
    x, y = project(B.L[[side]], cam)[0, :2]
    x0, y0 = int(np.clip(x - n / 2, 0, cam['w'] - n)), int(np.clip(y - n / 2, 0, cam['h'] - n))
    tex = {t: cv2.cvtColor((srgb(a) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR) for t, a in enumerate(albedo)}
    pic = bake.soft_render(B.V, F, uv, tex, {**cam, 'cx': cam['cx'] - x0, 'cy': cam['cy'] - y0, 'w': n, 'h': n}, 1., shade)
    return [P.frame(f['clip'], f['idx'])[y0:y0 + n, x0:x0 + n], pic]


def judge(P, reg, lay, cover, errs, albedo):
    """the gate: enough of the face seen, right colour on unseen frames, nothing burnt; a side that was never lit is named"""
    r, pos = reg[0], lay['pos']
    face = lay['ok'] & (r['hair'] < .3) & (r['ear'] < .1) & (r['neck'] < .5) & ~r['eye'] & (r['far'] > 1.) & (r['nostril'] < .2)
    c = size(cover, lay['res'])
    share, left, right = [float(c[face & q].mean()) for q in (pos[..., 0] < 99, pos[..., 0] > 1, pos[..., 0] < -1)]
    print(f'      measured skin: {share:.0%} of the face (left {left:.0%}, right {right:.0%})')
    if share < .60 or min(left, right) < .40:
        side = 'left' if left < right else 'right'
        raise Stop(f'only {share:.0%} of the face could be measured, the {side} side is the weak one',
                   'One side of the face was in shadow or not filmed. Please turn that side to the window and film clip 1 again.')
    if share < .80:
        P.warn(f'only {share:.0%} of the face is measured, the rest is filled with your own cheek')
        P.guess('skin', f'{1 - share:.0%} of the facial skin was not seen clearly and is filled in from the cheek')
    for f, tone, rest in errs:
        bad = abs(tone).max() > .10
        text = ' '.join(f'{x:+.0%}' for x in tone)
        kind = 'other light, not judged:' if not f['own'] else 'kept out of every step:' if f['hold'] else 'not used for the skin:'
        print(f"      {kind} {f['clip']} {f['idx']}: cheek colour {text} (R G B), left-over unevenness {rest:.0%}")
        if bad and f['own']:
            P.warn(f"the cheek is off by {abs(tone).max():.0%} on {f['clip']} {f['idx']}: other light there, or a coloured lamp")
    if max(float(a.max()) for a in albedo) > .95:
        P.warn('some skin is lighter than paper: look for white spots in the map')
    return dict(share=share, left=left, right=right, tone=[[float(x) for x in e[1]] for e in errs if e[0]['own']],
                held=sum(bool(e[0]['own'] and e[0]['hold']) for e in errs),
                other={e[0]['clip']: float(abs(e[1]).max()) for e in errs if not e[0]['own']})


# ---------- the step

def run(P, o):
    """makes the skin maps; see the top of this file for the order"""
    t0 = time.time()
    P.need('cams.npz', 'head.npz', 'frames.json')
    B, cams = Body(P), P.cams()
    say = lambda text: print(f'      {time.time() - t0:4.0f} s  {text}', flush=True)
    views = choose(P, B, cams, P.tune('skin', 'views', 24 if o.fast else 48))
    px = float(np.median([v['cam']['f'] / max(-(v['cam']['R'] @ [0, 0, 9.] + v['cam']['t'])[2], 1) for v in views]))
    for v in views:
        v['px'] = px
    say(f"{len(views)} frames, {px:.0f} pixels per cm of skin")
    if px < 60:
        P.warn('the face is small in the frames: pores cannot be seen. Film closer (30 cm) or in 4K')

    for lay in B.lay:
        brow_zone(B, lay)
    settle_brows(P, B, B.lay[0], *stack(P, B.lay[0], B.V, views)[:2], views)
    stacks = [stack(P, lay, B.V, views) for lay in B.lay]
    basis, ao, C = bake.light_basis(flat_lids(B), B.F)
    lay, (T, W, _, votes) = B.lay[0], stacks[0]
    sure = votes[0] / np.maximum(votes[2], 1e-3) < .3
    y, z = lay['pos'][..., 1], lay['pos'][..., 2]
    base = lay['ok'] & (W.sum(0) > .5) & (lerp(lay, ao) > .4) & (B.near(lay, *[B.line(i) for i in LIDS]) > .65)
    base &= (B.near(lay, *[B.line(i) for i in BROWS]) > .6) & (B.near(lay, B.line(LIP_OUT)) > .45) & (y > B.L[152, 1] - 1.5)
    rel = np.log(np.maximum((T * W[..., None]).sum(0) / np.maximum(W.sum(0), 1e-6)[..., None], 1e-4))
    rel -= np.median(rel[base & (z > B.L[[33, 263], 2].mean() - 2)], 0)
    fit_ = grow(base & (rel[..., 0] - rel[..., 2] > -.3) & (rel @ LUMA > -.7) & sure, -3)
    if fit_.sum() < 4000:
        raise Stop('too little clear skin in the frames to find the light',
                   'Please film clip 1 again without a cap, scarf or hand in front of the face, in soft light from the front.')
    l, miss = solve_light(B, lay, T, W, basis, C, fit_)
    E = np.einsum('vjc,kjc->kvc', basis, l.astype(np.float32))
    E = np.maximum(E, .16 * np.median(E, 1, keepdims=True))
    say(f'light of every frame found, left-over {miss:.0%}')

    slows = [slow_colour(lay, S[0], S[1], E) for lay, S in zip(B.lay, stacks)]
    q = fit_ & (slows[0][1] > .3)
    med = np.median(slows[0][0][q], 0)
    hair, apart = hair_maps(B, B.lay, slows, [S[3] for S in stacks], med)
    del stacks, T, W
    say('slow colour; ' + (f'hair differs from skin by {apart:.1f} (under 1.5: light or shaved hair)' if apart
                           else 'hair as in the class pictures'))

    res, fused = (2048, 1024) if o.fast else (4096, 2048), []
    for t in (0, 1):
        lay = bake.layout(B.ict, B.V, t, WORK // (1 + t))
        brow_zone(B, lay)
        if t == 0:
            lay['eye_line'] = [B.L[[33, 133, 362, 263], j] for j in (0, 1)]      # corners of the eyes from the person's right to the left
        lay['brow_y'], lay['tip_y'] = B.L[[105, 334], 1].mean(), B.L[4, 1]
        small = B.lay[t]
        moving = B.near(small, *[B.line(i) for i in BROWS]) < .8                 # brows and lips are not at one place in all frames
        moving |= (B.near(small, B.line(LIP_OUT)) < .2) | B.area(small, LIP_OUT) | (B.eye_far(small) < 1.2)
        known = (slows[t][1] > .3) & (lerp(small, ao) > .35) & (hair[t] < .2) & ~moving
        F = Fuse(P, B, lay, views, E, slows[t][0], known)
        F.round(0, 1)
        F.round(1, 1)
        F.round(3, 1.5)
        if t == 0:
            best = F.lock([ramp(.75, .35, B.near(lay, B.line(i))) for i in BROWS] + [ramp(.5, .2,
                                                                                          B.near(lay, B.line(LIP_OUT), B.line(LIP_IN)))])
        like, shift = F.round(6, 2)
        fine, sure = F.fine(res[t])[:2]
        if t == 0:
            say(f'detail: likeness {like:.2f} (good > .6), views moved by {shift * lay["cm"] * 10:.1f} mm (good < 1)')
            print(f"      right brow, left brow, lips from {', '.join(f'{c} {i}' for c, i in best)}")
            if like < .5:
                P.warn('the frames do not agree in their fine structure: blurred frames, or cameras and head are not good enough yet')
        fused.append((lay, F, fine, sure, known))

    A = [np.where(F.seen[..., None], F.mean, 0) for _, F, _, _, _ in fused]
    lays = [f[0] for f in fused]
    reg = [regions(B, lay, ao, h, F.seen, a, med) for (lay, F, _, _, _), h, a in zip(fused, hair, A)]
    big = lambda a, n: np.dstack([size(a[..., c], n) for c in range(3)])
    lids = closed_lids(P, B, cams, lays[0], basis, C, views, fused[0][1], big(slows[0][0], WORK),
                       size(fused[0][4].astype(np.float32), WORK) > .5)
    if lids is None:
        P.guess('skin', 'the skin of the closed upper lids was not filmed: colour from around the eye, grain from the cheek')
    slow, raw = slow_map(B, lays, reg, A, med)
    even = P.tune('skin', 'even', 1.)
    slow = [s * even + (r_ * r['keep'][..., None] + s * (1 - r['keep'][..., None])) * (1 - even) for s, r_, r in zip(slow, raw, reg)]
    slow = [special(lay, r, s, med, li) for lay, r, s, li in zip(lays, reg, slow, (lids, None))]
    skin = skin_level(P, med, E)
    patch = own_grain(lays[0], reg[0], fused[0][1], fused[0][2], fused[0][3])
    if patch is None:
        P.warn('no clean piece of cheek for the grain: unseen places stay smooth')
    say('lids, slow colour and grain')

    albedo, covers, level = [], [], None
    for t, name in enumerate(('face', 'head')):
        lay, F, fine, sure, _ = fused[t]
        d, k = detail_map(lay, reg[t], F, raw[t], fine, sure, (lids, None)[t], patch)
        a = np.minimum(np.exp(big(slow[t], res[t]) + d - med) * skin, 1).astype(np.float32)
        a = bleed(a, size(lay['ok'].astype(np.float32), res[t]) > .5)
        n, r, level = relief(lay, reg[t], d, P.tune('skin', 'relief', 1.), level)
        cv2.imwrite(P.w('tex', name + '_albedo.png'), (srgb(a)[..., ::-1] * 255 + .5).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 3])
        cv2.imwrite(P.w('tex', name + '_normal.png'), n, [cv2.IMWRITE_PNG_COMPRESSION, 3])
        cv2.imwrite(P.w('tex', name + '_rough.png'), size(r.astype(np.float32), res[t] // 2).astype(np.uint8))
        cv2.imwrite(P.w('tex', name + '_cover.png'), (size(k, res[t] // 4) * 255).astype(np.uint8))
        albedo.append(a)
        covers.append(k)
    say('maps written')

    rows, errs = held_out(P, B, cams, views, E, albedo, reg[0], lays[0], med, skin)
    show = [cv2.cvtColor((srgb(big(a, 1200)) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR) for a in albedo]
    cov = cv2.applyColorMap((size(covers[0], 1200) * 255).astype(np.uint8), cv2.COLORMAP_VIRIDIS)
    sheet = [show + [cov], [fit(p, 700) for r in rows[:3] for p in r[1]]]
    if rows:
        sheet.append(close_up(P, B, albedo, rows[0]) + [cv2.imread(P.w('tex', 'face_normal.png'))[1700:2700, 800:1800]])
    P.sheet('skin', [r for r in sheet if r], 1900)

    front = min(range(len(views)), key=lambda k: np.hypot(*yaw_pitch(views[k]['cam'])))
    sh = room_light(l[front], C) * np.exp(med) / skin
    lip = np.exp(np.median(slow[0][(reg[0]['lip'] > .9) & reg[0]['valid']], 0) - med) if (reg[0]['lip'] > .9).any() else np.array([.86, .54,
                                                                                                                                   .65])
    names = np.array([v['clip'] for v in views]), np.array([v['idx'] for v in views])
    np.savez(P.w('light.npz'), clip=names[0], idx=names[1], stamp=P.head()['stamp'],
             sh=np.stack([room_light(x, C) * np.exp(med) / skin for x in l]).astype(np.float32))
    P.set_look('skin', skin=[round(float(x), 4) for x in skin], lip=[round(float(x), 3) for x in lip], sh=np.round(sh, 4).tolist())
    note = judge(P, reg, lays[0], covers[0], errs, albedo)
    write_json(P.w('skin.json'), dict(stamp=P.head()['stamp'], views=[f"{v['clip']}:{v['idx']}" for v in views], light=miss, **note))
    say(f'skin colour {skin.round(3)} against white paper')
    print('NEXT  eyes')
