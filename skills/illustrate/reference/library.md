# Picture library

The pictures of the side boxes and the fact card are small pen and wash drawings of the props below, floating on the page. How to compose one: `spec.md`, Pictures. To see every prop drawn that way, in a browser: https://boraiks.github.io/illustrate/reference/library-sheet.html, or the same page made here by `py scripts/contact_sheet.py`. The settings belong to the older scenes only (`?side=scene` after its address shows everything as it looks there).

<!-- props:begin (written by scripts/contact_sheet.py) -->

## Settings (older scenes only)

| set | what it is | on it |
|---|---|---|
| `counter` | a kitchen counter with a tiled wall behind | things stand on its top; `"floor": true` puts one on the floor 0.92 m below |
| `table` | a wooden table in a room | things stand on its top; `"floor": true` puts one on the floor 0.75 m below |
| `bar` | a soda bar with bottles on a shelf behind | things stand on its top; `"floor": true` puts one on the floor 1.00 m below |
| `lab` | a laboratory bench with a shelf behind | things stand on its top; `"floor": true` puts one on the floor 0.92 m below |
| `workbench` | a workshop bench against a brick wall | things stand on its top; `"floor": true` puts one on the floor 0.88 m below |
| `room` | a room: floorboards, a rug, a wall with a window | things stand on the ground |
| `studio` | a plain coloured floor and background | things stand on the ground |
| `street` | a paved street with old houses behind | things stand on the ground |
| `town` | a green meadow at the scale of houses, with hills | things stand on the ground |
| `field` | grass with hills behind | things stand on the ground |
| `crops` | rows of crops on brown earth | things stand on the ground |
| `snow` | snow under a clear sky | things stand on the ground |
| `runway` | a runway with grass beside it | things stand on the ground |
| `apron` | the concrete of an airport | things stand on the ground |
| `water` | open water | things stand on the ground |
| `beach` | a sandy beach, the sea behind | things stand on the ground |
| `air` | only sky | things stand on the ground |
| `paper` | nothing: the page's own white | things stand on the ground |

Colours: `red`, `orange`, `yellow`, `lime`, `green`, `leaf`, `teal`, `sky`, `blue`, `navy`, `purple`, `pink`, `rose`, `white`, `cream`, `sand`, `grey`, `dark`, `black`, `brown`, `wood`, `tan`, `steel`, `brass`, `copper`, `glass`, `water`, `snow`, `stone`, `earth`, `brick`, `concrete`, `milk`, `smoothie`, `juice`, `coffee`, `tea`, `beer`, `cream2`, `glow`, `fire`, `screen`, `skin1`, `skin2`, `skin3`, `skin4`, `hairBlack`, `hairBrown`, `hairBlond`, `hairRed`, `hairGrey`, or `#rrggbb`. Skies: `day`, `dusk`, `night`, `snow`, `hot`.

## Props

Every prop also takes `at`, `turn`, `tip`, `scale` and `floor` (spec, scene.items[]). Sizes are width by height by depth in metres; props face the reader at `turn` 0.

### People

| prop | what it is | size | its own keys |
|---|---|---|---|
| `person` | a grown person with bent joints; a hand can be sent to a point | 0.59 x 1.8 x 0.33 | `pose` (stand, hold, point, wave, reach, work, walk, sit, drink, conduct, play, cheer, kneel, push); `shirt` (colour); `trousers` (colour); `shoes` (colour); `dress` (colour); `coat` (colour); `apron` (colour); `pack` (colour); `gloves` (colour); `skin` (whole number); `hair` (colour); `style` (short, long, bob, bun, curly, bald, blown); `build` (slim, broad); `hat` (chef, hard, cap, flat, top, beanie, hood, beret, headset); `hatColor` (colour); `beard` (true/false); `moustache` (true/false); `glasses` (true/false); `goggles` (true/false); `sleeves` (long, short); `height` (number); `right` ([x, height, z]); `left` ([x, height, z]); `lean` (number); `nod` (number); `look` (number) |
| `sleeveHands` | two hands and forearms coming from above | 0.31 x 0.51 x 0.4 | `color` (colour); `skin` (whole number) |
| `handsDown` | two hands coming down from above, sleeves fading out | 0.45 x 0.57 x 0.32 | `color` (colour); `skin` (whole number) |

### Kitchen and food

| prop | what it is | size | its own keys |
|---|---|---|---|
| `blender` | a jug blender | 0.24 x 0.41 x 0.21 | `color` (colour); `drink` (milk, smoothie, juice, coffee, tea, beer, water, green); `fill` (number); `food` (whole, chopped, smooth) |
| `foodProcessor` | a food processor with chopped food in its bowl | 0.29 x 0.4 x 0.23 | `color` (colour); `food` (carrot, greens) |
| `glassware` | a tall glass, with a straw | 0.076 x 0.19 x 0.076 | `drink` (milk, smoothie, juice, coffee, tea, beer, water, green); `fill` (number); `straw` (colour or false); `froth` (true/false) |
| `milkshake` | a milkshake with cream and a cherry | 0.074 x 0.25 x 0.072 | `drink` (milk, smoothie, juice, coffee, tea, beer, water, green) |
| `mug` | a mug | 0.12 x 0.092 x 0.084 | `color` (colour); `drink` (milk, smoothie, juice, coffee, tea, beer, water, green); `steam` (true/false) |
| `teapot` | a teapot | 0.3 x 0.17 x 0.18 | `color` (colour) |
| `kettle` | an electric kettle, or a whistling one for the stove | 0.25 x 0.24 x 0.17 | `color` (colour); `kind` (electric, whistling); `steam` (true/false) |
| `hob` | a cooker with four burners, one lit | 0.6 x 0.92 x 0.64 | `color` (colour); `burner` (whole number) |
| `carrot` | a carrot | 0.25 x 0.051 x 0.088 | none |
| `fruit` | fruit | 0.083 x 0.082 x 0.083 | `kind` (apple, orange, banana, strawberry); `color` (colour) |
| `tin` | a tin can with a label | 0.1 x 0.13 x 0.1 | `color` (colour); `band` (colour); `radius` (number); `tall` (number); `open` (true/false); `cat` (true/false) |
| `scales` | kitchen scales with a dial | 0.24 x 0.21 x 0.24 | `color` (colour) |
| `beerMug` | a glass mug of beer | 0.13 x 0.12 x 0.084 | none |
| `fridge` | a fridge | 0.62 x 1.8 x 0.68 | `color` (colour) |
| `gasRing` | one burner of a gas cooker, lit; a pan stands on it at 0.073 | 0.36 x 0.076 x 0.36 | `color` (colour) |
| `eggBeater` | a hand-cranked egg beater with two whisks | 0.17 x 0.33 x 0.09 | `color` (colour) |
| `coffeeBeans` | a heap of coffee beans; ground: true for ground coffee | 0.11 x 0.034 x 0.11 | `ground` (true/false) |
| `burrs` | the two burrs of a grinder: open 0 closed, 1 apart | 0.11 x 0.1 x 0.081 | `open` (0 to 1); `color` (colour) |
| `coffeeMill` | a hand coffee mill | 0.21 x 0.27 x 0.16 | `color` (colour) |
| `coffeePress` | a glass coffee press: push 0 plunger up, 1 down | 0.16 x 0.24 x 0.11 | `push` (0 to 1); `color` (colour) |
| `standMixer` | a stand mixer | 0.4 x 0.38 x 0.22 | `color` (colour) |
| `whisk` | a wire whisk for the hand | 0.29 x 0.074 x 0.07 | `color` (colour) |
| `toaster` | a toaster; up: false keeps the slices down | 0.32 x 0.28 x 0.15 | `color` (colour); `up` (true/false) |

### Laboratory and desk

| prop | what it is | size | its own keys |
|---|---|---|---|
| `flask` | a glass flask of liquid | 0.11 x 0.15 x 0.11 | `color` (colour); `drink` (milk, smoothie, juice, coffee, tea, beer, water, green) |
| `testTubes` | a rack of test tubes | 0.23 x 0.15 x 0.07 | none |
| `microscope` | a microscope | 0.15 x 0.44 x 0.22 | `color` (colour) |
| `notebook` | an open notebook with a pencil | 0.31 x 0.038 x 0.21 | `color` (colour) |
| `plan` | an old drawing of a machine on a scroll | 0.5 x 0.028 x 0.33 | none |
| `book` | a closed book | 0.17 x 0.037 x 0.23 | `color` (colour) |
| `candle` | a lit candle in a holder | 0.12 x 0.22 x 0.12 | none |
| `lamp` | a desk lamp | 0.37 x 0.5 x 0.2 | `color` (colour) |
| `bulb` | a light bulb | 0.063 x 0.11 x 0.063 | `on` (true/false) |
| `clock` | a round clock | 0.3 x 0.3 x 0.059 | `color` (colour); `hour` (number); `minute` (number) |
| `oldBook` | an old printed book lying open, a wheel pump drawn on its page | 0.6 x 0.068 x 0.45 | `color` (colour) |

### Rooms

| prop | what it is | size | its own keys |
|---|---|---|---|
| `table` | a table | 1.2 x 0.75 x 0.7 | `color` (colour); `width` (number); `depth` (number); `tall` (number) |
| `desk` | a desk | 1.1 x 0.76 x 0.55 | `color` (colour); `width` (number) |
| `counter` | a counter with panels | 1.7 x 0.95 x 0.6 | `color` (colour); `width` (number); `depth` (number); `tall` (number) |
| `stool` | a bar stool | 0.35 x 0.74 x 0.35 | `color` (colour) |
| `chair` | a chair | 0.46 x 1 x 0.5 | `color` (colour) |
| `sofa` | a sofa | 1.7 x 0.9 x 0.84 | `color` (colour); `width` (number); `cushion` (colour) |
| `tv` | a television on its cabinet | 1.3 x 1.1 x 0.41 | `show` (football, news) |
| `door` | a panelled door; stripped shows bare wood and curling paint | 0.98 x 2.1 x 0.17 | `color` (colour); `stripped` (true/false); `open` (0 to 1) |
| `stove` | an iron stove with a chimney pipe | 0.56 x 1.8 x 0.5 | `color` (colour); `pipe` (number) |
| `washer` | a washing machine | 0.6 x 0.85 x 0.62 | `color` (colour) |
| `musicStand` | a music stand | 0.46 x 1.3 x 0.35 | none |
| `microphone` | a microphone on a stand | 0.32 x 1.5 x 0.32 | none |
| `trumpet` | a trumpet, its bell toward the front | 0.12 x 0.14 x 0.58 | none |
| `baton` | a conductor's baton | 0.022 x 0.022 x 0.38 | none |
| `crtTv` | a television of 1990 with a football match on | 0.66 x 0.81 x 0.53 | `color` (colour); `aerial` (true/false) |

### Tools and appliances

| prop | what it is | size | its own keys |
|---|---|---|---|
| `hairDryer` | a hair dryer, blowing to the left; diffuser: true adds one | 0.45 x 0.22 x 0.11 | `color` (colour); `cord` (true/false); `diffuser` (true/false) |
| `heatGun` | a heat gun, blowing to the left | 0.27 x 0.24 x 0.095 | `color` (colour) |
| `handDryer` | a wall hand dryer you put your hands down into | 0.3 x 1.5 x 0.29 | `color` (colour) |
| `vacuum` | an early cylinder vacuum cleaner | 0.54 x 0.37 x 0.28 | `color` (colour) |
| `hose` | a ribbed hose through points | as given | `points` required (points [x, height, z]); `radius` (number); `color` (colour) |
| `bonnet` | a metal hair-drying bonnet | 0.43 x 0.35 x 0.48 | `color` (colour) |
| `barrel` | a wooden barrel | 0.57 x 0.69 x 0.63 | `color` (colour); `tap` (true/false) |
| `bucket` | a wooden bucket | 0.28 x 0.42 x 0.28 | `color` (colour); `drink` (milk, smoothie, juice, coffee, tea, beer, water, green); `fill` (0 to 1) |
| `campStove` | a small gas stove, lit | 0.14 x 0.19 x 0.13 | `color` (colour) |
| `paintedBoard` | a plank half stripped of old paint, with a scraper | 0.7 x 0.34 x 0.088 | `color` (colour) |
| `deskFan` | a desk fan in its wire guard | 0.3 x 0.42 x 0.2 | `color` (colour) |
| `bladelessFan` | a fan with no blades in sight, a hollow ring on a foot | 0.29 x 0.48 x 0.14 | `color` (colour) |
| `drill` | a pistol drill on its battery, its bit to the right; cord: true gives it a cord instead | 0.32 x 0.24 x 0.074 | `color` (colour); `cord` (true/false) |
| `leafBlower` | a leaf blower held in the hand, blowing to the right | 0.83 x 0.35 x 0.16 | `color` (colour) |
| `crate` | an open box of wooden boards | 0.42 x 0.26 x 0.3 | `color` (colour); `width` (number); `tall` (number); `depth` (number) |
| `ceilingFan` | a ceiling fan hanging on its rod | 1.2 x 0.46 x 1.2 | `color` (colour) |
| `handDrill` | a hand drill turned by a crank, its bit pointing down | 0.2 x 0.36 x 0.09 | `color` (colour) |
| `brace` | a carpenter's wooden brace: a drill turned by its bent handle, its bit pointing down | 0.17 x 0.42 x 0.07 | `color` (colour) |
| `bellows` | bellows squeezed by hand to blow air, their nozzle to the right | 0.6 x 0.2 x 0.2 | `color` (colour); `open` (0 to 1) |
| `broom` | a broom, its bristles on the floor | 0.3 x 0.99 x 0.12 | `color` (colour) |
| `compressor` | a small air compressor on its tank | 0.67 x 0.46 x 0.34 | `color` (colour) |
| `bell` | an electric bell | 0.12 x 0.2 x 0.063 | `color` (colour) |

### Parts of machines

| prop | what it is | size | its own keys |
|---|---|---|---|
| `gears` | a big and a small gear wheel in mesh, facing the reader | 0.17 x 0.12 x 0.044 | `color` (colour) |
| `planetGears` | planetary gears from the front: three small wheels between a sun and a toothed ring | 0.2 x 0.2 x 0.036 | `color` (colour) |
| `motor` | an electric motor cut open: magnets, coils, shaft | 0.21 x 0.11 x 0.11 | `color` (colour) |
| `wheel` | a wheel facing the reader: with an air tyre and spokes, a wagon's, or a solid one | 0.66 x 0.66 x 0.09 | `color` (colour); `kind` (bicycle, wagon, solid) |

### Water

| prop | what it is | size | its own keys |
|---|---|---|---|
| `pump` | a pump with its motor on a base plate | 0.62 x 0.43 x 0.31 | `color` (colour) |
| `pipe` | a pipe through points | as given | `points` required (points [x, height, z]); `radius` (number); `color` (colour) |
| `streetPump` | an old street pump | 0.62 x 1.5 x 1 | `color` (colour); `handle` (true/false) |
| `waterTower` | a water tower | 7.7 x 18 x 7.7 | `color` (colour); `band` (colour); `tall` (number) |
| `wellSection` | the ground cut open: a deep well with a pump at its bottom | 7 x 10 x 3.1 | `color` (colour); `width` (number); `deep` (number) |
| `puddle` | a puddle | 0.6 x 0.012 x 0.35 | `color` (colour); `width` (number) |
| `drop` | a drop of water | 0.021 x 0.045 x 0.021 | `radius` (number) |
| `propeller` | a ship's propeller | 0.84 x 0.84 x 0.57 | `color` (colour) |

### Outdoors

| prop | what it is | size | its own keys |
|---|---|---|---|
| `house` | a small house | 5.7 x 7.7 x 5.6 | `color` (colour); `roof` (colour); `door` (colour); `brick` (true/false); `lit` (true/false) |
| `tree` | a tree | 3.5 x 5.3 x 2.8 | `color` (colour); `tall` (number); `kind` (round, pine) |
| `factory` | a factory with chimneys | 14 x 12 x 10 | none |
| `pylon` | a power pylon with wires | 13 x 27 x 52 | `wires` (true/false) |
| `windTurbine` | a wind turbine | 33 x 57 x 5.5 | `tall` (number) |
| `tent` | a dome tent | 2.5 x 1.1 x 2 | `color` (colour) |
| `flag` | a flag on a pole | 0.67 x 1.9 x 0.092 | `color` (colour); `tall` (number) |
| `mountain` | far, snowy mountains (a backdrop: place it far behind) | 100 x 40 x 73 | `tall` (number) |
| `cloud` | a cloud | 3 x 1.1 x 1.2 | `width` (number); `dark` (true/false) |
| `dog` | a dog | 1 x 0.77 x 0.29 | `color` (colour) |
| `bird` | a small bird | 0.26 x 0.15 x 0.083 | `color` (colour) |
| `fish` | a fish | 0.3 x 0.14 x 0.056 | `color` (colour) |
| `peak` | one snowy peak by itself, its foot lost in the paper | 2.4 x 1 x 1.7 | `color` (colour); `tall` (number) |
| `groundBlock` | a slice of ground with grass on it, to stand things on in a diagram | 10 x 1.2 x 3 | `width` (number); `depth` (number); `deep` (number) |
| `leafPile` | a heap of fallen leaves | 0.9 x 0.35 x 0.7 | `width` (number) |

### Vehicles and engines

| prop | what it is | size | its own keys |
|---|---|---|---|
| `car` | a car | 4.2 x 1.5 x 1.8 | `color` (colour) |
| `boat` | a small boat (floats with its hull below the water) | 4.2 x 2.7 x 1.6 | `color` (colour) |
| `hovercraft` | a small hovercraft with its driver | 5.4 x 2.3 x 3.1 | `color` (colour); `pilot` (true/false) |
| `helicopter` | a helicopter with a ducted tail fan, nose to the right | 10 x 4.3 x 7.8 | `color` (colour) |
| `airliner` | an airliner, nose to the right | 38 x 12 x 34 | `color` (colour) |
| `turbofan` | a turbofan engine cut open, front to the right | 3.5 x 2.1 x 2 | `color` (colour) |
| `turboprop` | a turboprop engine cut open | 3.8 x 2.5 x 2.5 | `color` (colour) |
| `turbojet` | a turbojet engine cut open | 3.1 x 0.84 x 0.79 | `color` (colour) |
| `testEngine` | a whole jet engine hung from a test stand, front to the right | 5.2 x 4.2 x 4.6 | `color` (colour); `swirl` (true/false); `stand` (true/false) |
| `hailGun` | an air cannon on wheels, aimed right (flip: left) | 2.4 x 2.2 x 1.1 | `color` (colour); `up` (number); `flip` (true/false) |
| `turbineBlade` | a turbine blade with cooling holes; rim sets it in its wheel between two others | 0.075 x 0.19 x 0.06 | `color` (colour); `holes` (true/false); `rim` (true/false) |
| `reverserEngine` | a jet engine that can brake the plane: open 1 its rear sleeve slid back, the grille bare; 0 closed; front to the right | 4.7 x 3.2 x 2.5 | `color` (colour); `trim` (colour); `open` (0 to 1) |
| `engineFront` | the front of an airliner's engine, close: fan and nose cone with a painted swirl; the rest fades out | 3 x 2.6 x 2.6 | `color` (colour) |
| `tailFan` | a helicopter's ringed tail fan, blades at uneven spacings; the boom fades out to the right | 4.3 x 2.7 x 0.54 | `color` (colour); `spin` (number) |

### What moves, and helpers

| prop | what it is | size | its own keys |
|---|---|---|---|
| `wind` | soft streaks of moving air (or steam, or hot gas) along points | as given | `points` required (points [x, height, z]); `count` (whole number); `spread` (number); `radius` (number); `color` (colour); `strength` (number) |
| `arrow` | a flat, solid arrow along points | as given | `points` required (points [x, height, z]); `radius` (number); `color` (colour); `side` ([x, height, z]) |
| `rain` | falling rain | 3 x 3.1 x 1.5 | `width` (number); `tall` (number); `count` (whole number) |
| `hail` | flying hailstones along points | as given | `points` required (points [x, height, z]); `count` (whole number); `radius` (number); `spread` (number) |
| `hailstone` | one hailstone | 0.12 x 0.12 x 0.12 | `radius` (number) |
| `box` | a plain box | 0.4 x 0.3 x 0.3 | `color` (colour); `width` (number); `tall` (number); `depth` (number); `round` (number) |
| `flowArrow` | a broad shaded arrow bent along points, its tail thinning away; face is the way its flat side looks | 0.5 x 0.14 x 0.013 | `points` required (points [x, height, z]); `width` (number); `color` (colour); `face` ([x, height, z]); `tail` (true/false) |
| `made` | anything the library lacks, put together from simple solids | as given | `solids` required (list of solids (spec, made.solids[])) |

### Things with states

| prop | what it is | size | its own keys |
|---|---|---|---|
| `machine` | the page's own machine, cut open as on the opening page: white, with only the parts you name in colour | 1 x 0.6 x 0.6 | `size` (number); `paint` ({part id: colour}); `hide` ([part ids]); `move` ({part id: 0 to 1}); `crank` (crank angle 0 to 720, for a machine with links); `level` (0 to 1); `fill` ([{from, to, outer, inner, layer, color}], [s, r] in the machine's units); `arrows` ([{points: [[r, s, phi], ...], width, color}]) |
| `snapDisc` | a snap disc cut in half: two metals in one shallow dome; bend -1 domes down, 1 up; hot 0 to 1; pin: a rod on it this long | 0.03 x 0.011 x 0.015 | `bend` (-1 to 1); `hot` (0 to 1); `pin` (number) |
| `contacts` | two springy electric contacts: open 0 touching, 1 apart | 0.045 x 0.013 x 0.0069 | `open` (0 to 1); `color` (colour) |
| `bimetal` | a strip of two metals held at one end: bend 0 straight, 1 up, -1 down; hot 0 to 1 | 0.15 x 0.1 x 0.034 | `bend` (-1 to 1); `hot` (0 to 1) |
| `spring` | a coil spring between two plates: squash 0 at rest, 1 pressed, -1 pulled | 0.092 x 0.2 x 0.092 | `squash` (-1 to 1); `color` (colour) |
| `syringe` | a syringe lying down: push 0 drawn out, 1 pressed home | 0.21 x 0.052 x 0.052 | `push` (0 to 1); `drink` (milk, smoothie, juice, coffee, tea, beer, water, green) |
| `thermometer` | a thermometer: level 0 cold, 1 hot | 0.075 x 0.23 x 0.04 | `level` (0 to 1); `color` (colour) |
| `balloon` | a balloon: fill 0 limp, 1 full | 0.33 x 0.26 x 0.26 | `fill` (0 to 1); `color` (colour) |
| `battery` | a battery with a gauge: level 0 empty, 1 full | 0.073 x 0.15 x 0.074 | `level` (0 to 1); `color` (colour) |
| `tap` | a water tap: open 0 shut, 1 running full | 0.2 x 0.28 x 0.1 | `open` (0 to 1); `color` (colour) |
| `flapValve` | a pipe cut open with a one-way flap in it: open 0 shut, 1 wide; the flow goes to the right | 0.26 x 0.12 x 0.11 | `open` (0 to 1); `color` (colour) |
| `umbrella` | an umbrella: open 0 shut, 1 open; bend 1 as it should be, -1 blown inside out | 1 x 0.83 x 1 | `open` (0 to 1); `bend` (-1 to 1); `color` (colour) |
| `dustBag` | the paper bag of a vacuum cleaner: fill 0 flat, 1 stuffed; turn it 60 to see it swell | 0.23 x 0.25 x 0.1 | `fill` (0 to 1); `color` (colour) |
| `batteryPack` | the battery pack of a cordless tool, cut open on its cells: level 0 empty, 1 full | 0.12 x 0.1 x 0.084 | `level` (0 to 1); `color` (colour) |
| `tyreValve` | a tyre valve cut open: open 0 shut, 1 pressed | 0.068 x 0.089 x 0.05 | `open` (0 to 1); `color` (colour) |

### The body

| prop | what it is | size | its own keys |
|---|---|---|---|
| `eyeball` | an eye that looks at the reader: open 0 its pupil is small, 1 wide | 0.024 x 0.024 x 0.036 | `color` (colour); `pupil` (round, slit, bar); `open` (0 to 1) |
| `heart` | a heart from the front, with its great vessels: squeeze 0 full, 1 pressed small | 0.11 x 0.16 x 0.07 | `squeeze` (0 to 1); `color` (colour) |
| `bone` | a thigh bone | 0.11 x 0.46 x 0.065 | `color` (colour) |
| `tooth` | a back tooth with its roots; cut: open on the pulp inside | 0.013 x 0.021 x 0.01 | `cut` (true/false); `color` (colour) |
| `bloodCells` | red blood cells, far larger than life | 0.024 x 0.016 x 0.013 | `count` (whole number); `color` (colour) |
| `stethoscope` | a doctor's stethoscope | 0.23 x 0.34 x 0.032 | `color` (colour) |
| `spectacles` | a pair of glasses | 0.13 x 0.044 x 0.13 | `color` (colour) |

<!-- props:end -->

# Flat pieces, for step thumbnails only

The build draws the thumbnails of the steps by itself. If you want your own (`steps[].thumb`), it is a flat picture made from these pieces. A picture is `{"view": [x, y, width, height], "items": [...]}`; each item is `{"piece": name, ...parameters}`, drawn in order (later items on top). Coordinates are in the picture's own view units, y down. Parameters marked ? are optional. The validator checks every name and parameter against `scripts/pieces.json`, which is the exact list.

Paints (for `fill`, `face`, `nose`): `yellow`, `yellowH`, `green`, `greenH`, `steel`, `sky`, `hot`, `red`, `ring`, `navy`, `paint`, `redBody`, `yellowBody`, or a colour `#rrggbb`. The H variants shade across instead of down. Arrow kinds: `sky` (cold air), `hot` (hot gas), `red` (force, turning), `yel`, `grn`.

## Marks

| piece | parameters | use |
|---|---|---|
| `arrow` | points, w0, w1, head [length, width], kind?, line?, op?, shine?, thick? | a fat shaded arrow; width eases from w0 to w1 |
| `turn` | cx, cy, rx, ry, from, to, w, kind?, line? | a turning arrow round an ellipse (degrees, 0 right, 90 down) |
| `gust` | points, r0, r1, op? | a soft gust of moving air |
| `glow` | cx, cy, rx, ry | a warm glow |
| `sightLine` | points (4) | a dashed line of sight |
| `shadow` | cx, cy, rx, ry, op? | a soft contact shadow; put one under anything standing on ground |

## Simple machines (for thumbnails and diagrams)

| piece | parameters | use |
|---|---|---|
| `shell` | x0, x1, cy, r, k?, taper?, contours?, lip?, layer? back, front or all | a see-through casing; draw `back` first, the inside, then `front` |
| `tube` | x0, x1, cy, r, k?, fill?, face?, line? | a cylinder seen from the front left |
| `disc` | cx, cy, r, k?, fill?, line? | a rotor disc or blade row seen edge on |
| `fanFront` | cx, cy, r, k?, n, noseLen?, nose?, blade?, bladeShade? | a fan from the front left |
| `flameSide` | x, cy, length, height | a flame seen from the side |

`k` is how round things look (0.34 is the house value): an ellipse's width over its height.

## Things

| piece | parameters | about |
|---|---|---|
| `airliner` | x, y, scale?, reverse? | an airliner side on, nose left, 230 long at scale 1; `reverse` opens a thrust reverser |
| `nacelle` | x, y, length, radius, reverse?, blades? | an engine pod from the front left |
| `wingMount` | x, y, kind? swept or straight | a piece of wing seen from below, with a pylon when swept |
| `turbopropBody` | x, y | a turboprop nacelle body (draw a `propeller` in front of it) |
| `turbojet` | x, y | a slim turbojet with its hot jet |
| `propeller` | cx, cy, r, n, k?, phase? | a propeller with a red spinner |
| `jet` | x, y, length, h | a hot jet with shock diamonds |
| `testEngine` | cx, cy, r, depth, blades?, cone?, ground? | an engine on a test stand; `cone` paints a spiral on its nose |
| `hailGun` | x, y, angle, shots? | a gun on a stand firing hailstones at the given distances |
| `turbineBlade` | x, y, h, film?, cooling? | a turbine blade on its root, with a cooling film or cooling arrows |
| `discSlot` | y, width, bottom, slotX, slotWidth | a strip of a turbine disc with a blade slot |
| `fanFace` | cx, cy, rx, ry, n | a fan seen in an intake |
| `wheel` | cx, cy, r | a tyre and wheel |
| `worker` | x, y, h, point? | an airport ground worker in a hi-vis vest, feet at (x, y) |

## Settings

| piece | parameters | about |
|---|---|---|
| `runway` | y, width, bottom | a runway seen from the side, grass beyond |
| `ground` | y, width, bottom | a strip of grassy ground |
| `cloud` | cx, cy, w, dark? | a cloud or storm cloud |
| `rain` | x, y, n, spacing, length | rain streaks |
| `hail` | x, y, r | a hailstone |
| `flame` | x, y, w, h, lean? | a flame tongue |
| `hotGas` | width, height | hot gas streaming past, filling the picture |
| `group` | x?, y?, scale?, items | pieces moved and scaled together (up to two levels) |

## Everyday things

Each is drawn at a nominal size and placed with `x`, `y` and `size` (or `h`, `w`); the anchor is named in the last column. `flip` mirrors it. Colours (`shirt`, `color`): `red`, `blue`, `green`, `yellow`, `white`, `grey`, `black`.

| piece | parameters | about, and where (x, y) is |
|---|---|---|
| `person` | x, y, h?, pose? stand, point, hold or sit, shirt?, flip? | a person in casual clothes, feet; `hold` puts an arm out: the hand is at about (x+16, y-61) at h 100 |
| `hand` | x, y, size?, flip? | a hand side on, palm down, fingers right; the wrist |
| `plugSocket` | x, y, size?, plugged?, flip? | a wall socket, with a plug and cable unless `plugged: false`; its centre |
| `switch` | x, y, size?, on? | a wall rocker switch; its centre |
| `bulb` | x, y, size?, lit? | a light bulb, lit with a halo; the foot of its cap |
| `battery` | x, y, size?, flip? | a cylinder battery lying down; its left end |
| `tap` | x, y, size?, flow?, flip? | a tap on a wall with running water; where it meets the wall |
| `kettle` | x, y, size?, steam?, flip? | an electric kettle on its base; the foot of the base |
| `thermometer` | x, y, size?, level? | a thermometer filled to level 0..1; the bulb's foot |
| `clock` | x, y, size?, hour?, minute? | a wall clock; its centre |
| `deskFan` | x, y, size?, color?, flip? | a desk fan on a stand; the base's middle |
| `hairDryer` | x, y, size?, color?, kind? dryer or heatGun, flip? | a hair dryer or a heat gun side on, nozzle right; under the handle |
| `handDryer` | x, y, size?, blowing? | a wall hand dryer blowing warm air down; the top of its plate |
| `car` | x, y, size?, color?, flip? | a car side on, nose right; the ground under its middle |
| `bicycle` | x, y, size?, color?, flip? | a bicycle side on; the ground under its middle |
| `sun` | x, y, size? | the sun with rays; its centre |
| `snowflake` | x, y, size? | a snowflake; its centre |
| `drop` | x, y, size? | a water drop; its foot |
| `tree` | x, y, size?, flip? | a leafy tree; the foot of its trunk |
| `house` | x, y, size?, flip? | a house; the ground under its middle |
| `factory` | x, y, size?, smoke?, flip? | a factory with a chimney; the ground under its middle |
| `tank` | x, y, w?, h? | a storage tank on legs; the ground under its middle |
| `bottle` | x, y, size? | a bottle; its base |
| `bucket` | x, y, size?, full? | a bucket, with water when `full`; its base |
| `machineOutline` | x, y, w?, h?, color? | the subject's own side outline, from its turned shapes, fitted into w by h; the top left. For "kinds" rows next to other things |

| `vacuumCleaner` | x, y, size?, color?, hose? front or back, flip? | an old canister vacuum cleaner on runners; `hose: "back"` fixes the hose to the blowing end; the ground under its middle |
| `poster` | x, y, w?, h?, color? red, blue or green | an old poster or advertisement (aged paper, printed border, rays); put pieces on it; its top left |
| `hills` | y, width?, bottom?, wind? | rolling green hills from y down to bottom; `wind` draws moving air over them |
| `train` | x, y, size?, color?, flip? | a passenger train side on, nose right; the rail under its middle |
| `ship` | x, y, size?, flip? | a cargo ship side on, bow right, on the water; the waterline under its middle |
| `pipeRun` | points, r?, color? grey, red, blue or yellow, flanges? | a pipe run through points with flanges at its bends |

| `blender` | x, y, size?, color?, drink?, fill?, flip? | a countertop blender with a see-through jar and a drink; under its base |
| `mixer` | x, y, size?, color?, flip? | a stand mixer with its bowl; under its base |
| `toaster` | x, y, size?, color?, toast?, flip? | a toaster with toast sticking out; under its middle |
| `cup` | x, y, size?, color?, steam?, flip? | a mug, steaming if steam; its base |
| `drinkGlass` | x, y, size?, drink?, flip? | a tall glass with a drink and a straw; its base |
| `bowl` | x, y, size?, color?, food? | a bowl with food; its base |
| `fruit` | x, y, size?, kind? apple, orange, banana or strawberry, flip? | a piece of fruit; its base |
| `iceCubes` | x, y, size?, count? | two or three ice cubes; their base |
| `barCounter` | x, y, w?, h? | a cafe bar counter; the left end of its top |
| `cook` | x, y, h?, pose?, shirt?, flip? | a cook in a white apron and hat (poses as person); the feet |
| `handBlender` | x, y, size?, color?, flip? | a hand (stick) blender; its bottom tip |

Places:

| piece | params | draws; (x, y) is |
|---|---|---|
| `labBench` | x, y, w? | a lab bench with flasks, test tubes and a stand; the left end of its top |
| `stage` | x, y, w?, h? | a stage with curtains and a spotlight; the left end of its front edge |
| `shopCounter` | x, y, w? | a shop counter with a till; the left end of its top |
| `oldTV` | x, y, size? | an old television on legs showing a picture; the floor under its middle (size its width, 60) |
| `workbench` | x, y, w? | a workshop bench with tools on the wall; the left end of its top |
| `classroomBoard` | x, y, w?, h? | a classroom board with chalk drawings; its top left |

Drinks (`drink`, `food`): smoothie, green, milk, juice, water, coffee. `machineOutline` now draws the subject itself, as the build sees it from the opening view, with its inner parts.

Weather and nature already in the library: `cloud`, `rain`, `hail`, `gust`, `flame`. The aeroplane is `airliner`. The subject itself, small, is `machineOutline`.

## Seeing the pieces

`py scripts/contact_sheet.py` writes a page that draws every prop and flat piece (`reference/library-sheet.html`; with `?side=scene`, the settings too), and the prop lists above, again after the library changes.

## Composing a picture

The rules are in `spec.md` (Pictures) and the five compositions in `authoring.md` (section 10). While choosing props:

- One thing, or a tight group, floating on the paper. Look first for a prop that fills a picture by itself: `reverserEngine`, `engineFront`, `tailFan`, `oldBook`, `paintedBoard`, `gasRing`, `crtTv`, `groundBlock` with things on it, `wellSection`.
- `flowArrow` shows what moves. Give it a `width` of about a fifth of the machine's height, and a `face` when it should not face the reader.
- Things of like size together; enlarge a small one with `scale` when it is the subject.
- A person holding a thing: `"right": [x, height, z]` sends the hand there, measured from the person's feet; put the thing at the same place. `sleeveHands` and `handsDown` are hands alone.
- Never draw a real, named person or a brand.
- When the library has nothing for your topic, put the thing together with `made`, or choose another topic or fact. Never leave a box or a fact without a picture.
- `examples/*.json` hold twenty-five pictures to look at.
