"""Reading videos and photos: facts of the file, decoding by frame number, phone HDR to the stored picture form, sharpness."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
from project import Stop, shoulder, srgb, unsrgb

VIDEO = ('.mov', '.mp4', '.m4v', '.mkv', '.webm', '.avi', '.3gp')
PHOTO = ('.heic', '.heif', '.jpg', '.jpeg', '.png', '.tif', '.tiff', '.webp')
PROXY = 960                                                   # long side of the small copy of every frame
MATRIX = dict(bt2020nc='bt2020', bt2020c='bt2020', bt709='bt709', smpte170m='smpte170m', bt470bg='bt470bg', smpte240m='smpte240m')
# linear light in the primaries of the file -> linear light in sRGB primaries
TO_709 = dict(bt2020=np.array([[1.6605, -.5876, -.0728], [-.1246, 1.1329, -.0083], [-.0182, -.1006, 1.1187]]),
              smpte432=np.array([[1.2249, -.2247, 0], [-.0420, 1.0419, 0], [-.0197, -.0786, 1.0979]]))


# ---------- facts ----------
def tool(name):
    """path of ffmpeg or ffprobe"""
    exe = shutil.which(name)
    if not exe:
        raise Stop(f'{name} is not installed', 'macOS: brew install ffmpeg. Linux: apt install ffmpeg')
    return exe


def probe(file):
    """size (upright), frame rate, number of frames and colour system of a video"""
    entries = 'stream=width,height,r_frame_rate,avg_frame_rate,nb_frames,duration,pix_fmt,color_transfer,color_primaries,color_space,' \
              'color_range:stream_side_data=rotation:format=duration'
    r = subprocess.run([tool('ffprobe'), '-v', 'error', '-select_streams', 'v:0', '-show_entries', entries, '-of', 'json', file],
                       capture_output=True, text=True)
    streams = json.loads(r.stdout or '{}').get('streams')
    if not streams:
        raise Stop(f'{os.path.basename(file)} cannot be read as a video', 'Please send the original file again')
    v = streams[0]
    turn = next((int(d['rotation']) for d in v.get('side_data_list', []) if 'rotation' in d), 0)
    w, h = (v['height'], v['width']) if turn % 180 else (v['width'], v['height'])
    top, bottom = v['r_frame_rate'].split('/')
    fps = float(top) / max(float(bottom), 1)
    seconds = float(v.get('duration') or json.loads(r.stdout)['format'].get('duration') or 0)
    transfer = {'arib-std-b67': 'hlg', 'smpte2084': 'pq'}.get(v.get('color_transfer'), 'sdr')
    matrix = MATRIX.get(v.get('color_space'), 'bt709' if min(w, h) >= 720 else 'smpte170m')
    n = int(v['nb_frames']) if str(v.get('nb_frames', '')).isdigit() else round(seconds * fps)
    return dict(kind='video', w=w, h=h, fps=round(fps, 3), n=n, transfer=transfer, primaries=v.get('color_primaries', 'bt709'),
                matrix=matrix, range='pc' if v.get('color_range') == 'pc' else 'tv', rotation=turn)


def pass_all():
    """the option that keeps every frame as it is; its name changed in ffmpeg 5.1"""
    text = subprocess.run([tool('ffmpeg'), '-version'], capture_output=True, text=True).stdout
    m = re.match(r'ffmpeg version n?(\d+)\.(\d+)', text)
    return ['-vsync', '0'] if m and (int(m[1]), int(m[2])) < (5, 1) else ['-fps_mode', 'passthrough']


# ---------- colour ----------
def hlg(x):
    """HLG signal -> light of the scene, 1 = white paper (signal .75)"""
    a, b, c = .17883277, .28466892, .55991073
    return np.where(x <= .5, x * x / 3, (np.exp((np.maximum(x, .5) - c) / a) + b) / 12) / .265


def pq(x):
    """PQ signal -> light, 1 = white paper (203 nit)"""
    m1, m2, c1, c2, c3 = 2610 / 16384, 2523 / 4096 * 128, 3424 / 4096, 2413 / 4096 * 32, 2392 / 4096 * 32
    y = np.power(np.maximum(x, 0), 1 / m2)
    return 10000 / 203 * np.power(np.maximum(y - c1, 0) / (c2 - c3 * y), 1 / m1)


class Tone:
    """16-bit RGB as ffmpeg gives it -> stored 8-bit BGR. HDR goes through linear light, the gain of the clip (phones film faces brighter
    than white paper) and the soft shoulder; SDR keeps its values."""
    TOP = 16.                                                 # brightest light the second table knows

    def __init__(s, clip):
        """prepares the tables for the colour kind of this clip"""
        s.hdr = clip['transfer'] in ('hlg', 'pq')
        s.wide = TO_709.get(clip.get('primaries'))
        x = np.arange(65536) / 65535.
        gain = clip.get('gain') or 1. if s.hdr else 1.
        s.light = ({'hlg': hlg, 'pq': pq, 'sdr': unsrgb}[clip['transfer']](x) * gain).astype(np.float32)
        y = x * x * s.TOP                                     # the table is finer in the dark
        s.back = (srgb(shoulder(y) if s.hdr else y) * 255 + .5).astype(np.uint8)
        s.plain = ((np.arange(65536) + 128) // 257).astype(np.uint8)

    def __call__(s, rgb):
        """picture of 16 bit numbers -> stored colour, 8 bit, in the order of OpenCV"""
        if not s.hdr and s.wide is None:
            return s.plain[rgb][..., ::-1]
        light = s.light[rgb]
        if s.wide is not None:
            light = cv2.transform(light, s.wide.astype(np.float32))
        root = cv2.sqrt(np.clip(light, 0, s.TOP) / s.TOP)
        return s.back[(root * 65535 + .5).astype(np.uint16)][..., ::-1]


# ---------- decoding ----------
def decode(file, clip, size=None, numbers=None, workers=3):
    """every frame (or the given frame numbers) in order as (number, BGR). Never by seeking: phones write uneven frame times.
    clip = its entry in project.json; size = (w, h) of the result; a mirrored clip is turned here, once and for all"""
    w, h = size or (clip['w'], clip['h'])
    numbers = None if numbers is None else sorted({int(i) for i in numbers})
    count = 0
    for hardware in ([['-hwaccel', 'videotoolbox'], []] if sys.platform == 'darwin' else [[]]):
        for item in _pipe(file, clip, w, h, numbers, hardware, workers):
            count += 1
            yield item
        if count:
            break                                             # else the hardware decoder does not know this format: once more without it
    if not count:
        raise Stop(f'no picture could be read from {os.path.basename(file)}', 'Please send the original file again')


def one_of(numbers):
    """ffmpeg expression that is true for these frame numbers, folded in halves: long flat sums are refused"""
    if len(numbers) <= 8:
        return '+'.join(f'eq(n,{i})' for i in numbers)
    half = len(numbers) // 2
    return f'({one_of(numbers[:half])})+({one_of(numbers[half:])})'


def _pipe(file, clip, w, h, numbers, hardware, workers):
    """one run of ffmpeg; the colours are done in threads, the order is kept"""
    tone = Tone(clip)
    # bicubic on purpose: with "area" ffmpeg gives false colours when the size does not change
    steps = [f'scale={w}:{h}:in_color_matrix={clip["matrix"]}:in_range={clip["range"]}:out_range=pc'
             ':flags=bicubic+accurate_rnd+full_chroma_int', 'format=rgb48le']
    with tempfile.NamedTemporaryFile('w', suffix='.txt') as script:
        if numbers is not None:
            steps.insert(0, f"select='{one_of(numbers)}'")
        script.write(','.join(steps))
        script.flush()
        command = [tool('ffmpeg'), '-v', 'error', '-nostdin'] + hardware + ['-i', file, '-map', '0:v:0', '-filter_script:v', script.name]
        if major() >= 7:                                      # newer versions read option values from files instead
            command[-2:] = ['-/filter:v', script.name]
        command += pass_all() + ['-f', 'rawvideo', '-']
        p = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL if hardware else None, bufsize=1 << 24)
        size = w * h * 6
        waiting = deque()
        flip = bool(clip.get('mirror'))
        order = iter(numbers) if numbers is not None else iter(range(1 << 30))
        try:
            with ThreadPoolExecutor(workers) as pool:
                while True:
                    raw = p.stdout.read(size)
                    if len(raw) < size:
                        break
                    waiting.append((next(order), pool.submit(_finish, tone, raw, w, h, flip)))
                    if len(waiting) > workers + 1:
                        i, job = waiting.popleft()
                        yield i, job.result()
                while waiting:
                    i, job = waiting.popleft()
                    yield i, job.result()
        finally:
            p.stdout.close()
            p.terminate()
            p.wait()


def major():
    """first number of the ffmpeg version; 99 for builds without a number"""
    text = subprocess.run([tool('ffmpeg'), '-version'], capture_output=True, text=True).stdout
    m = re.match(r'ffmpeg version n?(\d+)\.', text)
    return int(m[1]) if m else 99


def _finish(tone, raw, w, h, flip):
    """bytes of one frame -> BGR, upright, never mirrored"""
    im = tone(np.frombuffer(raw, np.uint16).reshape(h, w, 3))
    return np.ascontiguousarray(im[:, ::-1] if flip else im)


def proxy_size(clip):
    """size of the small copies, even numbers"""
    k = PROXY / max(clip['w'], clip['h'])
    return max(2, round(clip['w'] * k / 2) * 2), max(2, round(clip['h'] * k / 2) * 2)


# ---------- photos ----------
def photo(file):
    """a photo as upright BGR in sRGB, and its facts; f35 = focal length on 35 mm film if the file knows it"""
    from PIL import Image, ImageCms, ImageOps
    import io
    source = file
    if file.lower().endswith(('.heic', '.heif')):
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
        except ImportError:
            if sys.platform != 'darwin':
                raise Stop('HEIC photos need the package pillow-heif', 'Run set-up again, or send the photo as JPEG') from None
            source = tempfile.mktemp(suffix='.tif')           # macOS can read it itself
            subprocess.run(['sips', '-s', 'format', 'tiff', file, '--out', source], check=True, capture_output=True)
    im = Image.open(source)
    exif = im.getexif()
    f35 = exif.get_ifd(0x8769).get(0xA405) or exif.get(0xA405)
    profile = im.info.get('icc_profile')
    im = ImageOps.exif_transpose(im).convert('RGB')
    if profile:
        try:
            im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(profile)), ImageCms.createProfile('sRGB'))
        except ImageCms.PyCMSError:
            pass                                              # a broken profile: the colours stay as they are
    if source != file:
        os.remove(source)
    a = np.asarray(im)[..., ::-1].copy()
    return a, dict(kind='photo', w=a.shape[1], h=a.shape[0], fps=0, n=1, transfer='sdr', primaries='bt709', matrix='bt709', range='pc',
                   rotation=0, f35=float(f35) if f35 else None)


# ---------- sharpness ----------
def laplace(gray, box):
    """how much fine detail is inside a box (x0, y0, x1, y1), against its brightness; large = sharp"""
    x0, y0, x1, y1 = [max(0, int(v)) for v in box]
    part = gray[y0:y1, x0:x1]
    if part.size < 400:
        return 0.
    return float(cv2.Laplacian(cv2.GaussianBlur(part, (0, 0), .8), cv2.CV_32F).var() / max(part.mean(), 8) ** 2 * 1e4)


def speed(a, b, box=None):
    """how far the face (box = left, top, right, bottom) or the whole picture moved between two neighbouring frames, pixels, median over
    150 corners. Fast movement = blur, in every light"""
    where = None
    if box is not None:                                       # the room behind can stand still while the head turns
        where = np.zeros(a.shape, np.uint8)
        x0, y0, x1, y1 = np.maximum(np.asarray(box, int), 0)
        where[y0:y1, x0:x1] = 255
    p = cv2.goodFeaturesToTrack(a, 150, .01, 8 if box is not None else 12, mask=where)
    if p is None or len(p) < 12:
        return 15.
    q, found, _ = cv2.calcOpticalFlowPyrLK(a, b, p, None, winSize=(31, 31), maxLevel=4)
    found = found[:, 0] > 0
    return float(np.median(np.linalg.norm((q - p)[found][:, 0], axis=1))) if found.sum() > 9 else 15.


def flow(old, new, p):
    """corners p (n,2) of one frame in the next one: places of those that are found again on the way back, and which ones these are"""
    window = dict(winSize=(25, 25), maxLevel=4)
    there, seen, _ = cv2.calcOpticalFlowPyrLK(old, new, p[:, None].astype(np.float32), None, **window)
    back, again, _ = cv2.calcOpticalFlowPyrLK(new, old, there, None, **window)
    ok = (seen[:, 0] > 0) & (again[:, 0] > 0) & (np.abs(back[:, 0] - p).max(1) < .7)
    return there[ok, 0], ok


def relative(raw, moved):
    """sharpness against the neighbours (20 frames to both sides), minus 1 for a movement of 100 pixels per frame at 4K"""
    total = np.concatenate([[0], np.cumsum(raw)])
    n = np.arange(len(raw))
    a, b = np.maximum(n - 20, 0), np.minimum(n + 21, len(raw))
    return raw / np.maximum((total[b] - total[a]) / (b - a), 1e-6) - .01 * moved
