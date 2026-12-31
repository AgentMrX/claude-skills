// "A little campfire at dusk: logs in a ring of stones, flames that dance and sparks that float up."
// Change the numbers at the top of build() to see what happens. Every speed is a whole number of turns per loop,
// so the fire always ends where it began.
export const meta = {
  seconds: 3, light: 'golden', set: { backdrop: 0x6a80c8, size: 6 },
  lens: { focus: 0.45, band: 0.3, blur: 2 },
};

export function build({ THREE, kit, scene, set, camera, aspect }) {
  const { sd, op, piece } = kit;
  const STONES = 10, LOGS = 5, COALS = 11, SPARKS = 6;   // how many of each
  const dance = 1;                            // how wild the flames are: 0 stands still, 2 is a windy night
  const flameColors = [0xe8501f, 0xf98a1d, 0xffb01f];   // back, middle and front flames
  const glowColor = 0xffa05c;                 // the light the fire throws on everything around it

  const fit = (a) => kit.frame(camera, a, { target: [0, 0.58, 0], dir: [0.1, 0.4, 1], width: 3.6, height: 2.9,
    tallTarget: [0, 0.62, 0], tallDir: [0.1, 0.62, 1], tallWidth: 2.85, tallHeight: 3 });
  fit(aspect);
  set.key.shadow.normalBias = 0.006;          // shadows start right where a stone meets the ground

  // Where the stones go: a ring, a little uneven.
  const places = Array.from({ length: STONES }, (_, i) => {
    const a = ((i + 0.5) / STONES) * Math.PI * 2, far = 0.92 + 0.03 * Math.sin(i * 2.1);
    return { x: Math.sin(a) * far, z: Math.cos(a) * far, turn: a + 0.25 * Math.sin(i * 2.4), size: 0.95 + 0.12 * Math.sin(i * 1.9) };
  });

  // A round of grass with bare earth in the middle, one flat piece of clay in two colours,
  // darker in the crook under each stone. Three pines stand at the back.
  const grass = new THREE.Color(0x6f9f68), earth = new THREE.Color(0x7d5c4c), mixed = new THREE.Color(), { smoothstep } = THREE.MathUtils;
  scene.add(piece(sd.cylinder(0, 0, 0, 1.65, 0.08, 0.07), [-1.85, -0.14, -1.85, 1.85, 0.2, 1.85], 0, { seed: 2, detail: 28, dents: 6,
    paint: (x, y, z) => {
      const near = Math.min(...places.map((s) => Math.hypot(x - s.x, z - s.z)));
      return mixed.copy(earth).lerp(grass, smoothstep(Math.hypot(x, z) + 0.05 * Math.sin(Math.atan2(x, z) * 7), 1.08, 1.2)).multiplyScalar(0.35 + 0.65 * smoothstep(near, 0.14, 0.38));
    } }));
  const pine = piece(op.blend(0.03, sd.cone(0, 0.2, 0, 0.38, 0.12, 0.42, 0.07), sd.cone(0, 0.5, 0, 0.3, 0.08, 0.38, 0.06), sd.cone(0, 0.78, 0, 0.21, 0.03, 0.4, 0.04), sd.cylinder(0, 0.14, 0, 0.08, 0.14, 0.03)),
    [-0.5, -0.08, -0.5, 0.5, 1.28, 0.5], 0x3f7f78, { seed: 4, dents: 5, lumps: 1.2 });
  for (const [x, z, size, turn] of [[-1.1, -0.8, 1.1, 0], [-0.55, -1.2, 0.85, 2], [1.05, -0.9, 0.95, 4]]) {
    const tree = pine.clone(); tree.position.set(x, 0.05, z); tree.scale.setScalar(size); tree.rotation.y = turn; scene.add(tree);
  }

  // The ring of stones: three of them, cloned and turned.
  const stones = [0x9aa0a8, 0x7f8796, 0xb0aeaa].map((color, i) => piece(op.blend(0.08, sd.ellipsoid(0.03, 0.08, 0, 0.21, 0.13 + 0.015 * i, 0.17), sd.ellipsoid(-0.09, 0.1, 0.02, 0.13, 0.12, 0.13)),
    [-0.36, -0.12, -0.28, 0.36, 0.36, 0.28], color, { seed: 5 + i, flats: 9, lumps: 1.6, floor: 0.06 }));
  places.forEach(({ x, z, turn, size }, i) => {
    const stone = stones[i % 3].clone(); stone.position.set(x, 0.01, z); stone.rotation.y = turn; stone.scale.setScalar(size); scene.add(stone);
  });

  // One log, sculpted along z with bark grooves and pale rings painted on the sawn end, then leaned in five times.
  const R = 0.125, LONG = 0.68, grooves = [];
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2, x = Math.cos(a) * (R + 0.004), y = Math.sin(a) * (R + 0.004);
    grooves.push(sd.coil([[x, y, 0.05], [x * 0.98 + 0.01, y, LONG / 2], [x, y, LONG - 0.05]], 0.016, 0.012));
  }
  const logShape = op.carve(0.015, op.move(op.rotateX(sd.cylinder(0, 0, 0, R, LONG / 2, 0.03), Math.PI / 2), 0, 0, LONG / 2), op.union(...grooves));
  const bark = new THREE.Color(0x74503c), wood = new THREE.Color(0xe6c08a), ring = new THREE.Color(0xb98a55);
  const log = piece(logShape, [-0.2, -0.2, -0.07, 0.2, 0.2, LONG + 0.07], 0, { seed: 9, floor: null, detail: 140, lumps: 0.8,
    paint: (x, y, z) => { const r = Math.hypot(x, y); return z < LONG - 0.03 || r > R - 0.018 ? bark : mixed.copy(wood).lerp(ring, 0.5 + 0.5 * Math.cos(r * 150)); } });
  for (let i = 0; i < LOGS; i++) {
    const a = ((i + 0.5) / LOGS) * Math.PI * 2, lean = 0.3, one = log.clone(), arm = new THREE.Group();
    one.rotation.set(lean, 0, 0); one.rotateZ(i * 1.3);                       // the sawn end is low, the other in the fire
    one.position.set(0, 0.05 + R * Math.cos(lean) + LONG * Math.sin(lean), 0.06);
    arm.rotation.y = a; arm.add(one); scene.add(arm);
  }

  // Glowing coals heaped where the flames come up: the same stones again, small and red hot.
  const coal = kit.clay(0x7a2a1c, { vertexColors: true }); coal.emissive.set(0xff4a12); coal.emissiveIntensity = 0.35;
  for (let i = 0; i < COALS; i++) {
    const a = (i / COALS) * Math.PI * 2, far = i % 2 ? 0.4 : 0.32, one = new THREE.Mesh(stones[i % 3].geometry, coal);
    one.position.set(Math.sin(a) * far, 0.05, Math.cos(a) * far); one.rotation.y = i * 2.2; one.scale.setScalar(0.52 + 0.08 * Math.sin(i * 1.7)); scene.add(one);
  }

  // Flames: a fat drop whose tip curls to one side. It is clay with a little light of its own, one sculpt per colour.
  const tongue = op.blend(0.1, sd.ellipsoid(0, 0.2, 0, 0.2, 0.2, 0.15), sd.coil([[0, 0.24, 0], [0.03, 0.42, 0], [-0.02, 0.6, 0], [0.07, 0.78, 0]], 0.17, 0.02));
  const flames = flameColors.map((color, i) => {
    const flame = piece(tongue, [-0.34, -0.08, -0.26, 0.34, 0.9, 0.26], color, { seed: 20 + i, floor: null, ao: 0, dents: 1, detail: 60 });
    flame.material.emissive.set(color); flame.material.emissiveIntensity = 0.65; flame.castShadow = false;
    return flame;
  });
  // [colour, x, z, size, turns per loop, where in its dance it starts]
  const licks = [[0, 0, -0.1, 1.6, 3, 0], [0, -0.25, -0.04, 1.2, 4, 0.3], [0, 0.26, -0.04, 1.28, 3, 0.6],
    [1, -0.1, 0.06, 1.2, 4, 0.8], [1, 0.14, 0.07, 1.05, 3, 0.15], [2, 0.02, 0.15, 0.96, 4, 0.5]].map(([c, x, z, size, turns, start], i) => {
    const mesh = flames[c].clone(); mesh.position.set(x, 0, z); scene.add(mesh);
    return { mesh, size, turns, start, side: i % 2 ? -1 : 1 };
  });
  const sparks = Array.from({ length: SPARKS }, () => { const s = flames[2].clone(); scene.add(s); return s; });

  // The light it throws comes from in front of the flames, so that the logs and stones we see turn warm.
  const fire = new THREE.PointLight(glowColor, 3, 6, 1.6); fire.position.set(0, 0.8, 0.75); scene.add(fire);

  return {
    resize: fit,
    update(t) {
      const p = t / meta.seconds, wave = (turns, start = 0) => Math.sin((p * turns + start) * Math.PI * 2);
      for (const { mesh, size, turns, start, side } of licks) {
        const tall = 1 + dance * (0.13 * wave(turns, start) + 0.06 * wave(turns * 2 + 1, start));
        kit.squash(mesh, tall); mesh.scale.multiplyScalar(size);
        mesh.rotation.set(0, (side > 0 ? 0 : Math.PI) + dance * 0.7 * wave(turns - 1, start), dance * 0.09 * wave(turns, start + 0.25));
      }
      sparks.forEach((spark, i) => {                        // a bit of flame breaks off, floats up and burns out
        const q = (p * 2 + i / SPARKS) % 1;
        spark.position.set(0.42 * Math.sin(i * 2.6) + 0.07 * Math.sin(q * 7 + i), 1.25 + q * 0.6, 0.05 * Math.cos(i * 2));
        spark.scale.setScalar(0.17 * Math.sin(Math.PI * Math.min(1, 0.15 + q * 0.85)));
      });
      fire.intensity = 3 + dance * (0.3 * wave(5) + 0.2 * wave(7, 0.2));
    },
  };
}
