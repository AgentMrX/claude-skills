# Hair, brows, lashes, beard: the step `hair`

Read this before you run `face3d.py hair`, and again when the person says "that is not my hair".

    face3d.py hair --project DIR                 all of it, 2 to 8 minutes
    face3d.py hair --project DIR --fast          a third of the hairs, no correction: about 1 minute, for trying keys
    face3d.py hair --project DIR --only=brows    only brows (or lashes, beard); the rest stays as it is

With about 400 frames of 4K clips it took 8 GB of memory at its peak; on a computer with 8 or 16 GB close other programs first.

It needs the finished head (`work/head.npz`) and the solved cameras. Run it after `skin`: the brows are laid on the brows of the finished
face map. When the head changes, run it again; every hair is tied to a triangle of the skin.

It writes `work/hair.npz` (every hair is a curve of 12 points with its own width and colour), `work/tex/face_scalp.png` and
`head_scalp.png` (how much the skin under the hair is darkened), `work/tex/face_browless.png` (the face map without the painted brows) and
`work/look/hair.json`.

## How it works, in one minute

1. About 36 frames all round the head are chosen. In each, the person is cut out by the matte. Hair is told from skin by the class pictures
   (`work/seg`) if there are any, else by a small classifier that learns, clip by clip, how the cheek looks and how the scalp looks.
2. Every place on the skull collects votes from the frames: hair or skin. That is the **hairline**.
3. The outline of the hair against the background tells how far the hair stands off the skull: the **height**.
4. The fine lines in the hair tell which way it is combed. Where no line is clear, a usual pattern is used (whorl at the crown, forward on
   top, down at the sides) and a GUESS is printed.
5. About 110,000 hairs are grown, drawn in the same cameras, and height and colour are corrected until outline and brightness agree with the
   frames. A tenth of the frames takes no part in this; the printed numbers come from those.
6. Brows are traced hair by hair from the sharpest front frames. Lashes come from a table, with their roots on the edge of the lid. A beard
   grows from a template, weighed with the dark specks in the frames.

## Look at these pictures

**`work/sheets/hair.jpg`**: top row frames, bottom row our hair in the same cameras. Shading is plain there; judge shape, hairline and
light-dark pattern, not shine. Ask yourself:

- Is the hairline at the same height above the brows? Are the corners at the temples as deep as in the frame?
- Does the outline have the same shape at the top and at the back? A hump or a dent of half a centimetre is seen at once in the page.
- Is it lighter and darker in the same places (grey sides, dark top)?
- Is there a bare or thin patch that the frames do not have? Above the ears is the usual place.
- Does the hair fall to the same side?

**`work/sheets/hair_edge.jpg`**: frames no fit has seen, with yellow = the matte, blue = the outline of our hair, green dots = our hairline.
Blue should lie on yellow around the hair (below the ears it is neck and shirt: ignore it). Green should run along the edge of the hair.

**`work/sheets/beard.jpg`**, only with a beard: three frames above, the beard at its **full** length below. Compare where it grows, not how long
it is; the page starts at the length of the frames.

**`work/sheets/brows.jpg`**: left the photographed brow laid flat, right the traced hairs, first the person's right brow, then the left.
Same shape, same thickness, same tail. Hairs at the inner end point up, at the tail sideways.

## The numbers

| printed | good | what it means |
|---|---|---|
| `outline_cm` | under .5 | mean distance between our outline and the matte in frames kept apart |
| `hairline_cm` | under .4 | the same for the hairline; long fringes and soft temples give .5 to .6 and still look right; long hair that covers the line gives 1 and more: ignore it there |
| `tone_percent` | under 15 | brightness of the hair against the skin beside it; very black hair gives large numbers and is still right: look. Dense black stubble stays a little too light, because some skin always shows between the hairs; no key changes that |
| `buried` | under .01 | share of hairs under the skin; above it the step stops, that is a program fault |
| `apart` | over .9 per clip | how well hair and skin can be told apart; under .8 a WARN |
| `lash_slip_cm` | under .03 | lash roots against the edge of the lid during a blink |

Numbers are only a hint. The pictures decide.

## The kinds of hair

The step decides by itself and prints `style`. If it is wrong, say it: `tune.hair.style` in `project.json`, or `answers.hair`.

| style | when | what you get | what it cannot do |
|---|---|---|---|
| `short` | the hair stands less than about 6 cm off the skull and does not hang | the full method; the best result | spikes and wet looks are smoothed |
| `long` | hair hangs below the ears or on the shoulders | hairs hang from the skull through the space the mattes leave free, and end where the hair ends | locks are not the person's own locks; loose strands across the face are left out; the ends do not move with the head like real hair |
| `tied` | never chosen by itself: **ask, and say it** | every hair runs over the skull to the knot; behind it a tail (`tail` = its length in cm) or, with `tail` 0, a bun (`bun` = its radius in cm, 2.2; 0 = none). `tie` = place of the knot [x, y, z] | braids, several tails, loose strands in front of the ears |
| `shaved` | the hair is shorter than about 3 mm | up to 88,000 stubs in the colour of the brows on darkened skin; number and shade follow the frames | - |
| `bald` | the scalp looks like the face | no strands, bare skin | a thin rest of hair round the back: use `shaved` |
| `covered` | cloth on the head (scarf, cap, turban) | the head without hair and **without the cover**, WARN and GUESS | the cover itself is not built. Tell the person plainly, and ask what they want: a head without the cover may be something they do not wish to see or share. If so, stop here and do not send pictures of it |

`covered` is found only with class pictures (`work/seg`). Without them a cap is taken for hair; the step says so with a GUESS. `bald` and
`shaved` are then found by comparing the scalp with the face; if a bald head gets hair or the other way round, set the style by hand.

**Curly and wavy hair** is not recognised by itself: strong curls look like confused lines or like long hair. The step prints a LOOK when the
hair stands far off the head. Set `tune.hair.curl`: .15 loose waves, .3 curls, .5 and more tight curls. From .25 on, hair that ends above the
shoulders is grown another way: every hair runs outwards and fills the measured outline, wound all the way (an afro, short curls). `wave` is
the length of one turn in cm (about 1 for curls, 1.6 for waves in short hair, 5 in long hair). A hair has 12 points, enough for two or three
turns: very small, long coils come out as soft frizz. Say so.

**Blond and red hair** gets its colour from the frames like any other, but white hairs cannot be told from light ones, so no grey share is
computed. **Grey hair** is white hairs between dark ones; the share differs from place to place. The step looks at single light hairs at the
sides: less red than the dark ones = white, redder = skin that shines through. It prints its answer and the share at the sides and on top.
Zoom into the temples (`look --at temple_L`) and compare; if it is wrong, set `grey`, for example [.35, .05] = 35 % at the sides, 5 % on top.
If all of it is grey, set .8 to 1.

## When something is wrong

Change one key in `project.json` under `tune.hair`, run with `--fast`, look, and only then run without `--fast`.

| what you see | cure |
|---|---|
| WARN "I cannot see your back/crown/temples" | ask for the clip it names: three seconds each, 30 cm away. Without it that part is a guess; say so to the person |
| hairline too high or too low over the whole front | read 8 to 20 points on the hairline in a frontal frame (`look`), then `trace hairline --clip c1 --frame N --points x,y x,y ...`, then `hair` |
| a hump: the background was taken for hair | look at the matte of that frame (`work/mask`). A dark wall behind dark hair is the usual reason. Take that clip out or ask for a new one |
| hair falls the wrong way at the front | `front`: `forward`, `back`, `left`, `right` or `up` (left and right are the person's own) |
| a parting is missing or invented | `part`: `none`, or its place in cm from the middle, + = the person's left |
| the knot of tied hair is in the wrong place | `tie`: [x, y, z] in cm; usual are [0, 9, -9.5] for the middle, [0, 14, -5] for high up, [0, 1, -9] for the nape |
| the whorl is in the wrong place | `whorl`: [x, y, z] in cm in the space of the head (+x person's left, +y up, +z front) |
| scalp shines through | `count` 150000, or `width` .009 |
| the page is slow, the file too big | `count` 70000 with `width` .0095 |
| hair looks like fur, too wiry | `width` .006, `wave` larger |
| too long or too short everywhere | `length`: a factor, 1 = as measured |
| too grey, not grey enough, or a lamp was taken for grey hair | `grey`: the share of white hairs, 0 to 1, or [at the sides, on top] |
| brows doubled (painted and hairs side by side) | run `skin` first, then `hair --only=brows`, then `pack` |
| brows of another colour than in the frame | they take most of their tint from the hair of the head when both are about equally dark (skin between the hairs would make them red). Dyed hair: `brows` = `painted` keeps the photographed ones |
| brows too thin or too heavy | `brow_dark`: 1 = as measured, .8 thinner, 1.2 fuller |
| WARN "too faint to trace" (light or very thin brows) | nothing to do: they stay in the colour map, which looks right for faint brows. `brows`: `painted` forces that |
| lashes too long, too bent | `lash_length`, `lash_curl`: factors |
| a beard is missing | answer the question in the interview (`answers.beard` = `no`, `stubble`, `short`, `full`), or `beard` = its length in cm |
| a beard where there is only a shadow | `beard`: false. The shadow is in the colour map already |
| the beard ends where it should not | it follows the specks in the frames; ask for a clip with the chin up |

All keys of `tune.hair`: `style count length width curl wave front part whorl tie tail bun grey brows brow_dark lash_length lash_curl beard
beard_full beard_count beard_grey`. `beard_full` is the greatest length in cm that the slider in the page can reach; `beard_count` the number
of hairs (20000).

## Things that go wrong and look like something else

- **The hair is right but sits half a centimetre too high all round.** The head is too large, or the cameras are. Go back to `shape.md`; do not
  shorten the hair.
- **One side is much lighter.** A lamp. The colour is measured against the skin beside the hair, which takes most of it out, and the pigment may
  differ from place to place by a factor of 1.4 at most. What remains comes from clips with one hard lamp; ask for one clip in soft light.
- **Tufts stick out at one place.** The matte has a hole or a rest of background there. Look at `hair_edge.jpg`.
- **A brow sits on the forehead.** The person lifted the brows in the sharpest frames. The step prefers frames with the brows at rest and moves
  the result onto the brow of the face map; it says by how many cm. More than .5 cm deserves a look at the page.
- **Dark skin and dark hair, light skin and light hair**: `apart` falls. The class pictures cure it: run `face3d.py setup`; it lists the model that is missing, and `setup --yes` fetches it after a yes.
