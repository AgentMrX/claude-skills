"""Shapes of soft bodies: a limb (a tube that is thicker and thinner along its line, whole or hollow: a muscle, a bone, a
vessel, a stomach) and a turned shape that swells (it goes from one outline to another with a quantity: a pupil, a lens, a
chamber that squeezes). The page draws both by the same rules (assets/runtime/player-1.js: spline, limbAt, SWELLS; keep the
two alike). Python standard library only."""
import math


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def spline(P, u):
    """the page's smooth line through the points P (centripetal Catmull-Rom), at u = 0 .. len(P) - 1"""
    n = len(P)
    i = min(n - 2, max(0, int(u)))
    w = u - i
    p1, p2 = P[i], P[i + 1]
    p0 = P[i - 1] if i else tuple(2 * p1[k] - p2[k] for k in range(3))
    p3 = P[i + 2] if i + 2 < n else tuple(2 * p2[k] - p1[k] for k in range(3))
    d = [math.dist(a, b) ** 0.5 for a, b in ((p0, p1), (p1, p2), (p2, p3))]
    d1 = d[1] if d[1] > 1e-4 else 1.0
    d0, d2 = d[0] if d[0] > 1e-4 else d1, d[2] if d[2] > 1e-4 else d1
    out = []
    for k in range(3):
        a, b, c, e = p0[k], p1[k], p2[k], p3[k]
        t1 = ((b - a) / d0 - (c - a) / (d0 + d1) + (c - b) / d1) * d1
        t2 = ((c - b) / d1 - (e - b) / (d1 + d2) + (e - c) / d2) * d1
        out.append(b + t1 * w + (-3 * b + 3 * c - 2 * t1 - t2) * w * w + (2 * b - 2 * c + t1 + t2) * w * w * w)
    return tuple(out)


def limb_at(R, u):
    """how thick a limb is at u = 0 .. len(R) - 1: smooth, and never beyond the values it runs between"""
    n = len(R)
    i = min(n - 2, max(0, int(u)))
    w, d = u - i, [R[k + 1] - R[k] for k in range(n - 1)]

    def lean(k):
        if k == 0 or k == n - 1:
            return d[min(k, n - 2)]
        a, b = d[k - 1], d[k]
        return 2 * a * b / (a + b) if a * b > 0 else 0.0
    m0, m1 = lean(i), lean(i + 1)
    return (2 * w ** 3 - 3 * w * w + 1) * R[i] + (w ** 3 - 2 * w * w + w) * m0 + (3 * w * w - 2 * w ** 3) * R[i + 1] + (w ** 3 - w * w) * m1


def line_of(F, sh):
    """the points of a limb's path in the machine's frame, angles taken the short way round"""
    q = [list(F.point(p)) for p in sh["path"]]
    for a, b in zip(q, q[1:]):
        while b[2] - a[2] > 180:
            b[2] -= 360
        while b[2] - a[2] < -180:
            b[2] += 360
    return [(r * math.sin(math.radians(f)), s, r * math.cos(math.radians(f))) for r, s, f in q]


def along(F, sh, step):
    """[(centre, outer radius, inner radius)] along a limb; of an oval one [(centre, radius across, inner radius, radius deep, the
    way that is deep)]. The page's twin of the frame: assets/runtime/tissue.js, limbFrames"""
    P, out, D = line_of(F, sh), [], sh.get("deeps")
    bores = sh.get("bores") or ([sh["bore"]] * len(P) if sh.get("bore") else None)
    for i in range(len(P) - 1):
        m = max(3, min(40, int(math.ceil(math.dist(P[i], P[i + 1]) / step))))
        for j in range(m + (i == len(P) - 2)):
            u = i + j / m
            out.append((spline(P, u), limb_at(sh["radii"], u), limb_at(bores, u) if bores else 0.0) + ((limb_at(D, u), None) if D else ()))
    if not D:
        return out
    was, a = None, math.radians(sh.get("roll", 0))
    for i, q in enumerate(out):
        c, t = q[0], _way(out, i)
        o = _flat((0.0, 0.0, 1.0) if sh.get("_level") else (c[0], 0.0, c[2]) if math.hypot(c[0], c[2]) > 1e-3 else was or (0.0, 0.0, 1.0), t, was)
        if was and sum(x * y for x, y in zip(o, was)) < 0:
            o = tuple(-x for x in o)
        was = o
        x = (t[1] * o[2] - t[2] * o[1], t[2] * o[0] - t[0] * o[2], t[0] * o[1] - t[1] * o[0])
        out[i] = q[:4] + (tuple(o[k] * math.cos(a) - x[k] * math.sin(a) for k in range(3)),)
    return out


def _way(C, i):
    a, b = C[max(0, i - 1)][0], C[min(len(C) - 1, i + 1)][0]
    L = math.dist(a, b) or 1
    return tuple((b[k] - a[k]) / L for k in range(3))


def _flat(o, t, was):
    """the direction o, made square to the line's own"""
    for v in (o, was, (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)):
        if v is None:
            continue
        n = math.sqrt(sum(x * x for x in v)) or 1
        k = sum(x * y for x, y in zip(v, t)) / n
        w = tuple(x / n - k * y for x, y in zip(v, t))
        n = math.sqrt(sum(x * x for x in w))
        if n > 0.15:
            return tuple(x / n for x in w)
    return (0.0, 0.0, 1.0)


def mixed(A, B, t):
    """(radius across, radius deep, the deep way or None) between two places of along()"""
    a = A[1] + (B[1] - A[1]) * t
    return (a, A[3] + (B[3] - A[3]) * t, A[4]) if len(A) > 3 else (a, a, None)


def rings(F, sh, step, n=16):
    """[(centre, [points round it])] of a limb's outer side"""
    C, out = along(F, sh, step), []
    for i, q in enumerate(C):
        c, r = q[0], q[1]
        if len(q) > 3:
            t, o = _way(C, i), q[4]
            x = (t[1] * o[2] - t[2] * o[1], t[2] * o[0] - t[0] * o[2], t[0] * o[1] - t[1] * o[0])
            out.append((c, [tuple(c[k] + r * math.cos(2 * math.pi * j / n) * x[k] + q[3] * math.sin(2 * math.pi * j / n) * o[k] for k in range(3)) for j in range(n)]))
            continue
        a, b = C[max(0, i - 1)][0], C[min(len(C) - 1, i + 1)][0]
        t = [b[k] - a[k] for k in range(3)]
        L = math.sqrt(sum(v * v for v in t)) or 1
        t = [v / L for v in t]
        e = (0.0, 0.0, 1.0) if abs(t[2]) < 0.8 else (1.0, 0.0, 0.0)
        u = (t[1] * e[2] - t[2] * e[1], t[2] * e[0] - t[0] * e[2], t[0] * e[1] - t[1] * e[0])
        L = math.sqrt(sum(v * v for v in u)) or 1
        u = [v / L for v in u]
        w = (t[1] * u[2] - t[2] * u[1], t[2] * u[0] - t[0] * u[2], t[0] * u[1] - t[1] * u[0])
        out.append((c, [tuple(c[k] + r * (math.cos(2 * math.pi * j / n) * u[k] + math.sin(2 * math.pi * j / n) * w[k]) for k in range(3)) for j in range(n)]))
    return out


def distance(C):
    """the distance from a point to a limb, and a test for its hollow; C: along()"""
    if len(C[0]) > 3:
        def oval(p):
            best = 1e9
            for A, B in zip(C, C[1:]):
                a, b = A[0], B[0]
                v = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
                q = (p[0] - a[0], p[1] - a[1], p[2] - a[2])
                t = max(0.0, min(1.0, (q[0] * v[0] + q[1] * v[1] + q[2] * v[2]) / ((v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1e-12)))
                e = (q[0] - t * v[0], q[1] - t * v[1], q[2] - t * v[2])
                L2 = e[0] * e[0] + e[1] * e[1] + e[2] * e[2]
                ra, rb, o = mixed(A, B, t)
                y = e[0] * o[0] + e[1] * o[1] + e[2] * o[2]
                k = math.sqrt(max(0.0, L2 - y * y) / (ra * ra) + y * y / (rb * rb))
                if k <= 1:
                    return 0.0
                best = min(best, math.sqrt(L2) * (1 - 1 / k))
            return best
        return oval, lambda p: False
    # of each stretch: its start, its way, what divides by its length squared, the radii at its start and how much they grow
    S = [(a, tuple(b[k] - a[k] for k in range(3)), 1 / (math.dist(a, b) ** 2 or 1e-12), ra, rb - ra, ia, ib - ia) for (a, ra, ia), (b, rb, ib) in zip(C, C[1:])]
    def near(p):
        best, hollow = 1e9, 0.0
        x, y, z = p
        for a, v, k, ra, da, ia, di in S:
            qx, qy, qz = x - a[0], y - a[1], z - a[2]
            t = (qx * v[0] + qy * v[1] + qz * v[2]) * k
            t = 0.0 if t < 0 else 1.0 if t > 1 else t
            ex, ey, ez = qx - t * v[0], qy - t * v[1], qz - t * v[2]
            d = math.sqrt(ex * ex + ey * ey + ez * ez)
            if d - ra - da * t < best:
                best, hollow = d - ra - da * t, d - ia - di * t
        return best, hollow

    def dist(p):
        out, inn = near(p)
        return max(0.0, out, -inn if inn < 0 else 0.0)
    return dist, lambda p: near(p)[1] < 0


def check_limb(R, path, sh):
    """a tube whose radius (and bore) is a list, one for each point of its path. Afterwards `radius` and `bore` are the largest"""
    P = sh.get("path")
    if isinstance(sh.get("radius"), list) and any(isinstance(x, list) for x in sh["radius"]):
        two = [x if isinstance(x, list) else [x, x] for x in sh["radius"]]
        if not all(len(x) == 2 and all(is_num(v) and v > 0 for v in x) for x in two):
            R.err(path + "/radius", "a flat limb has [across, deep] for each point, half its width and half its depth", "For example [[4.5, 0.4], [4.8, 1], [3, 0.9]]: deep is the way out from the axis.")
            return False
        if "bore" in sh:
            R.err(path + "/bore", "a limb that is tied and hollow has a round section" if "tied" in sh else "an oval tube that is hollow has a `bore` of numbers above 0", "Give it round radii, or leave `bore` out." if "tied" in sh else "One for each point, a number or [across, deep], or one number for all.")
            return False
        sh["radius"], sh["deeps"] = [x[0] for x in two], [float(x[1]) for x in two]
    for k in ("bundles", "tendon", "ends", "roll", "hugs"):
        if k in sh and not isinstance(sh.get("radius"), list) and "radii" not in sh:
            R.err(path + "/" + k, "%s is for a limb: a tube whose radius is a list" % k, "Write one radius for each point of the path.")
            return False
    if "bundles" in sh and not (isinstance(sh["bundles"], int) and 3 <= sh["bundles"] <= 60):
        R.err(path + "/bundles", "should be a whole number from 3 to 60", "Leave it out: a muscle and a nerve get theirs from the build.")
        return False
    if "tendon" in sh and not (isinstance(sh["tendon"], list) and len(sh["tendon"]) == 2 and all(is_num(x) for x in sh["tendon"]) and sh["tendon"][0] < sh["tendon"][1]):
        R.err(path + "/tendon", "tendon is [until, from], shares of the muscle's length", "[0.2, 0.9]: white for the first fifth and the last tenth. -1 and 2 stand for none.")
        return False
    if "ends" in sh and not (isinstance(sh["ends"], list) and len(sh["ends"]) == 2 and all(x in ("round", "cut") for x in sh["ends"])):
        R.err(path + "/ends", "ends is two of \"round\" and \"cut\"", "A cut end is flat and shows the bundles.")
        return False
    if "roll" in sh and not is_num(sh["roll"]):
        R.err(path + "/roll", "roll is an angle in degrees", "It turns a flat limb about its own line.")
        return False
    if "hugs" in sh and (sh["hugs"] is not True or sh.get("_level")):
        R.err(path + "/hugs", "hugs is true: a flat limb that bends round the body it lies on, in a file described round one axis", "Leave it out for a straight section.")
        return False
    w = sh.get("swells")
    if w is not None:
        good = lambda v: isinstance(v, list) and len(v) == len(P or []) and all(is_num(x) and x > 0 or isinstance(x, list) and len(x) == 2 and all(is_num(y) and y > 0 for y in x) for x in v)
        if not isinstance(sh.get("radius"), list) and "radii" not in sh or not isinstance(w, dict) or set(w) - {"by", "radius", "radii", "deeps"} or not isinstance(w.get("by"), str) or not good(w.get("radius")) or "sheath" in sh:
            R.err(path + "/swells", "a limb swells to a second radius list: {\"by\": quantity, \"radius\": [one for each point of its path]}, and to a second \"bore\" list if it is hollow", "For example {\"by\": \"beat\", \"radius\": [2, 3.1, 1.4]}. A limb in a sheath does not swell.")
            return False
        w["deeps"] = [float(x[1] if isinstance(x, list) else x) for x in w["radius"]]
        w["radii"] = [float(x[0] if isinstance(x, list) else x) for x in w["radius"]]
    for k, many in (("radius", "radii"), ("bore", "bores")):
        v = sh.get(k)
        if not isinstance(v, list):
            continue
        if not isinstance(P, list) or len(v) != len(P):
            R.err(path + "/" + k, "a tube that changes its thickness has one %s for each point of its path: %s" % (k, "%d for %d points" % (len(v), len(P)) if isinstance(P, list) else "the path is a run along a wall"), "Write as many numbers as the path has points, or one number for the whole tube.")
            return False
        if not all(is_num(x) and x > 0 for x in v):
            R.err(path + "/" + k, "every %s is a number above 0" % k, "An end that runs out to a point: 0.05.")
            return False
        sh[many] = [float(x) for x in v]
        sh[k] = max(sh[many])
    if "bores" in sh and "radii" not in sh and is_num(sh.get("radius")):
        sh["radii"] = [float(sh["radius"])] * len(sh["bores"])
    if "radii" in sh:
        for k in ("clamps", "wound"):
            if k in sh:
                R.err(path + "/" + k, "a tube that changes its thickness takes no %s" % k, "Leave it out, or give the tube one radius.")
                return False
        if is_num(sh.get("bore")):
            B = sh.get("bores") or [float(sh["bore"])] * len(sh["radii"])
            bad = [i for i, (a, b) in enumerate(zip(sh["radii"], B)) if b >= 0.97 * a]
            if bad:
                R.err(path + "/bore", "at point %d the hollow (radius %g) leaves no wall in a body of radius %g" % (bad[0] + 1, B[bad[0]], sh["radii"][bad[0]]), "Make it about %.2f there." % (0.8 * sh["radii"][bad[0]]))
                return False
    return True


# ---------------- a turned shape that swells ----------------
def check_swells(R, C, path, sh, check_keys, loop_ok):
    w = sh["swells"]
    if not check_keys(R, path + "/swells", w, {"to", "by"}, {"to", "by"}):
        return
    for k in ("holes", "windows", "vents", "spool", "about", "rides", "clip", "faces"):
        if k in sh:
            R.err(path + "/swells", "a shape that swells takes no %s" % k, "Give the piece that swells an outline of its own, without %s." % k)
            return
    if w.get("by") not in C.quantities:
        R.err(path + "/swells/by", "unknown quantity %r" % (w.get("by"),), "Name a quantity: at 0 the shape has its `profile`, at 1 the outline `to`.")
    if loop_ok(R, path + "/swells/to", w.get("to")) and isinstance(sh.get("profile"), list) and len(w["to"]) != len(sh["profile"]):
        R.err(path + "/swells/to", "the second outline has %d points and the profile has %d" % (len(w["to"]), len(sh["profile"])), "Each point goes straight to the point of the same number: give both outlines the same number of points, in the same order.")


def swelling(d):
    return [sh for p in d.get("parts") or [] for sh in p.get("shapes") or [] if sh.get("type") == "revolve" and sh.get("swells")]


def stand(d, Q):
    """give every shape that swells the outline it has at these quantities (`profile`); what was written stays in swells.from"""
    for sh in swelling(d):
        w = sh["swells"]
        w.setdefault("from", [list(q) for q in sh["profile"]])
        v = max(0.0, min(1.0, Q.get(w["by"], 0.0)))
        sh["profile"] = [[round(a[0] + (b[0] - a[0]) * v, 4), round(a[1] + (b[1] - a[1]) * v, 4)] + list(a[2:]) for a, b in zip(w["from"], w["to"])]


# ---------------- a turned outline without corners ----------------
def curve(P, n=4):
    """a closed outline [[r, s, smooth], ...] drawn as one soft line through its points: a point marked 1 is passed in a curve, the
    others stay corners. A soft point on the axis is passed level, as the two halves of a round body meet there"""
    m, out = len(P), []
    flat = lambda q: (q[0], q[1], 0.0)
    soft = lambda q: len(q) > 2 and bool(q[2])
    for i in range(m):
        a, b = P[i], P[(i + 1) % m]
        out.append(list(a))
        on_axis = a[0] < 1e-6 and b[0] < 1e-6
        if on_axis or not (soft(a) or soft(b)) or math.dist(a[:2], b[:2]) < 1e-6:
            continue

        def beyond(p, q, other):       # the point before p (seen from q): its neighbour, its mirror image on the axis, or straight on from a corner
            if not soft(p):
                return tuple(2 * x - y for x, y in zip(flat(p), flat(q)))
            if p[0] < 1e-6:
                return (-q[0], q[1], 0.0)
            return flat(other)
        L = [beyond(a, b, P[i - 1]), flat(a), flat(b), beyond(b, a, P[(i + 2) % m])]
        for j in range(1, n):
            q = spline(L, 1 + j / n)
            out.append([round(max(0.0, q[0]), 4), round(q[1], 4), 1])
    return out


def curved(R, d):
    """write out every turned shape that is `curved` as the soft line it stands for"""
    for i, p in enumerate(d.get("parts") or []):
        for j, sh in enumerate(p.get("shapes") or [] if isinstance(p, dict) and isinstance(p.get("shapes"), list) else []):
            if not isinstance(sh, dict) or "curved" not in sh:
                continue
            path = "parts/%d/shapes/%d" % (i, j)
            if sh.get("type") != "revolve" or sh.pop("curved") is not True or "faces" in sh:
                R.err(path + "/curved", "curved is true, on a revolve without faces", "It draws the profile as one soft line through its points marked 1. Leave it out for a shape with straight sides.")
                continue
            good = lambda q: isinstance(q, list) and len(q) >= 3 and all(isinstance(x, list) and len(x) in (2, 3) and all(is_num(v) for v in x) for x in q)
            w = sh.get("swells") if isinstance(sh.get("swells"), dict) else {}
            if good(sh.get("profile")):
                same = good(w.get("to")) and len(w["to"]) == len(sh["profile"])
                if same:        # the same points are soft in both outlines, or their numbers would differ
                    w["to"] = curve([q[:2] + p_[2:] for q, p_ in zip(w["to"], sh["profile"])])
                sh["profile"] = curve(sh["profile"])
