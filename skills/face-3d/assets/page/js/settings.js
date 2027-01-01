// Every plain control of the page (all but the face sliders, which come with the data). d = start value, k = factor for the number shown.
const P = (id, t, min, max, d, more = {}) => ({ id, t, min, max, d, step: .01, ...more }), pct = { k: 100, u: '%' },
  deg = { u: '°', step: 1 };

export const HEAD = [P('turn', 'Turn', -60, 60, 0, deg), P('nod', 'Nod', -32, 34, 0, deg), P('tilt', 'Tilt', -32, 32, 0, deg)];
export const GAZE = [P('lookX', 'Look sideways', -32, 32, 0, deg), P('lookY', 'Look up, down', -22, 22, 0, deg),
  P('pupil', 'Pupils', .5, 1.9, 1, pct), P('blink', 'Close the eyes', 0, 1, 0, pct)];
export const LIFE = [P('idle', 'Movement', 0, 2, 1, pct), P('often', 'Blinks', 0, 2, 1, pct)];
export const DIRECTION = [P('around', 'Around', -180, 180, 0, deg), P('height', 'Height', -70, 70, 0, deg)];
export const POWER = [P('key', 'Main light', 0, 2, 1, pct), P('fill', 'From the front', 0, 3, 1, pct), P('back', 'From behind', 0, 3, 1,
  pct), P('room', 'Room', 0, 2, 1, pct)];
export const TONE = [P('warm', 'Cool, warm', -1, 1, 0, pct), P('soft', 'Hard, soft', -1, 1, 0, pct)];
export const PHOTO = [P('expo', 'Exposure', -2, 2, 0, { u: ' EV', step: .1 }), P('contrast', 'Contrast', -1, 1, 0, pct),
  P('colour', 'Colour', -1, 1, 0, pct), P('grain', 'Film grain', 0, 3, 1, pct)];
export const BACKDROP = [P('bgLight', 'Brightness', 0, 2.5, 1, pct), P('bgHue', 'Hue', 0, 360, 193, { u: '°', step: 1, hue: true }),
  P('bgSat', 'Colour', 0, 2, 1, pct)];
export const SKIN = [P('gloss', 'Shine', 0, 1, .5, pct), P('red', 'Redness', -1, 1, 0, pct), P('tan', 'Tan', -1, 1, 0, pct),
  P('even', 'Evenness', 0, 1, .3, pct),
  P('pores', 'Pores', 0, 2, 1, pct), P('lines', 'Fine lines', -1, 1, 0, pct), P('lips', 'Lip colour', -1, 1, 0, pct)];
export const HAIR = [P('hairCut', 'Length', .15, 1, 1, pct), P('grey', 'Dark, grey', -1, 1, 0, pct), P('hairGloss', 'Shine', 0, 3, 1, pct),
  P('hairWide', 'Fullness', .5, 1.8, 1, pct)];
export const BEARD = [P('beard', 'Length', 0, 10, 0, { u: ' mm', step: .1 }), P('beardDark', 'Darkness', 0, 1, .5, pct),
  P('beardGrey', 'Grey hairs', 0, 1, 0, pct)];
export const EYE = [P('white', 'White of the eye', .5, 1.5, 1, pct), P('iris', 'Iris brightness', .4, 2.5, 1, pct),
  P('glint', 'Reflections', 0, 2, 1, pct)];
export const GLASSES = [P('lens', 'Tint of the lenses', 0, 1, 0, pct), P('glassY', 'Down the nose', 0, 1, 0, pct)];
export const STRENGTH = P('strength', 'Amount', 0, 1.2, 1, pct);

export const GROUPS = { head: HEAD, gaze: GAZE, life: LIFE, light: [...DIRECTION, ...POWER, ...TONE, ...PHOTO, ...BACKDROP],
  look: [...SKIN, ...HAIR, ...BEARD, ...EYE, ...GLASSES] };
export const PLAIN = Object.fromEntries(Object.entries(GROUPS).flatMap(([g, l]) => l.map(p => [p.id, { ...p, g }])));
