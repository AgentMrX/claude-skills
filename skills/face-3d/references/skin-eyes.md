# Skin and eyes: the steps `skin` and `eyes`

Read this when you look at `skin.jpg` or `eyes.jpg`, and when the person says "that is not my colour", "I look sick", "waxy", "blotchy", "empty eyes".

    face3d.py skin --project DIR            3 to 6 minutes
    face3d.py skin --project DIR --fast     half the frames, a small map: a first look, never for the result
    face3d.py eyes --project DIR            under a minute, always after skin

Both need the frozen head and the solved cameras. If those are wrong, no key in this file helps: a head that is 2 mm off smears the brows, doubles the
lashes and washes out the pores. **Look at `cameras.jpg` and `head_clay.jpg` before you tune colour.**

## What the steps do

1. About 48 sharp frames all round the head are chosen, near ones first, and laid on the map of the face.
2. **Light away.** For every frame the light is solved as nine numbers (which direction is how bright and which colour), together with one skin colour
   that all frames share. What is left after dividing is the skin itself, without shadow and without the colour of the lamp.
3. **Slow colour** (redness, tan, shade of the beard) is the middle value of many frames. A shadow or a hand in some of them does not get through.
4. **Fine detail** (pores, moles, hairs of the brow, lip lines) comes from the one sharpest frame for each place, never from an average. Averages look clean
   and dead.
   People move their brows all the time while they film, often by half a centimetre. So the brows of all frames are first laid on each other (line
   `left brow: 30 of 48 frames agree, moved by up to 0.40 cm`, an invented example); a frame whose brow does not fit is hardly used there.
5. **Closed upper lids** come from the frame with the eyes shut, laid on the head with its lids shut. Creases are taken out: the page folds the lid itself.
6. Places nobody filmed get the person's own cheek: its colour runs in from the sides, its grain is grown over the gap. This becomes a GUESS line.
7. Relief (pores that catch the light) is made from the fine detail, gloss from the part of the face.
8. The room light of the videos is kept in `work/light.npz` and becomes the light "Camera" on the page.
9. `eyes` measures iris and white **as a ratio to the skin beside the eye**, because the brightness of a film cannot be trusted, but a ratio can.

Everything is measured against white paper = 1.0. Usual values: pale skin .55 .35 .28 (red, green, blue), medium .42 .24 .17, dark .12 .06 .04. The white of
the eye is about .45, not 1. Teeth are about .6 .5 .4. Whoever paints eyes and teeth pure white gets a doll.

## Look at `skin.jpg`

Open it in full size. **Top:** the map of the face, the map of the back of the head, and what was measured (yellow) or filled in (dark; eyes, nostrils,
mouth and hair are always dark). **Middle:** frames that the step has not used, each as photo, drawing, and difference (grey = equal). The drawing has no
eyes and no hair, so those are bright in the difference; the skin should be even grey. **Bottom:** one cheek close up, photo and map, and its relief.

- **One even tone** over forehead, cheeks and chin? Slow change is real (red nose and cheeks, grey beard zone). An edge you can follow with a finger is not.
- **No light in the map:** no dark side, no shadow under nose, chin or brows, no white shine on forehead and nose.
- **No strangers:** no hair at the edges, no collar, no glasses, no background colour round the ears and the jaw.
- **Pores** at 3 cm width? Moles where the photo has them, once and not twice?
- **Brows** made of hairs, as dark as in the photo?
- **Upper lids** skin, not a painted eye?

## The printed lines

| Line | Good | Else |
|---|---|---|
| `pixels per cm of skin` | over 100 | 50 to 100: pores are weak. Under 50: film closer (30 cm) or in 4K |
| `light of every frame found, left-over` | under 15 % | hard lamps, or light that changed while filming |
| `hair differs from skin by` | over 1.5 | light, grey or shaved hair: check the edge of the hair in the map |
| `likeness` of the views | over .6 | the frames do not agree: cameras or head are not good enough |
| `views moved by` | under 1 mm | the same; over 2 mm go back to `cameras` |
| `closed eyes: frame .., lids shut` | over .6 on both sides | see "lids" below |
| `measured skin` | over 85 % | says which side is weak: ask for that side |
| `kept out of every step` and `not used for the skin`: cheek colour | within 10 % | a coloured lamp stands in the room |
| `other light, not judged`: cheek colour | any | a clip that was not filmed for the skin. It says something about its lamps, not about the skin |
| `skin from c1, c4; 43 frames of other clips left out` | | the maps come from the clips with soft light; others only fill directions that are missing |
| `radius measured .. in the head` (eyes) | within 10 % | see "iris" below |

## What goes wrong, and the cure

Keys are set with `face3d.py set tune.skin.KEY VALUE` (or `tune.eyes.KEY`), then run the step and `build`.

| You see | Most likely | Do this |
|---|---|---|
| Whole face too light or too dark | exposure of the film against paper is a guess | `tune.skin.level` 1.1 or .9. One number for all, start with a tenth |
| One side of the map darker or of another colour | a lamp of its own colour, or a screen | find the frames: `look` at both sides; leave the bad ones out with `tune.skin.drop '["c1:120","c1:135"]'`; if all are like that, ask for daylight |
| Large soft blotches | few frames, or frames from another day | `tune.skin.even 1.3` smooths tone more (1 = usual, 0 = off). Not over 1.5: the person loses the red cheeks |
| The face is all one tone, like make-up | too much evening | `tune.skin.even .6` |
| A sharp mark or a second mole | one frame was laid wrongly | the sheet names the frames; `drop` the one, run again |
| Hair, collar or a hand on the skin | matte or class picture wrong in one frame | open `work/mask` and `work/seg` of that frame, then `drop` it |
| Smooth as plastic | frames blurred or too small | `skin` says so in pixels per cm. More light and 30 cm distance are the only cure. `tune.skin.views 64` helps a little |
| Pores like leather, dirt in the pores | relief too strong for this skin | `tune.skin.relief .6`. First look at the page with Pores at 100 % and light "Studio" |
| An eye painted on the closed lid, or lashes on it | the wrong frame was taken as "eyes shut" | find a frame with softly shut eyes: `tune.skin.shut c2:415` (clip and frame number) |
| Dark line or pale stripe above the shut eye | squeezed lids in that frame | the same: another frame, softly shut, not squeezed |
| No frame with shut eyes | not filmed | the lid gets the colour round the eye and the grain of the cheek. It looks right when open, plain when shut. Say it is a guess, offer to film 3 seconds |
| A dark smudge under the outer end of a brow, or a straight cut through it | shade under the brow bone in a side view, taken for hair; or the frame that gives the brow does not see its end (the line `right brow, left brow, lips from ..` names the frames) | `drop` that frame. If it comes back: a sharp frame half turned to that side is missing, film clip 1 slower |
| Brows half pale | very fair brows, or brows hidden by hair or glasses | look at the frame; `drop` the ones with glasses |
| Skin yellow or green all over | coloured walls or lamp in every frame | the light is solved without a colour chart. Ask for a frame at a window with a sheet of white paper beside the face; until then correct on the page |
| Skin good in the map, wrong on the page | not the map: the light or the shine of the page | `compare --what face --plain` draws the bare map in the light of the frame. Fault gone = page. Fault stays = map |

## Beard shadow

Stubble is part of the skin map. If the page also grows a beard, the same stubble is there twice and looks dirty. For less than about 1 mm keep the hairs off
(`face3d.py set answers.beard no`) or thin them (`references/hair.md`). Never remove the blue-grey tone from the map: it is what makes a shaved chin look real.

## Look at `eyes.jpg`

**Top:** for each eye the two best shots and the weakest one that was used; green = the edge of the iris that was found, yellow = the pupil, blue = the lids of the head. **Middle:** photo, and the same
photo with the new eye put in. **Bottom:** iris and white as flat discs, the person's left eye first.

- The **green ring lies on the outer edge of the iris**, in all shots. This is the most important check: size and colour hang on it.
- The colour is right **beside the photo**, not by itself. Brown eyes are much darker than one thinks: .05 of paper is normal.
- No lamp, window or phone in the iris. The page adds its own reflection; a baked one stays when the head turns, and the eye looks like glass.
- The white is a light grey, a little pink at the corners. Never whiter than paper, rarely darker than the cheek.
- The blue line follows the lids. If it does not, the head is wrong there, not the eye: `references/shape.md`.

| You see | Do this |
|---|---|
| Ring lies beside the iris in the third picture of an eye | shots in which the ring does not part dark iris from white are thrown out by themselves (`parts` in eyes.py), so this means that no better shot was there: iris too dark and streaky is the result. Film clip 1 again, ten seconds into the lens |
| Ring too large or too small in one eye | clip 1 has closed or side-looking eyes: `tune.eyes.frames 20`; else ask for ten seconds into the lens at 25 cm |
| Iris too dark or too light on the page | first `compare --place eye_L`: lid shadow makes eyes dark too. Then `tune.eyes.iris 1.2` or `.85` |
| Eyes glow, or look dead grey | `tune.eyes.white .85` or `1.15`. WARN "white of the eye comes out at .." means the skin level is off: change `tune.skin.level`, not the eye |
| Blurred iris | the line `iris N px across`: under 100 the fibres are invented, with the right colour. A close-up of each eye (clip `eye`) makes them real |
| Teeth too white or too yellow | they are measured only in a frame that shows them (grin, laugh). Else set `tune.eyes.enamel "[0.6, 0.52, 0.42]"` |

The colour of the eyes is what people know best about themselves. If someone says "my eyes are greener", believe them, look at a daylight frame, and only then
turn `iris`; a wrong hue nearly always means coloured light in the clip that was used.

## Coloured lamps

The worst input. Under a red lamp skin reads dark and hair light, so every ratio lies. The step removes one even colour; it cannot remove two lamps of
different colour that cross on the face. Signs: the two cheeks differ in hue, the left-over light is over 20 %, unseen frames are off by more than 10 % in one
channel only. Cure: other frames, else film again: daylight from a window, lamps and screens off.

## Files

`work/tex/face_albedo.png`, `head_albedo.png` (colour), `*_normal.png` (relief), `*_rough.png` (gloss), `*_cover.png` (white = measured, black = filled),
`iris_L/R.png`, `sclera_L/R.png`; `work/look/skin.json`, `eyes.json` (values for the page); `work/light.npz` (light of every frame used, and of the room).
Changing `skin` means: `eyes`, brows in `hair` and `pack` run again. `build` knows that.
