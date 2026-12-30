"""A position that the reader sets by hand (motion.position): a slider with two to four named stops, each a moment of the clock
`play`. The slider goes through the moments between its first stop and its last, evenly in what is seen to move and not in time;
and for every other moment of the round (the way back) the build finds the place of the slider where the thing stands alike, so
that the knob goes along with what a step plays. A gauge beside it reads how far a part has gone, or says a word for each stop.
Python standard library only."""
import moves as MV

SHARE = 0.1         # of the way between two stops that belongs to time alone: what glows or flows while nothing moves is passed too
FINE = 120          # places along the slider, and moments round the clock, that are compared
ALIKE = 0.06        # as far apart as two poses may be, in shares of a part's way, and still pass for one


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def line(points, x):
    """the value at x of [[x, y], ...]; of two points at one x the first"""
    if x <= points[0][0]:
        return points[0][1]
    for a, b in zip(points, points[1:]):
        if x <= b[0]:
            return a[1] + (b[1] - a[1]) * (x - a[0]) / ((b[0] - a[0]) or 1)
    return points[-1][1]


def place(E, t):
    """how far one part has gone at a moment: the mean of its motions"""
    return sum(MV.place_of(e, t) for e in E) / len(E)


def rise(E):
    """the stretch of the round in which a part first goes its longest way out: (from, to), or None when it stands still"""
    T = sorted({0.0, 1.0} | {q[0] for e in E for q in e["when"]})
    best, i = (1e-6, None), 0
    while i < len(T) - 1:
        j = i
        while j < len(T) - 1 and place(E, T[j + 1]) >= place(E, T[j]) - 1e-9:
            j += 1
        lo, hi = place(E, T[i]), place(E, T[j])
        if hi - lo > best[0] + 1e-6:
            a = max(t for t in T[i:j + 1] if place(E, t) <= lo + 1e-9)
            best = (hi - lo, (a, min(t for t in T[i:j + 1] if place(E, t) >= hi - 1e-9)))
        i = max(j, i + 1)
    return best[1]


def reach(E, a, b, share):
    """the moment between a and b at which a part has gone this share of its way there"""
    want = place(E, a) + (place(E, b) - place(E, a)) * share
    for _ in range(50):
        m = (a + b) / 2
        a, b = (m, b) if place(E, m) < want else (a, m)
    return round((a + b) / 2, 5)


def compile_(R, d, rows, check_keys):
    """rows: {part: its own motions with their moments}, for the parts that begin a motion. Writes what the page plays into
    motion.position, and the moment at which it opens into the clock. The gauges that read a part become quantities"""
    mo = d.get("motion") or {}
    pos, Q = mo.get("position"), mo.get("quantities") or {}
    gauges(R, d, rows)
    if pos is None:
        if "play" in Q and "drive" not in mo and any(rise(E) for E in rows.values()) and any(isinstance(sh, dict) and "tied" in sh for p in d["parts"] for sh in p.get("shapes") or []):
            R.notes.append("this joint moves by itself; the reader can set it by hand with a slider: \"motion\": {..., \"position\": {\"name\": \"Knee\", \"stops\": [\"Straight\", \"Half\", \"Bent\"]}}")
        return
    path, n0 = "motion/position", len(R.errors)
    mo.pop("position")
    if "drive" in mo:
        R.err(path, "this page has a `drive` as well, and there is one control", "Keep `position` for a thing that a hand sets (a knee, a key, a lever), and take `drive` out; or keep `drive` for one that runs faster and slower.")
        return
    if "play" not in Q:
        R.err(path, "the stops are moments of the clock `play`, and there is none", "Write \"motion\": {\"play\": {\"seconds\": 6}, \"position\": {...}}.")
        return
    if not check_keys(R, path, pos, {"name", "stops", "of", "opens"}, {"name", "stops"}):
        return
    movers = list(rows)
    L = pos.get("stops")
    words = isinstance(L, list) and all(isinstance(s, str) for s in L)
    if not isinstance(L, list) or not 2 <= len(L) <= 4 or not words and not all(isinstance(s, list) and len(s) == 2 and isinstance(s[0], str) and is_num(s[1]) and 0 <= s[1] <= 1 for s in L):
        R.err(path + "/stops", "stops are two to four names, [\"Straight\", \"Half\", \"Bent\"], or names with their moments, [[\"Out\", 0], [\"In\", 0.3], [\"Turned\", 0.5]]", "Names alone are spread evenly along the way of the part that moves; moments (0 to 1, rising) are for a thing with several motions one after the other.")
        return
    names = [s if words else s[0] for s in L]
    if len(set(names)) < len(names) or not all(n.strip() for n in names):
        R.err(path + "/stops", "each stop has a name of its own", "For example \"Straight\", \"Half\", \"Bent\".")
        return
    if "of" in pos and pos["of"] not in rows:
        R.err(path + "/of", "'%s' has no `when` of its own along the clock `play`" % pos["of"], "Name the part that begins the motion: %s." % (", ".join(movers) or "give one a `move` with a `when`"))
        return
    lead = rows.get(pos.get("of")) or next((E for E in rows.values() if rise(E)), None)
    if words:
        way = rise(lead) if lead else None
        if not way:
            R.err(path + "/stops", "no part goes from one place to another along the clock, so names alone say nothing", "Give a part a `move` with a `when`, or write each stop with its moment: [[\"Out\", 0], [\"In\", 0.4]].")
            return
        T = [way[0]] + [reach(lead, way[0], way[1], i / (len(L) - 1)) for i in range(1, len(L) - 1)] + [way[1]]
    else:
        T = [s[1] for s in L]
        bad = next((i for i in range(1, len(T)) if T[i] <= T[i - 1]), None)
        if bad:
            R.err(path + "/stops/%d" % bad, "the moment of '%s', %g, does not come after that of '%s', %g" % (names[bad], T[bad], names[bad - 1], T[bad - 1]), "The slider goes forward through the round from its first stop to its last: write the stops in that order.")
            return
    # what is seen to move: the parts, and where none begins a motion, the quantities that follow the clock
    seen = [e for E in rows.values() for e in E] or [{"when": [[p[0], p[1] / most] for p in q["points"]]} for q in Q.values()
            if isinstance(q, dict) and q.get("type") == "table" and q.get("of") == "play" and isinstance(q.get("points"), list) and q["points"] and all(isinstance(p, list) and len(p) == 2 and is_num(p[0]) and is_num(p[1]) for p in q["points"])
            for most in [max(abs(p[1]) for p in q["points"]) or 1]]
    pose = lambda t: [MV.place_of(e, t) for e in seen]
    gone = lambda a, b: sum(abs(x - y) for x, y in zip(pose(a), pose(b)))
    breaks = sorted({q[0] for e in seen for q in e["when"]})
    n, knob = len(T) - 1, []
    for i, (a, b) in enumerate(zip(T, T[1:])):
        M = [a] + [t for t in breaks if a < t < b] + [b]
        far = [gone(x, y) for x, y in zip(M, M[1:])]
        if seen and sum(far) < 0.02:
            R.err(path + "/stops/%d" % (i + 1), "nothing moves between '%s' (%.3g) and '%s' (%.3g)" % (names[i], a, names[i + 1], b), "Give a stop the moment at which the thing stands there: %s." % (", ".join("%.3g" % t for t in breaks[:8]) or "0 to 1"))
            continue
        at = 0.0
        for t, f, dt in zip(M, far, [y - x for x, y in zip(M, M[1:])]):
            knob.append([(i + at) / n, t])
            at += (1 - SHARE) * f / (sum(far) or 1) + (SHARE if seen else 1) * dt / (b - a)
    knob.append([1.0, T[-1]])
    o = pos.get("opens", names[0])
    if isinstance(o, str) and o in names:
        o = names.index(o) / n
    elif not (is_num(o) and 0 <= o <= 1):
        R.err(path + "/opens", "opens is the name of the stop at which the page opens, or a place between the first (0) and the last (1)", "One of: %s." % ", ".join('"%s"' % x for x in names))
    if len(R.errors) > n0:
        return
    knob = [[round(k, 4), round(t, 5)] for k, t in knob]
    there = [[t, k] for k, t in knob]
    # the way back: where on the slider does the thing stand alike?
    K = [i / FINE for i in range(FINE + 1)]
    poses, shows, last = [pose(line(knob, k)) for k in K], [], 1.0
    for t in sorted({i / FINE for i in range(FINE + 1)} | {t for t in breaks if 0 <= t <= 1} | set(T)):
        if T[0] <= t <= T[-1]:
            k, far = line(there, t), 0.0
        else:
            p = pose(t)
            D = [max((abs(x - y) for x, y in zip(p, q)), default=0.0) for q in poses]
            least = min(D)
            k = min((k for k, x in zip(K, D) if x <= least + 0.002), key=lambda k: abs(k - (last if t > T[-1] else 0.0)))
            far = least
        last = k
        shows.append([round(t, 5), round(k, 4), int(far <= ALIKE)])
    mo["position"] = {"name": pos["name"], "stops": [[x, round(i / n, 4)] for i, x in enumerate(names)], "way": knob, "shows": shows, "opens": round(o, 4)}
    Q["play"]["start"] = round(line(knob, o), 5)


def gauges(R, d, rows):
    """a gauge that reads a part (how far it has swung or slid), or says a word for each stop of the position"""
    mo = d.get("motion") or {}
    for i, g in enumerate(mo.get("gauges") or [] if isinstance(mo.get("gauges"), list) else []):
        if not isinstance(g, dict):
            continue
        path = "motion/gauges/%d" % i
        if "words" in g:
            n = len(mo["position"]["stops"]) if isinstance(mo.get("position"), dict) and isinstance(mo["position"].get("stops"), list) else 0
            if not n or set(g) - {"name", "words"} or not isinstance(g["words"], list) or len(g["words"]) != n or not all(isinstance(w, str) and w.strip() for w in g["words"]):
                R.err(path + "/words", "words are for a page with a `position`: one word for each of its stops, in their order", "{\"name\": \"Thigh muscle\", \"words\": [\"short\", \"longer\", \"stretched\"]} beside three stops.")
                g.pop("words")
            g["of"] = "play"
            continue
        E = rows.get(g.get("of")) if isinstance(g.get("of"), str) and g["of"] not in (mo.get("quantities") or {}) else None
        if not E:
            continue
        e = next((e for e in E if "turn" in e), None)
        a, b = g.get("from", 0), g.get("to", abs(e["turn"]) if e else None)
        if not (is_num(a) and is_num(b)) or a == b or min(a, b) < 0 or "unit" in g and not isinstance(g["unit"], str) or not e and "unit" not in g:
            R.err(path, "a gauge of a part says what it reads at rest (`from`, 0) and moved (`to`), 0 or more, and in what `unit`; a swing is read in degrees without them", "{\"name\": \"Bend\", \"of\": \"%s\"}, or {\"name\": \"Key\", \"of\": \"%s\", \"from\": 0, \"to\": 25, \"unit\": \" mm\"}." % (g["of"], g["of"]))
            continue
        k, e, most = "%s-reads" % g["of"], e or E[0], max(a, b)
        T = sorted({0.0, 1.0} | {q[0] for q in e["when"] if 0 <= q[0] <= 1})
        mo["quantities"][k] = {"type": "table", "of": "play", "points": [[t, round((a + (b - a) * MV.place_of(e, t)) / most, 5)] for t in T]}
        for x in ("from", "to"):
            g.pop(x, None)
        g.update(of=k, most=most, unit=g.get("unit", "\u00b0"))
