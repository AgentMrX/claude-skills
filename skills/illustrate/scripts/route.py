"""The page's leader lines, routed by the build: the same router as assets/runtime/routes.js, step for step (keep the
two alike). A leader runs straight when it can; else it leaves the text by a short 45 degree leg and runs level or
upright to the part, as in the reference books; a second bend only when that is not enough. No line comes nearer than
the margin to any text, runs through the magnifier or touches another line. Python standard library only."""
import json
import math
import pathlib

LAYOUT = json.loads((pathlib.Path(__file__).resolve().parent.parent / "assets" / "runtime" / "layout.json").read_text(encoding="utf-8"))
LINE = LAYOUT["lines"]
Q2 = math.sqrt(0.5)
DIR = [(1, 0), (Q2, Q2), (0, 1), (-Q2, Q2), (-1, 0), (-Q2, -Q2), (0, -1), (Q2, -Q2)]
M, LEG, C = LINE["margin"], LINE["minLeg"], LINE["cost"]


def hits(a, b, r, m):
    """does the segment touch the rectangle grown by m?"""
    x0, y0, x1, y1 = r[0] - m, r[1] - m, r[2] + m, r[3] + m
    if (a[0] <= x0 and b[0] <= x0) or (a[0] >= x1 and b[0] >= x1) or (a[1] <= y0 and b[1] <= y0) or (a[1] >= y1 and b[1] >= y1):
        return False
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if abs(p) < 1e-9:
            if q <= 0:
                return False
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 >= t1:
            return False
    return True


def point_seg(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    n = vx * vx + vy * vy
    t = 0 if n < 1e-9 else max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / n))
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)


def seg_gap(a, b, c, d):
    o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0:
        return 0.0
    return min(point_seg(a, c, d), point_seg(b, c, d), point_seg(c, a, b), point_seg(d, a, b))


FAR = max(LINE["apart"], LINE["bunch"]) + 20       # every rule asks only whether two lines are closer than these


def line_gap(P, S):
    """how near two lines come; for lines that are far apart, only the gap between their boxes"""
    x0 = x1 = P[0][0]
    y0 = y1 = P[0][1]
    for x, y in P:
        if x < x0: x0 = x
        elif x > x1: x1 = x
        if y < y0: y0 = y
        elif y > y1: y1 = y
    u0 = u1 = S[0][0]
    v0 = v1 = S[0][1]
    for x, y in S:
        if x < u0: u0 = x
        elif x > u1: u1 = x
        if y < v0: v0 = y
        elif y > v1: v1 = y
    far = max(u0 - x1, x0 - u1, v0 - y1, y0 - v1)
    if far > FAR:
        return far
    return min(seg_gap(P[i], P[i + 1], S[j], S[j + 1]) for i in range(len(P) - 1) for j in range(len(S) - 1))


def clear(P, L, world):
    near = 0
    n = len(P) - 1
    own, m = L.get("own"), M + 6
    x0, x1 = min([p[0] for p in P]) - m, max([p[0] for p in P]) + m
    y0, y1 = min([p[1] for p in P]) - m, max([p[1] for p in P]) + m
    for r in world["rects"]:
        if r is own or r[2] < x0 or r[0] > x1 or r[3] < y0 or r[1] > y1:        # (nowhere near the line)
            continue
        close = False
        for i in range(n):
            if hits(P[i], P[i + 1], r, M):
                return None
            if not close and hits(P[i], P[i + 1], r, M + 6):
                close = True
        if close:
            near += C["near"]
    o = world.get("circle")
    if o:
        for i in range(n):
            if point_seg(o, P[i], P[i + 1]) < ((o[2] + M if i else o[2] - 0.6) if L.get("lens") else o[2] + M):
                return None
    return near


def length(P):
    return sum(math.dist(a, b) for a, b in zip(P, P[1:]))


def two(S, E, d, e):
    x, y = E[0] - S[0], E[1] - S[1]
    k = d[0] * e[1] - d[1] * e[0]
    a, b = (x * e[1] - y * e[0]) / k, (d[0] * y - d[1] * x) / k
    return (a, b) if a >= LEG and b >= LEG else None


def go(p, d, a):
    return (p[0] + d[0] * a, p[1] + d[1] * a)


def unit(a, b):
    x, y = b[0] - a[0], b[1] - a[1]
    n = math.hypot(x, y) or 1
    return (x / n, y / n)


def paths(L, bends):
    out = []
    lens = L.get("lens")
    for ei, E in enumerate(L["ends"][:LINE["bendEnds"]] if bends else L["ends"]):      # bent lines try only the likeliest points
        if bends == 0:
            st = L["starts"]
            if lens:
                u = unit(lens, E["p"])
                st = [{"p": go(lens, u, lens[2]), "n": u, "k": 0}] + st
            for S in st:
                u = unit(S["p"], E["p"])
                t = u[0] * S["n"][0] + u[1] * S["n"][1]
                if t < LINE["outward"] or math.dist(S["p"], E["p"]) < LEG:
                    continue
                out.append(([S["p"], E["p"]], S["k"] + E["k"] + ((1 - t) * C["rim"] if lens else 0), ei))
            continue
        for S in L["starts"]:
            if lens and S["n"][0] * (E["p"][0] - S["p"][0]) + S["n"][1] * (E["p"][1] - S["p"][1]) <= 0:
                continue
            for i, d in enumerate(DIR):
                t = d[0] * S["n"][0] + d[1] * S["n"][1]
                if t < 0.6:
                    continue
                k = S["k"] + E["k"] + ((1 - t) * C["rim"] if lens else 0)
                for q in (1, 7):
                    e = DIR[(i + q) % 8]
                    if bends == 1:
                        s = two(S["p"], E["p"], d, e)
                        if s:
                            diag = s[0] if i % 2 else s[1]
                            out.append(([S["p"], go(S["p"], d, s[0]), E["p"]], k + C["bend"] + (0 if i % 2 else C["levelFirst"]) + max(0, diag - LINE["shortLeg"]) * C["longDiagonal"], ei))
                        continue
                    for a in LINE["jogs"]:
                        P1 = go(S["p"], d, a)
                        for w in (0, 2 * q % 8):
                            s = two(P1, E["p"], e, DIR[(i + w) % 8])
                            if s:
                                out.append(([S["p"], P1, go(P1, e, s[0]), E["p"]], k + C["twoBends"], ei))
    return out


MEMO = {}


def line_key(L, world):
    return (L.get("lens"), tuple((s["p"], s["k"]) for s in L["starts"]), tuple((e["p"], e["k"]) for e in L["ends"]), tuple(tuple(r) for r in world["rects"]), world.get("circle"), tuple(L.get("own") or ()))


def drawable(L, world, n):
    """the paths of one line with n bends that keep clear of every text: [(path, cost, end)]; remembered, because most
    views share them"""
    key = (n, line_key(L, world))
    if key not in MEMO:
        res = []
        for P, k, e in paths(L, n):
            w = clear(P, L, world)
            if w is not None:
                res.append((P, length(P) + k + w, e))
        MEMO[key] = res
    return MEMO[key]


def options(L, world, bends, fixed):
    out = []
    for n in range(bends + 1):
        for P, c, e in drawable(L, world, n):
            for F in fixed:
                g = line_gap(P, F)
                if g < LINE["apart"]:
                    break
                if g < LINE["bunch"]:
                    c += C["bunch"]
            else:
                out.append((c, len(out), P, e))
    out.sort(key=lambda o: (round(o[0], 6), o[1]))
    per, res = {}, []       # the best few for every point it may go to, so that there is always another way to weigh
    for o in out:
        per[o[3]] = per.get(o[3], 0) + 1
        if per[o[3]] <= LINE["perEnd"]:
            res.append(o)
            if len(res) >= LINE["keep"]:
                break
    return res


def choose(given):
    n = len(given)
    order = sorted(range(n), key=lambda i: (len(given[i]), i))       # the line with the least choice first
    lists = [given[i] for i in order]
    floor = [0.0] * (n + 1)
    for i in range(n - 1, -1, -1):
        floor[i] = floor[i + 1] + min(C["drop"], lists[i][0][0] if lists[i] else C["drop"])
    best = [1e18, None, 0]
    cur = []
    seen = {}

    def gap(P, S):
        k = (id(P), id(S))
        if k not in seen:
            seen[k] = line_gap(P, S)
        return seen[k]

    def walk(i, c):
        if c + floor[i] >= best[0] - (LINE["slack"] if best[1] is not None else 0) or best[2] > LINE["nodes"]:
            return
        best[2] += 1
        if i == n:
            best[0], best[1] = c, list(cur)
            return
        for o in lists[i]:
            k = o[0]
            ok = True
            for p in cur:
                if p is None:
                    continue
                g = gap(o[2], p)
                if g < LINE["apart"]:
                    ok = False
                    break
                if g < LINE["bunch"]:
                    k += C["bunch"]
            if ok:
                cur.append(o[2])
                walk(i + 1, c + k)
                cur.pop()
        cur.append(None)
        walk(i + 1, c + C["drop"])
        cur.pop()
    walk(0, 0.0)
    back = [None] * n
    for i, P in zip(order, best[1] or []):
        back[i] = P
    return back, best[0]


def solve(lines, world, fixed=()):
    if not lines:
        return [], 0.0
    key = ("solve", tuple(line_key(L, world) for L in lines), tuple(tuple(F) for F in fixed))
    if key not in MEMO:
        MEMO[key] = search(lines, world, fixed)
    return list(MEMO[key][0]), MEMO[key][1]


def search(lines, world, fixed):
    pick, cost = [None] * len(lines), 0.0
    for b in range(3):
        pick, cost = choose([options(L, world, b, fixed) for L in lines])
        if all(pick):
            break
    return pick, cost


def page(labels, lens, boxes, world):
    """{labels: [path or None], lens: path or None, boxes: [...]}: as routes.js does it"""
    a, ca = solve(labels, world)
    el, cl = None, 0.0
    if lens:
        r, cl = solve([lens], world, [p for p in a if p])
        el = r[0]
        if el is None or len(el) > 3:
            j, cj = solve(labels + [lens], world)
            if j[-1] and cj < ca + cl - C["joint"]:
                a, el = j[:-1], j[-1]
    fixed = [p for p in list(a) + [el] if p]
    b = []
    for B in boxes:
        r = solve([B], world, fixed)[0][0]
        b.append(r)
        if r:
            fixed.append(r)
    return {"labels": a, "lens": el, "boxes": b}


def name_starts(r, lines):
    """where the line of a small label may leave it: the middle of a side first"""
    g, h, x, y = LAYOUT["names"]["gap"], LAYOUT["names"]["line"], (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
    out = [{"p": (r[2] + g, y), "n": (1, 0), "k": 0}, {"p": (r[0] - g, y), "n": (-1, 0), "k": 0}, {"p": (x, r[3] + g - 2), "n": (0, 1), "k": 2}, {"p": (x, r[1] - g + 1), "n": (0, -1), "k": 2}]
    for f in (0.2, 0.8):
        X = r[0] + (r[2] - r[0]) * f
        out += [{"p": (X, r[3] + g - 2), "n": (0, 1), "k": 5}, {"p": (X, r[1] - g + 1), "n": (0, -1), "k": 5}]
    return out


def name_lines(J, world, fixed, bent=True):
    """the lines of a small label, or None: one line to the best of its points, straight or with one bend; or a fork, two or
    three straight lines that leave the text at one point, one to each like part. ([paths], cost)"""
    if len(J["targets"]) == 1:
        for b in range(2 if bent else 1):
            o = options({"starts": J["starts"], "ends": J["targets"][0], "own": J["own"]}, world, b, fixed)
            if o:
                return [o[0][2]], o[0][0]
        return None
    best = None
    for S in J["starts"]:
        got, cost = [], S["k"]
        for g in J["targets"]:
            one = None
            for E in g:
                P = [S["p"], E["p"]]
                u = unit(*P)
                if u[0] * S["n"][0] + u[1] * S["n"][1] < LINE["outward"] or math.dist(*P) < LEG:
                    continue
                w = clear(P, J, world)
                if w is None or any(line_gap(P, F) < LINE["apart"] for F in fixed):
                    continue
                k = 0.6 * length(P) + w + E["k"]
                if one is None or k < one[1] - 1e-9:
                    one = (P, k)
            if one is None:
                break
            got.append(one[0])
            cost += one[1]
        else:
            if best is None or cost < best[1] - 1e-9:
                best = (got, cost)
    return best


def text_starts(side, r, lx, lines):
    g, h, w = LINE["gap"], (r[3] - r[1]) / max(1, lines), r[2] - r[0]
    out = []
    add = lambda x, y, nx, ny, c: out.append({"p": (x, y), "n": (nx, ny), "k": c})
    if side in "LR":
        x, n = (r[2] + g, 1) if side == "L" else (r[0] - g, -1)
        for i in range(lines):
            add(x, r[1] + 10 + i * h, n, 0, i * C["otherLine"])
        X = r[2] - 16 if side == "L" else r[0] + 16
        add(X, r[1] - g, 0, -1, C["otherSide"])
        add(X, r[3] + g, 0, 1, C["otherSide"])
    else:
        y, n = (r[3] + g, 1) if side == "T" else (r[1] - g, -1)
        add(lx, y, 0, n, 0)
        for f in (0.1, 0.5, 0.85):
            add(r[0] + w * f, y, 0, n, C["otherLine"])
        Y = r[3] - h / 2 if side == "T" else r[1] + h / 2
        add(r[0] - g, Y, -1, 0, C["otherSide"])
        add(r[2] + g, Y, 1, 0, C["otherSide"])
    return out


def rim_starts(c):
    return [{"p": (c[0] + math.cos(i * math.pi / 12) * c[2], c[1] + math.sin(i * math.pi / 12) * c[2]), "n": (math.cos(i * math.pi / 12), math.sin(i * math.pi / 12)), "k": 0} for i in range(24)]


def box_starts(r):
    g, out = 0.6, []
    for i in range(1, 6):
        x, y = r[0] + (r[2] - r[0]) * i / 6, r[1] + (r[3] - r[1]) * i / 6
        out += [{"p": (r[2] + g, y), "n": (1, 0), "k": 0}, {"p": (r[0] - g, y), "n": (-1, 0), "k": 0}, {"p": (x, r[1] - g), "n": (0, -1), "k": 0}, {"p": (x, r[3] + g), "n": (0, 1), "k": 0}]
    return out
