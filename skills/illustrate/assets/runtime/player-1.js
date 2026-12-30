/* ================= the look (product, not per subject) ================= */
const LOOK = {
  // one palette for all metal: violet-black, violet, violet-grey, cool light, white
  palette:['#16121e', '#3e3854', '#8984a2', '#cecedb', '#fcfcfe'],
  ink:{line:'#16121e', quiet:'#d5d7da', fade:0.1, fadePin:0.72, edge:0.18,
       screen:{col:'#1c1826', ink:0.74, shadow:0.3, radius:7, crease:0.5, silR:0.3, silIn:0.13, silOut:0.0,
            cutEdge:1, lit:2, rest:0.5, restWhite:0.68},
       blade:{col:'#16121e', w:0, a:0, edge:0.2, bend:0.25, le:0.9}},
  cut:{color:'#e2c9a4', center:-20, share:0.34, glass:0.8, alike:0.06, step:0.78},      // alike, step: colours that near count as one, and how much light a deeper cut keeps
  tone:{lift:0.10, gamma:0.8, inner:0.7},
  flame:{o:'#e2702a', i:'#ffd08a'},
  flow:{across:2, per:4, len:1.3, rest:0.05, on:0.72, open:0.6, base:0.28,
        col:{cold:'#3f7fc6', hot:'#d8742c', gas:'#3f7fc6', liquid:'#2b8fa3', electric:'#d9a514', oil:'#8a5a1c', petrol:'#c9a52a', smoke:'#5f5a66', powder:'#7a4a24', steam:'#8794ab', 'blood-red':'#c62f2a', 'blood-blue':'#3f63b5', light:'#dd9f08'}, w:{cold:1.1, light:1.3, petrol:1.3}},
  turn:{w:1.5, hl:7, hw:7, push:[1.8, 9, 9], col:'#b3261e'},
  // (screen: cutEdge, how much of a whole pen line a cut face gets against the paper; in a step, lit: how far the outline of its own parts reaches, rest: how much ink the lines of the others keep, restWhite: where they turn white)
  // one colour for one system: the tints of the painted metals below (paint-blue and so on), no louder than one painted part
  // on any page; and the plain metal of everything that is in no system
  system:{blue:'#a6c4f4', red:'#ff9e8c', yellow:'#ffe48a', green:'#b8dcae', plain:'#ececf4'},
  ghost:0.5,
  lens:{cx:1140, cy:312, r:100, half:[-100, 80]},
  view:{az:-25, el:15, azMin:-12, azMax:22, elMin:-5, elMax:5, free:[-25, 70], fov:16, ox:-62, oy:70, fit:[0.011, 0.012, 0.06, 0.004, 20]},
  // an upright subject stands on its base: a little more from the side, a narrower hero in the middle of the stage
  viewUp:{az:-28, el:14, azMin:-14, azMax:18, elMin:-4, elMax:6, free:[-25, 70], fov:16, ox:-20, oy:70, fit:[0.011, 0.012, 0.06, 0.004, 20]}
};
const UP = DATA.orientation === 'upright';
if (UP) LOOK.view = LOOK.viewUp;
// a machine with a face is shown from there (scripts/outline.py, FACES): the base view and how far it turns
if (DATA.view && DATA.view.base) LOOK.view = (([az, el, azMin, azMax, elMin, elMax]) => Object.assign({}, LOOK.view, {az, el, azMin, azMax, elMin, elMax}))(DATA.view.base);
/* the material roles a subject may use. Shading: c tint over the palette; val/off scale and lift the value; env
   share of airbrushed chrome; gloss soft .. crisp bands; spec crisp highlight; ao [radius where the depth shadow
   starts to lift, radius where it is gone, darkest, inner-face darkening], radii for a machine of radius AO_REF
   and scaled to the subject; warm: glows near the flame; le: bright leading edge on blades */
const AO_REF = 12.1;
// "outsideStep": "white": in a step, what the step is not about stands in white paper and ink, and only its own parts keep
// their colour. A page without it gets the very same shader text as before
const WHITE = DATA.outsideStep === 'white', ifWhite = glsl => WHITE ? glsl : '';
const ROLES = {
  'paint':{c:'#f2f2f8', val:1.0, off:0.04, env:0.85, gloss:0.62, spec:0.5, ao:[0,0,1,0.55]},
  'paint-cowl':{c:'#f0f0f7', val:1.0, off:0.03, env:0.85, gloss:0.62, spec:0.5, ao:[0,0,1,0.55]},
  'paint-inner':{c:'#b9c6ec', val:0.78, off:0.0, env:0.55, gloss:0.4, spec:0.25, ao:[0,0,1,0.25]},
  'acoustic-panel':{c:'#e8b27a', val:0.95, off:0.05, env:0.25, gloss:0.2, spec:0.1, ao:[0,0,1,0.2]},
  'casing':{c:'#ecebf5', val:0.95, off:0.0, env:0.8, gloss:0.55, spec:0.45, ao:[3.2,5.2,0.35,0.85]},
  'frame':{c:'#e8e7f2', val:0.85, off:0.0, env:0.7, gloss:0.5, spec:0.4, ao:[2.4,5.5,0.18,0.6]},
  'liner':{c:'#f2dcc4', val:0.9, off:0.0, env:0.65, gloss:0.45, spec:0.35, warm:0.8, ao:[3,4.5,0.45,0.45]},
  'drum-light':{c:'#eeeef6', val:0.95, off:0.0, env:0.9, gloss:0.75, spec:0.7, ao:[2.4,5.5,0.15,0.6]},
  'drum-dark':{c:'#e6e6f2', val:0.9, off:0.0, env:0.9, gloss:0.75, spec:0.7, ao:[2.4,5.5,0.15,0.6]},
  'disc-warm':{c:'#f2e6dc', val:0.9, off:0.0, env:0.85, gloss:0.7, spec:0.6, warm:0.5, ao:[2.4,5.5,0.15,0.6]},
  'disc-hot':{c:'#f0d9c6', val:0.85, off:0.0, env:0.85, gloss:0.7, spec:0.6, warm:0.9, ao:[2.4,5.5,0.15,0.6]},
  'plug':{c:'#ece4dc', val:1.0, off:0.0, env:0.95, gloss:0.85, spec:0.9, warm:0.4},
  'polished':{c:'#eeeef6', val:1.0, off:0.0, env:1.0, gloss:0.92, spec:1.0},
  'marking':{c:'#ffffff', val:0.4, off:0.62, env:0.3, gloss:0.5, spec:0.2},
  'fan-blade':{c:'#eeeef8', val:1.0, off:0.0, env:0.9, gloss:0.72, spec:0.7, ao:[3.3,7,0.35,0], bend:0, le:0.95},
  'blade-light':{c:'#f2f2f8', val:1.0, off:0.17, env:0.6, gloss:0.65, spec:0.6, ao:[0,0,1,0], le:0.9},
  'blade-dark':{c:'#eceaf4', val:1.0, off:0.15, env:0.6, gloss:0.65, spec:0.6, ao:[0,0,1,0], le:0.9},
  'blade-hot':{c:'#f4dcc4', val:1.0, off:0.14, env:0.6, gloss:0.6, spec:0.5, warm:1, ao:[0,0,1,0], le:0.9},
  'blade-warm':{c:'#f2e4d6', val:1.0, off:0.15, env:0.6, gloss:0.6, spec:0.5, warm:0.55, ao:[0,0,1,0], le:0.9},
  'vane':{c:'#e4e4f0', val:0.9, off:0.1, env:0.6, gloss:0.6, spec:0.5, ao:[0,0,1,0], le:0.7},
  'vane-hot':{c:'#eed8c4', val:0.9, off:0.1, env:0.6, gloss:0.6, spec:0.5, warm:0.8, ao:[0,0,1,0], le:0.7},
  'vane-light':{c:'#e8e8f4', val:0.9, off:0.1, env:0.6, gloss:0.6, spec:0.5, ao:[0,0,1,0], le:0.8},
  'shaft-light':{c:'#f2f2f8', val:1.0, off:0.0, env:1.0, gloss:0.9, spec:1.0, ao:[0,1.6,0.6,0]},
  'shaft-light-stripe':{c:'#e2e2ee', val:0.8, off:0.0, env:1.0, gloss:0.9, spec:1.0, ao:[0,1.6,0.6,0]},
  'shaft-dark':{c:'#ececf6', val:0.9, off:0.0, env:1.0, gloss:0.9, spec:1.0, ao:[0,1.6,0.6,0]},
  'shaft-dark-stripe':{c:'#dadae8', val:0.72, off:0.0, env:1.0, gloss:0.9, spec:1.0, ao:[0,1.6,0.6,0]},
  'fitting-metal':{c:'#e8e2dc', val:0.8, off:0.0, env:0.8, gloss:0.7, spec:0.6},
  'pipe':{c:'#f0eef6', val:1.0, off:0.0, env:0.95, gloss:0.8, spec:0.8},
  'pipe-dark':{c:'#d8d6e6', val:0.9, off:0.06, env:0.9, gloss:0.75, spec:0.7},
  'pipe-warm':{c:'#ecc9a0', val:0.9, off:0.0, env:0.8, gloss:0.7, spec:0.6},
  'housing':{c:'#e6e6f0', val:0.85, off:0.0, env:0.55, gloss:0.35, spec:0.3},
  'bolt':{c:'#e4e4ee', val:0.9, off:0.0, env:0.8, gloss:0.6, spec:0.6},
  'bracket':{c:'#e6e6f0', val:0.9, off:0.0, env:0.7, gloss:0.5, spec:0.5},
  'clamp-red':{c:'#ee5a48', val:0.85, off:0.08, env:0.6, gloss:0.6, spec:0.5},
  'fitting-brass':{c:'#f4d24a', val:0.9, off:0.1, env:0.6, gloss:0.6, spec:0.5},
  'copper':{c:'#f0b48a', val:0.9, off:0.02, env:0.75, gloss:0.7, spec:0.6},
  'rubber':{c:'#9a98a6', val:0.42, off:0.0, env:0.15, gloss:0.2, spec:0.08},
  'glass':{c:'#d9eefa', val:1.0, off:0.08, env:1.0, gloss:0.95, spec:1.0, glass:true, body:0.1},
  'plastic-clear':{c:'#e6f1fa', val:1.0, off:0.08, env:0.8, gloss:0.8, spec:0.8, glass:true, body:0.14},
  'plastic-dark':{c:'#a8a6b4', val:0.55, off:0.0, env:0.3, gloss:0.45, spec:0.25},
  // moulded plastic: soft broad highlights, little chrome; a touch of colour in the shadow
  'plastic-red':{c:'#ff8f7e', val:1.0, off:0.12, env:0.28, gloss:0.55, spec:0.42},
  'plastic-blue':{c:'#93b8f2', val:1.0, off:0.1, env:0.28, gloss:0.55, spec:0.42},
  'plastic-white':{c:'#f7f7fa', val:1.0, off:0.08, env:0.3, gloss:0.55, spec:0.4},
  'plastic-grey':{c:'#c4c8d2', val:0.95, off:0.06, env:0.28, gloss:0.5, spec:0.36},
  'plastic-black':{c:'#8e8c9a', val:0.5, off:0.0, env:0.3, gloss:0.5, spec:0.3},
  'plastic-yellow':{c:'#ffd96a', val:1.0, off:0.12, env:0.28, gloss:0.55, spec:0.42},
  'plastic-green':{c:'#a7d995', val:1.0, off:0.1, env:0.28, gloss:0.55, spec:0.42},
  // a painted white cabinet: it stays white where it turns from the light, and mirrors nothing
  'enamel':{c:'#fffcf4', val:0.52, off:0.44, env:0.1, gloss:0.7, spec:0.35},
  // black and grey things without a tint, leather, chromed metal, a printed circuit board
  'black':{c:'#8f8a80', val:0.46, off:0.0, env:0.16, gloss:0.45, spec:0.3},
  'graphite':{c:'#b5b1a8', val:0.62, off:0.02, env:0.2, gloss:0.45, spec:0.3},
  'leather':{c:'#857c72', val:0.44, off:0.02, env:0.04, gloss:0.18, spec:0.08, tex:[0.7, 0.7]},
  'steel':{c:'#dddbd0', val:0.42, off:0.42, env:0.25, gloss:0.65, spec:0.6},      // plain bright steel, grey and not blue, on flat faces too
  'chrome':{c:'#f2f3f5', val:0.95, off:0.04, env:0.55, gloss:0.95, spec:1.0},
  'circuit-board':{c:'#6fae7a', val:0.8, off:0.06, env:0.2, gloss:0.5, spec:0.3},
  // metals and other materials of everyday things
  'metal-brushed':{c:'#dfe3ea', val:0.95, off:0.02, env:0.8, gloss:0.5, spec:0.55, tex:[1, 0]},
  'brass':{c:'#f0cf72', val:0.95, off:0.06, env:0.85, gloss:0.75, spec:0.7},
  'ceramic':{c:'#fbf8f2', val:1.0, off:0.1, env:0.35, gloss:0.8, spec:0.6},
  'wood':{c:'#d39a62', val:0.92, off:0.06, env:0.12, gloss:0.25, spec:0.12, tex:[0, 1]},
  'paint-red':{c:'#ff9e8c', val:1.0, off:0.12, env:0.55, gloss:0.6, spec:0.45},
  'paint-blue':{c:'#a6c4f4', val:1.0, off:0.1, env:0.55, gloss:0.6, spec:0.45},
  'paint-yellow':{c:'#ffe48a', val:1.0, off:0.12, env:0.55, gloss:0.6, spec:0.45},
  'paint-white':{c:'#f6f6fa', val:1.0, off:0.05, env:0.7, gloss:0.6, spec:0.45},
  'paint-green':{c:'#b8dcae', val:0.95, off:0.04, env:0.6, gloss:0.6, spec:0.45},
  'plastic-light':{c:'#eceaf2', val:0.95, off:0.06, env:0.45, gloss:0.5, spec:0.35},
  // a heating element: it glows red hot as a whole while motion.glow's quantity is up
  'hot-wire':{c:'#e2d6d0', val:0.9, off:0.02, env:0.7, gloss:0.6, spec:0.5, emit:1},
  // the painted steel of a ship: deep blue-grey, with the bands of light a round hull shows; and the paint of its rooms
  'hull-dark':{c:'#8fa0b8', val:0.74, off:0.02, env:0.86, gloss:0.66, spec:0.6},
  'hull-plate':{c:'#8496b2', val:0.92, off:0.03, env:0.2, gloss:0.5, spec:0.4},
  'hull-light':{c:'#dfe5ec', val:0.96, off:0.05, env:0.62, gloss:0.5, spec:0.4},
  'room-ochre':{c:'#e9c283', val:0.95, off:0.14, env:0.22, gloss:0.3, spec:0.15},
  'room-green':{c:'#a9c8ae', val:0.95, off:0.12, env:0.22, gloss:0.3, spec:0.15},
  'room-blue':{c:'#9db9dc', val:0.95, off:0.12, env:0.24, gloss:0.3, spec:0.15},
  'forged':{c:'#c4957a', val:0.86, off:0.16, env:0.5, gloss:0.5, spec:0.4},
  'bread':{c:'#fbeac4', val:0.2, off:0.8, env:0.05, gloss:0.15, spec:0.04},      // it stays pale where it turns from the light
  'toast':{c:'#d6a062', val:0.95, off:0.17, env:0.1, gloss:0.15, spec:0.05},
  // a dark drink, and what it is made from: as dark on a cut face as on the outside
  'coffee':{c:'#7a4e36', val:0.66, off:0.1, env:0.2, gloss:0.85, spec:0.55, cap:'#5b3827'},
  'coffee-grounds':{c:'#85593f', val:0.72, off:0.08, env:0.03, gloss:0.15, spec:0.04, cap:'#6b4430'},
  'oil':{c:'#d08f45', val:0.92, off:0.12, env:0.5, gloss:0.7, spec:0.5},
  'mica':{c:'#f2e8cf', val:0.98, off:0.08, env:0.35, gloss:0.4, spec:0.25},
  'wire':{c:'#f0b48a', val:0.85, off:0.0, env:0.8, gloss:0.7, spec:0.6},
  // tissue, in the colours anatomy books agree on: arteries red, veins blue, nerve yellow, bone ivory, muscle red-brown,
  // cartilage a pale blue-white. No chrome in it: soft, a little moist. cap: the colour of its own cut face
  'muscle':{c:'#cf6250', val:0.96, off:0.16, env:0.06, gloss:0.4, spec:0.22, tex:[1.1, 0], cap:'#d98672'},
  'tendon':{c:'#f2e8d6', val:0.98, off:0.12, env:0.1, gloss:0.45, spec:0.25, tex:[0.8, 0], cap:'#f3ead9'},
  'bone':{c:'#f1e3bf', val:0.98, off:0.13, env:0.06, gloss:0.3, spec:0.14, cap:'#ecd6a6'},
  'cartilage':{c:'#cfe2ee', val:1.0, off:0.14, env:0.12, gloss:0.6, spec:0.35, cap:'#dcebf4'},
  'fat':{c:'#f8dd8c', val:0.98, off:0.15, env:0.05, gloss:0.4, spec:0.2, cap:'#f7e2a0'},
  'skin':{c:'#efc0a2', val:0.98, off:0.15, env:0.05, gloss:0.3, spec:0.12, cap:'#f3cdb4'},
  'membrane':{c:'#f2a996', val:0.98, off:0.16, env:0.08, gloss:0.55, spec:0.3, cap:'#e98f7c'},
  'tissue':{c:'#f0b3a8', val:0.98, off:0.15, env:0.06, gloss:0.45, spec:0.22, cap:'#f4c6bd'},
  'tissue-dark':{c:'#a4524a', val:0.95, off:0.14, env:0.06, gloss:0.45, spec:0.2, cap:'#8f3f39'},
  'tissue-white':{c:'#f7f4ee', val:1.0, off:0.12, env:0.1, gloss:0.5, spec:0.28, cap:'#efe9dc'},
  'pulp':{c:'#e5806f', val:0.97, off:0.16, env:0.06, gloss:0.45, spec:0.22, cap:'#ee8f7d'},      // the soft middle of a tooth
  'gland':{c:'#c98468', val:0.96, off:0.15, env:0.05, gloss:0.4, spec:0.2, cap:'#dca58c'},
  'nerve':{c:'#f7da62', val:0.98, off:0.15, env:0.05, gloss:0.45, spec:0.22, cap:'#f3d774'},
  'artery':{c:'#e44a3c', val:0.98, off:0.15, env:0.08, gloss:0.55, spec:0.3, cap:'#ea8074'},
  'vein':{c:'#6489d2', val:0.98, off:0.14, env:0.08, gloss:0.55, spec:0.3, cap:'#93aee2'},
  // the inside of a space that holds blood: spent on its way to the lungs, fresh on its way out
  'lining-blue':{c:'#ccd4ee', val:0.8, off:0.3, env:0.06, gloss:0.5, spec:0.25, cap:'#aab6e0'},
  'lining-red':{c:'#ffb39c', val:0.78, off:0.32, env:0.06, gloss:0.5, spec:0.25, cap:'#f0a592'},
  'cords':{c:'#e2917d', val:0.88, off:0.27, env:0.05, gloss:0.45, spec:0.22, cap:'#d98672'},      // cords and pillars of muscle inside a hollow
  'leaflet':{c:'#fff4e0', val:0.6, off:0.5, env:0.05, gloss:0.45, spec:0.2, cap:'#fbf1dc'},      // the thin leaf of a valve
  'clear-tissue':{c:'#d3e8f6', val:1.0, off:0.08, env:0.8, gloss:0.9, spec:0.9, glass:true, body:0.26, cap:'#c4deee'},
  'jelly':{c:'#e2f1f8', val:1.0, off:0.08, env:0.6, gloss:0.8, spec:0.6, glass:true, body:0.07, cap:'#cfe7f3'},
  // the ground, and water that stands in a vessel which is not round (a plate or a box of it)
  'iris':{c:'#7fb2e0', val:0.98, off:0.14, env:0.1, gloss:0.5, spec:0.3, tex:[1.4, 0], cap:'#5b8fc4'},
  'rock':{c:'#b3a79c', val:0.92, off:0.1, env:0.05, gloss:0.2, spec:0.06, cap:'#cdbfae'},
  'rock-dark':{c:'#857d7c', val:0.9, off:0.08, env:0.05, gloss:0.2, spec:0.06, cap:'#a39a94'},
  'soil':{c:'#a37b58', val:0.92, off:0.1, env:0.03, gloss:0.15, spec:0.04, cap:'#bf976f'},
  'lava':{c:'#ff8a34', val:0.7, off:0.42, env:0.05, gloss:0.5, spec:0.3, cap:'#ff9d3f'},
  'water':{c:'#9fd2f5', val:1.0, off:0.08, env:0.6, gloss:0.9, spec:0.8, glass:true, body:0.42, cap:'#8cc6ee'},
  'petrol':{c:'#f7e08c', val:1.0, off:0.08, env:0.6, gloss:0.9, spec:0.8, glass:true, body:0.5, cap:'#f0d777'}
};

/* ================= the subject's frame: its axis, size and view ================= */
// every point of the subject is [r, s, phi]: r from the main axis, s along it, phi round it in degrees
// (0 points at the reader, -90 up). Walls are named radius tables [[s, r], ...] that shapes and flows follow.
const WALLS = DATA.walls || {};
const wallAt = (name, s) => interp(WALLS[name], s);
function radius(spec, s){
  if (typeof spec === 'number') return spec;
  if (spec.wall) return wallAt(spec.wall, s) + (spec.add || 0);
  if (spec.between){ const a = wallAt(spec.between[0], s), b = wallAt(spec.between[1], s); return a + (b - a)*(spec.f ?? 0.5) + (spec.add || 0); }
  return 0;
}
const pointOf = p => [radius(p[0], p[1]), p[1], p[2] ?? 0];
// the subject's extent, from its turned shapes and its open blades: it sizes the default view and the depth shading
const EXTENT = DATA.extent ? {s0:DATA.extent[0], s1:DATA.extent[1], R:DATA.extent[2]} : (function(){
  let s0 = Infinity, s1 = -Infinity, R = 0;
  DATA.parts.forEach(pt => (pt.shapes || []).forEach(sh => {
    if (sh.type === 'blades' && sh.open) [].concat(sh.at).forEach(s => { R = Math.max(R, radius(sh.tip, s)); });
    if (sh.type !== 'revolve' && sh.type !== 'lathe') return;
    [sh.profile].concat(sh.holes || []).forEach(loop => (loop || []).forEach(p => { s0 = Math.min(s0, p[1]); s1 = Math.max(s1, p[1]); R = Math.max(R, p[0]); }));
  }));
  if (!isFinite(s0)) { s0 = 0; s1 = 10; R = 3; }
  return {s0, s1, R};
})();
const S_MID = DATA.view && DATA.view.center !== undefined ? DATA.view.center : (EXTENT.s0 + EXTENT.s1)/2;
const AO_K = EXTENT.R/AO_REF;
const AZ0 = LOOK.view.az*D2R, EL0 = LOOK.view.el*D2R;
const AZ_MIN = AZ0 + LOOK.view.azMin*D2R, AZ_MAX = AZ0 + LOOK.view.azMax*D2R, EL_MIN = EL0 + LOOK.view.elMin*D2R, EL_MAX = EL0 + LOOK.view.elMax*D2R;
const VIEW_D = DATA.view && DATA.view.distance !== undefined ? DATA.view.distance : 4.023*Math.max(EXTENT.s1 - EXTENT.s0, 3.4*EXTENT.R);

const SCREEN = true;
const LAYER = {};   // cut ranges in radians, per layer; steps may widen them
const CUT_LAYERS = Object.assign({none:[-20, -20]}, (DATA.cut && DATA.cut.layers) || {});
Object.keys(CUT_LAYERS).forEach(k => { LAYER[k] = CUT_LAYERS[k].map(a => a*D2R); });
const CUT_C = LOOK.cut.center*D2R;
const LAYER_BASE = {}; Object.keys(LAYER).forEach(k => { LAYER_BASE[k] = LAYER[k].slice(); });
const STEPS = DATA.steps;
const NSTEP = STEPS.length;
const COL = {paper:'#ffffff', ink:LOOK.ink.line, inkQ:LOOK.ink.quiet, cut:LOOK.cut.color};

/* ---------------- renderer, camera ---------------- */
// a surface that lies in the very plane of a cut would come and go point by point as the drawing turns: what lies there stays, by a hair
T.ShaderChunk.clipping_planes_fragment = T.ShaderChunk.clipping_planes_fragment.replace(/> plane\.w \)/g, '> plane.w + ' + (3e-4*EXTENT.R).toFixed(7) + ' )');
const canvas = $('gl');
// the window, and the scale at which the whole page fits it (not innerWidth: some phones shrink that while the reader enlarges the page)
const winW = () => document.documentElement.clientWidth, winH = () => document.documentElement.clientHeight;
const winFit = () => Math.max(0.1, Math.min(winW()/W, winH()/H));
// supersampled (see fit): the browser's downscale smooths the edges, so the costly multisampling is left off
const SUPER = (window.devicePixelRatio || 1)*winFit() < 2.4;
let renderer;
try { renderer = new T.WebGLRenderer({canvas, antialias:!SUPER, alpha:true, premultipliedAlpha:true}); }
catch (e) { fail('This browser could not start WebGL, which the drawing needs. Try another browser or turn on hardware acceleration.'); }
renderer.setClearColor(0x000000, 0);
renderer.outputColorSpace = T.SRGBColorSpace;
// a shader that this computer cannot use leaves its pieces out; said in the page's own markup, where the build looks (scripts/look.py, stops)
renderer.debug.onShaderError = (gl, prog, vs, fs) => { const said = [vs, fs].map(s => gl.getShaderInfoLog(s) || '').join(' ').trim() || gl.getProgramInfoLog(prog) || ''; if (gl.isContextLost()) return; document.documentElement.dataset.shader = said.slice(0, 300); console.error('A shader does not compile:', said); };
renderer.localClippingEnabled = true;   // surface equipment is cut by clip planes
// how the side pictures are drawn: "book" (pen and wash on bare paper, as in the books) unless the subject asks for "scene" (the older
// little lit settings); ?side=scene and ?side=book in the address override it, to compare the two
const SIDE = (/[?&]side=(book|scene)\b/.exec(location.search) || [0, DATA.sidePictures === 'scene' ? 'scene' : 'book'])[1];
document.body.classList.toggle('bookside', SIDE === 'book');
VIG.init(renderer, SIDE);   // the side pictures' shaders are prepared while the machine is put together
const scene = new T.Scene();
const camera = new T.PerspectiveCamera(LOOK.view.fov, W/H, VIEW_D*20/156.7, VIEW_D*1200/156.7);
let CAM_D = VIEW_D; const TARGET = new T.Vector3(0, 0, 0);
// a subject may be moved on the page (view.offset, page px) so that, say, a handle below the axis clears the thumbnails
const VIEW_OFF = (DATA.view && DATA.view.offset) || [0, 0];
let VOFF_X = LOOK.view.ox - VIEW_OFF[0], VOFF_Y = LOOK.view.oy - VIEW_OFF[1];
camera.setViewOffset(W, H, VOFF_X, VOFF_Y, W, H);
// inspect: a bounded zoom into the picture. x and y: the point of the page, not enlarged, that stands at the page's top left corner; tz, tx, ty: where z, x and y are going
const ZOOM_MAX = 2.6, ZOOM_ON = 1.02;
const ZM = {z:1, x:0, y:0, tz:1, tx:0, ty:0, on:false, home:null, dist:0, dist0:0};   // home: the view the page is waiting for, once the reader has turned the enlarged machine; dist: how far off the camera then is
const ZB = UP ? {x0:420, x1:900, y0:110, y1:580} : {x0:330, x1:1000, y0:150, y1:560};
// the piece of the page that the canvas covers, in page px: the page itself or, while the reader inspects, the whole window,
// so that the enlarged drawing ends at the window's edge and nowhere before it
const CLOSE_PX = [3.2e6, 6e6];
const VR = {x:0, y:0, w:W, h:H, all:false, still:true}, RES = {value:new T.Vector2(W, H)};
function applyZoomView(){
  const z = ZM.z;
  if (z === 1 && !VR.all) camera.setViewOffset(W, H, VOFF_X, VOFF_Y, W, H);
  else camera.setViewOffset(W, H, VOFF_X + ZM.x + VR.x/z, VOFF_Y + ZM.y + VR.y/z, VR.w/z, VR.h/z);
}
const engine = new T.Group(); scene.add(engine); if (MECH) MECH.mount(engine);
if (UP) engine.position.y = -S_MID;   // the axis stands up: s is height
else { engine.rotation.z = -Math.PI/2; engine.position.x = -S_MID; }
// an upright subject stands on the page: a soft contact shadow under its base (faint enough that the layout check ignores it)
if (UP && !DATA.hangs && !DATA.floats){
  const cv = document.createElement('canvas'); cv.width = cv.height = 128; const g2 = cv.getContext('2d'), gr = g2.createRadialGradient(64, 64, 0, 64, 64, 64);
  gr.addColorStop(0, 'rgba(36,40,56,0.28)'); gr.addColorStop(0.55, 'rgba(36,40,56,0.12)'); gr.addColorStop(1, 'rgba(36,40,56,0)'); g2.fillStyle = gr; g2.fillRect(0, 0, 128, 128);
  const shd = new T.Mesh(new T.PlaneGeometry(EXTENT.R*3.4, EXTENT.R*3.4), new T.MeshBasicMaterial({map:new T.CanvasTexture(cv), transparent:true, depthWrite:false}));
  shd.rotation.x = -Math.PI/2; shd.position.y = EXTENT.s0 - S_MID - 0.004*EXTENT.R; shd.userData.noInk = true; shd.renderOrder = -1; scene.add(shd);
}
const amb = new T.AmbientLight(0xffffff, 0.42*Math.PI); scene.add(amb);
const sun = new T.DirectionalLight(0xffffff, 0.62*Math.PI); scene.add(sun); scene.add(sun.target);

let scale = 1, stageX = 0, stageY = 0;
const stage = $('stage');
function fit(){
  scale = winFit();
  const x = Math.max(0,(winW() - W*scale)/2), y = Math.max(0,(winH() - H*scale)/2);
  stage.style.transform = 'translate('+x+'px,'+y+'px) scale('+scale+')';
  stageX = x; stageY = y; cover(ZM.on);
}
function cover(all){
  const x = all ? Math.min(0, -stageX/scale) : 0, y = all ? Math.min(0, -stageY/scale) : 0;
  VR.all = all; VR.x = x; VR.y = y; VR.w = all ? Math.max(W, (winW() - stageX)/scale) - x : W; VR.h = all ? Math.max(H, (winH() - stageY)/scale) - y : H;
  Object.assign(canvas.style, all ? {left:x+'px', top:y+'px', width:VR.w+'px', height:VR.h+'px'} : {left:'', top:'', width:'', height:''});
  RES.value.set(VR.w, VR.h); ZM.applied = 0;
  // the ink pass draws hard one-pixel edges, so the drawing is made larger than the screen and scaled down
  const base = (window.devicePixelRatio||1)*scale;
  const ss = base < 1.6 ? 2 : base < 2.4 ? 1.5 : 1;
  // (on a phone's small, fine screen two for each page px are plenty)
  // close up the drawing fills the canvas and every pixel is worked on: fewer of them, and fewer still while something moves
  const full = Math.min(scale < 0.6 ? 2 : 4, base*ss), some = Math.sqrt((VR.still ? CLOSE_PX[1] : CLOSE_PX[0])/(VR.w*VR.h));
  renderer.setPixelRatio(all ? Math.min(full, Math.max(0.8*base, some)) : full);
  renderer.setSize(VR.w, VR.h, false);
  PXR.value = renderer.getPixelRatio();
}

/* ---------------- materials ---------------- */
const PAPER = new T.Color(COL.paper), INK = new T.Color(COL.ink), INKQ = new T.Color(COL.inkQ), CUTC = new T.Color(COL.cut);
const PXR = {value:1};   // device pixels per page pixel, for patterns drawn in screen space
/* "systems": parts that do one job share one colour. Their finish stays (gloss, seams, ribs, brushed or smooth), only the
   tint is the system's; a part in no system keeps its lightness and loses its tint. What glows, is see-through or changes
   its colour by itself (becomes) keeps its own look: there the colour tells a state. So does oil, as water does. */
const SYSTEMS = DATA.systems || null, SYSTEM_OF = {};
if (SYSTEMS) SYSTEMS.forEach(s => s.parts.forEach(p => { SYSTEM_OF[p] = s; }));
function tinted(id, sp, role, own){
  if (!SYSTEMS || sp.glass || sp.emit || own || role === 'marking' || role === 'oil' || role === 'coffee' || role === 'coffee-grounds') return sp;
  const s = SYSTEM_OF[id];
  if (s) return Object.assign({}, sp, {c:LOOK.system[s.color], val:Math.max(sp.val ?? 1, 0.92), off:Math.max(sp.off ?? 0, 0.1), env:Math.min(sp.env ?? 0.5, 0.62), warm:0});
  const light = h => { const c = parseInt(h.slice(1), 16); return 0.2126*(c >> 16) + 0.7152*((c >> 8) & 255) + 0.0722*(c & 255); }, c0 = sp.c || '#ffffff', k = Math.min(1.05, light(c0)/light(LOOK.system.plain));
  return Object.assign({}, sp, {c:mixHex('#000000', LOOK.system.plain, Math.min(1, k))});
}
// the cut face of a piece that has no `cap` of its own: the page's pale cut colour with a share of what the piece itself looks
// like, so that two pieces cut side by side stay two; clear pieces keep mostly their own
function cutTone(sp){
  const v = clamp(0.72*(sp.val ?? 1) + (sp.off ?? 0), 0, 1)*4, i = Math.min(3, Math.floor(v)), light = parseInt(mixHex(LOOK.palette[i], LOOK.palette[i+1], v - i).slice(1), 16), c = parseInt((sp.c || '#ffffff').slice(1), 16);
  const seen = '#'+[16, 8, 0].map(k => Math.round(((light >> k) & 255)*((c >> k) & 255)/255).toString(16).padStart(2, '0')).join('');
  return mixHex(LOOK.cut.color, sp.glass ? sp.c : seen, sp.glass ? LOOK.cut.glass : LOOK.cut.share);
}
const PAL3 = LOOK.palette.map(h => new T.Color(h));
const GLOW = Object.assign({by:null, s:[-1e5, -99999, 1e5, 100001], r:[-1, 0]}, (DATA.motion && DATA.motion.glow) || {});
/* metal, drawn the way an airbrush illustrator draws it: a value from a broad soft terminator and from banded
   chrome keyed to how the surface turns against the viewer, crisp highlights on polished parts, deep shadow in
   recesses; then coloured through one palette. Blade leading edges catch a bright line; ribs, rivet rows and
   panel seams are drawn in the shader. */
const METAL_VS = `
#include <common>
#include <clipping_planes_pars_vertex>
varying vec3 vN; varying vec3 vV; varying vec3 vL; varying vec3 vLN; varying vec2 vUv; varying vec3 vRN;
#ifdef STILL
attribute vec3 still; varying vec3 vStill;      // a face that a squeeze has moved: where each place of it was, for its grain and its coats
#endif
#ifdef THREAD
uniform vec2 canvas; uniform float pxr;      // a fine line: at least so wide that the canvas shows it whole (uv.x: half its width)
#endif
void main(){
  vec4 p = vec4(position, 1.0); vec3 n = normal;
  #ifdef THREAD
  p.xyz += n*max(0.0, 0.62*2.0*length((modelViewMatrix*p).xyz)/(projectionMatrix[1][1]*canvas.y*pxr) - uv.x);
  #endif
  #ifdef USE_INSTANCING
  p = instanceMatrix * p; n = mat3(instanceMatrix) * n;
  #endif
  vL = p.xyz; vLN = n; vUv = uv;
  #ifdef STILL
  vStill = still;
  #endif
  vec4 mvPosition = modelViewMatrix * p;
  vN = normalMatrix * n; vV = -mvPosition.xyz;
  vRN = normalMatrix * normalize(vec3(p.x, 0.0, p.z) + vec3(1e-5, 0.0, 0.0));
  gl_Position = projectionMatrix * mvPosition;
  #include <clipping_planes_vertex>
}`;
// is a point in one of the openings of a section face? each from voidA.xyz to voidB.xyz, voidA.w wide, voidB.w: flat ends
const VOID_GLSL = `
bool inVoid(vec3 p){ for (int i=0; i<VOIDS; i++){ vec3 a = voidA[i].xyz, d = voidB[i].xyz - a; float t = dot(p - a, d)/dot(d, d); if (voidB[i].w > 0.5 && (t < 0.0 || t > 1.0)) continue; if (distance(p, a + d*clamp(t, 0.0, 1.0)) < voidA[i].w) return true; } return false; }
`;
// windows: openings with an outline in a turned skin. Each is a loop of points round its own centre on the unrolled skin
// (along it, and round it times the skin's largest radius); winO: how far they stand open, that radius, the pale edge's width
const WIN_GLSL = `
uniform vec2 winP[WIN_N]; uniform vec4 winI[WIN_C]; uniform vec2 winB[WIN_C]; uniform vec3 winO; uniform highp sampler2D winT; uniform vec4 winM;
// most of a skin is nowhere near an edge: with the windows fully open, a table of distances settles those places at once
float winQ(vec3 p, float far){ if (winO.x < 0.9999) return 0.0;
  float d = texture2D(winT, vec2((p.y - winM.x)*winM.y, atan(p.x, p.z)/6.2831853 + 0.5)).r; return d > far + winM.z ? 1.0 : d < -winM.z ? -1.0 : 0.0; }
float winD(vec3 p){ float best = 1e6, ph = atan(p.x, p.z);
  for (int w=0; w<WIN_C; w++){ vec4 I = winI[w]; vec2 q = vec2(p.y - I.z, (mod(ph - I.w + 3.14159265, 6.2831853) - 3.14159265)*winO.y)/max(winO.x, 1e-3);
    vec2 far = abs(q) - winB[w]; if (max(far.x, far.y)*winO.x > 2.0*winO.z){ best = min(best, max(far.x, far.y)*winO.x); continue; }      // well clear of this one
    float d = 1e9, sg = 1.0; int a = int(I.x), n = int(I.y);
    for (int i=a; i<a+n; i++){ vec2 A = winP[i], B = winP[i == a ? a + n - 1 : i - 1], e = B - A, v = q - A, b = v - e*clamp(dot(v, e)/dot(e, e), 0.0, 1.0);
      d = min(d, dot(b, b)); bvec3 c = bvec3(q.y >= A.y, q.y < B.y, e.x*v.y > e.y*v.x); if (all(c) || all(not(c))) sg = -sg; }
    best = min(best, sg*sqrt(d)*winO.x); }
  return best; }
`;
const THROUGH_CUT = `
// does the line of sight run through what the cut takes away, before it comes here? Only then is a back side the filled face of a cut;
// else it is no more than the rim of a round piece, and has the colour of its surface
bool throughCut(){
  #if NUM_CLIPPING_PLANES > 0
  float lo = 0.0, hi = 1.0; for (int i=0; i<NUM_CLIPPING_PLANES; i++){ vec4 q = clippingPlanes[i]; float d = dot(vClipPosition, q.xyz); if (d > 1e-6) lo = max(lo, q.w/d); else if (d < -1e-6) hi = min(hi, q.w/d); else if (q.w >= 0.0) return false; }
  return hi > lo + 1e-5;
  #else
  return true;
  #endif
}
`;
const METAL_FS = `
#include <common>
#include <clipping_planes_pars_fragment>
uniform vec3 color; uniform float opacity; uniform vec3 paper; uniform float quiet;${ifWhite(` uniform float white;   // 1: paper white, held by its ink lines and a breath of cool shade away from the light`)}
uniform vec4 shade;      // value scale, value offset, share of chrome, gloss
uniform float spec; uniform vec4 ao; uniform float warm; uniform float emit; uniform float glow; uniform float bend; uniform float le;
uniform vec4 glowS; uniform vec2 glowR;   // where hot metal glows: along the axis and in radius
uniform vec3 inkCol; uniform vec4 ink;   // blade ink width px, alpha; edge darkening; emphasis
uniform float pxr; uniform vec4 seam;    // up to four panel seams, at these axial positions (0: none)
uniform vec4 ribs;                       // ribbed band: from s, to s, spacing, strength
uniform vec4 rivet;                      // rivet rows at s = x and s = y, count round, strength
uniform vec2 tex;                        // fine surface: brushed streaks, wood grain
#ifdef BORE
uniform vec4 bore[BORE];                 // round openings through a wall: phi, s, radius, from this distance out
#endif
#ifdef HOLED${HOLED_GLSL}
#endif
#ifdef SLOTS
uniform vec4 slotA; uniform vec3 slotB;  // vent slots pressed into a wall: phi from, to, s from, to; how many, open share, 1 when they run along the axis
#endif
#ifdef FIBRE
uniform vec4 fib; uniform vec3 tendon;   // fibres of a muscle: lines round it, white tendon until and from (shares of its length), how strong
#endif
#ifdef TINTED
uniform vec3 color2;                     // the same surface where cords of another tissue stand out of it (uv.x: how far)
#endif
#ifdef SLANT
uniform vec2 slant;                      // fibres in a wall: lines round it, and how much they lean along it
#endif
#ifdef IRIS
uniform vec2 span;                       // an iris: its inner and outer edge
#endif
#ifdef FILLED
uniform vec3 cutCol;                     // a piece cut open by the wedge shows a filled, clean face
#endif
uniform vec3 pal0; uniform vec3 pal1; uniform vec3 pal2; uniform vec3 pal3; uniform vec3 pal4;
varying vec3 vN; varying vec3 vV; varying vec3 vL; varying vec3 vLN; varying vec2 vUv; varying vec3 vRN;
vec3 palette(float t){
  vec3 c = mix(pal0, pal1, smoothstep(0.0, 0.28, t));
  c = mix(c, pal2, smoothstep(0.24, 0.56, t));
  c = mix(c, pal3, smoothstep(0.52, 0.84, t));
  return mix(c, pal4, smoothstep(0.84, 1.04, t));
}
float chrome(vec3 r, float s){
  float y = r.y + 0.16*r.x;
  float c = 0.30;
  c = mix(c, 0.46, smoothstep(-0.78 - s, -0.62 + s, y));
  c = mix(c, 0.06, smoothstep(-0.36 - s, -0.30 + s, y));
  c = mix(c, 0.52, smoothstep(-0.10 - s, -0.04 + s, y));
  c = mix(c, 1.00, smoothstep(0.30 - s, 0.36 + s, y));
  c = mix(c, 0.72, smoothstep(0.78 - s, 0.86 + s, y));
  return c * (0.84 + 0.3*smoothstep(-1.0, 1.0, -r.x));
}
#ifdef WIN_N
uniform vec3 winCol;
${WIN_GLSL}
#endif
float hair(float d, float fw){ return 1.0 - smoothstep(0.35, 1.0, d/max(fw, 1e-5)); }
${FILL_GRAIN}${THROUGH_CUT}void main(){
  #include <clipping_planes_fragment>
  #ifdef HOLED
  if (inHole(vL)) discard;
  #endif
  #ifdef WIN_N
  float wf = max(0.7*length(fwidth(vL)), 1e-4), wq = winQ(vL, winO.z + max(winO.z, wf)); if (wq < 0.0) discard;
  float wd = winO.x > 0.002 && wq < 0.5 ? winD(vL) : 1e6; if (wd < 0.0) discard;
  #endif
  #ifdef BORE
  for (int i=0; i<BORE; i++){ float sb = sin(bore[i].x), cb = cos(bore[i].x), tb = vL.x*cb - vL.z*sb; if (vL.x*sb + vL.z*cb > bore[i].w && tb*tb + (vL.y - bore[i].y)*(vL.y - bore[i].y) < bore[i].z*bore[i].z) discard; }
  #endif
  #ifdef BACKED      // (drawn from the back: the page's library turns the sides round)
  bool front = !gl_FrontFacing;
  #else
  bool front = gl_FrontFacing;
  #endif
  #ifdef FILLED
  bool filled = !front && throughCut();
  #ifdef RIM
  filled = filled && abs(dot(normalize(vN), normalize(vV))) > RIM;
  #endif
  vec3 face = cutCol;
  #if defined(GRAIN) && NUM_CLIPPING_PLANES > 0
  if (filled) face = mix(cutCol, filledFace(cutCol), 1.0 - quiet);
  #endif
  if (filled){ gl_FragColor = vec4(mix(face, paper, ${WHITE ? 'max(quiet, 0.45*white)' : 'quiet'}), opacity);
  #include <colorspace_fragment>
    return; }
  #endif
  vec3 n = normalize(vN); if (!front) n = -n;
  #ifdef BLADE
  n = normalize(mix(n, normalize(vRN), bend));
  #endif
  vec3 v = normalize(vV);
  float ndv = clamp(dot(n, v), 0.0, 1.0);
  vec3 L = normalize(vec3(-0.45, 0.8, 0.42));
  float diff = smoothstep(-0.3, 0.8, dot(n, L));
  vec3 r = reflect(-v, n);
  float soft = mix(0.16, 0.02, shade.w);
  float val = mix(0.1 + 0.85*diff, chrome(r, soft), shade.z);
  val += spec * smoothstep(0.992 - 0.05*(1.0 - shade.w), 0.999, dot(r, L));
  val = val*shade.x + shade.y;
  float rr = length(vL.xz);
  float a = ao.y > ao.x ? mix(ao.z, 1.0, smoothstep(ao.x, ao.y, rr)) : 1.0;
  vec3 rn = vec3(vL.x, 0.0, vL.z)/max(rr, 1e-3);
  a *= mix(1.0 - ao.w, 1.0, smoothstep(-0.55, 0.25, dot(normalize(vLN), rn)));
  #ifdef BLADE
  a *= mix(0.45, 1.0, sqrt(clamp(vUv.y, 0.0, 1.0)));
  val *= mix(1.0, 0.84, smoothstep(0.1, 1.0, vUv.x));
  #endif
  a = mix(a, 1.0, ${LOOK.tone.inner.toFixed(3)});
  val *= a;
  val *= 1.0 - ink.z*pow(1.0 - ndv, 3.0);
  #ifdef BLADE
  vec2 fw = max(fwidth(vUv), vec2(1e-5))*pxr;
  float big = smoothstep(2.0, 8.0, 1.0/fw.x);
  val = mix(val, 1.05, le*big*(1.0 - smoothstep(0.6, 2.2, vUv.x/fw.x))*smoothstep(0.08, 0.3, vUv.y));
  #endif
${ifWhite(`  float plainVal = max(val, 0.05);
`)}  #ifdef RIBS
  { float fs = fwidth(vL.y)*pxr; float q = (vL.y - ribs.x)/ribs.z;
    float inside = step(ribs.x, vL.y)*step(vL.y, ribs.y);
    float d = abs(fract(q + 0.5) - 0.5)*ribs.z;
    val = mix(val, val*0.35, inside*ribs.w*hair(d, fs));
    val = mix(val, min(1.0, val*1.5 + 0.1), inside*ribs.w*0.6*hair(abs(d - 1.6*fs), fs)); }
  #endif
  #ifdef RIVETS
  { float ph = atan(vL.x, vL.z); float arc = fract(ph/6.2831853*rivet.z)*6.2831853/rivet.z*rr;
    float da = abs(arc - 3.1415927/rivet.z*rr);
    float fsy = fwidth(vL.y)*pxr, fsa = fwidth(arc)*pxr + 1e-5;
    for (int i=0; i<2; i++){ float sr = i == 0 ? rivet.x : rivet.y; if (sr == 0.0) continue;
      float dd = length(vec2((vL.y - sr)/max(fsy, 1e-5), da/max(fsa, 1e-5)));
      val = mix(val, val*0.25, rivet.w*(1.0 - smoothstep(0.7, 1.4, dd))); }
  }
  #endif
  #ifdef SLOTS
  { float ph = atan(vL.x, vL.z), mid = 0.5*(slotA.x + slotA.y), dph = mod(ph - mid + 3.14159265, 6.2831853) - 3.14159265, out1 = step(0.25, dot(normalize(vLN), rn));
    vec2 q = vec2(dph*rr, vL.y - 0.5*(slotA.z + slotA.w)), hs = vec2(0.5*(slotA.y - slotA.x)*rr, 0.5*(slotA.w - slotA.z)); if (slotB.z > 0.5){ q = q.yx; hs = hs.yx; }
    float pitch = 2.0*hs.y/slotB.x, k = clamp(floor((q.y + hs.y)/pitch), 0.0, slotB.x - 1.0), cy = -hs.y + (k + 0.5)*pitch, hh = 0.5*pitch*slotB.y;
    vec2 e = abs(vec2(q.x, q.y - cy)) - vec2(hs.x - hh, 0.0); float d = length(max(e, 0.0)) - hh, w = fwidth(d)*pxr*0.7 + 1e-5;
    float in1 = (1.0 - smoothstep(-w, w, d))*out1, low = smoothstep(0.15, 0.9, (slotB.z > 0.5 ? q.y - cy : cy - q.y)/hh);
    val = mix(val, mix(0.02, 0.30, low*0.5), in1); val = mix(val, min(1.0, val + 0.30), out1*(1.0 - in1)*(1.0 - smoothstep(0.0, 2.6*w, d))*step(slotB.z > 0.5 ? q.y - cy : cy - q.y, 0.0)*0.7); }
  #endif
  #ifdef TEX
  { float an = atan(vL.x, vL.z), rq = length(vL.xz);
    float br = fract(sin(floor(an*240.0 + floor(vL.y*3.0)*17.0)*12.9898)*43758.5453);
    val *= 1.0 - tex.x*0.07*br;
    float gr = sin(vL.y*9.0 + sin(an*5.0 + vL.y*1.3)*1.8 + rq*6.0);
    val *= 1.0 - tex.y*0.12*smoothstep(0.55, 1.0, gr); }
  #endif
  #ifdef FIBRE
  float te = 0.0;
  { float q = vUv.x*fib.x, id = mod(floor(q), fib.x), h = fract(sin(id*12.9898)*43758.5453), f = fwidth(vUv.x*fib.x)*pxr, on = 1.0 - smoothstep(0.2, 0.55, f);
    float x = vUv.y*(5.0 + 4.0*h) + h*9.0, run = smoothstep(0.0, 0.12, fract(x))*(1.0 - smoothstep(0.55 + 0.35*h, 1.0, fract(x)));
    te = max(1.0 - smoothstep(fib.y - 0.02 + 0.07*h, fib.y + 0.02 + 0.07*h, vUv.y), smoothstep(fib.z - 0.02 - 0.07*h, fib.z + 0.02 - 0.07*h, vUv.y));
    val *= 1.0 - fib.w*mix(0.55, 0.22, te)*run*on*hair(abs(fract(q) - 0.5), f); val += fib.w*0.09*(1.0 - run)*on*hair(abs(fract(q + 0.5) - 0.5), f*1.6); }
  #endif
  #ifdef SLANT
  { float q = atan(vL.x, vL.z)/6.2831853*slant.x + vL.y*slant.y, id = mod(floor(q), slant.x), h = fract(sin(id*12.9898)*43758.5453), f = min(fwidth(q), fwidth(fract(q + 0.5)))*pxr, x = vL.y*(0.35 + 0.3*h) + h*9.0, run = smoothstep(0.0, 0.12, fract(x))*(1.0 - smoothstep(0.55 + 0.35*h, 1.0, fract(x)));
    val *= 1.0 - 0.4*run*(1.0 - smoothstep(0.2, 0.55, f))*hair(abs(fract(q) - 0.5), f); }
  #endif
  #ifdef IRIS
  float iz = clamp((rr - span.x)/max(span.y - span.x, 1e-4), 0.0, 1.0), ic, ia = atan(vL.x, vL.z)/6.2831853;
  { float q = ia*76.0 + 0.5*sin(iz*7.0 + sin(ia*6.2831853*9.0)*2.0), id = mod(floor(q), 76.0), h = fract(sin(id*12.9898)*43758.5453), f = min(fwidth(q), fwidth(fract(q + 0.5)))*pxr, on = 1.0 - smoothstep(0.25, 0.6, f);
    ic = 0.34 + 0.045*sin(ia*6.2831853*23.0) + 0.02*sin(ia*6.2831853*61.0);
    float from = iz < ic ? 0.0 : ic + 0.25*h, on2 = step(from, iz)*(1.0 - smoothstep(0.72 + 0.25*h, 0.95, iz));
    val *= 1.0 - 0.5*on*on2*hair(abs(fract(q) - 0.5), f); val += 0.12*on*(1.0 - on2*0.6)*hair(abs(fract(q + 0.5) - 0.5), f*1.8);
    float q2 = ia*26.0 + 0.3*h; vec2 e = vec2((fract(q2) - 0.5)*1.5, (iz - ic - 0.14)*4.2); val *= 1.0 - 0.42*(1.0 - smoothstep(0.32, 0.46, length(e)))*step(0.4, fract(sin(floor(q2)*7.13)*917.3));      // the pits beside the inner ring
    val *= 1.0 - 0.45*(1.0 - smoothstep(0.0, 0.03, abs(iz - ic))); val *= mix(0.5, 1.0, smoothstep(0.0, 0.06, iz))*mix(1.0, 0.62, smoothstep(0.84, 0.98, iz)); }
  #endif
${ifWhite(`  float marks = clamp(val/plainVal, 0.0, 1.0);   // ribs, rivets, slots: drawn on the surface, so they stay
`)}  val = ${LOOK.tone.lift.toFixed(3)} + ${(1 - LOOK.tone.lift).toFixed(3)}*pow(max(val, 0.0), ${LOOK.tone.gamma.toFixed(3)});
  vec3 col = palette(val) * color;
  #ifdef TINTED
  col = palette(val) * mix(color, color2, vUv.x);
  #endif
  #ifdef FIBRE
  col = palette(val) * mix(color, tendon, te);
  #endif
  #ifdef IRIS
  col = mix(col, palette(val)*vec3(0.9, 0.66, 0.36), 0.75*(1.0 - smoothstep(ic - 0.06, ic + 0.08, iz)));
  #endif
  // hot metal glows faintly near the hot zone: glowR is [radius where it fades out, radius where it is full]
  // (either order), glowS [rise from, full at, full until, gone at] along the axis
  float gR = glowR.x <= glowR.y ? smoothstep(glowR.x, glowR.y, rr) : 1.0 - smoothstep(glowR.y, glowR.x, rr);
  float gS = smoothstep(glowS.x, glowS.y, vL.y) * (1.0 - smoothstep(glowS.z, glowS.w, vL.y));
  col += vec3(0.55, 0.16, 0.02) * glow * warm * gR * gS;
  // a heating element glows red hot as a whole, keeping its form shading lightly
  float eA = emit * clamp(glow/0.4, 0.0, 1.0);
  #ifdef EMBER
  col = mix(col, mix(vec3(0.86, 0.07, 0.01), vec3(1.0, 0.36, 0.07), smoothstep(0.3, 1.0, val)), eA);
  #else
  col = mix(col, mix(vec3(0.97, 0.30, 0.04), vec3(1.0, 0.86, 0.42), smoothstep(0.1, 0.95, val)), eA);
  #endif
${ifWhite(`  vec3 sheet = mix(vec3(0.835, 0.85, 0.895), vec3(1.0), smoothstep(-0.6, 0.3, dot(n, L)))*(1.0 - 0.1*pow(1.0 - ndv, 3.0))*mix(0.5, 1.0, marks);
  col = mix(col, sheet, white*(1.0 - 0.8*eA));
`)}  #ifdef SEAMS
  float fs = max(fwidth(vL.y)*pxr, 1e-5), sl = 0.0;
  for (int i=0; i<4; i++){ if (seam[i] > 0.0) sl = max(sl, 1.0 - smoothstep(0.25, 0.9, abs(vL.y - seam[i])/fs)); }
  col = mix(col, inkCol, sl*0.6);
  #endif
  #ifdef WIN_N
  { col = mix(col, ${WHITE ? 'mix(winCol, paper, 0.45*white)' : 'winCol'}, 1.0 - smoothstep(winO.z - wf, winO.z + wf, wd)); }
  #endif
  col = mix(col, col*1.22 + vec3(0.015), ink.w*0.8);
  col = mix(col, paper, quiet*(1.0 - 0.8*eA));
  gl_FragColor = vec4(col, opacity);
  #include <colorspace_fragment>
}`;
const GLOW_S = new T.Vector4(...GLOW.s), GLOW_R = new T.Vector2(...GLOW.r);
function metal(id, sp, o){
  o = o || {};
  const B = LOOK.ink.blade, ao = (sp.ao || [0, 0, 1, 0.3]).map((v, i) => i < 2 ? v*AO_K : v);
  const u = {
    color:{value:new T.Color(sp.c || '#ffffff')}, opacity:{value:1}, paper:{value:PAPER}, quiet:{value:0},
    shade:{value:new T.Vector4(sp.val ?? 1, (sp.off ?? 0) + (o.flat ? 0.17 : 0), (sp.env ?? 0.5)*(o.flat ? 0.2 : 1), sp.gloss ?? 0.45)},      // (a flat face mirrors one spot of the room, light or dark, all over: it is drawn duller than a round one, and a little lighter where it faces the reader)
    spec:{value:sp.spec ?? 0.25}, ao:{value:new T.Vector4(...ao)},
    warm:{value:sp.warm || 0}, emit:{value:sp.emit || 0}, glow:{value:0}, bend:{value:sp.bend ?? (o.blade ? (B.bend || 0) : 0)}, le:{value:sp.le ?? (o.blade ? (B.le || 0) : 0)},
    glowS:{value:GLOW_S}, glowR:{value:GLOW_R},
    inkCol:{value:new T.Color(B.col)}, ink:{value:new T.Vector4(B.w, B.a, o.blade ? B.edge : (LOOK.ink.edge || 0), 0)}, pxr:PXR,
    seam:{value:new T.Vector4(...(sp.seams || []).concat([0,0,0,0]).slice(0, 4))},
    ribs:{value:new T.Vector4(...(sp.ribs || [0, 0, 1, 0]))}, rivet:{value:new T.Vector4(...(sp.rivets || [0, 0, 1, 0]))}, tex:{value:new T.Vector2(...(sp.tex || [0, 0]))},
    pal0:{value:PAL3[0]}, pal1:{value:PAL3[1]}, pal2:{value:PAL3[2]}, pal3:{value:PAL3[3]}, pal4:{value:PAL3[4]}
  };
  let shared = null; const defines = {}; if (o.blade) defines.BLADE = ''; if (sp.seams) defines.SEAMS = ''; if (sp.ribs) defines.RIBS = ''; if (sp.rivets) defines.RIVETS = ''; if (sp.tex) defines.TEX = '';
  if (o.bores && o.bores.length){ defines.BORE = o.bores.length; u.bore = {value:o.bores.map(b => new T.Vector4(...b))}; }
  if (o.ember && sp.emit) defines.EMBER = '';
  if (o.cuts){ defines.HOLED = o.cuts.length; Object.assign(u, holeUniforms(o.cuts)); }
  if (o.vents){ const v = o.vents; defines.SLOTS = ''; u.slotA = {value:new T.Vector4(v.phi[0]*D2R, v.phi[1]*D2R, v.s[0], v.s[1])}; u.slotB = {value:new T.Vector3(v.count || 5, v.open ?? 0.5, v.run === 'axial' ? 1 : 0)}; }
  if (o.windows){ const W = o.windows; defines.WIN_N = W.pts.length; defines.WIN_C = W.list.length; u.winP = {value:W.pts}; u.winI = {value:W.idx}; u.winB = {value:W.box}; u.winO = W.open; u.winT = {value:W.table()}; u.winM = {value:W.map}; u.winCol = {value:CUTC.clone()}; }
  if (o.fibre){ defines.FIBRE = ''; u.fib = {value:new T.Vector4(...o.fibre)}; u.tendon = {value:new T.Color(ROLES.tendon.c)}; }
  if (o.slant){ defines.SLANT = ''; u.slant = {value:new T.Vector2(...o.slant)}; }
  if (o.span){ defines.IRIS = ''; u.span = {value:new T.Vector2(...o.span)}; }
  if (WHITE) u.white = {value:0};
  if (o.tint){ defines.TINTED = ''; u.color2 = {value:new T.Color((ROLES[roleOf(o.tint)] || {}).c || '#ffffff')}; }
  if ((o.clip || o.cuts) && !o.blade && !o.open){ defines.FILLED = ''; u.cutCol = {value:new T.Color(sp.cap || cutTone(sp))}; if (o.grain){ defines.GRAIN = GRAINS[o.grain]; u.unit = {value:GRAIN_UNIT()}; }
    if (o.side === T.BackSide) defines.BACKED = ''; if (o.still) defines.STILL = '';
    if (o.walls){ const W = o.walls, [a, b] = o.coats, own = {wHole:W.hole, wRind:W.rind, wBeat:W.beat, wLo:W.lo, wWide:W.wide}; defines.WALLED = ''; Object.assign(u, own, {wCoat:{value:new T.Vector4(a ? a.thickness : 0, b ? b.thickness : 0, W.far, o.ridge ? 1 : 0)}, wRidge:{value:capOfRole(o.ridge ? o.ridge.material : 'membrane')}, wIn:{value:capOfRole(a ? a.material : 'membrane')}, wOut:{value:capOfRole(b ? b.material : 'membrane')}}); shared = own; } }
  const m = new T.ShaderMaterial({uniforms:u, vertexShader:METAL_VS, fragmentShader:METAL_FS, defines,
    polygonOffset:true, polygonOffsetFactor:1, polygonOffsetUnits:1, side:o.side || ((o.clip || o.cuts || o.open) && !o.blade ? T.DoubleSide : T.FrontSide), clipping:!!o.clip});
  if (shared) m.userData.shared = shared; if (u.cutCol && !sp.cap) m.userData.toned = true;
  m.color = u.color.value; m.userData.windows = o.windows || null; m.userData.bores = o.bores && o.bores.length ? o.bores : null; m.userData.filled = !!((o.clip || o.cuts) && !o.blade && !o.open); if (o.cuts) m.userData.holed = o.cuts;
  Object.defineProperty(m, 'opacity', {get(){ return u.opacity.value; }, set(v){ u.opacity.value = v; }, configurable:true});
  m.userData.base = m.color.clone(); if (sp.warm || sp.emit) hotMats.push(m);
  P(id).mats.push(m); return m;
}
const hotMats = [];   // hot-section metal, which glows faintly while the glow quantity is up
// a material for a part: a material named in the subject's data (a role plus decorations) or a bare role
function M(id, name, o){
  const dm = (DATA.materials || {})[name], role = dm ? dm.role : name, sp = Object.assign({}, ROLES[role] || ROLES.casing);
  if (dm){ ['seams', 'ribs', 'rivets'].forEach(k => { if (dm[k]) sp[k] = dm[k]; }); }
  if (SYSTEMS) Object.assign(sp, tinted(id, sp, role, dm && dm.becomes));
  if (sp.glass){ const m = clearMat(id, {c:sp.c, body:sp.body, rim:1}); m.userData.glass = true; return m; }
  const m = metal(id, sp, o); if (dm && dm.becomes) turnInto(m, sp, Object.assign({}, ROLES[dm.becomes]), dm.by); return m;
}
// a material that turns into another as a quantity rises (bread into toast): colour and finish go from one role to the other
const TURNS = [];
function turnInto(m, a, b, by){
  const u = m.uniforms, look = r => ({c:new T.Color(r.c || '#ffffff'), s:new T.Vector4(r.val ?? 1, r.off ?? 0, r.env ?? 0.5, r.gloss ?? 0.45), p:r.spec ?? 0.25}), A = look(a), B = look(b); let was = -1;
  m.userData.turns = true; TURNS.push({by, m, set(v){ v = clamp(v, 0, 1); if (Math.abs(v - was) < 1e-3) return; was = v; u.color.value.copy(A.c).lerp(B.c, v); u.shade.value.copy(A.s).lerp(B.s, v); u.spec.value = A.p + (B.p - A.p)*v; }, now:() => was});
}
function capMaterial(c){ const m = new T.MeshBasicMaterial({color:c ? new T.Color(c) : CUTC.clone(), transparent:true, polygonOffset:true, polygonOffsetFactor:1, polygonOffsetUnits:1}); m.userData.cutFace = true; return m; }
// the cut face of a shape. A machine's faces are the page's pale cut colour, tinted by the piece (cutTone); tissue, rock and
// water show their own, and a see-through body cut across its middle keeps a see-through face, or it would hide all that is in it
function capLook(sh, id){ const name = (sh.materials || [sh.material])[0], dm = (DATA.materials || {})[name], sp = tinted(id, ROLES[(dm || {}).role || name] || ROLES.casing, (dm || {}).role || name, dm && dm.becomes), P0 = sh.profile || [], s = P0.map(q => q[1]), r = Math.max(0, ...P0.map(q => q[0]));
  const area = Math.abs(P0.reduce((a, q, i) => { const w = P0[(i + 1) % P0.length]; return a + q[0]*w[1] - w[0]*q[1]; }, 0))/2, tall = Math.max(...s) - Math.min(...s), fat = !!sp.glass && r > 0.3*EXTENT.R && tall > 0.1*(EXTENT.s1 - EXTENT.s0) && area > 0.35*r*tall;
  return fat ? {c:sp.cap || '#c6e4f6', see:0.3} : sp.cap ? {c:sp.cap, grain:sp.glass ? undefined : GRAIN_OF[roleOf(name)]} : {c:cutTone(sp), toned:true}; }
function capOf(id, look){ const p = P(id); if (!look) return p.capMat; const k = capKey(look); if (!p.caps[k]) p.caps[k] = lookedCap(look); return p.caps[k]; }
const capKey = look => look.c + (look.see || '') + (look.grain || '');
function lookedCap(look){ const m = look.grain ? grainCap(look) : capMaterial(look.c); m.userData.look = look; m.userData.cutFace = true; m.userData.own = new T.Color(look.c); if (look.see){ m.userData.clear = true; m.opacity = look.see; m.depthWrite = false; m.side = T.DoubleSide; } return m; }
function eachCap(p, f){ f(p.capMat, CUTC, 1); Object.values(p.caps).forEach(m => f(m, m.userData.own, m.userData.look.see || 1)); }
const RIM_VS = `varying vec3 vN; varying vec3 vV;
void main(){ vec4 mv = modelViewMatrix*vec4(position,1.0); vN = normalize(normalMatrix*normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix*mv; }`;
const RIM_FS = `uniform vec3 color; uniform float amount; varying vec3 vN; varying vec3 vV;
void main(){ float f = 1.0 - abs(dot(normalize(vN), normalize(vV))); float a = smoothstep(0.55, 0.93, f) * amount; if(a < 0.01) discard; gl_FragColor = vec4(color, a); }`;
const rimMat = new T.ShaderMaterial({uniforms:{color:{value:new T.Color('#3a4450')}, amount:{value:0}},
  vertexShader:RIM_VS, fragmentShader:RIM_FS, transparent:true, depthWrite:false, side:T.DoubleSide});
const parts = {};
function P(id){
  if (!parts[id]) parts[id] = {id, mats:[], q:0, e:0, qt:0, et:0, capMat:capMaterial(), caps:{}};
  return parts[id];
}

/* ---------------- geometry helpers ---------------- */
// profiles are loops of [r, s, smooth] in the (r, s) plane; local frame: x = r sin(phi), y = s, z = r cos(phi);
// the machine group turns local y onto world x
function orient(loop, ccw){
  let a = 0; for (let i=0;i<loop.length;i++){ const p = loop[i], q = loop[(i+1)%loop.length]; a += p[0]*q[1] - q[0]*p[1]; }
  return ((a > 0) === ccw) ? loop : loop.slice().reverse();
}
function asLoops(prof){ return typeof prof[0][0] === 'number' ? [prof] : prof; }
function revolveGeo(prof, phi0, dphi, segs, matOf, rim){
  const loops = asLoops(prof), pos=[], nor=[], groups={};
  const avg = (u,v) => { const x=u[0]+v[0], y=u[1]+v[1], l=Math.hypot(x,y)||1; return [x/l,y/l]; };
  loops.forEach((pr, li) => {
    const n = pr.length, segN = [];
    for (let i=0;i<n;i++){ const a = pr[i], b = pr[(i+1)%n]; const dr = b[0]-a[0], dy = b[1]-a[1]; const L = Math.hypot(dr,dy)||1; segN.push([dy/L, -dr/L]); }
    for (let i=0;i<n;i++){
      const a = pr[i], b = pr[(i+1)%n];
      if (a[0] < 1e-6 && b[0] < 1e-6) continue;
      const na = a[2] ? avg(segN[(i-1+n)%n], segN[i]) : segN[i];
      const nb = b[2] ? avg(segN[i], segN[(i+1)%n]) : segN[i];
      const base = pos.length/3;
      for (let s=0;s<=segs;s++){
        const ph = phi0 + dphi*s/segs, sn = Math.sin(ph), cs = Math.cos(ph);
        if (rim && (rim.at[i] || rim.at[(i+1)%n])){ const w = rim.f(ph), A = rim.at[i] || [0, 0], B = rim.at[(i+1)%n] || [0, 0]; pos.push((a[0] + A[0]*w)*sn, a[1] + A[1]*w, (a[0] + A[0]*w)*cs); nor.push(na[0]*sn, na[1], na[0]*cs); pos.push((b[0] + B[0]*w)*sn, b[1] + B[1]*w, (b[0] + B[0]*w)*cs); nor.push(nb[0]*sn, nb[1], nb[0]*cs); continue; }
        pos.push(a[0]*sn, a[1], a[0]*cs); nor.push(na[0]*sn, na[1], na[0]*cs);
        pos.push(b[0]*sn, b[1], b[0]*cs); nor.push(nb[0]*sn, nb[1], nb[0]*cs);
      }
      const g = matOf ? matOf(i, li) : 0; const list = groups[g] || (groups[g] = []);
      for (let s=0;s<segs;s++){ const a0 = base+2*s, b0 = a0+1, a1 = a0+2, b1 = a0+3; list.push(a0,a1,b1, a0,b1,b0); }
    }
  });
  const geo = new T.BufferGeometry(); const idx = [];
  Object.keys(groups).sort((x,y)=>x-y).forEach(g => { geo.addGroup(idx.length, groups[g].length, +g); idx.push(...groups[g]); });
  geo.setAttribute('position', new T.Float32BufferAttribute(pos,3));
  geo.setAttribute('normal', new T.Float32BufferAttribute(nor,3));
  geo.setIndex(idx);
  return geo;
}
// the part of a closed outline where f(p) >= 0, f linear in p
function clipLoop(P, f){
  const out = []; for (let i=0;i<P.length;i++){ const a = P[i], b = P[(i+1)%P.length], fa = f(a), fb = f(b); if (fa >= 0) out.push(a); if ((fa >= 0) !== (fb >= 0)){ const t = fa/(fa - fb); out.push([a[0] + (b[0]-a[0])*t, a[1] + (b[1]-a[1])*t]); } }
  return out;
}
// a cut face at one angle, with the wall left out where a pipe opens through it: list of [s, half width, from this radius out]
function capOpen(loop, ports, phi, sgn){
  let polys = [loop];
  ports.forEach(o => { polys = [].concat(...polys.map(P => [clipLoop(P, p => o[0] - o[1] - p[1]), clipLoop(P, p => p[1] - o[0] - o[1]), clipLoop(clipLoop(clipLoop(P, p => p[1] - o[0] + o[1]), p => o[0] + o[1] - p[1]), p => o[2] - p[0])])).filter(P => P.length > 2); });
  return polys.map(P => faceGeo(P, phi, sgn));
}
function faceGeo(P, phi, sgn){   // a flat face through the axis at angle phi, looking toward growing (1) or falling (-1) phi
  const tris = T.ShapeUtils.triangulateShape(P.map(p => new T.Vector2(p[0], p[1])), []), sn = Math.sin(phi), cs = Math.cos(phi), pos = [], nor = [], idx = [];
  let a = 0; P.forEach((p, i) => { const q = P[(i+1)%P.length]; a += p[0]*q[1] - q[0]*p[1]; pos.push(p[0]*sn, p[1], p[0]*cs); nor.push(sgn*cs, 0, -sgn*sn); });
  tris.forEach(t => { const A = P[t[0]], B = P[t[1]], C = P[t[2]], c = (B[0]-A[0])*(C[1]-A[1]) - (B[1]-A[1])*(C[0]-A[0]); if ((c > 0) === (sgn > 0)) idx.push(t[0], t[2], t[1]); else idx.push(t[0], t[1], t[2]); });
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); g.setIndex(idx); return g;
}
/* ---------------- ports: a pipe that grows out of a wall ----------------
   The base follows the wall's own curve with a rounded joint, the bore opens through it, and where the cut runs along
   the pipe both are cut together, so the rest still reads as one body. */
const PORTS = {};   // by the name of the wall they grow from
DATA.parts.forEach(p => (p.shapes || []).forEach(sh => { if (sh.type === 'port') (PORTS[sh.on] || (PORTS[sh.on] = [])).push(sh); }));
const portBore = o => o.bore === false ? 0 : o.radius - (o.thickness ?? 0.2*o.radius);
function wallHits(loop, s){ const r = []; for (let i=0;i<loop.length;i++){ const a = loop[i], b = loop[(i+1)%loop.length]; if ((a[1] > s) !== (b[1] > s)) r.push(a[0] + (b[0]-a[0])*(s - a[1])/(b[1] - a[1])); } return r.sort((x, y) => y - x); }
function portMouth(o, loop){ const rb = portBore(o), q = []; for (let i=-6;i<=6;i++){ const h = wallHits(loop, o.s + rb*i/6*0.98); if (h.length > 1) q.push(h[1]); } return q.length ? Math.min(...q) - 0.02*o.radius : 0; }   // how far in the wall's inner side lies
// from: the first angle round the pipe's own axis that stays (0 points toward growing phi), span: how much stays
function portGeo(o, loop, from, span){
  const ph = o.phi*D2R, O = [Math.sin(ph), 0, Math.cos(ph)], X = [Math.cos(ph), 0, -Math.sin(ph)], ro = o.radius, rb = portBore(o), f = o.fillet ?? 0.35*ro, N = Math.max(12, Math.round(56*span/TAU)), F = o.flange;
  const s0 = Math.min(...loop.map(p => p[1])), s1 = Math.max(...loop.map(p => p[1])), eps = 1e-4*(s1 - s0);
  const wall = (rho, th, k) => { const h = wallHits(loop, clamp(o.s + rho*Math.sin(th), s0 + eps, s1 - eps)), R = h[Math.min(k, h.length - 1)] || 0, t = rho*Math.cos(th); return Math.sqrt(Math.max(0, R*R - t*t)); };
  const at = (rho, th, u) => { const c = rho*Math.cos(th), y = rho*Math.sin(th); return [O[0]*u + X[0]*c, o.s + y, O[2]*u + X[2]*c]; };
  const list = [], patch = (rows, inward) => { const g = new T.BufferGeometry(), pos = [], idx = [], w = N + 1; rows.forEach(r => { for (let i=0;i<=N;i++){ const th = from + span*i/N; pos.push(...at(r[0], th, r[1](th))); } });
    for (let j=0;j<rows.length-1;j++) for (let i=0;i<N;i++){ const a = j*w + i, b = a + 1, c = a + w, d = c + 1; if (inward) idx.push(a, c, b, b, c, d); else idx.push(a, b, c, b, d, c); }
    g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); if (span > TAU - 1e-6){ const n = g.attributes.normal; for (let j=0;j<rows.length;j++){ const a = j*w, b = a + N, v = [0, 1, 2].map(k => n.array[a*3+k] + n.array[b*3+k]), l = Math.hypot(...v) || 1; n.setXYZ(a, v[0]/l, v[1]/l, v[2]/l); n.setXYZ(b, v[0]/l, v[1]/l, v[2]/l); } } list.push(g); };
  const end = F ? o.reach - F.thick : o.reach, foot = []; for (let i=0;i<=7;i++){ const a = i/7*Math.PI/2, rho = ro + f - f*Math.sin(a), h = f - f*Math.cos(a) - (i ? 0 : 0.06*ro); foot.push([rho, th => wall(rho, th, 0) + h]); }
  patch(foot.concat([[ro, () => end]])); if (F) patch([[ro, () => end], [F.radius, () => end]]), patch([[F.radius, () => end], [F.radius, () => o.reach]]);
  patch([[F ? F.radius : ro, () => o.reach], [Math.max(rb, 1e-3), () => o.reach]]); if (rb > 0) patch([[rb, () => o.reach], [rb, th => wall(rb, th, 1) - 0.01*ro]], false);
  if (F && F.bolts !== 0){ const nb = F.bolts || 6, rm = (F.radius + ro)/2, b = 0.16*(F.radius - ro) + 0.05*ro; for (let k=0;k<nb;k++){ const th = (k + 0.5)*TAU/nb, d = ((th - from) % TAU + TAU) % TAU; if (d > span || (span < TAU - 1e-6 && (d*rm < b || (span - d)*rm < b))) continue;
    const g = new T.CylinderGeometry(b, b, F.thick*1.9, 6); g.applyMatrix4(new T.Matrix4().set(X[0], O[0], 0, 0,  0, 0, 1, 0,  X[2], O[2], 0, 0,  0, 0, 0, 1)); const p = at(rm, th, o.reach - F.thick/2); g.translate(...p); list.push(g); } }
  const face = [];
  if (span < TAU - 1e-6) [[from, -1], [from + span, 1]].forEach(([th, sg]) => { const r = [[rb, wall(Math.max(rb, 1e-3), th, 1)]]; r.push([rb, o.reach], [F ? F.radius : ro, o.reach]); if (F) r.push([F.radius, end], [ro, end]); foot.slice().reverse().forEach(q => r.push([q[0], q[1](th)])); r.push([ro + f, wall(ro + f, th, 1)]);
    const pos = [], nor = [], idx = [], n = [-Math.sin(th)*sg, Math.cos(th)*sg], lift = 0.012*ro;   // a hair in front of the wall's own cut face, so the two never flicker
    r.forEach(q => { const p = at(q[0], th, q[1]); pos.push(p[0] + X[0]*n[0]*lift, p[1] + n[1]*lift, p[2] + X[2]*n[0]*lift); nor.push(X[0]*n[0], n[1], X[2]*n[0]); });
    T.ShapeUtils.triangulateShape(r.map(q => new T.Vector2(q[0], q[1])), []).forEach(t => { const [A, B, C] = t.map(i => r[i]), c = (B[0]-A[0])*(C[1]-A[1]) - (B[1]-A[1])*(C[0]-A[0]); idx.push(...((c > 0) === (sg > 0) ? [t[0], t[2], t[1]] : t)); });
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); g.setIndex(idx); face.push(g); });
  return {body:mergeGeos(list), face:face.length ? mergeGeos(face) : new T.BufferGeometry()};
}
// how a wedge [a0, a1] (radians) cuts a port: null (whole), or the angles round the pipe that stay
function portCut(o, a0, a1){
  if (a1 - a0 < 0.002) return null; const ph = o.phi*D2R, lo = angDiff(ph, a0), hi = angDiff(a1, ph), IN = 10*D2R;   // lo, hi: how far inside the wedge, seen from each edge
  const d = Math.abs(lo) < Math.abs(hi) ? lo : hi, side = Math.abs(lo) < Math.abs(hi) ? 0 : Math.PI; if (!(d > -IN && lo > -IN && hi > -IN)) return null;
  const psi = Math.PI/2*smooth((Math.min(d, 0) + IN)/IN); return psi < 0.02 ? null : [side + psi, TAU - 2*psi];
}
function capGeo(prof, phiA, phiB, ports){
  if (ports && ports.length){ const L = asLoops(prof)[0].map(p => [p[0], p[1]]), near = ph => ports.filter(o => Math.abs(angDiff(o.phi*D2R, ph)) < 1.5*D2R).map(o => [o.s, portBore(o), portMouth(o, L)]);
    if (near(phiA).length || near(phiB).length) return mergeGeos([].concat(capOpen(L, near(phiA), phiA, -1), capOpen(L, near(phiB), phiB, 1))); }
  const loops = asLoops(prof);
  const outer = loops[0].map(p => new T.Vector2(p[0], p[1]));
  const holes = loops.slice(1).map(h => h.map(p => new T.Vector2(p[0], p[1])));
  const tris = T.ShapeUtils.triangulateShape(outer, holes);
  const all = [].concat(...loops);
  const pos=[], nor=[], idx=[];
  [[phiA,-1],[phiB,1]].forEach(([ph, sgn]) => {
    const base = pos.length/3, sn = Math.sin(ph), cs = Math.cos(ph);
    const nx = sgn*cs, nz = -sgn*sn;
    all.forEach(p => { pos.push(p[0]*sn, p[1], p[0]*cs); nor.push(nx,0,nz); });
    tris.forEach(t => {
      const A = all[t[0]], B = all[t[1]], C = all[t[2]];
      const ux = (B[0]-A[0])*sn, uy = B[1]-A[1], uz = (B[0]-A[0])*cs;
      const vx = (C[0]-A[0])*sn, vy = C[1]-A[1], vz = (C[0]-A[0])*cs;
      const cx = uy*vz-uz*vy, cz = ux*vy-uy*vx;
      if (cx*nx + cz*nz >= 0) idx.push(base+t[0], base+t[1], base+t[2]); else idx.push(base+t[0], base+t[2], base+t[1]);
    });
  });
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.Float32BufferAttribute(pos,3));
  geo.setAttribute('normal', new T.Float32BufferAttribute(nor,3));
  geo.setIndex(idx); return geo;
}
function mergeGeos(list){
  const pos=[], nor=[], idx=[]; let off = 0;
  list.forEach(g => {
    const p = g.attributes.position.array, n = g.attributes.normal.array, c = g.attributes.position.count;
    for (let i=0;i<p.length;i++){ pos.push(p[i]); nor.push(n[i]); }
    if (g.index) { const a = g.index.array; for (let i=0;i<a.length;i++) idx.push(a[i]+off); } else for (let i=0;i<c;i++) idx.push(i+off);
    off += c;
  });
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.Float32BufferAttribute(pos,3));
  geo.setAttribute('normal', new T.Float32BufferAttribute(nor,3));
  geo.setIndex(idx); return geo;
}
const pickables = [];
function solid(id, geo, mat, parent, o){
  o = o || {};
  if (!geo.attributes.normal) geo.computeVertexNormals();
  const m = new T.Mesh(geo, mat); parent.add(m);
  m.userData.part = id; if (o.spool) m.userData.spool = o.spool;
  if (o.pick !== false) pickables.push(m);
  return m;
}
// a turned part cut open by its layer's wedge (facing the reader); cf: how far the cut is open, 0..1
function cutRange(layer, cf){ const L = LAYER[layer]; return [CUT_C + (L[0] - CUT_C)*cf, CUT_C + (L[1] - CUT_C)*cf]; }
const shells = [];
// ---- windows in a skin (scripts/windows.py is the twin of these rules)
const WINDOWED = [];
function windowsOf(sh, loop){
  const K = Math.max(...sh.profile.map(p => p[0])), pts = [], idx = [];
  const list = sh.windows.map(w => { const o = w.outline, mid = k => (Math.min(...o.map(p => p[k])) + Math.max(...o.map(p => p[k])))/2, cs = mid(0), cp = mid(1), P = o.map(p => [p[0] - cs, (p[1] - cp)*D2R*K]);
    idx.push(new T.Vector4(pts.length, P.length, cs, cp*D2R)); P.forEach(p => pts.push(new T.Vector2(p[0], p[1]))); return {cs, cp:cp*D2R, P, s0:Math.min(...o.map(p => p[0])), s1:Math.max(...o.map(p => p[0]))}; });
  // the table: how far the middle of each little cell of the skin is from the nearest outline, less than 0 inside one
  const s0 = Math.min(...sh.profile.map(p => p[1])) - 0.01, s1 = Math.max(...sh.profile.map(p => p[1])) + 0.01, map = new T.Vector4(); let made = null;
  const table = () => { if (made) return made; const c = K/18, nx = Math.ceil((s1 - s0)/c), ny = Math.ceil(2*Math.PI*K/c), D = new Float32Array(nx*ny), dx = (s1 - s0)/nx, dy = 2*Math.PI*K/ny; map.set(s0, 1/(s1 - s0), Math.hypot(dx, dy)/2 + 1e-3, 0);
    for (let j=0;j<ny;j++) for (let i=0;i<nx;i++){ const s = s0 + (i + 0.5)*dx, ph = ((j + 0.5)/ny - 0.5)*2*Math.PI; let best = 1e6;
      list.forEach(w => { const x = s - w.cs, y = angDiff(ph, w.cp)*K; let d = 1e12, c = false; for (let a=0, b=w.P.length-1;a<w.P.length;b=a++){ const A = w.P[a], B = w.P[b], ex = B[0] - A[0], ey = B[1] - A[1], vx = x - A[0], vy = y - A[1], t = clamp((vx*ex + vy*ey)/(ex*ex + ey*ey), 0, 1);
          d = Math.min(d, (vx - ex*t)**2 + (vy - ey*t)**2); if ((A[1] > y) !== (B[1] > y) && x < A[0] + (y - A[1])*ex/ey) c = !c; } best = Math.min(best, (c ? -1 : 1)*Math.sqrt(d)); });
      D[j*nx + i] = best; }
    made = new T.DataTexture(D, nx, ny, T.RedFormat, T.FloatType); made.minFilter = made.magFilter = T.NearestFilter; made.wrapT = T.RepeatWrapping; made.needsUpdate = true; return made; };
  return {K, loop, list, pts, idx, table, map, box:list.map(w => new T.Vector2(Math.max(...w.P.map(p => Math.abs(p[0]))), Math.max(...w.P.map(p => Math.abs(p[1]))))), open:{value:new T.Vector3(0, K, 0.022*Math.max(K, EXTENT.R))}};
}
// is this place on the skin inside an opening, as far as it stands open now?
function inWindow(W, s, ph){ const f = W.open.value.x; if (f <= 0.002) return false;
  return W.list.some(w => { const x = (s - w.cs)/f, y = angDiff(ph, w.cp)*W.K/f; let c = false; for (let i=0, j=w.P.length-1;i<w.P.length;j=i++){ const a = w.P[i], b = w.P[j]; if ((a[1] > y) !== (b[1] > y) && x < a[0] + (y - a[1])*(b[0] - a[0])/(b[1] - a[1])) c = !c; } return c; }); }
// the skin's outer and inner radius at s
function wallPair(loop, s){ const r = []; loop.forEach((a, i) => { const b = loop[(i + 1) % loop.length]; if ((a[1] > s) !== (b[1] > s)) r.push(a[0] + (s - a[1])*(b[0] - a[0])/(b[1] - a[1])); }); r.sort((a, b) => b - a); return r.length > 1 ? r : [r[0] || W0, r[0] || W0]; }
const W0 = 1e-3;
// the wall's thickness, seen all round the opening
function rimGeo(W){
  const f = W.open.value.x, pos = [], idx = [];
  W.list.forEach(w => { const Q = [], turn = w.P.reduce((a, p, i) => { const q = w.P[(i + 1) % w.P.length]; return a + p[0]*q[1] - q[0]*p[1]; }, 0) > 0; w.P.forEach((a, i) => { const b = w.P[(i + 1) % w.P.length], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1])*f/(0.06*W.K))); for (let k=0;k<n;k++) Q.push([w.cs + (a[0] + (b[0] - a[0])*k/n)*f, w.cp + (a[1] + (b[1] - a[1])*k/n)*f/W.K]); });
    Q.forEach((a, i) => { const b = Q[(i + 1) % Q.length], ra = wallPair(W.loop, a[0]), rb = wallPair(W.loop, b[0]), o = pos.length/3; [[ra[0], a], [rb[0], b], [ra[1], a], [rb[1], b]].forEach(([r, q]) => pos.push(r*Math.sin(q[1]), q[0], r*Math.cos(q[1]))); if (turn) idx.push(o, o+2, o+1, o+1, o+2, o+3); else idx.push(o, o+1, o+2, o+1, o+3, o+2); }); });      // facing into the opening
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); return g;
}
function shell(id, loops, mats, matOf, o){
  o = o || {};
  const S = {id, loops, mats, matOf, ports:o.name && PORTS[o.name] || [], cut:-1, outer:!!o.outer, spool:o.spool, layer:o.layer || 'casing', segs:o.segs || 120, name:o.name, frill:o.frill};
  S.capped = (a, b) => { let L = S.loops; if (S.frill) L = [L[0].map((p, i) => { const q = S.frill.at[i], w = q ? S.frill.f(b) : 0; return q ? [p[0] + q[0]*w, p[1] + q[1]*w].concat(p.slice(2)) : p; })].concat(L.slice(1)); const g = capGeo(L, a, b, S.ports); return o.cap && o.cap.grain && L.length === 1 ? grained(g, L[0], S) : g; };
  S.mesh = new T.Mesh(new T.BufferGeometry(), mats); S.mesh.userData.part = id; if (o.spool) S.mesh.userData.spool = o.spool;
  S.mesh.userData.outer = S.outer; engine.add(S.mesh); pickables.push(S.mesh);
  if (S.outer && !MECH){ S.rim = new T.Mesh(S.mesh.geometry, rimMat); S.mesh.add(S.rim); }   // (a finned cylinder's rims, one behind another, would turn black)
  S.cap = new T.Mesh(new T.BufferGeometry(), capOf(id, o.cap)); S.look = o.cap; if (o.cap && o.cap.see){ S.cap.userData.noInk = true; S.cap.renderOrder = 2; } S.cap.userData.part = id; S.cap.userData.outer = S.outer; if (o.spool) S.cap.userData.spool = o.spool;
  S.mesh.add(S.cap); pickables.push(S.cap);
  S.inner = !!o.inner;
  if (o.windows){      // the skin stays whole; its windows open from their middles as the cutaway opens
    const W = S.win = o.windows; S.lensMats = o.lensMats; S.ra = S.rb = 0; S.mesh.geometry = revolveGeo(S.loops, 0, TAU, S.segs, matOf); if (S.rim) S.rim.geometry = S.mesh.geometry; WINDOWED.push(S);
    S.build = function(cf){ if (cf === S.cut) return; S.cut = cf; W.open.value.x = cf; S.cap.geometry.dispose(); S.cap.visible = cf > 0.002; S.cap.geometry = S.cap.visible ? rimGeo(W) : new T.BufferGeometry(); if (S.rim) S.rim.visible = !S.cap.visible; };
    shells.push(S); return S;
  }
  S.build = function(cf){
    const [a0, a1] = cutRange(S.layer, cf), cut = a1 - a0;
    if (S.ra !== undefined && Math.abs(a0 - S.ra) < 1e-4 && Math.abs(a1 - S.rb) < 1e-4) return;
    S.ra = a0; S.rb = a1; S.cut = cf;
    const open = cut > 0.002;
    const phi0 = open ? a1 : 0, dphi = open ? TAU - cut : TAU;
    const geo = revolveGeo(S.loops, phi0, dphi, Math.max(16, Math.ceil(S.segs*dphi/TAU)), matOf, S.frill);
    const old = S.mesh.geometry; S.mesh.geometry = geo; if (S.rim) S.rim.geometry = geo; old.dispose();
    S.cap.geometry.dispose(); S.cap.geometry = open ? S.capped(phi0, phi0+dphi) : new T.BufferGeometry();
    S.cap.visible = open;
  };
  shells.push(S); return S;
}
function angDiff(a, b){ let d = (a-b) % TAU; if (d > Math.PI) d -= TAU; if (d < -Math.PI) d += TAU; return d; }
// one blade at angle 0, with uv (u along the chord, v hub to tip) so the shader can light its leading edge.
// foil: an aerofoil thickness with a round nose and a thin trailing edge; hubF/tipF: root and tip follow walls
function bladeGeo(o){
  const nu = o.nu||4, nv = o.nv||2, pos = [], uvs = [], idx = [];
  function face(G, U, outF){
    const base = pos.length/3, nr = G.length, nc = G[0].length;
    for (let j=0;j<nr;j++) for (let i=0;i<nc;i++){ pos.push(G[j][i][0], G[j][i][1], G[j][i][2]); uvs.push(U[j][i][0], U[j][i][1]); }
    for (let j=0;j<nr-1;j++) for (let i=0;i<nc-1;i++){
      const a = base + j*nc + i, b = a+1, c = a+nc+1, d = a+nc;
      const A = G[j][i], B = G[j][i+1], C = G[j+1][i+1];
      const ux=B[0]-A[0], uy=B[1]-A[1], uz=B[2]-A[2], vx=C[0]-A[0], vy=C[1]-A[1], vz=C[2]-A[2];
      const nx = uy*vz-uz*vy, ny = uz*vx-ux*vz, nz = ux*vy-uy*vx, q = outF(i,j);
      if (nx*q[0]+ny*q[1]+nz*q[2] >= 0) idx.push(a,b,c, a,c,d); else idx.push(a,c,b, a,d,c);
    }
  }
  const Tg = [], Bg = [], Nn = [], Dd = [], Er = [], Us = [];
  for (let i=0;i<=nu;i++) Us.push(o.foil ? (1 - Math.cos(Math.PI*i/nu))/2 : i/nu);
  for (let j=0;j<=nv;j++){
    const v = j/nv, c = o.ch + (o.ct-o.ch)*v, b = o.bh + (o.bt-o.bh)*v;
    const sc = o.s + (o.sweep||0)*v, th = o.thh + (o.tht-o.thh)*v;
    const tr=[], br=[], nr_=[], dr=[], er_=[];
    for (let i=0;i<=nu;i++){
      const u = Us[i], d = (u-0.5)*c;
      const sAx = sc + d*Math.cos(b);
      const r = o.hubF ? o.hubF(sAx) + (o.tipF(sAx) - o.hubF(sAx))*v : o.rh + (o.rt-o.rh)*v;
      const arc = d*Math.sin(b) + (o.camber||0)*c*u*(1-u);
      const a = arc/r + (o.curve||0)*v, sa = Math.sin(a), ca = Math.cos(a);
      const n = [-ca*Math.cos(b), Math.sin(b), sa*Math.cos(b)];
      if (o.curve){      // a vane bent round from root to tip is as thick across its own line, not across the radius
        const g = o.hubF ? o.tipF(sAx) - o.hubF(sAx) : o.rt - o.rh, t = r*o.curve, l = Math.hypot(g, t), T1 = [(sa*g + ca*t)/l, 0, (ca*g - sa*t)/l], k = n[0]*T1[0] + n[2]*T1[2], q = Math.sqrt(1 - k*k);
        n[0] = (n[0] - k*T1[0])/q; n[1] /= q; n[2] = (n[2] - k*T1[2])/q;
      }
      const dd = [ca*Math.sin(b), Math.cos(b), -sa*Math.sin(b)];
      const tt = o.foil ? 0.5*th*Math.max(0.12, Math.sqrt(u)*(1-u)/0.385) : 0.5*th*Math.pow(Math.sin(Math.PI*(0.06+0.88*u)), 0.6);
      const p = [r*sa, sAx, r*ca];
      tr.push([p[0]+n[0]*tt, p[1]+n[1]*tt, p[2]+n[2]*tt]);
      br.push([p[0]-n[0]*tt, p[1]-n[1]*tt, p[2]-n[2]*tt]);
      nr_.push(n); dr.push(dd); er_.push([sa,0,ca]);
    }
    Tg.push(tr); Bg.push(br); Nn.push(nr_); Dd.push(dr); Er.push(er_);
  }
  const neg = v => [-v[0],-v[1],-v[2]];
  const UVg = Tg.map((row, j) => row.map((p, i) => [Us[i], j/nv]));
  face(Tg, UVg, (i,j) => Nn[j][i]);
  face(Bg, UVg, (i,j) => neg(Nn[j][i]));
  const side = x => [Tg.map((r, j) => [x, j/nv]), Tg.map((r, j) => [x, j/nv])];
  face([Tg.map(r=>r[0]), Bg.map(r=>r[0])], side(0), (i) => neg(Dd[i][0]));
  face([Tg.map(r=>r[nu]), Bg.map(r=>r[nu])], side(1), (i) => Dd[i][nu]);
  face([Tg[0], Bg[0]], [Us.map(u => [u, 0]), Us.map(u => [u, 0])], (i) => neg(Er[0][i]));
  face([Tg[nv], Bg[nv]], [Us.map(u => [u, 1]), Us.map(u => [u, 1])], (i) => Er[nv][i]);
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.Float32BufferAttribute(pos,3));
  geo.setAttribute('uv', new T.Float32BufferAttribute(uvs,2));
  geo.setIndex(idx); geo.computeVertexNormals();
  return geo;
}
const _m4 = new T.Matrix4();
function setAngles(m, list){
  list.forEach((a, i) => { _m4.makeRotationY(a); m.setMatrixAt(i, _m4); });
  m.count = list.length; m.instanceMatrix.needsUpdate = true; m.computeBoundingSphere();
}
function instRow(id, o, mat, parent, spool){
  const m = new T.InstancedMesh(bladeGeo(o), mat, o.n);
  m.userData.part = id; if (spool) m.userData.spool = spool; m.userData.s = o.s;
  m.userData.angles = []; for (let k=0;k<o.n;k++) m.userData.angles.push((o.phase||0) + k*TAU/o.n);
  setAngles(m, m.userData.angles);
  parent.add(m); pickables.push(m); return m;
}
function eLocal(r, s, ph){ return new T.Vector3(r*Math.sin(ph), s, r*Math.cos(ph)); }

/* ================= building the subject from its data =================
   Each part is a list of shapes from a fixed set of primitives: revolve (a closed profile turned about the axis,
   cut open by its layer), lathe (an open profile, whole, with a painted pattern), blades (rows of blades between
   two walls), array (small shapes repeated round the axis), tube, ring, box, cylinder, sphere, cone (single
   pieces), flame and spray (glowing effects). Rotating groups (spools) turn with a quantity of the motion model. */
const SPOOLS = {};
Object.keys(DATA.spools || {}).forEach(k => { const linked = MECH && DATA.spools[k].axis, g = linked ? MECH.group('spool ' + k) : new T.Group(); if (!linked) engine.add(g); SPOOLS[k] = Object.assign({group:g, angle:0, linked}, DATA.spools[k]); });
const NAMED = {};   // named shapes, for the lens: {shells, meshes, rows, arrays, glows}
const named = (n) => n ? (NAMED[n] || (NAMED[n] = {shells:[], meshes:[], rows:[], glows:[], arrays:[]})) : {shells:[], meshes:[], rows:[], glows:[], arrays:[]};
const vaneSets = [], glows = [], clipLayers = {};
// clip planes that open and close with a layer's wedge (for pieces that are not turned shapes)
const CUT_BOX = (DATA.cut || {}).boxes || {};      // boxes of space that are taken away: {lo, hi}, a side that is null is open
// the sides of such a box as planes that look away from it; it comes in from the front as the cutaway opens
function boxPlanes(b, cf){ const P = [], z = b.lo[2] === null ? 0 : b.lo[2] + (1.02*EXTENT.R - b.lo[2])*(1 - cf);
  [0, 1, 2].forEach(k => { const n = V3(+(k === 0), +(k === 1), +(k === 2)); if (b.lo[k] !== null) P.push(new T.Plane(n.clone().negate(), k === 2 ? z : b.lo[k])); if (b.hi[k] !== null) P.push(new T.Plane(n, -b.hi[k])); }); return P; }
const inBox = (b, p) => [p.x, p.y, p.z].every((v, k) => (b.lo[k] === null || v > b.lo[k]) && (b.hi[k] === null || v < b.hi[k]));
function clipFor(layer){
  if (!clipLayers[layer]) clipLayers[layer] = {planes:CUT_BOX[layer] ? boxPlanes(CUT_BOX[layer], 0) : [new T.Plane(), new T.Plane()], mats:[]};
  return clipLayers[layer];
}
function setClips(cf){
  engine.updateMatrixWorld(true);
  Object.keys(clipLayers).forEach(k => { if (CUT_BOX[k]){ const P = boxPlanes(CUT_BOX[k], cf); clipLayers[k].planes.forEach((p, i) => p.copy(P[i]).applyMatrix4(engine.matrixWorld)); return; }
    const [a0, a1] = cutRange(k, cf), C = clipLayers[k].planes;
    C[0].set(new T.Vector3(-Math.cos(a0), 0, Math.sin(a0)), 0).applyMatrix4(engine.matrixWorld);
    C[1].set(new T.Vector3(Math.cos(a1), 0, -Math.sin(a1)), 0).applyMatrix4(engine.matrixWorld); });
}
const outerParts = new Set();
// the face colours of a profile: ranges [loop, first segment, last segment, material index] in authored order
function matOfFaces(sh, loops, authored){
  const R = sh.faces || [];
  if (!R.length) return null;
  const maps = authored.map((a, li) => { const n = a.length, rev = loops[li][0] !== a[0];
    const out = new Array(n).fill(0); R.forEach(([L, i0, i1, m]) => { if (L !== li) return; for (let j=i0;j<=i1;j++) out[rev ? ((n - 2 - j) % n + n) % n : j] = m; }); return out; });
  return (i, li) => maps[li][i];
}
/* ---------------- see-through materials: glass, clear plastic, liquids ----------------
   Truly transparent, tinted, brighter at grazing angles (a rim), never writing depth so what is inside shows; no ink
   inside them, only their own rim. They answer the same emphasis and cutaway controls as the metal shader. */
const CLEAR_VS = `varying vec3 vN; varying vec3 vV; varying vec3 vL;
#include <clipping_planes_pars_vertex>
void main(){ vL = position; vec4 mvPosition = modelViewMatrix*vec4(position, 1.0); vN = normalize(normalMatrix*normal); vV = normalize(-mvPosition.xyz);
  gl_Position = projectionMatrix*mvPosition;
  #include <clipping_planes_vertex>
}`;
const CLEAR_FS = `uniform vec3 color; uniform float opacity; uniform float body; uniform float rim; uniform vec3 paper; uniform float quiet; uniform vec4 ink;
uniform float turn; uniform float stripes; uniform float way;
varying vec3 vN; varying vec3 vV; varying vec3 vL;
#include <clipping_planes_pars_fragment>
void main(){
  #include <clipping_planes_fragment>
  vec3 n = normalize(vN); if (!gl_FrontFacing) n = -n;
  float f = 1.0 - abs(dot(n, normalize(vV)));
  float lit = 0.55 + 0.45*clamp(dot(n, normalize(vec3(-0.5, 0.7, 0.6))), 0.0, 1.0);
  vec3 col = color*(0.82 + 0.3*lit);
  col = mix(col, vec3(1.0), smoothstep(0.55, 0.98, f)*rim);
  float a = body + (1.0 - body)*smoothstep(0.35, 0.97, f)*rim;
  // a turning liquid shows soft stripes that travel round with it
  if (stripes > 0.0){ float an = atan(vL.x, vL.z); col = mix(col, col*1.18 + 0.05, stripes*smoothstep(0.55, 1.0, sin(an*5.0*way - turn + length(vL.xz)*1.7))); }
  col = mix(col, paper, quiet*0.85);
  gl_FragColor = vec4(col, clamp(a*opacity*(1.0 - 0.6*quiet), 0.0, 1.0));
  #include <colorspace_fragment>
}`;
function clearMat(id, o){
  const u = {color:{value:new T.Color(o.c)}, opacity:{value:1}, body:{value:o.body}, rim:{value:o.rim ?? 1}, paper:{value:PAPER}, quiet:{value:0},
    ink:{value:new T.Vector4(0, 0, 0, 0)}, turn:{value:0}, stripes:{value:o.stripes || 0}, way:{value:o.way || 1}};
  const m = new T.ShaderMaterial({uniforms:u, vertexShader:CLEAR_VS, fragmentShader:CLEAR_FS, transparent:true, side:T.DoubleSide, clipping:true});
  m.color = u.color.value; m.userData.clear = true;
  Object.defineProperty(m, 'opacity', {get(){ return u.opacity.value; }, set(v){ u.opacity.value = v; }, configurable:true});
  Object.defineProperty(m, 'depthWrite', {get(){ return false; }, set(v){}, configurable:true});   // always see through
  Object.defineProperty(m, 'transparent', {get(){ return true; }, set(v){}, configurable:true});
  if (id) P(id).mats.push(m);
  return m;
}
// what liquids look like: tint, how much the body hides what is behind it, and the colour of its specks
const LIQUIDS = {water:{c:'#9fd2f5', body:0.32, speck:'#ffffff'}, milk:{c:'#f7f2e8', body:0.9, speck:'#ffffff'}, juice:{c:'#ffb340', body:0.78, speck:'#ffe08a'},
  smoothie:{c:'#ee6f86', body:0.84, speck:'#ffd0da'}, soup:{c:'#e0913f', body:0.88, speck:'#ffd28a'}, oil:{c:'#f4cf55', body:0.6, speck:'#fff2b0'}, petrol:{c:'#f7e08c', body:0.36, speck:'#fffbe6'},
  coffee:{c:'#8a5632', body:0.9, speck:'#d9a777'}, blood:{c:'#cf3a30', body:0.85, speck:'#f29a8e'}, 'blood-blue':{c:'#4f76c6', body:0.85, speck:'#a9c0ee'}, lava:{c:'#ff7f22', body:0.9, speck:'#ffdc62'}, none:null};
const PIECES = {ice:{c:['#e8f6ff', '#cfeaff'], clear:true}, fruit:{c:['#ff8a3d', '#ffd23f', '#e2453c', '#7cc35b']}, berries:{c:['#7a3cc7', '#c2304a', '#4a2c8f']},
  beans:{c:['#6b3f22', '#8a5530']}, grains:{c:['#f1dfb2', '#e3c98d']}, nuts:{c:['#c58b4f', '#a86f3a']}};
const CONTENTS = [];
// a bubble as a book draws one: white, with a blue-grey rim
function bubbleMat(){
  return new T.ShaderMaterial({uniforms:{}, transparent:true, depthWrite:false, clipping:true,
    vertexShader:`varying vec3 vN; varying vec3 vV;
#include <clipping_planes_pars_vertex>
void main(){ vec4 p = vec4(position, 1.0);
#ifdef USE_INSTANCING
  p = instanceMatrix*p; vec3 nn = mat3(instanceMatrix)*normal;
#else
  vec3 nn = normal;
#endif
  vec4 mvPosition = modelViewMatrix*p; vN = normalize(normalMatrix*nn); vV = normalize(-mvPosition.xyz); gl_Position = projectionMatrix*mvPosition;
#include <clipping_planes_vertex>
}`,
    fragmentShader:`varying vec3 vN; varying vec3 vV;
#include <clipping_planes_pars_fragment>
void main(){
#include <clipping_planes_fragment>
  float f = 1.0 - abs(dot(normalize(vN), normalize(vV)));
  vec3 c = mix(vec3(0.97, 0.99, 1.0), vec3(0.30, 0.52, 0.70), smoothstep(0.45, 0.92, f));
  gl_FragColor = vec4(c, 0.92); }`});
}
function makeContents(part, sh, N){
  const id = part.id, Lq = LIQUIDS[sh.liquid || 'water'], wall = s => wallAt(sh.wall, s) - (sh.gap ?? 0.02*EXTENT.R);
  const levelOf = () => typeof sh.level === 'number' ? sh.level : sh.level.from + (sh.level.to - sh.level.from)*clamp(Q[sh.level.by] || 0, 0, 1);
  const topMax = typeof sh.level === 'number' ? sh.level : Math.max(sh.level.from, sh.level.to);
  const C = sh.layer ? clipFor(sh.layer) : null, clipOf = m => { if (C){ m.clippingPlanes = C.planes; m.clipIntersection = true; C.mats.push(m); } return m; };
  const NS = 56, NK = 14, NR = 10, s0 = sh.from, out = {sh, id, items:[]};
  const strength = () => clamp(Math.abs(Q[sh.by] || 0), 0, 1);
  const MV = [].concat(sh.motion || 'still'), hasV = MV.includes('vortex'), hasC = MV.includes('circulate'), hasB = MV.includes('boil');
  const bubbleQ = () => hasB ? clamp(Math.abs(Q[sh.bubbles || sh.by] || 0), 0, 1) : 0, warmQ = () => sh.warm ? clamp(Q[sh.warm] || 0, 0, 1) : 0;
  // the way it is stirred: with what stirs it (the build says when that goes toward falling phi), and back when that runs backwards
  const way = sh.way || 1, back = () => { const q = QDEF[sh.by]; return (q && q.type === 'abs' ? Q[q.of] : Q[sh.by]) < 0 ? -1 : 1; };
  const WARM = new T.Color('#ff9466'), topS = (WALLS[sh.wall] || [[topMax, 0]]).reduce((a, p) => Math.max(a, p[0]), topMax);
  out.MV = MV; out.bubbleQ = bubbleQ; out.warmQ = warmQ;
  let turn = 0;
  if (Lq){
    // the body: rings up the wall from the bottom to the surface; its top ring follows the surface's edge
    const pos = new Float32Array((NK + 1)*(NS + 1)*3 + (NS + 2)*3), idx = [];
    const body = new T.BufferGeometry(); body.setAttribute('position', new T.BufferAttribute(pos, 3));
    for (let k=0;k<NK;k++) for (let i=0;i<NS;i++){ const a = k*(NS+1) + i, b = a + 1, c = a + NS + 2, d = a + NS + 1; idx.push(a, b, c, a, c, d); }
    const cb = (NK + 1)*(NS + 1); for (let i=0;i<NS;i++) idx.push(cb, cb + 2 + i, cb + 1 + i);
    body.setIndex(idx);
    const mBody = clipOf(clearMat(id, {c:Lq.c, body:Lq.body, rim:0.8, way}));
    const meshB = new T.Mesh(body, mBody); meshB.renderOrder = 1; meshB.userData.part = id; meshB.userData.noInk = true; engine.add(meshB); pickables.push(meshB); N.meshes.push(meshB);
    // the surface: a disc that dips into a vortex in the middle when stirred
    const spos = new Float32Array((NR*NS + 1)*3), sidx = [];
    for (let k=0;k<NR-1;k++) for (let i=0;i<NS;i++){ const a = 1 + k*NS + i, b = 1 + k*NS + (i + 1)%NS, c = 1 + (k + 1)*NS + (i + 1)%NS, d = 1 + (k + 1)*NS + i; sidx.push(a, c, b, a, d, c); }
    for (let i=0;i<NS;i++) sidx.push(0, 1 + (i + 1)%NS, 1 + i);
    const surf = new T.BufferGeometry(); surf.setAttribute('position', new T.BufferAttribute(spos, 3)); surf.setIndex(sidx);
    const mSurf = clipOf(clearMat(id, {c:Lq.c, body:Math.min(0.95, Lq.body + 0.25), rim:0.6, stripes:0.5, way}));
    const meshS = new T.Mesh(surf, mSurf); meshS.renderOrder = 1; meshS.userData.part = id; meshS.userData.noInk = true; engine.add(meshS); N.meshes.push(meshS);
    const baseB = mBody.uniforms.color.value.clone(), baseS = mSurf.uniforms.color.value.clone();
    out.shape = (dt) => {
      // only a stirred vortex dips the surface; boiling roughens it; circulation leaves it flat
      const lv = levelOf(), st = strength(), deep = hasV ? st*0.45*(lv - s0) : 0, R0 = wall(lv), w = warmQ();
      if (sh.warm){ mBody.uniforms.color.value.copy(baseB).lerp(WARM, 0.62*w); mSurf.uniforms.color.value.copy(baseS).lerp(WARM, 0.62*w); }
      turn += dt*st*7*back(); mSurf.uniforms.turn.value = turn; mBody.uniforms.turn.value = turn;
      for (let k=0;k<=NK;k++){ const s = s0 + (lv + deep*0.5 - s0)*k/NK, r = wall(Math.min(s, lv));
        for (let i=0;i<=NS;i++){ const a = i/NS*TAU, j = (k*(NS + 1) + i)*3; pos[j] = r*Math.sin(a); pos[j+1] = s; pos[j+2] = r*Math.cos(a); } }
      pos[cb*3] = 0; pos[cb*3+1] = s0; pos[cb*3+2] = 0;
      for (let i=0;i<=NS;i++){ const a = i/NS*TAU, j = (cb + 1 + i)*3, r = wall(s0); if (j + 2 < pos.length){ pos[j] = r*Math.sin(a); pos[j+1] = s0; pos[j+2] = r*Math.cos(a); } }
      body.attributes.position.needsUpdate = true; body.computeVertexNormals(); body.computeBoundingSphere();
      const bob = bubbleQ();
      spos[0] = 0; spos[1] = lv - deep*0.5; spos[2] = 0;
      for (let k=0;k<NR;k++){ const f = (k + 1)/NR, r = R0*f;
        for (let i=0;i<NS;i++){ const a = i/NS*TAU, j = (1 + k*NS + i)*3, wob = bob*0.022*(lv - s0)*(Math.sin(a*7 + turn*3 + f*9)*0.6 + Math.sin(a*13 - turn*5 + f*17)*0.4)*f;
          spos[j] = r*Math.sin(a); spos[j+1] = lv + deep*(f*f - 0.5) + wob; spos[j+2] = r*Math.cos(a); } }
      surf.attributes.position.needsUpdate = true; surf.computeVertexNormals(); surf.computeBoundingSphere();
    };
  }
  // moving bits: specks in the liquid show its motion; pieces (ice, fruit) are carried and get smaller as they are chopped
  const bits = (n, geo, mat, kind) => {
    const m = new T.InstancedMesh(geo, mat, n); m.userData.part = id; m.frustumCulled = false; if (kind === 'speck') m.userData.noInk = true;
    m.renderOrder = kind === 'speck' ? 1 : 0; engine.add(m);
    const P0 = []; let seed = 7 + n*13; const rnd = () => { seed = (seed*16807) % 2147483647; return seed/2147483647; };
    for (let i=0;i<n;i++) P0.push({a:rnd()*TAU, u:rnd(), h:rnd(), sz:0.7 + 0.6*rnd(), spin:rnd()*TAU});
    m.userData.lensMatrix = new T.InstancedBufferAttribute(new Float32Array(n*16), 16); m.userData.lensMatrix.setUsage(T.DynamicDrawUsage);
    (N.live || (N.live = [])).push(m); return {m, P0, kind};
  };
  if (Lq && (hasV || hasC)){   // specks carried by the stirring or the circulation
    const g = new T.SphereGeometry(1, 6, 4), mat = clipOf(new T.MeshBasicMaterial({color:new T.Color(Lq.speck), transparent:true, opacity:0.75, depthWrite:false}));
    out.items.push(bits(60, g, mat, 'speck'));
  }
  if (hasB){   // bubbles form on the heated bottom, rise and grow; steam gathers above the surface
    const g = new T.SphereGeometry(1, 12, 8), mat = clipOf(bubbleMat());
    out.items.push(bits(48, g, mat, 'bubble'));
    const gs = new T.SphereGeometry(1, 10, 7), ms = clipOf(new T.MeshBasicMaterial({color:0xffffff, transparent:true, opacity:0.32, depthWrite:false}));
    if (topS > topMax + 0.05*EXTENT.R) out.items.push(bits(12, gs, ms, 'steam'));
  }
  if (sh.pieces){
    const pk = PIECES[sh.pieces.kind] || PIECES.fruit, g = new T.IcosahedronGeometry(1, 0);
    const mat = clipOf(pk.clear ? new T.MeshLambertMaterial({color:0xffffff, transparent:true, opacity:0.75}) : new T.MeshLambertMaterial({color:0xffffff}));
    const B = bits(sh.pieces.count || 24, g, mat, 'piece'); const col = new T.Color();
    for (let i=0;i<B.m.count;i++){ col.set(pk.c[i % pk.c.length]); B.m.setColorAt(i, col); }
    B.m.instanceColor.needsUpdate = true; out.items.push(B);
  }
  const M4 = new T.Matrix4(), Qt = new T.Quaternion(), V = new T.Vector3(), Sc = new T.Vector3(), E = new T.Euler();
  out.update = (dt) => {
    if (out.shape) out.shape(dt);
    const lv = levelOf(), st = strength(), H = Math.max(lv - s0, 1e-3), chop = sh.pieces && sh.pieces.chop ? clamp(Q[sh.pieces.chop] || 0, 0, 1) : 0;
    out.items.forEach(B => {
      B.P0.forEach((p, i) => {
        let r, y; const Rw = wall(s0 + H*0.5);
        if (B.kind === 'bubble'){
          const bq = bubbleQ(); p.h += dt*(0.22 + 0.8*bq); if (p.h > 1){ p.h = 0; p.u = (p.u + 0.618) % 1; p.a = (p.a + 2.4) % TAU; }
          r = 0.12 + 0.72*p.u + 0.03*Math.sin(p.h*14 + i); y = 0.02 + 0.95*p.h; p.a += dt*0.3;
          if (i/B.P0.length > bq) y = -1;   // fewer bubbles while it only simmers
        } else if (B.kind === 'steam'){
          const bq = bubbleQ(); p.h += dt*(0.12 + 0.3*bq); if (p.h > 1){ p.h = 0; p.a = (p.a + 2.4) % TAU; }
          r = 0.1 + 0.6*p.u; y = 1.02 + (topS - lv)/H*0.9*p.h; if (bq < 0.3 || i/B.P0.length > bq) y = -1;
        } else if (hasC || hasV){
          // up the wall and down the middle (or the reverse), turning round the axis as it goes
          p.h = (p.h + dt*st*0.35*(sh.reverse ? -1 : 1) + 1) % 1; const t = p.h*4, side = Math.floor(t), q = t - side;
          const ri = 0.18 + 0.1*p.u, ro = 0.78 + 0.12*p.u, lo = 0.08, hi = 0.86;
          if (side === 0){ r = ri + (ro - ri)*q; y = lo; } else if (side === 1){ r = ro; y = lo + (hi - lo)*q; } else if (side === 2){ r = ro - (ro - ri)*q; y = hi; } else { r = ri; y = hi - (hi - lo)*q; }
          if (hasV && !hasC){ r = 0.25 + 0.6*p.u; y = 0.1 + 0.75*((p.h*0.3 + p.u*0.7) % 1); }
          p.a += dt*st*way*back()*(hasV ? 6.0 - 3.0*r : 0.6);   // a vortex swirls round; circulation alone mostly rises and sinks
        } else { p.a += dt*0.05; r = 0.2 + 0.65*p.u; y = B.kind === 'piece' ? 0.06 + 0.25*p.h : 0.1 + 0.8*p.h; }
        const hidden = y < 0, s = B.kind === 'steam' ? s0 + H*y : s0 + H*Math.min(Math.max(y, 0), 0.97), rr = (B.kind === 'steam' ? wall(Math.min(s, topS)) : wall(s))*r;
        const size = hidden ? 0 : B.kind === 'speck' ? 0.008*EXTENT.R*(0.6 + st) : B.kind === 'bubble' ? 0.014*EXTENT.R*(0.5 + 1.4*y) : B.kind === 'steam' ? 0.03*EXTENT.R*(0.6 + 1.2*p.h)
          : (sh.pieces.size || 0.12*Rw)*p.sz*(1 - 0.78*chop);
        V.set(rr*Math.sin(p.a), s, rr*Math.cos(p.a)); p.spin += dt*st*3; E.set(p.spin, p.spin*0.7, p.a); Qt.setFromEuler(E);
        const round = B.kind !== 'piece';
        Sc.set(size, size*(round ? 1 : 0.8), size*(round ? 1 : 0.9)); M4.compose(V, Qt, Sc); B.m.setMatrixAt(i, M4);
        Sc.multiplyScalar(B.kind === 'speck' ? 1.4 : B.kind === 'bubble' ? 1.6 : B.kind === 'steam' ? 1.2 : 1.7); M4.compose(V, Qt, Sc); M4.toArray(B.m.userData.lensMatrix.array, i*16);
      });
      B.m.instanceMatrix.needsUpdate = true; B.m.userData.lensMatrix.needsUpdate = true;
      B.m.visible = B.kind === 'piece' || (B.kind === 'speck' ? st > 0.02 : bubbleQ() > 0.02);
    });
  };
  CONTENTS.push(out);
}
function updateContents(dt){ CONTENTS.forEach(c => c.update(dt)); }

/* ---------------- more small primitives ---------------- */
// a blade outline (root to tip along x, across along z), extruded to its thickness along y
function knifeGeo(root, tip, chord, th){
  const sp = new T.Shape([new T.Vector2(root, -chord/2), new T.Vector2(root + (tip - root)*0.62, -chord*0.42), new T.Vector2(tip, -chord*0.08),
    new T.Vector2(tip, chord*0.02), new T.Vector2(root + (tip - root)*0.7, chord*0.36), new T.Vector2(root, chord/2)]);
  const g = new T.ExtrudeGeometry(sp, {depth:th, bevelEnabled:false}); g.translate(0, 0, -th/2); g.rotateX(Math.PI/2); return g;
}
// a toothed or lobed ring across the axis (a drive coupling): teeth round the outside, a hole in the middle
function toothedGeo(sh){
  const n = sh.teeth, R = sh.r, d = sh.depth, pts = [];
  for (let i=0;i<n*8;i++){ const a = i/(n*8)*TAU, ph = (i % 8)/8;
    const rr = sh.lobed ? R - d*(0.5 - 0.5*Math.cos(ph*TAU)) : R - (ph < 0.25 || ph >= 0.75 ? 0 : d);
    pts.push(new T.Vector2(rr*Math.cos(a), rr*Math.sin(a))); }
  const shp = new T.Shape(pts);
  if (sh.inner) { const h = new T.Path(); h.absarc(0, 0, sh.inner, 0, TAU, true); shp.holes.push(h); }
  const g = new T.ExtrudeGeometry(shp, {depth:sh.thickness, bevelEnabled:false, curveSegments:24});
  g.rotateX(-Math.PI/2); g.translate(0, sh.s - sh.thickness/2, 0); return g;
}
// a knob with grip notches round its side (along y), and a pointer ridge on top
function knobGeo(sh){
  const n = sh.notches || 0, R = sh.radius, L = sh.length, pts = [];
  for (let i=0;i<Math.max(48, n*8);i++){ const a = i/Math.max(48, n*8)*TAU, k = n ? Math.max(0, Math.cos(a*n)) : 0; pts.push(new T.Vector2(R*(1 - 0.07*Math.pow(k, 6))*Math.cos(a), R*(1 - 0.07*Math.pow(k, 6))*Math.sin(a))); }
  const g = new T.ExtrudeGeometry(new T.Shape(pts), {depth:L, bevelEnabled:true, bevelThickness:L*0.08, bevelSize:R*0.06, bevelSegments:2, curveSegments:32});
  g.rotateX(-Math.PI/2); g.translate(0, -L/2, 0);
  if (sh.pointer !== false){ const p = new T.BoxGeometry(R*0.16, L*0.12, R*0.8); p.translate(0, L/2 + L*0.05, R*0.42); return mergeGeos([g, p]); }
  return g;
}
// a spout or pouring lip: half a short tube, open on top, wide at the rim it grows from and narrower at its lip, seen from both sides
function spoutGeo(sh){ const g = new T.CylinderGeometry(sh.width*0.3, sh.width/2, sh.length, 20, 1, true, -Math.PI/2, Math.PI); return mergeGeos([g, turnedOver(g)]); }
// a handle that follows a path (a C-shaped jar handle): an oval section swept along a smooth line
function handleGeo(sh){
  const curve = new T.CatmullRomCurve3(sh.path.map(p => eLocal(radius(p[0], p[1]), p[1], (p[2] ?? 0)*D2R)), false, 'centripetal');
  const n = Math.max(32, sh.path.length*12), m = 16, fr = curve.computeFrenetFrames(n, false), pos = [], idx = [];
  const w = sh.width/2, h = (sh.depth ?? sh.width)/2;
  for (let i=0;i<=n;i++){ const c = curve.getPointAt(i/n), N = fr.normals[i], B = fr.binormals[i];
    for (let j=0;j<=m;j++){ const a = j/m*TAU, x = Math.cos(a)*w, y = Math.sin(a)*h; pos.push(c.x + N.x*x + B.x*y, c.y + N.y*x + B.y*y, c.z + N.z*x + B.z*y); } }
  for (let i=0;i<n;i++) for (let j=0;j<m;j++){ const a = i*(m+1) + j, b = a + m + 1; idx.push(a, b, a + 1, b, b + 1, a + 1); }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); return g;
}

// faces that only a reader who has gone close and turned the machine can look at: where a handle ends (it may
// stand on glass). They are there while the reader inspects, so the page itself is drawn as if there were none
const INNER = [];
function inner(src, geo){ const m = new T.Mesh(geo, src.material); m.userData.part = src.userData.part; m.visible = false; src.parent.add(m); INNER.push([m, src]); return src; }
function handleEnds(g){
  const p = g.attributes.position, row = 17, pos = [], idx = [];
  [0, p.count - row].forEach(o => [0, 1].forEach(side => { const b = pos.length/3; for (let i=0;i<row-1;i++) pos.push(p.getX(o + i), p.getY(o + i), p.getZ(o + i)); for (let i=1;i<row-2;i++) idx.push(b, b + (side ? i : i + 1), b + (side ? i + 1 : i)); }));
  const e = new T.BufferGeometry(); e.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); e.setIndex(idx); e.computeVertexNormals(); return e;
}
function turnedOver(g){ const e = g.clone(), x = e.index.array, n = e.attributes.normal.array; for (let i=0;i<x.length;i+=3){ const t = x[i+1]; x[i+1] = x[i+2]; x[i+2] = t; } for (let i=0;i<n.length;i++) n[i] = -n[i]; return e; }

// a pipe or wire closed at both ends: nothing on the page can be looked into and found empty
function capped(g, curve, sides){
  const p = g.attributes.position, row = sides + 1, last = p.count - row, pos = [], idx = []; const disc = (o, c, flip) => { const b = pos.length/3; pos.push(c.x, c.y, c.z); for (let i=0;i<row;i++) pos.push(p.getX(o + i), p.getY(o + i), p.getZ(o + i)); for (let i=0;i<sides;i++) idx.push(b, ...(flip ? [b + 2 + i, b + 1 + i] : [b + 1 + i, b + 2 + i])); };
  disc(0, curve.getPoint(0), true); disc(last, curve.getPoint(1), false); const e = new T.BufferGeometry(); e.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); e.setIndex(idx); e.computeVertexNormals(); return mergeGeos([g, e]);
}
/* ---------------- section faces of a machine cut flat ----------------
   A machine with links is cut open by one plane through its main axis. Every solid the plane passes through gets its true
   section face, lying in the cut: a plate shows its own outline, a turned piece its profile, a bored pipe its two walls.
   A block is open where a pipe, a seat or a bush is let into it (its `voids`: [from, to, radius, flat ends] in its frame). */
const SECT = MECH && Math.abs(MECH.half[1] - MECH.half[0] - 180) < 0.01 ? (function(){
  const n = eLocal(1, 0, (MECH.half[0] + 90)*D2R), lift = 0.012, faces = [];
  const inlays = [];      // what is let into blocks: rings first, then pipes
  DATA.parts.forEach(p => (p.shapes || []).forEach(sh => { if (!sh.clip) return; const key = MECH.keyOf(sh); if (MECH.moves(key)) return; const M = key ? MECH.pose(key, 0) : new T.Matrix4();
    if (sh.type === 'revolve' && sh.whole && Math.min(...sh.profile.map(q => q[0])) > 1e-6){ const s = sh.profile.map(q => q[1]); inlays.push({sh, rank:1, seg:[[V3(0, Math.min(...s), 0).applyMatrix4(M), V3(0, Math.max(...s), 0).applyMatrix4(M), Math.max(...sh.profile.map(q => q[0])), 1]]}); }
    if (sh.type === 'tube' && sh.bore){ const c = pathCurve(sh), k = 14, P = []; for (let i=0;i<=k;i++) P.push(c.getPointAt(i/k).applyMatrix4(M)); inlays.push({sh, rank:2, seg:P.slice(1).map((q, i) => [P[i], q, sh.radius, 0])}); } }));
  const VS = 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix*modelViewMatrix*vec4(position, 1.0); }';
  const FS = 'uniform vec3 color; uniform float opacity; varying vec3 vP; uniform vec4 voidA[VOIDS]; uniform vec4 voidB[VOIDS];' + VOID_GLSL + 'void main(){ if (inVoid(vP)) discard; gl_FragColor = vec4(color, opacity);\n#include <colorspace_fragment>\n}';
  function material(id, voids, sh){
    const m0 = capOf(id, capLook(sh, id)); if (!voids.length) return m0;
    const A = voids.map(v => new T.Vector4(v[0].x, v[0].y, v[0].z, v[2])), B = voids.map(v => new T.Vector4(v[1].x, v[1].y, v[1].z, v[3])), u = {color:{value:m0.color}, opacity:{value:1}, voidA:{value:A}, voidB:{value:B}};
    const m = new T.ShaderMaterial({uniforms:u, defines:{VOIDS:voids.length}, vertexShader:VS, fragmentShader:FS, transparent:true, side:T.DoubleSide, polygonOffset:true, polygonOffsetFactor:1, polygonOffsetUnits:1});
    Object.defineProperty(m, 'opacity', {get:() => m0.opacity, set(v){}, configurable:true}); m.onBeforeRender = () => { u.opacity.value = m0.opacity; }; m.userData.voids = {A, B}; m.userData.cutFace = true; return m;
  }
  // the section face(s) of one shape, in the frame of the body it is fixed to
  function geometry(sh, M){
    const I = M.clone().invert(), nL = n.clone().applyMatrix4(I.clone().setPosition(0, 0, 0)), p0 = V3(0, 0, 0).applyMatrix4(I), up = nL.clone().multiplyScalar(lift), list = [];
    if (sh.type === 'plate' && sh.plane === 'cross' && Math.abs(nL.y) > 0.999 && Math.abs(p0.y - sh.s) < sh.thickness/2){
      const shp = new T.Shape(sh.outline.map(p => new T.Vector2(p[0], p[1]))); (sh.holes || []).forEach(h => shp.holes.push(new T.Path(h.map(p => new T.Vector2(p[0], p[1])))));
      const g = new T.ShapeGeometry(shp), ph = (sh.phi || 0)*D2R, c = Math.cos(ph), s = Math.sin(ph); g.applyMatrix4(new T.Matrix4().set(c, s, 0, 0,  0, 0, 1, p0.y,  -s, c, 0, 0,  0, 0, 0, 1)); list.push(g);
    } else if (sh.type === 'revolve' && Math.abs(nL.y) < 1e-3 && Math.abs(nL.dot(p0)) < 1e-3){
      const u = V3(0, 1, 0).cross(nL), a = Math.atan2(u.x, u.z), L = orient(sh.profile, true); [[a, 1], [a + Math.PI, -1]].forEach(([q, sg]) => list.push(faceGeo(L, q, sg)));
    } else if (sh.type === 'cylinder' && sh.axis === 'radial' && !sh.tilt && Math.abs(eLocal(1, 0, (sh.at[2] || 0)*D2R).dot(nL)) > 0.999){
      const c = eLocal(radius(sh.at[0], sh.at[1]), sh.at[1], (sh.at[2] || 0)*D2R), d = nL.dot(p0.clone().sub(c)); if (Math.abs(d) < sh.length/2){ const g = new T.CircleGeometry(sh.radius, 40); g.applyMatrix4(new T.Matrix4().makeRotationFromQuaternion(new T.Quaternion().setFromUnitVectors(V3(0, 0, 1), nL)).setPosition(c.addScaledVector(nL, d))); list.push(g); }
    } else if (sh.type === 'tube' && sh.bore){
      const c = pathCurve(sh), k = sh.segments || 60, pos = [], idx = []; for (let i=0;i<=k;i++){ const q = c.getPointAt(i/k), t = c.getTangentAt(i/k), b = t.clone().cross(nL).normalize(); if (Math.abs(nL.dot(q.clone().sub(p0))) > 1e-3) return []; [-sh.radius, -sh.bore, sh.bore, sh.radius].forEach(r => pos.push(q.x + b.x*r, q.y + b.y*r, q.z + b.z*r)); }
      for (let i=0;i<k;i++) [0, 2].forEach(o => { const a = 4*i + o; idx.push(a, a+1, a+4, a+1, a+5, a+4); });
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); list.push(g);
    }
    list.forEach(g => g.translate(up.x, up.y, up.z)); return list;
  }
  return {
    faces,
    add(id, sh, parent, N){
      const key = MECH.keyOf(sh), M = key ? MECH.pose(key, MECH.start) : new T.Matrix4(), I = M.clone().invert(), rank = (inlays.find(q => q.sh === sh) || {rank:3}).rank;
      const voids = MECH.moves(key) ? [] : [].concat(...inlays.filter(q => q.rank < rank).map(q => q.seg.map(v => [v[0].clone().applyMatrix4(I), v[1].clone().applyMatrix4(I), v[2], v[3]])));
      geometry(sh, M).forEach(g => { const o = new T.Mesh(g, material(id, voids, sh)); if (!voids.length) o.userData.both = true; o.userData.part = id; o.userData.outer = !MECH.moves(key); parent.add(o); pickables.push(o); N.meshes.push(o); faces.push(o); });
    },
    show(cf){ faces.forEach(o => { o.visible = cf > 0.995; }); }
  };
})() : null;
// the middle line of a pipe, from its points
function pathCurve(sh){ const p = sh.path.map(pointOf); for (let i=1;i<p.length;i++){ while (p[i][2] - p[i-1][2] > 180) p[i][2] -= 360; while (p[i][2] - p[i-1][2] < -180) p[i][2] += 360; } return new T.CatmullRomCurve3(p.map(q => eLocal(q[0], q[1], q[2]*D2R)), false, 'centripetal'); }
function V3(x, y, z){ return new T.Vector3(x, y, z); }
// round walls of a plate look round: neighbouring faces that meet at a slight angle share their shading
function smoothed(g, deg){
  const p = g.attributes.position, n = p.count, F = [], at = new Map(), key = i => Math.round(p.getX(i)*2e3) + ',' + Math.round(p.getY(i)*2e3) + ',' + Math.round(p.getZ(i)*2e3), a = V3(), b = V3(), c = V3(), out = new Float32Array(n*3), lim = Math.cos(deg*D2R);
  for (let i=0;i<n;i+=3){ a.fromBufferAttribute(p, i); b.fromBufferAttribute(p, i+1); c.fromBufferAttribute(p, i+2); const N = b.clone().sub(a).cross(c.clone().sub(a)); F.push([N, N.clone().normalize()]); for (let k=0;k<3;k++){ const q = key(i+k); if (!at.has(q)) at.set(q, []); at.get(q).push(i/3); } }
  for (let i=0;i<n;i++){ const f = F[(i - i % 3)/3], s = V3(); at.get(key(i)).forEach(j => { if (F[j][1].dot(f[1]) > lim) s.add(F[j][0]); }); s.normalize(); out[3*i] = s.x; out[3*i+1] = s.y; out[3*i+2] = s.z; }
  g.setAttribute('normal', new T.BufferAttribute(out, 3)); return g;
}
// a turned shape that goes from one outline to another with a quantity: a pupil that widens, a chamber that squeezes. Every point
// goes straight to the point of the same number (scripts/soft.py is the twin of this rule)
const SWELLS = [];
function swell(S, sh){ const A = sh.swells.from || sh.profile, B = sh.swells.to, turned = orient(A, true)[0] !== A[0], put = L => turned ? L.slice().reverse() : L; let was = -1;
  S.copies = []; return {by:sh.swells.by, name:sh.name, now:() => was, set(v){ v = clamp(v, 0, 1); if (Math.abs(v - was) < 2e-3 && !(v !== was && (v === 0 || v === 1))) return; was = v;
    S.loops = [put(A.map((a, i) => [a[0] + (B[i][0] - a[0])*v, a[1] + (B[i][1] - a[1])*v].concat(a.slice(2))))]; S.ra = undefined; S.build(cutFrac); S.copies.forEach(f => f()); (S.each || []).forEach(f => f()); }}; }
// a limb: a tube that is thicker and thinner along its line, whole or hollow. How thick it is between two points: smooth, and
// never beyond the values it runs between
function limbAt(R, u){ const n = R.length, i = clamp(Math.floor(u), 0, n - 2), w = u - i, d = k => R[k+1] - R[k], lean = k => { if (k === 0 || k === n - 1) return d(Math.min(k, n - 2)); const a = d(k - 1), b = d(k); return a*b > 0 ? 2*a*b/(a + b) : 0; };
  return (2*w**3 - 3*w*w + 1)*R[i] + (w**3 - 2*w*w + w)*lean(i) + (3*w*w - 2*w**3)*R[i+1] + (w**3 - w*w)*lean(i + 1); }
function limbGeo(curve, sh){
  const n = sh.path.length - 1, k = sh.segments || Math.max(40, n*12), m = sh.sides || 28, sides = [], swept = (R, inside) => {
    const pos = [], idx = [], rows = []; let N = null, was = null;
    const ring = (c, t, r) => { if (!N){ N = V3(0, 0, 1); if (Math.abs(t.z) > 0.8) N.set(1, 0, 0); } N.addScaledVector(t, -N.dot(t)).normalize(); const B = t.clone().cross(N); rows.push(pos.length/3); for (let j=0;j<m;j++){ const a = j/m*TAU, x = Math.cos(a)*r, y = Math.sin(a)*r; pos.push(c.x + N.x*x + B.x*y, c.y + N.y*x + B.y*y, c.z + N.z*x + B.z*y); } };
    const at = u => curve.getPoint(u/n), way = u => curve.getTangent(u/n), dome = inside || sh.bore ? 0 : 5, r0 = limbAt(R, 0), r1 = limbAt(R, n), t0 = way(0), t1 = way(n), c0 = at(0), c1 = at(n);
    for (let j=1;j<=dome;j++){ const a = j/(dome + 1)*Math.PI/2; ring(c0.clone().addScaledVector(t0, -0.55*r0*Math.cos(a)), t0, r0*Math.sin(a)); }
    for (let i=0;i<=k;i++){ const u = n*i/k; ring(at(u), way(u), limbAt(R, u)); }
    for (let j=dome;j>=1;j--){ const a = j/(dome + 1)*Math.PI/2; ring(c1.clone().addScaledVector(t1, 0.55*r1*Math.cos(a)), t1, r1*Math.sin(a)); }
    for (let i=0;i<rows.length-1;i++) for (let j=0;j<m;j++){ const a = rows[i] + j, b = rows[i] + (j+1) % m, c = rows[i+1] + j, d = rows[i+1] + (j+1) % m; if (inside) idx.push(a, c, b, b, c, d); else idx.push(a, b, c, b, d, c); }
    if (dome) [[rows[0], c0.clone().addScaledVector(t0, -0.55*r0), 1], [rows[rows.length-1], c1.clone().addScaledVector(t1, 0.55*r1), 0]].forEach(([o, c, first]) => { const q = pos.length/3; pos.push(c.x, c.y, c.z); for (let j=0;j<m;j++){ const a = o + j, b = o + (j+1) % m; if (first) idx.push(q, b, a); else idx.push(q, a, b); } });
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); sides.push([pos, rows[0], rows[rows.length-1]]); return g; };
  const out = swept(sh.radii, false); if (!sh.bore) return out;
  const inn = swept(sh.bores || sh.radii.map(() => sh.bore), true), [[A, a0, a1], [B, b0, b1]] = sides, pos = [], idx = [];      // the two ring-shaped ends
  [[a0, b0, 1], [a1, b1, 0]].forEach(([a, b, first]) => { const q = pos.length/3; for (let j=0;j<=m;j++) [[A, a], [B, b]].forEach(([S, o]) => { const i = 3*(o + j % m); pos.push(S[i], S[i+1], S[i+2]); });
    for (let j=0;j<m;j++){ const p = q + 2*j; if (first) idx.push(p, p+1, p+2, p+1, p+3, p+2); else idx.push(p, p+2, p+1, p+1, p+2, p+3); } });
  const e = new T.BufferGeometry(); e.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); e.setIndex(idx); e.computeVertexNormals(); return mergeGeos([out, inn, e]);
}
function buildShape(part, sh){
  const id = part.id, N = named(sh.name), body = MECH ? MECH.keyOf(sh) : null, parent = body ? MECH.group(body) : sh.spool && SPOOLS[sh.spool] && sh.type !== 'revolve' ? SPOOLS[sh.spool].group : (MOVERS[id] ? MOVERS[id].g : engine);
  const matList = () => (sh.materials || [sh.material]).map(m => M(id, m, sh.clip ? {clip:true} : undefined));
  if (sh.type === 'revolve' && !(sh.whole && sh.clip)){
    const authored = [sh.profile].concat(sh.holes || []);
    const loops = authored.map((l, i) => orient(l, i === 0));
    const bores = sh.name && PORTS[sh.name] ? PORTS[sh.name].filter(o => o.bore !== false).map(o => [o.phi*D2R, o.s, portBore(o), portMouth(o, loops[0])]) : null;
    const reach = L => [Math.min(...L.map(p => p[0])), Math.max(...L.map(p => p[0]))], look0 = roleOf(sh.material), top = reach(sh.profile)[1], extra = look0 === 'iris' ? {span:reach(sh.profile)} : look0 === 'muscle' ? {slant:[Math.round(TAU*top/(0.2*GRAIN_UNIT())), 1.4/GRAIN_UNIT()]} : {};
    const windows = sh.windows ? windowsOf(sh, sh.profile) : undefined, mats = (sh.materials || [sh.material]).map(m => M(id, m, Object.assign({bores, vents:sh.vents, windows}, extra))), matOf = matOfFaces(sh, loops, authored);
    if (sh.whole && !sh.swells){
      const m = solid(id, revolveGeo(loops, 0, TAU, sh.segments || (sh.scallop ? 240 : 64), matOf, scallopOf(sh, loops[0])), mats.length > 1 ? mats : mats[0], parent === engine ? engine : parent, {spool:sh.spool});
      N.meshes.push(m); return;
    }
    const S = shell(id, loops, mats, matOf, {outer:sh.outer, spool:sh.spool, layer:sh.layer || (sh.swells ? 'none' : undefined), segs:sh.segments || (sh.scallop ? 6*sh.scallop.count : 120), frill:scallopOf(sh, loops[0]), name:sh.name, inner:sh.inner, cap:capLook(sh, id), windows, lensMats:windows && (sh.materials || [sh.material]).map(m => M(id, m))});
    if (sh.outer) outerParts.add(id);
    if (sh.swells) SWELLS.push(swell(S, sh)); if (extra.span) (S.each || (S.each = [])).push(() => { const q = reach(S.loops[0]); mats[0].uniforms.span.value.set(q[0], q[1]); });
    N.shells.push(S); return;
  }
  if (sh.type === 'lathe'){
    // an open profile [[r, s], ...] turned whole; paint: a pattern in a second material (stripes or a spiral)
    let prof = sh.profile.map(p => new T.Vector2(p[0], p[1]));
    const NV = (sh.segments || [64, 1])[0];
    if (sh.spline) prof = new T.SplineCurve(prof).getSpacedPoints((sh.segments || [64, 40])[1]);
    const S0 = prof[0].y, pt = sh.paint, pos = [], A = [], B = [];
    prof.forEach(p => { for (let i=0;i<=NV;i++){ const ph = TAU*i/NV; pos.push(p.x*Math.sin(ph), p.y, p.x*Math.cos(ph)); } });
    for (let j=0;j<prof.length-1;j++) for (let i=0;i<NV;i++){
      const a = j*(NV+1)+i, b = a+1, c = a+NV+2, d = a+NV+1;
      let on = false;
      if (pt){ const sc = (prof[j].y + prof[j+1].y)/2, phc = (i+0.5)/NV;
        const f = ((phc*(pt.count || 1) + (sc - S0)/(pt.span || (prof[prof.length-1].y - S0 || 1))*(pt.turns || 0)) % 1 + 1) % 1;
        on = f < pt.share && (pt.until === undefined || sc < pt.until); }
      (on ? B : A).push(a,d,c, a,c,b);
    }
    const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.Float32BufferAttribute(pos,3));
    geo.setIndex(A.concat(B)); geo.addGroup(0, A.length, 0); geo.addGroup(A.length, B.length, 1);
    geo.computeVertexNormals();
    const n = geo.attributes.normal, mid = Math.floor(prof.length/2)*(NV+1);
    if (n.getZ(mid) < 0){ const ix = geo.index.array; for (let k=0;k<ix.length;k+=3){ const t = ix[k+1]; ix[k+1] = ix[k+2]; ix[k+2] = t; } geo.computeVertexNormals(); }
    const m = solid(id, geo, [M(id, sh.material), M(id, pt ? pt.material : sh.material)], parent, {spool:sh.spool});
    N.meshes.push(m); return;
  }
  if (sh.type === 'blades'){
    const mat = M(id, sh.material, {blade:true}), at = Array.isArray(sh.at) ? sh.at : [sh.at];
    const ms = at.map((s, k) => {
      const ch0 = Array.isArray(sh.chord) ? sh.chord[0] : sh.chord + (sh.chordStep || 0)*k;
      const ct0 = Array.isArray(sh.chord) ? sh.chord[1] : ch0*(sh.taper ?? 1);
      const th0 = Array.isArray(sh.thickness) ? sh.thickness[0] : sh.thickness;
      const th1 = Array.isArray(sh.thickness) ? sh.thickness[1] : sh.thickness*(sh.thicknessRatio ?? 1);
      const o = {n:sh.count, s, ch:ch0, ct:ct0, bh:sh.stagger[0]*D2R, bt:sh.stagger[1]*D2R, thh:th0, tht:th1, phase:(sh.phase || 0)*D2R,
        camber:sh.camber || 0, sweep:sh.sweep || 0, curve:(sh.curve || 0)*D2R, nu:(sh.mesh || [4, 2])[0], nv:Math.max((sh.mesh || [4, 2])[1], sh.curve ? 14 : 0), foil:!!sh.foil};
      if (sh.follow === false){ o.rh = radius(sh.hub, s); o.rt = radius(sh.tip, s); }
      else { o.hubF = x => radius(sh.hub, x); o.tipF = x => radius(sh.tip, x); }
      return instRow(id, o, mat, sh.spool ? SPOOLS[sh.spool].group : engine, sh.spool);
    });
    N.rows.push(...ms);
    if (!sh.spool && sh.cutWith){
      const inWedge = (ph, a0, a1) => Math.abs(angDiff(ph, (a0+a1)/2)) < (a1-a0)/2 + 1.5*D2R, layer = sh.cutWith;
      const V = {cut:-1, build(cf){
        const [a0, a1] = cutRange(layer, cf), open = a1 - a0 > 0.002;
        if (V.ra !== undefined && Math.abs(a0 - V.ra) < 1e-4 && Math.abs(a1 - V.rb) < 1e-4) return; V.ra = a0; V.rb = a1; V.cut = cf;
        ms.forEach(m => setAngles(m, open ? m.userData.angles.filter(ph => !inWedge(ph, a0, a1)) : m.userData.angles));
      }};
      vaneSets.push(V);
    }
    return;
  }
  if (sh.type === 'flame' || sh.type === 'spray'){
    const n = sh.count, ph = k => TAU*(k + (sh.phase ?? 0.5))/n, ks = [...Array(n).keys()];
    const G = {type:sh.type, sh, n, id, ks};
    if (sh.type === 'flame'){
      const grp = new T.Group(); grp.position.y = sh.s; engine.add(grp);
      const ring = (wt, wr, len, list) => mergeGeos(list.map(k => { const g = new T.LatheGeometry(FLAME_PTS, 14); g.scale(wt, len, wr); g.translate(0, 0, sh.r); g.rotateY(ph(k)); return g; }));
      G.group = grp; G.ring = ring;
      G.matO = glowMat(LOOK.flame.o, LOOK.flame.i, 0.42); G.matI = glowMat(LOOK.flame.i, '#fff6dc', 0.5);
      const o = new T.Mesh(ring(...sh.outer, ks), G.matO); o.userData.part = id; grp.add(o); pickables.push(o);
      const i = new T.Mesh(ring(...sh.inner, ks), G.matI); i.position.y = 0.05; i.userData.part = id; grp.add(i); i.renderOrder = 1;
    } else {
      const geo = list => mergeGeos(list.map(k => { const g = new T.ConeGeometry(sh.radius, sh.length, 14, 1, true); g.rotateZ(Math.PI); g.translate(0, sh.s + sh.length/2, sh.r); g.rotateY(ph(k)); return g; }));
      G.geo = geo; G.m = glowMat('#7fb8f0', '#f4fbff', 0.6);
      G.mesh = new T.Mesh(geo(ks), G.m); G.mesh.userData.part = id; G.mesh.userData.noInk = true; G.mesh.renderOrder = 1; engine.add(G.mesh);
    }
    glows.push(G); N.glows.push(G); return;
  }
  // pieces that are not turned shapes; with clip they are cut by a layer's wedge and fade with the outer skins
  const C = sh.clip || sh.with ? clipFor(sh.clip || sh.with) : null, fades = !!C && !(MECH && MECH.moves(body));   // a piston is cut with its cylinder, but stays solid when the case turns to glass
  // "with": taken away whole when its layer's cut reaches it (it sits on that wall)
  const goes = sh.with && !CUT_BOX[sh.with] ? (phis, half, show) => { const V = {build(cf){ const [a0, a1] = cutRange(sh.with, cf), open = a1 - a0 > 0.002, m = (a0 + a1)/2, h = (a1 - a0)/2;
    if (V.ra !== undefined && Math.abs(a0 - V.ra) < 1e-4 && Math.abs(a1 - V.rb) < 1e-4) return; V.ra = a0; V.rb = a1; show(phis.map(p => !open || Math.abs(angDiff(p, m)) > h + half)); }}; vaneSets.push(V); } : null;
  const phiSpan = g => { g.computeBoundingBox(); const p = g.attributes.position, A = []; for (let i=0;i<p.count;i++) if (Math.hypot(p.getX(i), p.getZ(i)) > 1e-4) A.push(Math.atan2(p.getX(i), p.getZ(i))); if (!A.length) return [0, 0]; const m = Math.atan2(A.reduce((s, a) => s + Math.sin(a), 0), A.reduce((s, a) => s + Math.cos(a), 0)); return [m, Math.max(...A.map(a => Math.abs(angDiff(a, m))))]; };
  const mats = {};
  function mat(name){
    if (!mats[name]){ const m = sh.type === 'solid' ? M(id, name, Object.assign({ember:true, flat:sh.pieces.every(p => p.k === 'box' || p.k === 'plan' || p.k === 'shell')}, sh.voids ? {cuts:sh.voids} : {}, sh.clip ? {clip:true, grain:FLAT_GRAIN[roleOf(name)]} : {})) : M(id, name, sh.clip || sh.bundles ? Object.assign(sh.clip ? {clip:true, grain:FLAT_GRAIN[roleOf(name)]} : {}, sh.bundles && roleOf(name) === 'muscle' ? {fibre:[Math.max(40, sh.bundles*7), ...(sh.tendon || [-1, 2]), 1]} : {}) : undefined); if (sh.clip){ m.clippingPlanes = C.planes; m.clipIntersection = true; } if (fades) C.mats.push(m); mats[name] = m; }
    return mats[name];
  }
  const ePt = p => { const q = pointOf(p); return eLocal(q[0], q[1], q[2]*D2R); };
  function put(geo, name){
    const m = new T.Mesh(geo, mat(name)); m.userData.part = id; m.userData.outer = fades; parent.add(m); pickables.push(m); N.meshes.push(m);
    if (fades) outerParts.add(id);
    if (SECT && sh.clip && !m.userData.section) SECT.add(id, sh, parent, N);
    if (goes && sh.type !== 'array'){ const q = phiSpan(geo); goes([q[0]], q[1], v => { m.visible = v[0]; }); }
    return m;
  }
  function shapeGeo(d){   // a small basic shape placed at [r, s] (phi 0): cylinder, cone, box, sphere
    let g;
    if (d.geo) g = d.geo;   // a ready-made piece (knob, spout) placed like the small shapes
    else if (d.shape === 'box') g = new T.BoxGeometry(d.size[0], d.size[1], d.size[2]);
    else if (d.shape === 'sphere') g = new T.SphereGeometry(d.radius, d.sides || 12, Math.max(4, Math.round((d.sides || 12)*0.6)));
    else { const rr = Array.isArray(d.radius) ? d.radius : [d.radius, d.shape === 'cone' ? 0 : d.radius]; g = new T.CylinderGeometry(rr[0], rr[1], d.length, d.sides || 16); }
    if (d.anchor === 'base'){ const len = d.shape === 'box' ? d.size[1] : (d.length || 0); g.translate(0, len/2, 0); }   // starts at `at`, runs along its axis
    if (d.axis === 'radial') g.rotateX(Math.PI/2); else if (d.axis === 'round') g.rotateZ(Math.PI/2);
    // lean it along the axis (tilt) and turn it about its own radial line (turn), in degrees
    if (d.tilt) g.rotateX(-d.tilt*D2R);
    if (d.turn) g.rotateZ(d.turn*D2R);
    if (d.offset) g.translate(0, 0, d.offset);
    const r = radius(d.at[0], d.at[1]);
    g.translate(0, d.at[1], r);
    if (d.at[2]) g.rotateY(d.at[2]*D2R);
    return g;
  }
  if (sh.type === 'solid'){ const m = put(SOLID.geo(sh), sh.material); if (sh.clip) m.userData.box = sh.clip;
    const hot = ROLES[roleOf(sh.material)], haze = hot && hot.emit && SOLID.haze(sh);
    if (haze){ const A = {type:'aura', sh:{by:GLOW.by}, m:glowMat('#ff2a08', '#ff5a1c', 0.5)}; A.mesh = new T.Mesh(haze, A.m); A.mesh.userData.part = id; A.mesh.userData.noInk = true; A.mesh.renderOrder = 1; parent.add(A.mesh); glows.push(A); N.glows.push(A); }      // a soft red haze round a glowing wire
    if (sh.plucks) PLUCKS.push(SOLID.pluck(sh, m));
    if (sh.ends){ const set = sh.winds ? SOLID.wind(sh, m, goneRound) : SOLID.stretch(sh, m, k => MOVERS[k].g.matrix); new Set(Object.values(sh.ends)).forEach(k => MOVERS[k].each.push(set)); }
    if (sh.riders){ const set = SOLID.thread(sh, m, k => MOVERS[k].g.matrix); new Set(Object.values(sh.riders)).forEach(k => MOVERS[k].each.push(set)); }
    if (sh.runs){ const G = MOVERS[sh.runs.on], r = sh.runs.link ? m : put(SOLID.ribs(sh), sh.material), set = SOLID.running(sh, r, () => G ? G.g.matrix : new T.Matrix4()); if (sh.clip) r.userData.box = sh.clip; if (G) G.each.push(set); set(); }      // (a chain is all links: there is no band under them)
    if (sh.with){ const q = m.geometry.attributes.position, c = V3(); let hit = false; for (let i=0;i<q.count && !hit;i++) hit = inBox(CUT_BOX[sh.with], c.fromBufferAttribute(q, i)); m.userData.gone = hit; if (hit) vaneSets.push({build(cf){ m.visible = cf < 0.02; }}); }
    return; }
  if ((sh.type === 'body' || sh.type === 'hollow' || sh.type === 'valve' || sh.type === 'inlay') && buildBody(part, sh, {id, N, parent, C})) return;
  if (sh.type === 'vessels' || sh.type === 'units' || sh.type === 'folds' || sh.type === 'threads' || sh.type === 'tube' && (sh.bundles || sh.swells || sh.deeps && !sh.bore)){ buildTissue(part, sh, {id, N, put, mat, parent, C}); return; }
  if (sh.type === 'array'){
    const n = sh.count, from = sh.from ?? 0, to = sh.to ?? 360, phase = sh.phase || 0, angle = k => (from + (to - from)*(k + phase)/n);
    if (sh.shapes.length === 1 && !sh.merge){
      const m = new T.InstancedMesh(shapeGeo(sh.shapes[0]), mat(sh.material), n); m.userData.part = id; m.userData.outer = !!C;
      for (let k=0;k<n;k++){ _m4.makeRotationY(angle(k)*D2R); m.setMatrixAt(k, _m4); }
      m.instanceMatrix.needsUpdate = true; m.computeBoundingSphere(); parent.add(m); N.arrays.push({mesh:m, sh});
      if (C) outerParts.add(id);
      if (goes){ const q = phiSpan(m.geometry), all = [...Array(n).keys()].map(k => angle(k)*D2R + q[0]); goes(all, q[1], v => { let c = 0; v.forEach((on, k) => { if (on){ _m4.makeRotationY(angle(k)*D2R); m.setMatrixAt(c++, _m4); } }); m.count = c; m.instanceMatrix.needsUpdate = true; m.computeBoundingSphere(); }); }
      return;
    }
    const geoOf = list => mergeGeos([].concat(...list.map(k => sh.shapes.map(d => { const g = shapeGeo(d); g.rotateY(angle(k)*D2R); return g; }))));
    const m = put(geoOf([...Array(n).keys()]), sh.material);
    N.meshes.pop();   // listed as an array, so the lens can take a subset of it
    N.arrays.push({mesh:m, sh, geoOf, material:mat(sh.material)});
    if (goes){ const q = phiSpan(geoOf([0])), all = [...Array(n).keys()]; goes(all.map(k => (angle(k) - angle(0))*D2R + q[0]), q[1], v => { const old = m.geometry, on = all.filter(k => v[k]); m.geometry = on.length ? geoOf(on) : new T.BufferGeometry(); m.visible = on.length > 0; old.dispose(); }); }
    return;
  }
  if (sh.type === 'ring'){ const g = new T.TorusGeometry(radius(sh.r, sh.s), sh.thickness, 6, 180); g.rotateX(Math.PI/2); g.translate(0, sh.s, 0); put(g, sh.material); return; }
  if (sh.type === 'box' || sh.type === 'cylinder' || sh.type === 'cone' || sh.type === 'sphere'){ put(shapeGeo(Object.assign({shape:sh.type}, sh)), sh.material); return; }
  if (sh.type === 'contents'){ makeContents(part, sh, N); return; }
  if (sh.type === 'knife'){
    // flat blades from a hub, each bent up or down (dihedral) and twisted (pitch): a blender or a food processor
    const n = sh.count, dih = sh.dihedral || [0], geos = [], root = sh.hub ?? sh.length*0.12;
    for (let k=0;k<n;k++){ const g = knifeGeo(root, sh.length, sh.chord, sh.thickness);
      g.rotateX((sh.pitch || 0)*D2R); g.rotateZ(dih[k % dih.length]*D2R); g.rotateY((k/n*360 + (sh.phase || 0))*D2R); g.translate(0, sh.at, 0); geos.push(g); }
    put(mergeGeos(geos), sh.material); if (sh.spool) pickables[pickables.length - 1].userData.turning = true; return;
  }
  if (sh.type === 'toothed'){ put(toothedGeo(sh), sh.material); return; }
  if (sh.type === 'revolve'){ put(revolveGeo([sh.profile].concat(sh.holes || []).map((l, i) => orient(l, i === 0)), 0, TAU, sh.segments || 64, null), (sh.materials || [sh.material])[0]); return; }   // whole, and cut by the flat of a layer
  if (sh.type === 'cam' || sh.type === 'gear'){
    // drawn across the shaft at s: the outline lies in x and z about it
    const P0 = sh.type === 'cam' ? MECH.camOutline(sh.link, 180) : MECH.gearOutline(sh.link, sh.end), shp = new T.Shape(P0.map(p => new T.Vector2(p[0], p[1])));
    if (sh.inner){ const h = new T.Path(); h.absarc(0, 0, sh.inner, 0, TAU, true); shp.holes.push(h); }
    const bev = sh.type === 'cam' ? 0.05*sh.thickness : 0, g = new T.ExtrudeGeometry(shp, {depth:sh.thickness - 2*bev, bevelEnabled:bev > 0, bevelThickness:bev, bevelSize:bev, bevelOffset:-bev, bevelSegments:2, curveSegments:24});
    g.translate(0, 0, -(sh.thickness - 2*bev)/2); g.applyMatrix4(new T.Matrix4().set(1, 0, 0, 0,  0, 0, -1, sh.s,  0, 1, 0, 0,  0, 0, 0, 1)); g.computeVertexNormals(); put(g, sh.material); return;
  }
  if (sh.type === 'roller'){ const q = MECH.roller(sh.link); put(shapeGeo({shape:'cylinder', at:[0, q.s, q.phi], radius:q.radius, length:sh.length, axis:'radial', sides:36}), sh.material); return; }
  if (sh.type === 'pool'){ makePool(part, sh, N); return; }
  if (sh.type === 'charge'){ makeCharge(part, sh, N, C); return; }
  if (sh.type === 'spark'){ makeSpark(part, sh, N); return; }
  if (sh.type === 'knob'){ put(shapeGeo(Object.assign({}, sh, {shape:'custom', geo:knobGeo(sh), axis:sh.axis || 'radial'})), sh.material); return; }
  if (sh.type === 'spout'){ put(shapeGeo(Object.assign({}, sh, {shape:'custom', geo:spoutGeo(sh), axis:'radial', anchor:'base'})), sh.material); return; }
  if (sh.type === 'handle'){ const g = handleGeo(sh); inner(put(g, sh.material), handleEnds(g)); return; }
  if (sh.type === 'coil'){
    // a helix of wire round the axis, optionally wound on a former (a cross of two flat plates, or a thin tube)
    const n = Math.max(24, Math.round(sh.turns*28)), pts = [];
    for (let i=0;i<=n;i++){ const t = i/n; pts.push(eLocal(radius(sh.r, sh.from + (sh.to - sh.from)*t), sh.from + (sh.to - sh.from)*t, ((sh.phase || 0) + 360*sh.turns*t)*D2R)); }
    if (sh.at){ const o = eLocal(sh.at[0], 0, sh.at[1]*D2R); pts.forEach(p => p.add(o)); }      // wound round a line beside the axis
    const wound = put(new T.TubeGeometry(new T.CatmullRomCurve3(pts, false, 'centripetal'), n*2, sh.wire, sh.sides || 8, false), sh.material);
    if (sh.squeeze && MOVERS[sh.squeeze]){   // a spring tied to a moving part: that end goes with the part, the other stays; the wire keeps its thickness
      const M0 = MOVERS[sh.squeeze], L0 = sh.to - sh.from, still = sh.held === 'to' ? sh.from : sh.to, g = wound.geometry, q = g.attributes.position, q0 = q.array.slice(), row = (sh.sides || 8) + 1, mid = []; wound.userData.flex = true; wound.frustumCulled = false;
      for (let i=0;i<q.count;i+=row){ let y = 0; for (let j=0;j<row-1;j++) y += q0[3*(i + j) + 1]; mid.push(y/(row - 1)); }
      let was = null; const set = v => { if (was !== null && Math.abs(v - was) < 1e-4) return; was = v; const f = (L0 + (sh.held === 'to' ? 1 : -1)*M0.mv.shift[1]*v)/L0;
        for (let i=0;i<q.count;i++){ const c = mid[Math.floor(i/row)]; q.array[3*i + 1] = still + (c - still)*f + (q0[3*i + 1] - c); } q.needsUpdate = true; g.boundingSphere = g.boundingBox = null; };
      M0.each.push(set);
    } else if (sh.squeeze){   // a valve's spring: the end that the valve holds comes nearer as the valve opens
      const k = MECH.links[sh.squeeze], L0 = sh.to - sh.from, down = MECH.way(k) < 0, still = down ? sh.from : sh.to, q0 = wound.geometry.attributes.position.array.slice(), set = th => { const f = 1 - MECH.lift(k, th)/L0, q = wound.geometry.attributes.position;
        for (let i=1;i<q0.length;i+=3) q.array[i] = still + (q0[i] - still)*f; q.needsUpdate = true; };
      set(MECH.theta()); MECH.each.push(set); wound.userData.flex = true;
    }
    // a heating coil (a material that glows) gets a soft red-hot haze that follows the glow quantity
    const role = ((DATA.materials || {})[sh.material] || {}).role || sh.material;
    if (ROLES[role] && ROLES[role].emit){
      const mid0 = (sh.from + sh.to)/2, r0 = radius(sh.r, mid0), rh = r0 + Math.max(sh.wire*3, r0*0.06), g = new T.CylinderGeometry(rh, rh, sh.to - sh.from, 48, 1, true);
      g.translate(0, mid0, 0);
      const A = {type:'aura', sh:{by:GLOW.by}, m:glowMat('#ff3a10', '#ffb04a', 0.3)};
      A.mesh = new T.Mesh(g, A.m); A.mesh.userData.part = id; A.mesh.userData.noInk = true; A.mesh.renderOrder = 1; parent.add(A.mesh);
      glows.push(A); N.glows.push(A);
    }
    const F = sh.former;
    if (F){
      const len = (sh.to - sh.from) + 2*(F.margin ?? sh.wire*4), mid = (sh.from + sh.to)/2, rr = radius(sh.r, mid);
      if (F.kind === 'tube'){ const g = new T.CylinderGeometry(rr - sh.wire*1.2, rr - sh.wire*1.2, len, 48, 1, true); g.translate(0, mid, 0); put(g, F.material || 'mica'); }
      else { [0, 90].forEach(a => { const g = new T.BoxGeometry(F.thickness || sh.wire*0.8, len, 2*(rr + sh.wire*0.6)); g.rotateY(a*D2R); g.translate(0, mid, 0); put(g, F.material || 'mica'); }); }
    }
    return;
  }
  if (sh.type === 'plate'){
    // a flat outline extruded to a thickness. side: the outline is drawn in (s, r) in the plane through the axis at
    // phi, and the plate stands out of that plane both ways (a handle, a fin, a bracket); cross: the outline is drawn
    // across the axis at s, u to the right of phi's radial line and v out along it (a flange, a guard)
    const shp = new T.Shape(sh.outline.map(p => new T.Vector2(p[0], p[1])));
    // (a hole has to run the other way round than the edge, or its walls would show their back: the author need not know)
    const way = P => P.reduce((a, p, i) => { const q = P[(i + 1) % P.length]; return a + p[0]*q[1] - q[0]*p[1]; }, 0) > 0;
    (sh.holes || []).forEach(h => shp.holes.push(new T.Path((!MECH && way(h) === way(sh.outline) ? h.slice().reverse() : h).map(p => new T.Vector2(p[0], p[1])))));
    const bev = sh.bevel || 0, th = sh.thickness;
    const g = new T.ExtrudeGeometry(shp, {depth:Math.max(1e-4, th - 2*bev), bevelEnabled:bev > 0, bevelThickness:bev, bevelSize:bev, bevelSegments:3, curveSegments:24});
    g.translate(0, 0, -(th - 2*bev)/2);
    const ph = (sh.phi || 0)*D2R, sn = Math.sin(ph), cs = Math.cos(ph), m4 = new T.Matrix4();
    if ((sh.plane || 'side') === 'side') m4.set(0, sn, cs, 0,  1, 0, 0, 0,  0, cs, -sn, 0,  0, 0, 0, 1);
    else m4.set(cs, sn, 0, 0,  0, 0, -1, sh.s || 0,  -sn, cs, 0, 0,  0, 0, 0, 1);
    g.applyMatrix4(m4); g.computeVertexNormals(); if (body) smoothed(g, 24);
    put(g, sh.material);
    if (sh.runs){ const on = 'spool ' + sh.runs.on, set = SOLID.running(sh.runs, put(SOLID.ribs(sh.runs), sh.material), () => MECH.frame(sh.about).clone().invert().multiply(MECH.pose(on, MECH.theta(), MECH.gone()))); MECH.each.push(set); set(); }      // a chain: its links go along the band with its first wheel
    return;
  }
  if (sh.type === 'loft'){
    // a hollow shell along the axis whose section goes from round to a flat slot: stations {s, w, h, round}, w the
    // half width toward the reader, h the half height; round 1 an ellipse, 0 a rectangle with rounded corners
    const st = sh.sections, NA = sh.segments || 72, th = sh.thickness;
    const sect = (S, inset, a) => { const n = 2 + (1 - (S.round ?? 1))*6, c = Math.cos(a), sn = Math.sin(a);
      const x = (S.h - inset)*Math.sign(sn)*Math.pow(Math.abs(sn), 2/n), z = (S.w - inset)*Math.sign(c)*Math.pow(Math.abs(c), 2/n); return [-x, S.s, z]; };
    const rings = [];
    for (let k=0;k<st.length-1;k++) for (let j=0;j<(k === st.length-2 ? 9 : 8);j++){ const t = j/8, A = st[k], B = st[k+1], e = t*t*(3-2*t);
      rings.push({s:A.s + (B.s - A.s)*t, w:A.w + (B.w - A.w)*e, h:A.h + (B.h - A.h)*e, round:(A.round ?? 1) + ((B.round ?? 1) - (A.round ?? 1))*e}); }
    const pos = [], idx = [], row = NA + 1;
    [0, th].forEach((inset, layer) => rings.forEach(S => { for (let i=0;i<=NA;i++) pos.push(...sect(S, inset, TAU*i/NA)); }));
    const R = rings.length, base = l => l*R*row;
    for (let l=0;l<2;l++) for (let k=0;k<R-1;k++) for (let i=0;i<NA;i++){ const a = base(l) + k*row + i, b = a + 1, c = a + row + 1, d = a + row; if (l === 0) idx.push(a, d, c, a, c, b); else idx.push(a, b, c, a, c, d); }
    [0, R-1].forEach((k, e) => { for (let i=0;i<NA;i++){ const a = base(0) + k*row + i, b = a + 1, c = base(1) + k*row + i + 1, d = base(1) + k*row + i; if (e === 0) idx.push(a, b, c, a, c, d); else idx.push(a, d, c, a, c, b); } });
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
    const nIn = 2*R*row*3; g.setIndex(idx); g.computeVertexNormals();
    const nb = g.attributes.normal.array;   // the ring's first and last vertex are the same point: share their normal
    for (let l=0;l<2;l++) for (let k=0;k<R;k++){ const a = (base(l) + k*row)*3, b = (base(l) + k*row + NA)*3;
      for (let c=0;c<3;c++){ const m = (nb[a+c] + nb[b+c])/2; nb[a+c] = m; nb[b+c] = m; } }
    g.addGroup(0, (R-1)*NA*6, 0); g.addGroup((R-1)*NA*6, idx.length - (R-1)*NA*6, 1);
    const Lc = (sh.layer || sh.clip) ? clipFor(sh.layer || sh.clip) : null;
    const mk = (role, dark) => { const dm = (DATA.materials || {})[role], sp = Object.assign({}, ROLES[dm ? dm.role : role] || ROLES.casing);
      if (SYSTEMS) Object.assign(sp, tinted(id, sp, dm ? dm.role : role, dm && dm.becomes));
      if (dark){ sp.val = (sp.val ?? 1)*0.62; sp.env = (sp.env ?? 0.5)*0.5; }
      const m = metal(id, sp, Lc ? {clip:true, side:T.DoubleSide} : {side:T.DoubleSide}); if (Lc){ m.clippingPlanes = Lc.planes; m.clipIntersection = true; Lc.mats.push(m); } return m; };
    const mesh = new T.Mesh(g, [mk(sh.material, false), mk(sh.material, true)]); mesh.userData.part = id; mesh.userData.outer = !!sh.outer; parent.add(mesh); pickables.push(mesh); N.meshes.push(mesh);
    if (sh.outer) outerParts.add(id);
    return;
  }
  if (sh.type === 'port'){
    const host = [].concat(...DATA.parts.map(p => p.shapes || [])).find(h => h.type === 'revolve' && h.name === sh.on); if (!host) fail('A port grows from "' + sh.on + '", which is not a turned shape on this page.');
    const loop = host.profile.map(p => [p[0], p[1]]), m0 = M(id, sh.material), S = {id, port:sh, loop, layer:host.whole ? null : host.layer, outer:!!host.outer};
    S.mesh = new T.Mesh(new T.BufferGeometry(), m0); S.look = capLook(sh, id); S.cap = new T.Mesh(new T.BufferGeometry(), capOf(id, S.look)); S.mesh.add(S.cap); engine.add(S.mesh);
    [S.mesh, S.cap].forEach(o => { o.userData.part = id; o.userData.outer = S.outer; pickables.push(o); }); if (S.outer) outerParts.add(id);
    S.build = cf => { const r = S.layer ? cutRange(S.layer, cf) : [0, 0], c = portCut(sh, r[0], r[1]), key = c ? c.map(x => x.toFixed(3)).join() : 'whole'; if (key === S.key) return; S.key = key;
      const g = portGeo(sh, loop, c ? c[0] : 0, c ? c[1] : TAU); S.mesh.geometry.dispose(); S.cap.geometry.dispose(); S.mesh.geometry = g.body; S.cap.geometry = g.face; S.cap.visible = !!c; };
    S.build(0); shells.push(S); (N.ports || (N.ports = [])).push(S); return;
  }
  if (sh.type === 'tube'){
    const pts = Array.isArray(sh.path) ? sh.path.map(pointOf) : (function(){ const p = sh.path, out = [];
      for (let s=p.from; s<=p.to+1e-6; s+=p.step){ let r = wallAt(p.along, s) + (p.lift || 0); if (p.under) r = Math.min(r, radius(p.under, s)); out.push([r, s, p.phi]); } return out; })();
    // angles may be written as 165 then -180: take the short way round
    for (let i=1;i<pts.length;i++){ while (pts[i][2] - pts[i-1][2] > 180) pts[i][2] -= 360; while (pts[i][2] - pts[i-1][2] < -180) pts[i][2] += 360; }
    const curve = new T.CatmullRomCurve3(pts.map(p => eLocal(p[0], p[1], p[2]*D2R)), false, 'centripetal');
    const segs = sh.segments || (sh.clamps ? Math.max(24, pts.length*8) : Math.max(28, pts.length*6)), sides = sh.sides || (sh.clamps ? 7 : 8);
    if (sh.radii){ put(limbGeo(curve, sh), sh.material); return; }
    if (sh.bore){ put(boredTube(curve, segs, sh.radius, sh.bore, sh.sides || 20), sh.material); return; }
    put(DATA.detail === 'off' ? new T.TubeGeometry(curve, segs, sh.radius, sides, false) : capped(new T.TubeGeometry(curve, segs, sh.radius, sides, false), curve, sides), sh.material);
    const hot = ROLES[((DATA.materials || {})[sh.material] || {}).role || sh.material];
    if (hot && hot.emit){       // a bent heating wire has the same soft red haze round it as a coil
      const A = {type:'aura', sh:{by:GLOW.by}, m:glowMat('#ff3a10', '#ff7a2a', 0.3)}; A.mesh = new T.Mesh(new T.TubeGeometry(curve, segs, sh.radius*2.6, 10, false), A.m);
      A.mesh.userData.part = id; A.mesh.userData.noInk = true; A.mesh.renderOrder = 1; parent.add(A.mesh); glows.push(A); N.glows.push(A);
    }
    if (sh.clamps){
      const up = new T.Vector3(0, 0, 1), q = new T.Quaternion(), m4 = new T.Matrix4(), one = new T.Vector3(1, 1, 1), rad = sh.radius;
      const L = curve.getLength(), n = Math.max(1, Math.floor(L/sh.clamps.every)), g = new T.TorusGeometry(rad*1.35, rad*0.45, 5, 10);
      const cl = new T.InstancedMesh(g, mat(sh.clamps.material || 'clamp-red'), n); cl.userData.part = id; cl.userData.outer = !!C;
      for (let k=0;k<n;k++){ const t = (k + 0.5)/n; q.setFromUnitVectors(up, curve.getTangentAt(t)); m4.compose(curve.getPointAt(t), q, one); cl.setMatrixAt(k, m4); }
      cl.instanceMatrix.needsUpdate = true; cl.computeBoundingSphere(); parent.add(cl);
      if (sh.clamps.fittings !== false) [0, 1].forEach(e => { const c = new T.CylinderGeometry(rad*1.6, rad*1.6, rad*3.2, 8); q.setFromUnitVectors(new T.Vector3(0, 1, 0), curve.getTangentAt(e));
        c.applyMatrix4(m4.compose(curve.getPointAt(e), q, one)); put(c, sh.clamps.fittings || 'fitting-brass'); });
    }
    return;
  }
}
// a pipe with a wall: outside, inside and the two ring-shaped ends
function boredTube(curve, segs, ro, ri, sides){
  const A = new T.TubeGeometry(curve, segs, ro, sides, false), B = new T.TubeGeometry(curve, segs, ri, sides, false), ix = B.index.array, n = B.attributes.normal.array;
  for (let i=0;i<ix.length;i+=3){ const t = ix[i+1]; ix[i+1] = ix[i+2]; ix[i+2] = t; } for (let i=0;i<n.length;i++) n[i] = -n[i];
  const a = A.attributes.position, b = B.attributes.position, row = sides + 1, pos = [], idx = [];
  [[0, 1], [a.count - row, 0]].forEach(([o, first]) => { const k0 = pos.length/3; for (let i=0;i<row;i++) pos.push(a.getX(o+i), a.getY(o+i), a.getZ(o+i), b.getX(o+i), b.getY(o+i), b.getZ(o+i));
    for (let i=0;i<sides;i++){ const p = k0 + 2*i; if (first) idx.push(p, p+1, p+2, p+1, p+3, p+2); else idx.push(p, p+2, p+1, p+1, p+2, p+3); } });
  const e = new T.BufferGeometry(); e.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); e.setIndex(idx); e.computeVertexNormals(); return mergeGeos([A, B, e]);
}
/* what fills the cylinder: a see-through body between the piston's crown and the head, whose colour tells what it is.
   states: [crank angle, what, how dense]; between two of them colour and density change smoothly */
const GAS = {none:'#ffffff', air:'#a9d3f5', mixture:'#7fc4d8', squeezed:'#3f9fb4', fire:'#ff9a1f', burnt:'#7d7480', steam:'#f2b79a', spent:'#9fc0d6'}, CHARGES = [];
function makeCharge(part, sh, N, C){
  const m = clearMat(part.id, {c:GAS.mixture, body:0.4, rim:0.15}); m.userData.gas = true; const g = new T.CylinderGeometry(sh.r, sh.r, 1, 72, 1, false); g.translate(0, 0.5, 0); m.side = T.BackSide;
  if (C){ m.clippingPlanes = C.planes; m.clipIntersection = true; }
  const o = new T.Mesh(g, m); o.userData.part = part.id; o.userData.noInk = true; o.renderOrder = 1; pickables.push(o); N.meshes.push(o);
  const room = new T.Group(); room.add(o); engine.add(room);      // what moves is the group, so that the close-up's copy goes with it
  const place = low => { if (sh.side === 'below'){ room.position.y = sh.bottom; room.scale.y = Math.max(1e-3, low - sh.bottom); } else { room.position.y = low; room.scale.y = Math.max(1e-3, sh.top - low); } };
  if (!MECH){      // under a piston that a hand pushes: the room follows the part, its look a quantity
    const M0 = MOVERS[sh.link], S = sh.states, a = new T.Color(), b = new T.Color(), G = {g:room, m, sh, dense:0, look:v => { let i = 1; while (i < S.length - 1 && S[i][0] < v) i++; const p = S[i-1], q = S[i], f = clamp((v - p[0])/(q[0] - p[0]), 0, 1); m.color.copy(a.set(GAS[p[1]])).lerp(b.set(GAS[q[1]]), f); G.dense = p[2] + (q[2] - p[2])*f; }};
    M0.each.push(v => place(sh.crown + M0.mv.shift[1]*v)); CHARGES.push(G); return;
  }
  const k = MECH.links[sh.link], axis = new T.Vector3().setFromMatrixPosition(MECH.frame(DATA.spools[k.crank].axis)).y, a = new T.Color(), b = new T.Color(), S = sh.states;
  const set = th => { place(axis + MECH.slide(k.throw, k.rod, th) + sh.crown);
    const t = ((th % MECH.cyc) + MECH.cyc) % MECH.cyc; let i = 0; while (i < S.length && S[i][0] <= t) i++; const p = i ? S[i-1] : [S[S.length-1][0] - MECH.cyc].concat(S[S.length-1].slice(1)), q = i < S.length ? S[i] : [S[0][0] + MECH.cyc].concat(S[0].slice(1)), f = (t - p[0])/((q[0] - p[0]) || 1);
    m.color.copy(a.set(GAS[p[1]])).lerp(b.set(GAS[q[1]]), f); G.dense = p[2] + (q[2] - p[2])*f; };
  const G = {g:room, m, sh, dense:0}; set(MECH.theta()); MECH.each.push(set); CHARGES.push(G);
}
// the spark: a small star of light that turns to face the reader
function makeSpark(part, sh, N){
  const q = pointOf(sh.at), R = sh.size, pts = []; for (let i=0;i<20;i++){ const r = i % 2 ? 0.2 : i % 4 ? 0.62 : 1; pts.push(new T.Vector2(R*r*Math.cos(i*Math.PI/10), R*r*Math.sin(i*Math.PI/10))); }
  const m = new T.MeshBasicMaterial({color:'#fff3b0', transparent:true, depthTest:false, depthWrite:false}), e = new T.MeshBasicMaterial({color:'#ff9d1c', transparent:true, depthTest:false, depthWrite:false});
  const at = eLocal(q[0], q[1], q[2]*D2R), G = {type:'spark', sh, g:new T.Group(), ms:[m, e]}; G.g.position.copy(at); engine.add(G.g);
  [[e, 1.0, 3], [m, 0.62, 4]].forEach(([mt, k, z]) => { const o = new T.Mesh(new T.ShapeGeometry(new T.Shape(pts)), mt); o.scale.setScalar(k); o.renderOrder = z; o.userData.part = part.id; o.userData.noInk = true; G.g.add(o); N.meshes.push(o); o.userData.face = true; });
  glows.push(G);
}
/* water lying in a tank of a machine that lies down: the tank is the room between two walls from s to s, the water fills
   it from below up to a level that a quantity sets (0 empty, 1 full). Its corners are moved as the level changes */
const POOLS = [];
function makePool(part, sh, N){
  const R = (x, s) => x === undefined ? 0 : typeof x === 'number' ? x : wallAt(x, s), NS = 26, NA = 44, Lq = LIQUIDS[sh.liquid || 'water'], S = []; for (let i=0;i<=NS;i++){ const s = sh.from + (sh.to - sh.from)*i/NS; S.push([s, R(sh.outer, s), Math.max(0, R(sh.inner, s))]); }
  const top = Math.max(...S.map(q => q[1])), low = sh.low ?? -top, high = sh.high ?? top, made = (nv, idx, c, body) => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(nv*3), 3)); g.setAttribute('normal', new T.BufferAttribute(new Float32Array(nv*3), 3)); g.setIndex(idx);
    const m = clearMat(part.id, {c, body, rim:0.12}), o = new T.Mesh(g, m); m.userData.pool = true; o.userData.part = part.id; o.userData.noInk = true; o.frustumCulled = false; o.renderOrder = 1; engine.add(o); pickables.push(o); N.meshes.push(o); return o; };
  const w = NA + 1, si = [], ti = []; for (let i=0;i<NS;i++) for (let j=0;j<NA;j++){ const a = i*w + j; si.push(a, a + 1, a + w, a + 1, a + w + 1, a + w); }
  const e0 = (NS + 1)*w; [0, 1].forEach(e => { for (let j=0;j<NA;j++){ const a = e0 + e*2*w + 2*j; if (e) si.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); else si.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); } });
  for (let i=0;i<NS;i++) [0, 2].forEach(k => { const a = i*4 + k; ti.push(a, a + 4, a + 1, a + 1, a + 4, a + 5); });
  const deep = sh.liquid && sh.liquid !== 'water' ? Lq.c : '#4b93c9', side = made(e0 + 4*w, si, deep, 0.74), face = made((NS + 1)*4, ti, sh.liquid && sh.liquid !== 'water' ? Lq.c : '#a6d6f2', 0.86); let was = -1;
  const set = v => { v = clamp(v, 0, 1); if (Math.abs(v - was) < 1e-4) return; was = v; const h = v > 0.004 ? low + (high - low)*v : -2*top, P = side.geometry.attributes.position.array, Q = side.geometry.attributes.normal.array, U = face.geometry.attributes.position.array, V = face.geometry.attributes.normal.array;
    side.visible = face.visible = v > 0.004; const arc = r => r < 1e-4 ? 0 : Math.acos(clamp(-h/r, -1, 1));
    S.forEach(([s, ro, ri], i) => { const a = arc(ro), b = arc(ri); for (let j=0;j<=NA;j++){ const t = a*(2*j/NA - 1), k = 3*(i*w + j), c = Math.cos(t), z = -Math.sin(t); P[k] = ro*c; P[k+1] = s; P[k+2] = ro*z; Q[k] = c; Q[k+1] = 0; Q[k+2] = z; }
      const zo = ro > Math.abs(h) ? Math.sqrt(ro*ro - h*h) : 0, zi = Math.min(zo, ri > Math.abs(h) ? Math.sqrt(ri*ri - h*h) : 0); [zo, zi, -zi, -zo].forEach((z, j) => { const k = 3*(i*4 + j); U[k] = -clamp(h, -ro, ro); U[k+1] = s; U[k+2] = z; V[k] = -1; V[k+1] = V[k+2] = 0; });
      const e = i === 0 ? 0 : i === NS ? 1 : -1; if (e >= 0) for (let j=0;j<=NA;j++){ const u = 2*j/NA - 1, t = a*u, t2 = b*u, k = 3*(e0 + e*2*w + 2*j); [[ro, t], [ri, t2]].forEach(([r, q], m) => { P[k+3*m] = r*Math.cos(q); P[k+3*m+1] = s; P[k+3*m+2] = -r*Math.sin(q); Q[k+3*m] = 0; Q[k+3*m+1] = e ? 1 : -1; Q[k+3*m+2] = 0; }); } });
    [side, face].forEach(o => { o.geometry.attributes.position.needsUpdate = o.geometry.attributes.normal.needsUpdate = true; o.geometry.boundingSphere = null; }); };
  const G = {sh, set, meshes:[side, face], level:() => was}; set(Q0(sh.by)); POOLS.push(G);
}
const Q0 = k => { const d = (DATA.motion.quantities || {})[k]; return d && typeof d.start === 'number' ? d.start : 0; };
// flame tongues and spray: soft glowing shapes
const FLAME_VS = `varying vec3 vN; varying vec3 vV;
void main(){ vec4 mv = modelViewMatrix*vec4(position,1.0); vN = normalMatrix*normal; vV = -mv.xyz; gl_Position = projectionMatrix*mv; }`;
const FLAME_FS = `uniform vec3 color; uniform vec3 core; uniform float opacity; varying vec3 vN; varying vec3 vV;
void main(){
  float f = abs(dot(normalize(vN), normalize(vV)));
  gl_FragColor = vec4(mix(color, core, smoothstep(0.35, 0.95, f)), opacity*smoothstep(0.05, 0.6, f));
  #include <colorspace_fragment>
}`;
function glowMat(hex, coreHex, op){
  const u = {color:{value:new T.Color(hex)}, core:{value:new T.Color(coreHex)}, opacity:{value:op}};
  const m = new T.ShaderMaterial({uniforms:u, vertexShader:FLAME_VS, fragmentShader:FLAME_FS, transparent:true, depthWrite:false, side:T.DoubleSide});
  m.color = u.color.value; return m;
}
const FLAME_PTS = []; for (let i=0;i<=16;i++){ const t = i/16; FLAME_PTS.push(new T.Vector2(Math.pow(Math.sin(Math.PI*Math.pow(t, 0.55)), 0.8)*(1-0.35*t), t)); }
const PLUCKS = [];   // rows of pieces that the pins of a drum pluck
const MOVERS = {};   // parts that move between two positions with a quantity (0 one position, 1 the other)
DATA.parts.forEach(p => { if (p.move){ const g = new T.Group(); g.matrixAutoUpdate = false; engine.add(g); MOVERS[p.id] = {g, mv:p.move, v:-1, each:[]}; } });
function updateMovers(dt){
  Object.values(MOVERS).forEach(M0 => {
    const mv = M0.mv, t = clamp(qInput(mv.by), 0, 1);
    const v0 = M0.v, K = QDEF[mv.by], own = !!K && (!!mv.each && K.type === 'clock' || K.type === 'table' && K.of === 'play');      // (timed by the clock itself: nothing runs back through the round when it begins again, and parts that touch stay together)
    if (mv.each && !SWEEP && !HOLD && !POS && v0 - t > 0.5) mv.each.forEach(e => { if (e.on) e.base = ((e.base || 0) + partWay(e, 1) - partWay(e, 0)) % (360/Math.abs(e.turn)); });      // (a wheel goes on from where it stood when the round begins again)
    M0.v = M0.v < 0 || RM || own ? t : M0.v + (t - M0.v)*(1 - Math.exp(-dt/0.07)); M0.calm = v0 < 0 || dt <= 0 || apart(mv, M0.v, v0)/dt < 0.15;
    if (mv.each && !RM && dt > 0) mv.each.forEach(e => { if (e.turns) e.gone = POS && mv.by === 'play' ? (e.turns*QDEF.play.seconds*soFar(e.when, M0.v)) % 1 : AT !== null && AT > 0 && mv.by === 'play' && QDEF.play ? (e.turns*QDEF.play.seconds*soFar(e.when, AT)) % 1 : ((e.gone || 0) + (AT !== null ? 0 : e.turns*partWay(e, M0.v)*dt)) % 1; });      // (a picture of one moment shows it as far round as it would be then, and so does a place of the slider)
    M0.g.matrix.copy(moverPose(mv, M0.v)); M0.g.matrixWorldNeedsUpdate = true; M0.each.forEach(f => f(M0.v));
  });
  PLUCKS.forEach(f => f(clamp(Q.play || 0, 0, 1)));
}
// how much of its full speed a part that turns on and on has had by a moment of the round: the room under its moments
function soFar(W, t){ if (!W) return t; let a = 0, x0 = 0, y0 = interp(W, 0); W.concat([[1, W[W.length - 1][1]]]).forEach(([x]) => { const x1 = Math.min(x, t); if (x1 <= x0) return; const y1 = interp(W, x1); a += (x1 - x0)*(y0 + y1)/2; x0 = x1; y0 = y1; }); return a; }
// how many degrees a part has turned about this line, whole turns counted
function goneRound(id, ax){ const M0 = MOVERS[id], v = Math.max(0, M0.v); return (M0.mv.each || [M0.mv]).reduce((a, e) => { if (!e.turn) return a; const l = e.line[1], c = l[0]*ax[0] + l[1]*ax[1] + l[2]*ax[2]; return Math.abs(c) > 0.99 ? a + Math.sign(c)*e.turn*partWay(e, v) : a; }, 0); }
// a part that fades away in the course of the round (parts[].fade: [moment, how much of it shows])
const FADES = DATA.parts.filter(p => p.fade).map(p => ({id:p.id, T:p.fade, was:1, list:null})), fadedOut = id => FADES.some(F => F.id === id && F.was < 0.5);
const shareOf = F => clamp(interp(F.T, Q.play || 0), 0, 1);
function fadeParts(){ FADES.forEach(F => {
  const a = shareOf(F); if (Math.abs(a - F.was) < 0.004) return; F.was = a;
  if (!F.list){ F.list = []; engine.traverse(o => { if (o.isMesh && o.userData.part === F.id && !o.userData.gone) F.list.push(o); }); }
  const off = a < 0.5; if (F.off !== off){ F.off = off; NAMES.forEach(N => { if (N.id === F.id) [N.el].concat(N.lines).forEach(q => { q.style.visibility = off ? 'hidden' : ''; }); }); LABELS.forEach(L => { if (L.id === F.id) L.el.style.opacity = off ? '0.35' : ''; }); }
  F.list.forEach(o => { if (o.userData.outer){      // a piece that is cut open: the cutaway has the say over its opacity (applyCut), so it keeps its share of that
      if (a > 0.02) o.layers.enable(0); else o.layers.disable(0); (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => { if (m.userData.clear) return; m.opacity = shellOp*a*((m.userData.look || {}).see || 1); m.transparent = true; m.depthWrite = shellOp > 0.985 && a > 0.4; }); return; }
    o.visible = a > 0.02; (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => { if (m.userData.clear) return; m.opacity = a; m.transparent = true; m.depthWrite = a > 0.4; }); }); }); }
// how far one motion of a part has gone when what it follows stands at v; and how far apart a part is at two such values
function partWay(e, v){ return e.when ? interp(e.when, v) : v; }
function apart(mv, a, b){ return mv.each ? Math.max(0, ...mv.each.map(e => e.turns || e.on ? 0 : Math.abs(partWay(e, a) - partWay(e, b)))) : Math.abs(a - b); }
// where a moving part is at v (0 one position, 1 the other), in the machine's own frame
function moverPose(mv, v){
  if (mv.each){ const m = new T.Matrix4(); mv.each.forEach(e => m.multiply(e.turns ? moverPose({turn:360, line:e.line}, e.gone || 0) : moverPose({turn:e.turn, line:e.line, way:e.way || [0, 0, 0]}, partWay(e, v) + (e.base || 0)))); return m; }      // several motions of one part, the outermost first
  if (mv.line || mv.way){      // placed by x, y and z: a turn about any line, then a shift any way
    const m = new T.Matrix4(); if (mv.turn){ const [o, a] = mv.line; m.makeTranslation(o[0], o[1], o[2]).multiply(new T.Matrix4().makeRotationAxis(V3(a[0], a[1], a[2]), mv.turn*D2R*v)).multiply(new T.Matrix4().makeTranslation(-o[0], -o[1], -o[2])); }
    return mv.way ? m.premultiply(new T.Matrix4().makeTranslation(mv.way[0]*v, mv.way[1]*v, mv.way[2]*v)) : m; }
  const pv = pointOf(mv.pivot || [0, 0, 0]), ph = pv[2]*D2R, P0 = eLocal(pv[0], pv[1], ph);
  const ax = mv.axis === 'axial' ? new T.Vector3(0, 1, 0) : mv.axis === 'radial' ? new T.Vector3(Math.sin(ph), 0, Math.cos(ph)) : new T.Vector3(Math.cos(ph), 0, -Math.sin(ph));
  const m = new T.Matrix4().makeTranslation(P0.x, P0.y, P0.z).multiply(new T.Matrix4().makeRotationAxis(ax, (mv.turn || 0)*D2R*v)).multiply(new T.Matrix4().makeTranslation(-P0.x, -P0.y, -P0.z));
  if (mv.shift){ const sx = mv.shift[0]*v, sy = mv.shift[1]*v; m.premultiply(new T.Matrix4().makeTranslation(sx*Math.sin(ph), sy, sx*Math.cos(ph))); }
  return m;
}
DATA.parts.forEach(part => { P(part.id); (part.shapes || []).forEach(sh => buildShape(part, sh)); });
DATA.parts.forEach(part => (part.shapes || []).forEach(sh => { if (sh.tied) tieLimb(sh, NAMED[sh.name].meshes); }));
engine.traverse(o => { const ms = Array.isArray(o.material) ? o.material : [o.material];
  if (o.isMesh && ms.some(m => m && m.userData && m.userData.glass)){ o.userData.noInk = true; o.renderOrder = 2; const p = parts[o.userData.part]; if (p){ p.capMat.color.set('#c6e4f6'); } } });
/* Surfaces that lie in one place would show now the one, now the other as the drawing turns. So each piece stands a hair nearer than the one
   before it, always the same way: far too little to be seen, more than what the numbers of the depth are out by. The pen's pass (SS) does the same */
const STAND = [16, 16];      // one step, in the smallest steps of the depth, and how many steps
{ let k = 0; engine.traverse(o => { if (o.isMesh) o.userData.stand = o.userData.lifted ? 0 : -STAND[0]*(k++ % STAND[1]); }); }      // (lifted: a flat piece on the face of a cut, which has a height of its own there)
function standOff(o, m){ if (m && m.polygonOffset && o.userData.stand !== undefined) m.polygonOffsetUnits = 1 + o.userData.stand; }
engine.traverse(o => { if (!o.isMesh || Object.prototype.hasOwnProperty.call(o, 'onBeforeRender')) return; o.onBeforeRender = (r, s, c, g, m) => standOff(o, m); });
// two parts that touch and are cut in nearly one colour: the smaller, which lies in the other, is cut a step deeper
(function(){
  const box = new T.Box3(), L = [], far = (a, b) => Math.hypot(a.r - b.r, a.g - b.g, a.b - b.b);
  engine.updateMatrixWorld(true);
  Object.values(parts).forEach(p => {
    const looks = Object.values(p.caps).filter(m => m.userData.look.toned), fills = p.mats.filter(m => m.userData.toned), first = looks.map(m => m.userData.own).concat(fills.map(m => m.uniforms.cutCol.value))[0]; if (!first) return;
    const B = new T.Box3(); engine.traverse(o => { if (o.isMesh && o.userData.part === p.id && o.geometry.attributes.position && o.geometry.attributes.position.count){ if (!o.geometry.boundingBox) o.geometry.computeBoundingBox(); B.union(box.copy(o.geometry.boundingBox).applyMatrix4(o.matrixWorld)); } });
    if (B.isEmpty()) return; const s = B.getSize(new T.Vector3()); L.push({p, looks, fills, tone:first.clone(), B, size:s.x*s.y*s.z, deep:0});
  });
  L.sort((a, b) => b.size - a.size);
  L.forEach((a, i) => { const round = L.slice(0, i).filter(b => far(a.tone, b.tone) < LOOK.cut.alike && a.B.intersectsBox(b.B)).pop(); if (!round || round.deep) return;
    a.deep = 1; a.looks.forEach(m => { m.userData.own.multiplyScalar(LOOK.cut.step); m.color.copy(m.userData.own); }); a.fills.forEach(m => m.uniforms.cutCol.value.multiplyScalar(LOOK.cut.step));
    shells.forEach(S => { if (S.id === a.p.id && S.look && S.look.toned) S.look = Object.assign({}, S.look, {c:'#'+new T.Color(S.look.c).multiplyScalar(LOOK.cut.step).getHexString()}); }); });
})();
// an air passage the reader can point at: an invisible turned volume between two walls
const AIR = {};
DATA.parts.forEach(part => {
  const a = part.air; if (!a) return;
  const out = [], inn = [];
  for (let s=a.from; s<=a.to; s+=a.step || 0.5){ out.push([wallAt(a.outer, s) - (a.inset ?? 0.05), s]); inn.push([wallAt(a.inner, s) + (a.inset ?? 0.05), s]); }
  const prof = orient(inn.concat(out.reverse()), true);
  const m = new T.Mesh(revolveGeo(prof, 0, TAU, 72), new T.MeshBasicMaterial({visible:false}));
  m.userData.part = part.id; m.userData.air = true; engine.add(m); pickables.push(m);
  AIR[part.id] = new Set([part.id].concat(a.through || []));
});

/* ---------------- cut ---------------- */
let shellOp = 1, cutFrac = 1, shellPick = true;
function applyCut(s){
  const op = s <= 0.5 ? 1 - 0.86*smooth(s/0.5) : 0.14 + 0.86*smooth((s-0.5)/0.5);
  const cf = s <= 0.5 ? 0 : smooth((s-0.5)/0.38);
  shells.forEach(S => S.build(cf));
  vaneSets.forEach(V => V.build(cf));
  setClips(cf); if (SECT) SECT.show(cf);
  shellOp = op; cutFrac = cf; shellPick = op > 0.6;
  shells.filter(S => S.outer).forEach(S => {
    const mats = Array.isArray(S.mesh.material) ? S.mesh.material : [S.mesh.material];
    mats.forEach(m => { m.opacity = op; m.transparent = true; m.depthWrite = op > 0.985; });
  });
  Object.values(clipLayers).forEach(C => C.mats.forEach(m => { m.opacity = op; m.transparent = true; m.depthWrite = op > 0.985; }));
  outerParts.forEach(id => eachCap(P(id), (m, c, see) => { m.opacity = op*see; m.depthWrite = op > 0.985 && see === 1; }));
  rimMat.uniforms.amount.value = 0.85*(1 - smooth((op-0.3)/0.6)); FADES.forEach(F => { if (F.list) F.was = NaN; });
}

/* ---------------- camera ---------------- */
let CAM = {az:AZ0, el:EL0};
let az = AZ0, el = EL0, pan = 0, viewAnim = null;   // pan: where the view centres along the axis
function viewDist(a, e){   // on the page, a large hero eases back a little when turned toward the angles where it would reach the text (never up close: see turnTo)
  const F = LOOK.view.fit, V = LOOK.view;
  const m = V.az > 0 ? -1 : 1, ao = m*(a - AZ0)/D2R, eo = (e - EL0)/D2R;      // (mirrored when the other end faces the reader)
  return CAM_D*(1 + F[0]*Math.max(0, -3 - ao) + F[1]*Math.max(0, eo) + F[2]*Math.max(0, ao - (F[4] ?? 18)) + F[3]*Math.max(0, -eo));
}
function updateCamera(){
  if (UP) TARGET.y = pan; else TARGET.x = pan;
  const c = Math.cos(el), D = ZM.home ? ZM.dist : viewDist(az, el);
  camera.position.set(TARGET.x + D*c*Math.sin(az), TARGET.y + D*Math.sin(el), TARGET.z + D*c*Math.cos(az));
  camera.lookAt(TARGET); camera.updateMatrixWorld();
  if (ZM.z !== 1 || ZM.applied !== 1 || VR.all){ applyZoomView(); ZM.applied = ZM.z; }
  const right = new T.Vector3(Math.cos(az), 0, -Math.sin(az)), back = new T.Vector3(Math.sin(az), 0, Math.cos(az));
  sun.position.copy(TARGET).addScaledVector(right, -60).addScaledVector(back, 70).add(new T.Vector3(0, 95, 0));
  sun.target.position.copy(TARGET); sun.target.updateMatrixWorld();
}
const tmpV = new T.Vector3();
function projW(v){ tmpV.copy(v).project(camera); return [(tmpV.x*0.5+0.5)*VR.w + VR.x, (-tmpV.y*0.5+0.5)*VR.h + VR.y]; }
function eWorld(r, s, ph){ return eLocal(r, s, ph).applyMatrix4(engine.matrixWorld); }
function projE(r, s, ph){ return projW(eWorld(r, s, ph)); }
let clockOffset = 0; const clock = () => performance.now() + clockOffset;
let lastMotion = -1e9; const bump = () => { lastMotion = clock(); };

/* ================= the motion model: one control, quantities that follow it =================
   The drive is the one hands-on control (0..1, off below its off mark). Quantities follow it through a small fixed
   set of responses: table (a curve of the drive or of another quantity), lag (eases toward a target quantity with
   time constants), sum, pow, abs, pos (the positive part), mul. Spools turn with a quantity; flows, glow, gauges
   and the turning marks read quantities. One spool may be turned by hand while the machine is off. */
const MO = DATA.motion, DRV = MO.drive, STILL = !!MO.still;      // STILL: a body without a control; its quantities run by themselves
const IDLE_L = DRV.idle, START_L = DRV.start, OFF_L = DRV.off ?? DRV.idle*0.5;
const HAND = MO.hand || null;
const Q = {}, QDEF = MO.quantities || {}, QORDER = Object.keys(QDEF);
QORDER.forEach(k => { if (QDEF[k] && (QDEF[k].type === 'latch' || QDEF[k].type === 'state' || QDEF[k].type === 'clock')) QDEF[k].__name = k; });
const EVENTS = (MO.events || []).map(e => Object.assign({on:null}, e));
let HOLD = null;   // the quantities the shown step holds for its moment, until the reader moves the control
let SWEEP = null;  // a step that shows something filling or emptying: its quantity rests at one value, goes to the other, rests there, and does it again
// #at: everything stands still at one moment, for a picture that is the same every time: clocks at their start, a step's stretch at its end;
// #at=0.34: the clock called play at that moment, in a step too
const AT = (m => m ? (m[1] === undefined ? -1 : clamp(+m[1], 0, 1)) : null)(/[#&,]at(?:=([\d.]+))?(?:$|[&,])/.exec(location.hash));
function sweepOn(dt){ if (!SWEEP || !HOLD) return; SWEEP.t += dt; const w = SWEEP.w, T1 = w.seconds || 4; if (AT !== null && AT >= 0 && w.of === 'play'){ HOLD.play = AT; return; } const u = AT !== null ? 1 : RM ? 0.5 : clamp((SWEEP.t % (T1 + 2.7) - 1.1)/T1, 0, 1); HOLD[w.of] = w.from + (w.to - w.from)*u; }
const eng = {lever:START_L, fuelOn:true, leverAnim:null};
/* A position that the reader sets by hand (motion.position). The slider's knob stands at k, 0..1; each place of it is a moment of
   the clock play (way), and each moment of the round has its place on the slider (shows: [moment, place, does the thing stand alike
   there?]). One rule: the knob and the thing always go together. A step that shows a stretch of the clock moves both; when nothing
   plays, the thing stands where the knob is; a hand on the slider ends the playing and takes over from there. */
const POS = MO.position ? Object.assign({}, MO.position, {k:MO.position.opens, to:null, go:null, glide:''}) : null;
const posAt = k => interp(POS.way, k), knobOf = t => interp(POS.shows, t), alikeAt = t => { const S = POS.shows; let i = 0; while (i < S.length - 1 && S[i+1][0] <= t) i++; return !!S[i][2]; };
function letGo(){ HOLD = null; SWEEP = null; POS.glide = ''; }      // what the step shows is over: the thing stands where it is
// the reader moves the knob: at once with the hand (a breath behind it, so that no jump shows), or gently to a named stop
function setPosition(k, gently){
  if (playing) stopPlay();
  letGo(); k = clamp(k, 0, 1);
  if (RM){ POS.k = k; POS.to = POS.go = null; Q.play = posAt(k); return; }
  POS.go = gently ? {from:POS.k, to:k, t0:clock(), dur:260 + 420*Math.abs(k - POS.k)} : null; POS.to = gently ? null : k;
}
// where the clock play stands on a page with a slider
function positionStep(dt){
  let t = Q.play ?? QDEF.play.start; const near = tau => 1 - Math.exp(-dt/tau), h = HOLD && HOLD.play;
  if (AT !== null) t = AT >= 0 ? AT : h ?? QDEF.play.start;
  else if (h !== undefined && h !== null){      // the step's moment: from another place it glides there, the way the slider goes
    POS.to = POS.go = null;
    if (RM) t = h;
    else if (!POS.glide && Math.abs(h - t) <= 0.03) t += (h - t)*near(0.08);
    else {
      if (!POS.glide){ POS.glide = 'way'; POS.k = knobOf(t); }
      if (POS.glide === 'way'){ const k = knobOf(h); POS.k += (k - POS.k)*near(0.14); t = posAt(POS.k); if (Math.abs(k - POS.k) < 0.004) POS.glide = alikeAt(h) || h < t ? 'there' : 'on'; }
      if (POS.glide === 'on'){ t += (h - t)*near(0.14); if (h - t < 0.01) POS.glide = 'there'; }      // (a moment that no place of the slider shows: on through the round)
      if (POS.glide === 'there'){ t = h; POS.glide = ''; }
    }
  } else if (POS.go){ const G = POS.go, u = clamp((clock() - G.t0)/G.dur, 0, 1); POS.k = G.from + (G.to - G.from)*ease(u); t = posAt(POS.k); if (u >= 1) POS.go = null; }
  else if (POS.to !== null){ POS.k += (POS.to - POS.k)*near(0.04); if (Math.abs(POS.to - POS.k) < 5e-4){ POS.k = POS.to; POS.to = null; } t = posAt(POS.k); }
  if (POS.glide !== 'way' && !POS.go && POS.to === null && (AT !== null || h !== undefined && h !== null)) POS.k = knobOf(t);
  return t;
}
function qInput(name){ return name === 'drive' ? eng.lever : Q[name] || 0; }
function qTarget(d){
  switch (d.type){
    case 'table': return interp(d.points, qInput(d.of));
    case 'sum': return d.terms.reduce((a, t) => a + t[1]*qInput(t[0]), 0);
    case 'pow': return (d.scale ?? 1)*Math.pow(Math.max(0, qInput(d.of)), d.exp);
    case 'abs': return Math.abs(qInput(d.of))*(d.scale ?? 1);
    case 'pos': return Math.max(0, qInput(d.of))*(d.scale ?? 1);
    case 'mul': return d.of.reduce((a, n) => a*qInput(n), 1);
    case 'latch': return Math.max(qInput(d.of), Q[d.__name] || 0);   // only ever rises: chopped food stays chopped
    case 'lag': return qInput(d.target);
    case 'cycle': return MECH.table(d.points);
    case 'clock': return Q[d.__name] ?? (d.start || 0);      // goes round by itself: motionStep
    case 'state': return Q[d.__name] ?? (d.start || 0);   // only events (and a step's hold) change it
  }
  return 0;
}
let hand = null;   // the hand-turned spool, while the reader turns it
function motionStep(dt){
  if (eng.leverAnim){
    const a = eng.leverAnim, k = RM ? 1 : clamp((clock() - a.t0)/a.dur, 0, 1);
    setLever(a.from + (a.to - a.from)*ease(k), false, a.keep); if (k >= 1) eng.leverAnim = null;
  }
  sweepOn(dt);
  QORDER.forEach(k => {
    const d = QDEF[k];
    if (POS && k === 'play'){ Q[k] = positionStep(dt); return; }
    if (HOLD && HOLD[k] !== undefined){ const h = HOLD[k], v = Q[k] ?? h; Q[k] = k === 'play' && d.type === 'clock' && SWEEP && h < v ? h : v + (h - v)*(RM ? 1 : 1 - Math.exp(-dt/0.3)); return; }      // (a clock's stretch begins again from its beginning, not backwards)
    if (d.type === 'clock' && AT !== null){ Q[k] = k === 'play' && AT >= 0 ? AT : d.start || 0; return; }
    if (d.type === 'clock'){ const v = Q[k] ?? (d.start || 0), T1 = Array.isArray(d.seconds) ? d.seconds[0] + (d.seconds[1] - d.seconds[0])*clamp(qInput(d.by), 0, 1) : d.seconds; Q[k] = RM ? d.start || 0 : (v + dt/T1) % 1; return; }
    if (d.type !== 'lag'){ Q[k] = qTarget(d); return; }
    if (hand && HAND && SPOOLS[HAND.spool].speed === k) return;   // set by the hand
    const t = qTarget(d), v = Q[k] || 0;
    let tau = eng.fuelOn ? (t > v ? d.up : d.down) : (d.coast && Math.abs(v) > Math.abs(t) ? d.coast : (d.off ?? d.down));
    Q[k] = v + (t - v)*(RM ? 1 : 1 - Math.exp(-dt/tau));
    if (d.snap && Math.abs(Q[k]) < d.snap && (!eng.fuelOn || t === 0)) Q[k] = 0;
  });
  // events: when a quantity passes a value, set the control or a stored state (a kettle switches itself off)
  EVENTS.forEach(ev => {
    const v = qInput(ev.when), on = ev.above !== undefined ? v >= ev.above : v <= ev.below;
    if (on && (ev.on === false || ev.on === null && STILL)) Object.keys(ev.set).forEach(k => {
      if (k === 'drive') eng.leverAnim = {from:eng.lever, to:ev.set[k], t0:clock(), dur:240, keep:true};
      else Q[k] = ev.set[k];
    });
    ev.on = on;
  });
  updateMovers(dt); if (FADES.length) fadeParts(); SWELLS.forEach(w => w.set(qInput(w.by)));
  if (MECH) crankOn(dt);
  Object.values(SPOOLS).forEach(S => {
    if (S.linked) return;
    const w = (Q[S.speed] || 0)*S.max*S.dir;
    const isHand = HAND && SPOOLS[HAND.spool] === S;
    if (isHand){ if (!RM || hand) S.angle += w*TAU*dt*(hand ? 0 : 1); }
    else if (!RM) S.angle += w*TAU*dt;
  });
}
// the crank: at its own speed on the open page, by hand while the machine is off, and stroke by stroke in a step
function crankOn(dt){
  const S = SPOOLS[MECH.driver], w = (Q[S.speed] || 0)*S.max, st = stepIdx >= 0 && !overview && !opening && eng.fuelOn ? STEPS[stepIdx] : null;
  const a = S.angle, byHand = hand && HAND && SPOOLS[HAND.spool] === S;
  if (byHand) MECH.to(a/D2R/S.dir);
  else if (RM) MECH.set(MECH.ref(st));
  else MECH.advance(st && st.crank ? st.crank : null, dt, w, 0.75 + 0.9*Math.abs(Q[S.speed] || 0));
  S.angle = MECH.theta()*D2R*S.dir; if (byHand) hand.target += S.angle - a;      // (what the hand pulls to begins again with the cycle too)
}
function settleQuantities(){ QORDER.forEach(k => { Q[k] = HOLD && HOLD[k] !== undefined ? HOLD[k] : qTarget(QDEF[k]); }); SWELLS.forEach(w => w.set(qInput(w.by))); }
settleQuantities();
const runningQ = () => Q[MO.running] || 0;
function setLever(l, user, keep){
  l = clamp(l, 0, 1);
  eng.lever = l;
  if (user) HOLD = null;   // the reader takes over from the step's moment
  const on = l >= OFF_L;
  if (on !== eng.fuelOn){
    eng.fuelOn = on;
    if (!on && !keep){ stopPlay(); setStepUI(-1); }   // an event (the kettle's own switch) keeps the step
    else if (stepIdx < 0) setStepUI(0);
    bump();
  }
  drawLever();
  if (uiReady) updateGauges();
}
let uiReady = false;
function startEngine(){
  if (eng.fuelOn) return;
  setLever(IDLE_L, false);   // on at once, then the control travels on to a working setting
  eng.leverAnim = {from:IDLE_L, to:START_L, t0:clock(), dur:700};
}
