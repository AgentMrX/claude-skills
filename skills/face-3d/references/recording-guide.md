# Recording guide

What to ask for, why each clip matters, what to say when one of them is not good enough. The three blocks between the markers are what `face3d.py
guide` prints: send them to the person as they are (translated if the conversation is in another language), then wait.

- `python3 $SKILL/scripts/face3d.py guide` prints: before filming, the minimum (2 clips), how to send
- `... guide --full` adds the five extra clips and the photos

Send the minimum first and offer the rest in one sentence ("Five more short clips make the neck, the back of the hair and the eyes real instead of
guessed. Want the list?"). A long list on the first day is the best way to get no video at all.

<!-- before -->
**Before you film (2 minutes)**

- Any phone from the last years, front or back camera. Video in 4K with 30 pictures per second if the phone can do it. No filter, no beauty mode, no
  portrait mode, no zoom, no slow motion. Every clip is one take: do not trim or cut it. Wipe the lens.
- Soft white light from the front: face a large window by day, no sun on the skin. In the evening: all white lamps of the room on, no coloured lamps,
  no screen as the only light.
- Hair off the forehead and behind the ears. Glasses off. No make-up if you do not mind. A collar that shows the neck.
- All clips on the same day, in the same place, with the same light and the same shave.
- Best: somebody else holds the phone while you sit still, with your head against a wall or a headrest.
- Alone: front camera, arm stretched, elbow up. Go to the right ear with the phone in your right hand and come back to the front. Change hands there
  while the video runs on, then go to the left ear with your left hand. A short shake at the change does no harm.
<!-- /before -->

<!-- minimum -->
**Clip 1: once around the calm face (about 50 seconds)**

1. Start the video and hold up your RIGHT hand for a second.
2. Then hands down. Relax the face, lips closed, look at one point far away. From now on only the phone moves: do not follow it with your eyes or your
   head.
3. Hold the phone about 30 cm away, upright, so that the face fills more than half of the picture.
4. Move it slowly from the front to one ear until that ear is in the middle, back over the front to the other ear. That takes about 15 seconds.
5. The same way once more a bit lower (the camera looks up under the chin), and once more a bit higher (it looks down on the forehead).

**Clip 2: faces (about 75 seconds)**

Phone at eye level, 40 cm away, now look INTO the lens and keep the head still. Hold up your right hand for a second. Then make each face, hold it for
3 seconds, and relax for 2 seconds in between:

calm - small smile, lips closed - big grin with teeth - eyes softly shut - laugh with the mouth open - sad - angry - surprised, brows up and mouth
open - worried - one eyebrow up - wink - kiss - sleepy - mouth wide open

Overdo it a little. The most important ones come first: if it gets too much, stop after surprised.
<!-- /minimum -->

<!-- full -->
**These make it better. Send as many as you like.**

3. **From arm's length (30 seconds).** Sit upright, body and head completely still, somebody walks around you with the phone at 60 to 80 cm, from as
   far behind one ear to as far behind the other as possible. Neck, ears and jaw come from this one.
4. **The faces from the side (2 x 30 seconds).** The same faces as in clip 2, with the phone at your left, a quarter turn from the front, then at your
   right. From the front nobody can see how far lips and cheeks come forward.
5. **Hair (30 seconds).** Head bowed towards the camera, then both temples, the crown, the back of the head, the nape. Stay 3 seconds on each. A
   helper makes this easy.
6. **Eyes (15 seconds).** As close as the phone can focus, bright light, look up, down, left, right, then into the lens.
7. **Four photos,** sharp and in good light: front, half left, half right, a big smile.
8. **Glasses,** only if you wear them and want them on the head: clip 1 again with glasses on, 15 seconds are enough.
<!-- /full -->

<!-- send -->
**How to send them**

Send the original files, not copies from a messenger (those are made small). Copy them by AirDrop, cable or your own cloud folder into a new folder on
this computer, for example "my-head" on the desktop, with nothing else in it, and tell me its name. Dragging them into this chat works too if they are
not too large.

The videos and the finished head stay on this computer. To check my work I open still pictures from the videos and of the head in this conversation;
these are sent to the Claude service like everything else you write or show me here. I upload and publish nothing.
<!-- /send -->

## What each clip buys

| Clip | Carries | Without it |
|---|---|---|
| 1 close orbit | shape of the face, all cameras, skin, ears, brows, front hairline | no head: never go on without it |
| 2 faces from the front | moods, blink, teeth, inner lips | generic moods on the own face; ask at least for smile, grin and eyes shut |
| 3 arm's length | neck, back of the ears, jaw seen against a free background, hair outline | the neck is generic (`GUESS`), the back of the hair too |
| 4 faces from the side | depth of every mood | lips and cheeks move only as far as the generic shapes say |
| 5 hair | crown, back, whorl, density | hair there is continued from the sides |
| 6 eyes | iris pattern, colour, veins | iris from normal frames, softer; under 60 pixels a generic pattern in the measured colour |
| 7 photos | a judge no fit has seen, sharper skin | only video frames to compare with |
| 8 glasses | shape and seat of the glasses | a plain frame of the usual size |

The raised right hand is not decoration: front cameras of many phones store the picture mirrored, and no program can see that in a face. In the check
sheet the hand must be on the LEFT side of the picture (you stand in front of the person). No hand? Look for writing in the background, a watch, a
parting or a mole in another photo, or ask: "Is the small mole on your right or on your left cheek?" Never guess.

## Asking again

One missing thing per message, in this order: what is wrong, what to film, how long it takes. Then offer to go on without it and say what becomes a
guess. `check` prints the sentence as `ASK`; make it friendlier and add what you saw on the sheet.

| `check` says | Usual cause | What to say |
|---|---|---|
| not the right / left side | the phone stopped at the cheek | "I can see your face from the front, but your right ear never gets to the middle of the picture. Could you film clip 1 again and go on until the phone looks straight at your ear, on both sides? 50 seconds." |
| blurred, few steady frames | fast arm, dark room | "It is a bit blurred because the phone moved fast. Half that speed is perfect, and one more lamp helps." |
| face fills only ... | too far away | "Please come closer: about 30 cm, so that your face fills more than half of the picture." |
| face is not calm | talking, smiling, following the phone with the eyes | "Your lips moved in clip 1. Lips closed, eyes on one far point, and only the phone moves." |
| too dark / burnt out / coloured light | lamp behind, sun on skin, coloured lamps | "The light is very orange. Could you do it once more facing the window, with the coloured lamp off?" |
| only 1280x720 | the file went through a messenger | "This is a small copy. The original is on your phone: AirDrop, cable or a cloud folder keep it." |
| faces not found | held too short, too shy | "I found smile, grin and surprised. Missing are angry and eyes shut. 15 seconds, each held for 3." |
| a second face | somebody in the background, a mirror, a poster | leave it out with `drop`, see below; only ask again when the person is hidden |
| `cameras` stops: frames do not fit together | the head turned with the phone, or the face moved | "Your head turned along with the phone. Lean it against a wall and move only the phone." |

At most two rounds of asking for the same clip. After that build with what is there and name the guess.

A part of a clip that is bad does not cost the whole clip: `set clips.c1.drop "[[412, 530]]"` leaves frames 412 to 530 out (the numbers are on the
check sheet), then run `check` again.

## Alone, without a helper

- **Better:** as printed above: front camera, arm stretched, elbow up; right hand to the right ear, back to the front, change hands there while the
  video runs on, left hand to the left ear. One take, because the cameras are found by following the head through the film.
- **Somebody sends two halves instead,** each from the front to one ear: take them. `check` cannot guess what a half is, so give both the role yourself
  (`set clips.c1.role orbit`, `set clips.c2.role orbit`) and run `check` again. Look at `cameras.jpg` with extra care.
- **Second choice:** the phone stands on a shelf and the person turns slowly on a swivel chair. The light then moves over the face and the background
  no longer helps; the skin gets softer, the scan of macOS often fails, and the rest still works.

## People are different

- **Beard:** leave it as it is, film as usual, say "beard". Skin under a full beard cannot be seen, so the chin below it is a guess.
- **Long hair:** tie it back for clips 1 and 2 (the face needs a free outline), wear it open for clip 5. Long hair is only roughly modelled so far.
- **Head covering:** film with it. Never ask anybody to take it off. Set `answers.hair covered`; the hair step is skipped and the covering is not
  modelled, say so before you start.
- **Cannot make some faces, or cannot keep still** (age, illness, a facial palsy): take what is there and never comment on it. An asymmetric smile is
  part of the likeness.
- **Children:** only with a parent present who agrees, and only then.
