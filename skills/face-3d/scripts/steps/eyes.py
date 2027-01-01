"""Step eyes: iris and white of both eyes, pupil size and the colour of the teeth, from the sharpest frames.

Everything is measured as a ratio to the skin just below the eye, because both stand in the same light. The iris lies on a
flat ring map (angle x radius), the white on a map of angles from the axis of the eye."""
import time

import cv2
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

import bake
from bake import LUMA, ramp
from core import project, rays
from project import srgb, unsrgb, write_json, yaw_pitch

NEEDS = ['cams.npz', 'head.npz', 'frames.json', 'full', 'tex/face_albedo.png', 'look/skin.json']
MAKES = ['tex/iris_L.png', 'tex/iris_R.png', 'tex/sclera_L.png', 'tex/sclera_R.png', 'look/eyes.json']
HEAD = True
NA, NR, RMAX = 1536, 300, 1.12                    # ring map: angles, radii, outermost radius (1 = edge of the iris)
PUPIL = .34                                       # usual pupil in even room light, share of the iris radius
ENAMEL = [.62, .55, .45]                          # usual tooth against white paper
SIDES = 'LR'                                      # person's left and right, the order of eye_c in head.npz
NAME = dict(L='left', R='right')
UPPER = dict(R=[33, 246, 161, 160, 159, 158, 157, 173, 133], L=[263, 466, 388, 387, 386, 385, 384, 398, 362])
LOWER = dict(R=[33, 7, 163, 144, 145, 153, 154, 155, 133], L=[263, 249, 390, 373, 374, 380, 381, 382, 362])
BELOW = dict(R=[230, 229, 231, 119], L=[450, 449, 451, 348])       # skin under the eye that gives the light
IRIS = dict(R=468, L=473)
LIP_IN = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308, 324, 318, 402, 317, 14, 87, 178, 88, 95]
ANGLES = np.radians(np.arange(0, 360, 4.))        # rays that look for the edge of the iris; those under a lid do not count


def args(p):
    """options of the step"""
    p.add_argument('--frames', type=int, default=0, help='how many frames to use (default 12)')


def axes(g):
    """right and up of an eye that looks along g"""
    x = np.cross([0, 1, 0], g)
    x /= np.linalg.norm(x)
    return x, np.cross(g, x)


def wrap(x, sa, sr):
    """blur of a ring map that runs on across the ends"""
    p = int(min(NA - 1, max(30, 3 * sa)))
    y = np.concatenate([x[:, -p:], x, x[:, :p]], 1).astype(np.float32)
    return cv2.GaussianBlur(y, (0, 0), sigmaX=float(sa), sigmaY=float(sr))[:, p:-p]


class Shot:
    """one eye in one frame: picture part, lid opening, light, gaze"""
    def __init__(s, P, H, side, f, cam, p, albedo):
        """side L or R, f = entry of frames.json, p = face points in pixels, albedo = colour of the skin beside the eye"""
        k = SIDES.index(side)
        s.P, s.side, s.f, s.cam = P, side, f, cam
        s.c, s.r, s.rho = H['eye_c'][k].astype(float), float(H['eye_r'][k]), float(H['iris_r'][k])
        a = np.concatenate([p[UPPER[side]], p[LOWER[side]][::-1][1:-1]])
        s.wide = float(np.linalg.norm(p[UPPER[side][0]] - p[UPPER[side][-1]]))
        s.gap = float(np.linalg.norm(p[UPPER[side][4]] - p[LOWER[side][4]]))
        m = .35 * s.wide
        s.x0, s.y0 = np.maximum(a.min(0) - m, 0).astype(int)
        s.x1, s.y1 = np.minimum(a.max(0) + m, [cam['w'], cam['h']]).astype(int)
        s.lids, s.start = a, p[IRIS[side]]
        s.px = cam['f'] / max(project(s.c[None], cam)[0, 2] - s.r, 1)              # pixels per cm at the eye
        s.albedo, s.below = albedo, p[BELOW[side]]
        e = .15 * s.wide                           # the whole eye must be in the picture
        s.ok = s.wide > 16 and a.min() > e and a[:, 0].max() < cam['w'] - e and a[:, 1].max() < cam['h'] - e
        s.im = None

    def load(s):
        """the picture part in linear light, sharpness and the light on the skin below the eye"""
        full = s.P.frame(s.f['clip'], s.f['idx'])
        s.bgr = full[s.y0:s.y1, s.x0:s.x1]
        s.im = s.P.linear(s.bgr, s.f['clip'])
        g = cv2.cvtColor(s.bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        s.sharp = float(np.percentile(abs(g - cv2.GaussianBlur(g, (0, 0), max(1, s.px / 60))), 92))
        n, got = max(2, int(.05 * s.px)), []
        for (x, y), a in zip(s.below, s.albedo):
            x, y = int(x), int(y)
            if n < x < s.cam['w'] - n and n < y < s.cam['h'] - n:
                got.append(np.median(s.P.linear(full[y - n:y + n, x - n:x + n], s.f['clip']).reshape(-1, 3), 0) / a)
        s.light = np.maximum(np.median(got, 0), 1e-3) if got else None
        return s

    def at(s, X):
        """picture places of points in space, inside the loaded part"""
        return project(X.reshape(-1, 3), s.cam)[:, :2].reshape(X.shape[:-1] + (2,)) - [s.x0, s.y0]

    def take(s, im, q):
        """values of the picture part at places q"""
        q = (q - .5).astype(np.float32)
        return cv2.remap(im, q[..., 0], q[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def opening(s):
        """signed distance to the lids in pixels, positive between them"""
        h, w = s.im.shape[:2]
        m = np.zeros((h, w), np.uint8)
        cv2.fillPoly(m, [np.round((s.lids - [s.x0, s.y0]) * 16).astype(np.int32)], 1, shift=4)
        return cv2.distanceTransform(m, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)

    def ring(s, g, rho, a, r):
        """points on the flat iris disc: angle a, radius r (1 = edge)"""
        x, y = axes(g)
        z = np.sqrt(max(s.r ** 2 - rho ** 2, .1))
        return s.c + z * g + (rho * r)[..., None] * (np.cos(a)[..., None] * x + np.sin(a)[..., None] * y)

    def look(s, x):
        """gaze direction from two small turns away from the start"""
        g = s.g0 + x[0] * s.ax[0] + x[1] * s.ax[1]
        return g / np.linalg.norm(g)

    def find(s, rho=None):
        """gaze and iris radius from the bright to dark step at the sides of the iris; also how clear that step is"""
        z = np.sqrt(s.r ** 2 - s.rho ** 2)
        e, d = rays(s.start[None], s.cam)
        b = (e - s.c) @ d[0]
        q = b * b - ((e - s.c) @ (e - s.c) - z * z)
        s.g0 = (e + d[0] * (-b - np.sqrt(max(q, 0))) - s.c) / z
        s.g0 /= np.linalg.norm(s.g0)
        s.ax = axes(s.g0)
        l = np.log(cv2.GaussianBlur(np.sqrt(np.maximum(s.im @ np.float32([.4, .45, .15]), 1e-5)), (0, 0), max(.8, s.px * .008)))
        inside, t = s.opening(), np.linspace(.68, 1.36, 90)
        x, size, clear = np.zeros(2), rho or s.rho, 0.
        for _ in range(5):
            A, R = np.meshgrid(ANGLES, t, indexing='ij')
            q = s.at(s.ring(s.look(x), size, A, R))
            v, m = s.take(l, q), s.take(inside.astype(np.float32), q) > .02 * s.wide
            step = np.gradient(cv2.GaussianBlur(v, (0, 0), sigmaX=2.5, sigmaY=1.2), axis=1) * m
            k = (step * np.exp(-((t - 1) / .22) ** 2)).argmax(1)
            w = np.clip(step.max(1) / .02, 0, 1) * m[:, abs(t - 1) < .14].all(1)
            if (w > .3).sum() < 12:
                return False
            E = q[np.arange(len(k)), k]

            def miss(u):
                """how far the found edge points are from the ring, across its edge"""
                n = size if rho else size * np.exp(u[2] * .1)
                p = s.at(s.ring(s.look(u), n, ANGLES, np.ones_like(ANGLES)))
                c = s.at(s.ring(s.look(u), n, np.zeros(1), np.zeros(1)))
                o = p - c
                o /= np.linalg.norm(o, axis=1, keepdims=True)
                return np.r_[((E - p) * o).sum(1) * w / (.02 * s.px), (u[:2] - x) * .3, 0 if rho else u[2] * 2]

            u = least_squares(miss, np.r_[x, 0.], loss='soft_l1').x
            x, clear = u[:2], float(np.median(step.max(1)[w > .3]))
            size = size if rho else size * np.exp(u[2] * .1)
        s.g, s.size, s.clear = s.look(x), float(size), clear
        s.turn = float(np.degrees(np.arccos(np.clip((e - s.c) @ s.g / np.linalg.norm(e - s.c), -1, 1))))
        return .75 < s.size / s.rho < 1.3

    def parts(s):
        """how well the ring parts dark iris from bright white (1 = everywhere). A ring that lies beside the iris has white inside and iris
        outside; from the side this happens easily"""
        opening = s.opening().astype(np.float32)
        l = []
        for r in (np.linspace(.5, .88, 12), np.linspace(1.12, 1.35, 8)):
            q = s.at(s.ring(s.g, s.rho, *np.meshgrid(ANGLES, r)))
            l.append((s.take(s.im, q) @ LUMA)[s.take(opening, q) > .035 * s.wide])
        if min(len(x) for x in l) < 40:
            return .5
        limit = np.sqrt(np.median(l[0]) * np.median(l[1]))
        return float(min((l[0] < limit).mean(), (l[1] > limit).mean()))

    def unroll(s):
        """iris on the ring map: log colour without light, and weight; mirrored lamps are left out"""
        A, R = np.meshgrid(np.arange(NA) / NA * 2 * np.pi, (np.arange(NR) + .5) / NR * RMAX)
        q = s.at(s.ring(s.g, s.rho, A, R))
        v = s.take(s.im, q)
        m = s.take(s.opening().astype(np.float32), q) > .035 * s.wide
        l = v @ LUMA
        zone = m & (R > .45) & (R < .9)
        if zone.mean() < .12:
            return None
        hot = (l > 1.7 * np.percentile(l[zone], 65)) & (R < .97) | (v.max(-1) > .9)
        m &= wrap(hot.astype(np.float32), 9, 5) < .06
        w = wrap(m.astype(np.float32), 8, 4)
        w = np.clip(w * 2 - 1, 0, 1) * m * np.cos(np.radians(s.turn)) ** 4 * s.sharp
        return np.log(np.maximum(v / s.light, 1e-4)).astype(np.float32), w.astype(np.float32)

    def white(s, D):
        """white of the eye on the angle map: log colour without light, and weight. D (n,n,3) = directions, z = gaze"""
        x, y = axes(s.g)
        n = D @ np.stack([x, y, s.g])
        X = s.c + s.r * n
        e = -s.cam['R'].T @ s.cam['t'] - X
        c = (e * n).sum(-1) / np.linalg.norm(e, axis=-1)
        q = s.at(X)
        v = s.take(s.im, q)
        far = np.arccos(np.clip(D[..., 2], -1, 1))
        m = (c > .3) & (s.take(s.opening().astype(np.float32), q) > .04 * s.wide) & (far > np.arcsin(min(s.rho / s.r, .9)) * 1.13)
        if m.sum() < 60:
            return None
        l = v @ LUMA
        m &= (l < 1.5 * np.median(l[m])) & (l > .45 * np.median(l[m])) & (v.max(-1) < .92)
        m = cv2.erode(m.astype(np.uint8), np.ones((3, 3))) > 0
        return np.log(np.maximum(v / s.light, 1e-4)).astype(np.float32), (m * c * s.sharp).astype(np.float32)


# ---------- iris

def steady(A, W, scale, rounds=5):
    """mean over the shots that ignores outliers"""
    m = (A * W[..., None]).sum(0) / np.maximum(W.sum(0), 1e-5)[..., None]
    for _ in range(rounds):
        w = W / (1 + (((A - m) @ LUMA) / scale) ** 2) ** 2
        m = (A * w[..., None]).sum(0) / np.maximum(w.sum(0), 1e-5)[..., None]
    return m


def pupil_of(a, w):
    """radius of the pupil from the step in brightness; None when a dark iris hides it"""
    r = (np.arange(NR) + .5) / NR * RMAX
    l = (a @ LUMA * w).sum(1) / np.maximum(w.sum(1), 1e-5)
    l = np.exp(np.convolve(l, np.ones(9) / 9, 'same'))
    d = np.gradient(l)
    q = (r > .18) & (r < .72) & (w.sum(1) > 0)
    k = np.flatnonzero(q)[d[q].argmax()] if q.any() else 0
    body = l[(r > .6) & (r < .85)].mean()
    return float(r[k]) if k and l[max(k - 25, 0)] < .62 * body else None


def rewarp(a, p, to):
    """radial stretch: the pupil edge moves from p to `to`, the outer edge stays"""
    r = (np.arange(NR) + .5) / NR * RMAX
    src = np.where(r < to, r / to * p, np.where(r < 1, p + (r - to) / (1 - to) * (1 - p), r))
    y = np.repeat((src / RMAX * NR - .5)[:, None], NA, 1).astype(np.float32)
    x = np.repeat(np.arange(NA)[None], NR, 0).astype(np.float32)
    return cv2.remap(a, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def iris_map(shots):
    """one clean iris from all shots of one eye: log colour on the ring map, pupil radius, how much was seen"""
    got = [(s, u) for s in shots for u in [s.unroll()] if u is not None]
    if not got:
        return None
    cover = [float((w[int(.5 / RMAX * NR):int(.9 / RMAX * NR)] > 0).mean()) for _, (_, w) in got]
    least = min(.45, sorted(cover)[-min(4, len(cover))])
    got = [g for g, c in zip(got, cover) if c >= least]                          # shots that show most of the iris, at least four
    pupils = [pupil_of(a, w) for _, (a, w) in got]
    seen = [p for p in pupils if p]
    usual = float(np.median(seen)) if seen else PUPIL
    A = np.stack([rewarp(a, p or usual, PUPIL) for (_, (a, _)), p in zip(got, pupils)])
    W = np.stack([rewarp(w, p or usual, PUPIL) for (_, (_, w)), p in zip(got, pupils)])
    r = (np.arange(NR) + .5) / NR * RMAX
    ring = (r > .5) & (r < .9)
    level = np.array([(a[ring] * w[ring][..., None]).sum((0, 1)) / max(w[ring].sum(), 1e-5) for a, w in zip(A, W)])
    middle = np.median(level, 0)
    A = A - level[:, None, None]
    first = steady(A, W, .15)
    for k in range(len(A)):                        # the eye rolls a few degrees when the head tilts: turn every shot onto the mean
        f = [((x - wrap(x, 20, 12)) * ring[:, None]).astype(np.float32) for x in (A[k] @ LUMA * (W[k] > 0), first @ LUMA)]
        best = max(range(-25, 26, 2), key=lambda j: float((np.roll(f[0], j, 1) * f[1]).sum()))
        A[k], W[k] = np.roll(A[k], best, 1), np.roll(W[k], best, 1)
    base = steady(A, W, .15)
    fine = A - np.stack([np.dstack([wrap(a[..., c], 14, 9) for c in range(3)]) for a in A])
    top = W * (np.array([s.sharp * s.px for s, _ in got]) / max(s.sharp * s.px for s, _ in got))[:, None, None] ** 3
    fine = steady(fine, top, .10)
    seen = np.clip(wrap(W.sum(0) / np.percentile(W.sum(0)[ring], 80), 10, 6) * 2, 0, 1)
    base = np.dstack([wrap(base[..., c] * seen, 9, 6) / np.maximum(wrap(seen, 9, 6), 1e-3) for c in range(3)])
    prof = (base * seen[..., None]).sum(1) / np.maximum(seen.sum(1), 1e-3)[:, None]
    low = base - prof[:, None]
    # shade of the lid: the same at every radius
    shade = (low @ LUMA * seen)[ring].sum(0) / np.maximum(seen[ring].sum(0), 1e-3)
    base = base - .85 * wrap(np.repeat(shade[None], 9, 0).astype(np.float32), 90, 1)[4][None, :, None]
    other = lambda a: np.roll(a, NA // 2, 1)
    # a wide dark or light field that few shots show is lid, not iris
    odd = abs(wrap((base - prof[:, None]) @ LUMA, 12, 6))
    odd = cv2.dilate((ramp(.12, .3, odd) * (1 - ramp(.6, .95, seen))).astype(np.float32), np.ones((25, 61)))
    seen = seen * (1 - np.clip(wrap(odd, 16, 8), 0, 1))
    k = seen[..., None]
    base = base * k + (prof[:, None] + .5 * (other(base) - prof[:, None]) * other(k) ** 2) * (1 - k)
    fine = fine * k + other(fine) * other(k) * (1 - k)
    out = base + np.clip(fine, -.5, .4) * 1.5
    edge = ramp(.86, .93, r)[:, None, None]        # outside .9 the white shines through: carry the ring on and darken it
    j = int(.88 / RMAX * NR)
    out = out * (1 - edge) + (out[j - 6:j].mean(0)[None] + .5 * fine) * edge - .35 * ramp(.86, 1.02, r)[:, None, None]
    return out + middle, usual, float(seen[ring].mean())


def noise_iris(colour, seed=1):
    """iris drawn from a colour only: fibres of random width, a lighter collar round the pupil, a dark edge"""
    rng = np.random.default_rng(seed)
    r = (np.arange(NR) + .5) / NR * RMAX
    n = sum(wrap(rng.standard_normal((NR, NA)).astype(np.float32), a, 26) * (a * 26) ** .5 * g for a,
            g in ((1.5, .10), (4, .12), (12, .08)))
    collar = .22 * np.exp(-((r - .50) / .10) ** 2) - .45 * ramp(.82, 1.02, r) - .15 * ramp(.42, .34, r)
    return np.log(np.maximum(colour, 1e-4)) + (n * 1.6 + collar[:, None])[..., None]


def disc(a, n=1024):
    """ring map -> picture of the iris, pupil dark, linear colour"""
    y, x = np.mgrid[:n, :n]
    u, v = (x + .5) / n * 2 - 1, 1 - (y + .5) / n * 2
    R, T = np.hypot(u, v), np.mod(np.arctan2(v, u), 2 * np.pi)
    a = np.concatenate([a, a[:, :2]], 1).astype(np.float32)
    o = np.exp(cv2.remap(a, (T / (2 * np.pi) * NA).astype(np.float32), (np.minimum(R, 1) / RMAX * NR - .5).astype(np.float32),
                         cv2.INTER_LINEAR))
    k = ramp(PUPIL - .015, PUPIL + .02, R)[..., None]
    return o * k + .004 * (1 - k)


# ---------- white

def directions(n):
    """directions of the angle map: middle = gaze, edge = 90 degrees; up is up, right is the person's left"""
    v = (np.arange(n) + .5) / n * 2 - 1
    x, y = np.meshgrid(v, -v)
    a = np.hypot(x, y) * np.pi / 2
    s = np.sin(np.minimum(a, np.pi)) / np.maximum(np.hypot(x, y), 1e-6)
    return np.stack([x * s, y * s, np.cos(a)], -1), np.degrees(a)


def veins(n, seed, count=70):
    """thin branching vessels that run from the corners towards the iris, 0-1"""
    rng, im = np.random.default_rng(seed), np.zeros((n, n), np.float32)

    def run(a, t, wide, dark, depth):
        """one vessel from angle a, direction t inwards; now and then a thinner one leaves it"""
        h, p = 0., []
        for _ in range(200):
            p.append((a, t))
            h = .86 * h + rng.normal(0, .16)
            a -= .55 * np.cos(h)
            t += .018 * np.sin(h) / max(np.sin(np.radians(a)), .4)
            if a < 32 + rng.uniform(0, 12):
                break
            if depth < 2 and rng.uniform() < .03:
                run(a, t, wide * .7, dark * .8, depth + 1)
        for (a0, t0), (a1, t1) in zip(p[:-1], p[1:]):
            k = .3 + .7 * np.clip((a0 - 32) / 30, 0, 1)
            q = [tuple(int((.5 + .5 * f(t) * a / 90 * s) * n * 16) for f, s in ((np.cos, 1), (np.sin, -1))) for a,
                 t in ((a0, t0), (a1, t1))]
            cv2.line(im, q[0], q[1], float(dark * k), max(1, round(wide)), cv2.LINE_AA, 4)

    for _ in range(count):
        side = 0 if rng.uniform() < .55 else np.pi
        run(rng.uniform(65, 90), side + rng.normal(0, .5), rng.choice([1, 1, 2]), rng.uniform(.25, 1), 0)
    return cv2.GaussianBlur(im, (0, 0), n / 1300)


def white_map(shots, n=1024):
    """white of one eye: level (3,), picture (n,n,3) linear, share seen, whether real veins could be used"""
    D, a = directions(512)
    got = [(s, u) for s in shots for u in [s.white(D)] if u is not None]
    if not got:
        return None
    A, W = np.stack([u[0] for _, u in got]), np.stack([u[1] for _, u in got])
    level = []
    for x, w in zip(A, W):                         # the open middle is in full light, near the lids it is shaded: take the upper part
        l = (x @ LUMA)[w > 0]
        q = l > np.percentile(l, 60)
        level.append(np.median(x[w > 0][q], 0))
    level = np.median(level, 0)
    px = float(np.median([s.px for s, _ in got]))
    H = np.stack([x - bake.mblur(x, w, 10.) for x, w in zip(A, W)])
    top = W * np.array([s.sharp for s, _ in got])[:, None, None]
    fine = steady(H, top, .08)
    seen = bake.blur((W.sum(0) > .3 * np.percentile(W.sum(0)[W.sum(0) > 0], 60)).astype(np.float32), 6)
    seen = np.clip(seen * 2 - 1, 0, 1) * np.clip((px - 100) / 60, 0, 1)
    big = lambda m: cv2.resize(m.astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC)
    k, f = big(seen)[..., None], np.dstack([big(fine[..., c]) for c in range(3)])
    a = big(a)
    v = veins(n, 5 + SIDES.index(shots[0].side))[..., None] * np.float32([.06, .30, .26])
    side = ramp(38, 85, a)[..., None] * np.float32([.10, .20, .24])                          # duller and warmer towards the corners
    out = -side + np.clip(f, -.35, .06) * k - v * (1 - k) * .8
    return level, out, float(seen.mean()), px


# ---------- teeth

def enamel(P, H, cams, albedo_at):
    """colour of the upper teeth against white paper from an open smile, None when no clear tooth was filmed"""
    m = P.index().get('moods', {})
    best = None
    for name in ('grin', 'laugh', 'happy', 'smile', 'teeth'):
        f = m.get(name)
        if not f or P.frame(f['clip'], f['idx']) is None:
            continue
        z, im = P.track(f['clip']), P.frame(f['clip'], f['idx'])
        k = np.flatnonzero(z['i'] == f['idx'])
        if not len(k):
            continue
        p = z['p'][k[0], :468, :2] * [im.shape[1], im.shape[0]]
        gap, wide = np.linalg.norm(p[13] - p[14]), np.linalg.norm(p[61] - p[291])
        if gap < .10 * wide:
            continue
        poly = np.zeros(im.shape[:2], np.uint8)
        cv2.fillPoly(poly, [p[LIP_IN].astype(np.int32)], 1)
        poly = cv2.erode(poly, np.ones((3, 3), np.uint8), iterations=max(1, int(.02 * wide)))
        n, light = max(2, int(.012 * wide)), []
        for i, a in zip((205, 425, 50, 280), albedo_at((205, 425, 50, 280))):
            x, y = p[i].astype(int)
            c = im[max(y - n, 0):y + n, max(x - n, 0):x + n]
            if c.size:
                light.append(np.median(P.linear(c, f['clip']).reshape(-1, 3), 0) / a)
        light = np.max(light, 0)
        v = P.linear(im[poly > 0], f['clip']) / light
        l = v @ LUMA
        if len(v) < 200:
            continue
        good = (v[:, 1] / np.maximum(v[:, 0], 1e-4) > .72) & (l > .5 * np.percentile(l, 95)) & (l < 1.3 * np.percentile(l, 80))
        if good.mean() < .12:
            continue
        c = np.percentile(v[good], 70, axis=0)
        if best is None or good.sum() > best[1]:
            best = c, good.sum(), name
    if best is None:
        return None
    c = best[0]
    l = float(c @ [.2126, .7152, .0722])
    c = c * np.clip(l, .40, .66) / l
    c[1], c[2] = np.clip(c[1], .82 * c[0], .97 * c[0]), np.clip(c[2], .60 * c[0], .90 * c[0])
    return c, best[2]


# ---------- the step

def pick(P, H, n, albedo_at):
    """the frames with open, sharp, large eyes that look roughly at the camera; one list per eye"""
    cams, out, trk = P.cams(), {s: [] for s in SIDES}, {}
    for f in P.index()['frames']:
        cam = cams.get(f['clip'], f['idx'])
        if f['hold'] or cam is None or f.get('mood') not in (None, 'calm') or abs(yaw_pitch(cam)[0]) > 38:
            continue
        z = trk.setdefault(f['clip'], P.track(f['clip']))
        k = np.flatnonzero(z['i'] == f['idx'])
        if not len(k) or z['p'].shape[1] < 478:
            continue
        p = z['p'][k[0], :, :2].astype(float) * [cam['w'], cam['h']]
        for s in SIDES:
            q = Shot(P, H, s, f, cam, p, albedo_at(BELOW[s]))
            if q.ok and q.gap > .20 * q.wide:
                out[s].append(q)
    for s in SIDES:
        q = sorted(out[s], key=lambda q: -q.px * min(q.gap / q.wide, .4))[:n * 4]
        q = [x for x in (y.load() for y in q) if x.light is not None and x.find()]
        for x in q:
            x.fit = x.parts()
        q = [x for x in q if x.fit > .8] or q
        clear = sorted(q, key=lambda x: -x.clear)[:max(5, len(q) // 2)]
        both = float(np.median([x.size for x in clear])) if clear else 0           # one size for all frames, then the gaze once more
        for x in q:
            x.rho = float(np.clip(both, .85 * x.rho, 1.15 * x.rho))
        q = [x for x in q if x.find(x.rho)]
        for x in q:
            x.fit = x.parts()
        good = [x for x in q if x.fit > .8]
        q = good if len(good) > 1 else sorted(q, key=lambda x: -x.fit)[:3]
        out[s] = sorted(q, key=lambda x: -x.sharp * x.px * np.clip(x.clear, 0, .06) * np.cos(np.radians(x.turn)) ** 2)[:n]
        for x in q:
            if x not in out[s]:
                x.im = x.bgr = None
    return out


def overlay(q, h=300):
    """photo of the eye with the found iris edge and the lid opening"""
    im = q.bgr.copy()
    a = np.linspace(0, 2 * np.pi, 90)
    for r, c in ((1., (0, 255, 0)), (PUPIL, (0, 200, 255))):
        p = q.at(q.ring(q.g, q.rho, a, np.full_like(a, r)))
        cv2.polylines(im, [np.round(p * 16).astype(np.int32)], True, c, 1, cv2.LINE_AA, 4)
    cv2.polylines(im, [np.round((q.lids - [q.x0, q.y0]) * 16).astype(np.int32)], True, (255, 120, 0), 1, cv2.LINE_AA, 4)
    return cv2.resize(im, (int(im.shape[1] * h / im.shape[0]), h), interpolation=cv2.INTER_CUBIC)


def put_back(q, iris, white, h=300):
    """the finished maps drawn into the photo, without shade of the lids: colour and size must fit"""
    H, W = q.im.shape[:2]
    y, x = np.mgrid[:H, :W]
    e, d = rays(np.stack([x.ravel() + .5 + q.x0, y.ravel() + .5 + q.y0], 1).astype(float), q.cam)
    b = (d * (e - q.c)).sum(1)
    disc_ = b * b - ((e - q.c) @ (e - q.c) - q.r ** 2)
    n = (e + d * (-b - np.sqrt(np.maximum(disc_, 0)))[:, None] - q.c) / q.r
    ax, ay = axes(q.g)
    u, v, w = n @ ax, n @ ay, n @ q.g
    lim = q.rho / q.r
    r = np.hypot(u, v)
    size = iris.shape[0]
    f = lambda im, a, b: cv2.remap(im.astype(np.float32), ((a * .5 + .5) * size - .5).reshape(H, W).astype(np.float32),
                                   ((.5 - b * .5) * size - .5).reshape(H, W).astype(np.float32), cv2.INTER_LINEAR)
    ang = np.arccos(np.clip(w, -1, 1)) / (np.pi / 2) / np.maximum(r, 1e-6)
    i, s = f(iris, u / lim, v / lim), f(white, u * ang, v * ang)
    k = (ramp(.95, 1.04, r / lim) * (w > 0)).reshape(H, W, 1)
    c = (i * (1 - k) + s * k) * q.light
    m = np.clip(q.opening() / 2 + .5, 0, 1)[..., None] * (disc_ > 0).reshape(H, W, 1)
    out = (srgb(np.where(m > 0, c * m + q.im * (1 - m), q.im))[..., ::-1] * 255).astype(np.uint8)
    return cv2.resize(out, (int(W * h / H), h), interpolation=cv2.INTER_CUBIC)


def run(P, o):
    """makes iris, white, pupil and tooth colour; see the top of this file"""
    t0 = time.time()
    P.need('cams.npz', 'head.npz', 'frames.json', 'tex/face_albedo.png')
    H, look = P.head(), P.look()
    skin = np.array(look['skin'])
    lay = bake.layout(P.ict(), H['V'].astype(float), 0, 1024)
    tex = unsrgb(bake.size(cv2.imread(P.w('tex', 'face_albedo.png'))[..., ::-1].astype(np.float32) / 255, 1024))
    L = (H['V'][H['mp_tri']] * H['mp_bary'][..., None]).sum(1)
    q = np.flatnonzero(lay['ok'])
    tree = cKDTree(lay['pos'].reshape(-1, 3)[q])

    def albedo_at(ids):
        """finished skin colour around some face points"""
        i = tree.query(L[list(ids)], k=60)[1]
        return np.median(tex.reshape(-1, 3)[q[i]], 1)

    n = o.frames or P.tune('eyes', 'frames', 12)
    shots = pick(P, H, n, albedo_at)
    if min(len(v) for v in shots.values()) < 2:
        P.warn('the eyes are hardly to be seen: closed, blurred, or looking away. Please film clip 1 looking into the lens')
    found = {s: (iris_map(v), white_map(v)) if len(v) >= 2 else (None, None) for s, v in shots.items()}
    across = {s: 2 * float(np.median([x.px * x.rho for x in v])) if v else 0. for s, v in shots.items()}
    size = {s: v[0].rho if v else 0. for s, v in shots.items()}
    for s, v in shots.items():
        print(f"      {NAME[s]} eye: {len(v)} frames, iris {across[s]:.0f} px across, radius measured {size[s]:.3f} cm, "
              f"in the head {H['iris_r'][SIDES.index(s)]:.3f}")
        if v and abs(size[s] / H['iris_r'][SIDES.index(s)] - 1) > .10:
            P.warn('the iris has another size than the head step says: look at eyes.jpg, the green ring must lie on the edge of the iris')

    whites = [w for _, w in found.values() if w]
    level = np.mean([np.exp(w[0]) for w in whites], 0) if whites else np.array([.52, .49, .46])
    raw = float(level @ [.2126, .7152, .0722])
    if raw > .75:
        P.warn(f'the white of the eye comes out at {raw:.2f} of paper: the skin is probably set too light, '
               f'try tune.skin.level {.6 / raw:.2f}')
    level = level * np.clip(raw, .42, .58) / raw
    level = np.array([np.clip(level[0], .98 * level[1], 1.14 * level[1]), level[1], np.clip(level[2], .82 * level[1], 1.02 * level[1])])
    level = level * P.tune('eyes', 'white', 1.)

    mean, pupils, out = {}, [], {}
    for s in SIDES:
        i = found[s][0]
        if i:
            r = (np.arange(NR) + .5) / NR * RMAX
            mean[s] = np.exp(np.median(i[0][(r > .5) & (r < .85)], (0, 1)))
            pupils.append(i[1])
    both = np.mean(list(mean.values()), 0) if mean else np.array([.085, .055, .032])
    if not mean:
        P.guess('eyes', 'the colour of the eyes could not be measured: a usual brown is used')
    for s in SIDES:
        i, w = found[s]
        gain = P.tune('eyes', 'iris', 1.)
        if i and across[s] >= 60 and i[2] > .35:
            iris = disc(i[0]) * gain
        else:
            iris = disc(noise_iris(mean.get(s, both), 1 + SIDES.index(s))) * gain
            P.guess('eyes', f'the {NAME[s]} iris is only {across[s]:.0f} pixels wide in the videos: right colour, invented fibres')
        rel = w[1] if w else white_only(1024, SIDES.index(s))
        white = level * np.exp(rel)
        if not w or w[3] < 130:
            P.guess('eyes', 'the fine veins in the white of the eyes are drawn, not measured')
        out[s] = np.clip(iris, 0, 1).astype(np.float32), np.clip(white, 0, 1).astype(np.float32)
        for name, im in zip(('iris', 'sclera'), out[s]):
            cv2.imwrite(P.w('tex', f'{name}_{s}.png'), (srgb(im)[..., ::-1] * 255 + .5).astype(np.uint8))

    tooth = enamel(P, H, P.cams(), albedo_at)
    if tooth is None:
        P.guess('eyes', 'the colour of the teeth was not seen: a usual one is used')
    tooth = np.array(P.tune('eyes', 'enamel', np.round(tooth[0], 3).tolist() if tooth else ENAMEL))
    iris = np.mean([out[s][0][400:620, 760:900].reshape(-1, 3).mean(0) for s in SIDES], 0)
    P.set_look('eyes', iris=np.round(iris, 4).tolist(), sclera=np.round(level, 4).tolist(), enamel=np.round(tooth, 4).tolist(), pupil=PUPIL)
    print(f'      iris {iris.round(3)}, white {level.round(3)} (measured {raw:.2f}), teeth {tooth.round(3)}, skin {skin.round(3)}; '
          'pupil in the frames '
          f"{', '.join(f'{p:.2f}' for p in pupils)} of the iris")

    show = {s: v[:2] + sorted(v[2:], key=lambda x: x.fit)[:1] for s, v in shots.items()}                # the two best and the weakest one
    rows = [[overlay(x) for s in 'RL' for x in show[s]]] if all(shots.values()) else []
    rows += [[im for s in 'RL' for x in shots[s][:1] for im in (cv2.resize(x.bgr, (int(300 * x.bgr.shape[1] / x.bgr.shape[0]), 300)),
                                                                put_back(x, *out[s]))]]
    rows += [[(srgb(cv2.resize(im, (450, 450), interpolation=cv2.INTER_AREA))[...,
                                                                              ::-1] * 255).astype(np.uint8) for s in 'RL' for im in out[s]]]
    P.sheet('eyes', [r for r in rows if r], 1800)
    write_json(P.w('eyes.json'), dict(stamp=H['stamp'], across=across, radius=size, white=raw,
                                      frames={s: [[x.f['clip'], x.f['idx']] for x in v] for s, v in shots.items()}))
    print(f'      {time.time() - t0:.0f} s')
    print('NEXT  moods')


def white_only(n, seed):
    """white without any measurement: duller towards the corners, drawn veins"""
    a = directions(n)[1]
    return -ramp(38, 85, a)[..., None] * np.float32([.10, .20, .24]) - veins(n, 5 + seed)[..., None] * np.float32([.05, .24, .21])
