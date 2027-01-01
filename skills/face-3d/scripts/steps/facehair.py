"""Brows, lashes and beard. Brows are traced from the sharpest front frames, hair by hair; lashes come from a table, scaled; the beard from
a template
weighed with the dark specks in the frames. Called by the step hair."""
import os
import warnings
import cv2
import numpy as np
from scipy.spatial import cKDTree
import bake
import hairseen as seen
import strands as st
from core import normals, project, raster
from hairgrow import wind
from hairseen import LUM, bilin
from project import LASHES, NSKIN, shoulder, srgb, unsrgb, yaw_pitch
from strands import BEARD, BROW, KP, LASH, SCALP, at, fade, tangent, unit

RES = 4096                                                # texels of the face map
BROW_LM = dict(R=slice(17, 22), L=slice(22, 27))          # landmarks of the generic head


def blur(a, s):
    """gaussian blur"""
    return cv2.GaussianBlur(a, (0, 0), s)


# ---------- brows: one flat picture of both brows
class Crop:
    """the part of the face map that holds both brows, about 110 texels per cm, with place, normal and size of every texel"""

    def __init__(s, P, S):
        ict, V = S.ict, P.head()['V']
        lm = ict['lm'][17:27]
        F, uv = bake.skin_faces(ict)
        at_lm = np.array([uv[F == v].mean(0) for v in lm])
        cm = np.linalg.norm(np.ptp(V[lm], axis=0)) / np.linalg.norm(np.ptp(at_lm, axis=0))
        lo, hi = at_lm.min(0) - 1.3 / cm, at_lm.max(0) + 1.3 / cm
        s.k = 110 * cm                                                          # texels of the crop per unit of the map
        s.lo, s.hi = np.array([lo[0], 1 - hi[1]]), np.array([hi[0], 1 - lo[1]])
        s.w, s.h = (int(np.ceil(v)) for v in (s.hi - s.lo) * s.k)
        q = np.floor(uv.mean(1)[:, 0]) == 0
        F, uv = F[q], uv[q]
        p = np.concatenate([(uv[..., :1] - s.lo[0]) * s.k, (1 - uv[..., 1:] - s.lo[1]) * s.k, np.ones(uv.shape[:2] + (1,))], -1)
        i, b, _ = raster(p.reshape(-1, 3), np.arange(3 * len(F)).reshape(-1, 3), s.w, s.h)
        s.ok = i >= 0
        s.tri = F[np.maximum(i, 0)]
        s.bary = np.concatenate([1 - b.sum(-1, keepdims=True), b], -1)
        N = normals(V[:NSKIN].astype(float), S.F)
        s.pos = np.stack([blur((V[s.tri][..., c] * s.bary).sum(-1).astype(np.float32), 3) for c in range(3)], -1)
        s.nrm = unit(np.stack([blur((N[s.tri][..., c] * s.bary).sum(-1).astype(np.float32), 8) for c in range(3)], -1))
        d = lambda a, b_: np.linalg.norm(np.stack([cv2.Sobel(s.pos[..., c], cv2.CV_32F, a, b_, ksize=3) / 8 for c in range(3)], -1),
                                         axis=-1)
        s.lu, s.lv = d(1, 0).clip(.003, .03), d(0, 1).clip(.003, .03)
        s.lm = {k: np.stack([(at_lm[a, 0] - s.lo[0]) * s.k, (1 - at_lm[a, 1] - s.lo[1]) * s.k], 1)
                for k, a in dict(R=slice(0, 5), L=slice(5, 10)).items()}

    def zone(s, side):
        """where this brow can be: a band round its landmarks"""
        m = np.zeros((s.h, s.w), np.uint8)
        q = s.lm[side]
        cv2.polylines(m, [np.round(q).astype(np.int32)], False, 1, int(1.7 / np.median(s.lu)))
        return (m > 0) & s.ok


def unwrap(P, C, c):
    """one frame laid flat on the crop: colour in linear light, share that is seen well"""
    im = P.linear(P.frame(c['clip'], c['idx']), c['clip']).astype(np.float32)
    X = C.pos.reshape(-1, 3).astype(float)
    q = project(X, c)
    d = -c['R'].T @ c['t'] - X
    co = (d * C.nrm.reshape(-1, 3)).sum(1) / np.linalg.norm(d, axis=1)
    o = bilin(im, q[:, 0], q[:, 1]).reshape(C.h, C.w, 3)
    inside = (q[:, 0] > 2) & (q[:, 1] > 2) & (q[:, 0] < c['w'] - 3) & (q[:, 1] < c['h'] - 3)
    return o, (co * inside).reshape(C.h, C.w).astype(np.float32)


def flatten(P, S, C, side, n=8):
    """mean picture of one brow from the sharpest frames that look straight at it, laid on each other with optical flow -> linear picture,
    frames used"""
    cams, sx = P.cams(), 1 if side == 'L' else -1
    fr = [f for f in P.index()['frames'] if not f['hold'] and f.get('mood') in (None, 'neutral') and cams.get(f['clip'], f['idx'])
          and os.path.exists(P.w('full', f['clip'], f"{f['idx']:05d}.jpg"))]
    rows = []
    for f in fr:
        c = cams.get(f['clip'], f['idx'])
        y, p = yaw_pitch(c)
        px = c['f'] / np.linalg.norm(c['t'])
        rows.append((min(px, 160) * np.exp(-((y - 14 * sx) / 22) ** 2 - ((p + 2) / 20) ** 2) * np.clip(f.get('sharp', 1), .3, 1.5), c))
    rows = sorted(rows, key=lambda r: -r[0])
    rows = [r for r in rows if r[0] > .25 * rows[0][0]] if rows else []
    rows = rows[::max(1, len(rows) // (5 * n))][:5 * n]
    if not rows:
        return None, 0
    zone = C.zone(side)
    x0, x1 = np.where(zone.any(0))[0][[0, -1]]
    x0, x1 = max(x0 - 40, 0), min(x1 + 40, C.w)
    z = zone[:, x0:x1]
    goal = face_map(P, C)
    goal = darkness(goal[:, x0:x1], z) if goal is not None else None
    I = []
    for _, c in rows:
        a, co = unwrap(P, C, c)
        a, co = a[:, x0:x1], co[:, x0:x1]
        if (co[z] > .2).mean() < .85:
            continue
        g = np.sqrt(np.maximum(a @ LUM.astype(np.float32), 0))
        fine = blur(g, 1.) - blur(g, 4.)
        off = np.hypot(*offset(goal, darkness(a, z))[1]) * 4 * float(np.median(C.lu)) if goal is not None else 0
        I.append((float(fine[z].std() / g[z].mean()), off, a))
    if not I:
        return None, 0
    least = np.percentile([i[1] for i in I], 25)
    I = [(e * np.exp(-(max(off - least, 0) / .3) ** 2), a) for e, off, a in I]  # sharp, and the brow at rest
    I = [a for _, a in sorted(I, key=lambda r: -r[0])[:n]]
    grey = lambda a: np.sqrt(np.maximum(blur(a @ LUM.astype(np.float32), 1.2), 0))
    norm = lambda g: np.clip((g / (blur(g, 45) + 1e-3) - 1) * 230 + 128, 0, 255).astype(np.uint8)
    D = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    D.setFinestScale(1)
    D.setPatchSize(16)
    D.setPatchStride(6)
    D.setVariationalRefinementAlpha(60.)
    h, w = I[0].shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    R, base = I[0], blur(I[0], 60)
    shift = np.zeros((h, w, 2), np.float32)
    for lap in range(2):
        ref, acc, wt = norm(grey(R)), np.zeros_like(R), np.full((h, w), 1e-6, np.float32)
        moved = []
        for a in I:
            f = D.calc(ref, norm(grey(a)), None)
            f = np.dstack([blur(f[..., c], 8) for c in (0, 1)])
            moved.append(f)
            b = cv2.remap(a, xx + f[..., 0], yy + f[..., 1], cv2.INTER_CUBIC)
            b = b * base / np.maximum(blur(b, 60), .004)
            e = blur(abs(norm(grey(b)).astype(np.float32) - ref), 12)
            k = np.exp(-(e / 14) ** 2)
            acc += b * k[..., None]
            wt += k
        R = acc / wt[..., None]
        shift += np.median(moved, 0) if lap == 0 else 0
    # the first frame is not the truth about the place: go half-way back to the middle of all frames
    R = cv2.remap(R, xx - .8 * blur(shift[..., 0], 20), yy - .8 * blur(shift[..., 1], 20), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    out = cv2.copyMakeBorder(np.maximum(R, 0), 0, 0, x0, C.w - x1, cv2.BORDER_REPLICATE)
    return settle(P, C, out, zone), len(I)


def face_map(P, C):
    """the finished face map on the crop, linear, or None"""
    a = cv2.imread(P.w('tex', 'face_albedo.png'))
    if a is None:
        return None
    M = np.array([[a.shape[1] / C.k, 0, C.lo[0] * a.shape[1]], [0, a.shape[0] / C.k, C.lo[1] * a.shape[0]]])
    return unsrgb(cv2.warpAffine(a, M, (C.w, C.h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)[..., ::-1] / 255.).astype(np.float32)


def darkness(im, zone):
    """how much darker than the skin around, 0-1, inside the box of the zone, a quarter of the size"""
    x0, x1 = np.where(zone.any(0))[0][[0, -1]]
    y0, y1 = np.where(zone.any(1))[0][[0, -1]]
    g = blur(np.log(im[y0:y1, x0:x1] @ LUM.astype(np.float32) + .01), 5)
    m = zone[y0:y1, x0:x1].astype(np.float32)
    # column by column: the temple is darker than the forehead
    side = cv2.GaussianBlur(np.percentile(g, 75, axis=0).astype(np.float32)[None], (0, 0), 25)
    g = cv2.resize(np.maximum(side - g, 0) * blur(m, 12) ** 2, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
    return np.clip(g / max(float(np.percentile(g, 97)), .05), 0, 1).astype(np.float32)


def offset(a, b):
    """shift (in quarter texels) that lays the dark brow of b on that of a -> agreement 0-1, [x, y]"""
    r = (7, 24)
    big = cv2.copyMakeBorder(b, r[1], r[1], r[0], r[0], cv2.BORDER_CONSTANT, value=0)
    score = cv2.matchTemplate(big, a, cv2.TM_CCORR_NORMED)
    _, best, _, (x, y) = cv2.minMaxLoc(score)
    return float(best), np.array([x - r[0], y - r[1]], float)


def settle(P, C, im, zone):
    """a lifted brow in the best frames must not be traced too high: the picture is moved onto the brow of the finished face map"""
    a = face_map(P, C)
    if a is None:
        return im
    goal, mine = darkness(a, zone), darkness(im, zone)
    if float(np.percentile(goal, 90)) < .3:                                     # no brow in the face map either
        return im
    r, shift = offset(goal, mine)
    way = np.float32([[1, 0, shift[0]], [0, 1, shift[1]]])
    try:
        e, w = cv2.findTransformECC(goal, mine, way.copy(), cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-5),
                                    None, 7)
        if e > r - .1 and abs(w[:, :2] - np.eye(2)).max() < .3:
            r, way = e, w
    except cv2.error:
        pass                                                                    # the plain shift stays
    middle = np.array(goal.shape[::-1]) / 2
    move = (way[:, :2] @ middle + way[:, 2] - middle) * 4 * float(np.median(C.lu))
    if r < .55 or np.hypot(*move) > 1.2:
        P.warn('a brow in the frames could not be laid on the brow of the face map; compare brows.jpg with the page')
        return im
    print(f'      brow moved by {np.hypot(*move):.2f} cm onto the face map (agreement {r:.2f})')
    o = np.array([np.where(zone.any(0))[0][0], np.where(zone.any(1))[0][0]], float)
    t = way[:, 2] * 4 + o - way[:, :2] @ o
    return cv2.warpAffine(im, np.float32(np.c_[way[:, :2], t]), (C.w, C.h), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_REPLICATE).clip(0)


def fill_in(im, hole, rounds=500):
    """skin under the brow: smooth filling from the border (Laplace), coarse to fine"""
    k = 8
    small = cv2.resize(im, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA)
    h = cv2.resize(hole.astype(np.float32), small.shape[1::-1], interpolation=cv2.INTER_AREA) > .02
    m = (~h).astype(np.float32)[..., None]
    a = blur(small * m, 12) / np.maximum(blur(m[..., 0], 12), 1e-4)[..., None]
    a = np.where(h[..., None], a, small)
    for _ in range(rounds):
        a = np.where(h[..., None], cv2.blur(a, (3, 3), borderType=cv2.BORDER_REPLICATE), small)
    big = cv2.resize(a, im.shape[1::-1], interpolation=cv2.INTER_CUBIC)
    s = np.clip(blur(hole.astype(np.float32), 6) * 2, 0, 1)[..., None]
    return im * (1 - s) + big * s


def cover(C, im, side):
    """how much hair lies over every texel: tau = -ln(1 - cover), from the darkness against the skin around -> tau, mask, skin / hair
    brightness"""
    zone = C.zone(side)
    l = np.maximum(im @ LUM.astype(np.float32), 1e-4)
    out = zone & ~(cv2.erode(zone.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=12) > 0)
    skin = fill_in(np.dstack([l] * 3), zone)[..., 0]
    skin = np.maximum(skin, .5 * np.median(l[out]))
    rel = l / skin
    dark = float(np.clip(np.percentile(blur(rel, 1.5)[zone], .8), .03, .7))
    if dark > .62:                                                              # very light brows: weak but real lines
        dark = .55
    c = np.clip((1 - blur(rel, .7)) / (1 - dark * .8), 0, .90)
    tau = np.where(zone, -np.log(1 - c), 0).astype(np.float32)
    wide = blur(tau, 12)
    core = wide > max(.12, .30 * np.percentile(wide[zone], 97))
    n, lab, _, _ = cv2.connectedComponentsWithStats(core.astype(np.uint8))
    # the brow is the piece that lies along the landmarks, not a shadow of the lid
    if n > 1:
        line = np.zeros((C.h, C.w), np.uint8)
        cv2.polylines(line, [np.round(C.lm[side]).astype(np.int32)], False, 1, int(.5 / np.median(C.lu)))
        hits = np.bincount(lab[line > 0], minlength=n)
        hits[0] = 0
        core = np.isin(lab, np.where(hits > .1 * hits.max())[0])
        core &= lab > 0
    m = blur(cv2.dilate(core.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=int(.10 / np.median(C.lu))).astype(np.float32), 5)
    return tau * m, m > .5, dark, skin


def lay(C, tau, mask, side, rng, width=.0062, most=900):
    """puts hairs one by one along the dark lines until the darkness is used up -> list of (points on the crop, width), share that is
    left"""
    sx = 1. if side == 'L' else -1.
    under = .24 * blur(tau, 9)                                                  # part of the darkness is skin tone between the hairs
    t = np.maximum(tau - under, 0)
    area = C.lu * C.lv
    f = blur(t, 1.5) - blur(t, 8)
    gx, gy = cv2.Sobel(f, cv2.CV_32F, 1, 0) / C.lu, cv2.Sobel(f, cv2.CV_32F, 0, 1) / C.lv
    J = [blur(a, 10) + .3 * blur(a, 30) for a in (gx * gx, gy * gy, gx * gy)]
    th = .5 * np.arctan2(2 * J[2], J[0] - J[1]) + np.pi / 2
    coh = np.sqrt((J[0] - J[1]) ** 2 + 4 * J[2] ** 2) / (J[0] + J[1] + 1e-9)
    xs = np.where(mask.any(0))[0]
    a, b = np.percentile(np.where(mask)[1], [1, 99])
    along = np.clip((np.arange(C.w) - a) / max(b - a, 1), 0, 1)
    along = along if sx > 0 else 1 - along                                      # 0 beside the nose, 1 at the tail
    an = np.radians(np.interp(along, [0, .06, .15, .28, .5, .75, 1.], [72, 60, 42, 25, 12, -8, -34]))
    px, py = np.broadcast_to(sx * np.cos(an), (C.h, C.w)), np.broadcast_to(-np.sin(an), (C.h, C.w))
    dx, dy = np.cos(th), np.sin(th)
    sg = np.where(dx * px + dy * py < 0, -1, 1)
    # a line across the usual run is a wrinkle or a crossing
    k = np.clip(coh * 1.2, 0, .85) * np.clip(abs(dx * px + dy * py) * 1.6 - .3, 0, 1)
    dx, dy = dx * sg * k + px * (1 - k), dy * sg * k + py * (1 - k)
    n = np.hypot(dx, dy)
    dx, dy = dx / n, dy / n
    R0 = t * mask
    R, out = R0.copy(), []
    total = float((R * area).sum())
    sy, sxx = np.where(mask & (R > .08))
    if total <= 0 or len(sy) < 200 or not len(xs):
        return [], 1., under
    clipi = lambda x, y: (min(max(int(y), 0), C.h - 1), min(max(int(x), 0), C.w - 1))

    def walk(x, y, length, s, m, dev, bend):
        """follows the measured direction from a root, m steps, and keeps to the dark line of the hair"""
        q, step = [(x, y)], length / m
        for j in range(m):
            i = clipi(x, y)
            r = dev + s * bend * j / m
            c, e = dx[i] * np.cos(r) - dy[i] * np.sin(r), dx[i] * np.sin(r) + dy[i] * np.cos(r)
            x, y = x + s * c * step / C.lu[i], y + s * e * step / C.lv[i]
            o = max((float(R[clipi(x - e * v / C.lu[i], y + c * v / C.lv[i])]) - abs(v) * 14, v) for v in (-.012, -.006, 0, .006, .012))[1]
            x, y = x - e * o * .4 / C.lu[i], y + c * o * .4 / C.lv[i]
            q.append((x, y))
        return q
    u = np.linspace(0, 1, 36)
    prof = np.interp(u, [0, .12, .45, .8, 1.], [.75, 1., .95, .6, .22])
    for tries in range(40000):
        j = rng.integers(0, len(sy), 24)
        j = j[int((R[sy[j], sxx[j]] * (.7 + .6 * rng.random(24))).argmax())]
        y, x = float(sy[j]), float(sxx[j])
        if tries % 500 == 499 and (float((np.maximum(R, 0) * area).sum()) < .10 * total or len(out) >= most):
            break
        if R[sy[j], sxx[j]] < .06:
            continue
        fine = R0[sy[j], sxx[j]] < .30
        L = float(np.clip(rng.normal(np.interp(along[sxx[j]], [0, .1, .3, .6, 1.], [.42, .60, .80, .85, .66]) * (.85 if fine else 1), .19),
                          .22, 1.25))
        part, dev, bend = rng.uniform(.2, .75), rng.normal(0, .15) * (2 if rng.random() < .12 else 1), rng.normal(0, .30)
        q = np.array(walk(x, y, L * part, -1, 9, dev, bend)[::-1] + walk(x, y, L * (1 - part), 1, 9, dev, bend)[1:])
        if q.min() < 3 or q[:, 0].max() > C.w - 4 or q[:, 1].max() > C.h - 4:
            continue
        i = q.astype(int)
        good = R0[i[:, 1], i[:, 0]] > .045
        if good.mean() < .5:
            continue
        g0, g1 = int(np.argmax(good)), len(q) - int(np.argmax(good[::-1]))
        q = q[max(g0 - 1, 0):min(g1 + 2, len(q))]
        if len(q) < 7:
            continue
        s = np.r_[0, np.cumsum(np.hypot(np.diff(q[:, 0]) * C.lu[int(y), int(x)], np.diff(q[:, 1]) * C.lv[int(y), int(x)]))]
        p = np.stack([np.interp(u * s[-1], s, q[:, c]) for c in (0, 1)], 1)
        wd = width * np.exp(rng.normal(0, .2)) * (.62 if fine else 1.)
        lo, hi = np.floor(p.min(0)).astype(int) - 7, np.ceil(p.max(0)).astype(int) + 8
        lo, hi = np.maximum(lo, 0), np.minimum(hi, [C.w, C.h])
        a_ = np.zeros((hi[1] - lo[1], hi[0] - lo[0]), np.float32)
        ii = p.astype(int)
        np.add.at(a_, (ii[:, 1] - lo[1], ii[:, 0] - lo[0]), wd * prof * s[-1] / 36 / area[ii[:, 1], ii[:, 0]])
        a_ = blur(a_, 1.9)
        r = R[lo[1]:hi[1], lo[0]:hi[0]]
        if np.minimum(a_, np.maximum(r, 0)).sum() < .50 * a_.sum():
            continue
        r -= a_
        out.append((p[np.linspace(0, 35, KP).round().astype(int)], wd, s[-1]))
    return out, float((np.maximum(R, 0) * area).sum() / total), under


def loosen(q, wd, C, rng):
    """traced hairs look combed and end on one line: turn and slide them a little, scatter the lower edge, split thick ones"""
    two = rng.random(len(q)) < .45
    q, w = np.concatenate([q, q[two] + rng.normal(0, 2.0, (two.sum(), 1, 2))]), np.r_[np.where(two, wd * .62, wd), wd[two] * .55]
    n = len(q)
    mid, d = q[:, KP // 2], q[:, -1] - q[:, 0]
    cm = float(np.median(C.lu))
    _, i = cKDTree(mid).query(mid, k=min(26, n))
    mean = unit(np.median(unit(d)[i], 1))
    down = np.stack([-mean[:, 1], mean[:, 0]], 1)
    down *= np.where(down[:, 1:] < 0, -1, 1)
    nb = cKDTree(mid).query_ball_point(mid, .4 / cm)
    below = np.array([np.percentile((mid[a] - mid[k]) @ down[k], 94) for k, a in enumerate(nb)]) * cm
    edge = np.clip(1 - below / .17, 0, 1)
    off = np.where(rng.random(n) < .62, rng.exponential(.10, n).clip(0, .14), -.14 * rng.random(n)) * edge + rng.normal(0, .018, n)
    r = np.radians(rng.normal(0, 6, n) * (1 + .7 * edge))
    e = q - mid[:, None]
    e = np.stack([e[..., 0] * np.cos(r)[:, None] - e[..., 1] * np.sin(r)[:, None],
                  e[..., 0] * np.sin(r)[:, None] + e[..., 1] * np.cos(r)[:, None]], -1)
    e *= (1 - edge * rng.uniform(.1, .45, n))[:, None, None]
    q = mid[:, None] + e + (unit(d) * rng.normal(0, .10, (n, 1)) + down * off[:, None])[:, None] / cm
    return q, w * (1 - .45 * edge * rng.uniform(.5, 1, n)), 1 + .45 * edge * rng.random(n)


def brows(P, S, say):
    """traces both brows -> strands; writes the face map without the painted brows"""
    C, rng = Crop(P, S), np.random.default_rng(5)
    skin = np.array(P.look().get('skin', [.42, .24, .17]))
    H, rows, holes, shade = [], [], [], np.zeros((C.h, C.w), np.float32)
    keep = P.tune('hair', 'brows', 'traced')
    old = st.read(P) or st.empty()
    of_head = old['C0'][old['group'] == SCALP]
    head = np.median(of_head, 0) if len(of_head) > 500 else None
    for side in 'RL':
        im, n = flatten(P, S, C, side)
        if im is None:
            P.warn(f'no frame looks straight at the {"left" if side == "L" else "right"} brow')
            continue
        tau, mask, dark, base = cover(C, im, side)
        tau = tau * float(P.tune('hair', 'brow_dark', 1.))
        out, left, under = lay(C, tau, mask, side, rng) if mask.any() else ([], 1., tau * 0)
        shade = np.maximum(shade, under)
        holes.append(mask)
        if len(out) < 40:
            P.warn(f'the {"left" if side == "L" else "right"} brow is too faint to trace; it stays in the colour map')
            continue
        q, wd, light = loosen(np.array([o[0] for o in out]), np.array([o[1] for o in out]), C, rng)
        H.append(raise_brow(C, q, wd, light, tau, im, base, dark, skin, rng, head))
        size = st.length(H[-1]['P'])
        print(f'      brow {side}: {len(q)} hairs from {n} frames, {np.median(size):.2f} cm long, '
              + f'{left:.0%} of the darkness not used, hair / skin {dark:.2f}')
        say['brow_' + side] = len(q)
        rows.append(brow_picture(C, im, q, wd, light, dark, side, mask))
    if rows:
        P.sheet('brows', rows, 1800)
    albedo = P.w('tex', 'face_albedo.png')
    if os.path.exists(albedo):
        a = cv2.imread(albedo)
        if keep != 'painted' and len(H) and holes:
            a = without_brows(C, a, np.maximum.reduce(holes), shade)
        cv2.imwrite(P.w('tex', 'face_browless.png'), a)
    if keep == 'painted' or not H:
        return st.empty()
    return st.join(*H)


def sober(c):
    """dark hair is hardly redder than grey: takes out the red that the skin between thin hairs adds; light and red hair keep more of it"""
    lum = float(c @ LUM)
    cap = np.interp(lum, [.02, .08, .2], [2.4, 3.5, 6.])
    over = max(c[0] - cap * c[2], 0)
    return c + (lum - c) * over / max((cap - 1) * lum + over, 1e-6)


def like_hair(c, head):
    """skin that shines through between the thin hairs makes a brow redder than it is: a brow about as dark as the hair of the head
    (head: its colour, or None) takes two thirds of the tint from there, and keeps its own brightness"""
    if head is None or not .25 < float(c @ LUM) / max(float(head @ LUM), 1e-4) < 4:
        return c
    tint = .33 * c / float(c @ LUM) + .67 * head / float(head @ LUM)
    return tint * float(c @ LUM) / float(tint @ LUM)


def pigment(im, base, tau, dark, skin):
    """colour of the hairs themselves, from the darkest tenth of the brow against the skin around"""
    rel = im / np.maximum(base, 1e-4)[..., None]
    k = (tau > np.percentile(tau[tau > .05], 90)) if (tau > .05).any() else tau > 0
    tint = np.median(rel[k], 0) if k.any() else np.ones(3) * dark
    chroma = np.clip(tint / max(float(tint @ LUM), 1e-4), .5, 1.8)
    tone = float(np.clip(dark * .62, .035, .8)) * float(skin @ LUM)
    return sober(tone * chroma * (skin / float(skin @ LUM)) ** .6)


def brow_colour(P, S, skin):
    """colour of the brows for hair too short to show its own, or None when no frame shows a brow"""
    C = Crop(P, S)
    for side in 'RL':
        im, _ = flatten(P, S, C, side)
        if im is not None:
            tau, mask, dark, base = cover(C, im, side)
            if mask.any():
                return pigment(im, base, tau, dark, skin)
    return None


def raise_brow(C, q, wd, light, tau, im, base, dark, skin, rng, head=None):
    """from the flat crop to the head: hairs start in the skin and lift 3-10 % of their length; colour from the darkest places"""
    n, u = len(q), np.linspace(0, 1, KP)
    rm = lambda A: np.stack([bilin(A[..., c].astype(np.float32), q[..., 0].ravel() + .5, q[..., 1].ravel() + .5) for c in range(3)],
                            -1).reshape(n, KP, 3)
    X, N = rm(C.pos), unit(rm(C.nrm))
    L = st.length(X)
    i = np.clip(q.astype(int), 0, [C.w - 1, C.h - 1])
    dens = blur(tau, 7)[i[:, KP // 2, 1], i[:, KP // 2, 0]]
    layer = rng.random(n)
    lift = L * rng.uniform(.03, .10, n) + .05 * layer * np.clip(dens / 1.4, 0, 1)
    h = np.minimum(u / .3, 1)
    h = -.010 + (.010 + lift[:, None] * (h * (2 - h))[None])
    c = like_hair(pigment(im, base, tau, dark, skin), head)
    vary = np.exp(rng.normal(0, .28, n)) * np.where(rng.random(n) < .02, 2.2,
                                                    1) * light * (1 - .4 * np.clip(dens / 1.2, 0, 1) * (1 - layer))
    c = c[None] * vary[:, None] * (1 + rng.normal(0, .05, n)[:, None] * [1, 0, -1])
    W = wd[:, None] * np.interp(u, [0, .12, .45, .8, 1.], [.75, 1., .95, .6, .22])[None]
    r = i[:, 0]
    return dict(P=X + N * h[..., None], W=W, C0=np.clip(c * .88, 0, 1), C1=np.clip(c * 1.35, 0, 1), tri=C.tri[r[:, 1], r[:, 0]],
                bary=np.clip(C.bary[r[:, 1], r[:, 0]], 0, 1), group=np.full(n, BROW))


def brow_picture(C, im, q, wd, light, dark, side, mask):
    """photo of one brow laid flat, beside the traced hairs on filled skin"""
    zone = C.zone(side)
    x0, x1 = np.where(zone.any(0))[0][[0, -1]]
    y0, y1 = np.where(zone.any(1))[0][[0, -1]]
    clean = fill_in(im, cv2.dilate(mask.astype(np.uint8), np.ones((25, 25), np.uint8)) > 0)
    k = 3
    big = cv2.resize(clean[y0:y1, x0:x1], None, fx=k, fy=k, interpolation=cv2.INTER_LINEAR)
    order = np.argsort(light)
    ink = np.zeros(big.shape[:2], np.float32)
    for i in order[::-1]:
        p = np.round((q[i] - [x0, y0]) * k * 16).astype(np.int32)
        cv2.polylines(ink, [p], False, float(min(1., wd[i] / C.lu.mean() * k)), 1, cv2.LINE_AA, 4)
    s = np.clip(ink, 0, 1)[..., None]
    mine = big * (1 - s) + big * dark * .75 * s
    shown = lambda a: (srgb(shoulder(a / np.percentile(clean[zone] @ LUM, 60) * .32))[..., ::-1] * 255).astype(np.uint8)
    return [shown(cv2.resize(im[y0:y1, x0:x1], big.shape[1::-1], interpolation=cv2.INTER_CUBIC)), shown(mine)]


def without_brows(C, a, hole, shade):
    """the face map with skin instead of painted brows; a little of the tone between the hairs stays"""
    res = a.shape[0]
    x0, y0 = C.lo * res
    k = C.k / res
    M = np.array([[k, 0, -x0 * k], [0, k, -y0 * k]], np.float32)
    cut = cv2.warpAffine(a, M, (C.w, C.h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255
    hole = cv2.dilate(hole.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=int(.09 / np.median(C.lu))) > 0
    clean = fill_in(cut, hole)
    rng = np.random.default_rng(3)
    # skin grain from beside the brow, so that the place is not smooth as wax
    grain = cut - blur(cut, 5)
    ok = cv2.erode((~hole & C.ok).astype(np.uint8), np.ones((25, 25), np.uint8)) > 0
    amp = float(grain[ok].std()) if ok.any() else .01
    noise = np.dstack([blur(rng.standard_normal(hole.shape).astype(np.float32), 1.6)] * 3)
    s = np.clip(blur(hole.astype(np.float32), 6) * 1.5 - .25, 0, 1)[..., None]
    clean = clean + noise / noise.std() * min(amp, .02) * s
    clean = clean * (1 - .5 * np.clip(1 - np.exp(-shade * .8), 0, .5))[..., None]
    inv = cv2.invertAffineTransform(M)
    back = cv2.warpAffine(clean, inv, (res, res), flags=cv2.INTER_AREA)
    m = cv2.warpAffine(np.clip(blur(hole.astype(np.float32), 9) * 2, 0, 1) * (C.ok * 1.).astype(np.float32), inv, (res, res),
                       flags=cv2.INTER_LINEAR)[..., None]
    return np.clip(a * (1 - m) + back * 255 * m + .5, 0, 255).astype(np.uint8)


# ---------- lashes
def lash_line(S, V, side, up):
    """600 points along the edge on which the lashes stand, inner corner first: skin points nearest to the lash cards of the generic head"""
    g = S.ict['v'].astype(float)
    cards = g[LASHES]
    sx = 1 if side == 'L' else -1
    d, i = cKDTree(g[:NSKIN]).query(cards)
    root = np.unique(i[(d < .03) & (cards[:, 0] * sx > 0)])
    x = g[root, 0] * sx
    a, b = np.polyfit(x, g[root, 1], 1)
    # upper and lower row lie on both sides of the line through all of them
    mid = a * x + b
    ids = root[(g[root, 1] > mid) == up]
    ids = ids[np.argsort(g[ids, 0] * sx)]
    u, k = np.linspace(0, 1, 600), np.hanning(61)
    k /= k.sum()

    def line(X):
        """the edge for the points X, evenly spaced and smoothed"""
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(V[ids], axis=0), axis=1))]
        Y = np.stack([np.interp(u * t[-1], t, X[ids, c]) for c in range(3)], 1)
        return np.stack([np.convolve(np.pad(Y[:, c], 30, 'edge'), k, 'valid') for c in range(3)], 1)
    return line


def curve(root, sx, az, e0, e1, length, s):
    """one lash: az = degrees outward from straight ahead, e0 and e1 = degrees upward at root and tip"""
    a = np.radians(az)
    e = np.radians(e0 + (e1 - e0) * s ** .9)
    d = np.cos(e)[:, None] * np.array([np.sin(a) * sx, 0, np.cos(a)]) + np.sin(e)[:, None] * np.array([0, 1., 0])
    return root + np.r_[[np.zeros(3)], np.cumsum((d[:-1] + d[1:]) / 2 * (length / (len(s) - 1)), 0)]


def row(up, L, O, B, sx, rng, long, turn):
    """lashes of one lid: bundles whose tips run together, longest in the outer half -> list of (place on the line, points, width)"""
    out, s, N = [], np.linspace(0, 1, KP), lambda d: rng.normal(0, d)
    at_ = lambda x: int(np.clip(x * (len(L) - 1), 0, len(L) - 1))
    if not up:
        for x in np.sort(np.r_[.24 + .72 * (np.arange(12) + rng.random(12)) / 12, .27 + .66 * rng.random(12)]):
            az, ln = np.interp(x, [.25, .5, .75, 1.], [-12, 4, 28, 55]) + N(12), np.interp(x, [.24, .45, .75, .96],
                                                                                           [.10, .14, .20, .17]) * rng.uniform(.5, 1.2)
            for _ in range(int(rng.choice([1, 2, 3], p=[.4, .42, .18]))):
                k = at_(np.clip(x + N(.007), .23, .97))
                p = curve(L[k] + O[k] * rng.uniform(0, .02), sx, az + N(8), -44 + N(8), -30 + N(10), ln * long * rng.uniform(.7, 1.05), s)
                out.append((k, p, .0036 * rng.uniform(.7, 1.2), 2.4))
        return out
    LN = lambda x: np.interp(x, [.12, .24, .36, .52, .72, .86, .985], [.18, .30, .44, .56, .61, .54, .37]) * long
    AZ = lambda x: np.interp(x, [.12, .3, .5, .7, .85, 1.], [-20, -9, 6, 24, 42, 56])
    e0, e1 = -26 + 18 * turn, -9 + 37 * turn
    c = .13 + .855 * (np.arange(34) + rng.uniform(.05, .95, 34)) / 34
    for x in c:
        ln, az, a, b = LN(x) * rng.uniform(.80, 1.06), AZ(x) + N(6), e0 + N(5), e1 + N(7)
        i = at_(x)
        lead = curve(L[i], sx, az, a, b, ln, s)
        for _ in range(int(np.clip(round(np.interp(x, [.13, .3, .6, .95], [2.2, 3.4, 4.6, 4.4]) + N(1.)), 1, 8))):
            k = at_(np.clip(x + N(.0085), .12, .99))
            short = rng.random() < .16
            size = ln * (rng.uniform(.35, .6) if short else rng.uniform(.78, 1.05))
            p = curve(L[k] + O[k] * rng.uniform(-.008, .024) + B[k] * rng.uniform(-.004, .014), sx, az + N(7), a + N(7), b + N(8), size, s)
            t = s * size / ln
            g = np.stack([np.interp(t, s, lead[:, j]) for j in range(3)], 1)
            p = p + (g - p) * (rng.uniform(.25, .8) * (rng.random() > .1) * s ** 1.3)[:, None]
            out.append((k, p, .0062 * rng.uniform(.72, 1.08) * (.8 if short else 1) * np.interp(x, [.12, .35, .85, 1.], [.72, 1, 1, .85]),
                        1.))
    for x in rng.uniform(.15, .98, 26):                                         # single ones between the bundles
        k = at_(x)
        out.append((k, curve(L[k] + O[k] * rng.uniform(-.008, .024), sx, AZ(x) + N(13), e0 + N(9), e1 + N(12), LN(x) * rng.uniform(.4, .95),
                             s), .0066 * rng.uniform(.65, 1.), 1.2))
    return out


def lashes(P, S, say, base):
    """both rows of both eyes; every root hangs on the piece of skin that moves like the lid edge in a blink"""
    V, rng = P.head()['V'].astype(float), np.random.default_rng(7)
    f = P.w('moods.npz')
    z = np.load(f) if os.path.exists(f) and str(np.load(f)['stamp']) == P.head()['stamp'] else None
    names, E = ([str(n) for n in z['ex_names']], z['ex']) if z is not None else ([str(n) for n in S.ict['ex']], S.ict['E'])
    long, turn = float(P.tune('hair', 'lash_length', 1.)), float(P.tune('hair', 'lash_curl', 1.))
    mid = V[S.F].mean(1)
    tree = cKDTree(mid)
    s, H, worst = np.linspace(0, 1, KP), {k: [] for k in st.KEYS}, []
    for side in 'LR':
        sx, D = (1 if side == 'L' else -1), E[names.index('eyeBlink_' + side)].astype(float)
        eye = P.head()['eye_c']['LR'.index(side)]
        for up in (True, False):
            line = lash_line(S, V, side, up)
            L, M = line(V), line(D)
            T = unit(np.gradient(L, axis=0))
            O = unit(L - eye)
            B = unit(np.cross(T, O))
            B *= np.where(B[:, 1:2] < 0, -1, 1)
            for k, p, w, pale in row(up, L, O, B, sx, rng, long, turn):
                t = S.F[tree.query(p[0], k=60)[1]]
                A = np.stack([V[t[:, 1]] - V[t[:, 0]], V[t[:, 2]] - V[t[:, 0]]], -1)
                uv = np.einsum('nij,nj->ni', np.linalg.pinv(A), p[0] - V[t[:, 0]])
                b = np.clip(np.c_[1 - uv.sum(1), uv], 0, 1)
                b /= b.sum(1, keepdims=True)
                gap = np.linalg.norm(at(D, t, b) - M[k], axis=1)
                j = int((np.linalg.norm(at(V, t, b) - p[0], axis=1) + .35 * gap).argmin())
                worst.append(gap[j])
                c = np.clip(base * pale * rng.uniform(.7, 1.45), .002, .6)
                for key, v in dict(P=p, W=w * np.clip(1.12 - s ** 1.8, .10, 1), C0=c, C1=c * 1.25, tri=t[j], bary=b[j]).items():
                    H[key].append(v)
    H = {k: np.array(v) for k, v in H.items()}
    print(f"      lashes: {len(H['P'])}, root against lid edge in a blink: at most {max(worst):.3f} cm")
    say['lash_slip_cm'] = float(max(worst))
    P.guess('hair', 'number, length and turn of the lashes (a usual table)')
    return dict(H, group=np.full(len(H['P']), LASH))


# ---------- beard
def beard_map(S):
    """where a beard can grow, 0-1 per sample, read off the generic head: moustache, chin, jaw, a thin cheek, a fading neck, no lips"""
    x, y, z = abs(S.gen[:, 0]), S.gen[:, 1], S.gen[:, 2]
    lm = S.ict['v'][S.ict['lm']].astype(float)
    im = np.zeros((900, 900), np.uint8)
    cv2.fillPoly(im, [np.round((lm[48:60, :2] * [1, -1] + [4.5, 8]) * 100).astype(np.int32)], 1)
    im = cv2.dilate(im, np.ones((9, 9), np.uint8)).astype(np.float32)
    lips = bilin(cv2.GaussianBlur(im, (0, 0), 5), ((S.gen[:, 0] + 4.5) * 100), ((8 - y) * 100)) * (z > 8.5)
    upper = np.interp(x, [0, .7, 1.5, 2.5, 3.4], [-2.45, -2.4, -2.75, -3.5, -4.])
    soft = lambda a, b: fade(a, -b, b)
    mou = soft(-1.5 - .32 * x - y, .16) * soft(y - upper + .25, .12) * fade(x, 3.5, 2.6) * (z > 8.5) * (.72 + .28 * fade(x, .1, .45))
    link = np.exp(-((x - 3.) / .5) ** 2) * fade(y, -5.6, -4.6) * fade(y, -3., -3.7) * (z > 8) * .5
    soul = np.exp(-(x / .6) ** 2 - ((y + 5.) / .4) ** 2) * (z > 9) * .7
    line = np.interp(z, [1.5, 3, 5, 7, 9, 10.5], [1.8, .9, -.9, -2.6, -4.6, -5.4])
    jaw = soft(line - y, .8) * fade(z, 1.2, 2.4)
    bottom = np.interp(x, [0, 3.1, 5.7, 6.9], [-7.6, -6.9, -4.5, -1.5])
    neck = 1 - fade(bottom - y, .6, 2.8)
    cheek = .06 * soft(line + 1.3 - y, .7) * fade(z, 2, 4)
    return np.clip(np.maximum.reduce([mou, link, soul, jaw, cheek]) * neck * (1 - np.clip(lips * 1.5, 0, 1)) * (1 - S.zone['ear']), 0,
                   1), mou


def specks(P, S, dens):
    """dark specks on the beard area against those on forehead and upper cheek, share of hair class there, brightness against the skin
    beside"""
    cams = [c for c in seen.choose(P, 16) if abs(yaw_pitch(c)[0]) < 75]
    V = seen.load(P, S, cams, 90) if cams else []
    ref = (S.zone['face'] > .9) & (dens < .01) & (S.gen[:, 1] > .5)
    E, C = [], []
    for v in V:
        l = np.log(v.lin @ LUM.astype(np.float32) + .01)
        e = blur(np.maximum(blur(l, .12 * v.px) - blur(l, .018 * v.px), 0), .1 * v.px)
        q, ok, _ = v.see(S.X, S.N, .5)
        o = np.full(len(S.X), np.nan, np.float32)
        o[ok] = bilin(e, *q[ok, :2].T)
        if np.isfinite(o[ref]).sum() > 300:
            E.append(o / np.nanmedian(o[ref]))
        if v.seg is not None:
            k = ok & (dens > .6)
            C.append(float((v.seg[q[k, 1].astype(int), q[k, 0].astype(int)] == 1).mean()) if k.sum() > 100 else np.nan)
    if not E:
        return None, None
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        return np.nanmedian(E, 0), float(np.nanmean(C)) if C and np.isfinite(C).any() else None


def beard(P, S, say, base):
    """hairs at full length; the page cuts them to the wanted length. `beard` in look/hair.json is the length in the frames, cm"""
    said = P.j.get('answers', {}).get('beard')
    said = P.tune('hair', 'beard', said)
    if said in (False, 'no', 'none'):
        say['beard'] = 0.
        return st.empty()
    dens, mou = beard_map(S)
    e, share = specks(P, S, dens)
    strength = float(np.nanmedian(e[dens > .6])) if e is not None and np.isfinite(e[dens > .6]).any() else 0.
    say['beard_specks'] = round(strength, 2)
    if said is None and strength < 1.45 and not (share or 0) > .3:
        say['beard'] = 0.
        print(f'      no beard seen (specks {strength:.2f} x those on the cheek; 1.45 would count)')
        return st.empty()
    if e is not None:                                                           # patchy where the frames show fewer specks
        m = S.smooth(np.nan_to_num(e, nan=max(strength, 1.)), .5, 60)
        dens = dens * np.clip(.45 + .55 * m / max(strength, .5), .25, 1.25)
    known = isinstance(said, (int, float)) and not isinstance(said, bool)
    start = float(said) if known else dict(stubble=.05, short=.5, full=1.5).get(said, .5 if (share or 0) > .3 or strength > 8 else .05)
    if not known:
        P.guess('hair', f'the length of the beard ({start} cm)')
    full = float(P.tune('hair', 'beard_full', max(1., start * 1.15)))
    n = int(P.tune('hair', 'beard_count', 20000))
    rng = np.random.default_rng(41)
    patch = rng.standard_normal(700)
    pick = rng.permutation(len(S.X))[:700 * 6]
    dens = dens * np.exp(.2 * patch[cKDTree(S.X[pick[:700]]).query(S.X, workers=4)[1]] - .03)
    k = rng.permutation(np.where(rng.random(len(S.X)) < dens)[0])
    k = np.resize(k, n)
    X0, N, gen, mous = S.X[k], S.N[k], S.gen[k], mou[k] > .4
    tri, ba = S.skin.tri[k], S.skin.bary[k]
    # more hairs than samples: move the copies a little inside their triangle
    if n > len(np.unique(k)):
        ba = np.clip(ba + rng.normal(0, .18, ba.shape), .01, 1)
        ba /= ba.sum(1, keepdims=True)
        X0 = at(S.V, tri, ba)
    x, y, z = abs(gen[:, 0]), gen[:, 1], gen[:, 2]
    sg, r = np.sign(gen[:, 0]), rng.standard_normal((n, 8))
    chin = fade(y, -4.6, -5.8) * fade(x, 4.4, 2.6) * (z > 6)
    bottom = np.interp(x, [0, 3.1, 5.7, 6.9], [-7.6, -6.9, -4.5, -1.5])
    neck = fade(bottom - y, 0, 2.)
    L = full * (.70 + .30 * chin) * (1 - .7 * neck) * np.exp(.18 * r[:, 0])
    lip = np.interp(x, [0, .7, 1.5, 2.5, 3.4], [-2.45, -2.4, -2.75, -3.5, -4.])
    # the moustache ends over the lip
    L = np.where(mous, np.minimum(L, np.maximum(y - lip, 0) * 1.15 + .30 + .25 * fade(x, 1.4, 3.)), L)
    T = np.stack([sg * np.where(mous, .16 + .42 * np.clip(x / 1.3, 0, 1) + .75 * fade(x, 1.3, 2.8), .10), -np.ones(n),
                  -.28 * fade(z, 7, 3) * (1 - chin)], 1)
    T = unit(tangent(T + .22 * r[:, 1:4], N))
    lift = np.radians(np.clip(40 + 9 * r[:, 4], 18, 62)) * np.where(mous, .8, 1)
    D = T * np.cos(lift)[:, None] + N * np.sin(lift)[:, None]
    K = 24
    ds = L / (K - 1)
    q = X0 - .012 * N
    O = np.zeros((n, K, 3))
    O[:, 0] = q
    vol = (.10 + .16 * rng.random(n) + .22 * chin * rng.random(n)) * (1 - .6 * neck) * max(1, full)
    for j in range(1, K):
        s = j * ds
        _, m = S.skin.height(q)
        g = fade(s, .10, .85)[:, None]
        aim = T * (1 - .55 * g) + np.array([0, -1., 0]) * g * np.where(mous, .35, 1)[:, None] + m * (.42 * np.exp(-s / .38))[:, None]
        a = np.clip(ds * 4, 0, .5)[:, None]
        D = unit(D * (1 - a) + unit(aim) * a + .03 * rng.standard_normal((n, 3)))
        q = q + D * ds[:, None]
        h, m = S.skin.height(q)
        q = q + m * np.maximum(np.minimum(.03 + .42 * s, vol) * (s > .05) - h, 0)[:, None]
        O[:, j] = q
    c = rng.permutation(n)[:max(n // 9, 1)]
    d, i = cKDTree(X0[c]).query(X0, workers=4)
    U = np.linspace(0, 1, K)
    O += (O[c][i] - O) * (U[None] ** 1.4 * (.42 * np.clip(L / .8, 0, 1) * (d < .45))[:, None])[..., None]
    X = wind(st.resample(O), .035 * np.exp(.3 * r[:, 5]) * np.where(mous, .55, 1.), .6 * np.exp(.18 * r[:, 6]),
             rng.standard_normal(len(c))[i] + .2 * r[:, 7], rng)
    grey = float(P.tune('hair', 'beard_grey', say.get('grey', 0.)))
    white = (rng.random(n) < grey)[:, None]
    col = np.where(white, [.42, .41, .37], np.clip(base * 1.15 * np.exp(.3 * r[:, 1:2]), .002, .6))
    W = .0105 * np.exp(.16 * r[:, 3:4]) * (1 - .45 * np.linspace(0, 1, KP)[None] ** 2)
    say['beard'] = round(start, 2)
    print(f'      beard: {n} hairs, full length {np.median(st.length(X)):.2f} cm, starts at {start} cm')
    return dict(P=X, W=np.broadcast_to(W, (n, KP)).copy(), C0=col, C1=col * 1.15, tri=tri, bary=ba, group=np.full(n, BEARD))


def beard_picture(P, S, skin):
    """beard.jpg: three frames beside all strands in the same camera"""
    H = st.read(P)
    H['P'] = H['P'].astype(float)
    full = max(float(P.tune('hair', 'beard_full', 1.)), 1.)
    H = st.take(H, np.linalg.norm(H['P'][:, 0] - [0, -3, 8], axis=1) < 13)
    opened, body = st.openness(H, st.Skin(S.V, S.F)), np.tile(skin, (len(S.V), 1))
    turned = [(c, abs(yaw_pitch(c)[0]), abs(yaw_pitch(c)[1])) for c in seen.choose(P, 40)]
    top, low = [], []
    for yaw in (0, 45, 90):
        c = min(turned, key=lambda t: abs(t[1] - yaw) + .5 * t[2])[0]
        s = min(1., 900 / c['h'])
        im, _ = st.draw(H, S.V, S.F, body, c, s, opened)
        photo = cv2.resize(P.frame(c['clip'], c['idx']), (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA)
        (x, y, _), r = project(np.array([[0., -4.5, 6.]]), c, s)[0], int(8.5 * c['f'] * s / np.linalg.norm(c['t']))
        x, y = int(np.clip(x, r, max(im.shape[1] - r, r))), int(np.clip(y, r, max(im.shape[0] - r, r)))
        cut = lambda a: cv2.resize(a[y - r:y + r, x - r:x + r], (600, 600), interpolation=cv2.INTER_AREA)
        top.append(cut(photo))
        low.append(cut((srgb(shoulder(im))[..., ::-1] * 255).astype(np.uint8)))
    P.sheet('beard', [top, low], 1800)
    print(f'      beard.jpg shows the full length ({full:.1f} cm or more); the page starts at the length of the frames')


# ---------- all of it
def build(P, only, say):
    """renews brows, lashes and beard (or one of them) in work/hair.npz"""
    S = seen.Samples(P)
    old = st.read(P) or st.empty()
    skin = np.array(P.look().get('skin', [.42, .24, .17]))
    if only in (None, 'brows'):
        b = brows(P, S, say)
        st.merge(P, BROW, b)
        old = st.read(P)
    dark = old['C0'][(old['group'] == BROW)]                                    # lashes and beard take the darker half of the brow colour
    if not len(dark):
        dark = old['C0'][old['group'] == 0]
    lum = dark @ LUM if len(dark) else np.zeros(0)
    base = np.median(dark[lum <= np.percentile(lum, 50)], 0) if len(dark) else skin * .07
    if only in (None, 'lashes'):
        st.merge(P, LASH, lashes(P, S, say, np.clip(base, .006, .25) * .8))
    if only in (None, 'beard'):
        b = beard(P, S, say, base)
        st.merge(P, BEARD, b)
    H, rep = st.seat(P, st.read(P), P.head()['V'])
    st.write(P, H, P.head()['stamp'])
    if rep['buried'] > .01:
        raise RuntimeError(f"{rep['buried']:.1%} of the hair lies under the skin: a fault of the program, not of the recordings")
    if only in (None, 'beard') and len(b['P']):
        beard_picture(P, S, skin)
    return say
