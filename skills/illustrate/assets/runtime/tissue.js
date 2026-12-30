/* ================= fine structure of tissue =================
   What books draw in a body instead of rivets and seams: muscle in bundles of fibres with a pale tendon, vessels that branch
   over a surface, folds and threads round a ring, coats whose cut faces differ. scripts/tissue.py checks the same shapes and
   works out where every vessel runs. */
/* ---------------- cut faces ----------------
   Each tissue has a grain of its own on its cut face: muscle its fibres, bone its sponge, fat its lobes, a coat its layers.
   aw: how far a point lies along the wall and across it, in the subject's units; aT: from 0 at one side of the wall to 1 at the
   other, below 0 in a body that is no wall */
const GRAINS = {fibre:1, lamella:2, strata:3, lumens:4, lobes:5, sponge:6, bundles:7, dots:8, strands:9, slants:10, ends:11};
const GRAIN_VS = 'attribute vec2 aw; attribute float aT; varying vec2 vW; varying float vT; void main(){ vW = aw; vT = aT; gl_Position = projectionMatrix*modelViewMatrix*vec4(position, 1.0); }';
const GRAIN_FN = `uniform float unit;
float h1(float n){ return fract(sin(n*12.9898)*43758.5453); }
vec2 h2(vec2 p){ return fract(sin(vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3))))*43758.5453); }
// a pen line where d is 0, about a page pixel wide; nothing where the lines would run into one another
float pen(float d, float f, float w){ return (1.0 - smoothstep(0.3*w, w, d/max(f, 1e-5)))*(1.0 - smoothstep(0.16, 0.42, f)); }
float runs(vec2 p, float pitch, float len, float bend, float w){ float y = p.y/pitch + bend*sin(p.x/(len*0.9) + p.y*0.7/pitch*0.3), id = floor(y + 0.5), d = abs(fract(y + 0.5) - 0.5);
  float x = p.x/len + h1(id)*17.0, on = smoothstep(0.0, 0.1, fract(x))*(1.0 - smoothstep(0.62 + 0.3*h1(id + floor(x)*7.0), 0.98, fract(x))); return pen(d, fwidth(y)*pxr, w)*on; }
vec3 cells(vec2 p){ vec2 c = floor(p), f = p - c; float a = 9.0, b = 9.0, id = 0.0; for (int j=-1; j<=1; j++) for (int i=-1; i<=1; i++){ vec2 g = vec2(float(i), float(j)), h = h2(c + g); float d = length(g + 0.15 + 0.7*h - f); if (d < a){ b = a; a = d; id = h.x; } else if (d < b) b = d; } return vec3(a, b - a, id); }
vec3 grainOf(vec3 own, vec2 W, float T){
  float dark = 0.0, pale = 0.0; vec3 tint = vec3(0.0); float ta = 0.0; vec2 p = W/unit;
  #if GRAIN == 1
  dark = 0.62*runs(p, 0.33, 2.6, 0.3, 1.0) + 0.4*runs(p + 3.7, 0.15, 1.6, 0.4, 0.8) + 0.3*runs(p + 1.7, 0.06, 0.8, 0.4, 0.8); pale = 0.36*runs(p + 9.1, 0.7, 4.0, 0.3, 1.1);
  #elif GRAIN == 2
  dark = 0.3*runs(p, 0.29, 3.2, 0.16, 0.9) + 0.3*runs(p + 5.3, 0.13, 1.7, 0.25, 0.8) + 0.25*runs(p + 2.1, 0.055, 0.8, 0.25, 0.8);
  #elif GRAIN == 3
  if (T >= 0.0){ float t = T, f = fwidth(t)*pxr; dark = 0.5*(pen(abs(t - 0.2), f, 1.0) + pen(abs(t - 0.52), f, 0.9) + pen(abs(t - 0.8), f, 1.0)); ta = 0.42*(smoothstep(0.2, 0.22, t) - smoothstep(0.5, 0.52, t)) + 0.2*smoothstep(0.8, 0.82, t); tint = own*0.62;
    float q = p.x/0.13; dark += 0.42*pen(abs(fract(q) - 0.5), fwidth(q)*pxr, 0.9)*(1.0 - step(0.2, t)); vec2 c = vec2(fract(p.x/0.2 + 0.5*step(0.66, t)) - 0.5, (t - (t < 0.66 ? 0.6 : 0.72))*2.2); dark += 0.5*(1.0 - smoothstep(0.1, 0.2, length(c)))*(1.0 - smoothstep(0.12, 0.3, fwidth(c.x)*pxr)); }
  #elif GRAIN == 4
  if (T >= 0.0){ float w = W.y < 0.0 ? 1.0 : W.y; float q = p.x/0.62, id = floor(q); vec2 c = vec2(fract(q) - 0.5 + 0.16*(h1(id) - 0.5), (T - 0.4 - 0.12*(h1(id + 3.0) - 0.5))*0.86); float rr = 0.25 + 0.1*h1(id + 5.0), d = length(c*vec2(0.9, 1.1)) - rr, f = fwidth(c.x)*pxr;
    ta = 1.0 - smoothstep(-f, 0.0, d); tint = h1(id + 1.0) > 0.45 ? vec3(0.78, 0.18, 0.14) : vec3(0.22, 0.33, 0.68); dark = 0.75*pen(abs(d), f, 1.1); pale = 0.5*(1.0 - smoothstep(0.02, 0.07, length(c - vec2(-0.08, 0.09))));
    float q2 = p.x/0.2, i2 = floor(q2); vec2 e = vec2(fract(q2) - 0.5, (T - 0.88)*1.5); float d2 = length(e) - 0.16; dark += 0.5*(1.0 - smoothstep(-0.08, 0.04, d2))*(1.0 - smoothstep(0.12, 0.3, fwidth(q2)*pxr)); }
  #elif GRAIN == 5
  vec3 v = cells(p/0.5); float f = fwidth(p.x/0.5)*pxr; dark = 0.5*pen(v.y, f*1.4, 1.2); pale = 0.35*(1.0 - smoothstep(0.0, 0.32, v.x)); ta = 0.16*v.z; tint = own*0.8;
  #elif GRAIN == 6
  vec3 v = cells(p/0.6); float f = fwidth(p.x/0.6)*pxr, rim = T < 0.0 ? 1.0 : smoothstep(0.08, 0.24, T)*(1.0 - smoothstep(0.76, 0.92, T)), hole = smoothstep(0.14, 0.14 + f, v.y)*rim*(1.0 - smoothstep(0.2, 0.45, f)); ta = 0.6*hole; tint = own*vec3(0.72, 0.5, 0.42); dark = 0.4*pen(abs(v.y - 0.14), f*1.2, 1.0)*rim;
  #elif GRAIN == 7
  vec3 v = cells(p/0.42); float f = fwidth(p.x/0.42)*pxr; pale = 0.65*(1.0 - smoothstep(0.05, 0.12, v.y)); dark = 0.5*pen(abs(v.y - 0.13), f*1.4, 1.0); vec3 u = cells(p/0.105 + 4.0); float f2 = fwidth(p.x/0.105)*pxr; dark += 0.3*pen(u.y, f2*1.4, 1.0)*step(0.14, v.y); ta = 0.2*v.z; tint = own*0.75;
  #elif GRAIN == 9      // fine tubes side by side, the whole length of the piece
  { float y = p.y/0.2, id = floor(y + 0.5), d = abs(fract(y + 0.5) - 0.5), f = fwidth(y)*pxr; dark = (0.42 + 0.34*h1(id))*pen(d, f, 1.0); float y2 = p.y/0.075 + 0.3*sin(p.x/1.7 + h1(floor(p.y/0.6))*6.0); dark += 0.22*pen(abs(fract(y2 + 0.5) - 0.5), fwidth(y2)*pxr, 0.8); ta = 0.22*h1(id + 4.0); tint = own*0.72; }
  #elif GRAIN == 10     // fibres cut slantwise: short strokes across the layer
  vec2 s = vec2(0.62*p.x + 0.78*p.y, 0.62*p.y - 0.78*p.x); dark = 0.66*runs(s, 0.2, 3.0, 0.12, 1.0) + 0.42*runs(s + 5.1, 0.1, 1.6, 0.2, 0.8); pale = 0.3*runs(s + 2.3, 0.4, 3.0, 0.2, 1.1);
  #elif GRAIN == 11     // fibres that run toward the reader: their round ends, side by side
  vec3 v = cells(p/0.17); float f = fwidth(p.x/0.17)*pxr, on = 1.0 - smoothstep(0.3, 0.7, f); dark = 0.62*(1.0 - smoothstep(0.17 + 0.1*v.z, 0.17 + 0.1*v.z + f, v.x))*on; pale = 0.55*(1.0 - smoothstep(0.04, 0.04 + f, v.y))*on; ta = 0.24*v.z; tint = own*0.78;
  #else
  vec3 v = cells(p/0.3); float f = fwidth(p.x/0.3)*pxr; dark = 0.4*(1.0 - smoothstep(0.1, 0.1 + f, v.x))*step(0.45, v.z)*(1.0 - smoothstep(0.2, 0.45, f));
  #endif
  vec3 c = mix(own, tint, ta); c *= 1.0 - 0.72*clamp(dark, 0.0, 1.0); c = mix(c, vec3(1.0, 0.985, 0.96), clamp(pale, 0.0, 1.0)*0.75);
  return c;
}
`;
const GRAIN_FS = `uniform vec3 color; uniform vec3 own; uniform float opacity; uniform float pxr; varying vec2 vW; varying float vT;
${GRAIN_FN}void main(){
  float keep = 1.0 - clamp(length(color - own)/max(length(vec3(1.0) - own), 0.05), 0.0, 1.0);
  gl_FragColor = vec4(mix(color, color + (grainOf(own, vW, vT) - own), keep), opacity);
  #include <colorspace_fragment>
}`;
// the same grain on the face of a piece cut open by a layer's planes: that face is no surface of its own, only the inside seen
// through the cut, so the place on the plane is found along the line of sight
const FILL_GRAIN = `
#if defined(GRAIN) && NUM_CLIPPING_PLANES > 0
uniform mat4 modelViewMatrix;
#ifdef STILL
varying vec3 vStill;
#endif
${GRAIN_FN}${WALL_GRAIN}
vec3 filledFace(vec3 own){
  float t = 0.0; for (int i=0; i<NUM_CLIPPING_PLANES; i++){ vec4 q = clippingPlanes[i]; float d = dot(vClipPosition, q.xyz); if (d <= q.w && abs(d) > 1e-6) t = max(t, min(1.0, q.w/d)); }
  vec3 L = (inverse(modelViewMatrix)*vec4(-vClipPosition*t, 1.0)).xyz;
  #ifdef STILL
  L = vStill;
  #endif
  #ifdef WALLED
  return walled(own, L);
  #endif
  return grainOf(own, vec2(L.y, length(L.xz)), -1.0);
}
#endif
`;
const GRAIN_UNIT = () => EXTENT.R/11.7;      // one grain for every size of subject
function grainCap(look){
  const u = {color:{value:new T.Color(look.c)}, own:{value:new T.Color(look.c)}, opacity:{value:1}, unit:{value:GRAIN_UNIT()}, pxr:PXR};
  const m = new T.ShaderMaterial({uniforms:u, defines:{GRAIN:GRAINS[look.grain]}, vertexShader:GRAIN_VS, fragmentShader:GRAIN_FS, transparent:true, polygonOffset:true, polygonOffsetFactor:1, polygonOffsetUnits:1});
  m.color = u.color.value; Object.defineProperty(m, 'opacity', {get(){ return u.opacity.value; }, set(v){ u.opacity.value = v; }, configurable:true}); return m;
}
// is this outline a wall: two long sides that keep near one another? Then [i, j]: one side runs from point i to point j, the other
// from the point after j on to the one before i. Else null
function wallOf(L){
  const n = L.length; if (n < 4) return null; const D = [0]; for (let i=0;i<2*n;i++) D.push(D[i] + Math.hypot(L[(i+1)%n][0] - L[i%n][0], L[(i+1)%n][1] - L[i%n][1]));
  const at = (a, f) => { let i = 0, t = a[0] + (a[1] - a[0])*f; let lo = 0, hi = 2*n; while (hi - lo > 1){ const m = (lo + hi) >> 1; if (D[m] <= t) lo = m; else hi = m; } i = lo; const k = (t - D[i])/((D[i+1] - D[i]) || 1), p = L[i%n], q = L[(i+1)%n]; return [p[0] + (q[0] - p[0])*k, p[1] + (q[1] - p[1])*k]; };
  let best = null, step = n > 60 ? 2 : 1;
  for (let i=0;i<n;i+=1) for (let j=i+1;j<Math.min(n - 1, i + n - 1);j+=step){ const A = [D[i], D[j]], B = [D[j+1], D[i+n-1]], a = A[1] - A[0], b = B[1] - B[0]; if (a < 0.6*b || b < 0.6*a || b <= 0) continue;
    let d = 0; for (let k=0;k<=8;k++){ const p = at(A, k/8), q = at(B, 1 - k/8); d += Math.hypot(p[0] - q[0], p[1] - q[1])/9; } if (!best || d < best[2]) best = [i, j, d, (a + b)/2]; }
  return best && best[2] < 0.22*best[3] ? best : null;
}
// for every point of the outline: [along, across, share of the way across]
function grainWays(L, W){
  const n = L.length; if (!W){ let mx = 0, my = 0, a = 0, b = 0, c = 0; L.forEach(p => { mx += p[0]/n; my += p[1]/n; }); L.forEach(p => { const x = p[0] - mx, y = p[1] - my; a += x*x; b += x*y; c += y*y; }); const t = 0.5*Math.atan2(2*b, a - c), cs = Math.cos(t), sn = Math.sin(t); return L.map(p => [(p[0] - mx)*cs + (p[1] - my)*sn, (p[1] - my)*cs - (p[0] - mx)*sn, -1]); }
  const [i, j, wide, long] = W, out = new Array(n), side = (a, m, t, back) => { const D = [0]; for (let k=1;k<=m;k++){ const p = L[(a+k-1)%n], q = L[(a+k)%n]; D.push(D[k-1] + Math.hypot(q[0] - p[0], q[1] - p[1])); } const T1 = D[m] || 1; for (let k=0;k<=m;k++) out[(a+k)%n] = [(back ? 1 - D[k]/T1 : D[k]/T1)*long, t*wide, t]; };
  side(i, j - i, 0, false); side(j + 1, i + n - 1 - (j + 1), 1, true); return out;
}
// the cut face's own coordinates; faces: how many copies of the outline the geometry holds, one after another
function grained(g, L, S){
  const c = g.attributes.position && g.attributes.position.count, n = L.length; if (!c || c % n) return g; if (S.wallW === undefined) S.wallW = wallOf(L); const W = grainWays(L, S.wallW), aw = [], t = []; for (let k=0;k<c;k++){ const w = W[k % n]; aw.push(w[0], w[1]); t.push(w[2]); }
  g.setAttribute('aw', new T.Float32BufferAttribute(aw, 2)); g.setAttribute('aT', new T.Float32BufferAttribute(t, 1));
  if (S.wallW && c === 2*n){      // a wall's face is laid out rung by rung, so that its grain runs along it without a break
    const [i, j] = S.wallW, A = [], B = [], idx = []; for (let k=i;k<=j;k++) A.push(k % n); for (let k=i+n-1;k>=j+1;k--) B.push(k % n); let a = 0, b = 0; const tris = []; while (a < A.length - 1 || b < B.length - 1){ if (b === B.length - 1 || a < A.length - 1 && W[A[a+1]][0] <= W[B[b+1]][0]) tris.push([A[a], A[++a], B[b]]); else tris.push([A[a], B[b+1], B[b++]]); }
    [-1, 1].forEach((sg, f) => tris.forEach(q => { const [P, Q, R] = q.map(k => L[k]), x = (Q[0] - P[0])*(R[1] - P[1]) - (Q[1] - P[1])*(R[0] - P[0]), o = f*n; if ((x > 0) === (sg > 0)) idx.push(o + q[0], o + q[2], o + q[1]); else idx.push(o + q[0], o + q[1], o + q[2]); })); g.setIndex(idx); }
  return g;
}
/* ---------------- an edge in scallops ----------------
   the rim of a turned wall drawn back in arcs all round (the front edge of a retina, a torn or a frilled rim) */
function scallopOf(sh, L){
  const q = sh.scallop; if (!q) return null; const W = wallOf(L), n = L.length; if (!W) return null; const ends = [[W[0], (W[0] + n - 1) % n], [W[1], (W[1] + 1) % n]], mid = e => [(L[e[0]][0] + L[e[1]][0])/2, (L[e[0]][1] + L[e[1]][1])/2];
  const M = ends.map(mid), first = q.end ? (M[0][1] < M[1][1]) === (q.end === 'start') : M[0][0] > M[1][0], [a, b] = ends[first ? 0 : 1], d0 = q.depth, out = L.map(() => null);
  [[a, first ? 1 : -1], [b, first ? -1 : 1]].forEach(([o, way]) => { let d = 0, k = o; const pts = []; for (let i=0;i<n/2-1;i++){ pts.push([k, d]); const m = (k + way + n) % n; d += Math.hypot(L[m][0] - L[k][0], L[m][1] - L[k][1]); k = m; if (d > 5*d0) break; } const e = pts[Math.min(pts.length - 1, 2)][0], l = Math.hypot(L[e][0] - L[o][0], L[e][1] - L[o][1]) || 1, v = [(L[e][0] - L[o][0])/l, (L[e][1] - L[o][1])/l]; pts.forEach(([i, x]) => { const w = Math.pow(Math.max(0, 1 - x/(4*d0)), 1.5); out[i] = [v[0]*d0*w, v[1]*d0*w]; }); });
  return {at:out, f:ph => { const x = ph*q.count/TAU, c = Math.floor(x), h = Math.abs(Math.sin(c*12.9898)*43758.5453) % 1; return (0.62 + 0.38*h)*Math.pow(Math.abs(Math.sin(Math.PI*(x - c))), 0.62); }};
}
/* ---------------- limbs: oval, in bundles, ending in a cut face or a tendon ---------------- */
// the frame of a limb: its middle line, and at each place the way across (along the body's side) and the way out from the axis
function limbFrames(curve, n, k, roll, level){
  const F = []; let was = null; const a = (roll || 0)*D2R;
  for (let i=0;i<=k;i++){ const u = i/k, c = curve.getPoint(u), t = curve.getTangent(u), o = level ? V3(0, 0, 1) : V3(c.x, 0, c.z); if (o.length() < 1e-3) o.copy(was || V3(0, 0, 1)); o.normalize().addScaledVector(t, -o.dot(t)); if (o.length() < 0.15 && was) o.copy(was).addScaledVector(t, -was.dot(t)); if (o.length() < 1e-3) o.set(1, 0, 0).addScaledVector(t, -t.x); o.normalize(); if (was && o.dot(was) < 0) o.negate(); was = o.clone();
    const x = V3().crossVectors(t, o); F.push({c, t, u:n*u, x:x.clone().multiplyScalar(Math.cos(a)).addScaledVector(o, Math.sin(a)), o:o.clone().multiplyScalar(Math.cos(a)).addScaledVector(x, -Math.sin(a))}); }
  return F;
}
const hash1 = n => { const x = Math.sin(n*12.9898)*43758.5453; return x - Math.floor(x); };
// {body, ends}: the ends are flat cut faces, drawn with the tissue's own grain
function limbShape(curve, sh){
  const n = sh.path.length - 1, B = sh.bundles || 0, k = Math.max(48, n*12), m = Math.max(32, B*8), F = limbFrames(curve, n, k, sh.roll, sh._level), hug = sh.hugs ? 0.5 : 0, A = sh.radii, D = sh.deeps || A, te = sh.tendon || [0, 1], pos = [], uv = [], idx = [], rows = [];
  const lobe = (th, v) => { if (!B) return 1; const soft = smooth(clamp((v - te[0])/0.12, 0, 1))*smooth(clamp((te[1] - v)/0.12, 0, 1)), g = 1 - Math.abs(Math.sin(B*th/2 + 0.25*Math.sin(3*th))); return 1 - (0.03 + 0.15*soft)*g*g*g; };
  const ring = (f, a, d, v, shift) => { rows.push(pos.length/3); for (let j=0;j<=m;j++){ const th = j/m*TAU, w = lobe(th, v), x = a*Math.cos(th)*w, y = d*Math.sin(th)*w - hug*x*x/Math.max(a, Math.hypot(f.c.x, f.c.z)); pos.push(f.c.x + f.x.x*x + f.o.x*y + f.t.x*shift, f.c.y + f.x.y*x + f.o.y*y + f.t.y*shift, f.c.z + f.x.z*x + f.o.z*y + f.t.z*shift); uv.push(j/m, v); } };
  const cut = (sh.ends || ['round', 'round']).map(e => e === 'cut'), dome = 5, a0 = A[0], d0 = D[0], a1 = A[n], d1 = D[n];
  if (!cut[0]) for (let j=0;j<=dome;j++){ const q = j/(dome + 1)*Math.PI/2; ring(F[0], Math.max(1e-3, a0*Math.sin(q)), Math.max(1e-3, d0*Math.sin(q)), 0, -0.8*d0*Math.cos(q)); }
  F.forEach((f, i) => ring(f, limbAt(A, f.u), limbAt(D, f.u), i/k, 0));
  if (!cut[1]) for (let j=dome;j>=0;j--){ const q = j/(dome + 1)*Math.PI/2; ring(F[k], Math.max(1e-3, a1*Math.sin(q)), Math.max(1e-3, d1*Math.sin(q)), 1, 0.8*d1*Math.cos(q)); }
  for (let i=0;i<rows.length-1;i++) for (let j=0;j<m;j++){ const a = rows[i] + j, b = a + 1, c = rows[i+1] + j, d = c + 1; idx.push(a, c, b, b, c, d); }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
  const nr = g.attributes.normal.array; rows.forEach(r => { const a = 3*r, b = 3*(r + m); for (let c=0;c<3;c++){ const s = nr[a+c] + nr[b+c]; nr[a+c] = nr[b+c] = s; } const l = Math.hypot(nr[a], nr[a+1], nr[a+2]) || 1; for (let c=0;c<3;c++){ nr[a+c] /= l; nr[b+c] /= l; } });
  const ends = []; cut.forEach((on, e) => { if (!on) return; const f = F[e ? k : 0], a = e ? a1 : a0, d = e ? d1 : d0, v = e ? 1 : 0, P = [0, 0, 0].map((_, c) => [f.c.x, f.c.y, f.c.z][c]), aw = [0, 0], at = [-1], ix = []; for (let j=0;j<=m;j++){ const th = j/m*TAU, w = lobe(th, v), x = a*Math.cos(th)*w, y = d*Math.sin(th)*w - hug*x*x/Math.max(a, Math.hypot(f.c.x, f.c.z)); P.push(f.c.x + f.x.x*x + f.o.x*y, f.c.y + f.x.y*x + f.o.y*y, f.c.z + f.x.z*x + f.o.z*y); aw.push(x, y); at.push(-1); if (j < m) ix.push(0, ...(e ? [j + 2, j + 1] : [j + 1, j + 2])); }
    const c = new T.BufferGeometry(); c.setAttribute('position', new T.Float32BufferAttribute(P, 3)); c.setAttribute('aw', new T.Float32BufferAttribute(aw, 2)); c.setAttribute('aT', new T.Float32BufferAttribute(at, 1)); c.setIndex(ix); c.computeVertexNormals(); ends.push(c); });
  return {body:g, ends};
}
// a bundle of round cords side by side (the fibres of a nerve): each follows the limb's line at its own place in the section
function cordsGeo(curve, sh){
  const n = sh.path.length - 1, N = sh.bundles, k = Math.max(28, n*8), m = 9, F = limbFrames(curve, n, k, sh.roll, sh._level), A = sh.radii, D = sh.deeps || A, w = 0.94/Math.sqrt(N), pos = [], idx = [];
  for (let q=0;q<N;q++){ const rr = N === 1 ? 0 : (1 - w)*Math.sqrt((q + 0.2)/(N - 0.8)), th = q*2.3999632 + 0.4, long = 0.6*hash1(q + 1), row0 = pos.length/3; let rows = 0;
    const ring = (f, r, shift) => { const a = limbAt(A, f.u), d = limbAt(D, f.u), sw = th + 0.35*Math.sin(f.u*1.3 + q), x0 = rr*a*Math.cos(sw), y0 = rr*d*Math.sin(sw); for (let j=0;j<m;j++){ const e = j/m*TAU, x = x0 + r*w*1.12*a*Math.cos(e), y = y0 + r*w*1.12*d*Math.sin(e); pos.push(f.c.x + f.x.x*x + f.o.x*y + f.t.x*shift, f.c.y + f.x.y*x + f.o.y*y + f.t.y*shift, f.c.z + f.x.z*x + f.o.z*y + f.t.z*shift); } rows++; };
    const e0 = w*A[0], e1 = w*A[n]; [[0.03, 0.5], [0.7, 0.35]].forEach(([r, s]) => ring(F[0], r, -s*e0)); F.forEach(f => ring(f, 1, 0)); const L = long*A[n]*(sh.ends && sh.ends[1] === 'cut' ? 1 : 0); [[1, 0], [0.7, 0.35], [0.03, 0.5]].forEach(([r, s]) => ring(F[k], r, L + s*e1));
    for (let i=0;i<rows-1;i++) for (let j=0;j<m;j++){ const a = row0 + i*m + j, b = row0 + i*m + (j+1) % m, c = a + m, d = b + m; idx.push(a, c, b, b, c, d); } }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); return g;
}
/* ---------------- vessels ----------------
   lines: [[r, s, phi, half its width], ...], worked out by the build. The wide ones carry an ink line, the twigs are colour alone */
function vesselGeo(lines, only){
  const pos = [], idx = [], thick = [];
  lines.forEach((L, at) => { if (only && !only[at]) return; const P = L.map(p => eLocal(p[0], p[1], p[2]*D2R)), W = L.map(p => p[3]), n = P.length - 1; if (n < 1) return; const curve = new T.CatmullRomCurve3(P, false, 'centripetal'), k = n*3, m = Math.max(...W) > 0.09*GRAIN_UNIT() ? 9 : 6; let N = null; const row0 = pos.length/3;
    for (let i=0;i<=k;i++){ const c = curve.getPoint(i/k), t = curve.getTangent(i/k), r = limbAt(W, n*i/k)*(i === k ? 0.15 : 1); if (!N) N = Math.abs(t.z) > 0.8 ? V3(1, 0, 0) : V3(0, 0, 1); N.addScaledVector(t, -N.dot(t)).normalize(); const B = t.clone().cross(N); for (let j=0;j<m;j++){ const a = j/m*TAU, x = Math.cos(a)*r, y = Math.sin(a)*r; pos.push(c.x + N.x*x + B.x*y, c.y + N.y*x + B.y*y, c.z + N.z*x + B.z*y); thick.push(r, 0); } }
    for (let i=0;i<k;i++) for (let j=0;j<m;j++){ const a = row0 + i*m + j, b = row0 + i*m + (j+1) % m, c = a + m, d = b + m; idx.push(a, b, c, b, d, c); } });
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(thick, 2)); g.setIndex(idx); g.computeVertexNormals(); return g;
}
// so fine a line is drawn no thinner than the canvas can show, or it would break into dots that jump as the drawing turns; and its cut face
// (that of a thread is too small to be seen) begins inside its rim, where its far side does not peep out. uv.x: half its thickness
function threaded(m, thin){ const q = m.material; if (!q.defines || !q.uniforms || !q.uniforms.pxr) return; q.defines.THREAD = ''; q.uniforms.canvas = RES; if ('FILLED' in q.defines) q.defines.RIM = thin ? '2.0' : '0.5'; }
/* ---------------- folds and threads round a ring ---------------- */
// one fold at angle 0: its outline in the plane through the axis, thick in the middle and running out to a soft edge
function foldGeo(sh, to){
  const O = to || sh.outline, n = O.length, cx = O.reduce((a, p) => a + p[0], 0)/n, cy = O.reduce((a, p) => a + p[1], 0)/n, h = sh.thickness/2, pos = [], idx = [], rows = [[1, 0], [0.9, 0.5], [0.66, 0.86], [0.3, 1]];
  [1, -1].forEach(sg => { const o = pos.length/3; rows.forEach(([f, z]) => O.forEach(p => pos.push(sg*z*h, cy + (p[1] - cy)*f, cx + (p[0] - cx)*f))); pos.push(sg*h, cy, cx); const turn = O.reduce((a, p, i) => { const q = O[(i+1)%n]; return a + p[0]*q[1] - q[0]*p[1]; }, 0) > 0;
    const add = (a, b, c) => { if ((sg > 0) === turn) idx.push(a, c, b); else idx.push(a, b, c); };
    for (let r=0;r<rows.length-1;r++) for (let i=0;i<n;i++){ const a = o + r*n + i, b = o + r*n + (i+1)%n, c = a + n, d = b + n; add(a, b, c); add(b, d, c); } const q = o + rows.length*n; for (let i=0;i<n;i++) add(q - n + i, q - n + (i+1)%n, q); });
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); return g;
}
// threads from the ring(s) `from` to the ring(s) `to`; with swells the far ends go along with what they are tied to
function threadsGeo(sh){
  const N = sh.count, r = sh.width/2, ends = v => { const pos = []; for (let i=0;i<N;i++){ const A = sh.from[i % sh.from.length], j = Math.floor(i/sh.from.length + i) % sh.to.length, B0 = sh.to[j], B1 = sh.swells ? sh.swells.to[j] : B0, B = [B0[0] + (B1[0] - B0[0])*v, B0[1] + (B1[1] - B0[1])*v], th = (i + 0.35*hash1(i))/N*TAU, ph = th + (hash1(i + 0.5) - 0.5)*3.2*TAU/N*sh.from.length, P = eLocal(A[0], A[1], th), Q = eLocal(B[0], B[1], ph), t = Q.clone().sub(P).normalize(), u = V3().crossVectors(t, Math.abs(t.y) < 0.9 ? V3(0, 1, 0) : V3(1, 0, 0)).normalize(), w = V3().crossVectors(t, u);
      [P, Q].forEach(c => { for (let k=0;k<4;k++){ const e = k*Math.PI/2; pos.push(c.x + r*(u.x*Math.cos(e) + w.x*Math.sin(e)), c.y + r*(u.y*Math.cos(e) + w.y*Math.sin(e)), c.z + r*(u.z*Math.cos(e) + w.z*Math.sin(e))); } }); } return pos; };
  const idx = []; for (let i=0;i<N;i++) for (let k=0;k<4;k++){ const a = i*8 + k, b = i*8 + (k+1) % 4, c = a + 4, d = b + 4; idx.push(a, c, b, b, c, d); }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(ends(0), 3)); g.setIndex(idx); g.computeVertexNormals();
  return {geo:g, set:v => { g.attributes.position.array.set(ends(v)); g.attributes.position.needsUpdate = true; g.boundingSphere = null; }};
}
// a piece on a wall that swells goes from its first place to its second with the same quantity
function lerped(g, to, sh){
  const A = g.attributes.position.array.slice(), B = to.attributes.position.array; let was = 0;
  SWELLS.push({by:sh.swells.by, name:sh.name, now:() => was, set(v){ v = clamp(v, 0, 1); if (Math.abs(v - was) < 2e-3) return; was = v; const q = g.attributes.position; for (let i=0;i<A.length;i++) q.array[i] = A[i] + (B[i] - A[i])*v; q.needsUpdate = true; g.boundingSphere = null; }});
}
// draws the shapes of this file; put, mat: the page's own way to place a piece and to find its material. True when it was one of them
function buildTissue(part, sh, X){
  const {id, N, put, mat, parent, C} = X, fine = m => { m.userData.noInk = m.userData.fine = true; return m; };
  if (sh.type === 'tube'){
    if (sh.flesh){ buildFlesh(part, sh, X); return true; }
    const curve = pathCurve(sh), role = roleOf(sh.material);
    if (sh.bundles && role === 'nerve'){ put(cordsGeo(curve, sh), sh.material); return true; }
    const L = limbShape(curve, sh), m = put(L.body, sh.material), big = sh.swells ? limbShape(curve, Object.assign({}, sh, {radii:sh.swells.radii, deeps:sh.swells.deeps})) : null, both = (g, to) => morphs(g, {pos:g.attributes.position.array.slice(), nor:g.attributes.normal.array.slice()}, [sh.swells.by], () => ({[sh.swells.by]:{pos:to.attributes.position.array, nor:to.attributes.normal.array}}), sh.name), look = {c:(ROLES[role] || {}).cap || LOOK.cut.color, grain:role === 'muscle' ? 'bundles' : GRAIN_OF[role]};
    if (big) both(L.body, big.body); L.ends.forEach((g, k) => { if (big) both(g, big.ends[k]); const o = new T.Mesh(g, capOf(id, look)); o.userData.part = id; parent.add(o); pickables.push(o); N.meshes.push(o); }); return true;
  }
  if (sh.type === 'vessels' || sh.type === 'units'){
    const bold = 0.24*GRAIN_UNIT(), wide = sh.lines.map(L => Math.max(...L.map(p => p[3])) >= bold);
    [wide, wide.map(w => !w)].forEach((only, thin) => { if (!only.some(Boolean)) return; const m = put(vesselGeo(sh.lines, only), sh.material); m.userData.wall = true; threaded(m, thin); if (thin) fine(m); if (sh._face || sh.type === 'units'){ onFace(m); const B = bodyOf(sh.on); if (B.F[''].hollows.length) goesWithWall(B, m.geometry, sh.name); else goesWith(B, F => F.limbs, m.geometry, sh.name); } else if (BODY_OF[sh.on] || HOLLOW_OF[sh.on]){ m.userData.open = sh.clip; if (CUT_BOX[sh.clip]) m.userData.box = sh.clip; carriedOn(sh.on, m.geometry); } if (!sh.swells) return;      // on a wall that swells they go along with it
      m.frustumCulled = false; lerped(m.geometry, vesselGeo(sh.swells.lines, only), sh); });
    return true;
  }
  if (sh.type === 'folds'){
    const n = sh.count, g = foldGeo(sh), m = new T.InstancedMesh(g, mat(sh.material), n), m4 = new T.Matrix4();
    for (let k=0;k<n;k++){ m4.makeRotationY(TAU*k/n); m.setMatrixAt(k, m4); }
    m.userData.part = id; m.userData.wall = !!sh.on; m.userData.outer = !!C; m.instanceMatrix.needsUpdate = true; m.computeBoundingSphere(); parent.add(m); pickables.push(m); N.arrays.push({mesh:m, sh}); if (C) outerParts.add(id); if (sh.swells) lerped(g, foldGeo(sh, sh.swells.to), sh); return true;
  }
  if (sh.type === 'threads'){ const t = threadsGeo(sh), m = fine(put(t.geo, sh.material)); m.frustumCulled = false; if (sh.swells){ let was = 0; SWELLS.push({by:sh.swells.by, name:sh.name, now:() => was, set(v){ v = clamp(v, 0, 1); if (Math.abs(v - was) < 2e-3) return; was = v; t.set(v); }}); } return true; }
  return false;
}
const roleOf = name => ((DATA.materials || {})[name] || {}).role || name;
// (on a piece cut open by planes there is no telling where in the wall a point lies: tissues whose grain needs that are dotted)
const FLAT_GRAIN = {muscle:'fibre', tendon:'lamella', 'tissue-white':'lamella', 'tissue-dark':'dots', membrane:'dots', skin:'dots', fat:'lobes', gland:'lobes', bone:'sponge', nerve:'bundles', cartilage:'dots', tissue:'dots', pulp:'dots', cords:'fibre'};
const GRAIN_OF = {muscle:'fibre', tendon:'lamella', 'tissue-white':'lamella', 'tissue-dark':'lumens', membrane:'strata', skin:'strata', fat:'lobes', gland:'lobes', bone:'sponge', nerve:'bundles', cartilage:'dots', tissue:'dots', pulp:'dots'};
