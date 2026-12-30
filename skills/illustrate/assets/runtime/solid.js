/* ================= solids placed freely in space =================
   A `solid` is a few plain pieces (a box, a plan with a depth, a turned shape, a tube, a spring, a ball), each in its own
   measures u, v, w, and the places it stands at. The build has worked them out from what the author wrote (scripts/free.py is
   the twin of these rules). Every piece is a closed surface, so a cut through it shows a filled face. */
// openings through a solid's walls: what lies in them is not drawn. Each: its middle, how deep it goes each way; its axis, its
// radius (0: it is square); a direction across it, half its width; half its height
const HOLED_GLSL = `
uniform vec4 holeC[HOLED]; uniform vec4 holeA[HOLED]; uniform vec4 holeU[HOLED]; uniform float holeV[HOLED];
bool inHole(vec3 p){ for (int i=0; i<HOLED; i++){ vec3 d = p - holeC[i].xyz; if (abs(dot(d, holeA[i].xyz)) > holeC[i].w) continue; float u = dot(d, holeU[i].xyz), v = dot(d, cross(holeA[i].xyz, holeU[i].xyz));
  if (holeA[i].w > 0.0 ? u*u + v*v < holeA[i].w*holeA[i].w : abs(u) < holeU[i].w && abs(v) < holeV[i]) return true; } return false; }`;
const holeUniforms = L => ({holeC:{value:L.map(h => new T.Vector4(...h.at, h.deep))}, holeA:{value:L.map(h => new T.Vector4(...h.axis, h.r || 0))}, holeU:{value:L.map(h => new T.Vector4(...h.u, (h.half || [0, 0])[0]))}, holeV:{value:L.map(h => (h.half || [0, 0])[1])}});
const SOLID = (function(){
  const TA = Math.PI*2, plain = pos => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); return g; };
  function plan(p){
    const way = P => P.reduce((a, q, i) => { const r = P[(i + 1) % P.length]; return a + q[0]*r[1] - r[0]*q[1]; }, 0) > 0, up = way(p.outline), shp = new T.Shape(p.outline.map(q => new T.Vector2(q[0], q[1])));
    p.holes.forEach(h => shp.holes.push(new T.Path((way(h) === up ? h.slice().reverse() : h).map(q => new T.Vector2(q[0], q[1])))));
    const b = p.bevel || 0, d = p.w[1] - p.w[0], g = new T.ExtrudeGeometry(shp, {depth:Math.max(1e-4, d - 2*b), bevelEnabled:b > 0, bevelThickness:b, bevelSize:b, bevelOffset:-b, bevelSegments:3, curveSegments:24});
    g.translate(0, 0, p.w[0] + b); g.computeVertexNormals(); return smoothed(g, 24);
  }
  // a hollow body: its outside, its inside, and at each end a rim or a wall with holes
  function shell(p){
    const way = P => P.reduce((a, q, i) => { const r = P[(i + 1) % P.length]; return a + q[0]*r[1] - r[0]*q[1]; }, 0) > 0, ccw = P => way(P) ? P : P.slice().reverse(), O = ccw(p.outline), I = ccw(p.inner), list = [];
    const side = (P, a, b, out) => { const pos = []; P.forEach((q, i) => { const r = P[(i + 1) % P.length], A = [q[0], q[1], a], B = [r[0], r[1], a], C = [q[0], q[1], b], D = [r[0], r[1], b]; if (out) pos.push(...A, ...B, ...C, ...B, ...D, ...C); else pos.push(...A, ...C, ...B, ...B, ...C, ...D); }); list.push(plain(pos)); };
    const flat = (P, H, w, up) => { const s = new T.Shape(P.map(q => new T.Vector2(q[0], q[1]))); H.forEach(h => s.holes.push(new T.Path(ccw(h).slice().reverse().map(q => new T.Vector2(q[0], q[1]))))); let g = new T.ShapeGeometry(s); if (g.index) g = g.toNonIndexed(); const a = g.attributes.position.array;
      for (let i=0;i<a.length;i+=9){ a[i+2] = a[i+5] = a[i+8] = w; if (!up) for (let k=0;k<3;k++){ const t = a[i+3+k]; a[i+3+k] = a[i+6+k]; a[i+6+k] = t; } } list.push(plain(Array.from(a))); };
    const [w0, w1] = p.w, lo = p.open.includes('low'), hi = p.open.includes('high'), a = lo ? w0 : w0 + p.wall, b = hi ? w1 : w1 - p.wall;
    side(O, w0, w1, true); side(I, a, b, false);
    [[lo, p.holes.low, w0, a, false], [hi, p.holes.high, w1, b, true]].forEach(([open, H, out, inn, up]) => { if (open){ flat(O, [I], out, up); return; } flat(O, H, out, up); flat(I, H, inn, !up); H.forEach(h => side(ccw(h), Math.min(out, inn), Math.max(out, inn), false)); });
    return mergeGeos(list.map(g => smoothed(g, 24)));
  }
  // a section turned about w; its corners stay sharp, its soft lines are shaded as one
  function turned(p){
    if (p.teeth) return toothed(p);
    let L = p.loop; if (L.reduce((a, q, i) => { const r = L[(i + 1) % L.length]; return a + q[0]*r[1] - r[0]*q[1]; }, 0) < 0) L = L.slice().reverse();
    const n = 72, pos = [];
    L.forEach((a, i) => { const b = L[(i + 1) % L.length]; if (a[0] < 1e-6 && b[0] < 1e-6 || Math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-9) return;
      for (let k=0;k<n;k++){ const c0 = Math.cos(k/n*TA), s0 = Math.sin(k/n*TA), c1 = Math.cos((k + 1)/n*TA), s1 = Math.sin((k + 1)/n*TA), A0 = [a[0]*c0, a[0]*s0, a[1]], A1 = [a[0]*c1, a[0]*s1, a[1]], B0 = [b[0]*c0, b[0]*s0, b[1]], B1 = [b[0]*c1, b[0]*s1, b[1]];
        if (a[0] > 1e-6) pos.push(...A0, ...A1, ...B0); if (b[0] > 1e-6) pos.push(...A1, ...B1, ...B0); } });
    return smoothed(plain(pos), 24);
  }
  // one with teeth on a cone (a bevel wheel): two corners of its section stand higher and lower round about (forms.section is the twin)
  function toothed(p){
    const q = p.teeth, n = q.z*q.side.length, pos = [], row = Array.from({length:n}, (_, k) => { const [f, h] = q.side[k % q.side.length], a = TA*(0.25 + (Math.floor(k/q.side.length) + f)/q.z), c = Math.cos(a), s = Math.sin(a);
      return p.loop.map((v, i) => { const j = q.at.indexOf(i), r = j < 0 ? v[0] : v[0] + h*q.rise[j][0], w = j < 0 ? v[1] : v[1] + h*q.rise[j][1]; return [r*c, r*s, w]; }); });
    const tri = (A, B, C) => { const u = B.map((x, i) => x - A[i]), v = C.map((x, i) => x - A[i]); if (Math.hypot(u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0]) > 1e-9) pos.push(...A, ...B, ...C); };
    row.forEach((P, k) => { const Q = row[(k + 1) % n]; P.forEach((A, i) => { const j = (i + 1) % P.length; tri(A, Q[i], P[j]); tri(Q[i], Q[j], P[j]); }); });
    return smoothed(plain(pos), 24);
  }
  // a round section carried along a line without twisting; hollow with a bore, and closed at its ends
  function along(P, r, m, bore){
    const V = P.map(q => V3(q[0], q[1], q[2])), pos = [], nor = [], idx = [], rows = R => { let N = null; return V.map((c, i) => { const t = V[Math.min(V.length - 1, i + 1)].clone().sub(V[Math.max(0, i - 1)]).normalize();
      if (!N){ N = Math.abs(t.z) > 0.8 ? V3(1, 0, 0) : V3(0, 0, 1); } N.addScaledVector(t, -N.dot(t)).normalize(); const B = t.clone().cross(N), row = [];
      for (let j=0;j<m;j++){ const a = j/m*TA, d = N.clone().multiplyScalar(Math.cos(a)).addScaledVector(B, Math.sin(a)); row.push([c.clone().addScaledVector(d, R), d]); } return row; }); };
    const wall = (G, sg) => { const o = pos.length/3; G.forEach(row => row.forEach(([p, d]) => { pos.push(p.x, p.y, p.z); nor.push(sg*d.x, sg*d.y, sg*d.z); }));
      for (let i=0;i<G.length-1;i++) for (let j=0;j<m;j++){ const a = o + i*m + j, b = o + i*m + (j + 1) % m, c = a + m, d = b + m; if (sg > 0) idx.push(a, b, c, b, d, c); else idx.push(a, c, b, b, c, d); } };
    const out = rows(r), inn = bore ? rows(bore) : null; wall(out, 1); if (inn) wall(inn, -1);
    [[0, -1], [V.length - 1, 1]].forEach(([i, sg]) => { const t = V[Math.min(V.length - 1, i + 1)].clone().sub(V[Math.max(0, i - 1)]).normalize().multiplyScalar(sg), o = pos.length/3, put = p => { pos.push(p.x, p.y, p.z); nor.push(t.x, t.y, t.z); };
      out[i].forEach(([p]) => put(p)); if (inn) inn[i].forEach(([p]) => put(p)); else put(V[i]);
      for (let j=0;j<m;j++){ const a = o + j, b = o + (j + 1) % m, c = inn ? a + m : o + m, d = inn ? b + m : c; if (sg > 0){ idx.push(a, b, c); if (inn) idx.push(b, d, c); } else { idx.push(a, c, b); if (inn) idx.push(b, c, d); } } });
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); g.setIndex(idx); return g;
  }
  function piece(p){
    if (p.k === 'box') return new T.BoxGeometry(2*p.h[0], 2*p.h[1], 2*p.h[2]);
    if (p.k === 'plan') return plan(p);
    if (p.k === 'shell') return shell(p);
    if (p.k === 'turned') return turned(p);
    if (p.k === 'ball'){ const g = new T.SphereGeometry(1, 40, 24); g.scale(p.r[0], p.r[1], p.r[2]); g.computeVertexNormals(); return g; }
    if (p.k === 'coil'){ const n = Math.ceil(p.turns*24), P = []; for (let i=0;i<=n;i++){ const a = p.turns*TA*i/n; P.push([p.r*Math.cos(a), p.r*Math.sin(a), p.w[0] + (p.w[1] - p.w[0])*i/n]); } return along(P, p.wire, 8); }
    return along(p.path, p.r, p.r > 0.02*EXTENT.R ? 24 : 10, p.bore);
  }
  // a spring or a rod whose ends go with moving parts: turned and drawn longer or shorter between them; a spring's wire keeps its
  // thickness. at(part): the matrix of a part now (free.stretched is the twin)
  function stretch(sh, mesh, at){
    const p = sh.pieces[0], M = sh.places[0], coil = p.k === 'coil', L = coil ? p.w[1] + p.wire : Math.max(...p.loop.map(q => q[1])), a0 = V3(M[9], M[10], M[11]), w0 = V3(M[2], M[5], M[8]), b0 = a0.clone().addScaledVector(w0, L);
    const base = new T.Matrix4().set(M[0], M[1], M[2], M[9], M[3], M[4], M[5], M[10], M[6], M[7], M[8], M[11], 0, 0, 0, 1), g = mesh.geometry, q = g.attributes.position, n = g.attributes.normal, inv = base.clone().invert(), own = g.clone().applyMatrix4(inv), P = own.attributes.position.array.slice(), N = own.attributes.normal.array.slice();
    const rows = coil ? Math.ceil(p.turns*24) : 0, mid = i => { const k = i < (rows + 1)*8 ? Math.floor(i/8) : i < (rows + 1)*8 + 9 ? 0 : rows; return p.w[0] + (p.w[1] - p.w[0])*k/rows; };
    mesh.userData.flex = true; mesh.frustumCulled = false; const v = V3(), m = new T.Matrix4(), r = new T.Quaternion(), nm = new T.Matrix3(); let was = '';
    return () => { const e = sh.ends, a = e.from ? a0.clone().applyMatrix4(at(e.from)) : a0, b = e.to ? b0.clone().applyMatrix4(at(e.to)) : b0, key = [a, b].map(x => x.toArray().map(t => t.toFixed(4))).join(); if (key === was) return; was = key;
      const d = b.clone().sub(a), l = Math.max(1e-6, d.length()); r.setFromUnitVectors(w0, l > 1e-5 ? d.clone().divideScalar(l) : w0); m.makeRotationFromQuaternion(r).setPosition(a).multiply(new T.Matrix4().makeTranslation(-a0.x, -a0.y, -a0.z)).multiply(base).setPosition(a); nm.setFromMatrix4(m);
      const f = coil ? (Math.max(l, 2.1*p.wire) - 2*p.wire)/(L - 2*p.wire) : l/L;
      for (let i=0;i<q.count;i++){ const c = coil ? mid(i) : 0, z = P[3*i + 2]; v.set(P[3*i], P[3*i + 1], coil ? p.wire + (c - p.wire)*f + (z - c) : z*f).applyMatrix4(m); q.setXYZ(i, v.x, v.y, v.z); v.set(N[3*i], N[3*i + 1], N[3*i + 2]).applyMatrix3(nm); n.setXYZ(i, v.x, v.y, v.z); }
      q.needsUpdate = n.needsUpdate = true; g.boundingSphere = g.boundingBox = null; };
  }
  // the wall of a hole drilled through a solid, as far as it lies in it, and the bottom of a blind one (free.lining)
  function lining(h){
    const g = h.lining, a = V3(...h.axis), u = V3(...h.u), v = a.clone().cross(u), o = V3(...h.at), pos = [], n = g.rim.length, at = (j, t, k) => { const [x, y] = g.rim[j % n]; return o.clone().addScaledVector(u, x*k).addScaledVector(v, y*k).addScaledVector(a, t); }, tri = (...P) => P.forEach(p => pos.push(p.x, p.y, p.z));
    for (let j=0;j<n;j++) g.runs[j].forEach(([s0, s1]) => { const m = g.runs[(j + 1) % n].find(q => q[0] < s1 && q[1] > s0); if (!m) return; const A = at(j, s0, 1), B = at(j + 1, m[0], 1), C = at(j, s1, 1), D = at(j + 1, m[1], 1); tri(A, C, B, B, C, D); });
    g.caps.forEach(([t, K]) => { const c = at(0, t, 0); for (let j=0;j<n;j++){ const A = at(j, t, K[j]), B = at(j + 1, t, K[(j + 1) % n]); if (t < 0) tri(c, A, B); else tri(c, B, A); } });
    return pos.length ? smoothed(plain(pos), 24) : null;
  }
  // a line through points in space with its corners rounded: as many points whatever the corners (free.fillet)
  function fillet(P, r){
    const out = [P[0]];
    for (let i=1;i<P.length-1;i++){ const b = P[i], p = P[i-1].clone().sub(b), q = P[i+1].clone().sub(b), lp = Math.max(1e-6, p.length()), lq = Math.max(1e-6, q.length()), half = Math.acos(clamp(p.dot(q)/(lp*lq), -1, 1))/2, t = Math.max(1e-3*Math.min(lp, lq), Math.min(r/Math.tan(Math.max(half, 0.05)), 0.48*lp, 0.48*lq)), A = b.clone().addScaledVector(p, t/lp), B = b.clone().addScaledVector(q, t/lq);
      for (let j=0;j<9;j++){ const k = j/8; out.push(A.clone().multiplyScalar((1-k)*(1-k)).addScaledVector(b, 2*k*(1-k)).addScaledVector(B, k*k)); } }
    return out.concat([P[P.length-1]]);
  }
  // a thread, a cord or a wire through points that go with moving parts: laid anew through them wherever they are
  function thread(sh, mesh, at){
    const M = sh.places[0], base = new T.Matrix4().set(M[0], M[1], M[2], M[9], M[3], M[4], M[5], M[10], M[6], M[7], M[8], M[11], 0, 0, 0, 1), P0 = sh.line.points.map(p => V3(...p).applyMatrix4(base)), p = sh.pieces[0], g = mesh.geometry; let was = '';
    mesh.userData.flex = true; mesh.frustumCulled = false;
    return () => { const P = P0.map((q, i) => sh.riders[i] ? q.clone().applyMatrix4(at(sh.riders[i])) : q), key = P.map(q => q.toArray().map(t => t.toFixed(4))).join(); if (key === was) return; was = key;
      const n = along(fillet(P, sh.line.bend).map(q => [q.x, q.y, q.z]), p.r, p.r > 0.02*EXTENT.R ? 24 : 10, p.bore);
      if (g.attributes.position.count !== n.attributes.position.count){ ['position', 'normal'].forEach(k => g.setAttribute(k, n.attributes[k])); g.setIndex(n.index); } else ['position', 'normal'].forEach(k => { g.attributes[k].array.set(n.attributes[k].array); g.attributes[k].needsUpdate = true; });
      g.boundingSphere = g.boundingBox = null; };
  }
  // a clock spring: a strip wound from its shaft out to the wall, so many turns now, its inner end turned so far. It keeps its
  // length: tighter it lies near the shaft, looser near the wall (forms.strip is the twin)
  function strip(q, turns, turned, w, put){
    const even = q.gap*turns, room = Math.max(1e-6, q.r1 - q.r0 - even), m = (q.long/(TA*turns) - q.r0 - even/2)/room, p = 1/clamp(m, 0.04, 0.94) - 1, n = q.n;
    for (let i=0;i<=n;i++){ const u = i/n, r = q.r0 + even*u + room*Math.pow(u, p), a = turned*D2R + q.way*TA*turns*u, c = Math.cos(a), s = Math.sin(a), o = r + q.thick/2, k = r - q.thick/2;
      [[o, w[0], c, s, 0], [o, w[1], c, s, 0], [k, w[0], -c, -s, 0], [k, w[1], -c, -s, 0], [k, w[0], 0, 0, -1], [o, w[0], 0, 0, -1], [k, w[1], 0, 0, 1], [o, w[1], 0, 0, 1]].forEach(([R, z, x, y, e], j) => put(8*i + j, R*c, R*s, z, x, y, e));
      if (i === 0 || i === n){ const f = (i ? 1 : -1)*q.way; [[k, w[0]], [o, w[0]], [k, w[1]], [o, w[1]]].forEach(([R, z], j) => put(8*(n + 1) + (i ? 4 : 0) + j, R*c, R*s, z, -s*f, c*f, 0)); } }
  }
  const baseOf = M => new T.Matrix4().set(M[0], M[1], M[2], M[9], M[3], M[4], M[5], M[10], M[6], M[7], M[8], M[11], 0, 0, 0, 1);
  function spiral(sh){
    const q = sh.winds, n = q.n, N = 8*(n + 1) + 8, pos = new Float32Array(3*N), nor = new Float32Array(3*N), idx = [], side = (a, b, c, d, f) => { if (f) idx.push(a, b, c, b, d, c); else idx.push(a, c, b, b, c, d); };
    for (let i=0;i<n;i++){ const o = 8*i, k = q.way > 0; side(o, o + 1, o + 8, o + 9, !k); side(o + 2, o + 3, o + 10, o + 11, k); side(o + 4, o + 5, o + 12, o + 13, !k); side(o + 6, o + 7, o + 14, o + 15, k); }
    const e = 8*(n + 1); side(e, e + 1, e + 2, e + 3, q.way > 0); side(e + 4, e + 5, e + 6, e + 7, q.way < 0);
    strip(q, q.turns, 0, sh.pieces[0].w, (i, x, y, z, a, b, c) => { pos.set([x, y, z], 3*i); nor.set([a, b, c], 3*i); });
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(pos, 3)); g.setAttribute('normal', new T.BufferAttribute(nor, 3)); g.setIndex(idx); return g;
  }
  // it is laid anew as the parts at its ends turn. gone(part, axis): how many degrees a part has turned about this line
  function wind(sh, mesh, gone){
    const q = sh.winds, M = sh.places[0], base = baseOf(M), rot = new T.Matrix3().setFromMatrix4(base), axis = [M[2], M[5], M[8]], g = mesh.geometry, P = g.attributes.position, N = g.attributes.normal, v = V3(); let was = '';
    mesh.userData.flex = true; mesh.frustumCulled = false;
    return () => { const a = sh.ends.from ? gone(sh.ends.from, axis) : 0, b = sh.ends.to ? gone(sh.ends.to, axis) : 0, key = a.toFixed(2) + ' ' + b.toFixed(2); if (key === was) return; was = key;
      strip(q, Math.max(1, q.turns + q.way*(b - a)/360), a, sh.pieces[0].w, (i, x, y, z, nx, ny, nz) => { v.set(x, y, z).applyMatrix4(base); P.setXYZ(i, v.x, v.y, v.z); v.set(nx, ny, nz).applyMatrix3(rot); N.setXYZ(i, v.x, v.y, v.z); });
      P.needsUpdate = N.needsUpdate = true; g.boundingSphere = g.boundingBox = null; };
  }
  // a row of like pieces, each caught by the pins of a drum at its own moments (forms.plucked has worked them out)
  function pluck(sh, mesh){
    const K = sh.plucks, ax = V3(...K.axis), g = mesh.geometry, P = g.attributes.position, N = g.attributes.normal, p0 = P.array.slice(), n0 = N.array.slice(), per = P.count/sh.places.length, was = K.when.map(() => 0), v = V3(), r = new T.Quaternion(), O = K.at.map(o => V3(...o));
    mesh.userData.flex = true; mesh.frustumCulled = false;
    return t => { let any = false; K.when.forEach((W, k) => { const x = interp(W, t); if (Math.abs(x - was[k]) < 1e-4) return; was[k] = x; any = true; r.setFromAxisAngle(ax, K.turn*x*D2R);
        for (let i=k*per;i<(k + 1)*per;i++){ v.set(p0[3*i], p0[3*i + 1], p0[3*i + 2]).sub(O[k]).applyQuaternion(r).add(O[k]); P.setXYZ(i, v.x, v.y, v.z); v.set(n0[3*i], n0[3*i + 1], n0[3*i + 2]).applyQuaternion(r); N.setXYZ(i, v.x, v.y, v.z); } });
      if (any){ P.needsUpdate = N.needsUpdate = true; g.boundingSphere = g.boundingBox = null; } };
  }
  // the ribs across a belt, which show that it runs: they go along its line as fast as the rim of the wheel that drives it
  // or the links of a chain: each a plate in front and one behind, wide at its two pins and narrow between them, and the roller on
  // the pin it shares with the next. Every second link lies inside its neighbours; of an odd number the last goes from out to in
  function links(q, n){
    const [p, w, h] = q, A = [-105, -70, -35, 0, 35, 70, 105].map(a => a*D2R), P = A.map(a => [p/2 + h*Math.cos(a), h*Math.sin(a)]).concat([[0, 0.62*h]], A.map(a => [-p/2 - h*Math.cos(a), -h*Math.sin(a)]), [[0, -0.62*h]]), pos = [], nor = [], put = (a, b, c, m) => { pos.push(...a, ...b, ...c); nor.push(...m, ...m, ...m); };
    const outer = [0.4*w, 0.5*w], inner = [0.3*w, 0.395*w], at = (e, x, i) => { const f = clamp(x/p + 0.5, 0, 1); return e[0][i] + (e[1][i] - e[0][i])*f; };
    const plate = (e, sg) => P.forEach((a, i) => { const b = P[(i + 1) % P.length], z = (v, k) => [v[0], v[1], sg*at(e, v[0], k)], L = Math.hypot(b[0] - a[0], b[1] - a[1]), out = [(b[1] - a[1])/L, (a[0] - b[0])/L, 0];
      [[1, sg], [0, -sg]].forEach(([k, up]) => { const T3 = [z([0, 0], k), z(a, k), z(b, k)]; if (up > 0) put(...T3, [0, 0, 1]); else put(T3[0], T3[2], T3[1], [0, 0, -1]); });
      const lo = sg > 0 ? 0 : 1, hi = 1 - lo; put(z(a, lo), z(b, lo), z(a, hi), out); put(z(b, lo), z(b, hi), z(a, hi), out); });
    const round = (r, z0, z1, m, caps) => { for (let i=0;i<m;i++){ const a = i/m*TA, b = (i + 1)/m*TA, A0 = [p/2 + r*Math.cos(a), r*Math.sin(a)], B0 = [p/2 + r*Math.cos(b), r*Math.sin(b)], o = [Math.cos((a + b)/2), Math.sin((a + b)/2), 0];
      put([...A0, z0], [...B0, z0], [...A0, z1], o); put([...B0, z0], [...B0, z1], [...A0, z1], o); if (caps){ put([p/2, 0, z1], [...A0, z1], [...B0, z1], [0, 0, 1]); put([p/2, 0, z0], [...B0, z0], [...A0, z0], [0, 0, -1]); } } };
    for (let k=0;k<n;k++){ const e = n % 2 && k === n - 1 ? [outer, inner] : k % 2 ? [inner, inner] : [outer, outer]; plate(e, 1); plate(e, -1); round(0.29*p, -0.32*w, 0.32*w, 10); round(0.15*p, -0.54*w, 0.54*w, 8, true); }
    const g = plain(pos); g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); return g;
  }
  function ribs(sh){ if (sh.runs.link) return links(sh.runs.link, sh.runs.count); const own = new T.BoxGeometry(1, 1, 1).toNonIndexed(), one = plain(Array.from(own.attributes.position.array)); one.setAttribute('normal', own.attributes.normal.clone()); return mergeGeos(Array.from({length:sh.runs.count}, () => one.clone())); }
  function running(sh, mesh, wheel){
    const R = sh.runs, M = sh.places[0], base = new T.Matrix4().set(M[0], M[1], M[2], M[9], M[3], M[4], M[5], M[10], M[6], M[7], M[8], M[11], 0, 0, 0, 1), rot = new T.Matrix3().setFromMatrix4(base), W = V3(...R.axis), g = mesh.geometry, q = g.attributes.position, nq = g.attributes.normal;
    let L = (R.line || sh.pieces[0].outline).map(p => p.slice()); if (L.reduce((a, p, i) => { const r = L[(i + 1) % L.length]; return a + p[0]*r[1] - r[0]*p[1]; }, 0) < 0) L.reverse();
    const len = L.map((p, i) => Math.hypot(L[(i + 1) % L.length][0] - p[0], L[(i + 1) % L.length][1] - p[1])), all = len.reduce((a, b) => a + b, 0), P = q.array.slice(), N = nq.array.slice(), per = q.count/R.count, w0 = (sh.pieces[0].w[0] + sh.pieces[0].w[1])/2, v = V3(), turn = new T.Quaternion(); let gone = 0, last = null, was = null;
    const spot = u => { let s = ((u % all) + all) % all, i = 0; while (s > len[i] && i < len.length - 1) s -= len[i++]; const p = L[i], r = L[(i + 1) % L.length], f = len[i] ? s/len[i] : 0; return [p[0] + (r[0] - p[0])*f, p[1] + (r[1] - p[1])*f, (r[0] - p[0])/(len[i] || 1), (r[1] - p[1])/(len[i] || 1)]; };
    let longest = 0, half = 0; len.reduce((a, l) => { if (l > longest){ longest = l; half = a + l/2; } return a + l; }, 0); const one = Math.round(half/all*R.count) % R.count;      // (the link on the middle of the longest run: where it goes stands for the chain)
    mesh.userData.flex = true; mesh.frustumCulled = false;
    return () => { turn.setFromRotationMatrix(wheel()); const a = 2*Math.atan2(turn.x*W.x + turn.y*W.y + turn.z*W.z, turn.w); if (last !== null){ let d = a - last; d -= 2*Math.PI*Math.round(d/(2*Math.PI)); gone = (gone + d*R.r) % all; } last = a; if (was === gone) return; was = gone;
      for (let k=0;k<R.count;k++){ let [cx, cy, tx, ty] = spot(gone + all*k/R.count); if (R.link){ const h = all/R.count/2, a = spot(gone + all*k/R.count - h), b = spot(gone + all*k/R.count + h), d = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; cx = (a[0] + b[0])/2; cy = (a[1] + b[1])/2; tx = (b[0] - a[0])/d; ty = (b[1] - a[1])/d; }      // (a link lies straight between its two pins)
        if (R.link && k === one) mesh.userData.at = base.clone().multiply(new T.Matrix4().set(tx, -ty, 0, cx, ty, tx, 0, cy, 0, 0, 1, w0, 0, 0, 0, 1));
        for (let j=k*per;j<(k + 1)*per;j++){ const x = P[3*j]*R.rib[1], y = P[3*j + 1]*R.rib[0]; v.set(cx + x*tx + y*ty, cy + x*ty - y*tx, w0 + P[3*j + 2]*R.width).applyMatrix4(base); q.setXYZ(j, v.x, v.y, v.z); v.set(N[3*j]*tx + N[3*j + 1]*ty, N[3*j]*ty - N[3*j + 1]*tx, N[3*j + 2]).applyMatrix3(rot); nq.setXYZ(j, v.x, v.y, v.z); } }
      q.needsUpdate = nq.needsUpdate = true; g.boundingSphere = g.boundingBox = null; };
  }
  // the room round a wire, a coil or a rod that its glow fills
  function haze(sh){
    const L = sh.pieces.map(p => p.k === 'tube' ? along(p.path, p.r*3.2, 10) : p.k === 'coil' ? (() => { const n = Math.ceil(p.turns*24), P = []; for (let i=0;i<=n;i++){ const a = p.turns*TA*i/n; P.push([p.r*Math.cos(a), p.r*Math.sin(a), p.w[0] + (p.w[1] - p.w[0])*i/n]); } return along(P, p.wire*3.2, 8); })() : p.k === 'turned' && sh.form === 'rod' ? along([[0, 0, Math.min(...p.loop.map(q => q[1]))], [0, 0, Math.max(...p.loop.map(q => q[1]))]], Math.max(...p.loop.map(q => q[0]))*2.6, 16) : null).filter(Boolean);
    return L.length ? placedAt(mergeGeos(L), sh) : null;
  }
  return {stretch, wind, pluck, thread, ribs, running, haze, geo(sh){
    const walls = (sh.voids || []).filter(h => h.lining).map(lining).filter(Boolean); if (walls.length) return mergeGeos([body(sh)].concat(walls)); return body(sh); }};
  function body(sh){
    if (sh.winds) return placedAt(spiral(sh), sh);
    if (sh.runs && sh.runs.link) return ribs(sh);          // (`running` lays the links out, before the first picture)
    return placedAt(mergeGeos(sh.pieces.map(piece)), sh);
  }
  function placedAt(own, sh){
    const at = M => { const g = own.clone(); g.applyMatrix4(new T.Matrix4().set(M[0], M[1], M[2], M[9], M[3], M[4], M[5], M[10], M[6], M[7], M[8], M[11], 0, 0, 0, 1)); return g; };
    return sh.places.length > 1 ? mergeGeos(sh.places.map(at)) : at(sh.places[0]);
  }
})();
