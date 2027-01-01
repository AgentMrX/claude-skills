"""One project folder = one person. Every step reads and writes through this class, so paths and formats exist only here."""
import hashlib
import json
import os
import sys
import cv2
import numpy as np

# vertex ranges of the ICT head
FACE, HEAD, POCKET, SOCKET_L, SOCKET_R = slice(0, 9409), slice(9409, 11248), slice(11248, 13294), slice(13294, 13678), slice(13678, 14062)
GUMS, TEETH_UP, TEETH_LO = slice(14062, 17039), slice(17039, 19247), slice(19247, 21451)
EYE_L, EYE_R, STRIPS, LASHES = slice(21451, 23021), slice(23021, 24591), slice(24591, 25351), slice(25351, 26719)
NSKIN, NS = 11248, 14062                     # outer skin; skin + mouth pocket + eye sockets (one connected surface)
SEG = dict(bg=0, hair=1, body=2, face=3, cloth=4, other=5)
CACHE = os.environ.get('FACE3D_CACHE') or os.path.join(os.path.expanduser('~'), '.cache', 'face-3d')
ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'assets')


class Stop(SystemExit):
    """input is not good enough: what is wrong, what to film or do"""

    def __init__(s, what, ask=''):
        """what: the reason; ask: what the person can do about it"""
        text = f'STOP  {what}' + (f'\nASK   {ask}' if ask else '')
        super().__init__(text)
        s.code = 3
        print(text, file=sys.stderr)


# ---------- light and stored pictures ----------
KNEE = .6                                    # stored frames: linear light up to .6, soft shoulder above; exactly invertible


def srgb(x):
    """linear light 0-1 -> sRGB 0-1"""
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 1e-9), 1 / 2.4) - .055)


def unsrgb(x):
    """sRGB 0-1 -> linear light"""
    return np.where(x <= .04045, x / 12.92, ((np.maximum(x, 0) + .055) / 1.055) ** 2.4)


def shoulder(x):
    """linear light 0-infinity -> 0-1 with a soft end"""
    return np.where(x <= KNEE, x, KNEE + (1 - KNEE) * (1 - np.exp(-(np.maximum(x, KNEE) - KNEE) / (1 - KNEE))))


def unshoulder(y):
    """undoes shoulder"""
    y = np.minimum(y, .9985)
    return np.where(y <= KNEE, y, KNEE - (1 - KNEE) * np.log(np.maximum(1 - (np.maximum(y, KNEE) - KNEE) / (1 - KNEE), 1e-6)))


_BYTES = unsrgb(np.arange(256) / 255.)
_LUT = dict(sdr=_BYTES.astype(np.float32), hdr=unshoulder(_BYTES).astype(np.float32))


class Project:
    """paths, frames and results of one person"""

    def __init__(s, d):
        """opens the project in folder d"""
        s.dir = os.path.abspath(d)
        with open(s.p('project.json'), encoding='utf-8') as f:
            s.j = json.load(f)

    def p(s, *a):
        """path below the project folder"""
        return os.path.join(s.dir, *a)

    def w(s, *a):
        """path below work/, its folder is made"""
        f = s.p('work', *a)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        return f

    def save(s):
        """write project.json"""
        write_json(s.p('project.json'), s.j)

    def tune(s, step, key, default):
        """a value the person or Claude changed for this project, else the default"""
        return s.j.get('tune', {}).get(step, {}).get(key, default)

    def warn(s, text):
        """something is weaker than it should be, but the step goes on"""
        print('WARN ', text)

    # ---- frames
    def index(s):
        """frames.json"""
        with open(s.w('frames.json')) as f:
            return json.load(f)

    def frames(s, use, hold=False):
        """chosen frames for one use; hold=True gives those no fit may see"""
        return [f for f in s.index()['frames'] if use in f['use'] and f['hold'] == hold]

    def frame(s, clip, i, scale=1.):
        """a chosen frame, BGR"""
        im = cv2.imread(s.w('full', clip, f'{i:05d}.jpg'))
        return im if im is None or scale == 1 else cv2.resize(im, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

    def linear(s, bgr, clip):
        """stored picture -> RGB, linear light, 1 = white paper"""
        return _LUT['hdr' if s.j['clips'][clip]['transfer'] in ('hlg', 'pq') else 'sdr'][bgr][..., ::-1]

    def mask(s, clip, i):
        """person matte 0-255"""
        return cv2.imread(s.w('mask', clip, f'{i:05d}.png'), 0)

    def seg(s, clip, i):
        """class picture, see SEG"""
        return cv2.imread(s.w('seg', clip, f'{i:05d}.png'), 0)

    def track(s, clip):
        """landmarks and scores of every frame of a clip"""
        z = np.load(s.w('trk', clip + '.npz'))
        return {k: z[k] for k in z.files}

    # ---- results
    def cams(s):
        """solved cameras"""
        return Cams(s.w('cams.npz'))

    def first_cams(s):
        """cameras as `cameras` solved them, in the frame of points.npz (the step `head` moves cams.npz to its head and keeps these)"""
        note = s.w('cams_in.json')
        if os.path.exists(note):
            with open(note, encoding='utf-8') as f, open(s.w('cams.npz'), 'rb') as g:
                if json.load(f)['out'] == hashlib.sha1(g.read()).hexdigest():
                    return Cams(s.w('cams_in.npz'))
        return s.cams()

    def head(s):
        """the head of this person"""
        z = np.load(s.w('head.npz'), allow_pickle=False)
        return {k: (str(z[k]) if z[k].dtype.kind == 'U' and z[k].ndim == 0 else z[k]) for k in z.files}

    def ict(s):
        """the generic head with its shapes"""
        z = np.load(os.path.join(CACHE, 'ict.npz'))
        return {k: z[k] for k in z.files}

    def look(s):
        """what the page needs to know about colours: every step writes its own small file"""
        o = {}
        for f in sorted(os.listdir(s.w('look')) if os.path.isdir(s.p('work', 'look')) else []):
            with open(s.w('look', f)) as g:
                o.update(json.load(g))
        return o

    def set_look(s, step, **d):
        """write the look file of one step"""
        write_json(s.w('look', step + '.json'), d)

    def guess(s, step, text):
        """name everything that is invented instead of measured; the page and the report show the list"""
        f = s.w('guesses.json')
        d = {}
        if os.path.exists(f):
            with open(f) as g:
                d = json.load(g)
        if text in d.setdefault(step, []):
            return                                            # said before in this run, for the other eye for example
        d[step].append(text)
        write_json(f, d)
        print('GUESS', text)

    def renew(s, step, *starts):
        """take back the guesses that begin with these words, because this part of the step is made again"""
        f = s.w('guesses.json')
        if os.path.exists(f):
            with open(f) as g:
                d = json.load(g)
            left = [t for t in d.pop(step, []) if not t.startswith(starts)]
            write_json(f, {**d, step: left} if left else d)

    def need(s, *files):
        """stop when a file of an earlier step is missing"""
        for f in files:
            if not os.path.exists(s.w(f)):
                raise Stop(f'work/{f} is missing: run the step that makes it first (face3d.py status)')

    def same_head(s, *files):
        """stop when a file was made for another head"""
        st = s.head()['stamp']
        for f in files:
            if str(np.load(s.w(f))['stamp']) != st:
                raise Stop(f'work/{f} was made for another head shape: run its step again')

    def sheet(s, name, rows, width=1800):
        """rows of pictures -> work/sheets/<name>.jpg, the picture Claude looks at"""
        rows = [np.hstack([fit(i, r[0].shape[0]) for i in r]) for r in rows]
        w = max(r.shape[1] for r in rows)
        rows = [cv2.copyMakeBorder(r, 0, 6, 0, w - r.shape[1], cv2.BORDER_CONSTANT, value=(30, 30, 30)) for r in rows]
        k = min(1, width / w)
        f = s.w('sheets', name + '.jpg')
        cv2.imwrite(f, cv2.resize(np.vstack(rows), None, fx=k, fy=k, interpolation=cv2.INTER_AREA), [1, 90])
        print('LOOK ', f)
        return f


class Cams:
    """work/cams.npz. One row per solved frame; pose of the head in the camera of that frame"""
    KEYS = ('clip', 'idx', 'R', 't', 'f', 'k1', 'cx', 'cy', 'w', 'h', 'err', 'hold')

    def __init__(s, file=None, **a):
        """from a file, or from the arrays themselves"""
        z = np.load(file) if file else a
        s.a = {k: np.asarray(z[k]) for k in s.KEYS}
        s.at = {(str(c), int(i)): n for n, (c, i) in enumerate(zip(s.a['clip'], s.a['idx']))}

    def __len__(s):
        """number of solved frames"""
        return len(s.a['idx'])

    def get(s, clip, i):
        """camera of one frame, or None"""
        n = s.at.get((clip, int(i)))
        return None if n is None else s.row(n)

    def row(s, n):
        """camera number n as a dict"""
        numbers = {k: float(s.a[k][n]) for k in ('f', 'k1', 'cx', 'cy')}
        return dict(R=s.a['R'][n].astype(float), t=s.a['t'][n].astype(float), **numbers, w=int(s.a['w'][n]), h=int(s.a['h'][n]),
                    clip=str(s.a['clip'][n]), idx=int(s.a['idx'][n]))

    def save(s, file):
        """write cams.npz"""
        np.savez(file, **s.a)

    @staticmethod
    def pack(rows, err, hold):
        """list of camera dicts -> Cams"""
        a = {k: np.array([r[k] for r in rows]) for k in Cams.KEYS[:-2]}
        a['clip'] = a['clip'].astype('U16')
        a['idx'] = a['idx'].astype(np.int32)
        return Cams(**a, err=np.asarray(err, np.float32), hold=np.asarray(hold, bool))


def yaw_pitch(c):
    """where the camera stands: yaw + = person's left, pitch + = above"""
    C = -c['R'].T @ c['t'] - [0, 0, 2]
    return float(np.degrees(np.arctan2(C[0], C[2]))), float(np.degrees(np.arctan2(C[1], np.hypot(C[0], C[2]))))


def stamp(V):
    """short name of a head shape: hash of its vertices"""
    return hashlib.sha1(np.round(np.asarray(V, float), 5).astype('<f4').tobytes()).hexdigest()[:12]


def write_json(f, o):
    """write next to the file, then swap, so that a file is never half written"""
    t = f'{f}.{os.getpid()}.tmp'
    with open(t, 'w', encoding='utf-8') as out:
        json.dump(o, out, indent=1)
    os.replace(t, f)


def fit(im, h):
    """picture scaled to a height"""
    return im if im.shape[0] == h else cv2.resize(im, (max(1, round(im.shape[1] * h / im.shape[0])), h), interpolation=cv2.INTER_AREA)
