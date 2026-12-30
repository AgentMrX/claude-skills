/* ================= strips and rows, and the machine itself as a prop =================
   A strip is one thing drawn two to four times in changing states; a row is two to four kinds side by side. Both are the
   second box of a page, made wide (layout.json, wide). The frames of a strip share one view, so that only what changes
   moves; the things of a row share one scale and one ground line, so that their sizes compare. */

/* ---------------- the machine, for the side pictures ----------------
   The subject's own solids as the opening page shows them, cut open, handed to the pen and wash painter: white paper with
   ink lines, and only the parts a picture is about in colour. Its longest side is `size` metres (1 unless told), and it
   stands on the ground like any other prop. Parts that move are kept apart, so that a picture can put them either way. */
const MACHINE = (function(){
  let made = null;
  const M4 = () => new T.Matrix4();
  // one triangle list per part and kind, in world directions, cut the way the hero's clip planes cut it
  // the same for a piece that nothing cuts: every corner once, straight through the matrix (an engine is drawn at several angles)
  function carry(m, toWorld, out){
    const g = m.geometry, ix = g.index && g.index.array; if (!g.attributes.position || !g.attributes.position.count) return; if (!g.attributes.normal) g.computeVertexNormals();
    const p = g.attributes.position.array, n = g.attributes.normal.array, e = toWorld.elements, c = new T.Matrix3().getNormalMatrix(toWorld).elements, N = g.attributes.position.count, P = new Float32Array(N*3), Q = new Float32Array(N*3), flip = toWorld.determinant() < 0;
    for (let i=0;i<N*3;i+=3){ const x = p[i], y = p[i+1], z = p[i+2], u = n[i], v = n[i+1], w = n[i+2], a = c[0]*u + c[3]*v + c[6]*w, b = c[1]*u + c[4]*v + c[7]*w, d = c[2]*u + c[5]*v + c[8]*w, l = Math.hypot(a, b, d) || 1;
      P[i] = e[0]*x + e[4]*y + e[8]*z + e[12]; P[i+1] = e[1]*x + e[5]*y + e[9]*z + e[13]; P[i+2] = e[2]*x + e[6]*y + e[10]*z + e[14]; Q[i] = a/l; Q[i+1] = b/l; Q[i+2] = d/l; }
    const count = ix ? ix.length : N, A = new Float32Array(count*3), B = new Float32Array(count*3);
    for (let i=0;i+2<count;i+=3) for (let k=0;k<3;k++){ const j = i + (flip && k ? 3 - k : k), q = 3*(ix ? ix[j] : j), t = 3*(i + k); A[t] = P[q]; A[t+1] = P[q+1]; A[t+2] = P[q+2]; B[t] = Q[q]; B[t+1] = Q[q+1]; B[t+2] = Q[q+2]; }
    out.pos = A; out.nor = B;
  }
  function bake(m, toWorld, planes, out){
    if (FAST && (!planes || planes.length < 2)){ carry(m, toWorld, out); return; }
    const src = m.geometry, g = src.index ? src.toNonIndexed() : src; if (!g.attributes.position || !g.attributes.position.count) return; if (!g.attributes.normal) g.computeVertexNormals();
    const p = g.attributes.position, n = g.attributes.normal, nm = new T.Matrix3().getNormalMatrix(toWorld), a = new T.Vector3(), b = new T.Vector3(), flip = toWorld.determinant() < 0;
    const vert = i => { a.fromBufferAttribute(p, i).applyMatrix4(toWorld); b.fromBufferAttribute(n, i).applyMatrix3(nm).normalize(); return [a.x, a.y, a.z, b.x, b.y, b.z]; };
    const side = (P, q, sg) => { const r = [], d = v => sg*(q.normal.x*v[0] + q.normal.y*v[1] + q.normal.z*v[2] + q.constant); for (let i=0;i<P.length;i++){ const u = P[i], w = P[(i+1)%P.length], du = d(u), dw = d(w); if (du >= 0) r.push(u); if ((du > 0 && dw < 0) || (du < 0 && dw > 0)){ const t = du/(du - dw); r.push(u.map((x, k) => x + (w[k] - x)*t)); } } return r; };
    const put = P => { for (let i=1;i<P.length-1;i++) (flip ? [P[0], P[i+1], P[i]] : [P[0], P[i], P[i+1]]).forEach(v => { out.pos.push(v[0], v[1], v[2]); out.nor.push(v[3], v[4], v[5]); }); };
    for (let i=0;i+2<p.count;i+=3){ const P = [vert(i), vert(i+1), vert(i+2)]; if (!planes || planes.length < 2){ put(P); continue; }
      const keep = side(P, planes[0], 1); if (keep.length > 2) put(keep); const rest = side(P, planes[0], -1); if (rest.length > 2){ const r2 = side(rest, planes[1], 1); if (r2.length > 2) put(r2); } }   // what lies behind both planes is the open wedge
  }
  // a machine with a crank is taken at the crank angle the picture asks for (its opening angle unless told), one drawing for each
  const kept = new Map(), done = new Map();      // done: what stands still, cut once and for all
  const FAST = !!MECH || WINDOWED.length > 0 || POOLS.length > 0;      // drawn in several states: each part cut once, kept as plain arrays
  // a skin with windows for a picture: fine pieces along the outlines, large ones elsewhere
  function skinOf(S, toWorld, out){
    const pos = [], put = (s0, s1, a, b, deep) => { const n = [[s0, a], [s1, a], [s0, b], [s1, b], [(s0 + s1)/2, (a + b)/2]].filter(q => inWindow(S.win, q[0], q[1])).length; if (n === 5) return; if (deep && (n || deep > 2)){ const m = (s0 + s1)/2, c = (a + b)/2; put(s0, m, a, c, deep - 1); put(m, s1, a, c, deep - 1); put(s0, m, c, b, deep - 1); put(m, s1, c, b, deep - 1); return; } if (n > 2) return;
      [0, 1].forEach(k => { const r0 = wallPair(S.win.loop, s0)[k], r1 = wallPair(S.win.loop, s1)[k], A = [r0, s0, a], B = [r1, s1, a], C = [r0, s0, b], D = [r1, s1, b]; (k ? [A, B, C, C, B, D] : [A, C, B, C, D, B]).forEach(q => { const v = eLocal(q[0], q[1], q[2]); pos.push(v.x, v.y, v.z); }); }); };
    const all = S.win.loop.map(p => p[1]), s0 = Math.min(...all) + 1e-3, s1 = Math.max(...all) - 1e-3; for (let i=0;i<24;i++) for (let j=0;j<30;j++) put(s0 + (s1 - s0)*i/24, s0 + (s1 - s0)*(i + 1)/24, TAU*j/30, TAU*(j + 1)/30, 3);
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); const m = mergeSmooth(g, S); carry({geometry:m}, toWorld, out);
  }
  // round normals for those pieces
  function mergeSmooth(g){ const p = g.attributes.position, n = new Float32Array(p.count*3); for (let i=0;i<p.count;i+=3){ const a = new T.Vector3().fromBufferAttribute(p, i), b = new T.Vector3().fromBufferAttribute(p, i+1), c = new T.Vector3().fromBufferAttribute(p, i+2), f = b.clone().sub(a).cross(c.clone().sub(a)).normalize(); [a, b, c].forEach((v, k) => { const l = Math.hypot(v.x, v.z) || 1, sg = f.x*v.x + f.z*v.z > 0 ? 1 : -1; const q = new T.Vector3(sg*v.x/l, f.y, sg*v.z/l).normalize(); n.set([q.x, q.y, q.z], 3*(i + k)); }); } g.setAttribute('normal', new T.BufferAttribute(n, 3)); return g; }
  function get(th, hide, level){
    if (!FAST) return take(); if (!MECH) return state(level, hide); const t = th === undefined ? MECH.start : th, key = t + '|' + [...hide].sort().join();
    if (!kept.has(key)){ const now = MECH.theta(); MECH.set(t); MECH.place(); made = null; kept.set(key, take(hide)); MECH.set(now); MECH.place(); engine.updateMatrixWorld(true); }
    return kept.get(key);
  }
  // a machine with tanks, at one level of its water
  function state(level, hide){ const key = (level === undefined ? 'now' : level) + '|' + [...hide].sort().join(); if (!kept.has(key)){ const was = POOLS.map(G => G.level()); if (level !== undefined) POOLS.forEach(G => G.set(level)); made = null; kept.set(key, take(hide)); POOLS.forEach((G, i) => G.set(was[i])); } return kept.get(key); }
  function take(hide){
    if (made) return made; engine.updateMatrixWorld(true); const sets = new Map(), tmp = M4(), world = engine.matrixWorld;
    const seen = o => { for (let q = o; q && q !== engine; q = q.parent) if (!q.visible) return false; return true; };
    engine.traverse(o => { if (!o.isMesh || !o.geometry || !o.geometry.attributes.position || !seen(o) && !(MECH && o.material.userData && o.material.userData.gas)) return; const id = o.userData.part, mt = Array.isArray(o.material) ? o.material[0] : o.material;
      if (hide && hide.has(id)) return;
      if (!id || !mt || mt === rimMat || mt.visible === false || o.userData.air || (mt.uniforms && mt.uniforms.core) || o.userData.face) return; if (o.isInstancedMesh && o.userData.noInk) return;
      const kind = mt === P(id).capMat || mt.userData.look || mt.userData.voids ? 'cut' : mt.userData.gas ? 'gas' : mt.userData.glass ? 'glass' : mt.userData.clear ? 'liquid' : 'body', mv = MOVERS[id], key = id + '|' + kind, S = sets.get(key) || sets.set(key, {id, kind, pos:[], nor:[]}).get(key), planes = mt.clippingPlanes;
      // a part that moves is taken in the pose it has at rest, and put into place when it is drawn
      const base = mv ? world.clone().multiply(mv.g.matrixWorld.clone().invert()).multiply(o.matrixWorld) : o.matrixWorld;
      if (FAST){ const calm = MECH ? MECH.still(o) : !mt.userData.pool; let Q = calm && done.get(o); const W = mt.userData.windows && shells.find(S => S.mesh === o); if (!Q){ Q = []; for (let i=0;i<(o.isInstancedMesh ? o.count : 1);i++){ if (o.isInstancedMesh) o.getMatrixAt(i, tmp); else tmp.identity(); const q = {pos:[], nor:[]}; if (W) skinOf(W, base, q); else bake(o, base.clone().multiply(tmp), planes, q); Q.push(q); } if (calm) done.set(o, Q); }
        (S.bits || (S.bits = [])).push(...Q); return; }
      if (o.isInstancedMesh) for (let i=0;i<o.count;i++){ o.getMatrixAt(i, tmp); bake(o, base.clone().multiply(tmp), planes, S); } else bake(o, base, planes, S); });
    if (FAST) sets.forEach(S => { let n = 0; S.bits.forEach(q => { n += q.pos.length; }); S.pos = new Float32Array(n); S.nor = new Float32Array(n); n = 0; S.bits.forEach(q => { S.pos.set(q.pos, n); S.nor.set(q.nor, n); n += q.pos.length; }); });
    const box = new T.Box3(), v = new T.Vector3(), L = [...sets.values()].filter(S => S.pos.length);
    L.forEach(S => { for (let i=0;i<S.pos.length;i+=3) box.expandByPoint(v.set(S.pos[i], S.pos[i+1], S.pos[i+2])); });
    const sz = box.getSize(new T.Vector3()); return made = {sets:L, box, long:Math.max(sz.x, sz.y, sz.z, 1e-6)};
  }
  const geoOf = (pos, nor) => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); return g; };
  // a liquid or a gas standing in the machine: between two radii along the axis, cut by the same wedge as a layer
  function filling(f){
    const R = x => typeof x === 'number' ? () => x : typeof x === 'string' ? s => wallAt(x, s) : s => interp(x, s), out = R(f.outer), inn = R(f.inner || 0), N = 28, gap = 0.004*EXTENT.R, o = [], i = [];
    const at = new Set([f.from, f.to]); for (let k=0;k<=N;k++) at.add(f.from + (f.to - f.from)*k/N); if (Array.isArray(f.outer)) f.outer.forEach(q => { if (q[0] > f.from && q[0] < f.to) at.add(q[0]); });
    [...at].sort((a, b) => a - b).forEach(s => { o.push([Math.max(gap*2, out(s) - gap), s]); i.push([Math.max(0, inn(s)), s]); });
    const loop = orient(i.concat(o.reverse()), true), r = f.layer && LAYER[f.layer] ? cutRange(f.layer, 1) : [0, 0], cut = r[1] - r[0], open = cut > 0.002, a0 = open ? r[1] : 0, da = open ? TAU - cut : TAU, L = [revolveGeo(loop, a0, da, 64)];
    if (open) L.push(capGeo(loop, a0, a0 + da)); return L.map(g => { g.applyMatrix4(engine.matrixWorld); return g; });
  }
  return {get, geoOf, filling, reset:() => { made = null; kept.clear(); done.clear(); }};
})();
Object.assign(PROPS, {
  machine(P, o){
    const hide = new Set(o.hide || []), M = MACHINE.get(o.crank, hide, o.level), k = (o.size || 1)/M.long, c = M.box.getCenter(new T.Vector3()), paint = o.paint || {}, W = engine.matrixWorld, moved = o.move || {};
    P.in({at:[-c.x*k, -M.box.min.y*k, -c.z*k], sc:k}, P => {
      M.sets.forEach(S => { if (hide.has(S.id) || S.kind === 'gas' && !paint[S.id]) return; const col = paint[S.id], g = MACHINE.geoOf(S.pos, S.nor), mv = MOVERS[S.id];
        if (mv){ const m = moverPose(mv.mv, clamp(moved[S.id] ?? 0, 0, 1)); g.applyMatrix4(W.clone().multiply(m).multiply(W.clone().invert())); }
        if (S.kind === 'gas'){ g.index = null; const n = g.attributes.normal.array; for (let i=0;i<n.length;i++) n[i] = -n[i]; P.add(g, col, {s:'matte', id:'g' + S.id, line:0.1}); }
        else if (S.kind === 'glass') P.add(g, col || 'glass', {s:'glass', id:'m' + S.id});
        else if (S.kind === 'liquid') P.add(g, col || 'water', {s:'glass', id:'l' + S.id});
        else P.add(g, S.kind === 'cut' && !col ? 'cream' : col || 'white', {s:S.kind === 'cut' ? 'matte' : 'satin', id:(S.kind === 'cut' ? 'c' : 'm') + S.id, line:S.kind === 'cut' ? 0.2 : 0.5}); });
      (o.fill || []).forEach((f, i) => MACHINE.filling(f).forEach(g => P.add(g, f.color || 'water', {s:'matte', id:'fill' + i, line:0.1})));
      (o.arrows || []).forEach(a => PROPS.flowArrow(P, {points:a.points.map(q => { const v = eWorld(radius(q[0], q[1]), q[1], (q[2] || 0)*D2R); return [v.x, v.y, v.z]; }), width:a.width || M.long*0.06, color:a.color, tail:a.tail, face:a.face})); });
  }
});

/* ---------------- the pictures of a strip's or a row's frames ---------------- */
const isWide = b => !!b && (b.kind === 'strip' || b.kind === 'row');
const FRAME_H = 84;
// each frame as a picture of its own: the shared drawing with that frame's changes, or a row's own things
function framePics(b){
  const base = b.bookPicture || {}, own = base.items || [];
  return b.frames.map(f => { let items = f.items || [];
    if (b.kind === 'strip'){ const gone = new Set(f.remove || []), ch = f.change || {}; items = own.filter(i => !gone.has(i.id)).map(i => ch[i.id] ? Object.assign({}, i, ch[i.id]) : i).concat(f.add || []); }
    return Object.assign({}, base, {items, notes:f.notes, height:base.height || FRAME_H}); });
}
// the widths of the frames, page px
const frameW = n => (LAYOUT.wide.box[2] - 30 - LAYOUT.wide.gap[n]*(n - 1))/n;
