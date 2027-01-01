"""Set-up: says what is there, what is missing and what would be downloaded; does it only with --yes. Standard library only."""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
CACHE = os.environ.get('FACE3D_CACHE') or os.path.join(os.path.expanduser('~'), '.cache', 'face-3d')
VENV = os.path.join(CACHE, 'venv')
MODELS = 'https://storage.googleapis.com/mediapipe-models/'
# name in the cache: addresses, size in bytes from..to, sha1 if known, what for
DOWNLOADS = {
    'face_landmarker.task': dict(
        urls=[MODELS + 'face_landmarker/face_landmarker/float16/1/face_landmarker.task',
              MODELS + 'face_landmarker/face_landmarker/float16/latest/face_landmarker.task'],
        size=(3758596, 3758596), sha1='b1cacb6182437086a7234a9fc77de0499d1804da', text='face points and expression scores, MediaPipe'),
    'selfie_multiclass_256x256.tflite': dict(
        urls=[MODELS + 'image_segmenter/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite'],
        size=(16371837, 16371837), sha1='804dff26403f469f6b7fc66fcaaf21e522eb3b46', text='tells hair, skin and clothes apart, MediaPipe')}
ICT = dict(urls=['https://github.com/USC-ICT/ICT-FaceKit/archive/refs/heads/master.zip',
                 'https://github.com/ICT-VGL/ICT-FaceKit/archive/refs/heads/master.zip'],
           text='the generic head with 100 identity and 53 expression shapes, USC ICT, MIT licence')
ICT_SIZE = 'about 130 MB (the server does not tell the size); 400 MB unpacked, deleted after conversion to 52 MB'
VERTICES, SHAPES, EXPRESSIONS = 26719, 100, 53


# ---------- what is there ----------
def run(*command):
    """output of a command, or None when it fails"""
    try:
        r = subprocess.run(command, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (r.stdout + r.stderr).strip() if r.returncode == 0 else None


def find_python():
    """a Python 3.10 to 3.12 for the environment (MediaPipe has no build for newer ones), or None"""
    names = ['python3.12', 'python3.11', 'python3.10']
    if (3, 10) <= sys.version_info[:2] <= (3, 12):
        return sys.executable
    for name in names:
        if shutil.which(name):
            return shutil.which(name)
    if shutil.which('uv'):
        for version in ('3.12', '3.11', '3.10'):
            found = run('uv', 'python', 'find', version)
            if found and os.path.exists(found.splitlines()[-1]):
                return found.splitlines()[-1]
    return None


def blender():
    """path of Blender or None"""
    app = '/Applications/Blender.app/Contents/MacOS/Blender'
    return shutil.which('blender') or (app if os.path.exists(app) else None)


def report():
    """print the state of this computer. -> (list of what stops, list of downloads that are still needed)"""
    sys.path.insert(0, HERE)
    from browser import chrome
    stop, need = [], []

    def line(ok, name, text):
        """one line of the table"""
        print(f'  {"ok     " if ok else "missing"} {name:22} {text}')

    system = f'{platform.system()} {platform.machine()}'
    print(f'This computer: {system}, Python {platform.python_version()}, {os.cpu_count()} cores')
    if sys.platform == 'darwin' and platform.machine() != 'arm64':
        stop.append('MediaPipe has no build for Macs with an Intel processor. Use a Mac with Apple silicon, or Linux')
    if sys.platform == 'win32':
        stop.append('On Windows this runs only inside WSL (a Unix shell is needed)')
    free = shutil.disk_usage(os.path.expanduser('~')).free / 1e9
    line(free > 8, 'disk space', f'{free:.0f} GB free, 8 GB are needed (3 to 4 GB per person)')
    if free < 8:
        stop.append('Less than 8 GB free on this disk')
    for name in ('ffmpeg', 'ffprobe'):
        line(shutil.which(name), name, shutil.which(name) or 'install it: brew install ffmpeg (macOS), sudo apt install ffmpeg (Linux)')
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        stop.append('ffmpeg is missing. macOS: brew install ffmpeg. Linux: sudo apt install ffmpeg')
    compiler = shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
    line(compiler, 'C compiler', compiler or 'not needed: numba is installed instead, a little slower')
    if sys.platform == 'darwin':
        line(shutil.which('swiftc'), 'Swift compiler', shutil.which('swiftc') or 'xcode-select --install: better mattes and Object Capture')
    browser = chrome()
    line(browser, 'Chrome or Edge', browser or 'needed for the checks of the page, not for the page itself')
    line(blender(), 'Blender', blender() or 'only for the .blend file, optional (tested with 5.3, written for 4.2 and newer)')
    have = os.path.exists(os.path.join(VENV, 'bin', 'python'))
    line(have, 'Python packages', VENV if have else 'mediapipe, numpy, scipy, opencv, pillow in an environment of their own')
    if not have:
        if not find_python() and not shutil.which('uv'):
            stop.append('Python 3.10, 3.11 or 3.12 is missing. macOS: brew install python@3.12, Linux: your package manager, or install uv')
        python = '' if find_python() else ' and Python 3.12 (about 30 MB, through uv)'
        need.append(f'Python packages from pypi.org{python}: about 130 MB to fetch, 400 MB unpacked')
    for name, d in DOWNLOADS.items():
        there = os.path.exists(os.path.join(CACHE, name))
        line(there, name[:22], d['text'])
        if not there:
            need.append(f'{name} from storage.googleapis.com: {d["size"][0] / 1e6:.1f} MB, {d["text"]}')
    there = os.path.exists(os.path.join(CACHE, 'ict.npz'))
    line(there, 'ICT-FaceKit', ICT['text'])
    if not there:
        need.append(f'ICT-FaceKit from github.com: {ICT_SIZE}')
    return stop, need


# ---------- files ----------
def search(folder, name):
    """a file or folder of that name below a folder, at most four levels deep"""
    top = os.path.abspath(os.path.expanduser(folder))
    for root, dirs, files in os.walk(top):
        if root[len(top):].count(os.sep) >= 4:
            dirs[:] = []
        for n in files + dirs:
            if n == name:
                return os.path.join(root, n)
    return None


def fits(file, d):
    """right size, and the right content where the hash is known"""
    size = os.path.getsize(file)
    if not d['size'][0] <= size <= d['size'][1]:
        return False
    if not d['sha1']:
        return True
    with open(file, 'rb') as f:
        return hashlib.sha1(f.read()).hexdigest() == d['sha1']


def fetch(urls, target, limit=600_000_000):
    """download to target from the first address that answers"""
    problem = None
    for url in urls:
        try:
            print('  fetching', url, flush=True)
            request = urllib.request.Request(url, headers={'User-Agent': 'face-3d'})
            with urllib.request.urlopen(request, timeout=60) as r, open(target + '.part', 'wb') as f:
                total = 0
                for block in iter(lambda: r.read(1 << 20), b''):
                    total += len(block)
                    if total > limit:
                        raise OSError('the file is larger than expected')
                    f.write(block)
            os.replace(target + '.part', target)
            return True
        except OSError as e:
            problem = e
            print('  did not work:', e)
    print(f'STOP  download failed: {problem}')
    print(f'ASK   Fetch the file by hand from {urls[0]} and run setup --yes --from FOLDER')
    return False


def models(source):
    """the two MediaPipe models into the cache"""
    for name, d in DOWNLOADS.items():
        target = os.path.join(CACHE, name)
        if os.path.exists(target):
            continue
        local = search(source, name) if source else None
        if local and fits(local, d):
            shutil.copyfile(local, target)
        elif not fetch(d['urls'], target, 30_000_000):
            return False
        if not fits(target, d):
            os.remove(target)
            print(f'STOP  {name} is not the file this skill was tested with; nothing was kept')
            print('ASK   The address may serve a newer version now. Look for a newer version of the skill, or use --from FOLDER')
            return False
        print('  ready:', name)
    return True


def head_model(source):
    """the generic head: folder FaceXModel or the zip -> ict.npz in the cache"""
    target = os.path.join(CACHE, 'ict.npz')
    if os.path.exists(target):
        return True
    if source and search(source, 'ict.npz'):
        shutil.copyfile(search(source, 'ict.npz'), target)
        return True
    folder = search(source, 'FaceXModel') if source else None
    work = os.path.join(CACHE, 'ict_tmp')
    if not folder:
        os.makedirs(work, exist_ok=True)
        archive = next((search(source, n) for n in ('ICT-FaceKit-master.zip', 'master.zip') if source and search(source, n)), None)
        if not archive:
            archive = os.path.join(work, 'ict.zip')
            if not fetch(ICT['urls'], archive):
                return False
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                inside = info.filename.split('/', 1)[-1]
                wanted = inside == 'LICENSE' or inside.startswith('FaceXModel/')
                if not wanted or info.is_dir() or '..' in inside.split('/') or os.path.isabs(inside):
                    continue
                out = os.path.join(work, *inside.split('/'))
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with z.open(info) as a, open(out, 'wb') as b:
                    shutil.copyfileobj(a, b)
        folder = os.path.join(work, 'FaceXModel')
    print('  converting the generic head (half a minute)', flush=True)
    done = in_env('convert', folder, target)
    shutil.rmtree(work, ignore_errors=True)
    return done


def in_env(what, *arguments):
    """run a function of this file inside the environment"""
    python = os.path.join(VENV, 'bin', 'python')
    python = python if os.path.exists(python) else sys.executable
    return subprocess.run([python, os.path.abspath(__file__), what, *arguments]).returncode == 0


def environment():
    """the Python packages in an environment of their own"""
    python = os.path.join(VENV, 'bin', 'python')
    if os.path.exists(python):
        return True
    wanted = ['-r', os.path.join(SKILL, 'requirements.txt')]
    if not (shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')):
        wanted.append('numba')
    if shutil.which('uv'):
        steps = [['uv', 'venv', '--python', find_python() or '3.12', VENV], ['uv', 'pip', 'install', '--python', python] + wanted]
    else:
        steps = [[find_python(), '-m', 'venv', VENV], [python, '-m', 'pip', 'install', '--disable-pip-version-check'] + wanted]
    for command in steps:
        if subprocess.run(command).returncode:
            shutil.rmtree(VENV, ignore_errors=True)           # half an environment would be worse than none
            print('STOP  the Python packages could not be installed (see above)')
            return False
    return True


# ---------- inside the environment ----------
def vertices(file):
    """points of an .obj file"""
    import numpy as np
    with open(file) as f:
        return np.array([line.split()[1:4] for line in f if line.startswith('v ')], np.float32)


def convert(folder, target):
    """ICT-FaceKit's .obj files -> one file with v, vt, f, ft, mat, mats, I, E, ex, lm, rigid"""
    import glob
    from concurrent.futures import ProcessPoolExecutor
    import numpy as np
    base = os.path.join(folder, 'generic_neutral_mesh.obj')
    neutral = vertices(base)
    uv, faces, uv_faces, material, names = [], [], [], [], []
    with open(base) as f:
        for line in f:
            if line.startswith('vt '):
                uv.append([float(x) for x in line.split()[1:3]])
            elif line.startswith('usemtl'):
                names.append(line.split()[1])
            elif line.startswith('f '):
                corners = [x.split('/') for x in line.split()[1:]]
                pad = [-1] * (4 - len(corners))
                faces.append([int(c[0]) - 1 for c in corners] + pad)
                uv_faces.append([int(c[1]) - 1 for c in corners] + pad)
                material.append(len(names) - 1)
    with open(os.path.join(folder, 'vertex_indices.json')) as f:
        lists = json.load(f)
    identity = sorted(glob.glob(os.path.join(folder, 'identity*.obj')))
    moves = [os.path.join(folder, e + '.obj') for e in lists['expressions']]
    with ProcessPoolExecutor(max(1, min(6, os.cpu_count() - 2))) as pool:
        I = np.stack(list(pool.map(vertices, identity))) - neutral
        E = np.stack(list(pool.map(vertices, moves))) - neutral
    if neutral.shape != (VERTICES, 3) or len(I) != SHAPES or len(E) != EXPRESSIONS:
        print('STOP  this is another version of ICT-FaceKit than the skill knows')
        return 1
    np.savez(target + '.part.npz', v=neutral, vt=np.array(uv, np.float32), f=np.array(faces), ft=np.array(uv_faces), mat=np.array(material),
             mats=np.array(names), I=I, E=E, ex=np.array(lists['expressions']), lm=np.array(lists['idx_to_landmark_verts']),
             rigid=np.array(lists['idx_to_rigid_verts']))
    os.replace(target + '.part.npz', target)
    return 0


def finish():
    """everything that is made from the downloads: point binding, rasteriser, macOS tools; then a small proof that they work"""
    sys.path.insert(0, HERE)
    import numpy as np
    import bind
    import core
    import detect
    z = np.load(os.path.join(CACHE, 'ict.npz'))
    ict = {k: z[k] for k in z.files}
    tri, bary = bind.load(ict)
    print(f'  ready: {len(tri)} face points bound to the generic head')
    ids, _, _ = core.raster(np.array([[1, 1, 1], [9, 1, 1], [1, 9, 1.]]), np.array([[0, 1, 2]]), 10, 10)
    print('  ready: rasteriser' if (ids == 0).sum() > 20 else 'STOP  the rasteriser does not work')
    for name in ('matte', 'photo', 'usdz') if sys.platform == 'darwin' else ():
        print(f'  {"ready" if detect.swift_tool(name) else "not available"}: {name} (macOS tool)')
    return 0


def main(argv):
    """face3d.py setup"""
    parser = argparse.ArgumentParser(prog='face3d.py setup')
    parser.add_argument('--yes', action='store_true', help='download and install; only after the person said yes to the list')
    parser.add_argument('--from', dest='source', help='folder with files that are already on this computer')
    o = parser.parse_args(argv)
    stop, need = report()
    if stop:
        print('\n'.join('STOP  ' + s for s in stop))
        return 3
    if need and not o.yes:
        print('\nWould be downloaded and stored in', CACHE)
        for text in need:
            print('  -', text)
        print('ASK   Show this list to the person and wait for a yes')
        print(f'NEXT  python3 "{os.path.join(SKILL, "scripts", "face3d.py")}" setup --yes')
        return 0
    os.makedirs(CACHE, exist_ok=True)
    if not environment() or not models(o.source) or not head_model(o.source) or not in_env('finish'):
        return 3
    print('set-up is complete')
    print(f'NEXT  python3 "{os.path.join(SKILL, "scripts", "face3d.py")}" new NAME --consent self --project FOLDER')
    return 0


if __name__ == '__main__':
    sys.exit(dict(convert=convert, finish=finish)[sys.argv[1]](*sys.argv[2:]))
