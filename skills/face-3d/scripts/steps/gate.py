"""Step gate: the list a machine can check. A hard line that fails means: do not show this head yet (exit 3). A soft line is a WARN.
It proves that nothing is broken. It does not prove the likeness: that needs eyes, see references/checking.md"""
import itertools
import json
import os
import re
import tempfile

import cv2
import numpy as np
from scipy.spatial import cKDTree

import flow
from browser import Browser, chrome, serve
from compare import LIMIT, tag
from core import normals, project, raster
from project import ASSETS, NSKIN, Stop, write_json

NEEDS = ['head.npz', 'moods.npz', 'hair.npz', '../page/data/pack.json', 'compare.json']
MAKES = ['gate.json']
HEAD = True
SHUT = .03                                                                       # cm of eyeball that may be seen between shut lids
INSIDE = -.03                                                                    # cm a lid or lip may be inside an eye or a tooth
PRESS = -.15                                                                     # cm a moving cheek may press into the glasses
FOLD = .10                                                                       # cm2 of skin that may be seen from its inner side
BOUND = ('moods.npz', 'hair.npz', 'light.npz')                                   # files that belong to one head shape


def args(p):
    """options of the step"""
    p.add_argument('--quick', action='store_true', help='without pairs of sliders')


class List:
    """collects the lines of the report"""

    def __init__(s):
        """starts empty"""
        s.rows = []

    def add(s, ok, name, text='', hard=True):
        """one line: ok, what was tested, what was found; hard = must hold"""
        s.rows.append(dict(ok=bool(ok), hard=hard, name=name, text=text))
        print(f"      {'ok  ' if ok else 'FAIL' if hard else 'weak'} {name}" + (f': {text}' if text else ''))
        return ok

    def bad(s, hard=True):
        """lines that failed"""
        return [r for r in s.rows if not r['ok'] and r['hard'] == hard]


def worst(a, unit):
    """the four largest of (value, name) as words"""
    a = sorted(a, key=lambda x: -abs(x[0]))
    return '; '.join(f'{n} {v:.2f} {unit}' for v, n in a[:4]) + (f' and {len(a) - 4} more' if len(a) > 4 else '')


def sliders():
    """the sliders of the page"""
    return json.load(open(os.path.join(ASSETS, 'sliders.json')))['sliders']


# ---------- files ----------
def one_head(P, L):
    """every part was made for the same head shape"""
    want = P.head()['stamp']
    got = {f: str(np.load(P.w(f))['stamp']) for f in BOUND if os.path.exists(P.p('work', f))}
    for f in ('skin.json', 'eyes.json', 'compare.json'):
        if os.path.exists(P.p('work', f)):
            got[f] = json.load(open(P.w(f))).get('stamp', want)
    J = json.load(open(P.p('page', 'data', 'pack.json')))
    got['page'] = J.get('stamp')
    old = [f for f, s in got.items() if s != want]
    L.add(not old, 'one head shape in every part', 'made for another head: ' + ', '.join(old) + '. Run build' if old else want)
    return J


def hair_seat(P, L):
    """share of hair points below the skin, and strands that stand alone"""
    H, h, A = P.head(), np.load(P.w('hair.npz')), flow.anatomy(P)
    V = H['V'].astype(float)
    N = normals(V, A.outer)[:NSKIN]
    use = np.flatnonzero(h['group'] == 0)
    if len(use) < 50:
        L.add(True, 'hair sits on the head', 'no scalp hair')
        return
    i = use[:: max(1, len(use) // 20000)]
    X = h['P'][i, 3:].reshape(-1, 3).astype(float)
    d, k = cKDTree(V[:NSKIN]).query(X, workers=4)
    deep = ((X - V[k]) * N[k]).sum(1) < -.03
    ear = A.ear[:NSKIN][k]
    share = float(deep[~ear].mean())
    root = h['P'][i, 0].astype(float)
    off = np.median(abs(((root - V[cKDTree(V[:NSKIN]).query(root)[1]]) * N[cKDTree(V[:NSKIN]).query(root)[1]]).sum(1)))
    L.add(share < .01, 'hair lies on the skin, not in it',
          f'{share:.1%} of the hair is under the skin (limit 1 %), roots {off:.2f} cm from the surface')
    alone = int((cKDTree(root).query(root, k=4)[0][:, 3] > .8).sum())
    L.add(alone == 0, 'no lone strand', f'{alone} of {len(i)} tested strands have no neighbour within 8 mm' if alone else '', hard=False)


def folds(P, L):
    """skin that is seen from its inner side, in every mood and with every slider at both ends: there a fold has cut through itself.
    The number `turned` of the page also counts faces hidden in the folds of the lids, so it is not used here"""
    H, Z, A = P.head(), np.load(P.w('moods.npz')), flow.anatomy(P)
    V = H['V'].astype(float)
    ex = {str(n): d for n, d in zip(Z['ex_names'], Z['ex'])}
    states = [(str(n), 1, d) for n, d in zip(Z['names'], Z['D'])]
    for s in sliders():
        for v, part in ((s['max'], s['pos']), (s['min'], s['neg'])):
            named = [(n, k) for n in ex for k in part if n in (k, k + '_L', k + '_R')]
            if v and named:
                states.append((f"{s['id']} {v:g}", abs(v), sum(part[k] * ex[n].astype(float) for n, k in named)))
    cams = [flow.view(y, p, centre=(0, -.5, 6), size=(520, 520), cm=20.8) for y, p in ((0, 0), (50, 0), (-50, 0), (0, -30))]

    names = np.sort(A.vis, 1) @ [1, 1 << 20, 1 << 40]                            # the mouth lining is drawn too, but only outer skin counts
    outer = np.isin(names, np.sort(A.outer, 1) @ [1, 1 << 20, 1 << 40])

    def seen(X):
        """largest area in cm2, over four directions, of outer skin that looks away from the camera and yet is in front"""
        most = 0
        for c in cams:
            p = project(X, c)
            ids = raster(p, A.vis, c['w'], c['h'])[0]
            a, b, d = p[A.vis].transpose(1, 0, 2)[..., :2]
            back = (b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0]) > 0
            most = max(most, (back & outer)[ids[ids >= 0]].sum() * .04 ** 2)
        return most

    calm = seen(V)
    bad = [(a, n) for n, f, d in states if (a := seen(V + f * d) - calm) > FOLD]
    L.add(not bad, 'no mood or slider folds the skin through itself', worst(bad, 'cm2') if bad else f'{len(states)} states from 4 sides')


# ---------- the running page ----------
def starts(P, L, J):
    """the page opens on a desktop and on a phone, says no error and asks nobody on the internet"""
    shots = []
    for size, phone in (((1280, 800), False), ((390, 844), True)):
        with serve(P.p('page')) as url, Browser(size, phone) as b:
            name = 'the page starts on a ' + ('phone' if phone else 'desktop')
            try:
                took = b.open(url)
                b.ev('new Promise(r => setTimeout(r, 1200))')
            except RuntimeError as e:
                L.add(False, name, str(e).splitlines()[0])
                continue
            f = P.w('sheets', f'_gate{len(shots)}.png')
            b.shot(f)
            shots.append(cv2.imread(f))
            os.remove(f)
            L.add(not b.errors, name, '; '.join(b.errors)[:300] if b.errors else f'{took} s')
            L.add(not b.requests, 'no request to the internet', ', '.join(b.requests[:3]))
    named = J.get('meta', {}).get('guesses', {})
    f = P.p('work', 'guesses.json')
    want = json.load(open(f)) if os.path.exists(f) else {}
    lost = [t for s, ts in want.items() if isinstance(ts, list) for t in ts if t not in json.dumps(named, ensure_ascii=False)]
    L.add(not lost, 'the page names everything that is guessed',
          f'{len(lost)} missing, pack again: {lost[0]}' if lost else f'{sum(len(t) for t in want.values() if isinstance(t, list))} guesses')
    return shots


def eyeball(b):
    """height in cm of the eyeball that can be seen, left and right. The page draws the eyes once black and once bright: only the
    eyeball differs between the two pictures. The page's own number `open` looks at the lid edges and is wrong behind lashes and folds"""
    f = os.path.join(tempfile.gettempdir(), f'face3d_gate_{os.getpid()}.png')
    most = dict(L=0., R=0.)
    for pitch in (0, -25):
        b.ev(f'face3d.test.camera({{yaw: 0, pitch: {pitch}, dist: 60, fov: 11, target: [0, 3.4, 8]}})')
        pair = []
        for white, iris in ((0, 0), (1.5, 2.5)):
            b.ev(f'face3d.test.set({{set: {{white: {white}, iris: {iris}, glint: 0}}}})')
            b.picture(f, 900, 450)
            pair.append(cv2.imread(f).astype(np.float32).max(2))
        seen = pair[1] - pair[0] > 24
        cm = 450 / (2 * 60 * np.tan(np.radians(5.5)))                           # pixels per cm
        for side, part in (('R', seen[:, :450]), ('L', seen[:, 450:])):
            column = np.sort(part.sum(0))[::-1]
            most[side] = max(most[side], column[int(.12 * cm)] / cm)            # a gap shorter than 1.2 mm is a stray pixel
    os.remove(f)
    b.ev('face3d.test.set({set: {white: 1, iris: 1, glint: 1}})')
    return most


def movement(P, L, b, quick):
    """lids, teeth and glasses in every mood, with shut eyes and with the sliders at both ends"""

    def put(**s):
        """sets the state of the page"""
        b.ev(f'face3d.test.set({json.dumps(s)})')

    def gap():
        """the distances the page measures itself"""
        return b.ev('face3d.test.minGap()')

    info = b.ev('face3d.test.info()')
    glasses = [k for k in info['wear'] if 'glass' in k]
    bare = {k: False for k in info['wear']}
    put(mood='neutral', blink=0, wear=bare, set=dict(grain=0))
    calm = eyeball(b)
    open_, inside, press, pics = [], [], [], []

    def test(name, shut):
        """measures one state of the face"""
        g = gap()
        inside.extend((g[k], f'{k}, {name}') for k in ('lids', 'teeth') if g[k] < INSIDE)
        if g['glasses'] < PRESS:
            press.append((g['glasses'], name))
        if shut and (most := max(eyeball(b).values())) > SHUT:
            open_.append((most, name))

    for m in info['moods']:
        row = []
        for x in (0, 1):
            put(mood=m, strength=1, blink=x, wear={**bare, **{k: not x for k in glasses}})
            test(m + (' with shut eyes' if x else ''), x == 1)
            b.ev('face3d.test.camera({yaw: 0, pitch: 0, dist: 60, fov: 11, target: [0, 3.2, 6]})')
            f = P.w('sheets', '_gate.png')
            b.picture(f, 420, 210)
            row.append(cv2.imread(f))
            os.remove(f)
        pics.append(np.vstack([tag(row[0], m), row[1]]))
    ends = [(s['id'], v) for s in info['sliders'] for v in (s['min'], s['max']) if v]
    for name, v in ends:
        put(mood='neutral', blink=0, sliders={name: v}, wear={**bare, **{k: True for k in glasses}})
        test(f'{name} {v:g}', False)
    eye = [s['id'] for s in sliders() if s['group'] in ('eyes', 'brows')]
    pairs = [(p, q) for p, q in itertools.combinations([e for e in ends if e[0] in eye], 2) if p[0] != q[0]]
    for p, q in [] if quick else pairs:
        put(mood='neutral', blink=1, sliders=dict([p, q]), wear=bare)
        test(f'{p[0]} {p[1]:g} with {q[0]} {q[1]:g}, shut eyes', True)
    put(mood='neutral', blink=0)
    text = f"{len(info['moods'])} moods" + ('' if quick else f', {len(pairs)} pairs of sliders')
    L.add(not open_, 'shut eyes are shut, in every mood and with the eye sliders', worst(open_, 'cm') if open_ else text)
    L.add(not inside, 'no lid in the eye, no lip in the teeth', worst(inside, 'cm') if inside else '')
    if glasses:
        L.add(not press, 'no cheek or nose in the glasses', worst(press, 'cm') if press else '')
    L.add(min(calm.values()) > .25, 'the calm eyes are open', f"left {calm['L']:.2f} cm, right {calm['R']:.2f} cm", hard=False)
    return [pics[k:k + 4] for k in range(0, len(pics), 4)]


def one_file(P, L):
    """deliver/head.html, when it is there: the same head, no outside address"""
    f = P.p('deliver', 'head.html')
    if not os.path.exists(f):
        return
    fresh = os.path.getmtime(f) >= os.path.getmtime(P.p('page', 'data', 'pack.json'))
    L.add(fresh, 'deliver/head.html is as new as the page', '' if fresh else 'run deliver again', hard=False)
    with Browser((1000, 800)) as b:
        try:
            b.open(f)
            text = '; '.join(b.errors)[:300] or ', '.join(b.requests[:3])
        except RuntimeError as e:
            text = str(e).splitlines()[0]
        L.add(not text, 'the single file opens alone, without the internet', text)


# ---------- likeness, as far as numbers go ----------
def likeness(P, L):
    """outline and colour in frames that no step has used"""
    S = json.load(open(P.w('compare.json')))
    out = {k: (v['median'], v.get('most', 0)) for k, v in S.get('outline', {}).items() if k != 'neck'}
    if out:
        text = ', '.join(f'{k} {a:.2f}, at most {b:.2f}' for k, (a, b) in out.items()) + ' cm'
        most = max(max(a / LIMIT['outline'], b / LIMIT['spot']) for a, b in out.values())
        L.add(most < 2, 'outline in unseen frames is near', text)
        L.add(most < 1, f"outline in unseen frames within {LIMIT['outline']} cm, single spots {LIMIT['spot']} cm", text, hard=False)
    else:
        L.add(False, 'outline in unseen frames', 'not measured: run compare without --place', hard=False)
    kept, cams = {}, P.cams()
    for q in P.index()['frames']:
        if q['hold']:
            kept.setdefault(q['clip'], []).append(cams.get(q['clip'], q['idx']) is not None)
    blind = [f'{c} ({len(got)} frames)' for c, got in kept.items() if not any(got)]
    if kept:
        L.add(not blind, 'unseen frames of every clip have a camera', 'none in ' + ', '.join(blind) + ': the numbers for unseen frames '
              'say nothing about it' if blind else '', hard=False)
    f = P.p('work', 'skin.json')
    skin = json.load(open(f)) if os.path.exists(f) else {}
    rows = skin.get('tone', [])
    if rows:
        off = float(np.median(np.abs(rows).max(1)))
        text = f'{off:.0%} off at most in one channel, middle of {len(rows)} frames the skin has not used'
        text += f" ({skin.get('held', 0)} of them no step)"
        text += ''.join(f'; clip {c} has other light and is not judged ({x:.0%})' for c, x in skin.get('other', {}).items())
        L.add(off < .20, 'skin colour in unseen frames is near', text)
        L.add(off < LIMIT['tone'], f"skin colour in unseen frames within {LIMIT['tone']:.0%}", f'{off:.0%}', hard=False)
    far = [f'{n} {x[0]:+.0%}' for n, x in S.get('tone', {}).items() if abs(x[0]) > .25 and not re.match('brow|iris|white|hair|lips', n)]
    text = ', '.join(far) + ' (compare --plain tells whether map or page is the cause)' if far else ''
    if not S.get('tone'):
        text = 'not measured: run compare without --place'
    L.add(not text, 'light on the face like in the photo', text, hard=False)
    if not rows:
        L.add(False, 'skin colour in unseen frames', 'not measured: every frame was needed for the skin, or skin has not run', hard=False)
    f = P.p('notes.md')
    left = len(re.findall(r'^\s*[-*] \[ \]', open(f, encoding='utf-8').read(), re.M)) if os.path.exists(f) else 0
    L.add(left == 0, 'every remark of the person is closed', f'{left} open in notes.md' if left else '', hard=False)


def report(P, L, shots, rows):
    """the list as a picture, with the start views and the lids of all moods"""
    h = 34 * len(L.rows) + 30
    im = np.full((h, 1700, 3), 30, np.uint8)
    for k, r in enumerate(L.rows):
        c = (120, 230, 120) if r['ok'] else (80, 80, 255) if r['hard'] else (80, 200, 255)
        text = f"{'ok' if r['ok'] else 'FAIL' if r['hard'] else 'weak'}   {r['name']}" + (f": {r['text']}" if r['text'] else '')
        cv2.putText(im, text.encode('ascii', 'replace').decode()[:150], (16, 34 * k + 34), 0, .62, c, 1, cv2.LINE_AA)
    P.sheet('gate', [[im]] + ([shots] if shots else []) + rows, 1700)


def run(P, o):
    """runs the list, writes work/gate.json and the sheet, stops when a hard line failed"""
    L, shots, rows = List(), [], []
    J = one_head(P, L)
    hair_seat(P, L)
    folds(P, L)
    if chrome():
        shots = starts(P, L, J)
        if len(shots) == 2:
            with serve(P.p('page')) as url, Browser((800, 800)) as b:
                b.open(url)
                rows = movement(P, L, b, o.quick)
            one_file(P, L)
    else:
        P.warn('no Chrome, Chromium or Edge: the page itself is not tested')
        L.add(False, 'the page was tested', 'install Chrome, or open the page by hand and look for errors', hard=False)
    likeness(P, L)
    report(P, L, shots, rows)
    write_json(P.w('gate.json'), dict(stamp=P.head()['stamp'], ok=not L.bad(), lines=L.rows))
    for r in L.bad(False):
        P.warn(f"not met: \"{r['name']}\". {r['text']}")
    if L.bad():
        raise Stop(f'{len(L.bad())} of the conditions are not met: ' + '; '.join(f"\"{r['name']}\"" for r in L.bad()),
                   'Claude: find each line in the table of references/checking.md, repair the cause, then build and gate again.')
    print('      nothing is broken. That is not yet a likeness: go through the order of looking in references/checking.md')
    print('NEXT  serve, show it to the person beside a photo, with the list of guesses')
