"""Where the drawing lands on the page, without a browser.

Every primitive that draws is sampled into points in the machine's own frame (x = r sin phi, y = s, z = r cos phi),
densely enough that neighbouring points are a few page px apart, and projected with the page's own camera for the
opening view, each step's view and the turning limits. The validator uses this to keep the drawing 16 px clear of
the page's blocks and labels, and build.py uses it to choose the framing (how large the drawing is drawn).
Shapes are taken closed (the page also checks the cutaway closed). Flows count where a step makes them strong.
"""
import math

import body as BD
import free as FR
import inner as IN
import joint as JT
import mech as MX
import moves as MV
import soft as SF
import tissue as TI

CLEAR = {"glass", "plastic-clear", "clear-tissue", "jelly", "water", "petrol"}       # roles that are truly see-through: they hide nothing
W, H = 1280, 800
FOV = 16.0
OX, OY = -62.0, 70.0
AZ0, EL0 = -25.0, 15.0
TURN = [(-12, -5), (-12, 5), (22, -5), (22, 5)]   # the turning limits, degrees from the base view
# an upright subject (the page's LOOK.viewUp): the axis is vertical, the drawing stands in the middle of the stage
UPRIGHT = {"OX": -20.0, "OY": 70.0, "AZ0": -28.0, "EL0": 14.0, "TURN": [(-14, -4), (-14, 6), (18, -4), (18, 6)]}
ORIENT = {"up": False, "face": None, "seen": None, "both": False, "close": False, "narrow": False}
# a machine with a face shows it: a lying one is seen from three quarters at that end ("start": s = 0, at the left; "end": at
# the right), one that hangs is looked at from below. Each: the base view, and how far it turns (az from, to, el from, to)
FACES = {"start": (-45.0, 13.0, -12, 22, -5, 5), "end": (45.0, 13.0, -22, 12, -5, 5), "below": (-28.0, -16.0, -14, 18, -6, 4)}

# a thing of solids in space may say from where it is looked at: each the base view and how far it turns, lying and standing
FROM = {"right": ((25.0, 15.0, -22, 12, -5, 5), (28.0, 14.0, -18, 14, -4, 6)), "front": ((-9.0, 10.0, -16, 20, -5, 5), (-9.0, 10.0, -16, 20, -4, 6)),
        "above": ((-25.0, 34.0, -12, 22, -5, 5), (-28.0, 32.0, -14, 18, -4, 6))}


def base_now():
    """the base view that is not the usual one, or None"""
    return FACES.get(ORIENT["face"]) or (looked_from(ORIENT["seen"]) if ORIENT["seen"] is not None else None)


def looked_from(v):
    """the base view for `seen`: one of the words, or how many degrees round (and how high); None for the usual one"""
    if isinstance(v, str):
        return FROM[v][ORIENT["up"]] if v in FROM else None
    at = FR.seen_at(v)
    if not at:
        return None
    lo, hi, up = (-16, 20, 6 if ORIENT["up"] else 5) if abs(at[0]) < 15 else (-12, 22, 5) if at[0] < 0 else (-22, 12, 5)
    return (*at, lo, hi, -5, up)


def set_orientation(d):
    ORIENT["up"] = isinstance(d, dict) and d.get("orientation") == "upright"
    v = d.get("view") if isinstance(d, dict) else None
    # an organ that stands is about as wide as it is tall: its labels keep to narrower columns
    ORIENT["narrow"] = ORIENT["up"] and any(isinstance(sh, dict) and sh.get("type") == "body" for p in d.get("parts") or [] if isinstance(p, dict) for sh in p.get("shapes") or [])
    ORIENT["both"] = isinstance(v, dict) and v.get("slots") == "both"
    b = v.get("base") if isinstance(v, dict) else None
    v = d.get("seen") if isinstance(d, dict) else None
    ORIENT["seen"] = v if isinstance(v, str) and v in FROM or v is not None and not isinstance(v, str) and FR.seen_at(v) else next((k for k, f in FROM.items() if isinstance(b, list) and list(f[ORIENT["up"]]) == b), None)
    ORIENT["face"] = next((k for k, f in FACES.items() if isinstance(b, list) and list(f) == b), None)      # (a page that is built already)
    if isinstance(b, list) and len(b) == 6 and ORIENT["seen"] is None and ORIENT["face"] is None:
        ORIENT["seen"] = b[:2]


def P(name):
    f = base_now()
    if f and name in ("AZ0", "EL0"):
        return f[name == "EL0"]
    if f and name == "TURN":
        return [(a, e) for a in f[2:4] for e in f[4:]]
    return UPRIGHT[name] if ORIENT["up"] else {"OX": OX, "OY": OY, "AZ0": AZ0, "EL0": EL0, "TURN": TURN}[name]
FIT = (0.011, 0.012, 0.06, 0.004, 20)             # the runtime eases a large drawing back when it is turned


def interp(tab, s):
    if s <= tab[0][0]:
        return tab[0][1]
    for i in range(1, len(tab)):
        if s <= tab[i][0]:
            a, b = tab[i - 1], tab[i]
            return a[1] + (b[1] - a[1]) * (s - a[0]) / ((b[0] - a[0]) or 1)
    return tab[-1][1]


class Frame:
    def __init__(self, d):
        self.d = d
        self.walls = d.get("walls") or {}

    def radius(self, spec, s):
        if isinstance(spec, (int, float)):
            return float(spec)
        if isinstance(spec, dict):
            if "wall" in spec:
                return interp(self.walls[spec["wall"]], s) + spec.get("add", 0)
            if "between" in spec:
                a = interp(self.walls[spec["between"][0]], s)
                b = interp(self.walls[spec["between"][1]], s)
                return a + (b - a) * spec.get("f", 0.5) + spec.get("add", 0)
        return 0.0

    def point(self, p):
        return (self.radius(p[0], p[1]), p[1], p[2] if len(p) > 2 else 0)


def loc(r, s, phi_deg):
    a = math.radians(phi_deg)
    return (r * math.sin(a), s, r * math.cos(a))


def rot_y(p, deg):
    a = math.radians(deg)
    c, s_ = math.cos(a), math.sin(a)
    return (p[0] * c + p[2] * s_, p[1], -p[0] * s_ + p[2] * c)


def spot(F, a):
    """a point [r, s, phi] in the machine's own frame; one on a moving body ([r, s, phi, body], where it is on the opening
    page) goes with it to the crank angle in hand; one on a part that moves between two positions goes with that part"""
    p = loc(*F.point(a))
    if len(a) > 3 and str(a[3]).startswith("move "):
        return F.d["_move"].carry(a[3], p) if F.d.get("_move") else p
    return F.d["_mech"].carry(a[3], p) if len(a) > 3 and F.d.get("_mech") else p


def extent(d):
    """s range and largest radius of the turned shapes and of blades that turn in the open (the runtime sizes its default
    view from these)."""
    if d.get("_ext"):
        return d["_ext"]
    s0, s1, R = None, None, 0.0
    for p in d.get("parts", []):
        for sh in p.get("shapes", []):
            if sh.get("type") == "blades" and sh.get("open"):
                F = Frame(d)
                R = max([R] + [F.radius(sh["tip"], a) for a in (sh["at"] if isinstance(sh["at"], list) else [sh["at"]])])
            if sh.get("type") == "body":
                for l in BD.solid(d, sh).limbs:
                    for q in l.C:
                        r = max(q[1], q[3])
                        s0, s1 = min(q[0][1] - r, q[0][1] - r if s0 is None else s0), max(q[0][1] + r, q[0][1] + r if s1 is None else s1)
                        R = max(R, math.hypot(q[0][0], q[0][2]) + r)
            if sh.get("type") not in ("revolve", "lathe"):
                continue
            for loop in [sh.get("profile") or []] + list(sh.get("holes") or []):
                for q in loop:
                    s0 = q[1] if s0 is None else min(s0, q[1])
                    s1 = q[1] if s1 is None else max(s1, q[1])
                    R = max(R, q[0])
    if s0 is None:
        return (0.0, 10.0, 3.0)
    return (s0, s1, R)


def along(d, sh, pid, at=(0.2, 0.35, 0.5, 0.65, 0.8)):
    """rings of points along the side of a long cylinder, between its two ends"""
    ends = sample_parts({"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}, 1e9, 8)
    n = len(ends) // 2
    return [tuple(ends[k][j] + (ends[n + k][j] - ends[k][j]) * f for j in range(3)) + (pid,) for f in at for k in range(n)]


def auto_distance(ext):
    s0, s1, R = ext
    return 4.023 * max(s1 - s0, 3.4 * R)


def on_its_way(mv, V, step=10.0):
    """these moments of a part placed by x, y and z, with more between them wherever it turns further than `step` degrees from one to
    the next: a long arm reaches out furthest somewhere on its way, and there too the drawing keeps its distance"""
    E, V = mv.get("each") or [mv], sorted(set(V) | {0.0, 1.0})
    out = []
    for a, b in zip(V, V[1:]):
        turn = max((abs(e.get("turn") or 0) * abs(MV.place_of(e, b) - MV.place_of(e, a)) for e in E if "turns" not in e), default=0.0)
        n = max(1, min(36, math.ceil(turn / step)))
        out += [a + (b - a) * i / n for i in range(n)]
    return out + [1.0]


def moved(d, pts, far=None):
    """the same points of every part that moves, where it stands at the end of its move (the page's moverPose). One that
    shifts further than far is also looked at three times on its way: it passes what stands beside its path"""
    F, out = Frame(d), []
    for p in d.get("parts", []):
        mv = p.get("move")
        if not isinstance(mv, dict):
            continue
        if MV.is_free(mv):        # placed by x, y and z
            way, mine = mv.get("way") or (0, 0, 0), [q for q in pts if q[3] == p["id"]]
            for M in [MV.free_pose(mv, f) for f in ([v for v in on_its_way(mv, set(MV.moments(mv, 12)) | {q[0] for q in p.get("fade") or []} | ({i / 24 for i in range(25)} if p.get("fade") else set())) if MV.shows(p, v) >= 0.3] if "each" in mv else on_its_way(mv, (0.25, 0.5, 0.75) if far and math.hypot(*way) > far else ())[1:])] + MV.swept(mv):
                out += [MV.at(M, q) + (q[3],) for q in mine]
            continue
        r, s, ph = F.point(mv.get("pivot") or [0, 0, 0])
        o, a = loc(r, s, ph), math.radians(ph)
        ax = {"axial": (0.0, 1.0, 0.0), "radial": (math.sin(a), 0.0, math.cos(a))}.get(mv.get("axis"), (math.cos(a), 0.0, -math.sin(a)))
        up, along = mv.get("shift") or (0, 0)
        mine = [q for q in pts if q[3] == p["id"]]
        for f in (0.25, 0.5, 0.75, 1.0) if far and math.hypot(up, along) > far else (1.0,):
            t = math.radians((mv.get("turn") or 0) * f)
            c, n = math.cos(t), math.sin(t)
            for q in mine:
                v = [q[k] - o[k] for k in range(3)]
                w = MX.cross(ax, v)
                d_ = sum(ax[k] * v[k] for k in range(3))
                e = [v[k] * c + w[k] * n + ax[k] * d_ * (1 - c) + o[k] for k in range(3)]
                out.append((e[0] + up * f * math.sin(a), e[1] + along * f, e[2] + up * f * math.cos(a), q[3]))
    return out


def sample_parts(d, step_len, n_round, solid=False, sweep=False, outline=False):
    """Points of every drawing primitive: [(x, y, z, part id), ...]. step_len: the largest gap along a line (in the
    subject's units); n_round: samples round the axis for turned surfaces. sweep: a part that a crank moves is sampled
    everywhere it goes in one cycle, not only where it stands. outline: for the page's outline, where a wide disc (a fan's
    foot) has to be round."""
    F = Frame(d)
    out = []
    add = out.append

    def ring(r, s, pid, n=None):
        n = n or n_round
        for k in range(n):
            a = 2 * math.pi * k / n
            add((r * math.sin(a), s, r * math.cos(a), pid))

    def line(pts):
        res = []
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            L = math.dist(a[:2], b[:2]) if len(a) == 2 else math.dist(a, b)
            m = max(1, int(math.ceil(L / step_len)))
            for j in range(m):
                t = j / m
                res.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(len(a))))
        res.append(tuple(pts[-1]))
        return res

    def small(dsh, phi_extra, pid):
        """corners of a small placed shape, after its own axis, tilt, turn, offset and place."""
        sh = dsh.get("shape")
        lift = 0.0
        if dsh.get("anchor") == "base":
            lift = (dsh["size"][1] if sh == "box" else dsh.get("length", 0)) / 2
        if sh == "box":
            sx, sy, sz = (v / 2 for v in dsh["size"])
            pts = [(x, y + lift, z) for x in (-sx, sx) for y in (-sy, sy) for z in (-sz, sz)]
        elif sh == "sphere":
            r = dsh["radius"]
            pts = [(r * math.sin(a) * math.cos(b), r * math.cos(a), r * math.sin(a) * math.sin(b)) for a in (0.0, 0.8, 1.57, 2.35, 3.14) for b in (0, 1.57, 3.14, 4.71)]
        else:
            rr = dsh["radius"] if isinstance(dsh["radius"], list) else [dsh["radius"], 0 if sh == "cone" else dsh["radius"]]
            L = dsh["length"] / 2
            pts = []
            n = 24 if outline and max(rr) > 4 * step_len else 8
            for y, r in ((L + lift, rr[0]), (-L + lift, rr[1])):
                for k in range(n):
                    a = 2 * math.pi * k / n
                    pts.append((r * math.cos(a), y, r * math.sin(a)))
        ax = dsh.get("axis")
        res = []
        r0 = F.radius(dsh["at"][0], dsh["at"][1])
        for (x, y, z) in pts:
            if ax == "radial":
                y, z = -z, y
            elif ax == "round":
                x, y = -y, x
            if dsh.get("tilt"):
                a = math.radians(-dsh["tilt"])
                y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
            if dsh.get("turn"):
                a = math.radians(dsh["turn"])
                x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
            z += dsh.get("offset", 0)
            p = rot_y((x, y + dsh["at"][1], z + r0), (dsh["at"][2] if len(dsh["at"]) > 2 else 0) + phi_extra)
            res.append(p)
        return res

    for part in d.get("parts", []):
        pid = part.get("id")
        for sh in [x for s_ in part.get("shapes", []) for x in (TI.stand_in(s_) if s_.get("type") in ("folds", "threads") else (s_,))]:
            t = sh.get("type")
            n_before = len(out)
            if outline and (sh.get("_in") or t in ("vessels", "units", "inlay")):       # they lie on or in a wall that is sampled itself
                continue
            if t in ("body", "hollow", "valve"):
                if t != "hollow" or not outline:
                    for q in BD.stand_in(d, sh) if t == "valve" else BD.points(d, sh, step_len):
                        add(q + (pid,))
                t = None
            elif t == "inlay":
                for q in IN.points(d, sh, step_len):
                    add(q + (pid,))
                t = None
            if outline and sh.get("flesh"):
                for q in JT.trunk_points(sh) if sh.get("trunk") else []:
                    add(q + (pid,))
                sh = JT.widest(sh)
            if sh.get("tied") and sh.get("_ends"):
                sh = JT.now(sh)
            if t in ("vessels", "units"):
                for q in TI.points(sh, solid):
                    add(q + (pid,))
                t = None
            if t == "pool":          # water in a tank, half full: its outer side and its surface
                up = lambda r, h: math.acos(max(-1.0, min(1.0, -h / r))) if r > 1e-6 else 0.0
                rad = lambda x, s: 0.0 if x is None else F.radius(x if not isinstance(x, str) else {"wall": x}, s)
                n = max(3, int((sh["to"] - sh["from"]) / step_len))
                ss = [sh["from"] + (sh["to"] - sh["from"]) * i / n for i in range(n + 1)]
                big = max(rad(sh["outer"], s) for s in ss)
                h = (sh.get("low", -big) + sh.get("high", big)) / 2
                for s in ss:
                    ro, ri = rad(sh["outer"], s), rad(sh.get("inner"), s)
                    a = up(ro, h)
                    for j in range(25):
                        q = a * (j / 12 - 1)
                        add((ro * math.cos(q), s, -ro * math.sin(q), pid))
                    zo = math.sqrt(max(0.0, ro * ro - h * h)) if ro > abs(h) else 0.0
                    zi = min(zo, math.sqrt(max(0.0, ri * ri - h * h)) if ri > abs(h) else 0.0)
                    for j in range(7):
                        z = zi + (zo - zi) * j / 6
                        for sg in (1, -1):
                            add((-h, s, sg * z, pid))
            elif t == "charge" and not sh.get("_mech"):
                lo, hi = MV.room_of(sh)
                for i in range(5):
                    ring(sh["r"], lo + (hi - lo) * i / 4, pid, 24)
            elif t in ("gear", "cam", "roller", "charge", "spark"):
                m, key = sh["_mech"]
                if t in ("gear", "cam"):
                    rim = MX.rim_of(m, sh, 72)
                    for w in (sh["s"] - sh["thickness"] / 2, sh["s"] + sh["thickness"] / 2):
                        for f in (1.0, 0.75, 0.5) if solid else (1.0,):
                            for x, z in rim:
                                add((x * f, w, z * f, pid))
                elif t == "roller":
                    for p in small(MX.roller_of(m, sh), 0, pid):
                        add((p[0], p[1], p[2], pid))
                elif t == "charge":
                    lo, hi = MX.frozen(sh)
                    for i in range(5):
                        ring(sh["r"], lo + (hi - lo) * i / 4, pid, 24)
                else:
                    q = loc(*F.point(sh["at"]))
                    for a in range(8):
                        add((q[0] + 0.5 * sh["size"] * math.cos(a * math.pi / 4), q[1] + 0.5 * sh["size"] * math.sin(a * math.pi / 4), q[2], pid))
            elif t in ("revolve", "lathe"):
                loops = [sh["profile"]] + list(sh.get("holes") or [])
                if sh.get("swells") and (outline or sweep):      # room for it at both ends of its way
                    loops += [sh["swells"].get("from", sh["profile"]), sh["swells"]["to"]]
                for loop in loops:
                    pts = [(q[0], q[1]) for q in loop]
                    if t == "revolve":
                        pts = pts + [pts[0]]
                    for (r, s) in line(pts):
                        if r > 1e-6:
                            ring(r, s, pid, max(8, int(n_round * min(1.0, 0.25 + r / max(1e-6, extent(d)[2])))))
            elif t == "solid":
                for q in FR.cloud(FR.now(sh), step_len, 3 if outline else 1):
                    add(q + (pid,))
            elif t == "blades":
                ats = sh["at"] if isinstance(sh["at"], list) else [sh["at"]]
                for k, s in enumerate(ats):
                    ch = sh["chord"][1] if isinstance(sh["chord"], list) else sh["chord"] + sh.get("chordStep", 0) * k
                    for ds in () if outline and sh.get("open") else (-ch / 2, 0, ch / 2):
                        ring(F.radius(sh["tip"], s + ds), s + ds, pid)
                    if outline and sh.get("open"):      # no casing hides the turning blades: they need the whole disc they sweep
                        r0, r1, c0 = F.radius(sh["hub"], s), F.radius(sh["tip"], s), sh["chord"][0] if isinstance(sh["chord"], list) else ch
                        nr = max(4, int(math.ceil((r1 - r0) / step_len)))
                        for j in range(1, nr + 1):
                            v = j / nr
                            w = 0.5 * (c0 + (ch - c0) * v) * math.cos(math.radians(sh["stagger"][0] + (sh["stagger"][1] - sh["stagger"][0]) * v))
                            for f in (-1, 0, 1):
                                ring(r0 + (r1 - r0) * v, s + sh.get("sweep", 0) * v + f * w, pid)
                    if solid:   # the blades themselves, root to tip across the chord (for the lens check)
                        st = sh["stagger"][1] if isinstance(sh["stagger"], list) else sh["stagger"]
                        for bb in range(int(sh["count"])):
                            a0 = 360.0 * bb / sh["count"] + sh.get("phase", 0)
                            r0, r1 = F.radius(sh["hub"], s), F.radius(sh["tip"], s)
                            nr = max(2, int((r1 - r0) / step_len))
                            for j in range(nr + 1):
                                r, ac = r0 + (r1 - r0) * j / nr, a0 + sh.get("curve", 0) * j / nr
                                for ds in (-ch / 2, -ch / 4, 0, ch / 4, ch / 2):
                                    q = loc(r, s + ds * math.cos(math.radians(st)), ac + math.degrees(ds * math.sin(math.radians(st)) / max(r, 1e-6)))
                                    add((q[0], q[1], q[2], pid))
            elif t == "array":
                n, a0, a1, ph = sh["count"], sh.get("from", 0), sh.get("to", 360), sh.get("phase", 0)
                for k in range(n):
                    ang = a0 + (a1 - a0) * (k + ph) / n
                    for dsh in sh["shapes"]:
                        for p in small(dsh, ang, pid):
                            add((p[0], p[1], p[2], pid))
            elif t in ("box", "cylinder", "cone", "sphere"):
                dsh = dict(sh)
                dsh["shape"] = t
                for p in small(dsh, 0, pid):
                    add((p[0], p[1], p[2], pid))
            elif t == "port":
                a = math.radians(sh["phi"])
                o, x = (math.sin(a), 0.0, math.cos(a)), (math.cos(a), 0.0, -math.sin(a))
                fl = sh.get("flange") or {}
                import expand as EX
                host = EX.find(d, sh["on"])
                h = EX.hits(host["profile"], sh["s"]) if host else []
                u0, u1, ro = (h[0] if h else 0.5 * sh["reach"]), sh["reach"], sh["radius"]
                f = sh.get("fillet", 0.35 * ro)
                rows = [(u0, ro + f), (u0 + 0.3 * f, ro + 0.35 * f), (u0 + f, ro)]
                m = max(1, int(math.ceil((u1 - u0) / step_len)))
                rows += [(u0 + f + (u1 - u0 - f) * i / m, ro) for i in range(1, m + 1)]
                if fl:
                    rows += [(u1 - fl["thick"], fl["radius"]), (u1, fl["radius"]), (u1 + 0.5 * fl["thick"], fl["radius"])]   # with its bolts
                rows += [(u1, 0.6 * ro)]
                for u, r in rows:
                    for k in range(max(12, n_round // 2)):
                        b = 2 * math.pi * k / max(12, n_round // 2)
                        c, y = r * math.cos(b), r * math.sin(b)
                        add((o[0] * u + x[0] * c, sh["s"] + y, o[2] * u + x[2] * c, pid))
            elif t == "ring":
                rr = F.radius(sh["r"], sh["s"])
                ring(rr + sh["thickness"], sh["s"], pid)
            elif t == "tube":
                p = sh["path"]
                if isinstance(p, list):
                    pts = [F.point(q) for q in p]
                else:
                    pts, s = [], p["from"]
                    while s <= p["to"] + 1e-6:
                        r = interp(F.walls[p["along"]], s) + p.get("lift", 0)
                        if "under" in p:
                            r = min(r, F.radius(p["under"], s))
                        pts.append((r, s, p["phi"]))
                        s += p["step"]
                for i in range(1, len(pts)):
                    a, b = pts[i - 1], pts[i]
                    while b[2] - a[2] > 180:
                        b = (b[0], b[1], b[2] - 360)
                    while b[2] - a[2] < -180:
                        b = (b[0], b[1], b[2] + 360)
                    pts[i] = b
                if sh.get("bore") and not sh.get("radii"):      # a wide pipe: all round it, not only along its outer side
                    mid = line([loc(*q) for q in pts])
                    for i, q in enumerate(mid):
                        a, b = mid[max(0, i - 1)], mid[min(len(mid) - 1, i + 1)]
                        t = [b[k] - a[k] for k in range(3)]
                        L = math.sqrt(sum(v * v for v in t)) or 1
                        t = [v / L for v in t]
                        e = (0.0, 0.0, 1.0) if abs(t[2]) < 0.8 else (1.0, 0.0, 0.0)
                        u = MX.cross(t, e)
                        L = math.sqrt(sum(v * v for v in u))
                        u = [v / L for v in u]
                        w = MX.cross(t, u)
                        for j in range(12):
                            c, s_ = sh["radius"] * math.cos(j * math.pi / 6), sh["radius"] * math.sin(j * math.pi / 6)
                            add(tuple(q[k] + c * u[k] + s_ * w[k] for k in range(3)) + (pid,))
                elif sh.get("radii"):        # a limb: thicker and thinner along its line, all round it
                    for _, r in SF.rings(F, sh, step_len):
                        for p_ in r:
                            add(p_ + (pid,))
                else:
                    xyz = [loc(q[0] + sh["radius"], q[1], q[2]) for q in pts]
                    for q in line(xyz):
                        add((q[0], q[1], q[2], pid))
            elif t == "coil":
                n = max(24, int(sh["turns"] * 28))
                c0, c1 = MX.frozen(sh) if sh.get("squeeze") and sh.get("_mech") else MV.ends_of(sh)
                ways, o = [(c0, c1)], loc(sh["at"][0], 0.0, sh["at"][1]) if sh.get("at") else (0.0, 0.0, 0.0)
                if sweep and sh.get("held"):        # tied to a moving part: also as long as that part draws it
                    by = next(p["move"]["shift"][1] for p in d["parts"] if p["id"] == sh["squeeze"])
                    ways.append((c0, c1 + by) if sh["held"] == "to" else (c0 + by, c1))
                for c0, c1 in ways:
                    for i in range(n + 1):
                        u = i / n
                        s = c0 + (c1 - c0) * u
                        q = loc(F.radius(sh["r"], s) + sh["wire"], s, sh.get("phase", 0) + 360 * sh["turns"] * u)
                        add((q[0] + o[0], q[1], q[2] + o[2], pid))
            elif t == "plate":
                ph = math.radians(sh.get("phi", 0))
                sn, cs = math.sin(ph), math.cos(ph)
                th = sh["thickness"] / 2
                outline = [tuple(q) for q in sh["outline"]] + [tuple(sh["outline"][0])]
                rim = line(outline)
                for h in sh.get("holes") or []:
                    rim += line([tuple(q) for q in h] + [tuple(h[0])])
                for (u, v) in rim:
                    nw = 1 if sh.get("plane", "side") == "side" else max(1, int(math.ceil(2 * th / step_len)))
                    for w in [-th + 2 * th * k / nw for k in range(nw + 1)]:
                        if sh.get("plane", "side") == "side":
                            add((v * sn + w * cs, u, v * cs - w * sn, pid))
                        else:
                            add((cs * u + sn * v, sh.get("s", 0) - w, -sn * u + cs * v, pid))
            elif t == "loft":
                st = sh["sections"]
                for k in range(len(st) - 1):
                    A, B = st[k], st[k + 1]
                    m = max(1, int(math.ceil(abs(B["s"] - A["s"]) / step_len)))
                    for j in range(m + 1):
                        u = j / m
                        e = u * u * (3 - 2 * u)
                        s = A["s"] + (B["s"] - A["s"]) * u
                        w = A["w"] + (B["w"] - A["w"]) * e
                        h = A["h"] + (B["h"] - A["h"]) * e
                        rd = A.get("round", 1) + (B.get("round", 1) - A.get("round", 1)) * e
                        ex = 2 / (2 + (1 - rd) * 6)   # the same superellipse as the page: round 1 an ellipse, 0 a slot
                        for kk in range(n_round // 2):
                            a = 2 * math.pi * kk / (n_round // 2)
                            sa, ca = math.sin(a), math.cos(a)
                            add((-h * math.copysign(abs(sa) ** ex, sa), s, w * math.copysign(abs(ca) ** ex, ca), pid))
            elif t == "flame":
                for k in range(sh["count"]):
                    ang = 360 * (k + sh.get("phase", 0.5)) / sh["count"]
                    for (r, s) in ((sh["r"] + sh["outer"][1], sh["s"]), (sh["r"] - sh["outer"][1], sh["s"]), (sh["r"], sh["s"] + sh["outer"][2])):
                        q = loc(r, s, ang)
                        add((q[0], q[1], q[2], pid))
            elif t == "contents":
                lv = sh["level"] if not isinstance(sh["level"], dict) else max(sh["level"]["from"], sh["level"]["to"])
                y = sh["from"]
                while y <= lv:
                    ring(max(0.0, F.radius({"wall": sh["wall"]}, y)), y, pid)
                    y += step_len
                ring(max(0.0, F.radius({"wall": sh["wall"]}, lv)), lv, pid)
            elif t == "knife":
                dih = sh.get("dihedral") or [0]
                for k in range(int(sh["count"])):
                    a = math.radians(dih[k % len(dih)])
                    for f in (0.15, 0.5, 1.0):
                        q = loc(sh["length"] * f * math.cos(a), sh["at"] + sh["length"] * f * math.sin(a), 360.0 * k / sh["count"])
                        add((q[0], q[1], q[2], pid))
            elif t == "toothed":
                for y in (sh["s"] - sh["thickness"] / 2, sh["s"] + sh["thickness"] / 2):
                    ring(sh["r"], y, pid)
            elif t in ("knob", "spout"):
                dsh = dict(sh, shape="cylinder", radius=sh.get("radius", sh.get("width", 0) / 2), axis=sh.get("axis", "radial"), **({"anchor": "base"} if t == "spout" else {}))
                for q in small(dsh, 0, pid):
                    add((q[0], q[1], q[2], pid))
            elif t == "handle":
                w = sh["width"] / 2
                xyz = [loc(*F.point(q)) for q in sh["path"]]   # interpolate in space, never in degrees
                for q in line(xyz):
                    r_, ph = math.hypot(q[0], q[2]), math.degrees(math.atan2(q[0], q[2]))
                    for dr, ds in ((w, 0), (-w, 0), (0, w), (0, -w)):
                        q2 = loc(max(0.0, r_ + dr), q[1] + ds, ph)
                        add((q2[0], q2[1], q2[2], pid))
            elif t == "spray":
                for k in range(sh["count"]):
                    ang = 360 * (k + sh.get("phase", 0.5)) / sh["count"]
                    for (r, s) in ((sh["r"] + sh["radius"], sh["s"] + sh["length"]), (sh["r"], sh["s"])):
                        q = loc(r, s, ang)
                        add((q[0], q[1], q[2], pid))
            if sh.get("_move") and sh["_move"][0].away(sh["_move"][1]):       # its part stands somewhere else in this view
                P = sh["_move"][0].pose(sh["_move"][1])
                out[n_before:] = [MV.at(P, q) + tuple(q[3:]) for q in out[n_before:]]
            if sh.get("_mech") and sh["_mech"][1]:
                m, key = sh["_mech"]
                pts = out[n_before:]
                del out[n_before:]
                seen = set()
                for M in m.poses(key, sweep):
                    for q in pts:
                        x = MX.at(M, q)
                        if sweep:
                            c = (round(x[0] / step_len), round(x[1] / step_len), round(x[2] / step_len))
                            if c in seen:
                                continue
                            seen.add(c)
                        add((x[0], x[1], x[2], pid))
                continue
            if sh.get("spool") and t not in ("revolve", "lathe", "blades", "ring"):
                # a piece that turns sweeps a full circle: the page may catch it anywhere round the axis
                seen = set()
                for q in out[n_before:]:
                    r, y = math.hypot(q[0], q[2]), q[1]
                    key = (round(r / step_len), round(y / step_len))
                    if key not in seen:
                        seen.add(key)
                        ring(r, y, pid, max(12, n_round // 2))
    return out


OPENING = {"_opening": True}   # the opening page: every flow runs at full strength (no step chosen)
FLOW_ON, FLOW_REST, FLOW_BASE = 0.72, 0.05, 0.28   # the page's LOOK.flow
SEEN = 0.30   # the page's check counts pixels above alpha 90/255 = 0.35; the build counts from a little below


def _sm(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def flow_ends(s, a, b, ray=False):
    """how strong the page draws a streak at s of a flow from a to b, for the ends of its way alone (its flowEnds): both fades together take
    at most two thirds of a short way"""
    out = 0.4 if ray else 2.5
    k = min(1.0, (b - a) / 1.5 / (2 + out)) or 1.0
    return _sm((s - a) / (2 * k)) * _sm((b - s) / (out * k))


def flow_alpha(f, z_entries, s, opening):
    """how strong the page draws a streak head at s (as its STREAKS.draw does), 0..1"""
    ends = flow_ends(s, f["from"], f["to"], f.get("kind") == "light") * (0.6 if f.get("entry") is not None and s < f["entry"] else 1)
    if opening:
        z = 1.0
    else:
        z = FLOW_BASE
        for e in z_entries:
            z = max(z, FLOW_BASE + (1 - FLOW_BASE) * _sm((s - e.get("from", -1e9) + 1) / 2) * _sm((e.get("to", 1e9) + 1 - s) / 2))
    return ends * (FLOW_REST + (FLOW_ON - FLOW_REST) * max(0.0, min(1.0, (z - FLOW_BASE) / (1 - FLOW_BASE))))


def sample_flows(d, step, n_round, step_len):
    """The streaks a view shows strongly enough for the page's check to count them: every flow on the opening page,
    the step's own flows in a step (with the same soft edges and end fades as the page)."""
    F = Frame(d)
    out = []
    opening = bool((step or {}).get("_opening"))
    entries = {}
    for z in (step or {}).get("flows") or []:
        entries.setdefault(z.get("flow"), []).append(z)
    for f in d.get("flows") or []:
        if not opening and f.get("id") not in entries:
            continue
        if "path" in f:
            pts = [loc(*F.point(q)) for q in f["path"]]
            for i in range(len(pts) - 1):
                a, b = pts[i], pts[i + 1]
                m = max(1, int(math.ceil(math.dist(a, b) / step_len)))
                for j in range(m + 1):
                    u = j / m
                    out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u, "flow " + f["id"]))
            continue
        s = f["from"]
        while s <= f["to"]:
            if flow_alpha(f, entries.get(f["id"], []), s, opening) > SEEN:
                # streaks ride at a quarter and three quarters of the way across the band (LOOK.flow.across = 2)
                ri = interp(f["inner"], s)
                r = ri + 0.75 * (interp(f["outer"], s) - ri)
                for k in range(n_round):
                    a = 2 * math.pi * k / n_round
                    out.append((r * math.sin(a), s, r * math.cos(a), "flow " + f["id"]))
            s += step_len
    return out


def mark_boxes(d, step, F=None):
    """The red marks of a step, as lists of machine points (their page bounding boxes count, as on the page)."""
    F = F or Frame(d)
    res = []
    for m in (step or {}).get("marks") or []:
        if m.get("type") == "push":
            res.append([loc(*F.point(m["from"])), loc(*F.point(m["to"]))])
        elif m.get("type") == "turn":
            r = F.radius(m["r"], m["s"])
            P = [loc(r, m["s"], m["from"] + (m["to"] - m["from"]) * i / 24) for i in range(25)]
            if m.get("about") and d.get("_mech"):
                P = [MX.at(d["_mech"].frames[m["about"]], q) for q in P]
            res.append(P)
    return res


class Camera:
    """The page's camera for one view: projection of machine points to page px."""

    def __init__(self, center, dist, daz=0.0, del_=0.0, pan=0.0, off=(0.0, 0.0)):
        F = FIT
        self.off = off
        near = -daz if P("AZ0") > 0 else daz        # (the same easing, mirrored, when the other end faces the reader)
        self.dist = dist * (1 + F[0] * max(0, -3 - near) + F[1] * max(0, del_) + F[2] * max(0, near - F[4]) + F[3] * max(0, -del_))
        a, e = math.radians(P("AZ0") + daz), math.radians(P("EL0") + del_)
        self.center, self.pan, self.up = center, pan, ORIENT["up"]
        z = (math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a))
        x = (z[2], 0.0, -z[0])
        L = math.hypot(x[0], x[2]) or 1
        x = (x[0] / L, 0.0, x[2] / L)
        y = (z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0])
        self.x, self.y, self.z = x, y, z
        self.t = math.tan(math.radians(FOV) / 2)

    def project(self, pts):
        """machine points (x, y, z, ...) -> page (px, py); None for points behind the camera."""
        x, y, z, D, c0, t = self.x, self.y, self.z, self.dist, self.center + self.pan, self.t
        kx, ky = 0.5 * W / (t * W / H), 0.5 * H / t
        ax, ay = 0.5 * W - P("OX") + self.off[0], 0.5 * H - P("OY") + self.off[1]
        out = []
        up = self.up
        for p in pts:
            wx, wy, wz = (p[0], p[1] - c0, p[2]) if up else (p[1] - c0, -p[0], p[2])
            vx = wx * x[0] + wz * x[2]
            vy = wx * y[0] + wy * y[1] + wz * y[2]
            vz = wx * z[0] + wy * z[1] + wz * z[2] - D
            if vz >= -1e-6:
                out.append(None)
                continue
            out.append(((vx / -vz) * kx + ax, (-(vy / -vz)) * ky + ay))
        return out


def views(d):
    """(label, daz, del, pan, the step whose flows and marks show)."""
    steps = [s for s in d.get("steps") or [] if isinstance(s, dict)]
    vs = [("the opening page", 0, 0, 0, OPENING, False)]
    vs += [("the opening page turned to its limit", a, e, 0, OPENING, False) for a, e in P("TURN")]
    for i, s in enumerate(steps):
        c = s.get("camera") or [0, 0]
        vs.append(("step %d" % (i + 1), c[0], c[1], s.get("pan", 0), s, True))
    return vs


def scale_of(d, dist):
    """page px per subject unit at the centre of the view, for choosing sample spacing."""
    return (0.5 * H / math.tan(math.radians(FOV) / 2)) / dist
