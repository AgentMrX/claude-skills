"""pack: everything the page needs in one data pack (page/data) and the page folder itself. The page holds no number of a person."""
import datetime, json, os, shutil, sys
import cv2, numpy as np, scipy.sparse as sp
from scipy.ndimage import gaussian_filter, map_coordinates, maximum_filter
from scipy.optimize import nnls
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import ConvexHull, cKDTree
from anatomy import LIP_OUT_LO, LIP_OUT_UP, Anatomy, Ball, fade
from browser import Browser, chrome, serve
from core import normals, raster, tris
from project import CACHE, NS, NSKIN, POCKET, SOCKET_L, SOCKET_R, TEETH_LO, TEETH_UP, Stop, unsrgb, write_json

NEEDS = ['head.npz', 'moods.npz', 'hair.npz', 'tex/face_albedo.png', 'tex/head_albedo.png']
USES = ['wear.npz', 'wear.json', 'guesses.json', 'tex/face_browless.png', 'tex/iris_L.png', 'tex/sclera_L.png', 'look/skin.json',
        'look/eyes.json', 'look/hair.json']                                     # taken when they are there
MAKES = ['../page/data/pack.json', '../page/index.html']
HEAD = True
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets')
GROUPS = ('scalp', 'brow', 'lash', 'beard')
TYPES = dict(f32='<f4', u32='<u4', u16='<u2', i16='<i2', u8='u1')
LUM = np.array([.2126, .7152, .0722])


def args(p):
    """options of the step"""
    p.add_argument('--light', action='store_true', help='60,000 strands and 2048 maps: a smaller file')
    p.add_argument('--no-test', action='store_true', help='do not start the page in the headless browser')


# ---------- the binary file ----------
class Pack:
    """collects arrays into named buffers; every array starts at a multiple of 4"""

    def __init__(s):
        s.buf, s.arrays = dict(geo=bytearray(), hair=bytearray()), {}

    def add(s, name, a, kind, buf='geo'):
        """store one array and return its name"""
        a = np.asarray(a)
        if a.dtype.kind == 'f' and not np.isfinite(a).all():
            raise Stop(f'{name} holds numbers that are not finite: the step that made it has a fault')
        b = s.buf[buf]
        b.extend(b'\0' * (-len(b) % 4))
        s.arrays[name] = dict(buf=buf, off=len(b), type=kind, shape=list(a.shape))
        b.extend(np.ascontiguousarray(a, TYPES[kind]).tobytes())
        return name


def u8(x):
    """0-1 -> byte"""
    return (np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)


# ---------- a finer skin ----------
def refine(F, n):
    """one Catmull-Clark step on quads (triangles padded with -1): matrix from cage to fine points, child quads,
    parent of each child, corner of
    the parent it belongs to. The first n fine points belong to the cage points"""
    m, k = len(F), (F >= 0).sum(1)
    tri = k == 3
    a = np.concatenate([F[:, i] for i in range(4)])
    b = np.concatenate([np.where(tri & (i == 2), F[:, 0], F[:, (i + 1) % 4]) for i in range(4)])
    face, side = np.tile(np.arange(m), 4), np.repeat(np.arange(4), m)
    ok = ~(tri[face] & (side == 3))
    E, inv, cnt = np.unique(np.sort(np.stack([a, b], 1)[ok], 1), axis=0, return_inverse=True, return_counts=True)
    inv, ne, one = inv.ravel(), len(E), lambda i, j, s, v=None: sp.csr_matrix((np.ones(len(i)) if v is None else v, (i, j)), s)
    row, hit = np.repeat(np.arange(m), k), F[F >= 0]
    mid = one(row, hit, (m, n), 1 / np.repeat(k, k).astype(float))                      # face points
    half = one(np.repeat(np.arange(ne), 2), E.ravel(), (ne, n), np.full(2 * ne, .5))    # middles of the edges
    rim = cnt != 2
    edge = sp.diags(~rim * 1.) @ (.5 * half + .25 * one(inv, face[ok], (ne, m)) @ mid) + sp.diags(rim * 1.) @ half
    at_face, at_edge = one(hit, row, (n, m)), one(E.ravel(), np.repeat(np.arange(ne), 2), (n, ne))
    val = np.asarray(at_edge.sum(1)).ravel()
    inv_n = 1 / np.maximum(val, 1)
    on_rim = np.zeros(n, bool)
    on_rim[E[rim].ravel()] = True
    inner = (val > 0) & ~on_rim
    old = sp.diags(inner * inv_n ** 2) @ (at_face @ mid + 2 * at_edge @ half) + sp.diags(np.where(inner, 1 - 3 * inv_n,
        np.where(on_rim, .5, 1.)))
    old = old + sp.diags(on_rim * .25) @ (at_edge @ sp.diags(rim * 1.) @ half)
    eid = np.full((m, 4), -1)
    eid[face[ok], side[ok]] = inv
    Q, parent, corner = [], [], []
    for i in range(4):
        q = np.where(~(tri & (i == 3)))[0]
        before = np.where(tri[q], (i - 1) % 3, (i - 1) % 4)
        Q.append(np.stack([F[q, i], n + eid[q, i], n + ne + q, n + eid[q, before]], 1))
        parent.append(q)
        corner.append(np.full(len(q), i))
    return sp.vstack([old, edge, mid]).tocsr(), np.concatenate(Q), np.concatenate(parent), np.concatenate(corner)


def child_uv(FT, vt, parent, corner):
    """texture places of the child quads (k,4,2): straight inside each parent"""
    k = (FT >= 0).sum(1)
    uv = np.where((FT >= 0)[..., None], vt[np.maximum(FT, 0)], 0)
    mid, r, kp = uv.sum(1) / k[:, None], np.arange(len(parent)), k[parent]
    uv = uv[parent]
    me, nx, pv = uv[r, corner], uv[r, (corner + 1) % kp], uv[r, (corner - 1) % kp]
    return np.stack([me, (me + nx) / 2, mid[parent], (me + pv) / 2], 1)


class Fine:
    """the fine skin (outer skin, mouth pocket, eye sockets): the same matrix carries the rest head and every movement"""

    def __init__(s, F, FT, vt, tile, V):
        s.n, s.used = len(V), np.unique(F[F >= 0])
        s.M, s.Q, parent, corner = refine(F, s.n)
        s.tile = tile[parent]
        s.uv = child_uv(FT, vt, parent, corner)
        s.F = np.concatenate([s.Q[:, [0, 1, 2]], s.Q[:, [0, 2, 3]]])
        s.V = s.up(V)

    def up(s, X):
        """cage values -> fine values that still pass through the given points"""
        X = np.asarray(X, float)
        c, top = X.copy(), s.M[:s.n]
        for _ in range(5):
            c[s.used] += (X - top @ c)[s.used]
        return s.M @ c

    def corners(s, shift):
        """points split at texture seams: point id, uv (v down), quads, first quad of each tile"""
        o = np.argsort(s.tile, kind='stable')
        uv = s.uv[o] - np.stack([s.tile[o] + shift, np.zeros(len(o))], 1)[:, None]
        key = np.concatenate([s.Q[o].reshape(-1, 1), np.round(uv.reshape(-1, 2) * 65536).astype(np.int64), np.repeat(s.tile[o], 4)[:,
            None]], 1)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        uv = uv.reshape(-1, 2)[first]
        return key[first, 0], np.stack([uv[:, 0], 1 - uv[:, 1]], 1), inv.reshape(-1, 4), s.tile[o], key[first, 3]


# ---------- fixed properties of the skin ----------
def region(X):
    """share of each point in mouth, middle and brow; the three move with their own delay"""
    mouth, brow = 1 - fade(X[:, 1], .2, 2.4), fade(X[:, 1], 4.5, 5.8)
    return np.stack([mouth, 1 - mouth - brow, brow], 1)


def openness(X, F, n=110, r=512):
    """share of the sky each point sees, weighted by its normal: n depth pictures from all sides"""
    N, sees, all_ = normals(X, F), np.zeros(len(X)), np.full(len(X), 1e-6)
    i = np.arange(n) + .5
    up, turn = np.arccos(1 - 2 * i / n), np.pi * (1 + 5 ** .5) * i
    c = (X.min(0) + X.max(0)) / 2
    s = r / (np.linalg.norm(X - c, axis=1).max() * 2.02)
    for a, b in zip(up, turn):
        d = np.array([np.cos(b) * np.sin(a), np.cos(a), np.sin(b) * np.sin(a)])
        u = np.cross(d, [0, 1, .01])
        u /= np.linalg.norm(u)
        p = np.stack([(X - c) @ u * s + r / 2, (X - c) @ np.cross(d, u) * s + r / 2, 60 - (X - c) @ d], 1)
        z = raster(p, F, r, r)[2]
        x, y = np.clip(p[:, :2].astype(int), 0, r - 1).T
        w = np.maximum(N @ d, 0)
        sees += w * (p[:, 2] - z[y, x] < .22)
        all_ += w
    return sees / all_


def smooth(a, F, rounds, k=.5):
    """mean with the neighbours along the surface"""
    n, i, j = len(a), np.concatenate([F, F[:, [1, 2, 0]]]).ravel(), np.concatenate([F[:, [1, 2, 0]], F]).ravel()
    A = sp.csr_matrix((np.ones(len(i)), (i, j)), (n, n))
    d = np.maximum(np.asarray(A.sum(1)).ravel(), 1)
    for _ in range(rounds):
        a = (1 - k) * a + k * (A @ a) / d
    return a


def graph(X, F):
    """edge lengths as a sparse matrix, for ways along the skin"""
    e = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
    w = np.linalg.norm(X[e[:, 0]] - X[e[:, 1]], axis=1) + 1e-6
    return sp.csr_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(X), len(X)))


def curvature(X, F):
    """bend of the skin per mm / .35, smoothed: tells the shader how far light spreads inside"""
    N, a, b = normals(X, F), F.ravel(), F[:, [1, 2, 0]].ravel()
    d = X[b] - X[a]
    k = abs(((N[b] - N[a]) * d).sum(1)) / ((d ** 2).sum(1) + 1e-8)
    s = np.bincount(a, k, len(X)) + np.bincount(b, k, len(X))
    s /= np.maximum(np.bincount(a, minlength=len(X)) + np.bincount(b, minlength=len(X)), 1)
    return smooth(s, F, 4, .6) / 10 / .35


def ear(X):
    """how far a point stands out of the smooth side of the head, with the bowl inside the outline: 0-1"""
    o = np.zeros(len(X))
    for side in (1, -1):
        x, y, z = X[:, 0] * side, X[:, 1], X[:, 2]
        box = (x > 4) & (y > -5) & (y < 4.6) & (z > -3.8) & (z < 3.4)
        ring = box & ~((y > -4.4) & (y < 4) & (z > -3.1) & (z < 2.6))
        base = lambda k: np.stack([np.ones(k.sum()), y[k], z[k], y[k] ** 2, z[k] ** 2, y[k] * z[k]], 1)
        w = np.ones(ring.sum())
        for _ in range(12):
            c = np.linalg.lstsq(base(ring) * w[:, None], x[ring] * w, rcond=None)[0]
            w = 1 / (1 + ((x[ring] - base(ring) @ c) / .25) ** 2)
        t = fade(x[box] - base(box) @ c, .1, .5) * np.clip((z[box] + 3.3 - .4 * np.clip(2 - y[box], 0, 9)) / .5 + .5, 0, 1)
        yz = np.stack([y[box], z[box]], 1)
        if (t > .6).sum() > 20:
            hull = ConvexHull(yz[t > .6]).equations
            t = np.maximum(t, .75 * fade(-(yz @ hull[:, :2].T + hull[:, 2]).max(1), .1, .55))
        o[box] = np.maximum(o[box], t)
    return o


def lids(A, S):
    """four weights round the eyes: wet rim, line of the lash roots, lid up to the crease, band under the lower lashes"""
    g, out = graph(S.V, S.F), np.zeros((len(S.V), 4))
    near = lambda pts: np.minimum(dijkstra(g, indices=pts, min_only=True, limit=2.5), 9)
    for e in A.eye.values():
        up, lo = near(e.loop[e.cu]), near(e.loop[e.cl])
        x = abs(S.V[:, 0])
        a, b = np.sort(abs(S.V[e.loop][:, 0]))[[0, -1]]
        middle = fade(x, a + .1, a + .55) * (1 - fade(x, b - .05, b + .35))
        upper = fade(lo - up, -.03, .08)
        d = np.minimum(up, lo)
        out[:, 0] = np.maximum(out[:, 0], 1 - fade(d, .015, .085))
        out[:, 1] = np.maximum(out[:, 1], np.exp(-((up - .06) / .055) ** 2) * upper * middle)
        out[:, 2] = np.maximum(out[:, 2], fade(up, .06, .14) * (1 - fade(up, .42, .72)) * upper * middle)
        out[:, 3] = np.maximum(out[:, 3], fade(lo, .05, .12) * (1 - fade(lo, .18, .5)) * (1 - upper) * middle)
    return out


def lips(A, S, head):
    """red of the lips (0-1), place across the lip (0 where the lips touch, 1 at the border), upper 0 or lower 1"""
    m, V, n = A.mouth, head['V'], S.n
    row, out = np.arange(len(m.ring)) - m.r0, np.zeros((n, 3))
    line = (V[head['mp_tri']] * head['mp_bary'][..., None]).sum(1)
    for part, low, border in ((m.up, 0, LIP_OUT_UP), (m.lo, 1, LIP_OUT_LO)):
        i, k = m.ring[:, part], np.linspace(0, len(border) - 1, 200)
        edge = np.stack([np.interp(k, np.arange(len(border)), line[border, c]) for c in range(3)], 1)
        X = V[i]
        seam, to_edge = cKDTree(X[row == 6][0]).query(X)[0], cKDTree(edge).query(X)[0]
        j = np.abs(X[..., :1] - edge[:, 0]).argmin(-1)
        over = (X[..., 1] - edge[j, 1]) * (-1 if low else 1)                    # above the upper border or below the lower one
        inside = np.where(over > 0, -to_edge, to_edge)
        inside = np.where(np.abs(X[..., 0] - edge[j, 0]) > .1, -to_edge, inside)
        inside[row < 6] = 1
        out[i, 0] = np.maximum(out[i, 0], fade(inside, -.06, .05))
        out[i, 1] = np.where((row < 6)[:, None], 0, np.where(inside < 0, 1, seam / np.maximum(seam + to_edge, 1e-3)))
        out[i, 2] = low
    return S.M @ out


def lip_tint(P, red, uv, look):
    """factor that brings the lips of the picture to the measured ratio lips : skin; 1 when they are right already"""
    im = cv2.imread(P.w('tex', 'face_albedo.png'))
    if im is None or not look.get('lip') or (red > .95).sum() < 50:
        return [1., 1., 1.]
    at = np.clip((uv * im.shape[1::-1]).astype(int), 0, np.array(im.shape[1::-1]) - 1)
    near = (red < .01) & (np.abs(uv - uv[red > .95].mean(0)).max(1) < .12)
    mean = lambda q: np.median(unsrgb(im[at[q, 1], at[q, 0], ::-1] / 255.), 0)
    lip = np.array(look['lip'], float)
    # blood is never bluer than this
    most = lip[1] * (1.22 + .35 * np.clip((.2 - LUM @ np.array(look.get('skin', [.42, .25, .18]))) / .15, 0, 1))
    if lip[2] > most * 1.02:
        print(f'WARN  the lips were measured too blue ({lip[2]:.2f} of the skin, at most {most:.2f} is natural): the page uses {most:.2f};'
              ' see tune.pack.lip')
        lip[2] = most
    lip = np.array(P.tune('pack', 'lip', lip.tolist()), float)
    return np.clip(lip * mean(near) / np.maximum(mean(red > .95), 1e-3), .55, 1.25).round(3).tolist()


def profile(b):
    """distance of the eye's surface from its middle in steps of 3 degrees from the axis: a ball with a smooth bulge in front"""
    a = np.radians(np.arange(61) * 3.)
    top = b.rad[:3].max() - b.r
    q = np.radians(np.array([10., 18., 27.]))
    seen = np.clip((np.interp(q, np.linspace(0, np.pi, len(b.rad)), b.rad) - b.r) / top, .02, .98)
    k = np.sqrt(np.median(-np.log(seen) / q ** 2))
    return b.r + top * np.exp(-(np.clip(k, 1.7, 2.8) * a) ** 2)


def gum_rows(V, F, row):
    """the triangles of the upper and the lower gum that stand right behind the lips; the tongue is left out"""
    polar = lambda X: (np.arctan2(X[..., 0], X[..., 2] - 5.2), np.hypot(X[..., 0], X[..., 2] - 5.2))
    both, mid, X = V[np.unique(np.concatenate(list(row.values())))], [V[np.unique(t), 1].mean() for t in row.values()], V[F].mean(1)
    a, r = polar(both)
    b, q = polar(X)
    reach = np.array([r[abs(a - x) < .12].max(initial=0) for x in b])
    good = (q > .84 * reach) & (X[:, 2] > 6)
    return dict(teeth_up=F[good & (X[:, 1] > np.mean(mid))], teeth_lo=F[good & (X[:, 1] <= np.mean(mid))])


def teeth_wall(V, F):
    """outer face of one row of teeth and its gum as a table: radius from the middle of the arch
    by angle and height, so that the lips can stay in front"""
    c = np.array([0., 5.2])
    c[0] = V[np.unique(F), 0].mean()
    k = np.random.default_rng(5).dirichlet([1, 1, 1], (len(F), 12))
    X = np.concatenate([V[np.unique(F)], np.einsum('fkc,fcx->fkx', k, V[F]).reshape(-1, 3)])
    d = X[:, [0, 2]] - c
    y0, y1 = X[:, 1].min(), X[:, 1].max()
    na, ny, wide = 61, 41, 1.9
    a = np.round((np.arctan2(d[:, 0], d[:, 1]) / wide + 1) / 2 * (na - 1)).astype(int)
    y = np.round((X[:, 1] - y0) / (y1 - y0) * (ny - 1)).astype(int)
    R, ok = np.zeros((ny, na)), (a >= 0) & (a < na)
    np.maximum.at(R, (y[ok], a[ok]), np.hypot(*d[ok].T))
    R = np.where(R > 0, R, maximum_filter(R, 5))
    return R, dict(c=c.tolist(), wide=wide, y=[float(y0), float(y1)], w=float(abs(d[:, 0]).max()), d=float(d[:, 1].max()))


# ---------- moods as slider values ----------
def starts(z, A, V, defs, gap):
    """slider values that come closest to each mood, left and right.
    The mood itself stays exact: the page adds only the difference to these"""
    ex, E = [str(n) for n in z['ex_names']], z['ex']
    use = [i for i, n in enumerate(ex) if not n.startswith('eyeLook')]
    B = np.stack([E[i][:9409].astype(float).ravel() for i in use], 1)
    ridge, moods, out = np.sqrt((B ** 2).sum(0).mean()) * .25, json.load(open(os.path.join(ASSETS, 'moods.json'))), {}
    for m, name in enumerate(map(str, z['names'])):
        y, x = z['D'][m][:9409].astype(float).ravel(), np.zeros(len(ex))
        if abs(y).max() > 1e-3:
            no = moods.get(name, {}).get('not', [])
            j = [q for q, i in enumerate(use) if not any(ex[i].startswith(k) for k in no)]
            x[[use[q] for q in j]] = nnls(np.vstack([B[:, j], np.eye(len(j)) * ridge]), np.r_[y, np.zeros(len(j))])[0]
        rows = []
        for i, s in enumerate('LR'):
            g = lambda n: x[ex.index(n)] if n in ex else x[ex.index(f'{n}_{s}')]
            up, jaw, r = min(g('browInnerUp'), g('browOuterUp')), g('jawOpen'), gap(V + z['D'][m])[i] / gap(V)[i]
            wide = gap(V + E[ex.index('eyeWide_' + s)])[i] / gap(V)[i] - 1
            v = dict(browUp=up - g('browDown'), browIn=g('browInnerUp') - up, browOut=g('browOuterUp') - up, squint=g('eyeSquint'),
                     lid=r - 1 if r < 1 else min(1, (r - 1) / max(wide, .05)), smile=g('mouthSmile') - g('mouthFrown'),
                     wide=g('mouthStretch'), upper=g('mouthUpperUp'), lower=g('mouthLowerDown'),
                     pucker=g('mouthPucker'), round=g('mouthFunnel'),
                     mouthX=g('mouthLeft') - g('mouthRight'), press=g('mouthPress'), rollU=g('mouthRollUpper'), rollL=g('mouthRollLower'),
                     pushU=g('mouthShrugUpper'), seal=min(g('mouthClose'), jaw) / 1.35, chin=g('mouthShrugLower') - jaw / 1.08,
                     chinX=g('jawLeft') - g('jawRight'), chinZ=g('jawForward'), cheek=g('cheekSquint'), puff=g('cheekPuff'),
                     dimple=g('mouthDimple'), sneer=g('noseSneer'))
            rows.append({d['id']: float(np.clip(v[d['id']], d['min'], d['max'])) for d in defs if abs(v.get(d['id'], 0)) > .035})
        out[name] = {k: [round(q.get(k, 0), 2) for q in rows] for d in defs for k in [d['id']] if any(k in q for q in rows)}
    return out


# ---------- hair ----------
def shade(P, W, V, N, cell=.16, rays=22):
    """how open every second point of a strand lies between the other hairs, 0-1: density on a grid, looked through in 22 directions"""
    lo, hi = P.reshape(-1, 3).min(0) - 1, P.reshape(-1, 3).max(0) + 1
    size = np.ceil((hi - lo) / cell).astype(int) + 1
    D, a, b = np.zeros(size, np.float32), P[:, :-1], P[:, 1:]
    area = np.linalg.norm(b - a, axis=2) * (W[:, :-1] + W[:, 1:]) / 2 / cell ** 3
    for t in (.17, .5, .83):
        i = np.floor((a + (b - a) * t - lo) / cell).astype(int).reshape(-1, 3)
        np.add.at(D, tuple(i.T), (area / 3).ravel())
    D = gaussian_filter(D, .7)
    grid, tree = np.stack(np.meshgrid(*map(np.arange, size), indexing='ij'), -1).reshape(-1, 3) * cell + lo, cKDTree(V)
    j = tree.query(grid, workers=4)[1]
    D.reshape(-1)[((grid - V[j]) * N[j]).sum(1) < -.05] = 6                      # the head itself lets no light through
    X = P[:, ::2].reshape(-1, 3)
    n, i = N[tree.query(X, workers=4)[1]], np.arange(rays) + .5
    up, turn = np.arccos(1 - 2 * i / rays), np.pi * (1 + 5 ** .5) * i
    steps, light, all_ = np.array([.12, .24, .4, .6, .85, 1.15, 1.5, 2, 2.7, 3.5]), 0, 0
    for u in np.stack([np.cos(turn) * np.sin(up), np.cos(up), np.sin(turn) * np.sin(up)], 1):
        w = np.clip(n @ u * .5 + .55, 0, None)
        thick = sum(map_coordinates(D, ((X + u * s - lo) / cell).T, order=1, mode='constant') * d for s,
            d in zip(steps, np.diff(np.r_[0, steps])))
        light, all_ = light + w * np.exp(-thick), all_ + w
    O, k = (light / all_).reshape(len(P), -1), P.shape[1]
    f = np.clip(np.arange(k) / 2, 0, O.shape[1] - 1)
    i = np.minimum(f.astype(int), O.shape[1] - 2)
    return O[:, i] * (1 - (f - i)) + O[:, i + 1] * (f - i)


def near_tone(X, C, cell=.45):
    """brightness of the hair around each strand (mean of tone^.8 in cells, square root): a strand thinner than a pixel takes this tone"""
    q = np.floor((X - X.min(0)) / cell).astype(int) + 1
    size, t = q.max(0) + 2, np.power(C @ LUM, .8)
    s, w = np.zeros(size), np.zeros(size)
    np.add.at(s, tuple(q.T), t)
    np.add.at(w, tuple(q.T), 1)
    s, w = gaussian_filter(s, .7), gaussian_filter(w, .7)
    return np.sqrt(np.clip(s[tuple(q.T)] / np.maximum(w[tuple(q.T)], 1e-6), 0, 1))


def hair(P, K, S, point, light):
    """strands per group, shuffled so that the first m are an even thinning, as whole numbers inside the box of their group"""
    H, N, rng, groups = np.load(P.w('hair.npz')), normals(S.V, S.F), np.random.default_rng(1), []
    first = np.full(len(S.V), -1)
    first[point[::-1]] = np.arange(len(point))[::-1]                            # one drawn point for every point of the skin
    for g, name in enumerate(GROUPS):
        i = np.where(H['group'] == g)[0]
        if not len(i):
            continue
        most = P.tune('pack', 'strands', 60000 if light else 110000) if g == 0 else len(i)
        i = rng.permutation(i)[:most]
        X, W, C0, C1 = H['P'][i].astype(float), H['W'][i].astype(float), H['C0'][i].astype(float), H['C1'][i].astype(float)
        lo, hi, wide, k = X.reshape(-1, 3).min(0) - .01, X.reshape(-1, 3).max(0) + .01, W.max(), f'h{g}.'
        out = shade(X, W, S.V[:S.n], N[:S.n]) if g in (0, 3) else np.ones(W.shape)
        put = lambda n, a, t: K.add(k + n, a, t, 'hair')
        groups.append(dict(name=name, count=len(i), points=X.shape[1], box=[lo.tolist(), hi.tolist()], wmax=float(wide),
                           pos=put('pos', (X - lo) / (hi - lo) * 65535 + .5, 'u16'), width=put('w', u8(W / wide), 'u8'),
                           c0=put('c0', u8(np.sqrt(C0)), 'u8'), c1=put('c1', u8(np.sqrt(C1)), 'u8'), tone=put('tone',
                               u8(near_tone(X[:, 6], (C0 + C1) / 2)), 'u8'),
                           tri=put('tri', first[H['tri'][i]], 'u32'), bary=put('b', u8(H['bary'][i]), 'u8'), open=put('open', u8(out),
                               'u8')))
    return groups


# ---------- pictures ----------
def pad(im, uv, F):
    """fill everything outside the used part of a map with the nearest used colour, so that no line shows where two maps meet"""
    h, w = im.shape[:2]
    used = np.zeros((h, w), np.uint8)
    for t in np.round(uv[F] * [w * 16, h * 16] - 8).astype(np.int32):
        cv2.fillConvexPoly(used, t, 255, shift=4)
    used = cv2.erode(used, np.ones((3, 3), np.uint8), borderValue=255)
    if not used.any():
        return im
    _, near = cv2.distanceTransformWithLabels(255 - used, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    at = np.zeros(near.max() + 1, np.int64)
    at[near[used > 0]] = np.flatnonzero(used)
    return im.reshape(h * w, -1)[at[near]].reshape(im.shape)


def picture(P, page, T, name, src, size, srgb, quality=92, chart=None):
    """one texture as JPEG without colour thinning; a missing source is left out. chart = (uv, triangles) of the map, for the padding"""
    im = src if isinstance(src, np.ndarray) else cv2.imread(P.w('tex', src), 1)
    if im is None:
        return
    if max(im.shape[:2]) > size:
        im = cv2.resize(im, (size, round(im.shape[0] * size / im.shape[1])), interpolation=cv2.INTER_AREA)
    if chart:
        im = pad(im, *chart)
    file = f'tex/{name}.jpg'
    cv2.imwrite(os.path.join(page, 'data', file), im, [cv2.IMWRITE_JPEG_QUALITY, quality, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, 0x111111])
    T[name] = dict(file=file, srgb=srgb, size=im.shape[0])


def pictures(P, page, light, charts):
    """all maps: colour, relief with roughness in blue, paint under the hair, eyes. charts = (uv, triangles) of the face and of the head"""
    T, big = {}, 2048 if light else P.tune('pack', 'face_map', 4096)
    skin = 'face_browless.png' if os.path.exists(P.w('tex', 'face_browless.png')) else 'face_albedo.png'
    for tile, size, src, chart in (('face', big, skin, charts[0]), ('head', min(big, 2048), 'head_albedo.png', charts[1])):
        picture(P, page, T, tile + '_albedo', src, size, True, chart=chart)
        n = cv2.imread(P.w('tex', tile + '_normal.png'), 1)
        if n is not None:
            r = cv2.imread(P.w('tex', tile + '_rough.png'), 0)
            r = np.full(n.shape[:2], 143, np.uint8) if r is None else cv2.resize(r, n.shape[1::-1], interpolation=cv2.INTER_AREA)
            picture(P, page, T, tile + '_relief', np.dstack([r, n[..., 1], n[..., 2]]), size, False, 93, chart)
        picture(P, page, T, tile + '_scalp', tile + '_scalp.png', 1024, False, 88, chart)
    for s in 'LR':
        picture(P, page, T, 'iris_' + s, f'iris_{s}.png', 1024, True, 94)
        picture(P, page, T, 'sclera_' + s, f'sclera_{s}.png', 1024, True, 94)
    return T


def wear(P, K):
    """glasses and bust: plain meshes with a part number per point; colours and lift come from wear.json"""
    if not os.path.exists(P.w('wear.npz')):
        return [], {}
    z, info, items, meshes = np.load(P.w('wear.npz')), json.load(open(P.w('wear.json'))), [], {}
    for name in [k[:-2] for k in z.files if k.endswith('_V')]:
        V, F = z[name + '_V'], z[name + '_F']
        F = tris(F) if F.shape[1] == 4 else F
        part = z[name + '_part'] if name + '_part' in z.files else np.zeros(len(V))
        # part number per triangle: split the points between the parts
        if len(part) == len(F) != len(V):
            key, inv = np.unique(np.stack([F.ravel(), np.repeat(part, 3)], 1), axis=0, return_inverse=True)
            V, part, F, uv = V[key[:, 0]], key[:, 1], inv.reshape(-1, 3), z[name + '_UV'][key[:, 0]] if name + '_UV' in z.files else None
        else:
            uv = z[name + '_UV'] if name + '_UV' in z.files and len(z[name + '_UV']) == len(V) else None
        mesh = dict(pos=K.add(name + '.pos', V, 'f32'), idx=K.add(name + '.idx', F, 'u32'), part=K.add(name + '.part', part, 'u8'))
        if uv is not None:
            mesh['uv'] = K.add(name + '.uv', uv, 'f32')
        meshes[name] = mesh
        items.append(dict({k: v for k, v in info.get(name, {}).items()}, name=name, mesh=name, lift=info.get(name, {}).get('lift', {})))
    return items, meshes


# ---------- the step ----------
def movement(K, morphs, name, mesh, D):
    """one movement as the points that move more than 2 micrometres and their way in whole numbers"""
    i = np.where(abs(D).max(1) > 2e-4)[0]
    if len(i):
        s, k = float(abs(D[i]).max()) / 32767, len(morphs)
        morphs.append(dict(name=name, mesh=mesh, idx=K.add(f'm{k}.idx', i, 'u32' if i[-1] > 65535 else 'u16'),
                           d=K.add(f'm{k}.d', np.round(D[i] / s), 'i16'), scale=s))


def build(P, page, light):
    """write page/data: geometry, movements, hair, pictures and pack.json; returns the description"""
    ict, head, z = P.ict(), P.head(), np.load(P.w('moods.npz'))
    A, V, K, vt = Anatomy(ict), head['V'], Pack(), ict['vt'].astype(float)
    if not np.isfinite(V).all():
        raise Stop('the head holds numbers that are not finite: run the step head again')
    f, ft, mat = ict['f'], ict['ft'], ict['mat']
    S = Fine(f[mat < 2], ft[mat < 2], vt, mat[mat < 2], V)
    G = Fine(f[mat == 2], ft[mat == 2], vt, np.zeros((mat == 2).sum(), int), V)      # gums and tongue: the tip is seen as an outline
    row = {n: tris(f[(mat == 3) & (f[:, 0] >= s.start) & (f[:, 0] < s.stop)]) for n, s in (('teeth_up', TEETH_UP), ('teeth_lo', TEETH_LO))}

    # openness with the mouth closed and open, for skin, gums and teeth together
    ex, E, n = [str(q) for q in z['ex_names']], z['ex'], len(S.V)
    m = len(G.V)
    every = np.concatenate([S.F, G.F + n] + [t + n + m for t in row.values()])
    ao = [openness(np.concatenate([S.up(X), G.up(X), X]), every) for X in (V, V + .55 * E[ex.index('jawOpen')])]
    ao = np.stack([np.r_[smooth(a[:n], S.F, 2), smooth(a[n:n + m], G.F, 1), a[n + m:]] for a in ao], 1)

    point, uv, quads, tile, own = S.corners(0)
    inside = np.zeros((S.n, 2))
    inside[POCKET, 0] = inside[SOCKET_L, 1] = inside[SOCKET_R, 1] = 1
    inside = S.M @ inside
    kind = np.where(own == 0, 0, np.where(inside[point, 1] > .4, 3, np.where(inside[point, 0] > .4, 2, 1)))
    order = np.concatenate([np.where(tile == t)[0] for t in (0, 1)])
    halves = lambda q: np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    idx = np.concatenate([halves(quads[order][tile[order] == t]) for t in (0, 1)])
    lip = lips(A, S, head)
    mesh = lambda name, **a: {k: K.add(f'{name}.{k}', v, t) for k, (v, t) in a.items()}
    skin = mesh('skin', pos=(S.V[point], 'f32'), uv=(uv, 'f32'), idx=(idx, 'u32'), weld=(point, 'u32'), ao=(u8(ao[point]), 'u8'),
                region=(u8(region(S.V)[point]), 'u8'), lid=(u8(lids(A, S)[point]), 'u8'), tile=(kind, 'u8'),
                extra=(u8(np.stack([ear(S.V), curvature(S.V, S.F)], 1)[point]), 'u8'), lip=(u8(lip[point]), 'u8'))
    count = int((tile == 0).sum()) * 6
    skin['groups'] = [dict(tile=0, start=0, count=count), dict(tile=1, start=count, count=len(idx) * 3 - count)]
    gp, guv, gq, *_ = G.corners(2)
    tongue = (guv[:, 1] > .53) & (guv[:, 0] + .01 > np.where(guv[:, 1] < .82, .475 + (.82 - guv[:, 1]) * .95, .475 + (guv[:, 1] - .82)
        * .62))
    meshes = dict(skin=skin, gums=mesh('gums', pos=(G.V[gp], 'f32'), uv=(guv, 'f32'), idx=(halves(gq), 'u32'), weld=(gp, 'u32'),
                                       ao=(u8(ao[n + gp]), 'u8'), part=(tongue, 'u8')))
    pts, arch, gum = {}, {}, gum_rows(V, tris(f[mat == 2]), row)
    for k, t in row.items():
        pts[k], q = np.unique(t, return_inverse=True)
        meshes[k] = mesh(k, pos=(V[pts[k]], 'f32'), idx=(q.reshape(-1, 3), 'u32'), ao=(u8(ao[n + m + pts[k]]), 'u8'))
        wall, arch[k[6:]] = teeth_wall(V, np.concatenate([t, gum[k]]))
        arch[k[6:]].update(map=K.add(k + '.wall', wall, 'f32'), size=list(wall.shape))

    # movements: 53 shapes, moods, blink half-way, blink on top of a mood
    morphs = []
    for name, D in ([('ex.' + e, E[i]) for i, e in enumerate(ex)] + [(f'mid.{s}', z['blink_mid'][i]) for i, s in enumerate('LR')]
                    + [(f'{a}.{q}', z[b][i]) for a, b in (('mood', 'D'), ('fix', 'blink_fix')) for i,
                        q in enumerate(map(str, z['names']))]):
        if name != 'mood.neutral':
            movement(K, morphs, name, 'skin', S.up(D)[point])
            movement(K, morphs, name, 'gums', G.up(D)[gp])
            for k in row:
                movement(K, morphs, name, k, D[pts[k]])

    mid = {s: (e.loop[e.cu[len(e.cu) // 3:2 * len(e.cu) // 3 + 1]], e.loop[e.cl[len(e.cl) // 3:2 * len(e.cl) // 3 + 1]]) for s,
        e in A.eye.items()}
    gap = lambda X: [float(X[mid[s][0], 1].mean() - X[mid[s][1], 1].mean()) for s in 'LR']
    defs, texts = json.load(open(os.path.join(ASSETS, 'sliders.json'))), json.load(open(os.path.join(ASSETS, 'moods.json')))
    start, names = starts(z, A, V, defs['sliders'], gap), [str(q) for q in z['names']]
    order = [k for k in texts['order'] if k in names] + [k for k in names if k not in texts['order'] and texts.get(k,
        {}).get('use') != 'helper']
    moods = [dict(key=k, label=texts.get(k, {}).get('label', k.capitalize()), morph='mood.' + k, source=str(z['source'][i]), start=start[k],
                  gaze={s: [round(float(q), 2) for q in z['gaze'][i, j]] for j, s in enumerate('LR')}, gap=[round(q, 3)
                      for q in gap(V + z['D'][i])],
                  fixed=bool(abs(z['blink_fix'][i]).max() > 1e-3)) for k in order for i in [names.index(k)]]
    look, eyes, full = P.look(), {}, gap(V)
    look['lipTint'] = lip_tint(P, np.where(own == 0, lip[point, 0], .5), uv, look)
    at = {int(p): i for i, p in reversed(list(enumerate(point)))}
    for i, s in enumerate('LR'):
        b, e = Ball(A, V, s), A.eye[s]
        shut = gap(V + E[ex.index('eyeBlink_' + s)])[i]
        if np.linalg.norm(b.c - head['eye_c'][i]) > .15:
            off = np.linalg.norm(b.c - head['eye_c'][i])
            print(f'WARN  eye {s}: its centre in head.npz lies {off:.2f} cm from the eye mesh; the page uses the mesh')
        eyes[s] = dict(c=b.c.tolist(), r=b.r, irisR=float(head['iris_r'][i]), irisZ=b.r * 1.603 / 1.552,
            pupil=float(look.get('pupil', .34)), axis=b.axis.tolist(),
                       profile=K.add(f'eye.{s}', profile(b), 'f32'), full=float(np.clip(full[i] / max(full[i] - shut, .05), .9,
                           1.15)), gap=full[i],
                       up=[at[int(p)] for p in e.loop[e.cu]], lo=[at[int(p)] for p in e.loop[e.cl]],
                       tex=dict(iris='iris_' + s, sclera='sclera_' + s))
    lm = ict['lm']
    T = pictures(P, page, light, [(uv, idx[:count // 3]), (uv, idx[count // 3:])])
    items, more = wear(P, K)
    guesses = json.load(open(P.w('guesses.json'))) if os.path.exists(P.w('guesses.json')) else {}
    J = dict(version=1, stamp=head['stamp'], built=datetime.datetime.now().isoformat(timespec='seconds'), units='cm', arrays=K.arrays,
        meshes={**meshes, **more},
             morphs=morphs, moods=moods, sliders=defs['sliders'], sliderGroups=defs['groups'], eyes=eyes,
             jaw=dict(pivot=[0, -.547, 1.819], axis=[1, 0, 0], tooth=int(np.argmax(V[pts['teeth_lo'], 2]))), teethArch=arch,
             lips=dict(up=at[int(lm[62])], lo=at[int(lm[66])]), neck=dict(pivot=[0, -4, -1.5], fade=[-6.4, -12.4]), wear=items, look=look,
             light=dict(sets=['Studio', 'Window', 'Evening', 'Camera'], room=look.get('sh', [])), textures=T,
             camera=dict(target=[0, 1, 3], dist=42, fov=30), hair=dict(groups=hair(P, K, S, point, light)),
             meta=dict(name=P.j.get('name', ''), guesses=guesses, measured=look.get('measured', {}), poster=''))
    J['buffers'] = {}
    for k, b in K.buf.items():
        with open(os.path.join(page, 'data', k + '.bin'), 'wb') as file:
            file.write(b)
        J['buffers'][k] = dict(file=k + '.bin', bytes=len(b))
    with open(os.path.join(page, 'data', 'pack.json'), 'w') as file:
        json.dump(J, file, separators=(',', ':'))
    return J


def smoke(P, page):
    """start the finished page without a window, on a desktop and on a phone, and take the pictures Claude looks at"""
    shots = []
    for size, phone in (((1280, 800), False), ((390, 844), True)):
        with serve(page) as url, Browser(size, phone) as b:
            try:
                took = b.open(url)
            except RuntimeError as e:
                raise Stop('the page does not start: ' + str(e)[:1500], 'see references/page.md, section "When the page does not start"')
            b.ev('new Promise(r => setTimeout(r, 900))')
            f = P.w('sheets', f'_pack{len(shots)}.png')
            b.shot(f)
            shots.append(cv2.imread(f))
            os.remove(f)
            if b.errors or b.requests:
                raise Stop('the page reports errors: ' + '; '.join(b.errors + b.requests)[:1500])
            print(f'      page {"phone" if phone else "desktop"}: ready after {took} s')
    P.sheet('pack', [shots])


def match_photos(P, page, J):
    """draws the finished page like some of the photos, measures hair and lips beside the cheek and writes the corrections into pack.json"""
    import compare
    if not os.path.exists(P.w('cams.npz')):
        return
    with serve(page) as url, Browser((800, 800)) as b:
        b.open(url)
        D, scalp = compare.Page(P, b), any(g['name'] == 'scalp' for g in J['hair']['groups'])
        lips_ = compare.lip_dye(P, D) if P.tune('pack', 'lip', None) is None else None
        dye, was = compare.hair_dye(P, D) if scalp else (None, None)
    if lips_ is not None:
        lip = J['look'].get('lip') or [1, .6, .65] # a cold lamp from below makes lips blue in the photo: not here
        lips_[2] = min(lips_[2], 1.05 * lip[1] * lips_[1] / min(lip[2], 1.22 * lip[1]))
        J['look']['lipTint'] = [round(float(q), 3) for q in np.clip(J['look']['lipTint'] * lips_, .5, 1.3)]
        print(f'      lips beside the cheek corrected by {np.round(lips_, 2).tolist()} (red, green, blue)')
    if dye is not None:
        J['look']['hairDye'] = [round(float(q), 3) for q in dye]
        print(f'      hair beside the cheek was {was:+.0%} light against the photos, corrected by {dye[1]:.2f}')
    elif scalp:
        print('      hair: no two frames show hair and cheek well enough to compare its brightness')
    with open(os.path.join(page, 'data', 'pack.json'), 'w') as file:
        json.dump(J, file, separators=(',', ':'))


def assemble(P, page, light):
    """a complete page folder with fresh data; returns the description of the data"""
    shutil.rmtree(page, ignore_errors=True)
    shutil.copytree(os.path.join(ASSETS, 'page'), page)
    os.makedirs(os.path.join(page, 'data', 'tex'))
    return build(P, page, light)


def run(P, o):
    """build in page.next, test, then take the place of page"""
    P.need(*NEEDS)
    P.same_head('moods.npz', 'hair.npz')
    page = P.p('page.next')
    J = assemble(P, page, getattr(o, 'light', False))
    if getattr(o, 'no_test', False):
        print('      the page was not started (--no-test)')
    elif chrome():
        match_photos(P, page, J)
        smoke(P, page)
    else:
        print('WARN  the page was not tested: no Chrome, Chromium or Edge')
    shutil.rmtree(P.p('page'), ignore_errors=True)
    os.replace(page, P.p('page'))
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(P.p('page')) for f in fs) / 1e6
    s = J['arrays'][J['meshes']['skin']['pos']]['shape'][0]
    print(f"      {s} skin points, {len(J['morphs'])} movements, {sum(g['count'] for g in J['hair']['groups'])} strands, {size:.0f} MB")
    print('NEXT  face3d.py serve, then face3d.py compare')
