// A little clay rocket shakes on the pad, hops up and lands again. Change a number and see what happens.
export const meta = { seconds: 3, light: 'studio', set: { backdrop: 0xd9e8f5 }, lens: { vignette: 0, blur: 0 } };

export function build({ THREE, kit, scene, camera, aspect }) {
  const { sd, op, piece } = kit;
  const height = 1.05;                        // peak hop height
  const shake = 0.035;                        // launch-pad tremble width
  kit.frame(camera, aspect, { target: [0, 1.24, 0], dir: [0.15, 0.22, 1], width: 3.1, height: 3.1 });

  const rocket = new THREE.Group(); scene.add(rocket);
  // Body, nose cone, and porthole.
  rocket.add(piece(sd.cylinder(0, 0.56, 0, 0.26, 0.4, 0.05), [-0.4, 0.05, -0.4, 0.4, 1.08, 0.4], 0xf4ece1, { floor: null }));
  rocket.add(piece(sd.cone(0, 0.92, 0, 0.26, 0.04, 0.44, 0.04), [-0.4, 0.8, -0.4, 0.4, 1.48, 0.4], 0xd84339, { floor: null }));
  const rim = piece(op.rotateX(sd.torus(0, 0, 0, 0.11, 0.03), Math.PI / 2), [-0.22, -0.22, -0.14, 0.22, 0.22, 0.14], 0x3a4d6b, { floor: null });
  const glass = piece(sd.sphere(0, 0, 0, 0.095), [-0.18, -0.18, -0.18, 0.18, 0.18, 0.18], 0x7cc8e8, { floor: null, material: { shine: 0.9 } });
  rim.position.set(0, 0.66, 0.24); glass.position.set(0, 0.66, 0.215);
  rocket.add(rim, glass);
  // Three fins spaced 120° apart (sculpted once and cloned).
  const finShape = op.blend(0.05, sd.capsule([0.24, 0.46, 0], [0.44, 0.08, 0], 0.055, 0.05), sd.box(0.3, 0.15, 0, 0.14, 0.12, 0.045, 0.035));
  const fin = piece(finShape, [0.06, -0.05, -0.16, 0.6, 0.62, 0.16], 0xd84339, { floor: 0 });
  for (let i = 0; i < 3; i++) {
    const pivot = new THREE.Group(); pivot.rotation.y = (i * Math.PI * 2) / 3 - Math.PI / 6;
    pivot.add(i === 0 ? fin : fin.clone()); rocket.add(pivot);
  }
  // Exhaust flame tucked under the body.
  const flame = piece(op.rotateX(sd.drop(0, 0, 0, 0.14, 0.02, 0.36), Math.PI), [-0.26, -0.48, -0.26, 0.26, 0.22, 0.26], 0xf69b32, { floor: null });
  flame.position.set(0, 0.18, 0); rocket.add(flame);

  // Called twelve times a second: shake on pad -> launch & fall -> squash & settle.
  return {
    update(t) {
      const p = (((t % meta.seconds) + meta.seconds) % meta.seconds) / meta.seconds;
      let y = 0, x = 0, rot = 0, s = 1;
      flame.visible = false;
      if (p < 0.28) {
        const env = Math.sin((p / 0.28) * Math.PI);
        x = shake * env * Math.sin(p * 110); rot = 0.04 * env * Math.sin(p * 95); s = 1 - 0.12 * env;
        flame.visible = p > 0.06; flame.scale.set(0.7, 0.4 + 0.25 * Math.abs(Math.sin(p * 90)), 0.7);
      } else if (p < 0.8) {
        const q = (p - 0.28) / 0.52;
        y = height * 4 * q * (1 - q); s = 1 + 0.1 * Math.sin(q * Math.PI); rot = 0.06 * Math.sin(q * Math.PI * 2);
        flame.visible = true; flame.scale.set(0.95, 0.9 + 0.25 * Math.sin(q * Math.PI * 6), 0.95);
      } else {
        const q = (p - 0.8) / 0.2;
        s = 1 - 0.16 * Math.sin(q * Math.PI) * (1 - q * 0.5);
      }
      rocket.position.set(x, y, 0); rocket.rotation.z = rot; kit.squash(rocket, s);
    },
  };
}
