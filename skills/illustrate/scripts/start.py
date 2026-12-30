"""Begin a page: a small valid subject file of the right kind, and one guide with all that this kind needs to be read.

    py scripts/start.py                         the kinds, and which machines each is for
    py scripts/start.py "vacuum cleaner"        what to begin one thing from
    py scripts/start.py KIND subject.json       write subject.json (the starter) and subject-guide.md (what to read)
    py scripts/start.py --table loft coil       print field tables that the guide leaves out (a shape by its type)
    py scripts/start.py --props soap box        what the picture library has for these words
    py scripts/start.py --section "Two beaters" print one section of the references, by the first words of its heading

The starter builds as it is. Every text in it stands in [square brackets] and says what belongs there; the build makes a draft
of it while the title is still one of these, and refuses the page when the title is written and other brackets, the starter's
pictures or most of its shapes are left. Standard library only.
"""
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
import language as LA  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
STARTERS = ROOT / "starters"
HOLD = re.compile(r"\[[^\[\]]{3,}\]|^\s*\[[^\[\]]*\]\s*$")      # a text that still says what belongs there, or is nothing but a bracket
SAME = 0.6          # so many of its shapes untouched, and the machine is still the starter's
# what each starter is a true, plain drawing of as it stands: under such a title its shapes may stay, sizes changed only for the
# sake of change make nothing better. (`round` and `crank` are no machine in particular)
SELF = {"hand-tool": r"(?:(?:hand|cordless|electric|power|pistol-grip) )*drill(?:[- ]driver)?", "canister": r"(?:(?:canister|cylinder|household|electric|bagged) )*(?:vacuum(?: cleaner)?|hoover)", "jar": r"(?:(?:jug|kitchen|electric|countertop) )*blender",
        "open-blades": r"(?:(?:desk|table|electric|cooling) )*fan", "hanging": r"(?:electric )?ceiling fan", "hand-pump": r"(?:bicycle|bike|floor|tyre|tire)(?: air)? pump", "box": r"(?:electric )?door ?(?:chime|bell)", "rooms": "submarine",
        "still": r"(?:thermos(?: flask| bottle)?|(?:steel )?vacuum (?:flask|bottle)|insulated bottle)"}
# what the real ones have that the starter lacks or shows otherwise: named when a page is still the starter piece for piece
REAL = {"hand-tool": "a chuck key or a keyless chuck's ribbed sleeve, a switch for left and right, a side handle", "canister": "a carrying handle on top, a coiled cord, a row of slots where the air leaves",
        "jar": "a pouring lip, a measuring cap in the lid, buttons in place of the knob", "open-blades": "three or five blades of another outline, a tilting joint, buttons on the foot", "hanging": "four or five blades of wood, a lamp below, a pull chain",
        "hand-pump": "a T-shaped handle with rubber grips, a round pressure gauge, a hose head with a lever, two fold-out feet", "box": "a bell push, tubes in place of bars, a cover with slots", "rooms": "a sail of another outline, more tanks, a deck gun or missile tubes",
        "still": "a cup that screws on over the stopper, a handle, a pouring button, a silvered glass bottle with its sealed tip"}
ALIKE = 0.55        # so many of the starter's pieces still about where they were, and the machine still has the starter's outline

# for each kind: the machines it is for; the sections of spec.md and authoring.md it needs beside the common ones; the field
# tables beside those of the keys that its starter uses
# (`still` and `organ` are two kinds, though both stand still: an organ needs tissue, limbs, blood and a list of what the real one
# is known by; a made thing needs none of these, and would only be led astray by them)
KINDS = {
    "round": ("a round case, lying or standing, with air or water through it or a motor in it: a hair dryer, a leaf blower, a water pump, a motor, a jet engine, a ducted fan, an electric toothbrush",
              ["A handle cut open", "A slender machine that stands", "A part that rocks or vibrates"], ["3.", "4.", "5.", "5f."], ["shape:port", "shape:coil", "shape:handle", "shape:plate", "shape:tube", "shape:cylinder", "shape:box", "glow", "move", "event"]),
    "hand-tool": ("a motor in a case that is held by a grip below it, with gears and a turning tool at its front: a drill, an electric screwdriver, an impact driver",
                  ["Gears in a machine that lies down"], ["3.", "5.", "5f."], ["shape:port", "shape:handle", "shape:blades", "shape:toothed", "wound"]),
    "canister": ("a case on wheels that draws air in through a hose: a vacuum cleaner, a dust extractor",
                 [], ["3.", "4.", "5.", "5f."], ["shape:port", "shape:box", "shape:stand", "shape:coil"]),
    "jar": ("a base and a jar, a tank or a bowl on it, standing, with food or liquid in it: a blender, a kettle, a coffee grinder, a juicer, a hand mixer. Not for every machine with a bin",
            ["What a liquid's motion looks like", "Moments, events and parts that move"], ["3.", "5.", "5b."], ["contents-pieces", "shape:toothed"]),
    "box": ("a case with flat sides: a toaster, a radio, a door chime, a clock radio",
            ["Machines that are not round", "Moments, events and parts that move"], ["5e."], ["shape:knob", "shape:array", "small"]),
    "crank": ("one upright cylinder with a piston, a rod and a crank: a petrol, diesel or gas engine, a steam engine, a piston pump",
              ["Machines with more than one axis"], ["5c."], ["hand", "link-follower", "link-gears", "shape:cam", "shape:gear", "shape:port"]),
    "rooms": ("a round hull or body with rooms in it, lying down: a submarine, an airship's cabin, a tank wagon",
              ["Windows: a skin opened in several places"], ["5d."], ["shape:array", "small"]),
    "open-blades": ("blades that turn in the open, lying down: a desk fan, a wind turbine, a propeller", ["Blades in the open"], ["3.", "4.", "5."], ["shape:toothed"]),
    "hanging": ("blades that hang from above: a ceiling fan", ["Blades in the open"], ["3.", "4.", "5."], ["shape:array", "small"]),
    "hand-pump": ("a piston pushed to and fro by hand: a bicycle pump, a soap pump, a syringe, a water pistol",
                  ["A piston moved by hand", "Moments, events and parts that move"], ["3.", "5."], ["shape:contents"]),
    "still": ("a made or natural thing that is cut open and stands still, with walls, layers and hollows and no motor: a thermos, a light bulb, a battery, a volcano",
              ["A body that stands still"], ["3.", "5g."], ["shape:tube", "shape:sphere", "shape:coil", "swells", "drive", "q-state", "event"]),
    "organ": ("an organ that is round about one line, or beats in rooms: an eye, a heart, a bladder, an artery",
              ["A body that stands still", "Tissue and limbs", "Bodies with rooms", "Likeness"], ["3.", "5h."], ["shape:body", "body-wave", "body-limb", "body-hollow", "body-inlay", "shape:units", "shape:valve", "valve-cords", "q-clock", "sheath", "drive", "likeness", "proportion"]),
    "solid-organ": ("an organ with an outline of its own, cut flat through its middle: a kidney, a lung, a liver, a brain, a stomach, an ear, a tooth, a bone, the skin", [], [], []),
    "joint": ("two or more bones that turn on one another, with all that holds and moves them: a knee, a hip, an elbow, a finger, a jaw, a spine", [], [], []),
    "free": ("any other physical thing, put together from plain solids placed by x, y and z: a camera, a lock, a stapler, a loudspeaker, a sewing machine, a piano's hammer", [], [], []),
}
XYZ = ("free", "solid-organ", "joint")          # the kinds whose files write every place as x, y and z
FLESH = ("solid-organ", "joint")
ORGANS = ("organ",) + FLESH
# the machines that belong to each kind, as a request or a title names them (the last of these words in it counts)
WORDS = {
    "round": "hair ?dryer|blow ?dryer|heat gun|(?:leaf |air )?blower|(?:water |garden |pool |centrifugal |fuel |electric |submersible |circulation )?pump|motor|generator|dynamo|alternator|(?:jet |rocket |turbofan |turbojet |turboprop )engine|turbofan|turbojet|turboprop|ducted fan|duct fan|exhaust fan|extractor fan|(?:gas |steam |water )turbine|turbine|turbocharger|compressor|torch|flashlight|(?:electric |sonic )*toothbrush|(?:electric |beard )*(?:shaver|razor|trimmer)|(?:electric )?hair clipper|(?:milk )?frother",
    "hand-tool": "(?:hand |cordless |electric |power |hammer |impact |pistol-grip )*drill(?! press)(?:[- ]driver)?|(?:electric |cordless |power )+screwdriver|(?:cordless |electric )*impact (?:driver|wrench)",
    "canister": "(?:canister |cylinder |household |electric |hand-?held |hand |cordless )*vacuum(?: cleaner)?|hoover|shop ?vac|dust extractor",
    "jar": "blender|smoothie maker|kettle|mixer|(?:coffee |spice |pepper )?grinder|juicer|food processor|coffee (?:maker|machine)|humidifier|water heater|boiler|percolator",
    "still": "thermos(?: flask| bottle)?|(?:steel )?vacuum (?:flask|bottle)|insulated bottle|volcano|geyser|(?:light |incandescent |halogen )*bulb|(?:alkaline |car |aa |dry )*battery|candle|fire extinguisher|(?:aerosol|spray|drinks?) can|chimney|fireplace|(?:pizza |brick |bread )*oven|cool ?box|(?:hen's |chicken |bird's )?egg|bee ?hive|ant ?hill|(?:the )?earth|planet|glacier|iceberg|seed|nut|(?:water )?well|pencil|snow globe|hourglass",
    "organ": "(?:human |animal |mammal |left |right )*(?:heart(?: valve)?|eye(?: ?ball)?|(?:urinary |gall )?bladder|artery|arteries|vein|blood vessel|capillary|capillaries|womb|uterus)",
    "solid-organ": "(?:human |animal |mammal |left |right )*(?:(?:inner |middle )?ear|cochlea|lung|kidney|liver|stomach|brain|(?:small |large )?intestine|gut|tongue|nose|larynx|voice ?box|windpipe|trachea|skull|tooth|teeth|molar|skin|bone|femur|spinal cord|muscle|nerve|neurone?|gland|pancreas|spleen|placenta|hair follicle|finger ?nail|diaphragm|oesophagus|esophagus|gill|thyroid|appendix|tonsil)",
    "joint": "(?:human |animal |mammal |left |right )*(?:(?:knee|hip|elbow|shoulder|finger|thumb|ankle|wrist|jaw|toe|ball and socket|hinge)(?: joint)?|(?<!pipe )joint|spine|backbone|vertebrae?)",
    "box": "(?:steam |clothes |electric |flat )*iron(?!ing)|toaster|radio|door ?(?:chime|bell)|space heater|fan heater",
    "crank": "(?:petrol|gasoline|diesel|gas|steam|stirling|four-stroke|combustion|piston) engine|(?:piston|reciprocating|steam) (?:water )?pump",
    "rooms": "submarine|submersible|airship|zeppelin|tank wagon|space ?station|bathyscaphe",
    "open-blades": "(?:desk |table |pedestal |standing |floor |electric |cooling )*fan|wind ?(?:turbine|mill)|propeller|ship's screw",
    "hanging": "ceiling fan",
    "hand-pump": "(?:bicycle|bike|floor|foot|hand|tyre|tire|soap|ball|air ?bed|stirrup)(?: air| water)? pump|soap dispenser|syringe|water (?:pistol|gun)|plunger pump|spray bottle",
}
# things without a kind that need a word: what to watch when they are put together from solids
ADVICE = {
    "(?:[a-z0-9-]+ )*(?:car|automobile|lorry|truck|van|bus|tractor|motor ?bike|motorcycle|moped|scooter|bicycle|bike|train|locomotive|tram|digger|excavator|bulldozer|forklift|aeroplane|airplane|aircraft|plane|airliner|helicopter|ship|boat|rocket)": "It is large: show its eight to twelve main parts and leave the rest out, and say so. Its skin is one hollow `plan` or `box`, cut at the front.",
    "(?:[a-z0-9-]+ )*(?:music box|musical box|barrel organ|carillon|player piano)": "The pins of its drum are one solid of the form `pins` with a `tune`, the teeth or hammers they catch one solid with `pluck`; its spring is a `spiral` between the key and the barrel, its brake a `worm` beside a wheel. The wheels drive each other by `meshes`.",
    "(?:[a-z0-9-]+ )*(?:egg ?beater|rotary (?:whisk|beater))": "Its large wheel has teeth on its face (`crown`), and the small ones that turn round a corner run on them by `meshes`. Write it square to the axes, the wheel facing the front, and turn it as a whole with \"seen\": 40.",
    "(?:[a-z0-9-]+ )*(?:clock|watch|stopwatch|metronome|kitchen timer)": "Show three or four of its wheels, the part that lets them go one tooth at a time, and what drives them; say that there are more. The wheels drive each other by `meshes`, the escapement by `sways` and `steps`: no angles to work out.",
    "(?:[a-z0-9-]+ )*(?:lock|padlock)": "Lay the way of the key from left to right and cut the lock through the middle of its pins: a `repeat` cannot move each pin its own way, so every pin that moves by itself is a part, and `rests` on the key. Its chambers are `holes` drilled through shell and plug.",
    "(?:[a-z0-9-]+ )*(?:angle grinder|(?:right[ -]angle|angle) (?:drill|driver|wrench|impact driver|polisher)|stand mixer|garage door opener)": "Its motor is that of a drill; what is its own is the pair of slanting wheels that lead the turning round a corner. Draw them as two `bevel` wheels, the second `meshes` with the first; a worm and its wheel (a garage door opener, a mixer) as a `worm` and a `gear`.",
    "(?:[a-z0-9-]+ )*pencil sharpener": "The hand-cranked one has two cutters on a turning carrier, each with a small `gear` that rolls inside a `ring` that stands still: each cutter `rides` on the carrier and `meshes` with the ring. The plain one is a blade screwed to a block with a cone-shaped hole.",
    "(?:[a-z0-9-]+ )*(?:planetary gear(?:box|s| set)?|epicyclic gear(?:box|s)?|hub gears?)": "The sun is a `gear`, the ring a `ring`; each wheel between them is a part that `rides` on the carrier and `meshes` with one of the two. One of the three begins, one stands still, the build finds the speed of the third.",
    "(?:[a-z0-9-]+ )*toaster": "Cut it from the side: the rack with its bread goes down against a spring, a magnet holds it; the wires glow (`hot-wire`) and the bread `becomes` toast.",
    "(?:[a-z0-9-]+ )*(?:camera)": "Lay it on its side view with the lens to the left; the light's way is the story. A reflex camera has a mirror that moves, a compact one or a telephone has not.",
    "(?:[a-z0-9-]+ )*(?:loudspeaker|speaker|headphones?|microphone)": "Cut it through its axis: cone, coil and magnet are `turned` shapes about one line; cone and coil are one part that goes to and fro.",
    "(?:[a-z0-9-]+ )*(?:printer|washing machine|dishwasher|sewing machine|typewriter)": "Choose the one round of its work and the parts that take part in it; what only controls them can be one closed box with a name. Cranks, rods, belts and cams drive one another (`pinned`, `belt`, `rests`), and a thread goes through points on moving parts.",
    ".*(?:cylinder|boxer|radial|inline|straight|flat|v ?\\d+).* engine": "Several cylinders are a `repeat` that cannot move each its own way: cut open the first one and give it its own parts, or draw one cylinder from the kind `crank` and say so.",
}
# worked by hand, by foot or by a wound spring: none of the motor, the case and the gears that a kind starts from
BY_HAND = r"(?:hand|manual(?:ly)?|crank|foot|pedal|treadle|spring|human)[- ]?(?:crank(?:ed)?|power(?:ed)?|driven|operated|turned|worked|wound)|crank(?:ed)?|wind[- ]?up|clockwork|manual|treadle|mechanical|non[- ]electric"
# the last word is that of a kind, the thing is another; each with what to draw it from
OTHERS = {
    "(?:hand|breast|egg ?beater|push|bow|pump|archimedes) drills?": "",
    "(?:pepper|salt) grinders?|(?:meat|hand) grinders?": "Its crank or its cap turns a ridged cone in a ridged ring: both are `turned` shapes, the ridges a `repeat` of small boxes round them.",
    "(?:safety|straight|cut-?throat|disposable|cartridge) razors?|(?:hand|folding|paper) fans?": "Nothing in it turns by itself: say what the hand moves, and show the edge or the ribs large in a close-up.",
    "(?:seed|pneumatic|air|dentists?|dental|rock) drills?|(?:blow ?|gas |welding )torch(?:es)?|(?:pump|reed) organs?|vacuum (?:tube|gauge|valve)s?|(?:heat|petrol|gas|fuel station) pumps?": "It shares a word with a machine of another build: draw it as it is really made.",
    "(?:drill|screwdriver) (?:bit|chuck)s?": "",
    "(?:artificial|mechanical|prosthetic|bionic) (?:heart(?: valve)?|hip|knee|elbow|shoulder|hand|eye|lung|kidney|bladder|joint)s?(?: joints?)?|needles? eyes?": "It is a made thing and no tissue: plain solids, each where it really sits.",
    "(?:universal|cv|constant[- ]velocity|cardan|expansion|ball(?: and socket)? pipe|swivel|dovetail|mortise(?: and tenon)?|mitre|miter|welded|solder(?:ed)?|riveted|bolted|rail|lap|butt|box|timber|wood(?:en|working)?) joints?": "It joins made pieces and no bones: draw both sides apart enough to see how one holds the other, and let what turns turn about its own `hinge`.",
    "(?:wing|lock|hex|cap|castle|rivet|t-?) ?nuts?": "",
}
OTHER_DRILL = "Its large wheel has teeth on its face (`crown`), and the small ones that turn round a corner run on them by `meshes`; the crank is the one part with a `turns`. Turn it as a whole with \"seen\": 40."


def by_hand(t):
    """a thing that shares its word with a kind and is built otherwise: what to watch when it is drawn, or None"""
    for w, say_ in OTHERS.items():
        if re.fullmatch(r"(?:[a-z0-9-]+ )*(?:%s)" % w, t):
            return say_ or (OTHER_DRILL if re.search(r"(?:hand|breast|beater) drills?$", t) else "")
    k = named(t)
    if k in ("hand-tool", "round", "canister", "jar", "open-blades", "hanging", "box", *ORGANS) and re.match(r"(?:[a-z0-9-]+ )*?(?:%s) " % BY_HAND, t + " "):
        return OTHER_DRILL if re.search(r"drills?$", t) else ""
    return None


# what to make of one that is less obvious
HINTS = {
    "eye(?: ?ball)?": "It lies: write \"orientation\": \"horizontal\" and take out `floats`; the light comes in at s = 0. Read examples/eye.json, a finished one: its wall of three `coats`, `vessels` from one point, `folds` and `threads` round the lens, flat muscles, a pupil that `swells`.",
    "heart": "Four rooms in one muscle: replace the starter's turned wall by a `body` with a hollow for each room, the right ventricle `beside` the left one's wall. Two valves of `leaves` on cords, two of `pockets`, one `clock` for the whole beat. Blue blood goes through the right side to the lungs, red blood through the left side to the body. Read examples/heart.json, a finished one. Say what is left out.",
    "(?:knee|hip|elbow|shoulder|finger|thumb|ankle|wrist|jaw|toe|hinge|ball and socket|joint)(?: joint)?": "One bone stands still, the other has a `move` that swings through its whole real range about the middle of the round end; ligaments, tendons and muscles are tubes `tied` to it, and follow.",
    "spine|backbone|vertebrae?": "Draw three to five vertebrae: each a bone of its own that `rides` on the one below and swings a little, a soft disc between each two, the cord and its nerves behind them.",
    "kidney": "Cones are one inlay in the wall, `knots` and `tubes` are its fine filters, the funnel is a hollow with a branch to each cone, arteries run over the cut face.",
    "lung|liver|brain|spleen|pancreas|gland": "Its outline is a body of a few limbs; what differs inside it are `inlays`, and its smallest pieces are `units` (`sacs` of a lung, `cells` of a liver); vessels run over the cut face.",
    "stomach|intestine|gut": "A body whose hollow follows it with a smaller radius: a `lining` and a `skin` as thin coats, `folds` along the hollow, `vessels` over the outside, `units` for the glands in its wall. What squeezes `swells` by a `clock`.",
    "bladder": "It is round: a wall in `coats` as in the starter, its lining in folds, the two pipes that lead in and the one that leads out.",
    "tooth|teeth|molar|skin|bone|femur": "Layers one inside the other: one body, and an inlay by `inset` or by limbs for each tissue in it, the innermost last.",
    "volcano": "The mountain is one thick turned shape in `rock`, with the pipe and the chamber as its hollow; the lava is `contents` in `lava`, its level by the control. Name the mountain's own layers.",
    "thermos|vacuum (?:flask|bottle)": "The gap between the two walls is empty: say so in a label, and draw nothing in it.",
    "(?:light |incandescent |halogen )*bulb": "The glass is a turned shape in `glass`; the filament a `coil` in `hot-wire` with `motion.glow`, and then a switch as control.",
    "(?:steam |clothes |electric |flat )*iron": "Its sole is a plan pointed at the front, and so is its case. The water in its tank is a `plate` in `water`, the steam a flow of kind `steam`.",
    "vacuum(?! pump)": "The hose comes in at s = 0, then the bag or the bin, a filter, the fan, the motor, and the air leaves at the back. A hand-held one has no hose, no wand and no wheels: take them away, and its nozzle is the front of the case.",
    "hoover": "The hose comes in at s = 0, then the bag or the bin, a filter, the fan, the motor, and the air leaves at the back.",
    "(?<!cordless )drill(?! press)": "With a cord it has one pair of plain gears, as the starter has. With a battery its gears are closed in: ask for \"cordless drill\".",
    "cordless (?:\\w+[- ])*(?:drill|screwdriver|driver|wrench)": "The guide has the exact edit, A cordless one: the cord and the pair of gears go, a closed gear case and a battery under the grip come. Keep the grip cut open.",
    "(?:hand |handheld |hand-held |electric )*mixer": "It has two beaters on shafts of their own, turning opposite ways, which the starter has not: py scripts/start.py --section \"Two beaters\" prints the exact pieces to put in. The worm gear of a real one is not drawn: a closed gear case stands for it.",
    "electric screwdriver": "As a drill with a short blade in place of the bit; with a battery its gears are closed in (guide, A cordless one).",
    "toothbrush|shaver|razor|trimmer|clipper": "Its brush or its blade goes to and fro: guide, A part that rocks or vibrates.",
    "dryer": "Air goes straight through its case, so the kind is this one and not `hand-tool`; its handle is a plate that hangs at phi 90, cut open on its switch and wires (guide, A handle cut open).",
    "blower": "As a hair dryer without the heater: a fan at the inlet, a long outlet pipe, a handle on top.",
    "torch": "The bulb and its mirror at the right end (\"face\": \"end\"), the batteries behind it; no fan, no flow of air.",
    "flashlight": "The bulb and its mirror at the right end (\"face\": \"end\"), the batteries behind it; no fan, no flow of air.",
}
SPEC = ["Frame and units", "What the build does for you", "Materials and roles", "Shapes", "One body", "Pictures", "Strips and rows", "Limits in one place"]
AUTHORING = ["1.", "2.", "6.", "7.", "8.", "10.", "Pitfalls"]       # (section 9, on writing, is in SKILL.md)
TABLES = ["top", "meta", "cut", "material", "spool", "motion", "drive", "q-table", "q-lag", "q-sum", "q-mul", "q-abs", "gauge", "part", "radius-wall", "flow-band", "flow-path", "flow-part", "label", "name",
          "step", "step-flow", "mark-turn", "mark-push", "lens-look", "lens-top", "box", "box-wide", "frame-strip", "frame-row", "source", "book-scene", "book-note", "solid", "fact"]


def python(windows=os.name == "nt", which=shutil.which):
    """what starts Python 3 on this computer"""
    names = ("py", "python", "python3") if windows else ("python3", "python")
    return next((n for n in names if which(n)), names[0])


def runs(at):
    """does this program start? The aliases that Windows keeps for Python (WindowsApps) may only point to the Store, or be shut to a sandbox"""
    try:
        return subprocess.run([at, "-c", ""], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


COMMAND = []


def command(windows=os.name == "nt", which=shutil.which, runs=runs, own=sys.executable):
    """how a command begins here: with that name, or where no such name starts Python with the full path of the one that runs this"""
    alias = lambda at: "windowsapps" in at.lower()
    name = python(windows, which)
    if not windows or not own or which(name) and not alias(which(name)):
        return name
    name = next((n for n in ("py", "python", "python3") if which(n) and (not alias(which(n)) or runs(which(n)))), None)
    own = pathlib.PureWindowsPath(own).as_posix()
    return name or ('"%s"' % own if " " in own else own)


def with_python(t, py=None):
    """the commands in a text with this computer's own name for Python"""
    if py is None:
        COMMAND[:] = COMMAND or [command()]
        py = COMMAND[0]
    return re.sub(r"\b(?:py|python3|python) (?=scripts/\w+\.py)", py + " ", t.replace(" (`python3` elsewhere)", ""))


def whole(t):
    """the commands in a text with the full path of the scripts, so that they work from any folder"""
    at = HERE.as_posix()
    at = '"%s/' % at if " " in at else at + "/"
    return re.sub(r"%s scripts/(\w+\.py)" % re.escape(with_python("py scripts/x.py").rsplit(" ", 1)[0]), lambda m: "%s%s%s" % (with_python("py scripts/x.py").replace("scripts/x.py", at), m.group(1), '"' if at[0] == '"' else ""), with_python(t))


def say(t):
    """print, with commands that work from where the reader stands"""
    print(with_python(t) if pathlib.Path.cwd() == ROOT else whole(t))


def load(kind):
    return json.loads((STARTERS / (kind + ".json")).read_text(encoding="utf-8"))


# ---------------- what is still the starter's (asked by validate.py) ----------------
def held(v, path=""):
    """[(path, text)] of the texts that still say what belongs there"""
    if isinstance(v, str):
        return [(path, v)] if HOLD.search(v) else []
    if isinstance(v, dict):
        return [x for k, w in v.items() for x in held(w, "%s/%s" % (path, k) if path else str(k))]
    if isinstance(v, list):
        return [x for i, w in enumerate(v) for x in held(w, "%s/%d" % (path, i))]
    return []


def named(title, kind=None):
    """the kind whose list names this machine (or: is it on the list of this kind?); None when no list does. "The fan of a hair dryer" is a fan"""
    import mech
    t, best = mech.heads(title), None
    for k, w in WORDS.items():
        for m in re.finditer(r"\b(?:%s)(?=e?s?\b)" % w, t):
            if k in ("still", *ORGANS) and not re.fullmatch(r"e?s?", t[m.end():]):       # an ear thermometer is no ear
                continue
            if best is None or (m.end(), m.end() - m.start()) > best[:2]:
                best = (m.end(), m.end() - m.start(), k)
    return bool(best and best[2] == kind) if kind else best and best[2]


# ideas: nothing to cut open. Each with a thing that can be drawn in which it is at work, where there is a plain one
IDEAS = {"(?:air |water |gas |atmospheric )?pressure": "a bicycle pump", "feedback(?: loop)?": "a kettle that switches itself off", "(?:heat )?insulation": "a thermos", "(?:heat )?(?:conduction|convection)": "a kettle", "electromagnetism|induction": "an electric motor",
         "lift|aerodynamics|thrust": "a jet engine", "torque|leverage|friction": "a drill", "buoyancy": "a submarine", "combustion": "a petrol engine", "vision|sight|optics|refraction": "an eye", "digestion": "a stomach", "(?:blood )?circulation": "a heart",
         "derivative|integral|calculus|probability|infinity|number|equation|algebra|geometry|theorem|function|vector|matrix|limit": "", "inflation|economy|market|money|trade|debt|interest(?: rate)?|supply and demand|tax(?:es)?|capitalism": "", "immunity|evolution|natural selection|heredity|memory|consciousness|emotion|sleep|photosynthesis|metabolism": "",
         "gravity|energy|entropy|time|relativity|force|momentum|quantum .*|light|sound|heat|electricity|magnetism|temperature": "", "democracy|law|justice|love|freedom|language|history|religion|politics|algorithm|recursion|encryption|machine learning|climate change|weather": ""}
IDEA_ENDS = r"(?:[a-z]+(?:ism|ness|ology|ability|ivity|unity|cracy|onomics|omics))"


def idea(title):
    """an idea is no thing: (is it one?, a thing in which it is at work, or "")"""
    import mech
    t = mech.heads(title)
    for w, thing in IDEAS.items():
        if re.fullmatch(r"(?:%s)" % w, t):
            return True, thing
    return bool(re.fullmatch(r"(?:[a-z]+ ){0,2}" + IDEA_ENDS, t)), ""


def places(d):
    """every drawn piece as (type, name, the box it fills, measured by the size of the whole machine)"""
    import copy
    import expand
    import body
    import mech
    import outline as OL
    import soft
    import tissue

    class Quiet:
        errors, warnings, notes = [], [], []

        def err(self, *a):
            pass
        warn = err
    d = copy.deepcopy({k: d[k] for k in ("walls", "cut", "parts", "spools", "axes", "links", "cycle", "orientation") if k in d})
    any_keys, known, cuts = lambda *a: True, dict(body.KNOWN), dict(body.CUTS)      # (the bodies of the subject in hand stay known)
    for p in d["parts"]:        # (vessels lie on a wall that is compared itself)
        p["shapes"] = [sh for sh in p["shapes"] if sh["type"] not in ("vessels", "units", "inlay")]
    tissue.coats(Quiet(), d, any_keys)
    if not any("radii" in l for p in d["parts"] for sh in p["shapes"] if sh["type"] == "body" for l in sh["limbs"]):      # (else they have been worked out already)
        body.expand(Quiet(), d, any_keys)
    tissue.sheaths(Quiet(), d, any_keys)
    for p in d["parts"]:
        for sh in p["shapes"]:
            if sh["type"] == "tube":
                soft.check_limb(Quiet(), "", sh)
    expand.expand(Quiet(), d, any_keys)
    tissue.expand(Quiet(), d, OL.Frame(d), any_keys)
    if d.get("axes"):
        mech.attach(d)
    got = []
    for p in d["parts"]:
        for s in p["shapes"]:
            q = OL.sample_parts(dict(d, parts=[dict(p, shapes=[s])]), 0.5, 12)
            if q:
                got.append((s["type"], s.get("name") or p["id"], [f(a[i] for a in q) for i in range(3) for f in (min, max)]))
    lo, hi = [min(g[2][2 * i] for g in got) for i in range(3)], [max(g[2][2 * i + 1] for g in got) for i in range(3)]
    L = max(max(b - a for a, b in zip(lo, hi)), 1e-6)
    body.KNOWN.clear()
    body.KNOWN.update(known)
    body.CUTS.clear()
    body.CUTS.update(cuts)
    return [(t, n, [(b[j] - lo[j // 2]) / L for j in range(6)]) for t, n, b in got]


def kept(now, was):
    """the starter's pieces of which this machine still has one of the same type, about as large and about where it was"""
    def share(a, b):
        r = 1.0
        for i in (0, 2, 4):
            r *= max(0.0, min(a[i + 1], b[i + 1]) - max(a[i], b[i]) + 0.02) / (max(a[i + 1], b[i + 1]) - min(a[i], b[i]) + 0.02)
        return r ** (1 / 3)
    left, out = list(now), []
    for t, n, b in was:
        q = max((x for x in left if x[0] == t), key=lambda x: share(x[2], b), default=None)
        if q and share(q[2], b) >= 0.6:
            left.remove(q)
            out.append(q[1])
    return out


def another(R, d):
    """a starter bent into a machine of another kind: the title names one thing, the drawing still shows the other"""
    title, own = LA.thing(d), d.get("starter")
    if d.get("space"):
        return
    if HOLD.search(str(d["meta"]["title"])) or own and named(title, own):
        return
    right = named(title)
    if not right and not own:
        return
    now = places(d)
    for k in [own] if own else [k for k in KINDS if k not in (right, "still", "free", *ORGANS)]:      # (these two have few and plain pieces: any round body is like them by chance)
        was = places(load(k))
        same = kept(now, was)
        if len(same) < ALIKE * len(was):
            continue
        what = "the title says %s, but the drawing still has the outline of the starter `%s` (%s): %d of its %d pieces stand about where they stood (%s)" % (title, k, KINDS[k][0].split(": ")[-1].split(". ")[0], len(same), len(was), ", ".join(same))
        if right:       # (a file that names no starter may be like one by chance: only a warning then)
            (R.err if own else R.warn)("parts", what, "Such a machine begins from `%s`: py scripts/start.py %s other.json, and draw its own outline. New names on another machine's pieces make a false picture." % (right, right))
        else:
            R.warn("parts", what, "Look at a cutaway drawing of the real thing. If its outline is another, draw that one, from the kind that is built like it (py scripts/start.py lists them); if nothing is near, tell the user so.")
        return


def shapes(d):
    return [json.dumps({k: v for k, v in s.items() if k not in ("name", "material", "materials")}, sort_keys=True)
            for p in d.get("parts") or [] if isinstance(p, dict) for s in p.get("shapes") or [] if isinstance(s, dict)]


def still(R, d):
    """is this file a draft (its title is not written yet)? A finished one may keep nothing of a starter"""
    left = held({k: d.get(k) for k in ("meta", "parts", "labels", "names", "steps", "lens", "boxes", "facts", "motion", "systems", "simplified")})
    title = (d.get("meta") or {}).get("title") if isinstance(d.get("meta"), dict) else None
    if isinstance(title, str) and HOLD.search(title):
        R.warn("meta/title", "THIS IS A DRAFT, NOT A PAGE TO SHOW: %d texts still stand in [square brackets] and say what belongs there" % len(left),
               "Shape the machine first and build as often as you like; then write every text, the title last. Once the title is written, the build refuses what is left of the starter.")
        return True
    if left:
        R.err(left[0][0], "%d text%s still say%s what belongs there: %s" % (len(left), "" if len(left) == 1 else "s", "s" if len(left) == 1 else "", ", ".join(p for p, _ in left[:8]) + (" and more" if len(left) > 8 else "")),
              "Write them; nothing in [square brackets] may stay on a finished page.")
    kind = d.get("starter")
    if kind is None:
        return False
    if kind not in KINDS:
        R.err("starter", "there is no starter %r" % (kind,), "Leave the key as scripts/start.py wrote it: one of %s." % ", ".join(KINDS))
        return False
    s = load(kind)
    for i, (path, pic, own) in enumerate([("boxes/%d" % i, b.get("bookPicture"), s["boxes"][i]["bookPicture"]) for i, b in enumerate(d.get("boxes") or []) if i < 2 and isinstance(b, dict)]
                                         + [("facts/%d" % i, f.get("bookPicture"), s["facts"][0]["bookPicture"]) for i, f in enumerate(d.get("facts") or []) if isinstance(f, dict)]):
        if isinstance(pic, dict) and pic.get("items") == own["items"]:
            R.err(path + "/bookPicture", "the picture is still the starter's cardboard box", "Draw the very thing the words tell about, from the props of the guide or \"made\" from solids.")
    old, now = set(shapes(s)), shapes(d)
    who = [x.get("name") or "a %s of '%s'" % (x.get("type"), p.get("id")) for p in d.get("parts") or [] if isinstance(p, dict) for x in p.get("shapes") or [] if isinstance(x, dict)]
    same = [n for n, x in zip(who, now) if x in old]
    import mech
    name = mech.heads(LA.thing(d))
    if kind in SELF and re.fullmatch(SELF[kind], name):
        if "cordless" in name.split() and "cord" in who:
            R.err("parts", "the title says %s, but the drawing still has the starter's power cord" % title, "Make it a cordless one: the guide has the exact edit (A cordless one).")
        looks = lambda q: json.dumps([[{k: v for k, v in x.items() if k != "name"} for x in p.get("shapes") or []] for p in q.get("parts") or [] if isinstance(p, dict)] + [q.get("materials")], sort_keys=True)
        if looks(d) == looks(s):
            R.warn("parts", "the drawing is the starter piece for piece, in its colours: true, but the same for every %s" % name, "Look at the real object you chose and give it what one would know it by: its colour, an outline of its own, a piece it has. Real ones have, for example: %s. Do not change sizes only to change them." % REAL[kind])
        return False
    if now and len(same) >= SAME * len(now):
        R.err("parts", "the machine is still the starter's: %d of its %d shapes are as they were (%s)" % (len(same), len(now), ", ".join(same)),
              "Give at least %d more of them the sizes and the outline of the real object you chose, and add the pieces it has. The starter only shows how the pieces hold together." % (len(same) - math.ceil(SAME * len(now)) + 1))
    return False


# ---------------- the guide ----------------
def sections(name, kind=None):
    """{heading: text} of a reference file: each heading with what stands under it up to the next one. In a guide what stands
    between `<!-- guide: box jar -->` and `<!-- /guide -->` goes only to the kinds named (-: to none, because a guide says it
    elsewhere or the build says it well enough when it matters), and `<!-- guide says: ... -->` puts a shorter line there"""
    text = (ROOT / "reference" / name).read_text(encoding="utf-8")
    text = re.sub(r"<!-- fields:begin.*?fields:end -->", "", text, flags=re.S)
    if kind:
        text = re.sub(r"<!-- guide: ([^>]*?) -->(.*?)<!-- /guide -->", lambda m: m.group(2) if kind in m.group(1).split() else "", text, flags=re.S)
        text = re.sub(r"<!-- guide says: (.*?) -->", r"\1", text)
        text = re.sub(r"(?m)^ *(?:- |\d+\. )?\n(?<=[-.] \n)", "", text)
        text = re.sub(r" ?`examples/[a-z-]+\.json`(?: and `examples/[a-z-]+\.json`)? (?:is|are) [^.\n]*\.", "", text)
    out, at = {}, [(m.start(), m.group(1)) for m in re.finditer(r"^#{2,3} (.+)$", text, re.M)]
    for i, (p, h) in enumerate(at):
        out[h] = text[p:at[i + 1][0] if i + 1 < len(at) else len(text)].strip()
    return out


def section(words):
    """the sections of the references whose heading begins with these words"""
    got = [t for f in ("spec.md", "authoring.md", "free.md", "flesh.md") for h, t in sections(f).items() if re.sub(r"^\d+[a-z]?\. ", "", h).lower().startswith(words.lower())]
    return "\n\n".join(re.sub(r"<!--.*?-->", "", t, flags=re.S) for t in got[:3])


def pick(have, want):
    got = []
    for w in want:
        h = next((h for h in have if h == w or h.startswith(w)), None)
        if h is None:
            raise SystemExit("the guide names a section that is not there: " + w)
        if h not in got:
            got.append(h)
    return got


def used(d):
    """the field tables of the keys a subject uses"""
    out = []

    def add(k):
        if k not in out:
            out.append(k)
    for k, t in (("axes", "axis"), ("links", ""), ("cycle", "cycle"), ("systems", "system")):
        for t in {"link-" + v["type"]: 0 for v in d[k].values()} if d.get(k) and k == "links" else [t] if d.get(k) else []:
            add(t)
    q = (d.get("motion") or {}).get("quantities") or {}
    for v in q.values():
        add({"pos": "q-abs"}.get(v["type"], "q-" + v["type"]))
    if (d.get("motion") or {}).get("events"):
        add("event")
    for p in d["parts"]:
        if "move" in p:
            add("move-free" if d.get("space") else "move")
        for s in p["shapes"]:
            t = {"cone": "cylinder"}.get(s["type"], s["type"])
            add("solid:" + s["form"] if t == "solid" else "shape:" + t)
            for k, n in (("swells", "coats-swells" if t == "coats" else "swells"), ("coats", "coat"), ("scallop", "scallop"), ("sheath", "sheath"), ("wound", "wound"), ("feet", "housing-feet"), ("vents", "vents"), ("former", "former"), ("windows", "window"), ("flange", "port-flange"), ("pieces", "contents-pieces"), ("clamps", "clamps"), ("shapes", "small")):
                if k in s and not (t == "stand" and k == "feet"):
                    add(n)
            if t == "stand":
                add("stand-plate")
    if any("sweep" in s for s in d["steps"]):
        add("sweep")
    return out


LEAVE = {"sidePictures", "view"}, {"axes", "links", "cycle", "about", "rides"}        # keys that no guide needs, and those only of a machine with a crank or gears


def linked(kind, d):
    return bool(d.get("links")) or "link-gears" in KINDS[kind][3]


# what a guide leaves out of its field tables. PLAIN: keys that every starter already shows. SPARE: keys that few pages need,
# named in one line under their table, unless the kind's own starter uses them
PLAIN = {"top": {"format", "starter", "meta", "walls", "cut", "materials", "spools", "motion", "simplified"}, "lens-top": {"openCaption", "offCaption", "offView"}, "box": {"picture"}, "fact": {"picture"}}
SPARE = {"top": {"hangs", "systems", "outsideStep", "likeness", "floats"}, "meta": {"language", "english", "words"}, "motion": {"glow", "hand"}, "part": {"air", "detail"}, "shape:revolve": {"swells", "curved", "holes", "materials", "faces", "segments", "inner", "windows", "clip", "vents", "scallop"},
         "shape:lathe": {"spline", "segments", "paint"}, "shape:array": {"merge", "phase"}, "small": {"offset", "sides"}, "shape:coil": {"phase", "sides", "clip", "former", "squeeze"}, "shape:tube": {"segments", "sides", "clamps", "wound", "bundles", "tendon", "ends", "roll", "hugs", "sheath", "swells", "tied"},
         "shape:blades": {"chordStep", "thicknessRatio", "mesh", "phase", "follow", "sweep"}, "shape:port": {"name", "fillet", "loose"}, "shape:gear": {"loose"}, "link-gears": {"behind"}, "shape:cylinder": {"sides", "offset", "part"}, "shape:sphere": {"offset"}, "shape:box": {"offset"},
         "flow-band": {"entry", "heat"}, "flow-path": {"spread"}, "step": {"thumb", "crank", "moment", "pan"}, "lens-look": {"marks", "section"}, "box": {"part", "anchors"}, "box-wide": {"part", "anchors"}, "fact": {"part"}, "frame-strip": {"notes"},
         "book-scene": {"fov", "fit", "zoom", "shade", "patch"}, "solid": {"patternSize", "color2"}, "drive": {"off"}, "q-lag": {"off", "snap"}, "material": {"seams", "ribs", "rivets"}, "name": {"anchors"}}
SPARE["top"].add("credits")
NEEDS = {"crank": {"systems", "outsideStep", "hand", "crank", "moment"}, "rooms": {"systems", "outsideStep"}, "still": {"swells", "curved"}, "free": {"anchors", "glow"}, **{k: {"likeness", "floats", "swells", "bundles", "tendon", "ends", "roll", "sheath", "tied", "anchors"} for k in ("solid-organ", "joint")}, "organ": {"swells", "curved", "likeness", "floats", "scallop", "bundles", "tendon", "ends", "roll", "hugs", "sheath"}}

FEWER = {"organ": {"spool", "flow-band", "flow-part", "mark-turn", "radius-wall"}}      # tables that a kind has no use for: nothing in an organ turns
FAR = {k: {"Vehicles and engines", "Tools and appliances", "Outdoors", "Water"} for k in ("organ", "solid-organ", "joint")}        # props that are far from its topics; --props finds them


def keys_of(v):
    """every key that a file uses"""
    return set(v) | {q for w in v.values() for q in keys_of(w)} if isinstance(v, dict) else {q for w in v for q in keys_of(w)} if isinstance(v, list) else set()


# keys that only a file placed by x, y and z has: no other kind's guide speaks of them
SPACE = {"top": {"space", "seen", "lean"}, "part": {"rides", "fade", "shift"}, "cut": {"boxes"}, "motion": {"play", "position"}, "gauge": {"words", "from", "to", "unit"}, "step": {"play"}, "likeness": {"size"}, "flow-path": {"sharp"}, "shape:tube": {"tied", "flesh"}}

SPACE["shape:tube"].add("trunk")

ONLY_ROUND = {"top": {"walls", "spools", "face", "hangs", "detail", "systems"}, "cut": {"layers"}, "motion": {"hand"}, "part": {"air", "detail"}, "step": {"cut", "crank", "moment", "pan", "thumb"}, "lens-look": {"marks", "section", "recipe", "from"}, "label": {"slot"}, "glow": {"s", "r"}}      # and keys it has no use for


# keys of tissue that belong to a file described round one axis
TURNED = {"shape:tube": {"segments", "sides", "clamps", "wound", "about", "rides", "hugs", "with", "clip"}, "shape:vessels": {"clip"}, "shape:folds": {"outline", "side", "clip"}, "cut-box": set()}


def rows_of(key, crank=True):
    import fields
    _, title, rows, snip = next(s for s in fields.SECTIONS if s[0] == key)
    rows = [(*r[:2], "none", *r[3:]) if r[0] == "type" else r for r in rows]
    return title, [r for r in rows if (r[0] != "type" or key.startswith("mark-")) and not (key == "top" and r[0] in LEAVE[0]) and (crank or r[0] not in LEAVE[1] or not (key == "top" or key.startswith("shape:") or key == "small"))], snip


def line(r):
    k, t, dflt, about = r
    return "- `%s`: %s%s%s" % (k, t, "" if dflt == "none" else "; required" if dflt == "required" else "; default " + dflt, ". " + about if about else "")


def table(key, shared=(), crank=True, kind=None, uses=()):
    """one field table, a line for each key; the keys that many shapes share only by their names, and in a guide (kind) the
    keys that hardly any page needs too"""
    title, rows, _ = rows_of(key, crank)
    if kind in FLESH:
        spare_ = TURNED.get(key, set()) | ({"wave", "fibres"} if kind == "joint" and key in ("shape:body", "body-inlay") else set())      # (a gut has them, no joint)
        rows = [("cut", "name of one of cut.boxes", r[2], r[3].replace("cut open by this layer", "cut open by that box")) if r[0] == "clip" and key != "shape:vessels" else r for r in rows if r[0] == "clip" or r[0] not in spare_]
        rows = [(r[0], r[1], r[2], r[3].replace("deep points out from the axis; this turns", "deep runs toward the reader; this turns").replace("; only with a control (`motion.drive`)", "")) for r in rows if not (r[0] == "cut" and key == "shape:folds") and not (r[0] == "clip")]
    if kind in XYZ:          # there a place is always x, y and z
        xyz = lambda t: t.replace("points [r, s, phi]", "points [x, y, z]").replace("[r, s, phi, how wide]", "[x, y, z, how wide]").replace("[r, s, phi]", "[x, y, z]").replace("; any inside the cut wedge are skipped, and with none left the build picks a visible point of the part", "")
        rows = [(r[0], "point [x, y, z]" if r[1] == "point" else xyz(r[1]).replace("1 to 16 (32 with `space`)", "1 to 32").replace("object; with `space` also a list", "object, or a list"), r[2], xyz(r[3]).replace("with `space`: ", "").replace(" with `space` also", "").replace("in a file with `space`", "here").replace("a small nudge (turn -22..12 with the face at the end)", "a small nudge to the reader's place")) for r in rows]
    rows = [r for r in rows if not (kind and kind not in XYZ and r[0] in SPACE.get(key, ()) or kind in XYZ and r[0] in ONLY_ROUND.get(key, ()))]
    rows = [r for r in rows if not (kind and key == "top" and r[0] in ("floats", "likeness") and kind not in ("still", *ORGANS))]
    if kind and kind not in XYZ:
        rows = [(r[0], re.sub(r" \(32 with `space`\)|; with `space` also a list of up to 6", "", r[1]), r[2], re.sub(r"; with `space` leave s and r out: `hot-wire` glows wherever it is" + ("" if kind == "still" else r"|; only with a control \(`motion.drive`\)") + "|; with `space` also a part: its swing in degrees", "", r[3])) for r in rows]
    if key == "likeness":        # (the table of measures knows the body alone, and only its kinds are asked for proportions)
        rows = [r for r in rows if not (kind == "free" and r[0] in ("proportions", "structure"))]
    spare = [r[0] for r in rows if (r[0] in SPARE.get(key, ()) or kind == "free" and key == "motion" and r[0] in ("drive", "running", "events")) and r[0] not in uses and r[0] not in NEEDS.get(kind, ())] if kind else []
    rows = [r for r in rows if r[0] not in spare and not (kind and r[0] in PLAIN.get(key, ()))]
    also = [r[0] for r in rows if r in shared]
    return "**%s**%s\n" % (title, " and " + ", ".join("`%s`" % k for k in also) if also else "") + "\n".join(line(r) for r in rows if r not in shared) + ("\n- rarely: %s" % ", ".join("`%s`" % k for k in spare) if spare else "")


def props(kind=""):
    """the picture library in one line a prop (organs and bones only for a page about one)"""
    P = json.loads((HERE / "props.json").read_text(encoding="utf-8"))
    drinks, groups = P["props"]["mug"]["params"]["drink"], {}
    for n, p in P["props"].items():
        if p["group"] != "People" and p["group"] not in FAR.get(kind, ()) and (kind in ("", *ORGANS) or p["group"] != "The body"):
            own = ", ".join(k + (" (%s)" % v[5:].replace("|", ", ") if v.startswith("enum:") and v != drinks else "") for k, v in p["params"].items() if isinstance(v, str) and k != "color")
            plain = set(re.findall(r"[a-z]+", p["about"])) <= {w.lower() for w in re.findall(r"[A-Z]?[a-z]+", n)} | {"a", "an", "some"}        # `mug`: a mug
            groups.setdefault(p["group"], []).append("`%s`%s%s" % (n, "" if plain else " " + p["about"], " [%s]" % own if own else ""))
    return "Colours (most props take a `color`): %s. Surfaces of solids: %s. A `drink`: %s.\n\n" % (", ".join(c for c in P["paints"] if not re.match("skin|hair|cream2", c)), ", ".join(P["surfaces"]), drinks[5:].replace("|", ", ")) + "\n\n".join("**%s**: %s." % (g, "; ".join(L)) for g, L in groups.items())


# how to find a page that a box or a proportion may stand on, for every guide with words in it
FIRM = """**Firm sources.** A box and a proportion need a firm page; an encyclopedia anyone can edit does for a fun fact only. Search the thing's name with `patent` (how a mechanism works), `review article` or `PMC` (organs, animals, filters), `NASA`, `EPA`, `NOAA` or `navy manual` (engines, air, sea), `service manual` or the maker (household machines), `museum` (old things). `quotes.py` reads web pages, PMC articles (`https://pmc.ncbi.nlm.nih.gov/articles/PMC4643806/`) and Google Patents (the address that ends in `/en`), but no PDF: find the same text as a web page (the article in PMC, a report's abstract, an old manual copied out). When a page turns it away, take another. Not firm: other wikis, question sites, shops, blogs without a named expert, pages written by a machine. **If the firm page says less than your caption, change the caption.**"""


def guide(kind, subject="subject.json"):
    if kind in XYZ:
        return free_guide(subject, kind)
    about, spec, authoring, more = KINDS[kind]
    d, S, A = load(kind), sections("spec.md", kind), sections("authoring.md", kind)
    uses = keys_of(d)
    two = kind in SPLIT         # its words and pictures stand in a second file
    s_, a_ = pick(S, SPEC[:-3] + spec + (SPEC[-1:] if two else SPEC[-3:])), pick(A, [h for h in AUTHORING[:2] + authoring + AUTHORING[2:] if not (two and h in ("8.", "10."))])
    tabs = []
    for k in TABLES[:TABLES.index("part") + 1] + used(d) + more + TABLES[TABLES.index("part") + 1:]:
        if k not in tabs and k not in FEWER.get(kind, ()) and not (two and k in WORD_TABLES):
            tabs.append(k)
    count = {}
    for k in tabs:
        if k.startswith("shape:"):
            for r in rows_of(k, linked(kind, d))[1]:
                count[r] = count.get(r, 0) + 1
    shared = [r for r, n in count.items() if n >= 3]
    import fields
    out = pathlib.PurePath(subject).with_suffix(".html").name
    top = """# Guide: %s

For %s.

**Make a first build before you read on.** `%s` is a complete, valid file:

1. `py scripts/build.py %s -o %s`, and look at the draft (`py scripts/look.py %s` makes a picture of every view): which of its pieces does your real machine have?
2. Take away the pieces it does not have, with their `labels`, `names` and `zone`s.
3. Give the outer case (%s) the real object's outline, and the inside table in `walls` the same bend.
4. Give it its own colours (`material`), then the pieces the starter lacks, one or two at a time.
5. End the wedge in `cut` beside whatever sits on the wall (a handle at phi -90: `[-75, 35]`), else that piece loses its hold.

**Build after every one of these.** While the title stands in [square brackets] each build is a draft. When a change makes the picture worse, take it back.

**Does it turn the right way?** `py scripts/look.py %s --moments` (`--step 3`, `--step all`) shows moments of the running page side by side and says which way each thing goes: hold that beside the real one.

**Then read on as far as `## Field tables`** (about %d KB); the tables and the props after it are for looking up: search this file for a key, or `py scripts/start.py --table loft coil`, `--props soap box`, `--section "Side pictures"`. Leave `reference/`, `examples/` and the code closed until a build message names a section.

**Is this the right kind?** If your machine only shares a part with the ones above, run `py scripts/start.py "name of the machine"`. This starter under another name is refused, and so is a page with 6 in 10 pieces untouched. Only the very machine it draws may keep them.

**Then the words**

1. Every text in [square brackets] says what belongs there. Not in English: see SKILL.md.
2. Boxes and facts: **first look at what can be drawn** (the props at the end; `py scripts/start.py --props word word`), then look for a true story about one of these things. `py scripts/quotes.py "ADDRESS" word word` prints a page's own sentences, `py scripts/quotes.py %s` checks your quotes.
3. Lengths: see Limits in one place, below.
4. The title last. From then on the build refuses what is left of the starter: brackets, cardboard boxes, untouched pieces.

%s
""" % (kind, about, subject, subject, out, out, next(("`%s`" % s["name"] for p in d["parts"] for s in p["shapes"] if s.get("name") and (s.get("outer") or s["type"] == "housing")), "its largest piece"), out, 0, subject, FIRM)
    if not d.get("spools"):
        top = re.sub(r"(?s)\*\*Does it turn the right way\?\*\*.*?\n\n", "", top)
    if kind in ("still", "organ"):
        top = top.replace("machine", "thing")
    if two:
        a, b = top.index("**Then the words**"), top.index("**Is this the right kind?**")
        top = top[:a].replace("the tables and the props after it are for looking up: search this file for a key, or `py scripts/start.py --table loft coil`, `--props soap box`, `--section \"Side pictures\"`. (they print what is not here too).", "the tables after it are for looking up: search this file for a key, or `py scripts/start.py --table vessels tube` (it prints what is not here too).") \
            + "**`%s` is for later**: texts, side boxes, facts and their pictures. Open it when the drawing stands; the title comes last.\n" % (pathlib.PurePath(subject).stem + "-words.md")
    bare = lambda t: re.sub(r"^(#+ )\d+[a-z]?\. ", r"\1", t)        # (the numbers of authoring.md's sections: a guide has only some of them)
    near = lambda t: re.sub(r"`reference/spec\.md`, ([^,.]+)[,.]", lambda m: "%she section %s above" % ("T" if m.start() == 0 or t[m.start() - 2:m.start()] == ". " else "t", m.group(1)) if m.group(1) in s_ else m.group(0), t)
    parts = [top] + [S[h] for h in s_] + [near(bare(A[h])) for h in a_] + ["## Field tables\n\nEach line: the key, its type or range, required or its default, what it does. Every shape begins with its `type`. What the starter already shows is left out; what is needed `rarely` is only named (--table prints it).\n\n**Keys that many shapes share** (each shape's line says which it takes)\n" + "\n".join(line(r) for r in shared) + "\n\n" + "\n\n".join(table(k, shared if k.startswith("shape:") else (), linked(kind, d), kind, uses) for k in tabs),
                                                              "" if two else "## Props for the pictures\n\nEach as `{\"prop\": \"name\", \"at\": [x, z], \"turn\": degrees, \"scale\": 1}` with its own keys; sizes are the real ones, in metres.\n\n" + props(kind)]
    text = re.sub(r"\n{3,}", "\n\n", "\n\n".join(parts)) + "\n"
    return text.replace("(about 0 KB)", "(about %d KB)" % round(len(text[:text.index("\n## Field tables")].encode("utf-8")) / 1000), 1)


FREE_TABLES = ["top", "meta", "cut", "cut-box", "material", "motion", "drive", "q-table", "q-lag", "gauge", "position", "part", "move-free", "glow", "flow-path", "label", "name", "step", "step-flow", "mark-push", "lens-look", "lens-top", "likeness"]
SELDOM = {"iris", "belt", "chain", "lens", "crown", "worm", "spiral", "pins", "figures"}, {"drive", "q-lag", "gauge", "position"}          # forms and tables that few things need: the guide names them, --table prints them
SELDOM[0].update({"ring", "bevel"})
WORD_TABLES = ["box", "box-wide", "frame-strip", "frame-row", "source", "book-scene", "book-note", "solid", "fact"]


FLESH_TABLES = ["top", "meta", "cut", "cut-box", "motion", "position", "gauge", "drive", "q-clock", "q-table", "part", "move-free", "shape:body", "body-wave", "body-limb", "body-hollow", "body-inlay", "shape:units", "shape:vessels", "shape:folds", "shape:tube", "sheath", "flow-path", "label", "name", "step", "step-flow", "mark-push", "lens-look", "lens-top", "likeness"]
# the same in fewer words, for the guide of an organ or a joint: what is said there of machines, or was said above
SHORTER = {
    "where the reader stands. Choose the side on which a cut corner lies open; front looks nearly straight at it; 50 is that far round to the right, below 0 to the left": "where the reader stands: the side on which a cut corner lies open; front is nearly straight at it, 50 that far round to the right, below 0 to the left",
    "the two side boxes, each a neighbouring topic; may be left out only with \"facts\": \"offline\", and the page is then incomplete": "two neighbouring topics; left out only with \"facts\": \"offline\", the page then incomplete",
    "the card under the first box: fun facts, or useful ones; \"offline\" only when there is truly no web access": "the card under the first box: fun or useful; \"offline\" only with truly no web access",
    "labels with leaders: one for every part that does something in a step": "one for every part that does something in a step",
    "small labels: bare names for further parts, most wanted first; placed in free room only, the last left out first": "bare names for further parts, most wanted first; where there is room, the last left out first",
    "a clock called play that goes round from 0 to 1; the `when` of a move and the `play` of a step follow it": "the clock play, round from 0 to 1; a move's `when` and a step's `play` follow it",
    "Names alone are spread evenly along the first way out of the part that moves; moments of the clock play, rising, are for several motions in a row": "Names alone are spread evenly along the moving part's first way out; rising moments of the clock play are for several motions in a row",
    "moments from 0 to 1 of the clock (or of `by`), and where the part is then: 0 at rest, 1 moved, never beyond. A third member says how it gets there: \"faster\" (speeds up), \"slower\" (comes to a stop), \"soft\"; else evenly": "moments 0 to 1 of the clock (or of `by`), and where the part is then: 0 at rest, 1 moved, never beyond. A third member says how it gets there: \"faster\", \"slower\" (to a stop), \"soft\"; else evenly",
    "goes round and round about the hinge, without a jump; a motion of its own, beside others in a list": "round and round about the hinge; a motion of its own, beside others in a list",
    "lies on its outline and is pushed along `slide`, or by `swing` about the hinge, as far as that at most": "lies on its outline and is pushed along `slide` or about the hinge by `swing`, that far at most",
    "what its outside is blended from: one for each chamber or lobe that shows": "its outside: one for each chamber or lobe that shows",
    "what is hollow in it. Wall is what the hollows leave, so two of them side by side share one": "its rooms. Wall is what they leave, so two side by side share one",
    "cut: flat, as a vessel cut across; let the hollow run a little past it and it is open": "cut: flat, and open where a hollow runs a little past it",
    "the hollow is then a shape of that name, for labels, `folds` and close-ups": "a shape of that name, for labels, `folds`, close-ups",
    "the inlay is then a shape of that name, for labels and close-ups": "a shape of that name, for labels, close-ups",
    "its shape; they may run on into another hollow (a way through) or out of the body (an opening)": "they may run into another hollow (a way through) or out of the body (an opening)",
    "little tangles of a vessel; tubes that wind, run down and come back; bunches of bubbles; fields with a dot; balls; fine lines side by side through a layer from its outer side in": "see Small things in number",
    "the tissue in which they lie: the wall of a body without its hollows and inlays, or one inlay": "the wall of a body without its hollows and inlays, or one inlay",
    "under the thumbnail; with six steps beside a strip or a row only one short word fits (about 8 letters)": "with six steps beside a strip or a row one short word (about 8 letters)",
    "what one knows the real thing by; the build refuses the page when one of them cannot be seen on the opening page": "what one knows it by; one that the opening page does not show is refused",
    " (amber, for oil that stands in a sump or a tray and is drawn as a plate), `hot-wire`. `hot-wire` is a heating element: it glows red, then orange and yellow, with a haze, as `motion.glow.by` rises, wherever it is, in the drawing and in the lens.": " (amber, standing in a tray, as a plate), `hot-wire` (a heating element: glows as `motion.glow.by` rises).",
    "`plastic-clear` are truly transparent, tinted, brighter at the rim; what is inside shows through them and they hide nothing in a close-up": "`plastic-clear` hide nothing that is inside, in a close-up too",
    "the magnifier on the opening page and while off": "the magnifier on the opening page",
    "usually only a caption: the build chooses the view": "usually only a caption",
    "the plain, correct name, capital first, no punctuation, no codes; needed for a piece": "plain and correct, capital first, no punctuation, no codes; needed for a piece",
    "in a hollow they are cords of muscle that wander and tie together, 3 to 60": "in a hollow, 3 to 60 cords of muscle that wander and tie together",
    "only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine": "only for a thing that really is apart; all else must touch",
    "upright: the axis stands up and s is the height from the base (a blender, a kettle); horizontal: the axis lies left to right": "leave it out: the build goes by the shape",
    "with \"space\": boxes of space taken away from the solids that name them, in place of layers": "boxes of space taken away from all that names them",
    "Labels and names together: at least 6 (one or two fewer for a machine of two or three parts)": "Labels and names together: at least 6",
    "so that it fills the stage. Places stay as they are written; cut it with `front` only": "cut with `front` only",
    "a part: its swing in degrees": "a part: its swing",
    "that part carries this one along; its own `move` then comes on top of it": "that part carries this one; its own `move` comes on top",
    "left out; shapes that wrap round the others are hidden in a whole view anyway": "left out",
    "a pipe with a wall, open inside, so that a flow and a valve can be seen in it": "a pipe with a wall, open inside",
    "the step's moment: these quantities are held while it shows (until the reader moves the control); events are looked at afresh": "held while the step shows, until the reader moves the control",
    "cut open by that box, with the grain of its tissue along the wall; whole without it": "cut open by that box; whole without it",
    "every place in the file is [x, y, z]: right, up, toward the reader. For solids placed freely, see Solids in space": "every place is [x, y, z]: right, up, toward the reader",
    "what the real thing is known by: parts that must be seen on the opening page, and proportions the build measures. See Likeness": "what the real thing is known by. See Likeness",
    "set the drive or a state (a kettle switches itself off)": "set the drive or a state",
    "the part moves between two positions with a quantity (a switch that flips, a disc that snaps)": "the part moves between two positions",
    "the same kinds; required. electric for a circuit or a nerve, light for rays, smoke for burnt gas (grey), powder for ground coffee, flour or dust (brown)": "see What flows; required",
    "a quantity that goes from one value to the other while the step shows, rests, and does it again: a tank that fills": "a quantity that goes from one value to the other while the step shows, rests, and does it again",
}


SPLIT = ("free",) + ORGANS          # kinds with a guide for the drawing and one for the words


def flesh_guide(subject, kind):
    """the guide for an organ with an outline of its own, or for a joint"""
    F, S, name = sections("flesh.md", kind), sections("spec.md", kind), pathlib.PurePath(subject)
    roles = re.sub(r"(?m)^- (?:Plastic|Paint on|Metal|Blades).*\n", "", S["Materials and roles"]) + "\n- Plastics, metals and paint: `py scripts/start.py --section \"Materials and roles\"`."
    F = re.sub(r"(?m)^### ", "## ", "\n\n".join(t for h, t in F.items()))
    top = """# Guide: %s

For %s.

**Make a first build before you read on.** `%s` is a complete, valid file, a plain %s that is none in particular:

1. `py scripts/build.py %s -o %s` (`python3` elsewhere), then `py scripts/look.py %s` for a picture of all its views.
2. Read on as far as `## Field tables` (about %s KB); the tables are for looking up: search this file for a key.
3. Trace your own outline over its body, then its hollows and inner tissues. None of the starter's pieces may stay.

**Build after every change.** While the title stands in [square brackets] each build makes a draft. When a change makes the picture worse, take it back. Write the file by hand: places are plain [x, y, z], as you read them off a section drawing.

**`%s` is for later**: texts, side boxes, facts and their pictures. Open it when the drawing stands. Leave `reference/`, `examples/` and the code closed until a build message names a section. Delete both guides when the page is done.
""" % (kind, KINDS[kind][0], subject, "joint of two bones" if kind == "joint" else "organ", subject, name.with_suffix(".html").name, name.with_suffix(".html").name, "%d", name.stem + "-words.md")
    limits = "## Limits\n\nIntro four lines, about 28 words; 4 to 6 steps, step caption one sentence of about 85 letters; labels 7, each 16 words with its name and 4 or more without; names 8; parts 32; a body has up to 24 limbs."
    tabs = [k for k in FLESH_TABLES if k not in (("move-free", "position", "gauge") if kind == "solid-organ" else ("body-wave",))]
    text = "\n\n".join([top, F, roles, limits, "## Field tables\n\nEach line: the key, its type or range, required or its default, what it does. A solid (a pin, a plate, a screw) may stand among the tissue: `py scripts/start.py --table solid`."] + [table(k, (), False, kind) for k in tabs])
    for long, short in SHORTER.items():
        text = text.replace(long, short)
    text = re.sub(r"\n{3,}", "\n\n", text) + "\n"
    return text.replace("(about %d KB)", "(about %d KB)" % round(len(text[:text.index("\n## Field tables")].encode("utf-8")) / 1000), 1)


def free_guide(subject="subject.json", kind="free"):
    """the guide for things put together from solids: how to draw one"""
    if kind in FLESH:
        return flesh_guide(subject, kind)
    import fields
    F = (ROOT / "reference" / "free.md").read_text(encoding="utf-8")
    F = re.sub(r"(?m)^### ", "## ", F[F.index("### "):])
    S, name = sections("spec.md", "free"), pathlib.PurePath(subject)
    forms = [(k[6:], title, rows) for k, title, rows, _ in fields.SECTIONS if k.startswith("solid:")]
    every = forms[0][2][-9:]        # (the keys that all forms take)
    solids = "**Every solid**\n" + "\n".join(line(r) for r in every) + "\n\n" + "\n\n".join("**%s**\n" % title + "\n".join(line(r) for r in rows[3:-9]) for k, title, rows in forms if k not in SELDOM[0]) + "\n\nThe others: `py scripts/start.py --table %s`. For a page with a slider or a control: `--table %s`." % (" ".join(sorted(SELDOM[0])), " ".join(sorted(SELDOM[1])))
    top = """# Guide: free

For %s.

**Make a first build before you read on.** `%s` is a complete, valid file, a box with a lever:

1. `py scripts/build.py %s -o %s` (`python3` elsewhere), then `py scripts/look.py %s` for a picture of all its views.
2. Read on as far as `## Field tables` (about @@ KB); the tables are for looking up: search this file for a key.
3. Write your own thing in place of the lever and its box. None of the starter's pieces may stay.

**Build after every change.** While the title stands in [square brackets] each build makes a draft, with placeholders for boxes and facts that are not ready. When a change makes the picture worse, take it back. Write the file by hand, without a script.

**`%s` is for later**: texts, side boxes, facts and their pictures. Open it when the drawing stands. Leave `reference/`, `examples/` and the code closed until a build message names a section. Delete both guides when the page is done.
""" % (KINDS["free"][0], subject, subject, name.with_suffix(".html").name, name.with_suffix(".html").name, name.stem + "-words.md")
    limits = "## Limits\n\nIntro four lines, about 28 words; 4 to 6 steps, step caption one sentence of about 85 letters; labels 7, each 16 words with its name and 4 or more without; names 8; parts 32."
    text = "\n\n".join([top, F, S["Materials and roles"], limits, "## Field tables\n\nEach line: the key, its type or range, required or its default, what it does.\n\n" + solids] + [table(k, (), False, "free") for k in FREE_TABLES if k not in SELDOM[1]])
    text = re.sub(r"\n{3,}", "\n\n", text) + "\n"
    return text.replace("(about @@ KB)", "(about %d KB)" % round(len(text[:text.index("\n## Field tables")].encode("utf-8")) / 1000), 1)


def words_guide(subject="subject.json", kind="free"):
    """its second file: the words, the boxes and the pictures beside the drawing"""
    S, A = sections("spec.md", kind), sections("authoring.md", kind)
    bare = lambda t: re.sub(r"^(#+ )\d+[a-z]?\. ", r"\1", t)
    a_ = pick(A, ["8.", "10."])
    top = """# Words and pictures: %s

For when the drawing stands. How the texts should sound is in SKILL.md, Writing like the book.

1. Every text in [square brackets] says what belongs there; for a page that is not in English see `py scripts/start.py --section "The page's language"`. Lengths: intro four lines, about 28 words; box title 4 words and about 20 letters, of a strip or a row 6 and 35 (it must fit its line by width); box caption 14; fact 18; an entry of `simplified` one sentence of up to 14 words, 1 to 3 of them.
2. Boxes and facts: **first look at what can be drawn** (the props at the end; `py scripts/start.py --props word word`), then look for a true story about one of these things. `py scripts/quotes.py "ADDRESS" word word` prints a page's own sentences, `py scripts/quotes.py %s` checks your quotes. What the props lack is put together with `made` from solids.
3. The title last. From then on the build refuses what is left of the starter: brackets, cardboard boxes, untouched pieces.

%s%s""" % (kind, subject, FIRM, " Sizes of the body: `py scripts/measures.py knee`." if kind in ORGANS else "")
    xyz = lambda t: t.replace("(points `[r, s, phi]`)", "(points `[x, y, z]`)").replace("each with two or three anchors facing the reader (phi between -70 and -20 is the upper front; through the cut, inner parts show at phi near -40; on a part at phi 90, its side is at about phi 80). Leave `slot` out.", "without `anchors` and `slot`: the build finds a point the reader sees.")
    text = "\n\n".join([top] + [xyz(S[h]) for h in pick(S, ["Pictures", "Strips and rows"])] + [xyz(bare(A[h])) for h in a_] + ["## Field tables\n\n" + "\n\n".join(table(k, (), False, kind) for k in WORD_TABLES), "## Props for the pictures\n\nEach as `{\"prop\": \"name\", \"at\": [x, z], \"turn\": degrees, \"scale\": 1}` with its own keys; sizes are the real ones, in metres.\n\n" + props(kind)])
    return re.sub(r"\n{3,}", "\n\n", text) + "\n"


def find(title):
    """what to begin one named machine from, in a few printed lines"""
    import mech
    t, hard = mech.heads(title), mech.hard(title)
    if hard and hard[1]:
        say("NOT DRAWN: %s: %s not drawn. Tell the user so in one sentence, and offer one organ of it, cut open: an eye, a heart, a tooth, a knee joint." % (title, hard[0]))
        return 1
    if hard:
        say(free(title, t))
        return 0
    other = by_hand(t)
    if other is not None:
        say(free(title, t, other))
        library(title)
        return 0
    k = named(title)
    if k == "box":
        say(free(title, t))
        say("(For a plain case with little in it that moves there is a smaller starter, `box`: py scripts/start.py box subject.json. With much inside or parts that swing and slide, `free`.)")
        library(title)
        return 0
    if k:
        import validate
        up = validate.stands_up(title) and load(k).get("orientation") != "upright"
        say("%s: begin from `%s`.%s%s\nThen: py scripts/start.py %s subject.json" % (title, k, "".join(" " + h for w, h in list(HINTS.items()) if re.search(r"\b(?:%s)\b" % w, t))[:600],
                                                                   " It stands up, and the starter lies: write \"orientation\": \"upright\" (guide, A slender machine that stands)." if up else "", k))
        if k not in ORGANS:
            say("This kind is for %s. If yours is built otherwise, or its parts hang on levers and hinges, begin from `free`, which takes any solids." % KINDS[k][0].split(": ")[0])
        else:
            import measures
            known = measures.called(title)
            say("\nMeasures from published studies (py scripts/measures.py %s prints them again):\n%s" % (known, measures.listed(known)) if known else "\nThe table of measures (py scripts/measures.py) has nothing on it: take its sizes from a page you have read, and name that page.")
        library(title)
        return 0
    if idea(title)[0]:
        thing = idea(title)[1]
        say("NOT A THING: %s is an idea, and this skill draws things, not ideas. Tell the user so in one sentence, and offer to draw a named object in which the idea is at work%s. Begin only when the user names one or agrees to one; then ask again with the object's name."
              % (title, ": %s, for example" % thing if thing else " (ask which one; choose none for them)"))
        return 1
    say(free(title, t))
    return 0


def library(title):
    import scenes
    got = scenes.nearest(title, 6)
    if got:
        say("\nFor the side pictures the library has, near these words: %s. More: py scripts/start.py --props word word" % ", ".join("`%s` (%s)" % (p, re.split(r"[:,;]", scenes.PROPS[p]["about"])[0]) for p in got))


def free(title, t, more=""):
    """the way in for everything that no kind describes"""
    word = " " + more if more else next((" " + h for w, h in ADVICE.items() if re.fullmatch(r"(?:%s)s?" % w, t)), "")
    return """%s: begin from `free`: you place plain solids in space (boxes, outlines with a depth, turned shapes, rods, springs, lenses), and labels, steps, close-ups and the cutaway work on them.%s
First look at a section drawing of one, if you can open one, and answer in a line each:
  What does everything in it follow: a way through (light, water, a key), one action (a push), layers, or a round?
  What moves, about what or along what, and in which order?
  By which five things would a child know it from outside? How wide, high and deep is it?
Then: py scripts/start.py free subject.json""" % (title, word)


CHOOSE = """
  Does a round body lie along one line, with a motor in it or something streaming through?   round
  Is it held by a grip below its motor, with a turning tool at its front?                    hand-tool
  Does its case roll on wheels and draw air in through a hose?                               canister
  Does it stand on a base, with food or liquid in a vessel?                                  jar
  Is it a plain case with flat sides and little in it that moves?                            box
  Does a crank move one upright piston?                                                      crank
  Does a hand push a piston?                                                                 hand-pump
  Do its blades turn in free air?                                                            open-blades, or hanging
  Is it a long round hull with rooms or tanks in it?                                         rooms
  Is it round, with layers, walls or hollows, and nothing in it that moves?                  still
  Is it an eye, a heart, or another organ round about one line?                              organ
  Is it any other organ, a bone or a tooth?                                                  solid-organ
  Do two bones turn on one another in it?                                                    joint
  Anything else, or does none of these fit it plainly?                                       free

An idea (pressure, inflation) is not a thing: say so in one sentence and offer a named object in which it is at work. A starter
gives the way pieces are written, never the outline: a machine of another kind made from its pieces under new names is a false
picture, and the build refuses it."""


def tables(k):
    """the field tables that a word may mean: "box" is the shape and the side box, "array.shapes" a list inside a shape"""
    import fields
    flat = lambda t: re.sub(r"[\[\]]|\.NAME", "", t.lower())
    return [key for key, title, _, _ in fields.SECTIONS if key in (k, "shape:" + k, "solid:" + k, "q-" + k, "link-" + k) or k == "solid" and key.startswith("solid:") or flat(title) == flat(k) or re.match(r"shape: (?:\w+ and )?%s\b" % re.escape(k.lower()), title) or flat(title).split(" ")[0] == flat(k)]


def main(argv):
    LA.any_letter()
    if len(argv) == 1:
        say("What to begin from? Ask by its name first: py scripts/start.py \"vacuum cleaner\"\n\nThe kinds:\n")
        for k, v in KINDS.items():
            say("  %-12s %s" % (k, v[0]))
        say("\nWhen yours is not named, choose by how it is built, not by a part they share:\n%s\n\nThen: py scripts/start.py KIND subject.json" % CHOOSE)
        return 0
    if argv[1] == "--table" and len(argv) > 2:
        import fields
        have = [s[0] for s in fields.SECTIONS]
        for k in argv[2:]:
            got = sorted(tables(k), key=lambda q: not q.startswith("shape:"))
            inside = [] if got else [(title, r) for key, title, rows, _ in fields.SECTIONS for r in rows if r[0].lower() == k.lower() and not key.startswith("solid:")]
            say("\n".join(table(q) + "\nExample: %s\n" % rows_of(q)[2] for q in got) if got else "`%s` is a key in these tables (py scripts/start.py --table prints each by its name):\n%s\n" % (k, "\n".join("**%s**\n%s" % (t_, line(r)) for t_, r in inside)) if inside else "There is no table %s. There are: %s\n" % (k, ", ".join(h.replace("shape:", "") for h in have)))
        return 0
    if argv[1] == "--props" and len(argv) > 2:
        import scenes
        got = scenes.nearest(" ".join(argv[2:]), 8)
        say("\n".join("%s: %s%s" % (k, scenes.PROPS[k]["about"], " [%s]" % ", ".join(scenes.PROPS[k]["params"]) if scenes.PROPS[k]["params"] else "") for k in got) if got else "The library has nothing for these words. Try others for the same thing, choose a fact that a prop shows, or put the thing together with \"made\" (guide, Side pictures).")
        return 0
    if argv[1] == "--section" and len(argv) > 2:
        asked = " ".join(argv[2:])
        got = FIRM if asked.strip().lower() == "firm sources" else section(asked)
        say(got or "No heading of the references begins with these words.")
        return 0 if got else 2
    if len(argv) == 2 and argv[1] not in KINDS and not argv[1].startswith("-") and not argv[1].endswith(".json"):
        return find(argv[1])
    if len(argv) != 3 or argv[1] not in KINDS or not argv[2].endswith(".json"):
        say("ERROR: say which kind and where, for example: py scripts/start.py round subject.json (kinds: %s)" % ", ".join(KINDS))
        return 2
    to = pathlib.Path(argv[2])
    g = to.with_name(to.stem + "-guide.md")
    w = to.with_name(to.stem + "-words.md") if argv[1] in SPLIT else None
    for p in (to, g) + ((w,) if w else ()):
        if p.exists():
            say("ERROR: %s is there already; nothing was written" % p)
            return 2
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_text((STARTERS / (argv[1] + ".json")).read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    text = whole(guide(argv[1], to.name))
    g.write_text(text, encoding="utf-8", newline="\n")
    if w:
        w.write_text(whole(words_guide(to.name, argv[1])), encoding="utf-8", newline="\n")
        say("OK: wrote %s (the starter), %s (%d KB: how to draw; read it as far as its field tables) and %s (%d KB: texts, boxes and pictures, for when the drawing stands). They are yours to delete when the page is done" % (to, g, round(len(text.encode("utf-8")) / 1000), w, round(w.stat().st_size / 1000)))
        return 0
    say("OK: wrote %s (the starter) and %s (%d KB: its first page is enough for a first build; then read as far as its field tables and look the rest up; it is yours to delete when the page is done)" % (to, g, round(len(text.encode("utf-8")) / 1000)))
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(HERE))
    sys.exit(main(sys.argv))
