"""head: the person's own head shape at rest. Identity, wrap, outline, eyes, lids, lips, neck, then frozen with a stamp."""
import hashlib
import json
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import scipy.sparse as sp
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
import flow
import outline
from anatomy import BALL_R, BROW, IRIS, IRIS_CM, IRIS_Z, LIDS, LIP_IN_LO, LIP_IN_UP, LIPS, LOWER, OVAL, UPPER, Ball, binding, fade
from core import Bend, normals, project, rays, umeyama
from shapes import pull
from project import EYE_L, EYE_R, GUMS, NS, NSKIN, SEG, TEETH_LO, Cams, Stop, stamp, yaw_pitch

NEEDS = ['frames.json', 'cams.npz', 'points.npz']
MAKES = ['head.npz', 'cams.npz']
HEAD = False
ONE = np.eye(3)


def args(parser):
    """options of this step"""
    parser.add_argument('--again', action='store_true', help='make a new head although others already build on the frozen one')
    parser.add_argument('--no-scan', action='store_true', help='leave the Object Capture result out')


# ---------- everything measured, moved together into the frame of the head ----------
class World:
    """cameras, skin points and landmarks. They move by one similarity; the head model stays where ICT puts it"""

    def __init__(s, P, scan=True):
        """loads cameras, skin points, scan and landmarks of the project"""
        s.P, s.cams = P, Cams(source(P))
        s.a = s.cams.a
        s.a['R'], s.a['t'] = s.a['R'].astype(float), s.a['t'].astype(float)
        z = np.load(P.w('points.npz'))
        s.X, s.sd, s.scan = z['X'].astype(float), np.maximum(z['sd'].astype(float), .02), False
        f = P.p('work', 'scan.npz')
        if scan and os.path.exists(f):
            z = np.load(f)
            V = calm_mesh(z['V'].astype(float), z['F'])          # it lies in the frame of the skin points already
            V = V[cKDTree(s.X).query(V, k=5)[0][:, -1] < .35]  # what no skin point confirms is filled up, mostly under hair
            s.X, s.sd, s.scan = np.r_[V, s.X], np.r_[np.full(len(V), .04), s.sd], True
        s.k, s.Q, s.t = 1., ONE.copy(), np.zeros(3)
        s.rays()

    def rays(s):
        """detector points of all solved frames as rays, with the reasons not to trust some of them"""
        s.rows, C, D, score = [], [], [], []
        mood = {(f['clip'], f['idx']) for f in s.P.index()['frames'] if f['mood']}
        trk = {c: s.P.track(c) for c in sorted({str(x) for x in s.a['clip']}) if os.path.exists(s.P.p('work', 'trk', c + '.npz'))}
        for q in range(len(s.cams)):
            r = s.cams.row(q)
            T = trk.get(r['clip'])
            j = np.where(T['i'] == r['idx'])[0] if T and (r['clip'], r['idx']) not in mood else []
            if len(j):
                c, d = rays(T['p'][j[0]][:, :2] * [r['w'], r['h']], r)
                s.rows.append(q)
                C.append(c)
                D.append(d)
                score.append(T['b'][j[0]])
        if len(s.rows) < 12:
            raise Stop('too few solved frames show the face from the front', 'Film clip 1 again: calm face, phone slowly from ear to ear.')
        s.C, s.D, s.b = np.array(C), np.array(D), np.array(score)

    def leave(s, out):
        """goes on without these cameras (numbers of rows)"""
        keep = [q for q in range(len(s.cams)) if q not in set(out)]
        s.cams = Cams.pack([s.cams.row(q) for q in keep], s.a['err'][keep], s.a['hold'][keep])
        s.a = s.cams.a
        s.rays()

    def move(s, k, Q, t):
        """x -> k Q x + t for everything that was measured"""
        s.X, s.C, s.D = k * s.X @ Q.T + t, k * s.C @ Q.T + t, s.D @ Q.T
        s.sd = s.sd * k
        s.a['R'] = s.a['R'] @ Q.T
        s.a['t'] = k * s.a['t'] - np.einsum('nij,j->ni', s.a['R'], t)
        s.k, s.Q, s.t = k * s.k, Q @ s.Q, k * Q @ s.t + t

    def row(s, q):
        """camera of one solved frame"""
        return s.cams.row(q)


def source(P):
    """the cameras as the step `cameras` wrote them, also when this step has already replaced them by its own"""
    f, g, note = P.w('cams.npz'), P.w('cams_in.npz'), P.w('cams_in.json')
    sha = lambda x: hashlib.sha1(open(x, 'rb').read()).hexdigest()
    if not (os.path.exists(note) and json.load(open(note))['out'] == sha(f)):
        shutil.copy(f, g)
    return g


def calm_mesh(V, F, rounds=12):
    """scan without its fine bumps (Taubin smoothing keeps the size)"""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    n = len(V)
    A = sp.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    A.data[:] = 1
    L = sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A - sp.eye(n)
    for _ in range(rounds):
        V = V + .5 * (L @ V)
        V = V - .52 * (L @ V)
    return V


# ---------- 1 landmarks ----------
def meet(C, D, w, rounds=15):
    """points nearest to many rays, wrong rays fade out -> X (n,3), spread cm (n,)"""
    M = ONE - D[..., :, None] * D[..., None, :]
    q, X = w.copy(), None
    for _ in range(rounds):
        H = np.einsum('fn,fnij->nij', q, M) + 1e-9 * ONE
        X = np.linalg.solve(H, np.einsum('fn,fnij,fj->ni', q, M, C)[..., None])[..., 0]
        e = np.linalg.norm(np.einsum('fnij,fnj->fni', M, X - C[:, None]), axis=2)
        s = np.array([np.median(e[w[:, k] > .1, k]) if (w[:, k] > .1).sum() > 3 else 9. for k in range(e.shape[1])])
        q = w / (1 + (e / (s + 1e-3)) ** 2)
    return X, s


def broad_normals(A, V, X, k=80):
    """direction of the surface around X; edges of lids and lips have wild normals of their own"""
    N = normals(V[:NS], A.skin)[cKDTree(V[:6706]).query(X, k=k)[1]].sum(1)
    return N / np.linalg.norm(N, axis=1, keepdims=True)


def landmarks(W, A, V, bind):
    """the 468 face points and the two iris centres in 3D; lids only from frames in which the lids are relaxed"""
    tri, bary = bind
    N = broad_normals(A, V, (V[tri] * bary[..., None]).sum(1))
    N[LIDS + LIPS] = 0, 0, 1  # the edges of lids and lips turn inwards, yet they are seen from the front
    w = np.zeros((len(W.C), 478))
    w[:, :468] = np.clip((-np.einsum('fnj,nj->fn', W.D[:, :468], N) - .35) / .4, 0, 1)
    look = np.array([-W.D[f, 1] for f in range(len(W.C))])                       # direction to the camera at the nose
    front = look[:, 2] > np.cos(np.radians(40))
    w[:, 468:] = front[:, None]
    lid = [A.ix[k + s] for k in ('eyeBlink', 'eyeWide', 'eyeSquint') for s in ('_L', '_R')]
    calm = (abs(W.b[:, lid] - np.median(W.b[front][:, lid], 0)) < .15).all(1) | (len(W.C) < 25)
    w[:, LIDS] *= calm[:, None]
    X, sd = meet(W.C, W.D, w)
    wl = np.where(sd[:468] < .35, 1 / (sd[:468] ** 2 + .08 ** 2), 0)
    wl[OVAL] *= .15                                                              # these slide along the edge of the face
    return X, sd, wl / max(wl.max(), 1e-9), front & calm


def rebind(W, A, V, bind):
    """where the detector really puts its points on this person: nearly frontal frames, points cast onto the present head"""
    look = W.D[:, 1]
    use = [k for k in np.argsort(look[:, 2]) if look[k, 2] < -np.cos(np.radians(12))][:24]
    if len(use) < 4:
        return bind, np.ones(468, bool)
    hit = np.full((len(use), 468, 3), np.nan)
    for j, k in enumerate(use):
        c = W.row(W.rows[k])
        T = project(W.C[k] + W.D[k, :468] * 10, c, .25)[:, :2]
        h = flow.hits(V, A.outer, c, .25)
        P3 = np.full(h.m.shape + (3,), np.nan)
        P3[h.m] = (V[h.tri] * h.w[..., None]).sum(1)
        u = np.floor(T).astype(int)
        ok = (u >= 0).all(1) & (u[:, 0] < h.m.shape[1]) & (u[:, 1] < h.m.shape[0])
        hit[j, ok] = P3[u[ok, 1], u[ok, 0]]
    ok = (~np.isnan(hit[..., 0])).sum(0) >= 4
    m = np.zeros((468, 3))
    m[ok] = np.nanmedian(hit[:, ok], 0)
    spread = np.full(468, 9.)
    spread[ok] = np.nanmedian(np.linalg.norm(hit[:, ok] - m[ok], axis=2), 0)
    ok &= spread < .35
    new = ok & ~np.isin(np.arange(468), LIPS + LIDS)  # lips and lids are fitted to the detector, not the other way round
    tri, bary = bind[0].copy(), bind[1].copy()
    tri[new], bary[new], _ = outline.closest(V, A.outer, m[new])
    return (tri, bary), ok


# ---------- 2 identity ----------
def identity(W, A, L, wl, bind, a, icp, skin=None, ridge=(3., 2.5)):
    """which mixture of ICT's 100 face shapes fits: first the landmarks, then also the skin points (as distance to the surface)"""
    I, gen = A.ict['I'].astype(float), A.gen
    tri, bary = bind
    Il = np.einsum('knic,ni->knc', I[:, tri], bary)
    v0 = (gen[tri] * bary[..., None]).sum(1)
    on = lambda a: gen + np.einsum('k,kvc->vc', a, I)

    def together(moves):
        """move everything measured, the landmarks too"""
        W.move(*moves)
        return moves[0] * L @ moves[1].T + moves[2]
    if not icp:
        for _ in range(12):
            L = together(umeyama(L[:468], v0 + np.einsum('k,kvc->vc', a, Il), wl))
            J = (Il * np.sqrt(wl)[None, :, None]).reshape(100, -1).T
            a = np.linalg.solve(J.T @ J + ridge[0] * np.eye(100), J.T @ ((L[:468] - v0) * np.sqrt(wl)[:, None]).ravel())
        return a, on(a), L
    pick = np.random.default_rng(1).permutation(np.where(skin)[0])[:9000]
    core = (A.d_eye[:NSKIN] > .7) & (A.d_lip[:NSKIN] > .7) & (np.arange(NSKIN) < 6706) & ~A.nostril[:NSKIN]
    F = A.outer[core[A.outer].all(1)]
    for it in range(25):
        V = on(a)
        T = W.X[pick]
        t, b, d = outline.closest(V, F, T)
        p = (V[t] * b[..., None]).sum(1)
        n = (normals(V[:NS], A.skin)[t] * b[..., None]).sum(1)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        r = ((T - p) * n).sum(1)
        near = max(.15, .6 * .87 ** it)                                          # first believe far points too: a nose may be 1 cm longer
        k = (d < (1.5 if it < 8 else .8)) & (abs(r) > .6 * d)
        q = np.where(k, 1 / (1 + (r / near) ** 2) * (.05 / W.sd[pick]).clip(.2, 1), 0)
        Ji = np.einsum('kvjc,vj,vc->vk', I[:, t], b, n, optimize=True)
        G = np.c_[Ji, np.cross(p, n), n, (p * n).sum(1)]
        H, g = (G * q[:, None]).T @ G, (G * q[:, None]).T @ r
        Y = (V[tri] * bary[..., None]).sum(1)
        cross = np.stack([np.cross(ONE[c], Y) for c in range(3)], 2)
        Jl = np.concatenate([Il.transpose(1, 2, 0), cross, np.tile(ONE, (468, 1, 1)), Y[:, :, None]], 2)
        N = broad_normals(A, V, Y)
        flat = ONE - .9 * N[:, :, None] * N[:, None, :]                          # the detector knows places on the skin, not their depth
        H += np.einsum('n,nci,ncd,ndj->ij', 2 * wl, Jl, flat, Jl, optimize=True)
        g += np.einsum('n,nci,ncd,nd->i', 2 * wl, Jl, flat, L[:468] - Y, optimize=True)
        reg = np.r_[np.full(100, ridge[1]), np.full(7, 1e-6)]
        x = np.linalg.solve(H + np.diag(reg), g - np.r_[ridge[1] * a, np.zeros(7)])
        a = a + x[:100]
        Q = flow.rot(x[100:103])
        L = together((1 / (1 + x[106]), Q.T, -Q.T @ x[103:106] / (1 + x[106])))  # the head stays, the measured things move back
    return a, on(a), L


# ---------- 3 wrap ----------
def hair_share(W, A, V, X, on_head=False, most=40):
    """for points X: in which share of the pictures hair lies there (nan = never seen)"""
    P = W.P
    have = [q for q in range(len(W.cams)) if os.path.exists(P.p('work', 'seg', W.row(q)['clip'], '%05d.png' % W.row(q)['idx']))]
    have = [have[i] for i in np.unique(np.linspace(0, len(have) - 1, min(most, len(have))).astype(int))] if have else []
    up, n = np.zeros(len(X)), np.zeros(len(X))
    N = normals(V[:NS], A.skin)[:NSKIN] if on_head else None
    for q in have:
        c = W.row(q)
        s = P.seg(c['clip'], c['idx'])
        p = project(X, c)
        u = np.floor(p[:, :2]).astype(int)
        k = (u >= 0).all(1) & (u[:, 0] < s.shape[1]) & (u[:, 1] < s.shape[0])
        z = flow.hits(V, A.outer, c, .125).z
        v = np.clip((p[:, :2] * .125).astype(int), 0, [z.shape[1] - 1, z.shape[0] - 1])
        k &= p[:, 2] < z[v[:, 1], v[:, 0]] + .5
        w = np.ones(len(X))
        if on_head:
            ray = c['R'].T @ -c['t'] - X
            w = np.clip((N * ray).sum(1) / np.linalg.norm(ray, axis=1) - .2, 0, 1)
        i = np.where(k)[0]
        up[i] += w[i] * (s[u[i, 1], u[i, 0]] == SEG['hair'])
        n[i] += w[i]
    return np.where(n > .3, up / np.maximum(n, 1e-9), np.nan)


def hair_on_head(W, A, V):
    """share of hair per skin point 0-1; where nobody looked the generic scalp decides"""
    h = hair_share(W, A, V, V[:NSKIN], True)
    g = A.gen[:NSKIN]
    scalp = np.maximum(fade(g[:, 1], 7.6, 9.), fade(g[:, 2], 0, -2) * fade(g[:, 1], -4, -2)) * ~A.ear[:NSKIN]
    known = ~np.isnan(h)
    if known.mean() < .2:
        print('WARN  no class pictures: hair is guessed from the generic scalp')
    return np.where(known, np.nan_to_num(h), scalp)


def wrap(W, A, Vid, L, wl, bind, hair, ell):
    """the identity head bends onto the measured skin; what nobody measured follows by bending. -> head, trust 0-1 per skin point"""
    bend, N0 = Bend(Vid[:NS], A.skin), normals(Vid[:NS], A.skin)
    far = np.ones(NS, bool)
    far[:NSKIN] = (hair < .35) & (A.d_eye[:NSKIN] > .5) & (A.d_lip[:NSKIN] > .45) & ~A.nostril[:NSKIN] & (A.d_brow[:NSKIN] > .35)
    far[NSKIN:] = False
    of_hair = hair_share(W, A, Vid, W.X)
    X, sd = W.X[~(of_hair > .3)], W.sd[~(of_hair > .3)]
    near = cKDTree(X)
    dens = np.array([len(b) for b in near.query_ball_point(X, .5)]) / .785       # points per cm2
    much = np.array([len(b) for b in near.query_ball_point(Vid[:NS], .8)]) / 2.
    fine = np.clip((20 / np.maximum(much, .1)) ** .25, 1, 2)                     # many points: finer shape; few points: stiffer
    around = near.query(X, k=min(25, len(X)))[1]  # a point is wrong if it disagrees with its neighbours, not if it is far
    u = np.zeros((NS, 3))
    tri, bary = bind
    S = sp.csr_matrix((bary.ravel(), (np.repeat(np.arange(468), 3), tri.ravel())), (468, NS))
    ws = wl * np.where(np.isin(np.arange(468), LIDS + LIPS), .05, .3)
    full = np.array([len(b) for b in near.query_ball_point(S @ Vid[:NS], .8)]) < 15        # no skin points around: also believe the depth
    back = np.r_[hair > .5, np.ones(NS - NSKIN, bool)] | (np.arange(NS) >= 9409)
    hold = np.where(back, 2e-2, 1e-3)
    stiff = np.ones(NS)
    plan = [(1.2, 2.5), (.9, 1.8), (.7, 1.2), (.5, .9), (.4, .7), (.4, .55)] + 4 * [(.3, ell)]
    it = 0
    while it < len(plan):
        gate, e = plan[it]
        V = Vid[:NS] + u
        n = normals(V, A.skin)
        t, b, d = outline.closest(V, A.outer, X)
        m = (n[t] * b[..., None]).sum(1)
        m /= np.linalg.norm(m, axis=1, keepdims=True)
        r = ((X - (V[t] * b[..., None]).sum(1)) * m).sum(1)
        ok = (d < gate) & (abs(r) > .6 * d) & (far[t] * b > 0).any(1)
        q = (far[t] * b).sum(1) / (1 + ((r - np.median(r[around], 1)) / .12) ** 2) / np.maximum(dens, 5) * (.06 / sd).clip(.3, 1.5)
        q = np.where(ok, q, 0)
        J = sp.csr_matrix((b.ravel(), (np.repeat(np.arange(len(X)), 3), t.ravel())), (len(X), NS))
        H = J.T @ sp.diags(q) @ J + S.T @ sp.diags(ws) @ S + sp.diags(hold * bend.M)
        rl, nl = L[:468] - S @ V, broad_normals(A, V, S @ V)
        rl = rl - np.where(full, .3, .9)[:, None] * (rl * nl).sum(1, keepdims=True) * nl
        g = J.T @ (q[:, None] * r[:, None] * m) + S.T @ (ws[:, None] * rl) - (hold * bend.M)[:, None] * u
        new = u + bend.solve(np.zeros(NS), np.zeros((NS, 3)), u, np.where(back, 1.5, 1) * e * fine * stiff, 0., H, g)
        turned = ((normals(Vid[:NS] + new, A.skin) * N0).sum(1) < .35) & (A.d_eye > .5) & (A.d_lip > .5) & (np.arange(NS) < NSKIN)
        if turned.any() and stiff.max() < 20:                                    # bend less exactly there and do the round again
            stiff[cKDTree(Vid[:NS][turned]).query(Vid[:NS])[0] < .8] *= 3
            continue
        u, it = new, it + 1
    seen = np.asarray(J.T @ q).ravel()
    w = bend.solve(np.full(NS, 1.), (seen / bend.M).clip(0, 3)[:, None], 0., .5)[:NSKIN, 0]
    V = Vid.copy()
    V[:NS] += u
    left = abs(r[ok])
    print('wrap   skin points used %d of %d, distance median %.3f cm, 90%% %.3f cm'
          % (ok.sum(), len(X), np.median(left), np.percentile(left, 90)))
    return V, fade(w, .05, .6).astype(np.float32), int(turned.sum())


# ---------- 5 eyes ----------
def iris_size(W, A, V, front):
    """radius of the visible iris in present units, from the left and right end of its edge in nearly frontal frames"""
    out = []
    for f in np.where(front & (W.D[:, 1, 2] < -np.cos(np.radians(18))))[0]:
        for s, eye in (('L', EYE_L), ('R', EYE_R)):
            depth = -(V[eye][:770].mean(0) + [0, 0, .9] - W.C[f]) @ W.row(W.rows[f])['R'].T[:, 2]
            a, b = W.D[f, IRIS[s][1]], W.D[f, IRIS[s][3]]
            out.append(np.linalg.norm(np.cross(a, b)) / 2 * abs(depth))
    return (float(np.median(out)), float(np.std(out) / max(np.sqrt(len(out)), 1))) if len(out) > 5 else (0., 9.)


def eye_centres(W, V, A, front, most=60):
    """centre of both eyeballs. All frames together: two parallel looks per frame, one fixed pair of centres near the anatomical place"""
    use = np.where(front)[0]
    use = use[np.unique(np.linspace(0, len(use) - 1, min(most, len(use))).astype(int))]
    prior = np.stack([Ball(A, V, s).c for s in 'LR'])
    C, D = W.C[use], np.stack([W.D[use, 473], W.D[use, 468]], 1)

    def parts(x):
        """iris centres of all frames for centres x[:6] and looks x[6:] (yaw, pitch, turned inwards)"""
        g = x[6:].reshape(-1, 3)
        yaw = np.stack([g[:, 0] - g[:, 2], g[:, 0] + g[:, 2]], 1)
        way = np.stack([np.sin(yaw) * np.cos(g[:, 1:2]), np.sin(g[:, 1:2]) * np.ones((1, 2)), np.cos(yaw) * np.cos(g[:, 1:2])], -1)
        return x[:6].reshape(1, 2, 3) + IRIS_Z * way, g

    def cost(x):
        """distances to the rays and to what anatomy expects, each in units of its usual size"""
        X, g = parts(x)
        r = X - C[:, None]
        r = r - D * (r * D).sum(-1, keepdims=True)
        c = x[:6].reshape(2, 3)
        size = np.linalg.norm(r, axis=-1, keepdims=True)
        soft = np.arctan(size / .12) * .12 / np.maximum(size, 1e-9)
        own = [((c - prior) / [.25, .2, .12]).ravel(), [(c[0, 2] - c[1, 2]) / .05, (c[0, 1] - c[1, 1]) / .1]]
        return np.concatenate([(r * soft / .03).ravel() / 2, *own, (g / np.radians([12, 12, 3])).ravel() * .7])
    x = least_squares(cost, np.r_[prior.ravel(), np.zeros(3 * len(use))], x_scale='jac', max_nfev=40).x
    X, g = parts(x)
    r = X - C[:, None]
    miss = np.linalg.norm(r - D * (r * D).sum(-1, keepdims=True), axis=-1)
    look = np.degrees(g)
    print('eyes   centres moved %s cm, iris misses its ray by %.3f cm, look turns by %.0f deg in the clip'
          % (np.round(x[:6].reshape(2, 3) - prior, 2).tolist(), np.median(miss),
             np.percentile(np.linalg.norm(look[:, :2] - np.median(look[:, :2], 0), axis=1), 80)))
    return x[:6].reshape(2, 3), float(np.median(miss)), (use, g)


def lid_points(P, W, L, sd, Y, eyes, balls, looks):
    """the lid points once more, now that the eyeballs are known: in every frame alone the view ray of a lid point meets the eyeball there.
    Y: the same points on the present model. The middle over frames that look straight ahead is the lid at rest.
    (Rays of many frames cannot be crossed: lids move with the look.)"""
    f, g = looks
    turn = np.degrees(np.hypot(g[:, 0] / 1.5, g[:, 1]))
    f = f[np.argsort(turn)[:max(12, int((turn < 8).sum()))]]
    middle = float(P.tune('head', 'lid_rest', 10))                               # percent; people open their eyes wide for a camera
    X, spread = L.copy(), sd.copy()
    for k, s in enumerate('LR'):
        ids = np.array(UPPER[s] + LOWER[s][1:-1])
        still = np.where((np.linalg.norm(L[:468] - eyes[k], axis=1) < 3.4) & (sd[:468] < .35) & ~np.isin(np.arange(468), ids))[0]
        C, D = W.C[f], W.D[f]
        r = L[still] - C[:, None]
        # what this frame has wrong for the whole eye region
        C = C + np.median(r - D[:, still] * (r * D[:, still]).sum(-1, keepdims=True), 1)
        to = eyes[k] - C
        b = (D[:, ids] * to[:, None]).sum(-1)
        aside = (to ** 2).sum(1)[:, None] - b ** 2
        far = (D[:, ids] * (Y[ids] - C[:, None])).sum(-1)  # near the corners the ray only grazes the ball: depth of the model
        hit, size = (BALL_R + .03) ** 2 - aside > .6, BALL_R
        for _ in range(4): # the clear cornea stands out: the lid lies further in front there
            far = np.where(hit, b - np.sqrt(np.maximum((size + .03) ** 2 - aside, 0)), far)
            seen = C[:, None] + D[:, ids] * far[..., None]
            size = balls[k].polar(seen)[2]
        at = {i: j for j, i in enumerate(ids)}
        up, lo = [at[i] for i in UPPER[s][3:6]], [at[i] for i in LOWER[s][3:6]]
        gap = np.linalg.norm(seen[:, up] - seen[:, lo], axis=2).mean(1)
        rest = abs(gap - np.percentile(gap, middle)) <= np.percentile(gap, 35) - np.percentile(gap, 20)
        rest &= gap >= np.percentile(gap, 5)                                     # no blinks
        X[ids] = np.median(seen[rest], 0)
        spread[ids] = np.median(np.linalg.norm(seen[rest] - X[ids], axis=2), 0)
        print('lids %s  opening %.2f cm at rest (%.2f to %.2f in %d frames that look ahead)'
              % (s, np.median(gap[rest]), *np.percentile(gap, (5, 95)), len(f)))
    return X, spread


def seat_eyes(A, V, c):
    """eyeballs of the true size at the centres c, looking straight ahead"""
    V = V.copy()
    for k, s in enumerate('LR'):
        b, i = Ball(A, V, s), A.eye[s].ball
        v = np.cross(b.axis, [0, 0, 1.])
        Q = flow.rot(v / max(np.linalg.norm(v), 1e-9) * np.arcsin(min(np.linalg.norm(v), 1)))
        V[i] = c[k] + (V[i] - b.c) @ Q.T * BALL_R / b.r
    return V


# ---------- 6 lids, 7 lips ----------
def smooth_curve(X, n=60):
    """a curve through few noisy points: straight line between the ends plus a smooth arch"""
    a, b = X[0], X[-1]
    s = np.clip((X - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    f = lambda s: np.stack([s * (1 - s), s * s * (1 - s), s * (1 - s) ** 3, s ** 3 * (1 - s)], 1)
    k = np.linalg.solve(f(s).T @ f(s) + 1e-4 * np.eye(4), f(s).T @ (X - a - s[:, None] * (b - a)))
    t = np.linspace(0, 1, n)
    return a + t[:, None] * (b - a) + f(t) @ k


def along(X):
    """share of the length of a curve, 0 at its first point"""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]
    return s / s[-1]


def onto(X, s):
    """points of the curve X at shares s of its length"""
    return np.stack([np.interp(s, along(X), X[:, k]) for k in range(3)], 1)


def lids(P, A, V, L, sd, bend):
    """lid edges where the detector sees them (or where Claude traced them), laid on the eyeball; the skin around follows"""
    V = V.copy()
    out = {}
    for k, s in enumerate('LR'):
        e, ball = A.eye[s], Ball(A, V, s)
        T, move = {}, []
        for name, ids, cols in (('up', UPPER[s], e.cu), ('lo', LOWER[s], e.cl)):
            t = trace(P, 'lid_%s_%s' % (name, s), V)
            C = smooth_curve(L[ids[::-1]] if t is None else t[np.argsort(abs(t[:, 0]))])
            u, r, b = ball.polar(C)
            C = ball.c + u * np.maximum(b + .03, r)[:, None]
            T[name] = C, cols
        for j in (0, -1):                                                        # both lids share the corners
            m = (T['up'][0][j] + T['lo'][0][j]) / 2
            for name in T:
                T[name][0][:] += np.linspace(1, 0, 60)[::1 if j == 0 else -1, None] ** 3 * (m - T[name][0][j])
        gap = lambda up, lo: np.linalg.norm(up - lo, axis=1).max()
        now = {n: V[e.ring[e.r0 + 1][T[n][1]]] for n in T}
        t = np.linspace(0, 1, 60)
        share = gap(T['up'][0], T['lo'][0]) / gap(onto(now['up'], t), onto(now['lo'], t))
        out[s] = round(float(gap(T['up'][0], T['lo'][0])), 2)
        unsure = np.sort(sd[UPPER[s] + LOWER[s]])[-4]                            # single bad points do no harm to the smooth curve
        if not .35 < share < 1.35 or unsure > .3:
            print('WARN  lids %s: opening %.2f of the generic one, points spread %.2f cm: not used, the generic lid stays'
                  % (s, share, unsure))
            P.guess('head', 'shape of the lids (%s eye)' % dict(L='left', R='right')[s])
            continue
        for name, (C, cols) in T.items():
            d = onto(C, along(now[name])) - now[name]
            move += [(e.ring[r][cols], d) for r in range(e.r0, e.r0 + 3)]
        W, T3 = np.zeros(NS), np.zeros((NS, 3))
        for v, d in move:
            W[v], T3[v] = 30., d
        d_lid = cKDTree(V[e.loop]).query(V[:NS])[0]
        ell = .16 + .34 * fade(d_lid, .5, 1.)
        V[:NS] += pull(bend, W, T3, 1e-2 + 3 * fade(d_lid, 1.3, 2.2), ell)
    return V, out


def out_of_eyes(A, V, bend, rounds=6):
    """no skin inside the eyeball or its cornea, lid edges lie on it, and the outer skin stays outside the skin of the socket"""
    V = V.copy()
    for _ in range(rounds):
        W, T = np.zeros(NS), np.zeros((NS, 3))
        for s in 'LR':
            ball, own = Ball(A, V, s), Ball(A, A.gen, s)
            i = np.where((np.linalg.norm(V[:NS] - ball.c, axis=1) < 2.4) & (V[:NS, 2] > ball.c[2] - .2))[0]
            u, r, b = ball.polar(V[i])
            _, r0, b0 = own.polar(A.gen[i])
            least = np.where(i < NSKIN, (r0 - b0).clip(.03, .1), .008)           # thickness of the lid as on the average head
            edge = np.isin(i, A.eye[s].ring[A.eye[s].r0:].ravel())
            need = np.where(r < b + least, b + least - r, np.where(edge & (r > b + least + .05), b + least + .05 - r, 0))
            k = need != 0
            W[i[k]], T[i[k]] = 30., (u * need[:, None])[k]
        if not (W > 0).any() or np.linalg.norm(T, axis=1).max() < .003:
            break
        V[:NS] += pull(bend, W, T, .3, .16)
    return V


def lips(P, A, V, L, sd, bind, bend):
    """border of the lips from the detector points; the inner edges of a calm mouth touch along one smooth line"""
    V = V.copy()
    k = np.array([i for i in LIPS if sd[i] < .25])
    m = A.mouth
    tri, bary = bind
    S = sp.csr_matrix((bary[k].ravel(), (np.repeat(np.arange(len(k)), 3), tri[k].ravel())), (len(k), NS))
    far = 1e-2 + 3 * fade(A.d_lip, 1.2, 2.5)
    line = trace(P, 'lip_line', V)
    seen = np.maximum(sd[LIP_IN_UP], sd[LIP_IN_LO]) < .25
    if line is None and (not seen[[0, -1]].all() or seen.sum() < 7):
        print('WARN  the line between the lips was not seen well, the mouth keeps the line of the average head')
        P.guess('head', 'line of the closed mouth')
        return seal(A, V, bend)
    # left corner first
    line = smooth_curve((L[LIP_IN_UP] + L[LIP_IN_LO])[seen][::-1] / 2 if line is None else line[np.argsort(-line[:, 0])])
    for ell in (.45, .3):
        H = S.T @ sp.diags(np.full(len(k), .6)) @ S
        W, T = np.zeros(NS), np.zeros((NS, 3))
        up, lo = V[A.lip_mid[:, m.up]], V[A.lip_mid[:, m.lo]]
        for side, q, i in ((m.up, up, up[..., 1].argmin(0)), (m.lo, lo, lo[..., 1].argmax(0))):
            c = q[i, np.arange(len(side))]
            d = onto(line, along(c)) - c
            d[:, 2] *= .5                                                        # depth: half from the detector, half from the model
            v = A.lip_mid[i, side]
            W[v], T[v] = 12., d
        V[:NS] += pull(bend, W, T, far, ell, H, S.T @ (.6 * (L[k] - S @ V[:NS])))
    return seal(A, V, bend)


def seal(A, V, bend, rounds=3, gap=.012, on=None):
    """partners on the upper and lower lip meet in their common middle"""
    m = A.mouth
    V = V.copy()
    for _ in range(rounds):
        W, T = np.zeros(NS), np.zeros((NS, 3))
        up, lo = V[A.lip_mid[:, m.up]], V[A.lip_mid[:, m.lo]]
        iu, il = up[..., 1].argmin(0), lo[..., 1].argmax(0)
        pu, pl = up[iu, np.arange(len(m.up))], lo[il, np.arange(len(m.lo))]
        ou, ol = np.argsort(pu[:, 0]), np.argsort(pl[:, 0])
        at = lambda x, q, o: np.stack([np.interp(x, q[o, 0], q[o, c]) for c in range(3)], 1)
        for side, p, i, d in ((m.up, pu, iu, (at(pu[:, 0], pl, ol) - pu) / 2 - [0, gap, 0]),
                              (m.lo, pl, il, (at(pl[:, 0], pu, ou) - pl) / 2 + [0, gap, 0])):
            d[:, 0] = 0
            for r in (-1, 0, 1):
                v = A.lip_mid[np.clip(i + r, 0, len(A.lip_mid) - 1), side][1:-1]
                W[v], T[v] = 30., d[1:-1]
        V[:NS] += pull(bend, W, T, .3, .14)
    return V


def trace(P, name, V):
    """a line that was read by eye (traces/<name>.json), or None"""
    f = P.p('traces', name + '.json')
    if not os.path.exists(f):
        return None
    t = json.load(open(f))
    if t.get('mood') and name.startswith(('lid', 'lip')):                        # a line of a mood says nothing about the face at rest
        return None
    print('trace  %s is used instead of the detector' % name)
    return np.array(t['X'], float)


# ---------- 8 inside, frozen parts ----------
def inside(A, Vid, V, eyes):
    """teeth and gums follow the skin around the mouth as one stiff piece"""
    V = V.copy()
    near = np.where((A.d_lip > .7) & (A.d_lip < 3) & (np.arange(NS) < 6706))[0]
    k, Q, t = umeyama(Vid[near], V[near])
    i = np.arange(GUMS.start, TEETH_LO.stop)
    V[i] = k * Vid[i] @ Q.T + t
    rest = np.arange(EYE_R.stop, len(V))                                         # tear line and lashes ride on the lids
    lid = np.r_[A.eye['L'].loop, A.eye['R'].loop]
    d, j = cKDTree(Vid[lid]).query(Vid[rest], k=4)
    w = 1 / (d + .02) ** 2
    V[rest] = Vid[rest] + ((V[lid] - Vid[lid])[j] * (w / w.sum(1, keepdims=True))[..., None]).sum(1)
    return V


def corners(A, Vid, V, bend, wave=.5):
    """in the corners of the mouth the head differs from the model only smoothly; else their fold turns inside out when the mouth opens"""
    near = np.where(A.d_lip < 1.5)[0]
    k, Q, t = umeyama(Vid[near], V[near])
    G = k * Vid[:NS] @ Q.T + t
    c = Vid[A.lip_mid[3][A.mouth.up[[0, -1]]]]
    w = wave * fade(cKDTree(c).query(Vid[:NS])[0], 1.3, .4)
    V = V.copy()
    new = bend.solve(np.ones(NS), V[:NS] - G, 0., np.maximum(w, 1e-3), 0.)
    V[:NS] = np.where((w > 1e-2)[:, None], G + new, V[:NS])
    return seal(A, V, bend, 2)


def pocket(A, Vid, V, bend):
    """the inside of the cheeks and lips keeps its distance from the skin in front of it; else it comes through when the mouth opens"""
    i = np.arange(NSKIN, NS)
    i = i[i < min(A.eye['L'].sock[0], A.eye['R'].sock[0])]
    skin = np.arange(9409)
    d, j = cKDTree(Vid[skin]).query(Vid[i], k=8)
    w = 1 / (d + .05) ** 2
    move = V[:NS] - Vid[:NS]
    W, T = np.full(NS, 1e3), np.zeros((NS, 3))
    W[NSKIN:] = 0
    W[i] = 20 * fade(d[:, 0], 1.4, .8)
    T[i] = (move[skin[j]] * (w / w.sum(1, keepdims=True))[..., None]).sum(1) - move[i]
    for s in 'LR':
        W[A.eye[s].sock] = 1e3
    V = V.copy()
    V[:NS] += pull(bend, W, T, 1e-3, .5)
    return V


def teeth_in(A, V):
    """push teeth and gums back if they come through the closed lips, cm moved"""
    m, k = A.mouth, 0.
    lip = V[A.lip_mid[:, :].ravel()]
    for a, b in ((18067, 18219), (20263, 20435)):
        k = max(k, float(V[a:b, 2].max() - np.percentile(lip[abs(lip[:, 0]) < 1.2][:, 2], 20) + .1))
    V[GUMS.start:TEETH_LO.stop, 2] -= max(k, 0)
    return V, max(k, 0)


def silhouettes(P, W, V, use, hair, zones, reach=1.1):
    """gaps of many frames"""
    out = []
    for f in use:
        c = W.cams.get(f['clip'], f['idx'])
        if c is not None:
            out.append(outline.gaps(P, V, c, f['clip'], f['idx'], zones, hair, reach))
    return out


def fit_outline(P, W, A, V, hair, trust, bend):
    """closes the gap between the drawn outline and the matte at cheeks, jaw and chin; kept only if frames that were left out agree"""
    index = P.index()['frames']
    use = [f for f in index if 'outline' in f['use'] and W.cams.get(f['clip'], f['idx']) is not None]
    fit = [f for f in use if not f['hold']]
    if len(fit) > 60:
        fit = [fit[i] for i in np.unique(np.linspace(0, len(fit) - 1, 60).astype(int))]
    held = [f for f in use if f['hold']]
    first = outline.table(silhouettes(P, W, V, held, hair, outline.ZONES[:4]))
    z, g = outline.zone_of(A), A.gen[:NS]
    free = np.zeros(NS)
    free[:NSKIN] = np.isin(z, (1, 2, 3))
    free = bend.solve(np.full(NS, 1.), free[:, None], 0., .8)[:, 0].clip(0, 1) * fade(A.d_lip, .5, 1.3) * fade(A.d_eye, .8, 1.6)
    free *= (np.arange(NS) < NSKIN) * fade(g[:, 2], .3, 2.) * ~np.r_[A.ear[:NSKIN], np.zeros(NS - NSKIN, bool)]
    N, u = normals(V[:NS], A.skin), np.zeros(NS)
    ell, new = P.tune('head', 'outline_ell', 1.), V
    for _ in range(6):
        rows = silhouettes(P, W, new, fit, hair, outline.ZONES[:4])
        u = outline.close_gaps(bend, N, rows, free, u, ell)
        new = V.copy()
        new[:NS] += u[:, None] * N
    last = outline.table(silhouettes(P, W, new, held, hair, outline.ZONES[:4]))
    print('outline  fitted on %d frames, checked on %d others. Gap before and after, cm: %s' % (len(fit), len(held), ', '.join(
        '%s %.3f %.3f' % (k, first[k]['median'], last[k]['median']) for k in first if k in last)))
    if outline.middle(last) >= outline.middle(first) or P.tune('head', 'outline', True) is False:
        good = outline.middle(first) < .06
        print('     ' if good else 'WARN ', 'the outline step brings nothing on the frames that were left out; the wrap stays as it was')
        return V, first, held
    return new, last, held


def neck(P, W, A, V, hair, bend):
    """neck from the clip in which the body stood still. Without it from clip 1, where only the phone should move: there frames that were
    left out must agree, else the neck of the identity stays"""
    placed = lambda f, role: P.j['clips'][f['clip']].get('role') == role and W.cams.get(f['clip'], f['idx']) is not None
    body = [f for f in P.index()['frames'] if placed(f, 'body')]
    if len(body) < 12:
        body = [f for f in P.index()['frames'] if placed(f, 'orbit')]
        P.guess('head', 'back of the neck and its lower part (no clip with a still body)')
    held = [f for f in body if f['hold']]
    body = [f for f in body if not f['hold']]
    if len(body) < 12:
        return V
    g = A.gen[:NS]
    free = np.zeros(NS)
    free[:NSKIN] = outline.zone_of(A) == 4
    free[9409:NSKIN] = 1
    free *= fade(g[:, 1], -13.5, -11.) * fade(g[:, 1], -3., -6.) * fade(g[:, 1], -13, -12)
    N, u = normals(V[:NS], A.skin), np.zeros(NS)
    new = V
    use = [body[i] for i in np.unique(np.linspace(0, len(body) - 1, 40).astype(int))]
    for _ in range(8):
        u = outline.close_gaps(bend, N, silhouettes(P, W, new, use, hair, outline.ZONES, 2.6), free, u, 2.5, 6., large=.8)
        new = V.copy()
        new[:NS] += u[:, None] * N
    a, b = [outline.table(silhouettes(P, W, X, held or use, hair, ('neck',), 2.6)).get('neck', {}).get('median', 9.) for X in (V, new)]
    print('neck   moved up to %.2f cm, gap in %d frames %.2f cm before and %.2f after' % (abs(u).max(), len(held or use), a, b)
          + ('' if b < a else ': not better, it stays as it was'))
    return new if b < a else V


# ---------- cameras against the photo's edge ----------
def beside(P, V, c, moods=False):
    """cm between the drawn edge of the head and the edge of the person in the photo, None where too little free edge is seen"""
    g = outline.gaps(P, V, c, c['clip'], c['idx'], outline.ZONES[:2 if moods else 4], None, 2.5)
    return float(np.median(abs(g['cm']))) if len(g['cm']) > 12 else None


def strays(P, W, V, limit=.45):
    """cameras that show the head beside the person. A clip with other light or a turning head can be solved with small errors in pixels
    and lie centimetres away; only the edge of the photo tells. The frames of such a clip whose edge cannot be judged go as well
    -> cameras taken out, as {(clip, frame): camera}"""
    mood = {(f['clip'], f['idx']) for f in P.index()['frames'] if f['mood']}
    rows = [W.row(q) for q in range(len(W.cams))]
    with ThreadPoolExecutor(4) as pool:
        off = list(pool.map(lambda c: None if (c['clip'], c['idx']) in mood else beside(P, V, c), rows))
    bad = {q for q, d in enumerate(off) if d is not None and d > limit}
    for clip in {c['clip'] for c in rows}:
        known = [q for q, c in enumerate(rows) if c['clip'] == clip and off[q] is not None]
        if len(known) and len(bad & set(known)) > .5 * len(known):
            print('clip %s lies beside the photo in %d of %d frames, middle %.1f cm: its cameras are solved again on the finished head'
                  % (clip, len(bad & set(known)), len(known), np.median([off[q] for q in known])))
            bad |= {q for q, c in enumerate(rows) if c['clip'] == clip}
    if len(rows) - len(bad) < 40:
        print('WARN  the head lies beside the photo in most frames. Look at cameras.jpg and head_outline.jpg')
        P.warn('the head lies beside the photo in most frames')
        return {}
    if bad:
        print('cameras  %d of %d frames lie more than %.2f cm beside the photo and are taken out' % (len(bad), len(rows), limit))
        W.leave(bad)
    return {(rows[q]['clip'], rows[q]['idx']): rows[q] for q in bad}


# ---------- 9 cameras of the other clips ----------
def other_cameras(P, A, V, W, bind, ok, lost=(), calm=None):
    """every chosen frame without a camera gets one by drawing the head into it. lost: cameras that were taken out, as a rough start;
    calm: True only frames without a mood, False only those with one"""
    todo = [f for f in P.index()['frames'] if W.cams.get(f['clip'], f['idx']) is None and calm in (None, f['mood'] is None)]
    todo = [f for f in todo if f['use'] != ['shape'] or f['mood']]               # the others only helped to find the cameras
    if not todo:
        return W.cams
    T = flow.texture(P, A, V, W.cams, flow.views(P, A, V, W.cams))
    X = (V[bind[0]] * bind[1][..., None]).sum(1)
    bone = np.intersect1d(flow.BONE, np.where(ok)[0])
    rows, err, hold = [W.row(q) for q in range(len(W.cams))], list(W.a['err']), list(W.a['hold'])
    for clip in sorted({f['clip'] for f in todo}):
        fr = [f for f in todo if f['clip'] == clip]
        j = P.j['clips'][clip]
        size = max(j['w'], j['h'])
        like = [r for r in rows if P.j['clips'][r['clip']].get('lens') == j.get('lens')] or rows
        k = size / max(like[0]['w'], like[0]['h'])
        lens = dict(f=np.median([r['f'] for r in like]) * k, k1=np.median([r['k1'] for r in like]), w=j['w'], h=j['h'])
        for mid, long in (('cx', 'w'), ('cy', 'h')):
            lens[mid] = like[0][mid] * k if like[0][long] * k == j[long] else j[long] / 2
        if clip not in {r['clip'] for r in rows}:                                # a clip that is solved in part has its lens
            lens['f'] *= best_lens(P, T, V, X, bone, lens, fr, size / 3840)
        got = 0
        for f in fr:
            c, e = solve_frame(P, T, V, X, bone, lens, f, size / 3840, start=dict(lost).get((clip, f['idx'])))
            if c is None or e * abs(c['t'][2]) / c['f'] > .16:                    # cm on the face
                continue
            if (beside(P, V, c, f['mood']) or 0) < (.7 if f['mood'] else .4):    # cm at its edge
                rows.append(c)
                err.append(e)
                hold.append(f['hold'])
                got += 1
        print('cameras of clip %s: %d of %d frames, f %.3f x long side, error %.1f px'
              % (clip, got, len(fr), lens['f'] / size, np.median(err[-got:]) if got else 0))
        if got < .5 * len(fr):
            print('WARN  clip %s: %d frames could not be placed (no face found, blurred, or the head is covered)' % (clip, len(fr) - got))
    return Cams.pack(rows, err, hold)


def solve_frame(P, T, V, X, bone, lens, f, u, rounds=4, start=None):
    """landmarks for the start (from the side the old camera), then the drawn head -> camera or None, error in pixels"""
    p = flow.landmarks(P, f['clip'], f['idx'])
    c = None if p is None or start and abs(yaw_pitch(start)[0]) > 45 else flow.start(X[bone], p[bone], lens, u)
    if c is None and start:
        c = dict(lens, R=start['R'], t=start['t'])
    if c is None:
        return None, 9e9
    region = flow.bone_region(T.A)
    if f['mood']:
        region = region * (1 - .8 * fade(T.A.gen[:NSKIN, 1], 4.8, 6.))           # forehead skin slides in moods
    c, e, n = flow.register(P, V, T, f['clip'], f['idx'], c, region, rounds, (X[bone], p[bone]) if f['mood'] else None)
    return (c, e) if n >= 80 else (None, 9e9)


def best_lens(P, T, V, X, bone, lens, frames, u):
    """another focal length only if it fits clearly better on several frames of the clip"""
    some = [f for f in frames if abs(f['yaw'] or 0) < 50]
    some = [some[i] for i in np.unique(np.linspace(0, len(some) - 1, 3).astype(int))] if some else []
    if len(some) < 3:
        return 1.
    middle = lambda k: np.median([min(solve_frame(P, T, V, X, bone, dict(lens, f=lens['f'] * k), f, u, 2)[1], 99) for f in some])
    e = {1.: middle(1.)}
    for way in (.9, 1.1):                                                        # walk on as long as it gets better
        k = 1.
        while .5 < k < 2 and e.setdefault(k * way, middle(k * way)) < e[k]:
            k *= way
    k = min(e, key=e.get)
    if e[k] > .85 * e[1.]:
        return 1.

    def edge(k):
        """a wrong lens can fit the face and miss its edge"""
        c = [solve_frame(P, T, V, X, bone, dict(lens, f=lens['f'] * k), f, u, 2)[0] for f in some]
        d = [q for q in (beside(P, V, dict(c, clip=f['clip'], idx=f['idx']), f['mood']) for c, f in zip(c, some) if c is not None) if q]
        return np.mean(d) if d else 0.
    return k if edge(k) <= edge(1.) + .02 else 1.


# ---------- pictures ----------
def crop(im, V, c, h=900, pad=.1):
    """part of a picture around the points V, h pixels high"""
    x, y, w, b = flow.box_of(V, c, 1., pad)
    q = im[y:y + b, x:x + w]
    return cv2.resize(q, (max(8, int(w * h / b)), h), interpolation=cv2.INTER_AREA)


def unrest_of_lids(P, f, cams, Y):
    """how far lids and brows of a frame are from the head at rest, in parts of the eye distance (nobody can judge the lids by a blink)"""
    p, q = flow.landmarks(P, f['clip'], f['idx']), project(Y, cams.get(f['clip'], f['idx']))[:, :2]
    if p is None:
        return 9.
    ids = LIDS + BROW
    return float(np.median(np.linalg.norm(p[ids] - q[ids], axis=1)) / np.linalg.norm(q[33] - q[263]))


def sheets(P, A, V, cams, held, front):
    """clay from all sides, outline on held-out frames, eyes and mouth large beside the photo"""
    S = lambda y, p, **k: flow.clay(A, V, flow.view(y, p, **k))
    P.sheet('head_clay', [[S(0, 0), S(45, 0), S(-45, 0), S(90, 0)], [S(-90, 0), S(180, 0), S(0, -32), S(0, 38)]], 3200)
    big = dict(size=(1400, 1100), cm=13., centre=(0, 0, 8))
    P.sheet('head_face', [[S(0, 0, **big), S(35, 0, **big)], [S(-35, 0, **big), S(0, -25, **big)]], 2800)
    held = [f for f in held if cams.get(f['clip'], f['idx']) is not None]
    held = sorted(held, key=lambda f: f['yaw'])
    row = []
    for f in [held[i] for i in np.unique(np.linspace(0, len(held) - 1, 8).astype(int))] if held else []:
        c = cams.get(f['clip'], f['idx'])
        im = P.frame(f['clip'], f['idx'], .5)
        im = (255 * (im / 255.) ** .7).astype(np.uint8)
        e = cv2.Canny(flow.hits(V, A.outer, c, .5).m.astype(np.uint8) * 255, 50, 100)
        im[cv2.dilate(e, np.ones((3, 3))) > 0] = (60, 255, 60)
        row.append(crop(im, V[:6706] * [1, 1, 1], dict(c, f=c['f'] / 2, cx=c['cx'] / 2, cy=c['cy'] / 2, w=c['w'] // 2, h=c['h'] // 2)))
    if row:
        P.sheet('head_outline', [row[:4], row[4:]] if len(row) > 4 else [row], 2600)
    eyes = np.where((A.d_eye[:6706] < 1.2))[0]
    mouth = np.where((A.d_lip[:6706] < 1.6))[0]
    rows = []
    for f in front:
        c = cams.get(f['clip'], f['idx'])
        im = P.frame(f['clip'], f['idx'])
        model = flow.clay(A, V, c)
        e = cv2.Canny(cv2.cvtColor(model, cv2.COLOR_BGR2GRAY), 40, 90)
        over = im.copy()
        p = project(V, c)[:, :2]
        edges = [A.eye[s].ring[A.eye[s].r0 + 1][cols] for s in 'LR' for cols in (A.eye[s].cu, A.eye[s].cl)]
        edges += [A.lip_mid[2][cols] for cols in (A.mouth.up, A.mouth.lo)]
        for line in edges:
            cv2.polylines(over, [np.round(p[line] * 8).astype(np.int32)], False, (60, 255, 60), 2, cv2.LINE_AA, 3)
        rows += [[crop(q, V[i], c, 520) for q in (im, over, model)] for i in (eyes, mouth)]
    P.sheet('head_eyes', rows, 3000)


# ---------- the step ----------
def run(P, o):
    """all parts in order; writes head.npz and the final cams.npz"""
    P.need(*NEEDS)
    old = P.p('work', 'head.npz')
    built = [f for f in ('tex/face_albedo.png', 'moods.npz', 'hair.npz', 'wear.npz') if os.path.exists(P.p('work', f))]
    if os.path.exists(old) and built and not getattr(o, 'again', False):
        raise Stop('the head is frozen: %s are built on it' % ', '.join(built),
                   'Run head --again if the shape must change; every later step then runs again.')
    A = flow.anatomy(P)
    W = World(P, scan=not getattr(o, 'no_scan', False))
    if len(W.X) < 8000:
        print('WARN  only %d skin points: the shape stays closer to the average head' % len(W.X))
        P.guess('head', 'fine shape of the face (few skin points)')
    bind = binding(A.ict)
    L, sd, wl, front = landmarks(W, A, A.gen, bind)
    a, V, L = identity(W, A, L, wl, bind, np.zeros(100), False)
    ok, lost = np.ones(468, bool), {}
    for k in range(3):
        if k == 2 and not lost:
            break
        L, sd, wl, front = landmarks(W, A, V, bind)
        a, V, L = identity(W, A, L, wl, bind, a, False)
        skin = ~(hair_share(W, A, V, W.X) > .3)
        a, V, L = identity(W, A, L, wl, bind, a, True, skin)
        bind, ok = rebind(W, A, V, bind)
        lost.update(strays(P, W, V))
    L, sd, wl, front = landmarks(W, A, V, bind)
    print('identity  landmarks kept %d of 468, spread %.3f cm, largest shape number %.1f'
          % (ok.sum(), np.median(sd[:468][wl > 0]), abs(a).max()))
    r, noise = iris_size(W, A, V, front)
    size = IRIS_CM / r if r else 0
    if .92 < size < 1.08 and noise < .02 and P.tune('head', 'iris_scale', True):
        W.move(size, ONE, np.zeros(3))
        V, L, sd = V * size, L * size, sd * size
        print('size   iris %.3f cm before, head scaled by %.3f' % (r, size))
    else:
        size = 1.
        print('WARN  iris size %.3f cm is not usable, the size of the average head stays' % r)
        P.guess('head', 'absolute size of the head')
    Vid = V.copy()
    L, sd, wl, front = landmarks(W, A, V, bind)
    wl = wl * ok
    hair = hair_on_head(W, A, V)
    V, trust, turned = wrap(W, A, Vid, L, wl, bind, hair, P.tune('head', 'ell', .45))
    if lost:
        W.cams = other_cameras(P, A, V, W, bind, ok, lost, calm=True)
        W.a = W.cams.a
    bend = Bend(V[:NS], A.skin)
    V, table, held = fit_outline(P, W, A, V, hair, trust, bend)
    V = neck(P, W, A, V, hair, bend)
    c, miss, looks = eye_centres(W, V, A, front)
    V = seat_eyes(A, inside(A, Vid, V, c), c)
    L, sd = lid_points(P, W, L, sd, (V[bind[0]] * bind[1][..., None]).sum(1), c, [Ball(A, V, s) for s in 'LR'], looks)
    V, opening = lids(P, A, V, L, sd, bend)
    V = out_of_eyes(A, V, bend)
    V = pocket(A, Vid, corners(A, Vid, lips(P, A, V, L, sd, bind, bend), bend), bend)
    V, pushed = teeth_in(A, inside_lashes(A, Vid, V))
    V = np.round(V, 5)
    cams = other_cameras(P, A, V, W, bind, ok, calm=False if lost else None)
    save(P, W, A, V, Vid, a, trust, c, bind, ok, cams)
    fr = [f for f in P.index()['frames'] if cams.get(f['clip'], f['idx']) is not None and f['mood'] is None]
    fr = sorted(fr, key=lambda f: abs(f['yaw']) + abs(f['pitch']) - 8 * f['sharp'])[:14]
    sheets(P, A, V, cams, held, sorted(fr, key=lambda f: unrest_of_lids(P, f, cams, (V[bind[0]] * bind[1][..., None]).sum(1)))[:2])
    gate(P, A, V, table, L, wl, bind, c, turned, opening, miss)
    if built:
        print('WARN  built on the old head, run again: ' + ', '.join(built))
    print('NEXT  look at head_clay.jpg and head_face.jpg first, then: face3d.py skin')


def inside_lashes(A, Vid, V):
    """tear line and lashes follow the finished lids, the rest inside stays"""
    W = inside(A, Vid, V, None)
    W[:EYE_R.stop] = V[:EYE_R.stop]
    return W


def save(P, W, A, V, Vid, a, trust, c, bind, ok, cams):
    """freeze: the stamp is the hash of the points, every later file carries it"""
    np.savez(P.w('head.npz'), V=V, Vid=Vid, a=a, stamp=stamp(V), trust=trust, eye_c=c,
             eye_r=np.array([BALL_R] * 2), iris_r=np.array([IRIS_CM] * 2),
             mp_tri=bind[0], mp_bary=bind[1].astype(np.float32), mp_ok=ok, cm=1., from_cams=np.r_[np.c_[W.k * W.Q, W.t], [[0, 0, 0, 1]]])
    cams.save(P.w('cams.npz'))
    out = hashlib.sha1(open(P.w('cams.npz'), 'rb').read()).hexdigest()
    json.dump(dict(out=out), open(P.w('cams_in.json'), 'w'))
    print('head   stamp', stamp(V))


def gate(P, A, V, table, L, wl, bind, c, turned, opening, miss):
    """limits on numbers from frames that no fit has used"""
    bad = [k for k in ('cheek', 'jaw', 'chin') if table.get(k, dict(median=0))['median'] > .15]
    if bad:
        print('WARN  outline of %s is off by more than .15 cm on held-out frames. Look at head_outline.jpg; '
              'a clip of both profiles, mouth closed, 5 seconds each, helps most' % ', '.join(bad))
    Y = (V[bind[0]] * bind[1][..., None]).sum(1)
    d, N = Y - L[:468], broad_normals(A, V, Y)
    e = np.linalg.norm(d - N * (d * N).sum(1, keepdims=True), axis=1)[wl > .1]   # along the skin: the detector does not know depth
    print('gate   landmarks %.2f cm, turned faces %d, lid opening %s cm, eye heights differ %.2f cm'
          % (np.median(e), turned, opening, abs(c[0, 1] - c[1, 1])))
    if np.median(e) > .25:
        print('WARN  landmarks do not fit the head (over .25 cm): check the mirror setting and the lens')
    if turned:
        print('WARN  %d points are folded over: raise tune head ell' % turned)
    if abs(c[0, 1] - c[1, 1]) > .4 or miss > .15:
        print('WARN  the eyes did not hold still or the iris was not found well: look at head_eyes.jpg')
