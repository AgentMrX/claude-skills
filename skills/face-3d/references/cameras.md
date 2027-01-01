# Frames and cameras: where the phone stood

Read this when the green outline in `cameras.jpg` does not sit on the head, when `cameras` stops, when a person looks mirrored, or before you judge
any shape. Everything later is measured through these cameras. An error of one degree here becomes a crooked jaw there, and no step after it can
repair that.

## What happens

1. **`check`** reads every frame small (480 pixels), finds the face with MediaPipe (478 points, 52 expression scores) and measures yaw, size,
   calmness, movement, light.
2. **`frames`** chooses up to 200 frames per clip and 260 in all: about one per 5 degrees of view, the sharpest of its neighbours, eyes open. It reads
   them at full size, cuts out the person, and paints the class picture (hair, skin, cloth). Every eighth block of twelve frames is marked `H`: held
   out, no fit may use it. Those are the honest judges at the end.
3. **`cameras`** works in this order:
   - **Landmarks** give a pose for every frame in which a face was found, together with a first guess of the head shape. Good to a few degrees from
     the front; in side views they can be 15 degrees off. So only poses within 24 degrees of the front are kept.
   - **Skin details** (pores, moles, stubble, creases; SIFT on a contrast-enhanced picture) are matched between frames with similar views. A match
     counts only when both rays hit the head at the same place. Chains through three or more frames become points in space.
   - **Bundle adjustment** moves all cameras, all points and the lens until every point falls on its pixels.
   - **The rest** (side views, ears, too close, no face found) is reached along the film. Up to 1200 corners of the head are followed through EVERY
     frame of the clip, also the blurred ones. Each new frame is posed on the corners that come over from the frames before it, and the last twelve
     frames are adjusted together, so that the depth of these corners is measured on the way. This is why a clip must not have cuts.
   - **The size per clip.** A clip that shares few details with the others (arm's length, glasses, other light) can come out too near or too far as a
     whole: the outline then stands far outside the head although the errors in pixels look good. The landmarks know how large the face is; such a
     clip is moved to the right distance, and if it does not stay there in the last round its cameras are left out.
   - **Two to six more rounds** of matching and adjusting, on a surface bent to the points, until 9 of 10 cameras move less than 2 mm ("cameras moved
     by"). In the last one the held-out frames only look on.
   - **Back into the frame of the head:** a similarity on landmarks that sit on bone. It also fixes the size, which no video of one camera can know:
     the head comes out in the usual size of an adult, within about 5 %.

What it reached on a real clip (half a minute, hand-held, about 180 frames, from ear to ear): more than 9 of 10 frames placed. Compared with Apple's Object
Capture on the same frames, the camera places differ by 1.5 mm (typical), by up to 6 mm in 9 of 10 frames, and by 9 to 15 mm in the worst ones, which
are the last frames of the view from the left (beyond 75 degrees). The focal length agrees within 1 %. On the stand-in: 0.05 mm and 0.2 %.

Only points on the skull count: above a line from under the chin to the ear lobes. So it does not matter whether the phone moved around the head or
the head turned in front of the phone. Shirt, neck and background are ignored. The face itself must not move.

## Reading `check.jpg`

Left: the first two seconds of the clip, large. Middle: 16 frames over the whole clip. Right: the numbers.

| Number | Good | Meaning when not |
|---|---|---|
| face in ... % | 80 % and more for `moods`; 50 to 90 % for `orbit` | the detector sees nothing beyond 75 degrees, from behind, and when the face is larger than the picture. That is normal in an orbit |
| yaw | from -70 to 70 and beyond | the ear is missing on that side; minus is the person's right |
| face height | above 50 % | too far away, skin and shape get softer |
| steady | above 60 % | share of frames in which the face moves less than 30 pixels (at 4K). Under 50 % the clip is blurred and refused |
| expression | under .3 in an orbit | how much more the face does than this person's own calmest frames. Talking and smiling show here |
| lips closed | above 80 % in an orbit | |
| cheek R G B | red 1.3 to 3 times blue | above that a coloured lamp. Values above 1 are normal for HDR clips: skin is stored brighter than paper there |
| burnt | under 1 % | sun or lamp on the skin: no colour left to read |

## Mirrored clips

Front cameras often store what the person saw: a mirror image. The programs cannot notice. Only a raised right hand, a text or a known mole tells. Set
`mirror` per clip and run `check` again. It can differ between clips of one phone (front or back camera, app, setting). **If one clip is mirrored and
another is not,** the two halves of the face do not fit together: `cameras` then loses one clip nearly completely. That is the first thing to check
when a whole clip fails.

## Reading `frames.jpg`

- **Mood pictures on top:** the frame chosen for every mood with its score. Wrong face, half closed lids, blurred? Choose another one: `set
  tune.frames.moods.sad '{"clip": "c2", "idx": 415}'`. The numbers are in `check.jpg`; `look --clip c2 --frame 415` shows it large.
- **Class pictures below:** green face, red hair, blue neck, pink cloth. With the class model they are clean. Without it (`colour` in the output) they
  are rough at the hairline and in side views; `cameras` paints them again as soon as the poses are known.
- **Matte:** the coloured area must end at the head. A chair, a hand, a second person inside it: `drop` those frames.

## Reading `cameras.jpg`

Twelve frames from one side to the other. The green line is the outline of the bent head seen through the solved camera, the right half of the picture
shows it in clay. Below: the phone from above and from the side, and one bar per frame.

**Good:** the line follows cheek, chin and forehead within a few millimetres in ALL pictures (hair stands outside of it, the skull is under the hair);
eyes, nose and lips of the clay sit on the real ones; the camera places form smooth paths; green bars mostly between 1 and 3 pixels at 4K.

The clay face here is only a rough bend of the generic head. Wrong lips or a soft chin do not matter yet. A head that sits beside the picture does.

| You see | Cause | Cure |
|---|---|---|
| line shifted or turned in some side views | these frames were placed on a wrong spot | drop them: `set clips.c1.drop "[[330, 345]]"`, then `build --from frames` |
| a group of dots apart from the path | same | same |
| the outline too large or too small in ALL pictures of ONE clip | this clip hangs on the others by too few details; its printed error is good all the same | the step says `clip c3 sits beside the head as a whole: 1.18 x the size, turned by 21 degrees, 11.1 cm away` and mends it. Often a clip at arm's length or with glasses. Seen in the picture without that line: `cameras --resume` |
| line too small or too large everywhere | wrong lens | see below |
| green bars above 4 pixels in one stretch | the face moved there: a word, a swallow, a smile | drop this stretch |
| green bars above 4 everywhere | the face was never still, or strong compression | ask for clip 1 again, or live with a softer skin |
| yellow bars (held out) 2 to 4 times higher than the green ones | normal: nothing was fitted to them. 5 pixels are half a millimetre on the skin | |
| "only ... skin points" under 8000 | make-up, filter, dark, far away | go on; the shape leans more on the generic head |
| many frames of one clip left out, although they are sharp | the person turned the head there and held the phone still: shirt and room stay, only the face turns. The program notices it and places such frames by the face alone, or not at all | nothing, when the other clips show all sides; else ask for the clip again: the phone goes round, not the head |
| many frames left out, one side missing | a cut in the clip, or the head left the picture for a moment: the film thread broke | ask for a clip without cuts, slower |
| `STOP only ... frames could be placed` | mirrored clips mixed, two people, a turning light, or blur | check `mirror`, then ask for clip 1 again |

`drop` numbers are frame numbers of the clip, as written on the pictures.

## The lens

Phones differ and crop video differently, so the focal length is solved, not looked up. The start is .79 of the long side. Normal results: `f` between
.65 and .9 of the long side, `k1` between -.1 and +.1, the centre within 3 % of the middle.

- **One lens for all clips** is right for one phone, one camera and one mode. The step tries a lens of its own for every clip and keeps it when a clip
  gets 10 % better (stabilisation and zoom change it).
- **Clips from different phones:** give them different letters before `cameras`: `set clips.c3.lens B`.
- **f and distance are hard to tell apart.** When all views have the same distance, f can be 3 to 5 % off and the head is as much too deep or too
  flat. The cure is a clip with near and far views (clip 3 of the full set).
- **You know the focal length?** `set tune.cameras.focal 0.77` (share of the long side) sets the start and the middle of the allowed range.
- **Photos** have another crop than videos; they are placed by `head`, each with a lens of its own.

## HDR

Newer phones store video in HLG with wide colours. In it a face is brighter than white paper. The reader (`lib/media.py`) turns it into linear light,
sRGB colours, and multiplies it by one `gain` per clip so that the cheek lands at a normal level. Highlights are bent softly instead of cut. If a clip
looks washed out or orange in `frames.jpg` although it looked fine on the phone, read `transfer` in `project.json`: `hlg`, `pq` or `sdr`.

## Object Capture (`scan`, macOS only)

Apple's own photogrammetry on the same frames, about ten minutes. `build` runs it only when there are fewer than 8,000 skin points (soft light,
1080p, make-up), or with `build --scan`. It adds a dense surface of face, ears and jaw. It can fail (a face is soft and
moves), and then nothing is written: the measured skin points are enough; on the test person they gave an equally good head. It is not the same twice:
one of three runs on the same clip lost the whole left side with the ear. The step looks at each side alone and warns; `scan --again` runs it once
more. Nothing of the scan is ever used for hair, lids, eyes, the lip line, or the neck when the body moved. `scan.jpg`: the scan in clay from five
sides, our head as a green line. Lumps in the hair are normal. `set tune.build.no_scan true` leaves it out for good.

## Keys

| Key | Usual | Use it when |
|---|---|---|
| `tune.cameras.focal` | .79 | you know the lens, or f lands outside of .55 to 1.2 |
| `tune.cameras.gate` | .35 | cm that two rays may miss each other on the head in the last round. .5 for a restless face, .25 for a perfect clip |
| `tune.cameras.min_points` | 60 | a frame with fewer points is left out. 40 when too many side views disappear |
| `clips.<c>.lens` | `A` | clips of another phone or zoom |
| `clips.<c>.drop` | `[]` | bad stretches |
| `tune.frames.moods.<mood>` | automatic | another frame for a mood |
| `tune.build.no_scan` | false | never run Object Capture |

After any change: `build`. It runs the step and everything that depends on it.

`cameras --resume` starts from the cameras of the last run and does only the frames that are missing and the last rounds. A set of two clips takes about
8 minutes, one of eight clips 30 to 40; most of that goes into frames that are hard to place. A line "N of M frames placed" comes every minute.

## Checking a camera yourself

`look --clip c1 --frame 337 --model` draws lids, lips and outline of the finished head over one frame. When you must know whether the camera or the
shape is wrong: look at three frames from different sides. A wrong shape is off by the same amount everywhere, a wrong camera only in its own frame.
