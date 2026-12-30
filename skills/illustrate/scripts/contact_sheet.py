"""Draw the whole picture library on one page (reference/library-sheet.html) and write its lists into
reference/library.md: every prop of the side pictures, drawn by the page's own code, the settings of the older scenes, and
the flat pieces used in step thumbnails.

    py scripts/contact_sheet.py        (python elsewhere)

Open the page to see what a prop looks like before composing a picture. Standard library only.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
RT = ROOT / "assets" / "runtime"
LIB_MD = ROOT / "reference" / "library.md"
BEGIN, END = "<!-- props:begin (written by scripts/contact_sheet.py) -->", "<!-- props:end -->"
# the keys a prop is shown with when it needs some, and other states worth seeing
SHOW = {"hose": {"points": [[0, 0.05, 0], [0.2, 0.12, 0.1], [0.4, 0.35, 0], [0.6, 0.3, -0.05]]}, "pipe": {"points": [[0, 0.05, 0], [0.7, 0.05, 0], [0.7, 0.6, 0]]},
        "wind": {"points": [[0, 0.5, 0], [0.5, 0.6, 0], [1, 0.5, 0]]}, "arrow": {"points": [[0, 0.2, 0], [0.3, 0.3, 0], [0.6, 0.2, 0]]}, "hail": {"points": [[0, 1, 0], [2, 1.2, 0]]}, "flowArrow": {"points": [[0, 0.2, 0], [0.25, 0.32, 0], [0.55, 0.22, 0]]},
        "made": {"solids": [{"shape": "box", "size": [0.3, 0.16, 0.2], "at": [0, 0.08, 0], "color": "teal"}, {"shape": "cylinder", "size": [0.05, 0.14], "at": [0.06, 0.16, 0], "color": "steel", "surface": "metal"}, {"shape": "ball", "size": [0.05], "at": [-0.08, 0.2, 0], "color": "red", "surface": "gloss"}]},
        "snapDisc": {"pin": 0.007}, "turbineBlade": {"rim": True}, "trumpet": {"at": [0, 0.3, 0]}, "bonnet": {"at": [0, 0.2, 0]}, "sleeveHands": {"at": [0, 0.1, 0]}, "mug": {"steam": True}}
MORE = [("person", {"pose": p, **k}) for p, k in (("hold", {"hat": "chef", "apron": "white", "shirt": "white"}), ("point", {"coat": "white", "glasses": True, "hair": "hairGrey", "skin": 2}), ("wave", {"dress": "red", "shirt": "red", "build": "slim", "style": "long", "hair": "hairBlond"}),
         ("work", {"hat": "hard", "shirt": "orange", "skin": 3}), ("walk", {"pack": "orange", "hat": "beanie", "shirt": "teal"}), ("sit", {"style": "bun", "shirt": "purple"}), ("reach", {"style": "bob", "shirt": "green"}), ("conduct", {"shirt": "black", "trousers": "black", "hair": "hairBlack", "skin": 4}),
         ("play", {"shirt": "navy"}), ("drink", {"hat": "flat", "moustache": True}), ("cheer", {"shirt": "yellow", "beard": True}), ("kneel", {"hat": "hood", "hatColor": "red", "shirt": "red"}), ("push", {"hat": "top", "shirt": "dark"}))]
MORE += [("kettle", {"kind": "whistling", "steam": True}), ("fruit", {"kind": "banana"}), ("fruit", {"kind": "strawberry"}), ("tree", {"kind": "pine"}), ("door", {"stripped": True}), ("tin", {"cat": True}), ("streetPump", {"handle": False}), ("bulb", {"on": False}), ("tv", {"show": "news"})]
# the states of the things with states: how each looks at the ends of its range
STATES = {"snapDisc": [{"bend": -1}, {"bend": 1, "hot": 1}], "contacts": [{"open": 0}, {"open": 1}], "bimetal": [{"bend": 0}, {"bend": 1, "hot": 1}], "spring": [{"squash": 1}, {"squash": -1}], "syringe": [{"push": 0}, {"push": 1}],
          "thermometer": [{"level": 0}, {"level": 1}], "balloon": [{"fill": 0}, {"fill": 1}], "battery": [{"level": 1}, {"level": 0.15}], "tap": [{"open": 0}, {"open": 1}], "flapValve": [{"open": 0}, {"open": 1}], "umbrella": [{"bend": 1}, {"bend": -1}, {"open": 0}],
          "reverserEngine": [{"open": 0}, {"open": 1}], "blender": [{"food": "whole"}, {"food": "chopped"}, {"food": "smooth"}], "door": [{}, {"open": 1}], "bucket": [{"fill": 0.1}, {"fill": 1}],
          "coffeeBeans": [{}, {"ground": True}], "burrs": [{"open": 0}, {"open": 1}], "coffeePress": [{"push": 0}, {"push": 1}], "tyreValve": [{"open": 0}, {"open": 1}], "toaster": [{"up": False}, {}], "eyeball": [{"open": 0}, {"open": 1}, {"pupil": "slit", "color": "leaf"}, {"pupil": "bar", "color": "brass"}], "heart": [{"squeeze": 0}, {"squeeze": 1}], "tooth": [{}, {"cut": True}], "hairDryer": [{}, {"diffuser": True}]}


def lists(lib):
    out = ["## Settings (older scenes only)\n", "| set | what it is | on it |", "|---|---|---|"]
    for k, s in lib["sets"].items():
        out.append("| `%s` | %s | %s |" % (k, s["about"], "things stand on its top; `\"floor\": true` puts one on the floor %.2f m below" % s["surface"] if s["surface"] else "things stand on the ground"))
    out += ["\nColours: %s, or `#rrggbb`. Skies: %s.\n" % (", ".join("`%s`" % p for p in lib["paints"]), ", ".join("`%s`" % p for p in lib["skies"][:-1])), "## Props\n",
            "Every prop also takes `at`, `turn`, `tip`, `scale` and `floor` (spec, scene.items[]). Sizes are width by height by depth in metres; props face the reader at `turn` 0.\n"]
    group = None
    for k, p in lib["props"].items():
        if p["group"] != group:
            group = p["group"]
            out += ["### %s\n" % group, "| prop | what it is | size | its own keys |", "|---|---|---|---|"]
        keys = []
        for q, t in p["params"].items():
            t = {"num": "number", "unit": "0 to 1", "swing": "-1 to 1", "int": "whole number", "bool": "true/false", "color": "colour", "color|bool": "colour or false", "point3": "[x, height, z]", "points3": "points [x, height, z]", "solids": "list of solids (spec, made.solids[])", "partPaints": "{part id: colour}", "parts": "[part ids]", "partMoves": "{part id: 0 to 1}", "angle": "crank angle 0 to 720, for a machine with links", "fills": "[{from, to, outer, inner, layer, color}], [s, r] in the machine's units", "machineArrows": "[{points: [[r, s, phi], ...], width, color}]"}.get(t, t.replace("enum:", "").replace("|", ", "))
            keys.append("`%s`%s (%s)" % (q, " required" if q in p["required"] else "", t))
        size = " x ".join("%g" % float("%.2g" % v) for v in p["size"]) if p.get("size") and k not in ("made", "wind", "arrow", "hail", "hose", "pipe") else "as given"
        last = k == list(lib["props"])[-1] or lib["props"][list(lib["props"])[list(lib["props"]).index(k) + 1]]["group"] != group
        out.append("| `%s` | %s | %s | %s |%s" % (k, p["about"], size, "; ".join(keys) or "none", "\n" if last else ""))
    return "\n".join(out)


def main():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(HERE))
    import build
    import language
    import validate
    language.any_letter()
    lib = json.loads((HERE / "props.json").read_text(encoding="utf-8"))
    text = LIB_MD.read_text(encoding="utf-8")
    a, b = text.index(BEGIN) + len(BEGIN), text.index(END)
    LIB_MD.write_text(text[:a] + "\n\n" + lists(lib) + "\n" + text[b:], encoding="utf-8", newline="\n")
    pieces = json.loads((HERE / "pieces.json").read_text(encoding="utf-8"))["pieces"]
    sample = validate.validate(json.loads((ROOT / "examples" / "blender.json").read_text(encoding="utf-8")))[1]   # with its silhouette
    flat = "\n".join((RT / f).read_text(encoding="utf-8") for f in ("pictures-base.js", "pictures-more.js", "pictures.js"))
    solid = "\n".join((RT / f).read_text(encoding="utf-8") for f in ("book.js", "scenes.js", "props.js", "props-book.js", "props-states.js", "props-body.js"))
    cells = []
    outdoors = {"Outdoors": "field", "Water": "field", "Vehicles and engines": "field"}
    for k, p in lib["props"].items():
        if k == "machine":      # it needs a page round it
            cells.append({"name": k, "scene": None, "about": p["about"] + ". See examples/water-pump.html", "keys": ", ".join(p["params"])})
            continue
        it = dict({"prop": k, "at": [0, 0]}, **SHOW.get(k, {}))
        sc = {"set": outdoors.get(p["group"], "studio"), "items": [it]}
        if k == "mountain":
            sc = {"set": "snow", "tilt": 4, "items": [{"prop": "mountain", "at": [10, -2, -260], "tall": 34}, {"prop": "tent", "at": [0, 0]}]}
        if k in ("wellSection", "tailFan", "peak", "handsDown", "groundBlock", "flowArrow", "tap", "contacts"):
            sc["set"] = "air"
        if k in ("rain", "cloud", "airliner"):
            sc["tilt"] = 8
        cells.append({"name": k, "scene": sc, "about": p["about"], "keys": ", ".join(p["params"])})
    for k, o in MORE:
        cells.append({"name": k + ", " + ", ".join("%s %s" % (q, v) for q, v in o.items() if q in ("pose", "kind", "hat", "stripped", "cat", "handle", "on", "show")), "scene": {"items": [dict({"prop": k, "at": [0, 0]}, **o)]}, "about": "", "keys": ""})
    for k, L in STATES.items():     # side by side in one view, as a strip shows them
        cells.append({"name": k + ": " + ", ".join(" ".join("%s %s" % q for q in o.items()) or "as it is" for o in L), "strip": [{"items": [dict({"prop": k}, **o)], "ground": "none"} for o in L], "about": "", "keys": ""})
    sets = []
    for k, s in lib["sets"].items():
        big = k in ("town", "runway", "crops", "water")
        thing = {"runway": "airliner", "apron": "testEngine", "water": "boat", "beach": "hovercraft", "town": "house", "crops": "house", "air": "bird"}.get(k, "teapot" if s["surface"] else "person")
        sets.append({"name": "set: " + k, "scene": {"set": k, "items": [{"prop": thing, "at": [0, 0]}], "fit": 0.62 if not big else 0.5, "tilt": 10 if not s["surface"] else 14}, "about": s["about"], "keys": ""})
    old = [{"name": n, "item": dict(q["example"], piece=n), "about": q.get("about", "")} for n, q in pieces.items() if q.get("example")]
    J = lambda v: json.dumps(v).replace("</", "<\\/")
    page = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>illustrate: picture library</title>
<style>body{font-family:Cabin,"Gill Sans",Candara,sans-serif;margin:24px;color:#222;background:#fff}
h1{font-size:26px;margin:0 0 4px}h2{font-size:20px;margin:26px 0 10px}p.lead{margin:0 0 18px;color:#555;font-size:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px}
.c{border:1px solid #d6dbe4;padding:8px 10px;border-radius:4px}.c canvas,.c svg{display:block;width:100%;height:auto;background:#fff;aspect-ratio:210/170}
.flat .c svg{aspect-ratio:1}.c b{font-size:15px}.c p{margin:4px 0 0;font-size:12px;line-height:1.3;color:#444}.c code{font-size:11px;color:#666}</style></head>
<body><h1>Picture library</h1><p class="lead">Every prop as the side pictures draw it, in pen and wash, by the page's own code; then the settings of the older scenes (?side=scene after the address shows everything in that style) and the flat pieces for step thumbnails.</p>
<h2>Props</h2><div class="grid" id="props"></div><h2>Settings (older scenes only)</h2><div class="grid" id="sets"></div><h2>Flat pieces (step thumbnails only)</h2><div class="grid flat" id="flat"></div>
<script>""" + build.classic_three((ROOT / "assets" / "three" / "three.module.min.js").read_text(encoding="utf-8")) + """</script>
<script>
(function(){
'use strict';
const T = window.THREE, D2R = Math.PI/180, TAU = Math.PI*2, NS = 'http://www.w3.org/2000/svg', $ = id => document.getElementById(id);
const clamp = (x, a, b) => Math.max(a, Math.min(b, x)); function fail(m){ throw new Error(m); }
""" + solid + """
const R = new T.WebGLRenderer({alpha:true}); VIG.init(R, /[?&]side=scene/.test(location.search) ? 'scene' : 'book');
function strip(c, L){ const w = 210/L.length, V = sharedViews(L, w, 170, 'strip'); c.width = 630; c.height = 510; L.forEach((sc, i) => { const t = document.createElement('canvas'); paintScene(t, sc, w, 170, {view:V[i], zoom:1, shift:undefined, sync:true}); c.getContext('2d').drawImage(t, i*w*3, 0, w*3, 510); }); }
const esc = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;'), Q = [], done = window.SHEET = {left:0, errors:[]};
function cell(host, c){ const d = document.createElement('div'); d.className = 'c'; const v = document.createElement('canvas'); d.appendChild(v); d.insertAdjacentHTML('beforeend', '<b>' + esc(c.name) + '</b><p>' + esc(c.about) + '</p><code>' + esc(c.keys) + '</code>'); $(host).appendChild(d); Q.push([v, c]); done.left++; }
(""" + J(cells) + """).forEach(c => cell('props', c)); if (VIG.isBook()) $('sets').innerHTML = '<p>The settings belong to the older scenes: <a href="?side=scene">show the library in that style</a>.</p>'; else (""" + J(sets) + """).forEach(c => cell('sets', c));
setTimeout(function next(){ if (!VIG.ready()) return setTimeout(next, 60); const q = Q.shift(); if (!q) return; try { if (q[1].strip) strip(q[0], q[1].strip); else if (q[1].scene) paintScene(q[0], q[1].scene, 210, 170); } catch (e) { done.errors.push(q[1].name + ': ' + e.message); } done.left--; setTimeout(next, 0); }, 60);
})();
</script>
<script>
(function(){
'use strict';
const D2R = Math.PI/180, TAU = Math.PI*2, NS = 'http://www.w3.org/2000/svg';
const $ = id => document.getElementById(id);
function mixHex(a, b, t){ const pa = parseInt(a.slice(1),16), pb = parseInt(b.slice(1),16); const c = [16,8,0].map(sh => Math.round(((pa>>sh)&255)*(1-t) + ((pb>>sh)&255)*t)); return '#'+c.map(v => v.toString(16).padStart(2,'0')).join(''); }
const DATA = """ + J(sample) + """;
""" + flat + """
const esc = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;');
$('flat').innerHTML = (""" + J(old) + """).map(c => '<div class="c"><svg viewBox="0 0 110 110">' + PIC.render({items:[c.item]}) + '</svg><b>' + esc(c.name) + '</b><p>' + esc(c.about) + '</p></div>').join('');
})();
</script></body></html>
"""
    out = ROOT / "reference" / "library-sheet.html"
    out.write_text(page, encoding="utf-8", newline="\n")
    print("OK: wrote %s (%d props and states, %d settings, %d flat pieces) and the lists in %s" % (out, len(cells), len(sets), len(old), LIB_MD))
    return 0


if __name__ == "__main__":
    sys.exit(main())
