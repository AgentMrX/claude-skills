"""Shared geometry of face-3d: rasteriser, cameras, mesh operators. Units cm, +x person's left, +y up, +z front."""
import ctypes
import os
import platform
import shutil
import subprocess
import sys
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get('FACE3D_CACHE') or os.path.join(os.path.expanduser('~'), '.cache', 'face-3d')
_lib = None


# ---------- rasteriser ----------
def _raster_lib():
    """the C rasteriser, compiled once into the cache; None when there is no compiler (then raster_nb.py does the same work)"""
    global _lib
    if _lib is None:
        source = os.path.join(HERE, 'raster.c')
        out = os.path.join(CACHE, f'raster_{sys.platform}_{platform.machine()}.so')
        if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(source):
            compiler = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
            if not compiler:
                _lib = False
                return None
            os.makedirs(CACHE, exist_ok=True)
            part = f'{out}.{os.getpid()}'                     # several processes may build at the same time
            subprocess.run([compiler, '-O3', '-shared', '-fPIC', source, '-lm', '-o', part], check=True)
            os.replace(part, out)
        _lib = ctypes.CDLL(out)
    return _lib or None


def raster(p, tri, w, h):
    """p (n,3) = pixel x, pixel y, depth>0. Returns triangle id (h,w) or -1, bary (h,w,2) of corners 1 and 2, depth (h,w)."""
    p = np.ascontiguousarray(p, np.float32)
    tri = np.ascontiguousarray(tri, np.int32)
    ids = np.empty((h, w), np.int32)
    bary = np.empty((h, w, 2), np.float32)
    depth = np.empty((h, w), np.float32)
    lib = _raster_lib()
    if lib is None:
        import raster_nb
        raster_nb.raster(p, tri, w, h, ids, bary, depth)
        return ids, bary, depth

    def address(a):
        """pointer to the numbers of an array, for C"""
        return a.ctypes.data_as(ctypes.c_void_p)

    lib.raster(address(p), address(tri), len(tri), w, h, address(ids), address(bary), address(depth))
    return ids, bary, depth


# ---------- cameras: dict(R (3,3), t (3,), f, k1, cx, cy, w, h) ----------
def project(X, c, s=1.0):
    """model points -> pixel x, pixel y, depth; s scales the picture"""
    Y = X @ c['R'].T + c['t']
    d = -Y[..., 2]
    a = Y[..., 0] / d
    b = Y[..., 1] / d
    D = 1 + c['k1'] * (a * a + b * b)
    return np.stack([(c['cx'] + c['f'] * D * a) * s, (c['cy'] - c['f'] * D * b) * s, d], -1)


def rays(px, c):
    """pixels (n,2) -> camera centre (3,), unit directions (n,3) in the model frame"""
    x = (px[:, 0] - c['cx']) / c['f']
    y = -(px[:, 1] - c['cy']) / c['f']
    u, v = x.copy(), y.copy()
    for _ in range(5):
        D = 1 + c['k1'] * (u * u + v * v)
        u, v = x / D, y / D
    r = np.stack([u, v, -np.ones_like(u)], 1) @ c['R']
    return -c['R'].T @ c['t'], r / np.linalg.norm(r, axis=1, keepdims=True)


# ---------- meshes ----------
def tris(q, *more):
    """quads padded with -1 -> triangles; the same split for arrays that run along"""
    k = q[:, 3] >= 0
    r = [np.concatenate([a[:, :3], a[k][:, [0, 2, 3]]]) for a in (q,) + more]
    return r if more else r[0]


def normals(V, F):
    """unit normal per vertex, large triangles count more"""
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    o = np.zeros_like(V)
    for k in range(3):
        np.add.at(o, F[:, k], n)
    return o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-12)


def umeyama(A, B, w=None):
    """similarity k,Q,t with B ~ k*A@Q.T + t; w = weight per point"""
    w = np.ones(len(A)) if w is None else w
    w = w / w.sum()
    ma, mb = w @ A, w @ B
    U, s, Vt = np.linalg.svd(((B - mb) * w[:, None]).T @ (A - ma))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    Q = U @ D @ Vt
    k = np.trace(np.diag(s) @ D) / (w @ ((A - ma) ** 2).sum(1))
    return k, Q, mb - k * Q @ ma


class Bend:
    """Smooth displacement on a mesh: min sum W|u-T|^2 M + ell^4 |lap u|^2 / M. ell = length in cm below which the surface acts stiff."""

    def __init__(s, V, F):
        """cotangent Laplacian and area per vertex of the mesh"""
        n = len(V)
        I, J, W = [], [], []
        M = np.zeros(n)
        for a, b, c in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
            e = V[F[:, a]] - V[F[:, c]]
            f = V[F[:, b]] - V[F[:, c]]
            cross = np.linalg.norm(np.cross(e, f), axis=1)
            w = np.clip((e * f).sum(1) / np.maximum(cross, 1e-9), 0, 20) / 2
            I += [F[:, a], F[:, b]]
            J += [F[:, b], F[:, a]]
            W += [w, w]
            np.add.at(M, F[:, c], cross / 6)
        A = sp.coo_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), (n, n)).tocsr()
        s.L = sp.diags(np.asarray(A.sum(1)).ravel()) - A
        s.M = np.maximum(M, 1e-4 * np.median(M[M > 0]))
        s.n = n

    def solve(s, W, T, u=0.0, ell=0.5, hold=1e-3, extra=None, rhs_extra=0.0):
        """W (n,) weights per cm2, T (n,3) wanted move from now, u (n,3) move so far, ell scalar or (n,).
        extra: sparse (n,n) added to the left side, rhs_extra (n,3) to the right side"""
        e = np.broadcast_to(np.asarray(ell, float), (s.n,))
        K = s.L.T @ sp.diags(e ** 4 / s.M) @ s.L
        H = K + sp.diags((W + hold) * s.M)
        r = (W * s.M)[:, None] * T - K @ np.broadcast_to(u, T.shape) - hold * s.M[:, None] * u + rhs_extra
        if extra is not None:
            H = H + extra
        return splu(H.tocsc(), permc_spec='MMD_AT_PLUS_A', options=dict(SymmetricMode=True)).solve(np.asarray(r))
