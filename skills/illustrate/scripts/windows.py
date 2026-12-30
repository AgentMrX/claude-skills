"""Windows in a round skin: openings with a given outline in one turned wall, instead of a wedge cut out of it.

An outline is a loop of [s, phi] points on the skin. It is measured on the unrolled skin: along it s, round it phi times
the skin's largest radius. The page opens the same outlines (assets/runtime/player-1.js, WINDOWS: keep the two alike).
Python standard library only."""
import math

import route as RO

KEYS = ({"outline", "round"}, {"outline"})


def cross(a, b, c, d):
    """do two stretches cross?"""
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def widest(sh):
    return max(p[0] for p in sh["profile"])


def flat(sh, w):
    """(centre s, centre phi, the outline round that centre on the unrolled skin)"""
    o = w["outline"]
    cs, cp = (min(p[0] for p in o) + max(p[0] for p in o)) / 2, (min(p[1] for p in o) + max(p[1] for p in o)) / 2
    k = math.radians(1) * widest(sh)
    return cs, cp, [(p[0] - cs, (p[1] - cp) * k) for p in o]


def inside(sh, s, phi):
    """is this place of the skin taken away by a window?"""
    if "_flat" not in sh:
        sh["_flat"] = [flat(sh, w) for w in sh["windows"]]
    k = math.radians(1) * widest(sh)
    for cs, cp, P in sh["_flat"]:
        x, y, c = s - cs, ((phi - cp + 180) % 360 - 180) * k, False
        for i in range(len(P)):
            a, b = P[i], P[i - 1]
            if (a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
                c = not c
        if c:
            return True
    return False


def rounded(sh, w):
    """the outline with its corners rounded by `round` (on the skin)"""
    d = w.pop("round", 0)
    if not d:
        return
    cs, cp, P = flat(sh, w)
    k, out = math.radians(1) * widest(sh), []
    for i, p in enumerate(P):
        a, b = P[i - 1], P[(i + 1) % len(P)]
        la, lb = math.dist(p, a), math.dist(p, b)
        t = min(d, 0.45 * la, 0.45 * lb)
        u, v = [p[j] + (a[j] - p[j]) * t / la for j in (0, 1)], [p[j] + (b[j] - p[j]) * t / lb for j in (0, 1)]
        for q in (0, 1 / 3, 2 / 3, 1):
            out.append([(1 - q) ** 2 * u[j] + 2 * q * (1 - q) * p[j] + q * q * v[j] for j in (0, 1)])
    w["outline"] = [[round(cs + x, 4), round(cp + y / k, 3)] for x, y in out]


def wall_at(sh, s):
    """(outer, inner) radius of the skin at s, or None where it is no hollow wall"""
    P = sh["profile"]
    r = sorted((a[0] + (s - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) for a, b in zip(P, P[1:] + P[:1]) if (a[1] > s) != (b[1] > s)), reverse=True)
    return (r[0], r[1]) if len(r) >= 2 and r[1] > 0 else None


def check(R, path, sh, check_keys, is_num):
    """the windows of one skin; rounds their corners when they are right"""
    n0, W = len(R.errors), sh["windows"]
    for k, why in (("layer", "a skin has windows or a wedge, not both"), ("whole", "a whole shape is never cut"), ("spool", "a turning part has no windows"), ("clip", "a skin has windows or a flat cut, not both"),
                   ("about", "windows are cut in a skin round the main axis"), ("rides", "windows are cut in a skin that stands still")):
        if k in sh:
            R.err(path + "/" + k, why, "Remove %s, or remove windows." % k)
    if not sh.get("outer"):
        R.err(path + "/outer", "windows are cut in an outer skin", "Write \"outer\": true.")
    if not isinstance(W, list) or not 1 <= len(W) <= 6:
        return R.err(path + "/windows", "a skin takes 1 to 6 windows", "\"windows\": [{\"outline\": [[s, phi], ...], \"round\": 0.3}].")
    for i, w in enumerate(W):
        p = "%s/windows/%d" % (path, i)
        if not check_keys(R, p, w, *KEYS):
            continue
        o = w.get("outline")
        if not (isinstance(o, list) and 3 <= len(o) <= 40 and all(isinstance(q, list) and len(q) == 2 and all(is_num(v) and abs(v) < 1e5 for v in q) for q in o)):
            R.err(p + "/outline", "should be 3 to 40 points [s, phi] on the skin", "Traced once round the opening: s along the machine, phi round it in degrees.")
        elif "round" in w and not (is_num(w["round"]) and 0 <= w["round"] < 1e4):
            R.err(p + "/round", "should be a length, 0 or more", "How far from each corner the rounding starts, in the machine's units.")
    if len(R.errors) > n0 or not isinstance(sh.get("profile"), list) or len(sh["profile"]) < 3 or not all(isinstance(q, list) and len(q) >= 2 and is_num(q[0]) and is_num(q[1]) for q in sh["profile"]) or widest(sh) <= 0:
        return
    s0, s1 = min(q[1] for q in sh["profile"]), max(q[1] for q in sh["profile"])
    L, flats = max(s1 - s0, 2 * widest(sh)), []
    least = 0.012 * L
    for i, w in enumerate(W):
        p = "%s/windows/%d" % (path, i)
        o = w["outline"]
        a, b = min(q[0] for q in o), max(q[0] for q in o)
        turn = max(q[1] for q in o) - min(q[1] for q in o)
        P = flat(sh, w)[2]
        if a < s0 + least or b > s1 - least:
            R.err(p + "/outline", "the window reaches s = %g to %g, past the end of the skin (%g to %g)" % (a, b, s0, s1), "Keep it between %.2f and %.2f: skin has to stay at both ends." % (s0 + least, s1 - least))
        elif turn > 200:
            R.err(p + "/outline", "the window goes %d degrees round the skin" % round(turn), "Keep it under 200 degrees: what is left has to hold the skin together.")
        elif min(b - a, max(q[1] for q in P) - min(q[1] for q in P)) < 0.03 * L:
            R.err(p + "/outline", "the window is only %.2f across" % min(b - a, max(q[1] for q in P) - min(q[1] for q in P)), "Nothing could be seen through it. Make it at least %.2f, or leave it out." % (0.03 * L))
        elif any(cross(P[x], P[(x + 1) % len(P)], P[y], P[(y + 1) % len(P)]) for x in range(len(P)) for y in range(x + 2, len(P)) if (y + 1) % len(P) != x):
            R.err(p + "/outline", "the outline crosses itself", "Trace it once round, point after point.")
        elif any(wall_at(sh, a + (b - a) * (j + 0.5) / 24) is None for j in range(24)):
            R.err(p + "/outline", "the skin is solid somewhere along the window, so there is nothing to look into", "Give the profile an inner side there (a wall with a thickness), or move the window.")
        else:
            flats.append((i, w))
    for x in range(len(flats)):
        for y in range(x):
            (i, v), (j, w) = flats[x], flats[y]
            k = math.radians(1) * widest(sh)
            A, B = [(q[0], q[1] * k) for q in v["outline"]], [(q[0], (q[1] + 360 * round((flat(sh, v)[1] - flat(sh, w)[1]) / 360)) * k) for q in w["outline"]]
            gap = min(RO.point_seg(p, B[n - 1], B[n]) for p in A for n in range(len(B)))
            gap = min([gap] + [RO.point_seg(p, A[n - 1], A[n]) for p in B for n in range(len(A))])
            hit = any(cross(A[m - 1], A[m], B[n - 1], B[n]) for m in range(len(A)) for n in range(len(B))) or inside(dict(sh, windows=[w], _flat=[flat(sh, w)]), *v["outline"][0]) or inside(dict(sh, windows=[v], _flat=[flat(sh, v)]), *w["outline"][0])
            if hit or gap < least:
                R.err("%s/windows/%d/outline" % (path, i), "windows %d and %d %s" % (j + 1, i + 1, "run into each other" if hit else "are only %.2f apart" % gap), "Leave a strip of skin of at least %.2f between them, or make them one." % least)
    if len(R.errors) == n0:
        for w in W:
            rounded(sh, w)
