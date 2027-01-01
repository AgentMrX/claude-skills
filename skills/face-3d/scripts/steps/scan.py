"""Optional, macOS on Apple silicon only: Apple's Object Capture on the frames of clip 1, laid over our own cameras.
Writes scan.npz (skin of face, ears and neck as a dense mesh). When it is doubtful, nothing is written and the build goes on."""
import json
import os
import shutil
import subprocess
import cv2
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import ba
import detect
from core import normals, project, raster, tris, umeyama
from project import NSKIN, SEG, yaw_pitch

NEEDS = ['cams.npz', 'full', 'mask']
MAKES = ['scan.npz']
HEAD = False
WITHOUT = 'going on without the scan: the shape comes from the measured skin points alone, which is good enough'


def args(parser):
    """options"""
    parser.add_argument('--detail', default='medium', choices=['reduced', 'medium', 'full'], help='medium is right; full only takes longer')
    parser.add_argument('--again', action='store_true', help='run Object Capture again even if its files are there')


def run(P, o):
    """capture, read, align, smooth, judge"""
    out = P.w('scan')
    try:
        clip = longest_orbit(P)
        if o.again:
            shutil.rmtree(out, ignore_errors=True)
        if not os.path.exists(os.path.join(out, 'model.usdz')) and not capture(P, clip, out, o.detail):
            return give_up(P)
        result = align(P, clip, out)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print('  ', e)
        return give_up(P)
    if result is None:
        return give_up(P)
    V, F, posed, err = result
    np.savez(P.w('scan.npz'), V=V.astype(np.float32), F=F.astype(np.int32), posed=posed, err=err)
    draw(P, V, F)


def give_up(P):
    """the scan is an extra: take the old one away and say so"""
    if os.path.exists(P.w('scan.npz')):
        os.remove(P.w('scan.npz'))
    P.warn(WITHOUT)


def longest_orbit(P):
    """the clip with the most solved frames; Object Capture wants one lens and one light"""
    names, count = np.unique(P.first_cams().a['clip'], return_counts=True)
    return str(names[count.argmax()])


def capture(P, clip, out, detail):
    """run Object Capture on all frames of the clip that `cameras` could place"""
    tool = detect.swift_tool('photo')
    reader = detect.swift_tool('usdz')
    if not tool or not reader:
        print('   Object Capture needs macOS on Apple silicon and the Swift compiler (xcode-select --install)')
        return False
    os.makedirs(out, exist_ok=True)
    cams = P.first_cams()
    frames = sorted(int(i) for c, i in zip(cams.a['clip'], cams.a['idx']) if c == clip)
    lines = [f'{i}\t{P.p("work", "full", clip, f"{i:05d}.jpg")}\t{head_only(P, cams, clip, i, out)}' for i in frames]
    with open(os.path.join(out, 'list.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print(f'   Object Capture on {len(frames)} frames of {clip}, 8 to 10 minutes', flush=True)
    r = subprocess.run([tool, os.path.join(out, 'list.txt'), out, detail], capture_output=True, text=True, timeout=3600)
    with open(os.path.join(out, 'log.txt'), 'w', encoding='utf-8') as f:
        f.write(r.stdout + r.stderr)
    if r.returncode:
        print('   Object Capture gave up:', (r.stdout.strip().splitlines() or ['no message'])[-1])
        return False
    return subprocess.run([reader, os.path.join(out, 'model.usdz'), out]).returncode == 0


def head_only(P, cams, clip, i, out):
    """matte of one frame without neck and clothes. They do not turn with the head, and Object Capture falls apart when it sees both"""
    ict = P.ict()
    V = ict['v'].astype(float)[:NSKIN]
    F = tris(ict['f'][ict['mat'] <= 1])
    F = F[(F < NSKIN).all(1)]
    middle = V[F].mean(1)
    low = middle[:, 1] < ba.jaw_line(ict)(middle[:, 2])
    matte = P.mask(clip, i)
    c, q = cams.get(clip, i), .25
    w, h = round(c['w'] * q), round(c['h'] * q)
    ids, _, _ = raster(project(V, c, q), F, w, h)
    seg = cv2.resize(P.seg(clip, i), (w, h), interpolation=cv2.INTER_NEAREST)
    away = (ids >= 0) & low[ids] | (seg == SEG['cloth']) | (seg == SEG['body']) & (ids < 0)
    away = cv2.resize(away.astype(np.uint8), matte.shape[::-1], interpolation=cv2.INTER_NEAREST) > 0
    os.makedirs(os.path.join(out, 'mask'), exist_ok=True)
    file = os.path.join(out, 'mask', f'{i:05d}.png')
    cv2.imwrite(file, np.where((matte > 127) & ~away, 255, 0).astype(np.uint8))
    return file


def turned(q):
    """matrix of a quaternion x, y, z, w"""
    x, y, z, w = np.array(q) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def align(P, clip, out):
    """similarity between the places of its cameras and ours -> mesh in the ICT frame, share of placed frames, error (cm), or None"""
    with open(os.path.join(out, 'poses.json')) as f:
        poses = {int(p['name']): p for p in json.load(f)}
    with open(os.path.join(out, 'list.txt'), encoding='utf-8') as f:
        given = {int(line.split('\t')[0]) for line in f}      # later steps add cameras of frames which Object Capture never saw
    cams = P.first_cams()
    rows = [cams.row(k) for k in range(len(cams)) if cams.a['clip'][k] == clip and int(cams.a['idx'][k]) in given]
    both = [r for r in rows if r['idx'] in poses]
    share = len(both) / max(len(rows), 1)
    if len(both) < 30:
        print(f'   only {len(both)} frames have a place in both')
        return None
    A = np.array([poses[r['idx']]['t'] for r in both], float)
    B = np.array([ba.centre(r) for r in both])
    w = np.ones(len(A))
    for _ in range(5):
        k, Q, t = umeyama(A, B, w)
        e = np.linalg.norm(k * A @ Q.T + t - B, axis=1)
        w = 1 / (1 + (e / max(np.median(e), .02)) ** 2)
    turn = []
    for r in both:
        D = r['R'] @ Q @ turned(poses[r['idx']]['q'])
        turn.append(np.degrees(np.arccos(np.clip((np.trace(D) - 1) / 2, -1, 1))))
    err = float(np.median(e))
    print(f'   {share:.0%} of the frames placed, camera places agree within {err:.2f} cm, directions within {np.median(turn):.2f} degrees')
    if share < .9 or err > .4 or np.median(turn) > 2:
        return None
    judge_sides(P, rows, {r['idx']: x for r, x in zip(both, e)})
    V = np.fromfile(os.path.join(out, 'v.bin'), np.float32).reshape(-1, 3).astype(float)
    F = np.fromfile(os.path.join(out, 'f.bin'), np.uint32).reshape(-1, 3).astype(int)
    V, F = weld(k * V @ Q.T + t, F)
    V = taubin(V, F, 12)
    size = np.ptp(V[np.abs(V[:, 0]) < 15], axis=0)
    if not 12 < size[0] < 60 or size[1] < 15:
        print(f'   the mesh has a strange size: {size.round(0)} cm')
        return None
    return V, F, share, err


def judge_sides(P, rows, off):
    """Object Capture can lose or misplace one side of the head while the numbers of all frames together look good: judge each side alone.
    off: frame number -> distance of its place from ours, cm, for the frames it placed"""
    yaw = np.array([yaw_pitch(r)[0] for r in rows])
    for name, here in (('right', yaw < -35), ('left', yaw > 35)):
        side = [off.get(r['idx']) for r, h in zip(rows, here) if h]
        placed = [x for x in side if x is not None]
        if not side:
            continue
        if len(placed) < .6 * len(side):
            lost = len(side) - len(placed)
            P.warn(f'the scan lost the {name} side of the head: {lost} of {len(side)} frames have no place there. '
                   'Our own skin points fill in. Object Capture is not the same twice: "scan --again" may do better')
        elif np.median(placed) > .8:
            P.warn(f'on the {name} side the scan lies {np.median(placed):.1f} cm beside our cameras: look at that ear in scan.jpg. '
                   'If it stands wrong: "scan --again", or "head --no-scan"')


def weld(V, F):
    """points at the same place (seams of the texture) become one, small loose pieces go"""
    _, first, back = np.unique(np.round(V, 4), axis=0, return_index=True, return_inverse=True)
    V, F = V[first], back.reshape(-1)[F]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
    e = np.concatenate([F[:, :2], F[:, 1:]])
    _, part = connected_components(coo_matrix((np.ones(len(e)), e.T), shape=(len(V),) * 2), False)
    F = F[part[F[:, 0]] == np.bincount(part).argmax()]
    used = np.unique(F)
    place = np.zeros(len(V), int)
    place[used] = np.arange(len(used))
    return V[used], place[F]


def taubin(V, F, rounds):
    """smoothing without shrinking: one step in, a slightly larger step out"""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    W = coo_matrix((np.ones(2 * len(e)), np.concatenate([e, e[:, ::-1]]).T), shape=(len(V),) * 2).tocsr()
    W.data[:] = 1
    W = diags(1 / np.maximum(np.asarray(W.sum(1)).ravel(), 1)) @ W
    for _ in range(rounds):
        V = V + .5 * (W @ V - V)
        V = V - .53 * (W @ V - V)
    return V


def view(V, F, yaw, pitch=0, size=440, half=17., middle=(0, -2, 0)):
    """(points in the picture, visible triangle per pixel, weights) of a parallel view"""
    a, b = np.radians(yaw), np.radians(pitch)
    right = np.array([np.cos(a), 0, -np.sin(a)])
    out = np.array([np.sin(a) * np.cos(b), np.sin(b), np.cos(a) * np.cos(b)])
    up = np.cross(out, right)
    X = (V - np.array(middle)) @ np.stack([right, up, out], 1)
    p = np.stack([size / 2 + X[:, 0] / half * size / 2, size / 2 - X[:, 1] / half * size / 2, 100 - X[:, 2]], 1)
    return p, raster(p, F, size, size)


def clay(V, F, yaw, pitch=0):
    """the mesh as clay from one side"""
    N = normals(V, F)
    _, (ids, bary, _) = view(V, F, yaw, pitch)
    im = np.full((*ids.shape, 3), 30, np.uint8)
    m = ids >= 0
    f = F[ids[m]]
    b = bary[m]
    n = N[f[:, 0]] * (1 - b.sum(1))[:, None] + N[f[:, 1]] * b[:, :1] + N[f[:, 2]] * b[:, 1:]
    a = np.radians(yaw)
    light = np.array([np.sin(a - .6), .6, np.cos(a - .6)]) / np.sqrt(1.36)
    im[m] = (np.clip(.2 + .8 * n @ light, .05, 1)[:, None] * np.array([205, 215, 225])).astype(np.uint8)
    return im


def own_head(P):
    """skin of the finished head, moved back into the frame of the first cameras, where the scan lies"""
    first, last = P.first_cams(), P.cams()
    pairs = [(last.get(first.a['clip'][k], first.a['idx'][k]), first.row(k)) for k in range(len(first))]
    A, B = [np.array([ba.centre(p[i]) for p in pairs if p[0]]) for i in (0, 1)]
    k, Q, t = umeyama(A, B, np.ones(len(A)))
    return k * P.head()['V'][:NSKIN].astype(float) @ Q.T + t


def draw(P, V, F):
    """the scan as clay from five sides with the outline of our own bent head, and laid over two frames"""
    ict = P.ict()
    W = own_head(P) if os.path.exists(P.w('head.npz')) else ict['v'][:NSKIN].astype(float)
    G = tris(ict['f'][ict['mat'] <= 1])
    G = G[(G < NSKIN).all(1)]
    points = np.load(P.w('points.npz'))['X'].astype(float)
    row = []
    for yaw, name in ((-90, 'right side'), (-45, 'half right'), (0, 'front'), (45, 'half left'), (90, 'left side')):
        im = clay(V, F, yaw)
        _, (ids, _, _) = view(W, G, yaw)
        edge = cv2.Canny((ids >= 0).astype(np.uint8) * 255, 50, 100)
        im[edge > 0] = (0, 220, 0)
        cv2.putText(im, name, (8, 20), cv2.FONT_HERSHEY_SIMPLEX, .55, (240, 240, 240), 1, cv2.LINE_AA)
        row.append(im)
    d = cKDTree(V).query(points)[0]
    print(f'   our own skin points lie {np.median(d) * 10:.1f} mm from the scan, 90 % within {np.percentile(d, 90) * 10:.1f} mm')
    P.sheet('scan', [row, over_frames(P, V, F)], 1900)


def over_frames(P, V, F):
    """four frames, the right half of each covered with the scan"""
    cams = P.first_cams()
    N = normals(V, F)
    row = []
    yaw = np.array([yaw_pitch(cams.row(k))[0] for k in range(len(cams))])
    for wanted in (-60, -20, 20, 60):
        c = cams.row(int(np.abs(yaw - wanted).argmin()))
        q = 520 / c['h']
        im = cv2.resize(P.frame(c['clip'], c['idx']), None, fx=q, fy=q, interpolation=cv2.INTER_AREA)
        h, w = im.shape[:2]
        ids, _, _ = raster(project(V, c, q), F, w, h)
        m = (ids >= 0) & (np.arange(w)[None] > w // 2)
        shade = np.clip(N[F[ids[m]]].mean(1) @ c['R'].T @ np.array([.3, .4, .85]), .05, 1)
        im[m] = (shade[:, None] * np.array([205, 215, 225])).astype(np.uint8)
        row.append(im)
    return row
