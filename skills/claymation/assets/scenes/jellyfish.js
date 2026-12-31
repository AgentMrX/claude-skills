// "A jellyfish out for a swim: its bell squeezes, up it goes, and the arms and tentacles follow a little later."
// Change the numbers at the top of build() to see what happens. Every speed is a whole number of turns per loop,
// so the jellyfish always ends where it began.
export const meta = {
  seconds: 4, light: 'underwater', set: { backdrop: 0x43a9b8, size: 7 },
  lens: { focus: 0.6, band: 0.42, blur: 2.2 },
};

export function build({ THREE, kit, scene, set, camera, aspect }) {
  const { sd, op, piece, clay } = kit;
  const TENTACLES = 9, ARMS = 4, BUBBLES = 9;   // how many of each
  const PULSES = 2;                             // squeezes per loop: a whole number
  const squeeze = 1, trail = 0.075;             // how hard the bell squeezes, and how late the tentacles follow
  const pink = 0xf0808f, cream = 0xffe3cf, lilac = 0xc79be0, apricot = 0xffb27c;

  let lift = 0, closer = 1;                     // on a phone the two small ones swim higher up, over the big one
  const fit = (a) => {
    const high = Math.max(4.2, 2.75 / a);
    lift = a < 1 ? high / 2 - 1.1 : 0; closer = a < 1 ? 0.15 * high * a : 1;
    kit.frame(camera, a, { target: [0, 1.72, 0], dir: [0, 0.09, 1], width: 4.5, height: 3.75,
      tallTarget: [0, 1.75, 0], tallDir: [0, 0.12, 1], tallWidth: 2.75, tallHeight: 4.2 });
  };
  fit(aspect);
  // The lamp stands above and a little in front, and a soft warm one beside the camera keeps the pinks pink.
  set.key.position.set(-1.2, 8.5, 4); set.key.intensity = 2.6;
  const front = new THREE.DirectionalLight(0xffe2d6, 1.15); front.position.set(1.5, 2, 6); scene.add(front);

  // Bending clay. path(y) says where the middle of a piece goes at height y of its shape at rest, and how wide it is
  // there: [x, y, z, width]. Finger marks stay where they are on the clay, because the material knows the shape at rest.
  const STEPS = 40;
  const bendy = (mesh) => {
    const g = mesh.geometry;
    if (!g.attributes.rest) { g.setAttribute('rest', g.attributes.position.clone()); g.setAttribute('restNormal', g.attributes.normal.clone()); }
    g.computeBoundingBox();
    const { min: { y: low }, max: { y: high } } = g.boundingBox, step = (high - low) / STEPS;
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, (low + high) / 2, 0), (high - low) + 1);
    return (path) => {
      const { position, normal, rest, restNormal } = g.attributes, p = position.array, n = normal.array, r = rest.array, m = restNormal.array;
      // The path is asked for at a few heights, with its slope, and every point takes its place between two of them.
      const at = Array.from({ length: STEPS + 3 }, (_, i) => path(low + (i - 1) * step)), way = new Float64Array((STEPS + 1) * 8);
      for (let j = 0; j <= STEPS; j++) for (let k = 0; k < 4; k++) { way[j * 8 + k] = at[j + 1][k]; way[j * 8 + 4 + k] = (at[j + 2][k] - at[j][k]) / (2 * step); }
      for (let i = 0; i < r.length; i += 3) {
        const x = r[i], z = r[i + 2], h = Math.min(STEPS - 1e-6, Math.max(0, (r[i + 1] - low) / step)), j = Math.floor(h), f = h - j, e = 1 - f, a = j * 8, b = a + 8;
        const w = way[a + 3] * e + way[b + 3] * f, dw = way[a + 7] * e + way[b + 7] * f, nx = m[i] / w, nz = m[i + 2] / w;
        const dx = way[a + 4] * e + way[b + 4] * f + x * dw, dz = way[a + 6] * e + way[b + 6] * f + z * dw;
        const ny = (m[i + 1] - dx * nx - dz * nz) / (way[a + 5] * e + way[b + 5] * f), l = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1;
        p[i] = x * w + way[a] * e + way[b] * f; p[i + 1] = way[a + 1] * e + way[b + 1] * f; p[i + 2] = z * w + way[a + 2] * e + way[b + 2] * f;
        n[i] = nx / l; n[i + 1] = ny / l; n[i + 2] = nz / l;
      }
      position.needsUpdate = normal.needsUpdate = true;
    };
  };
  const soft = { rest: true, vertexColors: true };

  // The jellyfish, one sculpt per colour of clay. y = 0 is the rim of the bell. fine is 1 for the big one near us,
  // and less for the small ones far away, which have fewer points to bend that way.
  const TOP = 0.78, dome = op.intersect(sd.ellipsoid(0, 0.02, 0, 0.84, 0.78, 0.84), sd.box(0, 1, 0, 2, 1, 2, 0.01));
  const bellShape = op.carve(0.05, dome, sd.ellipsoid(0, -0.06, 0, 0.7, 0.62, 0.7)), ring = (n, f) => Array.from({ length: n }, (_, i) => f((i / n) * Math.PI * 2, i));
  const box = [-0.98, -0.2, -0.98, 0.98, 0.92, 0.98];
  const spots = op.union(...ring(6, (a, i) => sd.sphere(Math.sin(a + 0.4) * 0.6, 0.53 + 0.05 * Math.sin(i * 2), Math.cos(a + 0.4) * 0.6, 0.1 + 0.025 * Math.sin(i * 2.3))), sd.sphere(-0.08, 0.69, 0.4, 0.1), sd.sphere(-0.62, 0.36, 0.45, 0.06), sd.sphere(0.66, 0.4, 0.34, 0.07));
  const smile = sd.coil(Array.from({ length: 13 }, (_, i) => { const u = i / 6 - 1; return [u * 0.1, 0.17 + 0.06 * u * u, 0.82 - 0.022 * u * u]; }), 0.017);
  const LONG = 1.5, REACH = 1.3;
  const sculpted = (fine) => {
    const bellPieces = [
      piece(bellShape, box, pink, { seed: 3, detail: 60 * fine, dents: 5, lumps: 0.9, floor: null, material: { ...soft, shine: 0.55 } }),
      piece(op.skin(bellShape, spots, 0.02, 0.025), box, cream, { seed: 4, detail: 70 * fine, dents: 0, lumps: 0.4, floor: null, material: soft }),
      piece(op.blend(0.05, sd.torus(0, 0.01, 0, 0.785, 0.085), ...ring(12, (a) => sd.ellipsoid(Math.sin(a) * 0.8, -0.045, Math.cos(a) * 0.8, 0.135, 0.13, 0.13))), box, 0xffb0b4, { seed: 5, detail: 60 * fine, dents: 3, lumps: 0.6, floor: null, material: { ...soft, shine: 0.55 } }),
      piece(smile, [-0.2, 0.1, 0.7, 0.2, 0.3, 0.9], 0x7a2f45, { seed: 6, detail: 130 * fine, dents: 0, lumps: 0.2, floor: null, material: soft }),
      piece(op.skin(bellShape, op.union(...[-1, 1].map((s) => sd.sphere(s * 0.36, 0.23, 0.74, 0.085))), 0.018, 0.02), [-0.6, 0.05, 0.4, 0.6, 0.45, 0.95], 0xf9718a, { seed: 7, detail: 90 * fine, dents: 0, lumps: 0.3, floor: null, material: soft }),
    ];
    const tentacle = piece(op.blend(0.03, sd.coil([[0, 0.02, 0], [0.012, -LONG / 2, 0], [0, -LONG, 0]], 0.046, 0.026), sd.sphere(0, -LONG, 0, 0.046)),
      [-0.13, -LONG - 0.12, -0.13, 0.13, 0.13, 0.13], lilac, { seed: 8, detail: 90 * fine, dents: 0, lumps: 0.7, floor: null, material: soft });
    // An arm is a stack of little skirts, each tipped another way, so that its edge comes out frilly.
    const frills = Array.from({ length: 13 }, (_, i) => { const k = 1 - i / 18; return op.move(op.rotateY(op.rotateZ(sd.ellipsoid(0.03 * k, 0, 0, 0.15 * k, 0.04, 0.13 * k), 0.45), i * 2.2), 0, -0.06 - i * 0.1, 0); });
    const arm = piece(op.blend(0.03, sd.coil([[0, 0.02, 0], [0, -REACH / 2, 0], [0, -REACH, 0]], 0.06, 0.035), ...frills),
      [-0.26, -REACH - 0.14, -0.26, 0.26, 0.14, 0.26], 0xffd3c8, { seed: 9, detail: 75 * fine, dents: 0, lumps: 0.4, floor: null, material: soft });
    arm.material.emissive.set(0xff9c96); arm.material.emissiveIntensity = 0.16;      // they hang in the shade of the bell, and still catch the eye
    for (const m of [...bellPieces, tentacle, arm]) bendy(m);        // remembers the shape at rest, which the copies share
    return { bellPieces, tentacle, arm };
  };
  const near = sculpted(1), distant = sculpted(0.6);

  const turn = Math.PI * 2;
  const jellyfish = ({ x: X, y: Y, z: Z, size = 1, start = 0, colors = null, parts = near }) => {
    const { bellPieces, tentacle, arm } = parts;
    const body = new THREE.Group(); body.scale.setScalar(size); scene.add(body);
    const copy = (mesh, color) => {
      const g = mesh.geometry.clone(); g.attributes.rest = mesh.geometry.attributes.rest; g.attributes.restNormal = mesh.geometry.attributes.restNormal;
      const one = new THREE.Mesh(g, color ? clay(color, { ...soft, shine: 0.5, detail: 0.6, scale: 2 }) : mesh.material); one.castShadow = one.receiveShadow = true; body.add(one); return bendy(one);
    };
    // The swim at p (0 to 1 round the loop). The bell closes fast and opens slowly, and the push comes just after.
    const closed = (p) => { const a = (p * PULSES + start) * turn; return 0.5 - 0.5 * Math.cos(a + 0.6 * (1 - Math.cos(a))); };
    const swim = (p) => {
      const slow = (p + start) * turn;
      return { x: 0.13 * Math.sin(slow), y: 0.17 * Math.sin(slow - 0.6) + 0.3 * closed(p - 0.09), lean: -0.11 * Math.cos(slow), k: squeeze * (closed(p) - 0.45) };
    };
    const shape = (k, y) => [0, y * (1 + 0.24 * k) - 0.05 * k, 0, 1 - 0.3 * k * Math.max(0, 1 - y / TOP) ** 0.8 - 0.05 * k];
    const bell = bellPieces.map((m, i) => copy(m, colors?.[i]));
    const eyes = [-1, 1].map((s) => { const e = new THREE.Mesh(new THREE.SphereGeometry(0.062, 24, 16), kit.bead(0x1d1420)); e.userData.side = s; e.castShadow = true; body.add(e); return e; });

    // A strand hangs from a place on the bell. Every bit of it goes where that place was a moment ago, longer ago the
    // farther down it is, so the squeeze and the push travel along it like a wave.
    const strand = (mesh, color, a, far, y0, flare, i) => ({ bend: copy(mesh, color), path: (p) => {
      const now = swim(p), c = Math.cos(now.lean), s = Math.sin(now.lean);
      return (y) => {
        const down = -y, then = swim(p - trail * down), [, up, , w] = shape(then.k, y0), out = far * w + flare * down;
        const wave = 0.11 * Math.min(1, down * 1.2) * Math.sin((p * PULSES - down * 0.75 + i * 0.29) * turn);
        const bx = Math.sin(a) * out + wave * Math.cos(a * 1.7), bz = Math.cos(a) * out + wave * Math.sin(a * 1.7);
        const wx = then.x - now.x + bx * Math.cos(then.lean) - up * Math.sin(then.lean), wy = then.y - now.y + bx * Math.sin(then.lean) + up * Math.cos(then.lean) - down;
        return [wx * c + wy * s, wy * c - wx * s, bz, 1];
      };
    } });
    const strands = [...ring(TENTACLES, (a, i) => strand(tentacle, colors?.[5] ?? [lilac, apricot][i % 2], a + 0.2, 0.74, 0, 0.1, i)),
      ...ring(ARMS, (a, i) => strand(arm, colors?.[1], a + 0.5, 0.24, 0.3, 0.06, i + 0.5))];
    return (p) => {
      const { x, y, lean, k } = swim(p);
      body.position.set(X * closer + x * size, Y + y * size + (Z ? lift : 0), Z); body.rotation.z = lean;
      for (const bend of bell) bend((h) => shape(k, h));
      for (const e of eyes) { const [, h, , w] = shape(k, 0.33); e.position.set(e.userData.side * 0.215 * w, h, 0.755 * w); }
      for (const { bend, path } of strands) bend(path(p));
    };
  };
  const swimmers = [jellyfish({ x: 0, y: 2.1, z: 0 }),
    jellyfish({ x: -2.15, y: 2.6, z: -2.2, size: 0.42, start: 0.35, parts: distant, colors: [0x86b8d8, 0xd8ecec, 0xa6cfe0, 0x3a5a80, 0x7ba0d8, 0xa9c4e4] }),
    jellyfish({ x: 2.2, y: 2.35, z: -1.8, size: 0.5, start: 0.7, parts: distant, colors: [0xe9b56a, 0xf6e8c4, 0xf2cb8a, 0x80502c, 0xe88f5c, 0xf0cfa0] })];

  // The sea floor: sand in ripples that turns the colour of the water far away.
  const ground = new THREE.PlaneGeometry(18, 10, 120, 70).rotateX(-Math.PI / 2).translate(0, 0, -0.6), tint = new Float32Array(ground.attributes.position.count * 3);
  const sand = new THREE.Color(0xe3c795), water = new THREE.Color(0x43a9b8), mixed = new THREE.Color(), { smoothstep } = THREE.MathUtils;
  for (let i = 0; i < tint.length / 3; i++) {
    const x = ground.attributes.position.getX(i), z = ground.attributes.position.getZ(i), r = Math.sin(z * 7 + 1.2 * Math.sin(x * 1.3) + 0.5 * Math.sin(x * 3.1));
    ground.attributes.position.setY(i, 0.09 + 0.022 * r + 0.06 * kit.noise3(x * 0.6, 0, z * 0.6, 3));
    mixed.copy(sand).multiplyScalar(0.92 + 0.08 * r).lerp(water, smoothstep(-z, 0.4, 3.6)).toArray(tint, i * 3);
  }
  ground.setAttribute('color', new THREE.BufferAttribute(tint, 3)); ground.computeVertexNormals();
  const floor = new THREE.Mesh(ground, clay(0xffffff, { vertexColors: true, scale: 2.4, shine: 0.1 })); floor.receiveShadow = true; scene.add(floor);

  // Daylight falling in from the surface.
  for (const [x, z, wide, lean] of [[-2.4, -3, 0.75, 0.24], [-0.3, -3.4, 0.55, 0.2], [2.2, -3.2, 0.85, 0.17]]) {
    const shaft = new THREE.CylinderGeometry(wide * 0.35, wide, 7, 32, 8, true), fade = new Float32Array(shaft.attributes.position.count * 3);
    for (let i = 0; i < fade.length; i++) fade[i] = smoothstep(shaft.attributes.position.getY((i / 3) | 0), -2.6, 2.5);
    shaft.setAttribute('color', new THREE.BufferAttribute(fade, 3));
    const light = new THREE.Mesh(shaft, kit.glow(0xc8fff2, { strength: 0.2, edge: 1.6, vertexColors: true })); light.position.set(x, 3.2, z); light.rotation.z = -lean; scene.add(light);
  }

  // Kelp, corals and stones, each sculpted once and copied. The kelp sways, slower than the jellyfish.
  const HIGH = 1.7, leaves = Array.from({ length: 9 }, (_, i) => op.move(op.rotateY(op.rotateZ(sd.ellipsoid(0.17, 0, 0, 0.19, 0.075, 0.035), 0.55), i * 2.5), 0, 0.25 + i * 0.165, 0));
  const kelp = piece(op.blend(0.025, sd.coil([[0, -0.05, 0], [0.03, HIGH / 2, 0], [0, HIGH, 0]], 0.05, 0.035), ...leaves), [-0.45, -0.15, -0.45, 0.45, HIGH + 0.15, 0.45], 0x4f9a6a, { seed: 12, detail: 46, dents: 0, lumps: 0.5, material: soft });
  bendy(kelp);
  const weeds = [[-1.75, -1.3, 1.15, 0x4f9a6a], [-2.25, -0.9, 0.85, 0x7fb45c], [-2.75, -1.6, 1.4, 0x3f8a72], [1.85, -1.2, 0.75, 0x7fb45c], [2.75, -1.0, 0.95, 0x4f9a6a], [3.2, -1.9, 1.5, 0x3f8a72], [-1.1, -2.4, 0.95, 0x3f8a72], [1.15, -2.6, 1.05, 0x3f8a72]].map(([x, z, size, color], i) => {
    const g = kelp.geometry.clone(), one = new THREE.Mesh(g, clay(color, soft)); one.castShadow = one.receiveShadow = true;
    one.position.set(x, 0, z); one.scale.setScalar(size); one.rotation.y = i * 0.3; scene.add(one);
    const bend = bendy(one);
    return (p) => bend((y) => { const h = Math.max(0, y); return [0.11 * h * Math.sin((p - h * 0.22 + i * 0.13) * turn), y, 0.05 * h * Math.cos((p - h * 0.2 + i * 0.2) * turn), 1]; });
  });
  const branch = (from, to) => sd.coil([from, [from[0] * 0.35 + to[0] * 0.65, (from[1] + to[1]) / 2, (from[2] + to[2]) / 2], to], 0.075, 0.055);
  const coral = piece(op.blend(0.05, sd.ellipsoid(0, 0, 0, 0.22, 0.12, 0.18), branch([0, 0, 0], [0.05, 0.85, 0]), branch([0, 0.1, 0], [-0.4, 0.52, 0.06]), branch([0.02, 0.2, 0], [0.42, 0.68, -0.04]),
    branch([-0.24, 0.27, 0.03], [-0.24, 0.72, -0.04]), branch([0.26, 0.42, 0], [0.24, 0.84, 0.05]), branch([0.28, 0.38, 0], [0.56, 0.42, 0.1]), branch([-0.3, 0.3, 0.03], [-0.56, 0.34, -0.03])),
    [-0.7, -0.2, -0.35, 0.7, 1, 0.35], 0xe8705a, { seed: 14, detail: 60, lumps: 1.2 });
  const stone = piece(op.blend(0.1, sd.ellipsoid(0, 0.1, 0, 0.36, 0.24, 0.28), sd.ellipsoid(0.22, 0.06, 0.06, 0.24, 0.17, 0.2)), [-0.5, -0.24, -0.42, 0.6, 0.46, 0.42], 0x6f8f98, { seed: 15, detail: 44, flats: 8, lumps: 1.5 });
  const star = piece(op.blend(0.05, ...ring(5, (a) => sd.capsule([0, 0.05, 0], [Math.sin(a) * 0.2, 0.03, Math.cos(a) * 0.2], 0.075, 0.04))), [-0.32, -0.08, -0.32, 0.32, 0.2, 0.32], 0xf2a04e, { seed: 16, detail: 80, lumps: 0.8 });
  for (const [mesh, x, z, size, r] of [[coral, -1.95, -0.6, 1, 0.3], [coral, 2.15, -0.45, 1.15, 2.4], [coral, 2.75, 1.0, 1.1, 0.9], [stone, -2.3, 0.15, 1.1, 0.4], [stone, 1.55, -0.7, 1.2, 2], [stone, -2.55, 1.25, 1.2, 1.3], [stone, 2.9, 0.1, 0.8, 4],
    [stone, 0.4, -1.8, 0.9, 1], [star, 1.05, 0.55, 1, 0.3], [star, -1.0, 0.75, 0.75, 1],
    [stone, -0.7, 1.55, 0.42, 0.5], [stone, -0.42, 1.68, 0.22, 2], [stone, 0.85, 1.5, 0.3, 3.4], [stone, 0.1, 1.2, 0.16, 1.2]]) {
    const one = mesh.clone(); one.position.set(x, 0.03, z); one.scale.setScalar(size); one.rotation.y = r; scene.add(one);
  }

  const bubble = piece(sd.sphere(0, 0, 0, 0.09), [-0.15, -0.15, -0.15, 0.15, 0.15, 0.15], 0xd3f1ee, { seed: 20, detail: 90, lumps: 0.6, dents: 1, floor: null, material: { shine: 1 } });
  const bubbles = Array.from({ length: BUBBLES }, () => { const one = bubble.clone(); scene.add(one); return one; });

  return {
    resize: fit,
    update(t) {
      const p = t / meta.seconds;
      for (const pose of [...swimmers, ...weeds]) pose(p);
      bubbles.forEach((one, i) => {                       // three strings of them, growing as they rise
        const q = (p + (i * 0.37) % 1) % 1, column = i % 3;
        one.position.set([-1.4, -3.1, 2.65][column] + 0.07 * Math.sin(q * 14 + i), 0.15 + q * 3.7, [-0.5, -1.3, -0.5][column]);
        one.scale.setScalar((0.5 + 0.6 * q) * smoothstep(q, 0, 0.06) * (1 - smoothstep(q, 0.94, 1)));
      });
    },
  };
}
