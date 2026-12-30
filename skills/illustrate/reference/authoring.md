# Describing a real thing, and writing like the book

Two things make a page good: a machine or an organ with believable proportions, and words that read like a children's reference book. This guide covers both. It names the examples (`examples/jet-engine.json`, the canonical page; `water-pump.json`, written with defaults only; `hair-dryer.json`; `ducted-fan.json`; `petrol-engine.json`, the one with a crank, valves and gears; `eye.json`, the organ) as illustrations, but everything you need is here and in `spec.md`.

## 1. Pick one real, named object and find its proportions

- Choose a typical real example ("a high-bypass turbofan of an airliner", "a hand-held hair dryer", "a centrifugal water pump"), not a generic idea.
- Write down a handful of ratios before any numbers, measured on section drawings as fractions of the length: length to largest diameter, where each section starts and ends, how the passage narrows.
- <!-- guide: - -->Pick a unit so the whole machine is about 10 to 40 long. `s` = 0 where the air or water comes in, rising toward the outlet; `r` from the axis; `phi` 0 faces the reader, -90 up, 90 down.<!-- /guide -->

## 2. Walls first

Walls are radius tables `[[s, r], ...]` shared by blades, flows and pipes, so they fit the casings exactly. Trace each where its slope changes (6 to 20 pairs). Blade rows then say `"hub": {"wall": "hub"}, "tip": {"wall": "tip", "add": -0.04}`.

## 3. Turned shapes

- A `revolve` profile is the part's section in the (r, s) half plane, traced once round. A thin wall is a closed band: out along the outer surface, across the end, back along the inner surface. Mark rounded corners with a third number 1.
- Every cut shape names a `layer`. Layers are wedges cut toward the reader: an outer skin wide (`[-130, 40]`), inner casings narrower (`[-100, 10]`), so the drawing opens in depth like a book cutaway. `whole: true` for a part never cut. `outer: true` on skins that turn see-through with the slider.
- A nozzle that flattens is a `loft`: sections from `{"s": 16.5, "w": 4, "h": 4, "round": 1}` to `{"s": 22.4, "w": 3.3, "h": 1, "round": 0.25}`; `w` is half its size toward the reader, `h` half its size across that: up and down in a lying machine, left and right in one that stands. It is an open tube: close an end with sections that shrink almost to nothing, or with a turned disc inside it.
- A shaft or hub that turns is a `lathe` on a spool.

## 4. Blade rows

| row | count | chord | stagger (root, tip) | thickness | notes |
|---|---|---|---|---|---|
| big fan | 22 | 2.6 to 4.2 | 16, 64 | 0.24 to 0.06 | sweep -0.4, camber 0.2 |
| compressor rotor | 52 to 56 | about 0.5 | 36, 56 | 0.04 to 0.05 | one row per `at` |
| stator | 64 to 72 | about 0.33 | -18, -26 | 0.03 | `cutWith` the casing |
| turbine rotor | 64 to 76 | about 0.63 | 36, 56 | 0.09 to 0.14 | camber -0.24 to -0.3 |
| turbine vane | about 72 | about 0.44 | -40, -48 | 0.08 | camber 0.22, `cutWith` the casing |
| small fan | 5 | 1.3 to 1.5 | 30, 58 | 0.1 to 0.05 | camber 0.18 |
| desk fan, wind turbine, ceiling fan | 3 to 5 | | | | `"open": true`: spec, Blades in the open |
| pump impeller vanes | 6 to 8 | the vane's axial width | 0 | about 0.04 of its radius | bent back between two discs: `curve` -80 |

Rotors get a `spool`; fixed rows get `cutWith`. Rows alternate rotor and stator about one and a half chords apart. `foil: true` and a light `camber` read as real aerofoils.

**Which way a row blows.** The numbers above are for a spool with `"dir": -1`: the flow goes toward higher s. For a flow toward lower s write `"dir": 1` with the same numbers. A turbine, which the flow drives, keeps to the same rule; only its camber has the other sign. The build compares a turning row with the flow through it.

## 5. Parts off the axis, coils and small pieces

- <!-- guide: - -->**One body.** Before any detail, list what holds what: motor on a shelf, shelf on the housing, housing on its feet. Then plan the cut: put the knob, the handle and the outlet on the wall that stays, or on the edge of the wedge. The build refuses anything that hangs free, closed or cut (spec, One body).<!-- /guide -->
- <!-- guide: - -->**It has a back.** The reader can zoom in and turn the machine all the way round, and tip it to look a little from below or well from above. The cut stays where you put it, so from behind the skin is whole. Build every part as the thing it is, not as a front: a case with its rear wall, a handle that runs into the body, a cord that starts at one. Nothing needs to be added for the back; it only must not be missing.<!-- /guide --><!-- guide says: **It has a back.** The reader can turn the machine all the way round and tip it: build every part as the thing it is, a case with its rear wall, a handle that runs into the body. -->
- Cases, bases and tanks are a `housing`: trace the outside only; the wall, the floor, shelves, feet and vents come with it. The blender's base: `{"type": "housing", "outline": [[4.6, 0, 1], [5, 0.6, 1], [4.85, 8.3, 1], [4.2, 10, 1], [3.7, 10.4]], "thickness": 0.4, "top": true, "hole": 1.2, "shelves": [{"s": 1.6, "inner": 0.6}], "feet": {...}}`.
- <!-- guide: - -->An inlet, outlet or boss is a `port` on its wall. A machine that lies down stands on a `stand`.<!-- /guide -->
- A handle, bracket or fin is a `plate` in the side plane at the `phi` it points to (90 hangs down). Write its outline in `[s, r]` as you would draw it beside the axis, starting at the body's radius so it touches; lean it to angle it.
- <!-- guide: round jar box -->A heating element is a `coil` of `hot-wire` on a `former`; drive `motion.glow.by` with a heat quantity that lags behind the switch.<!-- /guide -->
- <!-- guide: - -->Leave the small things to the build: seams, rivets, ribs, bolt circles on flanges, vents and screws on plastic housings, a rubber grip on a plastic handle, clamps on pipes, a lip on a nozzle, stripes on shafts. Choose roles that say what things are made of (`plastic-red` for a moulded body, `casing` for cast metal, `metal-brushed` for a motor can, `brass` for an impeller) and the detail follows. Add your own only where it tells the story.<!-- /guide -->
- <!-- guide: - -->Pieces stay whole unless they name `clip` (cut through) or `with` (taken away with the wall they sit on). Never clip coils or wires.<!-- /guide -->

## 5b. Upright machines and what is inside them

- `"orientation": "upright"` stands the axis up: `s` is the height from the bottom of the base, `phi` -28 faces the reader, -90 is left and 90 right. Cut wedges toward the reader are about `[-85, 30]`. Labels go in two columns either side; anchors face the reader (phi about -28).
- A jar is a glass `revolve` band; trace its inside as a wall too (`jarIn`), so `contents` can fill up to it. Give the jar a `handle` (a path from the wall out and back) and a `spout` on its rim, and a lid as a small revolve.
- `contents`: `{"wall": "jarIn", "from": 12.25, "level": 24.5, "liquid": "smoothie", "motion": "vortex", "by": "speed", "layer": "jar", "pieces": {"kind": "fruit", "chop": "chop"}}`. A `chop` quantity that lags slowly behind the control makes the pieces shrink while it runs.
- Blender blades are a `knife` (bend them up and down with `dihedral`); the drive between base and jar is a pair of `toothed` rings; the speed control is a `knob`, on the part of the base that is not cut away; the feet come with the `housing`.
- In the close-up, `"recipe": "inside"` cuts the jar open and shows the liquid whole; glass never hides what is behind it. Lens marks may be `liquid`.

## 5c. Engines

An engine with one cylinder is built from the crank outward, in this order; for the keys see `reference/spec.md`, Machines with more than one axis.

1. **Look at a section drawing** seen along the crankshaft, where rod, crank, valves and cams all lie flat. Measure in bores (the cylinder's width): stroke about 0.85 to 1 bore, rod about 3.5 times the throw, piston about 0.6 bore high, valves about a third of the bore wide.
2. **Put the crank's axis** low enough that its balance weight clears the oil and the case: throw plus the weight's radius below it. The piston's pin is then between `rod - throw` and `rod + throw` above it.
3. **Cylinder**: turned on the main axis, open at the bottom. Long enough to hold the piston's skirt at the lowest point, with the crown just under the head at the highest.
4. **Head**: a block (a cross `plate` about an axis through the middle, clipped), two bored pipes let into it that end above the valves, a seat ring and a guide for each valve. (Without its guide the stem runs through the block.)
5. **Valves**: head, stem, cap, roller and spring all `ride` the valve's link. The cam's axis lies on the valve's line, at the height valve tip + roller + base circle.
6. **Timing** for a petrol engine: inlet opens about 10 degrees before 0 and closes about 40 after 180; exhaust opens about 40 before 540 and closes about 10 after 720; the spark comes 10 to 25 degrees before 360. These overlaps are real.
7. **Drive the camshafts** at half the crank's speed, in view: a `chain` round a wheel on each shaft, twice the teeth on the cams.
8. **Colour as the books do**: block and cylinder grey (`casing`), the moving set in one warm colour (`forged` crank and rod), a bright piston and bright valves, cut faces left to the page. One painted cover is enough.
9. **Steps** are the strokes, in a child's words: suck, squeeze, bang, blow. Give each its `crank` stretch and a `moment` with its valve well open or its flame burning.
10. **Say what is left out**: the intro or a box tells that most cars have several cylinders.

**Other machines with a crank** (a steam engine, a piston pump) go the same way without strokes and spark: `"kind": "turn"`, one `slider`, at most an eccentric for a slide valve. `reference/spec.md`, A second example, has the numbers.

A steam engine pushes from both sides, and that is its story: describe the valve once (`slide`), fill both rooms from it, and tell the two strokes in two steps with one view: the warm steam changes sides. Draw the valve cut open. Never write the times of the ports by hand: `port` quantities take them from the valve.

## 5d. A body with rooms

A submarine, a rocket or an airship is a skin with rooms in it. `reference/spec.md`, Windows, has the keys and sizes; this is the order that works.

1. **The skin** as one `revolve` with a wall thickness, then the inner hull if there is one, then bulkheads (cross `plate`s with a doorway cut out) and decks (thin cross plates or boxes that touch the hull on both sides).
2. **The windows**, one for each room, their edges over the strips that hide the bulkheads.
3. **Furnish each room with four to seven things that say what it is**: bunks, a table with a chart, a wheel, an engine with its row of heads, bottles, a ladder. A bare box says nothing. Things of human size (a door, a ladder, a chair) tell how big the boat is. Leave the floor clear between them.
4. **Upright things beside the axis** are cross `plate`s at `"phi": -90`: their outline is then [depth toward the reader, height], their thickness the length along the body. Pipes, rails, ladders and wheels are `tube`s through points.
5. **Colour**: the body dark, rooms in their own light paint, and one colour for each system wherever it runs: water blue, squeezed air pale blue, power yellow and copper.
6. **The story is what the spaces do**, not the furniture: fill and empty the tanks where the reader can see it.

## 5e. Boxy machines

Think in plans, as an architect does: the case is one floor plan pulled up, the lid and the floor are the same plan, thin. `reference/spec.md`, Machines that are not round, has the recipe with a tested example.

1. **Measure the case** in plan (width to the right, depth toward the reader) and in height, and make it 8 to 14 units high.
2. **Wall, floor, lid**, then the cut: a layer that only the wall names in `clip`, opened toward the reader.
3. **What holds what inside**: posts, cards and boards run from floor to lid or stand on the floor; nothing floats.
4. **What moves** is one part with `move`; draw its rack, its handle and its guide in that part.
5. **Turn the interesting side to the front left**, where the wedge opens. A thing at the far right or behind a card will not be seen, and a label for it is refused.

## 5f. Handles, hoses and tools of a lying machine

A drill, a vacuum cleaner or a leaf blower is a round case with something at its front and something to hold it by. `examples/electric-drill.json` and `examples/vacuum-cleaner.json` are finished ones.

- <!-- guide: canister -->**A vacuum cleaner** in the order the air takes: the hose's cuff at s = 0, a dust bag (a thin `revolve` on its own cut layer, with loose dust in it), a filter, a wide fan, the motor, the grille where the air leaves. Two wheels and a castor below, a `handle` on top. It has no jar and no blade wheel under a bin. Let the wand stand steeply before the case: a long one, laid flat, makes the case small.<!-- /guide -->
- <!-- guide: canister -->**A hose** is a `tube` in `rubber` with six to ten points. Let it rise and bend back over the machine: a hose that runs straight ahead makes everything small. It starts inside a cuff or a `port`, so that it is held. A flow inside rubber is not seen. For a flow that shows, make the hose of `plastic-clear` and give it the wire of a real one: `"wound": {"turns": 28}`; the flow's `path` then goes through the same points.<!-- /guide -->
- <!-- guide: hand-tool -->**A drill** from the back (s = 0) to the front, with `"face": "end"`: the motor with its coils, a cooling fan, the gears (spec, Gears in a machine that lies down), the chuck with three jaws, the bit (a `lathe` with two `coil`s on the same spool, half a turn apart, for its grooves). So the tool points to the right and the room below it is free for labels. The trigger is a `plate` in front of the grip, and `move`s with the control.<!-- /guide -->
- <!-- guide: hand-tool -->**What to keep of the starter.** Its grip is cut open (`"clip": "grip"`) on a hollow plate with the switch and the wire: never close it, and leave `"detail": "off"` on it. Its first step has a close-up written by hand that shows the trigger on its switch: keep that `lens` and change its caption. No case before the motor is wider than the motor's case. Give the body one strong colour and the grip a middle one: black on dark grey is a hole in the drawing. Change sizes and outlines, a few pieces at a time, and look after each build.<!-- /guide -->
- <!-- guide: hand-tool -->**A cordless one.** (1) Take out `axes`, `links`, `cycle`, and the pieces `front-bearing` (of `case`) and `cord` (of `handle`). (2) Take the rest from here: `spools` whole; the `profile` of the piece `case-wall`; `gears` as all the `shapes` of the part `gears`; `battery` as a new part, the last in `parts`, with its four cells; `path` for the flow `power`, whose `parts` become `battery` and `motor`; `name` in place of "Power cord" in `names`; `lens` as the whole `lens` of step 3 (the old one looks for gears that are gone):

```json
{"spools": {"rotor": {"speed": "spin", "max": 0.9, "dir": -1}, "slow": {"speed": "spin", "max": 0.25, "dir": -1}},
 "case-wall": {"profile": [[0, 0], [2.4, 0, 1], [3.2, 0.7, 1], [3.45, 2], [3.45, 9.9], [3.1, 9.9], [3.1, 2], [2.8, 0.9, 1], [2.2, 0.4, 1], [0, 0.4]]},
 "gears": [{"type": "revolve", "name": "gear-case", "profile": [[0, 9.7], [3.1, 9.7], [3.1, 10.4, 1], [2.5, 12.2, 1], [1.5, 13.1, 1], [0, 13.1]], "whole": true, "material": "casing"},
  {"type": "lathe", "name": "spindle", "profile": [[0, 12.9], [0.43, 13], [0.43, 15], [0, 15.1]], "spool": "slow", "material": "shaft-light"}],
 "battery": {"id": "battery", "name": "Battery", "detail": "off", "shapes": [
  {"type": "plate", "name": "pack", "phi": 90, "outline": [[-0.4, 11.9], [-0.4, 15.2], [7.4, 15.2], [7.4, 11.9]], "thickness": 3.6, "bevel": 0.3, "clip": "grip", "material": "plastic-red"},
  {"type": "plate", "name": "pack-hollow", "phi": 90, "outline": [[0, 12.3], [0, 14.8], [7, 14.8], [7, 12.3]], "thickness": 0.2, "material": "plastic-dark"},
  {"type": "cylinder", "name": "cell-1", "at": [13.7, 0.95, 90], "axis": "radial", "radius": 0.75, "length": 2, "material": "plastic-green"},
  {"type": "cylinder", "name": "cell-2", "at": [13.7, 2.65, 90], "axis": "radial", "radius": 0.75, "length": 2, "material": "plastic-green"},
  {"type": "cylinder", "name": "cell-3", "at": [13.7, 4.35, 90], "axis": "radial", "radius": 0.75, "length": 2, "material": "plastic-green"},
  {"type": "cylinder", "name": "cell-4", "at": [13.7, 6.05, 90], "axis": "radial", "radius": 0.75, "length": 2, "material": "plastic-green"},
  {"type": "plate", "name": "strip", "phi": 90, "outline": [[0.4, 12.5], [6.6, 12.5], [6.6, 12.75], [0.4, 12.75]], "thickness": 1, "material": "brass"}]},
 "path": [[12.6, 3, 86], [11, 3, 85.5], [9.02, 2.9, 86.19], [7.05, 3.4, 83.48], [4.08, 3.6, 78.69], [3.01, 3.8, 74.58]],
 "name": {"part": "battery", "shape": "cell-2", "name": "Battery cells"},
 "lens": {"caption": "[The closed gear case]"}}
```

  Keep all four cells: one alone does not read as a battery. The label says what is hidden: "Gears. Hidden gears swap the motor's speed for turning strength."<!-- /guide -->
- <!-- guide: - -->**A closed gear case** instead of the open pair: take out `axes`, `links`, `cycle`, every `axis` and `about`, and give the slow spool a `speed` and a smaller `max` of its own.<!-- /guide -->
- <!-- guide: hand-tool canister -->**A handle, a floor head or a battery pack that shows its inside**: give it a cut layer of its own (`"grip": [48, 90]`; the wedge ends at 90, the middle of the plate) and let the plate name it as `clip`: its near half goes, with a pale face. A second plate at the same `phi`, 0.2 thick and a wall's width smaller all round, lies on that face and makes it look hollow; the switch, the wires or the air's way go on it. Round battery cells are `cylinder`s with `"axis": "round"`, joined by thin strips that touch them.<!-- /guide -->
- <!-- guide: canister -->**A wheel at the side** is a short, wide `tube` straight across: two points with the same height below the axis and the same s, for example `[[5.26, 13, 51.2], [6.16, 13, 41.7]]`, with a small `bore`. For a height y and a distance z toward the reader, r is the root of y² + z², and phi the angle whose tangent is y / z.<!-- /guide -->
- <!-- guide: round hand-tool -->**A dial** is a short `cylinder` with `"axis": "round"` at phi 60 to 90, or at -90: its face looks at the reader. A white one a little longer than the black one around it makes a dial; its needle is a thin plate.<!-- /guide -->
- <!-- guide: hand-tool canister -->**What the machine works on** (a block of wood, a carpet, a pile of leaves) may stand apart when the story needs it: one plain piece with `"loose": "the wood is what is being drilled, not a part of the drill"`. Keep it small and close: it counts for the framing.<!-- /guide -->

## 5g. Things that stand still

- **Begin with the wall that everything is in**, as one closed band, then what it holds, from outside in. Two walls that belong together must touch somewhere (a neck, a pad): nothing hangs.
- **Steps without a motor** follow what the thing does: what is in it, what holds that, what keeps it from getting out, what comes of it. Or they follow a path: up through a volcano, in through a filter.
- **An empty space is a part of the story** (the gap in a thermos): leave it empty and say so in the label of the wall beside it.
- Show a change if the real thing has one: a level that rises (`contents`, `level`), a wire that glows, a colour that turns (`becomes`).

## 5h. Organs

1. **Choose the cut that anatomy books choose** (an eye from top to bottom, a heart from the front) and say in `drawingLabel` which side is seen: a left eye, from the temple. Then up, down, left and right are fixed for every vessel, muscle and nerve.
2. **Trace a section drawing**: the outline first, in millimetres, then its `coats` from the outside in. A thin coat may be drawn two or three times too thick, so that it can be seen, and a label says so; an order or a side is never changed.
3. **Give each tissue its role** (`muscle`, `bone`, `nerve`, `artery`, `vein`) and keep to it: red is blood from the lungs, blue is blood going back to them.
4. **Fill it with fine structure**: go over every large plain surface and ask what the real one has there: `vessels` (from which side do they come?), `folds` (how many?), `threads`, muscles as flat straps with their tendons, a nerve in its `sheath`. Look up the count and the side.
5. **What moves is the point**: a chamber that squeezes, a pupil that narrows. Use `swells`, slowly enough to watch, and let a step `sweep` it. What goes round in phases (a beat, a breath) follows one `clock`; each step then sweeps the next stretch of it.
   - **Several rooms** (a heart): lay the drawing down in x to the right and y up, the cut at z = 0, and put every point in as r = the distance from the axis, phi = the angle to it. First the outside limbs, then the hollows; look at the cut face before anything else goes in. A valve's ring is as wide as the hollow where it stands.
6. **What the body looks at, hears or carries** may stand beside the organ, small and `loose` (a candle before an eye).
7. **Say what is left out** (a muscle cut away with the near half), and never a word about illness unless it is the topic: no advice, no cures.

## 6. Motion

One control (`drive`), a target from a table, a `lag` toward it, a few derived quantities (`pos` for running forward, `pow` for what rises with speed squared), and spools that read them. A heavy rotor gets a slow lag and a long `coast`. Gauges show percent of full.

**What changes while it works** is half the story, so show it: bread browns, water warms, a spring stretches, a tank fills. Ask of every step "what is different now?" and draw that, with the quantities the machine really has.

- One change a step, slow enough to watch: `sweep` runs a quantity from one value to the other while the step shows.
- Colour stays calm: a role that turns into its darker or paler neighbour (`becomes`). Only what glows in life glows here.
- <!-- guide: box jar -->What is used up or done stays done until something new comes in: a `latch`, set back by an event.<!-- /guide -->
- The line of a label goes along with a part that moves. Word the label so that it is true at both ends of the travel ("Lowers the bread", not "Sits at the bottom").
- The close-up of a step that sweeps shows the end of the sweep; caption what is there to see then.
- <!-- guide: box hand-pump jar crank -->A spring is drawn at the length it has while the machine is at rest (all `move` at 0); about 15 to 20 turns of thin wire look right and leave room to close.<!-- /guide -->

## 7. Steps and the lens

- Four to six steps, each one idea in one sentence. Name the parts in `zone`; the rest steps back. Open a layer wider (`cut`) where the part hides behind a casing. `camera` and `pan` (small nudges) are optional.
- <!-- guide: crank rooms -->`systems` colours the machine by what its parts do ("Leads the steam", "Turns the wheel", "Moves the valve") and adds a small legend. It suits two to four jobs that run side by side with their parts mixed: an engine, a boat, a gearbox. Name each by its job in one to three words that a child would use, and put in only the parts that do it: a frame and a casing left in plain metal make the colours speak. Leave `systems` out where one thing simply follows the other along a pipe, or where the thing's real colours matter.<!-- /guide -->
- <!-- guide: crank rooms -->`"outsideStep": "white"` draws what a step is not about in white paper and ink instead of paler colours. It suits a machine whose systems have their own colours (a boat with its tanks, batteries and motor; an engine with a copper rod in a green frame), and many small parts close together. Colour then says only "this is what we are talking about": keep each `zone` to the one or two parts of the sentence, in a material with a colour. Leave it out where nearly all is bare metal (the step stands out less), or glass or pale (a kettle: in white nothing is left to frame it).<!-- /guide -->
- Write only the close-up's caption. **Its first words hold the name of a part or shape it shows, as the file has it**: `"lens": {"caption": "The toothed coupling"}` needs one named `coupling`. The build tries about fifty views and keeps the best; if none reads, the error says why and gives a fix it has tried. Steer only when needed (`look`, `hide`, `recipe`, `from`, `zoom`); `eye`, `at`, `fov` are the last resort.
- <!-- guide: - -->`look` lists what must be in the picture, the caption names what it is about: with a frame in `look` and "The crank and its rod" as the caption, the build finds a side from which the frame does not cover the crank.<!-- /guide -->
- Put into the step's `zone` what the reader should see beside the subject: for a piston, the chest with the ports the steam comes through. The close-up keeps those and drops strangers.
- The caption names the piece that matters: a long part is then shown from its side, a switch from its face; `"from": "above"` or `"front"` shows a long part's end when that is the point (the mouth of a pipe).
- The top-level `lens` picks the step whose close-up the opening and the switched-off page show.

## 8. Framing and labels

Leave `view` out. Up to seven labels, one per part the steps talk about, each with two or three anchors facing the reader (phi between -70 and -20 is the upper front; through the cut, inner parts show at phi near -40; on a part at phi 90, its side is at about phi 80). Leave `slot` out. **Write about 7 words after the name**: 16 with the name is the most the page allows, but with five labels or a machine that fills the stage only the short ones find room. Leaders are routed for you, straight or with one calm bend.

**Small labels** (`names`) give a bare name to parts that deserve one but no sentence, as the books do between their full labels. Which is which:

- A **label** (a sentence) goes to a part the story needs: it does something in a step, and a reader could not guess what.
- A **small label** goes to a part a reader would point at and ask "what is that?", whose name is answer enough: a lid, a spout, a handle, a flange, a nose cone, fuel nozzles, windings.
- **No name** for screws, seams, brackets, clear glass and anything the drawing only suggests. Name only what is really drawn.

The name must be right and plain: what a mechanic calls it, in words a child can read ("Copper windings", not "Stator" beside "Stator vanes", not "Thingy", not a code). No two names on the page alike. Name the `shape` when the piece is a named one: the build then finds a point where that very piece shows, with nothing before it, not even another piece of the same part. For like pieces, fork: `"shape": "compStators", "fork": 2` draws two lines to neighbouring rows from one point.

<!-- guide: - -->List three to six, most wanted first. They are placed last, close to their part, in room that everything else left free: the drawing, the labels, the magnifier and the boxes never move or shrink for them. One that finds no free **place** is left out, the last in the list first, and the build names it in a NOTE; that is no fault, so leave it or drop it from the list. One whose part cannot be **seen** in the opening view is an error: nothing on the page could be pointed at, so name another piece or drop it. An upright drawing with seven labels has room for few. In a step or a turned view a small label steps aside when the drawing or another line needs its place.<!-- /guide --><!-- guide says: List three to six, most wanted first: they are placed last, in free room only. One without a free place is left out with a NOTE, which is no fault; one whose part cannot be seen in the opening view is an error. -->

## 9. Writing like the book

The jet page's own words are the model; the bad versions show what to avoid.

| part | like the book | not like this |
|---|---|---|
| intro | "An airliner's jet engine is a turbofan. It burns fuel to spin a big fan, and throwing air backward pushes the engine, and the plane, forward." | "The turbofan is a high-bypass gas turbine with a two-spool architecture." |
| label | "Compressor. Rows of blades squeeze the core air into less and less space." | "Compressor. The compressor section." / "Compressor. 10 stages, pressure ratio 40." |
| label | "Combustion chamber. Fuel sprays in and burns non-stop, making the gas very hot." | "Combustor. Annular, lean-burn, 1,700 K." |
| step | "The hot gas spins the turbines, which drive the compressor and the fan through the shafts." | "Turbine stage: enthalpy extraction." |
| steps in order | Suck, Squeeze, Burn, Turn, Push: each caption follows from the one before | steps that jump between parts with no thread |
| box | "Slowing down. After landing, the engine blows its fan air forward." | a box that explains the fan again |
| box | "Wet or dry? A blender needs some liquid, so that its whirlpool can feed the blades. A food processor chops food that is almost dry." | "Milkshakes. Cafes blend ice cream, milk and sauces into milkshakes." (everybody knows this) |
| box | "Water towers. Pumps fill it at night; by day the water's own weight feeds the taps. So the taps keep running even in a power cut." | "On the farm. Farmers use pumps to carry water to their fields." |
| box | "Tea on a mountain. High up, the air is thin, so water boils before it is really hot. Too cool for the leaves: the tea tastes of nothing." | "Tea time. Boiling water from a kettle brews a cup of tea." |
| fact | "To make sure engines keep working in thunderstorms, engineers shoot hail into the fans of test engines." | "The fan is 3 metres across." (a property, not a story) |

Rules behind the table:

- The intro says what the thing is, then the one idea of how it works, in a warm, direct voice.
- A label is the name, then what the part does, with a concrete verb (pulls, squeezes, burns, spins, carries, flings).
- Steps tell one continuous story in order; each caption is one plain sentence.
- Prefer a real, named example of the object, with a fact or two about it.
- Compare with familiar things instead of giving raw numbers. Where a sourced fact needs its number, write it as the books do: the number, the other unit in brackets, then what it is like ("about as heavy as four family cars").
- Say what a thing does, then give its name: "This rod joins the back wheels. It is called an axle."
- Speak to the reader now and then: "you can see", "you can feel this if you rub your hands together".
- Boxes are neighbouring topics (another use, a related object, kinds side by side). **Each must teach something a curious adult did not know**: how a related thing works differently (a blender needs liquid, a food processor does not), why something is the way it is (deep wells push because suction only lifts a few metres), where the idea came from (the hovercraft was tried out with two tins and a hair dryer), or what happens at the extreme (tea on a mountain). "People use it for X" is not information. If the first sentence you find only says that a thing exists, keep reading until the page tells you why or how.
- Where the books find their neighbouring topics: the first ones ever made; today's most extreme one; another way to do the same job; how it is tested or built; what goes wrong and how it is kept safe; what happens to it when it is worn out; the same idea in a very different thing; something to try with hands and a ruler, a book or a glass of water.
- A box title is short and may be a question or a small joke ("Wet or dry?").
- The card under the first box is never empty. First look for a fun fact: a small, true story with a reason or a surprise. If there is none after a real search, give a fact that is useful to know and mark it `"kind": "info"`; the card then says "Good to know". Both are sourced, with the quote that supports them, and both have a picture. The quote is copied from the page itself, never from a summary of it or a search result (`py scripts/quotes.py ADDRESS word` prints the page's own sentences).
- Explain any hard word where it appears, or use a plain one.

## 10. Side pictures

Boxes and facts are pictures first: the reader looks, then reads. <!-- guide: - -->Each is a small pen and wash drawing on the bare paper, `bookPicture` (spec, Pictures). The books show **the thing, not the place**. <!-- /guide -->Pick one of these compositions before choosing props:

| composition | when | how |
|---|---|---|
| the thing alone | the words name one object | one prop in a three-quarter view, as large as the frame, one or two captions |
| how it works | the words say what flows, turns or pushes | the machine and one to three `flowArrow`s, each colour one meaning (spec, Pictures); cut open if the library has it so |
| the pair or row | kinds side by side, before and after, slow and fast | a strip or a row (below); in an ordinary box, two or three things level with each other |<!-- guide: - -->
| hands doing it | something a person does, or can try at home | hands cropped at the sleeve and the thing they hold; no face, no room |
| the slice | something under the ground, in water or in a wall | a block cut straight through (`groundBlock`, `wellSection`), arrows inside it |<!-- /guide -->

- <!-- guide: - -->Leave people out where the picture works without them: hands, or the tools they used, say it as well. A whole figure only when the person is the story.<!-- /guide -->
- Things of like size in one picture. A mug beside a water tower disappears; a pump made large (`scale`) reads as the foreground.
- Plain, strong colours: one main colour for the thing (red, blue, yellow, green), steel and white for the rest. A cut edge is red.
- The page's own machine as a prop shows it as it is today: never under words about early ones, hand power or another kind. Draw what those words name.
- <!-- guide: - -->Every picture on the page is another one. The build refuses the same prop drawn twice in the same state, and warns when a picture shows a thing the words do not name: a wind turbine is no picture of a fan.<!-- /guide -->
- **Choose the story after looking at what can be drawn.** One good fact is enough for the card. A fact about a law, a date, a sum of money or a chemical has no picture. Go through the props first (`py scripts/start.py --props word word`), then look for a true story about one of them.
- **A thing the library lacks is `made` from solids**, in a box or a fact alike, six or more, until its outline alone would name it; two or three bare boxes and cylinders are refused. In this order: its body as one shaped solid (`turned` for what is round, `plate` for what is flat, `limb` for what is bent or soft); the two or three things one knows it by (a handle, wheels, a spout, a dark opening, bristles), each a solid of its own that touches the body; two or three colours, steel for metal. Its real size in metres. A coffee mill:

```json
{"prop": "made", "solids": [
 {"shape": "box", "size": [0.16, 0.13, 0.16], "at": [0, 0.065, 0], "color": "wood", "pattern": "wood", "round": 0.008},
 {"shape": "box", "size": [0.09, 0.05, 0.01], "at": [0, 0.05, 0.081], "color": "brown"},
 {"shape": "ball", "size": [0.009], "at": [0, 0.05, 0.092], "color": "brass", "surface": "metal"},
 {"shape": "turned", "profile": [[0.066, 0], [0.066, 0.012], [0.05, 0.04], [0.018, 0.058]], "at": [0, 0.13, 0], "color": "brass", "surface": "metal"},
 {"shape": "limb", "points": [[0, 0.18, 0], [0, 0.225, 0], [0.05, 0.235, 0], [0.13, 0.235, 0]], "radii": [0.006, 0.006, 0.006, 0.006], "color": "steel", "surface": "metal"},
 {"shape": "cylinder", "size": [0.012, 0.05, 0.015], "at": [0.13, 0.235, 0], "color": "brown"}]}
```

- Never invent how a historical thing looked. Draw what the source describes ("a two-bladed propeller on the shaft of an electric motor"), or a plain one of its kind.
- <!-- guide: - -->One or two captions of two words name what the words under the picture talk about; the sentence itself stays under the picture.<!-- /guide -->
- <!-- guide: - -->Look at it in a browser when you can: is the thing in the words the first thing you see?<!-- /guide -->

### A strip or a row as the second box

| the topic is | choose |
|---|---|
| a change: before and after, a cycle, what happens when it is heated, filled, pressed, opened | a strip |
| a comparison: kinds of the same thing, old and new, small and large | a row |
| one object, one surprising use, one story | an ordinary box |
| a list of things that only share a name; a change nobody could see; the page's own steps told again | none of these: find another topic |

- **Three frames** is the usual number: as it is, what happens to it, what comes of it. Two do for on and off. Four only when each is a different state.
- **Change one thing** from frame to frame and let an arrow or a colour point at it. If two things change, the reader does not know where to look.
- **Say why, not only what.** The caption under each frame adds a step of the reason. Good: "Cold: two metals joined in one dome." "Hotter: one metal grows more, straining it." "Snap! It flips, like an umbrella in the wind." Bad: "The disc is cold." "The disc is hot." "The disc has clicked." (what the picture shows already, and no reason).
- **In a row, name each kind and give the one difference that matters.** Good: "Turboprop: its turbine turns a propeller. Best at lower speeds." Bad: "Turboprop: another kind of engine."
- **The machine itself** makes a good strip when something about it is not in the steps: how it is started, what goes wrong, what happens at the other end of its range. Draw it with `{"prop": "machine"}` and colour only the part the caption names.
- A strip may explain the inside of something a step only mentions (the step says that the disc snaps, the strip says why). Then link its frames to the steps with `step`.

## Pitfalls

- <!-- guide: - -->A machine made from another's pieces under new names (a blender's jar called a dust bin): refused. Begin from the kind that is built like it.<!-- /guide -->
- <!-- guide: crank -->An engine drawn with a still piston: wrong, and refused. A piston always comes with its `slider`.<!-- /guide -->
- <!-- guide: - -->A moving part that meets another: the message gives the crank angle and the place. Shorten or thin one of them there; do not take a check away by calling the part something else.<!-- /guide -->
- <!-- guide: - -->A profile or plate outline that crosses itself, or is traced as a line: rejected.<!-- /guide -->
- <!-- guide: - -->Walls that cross (a tip inside its hub): blades vanish or invert.<!-- /guide -->
- <!-- guide: - -->A cut wedge given as `[40, -130]`: it runs from the smaller angle to the larger.<!-- /guide -->
- A tube with few points winding round the axis: use `coil` instead.
- <!-- guide: - -->A long, thin part far from the body (a cord, a long pipe) or a long push arrow makes the whole drawing small: the build names what sets the frame.<!-- /guide -->
- <!-- guide: - -->Long labels: each slot has room for two or three lines.<!-- /guide -->
