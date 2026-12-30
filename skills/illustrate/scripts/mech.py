"""Machines with more than one axis: a crank that drives a piston through a rod, cams that push valves, a pair of gears, a chain.

`axes` are further axes beside the machine's own; a shape stands `about` one of them, turns with a `spool` on it, or
`rides` a link's moving end. `links` say how one thing moves another, `cycle` names the crank everything is timed by.
Every motion follows from the crank's angle alone, in degrees: 0 is top dead centre at the start of the cycle.
The page moves the same way (assets/runtime/mech.js, step for step: keep the two alike).

A pose is (M, t): a point p of the body lies at M p + t in the machine's own frame. Python standard library only."""
import bisect
import math
import re

import gearing as GE
import language as LA
import moves as MV
import solids
import steam as ST

UNIT = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
STILL = (UNIT, (0.0, 0.0, 0.0))
FRAMED = ("revolve", "lathe", "plate", "box", "cylinder", "cone", "sphere", "ring", "tube", "coil", "array", "toothed", "gear", "cam", "roller", "charge", "spark", "chain")
ROWS = ("blades", "knife")      # laid out about the main axis: they turn with a spool whose axis is that one
LINKS = {"slider": ({"type", "crank", "throw", "rod", "bore"}, {"type", "crank", "throw", "rod", "bore"}),
         "gears": ({"type", "from", "to", "teeth", "module", "behind"}, {"type", "from", "to", "teeth", "module"}),
         "chain": ({"type", "from", "to", "teeth", "module"}, {"type", "from", "to", "teeth", "module"}),
         "timing": ({"type", "from", "to", "ratio", "dir", "behind"}, {"type", "from", "to", "ratio", "behind"}),
         "follower": ({"type", "cam", "axis", "opens", "closes", "lift", "base", "roller", "job", "pushes", "rod", "highest", "slide"}, {"type", "cam", "axis", "lift", "base"})}
NOT_YET = {"bevel": "bevel gears", "worm": "worm gears", "rack": "racks", "escapement": "clockwork escapements", "ratchet": "ratchets",
           "geneva": "stepping (Geneva) wheels", "planetary": "planetary gears", "rocker": "rocker arms", "pushrod": "pushrods", "scotch": "scotch yokes", "clutch": "clutches",
           "differential": "differentials", "linkage": "free linkages", "lever": "levers", "screw": "lead screws"}
CAN = "What can be linked today: one crank with one piston (slider), cams or an eccentric with their valves (follower), pairs of plain gears on parallel shafts (gears), a chain or a toothed belt round two or more wheels (chain), and a drive hidden behind a cover (timing)."
# subjects that would have to be faked today, by the thing the title names (its last words, before "of", "in", "for"...)
NUM = r"(?:two|three|four|five|six|eight|ten|twelve|sixteen|multi|[2-9]|1[0-9])"
SUBJECTS = [
    (r"(?:v[ -]?(?:2|4|6|8|10|12|16)|w[ -]?(?:12|16)|(?:straight|inline|flat)[ -](?:twin|%s)|(?:%s|twin)[ -]cylinder|boxer|radial|parallel[ -]twin)(?: (?!rocket|jet)[a-z-]+){0,2} engine" % (NUM, NUM),
     "engines with several cylinders are", "Draw one cylinder and call the page by it (a petrol engine), saying in the intro that bigger engines have more."),
    (r"(?:wankel|rotary)(?: [a-z-]+)? engine", "engines whose rotor swings round an eccentric shaft are", "Offer the petrol engine with one cylinder instead."),
    (r"conveyor(?: belt)?|belt drive|drive belt|fan belt|timing belt|timing chain|chain drive|chain hoist|escalator|treadmill|belt sander|chain ?saw|moving walkway", "belts and chains are", "Offer the motor or the engine that drives it."),
    (r"(?:bevel|worm|planetary) gears?|differential|(?<!reduction )gear ?box|transmission|egg beater", "bevel, worm, planetary and shifting gears are", "Only pairs of plain gears on parallel shafts can be drawn. Offer the engine or the motor instead."),
    (r"(?:[a-z0-9-]+ ){0,3}(?:angle grinder|(?:right[ -]angle|angle) (?:drill|driver|wrench|impact driver|polisher))", "tools that turn their shaft round a corner by a pair of bevel gears are",
     "Offer a drill, which is built alike (a motor in a hand-held case, one pair of plain gears, a turning tool), or the electric motor inside it."),
    (r"(?:[a-z0-9-]+ ){0,2}(?:stand mixer|planetary mixer)", "mixers whose beater travels round the bowl while it turns (planetary gears) are", "Offer a hand mixer with its two beaters, or a blender."),
    (r"(?:[a-z0-9-]+ ){0,2}(?:garage door opener|worm drive|gear motor|geared motor)", "machines that work by a worm gear are", "Offer the electric motor that drives it."),
    (r"(?:[a-z-]+ )?(?:clock|watch)|wristwatch|stopwatch|metronome|music box|escapement|clockwork(?: [a-z-]+)?|kitchen timer", "clockwork (escapements, pendulums, balance wheels) is", "Offer a subject from SKILL.md, What it can draw."),
    (r"(?:[a-z-]+ ){0,2}(?:car|automobile|lorry|truck|van|bus|tractor|motor ?bike|motorcycle|moped|scooter|bicycle|bike|train|locomotive|tram|digger|excavator|bulldozer|forklift|aeroplane|airplane|aircraft|plane|airliner|helicopter)",
     "the bodies of cars and other vehicles are", "Offer the machine inside it: its engine, a fan, a pump."),
    (r"(?:[a-z0-9-]+ ){0,3}(?<!air )(?<!canal )(?:lock|padlock|sewing machine|knitting machine|typewriter)", "machines that work by levers and linkages (locks, sewing machines, typewriters) are", "Offer an electric motor, or another subject from SKILL.md, What it can draw."),
    (r"(?:(?:human|whole|female|male) )*(?:body|person|people|man|woman|child|baby|skeleton|face|hand|foot|head)|dog|cat|horse|cow|bird|fish|whale|shark|elephant|insect|bee|ant|spider|snake|dinosaur|animal|octopus",
     "whole people, animals and figures are", "Offer one organ of it, cut open: an eye, a heart, a tooth, a knee joint."),
    (r"(?:[a-z0-9-]+ ){0,3}(?:printer|washing machine|dishwasher)", "printers, washing machines and dishwashers are", "Offer the pump or the motor inside it."),
]
PARTS = [(r"\b(?:drive|timing|fan|cam|conveyor|v)[ -]?(?:belt|chain)s?\b", "belts and chains are", "Beside a crank a `chain` link draws one, with a shape `chain` in this part. Else leave it out."),
         (r"\b(?:bevel|worm|planetary|sun|planet) (?:gear|wheel)s?\b", "bevel, worm and planetary gears are", "Only pairs of plain gears on parallel shafts can be drawn."),
         (r"\b(?:escapement|escape wheel|balance wheel|pendulum|anchor fork)\b", "clockwork is", "Leave it out and choose another subject.")]
WITH_PISTON = r"(?:(?:petrol|gasoline|gas|diesel|four-stroke|two-stroke|internal combustion|combustion|motorbike|motorcycle|car|lawn ?mower|piston|steam|single-cylinder|one-cylinder)(?: [a-z-]+)?) engine"


def cycle_of(d):
    """how many degrees the crank turns before everything repeats; 0 for a machine without one"""
    c = d.get("cycle")
    return 0 if not isinstance(c, dict) or not d.get("axes") else 720 if c.get("kind") == "four-stroke" else 360


def heads(title):
    """what a title names: its words before any 'of', 'in', 'for'... ("The cooling fan of a car" names a fan)"""
    t = re.sub(r"\s+", " ", re.sub(r"\(.*?\)|[^a-z0-9 -]", " ", str(title).lower())).strip()
    t = re.sub(r" (?:works?|is (?:made|built)|moves|turns|spins|flies|runs)$", "", re.sub(r"^(?:how (?:does |do )?|inside )(?:(?:an?|the|your) )?", "", t)) if re.match(r"(?:how|inside) ", t) else t
    t = re.split(r" (?:of|in|for|from|on|inside|behind|under|with) ", t)[0]
    return re.sub(r"^(?:an?|the) ", "", t).removesuffix(" works").strip()


def tells(title):
    """of a title that is a sentence about something and not its name, the words that may name a thing (none in "How We Hear"); None for
    a title that names one ("How a kettle works", "The kettle")"""
    t = " ".join(re.sub(r"[^a-z0-9' -]", " ", str(title).lower()).split())
    m = re.match(r"(?:how|why|what|when|where)\b(?: (?:does|do|is|are|makes?|happens))? ?(.*)", t)
    if not m or re.search(r" (?:works?|is (?:made|built)|moves|turns|spins|flies|runs)$", t) or len(m.group(1).split()) < 2:
        return None
    if re.match(r"(?:an?|the|your) \S+$", m.group(1)):
        return None
    if re.search(r"\b(?:we|you|i|it|they|people|things|us)\b", m.group(1)):
        return []
    return [w for w in m.group(1).split() if len(w) > 3 and w not in ("your", "from", "with", "into", "makes", "make", "that", "this")]


PEOPLE = "whole people, animals and figures are"


def hard(title):
    """a thing that cannot be described round one axis and by the links here: (what it works by, is it a person or an animal?), or None"""
    head, many = heads(title), re.search(r"\b%s[ -]cylinders?\b" % NUM, str(title).lower())
    for pat, what, fix in SUBJECTS:
        if re.fullmatch(r"(?:%s)s?" % pat, head) or pat is SUBJECTS[0][0] and many:
            return what, what == PEOPLE
    return None


def scope(R, d):
    """refuse, in plain words, what would have to be faked. A file whose solids are placed freely can show nearly all of it: there only
    people and animals are refused"""
    if d.get("space"):
        got = hard(LA.thing(d)) if isinstance(d.get("meta"), dict) else None
        if got and got[1]:
            R.err("meta/title", "%s: %s not drawn" % (str(d["meta"]["title"]).lower(), PEOPLE), "Tell the user so in one sentence. Offer one organ of it, cut open: an eye, a heart, a tooth, a knee joint.")
        return
    meta = d.get("meta") if isinstance(d.get("meta"), dict) else {}
    title, head = LA.thing(d).lower(), heads(LA.thing(d))
    many = re.search(r"\b%s[ -]cylinders?\b" % NUM, title)
    for pat, what, fix in SUBJECTS:
        if re.fullmatch(r"(?:%s)s?" % pat, head) or pat is SUBJECTS[0][0] and many:
            return R.err("meta/title", "%s: %s not supported yet" % (title, what) + ("" if what == PEOPLE else " in a file described round one axis"), "Tell the user so in one sentence and never fake it. " + fix if what == PEOPLE else "Place its parts by x, y and z instead: py scripts/start.py free subject.json.")
    named = [("parts/%d/name" % i, p.get("name")) for i, p in enumerate(d.get("parts") or []) if isinstance(p, dict)] + [("names/%d/name" % i, n.get("name")) for i, n in enumerate(d.get("names") or []) if isinstance(n, dict)]
    chained = isinstance(d.get("links"), dict) and any(isinstance(k, dict) and k.get("type") == "chain" for k in d["links"].values())
    for path, n in named:
        for pat, what, fix in PARTS[1:] if chained else PARTS:      # (a chain that is linked has to be drawn: drivers.py)
            if isinstance(n, str) and re.search(pat, n.lower()):
                R.err(path, "'%s': %s not supported yet in a file described round one axis" % (n, what), "A drawing of one would not move as it should. " + fix)
    sliders = [k for k in (d.get("links") or {}).values() if isinstance(k, dict) and k.get("type") == "slider"] if isinstance(d.get("links"), dict) else []
    if re.fullmatch(r"(?:%s)s?" % WITH_PISTON, head):
        if not sliders:
            R.err("links", "a %s works by a piston and a crank, but nothing here links one to the other" % head, "Add axes, a slider link and a cycle: reference/spec.md, Machines with more than one axis. A drawing that does not move so would be wrong.")
        elif LA.english() and "car" in head.split() and not re.search(r"\bone\b|\bsingle\b", str(meta.get("intro", "")).lower()):
            R.warn("meta/intro", "most car engines have several cylinders, and the page shows one", "Say so in the intro: 'here is one of its four cylinders'.")


STATES = ("none", "air", "mixture", "squeezed", "fire", "burnt", "steam", "spent")
SWEEP = 24          # poses that stand for a whole cycle when the room it takes is measured
LAPS = 40           # a geared shaft that is not back where it began after so many cycles counts as never back


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def loc(r, s, phi):
    a = math.radians(phi)
    return (r * math.sin(a), s, r * math.cos(a))


def at(P, p):
    M, t = P
    return (M[0][0] * p[0] + M[0][1] * p[1] + M[0][2] * p[2] + t[0], M[1][0] * p[0] + M[1][1] * p[1] + M[1][2] * p[2] + t[1], M[2][0] * p[0] + M[2][1] * p[1] + M[2][2] * p[2] + t[2])


def back(P, p):
    M, t = P
    q = (p[0] - t[0], p[1] - t[1], p[2] - t[2])
    return (M[0][0] * q[0] + M[1][0] * q[1] + M[2][0] * q[2], M[0][1] * q[0] + M[1][1] * q[1] + M[2][1] * q[2], M[0][2] * q[0] + M[1][2] * q[1] + M[2][2] * q[2])


def basis(x, y, z, o):
    return (tuple((x[k], y[k], z[k]) for k in range(3)), tuple(o))


def then(P, Q):
    """first Q, then P"""
    M = tuple(tuple(sum(P[0][i][k] * Q[0][k][j] for k in range(3)) for j in range(3)) for i in range(3))
    return (M, at(P, Q[1]))


def turned(deg):
    """a turn about a frame's own axis (its y); phi grows with it"""
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return (((c, 0.0, s), (0.0, 1.0, 0.0), (-s, 0.0, c)), (0.0, 0.0, 0.0))


# ---------------- laws of motion, shared by the shapes and the checks ----------------
def slide(R, L, th):
    """how far the piston's pin stands from the crank's centre, at crank angle th"""
    a = math.radians(th)
    return R * math.cos(a) + math.sqrt(max(0.0, L * L - (R * math.sin(a)) ** 2))


def lift_of(k, th, cyc):
    """how far a follower is pushed at crank angle th: a smooth rise and fall between opens and closes. With a rod it is
    an eccentric, a round disc set off its shaft: it goes up and down all the time, measured from the middle of its travel"""
    if "rod" in k:
        a, e = 2 * math.pi * (th - k["highest"]) / cyc, k["lift"] / 2
        return e * math.cos(a) + math.sqrt(k["rod"] ** 2 - (e * math.sin(a)) ** 2) - k["rod"]
    w = k["closes"] - k["opens"]
    u = ((th - k["opens"]) % cyc) / w
    return k["lift"] * math.sin(math.pi * u) ** 2 if 0 <= u < 1 else 0.0


def cam_outline(k, cyc, n=180):
    """the cam that gives this lift through its roller: [(x, z)], its nose along +z. The roller's centre moves on the
    pitch curve base + roller + lift; the cam is that curve drawn in by the roller's radius along its own normal.
    An eccentric is a plain disc whose middle stands half the travel away from the shaft"""
    if "rod" in k:
        return [(k["base"] * math.sin(2 * math.pi * i / n), k["lift"] / 2 + k["base"] * math.cos(2 * math.pi * i / n)) for i in range(n)]
    w = 360.0 * (k["closes"] - k["opens"]) / cyc          # how much of the cam's turn the lift takes
    c0 = k["base"] + k["roller"]
    P = []
    for i in range(n):
        a = -180.0 + 360.0 * i / n
        u = (a + w / 2) / w
        h = k["lift"] * math.sin(math.pi * u) ** 2 if 0 < u < 1 else 0.0
        dh = k["lift"] * math.pi / math.radians(w) * math.sin(2 * math.pi * u) if 0 < u < 1 else 0.0
        s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
        r = c0 + h
        tx, tz = dh * s + r * c, dh * c - r * s           # along the pitch curve
        L = math.hypot(tx, tz)
        P.append((r * s + k["roller"] * tz / L, r * c - k["roller"] * tx / L))
    return P


def cam_bend(k, cyc):
    """the tightest outward bend of the roller's path round the cam: it must stay wider than the roller"""
    w = math.radians(360.0 * (k["closes"] - k["opens"]) / cyc)
    c0, H = k["base"] + k["roller"], k["lift"]
    best = c0
    for i in range(1, 200):
        u = i / 200
        r = c0 + H * math.sin(math.pi * u) ** 2
        d1 = H * math.pi / w * math.sin(2 * math.pi * u)
        d2 = 2 * H * (math.pi / w) ** 2 * math.cos(2 * math.pi * u)
        q = r * r + 2 * d1 * d1 - r * d2
        if q > 1e-9:
            best = min(best, (r * r + d1 * d1) ** 1.5 / q)
    return best


def gear_outline(z, m, phase=0.0):
    """teeth of a plain gear with z teeth of module m: [(x, z)]; a tooth stands at angle `phase` (degrees)"""
    rp = z * m / 2
    ra, rf = rp + 0.92 * m, rp - 1.15 * m
    P = []
    for i in range(z):
        c = 360.0 * i / z + phase
        for f, r in ((-0.36, rf), (-0.245, rp), (-0.12, ra), (0.12, ra), (0.245, rp), (0.36, rf)):
            a = math.radians(c + f * 360.0 / z)
            P.append((r * math.sin(a), r * math.cos(a)))
    return P


class Mech:
    def __init__(self, d):
        self.axes = d.get("axes") or {}
        self.links = d.get("links") or {}
        self.spools = d.get("spools") or {}
        cy = d.get("cycle") or {}
        self.kind = cy.get("kind", "turn")
        self.cyc = 720.0 if self.kind == "four-stroke" else 360.0
        self.start = float(cy.get("start", 0))
        self.crank = cy.get("crank")
        self.parts = d.get("parts") or []
        self.theta = self.start
        self.frames = {}
        for k, a in self.axes.items():
            o = loc(*[float(v) for v in a["at"]])
            if a["toward"] == "along":
                y, z = (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
            else:
                y, z = loc(1.0, 0.0, a["toward"]), (0.0, 1.0, 0.0)
            self.frames[k] = basis(cross(y, z), y, z, o)
        self.rate, self.off = {}, {}            # each spool's angle: rate * crank angle + off
        if self.crank in self.spools:
            self.rate[self.crank] = float(self.spools[self.crank].get("dir", 1))
            self.off[self.crank] = 0.0
        for _ in range(len(self.links) + 1):
            for k in self.links.values():
                if k.get("type") == "chain" and k["from"] in self.rate:     # all its wheels go the same way round
                    for b, z in zip(k["to"], k["teeth"][1:]):
                        if b not in self.rate:
                            self.rate[b], self.off[b] = (1 if self.alike(k["from"], b) > 0 else -1) * self.rate[k["from"]] * k["teeth"][0] / z, 0.0
                if k.get("type") in ("gears", "timing") and k["from"] in self.rate and k["to"] not in self.rate:
                    a, b = k["from"], k["to"]
                    same = 1 if self.alike(a, b) > 0 else -1
                    if k["type"] == "gears":
                        self.rate[b] = -same * self.rate[a] * k["teeth"][0] / k["teeth"][1]
                    else:
                        self.rate[b] = k.get("dir", 1) * abs(self.rate[a]) * k["ratio"]
                    self.off[b] = 0.0
        # a geared shaft need not be back where it began when the crank's cycle ends (8 teeth on 32: a quarter turn). over: those
        # that are not; laps: after so many cycles every shaft is back at once. The page counts the cycles in the same way
        turns = {s: r * self.cyc / 360.0 for s, r in self.rate.items()}
        self.over = {s for s, t in turns.items() if abs(t - round(t)) > 1e-6}
        self.laps = next((n for n in range(1, LAPS) if all(abs(n * turns[s] - round(n * turns[s])) < 1e-6 for s in self.over)), LAPS)

    def __deepcopy__(self, memo):
        return self

    def alike(self, a, b):
        """1 when the axes of two spools point the same way, -1 opposite, 0 when they are not parallel"""
        ya, yb = ([self.frames[self.spools[s]["axis"]][0][i][1] for i in range(3)] for s in (a, b))
        q = sum(u * v for u, v in zip(ya, yb))
        return 1 if q > 0.9999 else -1 if q < -0.9999 else 0

    def angle(self, spool, th=None):
        return self.rate.get(spool, 0.0) * (self.theta if th is None else th) + self.off.get(spool, 0.0)

    def key_of(self, sh):
        """what a shape is fixed to: None (the machine), "about AXIS", "spool S", "LINK" or "LINK.rod" """
        if sh.get("type") in ("cam", "gear", "roller") and sh.get("link") in self.links:
            k = self.links[sh["link"]]
            return "spool " + k["cam"] if sh["type"] == "cam" else sh["link"] if sh["type"] == "roller" else "spool " + (sh["end"] if k["type"] == "chain" else k[sh.get("end", "from")])
        if sh.get("type") == "chain" and sh.get("link") in self.links:
            return "about " + self.spools[self.links[sh["link"]]["from"]]["axis"]
        if sh.get("rides"):
            return sh["rides"]
        if sh.get("spool") and self.spools.get(sh["spool"], {}).get("axis"):
            return "spool " + sh["spool"]
        return "about " + sh["about"] if sh.get("about") else None

    def moves(self, key):
        return bool(key) and not key.startswith("about ")

    def pose(self, key, th=None):
        if not key:
            return STILL
        th = self.theta if th is None else th
        if key.startswith("about "):
            return self.frames[key[6:]]
        if key.startswith("spool "):
            s = key[6:]
            return then(self.frames[self.spools[s]["axis"]], turned(self.angle(s, th)))
        name, _, end = key.partition(".")
        k = self.links[name]
        if k["type"] == "follower" and end == "rod":        # the eccentric's rod: from the middle of the disc to the valve's pin
            F, A = self.frames[self.spools[k["cam"]]["axis"]], self.frames[k["axis"]]
            a, e = math.radians(self.nose(name) + self.angle(k["cam"], th)), k["lift"] / 2
            pin = at(F, (e * math.sin(a), back(F, A[1])[1], e * math.cos(a)))
            top = at(A, (0.0, back(A, F[1])[1] + self.way(k) * (k["rod"] + lift_of(k, th, self.cyc)), 0.0))
            y = tuple(F[0][i][1] for i in range(3))
            z = tuple((top[i] - pin[i]) / k["rod"] for i in range(3))
            return basis(cross(y, z), y, z, pin)
        if k["type"] == "follower":
            M, t = self.frames[k["axis"]]
            h = lift_of(k, th, self.cyc) * self.way(k)
            return (M, tuple(t[i] + M[i][1] * h for i in range(3)))
        F = self.frames[self.spools[k["crank"]]["axis"]]
        a = math.radians(self.angle(k["crank"], th))
        pin = at(F, (k["throw"] * math.sin(a), 0.0, k["throw"] * math.cos(a)))
        top = (0.0, F[1][1] + slide(k["throw"], k["rod"], th), 0.0)
        if end != "rod":
            return (UNIT, top)
        y = tuple(F[0][i][1] for i in range(3))
        z = tuple((top[i] - pin[i]) / k["rod"] for i in range(3))
        return basis(cross(y, z), y, z, pin)

    def way(self, k):
        """a cam above its valve pushes it down (-1), one below pushes it up"""
        if k.get("pushes"):
            return -1 if k["pushes"] == "down" else 1
        cam = self.frames[self.spools[k["cam"]]["axis"]][1][1]
        low = self.frames[self.spools[self.crank]["axis"]][1][1] if self.crank in self.spools and self.spools[self.crank].get("axis") else 0
        return -1 if cam > low else 1

    def nose(self, name):
        """where on its shaft a cam's nose stands (its phi there), so that it meets its follower half way through the lift"""
        k = self.links[name]
        F = self.frames[self.spools[k["cam"]]["axis"]]
        up = self.frames[k["axis"]]
        d = tuple(up[0][i][1] * self.way(k) for i in range(3))          # from the cam to its follower
        q = back((F[0], (0, 0, 0)), d)
        return math.degrees(math.atan2(q[0], q[2])) - self.angle(k["cam"], k["highest"] if "rod" in k else (k["opens"] + k["closes"]) / 2)

    def roller_s(self, name):
        """where the roller's centre stands on the follower's own axis while the valve is shut"""
        k = self.links[name]
        c = back(self.frames[k["axis"]], self.frames[self.spools[k["cam"]]["axis"]][1])
        return c[1] + self.way(k) * (k["base"] + k["roller"])

    def carry(self, key, p, th=None):
        """a point of a moving body, given where it is at the opening page's crank angle: where it is at th"""
        if not self.moves(key):
            return p
        return at(self.pose(key, th), back(self.pose(key, self.start), p))

    def ref(self, step):
        """the crank angle a step is judged at: half way through its own stretch, or the moment it names"""
        c = (step or {}).get("crank")
        if not c:
            return self.start
        return float(step.get("moment", (c[0] + c[1]) / 2))

    def poses(self, key, sweep):
        if not sweep or not self.moves(key):
            return [self.pose(key)]
        s = key[6:] if key.startswith("spool ") else None
        w = 360.0 / abs(self.rate[s]) if s in self.over else self.cyc         # a shaft that the cycle leaves elsewhere: a whole turn of its own
        return [self.pose(key, self.start + w * i / SWEEP) for i in range(SWEEP)]


def attach(d):
    """give every shape that stands or moves off the main axis its place; the drawing's samplers then follow by themselves"""
    m = Mech(d)
    d["_mech"] = m
    lay = (d.get("cut") or {}).get("layers") or {}
    if lay:
        d["_half"] = list(max(lay.values(), key=lambda w: w[1] - w[0]))
    for p in d["parts"]:
        for sh in p["shapes"]:
            k = m.key_of(sh)
            if k or sh.get("squeeze") or sh["type"] in ("charge", "spark"):
                sh["_mech"] = (m, k)
    return m


def detach(d):
    d.pop("_mech", None)
    d.pop("_half", None)
    for p in d["parts"]:
        for sh in p["shapes"]:
            sh.pop("_mech", None)


def use(d, th):
    """from here on the machine stands at crank angle th (None: as on the opening page)"""
    m = d.get("_mech")
    if m:
        m.theta = m.start if th is None else th


def ref(d, step=None):
    m = d.get("_mech")
    return m.ref(step) if m else None


def rim_of(m, sh, n=96):
    """a cam's or a gear's edge as it stands on its shaft at crank angle 0: [(x, z)] about the shaft's axis"""
    k = m.links[sh["link"]]
    if k["type"] == "chain":
        i = wheels(k).index(sh["end"])
        return gear_outline(k["teeth"][i], k["module"], run_of(m, k)["phase"][i])
    if sh["type"] == "cam":
        a = math.radians(m.nose(sh["link"]))
        return [(x * math.cos(a) + z * math.sin(a), z * math.cos(a) - x * math.sin(a)) for x, z in cam_outline(k, m.cyc, n)]
    first = sh.get("end", "from") == "from"
    return gear_outline(k["teeth"][0 if first else 1], k["module"], 0.0 if first else mesh(m, k))


def mesh(m, k):
    """where the second gear's teeth stand so that they fall into the first one's gaps"""
    A, B = (m.frames[m.spools[k[e]]["axis"]] for e in ("from", "to"))
    dirn = lambda F, p: (lambda q: math.degrees(math.atan2(q[0], q[2])))(back(F, p))
    za, zb = k["teeth"]
    pa = dirn(A, B[1]) * za / 360.0
    pb = 0.5 - pa if m.alike(k["from"], k["to"]) > 0 else pa - 0.5
    return dirn(B, A[1]) - pb * 360.0 / zb


# ---------------- a chain or a toothed belt round two or more wheels ----------------
def wheels(k):
    return [k["from"]] + list(k["to"])


def run_of(m, k):
    """the way a chain takes, seen along the first wheel's shaft: its middle line as evenly spaced links [(x, z)], what it
    needs outside and inside, how far round each wheel it lies (degrees), and how each wheel's teeth stand between the links"""
    F = m.frames[m.spools[k["from"]]["axis"]]
    mid = [back(F, m.frames[m.spools[w]["axis"]][1]) for w in wheels(k)]
    rad = [z * k["module"] / 2 for z in k["teeth"]]
    round_ = lambda more: GE.hull([(c[0] + (r + more) * math.cos(math.radians(a)), c[2] + (r + more) * math.sin(math.radians(a))) for c, r in zip(mid, rad) for a in range(0, 360, 6)])
    L, half = round_(0.0), 0.55 * k["module"]
    ends = [0.0]
    for a, b in zip(L, L[1:] + L[:1]):
        ends.append(ends[-1] + math.dist(a, b))
    n = max(6, round(ends[-1] / (math.pi * k["module"])))
    P, i = [], 0
    for q in range(n):
        s = ends[-1] * q / n
        while ends[i + 1] < s:
            i += 1
        a, b, f = L[i], L[(i + 1) % len(L)], (s - ends[i]) / (ends[i + 1] - ends[i])
        P.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    wrap, phase = [], []
    for w, c, r in zip(wheels(k), mid, rad):
        on = lambda q: abs(math.hypot(q[0] - c[0], q[1] - c[2]) - r) < 0.01 * r
        wrap.append(math.degrees(sum(math.dist(a, b) for a, b in zip(L, L[1:] + L[:1]) if on(a) and on(b)) / r))
        # the link that lies most squarely on this wheel; a tooth stands half a link beside it when the page opens
        A, o = m.frames[m.spools[w]["axis"]], (sum(q[0] for q in mid) / len(mid), sum(q[2] for q in mid) / len(mid))
        far = max([q for q in P if on(q)] or P, key=lambda q: (q[0] - c[0]) * (c[0] - o[0]) + (q[1] - c[2]) * (c[2] - o[1]))
        q = back(A, at(F, (far[0], 0.0, far[1])))
        phase.append(math.degrees(math.atan2(q[0], q[2])) + 180.0 / k["teeth"][len(phase)] - m.angle(w, m.start))
    return {"links": P, "outer": round_(half), "inner": round_(-half), "wrap": wrap, "phase": phase, "mid": mid, "all": ends[-1]}


def lay(d):
    """write the chains out for the page: each as a band that lies still with its links running along it, its wheels as toothed
    plates on their shafts, and its link as one plain ratio for each shaft it turns. Every later look at the file sees only those"""
    if not any(k["type"] == "chain" for k in (d.get("links") or {}).values()):
        return
    m = Mech(d)
    even = lambda P: [[round(v, 5) for v in q] for q in P]
    for p in d["parts"]:
        for i, sh in enumerate(p["shapes"]):
            k = m.links.get(sh.get("link")) if sh["type"] in ("chain", "gear") else None
            if not k or k["type"] != "chain":
                continue
            keep = {q: sh[q] for q in ("name", "material", "loose", "s") if q in sh}
            if sh["type"] == "gear":
                bore = [[[round(sh["inner"] * math.sin(math.radians(a)), 5), round(sh["inner"] * math.cos(math.radians(a)), 5)] for a in range(0, 360, 10)]] if sh.get("inner") else []
                p["shapes"][i] = dict(keep, type="plate", plane="cross", spool=sh["end"], thickness=sh["thickness"], outline=even(rim_of(m, sh)), holes=bore)
                continue
            r, w, one = run_of(m, k), sh["width"], m.spools[k["from"]]["axis"]
            n, w0 = len(r["links"]), 0.62 * sh["width"]
            # (the page's own runner of belts, solid.js: links of this size along that line, so far for each turn of the first wheel)
            p["shapes"][i] = dict(keep, type="plate", plane="cross", about=one, thickness=round(w0, 5), outline=even(r["outer"]), holes=[even(r["inner"])],
                                  runs={"on": k["from"], "round": ["spool " + q for q in wheels(k)], "pieces": [{"outline": even(r["links"]), "w": [round(-sh["s"] - w / 2, 5), round(-sh["s"] + w / 2, 5)]}], "places": [[1, 0, 0, 0, 0, -1, 0, 1, 0, 0, 0, 0]],
                                        "runs": {"on": k["from"], "r": round(r["all"] / n * k["teeth"][0] / (2 * math.pi), 7), "count": n, "width": round(w, 5), "rib": [round(1.75 * k["module"], 5), round(0.56 * r["all"] / n, 5)], "axis": [0, -1, 0]}})
    links = {}
    for name, k in m.links.items():
        if k["type"] != "chain":
            links[name] = k
            continue
        for w, z in zip(k["to"], k["teeth"][1:]):
            links[name if len(k["to"]) == 1 else name + "-" + w] = {"type": "timing", "from": k["from"], "to": w, "ratio": k["teeth"][0] / z, "dir": 1 if m.rate[w] > 0 else -1}
    d["links"] = links


def roller_of(m, sh):
    """a follower's roller as a plain cylinder on the follower's axis: the link says where it stands and how large it is"""
    k = m.links[sh["link"]]
    y = m.frames[m.spools[k["cam"]]["axis"]][0]
    q = back((m.frames[k["axis"]][0], (0, 0, 0)), tuple(y[i][1] for i in range(3)))      # the cam shaft's direction, seen from the follower
    return {"shape": "cylinder", "at": [0, m.roller_s(sh["link"]), math.degrees(math.atan2(q[0], q[2]))], "radius": k["roller"], "length": sh["length"], "axis": "radial"}


def token(sh):
    """part of a cache key: the pose a moving shape was sampled in"""
    q, w = sh.get("_mech"), sh.get("_move") or sh.get("_drawn")
    if sh.get("_ends"):
        return tuple(round(sh["_ends"].v.get(k, 0.0), 3) for k in MV.held(sh))
    return (round(q[0].theta, 2) if q else None, round(w[0].v[w[1]], 3)) if w else round(q[0].theta, 2) if q else None


def frozen(sh, th=None):
    """a coil that is squeezed, or a charge under its piston, as plain numbers at the present crank angle"""
    m = sh["_mech"][0]
    if sh["type"] == "charge":
        k = m.links[sh["link"]]
        low = m.frames[m.spools[k["crank"]]["axis"]][1][1] + slide(k["throw"], k["rod"], m.theta if th is None else th) + sh["crown"]
        return (sh["bottom"], max(sh["bottom"] + 1e-3, low)) if sh.get("side") == "below" else (low, max(low + 1e-3, sh["top"]))
    if sh["squeeze"] not in m.links:        # tied to a moving part, not to a valve
        return MV.ends_of(sh)
    k = m.links[sh["squeeze"]]
    h = lift_of(k, m.theta if th is None else th, m.cyc)
    return (sh["from"], sh["to"] - h) if m.way(k) < 0 else (sh["from"] + h, sh["to"])


# ---------------- what the author wrote: is it a machine that can move? ----------------
def lies(ax, links):
    """may a machine with further axes lie down? Only one whose shafts all run along it, side by side, joined by gears"""
    return isinstance(ax, dict) and isinstance(links, dict) and all(isinstance(a, dict) and a.get("toward") == "along" for a in ax.values()) and all(isinstance(k, dict) and k.get("type") == "gears" for k in links.values())


def check_axes(R, C, d, num, check_keys, is_num):
    """the new members' own form; geometry is judged later, when every number is known to be one"""
    ax = d.get("axes")
    if ax is None:
        for k in ("links", "cycle"):
            if k in d:
                R.err(k, "%s need axes to stand on" % k, "Add \"axes\": {\"crank\": {\"at\": [0, 5, 0], \"toward\": 180}} and give the crank's spool that axis.")
        for k, s in (d.get("spools") or {}).items():
            if isinstance(s, dict) and "axis" in s:
                R.err("spools/%s/axis" % k, "unknown axis '%s'" % s["axis"], "Define it under axes.")
        return
    if d.get("orientation") != "upright" and not lies(ax, d.get("links")):
        R.err("orientation", "a machine with more axes stands upright: its main axis is the cylinder's", "Write \"orientation\": \"upright\". Only a machine whose shafts all run along it (\"toward\": \"along\") and are joined by nothing but plain gears may lie down.")
    if not isinstance(ax, dict) or not 1 <= len(ax) <= 12:
        R.err("axes", "axes is an object of 1 to 12 named axes", "Write \"axes\": {\"crank\": {\"at\": [r, s, phi], \"toward\": 180}}.")
        return
    for k, a in ax.items():
        p = "axes/" + k
        if not check_keys(R, p, a, {"at", "toward"}, {"at", "toward"}):
            continue
        if not (isinstance(a.get("at"), list) and len(a["at"]) == 3 and all(is_num(x) for x in a["at"])) or a["at"][0] < 0:
            R.err(p + "/at", "should be a point [r, s, phi] on the axis, in plain numbers", "For a crank below its cylinder: [0, 5, 0].")
        t = a.get("toward")
        if not (t == "along" or is_num(t) and abs(t) <= 360):
            R.err(p + "/toward", "an axis lies across the machine, pointing out at an angle round it (180: away from the reader), or \"along\" it", "Axes at a slant are not supported yet. Write 180 or \"along\".")
    ln = d.get("links") or {}
    if not isinstance(ln, dict):
        R.err("links", "links is an object of named links", "Write \"links\": {\"piston\": {\"type\": \"slider\", ...}}.")
        return
    spools = d.get("spools") if isinstance(d.get("spools"), dict) else {}
    on_axis = {k for k, s in spools.items() if isinstance(s, dict) and isinstance(s.get("axis"), str)}
    for k, x in ln.items():
        p = "links/" + k
        if not isinstance(x, dict):
            R.err(p, "should be an object {...}", CAN)
            continue
        t = x.get("type")
        word = next((v for w, v in NOT_YET.items() if isinstance(t, str) and w in t.lower()), None)
        if t not in LINKS:
            R.err(p + "/type", "%s are not supported yet, so this machine cannot be drawn truthfully" % word if word else "unknown link type %r" % (t,), CAN)
            continue
        if not check_keys(R, p, x, *LINKS[t]) or any(m not in x for m in LINKS[t][1]):
            continue
        if t == "chain":
            to = x["to"]
            if not (isinstance(to, list) and 1 <= len(to) <= 5 and all(isinstance(q, str) and q in on_axis and q != x["from"] for q in to) and len(set(to)) == len(to)):
                R.err(p + "/to", "should list the spools that the chain turns, each on an axis of its own", "Write \"to\": [\"cam-in\", \"cam-out\"], or [\"cam\"] for one.")
                to = x["to"] = []
            z = x["teeth"]
            if not (isinstance(z, list) and len(z) == len(to) + 1 and all(isinstance(q, int) and not isinstance(q, bool) and 8 <= q <= 160 for q in z)):
                R.err(p + "/teeth", "should be the numbers of teeth of the driving wheel and of each wheel in `to`, 8 to 160 each", "Write \"teeth\": [12, 24]: the second turns at half the speed of the first.")
        for m in ("crank", "cam", "from", "to") if t != "follower" else ("cam",):
            if m in LINKS[t][1] and not (t == "chain" and m == "to") and (not isinstance(x[m], str) or x[m] not in on_axis):
                R.err(p + "/" + m, "should name a spool that turns on an axis of its own, not %r" % (x[m],), "Give the spool an \"axis\" from axes.")
        for m, lo, hi in (("throw", 1e-3, 100), ("rod", 1e-3, 400), ("module", 1e-3, 5), ("ratio", 0.05, 20), ("lift", 1e-3, 20), ("base", 1e-3, 50), ("roller", 1e-3, 20), ("opens", -360, 1080), ("closes", -360, 1080), ("highest", -360, 1080)):
            if m in x:
                num(R, p + "/" + m, x[m], lo, hi)
        if t == "gears" and not (isinstance(x["teeth"], list) and len(x["teeth"]) == 2 and all(isinstance(q, int) and not isinstance(q, bool) and 8 <= q <= 160 for q in x["teeth"])):
            R.err(p + "/teeth", "should be the two gears' numbers of teeth, 8 to 160 each", "Write \"teeth\": [20, 40]; the second turns at half the speed of the first.")
        if t == "timing":
            if x.get("dir", 1) not in (1, -1):
                R.err(p + "/dir", "dir should be 1 or -1", "The way the driven shaft turns.")
            if not isinstance(x["behind"], str) or x["behind"] not in C.parts:
                R.err(p + "/behind", "a hidden drive needs a drawn cover: %r is no part" % (x["behind"],), "Draw the case it runs in as a part and name it here, or draw the chain itself (a link of type chain).")
        if t == "gears" and "behind" in x and (not isinstance(x["behind"], str) or x["behind"] not in C.parts):
            R.err(p + "/behind", "gears that are hidden need a drawn case: %r is no part" % (x["behind"],), "Draw the case as a part and name it here, or leave `behind` out and draw both wheels.")
        if t == "follower":
            cam_, ecc = [m for m in ("opens", "closes", "roller") if m in x], [m for m in ("rod", "highest") if m in x]
            if len(cam_) + len(ecc) != len(cam_ or ecc) or len(cam_) not in (0, 3) or len(ecc) not in (0, 2) or not cam_ + ecc:
                R.err(p, "a follower is either a cam (opens, closes, roller) or an eccentric (rod, highest), complete and not mixed", "A cam rests between its lifts: \"opens\": 110, \"closes\": 230, \"roller\": 0.3. An eccentric never rests: \"rod\": 6, \"highest\": 250.")
                continue
            if not isinstance(x["axis"], str) or x["axis"] not in ax:
                R.err(p + "/axis", "unknown axis %r" % (x["axis"],), "The line the valve slides along: an axis from axes, \"toward\": \"along\".")
            if x.get("job") not in (None, "intake", "exhaust"):
                R.err(p + "/job", "job is \"intake\" or \"exhaust\"", "Say which valve it is, so that its timing can be checked.")
            if "slide" in x and "rod" not in x:
                R.err(p + "/slide", "a slide valve never rests, so an eccentric moves it, not a cam", "Write \"rod\" and \"highest\" in place of opens, closes and roller.")
            elif "slide" in x:
                ST.form(R, p, x, is_num)
            if x.get("pushes") not in (None, "down", "up"):
                R.err(p + "/pushes", "pushes is \"down\" or \"up\"", "Leave it out: a cam above its valve pushes it down.")
    sliders = [k for k, x in ln.items() if isinstance(x, dict) and x.get("type") == "slider"]
    if len(sliders) > 1:
        R.err("links/" + sliders[1], "engines with several cylinders are not supported yet: this file has %d pistons" % len(sliders), "Draw one cylinder and say in the text that the real engine has more, or tell the reader that this machine cannot be drawn yet.")
    cy = d.get("cycle")
    if cy is None and not ln:
        R.err("axes", "axes are for a machine driven by a crank, and this file has neither links nor a cycle", "If no crank drives anything here, leave axes out: boxes, cylinders (\"axis\": \"axial\", \"radial\" or \"round\"), plates and tubes stand anywhere without them. Else add links and a cycle.")
    elif cy is None:
        R.err("cycle", "links need a cycle: the crank everything is timed by", "Write \"cycle\": {\"crank\": \"crank\", \"kind\": \"four-stroke\"} (or \"turn\" for a machine that repeats every turn).")
    elif check_keys(R, "cycle", cy, {"crank", "kind", "spark", "start"}, {"crank", "kind"}):
        if not isinstance(cy.get("crank"), str) or cy["crank"] not in on_axis:
            R.err("cycle/crank", "should name the spool of the crank, not %r" % (cy.get("crank"),), "A spool with an \"axis\" and a \"speed\".")
        elif "speed" not in spools[cy["crank"]]:
            R.err("cycle/crank", "the crank drives everything else, so it needs a speed of its own", "Give its spool speed, max and dir.")
        if cy.get("kind") not in ("four-stroke", "turn"):
            R.err("cycle/kind", "kind is \"four-stroke\" (two turns to a cycle) or \"turn\" (every turn alike)", "Two-stroke and rotary engines have ports this format does not draw yet.")
        for k in ("spark", "start"):
            if k in cy:
                num(R, "cycle/" + k, cy[k], 0, 720)
    for i, p in enumerate(d["parts"] if isinstance(d.get("parts"), list) else []):
        for j, sh in enumerate(p.get("shapes") or [] if isinstance(p, dict) and isinstance(p.get("shapes"), list) else []):
            if isinstance(sh, dict):
                check_place(R, C, "parts/%d/shapes/%d" % (i, j), sh, ax, ln, on_axis)


def check_place(R, C, path, sh, ax, ln, on_axis):
    t = sh.get("type")
    placed = [k for k in ("about", "rides") if k in sh]
    if sh.get("spool") in on_axis if isinstance(sh.get("spool"), str) else False:
        placed.append("spool")
    if len(placed) > 1:
        R.err(path, "a shape stands about one axis, turns with one spool or rides one link, not %s" % " and ".join(placed), "Keep one of them.")
    if placed and t in ROWS:
        row(R, path, sh, ax, placed, on_axis, {k: v for k, v in (C.d.get("spools") or {}).items() if isinstance(v, dict)})
    elif placed and t not in FRAMED:
        R.err(path + "/type", "a %s stands on the main axis only" % t, "About another axis: %s." % ", ".join(FRAMED[:13]))
    if "about" in sh and (not isinstance(sh["about"], str) or sh["about"] not in ax):
        R.err(path + "/about", "unknown axis %r" % (sh["about"],), "Name one of axes: %s." % ", ".join(sorted(ax)))
    if "rides" in sh:
        ok = {k for k, x in ln.items() if isinstance(x, dict) and x.get("type") in ("slider", "follower")} | {k + ".rod" for k, x in ln.items() if isinstance(x, dict) and (x.get("type") == "slider" or x.get("type") == "follower" and "rod" in x)}
        if not isinstance(sh["rides"], str) or sh["rides"] not in ok:
            R.err(path + "/rides", "nothing moves under the name %r" % (sh["rides"],), "A piston or a valve rides its link by name, a connecting rod \"piston.rod\": %s." % (", ".join(sorted(ok)) or "no link here moves anything"))
    want = {"cam": ("follower",), "roller": ("follower",), "gear": ("gears", "chain"), "chain": ("chain",), "charge": ("slider",)}.get(t)
    if want and (not isinstance(sh.get("link"), str) or (ln.get(sh["link"]) or {}).get("type") not in want):
        R.err(path + "/link", "a %s belongs to a %s link; %r is none" % (t, want[0], sh.get("link")), "Name the link it is part of.")
    k = ln.get(sh.get("link")) if t == "gear" and isinstance(sh.get("link"), str) else None
    if isinstance(k, dict) and k.get("type") in ("gears", "chain"):
        ends = ["from", "to"] if k["type"] == "gears" else [k.get("from")] + (k["to"] if isinstance(k.get("to"), list) else [])
        if sh.get("end") not in ends:
            R.err(path + "/end", "a gear is one end of its pair: \"from\" or \"to\"" if k["type"] == "gears" else "a wheel of a chain says on which spool it sits", "from is the gear that drives." if k["type"] == "gears" else "One of: %s." % ", ".join(map(str, ends)))
    if "squeeze" in sh and sh["squeeze"] not in C.moving and (not isinstance(sh["squeeze"], str) or (ln.get(sh["squeeze"]) or {}).get("type") != "follower"):
        R.err(path + "/squeeze", "a spring is squeezed by a follower link or by a part with \"move\"; %r is neither" % (sh["squeeze"],), "Name the valve's link, or the part that holds one of its ends.")
    if t == "revolve" and placed and not sh.get("whole"):
        lay = (C.d.get("cut") or {}).get("layers") if isinstance(C.d.get("cut"), dict) else None
        lay = sorted(lay, key=lambda k: -(lay[k][1] - lay[k][0]) if isinstance(lay[k], list) and len(lay[k]) == 2 and all(isinstance(v, (int, float)) for v in lay[k]) else 0) if isinstance(lay, dict) else []
        R.err(path + "/layer", "a turned shape off the main axis is drawn whole, or cut by the flat of a layer", "Write \"whole\": true" + (", and with it \"clip\": \"%s\" to cut it open with that layer%s." % (lay[0], " (or another of your own: %s)" % ", ".join(lay[1:]) if lay[1:] else "") if lay else "."))


def on_main(ax, k):
    """is this axis the machine's own main one? Rows of blades are laid out about that one"""
    a = ax.get(k) if isinstance(ax, dict) and isinstance(k, str) else None
    return isinstance(a, dict) and a.get("toward") == "along" and isinstance(a.get("at"), list) and all(v == 0 for v in a["at"][:2])


def row(R, path, sh, ax, placed, on_axis, spools):
    """a row of blades turns with a spool on the main axis, or stands still there; about another axis it cannot be laid out"""
    t, s = "a row of blades" if sh["type"] == "blades" else "a knife", sh.get("spool")
    if placed == ["spool"] and on_main(ax, (spools.get(s) or {}).get("axis")):
        return
    if "spool" not in placed:
        R.err(path + "/" + placed[0], "%s stands on the main axis and takes no \"%s\"" % (t, placed[0]), "Leave \"%s\" out: a row that stands still needs nothing, one that turns names its \"spool\"." % placed[0])
        return
    good = [k for k in sorted(on_axis) if on_main(ax, (spools.get(k) or {}).get("axis"))]
    R.err(path + "/spool", "%s turns about the main axis only, and the spool '%s' turns about '%s', which is another" % (t, s, (spools.get(s) or {}).get("axis")),
          ("Name the spool that turns on the main axis: \"spool\": \"%s\"." % good[0]) if good else "Lay the machine out so that the shaft with the blades is its main axis (\"at\": [0, 0, 0], \"toward\": \"along\") and the other shaft the one beside it; or give the row a spool of its own without \"axis\" (\"speed\", \"max\", \"dir\").")


def check_links(R, d):
    """can it move, all the way round? The lengths, the drives, the teeth and the timing"""
    try:
        m = Mech(d)
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as e:
        R.err("links", "the links do not make one drive (%s)" % e, CAN)
        return None
    n0 = len(R.errors)
    for k, s in m.spools.items():
        if s.get("axis") and k not in m.rate:
            R.err("spools/" + k, "nothing turns the spool '%s'" % k, "Drive it from the crank with a gears or a chain link, or give its shapes an axis (\"about\") if they stand still.")
        if s.get("axis") and k != m.crank and "speed" in s:
            R.err("spools/%s/speed" % k, "'%s' is timed by the crank, so it has no speed of its own" % k, "Remove speed, max and dir; its link says how fast it turns.")
    driven = {}
    for k, x in m.links.items():
        for w in x["to"] if x["type"] == "chain" else [x["to"]] if x["type"] in ("gears", "timing") else []:
            if w in driven or w == m.crank:
                R.err("links/%s/to" % k, "'%s' is driven twice" % w, "Each shaft is driven by one link; the crank by none.")
            driven[w] = k
    if len(R.errors) > n0:
        return None
    C0 = m.frames[m.spools[m.crank]["axis"]]
    if math.hypot(C0[1][0], C0[1][2]) > 1e-6 and any(x["type"] == "slider" for x in m.links.values()) or abs(C0[0][1][1]) > 1e-6 and any(x["type"] == "slider" for x in m.links.values()):
        R.err("axes/" + m.spools[m.crank]["axis"], "the crank's axis has to cross the cylinder's at a right angle", "Offset cranks are not supported yet: write \"at\": [0, s, 0] and a \"toward\" angle.")
        return None
    names = {sh.get("name"): sh for p in d["parts"] for sh in p["shapes"] if sh.get("name")}
    for k, x in m.links.items():
        p = "links/" + k
        if x["type"] == "slider":
            slider(R, d, m, k, x, names, p)
        elif x["type"] == "gears":
            if not m.alike(x["from"], x["to"]):
                R.err(p, "the shafts of '%s' and '%s' are not parallel: bevel gears are not supported yet" % (x["from"], x["to"]), CAN)
                continue
            A, B = (m.frames[m.spools[x[e]]["axis"]] for e in ("from", "to"))
            q = back(A, B[1])
            gap, need = math.hypot(q[0], q[2]), x["module"] * sum(x["teeth"]) / 2
            if abs(gap - need) > 0.02 * need:
                R.err(p, "the gears do not mesh: their shafts are %.2f apart, and %d and %d teeth of module %g need %.2f" % (gap, x["teeth"][0], x["teeth"][1], x["module"], need),
                      "Move one axis, or write \"module\": %.4g." % (2 * gap / sum(x["teeth"])))
        elif x["type"] == "chain":
            chain(R, d, m, k, x, p)
        elif x["type"] == "follower":
            follower(R, m, k, x, p)
    if m.kind == "four-stroke":
        strokes(R, d, m)
    if len(R.errors) == n0:
        ST.check(R, d, m)
    return m if len(R.errors) == n0 else None


def slider(R, d, m, k, x, names, p):
    R_, L = x["throw"], x["rod"]
    if L <= R_ * 1.02:
        R.err(p + "/rod", "the rod (%g) is too short for the crank (throw %g): the crank could not turn past the side" % (L, R_), "Real engines have a rod of three to four throws: about %g." % round(3.4 * R_, 2))
        return
    lean = math.degrees(math.asin(R_ / L))
    if lean > 30:
        R.err(p + "/rod", "the rod (%g) is too short for the crank (throw %g): it would lean %d degrees and hit the cylinder" % (L, R_, round(lean)), "Real engines have a rod of three to four throws: about %g." % round(3.4 * R_, 2))
        return
    bore = names.get(x["bore"]) if isinstance(x["bore"], str) else None
    if not bore or bore.get("type") != "revolve" or bore.get("about") or bore.get("rides"):
        R.err(p + "/bore", "should name the turned shape on the main axis that the piston slides in, not %r" % (x["bore"],), "Give the cylinder's shape a name and write it here.")
        return
    ride = [sh for q in d["parts"] for sh in q["shapes"] if sh.get("rides") == k and sh["type"] == "revolve"]
    if not ride:
        R.err(p, "no turned shape rides '%s': there is a drive but no piston" % k, "Give the piston's part a revolve with \"rides\": \"%s\" (s = 0 is its pin)." % k)
        return
    if not any(sh.get("rides") == k + ".rod" for q in d["parts"] for sh in q["shapes"]):
        R.err(p, "nothing rides '%s.rod': the piston would move by magic" % k, "Draw the connecting rod: a plate with \"rides\": \"%s.rod\" (0, 0 is the crank's pin, v runs up to the piston's)." % k)
    prof = [q for sh in ride for q in sh["profile"]]
    lo, hi, r = min(q[1] for q in prof), max(q[1] for q in prof), max(q[0] for q in prof)
    c = m.frames[m.spools[x["crank"]]["axis"]][1][1]
    top, low = c + slide(R_, L, 0), c + slide(R_, L, 180)
    b0, b1 = min(q[1] for q in bore["profile"]), max(q[1] for q in bore["profile"])
    inner = min(q[0] for q in bore["profile"])
    if r > inner + 1e-6:
        R.err(p + "/bore", "the piston (radius %.3g) does not fit its cylinder (%.3g inside)" % (r, inner), "Make it a little smaller than the bore.")
    elif r < 0.93 * inner:
        R.err(p + "/bore", "the piston (radius %.3g) is loose in its cylinder (%.3g inside)" % (r, inner), "A piston fills its cylinder: about %.3g." % (0.985 * inner))
    if top + hi > b1 + 1e-6:
        R.err(p, "the piston leaves the cylinder: at the top its crown stands at s = %.2f, above the cylinder's end at %.2f" % (top + hi, b1), "Lower the crank's axis by %.2f, shorten the rod or raise the cylinder." % (top + hi - b1))
    inside = (low + hi - max(b0, low + lo)) / (hi - lo)
    if inside < 0.55:
        R.err(p, "the piston leaves the cylinder: at the bottom only %d%% of it is still inside (the cylinder ends at s = %.2f)" % (max(0, round(100 * inside)), b0), "Let the cylinder reach down to about s = %.2f, or shorten the throw." % (low + lo + 0.3 * (hi - lo)))


def chain(R, d, m, k, x, p):
    """does it lie round all its wheels, in one plane, with room between them?"""
    if not all(m.alike(x["from"], w) for w in x["to"]):
        R.err(p, "the shafts of a chain's wheels are not parallel", "Give their axes the same `toward`.")
        return
    r = run_of(m, x)
    W, rad = wheels(x), [z * x["module"] / 2 for z in x["teeth"]]
    for i in range(len(W)):
        for j in range(i):
            gap = math.hypot(r["mid"][i][0] - r["mid"][j][0], r["mid"][i][2] - r["mid"][j][2]) - rad[i] - rad[j]
            if gap < 2 * x["module"]:
                R.err(p, "the wheels on '%s' and '%s' run into each other: %.2f is left between them, and their teeth need %.2f" % (W[j], W[i], gap, 2 * x["module"]), "Give them fewer teeth in the same proportion, a smaller module, or move their axes apart.")
                return
    for w, a in zip(W, r["wrap"]):
        if a < 45:
            R.err(p, "the chain passes the wheel on '%s' and does not lie round it (%d degrees of it, 45 at least)" % (w, round(a)), "It goes round the outside of all its wheels: take that wheel out of `to`, or move its axis outward.")
    runs = [(sh, "parts/%d/shapes/%d" % (i, j)) for i, q in enumerate(d["parts"]) for j, sh in enumerate(q["shapes"]) if sh["type"] == "chain" and sh.get("link") == k]
    if len(runs) > 1:
        R.err(runs[1][1], "the chain of '%s' is drawn twice" % k, "Keep one.")
    for i, q in enumerate(d["parts"]):
        for j, sh in enumerate(q["shapes"]):
            if runs and sh["type"] == "gear" and sh.get("link") == k and sh.get("end") in W:
                n = W.index(sh["end"])
                off = abs(sh["s"] * (1 if m.alike(x["from"], sh["end"]) > 0 else -1) + r["mid"][n][1] - runs[0][0]["s"])
                if off > 0.5 * sh["thickness"]:
                    R.err("parts/%d/shapes/%d/s" % (i, j), "the wheel on '%s' lies %.2f beside the chain, which would run askew" % (sh["end"], off), "Put the chain and all its wheels in one plane across the shafts.")


def follower(R, m, k, x, p):
    F, A = m.frames[m.spools[x["cam"]]["axis"]], m.frames[x["axis"]]
    y = tuple(A[0][i][1] for i in range(3))
    if abs(sum(F[0][i][1] * y[i] for i in range(3))) > 1e-4:
        R.err(p + "/axis", "the valve does not slide at a right angle to its camshaft", "Give the valve's axis \"toward\": \"along\".")
        return
    q = back(A, F[1])
    c = back(F, A[1])
    ecc, reach = "rod" in x, x["base"] + x.get("roller", 0)
    side = math.hypot(*[v for v in (q[0], q[2])]) if abs(c[1]) < 1e-9 else abs(sum(q[i] * back((A[0], (0, 0, 0)), tuple(F[0][j][0] for j in range(3)))[i] for i in range(3)))
    if side > 0.02 * reach:
        R.err(p + "/axis", "the cam's shaft does not pass over the valve: it misses it by %.2f" % side, "Put both axes at the same r and phi.")
    if ecc:
        e = x["lift"] / 2
        shaft = max([0.0] + [max(q[0] for q in sh["profile"]) for part in m.parts for sh in part.get("shapes", []) if sh.get("type") == "lathe" and sh.get("spool") == x["cam"]])
        if x["base"] < 1.05 * (e + shaft):
            R.err(p + "/base", "the eccentric's disc (radius %g) does not cover its shaft: its middle stands %g off, and the shaft is %g thick" % (x["base"], e, 2 * shaft), "The disc's radius is half the travel plus the shaft's radius and some metal: at least %.2f." % (1.1 * (e + shaft)))
        if x["rod"] < 3 * e:
            R.err(p + "/rod", "the eccentric's rod (%g) is too short for its travel (%g)" % (x["rod"], x["lift"]), "At least %.2f; real ones are ten times the travel." % (3 * e))
        if not any(sh.get("rides") == k + ".rod" for part in m.parts for sh in part.get("shapes", [])):
            R.err(p, "nothing rides '%s.rod': the valve would move by magic" % k, "Draw the ring round the disc and its rod: a cross plate with \"rides\": \"%s.rod\", a hole of radius %.3g round [0, 0] (the disc's middle), reaching up to [0, %g] (the valve's pin)." % (k, 1.02 * x["base"], x["rod"]))
    w = m.cyc / 2 if ecc else x["closes"] - x["opens"]
    if not 20 <= w <= 0.75 * m.cyc:
        R.err(p + "/closes", "the valve is open for %g degrees of the crank's turn, and a cam can hold it open for 20 to %g here" % (w, 0.75 * m.cyc), "It closes after it opens: write both in degrees from the start of the cycle, for example \"opens\": -12, \"closes\": 228.")
        return
    turn = abs(m.rate[x["cam"]]) * m.cyc / 360.0
    if abs(turn - 1) > 1e-6:
        R.err(p + "/cam", "the camshaft turns %.3g times in one cycle; it has to turn exactly once" % turn, "In a four-stroke engine it turns at half the crank's speed (ratio 0.5, or twice as many teeth); in a \"turn\" cycle at the same speed.")
        return
    b = 0 if ecc else cam_bend(x, m.cyc)
    if not ecc and b < 1.02 * x["roller"]:
        R.err(p + "/roller", "the roller (radius %g) is too large to follow so sharp a cam" % x["roller"], "Make it at most %.2f, lift the valve less, or keep it open longer." % (0.9 * b))


WINDOWS = {"intake": (("opens", -45, 25, "just before or at the start of the suction stroke (0)"), ("closes", 175, 265, "at or a little after its end (180)")),
           "exhaust": (("opens", 470, 550, "a little before the piston reaches the bottom (540)"), ("closes", 700, 770, "at or just after the end of the cycle (720)"))}


def strokes(R, d, m):
    """a four-stroke engine sucks (0 to 180), squeezes (to 360), burns (to 540) and blows out (to 720)"""
    jobs = {}
    for k, x in m.links.items():
        if x["type"] != "follower":
            continue
        if x.get("job") not in WINDOWS:
            R.err("links/%s/job" % k, "a valve of a four-stroke engine lets the mixture in or the burnt gas out", "Write \"job\": \"intake\" or \"job\": \"exhaust\".")
            continue
        jobs[x["job"]] = k
        for e, lo, hi, when in WINDOWS[x["job"]]:
            v = x[e]
            if not any(lo <= v + t <= hi for t in (0, m.cyc, -m.cyc)):
                R.err("links/%s/%s" % (k, e), "the %s valve %s at %g degrees; in a four-stroke engine it %s %s" % (x["job"], e, v, e, when), "Write a crank angle from %d to %d." % (lo, hi))
    if any(x["type"] == "slider" for x in m.links.values()):
        for j in ("intake", "exhaust"):
            if j not in jobs:
                R.err("links", "a four-stroke engine has an %s valve; none is linked" % j, "Add a follower with \"job\": \"%s\"." % j)
        sp = (d.get("cycle") or {}).get("spark")
        diesel = "diesel" in heads(LA.thing(d))
        plug = next(("parts/%d/shapes/%d" % (i, j) for i, p in enumerate(d["parts"]) for j, sh in enumerate(p["shapes"]) if sh["type"] == "spark"), None)
        if diesel and (sp is not None or plug):
            R.err("cycle/spark" if sp is not None else plug, "a diesel engine has no spark: the squeezed air is hot enough to light the fuel", "Leave out the spark, and draw an injector instead of a plug.")
        elif sp is None and not diesel:
            R.err("cycle/spark", "a petrol engine needs its spark", "Write the crank angle at which it comes: about 345, just before the piston reaches the top (360). (A page called a diesel engine has none.)")
        elif sp is not None and not 315 <= sp <= 372:
            R.err("cycle/spark", "the spark comes at %g degrees; it belongs just before the end of the squeeze (360)" % sp, "Write about 345.")
        else:
            for i, p in enumerate(d["parts"]):
                for j, sh in enumerate(p["shapes"]):
                    if sh["type"] == "charge":
                        charge_times(R, "parts/%d/shapes/%d/states" % (i, j), sh, m, jobs, sp)


def charge_times(R, path, sh, m, jobs, spark):
    """what fills the cylinder has to agree with the valves and the spark"""
    st = sh.get("states") or [[0, "steam", 1]]
    if any(q[1] in ("steam", "spent") for q in st):     # nothing burns in a steam engine's cylinder
        return
    fire = [q[0] for q in st if q[1] == "fire"]
    if spark is None:
        if not fire or not 345 <= min(fire) <= 385:
            R.err(path, "the fire starts at %s; a diesel's fuel lights as the squeeze ends (360)" % (("%g" % min(fire)) if fire else "no angle at all"), "Write [362, \"fire\", 1].")
    elif not fire or not spark - 1e-6 <= min(fire) <= spark + 40:
        R.err(path, "the fire starts at %s, the spark comes at %g" % (("%g" % min(fire)) if fire else "no angle at all", spark), "Write [%g, \"fire\", 1]." % (spark + 5))
    burnt = [q[0] for q in st if q[1] == "burnt"]
    if fire and (not burnt or min(burnt) <= min(fire)):
        R.err(path, "nothing turns the fire into burnt gas", "Add [500, \"burnt\", 0.6] after the fire.")
    inn = m.links[jobs["intake"]] if "intake" in jobs else None
    if inn:
        full = [q[0] for q in st if q[1] in ("mixture", "air")]
        if not full or min(full) < inn["opens"] - 1e-6 or min(full) > inn["closes"]:
            R.err(path, "the mixture appears at %s, but the intake valve is open from %g to %g" % (("%g" % min(full)) if full else "no angle at all", inn["opens"], inn["closes"]), "Let it start as the valve opens.")


# ---------------- does anything run through anything else? ----------------
def deep(n, p, tol, P):
    """is the point p (machine frame) inside solid n by more than tol?"""
    q = back(P, p)
    f = n.own
    h = 6 * tol         # little cubes round the solid, each judged once: most points fall where nothing is near
    c = (int(q[0] // h), int(q[1] // h), int(q[2] // h))
    far = n.cells.get(c)
    if far is None:
        solids.ROUGH[0] = False
        far = n.cells[c] = f(tuple((v + 0.5) * h for v in c)) > 0.9 * h
        solids.ROUGH[0] = True
    if far or (f(q) > 0 if n.own_legs is None else not solids.on_legs(n.own_legs, q, 0.0)):
        return False
    return all(f((q[0] + a, q[1] + b, q[2] + c)) <= 0 for a, b, c in ((tol, 0, 0), (-tol, 0, 0), (0, tol, 0), (0, -tol, 0), (0, 0, tol), (0, 0, -tol)))


def hollow(n):
    """the room a bush, a seat or a bored pipe keeps free inside the block it is let into: a test for points in its own frame"""
    sh = n.sh
    if sh["type"] == "tube" and sh.get("bore"):
        return n.void
    if sh["type"] != "revolve":
        return None
    pr = [(q[0], q[1]) for q in sh["profile"]]
    if min(q[0] for q in pr) < 1e-6:
        return None
    s0, s1 = min(q[1] for q in pr), max(q[1] for q in pr)

    def inner(s):
        xs = [a[0] + (s - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) for a, b in zip(pr, pr[1:] + pr[:1]) if (a[1] > s) != (b[1] > s)]
        return min(xs) if xs else 0.0
    tab = [inner(s0 + (s1 - s0) * (i + 0.5) / 40) for i in range(40)]
    return lambda p: s0 <= p[1] <= s1 and math.hypot(p[0], p[2]) < tab[min(39, max(0, int((p[1] - s0) / (s1 - s0) * 40)))]


def collisions(R, d, m, nodes, size):
    """turn the crank all the way through a cycle and look for solids that run through each other"""
    for n in nodes:
        n.cells = {}
    solids.ROUGH[0] = True          # only inside or outside matters here
    try:
        return _collisions(R, d, m, nodes, size)
    finally:
        solids.ROUGH[0] = False


def _collisions(R, d, m, nodes, size):
    tol = 0.004 * size
    mov = [n for n in nodes if m.moves(n.key)]
    fix = [n for n in nodes if not m.moves(n.key)]
    voids = [(hollow(n), m.pose(n.key)) for n in fix]
    voids = [(f, P) for f, P in voids if f]
    for n in nodes:
        q = n.raw
        n.few = q[:: max(1, len(q) // 420)]
    gear = [{"spool " + x["from"], "spool " + x["to"]} for x in m.links.values() if x["type"] == "gears"]
    slid = [(k, x) for k, x in m.links.items() if x["type"] == "slider"]
    seen, worst = set(), {}
    boxes = {}
    N = int(m.cyc // 15)
    # the crank, its rod and the piston stand the same way again after one turn; only what the cams move needs the second
    once = {k for x, y in slid for k in (x, x + ".rod", "spool " + y["crank"])}
    same = {id(n) for n in nodes if n.key in once or not m.moves(n.key)}
    late = min(N * (m.laps - 1), 168)       # geared shafts that are not back after one cycle: on through the cycles that follow
    for i in range(N + late):
        th = m.start + (m.cyc * i / N if i < N else m.cyc + m.cyc * (m.laps - 1) * (i - N) / late)
        cache = {}

        def placed(n):
            if id(n) not in cache:
                P = m.pose(n.key, th)
                pts = [at(P, q) for q in n.few] if m.moves(n.key) or id(n) not in boxes else boxes[id(n)][1]
                if not m.moves(n.key) and id(n) in boxes:
                    cache[id(n)] = boxes[id(n)]
                else:
                    lo, hi = [min(q[k] for q in pts) for k in range(3)], [max(q[k] for q in pts) for k in range(3)]
                    cache[id(n)] = (P, pts, lo, hi)
                    if not m.moves(n.key):
                        boxes[id(n)] = cache[id(n)]
            return cache[id(n)]
        for a_, a in enumerate(mov):
            for b in fix + mov[a_ + 1:]:
                if a.key == b.key or i * 15 >= 360 and id(a) in same and id(b) in same or (id(a), id(b)) in seen or {a.key, b.key} in gear and a.sh["type"] == b.sh["type"] == "gear":
                    continue
                if any(x.sh.get("squeeze") for x in (a, b)):        # a spring touches what holds it
                    continue
                if any(x.key in (y.sh.get("runs") or {}).get("round", ()) and x.sh["type"] == "plate" for x, y in ((a, b), (b, a))):       # and a chain its wheels
                    continue
                PA, qa, la, ha = placed(a)
                PB, qb, lb, hb = placed(b)
                if any(la[k] > hb[k] - tol or lb[k] > ha[k] - tol for k in range(3)):
                    continue
                pins = joints(m, slid, a.key, b.key, th)
                hit = None
                for (n, P), pts in (((b, PB), qa), ((a, PA), qb)):
                    (x0, y0, z0), (x1, y1, z1) = (lb, hb) if n is b else (la, ha)
                    for q in pts:
                        if not (x0 <= q[0] <= x1 and y0 <= q[1] <= y1 and z0 <= q[2] <= z1) or not deep(n, q, tol, P):
                            continue
                        if any(f(back(V, q)) for f, V in voids) and not (m.moves(a.key) and m.moves(b.key)):
                            continue
                        if any(off(q, o, y) < r for o, y, r in pins):
                            continue
                        hit = q
                        break
                    if hit:
                        break
                if hit:
                    seen.add((id(a), id(b)))
                    worst[(id(a), id(b))] = (a, b, th % m.cyc, hit)
    for a, b, th, q in list(worst.values())[:4]:
        i, j = next((i, j) for i, p in enumerate(d["parts"]) for j, s in enumerate(p["shapes"]) if s is a.sh)
        R.err("parts/%d/shapes/%d" % (i, j), "%s runs through %s when the crank stands at %d degrees (near r = %.2f, s = %.2f, phi = %d)" % (
              tell(a), tell(b), round(th), math.hypot(q[0], q[2]), q[1], round(math.degrees(math.atan2(q[0], q[2])))),
              filled(m, a, b, q) or "Give it room there: make one of them smaller, or move it along its axis.%s" % (" A stem or a pipe through a solid block needs a bush (a revolve with a hole) or a bored tube round it." if not m.moves(b.key) else ""))
    return len(worst)


def filled(m, a, b, q):
    """what to write when one of two pieces that meet is a turned shape without a hole: such a line is solid right to its middle,
    however open it looks"""
    def line(n):
        """its outline, where it is solid from the middle out"""
        if n.sh["type"] not in ("lathe", "revolve") or n.sh.get("holes"):
            return None
        P = [(v[0], v[1]) for v in n.sh["profile"]]
        return P if n.sh["type"] == "lathe" or min(v[0] for v in P) < 1e-6 else None

    def wide(n, s, near):
        """how far out it reaches about there"""
        P = line(n) or [(v[0], v[1]) for v in n.sh.get("profile") or []]
        r = [u[0] + (v[0] - u[0]) * (s - u[1]) / (v[1] - u[1]) for u, v in zip(P, P[1:]) if min(u[1], v[1]) <= s <= max(u[1], v[1]) and u[1] != v[1]]
        return max(r + [v[0] for v in P if abs(v[1] - s) < near], default=0.0)
    for n, o in ((a, b), (b, a)):
        P = line(n)
        if not P or o.sh["type"] not in ("lathe", "revolve", "cylinder"):
            continue
        c = back(m.pose(n.key), q)
        lo, hi = min(v[1] for v in P), max(v[1] for v in P)
        near = 0.05 * (hi - lo)
        own, thin = wide(n, c[1], near), o.sh["radius"] if o.sh["type"] == "cylinder" and isinstance(o.sh.get("radius"), (int, float)) else wide(o, back(m.pose(o.key), q)[1], near) if o.sh["type"] != "cylinder" else 0.0
        if thin and own > 1.1 * thin and own > 1.02 * math.hypot(c[0], c[2]):
            twin = o.sh.get("spool") if n.sh.get("spool") and o.sh.get("spool") and on_main(m.axes, (m.spools.get(o.sh["spool"]) or {}).get("axis")) and "axis" not in (m.spools.get(n.sh["spool"]) or {}) else None
            return "'%s' is a %s with no hole, so it is solid right to its middle. Bore it: make it a \"revolve\" with \"whole\": true whose outline is closed round a hole of r = %.2g where '%s' goes (out along the outside, in to r = %.2g, along the hole).%s" % (
                n.sh.get("name") or n.sh["type"], "lathe" if n.sh["type"] == "lathe" else "revolve that reaches r = 0", 1.03 * thin, o.sh.get("name") or o.sh["type"], 1.03 * thin,
                " Or, if the two turn together, let both name one spool (\"spool\": \"%s\"): pieces of one shaft may meet." % twin if twin else "")
    return None


def tell(n):
    return "'%s' of part '%s'" % (n.sh.get("name") or n.sh["type"], n.pid)


def joints(m, slid, ka, kb, th):
    """a pin sits in its eye: round the two pins of a rod, the parts it joins may touch"""
    out = []
    for k, x in slid:
        ends = {ka, kb}
        P = m.pose(k + ".rod", th)
        y = tuple(P[0][i][1] for i in range(3))
        if ends == {k + ".rod", "spool " + x["crank"]}:
            out.append((P[1], y, 0.34 * x["throw"]))
        if ends == {k + ".rod", k}:
            out.append((m.pose(k, th)[1], y, 0.34 * x["throw"]))
    for k, x in m.links.items():        # an eccentric: the ring turns on its disc, and its rod on the valve's pin
        if x["type"] == "follower" and "rod" in x and k + ".rod" in (ka, kb):
            P = m.pose(k + ".rod", th)
            y = tuple(P[0][i][1] for i in range(3))
            if "spool " + x["cam"] in (ka, kb):
                out.append((P[1], y, 1.03 * x["base"]))
            if k in (ka, kb):
                out.append((at(P, (0.0, 0.0, x["rod"])), y, 0.3 * x["base"]))
    return out


def off(q, o, y):
    v = tuple(q[i] - o[i] for i in range(3))
    t = sum(v[i] * y[i] for i in range(3))
    return math.sqrt(max(0.0, sum(c * c for c in v) - t * t))


def table(points, th, cyc):
    """a quantity over the crank's angle, going round: [[angle, value], ...]"""
    t = th % cyc
    xs = [q[0] for q in points]
    i = bisect.bisect_right(xs, t)
    a = points[i - 1] if i else [points[-1][0] - cyc, points[-1][1]]
    b = points[i] if i < len(points) else [points[0][0] + cyc, points[0][1]]
    return a[1] + (b[1] - a[1]) * (t - a[0]) / ((b[0] - a[0]) or 1)
