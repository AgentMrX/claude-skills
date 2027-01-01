# The page

Read this when you pack, check, change or deliver the page. It explains what each file does, what to look at, what goes
wrong and which key cures it.

Contents: 1 The two steps · 2 What to look at · 3 Faults and cures · 4 When the page does not start · 5 The test interface ·
6 What `minGap` means · 7 The files · 8 The data pack · 9 `look`: colours and defaults · 10 Changing the page · 11 Delivery ·
12 Browsers and phones

## 1 The two steps

| step | does | time | result |
|---|---|---|---|
| `pack` | collects head, moods, skin, eyes, hair, shirt and glasses into one data pack, starts the page on a desktop and a phone size | 20-45 s | `page/`, `work/sheets/pack.jpg` |
| `deliver` | joins the page into one file, opens it from the disk, takes six pictures, writes the report | 10-25 s | `deliver/head.html`, `deliver/*.jpg`, `deliver/report.md`, `work/sheets/deliver.jpg` |

`pack` builds in `page.next/` and only replaces `page/` when the page started without an error, so a failed run never destroys
a working page. `--no-test` skips the start, `--light` packs 60,000 strands and 2048 maps. Look at the page with
`face3d.py serve`. Opening `page/index.html` with a double click does not work: browsers refuse to load modules from the disk.
`deliver/head.html` does open that way.

The page holds no number of a person. Everything personal is in `page/data/`. Never write a fix for one person into `js/`:
fix the step that made the data.

Keys in `project.json`, set with `face3d.py set tune.pack.KEY VALUE`:

| key | default | meaning |
|---|---|---|
| `pack.strands` | 110000 | most strands on the scalp. Fewer: smaller file, faster phone. Below 50,000 the scalp starts to show |
| `pack.face_map` | 4096 | size of the face map. 2048 saves about 5 MB and costs the pores in close view |
| `pack.lip` | measured | colour of the lips divided by the colour of the skin, `[r, g, b]`. Usual for fair skin: `[.86, .54, .65]` |

## 2 What to look at

Open `work/sheets/pack.jpg` with the Read tool first, then take your own pictures (section 5). Judge at three sizes: the whole
head, the face, and eyes and mouth alone. A fault that only shows in one size is still a fault. Go through this list:

1. **Eyes.** Both look at you in the calm face. The lids touch the ball without a gap or a bright line. The white is not
   whiter than the brightest skin and gets darker towards the corners. One small lamp mirror in each eye, at the same place.
2. **Lips.** The red ends softly at the edge. No hard line, no lipstick pink. Closed lips touch along the whole width.
3. **Skin.** Pores and small spots in close view; no grey, no plastic shine; the shadow side is warm, not black. The seam
   between face map and head map (in front of the ears, across the crown) must not show.
4. **Hair.** Roots sit on the skin. No bald line, no floating strand, no helmet edge at the forehead. From the side the neck
   hair ends where it does in the videos.
5. **Moods.** Click through all. Then close the eyes in each (`blink: 1`): both eyes must close.
6. **Sliders.** Each at both ends, in the calm face.
7. **Side, half side and back**, in skin and in clay. Clay shows errors of the shape that the skin hides.
8. **Four lights.** Studio, Window, Evening, Camera. "Camera" is the light of the videos: use it to compare with a photo,
   never to judge beauty.
9. **Glasses** in every mood, from the front and at 35 degrees.
10. **Phone**: head above the panel, nothing cut off.

A sheet of all moods, ready to use:

```python
import cv2, json, numpy as np
from browser import Browser, serve
with serve('PROJECT/page') as url, Browser((900, 700)) as b:
    b.open(url)
    b.ev('face3d.test.camera({yaw: 20, dist: 70, target: [0, 0, 2]})')
    row = []
    for m in b.ev('face3d.test.info().moods'):
        b.ev(f'face3d.test.set({json.dumps(dict(mood=m, blink=0))})')
        print(m, b.ev('face3d.test.minGap()'))
        b.picture('t.png', 440, 520)
        row.append(cv2.imread('t.png'))
```

(`scripts/lib` must be on `PYTHONPATH`.)

## 3 Faults and cures

| what you see | cause | cure |
|---|---|---|
| lips pink or violet | lips measured under coloured light | `pack` limits this and prints a WARN. If still wrong, set `tune.pack.lip` |
| lips patchy | the red is painted unevenly in `tex/face_albedo.png` | look at the map; repeat `skin`; do not cover it in the page |
| skin grey or dead | room light left in the skin map, or `look.skin` too dark | compare the cheek with the photo in "Camera" light; repeat `skin` |
| skin like plastic | relief map missing or flat | is `tex/face_normal.png` there? Slider Look, Shine is only a matter of taste |
| red or orange brows | brow colour of `hair.npz` (group 1) | step `hair`, colour of the brows |
| thin bare line across the crown | hair paint ends at the edge of a map | `pack` fills the edges; if it still shows, `*_scalp.png` has a hole in the used part |
| bald patches | roots missing in `hair.npz` | step `hair`; the slider Fullness only hides it |
| hair looks like wire, stiff | strands too thick or all of one colour | widths and `C0` in `hair.npz` |
| hair buried after a new head | hair made for the old head | `pack` stops with a stamp message: run `hair` and `wear` again |
| lids do not close in one mood | that mood holds the lids open | `blink_fix` in `moods.npz`: repeat `moods` |
| white gap between lid and eye | eye centre and lids disagree | WARN about the eye centre in `pack`: repeat `head` |
| teeth through the lip | lips closer to the teeth than .01 cm in the data | the page pushes them out; if `teeth` in `minGap` is negative, look at the mood itself |
| glasses cut into the cheeks | `lift` of the mood too small | repeat `wear` after `moods`; `tune.wear.glasses_move` |
| shoulders poke through the shirt | shirt from an older head | repeat `wear` |
| very dark or very light person looks wrong | exposure | the page opens up to 1.35 times for dark skin by itself; sliders Light, Exposure |
| shirt hides the chin | long neck or low collar line | step `wear` |
| a mood looks weaker than in the video | the mood in `moods.npz` | the slider Amount goes to 120 %; do not go further, folds start to cut |

Order of repair: head, moods, skin, eyes, hair, wear, pack. Repairing in the page what is wrong in an earlier step costs time
twice, because the next `pack` brings it back.

## 4 When the page does not start

`pack` prints the message of the browser. What it means:

| message | meaning |
|---|---|
| `missing in the data pack: NAME` | an array that the page needs was not packed. Page and `pack.py` are from different versions: run `pack` again |
| `data/... is missing (404)` | `page/data` is not complete: run `pack` again |
| `This page and its data are from different versions` | same cure |
| `THREE.WebGLProgram: Shader Error` | a shader was changed. The text names the line. Usual reasons: `#define` not on its own line, a comma missing in a list of numbers, a whole number where a decimal is needed (`1.` not `1`) |
| `This browser has 3D graphics turned off` | no WebGL2. On a server without a graphics card the software path is used and the start takes up to a minute |
| `page not ready after 90 s` | too slow (software graphics) or an endless wait; open the page yourself and look at the console |
| `No Chrome, Chromium or Edge found` | install one, or `CHROME=/path/to/browser`. Packing works without it, but nothing is tested |
| `the browser closed` | not enough memory, or another program ended it. Try again alone |

Dark dots or thin dark lines that follow the edges of triangles come from a negative number under `pow()` in a shader.
Always write `pow(max(x, 0.), y)` or `pow(saturate(x), y)` when `x` comes from a point of the mesh.

## 5 The test interface

`window.face3d.test` exists in the page and in the single file.

| call | does |
|---|---|
| `ready` | true after the first drawn picture |
| `info()` | moods, sliders with limits, names of wear items, strands, points, lights, guesses, frames drawn |
| `set({...})` | changes the state at once, without blend and without small movements. Keys you leave out keep their value; `mood` clears the sliders. An unknown key is an error |
| `camera({...})` | camera for `render`, either `{yaw, pitch, dist, fov, target}` in degrees and cm, or a solved frame `{R, t, f, cx, cy, w, h, crop: [x, y, w, h]}` |
| `render(w, h)` | picture without the panel as data address; in Python `Browser.picture(file, w, h)` |
| `minGap()` | free space between the parts, section 6 |

Keys of `set`: `mood`, `strength` 0-1.2, `sliders {id: value or [left, right]}`, `blink` 0-1 or `[left, right]`, `gaze [side, up]`
in degrees (plus = to the person's left, up), `head [turn, nod, tilt]` in degrees, `light` (name, or `{set, fixed, key, fill, ...}`;
`fixed: true` lets the lamps stand still beside the camera), `sh` (measured light of one frame, 9 colours), `tone`
(`'Camera'` or anything else for the film look), `view` (`skin`, `clay`, `wire`), `hair` true/false, `wear {name: true/false}`,
`beard` in mm, `set {id: value}` for every other control (names in `js/settings.js`).

Left and right are always those of the person. The first number is the left side.

For a solved frame, remove the lens distortion from the photo first; the page has no `k1`.

## 6 What `minGap` means

All lengths in cm. Set the state first, then call it.

| value | meaning | good | bad |
|---|---|---|---|
| `lids` | smallest distance of the lids from the eyeball | .022 (the page holds it there) | below 0 |
| `teeth` | smallest distance of the outside of the lips from the teeth and gums | .01 or more | below 0 |
| `glasses` | smallest distance of the frame from the skin in front of the ears; 9 = no glasses on | above -.02 | below -.03 |
| `open.L`, `open.R` | gap between the lids | calm about 1.2; full blink below .4 | above .5 with `blink: 1` |
| `turned` | small faces of the skin turned by more than 100 degrees against the calm head | below 700 | see below |

`open` does not reach zero when the eyes are closed: the lid lines lie on the outer edges of the lids, which overlap. Look at
the picture too.

`turned` counts folds. A closed eye alone gives about 450, rolled lips 450-650, a mood with closed eyes up to 1200. These
folds lie inside the lid and the lip and do not show. Compare a slider or mood with these numbers, and look closely when one
is much higher than its neighbours. Do not use it as a hard limit.

## 7 The files

| file | holds |
|---|---|
| `index.html`, `style.css` | places and looks of the interface |
| `js/main.js` | the viewer: loads, builds, keeps the state, camera, one step per picture |
| `js/pack.js` | reads the data from `data/` or out of the single file |
| `js/shape.js` | calm head + moods + sliders + blink on the processor, only when something changed; keeps lids on the eyes and lips in front of the teeth |
| `js/skin.js` | skin shader: colour, relief, two gloss layers, soft light under the skin, film look |
| `js/eyes.js` | white, iris with depth, clear cornea, wet edge, shadow of the lids |
| `js/hair.js` | hair, brows, lashes and beard as ribbons |
| `js/things.js` | teeth, gums, shirt, glasses, lenses |
| `js/glsl.js` | shader parts that several files share: head pose, room light, lamps, tone curves |
| `js/studio.js` | the four light sets and the shadows |
| `js/post.js`, `js/glass.js` | contact shadows, glow, grain, colours; the glass of the panel |
| `js/life.js` | blinks, breath, wandering eyes |
| `js/settings.js` | every control that is not a face slider: name, limits, start value |
| `js/ui.js` | panel, pads, buttons, keys |
| `js/test.js` | the test interface |
| `vendor/` | three.js r187, unchanged, with its licence |
| `assets/sliders.json` | the 24 face sliders |

State: `view.state` holds mood, strength, view, light set, wear. `view.set` holds the plain controls. `view.diff` holds what the
user changed on the face, as difference to the start value of the mood. That is why a mood stays exact until somebody moves a
slider, and why a changed slider fades when another mood is chosen. Nothing is kept in the address, in cookies or in the
storage of the browser: a reload shows the calm face again.

## 8 The data pack

`page/data/pack.json` describes `geo.bin`, `hair.bin` and `tex/*.jpg`. Every array has `buf, off, type, shape`.

- Lengths in cm, x to the person's left, y up, z to the front. Angles in degrees.
- `meshes`: `skin`, `gums`, `teeth_up`, `teeth_lo`, and one per wear item. `weld` names points that are the same point on both
  sides of a seam.
- `morphs`: points that move, as whole numbers times `scale`. `mood.*` are the moods, `ex.*` the personal movements behind the
  sliders.
- `moods[].start`: where the sliders stand in that mood. `moods[].source`: `frame` = shape measured in a video, `numbers` =
  only the strength measured, `recipe` = not seen, general movement on this face.
- `eyes`: centre, radius, `profile` (distance of the surface from the centre in steps of 3 degrees), iris, lid lines.
- `hair.groups`: `scalp`, `brow`, `lash`, `beard`; positions as whole numbers in `box`; strands are shuffled, so the first n are
  an even thinning.
- `wear`: `{name, kind: 'glasses' or 'cloth', label, mesh, lift, pivot, parts}`. `parts` is a list, one entry per part number of
  the mesh: `{color, rough, coat, metal, sheen, bumps}` or `{color, lens: true}`. `lift` is `{mood: [up cm, forward cm, pitch
  degrees]}`. Glasses start off, cloth starts on.
- Anything that is missing is left out without an error: no beard, no glasses, no shirt, no relief map.

The light `look.sh` holds nine colours in the order `[1, y, z, x, xy, yz, 3zz-1, xz, xx-yy]`, in the head frame of the calm
front view. Light on a surface with direction n is the plain sum of `colour x term(n)`.

## 9 `look`: colours and defaults

Each step writes its own file in `work/look/`; `pack` joins them. All colours linear, 1 = white paper.

| name | from | when missing | meaning |
|---|---|---|---|
| `skin` | skin | `[.42, .24, .17]` | mean colour of the cheek. Also sets film look and exposure |
| `lip` | skin | no correction | lips divided by skin |
| `sh` | skin | plain soft light | light of the videos, for the set "Camera" |
| `enamel` | eyes | `[.62, .56, .46]` | teeth |
| `pupil` | eyes | .34 | radius of the pupil divided by the radius of the iris |
| `gloss` | nobody yet | .5 | start value of the slider Shine, 0-1 |
| `pores` | nobody yet | 1 | start value of the slider Pores, 0-2 |
| `beard` | hair | 1.5 | length in mm at the start, 0 = shaved |

`lipTint` is made by `pack`: the factor that brings the lips of the map to `lip`. At its end `pack` draws the finished page like some of the
photos and corrects two things that depend on the way the page draws: `lipTint`, and `hairDye` (one factor per colour for all hair on the scalp, so
that it is as dark beside the cheek as in the photos). The printed line says how far off it was. With `tune.pack.lip` set, the lips stay as given.

## 10 Changing the page

- **A new face slider:** one entry in `assets/sliders.json`: `pos` and `neg` name the movements (without `_L`/`_R`) and how far;
  `pair` lets the sides differ. Run `pack`. Check both ends with `minGap`.
- **A new plain control:** one `P(id, name, min, max, start, unit)` in `js/settings.js`, then use `this.set.id` in `applyLight` or
  `applyLook` in `js/main.js`. The panel, the reset and the test interface follow by themselves.
- **A new light:** one entry in `SETS` in `js/studio.js` and its name in `light.sets` in `pack.py`. Take a set as a pattern. Check
  it on fair and on dark skin.
- **Something else to wear:** put `NAME_V, NAME_F, NAME_UV, NAME_part` into `work/wear.npz` and `NAME` into `work/wear.json`. No
  change of the page.
- **Text:** all words are in `js/ui.js`, `js/settings.js`, `assets/sliders.json` and `index.html`. Translate there.

`js/` is copied by `pack`. While you try something, change `assets/page/js/`, run `pack --no-test`, reload.

Import lines must keep one of these forms, or `deliver` stops: `import { a, b as c } from './x.js'`, `import * as A from './x.js'`,
`export const|let|function|class`, `export { a, b }`. No `import()` and no `await` outside of a function.

## 11 Delivery

`head.html` needs no server, no internet and no other file. It asks nobody for anything: its own rule
(`Content-Security-Policy`) forbids every connection. `deliver` proves it by opening the file from the disk and listing requests.

- Usual size 35 to 45 MB. Above 40 MB there is a WARN; `deliver --light` gives about 27 MB with slightly thinner hair and
  coarser pores.
- The data is stored without loss: numbers as differences, byte by byte, then deflate. `pack.js` undoes it.
- `report.md` lists what was guessed, which moods were seen, the numbers of `gate`, and the weak places. Tell the person about
  the guesses in your own words.
- **A head is as private as a photo of the face.** Ask before the file leaves the computer. Never upload it to test it.
- Phones: send the file to the phone and open it in the browser, not in the preview of a mail or chat program. Previews often
  show nothing because they do not run scripts.

## 12 Browsers and phones

| browser | state |
|---|---|
| Chrome, Edge 103 or newer | tested in Chrome, main target. Phones only as a small Chrome window, not on a real one |
| Safari 16.4 or newer | not tested. It has every feature the page uses |
| Firefox 113 or newer | not tested. Only standard features are used and there are no modules to load |
| older ones | show one sentence that says why |

On phones the page takes at most half the strands, maps of 2048 and 2.2 million pixels. When the page draws fewer than
about 28 pictures per second, it lowers its resolution by itself. When the system takes the graphics memory away, the page says so and offers
to load again. People who ask their system for less movement get no idle movement and no blends.

Keys: arrows turn the view, Page Up and Page Down come closer and move away, `1` to `9`, `0`, `-` and `=` choose the
moods, `g` glasses, `r` front view, `p` panel. On a slider, Backspace goes back to the start value; so does a tap on its number.
