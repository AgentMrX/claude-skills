// The viewer: builds the head from the data pack, keeps its state, and draws a picture whenever something has changed.
import * as THREE from 'three';
import { OrbitControls } from '../vendor/OrbitControls.js';
import { loadPack, flat } from './pack.js';
import { Shape } from './shape.js';
import { makeSkin, makeDepth, sssTable, poreTexture } from './skin.js';
import { Eyes } from './eyes.js';
import { makeThing, makeLens } from './things.js';
import { Strands } from './hair.js';
import { Studio, LIGHT0 } from './studio.js';
import { POSE } from './glsl.js';
import { Picture } from './post.js';
import { Life } from './life.js';
import { UI } from './ui.js';
import { PLAIN, GROUPS } from './settings.js';
import { makeTest } from './test.js';

const RAD = Math.PI / 180, hold = (a, b, x) => Math.min(b, Math.max(a, x)), ease = x => x * x * (3 - 2 * x),
  vec = a => new THREE.Vector3(...a);
const calm = matchMedia('(prefers-reduced-motion: reduce)'), phone = matchMedia('(pointer: coarse)').matches || innerWidth < 760;
const LUM = c => .2126 * c[0] + .7152 * c[1] + .0722 * c[2];
const REGION = { brows: 2, eyes: 1, cheeks: 1 };                    // the rest belongs to the mouth

/** the uniforms that all materials share */
function uniforms(J) {
  const val = value => ({ value }), look = J.look, three = () => [0, 1, 2].map(() => new THREE.Vector3());
  return {
    uHeadQ: val(new THREE.Vector4(0, 0, 0, 1)), uPivot: val(vec(J.neck.pivot)), uHeadT: val(new THREE.Vector3()),
      uNeck: val(new THREE.Vector2(J.neck.fade[1], J.neck.fade[0])),
    uBreath: val(0), uHeadInv: val(new THREE.Matrix4()), uBlk: val(new THREE.Vector2()), uOpen: val(0), uSurf: val(0),
    uBoxN: val([]), uBoxR: val([]), uBoxU: val([]), uBoxC: val([]), uRoom: val([]), uSH: val([]),
    uLDir: val(three()), uLCol: val(three()), uLSize: val([.1, .1, .3]), uShadow0: val(null), uShadow1: val(null),
      uShM: val([new THREE.Matrix4(), new THREE.Matrix4()]),
    uShInfo: val(new THREE.Vector3()), uShSoft: val(new THREE.Vector3(.3, .18, 0)), uExpo: val(1), uCam: val(0),
      uLook: val(new THREE.Vector3(1, 1, 1)),
    uSSAO: val(flat(255, 255, 255)), uRes: val(new THREE.Vector2(1, 1)), uAOK: val(1), uPix: val(new THREE.Vector2()),
    uTone: val(vec(look.skin || [.42, .24, .17])), uEyeLook: val(new THREE.Vector4(1, 1, 1, 1.6)),
  };
}

class Viewer {
  /** graphics card, camera, controls and lights; the data comes later in start() */
  constructor(ui) {
    Object.assign(this, { ui, phone, dirty: 3, frames: 0, scale: 1, moved: false, tween: null, strands: [], items: {}, diff: {}, fade: 1 });
    this.state = { mood: 'neutral', strength: 1, both: true, surface: 'skin', hair: true, follow: true, light: 'Studio', wear: {},
      still: false };
  }

  async start() {
    const pack = this.pack = await loadPack(x => this.ui.progress(x * .85), phone), J = this.J = pack.J, look = J.look;
    this.set = Object.fromEntries(Object.values(PLAIN).map(p => [p.id, p.d]));
    const has = n => J.hair.groups.some(g => g.name === n);
    if (look.gloss != null) this.start0('gloss', hold(0, 1, look.gloss));
    if (look.pores != null) this.start0('pores', hold(0, 2, look.pores));
    if (has('beard')) this.start0('beard', hold(0, 10, look.beard ?? 1.5));
    this.has = { beard: has('beard'), hair: has('scalp') };
    if (!J.moods.some(m => m.key === this.state.mood)) this.state.mood = J.moods[0].key;
    this.r = new THREE.WebGLRenderer({ canvas: this.ui.canvas, antialias: false, alpha: false, powerPreference: 'high-performance',
      preserveDrawingBuffer: false });
    this.r.autoClear = false;
    this.r.setPixelRatio(1);
    this.scene = new THREE.Scene();
    this.head = new THREE.Group();
    this.head.matrixAutoUpdate = false;
    this.scene.add(this.head);
    this.U = uniforms(J);
    this.cam = new THREE.PerspectiveCamera(J.camera.fov, 1, 1, 400);
    this.pic = new Picture(this, phone);
    this.build(pack);
    this.studio = new Studio(this.U, look.sh);
    this.applyLight();
    this.applyLook();
    this.life = new Life();
    this.weights = Object.fromEntries(J.moods.map(m => [m.key, [0, 0, 0]]));
    this.weights[this.state.mood] = [1, 1, 1];
    this.controls();
    this.ui.build(this);
    this.resize();
    addEventListener('resize', () => this.resize());
    this.r.domElement.addEventListener('webglcontextlost', e => { e.preventDefault(); this.lost = true; this.ui.paused(true); });
    this.r.domElement.addEventListener('webglcontextrestored', () => location.reload());
    this.ui.progress(.95);
    await new Promise(r => setTimeout(r, 30));                       // let the line move before the first, slow picture
    this.last = performance.now();
    this.frame(this.last);
    this.ui.progress(1);
    this.r.setAnimationLoop(t => this.frame(t));
  }

  /** another start value than in settings.js, because this person is different */
  start0(id, v) { this.set[id] = PLAIN[id].d = v; }

  /** all visible parts */
  build(pack) {
    const { J, U, head, scene, pic } = this, look = J.look, shape = this.shape = new Shape(pack), part = shape.part,
      deep = makeDepth(U, false), posed = makeDepth(U, true);
    const add = (geo, mat, to, depth, order = 0) => {
      const m = new THREE.Mesh(geo, mat);
      m.frustumCulled = false;
      m.renderOrder = order;
      to.add(m);
      if (depth) pic.cast(m, depth);
      return m;
    };
    const scalp = J.hair.groups.find(g => g.name === 'scalp'), root = scalp ? this.mean(pack.get(scalp.c0)) : [.03, .025, .02];
    const own = this.own = { uSkinA: { value: new THREE.Vector4() }, uSkinB: { value: new THREE.Vector4() },
      uPaint: { value: vec(root.map(c => hold(.012, .5, c * 1.2))) },
      uLip: { value: vec(look.lipTint || [1, 1, 1]) }, uFilm: { value: 1 },
      uPore: { value: poreTexture() }, uSSS: { value: sssTable() }, uEyeSoft: { value: .55 }, uHairOn: { value: scalp ? 1 : 0 } };
    this.skin = add(part.skin.geo, [makeSkin(U, pack, 'face', own), makeSkin(U, pack, 'head', own)], scene, null);
    pic.cast(this.skin, [posed, posed]);
    const pink = c => c.map(x => x * Math.sqrt((look.skin || [0, .26, 0])[1] / .26)), enamel = look.enamel || [.62, .56, .46],
      mouth = { mouth: true };
    for (const k of ['teeth_up', 'teeth_lo']) if (part[k]) add(part[k].geo, makeThing(U, [{ color: enamel, coat: .6, rough: .34 }], mouth),
      head, deep);
    if (part.gums) add(part.gums.geo, makeThing(U, [{ color: pink([.42, .135, .125]), coat: .4, rough: .42, bumps: .10 },
      { color: pink([.44, .155, .145]), coat: .25, rough: .50, bumps: .30 }], mouth), head, deep);
    this.eyes = new Eyes(U, pack, shape, head);
    this.hairU = { uBeard: { value: new THREE.Vector4(.15, 1, 0, 0) }, uHair: { value: new THREE.Vector4(0, .35, .07, .27) } };
    for (const g of J.hair.groups) {
      const s = new Strands(U, pack, g, this.hairU, phone);
      s.wide = s.base = s.u.uWide.value;
      scene.add(s.mesh);
      if (s.kind !== 1) pic.casters.push([s.mesh, pic.shade.add(s.shadow) && s.shadow]);
      this.strands.push(s);
      shape.hair.push(s);
    }
    this.dye(look.hairDye || [1, 1, 1]);
    for (const w of J.wear) this.addItem(w, J.meshes[w.mesh], add, deep);
    this.wires = null;
  }

  /** colour of the scalp hair times a factor: the step pack measures it, so that hair beside skin is as bright as in the photos */
  dye(c) {
    this.paint ||= this.own.uPaint.value.clone();
    this.own.uPaint.value.copy(this.paint).multiply(vec(c));
    for (const h of this.strands) if (h.kind === 0) h.u.uDye.value.set(...c);
    this.dirty = 3;
  }

  /** middle of a list of points */
  mean(a) {
    const s = [0, 0, 0];
    for (let i = 0; i < a.length; i++) s[i % 3] += (a[i] / 255) ** 2;
    return s.map(x => x * 3 / a.length);
  }

  /** clothes and glasses. Every part has a colour and a feel; a part with "lens" is clear glass */
  addItem(w, m, add, deep) {
    if (!m) return;
    const { U } = this, get = this.pack.get, glasses = w.kind === 'glasses', group = new THREE.Group(), idx = get(m.idx),
      part = get(m.part), pos = get(m.pos);
    const plain = glasses ? { color: [.03, .026, .022], rough: .32, coat: 1 } : { color: [.12, .13, .14], rough: .92, sheen: .5,
      bumps: .35 };
    const rows = (w.parts?.length ? w.parts : [plain]).map(p => ({ ...plain, ...p, color: p.color || p.colour || plain.color })),
      clear = i => rows[part[idx[i]]]?.lens;
    const cut = f => { const o = []; for (let i = 0; i < idx.length; i += 3) if (!!clear(i) === f) o.push(idx[i], idx[i + 1], idx[i + 2]);
      return o; };
    const geo = list => {
      const g = new THREE.BufferGeometry(), n = pos.length / 3;
      g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      g.setAttribute('part', new THREE.BufferAttribute(part, 1));
      g.setAttribute('ao', new THREE.BufferAttribute(new Uint8Array(n * 2).fill(255), 2, true));
      g.setIndex(list);
      g.computeVertexNormals();
      return g;
    };
    let low = 1e9;
    for (let i = 1; i < pos.length; i += 3) low = Math.min(low, pos[i]);
    const solid = makeThing(U, rows, glasses ? {} : { cut: [low + .3, low + 4], breathe: true }), glass = cut(true), lens = glass.length
      ? makeLens(U) : null;
    (glasses ? this.head : this.scene).add(group);
    add(geo(cut(false)), solid, group, deep);
    if (lens) add(geo(glass), lens, group, null, 20);
    this.items[w.name] = { ...w, glasses, group, solid, lens, low, on: w.on ?? !glasses, k: 0 };
    this.items[w.name].k = this.state.wear[w.name] = this.items[w.name].on ? 1 : 0;
    if (!glasses) this.low = low;
  }

  // ---------- state ----------
  mood(k) { return this.J.moods.find(m => m.key === k) || this.J.moods[0]; }

  /** choose a mood; what was moved by hand fades away with it */
  setMood(key, now) {
    this.state.mood = this.mood(key).key;
    const to = k => (k === this.state.mood ? 1 : 0),
      from = Object.fromEntries(Object.entries(this.weights).map(([k, w]) => [k, w.slice()]));
    if (now || calm.matches) {
      for (const k in this.weights) this.weights[k].fill(to(k));
      Object.assign(this, { diff: {}, fade: 1, tween: null });
    } else {
      this.tween = { t: 0, from, to };
      this.life.nudge();
    }
    this.dirty = 3;
  }

  /** the mouth starts, the middle of the face and the brows follow a moment later */
  stepMood(dt) {
    const w = this.tween;
    if (!w) return;
    w.t += dt;
    const k = [0, .045, .09].map(d => ease(hold(0, 1, (w.t - d) / .45)));
    for (const m in this.weights) for (let c = 0; c < 3; c++) this.weights[m][c] = w.from[m][c] + (w.to(m) - w.from[m][c]) * k[c];
    this.fade = 1 - k[0];
    if (w.t > .6) Object.assign(this, { tween: null, diff: {}, fade: 1 });
    this.dirty = 2;
  }

  /** value of a face slider that the mood itself stands for */
  rest(id, side = 0) {
    const f = this.shape.slider[id];
    if (!f) return id === 'strength' ? 1 : PLAIN[id].d;
    const r = REGION[f.group] ?? 0, sum = this.J.moods.reduce((a, m) => a + (m.start[id]?.[side] || 0) * this.weights[m.key][r], 0);
    return hold(f.min, f.max, sum * this.state.strength);
  }

  /** where a control stands now: start value of the mood plus the own change */
  value(id, side = 0) {
    const f = this.shape.slider[id];
    if (!f) return id === 'strength' ? this.state.strength : this.set[id];
    return hold(f.min, f.max, this.rest(id, side) + (this.diff[id]?.[side] || 0) * this.fade);
  }

  /** move one control. side 0 = the person's left, 1 = right, null = both by the same way */
  put(id, v, side = null, from = null) {
    const f = this.shape.slider[id];
    this.dirty = 3;
    if (id === 'strength') this.state.strength = hold(0, 1.2, v);
    else if (f) {
      if (this.tween) this.setMood(this.state.mood, true);
      const d = this.diff[id] ||= [0, 0], old = from || [this.value(id, 0), this.value(id, 1)], mid = (old[0] + old[1]) / 2;
      for (const s of side == null ? [0, 1] : [side]) d[s] = hold(f.min, f.max, side == null && f.pair ? v + old[s] - mid : v)
        - this.rest(id, s);
    } else {
      this.set[id] = hold(PLAIN[id].min, PLAIN[id].max, v);
      if (PLAIN[id].g === 'light') this.applyLight();
      if (PLAIN[id].g === 'look' || id === 'pupil') this.applyLook();
    }
  }

  /** one control back to its start value */
  back(id, side = null) {
    if (!this.shape.slider[id]) return this.put(id, this.rest(id));
    if (side == null) delete this.diff[id];
    else if (this.diff[id]) this.diff[id][side] = 0;
    this.dirty = 3;
  }

  /** whole groups of controls back to their start values */
  reset(groups) {
    for (const g of groups) if (g === 'face') this.diff = {};
    else for (const p of GROUPS[g]) this.set[p.id] = PLAIN[p.id].d;
    this.applyLight();
    this.applyLook();
  }

  /** choose a set of lamps; its sliders go back to the middle */
  setLight(name) {
    this.state.light = name;
    for (const id of ['around', 'height', 'key', 'fill', 'back', 'room', 'warm', 'soft', 'expo']) this.set[id] = PLAIN[id].d;
    this.applyLight();
  }

  /** bring all light controls to the shaders */
  applyLight() {
    const s = this.set, p = this.studio.apply({ ...LIGHT0, ...s, set: this.state.light }, this.lightTurn), warm = [1.05, 1, .90];
    // a photographer opens up for dark skin
    if (!this.U.uCam.value) this.U.uExpo.value *= hold(.92, 1.35, (.26 / LUM(this.J.look.skin || [.42, .25, .18])) ** .22);
    this.pic.backdrop(s.bgHue, s.bgSat);
    this.pic.back.uTint.value.set(...p.back.map((v, i) => v * s.bgLight * warm[i] ** s.warm * 2 ** s.expo));
    this.pic.outU.uGrade.value.set(s.contrast, s.colour);
    this.pic.outU.uGrain.value = s.grain;
    this.applyLook();
  }

  /** bring all controls of skin, hair, beard and eyes to the shaders */
  applyLook() {
    const s = this.set, skin = this.state.surface === 'skin';
    this.own.uSkinA.value.set(s.gloss, s.red, s.tan, s.pores);
    this.own.uSkinB.value.set(s.even, s.lips, s.lines, .7);
    // the film curve colours dark skin more than fair skin
    this.own.uFilm.value = hold(.72, 1.2, 1.48 + .28 * Math.log(LUM(this.J.look.skin || [.42, .25, .18])) - .14 * s.tan);
    this.own.uHairOn.value = !this.has.hair ? 0 : !skin ? 0 : this.state.hair ? 1 : .3;
    this.U.uEyeLook.value.set(s.white, s.iris, s.glint, 1.6);
    this.U.uSurf.value = ['skin', 'clay', 'wire'].indexOf(this.state.surface);
    this.hairU.uBeard.value.set(s.beard / 10, 2.4 ** (1 - 2 * s.beardDark), s.beardGrey, 0);
    this.hairU.uHair.value.set(s.grey, .35 * s.hairGloss, .07, .27);
    this.eyes.pupil(s.pupil * (this.studio.now?.pupil || 1));
    for (const h of this.strands) {
      h.mesh.visible = skin && (h.kind === 0 ? this.state.hair : h.kind === 3 ? s.beard >= .15 : true);
      h.wide = h.base * (h.kind === 0 ? s.hairWide : 1);
      if (h.kind === 0) h.u.uCut.value = s.hairCut;
    }
    for (const i of Object.values(this.items)) if (i.lens) i.lens.uniforms.uTint.value = s.lens;
    if (this.state.surface === 'wire') this.addWires();
    if (this.wires) this.wires.visible = this.state.surface === 'wire';
    this.dirty = 3;
  }

  setSurface(k) { this.state.surface = k; this.applyLook(); }
  setHair(on) { this.state.hair = on; this.applyLook(); }

  /** put on or take off; glasses slide on from the front */
  setWear(name, on, now) {
    this.state.wear[name] = on ? 1 : 0;
    if (now || calm.matches) this.items[name].k = on ? 1 : 0;
    this.dirty = 3;
  }

  /** the lines between the points, only made when somebody asks for them */
  addWires() {
    if (this.wires) return;
    const { idx, weld, geo } = this.shape.part.skin, seen = new Set(), out = [], tile = geo.attributes.tile.array;
    const line = (a, b) => {
      const k = weld[a] < weld[b] ? weld[a] * 1e6 + weld[b] : weld[b] * 1e6 + weld[a];
      if (seen.has(k) || tile[a] > 1.5) return;
      seen.add(k);
      out.push(a, b);
    };
    for (const g of geo.groups) for (let i = g.start; i < g.start + g.count; i += 3) {
      if (i < g.start + g.count / 2) line(idx[i], idx[i + 1]);
      line(idx[i + 1], idx[i + 2]);
      if (i >= g.start + g.count / 2) line(idx[i + 2], idx[i]);
    }
    const lines = new THREE.BufferGeometry();
    lines.setAttribute('position', geo.attributes.position);
    lines.setAttribute('normal', geo.attributes.normal);
    lines.setIndex(out);
    this.wires = new THREE.LineSegments(lines, new THREE.ShaderMaterial({ uniforms: this.U, transparent: true, depthWrite: false,
      vertexShader: `varying float vF; ${POSE} void main(){
        float w = neckW(position); vec4 q = poseQ(w); vec3 n = qrot(q, normal), p = poseP(position, q, w) + n*.012;
        vF = dot(n, normalize(cameraPosition - p)); gl_Position = projectionMatrix*viewMatrix*vec4(p, 1.); }`,
      fragmentShader: 'varying float vF; void main(){ gl_FragColor = vec4(vec3(.62,.74,.73), smoothstep(-.02, .5, vF)*.5); }' }));
    this.wires.frustumCulled = false;
    this.wires.renderOrder = 6;
    this.scene.add(this.wires);
  }

  // ---------- camera ----------
  controls() {
    const c = this.ctl = new OrbitControls(this.cam, this.ui.canvas);
    Object.assign(c, { enableDamping: !calm.matches, dampingFactor: .07, rotateSpeed: .6, zoomSpeed: .8, panSpeed: .6, zoomToCursor: true,
      minDistance: 14, maxDistance: 260, minPolarAngle: .4, maxPolarAngle: 2.4 });
    c.addEventListener('change', () => { this.dirty = Math.max(this.dirty, 2); });
    c.addEventListener('start', () => { this.fly = null; this.moved = true; });
    this.inset = { top: 0, right: 0, bottom: 0, left: 0 };
    this.view(0, true);
  }

  /** distance at which the head fits the free part of the window */
  home() {
    const i = this.inset, th = Math.tan(this.cam.fov * RAD / 2), h = (innerHeight - i.top - i.bottom) / innerHeight,
      w = (innerWidth - i.left - i.right) / innerHeight, bust = this.low != null;
    return Math.max((bust ? 41 : 33) / Math.max(h, .2), (bust ? 29 : 25) / Math.max(w, .2)) / 2 / th;
  }

  /** look from an angle around the head: 0 front, 90 from the person's left */
  view(az, now) {
    const d = this.home(), a = az * RAD, target = new THREE.Vector3(0, this.low != null ? -1.6 : .6, 1.5),
      pos = new THREE.Vector3(Math.sin(a) * d, target.y + d * .03, Math.cos(a) * d).add(new THREE.Vector3(0, 0, target.z));
    this.facing = az;
    this.moved = az !== 0;
    if (now || calm.matches) {
      this.cam.position.copy(pos);
      this.ctl.target.copy(target);
      this.ctl.update();
    } else this.fly = { t: 0, p0: this.cam.position.clone().sub(this.ctl.target), p1: pos.sub(target), t0: this.ctl.target.clone(),
      t1: target };
    this.dirty = 3;
  }

  /** a flight round the head, not through it */
  stepFly(dt) {
    const f = this.fly;
    if (!f) return;
    f.t = Math.min(1, f.t + dt / .7);
    const k = ease(f.t), a = new THREE.Spherical().setFromVector3(f.p0), b = new THREE.Spherical().setFromVector3(f.p1);
    let way = b.theta - a.theta;
    way -= Math.round(way / 2 / Math.PI) * 2 * Math.PI;
    a.set(a.radius + (b.radius - a.radius) * k, a.phi + (b.phi - a.phi) * k, a.theta + way * k);
    this.ctl.target.lerpVectors(f.t0, f.t1, k);
    this.cam.position.setFromSpherical(a).add(this.ctl.target);
    if (f.t >= 1) this.fly = null;
    this.dirty = 2;
  }

  /** camera as numbers: around, height, distance (cm), lens (mm) */
  camGet() {
    const d = this.cam.position.clone().sub(this.ctl.target), r = d.length();
    return { az: Math.atan2(d.x, d.z) / RAD, el: Math.asin(d.y / r) / RAD, dist: r, mm: 12 / Math.tan(this.cam.fov * RAD / 2) };
  }

  /** place the camera: az, el in degrees, z = closeness, d = lens in mm */
  camSet(o) {
    const g = { ...this.camGet(), ...o }, c = this.cam, a = g.az * RAD, e = g.el * RAD;
    if (o.mm) {                                                      // another lens keeps the size of the head in the picture
      const fov = 2 * Math.atan(12 / o.mm);
      g.dist = hold(this.ctl.minDistance, 900, g.dist * Math.tan(c.fov * RAD / 2) / Math.tan(fov / 2));
      this.ctl.maxDistance = Math.max(260, g.dist * 1.5);
      c.fov = fov / RAD;
      this.lens();
    }
    c.position.set(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)).multiplyScalar(g.dist).add(this.ctl.target);
    this.fly = null;
    this.moved = true;
    this.ctl.update();
    this.dirty = 3;
  }

  /** move the picture into the part of the window that the panel leaves free */
  lens() {
    const { top, bottom, left, right } = this.inset, w = innerWidth, h = innerHeight;
    this.cam.aspect = w / h;
    this.cam.setViewOffset(w, h, (right - left) / 2, (bottom - top) / 2, w, h);
    this.cam.updateProjectionMatrix();
  }

  /** new window size: as many pixels as the card can draw well */
  resize() {
    const w = innerWidth, h = innerHeight, most = phone ? 2.2e6 : 4.6e6, k = Math.min(devicePixelRatio || 1, 2, Math.sqrt(most / (w * h)))
      * this.scale, W = Math.round(w * k), H = Math.round(h * k);
    this.r.setSize(W, H, false);
    this.pic.size(W, H);
    this.reframe();
  }

  /** the free part of the window has changed (window, panel) */
  reframe() {
    const old = this.home();
    this.inset = this.ui.insets();
    this.lens();
    if (!this.moved) this.view(0, true);
    else {
      const t = this.ctl.target;
      this.cam.position.sub(t).multiplyScalar(this.home() / old).add(t);
    }
    this.dirty = 4;
  }

  // ---------- one step ----------
  frame(now) {
    if (this.lost) return;
    const dt = Math.min(.1, Math.max(0, now - this.last) / 1000);
    this.last = now;
    if (this.state.still) return;
    this.stepMood(dt);
    this.stepFly(dt);
    this.ctl.update();
    for (const i of Object.values(this.items)) {
      const to = this.state.wear[i.name];
      if (i.k !== to) { i.k = i.k < to ? Math.min(to, i.k + dt / .55) : Math.max(to, i.k - dt / .35); this.dirty = 2; }
    }
    this.pose(dt);
    this.ui.frame(dt);
    const moved = this.pic.glass.measure(this.r.domElement.width / innerWidth, this.r.domElement.height);
    if (this.set.idle > 0 || moved || this.dirty > 0) {
      this.dirty--;
      this.pic.draw(this.cam);
      this.pic.finish(null, true, now % 1000);
      this.frames++;
      this.pace(dt);
    }
  }

  /** shape, eyes, head and glasses for this moment */
  pose(dt) {
    const { state, set, U, J, shape, weights } = this, live = this.life.step(dt, this.cam, set, state.follow, state.still || calm.matches),
      st = state.strength;
    const moods = J.moods.filter(m => weights[m.key].some(x => x > 1e-3)).map(m => ({ key: m.key, w: weights[m.key].map(x => x * st) }));
    const mix = f => J.moods.reduce((a, m) => a + f(m) * weights[m.key][1] * st, 0), gaze = {}, rest = {}, sliders = {}, start = {};
    ['L', 'R'].forEach((e, i) => {
      rest[e] = [0, 1].map(q => mix(m => m.gaze[e][q]));
      gaze[e] = [hold(-42, 42, rest[e][0] + live.gaze[0] + (i ? live.near : -live.near)), hold(-32, 30, rest[e][1] + live.gaze[1])];
    });
    for (const id in shape.slider) {
      start[id] = [this.rest(id, 0), this.rest(id, 1)];
      sliders[id] = this.diff[id] ? [this.value(id, 0), this.value(id, 1)] : start[id];
    }
    const blink = state.blink || [live.blink, live.blink], round = a => a.map(x => x.toFixed(3)).join(),
      key = [...moods.map(m => m.key + round(m.w)), round(blink),
      ...Object.keys(this.diff).map(k => k + round(sliders[k])), ...['L', 'R'].map(e => gaze[e].map(x => x.toFixed(1)))].join('|');
    if (key !== this.key) {
      this.key = key;
      shape.update({ moods, sliders, start, blink, gaze, rest });
      U.uOpen.value = hold(0, 1, shape.open / 1.6);
      U.uBlk.value.set(...shape.shut);
      this.eyes.lids();
      this.dirty = Math.max(this.dirty, 1);
    }
    this.eyes.aim(gaze);
    this.gaze = gaze;
    const P = live.head, q = new THREE.Quaternion().setFromEuler(new THREE.Euler(-P.pitch * RAD, P.yaw * RAD, -P.roll * RAD, 'YXZ')),
      pivot = U.uPivot.value;
    U.uHeadQ.value.set(q.x, q.y, q.z, q.w);
    U.uBreath.value = live.breath;
    const at = pivot.clone().applyQuaternion(q).negate().add(pivot).add(U.uHeadT.value);
    at.y += live.breath;
    this.head.matrix.compose(at, q, new THREE.Vector3(1, 1, 1));
    this.head.matrixWorldNeedsUpdate = true;
    U.uHeadInv.value.copy(this.head.matrix).invert();
    this.placeWear(mix);
  }

  /** glasses on or off with a short movement, lifted by the cheeks of the mood */
  placeWear(mix) {
    for (const i of Object.values(this.items)) {
      const on = this.state.wear[i.name], e = on ? 1 - (1 - i.k) ** 3 : ease(i.k), k = 1 - e, g = i.group;
      g.visible = i.k > .001;
      i.solid.uniforms.uFade.value = hold(0, 1, i.k * 3);
      if (!i.glasses) continue;
      const lift = [0, 1, 2].map(q => mix(m => i.lift[m.key]?.[q] || 0)), dn = this.set.glassY, a = (-lift[2] - dn * 7) * RAD,
        py = i.pivot?.[1] ?? 3.2, pz = i.pivot?.[2] ?? -4;
      // it turns about the ears
      const y = lift[0] + py - py * Math.cos(a) + pz * Math.sin(a), z = lift[1] + dn * .5 + pz - py * Math.sin(a) - pz * Math.cos(a);
      g.position.set(0, y * e - 2.2 * k + 1.04 * Math.sin(Math.PI * Math.min(1, k)), z * e + 9.5 * k);
      g.rotation.set(.38 * k + a * e, 0, 0);
      if (i.lens) i.lens.uniforms.uFade.value = hold(0, 1, i.k * 3);
    }
  }

  /** a slow graphics card gets fewer pixels, not a slow picture */
  pace(dt) {
    const p = this.speed ||= { n: 0, sum: 0 };
    if (this.frames < 20 || dt > .09) return;
    p.sum += dt;
    if (++p.n < 45) return;
    const mean = p.sum / p.n;
    p.n = p.sum = 0;
    if (mean > .036 && this.scale > .5) {
      this.scale *= .84;
      this.resize();
    }
  }

  /** picture without panel at any size, as a canvas */
  shoot(W, H, cam = this.cam) {
    const { r, pic } = this, old = [pic.main.width, pic.main.height], rt = new THREE.WebGLRenderTarget(W, H, { depthBuffer: false }),
      px = new Uint8Array(W * H * 4);
    pic.size(W, H);
    pic.draw(cam);
    pic.finish(rt, false, 1);
    r.readRenderTargetPixels(rt, 0, 0, W, H, px);
    rt.dispose();
    pic.size(...old);
    this.dirty = 3;
    const c = document.createElement('canvas'), im = new ImageData(W, H);
    c.width = W;
    c.height = H;
    for (let y = 0; y < H; y++) im.data.set(px.subarray((H - 1 - y) * W * 4, (H - y) * W * 4), y * W * 4);
    for (let i = 3; i < im.data.length; i += 4) im.data[i] = 255;
    c.getContext('2d').putImageData(im, 0, 0);
    return c;
  }

  /** save what one sees, without the panel, in the middle of the picture */
  async save() {
    const c = this.cam.clone(), big = Math.min(2, 3000 / innerWidth);
    c.clearViewOffset();
    const canvas = this.shoot(Math.round(innerWidth * big), Math.round(innerHeight * big), c),
      blob = await new Promise(f => canvas.toBlob(f, 'image/png')), a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'head.png';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
}

const ui = new UI(), view = new Viewer(ui);
window.face3d = { test: makeTest(view) };
view.start().catch(e => {
  console.error(e);
  ui.fail(e);
});
