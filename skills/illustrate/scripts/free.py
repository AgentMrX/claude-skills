"""Solids placed freely in space: a file with "space": "xyz" writes every place as [x, y, z], x to the right, y up and z toward
the reader, however the thing stands. Each `solid` names a form (a box, a plan with a depth, a turned shape, a rod, a tube, a
lens, a spring, a ball, a gear wheel) with the sizes a person would measure. Here they become a few plain pieces, each with a
place of its own, and all other points of the file are written in the machine's own [r, s, phi]; so labels, steps, close-ups
and the checks work on them as on any other shape. The page draws the same pieces (assets/runtime/solid.js, the twin of what is
measured here). Python standard library only."""
import math
import re
import sys

import drivers as DR
import expand as EX
import forms as FM
import gearing as GE
import joint as JT
import moves as MV
import position as PO
import soft as SF
import solids as SO

NAMED = {"right": (1.0, 0.0, 0.0), "left": (-1.0, 0.0, 0.0), "up": (0.0, 1.0, 0.0), "down": (0.0, -1.0, 0.0), "front": (0.0, 0.0, 1.0), "back": (0.0, 0.0, -1.0)}
FORMS = {"box": ({"at", "size", "round", "wall", "open", "holes"}, {"at", "size"}),
         "plan": ({"at", "outline", "depth", "holes", "round", "curved", "bevel", "wall", "open"}, {"at", "outline", "depth"}),
         "turned": ({"at", "profile", "curved", "holes"}, {"at", "profile"}),
         "rod": ({"from", "to", "radius", "bore", "ends", "holes"}, {"from", "to", "radius"}),
         "tube": ({"path", "radius", "bore", "bend"}, {"path", "radius"}),
         "lens": ({"at", "radius", "edge", "front", "back"}, {"at", "radius", "edge"}),
         "spring": ({"from", "to", "radius", "turns", "wire", "ends"}, {"from", "to", "radius", "turns", "wire"}),
         "ball": ({"at", "radius", "holes"}, {"at", "radius"}),
         "belt": ({"around", "width", "thick"}, {"around", "width"}),
         "chain": ({"around", "width"}, {"around"}),
         "iris": ({"at", "radius", "opening", "blades", "depth"}, {"at", "radius", "opening", "blades"}),
         "gear": ({"at", "teeth", "radius", "tooth", "depth", "bore"}, {"at", "teeth", "radius", "depth"}),
         "crown": ({"at", "teeth", "radius", "tooth", "width", "depth", "bore", "both"}, {"at", "teeth", "radius", "depth"}),
         "ring": ({"at", "teeth", "radius", "tooth", "depth", "rim"}, {"at", "teeth", "radius", "depth"}),
         "bevel": ({"at", "teeth", "radius", "tooth", "width", "depth", "bore", "cone"}, {"at", "teeth", "radius", "depth"}),
         "worm": ({"from", "to", "radius", "turns", "tooth"}, {"from", "to", "radius", "turns"}),
         "spiral": ({"at", "inner", "radius", "turns", "depth", "thick", "ends"}, {"at", "inner", "radius", "turns", "depth"}),
         "pins": ({"at", "radius", "tall", "wire", "rows", "step", "tune"}, {"at", "radius", "tall", "wire", "rows", "step"}),
         "figures": ({"at", "text", "size", "thick", "radius", "angle", "turned", "rim", "step", "marks"}, {"at", "text", "size"})}
SHARED = {"type", "form", "name", "material", "toward", "spin", "cut", "with", "repeat", "mirror", "loose", "pluck"}
FACES_ON = {"box": "front", "plan": "front", "turned": "up", "lens": "left", "gear": "front", "ball": "up", "iris": "left", "belt": "front", "crown": "front", "ring": "front", "bevel": "front", "spiral": "front", "pins": "right", "figures": "front"}      # toward, when it is not said
MOST = 400          # copies of one solid
APART = {}          # {(part, name): the box that took its other copies away}, for a message (with_box)


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) < 1e5


def triple(v):
    return isinstance(v, list) and len(v) == 3 and all(is_num(x) for x in v)


def plain_name(n):
    """the name as the file writes it: several solids of one part may have the same, and are told apart by a number behind it"""
    return re.sub(r"--\d+$", "", n) if isinstance(n, str) else n


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(v):
    n = math.sqrt(dot(v, v))
    return tuple(x / n for x in v)


def way(v):
    """a direction: one of six words, or [x, y, z]; None when it is neither"""
    if isinstance(v, str):
        return NAMED.get(v)
    return unit(v) if triple(v) and dot(v, v) > 1e-12 else None


def about(p, axis, deg):
    """a point or direction turned about an axis through the origin, anticlockwise as seen from the axis's tip"""
    a = math.radians(deg)
    c, s, d, w = math.cos(a), math.sin(a), dot(p, axis), cross(axis, p)
    return tuple(p[k] * c + w[k] * s + axis[k] * d * (1 - c) for k in range(3))


def basis(w):
    """the two directions an outline is drawn in, across `toward`: x and y for front and back, z and y for right and left, x and z
    for up and down; for a slanting one, level and upward"""
    m = max(range(3), key=lambda k: abs(w[k]))
    if abs(w[m]) > 1 - 1e-9:
        return [((0.0, 0.0, 1.0), (0.0, 1.0, 0.0)), ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0))][m]
    v = unit(tuple((0.0, 1.0, 0.0)[k] - w[1] * w[k] for k in range(3)))
    u = cross(v, w)
    lead = u[0] if abs(u[0]) > 1e-9 else u[2]
    return (u if lead > 0 else tuple(-x for x in u)), v


def reading(w):
    """the two directions of a text on a face that points along w: to the right and up, as one reads it from before that face"""
    if abs(w[1]) > 1 - 1e-9:
        return (1.0, 0.0, 0.0), cross(w, (1.0, 0.0, 0.0))
    v = basis(w)[1]
    return cross(v, w), v


# ---------------- outlines ----------------
def circle(u, v, r, n=48):
    return [[u + r * math.sin(2 * math.pi * k / n), v + r * math.cos(2 * math.pi * k / n)] for k in range(n)]


def area(P):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, P[1:] + P[:1])) / 2


def rounded(P, r):
    """the outline with every corner drawn as an arc of this radius, less where its sides are too short for it"""
    if r <= 0:
        return P
    out, n = [], len(P)
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        p, q = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
        lp, lq = math.hypot(*p), math.hypot(*q)
        if min(lp, lq) < 1e-9:
            continue
        cos = max(-1.0, min(1.0, (p[0] * q[0] + p[1] * q[1]) / (lp * lq)))
        half = math.acos(cos) / 2
        if half > math.radians(86) or half < 1e-3:
            out.append(list(b))
            continue
        t = min(r / math.tan(half), 0.48 * lp, 0.48 * lq)
        A, B = (b[0] + p[0] / lp * t, b[1] + p[1] / lp * t), (b[0] + q[0] / lq * t, b[1] + q[1] / lq * t)
        k, rr = max(2, int(math.ceil((math.pi - 2 * half) / math.radians(12)))), t * math.tan(half)
        m = unit((p[0] / lp + q[0] / lq, p[1] / lp + q[1] / lq, 0.0))
        o = (b[0] + m[0] * rr / math.sin(half), b[1] + m[1] * rr / math.sin(half))
        a0, a1 = math.atan2(A[1] - o[1], A[0] - o[0]), math.atan2(B[1] - o[1], B[0] - o[0])
        d = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        out += [[o[0] + rr * math.cos(a0 + d * j / k), o[1] + rr * math.sin(a0 + d * j / k)] for j in range(k + 1)]
    return out


def inside(P, w):
    """the outline a wall's thickness further in, or None when there is no room for one"""
    n, s, out = len(P), 1 if area(P) > 0 else -1, []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        p, q = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        lp, lq = math.hypot(*p) or 1e-9, math.hypot(*q) or 1e-9
        e, f = (-p[1] / lp * s, p[0] / lp * s), (-q[1] / lq * s, q[0] / lq * s)
        k = max(0.25, 1 + e[0] * f[0] + e[1] * f[1])
        out.append([b[0] + w * (e[0] + f[0]) / k, b[1] + w * (e[1] + f[1]) / k])
    ok = area(out) * s > 0 and all(SO.poly_in(P, *q) and min(SO.seg_d(q[0], q[1], x, y) for x, y in zip(P, P[1:] + P[:1])) > 0.9 * w for q in out)
    return out if ok else None


def outline(R, path, v, what="outline"):
    """an outline as written: points [u, v] and arcs; a list of points, or None with the reason reported"""
    if isinstance(v, list) and any(isinstance(q, list) and q and q[0] == "arc" for q in v):
        v = EX.arcs(R, path, v)
        if not v:
            return None
    if not (isinstance(v, list) and len(v) >= 3 and all(isinstance(q, list) and len(q) in (2, 3) and all(is_num(x) for x in q) for q in v)):
        R.err(path, "an %s is a list of three or more points [u, v]" % what, "Trace it once round. A corner may be an arc: [\"arc\", u, v, radius, from, to].")
        return None
    P = [list(q) for q in v]
    if len(P) > 3 and math.dist(P[0][:2], P[-1][:2]) < 1e-9:
        P.pop()
    return P


def crosses(P):
    n = len(P)
    return next(((i, j) for i in range(n) for j in range(i + 2, n) if (i or j < n - 1) and SO.cross(P[i], P[(i + 1) % n], P[j], P[(j + 1) % n])), None)


def opening(R, path, h):
    """a hole in a plan: an outline, or a round or square one by its place and size"""
    if isinstance(h, list):
        P = outline(R, path, h, "opening")
        return P and [q[:2] for q in P]
    at = h.get("at") if isinstance(h, dict) else None
    if isinstance(at, list) and len(at) == 2 and all(is_num(x) for x in at):
        if is_num(h.get("radius")) and h["radius"] > 0:
            return circle(at[0], at[1], h["radius"])
        s = h.get("size")
        if isinstance(s, list) and len(s) == 2 and all(is_num(x) and x > 0 for x in s):
            return rounded([[at[0] + a * s[0] / 2, at[1] + b * s[1] / 2] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], h.get("round", 0) if is_num(h.get("round", 0)) else 0)
    R.err(path, "a hole is an outline, or {\"at\": [u, v], \"radius\": ...} or {\"at\": [u, v], \"size\": [a, b]}", "Its place is measured as the outline's points are.")
    return None


# ---------------- one form into pieces ----------------
def slab(O, w0, w1, holes=(), bevel=0.0):
    return {"k": "plan", "outline": [q[:2] for q in O], "holes": [[q[:2] for q in h] for h in holes], "w": [w0, w1], "bevel": bevel}


def meeting(H):
    """two openings of one face that overlap, in words, or None: a face can only be drawn round holes that keep apart"""
    for i, a in enumerate(H):
        for b in H[i + 1:]:
            if any(SO.poly_in(b, *q[:2]) for q in a) or any(SO.poly_in(a, *q[:2]) for q in b) or any(SO.cross(p, q, x, y) for p, q in zip(a, a[1:] + a[:1]) for x, y in zip(b, b[1:] + b[:1])):
                return "one reaches from [%.3g, %.3g] to [%.3g, %.3g] about the middle, the other from [%.3g, %.3g] to [%.3g, %.3g]" % tuple(f(q[k] for q in c) for c in (a, b) for f in (min, max) for k in (0, 1))
    return None


def hollow(R, path, O, w0, w1, wall, open_, holes, sharp=None):
    """an outline pulled up to a closed body with a hollow in it: the wall round it, and an end each side (a "low" and a "high"
    one) with holes, or none where it is open"""
    I = inside(O, wall)
    if I is None or w1 - w0 <= (2 - len(open_)) * wall * 1.05:
        rnd = I is None and sharp and inside(sharp, wall) is not None
        if rnd:
            R.err(path + "/round", "the edges are rounded less than the wall is thick (%g), so the hollow would get crossed corners" % wall, "Make `round` larger than `wall`, for example %g, or leave it out; or make the wall thinner than `round`." % (1.5 * wall))
        else:
            R.err(path + "/wall", "a wall of %g leaves no hollow in this body" % wall, "Make it thinner: about a twentieth of its size looks right.")
        return []
    for H in holes.values():
        if meeting(H):
            R.err(path + "/holes", "two holes in one side run into each other: %s" % meeting(H), "Leave a bar of wall between them, or make them one hole.")
            return []
    if any(not SO.poly_in(I, *q) for h in holes.values() for c in h for q in c):
        R.err(path + "/holes", "a hole runs into the walls beside it", "Make it smaller, or move it toward the middle: the hollow reaches from %.3g to %.3g and from %.3g to %.3g about the solid's middle." % tuple(f(q[k] for q in I) for k in (0, 1) for f in (min, max)))
        return []
    return [{"k": "shell", "outline": [q[:2] for q in O], "inner": I, "w": [w0, w1], "wall": wall, "open": sorted(open_), "holes": {e: holes.get(e, []) for e in ("low", "high")}}]


def slabs(g):
    """a hollow body as the wall round it and its two ends, for measuring"""
    if g["k"] != "shell":
        return [g]
    (w0, w1), t, op = g["w"], g["wall"], g["open"]
    return [slab(g["outline"], w0 + (0 if "low" in op else t), w1 - (0 if "high" in op else t), [g["inner"]])] + [slab(g["outline"], a, a + t, g["holes"][e]) for e, a in (("low", w0), ("high", w1 - t)) if e not in op]


SIDES = {"right": (0, 1), "left": (0, -1), "up": (1, 1), "down": (1, -1), "front": (2, 1), "back": (2, -1)}


def box(R, path, sh, w):
    """a box, its size along x, y and z before it is turned: (pieces, toward). Its rounded edges run along `toward`; a hollow one
    can be open, or have holes, in the two sides that face along it"""
    size, wall, rnd = sh["size"], sh.get("wall", 0), sh.get("round", 0)
    if not (triple(size) and min(size) > 0):
        R.err(path + "/size", "size is [x, y, z]: how wide, how high, how deep", "Three numbers above 0.")
        return [], w
    op = sh.get("open", [])
    op = [op] if isinstance(op, str) else op
    hs = sh.get("holes", [])
    if not isinstance(op, list) or not all(isinstance(q, str) and q in SIDES for q in op) or not isinstance(hs, list) or not all(isinstance(h, dict) and h.get("side") in SIDES for h in hs):
        R.err(path + ("/holes" if isinstance(hs, list) and hs else "/open"), "a side is one of %s" % ", ".join(SIDES), "\"open\": \"up\" for a box without a lid; \"holes\": [{\"side\": \"left\", \"at\": [x, y, z], \"radius\": 2}].")
        return [], w
    if (op or hs) and not wall:
        R.err(path + "/wall", "only a hollow box can be open or have holes in its sides", "Write \"wall\": the thickness of its walls. A solid plate with a hole through it is a `plan` with `holes`; a hole drilled into a solid block goes from one point to another: {\"from\": [x, y, z], \"to\": [x, y, z], \"radius\": 0.5}.")
        return [], w
    axes = {SIDES[q][0] for q in op}
    if len(axes) > 1:
        R.err(path + "/open", "a box is open in one side or in two that face each other", "Build it from several solids, or cut a large hole in the other side.")
        return [], w
    axes = axes or {SIDES[h["side"]][0] for h in hs if max(range(3), key=lambda j: abs(w[j])) not in {SIDES[q["side"]][0] for q in hs}}      # (a side with a hole is best one of its ends)
    if axes and (sh.get("toward") is None or op):
        k = min(axes)
        if op and sh.get("toward") is not None and abs(w[k]) < 0.99:
            R.err(path + "/toward", "the open side does not face along `toward`", "Leave `toward` out: a box takes it from its open side.")
            return [], w
        if abs(w[k]) < 0.99:
            w = tuple(float(j == k) for j in range(3))
    k = max(range(3), key=lambda j: abs(w[j]))
    if abs(w[k]) < 0.99:
        R.err(path + "/toward", "a box points along x, y or z", "Turn it with `spin`, in degrees about `toward`: \"toward\": \"front\", \"spin\": 45. For another slant write a `plan`.")
        return [], w
    s = 1 if w[k] > 0 else -1
    U, V = basis(w)
    i, j = [max(range(3), key=lambda q: abs(d[q])) for d in (U, V)]
    hu, hv, hw = size[i] / 2, size[j] / 2, size[k] / 2
    if not rnd and not wall:
        return [{"k": "box", "h": [hu, hv, hw]}], w
    O = rounded([[-hu, -hv], [hu, -hv], [hu, hv], [-hu, hv]], rnd)
    if not wall:
        return [slab(O, -hw, hw, (), min(0.35 * rnd, 0.2 * hw))], w
    holes = {}
    for n, h in enumerate(hs):
        p, at = "%s/holes/%d" % (path, n), h.get("at")
        if not triple(at):
            R.err(p + "/at", "a hole's place is a point [x, y, z] in space", "For example the middle of the lens that sits in it.")
            continue
        if SIDES[h["side"]][0] != k:      # through the wall round it: worked out where the solid stands
            sh.setdefault("_voids", []).append((p, h))
            continue
        q = opening(R, p, {"at": [at[i] - sh["at"][i], at[j] - sh["at"][j]], **{x: h[x] for x in ("radius", "size", "round") if x in h}})
        if q and not all(SO.poly_in(O, *x) for x in q):
            R.err(p, "the hole runs over the edge of its side", "The side reaches from %g to %g and from %g to %g." % (sh["at"][i] - hu, sh["at"][i] + hu, sh["at"][j] - hv, sh["at"][j] + hv))
        elif q:
            holes.setdefault("high" if SIDES[h["side"]][1] * s > 0 else "low", []).append(q)
    return hollow(R, path, O, -hw, hw, wall, {"high" if SIDES[q][1] * s > 0 else "low" for q in op}, holes, [[-hu, -hv], [hu, -hv], [hu, hv], [-hu, hv]] if rnd else None), w


DRILLED = {"from", "to", "radius", "size", "repeat"}


def drilled(R, path, hs, S):
    """holes drilled through a solid from one point to another, in the machine's own frame. A round one has a radius, a square
    one a size: how wide and how high, seen along it"""
    out = []
    for i, h in enumerate(hs):
        p, s, r = "%s/holes/%s" % (path, h.get("_n", i)), h.get("size"), h.get("radius")
        if set(h) - DRILLED - {"_n"} or not triple(h.get("from")) or not triple(h.get("to")) or math.dist(h["from"], h["to"]) < 1e-6 or ("radius" in h) == ("size" in h) or \
                not (is_num(r) and r > 0 if "radius" in h else isinstance(s, list) and len(s) == 2 and all(is_num(x) and x > 0 for x in s)):
            R.err(p, "a hole through a solid goes from one point to another, with a radius, or a size [wide, high]", "{\"from\": [3, 0, 0], \"to\": [3, 7, 0], \"radius\": 0.7}; with \"repeat\": {\"count\": 5, \"step\": [2, 0, 0]} a row of them. Let it begin outside the solid where it is open.")
            continue
        w = unit(tuple(h["to"][k] - h["from"][k] for k in range(3)))
        U, V = basis(w)
        all_ = copies(R, p + "/repeat", h["repeat"], tuple(map(float, h["from"])), (U, V, w)) if "repeat" in h else [(tuple(map(float, h["from"])), (U, V, w))]
        L = math.dist(h["from"], h["to"])
        for at, (U_, V_, W_) in all_ or []:
            if dot(cross(W_, U_), V_) < 0:
                V_ = tuple(-x for x in V_)
            mid = tuple(at[k] + W_[k] * L / 2 for k in range(3))
            out.append({"at": [round(x, 5) for x in S.pt(mid)], "deep": round(L / 2, 5), "axis": [round(x, 6) for x in S.dir(W_)], "u": [round(x, 6) for x in S.dir(U_)], "drilled": True, **({"r": r} if r else {"half": [s[0] / 2, s[1] / 2]})})
    if len(out) > 24:
        R.err(path + "/holes", "%d holes in one solid; at most 24" % len(out), "Draw fewer, larger ones, or let a second solid carry some.")
    return out[:24]


def lining(sh, h):
    """the wall of a drilled hole, as far as it lies in the solid: for each direction round it the stretches [from, to] along the
    hole, and the bottom of a blind one: {"rim", "runs", "caps"}"""
    M, far = sh["places"][0], [distance(g) for g in sh["pieces"]]
    ax, u, D = h["axis"], h["u"], h["deep"]
    v = cross(ax, u)
    if h.get("r"):
        rim = [[b, a] for a, b in circle(0, 0, 1.0002 * h["r"] / math.cos(math.pi / 36), 36)]       # (its sides, not its corners, lie on the hole's edge: the page draws nothing inside that)
    else:
        a, b = [x * 1.0002 for x in h["half"]]
        C = [(-a, -b), (a, -b), (a, b), (-a, b)]
        rim = [[p[0] + (q[0] - p[0]) * k / 9, p[1] + (q[1] - p[1]) * k / 9] for p, q in zip(C, C[1:] + C[:1]) for k in range(9)]
    at = lambda a, b, t: tuple(h["at"][k] + a * u[k] + b * v[k] + t * ax[k] for k in range(3))
    full = lambda a, b, t: (lambda q: any(f(q) <= 1e-7 for f in far))(local(M, at(a, b, t)))

    def edge(f, x, y):       # f holds at x and not at y
        for _ in range(11):
            m = (x + y) / 2
            x, y = (m, y) if f(m) else (x, m)
        return x
    n, runs = 40, []
    for a, b in rim:
        f, L, was, start = lambda t: full(a, b, t), [], False, None
        for i in range(n + 1):
            t = D * (2 * i / n - 1)
            on = f(t)
            if on and not was:
                start = t if i == 0 else edge(f, t, t - 2 * D / n)
            elif was and not on:
                L.append([round(start, 4), round(edge(f, t - 2 * D / n, t), 4)])
            was = on
        if was:
            L.append([round(start, 4), round(D, 4)])
        runs.append(L)
    caps = []
    for t in (-D, D):
        s = t * 1.0002
        if full(0, 0, s):
            caps.append([round(s, 5), [1 if full(a, b, s) else round(edge(lambda k: full(a * k, b * k, s), 0.0, 1.0), 3) for a, b in rim]])
    return {"rim": [[round(a, 4), round(b, 4)] for a, b in rim], "runs": runs, "caps": caps}


def lined(sh, step):
    """points on the walls of the holes drilled through a solid"""
    out = []
    for h in sh.get("voids") or []:
        g = h.get("lining")
        if g:
            v = cross(h["axis"], h["u"])
            put = lambda a, b, t: out.append(tuple(h["at"][k] + a * h["u"][k] + b * v[k] + t * h["axis"][k] for k in range(3)))
            for (a, b), L in list(zip(g["rim"], g["runs"]))[::2]:
                for t0, t1 in L:
                    m = max(1, min(40, int(math.ceil((t1 - t0) / step))))
                    for i in range(m + 1):
                        put(a, b, t0 + (t1 - t0) * i / m)
            for t, K in g["caps"]:
                for (a, b), k in list(zip(g["rim"], K))[::2]:
                    for q in (0.0, 0.5, 1.0):
                        put(a * k * q, b * k * q, t)
    return out


def voids(R, sh, S):
    """holes through the walls round a box, where they are in the machine's own frame"""
    out = []
    for p, h in sh.pop("_voids", []):
        k, sg = SIDES[h["side"]]
        a, b = [j for j in range(3) if j != k]
        s, r = h.get("size"), h.get("radius")
        if not (is_num(r) and r > 0 or isinstance(s, list) and len(s) == 2 and all(is_num(x) and x > 0 for x in s)):
            R.err(p, "a hole has a radius, or a size [a, b]", "The two numbers of a size run along the other two directions, in the order x, y, z.")
            continue
        c, half = list(h["at"]), [r, r] if r else [x / 2 for x in s]
        c[k] = sh["at"][k] + sg * (sh["size"][k] - sh["wall"]) / 2
        if any(abs(h["at"][j] - sh["at"][j]) + w > sh["size"][j] / 2 - sh["wall"] * 0.99 for j, w in ((a, half[0]), (b, half[1]))):
            R.err(p, "the hole runs over the edge of its side", "Make it smaller, or move it toward the middle of that side.")
            continue
        e = lambda j: [round(x, 6) for x in S.dir(tuple(float(i == j) for i in range(3)))]
        out.append({"at": [round(x, 5) for x in S.pt(c)], "deep": round(0.51 * sh["wall"] + 1e-4, 5), "axis": e(k), "u": e(a), **({"r": r} if r else {"half": half})})
    return out


def in_void(q, h):
    d = tuple(q[k] - h["at"][k] for k in range(3))
    if abs(dot(d, h["axis"])) > h["deep"]:
        return False
    u, v = dot(d, h["u"]), dot(d, cross(h["axis"], h["u"]))
    return u * u + v * v < h["r"] ** 2 if h.get("r") else abs(u) < h["half"][0] and abs(v) < h["half"][1]


def free_of(q, h):
    """how far a point in a hole is from the hole's wall"""
    if not h.get("drilled"):
        return 0.5 * min(h.get("r") or 1e9, *(h.get("half") or [1e9]))
    d = tuple(q[k] - h["at"][k] for k in range(3))
    u, v, t = dot(d, h["u"]), dot(d, cross(h["axis"], h["u"])), abs(dot(d, h["axis"]))
    L = h.get("lining") or {}
    end = min([abs(c[0]) - t for c in L.get("caps") or [] if c[0] * dot(d, h["axis"]) >= 0] or [1e9])
    return max(1e-9, min(end, h["r"] - math.hypot(u, v) if h.get("r") else min(h["half"][0] - abs(u), h["half"][1] - abs(v))))


def bulge(r, h, n=8):
    """the points [r, height] of a lens's face, from its edge to the axis: a piece of a ball of this height"""
    if abs(h) < 1e-9:
        return [[0.0, 0.0]]
    R0 = (r * r + h * h) / (2 * abs(h))
    top = math.asin(min(1.0, r / R0))
    return [[R0 * math.sin(top * (1 - k / n)), math.copysign(R0 * math.cos(top * (1 - k / n)) - (R0 - abs(h)), h)] for k in range(1, n + 1)]


def fillet(P, r):
    """a line through points in space with its corners rounded"""
    out = [tuple(P[0])]
    for a, b, c in zip(P, P[1:], P[2:]):
        p, q = [tuple(x[k] - b[k] for k in range(3)) for x in (a, c)]
        lp, lq = math.sqrt(dot(p, p)), math.sqrt(dot(q, q))
        if min(lp, lq) < 1e-9:
            continue
        half = math.acos(max(-1.0, min(1.0, dot(p, q) / (lp * lq)))) / 2
        if half > math.radians(87) or r <= 0:
            out.append(tuple(b))
            continue
        t = min(r / math.tan(max(half, 0.05)), 0.48 * lp, 0.48 * lq)
        A, B = [tuple(b[k] + x[k] / l * t for k in range(3)) for x, l in ((p, lp), (q, lq))]
        for j in range(9):
            u = j / 8
            out.append(tuple((1 - u) ** 2 * A[k] + 2 * u * (1 - u) * b[k] + u * u * B[k] for k in range(3)))
    return out + [tuple(P[-1])]


def pieces(R, path, sh):
    """one solid as written: (its pieces in their own [u, v, w], its place, its u, v and w in space), or None"""
    form, n0 = sh["form"], len(R.errors)
    for k in ("wall", "round", "bevel", "bore", "bend", "tooth"):
        if k in sh and not (is_num(sh[k]) and sh[k] >= 0):
            R.err(path + "/" + k, "should be a number, 0 or more", "Leave it out for none.")
    for k in ("depth", "edge", "wire", "turns") + (("radius",) if form in ("tube", "lens", "spring", "gear", "iris", "crown", "ring", "bevel", "worm", "spiral", "pins") else ()):
        if k in sh and not (is_num(sh[k]) and (sh[k] > 0 or form == "spiral" and k == "turns" and sh[k])):
            R.err(path + "/" + k, "should be a number above 0", "Measure it on the real thing.")
    for k in ("at", "from", "to"):
        if k in sh and not triple(sh[k]):
            R.err(path + "/" + k, "a place is [x, y, z]: right, up, toward the reader", "Three numbers.")
    if "spin" in sh and not is_num(sh["spin"]):
        R.err(path + "/spin", "spin is degrees about `toward`", "Above 0 it turns anticlockwise, as seen with `toward` pointing at you.")
    w = way(sh.get("toward", FACES_ON.get(form, "up")))
    if w is None:
        R.err(path + "/toward", "toward is right, left, up, down, front, back, or a direction [x, y, z]", "It is the way the depth, the turning axis or the lens points.")
    if len(R.errors) > n0:
        return None
    at, got = sh.get("at"), []
    if form == "box":
        got, w = box(R, path, sh, w)
    elif form in ("plan", "gear"):
        if form == "gear":
            z, r = sh["teeth"], sh["radius"]
            if not (isinstance(z, int) and 6 <= z <= 200):
                R.err(path + "/teeth", "a wheel has 6 to 200 teeth", "Count them on the real one; a very fine one may have fewer.")
                return None
            t = sh.get("tooth", 2.1 * r / z)
            O = [[rr * math.sin(a), rr * math.cos(a)] for i in range(z) for f, rr in ((-0.36, r - 0.55 * t), (-0.245, r), (-0.12, r + 0.45 * t), (0.12, r + 0.45 * t), (0.245, r), (0.36, r - 0.55 * t)) for a in [2 * math.pi * (i + f) / z]]
            holes, wall = [circle(0, 0, sh["bore"])] if sh.get("bore") else [], 0
        else:
            O, wall = outline(R, path + "/outline", sh["outline"]), sh.get("wall", 0)
            if O and sh.get("curved"):
                far = min(q[0] for q in O) - 1        # (a soft line keeps off an axis; a plan has none)
                O = [[q[0] + far, q[1]] for q in SF.curve([[q[0] - far] + q[1:] for q in O])]
            if O:
                O = rounded([q[:2] for q in O], sh.get("round", 0))
                bad = crosses(O)
                if bad:
                    R.err(path + "/outline", "the outline crosses itself near [%.3g, %.3g]" % tuple(O[bad[0]]), "Trace it once round without crossing.")
            holes = [opening(R, "%s/holes/%d" % (path, i), h) for i, h in enumerate(sh.get("holes") or [])] if isinstance(sh.get("holes", []), list) else [None]
            ends = [h.get("side") if isinstance(h, dict) else None for h in sh.get("holes") or []] if None not in holes else []
            if any(e is not None and (not wall or not isinstance(e, str) or e not in NAMED or abs(dot(NAMED[e], w)) < 0.7) for e in ends):
                R.err(path + "/holes", "`side` names the end of a hollow plan that a hole is in", "Without it the hole goes through both ends.")
                return None
        if len(R.errors) > n0 or not O or None in holes:
            return None
        h = sh["depth"] / 2
        if wall:
            op = sh.get("open", [])
            op = [op] if isinstance(op, str) else op
            if not isinstance(op, list) or not all(isinstance(q, str) and q in NAMED and abs(dot(NAMED[q], w)) > 0.7 for q in op):
                R.err(path + "/open", "a hollow plan can be open at the end it points to and at the other one", "Its ends face %s." % " and ".join(q for q in NAMED if abs(dot(NAMED[q], w)) > 0.7))
                return None
            got = hollow(R, path, O, -h, h, wall, {"high" if dot(NAMED[q], w) > 0 else "low" for q in op}, {x: [h for h, e in zip(holes, ends) if e is None or (dot(NAMED[e], w) > 0) == (x == "high")] for x in ("high", "low")})
        else:
            if form == "plan" and meeting(holes):
                R.warn(path + "/holes", "two holes run into each other, and the plate is drawn wrong there: %s" % meeting(holes), "Leave a bar between them, or trace them as one outline.")
            got = [slab(O, -h, h, holes, min(sh.get("bevel", 0), 0.45 * sh["depth"]))]
    elif form == "crown":
        got = FM.crown(R, path, sh, slab)
    elif form == "ring":
        got = FM.ring(R, path, sh, slab, circle)
    elif form == "bevel":
        got = FM.bevel(R, path, sh)
    elif form == "worm":
        d = tuple(sh["to"][k] - sh["from"][k] for k in range(3))
        L = math.sqrt(dot(d, d))
        at, w = sh["from"], unit(d) if L > 1e-6 else w
        got = FM.worm(R, path, sh, L)
    elif form == "spiral":
        got = FM.spiral(R, path, sh, slab)
    elif form == "pins":
        sh["_pins"] = FM.pins(R, path, sh, w, basis)
        got = [{"k": "turned", "loop": [[0, 0.0], [sh["wire"], 0.0], [sh["wire"], sh["tall"] + 0.04 * sh["radius"]], [0, sh["tall"] + 0.04 * sh["radius"]]]}] if sh["_pins"] else []
    elif form == "figures":
        got = FM.figures(R, path, sh, w, reading(w), fillet)
    elif form == "iris":
        n, r, a = sh["blades"], sh["radius"], sh["opening"]
        if not (isinstance(n, int) and 5 <= n <= 12) or not is_num(a) or not 0 < a < 0.9 * r:
            R.err(path + "/blades", "an iris has 5 to 12 blades, and an opening smaller than its radius", "Radius 3 with a small opening: \"radius\": 3, \"opening\": 0.9, \"blades\": 7. `opening` is the distance from the middle to a blade's edge.")
            return None
        # each blade: what an edge that passes the opening cuts off a round plate, a little bent, one on top of the other
        t, h = sh.get("depth", 0.12 * r) / n, math.acos(a / r)
        B = [[r * math.sin(h * (1 - 2 * k / 16)), r * math.cos(h * (1 - 2 * k / 16))] for k in range(17)]
        E = [[-r * math.sin(h) * (1 - 2 * k / 8), a + 0.12 * a * (1 - (1 - 2 * k / 8) ** 2)] for k in range(1, 8)]
        turned_ = lambda P, w: [[x * math.cos(w) - y * math.sin(w), x * math.sin(w) + y * math.cos(w)] for x, y in P]
        got = [slab(turned_(B + E, 2 * math.pi * i / n), (i - n / 2) * t, (i - n / 2 + 0.9) * t) for i in range(n)]
    elif form == "turned":
        P = outline(R, path + "/profile", sh["profile"], "profile")
        if P and min(q[0] for q in P) < 0:
            R.err(path + "/profile", "a profile's points are [distance from its axis, way along it], and one distance is below 0", "Trace one half of the section only.")
        elif P:
            P = [q[:2] for q in (SF.curve(P) if sh.get("curved") else P)]
            bad = crosses(P)
            if bad:
                R.err(path + "/profile", "the profile crosses itself near [%.3g, %.3g]" % tuple(P[bad[0]]), "Trace the section once round: out along one side, back along the other.")
            got = [{"k": "turned", "loop": P}]
    elif form == "rod":
        r = sh["radius"] if isinstance(sh["radius"], list) else [sh["radius"]] * 2
        d = tuple(sh["to"][k] - sh["from"][k] for k in range(3))
        L, b = math.sqrt(dot(d, d)), sh.get("bore", 0)
        if len(r) != 2 or not all(is_num(x) and x >= 0 for x in r) or max(r) <= 0 or L < 1e-6 or b >= max(min(r), 1e-9) and b > 0:
            R.err(path + "/radius", "a rod runs from one point to another, with a radius or [at from, at to], and a bore less than that", "For example \"from\": [0, 0, 0], \"to\": [0, 4, 0], \"radius\": 0.5.")
            return None
        at, w = sh["from"], unit(d)
        got = [{"k": "turned", "loop": [[b, 0.0], [r[0], 0.0], [r[1], L], [b, L]]}]
    elif form == "tube":
        P = sh["path"]
        if isinstance(P, list) and any(isinstance(q, dict) for q in P):
            if not all(triple(q) or isinstance(q, dict) and set(q) == {"at", "on"} and triple(q["at"]) and isinstance(q["on"], str) for q in P):
                R.err(path + "/path", "a point that goes with a moving part is {\"at\": [x, y, z], \"on\": \"part id\"}", "A thread from a spool to a lever: \"path\": [[0, 9, 0], {\"at\": [3, 6, 0], \"on\": \"lever\"}].")
                return None
            sh["riders"] = {str(i): q["on"] for i, q in enumerate(P) if isinstance(q, dict)}
            P = [q["at"] if isinstance(q, dict) else q for q in P]
            sh["line"] = {"points": [list(q) for q in P], "bend": sh.get("bend", 2 * sh["radius"])}
        if not (isinstance(P, list) and len(P) >= 2 and all(triple(q) for q in P)):
            R.err(path + "/path", "a path is two or more points [x, y, z]", "The middle line of the pipe or wire.")
            return None
        at, w = [0.0, 0.0, 0.0], (0.0, 0.0, 1.0)
        got = [{"k": "tube", "path": [list(q) for q in fillet(P, sh.get("bend", 2 * sh["radius"]))], "r": sh["radius"], **({"bore": sh["bore"]} if sh.get("bore") else {})}]
        if sh.get("bore", 0) >= sh["radius"]:
            R.err(path + "/bore", "the bore is as wide as the tube", "Make it smaller than the radius, %g." % sh["radius"])
    elif form == "belt":
        A, U_V, t = sh["around"], basis(w), sh.get("thick")
        if not (isinstance(A, list) and 2 <= len(A) <= 6 and all(isinstance(q, dict) and {"at", "radius"} <= set(q) <= {"at", "radius", "on"} and triple(q["at"]) and is_num(q["radius"]) and q["radius"] > 0 for q in A)) or not (is_num(sh["width"]) and sh["width"] > 0) or t is not None and not (is_num(t) and t > 0):
            R.err(path + "/around", "a belt goes round 2 to 6 wheels {\"at\": [x, y, z], \"radius\": r, \"on\": \"part id\"}, and has a width", "The wheel that drives it comes first. `toward` is the way the shafts point; `thick` may be left out.")
            return None
        at = A[0]["at"]
        off = [abs(dot(tuple(q["at"][k] - at[k] for k in range(3)), w)) for q in A]
        if max(off) > 0.5 * sh["width"]:
            R.err(path + "/around/%d/at" % off.index(max(off)), "this wheel lies %.2f beside the first one, and the belt would run askew" % max(off), "Put the middles of all its wheels in one plane across `toward`.")
            return None
        t = t or 0.12 * min(q["radius"] for q in A)
        P2 = [[dot(tuple(q["at"][k] - at[k] for k in range(3)), U_V[j]) for j in (0, 1)] for q in A]
        loops = [GE.hull([(p[0] + x, p[1] + y) for p, q in zip(P2, A) for x, y in circle(0, 0, q["radius"] + e, 72)]) for e in (0.01 * t, t)]
        got = [slab(loops[1], -sh["width"] / 2, sh["width"] / 2, [loops[0]])]
        if all(isinstance(q.get("on"), str) for q in A[:1]):
            sh["runs"] = {"on": A[0]["on"], "r": A[0]["radius"], "thick": t}
    elif form == "chain":          # (gearing.chains has read its wheels, or said what is wrong with them)
        c = sh["around"].get("chain") if isinstance(sh["around"], dict) else None
        if not c:
            return None
        h, half, b = 0.36 * c["pitch"], c["width"] / 2, c["way"]
        ring = [(c["gears"][i], c["turn"][i]) for i in c["order"]]
        loops = [GE.chain_path([(dot(q, c["axes"][0]), dot(q, c["axes"][1]), g["radius"] + s * e) for g, s in ring for q in [tuple(g["at"][k] - c["at"][k] for k in range(3))]], [s for _, s in ring]) for e in (-h, h)]
        got = [slab([list(q) for q in loops[1]["line"]], -half, half, [[list(q) for q in loops[0]["line"]]])]
        sh["runs"] = {"on": c["on"][0], "r": round(b["long"] / c["count"] * c["gears"][0]["teeth"] / (2 * math.pi), 7), "count": c["count"], "width": 1, "rib": [1, 1],
                      "link": [round(b["long"] / c["count"], 5), round(c["width"], 5), round(h, 5)], "line": [[round(v, 5) for v in q] for q in GE.laid(c, sys.modules[__name__])]}
        return got, tuple(map(float, c["at"])), c["axes"]
    elif form == "lens":
        r, e = sh["radius"], sh["edge"] / 2
        f, b = sh.get("front", 0), sh.get("back", 0)
        if not (is_num(f) and is_num(b) and max(abs(f), abs(b)) <= r and sh["edge"] + f + b > 0):
            R.err(path + "/front", "front and back say how far each face bulges out in its middle (below 0: how far it is hollowed)", "A burning glass of radius 3: \"edge\": 0.3, \"front\": 0.6, \"back\": 0.6.")
            return None
        top, low = bulge(r, f), bulge(r, b)
        got = [{"k": "turned", "loop": [[r, -e], [r, e]] + [[x, e + y] for x, y in top] + [[x, -e - y] for x, y in reversed(low)]}]
    elif form == "spring":
        d = tuple(sh["to"][k] - sh["from"][k] for k in range(3))
        L = math.sqrt(dot(d, d))
        if L < 2.05 * sh["wire"] * sh["turns"]:
            R.err(path + "/turns", "%g turns of a wire of radius %g need a length of %.2f, and this spring is %.2f long" % (sh["turns"], sh["wire"], 2.05 * sh["wire"] * sh["turns"], L), "At most %d turns." % max(1, int(L / 2.05 / sh["wire"])))
            return None
        at, w = sh["from"], unit(d)
        got = [{"k": "coil", "r": sh["radius"], "w": [sh["wire"], L - sh["wire"]], "turns": sh["turns"], "wire": sh["wire"]}]
    elif form == "ball":
        r = sh["radius"] if isinstance(sh["radius"], list) else [sh["radius"]] * 3
        if len(r) != 3 or not all(is_num(x) and x > 0 for x in r):
            R.err(path + "/radius", "a ball has one radius, or three: along x, y and z", "Numbers above 0.")
            return None
        U, V = basis(w)
        got = [{"k": "ball", "r": [math.sqrt(sum((d[k] * r[k]) ** 2 for k in range(3))) for d in (U, V, w)]}]
    if len(R.errors) > n0 or not got:
        return None
    U, V = reading(w) if form == "figures" else basis(w) if form != "tube" else ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    a = sh.get("spin", 0)
    if a:
        U, V = about(U, w, a), about(V, w, a)
    return got, tuple(map(float, at)), (U, V, w)


def flipped(p):
    """a piece seen in a mirror that turns its u about (so that its u, v and w are right-handed)"""
    if p["k"] == "plan":
        return dict(p, outline=[[-q[0], q[1]] for q in p["outline"]], holes=[[[-q[0], q[1]] for q in h] for h in p["holes"]])
    if p["k"] == "shell":
        return dict(p, outline=[[-q[0], q[1]] for q in p["outline"]], inner=[[-q[0], q[1]] for q in p["inner"]], holes={e: [[[-q[0], q[1]] for q in h] for h in H] for e, H in p["holes"].items()})
    return dict(p, path=[[-q[0], q[1], q[2]] for q in p["path"]]) if p["k"] == "tube" else p


def copies(R, path, v, at, B):
    """the places of a repeated solid: a row by `step`, or a ring by `round`, or both one after the other"""
    out = [(at, B)]
    for i, q in enumerate(v if isinstance(v, list) else [v]):
        if isinstance(q, dict) and "scatter" in q:
            got = FM.strewn(R, path, q, at, B, way, about) if len(out) == 1 else None
            if not got:
                if len(out) > 1:
                    R.err(path, "a row or a ring is not strewn about as well", "Write {\"scatter\": 40, \"in\": [x, y, z]} alone.")
                return None
            out = got
            continue
        n, w = (q.get("count"), way(q.get("round", "up"))) if isinstance(q, dict) else (None, None)
        if not (isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= MOST) or set(q) - {"count", "step", "round", "about", "angle"} or ("step" in q) == ("round" in q) or "step" in q and not triple(q["step"]) or w is None or not triple(q.get("about", [0, 0, 0])) or not is_num(q.get("angle", 360)):
            R.err(path, "repeat is {\"count\": 5, \"step\": [2, 0, 0]} for a row or {\"count\": 8, \"round\": \"right\", \"about\": [x, y, z]} for a ring, or a list of two of them", "angle: how far round, 360 when it is left out.")
            return None
        if "step" in q:
            out = [(tuple(a[k] + q["step"][k] * j for k in range(3)), b) for a, b in out for j in range(n)]
        else:
            o, full = q.get("about", [0, 0, 0]), q.get("angle", 360)
            turn = [full * j / (n if abs(full) >= 360 else max(1, n - 1)) for j in range(n)]
            out = [(tuple(x + y for x, y in zip(o, about(tuple(a[k] - o[k] for k in range(3)), w, t))), tuple(about(d, w, t) for d in b)) for a, b in out for t in turn]
    if len(out) > MOST:
        R.err(path, "%d copies of one solid; at most %d" % (len(out), MOST), "Draw fewer, a little larger: the reader sees a row, not a number.")
        return None
    return out


def seen_at(v):
    """where the reader stands, in degrees: (how far round, above 0 to the right; how high), or None"""
    v = v if isinstance(v, list) else [v, 14]
    return tuple(map(float, v)) if len(v) == 2 and is_num(v[0]) and is_num(v[1]) and abs(v[0]) <= 85 and 0 <= v[1] <= 50 else None


def alike(d, called):
    """a close-up that names one of several like pieces means all of them"""
    more = {k: ["%s--%d" % (k, n) for n in range(2, c + 1)] for k, (_, c) in called.items() if c > 1}
    for s in d.get("steps") or [] if more and isinstance(d.get("steps"), list) else []:
        L = s.get("lens") if isinstance(s, dict) else None
        for key in ("look", "hide"):
            if isinstance(L, dict) and isinstance(L.get(key), list):
                L[key] = [x for k in L[key] for x in [k] + (more.get(k, []) if isinstance(k, str) else [])]


def stands_by_itself(d):
    """a liquid of the type `contents` stands in its vessel, round the main axis: such a thing is never laid down"""
    return any(isinstance(sh, dict) and sh.get("type") == "contents" for p in d.get("parts") or [] if isinstance(p, dict) and isinstance(p.get("shapes"), list) for sh in p["shapes"])


# ---------------- the file in the machine's own places ----------------
class Space:
    """x, y and z of the file in the machine's own frame. The main axis runs through the middle of the thing: the framing, the
    camera and the turning go by it"""
    def __init__(self, up, middle=(0.0, 0.0, 0.0), lean=0.0):
        self.up, self.o, self.lean = up, middle, lean

    def dir(self, p):
        p = about(p, (0.0, 0.0, 1.0), self.lean) if self.lean else p
        return (p[0], p[1], p[2]) if self.up else (-p[1], p[0], p[2])

    def pt(self, p):
        return self.dir(tuple(p[k] - self.o[k] for k in range(3)))

    def polar(self, p):
        q = self.pt(p)
        return [round(math.hypot(q[0], q[2]), 4), round(q[1], 4), round(math.degrees(math.atan2(q[0], q[2])), 3)]


def local(M, p):
    """a point of the machine as a piece measures it"""
    q = (p[0] - M[9], p[1] - M[10], p[2] - M[11])
    return tuple(M[k] * q[0] + M[3 + k] * q[1] + M[6 + k] * q[2] for k in range(3))


def placed(M, q):
    return tuple(M[3 * k] * q[0] + M[3 * k + 1] * q[1] + M[3 * k + 2] * q[2] + M[9 + k] for k in range(3))


def expand(R, d, check_keys):
    """every solid into its pieces, every other point into [r, s, phi]. Nothing is done to a file without \"space\""""
    P = [p for p in d.get("parts") or [] if isinstance(p, dict) and isinstance(p.get("shapes"), list)]
    cut = d.get("cut") if isinstance(d.get("cut"), dict) else {}
    if "space" not in d:
        for k in ("seen", "lean"):
            if k in d:
                R.err(k, "%s belongs to a file whose places are x, y and z" % k, "Leave it out.")
        for i, p in enumerate(d.get("parts") or []):
            for j, sh in enumerate(p.get("shapes") or [] if isinstance(p, dict) and isinstance(p.get("shapes"), list) else []):
                if isinstance(sh, dict) and sh.get("type") == "solid":
                    R.err("parts/%d/shapes/%d/type" % (i, j), "a solid is placed by x, y and z", "Write \"space\": \"xyz\" in the file; every place in it is then [x, y, z].")
        if "boxes" in cut:
            R.err("cut/boxes", "a box is cut away in a file whose places are x, y and z", "Write \"space\": \"xyz\", or cut by `layers`.")
        if isinstance(d.get("motion"), dict) and "play" in d["motion"] or any(isinstance(s, dict) and "play" in s for s in (d.get("steps") if isinstance(d.get("steps"), list) else [])):
            R.err("motion/play", "play belongs to a file whose places are x, y and z", "Write a quantity of type \"clock\", and let a step `sweep` it.")
        if isinstance(d.get("motion"), dict) and "position" in d["motion"]:
            R.err("motion/position", "a position set by hand belongs to a file whose places are x, y and z", "Here the control is a `drive`.")
        return not R.errors
    if "seen" in d and not (isinstance(d["seen"], str) and d["seen"] in ("left", "right", "front", "above") or seen_at(d["seen"])):
        R.err("seen", "seen is \"left\" (the usual), \"right\", \"front\", \"above\", or how many degrees the reader walks round the thing, -85 to 85", "Choose the side on which the cut lies open: with the near right corner taken away, \"right\". 45 looks from halfway round to the right; [45, 25] from higher up as well (0 to 50).")
        return False
    if d["space"] != "xyz":
        R.err("space", "space is \"xyz\"", "x to the right, y up, z toward the reader. Leave it out for a machine described round its axis.")
        return False
    solids, called, twice, n0 = [], {}, {}, len(R.errors)
    GE.shift(R, d)
    DR.begun(R, d, way)
    GE.mesh(R, d, sys.modules[__name__])
    for i, p in enumerate(d["parts"]):
        for j, sh in enumerate(p.get("shapes") or [] if isinstance(p, dict) and isinstance(p.get("shapes"), list) else []):
            path = "parts/%d/shapes/%d" % (i, j)
            if not isinstance(sh, dict) or sh.get("type") != "solid":
                continue
            if isinstance(sh.get("name"), str):
                k = sh["name"]
                was = called.setdefault(k, [i, 0])
                if was[0] != i:
                    twice.setdefault(k, set()).update("part '%s'" % d["parts"][q].get("id", q) for q in (was[0], i))
                else:
                    was[1] += 1
                    if was[1] > 1:          # like pieces of one part under one name: a label or a close-up means all of them
                        sh["name"] = "%s--%d" % (k, was[1])
            if sh.get("form") not in FORMS:
                R.err(path + "/form", "unknown form %r" % (sh.get("form"),), "Use one of: %s." % ", ".join(FORMS))
                continue
            may, must = FORMS[sh["form"]]
            if not check_keys(R, path, sh, may | SHARED, must | {"type", "form", "material"}):
                continue
            if isinstance(sh.get("holes"), list) and any(isinstance(h, dict) and ("from" in h or sh["form"] in ("turned", "rod", "ball")) for h in sh["holes"]):
                mine = lambda h: isinstance(h, dict) and ("from" in h or sh["form"] in ("turned", "rod", "ball"))
                sh["_drill"] = (path, [dict(h, _n=n_) for n_, h in enumerate(sh["holes"]) if mine(h)])
                sh["holes"] = [h for h in sh["holes"] if not mine(h)]
                if not sh["holes"]:
                    sh.pop("holes")
            got = pieces(R, path, sh)
            if not got:
                continue
            all_ = sh.pop("_pins") if sh["form"] == "pins" else copies(R, path + "/repeat", sh["repeat"], got[1], got[2]) if "repeat" in sh else [got[1:]]
            if sh["form"] == "pins" and "repeat" in sh:
                R.err(path + "/repeat", "pins are set by their `tune`, not by `repeat`", "Say how many `rows` there are and which of them each pin stands in.")
            if "pluck" in sh and not FM.pluck_ok(R, path, sh):
                sh.pop("pluck")
            m = sh.get("mirror")
            if m is not None and m not in ("x", "y", "z"):
                R.err(path + "/mirror", "mirror is \"x\", \"y\" or \"z\": the same again on the other side of 0", "\"mirror\": \"z\" makes the far wall of a pair.")
            if m is not None and sh["form"] == "figures":
                R.err(path + "/mirror", "a text that is mirrored cannot be read", "Write it out a second time, `toward` the other side.")
                continue
            if all_:
                solids.append((p, sh, got[0], all_, m))
    if twice:
        R.err("parts", "%s in more than one part: %s" % ("one name is used" if len(twice) == 1 else "%d names are used" % len(twice), "; ".join("'%s' (%s)" % (k, ", ".join(sorted(v))) for k, v in sorted(twice.items())[:6]) + ("; and more" if len(twice) > 6 else "")), "Give the pieces of each part names of their own: labels and close-ups find a piece by its name. Like pieces of one part may share a name.")
    if len(R.errors) > n0:
        return False
    alike(d, called)
    if not solids and not any(sh for p in P for sh in p["shapes"]):
        return True
    # where the thing lies, so that the main axis can run through its middle
    round_, flesh = any(isinstance(sh, dict) and JT.on_axis(sh) for p in P for sh in p["shapes"]), bool(JT.flesh(d))        # (a shape described round the axis is there: then the axis is where x, y and z are 0)
    lo, hi = [1e9] * 3, [-1e9] * 3
    for p, sh, got, all_, m in solids:
        q = [c for g in got for c in corners(g)]
        for at, B in all_:
            for c in q:
                for k in range(3):
                    v = at[k] + B[0][k] * c[0] + B[1][k] * c[1] + B[2][k] * c[2]
                    for x in (v, -v) if m and "xyz".index(m) == k else (v,):
                        lo[k], hi[k] = min(lo[k], x), max(hi[k], x)
    JT.room(d, lo, hi)
    if "orientation" not in d and (solids or flesh) and hi[0] > lo[0]:
        d["orientation"] = "upright" if hi[1] - lo[1] > 0.95 * (hi[0] - lo[0]) or stands_by_itself(d) else "horizontal"
    up = d.get("orientation") == "upright"
    if not up:         # (nothing that lies has a shadow under it)
        d.pop("floats", None)
    mid = [round((a + b) / 2, 3) for a, b in zip(lo, hi)]
    lean = d.pop("lean", 0)
    if not is_num(lean) or abs(lean) > 45:
        R.err("lean", "lean is degrees, -45 to 45: how far the whole thing is drawn slanting", "\"lean\": 25 lifts its right end: a pen, a key or a screwdriver then goes across the page from corner to corner.")
    elif lean and (round_ or any(isinstance(b, dict) and "front" not in b for b in (cut.get("boxes") or {}).values() if isinstance(cut.get("boxes"), dict))):
        R.err("lean", "a thing that leans is cut by {\"front\": z} only, and made of solids only", "Leave `lean` out, or cut it flat: a box with `from` and `to` stands straight and would run askew through it.")
    if len(R.errors) > n0:
        return False
    S = Space(up, (0.0, 0.0, 0.0) if round_ or lo[0] > hi[0] else tuple(mid) if lean else (mid[0], 0.0, mid[2]) if up else (0.0, mid[1], mid[2]), lean)
    if lean:
        d["_lean"] = lean
    for p, sh, got, all_, m in solids:
        twin = [tuple(tuple(-v[k] if k == "xyz".index(m) else v[k] for k in range(3)) for v in (at, *B)) for at, B in all_] if m else []
        keep = {k: sh[k] for k in ("name", "material", "with", "loose", "ends", "riders", "line", "runs", "winds", "pluck") if k in sh}
        if "_voids" in sh:
            if len(all_) > 1 or m or sh.get("spin"):
                R.err("parts", "the box '%s' has holes in sides that do not face each other, and is repeated, mirrored or turned" % sh.get("name", ""), "Write such a box out by itself, without `repeat`, `mirror` and `spin`.")
            keep["voids"] = voids(R, sh, S)
        if "_drill" in sh:
            if len(all_) > 1 or m:
                R.err(sh["_drill"][0] + "/holes", "'%s' has holes drilled from point to point, and is repeated or mirrored" % sh.get("name", "it"), "Write it out by itself. The holes may be repeated: \"repeat\" in the hole.")
            keep["voids"] = keep.get("voids", []) + drilled(R, *sh["_drill"], S)
        if "cut" in sh:
            keep["clip"] = sh["cut"]
        made = []
        for places in ([(at, *B) for at, B in all_], twin):
            if places:
                own, M = got, []
                turned = dot(cross(places[0][1], places[0][2]), places[0][3]) < 0
                if turned:
                    own = [flipped(g) for g in got]
                for at, U, V, W in places:
                    U, V, W, o = S.dir(tuple(-x for x in U) if turned else U), S.dir(V), S.dir(W), S.pt(at)
                    M.append([round(v, 6) for k in range(3) for v in (U[k], V[k], W[k])] + [round(v, 5) for v in o])
                made.append(dict(keep, type="solid", form=sh["form"], pieces=[tidy(g) for g in own], places=M))
        for h in made[0].get("voids") or []:
            if h.get("drilled"):
                h["lining"] = lining(made[0], h)
        if "runs" in made[0]:
            running(made[0])
        sh.clear()
        sh.update(made[0])
        for k, q in enumerate(made[1:]):
            if q.get("name"):
                q["name"] += "-far"         # (solids.label says where it comes from)
            p["shapes"].append(q)
    for _, _, sh in JT.flesh(d):         # one radius for a whole tied limb: one for each of its points, as the rest of the build has it
        if sh["type"] == "tube" and "tied" in sh and is_num(sh.get("radius")) and "bore" not in sh and isinstance(sh.get("path"), list):
            sh["radius"] = [sh["radius"]] * len(sh["path"])
    JT.place(R, d, S)
    points(R, d, S, check_keys)
    ways(R, d, S, check_keys)
    boxes(R, d, S, check_keys)
    with_box(d)
    return True         # (errors in these three: the rest can still be looked at)


def running(sh):
    """what the page needs to let a belt be seen to run: ribs across its outer side, set along its line"""
    P, M, w = sh["pieces"][0]["outline"], sh["places"][0], sh["pieces"][0]["w"]
    L = sum(math.dist(a, b) for a, b in zip(P, P[1:] + P[:1]))
    if "link" in sh["runs"]:
        sh["runs"]["axis"] = [M[2], M[5], M[8]]
        return
    t = sh["runs"].pop("thick")
    sh["runs"].update(count=max(6, min(90, int(L / max(3.2 * t, 0.012 * L)))), width=round(w[1] - w[0], 5), rib=[round(0.5 * t, 5), round(max(1.1 * t, 0.004 * L), 5)], axis=[M[2], M[5], M[8]])


def tidy(g):
    r = lambda v: [r(x) for x in v] if isinstance(v, (list, tuple)) else {k: r(x) for k, x in v.items()} if isinstance(v, dict) else round(v, 5) if isinstance(v, float) else v
    return {k: r(v) for k, v in g.items()}


def corners(g):
    """the corners of the room a piece takes, in its own measures"""
    if g["k"] == "box":
        b = [(-v, v) for v in g["h"]]
    elif g["k"] == "ball":
        b = [(-v, v) for v in g["r"]]
    elif g["k"] in ("plan", "shell"):
        b = [(min(q[k] for q in g["outline"]), max(q[k] for q in g["outline"])) for k in (0, 1)] + [g["w"]]
    elif g["k"] == "tube":
        b = [(min(q[k] for q in g["path"]) - g["r"], max(q[k] for q in g["path"]) + g["r"]) for k in range(3)]
    else:
        if g.get("teeth"):
            g = dict(g, loop=FM.section(g, math.pi / 2) + g["loop"])
        r, w = (max(q[0] for q in g["loop"]), [q[1] for q in g["loop"]]) if g["k"] == "turned" else (g["r"] + g["wire"], g["w"])
        b = [(-r, r), (-r, r), (min(w), max(w))]
    return [(x, y, z) for x in b[0] for y in b[1] for z in b[2]]


def points(R, d, S, check_keys):
    """labels, flows, marks, moves: all their places into [r, s, phi]"""
    def one(path, v):
        if not triple(v):
            R.err(path, "a place is [x, y, z]: right, up, toward the reader", "Three numbers.")
            return [0, 0, 0]
        return S.polar(v)

    def run(path, L):
        """a line through points, with places between them: straight in space, and so in steps when it is written round an axis"""
        if not isinstance(L, list) or len(L) < 2 or not all(triple(q) for q in L):
            R.err(path, "a path is two or more points [x, y, z]", "Right, up, toward the reader.")
            return L if isinstance(L, list) else []
        out = [S.polar(L[0])]
        for a, b in zip(L, L[1:]):
            n = 6 if len(L) < 12 else 2
            out += [S.polar(tuple(a[k] + (b[k] - a[k]) * i / n for k in range(3))) for i in range(1, n + 1)]
        return out
    lists = lambda k: [(i, v) for i, v in enumerate(d.get(k) or []) if isinstance(v, dict)] if isinstance(d.get(k), list) else []
    for key in ("labels", "names", "boxes"):
        for i, v in lists(key):
            if isinstance(v.get("anchors"), list):
                v["anchors"] = [one("%s/%d/anchors/%d" % (key, i, j), a) for j, a in enumerate(v["anchors"])]
    for i, f in lists("flows"):
        if "path" in f:
            n0 = len(R.errors)
            f["path"] = run("flows/%d/path" % i, f["path"])
            if len(R.errors) > n0:
                f["path"] = [[0, 0, 0], [0, 1, 0]]
            if f.get("kind") == "light":
                f["sharp"] = True
    mo = d.get("motion")
    play = mo.pop("play", None) if isinstance(mo, dict) else None
    if play is not None:
        sec = play.get("seconds") if isinstance(play, dict) and set(play) <= {"seconds"} else None
        if not (is_num(sec) and 1 <= sec <= 30):
            R.err("motion/play", "play is {\"seconds\": 6}: how long the whole round takes, 1 to 30", "It makes a clock that goes from 0 to 1 again and again; `when` of a move reads it.")
            play = None
        else:
            mo["quantities"] = dict({"play": {"type": "clock", "seconds": sec}}, **(mo.get("quantities") or {}))
    if isinstance(mo, dict) and isinstance(mo.get("glow"), dict):       # hot wire glows wherever it is: no place to give
        mo["glow"] = dict({"s": [-9e4, -8e4, 8e4, 9e4], "r": [0, 0.001]}, **{k: v for k, v in mo["glow"].items() if k not in ("s", "r")})
    for i, s in lists("steps"):
        if "play" in s:
            v = s.pop("play")
            if play is None:
                own = next(((k, q) for k, q in ((mo or {}).get("quantities") or {}).items() if isinstance(q, dict) and q.get("type") == "clock"), None) if isinstance(mo, dict) and isinstance(mo.get("quantities"), dict) else None
                if own:
                    R.err("steps/%d/play" % i, "a step follows the clock `play`, and this file has a clock of its own, '%s'" % own[0], "Take '%s' out of motion.quantities, write \"motion\": {\"play\": {\"seconds\": %s}} in its place, and let what goes by it say \"of\": \"play\"." % (own[0], own[1].get("seconds") if is_num(own[1].get("seconds")) else 6))
                else:
                    R.err("steps/%d/play" % i, "there is no clock to follow", "Write \"motion\": {\"play\": {\"seconds\": 6}}.")
            elif is_num(v) and 0 <= v <= 1:
                s.setdefault("hold", {})["play"] = v
            elif isinstance(v, list) and len(v) == 2 and all(is_num(x) and 0 <= x <= 1 for x in v) and v[0] < v[1] and "sweep" not in s:
                s["sweep"] = {"of": "play", "from": v[0], "to": v[1]}
            else:
                R.err("steps/%d/play" % i, "play is the stretch of the clock this step shows, [from, to] between 0 and 1, or the moment it rests at", "For example \"play\": [0.25, 0.45].")
        if isinstance(s.get("lens"), dict) and "eye" not in s["lens"] and isinstance(s["lens"].get("spot"), list):
            s["lens"]["spot"] = one("steps/%d/lens/spot" % i, s["lens"]["spot"])
        n0 = len(R.errors)
        for j, m in enumerate(s.get("marks") or [] if isinstance(s.get("marks"), list) else []):
            if isinstance(m, dict) and m.get("type") == "push":
                m["from"], m["to"] = [one("steps/%d/marks/%d/%s" % (i, j, k), m.get(k)) for k in ("from", "to")]
            elif isinstance(m, dict):
                R.err("steps/%d/marks/%d" % (i, j), "in a file placed by x, y and z a mark is a push", "{\"type\": \"push\", \"from\": [x, y, z], \"to\": [x, y, z]}. A part that swings shows its way in the close-up by itself.")
        if len(R.errors) > n0:
            s.pop("marks")


# ---------------- what moves ----------------
# how a part gets from one moment to the next: the share of the way it has gone at each sixth of the time
HOW = {"soft": lambda u: u * u * (3 - 2 * u), "faster": lambda u: u * u * u, "slower": lambda u: 1 - (1 - u) ** 3}


def when_of(R, path, t, low):
    """the moments of one motion as [moment, place], with the soft and sudden ones written out; None when they are not right"""
    if not isinstance(t, list) or len(t) < 2 or not all(isinstance(q, list) and len(q) in (2, 3) and is_num(q[0]) and is_num(q[1]) and (len(q) == 2 or isinstance(q[2], str) and q[2] in HOW) for q in t):
        R.err(path, "when lists [moment, place]", "For example [[0.3, 0], [0.4, 1], [0.7, 1], [0.8, 0]]. A third member says how it gets there from the moment before: \"faster\" (it speeds up, as a hammer), \"slower\" (it comes to a soft stop) or \"soft\" (both); without one it goes evenly.")
        return None
    for i, q in enumerate(t):
        if not 0 <= q[0] <= 1 or i and q[0] <= t[i - 1][0]:
            R.err("%s/%d" % (path, i), "the moment %g %s" % (q[0], "is outside the round, which goes from 0 to 1" if not 0 <= q[0] <= 1 else "does not come after the one before it, %g" % t[i - 1][0]), "Moments rise from 0 to 1.")
            return None
        if not low <= q[1] <= 1:
            R.err("%s/%d" % (path, i), "the place %g is outside %g to 1" % (q[1], low), "A place is a share of the full speed `turns`: 1 all of it, 0 none, below 0 the other way." if low < 0 else
                  "A place is a share of the way: 0 as you wrote the part, 1 all of `swing` and `slide`. To go further make those larger; to go the other way as well, start from the other end.")
            return None
    out = [[float(t[0][0]), float(t[0][1])]] if len(t[0]) == 3 else [list(t[0])]
    for a, b in zip(t, t[1:]):
        if len(b) == 3:
            out += [[round(a[0] + (b[0] - a[0]) * k / 6, 5), round(a[1] + (b[1] - a[1]) * HOW[b[2]](k / 6), 5)] for k in range(1, 6)]
        out.append(list(b[:2]))
    return out


def motion_of(R, path, mv, S, check_keys, row=None, geo=None):
    """one motion as written: (what it follows or None, [slide, swing or turning as the page plays them]), or None. row, geo:
    what a motion that comes from another part asks for (gearing.compiled)"""
    if any(k in mv for k in GE.LINKS):
        return GE.compiled(R, path, mv, S, sys.modules[__name__], row, geo)
    if not check_keys(R, path, mv, {"by", "when", "swing", "hinge", "slide", "turns", "on", "source"}, set()):
        return None
    if "on" in mv and (mv["on"] is not True or "swing" not in mv or "slide" in mv or "when" not in mv):
        R.err(path + "/on", "\"on\": true lets a `swing` with a `when` go on from where it stands when the round begins again", "{\"when\": [[0, 0], [1, 1]], \"swing\": 90, \"on\": true, \"hinge\": {...}}: a quarter turn further in every round.")
        return None
    h = mv.get("hinge", {})
    if "turns" in mv and ("swing" in mv or "slide" in mv):
        R.err(path + "/turns", "`turns` goes on and on, and `swing` and `slide` go between two places: they are two motions", "Write `move` as a list: [{\"turns\": 1, \"hinge\": {...}}, {\"when\": [...], \"slide\": [...]}].")
        return None
    if not any(k in mv for k in ("swing", "slide", "turns")) or any(k in mv and not is_num(mv[k]) for k in ("swing", "turns")) or "slide" in mv and not triple(mv["slide"]):
        R.err(path, "a part swings (degrees) about a hinge, slides [x, y, z], or turns on and on (`turns`, how many times a second)", "{\"when\": [[0, 0], [0.5, 1]], \"swing\": 45, \"hinge\": {\"at\": [x, y, z], \"toward\": \"front\"}}, {\"by\": \"open\", \"slide\": [0, 3, 0]} or {\"turns\": 0.5, \"hinge\": {...}}; `by` names a quantity, `when` lists moments.")
        return None
    if abs(mv.get("swing", 0)) > 3600 or abs(mv.get("turns", 0)) > 5:
        R.err(path, "a part swings 3600 degrees at most, and turns 5 times a second at most", "Faster than about 2 turns a second the reader sees only a blur.")
        return None
    w = way(h.get("toward", "front")) if isinstance(h, dict) and not set(h) - {"at", "toward"} else None
    if ("swing" in mv or "turns" in mv) and (w is None or not triple(h.get("at"))):
        R.err(path + "/hinge", "a hinge is {\"at\": [x, y, z], \"toward\": a direction}", "The line it turns about: \"front\" for a lever that tips to the right and the left as the reader sees it.")
        return None
    t = when_of(R, path + "/when", mv["when"], -1 if "turns" in mv else 0) if "when" in mv else None
    if "when" in mv and t is None:
        return None
    if "turns" in mv and t is None and "by" not in mv:
        t = [[0, 1], [1, 1]]
    out, more = [], {"when": t} if t else {}
    line = [[round(v, 5) for v in S.pt(h["at"])], [round(v, 6) for v in S.dir(w)]] if "swing" in mv or "turns" in mv else None
    if mv.get("slide"):
        out.append(dict({"way": [round(v, 5) for v in S.dir(mv["slide"])]}, **more))
    if mv.get("swing"):
        out.append(dict({"turn": mv["swing"], "line": line}, **more, **({"on": True} if mv.get("on") else {})))
    if mv.get("turns"):
        out.append(dict({"turns": mv["turns"], "line": line}, **more))
    return mv.get("by"), out


def ways(R, d, S, check_keys):
    """every `move` and `rides` as the page plays them. One motion alone follows a quantity of its own; several, and those of a
    part that rides on another, follow the clock (or the control) together: each has its own moments in it. They are put in
    one row, the outermost first: what carries the part, then its slides, then its turns, about hinges that go along with it"""
    clock = "play" in ((d.get("motion") or {}).get("quantities") or {})
    base, own, n0, begins = "play" if clock else "drive", {}, len(R.errors), {}
    JT.together(R, d)
    P = {p["id"]: (i, p) for i, p in enumerate(d["parts"]) if isinstance(p, dict) and isinstance(p.get("id"), str)}
    GE.tie(R, d, P)
    for i, p in P.values():
        if "fade" in p:
            T = p["fade"]
            if not clock or not isinstance(T, list) or len(T) < 2 or not all(isinstance(q, list) and len(q) == 2 and all(is_num(x) and 0 <= x <= 1 for x in q) for q in T) or any(a[0] >= b[0] for a, b in zip(T, T[1:])):
                R.err("parts/%d/fade" % i, "fade lists [moment, how much of the part shows], both 0 to 1, along the clock `play`", "A key that is drawn out and gone: [[0.8, 1], [0.95, 0], [1, 0]]. What is driven out and starts anew: the same, so that it does not jump back.")
                p.pop("fade")
    done, asked, open_ = {}, set(), []

    def own_of(pid):
        """the motions of one part as written; those that come from another part ask for that one first"""
        if pid in asked:
            return
        asked.add(pid)
        i, p = P[pid]
        path, mv = "parts/%d/move" % i, p.get("move")
        L = mv if isinstance(mv, list) else [mv] if mv is not None else []
        if mv is not None and (not 1 <= len(L) <= 6 or not all(isinstance(m, dict) for m in L)):
            R.err(path, "move is one motion {...}, or a list of up to 6, each with its own `when`", "For example [{\"when\": [[0.1, 0], [0.2, 1]], \"slide\": [2, 0, 0]}, {\"when\": [[0.2, 0], [0.3, 1]], \"swing\": 45, \"hinge\": {...}}].")
            return
        if any(k in m for m in L for k in GE.LINKS):
            if not all(isinstance(q.get("shapes"), list) for _, q in P.values()):
                return
            open_.append(pid)
        got = [motion_of(R, "%s/%d" % (path, k) if isinstance(mv, list) else path, m, S, check_keys, row, {"pid": pid, "P": P, "clock": clock}) for k, m in enumerate(L)]
        if pid in open_:
            open_.remove(pid)
        if None in got:
            return
        for k, (by, E) in enumerate(got):
            if any("when" in e for e in E) and by is None and not clock and "drive" not in (d.get("motion") or {}):
                R.err(path + "/when", "there is no clock to follow", "Write \"motion\": {\"play\": {\"seconds\": 6}}, or name a quantity in `by`.")
        still = all("turns" in m and "when" not in m for m in L) and not clock
        by = {b or ("always" if still else base) for (b, E), m in zip(got, L)}
        if len(by) > 1:
            R.err(path, "the motions of one part follow different things: %s" % ", ".join(sorted(by)), "Give them all the same `by`, or leave it out: then each has its moments in the clock `play`.")
            return
        if clock and by == {"play"} and not any(k in m for m in L for k in GE.LINKS if k != "sways"):
            own_when = [{"when": e["when"], **({"turn": e["turn"]} if "turn" in e else {})} for _, E in got for e in E if "when" in e and "turns" not in e and "on" not in e]
            if own_when:
                begins[pid] = own_when
        if len(got) == 1 and not isinstance(mv, list) and "rides" not in p and "fade" not in p and "turns" not in mv and "on" not in mv and not any(k in mv for k in GE.LINKS):       # one motion alone
            b, E = got[0]
            new = {"by": b}
            if "when" in mv:
                new["by"] = "%s-moves" % pid
                d.setdefault("motion", {}).setdefault("quantities", {})[new["by"]] = {"type": "table", "of": b or base, "points": E[0]["when"] if E else [[0, 0], [1, 0]]}
            for e in reversed(E):
                new.update({k: v for k, v in e.items() if k != "when"})
            p["move"] = new
            own[pid] = (b or base, E)
        elif L:
            E = [e for _, L_ in got for e in L_]
            own[pid] = (by.pop(), [e for e in E if "way" in e] + [e for e in E if "way" not in e])
            p["move"] = {"by": own[pid][0], "each": own[pid][1]}

    def row(pid, below=()):
        """everything that moves a part: (what it follows, its motions with those of what carries it before them)"""
        if pid in done or pid not in P:
            return done.get(pid)
        i, p = P[pid]
        if pid in open_:
            R.err("parts/%d/move" % i, "%s take their motion from each other in a ring" % " and ".join("'%s'" % k for k in open_), "One of them has to begin: give it a `turns`, a `sways`, or a `when`.")
            return None
        own_of(pid)
        on, mine = p.get("rides"), own.get(pid)
        if on is None:
            done[pid] = mine
            return mine
        path = "parts/%d/rides" % i
        if not isinstance(on, str) or on not in P or on == pid or on in below:
            R.err(path, "rides names another part, the one that carries this one" + (": %s ride in a ring" % " and ".join(sorted({pid, on} | set(below))) if on in below else ""), "One of: %s." % ", ".join(k for k in P if k in own and k != pid) if own else "A part with a `move`.")
            return None
        n1 = len(R.errors)
        up = row(on, below + (pid,))
        if not up:
            if len(R.errors) == n1:
                R.err(path, "'%s' rides on '%s', which does not move" % (pid, on), "Give '%s' its `move`, or take `rides` out: a part that stands on a still one needs nothing." % on)
            return None
        if mine and mine[0] != up[0]:
            R.err(path, "'%s' follows %s, and '%s', which carries it, follows %s" % (pid, mine[0], on, up[0]), "Let both have the same `by`: the `when` of each then lists its moments in the same round.")
            return None
        done[pid] = (up[0], up[1] + (mine[1] if mine else []))
        p["move"] = {"by": up[0], "each": done[pid][1]}
        return done[pid]
    for pid in list(P):
        own_of(pid)
        row(pid)
    if len(R.errors) == n0:
        GE.slips(R, S, sys.modules[__name__], done, P)
    for pid, (i, p) in P.items():       # what is wrong has been said: without its move the rest can be looked at
        if pid not in own and not ("rides" in p and done.get(pid)):
            p.pop("move", None)
    for _, p in P.values():
        if p.pop("rides", None) is not None and len(R.errors) > n0 and not (isinstance(p.get("move"), dict) and "each" in p["move"]):
            p.pop("move", None)
    for i, p in P.values():
        for j, sh in enumerate(p["shapes"]):
            if isinstance(sh, dict) and sh.get("type") == "solid" and "pluck" in sh:
                if p.get("move"):
                    R.err("parts/%d/shapes/%d/pluck" % (i, j), "'%s' is plucked, and its own part '%s' moves too" % (sh.get("name", "it"), p["id"]), "Put the row into a part that stands still.")
                    sh.pop("pluck")
                else:
                    FM.plucked(R, "parts/%d/shapes/%d" % (i, j), sh, S, sys.modules[__name__], P, done, d["motion"]["quantities"]["play"]["seconds"] if clock else 6)
            if isinstance(sh, dict) and sh.get("type") == "solid" and "ends" in sh:
                stretches(R, "parts/%d/shapes/%d" % (i, j), p, sh, done)
            elif isinstance(sh, dict) and sh.get("type") == "solid" and ("riders" in sh or "runs" in sh):
                follows(R, "parts/%d/shapes/%d" % (i, j), p, sh, done)
    JT.ties(R, d, S, done)
    PO.compile_(R, d, begins, check_keys)
    t0 = d["motion"]["quantities"]["play"].get("start", 0.0) if clock else 0.0
    hidden = [p["id"] for _, p in P.values() if p.get("fade") and MV.shows(p, t0) < 0.3]
    if hidden:          # what builds up, or takes another's place, has every right to: say only what it means for the opening page
        R.notes.append("%s not show at the moment %g, where the page opens. That is right for what builds up in the round, or takes another's place; `likeness.knownBy` cannot name it then. If it should be there from the first, %s" % (
            " and ".join("'%s'" % k for k in hidden) + (" does" if len(hidden) == 1 else " do"), t0, "let the slider open at another stop (motion.position.opens)" if "position" in d["motion"] else "begin the round at another moment"))


def follows(R, path, p, sh, rows):
    """a thread through points that go with moving parts, and a belt that runs with a wheel"""
    movers = [k for k, v in rows.items() if v and v[1]]
    if "runs" in sh:
        on = sh["runs"]["on"]
        T = [e for e in (rows.get(on) or (0, []))[1] if "turn" in e or "turns" in e]
        if "link" in sh["runs"]:
            run_chain(R, path, p, sh, on, T, movers)
            return
        if not T:
            R.warn(path + "/around/0/on", "'%s' does not turn, so the belt '%s' stands still" % (on, sh.get("name", "")), "Give the part of its first wheel a `move`. Parts that move here: %s." % (", ".join(movers) or "none"))
            sh.pop("runs")
        elif p.get("move"):
            sh.pop("runs")
        return
    bad = [k for k in sh["riders"].values() if k not in movers]
    if bad:
        R.err(path + "/path", "'%s' does not move, so no point of '%s' goes with it" % (bad[0], sh.get("name", "it")), "Write that point as a plain [x, y, z], or name a part that moves: %s." % (", ".join(movers) or "none"))
    elif p.get("move"):
        R.err(path + "/path", "'%s' has points that go with other parts, and its own part '%s' moves too" % (sh.get("name", "it"), p["id"]), "Put it into a part that stands still: its points take it along.")
    elif len(sh["places"]) > 1:
        R.err(path + "/path", "'%s' is repeated, and points that go with other parts need a solid that is drawn once" % sh.get("name", "it"), "Write each one out by itself.")
    else:
        return
    sh.pop("riders")
    sh.pop("line")


def run_chain(R, path, p, sh, on, T, movers):
    """a chain is drawn whole whether it runs or not; at a speed at which its links could not be followed it is only a blur"""
    r = sh["runs"]
    teeth = round(r["r"] * 2 * math.pi / r["link"][0])
    if p.get("move"):
        R.err(path + "/form", "the chain '%s' runs with its wheels, and its own part '%s' moves too" % (sh.get("name", "it"), p["id"]), "Put the chain into a part of its own that has no `move`: its first wheel draws it along.")
    elif not T:
        R.warn(path + "/around", "'%s' does not turn, so the chain '%s' stands still" % (on, sh.get("name", "")), "Give the part of its first wheel a `move`. Parts that move here: %s." % (", ".join(movers) or "none"))
        r.pop("on")
    elif max(abs(e.get("turns", 0)) for e in T) * teeth > 24:
        fast = max(abs(e.get("turns", 0)) for e in T)
        R.warn(path + "/around", "%d links of the chain '%s' go by in a second, and the eye cannot follow them" % (round(fast * teeth), sh.get("name", "")), "Let '%s' turn more slowly: \"turns\": %.2g shows which way the chain runs." % (on, 16 / teeth))


def length_of(sh):
    g = sh["pieces"][0]
    return g["w"][1] + g["wire"] if g["k"] == "coil" else max(q[1] for q in g["loop"])


def stretched(sh, pose):
    """a spring or a rod whose ends go with moving parts, where it stands now. pose(part): the part's place now"""
    g, L, M = sh["pieces"][0], length_of(sh), sh["places"][0]
    a, W = (M[9], M[10], M[11]), (M[2], M[5], M[8])
    b = tuple(a[k] + W[k] * L for k in range(3))
    a, b = [MV.at(pose(sh["ends"][e]), q) if e in sh["ends"] else q for e, q in (("from", a), ("to", b))]
    v = tuple(b[k] - a[k] for k in range(3))
    n = math.sqrt(dot(v, v))
    w = tuple(x / n for x in v) if n > 1e-9 else W
    ax, U, V = cross(W, w), (M[0], M[3], M[6]), (M[1], M[4], M[7])
    s = math.sqrt(dot(ax, ax))
    if s > 1e-9:
        t = math.degrees(math.atan2(s, dot(W, w)))
        U, V = about(U, unit(ax), t), about(V, unit(ax), t)
    f = max(n, 1e-6) / L
    g = dict(g, w=[g["wire"], max(n, 2.1 * g["wire"]) - g["wire"]]) if g["k"] == "coil" else dict(g, loop=[[q[0], q[1] * f] for q in g["loop"]])
    return dict(sh, pieces=[g], places=[[x for k in range(3) for x in (U[k], V[k], w[k])] + list(a)])


def now(sh):
    """a solid as it is in the view at hand: one whose ends go with moving parts is longer or shorter there"""
    m = sh.get("_ends")
    if m and sh.get("winds"):
        return FM.wound_now(sh, m)
    if m and sh.get("riders"):
        M, P = sh["places"][0], [list(q) for q in sh["line"]["points"]]
        for i, k in sh["riders"].items():
            if k in m.mv:
                P[int(i)] = list(local(M, MV.at(m.pose(k), placed(M, P[int(i)]))))
        return dict(sh, pieces=[dict(sh["pieces"][0], path=[list(q) for q in fillet(P, sh["line"]["bend"])])])
    return stretched(sh, lambda pid: m.pose(pid) if pid in m.mv else MV.STILL) if m else sh


def stretches(R, path, p, sh, rows):
    """`ends` of a spring or a rod: do the parts move, does the spring keep room for its turns, is the rod really stiff?"""
    e, name = sh["ends"], sh.get("name") or "it"
    movers = [k for k, v in rows.items() if v]
    if not isinstance(e, dict) or not e or set(e) - {"from", "to"} or not all(isinstance(v, str) and v in movers for v in e.values()):
        R.err(path + "/ends", "ends says which moving part holds an end: {\"to\": \"%s\"}, {\"from\": ...} or both" % (movers[0] if movers else "a part"), "Parts that move here: %s. An end that is not named stays where you wrote it." % (", ".join(movers) or "none"))
        return
    if p.get("move"):
        R.err(path + "/ends", "'%s' has ends that go with other parts, and its own part '%s' moves too%s" % (name, p["id"], " (it rides on another part)" if any(len(rows[k][1]) and rows.get(p["id"]) and rows[p["id"]][1][:len(rows[k][1])] == rows[k][1] and k != p["id"] for k in movers) else ""), "Put it into a part that stands still: its ends take it along.")
        return
    if len(sh["places"]) > 1:
        R.err(path + "/ends", "'%s' is repeated, and `ends` needs a solid that is drawn once" % name, "Write each one out by itself.")
        return
    if "winds" in sh:
        if not FM.wound(R, path, sh, rows):
            sh.pop("ends")
        return
    rounds, L0 = {rows[k][0] for k in e.values()}, length_of(sh)
    T = sorted({0.0, 1.0} | {q[0] for k in e.values() for m in rows[k][1] for q in m.get("when") or []})
    T = sorted(set(T) | {(a + b) / 2 for a, b in zip(T, T[1:])}) if len(rounds) == 1 else [0.0, 1.0]
    got = [(length_of(stretched(sh, lambda k: MV.free_pose({"each": rows[k][1]}, t))) if sh["form"] != "spring" else
            (lambda q: q["pieces"][0]["w"][1] + sh["pieces"][0]["wire"])(stretched(sh, lambda k: MV.free_pose({"each": rows[k][1]}, t))), t) for t in T]
    (lo, t0), (hi, t1) = min(got), max(got)
    if sh["form"] == "spring":
        g = sh["pieces"][0]
        need = 2.05 * g["wire"] * g["turns"]
        if lo < need:
            R.err(path + "/turns", "'%s' is only %.2f long at the moment %.2g, and %g turns of a wire of radius %g need %.2f" % (name, lo, t0, g["turns"], g["wire"], need), "At most %d turns, a thinner wire, or a shorter way for what presses it." % max(1, int(lo / (2.05 * g["wire"]))))
    elif hi - L0 > 0.1 * L0 or L0 - lo > 0.1 * L0:
        t, L = (t1, hi) if hi - L0 > L0 - lo else (t0, lo)
        R.warn(path + "/ends", "the rod '%s' is %.2f long as you wrote it and %.2f at the moment %.2g: a stiff rod keeps its length" % (name, L0, L, t), "Change how far one of the two parts goes at that moment, by about %.2f. (A rubber band, or a rod whose end is hidden in a tube, may stay so.)" % abs(L - L0))


def boxes(R, d, S, check_keys):
    """what `cut.boxes` takes away: boxes of space, in the machine's own frame (a side that is not given is open)"""
    c = d.get("cut")
    if c is None:
        return
    b = c.get("boxes") if isinstance(c, dict) else None
    if b is None:
        return
    if not isinstance(b, dict):
        R.err("cut/boxes", "should be an object of named boxes", "{\"case\": {\"front\": 0}} takes away everything before z = 0 from what names it as its `cut`.")
        return
    for k, v in list(b.items()):
        path = "cut/boxes/" + k
        b[k] = {"lo": [None, None, 9e4], "hi": [None] * 3}        # (nothing, until it is known to be right)
        if k in (c.get("layers") or {}):
            R.err(path, "there is a cut layer of this name too", "Give each its own name.")
        if not check_keys(R, path, v, {"front", "from", "to"}, set()):
            continue
        if "front" in v and is_num(v["front"]) and not ("from" in v or "to" in v):
            lo, hi = [None, None, v["front"]], [None] * 3
        elif triple(v.get("from")) and triple(v.get("to")) and all(x < y for x, y in zip(v["from"], v["to"])) and "front" not in v:
            lo, hi = v["from"], v["to"]
        else:
            R.err(path, "a box is {\"front\": z}, all that lies before that z, or {\"from\": [x, y, z], \"to\": [x, y, z]} with the smaller numbers first", "Begin with {\"front\": 0}: the thing is cut flat through its middle.")
            continue
        ends = [[None] * 3, [None] * 3]
        for a in range(3):
            for e, x in enumerate((lo[a], hi[a])):
                if x is not None:
                    q = x - S.o[a]
                    m, sg = (a, 1) if S.up else ((1, 1) if a == 0 else (0, -1) if a == 1 else (2, 1))
                    ends[e if sg > 0 else 1 - e][m] = round(sg * q, 5)
        b[k] = {"lo": ends[0], "hi": ends[1]}


def with_box(d):
    """a repeated solid that is taken away `with` a box: each copy by itself. Those that the box reaches go, the others stay, as a
    second solid of the same name"""
    APART.clear()
    cuts = (d.get("cut") or {}).get("boxes") or {}
    used = {sh.get("name") for p in d["parts"] for sh in p.get("shapes") or [] if isinstance(sh, dict)}
    for p in d["parts"]:
        for sh in list(p.get("shapes") or []):
            if not isinstance(sh, dict) or sh.get("type") != "solid" or len(sh.get("places") or []) < 2 or not isinstance(cuts.get(sh.get("with")), dict) or "pluck" in sh or "plucks" in sh:
                continue
            goes = [out_of(dict(sh, places=[M]), cuts[sh["with"]]) for M in sh["places"]]
            if all(goes) or not any(goes):
                continue
            stay = dict(sh, places=[M for M, g in zip(sh["places"], goes) if not g])
            stay.pop("with")
            sh["places"] = [M for M, g in zip(sh["places"], goes) if g]
            if sh.get("name"):
                k = 2
                while "%s--%d" % (plain_name(sh["name"]), k) in used:
                    k += 1
                stay["name"] = "%s--%d" % (plain_name(sh["name"]), k)
                used.add(stay["name"])
                for s in d.get("steps") or [] if isinstance(d.get("steps"), list) else []:       # a close-up that names it means both
                    L = s.get("lens") if isinstance(s, dict) else None
                    for key in ("look", "hide"):
                        if isinstance(L, dict) and isinstance(L.get(key), list) and sh["name"] in L[key]:
                            L[key].append(stay["name"])
            APART[(p.get("id"), stay.get("name"))] = sh["with"]
            p["shapes"].append(stay)


# ---------------- what the build measures ----------------
def ring(r, n):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def surface(g, step, faces=1):
    """points on a piece's surface in its own measures, about a step apart along its edges and `faces` steps apart on its faces"""
    many = lambda L, least=1, most=40, by=1: max(least, min(most, int(math.ceil(L / step / by))))
    out = []
    if g["k"] == "shell":
        return [q for x in slabs(g) for q in surface(x, step, faces)]
    if g["k"] == "box":
        h = g["h"]
        for a in range(3):
            b, c = (a + 1) % 3, (a + 2) % 3
            nb, nc = many(2 * h[b]), many(2 * h[c])
            for s in (-1, 1):
                for i in range(nb + 1):
                    for j in range(nc + 1):
                        if i % faces == 0 and j % faces == 0 or i in (0, nb) or j in (0, nc):
                            q = [0.0] * 3
                            q[a], q[b], q[c] = s * h[a], h[b] * (2 * i / nb - 1), h[c] * (2 * j / nc - 1)
                            out.append(tuple(q))
    elif g["k"] == "plan":
        O, H, (w0, w1) = [tuple(q) for q in g["outline"]], [[tuple(q) for q in h] for h in g["holes"]], g["w"]
        nw = many(w1 - w0)
        for L in [O] + H:
            for q in SO.line_pts(L + L[:1], step):
                out += [(q[0], q[1], w0 + (w1 - w0) * k / nw) for k in range(nw + 1)]
        u0, u1, v0, v1 = min(q[0] for q in O), max(q[0] for q in O), min(q[1] for q in O), max(q[1] for q in O)
        nu, nv = many(u1 - u0, 3, by=faces), many(v1 - v0, 3, by=faces)
        for i in range(nu):
            for j in range(nv):
                q = (u0 + (u1 - u0) * (i + 0.5) / nu, v0 + (v1 - v0) * (j + 0.5) / nv)
                if SO.poly_in(O, *q) and not any(SO.poly_in(h, *q) for h in H):
                    out += [(q[0], q[1], w0), (q[0], q[1], w1)]
    elif g["k"] == "turned" and g.get("teeth"):
        for i in range(g["teeth"]["z"]):
            for f, _ in g["teeth"]["side"]:
                a = 2 * math.pi * (0.25 + (i + f) / g["teeth"]["z"])
                L = [tuple(q) for q in FM.section(g, a)]
                out += [(r * math.cos(a), r * math.sin(a), w) for r, w in SO.line_pts(L + L[:1], step)]
    elif g["k"] == "turned":
        L = [tuple(q) for q in g["loop"]]
        for r, w in SO.line_pts(L + L[:1], step):
            out += [(x, y, w) for x, y in ring(r, many(2 * math.pi * r, 12, 72))] if r > 1e-6 else [(0.0, 0.0, w)]
    elif g["k"] == "coil":
        n = max(24, int(g["turns"] * 20))
        for i in range(n + 1):
            a, w = 2 * math.pi * g["turns"] * i / n, g["w"][0] + (g["w"][1] - g["w"][0]) * i / n
            out += [((g["r"] + k * g["wire"]) * math.cos(a), (g["r"] + k * g["wire"]) * math.sin(a), w + j * g["wire"]) for k, j in ((-1, 0), (1, 0), (0, -1), (0, 1))]
    elif g["k"] == "ball":
        a, b, c = g["r"]
        for i in range(9):
            t = math.pi * i / 8
            out += [(a * math.sin(t) * x, b * math.sin(t) * y, c * math.cos(t)) for x, y in ring(1.0, 16)]
    else:
        P = [tuple(q) for q in g["path"]]
        for a, b in zip(P, P[1:]):
            d = tuple(b[k] - a[k] for k in range(3))
            if dot(d, d) < 1e-12:
                continue
            w = unit(d)
            U, V = basis(w)
            for q in SO.line_pts([a, b], step):
                out += [tuple(q[k] + g["r"] * (x * U[k] + y * V[k]) for k in range(3)) for x, y in ring(1.0, 8)]
    return out


def distance(g):
    """how far a point lies outside a piece, in its own measures"""
    if g["k"] == "shell":
        far = [distance(x) for x in slabs(g)]
        return lambda p: min(f(p) for f in far)
    if g["k"] == "box":
        a, b, c = g["h"]
        return lambda p: math.sqrt(max(0.0, abs(p[0]) - a) ** 2 + max(0.0, abs(p[1]) - b) ** 2 + max(0.0, abs(p[2]) - c) ** 2)
    if g["k"] == "plan":
        O, H, (w0, w1) = g["outline"], g["holes"], g["w"]
        return lambda p: math.hypot(SO.poly_d(O, p[0], p[1], H), max(0.0, w0 - p[2], p[2] - w1))
    if g["k"] == "turned" and g.get("teeth"):
        return lambda p: SO.poly_d(FM.section(g, math.atan2(p[1], p[0])), math.hypot(p[0], p[1]), p[2])
    if g["k"] == "turned":
        L = g["loop"]
        return lambda p: SO.poly_d(L, math.hypot(p[0], p[1]), p[2])
    if g["k"] == "coil":
        r, w, (a, b) = g["r"], g["wire"], g["w"]
        return lambda p: math.hypot(max(0.0, abs(math.hypot(p[0], p[1]) - r) - w), max(0.0, a - w - p[2], p[2] - b - w))
    if g["k"] == "ball":
        r = g["r"]
        return lambda p: max(0.0, math.sqrt(sum((p[k] / r[k]) ** 2 for k in range(3))) - 1) * min(r)
    S = [tuple(q) for q in g["path"]]
    solid_ = lambda p: min(SO.rod(p, a, b, g["r"]) for a, b in zip(S, S[1:]))
    if not g.get("bore"):
        return solid_
    return lambda p: max(solid_(p), g["bore"] - min(SO.rod(p, a, b, 0.0) for a, b in zip(S, S[1:])))


def close_to(g):
    """is a point no further than this from a piece? Asked of the room it takes first: most points are far from most pieces"""
    f, (lo, hi) = distance(g), [[h(q[k] for q in corners(g)) for k in range(3)] for h in (min, max)]
    more = g.get("wire", 0) + 1e-9
    return lambda p, tol: all(lo[k] - tol - more <= p[k] <= hi[k] + tol + more for k in range(3)) and f(p) <= tol


def cloud(sh, step, faces=1):
    """points all over a solid and its copies, in the machine's own frame"""
    own = [q for g in sh["pieces"] for q in surface(g, step, faces)]
    out = [placed(M, q) for M in sh["places"] for q in own]
    return [q for q in out if not any(in_void(q, h) for h in sh["voids"])] + [q for q in lined(sh, step) if not any(in_void(q, h) for h in sh["voids"])] if sh.get("voids") else out


def out_of(sh, w):
    """is a solid that is taken away whole reached by this box?"""
    return any(SO.taken(q, w) for q in cloud(sh, 1e9))


def nodes(Node, pid, sh, step):
    """a solid for the check that all is one body: one node for each copy"""
    own, far, by = [q for g in sh["pieces"] for q in surface(g, step)], [distance(g) for g in sh["pieces"]], [close_to(g) for g in sh["pieces"]]
    for k, M in enumerate(sh["places"]):
        n = Node(pid, sh, k if len(sh["places"]) > 1 else None)
        n.pts = [placed(M, q) for q in own]
        n.dist = lambda p, M=M: (lambda q: min(f(q) for f in far))(local(M, p))
        n.near = None if sh.get("voids") else lambda p, tol, M=M: (lambda q: any(f(q, tol) for f in by))(local(M, p))
        g = sh["pieces"][0]
        if len(sh["pieces"]) == 1 and g["k"] == "tube" and not g.get("bore") and not sh.get("voids"):       # its straight pieces with their boxes: most points are far from most of them
            P, r = [placed(M, q) for q in g["path"]], g["r"]
            n.legs = [(a, b, r, [min(a[i], b[i]) - r for i in range(3)], [max(a[i], b[i]) + r for i in range(3)]) for a, b in zip(P, P[1:])]
        if sh.get("voids"):
            n.pts = [q for q in n.pts if not any(in_void(q, h) for h in sh["voids"])]
            n.pts += lined(sh, step)
            n.dist = lambda p, f=n.dist: min((free_of(p, h) for h in sh["voids"] if in_void(p, h)), default=0.0) or f(p)
        n.box()
        yield n


def through_whole(R, d, nodes, size):
    """a flow whose line runs through a solid shows on its cut face, and is hidden where that solid stands whole: that is said"""
    import detail as DT
    import outline as OL
    boxes = (d.get("cut") or {}).get("boxes") or {}
    N = [n for n in nodes if n.sh.get("type") == "solid" and n.sh.get("clip") not in boxes and n.sh.get("with") not in boxes and DT.role_of(d, n.sh.get("material")) not in OL.CLEAR]
    F = OL.Frame(d)
    for i, f in enumerate(d.get("flows") or []):
        if not f.get("path") or f.get("kind") in ("light", "electric"):
            continue
        P = [OL.loc(*F.point(q)) for q in f["path"]]
        P = [tuple(a[k] + (b[k] - a[k]) * j / m for k in range(3)) for a, b in zip(P, P[1:]) for m in [max(1, math.ceil(math.dist(a, b) / (0.01 * size)))] for j in range(m)] + P[-1:]
        who = {}
        for q in P:
            n = next((n for n in N if all(n.lo[k] <= q[k] <= n.hi[k] for k in range(3)) and n.dist(q) == 0), None)
            if n:
                who[n.sh.get("name") or n.pid] = who.get(n.sh.get("name") or n.pid, 0) + 1
        L = [k for k, c in who.items() if c * 0.01 >= 0.04]
        if L:
            R.notes.append("the flow '%s' runs through %s, and is not seen there, because %s whole. A solid that is cut open (its `cut`) shows the stream on its cut face" % (f.get("id", i), " and ".join("'%s'" % k for k in L[:3]), "it stands" if len(L) == 1 else "they stand"))


def flats(sh):
    """the flat sides of boxes and outlines, in the machine's own frame: [(a corner, two edges as units, the way out, [the outline in them], [holes])]"""
    out = []
    for M in sh["places"]:
        turn = lambda v, M=M: tuple(a - b for a, b in zip(placed(M, v), placed(M, (0, 0, 0))))
        for g in sh["pieces"]:
            if g["k"] == "box":
                for a in range(3):
                    b, c = (a + 1) % 3, (a + 2) % 3
                    for s in (-1, 1):
                        o, u, v, n = [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]
                        o[a], u[b], v[c], n[a] = s * g["h"][a], 1, 1, s
                        x, y = g["h"][b], g["h"][c]
                        out.append((placed(M, o), turn(u), turn(v), turn(n), [(-x, -y), (x, -y), (x, y), (-x, y)], []))
            elif g["k"] == "plan":
                for w, s in zip(g["w"], (-1, 1)):
                    out.append((placed(M, (0, 0, w)), turn((1, 0, 0)), turn((0, 1, 0)), turn((0, 0, s)), [tuple(q[:2]) for q in g["outline"]], g.get("holes") or []))
    return out


def in_loop(P, x, y):
    on = False
    for (x0, y0), (x1, y1) in zip([q[:2] for q in P], [q[:2] for q in P[1:] + P[:1]]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            on = not on
    return on


def same_flat(R, d, size):
    """two flat sides of unlike pieces in one plane, looking the same way, one over the other: the page always shows the same one of the two,
    but which one the file does not say. Told where the reader sees it, for pieces of another material"""
    import lens as LN
    eye, said = LN.reader_dir(), set()
    F = [(p, i, j, sh, q) for i, p in enumerate(d["parts"]) for j, sh in enumerate(p["shapes"]) if sh.get("type") == "solid" and sh.get("pieces") and not sh.get("auto") and len(sh["places"]) < 9 for q in flats(sh) if sum(a * b for a, b in zip(q[3], eye)) > 0.1]
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    for x, (p, i, j, sh, A) in enumerate(F):
        for p2, i2, j2, sh2, B in F[x + 1:]:
            if sh is sh2 or sh.get("material") == sh2.get("material") or (i, j, i2, j2) in said or dot(A[3], B[3]) < 0.9999 or abs(dot(A[3], B[0]) - dot(A[3], A[0])) > 2e-4 * size:
                continue
            area = lambda P: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, P[1:] + P[:1]))) / 2
            S, T = (A, B) if area(A[4]) <= area(B[4]) else (B, A)
            lo, hi = [min(q[k] for q in S[4]) for k in (0, 1)], [max(q[k] for q in S[4]) for k in (0, 1)]
            n = both = 0
            for a in range(14):
                for b in range(14):
                    u, v = lo[0] + (hi[0] - lo[0]) * (a + 0.5) / 14, lo[1] + (hi[1] - lo[1]) * (b + 0.5) / 14
                    if not in_loop(S[4], u, v) or any(in_loop(h, u, v) for h in S[5]):
                        continue
                    w = tuple(S[0][k] + u * S[1][k] + v * S[2][k] - T[0][k] for k in range(3))
                    s, t = dot(w, T[1]), dot(w, T[2])
                    n, both = n + 1, both + (in_loop(T[4], s, t) and not any(in_loop(h, s, t) for h in T[5]))
            if n and both > 0.1 * n and both >= 6:
                said.add((i, j, i2, j2))
                R.warn("parts/%d/shapes/%d" % (i2, j2), "a flat side of '%s' lies exactly in one of '%s', one over the other: only one of the two is seen there" % (plain_name(sh2.get("name")) or p2["id"], plain_name(sh.get("name")) or p["id"]),
                       "Let the one that should be seen stand out by about %.2g." % (0.004 * size))


def face(sh, w, step):
    """points of the faces that a box, cut away, leaves on a solid"""
    out = []
    for M in sh["places"]:
        c = [placed(M, q) for g in sh["pieces"] for q in corners(g)]
        lo, hi = [min(q[k] for q in c) for k in range(3)], [max(q[k] for q in c) for k in range(3)]
        far = [close_to(g) for g in sh["pieces"]]
        for a in range(3):
            b, c_ = (a + 1) % 3, (a + 2) % 3
            for v in (w["lo"][a], w["hi"][a]):
                if v is None or not lo[a] < v < hi[a]:
                    continue
                side = [(max(lo[k], w["lo"][k] if w["lo"][k] is not None else -1e9), min(hi[k], w["hi"][k] if w["hi"][k] is not None else 1e9)) for k in (b, c_)]
                n = [max(1, min(60, int((e - s) / step))) for s, e in side]
                for i in range(n[0]):
                    for j in range(n[1]):
                        q = [0.0] * 3
                        q[a], q[b], q[c_] = v, side[0][0] + (side[0][1] - side[0][0]) * (i + 0.5) / n[0], side[1][0] + (side[1][1] - side[1][0]) * (j + 0.5) / n[1]
                        if any(f(local(M, q), 1e-9) for f in far) and not any(in_void(q, h) for h in sh.get("voids") or ()):
                            out.append(tuple(q))
    return out
