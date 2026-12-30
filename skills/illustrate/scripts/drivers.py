"""Every moving part has a driver: what turns, lifts or slides is joined, by something the page shows, to what moves it.

What the file says and what this can tell from it:
- Beside a crank (`axes` and `links`): every shaft but the first is turned by a link. Its wheels, its chain or its cam have to be
  drawn, in one plane; the crank has to have a pin where its rod sits; a drive that runs hidden names the case it runs in
  (`behind`), and that case reaches both shafts and has a label or a small name.
- Solids placed by x, y and z: one part begins the motion, and what it drives says so (`meshes`, `belt`, `follows`, `rides` and
  so on). Two parts that each turn on and on by themselves, or one that follows another without touching it, are likely a
  mistake; `source` names what moves such a part when nothing drawn does.
- One main axis and nothing else: a spool has a speed, and no key says what turns it. Nor does a part that goes with a quantity
  or by its own moments say whose hand, spring or flow it is. Of these nothing is said.
- What drives is also seen: each wheel, chain and belt of a drive stands clear by a fair share in one of the plain views, or a
  close-up shows the whole of it. How the page's light falls is not known here, so of its colours only a rough guess is made.
- A lead, a hose or a pipe that leaves a plug, a coil, a motor, a pump or a tank arrives somewhere.
- A page that says electricity drives its machine draws, or at least names, what brings it: a cord, a cable, a battery, a
  generator. Without any of them it is warned.
Python standard library only."""
import math
import pathlib
import re

import language as LA

FOLLOWS = []        # the `follows` of the file in hand as the author wrote them: [(part, the part it follows, path, has a source)]


def shapes(d):
    return [("parts/%d/shapes/%d" % (i, j), p, sh) for i, p in enumerate(d["parts"]) for j, sh in enumerate(p["shapes"])]


def on_spool(d, m, spool):
    """the parts that turn on this shaft, as a reader would name them"""
    L = list(dict.fromkeys(p["id"] for _, p, sh in shapes(d) if m.key_of(sh) == "spool " + spool))
    return " and ".join("'%s'" % k for k in L[:3]) or "the shaft '%s'" % spool


SAYS = re.compile(r"\b(?<!without )(?<!no )(?:electricity|electric (?:motor|coil|heater|current))\b", re.I)
BRINGS = re.compile(r"\b(?:(?:power|mains) lead|(?:cord|cable|wire|wiring|flex|plug|mains|batter(?:y|ies)|cell|accumulator|solar|dynamo|generator|magneto|alternator|charger|terminal)s?)\b", re.I)


def powered(R, d):
    """an electric machine shows what brings its electricity, or says it in words (a warning, never more: words are only words)"""
    if not LA.english():
        return
    texts = [(d.get("meta") or {}).get(k) for k in ("intro", "opening")] + [q.get("text") for q in d.get("labels") or []] + [q.get("caption") for q in d.get("steps") or []]
    names = [q.get("name") for q in d.get("names") or []] + [x.get(k) for p in d.get("parts") or [] for x in [p] + (p.get("shapes") or []) for k in ("id", "name")]
    said = next((t for t in texts if isinstance(t, str) and SAYS.search(t)), None)
    if said and not any(BRINGS.search(re.sub(r"(?<=[a-z])(?=[A-Z])|[-_]", " ", t)) for t in texts + names if isinstance(t, str)):
        R.warn("parts", "the page says \"%s\", and nothing on it brings the electricity" % said,
               "Draw what the real thing has: a power cord out of the case (a shape {\"type\": \"tube\", \"name\": \"cord\", ..., \"material\": \"rubber\"}), or its battery. If it lies out of the picture, say so in a label.")


def told(d, pid):
    """does the page name this part?"""
    return any(isinstance(q, dict) and q.get("part") == pid for k in ("labels", "names") for q in d.get(k) or [])


# ---------------- beside a crank: what the file says ----------------
def drawn(R, d, m):
    """is each link that moves something there to be seen?"""
    S = shapes(d)
    for k, x in m.links.items():
        p, mine = "links/" + k, [(q, sh) for q, _, sh in S if sh.get("link") == k]
        if x["type"] in ("gears", "chain"):
            ends = {"from": x["from"], "to": x["to"]} if x["type"] == "gears" else {w: w for w in [x["from"]] + x["to"]}
            have = {e: (q, sh) for q, sh in mine if sh["type"] == "gear" for e in [sh["end"]]}
            moved = [w for w in (x["to"] if x["type"] == "chain" else [x["to"]])]
            who = " and ".join(on_spool(d, m, w) for w in moved)
            if x["type"] == "chain" and not any(sh["type"] == "chain" for _, sh in mine):
                R.err(p, "%s would turn with nothing to turn it: the chain of '%s' is not drawn" % (who, k), "Draw it: a shape {\"type\": \"chain\", \"link\": \"%s\", \"s\": ..., \"width\": ..., \"material\": \"shaft-light\"}, in one plane with its wheels." % k)
                continue
            if x.get("behind"):
                if have:
                    R.err(p + "/behind", "the wheels of '%s' are said to be hidden in '%s', and one is drawn" % (k, x["behind"]), "Draw both and leave `behind` out, or draw neither.")
                hidden(R, d, m, k, x, p)
                continue
            lost = [e for e in ends if e not in have]
            if lost:
                R.err(p, "%s would turn with nothing to turn it: of the %s '%s' no wheel is drawn on '%s'" % (who, "gears" if x["type"] == "gears" else "chain", k, "' and '".join(ends[e] for e in lost)),
                      "Draw %s: a shape {\"type\": \"gear\", \"link\": \"%s\", \"end\": \"%s\", ...} in the part that turns there.%s" % ("it" if len(lost) == 1 else "them", k, lost[0], " If they run in a closed case, name its part in the link: \"behind\": \"gear-case\"." if x["type"] == "gears" and not have else ""))
            elif x["type"] == "gears":
                (_, a), (q, b) = have["from"], have["to"]
                at = m.pose("spool " + x["from"])
                inv = [sum(at[0][i][1] * (P[i] - at[1][i]) for i in range(3)) for P in (point(m, x["from"], a["s"]), point(m, x["to"], b["s"]))]
                off = abs(inv[0] - inv[1])
                if off >= (a["thickness"] + b["thickness"]) / 2:
                    R.err(q + "/s", "the two wheels of '%s' lie beside each other, %.2f apart along their shafts, so neither can turn the other" % (k, off), "Give both the same place along their shafts.")
        elif x["type"] == "timing":
            hidden(R, d, m, k, x, p)
        elif x["type"] == "follower":
            rides = next((pt["id"] for _, pt, sh in S if sh.get("rides") == k), None)
            cam = next((sh for _, sh in mine if sh["type"] == "cam"), None)
            if rides and not cam:
                R.err(p, "'%s' would move with nothing to move it: the %s of '%s' is not drawn" % (rides, "eccentric's disc" if "rod" in x else "cam", k), "Draw it on its shaft: a shape {\"type\": \"cam\", \"link\": \"%s\", \"s\": 0, \"thickness\": ..., ...}." % k)


def point(m, spool, s):
    """the middle of a shaft at its own s, in the machine's frame"""
    M, t = m.frames[m.spools[spool]["axis"]]
    return tuple(t[i] + M[i][1] * s for i in range(3))


def hidden(R, d, m, k, x, p):
    """a drive that is not shown is said to be there: the reader is told which case hides it"""
    if not told(d, x["behind"]):
        R.err(p + "/behind", "%s would turn, and the page does not say by what: the drive '%s' runs hidden in '%s', which has neither a label nor a small name" % (on_spool(d, m, x["to"]), k, x["behind"]),
              "Best draw it, a link of type `chain` with its wheels or `gears`, where the cut shows it. If it is hidden in the real thing too, give '%s' a label that says what runs in it." % x["behind"])


# ---------------- beside a crank: what the drawing shows ----------------
def reach(a, b, gap):
    """do two solids come this near to one another?"""
    if any(a.lo[k] > b.hi[k] + gap or b.lo[k] > a.hi[k] + gap for k in range(3)):
        return False
    return any(n.dist(q) <= gap for n, o in ((a, b), (b, a)) for q in o.pts[:: max(1, len(o.pts) // 1500)])


def joined(R, d, m, nodes, size, gap):
    """d as it was written; nodes: every solid as the page opens"""
    for k, x in m.links.items():
        if x["type"] == "slider":
            rod = [n for n in nodes if n.key == k + ".rod"]
            along = [q[1] for n in rod for q in n.raw]
            if along and not any(n.key == "spool " + x["crank"] and n.own((0.0, min(along) + (max(along) - min(along)) * i / 8, x["throw"])) <= 0 for n in nodes for i in range(9)):
                part = next((n.pid for n in rod), k)
                R.err("links/" + k, "the crank has no pin where the rod '%s' sits on it: neither would move the other" % part, "Draw it on the crank's spool: {\"type\": \"cylinder\", \"at\": [%g, 0, 0], ...}, long enough to reach through the rod." % x["throw"])
    for k, x in (d.get("links") or {}).items():
        if not x.get("behind"):
            continue
        case = [n for n in nodes if n.pid == x["behind"]]
        for w in (x["from"], x["to"]):
            if not any(reach(a, b, gap) for a in case for b in nodes if b.key == "spool " + w):
                R.err("links/%s/behind" % k, "the drive '%s' is said to run in '%s', which does not reach what turns on '%s'" % (k, x["behind"], w), "Let the case reach both shafts, or lead the shaft into it.")


# ---------------- a liquid that is stirred ----------------
def stirred(d, sh):
    """the way a liquid is carried round, 1 toward growing phi or -1: with the part that reaches furthest into it and turns"""
    import mech as MX
    import outline as OL
    F, M, best = OL.Frame(d), MX.Mech(d) if d.get("axes") else None, (0, 1)
    top = sh["level"] if not isinstance(sh["level"], dict) else max(sh["level"]["from"], sh["level"]["to"])
    for p in d["parts"]:
        own = [(e.get("turns") or e["turn"]) * e["line"][1][1] for e in (p.get("move") or {}).get("each") or [] if e.get("line") and (e.get("turns") or e.get("turn")) and abs(e["line"][1][1]) > 0.9]
        for q in p["shapes"]:
            key = M.key_of(q) if M else None
            s = key[6:] if key and key.startswith("spool ") else q.get("spool")
            way = M.rate[s] if M and s in M.rate else d["spools"][s].get("dir", 1) if s in (d.get("spools") or {}) else own[0] if own else 0
            if q is sh or not way:
                continue
            pts = OL.sample_parts(dict(d, parts=[dict(p, shapes=[q])]), 0.5, 12, solid=True)
            n = sum(1 for x in pts if sh["from"] <= x[1] <= top and math.hypot(x[0], x[2]) < F.radius({"wall": sh["wall"]}, x[1]))
            best = max(best, (n, 1 if way > 0 else -1), key=lambda v: v[0])
    if best[0]:
        return best[1]
    dirs = {v.get("dir", 1) for v in (d.get("spools") or {}).values()}
    return -1 if dirs == {-1} else 1


def whirls(d, asked):
    """a liquid whose stirrer turns toward falling phi: the page swirls it that way, and the marks of its whirl in a close-up are
    turned round too. asked: the steps as the author wrote them, whose own marks stay"""
    for p in d["parts"]:
        for sh in p["shapes"]:
            mv = sh.get("motion") or "still"
            if sh.get("type") != "contents" or not {"vortex", "circulate"} & set([mv] if isinstance(mv, str) else mv) or stirred(d, sh) > 0:
                continue
            sh["way"] = -1
            for i, s in enumerate(d.get("steps") or []):
                L, own = s.get("lens") or {}, (asked[i].get("lens") if i < len(asked) and isinstance(asked[i], dict) else None) or {}
                for m in [] if own.get("marks") or "eye" not in L else L.get("marks") or []:
                    if m.get("type") == "flow" and m.get("kind") == "liquid" and m.get("rate") == sh.get("by") and len(m["points"]) == 3:
                        m["points"] = [[r, y, round(2 * L["eye"][2] - a, 1)] for r, y, a in m["points"]]


# ---------------- solids placed by x, y and z ----------------
def begun(R, d, way):
    """before the motions are worked out: the parts that begin a motion which goes on and on, and what follows what"""
    FOLLOWS.clear()
    MESHED.clear()
    P = [(i, p, m, "parts/%d/move%s" % (i, "/%d" % j if isinstance(p["move"], list) else "")) for i, p in enumerate(d.get("parts") or []) if isinstance(p, dict) and isinstance(p.get("move"), (dict, list))
         for j, m in enumerate(p["move"] if isinstance(p["move"], list) else [p["move"]]) if isinstance(m, dict)]
    roots = []
    for i, p, m, path in P:
        src = m.get("source")
        if "source" in m and not (isinstance(src, str) and 1 <= len(src.split()) <= 6):
            R.err(path + "/source", "source says in one to six words what moves the part when nothing that is drawn does", "For example \"a second motor\", \"the wind\", \"a finger\".")
        if isinstance(m.get("follows"), str):
            FOLLOWS.append((p.get("id"), m["follows"], path, "source" in m or "slide" in m))
        if isinstance(p.get("id"), str):
            MESHED.extend((p["id"], on, path + "/meshes") for on in (m["meshes"] if isinstance(m.get("meshes"), list) else [m.get("meshes")]) if isinstance(on, str))
        h = m.get("hinge")
        if m.get("turns") and isinstance(h, dict) and isinstance(h.get("at"), list) and len(h["at"]) == 3 and all(isinstance(v, (int, float)) for v in h["at"]):
            w = way(h.get("toward", "front"))
            if w and not any(r[2] == m["turns"] and same_line(r[1], (h["at"], w)) for r in roots):
                roots.append((p.get("id"), (h["at"], w), m["turns"], path, "source" in m))
    free = [r for r in roots if not r[4]]
    if len(free) > 1:
        a, b = free[0], free[1]
        R.warn(b[3], "'%s' and '%s' each turn by themselves, and nothing joins one to the other" % (a[0], b[0]),
               "If one turns the other, say how: {\"meshes\": \"%s\"}, a `belt` round a wheel of each, or {\"follows\": \"%s\", \"ratio\": ...}. If '%s' has a source of its own, name it: \"source\": \"a second motor\"." % (a[0], a[0], b[0]))


def same_line(a, b):
    (p, u), (q, v) = a, b
    if abs(sum(x * y for x, y in zip(u, v))) < 0.999:
        return False
    d = [y - x for x, y in zip(p, q)]
    t = sum(x * y for x, y in zip(d, u))
    return math.sqrt(max(0.0, sum(x * x for x in d) - t * t)) < 1e-3


def touching(R, d, nodes, gap):
    """a part that follows another round a shaft of its own: do the two touch, or does a belt or a cord touch both?"""
    by, line = {}, {}
    for n in nodes:
        by.setdefault(n.pid, []).append(n)
    for p in d["parts"]:
        L = [e["line"] for e in (p.get("move") or {}).get("each", [p.get("move") or {}]) if e.get("line")]
        if L:
            line[p["id"]] = L[-1]
    ties = [n for n in nodes if n.sh.get("form") in ("belt", "chain", "tube", "spring")]
    for pid, on, path, known in FOLLOWS:
        if known or pid not in line or on not in line or same_line(line[pid], line[on]):
            continue
        A, B = by.get(pid, []), by.get(on, [])
        near = lambda X, Y: any(reach(a, b, gap) for a in X for b in Y)
        if A and B and not near(A, B) and not any(near([t], A) and near([t], B) for t in ties):
            R.warn(path + "/follows", "'%s' follows '%s' round a shaft of its own, and the two do not touch: the reader sees it turn with nothing to turn it" % (pid, on),
                   "Draw what joins them: a wheel of each whose teeth meet (`meshes`), a `belt`, a cord. If it is hidden in the real thing too, name it, \"source\": \"hidden gears\", and say so in its label.")


# ---------------- a drive that is drawn: does the reader see it? ----------------
TOOTHED = ("gear", "crown", "ring", "bevel", "worm", "rack")
MESHED = []         # the `meshes` of the file in hand as the author wrote them: [(part, the part it meshes with, path)]
DIM = 0.25          # what is left of a surface's own light deep inside an open case, beside what its role always keeps (`off`)
ALIKE, HALF_LIT = 0.12, 0.6         # two pieces as near to one another in lightness do not part by themselves: then more of the drive has to lie open


def trains(d, out):
    """the drives of a page as its shapes: [(where it is written, what it is called, [shape, ...])]. A chain or a pair of gears beside
    a crank, before their links are laid out (d as written, out the same shapes in the same places)"""
    got = {}
    for p, q in zip(d["parts"], out["parts"]):
        for sh, x in zip(p["shapes"], q["shapes"]):
            if sh["type"] in ("chain", "gear") and sh.get("link"):
                got.setdefault(sh["link"], []).append(x)
    return [("links/" + k, "chain" if any(sh.get("runs") for sh in L) else "pair of gears", L) for k, L in got.items() if len(L) > 1]


def pairs(nodes):
    """the same for solids: of two parts that mesh, the two toothed pieces that lie nearest to one another; every belt and chain"""
    out, near = [], lambda a, b: min(a.dist(q) for q in b.pts[:: max(1, len(b.pts) // 200)])
    for a, b, path in MESHED:
        A, B = ([n for n in nodes if n.pid == k and n.sh.get("form") in TOOTHED] for k in (a, b))
        if A and B:
            x, y = min(((x, y) for x in A for y in B), key=lambda t: near(*t))
            out.append((path, "pair of gears", [x.sh, y.sh]))
    for n in nodes:
        if n.sh.get("form") in ("belt", "chain") and not any(L[0] is n.sh for _, _, L in out):
            out.append(("parts", n.sh["form"], [n.sh]))
    return out


def dimmed(d, pid, sh):
    """about how light a piece looks deep inside an open case, 0 to 1: by its role's colour, or its system's"""
    global _LOOK
    if _LOOK is None:
        js = (pathlib.Path(__file__).resolve().parent.parent / "assets" / "runtime" / "player-1.js").read_text(encoding="utf-8")
        rgb = lambda c: tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
        roles = {k: (rgb(c), float(v), float(o)) for k, c, v, o in re.findall(r"'([a-z-]+)':\{c:'#([0-9a-f]{6})', val:([\d.]+), off:([\d.]+)", js)}
        table = re.search(r"\bsystem:\{([^}]*)\}", js)
        _LOOK = roles, {k: rgb(c) for k, c in re.findall(r"(\w+):'#([0-9a-f]{6})'", table.group(1) if table else "")}
    m = sh.get("material") or (sh.get("materials") or [None])[0]
    m = ((d.get("materials") or {}).get(m) or {}).get("role", m) if isinstance(m, str) else None
    c, val, off = _LOOK[0].get(m, ((0.9, 0.9, 0.9), 0.9, 0.0))
    own = next((s.get("color") for s in d.get("systems") or [] if pid in s["parts"]), None)
    if own in _LOOK[1]:
        c, val, off = _LOOK[1][own], max(val, 0.92), max(off, 0.1)
    return (off + DIM * val) * (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2])


_LOOK = None


def shown(R, d, sight, cam, drives):
    """how much of every wheel, chain and belt of a drive stands clear on the opening page and in each step, how well it stands out
    from what lies behind it, and whether a close-up shows the whole of it. A warning when no view shows a fair share: as much as a
    close-up has to show of what it is about, and more where it lies before something of its own darkness"""
    import copy
    import lens as LN
    import mech as MX
    import moves as MV
    import outline as OL
    import solids as SO
    least, layers = LN.GATE["unob_min"], SO.cuts_of(d)
    kept = dict(d["_move"].v) if d.get("_move") else None
    called = lambda sh: "'%s'" % re.sub(r"-far$", "", sh.get("name") or "it")
    for path, kind, L in drives:
        ids, names = {id(sh) for sh in L}, {sh.get("name") for sh in L}
        eye = copy.copy(sight)          # the pieces of one drive do not hide each other: a chain lies on its wheels
        eye.nodes = [n for n in sight.nodes if id(n.sh) not in ids]
        eye.__dict__.pop("_plane", None)
        best, done, home = None, set(), {}
        for n in sight.nodes:
            if id(n.sh) in ids:
                go = n.sh.get("_move")
                home.setdefault(id(n.sh), []).extend((n, go, q[:3]) for q in n.pts[:: max(1, len(n.pts) // 150)])
        for name, daz, del_, pan, step, own in OL.views(d):
            if "turned" in name:
                continue
            cuts = dict(layers, **((step.get("cut") or {}) if own else {}))
            key = (daz, del_, pan, str(cuts), MX.ref(d, step) if own else None)
            if key in done:
                continue
            done.add(key)
            MX.use(d, MX.ref(d, step) if own else None)
            MV.use(d, (MV.stands(d, step if own else None) or [None])[0])
            view, seen, before, behind = OL.Camera(cam.center, cam.dist, daz, del_, pan, cam.off), [], {}, {}
            back = view.z if view.up else (-view.z[1], view.z[0], view.z[2])
            for sh in L:
                P = [(n, tuple(MV.at(go[0].pose(go[1]), q)) if go else q) for n, go, q in home.get(id(sh), ())]
                free = 0
                for i, (n, q) in enumerate(P):
                    w = cuts.get(n.layer or n.clip or n.gone or "")
                    if w and SO.taken(q, w):
                        continue
                    if not eye.sees(q, None, view, cuts):
                        k = (eye.before.sh.get("name") or eye.before.pid, eye.before.pid)
                        before[k] = before.get(k, 0) + 1
                        continue
                    free += 1
                    if i % 3 == 0:
                        g = ground(eye, q, back, cuts)
                        behind[g and id(g)] = (behind.get(g and id(g), (0,))[0] + 1, g)
                seen.append((free / max(1, len(P)), sh))
            n = sum(v[0] for v in behind.values()) or 1
            mine = dimmed(d, next((x.pid for x in sight.nodes if x.sh is L[0]), None), L[0])
            alike = [(k, g) for k, g in behind.values() if g and abs(mine - dimmed(d, g.pid, g.sh)) < ALIKE]
            dull = max(alike, key=lambda t: t[0])[1] if sum(k for k, _ in alike) > 0.5 * n else None
            low = min(s for s, _ in seen) - (HALF_LIT - least if dull else 0)
            if best is None or low > best[0]:
                best = low, seen, before, dull
            if low >= least:
                break
        MX.use(d, None)
        MV.use(d, kept)
        if not best or best[0] >= least:
            continue
        close = False
        for s in d["steps"]:
            Z = s.get("lens")
            if isinstance(Z, dict) and names <= {x.get("use") for x in Z.get("show") or []}:
                m = LN.measure_view(d, Z, names)
                close = close or m["share"] >= LN.GATE["share_min"] and m["crop"] <= 0.5 and all(
                    LN.measure_view(d, dict(Z, show=[x for x in Z["show"] if x["use"] == k or x["use"] not in names]), {k})["unob"] >= least for k in names)
        if close:
            continue
        _, seen, before, dull = best
        poor = sorted([(s, sh) for s, sh in seen if s < (HALF_LIT if dull else least)], key=lambda t: t[0])[:2]
        most = sorted(before, key=lambda k: -before[k])[:2]
        R.warn(path, "a reader hardly sees this %s at work: at best %s, on the opening page as in every step%s, and no close-up shows the whole drive%s" % (
            kind, " and ".join("%d%% of %s" % (round(100 * s), called(sh)) for s, sh in poor) + (" stands clear" if len(poor) == 1 else " stand clear"),
            " (before it: %s)" % " and ".join("'%s'%s" % (a, " of part '%s'" % b if a != b else "") for a, b in most) if most else "",
            "; what does show lies before %s, hardly lighter or darker than itself" % called(dull.sh) if dull else ""),
            "Give it a step with a close-up of all its pieces: \"look\": [%s]. Or open what stands before it, or bring the drive nearer to the reader.%s" % (
                ", ".join('"%s"' % re.sub(r"-far$", "", sh["name"]) for sh in L if sh.get("name")), " A pale wall behind it (\"material\": \"enamel\") makes it stand out." if dull else ""))


def ground(eye, p, back, cuts):
    """the solid a reader sees behind this point, or None for bare paper"""
    import solids as SO
    for i in range(1, 60):
        x = tuple(p[k] - back[k] * 0.012 * eye.L * i for k in range(3))
        for n in eye.nodes:
            if all(n.lo[k] <= x[k] <= n.hi[k] for k in range(3)) and n.dist(x) <= 0.004 * eye.L:
                w = cuts.get(n.layer or n.clip or n.gone or "")
                if not (w and SO.taken(x, w)):
                    return n
    return None


# ---------------- a lead, a hose or a pipe that goes nowhere ----------------
GIVES = re.compile(r"\b(?:(?:spark|glow) plug|coil|magneto|motor|dynamo|generator|battery|pump|tank|carburett?or)s?\b", re.I)
HOLDS = re.compile(r"\b(?:(?:spark|glow) plug|ignition coil|magneto|tank|carburett?or)s?\b", re.I)       # nothing that comes from these ends in the open air
WALL = re.compile(r"\b(?:cover|case|casing|housing|shell|lid|hood|cowl|wall|skin|hull)s?\b", re.I)
LIVING = ("muscle", "tendon", "bone", "cartilage", "fat", "skin", "membrane", "tissue", "tissue-dark", "tissue-white", "pulp", "gland", "nerve", "artery", "vein", "lining-blue", "lining-red", "cords", "leaflet", "iris", "jelly", "clear-tissue")


def leads(R, d, nodes, size, gap):
    """a tube with one end on what gives or takes current or a fluid (a plug, a coil, a motor, a pump, a tank): the other end sits on
    something too, comes out into the open, or lets out what flows through it. nodes: every solid as the page opens"""
    import free as FR
    import outline as OL
    F, names = OL.Frame(d), {p["id"]: p.get("name") or "" for p in d["parts"]}
    say = lambda *t: re.sub(r"(?<=[a-z])(?=[A-Z])|[-_\d]", " ", " ".join(x or "" for x in t))
    of = lambda n: say(n.pid, names.get(n.pid), n.sh.get("name"))
    ways = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)]
    for a in nodes:
        sh, role = a.sh, ((d.get("materials") or {}).get(a.sh.get("material")) or {}).get("role", a.sh.get("material"))
        if not (sh["type"] == "tube" or sh.get("form") == "tube") or role in LIVING or sh.get("loose") or sh.get("tied") or sh.get("about") or sh.get("rides") or sh.get("_mech"):
            continue
        P = [FR.placed(sh["places"][0], q[:3]) for q in (sh["pieces"][0].get("path") or [])] if sh.get("form") == "tube" else [OL.loc(*F.point(q)) for q in sh["path"]] if isinstance(sh["path"], list) else []
        wide = max(sh["radius"]) if isinstance(sh.get("radius"), list) and all(isinstance(r, (int, float)) for r in sh["radius"]) else sh["radius"] if isinstance(sh.get("radius"), (int, float)) else sh["pieces"][0].get("r", 0) if sh.get("form") == "tube" else 0
        if len(P) < 2 or not isinstance(wide, (int, float)) or sum(math.dist(p, q) for p, q in zip(P, P[1:])) < 6 * wide:
            continue
        others = [n for n in nodes if n.sh is not sh]
        on = [[n for n in others if all(n.lo[k] - gap <= e[k] <= n.hi[k] + gap for k in range(3)) and n.dist(e) <= max(gap, wide)] for e in (P[0], P[-1])]
        for end, e, here, there in ((0, P[0], on[0], on[1]), (len(P) - 1, P[-1], on[1], on[0])):
            home = next((n for n in there if GIVES.search(of(n))), None)
            if not home or any(not WALL.search(of(n)) or GIVES.search(of(n)) for n in here):
                continue
            if carries(d, F, e, 0.04 * size + wide) or not here and any(n.pid == home.pid and n.dist(e) < 0.02 * size + wide for n in others):
                continue        # (something comes out of it here; or it is a piece of that very thing, bent back to it)
            shut = sum(1 for v in ways if meets(others, e, v, size)) / len(ways)
            if shut < 0.75 and (here or sh.get("bore") or not HOLDS.search(of(home))):
                continue        # (a cord that leaves the machine, the mouth of a pipe)
            where = "ends %s" % ("at the wall '%s'%s, and nothing is there to take it" % (here[0].sh.get("name") or here[0].pid, " inside the closed case" if shut >= 0.75 else "") if here else "in mid-air%s" % (" inside the case" if shut >= 0.75 else ""))
            i, p = next((i, p) for i, p in enumerate(d["parts"]) if p["id"] == a.pid)
            j = next((j for j, x in enumerate(p["shapes"]) if x is sh), 0)
            R.warn("parts/%d/shapes/%d/path%s" % (i, j, "/%d" % end if sh["type"] == "tube" else ""), "%s leaves '%s', and its other end (the %s point of its path) %s" % (
                "'%s'" % sh["name"] if sh.get("name") else "this tube of part '%s'" % a.pid, home.sh.get("name") or home.pid, "last" if end else "first", where),
                "Lead it on to what it joins in the real thing (a coil, a terminal, a tank, a nozzle) and draw that" + (", or bring the end out of the machine where the reader sees it leave." if not HOLDS.search(of(home)) else "."))


def carries(d, F, e, near):
    """does a flow come out here, or does this place lie in a liquid?"""
    import outline as OL
    for f in d.get("flows") or []:
        P = [OL.loc(*F.point(q)) for q in f.get("path") or []]
        if any(math.dist(e, tuple(a[k] + (b[k] - a[k]) * i / 8 for k in range(3))) < near for a, b in zip(P, P[1:]) for i in range(9)):
            return True
    for p in d["parts"]:
        for sh in p["shapes"]:
            if sh["type"] == "contents" and sh["from"] <= e[1] and math.hypot(e[0], e[2]) <= F.radius({"wall": sh["wall"]}, e[1]):
                return True
    return False


def meets(nodes, e, v, size):
    """does a line from here, this way, come upon a solid?"""
    n = math.sqrt(sum(c * c for c in v))
    v, t = tuple(c / n for c in v), 0.0
    while t < 1.5 * size:
        x = tuple(e[k] + v[k] * t for k in range(3))
        far = min((max(max(q.lo[k] - x[k], x[k] - q.hi[k], 0.0) for k in range(3)) or q.dist(x)) for q in nodes)
        if far <= 0.003 * size and any(q.dist(x) <= 0.003 * size for q in nodes if all(q.lo[k] - 0.01 * size <= x[k] <= q.hi[k] + 0.01 * size for k in range(3))):
            return True
        t += max(0.8 * far, 0.004 * size)
    return False
