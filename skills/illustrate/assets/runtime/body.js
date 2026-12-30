/* ================= organs that are no turned shape =================
   A body is one solid blended from limbs, with hollows in it; what is left between two hollows is one wall. It is worked out here
   as a field (how far a point lies outside the tissue), then as a net of triangles that beats: a second place of every point for
   each quantity its limbs follow. scripts/body.py is the twin that the build measures with (the ridges of a hollow are drawn
   here only). All of it is done once, before the page shows: ask the field as seldom as you can. */
const smin2 = (a, b, k) => { const h = k - Math.abs(a - b); return Math.min(a, b) - (h > 0 && k > 0 ? h*h/(4*k) : 0); };
class LimbField {
  constructor(sh, step, on){     // on: the quantity whose second shape it has
    const w = sh.swells && sh.swells.by === on ? sh.swells : null, pair = v => [v.map(x => Array.isArray(x) ? x[0] : x), Array.isArray(v[0]) ? v.map(x => x[1]) : null], [A, D] = pair(w && w.radius || sh.radius), path = w && w.path || sh.path;
    const curve = pathCurve({path}), n = path.length - 1, P = []; this.moves = !!w; this.top = Math.max(...A, ...(D || []));
    const ends = sh.path.map(q => { const a = pointOf(q); return eLocal(a[0], a[1], a[2]*D2R); });      // (cut up alike in both its shapes, so that a place in one is a place in the other)
    for (let i=0;i<n;i++){ const m = clamp(Math.ceil(ends[i].distanceTo(ends[i+1])/step), 3, 40); for (let j=0;j<m;j++) P.push(i + j/m); } P.push(n);
    let was = null; const a = (sh.roll || 0)*D2R;
    this.C = P.map(u => { const c = curve.getPoint(u/n), t = curve.getTangent(u/n), o = sh._level ? V3(0, 0, 1) : V3(c.x, 0, c.z); if (o.length() < 1e-3) o.copy(was || V3(0, 0, 1)); o.normalize().addScaledVector(t, -o.dot(t)); if (o.length() < 0.15) o.copy(was || V3(1, 0, 0)).addScaledVector(t, -(was || V3(1, 0, 0)).dot(t)); o.normalize(); if (was && o.dot(was) < 0) o.negate(); was = o.clone();
      const x = V3().crossVectors(t, o), d = o.clone().multiplyScalar(Math.cos(a)).addScaledVector(x, -Math.sin(a)); return {c, t, r:limbAt(A, u), d:D ? limbAt(D, u) : 0, o:d, x:V3().crossVectors(t, d)}; });
    const S = []; for (let i=0;i<this.C.length-1;i++){ const p = this.C[i], q = this.C[i+1], v = q.c.clone().sub(p.c); S.push(p.c.x, p.c.y, p.c.z, v.x, v.y, v.z, 1/(v.lengthSq() || 1e-12), p.r, q.r - p.r, p.d, q.d - p.d, p.o.x, p.o.y, p.o.z, 0, 0); }
    this.S = new Float64Array(S); this.oval = !!D; const box = new T.Box3().setFromPoints(this.C.map(q => q.c)), m = box.getCenter(V3()); this.mx = m.x; this.my = m.y; this.mz = m.z; this.far = Math.max(...this.C.map(q => q.c.distanceTo(m) + Math.max(q.r, q.d)));
    const G = []; for (let i=0;i<S.length;i+=128){ const j = Math.min(S.length, i + 128) - 16, A = this.C[i/16], Z = this.C[j/16 + 1], c = A.c.clone().add(Z.c).multiplyScalar(0.5); let far = 0; for (let k=i/16;k<=j/16+1;k++) far = Math.max(far, c.distanceTo(this.C[k].c) + Math.max(this.C[k].r, this.C[k].d)); G.push(c.x, c.y, c.z, far); } this.G = new Float64Array(G);      // eight stretches at a time: most of a long vessel is far from most places
    this.flat = (sh.ends || []).map((e, i) => { if (e !== 'cut') return null; const q = this.C[i ? this.C.length - 1 : 0]; return [q.c.x, q.c.y, q.c.z, ...(i ? q.t.toArray() : q.t.clone().negate().toArray()), Math.max(q.r, q.d)]; }).filter(Boolean); this.k = 0; this.f = 0;
  }
  below(x, y, z){ const a = x - this.mx, b = y - this.my, c = z - this.mz; return Math.sqrt(a*a + b*b + c*c) - this.far; }
  at(x, y, z){
    const S = this.S, G = this.G; let best = 1e9;
    for (let g=0;g<G.length;g+=4){ const p = x - G[g], q = y - G[g+1], s = z - G[g+2], u = best + G[g+3]; if (g && (u < 0 || p*p + q*q + s*s > u*u)) continue;
    for (let i=32*g, e=Math.min(S.length, 32*g + 128);i<e;i+=16){ let a = x - S[i], b = y - S[i+1], c = z - S[i+2], t = (a*S[i+3] + b*S[i+4] + c*S[i+5])*S[i+6]; t = t < 0 ? 0 : t > 1 ? 1 : t; a -= t*S[i+3]; b -= t*S[i+4]; c -= t*S[i+5]; const L = Math.sqrt(a*a + b*b + c*c); let r = S[i+7] + S[i+8]*t;
      if (this.oval){ const w = a*S[i+11] + b*S[i+12] + c*S[i+13], e = Math.sqrt(Math.max(0, L*L - w*w)/(r*r) + (w/(S[i+9] + S[i+10]*t))**2); r = e > 1e-9 ? L/e : Math.min(r, S[i+9] + S[i+10]*t); }
      if (L - r < best){ best = L - r; this.k = i/16; this.f = t; } } }
    return best;
  }
}
function unionAt(L, x, y, z, k){ let best = 1e9; for (let i=0;i<L.length;i++){ const q = L[i]; if (q.below(x, y, z) < best + k) best = best < 1e8 ? smin2(best, q.at(x, y, z), k) : q.at(x, y, z); } return best; }
class BodyField {
  constructor(sh, host, on){
    const size = Math.max(...sh.limbs.map(q => Math.max(...q.radius.flat()))), step = sh._fine ? size/9 : size/4, F = q => new LimbField(q, step, on); this.size = size; this.k = sh.blend ?? 0.25*size; this.host = host; this.limbs = sh.limbs.map(F);
    this.hollows = (sh.hollows || []).map(h => ({name:h.name, limbs:h.limbs.map(F), beside:(h.beside || []).map(n => this.limbs[sh.limbs.findIndex(q => q.name === n)]), pillars:(h.pillars || []).map(F), ridges:h.ridges || [], cords:null}));
    this.inlays = (sh.inlays || []).map(h => ({name:h.name, limbs:(h.limbs || []).map(F), inset:h.inset}));
    if (sh._fine) this.ownEnds = true;
  }
  out(x, y, z){ return unionAt(this.limbs, x, y, z, this.k); }
  // inside of the flat ends of its limbs (above 0), or beyond one of them
  kept(x, y, z){ let d = 1e9; for (const l of this.limbs) for (const e of l.flat){ const a = x - e[0], b = y - e[1], c = z - e[2]; if (this.ownEnds && a*e[3] + b*e[4] + c*e[5] > 0 && this.limbs.some(o => o !== l && o.at(x, y, z) < l.at(x, y, z))) continue; if (a*a + b*b + c*c < 2*e[6]*e[6]) d = Math.min(d, -(a*e[3] + b*e[4] + c*e[5])); } return d; }
  skin(x, y, z){ return this.host ? Math.min(this.out(x, y, z), this.host.out(x, y, z)) : this.out(x, y, z); }
  hollow(h, x, y, z, plain){
    let d = unionAt(h.limbs, x, y, z, 0.3*this.k); if (d > 2*this.k) return d;
    for (const q of h.beside) d = -smin2(-d, q.at(x, y, z), 0.3*this.k); if (plain) return d;
    if (h.ridges.length){ if (!h.cords) h.cords = h.ridges.flatMap(R => this.cords(h, R)); let m = 1e9, k = 0; for (const q of h.cords){ const a = x - q[0], b = y - q[1], c = z - q[2]; if (a*a + b*b + c*c < q[3]){ const v = q[4].at(x, y, z); if (v < m){ m = v; k = q[5]; } } } if (m < 1e8) d = -smin2(-d, m, k); }
    for (const q of h.pillars) if (q.below(x, y, z) < 2*this.k) d = -smin2(-d, q.at(x, y, z), 0.3*this.k);
    return d;
  }
  // the place on a hollow's wall at an angle round its first limb (0: away from the main axis) and a share of the way along it
  wall(h, th, u, sink){
    const C = h.limbs[0].C, i = u*(C.length - 1), q = C[Math.min(C.length - 1, Math.round(i))], d = q.o.clone().multiplyScalar(Math.cos(th)).addScaledVector(q.x, Math.sin(th)); if (i > C.length - 2) d.addScaledVector(q.t, (i - C.length + 2)*0.8).normalize();
    let lo = 0, hi = 2.5*h.limbs[0].top; for (let t=0;t<9;t++){ const m = (lo + hi)/2; if (this.hollow(h, q.c.x + d.x*m, q.c.y + d.y*m, q.c.z + d.z*m, true) < -sink) lo = m; else hi = m; } return q.c.clone().addScaledVector(d, lo);
  }
  // cords of muscle that run along the wall of a hollow, or round it, wander, and are tied to their neighbours here and there
  cords(h, R){
    const n = R.count, M = 8, [b0, b1] = R.between, [a0, a1] = (R.arc || [0, 360]).map(x => x*D2R), full = !R.arc, r = R.height*0.62, out = [], top = h.limbs[0].top;
    const add = (P, w) => { const path = P.map(p => [Math.hypot(p.x, p.z), p.y, Math.atan2(p.x, p.z)/D2R]), l = new LimbField({path, radius:w}, 0.8*top); out.push([l.mx, l.my, l.mz, (l.far + 2*R.height)**2, l, 0.5*R.height]); }, N = [];
    for (let k=0;k<n;k++){ const row = []; N.push(row); const w0 = hash1(k + 1)*6, from = 0.22*hash1(k + 5), to = 1 - 0.1*hash1(k + 9), share = (k + (full ? 0 : 0.5))/n; for (let i=0;i<=M;i++){ const v = from + (to - from)*i/M, wave = (0.3*Math.sin(w0 + 3.1*i/M + k) + 0.18*Math.sin(w0*2 + 7*i/M))/n; row.push(R.way === 'round' ? this.wall(h, a0 + (a1 - a0)*v, b0 + (b1 - b0)*(share + 0.5*wave), 0.25*r) : this.wall(h, a0 + (a1 - a0)*(share + wave), b0 + (b1 - b0)*v, 0.25*r)); } add(row, row.map((_, i) => r*(i === 0 ? 0.35 : i === M ? 0.6 : 0.82 + 0.3*hash1(k*7 + i)))); }
    for (let k=0;k<n - (full && R.way !== 'round' ? 0 : 1);k++) for (const i of [2, 4, 6]){ if (hash1(k*3 + i*11) < 0.42) continue; const A = N[k], B = N[(k+1) % n], up = hash1(k + i) > 0.5 ? 1 : -1, p = A[i], q = B[clamp(i + up, 0, M)], m = p.clone().lerp(q, 0.5); if (p.distanceTo(q) > 5*R.height + 1.2*top) continue; add([p, m, q], [0.7*r, 0.55*r, 0.7*r]); }
    return out;
  }
  // and finer strands between them, drawn as lines of their own: [[points], half their width]
  strands(h, R){
    const n = R.fine || 0, [b0, b1] = R.between, [a0, a1] = (R.arc || [0, 360]).map(x => x*D2R), out = [], r = 0.14*R.height;
    for (let k=0;k<n;k++){ const u = b0 + (b1 - b0)*(0.02 + 0.8*((k*0.61803) % 1)), th = a0 + (a1 - a0)*((k*0.7548777 + 0.13) % 1), lean = (hash1(k + 2) - 0.5)*1.5, long = 0.14 + 0.22*hash1(k + 4), P = []; for (let i=0;i<=5;i++){ const v = i/5, bow = 0.16*Math.sin(Math.PI*v)*(hash1(k + 8) - 0.5); P.push(R.way === 'round' ? this.wall(h, th + (a1 - a0)*long*(v - 0.5), Math.min(1, u + (lean*0.08 + bow*0.3)*v), 0.1*r) : this.wall(h, th + lean*0.5*v + bow, Math.min(1, u + (b1 - b0)*long*v), 0.1*r)); }
      const far = P.reduce((m, p, i) => i ? Math.max(m, p.distanceTo(P[i-1])) : m, 0); if (far < 1.1*h.limbs[0].top) out.push([P, r*(0.7 + 0.7*hash1(k + 6))]); }
    return out;
  }
  allHollows(x, y, z, plain){ let d = 1e9; for (let i=0;i<this.hollows.length;i++) d = Math.min(d, this.hollow(this.hollows[i], x, y, z, plain)); return d; }
}
/* the net: one point for each small cube that the surface passes through. Cubes far from it are asked by the block */
function netOf(f, lo, hi, cell){
  const N = [0, 1, 2].map(k => Math.ceil((hi[k] - lo[k])/cell) + 1), [nx, ny, nz] = N, V = new Float32Array(nx*ny*nz).fill(9), nxy = nx*ny, half = 0.87*1.3*cell;
  const fill = (i, j, k, B) => { const v = f(lo[0] + (i + B/2)*cell, lo[1] + (j + B/2)*cell, lo[2] + (k + B/2)*cell), far = Math.abs(v) > half*B, a1 = Math.min(nx, i + B), b1 = Math.min(ny, j + B), c1 = Math.min(nz, k + B);
    if (!far && B > 2){ const h = B/2; for (let c=0;c<2;c++) for (let b=0;b<2;b++) for (let a=0;a<2;a++) if (i + a*h < nx && j + b*h < ny && k + c*h < nz) fill(i + a*h, j + b*h, k + c*h, h); return; }
    for (let c=k;c<c1;c++) for (let b=j;b<b1;b++) for (let a=i;a<a1;a++) V[a + nx*b + nxy*c] = far ? v : f(lo[0] + a*cell, lo[1] + b*cell, lo[2] + c*cell); };
  for (let k=0;k<nz;k+=8) for (let j=0;j<ny;j+=8) for (let i=0;i<nx;i+=8) fill(i, j, k, 8);
  const at = new Int32Array(nxy*nz).fill(-1), pos = [], idx = [], g = new Float32Array(8);
  for (let k=0;k<nz-1;k++) for (let j=0;j<ny-1;j++) for (let i=0;i<nx-1;i++){
    const o = i + nx*j + nxy*k; let m = 0; for (let c=0;c<8;c++){ g[c] = V[o + (c & 1) + (c >> 1 & 1)*nx + (c >> 2)*nxy]; if (g[c] < 0) m |= 1 << c; } if (m === 0 || m === 255) continue;
    let x = 0, y = 0, z = 0, n = 0; for (let a=0;a<8;a++) for (let bit=1;bit<8;bit*=2){ const b = a | bit; if (b === a || (g[a] < 0) === (g[b] < 0)) continue; const t = g[a]/(g[a] - g[b]); x += (a & 1) + (bit === 1 ? t : 0); y += (a >> 1 & 1) + (bit === 2 ? t : 0); z += (a >> 2) + (bit === 4 ? t : 0); n++; }
    at[o] = pos.length/3; pos.push(lo[0] + (i + x/n)*cell, lo[1] + (j + y/n)*cell, lo[2] + (k + z/n)*cell); }
  const quad = (p, q, r, s, way) => { if (p < 0 || q < 0 || r < 0 || s < 0) return; if (way) idx.push(p, q, r, p, r, s); else idx.push(p, r, q, p, s, r); };
  for (let k=1;k<nz-1;k++) for (let j=1;j<ny-1;j++) for (let i=1;i<nx-1;i++){ const o = i + nx*j + nxy*k, a = V[o] < 0;
    if (a !== V[o + 1] < 0) quad(at[o - nx - nxy], at[o - nxy], at[o], at[o - nx], a); if (a !== V[o + nx] < 0) quad(at[o - 1 - nxy], at[o - 1], at[o], at[o - nxy], a); if (a !== V[o + nxy] < 0) quad(at[o - 1 - nx], at[o - nx], at[o], at[o - 1], a); }
  return {pos:new Float32Array(pos), idx};
}
// the way out at every point of a net, from the triangles round it
function slopes(P, I){
  const N = new Float32Array(P.length); for (let i=0;i<I.length;i+=3){ const a = 3*I[i], b = 3*I[i+1], c = 3*I[i+2], ux = P[b] - P[a], uy = P[b+1] - P[a+1], uz = P[b+2] - P[a+2], vx = P[c] - P[a], vy = P[c+1] - P[a+1], vz = P[c+2] - P[a+2], x = uy*vz - uz*vy, y = uz*vx - ux*vz, z = ux*vy - uy*vx; N[a] += x; N[a+1] += y; N[a+2] += z; N[b] += x; N[b+1] += y; N[b+2] += z; N[c] += x; N[c+1] += y; N[c+2] += z; }
  for (let i=0;i<N.length;i+=3){ const l = Math.sqrt(N[i]*N[i] + N[i+1]*N[i+1] + N[i+2]*N[i+2]) || 1; N[i] /= l; N[i+1] /= l; N[i+2] /= l; } return N;
}
const turnedRound = I => I.map((_, i) => I[i % 3 ? i + (i % 3 === 1 ? 1 : -1) : i]);
// one side of a body: the outside, or the wall of one hollow, without what lies in another hollow (g below 0). A wall may be far
// thinner than the cubes of the net, since either side has a net of its own
function sheet(f, g, limbs, cell, size, inward){
  const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; limbs.forEach(l => l.C.forEach(q => { const r = Math.max(q.r, q.d); ['x', 'y', 'z'].forEach((c, k) => { lo[k] = Math.min(lo[k], q.c[c] - r); hi[k] = Math.max(hi[k], q.c[c] + r); }); })); lo.forEach((_, k) => { lo[k] -= 2.2*cell; hi[k] += 2.2*cell; });
  const net = netOf(f, lo, hi, cell), P = net.pos, n = P.length/3; let I = net.idx;
  for (let t=0;t<2;t++){ const N = slopes(P, I); for (let i=0;i<P.length;i+=3){ const v = clamp(f(P[i], P[i+1], P[i+2]), -cell, cell); P[i] -= N[i]*v; P[i+1] -= N[i+1]*v; P[i+2] -= N[i+2]*v; } }
  if (g){ const v = new Float32Array(n), edge = new Uint8Array(n), keep = []; for (let i=0;i<n;i++) v[i] = g(P[3*i], P[3*i+1], P[3*i+2]);
    for (let i=0;i<I.length;i+=3){ const a = I[i], b = I[i+1], c = I[i+2]; if (v[a] < 0 && v[b] < 0 && v[c] < 0) continue; keep.push(a, b, c); if (v[a] < 0) edge[a] = 1; if (v[b] < 0) edge[b] = 1; if (v[c] < 0) edge[c] = 1; }
    let x = 0, y = 0, z = 0; const e = 0.015*size, go = f => { const v = f(x, y, z), a = f(x + e, y, z) - v, b = f(x, y + e, z) - v, c = f(x, y, z + e) - v, l = Math.sqrt(a*a + b*b + c*c) || 1, s = clamp(v*e/l, -0.3*size, 0.3*size)/l; x -= a*s; y -= b*s; z -= c*s; return Math.abs(v); };
    for (let i=0;i<n;i++){ if (!edge[i]) continue; const x0 = x = P[3*i], y0 = y = P[3*i+1], z0 = z = P[3*i+2]; go(g); const x1 = x, y1 = y, z1 = z; for (let t=0;t<5;t++){ const a = go(f), b = go(g); if (a + b < 4e-3*size) break; } if ((x - x0)**2 + (y - y0)**2 + (z - z0)**2 > 6.25*cell*cell){ x = x1; y = y1; z = z1; } P[3*i] = x; P[3*i+1] = y; P[3*i+2] = z; }
    I = keep; }
  const to = new Int32Array(n).fill(-1), Q = []; let m = 0; const J = I.map(k => { if (to[k] < 0){ to[k] = m++; Q.push(P[3*k], P[3*k+1], P[3*k+2]); } return to[k]; }); return {pos:new Float32Array(Q), idx:inward ? turnedRound(J) : J, cell};
}
// where the points of a sheet go as the limbs swell: each goes along with the limbs whose surface it is near, so that ridges stay
// ridges. L0: those limbs at rest, L1: the same for each quantity
function carriedBy(L0, L1, P){
  const keys = Object.keys(L1).filter(q => L1[q].some(l => l.moves)), n = P.length/3, out = {}, top = Math.max(...L0.map(l => l.top)); Object.keys(L1).forEach(q => { out[q] = keys.includes(q) ? new Float32Array(P) : P; }); if (!keys.length) return out; const D = keys.map(() => [0, 0, 0]);
  for (let i=0;i<n;i++){ const x = P[3*i], y = P[3*i+1], z = P[3*i+2]; let w = 0; D.forEach(d => { d[0] = d[1] = d[2] = 0; });
    for (let j=0;j<L0.length;j++){ const l = L0[j]; if (l.below(x, y, z) > top) continue; const d = Math.abs(l.at(x, y, z)), e = d*d + 0.02*l.top*l.top, s = 1/(e*Math.sqrt(e)); w += s;
      for (let q=0;q<keys.length;q++){ const b = L1[keys[q]][j]; if (!b.moves) continue; const k = l.k, f = l.f, A = l.C[k], B = l.C[k+1] || A, U = b.C[k], V = b.C[k+1] || U, cx = A.c.x + (B.c.x - A.c.x)*f, cy = A.c.y + (B.c.y - A.c.y)*f, cz = A.c.z + (B.c.z - A.c.z)*f, g = (U.r + (V.r - U.r)*f)/(A.r + (B.r - A.r)*f), d = D[q];
        d[0] += s*(U.c.x + (V.c.x - U.c.x)*f + (x - cx)*g - x); d[1] += s*(U.c.y + (V.c.y - U.c.y)*f + (y - cy)*g - y); d[2] += s*(U.c.z + (V.c.z - U.c.z)*f + (z - cz)*g - z); } }
    if (w) keys.forEach((q, k) => { const o = out[q], d = D[k]; o[3*i] += d[0]/w; o[3*i+1] += d[1]/w; o[3*i+2] += d[2]/w; }); }
  return out;
}
// a piece with a second place for each of several quantities (keys): it goes to all of them at once, each by its own share. `find`
// works those places out: when they are first needed, or in a free moment after the page has opened
const LATER = [];
function idly(){ const f = LATER.shift(); if (!f) return; f(); setTimeout(idly, 12); }
function morphs(g, rest, keys, find, name, after, wave){
  let goals = null; const v = {}, ready = () => { if (!goals){ goals = find(); if (wave) wave.feet(rest); } return goals; }; LATER.push(ready); if (LATER.length === 1) setTimeout(idly, 60);
  const put = (at, k) => { const goals = ready(), q = g.attributes[at]; if (!q || !rest[k]) return; const a = q.array, A = rest[k], n = a.length; a.set(A); keys.forEach(m => { const w = v[m], B = w && goals[m] ? goals[m][k] : null; if (!B || B === A) return; for (let i=0;i<n;i++) a[i] += (B[i] - A[i])*w; }); if (wave && k === 'pos'){ if (g.attributes.still){ g.attributes.still.array.set(a); g.attributes.still.needsUpdate = true; } wave.press(g, rest, keys.map(m => v[m] || 0).join()); } q.needsUpdate = true; };
  let stale = false; const more = wave ? wave.goes : [], last = keys.length + more.length - 1; keys.concat(more).forEach((n, i) => { const k = i < keys.length ? n : ' wave' + i; v[k] = 0; SWELLS.push({by:n, name, now:() => v[k], set(x){ x = clamp(x, 0, 1); if (Math.abs(x - v[k]) >= 2e-3 || x !== v[k] && (x === 0 || x === 1)){ v[k] = x; stale = true; } if (!stale || i < last) return; stale = false; if (wave) wave.stand(); put('normal', 'nor'); put('position', 'pos'); if (after) after(v); }}); });      // (all its quantities are set one after another: it is worked out once, after the last)
}
// the flat ends of a body's limbs, ring in ring: the coat inside, the wall, the coat outside
const RIM = 26;
function rimsOf(F, coats){
  const bands = [[], [], []], n0 = V3(), u = V3(), w = V3(), [ci, co] = coats.map(c => c ? c.thickness : 0);
  F.limbs.forEach(l => l.flat.forEach(e => { n0.set(e[3], e[4], e[5]); u.set(0, 0, 1); if (Math.abs(n0.z) > 0.8) u.set(1, 0, 0); u.addScaledVector(n0, -u.dot(n0)).normalize(); w.crossVectors(n0, u);
    for (let i=0;i<=RIM;i++){ const a = i/RIM*TAU, d = [0, 1, 2].map(k => u.getComponent(k)*Math.cos(a) + w.getComponent(k)*Math.sin(a)), at = r => [e[0] + d[0]*r, e[1] + d[1]*r, e[2] + d[2]*r], find = f => { let lo = 0, hi = 1.15*e[6]; for (let t=0;t<9;t++){ const m = (lo + hi)/2; if (f(...at(m)) < 0) lo = m; else hi = m; } return (lo + hi)/2; }; const ro = find((x, y, z) => F.out(x, y, z)), ri = F.hollows.length ? Math.min(ro, find((x, y, z) => F.allHollows(x, y, z, true))) : 0, k = Math.min(1, 0.8*(ro - ri)/(ci + co || 1)), g = 0.006*F.size, R = [ri - 2*g, ri + ci*k, ro - co*k, ro + g]; bands.forEach((B, j) => B.push(...at(R[j]), ...at(R[j+1]))); } }));
  return bands.map(B => new Float32Array(B));
}
const rimIndex = n => { const I = []; for (let r=0;r<n/(2*RIM + 2);r++) for (let i=0;i<RIM;i++){ const a = r*(2*RIM + 2) + 2*i; I.push(a, a+1, a+2, a+1, a+3, a+2); } return I; };
/* A squeeze that runs along a line through a body (`wave`): as its quantity goes from 0 to 1 a tight ring goes from one end of the line to the
   other; it is not there at either end. Where it is, the way through grows narrower, and the wall round it moves in by as much flesh as it
   has. body.py, Wave, is the twin. `feet`: for the points of a piece, the nearest place of the line; `press` moves them */
const WAVE_AT = 64, ringOfWave = x => { const y = Math.max(0, 1 - x*x); return y*y; };
class Wave {
  constructor(w, B){
    const F0 = B.F[''], c = pathCurve({path:w.path}), N = WAVE_AT, C = this.C0 = Array.from({length:N + 1}, (_, i) => c.getPoint(i/N)), room = f => (q, i, L) => this.roomAt(f, q, L[Math.max(0, i - 1)], L[Math.min(L.length - 1, i + 1)]), flat = L => new Float32Array(L.flatMap(q => q.toArray()));
    this.w = w; this.by = w.by; this.goes = [w.by].concat(w.strength || []); this.keys = B.by; const to = carriedBy(F0.limbs, Object.fromEntries(B.by.map(q => [q, B.F[q].limbs])), flat(C)); this.R0 = C.map(room(F0)); this.to = Object.fromEntries(B.by.map(q => { const L = C.map((_, i) => V3(to[q][3*i], to[q][3*i+1], to[q][3*i+2])); return [q, [L, L.map(room(B.F[q]))]]; }));
    this.S = [0]; for (let i=1;i<=N;i++) this.S.push(this.S[i-1] + C[i].distanceTo(C[i-1])); this.long = this.S[N] || 1e-6; this.C = C.map(q => q.clone()); this.R = this.R0.map(q => q.slice()); this.most = Array.isArray(w.squeeze) ? w.squeeze : [w.squeeze, w.squeeze]; this.on = [0, 0, 0];
    this.A = []; this.stand(true);
  }
  // across the line, and as near to the reader as it can be: [side, deep]
  axes(a, b){ const t = b.clone().sub(a).normalize(), o = Math.abs(t.z) < 0.95 ? V3(0, 0, 1) : V3(1, 0, 0); o.addScaledVector(t, -o.dot(t)).normalize(); return [t.cross(o), o]; }
  // how far the hollow reaches from a place of the line: to either side, to the front and to the back (into another way that opens there no further than twice the least)
  roomAt(f, q, a, b){
    const inn = f.hollows.length ? (x, y, z) => f.allHollows(x, y, z, true) : (x, y, z) => f.out(x, y, z), [u, o] = this.axes(a, b), least = Math.max(1e-6, -inn(q.x, q.y, q.z)); if (least <= 1e-6) return [least, least, least, least];
    return [[u, 1], [u, -1], [o, 1], [o, -1]].map(([d, s]) => { let r = least; for (let i=0;i<24;i++){ const v = inn(q.x + d.x*s*r, q.y + d.y*s*r, q.z + d.z*s*r); if (v > -4e-3*least) break; r = Math.min(2*least, r - v); } return r; });
  }
  // the room at a share f of stretch k, in the way that (x, y, z) goes from the line
  wide(k, f, x, y, z){ const [u, o] = this.A[k], P = this.R[k], Q = this.R[k+1], c = x*u.x + y*u.y + z*u.z, s = x*o.x + y*o.y + z*o.z, l = Math.sqrt(c*c + s*s) || 1e-6, i = c < 0 ? 1 : 0, j = s < 0 ? 3 : 2, a = c/l/(P[i] + (Q[i] - P[i])*f), b = s/l/(P[j] + (Q[j] - P[j])*f); return 1/(Math.sqrt(a*a + b*b) || 1e-6); }
  // where the line and the squeeze are now
  stand(first){
    const V = first ? [0, 0, ...this.keys.map(() => 0)] : [this.by, this.w.strength || null, ...this.keys].map(q => q === null ? 1 : clamp(qInput(q), 0, 1)), key = V.join(); if (key === this.key) return; this.key = key; const [v, much, ...K] = V;
    this.C.forEach((c, i) => { c.copy(this.C0[i]); for (let j=0;j<4;j++) this.R[i][j] = this.R0[i][j]; this.keys.forEach((q, k) => { const [L, R] = this.to[q]; c.x += (L[i].x - this.C0[i].x)*K[k]; c.y += (L[i].y - this.C0[i].y)*K[k]; c.z += (L[i].z - this.C0[i].z)*K[k]; for (let j=0;j<4;j++) this.R[i][j] += (R[i][j] - this.R0[i][j])*K[k]; }); });
    for (let i=0;i<WAVE_AT;i++) this.A[i] = this.axes(this.C[i], this.C[i+1]);
    const on = v > 0 && v < 1 ? much*smooth(clamp(v/0.1, 0, 1))*smooth(clamp((1 - v)/0.1, 0, 1)) : 0; this.on = [v*this.long, on*(this.most[0] + (this.most[1] - this.most[0])*v), on*(this.w.bulge || 0)];
  }
  tight(s){ const x = (s - this.on[0])/this.w.wide; return this.on[1]*ringOfWave(x) - this.on[2]*ringOfWave(x - 1.4); }
  foot(x, y, z, C, from = 0, to = WAVE_AT){ let best = 1e18, at = from; for (let i=from;i<to;i++){ const a = C[i], b = C[i+1], vx = b.x - a.x, vy = b.y - a.y, vz = b.z - a.z, qx = x - a.x, qy = y - a.y, qz = z - a.z, f = clamp((qx*vx + qy*vy + qz*vz)/((vx*vx + vy*vy + vz*vz) || 1e-12), 0, 1), d = (qx - vx*f)**2 + (qy - vy*f)**2 + (qz - vz*f)**2; if (d < best){ best = d; at = i + f; } } return at; }
  // what lies loose in the way may move along it as it swells: its nearest places are looked for where it is now
  near(rest, P, own){ const key = own + ';' + String(this.key).split(',').slice(2); if (rest.at === key) return rest.now; rest.at = key; const C = this.C, n = P.length/3, A = rest.now = rest.now || new Float32Array(n), few = []; for (let k=0;k<=WAVE_AT;k+=4) few.push(C[k]);
    for (let i=0;i<n;i++){ const x = P[3*i], y = P[3*i+1], z = P[3*i+2], k = 4*Math.floor(this.foot(x, y, z, few, 0, few.length - 1)); A[i] = this.foot(x, y, z, C, Math.max(0, k - 4), Math.min(WAVE_AT, k + 8)); } return A; }
  feet(rest){ if (rest.feet || this.loose) return; const P = rest.pos, n = P.length/3, A = rest.feet = new Float32Array(n); for (let i=0;i<n;i++) A[i] = this.foot(P[3*i], P[3*i+1], P[3*i+2], this.C0); }
  // how far out a point goes that was r from the line, at so far along it
  out(r, s, R){ const q = this.tight(s); return r <= R ? r*(1 - q) : Math.sqrt(Math.max((0.15*r)**2, r*r - R*R*(1 - (1 - q)*(1 - q)))); }
  press(g, rest, own){
    if (this.on[1] < 1e-4 && this.on[2] < 1e-4) return; const P = g.attributes.position.array, N = rest.nor && g.attributes.normal ? g.attributes.normal.array : null, A = this.loose ? this.near(rest, P, own) : rest.feet, h = 0.05*this.w.wide, lo = this.on[0] - this.w.wide, hi = this.on[0] + 2.4*this.w.wide;
    for (let i=0;i<A.length;i++){ const k = Math.min(WAVE_AT - 1, Math.floor(A[i])), f = A[i] - k, s = this.S[k] + (this.S[k+1] - this.S[k])*f; if (s < lo || s > hi) continue;
      const a = this.C[k], b = this.C[k+1], cx = a.x + (b.x - a.x)*f, cy = a.y + (b.y - a.y)*f, cz = a.z + (b.z - a.z)*f, j = 3*i, x = P[j] - cx, y = P[j+1] - cy, z = P[j+2] - cz, r = Math.sqrt(x*x + y*y + z*z); if (r < 1e-6) continue; const R = this.wide(k, f, x, y, z), m = this.out(r, s, R)/r, U = rest.flat, off = U ? (m - 1)*(x*U[j] + y*U[j+1] + z*U[j+2]) : 0; P[j] = cx + x*m; P[j+1] = cy + y*m; P[j+2] = cz + z*m; if (off){ P[j] -= off*U[j]; P[j+1] -= off*U[j+1]; P[j+2] -= off*U[j+2]; }
      if (N){ const l = this.S[k+1] - this.S[k] || 1, lean = (this.out(r, s + h, R) - this.out(r, s - h, R))/(2*h)*(N[j]*x + N[j+1]*y + N[j+2]*z)/r; N[j] -= (b.x - a.x)/l*lean; N[j+1] -= (b.y - a.y)/l*lean; N[j+2] -= (b.z - a.z)/l*lean; const q = Math.sqrt(N[j]**2 + N[j+1]**2 + N[j+2]**2) || 1; N[j] /= q; N[j+1] /= q; N[j+2] /= q; } }
    if (N) g.attributes.normal.needsUpdate = true;
  }
  // the same for one place: p at rest, now where the swelling alone has brought it
  place(p, now){ this.stand(); const at = this.loose ? this.foot(now.x, now.y, now.z, this.C) : this.foot(p.x, p.y, p.z, this.C0), k = Math.min(WAVE_AT - 1, Math.floor(at)), f = at - k, c = this.C[k].clone().lerp(this.C[k+1], f), d = now.clone().sub(c), r = d.length(); return r < 1e-6 ? now : c.addScaledVector(d, this.out(r, this.S[k] + (this.S[k+1] - this.S[k])*f, this.wide(k, f, d.x, d.y, d.z))/r); }
}
const waveOf = (sh, B, host) => typeof sh.wave === 'string' ? Object.assign(Object.create(bodyOf(sh.wave).wave), {loose:true, on:[0, 0, 0], key:null}) : sh.wave ? new Wave(sh.wave, B) : host ? host.wave : null;
/* Fibres that are seen to run one way over the outside of a body: fine lines traced over it along its limbs, round them, or slantwise */
function fibresOn(B, way){
  const F = B.F[''], G = GRAIN_UNIT(), P = B.sides[0].attributes.position.array, I = B.sides[0].index.array, used = new Set(), out = [], cell = 0.19*G, key = p => Math.floor(p.x/cell) + ',' + Math.floor(p.y/cell) + ',' + Math.floor(p.z/cell), e = 0.01*F.size, n = V3(), t = V3(), step = 0.3*G, p = V3(), a = way === 'along' ? 0 : way === 'round' ? 90*D2R : 48*D2R;
  const look = () => { const v = F.out(p.x, p.y, p.z); n.set(F.out(p.x + e, p.y, p.z) - v, F.out(p.x, p.y + e, p.z) - v, F.out(p.x, p.y, p.z + e) - v).normalize(); let top = 0; t.set(0, 0, 0); F.limbs.forEach(l => { if (l.below(p.x, p.y, p.z) > l.top) return; const d = l.at(p.x, p.y, p.z), w = 1/(d*d + 0.02*l.top*l.top)**1.5, q = l.C[l.k].t; const s = top && t.dot(q) < 0 ? -1 : 1; top = 1; t.addScaledVector(q, s*w); }); t.addScaledVector(n, -t.dot(n)); if (t.lengthSq() < 1e-12) return null; t.normalize(); if (a) t.applyAxisAngle(n, a); return v; };
  const free = () => (!F.host || F.host.out(p.x, p.y, p.z) > 0) && F.allHollows(p.x, p.y, p.z, true) > 0 && (!F.limbs.some(l => l.flat.length) || F.kept(p.x, p.y, p.z) > 0);
  const m = Math.min(6000, I.length); for (let i=0;i<m && out.length<900;i++){ const k = 3*I[Math.floor(hash1(i + 1)*I.length)]; p.set(P[k], P[k+1], P[k+2]); if (used.has(key(p)) || !free()) continue; const start = p.clone(), mine = new Set([key(p)]), long = (3 + 5*hash1(i*7 + 3))*G/step/2, L = [];
    for (const sg of [1, -1]){ p.copy(start); const H = []; let was = null; for (let j=0;j<long;j++){ const v = look(); if (v === null) break; if (was && was.dot(t) < 0) t.negate(); was = was || V3(); was.copy(t); p.addScaledVector(n, -v); H.push(p.clone().addScaledVector(n, 0.012*G)); p.addScaledVector(t, sg*step); const c = key(p); if (used.has(c) || !free()) break; mine.add(c); } if (sg > 0) L.push(...H.reverse()); else L.push(...H.slice(1)); }
    mine.forEach(c => used.add(c)); if (L.length > 3) out.push([L, [0.024*G, 0.014*G]]); }
  const g = flatGeo(tubesOf(out, 3)), wide = g.attributes.uv; for (let i=0;i<wide.count;i++) wide.setX(i, 0.018*G); return g;
}
const BODIES = {}, BODY_OF = {}, HOLLOW_OF = {};
DATA.parts.forEach(p => (p.shapes || []).forEach(sh => { if (sh.type === 'body'){ BODY_OF[sh.name] = sh; (sh.hollows || []).forEach(h => { HOLLOW_OF[h.name] = sh.name; }); } }));
function bodyOf(name){
  if (BODIES[name]) return BODIES[name];
  const sh = BODY_OF[name], host = sh.over ? bodyOf(sh.over) : null, by = [...new Set([...(sh.by || []), ...(host ? host.by : [])])] /* its own first: three at most, and only those move its cut face (wallMap); those of the body it lies on move only the outside it shares with that */, F = {}, B = BODIES[name] = {sh, by, F};
  const field = q => new BodyField(sh, host ? host.F[q] || host.F[''] : null, q); F[''] = field(''); by.forEach(q => { F[q] = field(q); });
  const F0 = F[''], size = F0.size, box = F0.limbs.flatMap(l => l.C.map(q => [q.c, Math.max(q.r, q.d)])), lo = ['x', 'y', 'z'].map(c => Math.min(...box.map(([p, r]) => p[c] - r))), hi = ['x', 'y', 'z'].map(c => Math.max(...box.map(([p, r]) => p[c] + r))), thin = L => Math.min(...L.map(q => Math.min(...q.radius.flat()))), wideAll = Math.max(...hi.map((h, k) => h - lo[k])), fine = L => clamp(thin(L)/(sh.hollows && sh.hollows.length ? 1.9 : 1.5), sh._fine ? Math.min(EXTENT.R/38, Math.max(EXTENT.R/110, wideAll/120)) : EXTENT.R/38, EXTENT.R/26); B.lo = lo; B.hi = hi;
  const wave = B.wave = waveOf(sh, B, host);
  const ends = F0.limbs.some(l => l.flat.length), nh = F0.hollows.length, S = [], each = f => Object.fromEntries(by.map(q => [q, f(F[q])]));
  { const s = sheet((x, y, z) => F0.out(x, y, z), nh || ends || host ? (x, y, z) => { let d = ends ? F0.kept(x, y, z) : 1e9; if (host && d > 0) d = Math.min(d, F0.host.out(x, y, z)); return d > 0 && nh ? Math.min(d, F0.allHollows(x, y, z, true)) : d; } : null, F0.limbs, fine(sh.limbs), size, false); const L = f => host ? [...f.limbs, ...f.host.limbs] : f.limbs; s.ways = [L(F0), each(L)]; S.push(s); }
  F0.hollows.forEach((h, i) => { const s = sheet((x, y, z) => F0.hollow(h, x, y, z), (x, y, z) => { let d = -F0.out(x, y, z); if (ends) d = Math.min(d, F0.kept(x, y, z)); if (d > 0) F0.hollows.forEach((o, k) => { if (k !== i && d > 0) d = Math.min(d, F0.hollow(o, x, y, z, true)); }); return d; }, h.limbs, h.ridges.length ? EXTENT.R/45 : fine(sh.hollows[i].limbs), size, true), L = f => { const o = f.hollows[i]; return [...o.limbs, ...o.beside, ...o.pillars]; }; s.ways = [L(F0), each(L)];
    if (h.ridges.length){ const n = s.pos.length/3, t = s.tint = new Float32Array(2*n), soft = 0.65*h.ridges[0].height, own = h.pillars.filter((_, k) => !(sh.hollows[i].pillars[k].material)); for (let k=0;k<n;k++){ const x = s.pos[3*k], y = s.pos[3*k+1], z = s.pos[3*k+2]; let m = soft; for (const q of h.cords){ const a = x - q[0], b = y - q[1], c = z - q[2]; if (m > 0 && a*a + b*b + c*c < q[3]) m = Math.min(m, q[4].at(x, y, z)); } for (const q of own) if (q.below(x, y, z) < m) m = Math.min(m, q.at(x, y, z)); t[2*k] = smooth(clamp(1.05 - m/soft, 0, 1)); } } S.push(s); });
  if (host){ const s = sheet((x, y, z) => F0.host.out(x, y, z), (x, y, z) => -F0.out(x, y, z), F0.limbs, fine(sh.limbs)*1.5, size, true); s.ways = [F0.host.limbs, each(f => f.host.limbs)]; S.push(s); }      // where it lies on the other: seen by nobody, but its cut face ends there
  const join = L => { const a = new Float32Array(L.reduce((s, q) => s + q.length, 0)); let o = 0; L.forEach(q => { a.set(q, o); o += q.length; }); return a; };
  S.forEach(s => { s.nor = slopes(s.pos, s.idx); });
  const rims = ends ? rimsOf(F0, [sh.lining, sh.skin]) : null, rim = rims ? rims[1] : new Float32Array(0), rimAll = () => ends ? B.rimTo || (B.rimTo = each(f => rimsOf(f, [sh.lining, sh.skin]))) : null, rI = rimIndex(rim.length/3), rN = slopes(rim, rI);
  const rest = {pos:join([...S.map(s => s.pos), rim]), nor:join([...S.map(s => s.nor), rN])}, goals = () => { const G = S.map(s => carriedBy(...s.ways, s.pos)), R = rimAll(), out = {}; by.forEach(q => { out[q] = {pos:join([...G.map(g => g[q]), R ? R[q][1] : rim]), nor:join([...G.map((g, i) => g[q] === S[i].pos ? S[i].nor : slopes(g[q], S[i].idx)), rN])}; }); return out; };
  let from = 0; const sets = S.map(s => { const o = from; from += s.pos.length/3; return o ? s.idx.map(k => k + o) : s.idx; }); if (rI.length) sets[0] = sets[0].concat(rI.map(k => k + from));
  B.pos = new T.BufferAttribute(rest.pos.slice(), 3); B.nor = new T.BufferAttribute(rest.nor.slice(), 3); B.uv = new T.BufferAttribute(join([...S.map(s => s.tint || new Float32Array(s.pos.length/3*2)), new Float32Array(rim.length/3*2)]), 2);
  const geo = idx => { const g = new T.BufferGeometry(); g.setAttribute('position', B.pos); g.setAttribute('normal', B.nor); g.setAttribute('uv', B.uv); g.setIndex(idx); return g; };
  B.all = geo([].concat(...sets)); B.sides = (host ? sets.slice(0, -1) : sets).map(geo); B.tinted = S.map(s => !!s.tint); if (by.length || wave) morphs(B.all, rest, by, goals, name, v => { by.forEach((q, i) => { if (B.map && i < 3) B.map.beat.value.setComponent(i, v[q]); }); [B.all, ...B.sides].forEach(g => { g.boundingSphere = null; }); }, wave);
  B.coats = !rims ? [] : [[0, sh.lining], [2, sh.skin]].filter(([, c]) => c).map(([k, c]) => { const g = new T.BufferGeometry(), N = slopes(rims[k], rI); g.setAttribute('position', new T.BufferAttribute(rims[k].slice(), 3)); g.setAttribute('normal', new T.BufferAttribute(N, 3)); g.setAttribute('uv', new T.BufferAttribute(new Float32Array(rims[k].length/3*2), 2)); g.setIndex(rI); if (by.length || wave) morphs(g, {pos:rims[k].slice()}, by, () => { const R = rimAll(); return Object.fromEntries(by.map(q => [q, {pos:R[q][k]}])); }, name, () => { g.boundingSphere = null; }, wave); return [g, c.material]; });
  return B;
}
/* the cut face: how far each place lies from the nearest hollow and from the outside, at rest and at each of the quantities, so that
   fibres follow the wall and a thin coat lies on either side of it, whatever the beat */
const DEEP = 2.0;
function wallMap(B){
  if (B.map) return B.map;
  const N = B.lo.map((l, k) => clamp(Math.round((B.hi[k] - l)/(0.55*GRAIN_UNIT())), 8, 52)), n = N[0]*N[1]*N[2], S = ['', ...B.by].slice(0, 4), goes = Math.max(0, ...B.by.slice(0, 3).map(q => { const go = (L, M) => Math.max(0, ...L.map((l, i) => l.moves || M[i].moves ? Math.max(...l.C.map((p, k) => { const u = M[i].C[k] || p; return p.c.distanceTo(u.c) + Math.abs(p.r - u.r); })) : 0)), F = B.F[q], F0 = B.F['']; return Math.max(go(F0.limbs, F.limbs), ...F0.hollows.map((h, i) => go(h.limbs, F.hollows[i].limbs))); })), wide = goes > 0.8*DEEP*GRAIN_UNIT() /* a wall that goes far: its distances are kept as far out as it goes */, far = wide ? 1.4*goes : DEEP*GRAIN_UNIT(), H = new Uint8Array(4*n), O = new Uint8Array(4*n), code = v => clamp(Math.round((v/far*0.5 + 0.5)*255), 0, 255); let i = 0;
  for (let c=0;c<N[2];c++) for (let b=0;b<N[1];b++) for (let a=0;a<N[0];a++, i+=4){ const x = B.lo[0] + (B.hi[0] - B.lo[0])*(a + 0.5)/N[0], y = B.lo[1] + (B.hi[1] - B.lo[1])*(b + 0.5)/N[1], z = B.lo[2] + (B.hi[2] - B.lo[2])*(c + 0.5)/N[2], F0 = B.F[''], o = -F0.out(x, y, z), away = o < -0.7*far, h = away && !wide ? far : F0.allHollows(x, y, z, true), still = away && !wide || !wide && h < -0.9*far; for (let k=0;k<4;k++){ const F = !still && k && k < S.length ? B.F[S[k]] : null; H[i+k] = F ? code(F.allHollows(x, y, z, true)) : k ? H[i] : code(h); O[i+k] = F ? code(-F.out(x, y, z)) : k ? O[i] : code(o); } }
  const tex = d => { const t = new T.Data3DTexture(d, ...N); t.format = T.RGBAFormat; t.minFilter = t.magFilter = T.LinearFilter; t.unpackAlignment = 1; t.needsUpdate = true; return {value:t}; };
  return B.map = {far:2*far/GRAIN_UNIT(), hole:tex(H), rind:tex(O), beat:{value:new T.Vector3()}, lo:{value:V3(...B.lo)}, wide:{value:V3(...B.hi.map((h, k) => h - B.lo[k]))}};
}
const WALL_GRAIN = `
#ifdef WALLED
uniform highp sampler3D wHole; uniform highp sampler3D wRind; uniform vec3 wBeat; uniform vec3 wLo; uniform vec3 wWide; uniform vec4 wCoat; uniform vec3 wIn; uniform vec3 wOut; uniform vec3 wRidge;
vec3 walled(vec3 own, vec3 L){
  vec3 q = (L - wLo)/wWide; vec4 a = texture(wHole, q), b = texture(wRind, q); float far = wCoat.z*unit;
  float h = (a.r + dot(a.gba - vec3(a.r), wBeat) - 0.5)*far, o = (b.r + dot(b.gba - vec3(b.r), wBeat) - 0.5)*far, x = 0.62*L.x + 0.78*L.y + 0.4*L.z;
  vec3 c = grainOf(own, vec2(x, 0.5*(h - o)), -1.0); float f = max(fwidth(h), fwidth(o))*pxr;
  if (wCoat.x > 0.0 && h < wCoat.x + f){ c = mix(wIn, c, smoothstep(wCoat.x - f, wCoat.x, h)); c *= 1.0 - 0.6*pen(abs(h - wCoat.x), f, 1.0); }
  if (wCoat.w > 0.0 && h < 0.0){ vec3 r = grainOf(wRidge, vec2(x, h), -1.0); c = mix(c, r, smoothstep(0.0, max(f, 0.04*unit), -h)); }      // a ridge that the cut goes through
  if (wCoat.y > 0.0 && o < wCoat.y + f){ c = mix(wOut, c, smoothstep(wCoat.y - f, wCoat.y, o)); c *= 1.0 - 0.5*pen(abs(o - wCoat.y), f, 1.0); }
  return c;
}
#endif
`;
const capOfRole = name => new T.Color((ROLES[roleOf(name)] || {}).cap || LOOK.cut.color);
/* ---------------- valves ----------------
   Leaves hang from a ring, thin as cloth: a surface without a thickness. Shut, they meet along a line; open, they hang down the
   way through (leaves) or lie against the wall (pockets). [{mid, half, long}] in the plane of the ring, the first at angle 0 */
function leavesOf(sh){ const L = Array.isArray(sh.leaves) ? sh.leaves : Array.from({length:sh.leaves}, () => ({arc:360/sh.leaves})); let a = -L[0].arc*D2R/2; return L.map(l => { const w = l.arc*D2R, q = {mid:a + w/2, half:w/2, long:l.length || sh.length}; a += w; return q; }); }
function valveState(sh, open){
  const R = sh.radius, L = leavesOf(sh), n = L.length, NU = 22, NV = 11, dir = (a, r, t) => [r*Math.cos(a), r*Math.sin(a), t], mix3 = (p, q, k) => [p[0] + (q[0] - p[0])*k, p[1] + (q[1] - p[1])*k, p[2] + (q[2] - p[2])*k], big = L.reduce((m, l) => l.half < m.half ? l : m, L[0]);
  // where two leaves meet: from the middle to a corner; between two of unlike breadth it is a curve that gives way to the larger
  const meet = (l, sg, e, t) => { const c = dir(l.mid + sg*l.half, R*0.98, 0); if (n !== 2) return [c[0]*e, c[1]*e, t]; const d = dir(l.mid - sg*l.half, R*0.98, 0), m = mix3(c, d, 0.5), s = 0.2*R*(1 - e*e), k = dir(big.mid, -1, 0); return [m[0] + (c[0] - m[0])*e + k[0]*s, m[1] + (c[1] - m[1])*e + k[1]*s, t]; };
  return L.map((l, at) => { const G = [];
    for (let i=0;i<=NU;i++){ const u = i/NU*2 - 1, a = l.mid + u*l.half, e = Math.abs(u), sg = Math.sign(u || 1), row = [], round = Math.cos(u*Math.PI/2); G.push(row);
      for (let j=0;j<=NV;j++){ const v = j/NV; let shut, wide;
        if (sh.kind === 'leaves'){ const long = l.long*(0.26 + 0.74*round**0.7)*(1 + 0.05*Math.sin(7*u + 3*at) - 0.04*Math.cos(13*u + at)), w = Math.min(1, v/0.78);
          shut = mix3(dir(a, R, 0), meet(l, sg, e, 0.32*R*(1 - 0.75*e*e)), w); shut[2] -= 0.2*R*Math.sin(Math.PI*w)*Math.sqrt(Math.max(0, 1 - e*e)); if (v > 0.78) shut[2] += (v - 0.78)/0.22*0.24*long;
          const flat = meet(l, sg, e, 0), r = R*(1 - 0.3*v + 0.16*v*v + 0.05*v*v*Math.sin(8*u + 2 + at)); wide = mix3(dir(a, r, 0), flat, 0.34*v*round); wide[2] = long*(v - 0.06*Math.sin(Math.PI*v)); }
        else { const foot = l.long*0.85*e*e, top = l.long*0.72, w = v, m = meet({mid:l.mid, half:l.half}, sg, e, top + 0.06*l.long*(1 - e)); shut = mix3(dir(a, R, foot), m, w); shut[2] -= 0.55*l.long*Math.sin(Math.PI*w)*(1 - e*e)*(1 - 0.35*w); if (v > 0.85) shut[2] += (v - 0.85)*0.5*l.long*(1 - e);
          wide = dir(a, R*(1 - 0.15*Math.sin(Math.PI*Math.min(1, v*0.62))*(1 - e**4) - 0.02*v*Math.sin(6*u)), foot + (l.long*(0.98 - 0.12*Math.cos(3*e)) - foot)*v); }
        row.push(mix3(shut, wide, open)); } }
    return G; });
}
function valveFrame(sh, shift){ const P = a => { const q = pointOf(a); return eLocal(q[0], q[1], q[2]*D2R); }, at = P(sh.at), t = P(sh.toward).sub(at).normalize(), a0 = V3(0, 0, 1).addScaledVector(t, -t.z); if (a0.length() < 0.15) a0.set(1, 0, 0).addScaledVector(t, -t.x); a0.normalize(); const b0 = V3().crossVectors(t, a0), c = Math.cos((sh.turn || 0)*D2R), s = Math.sin((sh.turn || 0)*D2R), a = a0.clone().multiplyScalar(c).addScaledVector(b0, s), b = b0.clone().multiplyScalar(c).addScaledVector(a0, -s); if (shift) at.add(shift); return q => at.clone().addScaledVector(a, q[0]).addScaledVector(b, q[1]).addScaledVector(t, q[2]); }
function valveGeo(sh, open, shift){
  const world = valveFrame(sh, shift), pos = [], idx = [], edges = [];
  valveState(sh, open).forEach(G => { const W = G.map(r => r.map(world)), nu = W.length, nv = W[0].length, base = pos.length/3; W.forEach(r => r.forEach(p => pos.push(p.x, p.y, p.z))); for (let i=0;i<nu-1;i++) for (let j=0;j<nv-1;j++){ const a = base + i*nv + j; idx.push(a, a + nv, a + nv + 1, a, a + nv + 1, a + 1); } edges.push(W); });
  return {pos, idx, edges};
}
// the ring of a valve: level round a way through, a crown of arches where a vessel begins
function ringGeo(sh, shift){ const world = valveFrame(sh, shift), P = [], w = sh.ring.width/2; leavesOf(sh).forEach(l => { for (let i=0;i<16;i++){ const u = i/8 - 1, a = l.mid + u*l.half; P.push(world([sh.radius*Math.cos(a), sh.radius*Math.sin(a), sh.kind === 'pockets' ? l.long*0.85*u*u : 0.05*sh.radius*Math.cos(2*a)])); } }); return tubesOf([[P, w, true]], 8); }
// round lines: [points, half their width (a number, or from one end to the other), closed]
function tubesOf(L, m){
  const pos = [], idx = []; L.forEach(([P, w, closed]) => { const n = P.length, row = pos.length/3, W = Array.isArray(w) ? w : [w, w]; let N = null; for (let i=0;i<n;i++){ const a = P[closed ? (i + n - 1) % n : Math.max(0, i-1)], b = P[closed ? (i + 1) % n : Math.min(n-1, i+1)], t = b.clone().sub(a).normalize(); if (!N) N = Math.abs(t.z) > 0.8 ? V3(1, 0, 0) : V3(0, 0, 1); N.addScaledVector(t, -N.dot(t)).normalize(); const B = t.clone().cross(N), r = W[0] + (W[1] - W[0])*i/(n - 1); for (let j=0;j<m;j++){ const e = j/m*TAU, x = Math.cos(e)*r, y = Math.sin(e)*r; pos.push(P[i].x + N.x*x + B.x*y, P[i].y + N.y*x + B.y*y, P[i].z + N.z*x + B.z*y); } }
    for (let i=0;i<n - (closed ? 0 : 1);i++) for (let j=0;j<m;j++){ const a = row + i*m + j, b = row + i*m + (j+1)%m, c = row + ((i+1) % n)*m + j, d = row + ((i+1) % n)*m + (j+1)%m; idx.push(a, b, c, b, d, c); } }); return {pos, idx};
}
// cords from the tips of the pillars to the free edge and the underside of every leaf, each parting in three near it
function cordsOf(sh, V, open){
  const C = sh.cords, tips = C.points.map(q => { const p = pointOf(q); return eLocal(p[0], p[1], p[2]*D2R); }), r = C.width/2, L = [], line = (P, w0, w1) => { const c = new T.QuadraticBezierCurve3(...P); L.push([[0, 1, 2, 3, 4, 5].map(i => c.getPoint(i/5)), [w0, w1]]); };
  V.edges.forEach((W, m) => { const nu = W.length - 1, nv = W[0].length - 1; for (let i=0;i<C.count;i++){ const f = (i + 0.5)/C.count, u = Math.round(f*nu), E = W[u][nv], rough = W[u][Math.round(nv*(0.6 + 0.2*hash1(i + 7*m)))], ends = [W[Math.max(0, u - 1)][nv], W[Math.min(nu, u + 1)][nv], rough];
      const near = tips.map((p, k) => [p.distanceTo(W[u][0]) + 0.02*k, p]).sort((x, y) => x[0] - y[0])[0][1], tip = near.clone().add(V3(hash1(i + m*31) - 0.5, 0, hash1(i*3 + m) - 0.5).multiplyScalar(6*r)), slack = open*0.1*near.distanceTo(E), fork = tip.clone().lerp(E, 0.5 + 0.25*hash1(i + 3)), bend = (p, q, s) => p.clone().lerp(q, 0.5).add(V3((hash1(i) - 0.5)*s, 0, (hash1(i + 9) - 0.5)*s));
      line([tip, bend(tip, fork, slack*2), fork], r*1.25, r); ends.forEach(e => line([fork, bend(fork, e, slack), e], r*0.8, r*0.55)); } });
  return tubesOf(L, 4);
}
function flatGeo(q){ const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(q.pos, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(new Float32Array(q.pos.length/3*2), 2)); g.setIndex(q.idx); g.computeVertexNormals(); return g; }
// a piece whose way is no straight one: its shape at five places of the way, and between two of them a mix; make(v, moved)
function steps01(make, sh, name, g){
  const K = 4, at = []; for (let k=0;k<=K;k++) at.push(make(k/K, false)); const A = at.map(q => q.attributes.position.array), B = at.map(q => q.attributes.normal.array), far = sh.moves ? make(0, true).attributes.position.array : null; let v = 0, m = 0, stale = true;
  const put = () => { stale = false; const i = Math.min(K - 1, Math.floor(v*K)), f = v*K - i; [['position', A], ['normal', B]].forEach(([n, S]) => { const q = g.attributes[n], a = q.array; for (let j=0;j<a.length;j++) a[j] = S[i][j] + (S[i+1][j] - S[i][j])*f; if (far && m && n === 'position') for (let j=0;j<a.length;j++) a[j] += (far[j] - A[0][j])*m; q.needsUpdate = true; }); g.boundingSphere = null; };
  const own = (by, get, set, last) => SWELLS.push({by, name, now:get, set(x){ x = clamp(x, 0, 1); if (Math.abs(x - get()) >= 2e-3 || x !== get() && (x === 0 || x === 1)){ set(x); stale = true; } if (last && stale) put(); }}); own(sh.by, () => v, x => { v = x; }, !far); if (far) own(sh.moves.by, () => m, x => { m = x; }, true); put();
}
// draws the shapes of this file. True when it was one of them
function buildBody(part, sh, X){
  const {id, N, parent, C} = X, own = (g, m) => { const o = new T.Mesh(g, m); o.userData.part = id; o.userData.outer = !!C; o.userData.wall = true; o.userData.open = sh.clip; if (C && CUT_BOX[sh.clip]) o.userData.box = sh.clip; o.frustumCulled = false; parent.add(o); pickables.push(o); N.meshes.push(o); if (C) outerParts.add(id); return o; };
  const dress = (name, o) => { const m = M(id, name, Object.assign(C ? {clip:true, grain:FLAT_GRAIN[roleOf(name)]} : {}, o)); if (C){ m.clippingPlanes = C.planes; m.clipIntersection = true; C.mats.push(m); } return m; };
  if (sh.type === 'body'){
    const B = bodyOf(sh.name), look = roleOf(sh.material) === 'muscle' && !sh.fibres ? {slant:[Math.round(TAU*B.F[''].size/(0.2*GRAIN_UNIT())), 1.4/GRAIN_UNIT()]} : {}; own(B.sides[0], dress(sh.material, Object.assign({side:T.FrontSide}, look))); B.coats.forEach(([g, name]) => own(g, dress(name, {side:T.DoubleSide})));
    if (sh.fibres){ const m = dress(sh.material, {side:T.FrontSide}), o = own(fibresOn(B, sh.fibres), m); m.uniforms.color.value.multiplyScalar(0.42); threaded(o, true); o.userData.noInk = o.userData.fine = true; goesWith(B, f => f.host ? [...f.limbs, ...f.host.limbs] : f.limbs, o.geometry, sh.name); }
    if (C){ const F0h = B.F[''].hollows.length > 0 /* (its coats keep to it; what has none is the same all through) */, cutFace = more => dress(sh.material, Object.assign({side:T.BackSide}, more, walls, sh.fibres ? {grain:FIBRE_GRAIN[sh.fibres]} : sh.pattern ? {grain:INLAY_GRAIN[sh.pattern] || (sh.lining || sh.skin ? 'dots' : undefined)} : {})), walls = B.F[''].hollows.length ? {walls:wallMap(B), coats:[sh.lining, sh.skin], ridge:sh.opaque || B.wave ? (B.F[''].hollows.find(h => h.ridges.length) || {ridges:[]}).ridges[0] : null} : {}, m = own(B.all, cutFace({})); m.material.userData.bumpy = true; vaneSets.push({build(cf){ m.visible = cf > 0; }}); if (sh.opaque || B.wave) buildFace(B, sh.clip, own, B.wave && F0h ? Object.assign(cutFace({still:true}), {userData:Object.assign({}, m.material.userData)}) : m.material); }      // (shut, it has no cut face: seen through, its far side would show)
    return true;
  }
  if (sh.type === 'inlay'){ buildInlay(sh, X); return true; }
  if (sh.type === 'hollow'){ const B = bodyOf(sh.of), k = (B.sh.hollows || []).findIndex(h => h.name === sh.name), h = B.sh.hollows[k], R = h.ridges || [], F0 = B.F[''], cord = R.length ? R[0].material : null; own(B.sides[k + 1], dress(sh.material, Object.assign({side:T.FrontSide}, B.tinted[k + 1] && cord ? {tint:cord} : {})));
    R.filter(r => r.fine).forEach(r => { const o = own(flatGeo(tubesOf(F0.strands(F0.hollows[k], r).map(([P, w]) => [new T.CatmullRomCurve3(P).getPoints(9), [w, 0.6*w]]), 5)), dress(r.material)); o.userData.noInk = o.userData.fine = true; goesWith(B, F => [...F.hollows[k].limbs, ...F.hollows[k].beside, ...F.hollows[k].pillars], o.geometry, sh.name); });
    return true; }
  if (sh.type === 'valve'){
    const to = sh.moves ? (([a, b]) => b.sub(a))([sh.at, sh.moves.to].map(q => { const p = pointOf(q); return eLocal(p[0], p[1], p[2]*D2R); })) : null, make = (v, on) => flatGeo(valveGeo(sh, v, on ? to : null)), g = make(0, false); own(g, dress(sh.material, {open:true})); steps01(make, sh, sh.name, g);
    if (sh.ring){ const r = flatGeo(ringGeo(sh)); own(r, dress(sh.ring.material)); if (to) morphs(r, {pos:r.attributes.position.array.slice()}, [sh.moves.by], () => ({[sh.moves.by]:{pos:flatGeo(ringGeo(sh, to)).attributes.position.array}}), sh.name + '-ring'); }
    if (sh.cords){ const mk = (v, on) => flatGeo(cordsOf(sh, valveGeo(sh, v, on ? to : null), v)), c = mk(0, false), o = own(c, dress(sh.cords.material || 'tendon')); o.userData.noInk = o.userData.fine = true; steps01(mk, sh, sh.name + '-cords', c); }
    return true;
  }
  return false;
}
// where a place of a body at rest is now (for the end of a line that goes along with it); of: the body, or what lies in it
const BORNE = {};
function borneBy(name, p){
  const B = bodyOf(HOLLOW_OF[name] || name), k = name + p.toArray().map(x => x.toFixed(3)), S = f => f.host ? [...f.limbs, ...f.host.limbs] : f.limbs, to = BORNE[k] || (BORNE[k] = carriedBy(S(B.F['']), Object.fromEntries(B.by.map(q => [q, S(B.F[q])])), new Float32Array(p.toArray()))), out = p.clone();
  B.by.forEach(q => { const v = clamp(qInput(q), 0, 1); out.x += (to[q][0] - p.x)*v; out.y += (to[q][1] - p.y)*v; out.z += (to[q][2] - p.z)*v; }); return B.wave ? B.wave.place(p, out) : out;
}
// a piece on a body goes along with the limbs it is near
function goesWith(B, limbs, g, name){ if (!B.by.length && !B.wave) return; const P = g.attributes.position.array.slice(), keys = B.by.filter(q => limbs(B.F[q]).some(l => l.moves)); if (keys.length || B.wave) morphs(g, {pos:P}, keys, () => { const to = carriedBy(limbs(B.F['']), Object.fromEntries(keys.map(q => [q, limbs(B.F[q])])), P); return Object.fromEntries(keys.map(q => [q, {pos:to[q]}])); }, name, null, B.wave); }
// what runs over a body, or over the wall of one of its hollows, lies on it and goes along with it
function carriedOn(name, g){
  const hole = HOLLOW_OF[name], B = bodyOf(hole || name), k = hole ? B.sh.hollows.findIndex(h => h.name === name) : -1, F0 = B.F[''], skin = hole ? (x, y, z) => -F0.hollow(F0.hollows[k], x, y, z) : (x, y, z) => F0.skin(x, y, z), q = g.attributes.position, a = q.array, e = 0.02*F0.size, cell = 0.08*F0.size, least = (B.sh._fine ? 0.006 : hole ? 0.01 : 0.045)*F0.size, known = new Map();
  for (let i=0;i<a.length;i+=3){ const X = a[i], Y = a[i+1], Z = a[i+2], id = Math.round(X/cell) + 512*(Math.round(Y/cell) + 512*Math.round(Z/cell)); let s = known.get(id); if (!s){ const v = skin(X, Y, Z), x = skin(X + e, Y, Z) - v, y = skin(X, Y + e, Z) - v, z = skin(X, Y, Z + e) - v, l = Math.sqrt(x*x + y*y + z*z) || 1; known.set(id, s = [v, x/l, y/l, z/l, X, Y, Z]); }
    const v = s[0] + (X - s[4])*s[1] + (Y - s[5])*s[2] + (Z - s[6])*s[3]; if (v < least){ a[i] += s[1]*(least - v); a[i+1] += s[2]*(least - v); a[i+2] += s[3]*(least - v); } } q.needsUpdate = true;      // (none of it sinks into the wall: it would show in the cut)
  goesWith(B, F => hole ? [...F.hollows[k].limbs, ...F.hollows[k].beside] : F.host ? [...F.limbs, ...F.host.limbs] : F.limbs, g, name);
}
/* ================= the outside of a limb round a joint =================
   A tube with `flesh` is the skin of an arm, a leg or a finger, with fat under it and room inside for what the file places there.
   Its form is a field again: the limb on either side of the hinge, each turned as its bone is, and everything that lies in it with
   a coat round it, so that no bone or muscle ever comes through. For a few places of the joint's way the field is asked along rays
   from the middle line; between two of them the skin is a mix. The rays of one ring lie in one plane, and on the inside of the bend
   those planes meet in one line before the crease, so that no ring ever crosses another.
   Where the limb leaves the trunk (`trunk`) no rings fit, and the same field has a net of its own (Rooted, below). */
const TIED = {};      // of each limb tied to moving parts: its middle line, and where each place of it is at (va, vb)
const RINGS = 78, ROUND = 48, WAYS = 9;
// a limb from its places [{c, r, d, o}], as a field to ask
function placed(C){
  const l = Object.create(LimbField.prototype), S = [], G = []; l.C = C;
  for (let i=0;i<C.length-1;i++){ const p = C[i], q = C[i+1], v = q.c.clone().sub(p.c); S.push(p.c.x, p.c.y, p.c.z, v.x, v.y, v.z, 1/(v.lengthSq() || 1e-12), p.r, q.r - p.r, p.d, q.d - p.d, p.o.x, p.o.y, p.o.z, 0, 0); }
  for (let i=0;i<S.length;i+=128){ const j = Math.min(S.length, i + 128)/16, c = C[i/16].c.clone().add(C[j].c).multiplyScalar(0.5); let far = 0; for (let k=i/16;k<=j;k++) far = Math.max(far, c.distanceTo(C[k].c) + Math.max(C[k].r, C[k].d)); G.push(c.x, c.y, c.z, far); }
  const m = new T.Box3().setFromPoints(C.map(q => q.c)).getCenter(V3()); l.mx = m.x; l.my = m.y; l.mz = m.z; l.far = Math.max(...C.map(q => q.c.distanceTo(m) + Math.max(q.r, q.d)));
  l.S = new Float64Array(S); l.G = new Float64Array(G); l.oval = C.some(q => Math.abs(q.r - q.d) > 1e-6); return l;
}
const moved = (q, M) => { const k = M.getMaxScaleOnAxis(); return {c:q.c.clone().applyMatrix4(M), r:q.r*k, d:q.d*k, o:q.o.clone().transformDirection(M)}; };
// what a moving part follows, at a moment of the clock
function followed(mv, t){ const K = QDEF[mv.by]; return K && K.type === 'table' && K.of === 'play' ? interp(K.points, t) : t; }
class Flesh {
  constructor(sh){
    this.sh = sh; const M0 = MOVERS[sh.tied.to], E = M0.mv.each || [M0.mv], e = E.find(q => q.turn), line = e.line; this.M0 = M0; this.e = e; this.O = V3(...line[0]); this.X = V3(...line[1]).normalize();
    const R = sh.radii.map((r, i) => [r, (sh.deeps || sh.radii)[i]]), top = Math.max(...R.flat()), full = new LimbField({path:sh.path, radius:R, _level:sh._level}, top/6), C = full.C.map(q => ({c:q.c, r:q.r, d:q.d, o:q.o, t:q.t})), n = C.length - 1; this.top = top;
    const off = q => { const v = q.c.clone().sub(this.O); return v.addScaledVector(this.X, -v.dot(this.X)); }; let k = 0; C.forEach((q, i) => { if (off(q).length() < off(C[k]).length()) k = i; }); k = clamp(k, 2, n - 2); this.C = C; this.k = k; this.wide = C[k].r;
    const L = [0]; for (let i=1;i<=n;i++) L.push(L[i-1] + C[i].c.distanceTo(C[i-1].c)); const at = s => { let i = 0; while (i < n - 1 && L[i+1] < s) i++; const f = clamp((s - L[i])/((L[i+1] - L[i]) || 1), 0, 1), a = C[i], b = C[i+1]; return {c:a.c.clone().lerp(b.c, f), t:a.t.clone().lerp(b.t, f).normalize()}; };
    // the rings: closer together near the joint
    const near = s => 1 + 1.6*Math.exp(-(((s - L[k])/(1.3*this.wide))**2)), W = [0], fine = 400; for (let i=1;i<=fine;i++) W.push(W[i-1] + near((i - 0.5)/fine*L[n]));
    this.rings = Array.from({length:RINGS}, (_, j) => { const w = j/(RINGS - 1)*W[fine]; let i = 0; while (i < fine - 1 && W[i+1] < w) i++; const s = (i + (w - W[i])/(W[i+1] - W[i]))/fine*L[n], q = at(s), d = s - L[k], pull = 1 - smooth(clamp(Math.abs(d)/(1.2*this.wide), 0, 1));
      const o = off({c:q.c}); q.c.addScaledVector(o.addScaledVector(q.t, -o.dot(q.t)), -pull); q.t.addScaledVector(this.X, -q.t.dot(this.X)).normalize(); return {c:q.c, t:q.t, lower:d > 0, w:smooth(clamp(d/(1.6*this.wide) + 0.5, 0, 1))}; });
  }
  // its points: how many, the triangles between them, the share of the turn each goes with, and the loops at its flat ends
  net(){
    const I = []; for (let m=0;m<RINGS-1;m++) for (let j=0;j<ROUND;j++){ const a = m*ROUND + j, b = m*ROUND + (j + 1) % ROUND, c = a + ROUND, d = b + ROUND; I.push(a, b, c, b, d, c); }
    this.n = RINGS*ROUND; this.I = I; this.share = Float64Array.from({length:this.n}, (_, i) => this.rings[Math.floor(i/ROUND)].w);
    this.ends = [0, RINGS - 1].map(m => ({loop:Array.from({length:ROUND}, (_, j) => m*ROUND + j), t:this.rings[m].t, out:m ? 1 : -1, goes:this.rings[m].lower}));
  }
  // its way: from where the joint is written to where it has gone furthest
  begin(){
    if (this.keys) return; const {e, M0} = this, turned = t => e.turn*partWay(e, followed(M0.mv, t)), T0 = Array.from({length:401}, (_, i) => turned(i/400)); let a = 0, b = 0; T0.forEach((v, i) => { if (v > T0[b] + 1e-6) b = i; }); T0.forEach((v, i) => { if (v < T0[a] - 1e-6 || Math.abs(v - T0[a]) < 1e-6 && Math.abs(i - b) < Math.abs(a - b)) a = i; });
    this.lo = T0[a]; this.hi = T0[b]; this.keys = new Array(WAYS).fill(null); this.when = v => { let best = 0, m = 1e9; for (let i=Math.min(a, b);i<=Math.max(a, b);i++){ const d = Math.abs(T0[i] - v); if (d < m){ m = d; best = i; } } return best/400; };
    for (let i=0;i<WAYS;i++) LATER.push(() => this.key(i)); if (LATER.length === WAYS) setTimeout(idly, 60);
  }
  // all that lies in the limb, each as places that go along with something
  inside(){
    if (this.within) return this.within; const out = this.within = [];
    DATA.parts.forEach(p => (p.shapes || []).forEach(sh => {
      if (sh.type === 'body') sh.limbs.forEach(l => { const f = new LimbField(l, this.top/3); out.push({C:f.C.map(q => ({c:q.c, r:q.r, d:q.d || q.r, o:q.o})), of:p.id}); });
      if (sh.type !== 'tube' || sh.flesh || !Array.isArray(sh.path)) return; const n = sh.path.length - 1, A = sh.radii || sh.path.map(() => sh.radius), D = sh.deeps || A, K = 60, F = limbFrames(pathCurve(sh), n, K, sh.roll, sh._level), step = n > 1 ? 3 : 10, I = []; for (let i=0;i<=K;i+=step) I.push(i);
      const L = I.map(i => ({c:F[i].c, r:limbAt(A, F[i].u), d:limbAt(D, F[i].u), o:F[i].o}));
      [[0, 0, -1], [1, K, 1]].forEach(([e, i, way]) => { const q = L[e ? L.length - 1 : 0], far = 0.8*q.d - q.r; if (far <= 0 || (sh.ends || [])[e] === 'cut') return; const more = {c:q.c.clone().addScaledVector(F[i].t, way*far), r:q.r, d:q.r, o:q.o}; if (e){ L.push(more); I.push(K); } else { L.unshift(more); I.unshift(0); } });      // (the round end of a flat limb reaches out as far as it is deep)
      out.push({C:L, I, of:p.id, tie:sh.tied ? TIED[sh.name] : null}); }));
    return out;
  }
  // the field when the joint has turned so far
  field(turn){
    const t = this.when(turn), pose = id => MOVERS[id] ? moverPose(MOVERS[id].mv, followed(MOVERS[id].mv, t)) : null, value = id => id ? followed(MOVERS[id].mv, t) : 0, J = pose(this.sh.tied.to), {C, k, sh} = this, coat = sh.flesh.skin + sh.flesh.fat;
    const U = sh.trunk ? null : placed(C.slice(0, k + 1)), V = placed((sh.trunk ? C : C.slice(k)).map(q => moved(q, J))), L = this.inside().map(q => { const M = q.tie ? q.tie.pose(value(q.tie.from), value(q.tie.to)) : null, P = M ? null : pose(q.of); return placed(q.C.map((c, i) => M ? moved(c, M[q.I[i]]) : P ? moved(c, P) : c)); });
    if (sh.trunk) return this.rooted(V, L, J, coat);
    const up = C[k-2].c.clone().sub(C[k].c).normalize(), down = C[k+2].c.clone().sub(C[k].c).normalize().transformDirection(J), bent = Math.PI - up.angleTo(down), kj = 0.4*this.wide*smooth(clamp(bent/1.4, 0, 1)), ki = 0.45*this.wide;
    // beyond its flat ends there is nothing of it: how far a place lies outside the end on its own side of the joint
    const O = this.O, half = up.clone().sub(down), [e0, e1] = [0, RINGS - 1].map(i => { const r = this.rings[i], c = r.c.clone(), n = r.t.clone().multiplyScalar(i ? 1 : -1); if (i){ c.applyMatrix4(J); n.transformDirection(J); } return {n, w:c.dot(n) + 0.05*this.top}; });
    const f = (x, y, z) => { const p0 = x*e0.n.x + y*e0.n.y + z*e0.n.z - e0.w, p1 = x*e1.n.x + y*e1.n.y + z*e1.n.z - e1.w, a = Math.max(U.at(x, y, z), p0), b = Math.max(V.at(x, y, z), p1), d = smin2(a, b, kj); let m = 1e9; for (const l of L){ const e = l.below(x, y, z) - coat; if (e > d + ki || e > m) continue; m = Math.min(m, l.at(x, y, z) - coat); } return smin2(d, Math.max(m, (x - O.x)*half.x + (y - O.y)*half.y + (z - O.z)*half.z > 0 ? p0 : p1), ki); };
    return {f, up, down, J, bent};
  }
  key(i){
    if (this.keys[i]) return this.keys[i];
    const turn = this.lo + (this.hi - this.lo)*i/(WAYS - 1), {f, up, down, J, bent} = this.field(turn), {O, X, top} = this, P = new Float32Array(3*RINGS*ROUND), far = 3*top, rays = [];
    // the line that halves the bend, on its inner side, and how far out along it the two sides still touch
    const b = up.clone().add(down); if (bent < 0.03) b.copy(X).cross(down); b.addScaledVector(X, -b.dot(X)).normalize(); const q = V3().crossVectors(X, b), ways = this.rings.map(r => { const w = V3().crossVectors(X, r.t); return r.lower ? w.transformDirection(J) : w; });
    for (let g=0;g<70;g++){ const A = ways.map(w => w.clone()); for (let m=1;m<RINGS-1;m++) ways[m].addScaledVector(A[m-1], 0.5).addScaledVector(A[m+1], 0.5).normalize(); }      // (the planes of the rings go over softly from one side of the joint to the other)
    const lies = m => { const r = this.rings[m], c = r.c.clone(), w = ways[m].clone(), sg = w.dot(b) < 0 ? -1 : 1; if (r.lower) c.applyMatrix4(J); return {c, w:w.multiplyScalar(sg), sg}; };
    let long = 6*top; [0, RINGS - 1].forEach(m => { const {c, w} = lies(m), h = c.sub(O), a = w.dot(q), t = Math.abs(a) > 1e-6 ? -h.dot(q)/a : -1, u = t > 0 ? h.addScaledVector(w, t).dot(b) : 0; if (u > 0) long = Math.min(long, 0.96*u); });      // (the flat ends keep their plane)
    let D = long; for (let s=0;s<=60;s++){ D = long*(1 - s/60); if (f(O.x + b.x*D, O.y + b.y*D, O.z + b.z*D) < 0) break; } D = Math.min(long, D + long/60 + 0.02*top); const F = O.clone().addScaledVector(b, D), dir = V3(), p = V3();
    this.rings.forEach((r, m) => {
      const {c, w, sg} = lies(m), h = c.clone().sub(O), across = w.dot(q), to = Math.abs(across) > 1e-6 ? -h.dot(q)/across : 1e9; let stop = to > 1e-6 ? to : 1e9;
      if (h.length() < 0.02*top || to > -0.3*this.wide && h.clone().addScaledVector(w, to).dot(b) < D){ w.copy(F).sub(c); w.addScaledVector(X, -w.dot(X)); stop = w.length(); w.normalize(); } w.multiplyScalar(sg);
      for (let j=0;j<ROUND;j++){ const th = j/ROUND*TAU, x = Math.cos(th); dir.copy(w).multiplyScalar(x).addScaledVector(X, Math.sin(th)); const at = t => f(c.x + dir.x*t, c.y + dir.y*t, c.z + dir.z*t);
        let t = Math.min(far, sg*x > 1e-3 ? 0.998*stop/(sg*x) : 1e9), out = t, v = at(t); for (let g=0;g<40 && v > 2e-3*top;g++){ out = t; t -= Math.max(0.85*v, 4e-3*top); if (t <= 0){ t = 0.02*top; break; } v = at(t); }
        if (v < 0 && out > t){ let lo = t, hi = out; for (let g=0;g<7;g++){ const m = (lo + hi)/2; if (at(m) < 0) lo = m; else hi = m; } t = (lo + hi)/2; }
        rays[m*ROUND + j] = {c, d:dir.clone(), t, out:sg*x < 0.2}; } });
    // on the outer side skin is drawn over a step like a cloth: it falls off no steeper than half a right angle
    const drape = (i, k) => { const A = rays[i], B = rays[k]; if (!A.out) return; p.copy(B.c).addScaledVector(B.d, B.t).sub(A.c).addScaledVector(A.d, -B.t); A.t = Math.max(A.t, B.t - p.length()); };
    for (let i=ROUND;i<rays.length;i++) drape(i, i - ROUND); for (let i=rays.length-ROUND-1;i>=0;i--) drape(i, i + ROUND);
    rays.forEach((q, i) => { p.copy(q.c).addScaledVector(q.d, q.t); P.set([p.x, p.y, p.z], 3*i); });
    const Q = this.evened(P, f, this.sh.flesh.skin + this.sh.flesh.fat);      // (kept as each ring lies when the joint is straight again: between two places a point then goes round the hinge, not straight across)
    this.rings.forEach((r, m) => { const a = -r.w*turn*D2R, cs = Math.cos(a), sn = Math.sin(a); for (let j=0;j<ROUND;j++){ const o = 3*(m*ROUND + j); p.set(Q[o], Q[o+1], Q[o+2]).sub(O); const l = p.dot(X), y = V3().crossVectors(X, p); p.multiplyScalar(cs).addScaledVector(y, sn).addScaledVector(X, l*(1 - cs)); Q[o] = p.x; Q[o+1] = p.y; Q[o+2] = p.z; } });
    return this.keys[i] = Q;
  }
  // steps between neighbours, where the skin springs from one thing to the next, are drawn out a little
  evened(P, f, coat){ const Q = P.slice(); for (let g=0;g<6;g++){ const A = Q.slice(); for (let m=1;m<RINGS-1;m++) for (let j=0;j<ROUND;j++) for (let c=0;c<3;c++){ const at = (a, b) => A[3*(a*ROUND + (b + ROUND) % ROUND) + c]; Q[3*(m*ROUND + j) + c] = 0.4*at(m, j) + 0.15*(at(m-1, j) + at(m+1, j) + at(m, j-1) + at(m, j+1)); } } for (let i=0;i<Q.length;i+=3){ const v = f(Q[i], Q[i+1], Q[i+2]), most = -0.25*coat; if (v < most) for (let c=0;c<3;c++) Q[i+c] += (P[i+c] - Q[i+c])*(1 - most/v); }      // (but not into what lies under it)
    return Q; }
  // the skin when the joint has turned so far, and the ways out of it
  at(turn, P){
    this.begin();
    const u = clamp((turn - this.lo)/((this.hi - this.lo) || 1), 0, 1)*(WAYS - 1), i = Math.min(WAYS - 2, Math.floor(u)), g = u - i, A = this.key(i), B = g > 1e-4 ? this.key(i + 1) : A, {X, O} = this;
    for (let i=0;i<this.n;i++){ const a = this.share[i]*turn*D2R, cs = Math.cos(a), sn = Math.sin(a), k = 1 - cs, o = 3*i, x = A[o] + (B[o] - A[o])*g, y = A[o+1] + (B[o+1] - A[o+1])*g, z = A[o+2] + (B[o+2] - A[o+2])*g, l = (x*X.x + y*X.y + z*X.z)*k;
      P[o] = O.x + x*cs + (X.y*z - X.z*y)*sn + X.x*l; P[o+1] = O.y + y*cs + (X.z*x - X.x*z)*sn + X.y*l; P[o+2] = O.z + z*cs + (X.x*y - X.y*x)*sn + X.z*l; }
  }
}
/* A limb that leaves the trunk, a hip or a shoulder. The field is the same, with a block of the body beside the limb in place of its
   upper half (joint.py, TRUNKS): the block stands still and the limb turns out of it. Its skin is a net of small triangles, taken once
   in one place of the joint's way (first), cut straight where the block and the limb end, and led from there step by step to the other places of the way:
   every point turns by its share, comes back onto the skin and evens out with its neighbours, so that the fold opens and closes.
   Where the limb lies against the trunk there is skin on either: a point that would lie within keeps to its own side. */
class Rooted extends Flesh {
  constructor(sh){
    super(sh); const t = sh.trunk, C = this.C, z = C[C.length - 1]; this.wide = C[0].r; this.tip = {c:z.c.clone(), t:z.t.clone()}; C.push(Object.assign({}, z, {c:z.c.clone().addScaledVector(z.t, 0.6*z.r)}));
    const F = L => L.map(q => new LimbField(Object.assign({_level:true}, q), this.top/4)); this.block = F(t.limbs); this.points = F(t.points); this.flat = t.planes;
  }
  body(x, y, z){ const k = this.sh.trunk.blend; let d = unionAt(this.block, x, y, z, k); for (const q of this.points) if (q.below(x, y, z) < d + 0.5*k) d = smin2(d, q.at(x, y, z), 0.5*k); return d; }
  // the limb goes no further than the middle of the body, where the other one begins
  limb(V, x, y, z){ const q = this.flat[0]; return Math.max(V.at(x, y, z), x*q[0] + y*q[1] + z*q[2] - q[3] + 0.07*this.wide); }
  rooted(V, L, J, coat){
    const kj = this.sh.trunk.fold, ki = 0.45*this.wide, gap = 0.1*this.wide, f = (x, y, z, limb, own) => { const u = this.body(x, y, z), v = this.limb(V, x, y, z), d = smin2(u, v, kj); let m = 1e9; for (const l of L){ const e = l.below(x, y, z) - coat; if (e > d + ki || e > m) continue; m = Math.min(m, l.at(x, y, z) - coat); }
      const all = smin2(d, m, ki), sunk = smooth(clamp(-d/(0.2*this.wide), 0, 1)), k = limb === undefined ? 0 : Math.max(sunk, own*clamp((m - d)/ki, 0, 1)); this.sunk = sunk > 0.1; return k ? all + k*((limb ? Math.max(v, (v - u + gap)/2) : Math.max(u, (u - v + gap)/2)) - all) : all; };
    const n = this.tip.t.clone().transformDirection(J); return {f, V, flat:[...this.flat, [n.x, n.y, n.z, n.dot(this.tip.c.clone().applyMatrix4(J))]]};
  }
  // the place of the way at which the net is taken: so far from where the limb hangs
  first(){ const k = Math.round(this.sh.trunk.first*(WAYS - 1)); return Math.abs(this.lo) <= Math.abs(this.hi) ? k : WAYS - 1 - k; }
  net(){
    const g = this.flat.length, mid = this.first(), {f, V, flat} = this.field(this.lo + (this.hi - this.lo)*mid/(WAYS - 1)), lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9], XYZ = ['x', 'y', 'z'];
    const take = l => l.C.forEach(q => { const r = Math.max(q.r, q.d); XYZ.forEach((c, k) => { lo[k] = Math.min(lo[k], q.c[c] - r); hi[k] = Math.max(hi[k], q.c[c] + r); }); }); [...this.block, ...this.points].forEach(take);
    this.flat.forEach(q => { const k = [0, 1, 2].find(k => Math.abs(q[k]) > 0.99); if (k === undefined) return; if (q[k] > 0) hi[k] = Math.min(hi[k], q[3]); else lo[k] = Math.max(lo[k], -q[3]); }); take(V); const cell = Math.max(...hi.map((h, k) => h - lo[k]))/46; lo.forEach((_, k) => { lo[k] -= 2.6*cell; hi[k] += 2.6*cell; });
    const got = netOf(f, lo, hi, cell); let P = Array.from(got.pos), I = got.idx, on = new Array(P.length/3).fill(0); this.cell = cell;
    // cut straight at every flat side: the block at its own, the limb at its end. A point close to one is laid on it first, so that no sliver is left
    flat.forEach((q, b) => { const far = i => P[3*i]*q[0] + P[3*i+1]*q[1] + P[3*i+2]*q[2] - q[3], D = on.map((_, i) => { let d = far(i); if ((b === g) === (this.body(P[3*i], P[3*i+1], P[3*i+2]) < this.limb(V, P[3*i], P[3*i+1], P[3*i+2]))) d = Math.min(d, -cell); if (Math.abs(d) > 0.25*cell) return d; for (let k=0;k<3;k++) P[3*i+k] -= d*q[k]; on[i] |= 1 << b; return 0; }), made = new Map(), keep = [];
      const at = (i, j) => { const key = i < j ? i + ',' + j : j + ',' + i; if (made.has(key)) return made.get(key); const t = D[i]/(D[i] - D[j]), n = on.length; for (let k=0;k<3;k++) P.push(P[3*i+k] + (P[3*j+k] - P[3*i+k])*t); on.push(on[i] & on[j] | 1 << b); made.set(key, n); return n; };
      for (let i=0;i<I.length;i+=3){ const T3 = [I[i], I[i+1], I[i+2]]; if (T3.every(v => D[v] >= 0)) continue; const Q = []; T3.forEach((v, k) => { const w = T3[(k + 1) % 3]; if (D[v] <= 0) Q.push(v); if (D[v]*D[w] < 0) Q.push(at(v, w)); }); for (let k=1;k<Q.length-1;k++) keep.push(Q[0], Q[k], Q[k+1]); } I = keep; });
    const to = new Int32Array(on.length).fill(-1), R = [], B = []; this.I = I.map(k => { if (to[k] < 0){ to[k] = B.length; B.push(on[k]); R.push(P[3*k], P[3*k+1], P[3*k+2]); } return to[k]; }); const n = this.n = B.length; this.on = B;
    // the edge of each flat side, run through in order; only what lies on an edge may be tagged as lying there
    const seen = new Map(); for (let i=0;i<this.I.length;i+=3) for (let k=0;k<3;k++){ const a = this.I[i+k], b = this.I[i+(k+1)%3], key = Math.min(a, b)*n + Math.max(a, b); if (seen.has(key)) seen.set(key, null); else seen.set(key, [a, b]); }
    const rim = [...seen.values()].filter(Boolean), edge = new Set(rim.flat()); for (let i=0;i<n;i++) if (!edge.has(i)) B[i] = 0;
    this.ends = flat.map((q, b) => { const next = new Map(rim.filter(([a, c]) => B[a] >> b & 1 && B[c] >> b & 1)), ins = new Set(next.values()); let best = []; const left = new Set(next.keys()); while (left.size){ const [any] = left, s = [...left].find(v => !ins.has(v)) ?? any, L = [s]; left.delete(s); let v = next.get(s); while (v !== undefined && v !== s && L.length <= n){ L.push(v); left.delete(v); v = next.get(v); } if (L.length > best.length) best = L; } return {loop:best, t:b < g ? V3(q[0], q[1], q[2]) : this.tip.t, out:1, goes:b === g}; });
    // who is whose neighbour: a point of an edge has those along it only
    const N = Array.from({length:n}, () => new Set()); for (let i=0;i<this.I.length;i+=3) for (let k=0;k<3;k++){ const a = this.I[i+k], b = this.I[i+(k+1)%3]; if ((B[a] & B[b]) === B[a]) N[a].add(b); if ((B[a] & B[b]) === B[b]) N[b].add(a); } this.near = N.map((s, i) => B[i] && (B[i] & (B[i] - 1)) ? [] : [...s]);
    // its share of the turn: a half where limb and block meet, and all or none of it well away from there, measured along the skin
    const side = Float64Array.from({length:n}, (_, i) => this.body(R[3*i], R[3*i+1], R[3*i+2]) - this.limb(V, R[3*i], R[3*i+1], R[3*i+2])), way = side.map((v, i) => { let d = 1e9; for (const j of this.near[i]) if (v*side[j] <= 0) d = Math.min(d, 0.5*cell); return d; });
    for (let more=true;more;){ more = false; for (let i=0;i<n;i++) for (const j of this.near[i]){ const d = way[j] + Math.hypot(R[3*i] - R[3*j], R[3*i+1] - R[3*j+1], R[3*i+2] - R[3*j+2]); if (d < way[i] - 1e-6){ way[i] = d; more = true; } } }
    let W = side.map((v, i) => 0.5 + 0.5*Math.sign(v)*smooth(clamp(way[i]/(0.8*this.wide), 0, 1))); const fixed = i => B[i] ? (B[i] >> g & 1 ? 1 : 0) : -1;
    for (let t=0;t<14;t++) W = W.map((w, i) => { const e = fixed(i); if (e >= 0) return e; let s = 0; for (const j of this.near[i]) s += W[j]; return this.near[i].length ? 0.5*w + 0.5*s/this.near[i].length : w; }); this.share = W;
    this.own = W.map(w => smooth(clamp(2.4*Math.abs(w - 0.5) - 0.2, 0, 1)));      // well away from the fold it has to do with its own side alone
    this.keys[mid] = this.settled(Float64Array.from(R), mid);
  }
  // points near the skin, brought onto it with the joint at place i of its way, and evened; kept as each lies with its turn taken back
  settled(P, i){
    const turn = this.lo + (this.hi - this.lo)*i/(WAYS - 1), {f, flat} = this.field(turn), {near, on, n, cell} = this, coat = this.sh.flesh.skin + this.sh.flesh.fat, d = V3(), e = V3(), out = k => f(P[3*k], P[3*k+1], P[3*k+2], this.share[k] > 0.5, this.own[k]);
    const held = k => { for (let b=0;b<flat.length;b++) if (on[k] >> b & 1){ const q = flat[b], a = P[3*k]*q[0] + P[3*k+1]*q[1] + P[3*k+2]*q[2] - q[3]; for (let c=0;c<3;c++) P[3*k+c] -= a*q[c]; } };
    const even = (h, free) => { const A = P.slice(); for (let k=0;k<n;k++){ const L = near[k]; if (!L.length) continue; for (let c=0;c<3;c++){ let s = 0; for (const j of L) s += A[3*j+c]; P[3*k+c] += h*(s/L.length - A[3*k+c]); } held(k); } if (free) for (let k=0;k<n;k++){ const v = out(k), most = -0.25*coat; if (v < most) for (let c=0;c<3;c++) P[3*k+c] += (A[3*k+c] - P[3*k+c])*(1 - most/v); } };
    const back = () => { const N = slopes(P, this.I); for (let k=0;k<n;k++){ let v = out(k); if (this.sunk && Math.abs(v) > 0.1*cell){ const h = 0.05*cell, o = 3*k; for (let c=0;c<3;c++){ P[o+c] += h; d.setComponent(c, (out(k) - v)/h); P[o+c] -= h; } if (d.lengthSq() > 0.04) d.normalize(); else d.set(N[o], N[o+1], N[o+2]); } else d.set(N[3*k], N[3*k+1], N[3*k+2]); v = clamp(v, -1.5*cell, 1.5*cell); for (let b=0;b<flat.length;b++) if (on[k] >> b & 1){ e.set(flat[b][0], flat[b][1], flat[b][2]); d.addScaledVector(e, -d.dot(e)); } const l = d.length(); if (l < 0.2) continue; P[3*k] -= v*d.x/l; P[3*k+1] -= v*d.y/l; P[3*k+2] -= v*d.z/l; held(k); } };
    for (let k=0;k<n;k++) held(k); back(); for (let g=0;g<7;g++){ even(0.6); back(); } back(); for (let g=0;g<5;g++) even(0.6, true);
    const Q = new Float32Array(3*n), p = V3(), X = this.X; for (let k=0;k<n;k++){ p.set(P[3*k], P[3*k+1], P[3*k+2]).sub(this.O).applyAxisAngle(X, -this.share[k]*turn*D2R); Q[3*k] = p.x; Q[3*k+1] = p.y; Q[3*k+2] = p.z; } return Q;
  }
  // the ways out, evened: the coats under the skin lie one in the other in the fold too
  ways(W){ for (let t=0;t<4;t++){ const A = W.slice(); for (let k=0;k<this.n;k++){ const L = this.near[k]; let x = A[3*k], y = A[3*k+1], z = A[3*k+2]; for (const j of L){ x += A[3*j]; y += A[3*j+1]; z += A[3*j+2]; } const l = Math.hypot(x, y, z) || 1; W[3*k] = x/l; W[3*k+1] = y/l; W[3*k+2] = z/l; } } return W; }
  key(i){
    if (this.keys[i]) return this.keys[i]; if (!this.n) this.net(); const mid = this.first(); if (i === mid) return this.keys[i]; const A = this.key(i < mid ? i + 1 : i - 1), turn = this.lo + (this.hi - this.lo)*i/(WAYS - 1), P = new Float64Array(3*this.n), p = V3();
    for (let k=0;k<this.n;k++){ p.set(A[3*k], A[3*k+1], A[3*k+2]).applyAxisAngle(this.X, this.share[k]*turn*D2R).add(this.O); P[3*k] = p.x; P[3*k+1] = p.y; P[3*k+2] = p.z; } return this.keys[i] = this.settled(P, i);
  }
}
const FLESH = {};
// the skin seen from outside, the inner wall, the flat ends, and on the cut the skin and the fat under it as two bands
function buildFlesh(part, sh, X){
  const {id, N, parent, C} = X, dress = (name, o) => { const m = M(id, name, Object.assign(C ? {clip:true} : {}, o)); if (C){ m.clippingPlanes = C.planes; m.clipIntersection = true; C.mats.push(m); } return m; }, F = FLESH[sh.name] = new (sh.trunk ? Rooted : Flesh)(sh);
  const pos = new T.BufferAttribute(new Float32Array(0), 3), nor = new T.BufferAttribute(new Float32Array(0), 3), uv = new T.BufferAttribute(new Float32Array(0), 2), later = [];
  const own = (idx, m) => { const g = new T.BufferGeometry(); g.setAttribute('position', pos); g.setAttribute('normal', nor); g.setAttribute('uv', uv); later.push(() => g.setIndex(idx())); const o = new T.Mesh(g, m); o.userData.part = id; o.userData.outer = !!C; o.userData.wall = true; o.userData.open = sh.clip; if (C && CUT_BOX[sh.clip]) o.userData.box = sh.clip; o.userData.flex = true; o.frustumCulled = false; parent.add(o); pickables.push(o); N.meshes.push(o); return o; }; if (C) outerParts.add(id);
  const net = (k, turned) => { const I = F.I, o = k*F.n, J = new Array(I.length); for (let i=0;i<I.length;i+=3){ J[i] = I[i] + o; J[i+1] = I[i + (turned ? 1 : 2)] + o; J[i+2] = I[i + (turned ? 2 : 1)] + o; } return J; };
  // each flat end: its loop, five times over, from the skin to the middle
  const ends = (a, b) => { const I = []; let at = 3*F.n; F.ends.forEach(({loop}) => { const e = loop.length; for (let j=0;j<e;j++){ const p = at + a*e + j, q = at + a*e + (j + 1) % e, r = at + b*e + j, s = at + b*e + (j + 1) % e; I.push(p, r, q, q, r, s); } at += 5*e; }); return I; };
  // skin stays pale where it turns from the light; the room inside is one flat face behind all that lies in it
  const w = true, lit = m => { m.uniforms.shade.value.set(0.42, 0.64, 0.02, 0.3); return m; }; own(() => net(0, w), lit(dress(sh.material, {side:T.FrontSide}))); [[0, 1, sh.material], [1, 2, 'fat'], [2, 4, 'muscle']].forEach(([a, b, name]) => own(() => ends(a, b), (sh.trunk ? lit : m => m)(dress(name, {side:T.DoubleSide}))));
  const cut = C ? [own(() => net(0, w).concat(net(1, !w)), dress(sh.material, {side:T.BackSide})), own(() => net(1, w).concat(net(2, !w)), dress('fat', {side:T.BackSide})), own(() => net(2, w), dress('tissue', {side:T.BackSide}))] : []; if (C) vaneSets.push({build(cf){ cut.forEach(m => { m.visible = cf > 0; }); }});
  F.pos = pos; F.nor = nor; F.geos = N.meshes.map(m => m.geometry); F.lay = () => { F.begin(); if (!F.n) F.net(); const all = 3*F.n + F.ends.reduce((s, q) => s + 5*q.loop.length, 0); [[pos, 3], [nor, 3], [uv, 2]].forEach(([a, k]) => { a.array = new Float32Array(k*all); a.count = all; }); later.forEach(f => f()); }; if (!sh.trunk) { F.net(); }
}
function tieFlesh(sh){
  const F = FLESH[sh.name], [ts, tt] = [sh.flesh.skin, sh.flesh.skin + sh.flesh.fat]; let was = null, A = null;
  const set = () => { const turn = F.e.turn*partWay(F.e, Math.max(0, F.M0.v)), key = turn.toFixed(3); if (key === was) return; was = key; if (!A){ F.lay(); A = new Float32Array(3*F.n); } F.at(turn, A); const n = F.n, P = F.pos.array, Q = F.nor.array, W = F.ways ? F.ways(slopes(A, F.I)) : slopes(A, F.I);
    // at the flat ends the coats lie in the flat of the cut
    const ways = F.ends.map(q => { const t = q.t.clone(); if (q.goes) t.applyAxisAngle(F.X, turn*D2R); for (const i of q.loop){ const o = 3*i, d = W[o]*t.x + W[o+1]*t.y + W[o+2]*t.z, x = W[o] - d*t.x, y = W[o+1] - d*t.y, z = W[o+2] - d*t.z, l = Math.hypot(x, y, z) || 1; W[o] = x/l; W[o+1] = y/l; W[o+2] = z/l; } return t.multiplyScalar(q.out); });
    for (let i=0;i<3*n;i++){ P[i] = A[i]; P[3*n+i] = A[i] - W[i]*ts; P[6*n+i] = A[i] - W[i]*tt; Q[i] = Q[3*n+i] = Q[6*n+i] = W[i]; }
    let o = 9*n; F.ends.forEach(({loop}, k) => { const e = loop.length, r = 3*e, c = [0, 0, 0]; for (const v of loop) for (let q=0;q<3;q++) c[q] += A[3*v + q]/e; loop.forEach((v, j) => { for (let q=0;q<3;q++){ const s = 3*v + q, i = 3*j + q; P[o+i] = A[s]; P[o+r+i] = P[3*n+s]; P[o+2*r+i] = P[6*n+s]; P[o+3*r+i] = (P[6*n+s] + c[q])/2; P[o+4*r+i] = c[q]; for (let g=0;g<5;g++) Q[o+g*r+i] = ways[k].getComponent(q); } }); o += 5*r; });
    F.pos.needsUpdate = F.nor.needsUpdate = true; F.geos.forEach(g => { g.boundingSphere = g.boundingBox = null; }); };
  F.M0.each.push(set);
}
