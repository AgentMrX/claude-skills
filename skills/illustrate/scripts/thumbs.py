"""Step thumbnails drawn from the subject itself: its silhouette in the opening view, the step's parts coloured, and
the step's key mark (air in, a turn, heat, a squeeze, air out). The build adds them to steps that have no `thumb`.
Standard library only.
"""
import math

import lens as LN
import mech as MX
import outline as OL

GW, GH = 204, 104          # grid cells (half view units) for a 102 by 52 view
VIEW = [0, 0, 102, 52]
PAD = 4


def splat(points, to_cell, rad=1.6):
    ri = int(math.ceil(rad))
    at = set()
    for p in points:
        cx, cy = to_cell(p)
        at.add((int(cx), int(cy)))
    cells = set()
    for dy in range(-ri, ri + 1):
        for dx in range(-ri, ri + 1):
            if dx * dx + dy * dy <= rad * rad:
                cells.update([(x + dx, y + dy) for x, y in at])
    return {(x, y) for x, y in cells if 0 <= x < GW and 0 <= y < GH}


def fill_holes(cells):
    rows = [bytearray(GW) for _ in range(GH)]       # 0 free, 1 taken, 2 reached from outside; filled run by run
    for x, y in cells:
        if 0 <= x < GW and 0 <= y < GH:
            rows[y][x] = 1
    stack = [(x, y) for x in range(GW) for y in (0, GH - 1)] + [(x, y) for y in range(GH) for x in (0, GW - 1)]
    while stack:
        x, y = stack.pop()
        row = rows[y]
        if row[x]:
            continue
        a = b = x
        while a > 0 and not row[a - 1]:
            a -= 1
        while b < GW - 1 and not row[b + 1]:
            b += 1
        row[a:b + 1] = b"\x02" * (b + 1 - a)
        for v in (y - 1, y + 1):
            if 0 <= v < GH:
                k = rows[v].find(0, a, b + 1)
                while k >= 0:           # one place in every free run beside this one
                    stack.append((k, v))
                    while k <= b and not rows[v][k]:
                        k += 1
                    k = rows[v].find(0, k, b + 1)
    return {(x, y) for y in range(GH) for x, v in enumerate(rows[y]) if v != 2}


def contours(cells):
    """marching squares: closed loops along the edge of the cell set, in cell corner coordinates"""
    rows = [0] * (GH + 2)       # each row as one number, a bit for a cell (x + 1): only the squares on an edge are looked at
    for x, y in cells:
        rows[y + 1] |= 1 << (x + 1)
    segs = {}
    for y in range(-1, GH):
        A, D = rows[y + 1], rows[y + 2]
        edge = (A | A >> 1 | D | D >> 1) & ~(A & A >> 1 & D & D >> 1)
        while edge:
            x = (edge & -edge).bit_length() - 2
            edge &= edge - 1
            k = (A >> x + 1 & 1) * 8 + (A >> x + 2 & 1) * 4 + (D >> x + 2 & 1) * 2 + (D >> x + 1 & 1)
            T, Rr, B, L = (x + 1, y + 0.5), (x + 1.5, y + 1), (x + 1, y + 1.5), (x + 0.5, y + 1)
            table = {1: [(L, B)], 2: [(B, Rr)], 3: [(L, Rr)], 4: [(Rr, T)], 5: [(L, T), (Rr, B)], 6: [(B, T)], 7: [(L, T)],
                     8: [(T, L)], 9: [(T, B)], 10: [(T, Rr), (B, L)], 11: [(T, Rr)], 12: [(Rr, L)], 13: [(Rr, B)], 14: [(B, L)]}
            for s, e in table[k]:
                segs.setdefault(s, []).append(e)
    loops = []
    while segs:
        start = next(iter(segs))
        loop = [start]
        cur = start
        while True:
            nxt = segs.get(cur)
            if not nxt:
                break
            e = nxt.pop()
            if not nxt:
                del segs[cur]
            if e == start:
                break
            loop.append(e)
            cur = e
        if len(loop) > 6:
            loops.append(loop)
    return loops


def simplify(pts, tol):
    if len(pts) < 4:
        return pts
    def dp(a, b):
        if b <= a + 1:
            return [pts[a]]
        (x0, y0), (x1, y1) = pts[a], pts[b]
        L = math.hypot(x1 - x0, y1 - y0) or 1e-9
        best, bi = -1, a
        for i in range(a + 1, b):
            dd = abs((x1 - x0) * (y0 - pts[i][1]) - (x0 - pts[i][0]) * (y1 - y0)) / L
            if dd > best:
                best, bi = dd, i
        if best > tol:
            return dp(a, bi) + dp(bi, b)
        return [pts[a]]
    n = len(pts)
    return dp(0, n // 2) + dp(n // 2, n - 1) + [pts[-1]]


def path_of(cells):
    d = []
    for loop in contours(cells):
        pts = simplify(loop, 0.55)
        if len(pts) < 3:
            continue
        d.append("M" + " L".join("%.1f %.1f" % (x / 2, y / 2) for x, y in pts) + "Z")
    return " ".join(d)


# where the drawing is coloured by system, so is its thumbnail: yellow would name a system there. (fill, line); the first is for parts in none
SORTED = {None: ("#868da0", "#3f4657"), "blue": ("#8eabe6", "#2f4f94"), "red": ("#e08c80", "#8a2f26"), "yellow": ("#e3cb74", "#80600e"), "green": ("#9cc291", "#3a6a34")}


def zone_paths(d, zone, masks):
    """the step's parts, filled: all in one yellow or, with systems, each in its system's colour, the largest first"""
    if not d.get("systems"):
        return [{"piece": "path", "d": path_of(fill_holes(set().union(*[masks[z] for z in zone]))), "fill": "url(#b7yellow)", "line": "#8a5a06", "w": 0.8}]
    of = {p: s.get("color") for s in d["systems"] for p in s["parts"]}
    sets = {}
    for z in zone:
        sets.setdefault(of.get(z), set()).update(masks[z])
    return [{"piece": "path", "d": path_of(fill_holes(m)), "fill": SORTED[c][0], "line": SORTED[c][1], "w": 0.8} for c, m in sorted(sets.items(), key=lambda kv: -len(kv[1]))]


def key_mark(d, step, i, n):
    if step.get("mark"):
        return step["mark"]
    zone = set(step.get("zone") or [])
    spun = {p["id"] for p in d["parts"] if any(sh.get("spool") for sh in p.get("shapes", []))}
    hot = (d.get("motion") or {}).get("glow")
    hot_parts = {p["id"] for p in d["parts"] if any(str(sh.get("material", "")).startswith("hot") or sh.get("type") == "flame" for sh in p.get("shapes", []))}
    if i == 0:
        return "in"
    if i == n - 1:
        return "out"
    if zone & hot_parts or (hot and zone & hot_parts):
        return "heat"
    if zone & spun:
        return "turn"
    return "squeeze"


def turning(d, step):
    """what the step's turn arrow stands for: the line it turns about, a direction in the machine's own frame that points at whoever
    sees it turn anticlockwise. The widest turning shape of the step's parts, else a stirred liquid, else the widest of all"""
    M, zone, best = d.get("_mech"), set(step.get("zone") or []), {}
    speed = lambda s: LN.step_state(d, step).get((d["spools"].get(s) or {}).get("speed"), 1.0)
    for p in d["parts"]:
        mine = p["id"] in zone
        for sh in p.get("shapes") or []:
            key = M.key_of(sh) if M else None
            s = key[6:] if key and key.startswith("spool ") else sh.get("spool")
            if s and s in (d.get("spools") or {}):
                if M and s in M.rate:
                    way, (F, o) = M.rate[s] * (speed(M.crank) or 1.0), M.frames[d["spools"][s]["axis"]]
                    line = tuple(F[i][1] for i in range(3))
                else:
                    way, line, o = d["spools"][s].get("dir", 1) * (speed(s) or 1.0), (0.0, 1.0, 0.0), (0.0, 0.0, 0.0)
                pts = OL.sample_parts(dict(d, parts=[dict(p, shapes=[sh])]), 0.5, 12, solid=True)
                wide = max((math.dist(q[:3], [o[i] + line[i] * sum((q[k] - o[k]) * line[k] for k in range(3)) for i in range(3)]) for q in pts), default=0.0)
            elif sh.get("type") == "contents" and "vortex" in (sh.get("motion") or ""):
                way, line, wide = sh.get("way", 1), (0.0, 1.0, 0.0), 0.0
            else:
                continue
            if (mine, wide) > best.get("rank", (False, -1.0)):
                best = {"rank": (mine, wide), "line": line, "way": way}
        for e in (p.get("move") or {}).get("each") or [p.get("move") or {}]:       # (a part placed by x, y and z)
            if e.get("line") and (e.get("turns") or e.get("turn")) and (mine, 0.0) > best.get("rank", (False, -1.0)):
                best = {"rank": (mine, 0.0), "line": e["line"][1], "way": e.get("turns") or e["turn"]}
    return tuple(x * (1 if best["way"] > 0 else -1) for x in best["line"]) if best else None


def turn_arrow(cam, line, cx, cy, zw, zh):
    """the red arrow round that line as this view shows it, on the side that is nearer to the reader"""
    long = lambda half: round(max(7, min(15, half * 0.8)), 1)
    if line is None:
        line = (0.0, 0.0, 0.0)
    w = (line[0], line[1], line[2]) if cam.up else (line[1], -line[0], line[2])
    x, y, z = (sum(a * b for a, b in zip(w, v)) for v in (cam.x, cam.y, cam.z))
    if abs(z) > 0.9:            # the reader looks along it
        r = long(min(zw, zh))
        at = {"rx": r, "ry": r, "from": 340 if z > 0 else 200, "to": 200 if z > 0 else 340}
    elif abs(y) > abs(x) and abs(z) < 0.75:       # it stands: the near side goes to the right or to the left
        at = {"rx": long(zw), "ry": 5, "from": 150 if y > 0 else 30, "to": 30 if y > 0 else 150}
    else:                       # it lies: the near side goes down or up; or a wheel that nearly faces the reader, and its left side does
        x = z if abs(z) > 0.75 else x
        at = {"rx": 5, "ry": long(zh), "from": 240 if x > 0 else 120, "to": 120 if x > 0 else 240}
    return dict({"piece": "turn", "cx": round(cx, 1), "cy": round(cy, 1)}, **at, w=3.6, kind="red", line=1)


def make(d, center, dist, off):
    """thumbnails for steps without one; returns how many were made"""
    steps = [s for s in d["steps"]]
    cam = OL.Camera(center, dist, 0, 0, 0, off)
    px = OL.scale_of(d, dist)
    pts = OL.sample_parts(d, 5.0 / px, 72)
    pr = cam.project(pts)
    xy = [(q[0], q[1], p[3]) for p, q in zip(pts, pr) if q]
    if not xy:
        return 0
    x0, x1 = min(p[0] for p in xy), max(p[0] for p in xy)
    y0, y1 = min(p[1] for p in xy), max(p[1] for p in xy)
    k = min((VIEW[2] - 2 * PAD) / max(x1 - x0, 1), (VIEW[3] - 2 * PAD * 0.6) / max(y1 - y0, 1))
    ox = (VIEW[2] - (x1 - x0) * k) / 2
    oy = (VIEW[3] - (y1 - y0) * k) / 2
    to_view = lambda x, y: (ox + (x - x0) * k, oy + (y - y0) * k)
    to_cell = lambda p: tuple(2 * c for c in to_view(p[0], p[1]))
    by_part = {}
    for p in xy:
        by_part.setdefault(p[2], []).append(p)
    masks = {pid: splat(v, to_cell) for pid, v in by_part.items()}
    whole = set().union(*masks.values())
    body_d = path_of(fill_holes(whole))
    # the inner parts as thin outlines, so the thumbnail reads as a cutaway (largest first, tiny ones left out)
    inner_d = {}
    for pid, m in sorted(masks.items(), key=lambda kv: -len(kv[1])):
        if len(m) > 40 and len(m) < 0.8 * len(whole):
            inner_d[pid] = path_of(fill_holes(m))
    d["silhouette"] = {"body": body_d, "inner": [inner_d[k] for k in list(inner_d)[:8]], "w": VIEW[2], "h": VIEW[3]}
    if all("thumb" in st for st in steps):
        return 0
    # where the air comes in and goes out: the ends of the axis, projected
    F = OL.Frame(d)
    ext = OL.extent(d)
    ends = cam.project([OL.loc(0, ext[0], 0), OL.loc(0, ext[1], 0)])
    a_in = to_view(*ends[0]) if ends[0] else (PAD, VIEW[3] / 2)
    a_out = to_view(*ends[1]) if ends[1] else (VIEW[2] - PAD, VIEW[3] / 2)
    made = 0
    flows = {f["id"]: f for f in d.get("flows") or []}
    for i, s in enumerate(steps):
        if "thumb" in s:
            continue
        if d.get("_mech"):      # each stroke with its own crank angle; arrows where its flow comes in or goes out
            MX.use(d, MX.ref(d, s))
            pts = OL.sample_parts(d, 5.0 / px, 72)
            by_part = {}
            for p, q in zip(pts, cam.project(pts)):
                if q:
                    by_part.setdefault(p[3], []).append((q[0], q[1], p[3]))
            masks = {pid: splat(v, to_cell) for pid, v in by_part.items()}
            whole = set().union(*masks.values())
            body_d = path_of(fill_holes(whole))
            inner_d = {pid: path_of(fill_holes(m)) for pid, m in sorted(masks.items(), key=lambda kv: -len(kv[1])) if 40 < len(m) < 0.8 * len(whole)}
            f = next((flows[z["flow"]] for z in s.get("flows") or [] if z.get("flow") in flows and "path" in flows[z["flow"]]), None)
            if f:
                e = cam.project([OL.loc(*F.point(f["path"][0])), OL.loc(*F.point(f["path"][-1]))])
                a_in, a_out = to_view(*e[0]), to_view(*e[1])
        zone = [z for z in (s.get("zone") or []) if z in masks]
        zcells = set().union(*[masks[z] for z in zone]) if zone else set()
        items = [{"piece": "path", "d": body_d, "fill": "url(#b7greyV)", "line": "#4a5160", "w": 0.9}]
        items += [{"piece": "path", "d": inner_d[pid], "fill": "none", "line": "#5c6374", "w": 0.5} for pid in inner_d if pid not in zone]
        mark = key_mark(d, s, i, len(steps))
        if zcells:
            zc = fill_holes(zcells)
            cx = sum(c[0] for c in zc) / len(zc) / 2
            cy = sum(c[1] for c in zc) / len(zc) / 2
            zh = (max(c[1] for c in zc) - min(c[1] for c in zc)) / 2
            zw = (max(c[0] for c in zc) - min(c[0] for c in zc)) / 2
            if mark == "heat":
                items.append({"piece": "glow", "cx": round(cx, 1), "cy": round(cy, 1), "rx": 18, "ry": 12})
            items += zone_paths(d, zone, masks)
        else:
            cx, cy, zh, zw = VIEW[2] / 2, VIEW[3] / 2, 20, 20
        if mark == "in":
            y = a_in[1]
            items.append({"piece": "arrow", "points": [[round(a_in[0] - 13, 1), round(y, 1)], [round(a_in[0] - 6, 1), round(y, 1)], [round(a_in[0] + 2, 1), round(y, 1)]],
                          "w0": 5, "w1": 6, "head": [6, 10], "kind": "sky", "line": 1})
        elif mark == "out":
            y = a_out[1]
            items.append({"piece": "arrow", "points": [[round(a_out[0] - 3, 1), round(y, 1)], [round(a_out[0] + 5, 1), round(y, 1)], [round(a_out[0] + 12, 1), round(y, 1)]],
                          "w0": 5, "w1": 6, "head": [6, 10], "kind": "hot", "line": 1})
        elif mark == "turn":
            items.append(turn_arrow(cam, turning(d, s), cx, cy, zw, zh))
        elif mark == "squeeze":
            for sgn in (-1, 1):
                items.append({"piece": "arrow", "points": [[round(cx, 1), round(cy + sgn * 17, 1)], [round(cx, 1), round(cy + sgn * 11, 1)], [round(cx, 1), round(cy + sgn * 6, 1)]],
                              "w0": 3.6, "w1": 4.4, "head": [5, 8], "kind": "red", "line": 0.9})
        s["thumb"] = {"view": list(VIEW), "items": items}
        made += 1
    MX.use(d, None)
    return made
