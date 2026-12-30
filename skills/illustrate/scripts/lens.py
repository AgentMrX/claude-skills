"""The magnifier's close-ups: a search for the view a person can read, and a gate that measures any view.

For each step the build looks at the step's parts (or the parts the author names) from a few dozen directions,
whole and in section, with what wraps round them hidden or cut, at a distance that makes them fill a fair share of
the circle, and scores each view the way a reader would: how much of the circle the subject fills, how much of it is
unobstructed, whether it is cropped, whether it is seen edge-on, whether there is more than one flat colour, and a
little context. The best view becomes the step's eye, at and show list, with marks placed on it. Any view, chosen
or written by hand, is then measured by the same gate. Standard library only.
"""
import json
import math
import pathlib
import re

import expand as EX
import free as FR
import language as LA
import mech as MX
import moves as MV
import body as BD
import inner as IN
import outline as OL
import solids as SO

HALF = (-100.0, 80.0)           # the lens's half section removes this wedge round the axis (LOOK.lens.half)
CLEAR = OL.CLEAR
LIQ_BODY = {"water": 0.32, "milk": 0.9, "juice": 0.78, "smoothie": 0.84, "soup": 0.88, "oil": 0.6, "petrol": 0.36, "coffee": 0.9, "blood": 0.85, "blood-blue": 0.85, "lava": 0.9, "none": 0.0}
LENS_LIQUID = 0.45              # in the lens a liquid is drawn this much clearer, so what is in it shows
FOV = 30.0
GRID = 32
# the gate (calibrated on the jet example's close-ups, which read well, and on three that do not)
GATE = {"share_min": 0.06, "unob_min": 0.35, "crop_max": 0.92, "ratio_min": 0.12, "lonely_context": 0.02, "flat_depth": 0.05, "flat_parts": 3, "plain_detail": 0.2,
        "slab_caps": 0.55}


def _n(v):
    L = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / L for c in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def role_of(d, mat):
    m = (d.get("materials") or {}).get(mat) if isinstance(mat, str) else None
    return m.get("role") if isinstance(m, dict) else mat


def reader_dir():
    """the direction from the subject toward the reader's eye, in the machine's own frame"""
    a, e = math.radians(OL.P("AZ0")), math.radians(OL.P("EL0"))
    w = (math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a))
    return _n(w) if OL.ORIENT["up"] else _n((-w[1], w[0], w[2]))


def half_of(d, sh):
    """the half section of one shape: brought to the pipe that grows out of a wall, as the page does it"""
    w = list(d.get("_half") or HALF)      # a machine with links is opened along its own flat cut
    for _, q in EX.ports(d):
        if q is sh or (sh.get("type") == "revolve" and q.get("on") == sh.get("name")):
            p = q["phi"]
            if w[0] + 1 < p < w[1] - 1:
                w = [p, w[1]] if p - w[0] < w[1] - p else [w[0], p]
    return w


class Pts:
    """sampled points of the shapes a view may draw, tagged with what they are"""

    def __init__(self, d, items, size, faces=False, most=1800):
        self.pts = []   # (x, y, z, key, kind, spacing) kind: target, context, clear, soft (a liquid in the lens)
        F = OL.Frame(d)
        for pid, sh, kind, half in items:
            sub = {"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}
            n = 0
            role = role_of(d, sh.get("material"))
            if sh.get("type") == "contents":
                body = LIQ_BODY.get(sh.get("liquid", "water"), 0.5) * LENS_LIQUID
                k = ("soft" if kind == "target" else "clear") if body < 0.5 else kind   # a clear liquid hides nothing behind it
                lv = sh["level"] if not isinstance(sh["level"], dict) else max(sh["level"]["from"], sh["level"]["to"])
                for p in OL.sample_parts(sub, size / 24, 28):
                    self.pts.append((p[0], p[1], p[2], sh["name"], k, max(size / 24, 2 * math.pi * math.hypot(p[0], p[2]) / 28)))
                if sh.get("pieces"):   # the loose pieces, as the page draws them (larger in the lens)
                    import random
                    rnd = random.Random(7)
                    for j in range(int(sh["pieces"].get("count", 24)) * 6):
                        s = sh["from"] + (lv - sh["from"]) * rnd.random()
                        r = F.radius({"wall": sh["wall"]}, s) * 0.8 * math.sqrt(rnd.random())
                        a = rnd.random() * 2 * math.pi
                        self.pts.append((r * math.sin(a), s, r * math.cos(a), sh["name"] + "-pieces", kind, size / 40))
                continue
            HW = half_of(d, sh) if half else HALF
            own = sh.get("clip") if sh["type"] in ("body", "hollow", "valve") or sh["type"] == "vessels" and sh.get("on") in BD.KNOWN else None      # (opened along its own cut)
            box = ((d.get("cut") or {}).get("boxes") or {}).get(sh.get("clip")) if sh["type"] in SOFT else None
            if box or sh["type"] in ("units", "inlay") or sh.get("_face"):       # cut by a box of space, or lying on the face of a cut
                self.pts += [q[:3] + (sh["name"] + q[3], kind, q[4]) for q in _soft(d, pid, sh, size, box)]
                continue
            if own and half:
                HW = d["cut"]["layers"][own]
                if sh["type"] == "body":
                    self.pts += [p + (sh["name"] + "#cap", kind, size / 22) for p in BD.face(d, sh, HW, max(size / 22, BD.solid(d, sh).size / 6))]
            flat = d.get("_half") if sh.get("clip") else None      # cut by the flat of the layer, here as in the drawing
            if sh.get("type") == "solid":
                k = "clear" if role in CLEAR and kind != "target" else ("soft" if role in CLEAR else kind)
                self.pts += [(q[0], q[1], q[2], sh["name"] + cap, kind if cap else k, sp) for q, cap, sp in _solid(d, pid, sh, size)]
                continue
            if half and sh.get("type") == "revolve" and isinstance(sh.get("profile"), list):
                for q in _cap_points(sh["profile"], size / 22):
                    for pe in HW:
                        a = math.radians(pe)
                        self.pts.append((q[0] * math.sin(a), q[1], q[0] * math.cos(a), sh["name"] + "#cap", kind if kind != "clear" else "clear", size / 22))
            start, open_ = len(self.pts), False
            for p in dense(d, pid, sh, size):
                if half and HW[0] <= math.degrees(math.atan2(p[0], p[2])) <= HW[1]:
                    continue
                if flat and flat[0] < math.degrees(math.atan2(p[0], p[2])) < flat[1]:
                    if faces:       # what is cut away in front leaves its cut face behind
                        open_ = True
                        a = math.radians((flat[0] + flat[1]) / 2)
                        w = p[0] * math.sin(a) + p[2] * math.cos(a)
                        self.pts.append((p[0] - w * math.sin(a), p[1], p[2] - w * math.cos(a), sh["name"] + "#cap", kind, size / 22))
                    continue
                k = "clear" if role in CLEAR and kind != "target" else ("soft" if role in CLEAR else kind)
                self.pts.append((p[0], p[1], p[2], sh["name"], k, max(size / 30, 2 * math.pi * math.hypot(p[0], p[2]) / 36)))
                n += 1
            if open_ and kind == "target":      # and that face is what the reader has to see of it, not the metal behind
                self.pts[start:] = [p for p in self.pts[start:] if p[3].endswith("#cap")]
        if len(self.pts) > most:
            step = len(self.pts) // most + 1
            self.pts = [p[:5] + (p[5] * math.sqrt(step),) for p in self.pts[::step]]
        self.quick = _Quick([p[:5] + (p[5] * 1.8,) for p in self.pts[::3]])   # a third of the points, for the first look

    def without(self, name):
        """the same points without those of one shape"""
        out = Pts.__new__(Pts)
        out.pts = [p for p in self.pts if p[3].split("#")[0] != name]
        return out


def _cap_points(prof, step):
    """points inside a closed profile [[r, s], ...] (the face a section through the axis shows)"""
    poly = [(float(q[0]), float(q[1])) for q in prof if isinstance(q, list) and len(q) >= 2]
    if len(poly) < 3:
        return []
    r0, r1 = min(q[0] for q in poly), max(q[0] for q in poly)
    s0, s1 = min(q[1] for q in poly), max(q[1] for q in poly)
    out = []
    step = max(step, (r1 - r0) / 40, (s1 - s0) / 40, 1e-3)
    r = r0 + step / 2
    while r < r1:
        s_ = s0 + step / 2
        while s_ < s1:
            inside = False
            for i in range(len(poly)):
                a, b = poly[i], poly[(i + 1) % len(poly)]
                if (a[1] > s_) != (b[1] > s_) and r < a[0] + (s_ - a[1]) * (b[0] - a[0]) / ((b[1] - a[1]) or 1e-9):
                    inside = not inside
            if inside:
                out.append((r, s_))
            s_ += step
        r += step
    return out[:400]


class _Quick:
    def __init__(self, pts):
        self.pts = pts


_DENSE = {}


def dense(d, pid, sh, size):
    """points filling a shape's volume (small solids) or covering its surface (the rest), kept for reuse"""
    key = (id(d), id(sh), round(size, 3), MX.token(sh))
    if key not in _DENSE:
        _DENSE[key] = _dense(d, pid, sh, size)
    return _DENSE[key]


def _solid(d, pid, sh, size):
    """what is left of a solid when its box of space is taken away: [(point, "#cap" for one on the cut face, how far its neighbours are)]"""
    step = 2.0 ** round(math.log2(max(size, 1e-3) / 26))       # (few steps, so that close-ups of about one size share the points)
    key = (id(d), id(sh), "solid", step, MX.token(sh))
    if key not in _DENSE:
        cuts = (d.get("cut") or {}).get("boxes") or {}
        off, gone, pts = cuts.get(sh.get("clip")), cuts.get(sh.get("with")), []
        if not (gone and FR.out_of(sh, gone)):
            lo, hi = zip(*[(min(q[k] for q in c), max(q[k] for q in c)) for c in [[p for g in (sh["pieces"] if sh.get("form") != "figures" else sh["pieces"][:1]) for p in FR.corners(g)]] for k in range(3)])       # (figures: thin lines far apart, no plate)
            sp = max(1.1 * step, max(b - a for a, b in zip(lo, hi)) / 38)
            pts = [(q[:3], "", sp) for q in OL.sample_parts({"walls": None, "parts": [{"id": pid, "shapes": [sh]}]}, step, 36, solid=True) if not (off and SO.taken(q, off))]
            if off:
                pts += [(q, "#cap", 1.1 * step) for q in FR.face(sh, off, step)]
        _DENSE[key] = pts
    return _DENSE[key]


SOFT = ("body", "hollow", "valve", "vessels", "units", "inlay", "tube")


def _soft(d, pid, sh, size, box):
    """what a box of space leaves of a piece of tissue, and what lies on the face it leaves: [(x, y, z, "#cap" for that face, spacing)]"""
    key = (id(d), id(sh), "soft", round(size, 3), MX.token(sh))
    if key not in _DENSE:
        pts = [q[:3] + ("", size / 30) for q in dense(d, pid, sh, size) if not (box and SO.taken(q, box))]
        if sh["type"] == "units":          # as thick as they are drawn: a bunch of bubbles is no row of points
            fat = [(OL.loc(*q[:3]), 0.8 * q[3]) for l in sh.get("lines") or [] for q in l if q[3] > size / 60]
            pts += [tuple(p[k] + w * v[k] for k in range(3)) + ("", max(size / 30, 0.7 * w)) for p, w in fat for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0.7, 0.7, 0), (-0.7, 0.7, 0), (0.7, -0.7, 0), (-0.7, -0.7, 0), (0, 0, 1))]
        if sh["type"] in ("units", "inlay") or sh.get("_face"):      # they stand a hair before the face they lie on
            n = IN.nearest(None, IN.cut_of(BD.KNOWN[sh.get("of") or sh["on"]]), pts[0][:3]).n if pts else (0, 0, 0)
            pts = [tuple(q[k] + n[k] * size / 50 for k in range(3)) + q[3:] for q in pts]
        if box and sh["type"] == "body":
            apart = max(size / 26, min(size / 20, BD.solid(d, sh).size / 8))
            face = [q for q in BD.face(d, sh, box, apart)]
            M = sh["_move"][0].pose(sh["_move"][1]) if sh.get("_move") else None
            pts += [(MV.at(M, q) if M else q) + ("#cap", max(size / 24, apart)) for q in face]      # (a near close-up falls between them, and would look through the face)
        _DENSE[key] = pts
    return _DENSE[key]


def _dense(d, pid, sh, size):
    import random
    sub = {"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}
    t = sh.get("type")
    pts = OL.sample_parts(sub, size / 30, 36, solid=True)
    rnd = random.Random(3)
    if t in ("box", "cylinder", "cone", "sphere", "knob", "spout") and len(pts) >= 4:
        corners = pts[:]
        for _ in range(500):   # convex combinations of the corners fill the solid
            a, b, c = rnd.sample(corners, 3)
            w1, w2 = rnd.random(), rnd.random()
            if w1 + w2 > 1:
                w1, w2 = 1 - w1, 1 - w2
            pts.append(tuple(a[k] * w1 + b[k] * w2 + c[k] * (1 - w1 - w2) for k in range(3)) + (pid,))
    elif t == "plate" and d.get("_boxy"):       # the faces too: a box's floor, lid and walls hide what is behind them
        a, th = math.radians(sh.get("phi", 0)), sh["thickness"] / 2
        sn, cs = math.sin(a), math.cos(a)
        for u, v in _cap_points(sh["outline"], size / 18):
            if any(SO.poly_in(h, u, v) for h in sh.get("holes") or []):
                continue
            for w in (-th, th):
                pts.append((v * sn + w * cs, u, v * cs - w * sn, pid) if sh.get("plane", "side") == "side" else (cs * u + sn * v, sh.get("s", 0) - w, -sn * u + cs * v, pid))
    elif t == "toothed":
        for y in (sh["s"] - sh["thickness"] / 2, sh["s"] + sh["thickness"] / 2):
            for j in range(6):
                r = (sh.get("inner") or 0) + (sh["r"] - (sh.get("inner") or 0)) * j / 5
                for k in range(56):
                    a = 2 * math.pi * k / 56
                    rr = r if j < 5 else r - (0 if (k // 3) % 2 else sh["depth"])
                    pts.append((rr * math.sin(a), y, rr * math.cos(a), pid))
    elif t == "knife":
        dih = sh.get("dihedral") or [0]
        root = sh.get("hub", sh["length"] * 0.12)
        for b in range(int(sh["count"])):
            a0 = 2 * math.pi * b / sh["count"] + math.radians(sh.get("phase", 0))
            dh = math.radians(dih[b % len(dih)])
            for i in range(14):
                f = i / 13
                rr = root + (sh["length"] - root) * f
                for j in range(5):
                    w = (j / 4 - 0.5) * sh["chord"] * (1 - 0.6 * f)
                    x, z = rr * math.cos(dh), w
                    y = sh["at"] + rr * math.sin(dh)
                    pts.append((x * math.cos(a0) + z * math.sin(a0), y, -x * math.sin(a0) + z * math.cos(a0), pid))
    return pts


_INSIDE = {g: {(i, j) for i in range(g) for j in range(g) if ((i + 0.5) / g * 2 - 1) ** 2 + ((j + 0.5) / g * 2 - 1) ** 2 <= 1} for g in (16, GRID)}


def measure(P, E, T, fov=FOV, G=GRID):
    """what a reader sees in the circle for eye E looking at T"""
    f = _n((T[0] - E[0], T[1] - E[1], T[2] - E[2]))
    up = (0.0, 1.0, 0.0) if abs(f[1]) < 0.95 else (1.0, 0.0, 0.0)
    r = _n(_cross(f, up))
    u = _cross(r, f)
    t = math.tan(math.radians(fov) / 2)
    zb, soft, seen = {}, {}, set()
    tgt_total = tgt_out = 0
    fx, fy, fz = f
    rx, ry, rz = r
    ux, uy, uz = u
    ex, ey, ez = E
    h = G / 2
    for (x, y, z, key, kind, sp) in P.pts:
        vx, vy, vz = x - ex, y - ey, z - ez
        zz = vx * fx + vy * fy + vz * fz
        if zz <= 1e-6:
            continue
        inv = 1.0 / (zz * t)
        X = (vx * rx + vy * ry + vz * rz) * inv
        Y = (vx * ux + vy * uy + vz * uz) * inv
        tg = kind == "target" or kind == "soft"
        if X * X + Y * Y > 1:
            if tg:
                tgt_total += 1
                tgt_out += 1
            continue
        if tg:
            tgt_total += 1
        ix, iy = int((X + 1) * h), int((Y + 1) * h)
        k = int(sp * inv * h * 0.6 + 0.5)
        k = 1 if k < 1 else (3 if k > 3 else k)
        for a in range(1 - k, k + 1):
            cx = ix + a
            for b in range(1 - k, k + 1):
                c = (cx, iy + b)
                if tg:
                    seen.add(c)
                if kind == "soft":
                    o = soft.get(c)
                    if o is None or zz < o[0]:
                        soft[c] = (zz, key)
                elif kind != "clear":
                    o = zb.get(c)
                    if o is None or zz < o[0]:
                        zb[c] = (zz, key, kind)
    disc = math.pi * (G / 2) ** 2
    ins = _INSIDE[G]   # count only what the circle shows
    zb = {c: v for c, v in zb.items() if c in ins}; soft = {c: v for c, v in soft.items() if c in ins}; seen = seen & ins
    tcells, keys, depths, through = [], {}, [], {}
    for c in set(zb) | set(soft):
        a = zb.get(c)
        s = soft.get(c)
        if a and (not s or a[0] <= s[0] or a[2] == "target"):
            keys[a[1]] = keys.get(a[1], 0) + 1
            if s and s[0] < a[0]:       # a see-through part of the subject with another part of it behind: both are seen
                through[s[1]] = through.get(s[1], 0) + 1
            if a[2] == "target":
                tcells.append(c); depths.append(a[0])
        elif s:
            keys[s[1]] = keys.get(s[1], 0) + 1
            tcells.append(c); depths.append(s[0])
    vis = len(tcells)
    share = vis / disc
    unob = vis / max(1, len(seen))
    crop = tgt_out / max(1, tgt_total)
    ratio = 0.0
    if vis > 3:
        mx = sum(c[0] for c in tcells) / vis
        my = sum(c[1] for c in tcells) / vis
        sxx = sum((c[0] - mx) ** 2 for c in tcells) / vis
        syy = sum((c[1] - my) ** 2 for c in tcells) / vis
        sxy = sum((c[0] - mx) * (c[1] - my) for c in tcells) / vis
        tr, det = sxx + syy, sxx * syy - sxy * sxy
        l1 = tr / 2 + math.sqrt(max(0.0, tr * tr / 4 - det))
        l2 = tr / 2 - math.sqrt(max(0.0, tr * tr / 4 - det))
        ratio = math.sqrt(max(0.0, l2) / l1) if l1 > 0 else 0.0
    total = sum(keys.values()) or 1
    parts = sum(1 for k, n in keys.items() if n / total >= 0.03)
    dist = math.dist(E, T) or 1
    depth = (statistics_std(depths) / dist) if depths else 0.0
    context = (len(set(zb) | set(soft)) - vis) / disc
    tset = set(tcells)
    zmap = {}
    for c in tcells:
        a = zb.get(c)
        s_ = soft.get(c)
        zmap[c] = (a[1], a[0]) if a and (not s_ or a[0] <= s_[0] or a[2] == "target") else (s_[1], s_[0])
    edges = 0
    for c in tcells:
        for nb in ((c[0] + 1, c[1]), (c[0], c[1] + 1)):
            if nb in zmap:
                if zmap[nb][0] != zmap[c][0] or abs(zmap[nb][1] - zmap[c][1]) > 0.04 * dist:
                    edges += 1
            elif nb not in tset:
                pass
    detail = edges / max(1, vis)
    caps = sum(1 for c in tcells if (zb.get(c) or ("", ""))[1].endswith("#cap")) / max(1, vis)
    occ = {}   # what stands in front of the subject, by shape
    for c in seen:
        a = zb.get(c)
        if a and a[2] == "context":
            occ[a[1]] = occ.get(a[1], 0) + 1
    front = {}         # and what really hides some of it: seen where the subject would be, and nearer
    for c in seen - tset:
        a = zb.get(c)
        if a and a[2] == "context":
            front[a[1]] = front.get(a[1], 0) + 1
    return {"front": front, "keys": keys, "through": through, "caps": caps, "occ": occ, "share": share, "unob": unob, "crop": crop, "ratio": ratio, "parts": parts, "depth": depth, "context": context, "seen": len(seen) / disc, "detail": detail}


def statistics_std(xs):
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs))


STRUCTURED = {"coil", "blades", "knife", "toothed", "array", "lathe"}


def gate_fails(m):
    """the measured reasons a view is not readable (empty when it is). Calibrated: every close-up of the jet example passes;
    the dial, the coupling and the drink of tests/fixtures/blender-t4-built.json fail."""
    g = GATE
    out = []
    if m["seen"] < 0.01:
        return [("outside", "the subject is outside the circle")]
    if m["share"] < g["share_min"]:
        out.append(("small", "the subject covers only %.0f%% of the circle" % (m["share"] * 100)))
    if m["unob"] < g["unob_min"]:
        out.append(("hidden", "only %.0f%% of the subject is unobstructed" % (m["unob"] * 100)))
    if m["crop"] > g["crop_max"]:
        out.append(("crop", "%.0f%% of the subject falls outside the circle" % (m["crop"] * 100)))
    if m["ratio"] < g["ratio_min"]:
        out.append(("edge", "the subject is seen edge-on (%.2f as wide as it is long)" % m["ratio"]))
    if m["parts"] <= 1 and m["context"] < g["lonely_context"] and not (m.get("types") and m["types"] <= STRUCTURED):
        out.append(("lonely", "the circle shows one shape alone, with nothing round it to say what it is"))
    if m.get("caps", 0) > g["slab_caps"]:
        out.append(("slab", "%.0f%% of the subject in the circle is its flat cut face" % (m["caps"] * 100)))
    if m.get("detail", 1) < g["plain_detail"] and m["parts"] <= 2 and not (m.get("types") and m["types"] <= {"coil", "blades"}):
        out.append(("plain", "the circle shows a plain surface, with little drawn in it to read"))
    if m["depth"] < g["flat_depth"] and m["parts"] < g["flat_parts"] and not (m.get("types") and m["types"] <= {"coil", "blades"}):
        out.append(("flat", "the circle shows a flat area of %d shape%s, with no depth to read" % (m["parts"], "" if m["parts"] == 1 else "s")))
    return out


def _band(x, lo, hi, zero_lo, zero_hi):
    if lo <= x <= hi:
        return 1.0
    if x < lo:
        return max(0.0, (x - zero_lo) / (lo - zero_lo))
    return max(0.0, (zero_hi - x) / (zero_hi - hi))


def score(m, share_aim=(0.3, 0.7)):
    """what a reader values: a big subject, unobstructed, not cut off, not edge-on, with depth, detail and a little context"""
    return (3.0 * _band(m["share"], share_aim[0], share_aim[1], 0.04, 0.96) + 2.5 * m["unob"] + 1.0 * (1 - 2 * max(0.0, m["crop"] - 0.5))
            + 1.2 * min(1.0, m["ratio"] / 0.4) + 0.6 * min(m["parts"], 4) / 4 + 0.6 * min(1.0, m["depth"] / 0.1)
            + 0.8 * min(1.0, m["context"] / 0.1) + 0.4 * min(1.0, m.get("detail", 0) / 0.5) - 4.0 * len(gate_fails(m)))


def _shapes(d):
    out = []
    for p in d.get("parts", []):
        for sh in p.get("shapes", []):
            out.append((p["id"], sh))
    return out


_CACHE = {}


def _cached(d, pid, sh, step, solid):
    key = (id(d), sh.get("name"), round(step, 4), solid, MX.token(sh))
    if key not in _CACHE:
        sub = {"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}
        _CACHE[key] = OL.sample_parts(sub, step, 24, solid=solid) if sh.get("type") != "contents" else OL.sample_parts(sub, step, 24)
    return _CACHE[key]


def _extent(d, items, step):
    return [p for pid, sh in items for p in _cached(d, pid, sh, step, True)]


def _extent_old(d, items, step):
    pts = []
    for pid, sh in items:
        if sh.get("type") == "contents":
            sub = {"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}
            pts += OL.sample_parts(sub, step, 24)
        else:
            pts += OL.sample_parts({"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}, step, 24, solid=True)
    return pts


def _bbox(pts):
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    return lo, hi


def _inner_at(X, s):
    """the radius of the hollow inside turned shape X at height s (None where X is not)"""
    if X.get("type") == "revolve":
        prof = X["profile"]
        xs = []
        for i in range(len(prof)):
            a, b = prof[i], prof[(i + 1) % len(prof)]
            if (a[1] - s) * (b[1] - s) <= 0 and a[1] != b[1]:
                xs.append(a[0] + (s - a[1]) * (b[0] - a[0]) / (b[1] - a[1]))
        return min(xs) if len(xs) >= 2 else None
    if X.get("type") == "loft":
        st = X["sections"]
        for k in range(len(st) - 1):
            if st[k]["s"] <= s <= st[k + 1]["s"]:
                t = (s - st[k]["s"]) / max(st[k + 1]["s"] - st[k]["s"], 1e-9)
                return min(st[k]["w"] + (st[k + 1]["w"] - st[k]["w"]) * t, st[k]["h"] + (st[k + 1]["h"] - st[k]["h"]) * t) - X["thickness"]
    return None


def _wraps(d, X, tgt_pts):
    """does turned shape X wrap round most of the subject (a housing, a sleeve, a jar)?"""
    if X.get("type") not in ("revolve", "loft") or X.get("whole") is True and X.get("type") == "revolve" and False:
        return False
    pts = tgt_pts[:: max(1, len(tgt_pts) // 300)]
    inside = 0
    for p in pts:
        r = math.hypot(p[0], p[2])
        ri = _inner_at(X, p[1])
        if ri is not None and r <= ri * 1.02:
            inside += 1
    return inside >= 0.6 * len(pts)


LONG = {"times": 1.7, "free": 0.7}      # from how many times longer than wide a part has an end and a side; how far a view may lean along it (0 from its side, 1 straight along)


def long_axis(pts):
    """the direction a part is longest in, and how many times longer than it is wide the other way (a plate, a disc and a ball are not long)"""
    P = pts[:: max(1, len(pts) // 600)]
    n = len(P)
    if n < 4:
        return (0.0, 1.0, 0.0), 1.0
    c = [sum(p[k] for p in P) / n for k in range(3)]
    C = [[sum((p[i] - c[i]) * (p[j] - c[j]) for p in P) / n for j in range(3)] for i in range(3)]

    def widest(C, v):
        m = 0.0
        for _ in range(60):
            w = [sum(C[i][j] * v[j] for j in range(3)) for i in range(3)]
            m = math.sqrt(sum(x * x for x in w))
            if m < 1e-12:
                return v, 0.0
            v = [x / m for x in w]
        return v, m
    v, l1 = widest(C, [0.6, 1.0, 0.4])
    across = _n(_cross(v, (1.0, 0.0, 0.0) if abs(v[0]) < 0.6 else (0.0, 1.0, 0.0)))       # any two directions across it: one of them finds the wider
    l2 = max(widest([[C[i][j] - l1 * v[i] * v[j] for j in range(3)] for i in range(3)], list(w))[1] for w in (across, _cross(v, across)))
    return tuple(v), math.sqrt(l1 / max(l2, 1e-3 * l1, 1e-12)) if l1 > 0 else 1.0


def end_on(v, axis, times):
    """does this view look along a long part, so that only its end is seen?"""
    return times >= LONG["times"] and abs(_dot(v, axis)) > LONG["free"]


def said_shapes(cap, target):
    """the pieces of the subject that the caption names first, when they are not all of it (the switch of a handle)"""
    head = set(caption_head(cap))
    own = [(pid, sh) for pid, sh in target if sh.get("name") and head & set(words_of(sh["name"]))]
    return own if own and len(own) < len(target) and not any(head & set(words_of(pid)) for pid, _ in target) else target


def through_the_glass(d, target, hints, L, order=()):
    """(see _glass) a very small thing is gone nearer to than others, when it would be a speck in the circle"""
    got = _glass(d, target, hints, L, order)
    if got and any(k in ("small", "tiny") for k, _ in got[2]):
        near = _glass(d, target, hints, L, order, 0.3)
        if near and not near[2]:
            return near
    if got and any(k in ("small", "tiny", "edge", "crop") for k, _ in got[2]):
        near = stretch_of(d, target, hints, L, order)
        if near:
            return near
    return got


def stretch_of(d, target, hints, L, order):
    """a long thin thing (a rod, a cord, a hand of a clock) is a line in a circle that holds all of it: then a stretch of it is
    shown, where the view of it reads best"""
    if len(target) != 1 or target[0][1].get("type") != "solid" or len(target[0][1]["places"]) > 1:
        return None
    sh = FR.now(target[0][1])
    P = FR.cloud(sh, L / 100)
    thick = max(sorted(max(c[k] for c in q) - min(c[k] for c in q) for k in range(3))[1] if g["k"] not in ("tube", "coil") else 2 * (g["r"] + g.get("wire", 0)) for g in sh["pieces"] for q in [FR.corners(g)])
    lo, hi = _bbox(P)
    k = max(range(3), key=lambda i: hi[i] - lo[i])
    if hi[k] - lo[k] < 7 * thick:
        return None
    P.sort(key=lambda q: q[k])
    best = None
    for f in (0.5, 0.1, 0.9, 0.3, 0.7):
        c = P[int(f * (len(P) - 1))]
        got = _glass(d, target, dict(hints, zoom=1.0), L, order, 0.3, (c, 3.2 * thick))
        if got and not got[2] and (best is None or score(got[1], (0.25, 0.75)) > score(best[1], (0.25, 0.75)) + 0.02):
            best = got
    return best


def _glass(d, target, hints, L, order=(), least=1.0, piece=None):
    """a thing cut by boxes of space is open to the reader from in front: the close-up is then the drawing itself, seen larger, from
    where the reader stands or a little beside it, with all that is round the subject in its place. What still stands before the
    subject is left out when that helps. (view, metrics, what fails) of the best one, or None when the subject draws nothing"""
    hide, m = set(hints.get("hide") or []), d.get("_move")
    asked = {n for _, sh in target for n in (sh["name"], sh.get("of"), sh.get("on"), sh.get("over")) if n}
    asked |= {n for _, names in said_in(d, hints.get("caption")).values() for n in names}         # (and all that its caption speaks of)
    asked |= {sh["name"] for _, sh in _shapes(d) if sh.get("name") and (sh.get("of") in asked or sh["type"] == "units" and sh.get("on") in asked)}        # all that the close-up was asked to show stays in it
    first_only = None
    first = [(pid, sh) for pid, sh in target if order and order[0] in (pid, sh.get("name"))]       # what the caption names comes first: a small thing beside a large one is not lost in it
    if first and len(first) < len(target):
        (a0, b0), (a1, b1) = [_bbox(_extent(d, q, L / 60) or [(0, 0, 0)]) for q in (first, target)]
        if max(b1[k] - a1[k] for k in range(3)) > 1.4 * max(b0[k] - a0[k] for k in range(3)):
            target, first_only = first, order[0]
    whole = {sh["name"] for _, sh in target if sh.get("type") == "body"}
    target = target + [(pid, sh) for pid, sh in _shapes(d) if sh.get("type") == "inlay" and sh["of"] in whole and all(sh is not x for _, x in target)]        # the inner tissues are part of the cut face that it shows
    ids = {id(sh) for _, sh in target}
    tp = _extent(d, target, L / 60)
    mine = {pid for pid, _ in target if m and pid in m.mv}
    if mine:        # it goes to and fro: the whole of its way
        there = [MV.at(MV.free_pose(m.mv[pid], v), m.home(pid, q[:3])) for i in range(5) for q in tp for pid in [q[3]] if pid in mine for v in m.way(pid)[i:i + 1]]
        wide = lambda P: max(b - a for a, b in zip(*_bbox(P)))
        if wide([q[:3] for q in tp] + there) < 1.8 * wide(tp):
            tp = [q[:3] for q in tp if q[3] not in mine] + there
        else:       # it goes far beyond its own size: then where it comes to rest, or it would be a speck
            mine = set()
    cut = lambda p, sh: SO.taken(p, off) if (off := ((d.get("cut") or {}).get("boxes") or {}).get(sh.get("clip"))) else False
    left = [q for pid, sh in target for q in _cached(d, pid, sh, L / 60, True) if not cut(q, sh)] if not mine else tp
    tp = [q[:3] for q in left or tp]
    every = len(tp)
    if tp and all(sh.get("mid") for _, sh in target):         # small pieces in number: one of them, with its neighbours
        c, r = BD.loc_of(target[0][1]["mid"]), 3.2 * max(sh.get("size", 0.12 * BD.solid(d, BD.KNOWN[sh["on"]]).size) for _, sh in target)
        tp = [q for q in tp if math.dist(q, c) < r] or tp
    elif tp and all(sh["type"] == "inlay" for _, sh in target):         # and one of many alike pieces of a tissue
        lines = next(x[1] for x in BD.solid(d, BD.KNOWN[target[0][1]["of"]]).inlays if x[0] == target[0][1]["name"])
        if len(lines) >= 4 and len(target) == 1 and not target[0][1].get("_move"):
            tp = [q for q in tp if math.dist(q, lines[len(lines) // 2].mid) < 1.05 * lines[len(lines) // 2].far] or tp
    if tp and piece:        # (middle, how far to each side): that stretch of it
        tp = [q for q in tp if math.dist(q, piece[0]) < piece[1]] or [piece[0]]
    if not tp:
        return None
    lo, hi = _bbox(tp)
    T = tuple((lo[k] + hi[k]) / 2 for k in range(3))
    size = max(max(hi[k] - lo[k] for k in range(3)), 0.03 * least * L, 2 * piece[1] if piece else 0.0)
    up = (0.0, 1.0, 0.0) if OL.ORIENT["up"] else (-1.0, 0.0, 0.0)
    a0, e0 = OL.P("AZ0"), OL.P("EL0")
    items = [(pid, sh, "target" if id(sh) in ids else "clear" if role_of(d, sh.get("material")) in CLEAR else "context", False) for pid, sh in _shapes(d)
             if pid not in hide and sh.get("name") not in hide and sh.get("type") not in ("flame", "spray")]
    names = {sh["name"] for _, sh in target}
    P0, got = Pts(d, items, 1.6 * size, most=9000), []
    zoom = hints.get("zoom", 1.0)
    for i, (da, de) in enumerate(((0, 0), (15, 0), (-15, 0), (0, 14), (25, 8), (-30, 6), (12, 28), (35, 0))):
        a, e = math.radians(a0 + da), math.radians(max(-20, min(60, e0 + de)))
        w = (math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a))
        v = _n(w if up[1] else (-w[1], w[0], w[2]))
        rr = piece[1] if piece else max(math.sqrt(max(0.0, math.dist(p, T) ** 2 - _dot(tuple(p[k] - T[k] for k in range(3)), v) ** 2)) for p in tp[::max(1, len(tp) // 400)])
        for fill in (0.8, 0.6):
            dist = max(rr, 0.05 * least * L) / (math.tan(math.radians(FOV / 2)) * fill * zoom)
            E = tuple(T[k] + v[k] * dist for k in range(3))
            its, P = items, P0
            q = measure(P, E, T)
            if piece:
                q["crop"], q["ratio"] = 0.0, 1.0
            for _ in range(3):      # what stands before it, one piece after the other, as long as more of the subject shows
                over = sorted(((n, k.split("#")[0]) for k, n in q["front"].items() if k.split("#")[0] not in names | asked), reverse=True)
                if q["unob"] >= 0.65 or not over or over[0][0] < 0.02 * math.pi * (GRID / 2) ** 2:
                    break
                less = [it for it in its if it[1]["name"] != over[0][1]]
                P2 = P.without(over[0][1])
                q2 = measure(P2, E, T)
                if piece:
                    q2["crop"], q2["ratio"] = 0.0, 1.0
                if q2["unob"] < q["unob"] + 0.12:
                    break
                its, P, q = less, P2, q2
            if len(tp) < every:         # (the others of its kind may lie outside the circle)
                q["crop"] = 0.0
            got.append((score(q, (0.25, 0.75)) - 0.05 * i - 0.6 * (len(items) - len(its)) - 1.5 * max(0.0, q["crop"] - 0.1), v, E, its, q))
    got.sort(key=lambda x: -x[0])
    first = None
    for _, v, E, its, q in got[:6]:
        view = _view_of(d, "whole", v, E, its, T)
        q["types"] = {sh.get("type") for _, sh in target}
        if q["types"] & {"body", "inlay", "units"}:        # what tissue shows is its cut face
            q["caps"] = 0
        q["left"] = sorted({it[1]["name"] for it in items} - {it[1]["name"] for it in its})
        view["_who"] = [sh["name"] for _, sh in target if sh.get("name") and sh.get("type") != "inlay"]
        f = gate_fails(q)
        if first_only:          # (say what was measured: only what the caption names first)
            f = [(k, t.replace("the subject", "'%s', which the caption names first," % first_only)) for k, t in f]
        first = first or (view, q, f)
        if not f:
            return view, q, f
    return first


def solve(d, target_ids, hints=None, prev=None, ext=None):
    """the best readable close-up of the parts target_ids; returns (lens view, metrics, reasons it is not readable)"""
    hints = hints or {}
    if isinstance(hints.get("section"), bool) and not hints.get("recipe"):       # (the same said another way)
        hints = dict(hints, recipe="section" if hints["section"] else "whole")
    order = list(target_ids) if isinstance(target_ids, (list, tuple)) else sorted(target_ids)
    target_ids = set(order)
    hide = set(hints.get("hide") or [])
    allsh = [(pid, sh) for pid, sh in _shapes(d) if not sh.get("auto") or sh.get("type") in ("toothed", "knob")]
    target = [(pid, sh) for pid, sh in _shapes(d) if (pid in target_ids or sh.get("name") in target_ids) and pid not in hide and sh.get("name") not in hide and not sh.get("auto")]
    named_only = {sh["name"] for pid, sh in target if pid not in target_ids}
    if named_only:   # a named shape alone: its own part's other shapes are its surroundings, not the subject
        target_ids = set(target_ids) - {pid for pid, sh in target}
        tnames = {sh["name"] for _, sh in target}
    if not target:
        return None, None, [("outside", "the step names no shapes to look at")]
    ext = ext or OL.extent(d)
    L = max(ext[1] - ext[0], 2 * ext[2])
    if d.get("_free") and not set(hints) & {"recipe", "from", "_only"}:
        got = through_the_glass(d, target, hints, L, order)
        if got:
            return got
    tp = _extent(d, target, L / 80)
    if not tp:
        return None, None, [("outside", "the subject draws nothing")]
    fp = hints.get("_flowpts")
    if fp:   # the caption's subject is a flow: frame the stretch of it that leaves or passes the part
        near_ = [q for q in fp if min(math.dist(q[:3], t[:3]) for t in tp[:: max(1, len(tp) // 60)]) < 0.5 * max(1e-3, max(_bbox(tp)[1][k] - _bbox(tp)[0][k] for k in range(3)))]
        tp = tp + [q[:3] + ("_flow",) for q in (near_ or fp)]
    band = hints.get("_band")
    if band and len(tp) > 20:
        s_lo, s_hi = min(q[1] for q in tp), max(q[1] for q in tp)
        sub = [q for q in tp if s_lo + band[0] * (s_hi - s_lo) <= q[1] <= s_lo + band[1] * (s_hi - s_lo)]
        if len(sub) > 10:
            tp = sub
    lo, hi = _bbox(tp)
    # a long part named with a compact one (a shaft with its turbine): frame the first-named compact part
    first = _extent(d, [(pid, sh) for pid, sh in target if pid == order[0] or sh.get("name") == order[0]], L / 80)
    if hints.get("_reach"):        # a part that goes to and fro: frame the whole of its way
        tp = tp + hints["_reach"]
        lo, hi = _bbox(tp)
    elif first and len(target_ids) > 1:
        flo, fhi = _bbox(first)
        if max(hi[k] - lo[k] for k in range(3)) > 1.8 * max(fhi[k] - flo[k] for k in range(3)) and max(hi[k] - lo[k] for k in range(3)) > 0.25 * L:
            tp, lo, hi = first, flo, fhi
    T = tuple((lo[k] + hi[k]) / 2 for k in range(3))
    size = max(hi[k] - lo[k] for k in range(3)) or 1e-3
    roles = {sh.get("name"): role_of(d, sh.get("material")) for _, sh in allsh}
    wraps = [(pid, sh) for pid, sh in allsh if pid not in target_ids and id(sh) not in {id(x) for _, x in target} and _wraps(d, sh, tp)]
    wrap_names = {sh["name"] for _, sh in wraps}
    # neighbours that place the subject: shapes with points near it
    near = []
    tset = {id(sh) for _, sh in target}
    for pid, sh in allsh:
        if pid in target_ids or id(sh) in tset or sh["name"] in wrap_names or sh["name"] in hide or pid in hide or sh.get("type") in ("flame", "spray"):
            continue
        pts = _cached(d, pid, sh, L / 50, True)
        if not pts:
            continue
        dmin = min(max(abs(p[0] - T[0]) - (hi[0] - lo[0]) / 2, abs(p[1] - T[1]) - (hi[1] - lo[1]) / 2, abs(p[2] - T[2]) - (hi[2] - lo[2]) / 2) for p in pts)
        if dmin < 0.6 * size:
            near.append((dmin, pid, sh))
    near.sort(key=lambda x: x[0])
    near = [(pid, sh) for _, pid, sh in near[:10]]
    off_axis = math.hypot(T[0], T[2]) > 0.35 * max(math.hypot(p[0], p[2]) for p in tp)
    R0 = reader_dir()
    up_axis = (0.0, 1.0, 0.0)
    recipe = hints.get("recipe")
    modes = ["whole"]
    clear_wraps = all(roles.get(sh["name"]) in CLEAR for _, sh in wraps) if wraps else True
    if (wraps and not clear_wraps) or recipe in ("section", "inside") or any(sh.get("type") == "revolve" and not sh.get("whole") for _, sh in target):
        modes.append("section")
    # a housing that is itself the subject (a motor's case round its windings, a casing round a wheel) is shown cut
    # open: its job is what it holds
    shells = []
    for pid, X in target:
        if X.get("type") not in ("revolve", "loft") or X.get("whole"):
            continue
        held = [q for p2, sh2 in allsh if sh2 is not X and (p2 not in target_ids or sh2.get("type") != "revolve")
                for q in _cached(d, p2, sh2, L / 50, True)[:200] if q[3] != "_"]
        others = [q for p2, sh2 in allsh if sh2 is not X and math.hypot(T[0], T[2]) < size for q in _cached(d, p2, sh2, L / 50, True)[:60]]
        inside = sum(1 for q in others if (lambda ri: ri is not None and math.hypot(q[0], q[2]) <= ri * 1.02)(_inner_at(X, q[1])))
        if inside >= 40:
            shells.append(X["name"])
    if shells and recipe not in ("whole", "rotor"):
        modes = ["section"]
    if sum(1 for _, sh in target if sh.get("type") == "blades") == 1 and not shells:
        modes = ["whole"]   # one row of blades reads whole, its duct or cowl left out; several rows read best cut open
    if recipe == "whole" or recipe == "rotor":
        modes = ["whole"]
    elif recipe in ("section", "inside"):
        modes = ["section"]
    # viewing directions: round the axis from the reader's side, tilted along it, and (off the axis) out of the body
    dirs = []
    phR = math.degrees(math.atan2(R0[0], R0[2]))
    for dphi in (-60, -30, 0, 30, 60):
        for ax in (-0.65, -0.35, 0.0, 0.35, 0.65):
            a = math.radians(phR + dphi)
            k = math.sqrt(max(0.0, 1 - ax * ax))
            dirs.append(_n((k * math.sin(a), ax, k * math.cos(a))))
    if off_axis:
        out = _n((T[0], 0.0, T[2]))
        for w in (0.0, 0.5, 1.0):
            for ax in (-0.3, 0.0, 0.3):
                dirs.append(_n((out[0] + w * R0[0], ax + w * R0[1], out[2] + w * R0[2])))
    frm = hints.get("from")
    if OL.ORIENT["face"] and not frm and any(sh.get("open") for _, sh in target):       # blades that face the reader do so close up too
        dirs = [v for v in dirs if v[1] * R0[1] > 0.1] or dirs
    if frm in ("front", "back", "front-quarter", "back-quarter", "above", "below"):
        sign = -1 if frm in ("front", "front-quarter", "below") else 1
        want = 0.85 if frm in ("front", "back", "above", "below") else 0.55
        dirs = [v for v in dirs if v[1] * sign > 0 and abs(v[1]) >= want - 0.35] or dirs
    zoom = hints.get("zoom", 1.0)
    rows = any(sh.get("type") in ("blades", "array") or sh.get("type") == "coil" and not sh.get("squeeze") for _, sh in target)      # (a spring is one small thing, not a row)
    single = len(target) <= 2 and all(sh.get("type") in ("knob", "spout", "toothed", "box", "cylinder", "cone", "sphere") for _, sh in target)
    tiny = size < 0.07 * L   # a small part is shown with what it sits on, so its place reads
    fills = (0.95, 1.7) if rows else (((0.28,) if tiny else (0.45,)) if single else (0.95,))   # a small single piece is shown on the body it sits on
    faces = []
    for pid, sh in target:
        if sh.get("type") in ("toothed", "knife", "blades", "coil"):
            faces.append((0.0, 1.0, 0.0))
        elif sh.get("type") in ("knob", "spout") and isinstance(sh.get("at"), list) and len(sh["at"]) == 3:
            a = math.radians(sh["at"][2])
            faces.append((math.sin(a), 0.0, math.cos(a)) if sh.get("axis", "radial") == "radial" else (0.0, 1.0, 0.0))
    axis, times = long_axis(_extent(d, said_shapes(hints.get("caption"), target), L / 80) if said_shapes(hints.get("caption"), target) is not target else tp)
    aim = (min(0.6, 0.3 * zoom), min(0.85, 0.7 * zoom))
    liquid = any(sh.get("type") == "contents" for _, sh in target)
    cands = []

    def full(m, v, fill):
        sc = score(m, aim) + (1.0 * max(0.0, min(m["crop"], 0.8)) if rows and fill > 1 and m["unob"] > 0.7 else -3.0 * max(0.0, m["crop"] - 0.7))
        if prev is not None:
            sc += 0.3 * max(0.0, _dot(v, prev))
        sc += 0.15 * max(0.0, _dot(v, R0))   # a view close to the reader's own reads most naturally
        if faces:   # its characteristic face, not its edge
            sc += 0.9 * max(abs(_dot(v, fn)) if fn[1] else max(0.0, _dot(v, fn)) for fn in faces)
        if liquid:   # a liquid is read from the side, where it rises and bubbles
            sc += 1.2 * (1 - abs(v[1]))
        return sc
    for mode in modes:
        items = [(pid, sh, "target", mode == "section" and (sh.get("type") == "port" or sh.get("type") == "revolve" and not sh.get("whole"))) for pid, sh in target]
        if shells and mode == "section":   # what the housing holds comes into view with it
            held_parts = {p2 for p2, sh2 in allsh if p2 not in target_ids and any(
                (lambda ri: ri is not None and math.hypot(q[0], q[2]) <= ri)(_inner_at(X, q[1]))
                for X in [sh for _, sh in target if sh["name"] in shells] for q in _cached(d, p2, sh2, L / 50, True)[:40])}
            items += [(p2, sh2, "context", False) for p2, sh2 in allsh if p2 in held_parts and sh2["name"] not in shells and (p2, sh2) not in near and sh2.get("type") not in ("flame", "spray")]
        items += [(pid, sh, "context", False) for pid, sh in near]
        if mode == "section":
            items += [(pid, sh, "context", sh.get("type") == "revolve") for pid, sh in wraps]
        else:
            items += [(pid, sh, "clear", False) for pid, sh in wraps if roles.get(sh["name"]) in CLEAR]
        if mode == "section":   # rows of blades are clipped to the cut on the page too
            items = [(pid, sh, kind, half or sh.get("type") in ("blades", "port")) for pid, sh, kind, half in items]
        P = Pts(d, items, size)
        # where to aim: the subject's middle, and (cut open) the two ends of the cut face, where the book's cutaways
        # show a row of blades or a wall in profile
        aims = [(T, tp)]
        if mode == "section" and not off_axis:
            rs = sorted(math.hypot(q[0], q[2]) for q in tp)
            rm = rs[len(rs) // 2]
            for pe in d.get("_half") or HALF:
                a = math.radians(pe)
                ex = (rm * math.sin(a), T[1], rm * math.cos(a))
                near_cut = [q for q in tp if abs(((math.degrees(math.atan2(q[0], q[2])) - pe + 180) % 360) - 180) < 35]
                if len(near_cut) >= 8:
                    aims.append((ex, near_cut))
        for v in dirs:
            ph = math.degrees(math.atan2(v[0], v[2]))
            if mode == "section" and not ((d.get("_half") or HALF)[0] + 20 <= ph <= (d.get("_half") or HALF)[1] - 20):
                continue
            for Ta, pts_a in aims:
                # how far: the subject (or its cut end) spans most of the circle
                rr = max(math.sqrt(max(0.0, math.dist(p[:3], Ta) ** 2 - _dot((p[0] - Ta[0], p[1] - Ta[1], p[2] - Ta[2]), v) ** 2)) for p in pts_a[::max(1, len(pts_a) // 400)])
                if Ta is not T:
                    rr = min(rr, 0.55 * size)
                for fill in fills:   # the subject spans most of the circle (a row of blades may run out of it)
                    dist = max(max(rr, 0.05 * size) / (math.tan(math.radians(FOV / 2)) * fill * zoom), 0.12 * L / max(zoom, 1.0))   # never nose-to-nose with a small part
                    E = (Ta[0] + v[0] * dist, Ta[1] + v[1] * dist, Ta[2] + v[2] * dist)
                    m = measure(P.quick, E, Ta, FOV, 16)   # a quick look first; the best are measured finely below
                    sc = full(m, v, fill)
                    cands.append((sc, mode, v, E, m, items, Ta, fill, P))
    # the best few, with what stands in front of the subject left out, as the book's cutaways do
    sibling = {sh2["name"] for p2, sh2 in allsh if p2 in {pid for pid, _ in target} | set(hints.get("_only") or [])}   # the subject's own part stays whole
    said = set(re.findall(r"[a-z]+", str(hints.get("caption") or "").lower()))       # and so does a moving piece that the caption names
    sibling |= {sh2["name"] for p2, sh2 in allsh if sh2.get("_move") and said & (set(re.findall(r"[a-z]+", re.sub(r"([A-Z])", r" \1", sh2["name"]).lower())) | {p2.lower()})}

    def cleared(sc, v, E, m, items, Ta, fill, score_of, grid=GRID):
        """the same view with what stands in front of the subject left out, as long as that makes it better"""
        for _ in range(2):
            drop = {k for k, n in (m.get("occ") or {}).items() if n >= 0.02 * math.pi * (grid / 2) ** 2 and k.split("#")[0] not in sibling}
            if not drop:
                break
            items2 = [it for it in items if it[2] == "target" or it[1].get("name") not in drop]
            P2 = Pts(d, items2, size)
            m2 = measure(P2.quick, E, Ta, FOV, grid) if grid != GRID else measure(P2, E, Ta)
            sc2 = score_of(m2, v, fill)
            if sc2 <= sc:
                break
            sc, m, items = sc2, m2, items2
        return sc, m, items

    def readable(top, best):
        """the first of these views that passes the gate: (view, metrics, what fails, its direction)"""
        first_view = None
        for sc, mode, v, E, m, items, T, fill in [best] + [c for c in top[:10] if c is not best]:
            view = _view_of(d, mode, v, E, items, T)
            m = measure_view(d, view, set(order))
            f = gate_fails(m)
            if first_view is None:
                first_view = (view, m, f, v)
            if not f:
                return view, m, f, v
        return first_view
    cands.sort(key=lambda x: -x[0])
    top = []
    for sc, mode, v, E, m, items, Ta, fill, P in cands[:12]:
        m = measure(P, E, Ta)
        top.append((full(m, v, fill), mode, v, E, m, items, Ta, fill))
    top.sort(key=lambda x: -x[0])
    best = top[0]
    for sc, mode, v, E, m, items, Ta, fill in top[:4]:
        sc, m, items = cleared(sc, v, E, m, items, Ta, fill, full)
        if sc > best[0]:
            best = (sc, mode, v, E, m, items, Ta, fill)
    got = readable(top, best)
    if frm in (None, "side") and end_on(got[3], axis, times):        # the best view looks along a long part, and end-on a lever is a square: is there a readable one from its side?
        up = (0.0, 1.0, 0.0) if OL.ORIENT["up"] else (-1.0, 0.0, 0.0)

        def beside(m, v, fill):     # from where a reader stands: not from underneath, and not far from the big drawing's own view
            return full(m, v, fill) + 0.5 * _dot(v, R0) - 2.0 * max(0.0, -_dot(v, up) - 0.05)
        sides = []
        for sc, mode, v, E, m, items, Ta, fill, P in cands:
            if not end_on(v, axis, times):      # all of them with the way cleared first: from the side a case may hide everything
                sc, m, items = cleared(beside(m, v, fill), v, E, m, items, Ta, fill, beside, 16)
                sides.append((sc, mode, v, E, m, items, Ta, fill))
        sides.sort(key=lambda x: -x[0])
        fine = []
        for sc, mode, v, E, m, items, Ta, fill in sides[:12]:
            m = measure(Pts(d, items, size), E, Ta)
            sc, m, items = cleared(beside(m, v, fill), v, E, m, items, Ta, fill, beside)
            fine.append((sc, mode, v, E, m, items, Ta, fill))
        fine.sort(key=lambda x: -x[0])
        side = readable(fine, fine[0]) if fine else None
        if side and not side[2]:
            side[0]["chain"] = got[0]["dir"]        # the next step's view leans toward the one it always leaned toward
            got = side
    if not got[2] and "_only" not in hints:
        better = unhidden(d, got[0], order, hints, prev, ext)
        if better and better[1]:
            better[0].setdefault("chain", got[0].get("chain", got[0]["dir"]))
            got = better
        elif better:
            got[0]["behind"] = better[0]["behind"]
    return (tidied(d, got[0], got[1], set(order), set(hints.get("_zone") or []), bool(wraps)) if not got[2] else got[:2]) + (got[2],)


HIDDEN = {"seen": 0.6, "enough": 0.8}      # when less than this of what the caption names is free of the subject's other parts, look from elsewhere; how much has to be free there


def unhidden(d, view, order, hints, prev, ext):
    """what the caption names may stand behind another part of the same subject (a crank behind the post of its frame). Then
    the best view of the named parts from elsewhere, with the other part still there: whole, or cut open as the big drawing
    cuts it. (view, metrics, []), None when nothing is hidden, or the old view with "behind" when nothing helps"""
    head = set(caption_head(hints.get("caption")))
    named = [x for x in order if head & vocab(d, {x}, None)]
    if not named or len(named) == len(order):
        return None
    own = {sh.get("name"): (pid, sh) for pid, sh in _shapes(d)}

    def seen(v):
        """(how much of the named parts has no other part of the subject in front of it, the pieces that stand there)"""
        E, T = (OL.loc(*OL.Frame(d).point(v[k])) for k in ("eye", "at"))
        f = _n(tuple(T[k] - E[k] for k in range(3)))
        side = _n(_cross(f, (0.0, 1.0, 0.0) if abs(f[1]) < 0.9 else (1.0, 0.0, 0.0)))
        top, t, far, G = _cross(side, f), math.tan(math.radians(v["fov"]) / 2), math.dist(E, T), 48
        use = [(x, own[x["use"]]) for x in v["show"] if x["use"] in own and (own[x["use"]][0] in order or x["use"] in order)]
        mine = [q for q in use if q[1][0] in named or q[0]["use"] in named]
        if not mine:
            return 0.0, {}
        lo, hi = _bbox([p for x, (pid, sh) in mine for p in _cached(d, pid, sh, far * t / 12, True)] or [T])
        size = max(hi[k] - lo[k] for k in range(3)) or 1e-3

        def spots(items, kind):
            wide = {sh["name"]: 2 * math.pi * sh["radius"] / 12 for _, (_, sh) in items if sh.get("type") == "tube"}      # a tube is sampled in 12 directions: each point stands for its share of the wall
            for p in Pts(d, [(pid, sh, kind, bool(x.get("section") or x.get("clip"))) for x, (pid, sh) in items], size, True).pts:
                q = tuple(p[k] - E[k] for k in range(3))
                z = _dot(q, f)
                if z > 1e-6:
                    a, b = _dot(q, side) / (z * t), _dot(q, top) / (z * t)
                    if a * a + b * b <= 1:
                        yield int((a + 1) * G / 2), int((b + 1) * G / 2), z, p[3].split("#")[0], min(6, int(max(p[5], wide.get(p[3], 0.0)) / (z * t) * G / 4 + 0.5))

        def held(pid, sh):      # what a part holds within itself does not hide it: the core of a coil, a shaft in its motor
            b = _bbox(_cached(d, pid, sh, far * t / 12, True) or [T])
            return all(lo[k] - 0.02 * size <= b[0][k] and b[1][k] <= hi[k] + 0.02 * size for k in range(3))
        front = {}
        for a, b, z, n, r in spots([q for q in use if q not in mine and not held(*q[1])], "context"):
            for c in ((a + x, b + y) for x in range(-r, r + 1) for y in range(-r, r + 1)):
                if c not in front or z < front[c][0]:
                    front[c] = (z, n)
        all_, over = 0, {}
        for a, b, z, n, r in spots(mine, "target"):
            all_ += 1
            g = front.get((a, b))
            if g and g[0] < z - 0.02 * far:       # clearly in front, not beside it in the same plane
                over[g[1]] = over.get(g[1], 0) + 1
        return 1 - sum(over.values()) / max(1, all_), over
    was, over = seen(view)
    if was >= HIDDEN["seen"] or not over:
        return None
    others = [x for x in order if x not in named]
    found, _, fails = solve(d, named, dict(hints, _only=others), prev, ext)
    if found and not fails:
        have = {x["use"] for x in found["show"]}
        full = dict(found, show=found["show"] + [x for x in view["show"] if x["use"] in own and (own[x["use"]][0] in others or x["use"] in others) and x["use"] not in have])
        m = measure_view(d, full, set(order))
        if seen(full)[0] >= max(HIDDEN["enough"], was + 0.15) and not gate_fails(m):
            return full, m, []
    worst = max(over, key=over.get)
    return dict(view, behind=(own[worst][0], worst, was, named)), None, []        # nothing helps: the build says so


def standing_before(d, step, L, behind, said, prev, ext):
    """the warning (fact, fix) when a piece of the subject's own hides what the caption names from every side. What is written as a way
    out has been tried"""
    pid, shape, free, named = behind
    look, ways = list(L.get("look") or []), []
    for less in (dict(L, look=named), dict(L, hide=list(L.get("hide") or []) + [shape])):
        if proven(d, step, less["look"], less, prev, ext):
            ways.append("\"hide\": %s" % json.dumps(less["hide"]) if less.get("hide") != L.get("hide") else "\"look\": %s" % json.dumps(named))
            break
    fact = "in the close-up of step %d the %s stands in front of what the caption names, with '%s': only %.0f%% of that is free, from every side" % (said[0], said[1], shape, free * 100)
    if ways:
        return fact, "Write %s in this step's lens: what stands in front is then left out (the build tried it: it then reads). Or let the cut open '%s' (a turned shape with a \"layer\", not \"whole\")." % (ways[0], shape)
    return fact, "Let the cut open '%s' wider there (a turned shape with a \"layer\", not \"whole\"), or caption what the circle shows and tell of the other in the step's own words: without '%s', or looking at %s alone, the close-up does not read either." % (shape, shape, " and ".join("'%s'" % n for n in named))


ROUND = {"shows": 0.025, "context": 0.08, "stump": 0.7, "apart": 1.5}   # what stands round a subject: from what share of the circle a stray piece bothers; how much context has to stay; a piece that shows less of itself than this is a stump; the gap to the eye, in cells of the measuring grid


def tidied(d, view, m, ids, zone, enclosed):
    """the same view without the strangers that say nothing: pieces that hang in the air because what holds them is not shown,
    and, where the subject brings its own surroundings (a piston in its cylinder), the stumps of what else stands there. Pieces
    of the step stay, and so does enough round the subject to tell where it is. enclosed: something else is built round the
    whole subject, so that no part of it is the place itself (a motor in a duct)"""
    touch = d.get("_touch")
    own = {sh.get("name"): (pid, sh) for pid, sh in _shapes(d)}
    shown = [x["use"] for x in view["show"] if x["use"] in own]
    if not touch or not shown:
        return view, m
    ext, F = OL.extent(d), OL.Frame(d)
    L = max(ext[1] - ext[0], 2 * ext[2])
    subject = {n for n in shown if own[n][0] in ids or n in ids}
    step = {n for n in shown if own[n][0] in zone}
    solid = {n for n in shown if own[n][1].get("type") not in ("contents", "charge", "pool", "flame", "spray", "spark")}
    clear = {n for n in shown if n not in subject and role_of(d, own[n][1].get("material")) in CLEAR}
    pts = {n: _cached(d, own[n][0], own[n][1], L / 80, True) for n in shown}
    disc = math.pi * (GRID / 2) ** 2
    share = lambda m, names: sum(c for k, c in m["keys"].items() if k.split("#")[0] in names) / disc

    def without(gone):
        v = dict(view, show=[x for x in view["show"] if x["use"] not in gone])
        return v, measure_view(d, v, ids)
    E, T = (OL.loc(*F.point(view[k])) for k in ("eye", "at"))
    f = _n(tuple(T[k] - E[k] for k in range(3)))
    side = _n(_cross(f, (0.0, 1.0, 0.0) if abs(f[1]) < 0.9 else (1.0, 0.0, 0.0)))
    top, t = _cross(side, f), math.tan(math.radians(view["fov"]) / 2)

    def flat(n, E=E):
        """where the points of a piece fall on the circle, 1 being its rim; None behind the eye"""
        out = []
        for p in pts[n]:
            q = tuple(p[k] - E[k] for k in range(3))
            z = _dot(q, f)
            out.append((_dot(q, side) / (z * t), _dot(q, top) / (z * t)) if z > 1e-6 else None)
        return out
    spots = {n: flat(n) for n in shown}
    cells = {n: {(int((q[0] + 1) * GRID / 2), int((q[1] + 1) * GRID / 2)) for q in spots[n] if q and q[0] ** 2 + q[1] ** 2 <= 1} for n in shown}
    inside = lambda spots: sum(1 for q in spots if q and q[0] ** 2 + q[1] ** 2 <= 1) / max(1, len(spots))
    gone = set()
    # hanging in the air: held by nothing that is shown, and standing apart to the eye as well
    by_id = {id(own[n][1]): n for n in shown}
    held, todo = set(), list(subject | step)
    while todo:
        n = todo.pop()
        if n not in held:
            held.add(n)
            todo += [by_id[i] for i in touch.get(id(own[n][1]), ()) if i in by_id]
    loose, joined = {n for n in solid - held - clear if share(m, {n}) > 0}, True
    base = set().union(*(cells[n] for n in held | clear)) if held else set()
    while joined:           # what stands against something that is held reads as part of the place
        joined = {n for n in loose if any((x + a, y + b) in base for x, y in cells[n] for a in range(-2, 3) for b in range(-2, 3) if a * a + b * b <= ROUND["apart"] ** 2)}
        loose -= joined
        base |= set().union(*(cells[n] for n in joined)) if joined else set()
    if share(m, loose) >= ROUND["shows"]:
        for n in sorted(loose, key=lambda n: (share(m, {n}), n)):
            v2, m2 = without(gone | {n})
            if not gate_fails(m2) and (m2["context"] >= ROUND["context"] or clear):
                gone.add(n)
    if gone:
        view, m = without(gone)
    # stumps beside a subject that has its surroundings with it: one of its parts is built round the body of another
    size = lambda b: math.prod(max(b[1][k] - b[0][k], 1e-3) for k in range(3))
    bodies = {}
    for n in sorted(subject & solid):
        if pts[n] and (own[n][0] not in bodies or size(_bbox(pts[n])) > size(_bbox(pts[bodies[own[n][0]]]))):
            bodies[own[n][0]] = n
    if enclosed or not any(own[n][0] != pid and _wraps(d, own[n][1], pts[b]) for pid, b in bodies.items() for n in subject & solid):
        return view, m
    others = solid - subject - step - clear - gone
    if share(m, {n for n in others if inside(spots[n]) < ROUND["stump"]}) < ROUND["shows"]:
        return view, m
    # no stranger is needed then: they all go, and the view moves sideways (the same direction and size) until pieces of the step
    # stand beside the subject instead
    q = [x for n in (subject | step) & solid for x in spots[n] if x and abs(x[0]) < 1.6 and abs(x[1]) < 1.6]
    mid = [(min(x[k] for x in q) + max(x[k] for x in q)) / 2 for k in (0, 1)] if q else [0.0, 0.0]
    far, best = math.dist(E, T) * t, None
    for part in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        go = tuple(far * part * (mid[0] * side[k] + mid[1] * top[k]) for k in range(3))
        v2 = dict(view, eye=_polar(tuple(E[k] + go[k] for k in range(3))), at=_polar(tuple(T[k] + go[k] for k in range(3))), show=[x for x in view["show"] if x["use"] not in others])
        m2 = measure_view(d, v2, ids)
        worth = score(m2) - 3.0 * max(0.0, m2["crop"] - 0.7) + 8.0 * min(m2["context"], 0.25)
        if not gate_fails(m2) and m2["context"] >= ROUND["context"] and (best is None or worth > best[0]):
            best = (worth, v2, m2)
    return best[1:] if best else (view, m)       # nothing round it but strangers: then they stay


def _polar(q):
    return [round(math.hypot(q[0], q[2]), 4), round(q[1], 4), round(math.degrees(math.atan2(q[0], q[2])), 3)]


def _view_of(d, mode, v, E, items, T):
    show = []
    for pid, sh, kind, half in items:
        if kind == "clear" or kind in ("target", "context"):
            it = {"use": sh["name"]}
            if half:
                it["section"] = True
            if mode == "section" and sh.get("type") == "blades":
                it["clip"] = True
            if it not in show:
                show.append(it)
    return {"eye": _polar(E), "at": _polar(T), "fov": FOV, "spot": _polar(T), "show": show, "dir": list(v), "mode": mode}


def shown_run(d, view, path):
    """(the points of a flow's line, the longest stretch of it that the circle shows)"""
    path = [q for q in path if isinstance(q, list) and len(q) == 3 and all(isinstance(x, (int, float)) for x in q)]
    dense = []
    for a, b in zip(path, path[1:]):
        for j in range(4):
            if d.get("_free"):      # (between two places in space the way is straight, also where it passes the axis)
                p, q = OL.loc(*a), OL.loc(*b)
                dense.append(_polar(tuple(p[i] + (q[i] - p[i]) * j / 4 for i in range(3))) if j else a)
            else:
                dense.append([round(a[i] + (b[i] - a[i]) * j / 4, 3) for i in range(3)])
    best, run = [], []
    for q in dense + path[-1:]:
        run = run + [q] if in_circle(d, view, [q]) else []
        if len(run) > len(best):
            best = run
    return path, best


def auto_marks(d, view, target_ids, step):
    """marks placed on the subject from the chosen view: a turn arrow round a rotor, a swirl in a liquid, the flow"""
    E = OL.loc(*view["eye"])
    phe = math.degrees(math.atan2(E[0], E[2]))
    state = step_state(d, step)
    shapes = subject_shapes(d, target_ids)
    marks = fluid_marks(d, view, shapes, state)   # a liquid at this moment: loops, bubbles, steam
    marks += move_marks(d, view, {pid for pid, _ in shapes} | set(step.get("zone") or []), step)   # a part that snaps or flips
    F = OL.Frame(d)
    for p in d.get("parts", []):
        if p["id"] not in target_ids:
            continue
        for sh in p["shapes"]:
            if sh.get("spool") and not sh.get("_mech") and sh.get("type") in ("blades", "knife", "toothed", "lathe") and not marks:
                pts = OL.sample_parts({"walls": d.get("walls"), "parts": [{"id": p["id"], "shapes": [sh]}]}, 0.2, 24, solid=True)
                if pts:
                    rmax = max(math.hypot(q[0], q[2]) for q in pts)
                    sc = sum(q[1] for q in pts) / len(pts)
                    way = d["spools"][sh["spool"]].get("dir", 1)      # 1 turns toward growing phi: the arrow runs from `from` to `to` as the spool turns
                    marks.append({"type": "turn", "r": round(rmax * 1.12, 3), "s": round(sc, 3), "from": round(phe - 50 * way, 1), "to": round(phe + 70 * way, 1), "spool": sh["spool"]})
    flows = {f.get("id"): f for f in d.get("flows") or []}
    tp = []
    for p in d.get("parts", []):
        mine = p["shapes"] if p["id"] in target_ids else [sh for sh in p["shapes"] if sh.get("name") in target_ids]
        if mine:
            tp += OL.sample_parts({"walls": d.get("walls"), "parts": [dict(p, shapes=mine)]}, 0.5, 12)
    if tp:
        s0, s1 = min(q[1] for q in tp), max(q[1] for q in tp)
        lines = {z.get("flow"): shown_run(d, view, flows[z["flow"]]["path"]) for z in step.get("flows") or [] if "path" in flows.get(z.get("flow"), {})}
        crossing = [k for k, (_, r) in lines.items() if len(r) >= 3]
        for z in step.get("flows") or []:
            f = flows.get(z.get("flow"))
            if not f or z["flow"] in lines and crossing and z["flow"] not in crossing:       # (of several flows, one that the circle shows)
                continue
            if f.get("kind") == "electric" and not any(p["id"] in target_ids for p in d["parts"]):       # (a current is shown in its wire, not across one piece of a part)
                continue
            if "path" in f:   # a flow along a line: dots along its stretch nearest the subject
                path, best_run = lines[z["flow"]]
                pts = best_run[:: max(1, len(best_run) // 5)] if len(best_run) >= 3 else path[:4]
                if len(best_run) >= 3 and len(pts) >= 2 and pts[-1] != best_run[-1]:
                    pts.append(best_run[-1])
                if len(pts) >= 2:
                    marks.append({"type": "flow", "kind": f["kind"] if f.get("kind") in ("liquid", "petrol", "smoke", "powder", "steam", "blood-red", "blood-blue", "light") else ("hot" if f.get("kind") in ("hot", "electric") else "cold"),
                                  "points": pts, "dots": 4, "arrow": True, "rate": f["rate"]})
                    break
                continue
            a, b = max(f["from"], s0, z.get("from", -1e9)), min(f["to"], s1, z.get("to", 1e9))
            capw = set(caption_head(((step or {}).get("lens") or {}).get("caption", "") if isinstance((step or {}).get("lens"), dict) else ""))
            if capw & (set(words_of(f.get("id"))) | FLOW_WORDS.get(f.get("kind"), set())):   # the flow is the subject: its own stretch
                a, b = max(f["from"], z.get("from", -1e9)), min(f["to"], z.get("to", 1e9))
            if b - a <= 0:   # it runs beside the subject: the stretch nearest it
                pad = 0.5 * max(s1 - s0, 1e-3)
                a, b = max(f["from"], s0 - pad, z.get("from", -1e9)), min(f["to"], s1 + pad, z.get("to", 1e9))
            if b - a <= 0:
                continue
            pts = []
            at_ = view.get("at") or [0, 0, 0]
            phf = at_[2] + (12 if at_[2] < 0 else -12) if isinstance(at_[0], (int, float)) and at_[0] > 0.1 else phe - 15   # where the view aims (a cut edge), else the eye's side
            for k in range(4):
                s = a + (b - a) * (0.1 + 0.8 * k / 3)
                ri = OL.interp(f["inner"], s)
                pts.append([round(ri + 0.5 * (OL.interp(f["outer"], s) - ri), 3), round(s, 3), round(phf, 1)])
            if f.get("back"):
                pts.reverse()
            kind = "hot" if f.get("kind") == "hot" or f.get("heat") else (f["kind"] if f.get("kind") in ("liquid", "petrol", "steam", "blood-red", "blood-blue", "light") else "cold")
            marks.append({"type": "flow", "kind": kind, "points": pts, "dots": 4, "arrow": True, "rate": f["rate"]})
            break
    return marks[:3]


def measure_view(d, L, zone):
    """measure a resolved view (eye, at, fov, show) the way the gate does"""
    own = {}
    for p in d.get("parts", []):
        for sh in p.get("shapes", []):
            own[sh.get("name")] = (p["id"], sh)
    items = []
    for it in L.get("show") or []:
        if it["use"] not in own:
            continue
        pid, sh = own[it["use"]]
        kind = "target" if (pid in zone or it["use"] in zone) else "context"
        if kind == "context" and role_of(d, sh.get("material")) in CLEAR:
            kind = "clear"
        items.append((pid, sh, kind, bool(it.get("section") or it.get("clip"))))
    tp = [p for p in _extent(d, [(pid, sh) for pid, sh, k, _ in items if k == "target"], 0.3)] if items else []
    if not tp:
        return {"share": 0, "unob": 0, "crop": 1, "ratio": 0, "parts": 0, "depth": 0, "context": 0, "seen": 0}
    lo, hi = _bbox(tp)
    size = max(hi[k] - lo[k] for k in range(3)) or 1e-3
    F = OL.Frame(d)
    E = OL.loc(*F.point(L["eye"]))
    T = OL.loc(*F.point(L["at"]))
    m = measure(Pts(d, items, size, most=9000 if d.get("_free") else 1800), E, T, L.get("fov", FOV))
    m["types"] = {sh.get("type") for pid, sh, k, _ in items if k == "target"}
    return m


def sight(d, step, view, look):
    """what a reader sees in a finished close-up. The search takes plates for outlines and walls for scattered points, which
    is quick and nearly always enough; but a grip seen on its edge, or a case seen from close by, is a wall without gaps.
    Here every line of sight is tried against plates and turned walls as the solids they are: (the share of the circle left to
    what the caption names, or to the whole subject when it names no part; how much of it is seen at all; the share of the
    other plates and walls; the widest of them). None when none stands there"""
    own = {sh.get("name"): (p, sh) for p in d["parts"] for sh in p["shapes"]}
    head = (caption_head(view.get("caption")) or [None])[0]
    in_look = lambda p, sh: p["id"] in look or sh.get("name") in look
    says = lambda p, sh: head in set(words_of(p["id"])) | set(words_of(p.get("name", ""))) | set(words_of(sh.get("name", "")))
    shown = [own[it["use"]] + (it,) for it in view.get("show") or [] if it["use"] in own]
    mine = {sh["name"] for p, sh, _ in shown if in_look(p, sh) and says(p, sh)} or {sh["name"] for p, sh, _ in shown if in_look(p, sh)}
    walls, items = [], []
    for p, sh, it in shown:
        half = bool(it.get("section") or it.get("clip"))
        solid = not sh.get("_mech") and role_of(d, sh.get("material") or (sh.get("materials") or [None])[0]) not in CLEAR and not (sh.get("clip") and d.get("_half"))
        if solid and (sh["type"] == "plate" and not half and not any(isinstance(q[0], str) for q in sh["outline"]) or sh["type"] == "revolve" and not sh.get("windows")):
            walls.append((sh["name"], sh, half_of(d, sh) if half else None))
        else:
            items.append((p["id"], sh, "target" if sh["name"] in mine else "context", half))       # (what is see-through and the subject is what is looked at, however clear)
    if not mine or not any(n not in mine for n, _, _ in walls):
        return None
    F = OL.Frame(d)
    E, T = (OL.loc(*F.point(view[k])) for k in ("eye", "at"))
    f = _n(tuple(T[k] - E[k] for k in range(3)))
    r = _n(_cross(f, (0.0, 1.0, 0.0) if abs(f[1]) < 0.95 else (1.0, 0.0, 0.0)))
    u, t, h = _cross(r, f), math.tan(math.radians(view.get("fov", FOV)) / 2), GRID / 2
    zb = {}
    for x, y, z, key, kind, sp in Pts(d, items, max(1e-3, 2 * t * math.dist(E, T))).pts if items else []:
        v = (x - E[0], y - E[1], z - E[2])
        zz = _dot(v, f)
        if zz > 1e-6 and kind != "clear":
            k = max(1, min(3, int(sp / (zz * t) * h * 0.6 + 0.5)))
            ix, iy = int((_dot(v, r) / (zz * t) + 1) * h), int((_dot(v, u) / (zz * t) + 1) * h)
            for c in ((ix + a, iy + b) for a in range(1 - k, k + 1) for b in range(1 - k, k + 1)):
                if c in _INSIDE[GRID] and (c not in zb or zz < zb[c][0]):
                    zb[c] = (zz, key.split("#")[0])
    bare = {c: v for c, v in zb.items() if v[1] in mine}
    for n, sh, half in walls:
        home = lambda q: sh["_move"][0].home(sh["_move"][1], q) if sh.get("_move") else q
        cast = (_through_plate if sh["type"] == "plate" else _through_turned)(sh, home(E), half)
        for c in _INSIDE[GRID]:
            X, Y = ((c[0] + 0.5) / h - 1) * t, ((c[1] + 0.5) / h - 1) * t
            z = cast(home(tuple(E[k] + f[k] + X * r[k] + Y * u[k] for k in range(3))))
            for q in (zb,) + ((bare,) if n in mine else ()) if z else ():
                if c not in q or z < q[c][0]:
                    q[c] = (z, n)
    disc, over = math.pi * h * h, {}
    kin = {p["id"] for p, sh, _ in shown if sh["name"] in mine}
    other = {n for n, _, _ in walls if n not in mine and own[n][0]["id"] not in kin}
    for _, n in zb.values():
        if n in other:
            over[n] = over.get(n, 0) + 1
    left = sum(1 for _, n in zb.values() if n in mine)
    return (left / disc, left / max(1, len(bare)), sum(over.values()) / disc, max(over, key=over.get)) if over else None


NEAR = 0.5          # the page's close-up draws nothing nearer to the eye than this, and no face from its back


def _through_plate(sh, E, half):
    """how far along the line from E through a point the plate is met (1: at the point), or None"""
    a, side, th = math.radians(sh.get("phi", 0)), sh.get("plane", "side") == "side", sh["thickness"] / 2
    sn, cs = math.sin(a), math.cos(a)
    flat = lambda q: (q[1], q[0] * sn + q[2] * cs, q[0] * cs - q[2] * sn) if side else (q[0] * cs - q[2] * sn, q[0] * sn + q[2] * cs, sh.get("s", 0) - q[1])
    e, P, holes = flat(E), [(q[0], q[1]) for q in sh["outline"]], sh.get("holes") or []

    def cast(q):
        g = flat(q)
        g = tuple(g[k] - e[k] for k in range(3))
        hit = []
        for w in (-th, th) if abs(g[2]) > 1e-9 else ():
            z = (w - e[2]) / g[2]
            at = (e[0] + z * g[0], e[1] + z * g[1])
            if z > 1e-6 and SO.poly_in(P, *at) and not any(SO.poly_in(o, *at) for o in holes if not any(isinstance(x[0], str) for x in o)):
                hit.append(z)
        for A, B in zip(P, P[1:] + P[:1]):
            dx, dy = B[0] - A[0], B[1] - A[1]
            den = g[0] * dy - g[1] * dx
            if abs(den) > 1e-12:
                z = ((A[0] - e[0]) * dy - (A[1] - e[1]) * dx) / den
                k = ((A[0] - e[0]) * g[1] - (A[1] - e[1]) * g[0]) / den
                if z > 1e-6 and 0 <= k <= 1 and abs(e[2] + z * g[2]) <= th:
                    hit.append(z)
        hit.sort()          # every second one goes in; the first goes out when the eye stands inside
        return next((z for z in hit[len(hit) % 2::2] if z >= NEAR), None)
    return cast


def _through_turned(sh, E, half):
    """the same for a turned wall, whole or with the wedge of a half section taken out"""
    P = [(q[0], q[1]) for q in sh["profile"]]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, P[1:] + P[:1]))
    if area < 0:
        P.reverse()

    def cast(q):
        g = tuple(q[k] - E[k] for k in range(3))
        A, B, C = g[0] * g[0] + g[2] * g[2], E[0] * g[0] + E[2] * g[2], E[0] * E[0] + E[2] * E[2]
        best = None
        for (r0, s0), (r1, s1) in zip(P, P[1:] + P[:1]):
            if abs(s1 - s0) < 1e-9:         # a flat ring across the axis
                zs = [(s0 - E[1]) / g[1]] if abs(g[1]) > 1e-9 else []
            else:                           # a cone: r = m s + b
                m = (r1 - r0) / (s1 - s0)
                k = r0 + m * (E[1] - s0)
                a, b, c = A - m * m * g[1] * g[1], B - m * g[1] * k, C - k * k
                w = b * b - a * c
                zs = [] if w < 0 or abs(a) < 1e-12 else [(-b - math.sqrt(w)) / a, (-b + math.sqrt(w)) / a]
            for z in zs:
                if z >= NEAR and (best is None or z < best):
                    x, y, v = (E[k] + z * g[k] for k in range(3))
                    R = math.hypot(x, v) or 1e-9
                    if (s1 - s0) * (g[0] * x + g[2] * v) / R - (r1 - r0) * g[1] > 0:
                        continue            # seen from its back: not drawn
                    if (min(r0, r1) - 1e-9 <= math.hypot(x, v) <= max(r0, r1) + 1e-9 if abs(s1 - s0) < 1e-9 else min(s0, s1) - 1e-9 <= y <= max(s0, s1) + 1e-9 and r0 + (r1 - r0) * (y - s0) / (s1 - s0) >= 0) \
                            and not (half and half[0] <= math.degrees(math.atan2(x, v)) <= half[1]):
                        best = z
        return best
    return cast


WALLED = (0.2, 0.5, 0.55)       # the named part has less of the circle than this, less of it is seen than this, and plates have more than this


def walled(d, step, view, look):
    """the plate or the wall that fills a close-up in place of what its caption names, and the share left to that part; or None"""
    got = sight(d, step, view, look)
    return (got[3], got[0]) if got and got[0] < WALLED[0] and got[1] < WALLED[1] and got[2] > WALLED[2] else None


def round_the_wall(d, step, view, order, hints, prev, ext):
    """another view of the same subject when a plate or a wall fills this one: (view, metrics) from another side, or else with
    what stands in the way left out, or None"""
    for side in ("front-quarter", "back-quarter", "above", "side", "front", "back", "below") if not hints.get("from") else ():
        got, m, fails = solve(d, order, dict(hints, **{"from": side}), prev, ext)
        if got and not fails and not walled(d, step, dict(got, caption=view["caption"]), set(order)):
            return got, m
    away, got = list(hints.get("hide") or []), view
    for _ in range(3):
        wall = walled(d, step, dict(got, caption=view["caption"]), set(order))
        if not wall:
            return got, m
        away.append(wall[0])
        got, m, fails = solve(d, order, dict(hints, hide=away), prev, ext)
        if not got or fails:
            return None
    return None


def past_the_wall(d, step, view, wall, look, hints, prev, ext):
    """what to write when a wall still fills a close-up from every side and leaving it out leaves nothing round the subject: the
    first change of the subject's own data after which a view was found and measured; None when none helped"""
    shapes = {sh["name"]: (p["id"], sh) for p in d["parts"] for sh in p["shapes"]}
    pid, sh = shapes[wall]
    cap, base = view["caption"], {k: v for k, v in hints.items() if k != "hide"}

    def works(ids, h):
        got, _, fails = solve(d, ids, h, prev, ext)
        return got and not fails and not walled(d, step, dict(got, caption=cap), set(ids))
    if sh["type"] == "revolve" and sh.get("whole") and not sh.get("spool") and not sh.get("clip"):
        for name in [k for k, v in ((d.get("cut") or {}).get("layers") or {}).items() if v[1] - v[0] >= 60]:
            kept = dict(sh)
            sh.pop("whole")
            sh["layer"] = name
            _DENSE.clear()
            ok = works(look, base)
            sh.clear()
            sh.update(kept)
            _DENSE.clear()
            if ok:
                return "Let the cut open '%s': in its shape write \"layer\": \"%s\" in place of \"whole\": true. The close-up then looks into it (the build tried it)." % (wall, name)
    for ids, recipe in ((list(look) + [pid], "section"), (list(look) + [pid], None), (list(look), "inside")):
        for side in (None, "front-quarter", "above", "side"):
            h = dict(base, **({"recipe": recipe} if recipe else {}), **({"from": side} if side else {}))
            if works(ids, h):
                asked = {"caption": cap, "look": ids, **({"recipe": recipe} if recipe else {}), **({"from": side} if side else {})}
                return "Write \"lens\": %s (the build tried it: it then reads)." % json.dumps(asked)
    return None


def uncovered(d, m, order, hints, prev, ext):
    """another part (a bearing disc, a shelf) may hide nearly half of the subject and fill the circle with its plain face: the
    view with that piece left out, when more of the subject shows then. (view, metrics) or None"""
    n, k = max(((n, k.split("#")[0]) for k, n in (m.get("occ") or {}).items()), default=(0, None))
    if n < 0.3 * math.pi * (GRID / 2) ** 2 or m["unob"] >= 0.6 or k in (hints.get("hide") or []):
        return None
    got, m2, fails = solve(d, order, dict(hints, hide=list(hints.get("hide") or []) + [k]), prev, ext)
    return (got, m2) if got and not fails and m2["unob"] >= m["unob"] + 0.2 else None


def proven(d, step, look, L, prev, ext):
    """does a close-up of these, with the caption and the other words as they are, really come out? Everything that the build
    asks of it afterwards is asked here too"""
    cap = L.get("caption") or ""
    hints = dict({k: v for k, v in L.items() if k not in ("look", "caption")}, _zone=(step or {}).get("zone") or [])
    view, m, fails = solve(d, caption_order(d, look, cap), hints, prev, ext)
    if not view or fails or cap and caption_check(d, step, look, cap):
        return False
    view = dict(view, caption=cap)
    return not walled(d, step, view, set(look)) and not more_checks(d, step, look, cap, view, m, d) and not moment_checks(d, step, look, step_state(d, step), cap)


BURIED = {"most": 0.6, "one": 0.45, "in": 0.5}     # when one or two things hide this share of the hidden part of a subject they are named; one is enough from this share on; a piece with this share of its points inside a solid lies in it


def buried(d, view, ids):
    """what hides most of a subject that is hidden: ([one or two shapes, or parts of many like pieces], the name of a solid that the
    subject lies inside or None, the share of the subject that is free, the solid's inner tissues that hide some of it), or None when many things do it together"""
    m = measure_view(d, view, set(ids))
    if m["unob"] >= HIDDEN["seen"]:
        return None
    all_ = _shapes(d)
    own, front = {sh.get("name"): (pid, sh) for pid, sh in all_}, {}
    many = {pid: sum(1 for q, _ in all_ if q == pid) for pid, _ in all_}
    for k, n in (m.get("front") or {}).items():
        pid, sh = own.get(k.split("#")[0], (None, {}))
        if sh.get("type") in ("hollow", "inlay") and (sh["of"] in ids or own.get(sh["of"], (None,))[0] in ids):       # (its own rooms and tissues)
            continue
        g = sh["of"] if sh.get("type") == "inlay" else pid if many.get(pid, 0) > 6 and pid not in ids else sh.get("name")
        front[g] = front.get(g, 0) + n
    ext = OL.extent(d)
    L = max(ext[1] - ext[0], 2 * ext[2])
    mine = lambda pid, sh: pid in ids or sh.get("name") in ids
    P = _extent(d, [(pid, sh) for pid, sh in all_ if mine(pid, sh) and not sh.get("auto")], L / 80)
    P, host = P[::max(1, len(P) // 200)], None
    for pid, sh in all_ if P else []:
        if host or mine(pid, sh) or sh.get("auto") or sh.get("type") not in ("body", "solid", "box", "cylinder", "sphere", "cone", "plate"):
            continue
        b = _bbox(_cached(d, pid, sh, L / 50, True) or [(1e9, 1e9, 1e9)])
        if sum(1 for q in P if all(b[0][k] <= q[k] <= b[1][k] for k in range(3))) <= BURIED["in"] * len(P):
            continue
        try:
            N = SO.nodes_of(dict(d, parts=[{"id": pid, "shapes": [sh]}]), L / 30)
        except (KeyError, TypeError, ValueError):
            continue
        if N and sum(1 for q in P if min(n.dist(q[:3]) for n in N) <= 0) > BURIED["in"] * len(P):
            host = sh["name"]
    total, most = sum(front.values()), sorted(front, key=lambda k: (-front[k], k))
    if not total:
        return None
    if host:
        rest = [k for k in most if k != host and front[k] >= 0.25 * total][:1]
        return [host] + rest, host, m["unob"], sorted({k.split("#")[0] for k in m["front"]} & {sh["name"] for _, sh in all_ if sh.get("type") == "inlay" and sh["of"] == host})
    who = most[:1] if front[most[0]] >= BURIED["one"] * total else most[:2]
    return (who, None, m["unob"], []) if sum(front[k] for k in who) >= BURIED["most"] * total or len(who) == 1 else None


def dug_out(d, target_ids, hints, prev, ext, fails, view, step):
    """(fact, fix) for a subject that one or two solids hide: which ones, and the ways out: room for it in the solid it lies in (or that
    solid cut open), or a close-up without them, tried"""
    if not view or not any(k == "hidden" for k, _ in fails):
        return None
    got = buried(d, view, target_ids)
    if not got:
        return None
    who, host, free, coats = got
    names = {FR.plain_name(n) for n in target_ids}
    subject = " and ".join("'%s'" % n for n in sorted(names)[:3])
    said = " and ".join("'%s'" % n for n in who)
    fact = "only %.0f%% of the subject (%s) is unobstructed: %s" % (free * 100, subject, "it lies inside the solid '%s'%s" % (host, "" if who == [host] else ", and '%s' stands before it as well" % who[1]) if host else "%s %s before it" % (said, "stands" if len(who) == 1 else "stand"))
    away, reads = [n for n in who if n not in target_ids], None
    for q in dict.fromkeys(tuple(x) for x in ([[c] for c in coats] + [away[:1] + coats, away + coats, away[1:]]) if x):
        ask = dict(hints, hide=list(hints.get("hide") or []) + list(q))
        v, _, f = solve(d, sorted(target_ids), ask, prev, ext)
        if v and not f and (step is None or not d.get("_free") or proven(d, step, sorted(target_ids), ask, prev, ext)):
            reads = ask["hide"]
            break
    body = host in BD.KNOWN
    room = ("Give it room: a hollow in '%s' round it (\"hollows\": [{\"name\": \"room\", \"limbs\": [...]}], along the piece and wider than it)" % host if body else
            "Give it room: make '%s' hollow (%s) or cut it open there" % (host, "\"wall\"" if d.get("_free") else "a \"revolve\" or a housing with a wall") if host else
            "Cut %s open so far that the piece lies free" % said)
    return fact, room + (". Or leave out what hides it, in this close-up only: \"hide\": [%s] in this step's lens (the build tried it: it then reads)." % ", ".join('"%s"' % n for n in reads) if reads else
                         "; leaving %s out of the close-up is not enough here." % said)


def advise(d, target_ids, hints, prev, ext, fails, view, step=None):
    """one sentence of fact and one fix the build has tried and seen pass"""
    kind, fact = fails[0]
    tried = []
    dug = dug_out(d, set(target_ids), hints, prev, ext, fails, view, step)
    if dug:
        return dug
    if d.get("_free") and kind in ("lonely", "flat", "edge", "small"):
        # which shapes these are, and what really touches them: with that round it, a small thing reads
        T_ = [(pid, sh) for pid, sh in _shapes(d) if pid in target_ids or sh.get("name") in target_ids]
        fact = fact.replace("the subject", "%s" % " and ".join("'%s'" % sh["name"] for _, sh in T_[:3]) + (" with %d more" % (len(T_) - 3) if len(T_) > 3 else ""))
        near = set().union(*[(d.get("_touch") or {}).get(id(sh), set()) for _, sh in T_]) if T_ else set()
        hold = [(pid, sh["name"]) for pid, sh in _shapes(d) if id(sh) in near and pid not in target_ids and sh["name"] not in target_ids]
        for pid, nm in hold[:6]:
            if step is not None and proven(d, step, sorted(target_ids) + [nm], hints, prev, ext):
                return fact, "Look at it with what it touches: \"look\": [%s] (the build tried it: it then reads)." % ", ".join('"%s"' % x for x in sorted(target_ids) + [nm])
        return fact, "Draw it larger or give it more shape%s, or let the step look at a larger piece. A close-up can show what is a hundredth of the whole thing, not less." % (", look at it with what holds it (%s)" % ", ".join("'%s'" % n for _, n in hold[:3]) if hold else "")
    if kind in ("hidden",) and view:
        # the shape most in front of the subject: try hiding it
        for it in view["show"]:
            name = it["use"]
            owner = next((p["id"] for p in d.get("parts", []) for sh in p.get("shapes", []) if sh.get("name") == name), None)
            if owner in target_ids:
                continue
            h = dict(hints, hide=list(hints.get("hide") or []) + [name])
            v2, m2, f2 = solve(d, target_ids, h, prev, ext)
            if v2 and not f2 and (not d.get("_free") or step is None or proven(d, step, sorted(target_ids), h, prev, ext)):
                return fact, "Add \"hide\": [\"%s\"] to this step's lens (the build tried it: it then reads)." % name
            tried.append(name)
    if kind in ("lonely", "flat", "edge", "small"):
        # look at it together with the part it sits on or in
        best = None
        for p in d.get("parts", []):
            if p["id"] in target_ids:
                continue
            v2, m2, f2 = solve(d, set(target_ids) | {p["id"]}, hints, prev, ext)
            if v2 and not f2:
                sc = score(m2)
                if best is None or sc > best[0]:
                    best = (sc, p["id"])
        if best:
            return fact, "Look at it with the part round it: \"look\": [%s] (the build tried it: it then reads)." % ", ".join('"%s"' % x for x in sorted(set(target_ids) | {best[1]}))
    return fact, "Add the part it sits in or on to this step's \"look\" list; the build tried about fifty views of this part alone and none reads."


# ---------------- what the page shows at a step's moment, and whether the caption's subject is what the circle shows ----------------
_RT = pathlib.Path(__file__).resolve().parent.parent / "assets" / "runtime" / "player-1.js"


def _role_table():
    info = {}
    try:
        txt = _RT.read_text(encoding="utf-8")
        for m in re.finditer(r"'([a-z-]+)':\{c:'#([0-9a-fA-F]{6})',[^}]*\}", txt):
            info[m.group(1)] = {"emit": "emit:" in m.group(0)}
    except OSError:
        pass
    return info


ROLE_INFO = _role_table()


def glows(d, sh):
    return bool(ROLE_INFO.get(role_of(d, sh.get("material")), {}).get("emit"))


def _deps(q):
    t = q.get("type")
    if t == "clock":
        return [q["by"]] if "by" in q else []
    if t in ("table", "pow", "abs", "pos", "latch"):
        return [q.get("of")]
    if t == "lag":
        return [q.get("target")]
    if t == "sum":
        return [x[0] for x in q.get("terms") or [] if isinstance(x, list) and x]
    if t == "mul":
        return list(q.get("of") or [])
    return []


def holds(step):
    """what a step sets by itself: what it holds, and the middle of what it sweeps"""
    w = (step or {}).get("sweep")
    return dict((step or {}).get("hold") or {}, **({w["of"]: (w["from"] + w["to"]) / 2} if w else {}))


def step_state(d, step):
    """the quantities at a step's moment, settled: the step's hold, else the drive at its starting setting"""
    mo = d.get("motion") or {}
    qs = mo.get("quantities") or {}
    hold = holds(step)
    Q = {"drive": hold.get("drive", (mo.get("drive") or {}).get("start", 1.0))}
    for _ in range(2):   # a lag may follow a later target: a second pass settles it
        for k, q in qs.items():
            if k in hold:
                Q[k] = hold[k]
                continue
            t = q.get("type")
            g = lambda n: Q.get(n, 0.0)
            try:
                if t == "table":
                    v = OL.interp(q["points"], g(q["of"]))
                elif t == "lag":
                    v = g(q["target"])
                elif t == "sum":
                    v = sum(w * g(n) for n, w in q["terms"])
                elif t == "pow":
                    v = q.get("scale", 1) * max(0.0, g(q["of"])) ** q["exp"]
                elif t in ("abs", "pos"):
                    v = (abs(g(q["of"])) if t == "abs" else max(0.0, g(q["of"]))) * q.get("scale", 1)
                elif t == "mul":
                    v = 1.0
                    for n in q["of"]:
                        v *= g(n)
                elif t == "latch":
                    v = g(q["of"])
                elif t in ("state", "clock"):
                    v = q.get("start", 0.0)
                else:
                    v = 0.0
            except (KeyError, TypeError, ValueError, OverflowError):
                v = 0.0
            Q[k] = v
    return Q


def rise_time(d, name, seen=None, held=()):
    """how many seconds a quantity takes to come up after the control moves (its slowest lag on the way); a quantity
    the step holds is there at once"""
    qs = (d.get("motion") or {}).get("quantities") or {}
    seen = seen or set()
    if name in seen or name not in qs or name in held:
        return 0.0
    seen.add(name)
    q = qs[name]
    own = float(q.get("up", 0)) if q.get("type") == "lag" and isinstance(q.get("up"), (int, float)) else 0.0
    return max([own] + [rise_time(d, x, seen, held) for x in _deps(q) if isinstance(x, str)])


STOP = {"the", "a", "an", "its", "his", "her", "their", "our", "this", "these", "those", "and", "or", "close", "up"}
PREP = {"in", "on", "under", "inside", "of", "at", "from", "through", "behind", "beside", "round", "around", "into", "below",
        "above", "with", "that", "which", "who", "by", "to", "for", "near", "over", "between", "across", "along", "onto", "off", "out", "where", "while"}
FLOW_WORDS = {"cold": {"air", "stream", "flow", "breeze", "draught", "wind", "cold", "cool"}, "hot": {"gas", "heat", "exhaust", "stream", "flow", "air", "steam", "hot", "warm"},
              "electric": {"electricity", "power", "current", "spark"}, "liquid": {"water", "liquid", "stream", "flow", "jet"}, "petrol": {"petrol", "gasoline", "fuel", "spray", "liquid", "stream", "flow", "jet"}, "powder": {"powder", "ground", "coffee", "flour", "dust", "grain", "stream", "flow"},
              "steam": {"steam", "vapour", "stream", "flow"}, "blood-red": {"blood", "stream", "flow"}, "blood-blue": {"blood", "stream", "flow"}, "light": {"light", "ray", "rays", "beam", "beams"}}
TYPE_WORDS = {"toothed": {"tooth", "teeth", "toothed", "gear", "cog", "ring"}, "knife": {"blade", "knife", "cutter"}, "blades": {"blade", "vane", "fan", "rotor"},
              "coil": {"coil", "wire", "element", "winding"}, "knob": {"knob", "dial"}, "spout": {"spout", "lip"}, "handle": {"handle", "grip"},
              "ring": {"ring"}, "tube": {"tube", "pipe", "hose", "cable", "wire"}, "plate": {"plate", "fin"}, "flame": {"flame", "fire"}, "spray": {"spray", "fuel"},
              "lathe": {"shaft", "spindle", "hub", "drum"}, "array": {"rib", "fin", "pin", "foot", "feet"}}
MOTION_WORDS = {"boil": {"bubble", "boil", "boiling", "steam"}, "circulate": {"current", "convection", "circulation"}, "vortex": {"whirlpool", "vortex", "swirl"}}


def _stem(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and (w.endswith("ches") or w.endswith("shes") or w.endswith("sses") or w.endswith("xes")):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss") and not w.endswith("us"):
        return w[:-1]
    return w


def words_of(text):
    """the words of a name or caption: camelCase and hyphens split, plurals made singular"""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(text or ""))
    return [_stem(w) for w in re.findall(r"[a-z]+", text.lower())]


def vocab(d, ids, step):
    """the words that name the subject: part ids and names, shape names, what a liquid does, the step's flows"""
    out = set()
    for p in d.get("parts", []):
        for sh in p.get("shapes", []):
            if p["id"] in ids or sh.get("name") in ids:
                if p["id"] in ids:
                    out |= set(words_of(p["id"])) | set(words_of(p.get("name", "")))
                if sh.get("name") and not re.match(r"^%s-\d+$" % re.escape(p["id"]), sh["name"]):
                    out |= set(words_of(sh["name"]))
                out |= TYPE_WORDS.get(sh.get("type"), set())
                if sh.get("type") == "contents":
                    out |= {_stem(sh.get("liquid", "water")), "liquid"}
                    if isinstance(sh.get("pieces"), dict):
                        out |= {_stem(str(sh["pieces"].get("kind", ""))), "piece", "bit", "chunk", "food"}
                    for mv in ([sh.get("motion")] if isinstance(sh.get("motion"), str) else sh.get("motion") or []):
                        out |= MOTION_WORDS.get(mv, set())
                if sh.get("type") in ("coil", "ring") and glows(d, sh):
                    out |= {"element", "coil", "heater", "wire"}
    flows = {f.get("id"): f for f in d.get("flows") or []}
    for z in (step or {}).get("flows") or []:
        f = flows.get(z.get("flow"))
        if f:
            out |= set(words_of(f.get("id"))) | FLOW_WORDS.get(f.get("kind"), FLOW_WORDS["cold"] | FLOW_WORDS["hot"])
    return {w for w in out if w not in STOP}


def caption_head(cap):
    if not LA.english():        # what it names of the drawing, as the file calls it
        return [_stem(w) for k in LA.speaks_of(str(cap or "")) for w in words_of(k) if w not in STOP]
    ws = re.findall(r"[a-z]+", str(cap or "").lower())
    while ws and ws[0] in STOP:
        ws = ws[1:]
    head = []
    for w in ws:
        if w in PREP:
            break
        if w not in STOP:
            head.append(_stem(w))
    return head


def caption_check(d, step, look, cap):
    """None when the caption names what the close-up shows; else (fact, fix)"""
    head = caption_head(cap)
    if not head or not LA.english():     # (which word of it is the subject cannot be told in every language)
        return None
    mine = vocab(d, set(look), step)
    texts0 = " ".join(str(l.get("text", "")) for l in d.get("labels", []) if l.get("part") in look)
    allv = set().union(*[vocab(d, {p["id"]}, step) for p in d.get("parts", [])]) if d.get("parts") else set()
    later = next((w for w in head[1:] if w in STUFF and w in set(words_of(texts0)) and w not in allv), None)
    if later:   # a thing the caption promises that no shape draws (the food in a jar that holds none)
        return ("its caption names the %s, which no shape draws" % later, "Model it (a part or named shape, or contents with pieces) or caption what the circle shows.")
    if any(w in mine for w in head):
        return None
    for p in d.get("parts", []):   # the caption's first word names another part
        if p["id"] in look or {s.get("name") for s in p.get("shapes", [])} & set(look):       # (looking at pieces of it is looking at it)
            continue
        said = [w for w in words_of(cap) if w not in STOP]
        if any(q["id"] in look and q.get("name") == p.get("name") for q in d.get("parts", [])) or any(q.get("name") == p.get("name") and {s.get("name") for s in q.get("shapes", [])} & set(look) for q in d.get("parts", [])):
            continue        # (one of several parts of this name is looked at)
        whole = [w for w in (words_of(p["id"]), words_of(p.get("name", ""))) if w and w[0] == head[0] and said[:len(w)] == w]        # its whole name: "Shutter open" is not the shutter button
        hit = " ".join(max(whole, key=len)) if whole and len(head[0]) > 2 else None
        if hit:
            return ("its caption names the %s (part '%s') but the close-up looks at %s" % (hit, p["id"], ", ".join(look)),
                    "Look at it: \"look\": [\"%s\"], or caption what the circle shows." % p["id"])
    # a word for a feature of the subject that has no shape of its own (a plug in a base)
    texts = " ".join(str(l.get("text", "")) for l in d.get("labels", []) if l.get("part") in look)
    for p in d.get("parts", []):
        if p["id"] in look:
            texts += " " + str(p.get("name", ""))
    feat = head[0] if len(head[0]) > 2 and head[0] in set(words_of(texts)) else None
    if not feat:
        allv = set().union(*[vocab(d, {p["id"]}, step) for p in d.get("parts", [])]) if d.get("parts") else set()
        feat = next((w for w in head[1:] if len(w) > 3 and w in set(words_of(texts)) and w not in allv and w not in mine), None)
    if feat:
        return ("its caption names the %s, which has no shape of its own: the circle shows all of %s" % (feat, ", ".join(look)),
                "Give that shape a name (\"name\": \"%s\") and look at it alone: \"look\": [\"%s\"]." % (feat, feat))
    return None


# words that say where on a thing or how much of it: as an id they name nothing that a caption speaks of
PLACES = {"side", "back", "top", "bottom", "end", "front", "middle", "centre", "center", "edge", "face", "inside", "outside", "inner", "outer", "left", "right", "upper", "lower", "far", "near", "rear", "half", "part", "piece",
         "one", "two", "way", "place", "line", "row", "set", "rest", "group", "main", "other", "extra", "detail", "thing"}


def said_in(d, cap):
    """the parts and shapes that a caption speaks of by the last word of their names, wherever it stands in it: {word: (what it
    is called, [shape names])}. A word that several things share names none of them, and neither does one that says a place
    ("the far side"): of a name that ends so all words must be there, two at least"""
    said = words_of(cap) if LA.english() else [w for k in LA.speaks_of(str(cap or "")) for w in words_of(k)]
    ws, have = [w for w in said if w not in STOP | PREP and len(w) > 2], {}
    after = {w: said[i - 1] if i else "" for i, w in enumerate(said)}
    for p in d.get("parts", []):
        mine = [sh["name"] for sh in p["shapes"] if sh.get("name") and sh["type"] not in ("hollow", "contents") and not sh.get("auto")]
        for title in {p.get("name", ""), p["id"]}:
            if words_of(title) and mine and (words_of(title)[-1] not in PLACES or len(words_of(title)) > 1 and all(w in said for w in words_of(title))):
                have.setdefault(words_of(title)[-1], {})[p["id"]] = (p["id"], mine)
        for n in mine:
            own = FR.plain_name(n)
            q = words_of(own)
            if q and len(q) == 1 and q[0] in PLACES:
                continue
            if (q[:-1] and all(w in said for w in q) or len(q) == 1 and after.get(q[0]) in STOP | PREP | {"", "s"}) and not re.match(r"^%s-\d+$" % re.escape(p["id"]), own):
                at = have.setdefault(q[-1], {})
                if p["id"] not in at:
                    at[p["id"]] = (own, [])
                if at[p["id"]][0] != p["id"]:
                    at[p["id"]] = (at[p["id"]][0], at[p["id"]][1] + [n])
    return {w: next(iter(have[w].values())) for w in ws if len(have.get(w, ())) == 1}


def not_there(d, cap, m):
    """what a caption speaks of and its circle does not show: [(word, name of the part or shape)]"""
    keys, out = {}, []
    for part in (m.get("keys") or {}, m.get("through") or {}):
        for k, n in part.items():
            keys[k.split("#")[0]] = keys.get(k.split("#")[0], 0) + n
    if not keys:
        return []
    for w, (name, shapes) in said_in(d, cap).items():
        if sum(keys.get(n, 0) for n in shapes) < 0.006 * math.pi * (GRID / 2) ** 2:
            out.append((w, name))
    return out


def whole_mover(d, step, view, look, cap, hints, prev, ext):
    """in a step that sweeps a part to and fro, a corner of that part filling the circle does not say what rose or fell, and
    the circle is empty while the part is elsewhere. Returns (view, metrics) of a close-up with the whole of its way in it,
    inside what it slides in, or None when the caption names no such part, when the part is seen whole already, or when the
    author has chosen the framing"""
    if not (step or {}).get("sweep") or set(hints) & {"zoom", "from", "recipe"}:
        return None
    head = set(caption_head(cap)[:2])
    P = next((p for p in d["parts"] if p["id"] in look and isinstance(p.get("move"), dict) and head & vocab(d, {p["id"]}, None)), None)
    if not P or measure_view(d, view, {P["id"]})["crop"] <= 0.35:
        return None
    L = max(ext[1] - ext[0], 2 * ext[2])
    with MV.resting(d, (MV.stands(d, step) or [None])[0]):
        reach = [q for sh in P["shapes"] for q in _extent(d, [(P["id"], sh)], L / 80)]
    for z in (1.0, 0.8, 0.65):
        v, m, fails = solve(d, [P["id"]], dict(hints, look=[P["id"]], recipe="section", zoom=z, _reach=reach), prev, ext)
        if v and m["crop"] <= 0.2 and m["share"] >= 0.05 and all(f[0] in ("small", "flat") for f in fails):
            return dict(v, way=True), m
    return None


def track(d, view, who, n=32):
    """a close-up whose subject goes out of the circle as it moves goes along with it: [[moment of the clock play, how far the
    camera is shifted], ...], or None where the subject stays in sight by itself. It is shifted no more than it takes to keep
    the subject inside, so that a view with the whole way in it, or a small move, stands still"""
    m, play = d.get("_move"), ((d.get("motion") or {}).get("quantities") or {}).get("play") or {}
    items = [(pid, sh) for pid, sh in _shapes(d) if sh.get("name") in who]
    if not m or play.get("type") != "clock" or not any(sh.get("_ends") or pid in m.mv for pid, sh in items):
        return None
    L = OL.extent(d)
    step = max(L[1] - L[0], 2 * L[2]) / 40
    firm = [q for q in _extent(d, [(pid, sh) for pid, sh in items if not sh.get("_ends")], step)]
    firm = [(q[3] if len(q) > 3 and q[3] in m.mv else None, q[:3]) for q in firm[:: max(1, len(firm) // 1500)]]
    firm = [(k, m.home(k, q) if k else q) for k, q in firm]
    tied = [(pid, sh) for pid, sh in items if sh.get("_ends")]
    now = lambda: [MV.at(m.pose(k), q) if k else q for k, q in firm] + [q[:3] for q in _extent(d, tied, 2 * step)]
    mid = lambda P: tuple((a + b) / 2 for a, b in zip(*_bbox(P)))
    F = OL.Frame(d)
    at, eye = [OL.loc(*F.point(view[k])) for k in ("at", "eye")]
    see = _n(tuple(eye[k] - at[k] for k in range(3)))
    flat = lambda q: tuple(q[k] - see[k] * _dot(q, see) for k in range(3))         # across the view: nearer or further is still in the circle
    off = lambda a, b: flat(tuple(a[k] - b[k] for k in range(3)))
    size = lambda q: math.sqrt(_dot(q, q))
    P = now()
    if not P:
        return None
    c, R = mid(P), math.dist(eye, at) * math.tan(math.radians(view["fov"] / 2))
    room = max(0.5 * (0.95 * R - max(size(off(q, c)) for q in P)), size(off(c, at)), 0.1 * R)
    out = []
    for i in range(n + 1):
        with MV.resting(d, (MV.stands(d, {"hold": {"play": i / n}}) or [None])[0]):
            D = off(mid(now()), at)
        k = max(0.0, 1 - room / (size(D) or 1e-9))
        out.append([round(i / n, 5), [round(x * k, 3) + 0.0 for x in D]])
    return out if max(size(v) for _, v in out) > 0.15 * R else None


def on_the_way(marks):
    """the arrow of a part whose whole way is in the circle: as long as that way, not past it (see _move_marks: it runs from
    -0.32 to 1.6 of the way)"""
    for k in marks:
        if k.get("kind") == "move" and len(k["points"]) == 3:
            a, b = k["points"][0], k["points"][2]
            u = [(f + 0.32) / 1.92 for f in (0.12, 0.5, 0.88)] if abs(b[1]) + abs(b[0]) >= abs(a[1]) + abs(a[0]) else [(1.6 - f) / 1.92 for f in (0.88, 0.5, 0.12)]
            k["points"] = [[round(a[j] + (b[j] - a[j]) * t, 3) for j in range(3)] for t in u]
    return marks


UNSEEN = 0.003          # a thing named in `look` that has less of the circle than this is not seen in it


def unseen(d, view, look, m, told=()):
    """what `look` names and the finished circle does not show: [(name, why, True when it lies outside the circle)]"""
    keys, out = {}, []
    for part in (m.get("keys") or {}, m.get("through") or {}):
        for k, n in part.items():
            keys[k.split("#")[0]] = keys.get(k.split("#")[0], 0) + n
    if not keys or len(look) < 2:
        return []
    E, T = (OL.loc(*OL.Frame(d).point(view[k])) for k in ("eye", "at"))
    f = _n(tuple(T[k] - E[k] for k in range(3)))
    side = _n(_cross(f, (0.0, 1.0, 0.0) if abs(f[1]) < 0.95 else (1.0, 0.0, 0.0)))
    top, t = _cross(side, f), math.tan(math.radians(view.get("fov", FOV)) / 2)
    ext = OL.extent(d)
    for x in look:
        mine = [(pid, sh) for pid, sh in subject_shapes(d, [x]) if sh.get("name") and not sh.get("auto") and sh["type"] not in ("hollow", "inlay", "units", "vessels", "contents", "flame", "spray", "charge", "spark")]
        names = {sh["name"] for _, sh in mine}
        names |= {sh["name"] for _, sh in _shapes(d) if sh.get("name") and names & {sh.get("of"), sh.get("on"), sh.get("over"), sh.get("in")}}       # (its own tissues, coats and rooms)
        if x in told or not mine or sum(keys.get(n, 0) for n in names) >= UNSEEN * math.pi * (GRID / 2) ** 2:
            continue
        P = [tuple(q[k] - E[k] for k in range(3)) for q in _extent(d, mine, max(ext[1] - ext[0], 2 * ext[2]) / 80)]
        In = sum(1 for q in P if _dot(q, f) > 1e-6 and (_dot(q, side) ** 2 + _dot(q, top) ** 2) <= (t * _dot(q, f)) ** 2)
        away = In < 0.15 * max(1, len(P))
        out.append((x, "it lies outside the circle" if away else "something stands before it, or it is too small there", away))
    return out


ROUNDS = {"in": 0.35, "part": 0.5}        # a part that turns has left the circle when less than this share of what was in it still is


def turned_away(d, step, view, names):
    """a part that turns on and on is carried out of a circle that stands still: (its name, the least share of it that is in the circle
    somewhere on its round), or None. (One that swings or slides is followed: see track)"""
    m, own = d.get("_move"), {p["id"]: p["move"] for p in d["parts"] if isinstance(p.get("move"), dict) and MV.is_free(p["move"])}
    if not own:
        return None
    E, T = (OL.loc(*OL.Frame(d).point(view[k])) for k in ("eye", "at"))
    f = _n(tuple(T[k] - E[k] for k in range(3)))
    side = _n(_cross(f, (0.0, 1.0, 0.0) if abs(f[1]) < 0.95 else (1.0, 0.0, 0.0)))
    top, t = _cross(side, f), math.tan(math.radians(view.get("fov", FOV)) / 2)
    ext, worst = OL.extent(d), None
    span = (step or {}).get("play")
    a, b = (span if isinstance(span, list) else [span, span]) if span is not None else (0.0, 1.0)
    for x in names:
        mine = [(pid, sh) for pid, sh in subject_shapes(d, [x]) if pid in own and not sh.get("auto") and not sh.get("_ends")]
        if not mine:
            continue
        pid = mine[0][0]
        turns = [e for e in own[pid].get("each") or [own[pid]] if "turns" in e]
        if not any(MV.place_of(e, a + (b - a) * i / 10) for e in turns for i in range(11)):
            continue
        still = m and pid in m.mv
        P = [m.home(pid, q[:3]) if still else q[:3] for q in _extent(d, mine, max(ext[1] - ext[0], 2 * ext[2]) / 60)]
        P = P[::max(1, len(P) // 300)]

        def share(M):
            n = 0
            for p in P:
                q = MV.at(M, p)
                q = tuple(q[k] - E[k] for k in range(3))
                z = _dot(q, f)
                n += z > 1e-6 and _dot(q, side) ** 2 + _dot(q, top) ** 2 <= (t * z) ** 2
            return n / max(1, len(P))
        now, least = share(m.pose(pid) if still else MV.STILL), min((share(M) for M in MV.swept(own[pid])), default=1.0)
        if least < ROUNDS["in"] * now and least < ROUNDS["part"] and (worst is None or least < worst[1]):
            worst = (x, least)
    return worst


def round_and_round(d, step, look, L, cap, who, prev, ext):
    """what to write when a part turns out of its close-up: a zoom that keeps its whole round in the circle, tried; else words"""
    for z in (0.7, 0.55, 0.45, 0.35):
        if z >= L.get("zoom", 1.0):
            continue
        ask = dict(L, zoom=z)
        v, _, bad = solve(d, caption_order(d, look, cap), dict({k: q for k, q in ask.items() if k not in ("look", "caption")}, caption=cap, _zone=(step or {}).get("zone") or []), prev, ext)
        if v and not bad and not turned_away(d, step, v, [who]) and proven(d, step, look, ask, prev, ext):
            return "\"zoom\": %g in this step's lens keeps its whole round in the circle (the build tried it)" % z
    return "Look at what stays in its place (the middle that it turns about, the wheel it sits on), and name that first in the caption"


def subject_shapes(d, look):
    return [(p["id"], sh) for p in d.get("parts", []) for sh in p.get("shapes", []) if p["id"] in look or sh.get("name") in look]


def moment_checks(d, step, look, state, cap=""):
    """what the circle cannot show at this step's moment: a glowing part that is cold, a liquid that is still"""
    out = []
    held = set(holds(step))
    mo = d.get("motion") or {}
    shapes = subject_shapes(d, look)
    gby = (mo.get("glow") or {}).get("by")
    if gby and any(glows(d, sh) for _, sh in shapes):
        v, t = state.get(gby, 0.0), rise_time(d, gby, None, held)
        if v < 0.5:
            out.append(("cold", "the glowing part is the subject, but %s is %.0f%% at this step's setting, so it does not glow" % (gby, v * 100),
                        "Hold it for this step: \"hold\": {\"%s\": 1}." % gby))
        elif t > 4 and gby not in held:
            out.append(("cold", "the glowing part is the subject, but %s takes about %.0f s to come up, so the step may show it cold" % (gby, t * 2),
                        "Hold it for this step: \"hold\": {\"%s\": 1}." % gby))
    for pid, sh in shapes:
        if sh.get("type") != "contents":
            continue
        mv = [sh.get("motion")] if isinstance(sh.get("motion"), str) else list(sh.get("motion") or ["still"])
        if not any(x in ("vortex", "circulate", "boil") for x in mv):
            continue
        boiling = bool(set(caption_head(cap)) & MOTION_WORDS["boil"]) or not any(x in ("vortex", "circulate") for x in mv)
        drivers = ([sh.get("bubbles") or sh.get("by")] if "boil" in mv else []) + ([sh.get("by")] if any(x in ("vortex", "circulate") for x in mv) else [])
        q = drivers[0] if boiling else drivers[-1]
        v = max(state.get(x, 0.0) for x in drivers) if not boiling else state.get(q, 0.0)
        t = rise_time(d, q, None, held)
        if v < 0.1:
            out.append(("still", "the liquid is the subject, but %s is %.0f%% at this step's setting, so nothing in it moves" % (q, v * 100),
                        "Hold it for this step: \"hold\": {\"%s\": 1}." % q))
        elif t > 4 and q not in held:
            out.append(("still", "the liquid is the subject, but %s takes about %.0f s to come up, so the step may show it still" % (q, t * 2),
                        "Hold it for this step: \"hold\": {\"%s\": %s}." % (q, "1" if boiling else "0.5")))
    return out


def fluid_marks(d, view, shapes, state):
    """marks for a liquid at this moment: convection loops in its section, bubbles and steam rising when it boils"""
    E = OL.loc(*view["eye"])
    phe = math.degrees(math.atan2(E[0], E[2]))
    F = OL.Frame(d)
    marks = []
    for pid, sh in shapes:
        if sh.get("type") != "contents":
            continue
        mv = [sh.get("motion")] if isinstance(sh.get("motion"), str) else list(sh.get("motion") or ["still"])
        lv = sh["level"] if not isinstance(sh["level"], dict) else max(sh["level"]["from"], sh["level"]["to"])
        s0, H = sh["from"], lv - sh["from"]
        R = F.radius({"wall": sh["wall"]}, s0 + 0.5 * H)
        by = sh.get("by")
        warm = sh.get("warm") and state.get(sh["warm"], 0) > 0.3
        if "circulate" in mv and state.get(by, 0) > 0.1:
            up_mid = bool(sh.get("reverse"))
            for side in (90, -90):
                a = round(phe + side, 1)
                rc, rw, sc_, sh_ = 0.45 * R, 0.3 * R, s0 + 0.48 * H, 0.36 * H   # an oval loop in the section
                loop = []
                for k in range(13):
                    a_ = 2 * math.pi * k / 12 * (1 if up_mid else -1) + math.pi
                    loop.append([rc + rw * math.cos(a_), sc_ - sh_ * math.sin(a_) * (1 if up_mid else -1)])
                marks.append({"type": "flow", "kind": "hot" if warm else "liquid", "points": [[round(r, 3), round(s_, 3), a] for r, s_ in loop],
                              "dots": 5, "arrow": True, "rate": by})
        boiling = "boil" in mv and state.get(sh.get("bubbles") or by, 0) > 0.3
        if boiling:
            marks = [m for m in marks if m.get("kind") != "hot" or len(m["points"]) < 13][:1]   # boiling: the bubbles and steam lead
            q = sh.get("bubbles") or by
            top = max(x[0] for x in (d.get("walls") or {}).get(sh["wall"], [[lv, 0]]))
            pts = [[round(0.3 * R, 3), round(s0 + H * f_, 3), round(phe, 1)] for f_ in (0.05, 0.3, 0.55, 0.8, 1.0)]
            if top > lv + 0.05 * H:
                pts.append([round(0.25 * R, 3), round(lv + 0.7 * (top - lv), 3), round(phe, 1)])
            marks.insert(0, {"type": "flow", "kind": "hot", "points": pts, "dots": 4, "arrow": True, "rate": q})
        if "vortex" in mv and not marks and state.get(by, 0) > 0.1:
            pts = [[round(F.radius({"wall": sh["wall"]}, s0 + H * fs) * 0.6, 3), round(s0 + H * fs, 3), round(phe + da, 1)] for fs, da in ((0.75, -50), (0.55, -10), (0.35, 30))]
            marks.append({"type": "flow", "kind": "liquid", "points": pts, "dots": 4, "arrow": True, "rate": by})
    return marks[:3]


def move_marks(d, view, parts, step=None):
    """the way a moving part goes, drawn as a red track of dots from one position to the other"""
    with MV.resting(d):
        marks = _move_marks(d, view, parts)
    ends = lambda s: [step_state(d, {"hold": dict(s.get("hold") or {}, **({s["sweep"]["of"]: s["sweep"][e]} if s.get("sweep") else {}))}) for e in ("from", "to")]
    i = next((n for n, s in enumerate(d.get("steps") or []) if s is step), 0)
    for k in marks if step else ():         # where the step brings the part back, the arrow points back: over its own sweep, else since the step before
        a, b = ends(step)
        if not step.get("sweep") and i:
            a = ends(d["steps"][i - 1])[1]
        if b.get(k["rate"], 0.0) < a.get(k["rate"], 0.0) - 1e-6:
            k["points"].reverse()
    return marks


def _move_marks(d, view, parts):
    marks = []
    for p in d.get("parts", []):
        mv = p.get("move")
        if p["id"] not in parts or not mv:
            continue
        if "line" in mv or "way" in mv:        # placed by x, y and z: the way its farthest point goes, or its middle
            pts = OL.sample_parts({"walls": d.get("walls"), "parts": [p]}, 0.15, 12, solid=True)
            if pts:
                far = min(1.0, 300 / max(abs(mv.get("turn") or 0), 1e-9))      # (of a part that goes round more than once, the beginning of its way)
                c = max((q[:3] for q in pts), key=lambda q: math.dist(MV.at(MV.free_pose(mv, far), q), q)) if mv.get("turn") else tuple(sum(q[k] for q in pts) / len(pts) for k in range(3))
                track = [_polar(MV.at(MV.free_pose(mv, far * i / 8), c)) for i in range(9)]
                marks.append({"type": "flow", "kind": "move", "points": track, "dots": 3, "arrow": True, "rate": mv["by"]})
            continue
        if not mv.get("turn") and mv.get("shift"):   # a shift: a short straight track outward or along
            pts = OL.sample_parts({"walls": d.get("walls"), "parts": [p]}, 0.15, 12, solid=True)
            if pts:
                c = [sum(q[k] for q in pts) / len(pts) for k in range(3)]
                r0, s0_, ph0 = math.hypot(c[0], c[2]), c[1], math.degrees(math.atan2(c[0], c[2]))
                dr, ds = mv["shift"]
                track = [[round(r0 + dr * f * 1.6, 3), round(s0_ + ds * f * 1.6, 3), round(ph0, 1)] for f in (-0.2, 0.4, 1.0)]
                marks.append({"type": "flow", "kind": "move", "points": track, "dots": 2, "arrow": True, "rate": mv["by"]})
            continue
        if not mv.get("turn"):
            continue
        pts = OL.sample_parts({"walls": d.get("walls"), "parts": [p]}, 0.15, 12, solid=True)
        if not pts:
            continue
        F = OL.Frame(d)
        pv = F.point(mv.get("pivot") or [0, 0, 0])
        P0 = OL.loc(*pv)
        ph = math.radians(pv[2])
        ax = {"axial": (0, 1, 0), "radial": (math.sin(ph), 0, math.cos(ph))}.get(mv.get("axis", "round"), (math.cos(ph), 0, -math.sin(ph)))
        far = max(pts, key=lambda q: math.dist(q[:3], P0))
        v = [far[k] - P0[k] for k in range(3)]
        track = []
        for i in range(5):
            a = math.radians(mv["turn"]) * i / 4
            c, s_ = math.cos(a), math.sin(a)
            dt = _dot(ax, v)
            cr = _cross(ax, v)
            w = [v[k] * c + cr[k] * s_ + ax[k] * dt * (1 - c) for k in range(3)]
            q = [P0[k] + w[k] * 1.15 for k in range(3)]
            track.append([round(math.hypot(q[0], q[2]), 3), round(q[1], 3), round(math.degrees(math.atan2(q[0], q[2])), 1)])
        marks.append({"type": "flow", "kind": "move", "points": track, "dots": 3, "arrow": True, "rate": mv["by"]})
    return marks


def same_picture(a, b):
    """two close-ups that would look the same: the same eye, aim, shapes and marks"""
    if not (isinstance(a, dict) and isinstance(b, dict)):
        return False
    close = lambda x, y: all(abs(float(x[k]) - float(y[k])) < 0.02 * max(1.0, abs(float(y[k]))) for k in range(3))
    try:
        return (close(a["eye"], b["eye"]) and close(a["at"], b["at"]) and sorted(json_key(x) for x in a.get("show", [])) == sorted(json_key(x) for x in b.get("show", []))
                and sorted((m.get("type"), m.get("kind")) for m in a.get("marks") or []) == sorted((m.get("type"), m.get("kind")) for m in b.get("marks") or []))
    except (KeyError, TypeError, ValueError, IndexError):
        return False


def json_key(x):
    return repr(sorted(x.items())) if isinstance(x, dict) else repr(x)



def flow_named(d, step, cap, marks, view=None):
    """the caption names a flow of the step (water, air, steam) but no flow is drawn in the circle"""
    head = caption_head(cap)
    view = view or (step or {}).get("lens") or {}
    if "eye" not in view:
        return None
    flows = {f.get("id"): f for f in d.get("flows") or []}
    words = set()
    for z in (step or {}).get("flows") or []:
        f = flows.get(z.get("flow"))
        if f:
            words |= set(words_of(f.get("id"))) | FLOW_WORDS.get(f.get("kind"), FLOW_WORDS["cold"] | FLOW_WORDS["hot"])
    subj = vocab(d, set((step or {}).get("zone") or []), None)
    named = head[0] if head and head[0] in words else (next((w for w in head[1:] if w in words and w not in ("flow", "stream", "hot", "cold", "warm", "cool")), None) if head and head[0] not in subj else None)
    if named and d.get("_free") and named in vocab(d, {p["id"] for p in d["parts"]}, None):
        return None         # (a wire is a thing here, whatever flows in it)
    if named and not any(m.get("type") == "flow" and flow_span(d, view, m.get("points") or []) >= 0.35 for m in marks or []):
        return ("its caption names the %s, but the circle shows no flow of it across the view" % named, "Look at the part the flow passes through, or give the close-up a flow mark (marks).")
    return None


def caption_order(d, look, cap):
    """the look list with the part the caption names first (so the view frames it)"""
    head = caption_head(cap)
    if not head or len(look) < 2:
        return list(look)
    first = [x for x in look if set(head) & vocab(d, {x}, None)]
    return first + [x for x in look if x not in first]



def in_circle(d, view, pts):
    """how many of these [r, s, phi] points the close-up's circle shows"""
    F = OL.Frame(d)
    E, T = OL.loc(*F.point(view["eye"])), OL.loc(*F.point(view["at"]))
    f = _n((T[0] - E[0], T[1] - E[1], T[2] - E[2]))
    up = (0.0, 1.0, 0.0) if abs(f[1]) < 0.95 else (1.0, 0.0, 0.0)
    r = _n(_cross(f, up))
    u = _cross(r, f)
    t = math.tan(math.radians(view.get("fov", FOV)) / 2)
    n = 0
    for q in pts:
        try:
            P = OL.loc(*F.point(q))
        except (TypeError, ValueError, KeyError, IndexError):
            continue
        v = (P[0] - E[0], P[1] - E[1], P[2] - E[2])
        z = _dot(v, f)
        if z > 1e-6 and (_dot(v, r) / z / t) ** 2 + (_dot(v, u) / z / t) ** 2 <= 0.9:
            n += 1
    return n


def judge(src, built):
    """the gate's verdict on every close-up of a built page: [(reasons, measures)] per step. src is the subject file
    (its looks, captions and holds), built the page's data (its views and marks)"""
    out = []
    prev = None
    for i, bst in enumerate(built.get("steps") or []):
        sst = (src.get("steps") or [])[i] if i < len(src.get("steps") or []) else {}
        L = sst.get("lens") if isinstance(sst.get("lens"), dict) else {}
        look = list(L.get("look") or sst.get("zone") or bst.get("zone") or [])
        view = bst.get("lens") or {}
        cap = view.get("caption", "")
        try:
            m = measure_view(built, view, set(look) | set(bst.get("zone") or []) if not L.get("look") else set(look))
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            m = {"share": 0, "unob": 0, "crop": 1, "ratio": 0, "parts": 0, "depth": 0, "context": 0, "seen": 0}
        reasons = list(gate_fails(m))
        c = caption_check(src, sst, look, cap)
        if c:
            reasons.append(("caption", c[0]))
        f = flow_named(built, bst, cap, view.get("marks"), view)
        if f:
            reasons.append(("flow", f[0]))
        for r in moment_checks(src, sst, look, step_state(src, sst), cap):
            reasons.append((r[0], r[1]))
        reasons += more_checks(src, sst, look, cap, view, m, built)
        if prev is not None and same_picture(view, prev[0]):
            reasons.append(("same", "the same picture as the step before"))
        prev = (view, holds(sst))
        out.append((reasons, m))
    return out


STUFF = {"food", "fruit", "ice", "drink", "coffee", "tea", "juice", "milk", "soup", "oil", "smoke", "dust", "dirt", "hair", "paper", "bread", "toast",
         "grain", "bean", "nut", "seed", "flour", "dough", "sugar", "salt", "sauce", "batter", "cream", "wax", "ink", "thread", "yarn", "cloth"}
ACTION = {"click", "snap", "flip", "pop", "trip", "flex", "bend", "tilt", "open", "close", "shut", "lift"}


def said_to_act(cap):
    """the words of a caption that say something moves at this moment: "the switch clicks", "the flap closing". The plain form
    is a state or another word altogether ("coils close to the magnets", "the gearbox, cut open", "the open valve")"""
    out = set()
    if not LA.english():
        return out
    W = re.findall(r"[a-z]+", str(cap).lower())
    for i, w in enumerate(W):
        if w.endswith("s") and _stem(w) in ACTION and i and W[i - 1] not in ("the", "a", "its", "and", "of", "two", "three", "with"):
            out.add(w)
        elif w.endswith("ing") and w != "opening" and ({w[:-3], w[:-3] + "e", w[:-4]} & ACTION):
            out.add(w)
    return out


def named_share(d, step, look, cap, m, built=None):
    """the share of the circle the part the caption names covers (None when the caption names no single part)"""
    head = caption_head(cap)
    keys, more = m.get("keys") or {}, m.get("through") or {}
    if not head or not keys or not LA.english():
        return None
    for p in d.get("parts", []):
        if p["id"] not in look:
            continue
        if head[0] in set(words_of(p["id"])) | set(words_of(p.get("name", ""))) | {w for sh in p.get("shapes", []) for w in words_of(sh.get("name", "")) if not re.match(r"^%s-\d+$" % re.escape(p["id"]), sh.get("name", ""))}:
            bp = next((q for q in (built or d).get("parts", []) if q.get("id") == p["id"]), p)
            names = {sh.get("name") for sh in bp.get("shapes", [])} - {None}
            n = sum(v for part in (keys, more) for k, v in part.items() if k.split("#")[0] in names or k.split("-pieces")[0] in names)
            return n / (math.pi * (GRID / 2) ** 2)
    return None


def more_checks(src, sst, look, cap, view, m, built):
    """what the circle misses that the caption promises: the named part too small to see, a liquid that shows no
    movement, a part that clicks or snaps but does not move"""
    out = []
    ns = named_share(src, sst, look, cap, m, built)
    if ns is not None and ns < 0.05:
        out.append(("tiny", "the part the caption names covers only %.0f%% of the circle" % (ns * 100)))
    shapes = subject_shapes(src, look)
    moving = [sh for _, sh in shapes if sh.get("type") == "contents" and any(x in ("vortex", "circulate", "boil") for x in ([sh.get("motion")] if isinstance(sh.get("motion"), str) else sh.get("motion") or []))]
    head = set(caption_head(cap))
    liquid_words = {"liquid", "drink", "water", "milk", "juice", "smoothie", "soup", "coffee", "oil"} | MOTION_WORDS["boil"] | MOTION_WORDS["vortex"] | MOTION_WORDS["circulate"]
    state = step_state(src, sst)
    bubbling = any("boil" in ([sh.get("motion")] if isinstance(sh.get("motion"), str) else sh.get("motion") or []) and state.get(sh.get("bubbles") or sh.get("by"), 0) > 0.3 for sh in moving)
    if moving and head & liquid_words and not bubbling and not any(mk.get("type") == "flow" and in_circle(built, view, mk.get("points") or []) >= 2 for mk in view.get("marks") or []):
        out.append(("still", "the liquid is the subject, but nothing in the circle shows it moving"))
    fl = featureless(src, look, cap)
    if fl:
        out.append(("featureless", fl[0]))
    acts = said_to_act(cap)
    if acts:
        parts = {pid for pid, _ in shapes} | set(look)
        moves = any(p.get("move") or any(sh.get("rides") or sh.get("link") for sh in p.get("shapes", [])) for p in src.get("parts", []) if p["id"] in parts)
        if not moves and not any(mk.get("kind") == "move" or mk.get("type") == "turn" for mk in view.get("marks") or []):
            out.append(("action", "the caption says that something moves (\"%s\"), but nothing in the circle does" % sorted(acts)[0]))
    return out



def flow_span(d, view, pts):
    """how far across the circle (0..2, a diameter is 2) the shown stretch of a flow mark runs"""
    F = OL.Frame(d)
    E, T = OL.loc(*F.point(view["eye"])), OL.loc(*F.point(view["at"]))
    f = _n((T[0] - E[0], T[1] - E[1], T[2] - E[2]))
    up = (0.0, 1.0, 0.0) if abs(f[1]) < 0.95 else (1.0, 0.0, 0.0)
    r = _n(_cross(f, up))
    u = _cross(r, f)
    t = math.tan(math.radians(view.get("fov", FOV)) / 2)
    xy = []
    try:
        pts = [list(F.point(q)) for q in pts]
    except (TypeError, ValueError, KeyError, IndexError):
        return 0.0
    for k in range(len(pts) - 1):
        for j in range(6):
            q = [pts[k][i] + (pts[k + 1][i] - pts[k][i]) * j / 6 for i in range(3)]
            P = OL.loc(*q)
            v = (P[0] - E[0], P[1] - E[1], P[2] - E[2])
            z = _dot(v, f)
            if z > 1e-6:
                X, Y = _dot(v, r) / z / t, _dot(v, u) / z / t
                if X * X + Y * Y <= 0.9:
                    xy.append((X, Y))
    if len(xy) < 2:
        return 0.0
    return max(math.dist(a, b) for a in xy for b in xy)



def flow_points(d, step, cap):
    """points along the flow the caption names (its stretch through the subject and out of it), or None"""
    head = caption_head(cap)
    flows = {f.get("id"): f for f in d.get("flows") or []}
    F = OL.Frame(d)
    for z in (step or {}).get("flows") or []:
        f = flows.get(z.get("flow"))
        if not f:
            continue
        words = set(words_of(f.get("id"))) | FLOW_WORDS.get(f.get("kind"), FLOW_WORDS["cold"] | FLOW_WORDS["hot"])
        if not any(w in words for w in head):
            continue
        pts = []
        if "path" in f:
            for q in f["path"]:
                try:
                    pts.append(tuple(OL.loc(*F.point(q))))
                except (TypeError, ValueError, KeyError, IndexError):
                    pass
        elif all(k in f for k in ("from", "to", "inner", "outer")):
            a, b = max(f["from"], z.get("from", -1e9)), min(f["to"], z.get("to", 1e9))
            for k in range(9):
                s_ = a + (b - a) * k / 8
                ri = OL.interp(f["inner"], s_)
                r_ = ri + 0.5 * (OL.interp(f["outer"], s_) - ri)
                for ph in (-60.0, -20.0, 20.0):
                    pts.append(tuple(OL.loc(r_, s_, ph)))
        if pts:
            return pts
    return None


PLAIN = {"box", "cylinder", "cone", "sphere"}
MORE_SHAPE = {"box": "a second, smaller box for its key or button, or a plate with a bevel", "cylinder": "pins (an array of thin cylinders), a rim (a second cylinder), or a knob with notches",
              "cone": "a ring at its base or a second cone", "sphere": "a ring round it or a stem (a cylinder)"}


def featureless(d, look, cap):
    """the close-up's subject is one plain primitive with nothing of its own beside it: at the lens's scale it reads as
    a slab or a disc. Returns (fact, fix) or None"""
    shapes = subject_shapes(d, look)
    if len(shapes) != 1 or shapes[0][1].get("type") not in PLAIN or not shapes[0][1].get("name") in look:
        return None
    pid, sh = shapes[0]
    pts = OL.sample_parts({"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}, 0.2, 16, solid=True)
    if not pts:
        return None
    lo, hi = _bbox(pts)
    c = [(lo[k] + hi[k]) / 2 for k in range(3)]
    size = max(hi[k] - lo[k] for k in range(3)) or 1e-3
    part = next((p for p in d.get("parts", []) if p.get("id") == pid), {})
    for other in part.get("shapes", []):
        if other is sh or other.get("type") in ("revolve",) or other.get("auto"):
            continue
        q = OL.sample_parts({"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [other]}]}, 0.2, 16, solid=True)
        if q and min(math.dist(x[:3], c) for x in q) < 1.2 * size:
            return None   # something of its own beside it (pins on a plug)
    return ("the %s is one plain %s with nothing of its own beside it; at the lens's scale it reads as a featureless %s" % (sh["name"], sh["type"], "slab" if sh["type"] == "box" else "disc"),
            "Give it more shape: %s." % MORE_SHAPE[sh["type"]])
