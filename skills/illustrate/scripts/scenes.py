"""The side pictures: pen and wash drawings (and the older scenes) put together from props (scripts/props.json). Structure, sizes and
sense are checked here; the runtime (assets/runtime/scenes.js, props.js) paints them. Python standard library only."""
import json
import math
import pathlib
import re

import language as LA

HERE = pathlib.Path(__file__).resolve().parent
LIB = json.loads((HERE / "props.json").read_text(encoding="utf-8"))
PROPS, SETS, HELPERS = LIB["props"], LIB["sets"], set(LIB["helpers"])
SCENE_KEYS = {"set", "place", "items", "height", "turn", "tilt", "fov", "sky", "clouds", "fit", "zoom", "shift"}
BOOK_KEYS = {"items", "height", "turn", "tilt", "fov", "fit", "zoom", "shift", "ground", "shade", "patch", "notes"}
ITEM_KEYS = {"prop", "at", "turn", "tip", "scale", "floor"}
LAYOUT = json.loads((HERE.parent / "assets" / "runtime" / "layout.json").read_text(encoding="utf-8"))
WIDE = LAYOUT["wide"]
FRAME_H = 84                 # how high a frame's picture is unless told
SUBJECT = {}                 # what the prop "machine" may name: parts, moving parts, walls, layers, and its size (set by validate)
RANGES = {"height": (60, 150), "turn": (-90, 90), "tilt": (3, 45), "fov": (8, 45), "fit": (0.4, 1), "zoom": (0.5, 3), "clouds": (0, 1)}
SOLIDS = {"box": {"size"}, "cylinder": {"size"}, "ball": {"size"}, "ring": {"size"}, "turned": {"profile"}, "limb": {"points", "radii"}, "plate": {"outline", "thickness"}}
SOLID_KEYS = {"shape", "size", "profile", "points", "radii", "outline", "thickness", "smooth", "at", "rot", "color", "color2", "surface", "pattern", "patternSize", "round"}
SIZES = {"box": 3, "cylinder": (2, 3), "ball": (1, 2, 3), "ring": 2}
DRAFT = re.compile(r"\[[^\[\]]{3,}\]")      # a title that still says what belongs there
HOLDS = {"person", "sleeveHands", "handsDown"}      # what they hold may hang in the air
FREE = HELPERS | {"hose", "pipe", "hailstone", "drop", "bird", "airliner", "helicopter", "sleeveHands", "handsDown", "bonnet", "tailFan", "groundBlock", "tap", "contacts", "machine"}


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def vec(v, *n):
    return isinstance(v, list) and len(v) in n and all(is_num(x) for x in v)


def color_ok(v):
    return isinstance(v, str) and (v in LIB["paints"] or re.match(r"^#[0-9a-fA-F]{6}$", v) is not None)


def height_of(o, base):
    """how high the picture of a box or a fact is on the page, in either style"""
    for k in ("bookPicture", "picture"):
        h = (o.get(k) or {}).get("height") if isinstance(o.get(k), dict) else None
        if is_num(h):
            return h
    return base


def check_side(R, path, o, w, base, scene, width):
    """the picture of a box or a fact: a bookPicture; with "sidePictures": "scene" (or for ?side=scene) a scene"""
    if scene or "picture" in o:
        check_scene(R, path + "/picture", o.get("picture"), w)
    if "bookPicture" in o:
        check_book(R, path + "/bookPicture", o["bookPicture"], w, height_of(o, base), width, " ".join([str(o.get("title") or ""), str(o.get("text") or "")] + [str(c) for c in o.get("captions") or []]))
    elif "picture" not in o and not scene:
        R.err(path + "/bookPicture", "there is no picture", "Every side box and every fact shows its subject: draw the thing itself, {\"turn\": -20, \"items\": [{\"prop\": \"blender\"}]} (spec, Pictures).")
    elif not scene:
        R.warn(path + "/picture", "this scene is drawn in pen and wash with its setting left out, so its things stand small and apart",
               "Compose a \"bookPicture\" for it: one thing, or a tight group, as large as the frame allows (spec, Pictures).")


def check_scene(R, path, pic, w=214):
    """a box's or a fact's picture; w is its width on the page in px"""
    if not isinstance(pic, dict) or not pic:
        R.err(path, "there is no picture", "Every side box and every fact shows its subject: compose a scene, {\"set\": \"counter\", \"items\": [{\"prop\": \"blender\", \"at\": [0, 0]}]} (reference/library.md).")
        return
    if "view" in pic or any(isinstance(i, dict) and "piece" in i for i in (pic.get("items") or []) if isinstance(pic.get("items"), list)):
        R.err(path, "this is a flat picture made of pieces; side pictures are 3D scenes made of props", "Write {\"set\": ..., \"items\": [{\"prop\": ..., \"at\": [x, z]}]} (reference/library.md). Flat pieces are only for step thumbnails.")
        return
    bad = [k for k in pic if k not in SCENE_KEYS]
    for k in bad:
        R.err(path + "/" + k, "unknown key", "A scene has: %s." % ", ".join(sorted(SCENE_KEYS)))
    for k, (lo, hi) in RANGES.items():
        if k in pic and not (is_num(pic[k]) and lo <= pic[k] <= hi):
            R.err(path + "/" + k, "should be a number from %s to %s, got %r" % (lo, hi, pic[k]), "Leave it out for the default.")
    st = pic.get("set", "studio")
    if not isinstance(st, str) or st not in SETS:
        R.err(path + "/set", "unknown setting %r" % (st,), "Use one of %s." % ", ".join(SETS))
        st = "studio"
    if "sky" in pic and pic["sky"] not in LIB["skies"]:
        R.err(path + "/sky", "unknown sky %r" % (pic["sky"],), "Use one of %s." % ", ".join(LIB["skies"]))
    if "shift" in pic and not vec(pic["shift"], 2):
        R.err(path + "/shift", "should be [right, up] as shares of the picture's half size", "For example [0, -0.2].")
    pl = pic.get("place")
    if pl is not None:
        if not isinstance(pl, dict):
            R.err(path + "/place", "should be an object", "Such as {\"wall\": \"cream\"}.")
        else:
            for k, v in pl.items():
                if k in ("color", "wall"):
                    if not color_ok(v):
                        R.err(path + "/place/" + k, "unknown colour %r" % (v,), "Use a named paint (reference/library.md) or #rrggbb.")
                elif k in ("rug", "window", "tiles"):
                    if not isinstance(v, bool):
                        R.err(path + "/place/" + k, "should be true or false", "Write true or false.")
                elif k == "windowAt":
                    if not is_num(v):
                        R.err(path + "/place/" + k, "should be a number (metres along the wall)", "For example -1.5.")
                else:
                    R.err(path + "/place/" + k, "unknown key", "A place takes color, wall, rug, window, windowAt, tiles.")
    items = pic.get("items")
    if not isinstance(items, list) or not items:
        R.err(path + "/items", "a picture needs at least one prop", "Show the thing the text is about (reference/library.md).")
        return
    if len(items) > 40:
        R.err(path + "/items", "a picture has more than 40 props", "Show one clear moment: three to six things.")
        return
    n0 = len(R.errors)
    for i, it in enumerate(items):
        check_item(R, path + "/items/%d" % i, it)
    if len(R.errors) > n0 or bad:
        return
    if all(i["prop"] in HELPERS for i in items):
        R.err(path + "/items", "the picture shows only wind, arrows or weather, no real thing", "Show the thing the text is about; build it with \"made\" if the library lacks it.")
        return
    sense(R, path, pic, SETS[st]["surface"], w)


def check_book(R, path, pic, w, h, width, words=""):
    """a picture composed for the book style: things floating on the paper, with at most a few words beside them;
    width(text) measures a caption in page px"""
    if not isinstance(pic, dict):
        R.err(path, "a book picture should be an object", "{\"turn\": -20, \"items\": [{\"prop\": \"blender\"}]}")
        return
    for k in pic:
        if k in ("set", "place", "sky", "clouds"):
            R.err(path + "/" + k, "a book picture has no setting: its things float on the paper", "Leave it out. A soft shadow comes by itself; a patch of ground is \"patch\".")
        elif k not in BOOK_KEYS:
            R.err(path + "/" + k, "unknown key", "A book picture has: %s." % ", ".join(sorted(BOOK_KEYS)))
    for k, (lo, hi) in dict(RANGES, shade=(0, 1)).items():
        if k in pic and k in BOOK_KEYS and not (is_num(pic[k]) and lo <= pic[k] <= hi):
            R.err(path + "/" + k, "should be a number from %s to %s, got %r" % (lo, hi, pic[k]), "Leave it out for the default.")
    if "shift" in pic and not vec(pic["shift"], 2):
        R.err(path + "/shift", "should be [right, up] as shares of the picture's half size", "For example [0, -0.2].")
    if pic.get("ground", "shadow") not in ("shadow", "none"):
        R.err(path + "/ground", "should be shadow or none", "Use none for things in the air.")
    pa = pic.get("patch")
    if pa is not None and not (isinstance(pa, dict) and set(pa) <= {"color", "size", "at", "water"} and color_ok(pa.get("color")) and vec(pa.get("size"), 2) and min(pa["size"]) > 0 and ("at" not in pa or vec(pa["at"], 2)) and isinstance(pa.get("water", False), bool)):
        R.err(path + "/patch", "should be {color, size: [across, deep]}, with at and water if needed", "{\"color\": \"leaf\", \"size\": [2, 1.2]}")
    items = pic.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 40:
        R.err(path + "/items", "a book picture needs 1 to 40 props", "One main thing, or a tight group.")
        return
    n0 = len(R.errors)
    for i, it in enumerate(items):
        check_item(R, path + "/items/%d" % i, it)
    notes = pic.get("notes", [])
    if not isinstance(notes, list) or len(notes) > 3:
        R.err(path + "/notes", "at most 3 captions in a picture", "Two or three words each; the sentence belongs under the picture.")
        return
    rects = []
    for i, n in enumerate(notes):
        p = path + "/notes/%d" % i
        if not isinstance(n, dict) or not isinstance(n.get("text"), str) or not n["text"].strip() or not vec(n.get("at"), 2):
            R.err(p, "a caption needs text and at: [x, y]", "{\"text\": \"Fan air\", \"at\": [150, 90], \"to\": [1, 0.5, 0]}")
            continue
        for k in n:
            if k not in ("text", "at", "to", "align"):
                R.err(p + "/" + k, "unknown key", "A caption has text, at, align, to.")
        if "to" in n and not vec(n["to"], 3):
            R.err(p + "/to", "should be a point [x, height, z] in metres", "On the thing the words name.")
        if n.get("align", "left") not in ("left", "right"):
            R.err(p + "/align", "should be left or right", "right: at is the top right corner of the words.")
        ls = n["text"].split("\n")
        if len(ls) > 2 or any(LA.count(x) > 3 for x in ls):
            R.err(p + "/text", "a caption in a picture has at most 2 lines of 3 words", "Name the part; explain it in the text under the picture.")
        tw = max(width(x) for x in ls)
        x0 = n["at"][0] - (tw if n.get("align") == "right" else 0)
        r = (x0, n["at"][1], x0 + tw, n["at"][1] + 12.5 * len(ls))
        if r[0] < 0 or r[1] < 0 or r[2] > w or r[3] > h:
            R.err(p + "/at", "the caption runs out of the picture (it needs %d x %d px at %s in a picture of %d x %d)" % (math.ceil(tw), round(12.5 * len(ls)), [round(v) for v in n["at"]], w, h), "Move it inward, or shorten it.")
        for j, q in enumerate(rects):
            if max(q[0] - r[2], r[0] - q[2], q[1] - r[3], r[1] - q[3]) < 2:
                R.err(p + "/at", "this caption touches caption %d" % (j + 1), "Move one of them.")
        rects.append(r)
    if len(R.errors) > n0:
        return
    if all(i["prop"] in HELPERS for i in items):
        R.err(path + "/items", "the picture shows only wind, arrows or weather, no real thing", "Show the thing the text is about.")
        return
    if blank(items):
        R.err(path + "/items", "the picture is one plain %s, which shows nothing of what the words tell" % items[0]["solids"][0]["shape"],
              "Draw the thing itself. %s Or change the fact or the box to one that the library can draw, or put the thing together from six solids or more (\"made\")." % offer(words))
        return
    sense(R, path, dict(pic, set="air") if pic.get("ground") == "none" else pic, 0, w)


def blank(items):
    """one bare box, ball or cylinder, whatever is written about it (a traced outline is a shape of its own)"""
    real = [i for i in items if i.get("prop") not in HELPERS]
    if len(real) != 1 or real[0].get("prop") != "made":
        return False
    S = real[0].get("solids") or []
    return len(S) == 1 and len(S[0].get("profile") or S[0].get("outline") or S[0].get("points") or []) < 5


COMMON = {"the", "and", "with", "for", "was", "its", "one", "that", "from", "are", "has", "had", "into", "out", "who", "than", "then", "this", "they", "their", "two", "three", "first", "early", "old", "new", "small", "big", "long", "large", "kind", "other", "open", "full",
          "empty", "front", "right", "left", "side", "seen", "made", "make", "use", "used", "using", "part", "thing", "put", "set", "machine", "electric", "plain", "work", "own", "while", "when", "where", "which", "what", "how", "why", "not", "all", "could", "would", "can", "ha", "wa"}


def fit(k, W):
    """how much these words speak of this prop"""
    p = PROPS[k]
    lead, name = told(re.split(r"[:,]| with | in ", p["about"])[0]), told(k)
    q = sum(3 if w in name else 3 if w in told(p.get("words", "")) else 2 if w in lead else 1 if w in told(p["about"]) else 0 for w in W)
    return q + len(W & name) / len(name) if q else 0


def nearest(text, n=3, but=(), used=(), strict=False):
    """the props of the library that these words name or nearly name, best first: [name]. but: words that do not count;
    used: props that the page shows already (all but those that change with a key of their own)"""
    W = told(text) - {w.rstrip("s") for w in COMMON} - set(but)
    score = {}
    for k in PROPS:
        q = 0 if k in HELPERS | HOLDS | {"made", "machine", "box", "pipe", "hose"} or k in used else fit(k, W)
        if q >= 2 and (not strict or W & (told(re.sub(r"[A-Z]", lambda m: " " + m.group(0), k).split()[-1]) | told(PROPS[k].get("words", "")) | told(re.split(r"[:,;]| with | in | of | for | on ", PROPS[k]["about"])[0].split()[-1]))):      # (strict: the words name the thing itself, not only something said of it: wind players are no wind turbine)
            score[k] = q / 2 if PROPS[k].get("needs") and len(W) > 1 and not told(PROPS[k]["needs"]) & W else q
    return [k for k in sorted(score, key=lambda k: -score[k]) if score[k] >= 0.5 * max(score.values())][:n]


VAGUE = {"hand", "power", "powered", "people", "person", "down", "back", "air", "warm", "hot", "cold", "metal", "held", "bring", "turn", "turned", "came", "come", "were", "be", "is", "it", "of", "by", "at", "on", "in", "as", "to", "or", "an", "no", "so", "up", "out", "worked", "spread", "end", "place", "room"}      # (they stand in many a prop's description, and make a poor offer)


def offer(text, but=(), used=()):
    """a sentence for a message: what the library has for these words and the page does not show yet"""
    if not LA.english():
        return "Search the library with English words: py scripts/start.py --props word word."
    got = nearest(text, but=set(but) | VAGUE, used=used, strict=True)
    return "For these words the library has %s." % ", ".join("`%s` (%s)" % (k, re.split(r"[:,;]", PROPS[k]["about"])[0]) for k in got) if got else \
        "The library has nothing that these words name (py scripts/start.py --props word word lists what it has for other words)."


THIN = {"alone": 5, "frame": 4, "many": 10}     # a thing put together from less than this does not show what it is (see built_of), unless it is a heap of this many


def built_of(pic):
    """(how much a picture that is only put together from solids is made of, their shapes), or None when a prop of the library
    is in it. A plain solid counts once, one with an outline of its own (turned, a plate, a bent rod) twice, a second one
    exactly alike once more and further ones nothing, a caption that names a part once"""
    items = [i for i in pic.get("items") or [] if i["prop"] not in HELPERS]
    if not any(i["prop"] in ("made", "box", "pipe") for i in items) or any(i["prop"] not in ("made", "box", "pipe", "hose", "drop") for i in items):
        return None
    n, seen, names = 1 if pic.get("notes") else 0, {}, []
    for i in items:
        for s in i["solids"] if i["prop"] == "made" else [i]:
            line = s.get("profile") or s.get("outline") or s.get("points") or []
            key = json.dumps([s.get("shape", i["prop"]), s.get("size"), line, s.get("radii")])
            seen[key] = seen.get(key, 0) + 1
            n += (2 if len(line) > 2 else 1) if seen[key] == 1 else 1 if seen[key] == 2 else 0
            names.append(s.get("shape", i["prop"]))
    return n, names


def told(text):
    """the words of a text, or of a prop's name, without plurals"""
    return {w.lower().rstrip("s") for w in re.findall(r"[A-Za-z]?[a-z]{2,}", re.sub(r"([A-Z])", r" \1", str(text)))}


def things(pic):
    """what a picture shows, whatever its view and its colours; a prop in another state, or cut, is another picture"""
    out = []
    for i in pic.get("items") or []:
        if i["prop"] not in HELPERS:
            own = {k: v for k, v in i.items() if k not in ("id", "at", "turn", "tip", "scale", "floor") and "color" not in k and (i["prop"], k) != ("hairDryer", "cord")}
            if i["prop"] == "made":
                own["solids"] = [{k: v for k, v in s.items() if "color" not in k} for s in i["solids"]]
            out.append(json.dumps(own, sort_keys=True))
    return sorted(out)


def states(k):
    """the keys of a prop that change what it shows (not its colours): with another value of one of these it is another picture"""
    return [q for q, t in PROPS[k]["params"].items() if (k, q) != ("hairDryer", "cord") and (t in ("unit", "swing", "bool") or t.startswith("enum:"))]


def again(ks):
    """a sentence for a message: how one of these props may stand on the page a second time"""
    L = ["`%s` with another %s" % (k, " or ".join("`%s`" % q for q in states(k)[:3])) for k in ks if k in PROPS and states(k)]
    return " In another state a prop is another picture: %s." % ", ".join(L) if L else ""


ADDS = {"diffuser", "ground"}        # a key that puts the very thing it names into the picture, and is off unless written


def unfit(k, item, card, page, used):
    """why a prop that shares a word with a card is still not what the card tells of, or None. card: its words,
    page: the machine's name; used: props that other pictures of the page show"""
    W = told(card) - {w.rstrip("s") for w in COMMON} - VAGUE
    needs = told(PROPS[k].get("needs", ""))
    plain = lambda q: re.split(r"[:,;]", PROPS[q]["about"])[0]
    if needs and not needs & (told(card) | told(page)):
        return "the picture shows %s, and the words share only '%s' with it" % (plain(k), "', '".join(sorted((told(k) | told(PROPS[k]["about"])) & (told(card) | told(page)) - {"the", "and", "with", "for", "one", "it", "from"})) or "nothing")
    left = [q for q in states(k) if q in ADDS and not item.get(q) and told(q) & told(card)]
    if left:
        return "the card says '%s', and `%s` shows that only with \"%s\": true" % (left[0], k, left[0])
    mine = lambda q: told(page) and told(q) >= told(page) - {"electric"}
    rest = [(fit(q, W), q) for q in PROPS if q not in HELPERS | HOLDS | {"made", "machine", "box", "pipe", "hose", k} and q not in used and not mine(q)]
    n, q = max(rest)
    f = fit(k, W)
    if n >= 6 and f < 5 and n >= 1.45 * f:
        return "the picture shows %s, and the words speak more of %s" % (plain(k), plain(q))
    return None


PAST = re.compile(r"\bbefore (?:power|electric\w*|motors?|there|the|it)\b|\bearl(?:y|iest)\b|\bancient\b|\blong ago\b|\bby hand\b|\bhand[- ](?:power(?:ed)?|crank(?:ed)?|worked)\b|\bthe (?:very )?first (?:ones?|models?|machines?)\b|\bin 1[0-8]\d\d\b|\b1[0-9]th[- ]century\b|\bold(?:en)? days\b", re.I)


def look_through(R, d):
    """the pictures of a page side by side: no picture stands there twice, and none shows a thing the words do not speak of"""
    title, seen = str((d.get("meta") or {}).get("title", "")), []
    import mech
    name = mech.heads(LA.thing(d))
    todo = [("boxes/%d" % i, b, " ".join([str(b.get("title"))] + [str(c) for c in b.get("captions") or []])) for i, b in enumerate(d.get("boxes") or [])]
    todo += [("facts/%d" % i, f, str(f.get("text"))) for i, f in enumerate(d["facts"] if isinstance(d.get("facts"), list) else [])]
    shown = {}
    for path, o, _ in todo:         # which props stand where: an offer never names one that another picture shows
        for p in frame_pics(o) if is_wide(o) else [o["bookPicture"]] if "bookPicture" in o else []:
            shown.setdefault(path, set()).update(i["prop"] for i in p.get("items") or [])
    for path, o, words in todo:
        used = {k for q, S in shown.items() if q != path for k in S}
        pics = frame_pics(o) if is_wide(o) else [o["bookPicture"]] if "bookPicture" in o else []
        own = [things(p) for p in pics]
        for where, q in seen:
            if q and q in own:
                R.err(path + ("" if is_wide(o) else "/bookPicture"), "this is the same picture as in %s (%s)" % (where, ", ".join(sorted({json.loads(x)["prop"] for x in q}))),
                      "Change one of the two (a picture may stand only once): here, %s Or a picture put together with \"made\", which a fact may have too.%s" % ((lambda t: t[0].lower() + t[1:])(offer(words, used=used)), again(sorted({json.loads(x)["prop"] for x in q}))))
                break
        seen += [(path, q) for q in own]
        for j, p in enumerate(pics):
            got = built_of(p) if not DRAFT.search(title) else None
            if got and got[0] < THIN["frame" if is_wide(o) else "alone"] and len(got[1]) < THIN["many"]:
                kinds = [k for i, k in enumerate(got[1]) if k not in got[1][:i]]
                kinds.sort(key=lambda k: -got[1].count(k))
                said = words if not is_wide(o) else " ".join([str(o.get("title")), str((o["frames"][j] if j < len(o["frames"]) else {}).get("caption"))])
                R.err(path + ("/frames/%d" % j if is_wide(o) else "/bookPicture"), "the picture is only %s, too little to be known for what the words tell of" % " and ".join("%d %s%s" % (got[1].count(k), k, "" if got[1].count(k) == 1 or k == "turned" else "es" if k == "box" else "s") for k in kinds),
                      "%s Best: choose a fact or a topic that a prop shows. Else build the thing from six solids or more: its outline as one plate, turned shape or bent limb, then what one knows it by (a handle, wheels, a knob, an opening), in two or three colours." % offer(said, used=used))
                break
        props = {json.loads(x)["prop"] for q in own for x in q}
        if LA.english() and not is_wide(o) and len(props) == 1:       # (the library speaks English, and so do these checks)
            k = next(iter(props))
            if k not in HOLDS | {"made", "machine"} and not (told(k) | told(PROPS[k]["about"])) - {"the", "and", "with", "for", "one", "its", "from", "early", "plain", "left"} & told(words + " " + title):
                R.warn(path + "/bookPicture", "the picture shows %s, and the words do not speak of one" % re.split(r"[:,;]", PROPS[k]["about"])[0],
                       "%s Draw the thing the words tell of, or change the fact to one that can be drawn; a thing that is only like it misleads." % offer(words, used=used))
            elif k in PROPS and k not in HOLDS | {"made", "machine", "box", "pipe", "hose"}:
                item = next(i for p in pics for i in p.get("items") or [] if i["prop"] == k)
                why = unfit(k, item, words, name, used)
                if why:
                    R.warn(path + "/bookPicture", why, "Write that key." if why.endswith(": true") else "%s Draw the thing the words tell of, or tell something that a prop shows; a thing that is only like it misleads." % offer(words, used=used | {k}))
            # the page's own machine as it is today, under words about other days
            when = PAST.search(words)
            if when and k not in HOLDS and "early" not in PROPS[k]["about"] and told(k) & told(name) and told(k) | told(PROPS[k].get("words", "")) >= told(name) - {"electric"}:
                R.warn(path + "/bookPicture", "the words tell of other days ('%s'), and the picture shows %s, the page's own machine as it is today" % (when.group(0), re.split(r"[:,;]", PROPS[k]["about"])[0]),
                       "Draw what the words tell of. %s Or put it together with \"made\", or tell something that today's machine shows." % offer(words, used=used | {k}))
            elif when and k not in HOLDS and re.search(r"\bby hand\b|\bhand[- ](?:power|crank|work)", words, re.I) and told(k) & told(name):
                R.warn(path + "/bookPicture", "the words tell of work by hand, and the picture shows %s, which has a motor" % re.split(r"[:,;]", PROPS[k]["about"])[0],
                       "Draw what the hand moved. %s Or put it together with \"made\"." % offer(words, used=used | {k}))


# ---------------- strips and rows ----------------
VIEW_KEYS = BOOK_KEYS - {"items", "notes"}
FRAME_KEYS = {"strip": {"caption", "change", "add", "remove", "notes", "step", "drive"}, "row": {"caption", "items", "notes"}}


def is_wide(b):
    return isinstance(b, dict) and b.get("kind") in ("strip", "row")


def frame_width(n):
    return (WIDE["box"][2] - 30 - WIDE["gap"][str(n)] * (n - 1)) / n


def frame_pics(b):
    """each frame as a picture of its own (the runtime's framePics does the same)"""
    base = b.get("bookPicture") or {}
    out = []
    for f in b["frames"]:
        items = f.get("items") or []
        if b["kind"] == "strip":
            gone, ch = set(f.get("remove") or []), f.get("change") or {}
            items = [dict(i, **ch[i["id"]]) if i.get("id") in ch else i for i in base.get("items") or [] if i.get("id") not in gone] + list(f.get("add") or [])
        pic = dict({k: v for k, v in base.items() if k != "items"}, items=[{k: v for k, v in i.items() if k != "id"} for i in items], height=base.get("height") or FRAME_H)
        if f.get("notes") is not None:
            pic["notes"] = f["notes"]
        out.append(pic)
    return out


def check_frames(R, path, b, nsteps, width):
    """the frames of a strip (one thing in changing states) or a row (kinds side by side): what differs, what is shared"""
    kind, frames = b["kind"], b.get("frames")
    if not isinstance(frames, list) or not 2 <= len(frames) <= 4:
        R.err(path + "/frames", "a %s has 2 to 4 frames, got %s" % (kind, len(frames) if isinstance(frames, list) else repr(frames)), "Three is usual: before, during, after." if kind == "strip" else "Two to four kinds that differ in what matters.")
        return
    n, n0 = len(frames), len(R.errors)
    base = b.get("bookPicture", {} if kind == "row" else None)
    if not isinstance(base, dict):
        R.err(path + "/bookPicture", "a strip needs the one thing it shows", "{\"turn\": -20, \"items\": [{\"id\": \"disc\", \"prop\": \"snapDisc\", \"bend\": -1}]}, then only what differs in each frame's \"change\".")
        return
    ids = {}
    if kind == "row" and "items" in base:
        R.err(path + "/bookPicture/items", "a row's shared picture holds only the view (turn, tilt, height ...)", "Each kind goes into its own frame: \"frames\": [{\"items\": [...], \"caption\": \"...\"}].")
    if "notes" in base:
        R.err(path + "/bookPicture/notes", "captions in the picture belong to a frame", "Move them into the frame they name something in.")
    if kind == "strip":
        its = base.get("items")
        if not isinstance(its, list) or not 1 <= len(its) <= 20:
            R.err(path + "/bookPicture/items", "a strip needs 1 to 20 props that its frames share", "Describe the thing once, as it is in the first frame.")
            return
        for i, it in enumerate(its):
            check_item(R, path + "/bookPicture/items/%d" % i, it, True)
            k = it.get("id") if isinstance(it, dict) else None
            if k is not None:
                if not isinstance(k, str) or not k or k in ids:
                    R.err(path + "/bookPicture/items/%d/id" % i, "ids are different, short names", "Such as \"disc\".")
                else:
                    ids[k] = it
    seen = {"step": {}, "drive": {}}
    for i, f in enumerate(frames):
        p = path + "/frames/%d" % i
        if not isinstance(f, dict):
            R.err(p, "should be an object {...}", "{\"caption\": \"...\"%s}" % (", \"change\": {...}" if kind == "strip" else ", \"items\": [...]"))
            continue
        for k in f:
            if k in VIEW_KEYS:
                R.err(p + "/" + k, "the frames of a %s share one %s" % (kind, "view, so that only what changes moves" if kind == "strip" else "view and one scale, so that they compare"), "Put %s into the box's bookPicture, for all frames." % k)
            elif k not in FRAME_KEYS[kind]:
                hint = "In a strip a frame says only what differs: change, add, remove." if k == "items" else "A row stands still: only a strip's frames can follow the machine." if k in ("step", "drive") else "A row's frames each have their own items." if k in ("change", "add", "remove") else "A %s's frame has: %s." % (kind, ", ".join(sorted(FRAME_KEYS[kind])))
                R.err(p + "/" + k, "a %s's frame has no %s" % (kind, k), hint)
        if kind == "row":
            if not isinstance(f.get("items"), list) or not f["items"]:
                R.err(p + "/items", "this frame shows nothing", "Give the kind it is about: \"items\": [{\"prop\": ...}].")
            continue
        ch = f.get("change", {})
        if not isinstance(ch, dict) or any(not isinstance(v, dict) for v in ch.values()):
            R.err(p + "/change", "should be {id: {what differs}}", "{\"disc\": {\"bend\": 1}}")
        else:
            for k, v in ch.items():
                if k not in ids:
                    R.err(p + "/change/" + str(k), "no prop of this strip has the id '%s'" % k, "Its ids: %s." % (", ".join(sorted(ids)) or "none; add \"id\" to the prop in bookPicture"))
                elif "prop" in v:
                    R.err(p + "/change/%s/prop" % k, "a strip shows one thing in changing states, so a prop cannot turn into another", "For kinds side by side use \"kind\": \"row\"; for a thing that comes or goes use add and remove.")
        rm = f.get("remove", [])
        if not isinstance(rm, list) or any(not isinstance(x, str) or x not in ids for x in rm):
            R.err(p + "/remove", "should be a list of ids of this strip's props", "Its ids: %s." % (", ".join(sorted(ids)) or "none"))
        if not isinstance(f.get("add", []), list):
            R.err(p + "/add", "should be a list of props", "[{\"prop\": \"flowArrow\", ...}]")
        if "step" in f and "drive" in f:
            R.err(p, "a frame follows a step or a setting of the control, not both", "Keep one.")
        if "step" in f and not (isinstance(f["step"], int) and not isinstance(f["step"], bool) and 1 <= f["step"] <= nsteps):
            R.err(p + "/step", "there is no step %r" % (f["step"],), "Steps count from 1 to %d." % nsteps)
        if "drive" in f and not (is_num(f["drive"]) and 0 <= f["drive"] <= 1):
            R.err(p + "/drive", "should be from 0 to 1", "The setting of the control this frame shows.")
        for k in ("step", "drive"):
            if k in f and isinstance(f[k], (int, float)):
                if f[k] in seen[k]:
                    R.err(p + "/" + k, "frame %d already goes to that %s" % (seen[k][f[k]] + 1, k), "Give each frame its own state, or leave the key out.")
                seen[k].setdefault(f[k], i)
    if len(R.errors) > n0:
        return
    w, pics = frame_width(n), frame_pics(b)
    for i, pic in enumerate(pics):
        p = path + "/frames/%d" % i
        if not pic["items"]:
            R.err(p, "nothing is left in this frame", "Remove less, or add what it shows.")
            continue
        if isinstance(pic.get("notes"), list) and len(pic["notes"]) > 2:
            R.err(p + "/notes", "at most 2 captions in a frame", "The sentence under the frame says the rest.")
        check_book(R, p, pic, round(w), pic["height"] if is_num(pic["height"]) else FRAME_H, width)
        if i and pic["items"] == pics[i - 1]["items"]:
            R.err(p, "frame %d draws the same picture as frame %d" % (i + 1, i), "Every frame shows a change: move, bend, fill, open or colour something, or leave the frame out.")
    if len(R.errors) > n0:
        return
    if kind == "row" and b.get("toScale", True):
        big = []
        for pic in pics:
            bx = [bounds(i, 0) for i in pic["items"] if i["prop"] not in HELPERS]
            big.append(max(max(q[3] for q in bx) - min(q[0] for q in bx), max(q[4] for q in bx) - min(q[1] for q in bx)))
        k = max(range(n), key=lambda i: big[i])
        for i in range(n):
            if big[i] < 0.22 * big[k]:
                R.err(path + "/frames/%d" % i, "at one scale this would be about %d px beside frame %d's %d px" % (round(w * 0.94 * big[i] / big[k]), k + 1, round(w * 0.94)),
                      "Compare things of like size, or write \"toScale\": false: each then fills its frame, and the page says that the row is not to scale.")


def check_item(R, ip, it, ids=False):
    if not isinstance(it, dict) or not isinstance(it.get("prop"), str):
        R.err(ip, "a picture's item should be {\"prop\": name, \"at\": [x, z], ...}", "See reference/library.md.")
        return
    name = it["prop"]
    spec = PROPS.get(name)
    if spec is None:
        import difflib
        near = difflib.get_close_matches(name, list(PROPS), 3, 0.5)
        R.err(ip + "/prop", "there is no prop '%s'" % name, ("Did you mean %s? " % " or ".join(near) if near else offer(name) + " ") + "Or put it together with \"made\" from simple solids.")
        return
    if "at" in it and not vec(it["at"], 2, 3):
        R.err(ip + "/at", "should be [x, z] or [x, height, z] in metres", "x runs to the right, z toward the reader; height starts at the table or the ground.")
    if "turn" in it and not is_num(it["turn"]):
        R.err(ip + "/turn", "should be degrees", "0 faces the reader; positive turns it to the right.")
    if "tip" in it and not vec(it["tip"], 2):
        R.err(ip + "/tip", "should be [forward, sideways] in degrees", "For example [20, 0].")
    if "scale" in it and not (is_num(it["scale"]) and 0.05 <= it["scale"] <= 20):
        R.err(ip + "/scale", "should be from 0.05 to 20", "Props already have their true size; leave scale out unless the picture needs one enlarged.")
    if "floor" in it and not isinstance(it["floor"], bool):
        R.err(ip + "/floor", "should be true or false", "true stands it on the floor below the table or counter.")
    ps = spec["params"]
    for k in it:
        if k == "id" and not ids:
            R.err(ip + "/id", "only the shared props of a strip have ids", "Leave it out.")
        elif k not in ps and k not in ITEM_KEYS and k != "id":
            R.err(ip + "/" + k, "prop '%s' has no key '%s'" % (name, k), "Its own keys: %s." % (", ".join(sorted(ps)) or "none"))
    for k in spec["required"]:
        if k not in it:
            R.err(ip + "/" + k, "prop '%s' needs '%s'" % (name, k), "Add it (%s)." % ps[k])
    for k, t in ps.items():
        if k not in it:
            continue
        v, kp = it[k], ip + "/" + k
        if t == "num":
            if not (is_num(v) and -200 <= v <= 200):
                R.err(kp, "should be a number", "Sizes are in metres, angles in degrees.")
        elif t in ("unit", "swing"):
            lo = 0 if t == "unit" else -1
            if not (is_num(v) and lo <= v <= 1):
                R.err(kp, "should be from %d to 1, got %r" % (lo, v), "It says how far %s." % PROPS[name]["about"].split(": ")[-1])
        elif t == "int":
            if not (isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 200) or (k == "skin" and v not in (1, 2, 3, 4)):
                R.err(kp, "should be a whole number" + (" from 1 to 4" if k == "skin" else ""), "See reference/library.md.")
        elif t == "bool":
            if not isinstance(v, bool):
                R.err(kp, "should be true or false", "Write true or false.")
        elif t in ("color", "color|bool"):
            if not (color_ok(v) or v is True and k in ("coat", "apron", "dress", "pack", "gloves") or t == "color|bool" and isinstance(v, bool)):
                R.err(kp, "unknown colour %r" % (v,), "Use a named paint (%s ...) or #rrggbb." % ", ".join(LIB["paints"][:8]))
        elif t == "point3":
            if not vec(v, 3):
                R.err(kp, "should be a point [x, height, z] in metres", "Measured from the prop's own foot point.")
        elif t == "points3":
            if not (isinstance(v, list) and 2 <= len(v) <= 40 and all(vec(p, 3) for p in v)):
                R.err(kp, "should be 2 to 40 points [x, height, z]", "Write [[x, y, z], [x, y, z], ...].")
        elif t.startswith("enum:"):
            opts = t[5:].split("|")
            if v not in opts:
                R.err(kp, "should be one of %s, got %r" % (", ".join(opts), v), "Pick one of those.")
        elif t == "solids":
            check_solids(R, kp, v)
        elif t in ("parts", "partPaints", "partMoves"):
            known = SUBJECT.get("moves" if t == "partMoves" else "parts") or set()
            ok = isinstance(v, list) if t == "parts" else isinstance(v, dict)
            if not ok:
                R.err(kp, "should be a list of part ids" if t == "parts" else "should be {part id: %s}" % ("colour" if t == "partPaints" else "0 to 1"), {"parts": "[\"motor\"]", "partPaints": "{\"impeller\": \"yellow\"}", "partMoves": "{\"lid\": 1}"}[t])
                continue
            for q in v:
                if not isinstance(q, str) or q not in known:
                    R.err(kp + ("" if t == "parts" else "/" + str(q)), "%r is not %s of this machine" % (q, "a moving part" if t == "partMoves" else "a part"), "Its %sparts: %s." % ("moving " if t == "partMoves" else "", ", ".join(sorted(known)) or "none"))
                elif t == "partPaints" and not color_ok(v[q]):
                    R.err(kp + "/" + q, "unknown colour %r" % (v[q],), "Use a named paint or #rrggbb.")
                elif t == "partMoves" and not (is_num(v[q]) and 0 <= v[q] <= 1):
                    R.err(kp + "/" + q, "should be from 0 (one position) to 1 (the other)", "As in the part's own move.")
        elif t == "angle":
            if not SUBJECT.get("cycle"):
                R.err(kp, "this machine has no crank to turn", "Only a machine with links and a cycle can be drawn at a crank angle; leave it out.")
            elif not (is_num(v) and 0 <= v <= SUBJECT["cycle"]):
                R.err(kp, "should be a crank angle from 0 to %d" % SUBJECT["cycle"], "0 is top dead centre at the start of the cycle, as in steps[].crank.")
        elif t == "fills":
            for j, f in enumerate(v if isinstance(v, list) else [None]):
                fp = kp + "/%d" % j
                rad = lambda x: (is_num(x) and x >= 0) or (isinstance(x, str) and x in SUBJECT.get("walls", ())) or (isinstance(x, list) and len(x) >= 2 and all(vec(q, 2) for q in x))
                if not (isinstance(f, dict) and set(f) <= {"from", "to", "outer", "inner", "color", "layer"} and is_num(f.get("from")) and is_num(f.get("to")) and f["from"] < f["to"] and rad(f.get("outer")) and rad(f.get("inner", 0))):
                    R.err(fp, "should be {from, to, outer} along the axis", "outer (and inner) is a radius, a wall's name or [[s, r], ...]; color and layer (whose cut opens it) if needed.")
                    continue
                if "color" in f and not color_ok(f["color"]):
                    R.err(fp + "/color", "unknown colour %r" % (f["color"],), "Use a named paint or #rrggbb.")
                if "layer" in f and f["layer"] not in SUBJECT.get("layers", ()):
                    R.err(fp + "/layer", "there is no cut layer %r" % (f["layer"],), "One of: %s." % ", ".join(sorted(SUBJECT.get("layers", ()))))
        elif t == "machineArrows":
            for j, f in enumerate(v if isinstance(v, list) else [None]):
                if not (isinstance(f, dict) and set(f) <= {"points", "width", "color", "tail", "face"} and isinstance(f.get("points"), list) and 2 <= len(f["points"]) <= 12 and all(vec(q, 2, 3) for q in f["points"])
                        and (f.get("width") is None or is_num(f["width"]) and f["width"] > 0) and ("color" not in f or color_ok(f["color"])) and isinstance(f.get("tail", True), bool) and ("face" not in f or vec(f["face"], 3))):
                    R.err(kp + "/%d" % j, "should be {points: [[r, s, phi], ...]} in the machine's own units", "The same points as labels and flows use; width, color and tail if needed.")


def check_solids(R, path, sol):
    if isinstance(sol, list) and len(sol) > 80:
        R.err(path, "%d solids, and one made thing has at most 80" % len(sol), "Take away %d: small like pieces (grains, bristles, studs) read as well with fewer, larger ones." % (len(sol) - 80))
        return
    if not isinstance(sol, list) or not sol:
        R.err(path, "should be a list of 1 to 80 solids", "[{\"shape\": \"box\", \"size\": [0.3, 0.2, 0.2], \"at\": [0, 0.1, 0], \"color\": \"red\"}]")
        return
    for i, q in enumerate(sol):
        p = path + "/%d" % i
        if not isinstance(q, dict) or q.get("shape") not in SOLIDS:
            R.err(p + "/shape", "a solid's shape is one of %s" % ", ".join(SOLIDS), "Pick one.")
            continue
        for k in q:
            if k not in SOLID_KEYS:
                R.err(p + "/" + k, "unknown key", "A solid takes %s." % ", ".join(sorted(SOLID_KEYS)))
        for k in SOLIDS[q["shape"]]:
            if k not in q:
                R.err(p + "/" + k, "a %s needs '%s'" % (q["shape"], k), "See reference/library.md.")
        n = SIZES.get(q["shape"])
        if n and "size" in q and not (vec(q["size"], *(n if isinstance(n, tuple) else (n,))) and all(x > 0 for x in q["size"])):
            R.err(p + "/size", "a %s's size is %s positive numbers" % (q["shape"], {"box": "3 [width, height, depth]", "cylinder": "2 or 3 [radius, height, top radius]", "ball": "1 to 3 [radius across, up, deep]", "ring": "2 [radius, thickness]"}[q["shape"]]), "In metres.")
        for k, m in (("profile", 2), ("outline", 2), ("points", 3)):
            if k in q and not (isinstance(q[k], list) and 2 <= len(q[k]) <= 80 and all(vec(z, m) for z in q[k])):
                R.err(p + "/" + k, "should be a list of points with %d numbers each" % m, "At least two points" + (" [radius, height] from the bottom up." if k == "profile" else "."))
        if "radii" in q and not (isinstance(q["radii"], list) and len(q["radii"]) >= 2 and all((is_num(z) and z > 0) or (vec(z, 2) and min(z) > 0) for z in q["radii"])):
            R.err(p + "/radii", "should be a radius, or [across, deep], for each point", "For example [0.03, 0.02].")
        if "thickness" in q and not (is_num(q["thickness"]) and q["thickness"] > 0):
            R.err(p + "/thickness", "should be a positive number", "In metres.")
        for k in ("at", "rot"):
            if k in q and not vec(q[k], 3):
                R.err(p + "/" + k, "should be three numbers", "at in metres [x, height, z]; rot in degrees.")
        for k in ("color", "color2"):
            if k in q and not color_ok(q[k]):
                R.err(p + "/" + k, "unknown colour %r" % (q[k],), "Use a named paint or #rrggbb.")
        for k in ("round", "patternSize"):
            if k in q and not (is_num(q[k]) and q[k] >= 0):
                R.err(p + "/" + k, "should be a number from 0", "In metres.")
        if "smooth" in q and not isinstance(q["smooth"], bool):
            R.err(p + "/smooth", "should be true or false", "Write true or false.")
        if "surface" in q and q["surface"] not in LIB["surfaces"]:
            R.err(p + "/surface", "unknown surface %r" % (q["surface"],), "Use one of %s." % ", ".join(LIB["surfaces"]))
        if "pattern" in q and q["pattern"] not in LIB["patterns"]:
            R.err(p + "/pattern", "unknown pattern %r" % (q["pattern"],), "Use one of %s." % ", ".join(LIB["patterns"]))


# ---------------- does the picture make sense? ----------------
def bounds(it, drop):
    """a rough box round a prop: [x0, y0, z0, x1, y1, z1] in metres"""
    a = it.get("at") or [0, 0]
    a = [a[0], 0, a[1]] if len(a) == 2 else list(a)
    if it.get("floor"):
        a[1] -= drop
    k = it.get("scale", 1)
    pts = it.get("points")
    if it["prop"] == "made":
        q = []
        for s in it["solids"]:
            c = s.get("at", [0, 0, 0])
            z = s.get("size") or []
            if s["shape"] == "box":
                e = [z[0] / 2, z[1] / 2, z[2] / 2]
            elif s["shape"] == "cylinder":
                e, c = [max(z[0], z[-1] if len(z) == 3 else 0), z[1] / 2, max(z[0], z[-1] if len(z) == 3 else 0)], [c[0], c[1] + z[1] / 2, c[2]]
            elif s["shape"] == "ball":
                e = (z * 3)[:3] if len(z) == 1 else [z[0], z[1], z[-1] if len(z) == 3 else z[0]]
            elif s["shape"] == "ring":
                e = [z[0] + z[1]] * 3
            else:
                ps = s.get("points") or [[p[0], p[1], 0] for p in s.get("outline") or s.get("profile")]
                q += [[c[j] + p[j] for j in range(3)] for p in ps]
                continue
            q += [[c[j] - e[j] for j in range(3)], [c[j] + e[j] for j in range(3)]]
        lo, hi = [min(p[j] for p in q) for j in range(3)], [max(p[j] for p in q) for j in range(3)]
    elif pts:
        r = it.get("radius", it.get("spread", 0.05))
        lo, hi = [min(p[j] for p in pts) - r for j in range(3)], [max(p[j] for p in pts) + r for j in range(3)]
    else:
        z = list(PROPS[it["prop"]]["size"] or [1, 1, 1])
        if it["prop"] == "machine":
            z = [q * (it.get("size") or 1) for q in SUBJECT.get("size") or z]
        if is_num(it.get("tall")):
            f = it["tall"] / z[1]
            z = [z[0] * f, z[1] * f, z[2] * f] if it["prop"] in ("tree", "waterTower", "windTurbine", "mountain") else [z[0], it["tall"], z[2]]
        for j, n in ((0, "width"), (2, "depth")):
            if is_num(it.get(n)):
                z[j] = it[n]
        lo, hi = [-z[0] / 2, 0, -z[2] / 2], [z[0] / 2, z[1], z[2] / 2]
        if it["prop"] == "wellSection":
            lo[1], hi[1] = -(it.get("deep") or 9), 1.3
        if it["prop"] in ("trumpet", "baton", "bonnet", "hailstone"):
            lo[1], hi[1] = -z[1] / 2, z[1] / 2
        if "tip" in it:
            m = max(z)
            lo, hi = [-m, -m * 0.4, -m], [m, m, m]
    if it.get("turn"):
        t = math.radians(it["turn"])
        c, s = abs(math.cos(t)), abs(math.sin(t))
        mx, mz, ex, ez = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2, (hi[0] - lo[0]) / 2, (hi[2] - lo[2]) / 2
        cx, cz = mx * math.cos(t) + mz * math.sin(t), -mx * math.sin(t) + mz * math.cos(t)
        fx, fz = ex * c + ez * s, ex * s + ez * c
        lo, hi = [cx - fx, lo[1], cz - fz], [cx + fx, hi[1], cz + fz]
    return [a[j] + lo[j] * k for j in range(3)] + [a[j] + hi[j] * k for j in range(3)]


def sense(R, path, pic, surface, w):
    items = pic["items"]
    bx = [bounds(i, surface) for i in items]
    real = [b for i, b in zip(items, bx) if i["prop"] not in HELPERS]
    far = [(b, i["prop"]) for i, b in zip(items, bx) if i["prop"] in ("arrow", "flowArrow", "wind") and isinstance(i.get("points"), list)]
    if far and "zoom" not in pic and path.endswith("bookPicture"):       # the page frames the arrows too
        size = lambda B, k: max(b[k + 3] for b in B) - min(b[k] for b in B)
        part = [size(real, k) / max(size(real + [b for b, _ in far], k), 1e-6) for k in (0, 1)]
        if max(part) < 0.55 and part[0] * part[1] < 0.2:
            lo, hi = [min(b[k] for b in real) for k in (0, 1)], [max(b[k + 3] for b in real) for k in (0, 1)]
            R.warn(path + "/items", "the %s reaches so far out that the thing itself fills only about %d%% of the picture's width" % (far[0][1], round(100 * part[0])),
                   "Bring it close: the thing stands from x = %.2g to %.2g and is %.2g high; let the arrow begin at it and be no longer than half of it." % (lo[0], hi[0], hi[1] - lo[1]))
    span = max(max(b[3] for b in real) - min(b[0] for b in real), max(b[4] for b in real) - min(b[1] for b in real), 1e-6)
    for i, (it, b) in enumerate(zip(items, bx)):
        ip = path + "/items/%d" % i
        if it["prop"] in FREE:
            continue
        ground = -surface if it.get("floor") else 0
        tol = 0.04 * max(b[4] - b[1], b[3] - b[0]) + 0.02
        if b[1] > ground + tol and pic.get("set") != "air":
            held = False
            for j, (o, q) in enumerate(zip(items, bx)):
                if j == i or o["prop"] in HELPERS:
                    continue
                reach = 0.55 * o.get("scale", 1) if o["prop"] in HOLDS else tol
                if all(b[k] - reach <= q[k + 3] and q[k] - reach <= b[k + 3] for k in range(3)):
                    held = True
                    break
            if not held:
                R.err(ip + "/at", "the %s hangs in the air: nothing is under it and nobody holds it" % it["prop"],
                      "Stand it on the ground (leave the height out), put a table under it, or move it to a hand.")
        if (b[4] - b[1]) / span < 0.035 and (b[3] - b[0]) / span < 0.05:
            R.warn(ip, "the %s would be only a few pixels large beside the rest of the picture" % it["prop"],
                   "Props have their true sizes. Choose things of like size, bring this one to the front, or enlarge it with \"scale\".")
