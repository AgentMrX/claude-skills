"""The outline of the head against the person matte: gaps in cm, the camera's own share, and one smooth movement that closes the rest."""
import os
import cv2
import numpy as np
import scipy.sparse as sp
from scipy.spatial import cKDTree
from core import project
from flow import anatomy, hits, sample
from project import NSKIN, SEG

ZONES = ('bone', 'cheek', 'jaw', 'chin', 'neck')
_zone = {}


def closest(V, F, X, k=12):
    """nearest surface point for every X -> corner ids (n,3), barycentric weights (n,3), distance (n,)"""
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    t = cKDTree((a + b + c) / 3).query(X, k=k)[1]
    a, ab, ac, p = a[t], (b - a)[t], (c - a)[t], X[:, None]
    dot = lambda u, v: (u * v).sum(-1)
    d00, d01, d11 = dot(ab, ab), dot(ab, ac), dot(ac, ac)
    d20, d21 = dot(p - a, ab), dot(p - a, ac)
    det = np.maximum(d00 * d11 - d01 * d01, 1e-14)
    v, w = (d11 * d20 - d01 * d21) / det, (d00 * d21 - d01 * d20) / det
    inside = (v >= 0) & (w >= 0) & (v + w <= 1)
    s = np.clip(d20 / np.maximum(d00, 1e-14), 0, 1)                             # else the nearest point of the three edges
    r = np.clip(d21 / np.maximum(d11, 1e-14), 0, 1)
    q = np.clip((d21 - d20 + d00 - d01) / np.maximum(d00 - 2 * d01 + d11, 1e-14), 0, 1)
    V_, W_ = np.stack([v, s, 0 * s, 1 - q], -1), np.stack([w, 0 * r, r, q], -1)
    D = np.linalg.norm(a[..., None, :] + V_[..., None] * ab[..., None, :] + W_[..., None] * ac[..., None, :] - p[..., None, :], axis=-1)
    D[..., 0] = np.where(inside, D[..., 0], 9e9)
    n = np.arange(len(X))
    j = D.reshape(len(X), -1).argmin(1)
    v, w = V_.reshape(len(X), -1)[n, j], W_.reshape(len(X), -1)[n, j]
    return F[t[n, j // 4]], np.stack([1 - v - w, v, w], 1), D.reshape(len(X), -1)[n, j]


def zone_of(A):
    """part of the face per skin point, by the generic head: index into ZONES, -1 = never used (hair region, ears, eyes, lips)"""
    if 'z' not in _zone:
        g, lm = A.gen[:NSKIN], A.gen[A.ict['lm']]
        line = lambda a, b: cKDTree(np.concatenate([np.linspace(lm[i], lm[i + 1], 12) for i in range(a, b)])).query(g)[0]
        z = np.full(NSKIN, -1)
        z[(g[:, 2] > 1) & (np.arange(NSKIN) < 6706)] = 0
        z[(abs(g[:, 0]) > 3.4) & (g[:, 1] < 2.8) & (g[:, 2] > 1) & (np.arange(NSKIN) < 6706)] = 1
        below = (g[:, 1] < np.interp(abs(g[:, 0]), np.sort(abs(lm[8:17, 0])), lm[8:17, 1][np.argsort(abs(lm[8:17, 0]))]) - .9)
        z[(below | (g[:, 2] < 0)) & (g[:, 1] < -3)] = 4                          # behind, the neck begins higher than the chin
        z[line(2, 14) < 1.5] = 2
        z[(line(6, 10) < 1.9) & (g[:, 2] > 5)] = 3
        z[A.ear[:NSKIN] | (A.d_eye[:NSKIN] < .5)] = -1
        _zone['z'] = z
    return _zone['z']


def silhouette(V, F, c, scale=.5, step=6):
    """outer edge of the drawn head: pixels p (full size), outward direction n, corner ids, weights"""
    h = hits(V, F, c, scale)
    m = cv2.copyMakeBorder(h.m.astype(np.uint8), 1, 1, 1, 1, cv2.BORDER_CONSTANT)
    q = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)[:, 0].astype(float) - 1
    k = np.exp(-(np.arange(-24, 25) / 8.) ** 2 / 2)
    s = np.stack([np.convolve(np.r_[q[-24:, i], q[:, i], q[:24, i]], k / k.sum(), 'valid') for i in (0, 1)], 1)
    t = np.roll(s, -5, 0) - np.roll(s, 5, 0)
    n = np.stack([t[:, 1], -t[:, 0]], 1) / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    if cv2.contourArea(q.astype(np.float32), True) < 0:
        n = -n
    H, W = h.m.shape
    j = np.arange(0, len(q), step)
    j = j[(q[j] > 4).all(1) & (q[j, 0] < W - 5) & (q[j, 1] < H - 5)]             # not where the picture ends
    at = np.full(h.m.shape, -1)
    at[h.m] = np.arange(len(h.tri))
    i = at[q[j, 1].astype(int), q[j, 0].astype(int)]
    return (q[j] + .5 + .5 * n[j]) / scale, n[j], h.tri[i], h.w[i]


def gaps(P, V, cam, clip, idx, zones=('cheek', 'jaw', 'chin'), hair=None, reach=1.1):
    """how far the photo's edge lies outside (+) or inside (-) the drawn edge, in cm of the head.
    Only where the person ends at free background and skin lies inside. hair (n,) = share of hair per point, left out above .3;
    reach = largest gap that is believed, cm"""
    A = anatomy(P)
    empty = dict(cm=np.zeros(0), vert=np.zeros(0, int), zone=np.zeros(0, int), used=False)
    if not os.path.exists(P.p('work', 'mask', clip, '%05d.png' % idx)):
        return empty
    mask = P.mask(clip, idx)
    p, n, tri, w = silhouette(V, A.outer, cam)
    z = zone_of(A)[tri[np.arange(len(tri)), w.argmax(1)]]
    ok = np.isin(z, [ZONES.index(k) for k in zones])
    if hair is not None:
        ok &= (hair[tri] * w).sum(1) < .3
    X = (V[tri] * w[..., None]).sum(1)
    ppc = cam['f'] / project(X, cam)[:, 2]                                           # pixels per cm at that depth
    u = np.arange(-reach - .15, reach + .1501, .025)
    at = p[:, None] + n[:, None] * (u[None, :, None] * ppc[:, None, None])
    ok &= ((at > 3) & (at < [cam['w'] - 4, cam['h'] - 4])).all((1, 2))
    p, n, tri, w, z, X, ppc, at = (q[ok] for q in (p, n, tri, w, z, X, ppc, at))
    if len(p) < 5:
        return empty
    m = sample(mask, at.reshape(-1, 2)).reshape(at.shape[:2]).astype(float) / 255
    have = os.path.exists(P.p('work', 'seg', clip, '%05d.png' % idx))
    seg = P.seg(clip, idx) if have else None
    cm, good = np.zeros(len(p)), np.zeros(len(p), bool)
    down = (m[:, :-1] >= .5) & (m[:, 1:] < .5)
    for i in np.where(down.any(1))[0]:
        for k in sorted(np.where(down[i])[0], key=lambda k: abs(u[k])):
            inner, outer = m[i, max(0, k - 14):max(1, k - 1)], m[i, k + 3:k + 18]
            if len(inner) > 5 and len(outer) > 9 and inner.mean() > .85 and outer.mean() < .12:
                cm[i], good[i] = u[k] + .025 * (m[i, k] - .5) / max(m[i, k] - m[i, k + 1], 1e-6), True
                break
    if seg is not None:
        q = p + n * ((cm - .22) * ppc)[:, None]
        s = seg[np.clip(q[:, 1].astype(int), 0, seg.shape[0] - 1), np.clip(q[:, 0].astype(int), 0, seg.shape[1] - 1)]
        good &= np.isin(s, [SEG['face'], SEG['body']])
    good &= abs(cm) < reach
    ray = X - (-cam['R'].T @ cam['t'])
    ray /= np.linalg.norm(ray, axis=1, keepdims=True)
    N = np.c_[n[:, 0], -n[:, 1], 0 * n[:, 0]] @ cam['R']                           # the picture normal as a direction at the head
    N -= ray * (N * ray).sum(1, keepdims=True)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    o = dict(cm=cm, zone=z, vert=tri[np.arange(len(tri)), w.argmax(1)], tri=tri, w=w, X=X, N=N, n=n, p=p, ppc=ppc)
    return dict({k: v[good] for k, v in o.items()}, used=bool(good.sum() >= 12))


def camera_share(g, r=None, sd=(.10, .30, .005)):
    """the part of the gaps that a slightly wrong camera explains: shift, turn and size with limits (cm, degrees, share)"""
    r = g['cm'] if r is None else r
    n, q = g['n'], (g['p'] - g['p'].mean(0)) / g['ppc'].mean()
    J = np.c_[n, n[:, 1] * q[:, 0] - n[:, 0] * q[:, 1], (n * q).sum(1)]
    prior = np.diag(1 / np.array([sd[0], sd[0], np.radians(sd[1]), sd[2]]) ** 2)
    x = np.zeros(4)
    for _ in range(8):
        e = r - J @ x
        w = 1 / (1 + (e / .08) ** 2) / .06 ** 2 / 6                              # neighbours are not independent: / 6
        x = np.linalg.solve(J.T @ (J * w[:, None]) + prior, J.T @ (w * r))
    return J @ x


def table(rows, share=None):
    """median and mean size of the gaps per zone after taking out the camera's share"""
    out = {}
    for k in ZONES:
        v = np.concatenate([(g['cm'] - camera_share(g))[g['zone'] == ZONES.index(k)] for g in rows if g['used']] or [np.zeros(0)])
        if len(v) > 20:
            out[k] = dict(median=round(float(np.median(abs(v))), 3), off=round(float(np.median(v)), 3), n=len(v))
    return out


def middle(t, names=('cheek', 'jaw', 'chin')):
    """one number of a table: mean of the medians"""
    v = [t[k]['median'] for k in names if k in t]
    return float(np.mean(v)) if v else 9.


def close_gaps(bend, N, rows, free, u, ell=1., strength=3., step=.6, large=.25):
    """one round: smooth movement u along the normals N of the points in `free` (0-1) that closes the gaps of all frames together.
    Gaps beyond `large` cm count less and less"""
    n = bend.n
    I, J, W, r, w = [], [], [], [], []
    count = 0
    for g in rows:
        if not g['used']:
            continue
        e = g['cm'] - camera_share(g)
        q = (free[g['tri']] * g['w']).sum(1)
        k = np.where(q > .05)[0]
        side = (N[g['tri'][k]] * g['N'][k][:, None]).sum(2)
        I.append(np.repeat(np.arange(count, count + len(k)), 3))
        J.append(g['tri'][k].ravel())
        W.append((g['w'][k] * side).ravel())
        r.append(np.clip(e[k], -2.4 * large, 2.4 * large))
        w.append(q[k] / (1 + (e[k] / large) ** 2))
        count += len(k)
    if not count:
        return u
    S = sp.csr_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), (count, n))
    r, w = np.concatenate(r), np.concatenate(w)
    seen = np.asarray(abs(S).T @ w).ravel()
    w = w * strength / np.median((seen / bend.M)[seen > 0])                      # strength = weight per cm2 where outlines pass
    hold = 1e-3 + 30 * (1 - free) ** 2
    H = S.T @ sp.diags(w) @ S + sp.diags(hold * bend.M)
    d = bend.solve(np.zeros(n), np.zeros((n, 1)), u[:, None], ell, 0., H, (S.T @ (w * r) - hold * bend.M * u)[:, None])[:, 0]
    return u + step * d
