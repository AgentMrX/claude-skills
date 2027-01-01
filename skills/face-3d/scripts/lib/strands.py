"""Hair as strands. H = dict(P (n,12,3) root to tip, W (n,12) cm, C0, C1 (n,3) linear colours, group (n), tri (n,3), bary (n,3))."""
import os
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from core import normals, project, raster, tris
from project import NSKIN

KEYS = ('P', 'W', 'C0', 'C1', 'tri', 'bary')
SCALP, BROW, LASH, BEARD = 0, 1, 2, 3
KP = 12                                                   # points per strand in the file


def unit(a):
    """vectors of length 1"""
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


def fade(x, a, b):
    """soft step: 0 at a, 1 at b (a may be larger than b)"""
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def tangent(v, n):
    """the part of v that lies in the surface with normal n"""
    return v - (v * n).sum(-1, keepdims=True) * n


def at(A, tri, bary):
    """values of the points of the mesh, read at places given as triangle + weights"""
    return (A[tri] * (bary[..., None] if A.ndim > 1 else bary)).sum(1)


def length(P):
    """length of every strand in cm"""
    return np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1)


def outer(ict):
    """triangles of the skin that can be seen from outside"""
    F = tris(ict['f'][ict['mat'] <= 1])
    return F[(F < NSKIN).all(1)]


def scatter(V, F, n, rng, w=None):
    """n random places on the triangles F, even per cm2 (times w per triangle) -> tri, bary"""
    a = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    a = np.cumsum(a if w is None else a * w)
    t = F[np.searchsorted(a / a[-1], rng.random(n), side='right').clip(0, len(F) - 1)]
    u = np.sort(rng.random((n, 2)), 1)
    return t, np.stack([u[:, 0], u[:, 1] - u[:, 0], 1 - u[:, 1]], 1)


class Skin:
    """the skin as a dense cloud: height over it, normal and nearest place, for many points at once"""

    def __init__(s, V, F, n=240000, smooth=0):
        s.V, s.F = V, F
        s.tri, s.bary = scatter(V, F, n, np.random.default_rng(2))
        s.X = at(V, s.tri, s.bary)
        s.N = unit(at(normals(V, F), s.tri, s.bary))
        s.tree = cKDTree(s.X)
        if smooth:                                        # normals of the skull, without ears, lids and small bumps
            s.N = unit(s.N[s.tree.query(s.X, k=smooth, workers=4)[1]].mean(1))

    def height(s, X, k=5):
        """signed height over the skin, normal"""
        d, i = s.tree.query(X, k=k, workers=4)
        w = 1 / (d + .02) ** 2
        w /= w.sum(1, keepdims=True)
        n = unit((w[..., None] * s.N[i]).sum(1))
        return ((X - (w[..., None] * s.X[i]).sum(1)) * n).sum(1), n

    def bind(s, X):
        """triangle and weights of the skin point nearest to X"""
        i = s.tree.query(X, k=6, workers=4)[1]
        best, bd = i[:, 0], np.full(len(X), 9.)
        B = s.bary[best].copy()
        for j in range(i.shape[1]):
            T = s.tri[i[:, j]]
            a, e1, e2 = s.V[T[:, 0]], s.V[T[:, 1]] - s.V[T[:, 0]], s.V[T[:, 2]] - s.V[T[:, 0]]
            p = X - a
            g11, g12, g22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
            q1, q2 = (e1 * p).sum(1), (e2 * p).sum(1)
            det = np.maximum(g11 * g22 - g12 * g12, 1e-12)
            u, v = (g22 * q1 - g12 * q2) / det, (g11 * q2 - g12 * q1) / det
            b = np.clip(np.stack([1 - u - v, u, v], 1), 0, 1)
            b /= b.sum(1, keepdims=True)
            d = np.linalg.norm(at(s.V, T, b) - X, axis=1)
            k = d < bd
            best, bd = np.where(k, i[:, j], best), np.where(k, d, bd)
            B[k] = b[k]
        return s.tri[best], B


def ears(ict):
    """vertices of both ears: what stands more than 3 mm out of a smooth side of the generic head"""
    g, o = ict['v'][:NSKIN].astype(float), []
    for s in (1, -1):
        x, y, z = g[:, 0] * s, g[:, 1], g[:, 2]
        box = (x > 4) & (y > -4.2) & (y < 4.6) & (z > -3.6) & (z < 3.2)
        ring = box & ~((y > -3.4) & (y < 4.1) & (z > -2.8) & (z < 2.6))
        A = np.stack([np.ones(len(g)), y, z, y * y, z * z, y * z], 1)
        w = np.ones(ring.sum())
        for _ in range(8):
            c = np.linalg.lstsq(A[ring] * w[:, None], x[ring] * w, rcond=None)[0]
            w = 1 / (1 + ((x[ring] - A[ring] @ c) / .25) ** 2)
        o.append(np.where(box & (x - A @ c > .30))[0])
    return np.concatenate(o)


def resample(P, K=KP, bends=0.):
    """the same lines with K points at equal distances; bends > 0 puts more of them where the line turns"""
    n, m = P.shape[:2]
    step = np.linalg.norm(np.diff(P, axis=1), axis=2)
    if bends:
        d = np.diff(P, axis=1) / np.maximum(step, 1e-9)[..., None]
        turn = np.linalg.norm(np.diff(d, axis=1), axis=2) * (step[:, 1:] > 1e-6)
        turn = np.concatenate([turn[:, :1], turn], 1) + np.concatenate([turn, turn[:, -1:]], 1)
        step = step + bends * np.minimum(turn, 1) * (step > 1e-6)
    s = np.concatenate([np.zeros((n, 1)), np.cumsum(step, 1)], 1)
    o, r = np.zeros((n, K, 3)), np.arange(n)
    for j in range(K):
        g = s[:, -1] * j / (K - 1)
        k = np.clip((s <= g[:, None]).sum(1) - 1, 0, m - 2)
        f = np.clip((g - s[r, k]) / np.maximum(s[r, k + 1] - s[r, k], 1e-9), 0, 1)[:, None]
        o[:, j] = P[r, k] * (1 - f) + P[r, k + 1] * f
    return o


def take(H, k):
    """the strands k (mask or numbers) of H"""
    return {a: b[k] for a, b in H.items()}


def join(*parts):
    """several sets of strands as one"""
    return {a: np.concatenate([p[a] for p in parts]) for a in parts[0]}


def clean(H):
    """leaves out strands with invalid numbers, sharp kinks, no length, and scalp hairs that stand alone -> H, counts"""
    ok = np.isfinite(H['P']).all((1, 2))
    for a in ('W', 'C0', 'C1', 'bary'):
        ok &= np.isfinite(H[a]).all(1)
    H, bad = take(H, ok), int((~ok).sum())
    seg = np.diff(H['P'], axis=1)
    turn, scalp = (unit(seg[:, 1:]) * unit(seg[:, :-1])).sum(2).min(1), H['group'] == SCALP
    curly = scalp.any() and np.median(turn[scalp]) < .6                         # where most hairs wind, a sharp turn is no fault
    kink = turn < np.select([H['group'] == BEARD, scalp & curly], [-.2, -.75], .2)
    kink |= length(H['P']) < .02
    lone = np.zeros(len(kink), bool)
    q = np.where(H['group'] == SCALP)[0]
    if len(q) > 6:
        lone[q] = cKDTree(H['P'][q, 0]).query(H['P'][q, 0], k=6, workers=4)[0][:, 5] > 1.
    return take(H, ~(kink | lone)), dict(invalid=bad, kinked=int(kink.sum()), alone=int(lone.sum()))


def seat(P, H, V):
    """puts the roots on the head V, lifts scalp hair and beard out of the skin and hair out of the ears -> H, report"""
    ict = P.ict()
    skin, ear = Skin(V, outer(ict)), ears(ict)
    H, rep = clean({a: np.asarray(H[a]) for a in KEYS + ('group',)})
    if not len(H['P']):
        return H, dict(rep, strands=0, buried=0., before=0., moved=0.)
    X, g, u = H['P'].astype(float), H['group'], np.linspace(0, 1, H['P'].shape[1])
    R = at(V, H['tri'], H['bary'])
    move = R - X[:, 0]
    far = np.linalg.norm(move, axis=1)
    q = np.where((g == SCALP) | (g == BEARD))[0]
    X[g != SCALP] += move[g != SCALP][:, None]
    s = np.where(g == SCALP)[0]
    if len(s) and np.median(far[s]) > .03:                # another head: carry every point along with the skin near it
        d, i = cKDTree(X[s, 0]).query(X[s].reshape(-1, 3), k=min(24, len(s)), workers=4)
        w = 1 / (d + .15) ** 2
        sh = ((w / w.sum(1, keepdims=True))[..., None] * move[s][i]).sum(1).reshape(len(s), -1, 3)
        root = (1 - u)[None, :, None] ** 2
        X[s] += move[s][:, None] * root + sh * (1 - root)
    mid = len(u) // 2
    before = float((skin.height(X[q, mid])[0] < 0).mean()) if len(q) else 0.
    need = np.where(g[q] == SCALP, .10, .04)[:, None] * u[2:] + np.where(g[q] == SCALP, .03, .01)[:, None]
    for _ in range(3 if len(q) else 0):
        h, n = skin.height(X[q][:, 2:].reshape(-1, 3))
        lift = np.maximum(0, need - h.reshape(len(q), -1))
        lift = np.maximum.accumulate(lift, 1) * .9 + lift * .1
        A = X[q]
        A[:, 2:] += n.reshape(len(q), -1, 3) * lift[..., None]
        X[q] = A
    inear = np.zeros(len(X), bool)
    near = cKDTree(V[ear]).query(X[q].reshape(-1, 3), workers=4)[0].reshape(len(q), -1) if len(q) else np.zeros((0, 1))
    inear[q] = (near < .10).any(1) if len(q) else False
    buried = (skin.height(X[q, mid])[0] < 0) if len(q) else np.zeros(0, bool)
    rep.update(before=before, buried=float(buried.mean()) if len(q) else 0., ears=int(inear.sum()), moved=float(np.median(far)))
    H['P'] = X
    H, more = clean(take(H, ~inear))
    rep['kinked'] += more['kinked']
    return H, dict(rep, strands=len(H['P']))


def read(P):
    """work/hair.npz as a dictionary of arrays; empty when there is none"""
    f = P.w('hair.npz')
    if not os.path.exists(f):
        return None
    z = np.load(f)
    return {k: z[k] for k in KEYS + ('group',)}


def write(P, H, stamp):
    """saves strands in the file format of the project"""
    kind = dict(tri=np.int32, group=np.uint8)
    np.savez(P.w('hair.npz'), stamp=stamp, **{k: np.asarray(H[k], kind.get(k, np.float32)) for k in KEYS + ('group',)})


def empty():
    """no strands at all, in the right shapes"""
    z = dict(P=np.zeros((0, KP, 3)), W=np.zeros((0, KP)), C0=np.zeros((0, 3)), C1=np.zeros((0, 3)))
    return dict(z, tri=np.zeros((0, 3), int), bary=np.zeros((0, 3)), group=np.zeros(0, int))


def merge(P, group, arrays):
    """replaces one group (0 scalp, 1 brow, 2 lash, 3 beard) in work/hair.npz by other strands of the same head"""
    old = read(P) or empty()
    new = {k: np.asarray(arrays[k]) for k in KEYS}
    new['group'] = np.full(len(new['P']), group)
    H = join(take(old, old['group'] != group), new)
    write(P, H, P.head()['stamp'])
    return H


# ---------- light between the hairs, and a picture without a browser
def openness(H, skin, G=.16, K=22):
    """how open every point of a strand lies: 1 = free air all round, 0 = deep between other hairs -> (n, 12)"""
    P, W = H['P'], H['W']
    lo, hi = P.reshape(-1, 3).min(0) - 1, P.reshape(-1, 3).max(0) + 1
    G = max(G, float(((hi - lo).prod() / 6e6) ** (1 / 3)))
    D = np.zeros(np.ceil((hi - lo) / G).astype(int) + 1, np.float32)
    a, b = P[:, :-1], P[:, 1:]
    m = np.linalg.norm(b - a, axis=2) * (W[:, :-1] + W[:, 1:]) / 2 / G ** 3 / 3
    for t in (.17, .5, .83):
        np.add.at(D, tuple(((a + (b - a) * t - lo) / G).astype(int).reshape(-1, 3).T), m.ravel())
    D = gaussian_filter(D, .7)
    g = np.stack(np.meshgrid(*[np.arange(n) for n in D.shape], indexing='ij'), -1).reshape(-1, 3) * G + lo
    thin = Skin(skin.V, skin.F, 60000)
    d, j = thin.tree.query(g, workers=4, distance_upper_bound=2.)
    j = np.where(np.isfinite(d), j, 0)
    D.reshape(-1)[np.isfinite(d) & (((g - thin.X[j]) * thin.N[j]).sum(1) < -.05)] = 6.
    i = np.arange(K) + .5
    ph, th = np.arccos(1 - 2 * i / K), np.pi * (1 + 5 ** .5) * i
    U = np.stack([np.cos(th) * np.sin(ph), np.cos(ph), np.sin(th) * np.sin(ph)], 1)
    X = P[:, ::2].reshape(-1, 3)
    N = thin.N[thin.tree.query(X, workers=4)[1]]
    T, S = np.zeros(len(X)), np.zeros(len(X))
    st = np.r_[.12, .24, .40, .60, .85, 1.15, 1.5, 2., 2.7, 3.5]
    for u in U:
        w, tau = np.clip(N @ u * .5 + .55, 0, None), np.zeros(len(X), np.float32)
        for q, l in zip(st, np.diff(np.r_[0, st])):
            c = ((X + u * q - lo) / G + .5).astype(int)
            tau += D[tuple(np.minimum(c, np.array(D.shape) - 1).clip(0).T)] * l
        T += w * np.exp(-tau)
        S += w
    O = (T / S).reshape(len(P), -1)
    x = np.clip(np.arange(P.shape[1]) / 2, 0, O.shape[1] - 1)
    k = np.minimum(x.astype(int), O.shape[1] - 2)
    return np.clip(O[:, k] * (1 - (x - k)) + O[:, k + 1] * (x - k), 0, 1)


# shine on every hair and share of its own colour: set so that a picture agrees with the page
GLOSS, BODY = .012, .78


def draw(H, V, F, colour, cam, scale=1., opened=None, sun=(.25, .55, .8), ambient=.62, back=.42, fine=1.5):
    """picture of head + strands in linear light -> rgb (h,w,3), share of hair per pixel (h,w). colour: per vertex of V"""
    w, h = round(cam['w'] * scale), round(cam['h'] * scale)
    s = scale * fine
    W, HH = round(w * fine), round(h * fine)
    L = cam['R'].T @ unit(np.array(sun))
    i, b, z = raster(project(V, cam, s), F, W, HH)
    im, on = np.full((HH, W, 3), back, np.float32), i >= 0
    t, bw = F[i[on]], np.concatenate([1 - b[on].sum(1, keepdims=True), b[on]], 1)
    n = unit((normals(V, F)[t] * bw[..., None]).sum(1))
    im[on] = (colour[t] * bw[..., None]).sum(1) * (ambient + (1 - ambient) * 1.6 * np.clip(n @ L, 0, 1))[:, None]
    share = np.zeros((HH, W), np.float32)
    if len(H['P']):
        o = np.ones(H['W'].shape) if opened is None else opened
        few = max(1, len(H['P']) // 3000)
        q = project(H['P'][::few].astype(float), cam, s)
        run = np.linalg.norm(np.diff(q[..., :2], axis=1), axis=2)
        steps = int(np.clip(np.percentile(run, 90), 1, 90))
        k = int(np.ceil(run.shape[1] * steps * len(H['P']) / 14e6))             # long hair: fewer and wider strands, never dotted ones
        if k > 1:
            H, o = take(H, slice(None, None, k)), o[::k]
            H['W'] = H['W'] * k
        q = project(H['P'].astype(float), cam, s)
        T = unit(np.diff(H['P'], axis=1))
        shine = (ambient + (1 - ambient) * 1.4 * np.sqrt(np.clip(1 - (T @ L) ** 2, 0, 1))).astype(np.float32)
        key, col, alp = [], [], []
        for k in range(q.shape[1] - 1):
            c = (H['C0'] + (H['C1'] - H['C0']) * k / (q.shape[1] - 2)) * BODY + GLOSS
            for f in (np.arange(steps) + .5) / steps:
                p = q[:, k] * (1 - f) + q[:, k + 1] * f
                x, y = p[:, 0].astype(int), p[:, 1].astype(int)
                m = np.where((p[:, 0] > 0) & (p[:, 1] > 0) & (x < W) & (y < HH) & (p[:, 2] > 0))[0]
                m = m[p[m, 2] < z[y[m], x[m]] + .06]
                run = np.linalg.norm(q[m, k + 1, :2] - q[m, k, :2], axis=1) / steps
                a = H['W'][m, k] * cam['f'] * s / p[m, 2] * run
                key.append((y[m] * W + x[m]) * 65536 + np.clip(p[m, 2] * 400, 0, 65535).astype(np.int64))
                col.append((c[m] * (shine[m, k] * (.25 + .75 * o[m, k]))[:, None]).astype(np.float32))
                alp.append(np.clip(a, 0, .98).astype(np.float32))
        key, col, alp = np.concatenate(key), np.concatenate(col), np.concatenate(alp)
        r = np.argsort(key, kind='stable')
        px, col, alp = key[r] // 65536, col[r], alp[r]
        ln = np.log1p(-alp)
        cs = np.cumsum(ln, dtype=np.float64)
        first = np.r_[True, px[1:] != px[:-1]]
        base = np.maximum.accumulate(np.where(first, np.arange(len(px)), 0))
        through = np.exp(cs - ln - (cs - ln)[base])       # what is left of the light in front of this piece of hair
        acc = np.stack([np.bincount(px, col[:, c] * alp * through, W * HH) for c in range(3)], 1).reshape(HH, W, 3)
        share = 1 - np.exp(np.bincount(px, ln, W * HH)).reshape(HH, W)
        im = im * (1 - share[..., None]) + acc
    small = lambda a: cv2.resize(a.astype(np.float32), (w, h), interpolation=cv2.INTER_AREA)
    return small(im), small(share)
