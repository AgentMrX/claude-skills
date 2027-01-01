# The Blender file: the step `blender`

    face3d.py blender --project DIR                      deliver/head.blend, checked, about 15 seconds
    face3d.py blender --project DIR --render             and a picture (work/sheets/blender.jpg), 1 to 5 minutes
    face3d.py blender --project DIR --render --width 1600 --samples 256

It is optional. The page does not need it. Offer it to people who say they use Blender or want to animate, light or print the head.
Blender is free (blender.org). The step is tested with 5.3 and written for 4.2 and newer; if an older one fails, take the newest. It is
found in Applications or on the PATH, or set `BLENDER=/path/to/blender`.

The file is made from `page/data`, so **run `pack` first**, and run `blender` again after every new `pack`. Whatever is wrong with the shape,
the skin or the hair in the page is wrong here too: cure it there, not in Blender.

## What is in the file

- **Head controls**: an empty drawn as a circle round the head. Select it (by its name in the list at the top right), open *Object Properties > Custom Properties*, and pull:

| group | what |
|---|---|
| `Mood: …` | the moods of the page, 0 to 1; mix two at half strength for something in between |
| `Eyes: Blink left/right`, `Look sideways`, `Look up`, `Pupil size` | the lids run over the eyeball and take the lashes along |
| `Head: Turn`, `Nod`, `Lean` | the neck follows; its lower end stays in the shirt |
| `Face: …` | single movements, the same sliders as in the page; most go from -1 to 1 |
| `Skin: Redness`, `Shine` | 0 = as photographed |
| `Hair: Grey` | -1 = every hair dark, 0 = as in the videos, 1 = every hair grey |
| `Beard: Length in mm` | only when there is a beard |
| `Wear: Shirt`, `Glasses` | 0 or 1 |
| `Light: Set` | 1 studio, 2 window, 3 evening; `Turn around` moves the lamps round the head |

  "Left" and "right" are the person's own.
- **Numbers in between (leave alone)**: another empty, not selectable in the view. It computes; do not touch it.
- **Skin** has shape keys under the names used for face capture (`jawOpen`, `mouthSmileLeft`, `eyeBlinkRight` …), so a recording from a phone
  or an add-on can drive them.
- Hair, brows, lashes and beard are **hair curves** that hold on to the skin. They can be combed in Sculpt Mode; the tie to the skin stays.
- Three sets of lamps, a camera with 85 mm, Cycles, a *Read me* in the text editor.

**No scripts.** Every control works through plain drivers and geometry nodes. Blender's question "allow scripts?" can be answered with no.

To animate: put the mouse over a number in Custom Properties and press I. Go to another frame, change it, press I again.

## What the check does

After saving, the file is opened again with scripts switched off. Every control is moved, the points of the skin are measured, and everything is
put back. "14 checks passed" is what you want. A line with `BAD` names the control and what it did. Read it to the person only if you cannot
cure it.

## Look at the picture

`--render` uses the front view with studio light. Look for:

- **Eyes**: a small light in each, wet edge, the white of the eye not brighter than the teeth. Black eyes = the front of the eye is
  opaque: a render engine other than Cycles is set.
- **Hair**: single hairs at the outline. A helmet = too few or too thick hairs (see `hair.md`).
- **Brows**: on the bone, the same colour as the hair or a little darker. A second, painted brow below = `pack` ran before `hair`.
- **Shirt**: no skin through it, no gap at the neck.
- **Skin**: soft at ears and nostrils, pores at the cheeks. Wax = shine too high or a blurred colour map: `skin-eyes.md`.

It looks a little different from the page: real light bounces between hair, skin and shirt here. Both are right.

## When it fails

| what you see | cure |
|---|---|
| STOP "Blender is not on this computer" | install it, or leave the step out |
| STOP "there is no page yet" | run `pack` |
| STOP with a piece of program text | usually an old Blender. Read the first line, check `blender --version` (4.2 or newer) |
| warnings about `use_nodes` | harmless; older versions need that line |
| the render takes very long | `--samples 48`, `--width 640`; Blender uses the processor when no graphics card is set up in its Preferences |
| the viewport is slow | *Material Preview* instead of *Rendered*; hide `Hair` with the eye symbol while posing |
| hair is missing in the viewport | it appears after the first change of a control or after a second in *Rendered* |
| everything is tiny or huge in another program | the file is in Blender metres: the head is as large as in life |

## Going on from here

- **Another program** (Unreal, Unity, Cinema 4D): export *Skin*, eyes, teeth and shirt as glTF or FBX. Shape keys go along; the lids that run
  over the eyeball and the neck do not (they are geometry nodes): apply those modifiers first, or use the page's own `deliver` files.
- **3D printing**: `face3d.py deliver` makes a better file for that: closed, with thickness.
- **Privacy**: the file holds the person's face in full detail. Give it only to the person. Do not upload it anywhere to "check" it.

Not carried over from the page: the camera-like fourth light, the small corrections for two moods at once, and the rule that keeps the
lips in front of the teeth in extreme mixtures. If the teeth cut through a lip, pull `Face: Chin, up, down` back a little.
