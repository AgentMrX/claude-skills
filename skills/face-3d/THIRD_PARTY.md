# What this skill uses from others

The licence of this skill (MIT, see `LICENSE`) covers its own code and texts. These parts belong to other people.

## In this repository

| Part | Where | Licence |
|---|---|---|
| three.js r187, with OrbitControls | `assets/page/vendor/` | MIT, © three.js authors, text in `assets/page/vendor/LICENSE-three.txt` |
| Numbers of the points along lips, lids, brows and outline of the MediaPipe face mesh | `assets/mp_lists.json` | Apache 2.0, Google |

## Fetched by `setup`, only after a yes, never part of this repository

| Part | From | Licence | Used for |
|---|---|---|---|
| ICT-FaceKit, light version of the ICT face model | github.com/USC-ICT/ICT-FaceKit | MIT, © 2020 USC Institute for Creative Technologies | generic head, 100 identity and 53 expression shapes |
| Face Landmarker model | storage.googleapis.com/mediapipe-models | Apache 2.0, Google | 478 face points, 52 expression scores |
| Selfie multiclass segmenter model | storage.googleapis.com/mediapipe-models | Apache 2.0, Google | tells hair, skin and clothes apart |
| MediaPipe | pypi.org | Apache 2.0 | runs the two models |
| OpenCV (comes with MediaPipe) | pypi.org | Apache 2.0 | pictures, features, first camera poses |
| NumPy, SciPy | pypi.org | BSD 3-Clause | all the arithmetic |
| Pillow | pypi.org | MIT-CMU | pictures |
| pillow-heif | pypi.org | BSD 3-Clause; the ready-made packages contain libheif and codec libraries under their own licences (LGPL, GPL) | reads phone photos (.heic) |
| Numba, only without a C compiler | pypi.org | BSD 2-Clause | replaces the small C rasteriser |

A finished page (`page/`, `head.html`) contains three.js and a head that was bent from the ICT face model. When you publish such a page, keep the two
licence lines that it shows under View, "About this head", and the licence texts: `page/LICENSES.txt`, in `head.html` as a comment at the top. The
Blender file holds the same texts under "Licences" in the text editor.

## Programs that must already be on the computer, called and not included

FFmpeg (LGPL or GPL, depending on the build), Google Chrome, Chromium or Edge (checks of the page), Blender (GPL, only for the .blend file, optional),
a C compiler, on macOS the Swift compiler with Apple's Vision, RealityKit Object Capture and Model I/O.

## Papers behind the method

- Li, Bladin, Zhao et al.: Learning Formation of Physically-Based Face Attributes. CVPR 2020. The ICT face model.
- Lowe: Distinctive Image Features from Scale-Invariant Keypoints. IJCV 2004; Arandjelović, Zisserman: Three things everyone should know to improve
  object retrieval. CVPR 2012 (RootSIFT). The skin features.
- Terzakis, Lourakis: A Consistently Fast and Globally Optimal Solution to the Perspective-n-Point Problem. ECCV 2020. First camera poses.
- Triggs, McLauchlan, Hartley, Fitzgibbon: Bundle Adjustment, A Modern Synthesis. 1999. Fine camera poses.
- Taubin: A Signal Processing Approach to Fair Surface Design. SIGGRAPH 1995. Smoothing without shrinking.
