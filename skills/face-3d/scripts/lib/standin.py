"""An invented person for tests: random ICT identity, painted skin, cameras on three arcs. No real face is needed to try the whole skill.
    face3d.py selftest [--only STEPS] [--keep DIR]   every step against the known truth
    face3d.py selftest --clips DIR                   three short films of the stand-in, one of them bad on purpose"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2
import numpy as np
from scipy.spatial import cKDTree
from anatomy import IRIS_Z
from bind import bind
from core import normals, project, raster, tris, umeyama
from project import CACHE, EYE_L, EYE_R, GUMS, NSKIN, SEG, TEETH_LO, TEETH_UP, Cams, Project, shoulder, srgb, stamp, write_json, yaw_pitch

W, H, F0 = 1080, 1920, 1520.
SKIN = [.42, .24, .17]                                        # linear colour of the painted skin
ENAMEL = [.62, .55, .45]
IRIS = [.10, .06, .03]
SUN = np.array([.35, .5, .79])
RECIPES = dict(
    calm={},
    smile=dict(mouthSmile=.8, cheekSquint=.4),
    grin=dict(mouthSmile=1, jawOpen=.25, mouthUpperUp=.4, cheekSquint=.6),
    angry=dict(browDown=.9, mouthPress=.4, noseSneer=.3),
    surprised=dict(browInnerUp=.9, browOuterUp=.9, eyeWide=.7, jawOpen=.5),
    shut=dict(eyeBlink=1))


# ---------- the person ----------
def person(ict, seed=7):
    """identity numbers and the points of the invented head"""
    a = np.random.default_rng(seed).normal(0, .55, 100) * np.linspace(1, .4, 100)
    return a, ict['v'] + np.einsum('k,kvc->vc', a, ict['I']).astype(float)


def noise(X, f, seed):
    """smooth random pattern in space, about f waves per 6 cm, spread 0.7"""
    rng = np.random.default_rng(seed)
    o = np.zeros(len(X))
    for _ in range(24):
        d = rng.normal(size=3)
        d *= f / np.linalg.norm(d)
        o += np.sin(X @ d + rng.uniform(0, 6.3))
    return o / 24 ** .5


def camera(yaw, pitch, dist, clip, idx, f=F0):
    """a phone at this angle and distance that looks at the middle of the face"""
    y, p = np.radians([yaw, pitch])
    middle = np.array([0, .5, 2.])
    C = middle + dist * np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])
    z = C - middle
    z /= np.linalg.norm(z)
    x = np.cross([0, 1, 0], z)
    x /= np.linalg.norm(x)
    R = np.stack([x, np.cross(z, x), z])
    return dict(R=R, t=-R @ C, f=f, k1=-.03, cx=W / 2 + 7., cy=H / 2 - 11., w=W, h=H, clip=clip, idx=idx)


def dense(points):
    """a chain of points, each gap filled with two more (the last one runs back to the first)"""
    return [points * (1 - u) + np.roll(points, -1, 0) * u for u in (0, .33, .66)]


def paint(ict, V):
    """linear colour and class (project.SEG) of every vertex"""
    n = len(V)
    g = ict['v']
    lm = g[ict['lm']]
    number = np.arange(n)
    col = np.tile(SKIN, (n, 1)).astype(float)
    cls = np.full(n, SEG['face'])
    cls[9409:] = SEG['body']
    hair = (g[:, 1] > 8.6 - .25 * np.clip(g[:, 2], 0, 9)) | (g[:, 2] < -1.5)
    hair &= (g[:, 1] > -4) & (number < NSKIN)
    hair &= ~((abs(g[:, 0]) > 6.8) & (g[:, 1] < 4) & (g[:, 2] > -3))                    # ears
    hair &= ~((g[:, 2] > 5) & (g[:, 1] < 8.3))                                          # forehead
    col[hair] = [.03, .02, .015]
    cls[hair] = SEG['hair']
    col[GUMS] = [.35, .10, .09]
    col[TEETH_UP] = col[TEETH_LO] = ENAMEL
    col[EYE_L] = col[EYE_R] = [.6, .57, .55]
    for s in (EYE_L, EYE_R):
        c = V[s].mean(0)
        r = np.hypot(V[s][:, 0] - c[0], V[s][:, 1] - c[1])
        front = V[s][:, 2] > c[2]
        q = np.arange(s.start, s.stop)
        col[q[front & (r < .6)]] = IRIS
        col[q[front & (r < .22)]] = .004
    brow = cKDTree(np.concatenate(dense(lm[17:22]) + dense(lm[22:27]))).query(g)[0] < .38
    col[brow & (number < 9409)] = [.07, .045, .03]
    upper = (lm[48:55] + lm[[60, 61, 62, 62, 62, 63, 64]]) / 2
    lower = (lm[55:60] + lm[[65, 66, 66, 66, 67]]) / 2
    lip = cKDTree(np.concatenate([upper, lower])).query(g)[0] < .32
    col[lip & (number < 9409)] = [.36, .13, .11]
    return col, cls


def shoot(ict, V, c, col, cls, tri):
    """one photo: picture (BGR), matte, class picture"""
    i, b, _ = raster(project(V, c), tri, W, H)
    m = i >= 0
    t = tri[i[m]]
    w = np.concatenate([1 - b[m].sum(1, keepdims=True), b[m]], 1)

    def mixed(A):
        """values of the points, mixed for every pixel"""
        return (A[t] * w[..., None]).sum(1)

    N = mixed(normals(V, tri))
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    X0 = mixed(ict['v'].astype(float))
    light = .35 + .55 * np.clip(N @ SUN, 0, 1)
    grain = 1 + .10 * noise(X0, 9, 1) + .10 * noise(X0, 28, 2) + .12 * noise(X0, 70, 3)
    im = np.full((H, W, 3), .55)
    im[m] = np.clip(mixed(col) * grain[:, None], 0, 1) * light[:, None] * 1.25
    im = (srgb(shoulder(im))[..., ::-1] * 255 + .5).astype(np.uint8)
    s = np.zeros((H, W), np.uint8)
    s[m] = cls[t[np.arange(len(t)), w.argmax(1)]]
    return cv2.GaussianBlur(im, (0, 0), .7), (m * 255).astype(np.uint8), s


def moves(ict):
    """offsets of every expression of the stand-in"""
    ex = [str(x) for x in ict['ex']]
    E = ict['E'].astype(float)
    out = {}
    for name, recipe in RECIPES.items():
        D = np.zeros_like(E[0])
        for n, v in recipe.items():
            D = D + v * (E[ex.index(n)] if n in ex else E[ex.index(n + '_L')] + E[ex.index(n + '_R')])
        out[name] = D
    return out


# ---------- a whole project folder ----------
def make(d):
    """write work/ of a project as if every step had run, and work/truth with what the steps must find again"""
    t0 = time.time()
    os.makedirs(os.path.join(d, 'work'), exist_ok=True)
    clips = {k: dict(file=f'videos/{k}.mp4', role=r, w=W, h=H, fps=30., n=n, transfer='hlg', mirror=False, kind='video')
             for k, r, n in (('c1', 'orbit', 300), ('c3', 'moods', 400))}
    write_json(os.path.join(d, 'project.json'), dict(version=1, name='Stand-in', consent=True, tune={}, clips=clips))
    P = Project(d)
    ict = P.ict()
    a, V = person(ict)
    tri = tris(ict['f'][ict['mat'] <= 7])
    col, cls = paint(ict, V)
    D = moves(ict)
    T, B, _ = bind(os.path.join(CACHE, 'face_landmarker.task'), ict)
    rows = [(camera(y, p, 34, 'c1', k * 5), None)
            for k, (y, p) in enumerate((y, p) for p in (0, -22, 24) for y in np.linspace(-80, 80, 17))]
    for k, m in enumerate(RECIPES):
        rows += [(camera(0, 0, 45, 'c3', k * 60), m), (camera(70, 0, 45, 'c3', k * 60 + 30), m)]
    frames = write_frames(P, ict, V, D, rows, col, cls, tri, T, B)
    write_results(P, ict, a, V, D, tri, cls, T, B, stamp(V))
    write_textures(P, ict, col, cls)
    for k in ('cams', 'head', 'moods', 'hair'):
        shutil.copy(P.w(k + '.npz'), P.w('truth', k + '.npz'))
    pick = [f for f in frames if f['idx'] in (0, 40, 80) and f['clip'] == 'c1']
    pick += [f for f in frames if f['clip'] == 'c3' and f['yaw'] == 0]
    P.sheet('standin', [[P.frame(f['clip'], f['idx'], .25) for f in pick]])
    print(f'stand-in project {P.dir}, {time.time() - t0:.0f} s')
    return P


def ball(X, s):
    """centre and radius of an eyeball: a sphere through the back of the white, without the bulge of the cornea in front"""
    w = X[s][:770]
    back = w[w[:, 2] < np.percentile(w[:, 2], 60)]
    x = np.linalg.lstsq(np.c_[2 * back, np.ones(len(back))], (back ** 2).sum(1), rcond=None)[0]
    return x[:3], float(np.sqrt(x[3] + x[:3] @ x[:3]))


def write_frames(P, ict, V, D, rows, col, cls, tri, T, B):
    """pictures, mattes, classes, landmarks, frames.json, cams.npz"""
    frames = []
    names = [str(n) for n in ict['ex']]
    trk = {c: dict(i=[], p=[], b=[], t=[]) for c in ('c1', 'c3')}
    for c, m in rows:
        X = V + (D[m] if m else 0)
        im, matte, seg = shoot(ict, X, c, col, cls, tri)
        for kind, picture, quality in (('full', im, [1, 95]), ('mask', matte, []), ('seg', seg, [])):
            ending = 'jpg' if kind == 'full' else 'png'
            cv2.imwrite(P.w(kind, c['clip'], f'{c["idx"]:05d}.{ending}'), picture, quality)
        yaw, pitch = yaw_pitch(c)
        frames.append(dict(clip=c['clip'], idx=c['idx'], use=['mood'] if m else ['shape', 'skin', 'outline', 'hair'], yaw=round(yaw, 1),
                           pitch=round(pitch, 1), sharp=1., px_cm=round(c['f'] / 34, 1), hold=c['clip'] == 'c1' and c['idx'] % 40 == 15,
                           mood=m))
        if abs(yaw) >= 62:
            continue
        q = project((X[T] * B[..., None]).sum(1), c)
        iris = [project(ball(V, s)[0] + [0, 0, IRIS_Z], c) for s in (EYE_R,) * 5 + (EYE_L,) * 5]
        q = np.concatenate([q, np.stack(iris)])
        M = np.eye(4)
        M[:3, :3] = c['R']
        M[:3, 3] = c['t']
        r = RECIPES[m] if m else {}
        o = trk[c['clip']]
        o['i'].append(c['idx'])
        o['p'].append(np.stack([q[:, 0] / W, q[:, 1] / H, (q[:, 2] - q[:468, 2].mean()) / 30], 1))
        o['t'].append(M)
        o['b'].append([r.get(n, r.get(n[:-2], 0)) for n in names])
    for c, o in trk.items():
        n = len(o['i'])
        np.savez(P.w('trk', c + '.npz'), i=np.array(o['i'], np.int32), p=np.array(o['p'], np.float32), b=np.array(o['b'], np.float32),
                 t=np.array(o['t'], np.float32), n=np.array(names), faces=np.ones(n, np.int32), sharp=np.ones(n, np.float32))
    moods = {m: dict(clip='c3', idx=k * 60, calm=0, side=['c3', k * 60 + 30], score=.9) for k, m in enumerate(RECIPES) if m != 'calm'}
    write_json(P.w('frames.json'), dict(frames=frames, moods=moods))
    Cams.pack([r[0] for r in rows], np.full(len(rows), .5), [f['hold'] for f in frames]).save(P.w('cams.npz'))
    return frames


def write_results(P, ict, a, V, D, tri, cls, T, B, st):
    """head, moods, points, scan and hair of the stand-in"""
    ex = [str(x) for x in ict['ex']]
    eye, radius = [np.array(x) for x in zip(*[ball(V, s) for s in (EYE_L, EYE_R)])]
    np.savez(P.w('head.npz'), V=V, Vid=V, a=a, stamp=st, trust=np.ones(NSKIN, np.float32), eye_c=eye, eye_r=radius,
             iris_r=np.array([.585, .585]), mp_tri=T, mp_bary=B.astype(np.float32), mp_ok=np.ones(468, bool), cm=1.)
    names = ['neutral'] + [k for k in RECIPES if k not in ('calm', 'shut')]
    n = len(names)
    np.savez_compressed(
        P.w('moods.npz'), stamp=st, names=np.array(names),
        D=np.stack([D['calm' if k == 'neutral' else k] for k in names]).astype(np.float32),
        ex_names=np.array(ex), ex=ict['E'].astype(np.float32), blink_mid=np.zeros((2,) + V.shape, np.float32),
        blink_fix=np.zeros((n,) + V.shape, np.float32), gaze=np.zeros((n, 2, 2), np.float32), source=np.array(['recipe'] * n))
    skin = tri[(tri < NSKIN).all(1)]
    rng = np.random.default_rng(3)
    q = skin[rng.integers(0, len(skin), 30000)]
    b = rng.dirichlet([1, 1, 1], len(q))
    wrong = rng.random(len(q)) < .04
    X = (V[q] * b[..., None]).sum(1) + rng.normal(0, .06, (len(q), 3)) + wrong[:, None] * rng.normal(0, 1., (len(q), 3))
    np.savez(P.w('points.npz'), X=X.astype(np.float32), sd=np.full(len(q), .06, np.float32), nview=np.full(len(q), 5, np.int32))
    bump = np.where(cls[:NSKIN] == SEG['hair'], .5 + .4 * noise(V[:NSKIN], 2, 5), 0) + rng.normal(0, .01, NSKIN)
    np.savez(P.w('scan.npz'), V=V[:NSKIN] + normals(V, tri)[:NSKIN] * bump[:, None], F=skin.astype(np.int32), posed=1., err=.05)
    write_hair(P, V, tri, cls, st)
    P.set_look('standin', skin=SKIN, lip=[.86, .54, .65], hair=dict(bald=False, length=1.2, tint=[1, 1, 1], grey=0.), pupil=.34,
               enamel=ENAMEL, iris=IRIS, sclera=[.58, .60, .62], sh=[[1.2, 1.2, 1.2]] + [[0, 0, 0]] * 8)


def write_hair(P, V, tri, cls, st, n=20000):
    """short strands on the painted hair area"""
    rng = np.random.default_rng(1)
    on = np.where((cls == SEG['hair']) & (np.arange(len(V)) < NSKIN))[0]
    F = tri[np.isin(tri, on).all(1)]
    area = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    t = rng.choice(len(F), n, p=area / area.sum())
    u = np.sort(rng.random((n, 2)), 1)
    b = np.stack([u[:, 0], u[:, 1] - u[:, 0], 1 - u[:, 1]], 1)
    root = (V[F[t]] * b[..., None]).sum(1)
    out = (normals(V, tri)[F[t]] * b[..., None]).sum(1)
    s = np.linspace(0, 1, 12)[None, :, None]
    S = root[:, None] + out[:, None] * (.9 * (1 - np.exp(-3 * s))) + np.array([0, -1.2, .5]) * s ** 2
    width = .009 * (1 - .8 * s[..., 0] ** 2.2) * np.ones((n, 1))
    np.savez(P.w('hair.npz'), stamp=st, P=S.astype(np.float32), W=width.astype(np.float32),
             C0=np.tile([.02, .014, .01], (n, 1)).astype(np.float32), C1=np.tile([.04, .027, .018], (n, 1)).astype(np.float32),
             group=np.zeros(n, np.uint8), tri=F[t].astype(np.int32), bary=b.astype(np.float32))


def write_textures(P, ict, col, cls):
    """plain textures in the final file names"""
    for k, (tile, size) in dict(face=(0, 1024), head=(1, 512)).items():
        q = ict['mat'] == tile
        f, ft = tris(ict['f'][q], ict['ft'][q])
        uv = ict['vt'] - [tile, 0]
        i, b, _ = raster(np.stack([uv[:, 0] * size, (1 - uv[:, 1]) * size, np.ones(len(uv))], 1), ft, size, size)
        m = i >= 0
        w = np.concatenate([1 - b[m].sum(1, keepdims=True), b[m]], 1)
        A = np.tile(SKIN, (size, size, 1))
        A[m] = (col[f[i[m]]] * w[..., None]).sum(1)
        scalp = np.zeros((size, size), np.uint8)
        scalp[m] = ((cls == SEG['hair']).astype(float)[f[i[m]]] * w).sum(1) * 255
        cv2.imwrite(P.w('tex', k + '_albedo.png'), (srgb(A)[..., ::-1] * 255).astype(np.uint8))
        cv2.imwrite(P.w('tex', k + '_normal.png'), np.full((size, size, 3), (255, 128, 128), np.uint8))
        cv2.imwrite(P.w('tex', k + '_rough.png'), np.full((size, size), 143, np.uint8))
        cv2.imwrite(P.w('tex', k + '_scalp.png'), scalp)
    y, x = np.mgrid[:256, :256] / 127.5 - 1
    r = np.hypot(x, y)
    rays = np.array(IRIS) * (1 + .5 * np.sin(24 * np.arctan2(y, x)))[..., None]
    iris = np.where(r[..., None] < .34, .004, rays)
    for s in 'LR':
        cv2.imwrite(P.w('tex', f'iris_{s}.png'), (srgb(iris)[..., ::-1] * 255).astype(np.uint8))
        cv2.imwrite(P.w('tex', f'sclera_{s}.png'), np.full((256, 256, 3), (196, 200, 205), np.uint8))


# ---------- films ----------
def film(file, pictures):
    """write pictures (BGR) as an mp4 with 30 frames per second"""
    source = f'-f rawvideo -pix_fmt bgr24 -s {W}x{H} -r 30 -i -'
    coding = '-c:v libx264 -preset veryfast -crf 14 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709'
    command = ['ffmpeg', '-v', 'error', '-y', *source.split(), *coding.split(), file]
    p = subprocess.Popen(command, stdin=subprocess.PIPE)
    n = 0
    for im in pictures:
        p.stdin.write(im.tobytes())
        n += 1
    p.stdin.close()
    if p.wait():
        raise OSError('ffmpeg could not write ' + file)
    print(f'{file}: {n} frames')


def _picture(job):
    """one picture of the films before a wall; job = (expression, its strength, yaw, pitch, distance). Runs in its own process"""
    mood, u, yaw, pitch, dist = job
    if not _S:
        ict = dict(np.load(os.path.join(CACHE, 'ict.npz')))
        _, V = person(ict)
        wall = np.random.default_rng(5).integers(90, 200, (24, 14, 3), np.uint8)
        _S.update(ict=ict, V=V, D=moves(ict), tri=tris(ict['f'][ict['mat'] <= 7]), paint=paint(ict, V),
                  wall=cv2.resize(wall, (W, H), interpolation=cv2.INTER_CUBIC))
    im, matte, _ = shoot(_S['ict'], _S['V'] + u * _S['D'][mood], camera(yaw, pitch, dist, 'x', 0), *_S['paint'], _S['tri'])
    back = cv2.warpAffine(_S['wall'], np.float32([[1, 0, -yaw * 6], [0, 1, pitch * 6]]), (W, H), borderMode=cv2.BORDER_REFLECT)
    k = cv2.GaussianBlur(matte, (0, 0), 1)[..., None] / 255
    return (im * k + back * (1 - k)).astype(np.uint8)


_S = {}


def moved(im, dx, dy, smear=0):
    """the picture shifted by some pixels, and smeared sideways as by a fast hand"""
    im = cv2.warpAffine(im, np.float32([[1, 0, dx], [0, 1, dy]]), (W, H), borderMode=cv2.BORDER_REFLECT)
    return cv2.blur(im, (smear, 1 + smear // 4)) if smear else im


def clips(folder, seconds=10):
    """good.mp4 (slow way from ear to ear), blurred.mp4 (a fast shaky hand), moods.mp4 (smile, angry, surprised, grin, no closed eyes)"""
    os.makedirs(folder, exist_ok=True)

    def way(s):
        """yaw and pitch at the time s = 0..1: from ear to ear and back, once lower and once higher"""
        return 78 * np.sin(2 * np.pi * s), -20 * np.sin(4 * np.pi * s)

    n = seconds * 30
    held = [m for k in ('smile', 'angry', 'surprised', 'grin') for m in ('calm', k)] + ['calm']
    ramp = [1 / 6, 2 / 6, 3 / 6, 4 / 6, 5 / 6, 1]
    with ProcessPoolExecutor(max(1, min(4, os.cpu_count() - 2))) as pool:
        film(os.path.join(folder, 'good.mp4'), pool.map(_picture, [('calm', 0, *way(k / n), 34) for k in range(n)]))
        views = list(pool.map(_picture, [('calm', 0, y, 0, 34) for y in range(-60, 61, 10)]))
        shake = [(views[int(6 + 6 * np.sin(k / 3))], 150 * np.sin(k * 1.7), 90 * np.cos(k * 1.3), 61) for k in range(120)]
        film(os.path.join(folder, 'blurred.mp4'), (moved(*x) for x in shake))
        faces = {(m, u): None for m in held for u in ramp}
        for key, im in zip(faces, pool.map(_picture, [(m, u, 0, 0, 45) for m, u in faces])):
            faces[key] = im
        times = [(m, ramp[min(k, 39 - k, 5)]) for m in held for k in range(40)]
        film(os.path.join(folder, 'moods.mp4'), (moved(faces[key], 4 * np.sin(k / 9), 3 * np.cos(k / 7)) for k, key in enumerate(times)))


# ---------- judges ----------
def judge_cameras(P):
    """places and directions of the cameras after one similarity, and the lens"""
    new, true = P.cams(), Cams(P.w('truth', 'cams.npz'))
    both = [(new.row(k), true.get(c, i)) for k, (c, i) in enumerate(zip(new.a['clip'], new.a['idx'])) if true.get(c, i)]
    A = np.array([-a['R'].T @ a['t'] for a, _ in both])
    B = np.array([-b['R'].T @ b['t'] for _, b in both])
    k, Q, t = umeyama(A, B)
    place = np.linalg.norm(k * A @ Q.T + t - B, axis=1)
    turn = [np.degrees(np.arccos(np.clip((np.trace(a['R'] @ Q.T @ b['R'].T) - 1) / 2, -1, 1))) for a, b in both]
    lens = max(abs(a['f'] / b['f'] - 1) for a, b in both)
    drift = np.linalg.norm(A - B, axis=1)
    print(f'   {len(both)} cameras; before the similarity {np.median(drift):.2f} cm, scale {k:.3f}')
    return [('camera place (cm)', float(np.median(place)), .15), ('camera direction (degrees)', float(np.median(turn)), .3),
            ('focal length', lens, .01)]


def judge_head(P):
    """outer face and eyes against the truth"""
    new, true = P.head(), dict(np.load(P.w('truth', 'head.npz')))
    ict = P.ict()
    F = tris(ict['f'][ict['mat'] <= 1])
    N = normals(true['V'], F)[:6706]
    face = np.arange(6706)
    d, i = cKDTree(true['V'][:6706]).query(new['V'][face])
    off = np.abs(((new['V'][face] - true['V'][i]) * N[i]).sum(1))
    eyes = np.linalg.norm(new['eye_c'] - true['eye_c'], axis=1).max()
    return [('outer face (cm)', float(np.median(off)), .06), ('centre of the eyes (cm)', float(eyes), .1)]


def judge_skin(P):
    """colour of the cheeks against the paint"""
    ict = P.ict()
    im = cv2.imread(P.w('tex', 'face_albedo.png'))
    q = ict['v'][ict['lm']]
    cheek = np.concatenate([(q[31] + q[1]) / 2, (q[35] + q[15]) / 2]).reshape(2, 3)
    q = ict['mat'] == 0
    f, ft = tris(ict['f'][q], ict['ft'][q])
    uv = np.full((len(ict['v']), 2), np.nan)
    uv[f.ravel()] = ict['vt'][ft.ravel()]
    out = []
    for c in cheek:
        near = np.linalg.norm(ict['v'] - c, axis=1)
        near[np.isnan(uv[:, 0])] = 99
        pick = uv[np.argsort(near)[:60]] * [im.shape[1], -im.shape[0]] + [0, im.shape[0]]
        u = np.clip(pick.astype(int), 0, im.shape[1] - 1)
        v = im[u[:, 1], u[:, 0], ::-1] / 255.
        out.append(np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4))
    colour = np.concatenate(out).mean(0)
    print('   cheek', colour.round(3), 'painted', SKIN)
    return [('colour of the cheek', float(np.abs(colour / SKIN - 1).max()), .08)]


def judge_moods(P):
    """offsets of the expressions where the truth moves more than a millimetre"""
    new, true = dict(np.load(P.w('moods.npz'))), dict(np.load(P.w('truth', 'moods.npz')))
    names = [str(n) for n in new['names']]
    err = []
    for k, name in enumerate(true['names']):
        if name == 'neutral' or name not in names:
            continue
        a, b = new['D'][names.index(name)][:6706], true['D'][k][:6706]
        m = np.linalg.norm(b, axis=1) > .1
        err.append(float(np.median(np.linalg.norm(a - b, axis=1)[m])))
        print(f'   {name}: {err[-1]:.3f} cm')
    return [('offset of the expressions (cm)', max(err), .08)]


def judge_hair(P):
    """share of the painted hair area that carries hair, share of strands on skin, buried points"""
    ict = P.ict()
    V = np.load(P.w('truth', 'head.npz'))['V']
    F = tris(ict['f'][ict['mat'] <= 1])
    F = F[(F < NSKIN).all(1)]
    _, cls = paint(ict, V)
    z = dict(np.load(P.w('hair.npz')))
    roots = z['P'][z['group'] == 0] if 'group' in z else z['P']
    middle = V[F].mean(1)
    hairy = (cls[F] == SEG['hair']).all(1)
    dense_ = cKDTree(roots[:, 0]).query(middle, k=4)[0][:, 3] < .35
    area = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    near = cKDTree(middle).query(roots[:, 0])[1]
    N = normals(V, F)
    d, i = cKDTree(V[:NSKIN]).query(roots[:, 3:].reshape(-1, 3))
    deep = (((roots[:, 3:].reshape(-1, 3) - V[i]) * N[i]).sum(1) < -.1).mean()
    return [('hair area not covered', float(1 - area[hairy & dense_].sum() / area[hairy].sum()), .10),
            ('strands on bare skin', float((~hairy[near]).mean()), .10), ('buried points', float(deep), .01)]


def judge_pack(P):
    """size of the page"""
    size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(P.p('page')) for f in fs) / 1e6
    return [('page (MB)', size, 40.)]


JUDGES = dict(cameras=judge_cameras, head=judge_head, skin=judge_skin, moods=judge_moods, hair=judge_hair, pack=judge_pack)


def selftest(argv):
    """make the stand-in, let every step find it again, each one starting from the truth of the steps before it"""
    parser = argparse.ArgumentParser(prog='face3d.py selftest')
    parser.add_argument('--only', help='steps, for example cameras,head')
    parser.add_argument('--keep', help='folder for the stand-in project (kept); without it a temporary one is used')
    parser.add_argument('--clips', help='only write the three test films into this folder')
    o = parser.parse_args(argv)
    if o.clips:
        clips(o.clips)
        return 0
    folder = o.keep or os.path.join(CACHE, 'selftest')
    P = make(folder)
    entry = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'face3d.py')
    bad = 0
    lines = []
    for step in (o.only.split(',') if o.only else JUDGES):
        for k in ('cams', 'head', 'moods', 'hair'):
            shutil.copy(P.w('truth', k + '.npz'), P.w(k + '.npz'))
        extra = ['--again'] if step == 'head' else []         # the stand-in is complete, so its head counts as frozen
        r = subprocess.run([sys.executable, entry, step, '--project', P.dir] + extra, capture_output=True, text=True)
        if r.returncode:
            bad += 1
            lines.append(f'FAILED  {step}: the step stopped with code {r.returncode}')
            print('\n'.join((r.stdout + r.stderr).strip().splitlines()[-12:]))
            continue
        for what, value, limit in JUDGES[step](P):
            good = value <= limit
            bad += not good
            lines.append(f'{"ok    " if good else "FAILED"}  {step}: {what} {value:.3f}, limit {limit}')
        print(lines[-1], flush=True)
    if not o.keep:
        shutil.rmtree(folder)
    print('\n'.join(['', 'Self-test on the stand-in (proves the wiring, not the likeness):'] + lines))
    return 1 if bad else 0


if __name__ == '__main__':
    make(sys.argv[1])
