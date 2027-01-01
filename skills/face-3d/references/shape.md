# The shape of the head: the step `head`

    face3d.py head --project DIR                 2 to 4 minutes
    face3d.py head --project DIR --again         a new head although skin, moods or hair already sit on the old one
    face3d.py head --project DIR --no-scan       leave the Object Capture mesh out
    face3d.py trace lid_up_L --clip c1 --frame 412 --points 1020,1433 1061,1420 ...      a line read by you, then head --again

**This step decides whether it is the person.** Skin and hair can hide nothing: a jaw that is half a centimetre too wide stays a stranger's jaw
under the best skin. So judge it in clay, before anything else is built on it. Everything later (skin, eyes, moods, hair, glasses) is fixed to
the points of this head.

It needs `cameras` to be good. If the cameras are bent, the head is bent, and no key below will cure it (see `cameras.md`).

## What happens, in this order

| part | what it does | what it cannot know |
|---|---|---|
| scan | the Object Capture mesh, if there is one, joins the skin points; what no skin point confirms is dropped | hair: it fills it with guesses |
| identity | an average head is given 100 numbers until face points and skin points fit. The size comes from the iris (11.7 mm in all adults) | fine shape |
| wrap | the surface goes to the measured skin points, softly. Under hair nothing is measured: skull and ears of the average head stay | skull under hair |
| cameras against the edge | every camera whose drawn head lies more than .45 cm beside the person in the photo is taken out and solved again on the drawn head. If it still does not fit, the frame is not used. Line: `clip c3 lies beside the photo in 46 of 46 frames` | frames without free background |
| outline | cheeks, jaw and chin move until the drawn outline meets the edge of the face in the pictures. Kept only if frames that took no part agree | the side you never filmed |
| neck | from the clip with a still body (role `body`) | without that clip it is a guess, and the step says so |
| eyes | centre of each ball from the iris in many frames | |
| lids, lips | lid edges and the line between the lips, from frames that look straight ahead with the mouth closed | |
| cameras | the other clips (moods, hair) get their cameras from the finished head | |
| freeze | the head gets a stamp | |

## Read the output

    outline  fitted on 50 frames, checked on 20 others. Gap before and after, cm: bone 0.050 0.050, cheek 0.080 0.040, jaw 0.080 0.040, chin 0.080 0.040
    gate   landmarks 0.10 cm, turned faces 0, lid opening {'L': 0.90, 'R': 0.90} cm, eye heights differ 0.00 cm

(An example with invented numbers.)

| number | good | look closer |
|---|---|---|
| gap at cheek, jaw, chin (second number) | under .08 | over .15 (the step warns) |
| `wrap` distance median | under .08 | over .15: restless face or bad cameras |
| landmarks | under .2 | over .25: mirrored clip, wrong lens |
| turned faces | 0 | any |
| iris before scaling | .54 to .63 | outside: glasses or blur. The size then stays that of the average head |
| lid opening | .7 to 1.2, both sides within .15 | one side very different: did the person blink or squint? |
| cameras of clip ... | most frames, error under 10 px | half the frames missing: covered face, blur |

Numbers do not see a wrong nose. **Always open the four pictures.**

## Look at the pictures

Open them one at a time, large, and put real frames beside them (`face3d.py look --clip c1 --frame N`, with `--bright` for the jaw).

**`head_clay.jpg`** eight views in clay, no colour. *Would a friend know who this is?* Then, one after the other:

- **From the front**: width of the jaw against the width at the cheekbones; where the face is widest; chin round, square or pointed.
- **From the side (90 and -90)**: bump and tip of the nose, how far lips and chin stand out, forehead steep or sloping, angle under the chin.
- **From below**: both halves alike, nostrils, the arc of the jaw. Dents and lumps show best here.
- **From behind**: a smooth skull. It is the average one and hair will cover it. For a bald or shaved head it matters: film the back too.

**`head_face.jpg`** the face large. Look for ripples, steps along the lips, a lid that stands off the eyeball, a dent in a temple.

**`head_outline.jpg`** green line = the head as built, on frames that took no part in the fit. It must lie on the edge of cheek, jaw and chin.
- Beside the *hair*: no matter, the line shows the bare skull.
- Beside the *neck*: the usual guess. The person turns, the neck twists.
- Beside the *ear* by a few millimetres: normal. Ears are placed, not rebuilt.

**`head_eyes.jpg`** photo, photo with the lid and lip lines, clay. In real life lids move all the time, so the line and the photo may differ by the
height of a relaxed or a wide look. What counts: corners in the right place, same slant, same curve, the line between the lips on the dark line.

## What goes wrong, and the cure

| you see | why | cure |
|---|---|---|
| a stranger, everything a bit off | cameras | back to `cameras.md`; look at `cameras.jpg` |
| face too wide or too narrow, everything else right | wrong lens (f) | `set tune.cameras.focal`, then `build` |
| jaw or cheeks too full in clay, green line outside of the face | outline not used, or a beard: the matte ends at the hair of the beard, not at the skin | smaller `tune.head.outline_ell` (.7); under a full beard the chin stays a guess, say so |
| chin too long or too short although its edge is visible in the frames | a head from an earlier state, or the outline was not used | `head --again`, then `look --clip c1 --frame N --at chin --model`: the green line must lie on the edge. Still off: look at the masks of these frames, then `tune.head.outline_ell` .7. Edge of the chin never visible: ask for a profile clip (below) |
| the top of the head stands 2 to 3 mm higher than in the photo | the skull under the hair is the average one | a known limit, no key for it. With thick hair nobody sees it; with shaved or very short hair say it to the person |
| a notch or a wave along the jaw | a chair, a collar or a hand in the matte | look at the masks (`frames`), leave the frames out (`set clips.c1.drop "[[330, 345]]"`, then `build`); or `tune.head.outline_ell` 1.5 |
| chin or nose too flat from the side | never seen from the side | **ask for a profile clip** (below). No key can invent it |
| lumps, orange peel | few or restless points | `tune.head.ell` .7 (softer); better: film again with a calm face |
| all soft, no character | the same key too high, or under 8000 points | `tune.head.ell` .3; more light, slower phone |
| dent in one temple or beside the hair | the scan ran into the hair | `head --no-scan --again`, compare both `head_clay.jpg` |
| head too large or too small beside glasses or shirt | iris measured wrongly (dark eyes, glasses) | `tune.head.iris_scale` false |
| eyes stare or are sleepy | lids fitted to wide or tired frames | `tune.head.lid_rest` (both eyes), or `trace` the lids, see below |
| one lid higher than in the photo | the same; or it is really so. Look at five frames first | the same |
| mouth line slanted or too short | talking or smiling in clip 1 | `trace lip_line` |
| `points are folded over` | the wrap is too stiff for the noise | raise `tune.head.ell` in steps of .15 |
| both halves exactly the same | should not happen: real faces are uneven. If the output says few points, see "all soft" | |

### The keys

    face3d.py set tune.head.ell 0.6 --project DIR          then: face3d.py head --again

| key | start | what it does |
|---|---|---|
| `tune.head.ell` | .45 | cm. How far a skin point pulls its surroundings along. Small = more detail and more noise |
| `tune.head.outline_ell` | 1 | cm. The same for the outline step |
| `tune.head.outline` | true | false = leave cheeks, jaw and chin as the wrap made them |
| `tune.head.lid_rest` | 10 | percent. Which frames show the lids at rest: 5 = sleepier, 20 to 50 = wider awake (people open their eyes for a camera). For one eye alone: `trace` |
| `tune.head.iris_scale` | true | false = do not take the size from the iris |

Change one key at a time and compare the pictures (copy the old `head_clay.jpg` first). Half steps: if .45 is too rough and .9 too soft, take .65.

## Trace a line yourself

The detector is good to about 2 mm at the lids and the lips. A person sees 1 mm there. You can do better, because you can read a picture:

1. Take a sharp frame, face calm, look into the lens: `face3d.py look --clip c1 --frame 412 --at eye_L --cm 5`. The yellow numbers at the edge are
   pixels of the full frame.
2. Read 6 to 12 points along the edge of the lid, corner to corner. Not the lashes and not the crease above: the edge where the lid meets the eye.
3. `face3d.py trace lid_up_L --clip c1 --frame 412 --points 1020,1433 1061,1420 ...`
4. Open `trace_lid_up_L.jpg`. Red is your line. If it leaves the edge anywhere, do it again: a bad trace is worse than the detector.
5. `face3d.py head --again`. The output says `trace  lid_up_L is used instead of the detector`.

Used by this step: `lid_up_L`, `lid_up_R`, `lid_lo_L`, `lid_lo_R`, `lip_line`. (`jaw_L`, `crease_L`, `brow_L` only measure: they print how long and
where, so that you can compare.) `L` is the person's left: on the right in the picture, unless the clip is mirrored. A lid or lip line traced in the
frame of a *mood* is used by `moods` and ignored here. Delete the file in `traces/` to go back to the detector.

## Ask for a profile clip when

- chin, lips or nose look wrong from the side although the outline is good from the front;
- the check said that a side was not seen;
- the outline of jaw or chin stays over .15 cm.

> "The front of your face is right, but I have only guessed your profile. Please film one more clip: turn the phone sideways to your face so that it
> sees your ear and the tip of your nose, lips closed, and hold it for 5 seconds. Then the same on the other side."

For the neck it is clip 3 of `recording-guide.md`: body and head completely still, somebody walks around with the phone at arm's length. Add the
clips with `add`, then `build`.

## Frozen, and what must run again

Every later file carries the stamp of the head. `head` refuses to run when skin, moods, hair or glasses exist; `--again` overrides that. After it
`skin`, `eyes`, `moods`, `hair` and `wear` are out of date: use `build`, it runs what is needed. That is 20 minutes and more, so **finish
the shape first**. If the person says "my jaw is too wide" at the end: do it, but collect all notes about the shape before you start.

The step writes `cams.npz` again (now in centimetres, in the frame of the head, with the cameras of the other clips). The cameras of the step
`cameras` stay in `cams_in.npz`, so that `--again` starts from the same place every time.

## Say it honestly

What to expect from good phone videos: one to two millimetres in the face and at the jaw. That comes from comparing outlines and separate runs, not
from a laser scan, so do not promise a number. Guessed: skull under hair, inside and back of the ears, the
neck without its own clip. The step writes its guesses down; tell the person about them in one sentence, not in a list.
