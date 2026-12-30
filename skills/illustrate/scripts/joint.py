"""Tissue in a file whose places are x, y and z: the points of bodies, limbs, vessels and valves in the machine's own [r, s, phi];
limbs that are `tied` at their ends to parts that move, as a ligament, a tendon, an artery or a muscle is to the bones of a
joint; and a look at whether the bones of a joint run into one another on their way. The page draws a tied limb by the same rule
(assets/runtime/inner.js, the twin of what is measured here). Python standard library only."""
import math

import moves as MV
import soft as SF

PLACED = {"tube", "body", "vessels", "units", "valve"}        # tissue that is written by points alone
RIDE = PLACED | {"hollow", "inlay", "solid", "folds"}
STEPS = 60            # places along a tied limb at which it is worked out where it goes
OWN = {"_level", "_fine", "_face", "_girth"}        # what the build notes on a shape of tissue for itself and for the page: no keys of the file
is_num = SF.is_num
OPEN = type("Open", (), {"point": staticmethod(tuple)})        # a frame without walls: a place is what it says


def triple(v):
    return isinstance(v, list) and len(v) == 3 and all(is_num(x) for x in v)


def loc(q):
    a = math.radians(q[2])
    return (q[0] * math.sin(a), q[1], q[0] * math.cos(a))


def polar(p):
    return [round(math.hypot(p[0], p[2]), 4), round(p[1], 4), round(math.degrees(math.atan2(p[0], p[2])), 3)]


def shapes(d):
    for i, p in enumerate(d.get("parts") or []):
        if isinstance(p, dict) and isinstance(p.get("shapes"), list):
            for j, sh in enumerate(p["shapes"]):
                if isinstance(sh, dict):
                    yield "parts/%d/shapes/%d" % (i, j), p, sh


def limbs(path, sh):
    """[(path, limb, a limb of the body itself?)]"""
    if sh["type"] == "tube":
        return [(path, sh)]
    if sh["type"] != "body":
        return []
    rows = lambda k, o, at: [("%s/%s/%d" % (at, k, n), l) for n, l in enumerate(o.get(k) or []) if isinstance(l, dict)] if isinstance(o.get(k, []), list) else []
    out = rows("limbs", sh, path)
    for k in ("hollows", "inlays"):
        for at, h in rows(k, sh, path):
            out += rows("limbs", h, at) + rows("pillars", h, at)
    return out


def flesh(d):
    return [q for q in shapes(d) if q[2].get("type") in PLACED]


def on_axis(sh):
    """is this shape described round the axis? Then the axis stays where x, y and z are 0"""
    return sh.get("type") not in PLACED | {"solid"} and not (sh.get("type") == "folds" and "on" in sh)


def room(d, lo, hi):
    """the room that the tissue takes, beside that of the solids"""
    for path, _, sh in flesh(d):
        L = limbs(path, sh) if sh["type"] == "tube" else [q for q in limbs(path, sh) if "/hollows/" not in q[0] and "/inlays/" not in q[0]]
        for _, l in L:
            P, r = l.get("path"), l.get("radius")
            flat = [x for v in (r if isinstance(r, list) else [r]) for x in (v if isinstance(v, list) else [v]) if is_num(x)]
            for q in P if isinstance(P, list) else []:
                if triple(q) and flat:
                    for k in range(3):
                        lo[k], hi[k] = min(lo[k], q[k] - max(flat)), max(hi[k], q[k] + max(flat))
        B = block(d, sh) if "trunk" in sh else None
        for q, r in corner(B) if B else []:
            for k in range(3):
                a, b = q[k] - r[k == 2], q[k] + r[k == 2]
                for w, p in B["planes"]:
                    if w[k]:
                        a, b = (a, min(b, p[k])) if w[k] > 0 else (max(a, p[k]), b)
                lo[k], hi[k] = min(lo[k], a), max(hi[k], b)


def place(R, d, S):
    """every point of the tissue from [x, y, z] into [r, s, phi]"""
    def one(path, v):
        if not triple(v):
            R.err(path, "a place is [x, y, z]: right, up, toward the reader", "Three numbers.")
            return [0, 0, 0]
        return S.polar(v)

    def run(path, L):
        if not isinstance(L, list) or len(L) < 1:
            R.err(path, "should list points [x, y, z]", "Right, up, toward the reader.")
            return []
        return [one("%s/%d" % (path, i), q) for i, q in enumerate(L)]
    for path, _, sh in flesh(d):
        if "trunk" in sh:
            n = len(R.errors)
            check_trunk(R, path, d, sh)
            sh["trunk"] = block(d, sh) if len(R.errors) == n else None
            sh["trunk"] = rooted(sh, S) if sh["trunk"] else sh.pop("trunk")
            if not sh["trunk"]:
                sh.pop("trunk")
        if "cut" in sh:
            if "clip" in sh:
                R.err(path + "/cut", "`cut` and `clip` say the same", "Keep `cut`: the box of space that opens it.")
            sh["clip"] = sh.pop("cut")
        for at, l in limbs(path, sh):
            if "path" in l:
                l["path"] = run(at + "/path", l["path"])
            if isinstance(l.get("swells"), dict) and "path" in l["swells"]:
                l["swells"]["path"] = run(at + "/swells/path", l["swells"]["path"])
            if isinstance(l.get("radius"), list):
                l["_level"] = True         # the deep way of a flat limb faces the reader
        if sh["type"] == "body":
            sh["_fine"] = True
            if isinstance(sh.get("wave"), dict) and "path" in sh["wave"]:
                sh["wave"]["path"] = run(path + "/wave/path", sh["wave"]["path"])
        if sh["type"] in ("vessels", "units") and "from" in sh and not isinstance(sh["from"], str):
            sh["from"] = one(path + "/from", sh["from"])
        if sh["type"] == "vessels" and isinstance(sh.get("to"), list):
            sh["to"] = [run("%s/to/%d" % (path, i), w) if isinstance(w, list) and w and isinstance(w[0], list) else one("%s/to/%d" % (path, i), w) for i, w in enumerate(sh["to"])] if sh["to"] and isinstance(sh["to"][0], list) else [one(path + "/to", sh["to"])]
        if isinstance(sh.get("avoid"), list):
            sh["avoid"] = [one("%s/avoid/%d" % (path, i), q[:3]) + q[3:] if isinstance(q, list) else q for i, q in enumerate(sh["avoid"])]
        if sh["type"] == "units" and "at" in sh:
            sh["at"] = run(path + "/at", sh["at"])
        if sh["type"] == "valve":
            for k in ("at", "toward"):
                if k in sh:
                    sh[k] = one("%s/%s" % (path, k), sh[k])
            if isinstance(sh.get("moves"), dict) and "to" in sh["moves"]:
                sh["moves"]["to"] = one(path + "/moves/to", sh["moves"]["to"])
            if isinstance(sh.get("cords"), dict) and isinstance(sh["cords"].get("to"), list):
                sh["cords"]["to"] = [one(path + "/cords/to", q) if isinstance(q, list) else q for q in sh["cords"]["to"]]


def together(R, d):
    """what belongs to a body that moves goes with it: its hollows and inlays in other parts, and what runs over it"""
    P = {p["id"]: p for p in d["parts"] if isinstance(p, dict) and isinstance(p.get("id"), str)}
    goes = lambda pid: pid in P and ("move" in P[pid] or "rides" in P[pid])
    home = {sh["name"]: p["id"] for _, p, sh in shapes(d) if sh.get("type") in ("body", "tube") and isinstance(sh.get("name"), str) and isinstance(p.get("id"), str)}
    need = []
    for path, p, sh in shapes(d):
        if sh.get("type") == "body" and goes(p.get("id")):
            for k in ("hollows", "inlays"):
                for h in sh.get(k) or [] if isinstance(sh.get(k, []), list) else []:
                    if isinstance(h, dict):
                        home[h.get("name")] = p["id"]
                        if h.get("part", p["id"]) != p["id"]:
                            need.append((path, h["part"], p["id"], h.get("name")))
    under = lambda sh: sh.get("on") if sh.get("type") == "vessels" else sh.get("in") if sh.get("type") == "units" else sh.get("over") if sh.get("type") == "body" else None
    for path, p, sh in shapes(d):
        on = under(sh)
        if isinstance(on, str) and on in home and home[on] != p.get("id") and goes(home[on]):
            need.append((path, p.get("id"), home[on], sh.get("name") or sh["type"]))
    for path, pid, on, what in need:
        if pid not in P or P[pid].get("rides") == on:
            continue
        if goes(pid) or any(isinstance(sh, dict) and home.get(under(sh)) != on for sh in P[pid]["shapes"]):
            R.err(path, "'%s' lies on or in a body of '%s', which moves, but belongs to the part '%s', which does not go with it" % (what, on, pid), "Move it into the part '%s'; or write \"rides\": \"%s\" in the part '%s', and keep in that only what goes along." % (on, on, pid))
        else:
            P[pid]["rides"] = on


# ---------------- limbs whose ends go with parts that move ----------------
def ties(R, d, S, rows):
    """`tied` of a limb, checked, with the share in which each place along it goes with either end"""
    n = 0
    fleshed(R, d, rows)
    for path, p, sh in shapes(d):
        if "tied" not in sh:
            continue
        t, movers = sh["tied"], [k for k, v in rows.items() if v]
        if sh.get("type") != "tube" or not isinstance(sh.get("path"), list) or len(sh["path"]) < 2:
            R.err(path + "/tied", "only a limb is tied: a `tube` along a path of points", "A ligament: {\"type\": \"tube\", \"path\": [[x, y, z], [x, y, z]], \"radius\": [0.4, 0.4], \"material\": \"tendon\", \"tied\": {\"from\": ..., \"to\": ...}}. A steel spring or rod is a solid with `ends`.")
            continue
        if not isinstance(t, dict) or not t or set(t) - {"from", "to", "bend"} or not set(t) & {"from", "to"} or not all(isinstance(v, str) and v in movers for k, v in t.items() if k != "bend"):
            R.err(path + "/tied", "tied says which moving part holds an end: {\"from\": part} for the first point of the path, {\"to\": part} for the last, or both", "Parts that move here: %s. An end that is not named stays where you wrote it, on what stands still." % (", ".join(movers) or "none"))
            continue
        if p.get("move") or p.get("rides"):
            R.err(path + "/tied", "'%s' is tied to other parts, and its own part '%s' moves too" % (sh.get("name", "it"), p["id"]), "Put it into a part that stands still: its ends take it along.")
            continue
        bend = t.pop("bend", None)
        if bend is not None and not (isinstance(bend, list) and len(bend) == 2 and all(is_num(x) and 0 <= x <= 1 for x in bend) and bend[0] < bend[1] and len(sh["path"]) > 2):
            R.err(path + "/tied/bend", "bend is the stretch of a limb of three or more points that bends, as two shares of its length", "\"bend\": [0.6, 1]: the first six tenths lie still. Without it the build takes the stretch that passes the hinge.")
            continue
        if "swells" in sh:
            R.err(path + "/tied", "a limb is either tied or it swells", "Leave `swells` out: a tied muscle is drawn as long as its ends are apart.")
            continue
        if len({rows[k][0] for k in t.values()}) > 1:
            R.err(path + "/tied", "its two ends follow different things (%s)" % " and ".join(sorted({rows[k][0] for k in t.values()})), "Let both parts move by the same clock or the same control.")
            continue
        n += 1
        sh.setdefault("name", "%s-tied-%d" % (p["id"], n))
        P = [loc(q) for q in sh["path"]]
        U = [(len(P) - 1) * i / STEPS for i in range(STEPS + 1)]
        C = [SF.spline(P, u) if len(P) > 2 else tuple(P[0][k] + (P[1][k] - P[0][k]) * u for k in range(3)) for u in U]
        D = [0.0]
        for a, b in zip(C, C[1:]):
            D.append(D[-1] + math.dist(a, b))
        L = D[-1] or 1.0
        A, B = rest(rows, t)
        turn, way = next(((e["line"], e["turn"] if e in B else -e["turn"]) for e in B + A if e.get("turn")), (None, 0))
        w, straight = [x / L for x in D], len(P) == 2
        if not straight and turn:         # it bends where it passes the hinge, and lies still along either bone
            o, x = turn
            off = lambda q: math.dist(q, tuple(o[k] + x[k] * sum((q[j] - o[j]) * x[j] for j in range(3)) for k in range(3)))
            i = min(range(len(C)), key=lambda k: off(C[k]))
            o_, x_, t_ = tuple(C[i][k] - o[k] for k in range(3)), x, tuple(C[min(i + 1, len(C) - 1)][k] - C[max(i - 1, 0)][k] for k in range(3))
            pulls = sum(a * b for a, b in zip((x_[1] * o_[2] - x_[2] * o_[1], x_[2] * o_[0] - x_[0] * o_[2], x_[0] * o_[1] - x_[1] * o_[0]), t_)) * way > 0
            half = max((1.1 if pulls else 1.7) * off(C[i]), 0.08 * L)       # stretched round the outside of the bend, or folded in it: there it takes more room
            a, b = max(0.0, D[i] - half), min(L, D[i] + half)
            if bend:
                a, b = bend[0] * L, bend[1] * L
            half, lo = (b - a) / 2 or 1e-6, a
            w = [(lambda f: f * f * (3 - 2 * f))(max(0.0, min(1.0, (x_ - lo) / (2 * half)))) for x_ in D]
        sh["tied"] = dict(t, share=[round(x, 4) for x in w], straight=straight)
        turning, role = [e for e in A + B if e.get("turn")], str(((d.get("materials") or {}).get(sh.get("material")) or {}).get("role", sh.get("material")) if isinstance(sh.get("material"), str) else "")
        if "flesh" not in sh and not straight and turn and len(turning) == 1 and (len(A) + len(B) == 1 or not A and len(B) == 2 and all(e.get("turn") or e.get("way") for e in B) and B[0].get("when") == B[1].get("when")) and not bend and (pulls or role in ("muscle", "tendon") and i > 0.45 * STEPS):       # (what lies along the bone that turns, or folds softly in the bend, bends as it is)
            taut(d, sh, C, i, dict(turning[0], way=next((e["way"] for e in A + B if e.get("way")), None)), turn, way, pulls, role == "muscle", {t[k] for k in t}, rows)
        if straight:
            T = sorted({0.0, 1.0} | {q[0] for k in t.values() for m in rows[k][1] for q in m.get("when") or []})
            T = sorted(set(T) | {(a + b) / 2 for a, b in zip(T, T[1:])})
            def lengths(Q):
                return [(math.dist(*ends(sh, Q, lambda k: {"each": rows[k][1]}, {k: v for k in t.values()})), v) for v in T]

            def off_by(Q):
                L_ = [x for x, _ in lengths(Q)]
                return max(max(L_) / (L_[0] or 1e-9), L_[0] / (min(L_) or 1e-9))
            long = lengths(P)
            if off_by(P) > 1.18:
                x, v = max(long, key=lambda q: abs(math.log(max(q[0], 1e-9) / (long[0][0] or 1e-9))))
                still = {"to": 0, "from": 1}[next(iter(t))] if len(t) == 1 and turn else None
                hint = "Let the two parts that hold it swing by more nearly the same angle, or fix it nearer the hinge on one of them."
                if still is not None:         # how far toward the hinge does its still end have to go?
                    A, o = P[-still], turn[0]
                    o = tuple(o[k] + turn[1][k] * sum((A[j] - o[j]) * turn[1][j] for j in range(3)) for k in range(3))
                    for i in range(1, 21):
                        q = tuple(A[k] + (o[k] - A[k]) * i / 20 for k in range(3))
                        if off_by([q, P[1]] if not still else [P[0], q]) <= 1.12:
                            hint = "Its end on the bone that stands still has to lie near the hinge line: with it at [%s] it keeps its length (the build tried it)." % ", ".join("%.3g" % (x_ + 0.0) for x_ in back_of(S, q))
                            break
                R.warn(path + "/tied", "'%s' is %.2f long as you wrote it and %.2f when the joint has gone %s: a ligament keeps its length" % (sh["name"], long[0][0], x, "all the way" if v == 1 else "to %.2g of its round" % v),
                       hint + " A tendon that wraps round a bone gets three or more points in its path, and then bends.")


# ---------------- where a limb leaves the trunk: a hip, a shoulder ----------------
# The block of the body beside the limb, measured for an adult in centimetres from the middle of the joint: (toward the middle of the
# body, up, to the front). limb: the limb's own radius at the joint, by which the block is drawn larger or smaller; mid: where the middle
# of the body lies; ends: where the block is cut, toward the middle and (hip) above or (shoulder) below; most: how far it swings, out to
# the side and forward. A radius is one number, or [toward the middle, to the front]. points: bones under the skin, soft bulges
TRUNKS = {
    "hip": {"limb": 8.4, "mid": 9.0, "ends": (8.0, 13.0), "end": 1, "most": (50, 140), "blend": 2.6, "fold": 0.5,
            "limbs": [([(3.6, 26, -1), (3.4, 12, -1), (2.4, 8, -0.6), (1.7, 3, -2.4)], [[8.6, 9.3], [9, 9.3], [9.5, 9.6], [9.6, 7.4]]),
                      ([(10, 26, 0.5), (10, 11, 1.4), (9.6, 4.6, 2.4), (10.5, 0, -0.4)], [8.5, 9, 7.8, 6.8]),
                      ([(2.4, 0.4, -6), (3.6, -2, -6.2)], [7.4, 7.2])],
            "points": [([(-1.6, 8.6, 6.4), (-3.6, 9.8, 4), (-5.2, 10.6, 0), (-3.4, 11, -6)], [1.7, 1.5, 1.3, 1.2])]},
    "shoulder": {"limb": 5.4, "mid": 17.0, "ends": (12.0, 16.0), "end": -1, "most": (90, 120), "blend": 2.4, "fold": 1.9,
                 "limbs": [([(18, -40, 0), (17.6, -20, 0), (16.6, -8, 0), (14.5, 0, -0.5)], [[14, 9.5], [13.5, 9.8], [12, 9], [8, 6.5]]),
                           ([(16, 3.6, -1.5), (7, 3, -1), (1, 1.4, 0)], [5.2, 3.9, 3.6]),
                           ([(12, -5, 5), (4, -3.5, 4), (-0.5, -1, 2.5)], [4, 3, 2]),
                           ([(12, -9, -5), (5, -5.6, -4.4), (0, -2, -2.6)], [4.5, 3.4, 2.4]),
                           ([(13, -8, 0), (6.4, -5.4, 0), (1.4, -2.6, 0)], [5, 4.5, 3.8])],
                 "points": [([(17, 3.2, 4), (9, 4.4, 3), (1, 4.3, 1)], [1, 0.95, 1]), ([(0.6, 4.2, 0), (-0.6, 4, 0)], [1.3, 1.2]),
                            ([(11, 2.4, -5), (1, 4, -1.5)], [1.1, 1])]}}
MIDDLE = {"right": (1.0, 0.0, 0.0), "left": (-1.0, 0.0, 0.0), "away": (0.0, 0.0, -1.0)}
FRONT = {"right": (1.0, 0.0, 0.0), "left": (-1.0, 0.0, 0.0), "reader": (0.0, 0.0, 1.0), "away": (0.0, 0.0, -1.0)}


def swing_of(d, sh):
    """of a limb tied to a bone that swings, as the file writes it: (where its hinge lies, degrees anticlockwise as the reader sees it)"""
    t = sh.get("tied")
    p = next((p for p in d.get("parts") or [] if isinstance(p, dict) and isinstance(t, dict) and p.get("id") in [t.get("to"), t.get("from")]), {})
    e = next((e for e in (p["move"] if isinstance(p.get("move"), list) else [p.get("move")]) if isinstance(e, dict) and is_num(e.get("swing")) and isinstance(e.get("hinge"), dict)), None)
    if not e or not triple(e["hinge"].get("at")):
        return None, 0
    w = e["hinge"].get("toward", "front")
    z = {"front": 1, "back": -1}.get(w, 0) if isinstance(w, str) else w[2] if triple(w) else 0
    return e["hinge"]["at"], e["swing"] * (z > 0.5) - e["swing"] * (z < -0.5)


def block(d, sh):
    """the trunk beside a limb, by the places of the file: {limbs, points, planes, blend} (a plane: its way out, a point on it), or None"""
    t, P, r = sh.get("trunk"), sh.get("path"), sh.get("radius")
    T, at = TRUNKS.get(t.get("joint")) if isinstance(t, dict) and isinstance(t.get("joint"), str) else None, swing_of(d, sh)
    if not T or t.get("middle") not in MIDDLE or not at[0] or not isinstance(P, list) or not P or not all(triple(q) for q in P) or not isinstance(r, list) or not r:
        return None
    r = [float(x) for x in (r[0] if isinstance(r[0], list) else [r[0]]) if is_num(x)]
    m, o = MIDDLE[t["middle"]], at[0]
    f = FRONT.get(t.get("front")) or ((0.0, 0.0, 1.0) if not m[2] else (1.0 if at[1] >= 0 else -1.0, 0.0, 0.0))
    if not r or abs(sum(a * b for a, b in zip(m, f))) > 0.5:
        return None
    k = max(r) / T["limb"]
    ends = [float(x) for x in t["ends"]] if isinstance(t.get("ends"), list) and len(t["ends"]) == 2 and all(is_num(x) and x > 0 for x in t["ends"]) else [round(x * k, 1) for x in T["ends"]]
    to = lambda q: [round(o[i] + k * (q[0] * m[i] + q[1] * (i == 1) + q[2] * f[i]), 4) for i in range(3)]
    size = lambda v: [round(k * x, 4) for x in ((v if not m[2] else v[::-1]) if isinstance(v, list) else [v, v])]
    limb = lambda L: {"path": [to(q) for q in L[0]], "radius": [size(v) for v in L[1]]}
    up = (0.0, float(T["end"]), 0.0)
    return {"limbs": [limb(L) for L in T["limbs"]], "points": [limb(L) for L in T["points"]], "first": 0.5 if m[2] else 0.25, "blend": round(k * T["blend"], 4), "fold": round(k * T["fold"], 4), "ends": ends, "scale": k,
            "planes": [(w, tuple(o[i] + e * w[i] for i in range(3))) for w, e in ((m, ends[0]), (up, ends[1]))]}


def corner(B):
    """the places of a block's limbs, none beyond its flat sides: [(point, radius)]"""
    out = []
    for l in B["limbs"]:
        for a, b, r, s in zip(l["path"], l["path"][1:], l["radius"], l["radius"][1:]):
            for i in range(9):
                q = [a[k] + (b[k] - a[k]) * i / 8 for k in range(3)]
                if all(sum((q[k] - p[k]) * w[k] for k in range(3)) <= 1e-6 or w[1] == 0 for w, p in B["planes"]):
                    out.append((q, [x + (y - x) * i / 8 for x, y in zip(r, s)]))
    return out


def check_trunk(R, path, d, sh):
    """`trunk` of a limb with `flesh`: which joint it is, where the middle of the body lies, and whether the joint swings as the real one does"""
    t, T = sh["trunk"], TRUNKS.get(sh["trunk"].get("joint")) if isinstance(sh["trunk"], dict) and isinstance(sh["trunk"].get("joint"), str) else None
    if "flesh" not in sh:
        return R.err(path + "/trunk", "trunk belongs to the outside of a limb", "Write it in the tube with \"flesh\": true.")
    if not T or set(t) - {"joint", "middle", "ends", "front"} or t.get("middle") not in MIDDLE or "front" in t and t["front"] not in FRONT or "ends" in t and not (isinstance(t["ends"], list) and len(t["ends"]) == 2 and all(is_num(x) and x > 0 for x in t["ends"])):
        return R.err(path + "/trunk", "trunk is {\"joint\": \"hip\" or \"shoulder\", \"middle\": where the middle of the body lies}", "A right hip seen from the front: \"trunk\": {\"joint\": \"hip\", \"middle\": \"right\"}. middle: right, left, or away (behind the drawing, for a view from the side). More only if needed: \"ends\": [8, 13], how far from the hinge the block is cut toward the middle and %s; \"front\": the way the body faces (reader, away, right, left)." % ("above" if not T or T["end"] > 0 else "below"))
    at, swing = swing_of(d, sh)
    P = sh.get("path")
    if not at or not swing or not isinstance(P, list) or len(P) < 3 or not all(triple(q) for q in P):
        return          # (what is amiss there is said by `fleshed`)
    side = MIDDLE[t["middle"]]
    if "front" in t and abs(sum(a * b for a, b in zip(side, FRONT[t["front"]]))) > 0.5:
        return R.err(path + "/trunk/front", "the body cannot face the way its middle lies", "Seen from the front or the back it faces the reader or away, seen from the side right or left. Leave `front` out: the build takes the reader, or the way the limb swings.")
    B = block(d, sh)
    if not B:
        return
    k, ends = B["scale"], B["ends"]
    if math.dist(P[0], at) > 0.6 * k * T["limb"] or P[-1][1] > at[1] - 0.8 * k * T["limb"]:
        return R.err(path + "/path", "a limb that leaves the trunk is drawn from its joint down: the first point of its path lies at the hinge [%s], the last well below it" % ", ".join("%.3g" % x for x in at), "Leave out what lies %s: `trunk` draws that. Draw the limb hanging and let the bone's `swing` lift it." % ("above the joint" if T["end"] > 0 else "above and beside the joint"))
    if ends[0] > 1.02 * k * T["mid"] or ends[1] < 0.6 * k * T["ends"][1] or ends[0] < 0.4 * k * T["ends"][0]:
        R.err(path + "/trunk/ends", "the block of the body cannot be cut there: beside a limb of this size the middle of the body lies %.1f from the hinge, and the %s needs at least %.1f %s it" % (k * T["mid"], t["joint"], 0.6 * k * T["ends"][1], "above" if T["end"] > 0 else "below"), "Leave `ends` out (that is [%.1f, %.1f] here), or make the limb's first radius true: it is %.1f times that of the bone's ball." % (k * T["ends"][0], k * T["ends"][1], 3.5 if T["end"] > 0 else 2.2))
    aside = side[2] == 0
    if aside and swing * side[0] > 0:
        R.err(path + "/trunk", "the limb swings toward the middle of the body, through the trunk", "Seen from the front or the back it swings out to the side, away from `middle`: \"swing\": %g." % -swing)
    most = T["most"][0 if aside else 1]
    if abs(swing) > most + 0.5:
        R.warn(path + "/trunk", "a %s swings no more than %d degrees %s, and this one goes %g" % (t["joint"], most, "out to the side" + (" while the shoulder blade stands still" if t["joint"] == "shoulder" else "") if aside else "forward", abs(swing)), "\"swing\": %d%s." % (most if (swing > 0) else -most, "; bending forward is drawn from the side, with \"middle\": \"away\"" if aside else ""))
    R.notes.append("the trunk beside %s is cut flat at %s = %.3g and y = %.3g: bones and muscles that go on beyond run 0.3 past, with a cut end" % ("'%s'" % sh["name"] if "name" in sh else "the limb", "xyz"[0 if aside else 2], at[0 if aside else 2] + ends[0] * (side[0] or side[2]), at[1] + T["end"] * ends[1]))


def rooted(sh, S):
    """the block in the machine's own places, as the page and the checks take it"""
    B = sh["trunk"]
    turn = lambda L: [{"path": [S.polar(q) for q in l["path"]], "radius": l["radius"]} for l in L]
    planes = []
    for w, p in B["planes"]:
        n, q = S.dir(w), S.pt(p)
        planes.append([round(x, 6) + 0.0 for x in n] + [round(sum(a * b for a, b in zip(n, q)), 4)])
    return {"limbs": turn(B["limbs"]), "points": turn(B["points"]), "first": B["first"], "blend": B["blend"], "fold": B["fold"], "planes": planes}


def beside(sh):
    """[(centre, radius across, inner radius, radius deep, deep way)] of each limb of the block beside a limb with `trunk`"""
    return [SF.along(OPEN, {"path": l["path"], "radii": [v[0] for v in l["radius"]], "deeps": [v[1] for v in l["radius"]], "_level": True}, 1e9) for l in sh["trunk"]["limbs"] + sh["trunk"]["points"]]


def trunk_points(sh):
    """points of the block's outside, no closer than its size asks for; those beyond a flat side are laid on it"""
    T, C, out = sh["trunk"], beside(sh), []
    near = [SF.distance(c)[0] for c in C]
    for i, l in enumerate(T["limbs"] + T["points"]):
        o = {"path": l["path"], "radii": [v[0] for v in l["radius"]], "deeps": [v[1] for v in l["radius"]], "_level": True}
        for c, ring in SF.rings(OPEN, o, 0.5 * max(o["radii"]), 20):
            for q in ring:
                for n in T["planes"]:
                    d = sum(q[k] * n[k] for k in range(3)) - n[3]
                    if d > 0:
                        q = tuple(q[k] - d * n[k] for k in range(3))
                if all(f(q) > 0 for k, f in enumerate(near) if k != i):
                    out.append(q)
    return out


# ---------------- the outside of a limb: skin and fat round everything that lies in it ----------------
def fleshed(R, d, rows):
    """`flesh` of a tube, checked: it is tied to the one bone that turns, passes the hinge and is cut open. Afterwards flesh is
    {skin, fat}, how thick either coat is, and the path runs from the bone that stands still to the one that moves. The page works
    out its form for every place of the joint (assets/runtime/body.js, Flesh); here it is a hollow limb along its path"""
    had = None
    for path, p, sh in shapes(d):
        if "flesh" not in sh:
            continue
        f, t, r = sh["flesh"], sh.get("tied"), sh.get("radius")
        if f is not True and not (isinstance(f, dict) and f and set(f) <= {"skin", "fat"} and all(is_num(v) and v > 0 for v in f.values())):
            R.err(path + "/flesh", "flesh is true, or {\"skin\": how thick, \"fat\": how thick}", "\"flesh\": true takes both from the size of the limb.")
        elif sh.get("type") != "tube" or not isinstance(r, list) or not isinstance(sh.get("path"), list) or not 3 <= len(sh["path"]) == len(r):
            R.err(path + "/flesh", "the outside of a limb is a `tube` with three or more points and a radius for each", "Its middle line, from one flat end past the joint to the other: {\"type\": \"tube\", \"path\": [[0, 8, 0], [0, 4, 0], [0, 0, 0], [0, -4, 0], [0, -8, 0]], \"radius\": [3.4, 3.1, 2.8, 3, 2.4], \"flesh\": true, \"cut\": \"front\", \"material\": \"skin\", \"tied\": {\"to\": the bone that moves}}.")
        elif not isinstance(t, dict) or len(t) != 1 or not set(t) <= {"from", "to"} or not rows.get(next(iter(t.values())) if isinstance(next(iter(t.values())), str) else None):
            R.err(path + "/flesh", "the outside of a limb is tied to the bone that turns, and to that one alone", "\"tied\": {\"to\": part}, one of: %s. The other end stays with the bone that stands still." % (", ".join(k for k, v in rows.items() if v) or "none moves here yet; give one bone its `move`"))
        elif sum(1 for e in each(rows[next(iter(t.values()))] if isinstance(rows[next(iter(t.values()))], dict) else {"each": rows[next(iter(t.values()))][1]}) if e.get("turn")) != 1:
            R.err(path + "/flesh", "a limb with `flesh` bends about one hinge in one swing, and '%s' has not just one `swing`" % next(iter(t.values())),
                  "A joint that goes both ways from its rest (a foot, a wrist) is drawn at one end of its way and given one swing over the whole of it, with a `when` that begins at the resting place (0.3, not 0) and a slider stop there: \"stops\": [[\"Down\", 0.3], [\"Flat\", 0.5], [\"Up\", 0.8]], \"opens\": \"Flat\". Else tie the limb to the bone next to the one that stands still.")
        elif "clip" not in sh:
            R.err(path + "/flesh", "skin that is not cut open hides the whole joint", "Give it the same `cut` as the bones: \"cut\": \"front\".")
        elif had:
            R.err(path + "/flesh", "a joint has one outside, and '%s' is it already" % had, "One tube with `flesh` runs from end to end, past the joint. A bulge of its own needs none: whatever lies in the limb pushes the skin out.")
        else:
            had = sh.setdefault("name", "%s-flesh" % p["id"])
            if "from" in t:
                sh["path"].reverse()
                r.reverse()
                sh["tied"] = {"to": t["from"]}
            top = max(x for v in r for x in (v if isinstance(v, list) else [v]) if is_num(x))
            sh["flesh"] = dict({"skin": round(0.05 * top, 4), "fat": round(0.09 * top, 4)}, **(f if isinstance(f, dict) else {}))
            sh["ends"] = ["cut", "cut"]
            if not any(isinstance(v, list) for v in r):        # as deep as it is wide
                sh["radius"] = r = [[v, v] for v in r]
            sh.setdefault("loose", "it lies round all the rest")
            sh["_girth"] = girth(d, sh) if "trunk" not in sh else [[float(x) for x in (v if isinstance(v, list) else [v, v])] for v in r]
            continue
        sh.pop("flesh")
        sh.pop("trunk", None)


CREASE, WEB = 1.6, 4.2      # how far out the crease of the bend may lie, in the limb's own radius there: further the skin tears, much further it is a web from end to end


def webbed(R, d, F):
    """can the skin follow its limb wherever the joint goes? The page lays its rings round the crease on the inside of the bend, and finds
    that crease along the line which halves the angle of the path beside the hinge (body.js, Flesh). When the path turns elsewhere, a
    heel's height below the hinge, that line runs along inside the limb and the skin is stretched from one end to the other"""
    import moves as MV
    unit = lambda v: (lambda n: tuple(x / n for x in v))(math.sqrt(sum(x * x for x in v)) or 1.0)
    less = lambda a, b: tuple(x - y for x, y in zip(a, b))
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    for path, _, sh in shapes(d):
        mv = next((p["move"] for p in d["parts"] if p["id"] == sh["tied"].get("to") and isinstance(p.get("move"), dict)), None) if sh.get("flesh") and sh.get("tied") and not sh.get("trunk") else None
        e = next((q for q in mv.get("each", [mv]) if q.get("turn") and q.get("line")), None) if mv else None
        if not e:
            continue
        top = max(sh["radii"] + (sh.get("deeps") or []))
        C, (O, X) = SF.along(F, sh, top / 6), e["line"]
        X, n = unit(X), len(C) - 1
        off = lambda q: (lambda v: math.sqrt(max(0.0, dot(v, v) - dot(v, X) ** 2)))(less(q[0], O))
        k = max(2, min(n - 2, min(range(n + 1), key=lambda i: off(C[i]))))
        upper, lower = SF.distance(C[:k + 1])[0], SF.distance(C[k:])[0]
        T = clock(d, mv)[1]
        gone = [q[1] for q in T or e.get("when") or [[0, 0], [1, 1]]]
        worst = (0.0, 0.0)
        for i in range(9):
            v = min(gone) + (max(gone) - min(gone)) * i / 8
            P = MV.free_pose({"line": e["line"], "turn": e["turn"]}, v)
            up, down = unit(less(C[k - 2][0], C[k][0])), MV.at((P[0], (0.0, 0.0, 0.0)), unit(less(C[k + 2][0], C[k][0])))
            bent = math.pi - math.acos(max(-1.0, min(1.0, dot(up, down))))
            b = tuple(x + y for x, y in zip(up, down)) if bent >= 0.03 else cross(X, down)
            b = unit(less(b, tuple(dot(b, X) * x for x in X)))
            far = next((6 * top * j / 60 for j in range(60, 0, -1) for q in [tuple(O[m] + b[m] * 6 * top * j / 60 for m in range(3))] if min(upper(q), lower(MV.back(P, q))) <= 0), 0.0)
            worst = max(worst, (far * math.cos(bent / 2) / C[k][1], v))
        if worst[0] <= CREASE:
            continue
        Q = [F.point(q) for q in sh["path"]]
        Q = [loc(q) for q in Q]
        turns = [math.degrees(math.acos(max(-1.0, min(1.0, dot(unit(less(b, a)), unit(less(c, b))))))) for a, b, c in zip(Q, Q[1:], Q[2:])]
        m = max(range(len(turns)), key=lambda i: turns[i])
        at = "stands as it is written" if worst[1] <= 0.02 else "has gone all the way" if worst[1] >= 0.98 else "has gone %.2g of its way" % worst[1]
        (R.err if worst[0] > WEB else R.warn)(path + "/path", "the skin '%s' cannot follow this path when the joint %s: it %s. The path turns by %.0f degrees at its point %d, away from the hinge" % (
            sh["name"], at, "becomes a straight web across the inside of the bend, from one end of the limb to the other" if worst[0] > WEB else "tears or folds on the inside of the bend", turns[m], m + 2),
            "Let the path make its turn beside the hinge: one point at the height of the hinge, or two close to it, and the next one already on its way to the other end. What reaches further out there (a heel, an elbow's point) needs no point of the path: it pushes the skin out by itself.")


def girth(d, sh):
    """how thick the skin is drawn at each point of its path: what lies in the limb pushes it out. [[across, deep], ...]"""
    P, R = [loc(q) for q in sh["path"]], [[float(x) for x in (v if isinstance(v, list) else [v, v])] for v in sh["radius"]]
    coat, more, n = sh["flesh"]["skin"] + sh["flesh"]["fat"], [1.0] * len(P), 8
    line = [tuple(P[i][k] + (P[i + 1][k] - P[i][k]) * j / n for k in range(3)) for i in range(len(P) - 1) for j in range(n)] + [P[-1]]
    for path, _, o in shapes(d):
        for at, l in limbs(path, o) if o is not sh and o.get("type") in ("tube", "body") else []:
            if "/hollows/" in at or "/inlays/" in at or not isinstance(l.get("path"), list) or not all(triple(q) for q in l["path"]) or len(l["path"]) < 2:
                continue
            Q = [loc(q) for q in l["path"]]
            r = l.get("radius") if isinstance(l.get("radius"), list) else [l.get("radius", 0.0)] * len(Q)
            if len(r) != len(Q):
                continue
            for i in range(len(Q) - 1):
                for j in range(n + 1):
                    f = j / n
                    c = tuple(Q[i][k] + (Q[i + 1][k] - Q[i][k]) * f for k in range(3))
                    a, b = [float(v[0] if isinstance(v, list) else v) if is_num(v[0] if isinstance(v, list) else v) else 0.0 for v in r[i:i + 2]]
                    m = min(range(len(line)), key=lambda k: math.dist(line[k], c))
                    if m in (0, len(line) - 1):       # (it goes on beyond the flat end)
                        continue
                    s = min(m // n, len(P) - 2)
                    own = R[s][0] + (R[s + 1][0] - R[s][0]) * (m / n - s)
                    want = (math.dist(line[m], c) + a + (b - a) * f + coat + 0.04 * own) / own
                    for k in (s, s + 1):
                        more[k] = max(more[k], min(want, 1.6))
    return [[round(x * w, 4) for x in v] for v, w in zip(R, more)]


def pushed(d, F, pts):
    """where the skin of a limb with `flesh` reaches as its joint turns: whatever lies in the limb carries it along on its outside, as thick
    as skin and fat are. pts: points of the drawing with their parts, wherever these go"""
    sh, home = next(((sh, p["id"]) for _, p, sh in shapes(d) if sh.get("flesh")), (None, None))
    if not sh or not isinstance(sh["flesh"], dict):
        return []
    coat = sh["flesh"]["skin"] + sh["flesh"]["fat"]
    a, b = [loc(F.point(q)) for q in sh["path"][:2]]        # (beyond the flat end there is no skin)
    way = tuple((b[k] - a[k]) / (math.dist(a, b) or 1.0) for k in range(3))
    kept = (lambda q: all(sum(q[k] * n[k] for k in range(3)) < n[3] for n in sh["trunk"]["planes"])) if sh.get("trunk") else lambda q: sum((q[k] - a[k]) * way[k] for k in range(3)) > 0
    cells = {}
    for q in pts:
        if q[3] != home and kept(q):
            cells.setdefault(tuple(int(q[k] / (0.4 * coat) // 1) for k in range(3)), q)
    turn = [(coat * math.cos(math.pi * i / 4), coat * math.sin(math.pi * i / 4)) for i in range(8)]
    return [(q[0] + x, q[1] + y, q[2], home) for q in cells.values() for x, y in turn]


def widest(sh):
    """that limb as it is drawn, for whoever asks how much room it takes"""
    return dict(sh, radii=[v[0] for v in sh["_girth"]], deeps=[v[1] for v in sh["_girth"]]) if sh.get("_girth") else sh


def reach(sh):
    """how far from the middle line of the drawing each place of a limb with `flesh` lies, its thickness counted, and a little more: what lies in it
    pushes the skin out"""
    more = [1.04 * math.hypot(q[0], q[2]) for q in trunk_points(sh)] if sh.get("trunk") else []
    return [abs(q[0]) + 1.15 * max(a, b) for q, a, b in zip(sh["path"], sh["radii"], sh.get("deeps") or sh["radii"])] + more


def hollow(sh, C):
    """the distance from a point to the skin of a limb with `flesh`, and a test for the room in it; C: soft.along()"""
    t = sh["flesh"]["skin"] + sh["flesh"]["fat"]
    less = [(q[0], max(q[1] - t, 0.01), *q[2:3], *((max(q[3] - t, 0.01), q[4]) if len(q) > 3 else ())) for q in C]
    out, inn = SF.distance(C)[0], SF.distance(less)[0]
    thin = min(min(q[1], q[3] if len(q) > 3 else q[1]) for q in less)
    if sh.get("trunk"):         # (the block of the body beside it)
        L = beside(sh)
        outs, inns = [out] + [SF.distance(l)[0] for l in L], [inn] + [SF.distance([(q[0], max(q[1] - t, 0.01), q[2], max(q[3] - t, 0.01), q[4]) for q in l])[0] for l in L]

        def nearest(G):
            def f(p):
                best = 1e9
                for g in G:
                    best = min(best, g(p))
                    if best <= 0:
                        break
                return max(best, 0.0, *(sum(p[k] * n[k] for k in range(3)) - n[3] for n in sh["trunk"]["planes"]))
            return f
        out, inn = nearest(outs), nearest(inns)

    def dist(p):
        a = out(p)
        return a if a > 0 or inn(p) > 0 else 0.3 * thin         # (in the room: how far from the wall is not asked)
    return dist, lambda p: out(p) <= 0 >= inn(p)


# ---------------- a tendon, a muscle or a capsule drawn taut round a joint ----------------
def flat_about(o, x):
    """the plane across a hinge: a way to measure a point in it (across, up, along the hinge), and the way back"""
    e = (1.0, 0.0, 0.0) if abs(x[0]) < 0.7 else (0.0, 1.0, 0.0)
    k = sum(e[j] * x[j] for j in range(3))
    e1 = tuple(e[j] - k * x[j] for j in range(3))
    n = math.sqrt(sum(v * v for v in e1))
    e1 = tuple(v / n for v in e1)
    e2 = (x[1] * e1[2] - x[2] * e1[1], x[2] * e1[0] - x[0] * e1[2], x[0] * e1[1] - x[1] * e1[0])
    into = lambda p: tuple(sum((p[j] - o[j]) * w[j] for j in range(3)) for w in (e1, e2, x))
    out = lambda q: tuple(o[j] + q[0] * e1[j] + q[1] * e2[j] + q[2] * x[j] for j in range(3))
    return into, out


def taut(d, sh, C, near, e, turn, way, pulls, muscle, movers, rows):
    """what a limb that passes one hinge needs to be drawn taut when the joint bends: where it leaves the bone that stands still
    and where it comes to the one that moves, how near to the hinge line it may lie (the round end of the bone, and its own half
    thickness), and which places of a muscle shorten most"""
    (o, x), n = turn, len(C)
    into, _ = flat_about(o, x)
    Q = [into(p) for p in C]
    r_ = sh["radius"] if isinstance(sh.get("radius"), list) else [sh.get("radius", 0.1)] * len(sh["path"])
    across = [float(v[0] if isinstance(v, list) else v) for v in r_]
    thick = [SF.limb_at(across, (len(across) - 1) * k / (n - 1)) if len(across) > 1 else across[0] for k in range(n)]
    off = math.hypot(*Q[near][:2])
    sg = 1 if Q[max(near - 1, 0)][0] * Q[min(near + 1, n - 1)][1] - Q[max(near - 1, 0)][1] * Q[min(near + 1, n - 1)][0] >= 0 else -1
    ball, bones = 0.0, []
    for _, p, b in shapes(d):
        if b.get("type") != "body" or not isinstance(b.get("limbs"), list):
            continue
        goes = p.get("id") in movers or rows.get(p.get("id")) is not None
        for l in b["limbs"]:
            try:
                P, r = [into(loc(q)) for q in l["path"]], l["radius"] if isinstance(l["radius"], list) else [l["radius"]] * len(l["path"])
                r = [float(v[0] if isinstance(v, list) else v) for v in r]
            except (KeyError, TypeError, ValueError, IndexError):
                continue
            for k in range(8 * (len(P) - 1) + 1):
                m, f = min(k // 8, len(P) - 2), k / 8 - min(k // 8, len(P) - 2)
                c = [P[m][j] + (P[m + 1][j] - P[m][j]) * f for j in range(3)]
                q = r[m] + (r[min(m + 1, len(r) - 1)] - r[m]) * f
                ball = max(ball, q - math.hypot(c[0], c[1]))
                if goes:
                    bones.append((c, q))
    rho = min(off, max(ball + 0.9 * thick[near], 0.45 * off) if ball > 0 else 0.6 * off)
    ib = n - 2
    if pulls and bones:          # round the outside of the bend it lies on the bone that turns, as far as it does at rest
        while ib > n // 2 and min(math.dist(Q[ib - 1], c) - q for c, q in bones) < 1.6 * thick[ib - 1]:
            ib -= 1
    a, go = math.radians(way), into(tuple(o[k] + (e.get("way") or (0, 0, 0))[k] * (1 if way == e["turn"] else 0) for k in range(3)))       # (a kneecap slides a little as it turns)
    if way != e["turn"] and e.get("way"):
        return
    b = (Q[ib][0] * math.cos(a) - Q[ib][1] * math.sin(a), Q[ib][0] * math.sin(a) + Q[ib][1] * math.cos(a))
    b = (b[0] + go[0], b[1] + go[1])
    best, ia = -9.0, 2
    for k in range(max(2, n // 8), max(3, min(near, ib - 6))):
        G = string(Q[k][:2], b, rho, sg, sweep(Q, k, ib) + a)
        g = next((q for q in G[1:] if math.dist(q, G[0]) > 1e-3), b)
        u, v = (g[0] - Q[k][0], g[1] - Q[k][1]), (Q[k + 1][0] - Q[k - 1][0], Q[k + 1][1] - Q[k - 1][1])
        cos = (u[0] * v[0] + u[1] * v[1]) / ((math.hypot(*u) * math.hypot(*v)) or 1)
        cos += 0.25 * k / near
        if cos > best:
            best, ia = cos, k
    if ib - ia < 6:
        return
    top = max(thick) or 1.0
    sh["tied"]["taut"] = {"o": [round(v, 5) for v in o], "x": [round(v, 6) for v in x], "ia": ia, "ib": ib, "rho": round(rho, 4), "sg": sg, **({"go": [round(v / way, 7) for v in go]} if e.get("way") else {}), **({"give": [round(0.2 + 0.8 * (t_ / top) ** 1.5, 3) for t_ in thick], "thick": [round(v, 4) for v in thick]} if muscle else {})}


def sweep(Q, a, b):
    """how far a line goes round the hinge between two of its places, whole turns counted"""
    return sum((lambda t: (t + math.pi) % (2 * math.pi) - math.pi)(math.atan2(q[1], q[0]) - math.atan2(p[1], p[0])) for p, q in zip(Q[a:b], Q[a + 1:b + 1]))


def string(a, b, rho, sg, turned):
    """a string from a to b drawn tight, that has to pass a round post (at 0, 0) on its own side: straight where it clears the
    post, else to it, round it and away from it. turned: how far round the post it goes, sg: which way it goes round"""
    da, db = math.hypot(*a), math.hypot(*b)
    rho = min(rho, 0.98 * da, 0.98 * db)
    ta, tb = math.acos(min(1.0, rho / max(da, 1e-9))), math.acos(min(1.0, rho / max(db, 1e-9)))
    arc = sg * turned - ta - tb
    if arc <= 0:
        return [a, b]
    t0 = math.atan2(a[1], a[0]) + sg * ta
    m = max(2, int(arc / 0.12))
    return [a] + [(rho * math.cos(t0 + sg * arc * k / m), rho * math.sin(t0 + sg * arc * k / m)) for k in range(m + 1)] + [b]


def relaid(t, C, turned):
    """where each place of a taut limb lies when the joint has gone so many degrees: [(point, how far it is turned about the hinge,
    how much thicker it is)], in the frame of what stands still (assets/runtime/inner.js, tautLimb, is the twin)"""
    q, a, n = t["taut"], math.radians(turned), len(C)
    o, x = tuple(q["o"]), tuple(q["x"])
    into, out = flat_about(o, x)
    Q, W = [into(p) for p in C], t["share"]
    gx, gy, gz = [v * turned for v in q.get("go", (0.0, 0.0, 0.0))]
    rot = lambda p, w: (p[0] * math.cos(w) - p[1] * math.sin(w) + (gx * w / a if a else 0.0), p[0] * math.sin(w) + p[1] * math.cos(w) + (gy * w / a if a else 0.0))
    ia, ib = q["ia"], q["ib"]
    G = [p[:2] for p in Q[:ia]] + string(Q[ia][:2], rot(Q[ib], a), q["rho"], q["sg"], sweep(Q, ia, ib) + a) + [rot(p, a) for p in Q[ib + 1:]]
    L = [0.0]
    for p, r in zip(G, G[1:]):
        L.append(L[-1] + math.dist(p, r))
    ds = [math.dist(p, r) for p, r in zip(C, C[1:])]
    flat_end = L[-1] - sum(math.dist(p[:2], r[:2]) for p, r in zip(Q[ib:], Q[ib + 1:]))       # so far along it comes to the bone that moves
    if "give" in q:              # a muscle: all of it goes along, its belly shortens most, and grows thick
        give = [(u + v) / 2 for u, v in zip(q["give"], q["give"][1:])]
        k = (sum(ds) - L[-1]) / (sum(s * g for s, g in zip(ds, give)) or 1)
        k = min(k, 0.72 / max(give))
        part = [s * (1 - k * g) for s, g in zip(ds, give)]
        fat = [max(0.85, min(1.45, (1 - k * g) ** -0.5)) for g in give]
        fat = [fat[0]] + [(u + v) / 2 for u, v in zip(fat, fat[1:])] + [fat[-1]]
    else:                        # a tendon, a capsule, a vessel: what lies on either bone stays there
        head, mid = L[ia], sum(ds[ia:ib]) or 1.0
        tail = L[-1] - flat_end
        part = [s * head / (sum(ds[:ia]) or 1) for s in ds[:ia]] + [s * (flat_end - head) / mid for s in ds[ia:ib]] + [s * tail / (sum(ds[ib:]) or 1) for s in ds[ib:]]
        fat = [1.0] * n
    f = L[-1] / (sum(part) or 1)
    at, s, j = [], 0.0, 0
    for i in range(n):
        while j < len(L) - 2 and L[j + 1] < s:
            j += 1
        u = min(1.0, max(0.0, (s - L[j]) / ((L[j + 1] - L[j]) or 1)))
        at.append((G[j][0] + (G[j + 1][0] - G[j][0]) * u, G[j][1] + (G[j + 1][1] - G[j][1]) * u))
        s += part[i] * f if i < n - 1 else 0.0
    b = min(1.0, abs(turned) / 30)
    b = b * b * (3 - 2 * b)          # close to rest it lies as it was drawn
    at = [(u[0] * b + r[0] * (1 - b), u[1] * b + r[1] * (1 - b)) for u, r in zip(at, (rot(p, a * w) for p, w in zip(Q, W)))]
    for _ in range(6):
        at = at[:1] + [((p[0] + 2 * c[0] + r[0]) / 4, (p[1] + 2 * c[1] + r[1]) / 4) for p, c, r in zip(at, at[1:], at[2:])] + at[-1:]
    way = lambda P, i: math.atan2(P[min(i + 1, n - 1)][1] - P[max(i - 1, 0)][1], P[min(i + 1, n - 1)][0] - P[max(i - 1, 0)][0])
    res, was = [], 0.0
    for i in range(n):
        g = was + (way(at, i) - way(Q, i) - was + math.pi) % (2 * math.pi) - math.pi
        was, z, p, f = g, Q[i][2] + gz * W[i], at[i], 1 + (fat[i] - 1) * b
        if "give" in q:          # it grows away from the bone
            v = way(at, i)
            m = (-math.sin(v), math.cos(v))
            m = m if m[0] * p[0] + m[1] * p[1] > 0 else (-m[0], -m[1])
            k = 0.8 * (f - 1) * q["thick"][i] * min(1.0, i / 12, (n - 1 - i) / 12)
            p = (p[0] + m[0] * k, p[1] + m[1] * k)
        res.append((out((*p, z)), g, f))
    return res


def back_of(S, p):
    """a place of the machine as the file writes it"""
    q = p if S.up else (p[1], -p[0], p[2])
    a = math.radians(-S.lean)
    q = (q[0] * math.cos(a) - q[1] * math.sin(a), q[0] * math.sin(a) + q[1] * math.cos(a), q[2])
    return tuple(q[k] + S.o[k] for k in range(3))


def each(mv):
    return mv["each"] if "each" in mv else [mv]


def rest(rows, t):
    """the motions of the parts at either end, without those that both have in common: one of them rides on the other"""
    A, B = [each(rows[t[k]] if isinstance(rows[t[k]], dict) else {"each": rows[t[k]][1]}) if k in t else [] for k in ("from", "to")]
    n = shared(A, B)
    return A[n:], B[n:]


def shared(A, B):
    n = 0
    while n < min(len(A), len(B)) and A[n] == B[n]:
        n += 1
    return n


def partly(E, v, share):
    """where these motions have taken a part when they have gone only this share of their way"""
    P = MV.STILL
    for e in E:
        if "turns" not in e:
            P = MV.times(P, MV.free_pose({k: q for k, q in e.items() if k != "when"}, MV.place_of(e, v) * share))
    return P


def ends(sh, P, mv, at):
    """the two ends of a straight limb now. mv(part): its move, at: {part: where its quantity stands}"""
    t = sh["tied"]
    return tuple(MV.at(partly(each(mv(t[k])), at[t[k]], 1.0), q) if k in t else q for k, q in (("from", P[0]), ("to", P[-1])))


def poses(t, mv, at, C=None):
    """where each of the places along a bending limb is taken: [pose]. C: those places at rest, for one that is drawn taut"""
    A, B = [each(mv(t[k])) if k in t else [] for k in ("from", "to")]
    n, va, vb = shared(A, B), at.get(t.get("from"), 0.0), at.get(t.get("to"), 0.0)
    P0 = partly(A[:n], va, 1.0)
    if t.get("taut") and C:
        e, v = (next(e for e in B[n:] + A[n:] if e.get("turn")), vb if len(B) > n else va)
        turned = e["turn"] * MV.place_of(e, v) * (1 if len(B) > n else -1)
        P0 = MV.times(P0, partly(A[n:], va, 1.0))
        x, out = tuple(t["taut"]["x"]), []
        for c, (p, g, f) in zip(C, relaid(t, C, turned)):
            M = MV.free_pose({"turn": math.degrees(g), "line": [(0.0, 0.0, 0.0), x]}, 1.0)[0]
            M = tuple(tuple(v * f for v in r) for r in M)
            q = MV.at((M, (0.0, 0.0, 0.0)), c)
            out.append(MV.times(P0, (M, tuple(p[k] - q[k] for k in range(3)))))
        return out
    return [MV.times(P0, MV.times(partly(A[n:], va, 1.0 - w), partly(B[n:], vb, w))) for w in t["share"]]


def held_at(sh, q):
    """a point seen on a tied limb: () when it stays where it is, ("tied " + part,) when it goes along with that part, None for one
    between the two, to which no label line can hold"""
    t, P = sh["tied"], [loc(x) for x in now(sh)["path"]]
    if len(P) == 2:
        P = [tuple(P[0][k] + (P[1][k] - P[0][k]) * i / STEPS for k in range(3)) for i in range(STEPS + 1)]
    elif len(P) != STEPS + 1:
        P = [SF.spline(P, (len(P) - 1) * i / STEPS) for i in range(STEPS + 1)]
    w = t["share"][min(range(STEPS + 1), key=lambda i: math.dist(P[i], q[:3]))]
    end = "from" if w < 0.06 else "to" if w > 0.94 else None
    return None if end is None else ("tied " + t[end],) if end in t else ()


def now(sh):
    """a tied limb as it lies in the view at hand"""
    m, t = sh.get("_ends"), sh["tied"]
    if not m or not any(m.away(k) for k in (t.get("from"), t.get("to")) if k in m.mv):
        return sh
    P = [loc(q) for q in sh["path"]]
    mv, at = (lambda k: m.mv.get(k) or {"each": []}), {k: m.v.get(k, 0.0) for k in (t.get("from"), t.get("to")) if k}
    U = [(len(P) - 1) * i / STEPS for i in range(STEPS + 1)]
    if t["straight"]:
        a, b = ends(sh, P, mv, at)
        C = [tuple(a[k] + (b[k] - a[k]) * w for k in range(3)) for w in t["share"]]
    else:
        C = [SF.spline(P, u) for u in U]
        got = poses(t, mv, at, C)
        fat = [math.sqrt(sum(M[k][0] ** 2 for k in range(3))) for M, _ in got]
        C = [MV.at(M, c) for M, c in zip(got, C)]
    out = dict(sh, path=[polar(q) for q in C])
    for k in ("radii", "deeps", "bores"):
        if k in sh:
            out[k] = [SF.limb_at(sh[k], u) * (f if t.get("taut") else 1) for u, f in zip(U, fat if not t["straight"] else U)]
    return out


# ---------------- do the bones of a joint keep clear of one another? ----------------
def clock(d, mv):
    """what a move really follows, and the table that leads from it to the quantity named in `by`, if there is one of its own"""
    q = ((d.get("motion") or {}).get("quantities") or {}).get(mv["by"]) or {}
    return (q["of"], q["points"]) if q.get("type") == "table" and str(mv["by"]).endswith("-moves") else (mv["by"], None)


def contacts(R, d, ext):
    """a body that moves, looked at along its way: does it run into one that it does not at rest?"""
    import body as BD
    B = [(p["id"], sh) for _, p, sh in shapes(d) if sh.get("type") == "body" and not sh.get("over")]
    mv = {p["id"]: p["move"] for p in d["parts"] if isinstance(p.get("move"), dict)}
    size, worst = max(ext[1] - ext[0], 2 * ext[2]), {}
    for i, (a, x) in enumerate(B):
        for b, y in B[i + 1:]:
            if a == b or not (a in mv or b in mv) or a in mv and b in mv and mv[a] == mv[b]:
                continue
            SX, SY, P = BD.solid(d, x), BD.solid(d, y), BD.points(d, y, size / 30)
            clocks = {clock(d, mv[k])[0] for k in (a, b) if k in mv}
            if len(clocks) > 1:         # they follow different things
                continue
            tables = [clock(d, mv[k])[1] for k in (a, b) if k in mv]
            V = sorted({q for k in (a, b) if k in mv for q in MV.moments(mv[k], 10)} | {q[0] for T in tables if T for q in T} | {0.0, 0.25, 0.5, 0.75})
            deep = []
            for v in V:
                A, C = [MV.free_pose(mv[k], MV.place_of({"when": clock(d, mv[k])[1]}, v)) if k in mv else MV.STILL for k in (a, b)]
                deep.append((max(0.0, -min((SX.out(MV.back(A, MV.at(C, q))) for q in P[:: max(1, len(P) // 500)]), default=0.0)), v))
            most, v = max(deep)
            if most > deep[0][0] + 0.03 * size and most > 0.2 * min(SX.size, SY.size):
                R.warn("parts", "'%s' and '%s' run %.2g into one another when the joint has gone %s (at rest: %.2g)" % (x["name"], y["name"], most, "all the way" if v == 1 else "to %.2g" % v, deep[0][0]),
                       "Put the hinge in the middle of the round end that the other turns about, or make the end that turns away smaller on the side it turns to.")


def follow(n, F, size):
    """the node of a tied limb (solids.py) asked where it lies in the view at hand"""
    sh, m, kept = n.sh, n.sh["_ends"], {}
    who = [k for k in MV.held(sh) if k in m.mv]

    def dist(p):
        v = tuple(round(m.v.get(k, 0.0), 3) for k in who)
        if v not in kept:
            kept[v] = SF.distance(SF.along(F, now(sh), size / 40))[0]
        return kept[v](p)
    here, Q = dict(m.v), []
    try:
        for v in sorted({round(x, 3) for k in who for x in MV.moments(m.mv[k], 10)} | {0.0, 0.25, 0.5, 0.75, 1.0}):
            m.v = dict(here, **{k: v for k in who})
            Q += [loc(q) for q in now(sh)["path"]]
    finally:
        m.v = here
    r = max(sh.get("radii", [sh.get("radius", 0.0)]) + (sh.get("deeps") or []))
    n.dist, n.loop, n.near, n.legs = dist, None, None, None
    n.lo, n.hi = [min(q[k] for q in Q) - r for k in range(3)], [max(q[k] for q in Q) + r for k in range(3)]
