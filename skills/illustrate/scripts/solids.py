"""Is the machine one body? Every solid must touch or overlap the rest of the machine, closed and in every cut the
page shows: a part that would hang in the air is found here, with the gap measured and a fix. Shapes are compared
by exact distance (a profile, a box, a pipe), sampled only on one side of each pair. Python standard library only.
"""
import json
import math
import re

import body as BD
import expand as EX
import free as FR
import joint as JT
import mech as MX
import moves as MV
import outline as OL
import soft as SF
import tissue as TI
import windows as WN

SKIP = {"contents", "flame", "spray", "charge", "spark", "pool", "vessels", "hollow", "units", "inlay"}
TOUCH = 0.006      # solids must come this close, as a share of the machine's length (about 3 px on the page)
RUN = 0.035        # a turning part may keep this much running clearance from what carries it


# ---------------- distances ----------------
def poly_in(P, x, y):
    c = False
    b = P[-1]
    up = b[1] > y
    for a in P:
        now = a[1] > y
        if now != up and x < a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            c = not c
        b, up = a, now
    return c


def seg_d(x, y, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    L = vx * vx + vy * vy
    t = 0 if L < 1e-18 else max(0.0, min(1.0, ((x - a[0]) * vx + (y - a[1]) * vy) / L))
    return math.hypot(x - a[0] - t * vx, y - a[1] - t * vy)


ROUGH = [False]     # while true, "how far outside" is not worked out: 1 says that a point is outside at all


def poly_d(P, x, y, holes=()):
    if poly_in(P, x, y) and not any(poly_in(h, x, y) for h in holes):
        return 0.0
    if ROUGH[0]:
        return 1.0
    best, hypot = math.inf, math.hypot
    for L in [P] + list(holes):         # seg_d for every edge, written out: this runs millions of times
        ax, ay = L[-1][0], L[-1][1]
        for q in L:
            bx, by = q[0], q[1]
            vx, vy = bx - ax, by - ay
            n = vx * vx + vy * vy
            t = 0 if n < 1e-18 else ((x - ax) * vx + (y - ay) * vy) / n
            if t < 0.0:
                t = 0.0
            elif t > 1.0:
                t = 1.0
            d = hypot(x - ax - t * vx, y - ay - t * vy)
            if d < best:
                best = d
            ax, ay = bx, by
    return best


def rod(p, a, b, rad):
    """distance from p to a round rod from a to b with flat ends"""
    ax, ay, az = a
    vx, vy, vz = b[0] - ax, b[1] - ay, b[2] - az
    L = math.sqrt(vx * vx + vy * vy + vz * vz)
    if L < 1e-9:
        return max(0.0, math.dist(p, a) - rad)
    x, y, z = p[0] - ax, p[1] - ay, p[2] - az
    t = (x * vx + y * vy + z * vz) / L
    q = x * x + y * y + z * z - t * t
    out = (math.sqrt(q) if q > 0.0 else 0.0) - rad
    over = -t if t < 0.0 else t - L if t > L else 0.0
    return math.hypot(out if out > 0.0 else 0.0, over)


def deg(p):
    return math.degrees(math.atan2(p[0], p[2]))


def in_wedge(phi, w, slack=0.0):
    if not w:
        return False
    m, h = (w[0] + w[1]) / 2, (w[1] - w[0]) / 2
    return abs((phi - m + 180) % 360 - 180) < h - slack


class Node:
    """one solid: a shape, or one element of an array"""
    def __init__(self, pid, sh, k=None):
        self.pid, self.sh, self.k = pid, sh, k
        self.layer = sh.get("layer") if sh.get("type") == "revolve" and not sh.get("whole") else None
        self.clip = sh.get("clip") or (sh.get("layer") if sh.get("type") == "loft" else None) or sh.get("cutWith")
        self.win = sh.get("windows")        # openings with an outline, in a skin that is not cut by a wedge
        self.gone = sh.get("with")          # taken away whole when its layer's cut reaches it
        self.spool = sh.get("spool")
        self.key = sh["_mech"][1] if sh.get("_mech") else None
        if self.key and not self.key.startswith("about "):
            self.spool = self.key           # carried like a turning part, wherever it goes
        if sh.get("runs"):
            self.spool = "about a chain"    # held by the wheels it goes round, not by the case
        self.loop = None                    # a turned solid's section, for exact comparison of two turned solids
        self.near = None                    # a quicker answer to "is this point so near?" (free.nodes)
        self.legs = None                    # a pipe's straight pieces with their boxes: most points are far from most of them

    def place(self):
        """a solid off the main axis: its points and distances, worked out about its own axis, in the machine's frame"""
        m, key = self.sh["_mech"]
        self.own, self.raw, self.loop = self.dist, self.pts, None
        self.own_legs, self.legs = self.legs, None
        self.dist = lambda p, f=self.dist: f(MX.back(m.pose(key), p))
        self.pts = [MX.at(m.pose(key), q) for q in self.raw]

    def box(self):
        if not hasattr(self, "own"):
            self.own, self.raw, self.own_legs = self.dist, self.pts, self.legs
            if self.key:
                self.place()
        q = self.pts
        lo = [min(p[j] for p in q) for j in range(3)]
        hi = [max(p[j] for p in q) for j in range(3)]
        self.lo, self.hi = lo, hi
        self.size = math.dist(lo, hi)


def cuts_of(d):
    """what the opening cut takes away: {name: a wedge round the axis, or a box of space}"""
    c = d.get("cut") or {}
    return dict(c.get("layers") or {}, **(c.get("boxes") or {}))


def taken(p, w):
    """does this cut take the point away?"""
    if isinstance(w, dict):
        return all((a is None or x > a) and (b is None or x < b) for x, a, b in zip(p, w["lo"], w["hi"]))
    return in_wedge(deg(p), w)


def small(F, dsh, extra):
    """a small placed shape: (forward map, inverse map, local distance, surface points)"""
    kind = dsh["shape"]
    r0 = F.radius(dsh["at"][0], dsh["at"][1])
    lift = 0.0
    if dsh.get("anchor") == "base":
        lift = (dsh["size"][1] if kind == "box" else dsh.get("length", 0)) / 2
    phi = (dsh["at"][2] if len(dsh["at"]) > 2 else 0) + extra

    def fwd(p):
        x, y, z = p[0], p[1] + lift, p[2]
        if dsh.get("axis") == "radial":
            y, z = -z, y
        elif dsh.get("axis") == "round":
            x, y = -y, x
        if dsh.get("tilt"):
            a = math.radians(-dsh["tilt"])
            y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
        if dsh.get("turn"):
            a = math.radians(dsh["turn"])
            x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        return OL.rot_y((x, y + dsh["at"][1], z + dsh.get("offset", 0) + r0), phi)
    o = fwd((0, 0, 0))
    M = [[fwd(e)[j] - o[j] for j in range(3)] for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]

    def inv(p):
        q = [p[j] - o[j] for j in range(3)]
        return [sum(M[i][j] * q[j] for j in range(3)) for i in range(3)]
    pts = []
    if kind == "box":
        h = [v / 2 for v in dsh["size"]]

        def dist(p):
            q = inv(p)
            return math.sqrt(sum(max(0.0, abs(q[i]) - h[i]) ** 2 for i in range(3)))
        n = 4
        for a in range(3):
            b, c = (a + 1) % 3, (a + 2) % 3
            for s in (-1, 1):
                for i in range(n + 1):
                    for j in range(n + 1):
                        q = [0, 0, 0]
                        q[a], q[b], q[c] = s * h[a], h[b] * (2 * i / n - 1), h[c] * (2 * j / n - 1)
                        pts.append(fwd(q))
    elif kind == "sphere":
        R = dsh["radius"]

        def dist(p):
            return max(0.0, math.dist(p, o) - R)
        for i in range(7):
            for j in range(12):
                a, b = math.pi * i / 6, math.pi * j / 6
                pts.append(fwd((R * math.sin(a) * math.cos(b), R * math.cos(a), R * math.sin(a) * math.sin(b))))
    else:
        rr = dsh["radius"] if isinstance(dsh["radius"], list) else [dsh["radius"], 0 if kind == "cone" else dsh["radius"]]
        L = dsh["length"] / 2
        sec = [(0, L), (rr[0], L), (rr[1], -L), (0, -L)]

        def dist(p):
            q = inv(p)
            return poly_d(sec, math.hypot(q[0], q[2]), q[1])
        for (r, y) in [(rr[0] * f, L) for f in (0, 0.5, 1)] + [(rr[1] * f, -L) for f in (0, 0.5, 1)] + [(rr[1] + (rr[0] - rr[1]) * t, -L + 2 * L * t) for t in (0.2, 0.4, 0.6, 0.8)]:
            for j in range(12):
                a = math.pi * j / 6
                pts.append(fwd((r * math.cos(a), y, r * math.sin(a))))
    return dist, pts


def turned(loop, holes):
    seen = {}      # points round the axis share one place in the section

    def dist(p):
        k = (round(math.hypot(p[0], p[2]), 3), round(p[1], 3))
        if ROUGH[0] and k not in seen:
            return poly_d(loop, k[0], k[1], holes)
        if k not in seen:
            seen[k] = poly_d(loop, k[0], k[1], holes)
        return seen[k]
    return dist


def line_pts(pts, step):
    out = []
    for a, b in zip(pts, pts[1:]):
        m = max(1, min(40, int(math.ceil(math.dist(a, b) / step))))
        out += [tuple(a[k] + (b[k] - a[k]) * j / m for k in range(len(a))) for j in range(m)]
    return out + [tuple(pts[-1])]


def ring_pts(q, n=48):
    return [(r * math.sin(2 * math.pi * k / n), s, r * math.cos(2 * math.pi * k / n)) for r, s in q for k in range(n if r > 1e-6 else 1)]


def polyline(node, P, rad, step):
    P = [tuple(p) for p in P]

    def dist(p):
        return min(rod(p, a, b, rad) for a, b in zip(P, P[1:]))
    if node.sh.get("bore"):
        axis = lambda p: min(rod(p, a, b, 0) for a, b in zip(P, P[1:]))      # to the pipe's middle line, round at its bends
        node.void = lambda p: axis(p) < node.sh["bore"]
        node.dist = lambda p: max(dist(p), node.sh["bore"] - axis(p))
    else:
        node.dist = dist
        node.legs = [(a, b, rad, [min(a[k], b[k]) - rad for k in range(3)], [max(a[k], b[k]) + rad for k in range(3)]) for a, b in zip(P, P[1:])]
    node.pts = []
    for a, b in zip(P, P[1:]):
        L = math.dist(a, b)
        if L < 1e-9:
            continue
        t = [(b[k] - a[k]) / L for k in range(3)]
        e = (1, 0, 0) if abs(t[0]) < 0.7 else (0, 1, 0)
        u = [t[1] * e[2] - t[2] * e[1], t[2] * e[0] - t[0] * e[2], t[0] * e[1] - t[1] * e[0]]
        n = math.sqrt(sum(v * v for v in u))
        u = [v / n for v in u]
        w = [t[1] * u[2] - t[2] * u[1], t[2] * u[0] - t[0] * u[2], t[0] * u[1] - t[1] * u[0]]
        for q in line_pts([a, b], step):
            node.pts.append(q)
            node.pts += [tuple(q[k] + rad * (math.cos(j * math.pi / 4) * u[k] + math.sin(j * math.pi / 4) * w[k]) for k in range(3)) for j in range(8)]
    return node


def port_frame(ph):
    a = math.radians(ph)
    return (math.sin(a), 0.0, math.cos(a)), (math.cos(a), 0.0, -math.sin(a))     # outward, and toward growing phi


def nodes_of(d, step):
    F = OL.Frame(d)
    out = []
    for part in d.get("parts", []):
        pid = part["id"]
        for sh in part.get("shapes", []):
            t = sh.get("type")
            if t in SKIP:
                continue
            if t == "solid":
                out += FR.nodes(Node, pid, sh, step)
                continue
            if t in ("folds", "threads"):       # as the ring they fill
                n = Node(pid, sh)
                n.loop, n.holes = [tuple(q[:2]) for q in TI.stand_in(sh)[0]["profile"]], []
                n.pts, n.dist = ring_pts(line_pts(n.loop + n.loop[:1], step)), turned(n.loop, [])
                n.box()
                out.append(n)
                continue
            if t in ("body", "valve"):
                n = Node(pid, sh)
                if t == "body":
                    S = BD.solid(d, sh)      # (a vessel that is not cut open is as good as full: nobody looks through its wall)
                    n.dist, n.pts = (lambda p, S=S: max(0.0, S.at(p)) if S.host is None and sh.get("clip") else max(0.0, S.out(p))), BD.points(d, sh, step)
                else:
                    n.pts = BD.stand_in(d, sh)
                    n.dist = lambda p, P=n.pts, w=0.25 * sh["radius"]: max(0.0, min(math.dist(p, q) for q in P) - w)
                n.box()
                out.append(n)
                continue
            if t == "array":
                a0, a1 = sh.get("from", 0), sh.get("to", 360)
                for k in range(sh["count"]):
                    n = Node(pid, sh, k)
                    n.phi = a0 + (a1 - a0) * (k + sh.get("phase", 0)) / sh["count"]
                    ds, n.pts = [], []
                    for x in sh["shapes"]:
                        g, q = small(F, x, n.phi)
                        ds.append(g)
                        n.pts += q
                    n.dist = (lambda p, ds=ds: min(g(p) for g in ds))
                    n.box()
                    out.append(n)
                continue
            n = Node(pid, sh)
            if t in ("revolve", "lathe", "toothed", "blades"):
                holes = []
                if t == "revolve":
                    loop = [(q[0], q[1]) for q in sh["profile"]]
                    holes = [[(q[0], q[1]) for q in h] for h in sh.get("holes") or []]
                elif t == "lathe":
                    pr = [(q[0], q[1]) for q in sh["profile"]]
                    loop = pr + [(0.0, pr[-1][1]), (0.0, pr[0][1])]
                elif t == "toothed":
                    h = sh["thickness"] / 2
                    loop = [(sh.get("inner", 0), sh["s"] - h), (sh["r"] + sh["depth"], sh["s"] - h), (sh["r"] + sh["depth"], sh["s"] + h), (sh.get("inner", 0), sh["s"] + h)]
                if t == "blades":
                    # a row of blades is compared as the ring its roots and tips sweep
                    ats = sh["at"] if isinstance(sh["at"], list) else [sh["at"]]
                    st = math.cos(math.radians(sh["stagger"][0] if isinstance(sh["stagger"], list) else sh["stagger"]))
                    for i, s in enumerate(ats):
                        m = Node(pid, sh, i if len(ats) > 1 else None)
                        ch = (sh["chord"][0] if isinstance(sh["chord"], list) else sh["chord"] + sh.get("chordStep", 0) * i) * max(0.25, st) / 2
                        f = lambda w, x: F.radius(sh[w], x)
                        m.loop = [(f("hub", s - ch), s - ch), (f("tip", s - ch), s - ch), (f("tip", s + ch), s + ch), (f("hub", s + ch), s + ch)]
                        m.holes = []
                        m.pts = ring_pts(line_pts(m.loop + m.loop[:1], step))
                        m.dist = turned(m.loop, [])
                        m.box()
                        out.append(m)
                    continue
                n.loop, n.holes = loop, holes
                n.pts = ring_pts(line_pts(loop + loop[:1], step))
                n.dist = turned(loop, holes)
            elif t in ("box", "cylinder", "cone", "sphere"):
                n.dist, n.pts = small(F, dict(sh, shape=t), 0)
            elif t == "roller":
                n.dist, n.pts = small(F, MX.roller_of(sh["_mech"][0], sh), 0)
            elif t in ("gear", "cam"):
                P, th, s0 = MX.rim_of(sh["_mech"][0], sh), sh["thickness"] / 2, sh["s"]
                n.dist = lambda p, P=P, th=th, s0=s0: math.hypot(poly_d(P, p[0], p[2]), max(0.0, abs(p[1] - s0) - th))
                n.pts = [(x * f, s0 + w, z * f) for x, z in P for f in (1, 0.6) for w in (-th, 0, th)]
            elif t in ("knob", "spout"):
                n.dist, n.pts = small(F, dict(sh, shape="cylinder", radius=sh.get("radius", sh.get("width", 0) / 2), axis=sh.get("axis", "radial"),
                                              **({"length": sh["length"], "anchor": "base"} if t == "spout" else {})), 0)
            elif t == "ring":
                R = F.radius(sh["r"], sh["s"])
                n.dist = (lambda p, R=R, s=sh["s"], w=sh["thickness"]: max(0.0, math.hypot(math.hypot(p[0], p[2]) - R, p[1] - s) - w))
                n.pts = ring_pts([(R, sh["s"]), (R + sh["thickness"], sh["s"]), (R - sh["thickness"], sh["s"]), (R, sh["s"] - sh["thickness"]), (R, sh["s"] + sh["thickness"])])
            elif t in ("tube", "coil", "handle", "knife"):
                if t == "tube":
                    p = sh["path"]
                    if isinstance(p, dict):
                        q, s = [], p["from"]
                        while s <= p["to"] + 1e-6:
                            r = OL.interp(F.walls[p["along"]], s) + p.get("lift", 0)
                            q.append((min(r, F.radius(p["under"], s)) if "under" in p else r, s, p["phi"]))
                            s += p["step"]
                    else:
                        q = [F.point(x) for x in p]
                    if sh.get("radii"):
                        n.dist, n.void = SF.distance(SF.along(F, sh, max(step, 1e-3)))
                        if sh.get("flesh"):         # (the skin of a limb, with room in it)
                            n.dist, n.void = JT.hollow(sh, SF.along(F, sh, max(step, 1e-3)))
                        n.pts = [q for c, r in SF.rings(F, sh, max(step, 1e-3), 12) for q in ([] if sh.get("bore") else [c]) + r]
                        if sh.get("trunk"):
                            n.pts += JT.trunk_points(sh)
                    else:
                        polyline(n, [OL.loc(*x) for x in q], sh["radius"], step)
                elif t == "handle":
                    polyline(n, [OL.loc(*F.point(x)) for x in sh["path"]], min(sh["width"], sh.get("depth", sh["width"])) / 2, step)
                elif t == "coil":
                    # compared as the sleeve its turns sweep, with the former it is wound on
                    a, b, w = *(MX.frozen(sh) if sh.get("squeeze") and sh.get("_mech") else MV.ends_of(sh)), sh["wire"]
                    Ra, Rb = F.radius(sh["r"], a), F.radius(sh["r"], b)
                    if sh.get("former"):
                        mg = sh["former"].get("margin", w * 4)
                        n.loop = [(0.0, a - mg), (Ra + 0.6 * w, a - mg), (Ra + w, a), (Rb + w, b), (Rb + 0.6 * w, b + mg), (0.0, b + mg)]
                    else:
                        n.loop = [(Ra - w, a), (Ra + w, a), (Rb + w, b), (Rb - w, b)]
                    n.holes = []
                    n.pts = ring_pts(line_pts(n.loop + n.loop[:1], step))
                    n.dist = turned(n.loop, [])
                    if sh.get("at"):        # wound round a line beside the axis
                        o = OL.loc(sh["at"][0], 0.0, sh["at"][1])
                        n.dist = lambda p, f=n.dist, o=o: f((p[0] - o[0], p[1], p[2] - o[2]))
                        n.pts, n.loop = [(q[0] + o[0], q[1], q[2] + o[2]) for q in n.pts], None
                else:
                    dih = sh.get("dihedral") or [0]
                    segs = []
                    for k in range(int(sh["count"])):
                        a, ph = math.radians(dih[k % len(dih)]), 360.0 * k / sh["count"] + sh.get("phase", 0)
                        segs.append((OL.loc(0, sh["at"], ph), OL.loc(sh["length"] * math.cos(a), sh["at"] + sh["length"] * math.sin(a), ph)))
                    n.dist = (lambda p, segs=segs, w=sh["chord"] / 3: min(rod(p, a, b, w) for a, b in segs))
                    n.pts = [q for a, b in segs for q in line_pts([a, b], step)]
            elif t == "plate":
                ph = math.radians(sh.get("phi", 0))
                sn, cs, th = math.sin(ph), math.cos(ph), sh["thickness"] / 2
                P = [(q[0], q[1]) for q in sh["outline"]]
                H = [[(q[0], q[1]) for q in h] for h in sh.get("holes") or []]
                side = sh.get("plane", "side") == "side"
                s0 = sh.get("s", 0)

                def dist(p, P=P, H=H, sn=sn, cs=cs, th=th, side=side, s0=s0):
                    v = p[0] * sn + p[2] * cs
                    w = p[0] * cs - p[2] * sn
                    u, k = (p[1], w) if side else (w, p[1] - s0)
                    return math.hypot(poly_d(P, u, v, H), max(0.0, abs(k) - th))
                n.dist = dist
                xs, ys = [q[0] for q in P], [q[1] for q in P]
                flat = line_pts(P + P[:1], step) + [(min(xs) + (max(xs) - min(xs)) * i / 10, min(ys) + (max(ys) - min(ys)) * j / 10) for i in range(11) for j in range(11)]
                flat = [q for q in flat if poly_d(P, *q, H) < 1e-6] + [q for h in H for q in line_pts(h + h[:1], step)]
                n.pts = [((v * sn + w * cs, u, v * cs - w * sn) if side else (cs * u + sn * v, s0 - w, -sn * u + cs * v)) for u, v in flat for w in (-th, 0, th)]
            elif t == "loft":
                q = OL.sample_parts({"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}, step, 48)
                n.pts = [p[:3] for p in q]
                st = sh["sections"]

                def dist(p, st=st, th=sh["thickness"]):
                    s = max(st[0]["s"], min(st[-1]["s"], p[1]))
                    A, B = next(((a, b) for a, b in zip(st, st[1:]) if a["s"] <= s <= b["s"]), (st[-2], st[-1]))
                    e = (s - A["s"]) / ((B["s"] - A["s"]) or 1)
                    e = e * e * (3 - 2 * e)
                    w, h = A["w"] + (B["w"] - A["w"]) * e, A["h"] + (B["h"] - A["h"]) * e
                    N = 2 + (1 - (A.get("round", 1) + (B.get("round", 1) - A.get("round", 1)) * e)) * 6
                    rho = math.hypot(p[0], p[2])
                    f = (abs(p[0] / h) ** N + abs(p[2] / w) ** N) ** (1 / N)
                    g = rho * (1 - 1 / f) if f > 1e-9 else -min(w, h)
                    return math.hypot(max(0.0, g, -g - th), p[1] - s)
                n.dist = dist
            elif t == "port":
                R = EX.hits(EX.find(d, sh["on"])["profile"], sh["s"]) or [0]
                o, x = port_frame(sh["phi"])
                ro, u0, u1, s0 = sh["radius"], R[min(1, len(R) - 1)], sh["reach"], sh["s"]
                fl = sh.get("flange") or {}

                def dist(p, o=o, x=x, ro=ro, u0=u0, u1=u1, s0=s0, fl=fl):
                    u = p[0] * o[0] + p[2] * o[2]
                    rho = math.hypot(p[0] * x[0] + p[2] * x[2], p[1] - s0)
                    a = math.hypot(max(0.0, rho - ro), max(0.0, u0 - u, u - u1))
                    return min(a, math.hypot(max(0.0, rho - fl["radius"]), max(0.0, u1 - fl["thick"] - u, u - u1))) if fl else a
                n.dist = dist
                n.pts = [tuple(o[j] * u + x[j] * rr * math.cos(a) + (s0 + rr * math.sin(a) if j == 1 else 0) for j in range(3))
                         for u, rr in [(u0 + (u1 - u0) * i / 12, ro) for i in range(13)] + ([(u1, fl["radius"]), (u1 - fl["thick"], fl["radius"])] if fl else [])
                         for a in [math.pi * k / 8 for k in range(16)]]
                n.port = True
            else:
                continue
            n.box()
            out.append(n)
    return out


# ---------------- contacts ----------------
def ring_gap(a, b):
    """distance between two turned solids' sections"""
    best = 1e9
    for A, B in ((a, b), (b, a)):
        for loop in [A.loop] + A.holes:
            for q in loop:
                best = min(best, poly_d(B.loop, q[0], q[1], B.holes))
                if best <= 0:
                    return 0.0
    P = [L + L[:1] for L in [a.loop] + a.holes]
    Q = [L + L[:1] for L in [b.loop] + b.holes]
    for L in P:
        for M in Q:
            for i in range(len(L) - 1):
                for j in range(len(M) - 1):
                    if cross(L[i], L[i + 1], M[j], M[j + 1]):
                        return 0.0
    return best


def cross(a, b, c, d):
    o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


ALL = "all round"


def contact(a, b, tol):
    """None, ALL, or the angles (degrees round the axis) where a and b touch"""
    if any(a.lo[j] - tol > b.hi[j] or b.lo[j] - tol > a.hi[j] for j in range(3)):
        return None
    if a.loop and b.loop:
        return ALL if ring_gap(a, b) <= tol else None
    out = []
    for A, B in ((a, b), (b, a)) if len(a.pts) < len(b.pts) else ((b, a), (a, b)):
        if out and min(A.size, B.size) < 12 * tol:
            break      # a small solid's own points already show where they touch
        x0, y0, z0 = [v - tol for v in B.lo]
        x1, y1, z1 = [v + tol for v in B.hi]
        for p in A.pts:
            if x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and z0 <= p[2] <= z1 and touches(B, p, tol):
                out.append(ALL if math.hypot(p[0], p[2]) < 1e-6 else deg(p))
    return out or None


def where(a, b, tol):
    """the points at which two solids touch"""
    return [p for A, B in ((a, b), (b, a)) for p in A.pts if all(B.lo[k] - tol <= p[k] <= B.hi[k] + tol for k in range(3)) and touches(B, p, tol)]


def touches(n, p, tol):
    """n.dist(p) <= tol, for a pipe without measuring the pieces that p is nowhere near"""
    return on_legs(n.legs, p, tol) if n.legs is not None else n.near(p, tol) if n.near else n.dist(p) <= tol


def on_legs(legs, p, tol):
    far = tol * 1.0001 + 1e-9
    x, y, z = p[0], p[1], p[2]
    for a, b, rad, lo, hi in legs:
        if lo[0] - far <= x <= hi[0] + far and lo[1] - far <= y <= hi[1] + far and lo[2] - far <= z <= hi[2] + far and rod(p, a, b, rad) <= tol:
            return True
    return False


def label(n):
    nm = n.sh.get("name")
    same = re.search(r"--(\d+)$", nm) if n.sh["type"] == "solid" and isinstance(nm, str) else None        # (one of several of this name: free.expand)
    nm = nm[:same.start()] if same else nm
    kind = {"revolve": "turned shape", "lathe": "turned shape"}.get(n.sh["type"], n.sh["type"])
    one = " (piece %d of %d)" % (n.k + 1, n.sh["count"] if n.sh["type"] == "array" else len(n.sh["places"])) if n.sh["type"] == "array" or n.k is not None and n.sh["type"] == "solid" else " (number %s of this name)" % same.group(1) if same else ""
    twin = n.sh["type"] == "solid" and str(nm).endswith("-far")        # (free.expand gives it this name)
    return "the %s%s%s of part '%s'" % (n.sh.get("form", kind), " '%s'%s" % (nm[:-4] if twin else nm, " (its copy made by `mirror`, on the other side of 0)" if twin else "") if nm and "/" not in str(nm) else "", one, n.pid)


def states(d):
    """the cuts the page shows: name, {layer: wedge}"""
    base = {k: v if isinstance(v, dict) else list(v) for k, v in cuts_of(d).items()}
    out = [("the opening cut", base)]
    for i, s in enumerate(d.get("steps") or []):
        if isinstance(s.get("cut"), dict) and s["cut"]:
            out.append(("step %d's cut" % (i + 1), dict(base, **{k: list(v) for k, v in s["cut"].items()})))
    return out


def analyse(d, ext):
    """(problems, floating automatic pieces). A problem: {"node", "why", "gap", "near", "state", "wedge"}"""
    L = max(ext[1] - ext[0], 2 * ext[2])
    tol, run = TOUCH * L, RUN * L
    N = nodes_of(d, L / 60)
    if len(N) < 2:
        return [], [], N
    pairs = []
    order = sorted(range(len(N)), key=lambda i: N[i].lo[1])
    for x, i in enumerate(order):
        for j in order[x + 1:]:
            a, b = N[i], N[j]
            if b.lo[1] > a.hi[1] + run:
                break
            if a.sh is b.sh and a.sh["type"] == "array":
                continue
            c = contact(a, b, run if bool(a.spool) != bool(b.spool) else tol)
            if c is not None:
                pairs.append((i, j, c))
    d["_touch"] = {}            # what touches what, for the close-ups (lens.py)
    for i, j, _ in pairs:
        for a, b in ((N[i], N[j]), (N[j], N[i])):
            d["_touch"].setdefault(id(a.sh), set()).add(id(b.sh))
    problems, autos, seen = [], [], set()

    def groups(live, edges):
        par = {i: i for i in live}

        def find(x):
            while par[x] != x:
                par[x] = par[par[x]]
                x = par[x]
            return x
        # what stands still must be held by what stands still: a turning shaft carries no housing
        for i, j in edges:
            if not N[i].spool and not N[j].spool:
                par[find(i)] = find(j)
        still = {}
        for i in live:
            if not N[i].spool:
                still.setdefault(find(i), []).append(i)
        big = max(still.values(), key=lambda m: sum(N[i].size for i in m)) if still else []
        for i, j in edges:
            if N[i].spool and N[j].spool or (N[i].spool and j in big) or (N[j].spool and i in big):
                par[find(i)] = find(j)
        g = {}
        for i in live:
            g.setdefault(find(i), []).append(i)
        return sorted(g.values(), key=lambda m: -sum(N[i].size for i in m))

    def report(gs, state, cuts):
        for g in gs[1:]:
            lead = max(g, key=lambda i: N[i].size)
            real = [i for i in g if not N[i].sh.get("auto")]
            for i in g:
                if N[i].sh.get("auto"):
                    autos.append(N[i])
            key = frozenset((id(N[i].sh)) for i in real)
            if not real or key in seen:
                continue
            seen.add(key)
            lead = max(real, key=lambda i: N[i].size)
            main = [i for i in gs[0] if not N[i].sh.get("auto") and (N[lead].spool or not N[i].spool)]
            gap, near = 1e9, None
            pts = [p for i in real for p in N[i].pts[:: max(1, len(N[i].pts) // 400)]]
            lo = [min(p[j] for p in pts) for j in range(3)]
            hi = [max(p[j] for p in pts) for j in range(3)]
            apart = lambda i: math.sqrt(sum(max(0.0, N[i].lo[j] - hi[j], lo[j] - N[i].hi[j]) ** 2 for j in range(3)))
            for i in sorted(main, key=apart):
                if apart(i) >= gap or gap <= 0:
                    break
                q = min(N[i].dist(p) for p in pts)
                q = min([q] + [N[k].dist(p) for k in real for p in N[i].pts[:: max(1, len(N[i].pts) // 300)]])
                if q < gap:
                    gap, near = q, N[i]
            problems.append({"node": N[lead], "gap": gap, "near": near, "state": state, "cuts": cuts, "others": [N[i] for i in real if i != lead], "tol": tol})
    live = range(len(N))
    report(groups(live, [(i, j) for i, j, _ in pairs]), None, {})
    closed_bad = {id(N_) for p in problems for N_ in [p["node"]] + p["others"]}
    for name, cuts in states(d):
        gone = set()
        for i, n in enumerate(N):
            w = cuts.get(n.gone) if n.gone else None
            if w and any(taken(p, w) for p in n.pts if isinstance(w, dict) or math.hypot(p[0], p[2]) > 1e-6):
                gone.add(i)
            w = cuts.get(n.clip) if n.clip else None
            if w and not n.loop and all(taken(p, w) for p in n.pts if isinstance(w, dict) or math.hypot(p[0], p[2]) > 1e-6):
                gone.add(i)
        edges = []
        for i, j, c in pairs:
            if i in gone or j in gone or not beside(N[i], N[j], tol) or not beside(N[j], N[i], tol):
                continue
            wa, wb = [cuts.get(n.layer or n.clip) if (n.layer or n.clip) else None for n in (N[i], N[j])]
            if isinstance(wa, dict) or isinstance(wb, dict):        # a box of space: some place where they touch must be left on both
                if any(not (wa and taken(p, wa)) and not (wb and taken(p, wb)) for p in where(N[i], N[j], run if bool(N[i].spool) != bool(N[j].spool) else tol)):
                    edges.append((i, j))
                continue
            # two turned solids touch all round: some angle must be left on both
            angles = [q * 7.5 - 180 for q in range(48)] if ALL in c or c == ALL else c
            nums = [q for q in angles if q != ALL]
            slack = 1.5 if nums and max(abs((q - nums[0] + 180) % 360 - 180) for q in nums) < 4 else 0   # a bolt on the very edge of the cut still sits on it
            if any(not in_wedge(q, wa, slack) and not in_wedge(q, wb, slack) for q in nums):
                edges.append((i, j))
        live = [i for i in range(len(N)) if i not in gone and id(N[i]) not in closed_bad]
        report(groups(live, [(i, j) for i, j in edges if id(N[i]) not in closed_bad and id(N[j]) not in closed_bad]), name, cuts)
    return problems, autos, N


def beside(skin, n, tol):
    """does n touch this skin anywhere outside its windows? (true for a skin without any)"""
    if not skin.win:
        return True
    near = [p for p in n.pts if skin.dist(p) <= tol] or [p for p in skin.pts if n.dist(p) <= tol]
    return any(not WN.inside(skin.sh, p[1], deg(p)) for p in near) or not near


def nudge(p):
    """a pipe or a handle that stops short of what should hold it: (which end, the point as written, how far, which way)"""
    path, near, F = p["node"].sh.get("path"), p["near"], p.get("frame")
    if not near or not F or not isinstance(path, list) or len(path) < 2:
        return None
    here = lambda q: near.dist(OL.loc(*q))
    try:
        ends = [(here(F.point(path[i])), i) for i in (0, -1)]
        d0, i = min(ends)
        q, step = list(F.point(path[i])), round(p["gap"] + 0.005, 2) + 2 * p["tol"]
        ways = {"inward (a smaller r)": (-step, 0), "outward (a larger r)": (step, 0), "along the machine (a larger s)": (0, step), "along the machine (a smaller s)": (0, -step)}
        way = min(ways, key=lambda k: here((max(0.0, q[0] + ways[k][0]), q[1] + ways[k][1], q[2])))
        if here((max(0.0, q[0] + ways[way][0]), q[1] + ways[way][1], q[2])) >= d0:
            return None
    except (TypeError, ValueError, KeyError):
        return None
    return "last" if i else "first", json.dumps(path[i]), "%.2f" % step, way


def beside_it(p, w):
    """the piece sits on the wall inside the wedge: which angle, and a wedge that leaves it its wall"""
    n, near = p["node"], p["near"]
    q = sorted((near.dist(x), k) for k, x in enumerate(n.pts) if math.hypot(x[0], x[2]) > 1e-6)
    foot = [deg(n.pts[k]) for v, k in q if v <= q[0][0] + 2 * p["tol"]] if q else []
    layer = near.layer or near.clip
    if not foot:
        return ""
    a, b = w
    off = [(f - a) % 360 for f in foot]          # how far into the wedge, from its first angle
    inside = [f for f in off if 0 < f < (b - a)]
    if len(inside) < 0.5 * len(off):
        return ""
    lo, hi = math.floor(a + min(inside) - 8), math.ceil(a + max(inside) + 8)
    new = (hi, b) if b - hi >= lo - a else (a, lo)
    say = "It sits on the wall at phi %d, and the wedge of the layer '%s' (cut.layers.%s: %g to %g) takes that wall away." % (round((a + sum(inside) / len(inside) + 180) % 360 - 180), layer, layer, a, b)
    return say + (" End the wedge beside it: [%g, %g]." % new if new[1] - new[0] >= 45 else "") + " Or move the piece to an angle outside the wedge, or write \"with\": \"%s\" to let it be taken away with the wall." % layer


def fix_for(p):
    n, sh, t = p["node"], p["node"].sh, p["node"].sh["type"]
    near = label(p["near"]) if p["near"] else "the machine"
    if p["state"] is None and t == "solid" and p["near"]:
        a = min(n.pts[::max(1, len(n.pts) // 600)], key=p["near"].dist)
        b = min(p["near"].pts, key=lambda q: math.dist(a, q))
        v = [b[k] - a[k] for k in range(3)]
        v = v if OL.ORIENT["up"] else [v[1], -v[0], v[2]]
        if p.get("lean"):
            a = math.radians(-p["lean"])
            v = [v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a), v[2]]
        v = [round(x, 2) for x in v]
        return "The way to it is about [%g, %g, %g]: move or lengthen the piece so that they overlap a little, or put what really holds it there (a post, a rail, a pin)." % tuple(v)
    if p["state"] is None:
        g = "%.2f" % p["gap"]
        shelf = p["near"].sh.get("_shelves") if p["near"] else None
        if shelf and t in ("box", "cylinder", "cone", "revolve", "lathe", "array", "coil", "ring"):
            low, wide = min(q[1] for q in n.pts), max(math.hypot(q[0], q[2]) for q in n.pts if q[1] <= min(q[1] for q in n.pts) + 0.05 * (max(q[1] for q in n.pts) - min(q[1] for q in n.pts)) + 1e-6)
            s, th, inner = min(shelf, key=lambda q: abs(q[0] + q[1] - low))
            if inner >= wide - p["tol"] and abs(s + th - low) <= max(4 * p["tol"], p["gap"]):
                return "The shelf at s = %g does not reach under it: its `inner` is the radius of the shelf's inner edge (%g), and this piece is only %.2f wide from the axis. Write \"inner\": %.2f or less." % (s, inner, wide, 0.8 * wide)
        if t in ("tube", "handle"):
            end = nudge(p)
            return (("Move the %s point of its path, %s, %s %s: then it runs into %s." % (*end, near)) if end else "Lengthen its path by %s, so that it runs into %s." % (g, near)) + " A pipe or stub that leaves a casing is a \"port\": it grows out of the wall with a proper joint and is cut open with it."
        if t in ("box", "cylinder", "cone", "sphere", "array", "knob", "spout"):
            return "Move its `at` by %s toward %s so that they overlap (`at` is the centre; \"anchor\": \"base\" makes it start there). Feet and brackets: use \"feet\" on a \"housing\", or a \"stand\"." % (g, near)
        if t in ("revolve", "lathe", "loft", "housing"):
            return "Something must carry it: extend it by %s to meet %s, or give the housing a shelf or a floor there (\"housing\" with \"shelves\"), or add a ring or plate between them." % (g, near)
        return "Close the gap of %s to %s: a part of a machine is always held by something." % (g, near)
    if t == "solid" and (n.pid, sh.get("name")) in FR.APART:
        box = FR.APART[(n.pid, sh.get("name"))]
        return "Of a `repeat` only the copies that the box '%s' reaches are taken away; this one lies outside it and stays, but what held it is gone. Let what holds it be cut through (\"cut\": \"%s\") and not taken away whole (`with`), or let this copy reach something that stays." % (box, box)
    if p["near"] and p["near"].win:
        return "It sits on skin that a window takes away. Move it, or draw the window's outline round it."
    w = p["cuts"].get((p["near"].layer or p["near"].clip) if p["near"] else None)
    if isinstance(w, dict):
        lo, hi, z = min(q[2] for q in n.pts), max(q[2] for q in n.pts), w["lo"][2]
        if all(v is None for v in w["lo"][:2] + w["hi"]) and lo >= z - 1e-6 and t == "tube" and sh.get("radii"):
            k = float("%.1g" % (p["tol"] / TOUCH / 80))
            return ("All of it lies before the cut (from %.2g to %.2g in front of it), where '%s' has taken the rest away; behind the cut the reader would not see it. Lay it on the cut face, as a band with a face of its own: every z of its path %.3g in front of that cut, "
                    "\"radius\": [[how broad, %g], ...], \"cut\": \"band\", \"loose\": \"it lies on the cut face\", and beside the other box \"band\": {\"front\": the same cut and %g more} (py scripts/start.py --section \"Bones that turn\"). Or leave it out and say so on the page.") % (
                lo - z, hi - z, p["near"].clip, 1.1 * k, k, k)
        if all(v is None for v in w["lo"][:2] + w["hi"]) and lo >= z - 1e-6 and not (n.layer or n.clip):
            return "All of it lies before the cut (from %.2g to %.2g in front of it), where '%s' has taken the rest away. Move it back by %.2g, so that it reaches behind the cut face and into what stays, or write \"cut\": \"%s\"%s." % (
                lo - z, hi - z, p["near"].clip, lo - z + 2 * p["tol"], p["near"].clip, " and let it reach through" if n.sh["type"] in ("solid", "tube") else "")
        return "The box '%s' takes away what holds it. Let it reach something that stays (a rail, the far wall), end the box beside it, or write \"with\": \"%s\" so that it is taken away with the wall." % (p["near"].clip, p["near"].clip)
    where = " (%g to %g)" % tuple(w) if w else ""
    if t == "array":
        return "The cut%s takes away what these pieces sit on. Write \"with\": \"%s\" so that they go with the cut, or place them outside the wedge." % (where, (p["near"].layer if p["near"] and p["near"].layer else "layer"))
    turn = beside_it(p, w) if w else ""
    if turn:
        return turn
    return "The cut%s takes away what holds it. Place it outside the wedge (on the wall that stays), turn the wedge away from it, or write \"with\": \"%s\" so that it is taken away with the wall." % (where, (p["near"].layer if p["near"] and p["near"].layer else "layer"))


def springs(R, d, ext):
    """a spring tied to a moving part: one end sits on that part, the other on something that stands still, and at its
    shortest its turns still have room. Writes which end is held ("from" or "to") for the page"""
    move = {p["id"]: p["move"] for p in d["parts"] if p.get("move")}
    todo = [(i, j, sh) for i, p in enumerate(d["parts"]) for j, sh in enumerate(p["shapes"]) if sh.get("type") == "coil" and sh.get("squeeze") in move]
    if not todo:
        return
    L = max(ext[1] - ext[0], 2 * ext[2])
    N, F, near = nodes_of(d, L / 60), OL.Frame(d), 1.5 * TOUCH * L
    for i, j, sh in todo:
        path, who = "parts/%d/shapes/%d" % (i, j), sh["squeeze"]
        o = OL.loc(sh["at"][0], 0.0, sh["at"][1]) if sh.get("at") else (0.0, 0.0, 0.0)
        ring = {e: [(o[0] + q[0], q[1], o[2] + q[2]) for q in ring_pts([(F.radius(sh["r"], sh[e]), sh[e])], 24)] for e in ("from", "to")}
        out = {"from": -sh["wire"], "to": sh["wire"]}

        def gap(e, ns):
            """how far the end stops from the nearest thing beyond it (a rod that the turns run along holds no end)"""
            best = 1e9
            for n in ns:
                for q in ring[e]:
                    a, b = n.dist(q), n.dist((q[0], q[1] + out[e], q[2]))
                    if b == 0 or b < a - 0.3 * sh["wire"]:
                        best = min(best, a)
            return max(0.0, best - sh["wire"])
        carried, still = [n for n in N if n.pid == who], [n for n in N if n.sh is not sh and n.pid not in move and not n.spool]
        held = min(("from", "to"), key=lambda e: gap(e, carried))
        other = "from" if held == "to" else "to"
        name = "the spring '%s'" % sh["name"] if sh.get("name") else "the spring of part '%s'" % d["parts"][i]["id"]
        if gap(held, carried) > near:
            R.err(path + "/squeeze", "%s is tied to '%s', but its nearest end does not reach it" % (name, who), "Let '%s' go up to that part (it stops %.2f short)." % (held, gap(held, carried)) if gap(held, carried) < 1e8 else "Let one end stop at a surface of that part.")
        if gap(other, still) > near:
            R.err(path + "/" + other, "%s has nothing to pull against: its other end (s = %g) touches nothing that stands still" % (name, sh[other]), "Let '%s' reach a wall, a floor or a bracket%s." % (other, " (%.2f further)" % gap(other, still) if gap(other, still) < 1e8 else ""))
        by, len0 = move[who]["shift"][1], sh["to"] - sh["from"]
        least, solid = min(len0, len0 + (by if held == "to" else -by)), 2.05 * sh["wire"] * sh["turns"]
        if least < solid:
            R.err(path + "/turns", "%s is only %.2f long when '%s' has pushed it together, and %g turns of a wire of radius %g need %.2f: its turns would run through each other" % (name, least, who, sh["turns"], sh["wire"], solid),
                  "At most %d turns, or wire of radius %.2f." % (max(1, int(least / (2.05 * sh["wire"]))), max(0.01, 0.95 * least / (2.05 * sh["turns"]))) if least > 0 else "The part goes further than the spring is long: move less, or start with a longer spring.")
        sh["held"] = held


def flicker(R, d, ext):
    """two turned surfaces in one place, facing the same way, flicker as hatching: one of them must give way"""
    L = max(ext[1] - ext[0], 2 * ext[2])
    eps, least = 0.0012 * L, 0.012 * L
    segs = []
    for pi, p in enumerate(d["parts"]):
        for i, sh in enumerate(p["shapes"]):
            if sh.get("type") != "revolve" or sh.get("auto") or sh.get("_mech"):
                continue
            q = sh["profile"]
            area = sum(q[k][0] * q[(k + 1) % len(q)][1] - q[(k + 1) % len(q)][0] * q[k][1] for k in range(len(q)))
            for k in range(len(q)):
                a, b = q[k][:2], q[(k + 1) % len(q)][:2]
                n = math.dist(a, b)
                if n >= least and max(a[0], b[0]) > 0.02 * L:
                    s = 1 if area > 0 else -1
                    segs.append((pi, i, sh, a, b, ((b[1] - a[1]) / n * s, -(b[0] - a[0]) / n * s), n))
    seen = set()
    for x in range(len(segs)):
        for y in range(x + 1, len(segs)):
            A, B = segs[x], segs[y]
            if A[2] is B[2] or (A[0], A[1], B[0], B[1]) in seen or A[5][0] * B[5][0] + A[5][1] * B[5][1] < 0.999:
                continue
            u = ((A[4][0] - A[3][0]) / A[6], (A[4][1] - A[3][1]) / A[6])
            off = max(abs((B[k][0] - A[3][0]) * A[5][0] + (B[k][1] - A[3][1]) * A[5][1]) for k in (3, 4))
            t = sorted((B[k][0] - A[3][0]) * u[0] + (B[k][1] - A[3][1]) * u[1] for k in (3, 4))
            if off <= eps and min(A[6], t[1]) - max(0.0, t[0]) >= least:
                seen.add((A[0], A[1], B[0], B[1]))
                names = [d["parts"][q[0]]["id"] for q in (A, B)]
                R.warn("parts/%d/shapes/%d" % (B[0], B[1]), "a surface of '%s' lies exactly on one of '%s' (near r = %.2f, s = %.2f): only one of the two is seen there, and at another angle perhaps bits of both" % (names[1], names[0], (B[3][0] + B[4][0]) / 2, (B[3][1] + B[4][1]) / 2),
                       "Let one end inside the other: move that edge by about %.2f, or stop it at the middle of the other's wall." % (0.01 * L))


def check(R, d, ext):
    """errors for everything that hangs free; automatic pieces that would are simply left out"""
    problems, autos, N = analyse(d, ext)
    if autos:
        drop = {id(n.sh) for n in autos if n.sh["type"] != "array"}
        for part in d["parts"]:
            part["shapes"] = [s for s in part["shapes"] if id(s) not in drop]
        for n in autos:
            if n.sh["type"] == "array" and not n.sh.get("with") and n.sh.get("clip"):
                n.sh["with"] = n.sh.pop("clip")
    for p in problems:
        if p["node"].sh.get("loose"):
            continue
        n = p["node"]
        idx = next((i for q in d["parts"] if q["id"] == n.pid for i, s in enumerate(q["shapes"]) if s is n.sh), 0)
        pi = next(i for i, q in enumerate(d["parts"]) if q["id"] == n.pid)
        more = " (with %d more shape%s)" % (len(p["others"]), "" if len(p["others"]) == 1 else "s") if p["others"] else ""
        if p["state"] is None:
            what = "%s%s hangs in the air: the nearest solid, %s, is %.2f away" % (label(n), more, label(p["near"]) if p["near"] else "none", p["gap"])
        else:
            what = "%s%s is left hanging in the air in %s: what holds it is cut away there" % (label(n), more, p["state"])
        R.err("parts/%d/shapes/%d" % (pi, idx), what[0].upper() + what[1:], fix_for(dict(p, frame=OL.Frame(d), lean=d.get("_lean"))))
    return problems
