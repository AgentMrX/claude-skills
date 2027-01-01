"""What is in a picture: face points and scores (MediaPipe), the matte of the person, and the classes hair, skin, face, cloth.
Classes come from MediaPipe's multiclass model when it is in the cache, else from matte, projected head and the person's own colours."""
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from multiprocessing import get_context
import cv2
import numpy as np
from core import project, raster, tris
from project import CACHE, NSKIN, SEG, Stop

FACE_MODEL = os.path.join(CACHE, 'face_landmarker.task')
CLASS_MODEL = os.path.join(CACHE, 'selfie_multiclass_256x256.tflite')
WORKERS = max(1, min(4, (os.cpu_count() or 2) - 2))


def quiet():
    """the detectors write a page of notes to the error channel of every process; send them to nowhere"""
    os.environ['GLOG_minloglevel'] = '3'
    os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
    os.dup2(os.open(os.devnull, os.O_WRONLY), 2)
    cv2.setNumThreads(1)


def pool(n=WORKERS):
    """fresh processes: the detectors do not survive a fork"""
    return ProcessPoolExecutor(n, mp_context=get_context('spawn'), initializer=quiet)


# ---------- face points ----------
def ict_columns(names, ex):
    """column of MediaPipe's score for each of ICT's 53 names; browInnerUp and cheekPuff exist once and serve both sides"""
    side = dict(L='Left', R='Right')
    out = []
    for e in ex:
        options = [e, e[:-2], e[:-2] + side.get(e[-1], '')]
        out.append(names.index(next(o for o in options if o in names)))
    return out


def _faces(files, border=0):
    """points, scores, pose, number of faces for a list of pictures (runs in its own process). border = grey frame around each picture, as a
    share of its width: a second look with one finds many faces that fill the picture or are seen from the side"""
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    o = vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=FACE_MODEL), output_face_blendshapes=True,
                                     output_facial_transformation_matrixes=True, num_faces=2, min_face_detection_confidence=.3,
                                     min_face_presence_confidence=.3)
    out = []
    with vision.FaceLandmarker.create_from_options(o) as model:
        for f in files:
            im = cv2.imread(f) if isinstance(f, str) else f
            h, w = im.shape[:2]
            a = int(border * w)
            im = cv2.copyMakeBorder(im, a, a, a, a, cv2.BORDER_CONSTANT, value=(128, 128, 128))
            r = model.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(im, cv2.COLOR_BGR2RGB)))
            if not r.face_landmarks:
                out.append(None)
                continue
            points = [np.array([[q.x, q.y, q.z] for q in face], np.float32) for face in r.face_landmarks]
            for q in points:
                q[:, :2] = (q[:, :2] * [w + 2 * a, h + 2 * a] - a) / [w, h]
            k = int(np.argmax([np.ptp(q[:, 0]) * np.ptp(q[:, 1]) for q in points]))          # the largest face is the person
            second = sum(np.ptp(q[:, 1]) > .3 * np.ptp(points[k][:, 1]) for q in points)
            out.append((points[k], [c.score for c in r.face_blendshapes[k]], [c.category_name for c in r.face_blendshapes[k]],
                        np.array(r.facial_transformation_matrixes[k], np.float32), second))
    return out


def spread_out(job, files, workers=WORKERS):
    """run a job on a list of files in several processes, results in the order of the files"""
    if len(files) < 30:
        with pool(1) as run:                                  # one process of its own: the detector is noisy
            return run.submit(job, files).result() if files else []
    found = [None] * len(files)
    with pool(workers) as run:
        for k, part in enumerate(run.map(job, [files[k::workers] for k in range(workers)])):
            found[k::workers] = part
    return found


def faces(files, ex):
    """-> dict of arrays p, b, t, faces for the pictures where a face was found, and i = their place in the list"""
    found = spread_out(_faces, files)
    i = [k for k, x in enumerate(found) if x]
    if not i:
        return dict(i=np.zeros(0, np.int32), p=np.zeros((0, 478, 3), np.float32), b=np.zeros((0, len(ex)), np.float32),
                    t=np.zeros((0, 4, 4), np.float32), faces=np.zeros(0, np.int8))
    col = ict_columns(found[i[0]][2], ex)
    return dict(i=np.array(i, np.int32), p=np.stack([found[k][0] for k in i]), b=np.array([found[k][1] for k in i], np.float32)[:, col],
                t=np.stack([found[k][3] for k in i]), faces=np.array([found[k][4] for k in i], np.int8))


def second_look(files, numbers):
    """rough points for pictures without a face: i2, p2, t2. Good for the direction of the view and a first pose, not for the shape"""
    found = spread_out(partial(_faces, border=.5), [files[i] for i in numbers])
    hit = [k for k, x in enumerate(found) if x]
    p = np.stack([found[k][0] for k in hit]) if hit else np.zeros((0, 478, 3), np.float32)
    t = np.stack([found[k][3] for k in hit]) if hit else np.zeros((0, 4, 4), np.float32)
    return dict(i2=np.array([numbers[k] for k in hit], np.int32), p2=p, t2=t)


# ---------- person matte ----------
def largest(mask):
    """keep the biggest connected part of a matte: other people and reflections go"""
    small = cv2.resize(mask, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
    n, label, stats, _ = cv2.connectedComponentsWithStats((small > 100).astype(np.uint8))
    if n < 3:
        return mask
    keep = cv2.dilate((label == 1 + stats[1:, cv2.CC_STAT_AREA].argmax()).astype(np.uint8), np.ones((5, 5)))
    return mask * cv2.resize(keep, mask.shape[::-1], interpolation=cv2.INTER_NEAREST)


def swift_tool(name):
    """path of a small macOS program of the skill, compiled once into the cache; None where that is not possible"""
    source = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'swift', name + '.swift')
    out = os.path.join(CACHE, 'bin', name)
    if sys.platform != 'darwin':
        return None
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(source):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            subprocess.run(['swiftc', '-O', source, '-o', out], check=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError):
            return None
    return out


def mattes(jobs):
    """jobs = [(picture file, matte file)]: writes a soft 0-255 matte of the person beside every full frame"""
    jobs = [j for j in jobs if not os.path.exists(j[1])]
    if not jobs:
        return 'kept'
    tool = swift_tool('matte')
    if tool:
        text = '\n'.join(f'{a}\t{b}' for a, b in jobs)
        r = subprocess.run([tool], input=text, text=True, capture_output=True)
        if r.returncode == 0 and all(os.path.exists(b) for _, b in jobs):
            with pool(min(4, WORKERS)) as run:
                list(run.map(_clean, [b for _, b in jobs], chunksize=8))
            return 'vision'
        print('WARN  the matte of macOS failed, the portable one is used:', r.stderr.strip()[-200:])
    if not os.path.exists(CLASS_MODEL):
        raise Stop('there is no way to cut the person out on this computer', 'Run set-up again: it fetches the hair and skin model (16 MB)')
    with pool(min(4, WORKERS)) as run:
        list(run.map(_portable_matte, jobs, chunksize=4))
    return 'model'


def _clean(file):
    """only the largest part of a matte stays"""
    cv2.imwrite(file, largest(cv2.imread(file, 0)))


def guided(guide, mask, radius, eps=1e-4):
    """enlarge a coarse 0-1 map so that its border follows the edges of the picture (guided filter, computed at quarter size)"""
    h, w = guide.shape[:2]
    small = cv2.resize(guide, (max(1, w // 4), max(1, h // 4)), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    I = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY) if small.ndim == 3 else small
    p = cv2.resize(mask.astype(np.float32), I.shape[::-1], interpolation=cv2.INTER_LINEAR)
    size = (2 * max(1, int(radius / 4)) + 1,) * 2

    def mean(x):
        """mean of the neighbourhood"""
        return cv2.blur(x, size)

    mi, mp = mean(I), mean(p)
    a = (mean(I * p) - mi * mp) / (mean(I * I) - mi * mi + eps)
    b = mean(mp - a * mi)
    a = mean(a)
    full = (cv2.cvtColor(guide, cv2.COLOR_BGR2GRAY) if guide.ndim == 3 else guide).astype(np.float32) / 255
    return np.clip(cv2.resize(a, (w, h)) * full + cv2.resize(b, (w, h)), 0, 1)


_model = None


def class_probabilities(im, box):
    """six maps 0-1 at 256 x 256 for a square box (x, y, side) of the picture; outside of the picture the border is repeated"""
    global _model
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    if _model is None:
        _model = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
            base_options=BaseOptions(model_asset_path=CLASS_MODEL), output_confidence_masks=True, output_category_mask=False))
    x, y, side = box
    M = np.array([[256 / side, 0, -x * 256 / side], [0, 256 / side, -y * 256 / side]], np.float32)
    k = max(1, int(side / 512))                               # shrink softly first, else the small picture is full of steps
    soft = cv2.blur(im, (k, k)) if k > 1 else im
    crop = cv2.warpAffine(soft, M, (256, 256), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    r = _model.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)))
    maps = [np.squeeze(np.array(m.numpy_view(), np.float32)) for m in r.confidence_masks]
    return np.stack([cv2.resize(m, (256, 256)) for m in maps])


def model_classes(im, head):
    """(6,h,w) class probabilities at quarter size: the whole picture once, and again a square of 1.7 face heights around the head.
    head = (x, y, height of the face) in pixels or None"""
    h, w = im.shape[:2]
    H, W = h // 4, w // 4
    side = max(h, w)
    boxes = [((w - side) / 2, (h - side) / 2, side)]
    if head is not None:
        s = 1.7 * head[2]
        boxes.append((head[0] - s / 2, head[1] - s * .55, s))
    out = np.zeros((6, H, W), np.float32)
    for n, (x, y, s) in enumerate(boxes):
        maps = class_probabilities(im, (x, y, s))
        M = np.array([[s / 4 / 256, 0, x / 4], [0, s / 4 / 256, y / 4]], np.float32)
        big = np.stack([cv2.warpAffine(m, M, (W, H), flags=cv2.INTER_CUBIC) for m in maps])
        inside = np.zeros((256, 256), np.float32)
        inside[12:-12, 12:-12] = 1
        weight = cv2.warpAffine(cv2.blur(inside, (25, 25)), M, (W, H)) if n else 1.
        out = out * (1 - weight) + big * weight
    return np.clip(out, 0, 1)


def _portable_matte(job):
    """matte without macOS: 1 - background of the class model, its border drawn along the edges of the picture"""
    im = cv2.imread(job[0])
    U = max(im.shape[:2]) / 3840
    person = 1 - model_classes(im, None)[0]
    soft = guided(im, person, 24 * U)
    cv2.imwrite(job[1], largest((np.clip((soft - .15) / .7, 0, 1) * 255).astype(np.uint8)))


# ---------- classes ----------
def generic_classes(ict):
    """class of every vertex of the ICT head as seen by an average hair cut, and a height scale (0 chin, 1 brow) per vertex"""
    V = ict['v'].astype(float)
    n = np.arange(len(V))
    chin, brow = V[ict['lm'][8]][1], V[ict['lm'][19]][1]
    up = (V[:, 1] - chin) / (brow - chin)
    c = np.full(len(V), SEG['body'])
    c[:9409] = SEG['face']
    ear = V[ict['lm'][[0, 16]]]
    back = V[:, 2] < ear[:, 2].mean() - 1.5
    c[(up > 1.45) | (back & (up > .25))] = SEG['hair']
    c[(up < -.02) & (n < NSKIN)] = SEG['body']
    return c, up


def paint(V, F, cls, c, w, h):
    """class of the projected generic head per pixel, 255 where it does not cover"""
    ids, bary, _ = raster(project(V, c, w / c['w']), F, w, h)
    m = ids >= 0
    b = np.concatenate([1 - bary[m].sum(1, keepdims=True), bary[m]], 1)
    out = np.full((h, w), 255, np.uint8)
    out[m] = cls[F[ids[m]][np.arange(m.sum()), b.argmax(1)]]
    return out


LAB_BINS = 24


def _bins(lab):
    """cell of a coarse colour cube for every pixel"""
    q = np.minimum((lab.astype(np.float32) / 256 * LAB_BINS).astype(np.int32), LAB_BINS - 1)
    return (q[..., 0] * LAB_BINS + q[..., 1]) * LAB_BINS + q[..., 2]


def learn_colours(views):
    """views = [(small picture, matte, painted classes)]: how likely each colour is for hair, skin and cloth of THIS person"""
    from scipy.ndimage import gaussian_filter
    count = {k: np.zeros(LAB_BINS ** 3) for k in ('hair', 'face', 'cloth')}
    for im, matte, cls in views:
        lab = _bins(cv2.cvtColor(im, cv2.COLOR_BGR2LAB))
        inside = cv2.erode((matte > 200).astype(np.uint8), np.ones((5, 5))) > 0
        k = max(3, im.shape[0] // 60)
        rows = np.where((cls == SEG['face']).any(1))[0]
        if len(rows) < 10:
            continue
        for name in ('hair', 'face'):
            sure = cv2.erode((cls == SEG[name]).astype(np.uint8), np.ones((k, k)), borderValue=0) > 0
            count[name] += np.bincount(lab[sure & inside], minlength=LAB_BINS ** 3)
        low = np.zeros_like(inside)
        low[min(len(low) - 1, int(rows[-1] + .45 * len(rows))):] = True
        count['cloth'] += np.bincount(lab[low & inside], minlength=LAB_BINS ** 3)
    out = {}
    for name, c in count.items():
        c = gaussian_filter(c.reshape((LAB_BINS,) * 3), .8).ravel()
        out[name] = (c + 1e-3 * max(c.sum(), 1) / len(c)) / max(c.sum(), 1)
    return out


def colour_classes(im, matte, cls, likely, U):
    """(6,h,w) probabilities without the model: place on the projected head times the person's own colours. Good enough to go on, coarse
    at the hairline; im is a small picture, cls from paint()"""
    h, w = cls.shape
    lab = _bins(cv2.cvtColor(im, cv2.COLOR_BGR2LAB))
    head = cls != 255
    rows = np.where((cls == SEG['face']).any(1))[0]
    size = len(rows) if len(rows) else h // 3                 # height of the face in pixels
    bottom = rows[-1] if len(rows) else h * 2 // 3
    y = np.arange(h)[:, None]
    near = [cv2.GaussianBlur((cls == SEG[k]).astype(np.float32), (0, 0), size * s) for k, s in (('hair', .10), ('face', .035))]
    above = np.clip((bottom - .25 * size - y) / (.2 * size), 0, 1)                      # hair hangs outside of the head, not over the chest
    chest = np.clip((y - bottom) / (.3 * size), 0, 1) * np.ones((1, w))
    place = np.stack([.03 + near[0] + .6 * above * (~head), .02 + near[1], .02 + chest])
    skin = likely['face'][lab]
    p = np.stack([place[0] * likely['hair'][lab], place[1] * skin, place[2] * likely['cloth'][lab]])
    neck = np.clip((y - bottom) / (.06 * size), 0, 1)
    body = (.05 + .5 * neck * (y < bottom + .8 * size)) * skin
    p = np.concatenate([p, body[None]])
    p = np.stack([cv2.GaussianBlur(np.log(q + 1e-12).astype(np.float32), (0, 0), max(1, 5 * U * w / 2160)) for q in p])
    p = np.exp(p - p.max(0))
    p /= p.sum(0)
    person = matte.astype(np.float32) / 255
    out = np.zeros((6, h, w), np.float32)
    out[SEG['bg']] = 1 - person
    for k, name in enumerate(('hair', 'face', 'cloth', 'body')):
        out[SEG[name]] = p[k] * person
    return out


def finish_classes(im, matte, p, file):
    """probabilities at quarter size -> class picture at full size, its borders on the edges of the picture and never outside the matte"""
    U = max(im.shape[:2]) / 3840
    big = np.stack([guided(im, q, 24 * U, 1e-3) for q in p[1:]])
    out = big.argmax(0).astype(np.uint8) + 1
    out[matte < 128] = 0
    cv2.imwrite(file, out)


def _class_job(a):
    """one frame through the class model (runs in its own process)"""
    picture, matte_file, head, file = a
    im = cv2.imread(picture)
    finish_classes(im, cv2.imread(matte_file, 0), model_classes(im, head), file)


def _colour_job(a):
    """one frame through the fallback (runs in its own process)"""
    picture, matte_file, cam, likely, V, F, cls, file = a
    im = cv2.imread(picture)
    matte = cv2.imread(matte_file, 0)
    h, w = im.shape[0] // 4, im.shape[1] // 4
    small = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
    ms = cv2.resize(matte, (w, h), interpolation=cv2.INTER_AREA)
    p = colour_classes(small, ms, paint(V, F, cls, cam, w, h), likely, max(im.shape[:2]) / 3840)
    finish_classes(im, matte, p, file)


def classes(P, clip, frames, cams, heads, V, ict):
    """class pictures work/seg/<clip>/ for the frames of one clip. cams = {frame: camera}, heads = {frame: (x, y, face height)}"""
    kinds = (('full', 'jpg'), ('mask', 'png'), ('seg', 'png'))
    files = {i: [P.w(folder, clip, f'{i:05d}.{end}') for folder, end in kinds] for i in frames}
    if os.path.exists(CLASS_MODEL):
        with pool(min(4, WORKERS)) as run:
            list(run.map(_class_job, [(files[i][0], files[i][1], heads.get(i), files[i][2]) for i in frames], chunksize=4))
        return 'model'
    F = tris(ict['f'][ict['mat'] <= 1])
    F = F[(F < NSKIN).all(1)]
    cls, _ = generic_classes(ict)
    views = []
    for i in [i for i in frames if i in cams][::max(1, len(cams) // 16)]:
        im = cv2.resize(cv2.imread(files[i][0]), None, fx=.125, fy=.125, interpolation=cv2.INTER_AREA)
        h, w = im.shape[:2]
        matte = cv2.resize(cv2.imread(files[i][1], 0), (w, h), interpolation=cv2.INTER_AREA)
        views.append((im, matte, paint(V, F, cls, cams[i], w, h)))
    likely = learn_colours(views)
    jobs = [(files[i][0], files[i][1], cams[i], likely, V[:NSKIN], F, cls[:NSKIN], files[i][2]) for i in frames if i in cams]
    with pool(min(4, WORKERS)) as run:
        list(run.map(_colour_job, jobs, chunksize=4))
    return 'colour'
