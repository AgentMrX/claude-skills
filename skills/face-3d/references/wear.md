# Shirt and glasses: the step `wear`

    face3d.py wear --project DIR                  a plain shirt, and glasses if the person wears some
    face3d.py wear --project DIR --no-glasses     only the shirt

Run it after `moods` (the glasses are checked in every mood) and after `hair` (long hair is laid over the shirt). It takes 10 to 60 seconds.
It writes `work/wear.npz` (meshes), `work/wear.json` (colours, and how the glasses rise in every mood) and `work/sheets/wear.jpg`.

## Why there is always a shirt

The head mesh ends below the neck. A cut neck floating in the air looks like a museum piece, so the bust is closed with a plain crew-neck
shirt. Its width comes from frames that show both shoulders, its colour from the shirt in the frames of one clip (the slow one round the head), measured against the cheek. There is
**no print, no logo, no pattern**: those belong to other people. Do not add any, even if the person's own shirt has one.
The page can switch the shirt off.

## The glasses

The step builds glasses only when `answers.glasses` is true. It never copies a brand. If one clip shows the person **with** the glasses on
(`"glasses": true` at the clip in `project.json`, or its role is `glasses`), size and shape of the rims are measured there. Else a usual pair is made and
a GUESS is printed: tell the person, and offer to measure (below).

How they are put on: the front slides from in front of the face backwards until it touches the nose, at the height where it comes closest. The
arms run straight from the hinge to the upper end of the ear, just outside the temple, and bend down behind it. In a smile the cheeks rise; for
every mood the smallest lift is computed that keeps the rims out of the cheeks, and the page moves the glasses by it.

**The videos for the head itself must be without glasses.** They hide the lids and bend the light. If all clips have glasses on, say
that the eye region will be a guess.

## Look at `wear.jpg`

Top row: head, hair and shirt from the front, half, side and back. Bottom row, only with glasses: the same close up. The eyes are
still empty here; the page and Blender put them in.

| look for | good | cure |
|---|---|---|
| pupils in the rims | in the upper half of the lens, near its middle | `glasses_move`: [x, up, forward] in cm |
| bridge | lies on the nose, no gap to be seen from the side | `glasses_move`, or `glasses.bridge` |
| lens and lashes | a few millimetres of air between them, nothing touches | `glasses_move` [0, 0, .2] |
| arms | pass the temple outside the skin and rest on the ear | wider `glasses.lens` or `bridge` if the head is wider than the front |
| rims in the cheeks | the printed "deepest place" is 0, "in moods" under .02 cm | run `moods` first; else `glasses_move` up or forward |
| shoulders | about twice and a half the width of the head | nothing to set: it is held between .85 and 1.25 of the usual width |
| collar | touches the neck all round, lower in front | `collar`: + = lower, in cm |
| colour | like the shirt in the clips, a little duller; bare shoulders give a grey shirt | `cloth`: [r, g, b] in linear light, 0 to 1 |
| long hair | lies on the shirt, no lock ends inside it | run `hair`, then `wear` again; `collar` + if it piles up at the neck |

## The keys (`tune.wear` in `project.json`)

    "wear": {
      "bust": true,                          false = no shirt
      "collar": 0,                           cm, + = lower
      "cloth": [0.16, 0.16, 0.17],           colour of the shirt, linear
      "glasses": {"lens": 5.1, "height": 4.0, "bridge": 1.8, "corner": 2.7, "rim": 0.3, "depth": 0.38, "arm": 0.46},
      "glasses_move": [0, 0, 0],             x to the person's left, up, forward, cm
      "glasses_colour": [0.012, 0.012, 0.014]
    }

`lens` = width of one glass, `height` = its height, `bridge` = the gap between the glasses, `corner` = its shape (2 = round, 2.7 = soft, 4 and
more = a rectangle with round corners), `rim` = thickness of the rim, `depth` = from front to back, `arm` = height of the arm. A thin metal
frame: `rim` .12, `depth` .15, `arm` .15, `glasses_colour` [.45, .42, .36].

**Measuring the real pair.** Inside of the arm of most glasses three numbers are printed, like `50 [] 19 145`: width of a lens and bridge in
millimetres. Ask for them; they give `lens` 5.0 and `bridge` 1.9 at once. The height can be measured with a ruler. The colour can be read off
a photo.

## Honest limits

- Rims of one thickness and one colour; no rimless pairs, no cat-eye corners, no two-coloured frames, no tinted glass.
- Glasses do not bend what is behind them (strong prescriptions make the eyes look smaller in reality).
- Hats, scarves, earrings and headphones are not built. Say so when the person asks.
- Do not add a brand's name or a copy of a known model.

## When it stops or warns

| message | meaning |
|---|---|
| "no moods yet" | the glasses would cut into the cheeks in a smile: run `moods`, then `wear` again |
| "the glasses cut … cm into the skin" | see `glasses_move`; a low front needs + up, thick cheeks + forward |
| GUESS shoulders / colour / size | no frame shows it. Fine for a first look; tell the person |
| "work/hair.npz is made for another head" | the head changed: run `hair` again, then `wear` |
