"""What lies inside the wall of a body and shows on its cut face: an `inlay`, a second tissue with a border of its own (the
pyramids of a kidney, the marrow of a bone, the white matter of a brain); `units`, small like pieces in number (glomeruli,
tubules, air sacs, lobules); and vessels that branch over the face. The face is the plane that the body's cut leaves; the page
draws an inlay by the same rules (assets/runtime/inner.js, the twin of what is measured here). Python standard library only."""
import math
import random

import body as BD
import soft as SF

INLAY = {"name", "part", "material", "limbs", "inset", "pattern", "fibres"}
PATTERNS = {"fibres": "fibre", "lines": "strands", "lobes": "lobes", "sponge": "sponge", "cords": "bundles", "dots": "dots", "plain": None}
UNITS = {"type", "name", "in", "kind", "count", "size", "at", "from", "into", "width", "seed", "material", "clip", "slant", "long"}
MUST = {"type", "name", "in", "kind", "material"}
KINDS = {"knots": "little tangles of a fine vessel", "sacs": "bunches of small bubbles on a stalk", "tubes": "a tube that winds and then runs down and back", "cells": "small fields side by side, each with a dot in its middle", "rods": "fine straight lines that run through a layer from its outer side to its inner one", "dots": "little balls"}
is_num = SF.is_num


# ---------------- the planes that a cut leaves ----------------
LIFT = 0.02         # how far before the cut face small pieces and vessels lie, by the size of the body


class Face:
    """a flat side of a cut: a point of it, two ways along it, the way out of what stays, and where it ends"""

    def __init__(self, o, u, v, n, room):
        self.o, self.u, self.v, self.n, self.room = o, u, v, n, room       # room: ((u from, to), (v from, to)), None for open

    def at(self, a, b, up=0.0):
        return tuple(self.o[k] + a * self.u[k] + b * self.v[k] + up * self.n[k] for k in range(3))

    def lifted(self, h):
        return Face(self.at(0.0, 0.0, h), self.u, self.v, self.n, self.room)

    def flat(self, p):
        q = tuple(p[k] - self.o[k] for k in range(3))
        return tuple(sum(q[k] * w[k] for k in range(3)) for w in (self.u, self.v, self.n))

    def has(self, a, b, tol=1e-9):
        return all((lo is None or x >= lo - tol) and (hi is None or x <= hi + tol) for x, (lo, hi) in zip((a, b), self.room))


def faces(w):
    """the faces of one cut: two half planes of a wedge [from, to], or the sides of a box {lo, hi}"""
    if isinstance(w, dict):
        out = []
        for k in (2, 0, 1):
            i, j = [(1, 2), (0, 2), (0, 1)][k]
            for x, s in ((w["lo"][k], 1), (w["hi"][k], -1)):
                if x is None or abs(x) > 5e4:
                    continue
                e = lambda q, f=1.0: tuple(f if m == q else 0.0 for m in range(3))
                out.append(Face(e(k, x), e(i), e(j), e(k, float(s)), ((w["lo"][i], w["hi"][i]), (w["lo"][j], w["hi"][j]))))
        return out
    out = []
    for a, s in zip(map(math.radians, w), (1, -1)):
        out.append(Face((0.0, 0.0, 0.0), (math.sin(a), 0.0, math.cos(a)), (0.0, 1.0, 0.0), (s * math.cos(a), 0.0, -s * math.sin(a)), ((0.0, None), (None, None))))
    return out


def faces_no(FS, F):
    """which of these faces looks the same way"""
    return max(range(len(FS)), key=lambda i: sum(a * b for a, b in zip(FS[i].n, F.n)) - abs(sum(a * b for a, b in zip(FS[i].flat(F.o), (0, 0, 1)))) * 1e-3)


def cut_of(sh):
    """what the cut of a body takes away, or None for one that is whole"""
    return BD.CUTS.get(sh.get("clip"))


def grid(F, S, step):
    """(a, b, point) of a face over the room that a body takes"""
    C = [F.flat(q[0]) + (max(q[1], q[3]),) for l in S.limbs for q in l.C]
    lo = [min(q[k] - q[3] for q in C) for k in (0, 1)]
    hi = [max(q[k] + q[3] for q in C) for k in (0, 1)]
    for k in (0, 1):
        lo[k], hi[k] = max(lo[k], F.room[k][0] if F.room[k][0] is not None else -1e9), min(hi[k], F.room[k][1] if F.room[k][1] is not None else 1e9)
    for i in range(int(max(0.0, hi[0] - lo[0]) / step) + 1):
        for j in range(int(max(0.0, hi[1] - lo[1]) / step) + 1):
            a, b = lo[0] + (i + 0.5) * step, lo[1] + (j + 0.5) * step
            if a < hi[0] and b < hi[1]:
                yield a, b, F.at(a, b)


def inside(S, name):
    """how far a point lies outside (above 0) the tissue of a body, without its inlays; or outside one inlay"""
    i = next((i for i, x in enumerate(S.inlays) if x[0] == name), None)
    if i is not None:       # (a later inlay lies over it)
        return lambda p: max([S.inlay(S.inlays[i], p)] + [-S.inlay(x, p) for x in S.inlays[i + 1:]])
    return lambda p: max([S.at(p)] + [-S.inlay(x, p) for x in S.inlays])


def points(d, sh, step):
    """points of an inlay as the reader sees it: on the cut face of its body"""
    host = BD.KNOWN[sh["of"]]
    S, w = BD.solid(d, host), cut_of(host)
    h = next(x for x in S.inlays if x[0] == sh["name"])
    small = min((l.top for l in h[1]), default=0.4 * S.size)
    step = max(min(step, 0.5 * small), S.size / 24)
    key = ("inlay", sh["name"], str(w), round(step, 3))
    if key not in S.pts:
        S.pts[key] = [p for F in faces(w) for _, _, p in grid(F, S, step) if S.inlay(h, p) < 0] if w else []
    return S.pts[key]


class Flat:
    """the cut face of a body as a surface to run over (tissue.py, tree): vessels of a wall that has been cut open"""

    def __init__(self, S, F):
        self.S, self.F, self.f = S, F, S.at

    def at(self, p):
        a, b, _ = self.F.flat(p)
        for k, v in enumerate((a, b)):
            lo, hi = self.F.room[k]
            v = max(v, lo) if lo is not None else v
            v = min(v, hi) if hi is not None else v
            a, b = (v, b) if k == 0 else (a, v)
        return self.F.at(a, b), self.F.n

    def off(self, p):
        """is this place no tissue: in a hollow, or outside?"""
        return self.S.at(p) > -0.02 * self.S.size


def nearest(S, w, p):
    """the face of a cut that a point lies nearest to"""
    return min(faces(w), key=lambda F: abs(F.flat(p)[2]) + (0 if F.has(*F.flat(p)[:2]) else 1e3))


# ---------------- inlays as written ----------------
def inlay_ok(R, path, h, limb_ok, by):
    if not isinstance(h, dict) or set(h) - INLAY or not {"name", "material"} <= set(h) or not ("limbs" in h or "inset" in h):
        R.err(path, "an inlay is {\"name\", \"material\"} with `limbs` (its own shape), or `inset` (the body's shape, so much smaller), and may have part and pattern", "{\"name\": \"marrow\", \"inset\": 0.4, \"material\": \"fat\"} or {\"name\": \"pyramids\", \"material\": \"muscle\", \"limbs\": [{\"path\": [...], \"radius\": [1.6, 0.3]}, ...]}.")
        return False
    if "inset" in h and not (is_num(h["inset"]) and h["inset"] >= 0):
        R.err(path + "/inset", "inset is how far inside the body's outside the inlay begins", "A number, 0 or more: how thick the layer round it is.")
        return False
    if "pattern" in h and h["pattern"] not in PATTERNS:
        R.err(path + "/pattern", "pattern is one of %s" % ", ".join(PATTERNS), "What its cut face looks like; without it the tissue's own grain. `lines` run along each limb and meet where it is thin.")
        return False
    BD.fibres_ok(R, path, h)
    L = h.get("limbs", [])
    if not isinstance(L, list) or len(L) > 24 or "limbs" in h and not L:
        R.err(path + "/limbs", "an inlay has 1 to 24 limbs", "One for each piece: eight pyramids are eight limbs of one inlay.")
        return False
    ok = all([limb_ok(R, "%s/limbs/%d" % (path, m), l, by) for m, l in enumerate(L)])
    if ok and any("swells" in l for l in L):
        R.err(path + "/limbs", "the limbs of an inlay do not swell by themselves", "It goes along with the body whose limbs swell.")
        return False
    return ok


def looked(R, d, B):
    """is there something to see of every inlay?"""
    for k, sh in B.items():
        for h in sh.get("inlays") or []:
            if not sh.get("clip"):
                R.err("parts", "the inlay '%s' lies in '%s', which is not cut open" % (h["name"], k), "An inlay shows on the cut face: give the body its cut.")
                continue
            S = BD.solid(d, sh)
            if cut_of(sh) and not points(d, {"of": k, "name": h["name"]}, 0.3 * S.size):
                w = [round(v, 2) for v in S.inlays[[x[0] for x in S.inlays].index(h["name"])][1][0].mid] if h.get("limbs") else None
                R.err("parts", "nothing of the inlay '%s' lies on the cut face of '%s'" % (h["name"], k), "Its limbs have to reach the plane of the cut, inside the body and beside its hollows%s." % ("; the middle of its first limb is %s off that plane" % round(min(abs(F.flat(w)[2]) for F in faces(cut_of(sh))), 2) if w else ""))


# ---------------- small pieces in number ----------------
def spread(cand, n, rnd):
    """n of these places, about evenly far from one another and in no pattern"""
    if len(cand) <= n:
        return cand
    cand = list(cand)
    rnd.shuffle(cand)
    C = [[q[2][k] for q in cand] for k in range(3)]
    lo, hi, best = 0.0, math.dist([min(c) for c in C], [max(c) for c in C]), cand[:n]
    for _ in range(14):
        far, got = (lo + hi) / 2, []
        for q in cand:
            if all(math.dist(q[2], x[2]) >= far for x in got):
                got.append(q)
                if len(got) == n:
                    break
        if len(got) == n:
            lo, best = far, got
        else:
            hi = far
    return best


def ball(F, a, b, r, up=0.0):
    """a small ball as a short thick line"""
    return [(F.at(a, b + r * y, up), r * w) for y, w in ((-1, 0.12), (-0.8, 0.6), (-0.4, 0.92), (0, 1.0), (0.4, 0.92), (0.8, 0.6), (1, 0.12))]


def knot(F, a, b, r, w, rnd):
    """a fine line that winds through a small ball"""
    t0, out = rnd.random() * 6.28, []
    for i in range(27):
        t = i / 26
        q = 0.86 * r * (0.55 + 0.45 * math.sin(2.7 * math.pi * 2 * t + t0))
        out.append((F.at(a + q * math.cos(5 * 2 * math.pi * t + t0), b + q * math.sin(5 * 2 * math.pi * t + t0), 0.5 * r * math.sin(3.3 * 2 * math.pi * t)), w))
    return out


def units(R, d, path, sh, byname):
    """work out the lines of a row of small pieces: [[(point, half its width), ...], ...], one list for each piece"""
    if sh["kind"] not in KINDS:
        R.err(path + "/kind", "unknown kind of units %r" % (sh["kind"],), "One of: %s." % "; ".join("%s (%s)" % q for q in KINDS.items()))
        return None
    home = byname.get(sh["in"]) if isinstance(sh["in"], str) else None
    host = BD.KNOWN.get(home.get("of")) if isinstance(home, dict) and home.get("type") == "inlay" else home
    if not isinstance(host, dict) or host.get("type") != "body" or not host.get("clip"):
        R.err(path + "/in", "nothing cut open is called %r" % (sh["in"],), "Name a body that has a cut, or one of its inlays: the pieces lie on its cut face.")
        return None
    S, w = BD.solid(d, host), cut_of(host)
    size, n, at = sh.get("size", 0.12 * S.size), sh.get("count", 24), sh.get("at")
    if not (is_num(size) and 0 < size < S.size) or not (isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 160) or not is_num(sh.get("width", 0.1)) or not isinstance(sh.get("seed", 1), int):
        R.err(path, "units have a count from 1 to 160 and a size: how far one reaches from its middle", "For example \"count\": 40, \"size\": %.2g." % (0.08 * S.size))
        return None
    f, FS, rnd = inside(S, sh["in"]), faces(w), random.Random("%s/%d" % (sh["name"], sh.get("seed", 1)))
    other = byname.get(sh["from"]) if isinstance(sh.get("from"), str) else None
    if "from" in sh and not (isinstance(other, dict) and other.get("type") == "units" and other.get("_places")):
        R.err(path + "/from", "no units called %r stand before this in the file" % (sh["from"],), "Name the units at whose places these begin (tubes that leave little knots), written before them.")
        return None
    if sh["kind"] == "rods":
        got = rods(R, path, sh, S, FS, f, n, rnd)
        if got:
            sh["_places"], got = got
        return got
    if at is not None:
        P = [BD.loc_of(q) for q in at] if isinstance(at, list) and at and all(isinstance(q, list) and len(q) == 3 and all(is_num(v) for v in q) for q in at) else None
        if not P or "from" in sh:
            R.err(path + "/at", "at lists the places of the units themselves", "Points on the cut face; without `at` the build spreads `count` of them.")
            return None
        spots = []
        for i, p in enumerate(P):
            F = nearest(S, w, p)
            a, b, _ = F.flat(p)
            if f(F.at(a, b)) > 0:
                R.err("%s/at/%d" % (path, i), "this place lies outside '%s'" % sh["in"], "Move it into that tissue, on the cut face.")
                return None
            spots.append((F, (a, b), F.at(a, b)))
    elif other:
        spots = other["_places"]
    else:
        step = max(0.6 * size, S.size / 40)
        near = {"cells": 0.9, "dots": 0.8, "knots": 1.6}.get(sh["kind"], 1.0) * size
        cand = [(F, (a, b), p) for F in FS for a, b, p in grid(F, S, step) if f(p) < -near]
        if not cand:
            R.err(path + "/size", "no place on the cut face of '%s' takes a piece of size %g" % (sh["in"], size), "Make them smaller.")
            return None
        spots = spread(cand, n, rnd)
        if len(spots) < n:
            R.warn(path + "/count", "only %d of the %d units find room" % (len(spots), n), "Make them smaller or ask for fewer.")
    into = byname.get(sh["into"]) if isinstance(sh.get("into"), str) else None
    if "into" in sh and not (isinstance(into, dict) and into.get("type") == "inlay" and into.get("of") == host["name"]) or "into" in sh and sh["kind"] != "tubes":
        R.err(path + "/into", "`into` names an inlay of the same body, into which tubes run down", "The tubules of a kidney: \"kind\": \"tubes\", \"from\": \"glomeruli\", \"into\": \"pyramids\".")
        return None
    ways = next((x for x in S.inlays if into and x[0] == sh["into"]), None)
    lines, r = [], sh.get("width", 0.22 * size) / 2
    FS = [f.lifted(LIFT * S.size) for f in FS]         # before the inlays that lie on the face
    spots = [(FS[faces_no(FS, F)], ab, p) for F, ab, p in spots]
    for k, (F, (a, b), p) in enumerate(spots):
        one = []
        if sh["kind"] == "dots":
            one = [ball(F, a, b, size)]
        elif sh["kind"] == "knots":
            one = [knot(F, a, b, size, min(r, 0.2 * size), rnd)]
        elif sh["kind"] == "cells":
            turn, m = rnd.random(), 6
            ring = [(F.at(a + 0.92 * size * (0.9 + 0.2 * rnd.random()) * math.cos((i + turn) * 2 * math.pi / m), b + 0.92 * size * (0.9 + 0.2 * rnd.random()) * math.sin((i + turn) * 2 * math.pi / m)), 0.3 * r) for i in range(m)]
            one = [ring + ring[:1], ball(F, a, b, 0.16 * size)]
        elif sh["kind"] == "sacs":
            t = rnd.random() * 6.28
            one = [[(F.at(a - 1.0 * size * math.cos(t) * u, b - 1.0 * size * math.sin(t) * u), 0.14 * size) for u in (1.0, 0.5, 0.0)]]
            for i in range(7):
                q, e = (0.0, 0.0) if i == 6 else (0.55 * size, t + (i + 0.5 - 3) * 1.02)
                one.append(ball(F, a + (q + 0.12 * size) * math.cos(e), b + (q + 0.12 * size) * math.sin(e), 0.33 * size * (0.88 + 0.24 * rnd.random())))
        else:
            one = [tube(F, S, ways, (a, b), size, r, rnd, f, bool(other))]
        lines.append(one)
    sh["_places"] = spots
    return lines


def rods(R, path, sh, S, FS, f, n, rnd):
    """lines that run side by side across a layer, square to its outer side (or slanting by so many degrees): the rods of enamel, the
    tubules of dentin, the fibres that tie a root to its bone. (their middles, their lines), or None"""
    slant, most = sh.get("slant", 0), sh.get("long", 4 * S.size)
    if {"at", "from", "into"} & set(sh) or not (is_num(slant) and abs(slant) <= 75) or not (is_num(most) and most > 0):
        R.err(path, "rods run through the whole layer that `in` names: they have a count, a width, a `slant` of -75 to 75 degrees, and `long`, how far they go in at most", "{\"type\": \"units\", \"kind\": \"rods\", \"in\": \"enamel\", \"count\": 90, \"width\": 0.05, ...}. They begin at the outer side of that layer.")
        return None
    h, r, cand = S.size / 45, sh.get("width", 0.035 * S.size) / 2, []
    t = math.radians(slant)

    def out(F, a, b):
        """the way out of the body from a place of the face, along the face"""
        g = [S.out(F.at(a + h / 3, b)) - S.out(F.at(a - h / 3, b)), S.out(F.at(a, b + h / 3)) - S.out(F.at(a, b - h / 3))]
        L = math.hypot(*g)
        return (g[0] / L, g[1] / L) if L > 1e-9 else None
    for F in FS:
        for a, b, p in grid(F, S, h):
            if -2.5 * h < f(p) < 0:
                g = out(F, a, b)
                if g and f(F.at(a + 1.6 * h * g[0], b + 1.6 * h * g[1])) >= 0:       # one step further out is another tissue
                    cand.append((F, (a, b), p))
    lines, mids, deep = [], [], sorted(S.out(p) for _, _, p in cand)
    if deep and deep[len(deep) // 2] > -0.1 * S.size:            # a layer that reaches the outside: none begins at a hollow or an inlay further in
        cand = [q for q in cand if S.out(q[2]) > -0.25 * S.size]
    for F, (a, b), _ in spread(cand, n, rnd):
        g = out(F, a, b)
        P, was = [(a + 0.8 * h * g[0], b + 0.8 * h * g[1]), (a, b)], None
        for _ in range(400):
            g = out(F, a, b)
            if not g:
                break
            v = (-(g[0] * math.cos(t) - g[1] * math.sin(t)), -(g[0] * math.sin(t) + g[1] * math.cos(t)))
            if was and v[0] * was[0] + v[1] * was[1] < 0.8:        # past the middle of a limb the way out is on the other side
                break
            was = v
            a, b = a + 0.5 * h * v[0], b + 0.5 * h * v[1]
            if f(F.at(a, b)) > 0 or math.dist((a, b), P[0]) > most or not F.has(a, b):
                break
            P.append((a, b))
        if math.dist(P[0], P[-1]) > 2.2 * h:
            Q = [P[round(k * (len(P) - 1) / 6)] for k in range(7)] if len(P) > 7 else P
            G = F.lifted(LIFT * S.size)
            lines.append([[(G.at(*q), r) for q in Q]])
            m = P[len(P) // 2]
            mids.append((F, m, F.at(*m)))
    if not lines:
        R.err(path + "/in", "no line finds its way through '%s' on its cut face" % sh["in"], "It is a layer with an outer side: an inlay by `inset` or by limbs, the body itself round its inlays, or a body `over` another.")
        return None
    if len(lines) < 0.7 * n:
        R.warn(path + "/count", "only %d of the %d rods find room" % (len(lines), n), "Ask for fewer.")
    return mids, lines


def tube(F, S, ways, o, size, r, rnd, f, leaves):
    """a tubule: it winds near where it begins, runs down (along the piece of an inlay it lies nearest to), turns and comes back"""
    a, b = o
    if ways and ways[1]:
        l = min(ways[1], key=lambda l: math.dist(l.C[0][0] if l.C[0][1] > l.C[-1][1] else l.C[-1][0], F.at(a, b)))
        C = l.C if l.C[0][1] > l.C[-1][1] else l.C[::-1]
        A, Z = F.flat(C[0][0]), F.flat(C[-1][0])
        x = (Z[0] - A[0], Z[1] - A[1])
        L = math.hypot(*x) or 1.0
        t, s = (x[0] / L, x[1] / L), (-x[1] / L, x[0] / L)
        side = 0.5 * (rnd.random() - 0.5) + 0.8 * max(-0.75, min(0.75, ((a - A[0]) * s[0] + (b - A[1]) * s[1]) / (C[0][1] or 1.0)))
        deep = 0.35 + 0.4 * rnd.random()
        spot = lambda u, off: (A[0] + t[0] * L * u + s[0] * (side * C[min(len(C) - 1, int(u * (len(C) - 1)))][1] * 0.95 + off), A[1] + t[1] * L * u + s[1] * (side * C[min(len(C) - 1, int(u * (len(C) - 1)))][1] * 0.95 + off))
        down = [spot(u, 0.0) for u in (0.08, 0.5 * deep, deep)]
        back = [spot(deep + 0.04, 1.4 * r), spot(deep, 2.8 * r), spot(0.5 * deep, 2.8 * r), spot(0.05, 2.8 * r)]
    else:
        e = rnd.random() * 6.28
        t, s = (math.cos(e), math.sin(e)), (-math.sin(e), math.cos(e))
        spot = lambda u, off: (a + t[0] * u + s[0] * off, b + t[1] * u + s[1] * off)
        down, back = [spot(1.1 * size, 0.0), spot(1.9 * size, 0.0)], [spot(2.0 * size, 1.4 * r), spot(1.9 * size, 2.8 * r), spot(0.9 * size, 2.8 * r)]
    q = down[0]
    v = (q[0] - a, q[1] - b)
    L = math.hypot(*v) or 1.0
    t, s = (v[0] / L, v[1] / L), (-v[1] / L, v[0] / L)
    wind, near, w0 = [], min(2.2 * size, 0.6 * L), rnd.choice((-1, 1))
    for i in range(1, 15):       # close to its beginning it winds in loops
        u = i / 14
        e = u * 2 * math.pi * 2.6
        q = 0.62 * size * min(1.0, 4 * u, 3 * (1 - u) + 0.25)
        x, y = near * u + q * math.sin(e), w0 * q * (1 - math.cos(e)) * 0.8 * (1 if int(2.6 * u) % 2 else -1)
        wind.append((a + t[0] * x + s[0] * y, b + t[1] * x + s[1] * y))
    P = [(a, b)] + wind + down + back
    return [(F.at(x, y, (0.35 if i % 2 else -0.05) * r), r) for i, (x, y) in enumerate(P)]


def expand(R, d, check_keys):
    """every `units` shape as lines that the page draws; the ones that lie before it in the file may be named by it"""
    byname = {}
    for i, p in enumerate(d["parts"]):
        for sh in p["shapes"]:
            if isinstance(sh, dict) and isinstance(sh.get("name"), str):
                byname.setdefault(sh["name"], sh)
    done = []
    for i, p in enumerate(d["parts"]):
        for j, sh in enumerate(p["shapes"]):
            if not isinstance(sh, dict) or sh.get("type") != "units":
                continue
            path, n0 = "parts/%d/shapes/%d" % (i, j), len(R.errors)
            check_keys(R, path, sh, UNITS, MUST)
            if len(R.errors) > n0:
                continue
            got = units(R, d, path, sh, byname)
            if got is None:
                continue
            host = byname[sh["in"]]
            host = BD.KNOWN[host["of"]] if host["type"] == "inlay" else host
            sh["lines"] = [polar(L) for one in got for L in one]
            sh["on"] = host["name"]
            Q = [q[2] for q in sh["_places"]]
            i = min(range(len(Q)), key=lambda k: sum(sorted(math.dist(Q[k], q) for q in Q)[:5]))
            sh["mid"] = polar([(Q[i], 1)])[0][:3]          # the one that a close-up of them goes to
            done.append(sh)
    for sh in done:
        sh.pop("_places", None)
        for k in ("at", "from", "into", "seed", "clip", "slant", "long"):
            sh.pop(k, None)


def polar(L):
    """a line as the page reads it"""
    out, was = [], None
    for p, w in L:
        phi = math.degrees(math.atan2(p[0], p[2]))
        while was is not None and phi - was > 180:
            phi -= 360
        while was is not None and phi - was < -180:
            phi += 360
        was = phi
        out.append([round(math.hypot(p[0], p[2]), 3), round(p[1], 3), round(phi, 2), round(max(w, 0.004), 3)])
    return out
