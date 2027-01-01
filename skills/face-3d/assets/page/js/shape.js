// The moving head: rest shape + mood + sliders + blink, all on the processor, only when something changed.
// Lids stay outside the eyeball, lips outside the teeth. The turn on the neck happens later, in the vertex shader (POSE in glsl.js).
import * as THREE from 'three';

const PARTS = ['skin', 'gums', 'teeth_up', 'teeth_lo'], RAD = Math.PI / 180;
/** 0 below a, 1 above b, a soft way between */
const smooth = (a, b, x) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** direction for degrees to the person's left (yaw) and up (pitch) */
export const look = ([yaw, pitch]) => [Math.sin(yaw * RAD) * Math.cos(pitch * RAD), Math.sin(pitch * RAD), Math.cos(yaw * RAD)
  * Math.cos(pitch * RAD)];

/** the head as numbers: adds moods and sliders to the calm head, keeps lids on the eyes and lips in front of the teeth */
export class Shape {
  /** unpack the meshes and movements and prepare the lids and the lips */
  constructor(pack) {
    const { J, get } = pack;
    this.J = J;
    this.get = get;
    this.part = {};
    for (const k of PARTS) {
      const m = J.meshes[k];
      if (m) this.part[k] = this.mesh(k, m);
    }
    this.morphs = {};
    for (const m of J.morphs) (this.morphs[m.name] ||= []).push({ part: this.part[m.mesh], idx: get(m.idx), d: get(m.d), scale: m.scale });
    this.slider = Object.fromEntries(J.sliders.map(s => [s.id, s]));
    this.mood = Object.fromEntries(J.moods.map(m => [m.key, m]));
    this.prepareEyes();
    this.prepareLips();
    this.hair = [];
  }

  /** arrays and geometry of one part */
  mesh(name, m) {
    const rest = this.get(m.pos), n = rest.length / 3, idx = this.get(m.idx), geo = new THREE.BufferGeometry();
    const weld = m.weld ? this.get(m.weld) : Uint32Array.from({ length: n }, (_, i) => i);
    const p = { name, n, rest, idx, weld, geo, pos: rest.slice(), nor: new Float32Array(n * 3), move: new Float32Array(n * 3),
      soft: new Float32Array(n * 3) };
    p.sum = new Float32Array((weld.reduce((a, b) => Math.max(a, b), 0) + 1) * 3);
    const put = (key, a, size, norm) => { const b = new THREE.BufferAttribute(a, size, norm); geo.setAttribute(key, b); return b; };
    p.aPos = put('position', p.pos, 3).setUsage(THREE.DynamicDrawUsage);
    p.aNor = put('normal', p.nor, 3).setUsage(THREE.DynamicDrawUsage);
    if (m.uv) put('uv', this.get(m.uv), 2);
    for (const [key, size] of [['ao', 2], ['region', 3], ['lid', 4], ['lip', 3], ['extra', 2]]) if (m[key]) put(key, this.get(m[key]), size,
      true);
    for (const key of ['tile', 'part']) if (m[key]) put(key, this.get(m[key]), 1);
    geo.setIndex(new THREE.BufferAttribute(idx, 1));
    (m.groups || []).forEach(g => geo.addGroup(g.start, g.count, g.tile));
    this.normals(p);
    if (m.uv && name === 'skin') put('tangent', this.tangents(p, this.get(m.uv)), 4);
    return p;
  }

  /** smooth normals; points that were split at a texture seam are added up together */
  normals(p) {
    const { pos, idx, weld, sum, nor } = p;
    sum.fill(0);
    for (let i = 0; i < idx.length; i += 3) {
      const a = idx[i] * 3, b = idx[i + 1] * 3, c = idx[i + 2] * 3;
      const ux = pos[b] - pos[a], uy = pos[b + 1] - pos[a + 1], uz = pos[b + 2] - pos[a + 2];
      const vx = pos[c] - pos[a], vy = pos[c + 1] - pos[a + 1], vz = pos[c + 2] - pos[a + 2];
      const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
      for (let k = 0; k < 3; k++) {
        const w = weld[idx[i + k]] * 3;
        sum[w] += x;
        sum[w + 1] += y;
        sum[w + 2] += z;
      }
    }
    for (let i = 0; i < p.n; i++) {
      const w = weld[i] * 3, l = Math.hypot(sum[w], sum[w + 1], sum[w + 2]) || 1;
      nor[i * 3] = sum[w] / l;
      nor[i * 3 + 1] = sum[w + 1] / l;
      nor[i * 3 + 2] = sum[w + 2] / l;
    }
    p.aNor.needsUpdate = true;
  }

  /** direction of growing u along the skin; the fourth number says on which side "up in the picture" lies */
  tangents(p, uv) {
    const t = new Float32Array(p.n * 3), b = new Float32Array(p.n * 3), out = new Float32Array(p.n * 4), { rest, idx, nor } = p;
    for (let i = 0; i < idx.length; i += 3) {
      const [a, k, c] = [idx[i], idx[i + 1], idx[i + 2]], u1 = uv[k * 2] - uv[a * 2], v1 = uv[k * 2 + 1] - uv[a * 2 + 1];
      const u2 = uv[c * 2] - uv[a * 2], v2 = uv[c * 2 + 1] - uv[a * 2 + 1], s = Math.sign(u1 * v2 - u2 * v1);
      for (let q = 0; q < 3; q++) {
        const e = rest[k * 3 + q] - rest[a * 3 + q], f = rest[c * 3 + q] - rest[a * 3 + q], x = (e * v2 - f * v1) * s,
          y = (e * u2 - f * u1) * s;
        for (const j of [a, k, c]) {
          t[j * 3 + q] += x;
          b[j * 3 + q] += y;                                       // v runs down in the pictures, so this points up
        }
      }
    }
    const N = new THREE.Vector3(), T = new THREE.Vector3(), B = new THREE.Vector3();
    for (let i = 0; i < p.n; i++) {
      N.fromArray(nor, i * 3);
      T.fromArray(t, i * 3).addScaledVector(N, -N.dot(T.fromArray(t, i * 3))).normalize();
      B.fromArray(b, i * 3);
      T.toArray(out, i * 4);
      out[i * 4 + 3] = N.clone().cross(T).dot(B) < 0 ? -1 : 1;
    }
    return out;
  }

  /** skin near each eye, with its height over the ball at rest */
  prepareEyes() {
    const { rest, n, geo } = this.part.skin, tile = geo.attributes.tile.array;
    this.eye = {};
    for (const s of ['L', 'R']) {
      const e = this.J.eyes[s], E = { ...e, prof: this.get(e.profile), ids: [], zone: [] }, [cx, cy, cz] = e.c;
      for (let i = 0; i < n; i++) {
        const x = rest[i * 3] - cx, y = rest[i * 3 + 1] - cy, z = rest[i * 3 + 2] - cz, l = Math.hypot(x, y, z);
        if (z < .1 * e.r || l > 2.4 * e.r) continue;
        const d = Math.hypot(x / 2.3, y / (y > 0 ? 1.1 : 1.2)), k = smooth(.1, .5, z / e.r) * (1 - smooth(.72, 1.15, d));
        if (k > 0 || l < 1.45 * e.r) {
          E.ids.push(i);
          E.zone.push(k);
        }
      }
      E.inner = E.ids.map(i => (tile[i] === 3 ? 1 : 0));
      this.eye[s] = E;
    }
  }

  /** radius of the ball in the direction that lies `cos` from its axis; the clear front stands out */
  static ball(E, cos) {
    const a = Math.acos(Math.min(1, Math.max(-1, cos))) / RAD / 3, i = Math.min(E.prof.length - 2, a | 0);
    return E.prof[i] + (E.prof[i + 1] - E.prof[i]) * (a - i);
  }

  /** skin in front of teeth and gums: how far each point may come back, and which points are neighbours */
  prepareLips() {
    const { rest, n, geo, weld, idx, nor } = this.part.skin, tile = geo.attributes.tile.array, local = new Map(), points = [];
    this.lips = [];
    if (!this.J.teethArch) return;
    const near = i => rest[i * 3 + 2] > 5.5 && rest[i * 3 + 1] < 1.5 && rest[i * 3 + 1] > -9 && Math.abs(rest[i * 3]) < 4.8
      && tile[i] !== 3;
    for (let i = 0; i < n; i++) {
      if (!near(i)) continue;
      if (!local.has(weld[i])) local.set(weld[i], points.push([]) - 1);
      points[local.get(weld[i])].push(i);
    }
    for (const row of ['up', 'lo']) {
      const w = this.J.teethArch[row], W = { ...w, map: this.get(w.map), ids: [], keep: [], at: [], outer: [] };
      points.forEach(([i], k) => {
        const dx = rest[i * 3] - w.c[0], dz = rest[i * 3 + 2] - w.c[1], r = Math.hypot(dx, dz);
        const wall = Shape.wall(W, dx, dz, Math.min(w.y[1], Math.max(w.y[0], rest[i * 3 + 1])));
        if (tile[i] === 2 || wall <= 0 || r < wall - .06) return;   // the pocket, floor and roof of the mouth are never in the way
        W.ids.push(i);
        W.at.push(k);
        W.outer.push((nor[i * 3] * dx + nor[i * 3 + 2] * dz) / r > .3);
        W.keep.push(Math.min(Math.max(r - wall, .012), .10));
      });
      this.lips.push(W);
    }
    const sets = points.map(() => new Set()), more = new Uint8Array(points.length);
    for (let t = 0; t < idx.length; t += 3) {
      for (let q = 0; q < 3; q++) {
        const x = local.get(weld[idx[t + q]]), y = local.get(weld[idx[t + (q + 1) % 3]]);
        if (x != null && y != null) { sets[x].add(y); sets[y].add(x); }
        else if (x != null) more[x] = 1;                            // at the border of the zone the push fades to nothing
        else if (y != null) more[y] = 1;
      }
    }
    const nb = Uint32Array.from(sets.flatMap(q => [...q])), from = new Uint32Array(points.length + 1);
    sets.forEach((q, i) => { from[i + 1] = from[i] + q.size; });
    this.lipNet = { points, nb, from, more, need: new Float32Array(points.length), d: new Float32Array(points.length),
      e: new Float32Array(points.length) };
  }

  /** distance of the outer face of the teeth from the middle of the arch, in this direction and at this height */
  static wall(W, dx, dz, y) {
    const [ny, na] = W.size, a = (Math.atan2(dx, dz) / W.wide + 1) / 2 * (na - 1), b = (y - W.y[0]) / (W.y[1] - W.y[0]) * (ny - 1);
    if (a < 0 || a >= na - 1 || b < 0 || b > ny - 1) return 0;
    const i = a | 0, j = Math.min(b | 0, ny - 2), f = a - i, g = b - j, m = W.map, k = j * na + i;
    return (m[k] * (1 - f) + m[k + 1] * f) * (1 - g) + (m[k + na] * (1 - f) + m[k + na + 1] * f) * g;
  }

  /** add one movement; w = strength on the left and right half, or per region of the face */
  add(name, w, into = 'move', region = null) {
    for (const m of this.morphs[name] || []) {
      const { idx, d, scale, part } = m, out = part[into], half = !region && w[0] !== w[1], reg = region
        && part.geo.attributes.region?.array;
      for (let j = 0; j < idx.length; j++) {
        const i = idx[j] * 3, k = j * 3;
        let f = region ? region[0] : w[0];
        if (reg) f = (region[0] * reg[i] + region[1] * reg[i + 1] + region[2] * reg[i + 2]) / 255;
        else if (half) f = w[1] + (w[0] - w[1]) * Math.min(1, Math.max(0, .5 + .28 * part.rest[i]));
        f *= scale;
        out[i] += d[k] * f;
        out[i + 1] += d[k + 1] * f;
        out[i + 2] += d[k + 2] * f;
      }
    }
  }

  /** strength of the shapes that a slider stands for at one value */
  static part(def, v) {
    const from = v >= 0 ? def.pos : def.neg;
    return Object.entries(from).map(([k, f]) => [k, Math.abs(v) * f]);
  }

  /**
   * new shape. s = {moods: [{key, w: [mouth, middle, brow]}], sliders: {id: [l, r]}, start: {id: [l, r]}, blink: [l, r],
   * gaze and rest: {L: [yaw, pitch], R}}; start = slider values the moods stand for, rest = gaze the moods come with
   */
  update(s) {
    for (const p of Object.values(this.part)) {
      p.move.fill(0);
      p.soft.fill(0);
    }
    const w = {}, shut = [...s.blink], jaw = [0, 0], both = (k, i, x) => { (w[k] ||= [0, 0])[i] += x; };
    for (const m of s.moods) if (m.key !== 'neutral') this.add('mood.' + m.key, null, this.mood[m.key].fixed ? 'move' : 'soft', m.w);
    for (const [id, def] of Object.entries(this.slider)) {
      const now = s.sliders[id] || [0, 0], was = s.start[id] || [0, 0];
      for (let i = 0; i < 2; i++) {
        if (now[i] === was[i] || id === 'seal') continue;
        if (def.neg.eyeBlink && now[i] < was[i]) {                  // closing by hand ends in the same closed lid as a blink
          shut[i] = 1 - (1 - shut[i]) * (1 - Math.min(1, (was[i] - now[i]) / Math.max(was[i] + 1, .05)));
          continue;
        }
        for (const [v, sign] of [[now[i], 1], [was[i], -1]]) for (const [k, f] of Shape.part(def, v)) both(k, i, f * sign);
      }
    }
    for (let i = 0; i < 2; i++) {                                    // lips can only be kept shut as far as the jaw is open
      const v = id => [(s.sliders[id] || [0, 0])[i], (s.start[id] || [0, 0])[i]], chin = this.slider.chin, f = chin ? chin.neg.jawOpen : 0;
      const open = v('chin').map(x => Math.max(0, -x) * f),
        seal = v('seal').map((x, j) => Math.min(x * (this.slider.seal?.pos.mouthClose || 0), open[j]));
      if (seal[0] !== seal[1]) both('mouthClose', i, seal[0] - seal[1]);
    }
    ['L', 'R'].forEach((e, i) => {
      const dy = s.gaze[e][0] - s.rest[e][0], dp = s.gaze[e][1] - s.rest[e][1], out = i ? -dy : dy;
      for (const [k, x] of [['Down', -dp / 32], ['Up', dp / 28], ['Out', out / 38],
        ['In', -out / 38]]) if (x > .01) both(`eyeLook${k}_${e}`, i, x);
      const b = shut[i];
      if (b <= 0) return;
      const one = i ? [0, b] : [b, 0], hump = 4 * b * (1 - b);
      this.add('ex.eyeBlink_' + e, [b, b]);
      this.add('mid.' + e, [hump, hump]);
      for (const m of s.moods) if (this.mood[m.key].fixed) this.add('fix.' + m.key, one.map(x => x * m.w[1]));
    });
    for (const [k, v] of Object.entries(w)) {
      if (this.morphs['ex.' + k]) this.add('ex.' + k, v, 'soft');
      else {
        this.add(`ex.${k}_L`, [v[0], v[0]], 'soft');
        this.add(`ex.${k}_R`, [v[1], v[1]], 'soft');
      }
    }
    this.shut = shut;
    this.place(s, shut);
  }

  /** put everything together, keep lids and lips outside, new normals, new roots of the hair */
  place(s, shut) {
    const skin = this.part.skin;
    ['L', 'R'].forEach((e, j) => {                                   // a closing eye pushes everything else out of the lids
      const E = this.eye[e], b = shut[j];
      if (b > 0) E.ids.forEach((i, k) => { const f = 1 - E.zone[k] * b; for (let q = i * 3; q < i * 3 + 3; q++) skin.soft[q] *= f; });
    });
    for (const p of Object.values(this.part)) for (let i = 0; i < p.pos.length; i++) p.pos[i] = p.rest[i] + p.move[i] + p.soft[i];
    this.keepLips();
    ['L', 'R'].forEach((e, j) => this.keepLid(this.eye[e], look(s.gaze[e]), look(s.rest[e]), shut[j]));
    for (const p of Object.values(this.part)) {
      this.normals(p);
      p.aPos.needsUpdate = true;
    }
    this.open = this.gap();
    for (const h of this.hair) h.follow(this);
  }

  /** lids slide over the eyeball; where its clear front has moved away they settle back */
  keepLid(E, gaze, rest, shut) {
    const { pos, rest: R0 } = this.part.skin, [cx, cy, cz] = E.c, R = E.r;
    for (let k = 0; k < E.ids.length; k++) {
      const i = E.ids[k] * 3, x = pos[i] - cx, y = pos[i + 1] - cy, z = pos[i + 2] - cz, l = Math.hypot(x, y, z);
      if (z < .1 * R || l > R * 1.42) continue;
      const now = Shape.ball(E, (x * gaze[0] + y * gaze[1] + z * gaze[2]) / l),
        was = Shape.ball(E, (x * rest[0] + y * rest[1] + z * rest[2]) / l);
      const ry = R0[i + 1] - cy, wide = Math.hypot(R0[i] - cx, ry), upper = smooth(-.3, -.05, ry) * (1 - smooth(1.1, 1.5, wide));
      const least = now + (E.inner[k] ? .006 : .022 + .028 * shut * upper);
      let to = l;
      if (l < least) to = least;
      else if (was > now) to = Math.max(least, l - (was - now) * (1 - smooth(.15, .45, l - was - .022)));
      if (to === l) continue;
      const f = to / l;
      pos[i] = cx + x * f;
      pos[i + 1] = cy + y * f;
      pos[i + 2] = cz + z * f;
    }
  }

  /** lips and cheeks stay in front of teeth and gums (the lower ones move with the jaw); the push spreads softly to the skin around */
  keepLips() {
    if (!this.lipNet) return;
    const { pos } = this.part.skin, lo = this.part.teeth_lo, t = this.J.jaw.tooth * 3, low = lo ? [0, 1, 2].map(q => lo.pos[t + q]
      - lo.rest[t + q]) : [0, 0, 0];
    const { points, nb, from, more, need } = this.lipNet, c = this.lips[0].c;
    let { d, e } = this.lipNet, most = 0;
    need.fill(0);
    this.lips.forEach((W, row) => {
      const [ox, oy, oz] = row ? low : [0, 0, 0];
      for (let k = 0; k < W.ids.length; k++) {
        const i = W.ids[k] * 3, y = pos[i + 1] - oy;
        if (y < W.y[0] || y > W.y[1]) continue;
        const dx = pos[i] - ox - W.c[0], dz = pos[i + 2] - oz - W.c[1], r = Math.hypot(dx, dz), wall = Shape.wall(W, dx, dz, y),
          x = wall + W.keep[k] - r;
        if (wall > 0 && x > need[W.at[k]] && x < 1) most = Math.max(most, need[W.at[k]] = x);
      }
    });
    if (most < 1e-4) return;
    d.set(need);
    for (let round = 0; round < 22; round++) {                       // first the push reaches out, then it becomes smooth
      for (let i = 0; i < points.length; i++) {
        let sum = 0, top = 0;
        for (let j = from[i]; j < from[i + 1]; j++) {
          const x = d[nb[j]];
          sum += x;
          if (x > top) top = x;
        }
        const mean = sum / (from[i + 1] - from[i] + more[i] * 3);
        e[i] = Math.max(need[i], round < 10 ? Math.max(d[i], top * .88 * (more[i] ? 0 : 1)) : mean);
      }
      [d, e] = [e, d];
    }
    for (let k = 0; k < points.length; k++) {
      if (d[k] < 1e-5) continue;
      const i = points[k][0] * 3, dx = pos[i] - c[0], dz = pos[i + 2] - c[1], r = Math.hypot(dx, dz) || 1;
      for (const j of points[k]) {
        pos[j * 3] += dx / r * d[k];
        pos[j * 3 + 2] += dz / r * d[k];
      }
    }
  }

  /** opening of the mouth in cm, more than at rest */
  gap() {
    const { pos, rest } = this.part.skin, { up, lo } = this.J.lips, at = a => a[up * 3 + 1] - a[lo * 3 + 1];
    return Math.max(0, at(pos) - at(rest));
  }

  /** edge of one lid in the frame of the head, 9 heights from the inner to the outer corner, for the shade on the eye */
  lidLine(e) {
    const E = this.eye[e], { pos } = this.part.skin, [cx, cy] = E.c, at = i => [pos[i * 3] - cx, pos[i * 3 + 1] - cy];
    const x0 = at(E.up[0])[0], x1 = at(E.up[E.up.length - 1])[0], lo = Math.min(x0, x1), hi = Math.max(x0, x1);
    const line = ids => {
      const p = ids.map(at).sort((a, b) => a[0] - b[0]);
      return Array.from({ length: 9 }, (_, k) => {
        const x = lo + (hi - lo) * k / 8, f = p.findIndex(q => q[0] >= x), j = f < 0 ? p.length - 1 : Math.max(1, f),
          [a, b] = [p[j - 1], p[j]];
        return a[1] + (b[1] - a[1]) * Math.min(1, Math.max(0, (x - a[0]) / Math.max(b[0] - a[0], 1e-4)));
      });
    };
    return { x: [lo, hi], up: line(E.up), lo: line(E.lo) };
  }
}
