// The light: four sets, and the sliders that turn, lift, warm and soften them.
import * as THREE from 'three';

const V = (x, y, z) => new THREE.Vector3(x, y, z), UP = V(0, 1, 0);
const box = (dir, w, h, col) => ({ dir, w, h, col });             // a soft box: direction, half width and height (as tangent), colour
const luma = c => .2126 * c[0] + .7152 * c[1] + .0722 * c[2];
const step = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

// Directions: +x = right in the picture, +y up, +z towards the viewer. size = radius of the lamp. room = above, level, below.
export const SETS = {
  Studio: {
    expo: .80, look: [1.04, 1.18, 1.34], pupil: .94, back: [1, 1, 1], keySH: .25,
    key: { dir: [-.62, .52, .72], col: [1.62, 1.50, 1.38], size: .10 }, rim: { dir: [.80, .34, -.62], col: [.92, 1.02, 1.14], size: .10 },
    fill: { dir: [.70, .02, .70], col: [.13, .14, .15], size: .35 }, room: [[.166, .180, .194], [.094, .115, .126], [.072, .076, .072]],
    boxes: [box([-.55, .50, .72], .27, .34, [13, 12.2, 11.4]), box([.9, .12, .55], .30, .95, [1.5, 1.6, 1.75]),
      box([.80, .34, -.62], .25, .8, [6, 6.6, 7.4]), box([-.85, .3, -.6], .18, .8, [2.6, 2.8, 3.0]),
        box([0, 1, .12], .7, .5, [1.5, 1.5, 1.5])],
  },
  Window: {
    expo: .76, look: [1.04, 1.16, 1.28], pupil: .88, back: [1.04, 1.06, 1.08], keySH: .4,
    key: { dir: [-.92, .22, .38], col: [1.70, 1.76, 1.86], size: .16 }, rim: { dir: [.55, .5, -.75], col: [.42, .42, .44], size: .2 },
    fill: { dir: [.8, .1, .5], col: [.10, .095, .085], size: .4 }, room: [[.24, .235, .225], [.18, .175, .17], [.13, .105, .08]],
    boxes: [box([-.90, .38, .50], .20, .27, [13, 13.6, 14.6]), box([-.62, .38, .86], .17, .27, [12, 12.6, 13.6]),
      box([-.90, -.08, .50], .20, .24, [9, 9.4, 10]), box([-.62, -.08, .86], .17, .24, [8, 8.4, 9]), box([.95, .05, .1], .9, .7,
        [.30, .27, .24])],
  },
  Evening: {
    expo: 1.0, look: [1.03, 1.16, 1.26], pupil: 1.18, back: [.70, .70, .74], keySH: .3,
    key: { dir: [.70, .20, .62], col: [1.95, 1.20, .66], size: .07 }, rim: { dir: [-.80, .30, -.55], col: [.62, .92, 1.45], size: .12 },
    fill: { dir: [-.7, .15, .65], col: [.09, .125, .18], size: .4 }, room: [[.055, .06, .075], [.05, .06, .075], [.06, .045, .03]],
    boxes: [box([.70, .20, .62], .16, .22, [22, 13, 6.4]), box([-.85, .2, .45], .35, .6, [.55, .8, 1.2]),
      box([-.80, .30, -.55], .25, .9, [2.6, 4.0, 6.4]), box([.5, .6, -.7], .2, .2, [5, 3, 1.4])],
  },
  Camera: {                                                       // the light of the videos; look.sh in the pack replaces most of it
    expo: 1, cam: 1, look: [1, 1, 1], pupil: 1, back: [.92, .92, .92], keySH: .45,
    key: { dir: [-.14, .74, .66], col: [.62, .59, .55], size: .34 }, rim: { dir: [.3, .4, -.86], col: [.10, .10, .11], size: .3 },
    fill: { dir: [.55, .30, .78], col: [.10, .10, .10], size: .40 }, room: [[.40, .39, .38], [.30, .295, .29], [.19, .185, .18]],
    boxes: [box([-.18, .86, .48], .62, .42, [3.0, 2.9, 2.75]), box([.45, .15, .9], .30, .30, [.9, .95, 1.0])],
  },
};

export const LIGHT0 = { set: 'Studio', around: 0, height: 0, key: 1, fill: 1, back: 1, room: 1, warm: 0, soft: 0, expo: 0 };

/** nine numbers of the basis for a direction, same order as shIrr() in glsl.js */
const basis = n => [1, n.y, n.z, n.x, n.x * n.y, n.y * n.z, 3 * n.z * n.z - 1, n.x * n.z, n.x * n.x - n.y * n.y];

/** lamps, room light and shadow maps */
export class Studio {
  /** U = uniforms shared by all materials; sh = light measured in the videos (9 colours) or empty */
  constructor(U, sh) {
    this.U = U;
    if (sh && sh.length === 9) this.measured(sh);
  }

  /** split the measured light into a lamp that can throw a shadow and a soft rest */
  measured(sh) {
    const p = SETS.Camera, l = sh.map(luma), d = V(l[3], l[1], l[2]), share = .45;
    if (d.length() < 1e-4) return;
    const lamp = d.clone().normalize(), hue = sh[0].map(c => c / Math.max(l[0], 1e-4)), col = hue.map(c => c * d.length() * 2 * share);
    const b = basis(lamp), q = [.25, .5, .5, .5, .9375, .9375, .15625, .9375, .234375];  // the same lamp in the soft light
    p.key = { dir: lamp.toArray(), col, size: .30 };
    p.sh = sh.map((c, i) => c.map((v, j) => v - col[j] * q[i] * b[i]));
    p.boxes[0] = box(lamp.toArray(), .5, .4, col.map(c => c * 5));
    const seen = n => basis(n).reduce((a, f, i) => a.map((v, j) => v + f * sh[i][j]), [0, 0, 0]).map(v => Math.max(v, .02));
    p.room = [seen(UP), seen(V(0, 0, 1)).map((v, i) => (v + seen(V(0, 0, -1))[i]) / 2), seen(V(0, -1, 0))].map(c => c.map(v => v * .8));
  }

  /** the boxes as three axes each, ready for the shader */
  static boxes(p, first = 1) {
    const o = { N: [], R: [], U: [], C: [] };
    for (let i = 0; i < 6; i++) {
      const b = p.boxes[i] || box([0, 1, 0], .001, .001, [0, 0, 0]), n = V(...b.dir).normalize(), r = UP.clone().cross(n);
      if (r.lengthSq() < .01) r.set(1, 0, 0);
      r.normalize();
      const u = n.clone().cross(r);
      o.N.push(n);
      o.R.push(r.multiplyScalar(1 / b.w));
      o.U.push(u.multiplyScalar(1 / b.h));
      o.C.push(V(...b.col).multiplyScalar(i ? 1 : first));
    }
    return o;
  }

  /** the light from one direction, the same formula as envAt() in glsl.js */
  static env(d, o, room, rough) {
    const k = step(0, 1, Math.abs(d.y)), far = d.y > 0 ? room[0] : room[2], c = room[1].map((v, i) => v + (far[i] - v) * k),
      s = .03 + rough * 1.3;
    for (let i = 0; i < 6; i++) {
      const t = d.dot(o.N[i]);
      if (t <= .02) continue;
      const x = Math.abs(d.dot(o.R[i])) / t, y = Math.abs(d.dot(o.U[i])) / t, edge = 1 - step(1 - Math.min(s, .95), 1 + s,
        (x ** 4 + y ** 4) ** .25);
      const e = edge * (.75 + .25 * Math.exp(-(x * x + y * y) * 1.2)) / (1 + rough * 1.5);
      ['x', 'y', 'z'].forEach((a, j) => { c[j] += o.C[i][a] * e; });
    }
    return c;
  }

  /** light on a white surface from all sides, as nine colours, summed over evenly spread directions */
  static gather(p, n = 1500) {
    const o = Studio.boxes(p, p.keySH), sh = Array.from({ length: 9 }, () => [0, 0, 0]), d = V(0, 0, 0);
    const w = [1 / 4 / Math.PI, 1 / 2 / Math.PI, 1 / 2 / Math.PI, 1 / 2 / Math.PI, 15 / 16 / Math.PI, 15 / 16 / Math.PI, 5 / 64 / Math.PI,
      15 / 16 / Math.PI, 15 / 64 / Math.PI];
    for (let i = 0; i < n; i++) {
      const y = 1 - 2 * (i + .5) / n, r = Math.sqrt(1 - y * y), a = i * 2.399963, k = 4 * Math.PI / n;
      const c = Studio.env(d.set(Math.cos(a) * r, y, Math.sin(a) * r), o, p.room, .05), b = basis(d);
      for (let j = 0; j < 9; j++) for (let q = 0; q < 3; q++) sh[j][q] += c[q] * b[j] * w[j] * k;
    }
    return sh;
  }

  /** a set as the sliders want it: only the main light turns and lifts, all lamps get stronger, warmer and softer */
  static custom(p, S) {
    const turn = new THREE.Quaternion().setFromAxisAngle(UP, S.around * Math.PI / 180), wide = 2.1 ** S.soft, hard = 1 + .3
      * Math.min(0, S.soft);
    const lift = d => {
      const v = V(...d).normalize().applyQuaternion(turn), flat = Math.hypot(v.x, v.z) || 1e-3;
      const e = Math.max(-1.45, Math.min(1.5, Math.asin(Math.max(-1, Math.min(1, v.y))) + S.height * Math.PI / 180));
      return [v.x / flat * Math.cos(e), Math.sin(e), v.z / flat * Math.cos(e)];
    };
    const tint = k => (S.warm < 0 ? [1.21, .965, .79] : [1.32, 1, .62]).map(c => c ** (S.warm * k)),
      mul = (c, f, k) => c.map((v, i) => v * f * tint(k)[i]);
    const room = S.room * hard, all = room * (.62 + .38 * S.key), size = 3 ** S.soft, side = b => (b.dir[2] < -.1 ? S.back : S.fill)
      * (.5 + .5 * S.room);
    return { ...p,
      key: { dir: lift(p.key.dir), col: mul(p.key.col, S.key, 1), size: p.key.size * size },
      rim: { ...p.rim, col: mul(p.rim.col, S.back, .4) },
      fill: { ...p.fill, col: mul(p.fill.col, S.fill * hard, .5) },
      boxes: p.boxes.map((b, i) => (i ? { ...b, col: mul(b.col, side(b), .5) }
        : { dir: lift(b.dir), w: b.w * wide, h: b.h * wide, col: mul(b.col, S.key / wide ** 1.5, 1) })),
      room: p.room.map(c => mul(c, room, .6)), sh: p.sh && p.sh.map(c => mul(c, all, .6)), soft: [.30 * size, .18 * size, S.soft] };
  }

  /** put a light into the uniforms. `turn` (quaternion) moves all of it, for pictures compared with a real frame */
  apply(S, turn) {
    const p = Studio.custom(SETS[S.set] || SETS.Studio, S), U = this.U, b = Studio.boxes(p), sh = p.sh || Studio.gather(p);
    const q = turn || new THREE.Quaternion(), lamps = [p.key, p.rim, p.fill];
    U.uBoxN.value = b.N.map(v => v.applyQuaternion(q));
    U.uBoxR.value = b.R.map(v => v.applyQuaternion(q));
    U.uBoxU.value = b.U.map(v => v.applyQuaternion(q));
    U.uBoxC.value = b.C;
    U.uRoom.value = p.room.map(c => V(...c));
    U.uSH.value = (turn ? Studio.turnSH(sh, q) : sh).map(c => V(...c));
    lamps.forEach((l, i) => {
      U.uLDir.value[i].set(...l.dir).normalize().applyQuaternion(q);
      U.uLCol.value[i].set(...l.col);
      U.uLSize.value[i] = l.size;
    });
    U.uShSoft.value.set(...p.soft);
    U.uExpo.value = p.expo * 2 ** S.expo;
    U.uCam.value = p.cam ? 1 : 0;
    U.uLook.value.set(...p.look);
    this.now = p;
    return p;
  }

  /** soft light seen from a turned head: sample, turn, fit again */
  static turnSH(sh, q, n = 600) {
    const N = [1, 1 / 3, 1 / 3, 1 / 3, 1 / 15, 1 / 15, 4 / 5, 1 / 15, 4 / 15], out = sh.map(() => [0, 0, 0]), back = q.clone().invert();
    for (let i = 0; i < n; i++) {
      const y = 1 - 2 * (i + .5) / n, r = Math.sqrt(1 - y * y), a = i * 2.399963, d = V(Math.cos(a) * r, y, Math.sin(a) * r);
      const b = basis(d), g = basis(d.clone().applyQuaternion(back));
      for (let c = 0; c < 3; c++) {
        const f = g.reduce((s, v, j) => s + v * sh[j][c], 0);
        for (let j = 0; j < 9; j++) out[j][c] += f * b[j] / N[j] / n;
      }
    }
    return out;
  }
}
