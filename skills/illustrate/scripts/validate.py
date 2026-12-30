"""Check an illustrate subject file before anything is built. Python standard library only.

    py scripts/validate.py subject.json        (python elsewhere)

Every problem is reported with where it is (a JSON path), what is wrong and what to do. Exit code 1 when there is
any error. build.py runs the same checks and builds nothing when one fails.
"""
import collections
import copy
import functools
import json
import math
import pathlib
import re
import sys

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
LAYOUT = json.loads((ROOT / "assets" / "runtime" / "layout.json").read_text(encoding="utf-8"))
PIECES = json.loads((HERE / "pieces.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(HERE))
import language as LA  # noqa: E402
import outline as OL  # noqa: E402
import detail as DT  # noqa: E402
import thumbs as TH  # noqa: E402
import lens as LN  # noqa: E402
import scenes as SC  # noqa: E402
import names as NM  # noqa: E402
import systems as SY  # noqa: E402
import expand as EX  # noqa: E402
import free as FR  # noqa: E402
import inner as IN  # noqa: E402
import joint as JT  # noqa: E402
import rotor as BL  # noqa: E402
import through as TF  # noqa: E402
import likeness as LK  # noqa: E402
import measures as MS  # noqa: E402
import start as SR  # noqa: E402
import moves as MV  # noqa: E402
import mech as MX  # noqa: E402
import drivers as DR  # noqa: E402
import soft as SF  # noqa: E402
import tissue as TI  # noqa: E402
import body as BD  # noqa: E402
import solids as SO  # noqa: E402
import steam as ST  # noqa: E402
import windows as WN  # noqa: E402
import route as RO  # noqa: E402

METRICS = LA.METRICS

ROLES = ["paint", "paint-cowl", "paint-inner", "acoustic-panel", "casing", "frame", "liner", "drum-light", "drum-dark", "disc-warm", "disc-hot",
         "plug", "polished", "marking", "fan-blade", "blade-light", "blade-dark", "blade-hot", "blade-warm", "vane", "vane-hot", "vane-light",
         "shaft-light", "shaft-light-stripe", "shaft-dark", "shaft-dark-stripe", "fitting-metal", "pipe", "pipe-dark", "pipe-warm", "housing",
         "bolt", "bracket", "clamp-red", "fitting-brass", "copper", "rubber", "glass", "plastic-dark", "paint-red", "paint-blue", "paint-yellow",
         "paint-white", "paint-green", "plastic-light", "hot-wire", "mica", "wire", "enamel",
         "plastic-red", "plastic-blue", "plastic-white", "plastic-grey", "plastic-black", "plastic-yellow", "plastic-green",
         "metal-brushed", "brass", "ceramic", "wood", "plastic-clear", "forged", "hull-dark", "hull-plate", "hull-light", "room-ochre", "room-green", "room-blue", "bread", "toast", "oil", "coffee", "coffee-grounds",
         "muscle", "tendon", "bone", "cartilage", "fat", "skin", "membrane", "tissue", "tissue-dark", "tissue-white", "pulp", "gland", "nerve", "artery", "vein", "lining-blue", "lining-red", "cords", "leaflet", "iris", "jelly", "clear-tissue",
         "rock", "rock-dark", "soil", "lava", "water", "petrol", "black", "graphite", "leather", "chrome", "circuit-board", "steel"]
SHAPE_TYPES = ["revolve", "lathe", "blades", "array", "tube", "coil", "ring", "box", "cylinder", "cone", "sphere", "plate", "loft", "flame", "spray",
               "contents", "knife", "toothed", "knob", "spout", "handle", "housing", "stand", "port", "guard", "cam", "roller", "gear", "chain", "charge", "spark", "pool",
               "coats", "vessels", "folds", "threads", "body", "valve", "hollow", "solid", "units", "inlay"]
QTYPES = ["table", "lag", "sum", "pow", "abs", "pos", "mul", "latch", "state", "clock", "cycle", "port"]
MOVE_SHAPES = {"box", "cylinder", "cone", "sphere", "knob", "spout", "handle", "plate", "tube", "ring", "lathe", "array", "knife", "toothed", "solid"}
FLOW_KINDS = ["cold", "gas", "hot", "liquid", "electric", "oil", "petrol", "smoke", "powder", "steam", "blood-red", "blood-blue", "light"]
DRAFT = [False]        # build.py --draft: a quick framing, for looking at the shapes
ALWAYS = "always"        # the quantity that is 1 all the time: what flows by itself, on a page without a control
MARKS = ["in", "squeeze", "heat", "turn", "out"]
LIMITS = {"intro": 35, "label": 16, "caption": 1, "lensCaption": 6, "boxCaption": 14, "frameCaption": 12, "fact": 18, "simplified": 14, "title": 6, "stepName": 2,
          "labels": 7, "names": 8, "name": 3, "steps": (4, 6), "facts": (1, 3), "boxes": 2, "quote": 80, "named": (4, 6)}


class Report:
    def __init__(self):
        self.errors = []
        self.held = []          # errors that do not keep the rest of the file from being looked at (free.expand)
        self.warnings = []
        self.notes = []

    def err(self, path, what, todo):
        self.errors.append("%s: %s. %s" % (path or "(top)", what, todo))

    def warn(self, path, what, todo):
        self.warnings.append("%s: %s. %s" % (path or "(top)", what, todo))


def words(t):
    return LA.count(t)


EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D\u2B00-\u2BFF]")
DASH = re.compile("[\u2013\u2014]")


def check_text(R, path, t, max_words=None, sentences=None, name="text"):
    if not isinstance(t, str) or not t.strip():
        R.err(path, "%s is missing or empty" % name, "Write it in plain words.")
        return
    if EMOJI.search(t):
        R.err(path, "%s contains an emoji or pictograph" % name, "Use plain words only.")
    if DASH.search(t) and LA.base() not in LA.DASHES:
        R.err(path, "%s contains a long dash" % name, "Use a comma, colon or full stop instead.")
    if "<" in t or ">" in t:
        R.err(path, "%s contains < or >" % name, "Text is plain; no HTML.")
    if max_words is not None and words(t) > max_words:
        R.err(path, "%s has %d words, more than %d" % (name, words(t), max_words), "Shorten it; do not squeeze, say less.")
    if sentences == 1 and LA.sentences(t.strip()) > 1:
        R.err(path, "%s has more than one sentence" % name, "Make it one sentence.")


# ---------------- a small strict schema engine ----------------
def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_keys(R, path, obj, allowed, required):
    if not isinstance(obj, dict):
        R.err(path, "should be an object {...}", "See reference/spec.md.")
        return False
    for k in obj:
        if k not in allowed and k not in JT.OWN:
            R.err(path + "/" + k, "unknown key '%s'" % k, "Remove it or check its spelling against reference/spec.md (allowed here: %s)." % ", ".join(sorted(allowed)))
    for k in sorted(required):
        if k not in obj:
            R.err(path + "/" + k, "required key '%s' is missing" % k, "Add it (see reference/spec.md).")
    return True


def num(R, path, v, lo=None, hi=None, integer=False):
    if not is_num(v) or (integer and int(v) != v):
        R.err(path, "should be %s, got %r" % ("a whole number" if integer else "a number", v), "Write a plain number.")
        return False
    if (lo is not None and v < lo) or (hi is not None and v > hi):
        R.err(path, "is %r, outside %s..%s" % (v, lo, hi), "Use a value in that range.")
        return False
    return True


def numlist(R, path, v, n=None, lo=None, hi=None):
    if not isinstance(v, list) or (n is not None and len(v) != n) or not all(is_num(x) for x in v):
        R.err(path, "should be a list of %snumbers" % ("%d " % n if n else ""), "Write it as [a, b%s]." % (", ..." if not n or n > 2 else ""))
        return False
    for i, x in enumerate(v):
        if (lo is not None and x < lo) or (hi is not None and x > hi):
            R.err(path + "/%d" % i, "is %r, outside %s..%s" % (x, lo, hi), "Use a value in that range.")
    return True


def table(R, path, v, what="table"):
    """[[s, r], ...] with s rising (equal s allowed for a step)."""
    if not isinstance(v, list) or len(v) < 2 or not all(isinstance(p, list) and len(p) == 2 and all(is_num(x) for x in p) for p in v):
        R.err(path, "%s should be a list of at least two [s, value] pairs" % what, "Write it as [[s, value], [s, value], ...].")
        return False
    for i in range(1, len(v)):
        if v[i][0] < v[i-1][0]:
            R.err(path + "/%d" % i, "%s positions must rise along the list (%r after %r)" % (what, v[i][0], v[i-1][0]), "Sort the pairs by their first number.")
            return False
    return True


def interp(tab, s):
    if s <= tab[0][0]:
        return tab[0][1]
    for i in range(1, len(tab)):
        if s <= tab[i][0]:
            a, b = tab[i-1], tab[i]
            return a[1] + (b[1] - a[1]) * (s - a[0]) / ((b[0] - a[0]) or 1)
    return tab[-1][1]


# ---------------- the subject ----------------
class SafeSet(set):
    """a set that answers 'no' for a value that cannot be in it (a list, an object) instead of failing"""
    def __contains__(self, x):
        try:
            return set.__contains__(self, x)
        except TypeError:
            return False


class SafeDict(dict):
    def __contains__(self, x):
        try:
            return dict.__contains__(self, x)
        except TypeError:
            return False


class Ctx:
    def __init__(self, d):
        self.d = d
        self.walls = SafeDict(d.get("walls") or {})
        self.parts = SafeDict()
        self.names = SafeDict()
        self.quantities = SafeSet(((d.get("motion") or {}).get("quantities") or {}).keys()) | {"drive"}
        self.quantities = SafeSet(self.quantities)
        self.spools = SafeSet((d.get("spools") or {}).keys())
        self.materials = SafeSet(set((d.get("materials") or {}).keys()) | set(ROLES))
        self.moving = SafeSet({p["id"] for p in d.get("parts") or [] if isinstance(p, dict) and isinstance(p.get("id"), str) and isinstance(p.get("move"), dict)} if isinstance(d.get("parts"), list) else set())
        self.layers = SafeSet(set(((d.get("cut") or {}).get("layers") or {}).keys()) | {"none"})


STR_KEYS = {"id", "part", "piece", "name", "flow", "spool", "material", "layer", "rate", "by", "target", "use", "wall",
            "cutWith", "role", "slot", "mark", "recipe", "kind", "title", "text", "caption", "url", "quote", "running", "type", "shape"}
NUM_KEYS = {"entry", "turns", "wire", "bevel", "fov", "zoom", "idle", "start", "dots", "pack", "delay", "snap", "coast", "exp", "inset", "radius_", "phase"}


# the shape of the file: which members are objects and which are lists, checked before anything reads inside them
STRUCT = {
    "": {"axes": dict, "links": dict, "cycle": dict, "meta": dict, "view": dict, "walls": dict, "cut": dict, "materials": dict, "spools": dict, "motion": dict, "parts": list,
         "flows": list, "labels": list, "names": list, "steps": list, "lens": dict, "boxes": list, "facts": list},
    "cut": {"layers": dict}, "materials/*": {}, "spools/*": {},
    "motion": {"drive": dict, "quantities": dict, "gauges": list, "glow": dict, "hand": dict},
    "motion/quantities/*": {}, "motion/gauges/*": {},
    "parts/*": {"shapes": list, "air": dict}, "parts/*/shapes/*": {},
    "flows/*": {"parts": list, "heat": dict, "path": list}, "flows/*/parts/*": {},
    "labels/*": {"anchors": list}, "names/*": {"anchors": list},
    "steps/*": {"zone": list, "flows": list, "marks": list, "cut": dict, "camera": list, "thumb": dict}, "steps/*/flows/*": {}, "steps/*/marks/*": {}, "steps/*/lens": {"marks": list, "show": list},
    "boxes/*": {"captions": list, "frames": list, "picture": dict, "bookPicture": dict, "sources": list, "anchors": list}, "boxes/*/bookPicture": {"items": list, "notes": list, "patch": dict}, "boxes/*/bookPicture/items/*": {}, "boxes/*/bookPicture/notes/*": {}, "boxes/*/sources/*": {}, "boxes/*/frames/*": {"change": dict, "add": list, "remove": list, "items": list, "notes": list}, "boxes/*/frames/*/add/*": {}, "boxes/*/frames/*/items/*": {}, "boxes/*/frames/*/notes/*": {}, "boxes/*/picture": {"items": list, "place": dict}, "boxes/*/picture/items/*": {},
    "facts/*": {"picture": dict, "bookPicture": dict, "source": dict}, "facts/*/bookPicture": {"items": list, "notes": list, "patch": dict}, "facts/*/bookPicture/items/*": {}, "facts/*/bookPicture/notes/*": {}, "facts/*/picture": {"items": list, "place": dict}, "facts/*/picture/items/*": {},
    "lens": {"opening": dict, "off": dict},
}


def shape_names_of(C):
    return {x.get("name") for p in C.parts.values() if isinstance(p, dict) for x in (p.get("shapes") or []) if isinstance(x, dict) and x.get("name")}


def says_nothing(R, d):
    """keys that are right in themselves and do nothing where they stand: the author is told, for the page shows no trace of them"""
    named = set()

    def walk(v):
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, str):
            named.add(v)
    walk(d.get("parts"))
    named |= {k for s in d.get("steps") or [] if isinstance(s, dict) and isinstance(s.get("cut"), dict) for k in s["cut"]}
    cut = d.get("cut") if isinstance(d.get("cut"), dict) else {}
    for kind in ("layers", "boxes"):
        for k in cut.get(kind) or {}:
            if k not in named:
                R.warn("cut/%s/%s" % (kind, k), "nothing is cut by '%s': no shape names it" % k, "Name it where it should cut (%s), or take it out." % ("\"cut\": \"%s\" on a solid" % k if kind == "boxes" else "\"layer\" of a turned shape, \"clip\" of a small one"))
    if "space" in d:
        if "face" in d:
            R.warn("face", "face turns a machine that lies along its axis, and this file is placed by x, y and z", "Write \"seen\" to say from where the reader looks.")
        g = (d.get("motion") or {}).get("glow") if isinstance(d.get("motion"), dict) else None
        if isinstance(g, dict) and {"s", "r"} & set(g):
            R.warn("motion/glow", "`s` and `r` say where metal glows along an axis, and in a file placed by x, y and z every hot-wire glows wherever it is", "Leave them out.")
    for i, p in enumerate(d.get("parts") or []):
        for j, sh in enumerate(p.get("shapes") or [] if isinstance(p, dict) else []):
            if isinstance(sh, dict) and sh.get("type") == "contents" and sh.get("reverse") and "circulate" not in (sh.get("motion") if isinstance(sh.get("motion"), list) else [sh.get("motion")]):
                R.warn("parts/%d/shapes/%d/reverse" % (i, j), "reverse turns round a liquid that circulates, and this one does not", "Add \"circulate\" to its motion, or leave reverse out.")


def structure(R, d):
    """report members of the wrong kind (a list where an object belongs, a number where a list belongs)"""
    def walk(v, pat, path):
        if pat not in STRUCT:
            return
        if not isinstance(v, dict):
            R.err(path or "(top)", "should be an object {...}", "See reference/spec.md for this member.")
            return
        for k, kind in STRUCT[pat].items():
            if k in v and not isinstance(v[k], kind) and not (k == "facts" and v[k] == "offline"):
                R.err((path + "/" if path else "") + k, "should be %s" % ("an object {...}" if kind is dict else "a list [...]"), "See reference/spec.md for this member.")
        for k, x in v.items():
            sub = (pat + "/" if pat else "") + str(k)
            here = (path + "/" if path else "") + str(k)
            if sub in STRUCT and isinstance(x, dict):
                walk(x, sub, here)
            if sub + "/*" in STRUCT:
                items = enumerate(x) if isinstance(x, list) else x.items() if isinstance(x, dict) else []
                for i, y in items:
                    walk(y, sub + "/*", "%s/%s" % (here, i))
    walk(d, "", "")
    # names and words are text, references are text, a few members are always numbers: checked everywhere at once
    def kinds(v, path):
        if isinstance(v, dict):
            for k, x in v.items():
                here = "%s/%s" % (path, k) if path else str(k)
                if path in ("motion/quantities", "materials", "spools", "walls", "cut/layers", "axes", "links") or path.endswith("/change"):   # keys here are names the author chose
                    kinds(x, here)
                elif k in STR_KEYS and not isinstance(x, str) and not (k in ("wall", "text") and v.get("type") == "solid") and not (k == "kind" and isinstance(x, bool)) and not (k == "quote" and isinstance(x, list) and all(isinstance(y, str) for y in x)):
                    R.err(here, "should be text in quotes", "See reference/spec.md for this member.")
                elif k == "of" and not path.startswith("likeness/") and not (isinstance(x, str) or (isinstance(x, list) and all(isinstance(y, str) for y in x))):
                    R.err(here, "should name a quantity (or, for mul, a list of them)", "Write \"of\": \"speed\".")
                elif k in ("look", "zone", "through") and not (isinstance(x, list) and all(isinstance(y, str) for y in x)):
                    R.err(here, "should be a list of part ids", "Write [\"fan\", \"motor\"].")
                elif k in NUM_KEYS and not (isinstance(x, (int, float)) and not isinstance(x, bool)):
                    R.err(here, "should be a number", "Write a plain number.")
                else:
                    kinds(x, here)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                kinds(x, "%s/%d" % (path, i))
    kinds(d, "")
    # numbers so far out that no machine is drawn with them (they also make the drawing's outline endless)
    def big(v, path):
        if isinstance(v, bool):
            return
        if isinstance(v, (int, float)):
            if abs(v) > 1e5 or v != v:
                R.err(path, "%r is far outside any sensible range" % v, "Keep every number between -100000 and 100000; most are a few tens.")
        elif isinstance(v, dict):
            for k, x in v.items():
                big(x, "%s/%s" % (path, k) if path else str(k))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                big(x, "%s/%d" % (path, i) if path else str(i))
    big(d, "")
    return not R.errors


def radius_spec(R, C, path, v, s=None):
    """number, {wall, add}, or {between:[a, b], f, add}; returns a function of s, or None."""
    if is_num(v):
        if v < 0:
            R.err(path, "radius %r is negative" % v, "Radii are distances from the axis and must be 0 or more.")
        return lambda s_: v
    if isinstance(v, dict):
        if "wall" in v:
            check_keys(R, path, v, {"wall", "add"}, {"wall"})
            if v["wall"] not in C.walls:
                R.err(path + "/wall", "unknown wall '%s'" % v["wall"], "Use one of the walls you defined: %s." % ", ".join(sorted(C.walls)))
                return None
            if "add" in v:
                num(R, path + "/add", v["add"])
            add = v.get("add", 0) if is_num(v.get("add", 0)) else 0
            return lambda s_: interp(C.walls[v["wall"]], s_) + add
        if "between" in v:
            check_keys(R, path, v, {"between", "f", "add"}, {"between", "f"})
            b = v.get("between")
            if not (isinstance(b, list) and len(b) == 2 and all(x in C.walls for x in b)):
                R.err(path + "/between", "should name two walls", "Write between:[\"inner wall\", \"outer wall\"].")
                return None
            if not num(R, path + "/f", v.get("f"), 0, 1) or ("add" in v and not is_num(v["add"])):
                if "add" in v and not is_num(v["add"]):
                    R.err(path + "/add", "should be a number", "Write a plain number.")
                return None
            f, add = v.get("f", 0.5), v.get("add", 0)
            return lambda s_: interp(C.walls[b[0]], s_) + (interp(C.walls[b[1]], s_) - interp(C.walls[b[0]], s_)) * f + add
    R.err(path, "radius should be a number, {wall, add} or {between, f}", "See 'Radii' in reference/spec.md.")
    return None


def point3(R, C, path, v):
    if not (isinstance(v, list) and len(v) in (2, 3)):
        R.err(path, "a point should be [r, s, phi] (phi in degrees)", "Write it as [r, s, phi].")
        return None
    if not is_num(v[1]):
        R.err(path + "/1", "s should be a number", "Write the position along the axis.")
        return None
    if len(v) == 3 and not is_num(v[2]):
        R.err(path + "/2", "phi should be a number of degrees", "Write an angle round the axis.")
    elif len(v) == 3 and abs(v[2]) > 720:
        R.err(path + "/2", "phi %r is more than two turns round" % v[2], "Write an angle between -360 and 360.")
        return None
    f = radius_spec(R, C, path + "/0", v[0])
    return None if f is None else [f(v[1]), v[1], v[2] if len(v) == 3 and is_num(v[2]) else 0]


def loop_ok(R, path, loop, closed=True):
    if not isinstance(loop, list) or len(loop) < (3 if closed else 2):
        R.err(path, "a %s profile needs at least %d points" % ("closed" if closed else "open", 3 if closed else 2), "List the outline's corners in order.")
        return False
    for i, p in enumerate(loop):
        if not (isinstance(p, list) and len(p) in ((2, 3) if closed else (2,)) and all(is_num(x) for x in p)):
            R.err(path + "/%d" % i, "a profile point should be [r, s%s]" % (", smooth" if closed else ""), "Write [r, s] or [r, s, 1] (1 rounds the corner).")
            return False
        if p[0] < 0:
            R.err(path + "/%d" % i, "radius %r is negative" % p[0], "Profiles live in the half plane r >= 0.")
            return False
    if closed:
        a = sum(loop[i][0] * loop[(i+1) % len(loop)][1] - loop[(i+1) % len(loop)][0] * loop[i][1] for i in range(len(loop)))
        if abs(a) < 1e-6:
            R.err(path, "the profile encloses no area (it is open or folded flat)", "A revolve needs a closed outline; trace round the section and back.")
            return False
        n = len(loop)
        for i in range(n):
            for j in range(i + 1, n):
                if j == i or (j + 1) % n == i or j == i + 1:
                    continue
                if seg_cross(loop[i], loop[(i+1) % n], loop[j], loop[(j+1) % n]):
                    R.err(path, "the profile crosses itself (edges %d and %d)" % (i, j), "Trace the outline once round without crossing; put holes in 'holes'.")
                    return False
    return True


def seg_cross(a, b, c, d):
    o = lambda p, q, r: (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])
    d1, d2, d3, d4 = o(a, b, c), o(a, b, d), o(c, d, a), o(c, d, b)
    return ((d1 > 1e-12 and d2 < -1e-12) or (d1 < -1e-12 and d2 > 1e-12)) and ((d3 > 1e-12 and d4 < -1e-12) or (d3 < -1e-12 and d4 > 1e-12))


def mat_ok(R, C, path, m):
    if m not in C.materials:
        R.err(path, "unknown material '%s'" % m, "Use a material defined under materials, or a role: %s." % ", ".join(ROLES))


SHAPE_KEYS = {
    "revolve": ({"type", "name", "profile", "holes", "material", "materials", "faces", "outer", "layer", "segments", "spool", "whole", "vents", "windows", "inner", "swells", "curved"}, {"type", "profile"}),
    "lathe": ({"type", "name", "profile", "spline", "segments", "material", "paint", "spool"}, {"type", "profile", "material"}),
    "blades": ({"type", "name", "at", "count", "chord", "chordStep", "taper", "thickness", "thicknessRatio", "stagger", "camber", "sweep", "curve", "mesh", "foil",
                "hub", "tip", "follow", "phase", "spool", "cutWith", "material", "open"}, {"type", "at", "count", "chord", "thickness", "stagger", "hub", "tip", "material"}),
    "array": ({"type", "name", "count", "from", "to", "phase", "shapes", "material", "clip", "with", "spool", "merge"}, {"type", "count", "shapes", "material"}),
    "tube": ({"type", "name", "path", "radius", "segments", "sides", "material", "clip", "with", "clamps", "wound"}, {"type", "path", "radius", "material"}),
    "ring": ({"type", "name", "r", "s", "thickness", "material", "clip", "with"}, {"type", "r", "s", "thickness", "material"}),
    "box": ({"type", "name", "at", "size", "tilt", "turn", "offset", "material", "clip", "with", "spool", "anchor"}, {"type", "at", "size", "material"}),
    "cylinder": ({"type", "name", "at", "radius", "length", "sides", "axis", "tilt", "turn", "offset", "material", "clip", "with", "spool", "anchor"}, {"type", "at", "radius", "length", "material"}),
    "cone": ({"type", "name", "at", "radius", "length", "sides", "axis", "tilt", "turn", "offset", "material", "clip", "with", "spool", "anchor"}, {"type", "at", "radius", "length", "material"}),
    "sphere": ({"type", "name", "at", "radius", "sides", "tilt", "turn", "offset", "material", "clip", "with", "spool"}, {"type", "at", "radius", "material"}),
    "coil": ({"type", "name", "r", "from", "to", "turns", "wire", "phase", "sides", "material", "former", "clip", "with", "spool"}, {"type", "r", "from", "to", "turns", "wire", "material"}),
    "plate": ({"type", "name", "outline", "thickness", "plane", "phi", "s", "bevel", "material", "clip", "with", "spool"}, {"type", "outline", "thickness", "material"}),
    "loft": ({"type", "name", "sections", "thickness", "segments", "material", "clip", "with", "layer", "outer"}, {"type", "sections", "thickness", "material"}),
    "flame": ({"type", "name", "s", "r", "count", "outer", "inner", "phase", "by"}, {"type", "s", "r", "count", "outer", "inner"}),
    "spray": ({"type", "name", "s", "r", "count", "radius", "length", "phase", "by"}, {"type", "s", "r", "count", "radius", "length"}),
    "contents": ({"type", "name", "wall", "from", "level", "liquid", "motion", "by", "bubbles", "warm", "reverse", "layer", "gap", "pieces"}, {"type", "wall", "from", "level"}),
    "knife": ({"type", "name", "at", "count", "length", "chord", "thickness", "hub", "dihedral", "pitch", "phase", "material", "spool", "clip", "with"},
              {"type", "at", "count", "length", "chord", "thickness", "material"}),
    "toothed": ({"type", "name", "s", "r", "inner", "teeth", "depth", "thickness", "lobed", "material", "spool", "clip", "with"}, {"type", "s", "r", "teeth", "depth", "thickness", "material"}),
    "knob": ({"type", "name", "at", "radius", "length", "notches", "axis", "pointer", "tilt", "turn", "offset", "material", "clip", "with", "spool"}, {"type", "at", "radius", "length", "material"}),
    "spout": ({"type", "name", "at", "length", "width", "tilt", "turn", "offset", "material", "clip", "with"}, {"type", "at", "length", "width", "material"}),
    "handle": ({"type", "name", "path", "width", "depth", "material", "clip", "with"}, {"type", "path", "width", "material"}),
}
SHAPE_KEYS["port"] = (EX.PORT, {"type", "on", "s", "phi", "radius", "reach", "material"})
SHAPE_KEYS["cam"] = ({"type", "name", "link", "s", "thickness", "material"}, {"type", "link", "s", "thickness", "material"})
SHAPE_KEYS["roller"] = ({"type", "name", "link", "length", "material"}, {"type", "link", "length", "material"})
SHAPE_KEYS["gear"] = ({"type", "name", "link", "end", "s", "thickness", "inner", "material"}, {"type", "link", "end", "s", "thickness", "material"})
SHAPE_KEYS["chain"] = ({"type", "name", "link", "s", "width", "material"}, {"type", "link", "s", "width", "material"})
SHAPE_KEYS["charge"] = ({"type", "name", "link", "side", "r", "crown", "top", "bottom", "states", "valve", "by", "clip"}, {"type", "link", "r", "crown"})
SHAPE_KEYS["pool"] = ({"type", "name", "outer", "inner", "from", "to", "by", "liquid", "low", "high"}, {"type", "outer", "from", "to", "by"})
SHAPE_KEYS["spark"] = ({"type", "name", "at", "size", "by"}, {"type", "at", "size", "by"})
for k_ in MX.FRAMED[:12]:       # these may stand about another axis or ride a link
    SHAPE_KEYS[k_] = (SHAPE_KEYS[k_][0] | {"about", "rides"}, SHAPE_KEYS[k_][1])
for k_, more_ in (("revolve", {"clip", "scallop"}), ("tube", {"bore", "bundles", "tendon", "ends", "roll", "hugs", "sheath", "swells", "tied", "flesh"}), ("plate", {"holes"}), ("coil", {"squeeze", "at"})):
    SHAPE_KEYS[k_] = (SHAPE_KEYS[k_][0] | more_, SHAPE_KEYS[k_][1])
SHAPE_KEYS["tube"] = (SHAPE_KEYS["tube"][0] | {"trunk"}, SHAPE_KEYS["tube"][1])        # (the block of the body that a limb leaves: joint.py)
for k_, v_ in (*TI.NEW.items(), *BD.NEW.items()):
    SHAPE_KEYS[k_] = v_
SHAPE_KEYS["inlay"] = ({"type", "name", "of", "material", "clip"}, {"type", "name", "of", "material"})
SHAPE_KEYS["hollow"] = ({"type", "name", "of", "material", "clip"}, {"type", "name", "of", "material"})      # written out by the build (body.py)
for k_ in SHAPE_KEYS:
    if k_ not in ("flame", "spray", "charge", "spark", "pool", "hollow", "inlay", *TI.NEW, *BD.NEW):
        SHAPE_KEYS[k_] = (SHAPE_KEYS[k_][0] | {"loose"}, SHAPE_KEYS[k_][1])
LIQUID_LOOKS = ["water", "milk", "juice", "smoothie", "soup", "oil", "petrol", "coffee", "blood", "blood-blue", "lava", "none"]
MOTIONS = ["still", "vortex", "circulate", "boil", "drain"]
PIECE_KINDS = ["ice", "fruit", "berries", "beans", "grains", "nuts"]


def check_shape(R, C, path, sh, pid, extents):
    if not isinstance(sh, dict) or sh.get("type") not in SHAPE_TYPES:
        R.err(path + "/type", "unknown shape type %r" % (sh.get("type") if isinstance(sh, dict) else sh), "Use one of: %s." % ", ".join(SHAPE_TYPES))
        return
    t = sh["type"]
    if t == "solid":        # checked and worked out before (free.expand)
        if "name" in sh:
            if not isinstance(sh["name"], str) or not re.match(r"^[A-Za-z][A-Za-z0-9_-]*$", sh["name"]):
                R.err(path + "/name", "a shape name should be a short identifier", "Use letters, digits, - or _.")
            else:
                C.names.setdefault(sh["name"], []).append((t, sh))
        mat_ok(R, C, path + "/material", sh.get("material"))
        cuts = (C.d.get("cut") or {}).get("boxes") or {}
        for k, key in (("clip", "cut"), ("with", "with")):
            if k in sh and sh[k] not in cuts:
                R.err(path + "/" + key, "nothing called %r is cut away" % (sh[k],), "Name one of cut.boxes%s." % (": " + ", ".join(cuts) if cuts else ", for example \"cut\": {\"boxes\": {\"case\": {\"front\": 0}}}"))
        if "clip" in sh and "with" in sh:
            R.err(path + "/with", "a solid is either cut through (cut) or taken away whole (with)", "Keep one of them.")
        if "loose" in sh and not (isinstance(sh["loose"], str) and len(sh["loose"].split()) >= 3):
            R.err(path + "/loose", "loose says in a few words why this is really apart", "For example \"the paper lies in it, not fixed to it\".")
        return
    allowed, req = SHAPE_KEYS[t]
    if t in TI.NEW or t in ("body", "valve", "hollow", "inlay"):         # checked and worked out before (tissue.expand, body.expand)
        if isinstance(sh.get("name"), str):
            C.names.setdefault(sh["name"], []).append((t, sh))
        mat_ok(R, C, path + "/material", sh.get("material"))
        if t == "body" and "space" in C.d:
            for key, m in (("material", sh.get("material")), *[(k + "/material", sh[k].get("material")) for k in ("skin", "lining") if isinstance(sh.get(k), dict)]):
                v = (C.d.get("materials") or {}).get(m) if isinstance(m, str) and isinstance(C.d.get("materials"), dict) else None
                if (v.get("role") if isinstance(v, dict) else v if isinstance(v, str) else m) == "oil":
                    R.warn("%s/%s" % (path, key), "`oil` is thick amber, for oil that stands in a machine: as a coat it paints all that it covers brown", "For a film between two bones write `jelly`, which lets them show through; for fat `fat`.")
        for q in (sh.get("lining"), sh.get("skin"), sh.get("cords"), sh.get("ring"), *[r for h in sh.get("hollows") or [] for r in h.get("ridges") or []]):
            if isinstance(q, dict) and "material" in q:
                mat_ok(R, C, path + "/material", q["material"])
        for k in (sh.get("by") or []) + ([sh["wave"][q] for q in ("by", "strength") if q in sh["wave"]] if isinstance(sh.get("wave"), dict) else []) if t == "body" else [sh.get("by")] + ([sh["moves"]["by"]] if "moves" in sh else []) if t == "valve" else []:
            if k not in C.quantities:
                R.err(path + ("/by" if t == "valve" else "/limbs"), "unknown quantity %r" % (k,), "Name a quantity from motion.quantities: at 0 a limb is as written and a valve shut, at 1 it has its second shape and stands open.")
        if t == "body":
            for l in BD.solid(C.d, sh).limbs:
                extents += [(q[0][1] + e * max(q[1], q[3]), math.hypot(q[0][0], q[0][2]) + max(q[1], q[3])) for q in l.C for e in (-1, 1)]
        if isinstance(sh.get("swells"), dict) and sh["swells"].get("by") not in C.quantities:
            R.err(path + "/swells/by", "unknown quantity %r" % (sh["swells"].get("by"),), "Name the quantity of the shape they are tied to.")
        return
    check_keys(R, path, sh, allowed, req)
    if any(k in sh for k in ("about", "rides")) or isinstance(sh.get("spool"), str) and isinstance(C.d.get("spools"), dict) and isinstance(C.d["spools"].get(sh["spool"]), dict) and "axis" in C.d["spools"][sh["spool"]]:
        extents = []        # measured about its own axis: the machine's size is taken when everything stands in its place
    if t == "pool":
        if isinstance(sh.get("name"), str):
            C.names.setdefault(sh["name"], []).append((t, sh))
        pool(R, C, path, sh)
        return
    if t in ("cam", "gear", "chain", "roller", "charge", "spark"):
        if isinstance(sh.get("name"), str):
            C.names.setdefault(sh["name"], []).append((t, sh))
        off_axis(R, C, path, sh, t)
        return
    if "name" in sh:
        if not isinstance(sh["name"], str) or not re.match(r"^[A-Za-z][A-Za-z0-9_-]*$", sh["name"]):
            R.err(path + "/name", "a shape name should be a short identifier", "Use letters, digits, - or _.")
        else:
            C.names.setdefault(sh["name"], []).append((t, sh))
    if "spool" in sh and sh["spool"] not in C.spools:
        R.err(path + "/spool", "unknown spool '%s'" % sh["spool"], "Define it under spools, or remove spool.")
    if "loose" in sh and not (isinstance(sh["loose"], str) and len(sh["loose"].split()) >= 3):
        R.err(path + "/loose", "loose says in a few words why this is really apart from the machine", "For example \"the lid is shown lifted off\". Anything that belongs to the machine must touch it instead.")
    if "with" in sh and "clip" in sh:
        R.err(path + "/with", "a piece is either cut through by a layer's wedge (clip) or taken away whole with it (with)", "Keep one of them.")
    if "vents" in sh:
        v = sh["vents"]
        if check_keys(R, path + "/vents", v, {"phi", "s", "count", "open", "run"}, {"phi", "s"}):
            for k in ("phi", "s"):
                if numlist(R, path + "/vents/" + k, v.get(k), 2) and v[k][0] >= v[k][1]:
                    R.err(path + "/vents/" + k, "runs from the smaller value to the larger", "Write [from, to].")
            if "count" in v:
                num(R, path + "/vents/count", v["count"], 1, 24, True)
            if "open" in v:
                num(R, path + "/vents/open", v["open"], 0.2, 0.85)
            if v.get("run", "round") not in ("round", "axial"):
                R.err(path + "/vents/run", "slots run \"round\" the body or \"axial\" along it", "Pick one.")
    for key in ("layer", "cutWith", "clip", "with"):
        if key in sh and sh[key] not in C.layers and not ((t == "contents" or "space" in C.d) and sh[key] in ((C.d.get("cut") or {}).get("boxes") or {})):
            R.err(path + "/" + key, "unknown cut layer '%s'" % sh[key], "Use a layer from cut.layers: %s." % ", ".join(sorted(C.layers)))
    if "material" in sh:
        mat_ok(R, C, path + "/material", sh["material"])
    if t == "revolve":
        mats = sh.get("materials") or ([sh["material"]] if "material" in sh else None)
        if not mats:
            R.err(path, "a revolve needs material or materials", "Name its material.")
            mats = []
        if "materials" in sh:
            if not isinstance(sh["materials"], list) or not (1 <= len(sh["materials"]) <= 4):
                R.err(path + "/materials", "should list 1 to 4 materials", "Name the surfaces' materials in order.")
            else:
                for i, m in enumerate(sh["materials"]):
                    mat_ok(R, C, path + "/materials/%d" % i, m)
        loops = [sh.get("profile")] + list(sh.get("holes") or [])
        ok = all(loop_ok(R, path + ("/profile" if i == 0 else "/holes/%d" % (i - 1)), l) for i, l in enumerate(loops))
        if ok:
            for l in loops:
                for p in l:
                    extents.append((p[1], p[0]))
            for i, f in enumerate(sh.get("faces") or []):
                fp = path + "/faces/%d" % i
                if not (isinstance(f, list) and len(f) == 4 and all(isinstance(x, int) and not isinstance(x, bool) for x in f)):
                    R.err(fp, "a face range is [loop, first segment, last segment, material index]", "Write four whole numbers.")
                    continue
                if not (0 <= f[0] < len(loops)) or not (0 <= f[1] <= f[2] < len(loops[f[0]])) or not (0 <= f[3] < len(mats)):
                    R.err(fp, "face range %r is outside the profile or the materials list" % f, "Segment i runs from point i to point i+1 of that loop.")
        if "segments" in sh:
            num(R, path + "/segments", sh["segments"], 8, 360, True)
        if "swells" in sh:
            SF.check_swells(R, C, path, sh, check_keys, lambda R_, p_, l_: loop_ok(R_, p_, l_))
            for q in (sh["swells"].get("to") or []) if ok and isinstance(sh["swells"], dict) and isinstance(sh["swells"].get("to"), list) else []:
                if isinstance(q, list) and len(q) > 1 and is_num(q[0]) and is_num(q[1]):
                    extents.append((q[1], q[0]))
        if sh.get("whole") and sh.get("layer"):
            R.err(path, "a whole revolve is not cut, so it takes no layer", "Remove layer or whole.")
        if "windows" in sh:
            WN.check(R, path, sh, lambda R_, p_, o_, a_, b_: check_keys(R_, p_, o_, a_, b_), is_num)
        elif not sh.get("whole") and not sh.get("layer"):
            R.err(path + "/layer", "a revolve is cut open by a layer", "Name its cut layer, or set whole:true for a part that is never cut.")
    elif t == "lathe":
        if loop_ok(R, path + "/profile", [p[:2] if isinstance(p, list) else p for p in sh.get("profile", [])] if isinstance(sh.get("profile"), list) else None, closed=False):
            for p in sh["profile"]:
                extents.append((p[1], p[0]))
        if "segments" in sh:
            numlist(R, path + "/segments", sh["segments"], 2, 1, 400)
        pt = sh.get("paint")
        if pt is not None and check_keys(R, path + "/paint", pt, {"count", "turns", "span", "until", "share", "material"}, {"share", "material"}):
            num(R, path + "/paint/share", pt.get("share"), 0, 1)
            mat_ok(R, C, path + "/paint/material", pt.get("material"))
    elif t == "blades":
        at = sh.get("at")
        ats = at if isinstance(at, list) else [at]
        if not ats or not all(is_num(a) for a in ats):
            R.err(path + "/at", "should be the row's position s, or a list of them", "Write at: 5.3 or at: [8.9, 10.1].")
            return
        num(R, path + "/count", sh.get("count"), 2, 160, True)
        ch = sh.get("chord")
        if isinstance(ch, list):
            numlist(R, path + "/chord", ch, 2, 0.001)
        else:
            num(R, path + "/chord", ch, 0.001)
        th = sh.get("thickness")
        if isinstance(th, list):
            numlist(R, path + "/thickness", th, 2, 0.0001)
        else:
            num(R, path + "/thickness", th, 0.0001)
        numlist(R, path + "/stagger", sh.get("stagger"), 2, -89, 89)
        if "curve" in sh:
            num(R, path + "/curve", sh["curve"], -120, 120)
        if "mesh" in sh:
            numlist(R, path + "/mesh", sh["mesh"], 2, 1, 16)
        if "spool" in sh and "cutWith" in sh:
            R.err(path, "a row is either turning (spool) or fixed and cut with a layer (cutWith), not both", "Remove one of them.")
        if "open" in sh and (sh["open"] is not True or "spool" not in sh):
            R.err(path + "/open", "open is true, on a row that turns", "Blades with no casing round them: write \"open\": true and their \"spool\". Leave it out for a row inside a casing.")
        hub = radius_spec(R, C, path + "/hub", sh.get("hub"))
        tip = radius_spec(R, C, path + "/tip", sh.get("tip"))
        if hub and tip:
            for a in ats:
                h, t_ = hub(a), tip(a)
                if h <= 0 or t_ <= h:
                    R.err(path + "/at", "at s = %g the blade root (%.3g) is not inside its tip (%.3g)" % (a, h, t_), "Check the hub and tip walls at that position; the tip must be outside the root.")
                    continue
                # a root that follows its wall does so over the whole width of the blade, not only at the row's middle
                ch, st = sh.get("chord"), sh.get("stagger")
                if sh.get("follow") is False or not isinstance(st, list) or not all(is_num(x) for x in st):
                    continue
                c0 = ch[0] if isinstance(ch, list) and ch else ch
                if not is_num(c0):
                    continue
                half = 0.5 * c0 * math.cos(math.radians(st[0]))
                for j in range(-4, 5):
                    x = a + half * j / 4
                    if hub(x) >= tip(x):
                        R.err(path + "/hub", "at s = %.3g, still under the blades of the row at s = %g, the root (%.3g) is not inside the tip (%.3g)" % (x, a, hub(x), tip(x)), "Check the points of the hub wall there; one may be typed far too large.")
                        break
            C.rows.append((path, ats, hub, tip, sh))
    elif t == "array":
        num(R, path + "/count", sh.get("count"), 1, 400, True)
        for k in ("from", "to", "phase"):
            if k in sh:
                num(R, path + "/" + k, sh[k], -720, 720)
        if not isinstance(sh.get("shapes"), list) or not (1 <= len(sh["shapes"]) <= 6):
            R.err(path + "/shapes", "should list 1 to 6 small shapes", "Each is {shape, at:[r, s], ...}.")
        else:
            for i, d in enumerate(sh["shapes"]):
                dp = path + "/shapes/%d" % i
                if not check_keys(R, dp, d, {"shape", "at", "size", "radius", "length", "sides", "axis", "tilt", "turn", "offset", "anchor"}, {"shape", "at"}):
                    continue
                if d.get("shape") not in ("box", "cylinder", "cone", "sphere"):
                    R.err(dp + "/shape", "unknown small shape %r" % d.get("shape"), "Use box, cylinder, cone or sphere.")
                small_shape(R, C, dp, d)
    elif t == "tube":
        p = sh.get("path")
        if isinstance(p, list):
            if len(p) < 2:
                R.err(path + "/path", "a tube needs at least two points", "List its path as [r, s, phi] points.")
            pts = [point3(R, C, path + "/path/%d" % i, q) for i, q in enumerate(p)]
            pts = [q for q in pts if q]
            if len(pts) >= 2 and max(math.dist(pts[0], q) for q in pts[1:]) < 1e-6:
                R.err(path + "/path", "the tube's path has no length", "Give points that are apart.")
        elif isinstance(p, dict):
            check_keys(R, path + "/path", p, {"along", "lift", "from", "to", "step", "phi", "under"}, {"along", "from", "to", "step", "phi"})
            for k in ("from", "to", "phi", "lift"):
                if k in p:
                    num(R, path + "/path/" + k, p[k])
            if p.get("along") not in C.walls:
                R.err(path + "/path/along", "unknown wall %r" % p.get("along"), "Name a wall the tube runs along.")
            if is_num(p.get("from")) and is_num(p.get("to")) and p["to"] <= p["from"]:
                R.err(path + "/path", "the run's 'to' must be after its 'from'", "Swap them.")
            num(R, path + "/path/step", p.get("step"), 0.01)
            if "under" in p:
                radius_spec(R, C, path + "/path/under", p["under"])
        else:
            R.err(path + "/path", "should be a list of points or {along, from, to, step, phi}", "See 'tube' in reference/spec.md.")
        if "flesh" in sh and "space" not in C.d:
            R.err(path + "/flesh", "the outside of a limb is drawn in a file placed by x, y and z", "py scripts/start.py joint subject.json shows one.")
            return
        if not SF.check_limb(R, path, sh):
            return
        if "swells" in sh and sh["swells"]["by"] not in C.quantities:
            R.err(path + "/swells/by", "unknown quantity %r" % (sh["swells"]["by"],), "Name a quantity: at 0 the limb has its `radius`, at 1 the second list.")
        num(R, path + "/radius", sh.get("radius"), 0.001)
        if "bore" in sh and num(R, path + "/bore", sh["bore"], 0.001) and is_num(sh.get("radius")) and "radii" not in sh and sh["bore"] >= 0.97 * sh["radius"]:
            R.err(path + "/bore", "the bore (radius %g) leaves no wall in a pipe of radius %g" % (sh["bore"], sh["radius"]), "Make it about %.2f." % (0.8 * sh["radius"]))
        if "clamps" in sh:
            check_keys(R, path + "/clamps", sh["clamps"], {"every", "material", "fittings"}, {"every"})
            num(R, path + "/clamps/every", sh["clamps"].get("every"), 0.05)
    elif t == "ring":
        radius_spec(R, C, path + "/r", sh.get("r"))
        num(R, path + "/s", sh.get("s"))
        num(R, path + "/thickness", sh.get("thickness"), 0.001)
    elif t in ("box", "cylinder", "cone", "sphere"):
        d = dict(sh); d["shape"] = t
        small_shape(R, C, path, d)
    elif t == "flame":
        num(R, path + "/count", sh.get("count"), 1, 80, True)
        numlist(R, path + "/outer", sh.get("outer"), 3, 0.001)
        numlist(R, path + "/inner", sh.get("inner"), 3, 0.001)
    elif t == "spray":
        num(R, path + "/count", sh.get("count"), 1, 80, True)
        num(R, path + "/radius", sh.get("radius"), 0.001)
        num(R, path + "/length", sh.get("length"), 0.001)
    if t == "tube" and sh.get("clip") and "space" in C.d:
        box, thin, p = (((C.d.get("cut") or {}).get("boxes") or {}).get(sh["clip"])), sh.get("radius"), sh.get("path")
        if isinstance(box, dict) and "lo" in box and is_num(thin) and isinstance(p, list) and len(p) > 1 and all(isinstance(q, list) and len(q) == 3 and all(is_num(x) for x in q) for q in p):
            line, r_ = [OL.loc(*q) for q in p], max([thin] + [x for x in sh.get("radii") or [] if is_num(x)])
            wider = lambda e: {"lo": [None if x is None else x - e for x in box["lo"]], "hi": [None if x is None else x + e for x in box["hi"]]}
            clear = lambda q: 1 if SO.taken(q, wider(-r_)) else 0 if not SO.taken(q, wider(r_)) else None         # (a tube that lies in the cut's own plane is cut along its length: right as it is)
            on = [v for a, b in zip(line, line[1:]) for q in [tuple(a[k] + (b[k] - a[k]) * i / 8 for k in range(3)) for i in range(8)] for v in [clear(q)] if v is not None]
            if sum(a != b for a, b in zip(on, on[1:])) > 1:
                R.warn(path + "/cut", "the thin tube '%s' goes in and out of the box '%s', so the open view shows only loose pieces of it" % (sh.get("name", "it"), sh["clip"]), "Leave `cut` out: then it stays whole and runs over the cut face.")
    elif t in ("tube", "coil") and sh.get("clip"):
        thin = sh.get("radius") if t == "tube" else sh.get("wire")
        p = sh.get("path")
        phis = [q[2] for q in p if isinstance(q, list) and len(q) == 3 and is_num(q[2])] if isinstance(p, list) else []
        winds = t == "coil" or (len(phis) > 1 and max(phis) - min(phis) > 90)   # it goes round the axis, so the wedge chops it
        if winds and is_num(thin) and thin < 0.4:
            R.warn(path + "/clip", "a thin %s cut by the '%s' wedge shows as loose short arcs" % (t, sh["clip"]),
                   "Leave clip out: pieces that are not turned shapes stay whole unless they name a clip layer.")
    if t == "contents" and C.d.get("orientation") != "upright":
        R.err(path + "/type", "`contents` stand in a vessel that stands, and this thing is laid along its axis: the liquid would lie on its side", (
              "Leave \"orientation\" out, or write \"upright\". If it has to lie, draw the liquid as a solid that stands where it belongs: {\"type\": \"solid\", \"form\": \"turned\" (or \"box\"), \"material\": \"water\"}."
              if "space" in C.d else "Write \"orientation\": \"upright\"; in a tank of a machine that lies down water is a `pool`."))
    if t == "contents":
        if sh.get("wall") not in C.walls:
            R.err(path + "/wall", "contents fill up to a wall: name one from walls", "Trace the inside of the jar or tank as a wall and name it here.")
        num(R, path + "/from", sh.get("from"))
        lv = sh.get("level")
        if isinstance(lv, dict):
            if check_keys(R, path + "/level", lv, {"by", "from", "to"}, {"by", "from", "to"}):
                if lv.get("by") not in C.quantities:
                    R.err(path + "/level/by", "unknown quantity %r" % lv.get("by"), "Name the quantity that fills or drains it (0 empty .. 1 full).")
                num(R, path + "/level/from", lv.get("from")); num(R, path + "/level/to", lv.get("to"))
        elif num(R, path + "/level", lv) and is_num(sh.get("from")) and lv <= sh["from"]:
            R.err(path + "/level", "the level is below the bottom (from)", "The level is the height of the surface; make it larger than from.")
        wt = C.walls[sh["wall"]] if isinstance(sh.get("wall"), str) and sh["wall"] in C.walls else None
        if wt:
            s_lo, s_hi = min(q[0] for q in wt), max(q[0] for q in wt)
            lvls = [lv] if is_num(lv) else ([lv.get("from"), lv.get("to")] if isinstance(lv, dict) else [])
            for x in [sh.get("from")] + lvls:
                if is_num(x) and not (s_lo - 1e-6 <= x <= s_hi + 1e-6):
                    R.err(path + "/level", "the contents reach s = %g, outside the wall '%s' (s %g to %g)" % (x, sh["wall"], s_lo, s_hi),
                          "Keep from and level inside the wall that holds them.")
                    break
        if sh.get("liquid", "water") not in LIQUID_LOOKS:
            R.err(path + "/liquid", "liquid is one of %s" % ", ".join(LIQUID_LOOKS), "none: only loose pieces (beans, grains), no liquid.")
        mv = sh.get("motion", "still")
        mvl = mv if isinstance(mv, list) else [mv]
        if not mvl or not all(isinstance(x, str) and x in MOTIONS for x in mvl):
            R.err(path + "/motion", "motion is one of %s, or a list of them (a blender both stirs and circulates)" % ", ".join(MOTIONS), "vortex: stirred round with a dip in the middle; circulate: up the wall and down the middle.")
        if any(x not in ("still", "drain") for x in mvl if isinstance(x, str)) and sh.get("by") not in C.quantities:
            R.err(path + "/by", "a moving liquid needs a quantity that sets how hard it moves", "Write \"by\": \"speed\" (0 still .. 1 full).")
        if "layer" in sh and sh["layer"] not in C.layers and sh["layer"] not in ((C.d.get("cut") or {}).get("boxes") or {}):
            R.err(path + "/layer", "unknown cut layer %r" % sh["layer"], "Name the layer of the jar it is in, so the cut opens it too.")
        for k_, what in (("bubbles", "how hard it boils (bubbles rise from the bottom, steam above)"), ("warm", "how warm it is (the liquid takes a warm tint)")):
            if k_ in sh and sh[k_] not in C.quantities:
                R.err(path + "/" + k_, "unknown quantity %r" % sh[k_], "Name the quantity for %s, 0..1." % what)
        if "bubbles" in sh and "boil" not in mvl:
            R.err(path + "/bubbles", "bubbles go with the boil motion", "Add \"boil\" to motion, or leave bubbles out.")
        pc = sh.get("pieces")
        if pc is not None and check_keys(R, path + "/pieces", pc, {"kind", "count", "size", "chop"}, {"kind"}):
            if pc.get("kind") not in PIECE_KINDS:
                R.err(path + "/pieces/kind", "pieces are one of %s" % ", ".join(PIECE_KINDS), "Pick what is in the jar.")
            if "count" in pc:
                num(R, path + "/pieces/count", pc["count"], 1, 200, True)
            if "size" in pc:
                num(R, path + "/pieces/size", pc["size"], 0.001)
            if "chop" in pc and pc["chop"] not in C.quantities:
                R.err(path + "/pieces/chop", "unknown quantity %r" % pc["chop"], "Name the quantity that chops the pieces smaller (0 whole .. 1 fine).")
        if is_num(sh.get("from")) and sh.get("wall") in C.walls:
            top = lv if is_num(lv) else max(lv.get("from", 0), lv.get("to", 0)) if isinstance(lv, dict) and is_num(lv.get("from")) and is_num(lv.get("to")) else sh["from"]
            extents.append((sh["from"], interp(C.walls[sh["wall"]], sh["from"])))
            extents.append((top, interp(C.walls[sh["wall"]], top)))
    if t == "knife":
        num(R, path + "/at", sh.get("at")); num(R, path + "/count", sh.get("count"), 1, 12, True)
        num(R, path + "/length", sh.get("length"), 0.001); num(R, path + "/chord", sh.get("chord"), 0.001); num(R, path + "/thickness", sh.get("thickness"), 0.0001)
        if "dihedral" in sh:
            numlist(R, path + "/dihedral", sh["dihedral"], None, -70, 70)
        if "pitch" in sh:
            num(R, path + "/pitch", sh["pitch"], -70, 70)
        if is_num(sh.get("at")) and is_num(sh.get("length")):
            extents.append((sh["at"], sh["length"]))
    if t == "toothed":
        num(R, path + "/s", sh.get("s")); num(R, path + "/r", sh.get("r"), 0.001); num(R, path + "/teeth", sh.get("teeth"), 3, 120, True)
        num(R, path + "/thickness", sh.get("thickness"), 0.001)
        if num(R, path + "/depth", sh.get("depth"), 0.001) and is_num(sh.get("r")) and sh["depth"] >= sh["r"]:
            R.err(path + "/depth", "the teeth are deeper than the ring", "Make depth smaller than r.")
        if "inner" in sh and num(R, path + "/inner", sh["inner"], 0) and is_num(sh.get("r")) and is_num(sh.get("depth")) and sh["inner"] >= sh["r"] - sh["depth"]:
            R.err(path + "/inner", "the hole reaches the teeth", "Make inner smaller than r - depth.")
        if is_num(sh.get("s")) and is_num(sh.get("r")):
            extents.append((sh["s"], sh["r"]))
    if t in ("knob", "spout"):
        small_shape(R, C, path, dict(sh, shape="cylinder", radius=sh.get("radius", (sh.get("width") or 0) / 2 if is_num(sh.get("width")) else None)))
        if t == "knob" and "notches" in sh:
            num(R, path + "/notches", sh["notches"], 0, 60, True)
        if t == "spout":
            num(R, path + "/width", sh.get("width"), 0.001)
    if t == "handle":
        pts = sh.get("path")
        if not (isinstance(pts, list) and len(pts) >= 2):
            R.err(path + "/path", "a handle follows at least two points", "List [r, s, phi] points from where it leaves the body to where it joins it again.")
        else:
            for i, q in enumerate(pts):
                v = point3(R, C, path + "/path/%d" % i, q)
                if v:
                    extents.append((v[1], v[0]))
        num(R, path + "/width", sh.get("width"), 0.001)
        if "depth" in sh:
            num(R, path + "/depth", sh["depth"], 0.001)
    if t == "coil":
        radius_spec(R, C, path + "/r", sh.get("r"))
        num(R, path + "/from", sh.get("from")); num(R, path + "/to", sh.get("to"))
        if is_num(sh.get("from")) and is_num(sh.get("to")) and sh["to"] <= sh["from"]:
            R.err(path + "/to", "a coil runs from 'from' to a larger 'to'", "Swap them.")
        num(R, path + "/turns", sh.get("turns"), 0.5, 200)
        num(R, path + "/wire", sh.get("wire"), 0.001)
        if "at" in sh:
            numlist(R, path + "/at", sh["at"], 2)
            if "former" in sh:
                R.err(path + "/former", "a coil beside the axis has no former", "Draw what it is wound on as a cylinder or a plate.")
        if "squeeze" in sh and sh["squeeze"] in C.moving:
            mv = next(p["move"] for p in C.d["parts"] if p.get("id") == sh["squeeze"])
            if mv.get("turn") or not (isinstance(mv.get("shift"), list) and len(mv["shift"]) == 2 and all(is_num(v) for v in mv["shift"])) or abs(mv["shift"][0]) > 1e-9 or abs(mv["shift"][1]) < 1e-9:
                R.err(path + "/squeeze", "'%s' does not move straight along the spring" % sh["squeeze"], "Write a solid: {\"type\": \"solid\", \"form\": \"spring\", \"from\": [x, y, z], \"to\": [x, y, z], ..., \"ends\": {\"to\": \"%s\"}}; that end then goes with the part, whichever way it moves." % sh["squeeze"] if "space" in C.d else "A spring follows a part whose move is a \"shift\" of [0, how far along s], without a turn.")
        elif "squeeze" in sh and "axes" not in C.d:
            R.err(path + "/squeeze", "a spring is squeezed by a part with \"move\"; %r is none" % (sh["squeeze"],), "Name the part that holds one of its ends.")
        if "former" in sh and check_keys(R, path + "/former", sh["former"], {"kind", "material", "thickness", "margin"}, {"kind"}):
            if sh["former"].get("kind") not in ("cross", "tube"):
                R.err(path + "/former/kind", "a former is a cross (two flat plates) or a tube", "Pick cross or tube.")
            if "material" in sh["former"]:
                mat_ok(R, C, path + "/former/material", sh["former"]["material"])
    elif t == "plate":
        o = sh.get("outline")
        if not (isinstance(o, list) and len(o) >= 3 and all(isinstance(q, list) and len(q) == 2 and all(is_num(x) for x in q) for q in o)):
            R.err(path + "/outline", "a plate's outline is a list of at least three [u, v] points", "In the side plane u is s and v is r.")
        else:
            a = sum(o[i][0] * o[(i + 1) % len(o)][1] - o[(i + 1) % len(o)][0] * o[i][1] for i in range(len(o)))
            if abs(a) < 1e-6:
                R.err(path + "/outline", "the outline encloses no area", "Trace the plate's edge once round.")
            elif any(seg_cross(o[i], o[(i + 1) % len(o)], o[j], o[(j + 1) % len(o)]) for i in range(len(o)) for j in range(i + 2, len(o)) if not (i == 0 and j == len(o) - 1)):
                R.err(path + "/outline", "the outline crosses itself", "Trace the plate's edge once round without crossing.")
        num(R, path + "/thickness", sh.get("thickness"), 0.001)
        for k in ("phi", "s"):
            if k in sh:
                num(R, path + "/" + k, sh[k])
        if sh.get("plane", "side") not in ("side", "cross"):
            R.err(path + "/plane", "plane is side or cross", "side: drawn in (s, r) through the axis; cross: drawn across the axis at s.")
        for j, h in enumerate(sh["holes"] if isinstance(sh.get("holes"), list) else [None] if "holes" in sh else []):
            if not (isinstance(h, list) and len(h) >= 3 and all(isinstance(q, list) and len(q) == 2 and all(is_num(x) for x in q) for q in h)):
                R.err(path + "/holes/%d" % j, "a hole is an outline inside the plate's: at least three [u, v] points, or one arc of 360 degrees", "Write [[\"arc\", u, v, radius, 0, 360]].")
                sh["holes"] = []
                break
            if isinstance(o, list) and len(o) >= 3 and all(isinstance(q, list) and len(q) == 2 for q in o) and not all(SO.poly_in(o, q[0], q[1]) for q in h):
                R.err(path + "/holes/%d" % j, "the hole reaches past the plate's edge", "Keep every hole inside the outline; a gap in the edge belongs to the outline itself.")
        if "bevel" in sh and is_num(sh.get("thickness")):
            num(R, path + "/bevel", sh["bevel"], 0, sh["thickness"] / 2)
    elif t == "loft":
        st = sh.get("sections")
        if not (isinstance(st, list) and len(st) >= 2):
            R.err(path + "/sections", "a loft needs at least two sections", "Give {s, w, h, round} stations along the axis.")
        else:
            for i, q in enumerate(st):
                qp = path + "/sections/%d" % i
                if check_keys(R, qp, q, {"s", "w", "h", "round"}, {"s", "w", "h"}):
                    num(R, qp + "/w", q.get("w"), 0.001); num(R, qp + "/h", q.get("h"), 0.001)
                    if "round" in q:
                        num(R, qp + "/round", q["round"], 0, 1)
                    if is_num(q.get("w")) and is_num(q.get("h")) and is_num(sh.get("thickness")) and min(q["w"], q["h"]) <= sh["thickness"]:
                        R.err(qp, "the section is thinner than the wall thickness", "Make w and h larger than thickness.")
                    if i and isinstance(st[i - 1], dict) and is_num(q.get("s")) and is_num(st[i - 1].get("s")) and q["s"] <= st[i - 1]["s"]:
                        R.err(qp + "/s", "sections must go along the axis in order", "Give rising s values.")
            for q in st:
                if isinstance(q, dict) and all(is_num(q.get(k)) for k in ("s", "w", "h")):
                    extents.append((q["s"], max(q["w"], q["h"])))
        num(R, path + "/thickness", sh.get("thickness"), 0.001)
    for k in ("tilt", "turn"):
        if k in sh:
            num(R, path + "/" + k, sh[k], -180, 180)
    if t in ("flame", "spray") and "by" in sh and sh["by"] not in C.quantities:
        R.err(path + "/by", "unknown quantity '%s'" % sh["by"], "Name a quantity from motion.quantities.")


_COLOURS = {}


def colour_of(role):
    """(hue in degrees, saturation, lightness) of a role, read from the page's own table"""
    if not _COLOURS:
        import colorsys
        js = (pathlib.Path(__file__).resolve().parent.parent / "assets" / "runtime" / "player-1.js").read_text(encoding="utf-8")
        for k, c in re.findall(r"'([a-z-]+)':\{c:'#([0-9a-f]{6})'", js):
            h, l, s = colorsys.rgb_to_hls(*[int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)])
            _COLOURS[k] = (360 * h, s * (1 - abs(2 * l - 1)), l)
    return _COLOURS.get(role, (0.0, 0.0, 0.5))


def turning_colour(R, C, path, v):
    """a material that turns into another: a tint that deepens or fades, never a signal"""
    a, b = v.get("role"), v.get("becomes")
    if b not in ROLES or b == a:
        R.err(path + "/becomes", "should be the role it turns into, not %r" % (b,), "For example \"role\": \"bread\", \"becomes\": \"toast\", \"by\": \"brown\".")
    elif "hot-wire" in (a, b):
        R.err(path + "/becomes", "what glows is not painted to glow", "Make it a \"hot-wire\" and name the heat in motion.glow.by.")
    elif {a, b} & OL.CLEAR:
        R.err(path + "/becomes", "a see-through material keeps its colour", "What changes is what it holds: a liquid warms with \"warm\".")
    elif a in ROLES:
        (h1, c1, _), (h2, c2, _) = colour_of(a), colour_of(b)
        apart = abs((h1 - h2 + 180) % 360 - 180)
        if min(c1, c2) > 0.12 and apart > 50:
            R.err(path + "/becomes", "'%s' into '%s' is a jump to another colour (%d degrees round the colour circle), like a signal lamp" % (a, b, apart), "Let one colour deepen or fade: bread into toast, brass into copper, a paint into its darker or greyer neighbour.")
    if v.get("by") not in C.quantities or v.get("by") == "drive":
        R.err(path + "/by", "should name the quantity it follows, not %r" % (v.get("by"),), "Something that really changes the material, and that rises from 0 to 1: heat, time in the heat, charge. Show it on a gauge if you can.")


def pool(R, C, path, sh):
    """water in a tank of a machine that lies down"""
    if C.d.get("orientation") == "upright":
        R.err(path + "/type", "a pool lies in a machine that lies down", "In a standing machine a liquid is \"contents\".")
    ok = num(R, path + "/from", sh.get("from")) & num(R, path + "/to", sh.get("to"))
    if ok and not sh["from"] < sh["to"]:
        R.err(path + "/to", "the tank ends before it starts", "from is the smaller s.")
        ok = False
    for k in ("outer", "inner"):
        if k in sh and not (isinstance(sh[k], str) and sh[k] in C.walls or is_num(sh[k]) and sh[k] >= 0):
            R.err("%s/%s" % (path, k), "should be a wall's name or a radius, not %r" % (sh[k],), "outer is the tank's outside, inner what stands in its middle (a hull, a tube): names from walls.")
            ok = False
    for k in ("low", "high"):
        if k in sh:
            ok = num(R, path + "/" + k, sh[k]) and ok
    if ok and not sh.get("low", -1e9) < sh.get("high", 1e9):
        R.err(path + "/high", "the full level is below the empty one", "Heights above the axis: low when empty, high when full.")
    if ok:
        F = OL.Frame({"walls": C.d.get("walls"), "parts": []})
        rad = lambda x, s: 0.0 if x is None else F.radius(x if not isinstance(x, str) else {"wall": x}, s)
        if any(rad(sh["outer"], s) <= rad(sh.get("inner"), s) for s in [sh["from"] + (sh["to"] - sh["from"]) * (i + 0.5) / 12 for i in range(12)]):
            R.err(path + "/inner", "the tank has no room: its inner wall reaches its outer one", "Keep inner below outer all along.")
    if sh.get("by") not in C.quantities:
        R.err(path + "/by", "unknown quantity %r" % (sh.get("by"),), "A quantity that is 0 when the tank is empty and 1 when it is full.")
    if sh.get("liquid", "water") not in LIQUID_LOOKS or sh.get("liquid") == "none":
        R.err(path + "/liquid", "unknown liquid %r" % (sh.get("liquid"),), "One of: %s." % ", ".join(q for q in LIQUID_LOOKS if q != "none"))


def off_axis(R, C, path, sh, t):
    """the shapes that exist only as part of a link"""
    if t == "charge" and "axes" not in C.d:
        hand_charge(R, C, path, sh)
        return
    if "axes" not in C.d:
        R.err(path + "/type", "a %s belongs to a machine with axes and links" % t, "See 'Machines with more than one axis' in reference/spec.md.")
        return
    if "material" in sh:
        mat_ok(R, C, path + "/material", sh["material"])
    for k, lo in (("thickness", 1e-3), ("width", 1e-3), ("length", 1e-3), ("size", 1e-3), ("r", 1e-3), ("inner", 0)):
        if k in sh:
            num(R, path + "/" + k, sh[k], lo)
    for k in ("s", "crown", "top", "bottom"):
        if k in sh:
            num(R, path + "/" + k, sh[k])
    if "by" in sh and sh["by"] not in C.quantities:
        R.err(path + "/by", "unknown quantity %r" % (sh["by"],), "Name a quantity from motion.quantities.")
    if t == "spark":
        point3(R, C, path + "/at", sh.get("at"))
    if t == "charge":
        st, end = sh.get("states"), "bottom" if sh.get("side") == "below" else "top"
        if sh.get("side") not in (None, "above", "below"):
            R.err(path + "/side", "side is \"above\" or \"below\" the piston", "Leave it out for the room above.")
        elif end not in sh or ("top" if end == "bottom" else "bottom") in sh:
            R.err(path + "/" + end, "the room %s the piston ends at its \"%s\"" % (sh.get("side", "above"), end), "Write \"%s\": the s of the cover's inside%s." % (end, ", in place of the other one" if end not in sh and len({"top", "bottom"} & set(sh)) else ""))
        if ("valve" in sh) == ("states" in sh):
            R.err(path + "/states", "what fills the room comes either from the slide valve (\"valve\") or from a list of \"states\"", "For a steam engine name the valve's link; for an engine that burns fuel list the states.")
        elif "valve" in sh and (not isinstance(sh["valve"], str) or "slide" not in ((C.d.get("links") or {}).get(sh["valve"]) or {})):
            R.err(path + "/valve", "%r is no slide valve" % (sh["valve"],), "Name the follower link that has a \"slide\".")
        if "states" in sh and not (isinstance(st, list) and len(st) >= 2 and all(isinstance(q, list) and len(q) == 3 and is_num(q[0]) and 0 <= q[0] <= 720 and q[1] in MX.STATES and is_num(q[2]) and 0 <= q[2] <= 1 for q in st)
                and all(a[0] < b[0] for a, b in zip(st, st[1:]))):
            R.err(path + "/states", "should list [crank angle, what fills the cylinder, how dense 0..1], angles rising from 0 to 720", "What: %s. For example [[0, \"mixture\", 0.2], [350, \"fire\", 1], [500, \"burnt\", 0.6]]." % ", ".join(MX.STATES))
        if "clip" in sh and sh["clip"] not in C.layers:
            R.err(path + "/clip", "unknown cut layer %r" % (sh["clip"],), "Use a layer from cut.layers.")


def hand_charge(R, C, path, sh):
    """the air under (or over) a piston that a hand pushes: its room follows a part with a straight move, its look a quantity"""
    who = sh.get("link")
    mv = next((p["move"] for p in C.d["parts"] if isinstance(p, dict) and p.get("id") == who and isinstance(p.get("move"), dict)), None) if isinstance(who, str) else None
    if not mv or mv.get("turn") or not (isinstance(mv.get("shift"), list) and len(mv["shift"]) == 2 and all(is_num(v) for v in mv["shift"])) or abs(mv["shift"][0]) > 1e-9 or abs(mv["shift"][1]) < 1e-9:
        R.err(path + "/link", "in a machine without a crank the air in a cylinder follows a part that moves straight; %r is none" % (who,), "Name the part that holds the piston, with \"move\": {\"by\": ..., \"shift\": [0, how far along s]}.")
        return
    end = "bottom" if sh.get("side") == "below" else "top"
    if sh.get("side") not in (None, "above", "below") or end not in sh or ("top" if end == "bottom" else "bottom") in sh or "valve" in sh:
        R.err(path + "/side", "the room is the one \"above\" the piston, up to its \"top\", or the one \"below\" it, down to its \"bottom\"", "For a hand pump: \"side\": \"below\", \"bottom\": the s of the barrel's floor.")
        return
    if not all([num(R, path + "/r", sh.get("r"), 1e-3), num(R, path + "/crown", sh.get("crown")), num(R, path + "/" + end, sh.get(end))]):
        return
    way = 1 if end == "top" else -1
    room = min((sh[end] - sh["crown"] - v * mv["shift"][1]) * way for v in (0, 1))
    if room < -1e-9:
        R.err(path + "/" + end, "the piston goes %.3g past the end of its room" % -room, "crown is the s of the piston's face with its quantity at 0; let the piston stop before the end.")
    if not isinstance(sh.get("by"), str) or sh["by"] not in C.quantities:
        R.err(path + "/by", "the air's look follows a quantity; %r is none" % (sh.get("by"),), "Name one that rises from 0 (loose air) to 1 (squeezed), for example \"squeeze\".")
    st = sh.get("states")
    if not (isinstance(st, list) and len(st) >= 2 and all(isinstance(q, list) and len(q) == 3 and is_num(q[0]) and 0 <= q[0] <= 1 and q[1] in MX.STATES and is_num(q[2]) and 0 <= q[2] <= 1 for q in st) and all(a[0] < b[0] for a, b in zip(st, st[1:]))):
        R.err(path + "/states", "should list [value of `by`, what fills the room, how dense 0..1], values rising from 0 to 1", "For a hand pump: [[0, \"air\", 0.15], [1, \"squeezed\", 0.9]].")
    if "clip" in sh and sh["clip"] not in C.layers:
        R.err(path + "/clip", "unknown cut layer %r" % (sh["clip"],), "Use a layer from cut.layers.")


def small_shape(R, C, path, d):
    at = d.get("at")
    if not (isinstance(at, list) and len(at) in (2, 3) and is_num(at[1])):
        R.err(path + "/at", "should be [r, s] or [r, s, phi]", "Place the shape with its radius and axial position.")
    else:
        radius_spec(R, C, path + "/at/0", at[0])
        if len(at) == 3 and not is_num(at[2]):
            R.err(path + "/at/2", "phi should be a number of degrees", "Write [r, s, phi].")
    s = d.get("shape")
    if s == "box":
        numlist(R, path + "/size", d.get("size"), 3, 0.0001)
    else:
        r = d.get("radius")
        if isinstance(r, list):
            numlist(R, path + "/radius", r, 2, 0)
        else:
            num(R, path + "/radius", r, 0.0001)
        if s != "sphere":
            num(R, path + "/length", d.get("length"), 0.0001)
    if "axis" in d and d["axis"] not in ("axial", "radial", "round"):
        R.err(path + "/axis", "axis should be axial, radial or round", "axial runs along the main axis, radial away from it.")


def check_picture(R, path, pic, view_max=(400, 200)):
    if not check_keys(R, path, pic, {"view", "items"}, {"view", "items"}):
        return
    v = pic.get("view")
    if numlist(R, path + "/view", v, 4) and (v[2] <= 0 or v[3] <= 0 or v[2] > view_max[0] or v[3] > view_max[1]):
        R.err(path + "/view", "the view's size %rx%r is not sensible" % (v[2], v[3]), "Use [x, y, width, height] with width up to %d and height up to %d." % view_max)
    items = pic.get("items")
    if not isinstance(items, list) or not items:
        R.err(path + "/items", "a picture needs at least one piece", "Compose it from library pieces (reference/library.md).")
        return
    check_items(R, path + "/items", items, 0)
    if count_items(items) > 120:
        R.err(path + "/items", "a picture has more than 120 pieces", "Keep pictures simple.")


def count_items(items):
    return sum(1 + (count_items(i.get("items", [])) if isinstance(i, dict) and i.get("piece") == "group" else 0) for i in items)


def check_items(R, path, items, depth):
    for i, it in enumerate(items):
        ip = path + "/%d" % i
        if not isinstance(it, dict) or "piece" not in it:
            R.err(ip, "a picture item should be {piece: name, ...}", "See reference/library.md.")
            continue
        name = it["piece"]
        spec = PIECES["pieces"].get(name)
        if spec is None:
            R.err(ip + "/piece", "unknown piece '%s'" % name, "Use a piece from reference/library.md (for example %s)." % ", ".join(sorted(PIECES["pieces"])[:8]))
            continue
        params = {k.rstrip("?"): (t, not k.endswith("?")) for k, t in spec["params"].items()}
        for k in it:
            if k != "piece" and k not in params:
                R.err(ip + "/" + k, "piece '%s' has no parameter '%s'" % (name, k), "Its parameters are: %s." % ", ".join(sorted(params)))
        for k, (t, req) in params.items():
            if k not in it:
                if req:
                    R.err(ip + "/" + k, "piece '%s' needs '%s'" % (name, k), "Add it (%s)." % t)
                continue
            v = it[k]
            kp = ip + "/" + k
            if t in ("num",):
                num(R, kp, v, -2000, 2000)
            elif t == "int":
                num(R, kp, v, 0, 400, True)
            elif t == "bool":
                if not isinstance(v, bool):
                    R.err(kp, "should be true or false", "Write true or false.")
            elif t == "point":
                numlist(R, kp, v, 2)
            elif t == "nums":
                numlist(R, kp, v)
            elif t == "points":
                if not (isinstance(v, list) and len(v) >= 2 and all(isinstance(p, list) and len(p) == 2 and all(is_num(x) for x in p) for p in v)):
                    R.err(kp, "should be a list of at least two [x, y] points", "Write [[x, y], [x, y], ...].")
            elif t == "paint":
                if not (v is False or (isinstance(v, str) and (v in PIECES["paints"] or re.match(r"^#[0-9a-fA-F]{6}$", v)))):
                    R.err(kp, "unknown paint %r" % v, "Use one of %s, or a colour like #ffe873." % ", ".join(PIECES["paints"]))
            elif t.startswith("enum:"):
                opts = t[5:].split("|")
                if v not in opts:
                    R.err(kp, "should be one of %s, got %r" % (", ".join(opts), v), "Pick one of those.")
            elif t == "items":
                if depth >= 2:
                    R.err(kp, "groups are nested too deep", "Use at most two levels of groups.")
                elif not isinstance(v, list) or not v:
                    R.err(kp, "a group needs pieces", "List them under items.")
                else:
                    check_items(R, kp, v, depth + 1)


# sentences that state only that a thing exists or is used, and the words that give a reason or a contrast all the same
DULL_RE = re.compile(r"\b(?:is|are|was|were|has been|have been) (?:\w+ly |often |also |still )?(?:used|found|seen|sold|popular|common|important|useful)\b|^(?:most|many|some|all|modern|today's) [^.,]{0,40}\b(?:are|have|use) (?:powered|driven|run|made|electric|an electric|a motor|motors)\b|\b(?:people|many|most|some|farmers|cooks|engineers|workers|homes|factories|shops|ships|cars|we|they|you)\b[^.]{0,40}\buses? |\bcomes? in (?:many|all|different|various)\b|\bthere are (?:many|several|different|various|lots)\b|\bhelps? (?:people|us|you)\b|^(?:(?:many|most|some) )?(?:people|farmers|cooks|cafes|restaurants|kitchens|bakers|builders|engineers|workers|schools|hospitals|offices|homes|factories|shops) (?:use|blend|brew|boil|make|carry|clean|dry|cook|mix|heat|cool|move|pump|cut|like|love|enjoy)\b", re.I)
TEACH_RE = re.compile(r"\b(because|instead|without|until|unless|only|never|not|nobody|nothing|cannot|can't|why|but|than|before|after|first|no|so that|so \w+ (?:that|it|they))\b", re.I)


def dull(R, path, t):
    if not LA.english():
        return
    t = t.replace("**", "")
    m = DULL_RE.search(t)
    if m and not TEACH_RE.search(re.sub(r"\bbut (?:also|other|others|some)\b.*", "", t)):
        R.warn(path, "\"%s\": this seems to say only that something exists or is used, which most readers know" % m.group(0).strip(),
               "If so, teach one thing an adult would not know: how it works differently, why it is that way, where the idea came from, or what happens at the extreme. "
               "Not 'Cafes blend ice cream and milk into milkshakes' but 'A blender needs some liquid, so the whirlpool can pull food onto the blades'.")


SMALL_WORDS = set("a an the and or of to in on at it its is are be as by for with this that one two so then now".split())


def check_frame_captions(R, path, b):
    """the words under a strip's or a row's frames: short, on up to three lines, each adding something"""
    frames = [f for f in b.get("frames") or [] if isinstance(f, dict)] if isinstance(b.get("frames"), list) else []
    n, seen = min(4, max(2, len(frames))), set()
    for i, f in enumerate(frames):
        p, c = path + "/frames/%d/caption" % i, f.get("caption")
        n0 = len(R.errors)
        check_text(R, p, c.replace("**", "") if isinstance(c, str) else c, LIMITS["frameCaption"], name="frame caption")
        if len(R.errors) > n0:
            continue
        long_word(R, p, c.replace("**", ""), SC.frame_width(n), 11.5 if n == 4 else 12)
        if frame_lines(b, f, n) > 3:
            R.err(p, "the caption runs past three lines under its frame", "Shorten it: with %d frames there is room for about %d words." % (n, {2: 12, 3: 10, 4: 7}[n]))
        w = {x for x in re.findall(r"[^\W\d_]+", c.lower()) if x not in SMALL_WORDS}
        if i and w <= seen:
            R.err(p, "this caption says nothing that the frames before it have not said", "Each frame adds something: what changed here, and why it matters.")
        seen |= w
    if frames and all(isinstance(f.get("caption"), str) for f in frames):
        dull(R, path + "/frames", " ".join(f["caption"] for f in frames))


def check_source(R, path, s):
    if not check_keys(R, path, s, {"name", "url", "quote"}, {"name", "url", "quote"}):
        return
    check_text(R, path + "/name", s.get("name"), 12, name="source name")
    u = s.get("url")
    if not (isinstance(u, str) and re.match(r"^https?://[^\s/]+\.[^\s]+$", u)):
        R.err(path + "/url", "the source needs a real http(s) address", "Give the page the fact comes from; never invent a source.")
    q = s.get("quote")
    parts = q if isinstance(q, list) else [q]   # one excerpt, or a few separate excerpts of the same page
    if not parts or not all(isinstance(x, str) for x in parts):
        R.err(path + "/quote", "the quote is the words on the page that support the text", "Write it as one string, or a list of separate excerpts.")
        return
    for k, x in enumerate(parts):
        if "..." in x or "\u2026" in x or "[" in x:
            R.err(path + "/quote" + ("/%d" % k if isinstance(q, list) else ""), "the quote stitches separate places of the page together (with an ellipsis or a [bracket])",
                  "Quote one unbroken stretch, word for word; for two places, write a list of two excerpts.")
            return
    n = sum(words(x) for x in parts)
    if n < 4:
        R.err(path + "/quote", "the source needs a supporting quote of at least four words", "Copy the words on the source page that support the text.")
    elif n > LIMITS["quote"]:
        R.err(path + "/quote", "the quote is longer than %d words" % LIMITS["quote"], "Quote only the sentence that supports the text.")


def anyones(url):
    """an address of the wiki family: an encyclopedia that anyone can edit, or a copy of one"""
    m = re.match(r"https?://(?:[^/@]*@)?([^/:?#]+)", url if isinstance(url, str) else "", re.I)
    return bool(m) and any(re.match(r"(?:media)?wiki[a-z]+$|fandom$", part) for part in m.group(1).lower().split(".")[:-1])


def check_firm(R, d):
    """one warning for the page: the side boxes and the proportions for which it has no source but such an encyclopedia. The facts
    may rest on one"""
    k, weak = d.get("likeness"), []
    rows = k.get("proportions") if isinstance(k, dict) else None
    for i, b in enumerate(d.get("boxes") or [] if isinstance(d.get("boxes"), list) else []):
        srcs = b.get("sources") if isinstance(b, dict) else None
        if isinstance(srcs, list) and srcs and all(isinstance(s, dict) and anyones(s.get("url")) for s in srcs):
            weak.append(("boxes/%d/sources" % i, "the box \"%s\"" % b.get("title")))
    for i, p in enumerate(rows if isinstance(rows, list) else []):
        if isinstance(p, dict) and isinstance(p.get("source"), dict) and anyones(p["source"].get("url")):
            weak.append(("likeness/proportions/%d/source" % i, "the proportion \"%s\"" % p.get("what")))
    if weak:
        names = [n for _, n in weak]
        R.warn(weak[0][0], "%s stand%s only on an encyclopedia that anyone can edit: that is enough for a fun fact, not for a side box or a proportion" % (" and ".join([", ".join(names[:-1])] * (len(names) > 1) + names[-1:]), "s" if len(names) == 1 else ""),
               "Look for one firmer page%s that says the same: a peer-reviewed article (PMC), a public body, a patent, a professional body, the maker, a museum or a university (py scripts/start.py --section \"Firm sources\" says how to find one). Check its words with quotes.py, and where it says less than yours, change yours. "
               "If a real search finds none, keep the old source and say so when you hand the page over." % ("" if len(names) == 1 else " for each"))


def check_simplified(R, d):
    """what the drawing leaves out, enlarges or only estimates; shown at the top of the page's Sources"""
    how = "\"simplified\": [\"The wiring is left out.\", \"The valve is drawn larger than life.\"]"
    if "simplified" not in d:
        R.notes.append("simplified: the page does not say what its drawing simplifies. Write one to three short sentences on what it leaves out, enlarges or only estimates, such as %s; they stand at the top of its Sources." % how)
        return
    L = d["simplified"]
    if not isinstance(L, list) or not 1 <= len(L) <= 3:
        R.err("simplified", "simplified is a list of 1 to 3 short sentences", "Say what the drawing leaves out, enlarges or only estimates: %s." % how)
        return
    for i, t in enumerate(L):
        check_text(R, "simplified/%d" % i, t, LIMITS["simplified"], 1, name="the entry")


def check_credits(R, d):
    """whose work the page has taken something from, under which licence; shown at the end of its Sources"""
    if "credits" not in d:
        return
    if not isinstance(d["credits"], list) or not 1 <= len(d["credits"]) <= 8:
        R.err("credits", "credits is a list of 1 to 8 entries", "Each is {\"name\": ..., \"url\": \"https://...\", \"licence\": ..., \"what\": \"what was taken\"}; without any, leave credits out.")
        return
    for i, c in enumerate(d["credits"]):
        path = "credits/%d" % i
        if not check_keys(R, path, c, {"name", "url", "licence", "what"}, {"name", "url", "licence", "what"}):
            continue
        for k, most in (("name", 16), ("licence", 12), ("what", 20)):
            if k in c:
                check_text(R, "%s/%s" % (path, k), c[k], most, name="credit's " + k)
        if "url" in c and not (isinstance(c["url"], str) and re.match(r"^https?://[^\s/]+\.[^\s]+$", c["url"])):
            R.err(path + "/url", "the credit needs a real http(s) address", "Give the page where the work and its licence stand.")


# ---------------- label layout ----------------
def text_width(t, size, bold=False):
    a, own = METRICS["advances"], True
    w = 0
    for c in t:
        if c in a:
            w += a[c]
        else:
            w, own = w + LA.advance(c), False
    return w * size * ((METRICS["boldFactor"] if own else METRICS["boldElsewhere"]) if bold else 1)


def wrapped(t, width, size):
    lines, cur = [], ""
    for w, apart in LA.pieces(t):
        trial = (cur + " " * apart + w) if cur else w
        if cur and text_width(trial, size) > width:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    return lines + ([cur] if cur else [])


def long_word(R, path, t, width, size):
    """a word longer than its column runs out of it: the page breaks no word"""
    bad = next((w for w, _ in LA.pieces(t) if text_width(w, size) > width), None)
    if bad:
        R.err(path, "'%s' alone is %d px wide, and its column is %d" % (bad, math.ceil(text_width(bad, size)), width), "Use a shorter word, or say it in two.")


@functools.lru_cache(maxsize=4096)
def wrap_lines(t, width, size):
    return len(wrapped(t, width, size))


# ---------------- the page's fixed blocks, for this subject ----------------
def page_blocks(d, step_index=None):
    """The rectangles (page px) the drawing and the labels must keep clear of. Text-dependent ones are measured."""
    meta = d.get("meta") or {}
    steps = [x for x in d.get("steps") or [] if isinstance(x, dict)]
    title = str(meta.get("title", ""))
    b = {"the title": [40, 18, 40 + (max(250, text_width(title, 52, True)) if LA.to_left(LA.NOW["code"]) else text_width(title, 52, True) - 0.8 * len(title) * (LA.base() != "hi")), 70],
         "the intro": [40, 92, 290, 92 + wrap_lines(str(meta.get("intro", "")), 250, 15) * 21.75],
         "the control and gauges": [1032, 44, 1240, 194],
         "the magnifier": [1040, 212, 1240, 437],
         "the play controls": [570, 744, 710, 786],
         "the cutaway control": [40, 704, 270, 790],
         # the drawing must stay on the page: its top and sides count as blocks too (16 px, as everywhere)
         "the top of the page": [0, -200, 1280, 0], "the left edge of the page": [-200, 0, 0, 800], "the right edge of the page": [1280, 0, 1480, 800]}
    n = max(1, len(steps))
    boxes = d.get("boxes") or []
    wide = LAYOUT["wide"] if len(boxes) == 2 and SC.is_wide(boxes[1]) else None      # a strip or a row runs beside the steps
    mid = wide["center"] if wide else 640
    tw = n * wide["thumb"] + (n - 1) * wide["thumbGap"] if wide and n > 5 else n * 76 + (n - 1) * 16
    b["the step thumbnails"] = [mid - tw / 2, 614, mid + tw / 2, 682]
    if step_index == "off":   # the switched-off page shows its own caption
        cw = text_width(str(meta.get("offCaption") or LA.word("offCaption")), 15)
    elif step_index is None:
        cap = str(meta.get("opening", LA.word("opening")))
        cw = text_width(cap, 15)
    else:
        cw = text_width(str(steps[step_index].get("caption", "")), 15) + text_width("%d / %d" % (step_index + 1, n), 13) + 10
    b["the caption"] = [640 - cw / 2, 706, 640 + cw / 2, 726]
    if wide:
        rows, cw = (1, cw) if cw <= wide["room"] else (2, wide["room"])
        half = wide["line"] * rows / 2
        b["the caption"] = [mid - cw / 2, wide["caption"] + wide["line"] - half, mid + cw / 2, wide["caption"] + wide["line"] + half]
        b["the play controls"] = [mid - 70, wide["transport"], mid + 70, wide["transport"] + 42]
    if len(boxes) == 2:
        for i, (x0, y0, w) in enumerate(((40, 200, 244), (968, 584, 272))):
            bx = boxes[i]
            if wide and i == 1:
                fr = [f for f in bx.get("frames") or [] if isinstance(f, dict)]
                k = min(4, max(2, len(fr)))
                size = 11.5 if k == 4 else 12
                lines = max([frame_lines(bx, f, k) for f in fr] or [1])
                h = (bx.get("bookPicture") or {}).get("height")
                b["the side box 2"] = [wide["box"][0], wide["box"][1], wide["box"][0] + wide["box"][2], wide["box"][1] + 9 + 23.1 + 6 + (h if SC.is_num(h) else SC.FRAME_H) + 5 + lines * size * 1.24 + 10 + 2]
                continue
            lines, size = caption_lines(bx, i)
            hgt = 9 + 23.1 + 6 + SC.height_of(bx, 108) + max(lines or [0]) * size * 1.28 + 5 + 10 + 2
            b["the side box %d" % (i + 1)] = [x0, y0, x0 + w, y0 + hgt]
    mo = d.get("motion") or {}
    if mo.get("still") and not mo.get("gauges") and not mo.get("position"):
        del b["the control and gauges"]
    if d.get("facts"):
        b["the fun-fact card"] = [40, 446, 284, 688]
    return b


def caption_lines(b, i):
    """([how many lines each column of captions takes], their letter size) of side box i"""
    n = max(1, len(b.get("captions") or []))
    col = ((244, 272)[i] - 30 - (12 if n == 2 else 16 if n == 3 else 0)) / n
    size = 11.5 if n == 3 else 12
    return [wrap_lines(c.replace("**", ""), col * 0.94, size) for c in b.get("captions") or []], size     # wrap a little early: the page's font runs wider than the table


def stand_in(d, key, i, errors):
    """a draft is for the drawing: a side box or a fact whose words, picture or source are not ready yet does not stop it. The
    starter's own takes its place on the page. Returns what is said of it"""
    s, own = SR.load("free"), d[key][i] if i < len(d[key]) else None
    d[key][i:i + 1] = [copy.deepcopy(s["facts"][0] if key == "facts" else s["boxes"][1 if i and SC.is_wide(own) else 0])]
    more = len(errors) - 1
    return "%s/%d: not ready yet, so this draft shows a placeholder in its place. Once the title is written this stops the build: %s%s" % (key, i, errors[0], " (and %d more)" % more if more > 0 else "")


def drafted(d):
    """(a draft with side boxes and facts that can be looked at, what is said of those that were put in)"""
    d, said = copy.deepcopy(d), []
    for key, n in (("boxes", 2), ("facts", 1)):
        if d.get("facts") == "offline":
            continue
        if not isinstance(d.get(key), list):
            d[key] = []
        d[key] = d[key][:n if key == "boxes" else LIMITS["facts"][1]]
        for i in range(max(n, len(d[key]))):
            T, there = Report(), i < len(d[key])
            if there:
                structure(T, {key: [d[key][i]]})
            else:
                T.err("%s/%d" % (key, i), "there is none", "A page has two side boxes and one to three facts.")
            if T.errors:
                said.append(stand_in(d, key, i, [e.replace(key + "/0", "%s/%d" % (key, i), 1) for e in T.errors]))
    return d, said


def fit_pictures(d):
    """a side picture without a height of its own gets the largest that its place has room for: the first box above the fact
    card, the second above the foot of the page, a fact's under its text"""
    for i, b in enumerate(d["boxes"] if isinstance(d.get("boxes"), list) else []):
        p = b.get("bookPicture") if isinstance(b, dict) else None
        if i < 2 and isinstance(p, dict) and "height" not in p and not SC.is_wide(b) and isinstance(b.get("captions"), list) and all(isinstance(c, str) for c in b["captions"]):
            lines, size = caption_lines(b, i)
            room = (446 - 16 - 200, 786 - 584)[i] - (9 + 23.1 + 6 + max(lines or [0]) * size * 1.28 + 5 + 10 + 2)
            if room < 108:
                p["height"] = max(72, math.floor(room))
    for f in d["facts"] if isinstance(d.get("facts"), list) else []:
        p = f.get("bookPicture") if isinstance(f, dict) else None
        if isinstance(p, dict) and "height" not in p and isinstance(f.get("text"), str):
            room = int(198 - 5 - wrap_lines(f["text"], 214 * 0.96, 13) * 17.2 - 18 - 6)
            if room < 112:
                p["height"] = max(72, room)


def frame_lines(bx, f, n):
    """how many lines a frame's caption takes under its picture"""
    return wrap_lines(("1. " if bx.get("numbered") else "") + str(f.get("caption", "")).replace("**", ""), SC.frame_width(n) * 0.95, 11.5 if n == 4 else 12)


def slots_of(d):
    return LAYOUT["slotsNarrow" if OL.ORIENT["narrow"] else "slotsUpright"] if d.get("orientation") == "upright" else LAYOUT["slotsBoth"] if OL.ORIENT["both"] else LAYOUT["slots"]


def limits_of(d):
    return LAYOUT["slotLimitsUpright"] if d.get("orientation") == "upright" else LAYOUT["slotLimitsBoth"] if OL.ORIENT["both"] else LAYOUT["slotLimits"]


def label_rect(d, l, slot):
    S = slots_of(d)[slot]
    name = next((p.get("name", "") for p in d.get("parts", []) if isinstance(p, dict) and p.get("id") == l.get("part")), "")
    h = wrap_lines(name + LA.word("nameEnd") + str(l.get("text", "")), S["w"] * 0.985, LAYOUT["text"]["labelSize"]) * LAYOUT["text"]["labelLine"]
    return [S["x"], S["y"], S["x"] + S["w"], S["y"] + h], h


# ---------------- where the drawing lands: points binned in page cells ----------------
CELL = 8
MARGIN = 16   # the page's own rule (the ink pass draws nothing outside a shape's silhouette)


def occupancy(cam, pts):
    """(OL.Camera.project, written out: this runs over every point for every framing that is tried)"""
    occ = {}
    (x0, _, x2), (y0, y1, y2), (z0, z1, z2) = cam.x, cam.y, cam.z
    D, c0, t, up, get = cam.dist, cam.center + cam.pan, cam.t, cam.up, occ.get
    kx, ky = 0.5 * OL.W / (t * OL.W / OL.H), 0.5 * OL.H / t
    ax, ay = 0.5 * OL.W - OL.P("OX") + cam.off[0], 0.5 * OL.H - OL.P("OY") + cam.off[1]
    for p in pts:
        if up:
            wx, wy = p[0], p[1] - c0
        else:
            wx, wy = p[1] - c0, -p[0]
        wz = p[2]
        vz = wx * z0 + wy * z1 + wz * z2 - D
        if vz >= -1e-6:
            continue
        px, py = ((wx * x0 + wz * x2) / -vz) * kx + ax, (-((wx * y0 + wy * y1 + wz * y2) / -vz)) * ky + ay
        k = (int(px // CELL), int(py // CELL))
        cell = get(k)
        if cell is None:
            occ[k] = [(px, py, p[3])]
        else:
            cell.append((px, py, p[3]))
    return occ


LENS_DISC = (1140, 312, 102)   # the page does not count drawing hidden under the magnifier's disc


def warm_cells(blocks):
    """page cells near a block: {cell: [(rect, exempt)]}. Every other cell is free for the drawing"""
    out = {}
    for name, r in blocks.items():
        for ix in range(int((r[0] - MARGIN) // CELL), int((r[2] + MARGIN) // CELL) + 1):
            for iy in range(int((r[1] - MARGIN) // CELL), int((r[3] + MARGIN) // CELL) + 1):
                out.setdefault((ix, iy), []).append((r, LENS_DISC if name == "the magnifier" else None))
    return out


def clash(cam, pts, warm):
    """does any point come within the margin of a block? occupancy() and touching() in one, without keeping anything:
    the framing asks this thousands of times and needs only yes or no"""
    (x0, _, x2), (y0, y1, y2), (z0, z1, z2) = cam.x, cam.y, cam.z
    D, c0, t, up, get = cam.dist, cam.center + cam.pan, cam.t, cam.up, warm.get
    kx, ky = 0.5 * OL.W / (t * OL.W / OL.H), 0.5 * OL.H / t
    ax, ay = 0.5 * OL.W - OL.P("OX") + cam.off[0], 0.5 * OL.H - OL.P("OY") + cam.off[1]
    for p in pts:
        if up:
            wx, wy = p[0], p[1] - c0
        else:
            wx, wy = p[1] - c0, -p[0]
        wz = p[2]
        vz = wx * z0 + wy * z1 + wz * z2 - D
        if vz >= -1e-6:
            continue
        px, py = ((wx * x0 + wz * x2) / -vz) * kx + ax, (-((wx * y0 + wy * y1 + wz * y2) / -vz)) * ky + ay
        near = get((px // CELL, py // CELL))
        if near:
            for r, exempt in near:
                if max(r[0] - px, px - r[2], r[1] - py, py - r[3]) < MARGIN and not (exempt and math.hypot(px - exempt[0], py - exempt[1]) < exempt[2]):
                    return True
    return False


def touching(occ, rect, margin=MARGIN, exempt=None):
    """the part of the first drawn point closer than margin to rect, or None"""
    x0, x1 = int((rect[0] - margin) // CELL), int((rect[2] + margin) // CELL)
    y0, y1 = int((rect[1] - margin) // CELL), int((rect[3] + margin) // CELL)
    if (x1 - x0 + 1) * (y1 - y0 + 1) > len(occ):
        cells = [v for (ix, iy), v in occ.items() if x0 <= ix <= x1 and y0 <= iy <= y1]
    else:
        cells = [occ[(ix, iy)] for ix in range(x0, x1 + 1) for iy in range(y0, y1 + 1) if (ix, iy) in occ]
    for cell in cells:
        for (x, y, pid) in cell:
            if max(rect[0] - x, x - rect[2], rect[1] - y, y - rect[3]) < margin:
                if exempt and math.hypot(x - exempt[0], y - exempt[1]) < exempt[2]:
                    continue
                return pid
    return None


BLOCK_CACHE = {}
WARM = {}


_FINE = {}


def sample_cache(d, ext, dist, fine):
    """the drawing's points (and each step's strong flows), sampled for a drawing at this distance; the fine sample
    is kept for distances up to 12% larger (a little denser than needed there)"""
    if fine:
        k = (id(d), round(math.log(dist) / math.log(1.12)))
        hit = _FINE.get(k)
        if hit and hit[0] <= dist:
            return hit[1]
        out = _sample(d, ext, dist, fine)
        _FINE[k] = (dist, out)
        return out
    return _sample(d, ext, dist, fine)


def round_ends(parts):
    """the round end of a muscle or a cord reaches out beyond the last point of its path: points of that cap, as it lies now"""
    out = []
    for p in parts:
        for sh in p["shapes"]:
            if sh.get("type") != "tube" or not sh.get("radii"):
                continue
            q = JT.now(sh) if sh.get("tied") else sh
            if not q.get("radii"):
                continue
            P, ends = [OL.loc(*a[:3]) for a in q["path"]], sh.get("ends") or ["round", "round"]
            for k, (a, b) in enumerate(((P[0], P[1]), (P[-1], P[-2]))):
                if ends[k] == "cut":
                    continue
                r, L = q["radii"][-k], math.dist(a, b) or 1
                v = [(a[j] - b[j]) / L for j in range(3)]
                e = MX.cross(v, (0.0, 0.0, 1.0) if abs(v[2]) < 0.8 else (1.0, 0.0, 0.0))
                n = math.sqrt(sum(x * x for x in e)) or 1
                out += [tuple(a[j] + v[j] * r * h + e[j] / n * r * w for j in range(3)) + (p["id"],) for h, w in ((1.15, 0), (1, 0.6), (1, -0.6), (0.6, 1), (0.6, -1))]           # (a little more than a half ball: the bundles of a muscle stand out)
    return out


def _sample(d, ext, dist, fine):
    px = OL.scale_of(d, dist)
    gap = 8.0 if fine else 22.0
    step_len = gap / px
    n_round = int(min(240, max(24, 2 * math.pi * ext[2] * px / gap)))
    with MV.resting(d):
        parts = OL.sample_parts(d, step_len, n_round, sweep=True, outline=True) + NM.bevels(d, step_len, 4 / px)      # a rim of a few pixels is lost in the margin
    parts = parts + OL.moved(d, parts, 0.1 * max(ext[1] - ext[0], 2 * ext[2]))        # a lid that opens takes room when it stands open
    m = d.get("_move")
    held = [dict(p, shapes=S) for p in d["parts"] if m for S in [[sh for sh in p["shapes"] if sh.get("_ends")]] if S]
    if held:            # and what is tied to moving parts, wherever they take it: a muscle, a rod, a thread
        V = sorted({v for k in m.mv for v in MV.moments(m.mv[k], 6)} | {0.25, 0.5, 0.75})
        V = V[:: len(V) // 12 + 1] + V[-1:]
        if all(MV.is_free(m.mv[k]) for k in m.mv):
            V = sorted({round(v, 4) for k in {q for sh in (s_ for p in held for s_ in p["shapes"]) for q in MV.held(sh) if q in m.mv} for v in OL.on_its_way(m.mv[k], V, 12.0)}) or V
        there = {json.dumps(q, sort_keys=True): q for q in [{k: v for k in m.mv} for v in V] + [q for s in [None] + d["steps"] for q in MV.stands(d, s)]}       # (all the way, and every place where a view rests)
        for q in there.values():
            with MV.resting(d, q):
                parts = parts + OL.sample_parts(dict(d, parts=held), step_len, max(12, n_round // 6), outline=True) + round_ends(held)
    gone = {p["id"] for p in d["parts"] if p.get("fade") and MV.shows(p, (((d.get("motion") or {}).get("quantities") or {}).get("play") or {}).get("start", 0.0)) < 0.3 and p.get("move")}
    if gone:
        parts = [q for q in parts if q[3] not in gone] + [q for q in OL.moved(d, parts, 0.1 * max(ext[1] - ext[0], 2 * ext[2])) if q[3] in gone]
    if d.get("_free"):
        parts = parts + round_ends(d["parts"])
    if BD.KNOWN:        # and the bodies where they swell beyond the shape they have at rest
        parts = parts + BD.beyond(d, step_len)
    if fine and any(sh.get("radii") or sh.get("type") == "body" for p in d["parts"] for sh in p["shapes"]):
        parts = TI.outside(d, parts, 0.35 * step_len)
    if fine and d.get("_free"):         # hundreds of small pieces: one point for each small cell is enough
        parts = list({(int(q[0] / step_len * 2.5 // 1), int(q[1] / step_len * 2.5 // 1), int(q[2] / step_len * 2.5 // 1)): q for q in parts}.values())
    if not fine and len(parts) > 4000:   # the coarse search needs only one point per small cell of the outline
        cell = max(ext[1] - ext[0], 2 * ext[2]) / 85
        keep, seen_ = [], set()
        for q in parts:
            k = (int(q[0] // cell), int(q[1] // cell), int(q[2] // cell))
            if k not in seen_:
                seen_.add(k)
                keep.append(q)
        parts = keep
    flows = {}
    for (_, _, _, _, step, _) in OL.views(d):
        if id(step) not in flows:
            flows[id(step)] = OL.sample_flows(d, step, max(12, n_round // 2), step_len * 2)
    return parts, flows


class Scene:
    """The drawing sampled for one framing: per view, the cells it covers and its red marks' boxes."""

    def __init__(self, d, ext, center, dist, fine=True, off=(0.0, 0.0), cache=None):
        self.d, self.center, self.dist, self.off = d, center, dist, off
        if cache is None:
            cache = sample_cache(d, ext, dist, fine)
        self.parts, self.flows = cache
        self.specs = OL.views(d)
        self._views = []

    @property
    def views(self):
        while len(self._views) < len(self.specs):
            self._next()
        return self._views

    def _next(self):
        (label, daz, de, pan, step, is_step) = self.specs[len(self._views)]
        cam = OL.Camera(self.center, self.dist, daz, de, pan, self.off)
        self._views.append({"label": label, "occ": occupancy(cam, self.parts + self.flows[id(step)]), "marks": self._marks(cam, step) if is_step else [],
                            "step": self.d["steps"].index(step) if is_step else None})

    def _marks(self, cam, step):
        marks = []
        for pts in OL.mark_boxes(self.d, step):
            pr = [q for q in cam.project(pts) if q]
            if len(pr) == 2:   # a push: its head reaches 4.5 px either side of the line
                dx, dy = pr[1][0] - pr[0][0], pr[1][1] - pr[0][1]
                L = math.hypot(dx, dy) or 1
                px, py = 4.5 * abs(dy) / L, 4.5 * abs(dx) / L
            else:
                px = py = 4.5
            if pr:
                marks.append([min(q[0] for q in pr) - px, min(q[1] for q in pr) - py, max(q[0] for q in pr) + px, max(q[1] for q in pr) + py])
        return marks

    def _blocks(self, key):
        kept = BLOCK_CACHE.setdefault(id(self.d), {})
        if key not in kept:
            kept[key] = page_blocks(self.d, key)
        return kept[key]

    def fits(self, hint):
        """no problems() at all? Asks first the view that failed last time (hint, a list with its number)"""
        order = list(range(len(self.specs)))
        order.sort(key=lambda i: i != hint[0])
        for i in order:
            (label, daz, de, pan, step, is_step) = self.specs[i]
            key = self.d["steps"].index(step) if is_step else None
            blocks, warm = self._blocks(key), WARM.setdefault(id(self.d), {})
            if key not in warm:
                warm[key] = warm_cells(blocks)
            cam = OL.Camera(self.center, self.dist, daz, de, pan, self.off)
            if clash(cam, self.parts, warm[key]) or clash(cam, self.flows[id(step)], warm[key]) or \
                    is_step and any(gap(r, m) < 16 for m in self._marks(cam, step) for r in blocks.values()):
                hint[0] = i
                return False
        return True

    def problems(self, labels_rects=(), first_only=False):
        out = []
        for i in range(len(self.specs)):
            if i >= len(self._views):
                self._next()
            v = self._views[i]
            key = v["step"]
            blocks = self._blocks(key)
            for name, rect in list(blocks.items()) + [("the label for '%s'" % k, r) for k, r in labels_rects]:
                pid = touching(v["occ"], rect, exempt=LENS_DISC if name == "the magnifier" else None)
                if pid is not None:
                    out.append((v["label"], name, pid))
                    if first_only:
                        return out
                for m in v["marks"]:
                    if max(rect[0] - m[2], m[0] - rect[2], rect[1] - m[3], m[1] - rect[3]) < 16:
                        out.append((v["label"], name, "the step's red marks"))
                        if first_only:
                            return out
        return out


def describe(prob):
    view, block, pid = prob
    what = pid if pid.startswith("flow ") or pid.startswith("the ") else "part '%s'" % pid
    return "in %s, %s %s %s" % (view, what, "reach" if what.endswith("marks") else "reaches", block)


def what_holds(R, C, d, ext, center, dist, off, free):
    """what would be in the way if the drawing were a little larger: (fact, fix)"""
    wide = 2 * ext[2] > 0.9 * (ext[1] - ext[0])
    for f in (0.97, 0.93, 0.88, 0.82):
        sc = Scene(d, ext, center, dist * f, fine=True, off=off)
        bad = sc.problems()
        if bad:
            view, block, pid = bad[0]
            fact = "drawn any larger, " + describe(bad[0])
            if pid.startswith("flow "):
                return fact, "Shorten that flow (its path, or \"from\" and \"to\" in the step)."
            if pid.startswith("the step"):
                return fact, "Shorten or move that step's push arrow (marks)."
            if view.startswith("step") and not any("opening" in q[0] or "turned" in q[0] for q in bad):
                return fact, "Turn that step's camera less, or open its cut less."
            if OL.ORIENT["up"] and wide:
                return fact, "A standing machine that is broader than it is tall is drawn small to pass between the two columns of labels: if it can be drawn lying down, leave \"orientation\" out."
            return fact, "Shorten what reaches furthest there (a cord, a pipe, a stand, a long blade), or bring it nearer to the axis."
        q = dict(d, labels=[{k: v for k, v in l.items() if k != "slot" or i not in free} for i, l in enumerate(d["labels"])])
        if not layout_labels(Report(), C, q, ext, center, dist * f, sc, off):
            return "drawn any larger, there is no room for all %d labels beside it" % len(d["labels"]), "Shorten the longest labels (%s), or make one of them a small label under names." % ", ".join("'%s'" % l["part"] for l in sorted(d["labels"], key=lambda l: -len(str(l.get("text"))))[:2])
    return "no single thing is in the way: the machine's shape leaves the rest of the stage empty", "Bring what stands far out nearer to the axis, or leave it so."


def one_way(d, scene, across, high):
    """the drawing reaches from edge to edge one way and is small the other, and neither shorter labels nor one fewer would make it
    larger (see labels_hold): its own shape limits it. (fact, fix)"""
    k = 0 if across >= high else 1
    q = [c for cell in scene.views[0]["occ"].values() for c in cell]
    ends = [str(f(q, key=lambda c: c[k])[2]) for f in (min, max)]
    said = {p["id"]: p.get("name", p["id"]) for p in d["parts"]}
    ends = ["the flow '%s'" % e[5:] if e.startswith("flow ") else "'%s'" % said.get(e, e) for e in ends]
    return ("the drawing fills only %.0f%% of the stage because it is %s: it takes %.0f%% of the %s already, from %s to %s, and only %.0f%% of the %s. Its own shape is the limit, not the labels" % (
                across * high * 100, ("wide and low", "tall and narrow")[k], (across, high)[k] * 100, ("width", "height")[k], ends[0 if k == 0 else 1], ends[1 if k == 0 else 0], (high, across)[k] * 100, ("height", "width")[k]),
            "To draw it larger, show less of what reaches furthest %s (leave it out, or end it with a cut nearer to the middle), or draw the thing %s if it may be seen so. If all of it is needed, leave it so." % (("to the left and right", "up and down")[k], ("standing", "lying down")[k]))


FEWEST = 4          # a label says what its part does in no fewer words than this
HELPS = 1.15        # so many times more of the stage is clearly more


def could_fill(C, d, ext, view, labels):
    """the share of the stage that the drawing could fill with these labels in place of its own: the framing sought anew.
    None when that finds none"""
    q = dict(d, view={k: v for k, v in view.items() if k == "center"}, labels=[dict(l) for l in labels])
    kept, state = (dict(OL.ORIENT), LINES[0], BENT[0]), dict(d["_move"].v) if d.get("_move") else None
    for c in (BLOCK_CACHE, WARM):       # (they know a subject by its id, which this copy may have from one that is gone)
        c.pop(id(q), None)
    for k in [k for k in _FINE if k[0] == id(q)]:
        del _FINE[k]
    try:
        OL.ORIENT["both"] = False
        MV.use(d, (MV.stands(d, None) or [None])[0])
        got = (_frame if DRAFT[0] else frame_subject)(Report(), C, q, ext)
        return fill_of(got[3]) if got else None
    finally:
        OL.ORIENT.update(kept[0])
        LINES[0], BENT[0] = kept[1:]
        MV.use(d, state)


def labels_hold(d, fill, could):
    """is it the labels that keep the drawing small? Measured: could(labels) is the share of the stage that it could fill with
    those. With one label fewer and the others as short as a label may be there is the most room: if that does not make the
    drawing clearly larger, None. Else (fact, fix) by the least that does: shorter labels, one label fewer, or both"""
    called = lambda l: "'%s'" % next((p.get("name", p["id"]) for p in d["parts"] if p["id"] == l["part"]), l["part"])
    size = lambda l: words(str(l.get("text")))
    short = lambda L: [dict(l, text=LA.first(str(l.get("text")), FEWEST)) for l in L]
    but = lambda l: [q for q in d["labels"] if q is not l]
    long = sorted((l for l in d["labels"] if size(l) > FEWEST), key=lambda l: -size(l))
    least = cheapest(d, d["labels"])[:2] if len(d["labels"]) > 1 else []
    both = could(short(but(least[0]) if least else d["labels"])) or 0
    if both < fill * HELPS:
        return None
    now, small = "the drawing fills only %.0f%% of the stage because " % (fill * 100), "a small label under names, its name without its sentence"
    longest = lambda L: ", ".join("%s, now %d words" % (called(l), size(l)) for l in L[:3])
    to = long and could(short(d["labels"])) or 0
    if to >= fill * HELPS:
        return (now + "the labels beside it are long: with each cut to %d words after its name it could fill %.0f%%" % (FEWEST, to * 100),
                "Shorten them, the longest first (%s)." % longest(long))
    for l in least:
        to = could(but(l)) or 0
        if to >= fill * HELPS:
            return (now + "%d labels stand beside it: with one fewer, without that of %s, it could fill %.0f%%" % (len(d["labels"]), called(l), to * 100),
                    "Make %s %s. Shorter labels alone would not make the drawing larger." % (called(l), small))
    if not least:
        return None
    return (now + "%d labels stand beside it, and they are long: without that of %s, and with the others cut to %d words after the name, it could fill %.0f%%" % (len(d["labels"]), called(least[0]), FEWEST, both * 100),
            "Make %s %s, and shorten the others, the longest first (%s). One of the two alone would not make the drawing larger." % (called(least[0]), small, longest([l for l in long if l is not least[0]])))


def cheapest(d, labels):
    """the labels, the cheapest to give up first: named in the fewest steps, and the longest of those"""
    return sorted(labels, key=lambda l: (sum(l["part"] in (s.get("zone") or []) for s in d["steps"]), -words(str(l.get("text")))))


def gap(a, b):
    return max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3])


STAGE = (300, 44, 1030, 600)   # the room the hero has between the side columns, above the thumbnails
STAGE_UP = (490, 30, 830, 600)  # an upright hero stands between the two label columns
STAGE_NARROW = (446, 30, 872, 600)      # an organ that stands, between narrower ones


def stage_now():
    return STAGE_NARROW if OL.ORIENT["narrow"] else STAGE_UP if OL.ORIENT["up"] else STAGE

FILL_WARN = 0.40


def fill_of(scene):
    """the share of the stage the hero's outline box covers in the opening view"""
    w, h = spread_of(scene)
    return w * h


def spread_of(scene, slots=None):
    """the shares of the stage's width and of its height that the drawing takes in the opening view. slots: the labels' places;
    where they stand on both sides of a lying thing, the stage is the room between them"""
    at = [c for cell in scene.views[0]["occ"].values() for c in cell]
    if not at:
        return 0.0, 0.0
    st, xs, ys = stage_now(), [c[0] for c in at], [c[1] for c in at]
    if slots and OL.ORIENT["both"]:
        S = [slots_of(scene.d)[s] for s in slots.values()]
        st = (max([st[0]] + [s["x"] + s["w"] + 16 for s in S if s["side"] == "L"]), st[1], min([st[2]] + [s["x"] - 16 for s in S if s["side"] == "R"]), st[3])
    return max(0.0, min(max(xs), st[2]) - max(min(xs), st[0])) / (st[2] - st[0]), max(0.0, min(max(ys), st[3]) - max(min(ys), st[1])) / (st[3] - st[1])


def slender(scene, least=3.5):
    """is the thing long and thin on the page, at least so many times longer than thick? (its length as a share of the longest
    that the stage takes along that line, how many times longer than thick), or None"""
    P = [q for cell in scene.views[0]["occ"].values() for q in cell if not str(q[2]).startswith("flow ")]
    if len(P) < 3:
        return None
    mx, my = sum(q[0] for q in P) / len(P), sum(q[1] for q in P) / len(P)
    a = 0.5 * math.atan2(2 * sum((q[0] - mx) * (q[1] - my) for q in P), sum((q[0] - mx) ** 2 - (q[1] - my) ** 2 for q in P))
    c, s = math.cos(a), math.sin(a)
    u, v = [(q[0] * c + q[1] * s) for q in P], [(q[1] * c - q[0] * s) for q in P]
    L, B = max(u) - min(u), max(max(v) - min(v), 1e-6)
    st = stage_now()
    return (L / min((st[2] - st[0]) / max(abs(c), 1e-6), (st[3] - st[1]) / max(abs(s), 1e-6)), L / B) if L > least * B else None


def overhang(scene):
    """a flow that keeps the drawing small: (step, which way it reaches out, by how much of the machine's own size), or None.
    Only where the machine and its flow together take up the room"""
    cam = OL.Camera(scene.center, scene.dist, off=scene.off)

    def box(pts):
        q = [p for p in cam.project(pts) if p]
        return [min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q)] if q else None
    a, st, worst = box(scene.parts), stage_now(), None
    for i, s in enumerate(scene.d["steps"]):
        b = box(scene.flows.get(id(s)) or [])
        if not a or not b:
            continue
        for k, side in enumerate(("to the left of", "above", "to the right of", "below")):
            j = k % 2
            size, more = a[j + 2] - a[j], a[k] - b[k] if k < 2 else b[k] - a[k]
            if more > 0.3 * size and size + more > 0.85 * (st[j + 2] - st[j]) and (worst is None or more / size > worst[2]):
                worst = (i, side, more / size)
    return worst


def slots_found_later(R):
    return False


ROOM = (300, 1030)          # the free room between the left column and the right one
MIDDLE = 660        # its middle
NEAR = 10           # so few px from the middle, across or up and down, is in the middle: for less, nothing moves that way
TRIM = 0.05         # so much of a machine's silhouette, on each side, is not counted in its outline: a cord, a mast, a tip
SHRINK = (1.0, 1.01, 1.02, 1.03, 1.04, 1.05)        # how much smaller a machine may be drawn to stand nearer the middle
LONGER = 1.25       # how much longer the labels' lines may get for it, all together; what runs over the machine counts twice
PRICE, STEPS = 8, 12        # px nearer the middle that a hundredth of its size is worth; places tried along each way there
BLANK = 60          # so much empty room beside the left column is a gap
BENT = [0]          # how freely the last layout's lines run: 0 clear of all text, 1 close to some, 2 one has to be led round something
LINES = [0.0]       # how good the last layout with places on both sides was: the length of its lines, more when one side has most


def larger(C, d, ext, got, coarse):
    """a body with limbs reaches far to some sides and not to others: moved a little on the page, or along its axis, it may
    stand larger than _frame's few tries have found"""
    mid, L, hint = (ext[0] + ext[1]) / 2, ext[1] - ext[0], [0]
    for g in (0.88, 0.91, 0.94, 0.97):
        for c in (mid, mid + 0.05 * L, mid - 0.05 * L):
            for off in ((0.0, 20.0), (-40.0, 20.0), (0.0, 0.0), (-40.0, 0.0), (0.0, -20.0)):
                dist = got[1] * g
                q = Scene(d, ext, c, dist, off=off, cache=coarse)
                if not q.fits(hint) or not layout_labels(Report(), C, d, ext, c, dist, q, off):
                    continue
                q = Scene(d, ext, c, dist, fine=True, off=off)
                s_ = None if q.problems(first_only=True) else layout_labels(Report(), C, d, ext, c, dist, q, off)
                if s_:
                    return c, round(dist, 3), off, q, s_
    return got


def frame_subject(R, C, d, ext):
    """the framing (see _frame), and then its place in the room between the columns: a drawing that leaves a blank band beside
    the left column is centred, with labels on both sides of it, as large as that allows"""
    got = _frame(R, C, d, ext)
    if not got or "distance" in (d.get("view") or {}) or any(l.get("slot") for l in d["labels"]) or OL.ORIENT["up"]:      # (a standing machine has labels on both sides as it is)
        return got
    base = OL.auto_distance(ext)
    coarse = sample_cache(d, ext, base, fine=False)
    if any(sh.get("radii") for p in d["parts"] for sh in p["shapes"]):
        got = larger(C, d, ext, got, coarse)
    c, dist, off, sc, slots = got

    def across(s):
        """where the drawing begins on the left, and where its middle is (see heart)"""
        occ = s.views[0]["occ"]
        return min(q[0] for cell in occ.values() for q in cell), heart(occ)[0]

    def tried(dist_, off_):
        """this very framing, if it fits and leaves a clean label layout"""
        q = Scene(d, ext, c, dist_, off=off_, cache=coarse)
        if q.problems(first_only=True) or not layout_labels(Report(), C, d, ext, c, dist_, q, off_):
            return None
        q = Scene(d, ext, c, dist_, fine=True, off=off_)
        if q.problems(first_only=True):
            return None
        s_ = layout_labels(Report(), C, d, ext, c, dist_, q, off_)
        return (c, round(dist_, 3), off_, q, s_) if s_ else None
    x0, at = across(sc)
    if min([x0] + [label_rect(d, d["labels"][i], s_)[0][0] for i, s_ in slots.items()]) - ROOM[0] <= BLANK:
        return got
    OL.ORIENT["both"] = True
    best, first, hint = None, None, [0]
    for g in [0.76 * 1.035 ** k for k in range(12)]:
        if first and g > first * 1.12:      # a little smaller for shorter lines from both sides, not much smaller
            break
        at = across(Scene(d, ext, c, dist * g, off=off, cache=coarse))[1]
        for oy, shift in sorted([(oy, x) for oy in {off[1], 0.0, -30.0, -45.0, -60.0, 30.0} for x in (0, -30, 30, -60, 60, -90, 90)], key=lambda q: (3 * abs(q[1]) + abs(q[0] - off[1]), q)):
            o = (round(off[0] + MIDDLE - at + shift, 1), oy)
            new = tried(dist * g, o) if Scene(d, ext, c, dist * g, off=o, cache=coarse).fits(hint) else None
            if new:
                first = first or g
                cost = LINES[0] + 3000 * (g / first - 1) + 5 * abs(shift)       # how long all the lines are, how even the two sides, how large the drawing, how far from the middle
                if best is None or cost < best[0]:
                    best = cost, new
                break
    if best:
        return best[1]
    OL.ORIENT["both"] = False
    return got


def silhouette(occ):
    """the page cells the machine itself covers in one view (flows left out), with what its outline encloses filled in"""
    ink = {k for k, cell in occ.items() if any(not q[2].startswith("flow ") for q in cell)}
    if not ink:
        return ink
    x0, x1 = min(k[0] for k in ink) - 1, max(k[0] for k in ink) + 1
    y0, y1 = min(k[1] for k in ink) - 1, max(k[1] for k in ink) + 1
    out, todo = {(x0, y0)}, [(x0, y0)]
    while todo:
        x, y = todo.pop()
        for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if x0 <= q[0] <= x1 and y0 <= q[1] <= y1 and q not in ink and q not in out:
                out.add(q)
                todo.append(q)
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)} - out


def heart(occ):
    """the point the eye takes for the middle of a machine, on the page: half-way between the middle of its outline and the
    point where its silhouette would balance. The outline is measured without the outermost twentieth of the silhouette on
    each side, so that a cord, a mast or the tip of a hose does not count; a grip or a wand counts for no more than its area"""
    cells, at = silhouette(occ), []
    if not cells:
        return None
    for k in (0, 1):
        v = sorted(q[k] for q in cells)
        n = len(v)
        cut = int(n * TRIM)
        at.append(CELL * ((v[cut] + v[n - 1 - cut] + 1) / 2 + sum(v) / n + 0.5) / 2)
    return at


def room_middle(d, slots):
    """the middle of the free stage: across, between the columns; up and down, between the labels above the machine (or
    the top of the page) and the step thumbnails"""
    st, table = stage_now(), slots_of(d)
    top = max([label_rect(d, d["labels"][i], s_)[0][3] for i, s_ in slots.items() if table[s_]["side"] == "T"] or [st[1]])
    return MIDDLE, (top + st[3]) / 2


def off_middle(d, scene, slots):
    """how far the machine stands from the middle of the free stage, in page px: (to the right, down)"""
    at, mid = heart(scene.views[0]["occ"]), room_middle(d, slots)
    return (at[0] - mid[0], at[1] - mid[1]) if at else (0.0, 0.0)


def settle(C, d, ext, got):
    """The search above finds how large the machine can be drawn; this finds where it stands. The machine belongs in the
    middle of the free stage, and the labels, the boxes and the close-up are ranged round it. Of all the places where it
    fits at this size, or up to SHRINK smaller, it takes the one nearest the middle, where each hundredth of its size
    weighs as much as PRICE px. The labels stay in their places if they can, and their lines get hardly longer (LONGER)"""
    if not got or "distance" in (d.get("view") or {}):
        return got
    c, dist, off, sc, slots = got
    dx, dy = off_middle(d, sc, slots)
    if math.hypot(dx, dy) <= NEAR or not layout_labels(Report(), C, d, ext, c, dist, sc, off):
        return got
    table, here = slots_of(d), off

    def lines(asg, dist_, off_):
        """the length of the labels' lines, straight from their places to their parts; what runs over the machine counts twice"""
        cam, F, out = OL.Camera(c, dist_, off=off_), OL.Frame(d), 0.0
        mx, my = off_[0] - here[0], off_[1] - here[1]
        for i, s_ in asg.items():
            r, S = label_rect(d, d["labels"][i], s_)[0], table[s_]
            x = r[0] + S["w"] * S.get("lx", 0.3) if S["side"] in "TB" else r[2] if S["side"] == "L" else r[0]
            y = r[3] if S["side"] == "T" else r[1] if S["side"] == "B" else r[1] + 10
            q = [p for p in cam.project([OL.spot(F, a) for a in d["labels"][i].get("anchors") or []]) if p]
            if q:
                p = min(q, key=lambda p: math.dist((x, y), p))
                n = max(1, round(math.dist((x, y), p) / CELL))
                over = sum((int((x + (p[0] - x) * k / n - mx) // CELL), int((y + (p[1] - y) * k / n - my) // CELL)) in body for k in range(n))
                out += math.dist((x, y), p) * (1 + over / n)
        return out
    body = silhouette(sc.views[0]["occ"])
    bent, long_ = BENT[0], lines(slots, dist, off)
    kept = dict(d, labels=[dict(l, slot=slots[i]) for i, l in enumerate(d["labels"])])
    coarse, hint = sample_cache(d, ext, OL.auto_distance(ext), fine=False), [0]
    ax, ay = 0.5 * OL.W - OL.P("OX") + off[0], 0.5 * OL.H - OL.P("OY") + off[1]       # drawn smaller, it shrinks towards this point
    at = heart(sc.views[0]["occ"])
    tries = []
    for g in SHRINK:
        x, y = dx + (ax - at[0]) * (1 - 1 / g), dy + (ay - at[1]) * (1 - 1 / g)
        x, y = x if abs(dx) > NEAR else 0.0, y if abs(dy) > NEAR else 0.0
        nx, ny = [min(STEPS, math.ceil(abs(w) / (NEAR / 2))) or 1 for w in (x, y)]
        for i in range(nx + nx // 3 + 1):       # all the way there, and a little beyond it if there is no room there
            for j in range(ny + ny // 3 + 1):
                u, v = x * i / nx, y * j / ny
                cost = math.hypot((x or dx) - u, (y or dy) - v) + PRICE * 100 * (g - 1)
                if cost < math.hypot(dx, dy) - NEAR:
                    tries.append((cost, g, (round(off[0] - u, 1), round(off[1] - v, 1))))
    tries.sort()
    fit = {}

    def stands(g, o, e):
        """this framing with the labels of e (in their places, or free to change them), or None"""
        if (g, o) not in fit:
            fit[(g, o)] = Scene(d, ext, c, dist * g, off=o, cache=coarse).fits(hint)
        if not fit[(g, o)]:
            return None
        q = Scene(d, ext, c, dist * g, off=o, cache=coarse)
        for fine in (False, True):          # the quick outline first
            if fine:
                q = Scene(d, ext, c, dist * g, fine=True, off=o)
                if q.problems(first_only=True):
                    return None
            s_ = layout_labels(Report(), C, e, ext, c, dist * g, q, o, bent)
            if not s_ or lines(s_, dist * g, o) > long_ * LONGER + 20:
                return None
        return (c, round(dist * g, 3), o, q, s_) if math.hypot(*off_middle(d, q, s_)) < math.hypot(dx, dy) - NEAR else None
    best = None
    for cost, g, o in tries[::3 if OL.ORIENT["both"] else 1]:       # (there every try weighs all the labels' places anew)
        new = stands(g, o, kept)
        if new:
            best = cost, new
            break
    if not OL.ORIENT["both"]:       # other places for the labels, where that brings the machine clearly nearer; a few tries, as this is slow
        for cost, g, o in tries[::3][:60 if bent < 2 else 12]:
            if best and cost > best[0] - NEAR:
                break
            new = stands(g, o, d)
            if new:
                return new
    if not best:
        return got
    c, dist, off, sc, slots = best[1]
    again = layout_labels(Report(), C, d, ext, c, dist, sc, off, bent)      # where it stands now, other places may be much nearer to the parts
    if again and lines(again, dist, off) < 0.75 * lines(slots, dist, off):
        slots = again
    return c, dist, off, sc, slots


def _frame(R, C, d, ext):
    """Choose the framing (distance, centre along the axis, page shift) and the label slots together: the largest
    drawing that keeps 16 px from every block in every view and leaves a clean label layout. With view.distance
    given, only check it. Returns (center, dist, off, scene, slots) or None. The page shifts tried here are few and coarse:
    they serve to find the size, and settle() then finds the place."""
    v = d.get("view") or {}
    mid = (ext[0] + ext[1]) / 2
    base = OL.auto_distance(ext)
    if "distance" in v:
        center, off = v.get("center", mid), tuple(v.get("offset", (0, 0)))
        sc = Scene(d, ext, center, v["distance"], fine=True, off=off)
        probs = sc.problems()
        if probs:
            R.err("view/distance", "with distance %g the drawing does not fit the page: %s" % (v["distance"], describe(probs[0])),
                  "Leave view.distance out and the build chooses the largest framing that fits.")
            return None
        slots = layout_labels(R, C, d, ext, center, v["distance"], sc, off)
        if not slots:
            if not R.errors:
                explain_labels(R, d, sc, {i: l["slot"] for i, l in enumerate(d["labels"]) if l.get("slot")}, C, ext)
            return None
        return center, v["distance"], off, sc, slots
    L = ext[1] - ext[0]
    centers = [v["center"]] if "center" in v else [mid, mid - 0.05 * L, mid + 0.05 * L]
    coarse, hint = sample_cache(d, ext, base, fine=False), [0]

    def smallest(c, off, top, iters=6):
        lo, hi = 0.5, top
        if not Scene(d, ext, c, base * hi, off=off, cache=coarse).fits(hint):
            return None
        for _ in range(iters):
            m = (lo + hi) / 2
            if not Scene(d, ext, c, base * m, off=off, cache=coarse).fits(hint):
                lo = m
            else:
                hi = m
        return hi
    cands = []
    for c in centers:   # first where along the axis, then how high on the page, for the best centre only
        f = smallest(c, (0.0, 0.0), 3.2)
        if f is not None:
            cands.append((f, c, (0.0, 0.0)))
    c_best = min(cands)[1] if cands else centers[0]
    for oy in (-30.0, -60.0, -90.0, 30.0):
        f = smallest(c_best, (0.0, oy), min(cands)[0] if cands else 3.2)
        if f is not None:
            cands.append((f, c_best, (0.0, oy)))
    if not cands:
        probs = Scene(d, ext, mid, base * 3.2, cache=coarse).problems()
        R.err("view", "even drawn small, the drawing does not fit the page: %s" % "; ".join(describe(x) for x in probs[:3]),
              "Move or shorten that part, nudge that step's camera and pan less, or keep its flows inside the machine.")
        return None
    cands.sort()
    f0, c0, o0 = cands[0]
    for ox in (-40.0, 40.0):   # a little left or right of the best
        f = smallest(c0, (ox, o0[1]), f0)
        if f is not None:
            cands.append((f, c0, (ox, o0[1])))
    cands.sort()
    seen, tried = set(), 0
    for f, c, off in cands:
        key = (round(f, 3), c, off)
        if key in seen:
            continue
        seen.add(key)
        tried += 1
        if tried > 8:
            break
        dist = base * f
        q = Scene(d, ext, c, dist * 1.03, off=off, cache=coarse)   # the labels on the quick outline first
        if not layout_labels(Report(), C, d, ext, c, dist * 1.03, q, off):
            continue
        for _ in range(8):   # confirm with the fine outline, then the labels
            sc = Scene(d, ext, c, dist, fine=True, off=off)
            if not sc.problems(first_only=True):
                break
            dist *= 1.03
        else:
            continue
        if off[1] and any(sh.get("windows") for p in d["parts"] for sh in p["shapes"]):
            # a long hull is as wide as the page allows at many heights: of those, the one nearest the middle, so that the
            # labels above it and below it are equally near
            for k in range(6):
                low = (off[0], round(off[1] * k / 6, 1))
                q = Scene(d, ext, c, dist, fine=True, off=low)
                if not q.problems(first_only=True) and layout_labels(Report(), C, d, ext, c, dist, q, low):
                    sc, off = q, low
                    break
        slots = layout_labels(R, C, d, ext, c, dist, sc, off)
        if R.errors:
            return None
        if slots:
            return c, round(dist, 3), off, sc, slots
    # no candidate leaves room for the labels: draw it a little smaller (level, then lowered or raised), checking the
    # labels on the quick outline first and confirming on the fine one
    f0, c0, o0 = cands[0]
    sc = None

    def grow(c, f, offs, steps, k):
        nonlocal sc
        for off in offs:
            dist = base * f
            for _ in range(steps):
                dist *= k
                q = Scene(d, ext, c, dist, off=off, cache=coarse)
                if q.problems(first_only=True) or not layout_labels(Report(), C, d, ext, c, dist, q, off):
                    continue
                sc = Scene(d, ext, c, dist, fine=True, off=off)
                if sc.problems(first_only=True):
                    continue
                slots = layout_labels(R, C, d, ext, c, dist, sc, off)
                if R.errors:
                    return False
                if slots:
                    return c, round(dist, 3), off, sc, slots
        return None
    got = grow(c0, f0, [(0.0, 0.0), (0.0, 30.0), o0, (0.0, -30.0)], 12, 1.04)
    if got is False:
        return None
    if got:
        return got
    for c in centers:   # the other centres along the axis
        if c == c0:
            continue
        got = grow(c, f0, [(0.0, 0.0), (0.0, 30.0)], 10, 1.05)
        if got is False:
            return None
        if got:
            return got
    if sc is None:
        sc = Scene(d, ext, c0, base * f0 * 1.5, fine=True, off=o0)
    wide = too_wide(d, sc)
    if wide and wide[2] <= 2:       # a low, broad machine that stands up: small enough to pass between the labels, if that still shows it (else it is refused)
        got = grow(c0, sc.dist * wide[2] / base / 1.04, [(0.0, 0.0), (0.0, 60.0), (0.0, -60.0)], 6, 1.04)
        if got is False:
            return None
        if got:
            return got
    explain_labels(R, d, sc, {i: l["slot"] for i, l in enumerate(d["labels"]) if l.get("slot")}, C, ext)
    return None


def smaller(d, i, need):
    """how to make a side box this much lower: the height its picture has now (the build may have chosen it) and the caption
    that sets the box's height, both as numbers to write"""
    b = d["boxes"][i]
    wide = SC.is_wide(b)
    lines = [frame_lines(b, f, len(b["frames"])) for f in b["frames"]] if wide else caption_lines(b, i)[0]
    now = SC.height_of(b, SC.FRAME_H if wide else 108)
    to, most = math.floor(now - need), max(lines or [0])
    cut = "shorten the caption%s of %s %s, now %d lines (the longest sets the box's height, a line is 15 px)" % ("s" if lines.count(most) > 1 else "", "frame" if wide else "column", " and ".join(str(i + 1) for i, v in enumerate(lines) if v == most), most)
    if to < SC.RANGES["height"][0]:
        return "A lower picture cannot make up for that (it is %d px high now, at least %d): %s." % (now, SC.RANGES["height"][0], cut)
    return "Write \"height\": %d or less in its bookPicture (it is %d now; left out, the build chooses it, and a larger number makes the box longer), or %s." % (to, now, cut)


def check_blocks(R, d, slots):
    """the page's own first rule, on the build side: every text block and control keeps 16 px from every other, in
    the opening view and in every step (the labels in their slots, the measured title, intro, boxes and captions)"""
    seen = set()
    low = page_blocks(d).get("the side box 2")
    foot = LAYOUT["wide"]["bottom"] if SC.is_wide((d.get("boxes") or [0, 0])[1]) else 786
    if low and low[3] > foot:
        R.err("boxes/1", "the second box runs %.0f px past the bottom of the page" % math.ceil(low[3] - foot), smaller(d, 1, low[3] - foot))
    for k in captions_of(d):
        bl = page_blocks(d, k)
        for i, l in enumerate(d["labels"]):
            if i in slots:
                bl["the label for '%s'" % l["part"]] = label_rect(d, l, slots[i])[0]
        names = [n for n in bl if "of the page" not in n]   # the page's edges bound only the drawing
        for x in range(len(names)):
            for y in range(x + 1, len(names)):
                g = gap(bl[names[x]], bl[names[y]])
                if g < 16 - 0.5 and (names[x], names[y]) not in seen:
                    seen.add((names[x], names[y]))
                    where = "the opening page" if k is None else "the switched-off page" if k == "off" else "step %d" % (k + 1)
                    fix = fix_for(names[x], names[y])
                    if "side box" in names[x] + names[y]:   # say how much to cut
                        fix = smaller(d, 0 if "side box 1" in names[x] + names[y] else 1, 16 - g)
                    R.err("layout", "in %s, %s and %s are %.0f px apart (16 needed)" % (where, names[x], names[y], g), fix)


def fix_for(a, b):
    both = a + " " + b
    if "title" in both:
        return "Shorten the title (it is set large, on one line)."
    if "caption" in both:
        return "Shorten that step's caption."
    if "side box" in both:
        return "Shorten the box captions, or give its picture a smaller \"height\"."
    if "intro" in both:
        return "Shorten the intro."
    return "Shorten the text of one of them."


# ---------------- the lens: does the close-up show the step's parts? ----------------
def lens_shapes(d, L):
    own = shape_owner(d)
    out = []
    for it in L.get("show", []):
        if it["use"] in own:
            pid, sh = own[it["use"]]
            if "at" in it and sh.get("type") == "blades":
                ats = sh["at"] if isinstance(sh["at"], list) else [sh["at"]]
                sh = dict(sh, at=[a for a in ats if any(abs(a - x) < 1e-6 for x in it["at"])] or ats)
            out.append((pid, sh, bool(it.get("section") or it.get("clip"))))
    return out


def lens_gate(R, d):
    """every close-up, chosen by the build or written by hand, measured the same way (lens.py) and refused when a
    reader could not make it out; the message gives the measured fact and one fix the build has tried"""
    done = d.get("_lens_metrics") or {}
    ext = OL.extent(d)
    words = d.get("_lens_words") or {}
    for i, st in enumerate(d["steps"]):
        MX.use(d, MX.ref(d, st))
        MV.look(d, st)
        look = list((words.get(i) or {}).get("look") or st.get("zone") or [])
        cap = (st.get("lens") or {}).get("caption", "")
        bad = LN.caption_check(d, st, look, cap)
        if bad:
            (R.warn if d.get("_free") else R.err)("steps/%d/lens/caption" % i, "the close-up of step %d does not show what it names: %s" % (i + 1, bad[0]), bad[1])
            if not d.get("_free"):
                continue
        lost = LN.not_there(d, cap, done.get(i) or {}) if d.get("_free") and not bad else []
        if lost:
            R.warn("steps/%d/lens/caption" % i, "the caption of step %d's close-up speaks of %s, and the circle does not show %s" % (i + 1, " and ".join("the %s ('%s')" % q for q in lost), "it" if len(lost) == 1 else "them"),
                   "Look at both: \"look\": [%s]; or caption only what the circle shows." % ", ".join('"%s"' % x for x in dict.fromkeys(look + [n for _, n in lost])))
        asked = (words.get(i) or {}).get("look") or []
        if isinstance(st.get("lens"), dict) and "eye" in st["lens"] and st["lens"].get("show") and asked and not bad:
            gone = LN.unseen(d, st["lens"], asked, done.get(i) or {}, {n for _, n in lost}) if list(asked) != list(st.get("zone") or []) else []       # (the parts of the step, looked at because nothing was asked for, may be more than one circle holds)
            if gone:
                R.warn("steps/%d/lens/look" % i, "the close-up of step %d does not show all that its look names: %s" % (i + 1, "; ".join("'%s' is not seen (%s)" % q[:2] for q in gone)),
                       ("Zoom out (\"zoom\": %.2g)" % (0.6 * (words[i].get("zoom") or 1)) if any(q[2] for q in gone) else "Hide what stands before it (\"hide\")") + ", name the whole parts in place of single pieces, or take out of \"look\" what the step can do without.")
            away = LN.turned_away(d, st, st["lens"], [x for x in LN.caption_order(d, look, cap) if set(LN.caption_head(cap)) & LN.vocab(d, {x}, None)] or look[:1]) if d.get("_free") else None
            if away:
                R.warn("steps/%d/lens" % i, "'%s' turns out of the close-up of step %d: the circle stands still, and somewhere on each round %s of it is in it" % (away[0], i + 1, "only %.0f%%" % (away[1] * 100) if away[1] >= 0.005 else "nothing"),
                       LN.round_and_round(d, st, asked, words[i], cap, away[0], None, ext) + ". (A part that swings or slides is followed; one that turns on and on is not.)")
        fl = LN.flow_named(d, st, cap, (st.get("lens") or {}).get("marks"))
        if fl:
            R.err("steps/%d/lens" % i, "the close-up of step %d does not show what it names: %s" % (i + 1, fl[0]), fl[1])
            continue
        more = LN.more_checks(d, st, look, cap, st.get("lens") or {}, d.get("_lens_metrics", {}).get(i) or LN.measure_view(d, st.get("lens") or {}, set(look)), d) if isinstance(st.get("lens"), dict) and "eye" in st["lens"] else []
        if more:
            R.err("steps/%d/lens" % i, "the close-up of step %d does not show what it names: %s" % (i + 1, more[0][1]), {"tiny": "Name the part's shape and look at it alone, or make it bigger.", "still": "Give the step a moment when it moves: hold the liquid's quantity.", "action": "Give the part a move (parts[].move) and an event or hold that moves it in this step.", "featureless": "Give it more shape: pins (an array of thin cylinders), a rim, a key; see reference/spec.md, shapes."}.get(more[0][0], "See the lens section of reference/spec.md."))
            continue
        mom = LN.moment_checks(d, st, look, LN.step_state(d, st), cap)
        if mom:
            R.err("steps/%d/hold" % i, "the close-up of step %d cannot show its subject at this moment: %s" % (i + 1, mom[0][1]), mom[0][2])
            continue
        if i > 0 and LN.same_picture(st.get("lens"), d["steps"][i - 1].get("lens")):
            R.err("steps/%d/lens" % i, "the close-up of step %d is the same picture as step %d's (same view, same marks)" % (i + 1, i),
                  "Make its moment look different: a liquid that only boils near the top of the heat (\"bubbles\": a quantity that rises late), a hold, or another part to look at." if any(sh.get("type") == "contents" for _, sh in LN.subject_shapes(d, look)) else
                  "Let it look at something else: another piece in \"look\" (%s), the same from nearer (\"zoom\": 1.8), or another moment (\"%s\")." % (", ".join('"%s"' % n for n in [sh["name"] for p in d["parts"] if p["id"] in (st.get("zone") or []) for sh in p["shapes"] if sh["name"] not in look and not sh.get("auto")][:3]) or "a part of this step's zone", "play" if d.get("_free") else "hold"))
            continue
    if not d.get("_free"):
        away_from_cut(R, d)
    plain_closeups(R, d)
    for i, st in enumerate(d["steps"]):
        if i in done or (R.errors and any(e.startswith("steps/%d/lens" % i) for e in R.errors)):
            continue
        zone = set(st.get("zone") or [])
        MX.use(d, MX.ref(d, st))
        MV.look(d, st)
        m = LN.measure_view(d, st["lens"], zone)
        fails = LN.gate_fails(m)
        if not fails:
            continue
        view, m2, f2 = LN.solve(d, zone, {}, None, ext)
        fix = ("Leave eye, at and fov out of this step's lens: the build's own view of %s reads (it covers %.0f%% of the circle, %.0f%% unobstructed)."
               % (", ".join(sorted(zone)), m2["share"] * 100, m2["unob"] * 100)) if view and not f2 else "Look at a bigger or more open part in this step."
        R.err("steps/%d/lens" % i, "the close-up of step %d is not readable: %s" % (i + 1, fails[0][1]), fix)


def away_from_cut(R, d):
    """a close-up of a body that is cut open, taken from behind the cut, shows its back"""
    F = OL.Frame(d)
    for i, st in enumerate(d["steps"]):
        L = st.get("lens") or {}
        named = {sh["name"] for p in d["parts"] for sh in p["shapes"] if sh.get("type") == "body" and (p["id"] in (st.get("zone") or []) or sh["name"] in (st.get("zone") or []))}
        for it in L.get("show") or []:
            sh = BD.KNOWN.get(it["use"])
            w = IN.cut_of(sh) if sh and it["use"] in named and it.get("section") else None
            if w and L.get("eye") and all(f.flat(OL.loc(*F.point(L["eye"])))[2] <= 0 for f in IN.faces(w)):
                R.warn("steps/%d/lens" % i, "the close-up of step %d looks at '%s' from behind its cut: the reader sees its closed back" % (i + 1, it["use"]), "Write \"from\": \"front\" in this step's lens (or \"end\"), or name in \"look\" the hollow or the piece that the step is about.")


def lens_view_check(R, d):
    """Project each step's close-up with a small depth buffer and count how much of the lens the step's own parts
    fill where nothing else covers them."""
    F = OL.Frame(d)
    G = 48
    hw = d.get("_half") or [-100, 80]
    for i, st in enumerate(d["steps"]):
        MX.use(d, MX.ref(d, st))
        MV.look(d, st)
        L = st["lens"]
        E = OL.loc(*F.point(L["eye"]))
        T = OL.loc(*F.point(L["at"]))
        f = [T[k] - E[k] for k in range(3)]
        Dt = math.sqrt(sum(c * c for c in f)) or 1
        f = [c / Dt for c in f]
        up = (1.0, 0.0, 0.0) if abs(f[0]) < 0.9 else (0.0, 1.0, 0.0)
        r = [f[1] * up[2] - f[2] * up[1], f[2] * up[0] - f[0] * up[2], f[0] * up[1] - f[1] * up[0]]
        rl = math.sqrt(sum(c * c for c in r)) or 1
        r = [c / rl for c in r]
        u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
        t = math.tan(math.radians(L["fov"]) / 2)
        step_len = max(1e-3, 1.6 / (G / 2 / (t * Dt)))
        ex = math.hypot(E[0], E[2]) or 1
        nx, nz = E[0] / ex, E[2] / ex
        zbuf = {}
        zone = set(st.get("zone") or [])
        seen_zone = set()    # cells where a part of the step lands, hidden or not
        for pid, sh, half in lens_shapes(d, L):
            mat = sh.get("material")
            role = ((d.get("materials") or {}).get(mat) or {}).get("role", mat) if isinstance(mat, str) else None
            clear = role in OL.CLEAR   # see-through: it hides nothing behind it
            sub = {"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}
            flat = d.get("_half") and sh.get("clip")
            pts = OL.sample_parts(sub, step_len, 64, solid=True)
            if len(pts) > 60000:
                pts = pts[:: len(pts) // 60000 + 1]
            for p in pts:
                ph = math.degrees(math.atan2(p[0], p[2]))
                if half and hw[0] <= ph <= hw[1] or flat and hw[0] < ph < hw[1]:   # the lens's half section removes this wedge
                    continue
                v = (p[0] - E[0], p[1] - E[1], p[2] - E[2])
                z = v[0] * f[0] + v[1] * f[1] + v[2] * f[2]
                if z <= 1e-6:
                    continue
                X = (v[0] * r[0] + v[1] * r[1] + v[2] * r[2]) / z / t
                Y = (v[0] * u[0] + v[1] * u[1] + v[2] * u[2]) / z / t
                if X * X + Y * Y > 1:
                    continue
                ix, iy = int((X + 1) / 2 * G), int((Y + 1) / 2 * G)
                for c in ((ix, iy), (ix + 1, iy), (ix, iy + 1), (ix + 1, iy + 1)):
                    if pid in zone:
                        seen_zone.add(c)
                    if clear and pid not in zone:
                        continue
                    if c not in zbuf or z < zbuf[c][0]:
                        zbuf[c] = (z, pid, sh.get("name", ""))
        for m in L.get("marks") or []:   # the step's flow drawn in the lens is part of what it shows
            if m.get("type") != "flow":
                continue
            qs = [OL.loc(*F.point(q)) for q in m.get("points") or []]
            for qa, qb in zip(qs, qs[1:]):
                for j in range(12):
                    t_ = j / 12
                    q = [qa[c] + (qb[c] - qa[c]) * t_ for c in range(3)]
                    v = (q[0] - E[0], q[1] - E[1], q[2] - E[2])
                    z = v[0] * f[0] + v[1] * f[1] + v[2] * f[2]
                    if z <= 1e-6:
                        continue
                    X = (v[0] * r[0] + v[1] * r[1] + v[2] * r[2]) / z / t
                    Y = (v[0] * u[0] + v[1] * u[1] + v[2] * u[2]) / z / t
                    if X * X + Y * Y <= 1:
                        ix, iy = int((X + 1) / 2 * G), int((Y + 1) / 2 * G)
                        for dx in (-1, 0, 1):
                            for dy in (-1, 0, 1):
                                zbuf[(ix + dx, iy + dy)] = (0.0, next(iter(zone)) if zone else "", "")
                                seen_zone.add((ix + dx, iy + dy))
        disc = math.pi * (G / 2) ** 2
        vis = sum(1 for z, pid, nm in zbuf.values() if pid in zone) / disc
        what = ", ".join(sorted(zone))
        asked = "look" in (d.get("_lens_words") or {}).get(i, {})
        if vis < 0.03:
            cover = {}
            for c in seen_zone:
                if c in zbuf and zbuf[c][1] not in zone:
                    k = (zbuf[c][1], zbuf[c][2])
                    cover[k] = cover.get(k, 0) + 1
            if len(seen_zone) / disc < 0.03:
                R.err("steps/%d/lens" % i, "the close-up of step %d does not take in %s: %s" % (i + 1, what, "it is outside the view" if not seen_zone else "it is too small there"),
                      "Look at those parts (look: [...]) and zoom out (zoom below 1)." if not asked else "Zoom out (zoom below 1) or look from another side (from).")
            else:
                (pid, nm) = max(cover, key=cover.get) if cover else ("", "")
                R.err("steps/%d/lens" % i, "the close-up of step %d shows %s hidden behind %s" % (i + 1, what, ("shape '%s' of part '%s'" % (nm, pid)) if pid else "another part"),
                      "Add hide: [\"%s\"], use recipe inside (the housing cut open), or look from another side." % (nm or pid))
        elif vis < 0.10:
            R.warn("steps/%d/lens" % i, "the close-up of step %d shows %s small or partly hidden (%.0f%% of the lens)" % (i + 1, what, vis * 100),
                   "Zoom in (zoom 1.5), or hide what is in front.")


# ---------------- plain words: checks on the writing ----------------
UNIT_RE = re.compile(r"\b\d[\d.,]*\s?(rpm|km/h|mph|km|kg|mm|cm|m|kw|kW|W|watts?|volts?|V|\u00b0C|\u00b0F|degrees|bar|psi|hp|tonnes?|tons?|litres?|liters?|%)(?![^\W\d_])")
# a magnitude in words is still a figure: "thousands of times a minute" needs a source, or a comparison instead
MAGNITUDE_RE = re.compile(r"\b(hundreds|thousands|millions|billions|dozens|tens of thousands) of\b|\b\d[\d,]* times (a|per|each) (second|minute|hour)\b", re.I)


UPRIGHT_WORDS = ("blender", "shaver", "razor", "trimmer", "hair clipper", "frother", "kettle", "mixer", "coffee maker", "coffee machine", "(?<!angle )grinder", "juicer", "food processor", "water heater", "boiler",
                 "lamp", "lighthouse", "water tower", "toothbrush", "drill press", "cocktail shaker")


def plain_closeups(R, d):
    """a close-up with nothing in it but boxes and cylinders, seen flat"""
    for i, st in enumerate(d["steps"]):
        m, look = (d.get("_lens_metrics") or {}).get(i), ((d.get("_lens_words") or {}).get(i) or {}).get("look") or st.get("zone") or []
        S = [sh for _, sh in LN.subject_shapes(d, look) if not sh.get("auto")]
        if m and len(S) > 1 and all(sh["type"] in LN.PLAIN for sh in S) and m.get("depth", 1) < 0.03 and m.get("detail", 1) < 0.15:
            R.warn("steps/%d/lens" % i, "the close-up of step %d shows only plain blocks (%s), seen flat: nothing in it says what they are" % (i + 1, ", ".join(sh["name"] for sh in S[:4])),
                   "Give them what one would know them by (a motor: its copper windings, a brass ring, a cooling fan; a case: a collar where a shaft leaves it), or look at a part that has a shape of its own.")


def solid_grip(R, d):
    """an uncut grip below a lying case that is cut open (held_tool says it of a drill)"""
    if any("grip is a closed block" in w for w in R.warnings) or d.get("orientation") == "upright" or not ((d.get("cut") or {}).get("layers")):
        return
    for p in d["parts"]:
        S = [sh for sh in p["shapes"] if not sh.get("auto")]
        G = [sh for sh in S if sh["type"] == "plate" and sh.get("plane", "side") == "side" and not sh.get("clip") and isinstance(sh.get("phi"), (int, float)) and abs(sh["phi"] - 90) < 20 and sh.get("thickness", 0) >= 0.8]
        if re.search(r"\b(?:handle|grip)\b", "%s %s" % (p["id"], p.get("name", "")), re.I) and G and all(sh["type"] in ("plate", "box") for sh in S):
            R.warn("parts/" + p["id"], "the case is cut open, and its grip '%s' is one solid block" % (G[0].get("name") or p["id"]),
                   "Cut its near half away, so that the switch and the wires in it are seen: py scripts/start.py --section \"A handle cut open\" prints the pieces.")


def chopped_at_once(R, d):
    """food that is chopped by the speed itself is fine the moment the machine runs, and whole again when it stops"""
    qs = (d.get("motion") or {}).get("quantities") or {}
    for p in d["parts"]:
        for sh in p["shapes"]:
            q = (sh.get("pieces") or {}).get("chop") if sh.get("type") == "contents" else None
            if q in qs and qs[q].get("type") not in ("latch", "state") and LN.rise_time(d, q) < 3 and not any(q in LN.holds(st) for st in d["steps"]):
                R.warn("parts/%s" % p["id"], "the pieces follow '%s', which comes up at once: they are chopped as soon as the machine runs, and alike in every step" % q,
                       "Give them a slow quantity of their own, and let each step hold it (0 whole, 1 fine): py scripts/start.py --section \"What a liquid's motion\", Food that gets finer.")


def check_open(R, d, ext):
    """a standing machine's housing is closed at the bottom: an open tube looks broken as soon as it is cut"""
    if d.get("orientation") != "upright" or d.get("hangs"):
        return
    import solids as SO
    for pi, p in enumerate(d["parts"]):
        for i, sh in enumerate(p["shapes"]):
            if sh.get("type") != "revolve" or not sh.get("outer") or DT.role_of(d, (sh.get("materials") or [sh.get("material")])[0]) in OL.CLEAR:
                continue
            prof = sh["profile"]
            s0, s1 = min(q[1] for q in prof), max(q[1] for q in prof)
            low = [q[0] for q in prof if q[1] <= s0 + 0.05 * (s1 - s0) + 1e-9]
            inner = min(low)
            if inner <= 0.35 * max(low) or s0 > ext[0] + 0.25 * (ext[1] - ext[0]):
                continue
            closed = False
            for q in d["parts"]:
                for x in q["shapes"]:
                    if x is sh or x.get("type") not in ("revolve", "lathe") or x.get("spool"):
                        continue
                    pr = [(z[0], z[1]) for z in x["profile"]] + ([(0.0, x["profile"][-1][1]), (0.0, x["profile"][0][1])] if x["type"] == "lathe" else [])
                    for k in range(8):
                        y = s0 - 0.03 * (s1 - s0) + (0.2 * (s1 - s0)) * k / 7
                        h = EX.hits(pr, y + 1e-6)
                        if len(h) >= 2 and h[0] >= 0.8 * inner and h[-1] <= 0.3 * inner:
                            closed = True
            if not closed:
                R.err("parts/%d/shapes/%d" % (pi, i), "the housing of part '%s' has no bottom: cut open, it is an empty tube standing on its edge" % p["id"],
                      "Draw it as a \"housing\" (its outline from the bottom up, a wall thickness; it has a floor by itself, and \"feet\"), or close the profile across the axis at s = %g." % s0)


def check_names(R, C, d):
    """the small labels: a bare, correct name for a part (or a piece of one) that has no label of its own"""
    names = d.get("names")
    if names is None:
        return
    if not isinstance(names, list) or len(names) > LIMITS["names"]:
        R.err("names", "should list at most %d small labels" % LIMITS["names"], "With the labels that makes a full page; name the parts a reader would ask about.")
        return
    labelled = {l.get("part") for l in d.get("labels") or [] if isinstance(l, dict)}
    taken = {LA.lower(str(C.parts[p].get("name", ""))): "the label of '%s'" % p for p in labelled if p in C.parts}
    for i, n in enumerate(names):
        p = "names/%d" % i
        if not check_keys(R, p, n, {"part", "name", "shape", "anchors", "fork"}, {"part"}):
            continue
        part = C.parts.get(n.get("part"))
        if part is None:
            R.err(p + "/part", "unknown part %r" % (n.get("part"),), "Name a part id from parts.")
            continue
        piece = [k for k in ("shape", "anchors", "fork") if k in n]
        shapes = [sh for sh in part.get("shapes") or [] if isinstance(sh, dict)]
        mine = [sh["name"] for sh in shapes if isinstance(sh.get("name"), str)]
        many = "fork" in n and isinstance(n["fork"], int) and not isinstance(n["fork"], bool)
        if many:
            if "shape" not in n or "anchors" in n:
                R.err(p + "/fork", "a number of prongs needs the shape whose pieces they go to", "{\"shape\": \"compStators\", \"fork\": 2}; or list two or three points or shapes.")
                continue
            if n["fork"] not in (2, 3):
                R.err(p + "/fork", "a fork has two or three prongs", "Write 2 or 3.")
                continue
        elif len(piece) > 1:
            R.err(p, "a small label points with one of shape, anchors or fork, not %s" % " and ".join(piece), "shape: a named piece of the part; anchors: points of it, the first that shows is used; fork: two or three like pieces, a line to each.")
            continue
        if n["part"] in labelled and not piece:
            R.err(p + "/part", "'%s' has a label already" % n["part"], "Name a piece of it (\"shape\", \"anchors\" or \"fork\"), or another part.")
            continue
        for k in ([n["shape"]] if "shape" in n else []) + ([x for x in n["fork"] if not isinstance(x, list)] if isinstance(n.get("fork"), list) else []):
            if k not in mine:
                R.err(p + ("/shape" if "shape" in n else "/fork"), "part '%s' has no shape named %r" % (n["part"], k), "Its named shapes: %s." % (", ".join(mine) or "none; give the shape a \"name\", or use anchors"))
        if many and any(sh.get("name") == n["shape"] and not (sh.get("type") == "array" or sh.get("type") == "blades") for sh in shapes):
            R.err(p + "/fork", "'%s' is one piece, so there is nothing to fork to" % n["shape"], "A number of prongs is for rows of blades and arrays; else list two or three points or shapes.")
        if piece and "name" not in n:
            R.err(p + "/name", "a piece of a part needs its own name", "What a mechanic would call it, in plain words: \"Fuel nozzles\".")
            continue
        t = n.get("name", part.get("name", ""))
        check_text(R, p + "/name", t, LIMITS["name"], name="small label")
        if isinstance(t, str) and t.strip():
            if re.search(r"[.,:;!?]", t) or t != t.strip():
                R.err(p + "/name", "a small label is a bare name, without punctuation", "Say what the part does in a label, or leave it to the reader.")
            elif re.search(r"\b[A-Z]{2,}\b|[a-z][A-Z]|_|\d", t):
                R.err(p + "/name", "%r reads like a code, not a name" % t, "Write the plain name in full: \"Fan blades\", not \"HPC\" or \"fanRow\".")
            elif not t[0].isupper() and not (t[0].isalpha() and t[0].lower() == t[0].upper()):      # (a script without capitals has nothing to write large)
                R.err(p + "/name", "a small label starts with a capital letter", "As the labels do: \"Nose cone\".")
            if text_width(t, 12) > 150:
                R.err(p + "/name", "this name is too long to stand beside its part", "Use one to three short words.")
            low = LA.lower(t)
            if low in taken:
                R.err(p + "/name", "%r is already the name of %s" % (t, taken[low]), "Every name stands on the page once; one label may fork to like parts.")
            taken.setdefault(low, "another small label")
        for j, a in enumerate(n.get("anchors") or []):
            point3(R, C, p + "/anchors/%d" % j, a)
        if "anchors" in n and not 1 <= len(n["anchors"]) <= 6:
            R.err(p + "/anchors", "should be 1 to 6 points", "[[r, s, phi], ...] on the part; the first that shows is used.")
        if isinstance(n.get("fork"), list):
            if not 2 <= len(n["fork"]) <= 3:
                R.err(p + "/fork", "a fork has two or three prongs", "One for each of the like pieces.")
            for j, a in enumerate(n["fork"]):
                if isinstance(a, list):
                    point3(R, C, p + "/fork/%d" % j, a)
        elif "fork" in n and not many:
            R.err(p + "/fork", "should be 2, 3 or a list", "2 with a shape, or two or three points or shape names.")


def hidden_flows(R, d):
    """a stream inside an opaque pipe is not seen on the big drawing, only as dots in a close-up of that pipe, and nothing on the page would say so"""
    F = OL.Frame(d)
    pipes = [(p["id"], sh.get("name") or p["name"], sh["radius"], [OL.loc(*F.point(q)) for q in sh["path"]]) for p in d["parts"] for sh in p["shapes"]
             if sh.get("type") == "tube" and isinstance(sh.get("path"), list) and not sh.get("clip") and DT.role_of(d, sh.get("material")) not in OL.CLEAR]
    for i, f in enumerate(d.get("flows") or []):
        if not f.get("path") or f.get("spread"):
            continue
        P = [OL.loc(*F.point(q)) for q in f["path"]]
        P = [tuple(a[j] + (b[j] - a[j]) * k / 8 for j in range(3)) for a, b in zip(P, P[1:]) for k in range(8)] + P[-1:]
        inside, who = 0, {}
        for q in P:
            n = next(((k, n) for k, n, r, L in pipes if min(SO.rod(q, a, b, 0.9 * r) for a, b in zip(L, L[1:])) == 0), None)
            if n:
                inside += 1
                who[n] = who.get(n, 0) + 1
        close = [(s["lens"].get("look") if isinstance(s.get("lens"), dict) else None) or s["zone"] for s in d["steps"] if any(x["flow"] == f["id"] for x in s.get("flows") or [])]
        if inside >= 0.6 * len(P) and not any({k for k, _ in who} >= set(z) for z in close):
            thick = max(r for _, n, r, _ in pipes if any(n == m for _, m in who))
            R.warn("flows/%d/path" % i, "the flow '%s' runs inside %s, which is not see-through, so the reader never sees it" % (f["id"], " and ".join("'%s'" % n for _, n in who)),
                   "A current is drawn on the outside of its cord or wire: move the points of the path toward the reader by its radius (%.2f), which is a few degrees of phi, as the starter `hand-tool` does." % thick if f.get("kind") == "electric" else
                   "Make the pipe of plastic-clear, cut it open (\"bore\" and \"clip\"), or give the flow a step whose zone is that pipe alone: its close-up then shows the stream.")


def open_side(R, d, sight, cam):
    """does the reader look into the opening that a box of space has cut, or does the half that stays stand before it?"""
    lo, hi = [min(n.lo[k] for n in sight.nodes) for k in range(3)], [max(n.hi[k] for n in sight.nodes) for k in range(3)]
    B = (d.get("cut") or {}).get("boxes") or {}
    for name, w in B.items():
        if sum(v is not None for v in w["lo"] + w["hi"]) < 2:         # a flat cut lies open to whoever stands before it
            continue
        a, b = [max(x, y) if y is not None else x for x, y in zip(lo, w["lo"])], [min(x, y) if y is not None else x for x, y in zip(hi, w["hi"])]
        if any(y - x < 1e-6 for x, y in zip(a, b)):
            continue
        a[2], b[2] = a[2] - 0.6 * (a[2] - lo[2]), a[2]         # what one looks for through it lies behind it
        P = [tuple(a[k] + (b[k] - a[k]) * (q[k] + 0.5) / 5 for k in range(3)) for q in ((i, j, l) for i in range(5) for j in range(5) for l in range(5))]
        skin = Sight.__new__(Sight)         # and only what the box itself opens can turn it away
        skin.L, skin.nodes = sight.L, [n for n in sight.nodes if name in (n.clip, n.gone)]

        def free(cam):
            before, n = {}, 0
            for p in P:
                if skin.sees(p, None, cam, B):
                    n += 1
                else:
                    k = skin.before.sh.get("name") or skin.before.pid
                    before[k] = before.get(k, 0) + 1
            return n / max(1, len(P)), before
        now, before = free(cam)
        if now >= 0.4:
            continue
        was, best = OL.ORIENT["seen"], (now + 0.2, None)
        for s_ in ("left", "right", "front", "above"):
            OL.ORIENT["seen"] = None if s_ == "left" else s_
            best = max(best, (free(OL.Camera(cam.center, cam.dist, off=cam.off))[0], s_), key=lambda q: q[0])
        OL.ORIENT["seen"] = was
        R.warn("cut/boxes/" + name, "the opening turns away from the reader: %d%% of what lies in it is behind %s" % (round(100 * (1 - now)), " and ".join("'%s'" % k for k in sorted(before, key=lambda k: -before[k])[:2])),
               ("Write \"seen\": \"%s\" in the file: from there %d%% of it is open. " % (best[1], round(100 * best[0])) if best[1] else "") + "Or take the box away on the side where the reader stands (%s), or cut flat with {\"front\": 0}." % (
                   "the right" if was == "right" else "the left"))


def few_names(R, C, d, labels):
    """a page on which hardly anything is named teaches little: labels and small labels together, by the number of parts"""
    names = [n for n in d.get("names") or [] if isinstance(n, dict)] if isinstance(d.get("names"), list) else []
    parts = [p for p in d["parts"] if isinstance(p, dict) and isinstance(p.get("id"), str)]
    want = max(LIMITS["named"][0], min(LIMITS["named"][1], len(parts) + 2))
    if len(labels) + len(names) >= want:
        return
    told = {x.get("part") for x in labels + names if isinstance(x, dict)}
    shown = {n.get("shape") for n in names}
    bare = [p for p in parts if p["id"] not in told]
    more = ['{"part": "%s"}' % p["id"] for p in bare]
    for p in parts:
        for sh in p.get("shapes") or []:
            if isinstance(sh, dict) and isinstance(sh.get("name"), str) and sh["name"] not in shown and sh.get("type") not in ("charge", "spark") and not (len(p["shapes"]) == 1):
                more.append('{"part": "%s", "shape": "%s", "name": "%s"}' % (p["id"], sh["name"], " ".join(re.findall(r"[A-Z]?[a-z]+", sh["name"])).capitalize()))
    (R.warn if SR.held((d.get("meta") or {}).get("title")) else R.err)("names" if len(labels) >= min(4, len(parts)) else "labels", "only %d things on the drawing are named (%d labels, %d small labels); a reader looks for at least %d here" % (len(labels) + len(names), len(labels), len(names), want),
          "Add a label for every part that does something in a step, and small labels for the pieces a reader would ask about%s." % (", for example \"names\": [%s]" % ", ".join(more[:3]) if more else ": name the shapes they are (\"name\": \"neck\"), then list them under names"))


def held_tool(R, d):
    """a drill or a screwdriver: its closed gear case is no wider than its motor's case, and its grip is cut open"""
    if d.get("orientation") == "upright" or SR.named(LA.thing(d)) != "hand-tool":
        return
    turned = [(pi, i, p, sh, max(q[0] for q in sh["profile"])) for pi, p in enumerate(d["parts"]) for i, sh in enumerate(p["shapes"]) if sh.get("type") == "revolve" and not sh.get("spool") and not sh.get("about")]
    case = max((r for _, _, _, sh, r in turned if sh.get("layer")), default=0)
    if not case:
        return
    for pi, i, p, sh, r in turned:
        if sh.get("whole") and r > 1.03 * case and "gear" in " ".join([p["id"], str(p.get("name")), str(sh.get("name"))]).lower():
            R.warn("parts/%d/shapes/%d/profile" % (pi, i), "the closed gear case is wider (%g) than the motor's case (%g): it stands before the motor like a disc and hides what the cut opens" % (r, case),
                   "In a real one it is the narrower nose of the machine: at most %.2g, tapering toward the chuck." % (0.95 * case))
    for pi, p in enumerate(d["parts"]):
        for i, sh in enumerate(p["shapes"]):
            if sh.get("type") == "plate" and sh.get("plane", "side") == "side" and 60 <= sh.get("phi", 0) % 360 <= 120 and not sh.get("clip") and sh["thickness"] > 0.25 * case:
                v = [q[1] for q in sh["outline"] if not isinstance(q[0], str)]
                if v and max(v) - min(v) > 1.5 * case:
                    R.warn("parts/%d/shapes/%d" % (pi, i), "the grip is a closed block, the largest plain surface of the drawing, and it hides the switch and the wires",
                           "Cut it open: a cut layer \"grip\": [48, 90], \"clip\": \"grip\" on this plate, a second plate 0.2 thick and a wall's width smaller all round on its cut face, and on that the switch and the wires, as in the starter `hand-tool`.")


def stands_up(title):
    """does the machine this names stand upright? (start.py says the same before the first line is written)"""
    t = title.lower()
    return any(re.search(r"\b%ss?\b" % w, t) for w in UPRIGHT_WORDS)


def check_scope(R, d):
    t = LA.thing(d).lower()
    if d.get("orientation", "horizontal") != "upright" and stands_up(t):
        R.warn("orientation", "a %s stands up, but the file draws it lying on its side" % t,
               "Add \"orientation\": \"upright\" (s is then the height, from the base up).")
    MX.scope(R, d)


def check_words(R, d):
    texts = [("meta/intro", (d.get("meta") or {}).get("intro", ""))]
    texts += [("labels/%d/text" % i, l.get("text", "")) for i, l in enumerate(d.get("labels") or [])]
    texts += [("steps/%d/caption" % i, s.get("caption", "")) for i, s in enumerate(d.get("steps") or [])]
    for path, t in texts:
        if not isinstance(t, str):
            continue
        m2 = MAGNITUDE_RE.search(t) if LA.english() else LA.many_in(t)
        if m2:
            R.warn(path, "'%s' is a figure without a source" % m2.group(0), "Say it as a comparison (faster than you can see), or put the number in a sourced fun fact.")
        m = UNIT_RE.search(t) or LA.unit_in(t)
        if m:
            R.warn(path, "'%s' is a raw figure" % m.group(0), "Compare it with something familiar instead (as fast as a racing car, hotter than an oven).")
        long = [w for w in re.findall(r"[A-Za-z]+", t) if len(w) > 14] if LA.english() else [w for w in re.findall(r"[^\W\d_]+", t) if len(w) > 20 and not LA.WIDE.search(w)]
        if long:
            R.warn(path, "'%s' is a long, hard word" % long[0], "Say it in plain words a ten-year-old knows, or explain it.")
    for i, l in enumerate(d.get("labels") or []):
        if isinstance(l.get("text"), str) and LA.count(l["text"]) < (FEWEST if LA.english() else FEWEST - 1):
            R.warn("labels/%d/text" % i, "the label only names the part or says too little", "Say what this part does to what, in four words or more that begin with a verb.")
    meta = d.get("meta") or {}
    if not LA.english():
        opens = re.split("(?<=[.!?\u0964])\\s|(?<=[\u3002\uff01\uff1f])", str(meta.get("intro")))[0]
        if isinstance(meta.get("title"), str) and not LA.names_it(meta["title"], opens):
            R.warn("meta/intro", "the intro's first sentence does not name what the title names, '%s'" % meta["title"], "Start with what the thing is.")
    elif isinstance(meta.get("title"), str) and isinstance(meta.get("intro"), str):
        name = MX.heads(meta["title"])          # ("How a vacuum cleaner works" names a vacuum cleaner)
        key = name.split()[-1].rstrip("s") if name else ""
        first = re.split(r"(?<=[.!?])\s", meta["intro"])[0].lower()
        told = MX.tells(meta["title"])
        if told is not None:        # ("How We Hear" names nothing, "How a Toaster Browns Bread" says more than a name)
            if told and not any(w.rstrip("s") in first for w in told):
                R.warn("meta/intro", "the intro's first sentence speaks of nothing that the title '%s' names" % meta["title"], "Start with what the thing is.")
        elif key and key not in first:
            one = name if name.endswith("s") else "%s %s" % ("an" if name[0] in "aeiou" else "a", name)
            R.warn("meta/intro", "the intro's first sentence does not say what %s is; the machine's name is taken from the title '%s'" % (one, meta["title"]), "Start with what the thing is: '%s is ...'." % (one[0].upper() + one[1:]))


def cut_side(d, sh, w):
    """of a body cut open by a box of space: points of the face that the reader sees of it, where it stands now"""
    if sh.get("type") != "body" or not isinstance(w, dict):
        return None
    S = BD.solid(d, sh)
    P = [q for q in BD.face(d, sh, w, S.size / 9) if S.at(q) < -0.06 * S.size and all(S.inlay(h, q) > 0.08 * S.size for h in S.inlays)] or BD.face(d, sh, w, S.size / 9)
    if sh.get("_move"):
        M = sh["_move"][0].pose(sh["_move"][1])
        P = [MV.at(M, q) for q in P]
    return P


def tie_of(sh):
    """the moving body a shape belongs to, as the fourth member of a point on it: (body,), or () when it stands still"""
    q = sh.get("_mech")
    if not q or not q[0].moves(q[1]) or q[1].startswith("spool ") and sh["type"] in ("revolve", "lathe", "gear", "toothed", "coil"):
        return ()           # a wheel looks the same as it turns, and so do a ring of teeth and a groove wound round the shaft: a line there may stand still
    return (q[1],)


def round_of(m, stretch):
    """the crank angles at which riding lines are looked at: every 5 degrees of a step's own stretch, every 10 of a whole cycle, at least"""
    a, b = stretch or (0, m.cyc)
    n = max(36, math.ceil((b - a) / (5 if stretch else 10)))
    if m.laps == 1:
        return [a + (b - a) * i / n for i in range(n + 1)]
    # a geared shaft stands elsewhere when the crank comes round again: through all the cycles until it is back (360 angles do)
    if stretch:
        return [a + (b - a) * i / n + m.cyc * k for k in range(min(m.laps, 12)) for i in range(n + 1)]
    n = min(n * m.laps, 360)
    return [a + (b - a) * m.laps * i / n for i in range(n + 1)]


def swing(d, F, cam, tied, world, thetas, lens=None, titles=None, lens_at=None, seen=None, yields=False):
    """lines that go with a moving part: [(path or None, its point or None)], one for each label, tried at every crank angle
    of a view, or at every position of the parts that move between two ({part: 0..1}). The first thing that is wrong anywhere
    on the way: (where, words, who is in it), or None. seen(label, point): can the reader see that point there?
    yields: the magnifier's line goes with a part too and may fade where it is in the way"""
    yields = yields and lens_at and len(lens_at) > 3
    for th in thetas:
        (MV if isinstance(th, dict) else MX).use(d, th)
        go = lambda P, a: P[:-1] + [cam.project([OL.spot(F, a)])[0]] if P and a and len(a) > 3 else P
        now, eye = [go(P, a) for P, a in tied], go(lens, lens_at)
        if any(P and P[-1] is None for P in now + [eye]):
            continue
        bad = [b for b in clashes({"labels": now, "lens": eye, "boxes": []}, world, (), titles) if not (yields and "lens" in b[1])]
        if bad:
            return (th,) + bad[0]
        for i, (P, a) in enumerate(tied) if seen else []:
            if P and a and len(a) > 3 and not seen(i, a):
                return th, "the point of the line is hidden", (i,)
    return None


def tie_anchors(d, nodes):
    """a point given on a moving part goes with it: it is tied to the solid it lies on or next to"""
    F = OL.Frame(d)
    m = d["_mech"]
    lists = [(l["part"], l.get("anchors") or []) for l in d["labels"]] + [(n["part"], n.get("anchors") or [a for a in n.get("fork") or [] if isinstance(a, list)] if isinstance(n.get("fork"), (list, type(None))) else []) for n in d.get("names") or []]
    for pid, pts in lists + [(b.get("part"), b.get("anchors") or []) for b in d.get("boxes") or []]:
        own = [n for n in nodes if n.pid == pid]
        for a in pts:
            if own and len(a) == 3:
                p = OL.loc(*F.point(a))
                n = min(own, key=lambda n: n.dist(p))
                a += list(tie_of(n.sh))


def tie_moving(d):
    """a point given on a part that moves goes with it"""
    m = d.get("_move")
    if not m:
        return
    for pid, pts in [(l["part"], l.get("anchors") or []) for l in d["labels"]] + [(b.get("part"), b.get("anchors") or []) for b in d.get("boxes") or []] + \
            [(n["part"], n.get("anchors") or [a for a in n["fork"] if isinstance(a, list)] if n.get("anchors") or isinstance(n.get("fork"), list) else []) for n in d.get("names") or []]:
        for a in pts:
            if pid in m.mv and len(a) == 3:
                a.append("move " + pid)


def visible_anchor(d, pid, cam):
    """a point on the part's surface that faces the reader and lies outside the cut wedge of its layer"""
    with MV.short(d, pid):
        return _visible_anchor(d, pid, cam)


def _visible_anchor(d, pid, cam):
    part = next((p for p in d.get("parts", []) if p.get("id") == pid), None)
    if not part:
        return None
    cuts = SO.cuts_of(d)
    R0 = LN.reader_dir()
    best, mv = None, d["_move"] if d.get("_move") and pid in d["_move"].mv else None
    for sh in part.get("shapes", []):
        if sh.get("type") in ("flame", "spray"):
            continue
        wedge = cuts.get(sh.get("layer") or sh.get("clip") or "", None)
        if sh.get("type") == "contents":   # a liquid carries its label inside it, next to the cut (glass never hides it)
            wedge = None if isinstance(wedge, dict) else wedge
            try:
                lv = sh["level"] if not isinstance(sh["level"], dict) else max(sh["level"]["from"], sh["level"]["to"])
                F_ = OL.Frame(d)
                phR = math.degrees(math.atan2(R0[0], R0[2]))
                for fs in (0.55, 0.4, 0.7):
                    s_ = sh["from"] + (lv - sh["from"]) * fs
                    for ph in ((wedge[1] + 8, wedge[0] - 8) if wedge else (phR,) if not d.get("_free") else (180.0, phR)):
                        rr = 0.55 * F_.radius({"wall": sh["wall"]}, s_)
                        pt = [round(rr, 3), round(s_, 3), round(ph, 1)]
                        pr = cam.project([OL.loc(*F_.point(pt))])[0]
                        if pr and 40 < pr[0] < 1240 and 40 < pr[1] < 600:
                            return pt
            except (KeyError, TypeError, ValueError):
                pass
            continue
        for q in BL.near_hub(d, sh, cut_side(d, sh, wedge) or OL.sample_parts({"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}, 0.4, 36, solid=True)):
            r = math.hypot(q[0], q[2])
            ph = math.degrees(math.atan2(q[0], q[2]))
            if wedge and (SO.taken(q, wedge) if isinstance(wedge, dict) else wedge[0] <= ph <= wedge[1]):
                continue
            face = (q[0] * R0[0] + q[2] * R0[2]) / max(r, 1e-6) if r > 1e-6 else 0.0
            pr = cam.project([q])[0]
            if not pr or not (40 < pr[0] < 1240 and 40 < pr[1] < 600):
                continue
            if best is None or face > best[0]:
                if mv:
                    h = mv.home(pid, q)
                    best = (face, [round(math.hypot(h[0], h[2]), 3), round(h[1], 3), round(SO.deg(h), 1), "move " + pid])
                    continue
                if sh.get("tied") and sh.get("_ends"):
                    on = JT.held_at(sh, q)
                    if on is None:
                        continue
                    h = d["_move"].home(on[0][5:], q) if on and on[0][5:] in d["_move"].mv else q
                    best = (face, [round(math.hypot(h[0], h[2]), 3), round(h[1], 3), round(SO.deg(h), 1)] + (["move " + on[0][5:]] if on and h is not q else []))
                    continue
                best = (face, [round(r, 3), round(q[1], 3), round(ph, 1)] + list(tie_of(sh)))
    return best[1] if best else None


def seg_rect(seg, r, pad):
    return RO.hits(seg[:2], seg[2:], r, pad)


def layout_labels(R, C, d, ext, center, dist, scene, off=(0.0, 0.0), bent=2):
    """Give each label a slot (the ones named in the data stay where they are) so that no leader crosses another or
    passes through another text block, no text grows past its slot, and in every view the drawing keeps 16 px from
    every label. Returns {label index: slot}, or None when no clean layout exists (`bent`: how freely the lines may run, see BENT)."""
    labels = d.get("labels") or []
    slots = slots_of(d)
    T = LAYOUT["text"]
    cam = OL.Camera(center, dist, off=off)
    info = []
    F = OL.Frame(d)
    for i, l in enumerate(labels):
        anchors = []
        part = next((p for p in d.get("parts", []) if p.get("id") == l.get("part")), {})
        cuts = (d.get("cut") or {}).get("layers") or {}
        shapes_ = [sh for sh in part.get("shapes", []) if not sh.get("auto")]
        wedges = [cuts[sh["layer"]] for sh in shapes_ if sh.get("type") == "revolve" and sh.get("layer") in cuts] if shapes_ and all(sh.get("type") == "revolve" and sh.get("layer") in cuts for sh in shapes_) else []   # only a part made of cut shells has nothing there
        for a in l.get("anchors") or []:
            ph = a[2] if len(a) > 2 else 0
            if wedges and all(w[0] <= ph <= w[1] for w in wedges):
                continue   # that side of the part is cut away on the page
            q = cam.project([OL.spot(F, a)])[0]
            if q and 0 < q[0] < 1280 and 0 < q[1] < 800:
                anchors.append(q)
        if not anchors:   # none given, or none outside the cut: the build finds a point of the part the reader sees
            pt = visible_anchor(d, l.get("part"), cam)
            if pt:
                l["anchors"] = [pt] + list(l.get("anchors") or [])
                q = cam.project([OL.loc(*F.point(pt))])[0]
                if q:
                    anchors.append(q)
        info.append({"anchors": anchors})
        if not anchors:
            R.err("labels/%d/anchors" % i, "no point of part '%s' can be seen in the opening view (it is inside another part or cut away)" % l.get("part"),
                  "Label a part the reader can see, or open its layer (cut) so it shows.")
    if R.errors:
        return None
    blocks = list(page_blocks(d).values())
    all_blocks = [r for k in [None] + list(range(len(d["steps"]))) for n, r in page_blocks(d, k).items() if n != "the caption"]

    def geom(i, slot):
        S = slots[slot]
        rect, h = label_rect(d, labels[i], slot)
        if S["side"] == "T":
            start = (S["x"] + S["w"] * S.get("lx", 0.3), S["y"] + h + 5)
        elif S["side"] == "B":
            start = (S["x"] + S["w"] * S.get("lx", 0.3), S["y"] - 5)
        elif S["side"] == "L":
            start = (S["x"] + S["w"] + 8, S["y"] + 10)
        else:
            start = (S["x"] - 8, S["y"] + 10)
        return rect, start, h

    memo = {}

    def ok_alone(i, slot):
        if (i, slot) in memo:
            return memo[(i, slot)]
        rect, start, h = geom(i, slot)
        res = None
        if rect[3] <= limits_of(d)[slot]["maxBottom"] + 0.5 and info[i]["anchors"] and all(gap(rect, b) >= 16 for b in all_blocks) \
                and all(gap(rect, m) >= 16 for v in scene.views for m in v["marks"]):
            wide = [rect[0] - 5, rect[1] - 5, rect[2] + 5, rect[3] + 5] if OL.ORIENT["both"] else rect        # (beside the machine the streaks of a flow come close)
            if not any(touching(v["occ"], wide) is not None for v in scene.views):
                a = info[i]["anchors"][0]
                seg = (start[0], start[1], a[0], a[1])
                if pad[0] is None or not any(seg_rect(seg, b, 0) for b in blocks):
                    res = (rect, seg)
        memo[(i, slot)] = res
        return res

    fixed = {i: l["slot"] for i, l in enumerate(labels) if l.get("slot")}
    free = [i for i in range(len(labels)) if i not in fixed]
    if len(set(fixed.values())) != len(fixed):
        R.err("labels", "two labels name the same slot", "Give each label its own slot, or leave slot out.")
        return None
    best = [None, None]
    pad = [6.5]
    pairs = {}          # two labels in two places: too close, in each other's way, or neither

    def compatible(asg):
        geo = {i: ok_alone(i, s_) for i, s_ in asg.items()}
        if any(g is None for g in geo.values()):
            return None
        items = list(geo.items())
        cost = 0
        for a in range(len(items)):
            ia, (ra, sa) = items[a]
            cost += math.hypot(sa[2] - sa[0], sa[3] - sa[1])
            for b in range(a + 1, len(items)):
                ib, (rb, sb) = items[b]
                k = (ia, asg[ia], ib, asg[ib], pad[0])
                if k not in pairs:
                    pairs[k] = 2 if gap(ra, rb) < 16 else 1 if seg_cross(sa[:2], sa[2:], sb[:2], sb[2:]) or seg_rect(sa, rb, pad[0] or 6.5) or seg_rect(sb, ra, pad[0] or 6.5) else 0
                if pairs[k] == 2:
                    return None
                if pairs[k]:
                    if pad[0] is not None:
                        return None
                    cost += 400         # this pair needs a bent leader
        return cost

    if OL.ORIENT["both"]:       # twice as many places: grown one label at a time, and balanced between the two sides
        def pair(i, s_, j, t_):
            k = (i, s_, j, t_)
            if k not in pairs:
                (ra, sa), (rb, sb) = ok_alone(i, s_), ok_alone(j, t_)
                pairs[k] = gap(ra, rb) >= 16 and not (seg_cross(sa[:2], sa[2:], sb[:2], sb[2:]) or seg_rect(sa, rb, pad[0]) or seg_rect(sb, ra, pad[0]))
            return pairs[k]
        can = {i: sorted((s_ for s_ in slots if ok_alone(i, s_)), key=lambda s_, i=i: math.dist(ok_alone(i, s_)[1][:2], ok_alone(i, s_)[1][2:])) for i in range(len(labels))}
        order, long_ = sorted(can, key=lambda i: len(can[i])), lambda i, s_: math.dist(ok_alone(i, s_)[1][:2], ok_alone(i, s_)[1][2:])
        side = lambda asg: abs(sum(1 if slots[s_]["x"] + slots[s_]["w"] / 2 < MIDDLE else -1 for s_ in asg.values()))

        def put(k, asg, cost):
            if best[0] is not None and cost >= best[0]:
                return
            if k == len(order):
                total = cost + 60 * max(0, side(asg) - 1)
                if best[0] is None or total < best[0]:
                    best[0], best[1] = total, dict(asg)
                return
            i = order[k]
            for s_ in can[i]:
                if s_ not in asg.values() and all(pair(i, s_, j, t_) for j, t_ in asg.items()):
                    asg[i] = s_
                    put(k + 1, asg, cost + long_(i, s_))
                    del asg[i]
        put(0, {}, 0.0)
        LINES[0], BENT[0] = best[0] or 0.0, 0
        return best[1]

    def joins(i, asg):
        """the label i, just put into its place, beside those that are placed already: its share of the cost, or None"""
        a = ok_alone(i, asg[i])
        if a is None:
            return None
        cost = math.hypot(a[1][2] - a[1][0], a[1][3] - a[1][1])
        for j, s_ in asg.items():
            if j == i:
                continue
            k = (j, s_, i, asg[i], pad[0])
            if k not in pairs:
                (ra, sa), (rb, sb) = ok_alone(j, s_), a
                pairs[k] = 2 if gap(ra, rb) < 16 else 1 if seg_cross(sa[:2], sa[2:], sb[:2], sb[2:]) or seg_rect(sa, rb, pad[0] or 6.5) or seg_rect(sb, ra, pad[0] or 6.5) else 0
            if pairs[k] == 2 or pairs[k] and pad[0] is not None:
                return None
            cost += 400 * pairs[k]
        return cost

    def search(k, asg, so_far=0.0):
        if best[0] is not None and so_far > best[0] + 1e-6:      # (it only grows)
            return
        if k == len(free):
            c = compatible(asg)
            if c is not None and (best[0] is None or c < best[0]):
                best[0], best[1] = c, dict(asg)
            return
        i = free[k]
        for s_ in can[i]:
            if s_ in asg.values():
                continue
            asg[i] = s_
            c = joins(i, asg)
            if c is not None:
                search(k + 1, asg, so_far + c)
            del asg[i]

    def begin():
        if compatible(dict(fixed)) is None:
            return
        for i in free:
            can[i] = [s_ for s_ in slots if ok_alone(i, s_)]
            if not can[i]:          # no place at all for this one: no need to try the others
                return
        search(0, dict(fixed))
    can = {}
    begin()
    for p_ in (2, None)[:bent]:        # then closer to the text; then any, for the router to lead round what is in the way
        if best[1] is None:
            pad[0] = p_
            memo.clear()
            begin()
    BENT[0] = 2 if pad[0] is None else int(pad[0] < 6.5)
    return best[1]


LENS_CIRCLE = (1140.0, 312.0, 100.0)


class Through:
    """a Sight that shows only what stays in view through a part's whole travel"""
    def __init__(self, sight, d):
        self.L, self.sees = sight.L, lambda p, pid, cam, cuts: sight.through(d, p, pid, cam, cuts)


class Sight:
    """what the reader can see from a view: a point is hidden when another part's solid stands between it and the eye"""
    def __init__(self, d, ext):
        self.L = max(ext[1] - ext[0], 2 * ext[2])
        m = d.get("_mech")
        self.nodes = [n for n in SO.nodes_of(d, self.L / 30) if n.sh["type"] not in (("blades", "coil", "threads") if OL.ORIENT["face"] else ("blades", "ring", "coil", "threads")) and not n.sh.get("flesh") and not (OL.ORIENT["face"] and n.sh["type"] == "knife" and n.sh.get("spool")) and DT.role_of(d, (n.sh.get("materials") or [n.sh.get("material")])[0]) not in OL.CLEAR]

        for n in self.nodes:        # one that moves between two positions: asked where it stands in the view at hand
            if n.sh.get("_move"):
                w, pid = n.sh["_move"]
                n.dist = lambda p, f=n.dist, w=w, pid=pid: f(w.home(pid, p))
                q = [MV.at(w.pose(pid, v), x) for v in (0.0, 0.25, 0.5, 0.75, 1.0) for x in n.pts[:: max(1, len(n.pts) // 80)]]
                e = 0.004 * self.L
                n.lo, n.hi, n.loop = [min(x[k] for x in q) - e for k in range(3)], [max(x[k] for x in q) + e for k in range(3)], None
            elif n.sh.get("tied") and n.sh.get("_ends"):
                JT.follow(n, OL.Frame(d), self.L)
            elif n.sh.get("_drawn") and n.sh.get("held"):       # a spring held by such a part: as long as the part leaves it
                (a0, b0), (a1, b1) = [MV.ends_of(n.sh, v) for v in (0.0, 1.0)]

                def drawn(p, f=n.dist, sh=n.sh, a0=a0, b0=b0):
                    a, b = MV.ends_of(sh)
                    return f((p[0], a0 + (p[1] - a) * (b0 - a0) / max(b - a, 1e-6) if a <= p[1] <= b else p[1] - a + a0 if p[1] < a else p[1] - b + b0, p[2]))
                n.dist, n.loop = drawn, None
                n.lo, n.hi = [n.lo[0], n.lo[1] + min(0.0, a1 - a0), n.lo[2]], [n.hi[0], n.hi[1] + max(0.0, b1 - b0), n.hi[2]]

        for n in self.nodes if m else []:       # a moving solid may be anywhere it goes: its box is that room
            if m.moves(n.key):
                q = [MX.at(P, x) for P in m.poses(n.key, True) for x in n.raw[:: max(1, len(n.raw) // 60)]]
                n.lo, n.hi = [min(x[k] for x in q) for k in range(3)], [max(x[k] for x in q) for k in range(3)]

    def through(self, d, p, pid, cam, cuts):
        """can the reader see this point of a moving part wherever the part stands?"""
        m = d["_move"]
        here, q = dict(m.v), m.home(pid, p)
        try:
            for v in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
                MV.use(d, dict(here, **{k: v for k in m.like(pid)}))
                if not self.sees(m.carry("move " + pid, q), pid, cam, cuts):
                    return False
            return True
        finally:
            m.v = here

    def along(self, back, p):
        """the solids whose box a line through p in this direction can meet: every box is laid out once per direction on
        a plane across it, in square cells, so that a line asks one cell and not the whole machine"""
        kept = self.__dict__.get("_plane")
        if not kept or kept[0] is not self.nodes or kept[1] != len(self.nodes):
            kept = self._plane = (self.nodes, len(self.nodes), {})
        plane = kept[2].get(back)
        size = self.L / 40
        if plane is None:
            e = (1.0, 0.0, 0.0) if abs(back[0]) < 0.7 else (0.0, 1.0, 0.0)
            u = MX.cross(back, e)
            n_ = math.sqrt(u[0] * u[0] + u[1] * u[1] + u[2] * u[2])
            u = (u[0] / n_, u[1] / n_, u[2] / n_)
            v = MX.cross(back, u)
            cells, eps = {}, 1e-6 * self.L
            for n in self.nodes:
                box = []
                for w in (u, v):
                    c = sum(w[k] * (n.lo[k] + n.hi[k]) / 2 for k in range(3))
                    h = sum(abs(w[k]) * (n.hi[k] - n.lo[k]) / 2 for k in range(3)) + eps
                    box.append((int((c - h) // size), int((c + h) // size)))
                for i in range(box[0][0], box[0][1] + 1):
                    for j in range(box[1][0], box[1][1] + 1):
                        cells.setdefault((i, j), []).append(n)
            plane = kept[2][back] = (u, v, cells)
        u, v, cells = plane
        return cells.get((int((p[0] * u[0] + p[1] * u[1] + p[2] * u[2]) // size), int((p[0] * v[0] + p[1] * v[1] + p[2] * v[2]) // size)), ())

    def sees(self, p, pid, cam, cuts, close=False):
        """close: ask as carefully as the page itself does (for the points that lines are really drawn to)"""
        back = cam.z if cam.up else (-cam.z[1], cam.z[0], cam.z[2])      # toward the eye, in the machine's own frame
        if close:       # the eye is a point, not a direction: a little off the middle of the page it looks past other things
            to = [back[k] * cam.dist + (cam.center + cam.pan if k == 1 else 0.0) - p[k] for k in range(3)]
            n_ = math.sqrt(to[0] * to[0] + to[1] * to[1] + to[2] * to[2])
            back = (to[0] / n_, to[1] / n_, to[2] / n_)
        far = 1.2 * self.L
        q = [p[k] + back[k] * far for k in range(3)]
        (lo0, lo1, lo2), (hi0, hi1, hi2) = [min(p[k], q[k]) for k in range(3)], [max(p[k], q[k]) for k in range(3)]
        near = []
        for n in self.along(back, p):        # only what the line of sight passes through the box of
            if n.pid == pid:
                continue
            a, b = n.lo, n.hi
            if a[0] > hi0 or b[0] < lo0 or a[1] > hi1 or b[1] < lo1 or a[2] > hi2 or b[2] < lo2:
                continue
            t0, t1 = 0.0, far
            for k in range(3):
                if abs(back[k]) < 1e-9:
                    continue
                a, b = sorted(((n.lo[k] - p[k]) / back[k], (n.hi[k] - p[k]) / back[k]))
                t0, t1 = max(t0, a), min(t1, b)
            if t0 <= t1:
                near.append((n, t0, t1 + 0.004 * self.L if close else t1))      # (out through its very end is through it too)
        if not near:
            return True
        skip = 0.018 * self.L
        for n, t0, t1 in near:
            t0 = max(t0, 0.002 * self.L if n.win else skip)       # what lies right behind a skin with windows is hidden by it
            m = max(3, int((t1 - t0) / (0.02 * self.L)) + 1)
            w = cuts.get(n.layer or n.clip or n.gone or "")
            if n.loop:          # a turned wall may be thin: follow the line of sight through its section, edge by edge
                k = max(6, min(24, m))
                path = []
                for i in range(k + 1):
                    t = t0 + (t1 - t0) * i / k
                    x = (p[0] + back[0] * t, p[1] + back[1] * t, p[2] + back[2] * t)
                    path.append((math.hypot(x[0], x[2]), x[1], SO.deg(x)))
                for step_, (A, B) in enumerate(zip(path, path[1:])):
                    if w and SO.in_wedge(A[2], w) and SO.in_wedge(B[2], w):
                        continue
                    lo2, hi2 = min(A[0], B[0]), max(A[0], B[0])
                    lo3, hi3 = min(A[1], B[1]), max(A[1], B[1])
                    for loop in [n.loop] + n.holes:
                        for j in range(len(loop)):
                            u, v = loop[j - 1], loop[j]
                            if (u[0] < lo2 and v[0] < lo2) or (u[0] > hi2 and v[0] > hi2) or (u[1] < lo3 and v[1] < lo3) or (u[1] > hi3 and v[1] > hi3):
                                continue
                            if SO.cross(A, B, u, v):
                                if n.win:           # exactly where the line of sight meets the skin: is that a window?
                                    e = (v[0] - u[0], v[1] - u[1])
                                    den = (B[0] - A[0]) * e[1] - (B[1] - A[1]) * e[0]
                                    f = ((u[0] - A[0]) * e[1] - (u[1] - A[1]) * e[0]) / den if abs(den) > 1e-12 else 0.5
                                    t = t0 + (t1 - t0) * (step_ + min(1.0, max(0.0, f))) / k
                                    x = (p[0] + back[0] * t, p[1] + back[1] * t, p[2] + back[2] * t)
                                    if WN.inside(n.sh, x[1], SO.deg(x)):
                                        continue
                                self.before = n
                                return False
                continue
            if n.sh["type"] in ("loft", "body", "solid") or OL.ORIENT["face"] or close:
                # step as far as the thing is away, so as not to step over a thin one (seen from an end, hoops, wires and thin
                # discs stand in front of most of a machine; from the side a look at even steps has always been enough)
                hair = 0.25 * n.sh.get("thickness", 0) if n.sh["type"] in ("loft", "ring") else 0.0
                graze = 0.008 * self.L if n.sh["type"] == "ring" else 0.004 * self.L if n.sh["type"] == "tube" and OL.ORIENT["face"] else 0.0      # (a line that grazes a hoop or a wire is as good as hidden)
                t = max(t0, skip)
                while t <= t1:
                    x = (p[0] + back[0] * t, p[1] + back[1] * t, p[2] + back[2] * t)
                    far_ = n.dist(x) - graze
                    if far_ <= hair and not (w and SO.taken(x, w)):
                        self.before = n
                        return False
                    t += max(0.7 * far_, hair, 0.004 * self.L)
                continue
            for i in range(m):
                t = t0 + (t1 - t0) * (i + 0.5) / m
                x = (p[0] + back[0] * t, p[1] + back[1] * t, p[2] + back[2] * t)
                if t >= skip and n.dist(x) <= 0 and not (w and SO.taken(x, w)):
                    self.before = n
                    return False
        return True



    def hider(self, d, pid, shape, cam, cuts):
        """what stands before a part (or one shape of it), or why it does not show: words for a message"""
        count, cut = {}, 0
        mine = lambda sh: "%s/%s" % (pid, FR.plain_name(sh.get("name")) or "") if self.nodes and "/" in self.nodes[0].pid else pid
        for sh in next((p["shapes"] for p in d["parts"] if p["id"] == pid), []):
            if shape and sh.get("name") not in (shape, shape + "-far") and not (sh["type"] == "solid" and FR.plain_name(sh.get("name")) == shape):
                continue
            w = cuts.get(sh.get("layer") or sh.get("clip") or sh.get("with") or "")
            pts = OL.sample_parts({"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}, self.L / 20, 16, solid=True)
            for q in pts[:: max(1, len(pts) // 60)]:
                if w and (SO.taken(q, w) if isinstance(w, dict) else SO.in_wedge(SO.deg(q), w)):
                    cut += 1
                elif not self.sees(q[:3], mine(sh), cam, cuts, True):
                    k = (self.before.sh.get("name"), self.before.pid.split("/")[0])
                    count[k] = count.get(k, 0) + 1
        if cut > sum(count.values()):
            return "the cut takes away the side of it that faces the reader"
        most = sorted(count, key=lambda k: -count[k])[:2]
        return " and ".join("'%s'%s" % (n or p, " of part '%s'" % p if n else "") for n, p in most) + (" stands" if len(most) == 1 else " stand") + " before it" if most else ""


STEADY = [None]       # while set (body.Steady), only places that stay on their part whatever the bodies do


def lasting(d, pid, pts, cam, sight, cuts, want=8):
    """of these points of a part those that stay on it as the bodies swell and shrink. None does: others, looked for among such places
    alone. None there either: the same points"""
    st, F = BD.Steady(d), OL.Frame(d)
    fits = lambda a: len(a) > 3 or st.ok(pid, OL.spot(F, a), cam)
    if not st.on or all(fits(a) for a in pts):
        return pts
    sure = lambda a: len(a) > 3 or st.ok(pid, OL.spot(F, a), cam, True)
    good = [a for a in pts if sure(a)]
    if len(good) >= min(3, want):
        return good
    STEADY[0] = lambda q: st.ok(pid, q, cam, True)
    try:
        good += [a for a in more_points(d, pid, cam, sight, cuts, want) if a not in good]
    finally:
        STEADY[0] = None
    return [a for a in good if sure(a)] or [a for a in pts if fits(a)] or pts


def lasting_labels(d, ext):
    """before the page is laid out: labels that would point beside their part once the bodies swell get other points on it"""
    if not BD.KNOWN or not BD.moods():
        return
    cam, sight, cuts = OL.Camera((ext[0] + ext[1]) / 2, OL.auto_distance(ext)), None, SO.cuts_of(d)
    st, F = BD.Steady(d), OL.Frame(d)
    for l in d.get("labels") or []:
        pts = l.get("anchors") or [a for a in [visible_anchor(d, l.get("part"), cam)] if a]
        if not pts or all(len(a) > 3 or st.ok(l["part"], OL.spot(F, a), cam) for a in pts):
            continue
        sight = sight or Sight(d, ext)
        l["anchors"] = lasting(d, l["part"], pts, cam, sight, cuts)[:6]


def more_points(d, pid, cam, sight, cuts, want=8):
    """further points of a part the reader sees, spread over it: a line that cannot reach the first one may go to these"""
    with MV.short(d, pid):
        if any(sh.get("open") for p in d["parts"] if p["id"] == pid for sh in p["shapes"]):        # first those near the hub, where a blade is always passing
            BL.NEAR[0] = True
            try:
                near = _more_points(d, pid, cam, sight, cuts, want)
            finally:
                BL.NEAR[0] = False
            return near[:2] + [a for a in _more_points(d, pid, cam, sight, cuts, want) if a not in near[:2]]
        return _more_points(d, pid, cam, sight, cuts, want)


def _more_points(d, pid, cam, sight, cuts, want=8, side=False):
    part = next((p for p in d["parts"] if p["id"] == pid), None)
    cand = []
    for sh in (part or {}).get("shapes", []):
        if sh.get("auto") or sh.get("type") in ("flame", "spray"):
            continue
        if sh.get("type") == "contents":      # a liquid is pointed at inside it, beside the cut
            wedge = cuts.get(sh.get("layer") or "")
            wedge = None if isinstance(wedge, dict) else wedge
            lv = sh["level"] if not isinstance(sh["level"], dict) else sh["level"]["to"]
            F = OL.Frame(d)
            for j in range(13):
                s_ = sh["from"] + (lv - sh["from"]) * (0.12 + 0.06 * j)
                for ph in (wedge[0] - 8, wedge[1] + 8) if wedge else (-60, 0):
                    q = OL.loc(0.62 * F.radius({"wall": sh["wall"]}, s_), s_, ph)
                    pr = cam.project([q])[0]
                    if pr:
                        cand.append((pr, q))
            continue
        wedge = cuts.get(sh.get("layer") or sh.get("clip") or sh.get("with") or sh.get("cutWith") or "")
        pts = OL.sample_parts({"walls": d.get("walls"), "parts": d["parts"] if sh["type"] == "port" else [{"id": pid, "shapes": [sh]}]}, sight.L / 26, 24, solid=True) if sh["type"] != "port" else \
            [q for q in OL.sample_parts({"walls": d.get("walls"), "parts": d["parts"]}, sight.L / 26, 24) if q[3] == pid]
        pts = cut_side(d, sh, wedge) or pts
        if BL.NEAR[0]:
            pts = BL.near_hub(d, sh, pts)
        if side and sh["type"] == "cylinder":
            pts = pts + OL.along(d, sh, pid)
        for q in pts[:: max(1, len(pts) // 500)]:
            ph = SO.deg(q)
            if wedge and (SO.taken(q, wedge) if isinstance(wedge, dict) else wedge[0] - 2 <= ph <= wedge[1] + 2) or sh.get("windows") and WN.inside(sh, q[1], ph):
                continue
            pr = cam.project([q])[0]
            if pr and 30 < pr[0] < 1250 and 30 < pr[1] < 606:
                on = JT.held_at(sh, q) if sh.get("tied") and sh.get("_ends") else tie_of(sh)
                if on is not None:
                    cand.append((pr, q[:3] + on))
    spread = {}         # one candidate for every 14 px of the page, then only those the reader sees
    for pr, q in cand:
        spread.setdefault((int(pr[0] // 14), int(pr[1] // 14)), []).append((pr, q))
    cells = sorted(spread)
    cand = []
    for c in cells[:: max(1, len(cells) // 90)]:
        hit = next((x for x in spread[c][::max(1, len(spread[c]) // 3)] if sight.sees(x[1][:3], pid, cam, cuts) and (STEADY[0] is None or STEADY[0](x[1]))), None)
        if hit:
            cand.append(hit)
    if not cand:        # a rod whose two ends are hidden may still show its side
        return [] if side or not any(sh.get("type") == "cylinder" for sh in (part or {}).get("shapes", [])) or d.get("_mech") else _more_points(d, pid, cam, sight, cuts, want, True)
    cx, cy = sum(c[0][0] for c in cand) / len(cand), sum(c[0][1] for c in cand) / len(cand)
    out = []
    for k in range(want):
        u = RO.DIR[k % 8]
        along = sorted((c[0][0] - cx) * u[0] + (c[0][1] - cy) * u[1] for c in cand)
        aim = 0.75 * along[-1]          # well inside the part, not on its edge
        rank = sorted(cand, key=lambda c: abs((c[0][0] - cx) * u[0] + (c[0][1] - cy) * u[1] - aim) + 0.6 * abs((c[0][0] - cx) * u[1] - (c[0][1] - cy) * u[0]))
        for pr, q in rank[:12]:
            if all(math.dist(pr, o[0]) > 12 for o in out):
                out.append((pr, q))
                break
    if d.get("_move") and pid in d["_move"].mv:
        out = [(pr, d["_move"].home(pid, q) + ("move " + pid,)) for pr, q in out]
    out = [(pr, d["_move"].home(q[3][5:], q) + ("move " + q[3][5:],) if len(q) > 3 and str(q[3]).startswith("tied ") and q[3][5:] in d["_move"].mv else q) for pr, q in out]
    return [[round(math.hypot(q[0], q[2]), 3), round(q[1], 3), round(SO.deg(q), 1)] + [k for k in q[3:] if d.get("_mech") or d.get("_move") and str(k).startswith("move ")] for _, q in out]


def captions_of(d):
    """whose caption may stand on the page: the opening page's, the switched-off page's (when there is a control), each step's"""
    return [None] + ([] if (d.get("motion") or {}).get("still") else ["off"]) + list(range(len(d["steps"])))


def taken_away(sight, p, zone, now, own):
    """has this view's cut (now) taken away the piece at this point, which the cut of the close-up's own step leaves standing?"""
    near = [n for n in sight.nodes if n.pid in zone and n.dist(p) < 0.03 * sight.L]
    wedge = lambda w: SO.in_wedge(SO.deg(p), w) if isinstance(w, (list, tuple)) and len(w) == 2 else False
    return bool(near) and all(wedge(now.get(n.layer or n.clip or "")) and not wedge(own.get(n.layer or n.clip or "")) for n in near)


def line_states(d):
    """the plain views a reader reaches: (key, name, step whose view and close-up show, step whose caption shows)"""
    n = len(d["steps"])
    out = [("open", "the opening page", None, None)] + ([] if (d.get("motion") or {}).get("still") else [("off", "the switched-off page", None, "off")])
    for i in range(n):
        out += [("s%d" % i, "step %d" % (i + 1), i, i), ("o%d" % i, "step %d after Pause" % (i + 1), None, i)]
    return out


def aimed(R, d, s, i, sight, base, cuts0):
    """the line of a close-up ends where the author says: at a point, or on a part or a shape, where the reader sees it. False when it
    cannot: then the build picks the place"""
    L, aim, F = s["lens"], s["lens"]["_aim"], OL.Frame(d)
    if not isinstance(aim, str):
        L.update(spot=[round(v, 3) for v in F.point(aim)[:3]], line="spot")
        return True
    part = next((p for p in d["parts"] if p["id"] == aim), None)
    p = part or next(p for p in d["parts"] if any(FR.plain_name(sh.get("name")) == aim or sh.get("name") == aim for sh in p["shapes"]))
    only = dict(d, parts=[dict(q, shapes=[sh for sh in q["shapes"] if part or sh.get("name") == aim or FR.plain_name(sh.get("name")) == aim]) if q is p else q for q in d["parts"]])
    eye = sight if part else NM.Eye(sight, d).at(aim)
    cam, cuts = OL.Camera(base.center, base.dist, *(s.get("camera") or [0, 0]), s.get("pan", 0), base.off), dict(cuts0, **(s.get("cut") or {}))
    pts = more_points(only, p["id"], base, eye, cuts0) or more_points(only, p["id"], cam, eye, cuts)
    still = [q for q in pts if len(q) < 4] if d.get("_mech") else pts
    if not still:
        said = "steps/%d/lens/spot: " % i
        if not any(w.startswith(said) for w in R.warnings):
            R.warn("steps/%d/lens/spot" % i, "the line of step %d's close-up cannot end on '%s': %s" % (i + 1, aim, "it goes round with the crank, and this line stands still" if pts else "the reader does not see it on the page"),
                   "Name a part or a shape that stands%s, or leave `spot` out: the build then picks a place." % ("" if pts else " open to the reader"))
        return False
    good = [q for q in still if eye.sees(OL.spot(F, q), p["id"], cam, cuts)] or still
    L.update(points=good, spot=good[0], zone=[p["id"]], named=True)
    return True


def route_lines(R, d, ext, center, dist, off, slots, scene=None, free=()):
    """Route every leader line, the magnifier's hairline and the side boxes' lines in every plain view, with the page's own
    router (scripts/route.py), and refuse a page on which one cannot reach its part without touching a text or another line.
    The routes go into the page, which draws them as they are when what it sees agrees. free: the labels whose place the
    build chose. When a turning part would carry a line into another and only another place helps, one of those is
    moved: the result is then {label: slot} and the caller asks again."""
    F = OL.Frame(d)
    T = LAYOUT["text"]
    steps, labels = d["steps"], d["labels"]
    lens_top = d.get("lens") or {}
    k_ = RO.LINE["cost"]
    names = {p["id"]: p.get("name", p["id"]) for p in d["parts"]}
    own = []
    for i, l in enumerate(labels):
        S = slots_of(d)[slots.get(i, l.get("slot"))]
        t = names.get(l["part"], "") + LA.word("nameEnd") + str(l.get("text", ""))
        ls = wrapped(t, S["w"] * 0.985, T["labelSize"])
        w = min(S["w"], max(text_width(x, T["labelSize"]) for x in ls) + 1)
        x0 = S["x"] + S["w"] - w if S["side"] == "L" else S["x"]
        r = (x0, S["y"], x0 + w, S["y"] + len(ls) * T["labelLine"])
        own.append((r, RO.text_starts(S["side"], r, S["x"] + S["w"] * S.get("lx", 0.3), len(ls))))
    cuts0 = SO.cuts_of(d)
    turned = {}
    for p in d["parts"]:
        sh = [x for x in p["shapes"] if not x.get("auto")]
        turned[p["id"]] = [x["layer"] for x in sh] if sh and all(x.get("type") == "revolve" and x.get("layer") in cuts0 for x in sh) else []
    routes, states, bans, kept, unseen = {}, {}, frozenset(), frozenset(), {}
    mv = d.get("_move")
    MV.use(d, (MV.stands(d, None) or [None])[0])
    titles = [names.get(l["part"], l["part"]) for l in labels]
    RO.MEMO.clear()
    sight, base = Sight(d, ext), OL.Camera(center, dist, off=off)
    more, known, lost, steady = {}, {}, [], BD.Steady(d)
    for pid in {l["part"] for l in labels} | {z for s in steps for z in s.get("zone") or []} | {b["part"] for b in d.get("boxes") or [] if b.get("part")}:
        more[pid] = lasting(d, pid, more_points(d, pid, base, sight, cuts0), base, sight, cuts0)
        if mv and pid in mv.mv:         # and those that show when it stands at the other end
            here = dict(mv.v)
            MV.use(d, dict(here, **{q: 0.0 if here[pid] > 0.5 else 1.0 for q in mv.like(pid)}))
            there = more_points(d, pid, base, sight, cuts0)
            MV.use(d, here)
            always = more_points(d, pid, base, Through(sight, d), cuts0)        # best of all, those that show wherever it stands
            more[pid] = always + [a for a in more[pid] + there if all(math.dist(a[:3], b[:3]) > 1e-6 for b in always)]
    for l in labels:
        l["more"] = more[l["part"]]
    for b in d.get("boxes") or []:
        if b.get("part"):
            b["more"] = more[b["part"]]
    drawn = base.project(OL.sample_parts(d, sight.L / 90, 48))
    for s in steps:
        if isinstance(s.get("lens"), dict):
            who = str((s["lens"].get("spot") or [0])[-1])
            who = who[5:] if not d.get("_free") or who.startswith("move ") else ""       # a close-up of a part that moves: its line goes to that part, never to another one of the step
            if who in (s.get("zone") or []) and any(z != who and z in (d["_move"].mv if d.get("_move") else ()) for z in s["zone"]):
                s["lens"]["zone"] = [who]
            else:
                own_ = {sh["name"]: p["id"] for p in d["parts"] for sh in p["shapes"] if sh.get("name")}
                look = [own_.get(x, x) for x in ((d.get("_lens_words") or {}).get(steps.index(s)) or {}).get("look") or []]
                z_ = [z for z in s.get("zone") or [] if z in look]
                if z_ and len(z_) < len(s["zone"]) and not who:       # (one that moves may leave the line to a part that stands still)
                    s["lens"]["zone"] = z_
            s["lens"]["points"] = [q for z in s["lens"].get("zone") or s.get("zone") or [] for q in BL.inner(d, z, more[z])]
            BL.spot(d, s)
            if s["lens"].get("_aim") is not None and aimed(R, d, s, steps.index(s), sight, base, cuts0):
                continue
            if s["lens"].get("spot") and s["lens"]["points"] and len(s["lens"]["spot"]) == 3 and s["lens"].get("line") != "spot":
                Z_ = [z for z in s["lens"].get("zone") or s.get("zone") or [] if steady.on and steps.index(s) in (d.get("_lens_words") or {})]        # (a spot written by hand stays)
                stay = [a for z in Z_ for a in more[z] if a in s["lens"]["points"] and steady.ok(z, OL.spot(F, a), base, True)]
                if stay and not any(steady.ok(z, OL.spot(F, s["lens"]["spot"]), base) for z in Z_):        # (it would end beside its part once the body has shrunk)
                    s["lens"]["spot"] = min(stay, key=lambda q: math.dist(OL.spot(F, s["lens"]["spot"]), OL.spot(F, q)))
                    continue
            if s["lens"].get("spot") and s["lens"]["points"]:
                q0 = base.project([OL.spot(F, s["lens"]["spot"])])[0]
                if any(abs(q[0] - q0[0]) < 14 and abs(q[1] - q0[1]) < 14 for q in drawn if q):
                    continue
                # nothing is drawn there: the middle of what the close-up shows is air. To the nearest piece
                s["lens"]["spot"] = min(s["lens"]["points"], key=lambda q: math.dist(q0, base.project([OL.spot(F, q)])[0]))
    for key, where, vi, cap in line_states(d):
        st = steps[vi] if vi is not None else {}
        cam = OL.Camera(center, dist, *(st.get("camera") or [0, 0]), st.get("pan", 0), off)
        cuts = dict(cuts0, **(st.get("cut") or {}))
        view = (tuple(st.get("camera") or [0, 0]), st.get("pan", 0), json.dumps(cuts, sort_keys=True))

        th = MX.ref(d, st if key[0] == "s" else None)
        MX.use(d, th)
        stand = MV.stands(d, None if key == "open" else "off" if key == "off" else steps[int(key[1:])])
        plan = stand[-1] if stand else None
        MV.use(d, plan)

        def sees(part, a, th=th):
            k = (view, part, json.dumps(a), th) + ((tuple(sorted(mv.v.items())),) if mv else ())
            if k not in known:
                known[k] = sight.sees(OL.spot(F, a), part, cam, cuts, OL.ORIENT["close"])
            return known[k]

        def ends(part, anchors, base=0, extra=()):
            res, first = [], None
            for j, a in enumerate(anchors or []):
                ph = a[2] if len(a) > 2 else 0
                if turned.get(part) and all(cuts[w][0] <= ph <= cuts[w][1] for w in turned[part]):
                    continue        # that side of the part is cut away
                q = cam.project([OL.spot(F, a)])[0]
                if q and 4 < q[0] < 1276 and 4 < q[1] < 796 and sees(part, a):
                    res.append({"p": q, "k": base + j * k_["otherAnchor"], "a": a})
            return res + points(part, extra, res[0]["p"] if res else None)

        def points(part, pts, first):
            res, close = [], BL.inner(d, part, pts or [])
            for a in pts or []:
                q = cam.project([OL.spot(F, a)])[0]
                if q and 4 < q[0] < 1276 and 4 < q[1] < 796 and sees(part, a):
                    res.append({"p": q, "k": k_["morePoint"] + (k_["moreFar"] * math.dist(q, first) if first else 0) + (0 if a in close else 4 * k_["morePoint"]), "a": a})
            return res
        if key == "open":
            pick = lens_top.get("opening") or {}
        elif key == "off":
            pick = lens_top.get("off") or {}
        else:
            pick = {"step": int(key[1:])}
        li = pick.get("step", 0) or 0
        L = steps[li].get("lens") if 0 <= li < len(steps) else None
        text = str(pick.get("caption") or (L or {}).get("caption") or "")
        blocks = page_blocks(d, cap)
        rects = [r for n, r in blocks.items() if n != "the magnifier" and "of the page" not in n] + [r for r, _ in own]
        cw = text_width(text, 13) / 2 + 1
        rects.append([1140 - cw, 420, 1140 + cw, 437])
        world = {"rects": rects, "circle": LENS_CIRCLE if L else None}
        n_ = len(rects) - 1 - len(own)
        world["names"] = {n_ + i: "the text of the label '%s'" % titles[i] for i in range(len(own))}
        world["names"][n_ + len(own)] = "the magnifier's caption"
        near = lambda e: sorted(e, key=lambda x: x["k"])
        if mv and len(stand) > 1:       # planned where more of the moving parts show: a line can fade as its part goes out of sight, not appear from nothing
            shown = []
            for S in stand:
                MV.use(d, S)
                shown.append(sum(bool(ends(l["part"], l.get("anchors"), 0, l["more"])) for l in labels if l["part"] in mv.mv))
            if shown[0] > shown[-1]:
                stand = stand[::-1]
            plan = stand[-1]
            MV.use(d, plan)
        jobs = [{"ends": near(ends(l["part"], l.get("anchors"), 0, l["more"])), "starts": own[i][1]} for i, l in enumerate(labels)]
        lens = None
        if L and L.get("spot"):
            zone = L.get("zone") or steps[li].get("zone") or []
            e = [dict({"p": cam.project([OL.spot(F, L["spot"])])[0], "k": 0}, **({"a": L["spot"]} if len(L["spot"]) > 3 else {}))]
            if L.get("line") == "spot":
                zone = []
            for l in [] if L.get("named") else labels:
                if l["part"] in zone:
                    e += ends(l["part"], l.get("anchors"), k_["otherAnchor"])
            for z in zone:
                e += points(z, L["points"] if L.get("named") else BL.inner(d, z, more[z]), e[0]["p"])        # (the same points as the page has)
            if d.get("_mech"):      # the magnifier's line stands still: it never leads to a part that moves away
                e = [x for x in e if len(x.get("a") or ()) < 4]
            if taken_away(sight, OL.spot(F, L["spot"]), L.get("zone") or steps[li].get("zone") or [], cuts, dict(cuts0, **(steps[li].get("cut") or {}))):
                e, L["away"] = e[1:], True       # to what is left of it in this view; where nothing is, there is no line
            lens = None if not e else {"lens": LENS_CIRCLE, "ends": near([x for x in e if x["p"]]), "starts": RO.rim_starts(LENS_CIRCLE)}
        linked = [b for b in d.get("boxes") or [] if b.get("part")]
        mine = [blocks["the side box %d" % (d["boxes"].index(b) + 1)] for b in linked]
        bx = [{"ends": near(ends(b["part"], b.get("anchors"), 0, more.get(b["part"]) or [])), "own": r, "starts": RO.box_starts(r)} for b, r in zip(linked, mine)]
        got = RO.page(jobs, lens, bx, world)
        if d.get("_mech"):
            ask = dict(d=d, F=F, cam=cam, world=world, bx=bx, titles=titles, thetas=round_of(d["_mech"], st.get("crank") if key[0] == "s" else None))
            r = 1
            if key[0] == "s" and st.get("crank"):       # between two showings of a step the crank swings through the rest of its turn: better clear all the way
                now, held, r = turning(got, jobs, lens, bans, dict(ask, thetas=round_of(d["_mech"], None)), most=14)
                if not r:
                    got, bans = now, held
            if r:
                got, bans, r = turning(got, jobs, lens, bans, ask)
            if r:
                MX.use(d, th)
                swap, say, help_ = way_out(d, labels, slots, free, scene, own, r, jobs, lens, ask)
                MX.use(d, None)
                if swap:
                    return swap
                R.err("labels", "on %s, as the crank passes %d degrees, %s. The build tried other points of %s that the reader sees" % (where, round(r[0] % d["_mech"].cyc), r[1], say), help_)
                return states, sight
        spans = None
        if mv:      # first a way that serves the whole travel, then one between the places where this view rests, then those places alone
            ask = dict(d=d, F=F, cam=cam, world=world, bx=bx, titles=titles, seen=lambda i, a: sees(labels[i]["part"], a))
            tour, way = MV.whole(mv, plan), MV.between(stand[0], stand[-1])
            for n, (places, most, yields) in enumerate(((tour, 14, False), (tour, 14, True), (way, 20, True), (stand, 20, True))):
                now, held, r = turning(got, jobs, lens, kept, dict(ask, thetas=places, yields=yields), most)
                if not r:
                    got, kept = now, held
                    break
                if n == 1 and key == "open":        # would another place for a label serve the whole travel?
                    MV.use(d, plan)
                    swap, _, _ = way_out(d, labels, slots, free, scene, own, r, jobs, lens, dict(ask, thetas=places, yields=True))
                    if swap:
                        MV.use(d)
                        return swap
            spans = reach(got, jobs, lens, ask, mv, plan)
            MV.use(d, plan)
        rnd = lambda P: [[round(x, 2), round(y, 2)] for x, y in P] if P else None
        routes[key] = {"labels": [rnd(P) for P in got["labels"]], "lens": rnd(got["lens"]), "boxes": [rnd(P) for P in got["boxes"]]}
        if mv:
            routes[key]["at"] = {k: round(v, 3) for k, v in plan.items()}
            if any(spans["labels"]) or spans["lens"]:
                routes[key]["spans"] = spans
            gone = [i for i, (P, J) in enumerate(zip(got["labels"], jobs)) if not P and not J["ends"] and labels[i]["part"] in mv.mv]
            if gone:
                routes[key]["hidden"] = gone       # out of sight here: nothing to point at
                for i in gone if key[0] != "o" or key == "open" else []:
                    unseen.setdefault(titles[i], []).append("the opening page" if key == "open" else "step %d" % (int(key[1:]) + 1))
        elif BD.KNOWN:      # a body shut again in this step hides the rooms in it
            gone = [i for i, (P, J) in enumerate(zip(got["labels"], jobs)) if not P and not J["ends"]]
            if gone and key not in ("open", "off"):
                routes[key]["hidden"] = gone
        if d.get("_mech"):
            tied = [(P, next((e.get("a") for e in J["ends"] if e["p"] == P[-1]), None)) for P, J in zip(got["labels"] + [got["lens"]] + got["boxes"], jobs + [{"ends": []}] + bx) if P]
            MX.use(d, th)
        if mv:
            at_ = lambda P, J: next((e.get("a") for e in J["ends"] if e["p"] == P[-1]), None)
            ride = [(P, at_(P, J)) for P, J in zip(got["labels"] + [got["lens"]] + got["boxes"], jobs + [lens or {"ends": []}] + bx) if P]
        states[key] = {"ride": ride if mv else [], "eye": got["lens"], "stand": stand, "cam": cam, "cuts": cuts, "step": vi, "theta": th, "world": world, "lines": [P for P in got["labels"] + [got["lens"]] + got["boxes"] if P]}
        if d.get("_mech"):
            states[key].update(tied=[q for q in tied if q[0] is not got["lens"]], lens=got["lens"])
        for i, P in enumerate(got["labels"]):
            if P is None and jobs[i]["ends"] and (key == "open" or labels[i]["part"] in (st.get("zone") or [])):
                (R.warn if key != "open" and mv and labels[i]["part"] in mv.mv and d.get("_free") else R.err)("labels/%d" % i, "on %s, no line can lead from the label of '%s' to its part without touching a text or another line" % (where, labels[i]["part"]),
                      "Its part has moved there, and the label stands without a line: leave out another label or make it a small name, and there is room." if key != "open" and mv and labels[i]["part"] in mv.mv and d.get("_free") else "Give it an anchor on a side of the part that faces the label, shorten the label in the way, or leave slots out so that the build places them.")
            elif P is None and jobs[i]["ends"]:
                R.notes.append("the line of the label '%s' is left out on %s: no clean way there" % (labels[i]["part"], where))
        if lens and got["lens"] is None:
            lost.append(where)
        for b, P in zip(linked, got["boxes"]):
            if P is None and key == "open":
                R.warn("boxes/%d/anchors" % d["boxes"].index(b), "no clean line leads from the box to '%s'" % b["part"], "Give an anchor nearer the box, or leave part out.")
        for p in line_problems(got, world, mine):
            R.err("layout", "on %s, %s" % (where, p), "This should not happen: report it as a fault of the build.")
    MX.use(d, None)
    MV.use(d)
    d["routes"] = routes
    for l in labels if steady.on else []:
        steady.tag(l["part"], l["anchors"] + l["more"], base)
    every = [P for r in routes.values() for P in r["labels"] + [r["lens"]] if P]
    R.notes.append("lines routed in %d views: %d straight, %d with one bend, %d with two" % (len(routes), *[sum(len(P) == n for P in every) for n in (2, 3, 4)]))
    for t, w in unseen.items():
        R.notes.append("the label '%s' has no line on %s: its part is out of sight there" % (t, ", ".join(w)))
    if lost:
        R.notes.append("the magnifier's line is left out on %s: another label's line lies across every way there" % ", ".join(lost))
    return states, sight


def turning(got, jobs, lens, bans, ask, most=36):
    """the routes of one view that stay clean through the whole turn of the crank. A line that a moving part would carry into
    something goes to another point instead: the points that failed are left out, one by one, the fewest first.
    (routes, the points left out, None), or (routes, .., the first trouble (angle, words, who)) when nothing helps"""
    d, F, cam, world = ask["d"], ask["F"], ask["cam"], ask["world"]
    who = lambda i: lens if i == "lens" else jobs[i]

    def look(got):
        end = lambda P, J: next((e.get("a") for e in J["ends"] if e["p"] == P[-1]), None) if P else None
        return swing(d, F, cam, [(P, end(P, J)) for P, J in zip(got["labels"], jobs)], world, ask["thetas"], got["lens"], ask["titles"], end(got["lens"], lens) if lens else None, ask.get("seen"), ask.get("yields"))
    first = r = look(got)
    if not r:
        return got, bans, None
    whole = [bool(P) for P in got["labels"]]
    # what is left out is remembered as a point of its part when the part shifts: its place on the page is another in every view
    mark = lambda e: tuple(e["a"]) if len(e.get("a") or ()) > 3 and str(e["a"][3]).startswith("move ") else e["p"]
    tried, queue, n = {frozenset()}, [], 0

    def branch(ban, got, r):
        for i in r[2]:
            P = got["lens"] if i == "lens" else got["labels"][i] if i != "box" else None
            if P and i == "lens":       # the magnifier's line had better go to something that stands still
                away = frozenset(("lens", mark(e)) for e in lens["ends"] if len(e.get("a") or ()) > 3)
                if away and len(away) < len(lens["ends"]) and ban | away not in tried:
                    tried.add(ban | away)
                    queue.insert(0, ban | away)
            if P:
                nxt = ban | {(i, next((mark(e) for e in who(i)["ends"] if e["p"] == P[-1]), P[-1]))}
                if nxt not in tried:
                    tried.add(nxt)
                    queue.append(nxt)
    branch(frozenset(), got, r)
    if bans and bans not in tried:          # what helped in the view before usually helps here
        tried.add(bans)
        queue.insert(0, bans)
    while queue and n < most:
        ban = queue.pop(0)
        n += 1
        left = lambda J, i: dict(J, ends=[e for e in J["ends"] if (i, mark(e)) not in ban])
        now = RO.page([left(J, i) for i, J in enumerate(jobs)], left(lens, "lens") if lens else None, ask["bx"], world)
        if any(w and not P for w, P in zip(whole, now["labels"])) or got["lens"] and not now["lens"]:
            continue
        r = look(now)
        if not r:
            return now, ban, None
        branch(ban, now, r)
    return got, bans, first


def extent_of(v0, right):
    """from where to where a line stays right, looked at from v0: right(v) is 2 (right), 1 (its point is hidden) or 0 (in the way
    of something). A point that something thin hides for a moment is not lost. None: all the way"""
    out = []
    for step in (-0.05, 0.05):
        v, last, dark = v0, v0, 0
        while 0 <= round(v + step, 3) <= 1:
            v = round(v + step, 3)
            k = right(v)
            dark = dark + 1 if k == 1 else 0
            if k == 0 or dark > 2:
                break
            if k == 2:
                last = v
        out.append(last)
    out = [0.0 if out[0] < 0.06 else out[0], 1.0 if out[1] > 0.94 else out[1]]
    return None if out == [0.0, 1.0] else [round(v, 3) for v in out]


def reach(got, jobs, lens, ask, mv, plan):
    """how far each line that goes with a moving part stays right: {labels: [None (all the way, or it stands still) or
    [from, to]], lens: the same}. The page lets it fade beyond"""
    d, F, cam, world = ask["d"], ask["F"], ask["cam"], ask["world"]
    end = lambda P, J: next((e.get("a") for e in J["ends"] if e["p"] == P[-1]), None) if P else None
    ends = [end(P, J) for P, J in zip(got["labels"], jobs)]
    eye = end(got["lens"], lens) if lens else None
    go = lambda P, a: P[:-1] + [cam.project([OL.spot(F, a)])[0] or P[-1]] if P and a and len(a) > 3 else P

    def right(who, a, v):
        MV.use(d, dict(plan, **{k: v for k in mv.like(a[3][5:])}))
        bad = clashes({"labels": [go(P, b) for P, b in zip(got["labels"], ends)], "lens": go(got["lens"], eye), "boxes": []}, world)
        gives = eye and len(eye) > 3 and who != "lens" and str(eye[3])[5:] in mv.like(a[3][5:])         # the magnifier's line fades first, if it is on its way too
        return 0 if any(who in ids and not (gives and "lens" in ids) for _, ids in bad) else 2 if who == "lens" or ask["seen"](who, a) else 1

    def span(who, P, a):
        if not P or not a or len(a) < 4 or not str(a[3]).startswith("move "):
            return None
        return extent_of(plan[a[3][5:]], lambda v: right(who, a, v))
    return {"labels": [span(i, P, a) for i, (P, a) in enumerate(zip(got["labels"], ends))], "lens": span("lens", got["lens"], eye)}


def way_out(d, labels, slots, free, scene, own, r, jobs, lens, ask):
    """no point of these labels gives a clean line through the whole turn: would another place, or one label less?
    ({label: slot} when the build may move it, who was tried, what to do)"""
    ids = [i for i in r[2] if isinstance(i, int)]
    titles, world, all_ = ask["titles"], ask["world"], slots_of(d)
    taken = {slots.get(i, l.get("slot")) for i, l in enumerate(labels)}
    n0 = len(world["rects"]) - 1 - len(own)
    say, good = " and ".join("'%s'" % titles[i] for i in ids) or "the labels", []

    def clean(jobs_, rects):
        a = dict(ask, world=dict(world, rects=rects))
        got = RO.page(jobs_, lens, a["bx"], a["world"])
        return all(P or not J["ends"] for P, J in zip(got["labels"], jobs_)) and turning(got, jobs_, lens, frozenset(), a, most=10)[2] is None
    blocks = [q for k in [None] + list(range(len(d["steps"]))) for b, q in page_blocks(d, k).items() if b != "the caption"]
    for i in sorted(ids, key=lambda i: i not in free):
        side = all_[slots.get(i, labels[i].get("slot"))]
        for s_ in sorted((s for s in all_ if s not in taken), key=lambda s: math.dist((all_[s]["x"], all_[s]["y"]), (side["x"], side["y"]))):
            S, (rect, h) = all_[s_], label_rect(d, labels[i], s_)
            if rect[3] > limits_of(d)[s_]["maxBottom"] + 0.5 or any(gap(rect, q) < 16 for q in blocks + [r_ for k, (r_, _) in enumerate(own) if k != i]) or scene and any(touching(v["occ"], rect) is not None for v in scene.views):
                continue
            n = round(h / LAYOUT["text"]["labelLine"])
            w = min(S["w"], rect[2] - rect[0])
            x0 = S["x"] + S["w"] - w if S["side"] == "L" else S["x"]
            box = (x0, S["y"], x0 + w, S["y"] + h)
            rects = list(world["rects"])
            rects[n0 + i] = box
            if clean([dict(J, starts=RO.text_starts(S["side"], box, S["x"] + S["w"] * S.get("lx", 0.3), n)) if k == i else J for k, J in enumerate(jobs)], rects):
                if i in free:
                    return {i: s_}, say, ""
                good.append("give '%s' \"slot\": \"%s\" (tried: clean there)" % (titles[i], s_))
                break
    if not good:
        for i in ids:
            if clean([dict(J, ends=[]) if k == i else J for k, J in enumerate(jobs)], [q for k, q in enumerate(world["rects"]) if k != n0 + i]):
                good.append("leave out the label of '%s', or make it a small name under names (tried: clean without it)" % titles[i])
    hand = [titles[i] for i in range(len(labels)) if i not in free]
    if hand and not any("slot" in g for g in good):
        good.insert(0, "take \"slot\" out of the labels that have one (%s), so that the build may place them" % ", ".join("'%s'" % t for t in hand))
    if not good:
        good = ["point one of them at a part that stands still or moves less, or leave one of them out"]
    return None, say, "One way: " + "; or ".join(good) + "."


def line_problems(got, world, own=(), titles=None):
    """the rule itself, measured on the finished lines: the margin to every text, the magnifier, and each other"""
    return [text for text, _ in clashes(got, world, own, titles)]


def clashes(got, world, own=(), titles=None):
    """the same with who is in it: [(words, (numbers of the labels, "lens"))]. titles: what the labels are called"""
    bad = []
    lines = [("the line of the label '%s'" % titles[i] if titles else "a label's line", P, False, None, i) for i, P in enumerate(got["labels"])] + [("the magnifier's line", got["lens"], True, None, "lens")] \
        + [("a box's line", P, False, r, "box") for P, r in zip(got["boxes"], own)]
    lines = [x for x in lines if x[1]]
    called = world.get("names") or {}
    for n, P, lens, mine, who in lines:
        for k_, r in enumerate(world["rects"]):
            if r is mine:
                continue
            if any(RO.hits(a, b, r, 6) for a, b in zip(P, P[1:])):
                bad.append(("%s runs within 6 px of %s" % (n, called.get(k_) or "a text at %s" % [round(v) for v in r]), (who,)))
        o = world["circle"]
        if o and any(RO.point_seg(o, a, b) < o[2] + (-1 if lens and not k else 5) for k, (a, b) in enumerate(zip(P, P[1:]))):
            bad.append(("%s runs through the magnifier" % n, (who,)))
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            if RO.line_gap(lines[i][1], lines[j][1]) < 4:
                bad.append(("%s touches %s" % (lines[i][0], lines[j][0]), (lines[i][4], lines[j][4])))
    return bad


def too_wide(d, scene):
    """is a standing machine simply too wide for the room between the two columns of labels? (words, fix, how many times), or None"""
    if not OL.ORIENT["up"]:
        return None
    S = slots_of(d).values()
    room = min(q["x"] for q in S if q["side"] == "R") - max(q["x"] + q["w"] for q in S if q["side"] == "L") - 2 * MARGIN
    worst = None
    for v in scene.views:
        q = [c for cell in v["occ"].values() for c in cell if not str(c[2]).startswith("flow ")]
        if q:
            lo, hi = min(q, key=lambda c: c[0]), max(q, key=lambda c: c[0])
            if worst is None or hi[0] - lo[0] > worst[0]:
                worst = (hi[0] - lo[0], lo[2], hi[2], v["label"])
    if not worst or worst[0] <= room:
        return None
    names = {p["id"]: p.get("name", p["id"]) for p in d["parts"]}
    a, b = names.get(worst[1], worst[1]), names.get(worst[2], worst[2])
    return ("the machine is too wide for an upright page: drawn as small as the build goes it is still %d px wide (%s, in %s), and between the two columns of labels there is room for %d px" % (
                round(worst[0]), "from '%s' to '%s'" % (a, b) if a != b else "'%s'" % a, worst[3], room),
            "Bring that down to about %d%%: make those parts narrower, or leave out what is not needed to understand the machine. A machine wider than it is tall lies down better: leave \"orientation\" out, then its axis runs from left to right and the labels stand above and below it." % max(1, int(100 * room / worst[0])),
            worst[0] / room)


SHORT = 7        # so many words of a label's sentence make one line or two


def helps_most(d, C, ext, scene):
    """which label to shorten: each long one alone is cut to a few words, and the layout asked again: (the labels for which
    that is enough, those tried), longest first"""
    long = sorted((l for l in d["labels"] if words(str(l.get("text"))) > SHORT + 1), key=lambda l: -words(str(l["text"])))
    cut = lambda l: dict(l, text=LA.first(str(l["text"]), SHORT).rstrip(",;") + ".")
    return [l for l in long if layout_labels(Report(), C, dict(d, labels=[cut(q) if q is l else q for q in d["labels"]]), ext, scene.center, scene.dist, scene, scene.off)], long


def explain_labels(R, d, scene, fixed, C=None, ext=None):
    why = []
    enough, long = helps_most(d, C, ext, scene) if ext else ([], [])
    called = lambda l: "'%s' (now %d words)" % (next((p.get("name", p["id"]) for p in d["parts"] if p["id"] == l["part"]), l["part"]), words(str(l.get("text"))))
    for i, s_ in fixed.items():
        rect, h = label_rect(d, d["labels"][i], s_)
        if rect[3] > limits_of(d)[s_]["maxBottom"] + 0.5:
            why.append("the label for '%s' in %s runs too low (%d lines)" % (d["labels"][i]["part"], s_, round(h / LAYOUT["text"]["labelLine"])))
        elif any(gap(rect, b) < 16 for b in page_blocks(d).values()):
            why.append("%s takes the place %s of the label for '%s'" % (next(n for n, b in page_blocks(d).items() if gap(rect, b) < 16), s_, d["labels"][i]["part"]))
        else:
            for v in scene.views:
                pid = touching(v["occ"], rect)
                if pid is not None:
                    why.append("in %s the drawing (%s) reaches the label for '%s' in %s" % (v["label"], pid, d["labels"][i]["part"], s_))
                    break
    if ext and not why:     # which label is it? ask again without each of them
        names = {p["id"]: p.get("name", p["id"]) for p in d["parts"]}
        for i, l in enumerate(d["labels"]):
            if len(d["labels"]) > 3 and layout_labels(Report(), C, dict(d, labels=[q for q in d["labels"] if q is not l]), ext, scene.center, scene.dist, scene, scene.off):
                why.append(l)
        wide = too_wide(d, scene)
        if wide and not why:
            R.err("view", *wide[:2])
            return
        if why:
            used = lambda l: sum(l["part"] in (s.get("zone") or []) for s in d["steps"])
            best = cheapest(d, why)[:2]
            why = ["without the label of %s there is one" % " or of ".join("'%s' (in %d of the steps)" % (names.get(l["part"], l["part"]), used(l)) for l in best)] + ([wide[0].replace("too wide", "wide")] if wide else [])
    R.err("labels", "no clean layout of the labels exists (leaders would cross, run through text, or the drawing would touch a label)%s" % (": " + "; ".join(why[:3]) if why else ""),
          "%s make the one named here a small label under names, or give it an anchor on the side of its part that faces the slot. Leave slot out so that the build may choose%s." % (
              "Shorten %s to about %d words: tried, and that alone makes room. Else" % (called(enough[0]) + ("".join(", or %s" % called(l) for l in enough[1:2])), SHORT) if enough
              else "Shortening one label alone does not make room (tried: %s). Shorten the first two, or" % ", ".join(called(l) for l in long[:4]) if len(long) > 1 else "The labels are short enough already. To make room,",
              " (set by hand here: %s)" % ", ".join("'%s'" % next((p.get("name", p["id"]) for p in d["parts"] if p["id"] == d["labels"][i]["part"]), i) for i in fixed) if fixed else ""))


# ---------------- lens views: shorthand and inheritance ----------------
LOOK_FROM = {"side": (-26.0, 0.0), "front": (-30.0, -0.85), "back": (-30.0, 0.85), "front-quarter": (-32.0, -0.55),
             "back-quarter": (-32.0, 0.55), "above": (-80.0, 0.0), "below": (70.0, 0.0)}
# named close-ups: a rotor seen from its front quarter; a half section through the parts; an element inside its
# housing (the housing cut open, the element whole); the parts whole from outside
RECIPES = {"section": {"section": True}, "rotor": {"from": "front-quarter", "section": False, "zoom": 1.15},
           "inside": {"section": "inside"}, "whole": {"section": False}}


def listof(R, path, v):
    if v is None:
        return []
    if not isinstance(v, list):
        R.err(path, "should be a list", "Write [ ... ].")
        return []
    return v


def shape_owner(d):
    own = {}
    for p in d.get("parts", []):
        for sh in p.get("shapes", []):
            own[sh["name"]] = (p["id"], sh)
    return own


def expand_show(d, items):
    """`use` may name a shape or a whole part; a part becomes all its shapes."""
    own = shape_owner(d)
    parts = {p["id"]: p for p in d.get("parts", [])}
    out = []
    for it in items:
        if it["use"] in own:
            out.append(it)
        elif it["use"] in parts:
            for sh in parts[it["use"]]["shapes"]:
                x = dict(it)
                x["use"] = sh["name"]
                out.append(x)
    return out


def radial_span(d, sh, s0, s1):
    """the smallest inner radius of a turned shape or loft between s0 and s1 (None if it does not reach there)"""
    grid = [s0 + (s1 - s0) * k / 8 for k in range(9)]
    out = []
    for s in grid:
        if sh["type"] == "revolve":
            prof = sh["profile"]
            xs = []
            for i in range(len(prof)):
                a, b = prof[i], prof[(i + 1) % len(prof)]
                if (a[1] - s) * (b[1] - s) <= 0 and a[1] != b[1]:
                    xs.append(a[0] + (s - a[1]) * (b[0] - a[0]) / (b[1] - a[1]))
            if xs:
                out.append(min(xs))
        elif sh["type"] == "loft":
            st = sh["sections"]
            if st[0]["s"] <= s <= st[-1]["s"]:
                for k in range(len(st) - 1):
                    if st[k]["s"] <= s <= st[k + 1]["s"]:
                        t = (s - st[k]["s"]) / max(st[k + 1]["s"] - st[k]["s"], 1e-9)
                        w = st[k]["w"] + (st[k + 1]["w"] - st[k]["w"]) * t
                        h = st[k]["h"] + (st[k + 1]["h"] - st[k]["h"]) * t
                        out.append(min(w, h) - sh["thickness"])
                        break
    if len(out) < 5:
        return None
    return min(out)


def enclosers(d, shapes):
    """names of shapes that wrap round another shown shape (a sleeve, a housing, a nozzle round a coil)"""
    info = {}
    for pid, sh in shapes:
        pts = OL.sample_parts({"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]}]}, 0.25, 24)
        if pts:
            rr = [math.hypot(q[0], q[2]) for q in pts]
            info[sh["name"]] = (min(q[1] for q in pts), max(q[1] for q in pts), max(rr))
    out = set()
    for pid, X in shapes:
        if X["type"] not in ("revolve", "loft") or X["name"] not in info:
            continue
        for pid2, Y in shapes:
            if Y is X or Y["name"] not in info or Y["name"] in out:
                continue
            ys0, ys1, yr = info[Y["name"]]
            xs0, xs1, _ = info[X["name"]]
            o0, o1 = max(xs0, ys0), min(xs1, ys1)
            if o1 - o0 < 0.5 * max(ys1 - ys0, 1e-6):
                continue
            inner = radial_span(d, X, o0, o1)
            if inner is not None and inner >= 0.9 * yr:
                out.add(X["name"])
                break
    return out


def solve_look(d, L, ext):
    """A close-up asked for in words: look at these parts from this side, in section or whole. Shapes that wrap
    round the others (a sleeve round a coil) are left out of a whole view and cut in half in a section."""
    opt = dict(RECIPES.get(L.get("recipe", "section"), {}))
    opt.update({k: L[k] for k in ("from", "section", "zoom") if k in L})
    hide = set(L.get("hide") or [])
    shapes = [(p["id"], sh) for p in d["parts"] if p["id"] in L["look"] and p["id"] not in hide for sh in p["shapes"] if sh["name"] not in hide]
    wrap = enclosers(d, shapes)
    target = [(pid, sh) for pid, sh in shapes if sh["name"] not in wrap] or shapes
    sub = {"walls": d.get("walls"), "parts": [{"id": pid, "shapes": [sh]} for pid, sh in target]}
    pts = OL.sample_parts(sub, max(ext[1] - ext[0], 1) / 80, 36) or [(1.0, 0.0, 0.0, "")]
    rs = [(math.hypot(q[0], q[2]), q[1]) for q in pts]
    rmax = max(r for r, _ in rs) or 1
    s0, s1 = min(x for _, x in rs), max(x for _, x in rs)
    sc = (s0 + s1) / 2
    size = max(s1 - s0, 2 * rmax, 1e-3)
    section = opt.get("section", True)
    zoom = opt.get("zoom", 1)
    side, axial = LOOK_FROM[opt.get("from", "side")]
    if section is True:
        T = OL.loc(0.6 * rmax, sc, -100)
    elif section == "inside":
        T = OL.loc(0.2 * rmax, sc, -70)
    else:
        T = OL.loc(0.3 * rmax, sc, -40)
    rad = OL.loc(1, 0, side)
    k = math.sqrt(max(0.0, 1 - axial * axial))
    dv = (rad[0] * k, axial, rad[2] * k)
    cx, cy, cz = (sum(q[i] for q in pts) / len(pts) for i in range(3))
    off_axis = math.hypot(cx, cz) > 0.35 * rmax
    if off_axis:   # a part off the axis (a handle, a bracket): look at its middle from the reader's side
        T = (cx, cy, cz)
        o = (cx / math.hypot(cx, cz), 0.0, cz / math.hypot(cx, cz))
        v = (0.35 * o[0], axial * 0.6 - 0.25, 0.35 * o[2] + 1.0)
        Ln = math.sqrt(sum(c * c for c in v))
        dv = tuple(c / Ln for c in v)
        xs = [q[0] for q in pts]; ys = [q[1] for q in pts]; zs = [q[2] for q in pts]
        size = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 1e-3)
    dist = (size * 0.62 / zoom) / math.tan(math.radians(15))
    E = (T[0] + dv[0] * dist, T[1] + dv[1] * dist, T[2] + dv[2] * dist)
    back = lambda q: [round(math.hypot(q[0], q[2]), 4), round(q[1], 4), round(math.degrees(math.atan2(q[0], q[2])), 3)]
    show = []
    for pid, sh in shapes:
        it = {"use": sh["name"]}
        wrapped = sh["name"] in wrap
        if section is True or (section == "inside" and wrapped):
            if sh["type"] == "revolve" and not sh.get("whole"):
                it["section"] = True
            elif sh["type"] == "blades":
                it["clip"] = True
            elif wrapped:
                continue
        elif wrapped:
            continue
        show.append(it)
    spot = back(T) if off_axis else [round(0.85 * rmax, 4), round(sc, 4), -40]
    out = {"eye": back(E), "at": back(T), "fov": 30, "spot": spot, "caption": L["caption"], "show": show}
    if L.get("marks"):
        out["marks"] = L["marks"]
    return out


def wall_type(d, name):
    return next((sh["type"] for p in d["parts"] for sh in p["shapes"] if sh.get("name") == name), None)


def resolve(R, d, ext):
    """Fill in what the author may leave out: shape names, lens shorthand and inherited lens views, the lens views of
    the opening page and the switched-off machine. Works on d in place."""
    for p in d.get("parts", []):
        for i, sh in enumerate(p.get("shapes", [])):
            if not sh.get("name"):
                sh["name"] = "%s-%d" % (p["id"], i + 1)
    steps = d["steps"]
    borrowed = {}
    for i, s_ in enumerate(steps):   # a lens borrowed from another step: kept aside until that step's view is made
        L = s_.get("lens")
        if L == "previous":
            if i == 0:
                R.err("steps/0/lens", "the first step has no previous lens view", "Give it a view.")
                continue
            L = {"same": i}
        if isinstance(L, dict) and "same" in L:
            j = L["same"] - 1
            jl = steps[j].get("lens") if isinstance(j, int) and 0 <= j < len(steps) else None
            if not (0 <= j < len(steps)) or j == i or jl == "previous" or (isinstance(jl, dict) and "same" in jl):
                R.err("steps/%d/lens/same" % i, "'same' must name another step (1 to %d) that has its own view" % len(steps), "Point it at a step whose lens is written out.")
                continue
            borrowed[i] = (j, L.get("caption"))
    prev, broken = None, bool(R.errors)
    for i, s_ in enumerate(steps):
        if i in borrowed:
            continue
        MX.use(d, MX.ref(d, s_))
        MV.look(d, s_)
        L = s_.get("lens")
        if (broken or R.errors and not d.get("_free")) and not (isinstance(L, dict) and "eye" in L):
            # the file has errors already: do not sample shapes that may be malformed; the build stops after this pass
            s_["lens"] = {"eye": [10, 0, 0], "at": [0, 0, 0], "fov": 30, "spot": [0, 0, 0], "caption": (L or {}).get("caption", "x") if isinstance(L, dict) else "x", "show": []}
            continue
        if L is None or (isinstance(L, dict) and not any(k in L for k in ("look", "eye", "same"))):
            L = dict(L or {}, look=list(s_.get("zone") or []))
        if isinstance(L, dict) and "look" in L:
            d.setdefault("_lens_words", {})[i] = L
            names = {p["id"]: p.get("name", p["id"]) for p in d["parts"]}
            cap = L.get("caption") or (LA.word("closeUp", name=(lambda n: n.lower() if LA.english() else n)(names.get(L["look"][0], L["look"][0]))) if L["look"] else LA.word("closeUpAny"))
            hints = dict(L, _zone=s_.get("zone") or [])
            if set(LN.caption_head(cap)) & LN.MOTION_WORDS["boil"] and any(sh.get("type") == "contents" for _, sh in LN.subject_shapes(d, L["look"])):
                hints["_band"] = (0.0, 0.6)   # bubbles form on the hot floor: look low in the liquid
            fpts = LN.flow_points(d, s_, cap) if not (set(LN.caption_head(cap)[:1]) & LN.vocab(d, set(L["look"]), None)) else None
            if fpts:
                hints["_flowpts"] = fpts
            view, m, fails = LN.solve(d, LN.caption_order(d, L["look"], cap), hints, prev, ext)
            if view and m.get("left"):        # (what does not show in this step at all is not missed there)
                m["left"] = [k for k in m["left"] if k not in {sh["name"] for p in d["parts"] if p["id"] in MV.unseen(d, s_, i) for sh in p["shapes"]}]
            if view and m.get("left"):
                mine = {sh["name"] for p in d["parts"] if p["id"] in {pid for pid, _ in LN.subject_shapes(d, L["look"])} for sh in p["shapes"]} & set(m["left"])
                R.notes.append("the close-up of step %d leaves out what stood before its subject: %s%s" % (i + 1, ", ".join("'%s'" % k for k in m["left"]),
                               ". %s belong%s to the same part: write %s in \"look\" too to keep it whole" % (" and ".join("'%s'" % k for k in sorted(mine)), "s" if len(mine) == 1 else "", " and ".join('"%s"' % k for k in sorted(mine))) if mine else ""))
            if not view or fails:
                fact, fix = LN.advise(d, set(L["look"]), L, prev, ext, fails, view, s_) if view else ("the parts to look at draw nothing", "Name parts that have shapes.")
                R.err("steps/%d/lens" % i, "the close-up of step %d cannot be made readable: %s" % (i + 1, fact), fix)
                s_["lens"] = {"eye": [10, 0, 0], "at": [0, 0, 0], "fov": 30, "spot": [0, 0, 0], "caption": cap, "show": []}
                continue
            view, m = LN.uncovered(d, m, LN.caption_order(d, L["look"], cap), hints, prev, ext) or (view, m)
            wall = LN.walled(d, s_, dict(view, caption=cap), set(L["look"]))
            if wall:
                order = LN.caption_order(d, L["look"], cap)
                other = LN.round_the_wall(d, s_, dict(view, caption=cap), order, hints, prev, ext)
                if other:
                    view, m = other
                else:
                    R.err("steps/%d/lens" % i, "the close-up of step %d is filled by the plain side of '%s': only %.0f%% of the circle is left to what its caption names (%s)" % (i + 1, wall[0], wall[1] * 100, cap),
                          LN.past_the_wall(d, s_, dict(view, caption=cap), wall[0], list(L["look"]), hints, prev, ext)
                          or ("Cut '%s' open: give it a \"clip\" layer of its own, and put a thinner plate inside it." if (wall_type(d, wall[0]) == "plate") else "The build tried every side, with '%s' cut open and left out, and none reads: make the hollow in it wider, or give the hollow a lining of its own (a thin turned shape with the same \"layer\") and name that in \"look\".") % wall[0]
                          + " Or let this step show another step's close-up: \"lens\": {\"same\": %d}." % (1 if i else 2))
            else:
                view, m = LN.whole_mover(d, s_, view, L["look"], cap, hints, prev, ext) or (view, m)
            prev = tuple(view.pop("chain", view["dir"]))
            behind = view.pop("behind", None)
            if behind:
                R.warn("steps/%d/lens" % i, *LN.standing_before(d, s_, L, behind, (i + 1, names.get(behind[0], behind[0]).lower()), prev, ext))
            view["caption"] = cap
            view["marks"] = L.get("marks") or LN.auto_marks(d, view, set(L["look"]), s_)
            if d.get("_free"):
                view["marks"] = [dict(k, straight=True) if k.get("type") == "flow" else k for k in view["marks"]]
            if view.pop("way", None) and not L.get("marks"):
                LN.on_the_way(view["marks"])
            d.setdefault("_lens_metrics", {})[i] = m
            view.pop("dir", None); view.pop("mode", None)
            m, on = d.get("_move"), {pid for pid, _ in LN.subject_shapes(d, L["look"])}
            if m and on and all(k in m.mv for k in on):         # the close-up is of a part that moves: its line goes there too
                pid = sorted(on)[0]
                h = m.home(pid, OL.loc(*OL.Frame(d).point(view["spot"])))
                view["spot"] = [round(math.hypot(h[0], h[2]), 3), round(h[1], 3), round(math.degrees(math.atan2(h[0], h[2])), 1), "move " + pid]
            who = view.pop("_who", None)
            if "spot" in L:
                view["_aim"] = L["spot"]
            along = LN.track(d, view, who) if who else None
            if along:
                view["track"] = along
            s_["lens"] = L = view
        if isinstance(L, dict) and "show" in L:
            L["show"] = expand_show(d, L["show"])
    MX.use(d, None)
    for i, (j, cap) in borrowed.items():
        L = dict(steps[j]["lens"])
        if cap:
            L["caption"] = cap
        asked = (d.get("_lens_words") or {}).get(j)
        if asked and not asked.get("marks") and isinstance(steps[i], dict) and "eye" in L:      # the view is borrowed, what flows and moves in it is this step's own
            MX.use(d, MX.ref(d, steps[i]))
            MV.look(d, steps[i])
            L["marks"] = LN.auto_marks(d, L, set(asked["look"]), dict(steps[i], lens=L))
            MX.use(d, None)
        steps[i]["lens"] = L
        if j in (d.get("_lens_metrics") or {}):
            d["_lens_metrics"][i] = d["_lens_metrics"][j]
    if R.errors:
        return
    own = shape_owner(d)
    for i, s_ in enumerate(steps):
        shown = {own[it["use"]][0] for it in s_["lens"].get("show", []) if it["use"] in own}
        if not shown & set(s_.get("zone") or []):
            R.err("steps/%d/lens" % i, "the lens of step %d shows nothing of the parts the step is about (%s)" % (i + 1, ", ".join(s_.get("zone") or [])),
                  "Show at least one of them, for example {\"look\": [\"%s\"], \"caption\": \"...\"}." % ((s_.get("zone") or ["part"])[0]))
    lens = d.get("lens") or {}
    res = {}
    for k in ("opening", "off"):
        o = lens.get(k) or {}
        st = o.get("step", 1)
        res[k] = {"step": st - 1, "caption": o.get("caption") or steps[st - 1]["lens"]["caption"]}
    d["lens"] = res


# ---------------- the whole file ----------------
def turned(d, way):
    """a copy of the file that says whether the thing stands or lies"""
    return dict({k: v for k, v in d.items() if way == "upright" or k != "floats"}, orientation=way)       # (nothing that lies has a shadow under it)


def standing_or_lying(d):
    """a file whose places are x, y and z may leave out whether the thing stands between two columns of labels or lies with labels all
    round it. The first guess goes by its shape (free.expand). Where the other way could show it clearly larger, both are framed, and
    the one that shows it larger is taken. Tissue keeps the first guess: a body that stands has narrower columns beside it, and parts
    of it swing out into the room round it"""
    if not isinstance(d, dict) or d.get("space") != "xyz" or "orientation" in d or FR.stands_by_itself(d) or JT.flesh(d):
        return _validate(d)
    R, out = _validate(d, "larger")
    if not isinstance(out, Framed):
        return R, out
    R, page = _validate(turned(d, out.other), out.size * CLEARLY)
    if not isinstance(page, Framed) and not R.errors and not R.held:
        ways = {"horizontal": "with labels all round it (\"orientation\": \"horizontal\")", "upright": "between two columns of labels (\"orientation\": \"upright\")"}
        R.notes.append("the thing is framed %s: %s it would be drawn smaller" % (ways[out.other], ways[out.way]))
        return R, page
    return _validate(turned(d, out.way))


CLEARLY = 1.1       # the first guess stays unless the thing is drawn so many times larger the other way
Framed = collections.namedtuple("Framed", "way other size")     # which way it was framed, the other way, how large it is drawn


def framed(fr, lost):
    """how large the thing is drawn in this framing. Each label that found no room and lost its sentence counts as a tenth of it"""
    way, other = ("upright", "horizontal") if OL.ORIENT["up"] else ("horizontal", "upright")
    return Framed(way, other, 0.9 ** lost / fr[1] if fr else 0.0)


def may_be_larger(scene):
    """could the thing be drawn clearly larger on the stage it has the other way, if nothing but its edges held it?"""
    at = [c for cell in scene.views[0]["occ"].values() for c in cell]
    st = STAGE if OL.ORIENT["up"] else STAGE_NARROW
    return bool(at) and min((st[2 + k] - st[k]) / max(1e-6, max(c[k] for c in at) - min(c[k] for c in at)) for k in (0, 1)) > CLEARLY


def validate(d):
    try:
        R, out = standing_or_lying(d)
        if R.held:
            R.errors, out = R.held + [e for e in R.errors if e not in R.held], None
        MV.said_of(R)
        return R, out
    except Exception as e:   # never a traceback for the author; the fuzzer counts these separately
        R = Report()
        if HELD:
            R.errors = list(HELD)
            return R, None
        R.err("(internal)", "the validator could not read this file (%s: %s)" % (type(e).__name__, str(e)[:120]),
              "Check the types of the values near the last change against reference/spec.md.")
        R.internal = True
        return R, None


def without_control(R, d):
    """a still body needs no control and no `motion`: what the page's model needs is filled in here. `always` is 1 all the
    time; it is there whenever something names it. True when the page has no control"""
    mo = d.get("motion")
    if mo is None:
        mo = d["motion"] = {}
    still = "drive" not in mo
    if still:
        for k in ("hand",):
            if k in mo:
                R.err("motion/" + k, "nothing can be turned by hand on a page without a control", "Leave it out, or give the page a \"drive\".")
        if (d.get("meta") or {}).get("offCaption") or (d.get("lens") or {}).get("off"):
            R.err("meta/offCaption" if (d.get("meta") or {}).get("offCaption") else "lens/off", "this page has no control, so it is never switched off", "Leave it out.")
        mo["drive"] = {"name": "Always", "idle": 0.02, "start": 1}
        mo.setdefault("running", ALWAYS)
        mo.setdefault("quantities", {})
    if isinstance(mo.get("quantities"), dict) and ALWAYS not in mo["quantities"] and (still or '"%s"' % ALWAYS in json.dumps(d)):
        mo["quantities"] = dict({ALWAYS: {"type": "table", "of": "drive", "points": [[0, 1], [1, 1]]}}, **mo["quantities"])
    return still


def gauge_room(R, mo):
    """how long the line of each gauge with a number is drawn: what the widest number it can show leaves of its place, the same
    for both gauges of a page, or a message where too little is left"""
    slider = isinstance(mo.get("position"), dict)
    G = [(i, g) for i, g in enumerate(mo.get("gauges") or []) if isinstance(g, dict) and "words" not in g]
    line = GAUGE["line"]
    for i, g in G:
        g.pop("line", None)
        most, said_so = (g["most"], "{n}" + str(g.get("unit", ""))) if is_num(g.get("most")) else (100, LA.word("percent"))
        most = math.floor(most + 0.5)
        said = max((said_so.replace("{n}", str(n)) for n in range(max(0, most - 2000), most + 1)), key=lambda t: text_width(t, GAUGE["size"]))
        w = text_width(said, GAUGE["size"]) + 1
        left = (SLIDER["gauge"] if slider else GAUGE["room"]) - GAUGE["gap"] - w
        if left < GAUGE["least"]:
            R.err("motion/gauges/%d/unit" % i, "the widest reading of this gauge, '%s', is %d px wide, and beside its line there is room for %d" % (said, w, w + left - GAUGE["least"]), "A shorter unit (\" mm\", \" cm\", \"\u00b0\"), or a larger one with smaller numbers: \"from\": 0, \"to\": 12, \"unit\": \" cm\".")
            continue
        line = min(line, math.floor(left))
    if line < GAUGE["line"]:
        for _, g in G:
            g["line"] = line


GAUGE = {"room": 118, "line": 70, "least": 40, "gap": 10, "size": 15}      # px: a gauge beside a lever, its line and the shortest one that still reads, the space before the number, the number


def beside_slider(R, mo):
    """the words at the top right of the page, beside the slider of a position: is there room for them?"""
    P, G = mo["position"], [g for g in mo.get("gauges") or [] if isinstance(g, dict)]
    check_text(R, "motion/position/name", P["name"], 3, name="control name")
    room = SLIDER["room"] - (SLIDER["gauge"] + SLIDER["gap"] if G else 0)
    if isinstance(P["name"], str) and text_width(P["name"], 13, True) > room:
        R.err("motion/position/name", "'%s' is too wide for its place beside the gauges" % P["name"] if G else "'%s' is too wide" % P["name"], "One short word: \"Bend\", \"Key\", \"Handle\".")
    for i, (n, _) in enumerate(P["stops"]):
        w = text_width(n, 12)
        if w > room - SLIDER["words"]:
            R.err("motion/position/stops/%d" % i, "the stop '%s' is %d px wide, and beside the slider%s there is room for %d" % (n, w, " and its gauges" if G else "", room - SLIDER["words"]), "One short word (\"Bent\", \"Half\")%s." % (", or leave the gauges out" if G else ""))
    for i, g in enumerate(G):
        if LA.lower(str(g.get("name")).strip()) == LA.lower(str(P["name"]).strip()):
            R.warn("motion/gauges/%d/name" % i, "the slider and the gauge beside it are both called '%s'" % g["name"], "Call the slider by what the hand moves (\"Knee\", \"Key\", \"Handle\"), and the gauge by what it shows (\"Bend\").")
        for n, size in [(g.get("name"), 13)] + [(w, 15) for w in g.get("words") or []]:
            if isinstance(n, str) and text_width(n, size, size == 13) > SLIDER["gauge"]:
                R.err("motion/gauges/%d" % i, "'%s' is %d px wide, and a gauge has %d" % (n, text_width(n, size, size == 13), SLIDER["gauge"]), "A shorter word.")


SLIDER = {"room": 208, "gauge": 112, "gap": 8, "words": 36}      # px: the control's block, a gauge, the space between, and where the words beside the slider begin


def idle_control(R, d):
    """a control has to change something in the drawing: turn, move, fill, colour, swell or make something flow"""
    mo = d["motion"]
    qs, moved = mo.get("quantities") or {}, {"drive"}
    for _ in range(len(qs) + 1):
        more = {k for k, q in qs.items() if isinstance(q, dict) and set(x for x in LN._deps(q) if isinstance(x, str)) & moved}
        more |= {k for e in mo.get("events") or [] if isinstance(e, dict) and e.get("when") in moved for k in e.get("set") or {}}
        if more <= moved:
            break
        moved |= more
    if any(sh.get("type") in ("charge", "flame", "spray", "spark") for p in d["parts"] for sh in p["shapes"]) or d.get("links"):
        return
    seen = [s.get("speed") for s in (d.get("spools") or {}).values()] + [(mo.get("glow") or {}).get("by")] + [m.get("by") for m in (d.get("materials") or {}).values() if isinstance(m, dict)]
    seen += [x for f in d.get("flows") or [] for x in (f.get("rate"), (f.get("heat") or {}).get("by"))] + [(p.get("move") or {}).get("by") for p in d["parts"]]
    for p in d["parts"]:
        for sh in p["shapes"]:
            seen += [sh.get(k) for k in ("by", "bubbles", "warm")] + [(sh.get(k) or {}).get(j) for k, j in (("level", "by"), ("pieces", "chop"), ("swells", "by"), ("wave", "by"), ("wave", "strength")) if isinstance(sh.get(k), dict)] + (sh["by"] if isinstance(sh.get("by"), list) else [])
    if not any(isinstance(x, str) and x in moved for x in seen):
        R.err("motion/drive", "the control '%s' changes nothing a reader can see in the drawing" % (mo.get("drive") or {}).get("name"),
              "Let something follow it (a flow's `rate`, a part's `move`, a level, a `swells`, a material's `by`), or take `drive` out: a thing that stands still needs no control and no `motion`.")


HELD = []


def _validate(d, ask=None):
    """ask (standing_or_lying): "larger" stops when the framing is found, and gives it (Framed) in place of the page, where the thing may be
    drawn larger the other way; a number does so where it is drawn no larger than that"""
    HELD.clear()
    for kept in (BLOCK_CACHE, WARM, _FINE):     # these know a subject only by its id, which a later subject may get again
        kept.clear()
    OL.set_orientation(d)
    R = Report()
    if not isinstance(d, dict):
        R.err("", "the file should hold one JSON object", "See the example in reference/spec.md.")
        return R, None
    top = {"format", "starter", "space", "seen", "lean", "orientation", "hangs", "floats", "face", "detail", "sidePictures", "outsideStep", "systems", "likeness", "meta", "view", "walls", "cut", "materials", "spools", "motion", "parts", "flows", "labels", "names", "steps", "lens", "boxes", "facts", "simplified", "credits", "axes", "links", "cycle"}
    check_keys(R, "", d, top, {"format", "meta", "parts", "labels", "steps"})
    check_simplified(R, d)
    check_credits(R, d)
    if d.get("orientation", "horizontal") not in ("horizontal", "upright"):
        R.err("orientation", "orientation is \"horizontal\" (the default: the axis lies left to right) or \"upright\" (the axis stands up, on a base)",
              "A blender, kettle or mixer is upright; a jet engine, hair dryer or pump lies down.")
    if "hangs" in d and (d["hangs"] is not True or d.get("orientation") != "upright"):
        R.err("hangs", "hangs is true, for an upright machine that hangs from above", "A ceiling fan: \"orientation\": \"upright\", \"hangs\": true. Leave it out for a machine that stands.")
    if "floats" in d and (d["floats"] is not True or d.get("orientation", "upright" if "space" in d else "") != "upright" or d.get("hangs")):
        R.err("floats", "floats is true, for an upright thing that rests on nothing", "An organ of the body: \"orientation\": \"upright\", \"floats\": true. It is then drawn without a shadow under it. Leave it out for a thing that stands or lies.")
    if d.get("outsideStep", "faded") not in ("faded", "white"):
        R.err("outsideStep", "outsideStep is \"faded\" (the default) or \"white\"", "Write \"white\" to draw what a step is not about in white paper and ink, or leave it out.")
    if d.get("sidePictures", "book") not in ("scene", "book"):
        R.err("sidePictures", "sidePictures is \"book\" (the default) or \"scene\"", "Leave it out: the side pictures are drawn like the books' own.")
    if d.get("detail", "auto") not in ("auto", "off"):
        R.err("detail", "detail is \"auto\" (the default) or \"off\"", "Leave it out to get the automatic detail.")
    if d.get("format") != "illustrate/1":
        R.err("format", "format should be \"illustrate/1\"", "Write \"format\": \"illustrate/1\".")
    if isinstance(d.get("meta"), dict) and isinstance(d["meta"].get("title"), str) and SR.HOLD.search(d["meta"]["title"]):
        d, said_ = drafted(d)
        R.notes += said_
    if not structure(R, d):
        return R, None
    LA.use(d)
    draft = SR.still(R, d)
    d = copy.deepcopy(d)       # housings and stands become plain shapes; the author's data stays as it is
    MV.alone(R, d)
    says_nothing(R, d)
    MS.look(d)
    if R.errors or not FR.expand(R, d, check_keys):
        return R, None
    HELD[:] = R.held = R.errors
    R.errors = []         # what is wrong with the places of labels, marks and moves does not keep the rest from being looked at
    OL.set_orientation(d)
    within = TI.coats(R, d, check_keys)
    TI.sheaths(R, d, check_keys)
    SF.curved(R, d)
    BD.expand(R, d, check_keys)
    if R.errors or not EX.expand(R, d, check_keys) or not BL.expand(R, d, check_keys):
        return R, None
    if any(sh.get("type") in TI.NEW or "scallop" in sh for p in d["parts"] for sh in p.get("shapes") or [] if isinstance(sh, dict)):
        TI.expand(R, d, OL.Frame(d), check_keys)
        if R.errors:
            return R, None
    still = without_control(R, d)
    shelves = {(i, j): sh.pop("_shelves") for i, p in enumerate(d["parts"]) for j, sh in enumerate(p["shapes"]) if "_shelves" in sh}      # only for a message
    C = Ctx(d)
    C.rows = []
    meta = d.get("meta") or {}
    if check_keys(R, "meta", meta, {"title", "intro", "language", "english", "words", "opening", "offCaption", "drawingLabel"}, {"title", "intro", "drawingLabel"}):
        check_text(R, "meta/title", meta.get("title"), LIMITS["title"], name="title")
        whole, R = R, Report() if SR.held(meta.get("title")) else R        # (while the title is a draft, too long an intro is only mentioned)
        check_text(R, "meta/intro", meta.get("intro"), LIMITS["intro"], name="intro")
        if isinstance(meta.get("intro"), str) and wrap_lines(meta["intro"], LAYOUT["text"]["introWidth"], LAYOUT["text"]["introSize"]) * LAYOUT["text"]["introLine"] + 92 > LAYOUT["text"]["introMaxBottom"]:
            n_lines = wrap_lines(meta["intro"], LAYOUT["text"]["introWidth"], LAYOUT["text"]["introSize"])
            many = LA.count(meta["intro"])
            keep = many
            while keep > 1 and wrap_lines(LA.first(meta["intro"], keep), LAYOUT["text"]["introWidth"], LAYOUT["text"]["introSize"]) > 4:
                keep -= 1
            R.err("meta/intro", "the intro takes %d lines; it must fit in four (you have %d words; about %d of them fit)" % (n_lines, many, keep),
                  "Cut about %d." % max(1, many - keep))
        if whole is not R:
            whole.warnings += R.errors
        R = whole
        for k, n in (("opening", 14), ("offCaption", 16), ("drawingLabel", 40)):
            if k in meta:
                check_text(R, "meta/" + k, meta[k], n, name=k)
        if "language" in meta and not LA.CODE.match(str(meta["language"])):
            R.err("meta/language", "language should be a code like en or de", "Write a two-letter language code.")
        LA.check_words(R, meta, text_width)
        LA.check(whole if SR.held(meta.get("title")) else R, d)
    if "view" in d and check_keys(R, "view", d["view"], {"center", "distance", "offset"}, set()):
        if "offset" in d["view"]:
            numlist(R, "view/offset", d["view"]["offset"], 2, -200, 200)
        if "center" in d["view"]:
            num(R, "view/center", d["view"]["center"])
        if "distance" in d["view"]:
            num(R, "view/distance", d["view"]["distance"], 1)
    walls = d.get("walls") or {}
    if not isinstance(walls, dict):
        R.err("walls", "should be an object of named tables", "Write \"walls\": {\"name\": [[s, r], ...]}.")
        C.walls = {}
    else:
        good = {}
        for k, v in walls.items():
            if table(R, "walls/" + k, v, "wall"):
                if any(p[1] < 0 for p in v):
                    R.err("walls/" + k, "a wall has a negative radius", "Radii are 0 or more.")
                good[k] = v
        C.walls = SafeDict(good)
    cut = d.get("cut") or {}
    if check_keys(R, "cut", cut, {"layers", "boxes"}, set()) and "layers" in cut:
        for k, v in (cut["layers"] or {}).items():
            if numlist(R, "cut/layers/" + k, v, 2, -180, 180) and v[0] > v[1]:
                R.err("cut/layers/" + k, "a cut wedge runs from the smaller angle to the larger", "Write [from, to] with from <= to (degrees, -90 is up, 0 faces the reader).")
    for k, v in (d.get("materials") or {}).items():
        mp = "materials/" + k
        if check_keys(R, mp, v, {"role", "seams", "ribs", "rivets", "becomes", "by"}, {"role"}):
            if v.get("role") not in ROLES:
                R.err(mp + "/role", "unknown role %r" % v.get("role"), "Use one of: %s." % ", ".join(ROLES))
            if "becomes" in v or "by" in v:
                turning_colour(R, C, mp, v)
            if "seams" in v:
                numlist(R, mp + "/seams", v["seams"])
                if isinstance(v["seams"], list) and len(v["seams"]) > 4:
                    R.err(mp + "/seams", "at most four seams", "Keep the four that matter.")
            if "ribs" in v:
                numlist(R, mp + "/ribs", v["ribs"], 4)
            if "rivets" in v:
                numlist(R, mp + "/rivets", v["rivets"], 4)
    # motion
    mo = d["motion"]
    if check_keys(R, "motion", mo, {"drive", "quantities", "running", "glow", "gauges", "hand", "events", "play", "position"}, {"drive", "quantities", "running"}):
        dr = mo.get("drive") or {}
        if check_keys(R, "motion/drive", dr, {"name", "idle", "start", "off", "labels", "kind"}, {"name", "idle", "start"}):
            if dr.get("kind", "lever") not in ("lever", "switch"):
                R.err("motion/drive/kind", "the control is a \"lever\" (the default) or a \"switch\" (off and on only)", "A kettle or a lamp has a switch; a fan or a blender a lever.")
            check_text(R, "motion/drive/name", dr.get("name"), 3, name="control name")
            num(R, "motion/drive/idle", dr.get("idle"), 0.02, 0.6)
            num(R, "motion/drive/start", dr.get("start"), 0.05, 1)
            if is_num(dr.get("idle")) and is_num(dr.get("start")) and dr["start"] <= dr["idle"]:
                R.err("motion/drive/start", "the starting setting must be above idle", "Pick a working setting above idle.")
            if dr.get("kind", "lever") == "lever" and is_num(dr.get("idle")) and 0.02 <= dr["idle"] < 0.1 and not still:
                R.warn("motion/drive/idle", "at %g the words for off and idle beside the lever lie on one another" % dr["idle"], "Write 0.15 or so; or make it a \"switch\", which has two positions.")
            nl = (2, 3) if dr.get("kind") == "switch" else (3,)
            lb = dr.get("labels")
            if "labels" in dr and not (isinstance(lb, list) and len(lb) in nl and all(isinstance(x, str) and 0 < len(x) <= 8 for x in lb)):
                R.err("motion/drive/labels", "the control's labels are %s single words of up to 8 letters, for %s" % ("two" if nl == (2, 3) else "three", "off and on" if nl == (2, 3) else "off, idle and full"),
                      "For example [\"Off\", \"On\"]." if nl == (2, 3) else "For example [\"Off\", \"Idle\", \"Full\"].")
            elif isinstance(lb, list) and not LA.english() and mo.get("gauges") and any(text_width(x, 12) > 48 for x in lb):
                bad = max(lb, key=lambda x: text_width(x, 12))
                R.err("motion/drive/labels", "'%s' is %d px wide, and between the control and its gauges there is room for 48" % (bad, math.ceil(text_width(bad, 12))), "A shorter word.")
            elif isinstance(lb, list) and any(isinstance(x, str) and " " in x.strip() for x in lb):
                bad = next(x for x in lb if " " in x.strip())
                R.err("motion/drive/labels", "each control label is a single word; '%s' has %d" % (bad, len(bad.split())), "Write one word, for example \"%s\"." % bad.split()[0])
        qs = mo.get("quantities") or {}
        seen = set() if still else {"drive"}
        for k, q in qs.items():
            qp = "motion/quantities/" + k
            if not isinstance(q, dict) or q.get("type") not in QTYPES:
                R.err(qp + "/type", "unknown quantity type", "Use one of: %s." % ", ".join(QTYPES))
                continue
            t = q["type"]
            keys = {"latch": ({"type", "of"}, {"of"}), "table": ({"type", "of", "points"}, {"of", "points"}), "lag": ({"type", "target", "up", "down", "off", "coast", "snap"}, {"target", "up", "down"}),
                    "sum": ({"type", "terms"}, {"terms"}), "pow": ({"type", "of", "exp", "scale"}, {"of", "exp"}), "abs": ({"type", "of", "scale"}, {"of"}),
                    "pos": ({"type", "of", "scale"}, {"of"}), "mul": ({"type", "of"}, {"of"}), "state": ({"type", "start"}, set()), "clock": ({"type", "seconds", "by", "start"}, {"seconds"}), "cycle": ({"type", "points"}, {"points"}), "port": ({"type", "valve", "side", "shows"}, {"valve", "side", "shows"})}[t]
            if t == "cycle":
                if "cycle" not in d:
                    R.err(qp + "/type", "a cycle quantity follows a crank, and this machine has none", "Use a table over the drive, or add axes, links and a cycle.")
                pt = q.get("points")
                if table(R, qp + "/points", pt, "cycle") and not (pt[0][0] >= 0 and pt[-1][0] <= 720):
                    R.err(qp + "/points", "crank angles run from 0 to 720 degrees (two turns)", "0: the top, as the cycle starts.")
            if t == "port":
                ST.quantity(R, qp, q, d.get("links"))
            if t == "state" and "start" in q:
                num(R, qp + "/start", q["start"], -10, 10)
            if t == "clock":
                w = q.get("seconds")
                if not (is_num(w) and 0.2 <= w <= 30 or isinstance(w, list) and len(w) == 2 and all(is_num(x) and 0.2 <= x <= 30 for x in w) and "by" in q):
                    R.err(qp + "/seconds", "a clock goes round from 0 to 1 in so many seconds (0.2 to 30), or in [at 0, at 1] seconds by a quantity", "A heart: \"seconds\": [1.5, 0.6], \"by\": \"effort\".")
                if "start" in q:
                    num(R, qp + "/start", q["start"], 0, 1)
            check_keys(R, qp, q, keys[0], keys[1] | {"type"})
            refs = []
            if t in ("table", "pow", "abs", "pos"):
                refs = [q.get("of")]
            elif t == "lag":
                refs = [q.get("target")]
                for kk in ("up", "down", "off", "coast"):
                    if kk in q:
                        num(R, qp + "/" + kk, q[kk], 0.01, 30)
            elif t == "sum":
                if not isinstance(q.get("terms"), list) or not q["terms"]:
                    R.err(qp + "/terms", "a sum lists [quantity, weight] terms", "Write terms: [[\"a\", 0.4], [\"b\", 0.6]].")
                else:
                    refs = [x[0] for x in q["terms"] if isinstance(x, list) and len(x) == 2]
            elif t == "mul":
                refs = q.get("of") if isinstance(q.get("of"), list) else []
            elif t == "clock" and "by" in q:
                refs = [q["by"]]
            if t == "table":
                table(R, qp + "/points", q.get("points"), "table")
            for r_ in refs:
                if t == "lag" and isinstance(r_, str) and r_ in qs:
                    continue
                if still and r_ == "drive" and k != ALWAYS:
                    R.err(qp, "it reads the control (drive), and this page has none", "Read \"always\" (1 all the time) or an earlier quantity, or give the page a control: \"drive\": {\"name\": \"Light\", \"idle\": 0.2, \"start\": 0.6}.")
                    continue
                if not isinstance(r_, str) or r_ not in seen and k != ALWAYS:
                    R.err(qp, "refers to '%s' before it is defined" % r_, "List quantities in order, each after the ones it reads (drive comes first); a lag may follow a later target.")
            seen.add(k)
        if mo.get("running") not in C.quantities:
            R.err("motion/running", "unknown quantity %r" % mo.get("running"), "Name the quantity that says how fast the machine runs (0..1).")
        ev = mo.get("events")
        if ev is not None:
            states = {k for k, q in qs.items() if isinstance(q, dict) and q.get("type") in ("state", "latch")}
            if not isinstance(ev, list) or len(ev) > 8:
                R.err("motion/events", "events is a list of at most 8", "Each is {\"when\": quantity, \"above\" or \"below\": value, \"set\": {...}}.")
            else:
                for j, e in enumerate(ev):
                    ep = "motion/events/%d" % j
                    if not check_keys(R, ep, e, {"when", "above", "below", "set"}, {"when", "set"}):
                        continue
                    if e.get("when") not in C.quantities and e.get("when") != "drive":
                        R.err(ep + "/when", "unknown quantity %r" % e.get("when"), "Name the quantity to watch (or drive).")
                    if ("above" in e) == ("below" in e):
                        R.err(ep, "an event has either above or below", "Write \"above\": 0.9 (fires when it rises past 0.9) or \"below\": 0.2.")
                    else:
                        num(R, ep + ("/above" if "above" in e else "/below"), e.get("above", e.get("below")), -10, 10)
                    st_ = e.get("set")
                    if not isinstance(st_, dict) or not st_:
                        R.err(ep + "/set", "set names what changes: the drive or a state quantity", "For example \"set\": {\"drive\": 0, \"snapped\": 1}.")
                    else:
                        for k_, v_ in st_.items():
                            if k_ == "drive" and still:
                                R.err(ep + "/set/drive", "this page has no control to set", "Set a state, or give the page a \"drive\".")
                            elif k_ == "drive":
                                num(R, ep + "/set/drive", v_, 0, 1)
                            elif k_ in states:
                                num(R, ep + "/set/" + k_, v_, -10, 10)
                            else:
                                R.err(ep + "/set/" + str(k_), "an event sets the drive or a quantity of type state or latch, not %r" % k_,
                                      "Add \"%s\": {\"type\": \"state\"} to quantities, or set the drive." % k_)
        if "glow" in mo and check_keys(R, "motion/glow", mo["glow"], {"by", "s", "r"}, {"by", "s", "r"}):
            if mo["glow"].get("by") not in C.quantities:
                R.err("motion/glow/by", "unknown quantity", "Name the quantity that makes hot metal glow.")
            gs = numlist(R, "motion/glow/s", mo["glow"].get("s"), 4)
            numlist(R, "motion/glow/r", mo["glow"].get("r"), 2, 0)
            g4 = mo["glow"].get("s")
            if isinstance(g4, list) and len(g4) == 4 and all(is_num(x) for x in g4) and not (g4[0] <= g4[1] <= g4[2] <= g4[3]):
                R.err("motion/glow/s", "glow.s is [rise from, full at, full until, gone at] and must not go backwards", "Write the four s values in rising order.")
        g = mo.get("gauges") or []
        if not isinstance(g, list) or len(g) > 2:
            R.err("motion/gauges", "at most two gauges", "Keep the two readings that matter most.")
        else:
            for i, x in enumerate(g):
                if check_keys(R, "motion/gauges/%d" % i, {k: v for k, v in x.items() if k not in ("most", "line")} if isinstance(x, dict) else x, {"name", "of", "words", "unit", "from", "to"}, {"name", "of"}):
                    if "space" not in d and set(x) & {"words", "unit", "from", "to"}:
                        R.err("motion/gauges/%d" % i, "`words`, `unit`, `from` and `to` belong to a file whose places are x, y and z", "Leave them out: here a gauge shows a quantity as a percentage.")
                    if isinstance(mo.get("drive"), dict) and LA.lower(str(x.get("name")).strip()) == LA.lower(str(mo["drive"].get("name", "")).strip()):
                        R.warn("motion/gauges/%d/name" % i, "the control and the gauge beside it are both called '%s'" % x.get("name"), "Call the gauge by what it shows ('Fan speed', 'Air flow', 'Turning'), and the control by what the hand moves ('Switch', 'Speed').")
                    check_text(R, "motion/gauges/%d/name" % i, x.get("name"), 3, name="gauge name")
                    if x.get("of") not in C.quantities:
                        R.err("motion/gauges/%d/of" % i, "unknown quantity %r" % x.get("of"), "Name a quantity (0..1, shown as a percentage)%s." % (", or a part with a `when` of its own" if "space" in d else ""))
                    elif "words" not in x and "most" not in x and set(x) & {"from", "to", "unit"}:
                        R.err("motion/gauges/%d" % i, "`from`, `to` and `unit` are for a gauge of a part, and '%s' is a quantity" % x["of"], "Leave them out: a quantity is shown as a percentage.")
            gauge_room(R, mo)
        if isinstance(mo.get("position"), dict):
            beside_slider(R, mo)
    for k, sp in (d.get("spools") or {}).items():
        if isinstance(sp, dict) and "axis" in sp and "speed" not in sp:     # timed by a link: it has no speed of its own
            check_keys(R, "spools/" + k, sp, {"axis"}, {"axis"})
            continue
        if check_keys(R, "spools/" + k, sp, {"speed", "max", "dir", "axis"}, {"speed", "max", "dir"}):
            if sp.get("speed") not in C.quantities:
                R.err("spools/%s/speed" % k, "unknown quantity %r" % sp.get("speed"), "Name the quantity this group turns with.")
            num(R, "spools/%s/max" % k, sp.get("max"), 0.01, 5)
            if sp.get("dir") not in (1, -1):
                R.err("spools/%s/dir" % k, "dir should be 1 or -1", "Pick the turning direction.")
    # parts and shapes
    parts = d.get("parts") or []
    ext = []
    if not isinstance(parts, list) or not (1 <= len(parts) - len(getattr(R, "home", ())) <= (32 if "space" in d else 16)):
        R.err("parts", "should list 1 to %d parts" % (32 if "space" in d else 16), "Group the shapes into the parts a reader would name.")
        parts = parts if isinstance(parts, list) else []
    for i, p in enumerate(parts):
        pp = "parts/%d" % i
        if not check_keys(R, pp, p, {"id", "name", "shapes", "air", "detail", "move", "rides", "fade", "shift"}, {"id", "name", "shapes"}):
            continue
        for k_ in ("fade", "shift"):
            if k_ in p and "space" not in d:
                R.err(pp + "/" + k_, "%s belongs to a part of a file whose places are x, y and z" % k_, "Leave it out here.")
        if "rides" in p:
            R.err(pp + "/rides", "a part rides on another in a file whose places are x, y and z", "Write \"space\": \"xyz\"; or in a machine with a crank let a shape ride a link.")
        mv_ = p.get("move")
        if mv_ is not None and "each" in mv_:        # (free.ways has made it)
            if mv_["by"] not in C.quantities and mv_["by"] != "drive":
                R.err(pp + "/move/by", "unknown quantity %r" % mv_["by"], "Name a quantity that goes from 0 to 1, or leave `by` out and write \"motion\": {\"play\": {\"seconds\": 6}}: a clock.")
        elif mv_ is not None and check_keys(R, pp + "/move", mv_, {"by", "turn", "line", "way"} if "space" in d else {"by", "turn", "axis", "pivot", "shift"}, {"by"}):
            if mv_.get("by") not in C.quantities and mv_.get("by") != "drive":
                R.err(pp + "/move/by", "unknown quantity %r" % mv_.get("by"), "Name the quantity that moves it: 0 one position, 1 the other (a state set by an event, or drive).")
            if "turn" not in mv_ and "shift" not in mv_ and "way" not in mv_ and "space" not in d:
                R.err(pp + "/move", "a move turns the part (turn, degrees) or shifts it (shift, [out, along]) or both", "For a switch that flips: \"turn\": -25, \"pivot\": [r, s, phi].")
            if "turn" in mv_:
                num(R, pp + "/move/turn", mv_["turn"], *((-3600, 3600) if "space" in d else (-180, 180)))
                if mv_.get("axis", "round") not in ("round", "axial", "radial"):
                    R.err(pp + "/move/axis", "axis is round (tips along the axis), axial (turns round the main axis) or radial (spins about its own outward line)", "A rocker switch tips: round.")
            if "shift" in mv_:
                numlist(R, pp + "/move/shift", mv_["shift"], 2)
            if "pivot" in mv_:
                point3(R, C, pp + "/move/pivot", mv_["pivot"])
            for j, x in enumerate(p.get("shapes") or []):
                if isinstance(x, dict) and not ("space" in d and x.get("type") in JT.RIDE) and (x.get("type") not in MOVE_SHAPES and not (x.get("type") == "revolve" and x.get("whole"))):
                    R.err(pp + "/shapes/%d" % j, "a part that moves is made of small pieces; a %s cannot move" % x.get("type"),
                          "A joint, whose bones turn on one another, is a file placed by x, y and z: py scripts/start.py joint subject.json; there bodies and limbs move, and ligaments follow." if x.get("type") in JT.RIDE else "Move a box, cylinder, knob, plate or whole revolve; put turned shells and contents in another part.")
                    break
        if p.get("detail", "auto") not in ("auto", "off"):
            R.err(pp + "/detail", "detail is \"auto\" (the default) or \"off\"", "Use off to keep this part plain.")
        if not isinstance(p.get("id"), str) or not re.match(r"^[a-z][a-z0-9-]*$", p["id"]):
            R.err(pp + "/id", "an id should be lower case letters, digits or -", "For example \"compressor\".")
        elif p["id"] in C.parts:
            R.err(pp + "/id", "duplicate part id '%s'" % p["id"], "Give every part its own id.")
        C.parts[p.get("id")] = p
        check_text(R, pp + "/name", p.get("name"), 3, name="part name")
        sh = p.get("shapes")
        if not isinstance(sh, list) or not sh:
            R.err(pp + "/shapes", "a part needs at least one shape", "Describe it with the primitives in reference/spec.md.")
            continue
        if len(sh) > 160:
            R.err(pp + "/shapes", "more than 160 shapes in one part", "Merge repeated pieces into arrays.")
        for j, s in enumerate(sh):
            check_shape(R, C, pp + "/shapes/%d" % j, s, p.get("id"), ext)
        if "air" in p:
            a = p["air"]
            if check_keys(R, pp + "/air", a, {"inner", "outer", "from", "to", "step", "inset", "through"}, {"inner", "outer", "from", "to"}):
                for k in ("inner", "outer"):
                    if a.get(k) not in C.walls:
                        R.err(pp + "/air/" + k, "unknown wall %r" % a.get(k), "Name the walls of the passage.")
    MX.check_axes(R, C, d, num, check_keys, is_num)
    ext_t = (min(e[0] for e in ext), max(e[0] for e in ext), max(e[1] for e in ext)) if ext else (0, 10, 3)
    boxy, bare = False, [r for r in C.rows if r[4].get("open") is True and r[4].get("spool")]
    if not R.errors:
        OL.ORIENT["face"] = BL.face(R, d, C.rows, ext_t)
        OL.ORIENT["close"] = bool(OL.ORIENT["face"] or d.get("starter"))     # files older than both keep the lines they were laid out with
    if bare:
        ext_t = BL.size(R, bare, ext_t)
        if not ext_t:
            return R, None
    if not R.errors and "axes" not in d and not bare:        # a machine of boxes: nothing in it is turned, or only a small thing (a knob, a spindle)
        for fine in (2.0, 0.5):         # (a coarse look first: most machines have a turned body)
            q = OL.sample_parts(d, fine, 24)
            all_t = (min(p[1] for p in q), max(p[1] for p in q), max(math.hypot(p[0], p[2]) for p in q)) if q else ext_t
            if ext and "space" not in d and not (6 * ext_t[2] < all_t[2] <= 250 or 6 * (ext_t[1] - ext_t[0]) < all_t[1] - all_t[0] <= 500):
                break
        else:
            ext_t, boxy = all_t, True
    if ext_t[1] - ext_t[0] > 500 or ext_t[2] > 250:
        R.err("parts", "the machine reaches from s = %.0f to %.0f and out to r = %.0f: too large to draw" % (ext_t[0], ext_t[1], ext_t[2]),
              "Keep it within about 10 to 40 units long (spec: Frame and units); look for one number typed far too large.")
        return R, None
    if (ext_t[1] - ext_t[0]) > 60 * max(ext_t[2], 1e-6) or ext_t[2] > 60 * max(ext_t[1] - ext_t[0], 1e-6):
        R.err("parts", "the machine is %.0f long and %.1f across: too thin or too flat to draw" % (ext_t[1] - ext_t[0], 2 * ext_t[2]),
              "Check for a point far away from the rest, or a radius typed far too small or large.")
        return R, None
    # blade rows must stay inside their walls, or say that they turn in the open; parts must not be wildly out of scale
    big = 2 * max(ext_t[1] - ext_t[0], 2 * ext_t[2])
    for i, p in enumerate(parts):
        for j, sh in enumerate(p.get("shapes") or [] if isinstance(p, dict) and isinstance(p.get("shapes"), list) else []):
            if isinstance(sh, dict) and sh.get("type") in ("cylinder", "cone", "knob", "spout") and is_num(sh.get("length")) and sh["length"] > big:
                R.err("parts/%d/shapes/%d/length" % (i, j), "this %s is %g long, more than twice the whole machine (%.3g)" % (sh["type"], sh["length"], big / 2), "Check for a length typed far too large.")
    for path, ats, hub, tip, sh in C.rows:
        for a in ats:
            if tip(a) > ext_t[2] * 1.02 + 1e-9:
                R.err(path, "the row at s = %g reaches r = %.3g, but no casing or other turned shape is wider than %.3g" % (a, tip(a), ext_t[2]),
                      "Blades that turn in the open (a desk fan, a propeller, a wind turbine): write \"open\": true on the row. Blades in a casing: their tip must stay inside it.")
    for i, p in enumerate(parts):
        if isinstance(p, dict) and "air" in p and isinstance(p["air"], dict):
            a = p["air"]
            if all(x in C.walls for x in (a.get("inner"), a.get("outer"))) and is_num(a.get("from")) and is_num(a.get("to")):
                s = a["from"]
                while s <= a["to"]:
                    if interp(C.walls[a["outer"]], s) <= interp(C.walls[a["inner"]], s):
                        R.err("parts/%d/air" % i, "the passage's outer wall is not outside its inner wall at s = %g" % s, "Swap inner and outer, or narrow from..to.")
                        break
                    s += 0.5
    for n, uses in C.names.items():
        if len(uses) > 1 and len({u[0] for u in uses}) > 1:
            R.err("parts", "the shape name '%s' is used for different kinds of shape" % n, "Give each named shape its own name (rows of one kind may share one).")
    # flows
    for i, f in enumerate(d.get("flows") or []):
        fp = "flows/%d" % i
        if isinstance(f, dict) and "path" in f:   # a flow along a line: current in a wire, water in a pipe
            if check_keys(R, fp, f, {"id", "kind", "rate", "path", "count", "speed", "parts", "spread", "sharp"}, {"id", "kind", "rate", "path"}):
                if f.get("kind") not in FLOW_KINDS:
                    R.err(fp + "/kind", "unknown flow kind %r" % f.get("kind"), "Use one of: %s." % ", ".join(FLOW_KINDS))
                if f.get("rate") not in C.quantities:
                    R.err(fp + "/rate", "unknown quantity %r" % f.get("rate"), "Name the quantity that sets how fast it flows.")
                if not isinstance(f.get("path"), list) or len(f["path"]) < 2:
                    R.err(fp + "/path", "a line flow needs at least two points", "List [r, s, phi] points along the wire or pipe.")
                else:
                    for j, q in enumerate(f["path"]):
                        point3(R, C, fp + "/path/%d" % j, q)
                if "sharp" in f and f["sharp"] is not True:
                    R.err(fp + "/sharp", "sharp is true", "Rays then break at the corners of their path, as at a mirror.")
                if "count" in f:
                    num(R, fp + "/count", f["count"], 4, 400, True)
                if "spread" in f:
                    num(R, fp + "/spread", f["spread"], 0, 0.5 * max(ext_t[2], 1e-3))
                if "speed" in f and is_num(f["speed"]):
                    num(R, fp + "/speed", f["speed"], 0.05, 10)
                elif "speed" in f:   # a table over the length along the line, as older files wrote it
                    if table(R, fp + "/speed", f["speed"], "speed") and any(q[1] <= 0 for q in f["speed"]):
                        R.err(fp + "/speed", "a speed must be above 0", "Use a number such as 1 (or a table of positive values).")
                for j, c in enumerate(listof(R, fp + "/parts", f.get("parts"))):
                    if check_keys(R, fp + "/parts/%d" % j, c, {"part", "from", "to"}, {"part"}) and c.get("part") not in C.parts:
                        R.err(fp + "/parts/%d/part" % j, "unknown part %r" % c.get("part"), "Name a part id.")
            continue
        if not check_keys(R, fp, f, {"id", "kind", "rate", "from", "to", "count", "entry", "speed", "inner", "outer", "heat", "parts"}, {"id", "kind", "rate", "from", "to", "inner", "outer"}):
            continue
        if not (num(R, fp + "/from", f.get("from")) & num(R, fp + "/to", f.get("to"))):
            continue
        if f["from"] == f["to"]:
            R.err(fp + "/to", "the flow begins and ends at the same s", "Give the s where it comes in and the s where it leaves.")
            continue
        if f["from"] > f["to"]:         # it runs the other way (air pushed down by a fan that hangs)
            f["from"], f["to"], f["back"] = f["to"], f["from"], True
        if f.get("kind") not in FLOW_KINDS:
            R.err(fp + "/kind", "unknown flow kind %r" % f.get("kind"), "Use one of: %s." % ", ".join(FLOW_KINDS))
        if f.get("rate") not in C.quantities:
            R.err(fp + "/rate", "unknown quantity %r" % f.get("rate"), "Name the quantity that sets how fast it flows.")
        if table(R, fp + "/inner", f.get("inner"), "inner radius") and table(R, fp + "/outer", f.get("outer"), "outer radius"):
            ss = sorted({q[0] for q in f["inner"] + f["outer"]})
            bad = [x for x in ss if interp(f["inner"], x) > interp(f["outer"], x) + 1e-6]
            if bad:
                R.err(fp + "/inner", "at s = %g the inner radius is above the outer one" % bad[0], "The streaks ride between inner and outer; keep inner below outer.")
            elif max(q[1] for q in f["outer"]) > 3 * ext_t[2]:
                R.err(fp + "/outer", "the flow reaches r = %g, far outside the machine (r up to %g)" % (max(q[1] for q in f["outer"]), ext_t[2]),
                      "Keep flows within about twice the machine's radius.")
        if "speed" in f and not is_num(f["speed"]):
            if table(R, fp + "/speed", f["speed"], "speed") and min(q[1] for q in f["speed"]) <= 0:
                R.err(fp + "/speed", "a flow cannot run at speed %g" % min(q[1] for q in f["speed"]), "Keep every speed above 0. For the other way round, begin at the higher s: \"from\" where it comes in, \"to\" where it leaves.")
        elif "speed" in f:
            num(R, fp + "/speed", f["speed"], 0.05, 10)
        if "count" in f:
            num(R, fp + "/count", f["count"], 16, 400, True)
        if "heat" in f and check_keys(R, fp + "/heat", f["heat"], {"by", "along"}, {"by", "along"}):
            if f["heat"].get("by") not in C.quantities:
                R.err(fp + "/heat/by", "unknown quantity", "Name the quantity that heats the flow.")
            table(R, fp + "/heat/along", f["heat"].get("along"), "heat")
        for j, c in enumerate(listof(R, fp + "/parts", f.get("parts"))):
            if check_keys(R, fp + "/parts/%d" % j, c, {"part", "from", "to"}, {"part"}) and c.get("part") not in C.parts:
                R.err(fp + "/parts/%d/part" % j, "unknown part %r" % c.get("part"), "Name a part id.")
    if still:
        mo["still"] = True
    elif not R.errors:
        idle_control(R, d)
    flow_ids = SafeSet(f.get("id") for f in d.get("flows") or [] if isinstance(f, dict) and isinstance(f.get("id"), str))
    for i, f in enumerate(d.get("flows") or []):
        if isinstance(f, dict) and not isinstance(f.get("id"), str):
            R.err("flows/%d/id" % i, "a flow id is a name in quotes", "Write \"id\": \"air\".")
    hand = mo.get("hand") if isinstance(mo, dict) else None
    if hand is not None and check_keys(R, "motion/hand", hand, {"spool", "parts", "plane", "max"}, {"spool", "parts", "plane", "max"}):
        if hand.get("spool") not in C.spools:
            R.err("motion/hand/spool", "unknown spool", "Name the spool the reader may turn by hand.")
        for j, x in enumerate(hand.get("parts") or []):
            if x not in C.parts:
                R.err("motion/hand/parts/%d" % j, "unknown part %r" % x, "Name the parts the reader grabs to turn it.")
        num(R, "motion/hand/max", hand.get("max"), 0.01, 1)
    check_names(R, C, d)
    if "systems" in d:
        SY.check(sys.modules[__name__], R, C, d)
    # labels
    labels = d.get("labels") or []
    if not isinstance(labels, list) or not (1 <= len(labels) <= LIMITS["labels"]):
        R.err("labels", "should list 1 to %d labels (the page has %d label slots)" % (LIMITS["labels"], LIMITS["labels"]), "Keep the labels for the parts the steps talk about.")
        labels = labels[:LIMITS["labels"]] if isinstance(labels, list) else []
    few_names(R, C, d, labels)
    seen_parts = set()
    for i, l in enumerate(labels):
        lp = "labels/%d" % i
        if not check_keys(R, lp, l, {"part", "text", "anchors", "slot"}, {"part", "text"}):
            continue
        if l.get("part") not in C.parts:
            R.err(lp + "/part", "unknown part %r" % l.get("part"), "Name a part id from parts.")
        elif l["part"] in seen_parts:
            R.err(lp + "/part", "a second label for '%s'" % l["part"], "One label per part.")
        seen_parts.add(l.get("part"))
        name = (C.parts.get(l.get("part")) or {}).get("name", "")
        if isinstance(l.get("text"), str):
            check_text(R, lp + "/text", name + LA.word("nameEnd") + l["text"], LIMITS["label"], name="label (name and text together)")
            if not LA.english():
                long_word(R, lp + "/text", name + LA.word("nameEnd") + l["text"], 142, LAYOUT["text"]["labelSize"])
            if name and LA.lower(l["text"].strip()).startswith(LA.lower(str(name))):
                R.err(lp + "/text", "the text repeats the part's name", "The page writes the name in front of the text; start with what it does.")
        if isinstance(l.get("slot"), str) and l["slot"] not in slots_of(d):
            R.err(lp + "/slot", "there is no place '%s' for a label on this page" % l["slot"],
                  "The places round a %s thing are %s. Best leave slot out: the build picks one." % ("standing" if OL.ORIENT["up"] else "lying", ", ".join(slots_of(d))))
        if "anchors" not in l:
            pass   # the build finds a visible point of the part
        elif not isinstance(l.get("anchors"), list) or not (1 <= len(l["anchors"]) <= 6):
            R.err(lp + "/anchors", "a label has 1 to 6 anchor points, or none", "Give points [r, s, phi] on its part, best first, or leave anchors out and the build picks a visible point.")
        else:
            for j, a in enumerate(l["anchors"]):
                point3(R, C, lp + "/anchors/%d" % j, a)
    # steps
    steps = d.get("steps") or []
    lo, hi = LIMITS["steps"]
    if not isinstance(steps, list) or not (lo <= len(steps) <= hi):
        R.err("steps", "should list %d to %d steps" % (lo, hi), "Tell how it works in %d to %d steps." % (lo, hi))
        steps = steps if isinstance(steps, list) else []
    names_known = set(C.names)
    for i, s in enumerate(steps):
        sp = "steps/%d" % i
        if not check_keys(R, sp, s, {"name", "caption", "zone", "camera", "pan", "cut", "flows", "marks", "mark", "lens", "thumb", "hold", "crank", "moment", "sweep", "play"}, {"name", "caption", "zone"}):
            continue
        if "crank" in s:
            if "cycle" not in d:
                R.err(sp + "/crank", "this machine has no crank to follow", "Add axes, links and a cycle, or remove crank.")
            elif numlist(R, sp + "/crank", s["crank"], 2, 0, 720) and not 20 <= s["crank"][1] - s["crank"][0] <= 360:
                R.err(sp + "/crank", "a step follows the crank through one stretch of its turn, 20 to 360 degrees long", "Write [from, to], for example [0, 180] for the first stroke.")
            elif "moment" in s and num(R, sp + "/moment", s["moment"], 0, 720) and isinstance(s["crank"], list) and len(s["crank"]) == 2 and not s["crank"][0] <= s["moment"] <= s["crank"][1]:
                R.err(sp + "/moment", "the moment %g lies outside the step's stretch %r" % (s["moment"], s["crank"]), "Pick an angle inside it: the one that shows the step best.")
        elif "moment" in s:
            R.err(sp + "/moment", "a moment belongs to a stretch of the crank's turn", "Write \"crank\": [from, to] too.")
        check_text(R, sp + "/name", s.get("name"), LIMITS["stepName"], name="step name")
        check_text(R, sp + "/caption", s.get("caption"), 20, sentences=1, name="caption")
        if len(steps) > 5 and SC.is_wide(((d.get("boxes") if isinstance(d.get("boxes"), list) else None) or [0])[-1]) and text_width("%d  %s" % (i + 1, s.get("name")), 12) > 66:
            R.err(sp + "/name", "beside a strip or a row six steps stand close, and this name is too wide for its thumbnail", "Use one short word.")
        if isinstance(s.get("caption"), str) and text_width(s["caption"], 15) > 600:
            over, w = text_width(s["caption"], 15) - 600, s["caption"].split()
            n = next((k for k in range(1, len(w)) if text_width(" ".join(w[k:]), 15) <= 600), len(w))
            R.err(sp + "/caption", "the caption is one line, and it is %d px wider than the 600 there are" % math.ceil(over),
                  "Cut about %d letters (it has %d), some %s; a few long words fill the line as many short ones do." % (math.ceil(over / (text_width(s["caption"], 15) / len(s["caption"]))), len(s["caption"]), "one word" if n == 1 else "%d words" % n))
        if not isinstance(s.get("zone"), list) or not s["zone"]:
            R.err(sp + "/zone", "a step names the parts it is about", "List one or two part ids.")
        else:
            for j, z in enumerate(s["zone"]):
                if z not in C.parts:
                    R.err(sp + "/zone/%d" % j, "unknown part '%s'" % z, "Name a part id from parts.")
            if d.get("outsideStep") == "white" and C.parts and not [p for p in C.parts if p not in s["zone"]]:
                R.warn(sp + "/zone", "the step names every part, so nothing is left to turn white", "Name only the one or two parts the step is about.")
        if "camera" in s:
            if numlist(R, sp + "/camera", s["camera"], 2):
                a0, a1 = OL.base_now()[2:4] if OL.ORIENT["seen"] else (-22, 12) if OL.ORIENT["face"] == "end" else (-12, 22)
                if not (a0 <= s["camera"][0] <= a1 and -5 <= s["camera"][1] <= 5):
                    R.err(sp + "/camera", "the camera nudge %r is outside the turning range [%d..%d, -5..5] degrees" % (s["camera"], a0, a1), "Keep the nudge small.")
        if "pan" in s:
            num(R, sp + "/pan", s["pan"], -(ext_t[1] - ext_t[0]) * 0.2, (ext_t[1] - ext_t[0]) * 0.2)
        for k, v in (s.get("cut") or {}).items():
            if k in ((d.get("cut") or {}).get("boxes") or {}):
                R.err(sp + "/cut/" + k, "what a box takes away stays the same in every step", "Leave it out; give a piece that hides this step's parts a box of its own.")
            elif k not in C.layers:
                R.err(sp + "/cut/" + k, "unknown cut layer '%s'" % k, "Use a layer from cut.layers.")
            elif numlist(R, sp + "/cut/" + k, v, 2, -180, 180) and v[0] > v[1]:
                R.err(sp + "/cut/" + k, "a cut wedge runs from the smaller angle to the larger", "Write [from, to].")
        for j, f in enumerate(s.get("flows") or []):
            if check_keys(R, sp + "/flows/%d" % j, f, {"flow", "from", "to"}, {"flow"}):
                if f.get("flow") not in flow_ids:
                    R.err(sp + "/flows/%d/flow" % j, "unknown flow %r" % f.get("flow"), "Name a flow id from flows.")
                for k in ("from", "to"):
                    if k in f:
                        num(R, sp + "/flows/%d/%s" % (j, k), f[k])
        for j, m in enumerate(s.get("marks") or []):
            mp = sp + "/marks/%d" % j
            if not isinstance(m, dict) or m.get("type") not in ("turn", "push"):
                R.err(mp + "/type", "a mark is a turn or a push", "See 'steps' in reference/spec.md.")
            elif m["type"] == "turn":
                check_keys(R, mp, m, {"type", "r", "s", "from", "to", "by", "about"}, {"type", "r", "s", "from", "to"})
                if "about" in m and (not isinstance(m["about"], str) or m["about"] not in (d.get("axes") or {})):
                    R.err(mp + "/about", "unknown axis %r" % (m["about"],), "Name one of axes, or leave it out for the main axis.")
                if num(R, mp + "/s", m.get("s")) & num(R, mp + "/from", m.get("from")) & num(R, mp + "/to", m.get("to")):
                    radius_spec(R, C, mp + "/r", m.get("r"))
            else:
                check_keys(R, mp, m, {"type", "from", "to", "by"}, {"type", "from", "to"})
                point3(R, C, mp + "/from", m.get("from")); point3(R, C, mp + "/to", m.get("to"))
            if "by" in m and m["by"] not in C.quantities:
                R.err(mp + "/by", "unknown quantity %r" % (m["by"],), "Name the quantity that shows the mark (0 hidden, 1 shown): a cycle quantity shows it in its own stroke only.")
        if "mark" in s and s["mark"] not in MARKS:
            R.err(sp + "/mark", "unknown thumbnail mark %r" % s["mark"], "Use one of: %s." % ", ".join(MARKS))
        if "thumb" in s:
            check_picture(R, sp + "/thumb", s["thumb"], (140, 80))
        sw = s.get("sweep")
        if sw is not None and check_keys(R, sp + "/sweep", sw, {"of", "from", "to", "seconds"}, {"of", "from", "to"}):
            if sw.get("of") not in C.quantities:
                R.err(sp + "/sweep/of", "unknown quantity %r" % (sw.get("of"),), "A quantity from motion.quantities: a level that rises, a depth.")
            elif sw["of"] in (s.get("hold") or {}) if isinstance(s.get("hold"), dict) else False:
                R.err(sp + "/sweep/of", "this step holds %s still and sweeps it" % sw["of"], "Do one of them.")
            num(R, sp + "/sweep/from", sw.get("from"), -10, 10)
            num(R, sp + "/sweep/to", sw.get("to"), -10, 10)
            if "seconds" in sw:
                num(R, sp + "/sweep/seconds", sw["seconds"], 1, 12)
        hd = s.get("hold")
        if hd is not None:
            if not isinstance(hd, dict) or not hd:
                R.err(sp + "/hold", "hold names quantities and the values this step shows them at", "For example \"hold\": {\"heat\": 1} shows the element glowing in this step.")
            else:
                for k_, v_ in hd.items():
                    if k_ == "drive" and still:
                        R.err(sp + "/hold/drive", "this page has no control to hold", "Hold a quantity, or give the page a \"drive\".")
                    elif k_ == "drive":
                        num(R, sp + "/hold/drive", v_, 0, 1)
                    elif k_ in C.quantities:
                        num(R, sp + "/hold/" + k_, v_, -10, 10)
                    else:
                        R.err(sp + "/hold/" + str(k_), "unknown quantity %r" % k_, "Hold the drive or a quantity from motion.quantities.")
        L = s.get("lens")
        if isinstance(L, dict) and not any(k in L for k in ("look", "eye", "same")):
            # only a caption (or nothing): the build looks at the step's own parts; checked as such below
            zone_ok = [x for x in (s.get("zone") or []) if isinstance(x, str) and x in C.parts]
            if not zone_ok:
                continue
            L = dict(L, look=zone_ok)
        if L is None:
            continue
        if L == "previous" or (isinstance(L, dict) and "same" in L):
            if isinstance(L, dict):
                if check_keys(R, sp + "/lens", L, {"same", "caption"}, {"same"}):
                    num(R, sp + "/lens/same", L.get("same"), 1, len(steps), True)
                    if "caption" in L:
                        check_text(R, sp + "/lens/caption", L["caption"], LIMITS["lensCaption"], name="lens caption")
            continue
        if isinstance(L, dict) and "look" in L:
            if check_keys(R, sp + "/lens", L, {"look", "hide", "recipe", "from", "section", "zoom", "caption", "marks", "spot"}, {"look"}):
                if isinstance(L.get("spot"), str):
                    if L["spot"] not in C.parts and L["spot"] not in shape_names_of(C):
                        R.err(sp + "/lens/spot", "no part or shape is called '%s'" % L["spot"], "Name the part or the shape on which the close-up's line should end, or give the point itself.")
                elif "spot" in L:
                    point3(R, C, sp + "/lens/spot", L["spot"])
                shape_names = shape_names_of(C)
                if not (isinstance(L["look"], list) and L["look"] and all(isinstance(x, str) and (x in C.parts or x in shape_names) for x in L["look"])):
                    R.err(sp + "/lens/look", "look lists the parts (or named shapes) the close-up is about", "Name parts from parts, or a shape by its name (give a small shape a name, like \"plug\", to look at it alone).")
                if not isinstance(L.get("recipe", "section"), str) or L.get("recipe", "section") not in RECIPES:
                    R.err(sp + "/lens/recipe", "recipe is one of %s" % ", ".join(RECIPES), "Or leave it out and say from, section and zoom.")
                if "hide" in L and not (isinstance(L["hide"], list) and all(isinstance(x, str) for x in L["hide"])):
                    R.err(sp + "/lens/hide", "hide lists part ids or shape names to leave out of the close-up", "Write a list of names.")
                if not isinstance(L.get("from", "side"), str) or L.get("from", "side") not in LOOK_FROM:
                    R.err(sp + "/lens/from", "from is one of %s" % ", ".join(LOOK_FROM), "Pick the side to look from.")
                if "zoom" in L:
                    num(R, sp + "/lens/zoom", L["zoom"], 0.3, 4)
                if "caption" in L:
                    check_text(R, sp + "/lens/caption", L.get("caption"), LIMITS["lensCaption"], name="lens caption")
                L = dict(L, caption=L.get("caption") or "x", show=[{"use": x} for x in L["look"] if isinstance(x, str)] or [{"use": "?"}], eye=[1, 0, 0], at=[0, 0, 0], fov=30, spot=[0, 0, 0])
                L.pop("look"); L.pop("from", None); L.pop("section", None); L.pop("zoom", None); L.pop("hide", None); L.pop("recipe", None)
            else:
                continue
        if L is not None and check_keys(R, sp + "/lens", L, {"eye", "at", "fov", "spot", "caption", "show", "marks", "line"}, {"eye", "at", "fov", "spot", "caption", "show"}):
            if L.get("line", "spot") != "spot":
                R.err(sp + "/lens/line", "line is \"spot\" or left out", "spot: the magnifier's line ends at the spot and nowhere else on the step's parts.")
            for k in ("eye", "at", "spot"):
                point3(R, C, sp + "/lens/" + k, L.get(k))
            num(R, sp + "/lens/fov", L.get("fov"), 5, 90)
            check_text(R, sp + "/lens/caption", L.get("caption"), LIMITS["lensCaption"], name="lens caption")
            if not isinstance(L.get("show"), list) or not L["show"]:
                R.err(sp + "/lens/show", "the lens shows at least one named shape", "List {use: shape name} items.")
            else:
                for j, it in enumerate(L["show"]):
                    ip = sp + "/lens/show/%d" % j
                    if check_keys(R, ip, it, {"use", "section", "clip", "at", "only"}, {"use"}) and it.get("use") not in names_known and it.get("use") not in C.parts:
                        R.err(ip + "/use", "no shape or part is named '%s'" % it.get("use"), "Use a part id, or give the shape a name in parts and use that name here.")
            for j, m in enumerate(L.get("marks") or []):
                mp = sp + "/lens/marks/%d" % j
                if not isinstance(m, dict) or m.get("type") not in ("flow", "turn"):
                    R.err(mp + "/type", "a lens mark is a flow or a turn", "See 'lens' in reference/spec.md.")
                    continue
                if m["type"] == "turn":
                    check_keys(R, mp, m, {"type", "r", "s", "from", "to", "spool"}, {"type", "r", "s", "from", "to", "spool"})
                    if num(R, mp + "/s", m.get("s")) & num(R, mp + "/from", m.get("from")) & num(R, mp + "/to", m.get("to")):
                        radius_spec(R, C, mp + "/r", m.get("r"))
                    if m.get("spool") not in C.spools:
                        R.err(mp + "/spool", "unknown spool", "Name the spool this arrow turns with.")
                else:
                    check_keys(R, mp, m, {"type", "kind", "points", "dots", "pack", "arrow", "rate", "delay", "grade"}, {"type", "kind", "points", "rate"})
                    if m.get("kind") not in ("cold", "hot", "liquid", "petrol", "move", "smoke", "powder", "steam", "blood-red", "blood-blue", "light"):
                        R.err(mp + "/kind", "a lens flow is cold, hot, liquid, petrol, steam, light, blood-red, blood-blue, smoke, powder or move", "Pick cold (blue), hot (orange), liquid (teal), petrol (pale yellow), steam (pale grey), light (yellow), blood-red, blood-blue, smoke (grey), powder (brown) or move (red, a part changing position).")
                    if m.get("rate") not in C.quantities:
                        R.err(mp + "/rate", "unknown quantity %r" % m.get("rate"), "Name the quantity that drives it.")
                    if not isinstance(m.get("points"), list) or len(m["points"]) < 2:
                        R.err(mp + "/points", "a flow needs at least two points", "List [r, s, phi] points along its path.")
                    else:
                        for q, pt in enumerate(m["points"]):
                            point3(R, C, mp + "/points/%d" % q, pt)
    if steps and not all(isinstance(s, dict) and (s.get("lens") is None or isinstance(s.get("lens"), (dict, str))) for s in steps):
        R.err("steps", "a step's lens is a close-up object, \"previous\", or left out", "Write {\"caption\": \"...\"} and the build chooses the view.")
    lens = d.get("lens") or {}
    for old in ("openCaption", "offCaption", "offView"):
        if old in lens:
            R.err("lens/" + old, "'%s' is replaced by lens.opening and lens.off" % old, "Write \"lens\": {\"opening\": {\"step\": 1, \"caption\": \"...\"}, \"off\": {\"step\": 1, \"caption\": \"...\"}}.")
    if isinstance(lens, dict) and "step" in lens:
        R.err("lens/step", "which step's close-up the page opens with is said one level down", "Write \"lens\": {\"opening\": {\"step\": %s}}." % json.dumps(lens["step"]))
        lens = {k: v for k, v in lens.items() if k != "step"}
    if check_keys(R, "lens", lens, {"opening", "off", "openCaption", "offCaption", "offView"}, set()):
        for k in ("opening", "off"):
            if k in lens and check_keys(R, "lens/" + k, lens[k], {"step", "caption"}, set()):
                if "step" in lens[k]:
                    num(R, "lens/%s/step" % k, lens[k]["step"], 1, max(1, len(steps)), True)
                if "caption" in lens[k]:
                    check_text(R, "lens/%s/caption" % k, lens[k]["caption"], LIMITS["lensCaption"], name="lens caption")
    # boxes
    checked, R = R, Report() if draft else R        # (in a draft what is wrong with them is only mentioned: stand_in)
    fit_pictures(d)
    boxes = d.get("boxes") or []
    long_, wide_ = ext_t[1] - ext_t[0], 2 * ext_t[2]
    side = [wide_, long_, wide_] if d.get("orientation") == "upright" else [long_, wide_, wide_]
    SC.SUBJECT.clear()
    SC.SUBJECT.update(parts=set(C.parts), moves={p["id"] for p in d["parts"] if isinstance(p, dict) and p.get("move") and "id" in p}, walls=set(d.get("walls") or {}),
                      layers=set((d.get("cut") or {}).get("layers") or {}), cycle=MX.cycle_of(d), size=[v / max(max(side), 1e-6) for v in side])
    away = d.get("facts") == "offline"
    if not isinstance(boxes, list) or len(boxes) != 2 and not (away and not boxes):
        R.err("boxes", "the page has %s: every page has two" % ("no side boxes" if not boxes else "one side box" if isinstance(boxes, list) and len(boxes) == 1 else "more than two side boxes"),
              "%s, each a neighbouring topic that teaches something, for example {\"title\": \"Water towers\", \"kind\": \"related object\", \"captions\": [\"Pumps fill it at night; by day the water's own weight feeds the taps.\"], "
              "\"bookPicture\": {\"items\": [{\"prop\": \"waterTower\"}]}, \"sources\": [{\"name\": \"Univ. of Houston, water towers\", \"url\": \"https://engines.egr.uh.edu/episode/2578\", \"quote\": \"Once the water's in the tower, gravity will do the rest\"}]} (the quote stands on that page, word for word). "
              "Good topics: another way to do the same job, the first one ever made, what goes wrong, the same idea in something very different." % ("Write two" if not boxes else "Write one more" if isinstance(boxes, list) and len(boxes) == 1 else "Keep the best two"))
        boxes = boxes[:2] if isinstance(boxes, list) else []
    for i, b in enumerate(boxes):
        bp = "boxes/%d" % i
        wide = SC.is_wide(b)
        if not check_keys(R, bp, b, {"title", "kind", "part", "anchors", "frames", "numbered", "toScale", "bookPicture", "sources"} if wide else {"title", "kind", "part", "anchors", "captions", "picture", "bookPicture", "sources"},
                          {"title", "kind", "frames", "sources"} if wide else {"title", "kind", "captions", "sources"}):
            continue
        check_text(R, bp + "/title", b.get("title"), 6 if wide else 4, name="box title")
        long_t, room_t = text_width(str(b.get("title")), 21, True), (420 - max(90, math.ceil(text_width(LA.word("notToScale"), 11.5)) + 12) if b.get("toScale") is False else 420) if wide else 214 if i == 0 else 242
        if long_t > room_t:
            R.err(bp + "/title", "the title does not fit on one line: it is %d wide, and there is room for %d" % (math.ceil(long_t), room_t), "Take out about %d letters: the width counts as well as the number of words, and this line holds about %d letters." % (math.ceil((long_t - room_t) / 9.6), 5 * int(room_t / 9.6 / 5 + 0.5)))
        if b.get("kind") not in ("related object", "another use", "kinds", "strip", "row"):
            R.err(bp + "/kind", "kind should be related object, another use, kinds, strip or row", "A box is a neighbouring topic, not the main explanation again.")
        caps = b.get("captions")
        if wide:
            if i == 0:
                R.err(bp + "/kind", "a %s is the second box: it needs the wide place at the foot of the page" % b["kind"], "Swap the two boxes.")
            for k, only in (("numbered", "strip"), ("toScale", "row")):
                if k in b and (b["kind"] != only or not isinstance(b[k], bool)):
                    R.err(bp + "/" + k, "%s is true or false, for a %s only" % (k, only), "A strip may be numbered; a row may say \"toScale\": false." if b["kind"] != only else "Write true or false.")
            SC.check_frames(R, bp, b, len(d.get("steps") or []), lambda t: text_width(t, 11.5))
            check_frame_captions(R, bp, b)
        elif not isinstance(caps, list) or not (1 <= len(caps) <= 3) or (b.get("kind") != "kinds" and len(caps) > 2):
            R.err(bp + "/captions", "a box has one or two captions (up to three, one per kind, for kinds)", "Say one short thing per caption.")
        else:
            for j, c in enumerate(caps):
                check_text(R, bp + "/captions/%d" % j, c.replace("**", "") if isinstance(c, str) else c, LIMITS["boxCaption"], name="caption")
                if isinstance(c, str):
                    k_ = len(caps)
                    long_word(R, bp + "/captions/%d" % j, c.replace("**", ""), ((244, 272)[i] - 30 - (12 if k_ == 2 else 16 if k_ == 3 else 0)) / k_, 11.5 if k_ == 3 else 12)
        if "part" in b and b["part"] not in C.parts:
            R.err(bp + "/part", "unknown part %r" % b.get("part"), "Name the part this topic belongs to, or leave part out.")
        if "part" in b and not b.get("anchors"):
            R.err(bp + "/anchors", "a box linked to a part needs anchor points for its leader", "Give [r, s, phi] points on that part.")
        for j, a in enumerate(b.get("anchors") or []):
            point3(R, C, bp + "/anchors/%d" % j, a)
        if not wide:
            SC.check_side(R, bp, b, 214 if i == 0 else 242, 108, d.get("sidePictures") == "scene", lambda t: text_width(t, 11.5))
        if b.get("kind") != "kinds" and not wide and isinstance(caps, list) and all(isinstance(c, str) for c in caps):
            dull(R, bp + "/captions", " ".join(caps))
        srcs = b.get("sources")
        if not isinstance(srcs, list) or not (1 <= len(srcs) <= 3):
            R.err(bp + "/sources", "a box needs 1 to 3 sources", "Give the pages its captions come from.")
        else:
            for j, s in enumerate(srcs):
                if not (draft and SR.held(s)):
                    check_source(R, bp + "/sources/%d" % j, s)
    # facts
    facts = d.get("facts")
    lo, hi = LIMITS["facts"]
    if facts == "offline":
        R.warn("facts", "THE PAGE IS INCOMPLETE: it has no fact card%s, because this file says that there was no web access" % (" and no side boxes" if not boxes else ""),
               "If you can search or open web pages, do it now: take out \"facts\": \"offline\" and write one to three facts and two boxes, each with a source and a picture. If you really cannot, tell the user that the page is unfinished and what is missing.")
        facts = []
    elif not facts:
        R.err("facts", "the card under the first box would be empty", "Every page has 1 to 3 facts. Look for a true, surprising story with a source; if there is none, give a sourced fact that is useful to know "
              "(\"kind\": \"info\", shown as 'Good to know'). Only if you truly have no web access, write \"facts\": \"offline\".")
        facts = []
    if not isinstance(facts, list) or len(facts) > hi:
        R.err("facts", "at most %d fun facts" % hi, "Keep the best ones.")
        facts = facts[:hi] if isinstance(facts, list) else []
    for i, f in enumerate(facts):
        fp = "facts/%d" % i
        if not check_keys(R, fp, f, {"part", "kind", "text", "picture", "bookPicture", "source"}, {"text", "source"}):
            continue
        check_text(R, fp + "/text", f.get("text"), LIMITS["fact"], sentences=1, name="fact")
        if isinstance(f.get("text"), str) and wrap_lines(f["text"], 214, 13) > 3:
            R.err(fp + "/text", "the fact runs past three lines on the card", "Shorten it.")
        if "part" in f and f["part"] not in C.parts:
            R.err(fp + "/part", "unknown part %r" % f.get("part"), "Name the part the fact is about, or leave part out.")
        if f.get("kind", "fun") not in ("fun", "info"):
            R.err(fp + "/kind", "kind should be fun or info", "fun is a story with a surprise ('Did you know?'); info is a useful, sourced fact ('Good to know').")
        elif f.get("kind") == "info":
            dull(R, fp + "/text", str(f.get("text")))
        SC.check_side(R, fp, f, 214, 112, d.get("sidePictures") == "scene", lambda t: text_width(t, 11.5))
        if isinstance(f.get("text"), str):
            room, h = int(198 - 5 - wrap_lines(f["text"], 214 * 0.96, 13) * 17.2 - 18 - 6), SC.height_of(f, 112)
            if h > room:
                R.err(fp + ("/bookPicture/height" if "bookPicture" in f else "/picture/height"), "the picture (%d high) does not fit under its text on the card" % h, "Write \"height\": %d or less, or shorten the text." % room)
        if "source" not in f:
            continue
        if not (draft and SR.held(f["source"])):
            check_source(R, fp + "/source", f["source"])
        if isinstance(f["source"], dict) and isinstance(f["source"].get("name"), str) and text_width(LA.word("source") + f["source"]["name"], 11.5) > 204:
            R.err(fp + "/source/name", "the source's name does not fit on one line of the card", "Name the site and the page in a few words: \"NASA Glenn, Turbofan Engine\".")
    if checked is not R:
        for key in ("boxes", "facts"):
            for i in range(len(d[key]) if isinstance(d.get(key), list) else 0):
                own_ = [e for e in R.errors if e.startswith("%s/%d/" % (key, i)) or e.startswith("%s/%d:" % (key, i))]
                if own_:
                    checked.notes.append(stand_in(d, key, i, own_))
        checked.errors += [e for e in R.errors if not re.match(r"(?:boxes|facts)/\d+[/:]", e)]
        checked.warnings += R.warnings
        checked.notes += R.notes
        R = checked
        fit_pictures(d)
    else:
        check_firm(R, d)
    # then what the build decides: lens shorthand, the framing, the label slots
    check_scope(R, d)
    if not any(e.startswith("parts/") for e in R.errors):
        LK.check(sys.modules[__name__], R, d, draft)
    if not R.errors and not draft:
        SR.another(R, d)
        if d.get("sidePictures") != "scene":
            SC.look_through(R, d)
    if not any(e.startswith(("parts/", "flows/", "steps/", "walls/", "materials/")) for e in R.errors):
        hidden_flows(R, d)
        held_tool(R, d)
        DR.powered(R, d)
    if R.errors:
        return R, None
    if "axes" in d:
        m_ = MX.check_links(R, d)
        if m_:
            DR.drawn(R, d, m_)
        if R.errors:
            return R, None
    EX.plan_cuts(R, d)
    out = copy.deepcopy(d)
    inner = [sh for p in out["parts"] for sh in p["shapes"] if sh.get("name") in within]
    for sh in inner:
        sh["_in"] = True
    out.pop("starter", None)
    out.pop("seen", None)
    if out.pop("space", None) and not any(sh["type"] in ("revolve", "loft") for p in out["parts"] for sh in p["shapes"]):
        out["_free"] = True
    if "axes" in d:
        MX.lay(out)
    if "systems" in out:
        SY.colour(out)
    drives = DR.trains(d, out) if "axes" in d else []
    mech = MX.attach(out) if "axes" in d else None
    timed = ST.expand(out, mech) if mech else None
    if timed:
        R.notes.append(timed)
    if any(sh.get("type") == "body" for p in out["parts"] for sh in p["shapes"]) and not mech:
        out["_ext"] = ext_t
    if boxy and not mech:
        out["_ext"], out["_boxy"] = ext_t, True
    if mech:        # its size is taken from everything that is drawn, everywhere it goes
        q = OL.sample_parts(out, 0.5, 24, sweep=True)
        ext_t = out["_ext"] = (min(p[1] for p in q), max(p[1] for p in q), max(math.hypot(p[0], p[2]) for p in q))
    wide = [w for p in out["parts"] for sh in p["shapes"] if sh.get("flesh") for w in JT.reach(sh)]
    if wide:        # (the skin of a limb is the widest there is, and the cut comes in from before it)
        ext_t = out["_ext"] = (ext_t[0], ext_t[1], max(wide + [ext_t[2]]))
    if not isinstance(out.get("facts"), list):
        out["facts"] = []
    for (i, j), v in shelves.items():
        out["parts"][i]["shapes"][j]["_shelves"] = v
    if SF.swelling(out):        # one body at both ends of the way; everything else is laid out as it is on the opening page
        for v_ in (0.0, 1.0):
            both = copy.deepcopy(out)
            SF.stand(both, {sh["swells"]["by"]: v_ for sh in SF.swelling(both)})
            SO.check(R, both, ext_t)
            if R.errors:
                R.errors[-1] += " (This is so where the shape that swells has %s.)" % ("its first outline" if v_ == 0 else "its outline `to`")
                return R, None
        SF.stand(out, LN.step_state(out, None))
    apart = {}
    for q in SO.check(R, out, ext_t):       # one body first: a close-up of a loose part is no use
        if q["node"].sh.get("loose"):
            apart.setdefault((q["node"].pid, q["node"].sh["loose"]), []).append(q["node"])
    for (pid, why), L in apart.items():
        R.notes.append("left apart on purpose: %s (%s)" % (SO.label(L[0]) if len(L) == 1 else "%d pieces of part '%s'" % (len(L), pid), why))
    if "_free" in out and not R.errors:
        if any(f.get("path") for f in out.get("flows") or []):
            size = max(ext_t[1] - ext_t[0], 2 * ext_t[2])
            FR.through_whole(R, out, SO.nodes_of(out, size / 20), size)
        JT.contacts(R, out, ext_t)
        JT.webbed(R, out, OL.Frame(out))
    for i, j in shelves:
        out["parts"][i]["shapes"][j].pop("_shelves")
    if mech and not R.errors:
        size = max(ext_t[1] - ext_t[0], 2 * ext_t[2])
        nodes = SO.nodes_of(out, size / 60)
        MX.collisions(R, out, mech, nodes, size)
        DR.joined(R, d, mech, nodes, size, SO.RUN * size)
        MX.use(out, None)
        tie_anchors(out, nodes)
        if not R.errors and any(l.get("type") == "slider" for l in (d.get("links") or {}).values() if isinstance(l, dict)):
            R.notes.append("the crank was turned through a whole cycle: nothing runs through anything else")
    if not R.errors:
        BL.strikes(R, out, bare, ext_t)
        TF.check(R, out, C.rows)
        SO.springs(R, out, ext_t)
    if not R.errors and BD.KNOWN:
        BD.coarse(R, out, ext_t)
    if not R.errors:
        LK.measure(R, out)
    check_open(R, out, ext_t)
    if not R.errors:
        solid_grip(R, out)
        chopped_at_once(R, out)
    if out.get("_free"):
        import gearing
        gearing.said(R, out)
        if DR.FOLLOWS:
            DR.touching(R, out, SO.nodes_of(out, max(ext_t[1] - ext_t[0], 2 * ext_t[2]) / 60), SO.TOUCH * max(ext_t[1] - ext_t[0], 2 * ext_t[2]))
        if not R.errors and not draft:
            gearing.pierced(R, out, SO.nodes_of(out, max(ext_t[1] - ext_t[0], 2 * ext_t[2]) / 60), max(ext_t[1] - ext_t[0], 2 * ext_t[2]), SO.label)
    if not R.errors and any(sh["type"] == "tube" or sh.get("form") == "tube" for p in out["parts"] for sh in p["shapes"]):
        size = max(ext_t[1] - ext_t[0], 2 * ext_t[2])
        DR.leads(R, out, SO.nodes_of(out, size / 60), size, SO.TOUCH * size)
    if not R.errors and BD.KNOWN and SO.cuts_of(out):
        size = max(ext_t[1] - ext_t[0], 2 * ext_t[2])
        BD.shows_through(R, out, SO.nodes_of(out, size / 60), size, SO.cuts_of(out))
    SO.flicker(R, out, ext_t)
    if out.get("_free"):
        FR.same_flat(R, out, max(ext_t[1] - ext_t[0], 2 * ext_t[2]))
    MV.attach(out, OL.Frame(out), max(ext_t[1] - ext_t[0], 2 * ext_t[2]))
    resolve(R, out, ext_t)
    MV.use(out)
    if R.errors or R.held:
        return R, None
    n_detail = DT.apply(out, ext_t[2])
    MV.attach(out, OL.Frame(out), max(ext_t[1] - ext_t[0], 2 * ext_t[2]))
    tie_moving(out)
    bare_ = TI.plain(out, DT.role_of)
    if bare_ is not None:
        R.warn("parts", "this body has little fine structure (%s): beside a machine's blades and pipes it looks empty" % (", ".join(bare_) or "none"),
               "Give it what the real one has, at least three kinds: `vessels` over a wall or its cut face, `inlays` in it, small `units` in number, `folds` along it, a wall in `coats`, muscles and nerves as limbs, `threads`. They count by their type, whatever tissue they are made of; each takes a few numbers (spec, Tissue and limbs; Bodies with rooms).")
    if n_detail:
        SO.check(Report(), out, ext_t)      # an added detail that the cut would leave hanging is left out
    MV.use(out, (MV.stands(out, None) or [None])[0])
    lasting_labels(out, ext_t)
    given = {l["part"]: copy.deepcopy(l["anchors"]) for l in out["labels"] if l.get("anchors")}
    lost = 0
    while True:
        n_ = len(R.errors)
        fr = _frame(R, C, out, ext_t) if DRAFT[0] and ask is None else frame_subject(R, C, out, ext_t)
        if fr or not out.get("_free") or len(out["labels"]) < 5 or not R.errors[n_:] or not all(e.startswith("labels") for e in R.errors[n_:]):
            break
        # no place for so many sentences round this drawing: the last label becomes a small one, by its name alone
        lost += 1
        last = out["labels"].pop()
        d["labels"] = d["labels"][:-1]
        R.errors[n_:] = []
        for q in (d, out):
            q["names"] = [dict({"part": last["part"]}, **({"anchors": given[last["part"]]} if last["part"] in given else {}))] + [x for x in q.get("names") or [] if x.get("part") != last["part"] or "shape" in x][:LIMITS["names"] - 1]
        R.warn("labels/%d" % len(out["labels"]), "there is no room for %d labels round this drawing: the last one, '%s', is now a small label, its name without its sentence" % (len(out["labels"]) + 1, last["part"]),
               "Leave it so, or shorten the others and let the build try again. The order of the labels says which goes first: put what the story needs most at the top.")
    MV.use(out)
    if ask is not None:
        size = framed(fr, lost)
        if not fr or (may_be_larger(fr[3]) if ask == "larger" else size.size <= ask):
            return R, size
    if not fr:
        return R, None
    if not DRAFT[0]:
        fr = settle(C, out, ext_t, fr)
    center, dist, off, scene, slots = fr
    for i, s_ in slots.items():
        out["labels"][i]["slot"] = s_
    check_blocks(R, out, slots)
    lens_gate(R, out)
    MX.use(out, None)
    MV.use(out)
    free = {i for i, l in enumerate(d["labels"]) if not l.get("slot")}
    for _ in range(5):
        got = route_lines(R, out, ext_t, center, dist, off, slots, scene, free)
        if isinstance(got, tuple):
            break
        for i, s_ in got.items():
            R.notes.append("the label of '%s' was moved from %s to %s: a moving part would have carried its line into another" % (out["labels"][i]["part"], slots.get(i), s_))
            slots[i] = out["labels"][i]["slot"] = s_
    else:
        R.err("labels", "the lines of the labels cross as the crank turns, wherever the build puts them", "Leave out one of the labels of the parts that move, or make it a small name under names.")
        return R, None
    states, sight = got
    if not R.errors and out.get("_free"):
        open_side(R, out, sight, OL.Camera(center, dist, off=off))
    if not R.errors:
        LK.seen(sys.modules[__name__], R, out, center, dist, off, sight)
        DR.shown(R, out, sight, OL.Camera(center, dist, off=off), drives + (DR.pairs(sight.nodes) if out.get("_free") else []))
        out.pop("likeness", None)
    if not R.errors:
        NM.place(sys.modules[__name__], R, out, center, dist, off, scene, states, sight)      # last: nothing moves for them
        if out.get("systems") and not R.errors:
            SY.place(sys.modules[__name__], R, out, center, dist, off, scene, states, sight)
    check_words(R, d)
    if R.errors:
        return R, None
    for s in out["steps"]:
        s["lens"].pop("_aim", None)
    out.pop("_lens_words", None); out.pop("_lens_metrics", None); out.pop("_touch", None)
    out["view"] = {"center": round(center, 4), "distance": dist}
    if OL.ORIENT["both"] or OL.ORIENT["narrow"]:
        out["view"]["slots"] = "both" if OL.ORIENT["both"] else "narrow"
    if OL.ORIENT["face"] or OL.ORIENT["seen"]:
        out["view"]["base"] = list(OL.base_now())
    if off != (0, 0) and off != (0.0, 0.0):
        out["view"]["offset"] = [off[0], off[1]]
    held = what_holds(R, C, out, ext_t, center, dist, off, free) if fill_of(scene) < FILL_WARN else None
    crowd = held and ("there is no room for all" in held[0] or "no single thing" in held[0]) and not (out.get("_free") and slender(scene))
    if crowd:
        loose = dict(out, labels=[{k: v for k, v in l.items() if k != "slot" or i not in free} for i, l in enumerate(out["labels"])])
        ask = lambda labels: could_fill(C, loose, ext_t, d.get("view") or {}, labels)
        to = "distance" in (d.get("view") or {}) and ask(loose["labels"]) or 0
        crowd = ("the drawing fills only %.0f%% of the stage because the file sets view.distance: without it, it could fill %.0f%%" % (fill_of(scene) * 100, to * 100),
                 "Leave view.distance out: the build chooses the largest framing that fits.") if to >= fill_of(scene) * HELPS else labels_hold(loose, fill_of(scene), ask)
        if not crowd and "no room for all" in held[0]:
            held = held[0], "Shorter labels, or one fewer, would not make it clearly larger. Bring what stands far out nearer to the axis, or leave it so."
    DR.whirls(out, d.get("steps") or [])
    n_thumbs = TH.make(out, center, dist, off)
    out.pop("_boxy", None)
    slim = out.pop("_free", None) and slender(scene)
    out.pop("_lean", None)
    for sh in inner:
        sh.pop("_in")
    TI.on_walls(out)
    MV.detach(out)
    if "_ext" in out:
        out["extent"] = [round(v, 3) for v in out.pop("_ext")]
    if mech:
        MX.detach(out)
    fill = fill_of(scene)
    if "distance" not in (d.get("view") or {}):
        across, high = spread_of(scene, slots)
        tight = "" if across * high > 0.66 or max(across, high) < 0.88 or not slender(scene, 2.2) else ". It is as %s as the stage allows: its telling parts stand larger if a long plain stretch (a shaft, a grip, a cord) is drawn shorter than in life, or what lies beyond them is left out" % ("tall" if high > across else "wide")
        R.notes.append("framing chosen: distance %.1f (the default would be %.1f), centre at s = %.2f%s; the drawing fills %.0f%% of the stage (%.0f%% of its width, %.0f%% of its height)%s" % (
            dist, OL.auto_distance(ext_t), center, "".join([", moved %d px %s" % (abs(off[0]), "left" if off[0] < 0 else "right") if off[0] else "",
                                                           ", raised %d px" % -off[1] if off[1] < 0 else ", lowered %d px" % off[1] if off[1] > 0 else ""]), across * high * 100, across * 100, high * 100, tight))
    if fill < FILL_WARN and OL.ORIENT["up"] and 2 * ext_t[2] < 0.4 * (ext_t[1] - ext_t[0]) and "part '" in held[0]:
        R.notes.append("a slender machine that stands fills the height of the stage, not its breadth: nothing to mend. The room beside it is for the labels")
    elif fill < FILL_WARN and slim:
        if slim[0] >= 0.85 or d.get("_lean"):
            R.notes.append("a long thin thing: it goes across %.0f%% of the stage, and the room beside it is for the labels" % (slim[0] * 100) + ("" if d.get("_lean") else
                           ". If a hand holds it (a pen, a key), \"lean\": 25 draws it slanting, longer and with more room round it; \"lean\": -25 puts its right end down. A thing that stands on the ground keeps level"))
        else:
            R.warn("view", "a long thin thing, and it goes across only %.0f%% of the stage: %s" % (slim[0] * 100, held[0]), "Keep its real length. If a hand holds it, write \"lean\": 25 (or -25): slanting it has more room. Else shorten a flow, a push arrow or the longest labels.")
    elif fill < FILL_WARN and crowd:        # (measured)
        R.warn("view", *crowd)
    elif fill < FILL_WARN and max(spread_of(scene, slots)) >= 0.88 and "there is no room for all" in held[0]:
        R.warn("view", *one_way(d, scene, *spread_of(scene, slots)))
    elif fill < FILL_WARN:
        R.warn("view", "the drawing fills only %.0f%% of the stage: %s" % (fill * 100, held[0]), held[1])
    far_ = overhang(scene) if "distance" not in (d.get("view") or {}) else None
    if far_:
        R.warn("steps/%d/flows" % far_[0], "the flow runs on %s the machine for %.0f%% of the machine's own size, and that keeps the drawing small and leaves a blank band" % (far_[1], far_[2] * 100),
               "Shorten its path to about a quarter: which way it goes is seen from a short stretch.")
    summ = out.pop("_detail_summary", None)
    if summ:
        R.notes.append("automatic detail added: %s (\"detail\": \"off\" removes it)" % ", ".join("%s (%d)" % (k, n) for k, n in sorted(summ.items())))
    elif summ is not None and "space" not in d:
        R.notes.append("automatic detail added: nothing (no shape here is a kind that gets it: painted or plastic shells, casings, flanges, pipes, shafts, plates, lofts, glass jugs, flat bases)")
    if n_thumbs:
        R.notes.append("step thumbnails drawn from the subject for %d step%s" % (n_thumbs, "" if n_thumbs == 1 else "s"))
    return R, out


def main(argv):
    LA.any_letter()
    if len(argv) < 2:
        print("usage: validate.py subject.json")
        return 2
    p = pathlib.Path(argv[1])
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print("ERROR: no file %s" % p)
        return 1
    except json.JSONDecodeError as e:
        print("ERROR: %s is not valid JSON: %s (line %d, column %d)" % (p.name, e.msg, e.lineno, e.colno))
        return 1
    R, out = validate(d)
    for w in R.warnings:
        print("WARNING " + w)
    if R.errors:
        for e in R.errors:
            print("ERROR " + e)
        print("%d problem%s in %s." % (len(R.errors), "" if len(R.errors) == 1 else "s", p.name))
        return 1
    for n in R.notes:
        print("NOTE " + n)
    print("OK: %s is valid (%d parts, %d steps, %d labels placed)." % (p.name, len(d["parts"]), len(d["steps"]), len(out["labels"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
