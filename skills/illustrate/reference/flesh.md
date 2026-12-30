# Organs and joints placed in space

An organ with its own outline (a kidney, a lung, a brain, a tooth) or a joint. You say where limbs, hollows and inner tissues lie; the build blends and cuts them, works out fine vessels and small units, and moves what is tied to bones.

### Where things are

Write `"space": "xyz"`. **Every place is then `[x, y, z]`: x right, y up, z toward the reader**. No angles.

- **z = 0 is the plane of the cut.** Trace a section drawing with x and y; z stays 0 for all that is seen cut through.
- Any unit: make the whole 10 to 20 long, with the real one's shares.
- Leave `orientation` out: what is taller than wide stands, the other lies. `"seen": "front"` looks nearly straight at the cut; without it the reader stands a little to the left.

### A body

A **`body`** is blended from `limbs`: soft lines with a thickness. Three to five points draw a bean or a lobe; add a limb for each bump that shows.

```json
{"shapes": [
 {"type": "body", "name": "rind-body", "cut": "front", "material": "tissue-dark", "skin": {"thickness": 0.14, "material": "tissue-white"},
  "limbs": [{"path": [[-3, 1.6, 0], [0, 2.4, 0], [3.4, 1.2, 0]], "radius": [[2.6, 2], [3.2, 2.4], [2.4, 1.9]]}],
  "hollows": [{"name": "basin", "part": "way-out", "material": "membrane", "limbs": [{"path": [[0.2, -1.4, 0], [0.2, 1, 0]], "radius": [0.55, 0.95]}]}],
  "inlays": [{"name": "cones", "part": "core", "material": "muscle", "pattern": "lines", "limbs": [{"path": [[-4, 2, 0], [-1.9, 1.45, 0]], "radius": [1.05, 0.25]}]}]}]}
```

- **`radius`**: one number for each point of the path, or a flat pair `[across, deep]`: across lies in the plane of the drawing, deep runs toward the reader. Give less where it narrows; the line between is soft.
- **`ends`**: `"round"`, or `"cut"` for a flat end (a bone or a vessel that goes on beyond the drawing). A hollow that runs a little past it leaves it open.
- **`hollows`** are rooms and ways, with limbs written alike. One that reaches the outside is an opening, one that bites into it a socket. Its `part` gives it a label and a step.
- **`cut`** names the box of space that opens it: `"cut": {"boxes": {"front": {"front": 0}}}` in the file takes away all before z = 0. Without it a body stays whole.
- **`skin`** and `lining` are thin coats outside and inside, seen on the cut face. **`over`** the name of another body: lies on it and ends where that begins (cartilage on a bone, fat round a gland). It is a little fatter there, and swells and moves along. Several coats all name the innermost body, which lies over none; the thinnest shows on top.
- A pipe with a wall (a duct, a gut): a body whose hollow follows the same path with a smaller radius.
- **A body is for thick things**; a radius under a 150th of its own width or a 300th of the drawing breaks it into bits, a hollow too. A cord, a thin bone, a thin pipe or a spiral is a `tube` with a list of radii (`bore` makes it hollow); a thin skin or disc is a `solid` (`turned`, `plan`).
- What stands *behind* the cut or in solid tissue is seen only through a hollow round it, in close-ups too: give it that room, or `hide` the tissue in the step's `lens`. `"opaque": true` on the body hides it on the page as well.

### A second tissue inside

**`inlays`** are other tissues in the wall, with a clean border on the cut: pyramids in a kidney, white matter in grey, marrow and sponge in a bone, the `pulp` of a tooth. They need no hollow and never stick out.

- By `limbs`, one for each piece: eight pyramids are one inlay of eight limbs, each from its broad end to its tip: `"radius": [1, 0.2]`. Or by **`inset`**: the body's own outline, so much further in (`{"name": "white-matter", "inset": 0.6, "material": "tissue-white"}`). Both: the limbs, but nowhere nearer the outside than that.
- `pattern` is the look of its face: `lines` (fine tubes that run along each limb and meet at its tip), `fibres`, `cords`, `lobes`, `sponge`, `dots`, `plain`. Without it the tissue has its own. On the body itself it does the same for the rest.
- Later inlays lie over earlier ones; a close-up of many pieces goes to one. `part` gives one a label and a step; that part may have empty `shapes`.

### Small things in number

**`units`** strews an organ's smallest pieces over the cut face of a tissue:

```json
{"shapes": [
 {"type": "units", "name": "knots", "in": "rind-body", "kind": "knots", "count": 26, "size": 0.15, "material": "artery"},
 {"type": "units", "name": "fine-tubes", "in": "rind-body", "kind": "tubes", "from": "knots", "into": "cones", "size": 0.24, "width": 0.06, "material": "fat"}]}
```

| kind | what it draws | good for |
|---|---|---|
| `knots` | little tangles of a fine vessel | the filters of a kidney, islets |
| `tubes` | a tube that winds, runs down `into` an inlay and turns back; `from` the places of other units | tubules, glands of the stomach or the skin |
| `sacs` | bunches of bubbles on a stalk | air sacs of a lung, milk glands |
| `cells` | small fields side by side, a dot in each | lobules of a liver, follicles, bone units |
| `dots` | little balls | grains, cell nests |
| `rods` | fine lines side by side, through a layer from its outer side in; `slant`, `long` | enamel rods, tubules of dentin, fibres that tie a root to its bone |

- `in` names the body (its wall without hollows and inlays) or one inlay. `size`, how far one reaches from its middle: a fiftieth to a twentieth of the organ, larger than in life (say so in a label).
- **One drawn large explains the rest**: a second `units` with `"at": [[2, 1, 0]]` and four times the size, or a close-up: `"look": ["knots", "fine-tubes"]` goes to one with its neighbours.

### Vessels, muscles, nerves

- **`vessels`** `on` a body branch over its outside from one trunk; `on` a hollow, over that room's wall; with **`"side": "cut"`** over the cut face, as arteries run inside the wall. `from`: where the trunk enters; `to`: the ends, or the points each branch passes. Draw `artery` and `vein` side by side.
- A single vessel, a muscle, a nerve, a ligament is a **`tube`** with a list of radii: `{"type": "tube", "path": [...], "radius": [0.4, 0.4, 0.3], "material": "artery"}`. A `muscle` is drawn in bundles with a white tendon where it runs out thin, a `nerve` as cords (`sheath`: a coat round its beginning). It may have a `cut` too.
- `folds` `on` a hollow line it with ridges (a stomach): `count`, `height`, `material`. A `valve` stands in a way through (`py scripts/start.py --table valve`).
- **What beats or breathes**: limbs and hollows take `swells`, a second radius list reached as a quantity goes to 1: `"swells": {"by": "breath", "radius": [2.9, 3.6, 2.7]}`. The clock is `motion.play`, tables `of` it give each its moment, steps have their own `play`: `"motion": {"play": {"seconds": 6}, "quantities": {"breath": {"type": "table", "of": "play", "points": [[0, 0], [0.45, 1], [1, 0]]}}}`. Units, vessels, inlays and bodies `over` it follow.

<!-- guide: joint -->
### Bones that turn on one another

One bone stands still, one `move`s, all between them follows:

```json
{"motion": {"play": {"seconds": 6}},
 "parts": [
  {"id": "lower", "name": "Lower bone", "move": {"when": [[0.08, 0], [0.45, 1, "soft"], [0.6, 1], [0.95, 0, "soft"]], "swing": 140, "hinge": {"at": [0, 0, 0], "toward": "front"}}, "shapes": ["..."]},
  {"id": "straps", "name": "Ligaments", "shapes": [
   {"type": "tube", "name": "side-strap", "path": [[0.1, 0.5, -1.7], [0.1, -3.6, -1.5]], "radius": [0.3, 0.3], "material": "tendon", "tied": {"to": "lower"}}]}]}
```

- **`swing`**: how far the joint goes in life, in degrees. `py scripts/measures.py knee` prints it with its sources (knee 140, elbow 147, a finger's middle joint 97; hip and shoulder: below); the build holds yours against it. Where bones collide, mend their ends. With `"toward": "front"` it turns anticlockwise as you see it, below 0 clockwise: what hangs swings to the right.
- **Put the hinge at x = 0, y = 0**: the middle of the round end that the other bone glides about; so the ends keep touching. The build says when and how far they collide.
- **`play`** is a clock from 0 to 1; `when` lists [moment, place]: 0 as written, 1 turned all the way. A step shows a stretch of it with `"play": [0.08, 0.5]`, or one moment.
- **The reader bends the joint by hand** with a slider of two to four named stops, spread evenly along the first moving bone's way:

```json
{"motion": {"play": {"seconds": 6}, "position": {"name": "Knee", "stops": ["Straight", "Half", "Bent"], "opens": "Straight"}, "gauges": [{"name": "Bend", "of": "lower"}, {"name": "Thigh muscle", "words": ["short", "longer", "stretched"]}]}}
```

  All that is tied, rides or lies over goes along. The knob moves with a step's `play` until a hand stops it; a step without `play` leaves the joint as it stands. A gauge `of` a part reads its swing in degrees; a muscle gets a word for each stop, never a number. The first step's close-up needs a caption true at every stop. Picture: `py scripts/look.py subject.html --position Half`.
- **A third bone** (a kneecap) has its own `move` about the same hinge with a smaller `swing`, 0.8 to 0.9 of the other. A bone carried by another (a finger's second joint) says `"rides": "lower"` and adds its own.
- **`tied`**: `{"from": part}` holds the first point of a tube's path, `{"to": part}` its last; an end not named stays. Two points: a **straight** ligament. Three or more **pass the hinge**, as a tendon, a muscle, an artery, the skin: outside the bend drawn taut round the joint's round end; inside, a muscle or tendon goes straight to where it is fixed, a muscle grows short and thick, vessels fold softly. Give a muscle its whole length, from its start on one bone to the point it pulls on the other. By hand: `"bend": [0.6, 1]`, the stretch of its length that bends.
- **A ligament keeps its length**: fix it near the hinge line on one bone. The build measures it.
- **A band on the near side** (a side ligament) would go with the cut. Lay it on the cut face, with a cut of its own a little nearer: `"boxes": {"front": {"front": 0}, "band": {"front": 0.2}}` and `{"type": "tube", "name": "near-strap", "path": [[0.1, 0.4, 0.22], [0.2, -3.9, 0.22]], "radius": [[0.45, 0.2], [0.35, 0.2]], "cut": "band", "loose": "it lies on the cut face", "material": "tendon", "tied": {"to": "lower"}}`. Its z: its depth and a little more. Uncut it is a grey bar.
- Tied tubes belong to a part that stands still. Hollows, inlays, vessels and cartilage `over` a moving bone go into its part, or one that `rides` on it.
- **Room**: either bone about three times as long as the joint is wide; less is a stump.

### The arm, leg or finger round it

**One `tube` with `"flesh": true` is its whole outside**, flat end to flat end: skin, fat, room for the rest. It bends as one skin and bulges over **whatever lies in it**: a kneecap, a thick muscle.

```json
{"shapes": [{"type": "tube", "name": "leg", "path": [[-0.5, 8.3, 0], [-0.3, 4, 0], [0.1, 0, 0], [0.7, -3.8, 0], [0.9, -7.9, 0]], "radius": [[4.3, 4.6], [4.2, 4.4], [4, 4.2], [3.7, 3.9], [3.5, 3.7]], "flesh": true, "cut": "front", "material": "skin", "tied": {"to": "lower"}}]}
```

- Trace the limb **from the side you draw**: its front and back lines give the middle of `path` and the radius across. Points: both ends, the joint, the thickest place on either side; the first and last two in line with the bone.
- **Muscles fill it**: draw those that form it, before and behind both bones.
- What goes on beyond the drawing runs 0.3 past the flat end: `"ends": ["cut", ...]`.
- **It takes one `swing`.** A joint that goes both ways from rest (a foot) is drawn at one end of its way (toes up) and swings all of it: `when` begins at rest (`[[0, 0.32], ...]`), with a slider stop there: `"stops": [["Down", 0.3], ["Flat", 0.5], ["Up", 0.8]], "opens": "Flat"`.
- **A path that turns does so beside the hinge**, within half the limb's radius of it. Turned lower down (at the heel) the skin tears or spans the bend as a web; the build says so.

| limb | from the side |
|---|---|
| knee | thick thigh, kneecap in front; the calf bulges behind, the shin is almost straight |
| elbow | biceps before, triceps and the elbow's point behind; forearm thickest just below the joint |
| finger | even, thicker at the joint; pads on the palm side |
| ankle | leg thinnest just above; the path turns forward at the hinge's height, not at the heel, which pushes the skin out by itself |

### A hip or a shoulder

**There the tube begins at the joint and runs down the hanging limb; `trunk` draws the body beside it**, cut flat toward its middle and above (hip) or below (shoulder), with the fold that opens as the limb swings:

```json
{"shapes": [{"type": "tube", "path": [[0, 0, 0], [-1.2, -5, 0], [-2, -11, 0], [-2.4, -17, 0]], "radius": [8.4, 8.3, 7.6, 6.8], "flesh": true, "trunk": {"joint": "hip", "middle": "right"}, "cut": "front", "material": "skin", "tied": {"to": "lower"}}]}
```

- **The view decides the swing.** From the front (a right limb hangs left, the body's `middle` is `"right"`, `"seen": [22, 14]`) it goes out: `"swing": -45` for a hip, -90 for a shoulder (the whole arm goes on to about 170, but then the shoulder blade turns too). From the side (`"middle": "away"`, `"seen": "front"`) it bends forward: 120 (a hip with its knee bent).
- **Sizes in cm**, [toward the middle, up] from the hinge (of these only the ball, a radius, and the swing are in the table of measures). Hip: ball 2.4, limb 8.4, bony crest [-4.5, 10], bump of the thigh bone [-6, 0], hip bones meet at [9, -3]. Shoulder: ball 2.2, limb `"radius": [5.4, 5.2, 4.5, 4]` to [-3.6, -19], roof of the shoulder [-1, 3.8], collarbone from there to [17, 3], tip of the shoulder blade [8, -13].
- The build says where it cuts the block; bones that go on run 0.3 past.

A joint has: two bone ends (a firm shell, `pattern` "sponge" inside, marrow of `fat` in the shaft), `cartilage` `over` each, a film of `jelly` (never `oil`: thick and brown) or the socket's hollow between, ligaments at the side and in the middle, the muscles that bend and stretch it, with tendons, an artery, a capsule.
<!-- /guide -->
<!-- guide: solid-organ -->
### Which organ, which means

| organ | outside | inside |
|---|---|---|
| kidney | one bent limb, `skin` | cone inlays, a branched hollow, `knots` and `tubes` |
| lung | a limb for each lobe, little `blend` | a branching hollow or `vessels` in `cartilage`, `sacs` |
| liver, spleen, gland | a broad flat limb | `cells`, two or three trees of vessels |
| brain | several limbs, `folds` or grooves by small `blend` | an `inset` inlay for white matter, inner ones by limbs, a hollow |
| tooth, bone | a limb with cut ends or two roots | an `inset` inlay, one of `pulp` or marrow, a nerve and vessels |
| skin, wall of the gut | a flat limb seen from its side | layers as inlays by limbs across it, `tubes`, hairs |
| ear, nose, larynx | the head's tissue as one body | the ways as hollows, each inner organ in a hollow of its own; small bones, loops and spirals as `tube`s in them |

**A gut, a gullet, a stomach**: `fibres` (`along`, `round`, `slant`) on the body and on `inset` inlays draw its layers of muscle; `wave` lets a squeeze run along it: `"wave": {"by": "roll", "path": [[4, 2, 0], [2, -4, 0], [-3, -4, 0]], "squeeze": [0.35, 0.75], "wide": 1.7}`, `roll` a table of a `clock` from 0 to 1. The food in it is a body with `"wave": "name-of-the-gut"`.

When something in it turns on something else (small bones, a jaw), give that part a `move` with a `hinge`: `py scripts/start.py --section "Bones that turn"`.
<!-- /guide -->

### Held together

Every piece touches another, closed and cut; the build says how far apart two are and which way. Let what belongs together overlap a little (0.1). What lies loose says why: `"loose": "..."`.

### What flows

`{"id": "in", "kind": "blood-red", "rate": "always", "path": [[-4, -5, 0.5], [0, 0, 0]], "count": 30, "spread": 0.2}`. Kinds: `blood-red` (fresh), `blood-blue` (used), `cold` (air), `liquid`, `oil` (yellow: urine, bile), `electric` (a nerve). `rate` is `always`, or a quantity. It shows where nothing solid is before it: lead it through hollows, or along the front of a vessel.

### Likeness

It must be known before a word is read. Before you draw, write down from a section drawing:

```json
{"likeness": {"size": [6, 11, 4], "of": "rind-body", "knownBy": ["rind-body", "cones", "duct", "way-in"]}}
```

**Sizes come from a page, never from memory.** `py scripts/measures.py knee` (kidney, ankle ...) prints those that studies give, and two of them make a proportion that the build measures: `"proportions": [{"measure": ["width", "length"], "of": ["rind-body", "wide"], "to": ["rind-body", "high"]}]`. For what the table has not, give `what`, `is` and `source` yourself. `size` is the real one's width, height and depth in any unit: the build compares the shares with the piece named in `of`, or the whole drawing. `knownBy`: three to eight parts or shapes that must be seen on the opening page. Then hold your picture beside it: outline, layers, ways, what is missing.

### True to life

- **Take the section anatomy books take**, and say in `drawingLabel` which side is seen (a left kidney from the front): it fixes left and right.
- Red is blood that brings, blue is used blood; keep to it. A thin coat may be thicker, small pieces larger; an order or a side is never changed.
- Say what is left out: `meta.opening`, the line under the drawing, has room ("Left out: skin and nerves."). No illness unless it is the topic; no advice, no cures.

### Labels and close-ups

- Up to seven labels, one for each part that does something, about seven words after its name, without `slot` and `anchors`. Pieces that need only a name go under `names`.
- A step has a `zone` (its one or two parts) and a close-up. **The first words of its caption hold the name of a part or shape it shows, as the file has it**: "The ball in its cup" needs one named `ball`. `"look": ["knots"]` aims it at shapes. It is the drawing itself, larger: what stands before what the caption names is left out.
- A slider or a control only where a hand could move something.

### In this order

Build and look after each.

1. The outline: the large bodies, the cut, `size`.
2. Hollows, inlays; bones and what ties them.
3. Vessels, units, muscles: at least three kinds of fine structure.
4. The story: 4 to 6 steps, labels, flows.
5. The words, boxes, facts and pictures (the other guide), the title last.

**`py scripts/look.py subject.html`** after every build puts the shut organ, the opening page and every step into one picture; `--play 0.5`: one moment. What would a stranger call it? Is a large surface bare? Does each circle show what its caption names?
