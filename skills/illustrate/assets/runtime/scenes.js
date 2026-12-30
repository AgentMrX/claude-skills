/* ================= side pictures: props drawn in 3D =================
   The pictures in the side boxes and on the fact card are real little scenes: props with their true size in metres,
   standing on a table, a street, a field, seen in perspective from slightly above. They are painted with their own
   bright paints (soft shadows, warm light, cool shade, a fine ink line), so they sit beside the technical drawing
   without competing with it. Each picture is drawn once into a small canvas and costs nothing after that. */
const PAINT = {red:'#e4483a', orange:'#f08a35', yellow:'#f8c93e', lime:'#a9cf4c', green:'#58a84c', leaf:'#6fae48', teal:'#39a59c', sky:'#8fc9ef', blue:'#3d86d6', navy:'#33548f',
  purple:'#8b5fb8', pink:'#f291a6', rose:'#e36f86', white:'#faf8f4', cream:'#f6e8c9', sand:'#e8cf9f', grey:'#b4bac4', dark:'#5a5b69', black:'#3b3a45', brown:'#8f5d38', wood:'#cf9659',
  tan:'#dcb489', steel:'#ccd4de', brass:'#e8b94e', copper:'#e0925c', glass:'#cfeaf7', water:'#5fb4e2', snow:'#f4f9ff', stone:'#b9b2a6', earth:'#9c6b43', brick:'#c96f52', concrete:'#cfccc4',
  milk:'#fbf6ec', smoothie:'#f07f98', juice:'#ffb347', coffee:'#7b4a2c', tea:'#c9782f', beer:'#eda52f', cream2:'#fff3dc', glow:'#ffd873', fire:'#ff8a2b', screen:'#7fc4ea',
  skin1:'#f6cfae', skin2:'#e3ac7f', skin3:'#b97b50', skin4:'#8a5637', hairBlack:'#3a2f2c', hairBrown:'#7a4b2b', hairBlond:'#e3b55d', hairRed:'#c4632f', hairGrey:'#c9c6c4'};
let INKS = PAINT;   // the paints in use: the scenes' own, or the book style's printed inks
const paintOf = c => { c = INKS[c] || c || '#cccccc'; return [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)/255); };
// surface kinds: gloss (soft .. sharp highlight), shine (its strength), metal (mirrored light), glass, glow
const SURF = {matte:[0.12, 0.06, 0, 0, 0], cloth:[0, 0, 0, 0, 0], satin:[0.45, 0.28, 0, 0, 0], gloss:[0.88, 0.75, 0, 0, 0], metal:[0.75, 0.7, 0.62, 0, 0], chrome:[0.95, 1, 0.95, 0, 0], skin:[0.25, 0.12, 0, 0, 0],
  glass:[0.95, 1, 0, 1, 0], liquid:[0.9, 0.5, 0, 0.55, 0], glow:[0, 0, 0, 0, 1], smoke:[0, 0, 0, 2, 0]};
const PATTERN = {none:0, wood:1, boards:2, tiles:3, brick:4, grass:5, water:6, asphalt:7, stripes:8, checks:9, earth:10, snow:11, paving:12, plaster:13, carpet:14, rings:15};

/* ---------------- geometry kit: every solid is closed, y is up, sizes in metres ---------------- */
const KIT = (function(){
  const V = (x, y, z) => new T.Vector3(x, y, z);
  function rbox(w, h, d, r){   // a box with rounded edges
    r = Math.min(r ?? Math.min(w, h, d)*0.12, Math.min(w, h, d)/2 - 1e-5); if (r <= 0) return new T.BoxGeometry(w, h, d);
    const k = 3, hx = [w/2 - r, h/2 - r, d/2 - r], pos = [], nor = [], idx = [], ang = [];   // each face: its flat, and its half of the rounding on every side
    for (let j=0;j<=k;j++) ang.push([-1, Math.tan((-1 + j/k)*Math.PI/4)]); for (let j=0;j<=k;j++) ang.push([1, Math.tan(j/k*Math.PI/4)]);
    [[0, 1, 2], [1, 2, 0], [2, 0, 1]].forEach(([A, B, C]) => [1, -1].forEach(sg => { const o = pos.length/3, N = ang.length;
      ang.forEach(([sb, tb]) => ang.forEach(([sc, tc]) => { const n = [0, 0, 0]; n[A] = sg; n[B] = tb; n[C] = tc; const l = Math.hypot(1, tb, tc), q = [0, 0, 0]; q[A] = sg*hx[A] + r*n[A]/l; q[B] = sb*hx[B] + r*n[B]/l; q[C] = sc*hx[C] + r*n[C]/l; pos.push(...q); nor.push(n[0]/l, n[1]/l, n[2]/l); }));
      for (let i=0;i<N-1;i++) for (let j=0;j<N-1;j++){ const a = o + i*N + j, b = a + N, c = b + 1, e = a + 1; if (sg > 0) idx.push(a, b, c, a, c, e); else idx.push(a, c, b, a, e, c); } }));
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); g.setIndex(idx); return g;
  }
  function lathe(prof, seg, smooth, open){   // [[r, y], ...] turned round y; a sharp corner is kept unless smooth
    let pts = prof.map(p => new T.Vector2(Math.max(0, p[0]), p[1])); if (smooth) pts = new T.SplineCurve(pts).getPoints(pts.length*5).map(p => new T.Vector2(Math.max(0, p.x), p.y));
    if (!open){ if (pts[0].x > 1e-6) pts.unshift(new T.Vector2(0, pts[0].y)); if (pts[pts.length-1].x > 1e-6) pts.push(new T.Vector2(0, pts[pts.length-1].y)); }
    seg = seg || 36; const pos = [], nor = [], idx = [];
    for (let k=0;k<pts.length-1;k++){ const a = pts[k], b = pts[k+1], l = Math.hypot(b.x-a.x, b.y-a.y); if (l < 1e-7) continue;
      const nn = (i, j) => { const u = pts[i], v = pts[j], m = Math.hypot(v.x-u.x, v.y-u.y) || 1; return [(v.y-u.y)/m, -(v.x-u.x)/m]; }, n0 = nn(k, k+1);
      const soft = (o) => { if (!o) return n0; const d = o[0]*n0[0] + o[1]*n0[1]; if (d < (smooth ? 0.5 : 0.9)) return n0; const x = o[0]+n0[0], y = o[1]+n0[1], m = Math.hypot(x, y); return [x/m, y/m]; };
      const na = soft(k > 0 ? nn(k-1, k) : null), nb = soft(k < pts.length-2 ? nn(k+1, k+2) : null), o = pos.length/3;
      for (let i=0;i<=seg;i++){ const t = i/seg*TAU, s = Math.sin(t), c = Math.cos(t); pos.push(a.x*s, a.y, a.x*c, b.x*s, b.y, b.x*c); nor.push(na[0]*s, na[1], na[0]*c, nb[0]*s, nb[1], nb[0]*c); }
      for (let i=0;i<seg;i++){ const q = o + i*2; idx.push(q, q+2, q+1, q+1, q+2, q+3); } }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); g.setIndex(idx); return g;
  }
  // a soft limb swept through points with a radius (or [across, deep]) at each: arms, legs, bodies, handles, hoses
  function limb(P, R, o){
    o = o || {}; const pts = P.map(p => V(...p)), n = o.straight ? pts.length - 1 : (pts.length - 1)*(o.steps || 6), seg = o.seg || 16;
    const curve = pts.length > 2 && !o.straight ? new T.CatmullRomCurve3(pts, false, 'centripetal') : null;
    const rad = R.map(r => Array.isArray(r) ? r : [r, r]), side = V(...(o.side || [1, 0, 0]));
    const at = t => { if (curve) return curve.getPoint(t); const f = t*(pts.length-1), i = Math.min(pts.length-2, Math.floor(f)); return pts[i].clone().lerp(pts[i+1], f - i); };
    const rAt = t => { const f = t*(rad.length-1), i = Math.min(rad.length-2, Math.floor(f)), u = f - i, e = o.straight || rad.length > 5 ? u : u*u*(3-2*u); return [0, 1].map(k => rad[i][k] + (rad[i+1][k] - rad[i][k])*e); };
    const rings = [], cap = o.flat ? 0 : 5;
    let last = side.clone();
    const frame = t => { const e = 1e-3, a = at(Math.max(0, t-e)), b = at(Math.min(1, t+e)), tan = b.sub(a).normalize(); let u = (o.side ? side : last).clone().addScaledVector(tan, -(o.side ? side : last).dot(tan)); if (u.lengthSq() < 1e-6) u = V(0, 0, 1).addScaledVector(tan, -tan.z); u.normalize(); last = u.clone(); return {c:at(t), t:tan, u, v:tan.clone().cross(u)}; };
    const add = (F, off, k, r) => rings.push({c:F.c.clone().addScaledVector(F.t, off), u:F.u, v:F.v, a:r[0]*k, b:r[1]*k});
    const F0 = frame(0), r0 = rAt(0), m0 = Math.min(...r0)*(o.cap ?? 1);
    if (o.flat) add(F0, 0, 1e-4, r0); for (let k=cap;k>=1;k--){ const a = k/cap*Math.PI/2; add(F0, -Math.sin(a)*m0, Math.max(1e-4, Math.cos(a)), r0); }
    for (let j=0;j<=n;j++) add(frame(j/n), 0, 1, rAt(j/n));
    const F1 = frame(1), r1 = rAt(1), m1 = Math.min(...r1)*(o.cap ?? 1);
    for (let k=1;k<=cap;k++){ const a = k/cap*Math.PI/2; add(F1, Math.sin(a)*m1, Math.max(1e-4, Math.cos(a)), r1); } if (o.flat) add(F1, 0, 1e-4, r1);
    const pos = [], idx = [];
    rings.forEach(q => { for (let i=0;i<seg;i++){ const t = i/seg*TAU, c = Math.cos(t)*q.a, s = Math.sin(t)*q.b; pos.push(q.c.x + q.u.x*c + q.v.x*s, q.c.y + q.u.y*c + q.v.y*s, q.c.z + q.u.z*c + q.v.z*s); } });
    for (let j=0;j<rings.length-1;j++) for (let i=0;i<seg;i++){ const a = j*seg + i, b = j*seg + (i+1)%seg, c = a + seg, d = b + seg; idx.push(a, b, d, a, d, c); }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); return g;
  }
  function slab(outline, depth, bevel, holes){   // an outline in x, y pulled along z, centred
    const s = new T.Shape(outline.map(p => new T.Vector2(p[0], p[1]))); (holes || []).forEach(h => s.holes.push(new T.Path(h.map(p => new T.Vector2(p[0], p[1])))));
    const b = Math.min(bevel ?? depth*0.12, depth*0.45), g = new T.ExtrudeGeometry(s, {depth:depth - 2*b, bevelEnabled:b > 0, bevelThickness:b, bevelSize:b, bevelOffset:-b, bevelSegments:2, curveSegments:16}); g.translate(0, 0, -(depth - 2*b)/2); return g;
  }
  const round = (pts, k) => new T.CatmullRomCurve3(pts.map(p => V(p[0], p[1], 0)), true, 'centripetal').getPoints(pts.length*(k || 6)).slice(0, -1).map(p => [p.x, p.y]);   // a smooth closed outline
  return {V, rbox, lathe, limb, slab, round,
    cyl:(r0, r1, h, seg) => lathe([[0, 0], [r0, 0], [r1, h], [0, h]], seg || 32), ball:(a, b, c) => { const g = new T.SphereGeometry(1, 28, 18); g.scale(a, b ?? a, c ?? a); g.computeVertexNormals(); return g; },
    ring:(R, r, arc) => new T.TorusGeometry(R, r, 12, 40, arc || TAU), pipe:(P, r, o) => limb(P, P.map(() => r), Object.assign({seg:12, flat:true}, o || {}))};
})();

/* ---------------- a prop under construction ----------------
   P.add(geometry, colour, options): at [x, y, z], rot [x, y, z] degrees, s surface kind, pat pattern with c2 and ps (size),
   id a shared name (no ink line between solids of one name), line the strength of the ink on its folds */
class Prop {
  constructor(){ this.g = new T.Group(); this.st = [this.g]; }
  get top(){ return this.st[this.st.length-1]; }
  add(geo, c, o){ o = o || {}; const m = new T.Mesh(geo, null); m.userData.p = {c, s:o.s || 'satin', pat:o.pat || 'none', c2:o.c2, ps:o.ps, id:o.id, line:o.line ?? 0.55, back:!!o.back, noShadow:!!o.noShadow, op:o.op, open:!!geo.attributes.open};
    if (o.at) m.position.set(...o.at); if (o.rot) m.rotation.set(o.rot[0]*D2R, o.rot[1]*D2R, o.rot[2]*D2R, o.order || 'YXZ'); if (o.sc) m.scale.set(...(Array.isArray(o.sc) ? o.sc : [o.sc, o.sc, o.sc])); this.top.add(m); return this; }
  in(o, f){ const g = new T.Group(); if (o.at) g.position.set(...o.at); if (o.rot) g.rotation.set(o.rot[0]*D2R, o.rot[1]*D2R, o.rot[2]*D2R, 'YXZ'); if (o.sc) g.scale.setScalar(o.sc); this.top.add(g); this.st.push(g); f(this); this.st.pop(); return this; }
  box(w, h, d, c, o){ o = o || {}; return this.add(KIT.rbox(w, h, d, o.r), c, o); }                 // centred
  slabBox(w, h, d, c, o){ o = Object.assign({}, o || {}); const a = o.at || [0, 0, 0]; o.at = [a[0], a[1] + h/2, a[2]]; return this.add(KIT.rbox(w, h, d, o.r), c, o); }   // standing on y
  cyl(r0, r1, h, c, o){ return this.add(KIT.cyl(r0, r1, h, (o || {}).seg), c, o); }                    // standing on y
  turn(prof, c, o){ o = o || {}; return this.add(KIT.lathe(prof, o.seg, o.smooth, o.open), c, o); }
  ball(r, c, o){ r = Array.isArray(r) ? r : [r]; return this.add(KIT.ball(...r), c, o); }
  limb(P, R, c, o){ return this.add(KIT.limb(P, R, o), c, o); }
  pipe(P, r, c, o){ return this.add(KIT.pipe(P, r, o), c, o); }
  slab(out, d, c, o){ o = o || {}; return this.add(KIT.slab(out, d, o.bevel, o.holes), c, o); }
  ring(R, r, c, o){ return this.add(KIT.ring(R, r, (o || {}).arc), c, o); }
}

/* ---------------- the painter ---------------- */
const VIG = (function(){
  let R = null, book = false, prep = null, rtF, fcam, ground, groundM, t0 = 0, rtC, rtN, rtG, rtS, rtO, comp, quadS, quadC, scam, mats = new Map(), ids = new Map(), W0 = 0, H0 = 0;
  const VS = `varying vec3 vN; varying vec3 vV; varying vec3 vP; varying vec3 vW; varying vec4 vS; uniform mat4 shadowM;
void main(){ vec4 w = modelMatrix*vec4(position, 1.0); vP = position; vW = w.xyz; vS = shadowM*w; vec4 mv = viewMatrix*w; vV = -mv.xyz; vN = normalMatrix*normal; gl_Position = projectionMatrix*mv; }`;
  const HEAD = `
varying float vO; uniform vec3 ctr; uniform float rad;
varying vec3 vN; varying vec3 vV; varying vec3 vP; varying vec3 vW; varying vec4 vS;
uniform vec3 c; uniform vec3 c2; uniform vec4 surf; uniform float lit; uniform int pat; uniform float ps; uniform vec3 L; uniform sampler2D tS; uniform vec4 haze; uniform float hazeAt; uniform float hazeTo; uniform vec3 bounce; uniform float dim; uniform float recv; uniform float op; uniform float skin;
float h3(vec3 p){ p = fract(p*0.3183099 + vec3(0.71, 0.113, 0.419)); p *= 17.0; return fract(p.x*p.y*p.z*(p.x + p.y + p.z)); }
float noise(vec3 x){ vec3 i = floor(x), f = fract(x); f = f*f*(3.0 - 2.0*f);
  return mix(mix(mix(h3(i), h3(i + vec3(1,0,0)), f.x), mix(h3(i + vec3(0,1,0)), h3(i + vec3(1,1,0)), f.x), f.y), mix(mix(h3(i + vec3(0,0,1)), h3(i + vec3(1,0,1)), f.x), mix(h3(i + vec3(0,1,1)), h3(i + vec3(1,1,1)), f.x), f.y), f.z); }
float fbm(vec3 p){ return noise(p)*0.55 + noise(p*2.1)*0.28 + noise(p*4.3)*0.17; }
float line1(float x, float w){ float d = abs(fract(x + 0.5) - 0.5), a = fwidth(x); return 1.0 - smoothstep(w, w + a*1.5, d); }
float shadow(vec3 n){ vec3 q = vS.xyz*0.5 + 0.5; if (q.x < 0.0 || q.x > 1.0 || q.y < 0.0 || q.y > 1.0 || q.z > 1.0) return 1.0;
  float b = 0.0016 + 0.004*(1.0 - max(0.0, dot(n, L))), s = 0.0, a0 = h3(vec3(gl_FragCoord.xy, 1.0))*6.283;
  for (int i=0;i<20;i++){ float r = sqrt((float(i) + 0.5)/20.0)*0.0075, a = a0 + float(i)*2.39996; s += step(q.z - b, textureLod(tS, q.xy + vec2(cos(a), sin(a))*r, 0.0).r); } return s/20.0; }
void main(){
  vec3 n = normalize(vN); if (!gl_FrontFacing) n = -n; vec3 v = normalize(vV); float ndv = max(0.0, dot(n, v));
  vec3 col = c; vec3 p = vP/ps, w = vW/ps;
  // every pattern is made of the same few fields (two noises, a hash, a pair of joints), read once each: written as a chain
  // of its own noises, this shader took more than a second to prepare, and the pictures came late
  vec3 qa = w*2.0, qn = w*60.0, qk = vec3(0.0); vec2 la = vec2(0.5), lw = vec2(0.02);
  if (pat == 1) qa = vec3(p.x*1.2, p.y*14.0, p.z*14.0);
  else if (pat == 2){ float row = floor(w.z*3.0), u = w.x*0.55 + h3(vec3(row, 3.0, 1.0)); qk = vec3(row, floor(u), 7.0); qa = vec3(w.x*2.0, row*9.0, w.z*30.0); la = vec2(w.z*3.0, u); lw = vec2(0.02, 0.008); }
  else if (pat == 3){ vec2 q = abs(normalize(cross(dFdx(vW), dFdy(vW))).y) > 0.7 ? w.xz : w.xy; qk = vec3(floor(q + 0.5), 2.0); la = q + 0.5; lw = vec2(0.025); }
  else if (pat == 4){ float row = floor(w.y*3.0), u = w.x + 0.5*mod(row, 2.0); qk = vec3(floor(u), row, 5.0); la = vec2(w.y*3.0, u); lw = vec2(0.05, 0.025); }
  else if (pat == 5){ qa = vec3(w.x*2.0, 0.0, w.z*2.0); qn = vec3(w.x*40.0, 1.0, w.z*14.0); }
  else if (pat == 6){ qa = vec3(w.x*1.3, 0.0, w.z*4.0); qn = vec3(w.x*3.4 + 7.0, 2.0, w.z*12.0); }
  else if (pat == 7) qa = w*1.5;
  else if (pat == 10){ float y = w.y + 0.12*sin(w.x*1.7) + 0.05*sin(w.x*4.1 + 1.0); qk = vec3(floor(y*1.1), 4.0, 2.0); qa = w*6.0; qn = w*8.0 + 11.0; }
  else if (pat == 11) qa = w*1.4;
  else if (pat == 12){ float row = floor(w.z*1.6), u = w.x + 0.5*mod(row, 2.0); qk = vec3(floor(u), row, 1.0); la = vec2(w.z*1.6, u); lw = vec2(0.02, 0.013); }
  else if (pat == 14) qn = w*90.0;
  float ga = fbm(qa), gn = noise(qn), gk = h3(qk), jt = max(line1(la.x, lw.x), line1(la.y, lw.y));
  if (pat == 1) col = mix(c, c2, smoothstep(0.42, 0.62, ga)*0.55);
  else if (pat == 2) col = mix(mix(c, c2, 0.15 + 0.8*gk*ga), c2*0.55, jt*0.75);
  else if (pat == 3) col = mix(mix(c, c2, 0.18*gk), c2, jt*0.9);
  else if (pat == 4) col = mix(c*(0.88 + 0.24*gk), c2, jt);
  else if (pat == 5) col = mix(c, c2, smoothstep(0.3, 0.7, ga))*(0.92 + 0.16*gn);
  else if (pat == 6) col = mix(mix(c, c2, smoothstep(0.45, 0.75, ga)), vec3(1.0), smoothstep(0.80, 0.86, gn)*0.6);
  else if (pat == 7) col = mix(c*(0.93 + 0.14*gn), c2, 0.25*ga);
  else if (pat == 8) col = mix(c, c2, step(0.5, fract(p.y)));
  else if (pat == 9) col = mix(c, c2, step(0.5, fract(p.x))*0.5 + step(0.5, fract(p.y))*0.5);
  else if (pat == 10) col = mix(mix(c, c2, gk)*(0.9 + 0.2*ga), vec3(0.75, 0.68, 0.6), smoothstep(0.80, 0.83, gn)*0.7);
  else if (pat == 11) col = mix(c, c2, smoothstep(0.4, 0.75, ga)*0.5);
  else if (pat == 12) col = mix(mix(c, c2, 0.5*gk), c2*0.72, jt*0.8);
  else if (pat == 13) col = mix(c, c2, 0.35*ga);
  else if (pat == 14){ vec2 q = fract(w.xz) - 0.5; float d = max(abs(q.x), abs(q.y)); col = mix(c, c2, step(0.36, d)*step(d, 0.42))*(0.95 + 0.1*gn); }
  else if (pat == 15) col = mix(c, c2, step(0.5, fract(length(p.xz))));
  col *= 0.965 + 0.07*fbm(vP*9.0 + 3.0);   // the slight unevenness of paint
`, TONE = `
  float g = surf.x, ndl = dot(n, L), sh = recv > 0.5 ? shadow(n) : 1.0, key = smoothstep(-0.12, 0.85, ndl)*sh, sky = 0.5 + 0.5*(viewMatrix*vec4(0.0, 1.0, 0.0, 0.0)).y*n.y + 0.5*(viewMatrix*vec4(0.0, 1.0, 0.0, 0.0)).z*n.z;
  float t = 0.655 + 0.12*sky + 0.25*key;
  vec3 o = pow(col, vec3(1.0 + 0.30*(1.0 - key)))*t*mix(skin > 0.5 ? vec3(1.02, 0.90, 0.88) : vec3(0.91, 0.91, 1.03), vec3(1.05, 1.02, 0.96), key);
  o += bounce*col*0.16*(1.0 - sky)*(1.0 - key);
  vec3 r = reflect(-v, n), h = normalize(L + v); float nh = max(0.0, dot(n, h));
  float up = (viewMatrix*vec4(0.0, 1.0, 0.0, 0.0)).y*r.y + (viewMatrix*vec4(0.0, 1.0, 0.0, 0.0)).z*r.z;
  if (surf.z > 0.0){ float e = mix(0.34, 0.95, smoothstep(-0.25, 0.65, up)); e = mix(e, 0.42, smoothstep(-0.02, 0.05, up)*(1.0 - smoothstep(0.12, 0.3, up))); e += 0.42*exp(-pow((r.x + 0.55)/0.20, 2.0)) - 0.30*exp(-pow((r.x - 0.45)/0.22, 2.0)) + 0.18*exp(-pow((r.x - 0.86)/0.12, 2.0)); e += 0.35*smoothstep(0.55, 0.8, up)*(1.0 - smoothstep(0.86, 0.97, up)); o = mix(o, col*(0.35 + 0.85*e)*(0.72 + 0.28*sh) + 0.12*e, surf.z); }
  float s = smoothstep(mix(0.86, 0.982, g), mix(1.0, 0.994, g), nh); o += surf.y*s*(0.35 + 0.65*sh)*vec3(1.0, 0.99, 0.94);
  float fr = pow(1.0 - ndv, 3.0); o = mix(o, vec3(0.93, 0.97, 1.0), fr*g*0.4*(0.3 + 0.7*sky));
  float a = op;
  if (surf.w > 1.5){ a = op*smoothstep(0.0, 0.75, ndv); o = mix(col, vec3(1.0), 0.3*key); }           // steam, cloud, smoke: soft at the edge
  else if (surf.w > 0.0){ a = mix(mix(0.07, 0.62, surf.w < 0.9 ? 1.0 : 0.0), 0.60, fr) + 0.75*s*surf.y; if (surf.w < 0.9) a = max(a, 0.78); a = min(1.0, a)*op; }
  o = mix(o, col*(1.02 + 0.16*ndv) + 0.05 + 0.10*pow(ndv, 4.0), lit); o = mix(o, o*vec3(0.44, 0.50, 0.80), dim*(1.0 - lit));
  float dz = smoothstep(hazeAt, hazeTo, vV.z)*haze.a; o = mix(o, haze.rgb, dz);
  gl_FragColor = vec4(clamp(o, 0.0, 1.0), a);
}`;
  const FS = HEAD.replace('varying float vO; uniform vec3 ctr; uniform float rad;\n', '') + TONE;
  const NVS = 'varying vec3 vN; void main(){ vN = normalMatrix*normal; gl_Position = projectionMatrix*modelViewMatrix*vec4(position, 1.0); }';
  const NFS = 'uniform float oid; uniform float ln; varying vec3 vN; void main(){ vec3 n = normalize(vN); if (!gl_FrontFacing) n = -n; gl_FragColor = vec4(n.xy*0.5 + 0.5, oid, ln); }';
  // ink where a form ends or folds, a darker tint of what it draws; a soft dark where forms crowd together; sky behind
  const CFS = `
uniform sampler2D tC; uniform sampler2D tN; uniform sampler2D tD; uniform sampler2D tG; uniform vec2 px; uniform float k; uniform float near; uniform float far; uniform float unit; uniform vec3 top; uniform vec3 bot; uniform float bg; uniform float cloud; uniform float hor; uniform float asp;
float lin(float d){ return near*far/(far - d*(far - near)); }
vec3 nrm(vec4 q){ vec2 e = q.xy*2.0 - 1.0; return vec3(e, sqrt(max(0.0, 1.0 - dot(e, e)))); }
float h2(vec2 p){ return fract(sin(dot(p, vec2(41.3, 289.1)))*43758.5453); }
float n2(vec2 x){ vec2 i = floor(x), f = fract(x); f = f*f*(3.0 - 2.0*f); return mix(mix(h2(i), h2(i + vec2(1,0)), f.x), mix(h2(i + vec2(0,1)), h2(i + vec2(1,1)), f.x), f.y); }
float fb(vec2 p){ return n2(p)*0.5 + n2(p*2.03)*0.26 + n2(p*4.1)*0.15 + n2(p*8.2)*0.09; }
void main(){ vec2 uv = gl_FragCoord.xy*px; float dC = textureLod(tD, uv, 0.0).r; bool isBg = dC > 0.99999; vec4 nC = textureLod(tN, uv, 0.0); float zC = lin(dC), far1 = max(unit, zC*0.07); vec3 N = nrm(nC);
  float ink = 0.0;
  for (int i=0;i<4;i++){ vec2 d = i == 0 ? vec2(1,0) : i == 1 ? vec2(0,1) : i == 2 ? vec2(0.7071,0.7071) : vec2(0.7071,-0.7071); d *= px*k*0.5;
    float da = textureLod(tD, uv + d, 0.0).r, db = textureLod(tD, uv - d, 0.0).r; bool ba = da > 0.99999, bb = db > 0.99999;
    if (ba != bb){ ink = max(ink, 1.0); continue; } if (ba) continue;
    vec4 a = textureLod(tN, uv + d, 0.0), b = textureLod(tN, uv - d, 0.0); float za = lin(da), zb = lin(db);
    float same = abs(a.b - b.b) < 0.002 ? 1.0 : 0.0;
    ink = max(ink, smoothstep(0.012, 0.05, abs(1.0/za + 1.0/zb - 2.0/zC)*zC*zC/far1*(same > 0.5 ? 0.6 : 1.0)));
    if (same < 0.5) ink = max(ink, 0.8*max(a.a, b.a)/0.55);
    else ink = max(ink, smoothstep(0.35, 0.95, 1.0 - dot(nrm(a), nrm(b)))*min(a.a, b.a)); }
  float occ = 0.0;
  if (!isBg){ for (int i=0;i<12;i++){ float t = (float(i) + 0.5)/12.0, a = float(i)*2.39996 + h2(gl_FragCoord.xy)*6.28; vec2 d = vec2(cos(a), sin(a))*px*k*9.0*(0.15 + 0.85*t); float w1 = textureLod(tD, uv + d, 0.0).r, w2 = textureLod(tD, uv - d, 0.0).r; if (w1 > 0.99999 || w2 > 0.99999) continue;
      float dz = (1.0/lin(w1) + 1.0/lin(w2) - 2.0/zC)*zC*zC/far1; occ += smoothstep(0.004, 0.05, dz)*(1.0 - smoothstep(0.18, 0.5, dz)); } occ /= 8.0; }   // how hollow the drawing is here; a plane, however steep, is not
  vec4 C = textureLod(tC, uv, 0.0); float y = clamp((uv.y - hor)/(1.0 - hor), 0.0, 1.0); vec3 sky = mix(bot, top, pow(y, 0.8));
  float cl = smoothstep(0.50, 0.72, fb(vec2(uv.x*asp*2.6 + 3.1, uv.y*4.2)))*cloud*smoothstep(0.02, 0.35, y); sky = mix(sky, vec3(1.0, 1.0, 1.0), cl*0.85);
  vec3 col = C.rgb + sky*bg*(1.0 - C.a); float al = max(bg, C.a);
  // glass keeps its own fine outline
  vec4 g0 = textureLod(tG, uv, 0.0); float gi = 0.0; for (int i=0;i<4;i++){ vec2 d = i == 0 ? vec2(1,0) : i == 1 ? vec2(0,1) : i == 2 ? vec2(-1,0) : vec2(0,-1); vec4 g1 = textureLod(tG, uv + d*px*k*0.5, 0.0); if (abs(g1.b - g0.b) > 0.002) gi = 1.0; }
  col *= 1.0 - 0.34*occ*(1.0 - ink);
  vec3 lc = col*0.30 + vec3(0.075, 0.05, 0.10);
  float I = max(ink*0.86, gi*0.5); if (al > 0.02 || ink > 0.0) col = mix(col, lc, I); al = max(al, ink*0.86);
  gl_FragColor = vec4(col/max(al, 1e-3)*al, al); }`;
  const SKY = {day:['#6db3ea', '#d9eefb'], dusk:['#3f4c86', '#f3b98a'], night:['#141d3f', '#3a4d80'], snow:['#3f86cf', '#cfe6f8'], hot:['#ee6a35', '#ffd79a'], indoor:['#f3e7d2', '#efe0c6']};
  function mat(p, env){
    const key = [p.c, p.s, p.pat, p.c2, p.ps, p.op, !!p.open].join('|'); if (mats.has(key)) return mats.get(key);
    const S = SURF[p.s] || SURF.satin, glassy = S[3] > 0;
    const m = new T.ShaderMaterial({vertexShader:book ? BOOK.VS : VS, fragmentShader:book ? HEAD.split('20').join('9') + BOOK.WASH : FS,   // a painter's soft shadows need fewer looks
      uniforms:Object.assign({c:{value:new T.Vector3(...paintOf(p.c))}, c2:{value:new T.Vector3(...paintOf(p.c2 || p.c))}, surf:{value:new T.Vector4(S[0], S[1], S[2], S[3])}, lit:{value:S[4]}, skin:{value:p.s === 'skin' ? 1 : 0},
      pat:{value:PATTERN[p.pat] || 0}, ps:{value:p.ps || 1}, op:{value:p.op ?? 1}}, env), side:S[3] > 1.5 ? T.FrontSide : T.DoubleSide, transparent:glassy || !!p.open, depthWrite:!glassy});
    m.userData.glassy = glassy; mats.set(key, m); return m;
  }
  const nmats = new Map(), nmat = (id, ln) => { const k = id + '|' + ln; if (!nmats.has(k)) nmats.set(k, new T.ShaderMaterial({vertexShader:book ? BOOK.NVS : NVS, fragmentShader:book ? BOOK.NFS : NFS, uniforms:{oid:{value:id}, ln:{value:ln}}, side:T.DoubleSide})); return nmats.get(k); };
  const depthM = new T.MeshBasicMaterial({colorWrite:false, side:T.DoubleSide}), blank = new T.ShaderMaterial({vertexShader:NVS, fragmentShader:'void main(){ gl_FragColor = vec4(0.0); }', side:T.DoubleSide});
  const env = {L:{value:new T.Vector3()}, shadowM:{value:new T.Matrix4()}, tS:{value:null}, haze:{value:new T.Vector4(1, 1, 1, 0)}, hazeAt:{value:10}, hazeTo:{value:40}, bounce:{value:new T.Vector3(1, 0.9, 0.75)}, dim:{value:0}, recv:{value:1}, ctr:{value:new T.Vector3()}, rad:{value:1}};
  function init(renderer, style){
    R = renderer; book = style === 'book'; INKS = book ? BOOK.INK : PAINT; mats.clear(); nmats.clear(); const N = T.NearestFilter, dt = () => { const d = new T.DepthTexture(1, 1); d.type = T.UnsignedIntType; return d; };
    rtC = new T.WebGLRenderTarget(1, 1, {minFilter:N, magFilter:N}); rtN = new T.WebGLRenderTarget(1, 1, {minFilter:N, magFilter:N, depthTexture:dt()}); rtG = new T.WebGLRenderTarget(1, 1, {minFilter:N, magFilter:N}); rtO = new T.WebGLRenderTarget(1, 1, {depthBuffer:false});
    rtS = new T.WebGLRenderTarget(1536, 1536, {minFilter:N, magFilter:N, depthTexture:new T.DepthTexture(1536, 1536)}); rtS.depthTexture.type = T.UnsignedIntType; env.tS.value = rtS.depthTexture;
    comp = new T.ShaderMaterial({vertexShader:'void main(){ gl_Position = vec4(position.xy, 0.0, 1.0); }', fragmentShader:book ? BOOK.PEN : CFS, depthTest:false, depthWrite:false, blending:T.NoBlending,
      uniforms:{tC:{value:rtC.texture}, tN:{value:rtN.texture}, tD:{value:rtN.depthTexture}, tG:{value:rtG.texture}, px:{value:new T.Vector2()}, k:{value:1}, near:{value:0.1}, far:{value:100}, unit:{value:1}, top:{value:new T.Vector3()}, bot:{value:new T.Vector3()}, bg:{value:0}, cloud:{value:0}, hor:{value:0.4}, asp:{value:1}, pen:{value:1}}});
    quadS = new T.Scene(); quadC = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1); const q = new T.Mesh(new T.PlaneGeometry(2, 2), comp); q.frustumCulled = false; quadS.add(q); scam = new T.OrthographicCamera(-1, 1, 1, -1, 0.1, 10);
    if (book){   // what stands on the ground, seen from straight below it, for the soft wash underneath
      rtF = new T.WebGLRenderTarget(384, 384, {minFilter:N, magFilter:N, depthTexture:new T.DepthTexture(384, 384)}); rtF.depthTexture.type = T.UnsignedIntType; fcam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
      groundM = new T.ShaderMaterial({vertexShader:'varying vec3 vW; varying vec3 vP; void main(){ vec4 w = modelMatrix*vec4(position, 1.0); vW = w.xyz; vP = position; gl_Position = projectionMatrix*viewMatrix*w; }', fragmentShader:BOOK.GROUND, transparent:true, depthWrite:false, side:T.DoubleSide,
        uniforms:{tF:{value:rtF.depthTexture}, footM:{value:new T.Matrix4()}, c:{value:new T.Vector3(1, 1, 1)}, rad:env.rad, kind:{value:0}, dark:{value:0.42}, reach:{value:14}}});
      const gg = new T.CircleGeometry(1, 48); gg.rotateX(-Math.PI/2); ground = new T.Mesh(gg, groundM); ground.frustumCulled = false; ground.renderOrder = -1; }
    // the shaders are prepared in the background first, so that painting never holds the page up
    const sc = new T.Scene(), g = new T.PlaneGeometry(0.1, 0.1), c = new T.PerspectiveCamera(), add = m => { const o = new T.Mesh(g, m); o.frustumCulled = false; sc.add(o); };
    add(mat({c:'red', s:'satin'}, env)); add(mat({c:'red', s:'glass'}, env)); add(mat({c:'red', s:'smoke'}, env)); add(nmat(0, 1)); add(blank); add(depthM); add(comp); if (book) add(groundM); t0 = performance.now();
    const old = R.getRenderTarget(); try { R.setRenderTarget(rtC); prep = [sc, [...R.compile(sc, c)].map(m => R.properties.get(m).currentProgram)]; } catch (e) { prep = [sc, []]; } finally { R.setRenderTarget(old); }
  }
  /* the view several small pictures share. like "strip": one view round all the frames, so that only what changes moves;
     "row": one scale and one ground line for all, each thing in the middle of its own frame; "apart": the ground line only */
  function views(groups, o, like){
    const v = new T.Vector3(), az = (o.turn ?? -30)*D2R, el = (o.tilt ?? 15)*D2R, dir = new T.Vector3(Math.cos(el)*Math.sin(az), Math.sin(el), Math.cos(el)*Math.cos(az)), right = new T.Vector3(Math.cos(az), 0, -Math.sin(az)), up = dir.clone().cross(right);
    const ty = Math.tan((o.fov ?? 24)/2*D2R), tx = ty*o.w/o.h, pad = o.fit ?? 0.9, S = groups.map(g => { const pts = [], box = new T.Box3(); g.updateMatrixWorld(true);
      g.traverse(m => { if (!m.isMesh || m.userData.p.back) return; const a = m.geometry.attributes.position, st = Math.max(1, Math.floor(a.count/90)); for (let i=0;i<a.count;i+=st){ v.fromBufferAttribute(a, i).applyMatrix4(m.matrixWorld); pts.push(v.clone()); box.expandByPoint(v); } });
      if (!pts.length){ pts.push(new T.Vector3()); box.expandByPoint(pts[0]); } return {pts, box}; });
    const all = like === 'strip' ? [S.reduce((a, b) => ({pts:a.pts.concat(b.pts), box:a.box.clone().union(b.box)}))] : S, rad = Math.max(1e-3, ...all.map(q => q.box.getSize(v).length()/2));
    // each thing seen from its own ground point (where it stands, under its middle): a is how far the view moves aside, h how high it looks
    const G = all.map(q => { const c = q.box.getCenter(new T.Vector3()); return {pts:q.pts, box:q.box, c, g:new T.Vector3(c.x, 0, c.z), a:0, h:c.y, d:rad/ty*1.2}; });
    for (let it=0;it<24;it++){
      G.forEach(q => { const E = q.g.clone().addScaledVector(right, q.a).addScaledVector(up, q.h).addScaledVector(dir, q.d); q.x0 = q.y0 = 1e9; q.x1 = q.y1 = -1e9;
        q.pts.forEach(p => { const e = p.clone().sub(E), z = Math.max(1e-3, -e.dot(dir)), x = e.dot(right)/z/tx, y = e.dot(up)/z/ty; q.x0 = Math.min(q.x0, x); q.x1 = Math.max(q.x1, x); q.y0 = Math.min(q.y0, y); q.y1 = Math.max(q.y1, y); }); });
      const lo = Math.min(...G.map(q => q.y0)), hi = Math.max(...G.map(q => q.y1)), k = Math.max((hi - lo)/2, ...G.map(q => (q.x1 - q.x0)/2))/pad;
      G.forEach(q => { q.a += (q.x0 + q.x1)/2*tx*q.d*0.9; if (like === 'apart'){ q.h += (q.y0 + pad)*ty*q.d*0.9; q.d *= Math.pow(Math.max((q.x1 - q.x0)/2, (q.y1 - q.y0)/2)/pad, 0.85); } else { q.h += (lo + hi)/2*ty*q.d*0.9; q.d *= Math.pow(k, 0.85); } }); }
    const z = o.zoom || 1, s = o.shift || [0, 0], out = G.map(q => { const dist = q.d/z; return {tgt:q.g.clone().addScaledVector(right, q.a - s[0]*tx*dist).addScaledVector(up, q.h - s[1]*ty*dist), dist, C:q.c, rad:like === 'apart' ? Math.max(1e-3, q.box.getSize(v).length()/2) : rad, y0:q.box.min.y, fill:[(q.x1 - q.x0)/2, (q.y1 - q.y0)/2]}; });
    return groups.map((_, i) => out[Math.min(i, out.length - 1)]);
  }
  // paint a group of props into a canvas; o: w, h (page px), turn, tilt, fov, sky, dim, haze, fit (0..1 of the frame), shift
  function paint(group, canvas, o){
    const keep = o.keep || 3, k = keep*2, w = Math.round(o.w*keep)*2, h = Math.round(o.h*keep)*2;   // drawn at twice the size it is kept in
    [rtC, rtN, rtG, rtO].forEach(t => { if (t.width !== w || t.height !== h) t.setSize(w, h); });
    const sc = new T.Scene(); sc.add(group); sc.updateMatrixWorld(true);
    const solid = [], clear = [], pts = []; let n = 0; const names = new Map(), box = new T.Box3(), v = new T.Vector3();
    group.traverse(m => { if (!m.isMesh) return; const p = m.userData.p, id = p.id !== undefined ? (names.has(p.id) ? names.get(p.id) : names.set(p.id, ++n).get(p.id)) : ++n; m.userData.oid = ((id*37) % 251 + 1)/255;
      m.material = mat(p, env); (m.material.userData.glassy ? clear : solid).push(m);
      if (!p.back){ const a = m.geometry.attributes.position, st = Math.max(1, Math.floor(a.count/90)); for (let i=0;i<a.count;i+=st){ v.fromBufferAttribute(a, i).applyMatrix4(m.matrixWorld); if (v.y < (o.above ?? -1e9)) continue; pts.push(v.clone()); box.expandByPoint(v); } } });
    if (!pts.length) pts.push(new T.Vector3()), box.expandByPoint(pts[0]);
    const C = box.getCenter(new T.Vector3()), rad = o.view ? o.view.rad : Math.max(1e-3, box.getSize(v).length()/2); if (o.view) C.copy(o.view.C);
    const az = (o.turn ?? -30)*D2R, el = (o.tilt ?? 15)*D2R, dir = new T.Vector3(Math.cos(el)*Math.sin(az), Math.sin(el), Math.cos(el)*Math.cos(az));
    const cam = new T.PerspectiveCamera(o.fov ?? 24, w/h, 0.01, 100), tgt = C.clone(); let dist = rad/Math.tan(cam.fov/2*D2R)*1.2;
    const right = new T.Vector3(Math.cos(az), 0, -Math.sin(az)), up = dir.clone().cross(right), ty = Math.tan(cam.fov/2*D2R), tx = ty*w/h, pad = o.fit ?? 0.9;
    if (o.view){ tgt.copy(o.view.tgt); dist = o.view.dist; }
    else for (let it=0;it<14;it++){ let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; const E = tgt.clone().addScaledVector(dir, dist);
      pts.forEach(q => { const e = q.clone().sub(E), z = Math.max(1e-3, -e.dot(dir)), x = e.dot(right)/z/tx, y = e.dot(up)/z/ty; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); });
      tgt.addScaledVector(right, (x0 + x1)/2*tx*dist*0.9).addScaledVector(up, (y0 + y1)/2*ty*dist*0.9); dist *= Math.pow(Math.max((x1 - x0)/2, (y1 - y0)/2)/pad, 0.85); }
    dist /= (o.zoom || 1); if (o.shift) tgt.addScaledVector(right, -o.shift[0]*tx*dist).addScaledVector(up, -o.shift[1]*ty*dist);
    cam.position.copy(tgt).addScaledVector(dir, dist); cam.up.set(0, 1, 0); cam.lookAt(tgt); cam.near = Math.max(dist*0.04, dist - rad*4); cam.far = dist + (o.deep ? Math.max(rad*60, 600) : Math.max(rad*30, 12)); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    // the light comes from the upper left, over the viewer's shoulder, whichever way the scene is turned
    const Lw = new T.Vector3(-0.62, 1.0, 0.62).normalize().applyAxisAngle(new T.Vector3(0, 1, 0), az); scam.left = scam.bottom = -rad*1.35; scam.right = scam.top = rad*1.35; scam.near = 0.01*rad; scam.far = rad*8; scam.position.copy(C).addScaledVector(Lw, rad*4); scam.up.set(0, 1, 0); scam.lookAt(C); scam.updateProjectionMatrix(); scam.updateMatrixWorld();
    env.ctr.value.copy(C); env.rad.value = rad; env.shadowM.value.multiplyMatrices(scam.projectionMatrix, scam.matrixWorldInverse); env.L.value.copy(Lw).transformDirection(cam.matrixWorldInverse);
    const S = SKY[o.sky] || SKY.day; env.dim.value = o.dim || 0; env.haze.value.set(...paintOf(S[1]), o.haze ?? 0); env.hazeAt.value = dist + rad*(o.hazeAt ?? 2); env.hazeTo.value = dist + rad*(o.hazeTo ?? 14); env.bounce.value.set(...paintOf(o.bounce || '#ffe6bf'));
    const spot = q => { const v = new T.Vector3(...q).project(cam); return [(v.x*0.5 + 0.5)*o.w, (0.5 - v.y*0.5)*o.h]; };   // where a point of the scene lies in the picture, page px
    const old = {t:R.getRenderTarget(), ac:R.autoClear, cc:new T.Color(), ca:R.getClearAlpha(), lc:R.localClippingEnabled}; R.getClearColor(old.cc);
    const pass = (rt, pick, c) => { sc.traverse(m => { if (m.isMesh) m.visible = false; }); pick(); R.setRenderTarget(rt); R.autoClear = false; R.setClearColor(0x000000, 0); R.clear(); R.render(sc, c); };
    try {
      R.localClippingEnabled = false;
      const swap = (list, f) => list.forEach(m => { m.visible = true; m.material = f(m); });
      pass(rtS, () => swap(solid.filter(m => !m.userData.p.noShadow && !m.userData.p.back), () => depthM), scam);
      if (book && o.ground !== 'none'){ const y0 = o.view ? o.view.y0 : box.min.y, H = rad*2.2; fcam.left = fcam.bottom = -rad*1.4; fcam.right = fcam.top = rad*1.4; fcam.near = 0; fcam.far = H; fcam.position.set(C.x, y0 + H, C.z); fcam.up.set(0, 0, -1); fcam.lookAt(C.x, y0, C.z); fcam.updateProjectionMatrix(); fcam.updateMatrixWorld();
        pass(rtF, () => swap(solid.filter(m => !m.userData.p.noShadow && !m.userData.p.back), () => depthM), fcam); groundM.uniforms.footM.value.multiplyMatrices(fcam.projectionMatrix, fcam.matrixWorldInverse);
        const G = o.patch; ground.position.set(C.x, y0 - rad*0.002, C.z); if (G){ ground.scale.set(G.size[0], 1, G.size[1]); if (G.at) ground.position.set(G.at[0], y0 - rad*0.002, G.at[1]); groundM.uniforms.c.value.set(...paintOf(G.color)); } else ground.scale.setScalar(rad*1.35);
        groundM.uniforms.kind.value = G ? (G.water ? 2 : 1) : 0; groundM.uniforms.reach.value = o.contact ?? 14; groundM.uniforms.dark.value = o.shade ?? 0.42; ground.updateMatrixWorld(true); }
      pass(rtN, () => swap(solid, m => nmat(m.userData.oid, m.userData.p.line)), cam);
      pass(rtG, () => { swap(solid, () => blank); swap(clear.filter(m => m.material.userData.glassy && m.material.uniforms.surf.value.w < 1.5), m => nmat(m.userData.oid, 1)); }, cam);
      [...solid, ...clear].forEach(m => { m.material = mat(m.userData.p, env); });
      if (book && o.ground !== 'none') sc.add(ground);
      pass(rtC, () => { [...solid, ...clear].forEach(m => { m.visible = true; }); if (ground) ground.visible = true; }, cam); if (ground) sc.remove(ground);
      const U = comp.uniforms; U.px.value.set(1/w, 1/h); U.k.value = k*0.9; U.near.value = cam.near; U.far.value = cam.far; U.unit.value = rad; U.top.value.set(...paintOf(S[0])); U.bot.value.set(...paintOf(S[1])); U.bg.value = o.bg ?? 0; U.cloud.value = o.clouds ?? 0; U.asp.value = w/h; U.pen.value = o.pen ?? 1;
      // the horizon on the picture: where the sky's light band sits
      const hz = new T.Vector3(cam.position.x - dir.x*1e4, cam.position.y, cam.position.z - dir.z*1e4).project(cam); U.hor.value = clamp(hz.y*0.5 + 0.5, -0.2, 0.9);
      R.setRenderTarget(rtO); R.clear(); R.render(quadS, quadC);
      const buf = new Uint8Array(w*h*4), show = () => {
        if ((o.bg ?? 0) < 1) for (let i=0;i<buf.length;i+=4){ const al = buf[i+3]; if (al && al < 255){ const f = 255/al; buf[i] = Math.min(255, buf[i]*f); buf[i+1] = Math.min(255, buf[i+1]*f); buf[i+2] = Math.min(255, buf[i+2]*f); } }
        const big = document.createElement('canvas'); big.width = w; big.height = h; big.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(buf.buffer), w, h), 0, 0);
        canvas.width = w/2; canvas.height = h/2; const g = canvas.getContext('2d'); g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high'; g.setTransform(1, 0, 0, -1, 0, h/2); g.drawImage(big, 0, 0, w/2, h/2);   // the graphics card's rows run from the bottom up
        if (o.shown) o.shown(); };
      // the finished picture is fetched without holding the page up; a check that cannot wait asks for it at once
      if (o.sync || !R.readRenderTargetPixelsAsync){ R.readRenderTargetPixels(rtO, 0, 0, w, h, buf); show(); } else { R.readRenderTargetPixelsAsync(rtO, 0, 0, w, h, buf).then(show, e => { if (o.failed) o.failed(e); }); const gl = R.getContext(); gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null); }   // three leaves its buffer bound while it waits, and every other read of pixels would fail
    } finally { R.setRenderTarget(old.t); R.autoClear = old.ac; R.setClearColor(old.cc, old.ca); R.localClippingEnabled = old.lc; group.traverse(m => { if (m.isMesh) m.geometry.dispose(); }); }
    return spot;
  }
  return {init, paint, views, isBook:() => book, ready:() => !!prep && (prep[1].every(p => !p || !p.isReady || p.isReady()) || performance.now() - t0 > 3000)};
})();
