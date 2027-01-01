#!/usr/bin/env python3
"""face-3d: the one entry point. python3 scripts/face3d.py STEP --project DIR [options]; without a step it prints the list.

A step lives in scripts/steps/<file>.py and has NEEDS, MAKES (files below work/), HEAD (True: bound to the head stamp),
args(parser), run(P, o) and perhaps USES (files that make it run again but may be missing). A file with several steps names them:
run_check, args_check, NEEDS_check, MAKES_check, HEAD_check.
o.step always holds the name of the step. Lines printed: LOOK WARN GUESS STOP ASK NEXT. Exit 0 good, 3 input too weak, 1 program error."""
import argparse
import hashlib
import importlib
import importlib.util
import json
import os
import platform
import shutil
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
CACHE = os.environ.get('FACE3D_CACHE') or os.path.join(os.path.expanduser('~'), '.cache', 'face-3d')
VENV_PY = os.path.join(CACHE, 'venv', 'bin', 'python')
FILE = dict(add='ingest', check='ingest', frames='ingest', trace='look')          # steps that share a file with another one
BUILD = ['check', 'frames', 'cameras', 'scan', 'head', 'skin', 'eyes', 'moods', 'hair', 'wear', 'pack', 'compare', 'gate']
EXTRA = ['add', 'look', 'trace', 'deliver', 'blender']
READS = dict(check='clips', frames='clips', hair='answers', wear='answers')       # parts of project.json that belong to the input of a step
USUAL = dict(check=1, frames=1, cameras=9, scan=9, head=3, skin=3, eyes=1, moods=2, hair=3, wear=1, pack=1, compare=1, gate=1)   # two clips
HELP = {
    'setup': 'what is installed, what would be downloaded; --yes does it', 'new': 'make a project folder (NAME --consent self|agreed)',
    'guide': 'the recording guide in plain words (--full)', 'add': 'copy videos and photos into the project',
    'check': 'are the recordings good enough? what to film again', 'frames': 'choose frames, cut out the person, classes',
    'cameras': 'where the phone stood in every frame', 'scan': 'Object Capture (macOS only; build does it only when skin points are few)',
    'head': 'the own shape, then frozen', 'skin': 'skin without the light of the room', 'eyes': 'iris, white, teeth colour',
    'moods': 'expressions', 'hair': 'hair, brows, lashes, beard', 'wear': 'shirt, glasses', 'pack': 'the page',
    'compare': 'photo beside page', 'gate': 'automatic pass or fail list', 'look': 'zoom into a frame', 'trace': 'lines read by eye',
    'deliver': 'one HTML file, pictures, report', 'blender': 'the .blend file', 'build': 'all steps that are not up to date',
    'status': 'state of every step', 'set': 'change project.json (PATH VALUE)', 'note': 'write down or close a remark',
    'serve': 'open the page locally', 'clean': 'sizes on disk, free space, delete the project',
    'selftest': 'try the steps on an invented person'}


# ---------- environment ----------
def ready_here():
    """True when this Python can already import what the steps need"""
    return all(importlib.util.find_spec(m) for m in ('numpy', 'scipy', 'cv2', 'mediapipe'))


def enter_env():
    """start again inside the environment that set-up made; outside of it only when the packages are there anyway"""
    if os.path.exists(VENV_PY) and os.path.realpath(sys.prefix) != os.path.realpath(os.path.dirname(os.path.dirname(VENV_PY))):
        os.execv(VENV_PY, [VENV_PY, os.path.abspath(__file__)] + sys.argv[1:])
    if not ready_here():
        print(f'STOP  the Python packages are not installed yet\nNEXT  python3 "{os.path.abspath(__file__)}" setup')
        sys.exit(3)
    os.environ.setdefault('GLOG_minloglevel', '3')
    os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '3')
    for folder in ('steps', 'lib'):
        sys.path.insert(0, os.path.join(HERE, folder))


# ---------- steps ----------
class Tee:
    """writes to the screen and to the log of the step, and collects the lines that start with a key word"""
    def __init__(self, stream, log, lines):
        """stream: the screen; log: the open log file; lines: list that collects what the step says"""
        self.stream = stream
        self.log = log
        self.lines = lines
        self.rest = ''

    def write(self, text):
        """passes text on to screen and log, and keeps the finished lines"""
        self.stream.write(text)
        self.log.write(text)
        self.rest += text
        *full, self.rest = self.rest.split('\n')
        self.lines += full
        return len(text)

    def flush(self):
        """writes out what is still waiting"""
        self.stream.flush()
        self.log.flush()

    def __getattr__(self, name):
        """everything else is the screen itself"""
        return getattr(self.stream, name)


def module(step):
    """import the file of a step; None when it is not part of this installation"""
    name = FILE.get(step, step)
    if not os.path.exists(os.path.join(HERE, 'steps', name + '.py')):
        return None
    return importlib.import_module(name)


def part(mod, what, step, default=None):
    """NEEDS, MAKES, HEAD, args or run of one step: own name first (run_check), then a dict, then the plain name"""
    value = getattr(mod, f'{what}_{step}', None)
    if value is None:
        value = getattr(mod, what, default)
        value = value.get(step, default) if isinstance(value, dict) else value
    return value


def file_hash(path):
    """content of a file, or names and sizes of a folder"""
    h = hashlib.sha1()
    if os.path.isdir(path):
        for root, dirs, files in os.walk(path):
            dirs.sort()
            for f in sorted(files):
                h.update(f'{os.path.relpath(os.path.join(root, f), path)}:{os.path.getsize(os.path.join(root, f))};'.encode())
    elif os.path.exists(path):
        with open(path, 'rb') as f:
            for block in iter(lambda: f.read(1 << 20), b''):
                h.update(block)
    else:
        return 'missing'
    return h.hexdigest()[:16]


def traces_of(P, step):
    """the lines read by eye that a step uses: the hairline for hair, lines of a mood for moods, lids and lips at rest for head"""
    folder = P.p('traces')
    found = {}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) and step in ('head', 'moods', 'hair') else []:
        if name.endswith('.json'):
            mood = json.load(open(os.path.join(folder, name), encoding='utf-8')).get('mood')
            user = 'hair' if name == 'hairline.json' else 'moods' if mood else 'head' if name.startswith(('lid_', 'lip_')) else None
            if user == step:
                found[name] = file_hash(os.path.join(folder, name))
    return found


def input_hash(P, step, mod):
    """everything a step depends on: its files, its tuning, its part of project.json, the head stamp"""
    needs = part(mod, 'NEEDS', step, [])
    h = {n: file_hash(P.p('work', n)) for n in needs + part(mod, 'USES', step, [])}
    h['tune'] = P.j.get('tune', {}).get(step, {})
    lines = traces_of(P, step)
    if lines:
        h['traces'] = lines
    if step in READS:
        h['project'] = P.j.get(READS[step], {})
    if part(mod, 'HEAD', step, False) and os.path.exists(P.p('work', 'head.npz')):
        h['head'] = P.head()['stamp']
    return hashlib.sha1(json.dumps(h, sort_keys=True).encode()).hexdigest()[:16]


def read_state(P):
    """work/state.json: what ran, when, on which input"""
    f = P.w('state.json')
    return json.load(open(f)) if os.path.exists(f) else {}


def is_fresh(P, step, mod, state):
    """done, with the same input as now, and its files are still there"""
    s = state.get(step)
    if s and step == 'check' and s['code'] == 3 and P.tune('build', 'anyway', False):
        return s['hash'] == input_hash(P, step, mod)          # too weak, and the person wants to go on with these recordings
    if not s or s['code'] != 0 or any(not os.path.exists(P.p('work', m)) for m in part(mod, 'MAKES', step, [])):
        return False
    return s['hash'] == input_hash(P, step, mod)


def parser_of(step, mod):
    """the options of one step"""
    parser = argparse.ArgumentParser(prog=f'face3d.py {step}', description=HELP.get(step))
    add_args = part(mod, 'args', step)
    if add_args:
        add_args(parser)
    return parser


def run_step(P, step, argv):
    """run one step with log, state and readable errors; returns the exit code"""
    from project import Stop, write_json
    mod = module(step)
    if mod is None:
        print(f'STOP  the step "{step}" is not part of this installation')
        return 3
    o = parser_of(step, mod).parse_args(argv)
    o.step = step
    if step not in ('look', 'trace') and not any(getattr(o, k, None) for k in ('place', 'mood', 'what', 'only')):
        clear_marks(P, step)                                  # a run that renews one part leaves the marks of the other parts alone
    missing = [n for n in part(mod, 'NEEDS', step, []) if not os.path.exists(P.p('work', n.rstrip('/')))]
    if missing:
        makers = [s for s in BUILD if module(s) and any(n in part(module(s), 'MAKES', s, []) for n in missing)]
        print(f'STOP  "{step}" needs work/{missing[0]}, which is not there yet')
        print(f'NEXT  {command(P, makers[0] if makers else "status")}')
        return 3
    log = open(P.w('log', step + '.txt'), 'w')
    lines = []
    keep = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = Tee(keep[0], log, lines), Tee(keep[1], log, lines)
    start = time.time()
    code = 0
    try:
        part(mod, 'run', step)(P, o)
    except Stop:
        code = 3
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
        if isinstance(e.code, str):
            print('ERROR', e.code)
    except KeyboardInterrupt:
        code = 1
        print('ERROR stopped by hand')
    except Exception as e:
        code = 1
        log.write(traceback.format_exc())
        print(f'ERROR in "{step}": {type(e).__name__}: {str(e).splitlines()[0] if str(e) else ""}  (details: {log.name})')
    finally:
        sys.stdout, sys.stderr = keep
        log.close()
    seconds = round(time.time() - start, 1)
    if step in BUILD:
        P = type(P)(P.dir)                                    # the step may have changed project.json
        head = P.head()['stamp'] if os.path.exists(P.p('work', 'head.npz')) else None
        warnings = [line[6:].strip() for line in lines if line.startswith('WARN')]
        state = read_state(P)
        state[step] = dict(code=code, time=time.strftime('%Y-%m-%d %H:%M'), seconds=seconds, hash=input_hash(P, step, mod),
                           stamp=head, warnings=warnings)
        write_json(P.w('state.json'), state)
    print(f'{step}: {"done" if code == 0 else "stopped" if code == 3 else "failed"} in {seconds:.0f} s')
    if code == 0 and step in BUILD and not any(line.startswith('NEXT') for line in lines):
        print('NEXT ', command(P, next_step(P)))
    return code


def clear_marks(P, step):
    """forget the guesses and the pictures of the last full run of this step; pictures that notes.md names as proof stay"""
    from project import write_json
    notes = open(P.p('notes.md'), encoding='utf-8').read() if os.path.exists(P.p('notes.md')) else ''
    f = P.w('guesses.json')
    if os.path.exists(f):
        g = json.load(open(f))
        if g.pop(step, None) is not None:
            write_json(f, g)
    sheets = P.p('work', 'sheets')
    for name in os.listdir(sheets) if os.path.isdir(sheets) else []:
        if (name == step + '.jpg' or name.startswith(step + '_')) and name not in notes:
            os.remove(os.path.join(sheets, name))


def next_step(P):
    """first step of the build that is not up to date; 'serve' when all are"""
    state = read_state(P)
    for step in BUILD:
        mod = module(step)
        if mod and step != 'scan' and not is_fresh(P, step, mod, state):
            return step
    return 'serve'


def command(P, step):
    """the full command line for a step, ready to be copied"""
    return f'python3 "{os.path.abspath(__file__)}" {step} --project "{P.dir}"'


def build(P, argv):
    """all steps that are not up to date, in order; stops at the first problem"""
    parser = argparse.ArgumentParser(prog='face3d.py build')
    parser.add_argument('--from', dest='first', choices=BUILD, help='start at this step, even if it is up to date')
    parser.add_argument('--to', dest='last', choices=BUILD, default=BUILD[-1])
    parser.add_argument('--force', action='store_true', help='run every step again')
    parser.add_argument('--scan', action='store_true', help='use Object Capture although there are enough skin points without it')
    parser.add_argument('--no-scan', action='store_true', help='leave out Object Capture in any case')
    parser.add_argument('--anyway', action='store_true', help='go on although check found the recordings too weak')
    o = parser.parse_args(argv)
    if P.tune('build', 'no_scan', False) or sys.platform != 'darwin':
        o.no_scan = True
    if o.anyway:
        P.j.setdefault('tune', {}).setdefault('build', {})['anyway'] = True
        P.save()
    steps = BUILD[BUILD.index(o.first) if o.first else 0:BUILD.index(o.last) + 1]
    for step in steps:
        mod = module(step)
        if mod is None:
            print(f'WARN  step "{step}" is not part of this installation, left out')
            continue
        P = type(P)(P.dir)
        if step == 'scan' and (o.no_scan or not (o.scan or few_points(P))):
            continue
        if step == 'frames' and not mirror_known(P):
            return 3
        state = read_state(P)
        if not o.force and step != o.first and is_fresh(P, step, mod, state):
            continue
        if step == 'scan' and state.get('scan', {}).get('hash') == input_hash(P, step, mod) and not o.force:
            continue                                          # it was tried on the same frames and found nothing usable
        print(f'\n== {step}: {HELP[step]} (usually about {USUAL[step]} min)', flush=True)
        code = run_step(P, step, [])
        if step == 'check' and code == 3 and P.tune('build', 'anyway', False):
            print('WARN  going on although the recordings are too weak, as asked')
        elif code and step not in ('scan', 'compare'):
            return code
    left = next_step(type(P)(P.dir))
    print('NEXT ', command(P, left if left == 'serve' or o.last == BUILD[-1] else 'build'))
    return 0


def few_points(P, enough=8000):
    """does the head need Object Capture? With enough skin points of our own it was not better with it, only 5 to 10 minutes later"""
    import numpy as np
    f = P.p('work', 'points.npz')
    return os.path.exists(f) and len(np.load(f)['X']) < enough


def mirror_known(P):
    """left and right must be decided by looking, never guessed"""
    open_clips = [c for c, v in P.j['clips'].items() if v.get('mirror') is None and v.get('role') != 'unused']
    if not open_clips:
        return True
    print(f'STOP  nobody has said yet whether these recordings are mirrored: {", ".join(open_clips)}')
    print(f'ASK   Open {P.p("work", "sheets", "check.jpg")}: in the first pictures the person raises the RIGHT hand. It must be on the LEFT'
          ' side of the picture. If it is, set mirror false, else true. No hand to see: read a text in the background, or ask on which side'
          ' the parting or a mole is.')
    print('NEXT ', command(P, 'set') + ' "clips.*.mirror" false')
    return False


def waiting(P):
    """check has stopped and nobody has decided yet: a new recording, or go on without it"""
    return read_state(P).get('check', {}).get('code') == 3 and not P.tune('build', 'anyway', False)


def what_next(P, step):
    """prints the command that follows; while check waits for an answer of the person it says so instead"""
    if waiting(P):
        print('NEXT  the answer of the person is open. New recording: add FILES..., then check. Go on without it: build --anyway')
    else:
        print('NEXT ', command(P, step))


def status(P):
    """one line per step"""
    state = read_state(P)
    print(f'{P.j["name"]}   {P.dir}')
    clips = '  '.join(f'{c}={v.get("role")}' for c, v in P.j['clips'].items())
    print('clips:', clips or 'none yet')
    for step in BUILD:
        try:
            mod = module(step)
        except ImportError as e:
            print(f'  {step:8} broken: {e}')
            continue
        s = state.get(step)
        if mod is None or not s:
            word = 'not installed' if mod is None else 'missing'
        else:
            word = 'stopped' if s['code'] else 'done' if is_fresh(P, step, mod, state) else 'stale'
        if step == 'scan' and word in ('missing', 'stale') and os.path.exists(P.p('work', 'points.npz')) and not few_points(P):
            word = 'not needed'                               # build leaves it out as well
        more = f'{s["time"]}  {s["seconds"]:.0f} s' + (f'  {len(s["warnings"])} warnings' if s['warnings'] else '') if s else ''
        print(f'  {step:8} {word:14} {more}')
    f = P.w('guesses.json')
    for step, texts in (json.load(open(f)) if os.path.exists(f) else {}).items():
        for text in texts:
            print(f'  guessed ({step}): {text}')
    if P.j['clips']:
        what_next(P, next_step(P))
    else:
        print('NEXT ', command(P, 'add') + ' FILES...')
    return 0


# ---------- small commands ----------
def new(argv):
    """make the folder of one person"""
    parser = argparse.ArgumentParser(prog='face3d.py new')
    parser.add_argument('name')
    parser.add_argument('--project', help='folder to make (default: ./face-NAME)')
    parser.add_argument('--consent', choices=['self', 'agreed'], help='own face, or somebody who agreed to this')
    o = parser.parse_args(argv)
    if not o.consent:
        print('STOP  a head is only made of the own face or of a person who agreed to it')
        print('ASK   Whose face is it, and does this person know and agree? Then add --consent self or --consent agreed')
        return 3
    d = os.path.abspath(o.project or 'face-' + ''.join(c if c.isalnum() else '-' for c in o.name.lower()))
    if os.path.exists(os.path.join(d, 'project.json')):
        print(f'STOP  there is already a project in {d}')
        return 3
    os.makedirs(os.path.join(d, 'videos'), exist_ok=True)
    os.makedirs(os.path.join(d, 'traces'), exist_ok=True)
    answers = dict(glasses=None, beard=None, hair=None, same_day=None)
    j = dict(version=1, name=o.name, consent=True, consent_by=o.consent, created=time.strftime('%Y-%m-%d'), answers=answers,
             clips={}, tune={})
    with open(os.path.join(d, 'project.json'), 'w') as f:
        json.dump(j, f, indent=1)
    with open(os.path.join(d, 'notes.md'), 'w') as f:
        f.write('# Remarks\n\nOne line per remark. It is ticked only after the same view was looked at again.\n\n')
    with open(os.path.join(d, '.gitignore'), 'w') as f:
        f.write('*\n')                                        # a face never lands in somebody's repository by accident
    print('project made:', d)
    print(f'NEXT  python3 "{os.path.abspath(__file__)}" add --project "{d}" FILES...')
    return 0


def guide(argv):
    """print the recording guide; the text lives in references/recording-guide.md between markers"""
    text = open(os.path.join(SKILL, 'references', 'recording-guide.md'), encoding='utf-8').read()
    for key in ['before', 'minimum'] + (['full'] if '--full' in argv else []) + ['send']:
        print(text.split(f'<!-- {key} -->')[1].split(f'<!-- /{key} -->')[0].strip() + '\n')
    if sys.platform == 'win32' or (sys.platform == 'darwin' and platform.machine() != 'arm64'):          # for Claude, not for the person
        print('WARN  this computer cannot build the head (it needs a Mac with Apple silicon, or Linux). Say so before anybody films',
              file=sys.stderr)
    return 0


def set_value(P, argv):
    """change project.json: set clips.c1.mirror true, set "clips.*.mirror" false, set tune.head.ell 0.5; VALUE none removes the key.
    An answer is different: none and no mean that the person has no beard or glasses; null means that nobody said"""
    if len(argv) != 2:
        print('usage: set PATH VALUE, for example: set clips.c2.role orbit')
        return 3
    path, text = argv
    value = dict(true=True, false=False, none=None).get(text.lower(), text)
    if value is text:
        try:
            value = json.loads(text)
        except ValueError:
            pass
    keys = path.split('.')
    if keys[0] == 'answers' and text.lower() in ('none', 'no'):
        value = False
    if keys[0] == 'clips' and not P.j['clips']:
        print('STOP  there are no clips yet: add the recordings first')
        print('NEXT ', command(P, 'add') + ' FILES...')
        return 3
    if keys[0] not in ('name', 'answers', 'clips', 'tune') or (keys[0] == 'clips' and len(keys) < 3):
        print('STOP  only name, answers.*, clips.<clip>.* and tune.<step>.* can be set')
        return 3
    places = [P.j]
    for key in keys[:-1]:
        if keys[0] == 'clips' and places == [P.j['clips']] and key != '*' and key not in P.j['clips']:
            print(f'STOP  there is no clip "{key}"; clips: {", ".join(P.j["clips"])}')
            return 3
        places = [q for d in places for q in (list(d.values()) if key == '*' else [d.setdefault(key, {})])]
    for d in places:
        if value is None and keys[0] == 'tune':
            d.pop(keys[-1], None)
        else:
            d[keys[-1]] = value
    P.save()
    print(path, '=', json.dumps(value), f'({len(places)} places)' if len(places) > 1 else '')
    what_next(P, 'build')
    return 0


def note(P, argv):
    """notes.md: every remark of the person as a line that is ticked after looking again"""
    parser = argparse.ArgumentParser(prog='face3d.py note')
    parser.add_argument('text', nargs='?')
    parser.add_argument('--picture', help='picture that shows it')
    parser.add_argument('--close', type=int, help='number of the remark that is solved; needs --picture')
    o = parser.parse_args(argv)
    f = P.p('notes.md')
    lines = open(f, encoding='utf-8').read().split('\n') if os.path.exists(f) else []
    when = time.strftime('%Y-%m-%d %H:%M')
    if o.close:
        if not o.picture:
            print('STOP  a remark is closed with the picture that shows it is solved: --picture FILE')
            return 3
        hit = [i for i, line in enumerate(lines) if line.startswith(f'- [ ] {o.close}. ')]
        if not hit:
            print(f'STOP  no open remark number {o.close}')
            return 3
        shown = [q for q in (os.path.abspath(o.picture), P.p(o.picture)) if os.path.isfile(q)]
        page = P.p('page', 'data', 'pack.json')
        if not shown:
            print(f'STOP  there is no picture {o.picture}. Make it with compare --place, look at it, then close the remark')
            return 3
        if os.path.exists(page) and max(map(os.path.getmtime, shown)) < os.path.getmtime(page):
            print(f'STOP  {o.picture} is older than the page: it cannot show the repair. Make it again with compare --place')
            return 3
        lines[hit[0]] = lines[hit[0]].replace('[ ]', '[x]', 1) + f'  | seen again {when}: {o.picture} {o.text or ""}'.rstrip()
    elif o.text:
        number = 1 + sum(line.startswith('- [') for line in lines)
        lines = [line for line in lines if line.strip() or line is not lines[-1]]
        lines.append(f'- [ ] {number}. {o.text}  | {when}' + (f': {o.picture}' if o.picture else ''))
    if o.text or o.close:
        with open(f, 'w', encoding='utf-8') as out:
            out.write('\n'.join(lines).rstrip('\n') + '\n')
    print('\n'.join(line for line in lines if line.startswith('- [ ]')) or 'no open remarks')
    return 0


def serve(P, argv):
    """the page on this computer only, at a free port; runs until it is stopped"""
    import functools
    import http.server
    if not os.path.exists(P.p('page', 'index.html')):
        print('STOP  there is no page yet')
        print('NEXT ', command(P, 'build'))
        return 3

    class Handler(http.server.SimpleHTTPRequestHandler):
        """files of the page with the right types, never from the cache"""
        extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map)
        extensions_map.update({'.js': 'text/javascript', '.bin': 'application/octet-stream'})

        def end_headers(self):
            """tells the browser to load the page anew every time"""
            self.send_header('Cache-Control', 'no-store')
            super().end_headers()

        def log_message(self, *a):
            """no line for every file"""
            pass

    port = (argv[argv.index('--port') + 1:] or [''])[0] if '--port' in argv else '0'
    if not port.isdigit() or int(port) > 65535:
        print('STOP  --port needs a number, for example --port 8000; without --port a free one is taken')
        return 3
    try:
        server = http.server.ThreadingHTTPServer(('127.0.0.1', int(port)), functools.partial(Handler, directory=P.p('page')))
    except OSError as e:
        print(f'STOP  port {port} cannot be used ({e.strerror}); without --port a free one is taken')
        return 3
    print(f'the page is at http://127.0.0.1:{server.server_address[1]}/  (only on this computer; stop with Ctrl-C)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def folder_size(d):
    """bytes below a folder"""
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs if not os.path.islink(os.path.join(r, f)))


def clean(P, argv):
    """show what takes room; --frames deletes pictures that can be made again, --all deletes the whole project. Both need --yes"""
    parts = ['videos', 'work/px', 'work/full', 'work/mask', 'work/seg', 'work/scan', 'page', 'deliver']
    for name in parts:
        if os.path.isdir(P.p(name)):
            print(f'  {name:12} {folder_size(P.p(name)) / 1e6:8.0f} MB')
    targets = [P.dir] if '--all' in argv else [P.p('work', n) for n in ('px', 'full', 'scan')] if '--frames' in argv else []
    targets = [t for t in targets if os.path.isdir(t)]
    if not targets:
        print('nothing deleted. clean --frames: pictures that "check" and "frames" can make again. clean --all: the whole project')
        return 0
    if '--yes' not in argv:
        print('ASK   This would be deleted for good, only with a yes from the person:\n        ' + '\n        '.join(targets))
        print('NEXT ', command(P, 'clean') + (' --all' if '--all' in argv else ' --frames') + ' --yes')
        return 3
    for t in targets:
        shutil.rmtree(t)
        print('deleted', t)
    return 0


def usage():
    """list of commands"""
    print('face3d.py COMMAND --project DIR [options]\n')
    for key, text in HELP.items():
        print(f'  {key:9} {text}')
    return 0


def explain(step):
    """the options of one command, without a project"""
    if step in BUILD + EXTRA and module(step):
        parser_of(step, module(step)).print_help()
    elif step in ('build', 'note'):
        dict(build=build, note=note)[step](None, ['--help'])  # its own parser prints the text and leaves
    elif step == 'set':
        set_value(None, [])
    else:
        more = dict(serve=' [--port NUMBER]', clean=' [--frames | --all] [--yes]').get(step, '')
        print(f'usage: face3d.py {step} --project DIR{more}\n\n{HELP[step]}')
    return 0


def main():
    """find the command and the project, then run"""
    argv = sys.argv[1:]
    sys.stdout.reconfigure(line_buffering=True)               # keeps the order of the lines when the output goes into a pipe
    if not argv or argv[0] in ('-h', '--help', 'help'):
        return usage()
    step = argv.pop(0)
    if step not in HELP:
        print(f'STOP  unknown command "{step}"')
        usage()
        return 3
    if step == 'setup':
        sys.path.insert(0, os.path.join(HERE, 'lib'))
        import setup_env
        return setup_env.main(argv)
    if step == 'new':
        return new(argv)
    if step == 'guide':
        return guide(argv)
    enter_env()
    if step == 'selftest':
        import standin
        return standin.selftest(argv)
    if '-h' in argv or '--help' in argv:
        return explain(step)
    where = os.environ.get('FACE3D_PROJECT') or os.getcwd()
    if '--project' in argv:
        i = argv.index('--project')
        where = argv[i + 1] if i + 1 < len(argv) else ''
        del argv[i:i + 2]
    if not os.path.exists(os.path.join(where, 'project.json')):
        print(f'STOP  no project in "{where}"')
        print(f'NEXT  python3 "{os.path.abspath(__file__)}" new NAME --consent self --project DIR')
        return 3
    from project import Project
    P = Project(where)
    own = dict(build=build, set=set_value, note=note, serve=serve, clean=clean)
    if step == 'status':
        return status(P)
    return own[step](P, argv) if step in own else run_step(P, step, argv)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except BrokenPipeError:                                   # somebody read only the first lines
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
