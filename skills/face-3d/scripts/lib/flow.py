"""Draws the head like a photo and compares it with a photo: textured render, optical flow in both directions, camera of a new frame."""
import os
from types import SimpleNamespace
import cv2
import numpy as np
from anatomy import BROW, FOREHEAD, LIDS, LIPS, OVAL, Anatomy, fade
from core import normals, project, raster
from project import NS, NSKIN, yaw_pitch

KEEP = ('R', 't', 'f', 'k1', 'cx', 'cy', 'w', 'h')
_anat = {}


def anatomy(P):
    """index lists of the ICT mesh, computed once per process"""
    if 'A' not in _anat:
        _anat['A'] = Anatomy(P.ict())
    return _anat['A']


# ---------- drawing ----------
def view(yaw=0., pitch=0., dist=60., centre=(0, 0, 2), size=(900, 1000), cm=26.):
    """an invented camera: yaw + = from the person's left, pitch + = from above; cm = height of the picture at the centre"""
    y, p = np.radians([yaw, pitch])
    z = np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])
    x = np.cross([0, 1, 0], z)
    x /= np.linalg.norm(x)
    R = np.stack([x, np.cross(z, x), z])
    w, h = size
    return dict(R=R, t=-R @ (np.array(centre, float) + dist * z), f=h * dist / cm, k1=0., cx=w / 2, cy=h / 2, w=w, h=h)


def hits(V, F, c, scale=1., box=None):
    """which triangle every pixel sees: SimpleNamespace(m mask, tri, w weights of the corners, z depth picture)"""
    p = project(V, c, scale)
    x, y, w, h = box or (0, 0, int(c['w'] * scale), int(c['h'] * scale))
    i, b, z = raster(p - [x, y, 0], F, w, h)
    m = i >= 0
    return SimpleNamespace(m=m, tri=F[i[m]], w=np.concatenate([1 - b[m].sum(1, keepdims=True), b[m]], 1), z=z, id=i)


def box_of(V, c, scale=1., pad=.12):
    """rectangle of the picture around the points V, with a margin"""
    p = project(V, c, scale)[:, :2]
    a, b = p.min(0), p.max(0)
    m = pad * (b - a).max()
    x0, y0 = np.maximum(np.floor(a - m), 0).astype(int)
    x1, y1 = np.minimum(np.ceil(b + m), [c['w'] * scale, c['h'] * scale]).astype(int)
    return int(x0), int(y0), max(int(x1 - x0), 8), max(int(y1 - y0), 8)


def clay(A, V, c, scale=1., box=None, back=None, F=None):
    """the bare shape under a soft lamp: the only honest view of a mesh"""
    h = hits(V, A.vis if F is None else F, c, scale, box)
    n = (normals(V, A.vis if F is None else F)[h.tri] * h.w[..., None]).sum(1) @ c['R'].T
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    o = np.full(h.m.shape + (3,), 38.) if back is None else back.astype(float).copy()
    light = .22 + .62 * np.clip(n @ np.array([-.42, .5, .76]), 0, 1) + .16 * np.clip(n @ np.array([.75, .1, .65]), 0, 1)
    part = h.tri[:, 0]
    tone = np.where(part[:, None] < 14062, [205, 210, 218], np.where(part[:, None] < 17039, [120, 125, 190], [232, 238, 242]))
    o[h.m] = tone * light[:, None]
    return o.clip(0, 255).astype(np.uint8)


def sample(im, xy):
    """picture values at positions counted from the left edge (pixel middle = .5)"""
    n = len(xy)
    k = -(-n // 4096) * 4096
    q = np.zeros((k, 2), np.float32)
    q[:n] = xy - .5
    o = cv2.remap(im, q[:, 0].reshape(-1, 4096), q[:, 1].reshape(-1, 4096), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return o.reshape((k,) + im.shape[2:])[:n]


class Texture:
    """photos unwrapped onto the head: one picture, face tile on the left, back head on the right"""

    def __init__(s, A, size=2048):
        """an empty picture for this mesh"""
        s.A, s.size = A, size
        k = A.vis_mat <= 1
        s.F, uv = A.vis[k], A.vis_uv[k]
        s.xy = np.stack([A.ict['vt'][:, 0] * size, (1 - A.ict['vt'][:, 1]) * size], 1).astype(float)
        s.uv = uv
        i, b, _ = raster(np.c_[s.xy, np.ones(len(s.xy))], uv, 2 * size, size)
        s.m = i >= 0
        s.tri, s.w = s.F[i[s.m]], np.concatenate([1 - b[s.m].sum(1, keepdims=True), b[s.m]], 1)
        s.im, s.sum = np.zeros((size, 2 * size, 3), np.float32), np.zeros((size, 2 * size), np.float32)

    def add(s, photo, V, c, sharp=4., occ=None):
        """blend one photo in; the view that sees a place best counts most"""
        q = lambda a: (a[s.tri] * s.w[..., None]).sum(1)
        X, N = q(V), q(normals(V, s.F))
        N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
        z = hits(V, s.A.vis if occ is None else occ, c, .25).z
        p = project(X, c)
        inside = (p[:, :2] > 8).all(1) & (p[:, 0] < c['w'] - 8) & (p[:, 1] < c['h'] - 8)
        u = np.clip((p[:, :2] * .25).astype(int), 0, [z.shape[1] - 1, z.shape[0] - 1])
        ray = c['R'].T @ -c['t'] - X
        cos = (N * ray).sum(1) / np.linalg.norm(ray, axis=1)
        w = np.where(inside & (p[:, 2] < z[u[:, 1], u[:, 0]] + .2), np.clip((cos - .15) / .6, 0, 1), 0) * (c['f'] / p[:, 2] / 60)
        w = np.maximum(w, 0) ** sharp
        full, W = np.zeros_like(s.im), np.zeros_like(s.sum)
        full[s.m], W[s.m] = sample(photo.astype(np.float32), p[:, :2]), w
        s.im += full * W[..., None]
        s.sum += W
        return s

    def done(s):
        """blended colours; places that no photo saw stay empty"""
        s.ok = s.sum > 1e-6
        s.im = s.im / np.maximum(s.sum, 1e-6)[..., None]
        return s

    def draw(s, V, c, scale=.5, box=None, back=None):
        """picture of the textured head (float BGR), and where the texture is known"""
        h = hits(V, s.A.vis, c, scale, box)
        o = np.full(h.m.shape + (3,), 90, np.float32) if back is None else back.astype(np.float32).copy()
        skin = s.A.vis_mat[h.id[h.m]] <= 1
        xy = (s.xy[s.A.vis_uv[h.id[h.m]]] * h.w[..., None]).sum(1)
        known = np.zeros(len(skin), bool)
        known[skin] = sample(s.ok.astype(np.float32), xy[skin]) > .99
        col = o[h.m]
        col[known] = sample(s.im, xy[known])
        o[h.m] = col
        k = np.zeros(h.m.shape, bool)
        k[h.m] = known
        return o, k, h


CALM = ('browInnerUp', 'browOuterUp', 'browDown', 'eyeWide', 'eyeBlink', 'eyeLookUp', 'eyeLookDown', 'jawOpen', 'mouthSmile', 'mouthPucker')


def unrest(P, frames):
    """how far the face of each frame is from the usual face of its clip (0 = calm), from the detector's scores"""
    out = np.zeros(len(frames))
    for clip in {f['clip'] for f in frames}:
        T = P.track(clip) if os.path.exists(P.p('work', 'trk', clip + '.npz')) else None
        if T is None or not len(T['i']):
            continue
        b = T['b'][:, [k for k, n in enumerate(T['n']) if str(n).split('_')[0] in CALM]]
        far = abs(b - np.median(b, 0)).max(1)
        at = {int(i): k for k, i in enumerate(T['i'])}
        for j, f in enumerate(frames):
            if f['clip'] == clip and f['idx'] in at:
                out[j] = far[at[f['idx']]]
    return out


def views(P, A, V, cams, n=10, clip=None):
    """the n sharpest calm frames spread over the angles, for a texture"""
    use = [f for f in P.index()['frames'] if not f['hold'] and f['mood'] is None and ('skin' in f['use'] or 'shape' in f['use'])]
    use = [f for f in use if cams.get(f['clip'], f['idx']) is not None and (clip is None or f['clip'] == clip)]
    if not use:
        return []
    y = np.array([yaw_pitch(cams.get(f['clip'], f['idx'])) for f in use])
    sharp = np.array([f['sharp'] * min(f['px_cm'], 90) for f in use])
    moved = 60 * np.maximum(unrest(P, use) - .1, 0)
    out = []
    for a in np.linspace(max(y[:, 0].min(), -85), min(y[:, 0].max(), 85), n):
        cost = abs(y[:, 0] - a) + .7 * abs(y[:, 1]) - 25 * sharp / sharp.max() + moved
        k = int(np.argmin(cost))
        if use[k] not in out:
            out.append(use[k])
    return out


def texture(P, A, V, cams, frames, size=2048):
    """texture from chosen frames"""
    T = Texture(A, size)
    for f in frames:
        T.add(P.frame(f['clip'], f['idx']), V, cams.get(f['clip'], f['idx']))
    return T.done()


# ---------- optical flow ----------
def flat(im, fine, coarse):
    """only the structure of the skin: log brightness without slow light, equal contrast everywhere"""
    g = np.log(cv2.cvtColor(im.clip(0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32) + 12)
    a = cv2.GaussianBlur(g, (0, 0), fine) - cv2.GaussianBlur(g, (0, 0), coarse)
    s = np.sqrt(cv2.GaussianBlur(a * a, (0, 0), 1.5 * coarse) + .02 ** 2)
    return (a / s * 42 + 128).clip(0, 255).astype(np.uint8)


def flow(render, photo, scale=.5):
    """movement from the render to the photo per pixel, and how far to believe it (0-1): both ways the same, and alike after the move"""
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    dis.setFinestScale(1)
    dis.setPatchSize(12)
    dis.setPatchStride(4)
    dis.setVariationalRefinementIterations(8)
    dis.setVariationalRefinementAlpha(30.)
    A, B = (flat(q, 1. if scale > .3 else .7, max(48 * scale, 6)) for q in (render, photo))
    f, g = dis.calc(A, B, None), dis.calc(B, A, None)
    h, w = A.shape
    y, x = np.mgrid[:h, :w].astype(np.float32)
    at = lambda im: cv2.remap(im, x + f[..., 0], y + f[..., 1], cv2.INTER_LINEAR)
    err = np.linalg.norm(f + at(g), axis=2)
    a, b = A.astype(np.float32), at(B).astype(np.float32)
    m = lambda q: cv2.GaussianBlur(q, (0, 0), 7)
    ncc = (m(a * b) - m(a) * m(b)) / np.sqrt((m(a * a) - m(a) ** 2 + 4) * (m(b * b) - m(b) ** 2 + 4))
    return f, np.clip((ncc - .15) / .5, 0, 1) / (1 + (err / 1.5) ** 2)


def flow_pairs(photo, render, scale=.5, step=4, least=.2):
    """places of a render found again in the photo (both full size, same frame) -> (xy_render, xy_photo, conf)"""
    a, b = (cv2.resize(q.astype(np.uint8), None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) for q in (render, photo))
    f, c = flow(a, b, scale)
    y, x = np.mgrid[step:a.shape[0] - step:step, step:a.shape[1] - step:step].reshape(2, -1)
    k = c[y, x] > least
    p = np.stack([x[k], y[k]], 1) + .5
    return p / scale, (p + f[y[k], x[k]]) / scale, c[y[k], x[k]]


def dense(T, V, c, photo, scale=.5, skip=None, mincos=.25, box=None):
    """where the skin points of the head lie in the photo -> ids, target pixels (full size), confidence"""
    A = T.A
    ids = np.arange(NSKIN)
    box = box or box_of(V[:6706], c, scale)
    x, y, w, h = box
    im = cv2.resize(photo, (int(c['w'] * scale), int(c['h'] * scale)), interpolation=cv2.INTER_AREA)[y:y + h, x:x + w]
    o, known, hit = T.draw(V, c, scale, box, im)
    f, conf = flow(o, im, scale)
    p = project(V[ids], c, scale)
    q = p[:, :2] - [x, y]
    u = np.floor(q).astype(int)
    ray = c['R'].T @ -c['t'] - V[ids]
    cos = (normals(V[:NS], A.skin)[ids] * ray).sum(1) / np.linalg.norm(ray, axis=1)
    k = (u > 3).all(1) & (u[:, 0] < w - 4) & (u[:, 1] < h - 4) & (cos > mincos)
    if skip is not None:
        k &= ~skip[ids]
    sure = cv2.erode(known.astype(np.uint8), np.ones((5, 5), np.uint8))
    k[k] = (p[k, 2] < hit.z[u[k, 1], u[k, 0]] + .12) & (sure[u[k, 1], u[k, 0]] > 0)
    ids, q = ids[k], q[k]
    c_ = sample(conf.astype(np.float32), q) * np.clip((cos[ids] - mincos) / .3, .05, 1)
    return ids, (q + [x, y] + sample(f, q)) / scale, c_


# ---------- camera of one frame ----------
def rot(w):
    """turn vector -> matrix"""
    return cv2.Rodrigues(np.asarray(w, float))[0]


def jac(X, c):
    """picture place of X and its change with the point in camera axes: p (n,2), J (n,2,3), Y"""
    Y = X @ c['R'].T + c['t']
    z = -Y[:, 2]
    a, b, o = Y[:, 0] / z, Y[:, 1] / z, np.zeros(len(Y))
    D = 1 + c['k1'] * (a * a + b * b)
    J = np.stack([np.stack([1 / z, o, a / z], 1), -np.stack([o, 1 / z, b / z], 1)], 1) * (c['f'] * D)[:, None, None]
    return np.stack([c['cx'] + c['f'] * D * a, c['cy'] - c['f'] * D * b], 1), J, Y


def pose(X, x, w, c, sigma=4., rounds=12):
    """camera pose from points and pixels, far ones count little -> camera, distance in pixels per point"""
    c = dict(c)
    e = None
    for k in range(rounds):
        p, J, Y = jac(X, c)
        r = x - p
        e = np.linalg.norm(r, axis=1)
        s = max(sigma, 1.5 * np.median(e[w > 0])) if k < rounds // 2 else sigma
        q = w / (1 + (e / s) ** 2)
        Xr = Y - c['t']
        Jr = np.stack([np.cross(np.eye(3)[a], Xr) for a in range(3)], 2)
        G = np.concatenate([np.einsum('nij,njk->nik', J, Jr), J], 2)
        H = np.einsum('n,nij,nik->jk', q, G, G)
        d = np.linalg.solve(H + 1e-9 * np.trace(H) * np.eye(6), np.einsum('n,nij,ni->j', q, G, r))
        c['R'], c['t'] = rot(d[:3]) @ c['R'], c['t'] + d[3:]
    return c, e


def start(X, x, lens, u=1.):
    """first pose from landmarks alone, wrong ones thrown out by RANSAC"""
    K = np.array([[lens['f'], 0, lens['cx']], [0, lens['f'], lens['cy']], [0, 0, 1.]])
    ok, r, t, _ = cv2.solvePnPRansac(X, x.astype(float), K, np.array([lens['k1'], 0, 0, 0.]), reprojectionError=22 * u,
                                     iterationsCount=500, flags=cv2.SOLVEPNP_SQPNP)
    if not ok:
        return None
    turn = np.diag([1., -1, -1])
    return dict(lens, R=turn @ rot(r[:, 0]), t=turn @ t[:, 0])


BONE = np.setdiff1d(np.arange(468), np.r_[LIDS, LIPS, OVAL, BROW, FOREHEAD])     # points that expressions move least


def landmarks(P, clip, i):
    """478 detector points of one frame in pixels, or None"""
    T = P.track(clip)
    k = np.where(T['i'] == i)[0]
    j = P.j['clips'][clip]
    return T['p'][k[0]][:, :2] * [j['w'], j['h']] if len(k) else None


def bone_region(A):
    """weight per point for a camera: forehead, nose, eye corners and ears count, everything that moves with a mood hardly"""
    g = A.gen[:NSKIN]
    w = fade(g[:, 1], 5.2, 7.5) * .5 + (A.d_nose[:NSKIN] < 2.2) * fade(g[:, 1], -1.9, -.9)
    w = w + fade(abs(g[:, 0]), 2., 1.2) * fade(g[:, 1], -1.2, 0)
    w = np.maximum(w, A.ear[:NSKIN] * .8)
    w = np.maximum(w, fade(abs(g[:, 0]), 5.2, 6.2) * fade(g[:, 1], -.8, .6) * fade(g[:, 2], -2, 1) * .5)        # temple and cheekbone side
    w *= fade(A.d_eye[:NSKIN], .4, .9) * fade(A.d_brow[:NSKIN], .3, .9)
    return np.clip(w, 0, 1)


def register(P, V, tex, clip, idx, start, region=None, rounds=4, points=None, share=.6):
    """camera of any frame: draw the textured head, find it in the photo, solve the pose again. tex: Texture. -> camera, error px, points.
    points (X, x) = places of the detector on the bone, with `share` of the weight of the drawn ones: in a smile the cheeks pull the head
    round"""
    A = tex.A
    region = bone_region(A) if region is None else region
    photo = P.frame(clip, idx)
    u = max(photo.shape[:2]) / 3840
    c, err, n = {k: start[k] for k in KEEP}, 9e9, 0
    for k in range(rounds):
        scale = min(1., (.25 if k == 0 else .5) / u)
        ids, x, conf = dense(tex, V, c, photo, scale)
        w = conf * region[ids]
        good = w > .05
        n = int(good.sum())
        if n < 80:
            return c, 9e9, n
        A3, a2, wide = V[ids[good]], x[good], w[good]
        if points is not None:
            A3, a2 = np.concatenate([A3, points[0]]), np.concatenate([a2, points[1]])
            wide = np.r_[wide, np.full(len(points[0]), share * w[good].sum() / len(points[0]))]
        c, e = pose(A3, a2, wide, c, sigma=(8 if k < 2 else 3) * u)
        e = e[:n]
        o = np.argsort(e)
        err = float(e[o][np.searchsorted(np.cumsum(w[good][o]), w[good].sum() / 2)])         # middle error, sure points count more
    return dict(c, clip=clip, idx=int(idx)), err, n
