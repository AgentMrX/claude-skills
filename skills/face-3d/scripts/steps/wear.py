"""Step wear: a plain shirt that closes the bust, and glasses if the person wears some.
Every item: work/wear.npz <name>_V, _F, _UV, _part (number of the part, per point) and work/wear.json (kind, colours per part, lift of
the glasses per mood)."""
import os
import cv2
import numpy as np
from scipy.optimize import least_squares, minimize
from scipy.spatial import cKDTree
import bake
import hairseen as seen
import strands as st
from core import normals, project
from hairseen import LUM, bilin
from project import NSKIN, SEG, shoulder, srgb, write_json, yaw_pitch
from strands import fade, unit

NEEDS = ['head.npz', 'cams.npz']
MAKES = ['wear.npz', 'wear.json']
USES = ['look/skin.json', 'hair.npz']
HEAD = True
# usual glasses, cm; about 13.8 wide over the hinges
SIZE = dict(lens=5.1, height=4.0, bridge=1.8, corner=2.7, rim=.30, depth=.38, arm=.46)


def args(p):
    """options of the step"""
    p.add_argument('--no-glasses', action='store_true', help='only the shirt')


def grid(n, m, closed=True):
    """triangles of a tube or sheet with n rings of m points"""
    j = np.arange(m if closed else m - 1)
    a = (np.arange(n - 1)[:, None] * m + j).ravel()
    b = (np.arange(n - 1)[:, None] * m + (j + 1) % m).ravel()
    return np.concatenate([np.stack([a, b, b + m], 1), np.stack([a, b + m, a + m], 1)])


def tube(path, side, up, w, h, closed=False, corner=4., m=12):
    """a bar with rounded edges along a path: w wide along `side`, h along `up` (numbers or one per point)"""
    t = np.linspace(0, 2 * np.pi, m, endpoint=False)
    e = lambda c: np.sign(c) * abs(c) ** (2 / corner)
    w, h = (np.broadcast_to(np.asarray(v, float), (len(path),)) for v in (w, h))
    V = path[:, None] + side[:, None] * (e(np.cos(t)) * w[:, None] / 2)[..., None] + up[:, None] * (e(np.sin(t)) * h[:, None] / 2)[...,
                                                                                                                                   None]
    n = len(path)
    if closed:
        V = np.concatenate([V, V[:1]])
        return V.reshape(-1, 3), grid(n + 1, m)
    F = grid(n, m)
    caps = [np.stack([np.full(m - 2, o), np.arange(1, m - 1) + o, np.arange(2, m) + o], 1) for o in (0, (n - 1) * m)]
    return V.reshape(-1, 3), np.concatenate([F, caps[0], caps[1][:, ::-1]])


def outward(V, F):
    """turns the triangles of a closed piece so that they look outside"""
    a = V[F]
    return F if np.einsum('ij,ij->', np.cross(a[:, 0], a[:, 1]), a[:, 2]) > 0 else F[:, ::-1]


# ---------- glasses
def rim(s, sx, n=72):
    """middle line of one rim, seen from the front: a superellipse on a slightly bent front -> points, outward directions"""
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    e = lambda c: np.sign(c) * abs(c) ** (2 / s['corner'])
    a, b = s['lens'] / 2 + s['rim'] / 2, s['height'] / 2 + s['rim'] / 2
    x, y = a * e(np.cos(t)), b * e(np.sin(t)) * (1 + .05 * np.sin(t))
    x = x * (1 - .06 * fade(-y, 0, b))                                          # a little narrower below
    c = sx * (s['bridge'] / 2 + s['rim'] + s['lens'] / 2)
    P = np.stack([c + x, y, np.zeros(n)], 1)
    P[:, 2] = -.011 * P[:, 0] ** 2
    d = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    o = unit(np.stack([d[:, 1], -d[:, 0], np.zeros(n)], 1))
    return P, o


def front(s):
    """rims, bridge, pads and lenses in the frame of the glasses (middle of the bridge = 0, z forward) -> list of (points, triangles,
    part)"""
    out, z = [], np.array([0, 0, 1.])
    for sx in (1, -1):
        P, o = rim(s, sx)
        up = np.broadcast_to(z, P.shape)
        V, F = tube(P, o, up, s['rim'], s['depth'], True)
        out.append((V, outward(V, F), 0))
        inner = P - o * s['rim'] * .4
        c = inner.mean(0)
        r = np.linspace(0, 1, 7)[:, None, None]
        L = c + (inner - c)[None] * r
        L[..., 2] = -.011 * L[..., 0] ** 2 + .05
        out.append((L.reshape(-1, 3), grid(7, len(P)), 1))
        a = np.array([sx * (s['bridge'] / 2 - .02), -s['height'] * .10, -.32])  # pad beside the nose
        t, q = np.meshgrid(np.linspace(0, np.pi, 9), np.linspace(0, 2 * np.pi, 14, endpoint=False), indexing='ij')
        B = np.stack([np.sin(t) * np.cos(q) * .13, np.cos(t) * .55, np.sin(t) * np.sin(q) * .30], -1).reshape(-1, 3)
        k = np.radians(24) * sx
        R = np.array([[np.cos(k), -np.sin(k), 0], [np.sin(k), np.cos(k), 0], [0, 0, 1]])
        V = B @ R.T + a
        out.append((V, outward(V, grid(9, 14)), 2))
    x = np.linspace(-1, 1, 15)
    w = s['bridge'] / 2 + s['rim'] * .6
    P = np.stack([x * w, s['height'] * .17 + .22 * (1 - x ** 2), .02 + 0 * x], 1)
    V, F = tube(P, np.broadcast_to([0, 1., 0], P.shape), np.broadcast_to(z, P.shape), s['rim'] * 1.25, s['depth'] * .9)
    out.append((V, outward(V, F), 0))
    return out


def join(parts):
    """list of (points, triangles, part) -> one mesh"""
    V, F, p, n = [], [], [], 0
    for v, f, k in parts:
        V.append(v)
        F.append(f + n)
        p.append(np.full(len(v), k))
        n += len(v)
    return np.concatenate(V), np.concatenate(F), np.concatenate(p)


def seat_front(skin, V, eye, s):
    """slides the front from before the face backwards until it touches the nose; the height is the one that lets it come closest, near the
    eyes"""
    best = None
    for dy in np.linspace(-.55, .25, 9):
        y = eye[1] - s['height'] * .02 + dy
        lo, hi = eye[2] + 1.75, eye[2] + 5.                                     # never closer than the lashes
        for _ in range(14):
            z = (lo + hi) / 2
            h, _ = skin.height(V + [0, y, z])
            lo, hi = (lo, z) if h.min() > .012 else (z, hi)
        cost = hi + 1.2 * abs(dy + .1)
        if best is None or cost < best[0]:
            best = cost, np.array([0, y, hi])
    return best[1]


def arms(S, skin, s, t):
    """bars from the hinges over the ears: straight, just outside the temples, then down behind the ear -> parts, pivot between the ears"""
    out, pivot, V = [], [], S.V
    for sx in (1, -1):
        ear = V[S.ears][V[S.ears][:, 0] * sx > 0]
        top = ear[ear[:, 1] > ear[:, 1].max() - .5]
        # the bar lies on the upper end of the ear, close to the head
        rest = np.array([0, top[:, 1].max() + .12, top[:, 2].mean() - .5])
        side = (V[:, 0] * sx > 3) & ~np.isin(np.arange(len(V)), S.ears)
        hinge = np.array([sx * (s['bridge'] / 2 + 2 * s['rim'] + s['lens']), s['height'] * .24, -.011 * 45]) + t
        L1 = hinge[2] - rest[2]
        u = np.linspace(0, 1, 26)
        A = np.stack([0 * u, hinge[1] + (rest[1] - hinge[1]) * u, hinge[2] - L1 * u], 1)
        d = np.linspace(0, 1, 13)[1:]
        an = np.radians(42) * fade(d, 0, .5)
        step = 3.4 / 12
        B = np.stack([0 * d, rest[1] - np.cumsum(np.sin(an)) * step, rest[2] - np.cumsum(np.cos(an)) * step], 1)
        P = np.concatenate([A, B])
        q = V[side]
        # how wide the head is there
        far = np.array([np.max(np.where(np.hypot(q[:, 1] - p[1], q[:, 2] - p[2]) < .75, q[:, 0] * sx, 0)) for p in P])
        x = np.maximum(np.interp(np.arange(len(P)), [0, 25, len(P)], [abs(hinge[0]) - .05, 0, 0]), far + .20)
        x[:3] = abs(hinge[0]) - .05
        for _ in range(3):
            x[1:-1] = np.maximum((x[:-2] + 2 * x[1:-1] + x[2:]) / 4, (far + .15)[1:-1])
        P[:, 0] = sx * x
        tan = unit(np.gradient(P, axis=0))
        wide = unit(np.cross(tan, [0, 1., 0]))
        up = np.cross(wide, tan)
        k = np.linspace(0, 1, len(P))
        v, f = tube(P, wide, up, .24 - .04 * k, np.interp(k, [0, .1, .6, .8, 1],
                                                          [s['arm'] * 1.15, s['arm'], s['arm'] * .8, s['arm'] * 1.05, s['arm'] * .9]))
        for _ in range(12):                                                     # out of the skin, ear included
            h, n = skin.height(v)
            r = np.maximum(.012 - h, 0).reshape(len(P), -1).max(1)
            if r.max() <= 0:
                break
            push = (n.reshape(len(P), -1, 3)[np.arange(len(P)), h.reshape(len(P), -1).argmin(1)]) * r[:, None]
            push = cv2.GaussianBlur(push.astype(np.float32), (1, 0), sigmaX=.1, sigmaY=1.) if len(P) > 9 else push
            v = (v.reshape(len(P), -1, 3) + 1.1 * push[:, None]).reshape(-1, 3)
        out.append((v, outward(v, f), 3))
        pivot.append(rest)
    return out, np.mean(pivot, 0)


def fit_size(P, eye):
    """sizes of the real glasses from frames in which they are worn: the rims are the darkest closed line round the eyes -> sizes or None"""
    cams = P.cams()
    worn = [c for c, d in P.j['clips'].items() if d.get('glasses') or d.get('role') == 'glasses']
    rows = [cams.row(i) for i in range(len(cams)) if str(cams.a['clip'][i]) in worn]
    rows = sorted([c for c in rows if abs(yaw_pitch(c)[0]) < 18 and abs(yaw_pitch(c)[1]) < 18], key=lambda c: abs(yaw_pitch(c)[0]))[:5]
    pics = []
    for c in rows:
        im = P.frame(c['clip'], c['idx'])
        if im is not None:
            l = np.log(P.linear(im, c['clip']).astype(np.float32) @ LUM.astype(np.float32) + .01)
            px = c['f'] / np.linalg.norm(c['t'])
            pics.append((c, cv2.GaussianBlur(l, (0, 0), .05 * px)))
    if len(pics) < 2:
        return None
    keys = ('lens', 'height', 'bridge', 'corner')

    def score(x):
        """how badly rims of this size fit the pictures; 9 = not a pair of glasses"""
        s = dict(SIZE, **dict(zip(keys, x[:4])))
        if not (3.5 < s['lens'] < 6.6 and 2. < s['height'] < 6 and .9 < s['bridge'] < 3.2 and 1.8 < s['corner'] < 6):
            return 9.
        v = []
        for c, l in pics:
            for sx in (1, -1):
                Q, o = rim(s, sx, 60)
                Q = Q + [0, eye[1] + x[4], eye[2] + 2.3]
                on, a, b = (bilin(l, *project(Q + o * r, c)[:, :2].T) for r in (0, s['rim'] * 1.1, -s['rim'] * 1.1))
                v.append(np.minimum(a, b) - on)                                 # darker than both sides
        v = np.array(v)
        return -float(np.mean(np.clip(v, -.2, 1.))) + .01 * ((x[0] - 5.1) ** 2 + (x[1] - 4) ** 2 + 2 * (x[2] - 1.9) ** 2)
    starts = [[lens, high, bridge, 2.7, dy] for lens in (4.5, 5.1, 5.7) for high in (3., 3.8, 4.6) for bridge in (1.5, 2.1)
              for dy in (-.5, -.2, .1)]
    starts = sorted(starts, key=score)[:4]
    simplex = np.vstack([np.zeros(5), np.diag([.4, .4, .3, .6, .25])])
    found = [minimize(score, x, method='Nelder-Mead', options=dict(maxiter=260, initial_simplex=np.array(x) + simplex)) for x in starts]
    best = min(found, key=lambda r: r.fun)
    print(f'      glasses measured in {len(pics)} frames, clearness of the rims {-best.fun:.2f} (needs .3)')
    return dict(SIZE, **{k: float(v) for k, v in zip(keys, best.x)}) if best.fun < -.3 else None


def move(X, x, pivot):
    """the glasses moved by x = up, forward (cm), pitch (degrees, front up) about the ears"""
    a = np.radians(x[2])
    r = X - pivot
    return np.stack([r[:, 0], np.cos(a) * r[:, 1] + np.sin(a) * r[:, 2], -np.sin(a) * r[:, 1] + np.cos(a) * r[:, 2]], 1) + pivot + [0, x[0],
                                                                                                                                    x[1]]


def lifts(P, S, V, pivot):
    """the smallest move that keeps the front out of the cheeks in every mood, checked on the way from calm to the mood -> dict, worst
    overlap in cm"""
    f = P.w('moods.npz')
    if not os.path.exists(f):
        P.warn('no moods yet: the glasses do not rise with the cheeks; run wear again after moods')
        return {}, 0.
    z = np.load(f)
    rng = np.random.default_rng(3)
    X = V[rng.permutation(len(V))[:2600]]
    rest = np.minimum(st.Skin(S.V, S.F).height(X)[0], .02)
    out, worst = {}, 0.
    for name, D in zip(map(str, z['names']), z['D']):
        D = D[:NSKIN].astype(float)
        skin = st.Skin(S.V + D, S.F)
        deep = lambda x, k=skin: k.height(move(X, x, pivot))[0]
        x = np.zeros(3)
        if (rest - deep(x)).max() > .012:
            def cost(x):
                """how deep the glasses sit in the skin after the move x, and how far they were moved"""
                return np.r_[np.clip(rest - .002 - deep(x), 0, None) * 30, x[0] / .25, x[1] / .25, x[2] / 1.5, min(x[1], 0) * 60,
                             min(x[2], 0) * 5]
            r = [least_squares(cost, a, diff_step=1e-3, x_scale=[.1, .1, .6], max_nfev=50) for a in ([.01, .02, 1.5], [.02, .3, .5])]
            x = min(r, key=lambda q: q.cost).x
        for t in (.25, .5, .75, 1.):
            k = skin if t == 1 else st.Skin(S.V + t * D, S.F)
            worst = max(worst, float((rest - k.height(move(X, t * x, pivot))[0]).max()))
        out[name] = [round(float(v), 3) for v in x]
    return out, worst


def glasses(P, S, info):
    """the whole pair on the nose -> mesh"""
    eye = P.head()['eye_c'].mean(0)
    skin = st.Skin(S.V, S.F, 400000)
    s = fit_size(P, eye)
    if s is None:
        s = dict(SIZE, **P.tune('wear', 'glasses', {}))
        P.guess('wear', 'size and shape of the glasses (a usual pair, 13.8 cm wide)')
    else:
        s.update(P.tune('wear', 'glasses', {}))
    parts = front(s)
    V = join(parts)[0]
    t = seat_front(skin, V, eye, s) + np.array(P.tune('wear', 'glasses_move', [0, 0, 0]), float)
    parts = [(v + t, f, p) for v, f, p in parts]
    n = sum(len(v) for v, _, _ in parts)
    bars, pivot = arms(S, skin, s, t)
    V, F, part = join(parts + bars)
    lift, worst = lifts(P, S, V[:n], pivot)
    h = skin.height(V)[0]
    colour = P.tune('wear', 'glasses_colour', [.012, .012, .014])
    frame = dict(color=[float(v) for v in colour], rough=.32, coat=1)
    info['glasses'] = dict(kind='glasses', label='Glasses', parts=[frame, dict(color=[.92, .95, .95], lens=True),
                                                                   dict(color=[.55, .54, .50], rough=.4), frame],
                           lift=lift, pivot=[round(float(v), 3) for v in pivot], size={k: round(float(v), 2) for k, v in s.items()})
    wide = 2 * (s['lens'] + 2 * s['rim']) + s['bridge']
    print(f'      glasses: {wide:.1f} cm wide, deepest place in the skin {min(0, h.min()):.3f} cm, in moods {max(worst, 0):.3f} cm')
    if h.min() < -.02 or worst > .02:
        P.warn(f'the glasses cut {max(-h.min(), worst):.2f} cm into the skin; move them with tune.wear.glasses_move [x, up, forward]')
    return V, F, V[:, [0, 1]] / 14 + .5, part


# ---------- plain shirt
def shoulders(P, S):
    """half the shoulder width in cm: from frames that show both shoulders, else 1.3 x the width of the head"""
    head = float(np.ptp(S.V[(S.ict['v'][:NSKIN, 1] > 5) & (S.can > .5), 0]))
    usual, found = 1.3 * head, []
    cams = P.cams()
    for i in np.random.default_rng(0).permutation(len(cams))[:150]:
        c = cams.row(i)
        if abs(yaw_pitch(c)[0]) > 14 or not os.path.exists(P.w('mask', c['clip'], f"{c['idx']:05d}.png")):
            continue
        m = P.mask(c['clip'], c['idx']) > 128
        k = m.shape[0] / c['h']
        x, y, d = project(np.array([[0, S.V[:, 1].min() - 3., -1.]]), c, k)[0]
        if not 0 < y < m.shape[0] - 2 or not 0 < x < m.shape[1]:
            continue
        on = m[int(y)]
        a, b = int(x), int(x)
        while a > 0 and on[a]:
            a -= 1
        while b < len(on) - 1 and on[b]:
            b += 1
        if a > 2 and b < len(on) - 3 and b > a:
            found.append((b - a) / 2 * d / (c['f'] * k))
        if len(found) > 12:
            break
    w = float(np.median(found)) if len(found) > 2 else usual
    least = float(abs(S.V[:, 0]).max()) + 1.                                    # the shirt has to hide the ends of the head mesh
    return max(float(np.clip(w, .85 * usual, 1.25 * usual)), least), len(found) > 2


def shirt(P, S, info):
    """a crew-neck shirt: rings from the neck out over the shoulders and down the chest, laid over the skin -> mesh"""
    V, g = S.V, S.ict['v'][:NSKIN].astype(float)
    skin = st.Skin(V, S.F, 200000)
    wide, measured = shoulders(P, S)
    if not measured:
        P.guess('wear', 'the width of the shoulders (from the width of the head)')
    P.guess('wear', 'the shirt (plain, without print)')
    m = 144
    an = np.linspace(0, 2 * np.pi, m, endpoint=False)
    sn, cs = np.sin(an), np.cos(an)                                             # 0 = front, a quarter = person's left
    drop = float(P.tune('wear', 'collar', 0.))                                  # cm: + = lower collar
    # height of the collar on the generic head: low in front, high at the back
    level = lambda c: np.interp(c, [-1, 0, 1], [-9.0, -10.2, -12.0]) - drop
    neck = (g[:, 1] < -5) & (np.hypot(g[:, 0], g[:, 2] + 1.) < 9.5)
    mid = np.array([0., 0, V[neck & (abs(g[:, 1] + 9.5) < 1), 2].mean()])
    q = V[neck] - mid
    a2, y2, r2 = np.arctan2(q[:, 0], q[:, 2]), g[neck, 1], np.hypot(q[:, 0], q[:, 2])
    C, shift = np.zeros((m, 3)), float(np.median(V[neck, 1] - g[neck, 1]))
    for i, a in enumerate(an):
        w = np.exp(-(((a2 - a + np.pi) % (2 * np.pi) - np.pi) / .16) ** 2 - ((y2 - level(np.cos(a))) / .7) ** 2) + 1e-12
        r = (w * r2).sum() / w.sum()
        C[i] = [np.sin(a) * r, level(np.cos(a)) + shift, mid[2] + np.cos(a) * r]
    ring = lambda A, s: np.stack([np.convolve(np.r_[A[-20:, c], A[:, c], A[:20, c]], np.hanning(s + 2)[1:-1] / np.hanning(s + 2).sum(),
                                              'same')[20:-20] for c in range(3)], 1)
    C = ring(C, 25) + np.stack([sn, 0 * sn, cs], 1) * .25
    base = float(C[:, 1].min())
    u = np.linspace(0, 1, 34)
    rows = []
    for t in u:                                                                 # from the collar to the edge of the shoulders
        k = np.sin(t * np.pi / 2) ** .9
        side = C[:, 0] + (sn * wide - C[:, 0]) * k
        deep = C[:, 2] + ((-1.2 + cs * np.where(cs > 0, 11.2, 9.6)) - C[:, 2]) * k
        fall = np.interp(t, [0, .35, .7, .9, 1], [0, 1.1, 2.9, 4.9, 7.4])
        rows.append(np.stack([side, C[:, 1] * (1 - t) + base * t - fall + .9 * t * (1 - abs(sn)), deep], 1))
    for d in np.linspace(0, 1, 15)[1:]:                                         # chest and back downwards
        E = rows[33].copy()
        E[:, 1] -= 13 * d
        E[:, 0] *= 1 - .07 * d
        E[:, 2] += .7 * d * np.maximum(cs, 0)
        rows.append(E)
    X = np.array(rows)
    for _ in range(14):                                                         # over the skin, smooth
        h, n = skin.height(X.reshape(-1, 3))
        near = skin.tree.query(X.reshape(-1, 3), workers=4)[0] < 1.6            # past the cut ends of the mesh there is no skin to keep off
        need = np.where(near, np.clip(.20 - h, 0, .6), 0)
        X += (n * need[:, None]).reshape(X.shape)
        X[1:-1] = .7 * X[1:-1] + .15 * (X[:-2] + X[2:])
        X[1:] = .8 * X[1:] + .1 * (np.roll(X[1:], 1, 1) + np.roll(X[1:], -1, 1))
    h, n = skin.height(X.reshape(-1, 3))
    X += (n * np.where(near, np.clip(.14 - h, 0, .6), 0)[:, None]).reshape(X.shape)
    F = grid(len(X), m)
    B = X.reshape(-1, 3)
    if (np.cross(B[F[:, 1]] - B[F[:, 0]], B[F[:, 2]] - B[F[:, 0]])[:, 1]).mean() < 0:
        F = F[:, ::-1]
    N = normals(B, F).reshape(X.shape)
    fold = np.random.default_rng(8)                                             # a few soft folds from the shoulders
    for _ in range(9):
        a0, w0, s0 = fold.uniform(0, 6.28), fold.uniform(.10, .22), fold.uniform(-.8, .8)
        r = np.linspace(0, 1, len(X))
        d = ((an[None] - a0 - s0 * (r[:, None] - .5) + np.pi) % (2 * np.pi)) - np.pi
        X += N * (.32 * np.exp(-(d / w0) ** 2) * fade(r, .25, .6)[:, None])[..., None]
    edge, out_ = X[0], unit(np.stack([sn, 0 * sn, cs], 1))
    down = unit(X[3] - X[0])
    # rib of the collar
    band = [edge - down * .05 + N[0] * a + down * b for a, b in ((-.06, .1), (-.02, -.10), (.12, -.16), (.24, -.02), (.27, .5), (.26, 1.1),
                                                                 (.20, 1.6), (.0, 1.8))]
    V2 = np.array(band)
    F2 = grid(len(V2), m)
    A = V2.reshape(-1, 3)
    if (np.cross(A[F2[:, 1]] - A[F2[:, 0]], A[F2[:, 2]] - A[F2[:, 0]])
        * np.tile(out_ + [0, .7, 0], (2 * (len(V2) - 1), 1))[:len(F2)]).sum() < 0:
        F2 = F2[:, ::-1]
    uv = lambda Z: np.stack([np.tile(an / (2 * np.pi), len(Z)), np.repeat(np.linspace(0, 1, len(Z)), m)], 1)
    colour, seen_ = cloth_colour(P, S, X[18:30].reshape(-1, 3), N[18:30].reshape(-1, 3))
    if not seen_:
        P.guess('wear', 'the colour of the shirt (grey)')
    cloth = lambda k: dict(color=[round(v * k, 4) for v in colour], rough=.92, sheen=.5, bumps=.35)
    info['bust'] = dict(kind='cloth', label='Shirt', parts=[cloth(1), cloth(.92)], lift={}, shoulder_cm=round(2 * wide, 1))
    how = 'measured' if measured else 'from the width of the head'
    print(f'      shirt: shoulders {2 * wide:.0f} cm ({how}), colour {np.round(colour, 3).tolist()}')
    part = np.r_[np.zeros(X.shape[0] * m), np.ones(len(A))]
    return np.concatenate([X.reshape(-1, 3), A]), np.concatenate([F, F2 + X.shape[0] * m]), np.concatenate([uv(X), uv(V2)]), part


def over_shirt(P, V, F):
    """long hair lies on the shirt, not under it: lifts every point of a strand that is inside the cloth"""
    H = st.read(P)
    if H is None or not len(H['P']):
        return
    k = np.where((H['group'] == st.SCALP) & (H['P'][..., 1].min(1) < V[:, 1].max() + .5))[0]
    if len(k) < 20:
        return
    cloth = st.Skin(V, F, 160000)
    X = H['P'][k].astype(float)
    for _ in range(3):
        q = X.reshape(-1, 3)
        h, n = cloth.height(q)
        d = np.linalg.norm(cloth.X[cloth.tree.query(q, workers=4)[1]] - q, axis=1)
        need = np.where((d < 4) & (q[:, 1] < V[:, 1].max() + .3), np.maximum(.12 - h, 0), 0).reshape(len(X), -1)
        need[:, 0] = 0
        X += n.reshape(X.shape) * need[..., None]
    H['P'][k] = X
    st.write(P, H, P.head()['stamp'])
    print(f'      {len(k)} long hairs laid over the shirt')



def cheek_colour(P, S):
    """the cheek in the finished map, linear rgb: a cheek is redder than the usual skin of the face"""
    usual, im = np.array(P.look().get('skin', [.42, .24, .17])), cv2.imread(P.w('tex', 'face_albedo.png'))
    if im is None:
        return usual
    lay = bake.layout(P.ict(), P.head()['V'], 0, 512)
    im = cv2.resize(im, (512, 512), interpolation=cv2.INTER_AREA)[..., ::-1][lay['ok']] / 255.
    cheek = im[cKDTree(lay['pos'][lay['ok']]).query(S.X[S.zone['cheek'] > .9])[1]]
    return np.median(np.where(cheek < .04045, cheek / 12.92, ((cheek + .055) / 1.055) ** 2.4), 0)


def cloth_colour(P, S, X, N):
    """colour of the shirt against the cheek, from the frames that show it -> linear rgb, found or not"""
    given = P.tune('wear', 'cloth', None)
    if given is not None:
        return [float(v) for v in given], True
    skin, found, clip = cheek_colour(P, S), [], []
    cams = [c for c in seen.choose(P, 30) if abs(yaw_pitch(c)[0]) < 70]
    for v in seen.load(P, S, cams, 12) if cams else []:
        q = project(X, v.c, v.s)
        d = v.C - X
        ok = ((d * N).sum(1) > .3 * np.linalg.norm(d, axis=1)) & (q[:, 0] > 2) & (q[:, 1] > 2) & (q[:, 0] < v.w - 3) & (q[:, 1] < v.h - 3)
        ok[ok] = bilin(v.mask, *q[ok, :2].T) > 230
        if v.seg is not None:
            ok[ok] = v.seg[q[ok, 1].astype(int), q[ok, 0].astype(int)] == SEG['cloth']
        if ok.sum() > 60 and not getattr(v, 'faceless', False):
            found.append(np.median(bilin(v.lin, *q[ok, :2].T), 0) / v.cheek * skin)
            clip.append(v.c['clip'])
    if len(found) < 2:
        return [.16, .16, .17], False
    # two days, two shirts: their mean is a shirt nobody wore. The clip that shaped the face comes first
    main = lambda c: P.j['clips'].get(c, {}).get('role') == 'orbit' and clip.count(c) > 1
    most = max(sorted(set(clip)), key=lambda c: (main(c), clip.count(c)))
    found = [c for c, k in zip(found, clip) if k == most]
    print(f'      colour of the shirt from {len(found)} frames of clip {most}')
    like = np.median(found, 0) / skin
    if like.max() < 1.18 * like.min() and .55 < like.mean() < 1.3:
        P.guess('wear', 'a grey shirt: what the clips show there has the colour of skin (a shirt in that colour: set tune.wear.cloth)')
        return [.16, .16, .17], True
    # shoulders and chest look up to the lamps and get about a third more light than a cheek
    return [round(float(v), 4) for v in np.clip(.75 * np.median(found, 0), .008, .8)], True


# ---------- picture and step
def picture(P, S, meshes, info):
    """the head with its hair and everything it wears from four sides, and close up with glasses"""
    skin = np.array(P.look().get('skin', [.42, .24, .17]))
    V, F, C, n = [S.V], [S.F], [np.tile(skin, (NSKIN, 1))], NSKIN
    for name, (v, f, _, part) in meshes.items():
        look = info[name]['parts']
        solid = np.array([not m.get('lens') for m in look])[part.astype(int)]
        V.append(v)
        F.append(f[solid[f].all(1)] + n)
        C.append(np.array([m['color'] for m in look])[part.astype(int)])
        n += len(v)
    V, F, C, out = np.concatenate(V), np.concatenate(F), np.concatenate(C), []
    H = st.read(P) or st.empty()
    H['P'] = H['P'].astype(float)
    opened, roots = st.openness(H, st.Skin(S.V, S.F)) if len(H['P']) else None, H['P'][H['group'] == st.SCALP][:, 0]
    if len(roots) > 10:                                                         # the skin between the hairs lies in their shadow
        C[:NSKIN] *= 1 - .7 * fade(cKDTree(roots).query(S.V, k=4, workers=4)[0][:, 3], .5, .15)[:, None]
    for yaw, close in ((0, 0), (40, 0), (90, 0), (180, 0)) + (((0, 1), (35, 1), (90, 1), (140, 1)) if 'glasses' in meshes else ()):
        a = np.radians(yaw)
        R = np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]])
        size, cm, y = (520, 17, 2.5) if close else (520, 48, -8)
        cam = dict(R=R, t=-R @ [0, y, 0] - [0, 0, 150.], f=150. * size / cm, cx=size / 2, cy=size / 2, k1=0., w=size, h=size)
        im, _ = st.draw(H, V, F, C, cam, 1., opened)
        out.append((srgb(shoulder(im))[..., ::-1] * 255).astype(np.uint8))
    P.sheet('wear', [out[:4]] + ([out[4:]] if len(out) > 4 else []))


def run(P, o):
    """shirt always, glasses when the person wears them"""
    P.need(*NEEDS)
    S, info, meshes = seen.Samples(P), {}, {}
    if P.tune('wear', 'bust', True):
        meshes['bust'] = shirt(P, S, info)
        over_shirt(P, *meshes['bust'][:2])
    if P.j.get('answers', {}).get('glasses') and not getattr(o, 'no_glasses', False):
        meshes['glasses'] = glasses(P, S, info)
    arrays = {}
    for name, (V, F, UV, part) in meshes.items():
        arrays.update({name + '_V': V.astype(np.float32), name + '_F': F.astype(np.int32), name + '_UV': UV.astype(np.float32),
                       name + '_part': part.astype(np.uint8)})
    np.savez(P.w('wear.npz'), stamp=P.head()['stamp'], **arrays)
    write_json(P.w('wear.json'), info)
    if meshes:
        picture(P, S, meshes, info)
    print('NEXT  face3d.py pack')
