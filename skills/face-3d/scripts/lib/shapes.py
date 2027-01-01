"""How one person's face moves: the 53 personal shapes, and what keeps lids, lips, teeth and skin in order in every movement."""
import numpy as np
import scipy.sparse as sp
from scipy.spatial import cKDTree
from anatomy import Ball, fade, ride
from core import Bend, normals, raster, umeyama
from project import EYE_L, EYE_R, GUMS, NS, NSKIN, TEETH_LO, TEETH_UP

HINGE = np.array([0, -.547, 1.819])                                              # axis of the jaw on the average head
INCISOR = dict(up=((18067, 18143), (18143, 18219)), lo=((20263, 20349), (20349, 20435)))
LASH = 25351  # lashes: 12 strips of 114 points, 3 upper and 3 lower per eye


def pull(bend, W, T, hold, ell, extra=0., side=0.):
    """bend the surface: points with weight W (per cm2) go by T, all others stay as firmly as `hold` says -> movement"""
    w = W + hold
    if not sp.issparse(extra):
        return bend.solve(w, W[:, None] * T / np.maximum(w, 1e-12)[:, None], 0., ell, 0.)
    H = sp.diags(w * bend.M) + extra
    return bend.solve(np.zeros(bend.n), np.zeros((bend.n, 3)), 0., ell, 0., H, (W * bend.M)[:, None] * T + side)


def local_turns(A, B, k=400, sigma=1.6):
    """per point the turn and scale that carries the neighbourhood in A to the one in B -> (n,3,3)"""
    d, i = cKDTree(A).query(A, k=min(k, len(A)))
    w = np.exp(-(d / sigma) ** 2)
    w /= w.sum(1, keepdims=True)
    a = A[i] - np.einsum('nk,nkc->nc', w, A[i])[:, None]
    b = B[i] - np.einsum('nk,nkc->nc', w, B[i])[:, None]
    U, s, Vt = np.linalg.svd(np.einsum('nk,nki,nkj->nij', w, b, a, optimize=True))
    flip = np.ones((len(A), 3))
    flip[:, 2] = np.sign(np.linalg.det(U @ Vt))
    size = (s * flip).sum(1) / np.einsum('nk,nki->n', w, a * a)
    return (U * flip[:, None]) @ Vt * np.clip(size, .8, 1.25)[:, None, None]


def along(x, at, q):
    """rows of q, known at the places `at`, read at the places x"""
    o = np.argsort(at)
    return np.stack([np.interp(x, at[o], q[o, c]) for c in range(q.shape[1])], 1)


def by_x(x, q):
    """points of the curve q at the given x"""
    return along(x, q[:, 0], q)


class Face:
    """one head at rest, with everything that a movement needs to know about it. X = all points of the moved head"""

    def __init__(s, A, V):
        """prepares lids, lips, teeth and chin of the resting head V"""
        s.A, s.V = A, V
        s.bend = Bend(V[:NS], A.skin)
        s.ball = {side: Ball(A, V, side) for side in 'LR'}
        s.own = dict(L=V[:, 0] > 0, R=V[:, 0] <= 0)
        s.still = s.still_part()
        F = A.skin
        E = np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]
        near = sp.coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (NS, NS)).tocsr()
        near.data[:] = 1
        s.mean = sp.diags(1 / np.maximum(np.asarray(near.sum(1)).ravel(), 1)) @ near        # middle of the neighbours
        s.to_lid = {side: [cKDTree(V[A.eye[side].loop[c]]).query(V[:NS])[0] for c in (A.eye[side].cu, A.eye[side].cl)] for side in 'LR'}
        k, Q, t = umeyama(A.gen[GUMS.start:TEETH_LO.stop], V[GUMS.start:TEETH_LO.stop])
        s.hinge = k * Q @ HINGE + t
        a, b = A.gen[TEETH_LO], (A.gen + A.ict['E'][A.ix['jawOpen']])[TEETH_LO]
        _, R, m = umeyama(a, b)
        s.jaw_open = float(np.degrees(np.arctan2(R[2, 1], R[1, 1])))             # degrees of a full jawOpen
        # edge of the lower front teeth
        s.tips = np.concatenate([i[np.argsort(-V[i, 1])[:6]] for i in (np.arange(*q) for q in INCISOR['lo'])])
        g = A.gen[GUMS]
        full = g @ R.T + m - g
        # which part of the gums hangs on the jaw
        s.gum = np.clip((A.ict['E'][A.ix['jawOpen']][GUMS] * full).sum(1) / (full * full).sum(1), 0, 1)

    def still_part(s):
        """1 = never moves with an expression: skull, ears, neck below the jaw, scalp"""
        g = s.A.gen[:NS]
        p, q = np.array([0, -8.2, 7.5]), np.array([0, -3.2, .5])                 # a plane along the lower edge of the jaw
        d = (q - p) / np.linalg.norm(q - p)
        low = np.clip((-(g - p) @ np.array([0, -d[2], d[1]]) * np.sign(-d[2]) - .6) / 2.2, 0, 1)
        back = np.clip((2.2 - g[:, 2]) / 2.5, 0, 1)
        ear = np.clip((abs(g[:, 0]) - 7) / .5, 0, 1) * (g[:, 1] > -2.5) * (g[:, 2] < 4)
        h = np.maximum.reduce([low, back, ear, np.clip((g[:, 1] - 9.6) / 1.5, 0, 1)])
        return h * h * (3 - 2 * h)

    # ---------- lids ----------
    def on_ball(s, X, sides='LR'):
        """lids slide over the eyeball: never inside, never lifted off"""
        X = X.copy()
        for side in sides:
            X[:NS] = ride(s.A, X[:NS], s.V, side, s.ball[side])
        return X

    def margins(s, X, side):
        """visible edge of the upper and of the lower lid -> points, vertex rows around them"""
        e = s.A.eye[side]
        r = e.ring[e.r0:e.r0 + 3]
        u, l = X[r[:, e.cu]], X[r[:, e.cl]]
        return u[u[..., 1].argmin(0), np.arange(len(e.cu))], l[l[..., 1].argmax(0), np.arange(len(e.cl))], r[:, e.cu], r[:, e.cl]

    def opening(s, X, side):
        """widest gap between the lids, cm; 0 or less = shut"""
        u, l, _, _ = s.margins(X, side)
        x = np.linspace(max(u[:, 0].min(), l[:, 0].min()) + .12, min(u[:, 0].max(), l[:, 0].max()) - .12, 40)
        return float((by_x(x, u) - by_x(x, l))[:, 1].max())

    def height(s, X, side):
        """height of the upper and the lower lid over the middle of the eyeball, at the pupil, cm"""
        x = s.ball[side].c[0] + np.linspace(-.2, .2, 7)
        return [float(np.median(by_x(x, q)[:, 1]) - s.ball[side].c[1]) for q in s.margins(X, side)[:2]]

    def close(s, X, side, line=None, lap=(.014, .010), ell=.1):
        """both lids meet: in their middle, or on a given line; they overlap by a hair"""
        _, _, ru, rl = s.margins(X, side)
        u, l = X[ru[1]], X[rl[1]]
        mu = by_x(u[:, 0], l if line is None else line)
        if line is None:
            mu = (mu + u) / 2
            ml = (by_x(l[:, 0], u) + l) / 2
        else:
            for _ in range(4):
                mu[1:-1] = .5 * mu[1:-1] + .25 * (mu[:-2] + mu[2:])
            ml = along(l[:, 0], u[:, 0], mu)
        W, T = np.zeros(NS), np.zeros((NS, 3))
        for r, d in ((ru, mu - u - [0, lap[0], 0]), (rl, ml - l + [0, lap[1], 0])):
            W[r[:, 1:-1]] = 60.
            T[r[:, 1:-1]] = d[1:-1]
        corner = ru[:, [0, -1]].ravel()
        W[corner], T[corner] = 60., 0
        far = np.minimum(*s.to_lid[side])
        X = X.copy()
        X[:NS] += pull(s.bend, W, T, .03 + 20 * s.still + 3 * fade(far, .8, 1.3), ell)
        return X

    def shut(s, X, side):
        """lids of an eye that is closed in the picture"""
        for _ in range(3):
            X = s.on_ball(s.close(X, side), side)
        return s.close(X, side)

    def turn_lids(s, X, side, up, low, corner=(.30, .52)):
        """turn the lids about the middle of the eyeball by degrees (+ = upwards); corners follow a little, brow and cheek stay"""
        e, c, P = s.A.eye[side], s.ball[side].c, s.V[:NS]
        du, dl = s.to_lid[side]
        on = np.where((np.minimum(du, dl) < 1.35) & (P[:, 2] > c[2] - .6))[0]
        x0, x1 = P[e.loop, 0].min(), P[e.loop, 0].max()
        inner, outer = (P[on, 0] - x0, x1 - P[on, 0]) if side == 'L' else (x1 - P[on, 0], P[on, 0] - x0)
        part = 1 / (1 + np.exp(np.clip((du[on] - dl[on]) / .05, -40, 40)))       # 1 = belongs to the upper lid
        mid = fade(inner, -.05, 1.2) * fade(outer, -.05, 1.2)
        k = corner[0] + (corner[1] - corner[0]) * fade(inner / np.maximum(inner + outer, 1e-6), 0, 1)
        k *= fade(np.minimum(inner, outer), -.75, -.15)
        way = lambda a: a * (k + (1 - k) * mid)
        a = np.radians(part * way(up) * (1 - fade(du[on], 0, 1.15)) + (1 - part) * way(low) * (1 - fade(dl[on], 0, 1.3)))
        X = X.copy()
        q = X[on] - c
        X[on] = c + np.stack([q[:, 0], q[:, 1] * np.cos(a) + q[:, 2] * np.sin(a), -q[:, 1] * np.sin(a) + q[:, 2] * np.cos(a)], 1)
        return X

    def carry(s, X):
        """tear line and lashes go with the lid edges; lashes also turn with their lid"""
        A, V = s.A, s.V
        X = X.copy()
        lid = np.r_[A.eye['L'].loop, A.eye['R'].loop]
        rest = np.arange(EYE_R.stop, LASH)
        d, i = cKDTree(V[lid]).query(V[rest], k=4)
        w = 1 / (d + .01) ** 2
        X[rest] = V[rest] + ((X[lid] - V[lid])[i] * (w / w.sum(1, keepdims=True))[..., None]).sum(1)
        for n in range(12):
            side, upper, r = 'LR'[n // 6], n % 6 < 3, np.arange(LASH + 114 * n, LASH + 114 * (n + 1))
            e, c = A.eye[side], s.ball[side].c
            m = e.loop[e.cu if upper else e.cl]
            d, i = cKDTree(V[m]).query(V[r], k=3)
            w = 1 / (d + .02) ** 2
            w /= w.sum(1, keepdims=True)
            at = lambda q: (q[i] * w[..., None]).sum(1)
            tilt = lambda q: np.arctan2(q[:, 1] - c[1], q[:, 2] - c[2])
            a = ((tilt(X[m]) - tilt(V[m]))[i] * w).sum(1) * (.75 if upper else .5)
            q = V[r] - at(V[m])
            X[r] = at(X[m]) + np.stack([q[:, 0], q[:, 1] * np.cos(a) + q[:, 2] * np.sin(a), -q[:, 1] * np.sin(a) + q[:, 2] * np.cos(a)], 1)
        return X

    # ---------- lips ----------
    def lips(s, X):
        """edges at which the lips touch -> upper points, lower points, their rows in A.lip_mid"""
        m = s.A.mouth
        up, lo = X[s.A.lip_mid[:, m.up]], X[s.A.lip_mid[:, m.lo]]
        iu, il = up[..., 1].argmin(0), lo[..., 1].argmax(0)
        return up[iu, np.arange(len(m.up))], lo[il, np.arange(len(m.lo))], iu, il

    def gap(s, X):
        """largest gap between the lips away from the corners, cm"""
        u, l, _, _ = s.lips(X)
        x = np.linspace(l[:, 0].min(), l[:, 0].max(), 41)[4:-4]
        return float((by_x(x, u) - by_x(x, l))[:, 1].max())

    def seal(s, X, on, rounds=3):
        """lips never cross; `on`: they touch along the whole line"""
        m, want = s.A.mouth, -.05 if on else -.012
        for _ in range(rounds):
            u, l, iu, il = s.lips(X)
            W, T = np.zeros(NS), np.zeros((NS, 3))
            for side, i, g, way in ((m.up, iu, u[:, 1] - by_x(u[:, 0], l)[:, 1], -.5), (m.lo, il, by_x(l[:, 0], u)[:, 1] - l[:, 1], .5)):
                k = np.where((g < want) | on)[0][1:-1]
                for r in (-1, 0, 1):
                    v = s.A.lip_mid[np.clip(i[k] + r, 0, len(s.A.lip_mid) - 1), side[k]]
                    W[v], T[v, 1] = 30., way * (g[k] - want)
            X = X.copy()
            X[:NS] += pull(s.bend, W, T, .03 + 20 * s.still, .12)
        return X

    def level_lips(s, X, eye):
        """a front picture does not show which lip lies in front: both go half the way along the view rays until they lie as at rest"""
        m = s.A.mouth
        x = np.linspace(-1, 1, 41)

        def ahead(Y):
            """how far the lower lip lies in front of the upper one along the mouth"""
            u, l, _, _ = s.lips(Y)
            a, b = max(u[:, 0].min(), l[:, 0].min()), min(u[:, 0].max(), l[:, 0].max())
            g = a + (b - a) * (x + 1) / 2
            return g, by_x(g, l)[:, 2] - by_x(g, u)[:, 2]
        rest = float(np.median(ahead(s.V)[1][8:-8]))
        for _ in range(3):
            g, dz = ahead(X)
            dz = np.convolve(np.pad(dz, 4, 'edge'), np.ones(9) / 9, 'valid') - rest
            if abs(dz).max() < .05:
                break
            dz *= fade(g, g[0], g[0] + .5) * fade(g, g[-1], g[-1] - .5)
            W, T = np.zeros(NS), np.zeros((NS, 3))
            for cols, sign in ((m.up, .5), (m.lo, -.5)):
                v = m.ring[m.r0 + 1:m.r0 + 15][:, cols[1:-1]].ravel()
                ray = X[v] - eye
                W[v], T[v] = 8., ray / ray[:, 2:] * (sign * np.interp(X[v, 0], g, dz))[:, None]
            X = X.copy()
            X[:NS] += pull(s.bend, W, T, .03 + 20 * s.still, .35)
        return X

    def through(s, X, skin, inside, margin, reach=1.2):
        """where the faces `inside` lie in front of the closed faces `skin`, or less than `margin` behind them: looked at from five sides
        -> list of (faces of the skin, faces of the inside, how far, cm, way to the viewer)"""
        out = []
        for yaw in np.radians((0, -35, 35, -60, 60)):
            R = np.array([[np.cos(yaw), 0, -np.sin(yaw)], [0, 1, 0], [np.sin(yaw), 0, np.cos(yaw)]])
            P = X @ R.T
            q = np.stack([P[:, 0] * 60 + 330, 280 - (P[:, 1] - s.mouth_y()) * 60, 40 - P[:, 2]], 1)
            (i, _, z), (j, _, y) = raster(q, skin, 660, 560), raster(q, inside, 660, 560)
            on = (i >= 0) & (j >= 0) & (y < z + margin) & (z - y < reach)
            f = skin[i[on]]
            front = np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]])[:, 2] > 0
            out.append((f[front], inside[j[on]][front], (z - y)[on][front] + margin, np.array([0, 0, 1.]) @ R))
        return out

    def holes(s, X):
        """pixels in which the skin around lips, cheeks and chin is seen from behind, looked at from three sides: a tear or a fold"""
        F, n = s.A.skin, 0
        keep = ((F < 9409) & ~s.A.nostril[F]).all(1) & (s.V[F][..., 2].min(1) > 5) & (s.V[F][..., 1].max(1) < -1.5)
        for yaw in np.radians((0, -35, 35)):
            R = np.array([[np.cos(yaw), 0, -np.sin(yaw)], [0, 1, 0], [np.sin(yaw), 0, np.cos(yaw)]])
            P = X[:NS] @ R.T
            i = raster(np.stack([P[:, 0] * 60 + 330, 280 - (P[:, 1] - s.mouth_y()) * 60, 40 - P[:, 2]], 1), F, 660, 560)[0]
            f = F[i[(i >= 0) & keep[np.maximum(i, 0)]]]
            n += int((np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]])[:, 2] < 0).sum())
        return n

    def mend(s, X):
        """a corner of the mouth that is folded over follows the skin around it; kept only where that helps"""
        before = s.holes(X)
        if before == 0:
            return X
        far = np.minimum(*[np.linalg.norm(s.V[:NS] - s.V[s.A.lip_mid[3][k]], axis=1) for k in s.A.mouth.up[[0, -1]]])
        Y = X.copy()
        Y[:NS] = s.V[:NS] + s.bend.solve(20 * fade(far, .1, .5) + 1e-3, (X - s.V)[:NS], 0., .1, 0.)
        return Y if s.holes(Y) < before else X

    def pocket(s, X, rounds=12, margin=.05):
        """the inside of cheeks and lips never shows through the skin: where it does it is pushed back -> X, pixels that still show"""
        if not hasattr(s, 'inner'):
            m, end = s.A.mouth, min(s.A.eye['L'].sock[0], s.A.eye['R'].sock[0])
            lip = np.zeros(NS, bool)
            lip[m.ring[m.r0:m.r0 + 6]] = True
            F = s.A.skin
            s.front = F[(F < 9409).all(1) & ~lip[F].any(1)]
            s.inner = F[((F >= NSKIN) & (F < end)).all(1)]
        left = 0
        for k in range(rounds):
            W, T, left = np.zeros(NS), np.zeros((NS, 3)), 0
            for _, f, d, way in s.through(X, s.front, s.inner, margin):
                left += int((d > margin).sum())
                for c in range(3):
                    np.add.at(W, f[:, c], 1.)
                    np.add.at(T, f[:, c], -d[:, None] * way)
            if left == 0 or k == rounds - 1:
                break
            T /= np.maximum(W, 1)[:, None]
            W = np.minimum(W, 20.)
            W[:NSKIN] = 1e3
            X = X.copy()
            X[:NS] += pull(s.bend, W, 1.2 * T, .02, .2)
        return X, left

    # ---------- jaw and teeth ----------
    def turn_jaw(s, P, deg, side=0., ahead=0.):
        """points that hang on the jawbone: turned about the hinge, moved sideways and forwards"""
        a = np.radians(deg)
        R = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
        return (P - s.hinge) @ R.T + s.hinge + [side, 0, ahead]

    def teeth(s, X, jaw):
        """upper teeth never move, lower teeth and their gums follow the jaw"""
        X = X.copy()
        X[TEETH_UP], X[TEETH_LO] = s.V[TEETH_UP], s.turn_jaw(s.V[TEETH_LO], *jaw)
        X[GUMS] = s.V[GUMS] + s.gum[:, None] * (s.turn_jaw(s.V[GUMS], *jaw) - s.V[GUMS])
        X[EYE_L], X[EYE_R] = s.V[EYE_L], s.V[EYE_R]
        return X

    def chin_zone(s):
        """1 on the skin over the chin bone, a little along the lower edge of the jaw; and what must not follow the bone"""
        g, lm = s.A.gen[:NS], s.A.gen[s.A.ict['lm']]
        low = lm[57, 1]                                                          # lower border of the lower lip
        core = fade(g[:, 1], low - .55, low - 1.5) * fade(abs(g[:, 0]), 3.6, 2.2) * fade(g[:, 2], 5.6, 7.2)
        edge = cKDTree(np.concatenate([np.linspace(lm[k], lm[k + 1], 12) for k in range(3, 13)])).query(g)[0]
        w = np.maximum(core, .35 * fade(edge, 1.6, .5) * fade(g[:, 1], low + .2, low - 1.2)) * (np.arange(NS) < 9409)
        lip = cKDTree(lm[48:68]).query(g)[0]
        fixed = np.maximum.reduce([(lip < .42) * 1., fade(g[:, 1], low - .05, low + .7), s.still, (np.arange(NS) >= NSKIN) * 1.])
        return w, fixed

    def with_jaw(s, jaw):
        """movement of the skin that opening the jaw makes by itself: the skin of the chin slides a little on the bone"""
        deg, side, ahead = jaw
        return s.open_skin * (deg / s.jaw_open) + s.chin_zone()[0][:, None] * [side, 0, ahead]

    def chin(s, X, jaw, cap=.3):
        """the skin of the chin goes with the jawbone: what it does beyond that stays below about `cap` cm"""
        w, fixed = s.chin_zone()
        D, J = X[:NS] - s.V[:NS], s.with_jaw(jaw)
        r = D - J
        m = np.linalg.norm(r, axis=1, keepdims=True)
        T = J + r * np.tanh(m / cap) * cap / np.maximum(m, 1e-6) - D
        X = X.copy()
        X[:NS] += pull(s.bend, 30 * w, T, 400 * fixed + 1e-4, 1.)
        return X

    def throat(s, X):
        """the throat takes up the movement of the jaw over several centimetres, without a crease"""
        g, n = s.A.gen[:NS], normals(s.A.gen[:NS], s.A.skin)
        x, y, z = abs(g[:, 0]), -g[:, 1], g[:, 2]
        front = fade(z, -2.5, 0)
        under = np.maximum(fade(-n[:, 1], .18, .55), fade(y, 7.6, 8.6)) * fade(y, 2.8, 4.2) * front * (1 - fade(y, 11.5, 13.5))
        side = fade(x, 2, 3.4) * fade(y, 3.6, 5.2) * fade(z, 9.8, 8.2) * front * (1 - fade(y, 14, 16))
        low = fade(y, 8, 9) * front * (1 - fade(y, 14, 16)) * fade(z, 11.2, 9.2)
        free = np.maximum.reduce([under, side, low]) * (np.arange(NS) < NSKIN) * fade(s.A.d_lip, .6, 1.8)
        W = 30 * (1 - free) ** 3
        W[free < 1e-3] = 1e4
        D = X[:NS] - s.V[:NS]
        X = X.copy()
        X[:NS] += fade(free, 0, .1)[:, None] * (pull(s.bend, W, D, 2e-4, 1.) - D)
        return X

    def nose(s, X, cap=.22):
        """bone and gristle hold the nose: its ridge and tip move less than `cap` cm, whatever the mouth does"""
        lm = s.A.gen[s.A.ict['lm']]
        way = cKDTree(np.concatenate([np.linspace(lm[27], lm[30], 20), lm[30:31]])).query(s.A.gen[:NS])[0]
        w = 20 * fade(way, 1., .5) * (np.arange(NS) < 9409)
        D = X[:NS] - s.V[:NS]
        m = np.linalg.norm(D, axis=1, keepdims=True)
        if (m[:, 0] * (w > 1)).max() < cap:
            return X
        X = X.copy()
        less = np.tanh(m / cap) * cap / np.maximum(m, 1e-6) - 1
        X[:NS] += pull(s.bend, w, D * less, .3 + 20 * s.still + 20 * fade(s.A.d_lip, 1.2, .6), .5)
        return X

    # ---------- skin ----------
    def smooth(s, X, like=0.):
        """takes ripples out of the movement, not out of the skin nor out of the movement `like` that the shapes make by themselves.
        How short a wave may be: lids 0, corners .55 (0 in a wide open mouth, where they are sharp), cheeks .3, chin .5, neck .4 cm"""
        if not hasattr(s, 'wave'):
            g, lm = s.A.gen[:NS], s.A.gen[s.A.ict['lm']]
            to = lambda k: cKDTree(lm[k]).query(g)[0]
            lid, corner, lip, nose, brow = s.A.d_eye, to([48, 54]), to(range(48, 68)), to(range(31, 36)), to(range(17, 27))
            w = .3 * fade(lid, .9, 2.4) * (1 - .5 * fade(lip, .8, .2) * fade(corner, .5, 1.3))
            s.corner = corner
            w = np.maximum(w, .5 * fade(g[:, 1], -3.2, -4.6) * fade(g[:, 2], 2, 5) * fade(lip, .2, .9))
            w = np.where(nose < 1.2, np.minimum(w, .14 + .16 * fade(nose, .5, 1.2)), w)
            w = np.minimum(w, .12 + .2 * fade(brow, .4, 1.6))
            w[9409:NSKIN] = .4
            w[(lid < 2.2) & (np.arange(NS) >= 9409)] = 0
            s.wave = w
        X = X.copy()
        D = X[:NS] - s.V[:NS] - like
        shut = fade(s.gap(X), 1.2, .3)
        near = .55 * (1 - fade(s.corner, .7, 2.2)) * (np.arange(NS) < 9409) * (s.A.d_nose > 1.)
        wave = shut * np.maximum(s.wave, near) + (1 - shut) * s.wave * fade(s.corner, .3, 1.2)
        new = s.bend.solve(np.ones(NS), D, 0., np.maximum(wave, 1e-3), 0.)
        X[:NS] = s.V[:NS] + like + np.where((wave > 1e-2)[:, None], new, D)
        return X

    def folds(s, X):
        """turned faces of the skin around eyes, mouth and cheeks"""
        F = s.A.outer
        turn = lambda P: np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
        a, b = turn(X[:NS]), turn(s.V[:NS] + s.mean @ (s.mean @ (X[:NS] - s.V[:NS])))
        size = np.linalg.norm(a, axis=1)
        c = (a * b).sum(1) / np.maximum(size * np.linalg.norm(b, axis=1), 1e-12)
        rest = np.linalg.norm(turn(s.V[:NS]), axis=1)
        limit = np.where(s.A.d_eye[F].min(1) < 1.2, .3, 0.)
        return F[(c < limit) & (rest > 1e-5) & ~(s.still[F] > .99).all(1)]

    def unfold(s, X, rounds=30):
        """smooth the movement only where faces of the skin are turned over"""
        X = X.copy()
        for _ in range(rounds):
            bad = s.folds(X)
            if not len(bad):
                break
            m = np.zeros(NS)
            m[bad.ravel()] = 1
            m = np.clip(2 * (s.mean @ m) + m, 0, 1)[:, None]
            D = X[:NS] - s.V[:NS]
            X[:NS] = s.V[:NS] + D * (1 - .6 * m) + .6 * m * (s.mean @ D)
        return X

    def spikes(s, X):
        """single points around eyes and mouth that left their neighbours go back"""
        X = X.copy()
        near = ((s.A.d_eye < 1.6) | (s.A.d_lip < 1.6)) & (s.still < .99)
        for _ in range(12):
            D = X[:NS] - s.V[:NS]
            m = s.mean @ D
            r = np.linalg.norm(D - m, axis=1)
            bad = near & (r > .045) & (r > 1.9 * np.sqrt(s.mean @ r ** 2))
            if not bad.any():
                break
            X[:NS][bad] = (s.V[:NS] + m)[bad]
        return X

    def spots(s, X, limit=.25):
        """places away from eyes and mouth that stand out from the skin 1.6 cm around by more than `limit` -> height over the neighbours"""
        if not hasattr(s, 'around'):
            near = cKDTree(s.V[:9409]).query_ball_point(s.V[:9409], 1.6)
            n = np.array([len(i) for i in near])
            s.around = sp.csr_matrix((np.repeat(1 / n, n), np.concatenate(near), np.r_[0, np.cumsum(n)]), (9409, 9409))
            s.up = normals(s.V[:NS], s.A.skin)[:9409]
        D = X[:9409] - s.V[:9409]
        r = ((D - s.around @ D) * s.up).sum(1)                                   # a turn or a shift of the whole place does not count
        return np.where((s.A.d_eye[:9409] > 1.3) & (s.A.d_lip[:9409] > 1.3) & (s.A.d_nose[:9409] > 1.2), r, 0)

    def flatten(s, X, limit=.22):
        """spots that stand out are brought back to the level of their neighbours"""
        for _ in range(2):
            r = s.spots(X)
            if abs(r).max() < limit:
                break
            W, T = np.zeros(NS), np.zeros((NS, 3))
            k = np.where(abs(r) > .6 * limit)[0]
            W[k], T[k] = 4., -(r[k] - np.clip(r[k], -.5 * limit, .5 * limit))[:, None] * s.up[k]
            X = X.copy()
            X[:NS] += pull(s.bend, W, T, .05 + 20 * s.still, .5)
        return X

    def off_teeth(s, X, rounds=6, margin=.03):
        """no tooth or gum shows through closed skin, the skin gives way -> X, pixels that still show through"""
        F = s.A.face[(s.A.face < 9409).all(1)]
        left = 0
        for k in range(rounds):
            left, W, T = 0, np.zeros(NS), np.zeros((NS, 3))
            for f, _, d, way in s.through(X, F, s.A.teeth, margin):
                left += int((d > margin + .004).sum())
                for c in range(3):
                    np.add.at(W, f[:, c], 1.)
                    np.add.at(T, f[:, c], d[:, None] * way)
            if left < 3 or k == rounds - 1:
                break
            T /= np.maximum(W, 1)[:, None]
            X = X.copy()
            X[:NS] += pull(s.bend, np.minimum(W, 20) / 4, 1.1 * T, .03 + 20 * s.still, .18)
        return X, left

    def mouth_y(s):
        """height of the mouth at rest"""
        return float(s.V[s.A.mouth.loop, 1].mean())


# ---------- the 53 shapes ----------
def personal(face):
    """ICT's 53 shapes as this person would do them -> (53,N,3), half-way correction of the blink (2,N,3)"""
    A, V = face.A, face.V
    n = len(V)
    T = np.zeros((n, 3, 3))
    T[:NS] = local_turns(A.gen[:NS], V[:NS])
    for part in (slice(GUMS.start, TEETH_LO.stop), EYE_L, EYE_R):
        k, Q, _ = umeyama(A.gen[part], V[part])
        T[part] = k * Q
    rest = np.arange(EYE_R.stop, n)
    T[rest] = T[cKDTree(A.gen[:NS]).query(A.gen[rest])[1]]
    P = np.einsum('vij,kvj->kvi', T, A.ict['E'].astype(float), optimize=True)
    for k, name in enumerate(A.ex):
        side = name[-1]
        if not (name.startswith(('eye', 'cheekSquint', 'browDown')) and side in 'LR'):
            continue
        X = V + P[k]
        if name.startswith('eyeBlink'):
            line = V[face.margins(V, side)[3][1]]                                # shut lids lie on the lower lid, a trace higher
            line = line + .05 * (by_x(line[:, 0], V[face.margins(V, side)[2][1]]) - line)
            for _ in range(3):
                X = face.close(face.on_ball(X, side), side, line, (.008, .008), .18)
        else:
            X = face.on_ball(X, side)
        P[k] = face.carry(X) - V
        P[k, EYE_L], P[k, EYE_R] = 0, 0
    half = np.zeros((2, n, 3))
    for q, side in enumerate('LR'):
        X = V + .5 * P[A.ix['eyeBlink_' + side]]
        half[q] = face.carry(face.on_ball(X, side)) - X
        half[q, ~face.own[side]] = 0
    lips_together(face, P)
    slit = Face(A, A.gen)
    for k, name in enumerate(A.ex):
        if name.startswith('mouth') and name != 'mouthClose' and slit.gap(A.gen + A.ict['E'][k]) - slit.gap(A.gen) < .08:
            P[k] = face.seal(V + P[k], True, 2) - V  # lips that stay shut on the average head stay shut here too
    for k, name in enumerate(A.ex):
        if name.startswith('jaw'):
            P[k] = face.throat(V + P[k]) - V
        if name.startswith(('jaw', 'mouth', 'cheekPuff')):
            P[k] = face.pocket(V + P[k])[0] - V
    face.open_skin = P[A.ix['jawOpen'], :NS].copy()
    return P, half


def lips_together(face, P, rounds=3):
    """jawOpen and mouthClose at equal strength leave the lips on each other"""
    A, m, V = face.A, face.A.mouth, face.V
    up, lo = m.ring[m.r0 + 4:m.r0 + 12][:, m.up], m.ring[m.r0 + 4:m.r0 + 12][:, m.lo]
    k = A.ix['mouthClose']
    for _ in range(rounds):
        J = P[A.ix['jawOpen']] + P[k]
        ju, jl = J[up].mean(0), J[lo].mean(0)
        xu, xl = V[up[4], 0], V[lo[4], 0]
        W, T = np.zeros(NS), np.zeros((NS, 3))
        for v in (up, lo):
            n = np.arange(v.shape[1])
            W[v] = 60 * fade(np.minimum(n, n[::-1]), 0, 5)
        T[up] = .35 * (along(xu, xl, jl) - ju)
        T[lo] = .65 * (along(xl, xu, ju) - jl)
        P[k, :NS] += pull(face.bend, W, T, 1e-2 + 3 * fade(A.d_lip, 1.6, 2.6), .4)


def closed(face, D, side, blink):
    """the head in a mood with this eye shut: the upper lid comes down to the lower lid that the mood has, brow and cheek keep the mood"""
    A, V, e = face.A, face.V, face.A.eye[side]
    X, P = V + D, V[:NS]
    du, dl = face.to_lid[side]
    f = 1 / (1 + np.exp(np.clip((du - dl) / .05, -40, 40)))
    M = f * (1 - fade(du, .75, 1.5)) + (1 - f) * (1 - fade(dl, .12, .67))
    M *= face.own[side][:NS] & (P[:, 2] > face.ball[side].c[2] - .8)             # 1 = skin of the closed lid, 0 = skin of the mood
    lo = e.ring[e.r0][e.cl]
    low = along(P[:, 0], V[lo, 0], D[lo])
    fall = np.where(f > .5, 1 - fade(du, 0, 1.3), 1.)[:, None]  # the lift of the lower lid is handed up and fades towards the brow
    Y = X.copy()
    Y[:NS] = P + blink[:NS] + D[:NS] * (1 - M[:, None]) + M[:, None] * low * fall
    Y = face.shut(Y, side)
    for c in (0, -1):                                                            # the corners are tied to the bone
        v = e.ring[e.r0:e.r0 + 3][:, e.cu[c]]
        far = np.linalg.norm(Y[v] - V[v], axis=1).max()
        if far > .17:
            W, T = np.zeros(NS), np.zeros((NS, 3))
            W[v], T[v] = 60., -(Y[v] - V[v]) * (1 - .17 / far)
            Y[:NS] += pull(face.bend, W, T, .03 + 20 * face.still, .12)
    return face.carry(face.close(Y, side))


def blink_fix(face, D, blinks):
    """what must be added to a full blink on top of a mood so that the lids meet; an eye that is shut already does not move"""
    C = np.zeros_like(D)
    for side, B in zip('LR', blinks):
        own = face.own[side][:, None]
        if face.opening(face.V + D, side) < .1:
            C += np.where(own, -B, 0)
            continue
        c = closed(face, D, side, B) - (face.V + D) - B
        c[GUMS.start:EYE_R.stop] = 0
        C += np.where(own, c, 0)
    C[abs(C).max(1) < 1e-4] = 0
    return C


def blinked(X, side, b, blinks, half, fix, own):
    """the head with one eye b shut (0-1), as the page does it"""
    k = 'LR'.index(side)
    return X + b * blinks[k] + 4 * b * (1 - b) * half[k] + b * np.where(own[side][:, None], fix, 0)
