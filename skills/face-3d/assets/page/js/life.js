// What makes the head alive: glances, blinks, breath and the small sway of a real head. Everything stops for tests and for people who want
// calm.
import * as THREE from 'three';

/** 0 below a, 1 above b, a soft way between */
const smooth = (a, b, x) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};
const hold = (a, b, x) => Math.min(b, Math.max(a, x)), DEG = 180 / Math.PI;

/** small movements that keep the head alive: blinks, breath, wandering eyes */
export class Life {
  /** everything at rest, first blink after a moment */
  constructor() {
    Object.assign(this, { t: 0, blink: { at: -1, next: 2.2 }, jump: { x: 0, y: 0, tx: 0, ty: 0, next: 1 }, eye: [0, 0],
      pose: { yaw: 0, pitch: 0, roll: 0 }, mouse: { x: 0, y: 0, on: 0 }, soft: { x: 0, y: 0 } });
    addEventListener('pointermove', e => {
      Object.assign(this.mouse, { x: e.clientX / innerWidth * 2 - 1, y: 1 - e.clientY / innerHeight * 2, on: e.pointerType === 'mouse'
        || e.buttons ? 1 : 0 });
    });
    addEventListener('pointerup', e => { if (e.pointerType !== 'mouse') this.mouse.on = 0; });
    document.documentElement.addEventListener('mouseleave', () => { this.mouse.on = 0; });
  }

  /** where the eyes want to look to meet the viewer or the pointer, in degrees */
  aim(cam, follow) {
    if (!follow) return [0, 0];
    const eye = new THREE.Vector3(0, 3.7, 8), e = new THREE.Vector3(), reach = Math.min(1, 60 / cam.position.distanceTo(eye));
    e.set(this.soft.x * 21 * cam.aspect * reach, this.soft.y * 30 * reach, 0).applyQuaternion(cam.quaternion).add(cam.position).sub(eye);
    // seen from the side the head looks ahead
    const yaw = Math.atan2(e.x, e.z) * DEG, pitch = Math.atan2(e.y, Math.hypot(e.x, e.z)) * DEG, near = 1 - smooth(40, 75, Math.abs(yaw));
    return [hold(-34, 34, yaw) * near, hold(-24, 24, pitch) * near];
  }

  /**
   * one step. set = values of the sliders, still = no movement of its own.
   *  returns {blink, gaze: [yaw, pitch] on top of the mood, head: {yaw, pitch, roll}, breath,
   *  near: turn of both eyes towards a close viewer}
   */
  step(dt, cam, set, follow, still) {
    const idle = still ? 0 : set.idle, J = this.jump, B = this.blink, k = 1 - Math.exp(-dt * 7);
    this.t += still ? 0 : dt;
    const t = this.t, on = follow && !still && this.mouse.on;
    this.soft.x += ((on ? this.mouse.x : 0) - this.soft.x) * k;
    this.soft.y += ((on ? this.mouse.y : 0) - this.soft.y) * k;
    if (still) this.soft.x = this.soft.y = 0;
    const [ax, ay] = this.aim(cam, follow);
    if (idle > 0) {  // the eyes never rest on one point: tiny jumps, now and then a larger one
      J.next -= dt;
      if (J.next < 0) {
        const big = Math.random() < .18;
        Object.assign(J, { tx: (Math.random() - .5) * (big ? 5 : 1.4) * idle, ty: (Math.random() - .5) * (big ? 2.6 : .9) * idle,
          next: .35 + Math.random() * 1.7 });
      }
      const q = 1 - Math.exp(-dt * 55);
      J.x += (J.tx - J.x) * q;
      J.y += (J.ty - J.y) * q;
    } else J.x = J.y = 0;
    const want = { yaw: ax * .24 + set.turn + idle * (.75 * Math.sin(t * .43) + .4 * Math.sin(t * .91 + 1)),
      pitch: ay * .22 + set.nod + idle * (.45 * Math.sin(t * .37 + 2) + .25 * Math.sin(t * 1.42 + .4)), roll: set.tilt + idle * .45
        * Math.sin(t * .31 + 4) };
    const c = Math.hypot(want.yaw, want.pitch * 1.2, want.roll * 1.4), m = c > 60 ? (48 + c * .2) / c : 1, f = still ? 1 : 1
      - Math.exp(-dt * 5), P = this.pose;
    // turning, nodding and tilting share the range of a real neck
    for (const a of ['yaw', 'pitch', 'roll']) P[a] += (want[a] * m - P[a]) * f;
    const g = still ? 1 : 1 - Math.exp(-dt * 30), fold = 1 - smooth(40, 75, Math.abs(P.yaw)) * .5;
    this.eye[0] += (hold(-36, 36, (ax - (P.yaw - set.turn)) * fold + set.lookX) - this.eye[0]) * g;
    this.eye[1] += (hold(-28, 26, (ay - (P.pitch - set.nod)) * fold + set.lookY) - this.eye[1]) * g;
    let shut = set.blink;
    if (!still && set.often > 0) {
      if (B.at < 0 && (B.next -= dt) < 0) B.at = 0;
      if (B.at >= 0) {                                               // closes in 75 ms, rests 30 ms, opens in 185 ms
        B.at += dt;
        const b = B.at < .075 ? smooth(0, .075, B.at) : B.at < .105 ? 1 : 1 - smooth(.105, .29, B.at);
        shut = Math.max(shut, b);
        if (B.at > .29) Object.assign(B, { at: -1, next: Math.random() < .12 ? .12 : (1.8 + Math.random() * 4.6) / set.often });
      }
    }
    const near = follow ? Math.atan(3.1 / cam.position.distanceTo(new THREE.Vector3(0, 3.7, 8))) * DEG : 0;
    return { blink: shut, gaze: [this.eye[0] + J.x, this.eye[1] + J.y], head: P, breath: idle * .07 * (Math.sin(t * 1.42) + .15
      * Math.sin(t * 2.84 + .7)), near };
  }

  /** a mood change often comes with a blink */
  nudge() { if (this.blink.at < 0 && Math.random() < .5) this.blink.at = 0; }
}
