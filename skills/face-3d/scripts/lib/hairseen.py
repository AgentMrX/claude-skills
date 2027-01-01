"""What the frames show of the hair: where it is, how high it stands, which way it runs, how bright it is against the skin beside it."""
import os
import warnings
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from core import normals, project, raster
from project import NSKIN, SEG
from strands import Skin, at, ears, fade, outer, unit

LUM = np.array([.2126, .7152, .0722])
# side view (z, y) of the generic ICT head, cm: where hair can be at all, and where it usually grows
CAN = [(12, 7.6), (7.4, 7.4), (6.8, 6.4), (6.7, 3.4), (5.6, 1.0), (4.9, -.6), (3.1, -1.2), (2.0, -1.2), (2.3, 3.4), (.9, 4.2), (-.8, 4.1),
       (-1.8, 3.0),
       (-2.1, .5), (-2.0, -1.6), (-2.6, -4), (-3.4, -7.6), (-14, -8.4), (-14, 20), (12, 20)]
USUAL = [(12, 9.3), (7.8, 9.2), (6.6, 8.2), (5.7, 6.0), (5.2, 4.3), (4.3, 3.4), (3.8, 1.4), (3.2, .5), (2.4, .5), (2.4, 3.6), (.9, 4.2),
         (-.8, 4.1),
         (-1.8, 3.0), (-2.2, .5), (-2.2, -1.6), (-2.9, -3.6), (-3.6, -5.0), (-14, -5.4), (-14, 20), (12, 20)]


def inside(poly, z, y, soft=.25):
    """1 inside a polygon of the side view, 0 outside, soft edge in cm"""
    im = np.zeros((900, 800), np.float32)
    q = np.round([((a + 20) * 20, (30 - b) * 20) for a, b in poly]).astype(np.int32)
    im = cv2.GaussianBlur(cv2.fillPoly(im, [q], 1.), (0, 0), soft * 20)
    m = lambda v, n: np.clip(v, 0, n - 1).astype(np.float32).reshape(-1, 1)
    return cv2.remap(im, m((z + 20) * 20, 800), m((30 - y) * 20, 900), cv2.INTER_LINEAR).ravel()


def zones(ict):
    """areas per skin point, read off the generic head, so they hold for every person: they travel with the points of the mesh"""
    g = ict['v'][:NSKIN].astype(float)
    x, y, z = abs(g[:, 0]), g[:, 1], g[:, 2]
    ear = np.zeros(NSKIN)
    ear[ears(ict)] = 1
    front = (z > 3) & (y < 7.4) & (x < 5.2)
    eye = (z > 5) & (abs(y - 3.6) < 1.5) & (x < 6)
    brow = (z > 5) & (y > 4.6) & (y < 7.2) & (x < 7)
    cheek = (z > 4) & (y > -2.2) & (y < 1.6) & (x > 2.4) & (x < 6.4)
    face = (z > 4.5) & (y > -7) & (y < 8.4) & ~eye & ~brow
    return dict(can=inside(CAN, z, y) * (1 - ear) * ~front, usual=inside(USUAL, z, y, .35) * (1 - ear), ear=ear, cheek=cheek * 1.,
                face=face * (1 - ear),
                hair=(((y > 9.6) & (z < 3)) | ((z < -3) & (y > 1.5))) * 1.,
                skin=(face & ((y < 1.6) & (y > -1.5) | (y > 7.2) & (x < 3.5))) * 1.,
                top=fade(y, 9, 12), side=fade(x, 4, 6) * (1 - fade(y, 9, 12)), back=fade(z, -2, -5))


class Samples:
    """many even places on the skin of head and neck, with normals of the skull and the zones"""

    def __init__(s, P, n=200000):
        s.ict, s.head = P.ict(), P.head()
        s.V = s.head['V'][:NSKIN].astype(float)
        s.F = outer(s.ict)
        g = s.ict['v'].astype(float)[s.F].mean(1)
        low = (g[:, 1] < -10) | ((g[:, 1] < -7) & (abs(g[:, 0]) > 7))
        s.skin = Skin(s.V, s.F[~low], n)
        s.X, s.N, s.tree = s.skin.X, s.skin.N, s.skin.tree
        z = zones(s.ict)
        s.can, s.ears = z['can'], ears(s.ict)
        s.zone = {k: at(v.astype(float), s.skin.tri, s.skin.bary) for k, v in z.items()}
        s.gen = at(s.ict['v'].astype(float), s.skin.tri, s.skin.bary)          # the same places on the generic head
        grow = np.where(s.zone['ear'] < .3)[0]                                  # smooth skull: the surface hair lies on, ears left out
        s.st = cKDTree(s.X[grow])
        s.Ns = unit(s.N[grow][s.st.query(s.X, k=200, workers=4)[1]].mean(1))
        s.per = float(np.linalg.norm(np.cross(s.V[s.F[~low][:, 1]] - s.V[s.F[~low][:, 0]], s.V[s.F[~low][:, 2]] - s.V[s.F[~low][:, 0]]),
                                     axis=1).sum() / 2 / n)

    def smooth(s, a, r, k=60, ok=None):
        """average of a over the neighbours within about r cm"""
        d, i = s.tree.query(s.X, k=k, workers=4)
        w = np.exp(-(d / r) ** 2) * (1 if ok is None else ok[i])
        w = w + 1e-12
        return ((w[..., None] if a.ndim > 1 else w) * a[i]).sum(1) / (w.sum(1)[:, None] if a.ndim > 1 else w.sum(1))


def bilin(im, x, y, fill=0):
    """values of a picture at places in our pixel coordinates (middle of the first pixel = .5)"""
    n = len(x)
    if n == 0:
        return np.zeros((0,) + im.shape[2:], np.float32)
    m = (n + 4095) // 4096 * 4096
    a, b = np.zeros(m, np.float32), np.zeros(m, np.float32)
    a[:n], b[:n] = x - .5, y - .5
    r = cv2.remap(im.astype(np.float32), a.reshape(-1, 4096), b.reshape(-1, 4096), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                  borderValue=fill)
    return r.reshape((m,) + im.shape[2:])[:n]


class View:
    """one frame, made small to about `res` pixels per cm: linear picture, matte, classes, depth of the head"""

    def __init__(s, P, c, S, res):
        s.c, s.clip, s.idx = c, c['clip'], c['idx']
        s.C = -c['R'].T @ c['t']
        s.dist = float(np.linalg.norm(s.C - [0, 6, 0]))
        s.s = min(1., res * s.dist / c['f'])
        s.px = c['f'] * s.s / s.dist                                            # pixels per cm
        im = P.frame(s.clip, s.idx, s.s)
        s.h, s.w = im.shape[:2]
        s.bgr, s.hdr = im, lambda b: P.linear(b, s.clip).astype(np.float32)
        has = lambda k: os.path.exists(P.w(k, s.clip, f'{s.idx:05d}.png'))
        m, g = P.mask(s.clip, s.idx) if has('mask') else None, P.seg(s.clip, s.idx) if has('seg') else None
        size = lambda a, how: cv2.resize(a, (s.w, s.h), interpolation=how)
        s.mask = np.full((s.h, s.w), 255, np.uint8) if m is None else size(m, cv2.INTER_AREA)
        s.nomatte = m is None
        s.seg = None if g is None else size(g, cv2.INTER_NEAREST)
        s.q = project(S.V, c, s.s)
        s.on, _, s.z = raster(s.q, S.F, s.w, s.h)

    @property
    def lin(s):
        """the picture in linear light; made when needed, because 36 of them would fill the memory"""
        return s.hdr(s.bgr)

    def see(s, X, N, cmin=.3, tol=.25):
        """pixel places, which of the points are seen, cosine of the view angle"""
        q = project(X, s.c, s.s)
        d = s.C - X
        co = (d * N).sum(1) / np.linalg.norm(d, axis=1)
        x, y = q[:, 0], q[:, 1]
        ok = (x > 3) & (y > 3) & (x < s.w - 4) & (y < s.h - 4) & (co > cmin) & (q[:, 2] > 0)
        k = np.where(ok)[0]
        ok[k] = q[k, 2] < s.z[y[k].astype(int), x[k].astype(int)] + tol
        return q, ok, co


def choose(P, n, use='hair', hold=False):
    """n solved frames that look at the head from as many different directions as possible, sharp ones first"""
    C = P.cams()
    fr = [f for f in P.frames(use, hold) if C.get(f['clip'], f['idx']) and os.path.exists(P.w('full', f['clip'], f"{f['idx']:05d}.jpg"))]
    if not fr:
        return []
    c = [C.get(f['clip'], f['idx']) for f in fr]
    d = unit(np.array([-a['R'].T @ a['t'] - [0, 6, 0] for a in c]))
    q = np.array([f.get('sharp', 1.) for f in fr])
    q = q / max(np.median(q), 1e-6)
    pick = [int(q.argmax())]
    while len(pick) < min(n, len(fr)):
        far = np.degrees(np.arccos(np.clip((d @ d[pick].T).max(1), -1, 1)))
        far[pick] = -1
        pick.append(int((far * np.clip(q, .3, 1.5) + 1e-3 * q).argmax()))
    return [c[k] for k in pick]


def light_strands(P, S, views, most=8):
    """single light hairs at the sides of the head, seen in full size: how red they are against the dark ones between them (1 = the same;
    skin that shines through is redder, a white hair or shine is less red), and how bright they are against skin -> (redness, brightness)"""
    red, light = [], []
    turned = sorted(views, key=lambda v: -abs(v.C[0]) / v.dist)[:most]
    for v in turned:
        v = View(P, v.c, S, 100)
        cheek = v.see(S.X, S.N, .5)
        k = cheek[1] & (abs(S.X[:, 1] - 1) < 3) & (S.X[:, 2] > 3)
        q, ok, _ = v.see(S.X + S.Ns * .8, S.Ns, .5, 1.5)
        ok &= (abs(S.X[:, 0]) > 5.5) & (S.X[:, 1] > 2) & (S.X[:, 1] < 9)
        if v.seg is None or v.px < 60 or k.sum() < 200 or ok.sum() < 150:
            continue
        im = v.lin
        area = np.zeros((v.h, v.w), np.uint8)
        area[q[ok, 1].astype(int), q[ok, 0].astype(int)] = 1
        area = cv2.dilate(area, np.ones((int(.3 * v.px),) * 2, np.uint8))
        area &= cv2.erode(((v.seg == SEG['hair']) & (v.mask > 240)).astype(np.uint8), np.ones((9, 9), np.uint8))
        if area.sum() < 3000:
            continue
        skin = np.median(bilin(im, *cheek[0][k, :2].T), 0)
        wide = cv2.GaussianBlur(im, (0, 0), .07 * v.px)
        fine = ((cv2.GaussianBlur(im, (0, 0), .7) - wide) / skin)[area > 0]
        wide = (wide / skin)[area > 0]
        l = fine @ LUM
        strand = fine[l > np.quantile(l, .93)].mean(0)
        dark = np.maximum((wide + fine)[l < np.quantile(l, .2)].mean(0), 1e-3)
        red.append(strand[0] / max(strand[2], 1e-3) / (dark[0] / dark[2]))
        light.append(float(strand @ LUM))
    return (float(np.median(red)), float(np.median(light))) if len(red) > 2 else (1., 0.)


def parallel(f, items, n=4):
    """f over the items in n threads (pictures are read and filtered outside Python's lock)"""
    with ThreadPoolExecutor(n) as e:
        return list(e.map(f, items))


# ---------- hair or not: a small classifier that learns this person's hair from the class picture or from the head itself
def features(v, cheek):
    """14 numbers per pixel, all relative to the person's own cheek: brightness, colour, roughness at several sizes"""
    b = lambda a, cm: cv2.GaussianBlur(a, (0, 0), max(.5, cm * v.px))
    lin = v.lin
    l = lin @ LUM.astype(np.float32)
    light = np.log(l / float(cheek @ LUM) + .03).astype(np.float32)
    rg = np.log((lin[..., 0] + .01) / (lin[..., 1] + .01)).astype(np.float32) - np.float32(np.log((cheek[0] + .01) / (cheek[1] + .01)))
    bg = np.log((lin[..., 2] + .01) / (lin[..., 1] + .01)).astype(np.float32) - np.float32(np.log((cheek[2] + .01) / (cheek[1] + .01)))
    o = [b(a, r) for r in (.07, .28) for a in (light, rg, bg)] + [b(light, .7)]
    for r in (.2, .5):
        m = b(light, r)
        o.append(np.sqrt(np.maximum(b(light * light, r) - m * m, 0)))
    o.append(b(np.abs(light - b(light, .06)), .2) * 5)
    return np.stack(o, -1)


def quad(X):
    """the numbers, their squares and products"""
    i, j = np.triu_indices(X.shape[1])
    return np.concatenate([np.ones((len(X), 1), X.dtype), X, X[:, i] * X[:, j]], 1)


class Paint:
    """hair probability per pixel for one clip"""

    def __init__(s, views, S):
        X, Y = [], []
        rng, s.auc = np.random.default_rng(0), None
        for v in views:
            f = features(v, v.cheek).reshape(-1, 10)
            hair, skin = labels(v, S)
            for m, y in ((hair, 1), (skin, 0)):
                k = np.flatnonzero(m)
                k = k[rng.permutation(len(k))[:1500]]
                X.append(f[k])
                Y.append(np.full(len(k), y))
        X, Y = np.concatenate(X), np.concatenate(Y)
        s.ok = min((Y == 1).sum(), (Y == 0).sum()) > 200
        if not s.ok:
            return
        s.m, s.d = X.mean(0), X.std(0) + 1e-3
        Q = quad(np.clip((X - s.m) / s.d, -4, 4))
        s.a = s.fit(Q, Y)
        r = np.argsort(np.argsort(Q @ s.a))
        n1, n0 = (Y == 1).sum(), (Y == 0).sum()
        s.auc = float((r[Y == 1].sum() - n1 * (n1 - 1) / 2) / (n1 * n0))
        # labels from the head alone: long hair can lie on the cheeks
        for _ in range(0 if any(v.seg is not None for v in views) else 2):
            wrong = (Q @ s.a > 0) != (Y == 1)
            if min((~wrong & (Y == 1)).sum(), (~wrong & (Y == 0)).sum()) > 200:
                s.a = s.fit(Q[~wrong], Y[~wrong])

    def fit(s, Q, Y):
        """weights that separate hair (1) from skin (0): logistic regression by Newton steps"""
        w = np.where(Y == 1, .5 / Y.mean(), .5 / (1 - Y.mean()))
        t, a = np.where(Y == 1, .98, .02), np.zeros(Q.shape[1])
        for _ in range(12):
            p = 1 / (1 + np.exp(-np.clip(Q @ a, -30, 30)))
            h = w * np.maximum(p * (1 - p), 1e-3)
            H = (Q * h[:, None]).T @ Q + 3. * np.eye(Q.shape[1])
            a += np.linalg.solve(H, Q.T @ (w * (t - p)) - 3. * a)
        return a

    def __call__(s, v):
        """probability of hair for every pixel of a view"""
        m = (v.mask[::2, ::2] > 60).copy()                                      # every second pixel is enough, then enlarged again
        c, r = project(np.array([[0, 6., 0]]), v.c, v.s)[0] / 2, 26 * v.px / 2
        yy, xx = np.mgrid[:m.shape[0], :m.shape[1]]
        m &= (xx - c[0]) ** 2 + (yy - c[1]) ** 2 < r * r
        f = np.clip((features(v, v.cheek)[::2, ::2][m] - s.m) / s.d, -4, 4).astype(np.float32)
        o, a = np.zeros(m.shape, np.float32), s.a.astype(np.float32)
        p = [quad(f[k:k + 65536]) @ a for k in range(0, len(f), 65536)]
        o[m] = 1 / (1 + np.exp(-np.clip(np.concatenate(p), -30, 30))) if p else 0
        return cv2.resize(o, (v.w, v.h), interpolation=cv2.INTER_LINEAR)


def labels(v, S):
    """pixels that are surely hair and surely not hair, from the class picture; without it from the matte and the projected head"""
    er = lambda m, cm: cv2.erode(m.astype(np.uint8), np.ones((max(1, int(cm * v.px)) * 2 + 1,) * 2, np.uint8)) > 0
    inm = v.mask > 200
    if v.seg is not None:
        return er((v.seg == SEG['hair']) & inm, .2), er(np.isin(v.seg, (SEG['face'], SEG['body'])) & inm, .2)
    zone = zones(S.ict)
    t = S.F[v.on.clip(0), 0]
    on = v.on >= 0
    q = v.q[(zone['hair'] > .5)]
    hair = on & (zone['hair'][t] > .5)
    out = inm & ~(cv2.dilate(on.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=max(1, int(.2 * v.px))) > 0)
    yy, xx = np.mgrid[:v.h, :v.w]
    a, b = np.median(q[:, :2], 0), 9 * v.px
    if not v.nomatte:
        hair |= out & ((xx - a[0]) ** 2 + (yy - a[1]) ** 2 < b * b)
    skin = on & (zone['skin'][t] > .5) & (cv2.GaussianBlur(v.lin, (0, 0), max(.5, .1 * v.px)) @ LUM > .3 * float(v.cheek @ LUM))
    return er(hair & inm, .15), er(skin & inm, .15)


def load(P, S, cams, res):
    """views with their own cheek colour; frames without a visible cheek take the median of their clip"""
    V = parallel(lambda c: View(P, c, S, res), cams)
    ck = np.where(S.zone['cheek'] > .9)[0][::3]
    for v in V:
        q, ok, _ = v.see(S.X[ck], S.N[ck], .45)
        ok &= bilin(v.mask, q[:, 0], q[:, 1]) > 200
        if v.seg is not None:
            ok[ok] = v.seg[q[ok, 1].astype(int), q[ok, 0].astype(int)] != SEG['hair']
        c = bilin(v.lin, *q[ok, :2].T)
        # long hair on the cheek: only what is as bright as the bare part
        if len(c) > 100:
            low, high = np.percentile(c @ LUM, [25, 85])
            c = c[c @ LUM > .5 * high] if high > 3 * low else c
        v.cheek = np.median(c, 0) if len(c) > 100 else None
    for v in V:
        if v.cheek is None:
            near = [u.cheek for u in V if u.cheek is not None and u.clip == v.clip] or [u.cheek for u in V if u.cheek is not None]
            v.cheek, v.faceless = (np.median(near, 0) if near else np.median(v.lin[v.mask > 128], 0)), True
        v.cheek = np.maximum(v.cheek, .004)
    return V


def hairness(V, S):
    """v.hair = probability of hair per pixel for every view -> AUC per clip (how well hair and skin differ)"""
    if not hasattr(S, 'paint'):
        S.paint = {}
        for clip in sorted({v.clip for v in V}):
            p = Paint([v for v in V if v.clip == clip], S)
            S.paint[clip] = p if p.ok else S.paint.get('all') or S.paint.setdefault('all', Paint(V, S))

    def paint(v):
        """fills v.hair, 0 to 1: how sure each pixel of the view is hair"""
        p = S.paint.get(v.clip) or next(iter(S.paint.values()))
        v.hair = p(v) if p.ok else (v.seg == SEG['hair']).astype(np.float32) if v.seg is not None else np.zeros((v.h, v.w), np.float32)
        # the class picture says where roughly, the pixels say where exactly
        if v.seg is not None:
            wide = cv2.dilate((v.seg == SEG['hair']).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=max(1, int(.7 * v.px)))
            v.hair = v.hair * cv2.GaussianBlur(wide.astype(np.float32), (0, 0), .2 * v.px) * (v.seg != SEG['cloth'])
    parallel(paint, V)
    return {k: p.auc for k, p in S.paint.items() if k != 'all'}


def scalp_classes(V, S):
    """what lies on the skull where hair usually grows: share of hair, share of cloth or other things, or None without class pictures"""
    k = np.where((S.zone['usual'] > .95) & (S.zone['ear'] < .05))[0][::5]
    n, hair, other = 0, 0, 0
    for v in V:
        if v.seg is None:
            continue
        q, ok, _ = v.see(S.X[k], S.Ns[k], .4)
        c = v.seg[q[ok, 1].astype(int), q[ok, 0].astype(int)]
        n, hair, other = n + len(c), hair + (c == SEG['hair']).sum(), other + np.isin(c, (SEG['cloth'], SEG['other'])).sum()
    return (hair / n, other / n) if n > 500 else None


def unlike_skin(V, S):
    """how much the top and back of the head differ from the skin of forehead and cheeks in brightness, colour and roughness: under 1 =
    bare"""
    d = []
    for v in V:
        f = features(v, v.cheek)
        m = []
        for z in ('hair', 'skin'):
            k = np.where(S.zone[z] > .9)[0][::7]
            q, ok, _ = v.see(S.X[k], S.Ns[k], .45)
            m.append(np.median(f[q[ok, 1].astype(int), q[ok, 0].astype(int)], 0) if ok.sum() > 150 else None)
        if m[0] is not None and m[1] is not None:
            d.append(np.abs(m[0] - m[1])[[3, 4, 5, 9]] / [.45, .12, .16, .25])
    return float(np.linalg.norm(np.median(d, 0))) if len(d) > 2 else None


# ---------- how much of the skin is covered
class Beside:
    """brightness of the bare skin beside every sample in one picture: hair and skin are always compared in the same light"""

    def __init__(s, S, bare):
        s.S, s.bare, s.rng = S, bare, np.random.default_rng(1)
        s.grid = s.rng.permutation(len(S.X))[:5000]
        d, s.i = cKDTree(S.X[s.grid]).query(S.X, k=4, workers=4)
        w = 1 / (d + .05)
        s.w = w / w.sum(1, keepdims=True)

    def __call__(s, val, skin, reach=7.):
        """val = brightness per sample, skin = samples that show bare skin now -> brightness of the skin near every sample, nan where none
        is near"""
        o = np.full(len(s.S.X), np.nan, np.float32)
        if len(skin) < 300:
            return o
        skin = skin[val[skin] > .35 * np.median(val[skin])]
        skin = skin[np.random.default_rng(1).permutation(len(skin))[:5000]]
        d, j = cKDTree(s.S.X[skin]).query(s.S.X[s.grid], k=min(100, len(skin)))
        v, w = val[skin][j], np.exp(-(d / 2.2) ** 2) + 1e-6
        r = np.argsort(v, 1)
        vs, ws = np.take_along_axis(v, r, 1), np.cumsum(np.take_along_axis(w, r, 1), 1)
        ref = vs[np.arange(len(vs)), (ws < .65 * ws[:, -1:]).sum(1).clip(0, vs.shape[1] - 1)]
        near = (d[:, 0] < reach)[s.i[:, 0]]
        o[near] = np.maximum((s.w * ref[s.i]).sum(1), 1e-4)[near]
        return o


def coverage(V, S):
    """share of hair per sample, 0-1, from the classifier and from brightness against the skin nearby. -> a, seen (views), r (brightness
    ratio)"""
    n = len(S.X)
    bare = (S.zone['face'] > .5) | (S.zone['can'] < .02) & (S.zone['ear'] < .1)
    S.beside = Beside(S, bare)

    def one(v):
        """what one view says about every sample of the skin"""
        q, ok, co = v.see(S.X, S.N, .28)
        l = cv2.GaussianBlur((v.lin @ LUM.astype(np.float32)), (0, 0), max(.5, .06 * v.px))
        m = cv2.erode(v.mask, np.ones((5, 5), np.uint8))
        k = np.where(ok)[0]
        k = k[bilin(m, *q[k, :2].T) > 190]
        p, val = bilin(v.hair, *q[k, :2].T), np.zeros(n, np.float32)
        val[k] = bilin(l, *q[k, :2].T)
        o = [np.full(n, np.nan, np.float32) for _ in range(3)]
        o[0][k], o[2][k] = p, np.maximum(co[k], 0) ** 4 * min(1, v.c['f'] / v.dist / 60) ** 2 + 1e-3
        o[1][k] = (val / S.beside(val, k[(p < .1) & bare[k]]))[k]
        return o
    A = parallel(one, V)
    Pp, Rr, Ww = (np.array([a[k] for a in A]) for k in range(3))
    Ww = np.where(np.isfinite(Pp), Ww, 0)
    best = np.argsort(-Ww, 0)[:7]
    w = np.take_along_axis(Ww, best, 0)
    p = (w * np.nan_to_num(np.take_along_axis(Pp, best, 0))).sum(0) / np.maximum(w.sum(0), 1e-9)
    seen = (Ww > 0).sum(0)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        r = np.nanmedian(Rr, 0)
    return np.where(seen >= 2, p, np.nan), seen, r


def fill(S, p, r, seen, trace=None):
    """makes one clean hair area: thin places keep their share, lamp glare and grey strands inside the hair are filled, unseen skin gets
    the usual hair area"""
    can, usual, known = S.zone['can'], S.zone['usual'], np.isfinite(p)
    full = known & (p > .85) & (usual > .5)
    lvl = float(np.nanmedian(r[full])) if np.isfinite(r[full]).sum() > 500 else 1.
    a = np.nan_to_num(p)
    # hair clearly darker than skin: brightness tells the share in thin places
    if lvl < .62:
        g = np.where(full & np.isfinite(r))[0]
        d, j = cKDTree(S.X[g]).query(S.X, k=60, workers=4)
        w = np.exp(-(d / 1.3) ** 2) + 1e-9
        h = np.clip((w * np.minimum(r[g][j], .8)).sum(1) / w.sum(1), .05, .62)
        dark = np.clip((1 - np.nan_to_num(r, nan=1.)) / (1 - h), 0, 1)
        a = np.where(np.isfinite(r), .5 * a + .5 * dark, a)
    a = fade(S.smooth(a, .10, 24, known), .08, .92) * np.clip(can * 1.5, 0, 1)
    raw = S.smooth(a, .7, 120, known)
    lo = np.where(known & (a < .5))[0]
    if len(lo) > 50:
        r0 = 2.6 * (S.per / np.pi) ** .5
        e = cKDTree(S.X[lo]).query_pairs(max(.16, r0), output_type='ndarray')
        lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(lo),) * 2))[1]
        size = np.bincount(lab) * S.per
        face = np.bincount(lab, weights=S.zone['face'][lo] > .5) * S.per
        p_ = np.bincount(lab, weights=np.nan_to_num(p[lo])) * S.per / np.maximum(size, 1e-9)
        views = np.bincount(lab, weights=seen[lo]) * S.per / np.maximum(size, 1e-9)
        real = (face > 3) | ((size > 10) & (p_ < .2) & (views > 3))              # joined to the face, or a large bare crown
        bare = np.zeros(len(p), bool)
        bare[lo[real[lab]]] = True
        near = cKDTree(S.X[bare]).query(S.X, workers=4)[0] if bare.any() else np.full(len(p), 9.)
        a = np.where(known & (near > .4) & (can > .5), 1., a)
    if known.any():
        d, j = cKDTree(S.X[known]).query(S.X[~known], k=12, workers=4)
        w = np.exp(-(d / .8) ** 2) + 1e-9
        close = np.exp(-(d[:, 0] / 1.) ** 2)
        a[~known] = (w * a[known][j]).sum(1) / w.sum(1) * close + usual[~known] * (1 - close)
    else:
        a = usual.copy()
    if trace is not None:                                                       # hairline read by eye: hair on the side of the crown only
        d, i = cKDTree(trace).query(S.X)
        crown = np.array([0, 13., -3.]) - S.X
        up = ((S.X - trace[i]) * unit(crown - (crown * S.Ns).sum(1, keepdims=True) * S.Ns)).sum(1)
        w = fade(d, 2., 1.2) * (S.gen[:, 2] > 1)
        a = a * (1 - w) + fade(up, -.12, .12) * w
    nape = fade(S.gen[:, 1], -2.2, -3.8) * (S.gen[:, 2] < -1.5)                 # long thin tails of hair down the neck are shadows
    a = a * (1 - nape) + fade(S.smooth(a, 1.1, 260), .35, .75) * nape
    return S.smooth(a, .10, 24), raw


# ---------- how high the hair stands, and how far it hangs
def height(V, S, a, far=7., step=.1, low=15):
    """cm from the skin to the outside of the hair, along the normal of the skull; from the mattes: the lowest that nearly all views
    allow"""
    rng = np.random.default_rng(0)
    q = np.where(a > .3)[0]
    q = q[rng.permutation(len(q))[:14000]]
    X, N, sv = S.X[q], S.Ns[q], np.arange(0, far + .01, step)
    Y = (X[:, None] + N[:, None] * sv[None, :, None]).reshape(-1, 3)

    def one(v):
        """the matte of one view along the way out of the skin, for every sample"""
        if v.nomatte:
            return np.full(len(q), np.nan)
        m = v.mask.astype(np.float32)
        if v.seg is not None:
            m = np.where((v.seg == SEG['cloth']) & (v.on < 0), 0, m)
        p = project(Y, v.c, v.s)
        val = bilin(m, p[:, 0], p[:, 1]).reshape(len(q), -1)
        ok = ((p[:, 0] > 3) & (p[:, 1] > 3) & (p[:, 0] < v.w - 4) & (p[:, 1] < v.h - 4)).reshape(len(q), -1)
        out = (val < 110) & ok
        first = np.where(out.any(1), out.argmax(1), 9999)
        last = np.where(ok.all(1), 9999, (~ok).argmax(1))
        d = v.C - X
        side = abs((d * N).sum(1)) < .6 * np.linalg.norm(d, axis=1)             # seen from the front, hair hides how high it stands
        good = ok[:, 0] & (val[:, 0] > 128) & (first < last) & side
        return np.where(good, sv[np.minimum(first, len(sv) - 1)], np.nan)
    R = np.array(parallel(one, V))
    n = np.isfinite(R).sum(0)
    h = np.full(len(q), np.nan)
    k = n > 2
    h[k] = np.nanpercentile(R[:, k], low, axis=0)
    return X, h


def spread_height(S, X, h, guess):
    """height for every sample, from the measured places; `guess` where nothing was measured within 3 cm"""
    k = np.isfinite(h)
    if k.sum() < 50:
        return np.full(len(S.X), guess), np.zeros(len(S.X))
    d, i = cKDTree(X[k]).query(S.X, k=30, workers=4)
    o = np.nanmedian(np.where(d < 3, h[k][i], np.nan), 1) if (d[:, 0] < 3).all() else np.where(d[:, 0] < 3, np.median(h[k][i], 1),
                                                                                               np.median(h[k]))
    return S.smooth(o, .8, 60), np.exp(-(d[:, 0] / 2.) ** 2)


def no_holes(S, H_, a):
    """where the head came out a little too wide the hair seems to have no height: it gets at least half of what lies around it"""
    k = np.where(a > .5)[0]
    if len(k) < 500:
        return H_
    k = k[np.random.default_rng(6).permutation(len(k))[:6000]]
    grid = k[:1500]
    wide = np.array([np.median(H_[k[j]]) for j in cKDTree(S.X[k]).query_ball_point(S.X[grid], 4.5)])
    d, i = cKDTree(S.X[grid]).query(S.X, k=12, workers=4)
    w = 1 / (d + .3) ** 2
    return np.maximum(H_, .5 * (w * wide[i]).sum(1) / w.sum(1))


# ---------- which way the hair runs
def lines(items, view, Y, n, shell, F, wmin=.12):
    """every view gives the plane that holds the hair line at a place; the direction that lies in all planes wins. view(item) makes one
    sharp view, only while it is needed: all of them together would fill the memory -> d (m,3) without sign, confidence"""
    m = len(Y)

    def one(item):
        """the directions of the hairs in one sharp view"""
        v = view(item)
        g = v.lin @ LUM.astype(np.float32)
        g = np.sqrt(np.maximum(g, 0)) * 255
        k = v.px / 70
        b = lambda a, r: cv2.GaussianBlur(a, (0, 0), max(.6, r * k))
        g = g / (b(g, 14) + 6)
        g = b(g, 1.1)
        gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
        J = [b(q, 6) for q in (gx * gx, gy * gy, gx * gy)]
        p = project(Y, v.c, v.s)
        _, _, z = raster(project(shell, v.c, v.s), F, v.w, v.h)
        d = v.C - Y
        co = (d * n).sum(1) / np.linalg.norm(d, axis=1)
        x, y = p[:, 0], p[:, 1]
        ok = np.where((x > 8) & (y > 8) & (x < v.w - 9) & (y < v.h - 9) & (co > wmin))[0]
        ok = ok[p[ok, 2] < z[y[ok].astype(int), x[ok].astype(int)] + .5]
        # the border is no hair direction
        rim = cv2.erode((v.mask > 200).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=max(1, int(.25 * v.px)))
        ok = ok[(bilin(rim, x[ok], y[ok]) > .9) & (bilin(v.hair, x[ok], y[ok]) > .5)]
        a, c, e = (bilin(q, x[ok], y[ok]) for q in J)
        th = .5 * np.arctan2(2 * e, a - c) + np.pi / 2
        coh = np.sqrt((a - c) ** 2 + 4 * e * e) / (a + c + 1e-6)
        u = np.stack([np.cos(th), -np.sin(th), np.zeros(len(ok))], 1)
        pn = unit(np.cross(unit(Y[ok] @ v.c['R'].T + v.c['t']), u)) @ v.c['R']
        w = np.clip(co[ok], .1, 1) * coh ** 2 * min(1, v.c['f'] / v.dist / 50) ** 2
        return ok, w, pn
    A, W, C2 = np.zeros((m, 3, 3)), np.zeros(m), []
    for ok, w, pn in parallel(one, items, 2):
        A[ok] += w[:, None, None] * pn[:, :, None] * pn[:, None, :]
        W[ok] += w
        C2.append(len(ok))
    d, j = cKDTree(Y).query(Y, k=40, workers=4)
    g = np.exp(-(d / .22) ** 2)
    ws = (g * W[j]).sum(1)
    As = (g[..., None, None] * A[j]).sum(1) / np.maximum(ws, 1e-6)[:, None, None]
    ev, vec = np.linalg.eigh(As + .05 * n[:, :, None] * n[:, None, :])
    conf = (ev[:, 1] - ev[:, 0]) / (ev.sum(1) + 1e-6)
    return vec[:, :, 0], np.where(ws > .3, conf, 0)


def combing(items, view, S, F):
    """the direction of the hair at the carrier points F, from the outside and from a little deeper -> d (n,3) without sign, confidence"""
    d, i = F.tree.query(S.V, k=8)
    shell = S.V + normals(S.V, S.F) * np.where(d[:, 0] < .45, F.H[i].mean(1) * .55, 0)[:, None]
    Y = np.concatenate([F.X + F.n * (F.H * q)[:, None] for q in (1., .72)])
    D, c = lines(items, view, Y, np.tile(F.n, (2, 1)), shell, S.F)
    n = len(F.X)
    k = c[n:] > c[:n]
    return np.where(k[:, None], D[n:], D[:n]), np.maximum(c[:n], c[n:])
