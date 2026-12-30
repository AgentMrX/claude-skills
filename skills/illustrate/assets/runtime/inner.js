/* ================= inside the wall of a body, and limbs tied to moving parts =================
   An inlay is a second tissue in the wall of a body (scripts/inner.py checks and measures the same): it shows on the cut face,
   as a flat piece whose border is worked out where the plane of the cut meets it, and its grain runs along its own limbs. */
const INLAY_GRAIN = {fibres:'fibre', lines:'strands', lobes:'lobes', sponge:'sponge', cords:'bundles', dots:'dots'}, FIBRE_GRAIN = {along:'fibre', round:'ends', slant:'slants'};
// the flat sides that a cut leaves when it stands open by cf: [a point, two ways along it, the way out of what stays, the room along both]
function cutFaces(layer, cf){
  const out = [], b = CUT_BOX[layer];
  if (b){ const z = b.lo[2] === null ? 0 : b.lo[2] + (1.02*EXTENT.R - b.lo[2])*(1 - cf), lo = [b.lo[0], b.lo[1], b.lo[2] === null ? null : z], e = (k, f) => V3(k === 0 ? f : 0, k === 1 ? f : 0, k === 2 ? f : 0);
    [2, 0, 1].forEach(k => { const [i, j] = [[1, 2], [0, 2], [0, 1]][k]; [[lo[k], 1], [b.hi[k], -1]].forEach(([x, s]) => { if (x === null || Math.abs(x) > 5e4) return; out.push({o:e(k, x), u:e(i, 1), v:e(j, 1), n:e(k, s), room:[[lo[i], b.hi[i]], [lo[j], b.hi[j]]]}); }); }); return out; }
  cutRange(layer, cf).forEach((a, i) => { const s = i ? -1 : 1; out.push({o:V3(), u:V3(Math.sin(a), 0, Math.cos(a)), v:V3(0, 1, 0), n:V3(s*Math.cos(a), 0, -s*Math.sin(a)), room:[[0, null], [null, null]]}); }); return out;
}
// how far a point lies outside an inlay: its own limbs, or the body so much smaller; not in a hollow (body.Solid.inlay is the twin)
function inlayAt(F, h, x, y, z){ if (F.ownEnds && F.kept(x, y, z) < 0) return 1; let d = h.limbs.length ? 1e9 : -1e9; for (const l of h.limbs) d = Math.min(d, l.at(x, y, z)); d = Math.max(d, F.out(x, y, z) + (h.inset || 0)); for (const q of F.hollows){ if (d > 0) break; d = Math.max(d, -F.hollow(q, x, y, z, true)); } return d; }
// the same for all that the cut leaves of the body, ridges and what it lies on included
function wholeAt(F, x, y, z){ let d = F.out(x, y, z); if (F.limbs.some(l => l.flat.length)) d = Math.max(d, -F.kept(x, y, z)); if (F.host && d < 0) d = Math.max(d, -F.host.out(x, y, z)); for (const q of F.hollows){ if (d > 0) break; d = Math.max(d, -F.hollow(q, x, y, z)); } return d; }
// the piece of the faces that lies inside: a net of small squares, cut exactly where its border runs
function inlayGeo(B, h, layer, cf, fine, along){
  const F = B.F[''], L = h.limbs.length ? h.limbs : F.limbs, lift = h.whole ? (typeof B.sh.wave === 'string' ? -0.0016 : -0.0006)*EXTENT.R /* (what lies in a gut goes under its wall) */ : 0.0014*EXTENT.R*(1 + F.inlays.indexOf(h)), pos = [], aw = [], idx = [], p = V3();
  cutFaces(layer, cf).forEach(f => {
    const C = L.flatMap(l => l.C.map(q => { const d = q.c.clone().sub(f.o); return [d.dot(f.u), d.dot(f.v), Math.max(q.r, q.d)]; })), lo = [0, 1].map(k => Math.max(f.room[k][0] ?? -1e9, Math.min(...C.map(q => q[k] - q[2])))), hi = [0, 1].map(k => Math.min(f.room[k][1] ?? 1e9, Math.max(...C.map(q => q[k] + q[2])))); if (hi[0] <= lo[0] || hi[1] <= lo[1]) return;
    const s = Math.max(hi[0] - lo[0], hi[1] - lo[1])/fine, nx = Math.ceil((hi[0] - lo[0])/s), ny = Math.ceil((hi[1] - lo[1])/s), sx = (hi[0] - lo[0])/nx, sy = (hi[1] - lo[1])/ny, V = new Float32Array((nx + 1)*(ny + 1)), at = (a, b) => p.copy(f.o).addScaledVector(f.u, a).addScaledVector(f.v, b), val = (a, b) => { at(a, b); return h.whole ? wholeAt(F, p.x, p.y, p.z) : inlayAt(F, h, p.x, p.y, p.z); };
    for (let j=0;j<=ny;j++) for (let i=0;i<=nx;i++) V[i + j*(nx + 1)] = val(lo[0] + i*sx, lo[1] + j*sy);
    const known = new Map(), put = (key, a, b) => { let k = known.get(key); if (k !== undefined) return k; k = pos.length/3; known.set(key, k); at(a, b);
      let w = [a, b]; if (along && (h.limbs.length || h.follow)){ let best = 1e9, l = null; for (const q of L){ const d = q.at(p.x, p.y, p.z); if (d < best){ best = d; l = q; } } const t = l.f, A = l.C[l.k], Z = l.C[l.k + 1] || A, c = A.c.clone().lerp(Z.c, t), r = A.r + (Z.r - A.r)*t, dir = Z.c.clone().sub(A.c), side = V3().crossVectors(f.n, dir).normalize(); if (!l.long){ l.long = [0]; for (let i=1;i<l.C.length;i++) l.long.push(l.long[i-1] + l.C[i].c.distanceTo(l.C[i-1].c)); } w = [l.long[l.k] + dir.length()*t + 7.3*L.indexOf(l), h.follow ? F.out(p.x, p.y, p.z) : p.clone().sub(c).dot(side)/Math.max(r, 1e-4)*l.top]; }
      pos.push(p.x + f.n.x*lift, p.y + f.n.y*lift, p.z + f.n.z*lift); aw.push(w[0], w[1]); return k; };
    const way = V3().crossVectors(f.u, f.v).dot(f.n) > 0, ed = (i, j, i2, j2) => { const a = V[i + j*(nx + 1)], b = V[i2 + j2*(nx + 1)], t = a/(a - b); return put('e' + (i + j*(nx + 1)) + ',' + (i2 + j2*(nx + 1)), lo[0] + (i + (i2 - i)*t)*sx, lo[1] + (j + (j2 - j)*t)*sy); }, no = (i, j) => put(i + j*(nx + 1), lo[0] + i*sx, lo[1] + j*sy);
    for (let j=0;j<ny;j++) for (let i=0;i<nx;i++){ const Q = [[i, j], [i+1, j], [i+1, j+1], [i, j+1]], on = Q.map(q => V[q[0] + q[1]*(nx + 1)] < 0); if (!on.some(Boolean)) continue; const P = [];
      Q.forEach((q, k) => { const r = Q[(k + 1) % 4], b = on[(k + 1) % 4]; if (on[k]) P.push(no(...q)); if (on[k] !== b){ const [c, d] = q[0] + q[1]*(nx + 1) < r[0] + r[1]*(nx + 1) ? [q, r] : [r, q]; P.push(ed(c[0], c[1], d[0], d[1])); } });
      for (let k=1;k<P.length-1;k++) if (way) idx.push(P[0], P[k], P[k+1]); else idx.push(P[0], P[k+1], P[k]); } });
  if (h.whole) for (let i=0;i<idx.length;i+=3){ const k = idx[i+1]; idx[i+1] = idx[i+2]; idx[i+2] = k; }      // (drawn like the far side of the body, which the cut face is)
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('aw', new T.Float32BufferAttribute(aw, 2)); g.setAttribute('aT', new T.Float32BufferAttribute(new Float32Array(pos.length/3).fill(-1), 1)); g.setIndex(idx); g.computeVertexNormals(); return g;
}
function buildInlay(sh, X){
  const {id, N, parent} = X, B = bodyOf(sh.of), k = B.sh.inlays.findIndex(h => h.name === sh.name), h = B.F[''].inlays[k], role = roleOf(sh.material), along = /^(fibre|strands|bundles|lamella|slants)$/, own = B.sh.inlays[k].pattern, way = B.sh.inlays[k].fibres, grain = way ? FIBRE_GRAIN[way] : own ? INLAY_GRAIN[own] : FLAT_GRAIN[role];
  if (way && !h.limbs.length) h.follow = true;
  const o = new T.Mesh(inlayGeo(B, h, sh.clip, 1, 150, along.test(grain)), capOf(id, {c:(ROLES[role] || {}).cap || (ROLES[role] || {}).c || LOOK.cut.color, grain})), full = o.geometry; o.userData.part = id; o.userData.outer = true; o.userData.lifted = true; o.frustumCulled = false; parent.add(o); pickables.push(o); N.meshes.push(o); if (o.geometry.index.count === 0) o.userData.gone = true;
  if (B.F[''].hollows.length) goesWithWall(B, full, sh.name, true); else goesWith(B, F => F.limbs, full, sh.name); let was = 1, part = null;
  vaneSets.push({build(cf){ if (Math.abs(cf - was) < 1e-3) return; was = cf; if (part){ part.dispose(); part = null; } o.visible = cf > 0.02; o.geometry = cf > 0.985 || !o.visible ? full : (part = inlayGeo(B, h, sh.clip, cf, 60, along.test(grain))); }});
}
// the cut face of an `opaque` body, and of all that a squeeze runs along, where it really is, so that nothing behind it shows through: as far as the cut stands open. Each of its
// places goes along with the side of the wall that it is near: the outside, or a hollow
function buildFace(B, layer, own, mat){
  const F0 = B.F[''], g = inlayGeo(B, {limbs:[], whole:true}, layer, 1, 230, false), P = g.attributes.position.array.slice(); if (B.wave) g.setAttribute('still', new T.Float32BufferAttribute(P, 3)); const o = own(g, mat); o.userData.face = o.userData.lifted = true; if (!P.length) o.userData.gone = true;
  vaneSets.push({build(cf){ o.visible = cf > 0.985; }});
  goesWithWall(B, g, B.sh.name, true);
}
// a piece on the cut face (face: a flat one that lies in it) goes along with the side of the wall that each of its places is near
function goesWithWall(B, g, name, face){
  const F0 = B.F[''], P = g.attributes.position.array.slice(); if (!B.by.length && !B.wave) return;
  const N = face && g.attributes.normal; morphs(g, {pos:P, flat:N && N.array.slice() /* (neither a squeeze nor a swelling takes it out of the plane of the cut) */}, B.by, () => {
    const L = f => f.host ? [...f.limbs, ...f.host.limbs] : f.limbs, each = f => Object.fromEntries(B.by.map(q => [q, f(B.F[q])])), hole = i => f => [...f.hollows[i].limbs, ...f.hollows[i].beside, ...f.hollows[i].pillars], e = (2e-3*F0.size)**2;
    const S = [[(x, y, z) => F0.out(x, y, z), L], ...F0.hollows.map((h, i) => [(x, y, z) => F0.hollow(h, x, y, z), hole(i)]), ...(F0.host ? [[(x, y, z) => F0.host.out(x, y, z), f => f.host.limbs]] : [])].map(([f, w]) => { const Z = P.slice(), h = 1e-3*F0.size; for (let i=0;i<Z.length;i+=3) for (let k=0;k<2;k++){ const x = Z[i], y = Z[i+1], z = Z[i+2], v = f(x, y, z), a = f(x + h, y, z) - v, b = f(x, y + h, z) - v, c = f(x, y, z + h) - v, l = v/(Math.hypot(a, b, c) || 1); if (Number.isFinite(l)){ Z[i] -= a*l; Z[i+1] -= b*l; Z[i+2] -= c*l; } }
      const to = carriedBy(w(F0), each(w), Z); B.by.forEach(q => { for (let i=0;i<Z.length;i++) to[q][i] += P[i] - Z[i]; }); return [f, to]; });      // (as the nearest place of that side goes: what lies deep in the wall is not carried past its other side)
    const out = Object.fromEntries(B.by.map(q => [q, {pos:new Float32Array(P.length)}])); for (let i=0;i<P.length;i+=3){ const W = S.map(([f]) => 1/(f(P[i], P[i+1], P[i+2])**2 + e)), all = W.reduce((a, b) => a + b, 0); B.by.forEach(q => { const O = out[q].pos; for (let c=0;c<3;c++) O[i+c] = S.reduce((a, [, to], k) => a + to[q][i+c]*W[k], 0)/all; if (N){ const n = N.array, off = (O[i] - P[i])*n[i] + (O[i+1] - P[i+1])*n[i+1] + (O[i+2] - P[i+2])*n[i+2]; for (let c=0;c<3;c++) O[i+c] -= off*n[i+c]; } }); } return out;
  }, name, () => { g.boundingSphere = null; }, B.wave);
}
// what lies on the face of a cut is there when that cut stands open
function onFace(m){ vaneSets.push({build(cf){ m.visible = cf > 0.97; }}); }
/* ---------------- limbs tied to moving parts ----------------
   every place along the limb goes a share of the way of the part that holds either end (joint.py is the twin) */
// one that passes a single hinge is drawn taut: a string from bone to bone round the joint; a muscle grows thick as it shortens
// (joint.relaid is the twin). turned: how many degrees the joint has gone; gives the matrix of each place
function tautLimb(t, C){
  const q = t.taut, W = t.share, n = C.length, x = V3(...q.x), o = V3(...q.o), e1 = Math.abs(q.x[0]) < 0.7 ? V3(1, 0, 0) : V3(0, 1, 0); e1.addScaledVector(x, -e1.dot(x)).normalize(); const e2 = x.clone().cross(e1), PI = Math.PI, norm = v => ((v + PI) % TAU + TAU) % TAU - PI, far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const Q = C.map(c => { const d = c.clone().sub(o); return [d.dot(e1), d.dot(e2), d.dot(x)]; }), go = q.go || [0, 0, 0], rot = (p, w) => [p[0]*Math.cos(w) - p[1]*Math.sin(w) + go[0]*w/D2R, p[0]*Math.sin(w) + p[1]*Math.cos(w) + go[1]*w/D2R], ia = q.ia, ib = q.ib, sum = (L, a, b) => { let s = 0; for (let i=a;i<b;i++) s += L[i]; return s; };
  let swept = 0; for (let i=ia;i<ib;i++) swept += norm(Math.atan2(Q[i+1][1], Q[i+1][0]) - Math.atan2(Q[i][1], Q[i][0]));
  const ds = C.slice(1).map((c, i) => c.distanceTo(C[i])), end2 = sum(Q.slice(1).map((p, i) => far(p, Q[i])), ib, n - 1), all = sum(ds, 0, n - 1);
  const string = (a, b, turned) => { const da = Math.hypot(...a), db = Math.hypot(...b), r = Math.min(q.rho, 0.98*da, 0.98*db), ta = Math.acos(Math.min(1, r/Math.max(da, 1e-9))), tb = Math.acos(Math.min(1, r/Math.max(db, 1e-9))), arc = q.sg*turned - ta - tb; if (arc <= 0) return [a, b];
    const t0 = Math.atan2(a[1], a[0]) + q.sg*ta, m = Math.max(2, Math.floor(arc/0.12)), out = [a]; for (let k=0;k<=m;k++) out.push([r*Math.cos(t0 + q.sg*arc*k/m), r*Math.sin(t0 + q.sg*arc*k/m)]); out.push(b); return out; };
  const way = (P, i) => { const a = P[Math.min(i + 1, n - 1)], b = P[Math.max(i - 1, 0)]; return Math.atan2(a[1] - b[1], a[0] - b[0]); };
  return turned => {
    const a = turned*D2R, G = Q.slice(0, ia).map(p => [p[0], p[1]]).concat(string([Q[ia][0], Q[ia][1]], rot(Q[ib], a), swept + a), Q.slice(ib + 1).map(p => rot(p, a))), L = [0]; for (let i=1;i<G.length;i++) L.push(L[i-1] + far(G[i], G[i-1])); const len = L[L.length - 1];
    let part, fat;
    if (q.give){ const g = q.give.slice(1).map((v, i) => (v + q.give[i])/2); let k = (all - len)/(g.reduce((s, v, i) => s + v*ds[i], 0) || 1); k = Math.min(k, 0.72/Math.max(...g)); part = ds.map((s, i) => s*(1 - k*g[i])); const h = g.map(v => clamp(Math.pow(1 - k*v, -0.5), 0.85, 1.45)); fat = [h[0]].concat(h.slice(1).map((v, i) => (v + h[i])/2), [h[h.length - 1]]); }
    else { const head = L[ia], to = len - end2, A = sum(ds, 0, ia) || 1, B = sum(ds, ia, ib) || 1, Z = sum(ds, ib, n - 1) || 1; part = ds.map((s, i) => i < ia ? s*head/A : i < ib ? s*(to - head)/B : s*end2/Z); fat = C.map(() => 1); }
    const f = len/(sum(part, 0, n - 1) || 1); let at = [], s = 0, j = 0;
    for (let i=0;i<n;i++){ while (j < L.length - 2 && L[j+1] < s) j++; const u = clamp((s - L[j])/((L[j+1] - L[j]) || 1), 0, 1); at.push([G[j][0] + (G[j+1][0] - G[j][0])*u, G[j][1] + (G[j+1][1] - G[j][1])*u]); if (i < n - 1) s += part[i]*f; }
    let b = Math.min(1, Math.abs(turned)/30); b = b*b*(3 - 2*b); at = at.map((u, i) => { const r = rot(Q[i], a*W[i]); return [u[0]*b + r[0]*(1 - b), u[1]*b + r[1]*(1 - b)]; });
    for (let k=0;k<6;k++) at = at.map((c, i) => i === 0 || i === n - 1 ? c : [(at[i-1][0] + 2*c[0] + at[i+1][0])/4, (at[i-1][1] + 2*c[1] + at[i+1][1])/4]);
    let was = 0; return at.map((p, i) => { const v = way(at, i), g = was + norm(v - way(Q, i) - was), h = 1 + (fat[i] - 1)*b; was = g; let [X, Y] = p; if (q.give){ let m = [-Math.sin(v), Math.cos(v)]; if (m[0]*X + m[1]*Y <= 0) m = [-m[0], -m[1]]; const k = 0.8*(h - 1)*q.thick[i]*Math.min(1, i/12, (n - 1 - i)/12); X += m[0]*k; Y += m[1]*k; }
      const to = o.clone().addScaledVector(e1, X).addScaledVector(e2, Y).addScaledVector(x, Q[i][2] + go[2]*turned*W[i]); return new T.Matrix4().makeTranslation(to.x, to.y, to.z).multiply(new T.Matrix4().makeRotationAxis(x, g)).multiply(new T.Matrix4().makeScale(h, h, h)).multiply(new T.Matrix4().makeTranslation(-C[i].x, -C[i].y, -C[i].z)); });
  };
}
function tieLimb(sh, meshes){
  if (sh.flesh){ tieFlesh(sh); return; }      // (the outside of a limb: body.js)
  const t = sh.tied, W = t.share, K = W.length - 1, curve = pathCurve(sh), n = sh.path.length - 1, straight = t.straight, C = W.map((_, i) => { if (!straight) return curve.getPoint(i/K); const a = curve.getPoint(0); return a.lerp(curve.getPoint(1), i/K); });
  const rows = k => k ? (M0 => M0.mv.each || [M0.mv])(MOVERS[k]) : [], A = rows(t.from), Z = rows(t.to); let c = 0; while (c < Math.min(A.length, Z.length) && JSON.stringify(A[c]) === JSON.stringify(Z[c])) c++;
  const partly = (E, v, w) => { const m = new T.Matrix4(); E.forEach(e => { if (!e.turns) m.multiply(moverPose({turn:e.turn, line:e.line, way:e.way || [0, 0, 0]}, partWay(e, v)*w)); }); return m; };
  const S = meshes.map(m => { const q = m.geometry.attributes.position, P = q.array.slice(), n0 = m.geometry.attributes.normal, R = n0 ? n0.array.slice() : null, at = new Uint8Array(q.count), f = new Float32Array(q.count), p = V3(), d = V3(); m.frustumCulled = false; m.userData.flex = true;
    for (let i=0;i<q.count;i++){ p.set(P[3*i], P[3*i+1], P[3*i+2]); let best = 1e9; for (let k=0;k<K;k++){ d.copy(C[k+1]).sub(C[k]); const u = clamp(p.clone().sub(C[k]).dot(d)/(d.lengthSq() || 1), 0, 1), e = p.distanceTo(d.multiplyScalar(u).add(C[k])); if (e < best - 1e-9){ best = e; at[i] = k; f[i] = u; } } } return {m, P, R, at, f}; });
  const laid = t.taut ? tautLimb(t, C) : null; let was = null; const a0 = C[0], b0 = C[K], w0 = b0.clone().sub(a0), p = V3(), q = V3(), nm = V3();
  const pose = (va, vb) => { let M;
    if (straight){ const a = a0.clone().applyMatrix4(partly(A, va, 1)), b = b0.clone().applyMatrix4(partly(Z, vb, 1)), w = b.clone().sub(a), r = new T.Matrix4().makeRotationFromQuaternion(new T.Quaternion().setFromUnitVectors(w0.clone().normalize(), w.clone().normalize()));
      M = W.map((x, i) => { const c0 = C[i]; return new T.Matrix4().makeTranslation(a.x + w.x*i/K, a.y + w.y*i/K, a.z + w.z*i/K).multiply(r).multiply(new T.Matrix4().makeTranslation(-c0.x, -c0.y, -c0.z)); }); }
    else if (laid){ const mineZ = Z.length > c, e = (mineZ ? Z : A).slice(c).find(q => q.turn); const base = partly(A.slice(0, c), va, 1).multiply(partly(A.slice(c), va, 1)); M = laid(e.turn*partWay(e, mineZ ? vb : va)*(mineZ ? 1 : -1)).map(m => base.clone().multiply(m)); }
    else { const base = partly(A.slice(0, c), va, 1); M = W.map(x => base.clone().multiply(partly(A.slice(c), va, 1 - x)).multiply(partly(Z.slice(c), vb, x))); }
    return M; }; TIED[sh.name] = {from:t.from, to:t.to, pose};
  const set = () => { const va = t.from ? Math.max(0, MOVERS[t.from].v) : 0, vb = t.to ? Math.max(0, MOVERS[t.to].v) : 0, key = va.toFixed(4) + vb.toFixed(4); if (key === was) return; was = key; const M = pose(va, vb);
    S.forEach(s => { const g = s.m.geometry, X = g.attributes.position.array, Y = s.R ? g.attributes.normal.array : null; for (let i=0;i<s.at.length;i++){ const k = s.at[i], u = s.f[i], j = 3*i; p.set(s.P[j], s.P[j+1], s.P[j+2]); q.copy(p).applyMatrix4(M[k+1]); p.applyMatrix4(M[k]).lerp(q, u); X[j] = p.x; X[j+1] = p.y; X[j+2] = p.z; if (Y){ nm.set(s.R[j], s.R[j+1], s.R[j+2]).transformDirection(M[u > 0.5 ? k+1 : k]); Y[j] = nm.x; Y[j+1] = nm.y; Y[j+2] = nm.z; } } g.attributes.position.needsUpdate = true; if (Y) g.attributes.normal.needsUpdate = true; g.boundingSphere = g.boundingBox = null; }); };
  [t.from, t.to].filter((k, i, L) => k && L.indexOf(k) === i).forEach(k => MOVERS[k].each.push(set));
}
