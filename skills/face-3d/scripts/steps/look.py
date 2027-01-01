"""Steps look and trace: zoom into a frame with a pixel ruler, and lift a line that was read by eye onto the head.

look  --clip c1 --frame 120 [--at eye_L | --xy 1020,1433] [--cm 6] [--bright] [--model]
trace lid_up_L --clip c1 --frame 120 --points 1020,1433 1061,1420 1101,1418 ..."""
import os
import re

import cv2
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree

import flow
import outline
from core import project, raster, tris
from project import EYE_L, EYE_R, NS, NSKIN, Stop, write_json, yaw_pitch

NEEDS = ['frames.json']
MAKES = []
HEAD = False
# places by number of the 468 face points; ears, neck and the back of the head come from the generic head
EYES = dict(R=[33, 133, 159, 145], L=[263, 362, 386, 374])
POINTS = dict(eye_L=EYES['L'], eye_R=EYES['R'], eyes=EYES['L'] + EYES['R'], mouth=[61, 291, 13, 14], nose=[4, 1, 5], chin=[152, 199, 175],
              forehead=[151, 9, 10], brow_L=[334, 296, 282], brow_R=[105, 66, 52], cheek_L=[280, 425], cheek_R=[50, 205],
              jaw_L=[397, 365, 435],
              jaw_R=[172, 136, 215], temple_L=[251, 301], temple_R=[21, 71], fold_L=[410, 432], fold_R=[186, 212], under_eye_L=[450, 348],
              under_eye_R=[230, 119], corner_L=[291], corner_R=[61])
SPACE = dict(ear_L=(8.2, .3, -.6), ear_R=(-8.2, .3, -.6), neck=(0, -10, 6), nape=(0, -6, -9), crown=(0, 11.5, -1), back=(0, 4, -10),
             hairline=(0, 9, 7), sideburn_L=(7.2, 2.2, 2.6), sideburn_R=(-7.2, 2.2, 2.6))
WIDE = dict(eyes=11, eye_L=5, eye_R=5, mouth=8, nose=6, chin=7, brow_L=6, brow_R=6, corner_L=3, corner_R=3, ear_L=8, ear_R=8, crown=16,
            nape=14, back=18,
            hairline=14, neck=14, forehead=9)
NAMES = r'(lid_up|lid_lo|crease|jaw|brow)_[LR]|lip_[a-z_]+|hairline|fold_\w+'
AFTER = dict(lid='head', lip='head', fold='moods', hairline='hair')          # jaw, brow and crease are for measuring only


def args_look(p):
    """options of the step look"""
    p.add_argument('--clip', required=True, help='name of the clip, for example c1')
    p.add_argument('--frame', type=int, required=True, help='frame number')
    p.add_argument('--at', help='place on the head: ' + ', '.join([*POINTS, *SPACE]))
    p.add_argument('--xy', help='middle of the crop in pixels of the full frame, instead of --at')
    p.add_argument('--cm', type=float, help='width of the crop in cm of the head')
    p.add_argument('--bright', action='store_true', help='lift the shadows, to judge the jaw and the neck')
    p.add_argument('--model', action='store_true', help='draw the lid edges, lips and outline of the head over the frame')


def args_trace(p):
    """options of the step trace"""
    p.add_argument('name', help='lid_up_L/R lid_lo_L/R crease_L/R lip_line lip_up lip_lo hairline jaw_L/R brow_L/R fold_<anything>')
    p.add_argument('--clip', required=True)
    p.add_argument('--frame', type=int, required=True)
    p.add_argument('--points', nargs='+', required=True, help='x,y x,y ... in pixels of the full frame, along the line')
    p.add_argument('--mood', help='the mood of this frame, when the face is not calm')


# ---------- places and cameras, also used by compare and gate ----------
def middle_of(P, H, V, name):
    """a named place on a head in any pose: middle (3,), usual width of a crop in cm"""
    if name in POINTS:
        i = POINTS[name]
        return (V[H['mp_tri'][i]] * H['mp_bary'][i][..., None]).sum(1).mean(0), WIDE.get(name, 6)
    if name in SPACE:
        gen = flow.anatomy(P).gen[:NSKIN]
        return V[np.argsort(np.linalg.norm(gen - SPACE[name], axis=1))[:12]].mean(0), WIDE.get(name, 7)
    raise Stop(f'the place "{name}" is not known', 'known places: ' + ' '.join([*POINTS, *SPACE]))


def camera_of(P, clip, idx, V=None):
    """solved camera of a frame; without one it is found from the face points (good to 1-2 mm), or None"""
    cams = P.cams()
    c = cams.get(clip, idx)
    if c is not None:
        return c
    same = [k for k in range(len(cams)) if str(cams.a['clip'][k]) == clip]
    j = P.j['clips'][clip]
    if same:
        lens = cams.row(same[0])
    else:
        lens = cams.row(0)
        k = max(j['w'], j['h']) / max(lens['w'], lens['h'])
        lens = dict(lens, f=lens['f'] * k, cx=j['w'] / 2, cy=j['h'] / 2, w=j['w'], h=j['h'])
    p = flow.landmarks(P, clip, idx)
    if p is None:
        return None
    H = P.head()
    V = H['V'] if V is None else V
    X = (V[H['mp_tri']] * H['mp_bary'][..., None]).sum(1)
    use = flow.BONE[H['mp_ok'][flow.BONE] > 0]
    c = flow.start(X[use], p[use], lens, max(lens['w'], lens['h']) / 3840)
    return None if c is None else dict(c, clip=clip, idx=int(idx))


def frame_at_hand(P, clip, idx):
    """a frame at full size, or the small copy that exists for every frame, enlarged. -> picture, is it the full one"""
    if clip not in P.j['clips']:
        raise Stop(f'there is no clip "{clip}"', 'the clips are: ' + ' '.join(P.j['clips']))
    im = P.frame(clip, idx)
    if im is not None:
        return im, True
    f = P.p('work', 'px', clip, f'{idx:05d}.jpg')
    if not os.path.exists(f):
        near = sorted((abs(f['idx'] - idx), f['idx']) for f in P.index()['frames'] if f['clip'] == clip)[:5]
        raise Stop(f'frame {idx} of {clip} is not on the disk', 'frames near it: ' + ' '.join(str(i) for _, i in near))
    j = P.j['clips'][clip]
    return cv2.resize(cv2.imread(f), (j['w'], j['h']), interpolation=cv2.INTER_CUBIC), False


def surface(P):
    """triangles of everything that a line can lie on: skin and eyeballs"""
    ict = P.ict()
    f = ict['f']
    return tris(f[((ict['mat'] <= 1) & (f.max(1) < NS)) | ((f[:, 0] >= EYE_L.start) & (f[:, 0] < EYE_R.stop))])


def lines(P, H, V, cam):
    """edges of the drawn head as pixel lines, only where the camera can see them: lids, lips, outer edge, jaw in front of the neck"""
    A = flow.anatomy(P)
    depth = raster(project(V, cam, .25), A.outer, round(cam['w'] / 4), round(cam['h'] / 4))[2]
    out = []
    for loop in [e.loop for e in A.eye.values()] + [A.mouth.ring[A.mouth.r0 + 7], A.mouth.ring[A.mouth.r0 + 12]]:
        p = project(V[np.r_[loop, loop[:1]]], cam)
        x, y = (p[:, :2] / 4).astype(int).T
        ok = (x >= 0) & (y >= 0) & (x < depth.shape[1]) & (y < depth.shape[0])
        ok[ok] = p[ok, 2] < depth[y[ok], x[ok]] + .35
        out += [p[k, :2] for k in np.split(np.arange(len(p)), np.flatnonzero(~ok)) if len(k) > 2]
    edge = outline.silhouette(V, A.outer, cam, step=2)[0]
    cut = np.flatnonzero(np.linalg.norm(np.diff(edge, axis=0), axis=1) > .02 * max(cam['w'], cam['h'])) + 1
    out += [q for q in np.split(edge, cut) if len(q) > 2]
    solid = np.where(depth < 1e6, depth, 0).astype(np.float32)                    # 0 = background: that edge is drawn already
    near = cv2.erode(solid, np.ones((3, 3)))
    behind = ((solid - near > .6) & (near > 0)).astype(np.uint8)                 # neck right beside the jaw that hides it
    for c in cv2.findContours(behind, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
        if len(c) > .08 * depth.shape[1]:
            q = 4. * c[:, 0] + 2
            out.append(np.stack([np.convolve(np.r_[q[-4:, i], q[:, i], q[:4, i]], np.ones(9) / 9, 'valid') for i in (0, 1)], 1))
    return out


def draw(im, paths, origin, zoom, colour=(90, 255, 90), thick=1):
    """pixel lines over a crop that starts at origin and is enlarged"""
    for q in paths:
        cv2.polylines(im, [np.round((q - origin) * zoom * 16).astype(np.int32)], False, colour, thick, cv2.LINE_AA, 4)
    return im


def bright(im, g=.62):
    """lifts the shadows"""
    return (255 * (im / 255.) ** g).astype(np.uint8)


def ruler(im, origin, zoom):
    """grid lines with the pixel numbers of the full frame, so that a position can be read off"""
    h, w = im.shape[:2]
    step = next(s for s in (5, 10, 20, 50, 100, 200, 500, 1000) if s * zoom >= 90)
    o = im.copy()
    for axis, size in ((0, w), (1, h)):
        for v in range(int(np.ceil(origin[axis] / step)) * step, int(origin[axis] + size / zoom) + 1, step):
            a = round((v - origin[axis]) * zoom)
            p, q = ((a, 0), (a, h)) if axis == 0 else ((0, a), (w, a))
            cv2.line(o, p, q, (255, 255, 255), 1)
    o = cv2.addWeighted(o, .35, im, .65, 0)
    for axis, size in ((0, w), (1, h)):
        for v in range(int(np.ceil(origin[axis] / step)) * step, int(origin[axis] + size / zoom) + 1, step):
            a = round((v - origin[axis]) * zoom)
            at = (min(a + 4, w - 70), 18) if axis == 0 else (4, max(a - 5, 36))
            wide, tall = cv2.getTextSize(str(v), 0, .55, 1)[0]
            field = o[max(0, at[1] - tall - 3):at[1] + 4, max(0, at[0] - 2):at[0] + wide + 3]
            field //= 4                                                          # dark field behind the letters
            cv2.putText(o, str(v), at, 0, .55, (120, 255, 255), 1, cv2.LINE_AA)
    return o


def crop(im, mid, wide, tall, most=6., out=1500):
    """cuts a piece around a pixel and enlarges it, at most six times -> picture, upper left corner, zoom"""
    h, w = im.shape[:2]
    wide, tall = int(min(wide, w)), int(min(tall, h))
    x = int(np.clip(mid[0] - wide / 2, 0, w - wide))
    y = int(np.clip(mid[1] - tall / 2, 0, h - tall))
    z = min(most, out / max(wide, tall))
    way = cv2.INTER_CUBIC if z > 1 else cv2.INTER_AREA
    return cv2.resize(im[y:y + tall, x:x + wide], None, fx=z, fy=z, interpolation=way), np.array([x, y], float), z


# ---------- look ----------
def run_look(P, o):
    """a crop of one frame with a ruler in pixels of the full frame"""
    im, full = frame_at_hand(P, o.clip, o.frame)
    h, w = im.shape[:2]
    H = P.head() if os.path.exists(P.p('work', 'head.npz')) else None
    cam = camera_of(P, o.clip, o.frame) if H is not None and os.path.exists(P.p('work', 'cams.npz')) else None
    if not full:
        P.warn('this frame exists only as a small copy: good for finding a place, not for tracing or for judging pores')
    if o.at:
        if cam is None:
            raise Stop('--at needs the head and a camera for this frame', 'use --xy x,y instead, or no place at all to see the whole frame')
        X, cm = middle_of(P, H, H['V'], o.at)
        q = project(X[None], cam)[0]
        cm = o.cm or cm
        side = cm * cam['f'] / q[2]
        pic, origin, z = crop(im, q[:2], side, side * .8)
        print(f"      {o.at}: middle at pixel {q[0]:.0f},{q[1]:.0f}; {cam['f'] / q[2]:.0f} pixels per cm; "
              f"crop {side / (cam['f'] / q[2]):.1f} cm wide, {z:.1f} times")
    elif o.xy:
        xy = [float(v) for v in o.xy.split(',')]
        side = (o.cm or 6) * (cam['f'] / project(H['V'][:9409].mean(0)[None], cam)[0, 2] if cam else w / 20)
        pic, origin, z = crop(im, xy, side, side * .8)
    else:
        pic, origin, z = crop(im, (w / 2, h / 2), w, h)
    if o.bright:
        pic = bright(pic)
    if o.model and cam is not None:
        draw(pic, lines(P, H, H['V'], cam), origin, z)
    elif o.model:
        P.warn('no camera for this frame, so the head cannot be drawn over it')
    if cam is not None:
        print('      seen from yaw {:.0f} (+ = the person\'s left), pitch {:.0f} (+ = above)'.format(*yaw_pitch(cam)))
    P.sheet('look', [[ruler(pic, origin, z)]], 1600)
    print('NEXT  read positions off the yellow numbers (pixels of the full frame); trace NAME --points x,y ... lifts a line to the head')


# ---------- trace ----------
def smooth_line(q, n=60):
    """a curve through the points that were read, in even steps"""
    if len(q) < 3:
        return np.linspace(q[0], q[-1], n)
    s = np.r_[0, np.cumsum(np.sqrt(np.linalg.norm(np.diff(q, axis=0), axis=1)))]
    c = CubicSpline(s, q)(np.linspace(0, s[-1], 20 * n))
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    return np.stack([np.interp(np.linspace(0, d[-1], n), d, c[:, k]) for k in (0, 1)], 1)


def lift(V, rest, F, cam, q):
    """pixels -> points on the head. Beside the head: the depth of the nearest edge. -> X on the resting head, corners, weights, pixels
    missed by"""
    lo, hi = np.floor(q.min(0) - 60).astype(int), np.ceil(q.max(0) + 60).astype(int)
    z = min(2., 1600 / max(hi - lo))
    p = project(V, cam) - [*lo, 0]
    p[:, :2] *= z
    w, h = np.ceil((hi - lo) * z).astype(int)
    i, b, _ = raster(p, F, int(w), int(h))
    if not (i >= 0).any():
        return None
    far, near = distance_transform_edt(i < 0, return_indices=True)
    a = np.clip(((q - lo) * z).astype(int), 0, [w - 1, h - 1])
    y, x = near[:, a[:, 1], a[:, 0]]
    t = F[i[y, x]]
    u = np.concatenate([1 - b[y, x].sum(1, keepdims=True), b[y, x]], 1)
    X = (rest[t] * u[..., None]).sum(1)
    on = np.stack([x + .5, y + .5], 1) / z + lo
    depth = project((V[t] * u[..., None]).sum(1), cam)[:, 2]
    # the rest of the way, across the view
    side = np.c_[(q - on) * [1, -1] * (depth / cam['f'])[:, None], np.zeros(len(q))] @ cam['R']
    return X + np.where(far[a[:, 1], a[:, 0]][:, None] > 1, side, 0), t, u, far[a[:, 1], a[:, 0]] / z


def run_trace(P, o):
    """writes traces/<name>.json: the line on the resting head"""
    if not re.fullmatch(NAMES, o.name):
        raise Stop(f'"{o.name}" is not the name of a line',
                   'use lid_up_L lid_lo_L crease_L brow_L jaw_L (or _R), lip_line lip_up lip_lo, hairline, fold_<word>')
    P.need('head.npz', 'cams.npz')
    try:
        px = np.array([[float(v) for v in p.split(',')] for p in o.points])
    except ValueError:
        px = np.zeros((0, 2))
    if px.ndim != 2 or px.shape[1] != 2 or len(px) < 2:
        raise Stop('the points are not readable', 'write them like this: --points 1020,1433 1061,1420 1101,1418')
    im, full = frame_at_hand(P, o.clip, o.frame)
    if (px < 0).any() or (px > [im.shape[1], im.shape[0]]).any():
        raise Stop(f'a point lies outside the frame of {im.shape[1]} x {im.shape[0]} pixels',
                   'read the yellow numbers of the look picture, not the pixels of the sheet')
    if not full:
        P.warn('this frame exists only as a small copy: the line is good to about 2 pixels of that copy')
    H = P.head()
    V = H['V'].astype(float)
    mood = o.mood or next((m for m, v in P.index()['moods'].items() if [v['clip'], v['idx']] == [o.clip, o.frame]), None)
    if mood and os.path.exists(P.p('work', 'moods.npz')):
        M = np.load(P.w('moods.npz'))
        if mood in M['names'] and str(M['stamp']) == H['stamp']:
            V = V + M['D'][list(M['names']).index(mood)]
    cam = camera_of(P, o.clip, o.frame, V)
    if cam is None:
        raise Stop('there is no camera for this frame and no face was found in it', 'take a frame from the list in work/frames.json')
    q = smooth_line(px)
    got = lift(V, H['V'].astype(float), surface(P), cam, q)
    if got is None:
        raise Stop('the line lies beside the head', 'check the numbers with: look --clip %s --frame %d --model' % (o.clip, o.frame))
    X, t, u, miss = got
    f = P.p('traces', o.name + '.json')
    os.makedirs(os.path.dirname(f), exist_ok=True)
    write_json(f, dict(name=o.name, clip=o.clip, frame=o.frame, mood=mood, px=px.tolist(), X=X.round(4).tolist(), tri=t.tolist(),
                       bary=u.round(4).tolist(), stamp=H['stamp']))
    long = np.linalg.norm(np.diff(X, axis=0), axis=1).sum()
    print(f'      {o.name}: {len(px)} points, {long:.1f} cm on the head, from {miss.max():.0f} pixels beside it at most')
    if miss.max() > .5 * cam['f'] / project(X[:1], cam)[0, 2]:
        P.warn('part of the line lies more than half a centimetre beside the head: right for a wrong outline, else check the points')
    mid, size = q.mean(0), np.ptp(q, axis=0).max() * 1.5 + 60
    pic, origin, z = crop(im, mid, size * 1.15, size)
    edges = lines(P, H, V, cam)
    model = draw(pic.copy(), edges, origin, z)
    draw(model, [q], origin, z, (60, 60, 255), 2)
    for k, a in enumerate(px):
        c = tuple(int(v) for v in np.round((a - origin) * z))
        cv2.circle(model, c, 5, (0, 220, 255), 1, cv2.LINE_AA)
        cv2.putText(model, str(k + 1), (c[0] + 7, c[1] - 7), 0, .5, (0, 220, 255), 1, cv2.LINE_AA)
    P.sheet('trace_' + o.name, [[ruler(pic, origin, z), model]], 1900)
    print('      red = your line, green = the head as it is now. Red must lie exactly on the edge in the photo')
    kind = o.name.split('_')[0]
    if kind in ('lid', 'lip', 'jaw') and edges:
        gap = cKDTree(np.concatenate(edges)).query(q)[0] * project(X[:1], cam)[0, 2] / cam['f']
        print(f'      your line is {10 * np.median(gap):.1f} mm (at most {10 * gap.max():.1f} mm) from the nearest edge of the head')
    if kind == 'fold' and not mood:
        P.warn('a fold belongs to a mood: say which one with --mood, else no step uses it')
    if kind in AFTER:
        print(f"NEXT  {'moods' if mood else AFTER[kind]}   (uses the line instead of the detector; delete {f} to go back)")
    else:
        print('NEXT  no step reads this line, it only measures. For the jaw: references/shape.md')
