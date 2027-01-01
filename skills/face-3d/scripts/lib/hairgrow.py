"""Growing hair: fields on the skull (coverage, height, direction), short hair that keeps a height over the skin, long hair that hangs
inside a hull."""
import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, label, map_coordinates
from scipy.spatial import cKDTree
import strands as st
from core import project
from hairseen import bilin, parallel
from strands import KP, at, fade, tangent, unit


# ---------- the fields that the strands follow
class Fields:
    """carrier points on the smooth skull with everything a hair needs to know at its place"""

    def __init__(s, S, a, H):
        rng = np.random.default_rng(5)
        k = np.where((S.zone['ear'] < .25) & ((a > .02) | (S.zone['can'] > .2) | (S.zone['usual'] > .2)))[0]
        k = k[rng.permutation(len(k))[:30000]]
        s.S, s.k, s.X, s.n, s.gen = S, k, S.X[k], S.Ns[k], S.gen[k]
        s.tree = cKDTree(s.X)
        s.d, s.i = s.tree.query(s.X, k=120, workers=4)
        s.a, s.H = a[k], H[k]
        s.edge = cKDTree(S.X[a > .5]) if (a > .5).any() else None
        s.bare = cKDTree(S.X[(a < .5) & (S.zone['ear'] < .5)])
        s.out = np.where(s.a > .5, 0, s.edge.query(s.X, workers=4)[0]) if s.edge else np.full(len(k), 9.)
        s.top = fade(s.n[:, 1], .42, .62)
        s.down = fade(-s.n[:, 1], -.35, .15) * fade(s.gen[:, 1], 7, 4)
        hairy = np.where(s.out < .05)[0]
        if len(hairy) > 20:                                                     # beside the hair its height is that of its edge
            d, j = cKDTree(s.X[hairy]).query(s.X, k=12)
            w = 1 / (d + .1) ** 2
            s.H = np.where(s.out < .05, s.H, (w * s.H[hairy][j]).sum(1) / w.sum(1))

    def smooth(s, v, r):
        """average over the neighbours within about r cm"""
        w = np.exp(-(s.d / r) ** 2)
        return ((w[..., None] if v.ndim > 1 else w) * v[s.i]).sum(1) / (w.sum(1)[:, None] if v.ndim > 1 else w.sum(1))

    def read(s, X, *arrays, k=5):
        """values of fields at other places"""
        d, i = s.tree.query(X, k=k, workers=4)
        w = 1 / (d + .05) ** 2
        w /= w.sum(1, keepdims=True)
        return [((w[..., None] if a.ndim > 1 else w) * a[i]).sum(1) for a in arrays]

    def ground(s, q, k=5):
        """nearest place on the smooth skull, normal"""
        d, i = s.S.st.query(q, k=k, workers=4)
        w = 1 / (d + .02) ** 2
        w /= w.sum(1, keepdims=True)
        X, N = s.S.st.data, s.normals
        n = unit((w[..., None] * N[i]).sum(1))
        return q - ((q - (w[..., None] * X[i]).sum(1)) * n).sum(1, keepdims=True) * n, n

    @property
    def normals(s):
        """normals of the smooth skull in the order of its search tree"""
        if not hasattr(s, '_n'):
            s._n = s.S.Ns[np.where(s.S.zone['ear'] < .3)[0]]
        return s._n


def flow(X, n, gen, whorl, front, part=None, sweep=0.):
    """the usual run of hair: away from the whorl, to the front (or back, or aside) on top, back and down at the sides, down at the nape"""
    v = lambda a, b, c: tangent(np.stack([np.broadcast_to(np.asarray(q, float), (len(X),)) for q in (a, b, c)], 1), n)
    x, y, z = gen.T
    ttop = np.maximum(fade(n[:, 1], .42, .62), fade(n[:, 1], .05, .26) * fade(z, -2, 1.5) * (1 - fade(abs(x), 4.6, 6))
                      * fade(y, 6, 7.5)) * fade(z, -6.2, -3.6)
    r = X - whorl
    near = np.exp(-(np.linalg.norm(r, axis=1) / 3.4) ** 2)[:, None]
    r = unit(tangent(r, n))
    top = unit(v(*front))
    if part is not None:                                                        # a parting: to both sides of it, away from it
        away = np.sign(x - part) * fade(abs(x - part), 0, .3)
        top = unit(unit(v(away, -.25, .15)) + .35 * top * (sweep != 0))
        near = near * .4
    nape = fade(-y, .5, 3.8) * (z < -3)
    side = unit(v(0, -1, 0) + v(0, 0, -1) * (fade(z, -4, -1) * (.25 + fade(z, -1, 4) * fade(y, 3.2, 6) + .5 * fade(y, 7, 10)))[:, None]
                + v(np.clip(x / 4, -1, 1) * .75, 0, 0) * nape[:, None])
    top = unit(top * (1 - near) + r * near)
    side = unit(side * (1 - .8 * near) + r * .8 * near)
    t = ttop[:, None]
    return unit(tangent(top * t + side * (1 - t), n)), ttop


FRONTS = dict(forward=(0, 0, 1.), left=(.5, 0, .8), right=(-.5, 0, .8), back=(0, 0, -1.), up=(0, 0, .15))


def direction(F, D, conf, tune, kind, notes):
    """joins the measured lines with the usual run: takes the whorl, parting and front that agree best with the lines, then gives every
    line its sense"""
    X, n, gen = F.X, F.n, F.gen
    up = np.clip(conf * 1.6, 0, 1) * (F.a > .5)
    move = X.mean(0) - gen.mean(0)
    seen_top = float((up * F.top).sum() / max(F.top.sum(), 1))
    given = tune('whorl', None)
    usual = np.array([.7, 0, -5.])
    whorls = [np.array(given, float)] if given else [np.array([x, 0, z]) for x in (-2, -.7, .7, 2) for z in (-6.2, -5, -3.8)]
    for w in whorls + [usual]:                                                  # onto the skull
        w[1] = w[1] or np.interp(w[2], [-7, -3], [10.5, 13]) + move[1]
    want, part = tune('front', 'auto'), tune('part', 'auto')
    fronts = [want] if want in FRONTS else ['forward', 'left', 'right', 'back']
    parts = [None] if part is None or part == 'none' else [float(part)] if part != 'auto' else [None]
    if part == 'auto' and kind == 'long' and want == 'auto':
        parts, fronts = [-4., -2.5, -1, 0., 1, 2.5, 4., None], ['back']
    tie = np.array(tune('tie', None) or [0, 9. + move[1], X[:, 2].min() - .6], float)
    best = None
    for w in whorls if seen_top > .1 or given else [usual]:
        for f in fronts:
            for p in parts:
                G, t = flow(X, n, gen, w, FRONTS[f], p)
                k = up * (t + .1) if kind != 'long' else up * (gen[:, 1] > 5)
                score = (k * (D * G).sum(1) ** 2).sum() / max(k.sum(), 1e-6)
                score -= .01 * np.linalg.norm(w - usual) + (.02 * abs(p) / 4 if p is not None
                                                            else .06 * (kind == 'long')) + .05 * (f == 'back')
                if best is None or score > best[0]:
                    best = score, w, f, p, G
    _, w, f, p, G = best
    if kind == 'tied':
        G = unit(tangent(tie - X, n))
    if seen_top < .15 and not given:
        notes.append('which way the hair on top runs (crown and top were not seen well)')
    D = D * np.where((D * G).sum(1) < 0, -1, 1)[:, None]
    for r in (1.2, .8, .5):                                                     # neighbours agree on the sense
        g = np.exp(-(F.d / r) ** 2) * np.maximum(up[F.i], .03)
        v = (g[..., None] * D[F.i]).sum(1) + .35 * g.sum(1, keepdims=True) * G
        D = np.where(((D * v).sum(1) < 0)[:, None], -D, D)
    g = np.exp(-(F.d / .42) ** 2) * up[F.i]
    c = np.clip(g.sum(1) / 3, 0, 1)[:, None] * (.35 if kind == 'tied' else 1)
    m = (g[..., None] * D[F.i]).sum(1) / np.maximum(g.sum(1), 1e-9)[:, None]
    T = unit(tangent(m * c + G * (.10 + .55 * (1 - c)), n))
    for _ in range(2):
        T = unit(tangent(F.smooth(T * (c + .05), .5), n))
    even = float(np.linalg.norm(m[F.a > .5], axis=1).mean()) if (F.a > .5).any() else 0.
    return T, dict(whorl=[round(float(q), 1) for q in w], front=f, part=p, top_seen=round(seen_top, 2), sure=round(even, 2),
                   tie=[round(float(q), 1) for q in tie])


# ---------- growing, short hair: a point on the skin and a height over it
def cells(R, area, total, rng, m=10):
    """groups of neighbouring roots -> middle strand of each group, group of every strand, random numbers shared by the group"""
    nc = int(np.clip(total / area, 4, len(R)))
    c = rng.permutation(len(R))[:nc]
    i = cKDTree(R[c]).query(R, workers=4)[1]
    return c, i, rng.standard_normal((nc, m))[i], rng.random((nc, 4))[i]


def roots(S, a, thin, count, rng, F, ramp=1.):
    """places where hairs start: even per cm2, in tufts, thinning out over the last centimetre before the hairline"""
    f = np.unique(S.skin.tri[a > .02], axis=0)
    tri, ba = st.scatter(S.V, f, count * 6, rng)
    R = at(S.V, tri, ba)
    d, i = S.tree.query(R, k=6, workers=4)
    w = 1 / (d + .04) ** 2
    w /= w.sum(1, keepdims=True)
    m, th = (w * a[i]).sum(1), (w * thin[i]).sum(1)
    tuft = rng.standard_normal(15000)[cKDTree(R[rng.permutation(len(R))[:15000]]).query(R, workers=4)[1]]
    big = rng.standard_normal(1500)[cKDTree(R[rng.permutation(len(R))[:1500]]).query(R, workers=4)[1]]
    di = F.bare.query(R, workers=4)[0] * (m > .5)
    soft = np.exp(-(di / 1.2) ** 2)
    p = fade(m + (.10 * tuft + .10 * big) * (.3 + .7 * soft), .22, .80) * th
    p *= 1 - .72 * ramp * (1 - fade(di + .25 * (.1 * tuft + .1 * big), 0, 1.))
    do = F.edge.query(R, workers=4)[0]
    # single fine hairs in front of the line
    fuzz = .22 * ramp * np.exp(-(do / .33) ** 2) * (do > .03) * (do < 1.) * (at(S.can, tri, ba) > .3)
    k = np.where(rng.random(len(R)) < np.maximum(p, fuzz))[0][:count]
    return tri[k], ba[k], R[k], di[k], np.clip(do[k] / .45, 0, 1) * (m[k] < .5)


def grow(S, F, T, L, a, thin, count, seed=11, width=.0074, curl=0., wave=1.6):
    """strands for hair up to about 6 cm: they follow the direction field, keep a share of the hair height, and come together in locks"""
    rng = np.random.default_rng(seed)
    KI = 30
    tri, ba, R, di, baby = roots(S, a, thin, count, rng, F)
    n = len(R)
    if n < 50:
        return st.empty()
    area = max(float((a > .5).sum()) * S.per, 20.)
    L0 = F.read(R, L)[0]
    t = fade(L0, 1.7, 2.9)                                                      # 0 = short hair that lies flat, 1 = longer hair in locks
    c1, i1, Z1, U1 = cells(R, .42, area, rng)
    c2, i2, Z2, U2 = cells(R, .030, area, rng)
    z, u = rng.standard_normal((n, 10)), rng.random((n, 6))
    mix = lambda j, one, two, own: one * Z1[:, j] + two * Z2[:, j] + own * z[:, j]
    both = lambda short, longer: short * (1 - t) + longer * t
    rim = np.exp(-(di / .8) ** 2)
    Ls = L0 * np.exp(both(mix(1, .09, .10, .13), mix(1, .13, .07, .09))) * (1 - rim * (1 - t) * (.20 + .35 * u[:, 3]))
    lam = np.clip(both(.60, .62) + both(.22, .30) * (U1[:, 0] - .5) * 2 + both(.15, .08) * Z2[:, 2] + both(.13, .06) * z[:, 2], .10, 1.12)
    fly = u[:, 0] < both(.010, .004)
    lam = np.where(fly, .95 + .22 * u[:, 1], lam)
    fine = (di < .9) & (u[:, 2] < .40 * np.exp(-(di / .55) ** 2)) | (baby > .05)
    Ls = np.where(fine, np.minimum(Ls, .35 * L0 + .6 * u[:, 3] * np.minimum(L0, 1.5)), Ls)
    lam = np.where(fine, lam * .45, lam)
    a0 = np.radians(both(mix(3, 6, 9, 9), mix(3, 11, 5, 3))) + np.radians(24) * z[:, 6] * fine
    kap = np.radians(both(mix(4, 6, 9, 12), mix(4, 24, 9, 5)))
    tip = np.radians(both(mix(5, 5, 12, 14), mix(5, 28, 14, 9))) * np.where(fly, 2.2, 1.)
    over = both(.10 + .35 * U2[:, 1] + .15 * u[:, 4], np.clip((.46 + .22 * Z1[:, 7] + .12 * Z2[:, 7]) * (.35 + 1.15 * u[:, 4] ** 1.4), .03,
                                                              1.1))
    drape = fade(F.read(R, F.down)[0], .3, .8)                                  # over ears, temples and nape the hair hangs over its edge
    over = over + drape * (.45 + .4 * u[:, 5]) * np.clip(L0 / 1.5, .2, 2.)
    rho = np.minimum(.55 + .25 * t, .25 * Ls + .05)                             # how soon a hair reaches its height
    q, nn = F.ground(R.copy())
    off = R - q
    O = np.zeros((n, KI, 3))
    O[:, 0] = R - nn * .02
    h, ds = np.zeros(n), Ls / (KI - 1)
    stop, live = np.full(n, KI - 1), np.ones(n, bool)
    D = F.read(R, T)[0]
    for k in range(1, KI):
        x1 = k / (KI - 1)
        Tn, Hq, do = F.read(q, T, F.H, F.out)
        D = unit(Tn * .75 + D * .25)
        fall = 1 - t + t * np.sqrt(np.clip(1 - (do / 1.3) ** 2, 0, 1))
        want = np.minimum(lam * Hq, Ls * both(.72, .80)) * (1 - np.exp(-ds * k / rho)) * fall
        dh = np.clip(want - h, -.93 * ds, .93 * ds)
        h = h + dh
        dt = np.sqrt(np.maximum(ds * ds - dh * dh, 1e-8))
        A = unit(tangent(D, nn))
        B = np.cross(nn, A)
        an = a0 * min(1, x1 * 3) + kap * (x1 - .35) + tip * np.clip((x1 - .55) / .45, 0, 1) ** 1.5
        q = q + (A * np.cos(an)[:, None] + B * np.sin(an)[:, None]) * dt[:, None]
        q, nn = F.ground(q)
        O[:, k] = q + nn * h[:, None] + off * (1 - x1)
        end = live & (k > 3) & (do > over)
        stop[end] = k
        live &= ~end
    f = np.maximum(stop / (KI - 1), .28)                                        # hairs that would run far past the edge end there
    x = np.linspace(0, 1, KP)[None] * f[:, None] * (KI - 1)
    j = np.minimum(x.astype(int), KI - 2)
    r = np.arange(n)[:, None]
    P = O[r, j] * (1 - (x - j))[..., None] + O[r, j + 1] * (x - j)[..., None]
    Ls = Ls * f
    free = fly | fine
    P = pull(P, R, c1, i1, both(.10 + .10 * Z1[:, 9], .55 + .16 * Z1[:, 9]).clip(0, .85) * (1 - .35 * u[:, 5] ** 2), 1.15, 1.1, Ls, free, t)
    P = pull(P, R, c2, i2, both(.60 + .18 * Z2[:, 9], .72 + .14 * Z2[:, 9]).clip(.1, .95) * (1 - .55 * u[:, 5] ** 3), .95, .32, Ls, free, t)
    if curl > .02:
        P = wind(P, curl * np.exp(.25 * Z1[:, 8]), wave * np.exp(.15 * Z1[:, 6]), Z1[:, 0] + .35 * Z2[:, 0], rng)
    U = np.linspace(0, 1, KP)[None]
    W = width * np.exp(.12 * z[:, 9])[:, None] * (1 - both(.55, .80)[:, None] * U ** 2.2) * np.where(fine, .62, 1.)[:, None]
    return dict(P=P, W=W, tri=tri, bary=ba, C0=np.zeros((n, 3)), C1=np.zeros((n, 3)), group=np.zeros(n, int))


def pull(P, R, c, i, amount, power, far, L, free, t):
    """hairs lean towards the middle hair of their group, more and more to the tip; long and short hairs are compared at the same length"""
    U = np.linspace(0, 1, KP)[None]
    g = P[c][i]
    ok = (np.linalg.norm(g[:, 0] - R, axis=1) < far) & ~free & ~free[c][i] & (abs(t - t[c][i]) < .45)
    x = np.clip(U / np.clip(L[c][i] / np.maximum(L, 1e-3), .2, 5)[:, None], 0, 1) * (KP - 1)
    a = np.minimum(x.astype(int), KP - 2)
    r = np.arange(len(P))[:, None]
    gg = g[r, a] * (1 - (x - a))[..., None] + g[r, a + 1] * (x - a)[..., None]
    return P + (gg - P) * ((amount * ok)[:, None] * U ** power)[..., None]


def wind(P, radius, wave, phase, rng):
    """curls: every strand winds round its own line, hairs of one lock wind alike"""
    tan = unit(np.gradient(P, axis=1))
    e1 = unit(np.cross(tan, np.array([.31, .17, .93])))
    e2 = np.cross(tan, e1)
    s = np.concatenate([np.zeros((len(P), 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1)
    wave = np.maximum(np.broadcast_to(wave, (len(P),)), s[:, -1] / 2.7)         # 12 points can carry two or three turns
    an = 6.283 * s / wave[:, None] + (phase * 2.2 + .5 * rng.standard_normal(len(P)))[:, None]
    am = np.minimum(radius, wave * .3)[:, None] * fade(s, .05, .8)
    return P + (am * np.cos(an))[..., None] * e1 + (am * np.sin(an))[..., None] * e2


def puff(S, F, a, count, width=.0074, curl=.4, wave=1., seed=19):
    """tight curls that stand off the head: every hair runs outwards from its root to its own layer of the measured volume, wound all the
    way"""
    rng = np.random.default_rng(seed)
    tri, ba, R, di, _ = roots(S, a, np.ones(len(a)), count, rng, F, .6)
    n = len(R)
    if n < 50:
        return st.empty()
    _, _, Z, U = cells(R, .55, max(float((a > .5).sum()) * S.per, 20.), rng)
    z, u = rng.standard_normal((n, 8)), rng.random((n, 3))
    high = F.read(R, F.H[:, None])[0][:, 0] * fade(di, -.2, .8).clip(.35, 1)
    nn = F.ground(R.copy())[1]
    top = high * (.22 + .78 * (.25 * U[:, 0] + .75 * u[:, 0]) ** .6) - .35 * min(curl, .8)
    # single hairs lean more than their lock: they cross each other and close the view on the skin
    side = tangent(.10 * Z[:, 2:5] + .40 * z[:, 2:5].clip(-1.7, 1.7) + [0, -.12, 0], nn)
    bow = tangent(z[:, 5:8], nn) * (.10 * high)[:, None]
    t = np.linspace(0, 1, KP)[None, :, None]
    P = R[:, None] - .02 * nn[:, None] + nn[:, None] * np.maximum(top, .25)[:, None, None] * t + side[:, None] * high[:, None,
                                                                                                                      None] * t ** 1.1
    P = P + bow[:, None] * np.sin(3.1416 * t)
    P = wind(P, curl * np.exp(.25 * Z[:, 8]), wave * np.exp(.15 * Z[:, 6]), .5 * Z[:, 0] + z[:, 0], rng)
    W = width * 1.6 * np.exp(.12 * z[:, 7])[:, None] * (1 - .6 * np.linspace(0, 1, KP)[None] ** 3)
    return dict(P=P, W=W, tri=tri, bary=ba, C0=np.zeros((n, 3)), C1=np.zeros((n, 3)), group=np.zeros(n, int))


def stubble(S, F, T, a, count, long=.3):
    """a shaved head: short straight hairs that stand off the skin at about 35 degrees"""
    rng = np.random.default_rng(12)
    tri, ba, R, *_ = roots(S, a, np.ones(len(a)), count, rng, F, .5)
    if len(R) < 50:
        return st.empty()
    n = len(R)
    _, nn = F.ground(R.copy())
    d = unit(F.read(R, T)[0] + .35 * tangent(rng.standard_normal((n, 3)), nn)) * .82 + nn * .57
    L = long * rng.uniform(.7, 1.15, (n, 1, 1))
    P = R[:, None] - .02 * nn[:, None] + d[:, None] * L * np.linspace(0, 1, KP)[None, :, None]
    W = np.full((n, KP), .0068) * np.exp(.12 * rng.standard_normal((n, 1)))
    return dict(P=P, W=W, tri=tri, bary=ba, C0=np.zeros((n, 3)), C1=np.zeros((n, 3)), group=np.zeros(n, int))


# ---------- growing, long hair
class Hull:
    """the room that hair fills, cut out of a block of cells by every picture: a cell stays when nearly all views that see it show hair
    there"""

    def __init__(s, V, S, a, g=.4):
        s.g = g
        lo, hi = S.V.min(0), S.V.max(0)
        s.lo = np.array([-17., min(lo[1], -16) - 14, lo[2] - 8])
        s.n = np.ceil((np.array([17., hi[1] + 9, hi[2] + 5]) - s.lo) / g).astype(int)
        X = np.stack(np.meshgrid(*[np.arange(k) for k in s.n], indexing='ij'), -1).reshape(-1, 3) * g + s.lo
        h = np.concatenate([S.skin.height(X[k:k + 200000], 3)[0] for k in range(0, len(X), 200000)])
        s.body = (h < 0).reshape(s.n)
        free = np.where((h > 0) & (h < 26))[0]

        def one(v):
            """which of the free places one view can see, and whether hair is there"""
            q = project(X[free], v.c, v.s)
            x, y = q[:, 0], q[:, 1]
            k = np.where((x > 3) & (y > 3) & (x < v.w - 4) & (y < v.h - 4) & (q[:, 2] > 0))[0]
            k = k[q[k, 2] < v.z[y[k].astype(int), x[k].astype(int)] + .2]
            r = max(.15 * v.px, .5)
            im = cv2.GaussianBlur(np.where(v.mask > 110, v.hair, 0).astype(np.float32), (0, 0), r)
            return k, bilin(im, x[k], y[k]) > .42
        yes, seen_ = np.zeros(len(free), np.float32), np.zeros(len(free), np.float32)
        for k, hit in parallel(one, V):
            seen_[k] += 1
            yes[k] += hit
        full = np.zeros(len(X), np.float32)
        full[free] = (seen_ >= 3) & (yes > .86 * seen_)
        full = full.reshape(s.n)
        full = (gaussian_filter(np.maximum(full, s.body), .8) > .5) & ~s.body
        lab, m = label(full)
        near = np.unique(lab[tuple(np.clip(((S.X[a > .5] + S.Ns[a > .5] * .5 - s.lo) / g).round().astype(int), 0, s.n - 1).T)])
        s.full = np.isin(lab, near[near > 0]) if m else full
        s.unseen = np.zeros(len(X), bool)
        s.unseen[free[seen_ < 3]] = True
        s.A, s.B = (distance_transform_edt(m_) * g for m_ in (~s.body, s.full | s.body))
        s.soft = gaussian_filter(s.full.astype(np.float32), .7)
        s.psi = gaussian_filter((s.A / np.maximum(s.A + s.B, .2)).astype(np.float32), .8)
        s.grad = [np.gradient(s.psi, g, axis=k).astype(np.float32) for k in range(3)]
        far = s.full & (s.A > .8) & (np.arange(s.n[1])[None, :, None] * g + s.lo[1] < -1.5)
        s.low = float(far.sum() * g ** 3)                                       # cm3 of hair that hangs below the ears
        s.bottom = float(np.where(s.full.any((0, 2)))[0].min() * g + s.lo[1]) if s.full.any() else 0.

    def read(s, A, X, outside='nearest'):
        """value of a cell field at places; outside = constant: nothing beyond the block"""
        return map_coordinates(A, ((X - s.lo) / s.g).T, order=1, mode=outside)


def hang(S, F, T, H, a, count, seed=13, width=.0074, curl=0., wave=3., most=70.):
    """long hair: every strand takes a layer between skin and outside, follows the combing on top, then falls, and ends where the hull
    ends"""
    rng = np.random.default_rng(seed)
    own = a * S.zone['usual']                                                    # hair that only lies over skin has no roots there
    tri, ba, R, _, _ = roots(S, own, np.ones(len(a)), count, rng, F)
    n = len(R)
    if n < 50:
        return st.empty()
    c1, i1, Z1, U1 = cells(R, .5, max(float((own > .5).sum()) * S.per, 20.), rng)
    z, u = rng.standard_normal((n, 4)), rng.random((n, 4))
    lay = np.clip(.10 + .82 * (.55 * U1[:, 0] + .45 * u[:, 0]) + .03 * z[:, 0], .06, .93)
    ds, N = .55, int(most / .55)
    O = np.zeros((n, N + 1, 3), np.float32)
    n0 = F.ground(R.copy())[1]
    q = R - .02 * n0
    D = unit(F.read(R, T)[0] + .5 * n0)
    O[:, 0] = q
    stop, live = np.full(n, N), np.ones(n, bool)
    end = np.exp(-.10 * abs(z[:, 1]) - .10 * U1[:, 1])                          # not all hairs of a lock are equally long
    for k in range(1, N + 1):
        i = np.where(live)[0]
        if not len(i):
            stop = np.minimum(stop, k)
            break
        p, d = q[i], D[i]
        _, j = F.tree.query(p, workers=4)
        top = fade(F.n[j, 1], .10, .62) * fade(np.linalg.norm(p - F.X[j], axis=1), 6., 2.)
        want = unit(T[j] * top[:, None] + np.array([0, -1., 0]) * (1 - top[:, None]) + .02 * Z1[i, 2:5])
        g = np.stack([H.read(c, p) for c in H.grad], 1)
        slope = np.linalg.norm(g, axis=1, keepdims=True)
        g = g / np.maximum(slope, 1e-4)
        d = unit(want + .9 * d)
        d = d - (d * g).sum(1, keepdims=True) * g
        d = d + g * np.clip((lay[i] - H.read(H.psi, p))[:, None] / np.maximum(slope, .05) / 1.1, -.8, .8) * np.minimum(slope / .05, 1)
        d = unit(d)
        fell = (p[:, 1] < -5) & (d[:, 1] > -.2)                                 # lies on the shoulder and would creep sideways: ends here
        p = p + d * ds * min(1, .4 + .2 * k)
        out = ((H.read(H.soft, p, 'constant') < .16) & (k > 5)) | fell
        q[i], D[i], O[i, k] = p, d, p
        stop[i[out]] = k
        live[i[out]] = False
    last = np.maximum((stop * end).astype(int), 4)
    O = np.where(np.arange(N + 1)[None, :, None] > last[:, None, None], O[np.arange(n), last][:, None], O)
    P = st.resample(O[:, :last.max() + 1].astype(float), bends=2.)
    L = st.length(P)
    P = pull(P, R, c1, i1, np.clip(.62 + .15 * Z1[:, 5], 0, .9) * (1 - .4 * u[:, 2] ** 2), 1.1, 1.3, L, u[:, 3] < .02, np.zeros(n))
    if curl > .02:
        P = wind(P, curl * np.exp(.2 * Z1[:, 8]), wave * np.exp(.12 * Z1[:, 6]), Z1[:, 0] + .3 * z[:, 2], rng)
    W = width * np.exp(.12 * z[:, 3])[:, None] * (1 - .7 * np.linspace(0, 1, KP)[None] ** 3)
    return dict(P=P, W=W, tri=tri, bary=ba, C0=np.zeros((n, 3)), C1=np.zeros((n, 3)), group=np.zeros(n, int))


def gather(S, F, a, count, tie, width=.0074, seed=23):
    """tied hair: every hair lies on the skull and runs from its root over the head to the tie"""
    rng, KI = np.random.default_rng(seed), 26
    tri, ba, R, _, baby = roots(S, a, np.ones(len(a)), count, rng, F)
    n = len(R)
    if n < 50:
        return st.empty()
    _, _, Z, U = cells(R, .35, max(float((a > .5).sum()) * S.per, 20.), rng)
    z, u = rng.standard_normal((n, 4)), rng.random((n, 3))
    r, an = .75 * np.sqrt(u[:, 1]), 6.283 * u[:, 2]
    end = tie + np.stack([r * np.cos(an), r * np.sin(an), .3 * z[:, 2]], 1)
    q, nn = F.ground(R.copy())
    O, gone = np.zeros((n, KI, 3)), np.zeros(n)
    O[:, 0] = R - nn * .02
    for k in range(1, KI):
        left = np.linalg.norm(end - q, axis=1)
        lean = (.10 * Z[:, 2:5] + .035 * z[:, 1:4]) * fade(left, 1, 5)[:, None]  # locks do not run quite straight
        step = unit(tangent(unit(end - q) + lean, nn)) * (left / (KI - k))[:, None]
        gone += left / (KI - k)
        q, nn = F.ground(q + step)
        high = np.clip(F.read(q, F.H[:, None])[0][:, 0], .12, 1.2) * (.15 + .85 * (.3 * U[:, 0] + .7 * u[:, 0]))
        near = fade(np.linalg.norm(end - q, axis=1), 2.6, .3)[:, None]
        O[:, k] = (q + nn * (high * (1 - np.exp(-gone / .8)))[:, None]) * (1 - near) + end * near
    close, rows = np.linalg.norm(O - end[:, None], axis=2) < 1.8, np.arange(n)[:, None]
    last = np.where(close.any(1), close.argmax(1), KI - 2)                      # from here straight into the knot
    f = np.clip((np.arange(KI)[None] - last[:, None]) / np.maximum(KI - 1 - last, 1)[:, None], 0, 1)[..., None]
    O = np.where(f > 0, O[rows, last[:, None]] * (1 - f) + end[:, None] * f, O)
    part = np.where((baby > .05) | (u[:, 0] < .02), .10 + .15 * rng.random(n), 1.)  # short hairs at the forehead do not reach the tie
    x = np.linspace(0, 1, KI)[None] * part[:, None] * (KI - 1)
    j = np.minimum(x.astype(int), KI - 2)
    O = O[rows, j] * (1 - (x - j))[..., None] + O[rows, j + 1] * (x - j)[..., None]
    W = width * np.exp(.12 * z[:, 3])[:, None] * (1 - .7 * (part < 1)[:, None] * np.linspace(0, 1, KP)[None])
    return dict(P=st.resample(O, KP), W=W, tri=tri, bary=ba, C0=np.zeros((n, 3)), C1=np.zeros((n, 3)), group=np.zeros(n, int))


def knot(P, tie, long, ball=2.2, seed=17, curl=0.):
    """tied hair behind the tie: a tail of `long` cm, or with long = 0 a bun with the radius `ball` cm"""
    rng = np.random.default_rng(seed)
    k = np.where(np.linalg.norm(P['P'][:, -1] - tie, axis=1) < 3.2)[0]
    k = rng.permutation(k)[:14000]
    if len(k) < 200 or long < .5 and ball < .3:
        return P
    H, n, s = st.take(P, k), len(k), np.linspace(0, 1, KP)[None]
    H['W'] = np.full((n, KP), float(np.median(P['W'])) * 1.5)
    if long < .5:                                                               # every hair winds round the ball, most of them the same way
        axis = unit(np.array([0, .15, -1]) + .38 * rng.standard_normal((n, 3)))
        e1 = unit(np.cross(axis, rng.standard_normal((n, 3))))
        e2, lift = np.cross(axis, e1), (rng.uniform(-.75, .95, n))[:, None, None]
        turn = (6.283 * rng.random(n)[:, None] + rng.uniform(2.5, 4.2, (n, 1)) * s)[..., None]
        X = (np.cos(turn) * e1[:, None] + np.sin(turn) * e2[:, None]) * np.sqrt(1 - lift ** 2) + axis[:, None] * lift
        X = X * (ball * (.80 + .20 * rng.random((n, 1, 1)) ** .5) * [1, 1, .72]) + tie + [0, 0, -.55 * ball]
        H['P'] = X
        return st.join(P, H)
    r, an = .9 * np.sqrt(rng.random(n)), 6.283 * rng.random(n)
    thick = (.35 + fade(s, 0, .25)) * (1 - .55 * s ** 3)
    L = long * rng.uniform(.8, 1.05, (n, 1))
    down = np.maximum(L * s - .9, -.4 + .8 * s)
    X = np.stack([tie[0] + np.cos(an)[:, None] * r[:, None] * thick, tie[1] - down + .3 * np.sin(an)[:, None] * r[:, None],
                  tie[2] - 1.9 * (1 - np.exp(-L * s / 1.6)) + np.sin(an)[:, None] * r[:, None] * thick], -1)
    H['P'] = wind(X, curl, 3., rng.standard_normal(n), rng) if curl > .02 else X
    return st.join(P, H)
