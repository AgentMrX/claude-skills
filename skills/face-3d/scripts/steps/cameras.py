"""Where the phone stood in every frame: landmarks for the start, then skin features in two rounds, the second on a bent surface.
Writes cams.npz (pose of the head per frame) and points.npz (thousands of measured skin points)."""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import ba
import bind
import detect
import media
from scipy.spatial import cKDTree
from core import normals, project, raster, tris, umeyama
from project import ASSETS, NSKIN, SEG, Cams, Stop, yaw_pitch

NEEDS = ['frames.json', 'full', 'mask', 'seg', 'trk']
MAKES = ['cams.npz', 'points.npz']
HEAD = False
FILM = 1200                                                   # corners followed through the film at the same time
SHARE = 250                                                   # so many of them, the longest, take part in the big adjustment
TRUST = 24                                                    # degrees from the front within which a pose from landmarks is a good start
LISTS = os.path.join(ASSETS, 'mp_lists.json')


def args(parser):
    """options"""
    parser.add_argument('--clips', help='only these clips, for example c1,c3')
    parser.add_argument('--resume', action='store_true', help='start from the cameras of the last run: only the last rounds, 5 min')


class Orbit:
    """all frames of the calm face with their landmarks, features and cameras while they are being solved"""

    def __init__(s, P, only=None):
        """loads frames, landmarks and head model; only: names of the clips to solve"""
        s.P = P
        s.ict = P.ict()
        s.tri, s.bary = bind.load(s.ict)
        with open(LISTS, encoding='utf-8') as f:
            s.lists = json.load(f)
        clips = P.j['clips']
        s.fr = [f for f in P.index()['frames'] if 'shape' in f['use'] and clips[f['clip']]['kind'] == 'video']
        s.fr = [f for f in s.fr if not only or f['clip'] in only]
        s.count = len(s.fr)
        s.fr = bridges(s.fr)
        s.n = len(s.fr)
        real = [k for k, f in enumerate(s.fr) if not f.get('bridge')]
        at = np.searchsorted(real, np.arange(s.n))
        s.ends = {k: (real[at[k] - 1], real[at[k]]) for k, f in enumerate(s.fr) if f.get('bridge')}            # chosen frames beside it
        s.hold = np.array([f['hold'] for f in s.fr])
        s.cams = [None] * s.n
        s.lens = [s.first_lens(f['clip']) for f in s.fr]
        keys = [(clips[f['clip']].get('lens', 'A'), clips[f['clip']]['w'], clips[f['clip']]['h']) for f in s.fr]
        s.group = np.array([sorted(set(keys)).index(k) for k in keys])
        s.F = tris(s.ict['f'][s.ict['mat'] <= 1])
        s.F = s.F[(s.F < NSKIN).all(1)]
        s.V = s.ict['v'].astype(float)[:NSKIN]
        s.S = s.V                                             # the surface on which partners are searched: with hair, once it is measured
        s.jaw = ba.jaw_line(s.ict)
        s.allowed = s.V[:, 1] > s.jaw(s.V[:, 2])
        s.loose = set()                                       # frames that were placed by following the film
        s.marks = [None] * s.n
        tracks = {c: P.track(c) for c in {f['clip'] for f in s.fr}}
        for k, f in enumerate(s.fr):
            t = tracks[f['clip']]
            hit = np.where(t['i'] == f['idx'])[0]
            if len(hit) and not f.get('bridge'):
                s.marks[k] = t['p'][hit[0], :468, :2].astype(float) * [s.lens[k]['w'], s.lens[k]['h']]

    def first_lens(s, clip):
        """usual lens of a phone video, or tune.cameras.focal (share of the long side)"""
        c = s.P.j['clips'][clip]
        f = s.P.tune('cameras', 'focal', ba.F_VIDEO) * max(c['w'], c['h'])
        return dict(f=f, f0=f, k1=0., cx=c['w'] / 2, cy=c['h'] / 2, w=c['w'], h=c['h'])

    def start(s):
        """poses from landmarks, and the ICT identity that fits all of them"""
        skip = [i for k, v in s.lists.items() if k.startswith(('lid', 'lip')) for i in v]
        k = [k for k in range(s.n) if s.marks[k] is not None and not s.hold[k]]
        obs = [dict(cam=s.lens[j], xy=s.marks[j]) for j in k]
        cams, a, err = ba.landmark_bundle(obs, s.ict, s.tri, s.bary, skip, s.lists['oval'])
        if sum(c is not None for c in cams) < 30:
            raise Stop('too few frames in which the face can be placed',
                       'Please film clip 1 again, slowly, the face large and in good light.')
        s.V = (s.ict['v'].astype(float) + np.einsum('k,kvc->vc', a, s.ict['I'].astype(float)))[:NSKIN]
        full = s.ict['v'].astype(float) + np.einsum('k,kvc->vc', a, s.ict['I'].astype(float))
        s.S = s.V
        s.points = (full[s.tri] * s.bary[..., None]).sum(1)
        for j, c in zip(k, cams):
            s.cams[j] = c
        use = np.ones(468, bool)
        use[skip + s.lists['oval']] = False
        for j in np.where(s.hold)[0]:
            if s.marks[j] is not None:
                s.cams[j], _ = ba.first_pose(s.points[use], s.marks[j][use], s.lens[j], 8 * s.unit(j))
        rough = list(s.cams)
        s.view = [None if c is None else ba.centre(c) / np.linalg.norm(ba.centre(c)) for c in s.cams]
        for j, d in enumerate(s.view):                        # from the side landmarks can be 15 degrees off: only frames near the front
            if d is not None and d[2] < np.cos(np.radians(TRUST)):                       # are taken over, the others are placed later
                s.cams[j] = None
        s.first = list(s.cams)
        s.rough = rough

    def unit(s, k):
        """pixels of this frame per pixel at 4K"""
        return max(s.lens[k]['w'], s.lens[k]['h']) / 3840

    def scale(s, k):
        """size of the search picture against the full frame"""
        return ba.WORK / max(s.lens[k]['w'], s.lens[k]['h'])

    def search(s):
        """features of every frame, on the person only and not at the border of the matte"""
        def one(k):
            """features of one frame"""
            f = s.fr[k]
            if f.get('bridge'):
                return None
            q = s.scale(k)
            size = (round(s.lens[k]['w'] * q), round(s.lens[k]['h'] * q))
            gray = cv2.resize(cv2.cvtColor(s.P.frame(f['clip'], f['idx']), cv2.COLOR_BGR2GRAY), size, interpolation=cv2.INTER_AREA)
            matte = cv2.erode(cv2.resize(s.P.mask(f['clip'], f['idx']), size), np.ones((9, 9), np.uint8))
            where = matte > 200
            if model:                                         # the rough classes by colour would cut away too much
                seg = cv2.resize(s.P.seg(f['clip'], f['idx']), size, interpolation=cv2.INTER_NEAREST)
                where &= np.isin(seg, (SEG['hair'], SEG['body'], SEG['face']))
            return ba.features(gray, where.astype(np.uint8) * 255)

        model = s.P.index().get('classes') == 'model'
        cv2.setNumThreads(1)
        with ThreadPoolExecutor(ba.THREADS) as pool:
            s.raw = list(pool.map(one, range(s.n)))
        cv2.setNumThreads(0)
        print(f'features: {sum(len(r[0]) for r in s.raw if r)} in {s.count} frames')

    def lifted(s, k):
        """features of frame k that lie on the head (above the jaw line, seen from outside): place in the picture, descriptor,
        place on the head, number of the feature"""
        if s.raw[k] is None or s.cams[k] is None:
            return None
        xy, de = s.raw[k]
        Y = ba.lift(xy, s.S, s.F, s.cams[k], s.scale(k), s.allowed)
        ok = np.where(~np.isnan(Y[:, 0]))[0]
        return (xy[ok], de[ok], Y[ok], ok) if len(ok) > 10 else None

    def round(s, gate, line=None, last=False):
        """one search for partners and one bundle adjustment over all frames that have a pose. In the last round the held-out frames no
        longer take part: they are placed against the finished points, so that they stay fair judges"""
        k = [k for k in range(s.n) if s.cams[k] is not None]
        with ThreadPoolExecutor(ba.THREADS) as pool:
            feats = list(pool.map(s.lifted, k))
        k = [j for j, f in zip(k, feats) if f]
        feats = [f for f in feats if f]
        cams = [s.cams[j] for j in k]
        scale = s.scale(0)
        matches = ba.match_pairs(ba.choose_pairs(cams), feats, cams, gate, scale, line)
        if len(matches) < len(k):
            raise Stop('the skin shows too little detail to find the same spot in several frames',
                       'Please film clip 1 again closer (30 cm) and with more light, without make-up or a beauty filter.')
        cam, pt, xy, Y, which = ba.tracks(matches, feats)
        print(f'round: {len(k)} frames, {len(matches)} pairs, {sum(len(m[2]) for m in matches)} matches, {pt.max() + 1} tracks')
        fixed = [n for n, j in enumerate(k) if s.hold[j]] if last else []
        start = [s.first[j] for j in k]
        scales = np.array([s.scale(j) for j in k])
        xy = xy / scales[cam, None]
        which = np.concatenate([f[3] for f in feats])[which]                            # number of the feature in its frame
        rows, X = s.corners(k)                                # film corners help where the frames have few details in common
        ends = np.unique(s.film['name'][np.isin(s.film['frame'], list(s.loose))])
        ok = ~np.isnan(X[:, 0]) & s.film['best'][rows] & np.isin(s.film['name'][rows], ends)
        rows = rows[ok]
        number = np.full(s.n, -1)
        number[k] = np.arange(len(k))
        cam = np.concatenate([cam, number[s.film['frame'][rows]]])
        pt = np.concatenate([pt, pt.max() + 1 + np.unique(s.film['name'][rows], return_inverse=True)[1]])
        xy, Y = np.concatenate([xy, s.film['xy'][rows]]), np.concatenate([Y, X[ok]])
        which = np.concatenate([which, np.full(len(rows), -1)])
        group = np.unique(s.group[k], return_inverse=True)[1]
        b = ba.Bundle(cams, group, cam, pt, xy, Y, fixed, start)
        e = b.solve()
        if last:
            b, e = s.try_own_lens(b, e, k, cams, cam, pt, xy, Y, fixed, start)
        s.k, s.b = k, b
        s.which = which
        s.good = np.array([b.resect(n) if n in fixed else int((b.on & (cam == n)).sum()) for n in range(len(k))])
        return e

    def moved(s, work):
        """do one round and say how far it moved the cameras (cm, 9 of 10 cameras moved less)"""
        old = {j: ba.centre(c) for j, c in enumerate(s.cams) if c is not None}
        work()
        s.settle()
        way = [np.linalg.norm(ba.centre(s.cams[j]) - x) for j, x in old.items() if s.cams[j] is not None]
        return float(np.percentile(way, 90))

    def skin_share(s):
        """share of the views in which a point lies on skin and not in hair, from the class pictures"""
        votes = np.zeros(s.b.m)
        count = np.zeros(s.b.m)
        for n, j in enumerate(s.k):
            seg = s.P.seg(s.fr[j]['clip'], s.fr[j]['idx'])
            q = s.b.on & (s.b.cam == n)
            u = np.clip(s.b.xy[q].astype(int), 0, [seg.shape[1] - 1, seg.shape[0] - 1])
            votes += np.bincount(s.b.pt[q], np.isin(seg[u[:, 1], u[:, 0]], (SEG['face'], SEG['body'])), s.b.m)
            count += np.bincount(s.b.pt[q], minlength=s.b.m)
        return votes / np.maximum(count, 1)

    def try_own_lens(s, b, e, k, cams, cam, pt, xy, Y, fixed, start):
        """a phone may change its lens between two clips: give every clip its own numbers and keep them if a clip gets 10 % better"""
        clip = np.array([s.fr[j]['clip'] for j in k])
        if len(set(clip)) < 2:
            return b, e
        new = [dict(c, f=float(b.lens[b.group[n]][0]), k1=float(b.lens[b.group[n]][1])) for n, c in enumerate(cams)]
        for n, c in enumerate(new):
            c.update(R=b.R[n], t=b.t[n])
        own = ba.Bundle(new, np.unique(clip, return_inverse=True)[1], cam, pt, xy, Y, fixed, start)
        e2 = own.solve()
        gain = [np.median(e2[own.on & (clip[cam] == c)]) / np.median(e[b.on & (clip[cam] == c)]) for c in sorted(set(clip))]
        print('own lens per clip changes the error by', ', '.join(f'{c} {g - 1:+.0%}' for c, g in zip(sorted(set(clip)), gain)))
        return (own, e2) if min(gain) < .9 else (b, e)

    def settle(s):
        """take the solution over and put it back into the ICT frame: similarity on the landmarks that sit on bone"""
        b = s.b
        cams = []
        for n, j in enumerate(s.k):
            f, k1, cx, cy = b.lens[b.group[n]]
            cams.append(dict(s.lens[j], f=float(f), k1=float(k1), cx=float(cx), cy=float(cy), R=b.R[n], t=b.t[n]))
        front = [n for n, j in enumerate(s.k) if s.marks[j] is not None and s.good[n] > 60 and not s.hold[j]]
        N = s.points / np.linalg.norm(s.points, axis=1, keepdims=True)
        w = []
        for n in front:
            view = ba.centre(cams[n]) - s.points
            w.append(np.clip(((view * N).sum(1) / np.linalg.norm(view, axis=1) - .35) / .4, 0, 1))
        X, sd = ba.triangulate([cams[n] for n in front], np.array([s.marks[s.k[n]] for n in front]), np.array(w), robust=.1)
        bone = np.array([i for i in s.lists['bone'] if np.sum(w, 0)[i] > 3])
        v = np.ones(len(bone))
        for _ in range(10):
            q, Q, t = umeyama(X[bone], s.points[bone], v)
            v = 1 / (1 + (np.linalg.norm(q * X[bone] @ Q.T + t - s.points[bone], axis=1) / .3) ** 2)
        for n, j in enumerate(s.k):
            C = q * Q @ ba.centre(cams[n]) + t
            cams[n]['R'] = cams[n]['R'] @ Q.T
            cams[n]['t'] = -cams[n]['R'] @ C
            s.cams[j] = cams[n]
        for j, c in enumerate(s.first):                       # the reins move along
            if c is not None:
                C = q * Q @ ba.centre(c) + t
                R = c['R'] @ Q.T
                s.first[j] = dict(c, R=R, t=-R @ C)
            c = s.rough[j]
            if c is not None:
                R = c['R'] @ Q.T
                s.rough[j] = dict(c, R=R, t=-R @ (q * Q @ ba.centre(c) + t))
        s.X = q * b.X @ Q.T + t
        on = np.bincount(b.pt[b.on], minlength=b.m) >= 3
        s.keep = on
        s.share_lens()

    def on_face(s, j, c):
        """does the detector see the face about where and as large as this pose shows it? In a clip that shares few details with the others,
        small errors add up from frame to frame until the head is many times too large; where somebody turns the head and not the phone, the
        shirt is followed instead. Here such a chain ends at its start"""
        if s.marks[j] is None or s.rough[j] is None or max(abs(yaw_pitch(c)[0]), abs(yaw_pitch(s.rough[j])[0])) > 45:
            return True
        i = s.lists['bone']
        p, m = project(s.points[i], c)[:, :2], s.marks[j][i]
        size_ = np.sqrt(((p - p.mean(0)) ** 2).sum() / ((m - m.mean(0)) ** 2).sum())
        a, b = ba.centre(c), ba.centre(s.rough[j])
        if a @ b < np.cos(np.radians(22)) * np.linalg.norm(a) * np.linalg.norm(b):
            return False
        return .72 < size_ < 1.4 and np.linalg.norm(p.mean(0) - m.mean(0)) < .2 * np.linalg.norm(np.ptp(m, 0))

    def by_face(s, j):
        """pose of one frame from the face points alone, None from the side: there the detector guesses"""
        if s.marks[j] is None:
            return None
        use = np.ones(468, bool)
        use[[i for k, v in s.lists.items() if k.startswith(('lid', 'lip', 'oval')) for i in v]] = False
        c, e = ba.first_pose(s.points[use], s.marks[j][use], s.lens[j], 8 * s.unit(j))
        return None if c is None or np.median(e) > 40 * s.unit(j) or abs(yaw_pitch(c)[0]) > 40 else c

    def face_of(s, clip):
        """size, turn and shift (q, Q, t) that bring the face as this clip sees it onto the points of the detector; None when unsure"""
        mine = [j for j in s.same_clip_all(clip) if s.cams[j] is not None and s.marks[j] is not None][::2]
        with ThreadPoolExecutor(ba.THREADS) as pool:
            face = [(s.cams[j], c) for j, c in zip(mine, pool.map(s.by_face, mine)) if c is not None]
        if len(face) < 6:
            return None
        A = np.array([(s.points @ f['R'].T + f['t']) @ c['R'] for c, f in face])
        C = np.array([-c['t'] @ c['R'] for c, _ in face])[:, None]
        a, b = A - np.median(A, 0), C - np.median(C, 0)
        if np.sqrt((a ** 2).sum(-1).mean()) < 3:                                      # all from one place: the size cannot be told apart
            return None
        k = np.ones(len(a))
        for _ in range(5):                                                           # single wrong frames count little
            size_ = -(k[:, None, None] * a * b).sum() / (k[:, None, None] * a * a).sum()
            off = np.sqrt(((size_ * a + b) ** 2).sum(-1).mean(1))
            k = 1 / (1 + (off / max(np.median(off), .2)) ** 2)
        q, Q, t = umeyama(np.median(size_ * A + C, 0), s.points)
        firm = np.median(off) < .12 * np.sqrt((A ** 2).sum(-1).mean()) * abs(size_)
        return (q, Q, t) if firm and .5 < q < 2 else None                           # else the clip does not hold together in itself

    def true_place(s, last=False):
        """a clip that has few details in common with the others (arm's length, glasses, other light) can come out too near, turned or
        beside the head as a whole, with good errors in pixels. The face points tell it, compared with the clip that has the most frames:
        such a clip is moved as one piece, and in the last round its cameras are left out"""
        lost = [j for j in range(s.n) if s.cams[j] is not None and not s.on_face(j, s.cams[j])]
        for j in lost:
            s.cams[j] = s.first[j] = None
        if lost:
            print(f'      {len(lost)} frames whose head is not where the face is: taken out')
        count = {c: sum(s.cams[j] is not None for j in s.same_clip_all(c)) for c in {f['clip'] for f in s.fr}}
        first, *others = sorted(count, key=lambda c: (-count[c], c))
        base = s.face_of(first) if others else None
        for clip in others if base else []:
            here = s.face_of(clip)
            if here is None:
                continue
            q, Q = here[0] / base[0], base[1].T @ here[1]                             # what both clips have is the way of the detector
            t = base[1].T @ (here[2] - base[2]) / base[0]
            turn = float(np.degrees(np.arccos(np.clip((np.trace(Q) - 1) / 2, -1, 1))))
            shift = float(np.linalg.norm(t))
            if abs(np.log(q)) < .08 and turn < 6 and shift < 1.5:
                continue
            print(f'      clip {clip} sits beside the head as a whole: {q:.2f} x the size, turned by {turn:.0f} degrees, '
                  f'{shift:.1f} cm away; ' + ('its cameras are left out' if last else 'moved onto the face'))
            for j in s.same_clip_all(clip):
                for bank in (s.cams, s.first):
                    c = bank[j]
                    if c is not None:
                        R = c['R'] @ Q.T
                        bank[j] = None if last else dict(c, R=R, t=-R @ (q * Q @ ba.centre(c) + t))
                if s.cams[j] is not None:
                    s.view[j] = ba.centre(s.cams[j]) / np.linalg.norm(ba.centre(s.cams[j]))

    def same_clip_all(s, clip):
        """numbers of all frames of a clip"""
        return [j for j in range(s.n) if s.fr[j]['clip'] == clip]

    def resume(s):
        """the cameras of the last run as the start"""
        old = s.P.cams()
        for j, f in enumerate(s.fr):
            c = old.get(f['clip'], f['idx'])
            if c is not None:
                s.cams[j] = dict(s.lens[j], **{k: c[k] for k in ('R', 't', 'f', 'k1', 'cx', 'cy')})
                s.first[j] = s.cams[j]
                s.view[j] = ba.centre(c) / np.linalg.norm(ba.centre(c))
        s.true_place()

    def share_lens(s):
        """every frame gets the solved lens; a frame without a pose that of its clip, or of its group"""
        for j in s.k:
            s.lens[j] = dict(s.lens[j], **{key: s.cams[j][key] for key in ('f', 'k1', 'cx', 'cy')})
        for g in set(s.group):
            known = [j for j in s.k if s.group[j] == g]
            for j in range(s.n):
                if s.group[j] == g and s.cams[j] is None and known:
                    same = [i for i in known if s.fr[i]['clip'] == s.fr[j]['clip']] or known
                    s.lens[j] = dict(s.lens[j], **{key: s.cams[same[0]][key] for key in ('f', 'k1', 'cx', 'cy')})

    def measured(s):
        """per solved frame: the measured place of its features, nan where there is none"""
        know = {}
        used = s.b.on & s.keep[s.b.pt]
        for n, j in enumerate(s.k):
            know[j] = np.full((len(s.raw[j][0]), 3), np.nan)
            q = used & (s.b.cam == n) & (s.which >= 0)
            know[j][s.which[q]] = s.X[s.b.pt[q]]
        return know

    def add_rest(s):
        """all other frames (side views, ears, too close): from the solved ones outwards, one after the other in time, along the film.
        Where the film breaks off, on the measured points of the neighbours"""
        for n, j in enumerate(s.k):
            if s.good[n] < 40:
                s.cams[j] = None                              # a doubtful pose from the landmarks: try again below
        know = {j: q for j, q in s.measured().items() if s.cams[j] is not None}
        s.under = {j: s.surface(j) for j in know}
        for k in s.beside_gaps(know):
            partners = sorted(s.same_clip(k, know), key=lambda j: abs(s.fr[j]['idx'] - s.fr[k]['idx']))[1:7]
            s.new_points(k, s.cams[k], partners, s.partners_of(k, partners), know)
        failed, tries, added, begun = set(), {}, 0, time.time()
        while True:
            best = None
            for k in range(s.n):
                if s.cams[k] is not None or k in failed:
                    continue
                if k in s.ends and all(s.cams[j] is not None for j in s.ends[k]):
                    continue                                                       # a stepping stone between two placed frames: not needed
                gaps = [abs(s.fr[k]['idx'] - s.fr[j]['idx']) for j in s.same_clip(k, range(s.n)) if s.cams[j] is not None]
                if gaps and (best is None or min(gaps) < best[0]):
                    best = (min(gaps), k)
            if best is None:
                break
            k = best[1]
            partners = sorted(s.same_clip(k, know), key=lambda j: abs(s.fr[j]['idx'] - s.fr[k]['idx']))[:7]
            partners += s.seen_alike(k, know, partners)
            s.note = ''
            c = s.by_film(k)
            if c is not None and not s.on_face(k, c):                              # the shirt was followed, not the turning head
                c = None
            if c is None and s.raw[k] is not None and len(partners) > 1:
                c = s.place(k, partners, know)
            if c is not None and not s.on_face(k, c):
                c, s.note = None, s.note + ' but the face is elsewhere'
            if os.environ.get('FACE3D_TALK'):
                print('   ', s.fr[k]['idx'], [s.fr[j]['idx'] for j in partners][:3], s.note)
            if time.time() - begun > 60:                              # nobody likes a silent program
                begun = time.time()
                print(f'      {sum(s.cams[k] is not None for k in range(s.n) if k not in s.ends)} of {s.count} frames placed', flush=True)
            if c is None:
                failed.add(k)
                tries[k] = tries.get(k, 0) + 1
                continue
            s.cams[k] = c
            # a new neighbour is a new chance, but not for ever
            failed = {j for j in failed if abs(s.fr[j]['idx'] - s.fr[k]['idx']) > 40 or tries[j] > 3}
            if s.raw[k] is None:
                continue
            know[k] = np.full((len(s.raw[k][0]), 3), np.nan)
            s.new_points(k, c, partners, s.partners_of(k, partners), know)
            s.under[k] = s.surface(k)
            added += 1
            s.view[k] = ba.centre(c) / np.linalg.norm(ba.centre(c))
        for k in s.loose:                                     # from now on held softly at the place that the film gave them
            s.first[k] = s.cams[k]
        print(f'{added} more frames placed from their neighbours, '
              f'{sum(c is None and r is not None for c, r in zip(s.cams, s.raw))} left out')

    def seen_alike(s, k, know, without):
        """solved frames of other moments with nearly the same view, when the landmarks give an idea of it"""
        if s.view[k] is None:
            return []
        near = sorted((-(s.view[j] @ s.view[k]), j) for j in know if j not in without)
        return [j for d, j in near[:6] if -d > np.cos(np.radians(32))]

    def on_head(s, X):
        """points that move with the skull: above the jaw line and within 2.5 cm of the head. Shirt and neck do not count: they stay where
        they are when somebody turns the head instead of moving the phone"""
        ok = ~np.isnan(X[:, 0])
        ok[ok] = X[ok][:, 1] > s.jaw(X[ok][:, 2])
        ok[ok] = cKDTree(s.S[s.allowed]).query(X[ok])[0] < 2.5
        return ok

    def same_clip(s, k, know):
        """solved frames of the same clip"""
        return [j for j in know if s.fr[j]['clip'] == s.fr[k]['clip']]

    def beside_gaps(s, know):
        """solved frames with an unsolved one among the four next to them in time"""
        out = []
        for k in know:
            near = [j for j in range(max(0, k - 4), min(s.n, k + 5)) if s.fr[j]['clip'] == s.fr[k]['clip']]
            if any(s.cams[j] is None for j in near):
                out.append(k)
        return out

    def partners_of(s, k, partners):
        """matches of frame k with every partner: (features of k, features of the partner)"""
        with ThreadPoolExecutor(ba.THREADS) as pool:
            return list(pool.map(lambda j: ba.match(s.raw[k][1], s.raw[j][1], .8), partners))

    def small(s, clip, idx):
        """grey small copy of any frame of a clip, also of those that were not chosen; None when there is no picture of it at all"""
        im = cv2.imread(s.P.p('work', 'px', clip, f'{idx:05d}.jpg'), 0)
        if im is None and os.path.exists(s.P.p('work', 'full', clip, f'{idx:05d}.jpg')):
            im = cv2.cvtColor(s.P.frame(clip, idx), cv2.COLOR_BGR2GRAY)
            q = media.PROXY / max(im.shape)
            im = cv2.resize(im, None, fx=q, fy=q, interpolation=cv2.INTER_AREA)
        return im

    def watch(s):
        """corners of the person, followed through every frame of the films and noted wherever they pass a chosen frame. In a film nothing
        jumps: these threads hold also where the phone was fast and two chosen frames have few details in common"""
        name, frame, place = [], [], []
        count = 0
        for clip in sorted({f['clip'] for f in s.fr}):
            mine = {f['idx']: k for k, f in enumerate(s.fr) if f['clip'] == clip}
            p, who, old = np.zeros((0, 2), np.float32), np.zeros(0, int), None
            for i in range(min(mine), max(mine) + 1):
                new = s.small(clip, i)
                if new is None:                               # a hole in the film: all threads break
                    p, who, old = p[:0], who[:0], None
                    continue
                if len(p):
                    p, ok = media.flow(old, new, p)
                    who = who[ok]
                old = new
                if i not in mine:
                    continue
                k = mine[i]
                if s.fr[k].get('bridge'):                     # no matte here: between the corners that are followed at the moment
                    person = np.zeros(new.shape, np.uint8)
                    if len(p) > 2:
                        cv2.fillConvexPoly(person, cv2.convexHull(p).astype(int), 255)
                else:
                    person = cv2.resize(s.P.mask(clip, i), new.shape[::-1])
                free = cv2.erode(person, np.ones((7, 7), np.uint8), borderValue=255)
                for x, y in p.astype(int):
                    cv2.circle(free, (int(x), int(y)), 7, 0, -1)
                room = max(FILM - len(p), 100)
                more = cv2.goodFeaturesToTrack(new, room, .001, 7, mask=(free > 200).astype(np.uint8))
                if more is not None:
                    who = np.concatenate([who, count + np.arange(len(more))])
                    p = np.concatenate([p, more[:, 0]])
                    count += len(more)
                name.append(who)
                frame.append(np.full(len(who), k))
                place.append(p / (max(new.shape) / max(s.lens[k]['w'], s.lens[k]['h'])))
        name, frame, place = np.concatenate(name), np.concatenate(frame), np.concatenate(place).astype(float)
        keep = np.bincount(name)[name] >= 3
        name, frame, place = name[keep], frame[keep], place[keep]
        length = np.bincount(name)
        order = np.lexsort((-length[name], frame))            # in every frame the longest threads first
        first = np.searchsorted(frame[order], frame[order])
        best = np.zeros(len(length), bool)
        best[name[order[np.arange(len(order)) - first < SHARE]]] = True
        s.film = dict(name=name, frame=frame, xy=place, best=best[name])
        print(f'film: {len(np.unique(name))} corners followed through three and more of the chosen frames')

    def corners(s, frames):
        """film corners seen in these solved frames: rows of s.film, and for each its place on the head (from its rays where they cross,
        else on the bent surface; nan beside the head)"""
        rows = np.where(np.isin(s.film['frame'], frames))[0]
        spot, O, D = [np.zeros((len(rows), 3)) for _ in range(3)]
        for k in frames:
            q = s.film['frame'][rows] == k
            xy = s.film['xy'][rows[q]]
            spot[q] = ba.lift(xy * s.scale(k), s.S, s.F, s.cams[k], s.scale(k), s.allowed)
            O[q], D[q] = ba.rays(xy, s.cams[k])
        _, pt = np.unique(s.film['name'][rows], return_inverse=True)
        n = pt.max() + 1 if len(pt) else 0
        on = ~np.isnan(spot[:, 0])
        share = np.bincount(pt[on], minlength=n) / np.maximum(np.bincount(pt, minlength=n), 1)
        X = np.stack([np.bincount(pt[on], spot[on, c], n) for c in range(3)], 1) / np.maximum(np.bincount(pt[on], minlength=n), 1)[:, None]
        X[share < .5] = np.nan
        Y = ba.cross_rays(n, pt, O, D, 4.)
        real = s.on_head(Y) & (share >= .5)
        X[real] = Y[real]
        return rows, X[pt]

    def by_film(s, k):
        """pose of frame k from the corners that the film carries over from its neighbours. Then the last twelve frames are adjusted
        together: so the depth of the corners is measured on the way instead of taken from the generic head"""
        here = np.where(s.film['frame'] == k)[0]
        near = sorted((abs(s.fr[j]['idx'] - s.fr[k]['idx']), j) for j in range(s.n)
                      if s.cams[j] is not None and s.fr[j]['clip'] == s.fr[k]['clip'])
        near = [j for d, j in near[:12] if d < 90]
        if not near or not len(here):
            return None
        rows, X = s.corners(near)
        ok = ~np.isnan(X[:, 0])
        known = dict(zip(s.film['name'][rows[ok]].tolist(), X[ok]))
        here = np.array([r for r in here if s.film['name'][r] in known], int)
        if len(here) < 25:
            return None
        U = s.unit(k)
        c, e = ba.first_pose(np.array([known[n] for n in s.film['name'][here]]), s.film['xy'][here], s.lens[k], 8 * U, ransac=25 * U)
        if c is None or (e < 25 * U).sum() < max(25, .4 * len(here)):
            return None
        s.cams[k] = c
        frames = near + [k]
        rows, X = s.corners(frames)
        ok = ~np.isnan(X[:, 0])
        rows, X = rows[ok], X[ok]
        cam = np.array([frames.index(j) for j in s.film['frame'][rows]])
        pt = np.unique(s.film['name'][rows], return_inverse=True)[1]
        b = ba.Bundle([s.cams[j] for j in frames], np.zeros(len(frames), int), cam, pt, s.film['xy'][rows], X)
        b.prior = b.lens.copy()                               # the lens is not at stake here
        b.trust = b.trust * .01
        b.prune(b.run(15, 8), 20)
        b.prune(b.run(15, 4), 8)
        b.run(10, 2.5)
        s.cams[k] = None
        if (b.on & (cam == len(near))).sum() < 25:
            return None
        for n, j in enumerate(frames):
            if j == k or j in s.loose:
                s.cams[j] = dict(s.lens[j], R=b.R[n], t=b.t[n])
        s.loose.add(k)
        yaw, pitch = yaw_pitch(s.cams[k])[:2]
        s.note = f'film: {(b.on & (cam == len(near))).sum()} corners, yaw {yaw:.0f}, pitch {pitch:.0f}'
        return s.cams[k]

    def guesses(s, k, partners):
        """rough poses for frame k: from its landmarks, from the movement of its two neighbours, from the nearest neighbour"""
        out = [] if s.rough[k] is None else [s.rough[k]]
        a, b = partners[:2]
        if s.fr[a]['idx'] != s.fr[b]['idx'] and (s.fr[a]['idx'] - s.fr[k]['idx']) * (s.fr[b]['idx'] - s.fr[k]['idx']) > 0:
            step = (s.fr[k]['idx'] - s.fr[a]['idx']) / (s.fr[a]['idx'] - s.fr[b]['idx'])
            turn = cv2.Rodrigues(s.cams[a]['R'] @ s.cams[b]['R'].T)[0] * min(step, 2)
            out.append(dict(R=cv2.Rodrigues(turn)[0] @ s.cams[a]['R'], t=s.cams[a]['t'] + (s.cams[a]['t'] - s.cams[b]['t']) * min(step, 2)))
        return [dict(s.lens[k], R=c['R'], t=c['t']) for c in out + [s.cams[a]]]

    def guided(s, k, partners, know, c, radius):
        """matches of frame k with points of its neighbours that a camera like c would show within so many pixels (at 4K). Where a point is
        not measured yet, its place on the bent head will do: neighbours see it from nearly the same side"""
        xy, de = s.raw[k]
        q = s.scale(k)

        def one(j):
            """numbers of the features that match points of the neighbour j, and those points"""
            places = np.where(np.isnan(know[j]), s.under[j], know[j])
            have = np.where(~np.isnan(places[:, 0]))[0]
            if len(have) < 4:
                return np.zeros(0, int), np.zeros((0, 3))
            p = project(places[have], c, q)[:, :2]
            near = np.abs(xy[:, None] - p[None]).max(2) < radius * s.unit(k) * q
            i, o = ba.match(de, s.raw[j][1][have], .86, near)
            return i, places[have[o]]

        with ThreadPoolExecutor(ba.THREADS) as pool:
            found = list(pool.map(one, partners))
        i, first = np.unique(np.concatenate([f[0] for f in found]), return_index=True)   # the nearest neighbour in time speaks for a spot
        return i, np.concatenate([f[1] for f in found])[first]

    def surface(s, j):
        """place on the bent head of every feature of a solved frame, nan beside it"""
        return ba.lift(s.raw[j][0], s.S, s.F, s.cams[j], s.scale(j), s.allowed)

    def place(s, k, partners, know):
        """pose of frame k from the measured points of its neighbours: wide search around a rough pose, then a narrow one"""
        best, most = None, 0
        limit = 12 * s.unit(k)
        s.note = ''
        for c in s.guesses(k, partners):
            for radius, enough in ((400, 25), (80, 45)):
                i, X = s.guided(k, partners, know, c, radius)
                if len(i) < enough:
                    c = None
                    break
                c, e = ba.first_pose(X, s.raw[k][0][i] / s.scale(k), s.lens[k], 4 * s.unit(k), ransac=limit)
                if c is None or (e < limit).sum() < enough:
                    c = None
                    break
            if c is None:
                continue
            fit = int((e < limit).sum())
            s.note += f'{len(i)} points, {fit} fit, yaw {yaw_pitch(c)[0]:.0f}, pitch {yaw_pitch(c)[1]:.0f}; '
            if fit > most and fit > .25 * len(i):             # by chance it would be 1 in 50
                best, most = c, fit
            if most > 150:
                break
        return best

    def new_points(s, k, c, partners, pairs, know):
        """points where the rays of frame k and of its neighbours meet; they are noted for all frames that see them"""
        number, O, D = [], [], []
        n = len(s.raw[k][0])
        o, d = ba.rays(s.raw[k][0] / s.scale(k), c)
        seen = np.unique(np.concatenate([i for i, _ in pairs]))
        number.append(seen)
        O.append(np.tile(o, (len(seen), 1)))
        D.append(d[seen])
        close = []
        for j, (i, other) in zip(partners, pairs):
            line = ba.off_plane(s.raw[k][0][i], s.raw[j][0][other], c, s.cams[j], s.scale(k)) < 3
            close.append(line)
            o, d = ba.rays(s.raw[j][0][other[line]] / s.scale(j), s.cams[j])
            number.append(i[line])
            O.append(np.tile(o, (line.sum(), 1)))
            D.append(d)
        X = ba.cross_rays(n, np.concatenate(number), np.concatenate(O), np.concatenate(D))
        X[~s.on_head(X)] = np.nan
        old = know.get(k, X)
        know[k] = np.where(np.isnan(old), X, old)
        for j, (i, other), line in zip(partners, pairs, close):
            empty = np.isnan(know[j][other[line], 0])
            know[j][other[line][empty]] = X[i[line][empty]]


def bridges(frames):
    """the chosen frames, and every third frame of the film in gaps of more than six: stepping stones where the chosen frames stand far
    apart, because the ones between them are blurred. Only their pose is solved, they are used for nothing else"""
    out = []
    for f in sorted(frames, key=lambda f: (f['clip'], f['idx'])):
        last = out[-1] if out else None
        if last and last['clip'] == f['clip'] and 6 < f['idx'] - last['idx'] < 90:
            out += [dict(clip=f['clip'], idx=i, hold=False, bridge=True) for i in range(last['idx'] + 3, f['idx'] - 1, 3)]
        out.append(f)
    return out


def deviation(b, X, keep):
    """expected error (cm) of every point from the pixels and the angles between its views"""
    _, _, Jp, _ = b.residual(more=True)
    use = b.on
    H = np.stack([np.bincount(b.pt[use], (Jp[use][:, :, i] * Jp[use][:, :, j]).sum(1), b.m) for i in range(3) for j in range(3)], 1)
    noise = 1.5 * b.U
    cov = np.linalg.inv(H.reshape(-1, 3, 3)[keep] / noise ** 2 + 1e-6 * np.eye(3))
    return np.sqrt(np.einsum('nii->n', cov) / 3)


def run(P, o):
    """solve, write, draw"""
    s = Orbit(P, o.clips.split(',') if o.clips else None)
    s.start()
    s.search()
    s.watch()
    if o.resume and os.path.exists(P.w('cams.npz')):
        s.resume()
    s.round(.6)
    s.settle()
    s.V = ba.quick_wrap(s.V, s.F, s.X[s.keep & (s.skin_share() > .5)])
    s.S = ba.quick_wrap(s.V, s.F, s.X[s.keep], 2.)
    s.add_rest()
    s.true_place()
    gate = P.tune('cameras', 'gate', .35)
    for limit, line in ((.8, 6), (gate, 3), (gate, 3), (gate, 3), (gate, 3)):            # every round finds better partners than the last
        moved = s.moved(lambda: s.round(limit, line))
        s.S = ba.quick_wrap(s.V, s.F, s.X[s.keep], 2.)
        print(f'cameras moved by {moved:.2f} cm')
        s.true_place()
        if moved < .2:
            break
    s.true_place(last=True)
    e = s.round(gate, line=3, last=True)
    s.settle()
    cams = keep_good(P, s, e)
    cams.save(P.w('cams.npz'))
    s.V = ba.quick_wrap(s.V, s.F, s.X[s.keep & (s.skin_share() > .5)])
    if P.index().get('classes') == 'colour':
        refine_classes(P, s, cams)
    draw(P, s, cams)                                          # first the picture: it is needed most when the next line stops
    write_points(P, s, cams)


def keep_good(P, s, e):
    """cameras with enough points; the error of a frame is the median over its points"""
    b = s.b
    need = P.tune('cameras', 'min_points', 60)
    rows, err, hold = [], [], []
    for n, j in enumerate(s.k):
        if s.good[n] < need:
            s.cams[j] = None
            continue
        use = (b.cam == n) & s.keep[b.pt]
        off = np.linalg.norm(project(s.X[b.pt[use]], s.cams[j])[:, :2] - b.xy[use], axis=1)
        off = off[off < 12 * b.U]                             # beyond that it is a wrong partner, not a wrong camera
        rows.append(dict(s.cams[j], clip=s.fr[j]['clip'], idx=s.fr[j]['idx']))
        err.append(np.median(off) if len(off) else np.nan)
        hold.append(s.hold[j])
    if len(rows) < max(40, .5 * s.count):
        raise Stop(f'only {len(rows)} of {s.count} frames could be placed',
                   'Please film clip 1 again: head and face completely still, the phone slowly, no blur.')
    return Cams.pack(rows, err, hold)


def write_points(P, s, cams):
    """the measured points on skin, with their expected error"""
    b = s.b
    keep = s.keep & (s.skin_share() > .5) & near_surface(s)
    sd = deviation(b, s.X, keep)
    views = np.bincount(b.pt[b.on], minlength=b.m)[keep]
    ok = sd < .3
    sd = np.maximum(sd[ok], .02).astype(np.float32)
    np.savez(P.w('points.npz'), X=s.X[keep][ok].astype(np.float32), sd=sd, nview=views[ok].astype(np.int32))
    report(P, s, cams, int(ok.sum()))


def near_surface(s):
    """points that lie within 1.2 cm of the bent head; the others are wrong matches"""
    return cKDTree(s.V).query(s.X)[0] < 1.2


def report(P, s, cams, points):
    """what came out, and what is weak"""
    U = s.unit(0)
    fit = cams.a['err'][~cams.a['hold']]
    test = cams.a['err'][cams.a['hold']]
    place = np.array([yaw_pitch(cams.row(k)) for k in range(len(cams))])
    judged = f', held-out frames {np.median(test):.2f} px' if len(test) else ''
    print(f'{len(cams)} of {s.count} frames placed, median error {np.median(fit):.2f} px{judged}')
    yaw, pitch = place.T
    print(f'yaw {yaw.min():.0f} to {yaw.max():.0f}, pitch {pitch.min():.0f} to {pitch.max():.0f}, {points} skin points')
    for f in np.unique(cams.a['f']):
        clips = sorted(set(cams.a['clip'][cams.a['f'] == f]))
        r = cams.row(int(np.where(cams.a['f'] == f)[0][0]))
        print(f'lens of {", ".join(clips)}: f {f:.0f} px = {f / max(r["w"], r["h"]):.3f} of the long side, k1 {r["k1"]:+.3f}, '
              f'centre {r["cx"] - r["w"] / 2:+.0f} {r["cy"] - r["h"] / 2:+.0f}')
        if not .55 < f / max(r['w'], r['h']) < 1.2:
            P.warn(f'the lens of {", ".join(clips)} came out strange. Try tune.cameras.focal .79, or a lens letter of its own per phone')
    if np.median(fit) > 4 * max(U, .6):
        raise Stop('the frames do not fit together', 'Usually the head moved or the clip is blurred. '
                   'Please film clip 1 again, the head against a wall or a headrest, the phone slowly.')
    if np.median(fit) > 2.2 * max(U, .6):
        P.warn('the frames do not fit together well: the face or the head moved during the clip. Shape and skin will be softer')
    if points < 8000:
        P.warn(f'only {points} skin points: soft light, make-up or a small picture. The shape leans on the generic head more')
    if place[:, 0].min() > -60 or place[:, 0].max() < 60:
        P.warn('one side is hardly seen: jaw and ear there will be a guess')


def refine_classes(P, s, cams):
    """without the class model: colours and places once more, now with the solved cameras and the bent head"""
    V = s.ict['v'].astype(float).copy()
    V[:NSKIN] = s.V
    for clip in sorted(set(cams.a['clip'].tolist())):
        mine = {int(i): cams.get(clip, i) for c, i in zip(cams.a['clip'], cams.a['idx']) if c == clip}
        detect.classes(P, clip, sorted(mine), mine, {}, V, s.ict)


def draw(P, s, cams):
    """twelve frames with the outline of the head, the places of the camera from above and from the side, the error of every frame"""
    place = np.array([yaw_pitch(cams.row(k)) for k in range(len(cams))])
    order = np.argsort(place[:, 0])
    pick = order[np.linspace(0, len(order) - 1, 12).round().astype(int)]
    N = normals(s.V, s.F)
    pictures = []
    for k in pick:
        c = cams.row(int(k))
        q = 480 / c['h']
        im = cv2.resize(P.frame(c['clip'], c['idx']), None, fx=q, fy=q, interpolation=cv2.INTER_AREA)
        h, w = im.shape[:2]
        ids, bary, _ = raster(project(s.V, c, q), s.F, w, h)
        m = ids >= 0
        shade = np.zeros((h, w), np.float32)
        shade[m] = np.clip((N[s.F[ids[m]]].mean(1) @ c['R'].T) @ np.array([.3, .4, .85]), 0, 1)
        edge = cv2.dilate(cv2.Canny(m.astype(np.uint8) * 255, 50, 100), np.ones((2, 2)))
        half = np.arange(w)[None] > w // 2
        clay = m & half & (edge == 0)
        im[clay] = (.35 * im[clay] + .65 * shade[clay][:, None] * np.array([235, 215, 190])).astype(np.uint8)
        im[edge > 0] = (0, 255, 0)
        text = f'{c["clip"]} {c["idx"]} yaw {place[k, 0]:.0f}'
        cv2.putText(im, text, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, .5, (255, 255, 255), 1, cv2.LINE_AA)
        pictures.append(im)
    P.sheet('cameras', [pictures[:6], pictures[6:], [plan(cams, 0), plan(cams, 1), errors(cams)]], 1900)


def plan(cams, side):
    """camera places seen from above (side=0) or from the person's left (side=1); held-out frames in yellow"""
    im = np.full((420, 420, 3), 30, np.uint8)
    C = np.array([ba.centre(cams.row(k)) for k in range(len(cams))])
    span = 1.15 * np.abs(C).max()
    q = C[:, [0, 2]] * [1, 1] if side == 0 else C[:, [2, 1]] * [1, -1]
    u = (q / span * 200 + 210).astype(int)
    cv2.circle(im, (210, 210), int(9 / span * 200), (150, 150, 150), 2)
    nose = (210, 210 + int(12 / span * 200)) if side == 0 else (210 + int(12 / span * 200), 210)
    cv2.line(im, (210, 210), nose, (150, 150, 150), 2)
    for a, b in zip(u, u[1:]):
        cv2.line(im, a.tolist(), b.tolist(), (90, 70, 50), 1)
    for p, h in zip(u, cams.a['hold']):
        cv2.circle(im, p.tolist(), 3, (0, 220, 255) if h else (120, 220, 120), -1)
    text = ('from above: nose down, left of the person right', 'from the side: nose to the right')[side]
    return cv2.putText(im, text, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, .42, (230, 230, 230), 1, cv2.LINE_AA)


def errors(cams):
    """bars: median error in pixels of every frame"""
    im = np.full((420, 900, 3), 30, np.uint8)
    e = np.nan_to_num(cams.a['err'])
    x = np.linspace(20, 880, len(e)).astype(int)
    for a, v, h in zip(x, e, cams.a['hold']):
        cv2.line(im, (int(a), 400), (int(a), int(400 - min(v, 5) * 75)), (0, 220, 255) if h else (120, 220, 120), 2)
    for v in (1, 2, 3, 4, 5):
        cv2.line(im, (15, 400 - 75 * v), (885, 400 - 75 * v), (80, 80, 80), 1)
        cv2.putText(im, f'{v} px', (18, 396 - 75 * v), cv2.FONT_HERSHEY_SIMPLEX, .4, (200, 200, 200), 1, cv2.LINE_AA)
    title = 'error of every frame, held-out ones yellow'
    return cv2.putText(im, title, (120, 16), cv2.FONT_HERSHEY_SIMPLEX, .45, (230, 230, 230), 1, cv2.LINE_AA)
