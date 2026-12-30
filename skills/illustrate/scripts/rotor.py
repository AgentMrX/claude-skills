"""Blades that turn in the open, with no casing round them (a desk fan, a ceiling fan, a propeller, a wind turbine): how far
they may reach, and whether they clear everything that stands in their way; and the wire guard round such a fan, written as
one line and drawn as bent wires and rings. Python standard library only."""
import math

import outline as OL
import solids as SO

GUARD = {"type", "name", "profile", "count", "wire", "material", "layer"}
NEAR = [False]              # while set, points on an open row are looked for near its hub only (validate.more_points)
FAR, MUCH = 2.5, 1.2        # blade length against the size of the body it is fixed to: refused, warned about


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def guard(R, path, sh, layers, check_keys):
    """[rim, further rings, wires] as plain shapes; None when something is wrong"""
    if not check_keys(R, path, sh, GUARD, {"type", "profile", "material"}):
        return None
    P = sh.get("profile")
    if not (isinstance(P, list) and 2 <= len(P) <= 24 and all(isinstance(q, list) and len(q) == 2 and all(is_num(v) for v in q) and q[0] >= 0 for q in P)) or max(math.dist(P[0], q) for q in P) < 1e-6:
        R.err(path + "/profile", "should be the line that every wire follows, as [r, s] points", "From the back ring out to the rim and in again to the front ring: [[2.6, 5.5], [7.6, 6], [8.6, 8.2], [7.6, 10.6], [1.6, 11.6]].")
        return None
    big = max(q[0] for q in P)
    n, w = sh.get("count", 32), sh.get("wire", round(0.009 * big, 3))
    if not (isinstance(n, int) and not isinstance(n, bool) and 8 <= n <= 72):
        R.err(path + "/count", "should be a whole number of wires from 8 to 72", "About 32 look like a desk fan's guard.")
        return None
    if not is_num(w) or not 0.002 * big <= w <= 0.05 * big:
        R.err(path + "/wire", "the wires' radius should be %.2f to %.2f here" % (0.002 * big, 0.05 * big), "Leave it out for the usual %.2f. (It is a radius: a wire is twice as thick.)" % (0.009 * big))
        return None
    cut = sh.get("layer")
    if cut is not None and (not isinstance(cut, str) or cut not in layers):
        R.err(path + "/layer", "unknown cut layer %r" % (cut,), "Use a layer from cut.layers, or leave it out for a guard that stays whole.")
        return None
    ring = lambda q, k: {"type": "ring", "r": q[0], "s": q[1], "thickness": round(k * w, 4), "material": sh["material"]}
    rim = max(P, key=lambda q: q[0])
    out = [ring(rim, 2.2)] + [ring(q, 1.5) for q in (P[0], P[-1]) if q is not rim and q[0] > 3 * w]
    out[0].update({"name": sh["name"]} if "name" in sh else {})
    for k in range(n):
        ph = round(-180 + 360.0 * (k + 0.5) / n, 3)
        out.append(dict({"type": "tube", "path": [[q[0], q[1], ph] for q in P], "radius": w, "sides": 6, "material": sh["material"]}, **({"with": cut} if cut else {})))
    return out


def expand(R, d, check_keys):
    n0 = len(R.errors)
    layers = (d.get("cut") or {}).get("layers") if isinstance(d.get("cut"), dict) else None
    for pi, p in enumerate(d.get("parts") or []):
        shapes = p.get("shapes") if isinstance(p, dict) else None
        for i, sh in enumerate(list(shapes) if isinstance(shapes, list) else []):
            if isinstance(sh, dict) and sh.get("type") == "guard":
                got = guard(R, "parts/%d/shapes/%d" % (pi, i), sh, layers if isinstance(layers, dict) else {}, check_keys)
                if got:
                    shapes[i] = got[0]
                    shapes += got[1:]
    return len(R.errors) == n0


def near_hub(d, sh, pts):
    """where a line may point on a turning open row: near the hub, for further out there is mostly air between the blades"""
    if not sh.get("open"):
        return pts
    F, (c0, c1), st = OL.Frame(d), sh["chord"] if isinstance(sh["chord"], list) else (sh["chord"], sh["chord"] * sh.get("taper", 1)), sh["stagger"]
    at = sh["at"][0] if isinstance(sh["at"], list) else sh["at"]
    h, t = F.radius(sh["hub"], at), F.radius(sh["tip"], at)

    def full(r):        # is a good part of the circle at this radius blade?
        v = (r - h) / (t - h)
        return v < 0.12 or sh["count"] * (c0 + (c1 - c0) * v) * math.sin(math.radians(abs(st[0] + (st[1] - st[0]) * v))) > 0.5 * 2 * math.pi * r
    return [q for q in pts if full(math.hypot(q[0], q[2]))]


def inner(d, pid, pts):
    """the points [r, s, phi] of a part with an open row that lie near its hub, or all when there are none"""
    rows = [sh for p in d["parts"] if p["id"] == pid for sh in p["shapes"] if sh.get("open")]
    if not rows:
        return pts
    F = OL.Frame(d)
    return [a for a in pts if all(near_hub(d, sh, [OL.loc(*F.point(a[:3]))]) for sh in rows)] or pts


def spot(d, step):
    """the magnifier's line of a step about open blades ends near their hub too"""
    L = step["lens"]
    rows = [sh for p in d["parts"] if p["id"] in (step.get("zone") or []) for sh in p["shapes"] if sh.get("open")]
    if not rows or not L.get("spot"):
        return
    F = OL.Frame(d)
    r, s, ph = F.point(L["spot"][:3])
    for sh in rows:
        at = sh["at"][0] if isinstance(sh["at"], list) else sh["at"]
        c = max(sh["chord"]) if isinstance(sh["chord"], list) else sh["chord"]
        if abs(s - at) < 0.6 * c and not near_hub(d, sh, [OL.loc(r, s, ph)]):
            h, t = F.radius(sh["hub"], at), F.radius(sh["tip"], at)
            L["spot"] = [round(h + 0.08 * (t - h), 3), round(at, 3), round(ph, 1)]


def face(R, d, rows, body):
    """which side the reader sees first: what the file says, else the end at which open blades stand. None: the usual view"""
    if d.get("orientation") == "upright":
        if "face" in d:
            R.err("face", "a standing machine has no end that could face the reader", "Turn its front to phi -28, where the reader stands (\"at\": [r, s, -28]), and open the cut there. Leave face out.")
        return "below" if d.get("hangs") else None
    said = d.get("face")
    if said is not None and said not in ("start", "end", "side"):
        R.err("face", "face is \"start\" (the end at s = 0, drawn at the left), \"end\" (the other one, at the right) or \"side\"", "Name the end that a person looks at: a fan's blades, a dryer's mouth.")
        return None
    s0, s1, _ = body
    turned = [x for p in d["parts"] for x in p.get("shapes") or [] if x.get("type") in ("revolve", "lathe") and not x.get("spool")]

    def round_at(s):
        """how far out the turned shapes reach there"""
        return max((max(q[0], r[0]) for x in turned for q, r in zip(x["profile"], x["profile"][1:]) if min(q[1], r[1]) <= s <= max(q[1], r[1])), default=0.0)
    trunk = sorted(round_at(s0 + (s1 - s0) * (i + 0.5) / 24) for i in range(24))[12]
    ends = []       # where blades stand free: said to be open, or wider than the machine and with hardly a turned shape round them
    knives = [([x["at"]], lambda s, x=x: x["length"], x) for p in d["parts"] for x in p.get("shapes") or [] if x.get("type") == "knife"]
    for ats, tip, sh in [(r[1], r[3], r[4]) for r in rows] + knives:
        if not sh.get("spool"):
            continue
        ch = sh["chord"] if isinstance(sh["chord"], list) else [sh["chord"]]
        w = 0.5 * max(ch) * abs(math.cos(math.radians(sum(sh["stagger"]) / 2 if "stagger" in sh else 90 - abs(sh.get("pitch", 0)))))
        for a in ats:
            free = sh.get("open") or tip(a) > trunk and sum(round_at(a - w + w * k / 4) > tip(a) for k in range(9)) < 4       # (a ship's screw is not its face)
            if free and (a < s0 + 0.4 * (s1 - s0) or a > s0 + 0.6 * (s1 - s0)):
                ends.append("start" if a < (s0 + s1) / 2 else "end")
    if "end" in ends and "start" not in ends and said in ("start", "side"):
        R.warn("face", "the reader sees the blades from behind: they stand free at the right end, and the page shows the machine from the left", "Leave face out, or write \"face\": \"end\": the opening page then looks at their front.")
    elif "start" in ends and "end" not in ends and said == "end":
        R.warn("face", "the reader sees the blades from behind: they stand free at the left end, and the page shows the machine from the right", "Leave face out, or write \"face\": \"start\": the opening page then looks at their front.")
    got = said or (ends[0] if ends else None)
    return None if got == "side" else got


def size(R, rows, body):
    """the machine's size with its open blades; None when they are out of all proportion"""
    s0, s1, r1 = body
    B = max(s1 - s0, 2 * r1)
    for path, ats, hub, tip, sh in rows:
        for a in ats:
            t = tip(a)
            if t > FAR * B:
                R.err(path + "/tip", "the blades are %.3g long and the machine they turn on only %.3g: nothing of it could be seen" % (t, B),
                      "Draw them short, up to about %.3g, and say so in their label: \"Drawn short here: real ones are far longer.\"" % B)
                return None
            if t > MUCH * B:
                R.warn(path + "/tip", "the blades (%.3g) are much longer than the machine they turn on (%.3g), so the machine itself is drawn small" % (t, B),
                       "Draw them short, about %.3g, and say so in their label: \"Drawn short here: real ones are far longer.\"" % (0.8 * B))
            s0, s1, r1 = min(s0, a), max(s1, a), max(r1, t)
    return s0, s1, r1


def strikes(R, d, rows, ext):
    """an open row sweeps a flat ring: nothing that stands still may be in it"""
    L = max(ext[1] - ext[0], 2 * ext[2])
    todo = [r for r in rows if r[4].get("spool")]
    if not todo:
        return
    N = SO.nodes_of(d, L / 60)
    for path, ats, hub, tip, sh in todo:
        ch, st = sh["chord"], sh["stagger"]
        c0, c1 = ch if isinstance(ch, list) else (ch, ch * sh.get("taper", 1))
        for a in ats:
            h, t = hub(a), tip(a)

            def zone(r):        # the row's middle and half its width at a radius
                v = max(0.0, min(1.0, (r - h) / (t - h)))
                return a + sh.get("sweep", 0) * v, 0.5 * (c0 + (c1 - c0) * v) * math.cos(math.radians(st[0] + (st[1] - st[0]) * v)) + 0.004 * L
            ring = []
            for i in range(1, 9):
                r = h + (t - h) * i / 8
                m, w = zone(r)
                ring += [OL.loc(r, m + f * w, 7.5 * k) for k in range(48) for f in (-0.8, 0, 0.8)]
            for n in N:
                if n.spool in (sh["spool"], "spool " + sh["spool"]) or n.sh is sh or n.sh.get("auto"):
                    continue
                inside = lambda p: (lambda r: h + 0.06 * (t - h) < r < t + 0.004 * L and abs(p[1] - zone(r)[0]) < zone(r)[1])(math.hypot(p[0], p[2]))
                hit = next((p for p in n.pts if inside(p)), None) or next((p for p in ring if all(n.lo[j] <= p[j] <= n.hi[j] for j in range(3)) and n.dist(p) <= 0), None)
                if hit is None:
                    continue
                r = math.hypot(hit[0], hit[2])
                m, w = zone(r)
                near, far = min(q[1] for q in n.pts), max(q[1] for q in n.pts)
                back, on = (a - m) + near - w - 0.01 * L, (a - m) + far + w + 0.01 * L
                to = [v for v in sorted((back, on), key=lambda v: abs(v - a))]
                R.err(path, "the blades strike %s as they turn (at r = %.3g, s = %.3g, phi %.0f)" % (SO.label(n), r, hit[1], SO.deg(hit)),
                      "Move that piece out of their way, set the row at about s = %.3g (or %.3g), or end the blades at r = %.3g." % (to[0], to[1], max(h, min(math.hypot(q[0], q[2]) for q in n.pts if inside(q)) - 0.02 * L) if any(inside(q) for q in n.pts) else r))
                return
