"""Forms of a solid that take a rule to draw: a crown wheel, whose teeth stand on its face; a ring with teeth inside; a bevel wheel,
whose teeth lie on a cone; a worm; a clock spring, which is wound
tighter or looser as the parts at its two ends turn; the pins of a drum, set by a tune, and the row of teeth that they pluck;
like pieces strewn about at no even distance; and figures and capital letters that stand on a face. Each becomes the plain pieces and places of free.py; what moves in them the page
works out by the same rules (assets/runtime/solid.js, the twin of what is measured here). Python standard library only."""
import math
import random

import moves as MV


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) < 1e5


def triple(v):
    return isinstance(v, list) and len(v) == 3 and all(num(x) for x in v)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def tooth_of(sh):
    """how high the teeth of a wheel are, or the thread of a worm"""
    t = sh.get("tooth")
    if num(t) and t > 0:
        return t
    return 0.32 * sh["radius"] if sh.get("form") == "worm" else 2.1 * sh["radius"] / sh["teeth"]


# ---------------- a crown wheel, a worm ----------------
def crown(R, path, sh, slab):
    z, r, d, b = sh["teeth"], sh["radius"], sh["depth"], sh.get("bore", 0)
    if not (isinstance(z, int) and not isinstance(z, bool) and 8 <= z <= 200):
        R.err(path + "/teeth", "a crown wheel has 8 to 200 teeth", "Count them on the real one; a very fine one may have fewer.")
        return []
    t = tooth_of(sh)
    wide = sh.get("width", min(2.4 * t, 0.5 * r))
    if not (num(wide) and 0 < wide < 1.6 * r) or not 0 <= b < r - wide / 2:
        R.err(path + "/width", "the teeth of a crown wheel stand in a ring as broad as `width`, about `radius` from its middle, and the hole `bore` ends inside it", "Radius 4 with teeth 0.6 broad: \"radius\": 4, \"width\": 0.6, \"bore\": 3.2 for a rim, 0.4 for a disc.")
        return []
    lo, hi = r - wide / 2, r + wide / 2
    out = [{"k": "turned", "loop": [[b, -d / 2], [hi + 0.15 * wide, -d / 2], [hi + 0.15 * wide, d / 2], [b, d / 2]]}]
    h = 0.46 * math.pi / z
    for i in range(z):
        a = 2 * math.pi * i / z
        P = [[q * math.sin(a + s * h), q * math.cos(a + s * h)] for q, s in ((lo, 1), (lo, -1), (hi, -1), (hi, 1))]
        for s in (1, -1) if sh.get("both") else (1,):
            w = sorted((s * (d / 2 - 0.1 * t), s * (d / 2 + t)))
            out.append(slab(P, w[0], w[1], (), min(0.22 * t, 0.35 * lo * h)))
    return out


SIDE = ((-0.36, -0.55), (-0.245, 0.0), (-0.12, 0.45), (0.12, 0.45), (0.245, 0.0), (0.36, -0.55))      # a tooth: [share of a tooth to the side, how high there, in tooth heights]


def ring(R, path, sh, slab, circle):
    """a ring with its teeth inside, one of them at the top"""
    z, r, t = sh["teeth"], sh["radius"], tooth_of(sh) if isinstance(sh["teeth"], int) and sh["teeth"] > 0 else 0
    if not (isinstance(z, int) and not isinstance(z, bool) and 14 <= z <= 200):
        R.err(path + "/teeth", "a ring has 14 to 200 teeth on its inside", "Count them on the real one; a very fine one may have fewer.")
        return []
    rim = sh.get("rim", r + 1.6 * t)
    if not num(rim) or rim < r + 0.8 * t:
        R.err(path + "/rim", "rim is the radius of the ring's outside, beyond its teeth: at least %.3g here" % (r + 0.8 * t), "Leave it out (it is then %.3g), or make it larger." % (r + 1.6 * t))
        return []
    hole = [[q * math.sin(a), q * math.cos(a)] for i in range(z) for f, h in SIDE for q, a in [(r - h * t, 2 * math.pi * (i + f) / z)]]
    return [slab(circle(0, 0, rim, 96), -sh["depth"] / 2, sh["depth"] / 2, [hole])]


def bevel(R, path, sh):
    """a wheel whose teeth lie on a cone and grow smaller toward its tip, where the shafts of the pair cross. w is 0 in the middle of
    the circle on which the teeth meet at their wide end, and grows toward the tip"""
    z, r, d, b = sh["teeth"], sh["radius"], sh["depth"], sh.get("bore", 0)
    if not (isinstance(z, int) and not isinstance(z, bool) and 6 <= z <= 200):
        R.err(path + "/teeth", "a bevel wheel has 6 to 200 teeth", "Count them on the real one; a very fine one may have fewer.")
        return []
    if "cone" not in sh:
        R.err(path + "/cone", "nothing says how steep the cone of this bevel wheel is", "Let one of the pair `meshes` with the other's part: the cone follows from the teeth. A wheel that meets none takes \"cone\": 45, the degrees between its shaft and its teeth.")
        return []
    if not (num(sh["cone"]) and 5 <= sh["cone"] <= 85):
        R.err(path + "/cone", "the cone of a bevel wheel is 5 to 85 degrees, between its shaft and its teeth", "Two alike at a right angle: 45. Beyond 85 it is a `crown`, below 5 a `gear`.")
        return []
    t, c, s = tooth_of(sh), math.cos(math.radians(sh["cone"])), math.sin(math.radians(sh["cone"]))
    long = r / s                    # from the wide end to the tip, along the teeth
    wide = sh.get("width", 0.32 * long)
    if not (num(wide) and 0 < wide <= 0.7 * long):
        R.err(path + "/width", "width is how long the teeth are, along the cone: at most %.3g here" % (0.7 * long), "Leave it out (it is then %.3g)." % (0.32 * long))
        return []
    k, foot = 1 - wide / long, r - 0.55 * t * c
    low, top = -0.55 * t * s, wide * c
    if not 0 <= b < 0.92 * k * foot:
        R.err(path + "/bore", "the hole ends inside the narrow end of the teeth, which is %.3g from the middle" % (k * foot), "Make the bore smaller, or the teeth shorter (`width`).")
        return []
    return [{"k": "turned", "loop": [[b, low - d], [foot, low - d], [foot, low], [r, 0.0], [k * r, top], [k * foot, top + k * low], [b, top + k * low]],
             "teeth": {"z": z, "at": [3, 4], "rise": [[t * c, t * s], [k * t * c, k * t * s]], "side": [list(q) for q in SIDE]}}]


def section(g, angle):
    """the half section of a turned piece at this angle about its line; one with teeth is higher and lower round about"""
    q = g.get("teeth")
    if not q:
        return g["loop"]
    f = (angle / (2 * math.pi) - 0.25) * q["z"]
    f -= math.floor(f + 0.5)
    S_ = q["side"]
    h = S_[0][1] if abs(f) >= S_[-1][0] else next(a[1] + (b[1] - a[1]) * (f - a[0]) / (b[0] - a[0]) for a, b in zip(S_, S_[1:]) if a[0] <= f <= b[0])
    L = [list(p) for p in g["loop"]]
    for i, (x, y) in zip(q["at"], q["rise"]):
        L[i] = [L[i][0] + h * x, L[i][1] + h * y]
    return L


def worm(R, path, sh, L):
    r, n, t = sh["radius"], sh["turns"], tooth_of(sh)
    if not L > 2.05 * n * 0.3 * t or t >= 0.9 * r:
        R.err(path + "/turns", "a thread %.2g high does not go round %g times on a length of %.2f" % (t, n, L), "Fewer `turns`, or a lower `tooth`. With a wheel that it drives, one turn is as long as one of the wheel's teeth is wide.")
        return []
    w = 0.5 * t
    return [{"k": "turned", "loop": [[0, 0.0], [r - 0.5 * w, 0.0], [r - 0.5 * w, L], [0, L]]}, {"k": "coil", "r": r, "w": [w, L - w], "turns": n, "wire": w}]


# ---------------- a clock spring ----------------
def lies(q, turns):
    """a wound strip that has so many turns now: how its distance from the middle grows along it, (evenly, the rest, by this power).
    It keeps its length: with more turns it lies near its shaft, with fewer near the wall"""
    even = q["gap"] * turns
    room = max(1e-6, q["r1"] - q["r0"] - even)
    m = (q["long"] / (2 * math.pi * turns) - q["r0"] - even / 2) / room
    return even, room, 1 / max(0.04, min(0.94, m)) - 1


def strip(q, turns, turned=0.0):
    """the outline of a wound strip in its own plane, its inner end turned so many degrees: out along one side, back along the other"""
    even, room, p = lies(q, turns)
    out, back, n = [], [], q["n"]
    for i in range(n + 1):
        u = i / n
        r, a = q["r0"] + even * u + room * u ** p, math.radians(turned) + q["way"] * 2 * math.pi * turns * u
        for L, s in ((out, 0.5), (back, -0.5)):
            L.append([(r + s * q["thick"]) * math.cos(a), (r + s * q["thick"]) * math.sin(a)])
    return out + back[::-1]


def spiral(R, path, sh, slab):
    r0, r1, n, t = sh["inner"], sh["radius"], sh["turns"], sh.get("thick", 0)
    t = t or 0.32 * (r1 - r0) / n if num(r1) and num(r0) and num(n) and n else 0
    if not (num(r0) and num(r1) and 0 < r0 < r1 and num(n) and 1.5 <= abs(n) <= 24 and num(t) and t > 0 and 1.2 * t * abs(n) < r1 - r0):
        R.err(path + "/turns", "a clock spring winds 1.5 to 24 times from `inner`, the radius of its shaft, out to `radius`, and its turns keep apart", "Six turns from 0.3 to 1.5: \"inner\": 0.3, \"radius\": 1.5, \"turns\": 6, \"depth\": 2.8; `thick` may be left out.")
        return []
    q = {"r0": r0, "r1": r1 - t / 2, "turns": abs(n), "way": 1 if n > 0 else -1, "thick": t, "gap": 1.15 * t, "n": int(22 * abs(n))}
    q["long"] = 2 * math.pi * abs(n) * (q["r0"] + q["r1"]) / 2
    sh["winds"] = q
    return [slab(strip(q, q["turns"]), -sh["depth"] / 2, sh["depth"] / 2)]


def turned_by(E, v, axis):
    """how many degrees these motions have turned a part about this line"""
    out = 0.0
    for e in E:
        if "turn" in e:
            c = dot(e["line"][1], axis)
            if abs(c) > 0.99:
                out += e["turn"] * MV.place_of(e, v) * (1 if c > 0 else -1)
    return out


def wound(R, path, sh, rows):
    """a clock spring whose ends go with parts that turn: which way it must be wound so that it tightens, and how long it is"""
    q, M = sh["winds"], sh["places"][0]
    axis, e, name = (M[2], M[5], M[8]), sh["ends"], sh.get("name") or "it"
    E = {k: rows[p][1] for k, p in e.items()}
    if len({rows[p][0] for p in e.values()}) > 1 or any("turns" in m or m.get("on") for L in E.values() for m in L):
        R.err(path + "/ends", "'%s' would be wound tighter for ever: what holds one of its ends turns on and on" % name, "Let it `swing` so far in a round, with a `when`: {\"when\": [[0, 0], [0.3, 1]], \"swing\": 720, \"hinge\": {...}}.")
        return False
    if not any(abs(dot(m["line"][1], axis)) > 0.99 for L in E.values() for m in L if "turn" in m):
        R.err(path + "/ends", "nothing that holds '%s' turns about its middle line" % name, "\"from\" is the part of the shaft in its middle, \"to\" the part at its outer end; `toward` is the way the shaft points.")
        return False
    T = sorted({0.0, 1.0} | {k / 40 for k in range(41)} | {x[0] for L in E.values() for m in L for x in m.get("when") or []})
    more = [(turned_by(E.get("to", []), t, axis) - turned_by(E.get("from", []), t, axis)) / 360 for t in T]
    far = max(more, key=abs)
    if q["way"] * far < 0:         # wound the other way: what winds it up makes it tighter
        q["way"] = -q["way"]
    lo, hi = [f(q["turns"] + q["way"] * x for x in more) for f in (min, max)]
    q["long"] = 2 * math.pi * (lo + hi) / 2 * (q["r0"] + q["r1"]) / 2
    if lo < 1.2 or q["r0"] + q["gap"] * hi > 0.96 * q["r1"]:
        most = 0.96 * (q["r1"] - q["r0"]) / q["gap"]
        R.err(path + "/turns", "'%s' has %.1f turns when it is loosest and %.1f when it is tightest, and there is room for 1.2 to %.1f" % (name, lo, hi, most), "Give it %s, or let the part that winds it turn less." % ("more turns" if lo < 1.2 else "fewer turns or a thinner strip (`thick`)"))
        return False
    sh["pieces"][0]["outline"] = [[round(x, 5) for x in p] for p in strip(q, q["turns"])]
    q.update({k: round(v, 6) for k, v in q.items() if isinstance(v, float)})
    R.notes.append("'%s' is wound from %.1f to %.1f turns and back" % (name, lo, hi))
    return True


def wound_now(sh, m):
    """the spring in the view at hand"""
    M = sh["places"][0]
    axis = (M[2], M[5], M[8])
    a, b = [turned_by((m.mv[p] if "each" in m.mv[p] else {"each": [m.mv[p]]})["each"], m.v.get(p, 0.0), axis) if p in m.mv else 0.0 for p in (sh["ends"].get("from"), sh["ends"].get("to"))]
    q = sh["winds"]
    return dict(sh, pieces=[dict(sh["pieces"][0], outline=strip(q, max(1.0, q["turns"] + q["way"] * (b - a) / 360), a))])


# ---------------- the pins of a drum, and what they pluck ----------------
def pins(R, path, sh, w, basis):
    """the places of a drum's pins: [(foot, (u, v, w))], each pointing away from the drum's line. The tune says which row each of
    them stands in, one after the other round the drum"""
    n, tune = sh.get("rows"), sh.get("tune")
    if not (isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 80) or not (num(sh.get("step", 0)) and sh.get("step", 0) > 0) or not all(num(sh.get(k)) and sh[k] > 0 for k in ("radius", "tall", "wire")):
        R.err(path + "/rows", "pins stand in `rows` side by side, `step` apart, on a drum of this `radius`, each `tall` and as thick as `wire`", "{\"form\": \"pins\", \"at\": [the drum's line, at the first row], \"toward\": \"right\", \"radius\": 1.2, \"tall\": 0.25, \"wire\": 0.05, \"rows\": 18, \"step\": 0.36, \"tune\": [0, 4, 2, [7, 9], 5]}.")
        return None
    if tune is None:        # no tune is written: two pins or so for each row, in no order
        rnd, tune = random.Random(sh.get("name") or "pins"), []
        for _ in range(2):
            L = list(range(n))
            rnd.shuffle(L)
            tune += L
    got = [(i, k) for i, v in enumerate(tune if isinstance(tune, list) else []) for k in (v if isinstance(v, list) else [v]) if v is not None]
    if not got or len(got) > 400 or not all(isinstance(k, int) and not isinstance(k, bool) and 0 <= k < n for _, k in got):
        R.err(path + "/tune", "tune lists the rows in the order in which they sound, 0 to %d: a list in it sounds together, null is a rest" % (n - 1), "\"tune\": [0, 4, 2, null, [7, 9], 5]: six moments, evenly round the drum. Left out, the pins stand in no order.")
        return None
    U, V = basis(w)
    if dot(cross(U, V), w) < 0:
        U = tuple(-x for x in U)
    out = []
    for i, k in got:
        a = 2 * math.pi * (i + 0.5) / len(tune) + math.radians(sh.get("spin", 0))
        d = tuple(math.cos(a) * U[j] + math.sin(a) * V[j] for j in range(3))
        foot = tuple(sh["at"][j] + w[j] * k * sh["step"] + d[j] * sh["radius"] * 0.96 for j in range(3))
        out.append((foot, (w, cross(d, w), d)))
    return out


def pluck_ok(R, path, sh):
    p = sh["pluck"]
    if not isinstance(p, dict) or set(p) - {"by", "swing", "hinge", "soft"} or not {"by", "swing", "hinge"} <= set(p) or not (num(p["swing"]) and 0 < abs(p["swing"]) <= 60) or not isinstance(p["by"], str) or p.get("soft", True) is not True:
        R.err(path + "/pluck", "pluck says whose pins catch these pieces and how far each gives way: {\"by\": name of the pins, \"swing\": degrees, \"hinge\": {\"at\", \"toward\"}}", "The teeth of a comb are one solid with `repeat`: \"pluck\": {\"by\": \"pins\", \"swing\": 5, \"hinge\": {\"at\": [0, 0, 2.6], \"toward\": \"right\"}}. \"soft\": true lifts and lets down in place of letting go.")
        return False
    return True


def plucked(R, path, sh, S, FR, P, rows, seconds):
    """when each piece of a row is caught by the pins of a turning drum: a table of its own for each of them"""
    q, name = sh.pop("pluck"), sh.get("name") or "it"
    own = [(pid, s) for pid, (_, p) in P.items() for s in p.get("shapes") or [] if isinstance(s, dict) and s.get("form") == "pins" and s.get("places") and FR.plain_name(s.get("name")) == q["by"]]
    h = q["hinge"]
    w = FR.way(h.get("toward", "front")) if isinstance(h, dict) and not set(h) - {"at", "toward"} else None
    if not own or w is None or not triple(h.get("at")):
        R.err(path + "/pluck", "no solid of the form `pins` is called '%s'" % q["by"] if not own else "a hinge is {\"at\": [x, y, z], \"toward\": a direction}", "The pins stand on the drum and belong to its part." if not own else "The line at the root of the pieces, about which they bend.")
        return
    pid = own[0][0]
    row = rows.get(pid)
    T = [e for e in (row or (0, []))[1] if "turn" in e]
    if not T or row[0] != "play" or any("turns" in e for e in row[1]):
        R.err(path + "/pluck/by", "'%s', the part of these pins, does not turn with the clock `play`" % pid, "Give it a `move` with `turns`, or let it `mesh` with what drives it.")
        return
    o, x = T[0]["line"]
    o, x = tuple(o), tuple(x)
    gone = lambda t: turned_by(T, t, x)
    e1 = tuple(v for v in FR.unit(cross(x, (0.0, 0.0, 1.0) if abs(x[2]) < 0.9 else (0.0, 1.0, 0.0))))
    e2 = cross(x, e1)

    def about(p):
        """a point as the drum measures it: (how far along, how far out, at which angle)"""
        d = tuple(p[k] - o[k] for k in range(3))
        a, b = dot(d, e1), dot(d, e2)
        return dot(d, x), math.hypot(a, b), math.degrees(math.atan2(b, a))
    PINS = []
    for _, s in own:
        L, wire = max(v[1] for v in s["pieces"][0]["loop"]), max(v[0] for v in s["pieces"][0]["loop"])
        for M in s["places"]:
            along, out, a = about(tuple(M[9 + k] + L * M[3 * k + 2] for k in range(3)))
            PINS.append((along, out, a, wire))
    steps, first, line0 = [k / 720 for k in range(721)], sh["places"][0], (S.pt(h["at"]), S.dir(w))
    A, tables, at, empty, far = [gone(t) for t in steps], [], [], 0, None
    for M in sh["places"]:
        one = dict(sh, places=[M], voids=[])
        pts = [about(p) for p in FR.cloud(one, 1e9, 1)]
        tip = min(pts, key=lambda p: p[1])
        near = [p for p in pts if p[1] < tip[1] + 0.05 * (max(q_[1] for q_ in pts) - tip[1]) + 1e-6]
        a_ = tip[2] + sum((p[2] - tip[2] + 180) % 360 - 180 for p in near) / len(near)
        mid, half = (min(p[0] for p in near) + max(p[0] for p in near)) / 2, (max(p[0] for p in near) - min(p[0] for p in near)) / 2
        mine = [p for p in PINS if abs(p[0] - mid) <= half + p[3]]
        hinge = tuple(line0[0][k] + M[9 + k] - first[9 + k] for k in range(3))
        at.append([round(v, 5) for v in hinge])
        if mine and max(p[1] for p in mine) < tip[1]:
            far = far or (tip[1], max(p[1] for p in mine))
        arm = math.sqrt(max(1e-9, sum(v * v for v in cross(tuple(o[k] + e1[k] * tip[1] * math.cos(math.radians(a_)) + e2[k] * tip[1] * math.sin(math.radians(a_)) + x[k] * mid - hinge[k] for k in range(3)), line0[1]))))
        hold = max(1.5, abs(q["swing"]) * arm / max(tip[1], 1e-6))         # so many degrees the pin takes it along
        hits = []
        for p in mine:
            lead = [(a_ - p[2] - g) for g in A]       # how far the pin still has to go; it passes at every whole turn
            for i in range(720):
                u, v = lead[i] / 360, lead[i + 1] / 360
                if u == v:
                    continue
                for k in range(math.ceil(min(u, v)), math.floor(max(u, v)) + 1):
                    if v != k or i == 719:
                        speed = abs(v - u) * 360 * 720         # degrees in a round, here
                        hits.append((steps[i] + (k - u) / (v - u) / 720, hold / max(speed, 1e-6), 1 if v < u else -1))
        empty += not mine
        W, sg = [], hits[0][2] if hits else 1
        ring = min(0.02, 0.07 / seconds)
        for j, (t, d, _) in enumerate(sorted(hits)):
            d = min(d, 0.08)
            shape = [(t - d, 0.0), (t, 1.0), (t + d, 0.0)] if q.get("soft") else [(t, 0.0), (t + d, 1.0), (t + d + ring, -0.55), (t + d + 2 * ring, 0.3), (t + d + 3 * ring, -0.14), (t + d + 4 * ring, 0.0)]
            while W and shape[0][0] <= W[-1][0] + 1e-4:       # the next pin comes before it is still
                W.pop()
            W += [(round(a, 5), b) for a, b in shape]
        tables.append([[a, b] for a, b in W if 0 <= a <= 1] or [[0, 0], [1, 0]])
        sh.setdefault("_sg", []).append(sg)
    if far:
        R.err(path + "/pluck", "the pins of '%s' reach %.2f from the drum's middle line, and the pieces of '%s' begin %.2f from it" % (q["by"], far[1], name, far[0]), "Move the row nearer by %.2f, or make the pins that much taller (`tall`): they should overlap by about a third of a pin." % (far[0] - far[1] + 0.05))
        return
    if all(len(t) == 2 and t[0] == [0, 0] for t in tables):
        R.warn(path + "/pluck", "no pin of '%s' ever comes to '%s'" % (q["by"], name), "Each piece is caught by the pins that stand beside it along the drum: let `repeat` go on by the same step as the rows of the pins.")
        sh.pop("_sg", None)
        return
    if empty:
        R.warn(path + "/pluck", "%d of the %d pieces of '%s' have no row of pins beside them" % (empty, len(sh["places"]), name), "Let `repeat` go on by the same step as the rows of the pins, and begin beside the first.")
    # the way it gives: along with the pin
    M, sg = sh["places"][0], next((s for s, t in zip(sh.pop("_sg"), tables) if len(t) > 2), 1)
    tip = min(FR.cloud(dict(sh, places=[M], voids=[]), 1e9, 1), key=lambda p: about(p)[1])
    v = cross(x, tuple(tip[k] - o[k] for k in range(3)))
    turn = abs(q["swing"]) * (1 if sg * dot(cross(line0[1], tuple(tip[k] - line0[0][k] for k in range(3))), v) > 0 else -1)
    sh["plucks"] = {"axis": [round(v_, 6) for v_ in line0[1]], "at": at, "turn": turn, "when": tables}
    R.notes.append("the pins of '%s' %s '%s' %d times in a round" % (q["by"], "lift" if q.get("soft") else "pluck", name, sum(sum(1 for a, b in t if b == 1.0) for t in tables)))


# ---------------- figures and letters on a face ----------------
def _arc(x, y, a, b, t0, t1):
    n = max(2, int(math.ceil(abs(t1 - t0) / 22)))
    return [(x + a * math.cos(math.radians(t0 + (t1 - t0) * i / n)), y + b * math.sin(math.radians(t0 + (t1 - t0) * i / n))) for i in range(n + 1)]


def _strokes():
    """each sign as the lines of a pen, one high on its foot line: {sign: (how wide, [line of points])}"""
    A, bowl = _arc, [(0, 0), (0, 1), (0.28, 1)] + _arc(0.28, 0.74, 0.26, 0.26, 90, -90) + [(0, 0.48)]
    six = [_arc(0.28, 0.3, 0.27, 0.3, 0, 360), _arc(0.5, 0.3, 0.49, 0.7, 180, 95)]
    G = {"0": (0.56, [A(0.28, 0.5, 0.28, 0.5, 0, 360)]), "1": (0.34, [[(0.04, 0.8), (0.27, 1), (0.27, 0)]]), "2": (0.54, [A(0.27, 0.72, 0.26, 0.28, 165, -35) + [(0, 0), (0.54, 0)]]),
         "3": (0.53, [A(0.25, 0.75, 0.24, 0.25, 150, -90), A(0.25, 0.25, 0.28, 0.25, 90, -150)]), "4": (0.58, [[(0.42, 0), (0.42, 1), (0, 0.3), (0.58, 0.3)]]),
         "5": (0.54, [[(0.5, 1), (0.1, 1), (0.06, 0.56)] + A(0.26, 0.32, 0.28, 0.32, 130, -140)]), "6": (0.56, six), "7": (0.54, [[(0, 1), (0.54, 1), (0.18, 0)]]),
         "8": (0.54, [A(0.27, 0.75, 0.22, 0.25, -90, 270), A(0.27, 0.25, 0.27, 0.25, 90, 450)]), "9": (0.56, [[(0.56 - x, 1 - y) for x, y in L] for L in six]),
         "A": (0.64, [[(0, 0), (0.32, 1), (0.64, 0)], [(0.11, 0.34), (0.53, 0.34)]]), "B": (0.56, [[(0, 0), (0, 1), (0.28, 1)] + A(0.28, 0.76, 0.23, 0.24, 90, -90) + [(0, 0.52)], [(0.2, 0.52), (0.3, 0.52)] + A(0.3, 0.26, 0.26, 0.26, 90, -90) + [(0, 0)]]),
         "C": (0.62, [A(0.36, 0.5, 0.36, 0.5, 45, 315)]), "D": (0.62, [[(0, 0), (0, 1), (0.22, 1)] + A(0.22, 0.5, 0.4, 0.5, 90, -90) + [(0, 0)]]), "E": (0.5, [[(0.48, 1), (0, 1), (0, 0), (0.5, 0)], [(0, 0.52), (0.42, 0.52)]]),
         "F": (0.48, [[(0.48, 1), (0, 1), (0, 0)], [(0, 0.52), (0.42, 0.52)]]), "G": (0.72, [A(0.36, 0.5, 0.36, 0.5, 45, 350) + [(0.72, 0.46), (0.42, 0.46)]]), "H": (0.58, [[(0, 0), (0, 1)], [(0.58, 0), (0.58, 1)], [(0, 0.52), (0.58, 0.52)]]),
         "I": (0.0, [[(0, 0), (0, 1)]]), "J": (0.36, [[(0.36, 1), (0.36, 0.25)] + A(0.18, 0.25, 0.18, 0.25, 0, -160)]), "K": (0.56, [[(0, 0), (0, 1)], [(0.52, 1), (0, 0.4)], [(0.17, 0.58), (0.56, 0)]]), "L": (0.46, [[(0, 1), (0, 0), (0.46, 0)]]),
         "M": (0.72, [[(0, 0), (0.04, 1), (0.36, 0.3), (0.68, 1), (0.72, 0)]]), "N": (0.58, [[(0, 0), (0, 1), (0.58, 0), (0.58, 1)]]), "O": (0.76, [A(0.38, 0.5, 0.38, 0.5, 0, 360)]), "P": (0.54, [bowl]),
         "Q": (0.76, [A(0.38, 0.5, 0.38, 0.5, 0, 360), [(0.46, 0.22), (0.76, -0.04)]]), "R": (0.56, [bowl, [(0.24, 0.48), (0.56, 0)]]), "S": (0.54, [A(0.27, 0.75, 0.25, 0.25, 35, 270) + A(0.27, 0.25, 0.27, 0.25, 90, -145)[1:]]),
         "T": (0.6, [[(0, 1), (0.6, 1)], [(0.3, 1), (0.3, 0)]]), "U": (0.56, [[(0, 1), (0, 0.28)] + A(0.28, 0.28, 0.28, 0.28, 180, 360) + [(0.56, 1)]]), "V": (0.6, [[(0, 1), (0.3, 0), (0.6, 1)]]), "W": (0.86, [[(0, 1), (0.21, 0), (0.43, 0.75), (0.65, 0), (0.86, 1)]]),
         "X": (0.56, [[(0, 0), (0.56, 1)], [(0, 1), (0.56, 0)]]), "Y": (0.58, [[(0, 1), (0.29, 0.48), (0.58, 1)], [(0.29, 0.48), (0.29, 0)]]), "Z": (0.54, [[(0, 1), (0.54, 1), (0, 0), (0.54, 0)]]),
         " ": (0.2, []), "-": (0.32, [[(0, 0.48), (0.32, 0.48)]]), "+": (0.44, [[(0, 0.48), (0.44, 0.48)], [(0.22, 0.26), (0.22, 0.7)]]), ".": (0.02, [[(0, 0.01), (0.02, 0.01)]]), ":": (0.02, [[(0, 0.2), (0.02, 0.2)], [(0, 0.68), (0.02, 0.68)]]),
         "/": (0.42, [[(0, 0), (0.42, 1)]]), "%": (0.7, [[(0.1, 0), (0.6, 1)], A(0.14, 0.8, 0.13, 0.17, 0, 360), A(0.56, 0.2, 0.13, 0.17, 0, 360)]), "\u00b0": (0.24, [A(0.12, 0.86, 0.12, 0.13, 0, 360)])}
    dots, tail = lambda m: [[(m + s * 0.12 - 0.01, 1.2), (m + s * 0.12 + 0.01, 1.2)] for s in (-1, 1)], lambda m: [(m, 0), (m, -0.1)] + A(m, -0.18, 0.1, 0.08, 60, -130)
    for sign, base, more in (("\u00c4", "A", dots(0.32)), ("\u00d6", "O", dots(0.38)), ("\u00dc", "U", dots(0.28)), ("\u0130", "I", [[(-0.01, 1.2), (0.01, 1.2)]]), ("\u011e", "G", [A(0.36, 1.26, 0.15, 0.12, 200, 340)]),
                             ("\u00c7", "C", [tail(0.36)]), ("\u015e", "S", [tail(0.27)]), ("\u00c9", "E", [[(0.2, 1.12), (0.32, 1.3)]])):
        G[sign] = (G[base][0], G[base][1] + more)
    return G


SIGNS = _strokes()


def figures(R, path, sh, w, UV, fillet):
    """figures and capital letters as raised lines on a face: one text, or a list of them round a dial, in a row, or round the
    outside of a drum. In the solid's own measures: u to the right as one reads, v up, w out of the face"""
    text, h, thick = sh["text"], sh["size"], sh.get("thick", 0)
    many = [text] if not isinstance(text, list) else text
    T = [str(t) if isinstance(t, (str, int)) and not isinstance(t, bool) else None for t in many]
    if not T or None in T or not any(t.strip() for t in T) or sum(len(t) for t in T) > 120:
        R.err(path + "/text", "text is what stands there, or a list of such texts; 120 signs at most", "\"text\": \"ON\", or for a dial \"text\": [12, 1, 2, 3], \"radius\": 4.")
        return []
    odd = sorted({c for t in T for c in t if c not in SIGNS})
    if odd:
        R.err(path + "/text", "there is no sign for %s" % " ".join("'%s'" % c for c in odd[:8]), "Figures, capital letters and - + . : / % \u00b0 can be drawn: write small letters as capitals.")
        return []
    if not num(h) or h <= 0 or not num(thick) or not 0 <= thick < 0.35 * h:
        R.err(path + "/size", "size is how high a figure is, and `thick` how broad its lines are, less than a third of that", "On a dial of radius 5 figures about 0.9 high look right; `thick` may be left out.")
        return []
    rad, step, rim = sh.get("radius"), sh.get("step"), sh.get("rim", False)
    if rad is not None and not (num(rad) and rad > 0) or rad is not None and step is not None or rim not in (True, False) or rim and rad is None or len(T) > 1 and rad is None and step is None or step is not None and not (isinstance(step, list) and len(step) == 2 and all(num(x) for x in step)):
        R.err(path + "/radius", "several texts stand round a circle (`radius`) or in a row (`step`, [to the right, up] from one to the next)", "A dial: \"text\": [0, 10, 20, 30, 40, 50], \"radius\": 4.5; a ruler: \"text\": [0, 1, 2, 3], \"step\": [2, 0]. \"rim\": true sets them on the outside of a drum of that radius.")
        return []
    ang = sh.get("angle", 360)
    if not (num(ang) and ang or isinstance(ang, list) and len(ang) == 2 and all(num(x) for x in ang) and ang[0] != ang[1]):
        R.err(path + "/angle", "angle is how far round the circle the texts go, or [from, to]; 0 is up, and it counts clockwise as one reads", "A gauge that is open at its foot: \"angle\": [-135, 135]. Left out they go all the way round.")
        return []
    a0, a1 = ang if isinstance(ang, list) else (0.0, ang)
    full, n = abs(a1 - a0) >= 360, len(T)
    turns = [a0 + (a1 - a0) * k / (n if full else max(1, n - 1)) for k in range(n)]
    r, U, V = (thick or 0.13 * h) / 2, *UV
    front = (0.0, 0.0, 1.0) if abs(w[2]) < 0.9 else V
    first = math.atan2(dot(front, V), dot(front, U))      # (round a drum the first one faces the reader)
    out = []
    for k, t in enumerate(T):
        wide = sum(SIGNS[c][0] for c in t) + 0.22 * (len(t) - 1)
        x, a = -wide / 2, math.radians(turns[k]) if rad else 0.0
        for c in t:
            for L in SIGNS[c][1]:
                P = [((x + p[0]) * h, (p[1] - 0.5) * h) for p in L]
                if rim:      # laid round the drum, its longer lines in short pieces
                    P = [P[0]] + [(p[0] + (q[0] - p[0]) * i / m, p[1] + (q[1] - p[1]) * i / m) for p, q in zip(P, P[1:]) for m in [max(1, int(math.ceil(abs(q[0] - p[0]) / (0.15 * rad))))] for i in range(1, m + 1)]
                    P = [(rad * math.cos(first + a + p[0] / rad), rad * math.sin(first + a + p[0] / rad), p[1]) for p in P]
                else:
                    if rad and sh.get("turned"):
                        P = [(p[0] * math.cos(a) + p[1] * math.sin(a), p[1] * math.cos(a) - p[0] * math.sin(a)) for p in P]
                    o = (rad * math.sin(a), rad * math.cos(a)) if rad else (step[0] * k, step[1] * k) if step else (0.0, 0.0)
                    P = [(p[0] + o[0], p[1] + o[1], 0.0) for p in P]
                out.append({"k": "tube", "path": [list(q) for q in fillet(P, 1.5 * r)], "r": r})
            x += SIGNS[c][0] + 0.22
    m = sh.get("marks")
    if m is None:
        return out
    if not isinstance(m, dict) or set(m) - {"every", "off", "size"} or not (isinstance(m.get("every", 1), int) and not isinstance(m.get("every", 1), bool) and 1 <= m.get("every", 1) <= 20) or not num(m.get("off")) or not (num(m.get("size")) and m["size"] > 0) or n < 2:
        R.err(path + "/marks", "marks are the lines of a scale beside a list of texts: {\"every\": 5, \"off\": 0.8, \"size\": 0.5}", "`every`: into how many parts they divide the way from one text to the next; they begin `off` from the middle of the texts, outward on a circle (below 0 inward), upward in a row; `size` is the length of the long ones.")
        return []
    e, off = m.get("every", 1), m["off"]
    for k in range((n if rad and full else n - 1) * e + (0 if rad and full else 1)):
        long, t, sg = m["size"] * (1 if k % e == 0 else 0.6), k / e, 1 if off >= 0 else -1
        if rad:
            a = math.radians(a0 + (a1 - a0) * t / (n if full else n - 1))
        ends = (off, off + sg * long)
        if rim:
            P = [(rad * math.cos(first + a), rad * math.sin(first + a), v) for v in ends]
        elif rad:
            P = [((rad + v) * math.sin(a), (rad + v) * math.cos(a), 0.0) for v in ends]
        else:
            P = [(step[0] * t, step[1] * t + v, 0.0) for v in ends]
        out.append({"k": "tube", "path": [list(q) for q in P], "r": r * (1 if k % e == 0 else 0.75)})
    return out


# ---------------- like pieces strewn about ----------------
def strewn(R, path, q, at, B, way, about):
    """the places of pieces that lie about at no even distance: in a room of this size round the first one"""
    n, room, axis = q.get("scatter"), q.get("in"), q.get("round")
    if not (isinstance(n, int) and not isinstance(n, bool) and 2 <= n <= 400) or set(q) - {"scatter", "in", "round", "seed", "tumbled"} or not (triple(room) and all(v >= 0 for v in room) and any(room)) or "round" in q and way(axis) is None or not isinstance(q.get("seed", 1), int) or q.get("tumbled", True) is not True:
        R.err(path, "pieces strewn about are {\"scatter\": how many, \"in\": [x, y, z]}, the room round `at` in which they lie", "{\"scatter\": 40, \"in\": [10, 0.4, 10], \"round\": \"up\"}: a round pool of them, 10 across. \"tumbled\": true turns each its own way; another \"seed\" strews them otherwise.")
        return None
    rnd, out = random.Random("strewn %s" % q.get("seed", 1)), []
    k_ = max(range(3), key=lambda j: abs(way(axis)[j])) if "round" in q else None
    i_, j_ = [j for j in range(3) if j != k_][:2]

    def one():
        while True:
            p = [rnd.random() - 0.5 for _ in range(3)]
            if k_ is None or p[i_] ** 2 + p[j_] ** 2 <= 0.25:
                return tuple(p[j] * room[j] for j in range(3))
    for _ in range(n):         # of a few places the one that lies furthest from all the others
        got = [one() for _ in range(10 if out else 1)]
        out.append(max(got, key=lambda p: min((math.dist(p, r) for r in out), default=0.0)))
    places = []
    for p in out:
        b = B
        if q.get("tumbled"):
            a = [rnd.gauss(0, 1) for _ in range(3)]
            L = math.sqrt(sum(v * v for v in a)) or 1.0
            t = 360 * rnd.random()
            b = tuple(about(d, tuple(v / L for v in a), t) for d in B)
        places.append((tuple(at[j] + p[j] for j in range(3)), b))
    return places
