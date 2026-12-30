"""One colour for one system: groups of parts that do one job share a calm colour, everything else is plain metal, and a
small legend says which is which. The author names the systems; the colours are the page's own (SYSTEM in player-1.js).
The legend is placed last, after the small labels, in room that is free on the opening page, in every step and in every
turned view: nothing moves or shrinks for it, and without such room it is left out.
Python standard library only."""
import math

import moves as MV
import language as LA
import mech as MX
import names as NM
import outline as OL
import route as RO

COLOURS = ("blue", "red", "yellow", "green")    # in the order they are given out: the first three differ for colour-blind readers too
SPEC = RO.LAYOUT["legend"]
NEAR = {"cold": "blue", "gas": "blue", "liquid": "blue", "hot": "red", "blood-red": "red", "blood-blue": "blue", "light": "yellow", "electric": "yellow", "oil": "yellow", "petrol": "yellow"}   # what a flow would melt into
CLEAR = tuple(sorted(OL.CLEAR))


def paintable(d, sh):
    """does this shape take a colour? Not what is see-through, glows, is a liquid, or changes its colour by itself"""
    mats = sh.get("materials") if isinstance(sh.get("materials"), list) else [sh.get("material")]
    for m in mats:
        v = (d.get("materials") or {}).get(m) if isinstance(m, str) else None
        role = v.get("role") if isinstance(v, dict) else m
        if isinstance(role, str) and role not in CLEAR + ("hot-wire", "marking", "oil", "coffee", "coffee-grounds") and not (isinstance(v, dict) and "becomes" in v):
            return True
    return False


def check(V, R, C, d):
    """the systems as written; True when they can be used"""
    S = d.get("systems")
    n0 = len(R.errors)
    if not isinstance(S, list):
        R.err("systems", "systems is a list, each with a name and its parts", "For example [{\"name\": \"Steam path\", \"parts\": [\"pipe\", \"chest\"]}, {\"name\": \"Drive\", \"parts\": [\"rod\", \"crank\"]}].")
        return False
    if len(S) < 2:
        R.err("systems", "%s: a colour sorts nothing when there is nothing to tell it from" % ("there is no system in the list" if not S else "there is only one system"), "Name at least two, or leave systems out.")
        return False
    if len(S) > len(COLOURS):
        R.err("systems", "%d systems are too many to tell apart: the page has %d colours that stay clearly different (%s)" % (len(S), len(COLOURS), ", ".join(COLOURS)),
              "Join two that work together, or leave the least important one out: its parts are then plain metal.")
        return False
    parts, owner, names, taken = {p["id"]: p for p in d["parts"] if isinstance(p, dict) and isinstance(p.get("id"), str)}, {}, {}, {}
    for i, s in enumerate(S):
        path = "systems/%d" % i
        if not V.check_keys(R, path, s, {"name", "parts", "color"}, {"name", "parts"}):
            continue
        name = s.get("name")
        V.check_text(R, path + "/name", name, V.LIMITS["name"], name="system name")
        if isinstance(name, str) and name.strip():
            if V.text_width(name, SPEC["size"]) > SPEC["widest"]:
                R.err(path + "/name", "'%s' is too wide for the small legend" % name, "One to three short words: what this group of parts does.")
            if LA.lower(name.strip()) in names:
                R.err(path + "/name", "two systems are called '%s'" % name, "Give each its own name, or join them.")
            names[LA.lower(name.strip())] = i
        who = "'%s'" % name if isinstance(name, str) and name.strip() else "this system"
        if "color" in s:
            c = s["color"]
            if not isinstance(c, str) or c not in COLOURS:
                R.err(path + "/color", "%r is not one of the colours a system can have" % (c,), "Use %s or %s, or leave color out: the build then picks one. The page mixes the shade itself." % (", ".join(COLOURS[:-1]), COLOURS[-1]))
            elif c in taken:
                R.err(path + "/color", "%s already belongs to %s" % (c, taken[c]), "One colour means one system: use another, or leave color out.")
            else:
                taken[c] = who
        if not isinstance(s.get("parts"), list) or not s["parts"]:
            R.err(path + "/parts", "%s has no parts, so nothing would carry its colour" % who, "List the ids of the parts that belong to it, or leave the system out.")
            continue
        for j, p in enumerate(s["parts"]):
            pp = "%s/parts/%d" % (path, j)
            if not isinstance(p, str) or p not in parts:
                R.err(pp, "unknown part %r" % (p,), "Name a part id from parts.")
            elif p in owner:
                R.err(pp, "'%s' is named twice here" % p if owner[p][0] == i else "'%s' already belongs to %s: a part has one colour" % (p, owner[p][1]), "Keep it once." if owner[p][0] == i else "Keep it where its main job is.")
            else:
                owner[p] = (i, who)
                if not any(isinstance(sh, dict) and paintable(d, sh) for sh in parts[p].get("shapes") or []):
                    R.err(pp, "nothing of '%s' can take a colour: it is see-through, glows, is a liquid, or changes its colour by itself" % p, "Leave it out of the system: it keeps its own look.")
    return len(R.errors) == n0


def colour(d):
    """give every system without a colour one that is free; a colour that a flow through its parts already has comes last"""
    S = d["systems"]
    free = [c for c in COLOURS if c not in {s.get("color") for s in S}]
    for s in S:
        if "color" in s:
            continue
        mine = set(s["parts"])
        melts = {NEAR.get(f.get("kind")) for f in d.get("flows") or [] if mine & {q.get("part") for q in f.get("parts") or [] if isinstance(q, dict)}}
        s["color"] = next((c for c in free if c not in melts), free[0])
        free.remove(s["color"])


def shapes_of(V, S):
    """the ways to set the legend: a column, two columns, one row; [(rows of systems, width, height, x of each column)]"""
    w = [SPEC["swatch"] + SPEC["gap"] + V.text_width(s["name"], SPEC["size"]) * 1.02 + 2 for s in S]
    n, out = len(S), []
    for cols in [1] + ([2] if n == 4 else []) + [n]:
        rows = math.ceil(n / cols)
        wide = [max(w[c::cols]) for c in range(cols)]
        out.append((cols, sum(wide) + SPEC["between"] * (cols - 1), rows * SPEC["line"], [sum(wide[:c]) + SPEC["between"] * c for c in range(cols)]))
    return out


def rests(d, F, st):
    """every line of this state wherever a moving part takes it"""
    out = [list(P) for P in st["lines"]]
    go = lambda P, a: P[:-1] + [st["cam"].project([OL.spot(F, a)])[0] or P[-1]] if a and len(a) > 3 else P
    if d.get("_mech"):
        import validate as V
        for th in V.round_of(d["_mech"], None):
            MX.use(d, th)
            out += [go(P, a) for P, a in st.get("tied") or [] if a and len(a) > 3]
        MX.use(d, None)
    if st.get("stand") and d.get("_move"):
        plan = st["stand"][-1]
        for v in (0, 0.25, 0.5, 0.75, 1):
            MV.use(d, {k: v for k in plan})
            out += [go(P, a) for P, a in st.get("ride") or [] if a and len(a) > 3]
        MV.use(d)
    return out


def place(V, R, d, center, dist, off, scene, states, sight):
    """choose the legend's place; d["legend"] = {box, columns}, or nothing when no place is free"""
    S, steps, F = d["systems"], d["steps"], OL.Frame(d)
    base, cuts0 = OL.Camera(center, dist, off=off), V.SO.cuts_of(d)
    for i, s in enumerate(S):
        if not any(V.more_points(d, p, base, sight, cuts0, 1) for p in s["parts"]):
            R.warn("systems/%d" % i, "nothing of '%s' can be seen in the opening view, so the legend names a colour the reader does not find" % s["name"], "Open the cut wider, add a part of it that shows, or leave the system out.")
    texts = [r for k in V.captions_of(d) for nm, r in V.page_blocks(d, k).items() if "of the page" not in nm]
    texts += [r for st in states.values() for r in st["world"]["rects"]] + [n["box"] for n in d.get("names") or []]
    texts = [list(r) for r in {tuple(round(v, 1) for v in r) for r in texts}]
    lines = [P for st in states.values() for P in rests(d, F, st)] + [P for r in d["routes"].values() for N in r.get("names") or [] if N for P in N]
    taken, cell = NM.Field(), 4.0 / OL.scale_of(d, dist)
    for r in texts:
        taken.rect(r, SPEC["clear"])
    cells = {(int(q[0] // NM.CELL), int(q[1] // NM.CELL)) for v in scene.views for c in v["occ"].values() for q in c}
    for x, y in cells:
        taken.rect([(x + 0.5) * NM.CELL, (y + 0.5) * NM.CELL] * 2, SPEC["clear"] + NM.CELL / 2)
    for m in [m for v in scene.views for m in v["marks"] or []]:
        taken.rect(m, SPEC["clear"])
    taken.close()
    pts = {}
    for q in scene.parts + scene.flows.get(id(OL.OPENING), []):
        pts.setdefault((q[0] // cell, q[1] // cell, q[2] // cell), q)
    pts = list(pts.values()) + NM.rims(d, 6 / OL.scale_of(d, dist))
    body = NM.Field()       # the drawing in every view the reader can turn to
    for a, e in NM.turn_nodes():
        body.view(OL.Camera(center, dist, a, e, 0, off), pts)
    for i, st in enumerate(steps):
        body.view(OL.Camera(center, dist, *(st.get("camera") or [0, 0]), st.get("pan", 0), off), pts)
    body.close()
    X0, X1, Y0, Y1 = SPEC["area"]
    seen = [q for c in scene.views[0]["occ"].values() for q in c]
    hero = [min(q[0] for q in seen), min(q[1] for q in seen), max(q[0] for q in seen), max(q[1] for q in seen)]
    edges = sorted({r[0] for r in texts if X0 <= r[0] < X1})
    spots = []
    for k, (cols, w, h, xs) in enumerate(shapes_of(V, S)):
        for x in sorted({4 * i for i in range(math.ceil(X0 / 4), int((X1 - w) / 4) + 1)} | {e for e in edges if e + w <= X1}):
            for y in range(Y0, int(Y1 - h) + 1, 4):
                r = [x, y, x + w, y + h]
                if taken.free(r) and body.free(r, SPEC["clear"]):       # near the drawing, in line with a text, not squeezed in
                    cost = 5 * k + 0.5 * max(0, V.gap(r, hero)) + (0 if x in edges else 12) + 0.05 * abs((x + w / 2) - (hero[0] + hero[2]) / 2)
                    spots.append((cost + sum(8 for q in texts if V.gap(r, q) < 24), r, cols, xs))
    best = next((q for q in sorted(spots, key=lambda q: (q[0], q[1])) if not any(RO.hits(a, b, q[1], RO.M + 2) for P in lines for a, b in zip(P, P[1:]))), None)
    said = ", ".join("%s %s" % (s["name"], s["color"]) for s in S)
    if best is None:
        R.notes.append("the drawing is coloured by system (%s), but no place on the page is free for the legend in every step and view: it was left out. The labels still name the parts; shorter names for the systems, or a label less, would make room" % said)
        return
    _, r, cols, xs = best
    d["legend"] = {"box": [round(v, 1) for v in r], "columns": [round(x, 1) for x in xs], "line": SPEC["line"]}
    R.notes.append("the drawing is coloured by system: %s; the legend stands at %d, %d" % (said, r[0], r[1]))
