"""The small labels: bare names for parts that deserve a name but no sentence. They are placed last, when the framing, the
labels, their lines, the magnifier and the boxes all stand: a name takes a place that is free then, or it is left out
(the last in the list first), and nothing ever moves or shrinks for it. The page follows the same rule (player-2.js):
in every state the other lines come first, and a name shows only where the drawing and those lines leave it alone.
Python standard library only."""
import copy
import math

import body as BD
import free as FR
import joint as JT
import lens as LN
import mech as MX
import moves as MV
import outline as OL
import route as RO

SPEC = RO.LAYOUT["names"]
SIZE, LINE_H, CELL = SPEC["size"], SPEC["line"], 4
GW, GH = 1280 // CELL, 800 // CELL


class Field:
    """what is taken on the page, as counts over small cells, so that thousands of places can be tried"""
    def __init__(self):
        self.a = [bytearray(GW) for _ in range(GH)]
        self.s = None

    def rect(self, r, m):
        x0, x1 = max(0, int(math.floor((r[0] - m) / CELL))), min(GW, int(math.ceil((r[2] + m) / CELL)))
        for y in range(max(0, int(math.floor((r[1] - m) / CELL))), min(GH, int(math.ceil((r[3] + m) / CELL)))):
            if x1 > x0:
                self.a[y][x0:x1] = b"\x01" * (x1 - x0)

    def points(self, occ):
        for cell in occ.values():
            for q in cell:
                x, y = int(q[0] // CELL), int(q[1] // CELL)
                if 0 <= x < GW and 0 <= y < GH:
                    self.a[y][x] = 1

    def view(self, cam, pts):
        """the drawing seen by a camera (OL.Camera.project, written out: this runs over every point of fifteen views)"""
        W, H = OL.W, OL.H
        (x0, _, x2), (y0, y1, y2), (z0, z1, z2) = cam.x, cam.y, cam.z
        D, c0, t, up, a = cam.dist, cam.center + cam.pan, cam.t, cam.up, self.a
        kx, ky, ax, ay = 0.5 * W / (t * W / H), 0.5 * H / t, 0.5 * W - OL.P("OX") + cam.off[0], 0.5 * H - OL.P("OY") + cam.off[1]
        for p in pts:
            wx, wy, wz = (p[0], p[1] - c0, p[2]) if up else (p[1] - c0, -p[0], p[2])
            vz = D - wx * z0 - wy * z1 - wz * z2
            if vz > 1e-6:
                x, y = int((wx * x0 + wz * x2) / vz * kx + ax) // CELL, int(ay - (wx * y0 + wy * y1 + wz * y2) / vz * ky) // CELL
                if 0 <= x < GW and 0 <= y < GH:
                    a[y][x] = 1
        return self

    def close(self):
        s = [[0] * (GW + 1)]
        for row in self.a:
            up, run, out = s[-1], 0, [0]
            for i, v in enumerate(row):
                run += v
                out.append(up[i + 1] + run)
            s.append(out)
        self.s = s
        return self

    def free(self, r, m=0.0):
        x0, x1 = max(0, int((r[0] - m) // CELL)), min(GW, int((r[2] + m) // CELL) + 1)
        y0, y1 = max(0, int((r[1] - m) // CELL)), min(GH, int((r[3] + m) // CELL) + 1)
        return self.s[y1][x1] - self.s[y0][x1] - self.s[y1][x0] + self.s[y0][x0] == 0


def layouts(V, text):
    """the ways to set a name: on one line, or on two of about equal length; [(lines, width, height)]"""
    w = lambda t: V.text_width(t, SIZE) * 1.02 + 2
    ws = [(" " * apart + q) for q, apart in V.LA.pieces(text)]
    out = [([text], w(text), LINE_H)]
    if len(ws) > 1:
        two = min((["".join(ws[:k]).strip(), "".join(ws[k:]).strip()] for k in range(1, len(ws))), key=lambda L: max(w(x) for x in L))
        out.append((two, max(w(x) for x in two), 2 * LINE_H))
    return out


class Eye:
    """what a reader sees of a point: as the labels judge it (validate.Sight), and dense rows of blades hide what is behind
    them too. A label's line may end on a blade in front of its part; a small name is easily taken for the wrong thing"""
    def __init__(self, sight, d):
        self.sight, F = sight, OL.Frame(d)
        self.L, self.rows = self.sight.L, []
        self.fine = copy.copy(sight)        # the same, shape by shape: for a piece, the other pieces of its part hide it too
        self.fine.nodes = []
        self.rooms = {}         # the hollows of each part, by part and by part/shape: their walls are looked at from within
        for p in d["parts"]:
            for sh in p.get("shapes", []):
                if sh.get("type") == "hollow" and sh.get("of") in BD.KNOWN:
                    S = BD.solid(d, BD.KNOWN[sh["of"]])
                    h = next((x for x in S.hollows if x[0] == sh["name"]), None)
                    for k in (p["id"], "%s/%s" % (p["id"], sh["name"])) if h else ():
                        self.rooms.setdefault(k, []).append((S, h))
        for n in sight.nodes:
            m = copy.copy(n)
            m.pid = "%s/%s" % (n.pid, FR.plain_name(n.sh.get("name")) or "")
            self.fine.nodes.append(m)
        for p in d["parts"]:
            for sh in p.get("shapes", []):
                if sh.get("type") == "blades" and sh.get("count", 0) >= 16:
                    for s in sh["at"] if isinstance(sh["at"], list) else [sh["at"]]:
                        ch = max(sh["chord"]) if isinstance(sh["chord"], list) else sh["chord"]
                        self.rows.append((p["id"], s, ch * 0.45, F.radius(sh["hub"], s), F.radius(sh["tip"], s), None if sh.get("spool") else sh.get("cutWith")))

    def at(self, shape):
        """this eye, looking for one named piece of a part"""
        e = copy.copy(self)
        e.shape = shape
        return e

    shape = None

    def sees(self, p, pid, cam, cuts):
        S, who_ = (self.sight, pid) if self.shape is None else (self.fine, "%s/%s" % (pid, self.shape))
        back = cam.z if cam.up else (-cam.z[1], cam.z[0], cam.z[2])
        # the labels' test forgives what lies within a hair of the point (0.018 of the length): a casing right at the tips of
        # its vanes would not count. Asked from a little behind the point, it does
        q = [p[k] - back[k] * self.L * 0.016 for k in range(3)]
        if not S.sees(p, who_, cam, cuts):
            return False
        # (behind the wall of a hollow lies the solid it is dug out of: asked from there it would always be hidden)
        wall = any(abs(room.hollow(h, p)) < 0.012 * self.L for room, h in self.rooms.get(who_, ()))
        if not wall and not S.sees(tuple(q) + tuple(p[3:]), who_, cam, cuts):
            return False
        for i in range(1, 40):
            q = [p[k] + back[k] * self.L * 0.012 * i for k in range(3)]
            r = math.hypot(q[0], q[2])
            for who, s, half, r0, r1, layer in self.rows:
                if who != pid and abs(q[1] - s) < half and r0 < r < r1:
                    w = cuts.get(layer) if layer else None
                    if not (w and w[0] <= math.degrees(math.atan2(q[0], q[2])) <= w[1]):
                        return False
        return True


def rims(d, step_len):
    """points on the rims of bevelled plates, as a name stands closer to the drawing than anything else does; along the
    sides of long rods, whose outline knows only their ends; and across the edge of thick plates, whose outline knows only
    their two faces"""
    rods = []
    for p in d["parts"]:
        for sh in p.get("shapes", []):
            if sh.get("type") == "cylinder" and sh["length"] > 6 * step_len and not sh.get("_mech"):
                m = int(sh["length"] / step_len)
                rods += OL.along(d, sh, p["id"], [i / m for i in range(1, m)])
            if sh.get("type") == "plate" and sh.get("plane", "side") == "side" and sh["thickness"] > 2 * step_len and not sh.get("_mech"):
                m = int(sh["thickness"] / step_len) + 1
                q = OL.sample_parts({"walls": d.get("walls"), "parts": [{"id": p["id"], "shapes": [sh]}]}, 5 * step_len, 24)      # in pairs: a point on one face, the same on the other
                rods += [tuple(a[k] + (b[k] - a[k]) * i / m for k in range(3)) + (p["id"],) for a, b in zip(q[::2], q[1::2]) for i in range(1, m)]
    return bevels(d, step_len) + rods


def bevels(d, step_len, least=0):
    """points on the rims of bevelled plates: the page draws such a plate wider than its outline by the bevel (those with a
    bevel above `least`)"""
    parts = []
    for p in d["parts"]:
        for sh in p.get("shapes", []):
            b = sh.get("bevel") or 0
            if sh.get("type") != "plate" or b <= least:
                continue
            o = [tuple(q[:2]) for q in sh["outline"]]
            o = [q for i, q in enumerate(o) if math.dist(q, o[i - 1]) > 1e-9]
            turn = 1 if sum(o[i - 1][0] * q[1] - q[0] * o[i - 1][1] for i, q in enumerate(o)) > 0 else -1
            out = []
            for i, q in enumerate(o):
                n1, n2 = [(turn * (v[1] - u[1]) / math.dist(u, v), -turn * (v[0] - u[0]) / math.dist(u, v)) for u, v in ((o[i - 1], q), (q, o[(i + 1) % len(o)]))]
                k = b / max(0.4, 1 + n1[0] * n2[0] + n1[1] * n2[1])
                out.append([q[0] + (n1[0] + n2[0]) * k, q[1] + (n1[1] + n2[1]) * k])
            parts.append({"id": p["id"], "shapes": [dict(sh, outline=out, thickness=max(1e-4, sh["thickness"] - 2 * b))]})
    return OL.sample_parts({"walls": d.get("walls"), "parts": parts}, step_len, 24) if parts else []


def turn_nodes():
    """the turned views in which each name's place is tried: five across, three up and down"""
    T = OL.P("TURN")
    a0, a1, e0, e1 = min(t[0] for t in T), max(t[0] for t in T), min(t[1] for t in T), max(t[1] for t in T)
    return [(a, e) for e in (e0, 0, e1) for a in (a0, a0 / 2, 0, a1 / 2, a1)]


def targets(V, d, n, sight, base, cuts0):
    """the points a name's lines may go to in the opening view: one list for a single line, one list for each prong of a
    fork; for each list whether any of it can be seen; and the piece it belongs to. The last result: other choices of
    pieces a fork may go to instead"""
    F = OL.Frame(d)
    pid = n["part"]
    part = next(p for p in d["parts"] if p["id"] == pid)
    see = lambda a: sight.sees(OL.spot(F, a), pid, base, cuts0)

    def of(shapes):
        eye = sight.at(FR.plain_name(shapes[0]["name"])) if shapes and shapes[0].get("name") and len({FR.plain_name(q.get("name")) for q in shapes}) == 1 else sight
        if len(shapes) == 1 and shapes[0].get("type") == "spout":       # half a thin tube, painted on one side only: point at its root
            at = shapes[0]["at"]
            q = [at[0], at[1], at[2] if len(at) > 2 else 0]
            return [q] if eye.sees(OL.loc(*F.point(q)), pid, base, cuts0) else []
        alone = dict(d, parts=[dict(p, shapes=shapes) if p["id"] == pid else p for p in d["parts"]])
        return V.lasting(alone, pid, V.more_points(alone, pid, base, eye, cuts0), base, eye, cuts0)
    named = lambda k: [sh for sh in part["shapes"] if sh.get("name") == k or sh["type"] == "solid" and FR.plain_name(sh.get("name")) == k]
    if isinstance(n.get("fork"), list):
        out = [[a] if isinstance(a, list) else of(named(a)) for a in n["fork"]]
        return out, [bool(g) and (see(g[0]) if isinstance(a, list) else True) for g, a in zip(out, n["fork"])], [None if isinstance(a, list) else a for a in n["fork"]], []
    if n.get("fork"):           # so many like pieces of one shape: neighbouring rows, or neighbours round a ring
        page = lambda a: base.project([OL.spot(F, a)])[0]
        sh, k = named(n["shape"])[0], n["fork"]
        at = sh.get("at") if sh["type"] == "blades" and isinstance(sh.get("at"), list) else None
        groups = [g for g in ([of([dict(sh, at=[s])]) for s in at] if at else [[a] for a in of([sh])]) if g]
        if at and groups:       # where each row stands on the page, measured along one line of the machine
            r, _, ph = groups[0][0][:3]
            spot = {id(g): page([r, sum(a[1] for a in g) / len(g), ph]) for g in groups}
        else:
            spot = {id(g): page(g[0]) for g in groups}
        groups.sort(key=lambda g: spot[id(g)][0])
        sets = []
        for i in range(len(groups)):
            pick = [groups[i]]
            for g in groups[i + 1:]:
                if len(pick) < k and math.dist(spot[id(g)], spot[id(pick[-1])]) >= 24:
                    pick.append(g)
            if len(pick) == k:      # close neighbours, and of those the rows seen best
                sets.append((abs(math.dist(spot[id(pick[0])], spot[id(pick[-1])]) - 34 * (k - 1)) - 3 * min(len(g) for g in pick), pick))
        sets = [q for _, q in sorted(sets, key=lambda q: q[0])[:6]]
        return (sets[0], [True] * k, [n["shape"]] * k, sets[1:]) if sets else ([[]], [False], [None], [])
    if n.get("anchors"):
        st = V.BD.Steady(d)
        ok = [a for a in n["anchors"] if see(a)]
        ok = [a for a in ok if len(a) > 3 or st.ok(pid, OL.spot(F, a), base)] or ok
        return [ok], [bool(ok)], [None], []
    pts = of(named(n["shape"]) if n.get("shape") else part["shapes"])
    return [pts], [bool(pts)], [n.get("shape")], []


def clear_round(d, F, st, tied, riding, box, world, thetas):
    """does this name keep clear wherever the crank takes the lines? Its own ([(path, point)]) of texts, the magnifier and
    every other line, and the others, which ride too, of its words"""
    import validate as V
    for th in thetas:
        MX.use(d, th)
        go = lambda P, a: P[:-1] + [st["cam"].project([OL.spot(F, a)])[0] or P[-1]] if a and len(a) > 3 else P
        mine, rest = [go(P, a) for P, a in tied], [go(P, a) for P, a in riding] + ([st["lens"]] if st["lens"] else [])
        if any(V.line_problems({"labels": [P], "lens": None, "boxes": []}, world) or any(RO.line_gap(P, Q) < 4 for Q in rest) for P in mine) or any(RO.hits(a, b, box, 6) for Q in rest for a, b in zip(Q, Q[1:])):
            return False
    return True


def swept(d, F, st, box):
    """does a line that goes with a moving part (between two positions) pass over these words anywhere on its way?"""
    m = d.get("_move")
    ride = [(P, a) for P, a in st["ride"] if a and len(a) > 3 and str(a[3]).startswith("move ")] if m and st.get("stand") else []
    if not ride:
        return False
    try:
        for v in MV.whole(m, st["stand"][-1]):
            MV.use(d, v)
            if any(RO.hits(P[-2], st["cam"].project([OL.spot(F, a)])[0] or P[-1], box, RO.M) for P, a in ride):
                return True
    finally:
        MV.use(d, st["stand"][-1])
    return False


def met(d, F, st, paths, spans):
    """does a line that goes with a moving part come across one of these lines of a name, anywhere it is shown?"""
    m = d.get("_move")
    ride = [(P, a) for P, a in st["ride"] if a and len(a) > 3 and str(a[3]).startswith("move ")] if m and st.get("stand") else []
    sp = (spans or {}).get("lens")
    if not ride:
        return False
    try:
        for v in MV.whole(m, st["stand"][-1]):
            MV.use(d, v)
            for P, a in ride:
                if P is st.get("eye") and sp and not sp[0] - 0.05 <= v[a[3][5:]] <= sp[1] + 0.05:      # (the magnifier's line fades out there)
                    continue
                Q = P[:-1] + [st["cam"].project([OL.spot(F, a)])[0] or P[-1]]
                if any(RO.line_gap(Q, x) < 4 for x in paths):
                    return True
    finally:
        MV.use(d, st["stand"][-1])
    return False


def span(V, d, F, st, world, box, P, a, ride, sees):
    """how far a name's line stays right as its part moves: None for all the way (or when it stands still), else [from, to]"""
    if not a or len(a) < 4 or not str(a[3]).startswith("move "):
        return None
    m, plan = d["_move"], st["stand"][-1]
    go = lambda P, a: P[:-1] + [st["cam"].project([OL.spot(F, a)])[0] or P[-1]] if a and len(a) > 3 else P

    def right(v):
        MV.use(d, dict(plan, **{k: v for k in m.like(a[3][5:])}))
        Q = go(P, a)
        if V.line_problems({"labels": [Q], "lens": None, "boxes": []}, world) or any(RO.line_gap(Q, go(S, b)) < 4 for S, b in ride):
            return 0
        return 2 if sees(a) else 1
    return V.extent_of(plan[a[3][5:]], right)


def place(V, R, d, center, dist, off, scene, states, sight):
    """choose the places, then route every name in every plain view; states: {key: {cam, cuts, step, world, lines}} as
    route_lines left them. d["names"] keeps only what is shown, with its place, its lines and where it must hide"""
    names = d.get("names") or []
    if not names:
        d.pop("names", None)
        return
    F, M = OL.Frame(d), SPEC["clear"] + (4 if OL.ORIENT["both"] else 0)       # (beside the machine the streaks of a flow come close)
    cuts0 = V.SO.cuts_of(d)
    sight, base = Eye(sight, d), OL.Camera(center, dist, off=off)
    title = {p["id"]: p.get("name", p["id"]) for p in d["parts"]}
    steps = d["steps"]
    # what no name may come near, in any state: every text, control, box, picture and the magnifier
    fixed_rects = [r for k in V.captions_of(d) for nm, r in V.page_blocks(d, k).items() if "of the page" not in nm]
    fixed_rects += [r for st in states.values() for r in st["world"]["rects"]]
    fixed_rects = [list(r) for r in {tuple(round(v, 1) for v in r) for r in fixed_rects}]
    taken = Field()
    for r in fixed_rects + [V.label_rect(d, l, l["slot"])[0] for l in d["labels"]]:       # a label keeps the whole width of its place
        taken.rect(r, 0)
    taken.close()
    hero = Field()
    hero.points(scene.views[0]["occ"])
    rim = rims(d, 6 / OL.scale_of(d, dist)) + JT.pushed(d, F, scene.parts)
    hero.view(base, rim).close()
    step_view = {v["step"]: v for v in scene.views if v["step"] is not None}
    step_hero = {}
    for i, v in step_view.items():
        step_hero[i] = Field()
        step_hero[i].points(v["occ"])
        step_hero[i].view(OL.Camera(center, dist, *(steps[i].get("camera") or [0, 0]), steps[i].get("pan", 0), off), rim)
        for m in v["marks"]:
            step_hero[i].rect(m, 0)
        step_hero[i].close()
    seen_in = {}

    def ends(j, st, key):
        """the points of name j that show in this view, as page points"""
        MX.use(d, st.get("theta"))
        MV.use(d, (st.get("stand") or [None])[-1])
        out = []
        for group, piece in zip(goal[j], pieces[j]):
            g = []
            for k, a in enumerate(group):
                q = st["cam"].project([OL.spot(F, a)])[0]
                kk = (key[0] == "s" and key, j, str(a)) + ((str(st["stand"][-1]),) if st.get("stand") else ())
                if kk not in seen_in:
                    seen_in[kk] = (sight.at(piece) if piece else sight).sees(OL.spot(F, a), names[j]["part"], st["cam"], st["cuts"])
                if q and seen_in[kk]:
                    g.append({"p": q, "k": k * 2.0, "a": a})
            out.append(g)
        return out if all(out) else []

    MV.use(d, (states["open"].get("stand") or [None])[-1])
    goal, pieces, others, live = [], [], [], []
    body = Field().view(base, scene.parts + rim).close()
    for j, n in enumerate(names):
        g, ok, of, more = targets(V, d, n, sight, base, cuts0)
        goal.append(g)
        others.append(more)
        pieces.append(of)
        for a in [a for q in g for a in q] if all(ok) and (n.get("anchors") or isinstance(n.get("fork"), list)) else []:
            q = base.project([OL.spot(F, a)])[0]        # nothing: so far off that it is behind the reader
            if not q or body.free([q[0] - 5, q[1] - 5, q[0] + 5, q[1] + 5]):
                R.err("names/%d/%s" % (j, "fork" if n.get("fork") else "anchors"), "the point %s of '%s' lies beside the drawing, not on it" % (a, n.get("name") or title[n["part"]]),
                      "Give a point on the surface: r as the profile has it at that s; or name the shape and let the build find points.")
        if not all(ok):
            what = n.get("name") or title[n["part"]]
            if n.get("fork"):
                R.err("names/%d/fork" % j, "not every one of the like pieces of '%s' can be seen in the opening view" % what, "Fork only to pieces the reader sees, facing the reader and outside the cut; or point to one of them.")
            else:
                why = sight.fine.hider(d, n["part"], n.get("shape"), base, cuts0)
                R.err("names/%d" % j, "nothing of '%s' can be seen in the opening view%s" % (what, ": " + why if why else ""),
                      "Cut what stands before it, look from another side (\"seen\"), or name something the reader does see." if d.get("_free") else "Name a part the reader sees, or give [r, s, phi] anchors that face the reader, outside the cut.")
        else:
            live.append(j)
    if R.errors:
        return
    op = states["open"]
    open_lines = op["lines"]
    X0, X1, Y0, Y1 = SPEC["area"]
    away = lambda r, q: math.hypot(max(r[0] - q[0], 0, q[0] - r[2]), max(r[1] - q[1], 0, q[1] - r[3]))

    def places(j, E, close=False):
        """the places near its part that name j could take on the opening page, best first: [(cost, box, lines of text, lines)].
        close: more of them, side by side, and a little further off"""
        spots, reach, found = [e["p"] for g in E for e in g], SPEC["reach"] * (1.25 if close else 1), []
        dx, dy, most, keep = (4, 3, 6, 3 * SPEC["keep"]) if close else (6, 4, 2, SPEC["keep"])
        for lines, w, h in layouts(V, names[j].get("name") or title[names[j]["part"]]):
            y = max(Y0, dy * math.floor((min(p[1] for p in spots) - reach - h) / dy))
            while y <= min(Y1 - h, max(p[1] for p in spots) + reach):
                x = max(X0, dx * math.floor((min(p[0] for p in spots) - reach - w) / dx))
                while x <= min(X1 - w, max(p[0] for p in spots) + reach):
                    r = [x, y, x + w, y + h]
                    if taken.free(r, 16) and hero.free(r, M):
                        far = max(min(away(r, e["p"]) for e in g) for g in E)
                        if far <= reach:
                            found.append((far + 6 * (len(lines) - 1), r, lines))
                    x += dx
                y += dy
        found.sort(key=lambda q: q[0])
        kept, cells = [], {}
        for _, r, lines in found:
            cell = (int(r[0] // 36), int(r[1] // 24))
            if cells.get(cell, 0) >= most or len(kept) >= keep:
                continue
            if any(RO.hits(a, b, r, RO.M) for P in open_lines for a, b in zip(P, P[1:])):
                continue
            got = RO.name_lines({"starts": RO.name_starts(r, len(lines)), "targets": E, "own": r}, op["world"], open_lines, bent=False)
            if not got:
                continue
            cost = got[1] + 6 * (len(lines) - 1) + max(0, max(RO.length(P) for P in got[0]) - 110) * 0.9      # near its part before all
            cost += sum(12 for q in fixed_rects if V.gap(r, q) < 24)
            for i, F_ in step_hero.items():       # better a place that lasts through the steps
                if not F_.free(r, M) or any(RO.hits(a, b, r, RO.M) for P in states["s%d" % i]["lines"] for a, b in zip(P, P[1:])):
                    cost += 45 if names[j]["part"] in steps[i]["zone"] else 25
            cells[cell] = cells.get(cell, 0) + 1
            kept.append((cost, r, lines, got[0]))
        return kept

    def offered(j, close=False):
        kept, first = [], goal[j]
        for k, g in enumerate([first] + others[j]):       # a fork may go to other neighbours of its row
            goal[j] = g
            kept += [(c + 3 * k, r, lines, P, g) for c, r, lines, P in places(j, ends(j, op, "open"), close)]
        if close:
            goal[j] = first
        return sorted(kept, key=lambda q: q[0])[:SPEC["keep"] * (3 if close else 1)]
    options = [offered(j) for j in range(len(names))]
    beside, tight = {}, set()

    def together(j, a, k, b):
        """may name j stand at its place a while name k stands at its place b?"""
        if (j, a, k, b) not in beside:
            r, P, q, S = options[j][a][1], options[j][a][3], options[k][b][1], options[k][b][3]
            beside[(j, a, k, b)] = V.gap(r, q) >= (SPEC["mates"] if j in tight and k in tight else 16) and not any(RO.hits(u, v, q, RO.M) for p in P for u, v in zip(p, p[1:])) and not any(RO.hits(u, v, r, RO.M) for p in S for u, v in zip(p, p[1:])) \
                and all(RO.line_gap(p, s) >= RO.LINE["apart"] for p in P for s in S)
        return beside[(j, a, k, b)]
    n = len(names)

    def choose():
        beam = [(0.0, ())]      # the first names count most: a later one is left out before an earlier one
        for j in range(n):
            nxt = []
            for cost, got in beam:
                nxt += [(cost + options[j][a][0], got + (a,)) for a in range(len(options[j])) if all(b is None or together(j, a, k, b) for k, b in enumerate(got))]
                nxt.append((cost + 1000.0 * 2 ** (n - 1 - j), got + (None,)))
            nxt.sort(key=lambda q: q[0])
            beam = nxt[:SPEC["beam"]]
        return [None if a is None else options[j][a] for j, a in enumerate(beam[0][1])]
    best = choose()
    # small pieces side by side (the bones in an ear) want their names in one spot of free paper: these may stand closer together
    spot = [[e["p"] for g in E for e in g] for E in (ends(j, op, "open") for j in range(n))]
    small = [bool(q) and max(max(p[i] for p in q) - min(p[i] for p in q) for i in (0, 1)) <= SPEC["small"] for q in spot]
    mates = lambda j: [k for k in range(n) if k != j and small[j] and small[k] and min(math.dist(p, q) for p in spot[j] for q in spot[k]) <= SPEC["small"]]
    for j in range(n):
        if not best[j] and mates(j):
            tight |= {j, *mates(j)}
    if tight:
        kept, options = (options, best), [offered(j, True) if j in tight else L for j, L in enumerate(options)]
        beside.clear()
        best = choose()
        if sum(map(bool, best)) <= sum(map(bool, kept[1])):      # nothing gained: as they stood
            (options, best), tight = kept, set()
            beside.clear()
    if d.get("_mech"):          # a place whose line is crossed as the crank turns is no place: then only those that stay clear all the way round
        seen_, turns_ = {}, V.round_of(d["_mech"], None)

        def clear(j, o):
            k = (j, str(o[1]), str(o[3]))
            if k not in seen_:
                E = [e for g in ends(j, op, "open") for e in g]
                tied = [(P, next((e["a"] for e in E if math.dist(e["p"], P[-1]) < 1e-6), None)) for P in o[3]]
                seen_[k] = clear_round(d, F, op, tied, list(op.get("tied") or []), o[1], op["world"], turns_)
                MX.use(d, op.get("theta"))
            return seen_[k]
        if any(o and not clear(j, o) for j, o in enumerate(best)):
            options = [[o for o in L if clear(j, o)] or L for j, L in enumerate(options)]
            beside.clear()
            best = choose()
    # the turned views: where the drawing comes within 16 px of a name, the name goes while the reader looks from there
    pts, cell = {}, 4.0 / OL.scale_of(d, dist)
    for q in scene.parts + scene.flows.get(id(OL.OPENING), []):      # one point for every 4 px of the drawing's body is enough
        pts.setdefault((q[0] // cell, q[1] // cell, q[2] // cell), q)
    pts = list(pts.values()) + rim
    turned = [Field().view(OL.Camera(center, dist, a, e, 0, off), pts).close() for a, e in turn_nodes()] if any(best) else []
    shown = [j for j in range(n) if best[j]]
    out = []
    for j in shown:
        _, r, lines, _, goal[j] = best[j]
        o = {"part": names[j]["part"], "name": names[j].get("name") or title[names[j]["part"]], "lines": lines, "box": [round(v, 1) for v in r], "to": [g[:8] for g in goal[j]],
             "turn": "".join("1" if f.free(r, M) else "0" for f in turned), "steps": "".join("1" if step_hero[i].free(r, M) else "0" for i in range(len(steps)))}
        out.append((j, r, len(lines), o))
    routes, count = d["routes"], {}
    for key, st in states.items():
        got, own, riding = list(st["lines"]), [], list(st.get("tied") or [])
        for j, r, nl, o in out:
            i = int(key[1:]) if key[0] == "s" else None
            res = None
            if (i is None or o["steps"][i] == "1") and not any(RO.hits(a, b, r, RO.M) for P in got for a, b in zip(P, P[1:])) and not swept(d, F, st, r):
                E = ends(j, st, key)
                world = dict(st["world"], rects=st["world"]["rects"] + [q for jj, q, _, _ in out if jj != j])
                if E:
                    res = RO.name_lines({"starts": RO.name_starts(r, nl), "targets": E, "own": r}, world, got)
                if res and d.get("_mech"):       # its part moves: is the way clear wherever it goes?
                    tied = [(P, next((e["a"] for g in E for e in g if e["p"] == P[-1]), None)) for P in res[0]]
                    if not clear_round(d, F, st, tied, riding, r, world, V.round_of(d["_mech"], steps[i].get("crank") if i is not None else None)):
                        res = None
                    else:
                        riding += tied
                    MX.use(d, st.get("theta"))
            if res and st.get("stand") and met(d, F, st, res[0], routes[key].get("spans")):
                res = None
            if res and st.get("stand"):
                end = [(P, next((e["a"] for g in E for e in g if e["p"] == P[-1]), None)) for P in res[0]]
                w_ = [span(V, d, F, st, world, r, P, a, [q for q in end if q[0] is not P] + st["ride"], lambda b, j=j: (sight.at(pieces[j][0]) if pieces[j] and pieces[j][0] else sight).sees(OL.spot(F, b), names[j]["part"], st["cam"], st["cuts"])) for P, a in end]
                if any(w_):
                    routes[key].setdefault("spans", {}).setdefault("names", {})[str(len(own))] = w_
                st["ride"] = st["ride"] + end
                MV.use(d, st["stand"][-1])
            own.append([[[round(x, 2), round(y, 2)] for x, y in P] for P in res[0]] if res else None)
            if res:
                got += res[0]
        MX.use(d, None)
        MV.use(d)
        routes[key]["names"] = own
        count[key] = sum(q is not None for q in own)
    if out:
        d["names"], st_ = [o for _, _, _, o in out], V.BD.Steady(d)
        for o in d["names"] if st_.on else []:
            for g in o["to"]:
                g[:] = [list(a) for a in g]
                st_.tag(o["part"], g, base)
    else:
        d.pop("names")
        for r in routes.values():
            r.pop("names", None)
    left = [names[j].get("name") or title[names[j]["part"]] for j in range(n) if not best[j]]
    st_ = [count["s%d" % i] for i in range(len(steps))]
    R.notes.append("small labels: %d of %d placed%s%s" % (len(out), n, "; in the steps %s" % (str(st_[0]) if len(set(st_)) == 1 else ", ".join(map(str, st_))) if out else "",
                                                         " (no free place near its part for: %s. More room: put it first in `names`, give it an `anchors` point nearer the free paper, take out another name or shorten a label beside it; or say the name inside the label of its part)" % ", ".join(left) if left else ""))
