"""Fine structure of tissue: what an organ has where a machine has rivets, blades and pipes. A wall made of named coats; vessels
that branch over a surface from one trunk; folds and threads round a ring; limbs with an oval section, in bundles of fibres, in
a sheath. The build works out where every vessel runs; the page draws the shapes (assets/runtime/tissue.js). Python standard
library only."""
import math
import random

import body as BD
import inner as IN
import soft as SF

COATS = {"type", "name", "outline", "coats", "swells"}
COAT = {"name", "part", "thickness", "material", "layer", "from", "outer", "scallop"}
VESSELS = {"type", "name", "on", "side", "from", "to", "width", "twigs", "branches", "avoid", "material", "clip"}
FOLDS = {"type", "name", "count", "outline", "on", "side", "height", "between", "thickness", "material", "clip", "fine", "way", "arc"}
THREADS = {"type", "name", "count", "from", "to", "width", "material", "clip", "swells"}
NEW = {"coats": (COATS, {"type", "outline", "coats"}), "vessels": (VESSELS, {"type", "on", "from", "to", "width", "material"}),
       "folds": (FOLDS, {"type", "count", "thickness", "material"}), "threads": (THREADS, {"type", "count", "from", "to", "width", "material"}),
       "units": (IN.UNITS, IN.MUST)}
MOST = 420              # lines of one tree
is_num = SF.is_num
TISSUE = {"muscle", "tendon", "bone", "cartilage", "fat", "skin", "membrane", "tissue", "tissue-dark", "tissue-white", "pulp", "gland", "nerve", "artery", "vein", "iris", "jelly", "clear-tissue"}


def rr(x):
    return round(x, 3)


def loc(r, s, phi):
    a = math.radians(phi)
    return (r * math.sin(a), s, r * math.cos(a))


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def go(a, v, t):
    return (a[0] + v[0] * t, a[1] + v[1] * t, a[2] + v[2] * t)


def unit(v):
    n = math.sqrt(dot(v, v)) or 1.0
    return (v[0] / n, v[1] / n, v[2] / n)


def pairs(v, lo=1):
    return isinstance(v, list) and len(v) >= lo and all(isinstance(q, list) and len(q) in (2, 3) and all(is_num(x) for x in q) and q[0] >= 0 for q in v)


def having(check_keys, R, path, v, allowed, required):
    """check_keys, and no when anything is missing or unknown: what follows reads these keys"""
    n = len(R.errors)
    return check_keys(R, path, v, allowed, required) and len(R.errors) == n


# ---------------- a wall made of coats ----------------
def smooth_line(P, m):
    """an open outline [[r, s], ...] as a soft line of m + 1 points, evenly spaced; the ends stay where they are"""
    L = [(float(q[0]), float(q[1]), 0.0) for q in P]
    if L[-1][0] < 1e-6 and len(L) > 1:       # it meets its other half on the axis: level there
        L = L + [(-L[-2][0], L[-2][1], 0.0)]
        n = len(L) - 2
    else:
        n = len(L) - 1
    fine = [SF.spline(L, i / 16) for i in range(16 * n + 1)]
    D = [0.0]
    for a, b in zip(fine, fine[1:]):
        D.append(D[-1] + math.dist(a, b))
    out, k = [], 0
    for i in range(m + 1):
        t = D[-1] * i / m
        while k < len(D) - 2 and D[k + 1] < t:
            k += 1
        f = (t - D[k]) / ((D[k + 1] - D[k]) or 1)
        out.append((fine[k][0] + (fine[k + 1][0] - fine[k][0]) * f, fine[k][1] + (fine[k + 1][1] - fine[k][1]) * f))
    return out, D[-1]


def inner_line(L, deep):
    """the line moved inward (to the side on which the hollow lies) by deep(i)"""
    n, mid = len(L), (0.0, sum(p[1] for p in L) / len(L))
    N = []
    for i in range(n):
        a, b = L[max(0, i - 1)], L[min(n - 1, i + 1)]
        d = (b[0] - a[0], b[1] - a[1])
        w = math.hypot(*d) or 1
        N.append((-d[1] / w, d[0] / w))
    if L[-1][0] < 1e-6:
        N[-1] = (0.0, 1.0 if N[-1][1] > 0 else -1.0)
    if sum(N[i][0] * (mid[0] - L[i][0]) + N[i][1] * (mid[1] - L[i][1]) for i in range(n)) < 0:
        N = [(-x, -y) for x, y in N]
    return [(max(0.0, L[i][0] + N[i][0] * deep(i)), L[i][1] + N[i][1] * deep(i)) for i in range(n)]


def band(line, deep, thick, lap, k0):
    """one coat as a closed profile: its outer side from place k0 of the line on, and its inner side back"""
    out, inn = inner_line(line, lambda m: deep[m] - lap[m]), inner_line(line, lambda m: deep[m] + thick[m])
    m0 = int(math.ceil(k0 - 1e-9))
    cut = lambda L: ([tuple(L[m0 - 1][x] + (L[m0][x] - L[m0 - 1][x]) * (k0 - m0 + 1) for x in (0, 1))] if m0 > k0 + 1e-6 else []) + L[m0:]
    A, B = cut(out), cut(inn)
    prof = [[rr(r), rr(s), 1] for r, s in A] + [[rr(r), rr(s), 1] for r, s in reversed(B)]
    prof[0], prof[-1] = prof[0][:2], prof[-1][:2]
    if A[-1][0] > 1e-6:
        prof[len(A) - 1], prof[len(A)] = prof[len(A) - 1][:2], prof[len(A)][:2]
    return prof


def coats(R, d, check_keys):
    """write out every wall of coats as one turned shape for each coat, from the outside in. Gives the names of the coats that
    lie inside another: they add nothing to the outline of the drawing"""
    home, within = {p.get("id"): p for p in d.get("parts") or [] if isinstance(p, dict)}, set()
    for i, p in enumerate(d.get("parts") or []):
        if not isinstance(p, dict) or not isinstance(p.get("shapes"), list):
            continue
        keep = []
        for j, sh in enumerate(p["shapes"]):
            if not isinstance(sh, dict) or sh.get("type") != "coats":
                keep.append(sh)
                continue
            path = "parts/%d/shapes/%d" % (i, j)
            if not having(check_keys, R, path, sh, *NEW["coats"]):
                continue
            if not pairs(sh["outline"], 3):
                R.err(path + "/outline", "should be the outside of the wall as [r, s] points", "Trace it once, from its rim to its other end (r = 0 where it closes on the axis): [[5.8, 2.5], [11.7, 12], [8, 21], [0, 24.4]].")
                continue
            if not isinstance(sh["coats"], list) or not 1 <= len(sh["coats"]) <= 6:
                R.err(path + "/coats", "a wall has one to six coats, from the outside in", "For example [{\"name\": \"muscle-coat\", \"thickness\": 0.8, \"material\": \"muscle\", \"layer\": \"outer\"}, ...].")
                continue
            line, long = smooth_line(sh["outline"], 22)
            deep, w = [0.0] * len(line), sh.get("swells")
            if w is not None and (not having(check_keys, R, path + "/swells", w, {"by", "to", "thicker"}, {"by", "to"}) or not pairs(w["to"], 3) or not (is_num(w.get("thicker", 1)) and 0.3 <= w.get("thicker", 1) <= 3)):
                R.err(path + "/swells", "a wall of coats swells to a second outline `to`, all its coats together; thicker (0.3 to 3) is how much thicker they are then", "A chamber that squeezes: {\"by\": \"beat\", \"to\": [[r, s], ...], \"thicker\": 1.4}.")
                continue
            line2, deep2 = smooth_line(w["to"], 22)[0] if w else None, list(deep)
            for k, c in enumerate(sh["coats"]):
                q = "%s/coats/%d" % (path, k)
                if not having(check_keys, R, q, c, COAT, {"name", "thickness", "material", "layer"}):
                    break
                t = c["thickness"]
                T = t if isinstance(t, list) else [t, t]
                if len(T) < 2 or not all(is_num(x) and 0 < x < 0.5 * long for x in T):
                    R.err(q + "/thickness", "should be a number above 0, or a list from the rim to the other end", "For example 0.8, or [0.5, 0.8, 1.1].")
                    break
                if c.get("part", p.get("id")) not in home:
                    R.err(q + "/part", "unknown part %r" % (c["part"],), "Name a part that is there (its `shapes` may be an empty list), or leave it out.")
                    break
                a = c.get("from", 0)
                if not is_num(a) or not 0 <= a < 0.8 * long:
                    R.err(q + "/from", "should be 0 to %.1f: how far from the rim, along the wall, this coat begins" % (0.8 * long), "Leave it out for a coat that runs the whole way.")
                    break
                n = len(line) - 1
                thick = [SF.limb_at([float(x) for x in T], (len(T) - 1) * m / n) for m in range(n + 1)]
                lap = [0.06 * min(thick[m], deep[m]) for m in range(n + 1)]       # each coat lies a hair inside the one round it
                k0 = a / long * n
                prof = band(line, deep, thick, lap, k0)
                new = {"type": "revolve", "name": c["name"], "profile": prof, "material": c["material"], "layer": c["layer"]}
                if w:
                    more = [x * w.get("thicker", 1) for x in thick]
                    new["swells"] = {"by": w["by"], "to": [q[:2] for q in band(line2, deep2, more, lap, k0)]}
                    deep2 = [x + y for x, y in zip(deep2, more)]
                for key in ("outer", "scallop"):
                    if key in c:
                        new[key] = c[key]
                if c.get("part", p.get("id")) == p.get("id"):
                    keep.append(new)
                else:
                    home[c["part"]].setdefault("shapes", []).append(new)
                deep = [x + y for x, y in zip(deep, thick)]
                if k:
                    within.add(c["name"])
        p["shapes"][:] = keep
    return within


SHEATH = {"thickness", "points", "material"}


def sheaths(R, d, check_keys):
    """the sheath of a limb: a hollow limb round the first points of its path, so that its bundles come out of it"""
    for i, p in enumerate(d.get("parts") or []):
        more = []
        for j, sh in enumerate(p.get("shapes") or [] if isinstance(p, dict) else []):
            if not isinstance(sh, dict) or sh.get("type") != "tube" or "sheath" not in sh:
                continue
            w, path, P, r = sh.pop("sheath"), "parts/%d/shapes/%d/sheath" % (i, j), sh.get("path"), sh.get("radius")
            if not having(check_keys, R, path, w, SHEATH, {"thickness", "material"}):
                continue
            n = w.get("points", len(P) if isinstance(P, list) else 0)
            if not isinstance(P, list) or not all(isinstance(q, list) for q in P) or not isinstance(r, list) or len(r) != len(P) or not all(is_num(x) for x in r) or not isinstance(n, int) or not 2 <= n <= len(P) or not (is_num(w["thickness"]) and w["thickness"] > 0):
                R.err(path, "a sheath lies round a round limb (a tube with a list of radii): {\"thickness\": t, \"points\": over how many points of its path, from the first}", "For example {\"thickness\": 0.2, \"points\": 3, \"material\": \"tissue-white\"}.")
                continue
            new = {"type": "tube", "name": "%s-sheath" % sh.get("name", "%s-%d" % (p.get("id"), j + 1)), "path": [list(q) for q in P[:n]], "radius": [rr(x + w["thickness"]) for x in r[:n]], "bore": [rr(0.985 * x) for x in r[:n]], "material": w["material"]}
            more.append(dict(new, **{k: sh[k] for k in ("clip", "loose") if k in sh}))
        if more:
            p["shapes"] += more


# ---------------- surfaces ----------------
class Turned:
    """one side of a turned wall"""

    def __init__(self, sh, side):
        P = [(q[0], q[1]) for q in sh["profile"]]
        n, c = len(P), (0.0, (min(q[1] for q in P) + max(q[1] for q in P)) / 2)
        turn = sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n))
        good = []
        for i in range(n):
            a, b = P[i], P[(i + 1) % n]
            nr, ns = (b[1] - a[1], a[0] - b[0]) if turn > 0 else (a[1] - b[1], b[0] - a[0])      # out of the solid
            m = ((a[0] + b[0]) / 2 - c[0], (a[1] + b[1]) / 2 - c[1])
            on_axis = a[0] < 1e-6 and b[0] < 1e-6
            good.append(not on_axis and (nr * m[0] + ns * m[1] > 0) == (side == "outer"))
        best, i = [], 0
        while i < 2 * n:      # the longest run of the outline that looks to that side
            j = i
            while j < 2 * n and good[j % n]:
                j += 1
            run = [P[k % n] for k in range(i, j + 1)] if j > i else []
            if len(run) > 1 and sum(math.dist(a, b) for a, b in zip(run, run[1:])) > sum(math.dist(a, b) for a, b in zip(best, best[1:])) + 1e-9 and j - i <= n:
                best = run
            i = max(j, i + 1)
        self.L, self.c, self.sg = best, c, 1 if side == "outer" else -1

    def at(self, p):
        """(the nearest point of the surface, the way out of the wall there)"""
        rho = math.hypot(p[0], p[2])
        u = (p[0] / rho, p[2] / rho) if rho > 1e-9 else (0.0, 1.0)
        best = None
        for a, b in zip(self.L, self.L[1:]):
            dr, ds = b[0] - a[0], b[1] - a[1]
            t = max(0.0, min(1.0, ((rho - a[0]) * dr + (p[1] - a[1]) * ds) / ((dr * dr + ds * ds) or 1e-12)))
            r, s = a[0] + dr * t, a[1] + ds * t
            q = (r - rho) ** 2 + (s - p[1]) ** 2
            if best is None or q < best[0]:
                best = (q, r, s, dr, ds)
        _, r, s, dr, ds = best
        w = math.hypot(dr, ds) or 1
        nr, ns = -ds / w, dr / w
        if ((nr * (r - self.c[0]) + ns * (s - self.c[1])) > 0) != (self.sg > 0):
            nr, ns = -nr, -ns
        return (r * u[0], s, r * u[1]), (nr * u[0], ns, nr * u[1])


class Limb:
    """the outside of a limb"""

    def __init__(self, F, sh, step):
        self.C, P = SF.along(F, sh, step), SF.line_of(F, sh)
        self.U = [i + j / m for i in range(len(P) - 1) for m in [max(3, min(40, int(math.ceil(math.dist(P[i], P[i + 1]) / step))))] for j in range(m)] + [len(P) - 1.0]

    def at(self, p):
        best = None
        for A, B in zip(self.C, self.C[1:]):
            v = sub(B[0], A[0])
            t = max(0.0, min(1.0, dot(sub(p, A[0]), v) / (dot(v, v) or 1e-12)))
            c = go(A[0], v, t)
            q = math.dist(p, c)
            if best is None or q < best[0]:
                best = (q, c, SF.mixed(A, B, t))
        _, c, (a, b, o) = best
        n = unit(sub(p, c))
        if o is None:
            return go(c, n, a), n
        y = dot(n, o)
        x = math.sqrt(max(0.0, 1 - y * y))
        return go(c, n, 1 / math.hypot(x / a, y / b)), n


    def grown(self, lines, w):
        """the same lines when the limb has its second radii: each place goes out or in from the middle line"""
        out, C, n = [], self.C, len(self.C) - 1
        size = lambda R, i: SF.limb_at(R, self.U[i])
        for L in lines:
            M = []
            for r, s, phi, half in L:
                p = loc(r, s, phi)
                i = min(range(n + 1), key=lambda k: math.dist(C[k][0], p))
                c, a, b, o = C[i][0], C[i][1], C[i][3] if len(C[i]) > 3 else C[i][1], C[i][4] if len(C[i]) > 4 else None
                k, m, v = size(w["radii"], i) / a, size(w["deeps"], i) / b, sub(p, c)
                y = dot(v, o) if o else 0.0
                q = tuple(c[j] + (v[j] - y * o[j]) * k + y * o[j] * m if o else c[j] + v[j] * k for j in range(3))
                M.append([round(math.hypot(q[0], q[2]), 2), round(q[1], 2), round(phi + (math.degrees(math.atan2(q[0], q[2])) - phi + 180) % 360 - 180, 1), half])
            out.append(M)
        return out


# ---------------- vessels ----------------
class Near:
    """what has been drawn on a surface so far"""

    def __init__(self, cell):
        self.cell, self.at = cell, {}

    def key(self, p):
        return tuple(int(math.floor(v / self.cell)) for v in p)

    def add(self, p, who):
        self.at.setdefault(self.key(p), []).append((p, who))

    def hit(self, p, far, but, tree):
        """is a line of this tree nearer than far, or one of another tree nearer than a third of it (they run side by side)?"""
        k = self.key(p)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for m in (-1, 0, 1):
                    for q, who in self.at.get((k[0] + i, k[1] + j, k[2] + m), ()):
                        if who not in but and math.dist(p, q) < (far if who[0] == tree else 0.33 * far):
                            return True
        return False


def tree(S, sh, start, ways, step, near, avoid, no):
    """the lines of one tree on the surface S: [[(point, half width), ...], ...]"""
    rnd = random.Random("%s/%s" % (sh.get("name"), sh.get("material")))
    W, twigs, depth = sh["width"] / 2, sh.get("twigs", 6), sh.get("branches", 2)
    lines, least, off = [], 0.1 * W, getattr(S, "off", None)

    def blocked(p):
        return any(math.dist(p, c) < r for c, r in avoid) or off is not None and off(p)

    def side_shoots(L, me, level, long):
        """twigs left and right of a line"""
        if level <= 0 or len(lines) >= MOST:
            return
        n = len(L) - 1
        many = max(1, int(round(twigs * (1.0 if level == depth else min(1.0, 0.62 * long[1])))))
        way = rnd.choice((-1, 1))
        for k in range(many):
            f = (k + 0.55 + 0.35 * (rnd.random() - 0.5)) / (many + 0.15)
            i = min(n - 1, max(1, int(f * n)))
            if n < 3:
                continue
            p, w = L[i]
            t = unit(sub(L[i + 1][0], L[i - 1][0]))
            way = -way
            reach = long[0] * (0.62 * (1 - 0.72 * f) + 0.1) * (0.75 + 0.5 * rnd.random())
            shoot(p, w, t, way, reach, level, me)

    def shoot(p, w, t, way, reach, level, parent):
        if len(lines) >= MOST:
            return
        q, nrm = S.at(p)
        a = math.radians(30 + 26 * rnd.random()) * way
        b = cross(nrm, t)
        h = unit(tuple(t[k] * math.cos(a) + b[k] * math.sin(a) for k in range(3)))
        w0 = max(least, w * (0.42 + 0.14 * rnd.random()))
        m, me, L, drift = max(3, int(reach / step)), (no, len(lines)), [(q, w0)], 0.0
        for i in range(m):
            drift = 0.72 * drift + 0.3 * (rnd.random() - 0.5)
            q1, n1 = S.at(q)
            b = cross(n1, h)
            back = 0.055 * way * (1 if i < 0.7 * m else -0.6)      # it leaves at an angle and then runs along with its parent
            h = unit(tuple(h[k] + b[k] * (drift - back) for k in range(3)))
            p1 = S.at(go(q, h, step))[0]
            if math.dist(p1, q) < 0.45 * step or blocked(p1) or near.hit(p1, 1.15 * step, (me, parent) if i < 4 else (me,), no):
                break
            h = unit(sub(p1, q))
            q = p1
            L.append((q, max(least, w0 * (1 - 0.66 * (i + 1) / m))))
        if len(L) < 4:
            return
        lines.append(L)
        for x, _ in L:
            near.add(x, me)
        side_shoots(L, me, level - 1, (reach * len(L) / (m + 1), len(L) / (m + 1)))

    mains = []
    for way in ways:
        P = [start] + way
        raw = [SF.spline(P, i / 24) for i in range(24 * (len(P) - 1) + 1)] if len(P) > 2 else [go(P[0], sub(P[1], P[0]), i / 24) for i in range(25)]
        raw = [S.at(q)[0] for q in raw]
        D = [0.0]
        for a, b in zip(raw, raw[1:]):
            D.append(D[-1] + math.dist(a, b))
        m = max(5, int(D[-1] / step))
        L, k, bend, turn = [], 0, rnd.random() * 6, 0.35 * step
        for i in range(m + 1):
            t = D[-1] * i / m
            while k < len(D) - 2 and D[k + 1] < t:
                k += 1
            f = (t - D[k]) / ((D[k + 1] - D[k]) or 1)
            q = go(raw[k], sub(raw[k + 1], raw[k]), f)
            _, n = S.at(q)
            b = cross(n, unit(sub(raw[min(k + 1, len(raw) - 1)], raw[k])))
            q = S.at(go(q, b, turn * math.sin(bend + 0.85 * i) * min(1, i / 3)))[0]
            L.append((q, W * (1 - 0.6 * i / m)))
        lines.append(L)
        me = (no, len(lines) - 1)
        for x, _ in L:
            near.add(x, me)
        mains.append((L, me, D[-1]))
    for L, me, long in mains:
        side_shoots(L, me, depth, (long, 1.0))
    return lines


def written(S, L, up=0.3):
    """a line as the page reads it: [[r, s, phi, half its width], ...], every second place, half sunk into the surface (or lying on it: up)"""
    out, was = [], None
    for i, (p, w) in enumerate(L):
        if i % 2 and i < len(L) - 1:
            continue
        q, n = S.at(p)
        q = go(q, n, up * w)
        phi = math.degrees(math.atan2(q[0], q[2]))
        while was is not None and phi - was > 180:
            phi -= 360
        while was is not None and phi - was < -180:
            phi += 360
        was = phi
        out.append([round(math.hypot(q[0], q[2]), 2), round(q[1], 2), round(phi, 1), round(w, 3)])
    return out


def carried(lines, A, B):
    """the same lines on a wall whose outline has gone from A to B: each place keeps its share of the nearest stretch"""
    out = []
    for L in lines:
        M = []
        for r, s, phi, w in L:
            best = None
            for i in range(len(A)):
                a, b = A[i], A[(i + 1) % len(A)]
                v = (b[0] - a[0], b[1] - a[1])
                t = max(0.0, min(1.0, ((r - a[0]) * v[0] + (s - a[1]) * v[1]) / ((v[0] ** 2 + v[1] ** 2) or 1e-12)))
                q = (a[0] + v[0] * t - r) ** 2 + (a[1] + v[1] * t - s) ** 2
                if best is None or q < best[0]:
                    best = (q, i, t)
            _, i, t = best
            a, b = B[i], B[(i + 1) % len(B)]
            M.append([round(max(0.0, a[0] + (b[0] - a[0]) * t), 2), round(a[1] + (b[1] - a[1]) * t, 2), phi, w])
        out.append(M)
    return out


def expand(R, d, F, check_keys):
    """check the shapes of this file and work out the vessels. After the turned shapes have their final outlines"""
    IN.expand(R, d, check_keys)
    byname = {}
    for p in d.get("parts") or []:
        for sh in p.get("shapes") or [] if isinstance(p, dict) else []:
            if isinstance(sh, dict) and sh.get("name"):
                byname[sh["name"]] = sh
    layers = (d.get("cut") or {}).get("layers") or {}
    near, no = {}, [0]
    for i, p in enumerate(d.get("parts") or []):
        for j, sh in enumerate(p.get("shapes") or [] if isinstance(p, dict) else []):
            t = sh.get("type") if isinstance(sh, dict) else None
            path = "parts/%d/shapes/%d" % (i, j)
            if t == "revolve" and "scallop" in sh:
                q = sh["scallop"]
                if having(check_keys, R, path + "/scallop", q, {"count", "depth", "end"}, {"count", "depth"}):
                    if not (isinstance(q["count"], int) and 6 <= q["count"] <= 120) or not (is_num(q["depth"]) and q["depth"] > 0) or q.get("end", "start") not in ("start", "end"):
                        R.err(path + "/scallop", "a scalloped edge is {\"count\": 6 to 120, \"depth\": how deep}", "\"end\": \"start\" or \"end\" picks the rim at the smaller or the larger s, for a wall that is open at both.")
                continue
            if t not in NEW or t in ("coats", "units"):
                continue
            if not having(check_keys, R, path, sh, *NEW[t]):
                continue
            if "clip" in sh and sh["clip"] not in layers:
                R.err(path + "/clip", "unknown cut layer %r" % (sh["clip"],), "Name a layer under cut/layers.")
                continue
            if t in ("folds", "threads") and not (isinstance(sh["count"], int) and 3 <= sh["count"] <= (160 if t == "folds" else 700)):
                R.err(path + "/count", "should be a whole number from 3 to %d" % (160 if t == "folds" else 700), "Folds: 40 to 80 round a ring. Threads: 150 to 400.")
                continue
            if t == "folds":
                if {"fine", "way", "arc"} & set(sh):
                    R.err(path, "fine, way and arc are for folds in a hollow of a body", "Name a hollow in `on`, or leave them out.")
                    continue
                if ("on" in sh) == ("outline" in sh):
                    R.err(path, "folds have either an outline of their own or a wall that they run along", "\"outline\": [[r, s], ...] draws one fold from its side; \"on\": \"lining\", \"height\": 0.4 lets them run along that wall.")
                    continue
                if "on" in sh and not along_wall(R, path, sh, byname.get(sh["on"]) if isinstance(sh["on"], str) else None):
                    continue
                if not pairs(sh["outline"], 3) or not (is_num(sh["thickness"]) and sh["thickness"] > 0):
                    R.err(path, "a fold has an outline of three or more [r, s] points and a thickness above 0", "The outline is one fold seen from its side, in the plane through the axis.")
                    continue
                r = sum(q[0] for q in sh["outline"]) / len(sh["outline"])
                if sh["thickness"] * sh["count"] > 2 * math.pi * r * 1.15:
                    R.err(path + "/thickness", "%d folds %g thick do not fit round a ring of radius %.2f" % (sh["count"], sh["thickness"], r), "At most %.2f." % (2 * math.pi * r / sh["count"]))
            elif t == "threads":
                if not pairs(sh["from"]) or not pairs(sh["to"]) or not (is_num(sh["width"]) and sh["width"] > 0):
                    R.err(path, "threads run from a ring, or several, to another: from and to are lists of [r, s], and width is a number above 0", "For example \"from\": [[6.4, 5]], \"to\": [[4.6, 5.1], [4.6, 5.9]], \"width\": 0.05.")
                    continue
                w = sh.get("swells")
                if w is not None and having(check_keys, R, path + "/swells", w, {"to", "by"}, {"to", "by"}) and (not pairs(w["to"]) or len(w["to"]) != len(sh["to"])):
                    R.err(path + "/swells/to", "the second place of the far ends has as many points as `to`", "Point by point, where each ring goes as the quantity rises to 1.")
            elif t == "vessels":
                no[0] += 1
                vessels(R, d, F, path, sh, byname, near, no[0])


def along_wall(R, path, sh, host):
    """folds that run along a turned wall: their outline is the wall's own side, and a line `height` before it"""
    if not isinstance(host, dict) or host.get("type") != "revolve" or not pairs(host.get("profile"), 3):
        R.err(path + "/on", "nothing turned is called %r" % (sh["on"],), "Name the wall (a revolve or a coat) that the folds run along.")
        return False
    side, h, b = sh.get("side", "inner"), sh.get("height"), sh.get("between", [0.1, 0.9])
    if side not in ("outer", "inner") or not (is_num(h) and h > 0) or not (isinstance(b, list) and len(b) == 2 and all(is_num(x) for x in b) and 0 <= b[0] < b[1] <= 1):
        R.err(path, "folds on a wall have a height above 0, a side (\"inner\", the default, or \"outer\") and run between two shares of the wall's length", "For example \"height\": 0.4, \"between\": [0.1, 0.9].")
        return False
    S = Turned(host, side)
    if len(S.L) < 2:
        R.err(path + "/side", "the wall '%s' has no %s side" % (sh["on"], side), "Take the other side.")
        return False
    P = [q[:2] for q in host["profile"]]

    def ridge(at):
        D, n = [0.0], 12
        for p, q in zip(at, at[1:]):
            D.append(D[-1] + math.dist(p, q))
        low, top = [], []
        for i in range(n + 1):
            t, k = D[-1] * (b[0] + (b[1] - b[0]) * i / n), 0
            while k < len(D) - 2 and D[k + 1] < t:
                k += 1
            f = (t - D[k]) / ((D[k + 1] - D[k]) or 1)
            p, q = at[k], at[k + 1]
            m = (p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f)
            L = math.dist(p, q) or 1
            nr, ns = (q[1] - p[1]) / L, (p[0] - q[0]) / L
            if ((nr * (m[0] - S.c[0]) + ns * (m[1] - S.c[1])) > 0) != (side == "outer"):
                nr, ns = -nr, -ns
            up = h * min(1.0, 3.2 * min(i, n - i) / n)
            low.append([rr(max(0.0, m[0] - 0.15 * h * nr)), rr(m[1] - 0.15 * h * ns)])
            top.append([rr(max(0.0, m[0] + up * nr)), rr(m[1] + up * ns)])
        return low + top[::-1][1:-1]
    sh["outline"] = ridge(S.L)
    if host.get("swells"):
        go = carried([[[q[0], q[1], 0, 0] for q in S.L]], P, [q[:2] for q in host["swells"]["to"]])[0]
        sh["swells"] = {"by": host["swells"]["by"], "to": ridge([q[:2] for q in go])}
    if "clip" not in sh and host.get("layer"):
        sh["clip"] = host["layer"]
    for k in ("side", "height", "between"):
        sh.pop(k, None)
    return True


def vessels(R, d, F, path, sh, byname, near, no):
    host = byname.get(sh["on"]) if isinstance(sh["on"], str) else None
    if isinstance(host, dict) and host.get("type") == "tube" and isinstance(host.get("radius"), list):
        host = {k: list(v) if isinstance(v, list) else v for k, v in host.items()}      # (its own check comes later, and wants it as written)
        if not SF.check_limb(R, path + "/on", host):
            return
    limb = isinstance(host, dict) and host.get("type") == "tube" and isinstance(host.get("path"), list) and host.get("radii")
    mass = isinstance(host, dict) and host.get("type") in ("body", "hollow")
    if not limb and not mass and not (isinstance(host, dict) and host.get("type") == "revolve" and pairs(host.get("profile"), 3)):
        R.err(path + "/on", "nothing turned, no body and no limb is called %r" % (sh["on"],), "Name the wall (a revolve, a coat, a limb or a body) that the vessels run over.")
        return
    side = sh.get("side", "outer")
    if mass and host["type"] == "hollow" and side == "inner":       # (the wall of a hollow has no other side)
        side = "outer"
    wall = BD.KNOWN[host["of"]] if mass and host["type"] == "hollow" else host
    if side == "cut" and mass and not IN.cut_of(wall):
        R.err(path + "/side", "'%s' is not cut open, so it has no cut face to run over" % wall.get("name"), "Give the body its cut, or leave `side` out.")
        return
    if side not in ("outer", "inner", "cut") or side == "inner" and (limb or mass) or side == "cut" and not mass:
        R.err(path + "/side", "side is \"outer\" (the default); \"inner\" on a turned wall, the side toward its hollow; \"cut\" on a body, over its cut face", "Over the wall of a body's hollow: name the hollow in `on` and leave `side` out.")
        return
    point = lambda q: isinstance(q, list) and len(q) == 3 and all(is_num(v) for v in q) and q[0] >= 0
    ways = [w if isinstance(w, list) and w and isinstance(w[0], list) else [w] for w in sh["to"]] if isinstance(sh["to"], list) and sh["to"] and isinstance(sh["to"][0], list) else None
    if not point(sh["from"]) or not ways or len(ways) > 12 or not all(point(q) for w in ways for q in w):
        R.err(path, "vessels start at one point, `from`, and `to` lists one to 12 places to which a trunk runs (or lists of points it passes)", "For example \"from\": [3.3, 22.1, 180], \"to\": [[9, 16, -110], [[7, 20, 120], [9, 14, 105]]]. The points are brought onto the surface.")
        return
    for k, lo, hi, dflt in (("twigs", 0, 14, 6), ("branches", 0, 3, 2)):
        if not (isinstance(sh.get(k, dflt), int) and lo <= sh.get(k, dflt) <= hi):
            R.err(path + "/" + k, "should be a whole number from %d to %d" % (lo, hi), "twigs: side shoots of each trunk. branches: how many times they branch again.")
            return
    av = sh.get("avoid", [])
    if not isinstance(av, list) or not all(isinstance(q, list) and len(q) == 4 and all(is_num(v) for v in q) for q in av):
        R.err(path + "/avoid", "avoid lists places without vessels: [[r, s, phi, how wide], ...]", "The spot of sharpest sight in an eye has none.")
        return
    if not is_num(sh["width"]) or sh["width"] <= 0:
        R.err(path + "/width", "should be a number above 0: how wide the trunk is where it starts", "About 0.03 of the body's radius.")
        return
    P = [q[:2] for q in host["profile"]] if not limb and not mass else None
    size = BD.reach(d, host if host["type"] == "body" else BD.KNOWN[host["of"]]) if mass else max(q[0] for q in P) if P else max(host["radii"])
    if sh["width"] > 0.3 * size:
        R.err(path + "/width", "a vessel %g wide on a body of radius %g" % (sh["width"], size), "About %.2f." % (0.03 * size))
        return
    S = BD.Surface(BD.solid(d, host if host["type"] == "body" else BD.KNOWN[host["of"]]), None if host["type"] == "body" else host["name"]) if mass else Limb(F, host, size / 6) if limb else Turned(host, side)
    if side == "cut":
        A = [loc(*q) for q in [sh["from"]] + [q for w in ways for q in w]]
        S = IN.Flat(S.S, IN.nearest(S.S, IN.cut_of(wall), tuple(sum(p[k] for p in A) / len(A) for k in range(3))))
    if not limb and not mass and len(S.L) < 2:
        R.err(path + "/side", "the wall '%s' has no %s side to run over" % (sh["on"], side), "Take the other side.")
        return
    step = (0.02 if side == "cut" else 0.032) * size
    start = S.at(loc(*sh["from"]))[0]
    key = (sh["on"], side)
    lines = tree(S, sh, start, [[S.at(loc(*q))[0] for q in w] for w in ways], step, near.setdefault(key, Near(1.2 * step)), [(S.at(loc(*q[:3]))[0], q[3]) for q in av], no)
    sh["lines"] = [written(S, L, 0.9 if mass else 0.3) for L in lines] if side != "cut" else [IN.polar([(go(p, S.F.n, IN.LIFT * size + 0.2 * w), w) for i, (p, w) in enumerate(L) if i % 2 == 0 or i == len(L) - 1]) for L in lines]
    if side == "cut":
        sh["on"], sh["_face"] = wall["name"], True
    w = host.get("swells")
    if w and not limb and not mass:
        sh["swells"] = {"by": w["by"], "lines": carried(sh["lines"], P, [q[:2] for q in w["to"]])}
    if w and limb:
        sh["swells"] = {"by": w["by"], "lines": S.grown(sh["lines"], w)}
    if "clip" not in sh and (host.get("layer") or mass and host.get("clip")):
        sh["clip"] = host.get("layer") or host["clip"]
    if sh.get("clip") is None or side == "cut":        # (what lies on the face is not cut itself)
        sh.pop("clip", None)


# ---------------- what the build's own checks see of them ----------------
def stand_in(sh):
    """a shape of this file as plain shapes, for the checks that measure and look: a row of folds or threads as the ring it fills"""
    if sh["type"] == "folds":
        return [dict(_plain(sh), type="revolve", profile=[q[:2] for q in sh["outline"]])]
    a, b = sh["from"], sh["to"]
    w = sh["width"]
    A = [sum(q[k] for q in a) / len(a) for k in (0, 1)]
    B = sorted((q[:2] for q in b), key=lambda q: q[1])
    prof = [A, B[0], B[-1]] if math.dist(B[0], B[-1]) > w else [A, B[0], [B[0][0], B[0][1] + w]]
    return [dict(_plain(sh), type="revolve", profile=[[max(0.0, q[0]), q[1]] for q in prof])]


def _plain(sh):
    return {k: sh[k] for k in ("name", "material", "clip") if k in sh}


def points(sh, twigs=True):
    """points along the vessels, for the same"""
    return [loc(r, s, phi) for L in sh.get("lines") or [] for r, s, phi, _ in (L if twigs else L[::4])]


def plain(d, role_of):
    """is this a body of tissue without fine structure? Then the kinds it has, else None"""
    S = [sh for p in d["parts"] for sh in p["shapes"]]
    soft = [sh for sh in S if isinstance(sh.get("material"), str) and role_of(d, sh["material"]) in TISSUE]
    if len(soft) < 0.6 * len(S) or len(soft) < 3:
        return None
    kinds = {t for t in ("vessels", "folds", "threads") if any(sh.get("type") == t for sh in S)}
    kinds |= {k for k, on in (("inlays", any(sh.get("inlays") for sh in S)), ("small units", any(sh.get("type") == "units" for sh in S)), ("a coat over a body", any(sh.get("over") for sh in S)), ("tied limbs", any(sh.get("tied") for sh in S))) if on}
    kinds |= {"coats"} if len([sh for sh in soft if sh.get("type") == "revolve" and sh.get("layer")]) >= 2 or any(sh.get("lining") or sh.get("skin") for sh in S) else set()
    kinds |= {k for k, r in (("muscles in bundles", "muscle"), ("nerves in cords", "nerve")) if any(sh.get("bundles") and role_of(d, sh["material"]) == r for sh in soft)}
    H = [h for sh in S if sh.get("type") == "body" for h in sh.get("hollows") or []]
    kinds |= {k for k, on in (("chambers", len(H) > 1), ("ridges", any(h.get("ridges") for h in H)), ("pillars", any(h.get("pillars") for h in H)), ("valves", any(sh.get("type") == "valve" for sh in S))) if on}
    kinds |= {"small pieces in a ring"} if any(sh.get("type") == "array" and sh.get("count", 0) >= 12 for sh in S) else set()
    return sorted(kinds) if len(kinds) < 3 else None


def outside(d, pts, cell):
    """the sampled points of a soft body that can matter for its outline: one for each small cell, and none that lies inside the
    outer wall, whose own outline goes round it"""
    walls = [(p["id"], sh["profile"]) for p in d["parts"] for sh in p["shapes"] if sh.get("type") == "revolve" and sh.get("outer") and not sh.get("windows")]
    pid, P = max(walls, key=lambda w: max(q[0] for q in w[1])) if walls else (None, [])
    s0, s1 = (min(q[1] for q in P), max(q[1] for q in P)) if P else (0, 0)
    n, top = 400, []
    for i in range(n + 1 if P else 0):
        s = s0 + (s1 - s0) * i / n
        hits = [a[0] + (b[0] - a[0]) * (s - a[1]) / (b[1] - a[1]) for a, b in zip(P, P[1:] + P[:1]) if (a[1] > s) != (b[1] > s)]
        top.append(0.97 * max(hits) if hits else 0.0)
    out, seen = [], set()
    for q in pts:
        if P and q[3] != pid and s0 < q[1] < s1 and math.hypot(q[0], q[2]) < top[int((q[1] - s0) / (s1 - s0) * n)]:
            continue
        k = (int(q[0] // cell), int(q[1] // cell), int(q[2] // cell))
        if k not in seen:
            seen.add(k)
            out.append(q)
    return out


def on_walls(d):
    """in the close-ups, what lies on a wall goes with that wall: cut open where it is, gone where it is not shown"""
    lies = {sh["name"]: sh["on"] for p in d["parts"] for sh in p["shapes"] if sh.get("type") in ("vessels", "folds", "units") and sh.get("on")}
    for st in d["steps"]:
        show = (st.get("lens") or {}).get("show")
        if not lies or not show:
            continue
        how = {q["use"]: q for q in show}
        keep = []
        for q in show:
            w = lies.get(q["use"])
            if w and w not in how:
                continue
            if w:
                q = {k: v for k, v in q.items() if k != "section"}
                if how[w].get("section"):
                    q["section"] = True
            keep.append(q)
        st["lens"]["show"] = keep


# ---------------- automatic detail ----------------
def auto(d, R_ext, role_of, note):
    """a muscle gets its bundles, its tendons and a cut end; a nerve its cords. Never over what is written"""
    n = 0
    for part in d.get("parts", []):
        if part.get("detail", "auto") == "off":
            continue
        for sh in part.get("shapes", []):
            role = role_of(d, sh.get("material")) if isinstance(sh.get("material"), str) else None
            if sh.get("type") != "tube" or not sh.get("radii") or sh.get("bore") or role not in ("muscle", "nerve"):
                continue
            A, D = sh["radii"], sh.get("deeps") or sh["radii"]
            top, round_ = max(A), math.pi * (3 * (max(A) + max(D)) - math.sqrt((3 * max(A) + max(D)) * (max(A) + 3 * max(D)))) / 2
            if "bundles" not in sh:
                sh["bundles"] = max(8, min(18, int(round(2 * round_ / (0.1 * R_ext))))) if role == "muscle" else max(7, min(37, int(round((top / (0.022 * R_ext)) ** 2 / 3))))
                n += 1
                note("muscles in bundles" if role == "muscle" else "nerves in cords")
            if role == "muscle":
                size = [a * b for a, b in zip(A, D)]
                thin = [size[0] < 0.45 * max(size), size[-1] < 0.45 * max(size)]
                sh.setdefault("tendon", [0.16 if thin[0] else -1, 0.84 if thin[1] else 2])
                sh.setdefault("ends", ["round" if thin[0] else "cut", "round" if thin[1] else "cut"])
    return n
