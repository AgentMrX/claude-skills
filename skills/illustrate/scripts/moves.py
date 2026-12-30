"""Parts that go between two positions with a quantity (parts[].move): where each one stands in every view of the page, so
that lines, visibility and close-ups are judged where the reader sees it. A point on such a part is written as it lies with
the part at rest, with a fourth member that names the part ([r, s, phi, "move lever"]); it then goes with the part, as points
on a crank's parts do (mech.py). Everything stands at rest until a view is set. A part that moves by less than 1.5 percent of
the machine (a switch that tips, a vent that lifts) is left out: the tip of a line covers as much, and its line had better
stand still. Python standard library only."""
import contextlib
import copy
import math
import re

STILL = (((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), (0.0, 0.0, 0.0))


def at(P, p):
    M, t = P
    return tuple(M[i][0] * p[0] + M[i][1] * p[1] + M[i][2] * p[2] + t[i] for i in range(3))


def back(P, p):
    M, t = P
    q = [p[i] - t[i] for i in range(3)]
    return tuple(M[0][i] * q[0] + M[1][i] * q[1] + M[2][i] * q[2] for i in range(3))


def times(P, Q):
    """one pose carried by another: first Q, then P"""
    (A, a), (B, _) = P, Q
    return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)) for i in range(3)), at(P, Q[1])


def place_of(e, v):
    """how far one motion of a part has gone (0 as written, 1 all the way) when the quantity stands at v"""
    P = e.get("when")
    if not P:
        return v
    if v <= P[0][0]:
        return P[0][1]
    for a, b in zip(P, P[1:]):
        if v <= b[0]:
            return a[1] + (b[1] - a[1]) * (v - a[0]) / ((b[0] - a[0]) or 1)
    return P[-1][1]


def free_pose(mv, v):
    """a move placed by x, y and z: a turn about any line (a point of it, its direction), then a shift any way. Several (`each`)
    follow one quantity, the outermost first; one that turns on and on is taken as it stands at the start"""
    if "each" in mv:
        P = STILL
        for e in mv["each"]:
            if "turns" not in e:
                P = times(P, free_pose({k: q for k, q in e.items() if k != "when"}, place_of(e, v)))
        return P
    M, t = STILL
    if mv.get("turn"):
        o, (x, y, z) = mv["line"]
        a = math.radians(mv["turn"]) * v
        c, n, k = math.cos(a), math.sin(a), 1 - math.cos(a)
        M = ((c + x * x * k, x * y * k - z * n, x * z * k + y * n), (y * x * k + z * n, c + y * y * k, y * z * k - x * n), (z * x * k - y * n, z * y * k + x * n, c + z * z * k))
        w = at((M, (0.0, 0.0, 0.0)), o)
        t = tuple(o[i] - w[i] for i in range(3))
    s = mv.get("way") or (0.0, 0.0, 0.0)
    return M, tuple(t[i] + s[i] * v for i in range(3))


def shows(p, v):
    """how much of a part shows at a moment of the clock: 1, or what its `fade` says"""
    return place_of({"when": p["fade"]}, v) if p.get("fade") else 1.0


def unseen(d, step, i):
    """the parts that do not show at any moment of this step (the i-th): the page leaves them out of its close-up too. A step whose close-up the opening page shows as well counts the moment at which that page stands"""
    clock = ((d.get("motion") or {}).get("quantities") or {}).get("play") or {}
    sw, at = step.get("sweep") or {}, (step.get("hold") or {}).get("play")
    span = [sw["from"], sw["to"]] if sw.get("of") == "play" else [at] * 2 if at is not None else [0.0, 1.0]
    first = ((d.get("lens") or {}).get("opening") or {}).get("step", 1) - 1
    more = [clock.get("start", 0.0)] if i == first else []
    return [p["id"] for p in d["parts"] if p.get("fade") and max(shows(p, v) for v in more + span + [q[0] for q in p["fade"] if span[0] <= q[0] <= span[1]]) <= 0.02]


FAR = 0.015


def is_free(mv):
    return "line" in mv or "way" in mv or "each" in mv


def moments(mv, most=24):
    """the values of its quantity at which a part is looked at to know its whole way: 1, or every moment that its motions name"""
    if "each" not in mv:
        return [1.0]
    V = sorted({round(q[0], 4) for e in mv["each"] if not e.get("on") for q in e.get("when") or [[0.0], [0.5], [1.0]]} | {0.0, 1.0})
    V = sorted(set(V) | {round((a + b) / 2, 4) for a, b in zip(V, V[1:])})
    return V[:: len(V) // most + 1]


def swept(mv):
    """where a part gets to that turns on and on: [pose], one for each twelfth of a turn, wherever its other motions take it"""
    out, L = [], mv.get("each") or []
    round_ = lambda e: "turns" in e or e.get("on")      # (one that goes on from round to round gets everywhere as well)
    if any(round_(e) for e in L):
        for v in moments(mv, 6):
            for i in range(1, 12):
                P = STILL
                for e in L:
                    q = {k: x for k, x in e.items() if k not in ("when", "turns", "on")}
                    P = times(P, free_pose(dict(q, turn=30.0 * i), 1.0) if round_(e) else free_pose(q, place_of(e, v)))
                out.append(P)
    return out


class Moves:
    def __init__(self, d, F):
        self.mv = {p["id"]: p["move"] for p in d["parts"] if isinstance(p.get("move"), dict)}
        self.by = {k: m["by"] for k, m in self.mv.items()}
        self.v = {k: 0.0 for k in self.mv}
        self.span = None
        self.pivot = {k: F.point(m.get("pivot") or [0, 0, 0]) for k, m in self.mv.items()}

    def __deepcopy__(self, memo):
        return self

    def pose(self, pid, v=None):
        """the page's moverPose: a turn about the pivot, then a shift outward along the pivot's phi and along the axis"""
        v = self.v[pid] if v is None else v
        if not v and "each" not in self.mv[pid]:
            return STILL
        m, (r, s, ph) = self.mv[pid], self.pivot[pid]
        if is_free(m):
            return free_pose(m, v)
        a, t = math.radians(ph), math.radians(m.get("turn") or 0) * v
        o = (r * math.sin(a), s, r * math.cos(a))
        x, y, z = {"axial": (0.0, 1.0, 0.0), "radial": (math.sin(a), 0.0, math.cos(a))}.get(m.get("axis"), (math.cos(a), 0.0, -math.sin(a)))
        c, n, k = math.cos(t), math.sin(t), 1 - math.cos(t)
        M = ((c + x * x * k, x * y * k - z * n, x * z * k + y * n), (y * x * k + z * n, c + y * y * k, y * z * k - x * n), (z * x * k - y * n, z * y * k + x * n, c + z * z * k))
        up, along = m.get("shift") or (0, 0)
        w = at((M, (0.0, 0.0, 0.0)), o)
        return (M, (o[0] - w[0] + up * v * math.sin(a), o[1] - w[1] + along * v, o[2] - w[2] + up * v * math.cos(a)))

    def away(self, pid):
        """does this part stand elsewhere than it was written, in the view at hand? One with several motions, or that rides on
        another, may do so at the very start of the clock"""
        return bool(self.v[pid]) or "each" in self.mv[pid] and self.pose(pid) != STILL

    def carry(self, key, p, v=None):
        return at(self.pose(key[5:], v), p)

    def way(self, pid):
        """the values of its quantity to look at for a close-up: both ends of its way; of a part with several motions only the
        stretch that the step in hand shows, for its whole way comes back to where it began"""
        if "each" not in self.mv[pid] or not self.span:
            return (0.0, 1.0)
        a, b = [s.get(pid, 0.0) for s in self.span]
        return [a + (b - a) * i / 4 for i in range(5)] if a != b else [a]

    def home(self, pid, p):
        """where a point of the part, seen now, lies when the part is at rest"""
        return back(self.pose(pid), p)

    def like(self, pid):
        """the parts that go together with this one: they follow the same quantity"""
        return [k for k in self.mv if self.by[k] == self.by[pid]]


def held(sh):
    """the moving parts that hold the ends of a spring, a rod or a limb"""
    e = sh.get("tied") or (sh.get("ends") if isinstance(sh.get("ends"), dict) else {})
    return [e[k] for k in ("from", "to") if k in e] + (list(sh["riders"].values()) if sh.get("riders") else [])


def attach(d, F, size=None):
    """tell every shape of a part that moves far enough (size: the machine's) which part it goes with"""
    import outline as OL
    if size is None:
        s0, s1, R = OL.extent(d)
        size = max(s1 - s0, 2 * R)
    m = d.get("_move")
    if not m:
        if not any(isinstance(p.get("move"), dict) for p in d["parts"]):
            return None
        m = Moves(d, F)
        for p in [p for p in d["parts"] if p["id"] in m.mv]:
            pts, ends = OL.sample_parts({"walls": d.get("walls"), "parts": [p]}, max(size / 40, 1e-3), 12, solid=True), [m.pose(p["id"], v) if "each" not in p["move"] else free_pose({"each": [e for e in p["move"]["each"] if not e.get("on")]}, v) for v in moments(p["move"])]
            if max((math.dist(at(end, q[:3]), q[:3]) for end in ends for q in pts), default=0.0) < FAR * size:
                del m.mv[p["id"]], m.v[p["id"]], m.by[p["id"]]
        if not m.mv:
            return None
    d["_move"] = m
    for p in d["parts"]:
        for sh in p["shapes"]:
            if p["id"] in m.mv:
                sh["_move"] = (m, p["id"])
            if any(k in m.mv for k in held(sh)):
                sh["_ends"] = m
            if sh.get("type") == "coil" and sh.get("squeeze") in m.mv:
                sh["_drawn"] = (m, sh["squeeze"])
            if sh.get("type") == "charge" and sh.get("link") in m.mv and not d.get("axes"):
                sh["_drawn"] = (m, sh["link"])
    return m


def detach(d):
    d.pop("_move", None)
    for p in d["parts"]:
        for sh in p["shapes"]:
            sh.pop("_move", None)
            sh.pop("_drawn", None)
            sh.pop("_ends", None)


def use(d, v=None):
    """from here on the moving parts stand there ({part: 0..1}); None: at rest"""
    m = d.get("_move")
    if m:
        m.v = {k: (v or {}).get(k, 0.0) for k in m.mv}


def ends_of(sh, v=None):
    """from where to where a coil reaches now: the end that a moving part holds goes with it"""
    w = sh.get("_drawn")
    if not w or not sh.get("held"):
        return sh["from"], sh["to"]
    h = w[0].mv[w[1]]["shift"][1] * (w[0].v[w[1]] if v is None else v)
    return (sh["from"], sh["to"] + h) if sh["held"] == "to" else (sh["from"] + h, sh["to"])


def room_of(sh):
    """from where to where the air beside a hand-moved piston reaches now"""
    w = sh.get("_drawn")
    face = sh["crown"] + (w[0].mv[w[1]]["shift"][1] * w[0].v[w[1]] if w else 0.0)
    return (sh["bottom"], max(sh["bottom"] + 1e-3, face)) if sh.get("side") == "below" else (face, max(face + 1e-3, sh["top"]))


def short(d, pid):
    """with a part's springs as short as they get: what is on them then is on them always. (Other parts: as they stand)"""
    m, at_ = d.get("_move"), {}
    for p in d["parts"] if m else []:
        for sh in p["shapes"] if p["id"] == pid else []:
            if sh.get("_drawn") and sh.get("held"):
                L = [e[1] - e[0] for e in (ends_of(sh, 0.0), ends_of(sh, 1.0))]
                at_.update({k: float(L[1] < L[0]) for k in m.like(sh["squeeze"])})
    return resting(d, dict(m.v, **at_)) if at_ else contextlib.nullcontext()


@contextlib.contextmanager
def resting(d, v=None):
    m = d.get("_move")
    kept = dict(m.v) if m else None
    use(d, v)
    try:
        yield
    finally:
        if m:
            m.v = kept


def key_of(sh):
    q = sh.get("_move")
    return "move " + q[1] if q else None


def stands(d, st):
    """the positions at which the moving parts come to rest in a view, one after the other: ({part: 0..1}, ...). st: a step,
    None for the opening page, "off" for the switched-off machine. A step that sweeps a quantity rests at both its ends;
    one that sets off an event (a switch that jumps) rests after it"""
    import lens as LN
    m = d.get("_move")
    if not m:
        return []
    clamp = lambda v: max(0.0, min(1.0, v))
    where = lambda hold: (lambda Q: {k: clamp(Q.get(q, 0.0)) for k, q in m.by.items()})(LN.step_state(d, {"hold": hold} if hold else None))
    if st is None or st == "off":
        return [where({"drive": 0.0} if st else {})]
    hold, sw = dict(st.get("hold") or {}), st.get("sweep")
    if sw:
        return [where(dict(hold, **{sw["of"]: sw[e]})) for e in ("from", "to")]
    out, done = [where(hold)], dict(hold)
    for ev in (d.get("motion") or {}).get("events") or []:
        if ev["when"] in hold and (hold[ev["when"]] >= ev["above"] if "above" in ev else hold[ev["when"]] <= ev["below"]):
            done.update(ev["set"])
    if done != hold:
        out.append(where(done))
    return out


def look(d, st):
    """stand as a step's close-up is judged: where the part comes to rest (after its sweep, after the event it sets off)"""
    S = stands(d, st)
    if S:
        use(d, S[-1])
        d["_move"].span = (S[0], S[-1])         # (and from where it got there)


def between(a, b, n=10):
    return [{k: a[k] + (b[k] - a[k]) * i / n for k in a} for i in range(n + 1)]


def whole(m, plan, n=10):
    """every position each group of parts can take, the others where they stand in this view"""
    out, seen = [], set()
    for k in m.mv:
        if m.by[k] not in seen:
            seen.add(m.by[k])
            out += [dict(plan, **{q: i / n for q in m.like(k)}) for i in range(n + 1)]
    return out


# ---------------- one shape that moves in a part that stands ----------------
def alone(R, d):
    """a shape with a `move` of its own (a flap in a throat) becomes a part that moves, `part-shape`, with its part's name and in all of
    its part's steps; shapes of one part with the same `move` go together. In a drawing with `systems` it is plain metal, and so stands
    out from its part, unless a system lists it. With `space` it rides on its part. Where every shape moves, each its own way (small
    bones that rock), the part itself is its first shape with that shape's `move`, and no other rides on it. What is said of the new
    part later is said of the shape: the ways are kept in R.home"""
    P = d.get("parts")
    if not isinstance(P, list) or not any(isinstance(sh, dict) and "move" in sh for p in P if isinstance(p, dict) for sh in (p.get("shapes") if isinstance(p.get("shapes"), list) else [])):
        return
    free, ids, more, R.home, R.stood = "space" in d, {p.get("id") for p in P if isinstance(p, dict)}, [], [], {}
    after = {}      # the new parts that stand right after another
    for i, p in enumerate(list(P)):
        S = p.get("shapes") if isinstance(p, dict) and isinstance(p.get("id"), str) and isinstance(p.get("shapes"), list) else []
        if not any(isinstance(sh, dict) and "move" in sh for sh in S):
            continue
        j0 = next(j for j, sh in enumerate(S) if isinstance(sh, dict) and "move" in sh)
        path = "parts/%d/shapes/%d/move" % (i, j0)
        whole = all(isinstance(sh, dict) and "move" in sh for sh in S)
        if whole and all(sh["move"] == S[0]["move"] for sh in S):
            R.err(path, "every shape of '%s' has the same `move`, so nothing of the part stays" % p["id"], "Write `move` once, on the part.")
            return
        carried = next((q["id"] for q in P if isinstance(q, dict) and q.get("rides") == p["id"] and isinstance(q.get("id"), str)), None)
        if whole and ("move" in p or carried):
            R.err(path, "every shape of '%s' has a `move` of its own, so nothing of the part stays%s" % (p["id"], " to carry '%s'" % carried if carried else " to go with the `move` of the part"),
                  "Leave one shape without a `move`%s." % (", or let '%s' ride on a part of its own" % carried if carried else ", or take the `move` of the part away"))
            return
        if "move" in p and not free:
            R.err(path, "'%s' moves as a whole, and a shape in it has a `move` too" % p["id"], "Let one of them move: a shape in a part that moves needs a file placed by x, y and z.")
            return
        rows, stay = [], []
        for j, sh in enumerate(S):
            if not (isinstance(sh, dict) and "move" in sh):
                stay.append(sh)
                continue
            mv = sh.pop("move")
            row = next((r for r in rows if r[0] == mv), None)
            if row is None:
                rows.append((mv, [], []))
                row = rows[-1]
            row[1].append(sh)
            row[2].append(j)
        if whole:       # the first of them is the part, with its labels; the others stand beside it
            p["move"], stay, was = rows.pop(0)
            R.home.append((i, i, was))
        S[:] = stay
        for mv, shapes, was in rows:
            n = re.sub(r"[^a-z0-9]+", "-", str(shapes[0].get("name") or "piece").lower()).strip("-") or "piece"
            new = k = "%s-%s" % (p["id"], n)
            while new in ids:
                new += "-2"
            ids.add(new)
            q = {"id": new, "name": p.get("name"), "shapes": shapes, "move": mv}
            q.update({m: copy.deepcopy(p[m]) for m in ("detail", "fade", "shift") if m in p})
            if free and not whole:
                q["rides"] = p["id"]
            elif "rides" in p:
                q["rides"] = p["rides"]
            R.home.append((len(P), i, was))
            if whole:
                after.setdefault(i, []).append(len(P))
            P.append(q)
            more.append((p["id"], new, {sh.get("name") for sh in shapes}))
    if after:
        late = {k for L in after.values() for k in L}
        order = [k for i in range(len(P)) if i not in late for k in [i] + after.get(i, [])]
        P[:], R.stood = [P[k] for k in order], dict(enumerate(order))
    lists = [s for s in d.get("steps") or [] if isinstance(s, dict)]
    for old, new, names in more:
        for L in [s.get("zone") for s in lists] + [s["lens"].get(k) for s in lists if isinstance(s.get("lens"), dict) for k in ("look", "hide")]:
            if isinstance(L, list) and old in L and new not in L:
                L.append(new)
        for s in lists:
            if isinstance(s.get("lens"), dict) and isinstance(s["lens"].get("show"), list) and any(isinstance(x, dict) and x.get("use") == old for x in s["lens"]["show"]):
                s["lens"]["show"].append({"use": new})
        for n in d.get("names") or [] if isinstance(d.get("names"), list) else []:
            if isinstance(n, dict) and n.get("part") == old and n.get("shape") in names - {None}:
                n["part"] = new


def said_of(R):
    """the messages about such a part name the shape as the author wrote it"""
    home, stood = getattr(R, "home", None) or [], getattr(R, "stood", None) or {}
    n = {}          # how the shapes that stay are counted now, and where they stood
    for _, i, was in home:
        n.setdefault(i, set()).update(was)
    for L in (R.errors, R.warnings, R.held):
        for k, t in enumerate(L):
            m = re.match(r"parts/(\d+)(?:/shapes/(\d+))?", t)
            if not m:
                continue
            i, j = stood.get(int(m.group(1)), int(m.group(1))), m.group(2)
            if i != int(m.group(1)):
                L[k] = t = "parts/%d" % i + t[m.end(1):]
                m = re.match(r"parts/(\d+)(?:/shapes/(\d+))?", t)
            row = next((h for h in home if h[0] == i), None)
            if row and row[0] == row[1] and j is None and not t.startswith("parts/%d/move" % i):
                continue
            if row:
                rest = t[m.end():]
                L[k] = "parts/%d/shapes/%d" % (row[1], row[2][min(int(j or 0), len(row[2]) - 1)]) + rest
            elif i in n and j is not None:
                stayed = [x for x in range(int(j) + len(n[i]) + 1) if x not in n[i]]
                L[k] = "parts/%d/shapes/%d" % (i, stayed[int(j)]) + t[m.end():]
