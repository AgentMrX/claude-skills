# Formats and frames of reference

For writing your own small checks, for adding a step, and for understanding what a file holds. Everything below `work/` can be made again from
`videos/`, `traces/` and `project.json`.

## Space, camera, light

- **Head frame:** that of the ICT face model. Centimetres. `+x` is the person's LEFT, `+y` up, `+z` out of the face. The origin lies inside the head
  behind the nose. The head stands still and the phone moves; a camera row says where the phone was.
- **Camera model** (`core.project`, `core.rays`), with `X` a point in the head frame:

  ```
  Y = X @ R.T + t        d = -Y.z  (distance along the view)
  a = Y.x / d            b = Y.y / d            D = 1 + k1 (a² + b²)
  u = cx + f D a         v = cy - f D b         place of the camera = -R.T @ t
  ```

- **Pixels:** the left edge of the picture is 0, the middle of the first pixel .5. OpenCV counts from the middle of the first pixel, so add or take .5
  when you use its keypoints or `remap`.
- **Pictures are never mirrored:** the person's left is on the right side. Clips that the phone stored mirrored are turned back once, while they are
  read.
- **Pixel limits scale:** `U = long side / 3840`. A limit of "8 U" is 8 pixels at 4K and 4 at full HD.
- **Directions:** `project.yaw_pitch(camera)`: yaw + = the camera stands on the person's left, pitch + = above.
- **Stored colour:** sRGB JPEG after `project.shoulder`, which leaves linear light up to .6 alone and bends everything above it softly under 1.
  `P.linear(picture, clip)` goes back to linear light. HDR clips are multiplied by one `gain` per clip (in `project.json`), so that the cheek lands
  near .42; values of different clips can only be compared after dividing by their gains.
- **Classes** (`project.SEG`): 0 background, 1 hair, 2 body skin, 3 face skin, 4 cloth, 5 other.

## project.json

```json
{"version": 1, "name": "NAME", "consent": true, "consent_by": "self", "created": "2030-01-31",
 "answers": {"glasses": null, "beard": null, "hair": null, "same_day": true},
 "clips": {"c1": {"file": "videos/c1.mov", "kind": "video", "role": "orbit", "mirror": true, "glasses": false, "lens": "A", "drop": [[412, 530]],
                  "w": 2160, "h": 3840, "fps": 30.0, "n": 1500, "transfer": "hlg", "gain": 0.3, "sha": "..."}},
 "tune": {"head": {"ell": 0.45}}}
```

Change it with `set PATH VALUE`; `none` removes a key. For `answers` it means "has none" (`false`), and `null` means that nobody said. `*` stands for all clips. A changed `tune.<step>` makes that step stale and `build` runs it
again. `lens`: clips with the same letter share focal length and distortion; give a clip from another phone another letter.

## Files in work/

| File | Holds |
|---|---|
| `px/<clip>/00000.jpg` | every frame, 960 pixels on the long side; for finding frames and for following the head through the film |
| `trk/<clip>.npz` | landmarks: `i` (n) frame numbers, `p` (n,478,3) positions as share of width and height, `b` (n,53) expression scores in the order of the names `n`, `t` (n,4,4) head pose of the detector, `faces`, `sharp` (n); `i2, p2, t2` second look at difficult frames, rough; `sharp_all, raw, speed` for every frame |
| `check.json` | numbers and faults of every clip |
| `frames.json` | `frames`: `clip, idx, use` (`shape`, `skin`, `outline`, `hair`, `mood`), `yaw, pitch, sharp, px_cm, hold, mood`; where no face was found, yaw, pitch and px_cm are taken from the frames beside it; `moods`: chosen frame per mood; `classes`: `model` or `colour` |
| `full/<clip>/00000.jpg` | chosen frames at full size, stored colour as above |
| `mask/`, `seg/` | soft matte of the person 0 to 255; class picture |
| `cams.npz` | one row per frame: `clip, idx, R (3,3), t (3), f, k1, cx, cy, w, h, err` (median error in pixels), `hold` (no fit may use this frame) |
| `cams_in.npz` | the cameras as `cameras` wrote them, in the frame of `points.npz` and `scan.npz`; `head` moves `cams.npz` to its head and keeps these. Read them with `P.first_cams()` |
| `points.npz` | measured skin points: `X (n,3)`, `sd` expected error in cm, `nview` |
| `scan.npz` | Object Capture mesh in the frame of `points.npz`: `V, F, posed` (share of placed frames), `err` (cm); may be missing |
| `head.npz` | the head at rest: `V (26719,3)`, `Vid` before the free wrap, `a` identity numbers, `stamp`, `trust` per skin vertex, `eye_c, eye_r, iris_r`, `mp_tri, mp_bary, mp_ok` binding of the landmarks |
| `tex/` | `face_albedo`, `face_normal`, `face_rough`, `face_scalp`, the same for `head`, `iris_L/R`, `sclera_L/R` |
| `moods.npz` | `names`, `D (moods,26719,3)` offsets from the head at rest, `ex` expression shapes, `blink_mid`, `blink_fix`, `gaze`, `source` |
| `hair.npz` | strands: `P (n,12,3)`, `W` widths, `C0, C1` colours, `group` (0 scalp, 1 brows, 2 lashes, 3 beard), `tri, bary` roots |
| `wear.npz`, `wear.json` | shirt, glasses |
| `look/*.json` | colours and numbers for the page, one small file per step |
| `guesses.json` | what was invented, per step |
| `state.json` | when each step ran, on which input, with which warnings |

`stamp` is a hash of the head at rest. Skin, moods, hair and wear store the stamp they were made for; when it differs, they hang on another head: run
them again.

## The generic head

26,719 vertices. Slices are constants in `project.py`: `FACE` 0 to 9408 (outer skin below 6706), `HEAD` to 11247 (back of head, ears, neck), `POCKET`
mouth, `SOCKET_L/R`, `GUMS`, `TEETH_UP/LO`, `EYE_L/R`, `LASHES`. `NSKIN = 11248`: everything below it is outer skin. Faces are quads in `ict.npz`;
`core.tris` cuts them into triangles.

## A small check of your own

```python
import sys; sys.path[:0] = ['SKILL/scripts/lib', 'SKILL/scripts/steps']       # run with ~/.cache/face-3d/venv/bin/python
from project import Project; from core import project, raster, tris; import cv2
P = Project('PROJECT'); head = P.head(); ict = P.ict(); cam = P.cams().row(0)
picture = P.frame(cam['clip'], cam['idx'])
F = tris(ict['f'][ict['mat'] <= 1])
seen, _, _ = raster(project(head['V'], cam), F, cam['w'], cam['h'])           # triangle per pixel, -1 = none
picture[seen < 0] //= 3
P.sheet('mine', [[picture]])                                                  # writes work/sheets/mine.jpg and prints LOOK
```

## Adding a step

One file in `scripts/steps/` with `NEEDS` and `MAKES` (paths below `work/`), `HEAD` (True when its result hangs on the head at rest), `args(parser)`
and `run(P, o)`. It may read only what it names in `NEEDS`, its own `tune` keys (`P.tune('name', 'key', default)`), and it ends with `P.sheet(...)`.
Input too weak: `raise Stop(what, ask)`. Invented instead of measured: `P.guess(step, text)`.
