# Checking: is it this person, and is anything broken?

Read this before you call a head finished, when `gate` stops, and when somebody says "something is off" and nobody knows what.

    face3d.py compare --project DIR                     photo beside page, all parts, about half a minute
    face3d.py compare --what eyes --project DIR         only face | eyes | moods | hair | held
    face3d.py compare --place chin --project DIR        one place close up: photo, before, now, clay, outline over photo
    face3d.py compare --mood smile --project DIR        one mood, large
    face3d.py compare --what face --plain --project DIR the bare skin map without the page
    face3d.py look --clip c1 --frame 250 --at chin --model     a frame close up, with the lines of the head on it
    face3d.py gate --project DIR                        the automatic list, about a minute; --quick without pairs of sliders

`compare` puts the page into **the solved camera of the frame**, with the light that was measured in that frame. The two pictures then lie exactly on each
other. Never judge a page picture against a photo from another angle, distance or light: a phone at 30 cm makes a big nose, and that is not a fault.

`gate` proves that nothing is broken. It cannot see whether it is the person. `compare` prints numbers for likeness, but the pictures decide.

## The order of looking

Always from large to small. A fault in a large thing makes everything smaller wrong too, and it is wasted work to polish pores on a wrong jaw.

1. **Clay before skin.** Colour hides wrong shape. Open the clay picture first and ask: who is this?
2. **Thumbnail** (the small row at the top of `compare_face.jpg`): likeness, expression, tilt of the head. If you hesitate here, stop and mend the shape.
3. **Medium** (the large row): proportions, mass of hair, colour of skin against hair.
4. **Parts** (`compare_eyes.jpg`): both eyes together, then the mouth. People look there first and forgive least.
5. **3 cm wide** (`compare --place cheek_L --cm 3`): pores, roots of the lashes, seams of the map.
6. **Outline over the photo** (green): jaw, chin, neck, in front and at 45 degrees. `look --bright` lifts the shadow under the jaw.

Then all round, in the page itself (`serve`): front, both 45 degrees, both profiles, 135 degrees, the back, from a little below and from above. Then what moves:

- every mood at half, full and 120 % strength;
- blink at 0, a third, two thirds and shut, **in every mood**, not only the calm one;
- each slider at both ends, then two at once (brows with lids, jaw with smile);
- every light of the page; everything worn, on and off;
- desktop and phone.

Look at the photo first, then at the page, then at the photo again. Say what is different in the page, not what is there.

## Frames no fit has used

About every tenth frame is kept apart (`hold` in `work/frames.json`); no step may use it. `compare` takes such frames where they are nearly as good and marks
them "no step has used it". Only these prove anything. A fit always looks good on its own frame. A frame a few pictures beside a used one is not really
unseen: whole clips, or at least a second of distance, are.

## Numbers, and what they are worth

| Number | Good | Look closer | What it does not tell |
|---|---|---|---|
| outline in unseen frames: cheek, jaw, chin, median | under .15 cm | over .3 | nothing about nose, lids, lips. Frames that lay more than .4 cm beside the photo were left out before by `head`, so read it together with the number of frames that were left out |
| the same, `most` (85 % of the edge stay below) | under .2 cm | over .4 | where: look at the green line. A chin that is 4 mm too long gives a fine median of .09 and `most` .28 |
| the same: neck | under .4 | over .8 | collar and hair disturb it |
| moods, change from calm (brows, lids, mouth, jaw) | under .12 cm | over .25 | folds, depth, colour |
| tone against the cheek | within 10 % | over 25 % | whether hairs and pores are there |
| fine structure, page to photo | .7 to 1.3 | under .5, over 2 | whether they are the right pores |
| skin colour in unseen frames | within 10 % | over 20 % | one channel off alone = coloured lamp. Judged only in clips filmed for the skin; the line names the clips it leaves out and how far off they are |
| lids and lips in the calm face, traced by hand | .06 cm | over .12 | |
| hairline | .3 cm | over .6 | soft temples have no exact line |

**Numbers that mislead:**

- **Points of a face detector.** It places them differently on a drawing than on a photo; at the jaw 2 to 3 mm. Never fit the page to such a difference. Compare
  only the **change** from the calm face to the mood (that is what `compare --what moods` does), and judge jaw, chin and cheeks by the outline.
- **One number for the whole face.** It can get better while three moods get worse. Look at each part.
- **Fit and test on the same frame:** proves nothing.
- **The camera.** An equal gap at every height, cheekbone included, is a camera that is off, not a wrong face. Always read a gap **against the cheekbone**. Side
  and raised-chin frames have the weakest cameras.
- **Colour under coloured lamps.** Red light makes skin dark and hair light. Use white light, and always divide by skin right beside the place.
- **Averages.** A blurred face has the right tone everywhere and no life. Check the fine structure as well.
- **By chance:** a blink in the frame, a lamp in the iris, a raised brow in a "calm" frame. Take a second frame before you believe a surprise.
- **Files that changed while you looked.** `compare` prints the build it has drawn. If another step runs at the same time, look again afterwards.

When the numbers are good and the person says "that is not me", the person is right. Then test, one at a time: light, lens and distance, shape.

## Map or page?

If skin looks wrong in `compare`, run it again with `--plain`. The fault is still there: it is in the map, see `references/skin-eyes.md`. The fault is gone: it
is the light, the shine or the shade of the page, see `references/page.md`. Do not repair one with the other.

## The fault table

How to find it early: **C** clay, front and 60 degrees; **O** outline over the photo; **N** close-up beside the photo; **B** slow blink in every mood;
**S** a side frame; **T** tone number; **W** everything worn, in every mood; **V** the stamps (`gate`: "one head shape").

### Shape

| # | You see | The real cause, usually | Cure | Find it |
|---|---|---|---|---|
| 1 | chin too long, calm face | the chin was not in the near clip, so it was guessed | `head --again`, then the row "chin too long" in `references/shape.md`; edge never visible: ask for one frame with the whole chin | O S |
| 2 | chin too long in an open smile | skin and teeth drop by different amounts | the chin follows the jaw hinge: `references/moods.md`; compare how far chin and lower teeth travel | S |
| 3 | bulge beside the mouth, dip under the cheekbone | jaw set from detector points | solve all outlines together, gaps read against the cheekbone | O |
| 4 | face too wide or narrow only when smiling | front points do not hold cheeks and jaw | outline of the mood frame | O in the mood |
| 5 | thick neck, lumps under the ears | neck never filmed, or noise of the scan | film from arm's length; width from the mattes | C from behind |
| 6 | an update changed eyes or nose that were good | a later fit moved everything again | freeze the head; one step owns the shape; compare before and after | before/now |
| 7 | hollow under the nose, lips too deep or too far out from the side | front frames say nothing about depth | profile frames | S |
| 8 | the calm eyes belong to somebody else | a wide-open frame was taken as calm | choose relaxed frames; trace the lids | N |

### Eyes and lids

| # | You see | The real cause, usually | Cure | Find it |
|---|---|---|---|---|
| 9 | eyes too closed or bent in a mood | lids pulled point by point | trace both lid edges in that mood frame | N B |
| 10 | red inner lid or a slit while blinking | the blink is added to lids that have already moved | a blink correction per mood; run `moods` again | B |
| 11 | an eye painted on the closed lid | the lid skin came from open eyes | a frame with softly shut eyes: `tune.skin.shut` | B N |
| 12 | pale line or dark wedge round the eye | shadow baked into the skin, or the lid edge moved after the skin was made | run `skin` again on the final head | N |
| 13 | iris too light, glassy look | white without shade, square reflection, guessed pupil | ratio to the lid skin; `tune.eyes.iris`, `tune.eyes.white` | T N |
| 14 | stare, or a slight squint to one side | gaze never measured | place of the iris between the corners, photo against page | N |
| 15 | lashes look drawn or float | even spacing; roots sit on an older lid | run `hair` after the last change of the head | N, front and 45 |

### Brows, mouth, folds

| # | You see | The real cause, usually | Cure | Find it |
|---|---|---|---|---|
| 16 | brows painted | average of many frames | one sharp frame per brow, then real hairs | N |
| 17 | brows do not move in the moods | the fit turned the head instead | hold the head by bone points, give the brow what is left | travel of inner and outer end |
| 18 | frown without the heavy fold over the eye | the usual shapes have no such fold | trace `fold_brow_L` in the frown frame | N |
| 19 | torn lip corners, double line, cheek closes the corner | corners not wide enough, lips only pushed | the corner itself must move | C at 60 |
| 20 | lower lip in front of the upper one | fitted from the front only | a side frame of the mood | S at 120 % |
| 21 | lips grey, lilac, or like lipstick | mixed light, hard edge of a mask | measured edge of the lips; `tune.skin.drop` for the coloured frames | T in two lights |
| 22 | teeth too high, crooked, too white | jaw angle guessed, teeth moved with the skin | upper teeth never move; lower ones on the hinge; a frame that shows them | N, mouth open |
| 23 | black slot or grey slab in the open mouth | shade of the closed mouth kept; flat tongue | shade for the open mouth; tongue on its own slider | N, mouth open |
| 24 | scratches, dents, false wrinkles | creases read from brightness; nervous movement | trace folds by eye; smooth the movement, not the skin | C at 120 % |
| 25 | a mood without any lines | skin known only from the calm face | fold = wide part in the shape, fine part in the relief | N |
| 26 | lines or dimples in the calm face | one relief for all moods | one per mood, faded in with its strength | calm beside a small smile |
| 27 | skin looks pulled in a mood | the calm picture is stretched | colour from the mood's own frame, only pores from the calm map | N, upper lip |
| 28 | lump at the temple in one mood | the turn of the head was taken as movement of the face | stronger smoothness; head and face apart | before/now |
| 29 | sharp crease under the open jaw | movement stops at the neck | spread it down the throat | C at 60, jaw open |

### Skin, light, shine

| # | You see | The real cause, usually | Cure | Find it |
|---|---|---|---|---|
| 30 | patches: half real, half flat skin | gaps filled with one colour | real grain everywhere, tone matched: `skin` | `skin.jpg` |
| 31 | a hard line from ear to collar | two maps meet, their edges bleed | the same tone along the cut | N on the seam |
| 32 | one side olive or orange | a coloured lamp, not the skin | clay in the same light; lamps one by one | C in "Camera" light |
| 33 | wet plastic | too much shine and relief at the edge | Shine lower, `tune.skin.relief`, weaker lamp from behind | from below |

### Hair

| # | You see | The real cause, usually | Cure | Find it |
|---|---|---|---|---|
| 34 | bare patch at the nape or crown, hair in the ears | hair grown on an older head: part of it lies under the skin | `hair` again, always last after `head`; `gate` counts buried hair | V, `gate` |
| 35 | thick pale or bluish bundles | too few, too wide hairs; wrong shine | finer hairs, light and dark mixed one by one | T N |
| 36 | hairline like cut paper, corners too bare | edge of a mask; the fine front hairs are missing | trace `hairline`; fine short hairs in front | N, from above |
| 37 | the hair waves although nobody moves | invented movement | keep it still | watch the page 20 s |

### Worn things, body, controls

| # | You see | The real cause, usually | Cure | Find it |
|---|---|---|---|---|
| 38 | cheeks or nose cut through the glasses | seated on the calm face only | lift per mood | W |
| 39 | glasses of the wrong size | size guessed from a product picture | a photo of the person wearing them | W from above |
| 40 | shoulders not real | generic bust | outline from the arm's length clip; else say it is a guess | from behind |
| 41 | beard with straight edges, or where none grows | the same density everywhere | density from near frames, fading at the neck | W at each length |
| 42 | dark patch when two sliders are mixed | relief of two shapes added up | normals from the final shape | slider pairs |

Three causes stand behind most of the table: **parts made for different versions of the head** (6, 12, 15, 34, 38), **depth guessed from the front** (1, 7, 20),
and **an average where one sharp frame was needed** (16, 27, 30). Think of them first.

## When `gate` stops

| Line | Do this |
|---|---|
| one head shape in every part | `build`. It makes the named parts again |
| hair lies on the skin, not in it | row 34: `hair`, then `pack` |
| no mood or slider folds the skin through itself | the line names the mood or slider. Look at it in clay at 60 degrees; `references/moods.md` |
| the page starts on ... | the text is the error of the page: `references/page.md` |
| no request to the internet | something in the page points outside. Take it out; the promise is that nothing leaves the computer |
| the page names everything that is guessed | `pack` again. Never remove a guess from the list by hand |
| shut eyes are shut | row 10. The number is the height of the eyeball one can still see |
| no lid in the eye, no lip in the teeth | rows 9, 19 to 22 |
| no cheek or nose in the glasses | row 38; `references/wear.md` |
| outline or skin colour in unseen frames is near | twice the limit is a stop: cameras first (`cameras.jpg`), then the head |
| unseen frames of every clip have a camera | the numbers for unseen frames say nothing about the named clip. Look at it in `cameras.jpg`; `references/cameras.md` |

`weak` lines do not stop. They are the list of what to mend next, and of what to tell the person.
`gate` needs Chrome, Chromium or Edge. Without one it checks files and shapes only and says so; then open the page by hand.
