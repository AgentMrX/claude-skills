"""Organs that are no turned shape: a `body` is one solid blended from limbs, with hollows in it. Chambers that lie side by side
share the wall that is left between them; a part of a hollow may keep clear of another limb (`beside`) and so wrap round it; limbs
and hollows swell and squeeze. A `valve` stands in the way from one hollow to the next: thin leaves on cords, or pockets. The page
draws both (assets/runtime/body.js, the twin of what is measured here); the build's own checks look at them at rest. Python
standard library only."""
import copy
import json
import math

import soft as SF

LIMB = {"name", "path", "radius", "roll", "ends", "swells", "material", "_level"}
BODY = {"type", "name", "material", "clip", "blend", "limbs", "hollows", "inlays", "lining", "skin", "over", "loose", "pattern", "fibres", "wave", "opaque"}
HOLLOW = {"name", "part", "material", "limbs", "beside", "pillars"}
VALVE = {"type", "name", "kind", "at", "toward", "radius", "leaves", "length", "turn", "by", "material", "clip", "cords", "ring", "moves"}
CORDS = {"to", "count", "width", "material"}
NEW = {"body": (BODY, {"type", "name", "material", "limbs"}), "valve": (VALVE, {"type", "kind", "at", "toward", "radius", "leaves", "by", "material"})}
is_num = SF.is_num


# ---------------- the field: how far a point lies outside (above 0) or inside a solid ----------------
class Line:
    """one limb as short straight stretches"""

    def __init__(self, F, sh, step):
        sh = dict(sh, radii=sh.get("radii") or [float(x) for x in sh["radius"]])
        self.C = [q if len(q) > 3 else (q[0], q[1], 0.0, q[1], None) for q in SF.along(F, sh, step)]
        self.S = []
        for A, B in zip(self.C, self.C[1:]):
            v = tuple(B[0][k] - A[0][k] for k in range(3))
            self.S.append((A[0], v, 1 / (v[0] * v[0] + v[1] * v[1] + v[2] * v[2] or 1e-12), A[1], B[1] - A[1], A[3], B[3] - A[3], A[4]))
        lo, hi = [min(q[0][k] for q in self.C) for k in range(3)], [max(q[0][k] for q in self.C) for k in range(3)]
        self.mid = tuple((a + b) / 2 for a, b in zip(lo, hi))
        self.far = max(math.dist(self.mid, q[0]) + max(q[1], q[3]) for q in self.C)
        self.top = max(max(q[1], q[3]) for q in self.C)
        self.flat = []
        for on, a, b in zip(sh.get("ends") or (), (0, -1), (1, -2)):
            if on == "cut":
                a, b = self.C[a][0], self.C[b][0]
                n = math.dist(a, b) or 1
                self.flat.append((a, tuple((a[k] - b[k]) / n for k in range(3))))

    def at(self, p):
        best = 1e9
        x, y, z = p
        for a, v, k, ra, da, rb, db, o in self.S:
            qx, qy, qz = x - a[0], y - a[1], z - a[2]
            t = (qx * v[0] + qy * v[1] + qz * v[2]) * k
            t = 0.0 if t < 0 else 1.0 if t > 1 else t
            qx, qy, qz = qx - t * v[0], qy - t * v[1], qz - t * v[2]
            L = math.sqrt(qx * qx + qy * qy + qz * qz)
            r = ra + da * t
            if o is not None:
                w = (qx * o[0] + qy * o[1] + qz * o[2])
                e = math.sqrt(max(0.0, L * L - w * w) / (r * r) + (w / (rb + db * t)) ** 2)
                r = L / e if e > 1e-9 else min(r, rb + db * t)
            if L - r < best:
                best = L - r
        for a, n in self.flat:
            best = max(best, (x - a[0]) * n[0] + (y - a[1]) * n[1] + (z - a[2]) * n[2])
        return best

    def below(self, p):
        """never more than at(p)"""
        return math.dist(p, self.mid) - self.far


def smin(a, b, k):
    h = k - abs(a - b)
    return min(a, b) - (h * h / (4 * k) if h > 0 and k > 0 else 0.0)


def union(L, p, k):
    best = 1e9
    for q in L:
        if q.below(p) < best + k:
            best = smin(best, q.at(p), k) if best < 1e8 else q.at(p)
    return best


class Solid:
    def __init__(self, F, sh, host=None):
        size = max(max(max(x) if isinstance(x, list) else x for x in q["radius"]) for q in sh["limbs"])
        step = size / (9 if sh.get("_fine") else 5)         # (the page takes as many)
        self.k, self.host, self.size = sh.get("blend", 0.25 * size), host, size
        self.limbs = [Line(F, q, step) for q in sh["limbs"]]
        self.byname = {q.get("name"): l for q, l in zip(sh["limbs"], self.limbs)}
        self.hollows = [(h["name"], [Line(F, q, step) for q in h["limbs"]], [self.byname[n] for n in h.get("beside") or []], [Line(F, q, step) for q in h.get("pillars") or []]) for h in sh.get("hollows") or []]
        self.inlays = [(h["name"], [Line(F, q, step) for q in h.get("limbs") or []], h.get("inset")) for h in sh.get("inlays") or []]

    def inlay(self, h, p):
        """outside of a second tissue that lies in the wall: its own limbs, or the body's shape so much smaller; never beyond the body
        or in a hollow of it"""
        d = max(self.out(p) + (h[2] or 0.0), min((q.at(p) for q in h[1]), default=-1e9))
        for q in self.hollows:
            if d > 0:
                break
            d = max(d, -self.hollow(q, p))
        return d

    def out(self, p):
        """to the outside of the body, as if it were not hollow"""
        return union(self.limbs, p, self.k)

    def skin(self, p):
        """the same; of a body that lies over another, the two together"""
        return min(self.out(p), self.host.out(p)) if self.host else self.out(p)

    def hollow(self, h, p):
        d = union(h[1], p, 0.3 * self.k)
        for q in h[2] + h[3]:
            if d > 2 * self.k:
                break
            d = -smin(-d, q.at(p), 0.3 * self.k)
        return d

    def at(self, p):
        d = self.out(p)
        if self.host:
            d = max(d, -self.host.out(p))
        for h in self.hollows:
            if d > 3 * self.size:
                break
            d = max(d, -self.hollow(h, p))
        return d


def reach(d, sh):
    """the largest distance of a body from the axis"""
    return max(math.hypot(q[0][0], q[0][2]) + max(q[1], q[3]) for l in solid(d, sh).limbs for q in l.C)


_KEPT, KNOWN, CUTS = {}, {}, {}         # the fields worked out; the bodies of the subject in hand, by name; what each cut takes away


def solid(d, sh):
    """the field of a body, kept for as long as nothing in it changes"""
    import outline as OL
    host = KNOWN.get(sh.get("over"))
    k = json.dumps([[x.get(n) for n in ("blend", "limbs", "hollows", "inlays", "_fine")] for x in (sh, host) if x], sort_keys=True)
    if k not in _KEPT:
        if len(_KEPT) > 60:
            _KEPT.clear()
        F = OL.Frame(d)
        _KEPT[k] = Solid(F, sh, Solid(F, host) if host else None)
        _KEPT[k].pts = {}
    return _KEPT[k]


class Surface:
    """the outside of a body, for what runs over it (tissue.py, tree)"""

    def __init__(self, S, hollow=None):
        self.S, self.e, self.cell, self.kept = S, 0.02 * S.size, 0.045 * S.size, {}
        h = next((x for x in S.hollows if x[0] == hollow), None)
        self.f = (lambda p: -S.hollow(h, p)) if h else S.skin       # (over the wall of a hollow the way out is into it)

    def slope(self, p):
        """how far outside, and the way out: worked out once for each small cell, and straight on from there within it"""
        k = (round(p[0] / self.cell), round(p[1] / self.cell), round(p[2] / self.cell))
        if k not in self.kept:
            f, e = self.f, self.e
            v = f(p)
            g = (f((p[0] + e, p[1], p[2])) - v, f((p[0], p[1] + e, p[2])) - v, f((p[0], p[1], p[2] + e)) - v)
            n = math.sqrt(g[0] ** 2 + g[1] ** 2 + g[2] ** 2) or 1.0
            self.kept[k] = (p, v, (g[0] / n, g[1] / n, g[2] / n))
        o, v, n = self.kept[k]
        return v + (p[0] - o[0]) * n[0] + (p[1] - o[1]) * n[1] + (p[2] - o[2]) * n[2], n

    def at(self, p):
        for _ in range(3):
            d, n = self.slope(p)
            p = (p[0] - n[0] * d, p[1] - n[1] * d, p[2] - n[2] * d)
            if abs(d) < 0.02 * self.S.size:
                break
        return p, n


# ---------------- points on it, for the checks that measure and look ----------------
def cover(lines, f, ok, step, fine=False):
    """points on the surface f = 0 near these limbs; fine: closer together on their round ends"""
    out, seen = [], set()
    for l in lines:
        n = max(12, min(40, int(2 * math.pi * l.top / step)))
        C = l.C
        last = None
        for i, q in enumerate(C):
            if last is not None and math.dist(q[0], last) < 0.8 * step and i < len(C) - 1:
                continue
            last = q[0]
            t = SF._way([(x[0],) for x in C], i)
            e = (0.0, 0.0, 1.0) if abs(t[2]) < 0.8 else (1.0, 0.0, 0.0)
            u = SF._flat(e, t, None)
            w = (t[1] * u[2] - t[2] * u[1], t[2] * u[0] - t[0] * u[2], t[0] * u[1] - t[1] * u[0])
            lean = [0.0] + ([-1.4, -0.9, -0.45] if i == 0 else [0.45, 0.9, 1.4] if i == len(C) - 1 else [])
            if fine and len(lean) > 1:
                lean = [0.0] + [(-1 if i == 0 else 1) * x for x in (0.18, 0.36, 0.54, 0.72, 0.9, 1.08, 1.26, 1.44)]
            for a in lean:
                m = max(4, int(n * math.cos(a))) if fine else n if abs(a) < 1 else 4
                for j in range(m):
                    b = 2 * math.pi * j / m
                    v = tuple(math.cos(a) * (math.cos(b) * u[k] + math.sin(b) * w[k]) + math.sin(a) * t[k] for k in range(3))
                    r = max(q[1], q[3])
                    p = tuple(q[0][k] + r * v[k] for k in range(3))
                    for _ in range(4):
                        g = f(p)
                        if abs(g) < 0.02 * step:
                            break
                        p = tuple(p[k] - g * v[k] for k in range(3))
                    if abs(g) > 0.15 * step or not ok(p):
                        continue
                    c = tuple(int(x // (0.7 * step)) for x in p)
                    if c not in seen:
                        seen.add(c)
                        out.append(p)
    return out


def points(d, sh, step):
    """[(x, y, z)] on a body's outside, or on the wall of one of its hollows"""
    if sh["type"] == "hollow":
        S = solid(d, KNOWN[sh["of"]])
        h = next(x for x in S.hollows if x[0] == sh["name"])
        lines, f, ok = h[1] + h[3], lambda p: S.hollow(h, p), lambda p: S.out(p) < 0 and all(o is h or S.hollow(o, p) > 0 for o in S.hollows)
    else:
        S = solid(d, sh)
        lines, f, ok = S.limbs, S.out, lambda p: S.at(p) < 0.08 * S.size
    fine = 0.16 * S.size if S.size * 0.16 > 0 else 1.0
    if sh["name"] not in S.pts:
        S.pts[sh["name"]] = cover(lines, f, ok, max(fine, 0.2 * min(l.top for l in lines)) * (0.7 if (KNOWN.get(sh.get("of")) or sh).get("_fine") else 1), bool((KNOWN.get(sh.get("of")) or sh).get("_fine")))
    P = S.pts[sh["name"]]
    if step > 2.5 * fine and len(P) > 200:
        cell, seen = 0.8 * step, {}
        for p in P:
            seen.setdefault(tuple(int(x // cell) for x in p), p)
        return list(seen.values())
    return P


def face(d, sh, wedge, step):
    """points of the cut face that a wedge, or a box of space, leaves"""
    S, k = solid(d, sh), ("face", str(wedge) if isinstance(wedge, dict) else tuple(wedge), round(step, 2))
    if k not in S.pts and isinstance(wedge, dict):
        import inner
        S.pts[k] = [p for F in inner.faces(wedge) for _, _, p in inner.grid(F, S, step) if S.at(p) < 0 and all(S.inlay(h, p) > 0 for h in S.inlays)]
    if k not in S.pts:
        lo, hi = min(q[0][1] - q[1] for l in S.limbs for q in l.C), max(q[0][1] + q[1] for l in S.limbs for q in l.C)
        far, out = reach(d, sh), []
        for a in map(math.radians, wedge):
            for i in range(int(far / step) + 1):
                for j in range(int((hi - lo) / step) + 1):
                    p = ((i + 0.5) * step * math.sin(a), lo + j * step, (i + 0.5) * step * math.cos(a))
                    if S.at(p) < 0:
                        out.append(p)
        S.pts[k] = out
    return S.pts[k]


def walls(d, sh, name):
    """how thick the wall round one hollow is: the middle value, over the places where it faces the outside of the body"""
    S = solid(d, sh)
    h = next(x for x in S.hollows if x[0] == name)
    T, C = [], h[1][0].C
    for q in points(d, {"type": "hollow", "name": name, "of": sh["name"]}, 0.0):
        # (at the height of the middle half of its first limb: neither the way in nor the tip)
        i = min(range(len(C)), key=lambda j: math.dist(C[j][0], q))
        if 0.3 * len(C) <= i <= 0.75 * len(C) and min([1e9] + [l.at(q) for l in h[2]]) > 0.35 * S.size:
            T.append(-S.out(q))
    return sorted(T)[len(T) // 2] if T else 0.0


CELL = (38, 110, 120)     # the page draws a body on a net of cubes no smaller than this part of the machine's radius (one of tissue: of the radius, of the body's own width); body.js, bodyOf
THIN = (0.68, 0.78)         # a limb that is thinner than so many cubes, round or flat, comes out in pieces


def coarse(R, d, ext):
    """a body too thin for the net that it is drawn on: broken bits where a cord, a pipe or a skin was meant"""
    pair = lambda v: [x for x in (v if isinstance(v, list) else [v])]
    for i, p in enumerate(d["parts"]):
        for j, sh in enumerate(p["shapes"]):
            if sh.get("type") != "body":
                continue
            C = [q for l in solid(d, sh).limbs for q in l.C]
            wide = max(max(q[0][k] + max(q[1], q[3]) for q in C) - min(q[0][k] - max(q[1], q[3]) for q in C) for k in range(3))
            cell = min(ext[2] / CELL[0], max(ext[2] / CELL[1], wide / CELL[2])) if sh.get("_fine") else ext[2] / CELL[0]
            for h in [None] + (sh.get("hollows") or []):
                bad = []
                for l in (h or sh)["limbs"]:
                    r = l["radius"] if isinstance(l["radius"], list) else [l["radius"]] * len(l["path"])
                    need = [THIN[max(pair(v)) > 1.5 * min(pair(v))] * cell for v in r]
                    bad += [(min(pair(a)), n) for a, b, n, m in zip(r, r[1:], need, need[1:]) if min(pair(a)) < n and min(pair(b)) < m]      # (a stretch of it, not a tip)
                if not bad:
                    continue
                least, need = min(bad)
                R.warn("parts/%d/shapes/%d" % (i, j), "%s '%s' is thinner (radius %.2g) than a body of this size can be drawn (about %.2g): it will show as broken bits" % ("the hollow" if h else "the body", (h or sh)["name"], least, need),
                       "A thin wall or passage is drawn cleanly by a `tube` with a list of radii and a \"bore\", in place of a body with a hollow; or make it wider." if h else
                       "Write a thin thing in the form that suits it: a cord, a bone or a pipe as a `tube` with a list of radii (\"bore\" makes it hollow), a thin skin or disc as a `solid` (`turned`, `plan`), a coat as `skin` of the body it lies on. Or draw it thicker.")


# ---------------- valves ----------------
def frame(at, to, turn=0.0):
    """the middle of the ring, the way through, and two ways across"""
    t = tuple(to[k] - at[k] for k in range(3))
    n = math.sqrt(sum(x * x for x in t)) or 1.0
    t = tuple(x / n for x in t)
    a = SF._flat((0.0, 0.0, 1.0), t, None)
    b = (t[1] * a[2] - t[2] * a[1], t[2] * a[0] - t[0] * a[2], t[0] * a[1] - t[1] * a[0])
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return t, tuple(a[k] * c + b[k] * s for k in range(3)), tuple(b[k] * c - a[k] * s for k in range(3))


def leaf_points(F, sh):
    """points of an open valve's leaves"""
    import outline as OL
    at, to = OL.loc(*F.point(sh["at"])), OL.loc(*F.point(sh["toward"]))
    t, a, b = frame(at, to, sh.get("turn", 0))
    R, L, out = sh["radius"], sh.get("length") or sum(q["length"] for q in sh["leaves"]) / len(sh["leaves"]), []
    for i in range(24):
        w = 2 * math.pi * i / 24
        for v in (0.0, 0.35, 0.7, 1.0):
            r = R * (1 - 0.2 * v)
            out.append(tuple(at[k] + r * (math.cos(w) * a[k] + math.sin(w) * b[k]) + t[k] * L * v * (0.75 if sh["kind"] == "leaves" else 0.5) for k in range(3)))
    return out


# ---------------- writing it out ----------------
def limb_ok(R, path, q, quantities, many=None):
    """a limb of a body, made ready: radii (and deeps) beside the radius that was written"""
    if not isinstance(q, dict) or set(q) - LIMB or not {"path", "radius"} <= set(q):
        R.err(path, "a limb is {\"path\": [[r, s, phi], ...], \"radius\": [one for each point]} and may have a name, ends, roll and swells", "For example {\"path\": [[4, 13, 90], [6, 4, 90]], \"radius\": [3.4, 1.2]}.")
        return False
    P = q["path"]
    if not (isinstance(P, list) and len(P) >= 2 and all(isinstance(x, list) and len(x) == 3 and all(is_num(v) for v in x) and x[0] >= 0 for x in P)):
        R.err(path + "/path", "a limb's path is a list of two or more points [r, s, phi]", "For example [[4, 13, 90], [6, 4, 90]].")
        return False
    if is_num(q["radius"]):
        q["radius"] = [q["radius"]] * len(P)
    good = lambda v: isinstance(v, list) and len(v) == len(P) and all(is_num(x) and x > 0 or isinstance(x, list) and len(x) == 2 and all(is_num(y) and y > 0 for y in x) for x in v)
    if not good(q["radius"]):
        R.err(path + "/radius", "a limb has one radius above 0 (or [across, deep]) for each of its %d points" % len(P), "Write %d numbers, or one for the whole limb." % len(P))
        return False
    flat = any(isinstance(x, list) for x in q["radius"])
    pair = lambda v: [x if isinstance(x, list) else [x, x] for x in v] if flat else v
    q["radius"] = pair(q["radius"])
    if "ends" in q and not (isinstance(q["ends"], list) and len(q["ends"]) == 2 and all(x in ("round", "cut") for x in q["ends"])):
        R.err(path + "/ends", "ends is two of \"round\" and \"cut\"", "A cut end is flat: a vessel cut across.")
        return False
    if "roll" in q and not is_num(q["roll"]):
        R.err(path + "/roll", "roll is an angle in degrees", "It turns a flat limb about its own line.")
        return False
    if q.get("roll") and not flat:
        R.warn(path + "/roll", "roll turns a limb that is as deep as it is wide, and nothing is seen of it", "Give the limb two radii, [across, deep], or leave roll out.")
    w = q.get("swells")
    if w is not None:
        if not isinstance(w, dict) or set(w) - {"by", "radius", "path"} or "by" not in w or not ("radius" in w or "path" in w):
            R.err(path + "/swells", "a limb swells to a second radius list, or a second path: {\"by\": quantity, \"radius\": [...]}", "One radius for each point of its path, as at rest.")
            return False
        if is_num(w.get("radius")):
            w["radius"] = [w["radius"]] * len(P)
        w["radius"] = pair(w["radius"]) if good(w.get("radius", q["radius"])) and "radius" in w else w.get("radius", q["radius"])
        w.setdefault("path", P)
        if not good(w["radius"]) or any(isinstance(x, list) != flat for x in w["radius"]) or not (isinstance(w["path"], list) and len(w["path"]) == len(P) and all(isinstance(x, list) and len(x) == 3 and all(is_num(v) for v in x) for x in w["path"])):
            R.err(path + "/swells", "the second radius list and the second path have as many entries as the first (%d)" % len(P), "Point by point, where the limb goes as the quantity rises to 1.")
            return False
        quantities.add(w["by"] if isinstance(w["by"], str) else "?")
    q["radii"] = [float(x[0] if isinstance(x, list) else x) for x in q["radius"]]
    if flat:
        q["deeps"] = [float(x[1]) for x in q["radius"]]
    return True


def oval(sh):
    """a hollow tube of an oval section, which only a body can draw: [across, deep] in its radius list, or in that of its bore"""
    pair = lambda v: isinstance(v, list) and any(isinstance(x, list) for x in v)
    good = lambda v: isinstance(v, list) and all(is_num(x) and x > 0 or isinstance(x, list) and len(x) == 2 and all(is_num(y) and y > 0 for y in x) for x in v)
    return "bore" in sh and "tied" not in sh and (pair(sh.get("radius")) or pair(sh["bore"])) and good(sh.get("radius")) and (good(sh["bore"]) or is_num(sh["bore"]))


def from_limb(sh):
    """a limb that swells, that has folds inside, or that is hollow and oval, as the body it is"""
    if sh.get("type") != "tube" or not isinstance(sh.get("radius"), list) or not isinstance(sh.get("path"), list) or any(isinstance(x, list) for x in sh["radius"]) and not oval(sh):
        return None
    w, bore = sh.get("swells") or {}, sh["bore"] if isinstance(sh.get("bore"), list) else [sh["bore"]] * len(sh["path"]) if "bore" in sh else None
    if not isinstance(w, dict) or not all(isinstance(q, list) and len(q) == 3 and all(is_num(v) for v in q) for q in sh["path"]):
        return None
    name = sh.setdefault("name", "limb-%d" % len(sh["path"]))
    limb = {"path": sh["path"], "radius": sh["radius"], "ends": ["cut", "cut"] if bore else ["round", "round"]}
    inner = {"path": sh["path"], "radius": bore}
    if bore:        # it opens at both ends
        P, n = sh["path"], len(sh["path"])
        xyz = lambda q: (q[0] * math.sin(math.radians(q[2])), q[1], q[0] * math.cos(math.radians(q[2])))
        out = []
        thin = lambda x: min(x) if isinstance(x, list) else x
        for a, b, r in ((P[0], P[1], thin(bore[0])), (P[n - 1], P[n - 2], thin(bore[-1]))):
            a, b = xyz(a), xyz(b)
            L = math.dist(a, b) or 1
            q = tuple(a[k] + (a[k] - b[k]) * r / L for k in range(3))
            out.append([round(math.hypot(q[0], q[2]), 3), round(q[1], 3), round(math.degrees(math.atan2(q[0], q[2])), 2)])
        inner = {"path": out[:1] + P[1:-1] + out[1:], "radius": bore}
    for q, k in ((limb, "radius"), (inner, "bore")):
        q.update({x: sh[x] for x in ("roll", "_level") if x in sh and oval(sh)})
        if w and (bore or q is limb):
            q["swells"] = {"by": w.get("by"), "radius": w.get(k, q["radius"])}
    new = {"type": "body", "name": name, "material": sh["material"], "limbs": [limb], "hollows": [{"name": name + "-inside", "limbs": [inner], "material": sh["material"]}] if bore else []}
    return dict(new, **{k: sh[k] for k in ("clip", "loose") if k in sh})


def fibres_ok(R, path, sh):
    if "fibres" in sh and sh["fibres"] not in ("along", "round", "slant"):
        R.err(path + "/fibres", "fibres is \"along\", \"round\" or \"slant\"", "Which way they run, by the limbs: along them, round them, or slantwise between the two.")
    elif "fibres" in sh and "pattern" in sh:
        R.err(path + "/pattern", "`fibres` draws the cut face as well, and `pattern` would draw it another way", "Keep one of the two.")


def wave_ok(R, path, sh, P):
    w = sh["wave"]
    if isinstance(w, str):
        other = next((q for p in P for q in p["shapes"] if isinstance(q, dict) and q.get("type") == "body" and q.get("name") == w), None)
        if other is None or other is sh or not isinstance(other.get("wave"), dict):
            R.err(path, "'%s' goes along with the squeeze of %r, and no other body of that name has a `wave` of its own" % (sh.get("name"), w), "Name the body along which it runs, or write the wave out here.")
            return False
        return True
    if not isinstance(w, dict) or set(w) - {"by", "path", "squeeze", "wide", "bulge", "strength"} or not {"by", "path", "squeeze", "wide"} <= set(w):
        R.err(path, "a wave is {\"by\": quantity, \"path\": [...], \"squeeze\": 0.6, \"wide\": 1.4} and may have a bulge, or it is the name of a body that has one", "The quantity goes from 0, at the start of the path, to 1, at its end: a clock, or what a step sweeps.")
        return False
    n = len(R.errors)
    if not (isinstance(w["path"], list) and len(w["path"]) >= 2 and all(isinstance(q, list) and len(q) == 3 and all(is_num(v) for v in q) for q in w["path"])) or len({str(q) for q in w["path"]}) != len(w["path"]):
        R.err(path + "/path", "the way of a wave is a list of two or more places, each another one", "The middle line of the hollow, from where the squeeze begins to where it ends.")
    q = w["squeeze"] if isinstance(w["squeeze"], list) else [w["squeeze"]] * 2
    if len(q) != 2 or not all(is_num(v) and 0.05 <= v <= 0.95 for v in q):
        R.err(path + "/squeeze", "squeeze is how much narrower the hollow grows: 0.05 to 0.95, or two such numbers, for the start and the end", "0.5 leaves half of its width.")
    if not is_num(w["wide"]) or w["wide"] <= 0:
        R.err(path + "/wide", "wide is a number above 0: how far the ring reaches to either side", "About as much as the hollow is wide.")
    if not is_num(w.get("bulge", 0)) or not 0 <= w.get("bulge", 0) <= 0.6:
        R.err(path + "/bulge", "bulge is 0 to 0.6: how much wider the hollow is just before the ring", "0.25 for a mouthful in a gullet.")
    for k in ("by", "strength"):
        if not isinstance(w.get(k, "drive"), str):
            R.err(path + "/" + k, "%s names a quantity" % k, "A clock, or a table of one." if k == "by" else "0 where nothing squeezes, 1 at full strength.")
    return len(R.errors) == n


def cuts_in(d):
    c = d.get("cut") if isinstance(d.get("cut"), dict) else {}
    return {k: v for w in (c.get("layers"), c.get("boxes")) if isinstance(w, dict) for k, v in w.items() if isinstance(v, dict) and set(v) == {"lo", "hi"} or isinstance(v, list) and len(v) == 2 and all(is_num(x) for x in v)}


def coat_swells(d, P):
    """a body that lies over one that swells, and has no `swells` of its own, grows along with it: by as much as the other does
    where its own line runs"""
    import outline as OL
    mute = type("Mute", (), {"err": lambda self, *a: None})()
    B = {sh["name"]: sh for p in P for sh in p["shapes"] if isinstance(sh, dict) and sh.get("type") == "body" and isinstance(sh.get("name"), str) and isinstance(sh.get("limbs"), list)}
    for sh in B.values():
        host = B.get(sh.get("over")) if isinstance(sh.get("over"), str) else None
        if not host or host is sh or not all(isinstance(l, dict) for l in sh["limbs"] + host["limbs"]) or any("swells" in l for l in sh["limbs"]):
            continue
        W = [l["swells"] for l in host["limbs"] if isinstance(l.get("swells"), dict)]
        if not W or len({str(w.get("by")) for w in W}) != 1:
            continue
        try:
            F = OL.Frame(d)

            def as_it_is(grown):
                L = [dict({k: copy.deepcopy(v) for k, v in l.items() if k != "swells"}, **{k: copy.deepcopy(l["swells"][k]) for k in ("path", "radius") if grown and k in l.get("swells", {})}) for l in host["limbs"]]
                if not all([limb_ok(mute, "", l, set()) for l in L]):
                    raise ValueError
                return Solid(F, dict(host, hollows=[], inlays=[], limbs=L))
            A, Z = as_it_is(False), as_it_is(True)
            new = []
            for l in sh["limbs"]:
                r = l["radius"] if isinstance(l["radius"], list) else [l["radius"]] * len(l["path"])
                g = [max(0.0, A.out(q) - Z.out(q)) for q in (OL.loc(*F.point(p)) for p in l["path"])]
                new.append(dict(l, swells={"by": W[0]["by"], "radius": [[round(x + e, 4) for x in v] if isinstance(v, list) else round(v + e, 4) for v, e in zip(r, g)]}))
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):         # (what is written wrongly is said where it is checked)
            continue
        sh["limbs"] = new


def expand(R, d, check_keys):
    """check the bodies and valves, and write out what follows from them: a hollow becomes a shape of the part it belongs to, the
    folds along a hollow become its ridges. Afterwards every limb has radii"""
    P = [p for p in d.get("parts") or [] if isinstance(p, dict) and isinstance(p.get("shapes"), list)]
    KNOWN.clear()
    CUTS.clear()
    _MOOD.clear()
    CUTS.update(cuts_in(d))
    home, layers = {p.get("id"): p for p in P}, dict((d.get("cut") or {}).get("layers") or {}, **((d.get("cut") or {}).get("boxes") or {}))
    role = lambda sh: ((d.get("materials") or {}).get(sh.get("material")) or {}).get("role", sh.get("material")) if isinstance(sh.get("material"), str) else None
    folded = {sh.get("on") for p in P for sh in p["shapes"] if isinstance(sh, dict) and sh.get("type") == "folds"}
    for p in P:
        for j, sh in enumerate(p["shapes"]):
            if isinstance(sh, dict) and sh.get("type") == "tube" and oval(sh):
                two = lambda x: x if isinstance(x, list) else [x, x]
                bore = sh["bore"] if isinstance(sh["bore"], list) else [sh["bore"]] * len(sh["radius"])
                bad = next(((k, b, r) for k, (b, r) in enumerate(zip(bore, sh["radius"])) if any(x >= 0.97 * y for x, y in zip(two(b), two(r)))), None)
                if bad:
                    R.err("parts/%d/shapes/%d/bore" % (d["parts"].index(p), j), "at point %d the hollow (%s) leaves no wall in a tube of %s" % (bad[0] + 1, bad[1], bad[2]), "Make it about four fifths of the tube there, across and deep.")
                    return
            if isinstance(sh, dict) and sh.get("type") == "tube" and (oval(sh) or isinstance(sh.get("swells"), dict) and ("bore" in sh or role(sh) not in ("muscle", "nerve")) or "bore" in sh and sh.get("name") in folded) and "sheath" not in sh:
                p["shapes"][j] = from_limb(sh) or sh
                for q in P:
                    for f in q["shapes"]:
                        if isinstance(f, dict) and f.get("type") == "folds" and f.get("on") == sh.get("name"):
                            f["on"] = "%s-inside" % sh["name"]
    import inner as IN
    coat_swells(d, P)
    B, H, I, new = {}, {}, set(), []
    for i, p in enumerate(P):
        for j, sh in enumerate(p["shapes"]):
            path = "parts/%d/shapes/%d" % (d["parts"].index(p), j)
            if not isinstance(sh, dict) or sh.get("type") not in NEW:
                continue
            n = len(R.errors)
            check_keys(R, path, sh, *NEW[sh["type"]])
            if len(R.errors) > n:
                continue
            if "clip" in sh and sh["clip"] not in layers:
                R.err(path + "/clip", "unknown cut layer %r" % (sh["clip"],), "Name a layer under cut/layers.")
                continue
            if sh["type"] == "valve":
                continue
            by = set()
            if not isinstance(sh["limbs"], list) or not 1 <= len(sh["limbs"]) <= 24 or not all([limb_ok(R, "%s/limbs/%d" % (path, k), q, by) for k, q in enumerate(sh["limbs"])]):
                if len(R.errors) == n:
                    R.err(path + "/limbs", "a body is blended from 1 to 24 limbs", "One for each chamber or lobe that shows in its outline.")
                continue
            if "blend" in sh and not (is_num(sh["blend"]) and sh["blend"] > 0):
                R.err(path + "/blend", "blend is a number above 0: how far two limbs flow into one another", "About a quarter of the largest radius; less leaves a deeper groove.")
                continue
            if "pattern" in sh and sh["pattern"] not in IN.PATTERNS:
                R.err(path + "/pattern", "pattern is one of %s" % ", ".join(IN.PATTERNS), "What its cut face looks like; without it the tissue's own grain.")
            fibres_ok(R, path, sh)
            if "opaque" in sh and (sh["opaque"] is not True or "clip" not in sh):
                R.err(path + "/opaque", "opaque is true, on a body that is cut open", "Give the body its cut, or leave opaque out: a whole body hides what lies in it anyway.")
            if "wave" in sh and not wave_ok(R, path + "/wave", sh, P):
                continue
            if role(sh) == "bone" and sh.get("inlays"):       # the firm shell round the sponge and the marrow
                sh.setdefault("pattern", "plain")
            for k in ("lining", "skin"):
                if k in sh and not (isinstance(sh[k], dict) and set(sh[k]) == {"thickness", "material"} and is_num(sh[k]["thickness"]) and sh[k]["thickness"] > 0):
                    R.err(path + "/" + k, "%s is {\"thickness\": number, \"material\": role}: a thin coat %s the wall, seen on its cut face" % (k, "inside" if k == "lining" else "outside"), "For example {\"thickness\": 0.2, \"material\": \"membrane\"}.")
            names = {q.get("name") for q in sh["limbs"]}
            hs = sh.get("hollows", [])
            for k, h in enumerate(hs if isinstance(hs, list) else [None]):
                q = "%s/hollows/%d" % (path, k)
                if not isinstance(h, dict) or set(h) - HOLLOW or not {"name", "limbs"} <= set(h) or not isinstance(h["limbs"], list) or not h["limbs"]:
                    R.err(q, "a hollow is {\"name\", \"limbs\": [...]} and may have part, material, beside and pillars", "Its limbs are written like those of the body, and lie inside them.")
                    continue
                if not all([limb_ok(R, "%s/limbs/%d" % (q, m), l, by) for m, l in enumerate(h["limbs"])]) or not all([limb_ok(R, "%s/pillars/%d" % (q, m), l, by) for m, l in enumerate(h.get("pillars") or [])]):
                    continue
                if isinstance(h.get("beside"), str):
                    h["beside"] = [h["beside"]]
                for b in h.get("beside") or []:
                    if b not in names:
                        R.err(q + "/beside", "no limb of this body is called %r" % (b,), "Name the limb that this hollow wraps round, with \"name\" in limbs.")
                if h.get("part", p.get("id")) not in home:
                    R.err(q + "/part", "unknown part %r" % (h["part"],), "Name a part that is there (its `shapes` may be an empty list), or leave it out.")
                    continue
                if h["name"] in H or h["name"] in B:
                    R.err(q + "/name", "two things are called '%s'" % h["name"], "Give each hollow a name of its own.")
                H[h["name"]] = (h, sh)
                cut = {"clip": sh["clip"]} if "clip" in sh else {}
                new.append((home[h.pop("part", p.get("id"))], dict({"type": "hollow", "name": h["name"], "of": sh["name"], "material": h.pop("material", "membrane")}, **cut)))
            il = sh.get("inlays", [])
            for k, h in enumerate(il if isinstance(il, list) else [None]):
                q = "%s/inlays/%d" % (path, k)
                if not IN.inlay_ok(R, q, h, limb_ok, by):
                    continue
                if h.get("part", p.get("id")) not in home:
                    R.err(q + "/part", "unknown part %r" % (h["part"],), "Name a part that is there (its `shapes` may be an empty list), or leave it out.")
                    continue
                if h["name"] in H or h["name"] in B or h["name"] in I:
                    R.err(q + "/name", "two things are called '%s'" % h["name"], "Give each inlay a name of its own.")
                I.add(h["name"])
                cut = {"clip": sh["clip"]} if "clip" in sh else {}
                new.append((home[h.pop("part", p.get("id"))], dict({"type": "inlay", "name": h["name"], "of": sh["name"], "material": h.pop("material")}, **cut)))
            if len(by) > 3:
                R.err(path, "the limbs of one body follow %d quantities (%s)" % (len(by), ", ".join(sorted(by))), "At most three: the chambers that squeeze together share one.")
            sh["by"] = sorted(by)
            if sh["name"] in B:
                R.err(path + "/name", "two bodies are called '%s'" % sh["name"], "Give each a name of its own.")
            B[sh["name"]] = sh
    for k, sh in B.items():
        if "over" not in sh:
            continue
        host = B.get(sh["over"]) if isinstance(sh["over"], str) else None
        if host is None or host is sh:
            R.err("parts", "'%s' lies over %r, and no other body is called that" % (k, sh["over"]), "Name the body that it lies on: %s." % ", ".join(x for x in B if x != k and "over" not in B[x]))
        elif "over" in host:
            R.err("parts", "'%s' lies over '%s', which itself lies over '%s': only one coat may lie on a body this way" % (k, sh["over"], host["over"]), "Write \"over\": \"%s\" for both, and make '%s' the fatter of the two: the thinner coat stands before it on the cut face. Or make '%s' an inlay of '%s', with an `inset`." % (host["over"], k, sh["over"], k))
    if R.errors:
        return
    KNOWN.update(B)
    for p, sh in new:
        p["shapes"].append(sh)
    for p in P:       # folds along the inside of a hollow: its ridges
        keep = []
        for j, sh in enumerate(p["shapes"]):
            if not isinstance(sh, dict) or sh.get("type") != "folds" or sh.get("on") not in H:
                keep.append(sh)
                continue
            path = "parts/%d/shapes/%d" % (d["parts"].index(p), j)
            b = sh.get("between", [0.1, 0.9])
            if not isinstance(sh.get("count"), int) or not 3 <= sh["count"] <= 60 or not (is_num(sh.get("height")) and sh["height"] > 0) or not (isinstance(b, list) and len(b) == 2 and all(is_num(x) for x in b) and 0 <= b[0] < b[1] <= 1):
                R.err(path, "folds along a hollow have a count of 3 to 60, a height above 0, and run between two shares of its length", "For example {\"type\": \"folds\", \"on\": \"%s\", \"count\": 16, \"height\": 0.4, \"between\": [0.3, 1]}." % sh["on"])
                continue
            arc = sh.get("arc")
            if sh.get("way", "along") not in ("along", "round") or not (arc is None or isinstance(arc, list) and len(arc) == 2 and all(is_num(x) for x in arc) and 0 < arc[1] - arc[0] <= 360) or not (isinstance(sh.get("fine", 0), int) and 0 <= sh.get("fine", 0) <= 240):
                R.err(path, "folds in a hollow run \"along\" it (the default) or \"round\" it, all round or over an arc of [from, to] degrees (0 faces away from the main axis), with 0 to 240 fine strands between them", "For example \"fine\": 90, \"way\": \"round\", \"arc\": [-60, 60].")
                continue
            H[sh["on"]][0].setdefault("ridges", []).append(dict({k: sh[k] for k in ("count", "height", "material")}, between=b, **{k: sh[k] for k in ("fine", "way", "arc") if k in sh}))
        p["shapes"][:] = keep
    import outline as OL
    F = OL.Frame(d)
    for i, p in enumerate(P):
        for j, sh in enumerate(p["shapes"]):
            if isinstance(sh, dict) and sh.get("type") == "valve":
                valve(R, F, "parts/%d/shapes/%d" % (d["parts"].index(p), j), sh, H, check_keys)
    if R.errors:
        return
    for k, sh in B.items():
        S = solid(d, sh)
        for h in S.hollows:
            if all(S.out(q[0]) > max(q[1], q[3]) for l in h[1] for q in l.C):       # (one that only bites into it is a socket)
                R.err("parts", "the hollow '%s' lies outside its body '%s'" % (h[0], k), "Lead a limb of the body round it.")
        idle(R, sh, S)
        if isinstance(sh.get("wave"), dict):
            along(R, k, sh, S)
    IN.looked(R, d, B)


# ---------------- how it stands when it swells ----------------
class Wave:
    """a squeeze that runs along a line through a body (assets/runtime/body.js, Wave, is the twin): at each place of the line how much
    narrower the way through is when the squeeze has come so far; the wall round it keeps its thickness of flesh"""

    def __init__(self, w, S):
        P = [loc_of(q) for q in w["path"]]
        n = 64 if len(P) > 2 else 24
        raw = [SF.spline(P, i * (len(P) - 1) / n) for i in range(n + 1)] if len(P) > 2 else [tuple(P[0][k] + (P[1][k] - P[0][k]) * i / n for k in range(3)) for i in range(n + 1)]
        self.C, self.D = raw, [0.0]
        for a, b in zip(raw, raw[1:]):
            self.D.append(self.D[-1] + math.dist(a, b))
        self.long, self.wide, self.bulge = self.D[-1] or 1e-6, w["wide"], w.get("bulge", 0.0)
        self.most = w["squeeze"] if isinstance(w["squeeze"], list) else [w["squeeze"]] * 2
        self.R = [self.room(S, raw, i) for i in range(len(raw))]
        self.v = 0.0

    def axes(self, i):
        """across the line, and as near to the reader as it can be, at a stretch of it"""
        a, b = self.C[min(i, len(self.C) - 2)], self.C[min(i, len(self.C) - 2) + 1]
        L = math.dist(a, b) or 1.0
        t = tuple((b[k] - a[k]) / L for k in range(3))
        o = SF._flat((0.0, 0.0, 1.0) if abs(t[2]) < 0.95 else (1.0, 0.0, 0.0), t, None)
        return (t[1] * o[2] - t[2] * o[1], t[2] * o[0] - t[0] * o[2], t[0] * o[1] - t[1] * o[0]), o

    def room(self, S, C, i):
        """how far the hollow reaches from a place of the line: to either side, to the front and to the back (into another way that opens
        there no further than twice the least)"""
        inn = (lambda p: min(S.hollow(h, p) for h in S.hollows)) if S.hollows else S.out
        c, least = C[i], max(1e-6, -inn(C[i]))
        if least <= 1e-6:
            return [least] * 4
        u, o = self.axes(i)
        out = []
        for d, s in ((u, 1), (u, -1), (o, 1), (o, -1)):
            r = least
            for _ in range(24):
                v = inn(tuple(c[k] + d[k] * s * r for k in range(3)))
                if v > -4e-3 * least:
                    break
                r = min(2 * least, r - v)
            out.append(r)
        return out

    def tight(self, s):
        """how much narrower at so far along the line: 0 as at rest, 1 shut"""
        v = self.v
        if v <= 0 or v >= 1:
            return 0.0
        up = lambda x: (lambda y: y * y * (3 - 2 * y))(max(0.0, min(1.0, x)))
        at, on = v * self.long, up(v / 0.1) * up((1 - v) / 0.1)
        ring = lambda x: (1 - x * x) ** 2 if abs(x) < 1 else 0.0
        return on * ((self.most[0] + (self.most[1] - self.most[0]) * v) * ring((s - at) / self.wide) - self.bulge * ring((s - at) / self.wide - 1.4))

    def foot(self, p):
        """the nearest place of the line: (how far off, that point, how far along, the room there in this direction)"""
        best = None
        for i, (a, b) in enumerate(zip(self.C, self.C[1:])):
            v = tuple(b[k] - a[k] for k in range(3))
            f = max(0.0, min(1.0, sum((p[k] - a[k]) * v[k] for k in range(3)) / (sum(x * x for x in v) or 1e-12)))
            c = tuple(a[k] + v[k] * f for k in range(3))
            e = math.dist(c, p)
            if best is None or e < best[0]:
                best = (e, c, self.D[i] + (self.D[i + 1] - self.D[i]) * f, i, f)
        r, c, s, i, f = best
        u, o = self.axes(i)
        x, y = (sum((p[k] - c[k]) * w[k] for k in range(3)) for w in (u, o))
        L = math.hypot(x, y) or 1e-6
        W = [a + (b - a) * f for a, b in zip(self.R[i], self.R[i + 1])]
        return r, c, s, 1 / (math.hypot(x / L / W[x < 0], y / L / W[2 + (y < 0)]) or 1e-6)

    def go(self, p, back=False):
        """where a place of the body goes; back: where a place was at rest"""
        r, c, s, R = self.foot(p)
        q = self.tight(s)
        if abs(q) < 1e-5 or r < 1e-6:
            return p
        K = R * R * (1 - (1 - q) ** 2)
        if back:
            to = r / (1 - q) if r <= R * (1 - q) else math.sqrt(max(0.0, r * r + K))
        else:
            to = r * (1 - q) if r <= R else math.sqrt(max((0.15 * r) ** 2, r * r - K))
        return tuple(c[k] + (p[k] - c[k]) * to / r for k in range(3))


def follows(sh):
    """what a body's shape goes by: the quantities of its own limbs, and of the body it lies on, and that of a squeeze that runs along it"""
    host = KNOWN.get(sh.get("over"))
    return set(sh.get("by") or []) | (set(host.get("by") or []) if host else set())


def wave_of(sh):
    w = sh.get("wave")
    return KNOWN.get(w, {}).get("wave") if isinstance(w, str) else w


def moods():
    """the shapes that the bodies of the subject can take, one after another: at rest, each quantity at its end, all of them, half way"""
    Q = sorted({q for b in KNOWN.values() for q in b.get("by") or []})
    return [{q: 1.0} for q in Q] + ([{q: 1.0 for q in Q}] if len(Q) > 1 else []) + ([{q: 0.5 for q in Q}] if Q else [])      # (a squeeze that runs along one is gone again at either end of its way)


def swollen(d, name, Q):
    """the field of a body with its quantities there, and the squeeze that runs along it ((field, wave or None))"""
    sh = KNOWN[name]
    host, w = KNOWN.get(sh.get("over")), wave_of(sh)
    key = (name, json.dumps({q: v for q, v in Q.items() if q in follows(sh) or w and q == w["by"]}, sort_keys=True))
    if key not in _MOOD:
        import inner as IN
        F = OL_frame(d)

        def at(l):
            w = l.get("swells")
            v = Q.get(w["by"], 0.0) if w else 0.0
            if not v:
                return l
            mix = lambda a, b: [x + (y - x) * v for x, y in zip(a, b)] if isinstance(a, list) else a + (b - a) * v
            P = [tuple(mix(list(loc_of(a)), list(loc_of(b)))) for a, b in zip(l["path"], w["path"])]
            r = [mix(a, b) for a, b in zip(l["radius"], w["radius"])]
            new = dict({k: x for k, x in l.items() if k not in ("radii", "deeps", "swells")}, path=[q[:3] for q in IN.polar([(p, 0.0) for p in P])], radius=r, radii=[float(x[0] if isinstance(x, list) else x) for x in r])
            return dict(new, deeps=[float(x[1]) for x in r]) if isinstance(r[0], list) else new
        body = lambda b: dict(b, limbs=[at(l) for l in b["limbs"]], hollows=[dict(h, limbs=[at(l) for l in h["limbs"]], **({"pillars": [at(l) for l in h["pillars"]]} if h.get("pillars") else {})) for h in b.get("hollows") or []])
        S = Solid(F, body(sh), Solid(F, body(host)) if host else None)
        wave = None
        if w:
            owner = sh["wave"] if isinstance(sh["wave"], str) else name
            wave = Wave(w, S if owner == name else swollen(d, owner, {q: v for q, v in Q.items() if q != w["by"]})[0])
            wave.v = Q.get(w["by"], 0.0)
        _MOOD[key] = (S, wave)
    return _MOOD[key]


def OL_frame(d):
    import outline as OL
    return OL.Frame(d)


_MOOD = {}


def glimpse(S, wave, sh, w, eye, way, far):
    """what the reader meets first of a body along a line from the eye: (how far off, the name of the piece: the body, a hollow of it
    or an inlay), or None. w: what the cut takes away"""
    import solids as SO
    a = tuple(eye[k] - 0.0 for k in range(3))
    box = [(min(q[0][k] - max(q[1], q[3]) for l in S.limbs for q in l.C), max(q[0][k] + max(q[1], q[3]) for l in S.limbs for q in l.C)) for k in range(3)]
    t0, t1 = 0.0, far
    for k in range(3):
        if abs(way[k]) < 1e-9:
            if not box[k][0] <= a[k] <= box[k][1]:
                return None
            continue
        u, v = sorted(((box[k][0] - a[k]) / way[k], (box[k][1] - a[k]) / way[k]))
        t0, t1 = max(t0, u), min(t1, v)
    if t0 >= t1:
        return None
    fine, t, cut, was = 0.012 * S.size, t0, True, None
    while t <= t1:
        x = tuple(a[k] + way[k] * t for k in range(3))
        if w and SO.taken(x, w):
            step = 0.03 * S.size
            if isinstance(w, dict):         # straight on to where the box of the cut ends
                out = [((lim - a[k]) / way[k]) for k in range(3) for lim in (w["lo"][k], w["hi"][k]) if lim is not None and abs(way[k]) > 1e-9]
                step = max(1e-4 * S.size, min([v - t for v in out if v > t] or [far]) + 1e-4 * S.size)
            t, cut = t + step, True
            continue
        y = wave.go(x, True) if wave else x
        v = S.at(y)
        if v > (0.0 if cut else fine):
            t, cut, was = t + max(fine, 0.8 * v), False, y
            continue
        if cut:         # on the face of the cut: the last inlay that lies there
            return t, next((h[0] for h in reversed(S.inlays) if S.inlay(h, y) <= 0), sh["name"])
        near = min(((abs(S.hollow(h, y)), h[0]) for h in S.hollows), default=None)
        return t, near[1] if near and near[0] < abs(S.out(y)) else sh["name"]
    return None


class Steady:
    """which places of the drawing still belong to their part whatever the bodies do (where a label's line may end)"""

    def __init__(self, d):
        self.d, self.known = d, {}
        self.on = bool(moods()) and bool(KNOWN)
        if not self.on:
            return
        owner = {sh["name"]: p["id"] for p in d["parts"] for sh in p["shapes"] if sh.get("name")}
        self.mine = {n: {owner.get(n)} for b in KNOWN.values() for n in [b["name"]] + [h["name"] for h in (b.get("hollows") or []) + (b.get("inlays") or [])]}
        self.over = {}
        for p in d["parts"]:
            for sh in p["shapes"]:
                if sh.get("type") == "units" and sh.get("in") in self.mine:
                    self.mine[sh["in"]].add(p["id"])
                if sh.get("type") == "vessels" and sh.get("lines"):
                    host = sh["on"] if sh["on"] in KNOWN else next((b["name"] for b in KNOWN.values() if any(h["name"] == sh["on"] for h in b.get("hollows") or [])), None)
                    if host and (follows(KNOWN[host]) or wave_of(KNOWN[host])):
                        self.over.setdefault(p["id"], []).append((host, sh))
        self.lines = {}
        self.whole = {p["id"] for p in d["parts"] if p["shapes"] and all(sh.get("name") in self.mine and sh["type"] in ("body", "hollow", "inlay") or sh["type"] == "units" and sh.get("in") in self.mine or sh["type"] == "vessels" and p["id"] in self.over for sh in p["shapes"] if not sh.get("auto"))}

    def line(self, cam, p):
        """from the eye to a place: (the eye, the way, how far)"""
        back = cam.z if cam.up else (-cam.z[1], cam.z[0], cam.z[2])
        eye = tuple(back[k] * cam.dist + (cam.center + cam.pan if k == 1 else 0.0) for k in range(3))
        L = math.dist(eye, p)
        return eye, tuple((p[k] - eye[k]) / L for k in range(3)), L

    def there(self, cam, p, Q):
        """the part whose body the reader sees at this place of the page, and how far off"""
        eye, way, L = self.line(cam, p)
        got = [g + (n,) for n, b in KNOWN.items() for g in [glimpse(*swollen(self.d, n, Q), b, CUTS.get(b.get("clip")), eye, way, 2 * L)] if g]
        return min(got) if got else None

    def moved(self, pid, Q):
        """the wide lines of a part's vessels, gone along with the body they lie on: [(place, half its width)]"""
        key = (pid, json.dumps(Q, sort_keys=True))
        if key not in self.lines:
            out = []
            for host, sh in self.over[pid]:
                A, (B, wave) = swollen(self.d, host, {}), swollen(self.d, host, Q)
                A = A[0]
                near = lambda S: S.limbs + (S.host.limbs if S.host else [])
                for L in sh["lines"]:
                    if max(q[3] for q in L) < 0.35 * sh["width"]:
                        continue
                    for r, s, f, w in L:
                        p = borne(near(A), near(B), loc_of([r, s, f]))
                        out.append((wave.go(p) if wave else p, w))
            self.lines[key] = out
        return self.lines[key]

    def ok(self, pid, p, cam, sure=False):
        """does this place show its part in every shape the bodies take? Where it shows something else at rest already: False for a part
        that is all body, and True for one that has other pieces too, which nobody asks here (with `sure`: False)"""
        if not self.on:
            return True
        p = tuple(p[:3])
        key = (pid, p, cam.x, cam.y, cam.dist, cam.pan, cam.center)
        if key not in self.known:
            self.known[key] = self._ok(pid, p, cam)
        return bool(self.known[key]) if sure or pid in self.whole else self.known[key] is not False

    def tag(self, pid, pts, cam):
        """points that no choice could keep on their part go along with the body: their fourth member names it (player-2.js, borneOf)"""
        F = OL_frame(self.d)
        import outline as OL
        for a in pts:
            p = OL.spot(F, a)
            if len(a) == 3 and not self.ok(pid, p, cam):
                g = self.there(cam, p, {})
                host = min(((min(math.dist(p, loc_of(q[:3])) for L in sh["lines"] for q in L), h) for h, sh in self.over.get(pid, ())), default=(0, g and pid in self.mine.get(g[1], ()) and g[2]))[1]
                if host:
                    a.append("on " + host)

    def _ok(self, pid, p, cam):
        def shows(Q):
            g = self.there(cam, p, Q)
            if g and pid in self.mine.get(g[1], ()):
                return True
            if pid not in self.over:
                return False
            at = cam.project([p])[0]
            L = self.line(cam, p)[2]
            px = 0.5 * 800 / cam.t / L
            for q, w in self.moved(pid, Q):
                a = cam.project([q])[0]
                if a and at and math.dist(a, at) < max(2.5, w * px + 1.0) and (not g or self.line(cam, q)[2] < g[0] + 0.12 * KNOWN[g[2]].get("_size", 1.0) + 2 * w):
                    return True
            return False
        return all(shows(Q) for Q in moods()) if shows({}) else None


def borne(A, B, p):
    """where a place near these limbs goes as they become those (body.js, carriedBy)"""
    top, w, to = max(l.top for l in A), 0.0, [0.0, 0.0, 0.0]
    for l, m in zip(A, B):
        if l.below(p) > top:
            continue
        best = None
        for i, (a, v, k, ra, da, rb, db, o) in enumerate(l.S):
            t = max(0.0, min(1.0, sum((p[j] - a[j]) * v[j] for j in range(3)) * k))
            e = math.dist(p, tuple(a[j] + t * v[j] for j in range(3))) - ra - da * t
            if best is None or e < best[0]:
                best = (e, i, t)
        s = (l.at(p) ** 2 + 0.02 * l.top * l.top) ** -1.5
        w += s
        (a, v, _, ra, da), (c, u, _, rc, dc) = l.S[best[1]][:5], m.S[best[1]][:5]
        t = best[2]
        g = (rc + dc * t) / (ra + da * t)
        for j in range(3):
            x = a[j] + t * v[j]
            to[j] += s * (c[j] + t * u[j] + (p[j] - x) * g - p[j])
    return tuple(p[j] + to[j] / w for j in range(3)) if w else p


def beyond(d, step):
    """points of the bodies where, swollen, they reach outside their shape at rest: [(x, y, z, part)]"""
    out = []
    for p in d["parts"]:
        for sh in p["shapes"]:
            if sh.get("type") != "body" or sh.get("name") not in KNOWN or not (sh.get("by") or follows(sh)):
                continue
            S0 = swollen(d, sh["name"], {})[0]
            for Q in moods():
                S, _ = swollen(d, sh["name"], Q)
                if S is not S0:
                    f = 0.16 * S.size
                    out += [q + (p["id"],) for q in cover(S.limbs, S.out, lambda q: S.at(q) < 0.08 * S.size, max(f, 0.6 * step)) if S0.skin(q) > 0.04 * S0.size]
    return out


def along(R, name, sh, S):
    """does the squeeze run through the body, or beside it?"""
    W = Wave(sh["wave"], S)
    if sum(r[0] <= 1e-6 for r in W.R) > 0.5 * len(W.R):
        R.err("parts", "the wave of '%s' runs %s" % (name, "beside its hollow for most of its way" if S.hollows else "outside it"), "Its path is the middle line of the hollow: take the points of the hollow's own limbs.")
    elif W.wide > 0.5 * W.long:
        R.warn("parts", "the wave of '%s' is %.2g wide to either side, and its way is only %.2g long: it squeezes all of it at once and is not seen to travel" % (name, W.wide, W.long), "Give it a longer path, or make it about %.2g wide." % (0.2 * W.long))


def idle(R, sh, S):
    """a limb that swells deep under the surface of its own body: the page moves the surface that is there at rest, each place with the
    limbs near it, and a limb that no place is near moves none (body.js, carriedBy). S: the body at rest"""
    ways = [(math.cos(b) * math.cos(a), math.sin(b), math.cos(b) * math.sin(a)) for b in (-1.2, -0.6, 0.0, 0.6, 1.2) for a in (math.pi * i / 6 for i in range(12))]
    for what, asked, limbs, f in [(None, sh["limbs"], S.limbs, S.out)] + [(h[0], w["limbs"], h[1], lambda p, h=h: S.hollow(h, p)) for h, w in zip(S.hollows, sh.get("hollows") or [])]:
        for i, q in enumerate(asked):
            if not isinstance(q.get("swells"), dict) or len(asked) < 2:
                continue
            A, near = limbs[i], 0.0
            for a in [A.C[j] for j in dict.fromkeys(round(k * (len(A.C) - 1) / 8) for k in range(9))]:
                for v in ways:
                    t = 0.0
                    for _ in range(40):         # out to the surface there
                        p = tuple(a[0][k] + v[k] * t for k in range(3))
                        g = f(p)
                        if g > -0.01 * S.size:
                            break
                        t -= g
                    e = [(l.at(p) ** 2 + 0.02 * l.top * l.top) ** -1.5 for l in limbs if l.below(p) <= max(x.top for x in limbs)]
                    near = max(near, (A.at(p) ** 2 + 0.02 * A.top * A.top) ** -1.5 / (sum(e) or 1))
            if near < 0.25:         # (the limbs of a heart come to 1, those of a disc between two bones to 0.55 and more, one in the middle of a slab to 0.06)
                name = "the limb '%s'" % q["name"] if q.get("name") else "limb %d" % (i + 1)
                R.warn("parts", "%s of %s swells, and nothing is seen of it: at rest it lies deep in the other limbs, so no surface goes along with it" % (name, "'%s'" % (what or sh["name"])),
                       "Let it come near the surface at rest: lead its path there, or give it a radius that reaches it. A mound that rises on a flat place is best a small body of its own, in a part that moves up through it.")


def shows_through(R, d, nodes, size, cuts):
    """what lies whole behind the cut face of a body, in its solid: the page paints that face where the far side of the body is, so
    such a thing is seen in front of it, as if through glass. nodes: every solid as the page opens"""
    import lens as LN
    import solids as SO
    eye, step = LN.reader_dir(), 0.01 * size
    names = {p["id"]: p.get("name") or p["id"] for p in d["parts"]}
    for name, b in KNOWN.items():
        w = cuts.get(b.get("clip"))
        if not w or b.get("opaque"):
            continue
        S = solid(d, b)
        things = [(n.pid, n.sh, n.sh.get("name"), n.pts, n.dist) for n in nodes if n.sh.get("name") != name and n.sh["type"] in ("tube", "body", "solid") and name not in (n.sh.get("over"), n.sh.get("of")) and b.get("over") != n.sh.get("name")]
        things += [(None, {}, h[0], [q[:3] for q in points(d, {"type": "hollow", "name": h[0], "of": name}, size / 60)], None) for h in S.hollows]
        for pid, sh, called, P, own in things:
            front = lost = 0
            its = cuts.get(sh.get("clip") or sh.get("with") or "")
            for q in P[:: max(1, len(P) // 200)]:
                q = tuple(q[:3])
                if its and SO.taken(q, its) or SO.taken(q, w):
                    continue
                way = [tuple(q[k] + eye[k] * step * i for k in range(3)) for i in range(2, 60)]
                if own and any(own(x) <= 0 for x in way[:12]):       # (its own near side hides this place)
                    continue
                front += 1
                if own and S.at(q) > -0.2 * step:
                    continue
                for i, x in enumerate(way):
                    if SO.taken(x, w):
                        lost += i > 1
                        break
                    if S.at(x) > 0 and (own or i > 1):
                        break
            if front >= 8 and lost > 0.6 * front:
                R.warn("parts", "%s lies behind the cut face of '%s', inside its solid, and the page shows it all the same, as if the face were glass" % (
                    "'%s'%s" % (called or names[pid], " of part '%s'" % pid if called else "") if own else "the hollow '%s'" % called, name),
                    ("Write \"opaque\": true on that body and the face hides it; or lead it along the face (its middle line in the plane of the cut), or outside the body, or leave it out." if own else "Let the cut open it, or leave it out."))


def leaves_ok(sh):
    v = sh["leaves"]
    if isinstance(v, int) and not isinstance(v, bool):
        return 2 <= v <= 4 and is_num(sh.get("length")) and sh["length"] > 0
    return isinstance(v, list) and 2 <= len(v) <= 4 and all(isinstance(q, dict) and set(q) == {"arc", "length"} and all(is_num(x) and x > 0 for x in q.values()) for q in v) and abs(sum(q["arc"] for q in v) - 360) < 1


def valve(R, F, path, sh, H, check_keys):
    pt = lambda q: isinstance(q, list) and len(q) == 3 and all(is_num(v) for v in q) and q[0] >= 0
    if sh["kind"] not in ("leaves", "pockets"):
        R.err(path + "/kind", "a valve has \"leaves\" that swing on cords or \"pockets\" that fill", "Between two chambers of a heart: leaves. Where a vessel begins: pockets.")
    elif not pt(sh["at"]) or not pt(sh["toward"]) or sh["at"] == sh["toward"]:
        R.err(path, "a valve stands `at` a point, and lets things through `toward` another", "Both are [r, s, phi]: the middle of its ring, and a point downstream.")
    elif not (is_num(sh["radius"]) and sh["radius"] > 0) or not is_num(sh.get("turn", 0)) or not leaves_ok(sh):
        R.err(path, "a valve has a ring of a radius and 2 to 4 leaves: a number and one `length`, or a list of {\"arc\": degrees, \"length\": l} that go once round", "The ring is as wide as the hollow there; the leaves are 1 to 1.5 times its radius long. A large and a small one: [{\"arc\": 140, \"length\": 3.2}, {\"arc\": 220, \"length\": 2}].")
    elif "ring" in sh and not (isinstance(sh["ring"], dict) and set(sh["ring"]) == {"width", "material"} and is_num(sh["ring"]["width"]) and sh["ring"]["width"] > 0):
        R.err(path + "/ring", "the ring of a valve is {\"width\": number, \"material\": role}", "For example {\"width\": 0.3, \"material\": \"tendon\"}.")
    elif "moves" in sh and not (isinstance(sh["moves"], dict) and set(sh["moves"]) == {"by", "to"} and pt(sh["moves"]["to"])):
        R.err(path + "/moves", "a valve moves with its wall: {\"by\": quantity, \"to\": [r, s, phi]}, where the middle of its ring then is", "The same place that the limbs of the hollows go to.")
    elif "cords" in sh:
        c = sh["cords"]
        if not check_keys(R, path + "/cords", c, CORDS, {"to", "count", "width"}):
            return
        ends = {l.get("name"): l["path"][-1] for h, _ in H.values() for l in h.get("pillars") or []}
        if not isinstance(c["to"], list) or not 1 <= len(c["to"]) <= 4 or not all(pt(q) or isinstance(q, str) and q in ends for q in c["to"]):
            R.err(path + "/cords/to", "cords run to one to four pillars by name, or to points [r, s, phi]", "Name a pillar of the hollow below: its last point is its tip.")
            return
        if not isinstance(c["count"], int) or not 2 <= c["count"] <= 24 or not (is_num(c["width"]) and c["width"] > 0):
            R.err(path + "/cords", "count (2 to 24) is how many cords hold each leaf, width how thick they are", "For example \"count\": 8, \"width\": 0.07.")
            return
        c["points"] = [q if isinstance(q, list) else ends[q] for q in c["to"]]


def stand_in(d, sh):
    """points of a shape of this file, for the checks: [(x, y, z)]"""
    import outline as OL
    return leaf_points(OL.Frame(d), sh)


def loc_of(q):
    a = math.radians(q[2])
    return (q[0] * math.sin(a), q[1], q[0] * math.cos(a))
