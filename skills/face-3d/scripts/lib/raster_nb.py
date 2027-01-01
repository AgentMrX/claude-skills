"""The z-buffer rasteriser of raster.c in numba, for computers without a C compiler. Same call as the C function, about half as fast."""
import numpy as np
try:
    from numba import njit
except ImportError as e:
    raise SystemExit('No C compiler and no numba. Install one: xcode-select --install (macOS), gcc (Linux) or pip install numba') from e


@njit(cache=True, fastmath=False)
def raster(v, f, w, h, ids, bary, depth):
    """v (n,3) pixel x, y, depth; f (m,3); fills ids, bary (perspective-correct weights of corners 1 and 2) and depth"""
    ids[:] = -1
    depth[:] = 1e30
    for t in range(len(f)):
        a, b, c = v[f[t, 0]], v[f[t, 1]], v[f[t, 2]]
        if a[2] <= 0 or b[2] <= 0 or c[2] <= 0:
            continue
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-12:
            continue
        x0 = max(0, int(np.floor(min(a[0], b[0], c[0]))))
        x1 = min(w - 1, int(np.ceil(max(a[0], b[0], c[0]))))
        y0 = max(0, int(np.floor(min(a[1], b[1], c[1]))))
        y1 = min(h - 1, int(np.ceil(max(a[1], b[1], c[1]))))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px, py = x + .5, y + .5
                w0 = ((b[0] - px) * (c[1] - py) - (b[1] - py) * (c[0] - px)) / area
                w1 = ((c[0] - px) * (a[1] - py) - (c[1] - py) * (a[0] - px)) / area
                w2 = 1 - w0 - w1
                if w0 < -1e-5 or w1 < -1e-5 or w2 < -1e-5:
                    continue
                z = 1 / (w0 / a[2] + w1 / b[2] + w2 / c[2])
                if z < depth[y, x]:
                    depth[y, x] = z
                    ids[y, x] = t
                    bary[y, x, 0] = w1 / b[2] * z
                    bary[y, x, 1] = w2 / c[2] * z
