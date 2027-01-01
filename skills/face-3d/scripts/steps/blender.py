"""Step blender (optional): the head as deliver/head.blend, made from the finished page/data and checked control by control.
With --render also a picture."""
import os
import subprocess
import cv2
from project import Stop
from setup_env import blender

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'blender')
NEEDS = []
MAKES = []
HEAD = False


def args(p):
    """options of the step"""
    p.add_argument('--render', action='store_true', help='also render a picture with Cycles (one to five minutes)')
    p.add_argument('--width', type=int, default=960, help='width of that picture in pixels')
    p.add_argument('--samples', type=int, default=96, help='light samples per pixel')


def call(app, *words):
    """one run of Blender without a window -> what it printed"""
    r = subprocess.run([app, '-b', *words], capture_output=True, text=True)
    text = r.stdout + r.stderr
    stop = next((line[4:].strip() for line in text.splitlines() if line.startswith('STOP')), None)
    if stop or 'Traceback' in text or r.returncode:
        raise Stop('Blender did not finish: ' + (stop or text[text.find('Traceback'):][-1500:]),
                   'see references/blender.md, section "When it fails"')
    return text


def run(P, o):
    """pack -> .blend -> check of every control -> picture"""
    app = os.environ.get('BLENDER') or blender()
    if not app:
        raise Stop('Blender is not on this computer',
                'It is free (blender.org, version 4.2 or newer). Install it, or set BLENDER=/path/to/blender. The page does not need it.')
    data, out = P.p('page', 'data'), P.p('deliver', 'head.blend')
    if not os.path.exists(os.path.join(data, 'pack.json')):
        raise Stop('there is no page yet', 'run the step pack first: the Blender file is made from its data')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    text = call(app, '--factory-startup', '-P', os.path.join(TOOLS, 'make.py'), '--', data, out)
    print('\n'.join(line for line in text.splitlines() if line.startswith('      ')))
    shot = P.w('sheets', '_blender.png')
    more = ['--', shot, str(o.width), str(o.samples)] if getattr(o, 'render', False) else []
    text = call(app, '--factory-startup', '--disable-autoexec', out, '-P', os.path.join(TOOLS, 'check.py'), *more)
    lines = [line for line in text.splitlines() if line.startswith('      ')]
    bad = [line for line in lines if line.startswith('      BAD')]
    print('\n'.join(bad or [f'      {len(lines)} checks passed, {os.path.getsize(out) / 1e6:.0f} MB']))
    if bad:
        P.warn(f'{len(bad)} controls of the .blend do not work as they should, see above')
    if more and os.path.exists(shot):
        P.sheet('blender', [[cv2.imread(shot)]], o.width)
        os.remove(shot)
    print(f'LOOK  {out}')
    print('NEXT  open deliver/head.blend, choose "Head controls", then Object Properties > Custom Properties')
