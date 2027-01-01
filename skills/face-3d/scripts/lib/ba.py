"""Where the camera stood: first from face landmarks, then from thousands of skin features (SIFT) in a robust bundle adjustment.
Cameras are dicts as in core.py; the head stands still at the origin of the ICT frame and the phone moves around it."""
import os
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import scipy.sparse as sp
from scipy.linalg import cho_factor, cho_solve
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from core import Bend, normals, project, raster, rays

FLIP = np.diag([1., -1, -1])                                  # OpenCV looks along +z with y down, we look along -z with y up
F_VIDEO = .79                                                 # usual focal length of a phone video, share of the long side
THREADS = max(1, min(4, (os.cpu_count() or 2) - 2))
WORK = 1920                                                   # long side of the pictures in which features are searched


# ---------- one camera ----------
def turn(w):
    """rotation vectors (n,3) -> matrices (n,3,3)"""
    a = np.linalg.norm(w, axis=1)[:, None, None] + 1e-12
    K = cross(w) / a
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def cross(v):
    """matrices (n,3,3) with cross(v) @ x = v x x"""
    z = np.zeros(len(v))
    x, y, w = v.T
    return np.stack([np.stack([z, -w, y], 1), np.stack([w, z, -x], 1), np.stack([-y, x, z], 1)], 1)


def derivatives(RX, t, lens):
    """RX (n,3) turned points, t (n,3), lens (n,4) = f, k1, cx, cy
    -> pixels (n,2), change of the pixel with the point in the camera (n,2,3) and with the lens (n,2,4)"""
    C = RX + t
    d = -C[:, 2]
    x, y = C[:, 0] / d, -C[:, 1] / d                          # y down, as in the picture
    f, k1 = lens[:, 0], lens[:, 1]
    r2 = x * x + y * y
    D = 1 + k1 * r2
    z = np.zeros_like(x)
    dx = np.stack([1 / d, z, x / d], 1)
    dy = np.stack([z, -1 / d, y / d], 1)
    a, b, c = f * (D + 2 * k1 * x * x), f * 2 * k1 * x * y, f * (D + 2 * k1 * y * y)
    J = np.stack([a[:, None] * dx + b[:, None] * dy, b[:, None] * dx + c[:, None] * dy], 1)
    G = np.stack([np.stack([D * x, f * r2 * x, z + 1, z], 1), np.stack([D * y, f * r2 * y, z, z + 1], 1)], 1)
    return np.stack([lens[:, 2] + f * D * x, lens[:, 3] + f * D * y], 1), J, G


def refine_pose(X, xy, cam, sigma, rounds=5, w=None):
    """Gauss-Newton on the six numbers of one camera; far outliers count little. -> camera, error per point"""
    c = dict(cam)
    w = np.ones(len(X)) if w is None else w
    lens = np.tile([c['f'], c['k1'], c['cx'], c['cy']], (len(X), 1))
    for _ in range(rounds):
        RX = X @ c['R'].T
        p, J, _ = derivatives(RX, np.tile(c['t'], (len(X), 1)), lens)
        r = p - xy
        q = np.sqrt(w / (1 + (r ** 2).sum(1) / sigma ** 2))
        A = (np.concatenate([-J @ cross(RX), J], 2) * q[:, None, None]).reshape(-1, 6)
        step = np.linalg.lstsq(A.T @ A + 1e-9 * np.eye(6) * np.trace(A.T @ A), -A.T @ (r * q[:, None]).ravel(), rcond=None)[0]
        c['R'] = turn(step[None, :3])[0] @ c['R']
        c['t'] = c['t'] + step[3:]
    return c, np.linalg.norm(project(X, c)[:, :2] - xy, axis=1)


def first_pose(X, xy, cam, sigma, ransac=None):
    """pose from scratch (SQPNP), for the lens given in cam; ransac = allowed error in pixels when many points may be wrong"""
    K = np.array([[cam['f'], 0, cam['cx']], [0, cam['f'], cam['cy']], [0, 0, 1.]])
    dist = np.array([cam['k1'], 0, 0, 0.])
    A, B = X.astype(np.float64), xy.astype(np.float64)
    keep = np.arange(len(X))
    try:
        if ransac:
            ok, rv, tv, inside = cv2.solvePnPRansac(A, B, K, dist, iterationsCount=800, reprojectionError=ransac, flags=cv2.SOLVEPNP_EPNP)
            if not ok or inside is None or len(inside) < 12:
                return None, None
            keep = inside[:, 0]
        ok, rv, tv = cv2.solvePnP(A[keep], B[keep], K, dist, flags=cv2.SOLVEPNP_SQPNP)
    except cv2.error:                                         # all points on one spot or one line
        return None, None
    if not ok:
        return None, None
    c = dict(cam, R=FLIP @ cv2.Rodrigues(rv)[0], t=(FLIP @ tv)[:, 0])
    c, e = refine_pose(X[keep], xy[keep], c, sigma)
    if (-(X @ c['R'].T + c['t'])[:, 2]).min() <= 0:
        return None, None                                     # behind the camera
    return c, np.linalg.norm(project(X, c)[:, :2] - xy, axis=1)


def centre(c):
    """place of the camera in the head frame"""
    return -c['R'].T @ c['t']


def turned(a, b):
    """angle between two cameras, degrees"""
    return np.degrees(np.arccos(np.clip((np.trace(a['R'] @ b['R'].T) - 1) / 2, -1, 1)))


# ---------- landmarks ----------
def landmark_bundle(obs, ict, tri, bary, skip, oval, rounds=6, ridge=100., log=print):
    """obs = list of dicts(cam = lens without pose, xy (468,2) pixels). All frames share one identity of the ICT head.
    -> poses for every observation (None where it failed), identity (100), median error in pixels. Good for a start, useless for the lens.
    ridge: with less than 100 the points in the face pull ears and skull centimetres away"""
    V, I = ict['v'].astype(float), ict['I'].astype(float)
    base = (V[tri] * bary[..., None]).sum(1)
    shape = np.einsum('knij,ni->knj', I[:, tri], bary)
    use = np.ones(468, bool)
    use[skip] = False
    a = np.zeros(100)
    cams = [None] * len(obs)
    for it in range(rounds):
        X = base + np.einsum('k,knj->nj', a, shape)
        N = np.linalg.norm(X, axis=1)
        H, g = np.eye(100) * ridge, -ridge * a
        errors = []
        for k, o in enumerate(obs):
            U = max(o['cam']['w'], o['cam']['h']) / 3840
            w = use.astype(float)
            if cams[k] is None:
                w[oval] = 0
                c, _ = first_pose(X[w > 0], o['xy'][w > 0], o['cam'], 8 * U)
            else:
                c = cams[k]
            if c is None:
                continue
            C = centre(c)
            w[oval] *= .15 if abs(np.degrees(np.arctan2(C[0], C[2]))) < 15 else 0
            view = C - X
            facing = (view * X).sum(1) / np.linalg.norm(view, axis=1) / N               # rough: the head is a ball
            w *= np.clip((facing + .1) / .4, 0, 1)
            c, e = refine_pose(X, o['xy'], c, 8 * U, w=w)
            bad = np.median(e[w > .3]) > 90 * U if (w > .3).any() else True
            cams[k] = None if bad else c
            if bad:
                continue
            errors.append(np.median(e[w > .3]))
            lens = np.tile([c['f'], c['k1'], c['cx'], c['cy']], (468, 1))
            p, J, _ = derivatives(X @ c['R'].T, np.tile(c['t'], (468, 1)), lens)
            r = p - o['xy']
            q = np.sqrt(w / (1 + (r ** 2).sum(1) / (8 * U) ** 2)) / (8 * U)
            B = np.einsum('nij,jl,knl->kni', J, c['R'], shape) * q[None, :, None]
            B = B.reshape(100, -1)
            H += B @ B.T
            g -= B @ (r * q[:, None]).ravel()
        if it < rounds - 1:
            a = a + np.linalg.solve(H, g)
    err = float(np.median(errors)) if errors else np.inf
    solved = sum(c is not None for c in cams)
    log(f'landmarks: {solved} of {len(obs)} frames, median error {err:.1f} px, largest shape number {abs(a).max():.1f}')
    return cams, a, err


def jaw_line(ict):
    """height (y) of a line along the lower edge of the jaw, from under the chin to under the ear lobes, as a function of the depth z.
    What lies below it belongs to the neck and does not turn with the head"""
    lm = ict['v'].astype(float)[ict['lm']]
    chin = lm[8]
    lobe = lm[[1, 15]].mean(0) + [0, -3.4, -2.4]              # these two landmarks sit on the cheek at the height of the ear canal

    def height(z):
        """height of the line at depth z"""
        return chin[1] + (lobe[1] - chin[1]) * np.clip((chin[2] - z) / (chin[2] - lobe[2]), 0, 1) - 1

    return height


# ---------- features ----------
def features(gray, mask, count=9000):
    """SIFT with local contrast, as unit vectors (RootSIFT). gray and mask at WORK size
    -> positions (n,2) in pixels of that size, descriptors"""
    im = cv2.createCLAHE(4, (24, 24)).apply(gray)
    sift = cv2.SIFT_create(count, contrastThreshold=.012, edgeThreshold=14, sigma=1.4)
    kp, de = sift.detectAndCompute(im, mask)
    if de is None or len(kp) < 8:
        return None
    de = de / np.maximum(np.abs(de).sum(1, keepdims=True), 1e-6)
    return np.array([k.pt for k in kp], np.float32) + .5, np.sqrt(np.maximum(de, 0)).astype(np.float32)


def lift(xy, V, F, c, scale, allowed):
    """where the rays of the pixels (at picture size x scale) hit the head: points (n,3), nan beside it and where a vertex is not allowed"""
    w, h = round(c['w'] * scale), round(c['h'] * scale)
    ids, bary, _ = raster(project(V, c, scale), F, w, h)
    u = np.clip(xy.astype(int), 0, [w - 1, h - 1])
    t = ids[u[:, 1], u[:, 0]]
    b = bary[u[:, 1], u[:, 0]]
    corner = V[F[t]]
    outside = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
    front = ((centre(c) - corner[:, 0]) * outside).sum(1) > 0  # not the inside of the head through an eye hole
    ok = (t >= 0) & allowed[F[t]].all(1) & front
    Y = np.full((len(xy), 3), np.nan, np.float32)
    q = V[F[t[ok]]]
    Y[ok] = q[:, 0] * (1 - b[ok].sum(1))[:, None] + q[:, 1] * b[ok][:, :1] + q[:, 2] * b[ok][:, 1:]
    return Y


def match(da, db, ratio=.84, near=None, part=1500):
    """pairs of features that are each other's best partner and clearly better than the second best; near = table of the pairs that are
    possible at all. Works in parts of so many rows: the whole table of two frames takes 300 MB and more"""
    n, rows = len(da), np.arange(part)
    first, v = np.zeros(n, int), np.zeros((n, 2), np.float32)
    back, top = np.zeros(len(db), int), np.full(len(db), -np.inf, np.float32)
    for a in range(0, n, part):
        S = da[a:a + part] @ db.T
        if near is not None:
            S[~near[a:a + part]] = 0
        k = rows[:len(S)]
        column = S.argmax(0)
        value = S[column, np.arange(len(db))]
        better = value > top
        back[better], top[better] = column[better] + a, value[better]
        first[a:a + part] = S.argmax(1)
        v[a:a + part, 0] = S[k, first[a:a + part]]
        S[k, first[a:a + part]] = -np.inf
        v[a:a + part, 1] = S.max(1)
    dist = np.sqrt(np.maximum(2 - 2 * v, 0))
    good = (dist[:, 0] < ratio * dist[:, 1]) & (back[first] == np.arange(n))
    i = np.where(good)[0]
    return i, first[i]


def choose_pairs(cams, limit=38):
    """about 17 partners per frame: the nearest views, some at 8 and some at 17 degrees"""
    C = np.array([centre(c) for c in cams])
    dist = np.linalg.norm(C, axis=1)
    u = C / dist[:, None]
    out = set()
    for a in range(len(cams)):
        angle = np.degrees(np.arccos(np.clip(u @ u[a], -1, 1)))
        near = np.where((angle < limit) & (np.abs(np.log(dist / dist[a])) < .45))[0]
        near = near[near != a]
        for wanted, n in ((0, 6), (8, 6), (17, 5)):
            out |= {(min(a, b), max(a, b)) for b in near[np.argsort(np.abs(angle[near] - wanted))[:n]].tolist()}
    return sorted(out)


def off_plane(xa, xb, ca, cb, scale):
    """how far (pixels) each point in b lies from the line on which the ray of its partner in a must appear"""
    Oa, da = rays(xa / scale, ca)
    Ob, db = rays(xb / scale, cb)
    side = np.cross(Oa - Ob, da)
    length = np.linalg.norm(side, axis=1)
    off = np.abs((side * db).sum(1)) / np.maximum(length, 1e-9) * cb['f'] * scale
    return np.where(length > .3, off, 0)                      # nearly the same place: nothing to test


def match_pairs(pairs, feats, cams, gate, scale, line=None):
    """feats[k] = (xy, descriptors, surface points, ...). Matches must hit the head at the same place (gate, cm) and move like their
    neighbours; with line = pixels they must also agree with the two camera places"""
    def one(pair):
        """matches of one pair of frames"""
        a, b = pair
        if feats[a] is None or feats[b] is None or min(len(feats[a][0]), len(feats[b][0])) < 10:
            return None
        xa, da, Ya = feats[a][:3]
        xb, db, Yb = feats[b][:3]
        i, j = match(da, db)
        near = np.linalg.norm(Ya[i] - Yb[j], axis=1) < gate
        if line:
            near &= off_plane(xa[i], xb[j], cams[a], cams[b], scale) < line
        i, j = i[near], j[near]
        if len(i) < 10:
            return None
        off = project(Ya[i].astype(float), cams[b], scale)[:, :2] - xb[j]
        around = cKDTree(xa[i]).query(xa[i], min(13, len(i)))[1]
        ok = np.linalg.norm(off - np.median(off[around], 1), axis=1) < 9
        return (a, b, i[ok], j[ok]) if ok.sum() >= 8 else None

    with ThreadPoolExecutor(THREADS) as pool:
        return [m for m in pool.map(one, pairs) if m]


def tracks(matches, feats):
    """chains of matches: the same skin spot in three or more frames, never twice in one
    -> per observation: cam, pt, xy, surface point, number of the feature in the joined list of all frames"""
    n = len(feats)
    start = np.cumsum([0] + [len(f[0]) if f else 0 for f in feats])
    I = np.concatenate([start[a] + i for a, b, i, j in matches])
    J = np.concatenate([start[b] + j for a, b, i, j in matches])
    _, label = connected_components(sp.coo_matrix((np.ones(len(I)), (I, J)), shape=(start[-1],) * 2), False)
    cam = np.repeat(np.arange(n), np.diff(start))
    use = np.bincount(label)[label] >= 3
    key, c = np.unique(label[use].astype(np.int64) * n + cam[use], return_counts=True)
    use &= ~np.isin(label, np.unique(key[c > 1] // n))
    _, pt = np.unique(label[use], return_inverse=True)
    xy = np.concatenate([f[0] for f in feats if f])
    Y = np.concatenate([f[2] for f in feats if f])
    return cam[use], pt, xy[use].astype(float), Y[use].astype(float), np.where(use)[0]


# ---------- bundle adjustment ----------
REIN = np.array([.07, .07, .07, .7, .7, 3.])                  # radians and cm: how far a pose from landmarks may be off
GRIP = 1.


class Bundle:
    """robust least squares over cameras, lenses and points (points eliminated by Schur complement, steps after Levenberg-Marquardt)"""

    def __init__(s, cams, group, cam, pt, xy, Y, fixed=None, start=None):
        """group[k] = number of the lens of camera k; cam, pt, xy, Y per observation; fixed = cameras that only look on;
        start[k] = pose from landmarks or None: a weak rein, so that a loosely tied group of frames cannot swing away"""
        s.R = np.array([c['R'] for c in cams], float)
        s.t = np.array([c['t'] for c in cams], float)
        s.group = np.asarray(group)
        first = [cams[int(np.where(s.group == g)[0][0])] for g in range(s.group.max() + 1)]
        s.lens = np.array([[c[k] for k in ('f', 'k1', 'cx', 'cy')] for c in first])
        long = np.array([max(c['w'], c['h']) for c in first], float)
        s.prior = np.array([[c.get('f0', c['f']), 0, c['w'] / 2, c['h'] / 2] for c in first])
        s.trust = np.stack([.15 * s.prior[:, 0], np.full(len(first), .06), .02 * long, .02 * long], 1) / 10     # one width = 100 px^2
        s.unit = np.stack([s.lens[:, 0], np.ones(len(first)), np.full(len(first), 100.), np.full(len(first), 100.)], 1)
        s.cam, s.pt, s.xy = cam, pt, xy
        s.n, s.m = len(cams), int(pt.max()) + 1
        n = np.maximum(np.bincount(pt, minlength=s.m), 1)
        s.X = np.stack([np.bincount(pt, Y[:, c], s.m) / n for c in range(3)], 1)
        s.free = np.ones(len(cam), bool) if fixed is None else ~np.isin(cam, fixed)
        s.on = s.free.copy()
        s.U = long[0] / 3840
        known = [k for k, c in enumerate(start or []) if c is not None]
        s.held = np.array(known, int)
        s.R0 = np.array([start[k]['R'] for k in known]).reshape(-1, 3, 3)
        s.t0 = np.array([start[k]['t'] for k in known]).reshape(-1, 3)

    def rein(s, R, t):
        """distance from the first poses in units of what these can be off: 4 degrees, 0.7 cm sideways, 3 cm in depth. One unit counts as
        GRIP pixels of one single point: enough for a group without ties, but too little to bend the lens"""
        D = R[s.held] @ s.R0.transpose(0, 2, 1)
        w = .5 * np.stack([D[:, 2, 1] - D[:, 1, 2], D[:, 0, 2] - D[:, 2, 0], D[:, 1, 0] - D[:, 0, 1]], 1)
        return np.concatenate([w, t[s.held] - s.t0], 1) / REIN * GRIP * s.U

    def residual(s, R=None, t=None, X=None, lens=None, more=False):
        """pixels off per observation; more=True also gives the derivatives"""
        if R is None:
            R, t, X, lens = s.R, s.t, s.X, s.lens
        RX = np.einsum('nij,nj->ni', R[s.cam], X[s.pt])
        p, J, G = derivatives(RX, t[s.cam], lens[s.group[s.cam]])
        if not more:
            return p - s.xy
        return p - s.xy, np.concatenate([-J @ cross(RX), J], 2), J @ R[s.cam], G * s.unit[s.group[s.cam]][:, None]

    def cost(s, r, sigma, lens, R, t):
        """robust sum, plus the priors on lens and poses"""
        data = (sigma ** 2 * np.log1p((r[s.on] ** 2).sum(1) / sigma ** 2)).sum()
        return data + (((lens - s.prior) / s.trust) ** 2).sum() + (s.rein(R, t) ** 2).sum()

    def run(s, rounds, sigma):
        """up to so many steps with one robust width (pixels at 4K); returns the error per observation"""
        sigma = sigma * s.U
        lam = 1e-3
        g4 = len(s.lens) * 4
        size = 6 * s.n + g4
        best = s.cost(s.residual(), sigma, s.lens, s.R, s.t)
        for _ in range(rounds):
            r, Jc, Jp, Jg = s.residual(more=True)
            use = np.where(s.on)[0]
            w = np.sqrt(1 / (1 + (r[use] ** 2).sum(1) / sigma ** 2))
            r = r[use] * w[:, None]
            Jc, Jp, Jg = [J[use] * w[:, None, None] for J in (Jc, Jp, Jg)]
            cam, pt = s.cam[use], s.pt[use]
            A = sp.hstack([blocks(Jc, cam, 6, 6 * s.n), blocks(Jg, s.group[cam], 4, g4)]).tocsr()
            P = blocks(Jp, pt, 3, 3 * s.m)
            Hcc = (A.T @ A).toarray()
            g = A.T @ r.ravel()
            pull = s.unit / s.trust
            Hcc[range(6 * s.n, size), range(6 * s.n, size)] += (pull ** 2).ravel()
            g[6 * s.n:] += (pull * (s.lens - s.prior) / s.trust).ravel()
            tight = GRIP * s.U / REIN
            row = (s.held[:, None] * 6 + np.arange(6)).ravel()
            Hcc[row, row] += np.tile(tight ** 2, len(s.held))
            g[row] += (s.rein(s.R, s.t) * tight).ravel()
            gp = (P.T @ r.ravel()).reshape(s.m, 3)
            V = [np.bincount(pt, (Jp[:, :, i] * Jp[:, :, j]).sum(1), s.m) for i in range(3) for j in range(3)]
            V = np.stack(V, 1).reshape(s.m, 3, 3)
            Hcp = (A.T @ P).tocsr()
            done = False
            while True:
                soft = lam * np.einsum('nii->n', V)[:, None, None] / 3 + 1e-3
                Vi = np.linalg.inv(V + soft * np.eye(3))
                HB = Hcp @ sp.bsr_matrix((Vi, np.arange(s.m), np.arange(s.m + 1)), shape=(3 * s.m, 3 * s.m)).tocsr()
                S = Hcc - (HB @ Hcp.T).toarray()
                S[range(size), range(size)] += np.diag(Hcc) * lam + 1e-6 + 1e-9 * np.trace(Hcc) / size
                try:
                    dc = -cho_solve(cho_factor(S), g - HB @ gp.ravel())
                except np.linalg.LinAlgError:
                    lam *= 10
                    if lam > 1e8:
                        done = True
                        break
                    continue
                dp = -np.einsum('nij,nj->ni', Vi, gp + (Hcp.T @ dc).reshape(s.m, 3))
                D = dc[:6 * s.n].reshape(s.n, 6)
                R, t, X = turn(D[:, :3]) @ s.R, s.t + D[:, 3:], s.X + dp
                lens = s.lens + dc[6 * s.n:].reshape(-1, 4) * s.unit
                new = s.cost(s.residual(R, t, X, lens), sigma, lens, R, t)
                if new < best:
                    s.R, s.t, s.X, s.lens = R, t, X, lens
                    done = (best - new) / best < 2e-5
                    best = new
                    lam = max(lam / 4, 1e-8)
                    break
                lam *= 6
                if lam > 1e6:
                    done = True
                    break
            if done:
                break
        return np.linalg.norm(s.residual(), axis=1)

    def prune(s, error, limit):
        """drop observations beyond the limit (pixels at 4K); points keep three views, cameras twelve points"""
        s.on = s.free & (error < limit * s.U)
        while True:
            views = np.bincount(s.pt[s.on], minlength=s.m)
            points = np.bincount(s.cam[s.on], minlength=s.n)
            on = s.on & (views[s.pt] >= 3) & (points[s.cam] >= 12)
            if on.sum() == s.on.sum():
                return
            s.on = on

    def solve(s, log=print):
        """the usual order: wide and forgiving first, then narrow"""
        for rounds, sigma, limit in ((25, 12, 20), (20, 5, 8), (20, 2.5, 5), (15, 2, None)):
            e = s.run(rounds, sigma)
            if limit:
                s.prune(e, limit)
        f = ', '.join(f'{x:.0f}' for x in s.lens[:, 0])
        log(f'bundle: {s.on.sum()} observations of {len(np.unique(s.pt[s.on]))} points, median error {np.median(e[s.on]):.2f} px, f {f}')
        return e

    def resect(s, k):
        """camera k alone against the finished points (used for frames that no fit may see)"""
        use = np.where((s.cam == k) & np.isin(s.pt, np.unique(s.pt[s.on])))[0]
        if len(use) < 12:
            return 0
        f, k1, cx, cy = s.lens[s.group[k]]
        c = dict(R=s.R[k], t=s.t[k], f=f, k1=k1, cx=cx, cy=cy)
        for sigma in (12, 5, 2):
            c, e = refine_pose(s.X[s.pt[use]], s.xy[use], c, sigma * s.U, 8)
        s.R[k], s.t[k] = c['R'], c['t']
        return int((e < 12 * s.U).sum())


def blocks(J, column, k, width):
    """sparse matrix with one (2,k) block per observation"""
    n = len(J)
    cols = (column[:, None] * k + np.arange(k)).repeat(2, 0).ravel()
    return sp.csr_matrix((J.reshape(-1), cols, np.arange(0, 2 * n * k + 1, k)), shape=(2 * n, width))


# ---------- geometry between the rounds ----------
def triangulate(cams, xy, w, rounds=15, robust=.05):
    """xy (cameras, points, 2) and weights w -> points (n,3) nearest to all rays, and the typical distance of the rays from them (cm)"""
    O, D = [], []
    for c, q in zip(cams, xy):
        o, d = rays(q, c)
        O.append(np.tile(o, (len(q), 1)))
        D.append(d)
    O, D = np.array(O), np.array(D)
    P = np.eye(3) - D[..., None] * D[..., None, :]
    v = w.copy()
    for _ in range(rounds):
        H = (P * v[..., None, None]).sum(0) + 1e-9 * np.eye(3)
        X = np.linalg.solve(H, (np.einsum('cnij,cnj->cni', P, O) * v[..., None]).sum(0)[..., None])[..., 0]
        e = np.linalg.norm(np.einsum('cnij,cnj->cni', P, X[None] - O), axis=2)
        v = w / (1 + (e / robust) ** 2)
    return X, np.sqrt((v * e ** 2).sum(0) / np.maximum(v.sum(0), 1e-9))


def cross_rays(n, pt, O, D, least=2.):
    """points where the rays (origin O, direction D) with the same number pt < n meet; nan when they are less than `least` degrees apart
    or miss each other by more than 0.1 cm"""
    P = np.eye(3) - D[:, :, None] * D[:, None]
    H = np.stack([np.bincount(pt, P[:, i, j], n) for i in range(3) for j in range(3)], 1).reshape(n, 3, 3) + 1e-9 * np.eye(3)
    g = np.stack([np.bincount(pt, np.einsum('nj,nj->n', P[:, i], O), n) for i in range(3)], 1)
    X = np.linalg.solve(H, g[..., None])[..., 0]
    count = np.maximum(np.bincount(pt, minlength=n), 1)
    mean = np.stack([np.bincount(pt, D[:, i], n) for i in range(3)], 1) / count[:, None]
    spread = np.degrees(np.sqrt(np.maximum(1 - (mean ** 2).sum(1), 0)))                  # half the angle between two rays
    miss = np.linalg.norm(np.einsum('nij,nj->ni', P, X[pt] - O), axis=1)
    worst = np.zeros(n)
    np.maximum.at(worst, pt, miss)
    X[(spread < least / 2) | (worst > .1) | (count < 2)] = np.nan
    return X


def quick_wrap(V, F, X, near=1.2):
    """bend the head softly onto measured points: only a better surface for the next search, not the final shape"""
    U = V.copy()
    bend = Bend(V, F)
    for gate, ell in ((near, 2.5), (.9, 1.8), (.7, 1.3), (.5, 1.), (.4, .9)):
        N = normals(U, F)
        d, i = cKDTree(U).query(X)
        off = ((X - U[i]) * N[i]).sum(1)
        ok = (np.abs(off) < gate) & (d < gate + .5)
        w = np.bincount(i[ok], 1 / (1 + (off[ok] / .2) ** 2), len(V))
        T = np.bincount(i[ok], off[ok] / (1 + (off[ok] / .2) ** 2), len(V)) / np.maximum(w, 1e-9)
        U = V + bend.solve(np.minimum(w, 5) / bend.M / 5, T[:, None] * N, U - V, ell, 1e-2)
    return U
