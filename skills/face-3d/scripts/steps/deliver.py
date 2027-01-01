"""Step deliver: deliver/head.html (one file that opens with a double click, without a server and without the internet),
six pictures and report.md.
The single file needs no import map and no module loading: every script becomes one function that returns what it
exports, in the right order. That is why it also opens in Safari and Firefox, which refuse to load modules from the disk."""
import base64
import html
import json
import os
import re
import shutil
import sys
import zlib

import cv2
import numpy as np

import pack
from browser import Browser, chrome
from project import ASSETS, Stop

NEEDS = ['head.npz']
MAKES = []
HEAD = True
TYPES = dict(f32='<f4', u32='<u4', u16='<u2', i16='<i2', u8='u1')
CSP = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:"
SOURCE = dict(frame='shape measured in the videos', numbers='strength measured in the videos, shape from general movement',
              recipe='not seen in the videos: general movement on this face')
LIMIT = 40                                                       # MB; bigger files are slow to send and phones may refuse them
VIEWS = (                                                        # name, words for the report, page state, camera
    ('1_front', 'calm, from the front', dict(mood='neutral'), dict(yaw=0, pitch=2, dist=80, target=[0, .5, 2])),
    ('2_half', 'calm, turned to the side', dict(mood='neutral'), dict(yaw=40, pitch=3, dist=80, target=[0, .5, 1])),
    ('3_side', 'calm, profile', dict(mood='neutral'), dict(yaw=90, pitch=2, dist=80, target=[0, .5, 0])),
    ('4_smile', 'smile, light of a window', dict(mood='smile', light='Window'), dict(yaw=-22, pitch=3, dist=80, target=[0, .5, 2])),
    ('5_eyes', 'the eyes, close', dict(mood='neutral'), dict(yaw=8, pitch=0, dist=30, target=[0, 2.6, 6])),
    ('6_clay', 'the shape alone, as clay', dict(mood='neutral', view='clay'), dict(yaw=35, pitch=5, dist=80, target=[0, .5, 1])),
)


def args(a):
    """options of the step"""
    a.add_argument('--light', action='store_true', help='half the strands and smaller pictures, for old phones and for sending')
    a.add_argument('--no-pictures', action='store_true', help='only the HTML file and the report')


def read_json(file):
    """content of a JSON file, empty when it is not there"""
    if not os.path.exists(file):
        return {}
    with open(file, encoding='utf-8') as f:
        return json.load(f)


# ---------- all scripts in one ----------
def names(text):
    """'a, b as c' -> [('a', 'a'), ('b', 'c')]"""
    pairs = [part.split(' as ') for part in text.replace('\n', ' ').split(',') if part.strip()]
    return [(p[0].strip(), p[-1].strip()) for p in pairs]


def script(folder, path, done, out):
    """append one module and before it everything it imports; returns the name of the constant that holds its exports"""
    path = os.path.normpath(path)
    if path in done:
        return done[path]
    with open(os.path.join(folder, path), encoding='utf-8') as f:
        text = f.read()
    given = []

    def source(where):
        """constant of the module that an import or export line names"""
        real = 'vendor/three.module.js' if where == 'three' else os.path.join(os.path.dirname(path), where)
        return script(folder, real, done, out)

    def bring(m):
        """import { a as b } from 'x'  or  import * as A from 'x'"""
        if m[1]:
            return f'const {m[1]} = {source(m[3])};'
        return 'const { ' + ', '.join(a if a == b else f'{a}: {b}' for a, b in names(m[2])) + f' }} = {source(m[3])};'

    def pass_on(m):
        """export { a, b as c }  with or without  from 'x'"""
        given.extend((f'{source(m[2])}.{a}' if m[2] else a, b) for a, b in names(m[1]))
        return ''

    def declared(m):
        """export const, let, function or class: the declaration stays, the name is remembered"""
        given.append((m[2], m[2]))
        return m[1] + m[2]

    text = re.sub(r"^import\s+(?:\*\s+as\s+(\w+)|\{([^}]*)\})\s+from\s+['\"]([^'\"]+)['\"];?", bring, text, flags=re.M)
    text = re.sub(r"^export\s*\{([^}]*)\}(?:\s*from\s*['\"]([^'\"]+)['\"])?;?", pass_on, text, flags=re.M)
    text = re.sub(r'^export\s+((?:async\s+)?(?:const|let|function|class)\s+)(\w+)', declared, text, flags=re.M)
    left = re.search(r'^(?:import|export)\b.*', text, flags=re.M)
    if left:
        raise Stop(f'{path}: this line cannot be joined into the single file: {left[0][:120]}',
            'write it as import { a } from, import * as A from, or export { a }')
    done[path] = f'M{len(done)}'
    back = ', '.join(b if a == b else f'{b}: {a}' for a, b in given)
    out.append(f'// {path}\nconst {done[path]} = (() => {{\n{text}\nreturn {{ {back} }};\n}})();\n')
    return done[path]


# ---------- data ----------
def squeeze(J, key, raw):
    """one buffer, much smaller: whole numbers as difference to the point before, then all lowest bytes, all next bytes ..., then deflate"""
    parts = []
    for a in J['arrays'].values():
        if a['buf'] != key:
            continue
        x = np.frombuffer(raw, TYPES[a['type']], int(np.prod(a['shape'])), a['off'])
        if a['type'] not in ('u8', 'f32') and len(x):
            rows = x.reshape(-1, a['shape'][-1] if len(a['shape']) > 1 else 1)
            x = np.concatenate([rows[:1], rows[1:] - rows[:-1]])
        parts.append(np.frombuffer(x.tobytes(), np.uint8).reshape(-1, np.dtype(TYPES[a['type']]).itemsize).T.tobytes())
    return zlib.compress(b''.join(parts), 9)


def element(name, data, squeezed=False):
    """a file of the pack as an element of the page; the browser never runs it"""
    mark = ' data-z' if squeezed else ''
    return f'<script type="application/octet-stream" id="d:{html.escape(name)}"{mark}>{base64.b64encode(data).decode()}</script>\n'


def single(page):
    """page folder -> text of the one HTML file"""
    def read(*a):
        """content of a file of the page"""
        with open(os.path.join(page, *a), 'rb') as f:
            return f.read()
    J = json.loads(read('data', 'pack.json'))
    data = [element('pack.json', read('data', 'pack.json'))]
    data += [element(b['file'], squeeze(J, k, read('data', b['file'])), True) for k, b in J['buffers'].items()]
    data += [element(t['file'], read('data', t['file'])) for t in J['textures'].values()]
    out = []
    script(page, 'js/main.js', {}, out)
    code = "'use strict';\n" + ''.join(out)
    code = re.sub(r'</(script)', r'<\\/\1', code, flags=re.I).replace('<!--', '<\\!--')
    text = read('index.html').decode()
    with open(os.path.join(ASSETS, 'page', 'LICENSES.txt'), encoding='utf-8') as f:
        licences = f.read().replace('--', '==').strip()                  # two hyphens would end the comment
    changes = (
        (r'<meta charset="utf-8">', '<meta charset="utf-8">\n'
            f'<meta http-equiv="Content-Security-Policy" content="{CSP}">\n<!--\n{licences}\n-->'),
        (r'<link rel="stylesheet" href="style.css">', '<style>\n' + read('style.css').decode() + '</style>'),
        (r'<script type="importmap">.*?</script>\n', ''),
        (r'<script type="module" src="js/main.js"></script>', ''.join(data) + '<script>\n' + code + '</script>'))
    for old, new in changes:
        text, n = re.subn(old, lambda m, new=new: new, text, flags=re.S)
        if n != 1:
            raise Stop(f'index.html has changed: {old} was found {n} times', 'keep these four lines as they are, or change deliver.py too')
    return text


# ---------- pictures and test ----------
def pictures(b, folder):
    """six pictures, drawn by the finished file itself"""
    small = []
    for name, _, state, camera in VIEWS:
        b.ev(f"face3d.test.set({json.dumps(dict(dict(light='Studio', view='skin', wear=dict(glasses=False)), **state))})")
        b.ev(f'face3d.test.camera({json.dumps(camera)})')
        file = os.path.join(folder, name + '.png')
        b.picture(file, 1600, 2000)
        im = cv2.imread(file)
        cv2.imwrite(file[:-3] + 'jpg', im, [1, 94])
        os.remove(file)
        small.append(cv2.resize(im, (480, 600), interpolation=cv2.INTER_AREA))
    return small


def test(P, file, folder, wanted):
    """open the file from the disk as a person would: no error, no request to anywhere; then take the pictures"""
    shots = []
    for size, phone in (((1280, 800), False), ((390, 844), True)):
        with Browser(size, phone) as b:
            try:
                took = b.open(file)
            except RuntimeError as e:
                raise Stop('the single file does not start: ' + str(e)[:1500],
                    'see references/page.md, section "When the page does not start"')
            if not phone and wanted:
                shots = pictures(b, folder)
            if b.errors or b.requests:
                raise Stop('the single file reports errors: ' + '; '.join(b.errors + b.requests)[:1500])
            print(f'      single file {"phone" if phone else "desktop"}: ready after {took} s, no request to anywhere')
    if shots:
        P.sheet('deliver', [shots[:3], shots[3:]])


# ---------- report ----------
def lines(value, before=''):
    """numbers of any depth as 'name: value' lines"""
    if isinstance(value, dict):
        return [t for k, v in value.items() for t in lines(v, f'{before}{k} ')]
    if isinstance(value, list) and any(isinstance(v, (dict, list)) for v in value):
        return [t for i, v in enumerate(value) for t in lines(v, f'{before}{i + 1} ')]
    if isinstance(value, float):
        value = f'{value:.3g}'
    return [f'- {before.strip()}: {value}']


def report(P, J, size, wanted):
    """what is measured, what is guessed, how well it fits, how to open and how to delete it"""
    guesses = [f'- {step}: {t}' for step, all_ in read_json(P.w('guesses.json')).items() for t in ([all_] if isinstance(all_, str)
        else all_)]
    state = read_json(P.w('state.json'))
    warnings = [f'- {step}: {t}' for step, s in state.items() for t in s.get('warnings', [])]
    gate = read_json(P.w('gate.json')).get('lines') or []
    word = lambda q: 'met' if q.get('ok') else 'NOT met' if q.get('hard') else 'weak'
    gate = [f"- {word(q)}: {q['name']}" + (f" ({q['text']})" if q.get('text') else '') for q in gate]
    seen = [f'- {m["label"]}: {SOURCE.get(m["source"], m["source"])}' for m in J['moods']]
    skipped = [s for s in ('compare', 'gate') if state.get(s, {}).get('code') != 0]
    text = ['# The head', '', f'Made on {J["built"][:10]}. `head.html` is one file of {size:.0f} MB:'
            ' a double click opens it, it needs no internet and sends nothing.',
            'It needs a browser from 2023 or later: Chrome or Edge, Safari 16.4, Firefox 113.', '',
            '**A head like this is as private as a photo of the face.** Whoever has the file can show the face with any expression.'
            ' Share it only with people you trust.', '']
    if wanted:
        text += ['## Pictures', ''] + [f'- `{n}.jpg`: {t}' for n, t, _, _ in VIEWS] + ['']
    text += ['## Guessed, not measured', ''] + (guesses or ['- nothing: every part was seen in the recordings']) + ['']
    text += ['## Expressions', ''] + seen + ['']
    if J['meta'].get('measured'):
        text += ['## Measured', ''] + lines(J['meta']['measured']) + ['']
    text += ['## Checks', '']
    text += [f'Not checked in the current state: {", ".join(skipped)}.', ''] if skipped else []
    text += (gate or ['- no numbers yet']) + ['']
    text += ['## Weak places', ''] + (warnings or ['- none reported']) + ['']
    with open(os.path.join(P.p('deliver'), 'report.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(text))


# ---------- the step ----------
def run(P, o):
    """write deliver/head.html, test it from the disk, take the pictures, write the report"""
    page, small = P.p('page'), None
    if not os.path.exists(os.path.join(page, 'data', 'pack.json')):
        raise Stop('there is no page yet', 'face3d.py pack')
    if o.light:
        page = small = P.p('page.light')
        pack.assemble(P, page, True)
    J = read_json(os.path.join(page, 'data', 'pack.json'))
    if J['stamp'] != P.head()['stamp']:
        raise Stop('the page shows an older head', 'face3d.py pack')
    folder = P.p('deliver')
    os.makedirs(folder, exist_ok=True)
    file, new = os.path.join(folder, 'head.html'), os.path.join(folder, 'head.new.html')
    with open(new, 'w', encoding='utf-8') as f:
        f.write(single(page))
    if small:
        shutil.rmtree(small)
    size, wanted = os.path.getsize(new) / 1e6, bool(chrome()) and not o.no_pictures
    if chrome():
        test(P, new, folder, wanted)
    else:
        print('WARN  the single file was not tested and there are no pictures: no Chrome, Chromium or Edge')
    os.replace(new, file)
    if size > LIMIT:
        print(f'WARN  head.html has {size:.0f} MB; deliver --light makes it smaller')
    report(P, J, size, wanted)
    print(f'      {file}: {size:.1f} MB')
    print(f'      {os.path.join(folder, "report.md")}')
    print('ASK   A head is as private as a photo. Before the file leaves this computer, ask the person whether they want that.')
    print(f'NEXT  open "{file}"' if sys.platform == 'darwin' else f'NEXT  open {file} in a browser')
