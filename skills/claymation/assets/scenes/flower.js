// A flower in a little clay pot opens its petals one after another, then closes again.
export const meta = { seconds: 3, light: 'studio', set: { backdrop: 0xd9e8d5 }, lens: { vignette: 0, blur: 0 } };

export function build({ THREE, kit, scene, camera, aspect }) {
  const { sd, op, piece } = kit;
  const potColor = 0xc86f4a;                // terracotta pot
  const stemColor = 0x5f9e57;               // stem and leaves
  const petalColor = 0xf48fb1;              // petals
  const centerColor = 0xf6c343;             // pollen centre

  kit.frame(camera, aspect, { target: [0, 1.05, 0], dir: [0.12, 0.28, 1], width: 2.7, height: 2.7 });

  // Pot, rim, stem and two leaves.
  const pot = piece(sd.cylinder(0, 0.25, 0, 0.32, 0.25, 0.06), [-0.5, -0.05, -0.5, 0.5, 0.65, 0.5], potColor, { floor: 0 });
  const rim = piece(op.rotateX(sd.torus(0, 0.52, 0, 0.33, 0.055), Math.PI / 2), [-0.45, 0.42, -0.45, 0.45, 0.62, 0.45], 0xb85c3d, { floor: null });
  const stem = piece(sd.capsule([0, 0.5, 0], [0, 1.05, 0], 0.04, 0.03), [-0.2, 0.4, -0.2, 0.2, 1.2, 0.2], stemColor, { floor: null });
  const leafL = piece(sd.capsule([0, 0.68, 0], [-0.26, 0.8, 0.02], 0.055, 0.02), [-0.4, 0.55, -0.15, 0.15, 0.95, 0.18], stemColor, { floor: null });
  const leafR = piece(sd.capsule([0, 0.78, 0], [0.28, 0.9, -0.02], 0.055, 0.02), [-0.15, 0.65, -0.18, 0.42, 1.02, 0.15], stemColor, { floor: null });
  scene.add(pot, rim, stem, leafL, leafR);

  // Six petals around a pollen centre. Each petal is scaled from the flower's centre.
  const flower = new THREE.Group();
  flower.position.set(0, 1.18, 0);
  scene.add(flower);

  const petals = [];
  for (let i = 0; i < 6; i++) {
    const petal = piece(
      sd.ellipsoid(0, 0, 0, 0.095, 0.18, 0.06),
      [-0.2, -0.23, -0.15, 0.2, 0.23, 0.15],
      petalColor,
      { floor: null }
    );
    petal.rotation.z = (i * Math.PI * 2) / 6;
    petals.push(petal);
    flower.add(petal);
  }
  const centre = piece(sd.sphere(0, 0, 0, 0.115), [-0.22, -0.22, -0.22, 0.22, 0.22, 0.22], centerColor, { floor: null });
  flower.add(centre);

  // Called twelve times a second with the time in seconds.
  return {
    update(t) {
      const p = (((t % meta.seconds) + meta.seconds) % meta.seconds) / meta.seconds;
      const bloom = 0.5 - 0.5 * Math.cos(p * Math.PI * 2); // closed -> open -> closed
      petals.forEach((petal, i) => {
        const open = Math.max(0, Math.min(1, bloom * 1.25 - i * 0.045));
        const scale = 0.32 + 0.68 * open;
        petal.scale.set(scale, scale, scale);
        petal.rotation.z = (i * Math.PI * 2) / 6 + 0.12 * (1 - open);
      });
      flower.position.y = 1.18 + 0.015 * Math.sin(p * Math.PI * 4);
      stem.rotation.z = 0.012 * Math.sin(p * Math.PI * 2);
      leafL.rotation.z = 0.03 * Math.sin(p * Math.PI * 2);
      leafR.rotation.z = -0.03 * Math.sin(p * Math.PI * 2);
    },
  };
}
