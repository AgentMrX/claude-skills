---
name: face-3d
description: >-
  Turn a few phone videos of a person into a realistic, movable 3D head in the browser (and Blender): own face shape, skin, eyes, hair, moods,
  sliders for every part. Asks for the videos first, with a friendly recording guide, checks them, builds the head on this computer and refines it
  by comparing with the frames. Use this skill whenever someone wants a 3D model, avatar, digital double or 3D scan of their face or head, shares
  face videos or selfies for 3D, says "make me in 3D", "my face in Blender / three.js", or wants to fix the likeness of such a head, even without
  the word 3D scan. Not for fictional characters, not for faces of people who have not agreed.
---

# face-3d: a 3D head from phone videos

You ask a person for a few videos of their own face, check them, build a head that turns, blinks and changes its expression in the browser, show it
beside the real frames, and improve it with the person until it is recognisable. Two things decide the result: the recordings, and how carefully you
look at your own pictures. The scripts do the arithmetic; they do not see that a chin is wrong. You do.

`$SKILL` is the folder of this file, `$P` the project folder of the person. Everything goes through one command:

```sh
python3 "$SKILL/scripts/face3d.py" COMMAND --project "$P"     # without COMMAND: the list
```

Every step prints lines that start with a key word. Act on them:

| Line | Meaning | What you do |
|---|---|---|
| `LOOK file` | a picture that lets you judge the step | open it with the Read tool, every time, before you go on |
| `WARN` | works, but weaker | remember it; mention it if it touches what the person will see |
| `GUESS` | invented, not measured | put it on the list you show with the result |
| `STOP` + `ASK` | the input is not good enough (exit 3) | ask the person in your own friendly words, one thing at a time |
| `ERROR` | the program failed (exit 1) | read `work/log/<step>.txt`; that is not the fault of the person |
| `NEXT` | the command that follows | run it once you have looked |

```
$P/project.json   roles of the clips, answers, tune{}: change it with `set`, never by hand
$P/notes.md       remarks of the person, open and closed: `note`
$P/videos/        copies of the recordings (originals are never touched)
$P/traces/        lines you read by eye: `trace`
$P/work/          all results; work/sheets/ holds the pictures to look at, work/log/ the full output
$P/page/          the finished page          $P/deliver/   what you hand over
```

## Before anything else: whose face, and who sees it

- Build only the person's own face, or that of an adult who agreed. Ask when it is not clear: "Is that you, or does the person know about it?"
- Refuse, kindly and without a lecture: public figures, exes, colleagues "as a surprise", people who died without the family wanting it, pictures
  taken from the web, children without a parent present who agrees.
- The videos and the head stay on this computer. The scripts open a connection only in `setup`, after a yes. Say it truthfully: the still pictures you
  open in this conversation are sent to the Claude service like every other message. The videos are not.
- Phone videos carry the place where they were filmed. Never pass on `videos/`.
- Never publish, upload or send a head, a sheet or a video. If the person wants it on a website, hand over the files and let them do it, or ask for a
  clear yes for exactly this file and this place.
- Do not comment on looks. Describe differences, not flaws: "the jaw is 3 mm too wide on the page", never "your jaw is wide".

## Step 0: ask for the videos

If files are already there (paths in the message, attachments, "they are in my Downloads"), go to step 1. If not, your FIRST answer is the request for
videos. Do not install, download or run anything before that, except this one command, which needs nothing:

```sh
python3 "$SKILL/scripts/face3d.py" guide            # before filming, the 2 clips, how to send
python3 "$SKILL/scripts/face3d.py" guide --full     # with the extra clips
```

Send the text it prints, in the language of the person, with an opening like this:

> Yes, I can build that from your phone. I need two short videos, about two minutes together; I will check them before anything else and tell you if
> one has to be filmed again. The first version then takes this computer about 20 minutes to an hour, and we improve it together: plan an evening. It
> needs a Mac with Apple silicon or Linux, and 8 GB of free space. Is it your own face, or that of an adult who knows about it and agrees? I only
> build those two. Do you have a beard? And do you usually wear glasses, so should the head have them? Please film without them.

and close it like this:

> Five more short clips would make the neck, the back of the hair and the eyes real instead of guessed. Shall I send that list too?

Then wait. Rules for this step:

- A `WARN` line under the text of `guide` is for you: this computer cannot build the head. Tell the person that first, before they film for nothing.
- **It is for a website?** Say in one sentence now: "You get one HTML file for your site and put it online yourself; whoever opens the page can also save
  the head, so decide that before we start."
- **The minimum is two clips:** once around the calm face (50 s), and faces into the lens (75 s, at least smile, grin, eyes shut). Without the first
  one there is no head. Without the second the moods are generic.
- **Photos alone are not enough.** Say so and ask for clip 1. Photos help later, as judges.
- **Files from a messenger are too small.** Ask for the originals: AirDrop, cable, own cloud folder, into a new folder of their own.
- Somebody has only old videos, or cannot film again? Take them, run `check`, and say plainly what will be weak.
- For the first request the output of `guide` is enough. Read `references/recording-guide.md` when the person films alone, has a beard, long hair or a
  head covering, or when a clip must be filmed again.

## Step 1: set-up (once per computer)

```sh
python3 "$SKILL/scripts/face3d.py" setup            # only looks and lists
```

It shows what is there, what is missing, and what would be downloaded with sizes: Python packages (about 130 MB), two MediaPipe models (20 MB), the
generic ICT head (about 130 MB). Show this list to the person, say that it goes to `~/.cache/face-3d`, and wait for a yes. Then `setup --yes` (5 to 10
minutes). Files that are already on the computer: `setup --yes --from FOLDER`.

- ffmpeg missing: the person installs it (`brew install ffmpeg`, `sudo apt install ffmpeg`), or you do after a yes.
- Mac with Intel processor: MediaPipe has no build for it. Linux or another computer.
- Windows: inside WSL. Not tested.
- In doubt whether the installation works: `selftest` builds an invented person and compares every step with the known truth (about 10 minutes).

## Step 2: check the recordings

```sh
python3 "$SKILL/scripts/face3d.py" new "NAME" --consent self --project "$P"      # or --consent agreed
python3 "$SKILL/scripts/face3d.py" add FILES... --project "$P"
python3 "$SKILL/scripts/face3d.py" check --project "$P"
```

No name given: use "me"; `set name "..."` changes it later. Put `$P` where the person keeps things (`~/face-3d/NAME`), not into a repository and not into
a temporary folder. `add` takes every video and photo of a folder: list the folder first and give only the files the person meant. `check` reads every
frame (about half a minute per minute of video) and prints a table and `work/sheets/check.jpg`. Open the picture and answer six questions:

1. **Mirrored?** In the first pictures of a clip the raised RIGHT hand must be on the LEFT side of the picture. If it is on the right, the phone
   stored a mirror image: `set "clips.*.mirror" true` (or a single clip: `set clips.c2.mirror true`), and run `check` again. No hand: read a text in
   the background, look for a watch, or ask on which cheek a mole is. If the person has said it by themselves, take their word. After `mirror false`
   nothing has to run again. `build` refuses to start before this is decided. A wrong answer gives a perfect head of somebody's mirror image, and
   nobody notices until the parting is on the wrong side.
2. **Is every clip what the table says?** Roles are guessed: `orbit` (round the calm face), `moods`, `moods_side`, `body` (arm's length), `hair`,
   `eye`, `glasses`, `photo`, `unused`. Correct them: `set clips.c3.role hair`. A clip with glasses on: `set clips.c4.role glasses`.
3. **Is the face calm in the orbit**, lips closed, the head not turning with the phone? The background must slide past behind the head.
4. **Is everybody in the picture the right person?** Somebody else, a mirror, a poster: `set clips.c1.drop "[[412, 530]]"` leaves frames out.
5. **Light:** soft and white? One hard lamp from the side is the most common reason for blotchy skin later.
6. **Does the table miss a face that you see on the sheet?** `smile? (frame 63)` means: nearly. Look at that frame; if it shows the smile, name it:
   `set tune.frames.moods.smile '{"clip": "c3", "idx": 63}'`. Do not ask for a face that is already there.

Also fill in what you know, and ask for the rest in one short question while the computer works: how is the hair worn, straight or curly, is the head
covered, and what is printed inside the arm of the glasses (like `50 [] 19 145`)?

| Answer | Set |
|---|---|
| beard | `set answers.beard no`, `stubble`, `short` or `full` |
| hair | `set answers.hair short`, `long`, `tied`, `shaved`, `bald` or `covered`; waves and curls: `set tune.hair.curl 0.3` (`references/hair.md`) |
| glasses | `set answers.glasses true`; size in cm, lens and bridge: `set tune.wear.glasses '{"lens": 5.0, "bridge": 1.9}'` (`references/wear.md`) |

**When it stops,** ask for ONE thing: what is wrong, what to film, how long it takes. `ASK` gives the content, you give the tone; what stands in the
`WARN` lines is not asked for. Add the way out: "If you would rather go on with what we have, that works too, then the left ear will be a guess." If
they choose that: `build --anyway`. Ask at most twice for the same clip, then build with what is there and name the guess.

## Step 3: the first pass

```sh
python3 "$SKILL/scripts/face3d.py" build --project "$P"                   # everything that is not up to date, in order
python3 "$SKILL/scripts/face3d.py" build --to cameras --project "$P"      # only up to a step
python3 "$SKILL/scripts/face3d.py" status --project "$P"
```

About 20 minutes with two clips on a fast laptop, an hour or two with eight (finding the cameras takes most of it). Run it in the background, tell the
person roughly how long, and look at each sheet as soon as it exists; a bad early step makes every later one useless. Recommended stops:
`--to cameras`, `--to head`, `--to hair`, then the rest. `scan` (Object Capture, macOS, 10 minutes) runs only when the film gave few skin points, or with
`build --scan`: the head of the test person was just as good without it.

| Step (minutes, two clips) | Sheets in `work/sheets/` | Ask yourself | If not |
|---|---|---|---|
| `check` (1) | `check` | see step 2 | see step 2 |
| `frames` (1) | `frames` | Does every mood picture show that mood? Is the matte tight, without a chair or a hand? Do hair and skin have the right colours? | other frame: `set tune.frames.moods.sad '{"clip": "c2", "idx": 415}'`; `references/moods.md` |
| `cameras` (9) | `cameras` | Does the green outline sit on the head in all 12 pictures, also in the side views? Are the camera places one smooth path? Are the green bars mostly under 3 pixels? | `references/cameras.md` |
| `scan` (9, rarely) | `scan` | Are both ears there? Is it the same person as the clay head? | `scan --again`, or go on without it: `head --no-scan` |
| `head` (3) | `head_clay`, `head_face`, `head_outline`, `head_eyes` | In clay, without any colour: is it this person? Jaw, chin, nose from the side? Do the lid lines sit on the lids? | `references/shape.md` **before you go on** |
| `skin` (3) | `skin` | Even colour, no shadows or lamp colours, no hair or background smeared on the skin? | `references/skin-eyes.md` |
| `eyes` (1) | `eyes` | Iris colour like in the frame beside it, white not pure white? | `references/skin-eyes.md` |
| `moods` (2) | `moods` | Real face and model, row by row: same mouth, same lids, same brows? Lids closed in the blink? | `references/moods.md` |
| `hair` (3) | `hair`, `hair_edge`, `brows` | Hairline, parting, sides, crown: like the frame? No bald spots, no hair on the forehead or the ears? | `references/hair.md` |
| `wear` (1) | `wear` | Collar and glasses seated, nothing cuts through the skin? | `references/wear.md` |
| `pack` (1) | `pack` | Does the page start without an error? | `references/page.md` |
| `compare` (1) | `compare_face`, `_sides`, `_eyes`, `_moods`, `_hair`, `_held` | Photo beside page: would the person's mother recognise it at thumbnail size? | step 5 |
| `gate` (2) | `gate` | Any line that failed? | the line names the reference |

**Judge the shape in clay, before the skin is on.** Colour hides wrong shape, and everything after `head` is attached to it. When others already build
on the head, `head` freezes it; `head --again` makes a new one, and then skin, eyes, moods, hair and wear must run again (`build` does that by
itself).

What was not filmed becomes a `GUESS` line and lands in `work/guesses.json`. That is fine. Hiding it is not.

## Step 4: show it

1. Look first yourself, at `compare_face.jpg` and `compare_sides.jpg`, in three sizes: thumbnail (likeness), normal, close (skin, lids, hairline).
   Mend what is obviously wrong before you show it (step 5 without the person).
2. Send the sheet with photo beside page, and start the page: `serve --project "$P"` prints an address that works on this computer only. In the
   background.
3. Say three things, short: what is good, what you know to be wrong, what is guessed. For example:

> Here is the first version: http://127.0.0.1:52011/ . Drag to turn, moods and sliders are on the right. Forehead, nose and eyes match your video to
> about a millimetre. Two things I already see: the hair at the temples is too thin, and your smile lifts the right corner more than mine. Guessed,
> because no clip shows it: the back of your hair and your neck. What looks wrong to you? Rough words are fine: "too old", "that is not my chin".

Expect "it looks strange, but I cannot say why". Then offer choices: "Is it more the eyes, the mouth, or the outline of the face?"

## Step 5: refine, together

Most of the likeness comes from here. One remark at a time, always the same loop:

1. **Write it down** in their words: `note "chin looks too long"`.
2. **Find the frame** that shows the place best, and look at it close: `look --clip c1 --frame 250 --at chin --model` draws the model lines over it.
   One look at a time: the next one overwrites the picture.
3. **Look at the page from the same camera:** `compare --place chin` gives photo, page before, page now, clay. Do it before you change anything, else
   there is no "before". No clip shows the place (often `back` and `crown`)? The same command then draws the page alone.
4. **Find the cause, not the symptom.** "Too old" is often light in the skin texture or lids that sit 1 mm too low. "Looks angry" is brows. "Not my
   chin" is the outline at 45°. The fault table is in `references/checking.md`.
5. **Change one thing,** half as much as you think: a `trace` you read by eye, a `tune` key, another frame, or an exclusion. The references name them.
   There is no undo: before `head --again` copy the project (`cp -R "$P" "$P-before"`), and delete the copy when the person is content.
6. **Run the step and `build`,** then the same picture again: photo, before, after. Better in all three sizes? Keep it. Else take it back.
7. **Close the remark only with that picture:** `note --close 1 --picture work/sheets/compare_chin.jpg`. It must be newer than the page.
8. Show the person before and after beside the photo, and ask for the next one.

The person is right about the likeness even when your numbers are good. The person is not always right about the cause. After three tries without
progress on one place, say so, name the limit, offer another clip that would solve it, and go on with something else. `references/refining.md` has the
whole method.

| It is about | Read | Step |
|---|---|---|
| filming, retakes, what a clip buys | `references/recording-guide.md` | `check` |
| outline does not fit, mirrored, blurred, lens | `references/cameras.md` | `cameras` |
| face shape, jaw, chin, nose, lids, lips, ears, neck, age | `references/shape.md` | `head`, `trace` |
| smile, brows, wink, blink, folds, teeth in a laugh | `references/moods.md` | `moods` |
| skin colour, spots, shine, pores, iris, white, teeth | `references/skin-eyes.md` | `skin`, `eyes` |
| hairline, density, length, grey, brows, lashes, beard | `references/hair.md` | `hair` |
| glasses, shirt, other things to wear | `references/wear.md` | `wear` |
| page, sliders, light, slow phone, embedding | `references/page.md` | `pack` |
| Blender | `references/blender.md` | `blender` |
| "is it good?", limits, table of faults | `references/checking.md` | `compare`, `gate` |
| the talk, notes, when to stop, several agents | `references/refining.md` | `note` |
| file formats, frame of reference, writing own code | `references/formats.md` | |

## Step 6: hand it over

```sh
python3 "$SKILL/scripts/face3d.py" deliver --project "$P"        # one HTML file, pictures, report; --light for old phones and for sending
python3 "$SKILL/scripts/face3d.py" blender --project "$P"        # deliver/head.blend, with --render also a picture
```

Look at the pictures in `deliver/` once more. Give the paths and three sentences: how to open it (double click, works offline), what is guessed, and
that this file is as private as a photo: whoever has it can show this face with any expression. Ask whether the working files should stay (`clean
--frames` frees most of the room, keep them if more refining is likely) or everything should go (`clean --all`, after a clear yes; it cannot be
undone).

## Rules that saved the most time

1. The shape first. No skin, no hair, no light makes up for a wrong jaw.
2. Judge in clay, from the front, 45° and 90°. The 45° view tells the most about likeness.
3. The outline in the frame decides. Face landmarks lie by millimetres at lids, jaw and in side views.
4. Compare only through the solved camera, never "roughly the same angle". Phones at 30 cm make noses large.
5. Never judge skin colour in a frame with a coloured lamp, and never tint the skin to hide a light.
6. Do not trust an error measured on frames the fit has used. `compare_held` shows frames nobody used.
7. One cause, one fix. Two corrections on the same place fight each other for the rest of the project.
8. There is one resting head. Skin, moods, hair and glasses hang on it. Change it early or not at all.
9. Do not invent movement: a mood does what the frames show, no more.
10. What nobody filmed is a guess. Name it, or ask for ten more seconds of video.
11. Open the picture. A step that ended without an error has not succeeded yet.
12. At most three heavy steps at once, and keep 3 GB of disk free, or the computer of the person becomes unusable.

## How such a conversation goes

> **Person:** Can you make a 3D version of my head for my website? **You:** Yes, from your phone. *(consent question, glasses, beard; the text of
> `guide`; the offer of the longer list)* **Person:** *(drops two videos)* That is me, no glasses. **You:** *(setup: list of downloads)* May I fetch
> these 280 MB? They stay in a cache folder. — **Person:** Sure. **You:** *(new, add, check; opens the sheet: the hand is on the right side, so mirror
> true)* The faces are great. In clip 1 your right ear never comes into the middle. 50 seconds more, or shall I go on and guess that side? —
> **Person:** I'll do it again. *(new file)* **You:** *(add, check: good; `set clips.c1.role unused`; build --to cameras, looks; --to head, looks at
> the clay; the jaw is too wide, finds the frame, traces it, runs head again)* The shape is there, now skin and hair, half an hour. **You:** *(looks
> at compare_face and _sides, mends the temples)* First version: *(address, sheet, what is wrong, what is guessed)* **Person:** Looks like my brother.
> The eyes? **You:** *(note; look --at eye_L; the upper lid is 1 mm too low; trace; head, build; same picture again)* Before and after, beside your
> video. Better? **Person:** Oh wow. Yes. Hair is a bit much on top. **You:** *(one remark after the other, then deliver)*

## Lessons from real runs

- Clips of a front camera were stored mirrored. A text in the background gave it away; the face alone never would have.
- The phone stored HDR, in which skin is brighter than white paper. The scripts turn it back into normal light; many other tools show such faces
  washed out.
- The landmark detector finds nothing beyond about 75 degrees, from behind, and when the face fills more than the picture. That is normal: these
  frames are placed later by following the head through the film, so a table that says "face in 85 %" is a good orbit.
- That thread through the film must not break. One take without cuts matters more than a perfect path of the phone; a blurred second in it is bridged.
- Object Capture failed as long as it saw shirt and neck: they do not turn with the head. It now gets the head only, but it is not the same twice: one
  of three runs on the same clip lost a whole side of the head, the next run had it. When it fails, nothing is lost: the skill finds its cameras
  without it, typically within 2 mm of the same places.
- In side views the landmarks were up to 15 degrees off. Trust the outline.
