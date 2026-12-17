# Optional media for Papercraft

Use this guide when a supplied file or a generator can help with a specific part of the brief. Start at the
decision you need to make. A world can be designed, built, scored and rendered entirely in code.

## 1. Choose the route

- **No generation requested.** Use the brief, the user's references and the paper spec. Draw prints with
  [procedural art](procedural-art.md), build the [structures](structures.md), choreograph the
  [motion](motion.md) and use [paper sounds and music](sound.md). Skip provider setup.
- **Files already supplied.** Inspect them locally. Record which properties to follow and which assets may appear
  in the work. A supplied video can set the rhythm of a reveal without contributing a single frame to the export.
  Skip straight to section 3.
- **Bring your own model.** Use the user's local workflow, built-in generator or hosted service. Check what it
  can do, describe the subject, input roles, intended use and delivery format, then adapt to its own controls.
  For a local-only brief keep inputs, processing and outputs local. If the user runs the model themselves, give
  them the same brief with framing, size, timing and input order. Apply section 3 to what comes back.
- **fal.** When chosen, use the connection that fits the project (section 2). The art direction and checks in
  section 3 work with any provider.

If generation is authorised and the user leaves the choice open, use an existing workflow that fits the task,
privacy needs and budget. An installed tool alone grants no permission. Keep to the agreed media and number
of attempts. Before sharing anything externally, check that the
specific inputs may be sent there, including screenshots, gallery images and private designs. Where a style
reference cannot be shared, describe its craft in words. Ask only about a decision that affects the work.

## 2. Using fal

Choose one route. For current capabilities, input requirements, formats and pricing, consult the connected
tool and the chosen model's page in the [fal model gallery](https://fal.ai/explore).

| Route | When to use it | How to work |
|---|---|---|
| [fal plugin](https://fal.ai/docs/documentation/setting-up/codex-plugin) | Working in a supported chat or coding agent | Use the connected plugin to find a suitable model, describe the task and review the result in context. |
| [fal generation MCP](https://fal.ai/docs/documentation/setting-up/mcp) | An agent or editor with MCP support | Connect through the host using fal's guide. Choose its media generation service. The documentation server is for looking up help. Use the tools the host exposes. |
| [fal Model APIs](https://fal.ai/docs/documentation/model-apis/overview) | A script, an existing pipeline or repeatable batches | Follow the model's current API example and [client setup](https://fal.ai/docs/documentation/model-apis/inference/client-setup). Keep credentials in the build environment or server, outside the browser and repository. |

For a multi-shot project, prove one difficult shot or asset before spending the rest of the budget. If a job is
pending or a connection drops, check the existing job before submitting again. Follow the provider's current
[guidance on inference](https://fal.ai/docs/documentation/model-apis/inference) for long runs. Never quietly
move the work to another provider or start a paid retry outside the agreed scope.

## 3. Choose the smallest useful output

**Images for direction, parts or a final still.** For a direction frame, use the play camera, the film's actual
lens or the page's frontal view. For an editable piece, ask for separated front views with clear gaps and no
cast shadows. Check the cut line, holes, palette and reading order before mounting art with `imageCard`.
[Image prompts and cutouts](image-gen.md) covers input roles, character sheets, `extract_cutouts.py` and textures.
Keep UI labels and exact marks editable in the page.

> A midnight post office built into a folded envelope. Cream card walls, ink-blue roof, one vermilion stamp.
> Three layers of printed paper per window. A warm light behind the panes, cool contact shadows on the page.
> Long lens angled down. The postal bicycle and the open slot share the sharp band.

**Video for motion, a shot or a finished clip.** A short motion study can settle the tempo of a fold or the
camera path before a long render. Use approved keyframes when supported. Specify what moves, where it pivots,
what stays fixed and how the shot ends. For editable scenes, translate those decisions to hinges and camera
keys in [motion](motion.md) section 11. A clip used inside a fixed-step capture must follow the scene clock.
Decode the required frames ahead of time or composite after capture. Free-running playback will drift.

> Track the bicycle for four seconds. The front flap lifts on its bottom crease. Two balconies unfold from the
> flap in sequence as the wheel reaches the slot. Keep the stamp fixed to the paper. End close on its engraving.

**3D for a shape study, a supplied asset or a model deliverable.** Use a text brief or compatible views of one
object. Inspect it from the actual camera path, especially the back and the narrowest angle. For a folding build,
take the front and side silhouettes, identify rigid panels and put pivots on their shared edges. A post office
tower might become a prism, a hinged roof and two hands pinned to a printed dial. A generated mesh needs
this construction step to fold. For a requested mesh, check the file in the target viewer for scale, orientation,
missing textures, back faces and pivots. Test the packaged copy with its dependencies. See [structures](structures.md).

> One freestanding clock tower with a square plan, separate pitched roof and four flat printed faces.
> Keep the base flat and the dial legible from above. Leave out the street and background.

**Audio for an effect or a score.** Choose a sound tied to a visible event. Listen for stray voices, clicks,
or duplicate sound from a clip. Align the first contact or note to the action. For an external stem in a 3D
capture, see [sound](sound.md) section 9 for `--audio`, `--music-wav` and `--paper-wav`.

## 4. Inspect and hand off

- Review at delivery size. Check stills for sculpted surfaces, video for changing identities, sliding folds and
  unwanted cuts, and models for silhouettes that disappear on the turn. Review clips with
  `python scripts/review_video.py shot.mp4 --out proofs/shot` and watch at speed ([formats](formats.md) section 7).
- Keep studies out of the shipped build. Use durable project files for assets approved for inclusion. Keep a
  short record of source, role, settings and the chosen take. Exclude secrets and private links.
- Deliver the requested form. A motion study can guide an editable world. If the user asked for the clip itself,
  supply that clip. State which parts were generated, supplied or built in code and which checks ran. If a
  required generator is unavailable, explain the gap and continue any independent work.
