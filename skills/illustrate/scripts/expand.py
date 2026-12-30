"""Ready-made bodies turned into plain shapes before anything is checked: a housing with its walls, floor, shelves and
feet; a stand under a lying machine; pipes that grow out of a wall (ports), with the cut turned to run along them, so
that a machine cut open is still one body. Python standard library only."""
import math

HOUSING = {"type", "name", "outline", "thickness", "floor", "top", "hole", "floorHole", "shelves", "feet", "material", "layer", "outer", "vents", "segments"}
STAND = {"type", "name", "on", "phi", "to", "width", "feet", "plate", "material"}
WOUND = {"turns", "wire", "material"}
PORT = {"type", "name", "on", "s", "phi", "radius", "thickness", "reach", "fillet", "flange", "bore", "material", "loose"}


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def rr(x):
    return round(x, 4)


def hits(loop, s):
    """where a closed section crosses the height s, from the outside in"""
    out = []
    for i in range(len(loop)):
        a, b = loop[i], loop[(i + 1) % len(loop)]
        if (a[1] > s) != (b[1] > s):
            out.append(a[0] + (b[0] - a[0]) * (s - a[1]) / (b[1] - a[1]))
    return sorted(out, reverse=True)


def inward(P, w):
    """the outline moved inward by the wall's thickness"""
    out = []
    n = len(P)
    for i in range(n):
        N = []
        for a, b in ((P[i - 1], P[i]) if i else (None, None), (P[i], P[i + 1]) if i < n - 1 else (None, None)):
            if a is None:
                continue
            dr, ds = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dr, ds) or 1
            N.append((-ds / L, dr / L))      # to the left of an outline that climbs: toward the axis
        m = (sum(v[0] for v in N), sum(v[1] for v in N))
        L = math.hypot(*m) or 1
        m = (m[0] / L, m[1] / L)
        k = w / max(0.35, m[0] * N[0][0] + m[1] * N[0][1])
        out.append([P[i][0] + m[0] * k, P[i][1] + m[1] * k] + ([1] if len(P[i]) > 2 and P[i][2] else []))
    return out


def housing(R, path, sh, check_keys):
    """a hollow body: its outside, traced from the bottom (or the front) up, becomes a wall with a floor"""
    if not check_keys(R, path, sh, HOUSING, {"type", "outline", "thickness", "material", "layer"}):
        return None
    P = sh.get("outline")
    if not (isinstance(P, list) and len(P) >= 2 and all(isinstance(p, list) and len(p) in (2, 3) and all(is_num(x) for x in p) and p[0] >= 0 for p in P)):
        R.err(path + "/outline", "should be the outside of the body as [r, s] points", "Trace it once from the bottom (or the front) to the other end: [[4.6, 0], [5, 0.6, 1], [4.8, 8.5, 1], [4, 10.2]].")
        return None
    if any(b[1] < a[1] - 1e-9 for a, b in zip(P, P[1:])):
        R.err(path + "/outline", "the outline goes back down", "A housing's outline climbs from one end to the other; for anything else trace a revolve profile.")
        return None
    w = sh.get("thickness")
    s0, s1, rmax = P[0][1], P[-1][1], max(p[0] for p in P)
    if not is_num(w) or not 0 < w < 0.4 * rmax or 2 * w >= s1 - s0:
        R.err(path + "/thickness", "the wall's thickness should be a small positive number", "About 0.06 of the body's radius: %.2f here." % (0.06 * rmax))
        return None
    hole, fhole = sh.get("hole", 0), sh.get("floorHole", 0)
    for k, v, end in (("hole", hole, P[-1][0]), ("floorHole", fhole, P[0][0])):
        if not is_num(v) or not 0 <= v < max(end - w, 1e-6):
            R.err(path + "/" + k, "the opening must be smaller than that end of the body", "hole is the opening in the top (for a shaft), floorHole the one in the floor. Leave them out for closed ends.")
            return None
    floor, top = sh.get("floor", True), sh.get("top", False)
    for k, v in (("floor", floor), ("top", top)):
        if not isinstance(v, bool):
            R.err(path + "/" + k, "should be true or false", "A housing has a floor unless you write \"floor\": false.")
            return None
    I = [[max(0.0, p[0]), min(max(p[1], s0 + (w if floor else 0)), s1 - (w if top else 0))] + p[2:] for p in inward(P, w)]
    if not floor:
        I[0][1] = s0
    if not top:
        I[-1][1] = s1
    shelves = sh.get("shelves") or []
    marks = []
    for i, q in enumerate(shelves if isinstance(shelves, list) else [None]):
        qp = path + "/shelves/%d" % i
        if not isinstance(q, dict) or set(q) - {"s", "inner", "thick"} or not is_num(q.get("s")) or not is_num(q.get("inner")) or not is_num(q.get("thick", w)):
            R.err(qp, "a shelf is {\"s\": height, \"inner\": radius of its opening, \"thick\": thickness}", "It runs from the wall inward and carries what stands on it.")
            return None
        t = q.get("thick", w)
        if not (s0 + w < q["s"] and q["s"] + t < s1 - (w if top else 0)):
            R.err(qp + "/s", "the shelf at %g is not inside the body (%g to %g)" % (q["s"], s0, s1), "Place it between the floor and the top.")
            return None
        marks.append((q["s"], t, q["inner"]))
    loop = ([[fhole, s0]] if floor else []) + [list(p) for p in P] + ([[hole, s1], [hole, s1 - w]] if top else [])
    back = [list(p) for p in reversed(I)]
    if marks:
        def ri(s):
            for a, b in zip(I, I[1:]):
                if a[1] <= s <= b[1] and b[1] > a[1]:
                    return a[0] + (b[0] - a[0]) * (s - a[1]) / (b[1] - a[1])
            return I[0][0] if s < I[0][1] else I[-1][0]
        for s, t, inner in sorted(marks, reverse=True):
            if inner >= min(ri(s), ri(s + t)):
                R.err(path + "/shelves", "the shelf at %g is no wider than the wall there (its opening is %g, the inside %.2f)" % (s, inner, ri(s)), "Make its opening smaller.")
                return None
            k = next(i for i, p in enumerate(back) if p[1] < s + t)
            j = next((i for i, p in enumerate(back) if p[1] < s), len(back))
            back[k:j] = [[ri(s + t), s + t], [inner, s + t], [inner, s], [ri(s), s]]
    loop += back + ([[fhole, s0 + w]] if floor else [])
    prof = []
    for p in loop:      # no two points in one place
        p = [rr(p[0]), rr(p[1])] + ([1] if len(p) > 2 and p[2] else [])
        if not prof or p[:2] != prof[-1][:2]:
            prof.append(p)
    out = {"type": "revolve", "profile": prof}
    for k in ("name", "material", "layer", "vents", "segments"):
        if k in sh:
            out[k] = sh[k]
    out["outer"] = sh.get("outer", True)
    if marks:
        out["_shelves"] = [list(m) for m in marks]
    res = [out]
    ft = sh.get("feet")
    if ft is not None:
        if not check_keys(R, path + "/feet", ft, {"count", "r", "radius", "height", "from", "material"}, {"count", "r", "radius", "height"}):
            return None
        if not all(is_num(ft.get(k)) and ft[k] > 0 for k in ("count", "r", "radius", "height")) or ft["r"] + ft["radius"] > P[0][0] + 0.02 * rmax:
            R.err(path + "/feet", "the feet should sit under the floor (r plus radius up to %.2f)" % P[0][0], "For example {\"count\": 4, \"r\": %.2f, \"radius\": %.2f, \"height\": %.2f}." % (0.78 * P[0][0], 0.1 * rmax, 0.09 * rmax))
            return None
        h, sink = ft["height"], min(0.3 * w, 0.2 * ft["height"])
        res.append({"type": "array", "count": int(ft["count"]), "from": ft.get("from", 45), "to": ft.get("from", 45) + 360, "material": ft.get("material", "rubber"), "with": sh["layer"],
                    "shapes": [{"shape": "cylinder", "at": [rr(ft["r"]), rr(s0 - h / 2 + sink / 2), 0], "radius": [rr(ft["radius"]), rr(0.86 * ft["radius"])], "length": rr(h + sink)}]})
    return res


def stand(R, path, sh, d, check_keys):
    """feet under a lying machine, shaped to its body and joined to a plate"""
    if not check_keys(R, path, sh, STAND, {"type", "on", "to", "feet", "material"}):
        return None
    host = find(d, sh.get("on"))
    if host is None:
        R.err(path + "/on", "nothing turned is called %r" % (sh.get("on"),), "Name the part (or the named revolve) the stand carries.")
        return None
    phi, to = sh.get("phi", 90), sh.get("to")
    W = sh.get("width", None)
    feet = sh.get("feet")
    if not is_num(to) or not is_num(phi) or not (isinstance(feet, list) and feet and all(isinstance(f, list) and len(f) == 2 and all(is_num(x) for x in f) and f[0] < f[1] for f in feet)):
        R.err(path, "a stand needs \"to\" (the distance from the axis to the ground) and \"feet\" ([[from s, to s], ...])", "For example {\"on\": \"motor\", \"to\": 6.4, \"feet\": [[10, 12], [16, 18]]}.")
        return None
    out = []
    for i, (a, b) in enumerate(feet):
        h = hits(host["profile"], (a + b) / 2)
        if not h:
            S = [q[1] for q in host["profile"]]
            R.err(path + "/feet/%d" % i, "the body it carries ('%s') is not there at s %g to %g; it runs from s = %.3g to %.3g" % (sh["on"], a, b, min(S), max(S)), "Put the foot under it, for example [%.3g, %.3g]." % (min(S) + 0.2 * (max(S) - min(S)), min(S) + 0.4 * (max(S) - min(S))))
            return None
        rad = min((hits(host["profile"], a + (b - a) * k / 4) or [h[0]])[0] for k in range(5))
        w = W if is_num(W) else 1.1 * rad
        if to <= h[0] or w >= 1.9 * rad:
            R.err(path, "the stand does not fit its body (radius %.2f there)" % h[0], "\"to\" is larger than the body's radius, \"width\" smaller than its diameter.")
            return None
        t0 = math.asin(w / 2 / rad)
        R0 = rad - 0.03 * rad
        arc = [[rr(R0 * math.sin(-t0 + 2 * t0 * k / 10)), rr(R0 * math.cos(-t0 + 2 * t0 * k / 10))] for k in range(11)]
        foot = 1.3 * w
        out.append({"type": "plate", "plane": "cross", "phi": phi, "s": rr((a + b) / 2), "thickness": rr(b - a), "outline": arc + [[rr(w / 2 * 0.86), rr(rad + 0.55 * (to - rad))], [rr(foot / 2), rr(to)], [rr(-foot / 2), rr(to)], [rr(-w / 2 * 0.86), rr(rad + 0.55 * (to - rad))]],
                    "bevel": rr(0.02 * rad), "material": sh["material"]})
    pl = sh.get("plate")
    if pl is not None:
        if not check_keys(R, path + "/plate", pl, {"s", "width", "thick"}, {"s"}) or not (isinstance(pl["s"], list) and len(pl["s"]) == 2 and all(is_num(x) for x in pl["s"]) and pl["s"][0] < pl["s"][1]):
            R.err(path + "/plate", "a plate is {\"s\": [from, to], \"width\": w, \"thick\": t}", "It lies under the feet.")
            return None
        for k in ("width", "thick"):
            if k in pl and not (is_num(pl[k]) and pl[k] > 0):
                R.err(path + "/plate/" + k, "the plate's %s is a number above 0" % k, "Leave it out: the plate is then sized by the body it stands under.")
                return None
        w, t = pl.get("width", 2 * h[0]), pl.get("thick", 0.09 * h[0])
        out.append({"type": "plate", "plane": "cross", "phi": phi, "s": rr(sum(pl["s"]) / 2), "thickness": rr(pl["s"][1] - pl["s"][0]), "bevel": rr(0.15 * t),
                    "outline": [[rr(-w / 2), rr(to - 0.02 * t)], [rr(w / 2), rr(to - 0.02 * t)], [rr(w / 2), rr(to + t)], [rr(-w / 2), rr(to + t)]], "material": sh["material"]})
    if "name" in sh:
        out[0]["name"] = sh["name"]
    return out


def smooth(P, m):
    """the page's own line through the points of a tube (a centripetal Catmull-Rom curve), m places to each stretch"""
    P = [p for i, p in enumerate(P) if not i or math.dist(p, P[i - 1]) > 1e-9]
    if len(P) < 2:
        return P
    P = [[2 * a - b for a, b in zip(P[0], P[1])]] + P + [[2 * a - b for a, b in zip(P[-1], P[-2])]]
    out = []
    for q in zip(P, P[1:], P[2:], P[3:]):
        t = [0.0]
        for a, b in zip(q, q[1:]):
            t.append(t[-1] + math.sqrt(math.dist(a, b)))
        mix = lambda a, b, lo, hi, u: [(x * (hi - u) + y * (u - lo)) / (hi - lo) for x, y in zip(a, b)]
        for j in range(m):
            u = t[1] + (t[2] - t[1]) * j / m
            a, b, c = [mix(q[k], q[k + 1], t[k], t[k + 1], u) for k in range(3)]
            out.append(mix(mix(a, b, t[0], t[2], u), mix(b, c, t[1], t[3], u), t[1], t[2], u))
    return out + [list(P[-2])]


def wound(R, path, sh, check_keys):
    """the wire in the wall of a hose: a thin tube wound round the line of the tube it belongs to"""
    w = sh.pop("wound")
    if not check_keys(R, path + "/wound", w, WOUND, {"turns"}):
        return None
    P = sh.get("path")
    if not (isinstance(P, list) and len(P) > 1 and all(isinstance(q, list) and len(q) == 3 and all(is_num(x) for x in q) for q in P) and is_num(sh.get("radius")) and sh["radius"] > 0):
        R.err(path + "/wound", "a wire is wound round a tube whose path is a list of points", "Give the tube its radius and a path of points [r, s, phi].")
        return None
    r, n = sh["radius"], w["turns"]
    if not (is_num(n) and 2 <= n <= 45):
        R.err(path + "/wound/turns", "should be 2 to 45", "About one turn for each radius of the hose's length looks right.")
        return None
    if "wire" in w and not (is_num(w["wire"]) and 0.02 * r <= w["wire"] <= 0.3 * r):
        R.err(path + "/wound/wire", "should be %.3f to %.3f for this hose" % (0.02 * r, 0.3 * r), "Leave it out for the usual one.")
        return None
    line = smooth([(q[0] * math.sin(math.radians(q[2])), q[1], q[0] * math.cos(math.radians(q[2]))) for q in P], 12)
    at = [0.0]
    for a, b in zip(line, line[1:]):
        at.append(at[-1] + math.dist(a, b))
    cross = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

    def unit(v):
        L = math.sqrt(sum(x * x for x in v)) or 1
        return [x / L for x in v]
    steps, k, side, out = int(round(8 * n)), 0, None, []
    for i in range(steps + 1):
        u = at[-1] * i / steps
        while k < len(line) - 2 and at[k + 1] < u:
            k += 1
        a, b = line[k], line[k + 1]
        f, t = (u - at[k]) / ((at[k + 1] - at[k]) or 1), unit([y - x for x, y in zip(a, b)])
        if side is None:
            side = [0.0, 0.0, 1.0] if abs(t[2]) < 0.8 else [1.0, 0.0, 0.0]
        d_ = sum(x * y for x, y in zip(side, t))
        side = unit([x - d_ * y for x, y in zip(side, t)])      # carried along the line without turning round it
        up, c, s = cross(t, side), math.cos(2 * math.pi * n * u / at[-1]), math.sin(2 * math.pi * n * u / at[-1])
        q = [a[j] + (b[j] - a[j]) * f + 0.97 * r * (c * side[j] + s * up[j]) for j in range(3)]
        out.append([round(math.hypot(q[0], q[2]), 3), round(q[1], 3), round(math.degrees(math.atan2(q[0], q[2])), 2)])
    wire = {"type": "tube", "path": out, "radius": rr(w.get("wire", 0.09 * r)), "sides": 6, "segments": 360, "material": w.get("material", "plastic-dark")}
    if sh.get("name"):
        wire["name"] = sh["name"] + "-wire"
    for key in ("clip", "with", "loose"):
        if key in sh:
            wire[key] = sh[key]
    return wire


def find(d, on):
    """the turned shape a port or a stand belongs to: a named shape, or a part's largest cut (or whole) wall"""
    if not isinstance(on, str):
        return None
    best = None
    for p in d.get("parts") or []:
        for sh in p.get("shapes") or [] if isinstance(p, dict) else []:
            if isinstance(sh, dict) and sh.get("type") == "revolve" and isinstance(sh.get("profile"), list) and all(isinstance(q, list) and len(q) >= 2 and is_num(q[0]) and is_num(q[1]) for q in sh["profile"]):
                if sh.get("name") == on:
                    return sh
                if p.get("id") == on and not sh.get("spool"):
                    if not sh.get("profile"):         # empty: refused in plain words by the check of its shape
                        continue
                    r = max(q[0] for q in sh["profile"])
                    if best is None or r > best[0]:
                        best = (r, sh)
    return best[1] if best else None


def ports(d):
    return [(p, sh) for p in d.get("parts") or [] if isinstance(p, dict) for sh in p.get("shapes") or [] if isinstance(sh, dict) and sh.get("type") == "port"]


def arcs(R, path, o):
    """an outline with round stretches written short: ["arc", u, v, radius, from, to] stands for the points along it
    (degrees as on a clock face: 0 up, 90 to the right)"""
    out = []
    for i, q in enumerate(o):
        if not (isinstance(q, list) and q and q[0] == "arc"):
            out.append(q)
            continue
        if len(q) != 6 or not all(is_num(x) for x in q[1:]) or q[3] <= 0 or abs(q[5] - q[4]) > 360:
            R.err("%s/%d" % (path, i), "an arc is [\"arc\", u, v, radius, from, to]", "u, v: its middle; from and to in degrees, 0 up and 90 to the right.")
            return None
        _, u, v, r, a, b = q
        n = max(2, int(math.ceil(abs(b - a) / 6.0)))
        out += [[rr(u + r * math.sin(math.radians(a + (b - a) * j / n))), rr(v + r * math.cos(math.radians(a + (b - a) * j / n)))] for j in range(n + 1)]
    return [q for i, q in enumerate(out) if q != out[i - 1] or len(out) < 2]


def expand(R, d, check_keys):
    """housings and stands into plain shapes; ports find the wall they grow from. False when something was wrong."""
    n0 = len(R.errors)
    for pi, p in enumerate(d.get("parts") or []):
        for i, sh in enumerate(p.get("shapes") or [] if isinstance(p, dict) and isinstance(p.get("shapes"), list) else []):
            if isinstance(sh, dict) and sh.get("type") == "plate":
                path = "parts/%d/shapes/%d" % (pi, i)
                for path_, get, put in [(path + "/outline", sh.get("outline"), lambda v, sh=sh: sh.__setitem__("outline", v))] + \
                        [("%s/holes/%d" % (path, j), h, lambda v, sh=sh, j=j: sh["holes"].__setitem__(j, v)) for j, h in enumerate(sh["holes"] if isinstance(sh.get("holes"), list) else [])]:
                    if isinstance(get, list) and any(isinstance(q, list) and q and q[0] == "arc" for q in get):
                        v = arcs(R, path_, get)
                        if v:
                            put(v)
    for pi, p in enumerate(d.get("parts") or []):
        if not isinstance(p, dict) or not isinstance(p.get("shapes"), list):
            continue
        extra = [w for i, sh in enumerate(p["shapes"]) if isinstance(sh, dict) and sh.get("type") == "tube" and "wound" in sh for w in [wound(R, "parts/%d/shapes/%d" % (pi, i), sh, check_keys)] if w]
        for i, sh in enumerate(list(p["shapes"])):
            if isinstance(sh, dict) and sh.get("type") == "housing":
                r = housing(R, "parts/%d/shapes/%d" % (pi, i), sh, check_keys)
                if r:
                    p["shapes"][i] = r[0]
                    extra += r[1:]
        p["shapes"] += extra
    for pi, p in enumerate(d.get("parts") or []):
        if not isinstance(p, dict) or not isinstance(p.get("shapes"), list):
            continue
        extra = []
        for i, sh in enumerate(list(p["shapes"])):
            if isinstance(sh, dict) and sh.get("type") == "stand":
                r = stand(R, "parts/%d/shapes/%d" % (pi, i), sh, d, check_keys)
                if r:
                    p["shapes"][i] = r[0]
                    extra += r[1:]
        p["shapes"] += extra
    used = {sh.get("name") for p in d.get("parts") or [] if isinstance(p, dict) for sh in p.get("shapes") or [] if isinstance(sh, dict)}
    for pi, p in enumerate(d.get("parts") or []):
        for i, sh in enumerate(p.get("shapes") or [] if isinstance(p, dict) else []):
            if not isinstance(sh, dict) or sh.get("type") != "port":
                continue
            path = "parts/%d/shapes/%d" % (pi, i)
            if not check_keys(R, path, sh, PORT, {"type", "on", "s", "phi", "radius", "reach", "material"}):
                continue
            host = find(d, sh.get("on"))
            if host is None:
                R.err(path + "/on", "nothing turned is called %r" % (sh.get("on"),), "Name the part (or the named revolve or housing) the pipe grows out of.")
                continue
            if not host.get("name"):
                nm = "%s-wall" % sh["on"]
                while nm in used:
                    nm += "x"
                host["name"] = nm
                used.add(nm)
            sh["on"] = host["name"]
            if not all(is_num(sh.get(k)) for k in ("s", "phi", "radius", "reach")) or sh["radius"] <= 0:
                R.err(path, "s, phi, radius and reach are numbers", "s and phi: where it leaves the wall; radius: the pipe's; reach: how far from the axis it ends.")
                continue
            h = [hits(host["profile"], sh["s"] + k * sh["radius"]) for k in (-1, 0, 1)]
            if not h[1]:
                R.err(path + "/s", "the wall is not there at s = %g" % sh["s"], "Put the pipe where its wall is.")
                continue
            if sh["radius"] >= 0.92 * h[1][0]:
                R.err(path + "/radius", "the pipe (radius %g) is as wide as the body it grows from (%.2f)" % (sh["radius"], h[1][0]), "Make it narrower.")
            if not h[0] or not h[2]:
                R.err(path + "/s", "the pipe is wider than the wall it grows from", "Move it toward the wall's middle, or make it narrower.")
                continue
            if sh["reach"] <= h[1][0] + 0.3 * sh["radius"]:
                R.err(path + "/reach", "the pipe ends at %g, inside or barely outside the wall (%.2f)" % (sh["reach"], h[1][0]), "reach is measured from the axis: at least %.2f." % (h[1][0] + sh["radius"]))
            for k, lo, hi in (("thickness", 0.02, 0.9), ("fillet", 0.02, 1.5)):
                if k in sh and not (is_num(sh[k]) and lo * sh["radius"] <= sh[k] <= hi * sh["radius"]):
                    R.err(path + "/" + k, "should be %.2f to %.2f for this pipe" % (lo * sh["radius"], hi * sh["radius"]), "Leave it out for the usual size.")
            if "bore" in sh and not isinstance(sh["bore"], bool):
                R.err(path + "/bore", "should be true or false", "false makes a solid stub (a boss for a knob or a sensor).")
            if host.get("holes") and sh.get("bore") is not False:
                R.err(path + "/on", "the wall it grows from has holes in its section, which cannot be opened by a pipe", "Trace that wall as one closed profile.")
            if "flange" in sh:
                f = sh["flange"]
                if check_keys(R, path + "/flange", f, {"radius", "thick", "bolts"}, {"radius", "thick"}):
                    if not (is_num(f["radius"]) and is_num(f["thick"]) and f["radius"] > sh["radius"] and 0 < f["thick"] < sh["reach"] - h[1][0]):
                        R.err(path + "/flange", "a flange is wider than its pipe and thinner than the pipe is long", "For example {\"radius\": %.2f, \"thick\": %.2f, \"bolts\": 6}." % (1.6 * sh["radius"], 0.3 * sh["radius"]))
                    if "bolts" in f and not (isinstance(f["bolts"], int) and 0 <= f["bolts"] <= 24):
                        R.err(path + "/flange/bolts", "should be a whole number from 0 to 24", "Six or eight look right.")
    return len(R.errors) == n0


def view_of_wedge(w, up):
    """how much of a wedge the reader looks into"""
    face = -28 if up else -15
    return sum(max(0.0, math.cos(math.radians(a - face))) for a in range(int(math.ceil(w[0])), int(w[1]) + 1))


def plan_cuts(R, d):
    """turn the wedges so that they run along the pipes that grow out of the walls they cut"""
    up = d.get("orientation") == "upright"
    layers = (d.get("cut") or {}).get("layers") or {}
    where = [("the cut", layers)] + [("step %d's cut" % (i + 1), s["cut"]) for i, s in enumerate(d.get("steps") or []) if isinstance(s, dict) and isinstance(s.get("cut"), dict)]
    for part, sh in ports(d):
        host = find(d, sh["on"])
        L = host.get("layer") if host else None
        for name, cuts in where:
            w = cuts.get(L)
            if not w:
                continue
            ph = sh["phi"]
            while ph < w[0]:
                ph += 360
            while ph > w[1]:
                ph -= 360
            edge = 0.5
            if not w[0] + edge < ph < w[1] - edge:
                continue
            a, b = [ph, w[1]], [w[0], ph]
            new = a if view_of_wedge(a, up) >= view_of_wedge(b, up) else b
            cuts[L] = [round(new[0], 2), round(new[1], 2)]
            R.notes.append("%s of '%s' runs along the pipe of '%s' now (%g to %g instead of %g to %g), so that both are cut together and stay one body" % (name, L, part["id"], new[0], new[1], w[0], w[1]))
