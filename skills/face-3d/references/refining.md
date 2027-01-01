# Refining: from "a head" to "that is me"

The first pass gives a head that is recognisable from the front, with the right proportions and believable skin. The likeness comes in the rounds after it. Read this
before the first round, and again when a round did not help.

## The loop

1. **Remark in their words:** `face3d.py note "chin looks too long"`. One line per thing. "Eyes and hair are wrong" is two notes.
2. **Turn it into something that can pass or fail.** Not "better chin" but "chin ends where it ends in frame c1 250, within a millimetre". If you cannot say
   how you would see that it is solved, you have not understood the remark yet. Ask with a choice: "Is it the length, or that it is too pointed?"
3. **Look at the photo first,** close: `look --clip c1 --frame 250 --at chin --model`. Then the page from the same camera: `compare --place chin`.
4. **Name the cause** before you touch anything (next section).
5. **Change one thing, by half** of what you think is missing. People overshoot: hair goes too dark, then too light, then too dark, in one hour.
6. Run the step, then `build`, then the **same** picture. `compare` keeps the last picture of every place and shows photo, before and now side by side, all
   three cut at the same place. A place that no clip shows (`back`, `crown`) is drawn without a photo.
7. Better at thumbnail size, medium and close? Keep it. Better in one and worse in another? Take it back and look for the cause again.
8. **Close the note only with that picture:** `note --close 1 --picture work/sheets/compare_chin.jpg`. A list that is not ticked is worth nothing after a day.

## Cause before cure

The place where a fault is seen is often not the place where it is.

| They say | First suspicion | Test |
|---|---|---|
| "too old", "tired" | shadow left in the skin, lids 1 mm too low, corners of the mouth | `compare --what face --plain`; lids in `compare --place eye_L` |
| "angry", "sad" | brows and inner lids in the calm face | clay: does the bare shape look angry too? |
| "too fat", "too thin" | outline of jaw and cheek at 45 degrees; or a lens that is too near | green line in `compare_sides.jpg` |
| "a wax figure" | no pores, too much shine, eyes too white | `compare --place cheek_L --cm 3` |
| "empty", "stares" | iris too light, gaze, no shade from the upper lid | `compare --place eye_L` |
| "that is my brother" | proportions: distance of the eyes, length of nose and chin | clay beside the photo, thumbnail |
| "the wrong way round" | the clips are mirrored | side of the parting, a mole; `set "clips.*.mirror"` and build from the start |
| "it looks strange, I cannot say why" | anything | offer three choices: eyes, mouth, or outline of the face? |

Go down this ladder. Never start at the lower end:

1. Is it only **the light or the angle** of the page? Same camera and light "Camera" first.
2. Are all parts made for **the same head**? `gate`, first line. If not, and no open remark is about the shape: `build`, nothing else, then look again. If one
   is about the shape (chin, jaw, nose), mend that first with `head --again`, then `build` once; else everything is made twice. A bald spot after a change of
   the chin is nearly always this.
3. Is the **camera** of the frame right? Gap at the cheekbone too = camera.
4. **Another frame** or one frame less: a blink, a blur, a hand.
5. A **line read by eye:** `trace`. Better than any number you invent.
6. A **`tune` key**. The reference of the step names them.
7. A **new clip** of ten seconds. Often cheaper than an hour of tuning; ask early.

**Do not push points by hand and do not edit the results in `work/`.** The next build overwrites them, and nobody knows why the head was good yesterday. If a rule in a
step is wrong for this face, change it where everything runs through it, and note it.

## The order that avoids rework

    videos -> cameras -> head (outline, neck, lids, lips) -> skin, eyes -> moods -> hair, brows, lashes, beard -> worn things -> page

A change to the left makes everything to the right old. So collect all remarks about **shape** first, mend them together, freeze the head, then go on. Before you change
the head late in the work, say what it costs: everything after it is made again (about half an hour of computer time), and small things may shift.

If several remarks are open, take them by what a person sees first: 1 calm lids and gaze, 2 hairline and tone of the hair, 3 outline of chin, jaw and cheeks, 4 corners of the
mouth and lips in a smile, 5 brows, 6 patches and seams, 7 folds per mood, 8 teeth, 9 skin in the moods, 10 lashes, pores, single hairs.

## Tracing a line by eye

You can read a lid edge, a fold or a hairline better than any detector.

    face3d.py look  --clip c1 --frame 250 --at eye_L --cm 4
    face3d.py trace lid_up_L --clip c1 --frame 250 --points 1020,1433 1061,1420 1101,1418 1140,1424

Take the numbers from the yellow scale, 6 to 15 points along the line, from one end to the other. Then open the picture that `trace` makes: red is your line, green is the
head as it is. Red must lie exactly on the edge in the photo.

| Line | Used by |
|---|---|
| `lid_up_L`, `lid_lo_L` (and `_R`), `lip_line` in a calm frame | `head` |
| `lid_up_L`, `lid_lo_L`, `lip_line`, `lip_up`, `lip_lo` in the frame of a mood, with `--mood smile` | `moods` |
| `fold_<word>` with `--mood`, for example `fold_brow_L`, `fold_cheek_R` | `moods` |
| `hairline` | `hair` |
| `jaw_L`, `brow_L`, `crease_L` (and `_R`) | nobody; `trace` prints how far the head is from your line |

There is one file for each name: a second trace of the same line replaces the first.

L and R are the **person's** left and right. In the picture the person's left eye is on the right.

## Talking with the person

- **Show pictures, not numbers.** Photo beside page, the same view, one size. "1.2 mm at the jaw" helps nobody.
- Say first what is guessed and what you already see yourself. Someone who finds a hidden guess stops believing the rest.
- Describe the difference on the **page**, never the person: "the page has the jaw 3 mm too wide".
- One question at a time, with choices.
- People know their face from the mirror, the wrong way round, and dislike it in photos. If they say "crooked" and the photo has the same, show the photo beside it, kindly, and
  turn both into the mirror view.
- They are right **that** something is wrong. They are often wrong about **what**. "The nose is too big" may be the lens.
- Ask for a new clip like this: what is missing, what to film, how long, and that it also works without: "Ten seconds from the side with your mouth open would make the
  laugh real. Or we leave it as a good guess."
- After a round, send before and after beside the photo and ask for the next one. Do not send every attempt.

## When to stop

- **Three tries without progress on one place:** stop there. Say what the limit is, offer the clip that would solve it, take the next note.
- The person says it is good. Do not go on by yourself.
- The change is smaller than the difference between two photos of the same day.
- What is left was never filmed. More tuning only moves the guess.

Honest limits, to be said when they matter: the back of the head, the crown and the neck are only as good as the clip that shows them. Moods filmed only from the front have a
guessed depth. Long, tied or very curly hair is simplified. Hair and light differ between recording days. This is a very good portrait, not a medical measurement, and not proof
of anyone's identity.

## Several helpers at once

Only for a long refinement, and only if you can keep these rules. With one or two notes, work alone.

- **One owner for each file and each step.** Shape, skin and eyes, moods, hair, page. Two people who correct the same place count the movement twice.
- Everybody works in a **copy of the project** and hands over whole result files, never half ones. One of them puts the parts together, runs `build` and `gate`.
- The **head is frozen** before the others start. Whoever changes it tells all; everything after it is made again.
- One **checker who never repairs.** The checker looks at a frozen copy, in the order of `references/checking.md`, uses frames no fit has used, and writes notes: what is seen, in which
  frame, how one can tell that it is solved. The one who made something does not close its note.
- At most three heavy steps at the same time on one computer.
- Before two versions of a file are merged, look what each of them changed. "The newer one" is not a reason.
