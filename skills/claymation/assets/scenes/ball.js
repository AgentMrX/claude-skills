// A clay ball falls, squashes, stretches and bounces back up. The simplest scene to read: tweak a number to see what changes.
export const meta = {
  seconds: 2,                                 // loop length in seconds (whole multiple of bounce duration)
  light: 'studio',
  set: { backdrop: 0xf2e6d0 },                // background colour
  lens: { vignette: 0, blur: 0 },
};

export function build({ kit, scene, camera, aspect }) {
  const { sd, piece } = kit;
  const radius = 0.42;                        // ball size
  const height = 0.9;                         // peak bounce height
  const duration = 1;                         // seconds per bounce

  kit.frame(camera, aspect, { target: [0, 0.9, 0], dir: [0.12, 0.25, 1], width: 2.4, height: 2.4 });

  // The ball rests on y = 0, so kit.squash presses it onto the floor. The box it is made in has a little room to spare.
  const shape = sd.sphere(0, radius, 0, radius), side = radius + 0.18;
  const ball = piece(shape, [-side, -0.1, -side, side, radius * 2 + 0.16, side], 0xe85d4a, { material: { hand: 1 } });
  scene.add(ball);

  // Called twelve times a second: anticipates, stretches up, falls, squashes on landing and settles.
  return {
    update(t) {
      const h = kit.hop(t, duration, height);
      ball.position.y = h.y;
      kit.squash(ball, h.s);
    },
  };
}
