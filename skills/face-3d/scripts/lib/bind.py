"""Where MediaPipe's 468 face points lie on the ICT head. Built once at set-up from the two public models; no person is involved."""
import os
import struct
import zipfile
import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree
from core import CACHE, tris, umeyama

# MediaPipe's number for each of the 68 classic landmarks, which ICT-FaceKit lists too
MP68 = [127, 234, 93, 132, 58, 136, 150, 176, 152, 400, 379, 365, 288, 361, 323, 454, 356,
        70, 63, 105, 66, 107, 336, 296, 334, 293, 300, 168, 197, 5, 4, 75, 97, 2, 326, 305,
        33, 160, 158, 133, 153, 144, 362, 385, 387, 263, 373, 380,
        61, 39, 37, 0, 267, 269, 291, 405, 314, 17, 84, 181, 78, 82, 13, 312, 308, 317, 14, 87]


def fields(b):
    """number and value of every field of a protocol buffer message"""
    i = 0

    def varint():
        """the next whole number of a protobuf message, seven bits per byte"""
        nonlocal i
        value = shift = 0
        while True:
            c = b[i]
            i += 1
            value |= (c & 127) << shift
            shift += 7
            if c < 128:
                return value

    while i < len(b):
        key = varint()
        kind = key & 7
        if kind == 0:
            yield key >> 3, varint()
            continue
        if kind not in (1, 2, 5):
            raise ValueError(f'wire type {kind}')
        n = varint() if kind == 2 else 8 if kind == 1 else 4
        yield key >> 3, b[i:i + n]
        i += n


def canonical(task):
    """468 points (cm, x to the picture's right = person's left, y up, z front) from face_landmarker.task"""
    data = zipfile.ZipFile(task).read('geometry_pipeline_metadata_landmarks.binarypb')
    best = None
    for _, message in fields(data):
        if not isinstance(message, bytes):
            continue
        try:
            raw = b''.join(v for k, v in fields(message) if k == 3 and isinstance(v, bytes))
        except (ValueError, IndexError):
            continue
        if len(raw) == 468 * 5 * 4:                           # x, y, z, u, v per point
            best = np.array(struct.unpack(f'<{468 * 5}f', raw)).reshape(468, 5)[:, :3]
    if best is None:
        raise SystemExit('face_landmarker.task has another layout than expected')
    return best


def bind(task, ict):
    """-> tri (468,3) vertex numbers, bary (468,3), distance (468) cm of the bent MediaPipe face from the ICT surface"""
    C = canonical(task)
    V = ict['v'].astype(float)
    F = tris(ict['f'][ict['mat'] == 0])
    T = V[ict['lm']]
    k, Q, t = umeyama(C[MP68], T)
    X = k * C @ Q.T + t
    smooth = np.where(np.arange(68) < 17, .5, .002)           # jaw points are only roughly the same place in both lists
    X = X + RBFInterpolator(X[MP68], T - X[MP68], kernel='thin_plate_spline', smoothing=smooth)(X)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    F = F[(F < 6706).all(1) & (fn[:, 2] > -.4 * np.linalg.norm(fn, axis=1))]
    s = np.array([[a, c, 1 - a - c] for a in np.arange(.05, 1, .15) for c in np.arange(.05, 1 - a, .15)])
    S = np.einsum('bk,fkc->fbc', s, V[F]).reshape(-1, 3)
    d, i = cKDTree(S).query(X)
    return F[i // len(s)], s[i % len(s)], d


def load(ict):
    """tri, bary of the 468 points from the cache; made there when it is missing"""
    f = os.path.join(CACHE, 'mp_ict.npz')
    if not os.path.exists(f):
        tri, bary, dist = bind(os.path.join(CACHE, 'face_landmarker.task'), ict)
        part = f'{f}.{os.getpid()}.npz'
        np.savez(part, tri=tri.astype(np.int32), bary=bary.astype(np.float32), dist=dist.astype(np.float32))
        os.replace(part, f)
    z = np.load(f)
    return z['tri'].astype(int), z['bary'].astype(float)
