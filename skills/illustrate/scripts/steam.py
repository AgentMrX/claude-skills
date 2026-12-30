"""A slide valve and the steam on both sides of a piston. The author says where the valve's body and its hollow end and where
the two ports lie; from the drawn motion follows, for every crank angle, which port is open to fresh steam and which to the
exhaust, how full each room is and which side pushes. The build writes that into the file as plain states and cycles, so the
picture cannot disagree with the valve. Python standard library only."""
import math

SIDES = ("above", "below")
SHOWS = ("in", "out", "push")
SPANS = ("body", "hollow", "above", "below")
LOW = 0.15          # what is left in a room that is open to the exhaust, against 1 for fresh steam
STEP = 2


def overlap(a, b):
    """how much of the span b the span a covers, 0..1"""
    return max(0.0, min(a[1], b[1]) - max(a[0], b[0])) / (b[1] - b[0])


def shift(m, k, th):
    """how far the valve stands from the middle of its travel, along its line"""
    P = m.pose(k, th)
    return P[1][1] - m.frames[m.links[k]["axis"]][1][1]


def openings(m, k, th):
    """{side: (open to fresh steam, open to the exhaust)}, each 0..1. Fresh steam stands round the valve, spent steam in its hollow"""
    z, v = m.links[k]["slide"], shift(m, k, th)
    body, hollow = [q + v for q in z["body"]], [q + v for q in z["hollow"]]
    return {"above": (overlap((body[1], math.inf), z["above"]), overlap(hollow, z["above"])),
            "below": (overlap((-math.inf, body[0]), z["below"]), overlap(hollow, z["below"]))}


def rooms(d, m, k):
    """{side: its length at a crank angle}: from the drawn charges, else from the crank alone with a little room to spare"""
    link, x = next(((n, x) for n, x in m.links.items() if x["type"] == "slider"), (None, None))
    if not x:
        return None
    axis = m.frames[m.spools[x["crank"]]["axis"]][1][1]
    import mech as MX
    pin = lambda th: axis + MX.slide(x["throw"], x["rod"], th)
    hi, lo, spare = pin(0), pin(180), 0.16 * x["throw"]
    out = {"above": lambda th: hi - pin(th) + spare, "below": lambda th: pin(th) - lo + spare}
    for p in d["parts"]:
        for sh in p["shapes"]:
            if sh.get("type") == "charge" and sh.get("link") == link and sh.get("valve") == k:
                out[sh.get("side", "above")] = (lambda th, e=sh["bottom"], c=sh["crown"]: pin(th) + c - e) if sh.get("side") == "below" else (lambda th, e=sh["top"], c=sh["crown"]: e - pin(th) - c)
    return out


def turn(d, m, k):
    """one whole turn: [(angle, {side: (in, out, pressure 0..1, fresh 0..1)})], every STEP degrees"""
    V = rooms(d, m, k)
    if not V:
        return []
    now = {s: [0.5, 1.0] for s in SIDES}
    out = []
    for lap in range(3):            # after two turns it repeats
        for th in range(0, 360, STEP):
            o, row = openings(m, k, th), {}
            for s in SIDES:
                p, f = now[s]
                i, e = o[s]
                if i <= 0 and e <= 0:           # shut in: it spreads out or is squeezed
                    p *= max(V[s](th - STEP), 1e-3) / max(V[s](th), 1e-3)
                p += (1 - p) * (1 - math.exp(-0.5 * STEP * i)) if i else (LOW - p) * (1 - math.exp(-0.25 * STEP * e)) if e else 0.0
                f += (1 - f) * (1 - math.exp(-0.5 * STEP * i)) if i else -f * (1 - math.exp(-0.25 * STEP * e)) if e else 0.0
                now[s] = [min(1.0, p), f]
                row[s] = (i, e, now[s][0], f)
            if lap == 2:
                out.append((th, row))
    return out


def thin(pts, tol):
    """a rising list of [angle, value] with the points left out that lie on the line between their neighbours"""
    keep, i = [pts[0]], 0
    while i < len(pts) - 1:
        j = i + 1
        while j + 1 < len(pts) and all(abs(pts[i][1] + (pts[j + 1][1] - pts[i][1]) * (q[0] - pts[i][0]) / (pts[j + 1][0] - pts[i][0]) - q[1]) <= tol for q in pts[i + 1:j + 1]):
            j += 1
        keep.append(pts[j])
        i = j
    return keep


def curve(T, side, shows):
    """[[angle, 0..1], ...] over the turn, for a quantity"""
    other = SIDES[1 - SIDES.index(side)]
    f = {"in": lambda r: r[side][0], "out": lambda r: r[side][1], "push": lambda r: min(1.0, max(0.0, r[side][2] - r[other][2]) / (1 - LOW))}[shows]
    pts = [[th, f(r)] for th, r in T]
    return [[a, round(v, 3)] for a, v in thin(pts + [[360, pts[0][1]]], 0.02)]


def states(T, side):
    """what the page draws in this room: [[angle, "steam" or "spent", how dense], ...]"""
    rows = [(th, r[side][3] >= 0.5, 0.4 + 0.6 * r[side][2]) for th, r in T]
    out, i = [], 0
    while i < len(rows):            # each stretch of one kind on its own, so that the change from one to the other stays where it is
        j = i
        while j + 1 < len(rows) and rows[j + 1][1] == rows[i][1]:
            j += 1
        out += [[a, "steam" if rows[i][1] else "spent", round(v, 3)] for a, v in thin([[q[0], q[2]] for q in rows[i:j + 1]], 0.03)] if j > i else [[rows[i][0], "steam" if rows[i][1] else "spent", round(rows[i][2], 3)]]
        i = j + 1
    return out


# ---------------- the author's file ----------------
def form(R, p, x, is_num):
    """is the description of the valve itself complete?"""
    z = x.get("slide")
    ok = isinstance(z, dict) and set(z) == set(SPANS) and all(isinstance(q, list) and len(q) == 2 and all(is_num(v) for v in q) and q[0] < q[1] for q in z.values())
    if not ok:
        R.err(p + "/slide", "a slide valve is described by four spans along the machine, each [low, high]: its body, the hollow in its back, and the ports above and below",
              "Write \"slide\": {\"body\": [14.8, 18.2], \"hollow\": [15.4, 17.6], \"above\": [17.6, 18.0], \"below\": [15.0, 15.4]}, the valve in the middle of its travel.")
        return False
    if not z["body"][0] < z["hollow"][0] < z["hollow"][1] < z["body"][1]:
        R.err(p + "/slide/hollow", "the hollow has to lie inside the body, with metal left at both ends", "The body runs from %g to %g." % tuple(z["body"]))
        return False
    if not z["below"][1] < z["above"][0]:
        R.err(p + "/slide", "the port above has to lie higher than the port below", "Swap them.")
        return False
    return True


def quantity(R, p, q, links):
    """motion.quantities.NAME of type port"""
    if q.get("side") not in SIDES:
        R.err(p + "/side", "side is \"above\" or \"below\" the piston", "Which port it follows.")
    if q.get("shows") not in SHOWS:
        R.err(p + "/shows", "shows is \"in\" (fresh steam), \"out\" (to the exhaust) or \"push\" (how hard this side pushes)", "For a flow of fresh steam write \"in\".")
    if not isinstance(q.get("valve"), str) or not isinstance((links or {}).get(q["valve"]), dict) or "slide" not in links[q["valve"]]:
        R.err(p + "/valve", "%r is no slide valve" % (q.get("valve"),), "Name the follower link that has a \"slide\".")


def windows(T, side, way):
    """the stretches of the turn in which a port is open: [(from, to)], to may pass 360"""
    on = [r[side][way] > 0.02 for _, r in T]
    if all(on) or not any(on):
        return [(0, 360)] if all(on) else []
    n, out = len(on), []
    for i in range(n):
        if on[i] and not on[i - 1]:
            j = i
            while on[(j + 1) % n]:
                j += 1
            out.append((i * STEP, j * STEP))
    return out


def right_way(T):
    """how much of the fresh steam comes in on the side that is to push: 1 all of it, 0 none"""
    good = sum(r["above"][0] for th, r in T if th < 180) + sum(r["below"][0] for th, r in T if th >= 180)
    return good / (sum(r[s][0] for _, r in T for s in SIDES) or 1)


def check(R, d, m):
    """does the valve let steam in and out on both sides, at the right time, and is it the valve that is drawn?"""
    for k, x in m.links.items():
        if "slide" not in x:
            continue
        p, z, h = "links/%s/slide" % k, x["slide"], x["lift"] / 2
        if m.kind != "turn":
            R.err(p, "a slide valve belongs to a machine whose every turn is alike, and this cycle takes two", "Write \"cycle\": {\"kind\": \"turn\", ...}.")
            continue
        if not any(y["type"] == "slider" for y in m.links.values()):
            R.err(p, "a slide valve feeds a piston, and none is linked here", "Add a slider link.")
            continue
        T, n0 = turn(d, m, k), len(R.errors)
        for s in SIDES:
            port, name = z[s], "the port %s the piston (%g to %g)" % (s, *z[s])
            i, e = max(r[s][0] for _, r in T), max(r[s][1] for _, r in T)
            edge = z["body"][1] - h if s == "above" else z["body"][0] + h
            if any(r[s][0] > 0 and r[s][1] > 0 for _, r in T):
                land = z["body"][1] - z["hollow"][1] if s == "above" else z["hollow"][0] - z["body"][0]
                R.err(p + "/" + s, "%s is open to the fresh steam and to the exhaust at once: it is %.2f wide, the metal that should cover it only %.2f" % (name, port[1] - port[0], land), "Make the hollow shorter or the port narrower: the metal at each end of the valve has to be at least as wide as the port.")
            elif i < 0.3:
                R.err(p + "/" + s, "no fresh steam gets into %s: the valve's end comes no %s than %.2f" % (name, "lower" if s == "above" else "higher", edge),
                      "Make the valve's travel longer (\"lift\": %.2g opens it fully), or its body shorter." % (2 * (z["body"][1] - port[0] if s == "above" else port[1] - z["body"][0])))
            elif e < 0.3:
                R.err(p + "/" + s, "the spent steam cannot leave through %s: the hollow never reaches it" % name, "Let the hollow end nearer to the port, or make the travel longer.")
        if len(R.errors) > n0:
            continue
        way = right_way(T)
        if way < 0.75:
            best = max(range(0, 360, 5), key=lambda a: right_way(turn(d, moved(m, k, a), k)))
            w = windows(T, "above", 0)[0]
            R.err("links/%s/highest" % k, "the steam comes in on the wrong side: above the piston it enters from %d to %d degrees, but the piston goes down from 0 to 180" % (w[0], w[1] % 360 or 360), "Write \"highest\": %d." % best)
            continue
        drawn(R, d, k, z, p)
        passages(R, d, z, p)
    charges(R, d, m)


def moved(m, k, highest):
    """the same machine with the eccentric set at another angle"""
    import copy
    n = copy.copy(m)
    n.links = dict(m.links, **{k: dict(m.links[k], highest=highest)})
    return n


def drawn(R, d, k, z, p):
    """the plate that is drawn as the valve has its edges where the description says"""
    for i, q in enumerate(d["parts"]):
        for j, sh in enumerate(q["shapes"]):
            if sh.get("rides") != k or sh.get("type") != "plate" or "phi" not in sh or any(isinstance(v[0], str) for v in sh.get("outline") or []):
                continue
            s = [v[0] for v in sh["outline"]]
            tol = 0.03 * (z["body"][1] - z["body"][0])
            for a, what in zip(z["body"] + z["hollow"], ("body", "body", "hollow", "hollow")):
                near = min(s, key=lambda v: abs(v - a))
                if abs(near - a) > tol or what == "body" and abs((min(s) if a == z["body"][0] else max(s)) - a) > tol:
                    R.err(p + "/" + what, "the valve's %s should end at %g, but the drawn valve (parts/%d/shapes/%d) has its nearest edge at %g" % (what, a, i, j, near), "Write the numbers of the outline: both are the valve in the middle of its travel.")
                    return
            return


def passages(R, d, z, p):
    """a bored pipe or passage begins at each port, when passages are drawn at all"""
    ends = [q[1] for a in d["parts"] for sh in a["shapes"] if sh.get("type") == "tube" and sh.get("bore") and sh.get("path") for q in (sh["path"][0], sh["path"][-1])]
    for s in SIDES if ends else ():
        if not any(z[s][0] - 0.02 <= e <= z[s][1] + 0.02 for e in ends):
            R.err(p + "/" + s, "no drawn passage begins at the port %s the piston (%g to %g); the nearest ends at %g" % (s, *z[s], min(ends, key=lambda e: abs(e - sum(z[s]) / 2))), "Let the passage's `path` end there, or move the port to where it does.")


def piston_face(d, sh):
    """how high above its pin the drawn piston ends on this side; None when no turned body rides the link"""
    s = [q[1] for p in d["parts"] for b in p["shapes"] if b.get("rides") == sh["link"] and b.get("type") in ("revolve", "lathe") for q in b.get("profile") or [] if q[0] > 0.6 * sh["r"]]
    return (max(s) if sh.get("side", "above") == "above" else min(s)) if s else None


def charges(R, d, m):
    """each room is filled once, and the piston never runs past its end"""
    seen = {}
    for i, q in enumerate(d["parts"]):
        for j, sh in enumerate(q["shapes"]):
            if sh.get("type") != "charge":
                continue
            p, s = "parts/%d/shapes/%d" % (i, j), sh.get("side", "above")
            if s in seen:
                R.err(p + "/side", "the room %s the piston is filled twice (%s)" % (s, seen[s]), "One charge above, one below.")
            seen[s] = p
            if "valve" in sh and "slide" not in (m.links.get(sh["valve"]) or {}):
                R.err(p + "/valve", "%r is no slide valve" % (sh["valve"],), "Name the follower link that has a \"slide\".")
            if s == "below" or "valve" in sh:
                import mech as MX
                k, own = m.links[sh["link"]], piston_face(d, sh)
                if own is not None and abs(own - sh["crown"]) > 0.03 * sh["r"]:
                    R.err(p + "/crown", "the drawn piston's %s is %g above its pin, but the room starts at %g" % ("top" if s == "above" else "underside", own, sh["crown"]), "Write \"crown\": %g." % own)
                    continue
                axis = m.frames[m.spools[k["crank"]]["axis"]][1][1]
                face = axis + MX.slide(k["throw"], k["rod"], 0 if s == "above" else 180) + sh["crown"]
                end = sh["top" if s == "above" else "bottom"]
                if (end - face if s == "above" else face - end) < 0:
                    R.err(p + ("/top" if s == "above" else "/bottom"), "the piston's face comes to %.2f, past the end of the room %s it at %g" % (face, s, end), "End the room at the inside of the cover, a little %s that." % ("above" if s == "above" else "below"))


def expand(out, m):
    """write what follows from the valve into the file the page gets"""
    turns = {k: turn(out, m, k) for k, x in m.links.items() if "slide" in x}
    for q in ((out.get("motion") or {}).get("quantities") or {}).values():
        if q.get("type") == "port":
            pts = curve(turns[q["valve"]], q["side"], q["shows"])
            q.clear()
            q.update(type="cycle", points=pts)
    for p in out["parts"]:
        for sh in p["shapes"]:
            if sh.get("type") == "charge" and "valve" in sh:
                sh["states"] = states(turns[sh.pop("valve")], sh.get("side", "above"))
    said = []
    for k, T in turns.items():
        for s in SIDES:
            w = windows(T, s, 0)
            said += ["%s the piston from %d to %d" % (s, w[0][0], w[0][1] % 360 or 360)] if w else []
    return "fresh steam comes in " + ", ".join(said) + " degrees" if said else None
