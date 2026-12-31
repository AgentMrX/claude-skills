// "A tiny terracotta moon rover rocks on its wheels while its yellow aerial pulses beside a blue clay relay station."
export const meta = {
  seconds: 3, fps: 12, loop: true, light: 'studio',
  set: { backdrop: 0xa9bad1, size: 5 },
  lens: { focus: 0.52, band: 0.34 },
};

export function build({ THREE, kit, scene, camera, aspect }) {
  const { sd, op, piece, eye } = kit;
  const fit = (a) => kit.frame(camera, a, { target: [0, 0.68, 0], dir: [0.24, 0.44, 1], width: 3.9, height: 2.4 });
  fit(aspect);

  const rover = new THREE.Group();
  const shell = piece(op.blend(0.05,
    sd.ellipsoid(0, 0.33, 0, 0.52, 0.31, 0.33),
    sd.ellipsoid(0, 0.69, 0, 0.31, 0.31, 0.28)),
  [-0.65, -0.08, -0.48, 0.65, 1.08, 0.48], 0xc9664b, { seed: 8, detail: 32, material: { hand: 1 } });
  rover.add(shell);
  const wheel = piece(sd.ellipsoid(0, 0, 0, 0.15, 0.21, 0.21),
    [-0.19, -0.25, -0.25, 0.19, 0.25, 0.25], 0x414a4a, { seed: 6, detail: 22 });
  for (const side of [-1, 1]) {
    const e = eye(0.081);
    e.position.set(side * 0.125, 0.7, 0.245);
    rover.add(e);
    const tyre = wheel.clone();
    tyre.position.set(side * 0.44, 0.19, 0.05);
    tyre.rotation.z = side * 0.08;
    rover.add(tyre);
  }
  const aerial = piece(sd.capsule([0, 0, 0], [0.09, 0.27, 0], 0.035, 0.035),
    [-0.1, -0.1, -0.1, 0.22, 0.4, 0.1], 0x55686a, { detail: 20 });
  aerial.position.set(0.05, 0.94, 0);
  rover.add(aerial);
  const signal = piece(sd.sphere(0, 0, 0, 0.13), [-0.17, -0.17, -0.17, 0.17, 0.17, 0.17],
    0xe8ca69, { detail: 20, seed: 5 });
  signal.position.set(0.14, 1.22, 0);
  rover.add(signal);
  scene.add(rover);

  const station = new THREE.Group();
  const tower = piece(op.blend(0.07,
    sd.ellipsoid(0, 0.15, 0, 0.35, 0.15, 0.29),
    sd.capsule([0, 0.2, 0], [0, 0.84, 0], 0.1, 0.1)),
  [-0.43, -0.05, -0.38, 0.43, 1.02, 0.38], 0x627e9a, { detail: 28, seed: 9 });
  station.add(tower);
  const dish = piece(op.carve(0.025,
    sd.ellipsoid(0, 0, 0, 0.32, 0.26, 0.14),
    sd.ellipsoid(0, 0.015, 0.11, 0.27, 0.22, 0.13)),
  [-0.4, -0.34, -0.21, 0.4, 0.34, 0.21], 0xddd9c9, { detail: 32, seed: 11 });
  const receiver = piece(sd.capsule([0, 0, 0], [0, 0.015, 0.18], 0.035, 0.035),
    [-0.1, -0.11, -0.08, 0.1, 0.12, 0.28], 0xe8ca69, { detail: 18 });
  dish.add(receiver);
  dish.position.set(0, 0.99, 0);
  station.add(dish);
  station.position.set(1.13, 0, -0.36);
  scene.add(station);

  const rock = piece(sd.ellipsoid(0, 0.1, 0, 0.24, 0.15, 0.18),
    [-0.3, -0.06, -0.23, 0.3, 0.3, 0.23], 0x7b8394, { seed: 15, detail: 22 });
  rock.position.set(-1.23, 0, 0.45);
  scene.add(rock);
  const distant = rock.clone();
  distant.position.set(-1.35, 0, -0.65);
  distant.scale.setScalar(0.72);
  scene.add(distant);

  return {
    resize: fit,
    update(t) {
      const a = 2 * Math.PI * t / meta.seconds;
      rover.position.x = -0.43 + 0.22 * Math.sin(a);
      rover.position.y = 0.025 * (1 - Math.cos(3 * a));
      rover.rotation.z = 0.055 * Math.sin(3 * a);
      signal.scale.setScalar(0.9 + 0.1 * Math.sin(2 * a));
      dish.rotation.y = -0.28 + 0.45 * Math.sin(a + 0.6);
    },
  };
}
