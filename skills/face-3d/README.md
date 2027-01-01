# face-3d

A skill for [Claude Code](https://claude.com/claude-code): it asks you for a few phone videos of your face and builds a realistic 3D head from them
that moves, with your own shape, skin, eyes, hair and expressions. You get a web page and, if you like, a Blender file.

[![A face is measured in video frames, becomes wire, clay and skin, and then moves in the browser](assets/readme/preview.webp)](https://github.com/f/face-3d-skill/releases/download/v1.0.0/face-3d-film.mp4)

**The example is live at [fka.view.fast](https://fka.view.fast):** turn the head, choose a mood, open the settings, change hair, light, glasses and clothes.
The picture above opens the [film about how it was made](https://github.com/f/face-3d-skill/releases/download/v1.0.0/face-3d-film.mp4) (2:20, with sound).

This head was made in long sessions with Claude Code from 13 phone videos and 5 photos. The skill is what was learned on the way, packed into steps.
A first head from two clips is simpler than the one in the film; it gets closer with more clips and with the talk afterwards.

## What you get

- **A page** (`page/index.html`, or everything in one file): turn the head, choose moods, move sliders for face, eyes, mouth, hair, skin, light and
  camera. It blinks, breathes and follows the pointer. Works offline. Made for computers and phones; tested in Chrome, also in a window as small as a
  phone, not yet on a real phone.
- **A Blender file** (optional) with materials, expressions as shape keys and simple controls.
- **A list of guesses:** what your videos did not show is named, not hidden.

## What to film

Two clips are enough to start, about two minutes, no special gear:

1. **Once around your calm face, about 50 seconds.** Raise your right hand for a second. Then relax, lips closed, eyes on one far point. The phone, 30 cm
   away, moves slowly from ear to ear, once more a bit lower, once more a bit higher. Only the phone moves.
2. **Faces, about 75 seconds.** Look into the lens from 40 cm: calm, small smile, big grin, eyes shut, laugh, sad, angry, surprised. Hold each for 3
   seconds.

Soft white light from the front, no filter, 4K if the phone has it. Five more clips and a few photos make neck, back of the hair and eyes real instead
of guessed; Claude tells you which ones are worth it. All details: [recording guide](references/recording-guide.md).

## Install

You need [Claude Code](https://claude.com/claude-code), in the terminal or in the desktop app. The skill runs programs on your computer, so the chat on
claude.ai alone is not enough.

**1. Get the skill**

```sh
git clone https://github.com/f/face-3d-skill ~/.claude/skills/face-3d
```

**2. Start a new session** in an empty folder and check that it is there:

```sh
mkdir my-head && cd my-head && claude
```

Type `/face-3d`. If it is in the list, it is installed.

**3. Say what you want**

> Make a 3D head of me.

Claude asks for the videos first, checks them, asks again if one shot is missing, and shows a list of downloads before it fetches anything.

| | |
|---|---|
| Only for one project | clone into `.claude/skills/face-3d` inside that project |
| Without git | download `face-3d.skill` from the [latest release](https://github.com/f/face-3d-skill/releases/latest), it is a zip file: unpack it into `~/.claude/skills/` |
| Update | `git -C ~/.claude/skills/face-3d pull` |
| Remove | delete `~/.claude/skills/face-3d` and the downloads in `~/.cache/face-3d` |

## Example

The finished example is [fka.view.fast](https://fka.view.fast), and the
[film](https://github.com/f/face-3d-skill/releases/download/v1.0.0/face-3d-film.mp4) shows how it was made.

## What you say, what Claude does

| You say | Claude does |
|---|---|
| Make a 3D head of me. | asks whose face it is and sends the recording guide for two clips |
| Here they are: ~/Downloads/around.mov and ~/Downloads/faces.mov | checks light, sharpness and angles, and asks for one clip again if it must |
| (yes to the downloads) | builds the head and opens the page |
| My chin is too long, and my hair is not that dark. | measures both in your frames, changes the head, shows before and after beside the video |
| Give me the Blender file, too. | writes `head.blend` with moods as shape keys |
| Delete everything about me. | removes videos, frames and head from the project folder |

## What the computer needs

| | |
|---|---|
| Computer | Mac with Apple silicon (tested), Linux (written for it, not tested yet), Windows only inside WSL (not tested) |
| Memory | 16 GB; the hair step used 8 GB with eight clips |
| Programs | ffmpeg, Chrome or Edge for the checks, a C compiler if there is one, Blender for the .blend file (tested with 5.3, written for 4.2 and newer) |
| Python | 3.10 to 3.12; the skill makes its own environment in `~/.cache/face-3d` |
| Downloads | about 280 MB once: Python packages, two small MediaPipe models, the ICT face model. Asked first |
| Disk | 8 GB free, 3 to 4 GB per person while building |

On a Mac the matte comes from Apple's Vision, and Object Capture adds a scan. Everything works without them, a little softer.

## How long

20 minutes (two clips) to two hours (eight) of machine time for the first head on a fast Mac, most of it unattended. The likeness comes in the talk afterwards: you
say "my chin is shorter", Claude measures it in your frames, changes the head and shows both side by side. Plan an evening, not five minutes.

## Privacy

- Your videos and your head stay on your computer. The scripts of this skill open a network connection only in `setup`.
- Claude itself looks at contact sheets of your face to judge the result. Those pictures go to the Claude service like everything else in the
  conversation.
- Phone videos contain the place where they were filmed. Do not pass on the folder `videos/`.
- A 3D head is as private as a photo. Only build your own, or that of a person who agreed. Claude refuses public figures, pictures from the web and
  children without a parent.
- `face3d.py clean --all` deletes everything about a person.

## Honest limits

- **Made and tested on one person so far**, an adult with short, straight hair and no beard. Other faces, long or curly hair, beards and dark skin are
  written for but not proven. Tell us how it went.
- Long hair, braids and head coverings are only roughly modelled or left out.
- What no clip showed is generic: usually the back of the hair, the neck, the inside of the mouth. The skull under the hair is always generic; with
  very short hair the top of the head can come out 2 to 3 mm too high.
- It is a likeness for the screen, not a measurement. Do not use it for medical work or for identification.
- It does not talk: there are expressions and a blink, no lip sync.

## How it works

Face points give the first camera poses; thousands of tiny skin details, found again in up to 200 frames, make them exact to one to three pixels
and measure the skin in space. A generic head (ICT-FaceKit) is bent onto those points and onto the outline of the face in every frame. The colour of the
skin is taken from the frames after the light has been worked out and removed. Each expression is solved from the best frame that shows it. Hair is grown strand by strand
along the directions seen in the pictures. Then the page is compared with frames no step has used, and corrected.

The step by step version is in [SKILL.md](SKILL.md) and [references/](references).

## Credits and licence

MIT, see [LICENSE](LICENSE). Built on the [ICT face model](https://github.com/USC-ICT/ICT-FaceKit),
[MediaPipe](https://github.com/google-ai-edge/mediapipe), [three.js](https://threejs.org), OpenCV, NumPy and SciPy: see
[THIRD_PARTY.md](THIRD_PARTY.md).

Music of the film: "As Magec Sleeps" by David J. Barrios, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), excerpt.
