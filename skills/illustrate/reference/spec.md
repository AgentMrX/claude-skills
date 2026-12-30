# The subject file (format illustrate/1)

One JSON object describes one thing: a machine, a machine part, an organ of the body, or another thing with an inside. (This page says "machine" for all of them.) The runtime draws it; the validator (`scripts/validate.py`, also run by `scripts/build.py`) rejects anything outside this page. Unknown keys are errors. This page is complete on its own: every key, type, range and default is in the tables at the end, each with a short valid snippet. The examples only illustrate. `examples/jet-engine.json` is the canonical worked example: the standard for look and explanation. `examples/water-pump.json` was written the way a new author would write it (no camera nudges, no hand detail, default framing); `examples/hair-dryer.json` shows parts off the axis, a glowing coil and a wire; `examples/blender.json` is upright, with a see-through jar and a swirling drink; `examples/ducted-fan.json` is the smallest.

## Read this first

This page is long because it is complete. `py scripts/start.py KIND subject.json` gathers what one kind of machine needs into one short guide, with a small file to begin from; read that instead of this page when your kind is among them. Otherwise you still need not read all of it. Read the parts that your machine needs, and come back for a table when you use its key.

| your machine | read |
|---|---|
| any | Frame and units; What the build does for you; Shapes; One body; What this skill can and cannot draw today; Moments, events and parts that move; Pictures. Then, under Field reference, the tables of the keys you use: at least The file, meta, cut, motion, motion.drive, the two or three quantities you need, parts, your shapes, labels, names, steps, steps[].lens with only a caption, boxes, facts, a source, a book picture |
| a round case with things inside it (a pump, a dryer, a blender) | the tables housing, port, stand, revolve |
| a box-shaped case (a toaster, a radio, a door chime) | Machines that are not round; the table plate |
| liquid in it | What a liquid's motion looks like; the table contents |
| a crank that drives something, gears, a cam | Machines with more than one axis; the tables axes, links, cycle |
| a motor and one pair of gears, lying down (a drill) | Gears in a machine that lies down; the tables axes, links gears, cycle, gear |
| a hose with air in it (a vacuum cleaner) | the tables tube, tube.wound, plate, flows along a line |
| blades with no casing round them (a desk fan, a ceiling fan, a propeller, a wind turbine) | Blades in the open; the tables blades, guard, port |
| a piston pushed to and fro by hand (a bicycle pump, a soap pump, a syringe) | A piston moved by hand; the tables parts[].move, motion.events, charge |
| a hull or a body with rooms | Windows; the tables revolve.windows and pool |
| a thing that stands still, with no motor (a thermos, a volcano) | A body that stands still |
| anything else: flat sides, levers, hinges, parts beside and across one another (a camera, a lock, a stapler) | Solids in space; the tables solid, cut.boxes, parts[].move in a file with space |
| an organ, a joint, a bone, a tooth | A body that stands still; Tissue and limbs; Likeness; the tables coats, vessels, folds, threads, revolve.swells, tube, likeness |
| a second box that shows a change or compares kinds | Strips and rows |

Skip unless a message sends you there: the older scenes, a scene, scene.place, scene.items, view, steps[].lens by hand, steps[].thumb. Common validator messages, near the end, is for looking up.

## Frame and units

- The machine has one main axis. `orientation`: `horizontal` (the default) lays it left to right (an engine, a dryer, a pump); `upright` stands it on a base (a blender, a kettle, a mixer), with labels in columns on both sides.
- Every point is `[r, s, phi]`: `r` the distance from the axis, `s` the position along it, `phi` the angle round it in degrees. `phi` 0 points at the reader. Horizontal: -90 is up, 90 down. Upright: -90 is left, 90 right; about -28 faces the reader squarely. Any turn will do; a tube path from 165 to -180 takes the short way round.
- `s` = 0 at one end: upright, the base (s is the height); horizontal, the end where things come in, or the front if nothing flows through.
- **The face.** The page opens on a three-quarter view. A lying machine is seen from its side, a little from the left end; where a person looks at one end of it, write `"face": "start"` (the end at s = 0, at the left) or `"face": "end"` (the right one: a hair dryer's mouth, a lamp's glass). Blades that stand free set it by themselves. An upright machine shows phi -28: put its slots, dial or door there, beside the cut. One that hangs is seen from below.
- **Two orders.** `[s, r]`: `walls`, a flow's `inner` and `outer`, a side `plate`'s outline. `[r, s]`: every other section and point (`profile`, a housing's `outline`, `at`, `path`).
- Units are your choice, the same throughout. Make the whole machine about 10 to 40 long; over 500, or 60 times longer than wide, is refused (usually one number typed far too large).
- Cut wedges open toward the reader: horizontal about `[-130, 40]` (upper front), upright about `[-85, 30]` (front left).
- A radius may be a number, `{"wall": "name", "add": 0.1}` (the wall's radius at that `s`, plus `add`), or `{"between": ["inner", "outer"], "f": 0.5}`.

## What the build does for you

Leave these out; the build fills them in and prints what it chose:

- <!-- guide: - -->**Framing** (`view`): the largest drawing that keeps 16 px clear of every page block in every view (the opening page, the opening page turned to its limits, every step with its camera, cut, flows and red marks), trying centres along the axis and moving the drawing up, down, left or right. **The machine stands in the middle of the page's free stage** (between the text on the left and the controls on the right, between the labels above it and the step thumbnails), and the labels, the boxes and the close-up are ranged round it: of the places where it fits at this size, or up to 5% smaller, it takes the one nearest the middle. What counts is its body: the middle lies half-way between the middle of its outline, without a cord, a mast or a tip, and the point where its silhouette would balance. A tall or short machine has labels on both sides. It reports how much of the stage the drawing fills and warns below 40%.<!-- /guide --><!-- guide says: the framing (`view`): the largest drawing that fits every view and step, in the middle of the page -->
- <!-- guide: - -->**Label slots**: chosen with the framing so that no leader crosses another or runs through text, and every label keeps 16 px from every block and mark.<!-- /guide --><!-- guide says: label slots and leaders, step thumbnails, the cameras of close-ups, names for unnamed shapes (`partid-1`) -->
- **Automatic detail** (`detail`, on by default): seams and rivet rows on painted metal skins, seams on painted shells, ribs on large casings, bolt circles on flanges, vent slots (pressed into the wall itself) and screws on plastic housings, a rubber grip with screws on plastic plates that are handles, not walls, clamps on pipes, a lip on a loft's mouth, stripes on turning shafts<!-- guide: organ -->; on tissue, bundles and tendons for muscles, cords for nerves<!-- /guide -->. It never overrides what you wrote. `"detail": "off"` on the file or on one part removes it.
- <!-- guide: - -->**Thumbnails**: steps without `thumb` get one drawn from the machine's own silhouette, with the step's parts in yellow and its key mark (air in, a turn, heat, a squeeze, air out).<!-- /guide -->
- <!-- guide: - -->**Lens cameras**: a lens asked for in words (`look`) is aimed by the build, and every step's close-up is checked: the step's parts must fill enough of the lens where nothing else covers them.<!-- /guide -->
- <!-- guide: - -->**Shape names**: unnamed shapes are called `partid-1`, `partid-2`, ...<!-- /guide -->

## The page's language

Write the whole page in the language the user wrote their request in, unless they ask for another, and set `meta.language` to its code (`tr`, `pt-BR`). Any language will do. Think and write in it, as a children's reference book there would say it: a sentence made in English first and then translated is heard at once.

- **Every text a reader sees**: title, intro, `drawingLabel`, part names, labels, names, steps, close-up captions, boxes, facts, `simplified`, the control's name and `labels`, gauges, `what` under `likeness`.
- **As they are**: `id`s, shape names and all other keys; the `quote` and the `name` of a source (a quote stands in the language of its page).
- **`"english": "kettle"`** in `meta` says in plain English what is drawn: the rules about subjects go by it. `scripts/start.py` too is asked in English.
- **The page's own words** (buttons, headings, hints) are there in `en`, `zh` (simplified), `es`, `hi`, `pt`, `fr`, `ru`, `ja`, `de` and `tr`. For any other language they stand in `meta.words`: the first build prints a NOTE with exactly the ones this page needs, ready to paste and write over. What is left out stays English.
- The limits are the same. In Chinese and Japanese two characters count as one word, and three kana as one. The build says which long word is wider than its column.
- A close-up is chosen by the parts its caption names; steer with `look` where it chose another.
- Arabic, Hebrew, Persian and Urdu read from right to left by themselves; the drawing, the labels and the controls keep their places. Letters that the page's font lacks come from the reader's own fonts.

## Materials and roles

A material names a `role` and may add `seams`, `ribs`, `rivets`; a shape may also name a role directly. Roles:

- Plastic (moulded, soft highlights): `plastic-red`, `plastic-blue`, `plastic-white`, `plastic-grey`, `plastic-black`, `plastic-yellow`, `plastic-green`, `plastic-light`, `plastic-dark`.
- Paint on metal: `paint`, `paint-cowl`, `paint-inner`, `paint-red`, `paint-blue`, `paint-yellow`, `paint-white`, `paint-green`.
- Metal: `casing`, `housing`, `frame`, `metal-brushed`, `polished`, `drum-light`, `drum-dark`, `shaft-light`, `shaft-light-stripe`, `shaft-dark`, `shaft-dark-stripe`, `fitting-metal`, `bolt`, `bracket`, `pipe`, `pipe-dark`, `pipe-warm`, `copper`, `wire`, `brass`, `fitting-brass`, `forged` (warm brown forged steel: cranks and rods), `clamp-red`, `acoustic-panel`, `marking`.
- <!-- guide: rooms -->Ships and vehicles: `hull-dark` (deep blue-grey steel with bands of light, for a round body), `hull-plate` (the same paint on flat pieces), `hull-light`, and the paint of rooms: `room-ochre`, `room-green`, `room-blue`.<!-- /guide -->
- Blades: `fan-blade`, `blade-light`, `blade-dark`, `blade-hot`, `blade-warm`, `vane`, `vane-hot`, `vane-light`.
- <!-- guide: round crank -->Hot metal in an engine: `liner`, `disc-warm`, `disc-hot`, `plug` (and the `-hot`, `-warm` blades) warm up inside the `motion.glow` region.<!-- /guide -->
- <!-- guide: free -->Without a tint: `enamel` (a white painted cabinet that stays white), `black`, `graphite` (dark grey), `leather` (black, dull, grained), `chrome`, `circuit-board`.<!-- /guide -->
- See-through: `glass`, `plastic-clear`<!-- guide: box still organ -->, `water` and `petrol` (pale yellow; a `plate` or `box` of it in a square tank)<!-- /guide --> are truly transparent, tinted, brighter at the rim; what is inside shows through them and they hide nothing in a close-up.
- <!-- guide: organ solid-organ joint -->Tissue, in the colours of anatomy books, each with a cut face of its own: `muscle` (red-brown), `tendon`, `bone` (ivory), `cartilage` (pale blue-white), `fat` (yellow), `skin`, `membrane` (a thin pink lining), `tissue`, `tissue-dark`, `tissue-white`, `pulp` (of a tooth), `gland`, `nerve` (yellow), `artery` (red), `vein` (blue), `iris`, `leaflet` (the pale leaf of a valve), `cords` (muscle that stands out inside a hollow), `lining-blue` and `lining-red` (the inside of a room with used or fresh blood); the cut face shows the grain of each (fibres in muscle, sponge in bone, lobes in fat, layers in a lining, cut vessels in `tissue-dark`); and see-through: `clear-tissue` (a cornea, a lens), `jelly` (all but invisible).<!-- /guide -->
- <!-- guide: still -->Ground: `rock`, `rock-dark`, `soil`, `lava`.<!-- /guide -->
- Others: `rubber`, `ceramic`, `wood`, `mica`, `bread`, `toast`, `oil` (amber, for oil that stands in a sump or a tray and is drawn as a plate), `hot-wire`. `hot-wire` is a heating element: it glows red, then orange and yellow, with a haze, as `motion.glow.by` rises, wherever it is, in the drawing and in the lens.<!-- guide: jar box still free --> `coffee` (a dark drink) and `coffee-grounds` (tea leaves too) stay dark where they are cut.<!-- /guide -->

## Shapes

- Bodies: `housing` (give its outside, a thickness and a layer: it comes with a floor, and takes shelves, feet and vents) for every case, base or tank of a machine; `port` (a pipe or boss that grows out of a wall with a rounded joint, opens into it and is cut in half with it) for every inlet, outlet and stub; `stand` (feet shaped to the body, on a plate) under a machine that lies down. Use these before tracing your own.
- Turned shapes: `revolve` (a closed profile turned round the axis, cut by its `layer`), `lathe` (an open profile turned whole), `blades` (rows), `loft` (a hollow shell whose section goes from round to a flat slot; whole unless it names a `layer`).
- Placed pieces: `box`, `cylinder`, `cone`, `sphere` (each may lean with `tilt`, `turn`, `offset`, and turn with a `spool`), `plate` (a flat outline with a thickness: a bracket, a fin), `array` (copies round the axis), `tube`, `ring`, `coil`, `flame`, `spray`.
- <!-- guide: organ -->Fine structure of tissue: `coats` (a wall in layers), `vessels` (a tree that branches over a wall), `folds` (ridges along a wall or round a ring), `threads` (fine ones between two rings). A few numbers draw hundreds of pieces: see Tissue and limbs. Rooms side by side in one muscle: `body`, with `valve` between them: see Bodies with rooms.<!-- /guide -->
- <!-- guide: rooms -->Water in a tank of a machine that lies down: `pool`.<!-- /guide -->
- <!-- guide: crank hand-tool -->Parts of links (only in a machine with `axes`): `cam`, `roller`, `gear`, `charge`, `spark`.<!-- /guide -->
- <!-- guide: jar box -->Kitchen and household pieces: `knife` (flat blades from a hub, each bent up or down: a blender's blades), `toothed` (a toothed or lobed ring across the axis: a drive coupling), `knob` (with grip notches and a pointer), `spout` (a pouring lip on a rim), `handle` (an oval grip that follows a path: a jug handle). A lid is a `revolve` with a `plate` or small `revolve` on top.<!-- /guide -->
- <!-- guide: jar hand-pump still organ -->Contents: `contents` fills a jar or tank up to a wall with a liquid (`water`, `milk`, `juice`, `smoothie`, `soup`, `oil`, `petrol`, `coffee`, `blood`, `blood-blue`, `lava`) and loose `pieces` (`ice`, `fruit`, `berries`, `beans`, `grains`, `nuts`). Its `motion` (`vortex`, `circulate`, `boil`, `drain`, `still`) follows a quantity; pieces get smaller as a `chop` quantity rises; the level can follow a quantity (filling, draining). It shows through glass and moves in the close-ups too.<!-- /guide -->
- Whole or cut: a turned shape is cut by its layer. Every other piece stays whole unless it names `clip` (cut through, with a filled face) or `with` (taken away whole when the cut reaches the wall it sits on: feet, screws, small fittings). Never clip thin pieces that wind round the axis (coils, wires): cut, they fall into short arcs.
- <!-- guide: - -->Off the axis: a handle is a `plate` at the `phi` it points to (90 hangs down), its outline drawn in (s, r) as on paper beside the axis; lean the outline to angle it.<!-- /guide -->
- <!-- guide: - -->One body: everything must touch the rest of the machine, closed and in every cut. See the next section.<!-- /guide -->
- <!-- guide: - -->Out of scope: see "What this skill can and cannot draw today" below.<!-- /guide -->

## Motion, glow and flows

- One control (`drive`), named quantities computed in order, spools that turn with a quantity, gauges in percent. Never invent real figures.
- `glow`: hot metal glows along `s` and `r`; `hot-wire` glows wherever it is. Both follow `glow.by`.
- Flows through a passage ride between two radius tables; flows along a line follow a path (`electric` for a circuit: yellow streaks that run while `rate` is up). <!-- guide: still organ -->A flow has a kind: `cold`, `hot`, `gas`, `liquid`, `steam` (pale grey), `blood-red` (fresh from the lungs), `blood-blue` (spent), `light` (rays, drawn as lines), `electric` (current, nerve signals), `oil`, `petrol` (pale yellow), `smoke`, `powder`. <!-- /guide -->A streak that passes through a `loft` takes its section, so a flattened nozzle gives a flat stream.

## The lens

Each step has a close-up in the magnifier. Write only its caption (or nothing): `"lens": {"caption": "The toothed coupling"}`. The build looks at the step's `zone` parts from about fifty directions, whole and cut in half, with what wraps round them hidden or cut, and keeps the view a reader can read best: the subject large, unobstructed and seen from its telling side, with a little of what surrounds it, a housing cut open to show what it holds, and a turn arrow, a swirl or flow dots on it. See-through parts never hide anything. With a long part named after a compact one (`["turbine", "shaft"]`) the view frames the first.

The gate also reads the caption and the step's moment, and refuses a close-up when:

- the caption's first word names something the circle does not show: another part, or a feature with no shape of its own ("The plug in the base" while the plug is an unnamed cylinder: name it `"name": "plug"` and `"look": ["plug"]`);
- the caption names stuff no shape draws (food in a jar that holds none);
- the part the caption names covers under 5% of the circle;
- the caption names a flow (air, water, steam) and no flow mark crosses the circle;
- the subject glows, or is a liquid that moves, but at the step's moment its quantity is low or takes more than about 8 s to come up: hold it (`"hold": {"heat": 1}`);
- the caption says a part clicks, snaps or flips and nothing in the circle moves (give the part a `move`);
- two steps in a row show the same picture at the same moment.

Every close-up, chosen or written by hand, is then measured by the same gate: share of the circle, unobstructed share, how much is cut off, edge-on, a lone shape with nothing round it, a flat area with no depth. A view that fails is an error stating the measured fact and one fix the build has tried and seen pass (hide a named shape, look at the subject with the part round it, or leave the hand-set camera out).

**When one part of the subject stands in front of the other** (`look`: the rod, the crank and the frame; caption: "The crank and its rod"), what the caption names comes first: the build looks from where it is free, with the other part still in the picture, and warns when no direction helps. Pieces of the step's `zone` are kept in the circle where they stand beside the subject; what would hang in the air there is left out. **Long parts** (a lever, a shaft, an outlet) are shown from their side unless `from` says otherwise; what counts is the piece that the caption names first. On a part that moves, the red arrow points the way this step moves it.

To steer it: `look` (other parts), `hide`, `recipe` (`section`, `rotor`, `inside`, `whole`), `from`, `zoom`, and `spot`: the part, the shape or the point on which its line ends. `{"same": 2}` borrows step 2's view; the flow and the arrows in it are the borrowing step's own. Raw `eye`, `at`, `fov`, `show` remain the escape hatch, measured like the rest. The top-level `lens` picks which step's close-up the opening page and the switched-off page show.

## One colour for one system

A machine is easier to read when a colour means something. `systems` names two to four groups of parts that each do one job; the build gives every group one colour, wherever its parts are:

```json
"systems": [
  {"name": "Leads the steam", "parts": ["steam-pipe", "chest", "cylinder", "outlet"]},
  {"name": "Turns the wheel", "parts": ["piston", "crosshead", "rod", "crank", "flywheel"]},
  {"name": "Moves the valve", "parts": ["valve", "eccentric"]}]
```

- **You name systems, not shades.** The colours are the page's own calm tints: blue, red, yellow and green, handed out in that order. `"color": "yellow"` asks for one of them where it is the natural one (water blue, electricity yellow); each belongs to one system only. The first three can be told apart by colour-blind readers too, so with four systems let green and red stand on parts that are far apart or differ in shape.
- **A part belongs to one system or to none.** A part in none keeps its lightness and finish and loses its tint: it is plain metal, so that no colour on the page is without a meaning. Seams, ribs, brushed and polished surfaces stay as they are, and so do cut faces.
- **What shows a state keeps its own colour**, inside a system or not: a material that turns into another (`becomes`), a glowing wire, a flame, water, oil, steam and glass. A part made only of such things cannot be in a system.
- **Flows keep the colour of what flows** (blue air, orange heat). When the build picks a system's colour, it does not take the one that a flow of its parts (`flows[].parts`) already has, as long as another is free.
- **The legend** is a chip of colour and a name for each system. It is placed last of all, after the small labels, in room that is free on the opening page, in every step and from every side the reader can turn to. Nothing moves for it. If there is no such room it is left out, and the build's notes say so; the colours stay.
- **In a step** the systems it is about stay dark in the legend and the others turn grey. A picked part ghosts the rest as on any page, keeps its system's colour, and leaves only its own system dark in the legend.
- **With `"outsideStep": "white"`** the two work as one: in a step only its parts have colour, and the colour says which system they belong to. The opening page shows all systems at once.
- **Close-ups and the thumbnails of the steps** show the same colours. The `machine` prop in a strip has its own `paint` list: use the same colour words there.

The build refuses one system alone, more than four, a system without parts, a part in two systems, the same colour or name twice, and a mixed colour (`#a0b1c2`). It warns when nothing of a system can be seen on the opening page.

## What a step is not about

In a step the parts in its `zone` keep their full colour. The rest steps back in one of two ways, chosen for the whole page with the top-level `outsideStep`:

- `"faded"` (the default): the other parts keep their colours, paler.
- `"white"`: the other parts become white paper with ink lines, and colour is left only on what the step is about. A breath of cool shade away from the light keeps them round, the outer edge gets a whole pen line, and cut faces stay a little warm, so that they still read as cut.

```json
{"format": "illustrate/1", "orientation": "upright", "outsideStep": "white", "meta": {"title": "Steam engine"}}
```

With `"white"`:

- **The opening page and Pause** show the whole machine in full colour: the reader first meets the thing as it is, and sees every colour once before a step takes most of them away.
- **A picked part** ghosts the rest exactly as on any other page. Letting go of it brings the white back.
- **The cutaway slider** works as ever: a white casing closes over the step's parts, and thins out as it opens.
- **Close-ups** are in full colour, all their parts included.
- **What glows** (a hot wire, a flame) keeps its glow, and the flow dots and arrows keep their colours. Water, steam and glass of other parts stay as a faint tint.
- **The `machine` prop** in a strip or a row has its own white drawing with its own `paint` list and is not changed by this. Name the same parts in `paint` as in the step's `zone`, and the two pictures speak alike.

A step whose `zone` names every part leaves nothing to turn white; the build says so.

## A body that stands still

A thermos, a light bulb, a volcano or an organ has no motor. Take the starter `still` or `organ` (an organ with an outline of its own: `solid-organ`; a joint: `joint`), and know what may be left out:

- **No control, no `motion`**: leave `motion` out and the page has no lever, no gauges and no switched-off state. A step then shows its part, its cut and its close-up.
- **Something flows by itself** (blood, heat, water): `"rate": "always"` runs a flow all the time and needs no `motion` either.
- **Something goes on by itself in phases** (a beat, a breath): a `clock` and tables of it, see Bodies with rooms. <!-- guide: - -->**To and fro** without phases: `motion` with `quantities` and `events` but no `drive`. A state gives the way, a lag follows it, two events turn it round at the ends:

```json
{"motion": {"quantities": {"way": {"type": "state", "start": 1}, "beat": {"type": "lag", "target": "way", "up": 0.35, "down": 0.5}},
 "events": [{"when": "beat", "above": 0.93, "set": {"way": 0}}, {"when": "beat", "below": 0.07, "set": {"way": 1}}]}}
```
<!-- /guide -->

- **A control only when it changes something in the drawing**: light that narrows a pupil, gas that lifts the lava. The build refuses one that changes nothing.
- **Layers**: a cut layer of its own for each wall, so that every coat shows its edge: a little narrower than the one round it, or 8 to 10 degrees wider on each side where the reader looks into the hollow and should see each coat from within.
- **A hollow deep in a thick wall**: let the wall have a `layer` (never `whole`), and name the filling, or a thin lining of the hollow, in the close-up's `look`. When a wall still fills the circle the message gives a lens that the build has tried.

## Tissue and limbs

Soft bodies have no straight sides, and where a machine has blades and pipes they have coats, fibres, vessels, folds and threads. The outlines first:

- **`"curved": true` on a `revolve`**: the profile becomes one soft line through its points. Points marked 1 are passed in a curve, the others stay corners (the rim of an opening). Eight to twelve points draw an organ.
- **A limb**: a `tube` whose `radius` is a list, one for each point of its path: a muscle thick in the middle, a bone with thick ends, a stomach. `bore`, a number or a list, makes it hollow; `clip` opens it. [across, deep] in either list makes the hollow tube oval. It bends as its path does, so it suits what no turned shape can draw.
- **`swells`** on a limb: a second radius list (and `bore` list). On a `revolve`: a second outline `to` with as many points, reached as the quantity `by` goes from 0 to 1. A chamber squeezes, a pupil widens, a lens grows fat.

```json
{"shapes": [
 {"type": "revolve", "name": "iris-ring", "curved": true, "layer": "front", "material": "iris", "profile": [[1.1, 3.4, 1], [1.4, 3.1, 1], [5.6, 3], [5.6, 3.5], [1.4, 3.6, 1]], "swells": {"by": "open", "to": [[3.5, 3.4, 1], [3.8, 3.1, 1], [5.6, 3], [5.6, 3.5], [3.8, 3.6, 1]]}}]}
```

Then the fine structure: a few numbers, and the build works out every piece.

- **`coats`**: a wall from its outside in, each coat with a name, a thickness, a material and a cut layer. A coat may belong to another `part` (its own label and step), begin further along the wall (`from`) and end in a `scallop`ed edge. With `swells` all coats go to a second outline together.
- **`vessels`**: one trunk from a point to one or more others, branching over a wall's inner or outer side or over a limb, cut and swelling with it. Draw two trees, `artery` and `vein`, with slightly different ways.
- **`folds`**: ridges along a wall (`on`, `height`), such as the folds of a stomach or the ridges in a heart, or fins round a ring (`outline`).
- **`threads`**: many fine threads between two rings.
- **Muscles and nerves** are limbs. `[across, deep]` in the radius list makes a flat strap, and `hugs` bends it round the body it lies on. The build draws a muscle in bundles, with a white tendon where it runs out thin and a flat cut face where it ends thick, and a nerve as cords; `sheath` puts a hollow coat round the first part of a limb, so that its cords come out of it.

<!-- guide: - -->
```json
{"wall": [
 {"type": "coats", "outline": [[2.4, 13], [4.4, 11], [5.2, 7.4], [4.2, 3.6], [1.9, 0.7], [0, 0]], "coats": [
  {"name": "wall-muscle", "thickness": [0.8, 1.3, 1.5, 1.6], "material": "muscle", "layer": "wall", "outer": true},
  {"name": "lining", "thickness": 0.35, "material": "membrane", "layer": "inside"}]},
 {"type": "vessels", "name": "arteries", "on": "wall-muscle", "from": [3, 12.6, 100], "to": [[[5, 8, 52], [2.5, 1.5, 48]], [5, 8, 150]], "width": 0.4, "material": "artery"},
 {"type": "folds", "name": "ridges", "on": "lining", "count": 18, "height": 0.35, "thickness": 0.42, "material": "membrane"}]}
```
<!-- /guide --><!-- guide says: (The starter's wall is written so.) -->
```json
{"nerve": [{"type": "tube", "name": "cable", "path": [[3.3, 22, 180], [4.1, 25.6, 180], [5.6, 30, 180]], "radius": [0.95, 1.7, 1.75], "sheath": {"thickness": 0.3, "points": 2, "material": "tissue-white"}, "material": "nerve"}],
 "strap": [{"type": "tube", "name": "upper-muscle", "path": [[10.9, 8.2, -99], [12.2, 12.6, -100], [11.9, 20.5, -104], [9.3, 27.2, -108]], "radius": [[4.3, 0.12], [4.5, 0.45], [4.2, 0.95], [2.7, 0.95]], "hugs": true, "material": "muscle"}]}
```

- **A page of tissue wants at least three of these kinds**; the build warns below that. Use the real numbers (seventy folds, six muscles).
- **A flow along a line** counts `from` and `to` of a step as lengths along its `path`, not as s.
- An organ hangs in the body and stands on nothing: `"floats": true` on an upright one takes the shadow away.

## Bodies with rooms

An organ that is no turned shape (a heart, a stomach, a kidney, a lung) is a **`body`**: a few limbs blended into one solid, with `hollows` in it. Give the outside a limb for each chamber or lobe that shows, and each hollow limbs of its own inside them.

- **One wall between two rooms**: the wall is what the hollows leave. A hollow that names a limb as `beside` keeps clear of it and wraps round it as a crescent: the right room of a heart round the wall of the left one.
- **Ways through**: a hollow whose limb runs into the next hollow opens into it; one that runs out of the body is an opening, for a vessel that begins there. A vessel is a `body` too, with a limb for each branch and `"ends": ["round", "cut"]`.
- **Each hollow may have a `part`**: its own label, step and close-up. `pillars` stand up in it; `folds` `on` its name line it with cords of muscle (`cords`), with `fine` strands between them, all round or over an `arc`; `vessels` run over its wall too.
- **It beats**: limbs, hollows and pillars take `swells` with up to three quantities in one body. The vessels on it, the fat `over` it, its cut face and its folds go along.
- **A squeeze that travels**: `wave` on the body: a tight ring that runs along a line as its quantity goes from 0 to 1, and is not there at either end. It narrows the hollow, takes the outside in a little, and carries lining, folds, inlays, units and vessels along. What lies in the hollow is a body of its own with `"wave": "gut"`, the name of the first. `{"wave": {"by": "roll", "strength": "busy", "path": [...], "squeeze": [0.35, 0.75], "wide": 1.7}}`; a mouthful in a gullet has a `bulge` too. A step sweeps the quantity to about 0.7, so that the ring is there when it comes to rest.
- **Which way muscle runs**: `"fibres": "along"`, `"round"` or `"slant"` on a body or an inlay, by the body's limbs. The outside gets fine lines that way; on the cut face fibres along it show as lines, round it as the dots of their ends, slantwise as short strokes. Three layers of a gut are a body and two `inset` inlays, each with its own.
- **`"opaque": true`** on a body that is cut open puts its cut face where it is: what lies behind it in the solid is hidden, and half of a vessel sunk in it too.
- **Labels stay on what swells.** The build tries every line's end with each quantity at both ends of its way, and takes places that are on their part in all of them. Where there is none (a vessel on the outer rim) the end goes along with the body. Give no `anchors`, or one that lies on the part full and empty.
- **`valve`**: `leaves` with cords between two rooms, `pockets` where a vessel begins; `by` 0 is shut, 1 open. Its leaves may be unlike one another, it hangs from a `ring`, and `moves` with the limbs that end there.
- **`clock`**: goes round from 0 to 1. A table of it for every chamber, valve and flow gives each its moment, and steps that `sweep` the clock, one stretch each, tell the round in order:

```json
{"quantities": {"beat": {"type": "clock", "seconds": 2.4},
 "top-up": {"type": "table", "of": "beat", "points": [[0, 0], [0.3, 0], [0.4, 1], [0.56, 0], [1, 0]]},
 "squeeze": {"type": "table", "of": "beat", "points": [[0, 0], [0.46, 0], [0.68, 1], [0.76, 1], [0.88, 0], [1, 0]]},
 "let-in": {"type": "table", "of": "beat", "points": [[0, 1], [0.45, 1], [0.5, 0], [0.86, 0], [0.93, 1], [1, 1]]},
 "let-out": {"type": "table", "of": "beat", "points": [[0, 0], [0.53, 0], [0.58, 1], [0.75, 1], [0.8, 0], [1, 0]]}}}
```

- The checks see a body at rest (every quantity at 0). Let vessels that stand whole begin just above the cut opening, and keep their stumps short: a wide drawing is a small one.
- **A second tissue in the wall** is an `inlay` of the body: `{"name": "marrow", "inset": 0.4, "material": "fat"}` (the body's own shape, so much further in) or limbs of its own (the pyramids of a kidney). It shows on the cut face, never beyond the body or in a hollow, and takes a `part`, a label and a `pattern`.
- **Small pieces in number** (filters, tubules, air sacs, lobules) are `units` `in` a body or an inlay: a kind, a count and a size. `vessels` with `"side": "cut"` branch over the cut face, as they run inside the wall.
- `examples/heart.json` is a finished one.

## Likeness

`likeness` says what the real thing is known by, from a section drawing and a page that you have read. `knownBy`: three to eight parts or shapes that must be seen on the opening page. `proportions`: one to five shares of one measure by another, each with its source; the build measures the drawing as it opens and refuses a share outside `[low, high]`, with the size that would be right.

```json
{"likeness": {"knownBy": ["cornea", "iris-ring", "lens-body", "screen", "cable"],
 "proportions": [{"what": "the lens across, by the length of the ball", "of": ["lens", "across"], "to": ["white", "length"], "is": [0.36, 0.46], "source": {"name": "Optom Vis Sci 2016, the adult human eye", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC4692191/", "quote": ["Lens equatorial diameter (mm) MRI 9.60", "Axial length (mm) MRI 25.0"]}}]}}
```

For the body the numbers are there already: `py scripts/measures.py knee` prints sizes and movements from published studies, each with its page. `{"measure": ["thigh bone depth", "shin bone depth"], "of": ["thigh-bone", "wide"], "to": ["shin-bone", "wide"]}` compares two of them, without `what`, `is` and `source`; outside their range is a warning. How far a joint swings is held against them unasked.

It cannot tell a bump from a dent, a wrong colour or a forgotten part: hold the picture beside the drawing (SKILL.md, workflow).

## Moments, events and parts that move

- A step's `hold` sets the scene for its moment: `{"drive": 1, "heat": 0.6}` shows the water warming in step 3 and `{"heat": 1}` boiling in step 4. Held quantities ease to their values in about a second; the reader moving the control releases them.
- `motion.events` change the machine when a quantity passes a value: `{"when": "steam", "above": 0.85, "set": {"drive": 0, "snapped": 1}}`. Setting the drive moves the control as if pressed (the shown step stays); other names must be quantities of type `state` or `latch`. Entering a step looks at every event afresh, so a step that holds `steam` at 1 shows the kettle switching itself off.
- A part with `move` goes between two positions with a quantity: a switch lever tips (`turn`, about a `pivot`), a disc snaps out (`shift`). Moving parts are made of small pieces (boxes, cylinders, plates, knobs, whole revolves).
- <!-- guide: - -->**One shape that moves in a part that stands** (a flap in a throat) has a `move` of its own, written as on a part: `{"type": "cylinder", "name": "flap", "at": [4.5, 19, 94], "axis": "radial", "radius": 0.58, "length": 0.09, "material": "brass", "move": {"by": "drive", "turn": 78, "pivot": [4.5, 19, 94]}}`. Shapes of one part with the same `move` go together (the flap and its pin). The build makes them a part `part-shape` with the part's name and in all of its steps; in a drawing with `systems` it is plain metal, unless a system lists that id. With `space` it rides on its part.<!-- /guide --> Where every shape of the part has a `move`, each its own (three small bones that rock), the part and its label stay with the first of them, and nothing may ride on it.
- **Lines and close-ups go with such a part** once it travels more than 1.5 percent of the machine; you set nothing for it. In every view the build places the part where it stands then (the opening page with the control at its start, the switched-off page at 0, a step at its `hold`, a `sweep` at the end where more labelled parts show) and looks for a line that stays clear of every text and line through the whole travel. Where none does, the line is right at the places of rest and fades between them. A close-up is judged where the part comes to rest: at the end of its step's sweep.
  - Points you give on such a part (`anchors`) are written as it lies with its quantity at 0.
  - A part that slides out of sight has no line there, and the build's notes name the views. If it is the opening page, choose another `drive.start`, a wider cut, or label a piece that stays in view.
- **What changes colour**: a material may turn into another as a quantity rises: `{"role": "bread", "becomes": "toast", "by": "crust"}`. Choose a real change of the thing itself (browned, charred, charged), let the quantity be one the machine really has, and show it on a gauge. A tint deepens or fades; a jump to another colour, like a signal lamp, is refused. Two other changes have keys of their own: a wire that glows is a `hot-wire` with `motion.glow`, a liquid that warms has `warm`.
  - Toasting: `"brown"` lags behind the heat, `"crust": {"type": "latch", "of": "brown"}` keeps what is browned, and an event `{"when": "power", "above": 0.5, "set": {"crust": 0}}` puts in fresh bread.
- **A spring** is a `coil` whose `squeeze` names what holds one end: a part with a straight `move` (a lever, a plunger, a button), or in a machine with a crank a valve's link. The build finds which end is held, checks that the other sits on something that stands still, and that its turns have room when it is shortest. `"at": [r, phi]` winds it round a line beside the main axis.
- `drive.kind: "switch"` draws an on/off switch instead of a lever (labels: two single words). A thermostat cycles with two events (above and below); a toaster pops with a state and a moving part; a valve opens at a pressure with an event and a `move`.

Labels: leave `anchors` out and the build finds a point of the part the reader sees in the opening view; see-through parts (glass, clear plastic) never hide an anchor, and a liquid carries its label inside it, next to the cut.

## What a liquid's motion looks like

| motion | the surface | inside |
|---|---|---|
| still | flat | nothing moves |
| vortex | dips in the middle, deeper as `by` rises | specks spiral round |
| circulate | flat | specks rise along the wall and sink in the middle (`reverse`: rise in the middle, as when heated from below) |
| boil | ripples, more as `bubbles` rises | bubbles form on the bottom, rise and grow; steam gathers above the surface |
| drain | falls with `level.by` | as its other motions |
| vortex + circulate | dips | specks circulate and swirl |
| circulate + boil | ripples | specks circulate, bubbles rise (a kettle) |
| vortex + boil | dips and ripples | specks swirl, bubbles rise |

`warm` tints the liquid warmer as its quantity rises. In the close-up, circulation is drawn as two loops in the section, and boiling as a rising track with the bubbles enlarged.

**Food that gets finer** (beans to powder, fruit to a smooth drink): the pieces shrink with a quantity of its own that rises slowly and that each step holds. Never let `chop` follow the speed: then all is chopped at once, and grows whole again when the machine slows. In `motion.quantities` (`target` is what the speed follows): `"fine": {"type": "lag", "target": "target", "up": 9, "down": 30, "off": 30, "snap": 0.002}`. The pieces: `{"kind": "beans", "count": 110, "size": 0.32, "chop": "fine"}`. The steps: `"hold": {"fine": 0}` where they are whole, then 0.45, then 1. For the powder that gathers, a second shape in the same part: `{"type": "contents", "name": "powder", "wall": "jarIn", "from": 8.4, "level": {"by": "fine", "from": 8.45, "to": 9.4}, "liquid": "coffee", "layer": "jar"}`.

## Placed shapes and the opening state

- `at` is the centre of a box, cylinder, cone, sphere, knob or spout. With `"anchor": "base"` the shape starts at `at` and runs along its own axis (a foot whose top touches the base: `at` at the base's bottom, `axis` axial, a negative length is not needed).
- The page opens running, with the control at `drive.start`; the gauges show their quantities at that setting. A gauge whose value follows from the control alone gets a handle by itself, and dragging it moves the control; one that goes by a clock or a crank, a `latch`, or anything behind a switch only shows. Below `drive.off` the machine is off.

## One body

A machine cut open is still one body. Every solid must touch or overlap the rest, with the cutaway closed and in every step's cut; the build refuses one that hangs free, and gives the gap and the fix.

- What stands still is held by what stands still: a motor's case needs a shelf, a bracket or a floor, not only its own shaft. What turns may keep a small running gap from what carries it.
- Plan the wedge first. Put what the story shows on the outside (a knob, a handle, an outlet) on the wall that stays, or on the edge of the cut. When a `port` lies inside the wedge, the build turns the wedge to run along the pipe, so that one plane cuts both, and says so in a NOTE.
- A pipe that leaves a casing is a `port`, never a `tube` that ends at the wall.
- Small things on a wall that is cut away take `"with": "that layer"`.
- <!-- guide: jar box crank round hand-pump -->A standing machine's housing has a bottom. `housing` has one by itself; an open tube is refused.<!-- /guide -->
- <!-- guide: - -->Two walls never share one surface (the validator warns: only one of the two is seen). Let one end inside the other's wall.<!-- /guide -->
- `"loose": "the lid is shown lifted off"` is only for a thing that really is apart.

## Windows: a skin opened in several places

A wedge takes one slice out of a whole layer, so everything inside shows along its full length. A round body with rooms (a submarine, a rocket, an airship, a tank wagon) is better opened as books open it: several openings with stepped edges, strips of skin left between them. Give the outer `revolve` `windows` instead of a `layer`. `examples/submarine.json` is the worked example.

- **Wedge or windows?** A wedge for a machine whose parts follow one another along the axis and share one flow (an engine, a pump, a dryer): the reader has to see the whole way. Windows for a body with separate rooms, or when the outside itself matters (a hull with its sail and fins). A skin has one or the other.
- **An outline** is a loop of `[s, phi]` points on the skin: s along it, phi round it (horizontal: -90 is the top, about -14 faces the reader, 60 is as low as anything is seen). Straight steps of half a unit to a unit read as torn plating; `round` takes the sharpness off the corners.
- **Size**: one window for each room, a little shorter than the room, reaching from the roof (`-110`) or from under what stands on the roof (`-60`) down to where the floor and what lies under it can be seen (`50` to `60`). Leave 1 to 2 units of skin between windows, over the bulkheads. The skin must keep 160 degrees everywhere.
- **What stands on the skin** (a sail, a hatch, a fin) needs skin under it: the build refuses a part that sits on a piece taken away. Lead the outline round it.
- **Two skins**: a pressure hull or an inner tank inside the outer skin is a second `revolve` with `"inner": true` and its own, smaller windows, set in by about half a unit on every side, so that its rim shows inside the outer one.
- **The edge** is pale by itself and as thick as the wall: a wall of 4 to 6 percent of the radius reads well. Where a window crosses the top of the body, the line of the missing roof stays as a hair line.
- **Inside**: paint each room its own colour (`room-ochre`, `room-green`, `room-blue`), the body dark (`hull-dark`, flat pieces of it `hull-plate`), the inner hull light. The reader looks in from the front and a little from the left end, so what stands against a room's left wall is hidden by the skin: put the thing the room is about in its middle or toward its right.

**Water in a tank** of a machine that lies down is a `pool`: the space between two walls, filled from below to a level that a quantity sets. The surface stays level. A step shows it filling or emptying with `sweep`, which runs a quantity from one value to the other again and again. (In a standing machine a liquid is `contents`.)

## Machines that are not round

A machine need not have a turned shape in it. A toaster, a radio, a door chime or a steam engine's frame is made of `plate`s, `box`es, cylinders and tubes, and the build takes its size from all of them. What to know:

- **Stand it up** (`"orientation": "upright"`) when it is about as tall as it is wide. The two columns of labels leave a tall, narrow room: a machine up to three quarters as wide as it is tall fills it well, one as wide as it is tall still does, one twice as wide comes out small, and lies down better if it has a long side to lie along.
- **A `plate` with `"plane": "cross"` in a machine that stands up is a plan**: you draw what you would see from above, `[u, v]` with u to the right and v toward the reader, and `thickness` is its height, half of it above and half below `s`. A whole case is one such plan pulled up. (In a machine that lies down the same plate is a slice across it: a bulkhead, a flange.)
- **The wall** of a case is one plan with a hole in it. Name a cut layer as its `clip` and its front is cut open as a turned wall would be, with a pale cut face: a wedge of `[-80, 50]` takes away the front and the front left corner. Floor and lid are plans without `clip`, so that their edges stay whole. A corner is an arc: `["arc", u, v, radius, from, to]`, 0 toward the reader (up on paper), 90 to the right.

```json
{"cut": {"layers": {"case": [-80, 50]}},
 "parts": [{"id": "case", "name": "Case", "shapes": [
  {"type": "plate", "plane": "cross", "name": "floor", "s": 0.2, "thickness": 0.4, "material": "plastic-black",
   "outline": [["arc", -3.5, 1.5, 1, 270, 360], ["arc", 3.5, 1.5, 1, 0, 90], ["arc", 3.5, -1.5, 1, 90, 180], ["arc", -3.5, -1.5, 1, 180, 270]]},
  {"type": "plate", "plane": "cross", "name": "wall", "s": 5.9, "thickness": 11, "material": "plastic-red", "clip": "case",
   "outline": [["arc", -3.5, 1.5, 1, 270, 360], ["arc", 3.5, 1.5, 1, 0, 90], ["arc", 3.5, -1.5, 1, 90, 180], ["arc", -3.5, -1.5, 1, 180, 270]],
   "holes": [[["arc", -3.5, 1.5, 0.7, 270, 360], ["arc", 3.5, 1.5, 0.7, 0, 90], ["arc", 3.5, -1.5, 0.7, 90, 180], ["arc", -3.5, -1.5, 0.7, 180, 270]]]},
  {"type": "plate", "plane": "cross", "name": "lid", "s": 11.6, "thickness": 0.4, "material": "plastic-red",
   "outline": [["arc", -3.5, 1.5, 1, 270, 360], ["arc", 3.5, 1.5, 1, 0, 90], ["arc", 3.5, -1.5, 1, 90, 180], ["arc", -3.5, -1.5, 1, 180, 270]]}]}]}
```

- **A slot in the wall** (for a lever, a card) is a gap in the plan: trace the wall as a C, out along the outside and back along the inside. A slot in the lid is a hole.
- **Upright things inside** (a circuit board, a partition) are thin plans with a large `thickness`, or a `plate` in the side plane, whose outline is `[s, r]`.
- **To find `[r, s, phi]`** of a point that you know as x to the right and z toward the reader: r = sqrt(x*x + z*z), phi = atan2(x, z) in degrees. A row of things along a flat wall has a different r and phi for each of them.
- **One thing moves straight**: `move` with `shift` ([outward along the pivot's phi, along s]) or `turn` about a `pivot`. That needs no `axes`.
- **Turned pieces** (a knob, a roll, a spring's rod) stand where you put them as `cylinder` with `"axis": "axial"`, `"radial"` or `"round"`; a `revolve` or `lathe` is always on the main axis.

## Solids in space

A file with `"space": "xyz"` writes every place as `[x, y, z]`: x to the right, y up, z toward the reader, whether the thing lies or stands. It is the way to describe whatever is not built round one line, and `py scripts/start.py free subject.json` begins such a file; `reference/free.md` tells how to go about it.

- **A `solid`** has a `form` (`box`, `plan`, `turned`, `rod`, `tube`, `lens`, `spring`, `ball`, `iris`, `gear`) and the sizes of that form. `toward` says which way it points, `spin` turns it about that, `repeat` and `mirror` draw it again. The build turns each into a few plain closed pieces with places of their own; the main axis is laid through the middle of the whole thing, so that it is framed and turned about there.
- **`cut.boxes`** take away boxes of space instead of wedges: `{"front": 0}` is a flat section at z = 0. A solid that names one as its `cut` is cut through and shows a filled face; one that names it as `with` is taken away whole. The cut is the same in every step.
- **A part `move`s** by `swing` about a `hinge` and by `slide`, any way in space, and `turns` on and on; `motion.play` is a clock for it, `when` lists its moments, and a step shows a stretch of the clock with `play`. A list of moves gives each its own moments: all slides add up, and a hinge goes along with its part. **`rides`** names the part that carries this one, up through any number of them; the parts of such a row follow the same clock. **`ends`** pins the ends of a spring or a rod to parts that move.
- **`seen`** and **`lean`** say from where the reader looks and how far the whole thing is drawn slanting. A cut that turns away from the reader is named with the side from which it lies open.
- **Close-ups** show the drawing itself, larger, from where the reader stands or a little beside it, with all that stands round the subject. What still hides the subject is left out.
- **`likeness.size`** is the real thing's width, height and depth; the build compares the shares. `proportions` are not asked for.
- Two solids never share a name. Up to 32 parts. When seven sentences find no room round the drawing, the last label becomes a small one with its anchors, and a warning says so. The copy that `mirror` makes of `wall` is called `wall-far`.
- **Tissue** (`body`, `tube`, `vessels`, `units`, `valve`) stands beside the solids, with all its points as `[x, y, z]`; it names its box as `cut`, and `[across, deep]` of a flat limb is then across the drawing and toward the reader. It moves with its part, and a tube `tied` to moving parts follows them. `reference/flesh.md` tells how to go about organs (starter `solid-organ`) and joints (starter `joint`).
- Shapes described round the axis (`contents`, `coats`, `revolve`) may stand in such a file; their r, s and phi are then measured from x = y = z = 0, along x in a thing that lies and along y in one that stands, and nothing is moved to the middle. A `revolve` with a `layer` keeps its wedge.

## Blades in the open

A desk fan, a ceiling fan, a propeller and a wind turbine turn their blades in free air, far wider than the body behind them. Write `"open": true` on the row, and on nothing else:

```json
{"type": "blades", "at": 8.7, "count": 4, "open": true, "chord": [2.2, 5.6], "stagger": [38, 66], "thickness": [0.16, 0.08], "camber": 0.14, "foil": true, "hub": 1.35, "tip": 7.4, "material": "brass", "spool": "fan"}
```

- **How long**: measure the body, the longer of its length and its width (its diameter). A blade's length here is `tip`, the distance from the axis to its tip, not the diameter of the whole wheel. A `tip` of 0.6 to 0.8 of the body reads best; the build warns above 1.2 and refuses 2.5. Real ones that are longer are drawn short, and their label says so: "Drawn short here: real ones are far longer."
- **A machine's size**, for framing, shading and limits, is taken from its turned shapes and its open blades. Rings, tubes, wires, guards, boxes, plates and ports do not count; no fake rim is needed.
- **They face the reader.** The page opens on the end where the blades stand, and the build warns when a `face` you wrote shows their back. Cut the body as usual (`[-130, 40]`): the inside shows behind the blades. Buttons, a switch or a cord go where that view sees them, on the blades' side of the foot.
- **Nothing may stand in their way.** The build turns the row and names the piece it strikes (a neck, a tower, a guard) and where the row would be free.
- **A wire guard** is one shape, `guard`: the line that every wire follows, from the back ring out to the rim and in to the front ring. With a `layer` the wires toward the reader are left out and the rings stay. Its back ring has to touch the case, its front ring a badge or nothing.

| | desk fan | wind turbine | ceiling fan |
|---|---|---|---|
| how it lies | lying, the air leaves at the right | lying, the wind comes from the left | `"orientation": "upright", "hangs": true` |
| its face | the blades, at the right: found by the build | the blades, at the left: found by the build | the underside: `hangs` |
| its air, a flow through a passage | `from` -2 `to` 16: `"dir": -1` | `from` -4 `to` 12: `"dir": 1` | `from` 7 `to` 1.5: downward, `"dir": 1` |
| body | motor case s 0 to 6, r 2.7; blade hub to 10.4 | nose s 0 to 3.9, r 1.7; nacelle s 4.4 to 17, r 3.5 | mount at s 16, rod, motor case s 5.6 to 9, r 3.2 |
| row | as above, inside `"guard"` `[[2.6, 5.5], [7.4, 6], [8.5, 8.2], [7.6, 11], [1.6, 12]]` | at 2.4, 3 blades, tip 10.5, chord [2.4, 0.8], stagger [-62, -84] with `"dir": 1` (clockwise, seen from the wind, as big ones turn), thickness [0.5, 0.12] | at 5.3, 4 blades, tip 10, chord [1.8, 2.8], stagger [78, 78], `wood` |
| held by | a neck: `port` on the case, `"phi": 90, "radius": 0.85, "reach": 10.6, "bore": false`; a round foot: `cylinder`, `"at": [10.8, 3.6, 90], "axis": "radial", "radius": [5, 4.6], "length": 0.9` | a tower: `port` on the nacelle, `"phi": 90, "radius": 1.7, "reach": 10.4`. Its label: "Only its top is drawn." | a `cylinder` rod between the mount and the case |
| what drives what | rotor, shaft, hub and blades on one `spool` | nose, blades, main shaft and big gear on one slow spool; the generator on a fast one with `dir` the other way (a real pair of gears: `axes`, the slow spool on the axis `main`) | drum and blades on one spool, round coils that stand still |

## A piston moved by hand

A bicycle pump, a soap pump or a syringe has no crank: the piston goes to and fro by a quantity, and a switch keeps it pumping. These quantities do it; `h` is where the piston stands (0 down, 1 up):

```json
{"drive": {"name": "Pumping", "kind": "switch", "idle": 0.5, "start": 0.7, "labels": ["Stop", "Pump"]},
 "quantities": {
  "on": {"type": "table", "of": "drive", "points": [[0, 0], [0.4, 0], [0.5, 1], [1, 1]]},
  "way": {"type": "state", "start": 1},
  "lift": {"type": "mul", "of": ["on", "way"]},
  "h": {"type": "lag", "target": "lift", "up": 0.7, "down": 0.7},
  "push": {"type": "sum", "terms": [["on", 1], ["lift", -1]]},
  "low": {"type": "table", "of": "h", "points": [[0, 1], [1, 0]]},
  "squeeze": {"type": "mul", "of": ["push", "low"]},
  "open": {"type": "table", "of": "squeeze", "points": [[0, 0], [0.55, 0], [0.75, 1], [1, 1]]}},
 "events": [{"when": "h", "above": 0.93, "set": {"way": 0}}, {"when": "h", "below": 0.07, "set": {"way": 1}}],
 "running": "on", "gauges": [{"name": "Air pressure", "of": "squeeze"}]}
```

- **What moves**: handle with its rod, and piston, are two parts with the same `"move": {"by": "h", "shift": [0, 8.4]}`; draw them as they stand at the bottom. A whole `revolve` with `clip` shows a cut piston, and the cut goes along with it. The valve is a disc that moves by `open` against a `coil` whose `squeeze` names it.
- **The air** is a `charge` in the barrel. Without `axes` its `link` names the part that carries the piston, `crown` is the s of the piston's face at the bottom, and its `states` are read from `by`: `{"type": "charge", "link": "piston", "side": "below", "r": 1.68, "crown": 3.4, "bottom": 2.6, "by": "squeeze", "clip": "barrel", "states": [[0, "air", 0.12], [1, "squeezed", 0.9]]}`. Squeezed air is blue: paint the barrel another colour.
- **Steps** hold the stroke and sweep the piston. Up: `"hold": {"lift": 1, "push": 0}, "sweep": {"of": "h", "from": 0, "to": 1, "seconds": 3}`. Down: `"hold": {"lift": 0, "push": 1}, "sweep": {"of": "h", "from": 1, "to": 0.15, "seconds": 3}`. Valve open: `"hold": {"lift": 0, "push": 1, "h": 0.12}`.
- **A pressure gauge** on the foot or the hose is another thing than the gauge above, which reads the air in the barrel and falls to nothing at every up-stroke. It stands beyond the valve and reads the tyre: it climbs as you pump and never falls back. Give it a quantity of its own, `"tyre": {"type": "lag", "target": "tyreTo", "up": 6, "down": 6}` with `"tyreTo": {"type": "latch", "of": "open"}`; the needle `move`s by `tyre`, and so does the page's own gauge (`"name": "Tyre pressure", "of": "tyre"`).
- A pump is tall and thin: about 4 wide and 15 high, the handle 8 to 9 above it when it is up.

## A slender machine that stands

A toothbrush, a shaver or a torch on its end is a round machine that stands. From the lying starter `round`: write `"orientation": "upright"`, take out `face`, the `stand` and the flow, and make the case a `housing`, which has a floor. Then `s` is the height from the bottom, and phi -28 faces the reader (-90 is left, 90 right):

```json
{"cut": {"layers": {"case": [-72, 72], "core": [-60, 60]}},
 "shapes": [
  {"type": "housing", "name": "case-wall", "outline": [[1.42, 0, 1], [1.6, 0.35, 1], [1.6, 11.6, 1], [1.25, 13.9, 1], [0.7, 15.6]], "thickness": 0.16, "top": true, "hole": 0.3, "material": "plastic-blue", "layer": "case"},
  {"type": "revolve", "name": "low-shelf", "profile": [[0, 2], [1.46, 2], [1.46, 2.16], [0, 2.16]], "layer": "core", "material": "plastic-grey"},
  {"type": "cylinder", "name": "cell", "at": [0.4, 2.1, 90], "anchor": "base", "radius": 0.7, "length": 4.7, "sides": 40, "material": "plastic-yellow"},
  {"type": "revolve", "name": "mid-shelf", "profile": [[0, 6.75], [1.46, 6.75], [1.46, 6.93], [0, 6.93]], "layer": "core", "material": "plastic-grey"},
  {"type": "cylinder", "name": "button", "at": [1.6, 5.5, -90], "axis": "radial", "radius": 0.4, "length": 0.3, "material": "rubber"}]}
```

- What stands inside rests on a shelf: a disc across the case, cut by its own narrower layer. The button, the charge light and a switch go to phi -90 or 90, on the edge of the cut.
- Draw it 15 to 25 high and 3 to 4 wide, a little stouter than the real one, so that its inside can be seen. It fills the height of the stage and leaves room beside it: that is right for a slender thing, and no cord or stand is needed to fill the page. Four to six labels go in two columns beside it.

## A part that rocks or vibrates

A toothbrush's shaft, a shaver's blade or a clipper's comb goes to and fro by itself while the machine is on. A state gives the way, a lag follows it, and two events turn it round at the ends. `rock` swings from -1 to 1, as far as the control `size` lets it:

```json
{"quantities": {
  "target": {"type": "table", "of": "drive", "points": [[0, 0], [0.12, 0], [0.13, 0.4], [1, 1]]},
  "size": {"type": "lag", "target": "target", "up": 0.4, "down": 0.4},
  "on": {"type": "table", "of": "drive", "points": [[0, 0], [0.12, 0], [0.13, 1], [1, 1]]},
  "way": {"type": "state", "start": 1},
  "tug": {"type": "mul", "of": ["on", "way"]},
  "h": {"type": "lag", "target": "tug", "up": 0.14, "down": 0.14},
  "rock": {"type": "mul", "of": ["h", "size"]}},
 "events": [{"when": "h", "above": 0.85, "set": {"way": -1}}, {"when": "h", "below": -0.85, "set": {"way": 1}}],
 "running": "size"}
```

- Every part that goes along names it: `"move": {"by": "rock", "turn": 13, "axis": "axial"}` twists to and fro round the main axis (a shaft and its brush, each with the same `move`), `"move": {"by": "rock", "shift": [0, 0.3]}` slides along it, `[0.3, 0]` across it. A part with `move` has no `spool`.
- The page shows it slowly enough to be seen; the label or the caption says how fast it is: "faster than you can see". `up` and `down` set the pace; much below 0.1 the eye sees only a blur.
- In the step, a red mark shows the way: `{"type": "turn", "r": 1.9, "s": 20.9, "from": -125, "to": -60, "by": "size"}`.

## What this skill can and cannot draw today

Kept current each round.

- Draws well: machines built round one axis, lying down (engines, turbines, fans, pumps, motors, dryers, drills, vacuum cleaners), standing (blenders, kettles, mixers, grinders) or hanging (a ceiling fan), with blades in a casing or in the open; see-through jars and tanks with liquid and loose pieces inside; round hulls with rooms, opened by windows (a submarine).
- Draws organs, joints and bones cut open (see Tissue and limbs), and things that stand still (see A body that stands still).
- Draws with `axes` and `links` (see Machines with more than one axis): one crank, rod and piston in one upright cylinder; cams with valves that slide along the cylinder, and an eccentric that moves a slide valve with steam on both sides of the piston; pairs of plain gears on parallel shafts, also in a machine that lies down (see Gears in a machine that lies down); a chain or a toothed belt round two or more wheels, driven by the crank. So: a petrol, diesel or gas engine with one cylinder, a steam engine with one upright cylinder and a slide valve, a piston pump. A piston that a hand moves needs no `axes`.
- Draws boxy machines (see Machines that are not round) from plates: a toaster, a radio, a door chime. Their edges are plain; there is no automatic detail for them beyond screws and grips.
- Draws roughly: parts off the axis (handles, feet, knobs, spouts, brackets) as plates, paths and small shapes; flattened nozzles; a lever or a latch as one piece that shifts or tips between two positions (`move`), not as a linkage that passes motion on.
- Draws nearly any other physical thing from solids placed by x, y and z (see Solids in space): a camera, a lock, a stapler, a loudspeaker, with parts that swing on hinges and slide any way.
- Not supported in a file described round one axis, and refused there: several cylinders; engines with a swinging rotor; conveyors, chain hoists and belts that no crank drives; bevel, worm, planetary and shifting gears; clockwork (escapements, pendulums, balance wheels); the bodies of cars and other vehicles; locks, sewing machines and typewriters (levers and linkages); printers, washing machines and dishwashers.
- Cannot work out by itself: linkages (rods and levers that move one another, other than crank, rod and piston), rocker arms, a spring that bends or stands across the machine, shafts at a slant, a drum on a horizontal axis with water at the bottom, whole people, animals and figures, ideas, and motion other than turning round an axis, a part that goes between two places, a turned shape, a limb or a body that swells, a valve, what the links above drive, liquids moving and pieces carried by them.
- At the edge: say in one sentence what the page leaves out, and never fake a shape. Whole people, animals and ideas are not drawn.

## Machines with more than one axis

An engine's crank lies across the cylinder, its cams beside it. So it names further `axes`, says with `links` how one thing moves another, and in `cycle` which crank times it all. You give sizes and timing; the build works out every motion and the outline of every cam and tooth, and turns the crank through a cycle to see that no part runs through another. `examples/petrol-engine.json` is the worked example.

- `"orientation": "upright"` is required with `axes` (one exception: the next section). The main axis is the cylinder's; the crank's crosses it lower down.
- **Angles** are the crank's, in degrees: 0 is the piston at the top at the start of the cycle. A four-stroke engine sucks from 0 to 180, squeezes to 360, burns to 540 and blows out to 720. With `"toward": 180` and `"dir": 1` the crank, seen from its end, turns clockwise.
- **`axes`**: `{"at": [r, s, phi], "toward": 180}` is a shaft seen end on, its own s growing away from the reader; `"toward": "along"` is a line up the machine beside the main axis, for a valve. Seen end on, a shape's phi runs like a clock: 0 up, 90 right.
- **Where a shape belongs**: `about` an axis (it stands still: a bearing, a valve seat), a `spool` whose own `axis` is that shaft (it turns: crank, cam, gear, flywheel), or `rides` a link (it goes with the piston, the rod or the valve): one of them, or none, and it stands on the main axis.
  - `"rides": "piston"`: s = 0 is the piston's pin. `"rides": "piston.rod"`: a cross plate whose [0, 0] is the crankpin and [0, rod] the piston's pin. `"rides": "inlet"`: along the valve's own axis, as it stands when shut.
- **`links`**: a `slider` (crank, throw, rod, the cylinder it runs in), a `follower` (a cam and its valve), `gears` (two plain gears on parallel shafts), `chain` (a chain or belt round a wheel on each shaft; `--table chain`), and `timing` (a drive hidden behind a labelled cover).
- **Shapes of links**: `cam`, `roller`, `gear` and `chain` take their outline from their link; `charge` is the gas in the cylinder, `spark` the plug's flash; a `coil` with `squeeze` a valve's spring.
- **The cut** is one flat plane through the cylinder and the shafts seen end on: one layer `[-90, 90]`. The cylinder is a turned shape with that `layer`; blocks, cases, pipes and the piston name it as `clip`. Leave the crank, the rod, the valves and the cams whole (but a slide valve, cut, shows its hollow). What is let into a block (a `bore` pipe, a seat, a guide) opens the block by itself.
- **Quantities**: `cycle` follows the crank: a flow that runs only while its valve is open, a spark, a pressure gauge. Multiply it by one that is 1 while the machine runs.
- **Steps**: `crank` is the stretch of the turn a step tells, `moment` the angle its thumbnail and close-up are checked at. With `by` a mark shows only in its own stroke.
- <!-- guide: - -->**The hand**: `motion.hand` on the crank's spool lets the reader turn the engine slowly while it is off.<!-- /guide -->
- **`"kind": "turn"`** in `cycle`, for a machine whose every turn is alike (a steam engine, a pump): angles run from 0 to 360, and a cam sits on the crank's shaft or one that turns as fast.
- **Along a shaft**: a shape's s is measured along the shaft from the axis's `at` point, growing the way `toward` points: the webs at s = 0.7 and -0.7, the flywheel at -4.2, the eccentric at 4.2. `phi` 0 of a shape on a `spool` is where it stands at crank angle 0; the crank's pin is at `[throw, 0, 0]`.
- <!-- guide: - -->**What a follower can do**: rest, rise by `lift` between `opens` and `closes`, rest again, once in a cycle. It is open for at least 20 degrees and at most three quarters of the cycle (270 degrees of a `turn`). It slides along the cylinder only, above its cam (it is pushed up) or below it (pushed down). It cannot be pulled or stop halfway.<!-- /guide --><!-- guide says: **A follower** rests, rises by `lift` between `opens` and `closes`, and rests again, once in a cycle; it slides along the cylinder only, above or below its cam. -->
- **An eccentric** is a follower that never rests: a round disc, off the middle of its shaft, turns in a ring whose rod moves the valve up and down. Give `rod` and `highest` instead of `opens`, `closes` and `roller`; `base` is the disc's radius (half the travel, plus the shaft's radius, plus some metal), `lift` the whole travel. The disc is a `cam` shape with that link; the ring and its rod are one cross plate with `"rides": "valve.rod"`, [0, 0] being the disc's middle and [0, rod] the valve's pin. What rides the valve is drawn in the **middle** of its travel.
- <!-- guide: - -->**Labels on moving parts**: a line rides with its part. The build looks for points from which it stays clear through the whole turn, and moves a label to another place when it may (leave `slot` out); it names the two labels when nothing helps.<!-- /guide -->
- <!-- guide: - -->**The magnifier's line** goes to the spot of the close-up or to a visible point of one of the parts in the step's `zone`, never to a part that moves away. Put one part that stands still into the zone (the frame, the cylinder), else the line can be left out.<!-- /guide -->
- <!-- guide: - -->**What the build refuses**, each with the numbers to change: a part that moves with nothing drawn to move it (a shaft without its wheel or chain, a valve without its cam, a crank without its pin, a hidden drive that no label names); a chain that runs askew or does not lie round one of its wheels; a rod too short for its crank or leaning more than 30 degrees; a piston wider than its cylinder, or leaving it at the top or the bottom of its travel; gears whose shafts are not a tooth's mesh apart; a cam that is not over its valve, or whose roller cannot follow it; an eccentric whose disc does not cover its shaft; a camshaft that does not turn once in a cycle; valves that open or a spark that fires at the wrong time of a four-stroke engine; any two parts that meet anywhere in the cycle.<!-- /guide -->

### A second example: an upright steam engine

One cylinder on top, the crank below it, a crosshead between them (a block that slides between two posts, so that the piston's own rod only goes straight up and down), and a slide valve beside the cylinder that an eccentric moves up and down. Nothing burns; steam pushes from above, then from below. These are the parts of the file that differ from a petrol engine:

```json
{"orientation": "upright",
 "cut": {"layers": {"block": [-90, 90]}},
 "axes": {"crank": {"at": [0, 4.7, 0], "toward": 90}, "middle": {"at": [0, 0, 0], "toward": 180}, "valve-line": {"at": [4.2, 0, 90], "toward": "along"}},
 "spools": {"crank": {"speed": "spin", "max": 0.8, "dir": 1, "axis": "crank"}},
 "links": {"piston": {"type": "slider", "crank": "crank", "throw": 1.7, "rod": 6.0, "bore": "barrel"},
           "valve": {"type": "follower", "cam": "crank", "axis": "valve-line", "lift": 1.2, "base": 1.2, "rod": 4.6, "highest": 250,
                     "slide": {"body": [14.8, 18.2], "hollow": [15.4, 17.6], "above": [17.6, 18.0], "below": [15.0, 15.4]}}},
 "cycle": {"crank": "crank", "kind": "turn", "start": 70}}
```

- **The crank's axis points to the right** (`"toward": 90`), so the shaft is seen from its side: the eccentric stands to the right of the crank at s = 4.2, exactly under the valve's line (`"at": [4.2, 0, 90]`), and the flywheel to the left at s = -4.2.
- **`middle`** is an axis that nothing turns on. Upright plates that stand still are drawn about it: with `"plane": "cross", "about": "middle"` their outline is [to the right, up], as on a sheet of paper that faces the reader.
- **Crosshead**: a part of its own whose block and pin have `"rides": "piston"`, s = 0 being the pin. The piston's body and its long rod ride the same link, higher up (the body at s = 5.3 to 6.3, its rod from 0.8 to 5.35). The connecting rod rides `"piston.rod"` as always.
- **Slide valve**: a block with a hollow in its face, its rod and a pin at the rod's lower end (at s = 4.7 + 4.6, the shaft's height plus the eccentric's rod), all with `"rides": "valve"`; the disc is a `cam` with `"link": "valve"` on the crank's shaft, the ring a cross plate with `"rides": "valve.rod"` and a hole a little wider than the disc.
- **What the valve does** is said once, in the link's `slide`: where its body and its hollow begin and end, and where the two ports lie, all with the valve in the middle of its travel, where it covers both. Fresh steam stands round the valve, so a port that the body uncovers lets it in; a port that the hollow reaches is joined to the exhaust. From that the build works out, for every degree of the crank, which port is open, what fills each room and which side pushes, and it prints the angles.
  - Give the valve's body `"clip": "block"`: cut open like the cylinder, it shows its hollow and the open port. Its rod stays whole. Labels on the valve and the piston want `anchors` on their cut faces (on the plane phi 90 or -90, where they stand at the opening page's angle).
  - `"highest"` is 270 less the 20 degrees by which the steam goes in early.
- **Steam on both sides** is two `charge` shapes in the cylinder, each with `"valve": "valve"` in place of `states`. Fresh steam is warm and dense, spent steam pale blue and thin, so that a still shows which side is pushing:

```json
[{"type": "charge", "link": "piston", "valve": "valve", "side": "above", "r": 1.88, "crown": 6.3, "top": 18.92, "clip": "block", "by": "on"},
 {"type": "charge", "link": "piston", "valve": "valve", "side": "below", "r": 1.88, "crown": 5.3, "bottom": 14.12, "clip": "block", "by": "on"}]
```

- **Flows and arrows** follow the valve too, through quantities of type `port`: `{"type": "port", "valve": "valve", "side": "above", "shows": "in"}` for the fresh steam's flow, `"out"` for the spent steam's, `"push"` for the red arrow on the piston. Multiply each by one that is 1 while the control is on. Four flows make it whole: in above, in below, out above, out below, the last two through the hollow into the exhaust pipe.
- **Steps**: tell the two strokes in two steps that borrow one view (`"lens": {"same": 2}`), with the cylinder in both zones; the reader then sees the steam change sides.
- **What is refused** here, with the numbers to change: a valve whose travel never opens a port; metal at its ends that is narrower than the port, so that steam would blow straight through; steam that comes in on the side the piston is moving toward; a drawn valve whose edges lie elsewhere than `slide` says; a port at which no drawn passage begins; a room that ends inside the piston's travel, or that does not start at the drawn piston's face.

A piston pump is the same without the valve's drive: the same `slider`, driven by a motor's shaft, and the liquid as flows.

## Gears in a machine that lies down

A drill or an electric screwdriver has a fast motor and a slow shaft, with gears between them. There are two honest ways to show it:

- **A closed gear case.** The real ones are mostly planetary, and those cannot be drawn. Draw the case whole (a `revolve` with `"whole": true`), a thin shaft going in and a thick one coming out on a slower `spool`, and let the label say what is hidden: "Gear case. Hidden gears swap the motor's speed for turning strength." No `axes`, nothing else to add.
- **One pair of plain gears**, for a machine that has them: a small gear on the motor's shaft beside a big one on the tool's. It needs a second shaft, so the file names `axes`, `links` and a `cycle`:

<!-- guide: - -->
```json
{"axes": {"main": {"at": [0, 0, 0], "toward": "along"}, "tool": {"at": [1.52, 0, -90], "toward": "along"}},
 "spools": {"rotor": {"speed": "spin", "max": 0.9, "dir": 1, "axis": "main"}, "slow": {"axis": "tool"}},
 "links": {"reduction": {"type": "gears", "from": "rotor", "to": "slow", "teeth": [8, 30], "module": 0.08}},
 "cycle": {"crank": "rotor", "kind": "turn"},
 "shapes": [
  {"type": "gear", "name": "pinion", "link": "reduction", "end": "from", "s": 1.4, "thickness": 0.9, "material": "polished"},
  {"type": "gear", "name": "big-gear", "link": "reduction", "end": "to", "s": 1.4, "thickness": 0.7, "inner": 0.3, "material": "brass"},
  {"type": "lathe", "name": "spindle", "profile": [[0, -3], [0.33, -2.9], [0.33, 2]], "spool": "slow", "material": "shaft-light"},
  {"type": "revolve", "name": "bush", "profile": [[0.38, -0.4], [0.8, -0.4], [0.8, 0.2], [0.38, 0.2]], "whole": true, "about": "tool", "material": "fitting-brass"}]}
```
<!-- /guide --><!-- guide says: (The starter is written so: read its `axes`, `spools`, `links`, `cycle` and the part `gears`.) -->

<!-- guide: - -->(These `shapes` go into a part. The bush is the bearing: it sits in the closed front of the case, here a disc at s = 0 that is drawn whole (`"whole": true`, so that the cut does not take away what holds the bush), opens it for the spindle and holds it. Without one the build says that the spindle runs through the wall.)<!-- /guide -->

- The distance between the shafts is module x (sum of the teeth) / 2, for example 0.08 x 38 / 2 = 1.52: the `r` of the second axis. The build gives the right number when it is off.
- The `rotor` needs its `axis` too, though that is the main one; rows of `blades` may turn with that spool, and only with that one. The second spool has no speed: the gears give it.
- **What turns names its `spool` and nothing else**; its r, s and phi are then measured from that spool's shaft (a chuck and a bit at r = 0 stand on the slow shaft). **What stands still round the second shaft** (the bush) names the axis with `about`. A shape with both is refused.
- What drives what in `cycle`: `crank` is the motor's spool, though it is no crank; `"kind": "turn"`.
- A machine lies down with `axes` only when every one is `"toward": "along"` and every link is `gears`. With a crank, a cam, a chain or a hidden belt it has to stand.
- Labels of turning parts far from the axis (jaws, a chuck) may find no line that stays clear all the way round: make them small labels under `names`.

## A handle cut open

A hair dryer, a heat gun or a leaf blower is held by a grip below its round case. Beside a case that is cut open a solid grip looks like a block. Cut it too: its near half goes, and the switch and the wires lie in the hollow. These pieces hang below a case of radius 3.4, between s = 4 and s = 9:

```json
{"cut": {"layers": {"grip": [48, 90]}},
 "handle": [
  {"type": "plate", "name": "grip", "phi": 90, "outline": [[4, 3.1], [4.4, 7], [4, 11.6], [7.6, 11.6], [8.2, 7], [9.2, 3.1]], "thickness": 2.6, "bevel": 0.4, "clip": "grip", "material": "plastic-red"},
  {"type": "plate", "name": "hollow", "phi": 90, "outline": [[4.5, 3.3], [4.85, 7], [4.5, 11.2], [7.2, 11.2], [7.75, 7], [8.6, 3.3]], "thickness": 0.2, "material": "plastic-dark"},
  {"type": "plate", "name": "switch", "phi": 90, "outline": [[6.1, 5.2], [7.9, 5.2], [7.7, 7.6], [6.1, 7.6]], "thickness": 1.2, "material": "plastic-white"},
  {"type": "tube", "name": "wire-up", "path": [[5.3, 6.4, 86], [4.4, 5.6, 85.5], [3.3, 5.4, 84]], "radius": 0.14, "material": "copper"},
  {"type": "tube", "name": "wire-down", "path": [[7.4, 6.6, 87.5], [9.4, 5.8, 88], [11.3, 5.8, 89]], "radius": 0.14, "material": "copper"},
  {"type": "tube", "name": "cord", "path": [[11.2, 5.8, 90], [12.6, 5.6, 90], [13.3, 4.6, 90], [13.4, 3, 90]], "radius": 0.34, "material": "rubber"}],
 "button": [
  {"type": "plate", "name": "slide", "phi": 90, "outline": [[7.6, 5.4], [8.55, 5.4], [8.5, 7], [7.6, 7]], "thickness": 1.2, "bevel": 0.2, "material": "plastic-black"}],
 "lens": {"caption": "The switch in the handle", "eye": [18, 11, 14], "at": [6.8, 6.4, 90], "fov": 22, "spot": [6.6, 7, 90], "show": [{"use": "slide"}, {"use": "switch"}, {"use": "wire-up"}, {"use": "wire-down"}, {"use": "hollow"}, {"use": "grip", "clip": true}]}}
```

- Add the layer `grip` to the ones you have. `handle` and `button` are the `shapes` of two parts, both with `"detail": "off"`; give `button` the name "Switch" and `"move": {"by": "drive", "shift": [-0.5, 0]}`, and take away what the handle was.
- For another case: `r` (the second number of an outline, the first of a path) begins 0.3 inside the case's radius; move every `s` by the same amount. Lean the grip by moving its lower points along s. `hollow` is the outline of `grip`, 0.4 smaller all round.
- `lens` is the whole close-up of the step in which it is switched on; move its `s` values too. Small labels: `button`, and `cord` ("Power cord").

## Two beaters side by side

A hand mixer: two beaters on shafts of their own turn opposite ways, driven through one closed gear case. In a real one a worm on the motor's shaft turns two gear wheels; a worm cannot be drawn, so the case stays closed, it joins the motor to both shafts, and its label says what is hidden: "Gear case. Hidden gears turn the two beaters opposite ways." Begin from the starter `jar` and put these in:

```json
{"walls": {"bowlIn": [[0.6, 2.6], [1, 3.3], [2.2, 4], [4.6, 4.45]]},
 "cut": {"layers": {"case": [-85, 35], "bowl": [-80, 30]}},
 "axes": {"left": {"at": [1.15, 0, -90], "toward": "along"}, "right": {"at": [1.15, 0, 90], "toward": "along"}},
 "spools": {"left": {"speed": "spin", "max": 1.6, "dir": 1, "axis": "left"}, "right": {"axis": "right"}},
 "links": {"pair": {"type": "gears", "from": "left", "to": "right", "teeth": [20, 20], "module": 0.115, "behind": "gears"}},
 "cycle": {"crank": "left", "kind": "turn"},
 "body": [
  {"type": "revolve", "name": "deck", "profile": [[0, 10.85], [2.95, 10.85], [2.95, 11.1], [0, 11.1]], "layer": "case", "material": "casing"},
  {"type": "loft", "name": "shell", "sections": [{"s": 9.1, "w": 2.9, "h": 3.6, "round": 0.8}, {"s": 10.4, "w": 3, "h": 4.7, "round": 0.7}, {"s": 12.7, "w": 2.6, "h": 4.6, "round": 0.8}, {"s": 13.7, "w": 1.6, "h": 3.6, "round": 1}, {"s": 14.1, "w": 0.35, "h": 0.9, "round": 1}], "thickness": 0.25, "layer": "case", "outer": true, "material": "plastic-red"},
  {"type": "handle", "name": "grip", "path": [[4.3, 12.6, -90], [3.6, 15, -90], [2, 15.9, -90], [2, 15.9, 90], [3.6, 15, 90], [4.3, 12.6, 90]], "width": 1.1, "depth": 0.8, "material": "plastic-red"},
  {"type": "tube", "name": "cord", "path": [[4.4, 11.6, -90], [5.8, 11.8, -90], [6.6, 13, -90], [6.6, 14.6, -90]], "radius": 0.28, "material": "rubber"},
  {"type": "knob", "name": "dial", "at": [0, 14.3, 0], "radius": 0.85, "length": 0.7, "axis": "axial", "notches": 12, "material": "plastic-white"}],
 "motor": [
  {"type": "cylinder", "name": "core", "at": [0, 12.05, 90], "axis": "radial", "radius": 1.2, "length": 1.7, "sides": 36, "material": "metal-brushed"},
  {"type": "cylinder", "name": "windings", "at": [0, 12.05, 90], "axis": "radial", "radius": 0.95, "length": 2.7, "sides": 10, "material": "copper"},
  {"type": "cylinder", "name": "contacts", "at": [1.65, 12.05, 90], "axis": "radial", "radius": 0.5, "length": 0.7, "sides": 24, "material": "fitting-brass"},
  {"type": "cylinder", "name": "cooling-fan", "at": [1.7, 12.05, -90], "axis": "radial", "radius": 1.05, "length": 0.25, "sides": 12, "material": "plastic-white"},
  {"type": "cylinder", "name": "motor-shaft", "at": [0, 12.05, 90], "axis": "radial", "radius": 0.2, "length": 4.6, "material": "polished"}],
 "gears": [
  {"type": "box", "name": "gear-case", "at": [0, 10.1, 0], "size": [5.2, 1.7, 2.6], "material": "casing"}],
 "beaters": [
  {"type": "lathe", "name": "left-shaft", "profile": [[0.18, 5.1], [0.18, 8.75], [0.48, 8.85], [0.48, 9.25], [0.18, 9.25], [0.18, 9.3]], "spool": "left", "material": "polished"},
  {"type": "plate", "name": "left-loop-1", "phi": 0, "outline": [[1, 0], [1.6, 0.75], [3.2, 1], [4.8, 0.6], [5.4, 0.15], [5.4, -0.15], [4.8, -0.6], [3.2, -1], [1.6, -0.75]], "holes": [[[1.3, 0], [1.75, 0.55], [3.2, 0.76], [4.7, 0.42], [5.1, 0], [4.7, -0.42], [3.2, -0.76], [1.75, -0.55]]], "thickness": 0.1, "spool": "left", "material": "polished"},
  {"type": "plate", "name": "left-loop-2", "phi": 90, "outline": [[1, 0], [1.6, 0.75], [3.2, 1], [4.8, 0.6], [5.4, 0.15], [5.4, -0.15], [4.8, -0.6], [3.2, -1], [1.6, -0.75]], "holes": [[[1.3, 0], [1.75, 0.55], [3.2, 0.76], [4.7, 0.42], [5.1, 0], [4.7, -0.42], [3.2, -0.76], [1.75, -0.55]]], "thickness": 0.1, "spool": "left", "material": "polished"},
  {"type": "lathe", "name": "right-shaft", "profile": [[0.18, 5.1], [0.18, 8.75], [0.48, 8.85], [0.48, 9.25], [0.18, 9.25], [0.18, 9.3]], "spool": "right", "material": "polished"},
  {"type": "plate", "name": "right-loop-1", "phi": 0, "outline": [[1, 0], [1.6, 0.75], [3.2, 1], [4.8, 0.6], [5.4, 0.15], [5.4, -0.15], [4.8, -0.6], [3.2, -1], [1.6, -0.75]], "holes": [[[1.3, 0], [1.75, 0.55], [3.2, 0.76], [4.7, 0.42], [5.1, 0], [4.7, -0.42], [3.2, -0.76], [1.75, -0.55]]], "thickness": 0.1, "spool": "right", "material": "polished"},
  {"type": "plate", "name": "right-loop-2", "phi": 90, "outline": [[1, 0], [1.6, 0.75], [3.2, 1], [4.8, 0.6], [5.4, 0.15], [5.4, -0.15], [4.8, -0.6], [3.2, -1], [1.6, -0.75]], "holes": [[[1.3, 0], [1.75, 0.55], [3.2, 0.76], [4.7, 0.42], [5.1, 0], [4.7, -0.42], [3.2, -0.76], [1.75, -0.55]]], "thickness": 0.1, "spool": "right", "material": "polished"}],
 "bowl": [
  {"type": "revolve", "name": "glass", "profile": [[0, 0], [2.6, 0, 1], [3.7, 0.7, 1], [4.45, 2.2, 1], [4.9, 4.8], [4.65, 4.8], [4.2, 2.3, 1], [3.5, 1.1, 1], [2.6, 0.6, 1], [0, 0.6]], "layer": "bowl", "material": "glass", "loose": "a mixing bowl, which stands under the mixer"}],
 "cream": [
  {"type": "contents", "name": "fill", "wall": "bowlIn", "from": 0.6, "level": 3, "liquid": "milk", "motion": ["vortex", "circulate"], "by": "speed", "layer": "bowl"}]}
```

- **What goes, what comes.** Of the starter `jar` keep `format`, `orientation`, `motion` and the frame of the texts. `walls`, `cut`, `spools` from here replace its own; `axes`, `links` and `cycle` are new keys beside them. All of its parts (`base`, `motor`, `jar`, `lid`, `blades`, `liquid`) go, with every label, name and `zone` that names one.
- Six parts come instead, with these ids, and the lists above as their `shapes`: `body` ("Body"), `motor` ("Motor"), `gears` ("Gear case"), `beaters` ("Beaters"), `bowl` ("Bowl"), `cream` ("Cream").
- `labels`: `motor`, `gears`, `beaters`, `bowl`, `cream`. `names`: `{"part": "body", "shape": "grip", "name": "Handle"}`, the same with `cord` ("Power cord"). The knob `dial` is the page's own control, `motion.drive`: call both "Speed" (the name goes over the lever), and give the knob no small label.
- The steps' `zone`s: `["motor", "gears"]` with `"look": ["motor", "gears"]` in its `lens`, so that the close-up shows them joined; `["gears", "beaters"]`; `["beaters"]`; `["beaters", "cream"]`.
- The link `pair` gives the second beater its turn, the other way round; its wheels are not drawn, and `behind` names the case that hides them. The distance between the shafts is module x (sum of the teeth) / 2: here 2.3, twice the `r` of each axis. The motor sits on the shelf `deck`, the gear case hangs from it, and both shafts end inside the case.

## Pictures

The pictures of the side boxes and the fact card are pen and wash, as in the reference books: a firm dark line, a thin colour that leaves the paper white where light falls, and **the thing itself, not the place**: no room, sky or landscape behind it. Each box and each fact describes its own, `bookPicture`:

```json
{"height": 128, "turn": 40, "tilt": 10, "items": [
 {"prop": "reverserEngine", "at": [0, 0]},
 {"prop": "flowArrow", "color": "blue", "width": 0.56, "points": [[0.28, 2.52, 0.35], [0.42, 3, 0.4], [1.1, 3.22, 0.45], [2.35, 3.1, 0.5]]}],
 "notes": [{"text": "Fan air", "at": [174, 98], "to": [1.35, -0.28, 0.45]}]}
```

You write which props stand where, in metres; the page draws them in perspective from slightly above, as large as the picture allows.<!-- guide: - --> `reference/library.md` lists every prop.<!-- /guide -->

- <!-- guide: - -->Every box and every fact has one, and it shows the thing the words are about. One thing, or a tight group that touches or nearly touches, as large as the frame allows. No `set`, `place` or `sky`.<!-- /guide -->
- `at` is `[x, z]` or `[x, height, z]`: x to the right, z toward the reader. Turn things a little (`turn`), so that two sides show.
- `flowArrow` is the books' fat shaded arrow. One colour, one meaning: `blue` for air and cold water, `orange` for hot gas, `red` for a push, a pull or a turn, `yellow` for the way a whole thing travels, `green` for a third stream (waste gas).
- `notes` are a few words in the white of the picture, each with a hairline that the page routes like its own lines. Name what the words under the picture talk about. The build knows only that the words fit into the picture; whether they lie over the drawing shows in the page itself, opened with `#check`. When you cannot open it, write one at most, in a corner that the things leave free (top left and bottom right are the safest), or none.
- <!-- guide: - -->A row to compare (kinds side by side, or one thing in two or three states) stands level: all seen from the same side, all at one distance. With `turn` t, a thing d metres along the row stands at `[d cos t, height, -d sin t]`; choose the heights so that their middles line up, and write `"ground": "none"`.<!-- /guide -->
- <!-- guide: - -->One picture, one thing: a picture that is on the page already is refused, and a picture of a thing the words do not speak of is warned about. The same thing in another state (cut open, blocked, bent) is another picture.<!-- /guide -->
- Things stand on a soft shadow; `"ground": "none"` for things in the air or hung up as a diagram, `patch` for a patch of grass, earth or water under them.
- <!-- guide: - -->Leave people out where the picture works without them; hands doing the thing (`sleeveHands`, `handsDown`) say more. A person has joints: choose a `pose`, and send a hand to a point with `right` or `left` (metres from the person's own feet).<!-- /guide -->
- <!-- guide: - -->A prop that hangs in the air is refused, and one that would be a few pixels large is warned about.<!-- /guide -->
- <!-- guide: - -->What the library lacks is put together with `{"prop": "made", "solids": [...]}` from boxes, cylinders, turned shapes, rods and plates. If that does not give a recognisable thing, choose another fact.<!-- /guide -->
- <!-- guide: - -->Flat pieces (`{"piece": ...}`) are only for a step's own `thumb`.<!-- /guide -->

### Strips and rows

<!-- guide: - -->The commonest small picture in the reference books is not one picture but a few in a line. A **strip** is one thing drawn two to four times in changing states: cold, hot, snapped. A **row** is two to four kinds side by side. Either is the page's second box (`boxes[1]`), and only that one: it needs width, so it takes a wide place at the foot of the page, right of the steps, and the steps, their caption and the play controls move into the space on its left. The rest of the page keeps its places. A page still has two boxes.<!-- /guide --><!-- guide says: A **strip** is one thing drawn two to four times in changing states: cold, hot, snapped. A **row** is two to four kinds side by side. Either can be the page's second box (`boxes[1]`), and only that one: it takes the wide place at the foot of the page. -->

A strip describes the thing once, as it is in the first frame, and then only what differs:

```json
{"title": "Why the disc clicks", "kind": "strip", "numbered": true,
 "bookPicture": {"height": 98, "turn": -10, "tilt": 11, "ground": "none", "items": [
  {"id": "disc", "prop": "snapDisc", "bend": -1}, {"id": "contacts", "prop": "contacts", "at": [0, 0.0133, 0]}]},
 "frames": [
  {"caption": "**Cold:** two metals joined in one dome."},
  {"caption": "**Hotter:** one metal grows more, straining it.", "change": {"disc": {"bend": -0.72, "hot": 0.75}}, "step": 5},
  {"caption": "**Snap!** It flips, like an umbrella in the wind.", "change": {"disc": {"bend": 1, "hot": 1}, "contacts": {"open": 1}},
   "add": [{"prop": "flowArrow", "color": "red", "width": 0.006, "points": [[-0.0075, 0.0105, 0.006], [-0.0075, 0.0185, 0.006]]}], "step": 6}],
 "sources": [{"name": "...", "url": "https://...", "quote": "..."}]}
```

- All frames share one view and one framing, so that only what changes moves: `turn`, `tilt`, `height` and the rest of the view stand in `bookPicture`, never in a frame.
- `change` sets keys of a prop that has an `id` (a part bent, opened, filled, moved, turned, coloured); `add` and `remove` bring things in and take them away. Two neighbouring frames that draw the same picture are refused, and so is a prop that turns into another one: that is a row.
- Props made for changing are <!-- guide: - -->in `reference/library.md`, <!-- /guide -->Things with states. `{"prop": "machine"}` is the page's own machine, cut open as on the opening page: white, with only the parts named in `paint` in colour. `fill` stands a liquid in it, `arrows` go where flows and labels go (points `[r, s, phi]`), `move` puts its moving parts either way, `hide` leaves parts out.
- <!-- guide: - -->A frame with `step` or `drive` can be clicked: the big drawing goes to that step, or the control to that setting (0 switches it off), and the frame stays marked for as long as the machine is in that state. The word in bold is underlined as a sign of it. Other frames are plain pictures. Nothing plays by itself.<!-- /guide --><!-- guide says: A frame with `step` or `drive` can be clicked: the big drawing goes to that step, or the control to that setting. -->
- `numbered` puts 1, 2, 3 before the captions. Use it when the order is the point.

A row gives each kind its own frame, and the shared view alone in `bookPicture`:

```json
{"title": "Kinds of jet engine", "kind": "row", "bookPicture": {"height": 82, "turn": 24, "tilt": 12, "ground": "none"},
 "frames": [{"caption": "**Turbofan:** most air goes round the core.", "items": [{"prop": "turbofan"}]},
            {"caption": "**Turboprop:** its turbine turns a propeller.", "items": [{"prop": "turboprop", "at": [0, -0.3, 0]}]}], "sources": [{...}]}
```

- One scale and one ground line for all, so that sizes compare as they are. When one thing would be tiny beside another the build says so: choose things of like size, or write `"toScale": false`; each then fills its frame, and the page prints "not to scale".
- A frame's caption has up to 12 words on up to three lines, and must say something the frames before it have not said. Two lines leave room for a picture about 98 px high, three lines for 84.
- <!-- guide: - -->A box of kind `kinds` (one picture, up to three captions under it) still works in either box.<!-- /guide -->

### The older scenes

Do not write new ones. A box or a fact of an old file may carry a small lit scene (props in a `set`, with a sky) as `picture`: its things are drawn in pen and wash with the setting left out, and the build warns. `"sidePictures": "scene"` or `?side=scene` after the page's address shows it as it was.

## Field reference

<!-- fields:begin (written by scripts/spec_tables.py) -->

### The file

| key | type and range | default | meaning |
|---|---|---|---|
| `format` | "illustrate/1" | required | the format version |
| `starter` | kind | none | written by scripts/start.py: the starter this file began as. A finished page may keep neither its texts and pictures nor most of its shapes |
| `space` | "xyz" | none | every place in the file is [x, y, z]: right, up, toward the reader. For solids placed freely, see Solids in space |
| `seen` | "left", "right", "front", "above", degrees -85..85, or [degrees, how high 0..50] | "left" | with `space`: where the reader stands. Choose the side on which a cut corner lies open; front looks nearly straight at it; 50 is that far round to the right, below 0 to the left |
| `lean` | degrees -45..45 | 0 | with `space`: draws a long thin thing slanting, its right end up (below 0: down), so that it fills the stage. Places stay as they are written; cut it with `front` only |
| `orientation` | "horizontal" or "upright" | "horizontal" | upright: the axis stands up and s is the height from the base (a blender, a kettle); horizontal: the axis lies left to right |
| `hangs` | true | none | an upright machine that hangs from above (a ceiling fan): seen from below, no shadow under it |
| `floats` | true | none | an upright thing that rests on nothing (an organ of the body): no shadow under it |
| `face` | "start", "end" or "side" | the end of its open blades, else side | the end of a lying machine that a person looks at (a fan's blades, a dryer's mouth): start is s = 0, at the left. The page then opens with a three-quarter view of that end |
| `detail` | "auto" or "off" | "auto" | automatic detailing (seams, bolts, vents, grips, clamps); off keeps only what you wrote |
| `sidePictures` | "book" or "scene" | "book" | how the pictures in the boxes and on the fact card are drawn: pen and wash on bare paper, or the older little lit settings. ?side=scene or ?side=book after the page's address overrides it |
| `outsideStep` | "faded" or "white" | "faded" | how a step draws the parts it is not about: in paler colours, or as white paper with ink lines. See What a step is not about |
| `systems` | list of 2 to 4 | none | groups of parts that do one job, each in one calm colour, every other part plain metal, with a small legend. See One colour for one system |
| `meta` | object | required | title and text |
| `view` | object | solved by the build | leave out; the build frames the drawing |
| `walls` | object of tables | none | named radius tables {name: [[s, r], ...]}, s rising |
| `cut` | object | none | cut layers |
| `materials` | object | none | named materials (a role plus decorations) |
| `spools` | object | none | turning groups |
| `axes` | object of 1 to 12 | none | further axes beside the main one, for a machine with a crank (see Machines with more than one axis) |
| `links` | object | none | how one thing moves another: slider, follower, gears, chain, timing |
| `cycle` | object | required with links | the crank everything is timed by |
| `motion` | object | none | the control and the quantities |
| `likeness` | object | required for an organ | what the real thing is known by: parts that must be seen on the opening page, and proportions the build measures. See Likeness |
| `parts` | list of 1 to 16 (32 with `space`) | required | the machine's parts |
| `flows` | list | none | streaks of air, gas, liquid or current |
| `labels` | list of 1 to 7 | required | labels with leaders: one for every part that does something in a step. Labels and names together: at least 6 (one or two fewer for a machine of two or three parts) |
| `names` | list of up to 8 | none | small labels: bare names for further parts, most wanted first; placed in free room only, the last left out first |
| `steps` | list of 4 to 6 | required | the story, one step each |
| `lens` | object | step 1 for both | the magnifier on the opening page and while off |
| `boxes` | list of 2 | required | the two side boxes, each a neighbouring topic; may be left out only with "facts": "offline", and the page is then incomplete |
| `facts` | list of 1 to 3, or "offline" | required | the card under the first box: fun facts, or useful ones; "offline" only when there is truly no web access |
| `simplified` | list of 1 to 3 texts, each one sentence of up to 14 words | none, and the build says so | what the drawing leaves out, enlarges or only estimates; the page shows it at the top of its Sources, under "What this drawing simplifies" |
| `credits` | list of 1 to 8 | none | whose work something was taken from and under which licence; the page lists them at the end of its Sources |

```json
{"format": "illustrate/1", "meta": {...}, "parts": [...], "motion": {...}, "labels": [...], "steps": [...]}
```

### meta

| key | type and range | default | meaning |
|---|---|---|---|
| `title` | text, up to 6 words | required | set large on one line; a long title takes label slots away |
| `intro` | text, up to 35 words and four lines | required | what the thing is, then the one idea of how it works. Four lines are 26 to 32 words: write about 28 |
| `drawingLabel` | text, up to 40 words | required | one sentence describing the drawing for screen readers |
| `opening` | text, up to 14 words | "Press play to see how it works, one step at a time." | the caption before any step |
| `offCaption` | text, up to 16 words | a plain default | the caption while the machine is off; only with a control (`motion.drive`) |
| `language` | code like en or de | "en" | the language of the page: see The page's language |
| `words` | object of texts | the shipped ones, else English | the page's own words (buttons, headings, hints) in a language that has none here: a NOTE of the build lists the ones to write |
| `english` | text | none | the plain English name of what is drawn, "kettle": required on a page in another language, refused on an English one; not shown |

```json
{"title": "Hair dryer", "intro": "A hair dryer is a small fan with a hot wire in front of it. ...", "drawingLabel": "Cutaway drawing of ..."}
```

### view (advanced)

| key | type and range | default | meaning |
|---|---|---|---|
| `center` | number | middle of the machine | s the view centres on |
| `distance` | number, 1 or more | solved | larger draws smaller |
| `offset` | [x, y], each -200..200 | [0, 0] | page px to move the drawing |

```json
{"distance": 130}
```

### cut

| key | type and range | default | meaning |
|---|---|---|---|
| `layers` | object {name: [from, to]} | required | wedges cut toward the reader, degrees, from <= to; inner layers narrower |
| `boxes` | object {name: a box} | none | with "space": boxes of space taken away from the solids that name them, in place of layers |

```json
{"layers": {"shell": [-130, 40], "core": [-100, 10]}}
```

### cut.boxes.NAME

| key | type and range | default | meaning |
|---|---|---|---|
| `front` | number | none | all that lies nearer to the reader than this z is taken away: a flat section |
| `from` | [x, y, z] | none | or a box, from this corner |
| `to` | [x, y, z] | none | to this one, each number larger |

```json
{"case": {"front": 0}, "window": {"from": [-4, 0, 0], "to": [2, 5, 6]}}
```

### systems[]

| key | type and range | default | meaning |
|---|---|---|---|
| `name` | 1 to 3 words | required | what this group of parts does, as the legend says it |
| `parts` | list of part ids | required | the parts that do it; a part belongs to one system at most |
| `color` | "blue", "red", "yellow" or "green" | picked by the build | a colour word, not a mixed colour; one system each |

```json
{"name": "Turns the wheel", "parts": ["piston", "rod", "crank"], "color": "red"}
```

### materials.NAME

| key | type and range | default | meaning |
|---|---|---|---|
| `role` | role name (see Roles) | required | the look |
| `seams` | list of up to 4 s | none | panel lines round the part |
| `ribs` | [from s, to s, spacing, strength 0..1] | none | a ribbed band |
| `rivets` | [s1, s2, count round, strength 0..1] | none | two rows of rivets |
| `becomes` | role name | none | what it turns into as `by` rises from 0 to 1: colour and finish go from one role to the other |
| `by` | quantity name | required with becomes | what changes it: time in the heat, charge. Not the control |

```json
{"bodyPaint": {"role": "plastic-red", "seams": [8.4]}}
```

### spools.NAME

| key | type and range | default | meaning |
|---|---|---|---|
| `speed` | quantity name | required | how fast it turns (0..1 of max) |
| `max` | number 0.01..5 | required | turns per second at speed 1 |
| `dir` | 1 or -1 | required | turning direction |
| `axis` | axis name | the main axis | it turns on this axis; a spool that a gears, chain or timing link drives has only this key |

```json
{"fan": {"speed": "spin", "max": 1.2, "dir": -1}}
```

### spools.NAME that a gears, chain or timing link drives

| key | type and range | default | meaning |
|---|---|---|---|
| `axis` | axis name | required | its shaft; how fast and which way it turns follows from the link |

```json
{"cam-in": {"axis": "cam-in"}}
```

### axes.NAME

| key | type and range | default | meaning |
|---|---|---|---|
| `at` | [r, s, phi], plain numbers | required | a point on the axis: where its own s is 0 |
| `toward` | degrees, or "along" | required | the way it points: across the machine, out at that angle round it (180: straight away from the reader), or up along the main axis (a valve's line) |

```json
{"crank": {"at": [0, 5.6, 0], "toward": 180}, "inlet-line": {"at": [1.55, 0, -90], "toward": "along"}}
```

### links.NAME slider (crank, rod and piston)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "slider" | required |  |
| `crank` | spool name | required | the crank; its axis crosses the main axis at a right angle, below the cylinder |
| `throw` | number | required | from the crank's axis to the crankpin; the piston travels twice this |
| `rod` | number | required | from the crankpin to the piston's pin: at least twice the throw, three to four times is usual |
| `bore` | shape name | required | the turned shape on the main axis that is the cylinder |

```json
{"type": "slider", "crank": "crank", "throw": 2.1, "rod": 7.4, "bore": "cylinderWall"}
```

### links.NAME follower (a cam or an eccentric, and its valve)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "follower" | required |  |
| `cam` | spool name | required | the camshaft; it turns once in a cycle |
| `axis` | axis name | required | the line the valve slides along, "toward": "along", right under the cam |
| `opens` | crank degrees | required for a cam | may be below 0: -12 is 12 before the cycle starts |
| `closes` | crank degrees | required for a cam | may run past the end of the cycle |
| `lift` | number | required | how far it opens; of an eccentric, the whole way from lowest to highest |
| `base` | number | required | radius of the cam's round back, or of the eccentric's disc |
| `roller` | number | required for a cam | radius of the roller the cam runs on; smaller than the base |
| `job` | "intake" or "exhaust" | none | its timing is then checked |
| `pushes` | "down" or "up" | down for a cam above the crank | which way the cam pushes the valve |
| `rod` | number | none | makes it an eccentric, without opens, closes and roller: from the disc's middle to the valve's pin |
| `highest` | crank degrees | required with rod | when it stands furthest from the shaft |
| `slide` | object | none | what a slide valve covers and opens (needs rod): see links.NAME.slide |

```json
{"type": "follower", "cam": "cam-in", "axis": "inlet-line", "job": "intake", "opens": -12, "closes": 222, "lift": 0.6, "base": 0.78, "roller": 0.36}
```

### links.NAME.slide (a slide valve that feeds both sides of a piston)

| key | type and range | default | meaning |
|---|---|---|---|
| `body` | [low, high] | required | where the valve's body begins and ends, along the machine, with the valve in the middle of its travel; fresh steam stands round it |
| `hollow` | [low, high] | required | the hollow in its face, always open to the exhaust |
| `above` | [low, high] | required | the mouth of the passage to the room above the piston |
| `below` | [low, high] | required | and of the one to the room below |

```json
{"body": [14.8, 18.2], "hollow": [15.4, 17.6], "above": [17.6, 18.0], "below": [15.0, 15.4]}
```

### links.NAME gears (two plain gears that mesh)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "gears" | required |  |
| `from` | spool name | required | the driving gear's shaft |
| `to` | spool name | required | the driven gear's; it turns the other way |
| `teeth` | [8..160, 8..160] | required | their numbers of teeth set the speeds |
| `module` | number | required | the size of a tooth: distance between the shafts = module x (sum of the teeth) / 2 |
| `behind` | part id | none | a closed gear case that hides both wheels: then draw neither, let the case reach both shafts, and give it a label |

```json
{"type": "gears", "from": "cam-in", "to": "cam-out", "teeth": [22, 22], "module": 0.14091}
```

### links.NAME chain (a chain or a toothed belt round two or more wheels)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "chain" | required |  |
| `from` | spool name | required | the driving wheel's shaft |
| `to` | list of 1 to 5 spool names | required | the shafts it turns, all the same way round; it lies round the outside of all its wheels |
| `teeth` | [8..160, ...] | required | of the driving wheel, then of each wheel in `to`: twice the teeth, half the speed |
| `module` | number | required | the size of a tooth: a wheel's radius = module x teeth / 2 |

```json
{"type": "chain", "from": "crank", "to": ["cam-in", "cam-out"], "teeth": [10, 20, 20], "module": 0.132}
```

### links.NAME timing (a drive hidden behind a cover)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "timing" | required |  |
| `from` | spool name | required |  |
| `to` | spool name | required |  |
| `ratio` | 0.05..20 | required | turns of `to` for one turn of `from`; 0.5 for a four-stroke camshaft |
| `dir` | 1 or -1 | 1 | the way it turns |
| `behind` | part id | required | the drawn case the belt or chain runs in: it reaches both shafts and has a label or a small name. Where the cut can show the drive, write a chain link instead |

```json
{"type": "timing", "from": "crank", "to": "cam-in", "ratio": 0.5, "behind": "timing-case"}
```

### cycle

| key | type and range | default | meaning |
|---|---|---|---|
| `crank` | spool name | required | 0 degrees is the piston at the top, at the start of the cycle |
| `kind` | "four-stroke" or "turn" | required | four-stroke: everything repeats after 720 degrees; turn: after 360 |
| `spark` | crank degrees | none | when the plug fires: 315 to 372 for a four-stroke; a diesel has none |
| `start` | crank degrees | 0 | where the crank stands when the page opens, and in pictures |

```json
{"crank": "crank", "kind": "four-stroke", "spark": 345, "start": 75}
```

### motion

| key | type and range | default | meaning |
|---|---|---|---|
| `drive` | object | none | the one control |
| `quantities` | object, in order | required with drive | read from drive or earlier ones (`always` is 1 all the time) |
| `running` | quantity name | required with drive | the machine runs while this is above 0 (red marks fade with it) |
| `glow` | object | none | what glows hot and where |
| `gauges` | list of up to 2 | none | levels showing a quantity as percent; one that the control alone sets gets a handle |
| `hand` | object | none | lets the reader turn one rotor by hand while off |
| `events` | list of up to 8 | none | when a quantity passes a value, set the drive or a state (a kettle switches itself off) |
| `play` | {seconds: 1..30} | none | with `space`: a clock called play that goes round from 0 to 1; the `when` of a move and the `play` of a step follow it |
| `position` | object | none | with `space`: a slider that sets where the thing stands |

```json
{"drive": {...}, "quantities": {...}, "running": "flow"}
```

### motion.events[]

| key | type and range | default | meaning |
|---|---|---|---|
| `when` | quantity name or drive | required | the quantity to watch |
| `above` | number | above or below | fires when it rises to this value |
| `below` | number | above or below | fires when it falls to this value |
| `set` | {"drive": 0..1, <state or latch>: number} | required | what changes: the control (it moves as if pressed, the step stays) or stored states; a latch set to 0 starts afresh (new bread) |

```json
{"when": "steam", "above": 0.85, "set": {"drive": 0, "snapped": 1}}
```

### quantity: state

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "state" | required | a stored value; only events (and a step's hold) change it |
| `start` | number | 0 | its value when the page opens |

```json
{"type": "state", "start": 0}
```

### quantity: clock

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "clock" | required | goes round from 0 to 1, again and again: a beat, a breath. Tables of it give each thing its own moment in the round |
| `seconds` | 0.2..30, or [at 0, at 1] | required | for one round; two numbers with `by` |
| `by` | quantity name | none | goes from the first number to the second with it |
| `start` | 0..1 | 0 | where it stands when the page opens, and on a still page |

```json
{"type": "clock", "seconds": [2.4, 0.8], "by": "effort"}
```

### motion.drive

| key | type and range | default | meaning |
|---|---|---|---|
| `name` | text, up to 3 words | required | the control's name |
| `idle` | number 0.02..0.6 | required | the control's idle setting |
| `start` | number 0.05..1, above `idle` | required | where the control starts |
| `off` | number | idle / 2 | below this the machine is off |
| `labels` | [off, idle, full], single words up to 8 letters (a switch: [off, on]) | Off, Idle, Full | marks beside the control |
| `kind` | "lever" or "switch" | "lever" | a switch has two positions: off (0) and on (start); a click flips it |

```json
{"name": "Switch", "idle": 0.5, "start": 0.6, "labels": ["Off", "Low", "High"]}
```

### quantity: table

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "table" | required |  |
| `of` | quantity name | required | the input |
| `points` | [[input, value], ...], input rising | required | a curve through the points |

```json
{"type": "table", "of": "drive", "points": [[0, 0], [0.25, 1], [1, 1]]}
```

### quantity: lag

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "lag" | required |  |
| `target` | quantity name | required | what it follows |
| `up` | seconds 0.01..30 | required | time to rise |
| `down` | seconds 0.01..30 | required | time to fall |
| `off` | seconds 0.01..30 | down | time to fall when switched off |
| `coast` | seconds 0.01..30 | off | time to run down while off |
| `snap` | number | 0.002 | below this it is 0 |

```json
{"type": "lag", "target": "target", "up": 0.5, "down": 0.6}
```

### quantity: sum

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "sum" | required |  |
| `terms` | [[quantity, weight], ...] | required | weighted sum |

```json
{"type": "sum", "terms": [["a", 0.4], ["b", 0.6]]}
```

### quantity: pow

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "pow" | required |  |
| `of` | quantity name | required |  |
| `exp` | number | required | power |
| `scale` | number | 1 | times |

```json
{"type": "pow", "of": "speed", "exp": 2}
```

### quantity: abs and pos

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "abs" or "pos" | required | abs: size without sign; pos: 0 when negative |
| `of` | quantity name | required |  |
| `scale` | number | 1 | times |

```json
{"type": "pos", "of": "spin"}
```

### quantity: mul

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "mul" | required |  |
| `of` | list of quantity names | required | their product |

```json
{"type": "mul", "of": ["a", "b"]}
```

### quantity: cycle

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "cycle" | required |  |
| `points` | [[crank degrees, value], ...], rising, 0 to the end of the cycle | required | a value that follows the crank; the end joins the beginning |

```json
{"type": "cycle", "points": [[0, 0], [20, 1], [165, 1], [200, 0], [720, 0]]}
```

### quantity: port (what a slide valve lets through)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "port" | required |  |
| `valve` | follower link with slide | required | the valve it follows |
| `side` | "above" or "below" | required | which side of the piston |
| `shows` | "in", "out" or "push" | required | in: how far the port is open to fresh steam; out: to the exhaust; push: how much harder this side pushes than the other |

```json
{"type": "port", "valve": "valve", "side": "below", "shows": "in"}
```

### motion.glow

| key | type and range | default | meaning |
|---|---|---|---|
| `by` | quantity name | required | how hot (0..1) |
| `s` | [rise from, full at, full until, gone at], rising | required, but left out with `space` | where along the axis hot metal glows; with `space` leave s and r out: `hot-wire` glows wherever it is |
| `r` | [a, b] | required, but left out with `space` | radius where the glow is none (a) and full (b); either order |

```json
{"by": "heat", "s": [7, 8, 16, 17], "r": [1.0, 2.2]}
```

### motion.gauges[]

| key | type and range | default | meaning |
|---|---|---|---|
| `name` | text, up to 3 words | required |  |
| `of` | quantity name | required | shown as percent of 1; with `space` also a part: its swing in degrees |
| `words` | list of texts, one for each stop | none | with a `position`, in place of `of`: the word of the nearest stop |
| `from` | number | 0 | of a part: what the gauge reads where the part is at rest |
| `to` | number | the swing in degrees | of a part: what it reads where the part has moved all the way; required for one that slides |
| `unit` | text | "°" | of a part: what stands after the number, short (" mm"); required for one that slides |

```json
{"name": "Fan speed", "of": "speed"}
```

### motion.position

| key | type and range | default | meaning |
|---|---|---|---|
| `name` | text, up to 3 words | required | the slider's name: what the hand moves |
| `stops` | 2 to 4 names, or [[name, moment], ...] | required | the first at the foot. Names alone are spread evenly along the first way out of the part that moves; moments of the clock play, rising, are for several motions in a row |
| `of` | part id | the first part that moves | whose way the names are spread along |
| `opens` | a stop's name, or 0..1 | the first stop | where the page opens |

```json
{"name": "Knee", "stops": ["Straight", "Half", "Bent"], "opens": "Half"}
```

### motion.hand

| key | type and range | default | meaning |
|---|---|---|---|
| `spool` | spool name | required | the rotor the reader may turn |
| `parts` | list of part ids | required | where the reader can grab it |
| `plane` | s | required | where along the axis the rotor is |
| `max` | number 0.01..1 | required | fastest hand speed |

```json
{"spool": "fan", "parts": ["fan"], "plane": 1.8, "max": 0.2}
```

### parts[]

| key | type and range | default | meaning |
|---|---|---|---|
| `id` | lower case, letters, digits, - | required | used everywhere to name the part |
| `name` | text, up to 3 words | required | shown on its label and the inspect tag |
| `shapes` | list of shapes | required | what it is made of |
| `air` | object | none | an invisible passage the reader can point at |
| `detail` | "auto" or "off" | the file's detail | automatic detailing for this part |
| `move` | object; with `space` also a list of up to 6 | none | between two positions with a quantity (a switch); one shape may have its own `move` |
| `rides` | part id | none | with `space`: that part carries this one along; its own `move` then comes on top of it |
| `fade` | [[moment, how much shows], ...] | none | with `space`: the part fades out and comes back along the clock play, 0 to 1 |
| `shift` | [x, y, z] | none | with `space`: added to every place in the part, its hinges too |

```json
{"id": "fan", "name": "Fan", "shapes": [...]}
```

### parts[].move

| key | type and range | default | meaning |
|---|---|---|---|
| `by` | quantity name or drive | required | 0 one position, 1 the other (a state set by an event, or the drive) |
| `turn` | degrees -180..180 | none | turns this far at 1. Above 0: round tips the end at larger s outward; axial turns toward growing phi; radial turns the end at larger s toward smaller phi |
| `axis` | round, axial or radial | round | round tips along the axis; axial turns round the main axis; radial spins about its own outward line |
| `pivot` | [r, s, phi] | [0, 0, 0] | the point it turns about |
| `shift` | [out, along] | none | moves this far outward and along the axis at 1 |

```json
{"by": "drive", "turn": 28, "pivot": [7.2, 5.2, 90]}
```

### parts[].move in a file with space

| key | type and range | default | meaning |
|---|---|---|---|
| `by` | quantity name or drive | the clock play | 0 at rest, 1 moved |
| `when` | [[moment, place], ...] | none | moments from 0 to 1 of the clock (or of `by`), and where the part is then: 0 at rest, 1 moved, never beyond. A third member says how it gets there: "faster" (speeds up), "slower" (comes to a stop), "soft"; else evenly. With `turns`: the share of the speed, -1 to 1 |
| `swing` | degrees | none | turns this far about the hinge, anticlockwise as seen with the hinge's `toward` pointing at you |
| `hinge` | {at, toward} | required with swing | a point of the line it turns about, and the way that line points |
| `slide` | [x, y, z] | none | moves this far |
| `turns` | turns a second, -5..5 | none | goes round and round about the hinge, without a jump; a motion of its own, beside others in a list |
| `source` | 1 to 6 words | none | with turns or follows: what moves it out of sight (a second motor, the wind) |
| `on` | true | false | with swing and when: goes on from where it stands when the round begins again |
| `sways` | 1..12 | none | to and fro so many times a round, `swing` or `slide` to each side |
| `meshes` | part id, or two | none | driven by the teeth of that part's wheel or worm; stands alone. Two, [sun, ring]: of the part that carries the wheels between them |
| `belt` | name of a belt or a chain | none | driven by that belt or chain; stands alone |
| `follows` | part id | none | turns with it, `ratio` times as fast; `radius` when that part is a rack; `slide` so far for each of its turns |
| `ratio` | number | 1 | with follows; below 0 the other way round |
| `radius` | number | none | with follows: of a wheel on a rack |
| `steps` | part id | none | let on by that part's going to and fro: half a tooth at each swing |
| `teeth` | 3..200 | its gear's | with steps |
| `stroke` | both, out or back | both | with steps: a whole tooth on the way out, or back |
| `rests` | part or shape, or a list of up to 4 | none | lies on its outline and is pushed along `slide`, or by `swing` about the hinge, as far as that at most |
| `pinned` | name of a rod | none | driven by a rod with `ends`, along `slide` or about `hinge` |

```json
{"when": [[0.3, 0], [0.4, 1]], "swing": 45, "hinge": {"at": [2, 3, 0], "toward": "front"}}
```

### parts[].air

| key | type and range | default | meaning |
|---|---|---|---|
| `inner` | table [[s, r], ...] | required | inner radius |
| `outer` | table | required | outer radius |
| `from` | number | required | start s |
| `to` | number | required | end s |
| `step` | number | 0.5 | sampling |
| `inset` | number | 0 | kept off the walls |
| `through` | list of part ids | none | pointing through it at these names the passage |

```json
{"inner": "hub", "outer": "tip", "from": 2, "to": 20}
```

### shape: revolve (turned)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "revolve" | required |  |
| `name` | text | partid-N | needed only to show it in a hand-written lens |
| `profile` | closed loop [[r, s, smooth 0 or 1], ...] | required | the section in the (r, s) half plane, traced once round |
| `holes` | list of loops | none | closed loops inside the profile |
| `material` | material or role | casing |  |
| `materials` | list of 1 to 4 | none | with faces |
| `faces` | [[loop, first segment, last segment, material index], ...] | none | which segments wear which material |
| `outer` | true | false | an outer skin that turns see-through with the slider |
| `layer` | cut layer | required unless whole | the wedge that opens it |
| `whole` | true | false | never cut |
| `segments` | 8..360 | 120 | steps round |
| `spool` | spool name | none | tags it as turning |
| `vents` | object | none | slots pressed into the wall |
| `windows` | list of 1 to 6 | none | openings with an outline, instead of layer: the skin stays whole round them |
| `inner` | true | false | a skin inside another (a pressure hull): its missing pieces leave no hair line |
| `curved` | true | false | the profile is one soft line through its points: those marked 1 are passed in a curve, the others stay corners. For a body, a drop, a lens; eight to twelve points are enough |
| `swells` | object | none | a second outline it goes to with a quantity: a pupil that widens, a chamber that squeezes |
| `scallop` | object | none | its rim drawn back in arcs all round: a serrated or a frilled edge |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |
| `about` | axis name | the main axis | stands still on this axis: every r, s and phi is then measured about it. Never together with a `spool` that has an axis (that shape turns, and its place comes with the spool) or with `rides` |
| `rides` | slider link, its ".rod", or follower link | none | moves with the piston (s = 0 is its pin), the rod (its axis is the crank's, r and phi from the crankpin, phi 0 toward the piston) or the valve (as it stands when shut) |
| `clip` | cut layer | none | with whole: cut flat through, for a shape about another axis or a piston |

```json
{"type": "revolve", "profile": [[3.7, 0, 1], [4.2, 4, 1], [3.9, 16, 0], [3.5, 16, 0], [3.8, 4, 1], [3.4, 0.2, 1]], "material": "plastic-red", "outer": true, "layer": "shell"}
```

### revolve.swells

| key | type and range | default | meaning |
|---|---|---|---|
| `to` | closed loop [[r, s, smooth], ...] | required | its outline at 1; `profile` is its outline at 0. Both have the same number of points in the same order: each point goes straight to its fellow |
| `by` | quantity name | required | 0 the one outline, 1 the other |

```json
{"to": [[1.1, 3, 0], [4.9, 3.1, 0], [4.9, 3.3, 0], [1.1, 3.2, 0]], "by": "light"}
```

### scallop (of a revolve or a coat)

| key | type and range | default | meaning |
|---|---|---|---|
| `count` | 6..120 | required | arcs round the rim |
| `depth` | number | required | how deep they go |
| `end` | "start" or "end" | the only rim, else start | for a wall open at both ends: the rim at the smaller or the larger s |

```json
{"count": 48, "depth": 0.7}
```

### shape: coats (a wall in layers)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "coats" | required |  |
| `name` | text | none |  |
| `outline` | list of [r, s] | required | the outside of the wall, once, from its rim to its other end (r = 0 where it closes on the axis); the build makes one soft line of it |
| `coats` | list of 1 to 6 | required | from the outside in |
| `swells` | object | none | a second outline to which all coats go together |

```json
{"type": "coats", "outline": [[2.4, 13], [5.2, 7.4], [1.9, 0.7], [0, 0]], "coats": [{"name": "wall-muscle", "thickness": [0.8, 1.6], "material": "muscle", "layer": "wall", "outer": true}, {"name": "lining", "thickness": 0.35, "material": "membrane", "layer": "lining"}]}
```

### coats[]

| key | type and range | default | meaning |
|---|---|---|---|
| `name` | identifier | required | each coat becomes a turned shape of this name, for labels, vessels, folds and close-ups |
| `part` | part id | the part it is written in | puts this coat into another part, so that it has a label and a step of its own |
| `thickness` | number, or a list from the rim to the other end | required |  |
| `material` | material or role | required |  |
| `layer` | cut layer | required | one for each coat |
| `from` | number | 0 | how far from the rim, along the wall, this coat begins |
| `outer` | true | false | the outermost: turns see-through with the slider |
| `scallop` | object | none | a scalloped rim |

```json
{"name": "lining", "part": "lining", "thickness": 0.35, "material": "membrane", "layer": "lining"}
```

### coats.swells

| key | type and range | default | meaning |
|---|---|---|---|
| `by` | quantity name | required | 0 the one outline, 1 the other |
| `to` | list of [r, s] | required | the outside of the wall at 1, traced like `outline`; any number of points |
| `thicker` | 0.3..3 | 1 | how much thicker the coats are then: a wall that squeezes grows thick |

```json
{"by": "beat", "to": [[2.4, 13], [4.8, 7.4], [1.8, 0.7], [0, 0]], "thicker": 1.5}
```

### shape: vessels (a branching tree)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "vessels" | required |  |
| `name` | text | partid-N | another name grows another tree |
| `on` | name of a revolve, a coat, a limb, a body or a body's hollow | required | the surface they run over (of a body that lies `over` another: the two together); they are cut, and they swell, with it |
| `side` | "outer", "inner" or "cut" | "outer" | inner: the side toward the hollow of a turned wall; cut: over the cut face of a body, as vessels run inside its wall. Over the wall of a body's hollow: name that hollow in `on` |
| `from` | [r, s, phi] | required | where the trunk enters |
| `to` | list of 1 to 12 points, or lists of points | required | a trunk runs to each, or through each list; every point is brought onto the surface |
| `width` | number | required | of the trunk at its root; it thins out to the twigs |
| `twigs` | 0..14 | 6 | side shoots of each trunk |
| `branches` | 0..3 | 2 | how many times these branch again |
| `avoid` | list of [r, s, phi, how wide] | none | places without vessels |
| `material` | material or role | required | artery or vein |
| `clip` | cut layer | that of the wall |  |

```json
{"type": "vessels", "on": "wall-muscle", "from": [3, 12.6, 100], "to": [[[5, 8, 70], [2.5, 1.5, 60]], [5, 8, 150]], "width": 0.4, "material": "artery"}
```

### shape: units (small pieces in number on a cut face)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "units" | required |  |
| `name` | identifier | required | another name strews them otherwise |
| `in` | name of a body that is cut, or of an inlay | required | the tissue in which they lie: the wall of a body without its hollows and inlays, or one inlay |
| `kind` | "knots", "tubes", "sacs", "cells", "dots" or "rods" | required | little tangles of a vessel; tubes that wind, run down and come back; bunches of bubbles; fields with a dot; balls; fine lines side by side through a layer from its outer side in |
| `slant` | degrees -75..75 | 0 | rods: off the straight way in |
| `long` | number | through the layer | rods: how far in at most |
| `count` | 1..160 | 24 | how many, spread evenly |
| `size` | number | an eighth of the body's radius | how far one reaches from its middle |
| `at` | list of points | none | the places themselves, for one or a few drawn larger |
| `from` | name of units before this | none | they begin where those stand (tubes that leave knots) |
| `into` | name of an inlay | none | tubes: they run down along its nearest limb |
| `width` | number | a fifth of the size | of a tube or a line |
| `seed` | whole number | 1 | another number strews them otherwise |
| `material` | material or role | required |  |

```json
{"type": "units", "name": "filters", "in": "kidney-body", "kind": "knots", "count": 30, "size": 0.15, "material": "artery"}
```

### shape: folds (ridges round a ring)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "folds" | required |  |
| `name` | text | partid-N |  |
| `count` | 3..160 | required | round the whole ring |
| `on` | name of a revolve, a coat, a hollow limb or a body's hollow | on or outline | they run along this wall, and swell with it; in a hollow they are cords of muscle that wander and tie together, 3 to 60 |
| `fine` | 0..240 | 0 | in a hollow: finer strands between the cords |
| `way` | "along" or "round" | along | in a hollow |
| `arc` | [from, to] degrees | all round | in a hollow: only there; 0 faces away from the main axis |
| `side` | "inner" or "outer" | "inner" | with on |
| `height` | number | required with on | how far they stand out |
| `between` | [from, to], shares of the wall's length | [0.1, 0.9] | with on |
| `outline` | list of [r, s] | on or outline | one fold seen from its side, for folds that are no part of a wall's length |
| `thickness` | number | required | in its middle; it thins out to its edge |
| `material` | material or role | required |  |
| `clip` | cut layer | that of the wall |  |

```json
{"type": "folds", "on": "lining", "count": 18, "height": 0.35, "thickness": 0.42, "material": "membrane"}
```

### shape: threads (fine threads between two rings)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "threads" | required |  |
| `name` | text | partid-N |  |
| `count` | 3..700 | required | 150 to 400 read as many |
| `from` | list of [r, s] | required | the ring, or rings, where they begin |
| `to` | list of [r, s] | required | and where they end; with several rings they cross |
| `width` | number | required | very thin: 0.004 of the body's radius |
| `material` | material or role | required |  |
| `clip` | cut layer | none |  |
| `swells` | {to, by} | none | where the far ends go with a quantity: as many points as `to` |

```json
{"type": "threads", "count": 260, "from": [[5.7, 5.2], [7.3, 6.5]], "to": [[4.5, 5], [4.5, 6]], "width": 0.05, "material": "tendon"}
```

### shape: body (limbs blended into one, with hollows)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "body" | required |  |
| `name` | identifier | required |  |
| `limbs` | list of 1 to 24 | required | what its outside is blended from: one for each chamber or lobe that shows |
| `hollows` | list | none | what is hollow in it. Wall is what the hollows leave, so two of them side by side share one |
| `inlays` | list | none | other tissues in its wall, seen on its cut face: pyramids, marrow, white matter |
| `pattern` | as of an inlay | the grain of its tissue | what its own cut face looks like |
| `fibres` | "along", "round" or "slant" | none | which way its fibres run, by its limbs, on the outside and the cut face; in place of pattern |
| `wave` | object, or the name of another body | none | a squeeze that runs along it, or that of the named body, as for food in a gut |
| `opaque` | true | false | its cut face hides what lies behind it in its solid |
| `blend` | number | a quarter of the largest radius | how far neighbouring limbs flow into one another; less leaves a deeper groove |
| `material` | material or role | required |  |
| `clip` | cut layer | none | cut open by this layer, with the grain of its tissue along the wall; whole without it |
| `lining` | {thickness, material} | none | a thin coat inside, on the cut face and on the rims of cut ends |
| `skin` | {thickness, material} | none | the same outside: the fat under a heart's own skin |
| `over` | name of another body | none | lies on that one, which itself lies over none, ends where it begins, and swells with it: fat in a groove |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart |

```json
{"type": "body", "name": "heart-wall", "material": "muscle", "clip": "front", "limbs": [{"name": "left-wall", "path": [[4, 12, 90], [5, 9, 90], [7, 3, 90]], "radius": [3.5, 4, 1.7]}, {"path": [[3, 7, -90], [2, 5, 70], [4, 3, 88]], "radius": [3.1, 3.2, 1.6]}], "hollows": [{"name": "left-room", "limbs": [{"path": [[4, 12, 90], [6, 5, 90]], "radius": [2, 0.9]}]}, {"name": "right-room", "beside": "left-wall", "limbs": [{"path": [[3, 7, -90], [3.6, 3.4, 88]], "radius": [2.6, 1]}]}]}
```

### body.wave (a squeeze that runs along it)

| key | type and range | default | meaning |
|---|---|---|---|
| `by` | quantity | required | how far it has come: 0 at the start of the path, 1 at its end; it is not there at either, so that a clock begins again without a jump |
| `path` | list of 2 or more [r, s, phi] | required | the way it takes: the middle line of the hollow |
| `squeeze` | 0.05..0.95, or two of them | required | how much narrower the hollow is where the ring is tightest; two: at the start and at the end. The wall round it keeps its flesh, so the outside goes in less |
| `wide` | number | required | how far the ring reaches to either side of its middle |
| `strength` | quantity | always whole | how strong it is: 0 none, 1 as written (an empty gut rests) |
| `bulge` | 0..0.6 | 0 | how much wider the hollow is just before it: what is pushed along |

```json
{"by": "roll", "path": [[4, 6, 90], [2, 2, 90], [2, -2, -90]], "squeeze": [0.2, 0.7], "wide": 1.4}
```

### body.limbs[], hollows[].limbs[] and pillars[]

| key | type and range | default | meaning |
|---|---|---|---|
| `path` | list of 2 or more [r, s, phi] | required | its middle line |
| `radius` | one for each point, or one number; [across, deep] for a flat one | required |  |
| `name` | identifier | none | for `beside`, and for cords that run to a pillar |
| `ends` | two of "round", "cut" | round | cut: flat, as a vessel cut across; let the hollow run a little past it and it is open |
| `roll` | degrees | 0 | turns a flat one about its own line |
| `material` | material or role | that of the folds | of a pillar: the hollow's own for a mere rim or edge |
| `swells` | {by, radius, path} | none | its second radius list, and its second path if it also moves, as the quantity goes to 1 |

```json
{"path": [[4, 12, 90], [5, 9, 90], [7, 3, 90]], "radius": [2, 2.4, 0.6], "swells": {"by": "squeeze", "radius": [2, 1.6, 0.3]}}
```

### body.hollows[]

| key | type and range | default | meaning |
|---|---|---|---|
| `name` | identifier | required | the hollow is then a shape of that name, for labels, `folds` and close-ups |
| `part` | part id | the part of the body | gives it a label and a step of its own |
| `limbs` | list | required | its shape; they may run on into another hollow (a way through) or out of the body (an opening) |
| `material` | material or role | membrane | of its wall; `lining-blue` and `lining-red` tell used blood from fresh |
| `beside` | name of a limb, or a list | none | keeps clear of it and so wraps round it, a crescent in section |
| `pillars` | list of limbs | none | solid columns that stand up in it from its wall |

```json
{"name": "left-room", "part": "left", "material": "lining-red", "limbs": [{"path": [[4, 12, 90], [6, 5, 90]], "radius": [2, 0.9]}], "pillars": [{"name": "side-pillar", "path": [[7.5, 5, 95], [6, 8.5, 95]], "radius": [0.8, 0.4]}]}
```

### body.inlays[]

| key | type and range | default | meaning |
|---|---|---|---|
| `name` | identifier | required | the inlay is then a shape of that name, for labels and close-ups |
| `part` | part id | the part of the body | gives it a label and a step of its own |
| `limbs` | list of 1 to 24 | this or inset | its shape, one limb for each piece; what lies outside the body or in a hollow is not drawn |
| `inset` | number | this or limbs | the body's own shape, so much further in; with limbs: they come no nearer to the outside |
| `material` | material or role | required |  |
| `pattern` | "lines", "fibres", "cords", "lobes", "sponge", "dots" or "plain" | the grain of its tissue | its cut face. Lines and fibres run along each limb and meet where it is thin |
| `fibres` | "along", "round" or "slant" | none | which way its fibres run, by the limbs of the body: lines, the dots of their ends, or short strokes; in place of pattern |

```json
{"name": "pyramids", "part": "medulla", "material": "muscle", "pattern": "lines", "limbs": [{"path": [[2.3, 1.4, 90], [0.6, 0.8, 90]], "radius": [0.95, 0.2]}]}
```

### shape: valve (thin leaves in a ring)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "valve" | required |  |
| `name` | text | partid-N |  |
| `kind` | "leaves" or "pockets" | required | leaves hang into the room below, held by cords; pockets lie against the wall of a vessel and fill from above |
| `at` | [r, s, phi] | required | the middle of its ring |
| `toward` | [r, s, phi] | required | a point downstream: the way it lets things through |
| `radius` | number | required | of its ring: as wide as the hollow there |
| `leaves` | 2..4, or [{arc, length}, ...] | required | alike, or each with its share of the ring in degrees (360 in all) and its length: the first in the middle of `turn` |
| `length` | number | required with a number | of a leaf in its middle, 1 to 1.5 times the radius |
| `ring` | {width, material} | none | the firm ring that it hangs from |
| `moves` | {by, to} | none | where the middle of its ring goes with a quantity, together with the limbs that end there |
| `turn` | degrees | 0 | turns the ring about its own line |
| `by` | quantity name | required | 0 shut, 1 open |
| `material` | material or role | required | `leaflet` |
| `clip` | cut layer | none | that of the body it stands in |
| `cords` | object | none | for leaves |

```json
{"type": "valve", "name": "two-leaf", "kind": "leaves", "at": [4.3, 12, 90], "toward": [5, 9, 90], "radius": 2, "leaves": 2, "length": 2.8, "turn": 90, "by": "let-in", "material": "leaflet", "clip": "front", "cords": {"to": ["side-pillar"], "count": 8, "width": 0.07}}
```

### valve.cords

| key | type and range | default | meaning |
|---|---|---|---|
| `to` | 1 to 4 pillars by name, or points | required | each cord runs to the nearest: to the last point of a pillar |
| `count` | 2..24 | required | for each leaf; every cord parts in three near it |
| `width` | number | required |  |
| `material` | material or role | tendon |  |

```json
{"to": ["side-pillar", "middle-pillar"], "count": 8, "width": 0.07}
```

### likeness

| key | type and range | default | meaning |
|---|---|---|---|
| `knownBy` | list of 3 to 8 part ids or shape names | required | what one knows the real thing by; the build refuses the page when one of them cannot be seen on the opening page |
| `proportions` | list of 1 to 5 | required | measures of the drawing beside those of the real thing |
| `size` | [x, y, z] | none | with `space`: how wide, high and deep the real thing is, in any unit; the build compares the shares |
| `of` | part or shape | the whole drawing | with `size`: the piece that is so large, as an organ's body without its vessels |
| `structure` | one of those `py scripts/measures.py` lists | from the title | what is drawn, for the table of measures |

```json
{"knownBy": ["cornea", "iris", "lens"], "proportions": [{...}]}
```

### likeness.proportions[]

| key | type and range | default | meaning |
|---|---|---|---|
| `measure` | [size, by size] | none | two sizes from the table of measures (`py scripts/measures.py knee`), in place of `what`, `is` and `source` |
| `what` | text, up to 16 words | required without `measure` | in words: the lens across, by the length of the eye |
| `of` | [part or shape, "length", "across", "long", "broad" or "wall"] | required | what is measured in the drawing; with `space` also "wide", "high", "deep" (along x, y, z) or a place [x, y, z] in a limb (how thick it is there): `length` along s, `across` twice the largest radius, `long` the greatest measure in any direction, `broad` the greatest square to that, `wall` how thick the wall round a body's hollow is |
| `to` | the same | required | what it is measured by |
| `is` | [low, high], each 0.001..1000 | required without `measure` | what the share is in the real thing |
| `source` | source | required without `measure` | the page that gives the measures, with its words |

```json
{"what": "the lens across, by the length of the eye", "of": ["lens", "across"], "to": ["sclera", "length"], "is": [0.36, 0.44], "source": {...}}
```

### shape: housing (a hollow body with a floor)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "housing" | required |  |
| `name` | identifier | none | for ports, stands and close-ups |
| `outline` | list of [r, s] or [r, s, 1] | required | its outside, from the bottom (or front) end to the other, climbing; 1 rounds the corner |
| `thickness` | number | required | of the wall, floor, top; about 0.07 of the radius |
| `floor` | true or false | true | closes the first end |
| `top` | true or false | false | closes the last end |
| `hole` | number | 0 | radius of the opening in the top (for a shaft) |
| `floorHole` | number | 0 | radius of the opening in the floor |
| `shelves` | list of {s, inner, thick} | none | ledges from the wall inward that carry a motor, a coil, a bearing. s: the underside; inner: the radius of the ledge's inner edge, where its opening begins, so smaller than the radius of what stands on it |
| `feet` | object | none | feet under the floor; they go with the cut |
| `vents` | object | none | slots pressed into the wall |
| `material` | role or material | required |  |
| `layer` | cut layer | required | the wedge that opens it |
| `outer` | true or false | true | turns see-through with the cutaway slider |
| `segments` | whole number 8..360 | 120 | smoothness |

```json
{"type": "housing", "name": "body", "outline": [[4.6, 0, 1], [5, 0.6, 1], [4.8, 8.3, 1], [3.7, 10.4]], "thickness": 0.4, "top": true, "hole": 1.2, "shelves": [{"s": 1.6, "inner": 0.6, "thick": 0.4}], "feet": {"count": 4, "r": 3.8, "radius": 0.5, "height": 0.45}, "material": "plastic-red", "layer": "shell"}
```

### revolve.windows[]

| key | type and range | default | meaning |
|---|---|---|---|
| `outline` | 3 to 40 points [s, phi] | required | traced once round the opening, on the skin; under 200 degrees round, clear of the skin's ends and of the other windows |
| `round` | length | 0 | rounds the corners |

```json
{"outline": [[6, -120], [13, -120], [13, 10], [6, 10]], "round": 0.5}
```

### housing.feet

| key | type and range | default | meaning |
|---|---|---|---|
| `count` | whole number | required |  |
| `r` | number | required | how far from the axis |
| `radius` | number | required |  |
| `height` | number | required |  |
| `from` | degrees | 45 | the first foot |
| `material` | role or material | "rubber" |  |

```json
{"count": 4, "r": 3.8, "radius": 0.5, "height": 0.45}
```

### vents (on a revolve or housing)

| key | type and range | default | meaning |
|---|---|---|---|
| `phi` | [from, to] degrees | required | where round the body; on the wall that stays |
| `s` | [from, to] | required | where along it |
| `count` | whole number 1..24 | 5 | slots |
| `open` | 0.2..0.85 | 0.5 | share of each pitch that is open |
| `run` | "round" or "axial" | "round" | which way the slots run |

```json
{"phi": [10, 42], "s": [1.2, 2.7], "count": 4}
```

### shape: port (a pipe or stub that grows out of a wall)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "port" | required |  |
| `name` | identifier | none |  |
| `on` | part id or shape name | required | the revolve or housing it grows from |
| `s` | number | required | where along the axis |
| `phi` | degrees | required | which way it points: -90 up, 0 to the reader |
| `radius` | number | required | the pipe's outside |
| `thickness` | number | 0.2 of the radius | of its wall |
| `reach` | number | required | distance from the axis to its end |
| `fillet` | number | 0.35 of the radius | the rounded joint |
| `flange` | object | none | a bolted end |
| `bore` | true or false | true | false: a solid boss or stub |
| `material` | role or material | required |  |
| `loose` | a reason, 3 words or more | none | as on every shape |

```json
{"type": "port", "on": "casing-wall", "s": 2.9, "phi": -90, "radius": 1.1, "reach": 9.1, "flange": {"radius": 1.85, "thick": 0.42, "bolts": 6}, "material": "casing"}
```

### port.flange

| key | type and range | default | meaning |
|---|---|---|---|
| `radius` | number | required |  |
| `thick` | number | required |  |
| `bolts` | whole number 0..24 | 6 |  |

```json
{"radius": 1.85, "thick": 0.42}
```

### shape: stand (feet and a plate under a lying machine)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "stand" | required |  |
| `name` | identifier | none |  |
| `on` | part id or shape name | required | the body it carries; its feet follow that curve |
| `phi` | degrees | 90 | 90 is down |
| `to` | number | required | distance from the axis to the ground |
| `width` | number | 1.1 of the radius | across, where it meets the body |
| `feet` | list of [from s, to s] | required | one or more feet |
| `plate` | object | none | a plate under the feet |
| `material` | role or material | required |  |

```json
{"type": "stand", "on": "motor", "to": 6.5, "width": 4.4, "feet": [[9.8, 11.8], [16.6, 18.6]], "plate": {"s": [1, 19.2], "width": 6}, "material": "casing"}
```

### stand.plate

| key | type and range | default | meaning |
|---|---|---|---|
| `s` | [from, to] | required | its length along the axis |
| `width` | number | twice the body's radius |  |
| `thick` | number | 0.09 of the radius |  |

```json
{"s": [1, 19.2], "width": 6}
```

### shape: lathe (turned, open)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "lathe" | required |  |
| `name` | text | partid-N |  |
| `profile` | [[r, s], ...] open line | required | turned whole: a nose cone, a shaft |
| `spline` | true | false | smooth the line |
| `segments` | [round, along] | [64, 1] |  |
| `material` | material or role | required |  |
| `paint` | object | stripes when it turns (auto) | a pattern in a second material |
| `spool` | spool name | none | makes it turn |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |
| `about` | axis name | the main axis | stands still on this axis: every r, s and phi is then measured about it. Never together with a `spool` that has an axis (that shape turns, and its place comes with the spool) or with `rides` |
| `rides` | slider link, its ".rod", or follower link | none | moves with the piston (s = 0 is its pin), the rod (its axis is the crank's, r and phi from the crankpin, phi 0 toward the piston) or the valve (as it stands when shut) |

```json
{"type": "lathe", "profile": [[0.15, 1], [0.15, 6.6]], "material": "shaft-light", "spool": "fan"}
```

### lathe.paint

| key | type and range | default | meaning |
|---|---|---|---|
| `count` | 1.. | required | stripes round |
| `turns` | number | 0 | above 0: a spiral |
| `span` | number | whole | share of the length |
| `until` | s | end | stop at |
| `share` | 0..1 | 0.5 | share of each stripe |
| `material` | material or role | marking |  |

```json
{"count": 3, "share": 0.25, "material": "marking"}
```

### shape: blades

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "blades" | required |  |
| `name` | text | partid-N |  |
| `at` | s or list of s | required | one row at each |
| `count` | 2..160 | required | blades per row |
| `chord` | number or [root, tip] | required | width along the axis |
| `chordStep` | number | 0 | added per row |
| `taper` | number | 1 | tip/root when chord is one number |
| `thickness` | number or [root, tip] | required |  |
| `thicknessRatio` | number | none |  |
| `stagger` | [root, tip] degrees | required | twist; above 0 it drives the flow toward higher s with `dir` -1, toward lower s with 1 |
| `camber` | number | 0 | curve |
| `sweep` | number | 0 | lean along the axis |
| `curve` | degrees | 0 | for a wheel that throws outward: how far round its tip trails the root; below 0 with `dir` 1 |
| `mesh` | [along chord, root to tip] | [6, 6] |  |
| `foil` | true | false | aerofoil section |
| `hub` | radius: number, {wall, add} or {between, f, add} | required | root radius |
| `tip` | radius: number, {wall, add} or {between, f, add} | required | tip radius |
| `follow` | false | true | fix root and tip at the row's s |
| `phase` | degrees | 0 |  |
| `spool` | spool name | none | a turning row |
| `open` | true | none | a turning row with no casing round it: see Blades in the open |
| `cutWith` | cut layer | none | a fixed row removed in that wedge |
| `material` | material or role | required |  |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |

```json
{"type": "blades", "at": 1.8, "count": 5, "chord": [1.3, 1.5], "stagger": [30, 58], "thickness": [0.1, 0.05], "hub": {"wall": "hub"}, "tip": {"wall": "inner", "add": -0.1}, "material": "fan-blade", "spool": "fan"}
```

### shape: guard (the wire cage round an open fan)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "guard" | required |  |
| `name` | text | partid-N | names the rim; for a label name the part |
| `profile` | 2 to 24 [r, s] | required | the line every wire follows: from the back ring out to the rim and in to the front ring |
| `count` | 8..72 | 32 | wires |
| `wire` | number | 0.009 of the rim | radius of a wire; the rings at both ends and at the rim are thicker |
| `layer` | cut layer | none | opens the guard in that wedge: the wires there are left out, the rings stay |
| `material` | material or role | required |  |

```json
{"type": "guard", "profile": [[2.6, 5.5], [7.6, 6], [8.6, 8.2], [7.6, 10.6], [1.6, 11.6]], "layer": "guard", "material": "polished"}
```

### shape: loft (round to slot)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "loft" | required |  |
| `name` | text | partid-N |  |
| `sections` | 2 or more {s, w, h, round}, s rising | required | the section along the axis. Both ends are open: let the last sections shrink almost to nothing, or close the end with a disc |
| `thickness` | number | required | wall thickness |
| `segments` | 8..360 | 72 | steps round |
| `material` | material or role | required |  |
| `layer` | cut layer | none (whole) | cut with that wedge |
| `clip` | cut layer | none | same as layer |
| `outer` | true | false | turns see-through with the slider |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |

```json
{"type": "loft", "sections": [{"s": 16.5, "w": 4, "h": 4, "round": 1}, {"s": 22.4, "w": 3.3, "h": 1, "round": 0.25}], "thickness": 0.22, "material": "plastic-black"}
```

### loft.sections[]

| key | type and range | default | meaning |
|---|---|---|---|
| `s` | number | required | position along the axis |
| `w` | number above thickness | required | half its size toward the reader (phi 0), lying or standing |
| `h` | number above thickness | required | half its size along phi 90: up and down in a lying machine, left and right in one that stands |
| `round` | 0..1 | 1 | 1 an ellipse, 0 a slot |

```json
{"s": 22.4, "w": 3.3, "h": 1.0, "round": 0.25}
```

### shape: coil

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "coil" | required |  |
| `name` | text | partid-N |  |
| `r` | radius: number, {wall, add} or {between, f, add} | required | helix radius |
| `from` | s | required |  |
| `to` | s, above from | required |  |
| `turns` | 0.5..200 | required |  |
| `wire` | number | required | wire radius |
| `phase` | degrees | 0 |  |
| `sides` | 3.. | 8 |  |
| `material` | material or role | required | hot-wire for a heating element |
| `former` | object | none | the frame it is wound on |
| `clip` | cut layer | none | do not: a cut coil falls into arcs |
| `spool` | spool name | none |  |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |
| `about` | axis name | the main axis | stands still on this axis: every r, s and phi is then measured about it. Never together with a `spool` that has an axis (that shape turns, and its place comes with the spool) or with `rides` |
| `rides` | slider link, its ".rod", or follower link | none | moves with the piston (s = 0 is its pin), the rod (its axis is the crank's, r and phi from the crankpin, phi 0 toward the piston) or the valve (as it stands when shut) |
| `squeeze` | follower link, or a part with move | none | what holds one of its ends: a valve that shortens it, or a part that goes straight along s (`shift`: [0, how far]); the other end stays |
| `at` | [r, phi] | the main axis | wound round a line beside the axis, parallel to it |

```json
{"type": "coil", "r": 2.45, "from": 8, "to": 16, "turns": 24, "wire": 0.13, "material": "hot-wire", "former": {"kind": "cross"}}
```

### coil.former

| key | type and range | default | meaning |
|---|---|---|---|
| `kind` | "cross" or "tube" | required | two flat plates, or a thin tube |
| `material` | material or role | mica |  |
| `thickness` | number | wire * 0.8 |  |
| `margin` | number | wire * 4 | beyond the coil's ends |

```json
{"kind": "cross", "material": "mica", "thickness": 0.08}
```

### shape: plate

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "plate" | required |  |
| `name` | text | partid-N |  |
| `outline` | [[u, v], ...] traced once round, 3 or more | required | side plane: u is s, v is r |
| `thickness` | number | required |  |
| `plane` | "side" or "cross" | "side" | side: through the axis at phi; cross: across the axis at s. In a cross plate [0, 0] is the axis, v points to `phi` and u to phi + 90: with phi 0 v comes toward the reader and u goes right (standing) or down (lying); lying with phi -90, u comes toward the reader and v is up |
| `phi` | degrees | 0 | which way it points (90 is down) |
| `s` | number | 0 | for plane cross |
| `bevel` | 0..thickness/2 | 0 | rounded edges |
| `material` | material or role | required |  |
| `clip` | cut layer | none |  |
| `spool` | spool name | none |  |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |
| `about` | axis name | the main axis | stands still on this axis: every r, s and phi is then measured about it. Never together with a `spool` that has an axis (that shape turns, and its place comes with the spool) or with `rides` |
| `rides` | slider link, its ".rod", or follower link | none | moves with the piston (s = 0 is its pin), the rod (its axis is the crank's, r and phi from the crankpin, phi 0 toward the piston) or the valve (as it stands when shut) |
| `holes` | list of outlines | none | openings, each traced once round; an outline or a hole may hold ["arc", u, v, radius, from, to] (degrees, 0 up, 90 right) |

```json
{"type": "plate", "phi": 90, "outline": [[8.3, 3.95], [6.9, 11.6], [4.2, 12.7], [4.0, 3.95]], "thickness": 2.4, "bevel": 0.4, "material": "plastic-red"}
```

### shape: array

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "array" | required |  |
| `name` | text | partid-N |  |
| `count` | 1..400 | required | copies round the axis |
| `from` | degrees | 0 |  |
| `to` | degrees | 360 |  |
| `phase` | number | 0 | in steps of one copy |
| `shapes` | list of 1 to 6 small shapes | required | {shape, at, ...} |
| `material` | material or role | required |  |
| `clip` | cut layer | none |  |
| `spool` | spool name | none |  |
| `merge` | true | false | one mesh (needed for lens subsets) |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |
| `about` | axis name | the main axis | stands still on this axis: every r, s and phi is then measured about it. Never together with a `spool` that has an axis (that shape turns, and its place comes with the spool) or with `rides` |
| `rides` | slider link, its ".rod", or follower link | none | moves with the piston (s = 0 is its pin), the rod (its axis is the crank's, r and phi from the crankpin, phi 0 toward the piston) or the valve (as it stands when shut) |

```json
{"type": "array", "count": 16, "material": "bolt", "shapes": [{"shape": "cylinder", "at": [3.2, 0.1, 0], "radius": 0.06, "length": 0.1}]}
```

### array.shapes[] (small shapes)

| key | type and range | default | meaning |
|---|---|---|---|
| `shape` | "box", "cylinder", "cone" or "sphere" | required |  |
| `at` | [r, s] or [r, s, phi] | required |  |
| `size` | [round, along, out] (box) | required for box |  |
| `radius` | number or [bottom, top] | required otherwise |  |
| `length` | number | required for cylinder, cone |  |
| `sides` | 3.. | 16 |  |
| `axis` | "axial", "radial" or "round" | "axial" |  |
| `tilt` | -180..180 | 0 | lean along the axis: above 0 its outer side goes toward growing s |
| `turn` | -180..180 | 0 | turn about its radial line: above 0 the end at larger s goes toward smaller phi |
| `anchor` | "centre" or "base" | "centre" | centre: `at` is the middle of the shape; base: the shape starts at `at` and runs along its axis (feet, posts) |
| `offset` | number | 0 | moved out, away from the axis, after its tilt and turn; below 0 inward |

```json
{"shape": "box", "size": [0.14, 0.14, 3.3], "at": [1.95, 0.05]}
```

### shape: tube

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "tube" | required |  |
| `name` | text | partid-N |  |
| `path` | list of points, or {along, ...} | required | the pipe's line. A flow inside it is seen only when the pipe is plastic-clear or cut open |
| `radius` | number, or a list: one for each point (a limb) | required | a pair [across, deep] in the list: flat there |
| `bundles` | 3..60 | by its size | of a limb: bundles of fibres. A `muscle` shows them as ridges, a `nerve` as round cords |
| `tendon` | [until, from], shares of its length | where it is thin | of a muscle: white up to the first and from the second; -1 and 2 for none |
| `ends` | two of "round", "cut" | cut where it is thick | of a limb: a cut end is flat and shows the bundles |
| `roll` | degrees | 0 | deep points out from the axis; this turns a flat limb about its own line |
| `hugs` | true | false | a flat limb bends round the body it lies on |
| `tied` | {from, to, bend} | none | with `space`: the moving parts that hold the first and the last point of a limb. Of two points it stays straight; of more it bends where it passes the hinge. bend: the stretch that bends, two shares of its length |
| `flesh` | true, or {skin, fat}: how thick | none | with `space`: the outside of a limb round its joint, open inside; `tied` to the bone that moves, `cut` like the bones |
| `trunk` | {joint, middle, ends, front} | none | with `flesh`: the body beside a hip or a shoulder. middle: right, left or away; ends: how far from the hinge it is cut, toward the middle and above or below; front: the way it faces, reader, away, right or left |
| `swells` | {by, radius, bore} | none | of a limb: its second radius list, and its second bore list if it is hollow, as the quantity goes to 1; vessels and folds go along |
| `sheath` | object | none | a hollow coat round a limb |
| `segments` | 8..360 | about 6 per point |  |
| `sides` | 3.. | 8 |  |
| `material` | material or role | required |  |
| `clip` | cut layer | none |  |
| `clamps` | object | auto on pipes | clamps along it |
| `wound` | object | none | a wire wound round it all along, as in the wall of a hose; the hose itself may then be plastic-clear and show its flow |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |
| `about` | axis name | the main axis | stands still on this axis: every r, s and phi is then measured about it. Never together with a `spool` that has an axis (that shape turns, and its place comes with the spool) or with `rides` |
| `rides` | slider link, its ".rod", or follower link | none | moves with the piston (s = 0 is its pin), the rod (its axis is the crank's, r and phi from the crankpin, phi 0 toward the piston) or the valve (as it stands when shut) |
| `bore` | number below radius, or a list: one for each point | solid | a pipe with a wall, open inside, so that a flow and a valve can be seen in it; [across, deep] in an oval one |

```json
{"type": "tube", "path": [[12.4, 4.9, 90], [15, 3.5, 90]], "radius": 0.32, "material": "rubber"}
```

### tube.path as a run along a wall

| key | type and range | default | meaning |
|---|---|---|---|
| `along` | wall name | required |  |
| `lift` | number | 0 | above the wall |
| `from` | s | required |  |
| `to` | s | required |  |
| `step` | 0.01.. | required | point spacing |
| `phi` | degrees | required |  |
| `under` | radius: number, {wall, add} or {between, f, add} | none | never above this radius |

```json
{"along": "caseOut", "lift": 0.3, "from": 8, "to": 20, "step": 0.5, "phi": -50}
```

### tube.wound

| key | type and range | default | meaning |
|---|---|---|---|
| `turns` | 2..45 | required | how many turns from end to end |
| `wire` | number | 0.09 of the hose's radius | radius of the wire |
| `material` | material or role | plastic-dark |  |

```json
{"turns": 26}
```

### tube.sheath

| key | type and range | default | meaning |
|---|---|---|---|
| `thickness` | number | required |  |
| `points` | 2.. | all | over how many points of the path, from the first: what is inside comes out of it |
| `material` | material or role | required |  |

```json
{"thickness": 0.3, "points": 4, "material": "tissue-white"}
```

### tube.clamps

| key | type and range | default | meaning |
|---|---|---|---|
| `every` | 0.05.. | required | spacing |
| `material` | material or role | clamp-red |  |
| `fittings` | material, or false | fitting-brass | end fittings |

```json
{"every": 1.2}
```

### shape: cam

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "cam" | required |  |
| `name` | text | partid-N |  |
| `link` | follower link | required | its outline is computed from the link, so that the valve moves as the link says |
| `s` | number | required | its middle, along the camshaft's axis |
| `thickness` | number | required |  |
| `material` | material or role | required |  |
| `loose` | a reason, 3 words or more | none | see revolve |

```json
{"type": "cam", "link": "inlet", "s": 0, "thickness": 0.75, "material": "shaft-light"}
```

### shape: roller

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "roller" | required |  |
| `name` | text | partid-N |  |
| `link` | follower link | required | it rides the valve and touches the cam all the way round |
| `length` | number | required | across the cam |
| `material` | material or role | required |  |
| `loose` | a reason, 3 words or more | none | see revolve |

```json
{"type": "roller", "link": "inlet", "length": 0.62, "material": "polished"}
```

### shape: gear

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "gear" | required |  |
| `name` | text | partid-N |  |
| `link` | gears or chain link | required | teeth, size and mesh come from the link |
| `end` | "from" or "to"; of a chain, a spool name | required | which gear of the pair, or the shaft that this wheel of the chain sits on |
| `s` | number | required | its middle, along its own axis; the same for both when their axes start side by side |
| `thickness` | number | required |  |
| `inner` | number | 0 | radius of the hole |
| `material` | material or role | required |  |
| `loose` | a reason, 3 words or more | none | see revolve |

```json
{"type": "gear", "link": "camgears", "end": "from", "s": 1.75, "thickness": 0.5, "material": "drum-dark"}
```

### shape: chain (a chain or a toothed belt)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "chain" | required |  |
| `name` | text | partid-N |  |
| `link` | chain link | required | its way round the wheels and its speed come from the link; the wheels are `gear` shapes with the same link |
| `s` | number | required | its middle, along the driving shaft's axis: one plane for the chain and all its wheels |
| `width` | number | required | across the chain |
| `material` | material or role | required | rubber makes it a belt |
| `loose` | a reason, 3 words or more | none | see revolve |

```json
{"type": "chain", "link": "timing", "s": 4.4, "width": 0.5, "material": "shaft-light"}
```

### shape: charge (the gas in a cylinder)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "charge" | required |  |
| `name` | text | partid-N |  |
| `link` | slider link, or a part that moves | required | fills the room between the piston and the cylinder's end. Without a crank: the part whose straight `move` carries the piston |
| `side` | "above" or "below" | "above" | of the piston |
| `r` | number | required | just inside the bore |
| `crown` | number | required | the piston's top above its pin; for the room below, its underside. Without a crank: the s of that face while the part is at 0 |
| `top` | s | required above | the underside of the head |
| `bottom` | s | required below | the inside of the lower cover |
| `valve` | follower link with slide | this or states | a steam engine: what fills the room follows from the valve |
| `by` | quantity name | always | shown while this is above 0. Without a crank: required, the states are read from it |
| `clip` | cut layer | none | the cylinder's |
| `states` | [[crank degrees, what, 0..1], ...], rising | this or valve | without a crank: values of `by` from 0 to 1. What: none, air, mixture, squeezed, fire, burnt, steam (fresh), spent (steam that has done its work); then how dense. Colour and density change smoothly from one to the next |

```json
{"type": "charge", "link": "piston", "r": 2.48, "crown": 1.46, "top": 17, "clip": "block", "states": [[0, "mixture", 0.25], [335, "squeezed", 0.95], [360, "fire", 1], [520, "burnt", 0.5]]}
```

### shape: pool (water in a tank of a machine that lies down)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "pool" | required |  |
| `name` | text | partid-N |  |
| `outer` | wall name or radius | required | the tank's outside |
| `inner` | wall name or radius | 0 | what stands in its middle: the hull, a tube |
| `from` | s | required |  |
| `to` | s | required |  |
| `by` | quantity name | required | how full: 0 empty, 1 full; the surface stays level |
| `liquid` | water, oil, petrol... | "water" |  |
| `low` | height above the axis | the tank's bottom | the surface when empty |
| `high` | height above the axis | the tank's top | the surface when full |

```json
{"type": "pool", "outer": "tankOut", "inner": "hullEnd", "from": 1.2, "to": 7, "by": "water"}
```

### shape: spark

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "spark" | required |  |
| `name` | text | partid-N |  |
| `at` | point [r, s, phi]; r may be a radius spec | required | between the plug's points |
| `size` | number | required | radius of the star |
| `by` | quantity name | required | a cycle quantity that is 1 while it fires |

```json
{"type": "spark", "at": [0, 16.8, 0], "size": 0.95, "by": "spark"}
```

### shape: ring

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "ring" | required |  |
| `name` | text | partid-N |  |
| `r` | radius: number, {wall, add} or {between, f, add} | required |  |
| `s` | number | required |  |
| `thickness` | number | required |  |
| `material` | material or role | required |  |
| `clip` | cut layer | none |  |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |
| `about` | axis name | the main axis | stands still on this axis: every r, s and phi is then measured about it. Never together with a `spool` that has an axis (that shape turns, and its place comes with the spool) or with `rides` |
| `rides` | slider link, its ".rod", or follower link | none | moves with the piston (s = 0 is its pin), the rod (its axis is the crank's, r and phi from the crankpin, phi 0 toward the piston) or the valve (as it stands when shut) |

```json
{"type": "ring", "r": 3.45, "s": 0.05, "thickness": 0.14, "material": "plastic-black"}
```

### shape: box

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "box" | required |  |
| `name` | text | partid-N |  |
| `at` | point [r, s, phi]; r may be a radius spec | required |  |
| `size` | [round, along, out] | required | sideways round the axis, along it, out from it. A switch 1.6 long, 0.9 broad and 0.6 proud of its wall: [0.9, 1.6, 0.6], whatever its phi |
| `tilt` | -180..180 | 0 |  |
| `turn` | -180..180 | 0 |  |
| `offset` | number | 0 | moved out, away from the axis, after its tilt and turn; below 0 inward |
| `material` | material or role | required |  |
| `clip` | cut layer | none |  |
| `anchor` | "centre" or "base" | "centre" | centre: `at` is the middle of the shape; base: the shape starts at `at` and runs along its axis (feet, posts) |
| `spool` | spool name | none | turns with that spool |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |
| `about` | axis name | the main axis | stands still on this axis: every r, s and phi is then measured about it. Never together with a `spool` that has an axis (that shape turns, and its place comes with the spool) or with `rides` |
| `rides` | slider link, its ".rod", or follower link | none | moves with the piston (s = 0 is its pin), the rod (its axis is the crank's, r and phi from the crankpin, phi 0 toward the piston) or the valve (as it stands when shut) |

```json
{"type": "box", "at": [7.2, 6.3, 79], "size": [0.6, 1.4, 1.9], "tilt": -6, "material": "plastic-white"}
```

### shape: cylinder and cone

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "cylinder" or "cone" | required |  |
| `name` | text | partid-N |  |
| `at` | point [r, s, phi]; r may be a radius spec | required |  |
| `radius` | number or [bottom, top] | required |  |
| `length` | number | required |  |
| `sides` | 3.. | 16 |  |
| `axis` | "axial", "radial" or "round" | "axial" | round: along the circle round the axis. A short one at phi 60 to 90, or -90, is a disc whose face looks at the reader: a dial, a wheel, a battery seen end on |
| `tilt` | -180..180 | 0 |  |
| `turn` | -180..180 | 0 |  |
| `offset` | number | 0 | moved out, away from the axis, after its tilt and turn; below 0 inward |
| `material` | material or role | required |  |
| `clip` | cut layer | none |  |
| `anchor` | "centre" or "base" | "centre" | centre: `at` is the middle of the shape; base: the shape starts at `at` and runs along its axis (feet, posts) |
| `spool` | spool name | none | turns with that spool |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |
| `about` | axis name | the main axis | stands still on this axis: every r, s and phi is then measured about it. Never together with a `spool` that has an axis (that shape turns, and its place comes with the spool) or with `rides` |
| `rides` | slider link, its ".rod", or follower link | none | moves with the piston (s = 0 is its pin), the rod (its axis is the crank's, r and phi from the crankpin, phi 0 toward the piston) or the valve (as it stands when shut) |

```json
{"type": "cylinder", "at": [9.6, 2.9, -90], "radius": 1.9, "length": 0.5, "axis": "radial", "material": "casing"}
```

### shape: sphere

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "sphere" | required |  |
| `name` | text | partid-N |  |
| `at` | point [r, s, phi]; r may be a radius spec | required |  |
| `radius` | number | required |  |
| `sides` | 3.. | 12 |  |
| `tilt` | -180..180 | 0 |  |
| `turn` | -180..180 | 0 |  |
| `offset` | number | 0 | moved out, away from the axis, after its tilt and turn; below 0 inward |
| `material` | material or role | required |  |
| `clip` | cut layer | none |  |
| `spool` | spool name | none | turns with that spool |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |
| `about` | axis name | the main axis | stands still on this axis: every r, s and phi is then measured about it. Never together with a `spool` that has an axis (that shape turns, and its place comes with the spool) or with `rides` |
| `rides` | slider link, its ".rod", or follower link | none | moves with the piston (s = 0 is its pin), the rod (its axis is the crank's, r and phi from the crankpin, phi 0 toward the piston) or the valve (as it stands when shut) |

```json
{"type": "sphere", "at": [0, 0.4, 0], "radius": 0.3, "material": "polished"}
```

### shape: flame

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "flame" | required |  |
| `name` | text | partid-N |  |
| `s` | number | required |  |
| `r` | number | required |  |
| `count` | 1..80 | required | tongues round |
| `outer` | [width, depth, length] | required |  |
| `inner` | [width, depth, length] | required |  |
| `phase` | number | 0.5 |  |
| `by` | quantity name | glow.by | size follows it |

```json
{"type": "flame", "s": 20, "r": 5, "count": 18, "outer": [0.6, 0.4, 3], "inner": [0.3, 0.2, 2], "by": "fuel"}
```

### shape: spray

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "spray" | required |  |
| `name` | text | partid-N |  |
| `s` | number | required |  |
| `r` | number | required |  |
| `count` | 1..80 | required |  |
| `radius` | number | required |  |
| `length` | number | required |  |
| `phase` | number | 0.5 |  |
| `by` | quantity name | glow.by |  |

```json
{"type": "spray", "s": 19.5, "r": 5, "count": 18, "radius": 0.2, "length": 1.2, "by": "fuel"}
```

### shape: contents (liquid and loose pieces)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "contents" | required |  |
| `name` | text | partid-N |  |
| `wall` | wall name | required | the inside of the jar or tank; the liquid fills up to it |
| `from` | s | required | the bottom of the liquid |
| `level` | s, or {by, from, to} | required | the surface; with by it follows a quantity (0 at from .. 1 at to): filling or draining |
| `liquid` | water, milk, juice, smoothie, soup, oil, petrol, coffee, blood, blood-blue, lava, none | water | its colour; none: only pieces |
| `motion` | still, vortex, circulate, boil, drain, or a list of them | still | vortex: stirred round, only it dips the surface; circulate: streaks up the wall and down the middle, the surface flat; boil: bubbles form on the bottom, rise and grow, the surface roughens, steam above |
| `by` | quantity name | required unless still or drain | how hard it moves (0..1) |
| `reverse` | true | false | circulate the other way: up the middle (heated from below) |
| `bubbles` | quantity name | by | how hard it boils, when that differs from by (a kettle simmers before it boils) |
| `warm` | quantity name | none | how warm it is: the liquid takes a warm tint |
| `layer` | cut layer | none | the jar's layer, so the cut opens the liquid too |
| `gap` | number | 2% of the radius | kept off the wall |
| `loose` | a reason, 3 words or more | none | allowed, and needed by none: a liquid lies in its vessel |
| `pieces` | object | none | loose pieces carried by the motion |

```json
{"type": "contents", "wall": "jarIn", "from": 12.25, "level": 24.5, "liquid": "smoothie", "motion": "vortex", "by": "speed", "layer": "jar", "pieces": {"kind": "fruit", "count": 26, "chop": "chop"}}
```

### contents.level that moves

| key | type and range | default | meaning |
|---|---|---|---|
| `by` | quantity name | required | 0 empty .. 1 full |
| `from` | s | required | level at 0 |
| `to` | s | required | level at 1 |

```json
{"by": "fill", "from": 2, "to": 8}
```

### contents.pieces

| key | type and range | default | meaning |
|---|---|---|---|
| `kind` | ice, fruit, berries, beans, grains, nuts | required |  |
| `count` | 1..200 | 24 |  |
| `size` | number | about 8% of the jar radius | piece size |
| `chop` | quantity name | none | as it rises the pieces get smaller (0 whole .. 1 fine) |

```json
{"kind": "ice", "count": 12, "size": 0.6}
```

### shape: knife (flat blades bent up or down)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "knife" | required |  |
| `name` | text | partid-N |  |
| `at` | s | required | height of the hub |
| `count` | 1..12 | required | blades |
| `length` | number | required | tip radius |
| `chord` | number | required | blade width |
| `thickness` | number | required |  |
| `hub` | number | 12% of length | where the blades start |
| `dihedral` | list of degrees -70..70 | [0] | each blade bent up (+) or down (-), in turn |
| `pitch` | degrees -70..70 | 0 | twist about the blade's own line |
| `phase` | degrees | 0 |  |
| `material` | material or role | required |  |
| `spool` | spool name | none |  |
| `clip` | cut layer | none |  |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |

```json
{"type": "knife", "at": 12.65, "count": 4, "length": 2.9, "chord": 0.6, "thickness": 0.07, "dihedral": [24, -16], "pitch": 14, "material": "polished", "spool": "rotor"}
```

### shape: toothed (a coupling or gear-like ring across the axis)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "toothed" | required |  |
| `name` | text | partid-N |  |
| `s` | number | required | middle of its thickness |
| `r` | number | required | radius to the tooth tips |
| `inner` | number | none | a hole in the middle |
| `teeth` | 3..120 | required |  |
| `depth` | less than r | required | tooth depth |
| `thickness` | number | required | along the axis |
| `lobed` | true | false | rounded lobes instead of square teeth |
| `material` | material or role | required |  |
| `spool` | spool name | none |  |
| `clip` | cut layer | none |  |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |
| `about` | axis name | the main axis | stands still on this axis: every r, s and phi is then measured about it. Never together with a `spool` that has an axis (that shape turns, and its place comes with the spool) or with `rides` |
| `rides` | slider link, its ".rod", or follower link | none | moves with the piston (s = 0 is its pin), the rod (its axis is the crank's, r and phi from the crankpin, phi 0 toward the piston) or the valve (as it stands when shut) |

```json
{"type": "toothed", "s": 10.7, "r": 1.15, "inner": 0.25, "teeth": 8, "depth": 0.35, "thickness": 0.55, "material": "plastic-black", "spool": "rotor"}
```

### shape: knob

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "knob" | required |  |
| `name` | text | partid-N |  |
| `at` | point [r, s, phi]; r may be a radius spec | required | its centre: half of its length lies on each side of it, so r = the wall's radius + half the length, less a little |
| `radius` | number | required |  |
| `length` | number | required |  |
| `notches` | 0..60 | 0 | grip notches round its side |
| `axis` | "radial", "axial" or "round" | "radial" | radial: sticks straight out of the body |
| `pointer` | false | true | the ridge that shows its setting |
| `tilt` | -180..180 | 0 |  |
| `turn` | -180..180 | 0 |  |
| `offset` | number | 0 | moved out, away from the axis, after its tilt and turn; below 0 inward |
| `material` | material or role | required |  |
| `clip` | cut layer | none |  |
| `spool` | spool name | none |  |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |

```json
{"type": "knob", "at": [5.15, 4.6, -28], "radius": 1.05, "length": 0.8, "notches": 12, "material": "plastic-white"}
```

### shape: spout (a pouring lip)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "spout" | required |  |
| `name` | text | partid-N |  |
| `at` | point [r, s, phi]; r may be a radius spec | required | on the rim |
| `length` | number | required | how far it sticks out |
| `width` | number | required |  |
| `tilt` | -180..180 | 0 | lift it up |
| `turn` | -180..180 | 0 |  |
| `offset` | number | 0 | moved out, away from the axis, after its tilt and turn; below 0 inward |
| `material` | material or role | required |  |
| `clip` | cut layer | none |  |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |

```json
{"type": "spout", "at": [5.5, 31, -110], "length": 1.3, "width": 1.6, "tilt": 25, "material": "glass"}
```

### shape: handle (follows a path)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "handle" | required |  |
| `name` | text | partid-N |  |
| `path` | 2 or more points [r, s, phi] | required | from where it leaves the body to where it joins it |
| `width` | number | required | across |
| `depth` | number | width | the other way across (an oval grip) |
| `material` | material or role | required |  |
| `clip` | cut layer | none |  |
| `with` | layer | none | taken away whole when that layer's cut reaches it (it sits on that wall) |
| `loose` | a reason, 3 words or more | none | only for a thing that really is apart (a lid shown lifted off); everything else must touch the machine |

```json
{"type": "handle", "path": [[5.1, 27.5, 90], [7.9, 24, 90], [7.8, 18, 90], [4.4, 14.4, 90]], "width": 1.0, "depth": 0.75, "material": "plastic-black"}
```

### radius as {wall, add}

| key | type and range | default | meaning |
|---|---|---|---|
| `wall` | wall name | required |  |
| `add` | number | 0 | added to the wall's radius at that s |

```json
{"wall": "hub", "add": -0.02}
```

### radius as {between, f, add}

| key | type and range | default | meaning |
|---|---|---|---|
| `between` | [wall, wall] | required |  |
| `f` | 0..1 | required | fraction of the way across |
| `add` | number | 0 |  |

```json
{"between": ["hub", "tip"], "f": 0.5}
```

### flows[] through a passage

| key | type and range | default | meaning |
|---|---|---|---|
| `id` | text | required |  |
| `kind` | cold, gas, hot, liquid, electric, oil, petrol, smoke, powder, steam, light, blood-red, blood-blue | required |  |
| `rate` | quantity name | required | how many and how fast |
| `from` | s | required | where it comes in |
| `to` | s | required | where it leaves; lower than from for the other way, or down |
| `count` | 16..400 | 120 | streaks |
| `entry` | 0..1 | 1 | share that enters from outside |
| `speed` | table [[s, v], ...] or one number 0.05..10 | 1 | bunching where slow |
| `inner` | table | required | inner radius |
| `outer` | table | required | outer radius |
| `heat` | object | none | a gas warming along the way |
| `parts` | list | none | parts that own or strengthen it |

```json
{"id": "air", "kind": "gas", "rate": "flow", "from": -2.5, "to": 25.5, "inner": [[-4, 0.2], [28, 0.25]], "outer": [[-4, 4.3], [26, 1.6]]}
```

### flows[] along a line

| key | type and range | default | meaning |
|---|---|---|---|
| `id` | text | required |  |
| `kind` | the same kinds | required | electric for a circuit or a nerve, light for rays, smoke for burnt gas (grey), powder for ground coffee, flour or dust (brown) |
| `rate` | quantity name | required |  |
| `path` | list of 2 or more points [r, s, phi] | required | the wire or pipe |
| `count` | 4..400 | 40 | streaks |
| `speed` | number 0.05..10 | 1 | how fast along the line |
| `parts` | list | none |  |
| `spread` | number, 0 or more | 0 | streaks side by side this far to either side of the line: for a wide pipe |
| `sharp` | true | true for light in a file with `space` | a ray breaks at the corners of its path, as at a mirror, and is straight between them |

```json
{"id": "power", "kind": "electric", "rate": "power", "path": [[16, 2.5, 88], [8.6, 6.2, 80], [1.4, 4.2, 40]]}
```

### flows[].heat

| key | type and range | default | meaning |
|---|---|---|---|
| `by` | quantity name | required |  |
| `along` | table [[s, 0..1], ...] | required | how hot along the way |

```json
{"by": "heat", "along": [[-4, 0], [16, 1]]}
```

### flows[].parts[]

| key | type and range | default | meaning |
|---|---|---|---|
| `part` | part id | required |  |
| `from` | s | whole flow | strengthen only this stretch |
| `to` | s | whole flow |  |

```json
{"part": "fan"}
```

### labels[]

| key | type and range | default | meaning |
|---|---|---|---|
| `part` | part id | required |  |
| `text` | 4 words or more; with the name up to 16 | required | what the part does, never a repeat of its name |
| `anchors` | 1 to 6 points [r, s, phi] | found by the build | points on the part, best first (on a part with move: as it lies at rest); any inside the cut wedge are skipped, and with none left the build picks a visible point of the part |
| `slot` | lying: top-1..top-4, right-1, bottom-1, bottom-2; upright: left-1..left-4, right-1..right-4 | chosen by the build | leave out |

```json
{"part": "fan", "text": "Its blades suck air in and push it toward the front.", "anchors": [[2.6, 1.8, -40]]}
```

### names[]

| key | type and range | default | meaning |
|---|---|---|---|
| `part` | part id | required | a part without a label; or a labelled one, then with shape, anchors or fork, for a piece of it |
| `name` | 1 to 3 words | the part's name | the plain, correct name, capital first, no punctuation, no codes; needed for a piece |
| `shape` | name of a shape in the part | the whole part | the piece it points at |
| `anchors` | 1 to 6 points [r, s, phi] | found by the build | instead of shape (one of shape, anchors and fork, never two): points of the piece, the first that shows is used |
| `fork` | 2 or 3 with a shape (a row of blades, an array); or a list of 2 or 3 points or shape names | one line | a line to each of so many like pieces, from one point at the text |

```json
{"part": "compressor", "shape": "compStators", "fork": 2, "name": "Stator vanes"}
```

### steps[]

| key | type and range | default | meaning |
|---|---|---|---|
| `name` | 1 to 2 words | required | under the thumbnail; with six steps beside a strip or a row only one short word fits (about 8 letters) |
| `caption` | one sentence, up to 20 words | required | follows from the step before |
| `zone` | list of part ids | required | what the step is about; the rest ghosts |
| `camera` | [turn -12..22, tilt -5..5] degrees | [0, 0] | a small nudge (turn -22..12 with the face at the end) |
| `pan` | s, up to a fifth of the length | 0 | move the view along the axis |
| `cut` | {layer: [from, to]} | none | open a layer wider |
| `play` | [from, to], or one moment | none | with `space`: the stretch of the clock (0 to 1) this step shows again and again, or the moment it rests at |
| `flows` | list | none | flows shown in this step |
| `marks` | list | none | red force and motion marks |
| `mark` | in, squeeze, heat, turn, out | inferred | the key mark of the automatic thumbnail |
| `lens` | object or "previous" | the build's own close-up of the zone | usually only a caption: the build chooses the view |
| `thumb` | flat picture (view about 102 by 52) | drawn by the build | your own thumbnail |
| `hold` | {quantity or drive: value} | none | the step's moment: these quantities are held while it shows (until the reader moves the control); events are looked at afresh |
| `crank` | [from, to] crank degrees | none | the stretch of the turn this step tells: the crank goes through it slowly, rests, and comes round again quickly |
| `sweep` | {of, from, to, seconds} | none | a quantity that goes from one value to the other while the step shows, rests, and does it again: a tank that fills |
| `moment` | crank degrees inside crank | the middle | the angle the thumbnail, the close-up check and the still page (reduced motion) show |

```json
{"name": "Heat", "caption": "The air rushes over a coil of wire that electricity makes glowing hot.", "zone": ["heater"], "flows": [{"flow": "air", "from": 7, "to": 17}], "lens": {"look": ["heater"], "recipe": "whole", "caption": "Glowing coil warming the air"}}
```

### steps[].sweep

| key | type and range | default | meaning |
|---|---|---|---|
| `of` | quantity name | required | not one that the step holds |
| `from` | number | required |  |
| `to` | number | required |  |
| `seconds` | 1..12 | 4 | how long it takes |

```json
{"of": "water", "from": 0, "to": 1, "seconds": 5}
```

### steps[].flows[]

| key | type and range | default | meaning |
|---|---|---|---|
| `flow` | flow id | required |  |
| `from` | s, or the length along a line | whole flow |  |
| `to` | the same | whole flow |  |

```json
{"flow": "air", "from": 1, "to": 7}
```

### steps[].marks[] turn

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "turn" | required |  |
| `r` | number | required |  |
| `s` | number | required |  |
| `from` | degrees | required |  |
| `to` | degrees | required |  |
| `by` | quantity name | always | while this is above 0 |
| `about` | axis name | the main axis | r, s and the degrees are then its own |

```json
{"type": "turn", "r": 4, "s": 1.8, "from": -40, "to": -150}
```

### steps[].marks[] push

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "push" | required |  |
| `from` | point | required |  |
| `to` | point | required |  |
| `by` | quantity name | always | while this is above 0 |

```json
{"type": "push", "from": [0, 30, 0], "to": [0, 24, 0]}
```

### steps[].lens in words (use this)

| key | type and range | default | meaning |
|---|---|---|---|
| `look` | list of part ids or shape names | the step's zone | what the close-up is about; name a small shape (a plug) to look at it alone |
| `caption` | up to 6 words | "The <part>, close up" | its first words hold the name of a part or shape it shows |
| `recipe` | section, rotor, inside, whole | section | rotor: a rotor from the front quarter; inside: the housing cut open, the element whole; whole: from outside |
| `from` | side, front, back, front-quarter, back-quarter, above, below | side | where the eye is |
| `section` | true or false | chosen by the build | without `recipe`: a half section, or whole |
| `zoom` | 0.3..4 | 1 | closer above 1 |
| `spot` | part, shape or point | chosen | where its line ends |
| `hide` | list of part ids or shape names | none | left out |
| `marks` | list of lens marks | none |  |

```json
{"look": ["fan"], "recipe": "rotor", "caption": "Fan blades pulling air in"}
```

### steps[].lens with only a caption (the usual form)

| key | type and range | default | meaning |
|---|---|---|---|
| `caption` | up to 6 words | "The <part>, close up" |  |
| `hide` | list of names | none | left out |
| `recipe` | section, rotor, inside, whole | chosen by the build | limit the build's search |
| `from` | side, front, back, front-quarter, back-quarter, above, below | chosen | where the eye is |
| `spot` | part, shape or point | chosen | where its line ends |
| `zoom` | 0.3..4 | 1 | closer above 1 |
| `marks` | list of lens marks | placed by the build | a turn arrow, a swirl or the flow |

```json
{"caption": "The toothed coupling"}
```

### quantity: latch

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "latch" | required |  |
| `of` | quantity name | required | follows it up, never down: chopped food stays chopped, toast stays brown; an event may set it back |

```json
{"type": "latch", "of": "chopNow"}
```

### steps[].lens borrowed

| key | type and range | default | meaning |
|---|---|---|---|
| `same` | step number from 1 | required | use that step's close-up |
| `caption` | up to 6 words | that step's |  |

```json
{"same": 2, "caption": "The same motor, faster"}
```

### steps[].lens by hand (advanced)

| key | type and range | default | meaning |
|---|---|---|---|
| `eye` | point | required | where the eye is |
| `at` | point | required | where it looks |
| `fov` | degrees 5..90 | required |  |
| `spot` | point | required | where the leader meets the drawing |
| `caption` | up to 6 words | required |  |
| `show` | list | required | what the lens draws |
| `marks` | list | none |  |
| `line` | "spot" | any part of the step | the magnifier's line ends at the spot and nowhere else |

```json
{"eye": [10, -5, -30], "at": [2.4, 1.8, -48], "fov": 46, "spot": [2.6, 1.8, -45], "caption": "Fan blades", "show": [{"use": "fan"}]}
```

### lens.show[]

| key | type and range | default | meaning |
|---|---|---|---|
| `use` | part id or shape name | required |  |
| `section` | true | false | a half section of a turned shape |
| `clip` | true | false | blade rows cut by the section plane |
| `at` | list of s | all rows | only those rows |
| `only` | list of indices | all | only those copies |

```json
{"use": "motor", "section": true}
```

### lens marks: turn

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "turn" | required |  |
| `r` | number | required |  |
| `s` | number | required |  |
| `from` | degrees | required |  |
| `to` | degrees | required |  |
| `spool` | spool name | none | turns with it |

```json
{"type": "turn", "r": 3.9, "s": 1.8, "from": 0, "to": -360, "spool": "fan"}
```

### lens marks: flow

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "flow" | required |  |
| `kind` | cold, hot, liquid, petrol, steam, light, blood-red, blood-blue, smoke, powder or move | required | move: a red track of a moving part |
| `points` | list of points | required |  |
| `dots` | number | 3 |  |
| `pack` | number | 1 |  |
| `arrow` | true | false |  |
| `rate` | quantity name | running |  |
| `delay` | number | 0 |  |
| `grade` | number | 0 |  |

```json
{"type": "flow", "kind": "hot", "points": [[3, 9, -60], [3, 15, -60]], "dots": 4, "arrow": true, "rate": "flow"}
```

### lens (top level)

| key | type and range | default | meaning |
|---|---|---|---|
| `opening` | {step, caption} | step 1 | the close-up on the opening page |
| `off` | {step, caption} | step 1 | the close-up while switched off |
| `openCaption` | refused |  | old form; use opening |
| `offCaption` | refused |  | old form; use off |
| `offView` | refused |  | old form; use off |

```json
{"opening": {"step": 2, "caption": "The motor, close up"}, "off": {"step": 2, "caption": "The motor, switched off"}}
```

### lens.opening and lens.off

| key | type and range | default | meaning |
|---|---|---|---|
| `step` | step number from 1 | 1 |  |
| `caption` | up to 6 words | that step's |  |

```json
{"step": 2, "caption": "The motor, close up"}
```

### boxes[]

| key | type and range | default | meaning |
|---|---|---|---|
| `title` | up to 4 words, about 20 letters | required | one line, measured by its width |
| `kind` | related object, another use, kinds, strip, row | required | strip and row have keys of their own, see below |
| `part` | part id | none | draws a leader to it |
| `anchors` | points | required with part | where the leader meets the part |
| `captions` | 1 or 2 texts of up to 14 words (kinds: up to 3, each may open with **Name:**) | required |  |
| `bookPicture` | book picture | required | the thing the box is about |
| `picture` | scene | none | older: the same subject as a scene; required with "sidePictures": "scene" |
| `sources` | 1 to 3 | required |  |

```json
{"title": "Hotter cousin", "kind": "related object", "captions": ["A heat gun works the same way, but it can soften old paint."], "bookPicture": {...}, "sources": [{...}]}
```

### boxes[1] as a strip or a row

| key | type and range | default | meaning |
|---|---|---|---|
| `title` | up to 6 words, one line | required |  |
| `kind` | strip or row | required | only the second box can be one |
| `bookPicture` | book picture | strip | strip: the one thing its frames share, as it is in the first frame; props that change have an "id". row: only the view (turn, tilt, fov, height, ground) |
| `frames` | 2 to 4 frames | required | left to right |
| `numbered` | true or false | false | strip: a number before each caption, when the order is the point |
| `toScale` | true or false | true | row: false fits each thing to its own frame, and the page says "not to scale" |
| `part` | part id | none | draws a leader to it |
| `anchors` | points | required with part | where the leader meets the part |
| `sources` | 1 to 3 | required |  |

```json
{"title": "Why the disc clicks", "kind": "strip", "bookPicture": {"items": [{"id": "disc", "prop": "snapDisc", "bend": -1}]}, "frames": [{"caption": "**Cold:** two metals in one shallow dome."}, {"caption": "**Snap!** Heat flips it over.", "change": {"disc": {"bend": 1, "hot": 1}}}], "sources": [{...}]}
```

### boxes[].frames[] of a strip

| key | type and range | default | meaning |
|---|---|---|---|
| `caption` | up to 12 words, 3 lines | required | may open with **Lead:** |
| `change` | {id: {key: value}} | none | what differs from the shared drawing: any key of that prop, or at, turn, tip, scale |
| `add` | list of props | none | things only this frame has, such as an arrow |
| `remove` | list of ids | none | things this frame has not |
| `notes` | 1 or 2 captions in the picture | none | as in a book picture |
| `step` | step number from 1 | none | clicking the frame shows that step in the drawing |
| `drive` | 0..1 | none | clicking the frame moves the control there |

```json
{"caption": "**Snap!** It flips the other way.", "change": {"disc": {"bend": 1, "hot": 1}}, "step": 6}
```

### boxes[].frames[] of a row

| key | type and range | default | meaning |
|---|---|---|---|
| `caption` | up to 12 words, 3 lines | required | may open with **Name:** |
| `items` | list of props | required | one of the kinds |
| `notes` | 1 or 2 captions in the picture | none |  |

```json
{"caption": "**Turboprop:** its turbine turns a propeller.", "items": [{"prop": "turboprop"}]}
```

### credits[]

| key | type and range | default | meaning |
|---|---|---|---|
| `name` | text, up to 16 words | required | the work and who made it |
| `url` | https address | required | where it stands |
| `licence` | text, up to 12 words | required | the licence's name |
| `what` | text, up to 20 words | required | what was taken from it, without a full stop |

```json
{"name": "Open Bone Library", "url": "https://example.org/bones", "licence": "CC BY 4.0", "what": "The outline of the kneecap"}
```

### a source

| key | type and range | default | meaning |
|---|---|---|---|
| `name` | text, up to 12 words | required | site and page |
| `url` | https address | required |  |
| `quote` | text, or a list of separate excerpts; up to 80 words in all | required | the words on that page that support yours, each one unbroken stretch (no ellipsis joins) |

```json
{"name": "Patent US 4229981, hammer drill", "url": "https://patents.google.com/patent/US4229981A/en", "quote": "drops off the tooth corners to deliver a hammer blow"}
```

### a book picture (pen and wash, on bare paper)

| key | type and range | default | meaning |
|---|---|---|---|
| `items` | list of props | required | one thing, or a tight group; no setting: nothing stands behind it |
| `height` | 60..150 px | the largest that fits, up to 108 in a box, 112 on the card | leave it out unless something else must fit; the width is the box's own: 214 or 242 px |
| `turn` | -90..90 degrees | -30 |  |
| `tilt` | 3..45 degrees | 15 |  |
| `fov` | 8..45 degrees | 18 |  |
| `fit` | 0.4..1 | 0.955 | how much of the picture the things fill |
| `zoom` | 0.5..3 | 1 |  |
| `shift` | [right, up] | [0, 0] | in half pictures; makes room for a caption |
| `ground` | shadow or none | shadow | a soft wash where things touch the ground; none for things in the air |
| `shade` | 0..1 | 0.42 | its strength |
| `patch` | {color, size: [across, deep], at: [x, z], water} | none | a patch of ground painted under the things, in metres |
| `notes` | 1 to 3 captions | none | a few words in the white of the picture, each with a hairline to its part |

```json
{"turn": -20, "tilt": 13, "items": [{"prop": "blender", "at": [-0.19, 0]}, {"prop": "carrot", "at": [0.1, 0.12]}]}
```

### book picture: notes[]

| key | type and range | default | meaning |
|---|---|---|---|
| `text` | up to 3 words a line, 2 lines (\n) | required |  |
| `at` | [x, y] in page px from the picture's top left | required | the text's own top left corner |
| `align` | left or right | left | right: at is the top right corner |
| `to` | [x, height, z] in metres | none | the point its hairline runs to |

```json
{"text": "Fan air", "at": [174, 98], "to": [1.35, -0.28, 0.45]}
```

### book picture: patch

| key | type and range | default | meaning |
|---|---|---|---|
| `color` | colour | required |  |
| `size` | [across, deep] in metres | required | half widths |
| `at` | [x, z] | under the middle |  |
| `water` | true | false | with streaks of light |

```json
{"color": "leaf", "size": [2, 1.2]}
```

### a scene (the older side picture)

| key | type and range | default | meaning |
|---|---|---|---|
| `set` | setting (see Settings) | "studio" | where it happens |
| `items` | list of props | required | what is there |
| `height` | 60..150 px | 108 in a box, 112 on the card | the book picture's height counts when there are both |
| `turn` | -90..90 degrees | -30 | the viewer walks round to the left (negative) or right |
| `tilt` | 3..45 degrees | 15 | from how high above |
| `fov` | 8..45 degrees | 24 | small: flat and calm; large: strong perspective |
| `place` | object | none | colours of the setting |
| `sky` | day, dusk, night, snow, hot | the setting's |  |
| `clouds` | 0..1 | 1 |  |
| `fit` | 0.4..1 | 0.9 | how much of the picture the props fill |
| `zoom` | 0.5..3 | 1 | closer, props may run out of the picture |
| `shift` | [right, up] | [0, 0] | in half pictures |

```json
{"set": "counter", "turn": -20, "items": [{"prop": "blender", "at": [-0.17, 0]}, {"prop": "mug", "at": [0.1, 0.1]}]}
```

### scene.place

| key | type and range | default | meaning |
|---|---|---|---|
| `color` | colour | the setting's | of the counter, table, rug or floor |
| `wall` | colour | the setting's |  |
| `rug` | true or false | true | room only |
| `window` | true or false | true | room only |
| `windowAt` | metres | -1.5 | along the wall |
| `tiles` | true or false | false | a tiled wall, room only |

```json
{"wall": "cream", "rug": false}
```

### scene.items[]

| key | type and range | default | meaning |
|---|---|---|---|
| `prop` | prop name (reference/library.md) | required |  |
| `at` | [x, z] or [x, height, z] in metres | [0, 0] | the middle of its foot: x to the right, z toward the reader, height from the table or ground |
| `turn` | degrees | 0 | 0 faces the reader |
| `tip` | [forward, sideways] degrees | none |  |
| `scale` | 0.05..20 | 1 | props have their true size |
| `floor` | true or false | false | stands on the floor below the table |
| `solids` | list | none | only for the prop "made" |

```json
{"prop": "person", "at": [0.3, -0.6], "floor": true, "pose": "hold", "hat": "chef", "apron": "white"}
```

### made.solids[]

| key | type and range | default | meaning |
|---|---|---|---|
| `shape` | box, cylinder, ball, ring, turned, limb, plate | required |  |
| `size` | box [w, h, d]; cylinder [radius, height, top radius]; ball [radius across, up, deep]; ring [radius, thickness] | by shape | a ring stands up and faces the reader; rot [90, 0, 0] lays it flat |
| `profile` | list of [radius, height] | turned | from the bottom up |
| `points` | list of [x, y, z] | limb | a rounded rod through them |
| `radii` | list | limb | one at each point |
| `outline` | list of [x, y] | plate |  |
| `thickness` | number | plate |  |
| `smooth` | true or false | false | turned, plate: a curve through the points |
| `at` | [x, height, z] | [0, 0, 0] | the middle (cylinder, turned: the foot; plate: its [0, 0]) |
| `rot` | [x, y, z] degrees | none |  |
| `color` | colour | grey |  |
| `color2` | colour | none | for a pattern |
| `surface` | matte, cloth, satin, gloss, metal, chrome, glass, glow | satin |  |
| `pattern` | wood, boards, tiles, brick, grass, stripes, checks, plaster | none |  |
| `patternSize` | metres | 1 |  |
| `round` | metres | a little | box: how round its edges are |

```json
{"shape": "cylinder", "size": [0.05, 0.12], "at": [0, 0, 0], "color": "red", "surface": "gloss"}
```

### steps[].thumb (a flat picture of pieces)

| key | type and range | default | meaning |
|---|---|---|---|
| `view` | [x, y, width, height] | required | about [0, 0, 102, 52] |
| `items` | list of flat pieces | required | only here; boxes and facts take props |

```json
{"view": [0, 0, 102, 52], "items": [{"piece": "house", "x": 60, "y": 48, "size": 40}]}
```

### facts[]

| key | type and range | default | meaning |
|---|---|---|---|
| `part` | part id | none | the card shows it when that part is picked |
| `kind` | fun or info | fun | fun: a story with a surprise ('Did you know?'); info: useful to know ('Good to know') |
| `text` | one sentence, up to 18 words | required | true, sourced, and new to an adult |
| `bookPicture` | book picture | required | shows what the sentence tells |
| `picture` | scene | none | older: the same subject as a scene; required with "sidePictures": "scene" |
| `source` | source | required | its name fits on one line |

```json
{"part": "fan", "text": "Some owners of early vacuum cleaners dried their hair with the air blowing out of the back.", "bookPicture": {...}, "source": {...}}
```

### solid: box (a box, hollow with a wall)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "box" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | its middle |
| `size` | [x, y, z] | required | how wide, how high, how deep, before `spin` |
| `round` | number | 0 | radius of the edges that run along `toward` |
| `wall` | number | solid | thickness of its walls: hollow then |
| `open` | a side, or a list | none | sides without a wall: "up" for a box without a lid |
| `holes` | list of {side, at, radius} or {side, at, size} | none | with a wall: in its sides; `at` is a point in space, `size` two numbers along the other two directions. Solid: drilled, {from, to, radius} |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "box", "name": "case", "at": [0, 0, 0], "size": [7, 9, 14], "wall": 0.4, "round": 0.8, "holes": [{"side": "left", "at": [0, 0, 0], "radius": 2.7}], "cut": "case", "material": "black"}
```

### solid: plan (an outline with a depth)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "plan" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | the outline's [0, 0], in the middle of the depth |
| `outline` | [[u, v], ...] | required | across `toward`: [x, y] for front and back, [z, y] for right and left, [x, z] for up and down; may hold arcs |
| `depth` | number | required |  |
| `holes` | list of outlines, or {at, radius}, {at, size} | none | measured as the outline is; in a hollow one `side` names the end it is in; or drilled across it: {from, to, radius} |
| `round` | number | 0 | radius of all corners |
| `curved` | true | false | points with a third number 1 are passed in a soft curve |
| `bevel` | number | 0 | softened edges |
| `wall` | number | solid | hollow, with walls this thick |
| `open` | a side, or a list | none | ends without a wall |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "plan", "name": "lever", "at": [0, 2, 0], "depth": 0.6, "outline": [[0, 0], [9, 0.6], [9, 1.4], [0, 1]], "round": 0.2, "material": "plastic-red"}
```

### solid: turned (a section turned about a line)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "turned" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | where way 0 lies on its axis |
| `profile` | [[r, way], ...] | required | one half of the section, traced once round: r from the axis, way along `toward` |
| `curved` | true | false | points with a third number 1 are passed in a soft curve |
| `holes` | drilled ones, as in a rod | none |  |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "turned", "name": "barrel", "at": [0, 0, 0], "toward": "left", "profile": [[3, 0], [3.4, 0], [3.4, 6], [3, 6]], "cut": "case", "material": "graphite"}
```

### solid: rod (a round rod, a cone or a straight pipe)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "rod" | required |  |
| `name` | text | partid-N |  |
| `from` | [x, y, z] | required |  |
| `to` | [x, y, z] | required |  |
| `radius` | number or [at from, at to] | required |  |
| `bore` | number | solid | radius of the hole along it |
| `ends` | {from: part id, to: part id}, one or both | none | that end is pinned to a part that moves; a part `pinned` to the rod is driven by it |
| `holes` | list of {from, to, radius} or {from, to, size} | none | drilled from point to point; `size` [wide, high] for a square one, `repeat` {count, step} for a row |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "rod", "name": "pin", "from": [0, 3, -4], "to": [0, 3, 4], "radius": 0.2, "material": "shaft-light"}
```

### solid: tube (a pipe, a wire or a bent rod)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "tube" | required |  |
| `name` | text | partid-N |  |
| `path` | [[x, y, z], ...] | required | its middle line; a point {at: [x, y, z], on: part id} goes with that part |
| `radius` | number | required |  |
| `bore` | number | solid | radius of the hole along it |
| `bend` | number | twice its radius | how wide its corners are rounded |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "tube", "name": "wire", "path": [[0, 0, 0], [0, 2, 0], [3, 2, 0]], "radius": 0.1, "material": "copper"}
```

### solid: lens (an optical lens)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "lens" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | its middle |
| `radius` | number | required |  |
| `edge` | number | required | how thick it is at its rim |
| `front` | number | 0 | how far the face it points with bulges out; below 0 hollowed |
| `back` | number | 0 | the other face |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "lens", "name": "front-lens", "at": [-8, 0, 0], "radius": 3, "edge": 0.3, "front": 0.7, "back": 0.4, "cut": "case", "material": "glass"}
```

### solid: spring (a coil spring)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "spring" | required |  |
| `name` | text | partid-N |  |
| `from` | [x, y, z] | required | one end |
| `to` | [x, y, z] | required | the other |
| `radius` | number | required | of the coil |
| `turns` | number | required |  |
| `wire` | number | required | radius of the wire |
| `ends` | {from: part id, to: part id}, one or both | none | that end goes with a part that moves, the other stays. Its own part has no move |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "spring", "name": "return-spring", "from": [2, 0, 0], "to": [2, 4, 0], "radius": 0.6, "turns": 9, "wire": 0.1, "material": "shaft-light"}
```

### solid: ball (a ball or an egg)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "ball" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | its middle |
| `radius` | number or [x, y, z] | required |  |
| `holes` | drilled ones, as in a rod | none |  |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "ball", "name": "ball", "at": [0, 0, 0], "radius": 0.5, "material": "polished"}
```

### solid: belt (a belt round smooth wheels)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "belt" | required |  |
| `name` | text | partid-N |  |
| `around` | 2 to 6 of {at, radius, on} | required | the wheels, the driving one first: middle, radius, and whose part it is |
| `width` | number | required | along the shafts |
| `thick` | number | an eighth of the smallest radius |  |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "belt", "name": "drive-belt", "toward": "right", "around": [{"at": [0, 0, 0], "radius": 0.6}, {"at": [0, 9, 0], "radius": 1.6}], "width": 0.5, "material": "rubber"}
```

### solid: chain (a chain round toothed wheels; it takes no toward, spin, repeat or mirror)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "chain" | required |  |
| `name` | text | partid-N |  |
| `around` | 2 to 8 names of `gear` solids, or {gear, outside} | required | its wheels, the driving one first; place, radius and teeth come from them. Radii go as the teeth. outside true: a tensioner that presses on it from outside and turns the other way; then in the order in which the chain meets them |
| `width` | number | 1.8 of the thickest wheel | over all; the wheels are thinner than 0.6 of it |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "chain", "name": "chain", "around": ["chainring", "sprocket"], "material": "shaft-dark"}
```

### solid: iris (overlapping blades that leave a round opening)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "iris" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | its middle |
| `radius` | number | required | of the whole ring |
| `opening` | number | required | from the middle to a blade's edge |
| `blades` | 5..12 | required |  |
| `depth` | number | an eighth of its radius | of the whole stack |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "iris", "name": "iris", "at": [0, 0, 0], "radius": 2.4, "opening": 0.8, "blades": 7, "material": "graphite"}
```

### solid: gear (a toothed wheel)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "gear" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | its middle |
| `teeth` | 6..200 | required |  |
| `radius` | number | required | to the middle of the teeth |
| `tooth` | number | by the teeth | how high a tooth is |
| `depth` | number | required | how thick the wheel is |
| `bore` | number | none | radius of the hole in it |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "gear", "name": "wheel", "at": [0, 0, 0], "teeth": 24, "radius": 3, "depth": 0.6, "bore": 0.4, "material": "brass"}
```

### solid: crown (a wheel with teeth on its face)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "crown" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | the middle of its disc |
| `teeth` | 8..200 | required |  |
| `radius` | number | required | to the middle of the ring of teeth, which stand on the side it points to |
| `depth` | number | required | of the disc |
| `tooth` | number | by the teeth | how high a tooth is |
| `width` | number | by the teeth | of the ring of teeth |
| `bore` | number | none | radius of the hole: a large one leaves a rim |
| `both` | true | false | teeth on both faces |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "crown", "name": "big-wheel", "at": [0, 6, 0], "teeth": 40, "radius": 4, "depth": 0.4, "bore": 3.3, "both": true, "material": "steel"}
```

### solid: ring (a ring with teeth on its inside)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "ring" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | its middle |
| `teeth` | 14..200 | required |  |
| `radius` | number | required | to the middle of the teeth. A `gear` runs in it, its middle this radius less its own away; it may lean up to 20 degrees |
| `tooth` | number | by the teeth | how high a tooth is |
| `depth` | number | required | how thick the ring is |
| `rim` | number | by the teeth | radius of its outside |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "ring", "name": "ring-gear", "at": [0, 0, 0], "teeth": 40, "radius": 4, "depth": 0.6, "rim": 4.6, "cut": "case", "material": "brass"}
```

### solid: bevel (a wheel with teeth on a cone, one of a pair whose shafts cross)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "bevel" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | the middle of the circle on which its teeth meet the other's, at their wide end; at a right angle as far from where the shafts cross as the other's radius. Its `toward` points there |
| `teeth` | 6..200 | required |  |
| `radius` | number | required | of that circle |
| `depth` | number | required | of the body behind the teeth |
| `tooth` | number | by the teeth | how high a tooth is at its wide end |
| `width` | number | a third of the cone | how long the teeth are |
| `bore` | number | none | radius of the hole in it |
| `cone` | 5..85 degrees | from the pair's teeth | between its shaft and its teeth; only for a wheel that meshes with none |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "bevel", "name": "big-bevel", "at": [-1.5, 0, 0], "toward": "right", "teeth": 24, "radius": 3, "depth": 0.3, "bore": 0.4, "cone": 63.4, "material": "steel"}
```

### solid: worm (a screw that drives a wheel)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "worm" | required |  |
| `name` | text | partid-N |  |
| `from` | [x, y, z] | required | one end of its thread |
| `to` | [x, y, z] | required | the other |
| `radius` | number | required | to the middle of the thread |
| `turns` | number | required | one turn is as long as a tooth of its wheel is wide; the build says how many |
| `tooth` | number | a third of the radius | how high the thread is |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "worm", "name": "worm", "from": [2, -1, 0], "to": [2, 1, 0], "radius": 0.4, "turns": 4, "material": "shaft-light"}
```

### solid: spiral (a clock spring)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "spiral" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | its middle |
| `inner` | number | required | radius of its shaft |
| `radius` | number | required | out to its wall |
| `turns` | 1.5..24 | required | as you write it; below 0 wound the other way |
| `depth` | number | required | how broad the strip is, along `toward` |
| `thick` | number | by the turns | of the strip |
| `ends` | {from: part id, to: part id}, one or both | none | from: the shaft that winds it, to: what its outer end pulls round; it winds tighter and looser as they turn. Its own part has no move |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "spiral", "name": "mainspring", "at": [0, 0, 0], "toward": "right", "inner": 0.3, "radius": 1.5, "turns": 5, "depth": 2.6, "material": "steel"}
```

### solid: pins (the pins of a drum, set by a tune)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "pins" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | on the drum's line, at the first row |
| `radius` | number | required | of the drum |
| `tall` | number | required | how far a pin stands out |
| `wire` | number | required | radius of a pin |
| `rows` | 1..80 | required | side by side along the drum |
| `step` | number | required | from row to row, along `toward` |
| `tune` | list of rows, 0 to rows - 1 | strewn | which row each pin stands in, evenly round the drum; a list in it: together, null: a rest |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "pins", "name": "pins", "at": [-3, 0, 0], "toward": "right", "radius": 1.2, "tall": 0.25, "wire": 0.05, "rows": 9, "step": 0.7, "tune": [0, 4, 2, null, [5, 7], 3], "material": "steel"}
```

### solid: figures (numbers and capital letters on a face)

| key | type and range | default | meaning |
|---|---|---|---|
| `type` | "solid" | required |  |
| `form` | "figures" | required |  |
| `name` | text | partid-N |  |
| `at` | [x, y, z] | required | a point on the face: the middle of the text, of the dial, or of the first in a row; on a drum the middle of its line |
| `text` | text, or a list of texts and numbers | required | figures, capital letters, - + . : / % ° |
| `size` | number | required | how high a figure is |
| `thick` | number | an eighth of size | how broad its lines are |
| `radius` | number | none | a list: they stand round a circle, the first at the top, on clockwise |
| `angle` | degrees or [from, to] | 360 | how far round; 0 is up: [-135, 135] for a gauge open at its foot |
| `turned` | true | false | each with its head outward; otherwise all stand upright |
| `rim` | true | false | on the outside of a drum of that radius about `toward`, heads along it, the first one facing the reader |
| `step` | [to the right, up] | none | a list in a row: from one to the next |
| `marks` | {every, off, size} | none | with a list: the lines of a scale, `every` 5 parts from one text to the next, beginning `off` from the texts' middles (outward, below 0 inward; in a row upward), the long ones `size` long |
| `toward` | right, left, up, down, front, back or [x, y, z] | by its form | which way its depth, axis or lens points |
| `spin` | degrees | 0 | turned about `toward`, anticlockwise as seen with it pointing at you |
| `cut` | a box of cut.boxes | none | cut where that box is taken away |
| `with` | a box of cut.boxes | none | taken away whole if that box reaches it; of a `repeat` only the copies it reaches |
| `material` | material or role | required |  |
| `repeat` | {count, step} or {count, round, about, angle}, or a list of two; or {scatter, in, round, seed, tumbled} | none | in a row, in a ring round a line through `about`, or `scatter` of them strewn in a room of the size `in` [x, y, z] round the first, `round` when that room is, `tumbled` each its own way |
| `mirror` | "x", "y" or "z" | none | the same again on the other side of 0 |
| `loose` | a reason, 3 words or more | none | only for what really lies apart |
| `pluck` | {by, swing, hinge, soft} | none | each piece of a `repeat` gives way to a pin of `by` and springs back; soft: is lifted and let down |

```json
{"type": "solid", "form": "figures", "name": "numbers", "at": [0, 0, 3.2], "text": [0, 10, 20, 30, 40, 50], "radius": 4.6, "size": 0.9, "material": "black"}
```

<!-- fields:end -->

## What the build looks for, and only tells

These are warnings: the page is built, and one of them may be right as it is. Look at the picture and decide.

- **A drive that is drawn is also seen.** Of every chain, belt and pair of gears the build counts how much of each piece stands clear on the opening page and in each step. Each needs 35 percent in one of these views (60 where the drive lies before something about as dark as itself), or a close-up that shows all its pieces. How the light falls is not known to the build: of the colours it makes a rough guess.
- **A lead goes somewhere.** A tube (a wire, a hose, a pipe) with one end on a plug, a coil, a magneto, a motor, a generator, a battery, a pump, a tank or a carburettor has its other end on something too, or lets out a flow, or lies in a liquid. A cord may also come out of the machine into the open; what comes from a spark plug, an ignition coil, a magneto, a tank or a carburettor may not. A part or a shape is known by its id and its names, so call a coil a coil.
- **A limb that swells comes near the surface.** The page moves the surface that is there at rest; a limb deep inside the others moves none of it.
- **Nothing stands in the solid behind a cut face.** The page paints the face of a body that is cut open where its far side is, so a vessel or a closed hollow that lies whole in the solid behind the face is seen in front of it. Write `"opaque": true` on the body, and the face hides it; or lead a vessel along the face, and let the cut open a hollow.
- **Two flat sides in one plane.** Where a box or an outline has a side exactly in that of another one, of another material, one over the other, only one of them is seen. Let the one that counts stand out a little.
- **A key that does nothing where it stands** is named: a cut that no shape names, `roll` on a round limb, `reverse` on a liquid that does not circulate, `face` and the `s` and `r` of `glow` in a file placed by x, y and z.

## Limits in one place

Labels 7, label words 16 with the name and at least 4 without it (begin with a verb), small label 3 words, part name 3, intro four lines at the page's width (at most 35 words: count on 28), title 6 words on one line, steps 4 to 6, step name 1 or 2 words (one short word, about 8 letters, with six steps beside a strip or a row), step caption one sentence on one line (about 85 letters, at most 20 words), lens caption 6 words, boxes 0 or 2, box title 4 words and some 20 letters (strip or row 6 words), box caption 14 words, facts 1 to 3, each one sentence of up to 18 words, `simplified` 1 to 3 entries, each one sentence of up to 14 words, props in a picture 40, solids in one `made` thing 6 to 80, parts 16, gauges 2, quote words 80.

## What the build checks, and what needs a browser

The build is the gate. It checks every key and value, then projects every shape (all primitives, the automatic detail, flows within each step's range, red marks) in every view at the page's camera, and keeps the page's 16 px rule between the drawing, the marks, every label and every block, and between the blocks themselves (the measured title, intro, boxes, captions and labels). It checks every lens with a small depth buffer. It also routes every thin line (label leaders, the magnifier's hairline, a side box's line) in every plain view, with the page's own router: no line within 6 px of any text, through the magnifier, or touching another line. A line runs straight when it can; otherwise it leaves the text by a short 45 degree leg and runs level or upright to the part, as in the reference books. The routes go into the page, which draws them, and finds its own by the same rule once the reader turns the model or moves the cutaway. With `#check` after its address the page repeats the check on the rendered image, over every step, cut and control setting, and shows the result in a banner. Without it no check runs and a reader never sees one. Gaps are measured in the page's own 1280 by 800 pixels, whatever size the window is.

Where a Chrome or an Edge is installed, `build.py` opens the finished page once, unseen: a page that stops with an error is not kept, and the build fails with its words. `--unopened` leaves this out (a few seconds a build).

Only a browser can show: whether an anchor point is hidden behind another part (the runtime then uses the next anchor), how a close-up and a picture read, whether a caption inside a side picture lies over its drawing, and the silhouette within a few pixels of the build's estimate.

## Common validator messages

Every message names the place, what is wrong and what to do; most need no more. A few want a word:

| message | what to do |
|---|---|
| `face: the reader sees the blades from behind ...` | Leave `face` out, or name the end where the blades stand. |
| `view: even drawn small, the drawing does not fit the page: ...` | The named part sticks out too far (a long cord, a tall handle) or a step's camera turns it into a block. Shorten it or turn the step less. |
| `labels: no clean layout of the labels exists ...` | Shorten the label that the message names first (the build has tried it), drop one that it names, or move its anchors toward the side of the part facing a free slot. |
| `steps/1/lens: the close-up of step 2 hardly shows motor: part 'body' is in front of it` | Use `look`, add `hide`, or move the eye. |
| `steps/0/lens: the lens of step 1 shows nothing of the parts the step is about` | Look at one of the step's `zone` parts. |
| `WARNING links/timing: a reader hardly sees this chain at work: at best 22% of 'exhaustSprocket' ...` | Give the drive a step and a close-up that looks at all its pieces, open what the message names, or put a pale wall behind it. |
| `WARNING parts/12/shapes/3/path/3: 'plugLead' leaves 'plugTop', and its other end ... ends at the wall ...` | Draw what the lead joins, and lead it there. |
| `(internal): the validator could not read this file` | A value of the wrong type the checks did not foresee: compare the last change with the tables above. |
| `WARNING steps/3/caption: '2000 W' is a raw figure` | Compare with something familiar instead. |
| `WARNING labels/1/text: 'thousands of' is a figure without a source` | Approximate magnitudes count as figures too: compare ("faster than you can see") or put the number in a sourced fun fact. |
| `steps/3/lens: the close-up of step 4 shows smoothie hidden behind shape 'body-1'` | Add `hide`, use `"recipe": "inside"`, or look from another side. See-through parts never hide anything. |
| `WARNING boxes/0/sources: the box "Taking turns" stands only on an encyclopedia that anyone can edit` | Look for one firmer page that says the same (`py scripts/start.py --section "Firm sources"` says how). If a real search finds none, keep the old source and say so at hand-over. |
| `NOTE language: ...` | What the build could not do for a page in another language: buttons that stay in English, letters from the reader's own fonts, texts it could not judge. Read the page through. |
| `NOTE simplified: the page does not say what its drawing simplifies` | Write `simplified`: one to three short sentences, such as "The wiring is left out." or "Wall thickness is an estimate." Only what is true of this drawing. |
| `labels/2: on step 3, no line can lead from the label of 'motor' to its part without touching a text or another line` | Give the part an anchor on the side that faces its label, shorten the label in the way, or leave `slot` out. |
| `NOTE the magnifier's line is left out on step 1` | Another label's leader lies across every way there. Harmless; a different label order (leave `slot` out) or an anchor nearer the magnifier may free it. |
| `parts/2/shapes/0: The tube of part 'outlet' is left hanging in the air in the opening cut` | The cut takes away the wall it sits on. Make it a `port`, or move it to the wall that stays, or `"with"` that layer. |

## Limitations of this version

- Machines built round one main axis come out best. See What this skill can and cannot draw today for the rest.
- A loft's section is a superellipse between round and slot; other sections cannot be expressed.
- The camera's base angle and turning limits are fixed (a three-quarter view, of the end named by `face` where there is one); the lens has one fixed place on the page.
- One look only (the technical one).
