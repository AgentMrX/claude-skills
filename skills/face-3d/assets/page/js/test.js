// What a script needs to look at the head: set everything at once, place the camera like a real one, take a picture, measure gaps.
import * as THREE from 'three';
import { Shape, look } from './shape.js';
import { PLAIN } from './settings.js';

// t (a moment in time) is accepted for old scripts and does nothing: a set state never moves
const KNOWN = ['mood', 'strength', 'sliders', 'blink', 'gaze', 'head', 'light', 'sh', 'tone', 'view', 'hair', 'wear', 'beard', 'dye', 'set', 't'];

/** the test interface of one viewer, later window.face3d.test */
export function makeTest(v) {
  const RAD = Math.PI / 180, two = x => (Array.isArray(x) ? x : [x, x]);
  let cam = null;
  const now = () => { v.key = null; v.state.still = false; const s = v.life; v.state.still = true; s.t = s.t || 0; v.pose(0); };
  return {
    get ready() { return v.frames > 1; },

    /** what this head has */
    info() {
      const J = v.J;
      return { stamp: J.stamp, moods: J.moods.map(m => m.key),
        sliders: J.sliders.map(s => ({ id: s.id, min: s.min, max: s.max, pair: s.pair })), wear: Object.keys(v.items),
        hair: v.strands.map(s => ({ name: s.name, count: s.n })), lights: J.light.sets, meta: J.meta, plain: Object.keys(PLAIN),
          points: v.shape.part.skin.n, frames: v.frames, scale: v.scale, pixels: [v.pic.main.width, v.pic.main.height] };
    },

    /** set any part of the state at once: no blend, no idle movement, no pointer. What is left out keeps its value; mood clears the
     *  sliders */
    set(o = {}) {
      const s = v.state, strange = Object.keys(o).filter(k => !KNOWN.includes(k));
      if (strange.length) throw new Error(`face3d.test.set does not know: ${strange.join(', ')}. It knows: ${KNOWN.join(', ')}`);
      s.still = true;
      s.follow = false;
      if (o.mood) v.setMood(o.mood, true);
      if (o.strength != null) s.strength = o.strength;
      for (const [id, x] of Object.entries(o.sliders || {})) two(x).forEach((q, i) => v.put(id, q, i));
      if (o.blink != null) s.blink = two(o.blink);
      if (o.gaze) [v.set.lookX, v.set.lookY] = o.gaze;                // degrees to the person's left, up
      if (o.head) [v.set.turn, v.set.nod, v.set.tilt] = [0, 1, 2].map(i => o.head[i] || 0);
      if (o.sh) v.studio.measured(o.sh);                              // the light of one frame, 9 colours in the head frame
      if (o.light) {
        const l = typeof o.light === 'string' ? { set: o.light } : o.light;
        if (l.set) v.setLight(l.set);
        // fixed: lamps stand still beside the camera
        v.lightTurn = l.fixed && cam ? new THREE.Quaternion().setFromRotationMatrix(cam.matrixWorld) : null;
        for (const k in l) if (PLAIN[k]) v.set[k] = l[k];
      }
      if (o.tone) { v.setTone = o.tone; }
      if (o.view) s.surface = o.view;
      if (o.hair != null) s.hair = !!o.hair;
      for (const [k, on] of Object.entries(o.wear || {})) if (v.items[k]) v.setWear(k, on, true);
      if (o.beard != null) v.set.beard = o.beard;                      // mm
      if (o.dye) v.dye(o.dye);                                         // factor on the colour of the scalp hair, r g b
      for (const [k, x] of Object.entries(o.set || {})) if (PLAIN[k]) v.set[k] = x;  // any other control by its name
      v.applyLight();
      if (o.tone) v.U.uCam.value = o.tone === 'Camera' ? 1 : 0;
      now();
      return true;
    },

    /** {R, t, f, cx, cy, w, h, crop} = a solved camera (head frame, cm, pixels), or {yaw, pitch, dist, fov, target} round the head */
    camera(o) {
      cam = new THREE.PerspectiveCamera(o.fov || 25, 1, 1, 400);
      cam.updateProjectionMatrix = () => {};
      if (o.R) {
        const R = o.R.flat(), m = new THREE.Matrix4().set(R[0], R[1], R[2], o.t[0], R[3], R[4], R[5], o.t[1], R[6], R[7], R[8], o.t[2], 0,
          0, 0, 1);
        const [x, y, w, h] = o.crop || [0, 0, o.w, o.h], n = cam.near, f = cam.far;
        cam.matrixWorld.copy(v.head.matrix).multiply(m.invert());
        cam.projectionMatrix.set(2 * o.f / w, 0, 1 - 2 * (o.cx - x) / w, 0, 0, 2 * o.f / h, 2 * (o.cy - y) / h - 1, 0, 0, 0,
          -(f + n) / (f - n), -2 * f * n / (f - n), 0, 0, -1, 0);
        cam.size = [w, h];
      } else {
        const a = (o.yaw || 0) * RAD, e = (o.pitch || 0) * RAD, d = o.dist || 85, t = new THREE.Vector3(...(o.target || [0, 0, 2]));
        cam.position.set(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)).multiplyScalar(d).add(t);
        cam.up.set(0, 1, 0);
        cam.lookAt(t);
        cam.updateMatrix();
        cam.matrixWorld.copy(cam.matrix);
        cam.angle = (o.fov || 25) * RAD / 2;
      }
      cam.matrixAutoUpdate = cam.matrixWorldAutoUpdate = false;
      cam.matrixWorld.decompose(cam.position, cam.quaternion, cam.scale);
      return true;
    },

    /** picture as data address, exactly w x h pixels, without panel */
    render(w, h) {
      const c = cam || v.cam;
      if (c.angle) c.projectionMatrix.makePerspective(-Math.tan(c.angle) * w / h, Math.tan(c.angle) * w / h, Math.tan(c.angle),
        -Math.tan(c.angle), 1, 400);
      c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
      c.matrixWorldInverse.copy(c.matrixWorld).invert();
      return v.shoot(w, h, c).toDataURL('image/png');
    },

    /** smallest free space in cm; below zero = one goes into the other. open: gap between the lids, turned: faces of the skin that
     *  look inwards */
    minGap() {
      const p = v.shape.part.skin, out = { lids: 9, teeth: 9, glasses: 9, open: {}, turned: 0 }, tile = p.geo.attributes.tile.array;
      for (const e of ['L', 'R']) {
        const E = v.shape.eye[e], g = look(v.gaze[e]), l = v.shape.lidLine(e);
        for (const i of E.ids) {
          const d = [0, 1, 2].map(q => p.pos[i * 3 + q] - E.c[q]), r = Math.hypot(...d);
          if (d[2] > .1 * E.r && r < 1.4 * E.r && tile[i] < 2) out.lids = Math.min(out.lids,
            r - Shape.ball(E, (d[0] * g[0] + d[1] * g[1] + d[2] * g[2]) / r));
        }
        out.open[e] = Math.max(...l.up.slice(2, 7).map((y, i) => y - l.lo[i + 2]));
      }
      const t = v.J.jaw.tooth * 3, low = v.shape.part.teeth_lo;
      v.shape.lips.forEach((W, row) => W.ids.forEach((i, k) => {
        if (!W.outer[k]) return;                                       // the inner side of a rolled lip may lie on the edge of the teeth
        const o = row ? [0, 1, 2].map(q => low.pos[t + q] - low.rest[t + q]) : [0, 0, 0], y = p.pos[i * 3 + 1] - o[1], x = p.pos[i * 3]
          - o[0] - W.c[0], z = p.pos[i * 3 + 2] - o[2] - W.c[1];
        const wall = y > W.y[0] && y < W.y[1] && tile[i] < 1 ? Shape.wall(W, x, z, y) : 0;
        if (wall > 0) out.teeth = Math.min(out.teeth, Math.hypot(x, z) - wall);
      }));
      const over = turned(p.idx, p.pos, p.rest, tile);
      out.turned = over;
      for (const g of Object.values(v.items)) if (g.glasses && g.group.visible) out.glasses = Math.min(out.glasses, clearance(v, g));
      return out;
    },
  };
}

/** number of outer triangles that a movement has turned by more than 100 degrees against the calm head: folds that cut through each
 *  other */
function turned(idx, pos, rest, tile) {
  const n = (s, a, b, c) => {
    const u = [0, 1, 2].map(q => s[b + q] - s[a + q]), w = [0, 1, 2].map(q => s[c + q] - s[a + q]);
    return [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
  };
  let count = 0;
  for (let i = 0; i < idx.length; i += 3) {
    const [a, b, c] = [idx[i] * 3, idx[i + 1] * 3, idx[i + 2] * 3];
    if (tile[idx[i]] > 0) continue;
    const m = n(pos, a, b, c), k = n(rest, a, b, c), l = Math.hypot(...m) * Math.hypot(...k);
    if (l > 1e-9 && m[0] * k[0] + m[1] * k[1] + m[2] * k[2] < -.17 * l) count++;
  }
  return count;
}

/** smallest signed distance from the glasses to the skin in front of the ears */
function clearance(v, g) {
  const p = v.shape.part.skin, cell = .5, grid = new Map(), key = (x, y, z) => `${x | 0},${y | 0},${z | 0}`, at = a => (a + 40) / cell;
  for (let i = 0; i < p.n; i++) {
    const [x, y, z] = [p.pos[i * 3], p.pos[i * 3 + 1], p.pos[i * 3 + 2]], k = key(at(x), at(y), at(z));
    if (y > -2 && y < 7) grid.has(k) ? grid.get(k).push(i) : grid.set(k, [i]);
  }
  g.group.updateMatrix();
  const a = g.group.children[0].geometry, q = new THREE.Vector3(), used = new Set(a.index.array);
  let least = 9;
  for (const j of used) {
    q.fromBufferAttribute(a.attributes.position, j).applyMatrix4(g.group.matrix);
    let best = 1, sign = 1;
    for (let x = -1; x < 2; x++) for (let y = -1; y < 2; y++) for (let z = -1; z < 2;
      z++) for (const i of grid.get(key(at(q.x) + x, at(q.y) + y, at(q.z) + z)) || []) {
      const d = [q.x - p.pos[i * 3], q.y - p.pos[i * 3 + 1], q.z - p.pos[i * 3 + 2]], l = Math.hypot(...d);
      if (l < best) { best = l; sign = d[0] * p.nor[i * 3] + d[1] * p.nor[i * 3 + 1] + d[2] * p.nor[i * 3 + 2]; }
    }
    least = Math.min(least, sign < 0 ? sign : best);
  }
  return least;
}
