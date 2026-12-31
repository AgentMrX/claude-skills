// A fat clay rain cloud bobs over a puddle while drops fall into it. Change DROPS or the fall speed to see what happens.
export const meta = { seconds: 3, light: 'rainy', set: { backdrop: 0x9fb7c9 }, lens: { vignette: 0, blur: 0 } };

export function build({ THREE, kit, scene, camera, aspect }) {
  const { sd, op, piece } = kit;
  const DROPS = 8;                          // number of falling drops
  const fallSeconds = 1.2;                  // time for one drop to fall
  const cloudColor = 0x8996a4;
  const dropColor = 0x7fc4ea;
  const puddleColor = 0x6aa9d6;

  kit.frame(camera, aspect, { target: [0, 1.0, 0], dir: [0.12, 0.28, 1], width: 3.0, height: 3.0 });

  // A puddle on the ground.
  const puddle = piece(sd.ellipsoid(0, 0.06, 0, 0.8, 0.07, 0.5), [-1.0, -0.05, -0.7, 1.0, 0.2, 0.7], puddleColor, { floor: 0 });
  scene.add(puddle);

  // The cloud: one soft blob blended from three ellipsoids.
  const cloudShape = op.blend(
    0.12,
    sd.ellipsoid(0, 1.78, 0, 0.62, 0.32, 0.36),
    sd.ellipsoid(-0.46, 1.82, 0.04, 0.34, 0.26, 0.28),
    sd.ellipsoid(0.46, 1.84, -0.03, 0.36, 0.25, 0.29)
  );
  const cloud = piece(cloudShape, [-1.05, 1.35, -0.65, 1.05, 2.2, 0.65], cloudColor, { floor: null });
  scene.add(cloud);

  // Drops fall in a staggered loop. Their x positions stay put; only y changes.
  const drops = [];
  for (let i = 0; i < DROPS; i++) {
    const drop = piece(
      sd.ellipsoid(0, 0, 0, 0.038, 0.07, 0.038),
      [-0.12, -0.14, -0.12, 0.12, 0.14, 0.12],
      dropColor,
      { floor: null }
    );
    drop.position.x = -0.52 + (i / (DROPS - 1)) * 1.04;
    drop.position.z = 0.08 * Math.sin(i * 2.3);
    drops.push(drop);
    scene.add(drop);
  }

  // Called twelve times a second with the time in seconds.
  return {
    update(t) {
      const p = (((t % meta.seconds) + meta.seconds) % meta.seconds) / meta.seconds;
      cloud.position.y = 0.035 * Math.sin(p * Math.PI * 2);
      drops.forEach((drop, i) => {
        const phase = (p + i / DROPS) % 1;
        const fall = (phase * meta.seconds) / fallSeconds;
        const cycle = ((fall % 1) + 1) % 1;
        drop.position.y = 1.38 - cycle * 1.22;
        drop.visible = cycle < 0.88;
        drop.scale.setScalar(0.75 + 0.25 * Math.sin(cycle * Math.PI));
      });
      const ripple = 1 + 0.02 * Math.sin(p * Math.PI * 4);
      puddle.scale.set(ripple, 1, ripple);
    },
  };
}
