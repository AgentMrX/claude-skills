"""Is the drawing like the real thing? `likeness` says in data what that thing is known by: parts that must be seen on the
opening page, and proportions with the page that gives them; the build looks and measures. It cannot know whether the list is
right, nor see a wrong colour, a wrong order or a part that was forgotten: that takes a look at a real section drawing
(SKILL.md, Look at it). Python standard library only."""
import math

import body as BD
import free as FR
import measures as MS
import names as NM
import outline as OL

WAYS = ("length", "across", "long", "broad", "wall")
PLAIN = {"wide": 0, "high": 1, "deep": 2}         # in a file placed by x, y and z: along x, y or z


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def pieces(d):
    """{part id or shape name: (part id, its shapes)}"""
    out = {}
    for p in d["parts"]:
        for sh in p["shapes"]:
            if sh.get("name"):
                out.setdefault(FR.plain_name(sh["name"]) if sh["type"] == "solid" else sh["name"], (p["id"], []))[1].append(sh)
    out.update({p["id"]: (p["id"], p["shapes"]) for p in d["parts"]})
    return out


def check(V, R, d, draft):
    """`likeness` as written"""
    k = d.get("likeness")
    if k is None:
        if d.get("starter") in ("organ", "solid-organ", "joint") and not draft:
            R.err("likeness", "the page does not say what this organ is known by", "Look at a section drawing of the real one and write \"likeness\": {\"knownBy\": [parts or shapes], %s} (py scripts/start.py --table likeness%s)." % (("\"size\": [width, height, depth]", "") if d.get("space") else ("\"proportions\": [...]", " proportion")))
        return
    if not isinstance(k, dict):
        R.err("likeness", "likeness is an object {knownBy, proportions}", "See reference/spec.md, Likeness.")
        return
    if not V.check_keys(R, "likeness", k, {"knownBy", "proportions", "size", "of", "structure"}, {"knownBy"} if d.get("space") else {"knownBy", "proportions"}):
        return
    if "size" in k and not (d.get("space") and isinstance(k["size"], list) and len(k["size"]) == 3 and all(is_num(v) and v > 0 for v in k["size"])):
        R.err("likeness/size", "size is the real thing's [x, y, z]: how wide, how high and how deep it is as it is drawn", "In any unit: only the shares count. It belongs to a file with \"space\": \"xyz\".")
    if "structure" in k and MS.NOW.get("structure") != k["structure"]:
        R.err("likeness/structure", "the table of measures has no structure %r" % (k["structure"],), "It has: %s. Leave the key out for anything else." % ", ".join(MS.table()["structures"]))
    have, K, P = pieces(d), k["knownBy"], k.get("proportions")
    if "of" in k and (k["of"] not in have if isinstance(k["of"], str) else True):
        R.err("likeness/of", "no part or shape is called %r" % (k["of"],), "Name the piece whose width, height and depth `size` gives: the body of the organ without its vessels.")
    if not isinstance(K, list) or not 3 <= len(K) <= 8 or not all(isinstance(x, str) for x in K):
        R.err("likeness/knownBy", "knownBy lists 3 to 8 parts or shapes", "Name what a reader of anatomy or of machines would look for first.")
    else:
        for i, x in enumerate(K):
            if x not in have:
                R.err("likeness/knownBy/%d" % i, "no part or shape is called '%s'" % x, "Use a part id or a shape's name.")
    if P is None:
        miss = None if draft or d.get("starter") not in ("solid-organ", "joint") else MS.wanted(d)
        if miss:
            (R.err if miss[0] else R.warn)("likeness", "no proportion of the real %s is given, so the build has measured none: nothing says that the drawing is true" % (MS.NOW.get("structure") or "thing"), miss[1])
        return
    if not isinstance(P, list) or not 1 <= len(P) <= 5:
        R.err("likeness/proportions", "proportions lists 1 to 5 measures", "Each is {\"what\": ..., \"of\": [part, \"across\"], \"to\": [part, \"length\"], \"is\": [low, high], \"source\": {...}}.")
        return
    for i, q in enumerate(P):
        path = "likeness/proportions/%d" % i
        if not V.check_keys(R, path, q, {"measure", "what", "of", "to", "is", "source"}, {"of", "to"} if "measure" in q and not {"is", "source"} & set(q) else {"what", "of", "to", "is", "source"}):
            continue
        if not {"of", "to"} <= set(q) or "measure" not in q and not {"what", "is", "source"} <= set(q):
            continue
        if "measure" in q and not MS.right(q):
            s = MS.NOW.get("structure")
            R.err(path + "/measure", "measure names two sizes of the table, [this one, by that one], or one that is a share itself", "`py scripts/measures.py %s`%s. For what the table has not, write `what`, `is` and `source` in its place." % (s or "knee", " prints them, sizes in mm: %s" % ", ".join(MS.rows(s)) if s else " prints those of a knee. First say what is drawn: \"structure\" in likeness"))
        if "what" in q:
            V.check_text(R, path + "/what", q["what"], 16, name="measure")
        for e in ("of", "to"):
            v = q[e]
            if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) and MS.triple(v[1]) and d.get("space"):
                if (v[0], tuple(v[1])) not in MS.NOW["thick"]:
                    R.err(path + "/" + e, "no limb of '%s' runs through that place" % v[0], "Name a body or a tube, and a point in it: its thickness across is measured there.")
            elif not (isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) and isinstance(v[1], str) and (v[1] in WAYS or v[1] in PLAIN and d.get("space"))):
                R.err(path + "/" + e, "should be [part or shape, \"length\", \"across\", \"long\", \"broad\" or \"wall\"]", ("wide, high and deep run along x, y and z; a place [x, y, z] in a limb is its thickness there; " if d.get("space") else "") + "length is measured along s, across is the full width; long is the greatest measure in any direction, broad the greatest square to that; wall is how thick the wall round a hollow of a body is.")
            elif v[0] not in have:
                R.err(path + "/" + e, "no part or shape is called '%s'" % v[0], "Use a part id or a shape's name.")
            elif v[1] == "wall" and have[v[0]][1][0]["type"] != "hollow":
                R.err(path + "/" + e, "only a hollow of a body has a wall to measure", "Name one of the hollows; for a turned wall compare its coats across.")
        if "is" not in q:
            continue
        w = q["is"]
        if V.numlist(R, path + "/is", w, 2, 0.001, 1000) and w[0] >= w[1]:
            R.err(path + "/is", "is runs from the smaller share to the larger", "Write [low, high]: real ones differ, so leave room, for example [0.36, 0.44].")
        if not draft and "source" in q:
            V.check_source(R, path + "/source", q["source"])
    if not any(e.startswith("likeness") for e in R.errors):
        for q in P:
            q.setdefault("what", " by ".join(q["measure"]) if "measure" in q else "")


def spans(d, pts):
    """how far points reach along the file's own x, y and z, and the two that reach furthest: ([wide, high, deep], [(least, most)])"""
    if d.get("_lean"):      # measured as it is written, not as it slants
        a = math.radians(-d["_lean"])
        pts = [(q[0] * math.cos(a) - q[1] * math.sin(a), q[0] * math.sin(a) + q[1] * math.cos(a), *q[2:]) for q in pts]
    ends = [(min(pts, key=lambda q: q[k]), max(pts, key=lambda q: q[k])) for k in ((0, 1, 2) if OL.ORIENT["up"] else (1, 0, 2))]
    return [b[k] - a[k] for k, (a, b) in zip((0, 1, 2) if OL.ORIENT["up"] else (1, 0, 2), ends)], ends


def size(d, key, way):
    if not isinstance(way, str):
        return MS.NOW["thick"][key, tuple(way)]
    pid, shapes = pieces(d)[key]
    if way == "wall":
        return BD.walls(d, BD.KNOWN[shapes[0]["of"]], key)
    pts = OL.sample_parts({"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh for sh in shapes if not sh.get("auto")]}]}, 0.5, 48)
    if not pts:
        return 0.0
    if way in PLAIN:
        return spans(d, pts)[0][PLAIN[way]]
    if way in ("long", "broad"):
        pts = pts[::max(1, len(pts) // 500)]
        reach = lambda w: max(sum(p[k] * w[k] for k in range(3)) for p in pts) - min(sum(p[k] * w[k] for k in range(3)) for p in pts)
        ways = [(math.cos(b) * math.cos(a), math.sin(b), math.cos(b) * math.sin(a)) for b in (math.pi * j / 24 for j in range(-11, 13)) for a in (math.pi * i / 24 for i in range(24))]
        most = max(ways, key=reach)
        return reach(most) if way == "long" else max(reach(w) for w in ways if abs(sum(a * b for a, b in zip(w, most))) < 0.09)
    span = lambda k: max(p[k] for p in pts) - min(p[k] for p in pts)
    return span(1) if way == "length" else max(span(0), span(2))


def shares(R, d):
    """how wide, high and deep the whole thing is drawn, beside the real one's `size`. Returns this for the piece named in `of`"""
    real, of = [(d.get("likeness") or {}).get(k) for k in ("size", "of")]
    if not real and not of:
        return None
    mine = {id(sh) for sh in pieces(d)[of][1]} if of else None
    pts = OL.sample_parts({"walls": d.get("walls"), "parts": [dict(p, shapes=[sh for sh in p["shapes"] if not sh.get("loose") and (mine is None or id(sh) in mine)]) for p in d["parts"]]}, 0.5, 24)
    if not real and not pts:
        return None
    drawn, ends = spans(d, pts)
    if real:
        compared(R, real, of, drawn, ends)
    return drawn if of else None


def compared(R, real, of, drawn, ends):
    """the shares of a drawing beside those that its author wrote down"""
    rate = [a / b for a, b in zip(drawn, real)]
    mid = sorted(rate)[1]
    off = [r / mid for r in rate]
    say = "drawn %s, the real one %s" % (" : ".join("%.3g" % v for v in drawn), " : ".join("%.3g" % (v * mid) for v in real))
    k = max(range(3), key=lambda i: abs(math.log(off[i])))
    if abs(math.log(off[k])) < math.log(1.12):
        R.notes.append("its shares are those you wrote as the real thing's (likeness.size): width, height and depth %s. They are worth as much as their source: a drawing or a data sheet, not memory" % say)
        return
    word = (("too wide", "too narrow"), ("too tall", "too low"), ("too deep", "too shallow"))[k][off[k] < 1]
    (R.err if abs(math.log(off[k])) > math.log(1.4) else R.warn)("likeness/size", "it is %s: %s (width : height : depth)" % (word, say),
        "Its %s should be about %.3g, now it is %.3g; '%s' and '%s' reach furthest that way.%s" % (("width", "height", "depth")[k], real[k] * mid, drawn[k], ends[k][0][3], ends[k][1][3], "" if of or not BD.KNOWN else " If the size is that of the organ without its vessels, name its body: \"of\": \"%s\"." % next(iter(BD.KNOWN))))


def measure(R, d):
    """the proportions as drawn (on the opening page) beside those of the real thing"""
    drawn = shares(R, d)
    MS.swings(R)
    said, held = [], [] if any((q.get("measure") or [""])[0] == "width" for q in (d.get("likeness") or {}).get("proportions") or []) else MS.outline(R, drawn)
    for i, q in enumerate((d.get("likeness") or {}).get("proportions") or []):
        path = "likeness/proportions/%d" % i
        a, b = size(d, *q["of"]), size(d, *q["to"])
        if b < 1e-6:
            R.err(path + "/to", "'%s' draws nothing to measure by" % q["to"][0], "Measure by a solid part.")
            continue
        v, table = a / b, MS.right(q)
        way = {"length": "long", "high": "high", "deep": "deep"}.get(q["of"][1], "wide") if isinstance(q["of"][1], str) else "thick there"
        if "is" in q:
            lo, hi = q["is"]
            if not lo <= v <= hi:
                R.err(path, "%s: in the drawing it is %.2f (%.3g to %.3g), in the real thing %.3g to %.3g" % (q["what"], v, a, b, lo, hi),
                      "Make '%s' about %.3g %s, or '%s' about %.3g." % (q["of"][0], (lo + hi) / 2 * b, way, q["to"][0], a / ((lo + hi) / 2)))
                continue
            said.append("%s %.2f" % (q["what"], v))
        if table:
            held.append(MS.compare(R, path, q["what"], v, table, lambda mid: ("'%s' should be about %.3g %s, now it is %.3g (and %.3g the other way)." % (q["of"][0], mid * b, way, a, b)) if q["of"][0] == q["to"][0] else "Make '%s' about %.3g %s, or '%s' about %.3g; now they are %.3g and %.3g." % (q["of"][0], mid * b, way, q["to"][0], a / mid, a, b)))
    if said:
        R.notes.append("proportions as in the real thing: %s" % "; ".join(said))
    if any(held):
        R.notes.append("held against published measures of the %s (py scripts/measures.py %s): %s" % (MS.NOW["structure"], MS.NOW["structure"], "; ".join(h for h in held if h)))


def seen(V, R, d, center, dist, off, sight):
    """can everything it is known by be seen on the opening page?"""
    K = (d.get("likeness") or {}).get("knownBy") or []
    if not K:
        return
    eye, base, cuts, have = NM.Eye(sight, d), OL.Camera(center, dist, off=off), V.SO.cuts_of(d), pieces(d)
    for i, x in enumerate(K):
        n = {"part": have[x][0]} if any(p["id"] == x for p in d["parts"]) else {"part": have[x][0], "shape": x}
        if not NM.targets(V, d, n, eye, base, cuts)[0][0]:
            (R.warn if d.get("_free") else R.err)("likeness/knownBy/%d" % i, "'%s' cannot be seen on the opening page: %s" % (x, sight.hider(d, n["part"], n.get("shape"), base, cuts) or "something stands before it, or the cut has taken it away"),
                  "Cut open what stands before it%s, or name what the reader does see." % (" (a body hides what lies in its solid wall: give it a hollow there)" if BD.KNOWN else "") if d.get("_free") else "Open the layer before it wider, give it a narrower cut layer of its own so that more of it stays, or name what the reader does see.")
