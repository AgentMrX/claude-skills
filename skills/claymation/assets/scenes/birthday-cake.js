// "A birthday cake by its own candlelight, one slice already cut: the flames flicker, and duck when a draught goes by."
// Change the numbers at the top of build() to see what happens. Every speed is a whole number of turns per loop,
// so the flames always end where they began.
export const meta = {
  seconds: 3, light: 'golden', set: { backdrop: 0x8a86b8, size: 6 },
  lens: { focus: 0.5, band: 0.34, blur: 2 },
};

export function build({ THREE, kit, scene, camera, aspect }) {
  const { sd, op, piece } = kit;
  const CANDLES = 5;                          // how old somebody is today: 1 to 8 fit
  const flicker = 1;                          // how restless the flames are: 0 stands still, 2 is an open window
  const candleColors = [0x6fb7d6, 0xf4c04e, 0x8cc58a, 0xe98a5b, 0xb394d6];
  const icing = 0xee8ca4, cream = 0xfbeeda, cherryRed = 0xc93240;
  const sponge = new THREE.Color(0xe8b56c), jam = new THREE.Color(0xc23a4c), side = new THREE.Color(cream);

  const fit = (a) => kit.frame(camera, a, { target: [0.16, 0.48, 0.12], dir: [0.1, 0.5, 1], width: 3.9, height: 2.75,
    tallTarget: [0.4, 0.5, 0.1], tallDir: [0.1, 0.7, 1], tallWidth: 3.4, tallHeight: 3 });
  fit(aspect);

  // The cake is one round, and the slice is the wedge that was cut out of it, so the two always match.
  const R = 0.82, H = 0.58, CUT = 0.6, HALF = 0.36;       // radius, height, which way the cut faces, half its angle
  const wedge = (x, y, z) => {                              // the tip is rounded, as clay cannot be cut to nothing
    const across = Math.abs(x * Math.cos(CUT) - z * Math.sin(CUT)), along = x * Math.sin(CUT) + z * Math.cos(CUT) - 0.05 / Math.sin(HALF);
    return (across * Math.sin(HALF) + along * Math.cos(HALF) < 0 ? Math.hypot(across, along) : across * Math.cos(HALF) - along * Math.sin(HALF)) - 0.05;
  };
  // What stays and what comes away. The icing hangs a hair over the sponge, so the two never share a surface.
  const stays = (f, over = 0) => op.carve(0.025, f, op.inflate(wedge, -over)), taken = (f, over = 0) => op.carve(0.025, f, (x, y, z) => 0.012 - over - wedge(x, y, z));
  const round = sd.cylinder(0, H / 2, 0, R, H / 2, 0.06);
  const drips = Array.from({ length: 15 }, (_, i) => {
    const a = (i / 15) * Math.PI * 2 + 0.1 * Math.sin(i * 2.3), x = Math.sin(a) * R, z = Math.cos(a) * R;
    return sd.capsule([x, H, z], [x, H - 0.17 - 0.09 * Math.sin(i * 2.6), z], 0.07, 0.06);
  });
  const top = op.skin(round, op.blend(0.07, sd.cylinder(0, H + 0.02, 0, R + 0.1, 0.09, 0.03), ...drips), 0.045, 0.035);
  // Inside the cream there is sponge with a line of jam through the middle: painted, so it shows wherever you cut.
  const layers = (x, y, z) => (Math.hypot(x, z) > R - 0.05 ? side : Math.abs(y - 0.27) < 0.035 ? jam : sponge);
  const box = [-0.96, -0.08, -0.96, 0.96, H + 0.14, 0.96];
  const cake = new THREE.Group(), slice = new THREE.Group(), PLATE = 0.1;
  cake.add(piece(stays(round), box, 0, { seed: 3, detail: 80, lumps: 0.5, paint: layers }),
    piece(stays(top, 0.014), box, icing, { seed: 4, detail: 64, lumps: 0.5, dents: 0, material: { shine: 0.6 } }));
  slice.add(piece(taken(round), box, 0, { seed: 3, detail: 80, lumps: 0.5, paint: layers }),
    piece(taken(top, 0.014), box, icing, { seed: 4, detail: 64, lumps: 0.5, dents: 0, material: { shine: 0.6 } }));

  // A swirl of cream with a cherry on it, once for every slice. The first one is on the piece that was cut.
  const swirl = new THREE.Group(), SWIRLS = 9;
  swirl.add(piece(op.blend(0.02, sd.torus(0, 0.035, 0, 0.065, 0.045), sd.torus(0.004, 0.085, 0, 0.04, 0.036), sd.ellipsoid(0, 0.06, 0, 0.07, 0.06, 0.07)),
    [-0.15, -0.05, -0.15, 0.15, 0.16, 0.15], cream, { seed: 6, detail: 90, lumps: 0.6, dents: 0, floor: null }),
  piece(sd.sphere(0, 0.17, 0, 0.078), [-0.11, 0.06, -0.11, 0.11, 0.28, 0.11], cherryRed, { seed: 7, detail: 90, lumps: 0.6, dents: 1, floor: null, material: { shine: 0.8 } }),
  piece(sd.coil([[0, 0.23, 0], [0.015, 0.29, 0], [0.06, 0.345, 0.01]], 0.012, 0.015), [-0.04, 0.2, -0.04, 0.1, 0.38, 0.05], 0x6d7a3a, { seed: 8, detail: 130, lumps: 0.2, dents: 0, floor: null }));
  for (let i = 0; i < SWIRLS; i++) {
    const a = CUT + (i / SWIRLS) * Math.PI * 2, one = swirl.clone();
    one.position.set(Math.sin(a) * 0.63, H + 0.035, Math.cos(a) * 0.63); one.rotation.y = i * 2.1;
    (i ? cake : slice).add(one);
  }

  // Two plates from one sculpt. The slice stands on the small one, turned so that its layers face us.
  const plate = piece(op.carve(0.02, sd.cylinder(0, 0.055, 0, 1.12, 0.055, 0.04), sd.cylinder(0, 0.13, 0, 0.98, 0.035, 0.02)),
    [-1.2, -0.06, -1.2, 1.2, 0.16, 1.2], 0x5f9ea0, { seed: 9, detail: 34, lumps: 0.4, material: { shine: 0.6 } });
  const small = plate.clone(); small.scale.set(0.44, 0.7, 0.44); small.position.set(1.48, 0, 0.74);
  cake.position.y = PLATE; scene.add(plate, small, cake);
  const served = new THREE.Group(); slice.position.set(-Math.sin(CUT) * 0.5, 0, -Math.cos(CUT) * 0.5);
  served.add(slice); served.position.set(1.48, 0.07, 0.74); served.rotation.y = -1.75; served.scale.setScalar(0.92); scene.add(served);

  // Candles: a fat roll of white clay with a coloured stripe wound round it, one sculpt painted in each colour.
  const roll = kit.sculpt(kit.handmade(sd.cylinder(0, 0.17, 0, 0.05, 0.2, 0.02), { seed: 11, size: 0.12, amount: 0.004, dents: 0 }), [-0.08, -0.06, -0.08, 0.08, 0.4, 0.08], { detail: 230, floor: 0 });
  const wax = kit.clay(0xffffff, { vertexColors: true, shine: 0.5 }), white = new THREE.Color(0xfaf1e2);
  const wick = piece(sd.capsule([0, 0.35, 0], [0.004, 0.41, 0], 0.012), [-0.04, 0.32, -0.04, 0.04, 0.44, 0.04], 0x3a2c28, { seed: 12, detail: 150, lumps: 0, floor: null });

  // A flame gives off light, so it is not lit like clay: pale yellow at the root, orange at the tip, and a soft halo.
  const flameShape = kit.sculpt(sd.drop(0, 0.045, 0, 0.055, 0.008, 0.17), [-0.09, -0.04, -0.09, 0.09, 0.26, 0.09], { detail: 150, ao: 0 });
  const root = new THREE.Color(0xfff0b0), heart = new THREE.Color(0xffc240), tip = new THREE.Color(0xff7a1c), mixed = new THREE.Color(), { smoothstep } = THREE.MathUtils;
  kit.paintGeometry(flameShape, (x, y) => mixed.copy(root).lerp(heart, smoothstep(y, 0.02, 0.1)).lerp(tip, smoothstep(y, 0.1, 0.22)));
  const burning = new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false });
  const halo = new THREE.Mesh(new THREE.SphereGeometry(0.19, 24, 16), kit.glow(0xffa040, { strength: 0.3, edge: 4 })); halo.position.y = 0.09;
  const flames = Array.from({ length: CANDLES }, (_, i) => {
    const a = CUT + 0.6 + (CANDLES > 1 ? i / (CANDLES - 1) : 0.5) * (Math.PI * 2 - 1.2);       // round the ring, clear of the cut
    const stripe = new THREE.Color(candleColors[i % candleColors.length]);
    const candle = new THREE.Group(), flame = new THREE.Group(), turn = (v) => v - Math.floor(v);
    const stick = new THREE.Mesh(kit.paintGeometry(roll.clone(), (x, y, z) => (turn(Math.atan2(z, x) / (Math.PI * 2) + y * 7) < 0.5 ? stripe : white)), wax);
    stick.castShadow = stick.receiveShadow = true;
    flame.add(new THREE.Mesh(flameShape, burning), halo.clone()); flame.position.y = 0.4;
    candle.add(stick, wick.clone(), flame); candle.position.set(Math.sin(a) * 0.35, H + 0.03, Math.cos(a) * 0.35);
    candle.rotation.set(0.05 * Math.sin(i * 2.4), i * 1.9, 0.05 * Math.cos(i * 1.7)); cake.add(candle);
    return { flame, x: Math.sin(a) * 0.35, face: -i * 1.9, turns: 3 + (i % 2), start: (i * 0.37) % 1 };
  });
  // The light they throw comes from a little in front, so that the icing and the slice we see turn warm.
  const glow = new THREE.PointLight(0xffa850, 2, 5, 1.6); glow.position.set(0.1, 1.55, 0.7); scene.add(glow);

  // Behind: two presents, one sculpt with its ribbon painted on. In front: confetti on the table.
  const parcel = sd.box(0, 0.3, 0, 0.34, 0.3, 0.34, 0.05), loop = (s) => Array.from({ length: 17 }, (_, i) => {
    const a = (i / 16) * Math.PI * 2, out = 0.12 * (1 - Math.cos(a));
    return [s * out, 0.62 + out * 0.4 + 0.065 * Math.sin(a), 0];
  });
  for (const [x, z, size, turn, paper, ribbon] of [[-1.5, -0.75, 1, 0.45, 0x5b86b8, 0xf2c25a], [1.3, -1.2, 0.85, -0.35, 0xc8606a, 0xf6e6cc]]) {
    const wrap = new THREE.Color(paper), band = new THREE.Color(ribbon), gift = new THREE.Group();
    gift.add(piece(parcel, [-0.42, -0.08, -0.42, 0.42, 0.68, 0.42], 0, { seed: 14, detail: 60, paint: (px, py, pz) => (Math.min(Math.abs(px), Math.abs(pz)) < 0.06 ? band : wrap) }),
      piece(op.blend(0.02, sd.coil(loop(1), 0.035), sd.coil(loop(-1), 0.035), sd.sphere(0, 0.63, 0, 0.055)), [-0.32, 0.52, -0.1, 0.32, 0.82, 0.1], ribbon, { seed: 15, detail: 80, lumps: 0.4, dents: 0, floor: null }));
    gift.position.set(x, 0, z); gift.rotation.y = turn; gift.scale.setScalar(size); scene.add(gift);
  }
  const dots = candleColors.map((color, i) => piece(sd.ellipsoid(0, 0.012, 0, 0.045, 0.02, 0.04), [-0.08, -0.03, -0.08, 0.08, 0.06, 0.08], color, { seed: 30 + i, detail: 110, lumps: 0.5, dents: 0 }));
  for (const [i, [x, z]] of [[-1.75, 0.35], [-1.45, 0.75], [-1.2, 1.1], [-0.75, 1.2], [-0.3, 1.38], [0.2, 1.3], [0.62, 1.32], [-1.9, 0.9], [2.1, 0.45], [1.45, 0], [-1.35, 0.15], [-0.95, 1.55]].entries()) {
    const dot = dots[i % dots.length].clone(); dot.position.set(x, 0, z); dot.rotation.y = i * 1.3; scene.add(dot);
  }

  return {
    resize: fit,
    update(t) {
      const p = t / meta.seconds, wave = (turns, start = 0) => Math.sin((p * turns + start) * Math.PI * 2);
      const draught = (x) => flicker * Math.max(0, wave(1, -x * 0.25)) ** 8;           // goes by once a loop, from left to right
      for (const { flame, x, face, turns, start } of flames) {
        kit.squash(flame, 1 + flicker * (0.13 * wave(turns, start) + 0.06 * wave(turns * 2 + 1, start)) - 0.25 * draught(x));
        flame.rotation.set(0, face, -flicker * 0.1 * wave(turns, start + 0.25) - 0.55 * draught(x));
      }
      glow.intensity = 2 + flicker * (0.16 * wave(5) + 0.1 * wave(7, 0.2)) - 0.5 * draught(0);
    },
  };
}
