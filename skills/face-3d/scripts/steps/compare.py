"""Step compare: photo beside page, seen by the same camera in the same light, with the numbers that can be trusted.

compare                          face, eyes, moods, hair and frames no step has used
compare --what face|eyes|moods|hair|held
compare --place chin             one place close: photo, page before the last change, page now, clay
compare --mood smile             one mood in the same way"""
import base64
import contextlib
import hashlib
import json
import os

import cv2
import numpy as np

import bake
import flow
import outline
from anatomy import Ball
from browser import Browser, chrome, serve
from core import normals, project, raster, tris
from look import bright, camera_of, draw, frame_at_hand, lines, middle_of
from project import EYE_L, EYE_R, NS, NSKIN, SEG, TEETH_LO, TEETH_UP, fit, srgb, unsrgb, write_json, yaw_pitch

NEEDS = ['cams.npz', 'head.npz', 'frames.json', 'tex/face_albedo.png', 'tex/head_albedo.png']
MAKES = ['compare.json']
USES = ['../page/data/pack.json']                                                # a new page is compared again
HEAD = True
LUM = np.array([.2126, .7152, .0722])
WHAT = ('face', 'eyes', 'moods', 'hair', 'held')
# mm: fine grain, pores, coarse pores, small folds and spots
BANDS = ((.12, .25), (.25, .5), (.5, 1.), (1., 2.))
REGIONS = dict(forehead=(151, .9), temple_L=(251, .5), temple_R=(21, .5), nose=(4, .35), under_eye_L=(450, .35), under_eye_R=(230, .35),
               upper_lip=(164, .3), lips=(16, .16), chin=(199, .5), jaw_L=(365, .6), jaw_R=(136, .6), brow_L=(334, .22), brow_R=(105, .22))
# cm; share of light on skin; on brows, iris and hair
LIMIT = dict(outline=.15, spot=.20, tone=.10, dark=.25)
KEYS = ('neutral', 'smile', 'happy', 'laugh', 'sad', 'angry', 'surprised', 'worried', 'skeptical', 'wink', 'kiss', 'sleepy')


def args(p):
    """options of the step"""
    p.add_argument('--what', choices=WHAT, help='only one part; without it all of them')
    p.add_argument('--place', help='one place close up, names as in: look --at')
    p.add_argument('--mood', help='one mood large')
    p.add_argument('--clip', help='with --frame: this frame instead of the one chosen automatically')
    p.add_argument('--frame', type=int)
    p.add_argument('--plain', action='store_true',
                   help='without the page: the bare skin map in the measured light; a fault that stays is in the map, '
                        'one that goes is in the page')
    p.add_argument('--cm', type=float, help='width of the close-up in cm')


# ---------- who draws the head ----------
class Page:
    """the finished page in a browser without window; it draws one view of a solved camera"""
    name = 'page'

    def __init__(s, P, b):
        """b = browser with the page open"""
        s.P, s.b = P, b
        s.info = b.ev('face3d.test.info()')
        s.put(light='Camera', tone='Camera', wear={k: False for k in s.info['wear'] if k != 'bust'}, set=dict(grain=0))

    def put(s, **state):
        """set parts of the state of the page"""
        s.b.ev(f'face3d.test.set({json.dumps(state)})')

    def light(s, sh):
        """use the light of one frame (nine colours in the head frame) as the camera light of the page"""
        s.put(light='Camera', tone='Camera', sh=np.asarray(sh, float).round(5).tolist())

    def clay(s, cam, box, w, h):
        """the bare shape under a lamp that stands beside the camera"""
        s.draw(cam, box, 8, 8, view='clay', hair=False)
        pic = s.draw(cam, box, w, h, light=dict(set='Studio', fixed=True), tone='AgX')
        s.put(view='skin', hair=True, light='Camera', tone='Camera')
        return pic

    def draw(s, cam, box, w, h, **state):
        """picture of the part `box` (x, y, w, h in frame pixels) at w x h; the frame must be free of lens distortion"""
        if state:
            s.put(**state)
        c = dict(R=np.asarray(cam['R'], float).tolist(), t=np.asarray(cam['t'], float).tolist(), crop=[float(v) for v in box],
                 **{k: float(cam[k]) for k in ('f', 'cx', 'cy', 'w', 'h')})
        s.b.ev(f'face3d.test.camera({json.dumps(c)})')
        d = s.b.ev(f'face3d.test.render({int(w)},{int(h)})').split(',', 1)[1]
        return cv2.imdecode(np.frombuffer(base64.b64decode(d), np.uint8), 1)


class Soft:
    """the same without a browser: skin map, eyes, teeth and plain strands, no shine and no shadows"""
    name = 'software picture'

    def __init__(s, P):
        """head, faces and maps of the project"""
        s.P, s.H, s.ict = P, P.head(), P.ict()
        f, m = s.ict['f'], s.ict['mat']
        F, uv = bake.skin_faces(s.ict)
        k = f[((f[:, 0] >= TEETH_UP.start) & (f[:, 0] < EYE_R.stop)) | ((m <= 1) & (f.max(1) >= NSKIN) & (f.max(1) < NS))]
        rest = tris(k)
        s.F, s.uv = np.concatenate([F, rest]), np.concatenate([uv, np.full((len(rest), 3, 2), [9.5, .5])])
        s.tex = {t: cv2.imread(P.w('tex', n + '_albedo.png')) for t, n in enumerate(('face', 'head'))}
        look = P.look()
        s.colour = np.tile(np.array(look.get('skin', [.42, .25, .18])) * [.5, .3, .3], (len(s.H['V']), 1))
        s.colour[TEETH_UP.start:TEETH_LO.stop] = look.get('enamel', [.5, .45, .36])
        for e, name in enumerate((EYE_L, EYE_R)):
            q = s.H['V'][name] - s.H['eye_c'][e]
            r = np.hypot(q[:, 0] - np.median(q[q[:, 2] > np.percentile(q[:, 2], 90), 0]), q[:, 1]) / s.H['iris_r'][e]
            c = np.where((r < 1)[:, None], look.get('iris', [.05, .04, .03]), look.get('sclera', [.42, .38, .34]))
            c[r < look.get('pupil', .34)] = .004
            s.colour[name] = np.where((q[:, 2] > 0)[:, None], c, look.get('sclera', [.42, .38, .34]))
        s.moods = np.load(P.w('moods.npz')) if os.path.exists(P.p('work', 'moods.npz')) else None
        s.hair = np.load(P.w('hair.npz')) if os.path.exists(P.p('work', 'hair.npz')) else None
        s.info = dict(moods=[str(n) for n in s.moods['names']] if s.moods is not None else ['neutral'], wear=[], stamp=s.H['stamp'],
                      sliders=[])
        s.state, s.sh = dict(mood='neutral', view='skin', hair=True), np.eye(9)[:, :1] * [[.8, .8, .8]]

    def put(s, **state):
        """remember parts of the state"""
        s.state.update(state)

    def light(s, sh):
        """use the light of one frame"""
        s.sh = np.asarray(sh, float)

    def shape(s):
        """the head in the chosen mood"""
        V = s.H['V'].astype(float)
        if s.state['mood'] != 'neutral' and s.state['mood'] in s.info['moods']:
            V = V + s.moods['D'][s.info['moods'].index(s.state['mood'])]
        return V

    @staticmethod
    def window(cam, box):
        """camera that sees only one part of the frame"""
        return {**cam, 'k1': 0., 'cx': cam['cx'] - box[0], 'cy': cam['cy'] - box[1], 'w': box[2], 'h': box[3]}

    def clay(s, cam, box, w, h):
        """the bare shape under a lamp that stands beside the camera"""
        z = w / box[2]
        return cv2.resize(flow.clay(flow.anatomy(s.P), s.shape(), s.window(cam, box), z), (int(w), int(h)))

    def draw(s, cam, box, w, h, **state):
        """see Page.draw"""
        s.put(**state)
        V, z = s.shape(), w / box[2]
        c = s.window(cam, box)
        N = normals(V, s.F)
        light = np.maximum(bake.sh9(N) @ s.sh, .03)
        light[NSKIN:TEETH_UP.start] *= .3
        pic = bake.soft_render(V, s.F, s.uv, s.tex, c, z, light, s.colour)
        if s.hair is not None and s.state['hair']:
            s.strands(pic, V, c, z)
        return cv2.resize(pic, (int(w), int(h)))

    def strands(s, pic, V, c, z):
        """hair of the scalp as plain lines, from far to near"""
        g = {k: s.hair[k][s.hair['group'] == 0] for k in ('P', 'C0', 'C1', 'tri')}
        if not len(g['P']):
            return
        p = project(g['P'].reshape(-1, 3).astype(float), c, z).reshape(*g['P'].shape)
        depth = raster(project(V, c, z), s.F, pic.shape[1], pic.shape[0])[2]
        q = np.clip(p[:, 6, :2].astype(int), 0, [pic.shape[1] - 1, pic.shape[0] - 1])
        seen = p[:, 6, 2] < depth[q[:, 1], q[:, 0]] + .15
        root = normals(V, s.F)[g['tri'][:, 0]]
        col = (srgb((g['C0'] + g['C1']) / 2 * np.maximum(bake.sh9(root) @ s.sh, .05)) * 255)[:, ::-1]
        order = np.argsort(-p[:, 6, 2])
        for k in order[seen[order]]:
            cv2.polylines(pic, [np.round(p[k, :, :2] * 8).astype(np.int32)], False, col[k].tolist(), 1, cv2.LINE_AA, 3)


@contextlib.contextmanager
def drawer(P, plain=False):
    """the page when there is one and a browser to show it, else (or when plain) the software picture"""
    page = P.p('page', 'index.html')
    if plain:
        D = Soft(P)
        D.hair = None
        yield D
        return
    if os.path.exists(page) and chrome():
        with serve(P.p('page')) as url, Browser((800, 800)) as b:
            b.open(url)
            yield Page(P, b)
        return
    why = 'no page yet (step pack)' if chrome() else 'no Chrome, Chromium or Edge found'
    P.warn(why + ': the head is drawn by simple software, hair and shine are not to be judged')
    yield Soft(P)


# ---------- one frame ----------
class View:
    """a frame, its camera without lens distortion, its light"""

    def __init__(s, P, clip, idx, cam, hold=False):
        """cam = solved camera with its lens; hold = no step has used this frame"""
        s.P, s.clip, s.idx, s.hold, s.lens = P, clip, int(idx), hold, cam
        s.cam = {**cam, 'k1': 0.}
        s.yaw, s.pitch = yaw_pitch(cam)
        s._im = None

    @property
    def im(s):
        """the frame without lens distortion"""
        if s._im is None:
            im, s.full = frame_at_hand(s.P, s.clip, s.idx)
            s._im = s.straight(im)
        return s._im

    def straight(s, im, way=cv2.INTER_LINEAR):
        """takes the lens distortion out of any picture of this frame"""
        c = s.lens
        if im is None or abs(c['k1']) < 1e-4:
            return im
        K = np.array([[c['f'], 0, c['cx'] - .5], [0, c['f'], c['cy'] - .5], [0, 0, 1.]])
        maps = cv2.initUndistortRectifyMap(K, np.array([c['k1'], 0, 0, 0.]), None, K, (int(c['w']), int(c['h'])), cv2.CV_32FC1)
        return cv2.remap(im, *maps, way)

    def cut(s, box, w, h):
        """the part of the photo that a picture of the page shows"""
        x, y, bw, bh = box
        A = np.array([[bw / w, 0, x + (bw / w - 1) / 2], [0, bh / h, y + (bh / h - 1) / 2]])
        im = s.im
        if bw / w > 1.2:
            im = cv2.GaussianBlur(im, (0, 0), .35 * bw / w)
        return cv2.warpAffine(im, A, (int(w), int(h)), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_CUBIC, borderValue=(60, 60, 60))

    def title(s):
        """which frame this is, for the printed list"""
        return f"{s.clip} {s.idx} (yaw {s.yaw:.0f}, pitch {s.pitch:.0f}{', no step has used it' if s.hold else ''})"


def tag(im, text):
    """small caption in the corner of a picture"""
    o = im.copy()
    k = max(.6, im.shape[1] / 700)
    thick = max(1, int(1.6 * k))
    (w, h), low = cv2.getTextSize(text, 0, .75 * k, thick)
    o[:int(h + low + 8 * k), :int(w + 14 * k)] = o[:int(h + low + 8 * k), :int(w + 14 * k)] // 4      # dark field behind the letters
    cv2.putText(o, text, (int(7 * k), int(h + 4 * k)), 0, .75 * k, (255, 255, 255), thick, cv2.LINE_AA)
    return o


def head_box(V, cam):
    """the part of the frame that holds the head with its hair and a piece of neck; never more than the frame itself shows"""
    k = V[:NSKIN, 1] > V[:6706, 1].min() - 1.5                                   # down to a little below the chin
    p = project(V[:NSKIN][k], cam)[:, :2]
    a, b = p.min(0), p.max(0)
    d = b - a
    x0, y0 = max(a[0] - .08 * d[0], 0), max(a[1] - .13 * d[1], 0)
    x1, y1 = min(b[0] + .08 * d[0], cam['w']), min(b[1] + .04 * d[1], cam['h'])
    return float(x0), float(y0), float(max(x1 - x0, 40)), float(max(y1 - y0, 40))


def wide(box, h):
    """width of a picture of this part that is h pixels high"""
    return max(8, round(h * box[2] / box[3]))


def place_box(P, H, V, cam, name, cm=None, tall=.8):
    """the part of the frame round a named place"""
    X, usual = middle_of(P, H, V, name)
    x, y, d = project(X[None], cam)[0]
    w = (cm or usual) * cam['f'] / d
    return x - w / 2, y - w * tall / 2, w, w * tall


def light_of(P, H, v):
    """light of a frame as nine colours in the head frame: measured by the step skin, or solved here from the finished skin"""
    f = P.p('work', 'light.npz')
    near = None
    if os.path.exists(f):
        L = np.load(f)
        if str(L['stamp']) == H['stamp']:
            same = [k for k in range(len(L['idx'])) if str(L['clip'][k]) == v.clip]
            exact = [k for k in same if int(L['idx'][k]) == v.idx]
            if exact:
                return L['sh'][exact[0]].astype(float)
            near = np.median(L['sh'], 0).astype(float)
            if same:
                cams = P.cams()
                far = [np.hypot(*np.subtract(yaw_pitch(cams.get(v.clip, L['idx'][k])), (v.yaw, v.pitch))) for k in same]
                near = L['sh'][same[int(np.argmin(far))]].astype(float)
    if near is None:
        near = np.array(P.look().get('sh') or np.eye(9)[:, :1] * [[.8, .8, .8]], float)
    V, ict, z = H['V'].astype(float), P.ict(), 480 / max(v.cam['w'], v.cam['h'])
    F, uv = bake.skin_faces(ict)
    i, b, _ = raster(project(V, v.cam, z), F, round(v.cam['w'] * z), round(v.cam['h'] * z))
    m = (i >= 0) & (uv[np.maximum(i, 0)][..., 0].max(-1) < 1)
    u = np.concatenate([1 - b[m].sum(1, keepdims=True), b[m]], 1)
    X, q = (V[F[i[m]]] * u[..., None]).sum(1), (uv[i[m]] * u[..., None]).sum(1)
    N = (normals(V, F)[F[i[m]]] * u[..., None]).sum(1)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    a = cv2.resize(cv2.imread(P.w('tex', 'face_albedo.png')), (1024, 1024), interpolation=cv2.INTER_AREA)
    a = unsrgb(a[np.clip(((1 - q[:, 1]) * 1024).astype(int), 0, 1023), np.clip((q[:, 0] * 1024).astype(int), 0, 1023)][:, ::-1] / 255.)
    t = P.linear(cv2.resize(v.im, (i.shape[1], i.shape[0]), interpolation=cv2.INTER_AREA), v.clip)[m]
    L_ = lambda k: (V[H['mp_tri'][k]] * H['mp_bary'][k][..., None]).sum(1)
    edge = np.min([np.linalg.norm(X - c, axis=1) / r for c,
                   r in ((L_([33, 133]).mean(0), 2.4), (L_([263, 362]).mean(0), 2.4), (L_([13, 14]).mean(0), 3.2))], 0)
    e = -v.cam['R'].T @ v.cam['t'] - X
    ok = (edge > 1) & ((N * e).sum(1) / np.linalg.norm(e, axis=1) > .3) & (t.max(1) < .9) & (t.min(1) > .004) & (X[:, 1] > L_([152])[0, 1])
    if ok.sum() < 400:
        return near
    B, out = bake.sh9(N[ok]), np.zeros((9, 3))
    round_ = bake.sh9(bake.sphere(200)) # all directions: few pixels look down, but no light is negative
    for c in range(3):
        y, w = t[ok, c] / np.maximum(a[ok, c], .01), np.ones(ok.sum())
        gain = np.median(y) / max(np.median(B @ near[:, c]), 1e-3)
        dark = np.zeros(len(round_), bool)
        for _ in range(12):
            # leans on the light of the nearest frame, made as bright as this one
            D, least = round_[dark], .12 * np.median(y)
            G = B.T @ (B * w[:, None]) + .2 * w.sum() * np.eye(9) + .05 * w.sum() * D.T @ D
            out[:, c] = np.linalg.solve(G, B.T @ (w * y) + .2 * w.sum() * gain * near[:, c] + .05 * w.sum() * least * D.sum(0))
            r = y / np.maximum(B @ out[:, c], 1e-3) - 1
            w = 1 / (1 + (r / .15) ** 2)
            dark |= round_ @ out[:, c] < least
    return out


def level(D, v, box, sh, H, **state):
    """makes the picture of the head as bright as the photo on both cheeks, because exposure differs from frame to frame"""
    w = 420
    h = round(w * box[3] / box[2])
    D.light(sh)
    a, b = v.P.linear(v.cut(box, w, h), v.clip), v.P.linear(D.draw(v.cam, box, w, h, **state), v.clip)
    V = H['V']
    q = (project(np.stack([middle_of(v.P, H, V, 'cheek_' + s)[0] for s in 'LR']), v.cam)[:, :2] - box[:2]) * w / box[2]
    r = max(3, round(.8 * v.cam['f'] / project(V[:9409].mean(0)[None], v.cam)[0, 2] * w / box[2]))
    side = 0 if v.yaw > 0 else 1                                                 # the cheek that faces the camera
    x, y = int(np.clip(q[side, 0], r, w - r)), int(np.clip(q[side, 1], r, h - r))
    k = [np.median(im[y - r:y + r, x - r:x + r] @ LUM) for im in (a, b)]
    gain = float(np.clip(k[0] / max(k[1], 1e-3), .3, 3))
    D.light(np.asarray(sh) * gain)
    return np.asarray(sh) * gain


# ---------- numbers ----------
def patches(P, H, V, v):
    """pixels of every region that faces the camera and is not hidden: name -> (x, y, radius) in the frame"""
    A = flow.anatomy(P)
    N, eye = normals(V, A.outer), -v.cam['R'].T @ v.cam['t']
    depth = raster(project(V, v.cam, .125), A.outer, round(v.cam['w'] / 8), round(v.cam['h'] / 8))[2]
    out = {}
    for name, (i, r) in {**REGIONS, 'cheek_L': (280, .7), 'cheek_R': (50, .7)}.items():
        X = (V[H['mp_tri'][i]] * H['mp_bary'][i][:, None]).sum(0)
        n, e = N[H['mp_tri'][i]].mean(0), eye - X
        x, y, d = project(X[None], v.cam)[0]
        inside = 20 < x < v.cam['w'] - 20 and 20 < y < v.cam['h'] - 20
        if n @ e / np.linalg.norm(e) > .5 and inside and depth[int(y / 8), int(x / 8)] > d - .4:
            out[name] = x, y, r * v.cam['f'] / d
    return out


def tone(P, H, V, v, D, box, **state):
    """light of every region as a ratio to the cheek, page against photo: 0 = same, .1 = page 10 % lighter; and how much redder the page
    is"""
    out = {}
    for name, q in colours(P, H, V, v, D, box, **state).items():
        out[name] = round(float(q[1] @ LUM / (q[0] @ LUM) - 1), 3), round(float((q[1][0] / q[1][1]) / (q[0][0] / q[0][1]) - 1), 3)
    return out


def colours(P, H, V, v, D, box, **state):
    """linear colour of every region against the cheek: name -> photo, page"""
    w = 900
    h = round(w * box[3] / box[2])
    z = w / box[2]
    a, b = P.linear(v.cut(box, w, h), v.clip), P.linear(D.draw(v.cam, box, w, h, **state), v.clip)
    val = {}
    for name, (x, y, r) in patches(P, H, V, v).items():
        m = np.zeros((h, w), np.uint8)
        cv2.circle(m, (int((x - box[0]) * z), int((y - box[1]) * z)), max(2, int(r * z)), 1, -1)
        if m.sum() > 12:
            val[name] = [np.median(im[m > 0], 0) for im in (a, b)]
    A = flow.anatomy(P)
    for k, s in enumerate('LR'):                                                 # white and iris: inside the lids
        ball = Ball(A, V, s)
        deep = project(ball.c[None], v.cam)[0, 2]
        loop = (project(V[A.eye[s].loop], v.cam)[:, :2] - box[:2]) * z
        m = np.zeros((h, w), np.uint8)
        cv2.fillPoly(m, [np.round(loop).astype(np.int32)], 1)
        m = bake.grow(m > 0, -max(1, round(.06 * v.cam['f'] / deep * z)))
        c = (project((ball.c + ball.axis * ball.r)[None], v.cam)[0, :2] - box[:2]) * z
        yy, xx = np.mgrid[:h, :w]
        far = np.hypot(xx - c[0], yy - c[1]) / (H['iris_r'][k] * v.cam['f'] / deep * z)
        for name, q in (('white_', m & (far > 1.25)), ('iris_', m & (far > .5) & (far < .85))):
            if q.sum() > 15 and abs(v.yaw) < 50:
                val[name + s] = [np.median(im[q], 0) for im in (a, b)]
    if os.path.exists(P.p('work', 'seg', v.clip, f'{v.idx:05d}.png')):
        s = cv2.warpAffine(v.straight(P.seg(v.clip, v.idx), cv2.INTER_NEAREST), np.array([[1 / z, 0, box[0]], [0, 1 / z, box[1]]]), (w, h),
                           flags=cv2.WARP_INVERSE_MAP | cv2.INTER_NEAREST)
        now, bald = D.draw(v.cam, box, w, h, **state), D.draw(v.cam, box, w, h, **{**state, 'hair': False})
        D.put(hair=state.get('hair', True))
        # only where both show hair: elsewhere we would compare it with the wall
        q = bake.grow(s == SEG['hair'], -5) & bake.grow(abs(now.astype(int) - bald).max(2) > 8, -3)
        q[int(h * .75):] = False
        if q.sum() > 400:
            val['hair'] = [np.mean(im[q], 0) for im in (a, b)]
    ref = [k for k in ('cheek_L', 'cheek_R') if k in val]
    if not ref:
        return {}
    c = [np.exp(np.mean([np.log(np.maximum(val[k][j], 1e-4)) for k in ref], 0)) for j in (0, 1)]
    return {name: (np.maximum(p, 1e-4) / c[0], np.maximum(q, 1e-4) / c[1]) for name, (p, q) in val.items()}


def lip_dye(P, D):
    """factor (r, g, b) that brings the lips of the page to those of calm frames from the front, both against the cheek; None without one"""
    H = P.head()
    V, rows = H['V'].astype(float), []
    for v in choose(P, P.cams(), ((0, 0), (12, 0), (-12, 0), (6, 8), (-6, -8)), ('skin', 'shape', 'outline')):
        if abs(v.yaw) > 25 or abs(v.pitch) > 20:
            continue
        box = head_box(V, v.cam)
        level(D, v, box, light_of(P, H, v), H, mood='neutral', view='skin', hair=True)
        got = colours(P, H, V, v, D, box).get('lips')
        if got:
            rows.append(got[0] / got[1])
    if len(rows) < 2:
        return None
    f = np.median(rows, 0)
    return np.clip(f / (f @ LUM) ** .8, .75, 1.4)                                # mostly the colour: the lower lip looks up to the lamps


def hair_dye(P, D):
    """factor (r, g, b) on the colour of the hair that makes the page as bright beside the cheek as the photos. The strands were coloured
    with simple light; the page adds shine and scattered light. Two test colours give the straight line between them
    -> factor, error left"""
    H = P.head()
    V, rows = H['V'].astype(float), []
    for v in choose(P, P.cams(), ((0, 0), (42, 0), (-42, 0), (25, 20), (-25, 20)), ('hair', 'skin', 'shape', 'outline')):
        box = head_box(V, v.cam)
        level(D, v, box, light_of(P, H, v), H, mood='neutral', view='skin', hair=True, dye=[1, 1, 1])
        got = []
        for f in (1., .4):
            D.put(dye=[f] * 3)
            got.append(tone(P, H, V, v, D, box).get('hair'))
        if all(got):
            rows.append([1 + got[0][0], 1 + got[1][0], 1 + got[0][1]])
    if len(rows) < 2:
        return None, None
    one, less, red = np.median(rows, 0)
    f = float(np.clip(1 - (one - 1) * .6 / max(one - less, .05), .25, 1.8))
    red = float(np.clip(red ** -.5, .85, 1.25)) # half of the way: lamps behind the head colour the photo too
    c = np.array([red, 1, 1 / red ** .5]) * f
    D.put(dye=c.tolist())
    return c, one - 1


def grain(P, H, V, v, D, **state):
    """strength of fine structure on cheek and forehead, page divided by photo, per band in mm; None where the photo is too coarse"""
    got = []
    for name, (x, y, _) in patches(P, H, V, v).items():
        if name not in ('cheek_L', 'cheek_R', 'forehead'):
            continue
        X = middle_of(P, H, V, name)[0]
        mm = v.cam['f'] / project(X[None], v.cam)[0, 2] / 10
        n = int(min(18 * mm, 900))
        box = x - n / 2, y - n / 2, n, n
        a, b = [np.log(np.maximum(P.linear(im, v.clip) @ LUM, .004)) for im in (v.cut(box, n, n), D.draw(v.cam, box, n, n, **state))]
        row = []
        for lo, hi in BANDS:
            if lo * mm < 1.6:
                row.append(np.nan)
                continue
            f = lambda im: cv2.GaussianBlur(im, (0, 0), lo * mm / 2.355) - cv2.GaussianBlur(im, (0, 0), hi * mm / 2.355)
            q = slice(n // 8, -n // 8)
            row.append(np.median(abs(f(b)[q, q])) / max(np.median(abs(f(a)[q, q])), 1e-5))
        got.append(row)
    return [None if np.isnan(x).all() else round(float(np.nanmedian(x)), 2) for x in np.array(got).T] if got else []


def points_on(P, pictures):
    """468 face points found in pictures, in pixels of each picture; None where no face was found"""
    import detect
    with detect.pool(1) as run_:                                                 # its own process: the detector is noisy
        found = run_.submit(detect._faces, pictures).result()
    return [None if f is None else f[0][:468, :2] * [im.shape[1], im.shape[0]] for f, im in zip(found, pictures)]


PARTS = dict(brows=flow.BROW, lids=flow.LIDS, mouth=flow.LIPS, jaw=[172, 136, 150, 149, 176, 148, 152, 377, 400, 378, 379, 365, 397])


# ---------- pictures before and after ----------
class Memory:
    """keeps the last picture of every view, so that a change can be seen: photo, before, now"""

    def __init__(s, P):
        """build = a short name for the present state of page, skin and head"""
        s.P = P
        parts = [P.p('page', 'data', 'pack.json'), P.p('work', 'tex', 'face_albedo.png'), P.p('work', 'head.npz')]
        s.build = hashlib.sha1(''.join(f'{os.path.getmtime(f)}' for f in parts if os.path.exists(f)).encode()).hexdigest()[:10]
        s.file = P.w('shots', 'list.json')
        s.list = json.load(open(s.file)) if os.path.exists(s.file) else {}

    def box(s, key, fresh):
        """the crop to draw: the one of the last picture, so that a chin that has moved is seen to move. The fresh one is laid round the
        place on the present head; it is taken when there is no last picture, or when the place has gone far away"""
        last = s.list.get(key)
        last = np.array(last['box'], float) if isinstance(last, dict) else None
        x = np.array(fresh, float)
        near = last is not None and .8 < last[2] / x[2] < 1.25 and (abs(last[:2] + last[2:] / 2 - x[:2] - x[2:] / 2) < .25 * x[2:]).all()
        return tuple((last if near else x).tolist())

    def swap(s, key, im, box):
        """stores the new picture and its crop; returns the one of the build before, or None when that showed another crop"""
        now, old = s.P.w('shots', key + '.jpg'), s.P.w('shots', key + '.before.jpg')
        last = s.list.get(key)
        if not isinstance(last, dict) or not np.allclose(last['box'], box):
            if os.path.exists(old):
                os.remove(old)
        elif last['build'] != s.build and os.path.exists(now):
            os.replace(now, old)
        s.list[key] = dict(build=s.build, box=list(box))
        cv2.imwrite(now, im, [1, 92])
        write_json(s.file, s.list)
        before = cv2.imread(old) if os.path.exists(old) else None
        return before if before is not None and before.shape == im.shape else None


# ---------- the sheets ----------
def shows(P, H, V, name):
    """test whether a camera sees a place: inside the frame and turned towards the camera"""
    X = middle_of(P, H, V, name)[0]
    n = X - [0, np.clip(X[1], -8, 5), 0]                                          # outward from the middle axis of the head

    def test(c):
        """true when this camera sees the place"""
        x, y, d = project(X[None], c)[0]
        e, m = -c['R'].T @ c['t'] - X, 1.2 * c['f'] / d
        return m < x < c['w'] - m and m < y < c['h'] - m and n @ e > .35 * np.linalg.norm(n) * np.linalg.norm(e)
    return test


def choose(P, cams, wanted, use=('skin', 'shape', 'outline', 'hair'), only_held=False, sees=None):
    """one calm frame for every wanted direction (yaw, pitch); a frame that no step has used comes first when it is nearly as good"""
    rows = [f for f in P.index()['frames'] if f['mood'] is None and set(use) & set(f['use']) and cams.get(f['clip'], f['idx']) is not None]
    if only_held:
        rows = [f for f in rows if f['hold']]
    if sees:
        rows = [f for f in rows if sees(cams.get(f['clip'], f['idx']))]
    out = []
    for yaw, pitch in wanted:
        cost = [np.hypot(*np.subtract(yaw_pitch(cams.get(f['clip'], f['idx'])), (yaw, pitch))) - 8 * f['hold'] - 6 * min(f['sharp'],
                                                                                                                         1) for f in rows]
        if rows and min(cost) < 28:
            f = rows[int(np.argmin(cost))]
            if (f['clip'], f['idx']) not in [(v.clip, v.idx) for v in out]:
                out.append(View(P, f['clip'], f['idx'], cams.get(f['clip'], f['idx']), f['hold']))
    return out


def overlay(P, H, V, v, box, w, h):
    """photo with lifted shadows and the edges of the head"""
    z = w / box[2]
    return draw(bright(v.cut(box, w, h)), lines(P, H, V, v.cam), np.array(box[:2]), z, (90, 255, 90), 1 + (h > 700))


def show_face(P, H, D, S):
    """likeness small, then shape and skin large; numbers of tone and grain"""
    V = H['V'].astype(float)
    views = choose(P, P.cams(), ((0, 0), (42, 0), (-42, 0), (80, 0), (-80, 0)))
    small, large, tones, grains = [], [], [], []
    for k, v in enumerate(views):
        box = head_box(V, v.cam)
        sh = level(D, v, box, light_of(P, H, v), H, mood='neutral', view='skin', hair=True)
        w = wide(box, 900)
        page, photo = D.draw(v.cam, box, w, 900), v.cut(box, w, 900)
        small += [fit(photo, 360), fit(page, 360)]
        clay = D.clay(v.cam, box, w, 900)
        names = ('photo ' + v.clip + ' ' + str(v.idx), D.name, 'clay', 'outline over photo')
        large.append([tag(i, t) for i, t in zip((photo, page, clay, overlay(P, H, V, v, box, w, 900)), names)])
        tones.append(tone(P, H, V, v, D, box))
        if k < 3:
            grains.append(grain(P, H, V, v, D))
        print(f'      view {k + 1}: {v.title()}')
    if not views:
        P.warn('no calm frame with a camera: nothing to compare')
        return
    P.sheet('compare_face', [small] + large[:1], 2000)
    if large[1:]:
        P.sheet('compare_sides', [large[k][:4] for k in range(1, len(large))], 1500)
    S['tone'] = merge(tones)
    g = [[x for x in c if x is not None] for c in zip(*[r for r in grains if r])]
    S['grain'] = [round(float(np.median(c)), 2) if c else None for c in g]
    tell_tone(P, S['tone'])
    if any(x is not None for x in S['grain']):
        print('      fine structure of the skin, page / photo: ' + ', '.join(f'{lo}-{hi} mm {x:.2f}' for (lo, hi),
                                                                             x in zip(BANDS, S['grain']) if x is not None)
              + '   (good .7 to 1.3; the finest band of a photo also holds camera noise)')


def merge(rows):
    """median of the tone numbers of several views"""
    names = sorted({n for r in rows for n in r})
    return {n: [round(float(np.median([r[n][k] for r in rows if n in r])), 3) for k in (0, 1)] for n in names}


def tell_tone(P, t):
    """prints the regions that differ from the photo"""
    dark = lambda n: n.startswith(('brow', 'iris', 'hair', 'white', 'lips'))
    off = {n: x for n, x in t.items() if abs(x[0]) > (LIMIT['dark'] if dark(n) else LIMIT['tone'])}
    fine = [n for n in t if n not in off and not n.startswith('cheek')]
    print('      tone against the cheek, page to photo: '
          + (', '.join(f'{n} {x[0]:+.0%}' for n, x in sorted(off.items(), key=lambda a: -abs(a[1][0]))) or 'every region fits'))
    if off:
        print('      inside the limits: ' + (', '.join(fine) or 'none'))
    red = {n: x[1] for n, x in t.items() if abs(x[1]) > .12 and not dark(n)}
    if red:
        print('      more (+) or less (-) red than in the photo: ' + ', '.join(f'{n} {x:+.0%}' for n, x in red.items()))


def show_eyes(P, H, D, S):
    """both eyes, one eye and the mouth, 760 pixels wide"""
    V = H['V'].astype(float)
    rows = []
    for v in choose(P, P.cams(), ((0, 0), (35, 0), (-35, 0)))[:3]:
        level(D, v, head_box(V, v.cam), light_of(P, H, v), H, mood='neutral', view='skin', hair=True)
        row = []
        for name, tall in (('eyes', .36), ('mouth', .5)):
            box = place_box(P, H, V, v.cam, name, tall=tall)
            h = round(760 * tall)
            row += [np.vstack([tag(v.cut(box, 760, h), f'photo {v.clip} {v.idx}'), tag(D.draw(v.cam, box, 760, h), D.name)])]
        rows.append([row[0], fit(row[1], row[0].shape[0])])
    if rows:
        P.sheet('compare_eyes', rows, 1700)


def show_hair(P, H, D, S):
    """hair from all sides that were filmed"""
    V = H['V'].astype(float)
    views = choose(P, P.cams(), ((0, 25), (0, 50), (60, 10), (-60, 10), (110, 5), (-110, 5), (150, 5), (-150, 5), (180, 10)),
                   ('hair', 'body', 'shape'))
    tiles, hair = [], []
    for v in views[:8]:
        box = head_box(V, v.cam)
        level(D, v, box, light_of(P, H, v), H, mood='neutral', view='skin', hair=True)
        w = wide(box, 560)
        tiles.append(np.hstack([tag(v.cut(box, w, 560), f'photo {v.clip} {v.idx}'), tag(D.draw(v.cam, box, w, 560), D.name)]))
        t = tone(P, H, V, v, D, box).get('hair')
        if t:
            hair.append(t)
    if not tiles:
        return
    P.sheet('compare_hair', [tiles[k:k + 2] for k in range(0, len(tiles), 2)], 1700)
    if hair:
        S['hair'] = [round(float(np.median([h[k] for h in hair])), 3) for k in (0, 1)]
        print(f"      hair against the cheek: page {S['hair'][0]:+.0%} light, {S['hair'][1]:+.0%} red compared with the photo "
              '(only where both show hair)')
    seen = [abs(v.yaw) for v in views]
    if seen and max(seen) < 100:
        print('      the back of the head was not filmed, so nothing here can prove it')


def show_held(P, H, D, S):
    """frames that no step has used: the only honest test of the shape"""
    V, cams = H['V'].astype(float), P.cams()
    held = [f for f in P.index()['frames'] if f['hold'] and cams.get(f['clip'], f['idx']) is not None]
    if not held:
        P.warn('no frame was kept apart: likeness is not proven by any number')
        return
    rows = []
    for f in held:
        g = outline.gaps(P, V, cams.get(f['clip'], f['idx']), f['clip'], f['idx'], ('cheek', 'jaw', 'chin', 'neck'))
        if g['used']:
            rows.append(g)
    S['outline'] = outline.table(rows) if rows else {}
    for k, v in S['outline'].items():
        gap = np.concatenate([(g['cm'] - outline.camera_share(g))[g['zone'] == outline.ZONES.index(k)] for g in rows])
        v['most'] = round(float(np.percentile(abs(gap), 85)), 3)                 # a fault of one spot hides in the median, not here
    text = ', '.join(f"{k} {v['median']:.2f} ({v['off']:+.2f}), most {v['most']:.2f}" for k, v in S['outline'].items())
    print(f'      outline in {len(rows)} of {len(held)} unseen frames, gap in cm, median (+ = photo is wider) and what 85 % stay below:')
    print('      ' + (text or 'not measurable, no matte'))
    far = [k for k, v in S['outline'].items() if k != 'neck' and (v['median'] > LIMIT['outline'] or v['most'] > LIMIT['spot'])]
    if far:
        P.warn(f"the outline is off at: {', '.join(far)}. Look at the clay and the green line (compare --place chin), "
               'then references/shape.md')
    tiles = []
    for v in choose(P, cams, ((0, 0), (30, 0), (-30, 0), (65, 0), (-65, 0), (0, 25), (0, -25)), only_held=True)[:6]:
        box = head_box(V, v.cam)
        level(D, v, box, light_of(P, H, v), H, mood='neutral', view='skin', hair=True)
        w = wide(box, 520)
        tiles.append(np.hstack([tag(v.cut(box, w, 520), f'photo {v.clip} {v.idx}'), tag(D.draw(v.cam, box, w, 520), D.name),
                                overlay(P, H, V, v, box, w, 520)]))
    P.sheet('compare_held', [tiles[k:k + 2] for k in range(0, len(tiles), 2)], 2000)


def mood_views(P, H, D):
    """frame, calm frame and camera of every mood that was filmed and that the page has"""
    M = P.index()['moods']
    out = {}
    for name in D.info['moods']:
        f = M.get(name)
        if name == 'neutral' or not f:
            continue
        D.put(mood=name)
        V = H['V'].astype(float) + mood_shape(P, name)
        cam = camera_of(P, f['clip'], f['idx'], V)
        if cam is not None:
            out[name] = View(P, f['clip'], f['idx'], cam), f.get('calm'), V
    return out


def mood_shape(P, name):
    """offsets of one mood, zero when there is none"""
    if not os.path.exists(P.p('work', 'moods.npz')):
        return 0.
    M = np.load(P.w('moods.npz'))
    names = [str(n) for n in M['names']]
    return M['D'][names.index(name)] if name in names else 0.


def show_moods(P, H, D, S):
    """every filmed mood beside the page; the numbers compare how far the face moves from calm, because the detector sees a drawn face
    differently"""
    found = mood_views(P, H, D)
    if not found:
        print('      no mood frame to compare (all moods are recipes, or the step moods has not run)')
        return
    pairs, pics, calm = [], [], {}
    for name, (v, rest, V) in found.items():
        box = head_box(V, v.cam)
        level(D, v, box, light_of(P, H, v), H, mood=name, view='skin', hair=True)
        w = wide(box, 1000)
        big = v.cut(box, w, 1000), D.draw(v.cam, box, w, 1000)
        pics += big
        if (v.clip, rest) not in calm and rest is not None:
            c = camera_of(P, v.clip, rest)
            if c is not None:
                r = View(P, v.clip, rest, c)
                b = head_box(H['V'], r.cam)
                level(D, r, b, light_of(P, H, r), H, mood='neutral')
                calm[v.clip, rest] = r, b, r.cut(b, wide(b, 1000), 1000), D.draw(r.cam, b, wide(b, 1000), 1000)
        pairs.append(np.hstack([tag(fit(big[0], 440), name), tag(fit(big[1], 440), D.name)]))
    D.put(mood='neutral')
    P.sheet('compare_moods', [pairs[k:k + 3] for k in range(0, len(pairs), 3)], 2000)
    try:
        spots = points_on(P, pics + [q for c in calm.values() for q in c[2:]])
    except Exception as e:                                                       # the pictures are what matters here
        P.warn(f'the face detector did not run ({e}): no numbers for the moods')
        return
    base = {k: spots[len(pics) + 2 * n:len(pics) + 2 * n + 2] for n, k in enumerate(calm)}
    S['moods'] = {}
    for n, (name, (v, rest, V)) in enumerate(found.items()):
        a, b = spots[2 * n:2 * n + 2]
        c = base.get((v.clip, rest), (None, None))
        if any(x is None for x in (a, b, *c)):
            print(f'      {name}: no face found in the photo or in the drawn picture')
            continue
        now, box = v.cam, head_box(V, v.cam)
        cm = box[3] / 1000 * project(V[:9409].mean(0)[None], now)[0, 2] / now['f']
        r, rb = calm[v.clip, rest][:2]
        cm0 = rb[3] / 1000 * project(H['V'][:9409].mean(0)[None], r.cam)[0, 2] / r.cam['f']
        d = (b - a) * cm - (c[1] - c[0]) * cm0
        S['moods'][name] = {k: round(float(np.median(np.linalg.norm(d[i], axis=1))), 2) for k, i in PARTS.items()}
        print(f'      {name:10} change from calm, page against photo, cm: ' + ', '.join(f'{k} {x:.2f}' for k,
                                                                                        x in S['moods'][name].items()))
    print('      good: under .12; it says nothing about depth, folds or colour')


def show_alone(P, H, D, o, mem):
    """a place that no clip shows, usually the back of the head: before, now and clay from three directions, in studio light"""
    P.warn('no clip shows this place: the picture shows only the page, there is no photo to compare it with')
    X, usual = middle_of(P, H, H['V'].astype(float), o.place)
    yaw = float(np.degrees(np.arctan2(X[0], X[2]))) if abs(X[0]) > 1.5 or X[2] < 0 else 0.
    side = -45 if yaw >= 0 else 45
    rows, w, h = [], 700, 700
    for name, a, pitch in (('level', yaw, 5), ('from above', yaw, 40), ('half', yaw + side, 10)):
        cam = flow.view(a, pitch, 80, np.round(X), (w, h), 1.25 * (o.cm or usual))
        now = D.draw(cam, (0, 0, w, h), w, h, mood='neutral', view='skin', hair=True, light='Studio', tone='AgX')
        key = '_'.join(str(x) for x in (o.place, 'alone', name.split()[-1], *np.round(X).astype(int), o.cm or ''))
        before = mem.swap(key, now, (0, 0, w, h))
        rows.append(([tag(before, 'before')] if before is not None else []) + [tag(now, f'now, {name}, no photo of this side'),
                                                                             tag(D.clay(cam, (0, 0, w, h), w, h), 'clay')])
    D.put(light='Camera', tone='Camera')
    P.sheet('compare_' + o.place, rows, 2000)


def show_one(P, H, D, S, o, mem):
    """one place or one mood: photo, before, now, clay"""
    mood = o.mood or 'neutral'
    V = H['V'].astype(float)
    if o.mood:
        if mood not in D.info['moods']:
            P.warn(f"the page has no mood \"{mood}\"; it has {' '.join(D.info['moods'])}")
            return
        V = V + mood_shape(P, mood)
    cams = P.cams()
    if o.clip and o.frame is not None:
        cam = camera_of(P, o.clip, o.frame, V)
        views = [View(P, o.clip, o.frame, cam)] if cam is not None else []
    elif o.mood:
        f = P.index()['moods'].get(mood)
        views = []
        for clip, idx in ([(f['clip'], f['idx'])] + ([tuple(f['side'])] if f.get('side') else [])) if f else []:
            cam = camera_of(P, clip, idx, V)
            views += [View(P, clip, idx, cam)] if cam is not None else []
    else:
        X = middle_of(P, H, V, o.place)[0]
        a = np.degrees(np.arctan2(X[0], max(X[2], .1) if abs(X[0]) < 6 else X[2]))
        a = float(np.clip(a, -150, 150)) if abs(X[0]) > 1.5 or X[2] < 0 else 0.
        around = ((a, 0), (a * .4, 0)) if abs(a) > 25 else ((a, 0), (a + 40, 0), (a - 40, 0))
        views = choose(P, cams, around, sees=shows(P, H, V, o.place))
    if not views and o.place and not o.clip:
        show_alone(P, H, D, o, mem)
        return
    if not views:
        P.warn('there is no frame with a camera for this; the page cannot be compared here')
        return
    rows = []
    for v in views[:3]:
        level(D, v, head_box(V, v.cam), light_of(P, H, v), H, mood=mood, view='skin', hair=True)
        spots = [(o.place, o.cm)] if o.place else [(None, None), ('eyes', None), ('mouth', None)]
        for name, cm in spots:
            tall = dict(eyes=.45, mouth=.6).get(name, .9)
            key = '_'.join(str(x) for x in (name or 'head', mood, v.clip, v.idx, cm or ''))
            box = mem.box(key, place_box(P, H, V, v.cam, name, cm, tall) if name else head_box(V, v.cam))
            w = 700 if name else wide(box, 900)
            h = round(w * tall) if name else 900
            now = D.draw(v.cam, box, w, h)
            before = mem.swap(key, now, box)
            clay = D.clay(v.cam, box, w, h)
            row = [tag(v.cut(box, w, h), f'photo {v.clip} {v.idx}')] + ([tag(before,
                                                                             'before')] if before is not None else []) + [tag(now, 'now')]
            rows.append(row + [tag(clay, 'clay'), tag(overlay(P, H, V, v, box, w, h), 'outline over photo')])
        t = tone(P, H, V, v, D, head_box(V, v.cam))
        near = {k: x for k, x in t.items() if o.place and k.startswith(o.place.split('_')[0])}
        print(f'      {v.title()}' + ''.join(f'; {k} against the cheek {x[0]:+.0%}' for k, x in near.items()))
        g = outline.gaps(P, V, v.lens, v.clip, v.idx, ('cheek', 'jaw', 'chin', 'neck'))
        if g['used']:
            q = outline.table([g])
            print('      outline of this frame, cm (+ = photo is wider): ' + ', '.join(f"{k} {x['off']:+.2f}" for k, x in q.items()))
    P.sheet('compare_' + (o.place or mood), rows[:6], 2000 if len(rows[0]) < 5 else 2400)
    if not any(len(r) == 5 for r in rows):
        print('      "before" appears here as soon as the page was built again after this picture')


def run(P, o):
    """draws the sheets and writes work/compare.json"""
    P.need('cams.npz', 'head.npz', 'frames.json')
    H = P.head()
    f = P.w('compare.json')
    S = json.load(open(f)) if os.path.exists(f) else {}
    mem = Memory(P)
    if S.get('stamp') != H['stamp'] or S.get('build') != mem.build:
        S = dict(stamp=H['stamp'], build=mem.build)
    with drawer(P, o.plain) as D:
        S['drawn_by'] = D.name
        if D.info.get('stamp') not in (None, H['stamp']):
            P.warn('the page was packed for another head shape than work/head.npz: run build, then compare again')
        if o.place or o.mood:
            show_one(P, H, D, S, o, mem)
        else:
            for what in [o.what] if o.what else WHAT:
                print(f'      -- {what}')
                dict(face=show_face, eyes=show_eyes, moods=show_moods, hair=show_hair, held=show_held)[what](P, H, D, S)
    if not o.plain:
        write_json(f, S)
    print('      look first at the small pictures (is it this person?), then at the clay, then at colour and detail; '
          'references/checking.md')
    if not (o.place or o.mood or o.what):
        print('NEXT  gate')
