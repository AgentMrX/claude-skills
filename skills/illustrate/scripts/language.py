"""What a page's language changes. The page's own words (buttons, headings, hints) come from assets/runtime/words.json, one table for
each language; for any other language the subject file brings them (`meta.words`), and what it leaves out stays English. The checks of the texts ask here how long a text is, how wide its letters
are and where its lines may break, since not every language has spaces, capitals or English words. One language at a time: the one of
the file that is being checked (use).
"""
import json
import pathlib
import re
import sys
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
TABLE = json.loads((HERE.parent / "assets" / "runtime" / "words.json").read_text(encoding="utf-8"))
METRICS = json.loads((HERE / "cabin-metrics.json").read_text(encoding="utf-8"))
CODE = re.compile(r"^[a-z]{2,3}(-[A-Z][a-z]{3})?(-[A-Z]{2})?$")
NOW = {"code": "en", "file": {}, "words": TABLE["en"]}
DASHES = ("ru", "uk", "be", "bg", "mk", "sr")        # where a long dash stands for "is": grammar, not a matter of taste
OTHER_HAN = ("zh-Hant", "zh-TW", "zh-HK", "zh-MO")        # written in other characters than the table for zh
RIGHT_TO_LEFT = ("ar", "fa", "he", "ur", "ps", "sd", "ug", "yi", "dv", "ckb")
# what a language that brings its own words need not say: these read well enough without a word, or as another of its words
PLAIN = {"nameEnd": ". ", "percent": "{n}%", "factOf": "{i} / {n}", "step": "{n}: {name}", "between": "{a} - {b}", "closeUp": "{name}"}
AS = {"hintTouch": "hintMouse", "turnTouch": "turnMouse", "backTouch": "backMouse", "percentSaid": "percent", "closeUpAny": "cutaway"}


def any_letter():
    """what a script prints is UTF-8, wherever it goes: a file or a pipe on Windows else takes the letters of one old code page only,
    and the first other one stops the script. Every script calls this before it prints"""
    for out in (sys.stdout, sys.stderr):
        if hasattr(out, "reconfigure"):
            out.reconfigure(encoding="utf-8", errors="replace")


def code_of(d):
    meta = d.get("meta") if isinstance(d, dict) else None
    c = meta.get("language", "en") if isinstance(meta, dict) else "en"
    return c if isinstance(c, str) and CODE.match(c) else "en"


def use(d):
    NOW.update(code=code_of(d), file=d if isinstance(d, dict) else {}, words=words_of(d))


def base(code=None):
    return (code or NOW["code"]).split("-")[0]


def english():
    return base() == "en"


def to_left(code):
    return base(code) in RIGHT_TO_LEFT


def shipped(code):
    """the table of this language, or None"""
    return None if code.startswith(OTHER_HAN) else TABLE.get(base(code))


def words_of(d):
    """the page's own words: of the table for its language, with what the file says otherwise; without a table, the file's, and
    English for what it leaves out"""
    code, meta = code_of(d), d.get("meta") if isinstance(d, dict) and isinstance(d.get("meta"), dict) else {}
    own = {k: v for k, v in meta["words"].items() if k in TABLE["en"] and isinstance(v, str) and v.strip()} if isinstance(meta.get("words"), dict) else {}
    have = shipped(code)
    if have is None and own:
        own = {**PLAIN, **own}
        own = {**{k: own[v] for k, v in AS.items() if v in own}, **own}
    return {**(have or TABLE["en"]), **own}


def word(key, **v):
    t = NOW["words"][key]
    for k, x in v.items():
        t = t.replace("{%s}" % k, str(x))
    return t


def thing(d):
    """what is drawn, in English: the title, or on a page in another language `english`. The rules about subjects read English"""
    meta = d.get("meta") if isinstance(d.get("meta"), dict) else {}
    return str(meta.get("title", "") if base(code_of(d)) == "en" else meta.get("english", ""))


def lower(t):
    """small letters by the rules of the language: in Turkish the capital of i has its dot, and I without one is that of \u0131"""
    if base() in ("tr", "az"):
        t = t.replace("\u0130", "i").replace("I", "\u0131")
    return t.lower()


# ---------------- how long, how wide, and where a line may break ----------------
HAN, KANA = "\u3400-\u4dbf\u4e00-\u9fff\u3005\uf900-\ufaff", "\u3041-\u3096\u30a1-\u30fa\u30fc"
WIDE = re.compile("[%s%s\u3000-\u303f\uff01-\uff60\uac00-\ud7a3]" % (HAN, KANA))
LOOSE = re.compile("[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff]")      # Thai, Lao, Burmese and Khmer: no spaces either; about four letters make a word
CLOSING = set("\u3001\u3002\uff0c\uff0e\uff1a\uff1b\uff01\uff1f\u300d\u300f\uff09\u3011\u300b\u3009\u201d\u2019%\uff05\u30fc\u3005\u3041\u3043\u3045\u3047\u3049\u3063\u3083\u3085\u3087\u30a1\u30a3\u30a5\u30a7\u30a9\u30c3\u30e3\u30e5\u30e7,.:;!?)")
OPENING = set("\u300c\u300e\uff08\u3010\u300a\u3008\u201c\u2018(")


def count(t):
    """how many words a text has. Where words stand without spaces two Han characters count as one, and so do three kana: about
    what one English word takes in Chinese and in Japanese"""
    han, kana = len(re.findall("[%s]" % HAN, t)), len(re.findall("[%s]" % KANA, t))
    loose = sum(unicodedata.category(c) != "Mn" for c in LOOSE.findall(t))
    rest = LOOSE.sub(" ", re.sub("[%s%s]" % (HAN, KANA), " ", t)) if han or kana or loose else t
    return len([w for w in rest.split() if re.search(r"[^\W_]", w)]) + -(-(3 * han + 2 * kana) // 6) + -(-loose // 4)


def first(t, n):
    """a text cut to its first n words, by the same measure"""
    if not WIDE.search(t) and not LOOSE.search(t):
        return " ".join(t.split()[:n])
    return next((t[:k] for k in range(len(t), 0, -1) if count(t[:k]) <= n), t)


def advance(c):
    """the width of a letter that the page's font does not hold, in ems: it comes in a font of the reader's computer, so this is
    a careful guess, on the wide side"""
    if c in METRICS["elsewhere"]:
        return METRICS["elsewhere"][c]
    return 1 if WIDE.match(c) else 0 if unicodedata.category(c) in ("Mn", "Cf") else 0.55 if "\u0590" <= c < "\u0800" else 0.62


def pieces(t):
    """the pieces that a line may break between: [(piece, does a space stand before it?)]"""
    out = []
    for w in t.split():
        if not WIDE.search(w) and not LOOSE.search(w):
            out.append((w, True))
            continue
        new, hold = True, ""
        for i, c in enumerate(w):
            if c in OPENING and not hold:
                hold = c
                continue
            alone = WIDE.match(c) or c in OPENING or LOOSE.match(c) and unicodedata.category(c) != "Mn"
            follows = i and not hold and (c in CLOSING or not alone and (not WIDE.match(w[i - 1]) or unicodedata.category(c) == "Mn"))
            if follows and not new:
                out[-1] = (out[-1][0] + c, out[-1][1])
            else:
                out.append((hold + c, new))
            new, hold = False, ""
        if hold:
            out.append((hold, new))
    return out


def sentences(t):
    """how many sentences a text has"""
    if english():
        return len(re.findall(r"[.!?](\s|$)", t))
    t = re.sub(r"\b(\d{1,2}|[^\W\d_])\.(?=\s)", r"\1", t)        # "im 19. Jahrhundert", "19. y\u00fczy\u0131lda", "z. B.": no sentence ends there
    return len(re.findall("[.!?\u0964\u061f\u06d4](?:\\s|$)|[\u3002\uff01\uff1f]+(?![\u300d\u300f\uff09\u201d])", t))


def names_it(title, text):
    """does the text speak of what the title names? By the beginnings of its words: many languages change their ends"""
    text = lower(text)
    title = lower(title)
    if WIDE.search(title) or LOOSE.search(title):
        return any(title[i:i + 2] in text for i in range(len(title) - 1))
    return any(w[:max(3, len(w) - 3)] in text for w in re.findall(r"[^\s\W\d_][^\s.,:;!?()]{2,}", title))


def speaks_of(cap):
    """the parts and shapes that a caption names, as the words of their ids, in the order of the caption"""
    d, said, got = NOW["file"], lower(cap), []
    if WIDE.search(said) or LOOSE.search(said):
        at = said.find
    else:
        toks = re.findall(r"[^\s.,:;!?()\u0964\u060c\u061f]+", said)

        def at(name):
            where = [next((i for i, t in enumerate(toks) if t.startswith(w[:max(3, len(w) - 2)])), -1) for w in name.split()]
            return min(where) if where and min(where) >= 0 else -1
    for p in d.get("parts") or []:
        if isinstance(p, dict) and isinstance(p.get("id"), str) and isinstance(p.get("name"), str) and p["name"].strip():
            got.append((at(lower(p["name"])), p["id"]))
    for n in d.get("names") or []:
        if isinstance(n, dict) and isinstance(n.get("name"), str) and isinstance(n.get("shape"), str) and n["name"].strip():
            got.append((at(lower(n["name"])), n["shape"]))
    return [re.sub(r"[-_]|(?<=[a-z])(?=[A-Z])", " ", k) for i, k in sorted(got, key=lambda q: q[0]) if i >= 0]


# ---------------- what is said of a page in another language ----------------
def shown(d):
    """every text of the file that a reader sees or hears: [(path, text)]. Quotes and the names of sources stay in their own language"""
    out = []

    def put(path, v):
        if isinstance(v, str) and v.strip():
            out.append((path, v))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                put("%s/%d" % (path, i), x)

    def take(path, o, *keys):
        for k in keys:
            if isinstance(o, dict) and k in o:
                put("%s/%s" % (path, k), o[k])
    rows = lambda k, o=d, at="": [("%s%s/%d" % (at, k, i), x) for i, x in enumerate(o.get(k) or []) if isinstance(x, dict)] if isinstance(o, dict) and isinstance(o.get(k), list) else []
    take("meta", d.get("meta"), "title", "intro", "opening", "offCaption", "drawingLabel")
    mo = d.get("motion") if isinstance(d.get("motion"), dict) else {}
    take("motion/drive", mo.get("drive"), "name", "labels")
    pos = mo.get("position")
    take("motion/position", pos, "name")
    if isinstance(pos, dict):
        for i, s in enumerate(pos.get("stops") or [] if isinstance(pos.get("stops"), list) else []):
            put("motion/position/stops/%d" % i, s[0] if isinstance(s, list) and s else s)
    for p, x in rows("gauges", mo, "motion/"):
        take(p, x, "name", "words")
    told = {q.get("part") for k in ("labels", "names") for _, q in rows(k)}
    for p, x in rows("parts"):
        if x.get("id") in told:
            take(p, x, "name")
    for k, keys in (("systems", ("name",)), ("labels", ("text",)), ("names", ("name",)), ("steps", ("name", "caption"))):
        for p, x in rows(k):
            take(p, x, *keys)
            if k == "steps":
                take(p + "/lens", x.get("lens"), "caption")
    for k in ("opening", "off"):
        take("lens/" + k, (d.get("lens") or {}).get(k) if isinstance(d.get("lens"), dict) else None, "caption")
    for k in ("boxes", "facts"):
        for p, x in rows(k):
            take(p, x, "title", "captions", "text")
            for q, f in [(p, x)] + rows("frames", x, p + "/"):
                take(q, f, *(("caption",) if f is not x else ()))
                for r, n in rows("notes", f, q + "/") + rows("notes", f.get("bookPicture"), q + "/bookPicture/"):
                    take(r, n, "text")
    put("simplified", d.get("simplified"))
    k = d.get("likeness")
    for p, x in rows("proportions", k, "likeness/"):
        take(p, x, "what")
    for p, x in rows("credits"):
        take(p, x, "what")
    return out


def needed(d):
    """the words that this very page shows, and that a language without a table has to bring"""
    mo = d.get("motion") if isinstance(d.get("motion"), dict) else {}
    dr, meta, k = mo.get("drive"), d.get("meta") or {}, d.get("likeness")
    boxes = [b for b in d.get("boxes") or [] if isinstance(b, dict)] if isinstance(d.get("boxes"), list) else []
    facts = [f for f in d["facts"] if isinstance(f, dict)] if isinstance(d.get("facts"), list) else []
    frames = [f for b in boxes for f in (b.get("frames") if isinstance(b.get("frames"), list) else []) if isinstance(f, dict)]
    kinds = {f.get("kind", "fun") for f in facts}
    lever = isinstance(dr, dict) and not mo.get("position")
    when = {"didYouKnow": "fun" in kinds, "goodToKnow": "info" in kinds, "facts": bool(facts), "source": bool(facts), "simplifies": bool(d.get("simplified")), "proportions": isinstance(k, dict) and bool(k.get("proportions")),
            "creditsTitle": bool(d.get("credits")), "credit": bool(d.get("credits")), "colours": bool(d.get("systems")), "showStep": any("step" in f for f in frames), "setControl": any("drive" in f for f in frames),
            "notToScale": any(b.get("toScale") is False for b in boxes), "off": lever and not dr.get("labels"), "idle": lever and not dr.get("labels") and dr.get("kind") != "switch", "full": lever and not dr.get("labels"),
            "opening": not meta.get("opening"), "offCaption": lever and not meta.get("offCaption")}
    return [k for k in TABLE["en"] if k not in PLAIN and k not in AS and when.get(k, True)]


def check_words(R, meta, width):
    """the words that the file brings itself: known ones, with what stands in braces, and not too wide for their place"""
    own = meta.get("words")
    if own is None:
        return
    if not isinstance(own, dict):
        R.err("meta/words", "words is an object of the page's own words", "{\"play\": \"...\", \"pause\": \"...\"}: a NOTE of the build lists the ones that a language needs.")
        return
    for k, v in own.items():
        if k not in TABLE["en"]:
            R.err("meta/words/" + str(k), "the page has no word called '%s'" % k, "It has: %s." % ", ".join(TABLE["en"]))
        elif not isinstance(v, str) or not v.strip() or "<" in v or ">" in v:
            R.err("meta/words/" + k, "should be plain text", "In English it is \"%s\"." % TABLE["en"][k])
        elif set(re.findall(r"\{\w+\}", v)) != set(re.findall(r"\{\w+\}", TABLE["en"][k])):
            R.err("meta/words/" + k, "it should hold %s, and nothing else in braces" % (" and ".join(re.findall(r"\{\w+\}", TABLE["en"][k])) or "no {braces}"), "The page puts its numbers and names there. In English it is \"%s\"." % TABLE["en"][k])
    if not R.errors:
        for keys, room, w in crowded(words_of({"meta": meta}), width):
            if set(keys) & set(own):
                R.warn("meta/words/" + keys[0], "%s %s %d px wide, and there is room for %d" % (" and ".join("'%s'" % k for k in keys), "are together" if len(keys) > 1 else "is", w, room), "Use shorter words there.")


def crowded(W, width):
    """the words that run out of their places: [(keys, room, width)]. width(text, size, bold) measures"""
    n = lambda k, size, bold=False: width(re.sub(r"\{n\}", "100", W[k]), size, bold)
    out = [(["closed", "seeThrough", "open"], 230, n("cutaway", 14, True) + 10 + n("closed", 12) + n("seeThrough", 12) + n("open", 12) + 12), (["resetView", "sources"], 230, n("resetView", 13) + n("sources", 13) + 14),
           (["didYouKnow"], 156, n("didYouKnow", 14, True)), (["goodToKnow"], 156, n("goodToKnow", 14, True)), (["opening"], 600, n("opening", 15)), (["offCaption"], 600, n("offCaption", 15)), (["hintMouse"], 230, n("hintMouse", 12)), (["hintTouch"], 230, n("hintTouch", 12)),
           (["turnMouse"], 230, n("turnMouse", 12)), (["turnTouch"], 230, n("turnTouch", 12)), (["backMouse"], 230, n("backMouse", 12)), (["backTouch"], 230, n("backTouch", 12)), (["off"], 52, n("off", 12)), (["idle"], 52, n("idle", 12)), (["full"], 52, n("full", 12))]
    return [q for q in out if q[2] > q[1]]


LETTERS = {"zh": "[%s]" % HAN, "ja": "[%s%s]" % (HAN, KANA), "hi": "[\u0900-\u097f]", "ru": "[\u0400-\u04ff]"}
LEFT = {"off", "on", "low", "high", "full", "idle", "open", "closed", "speed", "switch", "power", "flow", "pressure", "free", "pressed", "engine speed", "electricity"}       # what a starter's control and gauges are called


def check(R, d):
    """what a page in another language than English still needs, and what the build could not look at"""
    code, meta = NOW["code"], d.get("meta") if isinstance(d.get("meta"), dict) else {}
    if english():
        if "english" in meta:
            R.err("meta/english", "`english` is for a page in another language; here the title says what is drawn", "Leave it out.")
        return
    if not isinstance(meta.get("english"), str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 -]{1,40}", meta["english"].strip()):
        R.err("meta/english", "a page in another language says in English what is drawn", "Write its plain name, for example \"english\": \"kettle\". It is not shown: the rules about what can be drawn, and how, go by it.")
    T = shown(d)
    script = LETTERS.get(base())
    for path, t in T:
        if re.search(r"\b[Tt]he\b", t) or t.strip().lower() in LEFT or script and re.search(r"[A-Za-z]{4}", t) and not re.search(script, t):
            R.warn(path, "\"%s\" is still in English" % (t if len(t) < 50 else t[:46] + " ..."), "Write it in the language of the page. Only quotes and the names of sources keep their own.")
    for i, p in enumerate((d.get("likeness") or {}).get("proportions") or [] if isinstance(d.get("likeness"), dict) and isinstance(d["likeness"].get("proportions"), list) else []):
        if isinstance(p, dict) and "measure" in p and "what" not in p:
            R.warn("likeness/proportions/%d" % i, "the list of sources would name this proportion in English", "Say in \"what\" what is compared, in the language of the page.")
    if shipped(code) is None:
        own = meta.get("words") if isinstance(meta.get("words"), dict) else {}
        left = {k: TABLE["en"][k] for k in needed(d) if k not in own}
        if left:
            R.notes.append("language: the page's own words (its buttons, headings and hints) are still in English, %d of them. Write them in '%s' into meta, as a children's reference book in that language would say them, and keep what stands in {braces}: \"words\": %s" % (
                len(left), code, json.dumps(left, ensure_ascii=False)))
    if to_left(code):
        R.notes.append("language: the texts read from right to left; the places of the title, the labels, the boxes and the controls are those of every page")
    other = sorted({c for _, t in T for c in t if c not in METRICS["advances"] and not c.isspace() and c != "\u00ad"})
    if other:
        R.notes.append("language: %d of its letters (%s%s) are not in the page's font; they come in a font of the reader's computer, and their width here is an estimate" % (len(other), " ".join(other[:6]), " ..." if len(other) > 6 else ""))
    R.notes.append("language: the checks that read English sentences (a dull box, whether a picture shows what its words tell, what a caption promises) say nothing about this page: read it through yourself, as a reader of that language")


# figures with a unit, and magnitudes in words, in the languages that have a table
UNITS = {"de": r"U/min|Grad|Umdrehungen|Tonnen?|Liter|PS|Stundenkilometer|Prozent", "tr": r"d/dk|devir|derece|ton|litre|beygir", "es": r"grados|toneladas?|litros?|vatios|voltios|CV", "pt": r"graus|toneladas?|litros?|watts|volts|cv",
         "fr": r"tr/min|degrés|tonnes?|litres?|watts|volts|ch", "ru": r"об/мин|км/ч|км|кг|мм|см|м|кВт|Вт|В|градусов|литров|тонн",
         "zh": r"转|度|摄氏度|公里|公斤|千克|米|厘米|毫米|瓦|伏|升|吨", "ja": r"度|キロ|メートル|センチ|ミリ|ワット|ボルト|リットル|トン|回転", "hi": r"डिग्री|किलोमीटर|किलो|मीटर|लीटर|वाट|वोल्ट|टन"}
MANY = {"de": r"\b(?:hunderte|tausende|millionen|milliarden|dutzende)\b|\b(?:hundert|tausend|millionen)mal (?:pro|in der)\b", "tr": r"\b(?:yüzlerce|binlerce|milyonlarca|milyarlarca|onlarca)\b", "es": r"\b(?:cientos|miles|millones|decenas) de\b", "pt": r"\b(?:centenas|milhares|milhões|dezenas) de\b",
        "fr": r"\b(?:centaines|milliers|millions|milliards|dizaines) de\b", "ru": r"\b(?:сотни|тысячи|миллионы|десятки)\b", "zh": r"(?:成百|上百|成千|上千|数千|成千上万|上万|数百万)", "ja": r"(?:何百|何千|何万|数百|数千|数万)", "hi": r"(?:सैकड़ों|हज़ारों|लाखों|करोड़ों)"}


def unit_in(t):
    k = base()
    if k not in UNITS:
        return None
    u = r"\d[\d.,]*[\s\u00a0]?(?:%s)" % UNITS[k]
    return re.search(u if k in ("zh", "ja") else r"\b%s(?![^\W\d_])" % u, t) or (re.search(r"%\d+", t) if k == "tr" else None)


def many_in(t):
    k = base()
    return re.search(MANY[k], t, re.I) if k in MANY else None
