"""Measures of the human body from published studies (reference/measures.json), each with its page and that page's own words.

    py scripts/measures.py knee                      what is known of one structure: the range of each measure, and its sources
    py scripts/measures.py                           the structures there are
    py scripts/quotes.py reference/measures.json     look every quote of the table up on its page (needs the network)
    py scripts/measures.py --credits                 write reference/measures-credits.md anew from the table

The build holds a drawing against them: how far a joint swings, and the shares of the pieces that the file names under
`likeness.proportions` with a `measure`. Python standard library only."""
import json
import math
import pathlib
import re
import sys

sys.dont_write_bytecode = True
import language as LA  # noqa: E402

FILE = pathlib.Path(__file__).resolve().parent.parent / "reference" / "measures.json"
AS = {"sd": "mean less and plus one standard deviation", "means": "lowest to highest mean", "all": "least to greatest found", "2sd": "mean less and plus two standard deviations"}
TABLE = {}
NOW = {}            # of the subject in hand, read from the file as it is written: {structure, swings, thick, given}
SAID = {"high": "length", "wide": "width", "deep": "thickness"}


def table():
    if not TABLE:
        TABLE.update(json.loads(FILE.read_text(encoding="utf-8")))
    return TABLE


def rows(name):
    return {m["name"]: m for m in table()["structures"][name]["measures"]}


def called(text):
    """the structure that a title or a request names, or None. An artificial knee and a horse's knee are none of the table's"""
    import mech
    import start
    t = mech.heads(text)
    if start.by_hand(t) is not None:
        return None
    return next((k for k, v in table()["structures"].items() if re.fullmatch(r"(?:(?:human|left|right|adult) )*(?:%s)(?: joint)?" % v["words"], t)), None)


def span(m):
    """the range of a measure over all its sources"""
    return min(f["is"][0] for f in m["from"]), max(f["is"][1] for f in m["from"])


def share(a, b=None):
    """how large one measure is by another, (low, high, the sources it rests on): the share of the means, less and more the spread of
    both together; within one source where both stand there. One measure that is a share itself stands as it is"""
    if b is None:
        return (*span(a), [f["source"] for f in a["from"]])
    A, B = [{f["source"]: f["is"] for f in m["from"]} for m in (a, b)]
    both = [k for k in A if k in B]
    pairs = [(A[k], B[k]) for k in both] or [(span(a), span(b))]
    out = []
    for p, q in pairs:
        (m, h), (n, g) = [((v[0] + v[1]) / 2, (v[1] - v[0]) / 2) for v in (p, q)]
        e = math.hypot(h / m, g / n)
        out += [m / n * (1 - e), m / n * (1 + e)]
    return min(out), max(out), both or list(dict.fromkeys([*A, *B]))


def pairs(t):
    """pairs of measures worth comparing. `ask`: the build will have one of them; `offer`: it only says so"""
    return t.get("ask") or t.get("offer") or []


def names(keys):
    return "; ".join(table()["sources"][k]["name"] for k in dict.fromkeys(keys))


def g(v):
    return "%.3g" % v


def listed(name):
    """what an author needs of one structure, in about a kilobyte"""
    T = table()
    t, keys = T["structures"][name], []
    for m in t["measures"]:
        keys += [f["source"] for f in m["from"] if f["source"] not in keys]
    out = ["%s. Each range runs over all its sources [numbers]: %s." % (name, "; ".join(AS[k] for k in dict.fromkeys(f["as"] for m in t["measures"] for f in m["from"])))]
    for m in t["measures"]:
        out.append("- %s: %s to %s %s [%s]%s" % (m["name"], *map(g, span(m)), m["unit"], ", ".join(str(keys.index(f["source"]) + 1) for f in m["from"]), " (%s)" % m["what"] if "what" in m else ""))
    if any("swing" in m for m in t["measures"]):
        out.append("A `swing` is held against the degrees.")
    if pairs(t):
        a, b = pairs(t)[0]
        out.append("Compare two sizes under likeness, no source needed: %s (here %s to %s). `of` and `to` name your piece and how it is measured: \"wide\", \"high\", \"deep\", or a place [x, y, z] in a limb, for its thickness there." % (line(a, b), *map(g, share(rows(name)[a], rows(name)[b])[:2])))
    out.append("; ".join("[%d] %s (%s)" % (i + 1, T["sources"][k]["name"], short(T["sources"][k]["url"])) for i, k in enumerate(keys)))
    return "\n".join(out)


def short(url):
    m = re.search(r"(PMC\d+)/$|pubmed\.ncbi\.nlm\.nih\.gov/(\d+)/$", url)
    return m.group(1) or "PubMed " + m.group(2) if m else url


def credits():
    """reference/measures-credits.md: whose numbers these are"""
    T = table()["sources"]
    return """# Whose measures these are

`reference/measures.json` holds sizes, shares and ranges of movement of the human body. Taken from each work below: numbers, and beside each the few words of its page that give it. No picture and no other text was taken. The ranges were worked out from those numbers; a mistake in that is ours, not theirs. Each work stays under its own licence, as its page shows it.

""" + "\n".join("- %s: %s. %s. Licence: %s." % (v["name"], v["url"], v["who"][0].upper() + v["who"][1:], v["rights"]) for v in T.values()) + "\n"


def line(a, b):
    return "{\"measure\": [\"%s\", \"%s\"], \"of\": [piece, way], \"to\": [piece, way]}" % (a, b)


# ---------------- what the file says before the build turns it into its own places ----------------
def triple(v):
    return isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)


def look(d):
    """the structure that is drawn, the swings of its bones, and how thick its limbs are at the places that `likeness` names"""
    NOW.clear()
    k = d.get("likeness") if isinstance(d.get("likeness"), dict) else {}
    parts = [p for p in d.get("parts") or [] if isinstance(p, dict)]
    shapes = [(p, sh) for p in parts for sh in (p.get("shapes") if isinstance(p.get("shapes"), list) else []) if isinstance(sh, dict)]
    trunk = next((sh["trunk"] for _, sh in shapes if isinstance(sh.get("trunk"), dict)), {})
    s = k.get("structure")
    if s is None and (d.get("starter") in ("organ", "solid-organ", "joint") or any(sh.get("type") in ("body", "coats", "vessels") for _, sh in shapes)):
        s = called(LA.thing(d)) or (trunk.get("joint") if trunk.get("joint") in ("hip", "shoulder") else None)
    NOW.update(structure=s if isinstance(s, str) and s in table()["structures"] else None, swings=[], thick={}, plane={"right": "front", "left": "front", "away": "side"}.get(trunk.get("middle") if isinstance(trunk.get("middle"), str) else None))
    if not d.get("space"):
        return
    for i, p in enumerate(parts):
        for e in p["move"] if isinstance(p.get("move"), list) else [p.get("move")]:
            h = e.get("hinge") if isinstance(e, dict) and isinstance(e.get("hinge"), dict) else {}
            w = h.get("toward", "front")
            if isinstance(e, dict) and isinstance(e.get("swing"), (int, float)) and triple(h.get("at")) and (w in ("front", "back") if isinstance(w, str) else triple(w) and abs(w[2]) > 0.5 * math.hypot(*w)):
                T = e.get("when")
                rest = T[0][1] if isinstance(T, list) and T and isinstance(T[0], list) and len(T[0]) > 1 and isinstance(T[0][1], (int, float)) else 0
                NOW["swings"].append(("parts/%d/move/swing" % i, h["at"], e["swing"], rest))
    for q in k.get("proportions") if isinstance(k.get("proportions"), list) else []:
        for e in (q.get("of"), q.get("to")) if isinstance(q, dict) else ():
            if isinstance(e, list) and len(e) == 2 and isinstance(e[0], str) and triple(e[1]):
                v = thick([sh for p, sh in shapes if e[0] in (p.get("id"), sh.get("name"))], e[1])
                if v:
                    NOW["thick"][e[0], tuple(e[1])] = v


def thick(shapes, at):
    """twice the radius across of the limb that runs through a place, or None when none does"""
    best = None
    for sh in shapes:
        for l in [sh] if sh.get("type") == "tube" else sh.get("limbs") if sh.get("type") == "body" and isinstance(sh.get("limbs"), list) else []:
            P, r = (l.get("path"), l.get("radius")) if isinstance(l, dict) else (None, None)
            if not isinstance(P, list) or not P or not all(triple(q) for q in P):
                continue
            r = [v[0] if isinstance(v, list) and v else v for v in (r if isinstance(r, list) else [r] * len(P))]
            if len(r) != len(P) or not all(isinstance(v, (int, float)) for v in r):
                continue
            for a, b, u, v in zip(P, P[1:] or P, r, r[1:] or r):
                w = [y - x for x, y in zip(a, b)]
                n = sum(x * x for x in w)
                f = max(0.0, min(1.0, sum((at[j] - a[j]) * w[j] for j in range(3)) / n)) if n else 0.0
                t = u + (v - u) * f
                off = math.dist(at, [a[j] + w[j] * f for j in range(3)]) / max(t, 1e-9)
                if off <= 1 and (best is None or off < best[0]):
                    best = (off, 2 * t)
    return best and best[1]


# ---------------- held against the drawing ----------------
def swings(R):
    """does each bone go as far as it does in life?"""
    s, S = NOW.get("structure"), NOW.get("swings") or []
    M = {k: m for k, m in rows(s).items() if m.get("swing") and (m["swing"] == "any" or NOW["plane"] in (None, m["swing"]))} if s else {}
    if not M or any("swings no more than" in w for w in R.warnings):       # (the block of the body beside it has said so already)
        return
    for i, (path, at, v, rest) in enumerate(S):
        if any(math.dist(at, a) < 1e-6 and (abs(w), -j) > (abs(v), -i) for j, (_, a, w, _) in enumerate(S)):       # (a kneecap goes along with the shin, the spoke with the elbow bone)
            continue
        both = [(m, M[m["back"]]) for m in M.values() if m.get("back") in M]
        if 0.02 < rest < 0.98 and both:         # one way and the other from its rest
            ways = [(w, [abs(v) * x for x in (q, 1 - q)]) for w in both for q in (rest, 1 - rest)]
        else:
            ways = [((m,), [abs(v)]) for m in M.values()] + [(w, None) for w in both]
        # how far off each reading is; of several joints or movements the nearest counts
        far = lambda x, lo, hi: max(lo / max(x, 1e-6), x / hi, 1.0)
        def off(w, x):
            return max(far(q, *span(m)) for m, q in zip(w, x)) if x else far(abs(v), sum(span(m)[0] for m in w), sum(span(m)[1] for m in w))
        w, x = min(ways, key=lambda q: off(*q))
        real = ", ".join("%s %s to %s" % (m["name"], *map(g, span(m))) for m in w)
        said = ", ".join("%s %s" % (m["name"], g(q)) for m, q in zip(w, x)) if x else "%s together %s" % (" and ".join(m["name"] for m in w), g(abs(v)))
        src = names(f["source"] for m in w for f in m["from"])
        if off(w, x) <= 1.005:
            R.notes.append("the %s goes as far as in life: %s degrees (%s; %s)" % (s, said, real, src))
        elif "whole" in w[0] and abs(v) < span(w[0])[0]:
            R.notes.append("the %s is drawn with %s standing still: %s degrees. The whole goes %s (%s): say on the page that %s turns too when it goes further" % (s, w[0]["whole"], g(abs(v)), real, src, w[0]["whole"]))
        else:
            mid = [sum(span(m)) / 2 for m in w]
            R.warn(path, "%s: here %s degrees, in life %s (%s)" % (s, said, real, src),
                   "\"swing\": %d%s would be true. If bones run into one another on the way, mend their ends, not the swing; a joint that is shown only part of its way says so on the page." % (
                       round(math.copysign(sum(mid), v)), ", with its rest at %.2g" % (mid[0] / sum(mid) if x[0] == abs(v) * rest else mid[1] / sum(mid)) if x and len(x) == 2 else ""))


def named(q):
    """the measures of the table that an entry of `likeness.proportions` speaks of: those it names, else those whose usual piece it measures"""
    M = rows(NOW["structure"]) if NOW.get("structure") else {}
    k = q.get("measure")
    if k is not None:
        return [M[x] for x in k] if isinstance(k, list) and 1 <= len(k) <= 2 and all(isinstance(x, str) and x in M for x in k) else None
    got = [next((m for m in M.values() if "piece" in m and m["piece"][1] == e[1] and re.fullmatch(m["piece"][0], e[0])), None) for e in (q["of"], q["to"])]
    return got if all(got) and got[0] is not got[1] else None


def right(q):
    """(low, high, sources) of such an entry in the table, or None"""
    m = named(q)
    if not m or len(m) == 1 and m[0]["unit"] != "times" or len(m) == 2 and m[0]["unit"] != m[1]["unit"]:
        return None
    return share(*m)


def compare(R, path, what, v, r, hint):
    lo, hi, src = r
    if lo * 0.995 <= v <= hi * 1.005:
        return "%s %.2f (%.2f to %.2f)" % (what, v, lo, hi)
    R.warn(path, "%s: %s in the drawing %.2f, in life %.2f to %.2f (%s)" % (NOW["structure"], what, v, lo, hi, names(src)), hint((lo + hi) / 2))
    return None


def outline(R, size):
    """an organ whose body is named by `likeness.of`: its width and depth by its height, without a word from the author"""
    M = {m["size"]: m for m in rows(NOW["structure"]).values() if "size" in m} if NOW.get("structure") else {}
    if "high" not in M or not size:
        return []
    w, h, z = size
    at = {"high": max(w, h), "wide": min(w, h), "deep": z}
    return [compare(R, "likeness/of", "its %s by its length" % SAID[k], at[k] / at["high"], share(M[k], M["high"]), lambda mid, k=k: "Its %s should be about %s, now it is %s." % (SAID[k], g(mid * at["high"]), g(at[k]))) for k in ("wide", "deep") if k in M]


def wanted(d):
    """(is a proportion missing that the table could give?, what to write)"""
    s = NOW.get("structure")
    t = table()["structures"].get(s) or {}
    k = d.get("likeness") or {}
    if k.get("proportions") or k.get("of") and any("size" in m for m in t.get("measures", [])):
        return None
    if pairs(t):
        return bool(t.get("ask")), "Compare two of its sizes with the table: \"proportions\": [%s]; `py scripts/measures.py %s` prints them. For others write what, is and source yourself." % (line(*pairs(t)[0]), s)
    return False, "Find a page that gives two sizes of the real one and write them under likeness.proportions with `what`, `is` and `source` (py scripts/start.py --table proportion). %s" % (
        "`py scripts/measures.py %s` prints what is known of it." % s if s else "Is it one of %s? Then add \"structure\" to likeness, and the table gives the numbers." % ", ".join(table()["structures"]))


def main(argv):
    LA.any_letter()
    if len(argv) > 1 and argv[1] in ("-h", "--help"):
        print(__doc__)
        return 2
    have = table()["structures"]
    if argv[1:] == ["--credits"]:
        FILE.with_name("measures-credits.md").write_text(credits(), encoding="utf-8", newline="\n")
        print("OK: wrote reference/measures-credits.md")
        return 0
    if len(argv) < 2:
        print("Measures of: %s. py scripts/measures.py knee prints those of one." % ", ".join(have))
        return 0
    t = " ".join(argv[1:]).lower()
    k = t if t in have else called(t)
    print(listed(k) if k else "The table has nothing on '%s'. It has: %s. Find a page that gives its sizes, and write them under likeness.proportions with that source." % (t, ", ".join(have)))
    return 0 if k else 1


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    sys.exit(main(sys.argv))
