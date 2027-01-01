#include <math.h>
#include <stdlib.h>

/* z-buffer rasteriser. v: n*3 floats (pixel x, pixel y, depth > 0), f: m*3 vertex numbers.
   Out: ids (triangle or -1), bary (2 floats per pixel: perspective-correct weights of corners 1 and 2), depth. */

static int low(float a, float b, float c) {
    return (int)floorf(fminf(a, fminf(b, c)));
}

static int high(float a, float b, float c) {
    return (int)ceilf(fmaxf(a, fmaxf(b, c)));
}

void raster(const float *v, const int *f, int m, int W, int H, int *ids, float *bary, float *depth) {
    for (long i = 0; i < (long)W * H; i++) {
        ids[i] = -1;
        depth[i] = 1e30f;
    }
    for (int t = 0; t < m; t++) {
        const float *a = v + 3 * f[3 * t], *b = v + 3 * f[3 * t + 1], *c = v + 3 * f[3 * t + 2];
        if (a[2] <= 0 || b[2] <= 0 || c[2] <= 0) continue;
        float area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
        if (fabsf(area) < 1e-12f) continue;
        int x0 = low(a[0], b[0], c[0]), x1 = high(a[0], b[0], c[0]);
        int y0 = low(a[1], b[1], c[1]), y1 = high(a[1], b[1], c[1]);
        if (x0 < 0) x0 = 0;
        if (y0 < 0) y0 = 0;
        if (x1 > W - 1) x1 = W - 1;
        if (y1 > H - 1) y1 = H - 1;
        for (int y = y0; y <= y1; y++) {
            for (int x = x0; x <= x1; x++) {
                float px = x + .5f, py = y + .5f;
                float w0 = ((b[0] - px) * (c[1] - py) - (b[1] - py) * (c[0] - px)) / area;
                float w1 = ((c[0] - px) * (a[1] - py) - (c[1] - py) * (a[0] - px)) / area;
                float w2 = 1 - w0 - w1;
                if (w0 < -1e-5f || w1 < -1e-5f || w2 < -1e-5f) continue;
                float z = 1 / (w0 / a[2] + w1 / b[2] + w2 / c[2]);
                long k = (long)y * W + x;
                if (z < depth[k]) {
                    depth[k] = z;
                    ids[k] = t;
                    bary[2 * k] = w1 / b[2] * z;
                    bary[2 * k + 1] = w2 / c[2] * z;
                }
            }
        }
    }
}
