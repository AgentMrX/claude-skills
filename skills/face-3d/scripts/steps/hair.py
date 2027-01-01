"""Step hair: finds where hair grows, how high, how long and which way, and grows strands that repeat it; then brows, lashes and beard."""
import json
import os
import warnings
import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree
import bake
import facehair
import hairgrow as grow
import hairseen as seen
import strands as st
from core import project
from hairseen import LUM, bilin
from project import NSKIN, Stop, shoulder, srgb, yaw_pitch
from strands import SCALP, fade

NEEDS = ['cams.npz', 'head.npz', 'frames.json']
MAKES = ['hair.npz', 'tex/face_scalp.png', 'tex/head_scalp.png', 'look/hair.json']
USES = ['tex/face_albedo.png', 'look/skin.json']                                # brows are laid on those of the skin map
HEAD = True
STYLES = ('auto', 'bald', 'shaved', 'short', 'long', 'tied', 'covered')
WHITE = np.array([.60, .585, .52])                        # a hair without pigment
ASK = 'I cannot see your {}. Bow your head and show temples, crown and nape, three seconds each, 30 cm away.'


def args(p):
    """options on the command line; everything that belongs to the person goes to tune.hair instead"""
    p.add_argument('--fast', action='store_true', help='a third of the strands and no correction round, for a quick look')
    p.add_argument('--only', choices=['brows', 'lashes', 'beard'], help='renew this one group and keep the rest')


# ---------- the same measuring on photos and on the drawn hair
def silhouette(H, v):
    """matte of head + strands in the camera of a view, 0-255"""
    q = project(H['P'][:, ::2].astype(float), v.c, v.s)
    d = np.zeros(v.h * v.w, np.float32)
    steps = int(np.clip(np.percentile(np.linalg.norm(np.diff(q[..., :2], axis=1), axis=2), 90) / 1.5, 1, 14))
    for k in range(q.shape[1] - 1):
        run = np.linalg.norm(q[:, k + 1, :2] - q[:, k, :2], axis=1) / steps * H['W'][:, 2 * k + 1] * v.px
        for t in (np.arange(steps) + .5) / steps:
            p = q[:, k] * (1 - t) + q[:, k + 1] * t
            ok = (p[:, 0] > 0) & (p[:, 1] > 0) & (p[:, 0] < v.w) & (p[:, 1] < v.h)
            d += np.bincount(p[ok, 1].astype(int) * v.w + p[ok, 0].astype(int), run[ok], v.h * v.w).astype(np.float32)
    share = 1 - np.exp(-cv2.GaussianBlur(d.reshape(v.h, v.w), (0, 0), max(.6, .06 * v.px)))
    return (np.maximum(share, v.on >= 0) * 255).astype(np.uint8)


class Drawn:
    """a view whose photo and matte are replaced by the drawn hair, so that the measuring functions can look at our own result"""

    def __init__(s, v, mask, lin=None, cheek=None, hair=None):
        s.__dict__.update({k: a for k, a in v.__dict__.items() if k in ('c', 'clip', 'idx', 'C', 'dist', 's', 'px', 'h', 'w', 'on', 'z',
                                                                        'q')})
        s.mask, s.lin, s.cheek, s.hair, s.seg, s.nomatte = mask, lin, cheek, hair, None, False
        s.see = v.see


def edge_error(v, mine, S):
    """mean distance in cm between our outline and the matte, only where hair makes the outline"""
    photo = v.mask > 128
    if v.nomatte or not photo.any():
        return np.nan
    near = lambda m: distance_transform_edt(~m)
    rim = lambda m: m & ~(cv2.erode(m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    e = rim(mine > 128)
    yy, xx = np.where(e)
    hairy = cv2.dilate((v.hair > .6).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=max(1, int(.5 * v.px)))
    ear = project(S.V[:NSKIN][S.ears], v.c, v.s)
    ok = (xx > 6) & (yy > 6) & (xx < v.w - 7) & (yy < v.h - 7) & (hairy[yy, xx] > 0) & (yy < np.percentile(ear[:, 1], 60))
    if ok.sum() < 40:
        return np.nan
    return float(np.minimum(near(rim(photo))[yy[ok], xx[ok]] / v.px, 3).mean())


def line_error(v, S, a):
    """mean distance in cm between our hairline and the border of the hair in the picture"""
    q, ok, _ = v.see(S.X, S.Ns, .5)
    ok &= (S.zone['can'] > .5) | (S.zone['face'] > .5)
    k = np.where(ok)[0]
    if len(k) < 2000:
        return np.nan
    p = bilin(v.hair, *q[k, :2].T)
    near = S.tree.query(S.X[k], k=9)[1]
    edge = (a[near].max(1) > .5) & (a[near].min(1) < .5)
    border = np.sqrt(S.per) * edge.sum() / 3                                    # length of the line in cm, from the points beside it
    band = cKDTree(S.X[k[edge]]).query(S.X[k])[0] < 2 if edge.sum() > 30 else np.zeros(len(k), bool)
    return float((((p > .5) != (a[k] > .5)) & band).sum() * S.per / border) if border > 4 else np.nan


# ---------- colour
def ratio(V, S, H_, a, over=False):
    """brightness of the hair divided by that of the bare skin beside it, per sample: a low middle over the views, because shine is not
    colour. over: the hair is long and may lie on the skin, so the picture must say what is bare
    -> (n,), number of views, the colour cast of the hair against the skin (rgb, brightness 1), and how red it is there (1 = like skin)"""
    lift = S.X + S.Ns * (np.minimum(H_, 6) * .8)[:, None]
    n = len(S.X)
    bare = np.where((a < .02) & S.beside.bare)[0]

    def one(v):
        """brightness of the hair divided by the bare skin beside it, in one view, and the colour of its darker half"""
        im = cv2.GaussianBlur(v.lin, (0, 0), max(.6, .12 * v.px))
        l, val = im @ LUM.astype(np.float32), np.zeros(n, np.float32)
        q, ok, _ = v.see(S.X, S.N, .35)
        b = bare[ok[bare]]
        b = b[bilin(v.mask, *q[b, :2].T) > 230]
        b = b[bilin(v.hair, *q[b, :2].T) < .25] if over else b
        val[b] = bilin(l, *q[b, :2].T)
        ref = S.beside(val, b)
        q, ok, _ = v.see(lift, S.Ns, .35, 1.2 + float(np.median(H_)))
        k = np.where(ok & (a > .6) & np.isfinite(ref))[0]
        k = k[bilin(v.mask, *q[k, :2].T) > 230]
        k = k[bilin(v.hair, *q[k, :2].T) > .6] if over else k
        o = np.full((2, n), np.nan, np.float32)
        o[0, k] = bilin(l, *q[k, :2].T) / ref[k]
        if len(k) < 500 or len(b) < 300:
            return o, None
        here = bilin(im, *q[k, :2].T)
        skin = np.median(bilin(im, *v.see(S.X, S.N, .35)[0][b, :2].T), 0)
        c = np.median(here[o[0, k] <= np.median(o[0, k])], 0) / skin            # the darker half: less skin between the hairs
        o[1, k] = (here[:, 0] + .002) / (here[:, 2] + .002) * skin[2] / skin[0]
        return o, c / max(float(c @ LUM), 1e-4)
    A = seen.parallel(one, V)
    R, cast = np.array([o for o, _ in A]), [c for _, c in A if c is not None]
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        red = np.nanmedian(R[:, 1], axis=0)
        return np.nanpercentile(R[:, 0], 40, axis=0), np.isfinite(R[:, 0]).sum(0), np.median(cast, 0) if cast else np.ones(3), red


class Colour:
    """pigment and grey share for every place on the skull, corrected until the drawn hair is as bright beside the skin as in the frames"""

    def __init__(s, P, S, V, H_, a, skin, long_=False):
        s.S = S
        R, n, cast, red = ratio(V, S, H_, a, long_)
        far = cKDTree(S.X[(a < .02) & S.beside.bare]).query(S.X, workers=4)[0]  # cm to the next bare skin
        full = np.where(a > .5)[0]
        ok = (n >= 2) & np.isfinite(R) & (a > .6) & (far > .7)                  # at the very edge skin shines through
        s.known = ok.sum() > 800
        k = np.where(ok)[0] if s.known else full
        s.k = k[np.random.default_rng(4).permutation(len(k))[:9000]]
        s.tree = cKDTree(S.X[s.k])
        d, i = s.tree.query(S.X[s.k], k=min(400, len(s.k)), workers=4)
        # the farther the skin, the less it knows about the light on the hair
        sure = np.exp(-(far[s.k] / 3) ** 2) + .03
        w = np.exp(-(d / 1.8) ** 2) * sure[i]
        s.i, s.w = i, w / w.sum(1, keepdims=True)
        s.want = np.clip(s.middle(R[s.k]) if s.known else np.full(len(s.k), .12), .004, 3)
        lum = float(np.asarray(skin) @ LUM)
        l = np.maximum(s.want - .045, .006) * lum * 1.6                         # brightness of the hair itself, without shine, less shaded
        base = float(np.percentile(l, 25))
        tint = np.asarray(skin) / lum * np.clip(cast, .5, 1.8)
        s.tint = tint / float(tint @ LUM)
        coloured = float((s.tint.max() - s.tint.min()) / s.tint.max())
        s.light = base > .09 and coloured > .3                                  # blond or red: white hairs cannot be told from light ones
        given = P.tune('hair', 'grey', None)
        # brighter than the darkest quarter: white hairs between dark ones
        g = np.clip((l - 1.25 * base) / (float(WHITE @ LUM) * .62), 0, .75)
        some = (g > .06).mean() > .12 and not s.light and not long_             # on long hair bright bands are shine
        # white hairs are less red than dark ones, skin between hairs is more red
        if some and s.known:
            red = s.middle(np.nan_to_num(red[s.k], nan=float(np.nanmedian(red[s.k]))))
            more = float(np.median(red[g > .06]) / np.median(red[g <= max(np.percentile(g, 30), .01)]))
            # a place is a mixture of both. Single hairs tell more; and white ones come at the temples first, shine lies on top
            strand, light = seen.light_strands(P, S, V)
            up = S.X[s.k, 1] > 9.5
            sides = g[~up].mean() > 1.3 * g[up].mean() if up.any() and (~up).any() else False
            single = strand < .9 and light > .08 and sides
            g = g if single else g * fade(more, 1.04, .98)
            some = single or more < 1.03
            print(f'      lighter places are {more:.2f} x as red as the dark ones, single light hairs {strand:.2f} x and {light:.0%} as '
                  'bright as skin: ' + ('white hairs' if some else 'skin shines through, not grey'))
            if some and given is None:
                print(f'LOOK  white hairs: {g[~up].mean():.0%} at the sides, {g[up].mean():.0%} on top. Wrong? Then set tune.hair.grey: '
                      'one share, or [at the sides, on top]')
            if not some:
                print('LOOK  are there white hairs in the photos all the same? Then set tune.hair.grey: one share, '
                      'or [at the sides, on top]')
        s.g = s.told(given) if given is not None else g if some else np.zeros(len(l))
        s.fixed = given is not None or not some
        s.l = s.even(np.where(s.g > .01, np.minimum(l, 1.25 * base), l))

    def told(s, given):
        """share of white hairs as the person or Claude gave it: one number, or [at the sides, on top]"""
        side, top = given if isinstance(given, list) else (given, given)
        up = fade(s.S.X[s.k, 1], 7.5, 10.5)
        return float(side) * (1 - up) + float(top) * up

    def even(s, l):
        """one person has one pigment: places much lighter or darker than the usual are light and shade, not colour"""
        m = float(np.median(l))
        return np.clip(l, m / 1.4, m * 1.4).clip(.003, .7)

    def mean(s, v):
        """average over the neighbourhood"""
        return (s.w * v[s.i]).sum(1)

    def middle(s, v):
        """weighted median of the neighbourhood, then its average: single bright places are lamps, not grey hair"""
        q = v[s.i]
        r = np.argsort(q, 1)
        half = (np.cumsum(np.take_along_axis(s.w, r, 1), 1) < .5).sum(1)
        return s.mean(np.take_along_axis(q, r, 1)[np.arange(len(q)), half.clip(0, q.shape[1] - 1)])

    def paint(s, H, seed=3):
        """gives every scalp strand its root and tip colour"""
        rng = np.random.default_rng(seed)
        d, i = s.tree.query(H['P'][:, 0], k=60, workers=4)
        # places without skin beside them take the colour of their surroundings
        w = 1 / (d + .6) ** 2
        w /= w.sum(1, keepdims=True)
        l, g = (w * s.l[i]).sum(1), (w * s.g[i]).sum(1)
        # far from everything that was seen: the mean of both sides at that height, not the last strip before the dark
        guess, up = 1 - fade(d[:, 0], 3., .8), H['P'][:, 0, 1]
        near = np.exp(-((np.arange(-12, 19)[:, None] - s.S.X[s.k, 1]) / 1.5) ** 2) + 1e-6
        level = lambda v: np.interp(up, np.arange(-12, 19), (near * v).sum(1) / near.sum(1))
        l, g = l + (level(s.l) - l) * guess, g + (level(s.g) - g) * guess
        g = .8 * g + .2 * s.g.mean()                                            # who has white hairs has a few of them everywhere
        n = len(l)
        vary = np.exp(.22 * rng.standard_normal((n, 1)) + rng.standard_normal((n, 3)) * [.03, .02, .04])
        white = (rng.random(n) < g)[:, None]
        long = float(np.median(st.length(H['P'])))
        ends = np.array([.86, 1.14]) if long < 8 else np.array([.74, 1.30])     # tips are bleached by the sun
        c = np.clip(l[:, None] * s.tint * vary, .002, .8)
        H['C0'] = np.where(white, WHITE * np.exp(.10 * rng.standard_normal((n, 1))), c * ends[0])
        H['C1'] = np.where(white, WHITE * 1.05, c * ends[1])
        return H

    def correct(s, R):
        """one round: R = hair / skin on the drawn hair -> mean error in % before the correction"""
        r = np.maximum(s.mean(np.where(np.isfinite(R[s.k]), R[s.k], s.want)), 1e-3)
        k = np.clip((np.maximum(s.want - .045, .006) / np.maximum(r - .045, .006)) ** .75, .35, 2.2)
        grey = (s.g > .03) & ~s.fixed
        s.g = np.where(grey, np.clip(s.g * k, .004, .9), s.g)
        s.l = s.even(s.l * np.where(grey, k ** .25, k))
        return float(np.mean(abs(r - s.want)) / max(np.mean(s.want), .1)) * 100


def paint_maps(P, S, a, name='scalp'):
    """tex/face_scalp.png and head_scalp.png: how much the skin is darkened by the hair that stands on it, 0-255"""
    ict, V = P.ict(), P.head()['V']
    if (a < .5).any() and (a > .5).any():                                       # the skin gets dark slowly behind the hairline, not at once
        a = a * (.3 + .7 * fade(cKDTree(S.X[a < .5]).query(S.X, workers=4)[0], 0, 1.))
    for tile, n in ((0, 'face'), (1, 'head')):
        lay = bake.layout(ict, V, tile, 1024)
        o = np.zeros((1024, 1024), np.float32)
        d, i = S.tree.query(lay['pos'][lay['ok']], k=5, workers=4)
        w = 1 / (d + .03)
        o[lay['ok']] = (w * a[i]).sum(1) / w.sum(1) * (d[:, 0] < .5)
        wide = cv2.dilate(o, np.ones((9, 9), np.uint8))
        o = np.where(lay['ok'], o, wide)
        cv2.imwrite(P.w('tex', f'{n}_{name}.png'), (np.clip(cv2.GaussianBlur(o, (0, 0), 1.5), 0, 1) * 255).astype(np.uint8))


def covered(S, H, g=.3):
    """how much of the skin the drawn hair hides, per sample: beside a parting long hair leaves it bare"""
    lo = S.V.min(0) - 2
    n = np.ceil((S.V.max(0) + 2 - lo) / g).astype(int)
    step = np.linalg.norm(np.diff(H['P'], axis=1), axis=2)
    room = np.zeros(n)
    for f in (.17, .5, .83):
        q = ((H['P'][:, :-1] * (1 - f) + H['P'][:, 1:] * f - lo) / g).astype(int)
        ok = ((q >= 0) & (q < n)).all(2)
        np.add.at(room, tuple(q[ok].T), (step * H['W'][:, :-1])[ok] / 3)
    room = gaussian_filter(room, 1.) / g ** 3
    deep = sum(map_coordinates(room, ((S.X + S.Ns * h - lo) / g - .5).T, order=1) for h in (.15, .45, .75, 1.05)) * .3
    return 1 - np.exp(-.5 * deep)


def skin_colour(S, a, skin, dark=.80):
    """colour per point of the head for our own pictures: skin, darker under hair"""
    i = S.tree.query(S.V, k=6, workers=4)[1]
    return np.array(skin)[None] * (1 - dark * np.clip(a[i].mean(1), 0, 1))[:, None]


# ---------- the step
def kind_of(P, V, S, say):
    """bald, shaved, covered or hair: from the class pictures, else from the difference between scalp and face"""
    want = P.tune('hair', 'style', 'auto')
    if want == 'auto' and P.j.get('answers', {}).get('hair') in STYLES:
        want = P.j['answers']['hair']
    if want not in STYLES:
        raise Stop(f'tune.hair.style is "{want}"', 'use one of: ' + ', '.join(STYLES))
    share = seen.scalp_classes(V, S)
    if share:
        say['scalp_hair'] = round(float(share[0]), 2)
    if want != 'auto':
        return want
    if share and share[1] > .4:
        return 'covered'
    if share and share[0] >= .40:
        return 'auto'
    far = seen.unlike_skin(V, S)
    if far is not None:
        say['unlike_skin'] = round(far, 2)
        print(f'      the scalp differs from the face by {far:.1f} (under 1 = bare skin)')
    # called skin by the class pictures, but darker and rougher: stubble
    if share:
        return 'bald' if share[0] < .15 and (far is None or far < 1.5) else 'shaved'
    if far is not None and far < 1:
        return 'bald'
    P.guess('hair', 'that it is hair: without the class pictures a cap or a scarf looks the same (then set tune.hair.style to covered)')
    return 'auto'


def bare(P, S, V, kind, say):
    """no hair on the scalp: empty paint, honest words"""
    if kind == 'covered':
        P.warn('the hair is covered in the recordings: the head is shown without hair and without the cover')
        P.guess('hair', 'the shape of the head under the cover, and all hair')
    else:
        print('      the scalp is bare: no strands on the head')
    none = np.zeros(len(S.X))
    paint_maps(P, S, none)
    st.merge(P, SCALP, st.empty())
    sheets(P, S, V, [], st.empty(), none, np.array(P.look().get('skin', [.42, .24, .17])))
    say.update(bald=True, style=kind, length=0., grey=0., tint=[1, 1, 1])


def unseen(P, S, views):
    """names the parts of the scalp that no frame shows, and asks for them"""
    o = []
    for part, name in (('back', 'back'), ('top', 'crown'), ('side', 'temples')):
        k = (S.zone[part] > .5) & (S.zone['usual'] > .6)
        if k.any() and (views[k] < 2).mean() > .4:
            o.append(name)
            P.guess('hair', f'the hair at the {name}: no frame shows it')
    if o:
        P.warn(ASK.format(' and your '.join(o)))
    return o


def cheek_of(im, v, S):
    """colour of the cheek in a drawn picture"""
    k = np.where(S.zone['cheek'] > .9)[0][::3]
    q, ok, _ = v.see(S.X[k], S.N[k], .45)
    return np.maximum(np.median(bilin(im, *q[ok, :2].T), 0), .004) if ok.sum() > 60 else None


def drawn_ratio(S, H, H_, a, body, small, opened, over=False):
    """the same measure as `ratio`, taken from the drawn hair in the cameras of the frames, or None"""
    def one(v):
        """the drawn hair in one camera, ready to be measured like a frame"""
        im, share = st.draw(H, S.V, S.F, body, v.c, v.s, opened, fine=1.)
        ck = cheek_of(im, v, S)
        return None if ck is None else Drawn(v, (np.maximum(share, v.on >= 0) * 255).astype(np.uint8), im, ck, share)
    D = [d for d in seen.parallel(one, small, 3) if d]
    return ratio(D, S, H_, a, over)[0] if len(D) > 2 else None


def small_views(P, S, V):
    """a few of the views at less than half the size, for drawing"""
    return [seen.View(P, v.c, S, 20) for v in [v for v in V if not getattr(v, 'faceless', False)][:14]]


def tone(P, S, V, H, H_, a, col, skin, rounds, over=False):
    """draws the hair in the cameras of the frames and corrects its colour until hair / cheek agrees"""
    body, small, err = skin_colour(S, a, skin), small_views(P, S, V), []
    H = col.paint(H)
    if not col.known or len(small) < 3:
        return H, None
    opened = st.openness(H, st.Skin(S.V, S.F))
    for r in range(rounds + 1):
        R = drawn_ratio(S, H, H_, a, body, small, opened, over)
        if R is None:
            return H, None
        keep = col.g.copy(), col.l.copy()
        err.append(col.correct(R))
        if r == rounds:
            col.g, col.l = keep
            break
        H = col.paint(H)
    print('      brightness of the hair against the skin beside it, mean error: ' + ' > '.join(f'{e:.0f}' for e in err) + ' %')
    return H, err[-1]


def stubble_tone(P, S, V, H, H_, a, col, skin):
    """a shaved head: the hairs have the colour of the brows; their number and the shade under them change until the brightness agrees;
    when all hairs are used and it is still too light, the hairs get darker -> strands, error in %, share of the full shade"""
    c = facehair.brow_colour(P, S, skin)
    lum = float(np.asarray(skin) @ LUM)
    c = np.array([.12, .10, .08]) * lum if c is None else c
    col.tint, col.l, col.g, col.fixed = c / float(c @ LUM), np.full(len(col.l), float(c @ LUM)), col.g * 0, True
    H = col.paint(H)
    small = small_views(P, S, V)
    if not col.known or len(small) < 3:
        return H, None, .6
    order, want = np.random.default_rng(9).permutation(len(H['P'])), float(np.median(col.want))
    part, opened, err, dark = .6, st.openness(H, st.Skin(S.V, S.F)), [], 1.
    for _ in range(6):
        k = order[:int(len(order) * min(1., part * 1.2))]
        R = drawn_ratio(S, st.take(H, k), H_, a, skin_colour(S, a * part, skin), small, opened[k])
        if R is None:
            break
        r = float(np.nanmedian(R[col.k]))
        err.append(100 * abs(r - want) / max(want, .1))
        if err[-1] < 4:
            break
        if part == 1 and r > want:
            darker = max(.25, dark * max(want / r, .5))
            if darker == dark:
                break
            col.l, dark = col.l * darker / dark, darker
            H = col.paint(H)
            continue
        part = float(np.clip(part * np.clip((1.02 - want) / max(1.02 - r, .02), .4, 1.6), .08, 1.))
    k = order[:int(len(order) * min(1., part * 1.2))]
    print('      brightness of the stubble against the skin beside it, error: ' + ' > '.join(f'{e:.0f}' for e in err) + ' %')
    return st.take(H, np.sort(k)), err[-1] if err else None, part


def shape(P, S, V, held, F, T, L, a, H_, how, rounds):
    """grows the hair and corrects its height until its outline fits the mattes -> strands, fields, errors on frames kept apart"""
    X, h = how['measured']
    log = []
    for r in range(rounds + 1):
        H = how['grow'](F, T, L, H_)
        some = st.take(H, slice(None, None, max(1, len(H['P']) // 40000)))
        some['W'] = some['W'] * len(H['P']) / max(len(some['P']), 1)
        mine = seen.parallel(lambda v: silhouette(some, v), held or V[:8], 3)
        log.append(float(np.nanmean([edge_error(v, m, S) for v, m in zip(held or V[:8], mine)] + [np.nan])))
        if r == rounds or how.get('hull') or not np.isfinite(log[-1]) or (r and log[-1] < .12):
            break
        D = seen.parallel(lambda v: Drawn(v, silhouette(some, v)), V, 3)
        _, h2 = seen.height(D, S, a, how['far'])
        ok = np.isfinite(h) & np.isfinite(h2)
        if ok.sum() < 200:
            break
        d, i = cKDTree(X[ok]).query(S.X, k=60, workers=4)
        w = np.exp(-(d / 1.1) ** 2) + 1e-9
        H_ = np.clip(H_ + .75 * np.clip((w * (h - h2)[ok][i]).sum(1) / w.sum(1), -1, 2.) * fade(d[:, 0], 3, 1), .08, None)
        H_ = seen.no_holes(S, H_, a)
        F = grow.Fields(S, a, H_)
        L = lengths(P, F)
    print('      outline of the hair, frames kept apart: ' + ' > '.join(f'{q:.2f}' for q in log) + ' cm')
    return H, F, H_, log[-1]


def lengths(P, F):
    """length of the hair from its height: short hair lies half flat"""
    k = float(P.tune('hair', 'length', 1.))
    return F.smooth(1.35 * F.H + .6 * fade(F.H, .15, .8), 1.) * k


def scalp(P, o, say):
    """the hair of the head, from the frames to strands"""
    S = seen.Samples(P)
    cams = seen.choose(P, 24 if o.fast else 36)
    if len(cams) < 4:
        raise Stop('fewer than four solved frames show the hair', ASK.format('hair'))
    V = seen.load(P, S, cams, 45)
    kind = kind_of(P, V, S, say)
    if kind in ('bald', 'covered'):
        return bare(P, S, V, kind, say)
    if kind == 'shaved' and say.get('scalp_hair', 1) < .4:                      # the class pictures do not see stubble
        for v in V:
            v.seg = None
    say['apart'] = seen.hairness(V, S)
    if min(q or 1. for q in say['apart'].values()) < .8:
        P.warn('hair and skin look alike in some clips; if the head is bald or shaved say so: tune.hair.style = bald or shaved')
    p, views, r = seen.coverage(V, S)
    unseen(P, S, views)
    line = P.p('traces', 'hairline.json')
    trace = np.array(json.load(open(line))['X'], float) if os.path.exists(line) else None
    a, raw = seen.fill(S, p, r, views, trace)
    if (a > .5).sum() * S.per < 25:
        return bare(P, S, V, 'bald', say)
    X, h = seen.height(V, S, a)
    far = 7.
    if np.isfinite(h).sum() > 200 and np.nanpercentile(h, 95) > 6.3:
        far = 20.
        X, h = seen.height(V, S, a, far)
    H_ = seen.spread_height(S, X, h, .8)[0]
    skin = np.array(P.look().get('skin', [.42, .24, .17]))
    count = int(P.tune('hair', 'count', 110000) / (3 if o.fast else 1))
    curl, notes = float(P.tune('hair', 'curl', 0.)), []
    if kind == 'auto' and np.isfinite(h).any() and np.nanmedian(h) < .33:
        kind = 'shaved'
    hull = grow.Hull(V, S, a) if kind in ('auto', 'long') else None
    if kind == 'auto':
        say['hanging_cm3'] = round(hull.low)
        # short hair on the nape seems to stand off when the neck came out too thin, but it ends at the hairline (y = -5 or -6);
        # tight curls stand off the head even where they reach the neck
        kind = 'long' if hull.low > 60 and hull.bottom < (-13 if curl >= .25 else -7) else 'short'
        print(f'      hair below the ears: {hull.low:.0f} cm3 (long from 60), down to {hull.bottom:.0f} cm (long from -7)')
    long_ = kind == 'long'
    if long_ or kind == 'tied':                                                 # skin that shines through long hair is not a bald place
        a = np.maximum(a, S.smooth(S.zone['usual'], .4, 60) * fade(cKDTree(S.X[S.zone['usual'] < .5]).query(S.X, workers=4)[0], .6, 1.6))
    H_ = H_ if kind == 'shaved' else seen.no_holes(S, H_, a)
    F = grow.Fields(S, a, H_)

    def sharp(v):
        """the same view with 75 pixels per cm"""
        o = seen.View(P, v.c, S, 75)
        o.hair = cv2.resize(v.hair, (o.w, o.h))
        return o
    D, conf = seen.combing(V, sharp, S, F)
    tune = lambda k, d: P.tune('hair', k, d)
    T, info = grow.direction(F, D, conf, tune, kind, notes)
    say.update(info)
    for t in notes:
        P.guess('hair', t)
    L = lengths(P, F)
    thin = np.clip(raw * .9 + .1, .55, 1)
    width = float(tune('width', .0074))
    held = seen.load(P, S, seen.choose(P, 10, hold=True), 45)
    if held:
        seen.hairness(held, S)
    how = dict(measured=(X, h), far=far, hull=hull if long_ else None)
    if kind == 'shaved':
        how['grow'] = lambda F, T, L, H_: grow.stubble(S, F, T, a * thin, int(count * .8), float(tune('length', 1.)) * .3)
        rounds = 0
    elif long_:
        how['grow'] = lambda F, T, L, H_: grow.hang(S, F, T, hull, a, count, width=width, curl=curl, wave=float(tune('wave', 5.)))
        rounds = 0
    elif kind == 'tied':
        tie = np.array(tune('tie', info['tie']), float)
        how['grow'] = lambda F, T, L, H_: grow.gather(S, F, a, count, tie, width)
        rounds = 0
        print('LOOK  tied hair: is the knot in the right place? tune.hair.tie [x, y, z], tail = length in cm, or bun = its radius')
    elif curl >= .25 and kind == 'short':
        how['grow'] = lambda F, T, L, H_: grow.puff(S, F, a, count, width, curl, float(tune('wave', 1.)))
        rounds = 1 if o.fast else 2
    else:
        how['grow'] = lambda F, T, L, H_: grow.grow(S, F, T, L, a, thin, count, width=width, curl=curl, wave=float(tune('wave', 1.6)))
        rounds = 0 if o.fast else 2
    H, F, H_, err = shape(P, S, V, held, F, T, L, a, H_, how, rounds)
    if kind == 'tied':
        H = grow.knot(H, tie, float(tune('tail', 0.)), float(tune('bun', 2.2)), curl=curl)
    H, rep = st.seat(P, H, P.head()['V'])
    own = a * S.zone['usual'] if long_ else a
    edge = [q for q in (line_error(v, S, a) for v in held or V[:8]) if np.isfinite(q)]
    say['hairline_cm'] = float(np.median(edge)) if edge else float('nan')
    over = long_ or kind == 'tied'
    col = Colour(P, S, V, H_, a, skin, over)
    if over and not col.light and P.tune('hair', 'grey', None) is None:
        P.guess('hair', 'no white hairs: on long or tied hair they cannot be told from shine; tune.hair.grey sets their share')
    shade = 1.
    if kind == 'shaved':
        H, terr, shade = stubble_tone(P, S, V, H, H_, own, col, skin)
    else:
        H, terr = tone(P, S, V, H, H_, own, col, skin, 1 if o.fast else 2, over)
    st.merge(P, SCALP, H)
    own = np.minimum(own, S.smooth(covered(S, H), .3, 40)) if over else own
    paint_maps(P, S, np.clip(own * shade, 0, 1))
    size = st.length(H['P'])
    say.update(bald=False, style=kind, length=round(float(np.median(size)), 1), grey=round(float(col.g.mean()), 3),
               tint=[1, 1, 1], outline_cm=err, tone_percent=terr, strands=len(size), buried=rep['buried'],
               hair_cm2=float((own > .5).sum() * S.per))
    if rep['buried'] > .01:
        raise RuntimeError(f"{rep['buried']:.1%} of the hair lies under the skin: a fault of the program, not of the recordings")
    stands = float(np.nanmedian(h)) if np.isfinite(h).any() else 0.
    say['stands_cm'] = round(stands, 1)
    if curl == 0 and (stands > 2.8 or stands > 2 and info['sure'] < .5):
        print(f'LOOK  the hair stands {stands:.1f} cm off the head: if it is curly, set tune.hair.curl '
              + '(.15 waves, .3 curls, .5 tight and full)')
    sheets(P, S, V, held, H, own, skin, shade)


# ---------- pictures for Claude
def screen(im):
    """linear light -> picture to look at, BGR"""
    return (srgb(shoulder(im))[..., ::-1] * 255).astype(np.uint8)


def sheets(P, S, V, held, H, a, skin, shade=1.):
    """hair.jpg: six frames beside the strands in the same camera; hair_edge.jpg: hairline and outline drawn over frames no fit has seen"""
    body = skin_colour(S, a * shade, skin)
    opened = st.openness(H, st.Skin(S.V, S.F)) if len(H['P']) else None
    want = [(0, 0), (-60, 5), (-100, 5), (170, 0), (90, 5), (0, 70)]
    have = [(v, *yaw_pitch(v.c)) for v in V]
    turn = lambda a_, b: abs((a_ - b + 180) % 360 - 180)
    top, low = [], []
    for y, p in want:
        cost = [turn(b, y) * np.cos(np.radians(p)) + abs(c - p) + (90 if any(v is t for t in top) else 0) for v, b, c in have]
        top.append(have[int(np.argmin(cost))][0])
    for v in top:
        s = min(1., 620 / v.c['h'])
        im, _ = st.draw(H, S.V, S.F, body, v.c, s, opened)
        photo = cv2.resize(P.frame(v.clip, v.idx), (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA)
        q = project(S.V[S.can > .5], v.c, s)
        c, r = np.median(q[:, :2], 0), 17 * v.c['f'] * s / v.dist
        x0, x1 = (int(np.clip(c[0] + k * r, 0, im.shape[1])) for k in (-1, 1))
        y0, y1 = (int(np.clip(c[1] + k * r, 0, im.shape[0])) for k in (-1, 1.1))
        cut = lambda b: cv2.resize(b[y0:y1, x0:x1], (420, round(420 * (y1 - y0) / max(x1 - x0, 1))), interpolation=cv2.INTER_AREA)
        low.append([cut(photo), cut(screen(im))])
    h = max(q[0].shape[0] for q in low)
    pad = lambda b: cv2.copyMakeBorder(b, 0, h - b.shape[0], 0, 0, cv2.BORDER_CONSTANT, value=(30, 30, 30))
    P.sheet('hair', [[pad(q[0]) for q in low], [pad(q[1]) for q in low]], 2400)
    out = []
    for v in (held or V)[:5]:
        im = v.bgr.copy()
        mine = silhouette(H, v) if len(H['P']) else ((v.on >= 0) * 255).astype(np.uint8)
        for m, c in ((v.mask, (0, 220, 255)), (mine, (255, 90, 0))):
            cv2.drawContours(im, cv2.findContours((m > 128).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, c, 2)
        q, ok, _ = v.see(S.X, S.Ns, .3)
        near = S.tree.query(S.X, k=9, workers=4)[1]
        k = np.where(ok & (a[near].max(1) > .5) & (a[near].min(1) < .5))[0]
        for x, y in q[k, :2].astype(int):
            cv2.circle(im, (x, y), 1, (60, 255, 60), -1)
        out.append(im)
    P.sheet('hair_edge', [out], 2400)
    print('      hair_edge: yellow = matte, blue = our outline, green dots = our hairline')


def run(P, o):
    """scalp hair, then brows, lashes and beard"""
    only = getattr(o, 'only', None)
    o.fast = getattr(o, 'fast', False)
    look = P.look().get('hair', {})
    say = dict(look) if only else {}
    if only:
        P.renew('hair', dict(lashes='number, length and turn of the lashes', beard='the length of the beard').get(only, only))
    else:
        scalp(P, o, say)
    say = facehair.build(P, only, say)
    long = float(say.get('beard', 0))                                           # cm; the skin map already shows stubble shorter than 1.2 mm
    P.set_look('hair', beard=round(10 * long, 1) if long >= .12 else 0.,
               hair={k: say[k] for k in ('bald', 'style', 'length', 'tint', 'grey', 'beard') if k in say})
    for k, v in say.items():
        print(f'      {k}: {v if not isinstance(v, float) else round(v, 3)}')
    print('NEXT  face3d.py wear')
