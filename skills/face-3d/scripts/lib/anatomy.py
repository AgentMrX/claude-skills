"""What all ICT heads share: triangle groups, rings of points around eyes and mouth, MediaPipe point lists, the shape of the eyeball."""
from types import SimpleNamespace
import numpy as np
from scipy.spatial import cKDTree
from bind import load
from core import normals, tris
from project import EYE_L, EYE_R, NS, NSKIN, SOCKET_L, SOCKET_R

# MediaPipe points. Lids run from the outer to the inner corner, lips from the person's right corner to the left one.
UPPER = dict(R=[33, 246, 161, 160, 159, 158, 157, 173, 133], L=[263, 466, 388, 387, 386, 385, 384, 398, 362])
LOWER = dict(R=[33, 7, 163, 144, 145, 153, 154, 155, 133], L=[263, 249, 390, 373, 374, 380, 381, 382, 362])
LIDS = sorted({i for t in (UPPER, LOWER) for s in 'LR' for i in t[s]})
LIP_OUT_UP = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291]
LIP_OUT_LO = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291]
LIP_IN_UP = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308]
LIP_IN_LO = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308]
LIPS = sorted({*LIP_OUT_UP, *LIP_OUT_LO, *LIP_IN_UP, *LIP_IN_LO})
OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
        148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
BROW = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46, 300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
FOREHEAD = [9, 8, 337, 108, 151, 69, 299, 104, 333, 68, 298, 67, 297, 103, 332, 109, 338, 10]
IRIS = dict(R=[468, 469, 470, 471, 472], L=[473, 474, 475, 476, 477])          # centre first, then four points of the edge
IRIS_CM = .585                                                                 # radius of the visible iris: nearly equal in all people
BALL_R, IRIS_Z = 1.552, 1.603  # eyeball radius, centre to iris plane, for an iris of IRIS_CM


def fade(x, a, b):
    """soft step: 0 at a, 1 at b (a may be larger than b)"""
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def binding(ict):
    """MediaPipe point -> ICT triangle and barycentric weights"""
    return load(ict)


def border(F):
    """edges that belong to one triangle only"""
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
    u, c = np.unique(e, axis=0, return_counts=True)
    return u[c == 1]


def walk(edges, start):
    """points of a closed loop in order, beginning at start"""
    near = {}
    for a, b in edges:
        near.setdefault(int(a), []).append(int(b))
        near.setdefault(int(b), []).append(int(a))
    o, last = [start], None
    while True:
        n = [q for q in near[o[-1]] if q != last][0]
        if n == start:
            return np.array(o)
        last = o[-1]
        o.append(n)


def rings(quads, loop, n, avoid=()):
    """rows of points that follow a loop outwards: ring[k][j] lies k edges away from loop[j]"""
    near = {}
    for q in quads:
        q = [int(x) for x in q if x >= 0]
        for a, b in zip(q, q[1:] + q[:1]):
            near.setdefault(a, set()).add(b)
            near.setdefault(b, set()).add(a)
    R, seen = [list(map(int, loop))], set(map(int, loop)) | set(avoid)
    for _ in range(n):
        step = [[x for x in near.get(v, ()) if x not in seen] for v in R[-1]]
        if any(len(c) != 1 for c in step) or len({c[0] for c in step}) != len(step):
            break
        R.append([c[0] for c in step])
        seen |= set(R[-1])
    return np.array(R)


class Anatomy:
    """index lists of the ICT mesh, computed from its own topology"""

    def __init__(s, ict):
        """reads the topology once; the shape does not matter here"""
        s.ict, s.gen = ict, ict['v'].astype(float)
        f, m, ft = ict['f'], ict['mat'], ict['ft']
        s.ex = [str(x) for x in ict['ex']]
        s.ix = {n: k for k, n in enumerate(s.ex)}
        s.skin = tris(f[m <= 1])                                                # skin, mouth pocket, eye sockets: one surface
        s.face = tris(f[m == 0])
        s.outer = s.skin[(s.skin < NSKIN).all(1)]                               # what can be seen from outside
        s.teeth = tris(f[(m == 2) | (m == 3)])
        k = m <= 7                                                              # everything that is drawn
        s.vis, s.vis_uv = tris(f[k], ft[k])
        s.vis_mat = np.concatenate([m[k], m[k][f[k][:, 3] >= 0]])
        open_edges = border(s.face)
        inside = lambda a, b: open_edges[((open_edges >= a) & (open_edges < b)).all(1)]
        s.eye = {}
        for side, (a, b), ball, sock in (('L', (6548, 6590), EYE_L, SOCKET_L), ('R', (6590, 6632), EYE_R, SOCKET_R)):
            v = np.arange(a, b)
            loop = walk(inside(a, b), int(v[np.argmin(abs(s.gen[v, 0]))]))      # starts at the inner corner
            j = int(np.argmax(abs(s.gen[loop, 0])))
            p, q = np.arange(j + 1), np.r_[0, np.arange(len(loop) - 1, j - 1, -1)]
            cu, cl = (p, q) if s.gen[loop[p], 1].mean() > s.gen[loop[q], 1].mean() else (q, p)
            ro, ri = rings(f[m == 0], loop, 7), rings(f[m == 1], loop, 4)
            s.eye[side] = SimpleNamespace(loop=loop, cu=cu, cl=cl, ring=np.concatenate([ri[1:][::-1], ro]), r0=len(ri) - 1,
                                          ball=np.arange(ball.start, ball.stop), sock=np.arange(sock.start, sock.stop))
        v = np.arange(6632, 6706)
        loop = walk(inside(6632, 6706), int(v[np.argmax(s.gen[v, 0])]))         # starts at the person's left corner, upper lip first
        if s.gen[loop[len(loop) // 4], 1] < s.gen[loop[3 * len(loop) // 4], 1]:
            loop = np.r_[loop[:1], loop[1:][::-1]]
        ro, ri = rings(f[m == 0], loop, 16), rings(f[m == 1], loop, 12)
        c = int(np.argmin(s.gen[loop, 0]))
        s.mouth = SimpleNamespace(loop=loop, up=np.arange(c + 1), lo=np.r_[0, np.arange(len(loop) - 1, c - 1, -1)],
                                  ring=np.concatenate([ri[1:][::-1], ro]), r0=len(ri) - 1)
        g = s.gen[:NS]
        s.d_eye = cKDTree(s.gen[np.r_[s.eye['L'].loop, s.eye['R'].loop]]).query(g)[0]      # cm to the lid edge, to the lip line
        s.d_lip = cKDTree(s.gen[s.mouth.ring[s.mouth.r0 + 7:s.mouth.r0 + 15].ravel()]).query(g)[0]
        s.lip_mid = s.mouth.ring[s.mouth.r0 + 5:s.mouth.r0 + 11]                           # rows in which the lips touch
        lm = s.gen[ict['lm']]
        s.d_brow = cKDTree(np.concatenate([np.linspace(a, b, 9) for k in (range(17, 21), range(22, 26))
                                           for a, b in [(lm[i], lm[i + 1]) for i in k]])).query(g)[0]
        s.d_nose = cKDTree(lm[31:36]).query(g)[0]
        s.ear = (abs(g[:, 0]) > 7.0) & (g[:, 1] < 3.6) & (g[:, 1] > -3.8) & (g[:, 2] < 2.8) & (g[:, 2] > -5)
        s.ear &= np.arange(NS) < NSKIN
        s.nostril = (s.d_nose < 1.) & (normals(s.gen, s.skin)[:NS, 1] < -.55)


class Ball:
    """the eyeball of one side as centre, axis and radius by angle from the axis (white and clear cornea)"""

    def __init__(s, A, V, side):
        """measures the ball of head V, side L or R"""
        P = V[A.eye[side].ball]
        w = P[:770]
        back = w[w[:, 2] < np.percentile(w[:, 2], 60)]                          # without the cornea bulge
        x = np.linalg.lstsq(np.c_[2 * back, np.ones(len(back))], (back ** 2).sum(1), rcond=None)[0]
        s.c, s.r = x[:3], float(np.sqrt(x[3] + x[:3] @ x[:3]))
        r = np.linalg.norm(w - s.c, axis=1)
        far = (w - s.c) / r[:, None]
        top = far[r > s.r * 1.1]                                                # the clear cornea stands out, its middle is the axis
        s.axis = top.mean(0) / np.linalg.norm(top.mean(0)) if len(top) else np.array([0, 0, 1.])
        a = np.degrees(np.arccos(np.clip(far @ s.axis, -1, 1)))
        s.deg = np.arange(0, 181, 3.)
        m = np.array([r[abs(a - d) <= 4].max() if (abs(a - d) <= 4).any() else np.nan for d in s.deg])
        s.rad = np.interp(s.deg, s.deg[~np.isnan(m)], m[~np.isnan(m)])

    def polar(s, X):
        """unit direction from the centre, distance, radius of the ball in that direction"""
        D = X - s.c
        r = np.linalg.norm(D, axis=-1)
        u = D / np.maximum(r, 1e-9)[..., None]
        return u, r, np.interp(np.degrees(np.arccos(np.clip(u @ s.axis, -1, 1))), s.deg, s.rad)


def ride(A, X, V, side, ball, reach=.55, least=.02):
    """lid points keep the height over the eyeball that they have in the rest head V: never inside, never lifted off"""
    d = cKDTree(V[A.eye[side].loop]).query(V[:NS])[0]
    i = np.where(d < 1.6)[0]
    _, r0, b0 = ball.polar(V[i])
    u, r, b = ball.polar(X[i])
    k0, soft = r0 - b0, np.clip((1.5 - d[i]) / .5, 0, 1)
    w = fade(abs(k0), reach, .3 * reach) * soft
    low, keep = b + np.clip(np.minimum(k0, .10), least, None), b + np.clip(k0, least, None)
    need = np.where(r < low, (low - r) * np.maximum(soft, .3), 0) + np.where(r > keep, (keep - r) * w * .7, 0)
    X = X.copy()
    X[i] += u * np.where(u[:, 2] > -.1, need, 0)[:, None]
    return X
