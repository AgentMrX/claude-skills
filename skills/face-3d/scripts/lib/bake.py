"""From pictures to the skin map and back: UV layout, visibility, light on the head, hole filling, grain, software picture.

Texel maps are (res, res, ...) arrays; row 0 is the top of the map. A "lay" is the dict made by layout().
Pixel positions follow project.py: the left edge of a picture is 0, so cv2.remap needs them minus .5."""
import os

import cv2
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

from core import normals, project, raster, tris
from project import NS, NSKIN, SEG, shoulder, srgb, unsrgb

LUMA = np.float32([.25, .6, .15])                 # weights of R, G, B when only light and dark count
EAR_BOXES = ((0, .0, .108, .325, .615), (1, .17, .236, .462, .632))     # tile, u from the side, v from the top: ICT's own layout


def ramp(a, b, x):
    """0 at a, 1 at b, smooth between (a may be larger than b)"""
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grow(m, n):
    """mask made n texels wider (n > 0) or narrower (n < 0)"""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * abs(n) + 1,) * 2)
    return (cv2.dilate if n > 0 else cv2.erode)(np.asarray(m).astype(np.uint8), k) > 0


def size(a, n, how=None):
    """square map brought to n x n"""
    if a.shape[0] == n:
        return a
    how = how or (cv2.INTER_AREA if a.shape[0] > n else cv2.INTER_LINEAR)
    return cv2.resize(a.astype(np.float32), (n, n), interpolation=how)


def blur(x, s):
    """Gaussian blur; wide ones are done on a smaller copy, which looks the same and is much faster"""
    x = np.asarray(x, np.float32)
    k = int(max(1, min(s // 4, min(x.shape[:2]) // 32)))
    if k < 2:
        return cv2.GaussianBlur(x, (0, 0), float(s))
    h, w = x.shape[:2]
    a = cv2.resize(x, (max(1, w // k), max(1, h // k)), interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(a, (0, 0), s / k), (w, h), interpolation=cv2.INTER_LINEAR)


def mblur(x, m, s):
    """blur that only listens to texels with weight m, so that borders do not bleed in"""
    m = np.asarray(m, np.float32)
    a = blur(x * (m[..., None] if x.ndim == 3 else m), s)
    b = np.maximum(blur(m, s), 1e-4)
    return a / (b[..., None] if x.ndim == 3 else b)


# ---------- layout of the map on the head

def skin_faces(ict):
    """triangles of the outer skin: vertex ids (m,3), corner UV with tile (m,3,2)"""
    q = (ict['mat'] <= 1) & (ict['f'].max(1) < NSKIN)
    F, T = tris(ict['f'][q], ict['ft'][q])
    return F, ict['vt'][T][..., :2].astype(float)


def layout(ict, V, tile, res):
    """which place of the head every texel of one tile shows (0 = face, 1 = back of the head)"""
    F, uv = skin_faces(ict)
    q = np.floor(uv.mean(1)[:, 0]) == tile
    F, uv = F[q], uv[q] - [tile, 0]
    p = np.concatenate([uv[..., :1] * res, (1 - uv[..., 1:]) * res, np.ones(uv.shape[:2] + (1,))], -1)
    i, b, _ = raster(p.reshape(-1, 3), np.arange(3 * len(F)).reshape(-1, 3), res, res)
    ok = i >= 0
    lay = dict(tile=tile, res=res, ok=ok, tri=np.where(ok[..., None], F[np.maximum(i, 0)], 0).astype(np.int32), F=F)
    b = np.where(ok[..., None], b, 0)
    lay['bary'] = np.where(ok[..., None], np.concatenate([1 - b.sum(-1, keepdims=True), b], -1), 0).astype(np.float32)
    lay['Fall'] = tris(ict['f'][(ict['mat'] <= 1) & (ict['f'].max(1) < NS)])
    place(lay, V)
    d = np.linalg.norm(np.diff(lay['pos'], axis=1), axis=2)[ok[:, 1:] & ok[:, :-1]]
    lay['cm'] = float(np.median(d))               # width of one texel on the head
    return lay


def place(lay, V):
    """moves the layout to another pose of the same head (closed lids)"""
    F = lay['Fall'][(lay['Fall'] < NSKIN).all(1)]
    n = np.zeros((len(V), 3))
    n[:NSKIN] = normals(V[:NSKIN], F)
    lay['V'] = V
    lay['pos'] = lerp(lay, V)
    m = lerp(lay, n)
    lay['nrm'] = m / np.maximum(np.linalg.norm(m, axis=2, keepdims=True), 1e-9)
    return lay


def lerp(lay, A):
    """values per vertex -> values per texel; vertices beyond the end of A count as 0"""
    A = np.asarray(A, np.float32)
    if len(A) < len(lay['V']):
        A = np.concatenate([A, np.zeros((len(lay['V']) - len(A),) + A.shape[1:], np.float32)])
    b = lay['bary']
    return sum(A[lay['tri'][..., k]] * (b[..., k] if A.ndim == 1 else b[..., k, None]) for k in range(3))


def gather(lay, img, w):
    """values per texel -> weighted sum per outer skin vertex, and the sum of the weights"""
    q = lay['ok'] & (w > 0)
    t, b, c, w = lay['tri'][q], lay['bary'][q] ** 2 * w[q][:, None], img[q], None
    s, n = np.zeros((NSKIN, img.shape[2])), np.zeros(NSKIN)
    for k in range(3):
        n += np.bincount(t[:, k], b[:, k], NSKIN)[:NSKIN]
        for j in range(img.shape[2]):
            s[:, j] += np.bincount(t[:, k], b[:, k] * c[:, j], NSKIN)[:NSKIN]
    return s, n


def ears(lay):
    """texels of the outer ears; the places are the same for every ICT head"""
    r = lay['res']
    m = np.zeros((r, r), bool)
    for t, u0, u1, v0, v1 in EAR_BOXES:
        if t == lay['tile']:
            m[int(v0 * r):int(v1 * r), int(u0 * r):int(u1 * r)] = True
    return (m | m[:, ::-1]) & lay['ok']


def bleed(img, ok, inside=2):
    """carries the colours past the border of the map pieces, so that nothing foreign shows at the seams"""
    m = grow(ok, -inside)
    lab = cv2.distanceTransformWithLabels((~m).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)[1]
    at = np.flatnonzero(m)
    lut = np.zeros(lab.max() + 1, np.int64)
    lut[lab.ravel()[at]] = at
    out = img.reshape(-1, *img.shape[2:])[lut[lab.ravel()]].reshape(img.shape)
    return np.where(m[..., None] if img.ndim == 3 else m, img, out)


# ---------- looking at the head through one camera

def view(lay, V, cam, eps=.12):
    """per texel: pixel x, y (f32), cosine to the camera, visible (bool), pixels per cm"""
    w, h, s = cam['w'], cam['h'], 540. / min(cam['w'], cam['h'])
    p = project(V, cam, s)
    F = lay['Fall'][(p[lay['Fall'], 2] > 2).all(1)]
    zb = raster(p, F, round(w * s), round(h * s))[2]
    zb = cv2.erode(np.where(zb < 1e5, zb, 1e6).astype(np.float32), np.ones((3, 3), np.uint8))
    R, t = cam['R'].astype(np.float32), cam['t'].astype(np.float32)
    q = project(lay['pos'], {**cam, 'R': R, 't': t}).astype(np.float32)
    x, y, z = q[..., 0], q[..., 1], q[..., 2]
    e = -R.T @ t - lay['pos']
    c = (e * lay['nrm']).sum(-1) / np.maximum(np.linalg.norm(e, axis=-1), 1e-6)
    zs = cv2.remap(zb, x * s - .5, y * s - .5, cv2.INTER_NEAREST, borderValue=0)
    m = 12 * max(w, h) / 3840
    inside = (x > m) & (y > m) & (x < w - m) & (y < h - m) & (z > 2)
    return x, y, c, lay['ok'] & inside & (z < zs + eps + .25 * np.clip(1 - c, 0, 1)), cam['f'] / np.maximum(z, 1e-3)


def picture(P, kind, clip, idx):
    """matte or class picture of a frame, None when it was not made"""
    return getattr(P, kind)(clip, idx) if os.path.exists(P.p('work', kind, clip, f'{idx:05d}.png')) else None


def allowed(P, clip, idx):
    """where one frame shows bare skin of this person, quarter size, 0-255; matte alone when there is no class picture"""
    m, s = picture(P, 'mask', clip, idx), picture(P, 'seg', clip, idx)
    if m is None and s is None:
        return None
    a = m if m is not None else np.where(s > 0, 255, 0).astype(np.uint8)
    n = (a.shape[1] // 4, a.shape[0] // 4)
    a = cv2.resize(a, n, interpolation=cv2.INTER_AREA)
    if s is not None:
        c = cv2.resize(s, n, interpolation=cv2.INTER_NEAREST)
        a = np.minimum(a, np.where((c == SEG['face']) | (c == SEG['body']), 255, 0).astype(np.uint8))
    return cv2.erode(a, np.ones((5, 5), np.uint8))


def sample(P, lay, V, cam, clip, idx, field='colour'):
    """one frame laid on the map: value per texel and weight = cosine where the texel is seen, else 0.
    colour = linear RGB, seg = class number, mask = person matte 0-1"""
    x, y, c, vis, res = view(lay, V, cam)
    im = P.frame(clip, idx) if field == 'colour' else picture(P, field, clip, idx)
    if im is None:
        return None, None
    if field == 'seg':
        v = cv2.remap(im, x - .5, y - .5, cv2.INTER_NEAREST)
    else:
        k = max(1, int(lay['cm'] * np.median(res[vis]))) if vis.any() else 1          # pixels per texel: shrink first, no sparkle
        im = im if k == 1 else cv2.resize(im, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA)
        v = cv2.remap(im, x / k - .5, y / k - .5, cv2.INTER_LINEAR)
        v = P.linear(v, clip) if field == 'colour' else v.astype(np.float32) / 255
    return v, np.where(vis, np.clip(c, 0, 1), 0).astype(np.float32)


# ---------- light that reaches the skin

def sphere(n):
    """n even directions"""
    i = np.arange(n) + .5
    a, b = np.arccos(1 - 2 * i / n), np.pi * (1 + 5 ** .5) * i
    return np.stack([np.cos(b) * np.sin(a), np.cos(a), np.sin(b) * np.sin(a)], 1)


def openness(V, F, n=256, px=640):
    """how much of n directions every outer skin vertex sees past the head itself, times the cosine: (NSKIN, n)"""
    D = sphere(n)
    N = normals(V[:NSKIN], F[(F < NSKIN).all(1)])
    X = V[:NSKIN]
    c = X.mean(0)
    r = np.linalg.norm(X - c, axis=1).max() * 1.02
    out = np.zeros((NSKIN, n), np.float32)
    for j, w in enumerate(D):
        u = np.cross([0, 1, 0] if abs(w[1]) < .9 else [1, 0, 0], w)
        u /= np.linalg.norm(u)
        p = np.stack([(V - c) @ u, (V - c) @ np.cross(w, u), 50 - (V - c) @ w], 1)
        p[:, :2] = (p[:, :2] / r * .5 + .5) * px
        z = raster(p, F, px, px)[2]
        q = p[:NSKIN].astype(np.float32)
        zs = cv2.remap(z, q[None, :, 0] - .5, q[None, :, 1] - .5, cv2.INTER_NEAREST, borderValue=1e6)[0]
        cs = np.clip(N @ w, 0, 1)
        out[:, j] = cs * (q[:, 2] < zs + .12 + .15 * (1 - cs))
    return D, out


def light_basis(V, F, skin=(.45, .28, .20), n=48):
    """light on every skin vertex from n wide soft lamps all round, own shadow and one bounce from skin nearby: (NSKIN, n, 3), openness
    0-1"""
    D, T = openness(V, F)
    C = sphere(n)
    L = np.exp(9 * (D @ C.T - 1))
    B = T @ (L / L.sum(0)).astype(np.float32)
    ao = np.clip(T.sum(1) / len(D) * 4, 0, 1)
    d, i = cKDTree(V[:NSKIN]).query(V[:NSKIN], k=300, workers=4)
    g = np.exp(-(d / 2.) ** 2)
    near = np.einsum('ij,ijk->ik', (g / g.sum(1, keepdims=True)).astype(np.float32), B[i])
    return (B[..., None] + ((1 - ao)[:, None] * near)[..., None] * np.float32(skin)).astype(np.float32), ao, C


def sh9(n):
    """nine smooth functions of a direction: 1, y, z, x, xy, yz, 3z2-1, xz, x2-y2. Light = sum of look.sh[i] times these"""
    x, y, z = n[..., 0], n[..., 1], n[..., 2]
    return np.stack([np.ones_like(x), y, z, x, x * y, y * z, 3 * z * z - 1, x * z, x * x - y * y], -1)


# ---------- filling and grain

def laplacian(V, F):
    """mesh operator that pulls each vertex to its neighbours, short edges stronger; crosses the seam between the tiles"""
    F = F[(F < NSKIN).all(1)]
    E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
    w = 1 / np.maximum(np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1), .03)
    A = sp.coo_matrix((np.r_[w, w], (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(NSKIN,) * 2).tocsr()
    return sp.diags(np.asarray(A.sum(1)).ravel() + 1e-9) - A


def spread(L, value, weight, stiff):
    """smooth field over the head that keeps the measured vertices (weight) and flows into the holes"""
    return splu((sp.diags(weight) + stiff * L).tocsc()).solve(weight[:, None] * value)


def seam_cut(e):
    """cheapest path from top to bottom through a picture of differences: 0 left of it, 1 right of it"""
    c = e.copy()
    h, w = c.shape
    for i in range(1, h):
        q = np.pad(c[i - 1], 1, constant_values=1e9)
        c[i] += np.minimum(np.minimum(q[:-2], q[1:-1]), q[2:])
    j = int(c[-1].argmin())
    m = np.zeros((h, w), np.float32)
    for i in range(h - 1, -1, -1):
        m[i, j + 1:] = 1
        m[i, j] = .5
        if i:
            lo = max(j - 1, 0)
            j = lo + int(c[i - 1][lo:j + 2].argmin())
    return m


def quilt(D, good, n=1008, b=72, o=24, tries=120, seed=4):
    """endless patch of real skin, sewn from pieces of the person's own detail map D (h,w,c) where good; None if there is too little"""
    rng = np.random.default_rng(seed)
    I = cv2.integral(good.astype(np.uint8))
    ys, xs = [a.ravel()[::7] for a in np.mgrid[0:len(D) - b:3, 0:len(D) - b:3]]
    k = (I[ys + b, xs + b] - I[ys, xs + b] - I[ys + b, xs] + I[ys, xs]) == b * b
    ys, xs = ys[k], xs[k]
    if len(ys) < 60:
        return None
    sd = cv2.boxFilter(D[..., 0] ** 2, -1, (b, b))[ys + b // 2, xs + b // 2] ** .5
    top = cv2.dilate(abs(cv2.GaussianBlur(D[..., 0], (0, 0), 2.)), np.ones((b, b), np.uint8))[ys + b // 2, xs + b // 2]
    k = (sd > np.percentile(sd, 35)) & (sd < np.percentile(sd, 85)) & (top < np.percentile(top, 60))     # even grain, no spot, no hair
    ys, xs = ys[k], xs[k]
    st = b - o
    m = n // st
    Z = np.zeros((m * st + o, m * st + o, D.shape[2]), np.float32)
    for i in range(m):
        for j in range(m):
            y, x, low, right = i * st, j * st, i == m - 1, j == m - 1
            if low:
                Z[y + st:y + b, x:x + b] = Z[:o, x:x + b]
            if right:
                Z[y:y + b, x + st:x + b] = Z[y:y + b, :o]
            now, best = Z[y:y + b, x:x + b].copy(), None
            for q in rng.integers(0, len(ys), tries):
                a = D[ys[q]:ys[q] + b, xs[q]:xs[q] + b]
                d = ((a - now) ** 2).sum(2)
                c = d[:o].sum() * (i > 0) + d[:, :o].sum() * (j > 0) + d[-o:].sum() * low + d[:, -o:].sum() * right
                if best is None or c < best[0]:
                    best = c, a, d
            _, a, d = best
            w = np.ones((b, b), np.float32)
            if j:
                w[:, :o] = np.minimum(w[:, :o], seam_cut(d[:, :o]))
            if i:
                w[:o] = np.minimum(w[:o], seam_cut(d[:o].T).T)
            if right:
                w[:, -o:] = np.minimum(w[:, -o:], 1 - seam_cut(d[:, -o:]))
            if low:
                w[-o:] = np.minimum(w[-o:], 1 - seam_cut(d[-o:].T).T)
            w = cv2.GaussianBlur(w, (0, 0), 1.2)[..., None]
            Z[y:y + b, x:x + b] = now * (1 - w) + a * w
            if low:
                Z[:o, x:x + b] = Z[y + st:y + b, x:x + b]
            if right:
                Z[y:y + b, :o] = Z[y:y + b, x + st:x + b]
    return Z[:m * st, :m * st]


def tile_random(src, n, seed=0):
    """fills n x n from an endless patch without a visible repeat: three randomly shifted copies per place, contrast kept"""
    s, cell, r3 = len(src), len(src) * .30, 3 ** .5
    tab = np.random.default_rng(seed).integers(0, s, (4096, 2))
    out = np.zeros((n, n, src.shape[2]), np.float32)
    for y in range(0, n, 512):
        yy, xx = np.mgrid[y:min(y + 512, n), 0:n]
        a, b = (xx - yy / r3) / cell, 2 * yy / r3 / cell
        ia, ib = np.floor(a).astype(np.int64), np.floor(b).astype(np.int64)
        fa, fb = a - ia, b - ib
        low = (fa + fb) < 1
        W = np.where(low, 1 - fa - fb, fa + fb - 1), np.where(low, fa, 1 - fb), np.where(low, fb, 1 - fa)
        C = (ia + ~low, ib + ~low), (ia + 1, ib), (ia, ib + 1)
        acc, w2 = 0, 0
        for w, (p, q) in zip(W, C):
            h = tab[((p * 73856093) ^ (q * 19349663)) & 4095]
            w = (np.maximum(w, 0) ** 4).astype(np.float32)               # high power: mostly one copy, narrow changes
            acc = acc + w[..., None] * src[(yy + h[..., 1]) % s, (xx + h[..., 0]) % s]
            w2 = w2 + w * w
        out[y:y + 512] = acc / np.sqrt(np.maximum(w2, 1e-9))[..., None]
    return out


# ---------- software picture, no browser

def soft_render(V, F, uv, tex, cam, scale=.25, shade=None, colour=None, ids=False):
    """draws the head with its map. uv (m,3,2) per corner with tile number in u, or (n,2) per vertex; tex one BGR picture or {tile:
    picture}.
    shade (n,3) = light per vertex, linear RGB; colour (n,3) = linear colour for tiles without a picture; ids = also return the triangle
    numbers"""
    w, h = round(cam['w'] * scale), round(cam['h'] * scale)
    p = project(V, cam, scale)
    i, b, _ = raster(p, F, w, h)
    m = i >= 0
    t, b3 = i[m], np.concatenate([1 - b[m].sum(1, keepdims=True), b[m]], 1)
    c = uv[t] if uv.ndim == 3 else uv[F[t]]
    q = (c * b3[..., None]).sum(1)
    tile = np.floor(c.mean(1)[:, 0]).astype(int)
    out = np.full((len(t), 3), .3, np.float32) if colour is None else (colour[F[t]] * b3[..., None]).sum(1).astype(np.float32)
    for k, im in (tex if isinstance(tex, dict) else {0: tex}).items():
        s = np.flatnonzero(tile == k)
        if len(s) and im is not None:
            r = im.shape[0]
            x, y = ((q[s, 0] - k) * r - .5).astype(np.float32), ((1 - q[s, 1]) * r - .5).astype(np.float32)
            n = -(-len(s) // 16384)
            x, y = np.pad(x, (0, n * 16384 - len(s))).reshape(n, -1), np.pad(y, (0, n * 16384 - len(s))).reshape(n, -1)
            a = cv2.remap(im, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).reshape(-1, 3)[:len(s)]
            out[s] = unsrgb(a[:, ::-1] / 255.)
    if shade is not None:
        out = out * (shade[F[t]] * b3[..., None]).sum(1)
    o = np.zeros((h, w, 3), np.float32)
    o[m] = out
    pic = (srgb(shoulder(o))[..., ::-1] * 255 + .5).astype(np.uint8)
    return (pic, i) if ids else pic
