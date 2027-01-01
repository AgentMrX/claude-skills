# Moods, blink and the mouth: the step `moods`

    face3d.py moods --project DIR                        1 to 2 minutes
    face3d.py moods --project DIR --only smile,sad       only these; the others stay

It needs the finished head (`head`). It makes three things:

1. **53 single movements** (jaw open, left corner up, right lid shut ...), fitted to this face: lids that slide over *these* eyeballs, teeth on *this*
   jaw. The sliders of the page, talking and the blink are made of them.
2. **The moods**: how this person really smiles, taken from one frame for each mood.
3. **The blink in every mood**: both lids must close in a grin too.

## The moods and what the person is asked for

| mood | sentence for the person | a good frame shows | often mistaken for |
|---|---|---|---|
| `smile` | "a small smile, lips closed" | corners up, lips touching | `happy` |
| `happy` | "a big grin, show your teeth" | upper teeth, jaw nearly shut | `laugh` |
| `laugh` | "laugh with your mouth open" | teeth and open jaw, narrow eyes | `happy` |
| `sad` | "a sad face, corners of the mouth down" | corners down, inner brows up, **eyes open** | a squeezed or disgusted face |
| `angry` | "an angry face, brows down and together" | brows low, crease between them, lips tight | a shout |
| `surprised` | "surprised, brows up, mouth open" | wide eyes, long face | `open` |
| `worried` | "worried, inner ends of the brows up, mouth closed" | inner brows up | somebody listening or talking |
| `skeptical` | "raise one eyebrow" | one brow clearly higher | mouth pulled to one side |
| `wink` | "wink with one eye and hold it" | one eye shut, the other open | half a blink |
| `kiss` | "lips forward for a kiss" | small round mouth | |
| `sleepy` | "sleepy, eyes half closed" | lids over half of the iris | the middle of a blink |
| `shut`, `open` | "close your eyes softly", "open your mouth wide" | helpers for lid skin and mouth | |

The sentences and the rules that pick the frames are in `assets/moods.json`.

## First: is it the right frame?

The frames are picked by numbers, and numbers cannot tell a joke from sadness. **Before you judge the 3D, look at the photo in each row of
`moods.jpg` and say the word aloud.** If the photo does not show it, no key will help. Choose another frame:

1. Look through the clip: `check.jpg` and `frames.jpg` give frame numbers; `face3d.py look --clip c2 --frame 415` shows one large.
2. Take the peak of the mood: head to the camera, sharp, not in the middle of a movement, both eyes as they should be.
3. `face3d.py set tune.frames.moods.sad '{"clip": "c2", "idx": 415}'`, then `build` (the step `frames` has to run before `moods`).

Nothing good in the clips? Leave the mood on its recipe (`set tune.moods.sad.source recipe`) and ask for the one missing face. "Only the sad face
is missing. 5 seconds are enough: corners of the mouth down, eyes open, then hold." A short new clip can hold several; begin it with 2 seconds of
the calm face, because every mood is measured against the calm face **of its own clip**. The step `frames` looks for that calm frame near each
mood: brows and mouth at rest, lids as open as usual, no blink. Many people keep a trace of the last face for seconds; a calm frame with lifted
brows makes the mood weak or turns it round.

## Read the output

    calm   clip c2 frame 100: detector points off by 0.10 cm, lids open 0.90 and 0.90 cm
    smile      frame    picture agrees 0.40, jaw 0.0 deg by the chin, lids open, lips shut: mouthSmile_R 1.00 mouthSmile_L 1.00 cheekSquint_L 0.50 ...
    sad        numbers  picture agrees 0.04, ...
    wink       recipe

(An example with invented numbers.)

| word | meaning |
|---|---|
| `frame` | the real thing: single movements first, then every place of the skin followed in the photo |
| `numbers` | the frame gave only the mix of single movements. Right expression, no fine folds. Is a `GUESS` |
| `recipe` | not filmed, or everything else failed: a general movement on this face. Is a `GUESS` |
| picture agrees | how well skin and photo match after the fit, 0 to 1. Over .3 very good. .05 to .3 is normal for big faces (a laugh changes light and skin colour). Under .05 the frame is not trusted |
| jaw ... by the teeth / chin | how far the jaw is open and what told it. Teeth are the better witness |
| lids shut / lips shut | what was seen in the photo. If it is wrong: `shut`, `sealed` below |
| with a side view | the same mood was found in a clip from the side, so the depth is measured |
| detector points off by | the calm frame against the head. Over .3 cm: this "calm" frame is not calm, or clip and head do not belong together |

`WARN  smile from frame: ...` means: this attempt was thrown away and the next simpler one was taken. The reason stands behind it:

| reason | usual cause |
|---|---|
| the skin around the mouth is folded over | corners pulled too far: a trace that runs on into the fold of the cheek |
| the inside of the mouth shows through the skin, teeth show through the skin | jaw angle and lips do not fit together: set `jaw` |
| lids stay open in a blink, lid inside the eyeball | lid seen wrongly: `trace lid_up_L`, or `shut` |
| a spot stands out, faces are turned over, skin moves too far | blur, a hand, or hair in front of the face: another frame |

## Look at the pictures

**`moods.jpg`**: two moods in each row. For each: photo | the calm skin on the moved head, drawn over the photo | clay from the front | clay half from
the side. A recipe has no photo, only the two in clay.

The second picture carries the calm skin. So wrinkles, red cheeks and shadows of the photo are *not* in it: that is right. Compare the **places**:
corners and edges of the lips, height of the teeth, lid edges on the iris, brows, width of the jaw. Go back and forth between the two. In clay:

- no holes, no dark specks under the lower lip or at the corners, no tooth through a lip;
- skin moves in broad waves, no ripples, no lump on the cheek;
- the nose hardly moves; the chin turns with the jaw and does not grow longer like rubber;
- lids lie on the ball all along;
- eyes look straight ahead even if the person looked away in the photo: the page moves the eyes by itself.

**`moods_blink.jpg`**: each mood with the lids at 0, a third, two thirds, closed. The last column must be a closed line in every row, without white and
without a step. The lid must not cut into the ball on its way. `wink` keeps its one eye shut in all four.

Then the page: click from mood to mood. A mood can look right alone and still jump badly from the last one. Drag to half strength: a half smile must look
like a small smile.

## What goes wrong, and the cure

| you see | why | cure |
|---|---|---|
| right face, wrong word | the frame | choose another one, see above |
| mood too weak or like a mask | people exaggerate for the camera, or hardly dare to | `tune.moods.<mood>.strength` 1.15 or .8 |
| lower teeth too high or too low, jaw too open | the jaw was told by the chin, and the lip hid the teeth | `tune.moods.<mood>.jaw` in degrees (nearly shut 2, grin 5 to 15, laugh 20 to 25, as wide as possible about 28) |
| lips a bit open although shut in the photo, or the other way round | a dark or shiny line between the lips | `tune.moods.<mood>.sealed` true or false |
| an eye not quite shut in a wink | lashes hide the edge | `tune.moods.wink.shut` `["L"]` (the person's left), `["L","R"]` for both |
| lids follow the brow or a crease | detector, glasses, heavy lids | `trace lid_up_L` in the frame of the mood |
| corners of a wide smile a little too short | the detector stops before the corner, and the step does not pull hard there, because skin folds | `trace lip_line` (closed), `lip_up` and `lip_lo` (open), corner to corner, with `--mood`. The corner then goes further, but at most 4 to 5 mm beyond the mix of single movements |
| folds beside the mouth missing | on purpose: they are never guessed | `trace fold_*`, see below |
| lips of a kiss too flat, cheeks not round | **a front view has no depth** | film the moods from the side (clip 4), or live with it and say so |
| ripples or a lump | bad light or motion blur in that frame | another frame; or `tune.moods.<mood>.source` `"numbers"` |
| everything a little turned or shifted | the calm frame of the clip | in `calm` the points are off by more than .3 cm: `add` a clip with a calm start |
| all moods of one clip poor | dark, far away, mirrored? | `check.jpg`; `clips.<c>.mirror` |
| brows wrong, everything else right | hair falls over them, or thin brows | `trace` cannot help here; another frame |

### The keys

    face3d.py set tune.moods.laugh.jaw 21 --project DIR          then: face3d.py moods --only laugh

| key for one mood | start | what it does |
|---|---|---|
| `strength` | 1 | the whole movement times this |
| `source` | the best that works | `"numbers"` = only the mix of single movements, `"recipe"` = the general one |
| `jaw` | from teeth or chin | degrees |
| `shut` | as seen | which eyes are closed |
| `sealed` | as seen | lips touch along the whole line |
| `gaze` | false | true = keep the look of the photo and the lids that go with it |
| `fold_<word>` | .09 | cm, depth of a traced fold, .15 at most |

## Folds

The fold from nose to mouth corner makes half of a smile, and a wrong one makes a person twenty years older. So the step never makes one by itself. When
the photo shows a clear, dark line:

1. `face3d.py look --clip c2 --frame 415 --at fold_L --cm 6`
2. `face3d.py trace fold_smile_L --clip c2 --frame 415 --points ...` with 6 to 8 points along the **bottom** of the fold, from beside the nostril
   downwards. If the frame is not the chosen one of the mood, add `--mood smile`.
3. `face3d.py moods --only smile`. The output says `trace  fold_smile_L: valley of 0.09 cm in smile`.
4. In clay the fold must be a soft valley between two round shoulders, never a scratch. Too deep: `set tune.moods.smile.fold_smile_L 0.05`.

One name for each fold and side. Folds of the resting face belong to the skin (`skin`), not here. Two or three good folds are enough.

## Blink

The lid runs in an arc over the ball, not in a straight line through it, and in each mood a small correction closes the gap that the mood leaves. If an eye
stays open in the page but is shut in `moods_blink.jpg`, the fault is in the page, not here. If a blink is wrong in **all** moods, the lids or the eyeball
of the head are wrong: `shape.md`.

## The inside of the mouth

Teeth, gums and tongue are those of the average head: nobody can measure teeth from phone clips. They move with the jaw as solid pieces. Do not promise
the person their own teeth. What must be right is where they stand: how much of the upper teeth a grin shows, how far the lower ones go down.

## No depth from the front

A front view shows how far a corner goes up and outwards, not how far it comes forward. Without clips from the side the depth comes from the single
movements. That is good for smile, grin and brows, and too little for a kiss and for puffed cheeks. If that matters to the person, ask:

> "Please film the same faces once more with the phone beside you, so that it sees your profile. Hold each one for 3 seconds."

Role `moods_side`. The frames find their mood by themselves.
