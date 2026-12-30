"""Automatic detailing: the small things a book illustrator adds to make a drawing look like a real machine.

The build calls apply(d) on the checked data. It adds shapes and material decorations as ordinary data (marked
"auto": true), so the page draws them with the same code as authored shapes and the layout check sees them.
Deterministic: the same subject always gets the same detail. Off for the whole subject with "detail": "off", or for
one part with "detail": "off" on that part. Standard library only.
"""
import math

import tissue as TI

PAINT_METAL = {"paint", "paint-cowl", "casing"}            # skins of painted metal: seams with rivet rows
PAINT = {"paint-red", "paint-blue", "paint-yellow", "paint-white", "paint-green", "paint-inner"}
CASING = {"casing", "housing", "frame", "drum-light", "drum-dark", "metal-brushed"}
PLASTIC = {"plastic-dark", "plastic-light", "plastic-red", "plastic-blue", "plastic-white", "plastic-grey",
           "plastic-black", "plastic-yellow", "plastic-green"}
METAL = CASING | {"fitting-metal", "polished", "pipe", "pipe-dark", "frame", "bracket", "brass", "fitting-brass"}
PIPE = {"pipe", "pipe-dark", "pipe-warm", "copper", "brass", "fitting-brass"}


def role_of(d, name):
    m = (d.get("materials") or {}).get(name)
    return m.get("role") if isinstance(m, dict) else name


def r2(x):
    return round(x, 3)


def variant(d, name, **deco):
    """a copy of material `name` with decorations added (never overriding the author's own)"""
    mats = d.setdefault("materials", {})
    base = mats.get(name) if isinstance(mats.get(name), dict) else {"role": name}
    if all(k in base for k in deco):
        return name
    new = name + "~detail"
    if new not in mats:
        m = dict(base)
        for k, v in deco.items():
            m.setdefault(k, v)
        mats[new] = m
    return new


def has_cord(d):
    """does the author's own page have a power cord? Then the machine gets no second one"""
    cord = lambda *names: any(w in ("cord", "cable", "lead", "flex") for n in names for w in str(n or "").lower().replace("-", " ").split())
    return any(sh.get("type") == "tube" and cord(sh.get("name"), p.get("id"), p.get("name")) for p in d.get("parts") or [] for sh in p.get("shapes") or [])


def profile_span(prof):
    rs = [p[0] for p in prof]
    ss = [p[1] for p in prof]
    return min(ss), max(ss), max(rs)


def inside(poly, r, s):
    c = False
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        if (a[1] > s) != (b[1] > s):
            x = a[0] + (s - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if r < x:
                c = not c
    return c


def flanges(prof, R):
    """radial faces of a profile wide enough to carry a ring of bolts: (s, r_in, r_out, direction out)"""
    out = []
    n = len(prof)
    for i in range(n):
        a, b = prof[i], prof[(i + 1) % n]
        if abs(a[1] - b[1]) > 0.01 * R:
            continue
        r0, r1 = sorted((a[0], b[0]))
        if r1 - r0 < 0.07 * R or r1 - r0 > 0.45 * R or (r0 + r1) / 2 < 0.2 * R:
            continue
        s = (a[1] + b[1]) / 2
        eps = 0.02 * R
        rm = (r0 + r1) / 2
        side = -1 if not inside(prof, rm, s - eps) else (1 if not inside(prof, rm, s + eps) else 0)
        if side:
            out.append((s, r0, r1, side))
    out.sort(key=lambda f: -(f[2] - f[1]))
    return out[:2]


def motor_at(d):
    """how far along the axis the middle of the motor is; far to the left when nothing here is called one"""
    s = [q[1] for p in d.get("parts", []) if "motor" in (p["id"] + " " + p.get("name", "")).lower()
         for sh in p["shapes"] for q in (sh.get("profile") or [[0, sh["at"][1]]] if isinstance(sh.get("at"), list) and len(sh["at"]) > 1 else sh.get("profile") or [])]
    return (min(s) + max(s)) / 2 if s else -math.inf


def is_wall(d, sh, R_ext):
    """a plate that is a wall, a floor or a lid of a box, not a handle: it is a frame round a hole, it is cut open with the
    case, or it is a plan across the axis nearly as wide as the whole body. A rubber grip on it would shut the cutaway"""
    if sh.get("holes") or sh.get("clip") and d.get("_boxy"):
        return True
    o = sh["outline"]
    wide, deep = (max(p[k] for p in o) - min(p[k] for p in o) for k in (0, 1))
    return bool(d.get("_boxy")) and min(wide, deep) > 0.35 * 2 * R_ext or sh.get("plane") == "cross" and min(wide, deep) > 0.6 * 2 * R_ext


def apply(d, R_ext):
    """add the automatic detail to the data d (in place); R_ext is the subject's largest radius"""
    if d.get("detail", "auto") == "off":
        d["_detail_summary"] = {}
        return 0
    added = 0
    kinds = {}

    def note(k):
        kinds[k] = kinds.get(k, 0) + 1
    added += TI.auto(d, R_ext, role_of, note)
    for part in d.get("parts", []):
        if part.get("detail", "auto") == "off":
            continue
        new = []
        for k, sh in enumerate(part.get("shapes", [])):
            if sh.get("auto") or sh.get("_mech"):
                continue
            t, mat = sh.get("type"), sh.get("material")
            role = role_of(d, mat) if isinstance(mat, str) else None
            tag = "%s-d%d" % (part["id"], k + 1)
            if t == "revolve" and not sh.get("materials"):
                s0, s1, rmax = profile_span(sh["profile"])
                L = s1 - s0
                if sh.get("outer") and role in PAINT_METAL | PAINT and L > 2 * 0.15 * rmax:
                    seams = [r2(s0 + L / 3), r2(s0 + 2 * L / 3)]
                    deco = {"seams": seams}
                    if role in PAINT_METAL:
                        deco["rivets"] = [seams[0], seams[1], int(min(96, max(24, round(2 * math.pi * rmax / (0.09 * rmax))))), 0.45]
                    sh["material"] = variant(d, mat, **deco)
                    added += 1
                    note("seams and rivets" if role in PAINT_METAL else "panel seams")
                elif not sh.get("outer") and role in CASING and L > 0.3 * rmax and rmax >= 0.5 * R_ext:
                    sh["material"] = variant(d, mat, ribs=[r2(s0 + 0.12 * L), r2(s1 - 0.12 * L), r2(max(L / 9, 0.05 * rmax)), 0.35])
                    added += 1
                    note("casing ribs")
                if role in METAL and not sh.get("outer"):
                    for j, (s, ra, rb, side) in enumerate(flanges(sh["profile"], rmax)):
                        br = max(0.012 * R_ext, min(0.16 * (rb - ra), 0.035 * R_ext))
                        rm = (ra + rb) / 2
                        count = int(min(48, max(8, round(2 * math.pi * rm / (7 * br)))))
                        bolt = {"type": "array", "name": "%s-bolts%d" % (tag, j + 1), "auto": True, "count": count, "material": "bolt",
                                "shapes": [{"shape": "cylinder", "at": [r2(rm), r2(s + side * br * 0.6), 0], "radius": r2(br), "length": r2(br * 1.2), "axis": "axial", "sides": 6}]}
                        if sh.get("layer"):
                            bolt["clip"] = sh["layer"]
                        new.append(bolt)
                        added += 1
                        note("bolt rings")
                if sh.get("outer") and role in PLASTIC and L > rmax:
                    # vent slots and two screws, on the lower front face the reader sees past the cut. The slots cool the motor: in a
                    # lying machine they are at the end where it is (a dryer's inlet, a vacuum cleaner's back), else near s = 0
                    # (the slots are pressed into the wall itself, so they are cut with it and never come loose)
                    v0 = s0 + 0.12 * L
                    if d.get("orientation") != "upright" and motor_at(d) > s0 + 0.6 * L:
                        v0 = s1 - 0.12 * L - 0.55 * rmax
                    sh.setdefault("vents", {"phi": [57, 75], "s": [r2(v0), r2(v0 + 0.55 * rmax)], "count": 5, "open": 0.42})
                    for j, s in enumerate((s0 + 0.06 * L, s1 - 0.06 * L)):
                        r = shell_r(sh["profile"], s)
                        if r is None:
                            continue
                        sc = {"type": "cylinder", "name": "%s-screw%d" % (tag, j + 1), "auto": True, "at": [r2(r), r2(s), 75],
                              "radius": r2(0.045 * rmax), "length": r2(0.05 * rmax), "axis": "radial", "sides": 10, "material": "fitting-metal"}
                        if sh.get("layer"):
                            sc["clip"] = sh["layer"]
                        new.append(sc)
                    added += 1
                    note("vents and screws")
                if role == "glass" and L > rmax and not sh.get("whole"):
                    # a jug's level marks: short ticks on the side the reader sees
                    for j, f in enumerate((0.35, 0.55, 0.75)):
                        s = s0 + f * L
                        r = shell_r(sh["profile"], s)
                        if r is None:
                            continue
                        tick = {"type": "box", "name": "%s-mark%d" % (tag, j + 1), "auto": True, "at": [r2(r + 0.006 * rmax), r2(s), -150],
                                "size": [r2(0.012 * rmax), r2(0.022 * rmax), r2((0.16 if j == 1 else 0.1) * rmax)], "material": "marking"}
                        new.append(tick)
                    added += 1
                    note("level marks")
                if sh.get("outer") is not True and role in PLASTIC and 0 < L < 0.2 * rmax and rmax >= 0.6 * R_ext and profile_span(sh["profile"])[0] <= 0.05 * rmax:
                    # a flat base: a bright trim round its top edge and a cable leaving the back
                    new.append({"type": "ring", "name": "%s-trim" % tag, "auto": True, "r": r2(rmax * 0.985), "s": r2(s1 - 0.12 * L), "thickness": r2(max(0.012 * rmax, 0.08 * L)), "material": "fitting-metal",
                                **({"clip": sh["layer"]} if sh.get("layer") else {})})
                    if not has_cord(d):
                        new.append({"type": "tube", "name": "%s-cable" % tag, "auto": True, "radius": r2(0.035 * rmax), "material": "rubber",
                                    "path": [[r2(rmax * 0.95), r2(s0 + 0.4 * L), 150], [r2(rmax * 1.2), r2(s0 + 0.3 * L), 152], [r2(rmax * 1.45), r2(s0 + 0.12 * L), 158]]})
                    added += 1
                    note("base trim and cable")
            elif t == "tube" and role in PIPE and "clamps" not in sh and isinstance(sh.get("path"), list):
                L = sum(math.dist(_loc(*a), _loc(*b)) for a, b in zip(sh["path"], sh["path"][1:]) if _num3(a) and _num3(b))
                if L > 12 * sh.get("radius", 1):
                    sh["clamps"] = {"every": r2(L / 4), "fittings": False}
                    added += 1
                    note("pipe clamps")
            elif t == "lathe" and sh.get("spool") and "paint" not in sh:
                sh["paint"] = {"count": 2, "share": 0.18, "material": "marking"}
                added += 1
                note("shaft markings")
            elif t == "plate" and role in PLASTIC | PAINT and not is_wall(d, sh, R_ext):
                o = sh["outline"]
                us, vs = [p[0] for p in o], [p[1] for p in o]
                if min(max(us) - min(us), max(vs) - min(vs)) > 1.5 * sh["thickness"]:
                    cu, cv = centroid(o)
                    ins = [[r2(cu + (p[0] - cu) * 0.7), r2(cv + (p[1] - cv) * 0.74)] for p in o]
                    if not all(inside(o, *p) for p in ins):       # a bow or a hook: a grip drawn from its middle would shut its opening
                        continue
                    grip = {"type": "plate", "name": "%s-grip" % tag, "auto": True, "outline": ins, "thickness": r2(sh["thickness"] * 1.1),
                            "bevel": r2(min(sh["thickness"] * 0.25, sh.get("bevel", sh["thickness"] * 0.2))), "material": "rubber",
                            "plane": sh.get("plane", "side"), "phi": sh.get("phi", 0)}
                    if sh.get("plane", "side") == "cross":
                        grip["s"] = sh.get("s", 0)
                    new.append(grip)
                    if sh.get("plane", "side") == "side":
                        far = max(o, key=lambda p: math.hypot(p[0] - cu, p[1] - cv))
                        for j, f in enumerate((0.45, -0.45)):
                            u, v = cu + (far[0] - cu) * f, cv + (far[1] - cv) * f
                            new.append({"type": "cylinder", "name": "%s-screw%d" % (tag, j + 1), "auto": True, "at": [r2(v), r2(u), sh.get("phi", 0)],
                                        "radius": r2(sh["thickness"] * 0.12), "length": r2(sh["thickness"] * 1.16), "axis": "round", "sides": 10,
                                        "material": "fitting-metal"})
                    added += 1
                    note("grips and screws")
            elif t == "loft" and role not in TI.TISSUE:
                last = sh["sections"][-1]
                th = sh["thickness"]
                lip = {"type": "loft", "name": "%s-lip" % tag, "auto": True, "thickness": r2(th * 2.2), "material": "plastic-black",
                       "sections": [{"s": r2(last["s"] - max(3 * th, 0.04 * last["w"])), "w": r2(last["w"] + th * 0.7), "h": r2(last["h"] + th * 0.7), "round": last.get("round", 1)},
                                    {"s": r2(last["s"] + th * 0.2), "w": r2(last["w"] + th * 0.7), "h": r2(last["h"] + th * 0.7), "round": last.get("round", 1)}]}
                for key in ("layer", "clip"):
                    if sh.get(key):
                        lip[key] = sh[key]
                new.append(lip)
                added += 1
                note("nozzle lips")
        part["shapes"] = part.get("shapes", []) + new
    d["_detail_summary"] = kinds
    return added


def _num3(p):
    return isinstance(p, list) and len(p) == 3 and all(isinstance(x, (int, float)) for x in p)


def _loc(r, s, phi):
    a = math.radians(phi)
    return (r * math.sin(a), s, r * math.cos(a))


def centroid(o):
    a = cu = cv = 0.0
    for i in range(len(o)):
        p, q = o[i], o[(i + 1) % len(o)]
        c = p[0] * q[1] - q[0] * p[1]
        a += c
        cu += (p[0] + q[0]) * c
        cv += (p[1] + q[1]) * c
    if abs(a) < 1e-9:
        return sum(p[0] for p in o) / len(o), sum(p[1] for p in o) / len(o)
    return cu / (3 * a), cv / (3 * a)


def shell_r(prof, s):
    """the outer radius of a turned profile at s (None outside it)"""
    best = None
    for i in range(len(prof)):
        a, b = prof[i], prof[(i + 1) % len(prof)]
        if (a[1] - s) * (b[1] - s) <= 0 and a[1] != b[1]:
            r = a[0] + (s - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            best = r if best is None else max(best, r)
    return best
