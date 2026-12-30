/* ---------------- screen-space ink and contact shadow ----------------
   A second, cheap render writes each surface's view normal and an id (every blade its own) with depth. A full-
   screen pass then inks where depth, normal or id break, heavier at silhouettes and where one form passes in
   front of another, and darkens where nearer geometry crowds round a point. */
const SS = (function(){
  const I = LOOK.ink.screen;
  const NVS = `
#include <common>
#include <clipping_planes_pars_vertex>
uniform float oid; varying vec3 vN; flat varying float vId; varying vec3 vP; varying vec3 vSee;
void main(){
  vec4 p = vec4(position, 1.0); vec3 n = normal; float id = oid; vP = position;
  #ifdef USE_INSTANCING
  p = instanceMatrix * p; n = mat3(instanceMatrix) * n; id += float(gl_InstanceID)*0.3819;
  #endif
  vec4 mvPosition = modelViewMatrix * p;
  vN = normalize(normalMatrix * n); vId = id; vSee = -mvPosition.xyz;
  gl_Position = projectionMatrix * mvPosition;
  #include <clipping_planes_vertex>
}`;
  // what is drawn here is read by the pen (CFS): r, g the normal (it looks at the reader, so its depth follows), b what the line has
  // to know: 0.5 for a cut face, and below that how the piece stands in the step (0 outside it, 0.245 none, 0.49 lit; one of many alike, a blade in its row, 0.37: heavier lines would run together there); a the piece
  const NFS = `
uniform float stand;
#include <clipping_planes_pars_fragment>
varying vec3 vN; flat varying float vId; /* flat: worked out anew at every point, one number would come out as two, and draw lines over plain faces */ varying vec3 vP; varying vec3 vSee;
#ifdef BORE
uniform vec4 bore[BORE];
#endif
#ifdef WIN_N
${WIN_GLSL}
#endif
#ifdef VOIDS
uniform vec4 voidA[VOIDS]; uniform vec4 voidB[VOIDS];${VOID_GLSL}
#endif
#ifdef HOLED${HOLED_GLSL}
#endif${THROUGH_CUT}void main(){
  #include <clipping_planes_fragment>
  #ifdef BACKED
  bool front = !gl_FrontFacing;
  #else
  bool front = gl_FrontFacing;
  #endif
  #ifdef VOIDS
  if (inVoid(vP)) discard;
  #endif
  #ifdef HOLED
  if (inHole(vP)) discard;
  #endif
  #ifdef BORE
  for (int i=0; i<BORE; i++){ float sb = sin(bore[i].x), cb = cos(bore[i].x), tb = vP.x*cb - vP.z*sb; if (vP.x*sb + vP.z*cb > bore[i].w && tb*tb + (vP.y - bore[i].y)*(vP.y - bore[i].y) < bore[i].z*bore[i].z) discard; }
  #endif
  vec3 n = normalize(vN); if (!front) n = -n; float id = vId;
  #ifdef WIN_N
  if (winO.x > 0.002){ float wq = winQ(vP, 2.0*winO.z); if (wq < 0.0) discard; float wd = wq > 0.5 ? 1e6 : winD(vP); if (wd < 0.0) discard; if (wd < winO.z) id += 0.23; }      // an ink line where the pale edge meets the paint
  #endif
  #ifdef FILLED
  bool filled = !front && throughCut();
  #ifdef RIM
  filled = filled && abs(dot(normalize(vN), normalize(vSee))) > RIM;
  #endif
  if (filled){
  #ifdef BUMPY
  n = vec3(0.04, 0.0, 1.0);
  #else
  n = vec3(0.0, 0.0, 1.0);
  #endif
  id += 0.37; }
  #endif
  #ifdef CUT_FACE
  float cutFace = 0.5;
  #elif defined(FILLED)
  float cutFace = filled ? 0.5 : 0.0;
  #else
  float cutFace = 0.0;
  #endif
  gl_FragColor = vec4(n.xy*0.5 + 0.5, cutFace + 0.245 + 0.245*stand, fract(id));
}`;
  const CFS = `
uniform sampler2D tN; uniform sampler2D tD; uniform vec2 px; uniform float near; uniform float far; uniform float k;
uniform vec3 inkC; uniform vec4 P; uniform float stepOn;${ifWhite(` uniform float sheet;   // how far the parts outside the step have turned white`)}
float lin(float d){ return near*far/(far - d*(far - near)); }
vec3 normalOf(vec4 t){ vec2 q = t.xy*2.0 - 1.0; return vec3(q, sqrt(max(0.0, 1.0 - dot(q, q)))); }
float other(vec2 at, float id){ return step(0.002, abs(texture2D(tN, at).a - id)); }
float standOf(vec4 t){ return (t.b - 0.5*step(0.496, t.b))/0.245 - 1.0; }
void main(){
  vec2 vUv = gl_FragCoord.xy*px;
  vec2 o = px*k;
  float dC = texture2D(tD, vUv).r; bool bg = dC > 0.99999;
  vec4 nC = texture2D(tN, vUv); float zC = lin(dC);
  float sil = 0.0, ovl = 0.0, cre = 0.0, idE = 0.0;
  for (int i=0; i<8; i++){
    float a = float(i)*0.7853982; vec2 dd = vec2(cos(a), sin(a));
    float d1 = texture2D(tD, vUv + dd*o*${I.silR.toFixed(3)}).r;
    if ((d1 > 0.99999) != bg) sil += bg ? ${I.silOut.toFixed(3)} : ${I.silIn.toFixed(3)};
  }
${ifWhite(`  // white against white paper: the outer edge gets a whole pen line, just inside the shape
  if (!bg && sheet > 0.0){ float firm = 0.0; for (int i=0; i<8; i++){ float a = float(i)*0.7853982; if (texture2D(tD, vUv + vec2(cos(a), sin(a))*o).r > 0.99999) firm += 0.4; } sil = mix(sil, max(sil, firm), sheet); }
`)}  // a cut face is pale too: against the paper it gets the same line
  if (!bg && nC.b > 0.496){ float firm = 0.0; for (int i=0; i<8; i++){ float a = float(i)*0.7853982; if (texture2D(tD, vUv + vec2(cos(a), sin(a))*o*1.5).r > 0.99999) firm += 0.4; } sil = mix(sil, max(sil, firm), ${I.cutEdge.toFixed(2)}); }
  if (!bg){
    vec2 ax[4]; ax[0] = vec2(1.0, 0.0); ax[1] = vec2(0.0, 1.0); ax[2] = vec2(0.7071, 0.7071); ax[3] = vec2(0.7071, -0.7071);
    for (int i=0; i<4; i++){
      vec2 dd = ax[i]*o;
      float da = texture2D(tD, vUv + dd).r, db = texture2D(tD, vUv - dd).r;
      if (da > 0.99999 || db > 0.99999) continue;
      float za = lin(da), zb = lin(db);
      vec4 na = texture2D(tN, vUv + dd), nb = texture2D(tN, vUv - dd);
      // (the cut face of a blended body is flat, whatever lies behind it: its depth is that of the far side, and says nothing. r: BUMPY, above)
      if (nC.b > 0.496 && na.b > 0.496 && nb.b > 0.496 && min(nC.r, min(na.r, nb.r)) > 0.51 && abs(na.a - nC.a) + abs(nb.a - nC.a) < 0.003) continue;
      ovl = max(ovl, smoothstep(0.12, 0.45, abs(za + zb - 2.0*zC)));
      cre = max(cre, smoothstep(0.18, 0.5, 1.0 - dot(normalOf(na), normalOf(nb))));
      idE = max(idE, 0.5*other(vUv + dd*0.7, nC.a) + 0.5*other(vUv + dd*1.3, nC.a));
      idE = max(idE, 0.5*other(vUv - dd*0.7, nC.a) + 0.5*other(vUv - dd*1.3, nC.a));      // (in two steps: a line then moves softly from one point of the canvas to the next)
    }
  }
  float ink = max(min(1.0, sil), max(ovl, max(cre*P.w, idE*0.8)));
  // in a step: grey lines on what stands outside it, and a heavier line round what it is about: it grows outward, so that a thin thing keeps its colour
  float mine = bg ? 0.0 : standOf(nC); ink *= mix(1.0, ${(WHITE ? I.restWhite : I.rest).toFixed(2)}, clamp(-mine, 0.0, 1.0));
  if (stepOn > 0.0 && mine <= 0.02){ float heavy = 0.0; for (int i=0; i<8; i++){ float a = float(i)*0.7853982; vec2 at = vUv + vec2(cos(a), sin(a))*o*${I.lit.toFixed(2)};
    float other = texture2D(tD, at).r > 0.99999 ? 0.0 : standOf(texture2D(tN, at)); heavy = max(heavy, 2.0*other - 1.0); } ink = max(ink, heavy); }
  float occ = 0.0;
  if (!bg){
    for (int i=0; i<12; i++){
      float t = (float(i) + 0.5)/12.0, a = float(i)*2.3999632;
      vec2 uv2 = vUv + vec2(cos(a), sin(a))*o*P.z*(0.2 + 0.8*t);
      float d2 = texture2D(tD, uv2).r; if (d2 > 0.99999) continue;
      float dz = zC - lin(d2);
      occ += smoothstep(0.05, 0.8, dz)*(1.0 - smoothstep(3.0, 7.0, dz));
    }
    occ /= 12.0;
  }
  float a = max(ink*P.x, occ*P.y*(1.0 - ink));
  gl_FragColor = vec4(inkC, a);
  #include <colorspace_fragment>
}`;
  const rt = new T.WebGLRenderTarget(1, 1, {depthTexture:new T.DepthTexture(1, 1), magFilter:T.NearestFilter, minFilter:T.NearestFilter});
  rt.depthTexture.type = T.UnsignedIntType;
  const comp = new T.ShaderMaterial({uniforms:{tN:{value:rt.texture}, tD:{value:rt.depthTexture}, px:{value:new T.Vector2(1, 1)},
      near:{value:camera.near}, far:{value:camera.far}, k:{value:1}, inkC:{value:new T.Color(I.col)}, P:{value:new T.Vector4(I.ink, I.shadow, I.radius, I.crease)}, stepOn:{value:0}},
    vertexShader:'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }', fragmentShader:CFS,
    transparent:true, depthTest:false, depthWrite:false});
  if (WHITE) comp.uniforms.sheet = {value:0};
  const quadScene = new T.Scene(), quadCam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const quad = new T.Mesh(new T.PlaneGeometry(2, 2), comp); quad.frustumCulled = false; quadScene.add(quad);
  let oid = 0;
  function nmat(o){
    if (!o.userData.nmat){
      const m0 = Array.isArray(o.material) ? o.material[0] : o.material, clip = !!(m0 && m0.clippingPlanes && m0.clippingPlanes.length);
      const m = new T.ShaderMaterial({uniforms:{oid:{value:(++oid*0.1372549) % 1}, stand:{value:0}}, vertexShader:NVS, fragmentShader:NFS, clipping:clip, side:m0 ? m0.side : T.FrontSide, polygonOffset:!!(m0 && m0.polygonOffset), polygonOffsetFactor:0, polygonOffsetUnits:1});      // (never by the slope: the lines are read from this depth)
      if (clip){ m.clippingPlanes = m0.clippingPlanes; m.clipIntersection = m0.clipIntersection; }
      if (m0 && m0.userData.bores){ m.defines = {BORE:m0.userData.bores.length}; m.uniforms.bore = m0.uniforms.bore; } if (m0 && m0.userData.filled) m.defines = Object.assign({FILLED:''}, m.defines); if (m0 && m0.defines && 'BACKED' in m0.defines) m.defines.BACKED = ''; if (m0 && m0.userData.bumpy) m.defines.BUMPY = ''; if (m0 && m0.defines && m0.defines.RIM) m.defines.RIM = m0.defines.RIM;
      if (m0 && m0.userData.holed){ m.defines = Object.assign({HOLED:m0.userData.holed.length}, m.defines); Object.assign(m.uniforms, holeUniforms(m0.userData.holed)); }
      if (m0 && m0.userData.windows){ m.defines = {WIN_N:m0.defines.WIN_N, WIN_C:m0.defines.WIN_C}; ['winP', 'winI', 'winB', 'winO', 'winT', 'winM'].forEach(k => { m.uniforms[k] = m0.uniforms[k]; }); }
      if (m0 && m0.userData.voids){ m.defines = {VOIDS:m0.userData.voids.A.length}; m.uniforms.voidA = {value:m0.userData.voids.A}; m.uniforms.voidB = {value:m0.userData.voids.B}; m.side = T.DoubleSide; }
      if (m0 && m0.userData.cutFace) m.defines = Object.assign({CUT_FACE:''}, m.defines);
      o.userData.nmat = m;
    }
    return o.userData.nmat;
  }
  function solidNow(o){
    if (o.userData.noInk) return false;
    const m0 = Array.isArray(o.material) ? o.material[0] : o.material;
    if (!m0 || m0.visible === false) return false;
    if ((m0.opacity ?? 1) < 0.98) return false;
    return !(m0.transparent && !m0.depthWrite);
  }
  const swapped = [], hidden = [], sz = new T.Vector2();
  function normals(cam, plain){
    swapped.length = 0; hidden.length = 0;
    scene.traverse(o => {
      if (!o.visible || o === scene) return;
      if ((o.isMesh) && solidNow(o)){ swapped.push(o, o.material); const n = nmat(o), p = plain ? null : parts[o.userData.part], s = p ? p.s || 0 : 0; n.uniforms.stand.value = s > 0 && o.isInstancedMesh ? s/2 : s; o.material = n; }
      else if (o.isMesh || o.isLine || o.isLineSegments || o.isPoints){ hidden.push(o); o.visible = false; }
    });
    try { renderer.setRenderTarget(rt); renderer.setClearColor(0x000000, 0); renderer.clear(); renderer.render(scene, cam); }
    finally {
      for (let i=0;i<swapped.length;i+=2) swapped[i].material = swapped[i+1];
      hidden.forEach(o => { o.visible = true; });
      renderer.setRenderTarget(null);
    }
  }
  function composite(cam){
    comp.uniforms.px.value.set(1/sz.x, 1/sz.y); comp.uniforms.k.value = PXR.value;
    comp.uniforms.near.value = cam.near; comp.uniforms.far.value = cam.far;
    const ac = renderer.autoClear; renderer.autoClear = false; renderer.render(quadScene, quadCam); renderer.autoClear = ac;
  }
  // the part of the page that ink can fall on: a frame round every solid just drawn, in px of the canvas, or null for all of it.
  // The ink pass reads some twenty places for each pixel, and most of the canvas is blank paper
  const box = new T.Box3(), one = new T.Box3(), pvm = new T.Matrix4(), at = new T.Matrix4(), cn = new T.Vector4(), INKED = 12;
  function boxOf(o){
    const g = o.geometry, im = o.isInstancedMesh ? o.instanceMatrix : null, k = g.uuid + g.attributes.position.version + (im ? '/' + im.version + '/' + o.count : '');
    if (o.userData.boxKey !== k){
      o.userData.boxKey = k; box.setFromBufferAttribute(g.attributes.position);
      if (im){ const all = new T.Box3(); for (let i=0;i<o.count;i++){ o.getMatrixAt(i, at); all.union(one.copy(box).applyMatrix4(at)); } o.userData.box = all; } else o.userData.box = box.clone();
    }
    return o.userData.box;
  }
  function inkFrame(cam){
    let x0 = 1, x1 = -1, y0 = 1, y1 = -1; pvm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse);
    for (let i=0;i<swapped.length;i+=2){
      const o = swapped[i], b = boxOf(o); if (b.isEmpty()) continue; at.multiplyMatrices(pvm, o.matrixWorld);
      for (let j=0;j<8;j++){ cn.set(j & 1 ? b.max.x : b.min.x, j & 2 ? b.max.y : b.min.y, j & 4 ? b.max.z : b.min.z, 1).applyMatrix4(at); if (!(cn.w > 0.1)) return null;
        const x = cn.x/cn.w, y = cn.y/cn.w; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    }
    const l = Math.max(0, Math.floor((x0 + 1)/2*VR.w - INKED)), r = Math.min(VR.w, Math.ceil((x1 + 1)/2*VR.w + INKED)), t = Math.max(0, Math.floor((1 - y1)/2*VR.h - INKED)), d = Math.min(VR.h, Math.ceil((1 - y0)/2*VR.h + INKED));
    return r > l && d > t ? [l, t, r - l, d - t] : [0, 0, 1, 1];
  }
  return {
    frame:() => inkFrame(camera),
    render(){
      renderer.getDrawingBufferSize(sz);
      if (rt.width !== sz.x || rt.height !== sz.y) rt.setSize(sz.x, sz.y);
      normals(camera); comp.uniforms.stepOn.value = Math.max(...Object.values(parts).map(p => Math.abs(p.s || 0)));
      renderer.render(scene, camera);
      if (WHITE) comp.uniforms.sheet.value = Math.max(...Object.values(parts).map(p => p.w || 0));
      const f = inkFrame(camera);
      if (f){ renderer.setScissor(f[0], VR.h - f[1] - f[3], f[2], f[3]); renderer.setScissorTest(true); }
      composite(camera);
      if (f){ renderer.setScissorTest(false); renderer.setScissor(0, 0, VR.w, VR.h); }
    },
    region(cam, x, y, w, h, after){
      const pr = renderer.getPixelRatio(), gy = H - y - h;
      rt.scissor.set(Math.floor(x*pr), Math.floor(gy*pr), Math.ceil(w*pr), Math.ceil(h*pr)); rt.viewport.copy(rt.scissor); rt.scissorTest = true;
      renderer.setScissor(x, gy, w, h); renderer.setViewport(x, gy, w, h); renderer.setScissorTest(true);
      normals(cam, true); comp.uniforms.stepOn.value = 0;      // (a close-up shows its things alike)
      renderer.clear();
      const ac = renderer.autoClear; renderer.autoClear = false; renderer.render(scene, cam); renderer.autoClear = ac;
      if (WHITE) comp.uniforms.sheet.value = 0;   // a close-up is in full colour
      composite(cam);
      if (after) after(pr);
      rt.scissorTest = false; rt.scissor.set(0, 0, rt.width, rt.height); rt.viewport.set(0, 0, rt.width, rt.height);
      renderer.setScissorTest(false); renderer.setScissor(0, 0, W, H); renderer.setViewport(0, 0, W, H);
    }
  };
})();
function renderFrame(){ SS.render(); if (LENS) LENS.render(); }

/* ---------------- the magnifier ----------------
   A round close-up with a thin dark rule and a hairline to the spot it enlarges. Each step has one fixed view: its
   own camera and its own set of shapes (named in the data), drawn with the same metal and ink while everything
   else is hidden and no emphasis applies, so the hero's view, cut, spotlight or a picked part never change it.
   Air, gas and turning are drawn over it. It stays with the step and changes step through paper. */
const LENS = STEPS.every(S => S.lens) ? (function(){
  const L = LOOK.lens, r = L.r, box = {x:L.cx - r, y:L.cy - r, w:2*r, h:2*r}, LD = DATA.lens || {};
  const VIEWS = STEPS.map(S => S.lens);
  const lensEl = document.createElement('div'); lensEl.id = 'lens'; lensEl.className = 'abs'; lensEl.dataset.block = 'lens'; lensEl.setAttribute('aria-hidden', 'true');
  lensEl.style.cssText = 'left:'+box.x+'px;top:'+box.y+'px;width:'+box.w+'px;pointer-events:none';
  lensEl.innerHTML = '<svg width="'+box.w+'" height="'+box.h+'" viewBox="0 0 '+box.w+' '+box.h+'" style="display:block;overflow:visible">'
    + '<defs><clipPath id="lensClip"><circle cx="'+r+'" cy="'+r+'" r="'+(r - 1)+'"/></clipPath></defs><g clip-path="url(#lensClip)"><g id="lensMarks"></g></g>'
    + '<circle cx="'+r+'" cy="'+r+'" r="'+(r - 0.6)+'" fill="none" stroke="#2b2833" stroke-width="1.2"/></svg>'
    + '<p id="lensCap" style="margin:8px -16px 0;text-align:center;font-size:13px;line-height:1.3;color:#3a3a3a"></p>';
  stage.appendChild(lensEl);
  const cap = lensEl.querySelector('#lensCap'), marks = lensEl.querySelector('#lensMarks');
  const line = leaderLine('0.7'); let path = null;
  engine.updateMatrixWorld(true);
  const W3 = a => { const p = pointOf(a); return eWorld(p[0], p[1], p[2]*D2R); };
  function aimCam(c, v){
    const at = W3(v.at);
    c.fov = v.fov; c.position.copy(W3(v.eye)); c.up.set(0, 1, 0); c.lookAt(at);
    c.near = 0.5; c.far = c.position.distanceTo(at) + 32; c.updateProjectionMatrix(); c.updateMatrixWorld();
  }
  const cams = VIEWS.map(v => { const c = new T.PerspectiveCamera(v.fov, 1, 0.5, 400); aimCam(c, v); return c; });
  // a view whose subject goes far keeps it in the circle: the camera is shifted along with it, by what the build has worked out for each moment of the clock (track)
  function goAlong(vi){
    const v = VIEWS[vi], K = v.track, t = clamp(Q.play || 0, 0, 1); if (!K) return; let i = 1; while (i < K.length - 1 && K[i][0] < t) i++;
    const a = K[i-1], b = K[i], f = clamp((t - a[0])/((b[0] - a[0]) || 1), 0, 1), o = V3(...[0, 1, 2].map(j => a[1][j] + (b[1][j] - a[1][j])*f)).applyMatrix3(new T.Matrix3().setFromMatrix4(engine.matrixWorld)), c = cams[vi], at = W3(v.at);
    c.position.copy(W3(v.eye)).add(o); c.updateMatrixWorld(); at.project(c); marks.setAttribute('transform', 'translate('+(at.x*0.5*box.w).toFixed(1)+','+(-at.y*0.5*box.h).toFixed(1)+')');
  }
  // the shapes each view draws, made for the lens and hidden from the hero
  const kids = VIEWS.map(() => []);
  function own(o, parent, vi, follow){ o.visible = false; o.userData.lens = true; if (follow) o.userData.follow = follow; o.frustumCulled = false; parent.add(o); kids[vi].push(o); return o; }
  // the half section: through the axis, along the lens's half wedge; blades in front of it are cut by it
  const HALF = MECH ? MECH.half : L.half, mid = (HALF[0] + HALF[1])/2;
  const axisP = W3([0, 0, 0]), facing = W3([1, 0, mid]).sub(axisP).normalize();
  const HALF_PLANE = new T.Plane().setFromNormalAndCoplanarPoint(facing.clone().negate(), axisP);
  const clipMats = new Map();
  function clipMat(m){
    if (!clipMats.has(m)){
      const c = m.clone(); c.uniforms.pxr = PXR; c.clipping = true; c.clippingPlanes = [HALF_PLANE];
      if (hotMats.includes(m)){ c.uniforms.glow = m.uniforms.glow; }
      if (m.userData.turns) ['color', 'shade', 'spec'].forEach(k => { c.uniforms[k] = m.uniforms[k]; });
      clipMats.set(m, c);
    }
    return clipMats.get(m);
  }
  function ringOf(src, vi, clip){
    const m = new T.InstancedMesh(src.geometry, clip ? clipMat(src.material) : src.material, src.userData.angles.length); setAngles(m, src.userData.angles); m.userData.part = src.userData.part;
    return own(m, src.parent, vi);
  }
  // solids cut by the flat of a layer stay cut open in the close-up, whatever the cutaway control does to the big drawing
  const openMats = new Map(), FLAT = MECH ? [new T.Plane(), new T.Plane()] : null;
  if (FLAT){ const a0 = HALF[0]*D2R, a1 = HALF[1]*D2R; FLAT[0].set(new T.Vector3(-Math.cos(a0), 0, Math.sin(a0)), 0).applyMatrix4(engine.matrixWorld); FLAT[1].set(new T.Vector3(Math.cos(a1), 0, -Math.sin(a1)), 0).applyMatrix4(engine.matrixWorld); }
  function openMat(m){ if (!FLAT || Array.isArray(m) || !(m.clippingPlanes && m.clippingPlanes.length)) return m; if (!openMats.has(m)){ if (m.userData.clear){ m.userData.lensPlanes = FLAT; openMats.set(m, m); } else { const c = m.clone(); c.uniforms.pxr = PXR; c.uniforms.opacity = {value:1}; c.uniforms.quiet = {value:0}; if (WHITE) c.uniforms.white = {value:0}; c.clippingPlanes = FLAT; c.clipIntersection = true; c.userData = Object.assign({}, m.userData); c.color = c.uniforms.color.value; openMats.set(m, c); } } return openMats.get(m); }
  // vessels and folds on a wall: cut by the half section when their wall is, whole when it is whole
  const wallMats = new Map(), WEDGE = [new T.Plane(), new T.Plane()];
  { const a0 = HALF[0]*D2R, a1 = HALF[1]*D2R; WEDGE[0].set(new T.Vector3(-Math.cos(a0), 0, Math.sin(a0)), 0).applyMatrix4(engine.matrixWorld); WEDGE[1].set(new T.Vector3(Math.cos(a1), 0, -Math.sin(a1)), 0).applyMatrix4(engine.matrixWorld); }
  const LAID = {}, laid = layer => LAID[layer] || (LAID[layer] = (([a, b]) => [new T.Plane().set(new T.Vector3(-Math.cos(a), 0, Math.sin(a)), 0).applyMatrix4(engine.matrixWorld), new T.Plane().set(new T.Vector3(Math.cos(b), 0, -Math.sin(b)), 0).applyMatrix4(engine.matrixWorld)])(LAYER_BASE[layer]));      // a body is opened along its own cut
  function wallMat(m, cut, layer){ const k = m.uuid + !!cut; if (!wallMats.has(k)){ const c = m.clone(); c.uniforms.pxr = PXR; c.uniforms.opacity = {value:1}; c.uniforms.quiet = {value:0}; if (WHITE) c.uniforms.white = {value:0}; c.clipping = !!cut; c.clippingPlanes = !cut ? [] : layer ? laid(layer) : WEDGE; c.clipIntersection = !!cut; c.userData = Object.assign({}, m.userData); c.color = c.uniforms.color.value; Object.assign(c.uniforms, m.userData.shared || {}); wallMats.set(k, c); } return wallMats.get(k); }
  // a solid cut by a box of space is cut by the whole of it in the close-up
  const boxMats = new Map(), boxMat = (m, b) => { if (!boxMats.has(m)){ const c = m.clone(); c.uniforms.pxr = PXR; c.uniforms.opacity = {value:1}; c.uniforms.quiet = {value:0}; if (WHITE) c.uniforms.white = {value:0}; c.clippingPlanes = boxPlanes(CUT_BOX[b], 1).map(p => p.applyMatrix4(engine.matrixWorld)); c.clipIntersection = true; c.userData = Object.assign({}, m.userData); c.color = c.uniforms.color.value; Object.assign(c.uniforms, m.userData.shared || {}); boxMats.set(m, c); } return boxMats.get(m); };
  function copyOf(src, vi, cut){ const m = asIs(src, vi, cut); m.userData.stand = src.userData.stand; m.onBeforeRender = (r, s, c, g, q) => standOff(m, q); return m; }
  function asIs(src, vi, cut){ const m = new T.Mesh(src.geometry, src.userData.box ? boxMat(src.material, src.userData.box) : src.userData.wall ? wallMat(src.material, cut, src.userData.open) : openMat(src.material)); m.position.copy(src.position); m.quaternion.copy(src.quaternion); m.scale.copy(src.scale); m.userData.part = src.userData.part; if (src.userData.fine) m.userData.noInk = true; return own(m, src.parent, vi); }
  const capM = capMaterial(), lensCaps = {}, lensCap = look => lensCaps[capKey(look)] || (lensCaps[capKey(look)] = lookedCap(look));
  // the half section, brought to the pipe that grows out of this wall (as the big drawing's cut is)
  function wedgeFor(ports){ let w = HALF.slice(); ports.forEach(o => { const p = o.phi; if (p > w[0] + 1 && p < w[1] - 1){ if (p - w[0] < w[1] - p) w = [p, w[1]]; else w = [w[0], p]; } }); return w; }
  function portOf(S, vi, half){
    const w = wedgeFor([S.port]), c = half ? portCut(S.port, w[0]*D2R, w[1]*D2R) : null, g = portGeo(S.port, S.loop, c ? c[0] : 0, c ? c[1] : TAU), m = new T.Mesh(g.body, S.mesh.material); m.userData.part = S.id; own(m, engine, vi);
    if (c){ const f = new T.Mesh(g.face, lensCap(S.look)); f.userData.part = S.id; own(f, engine, vi); }
  }
  function shellOf(S, vi, wedge){
    if (wedge) wedge = wedgeFor(S.ports);
    const open = !!wedge, a0 = open ? wedge[0]*D2R : 0, a1 = open ? wedge[1]*D2R : 0;
    const phi0 = open ? a1 : 0, dphi = open ? TAU - (a1 - a0) : TAU;
    const m = new T.Mesh(revolveGeo(S.loops, phi0, dphi, Math.max(24, Math.ceil(S.segs*1.5*dphi/TAU)), S.matOf, S.frill), S.lensMats || S.mats); m.userData.part = S.id;
    own(m, engine, vi);
    let c = null; if (open){ c = new T.Mesh(S.capped(phi0, phi0 + dphi), S.look ? lensCap(S.look) : capM); c.userData.part = S.id; if (S.look && S.look.see){ c.userData.noInk = true; c.renderOrder = 2; } own(c, engine, vi); }
    if (S.copies) S.copies.push(() => { m.geometry.dispose(); m.geometry = revolveGeo(S.loops, phi0, dphi, Math.max(24, Math.ceil(S.segs*1.5*dphi/TAU)), S.matOf, S.frill); if (c){ c.geometry.dispose(); c.geometry = S.capped(phi0, phi0 + dphi); } });
    return m;
  }
  const flameGroups = new Map();
  function show(item, vi){
    const N = NAMED[item.use]; if (!N) return;
    const atOk = s => !item.at || item.at.some(a => Math.abs(a - s) < 0.02);
    N.rows.forEach(m => { if (atOk(m.userData.s)) ringOf(m, vi, !!item.clip); });
    N.shells.forEach(S => shellOf(S, vi, item.section ? HALF : null));
    (N.ports || []).forEach(S => portOf(S, vi, !!item.section));
    N.meshes.forEach(m => { if (!m.userData.gone) copyOf(m, vi, item.section); });
    N.arrays.forEach(A => { if (item.only && A.geoOf){ own(new T.Mesh(A.geoOf(item.only), A.material), A.mesh.parent, vi).userData.part = A.mesh.userData.part; }
      else if (A.geoOf) copyOf(A.mesh, vi); else { const m = new T.InstancedMesh(A.mesh.geometry, A.mesh.userData.wall ? wallMat(A.mesh.material, item.section) : A.mesh.material, A.mesh.count); m.instanceMatrix.copy(A.mesh.instanceMatrix); m.count = A.mesh.count; own(m, A.mesh.parent, vi); } });
    (N.live || []).forEach(src => { const m = new T.InstancedMesh(src.geometry, src.material, src.count); m.instanceMatrix = src.userData.lensMatrix || src.instanceMatrix;
      if (src.instanceColor) m.instanceColor = src.instanceColor; m.userData.part = src.userData.part; m.renderOrder = src.renderOrder; own(m, src.parent, vi); });
    N.glows.forEach(G => {
      const ks = item.only || G.ks;
      if (G.type === 'flame'){
        if (!flameGroups.has(G)){ const g = new T.Group(); g.position.copy(G.group.position); engine.add(g); flameGroups.set(G, g); }
        const g = flameGroups.get(G);
        const fo = own(new T.Mesh(G.ring(...G.sh.outer, ks), G.matO), g, vi, G.group);
        const fi = own(new T.Mesh(G.ring(...G.sh.inner, ks), G.matI), g, vi, G.group); fi.position.y = 0.05; fi.renderOrder = 1; fo.userData.noInk = fi.userData.noInk = true;
      } else if (G.type === 'aura'){ const a = own(new T.Mesh(G.mesh.geometry, G.m), G.mesh.parent, vi, G.mesh); a.renderOrder = 1; a.userData.noInk = true; }
      else { const sp = own(new T.Mesh(G.geo(ks), G.m), engine, vi, G.mesh); sp.renderOrder = 1; sp.userData.noInk = true; }
    });
  }
  VIEWS.forEach((v, vi) => (v.show || []).forEach(item => show(item, vi)));

  // marks drawn over the close-up: cold air blue, hot gas orange, turning red
  const SMOKE = ['#b9b5bf', '#5f5a66'], POWDER = ['#c9a27c', '#7a4a24'], COLD = ['#9cc3ec', '#2f6fbf'], HOT = ['#f0a35a', '#d2581f'], LIQ = ['#8fd3dd', '#1f8a9a'], TURN = '#b3261e', MARKED = {steam:['#c3cbd9', '#74819a'], 'blood-red':['#ee9a90', '#b92722'], 'blood-blue':['#9db3e4', '#3657a5'], light:['#f3cf6a', '#c98a00'], petrol:['#f2de8e', '#b8921a']};
  const lp = (vi, a) => { const p = W3(a).project(cams[vi]); return [(p.x*0.5 + 0.5)*box.w, (-p.y*0.5 + 0.5)*box.h]; };
  function flowPath(vi, pts, o){
    pts = pts.map(pointOf);
    const P = [], at3 = q => eLocal(q[0], q[1], q[2]*D2R); for (let i=0;i<pts.length-1;i++) for (let t=0;t<10;t++){ const A = pts[i], Bq = pts[i+1], u = t/10; if (o.straight){ const e = at3(A).lerp(at3(Bq), u); P.push(lp(vi, [Math.hypot(e.x, e.z), e.y, Math.atan2(e.x, e.z)/D2R])); } else P.push(lp(vi, [A[0] + (Bq[0]-A[0])*u, A[1] + (Bq[1]-A[1])*u, A[2] + (Bq[2]-A[2])*u])); }
    P.push(lp(vi, pts[pts.length-1]));
    const len = [0]; for (let i=1;i<P.length;i++) len.push(len[i-1] + Math.hypot(P[i][0]-P[i-1][0], P[i][1]-P[i-1][1]));
    const tot = len[len.length-1], pack = o.pack ?? 1, tab = [0];
    for (let i=1;i<P.length;i++){ const u = len[i]/tot, v = 1 + (pack - 1)*u; tab.push(tab[i-1] + (len[i]-len[i-1])/v); }
    const T1 = tab[tab.length-1];
    const at = f => { const t = f*T1; let i = 1; while (i < tab.length-1 && tab[i] < t) i++; const k = (t - tab[i-1])/((tab[i] - tab[i-1]) || 1); return [P[i-1][0] + (P[i][0]-P[i-1][0])*k, P[i-1][1] + (P[i][1]-P[i-1][1])*k, (len[i-1] + (len[i]-len[i-1])*k)/tot]; };
    return Object.assign({P, at, tot}, o);
  }
  function arcPath(vi, rr, s, a0, a1, spool){ const P = []; for (let i=0;i<=24;i++) P.push(lp(vi, [rr, s, a0 + (a1 - a0)*i/24])); return {P, spool, a0, a1, loop:Math.abs(a1 - a0) >= 359, at:ang => lp(vi, [rr, s, ang])}; }
  const MK = VIEWS.map(() => ({flows:[], turns:[]}));
  function buildMarks(){
    MK.forEach(m => { m.flows = []; m.turns = []; });
    VIEWS.forEach((v, vi) => (v.marks || []).forEach(mk => {
      if (mk.type === 'turn') MK[vi].turns.push(arcPath(vi, radius(mk.r, mk.s), mk.s, mk.from, mk.to, mk.spool));
      else MK[vi].flows.push(flowPath(vi, mk.points, {k:mk.kind === 'hot' ? 'hot' : mk.kind === 'liquid' ? 'liquid' : mk.kind === 'move' ? 'move' : mk.kind === 'smoke' || mk.kind === 'powder' || MARKED[mk.kind] ? mk.kind : 'cold', n:mk.dots || 3, arrow:!!mk.arrow, rate:mk.rate, dt:mk.delay || 0, pack:mk.pack, grade:!!mk.grade, straight:!!mk.straight}));
    }));
  }
  buildMarks();
  const phases = {};
  const mix = (a, b, t) => { const A = new T.Color(a), Bc = new T.Color(b); return '#'+A.lerp(Bc, clamp(t, 0, 1)).getHexString(); };
  let built = -1, els = null;
  const svgEl = (tag, at) => { const e = document.createElementNS(NS, tag); Object.keys(at || {}).forEach(k => e.setAttribute(k, at[k])); return e; };
  function buildDom(vi){
    marks.textContent = ''; marks.removeAttribute('transform'); els = {flows:[], turns:[]};
    MK[vi].flows.forEach(F => {
      const C = F.k === 'hot' ? HOT : F.k === 'liquid' ? LIQ : F.k === 'move' ? ['#e9a19b', TURN] : F.k === 'smoke' ? SMOKE : F.k === 'powder' ? POWDER : MARKED[F.k] || COLD, g = svgEl('g');
      if (F.arrow){ const ag = svgEl('g', {opacity:'0.9'}); ag.innerHTML = fineArrow(F.P, '#ffffff', 1, 4.2, 10, 11) + fineArrow(F.P, C[1], 1, 2, 9, 9); g.appendChild(ag); }
      const cs = []; for (let i=0;i<F.n;i++){ const c = svgEl('circle', {r:'2.6', fill:C[1], stroke:'#ffffff', 'stroke-width':'1'}); g.appendChild(c); cs.push(c); }
      marks.appendChild(g); els.flows.push({F, C, g, cs, a:-1});
    });
    MK[vi].turns.forEach(A => { const g = svgEl('g'), ar = svgEl('g'); g.append(ar); marks.appendChild(g); els.turns.push({A, g, ar, a:-1, ph:Math.random()}); });
    built = vi;
  }
  const setOp = (o, e, a) => { if (Math.abs(o.a - a) > 0.004){ o.a = a; e.setAttribute('opacity', a.toFixed(3)); e.style.display = a < 0.02 ? 'none' : ''; } };
  const MAXREF = HS ? HS.max : (Object.values(SPOOLS)[0] || {max:1}).max;
  let lastMarkT = 0;
  function drawMarks(vi, fade){
    if (built !== vi) buildDom(vi);
    const nowT = performance.now(), dts = Math.min(0.05, Math.max(0, (nowT - lastMarkT)/1000)); lastMarkT = nowT;
    els.flows.forEach(o => {
      const F = o.F, a = (F.k === 'move' ? 1 : smooth((Q[F.rate] || 0)/0.05))*fade; setOp(o, o.g, a); if (a < 0.02) return;
      o.cs.forEach((c, i) => {
        const f = ((((F.k === 'move' ? tSec*0.5 : phases[F.rate] || 0))*(F.pack ? 0.55 : 0.75) + (F.dt || 0) + i/F.n) % 1 + 1) % 1, p = F.at(f);
        c.setAttribute('cx', p[0].toFixed(1)); c.setAttribute('cy', p[1].toFixed(1));
        c.setAttribute('opacity', (smooth(f/0.12)*(1 - smooth((f - 0.86)/0.14))).toFixed(2));
        if (F.grade){ c.setAttribute('fill', mix(o.C[0], o.C[1], p[2])); c.setAttribute('r', (2.1 + 0.9*p[2]).toFixed(2)); }
      });
    });
    els.turns.forEach(o => {
      const S = SPOOLS[o.A.spool], w = S ? (Q[S.speed] || 0)*S.max : 0, a = smooth(Math.abs(w)/(0.02*MAXREF))*fade*0.95; setOp(o, o.g, a);
      if (a < 0.02) return;
      // the turning arrow never rests: it keeps travelling the way the wheel turns, faster as it speeds up
      const dir = w >= 0 ? 1 : -1, A = o.A, R = A.a1 - A.a0, frac = clamp(Math.abs(w)/MAXREF, 0, 1.5);
      if (!RM) o.ph += dts*(0.16 + 0.42*frac)*dir;
      const f = RM ? 0.5 : ((o.ph % 1) + 1) % 1;
      let head, tail, al = 1;
      if (A.loop){ head = A.a0 + R*f; tail = head - Math.sign(R)*dir*58; }
      else { const span = 0.42; head = A.a0 + R*(dir > 0 ? span + (1 - span)*f : (1 - span)*f); tail = head - R*span*dir;
        const t = dir > 0 ? f : 1 - f; al = smooth(t/0.16)*(1 - smooth((t - 0.8)/0.2)); if (RM) al = 1; }
      let html = '';
      for (let k=0; k<(A.loop ? 3 : 1); k++){
        const off = k*120*Math.sign(R || 1), pts = [];
        for (let i=0;i<=14;i++) pts.push(A.at(off + tail + (head - tail)*i/14));
        html += fineArrow(pts, '#ffffff', 1, 3.6, 8, 9) + fineArrow(pts, TURN, 1, 1.6, 7, 7.5);
      }
      o.ar.innerHTML = html;
      o.ar.setAttribute('opacity', al.toFixed(2));
    });
  }
  // the opening page and the switched-off machine each show one step's view under their own caption
  let cur = 0, want = 0, fade = 1, phase = 'in', openShown = opening, closingOpen = false;
  const OPEN = LD.opening || {step:0}, OFF = LD.off || {step:0};
  const openView = OPEN.step || 0, offView = OFF.step || 0;
  const viewOf = i => (openShown && i >= 0) ? openView : i >= 0 ? i : offView;
  const capOf = i => (openShown && i >= 0) ? (OPEN.caption || VIEWS[openView].caption) : i >= 0 ? VIEWS[i].caption : (OFF.caption || VIEWS[offView].caption);
  function setCap(){ cap.textContent = capOf(cur); }
  setCap();
  const maskMat = new T.ShaderMaterial({uniforms:{c:{value:new T.Vector3()}, fade:{value:1}},
    vertexShader:'void main(){ gl_Position = vec4(position.xy, 0.0, 1.0); }',
    fragmentShader:'uniform vec3 c; uniform float fade; void main(){ float d = distance(gl_FragCoord.xy, c.xy); gl_FragColor = vec4(0.0, 0.0, 0.0, fade*(1.0 - smoothstep(c.z - 1.0, c.z + 0.25, d))); }',
    blending:T.CustomBlending, blendSrc:T.ZeroFactor, blendDst:T.SrcAlphaFactor, blendSrcAlpha:T.ZeroFactor, blendDstAlpha:T.SrcAlphaFactor,
    depthTest:false, depthWrite:false, transparent:true});
  const maskScene = new T.Scene(), qc = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const mq = new T.Mesh(new T.PlaneGeometry(2, 2), maskMat); mq.frustumCulled = false; maskScene.add(mq);
  let heroR = null, lastDrawn = '', allMats = null, lastNow = -1;
  const LENS_INK = 0.3;
  return {
    el:lensEl, box, captionOf:capOf,
    circle:[L.cx, L.cy, r], key:() => viewOf(cur) + '|' + cap.textContent, path:() => path,
    target:() => ({only:VIEWS[viewOf(cur)].line === 'spot', named:!!VIEWS[viewOf(cur)].named, away:VIEWS[viewOf(cur)].away, spot:VIEWS[viewOf(cur)].spot, zone:VIEWS[viewOf(cur)].zone || STEPS[viewOf(cur)].zone, points:VIEWS[viewOf(cur)].points || []}), captionRect:() => textRect(cap),
    route(P){ path = P; line.setAttribute('d', P ? pathOf(P) : ''); line.style.display = P ? '' : 'none'; },
    line, ride:null, span:null, fader:{}, rideTo(p){ if (line.dataset.stop) return; path[path.length-1] = p; line.setAttribute('d', pathOf(path)); }, fadeLine(v){ line.style.strokeOpacity = v; },
    step:() => cur, caption:() => cap.textContent, busy:() => phase === 'out' || fade < 1,
    setStep(i){ want = i; if (RM){ cur = i; fade = 1; phase = 'in'; setCap(); } else if (want !== cur) phase = 'out'; },
    jump(i){ want = cur = i; fade = 1; phase = 'in'; openShown = opening; closingOpen = false; setCap(); },
    // leaving the opening page for step i: through paper when the view changes, at once when it does not
    openingDone(i){ if (openView === i || RM){ openShown = false; cur = want = i; fade = 1; phase = 'in'; setCap(); } else { want = i; closingOpen = true; phase = 'out'; } },
    state(){ const vi = viewOf(cur), c = cams[vi]; return {view:vi, cam:c.matrixWorld.elements.concat(c.projectionMatrix.elements).map(x => +x.toFixed(5)).join(','), drawn:lastDrawn}; },
    tune(vi, o){ Object.assign(VIEWS[vi], o); aimCam(cams[vi], VIEWS[vi]); buildMarks(); built = -1; },
    update(now, dt){
      const rdt = lastNow < 0 ? dt : clamp((now - lastNow)/1000, 0, 2); lastNow = now;   // real time, not frames
      if (phase === 'out'){ fade = Math.max(0, fade - rdt/0.16); if (fade === 0){ cur = want; if (closingOpen){ openShown = false; closingOpen = false; } phase = 'in'; setCap(); } }
      else if (fade < 1) fade = Math.min(1, fade + rdt/0.28);
      cap.style.opacity = fade.toFixed(3);
      if (!RM) Object.keys(Q).forEach(k => { phases[k] = (phases[k] || 0) + dt*0.9*(Q[k] || 0); });
      line.style.opacity = fade.toFixed(3);
      drawMarks(viewOf(cur), fade);
    },
    render(){
      if (ZM.on) return;   // while inspecting, the enlarged hero may pass where the lens sits: the lens waits
      const vi = viewOf(cur), cam = cams[vi]; goAlong(vi);
      if (!heroR){ heroR = []; scene.traverse(o => { if ((o.isMesh || o.isLine || o.isLineSegments || o.isPoints) && !o.userData.lens) heroR.push(o); });
        allMats = []; Object.values(parts).forEach(p => p.mats.forEach(m => allMats.push(m))); }
      const vis = heroR.map(o => o.visible); heroR.forEach(o => { o.visible = false; });
      const ks = kids[vi]; ks.forEach(o => { const s = o.userData.follow; o.visible = s ? s.visible && s.layers.mask !== 0 : true; });
      flameGroups.forEach((g, G) => { g.scale.copy(G.group.scale); });
      const q = allMats.map(m => [m.uniforms.quiet.value, m.uniforms.ink.value.w, m.uniforms.opacity.value, m.depthWrite, m.uniforms.white ? m.uniforms.white.value : 0]);
      allMats.forEach(m => { m.uniforms.quiet.value = 0; m.uniforms.ink.value.w = LENS_INK; m.uniforms.opacity.value = 1; m.depthWrite = true; if (m.uniforms.white) m.uniforms.white.value = 0; });   // a light ink at the enlarged scale
      // a part that comes and goes with the clock shows as much of itself here as in the big drawing
      const gone = {}; FADES.forEach(F => { gone[F.id] = shareOf(F); });
      if (FADES.length) ks.forEach(o => { const a = gone[o.userData.part]; if (a === undefined) return; if (a <= 0.02) o.visible = false;
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => { if (m.userData.clear || !m.uniforms || !m.uniforms.opacity) return; m.uniforms.opacity.value = a; m.transparent = true; m.depthWrite = a > 0.4; }); });
      const liq = allMats.filter(m => m.userData.clear && !m.userData.glass && !m.userData.gas), body = liq.map(m => m.uniforms.body.value);
      liq.forEach(m => { m.uniforms.body.value *= 0.45; });   // a liquid is clearer in the close-up, so what is in it shows
      lastDrawn = vi + ':' + ks.filter(o => o.visible).length;
      try {
        SS.region(cam, box.x, box.y, box.w, box.h, pr => {
          maskMat.uniforms.c.value.set((box.x + r)*pr, (H - box.y - r)*pr, (r - 0.6)*pr); maskMat.uniforms.fade.value = fade;
          const ac = renderer.autoClear; renderer.autoClear = false; renderer.render(maskScene, qc); renderer.autoClear = ac;
        });
      } finally {
        allMats.forEach((m, i) => { m.uniforms.quiet.value = q[i][0]; m.uniforms.ink.value.w = q[i][1]; m.uniforms.opacity.value = q[i][2]; m.depthWrite = q[i][3]; if (m.uniforms.white) m.uniforms.white.value = q[i][4]; });
        liq.forEach((m, i) => { m.uniforms.body.value = body[i]; });
        ks.forEach(o => { o.visible = false; });
        heroR.forEach((o, i) => { o.visible = vis[i]; });
      }
    }
  };
})() : null;

/* ---------------- loop ---------------- */
let last = clock();
function tick(now){
  const dt = Math.min(0.05, Math.max(0, (now - last)/1000)); last = now; tSec += dt;
  // the hand-turned rotor follows the hand, but it is heavy: it can only be turned so fast
  if (hand){
    const maxW = HAND.max*HS.max*TAU, d = hand.target - HS.angle, st = clamp(d, -maxW*dt, maxW*dt);
    HS.angle += st; hand.w = (dt > 0 ? st/dt/TAU : 0);
    Q[HS.speed] = hand.w/(HS.max*HS.dir);
  }
  motionStep(dt);
  if (!RM && STREAKS) STREAKS.advance(dt);
  if (stepBlend < 1){ stepBlend = RM ? 1 : clamp((now - stepT0)/600, 0, 1); }
  if (viewAnim){
    const k = clamp((now - viewAnim.t0)/viewAnim.dur, 0, 1), e = ease(k);
    az = viewAnim.az0 + (viewAnim.az1 - viewAnim.az0)*e; el = viewAnim.el0 + (viewAnim.el1 - viewAnim.el0)*e;
    pan = viewAnim.p0 + (viewAnim.p1 - viewAnim.p0)*e; ZM.dist = viewAnim.d0 + (viewAnim.d1 - viewAnim.d0)*e;
    bump(); if (k >= 1) viewAnim = null;
  }
  stepCut(now); stepZoom(dt);
  updateCamera(); updateModel(dt); rideLines(dt); updateContents(dt); updateEmphasis(dt); updateGauges(); updateFact(now); updateFrames();
  if (LENS) LENS.update(now, dt);
  if (eng.leverAnim || POS) drawLever();
  const still = now - lastMotion > 220 && !(drag && drag.moved);
  if (!still){ linesA = RM ? 0 : Math.max(0, linesA - dt/0.09); if (linesA === 0) linesReady = false; }
  else if (linesReady || atRest(dt)){ if (!linesReady){ linesA = 0; placeLines(); } linesA = RM ? 1 : Math.min(1, linesA + dt/0.3); }
  if (linesReady && LENS && LENS.key() !== linesKey && (still || !RIDERS)){ if (carried() && linesA > 0) bump(); else placeLines(); }   // the magnifier shows something else: its hairline goes there
  layAfterLever();
  leadersEl.style.opacity = linesA.toFixed(3);
  drawArrows();
  renderFrame();
  if (frames > 0) paintNext();   // the side pictures, one per frame from the second on; after that they cost nothing
  selfCheck(now); tellDrawn();
  frames++;
}
let frames = 0;
// a frame that fails shows the readable error card instead of freezing silently
let lastTick = 0, failed = false;
function frame(){ if (failed) return; try { tick(clock()); lastTick = performance.now(); } catch (e) { failed = true; window.__illustrateFail(e); return; } requestAnimationFrame(frame); }
function wake(){ if (!failed && performance.now() - lastTick > 400){ try { tick(clock()); lastTick = performance.now(); } catch (e) { failed = true; window.__illustrateFail(e); } } }
setInterval(wake, 500);   // browsers stop animation frames in hidden tabs; this keeps the drawing (and the lens) current
document.addEventListener('visibilitychange', () => { if (!document.hidden) wake(); });
function advance(ms){ for (let t=0; t<ms; t+=16){ clockOffset += 16; tick(clock()); } }

/* ---------------- checks: layout and consistency ---------------- */
// every rectangle is measured in design pixels (the 1280 by 800 page), whatever size the page is shown at
function designRect(el, sr){ sr = sr || stage.getBoundingClientRect(); const k = sr.width/W || 1, r = el.getBoundingClientRect(); return {left:(r.left - sr.left)/k, right:(r.right - sr.left)/k, top:(r.top - sr.top)/k, bottom:(r.bottom - sr.top)/k, width:r.width/k, height:r.height/k}; }
function blockRects(){ const sr = stage.getBoundingClientRect(); return [...document.querySelectorAll('[data-block]')].filter(e => !e.classList.contains('gone') && e.offsetParent !== null && e.getBoundingClientRect().width > 0).map(e => ({name:e.dataset.block, r:designRect(e, sr), el:e})); }
function gapOf(a, b){ return Math.max(a.left-b.right, b.left-a.right, a.top-b.bottom, b.top-a.bottom); }
// the 16 px rule: text blocks, controls and the drawing keep 16 page px from each other (small names of neighbouring small pieces: less)
function checkNow(min){
  min = min || 16;
  if (!ZM.on) placeLines();   // the small labels come and go with the view
  const bl = blockRects(), bad = [];
  for (let i=0;i<bl.length;i++) for (let j=i+1;j<bl.length;j++){
    if (bl[i].el.contains(bl[j].el) || bl[j].el.contains(bl[i].el)) continue;
    const g = gapOf(bl[i].r, bl[j].r), names = bl[i].name.startsWith('name:') && bl[j].name.startsWith('name:'); if (g < (names ? Math.min(min, LAYOUT.names.mates) : min) - 0.5) bad.push(bl[i].name+' / '+bl[j].name+' gap '+g.toFixed(1)); }
  updateCamera(); renderFrame();
  const gl = renderer.getContext(), bw = gl.drawingBufferWidth, bh = gl.drawingBufferHeight, px = new Uint8Array(bw*bh*4);
  gl.readPixels(0, 0, bw, bh, gl.RGBA, gl.UNSIGNED_BYTE, px);
  let inked = false; for (let i=3;i<px.length;i+=4) if (px[i] > 40){ inked = true; break; }
  lastInk = lensInk(px, bw, bh); if (lastInk && !(LENS.busy && LENS.busy()) && lastInk.ink < 0.05 && cutS > 0.99) bad.push('the close-up shows next to nothing but one plain surface');
  if (!inked) bad.push('the drawing could not be read back, so nothing about it was checked');   // never a silent pass
  const sr = stage.getBoundingClientRect();
  const arrowBoxes = [...$('arrows').querySelectorAll('path')].filter(p => +p.getAttribute('opacity') > 0.05).map(p => designRect(p, sr));
  bl.forEach(b => {
    const m1 = min - 0.5;   // half a design pixel of slack for rounding at any window size
    const x0 = Math.ceil(clamp((b.r.left-m1-VR.x)/VR.w*bw, 0, bw)), x1 = Math.floor(clamp((b.r.right+m1-VR.x)/VR.w*bw, 0, bw));
    const y0 = Math.ceil(clamp((b.r.top-m1-VR.y)/VR.h*bh, 0, bh)), y1 = Math.floor(clamp((b.r.bottom+m1-VR.y)/VR.h*bh, 0, bh));
    let hits = 0;
    const lc = (LENS && b.name === 'lens') ? [(LENS.box.x + LENS.box.w/2)*bw/W, (LENS.box.y + LENS.box.h/2)*bh/H, (LENS.box.w/2 + 2)*bw/W] : null;
    for (let y=y0;y<y1;y++){ const row = (bh-1-y)*bw*4; for (let x=x0;x<x1;x++) if (px[row+x*4+3] > 90 && !(lc && Math.hypot(x - lc[0], y - lc[1]) < lc[2])) hits++; }
    if (hits) bad.push(b.name+' / 3D object ('+hits+' px within '+min+' px)');
    arrowBoxes.forEach(a => { if (gapOf(b.r, a) < min - 0.5) bad.push(b.name+' / arrow gap '+gapOf(b.r, a).toFixed(1)); });
  });
  // the drawing stays on the page: nothing within 16 px of its top, left or right edge
  const ey = Math.floor((min - 0.5)*bh/H), ex = Math.floor((min - 0.5)*bw/W); let edge = 0;
  for (let y=0;y<bh;y++){ const row = (bh-1-y)*bw*4; for (let x=0;x<bw;x++) if ((y < ey || x < ex || x >= bw - ex) && px[row+x*4+3] > 90) edge++; }
  bl.forEach(b => { if (b.r.bottom > H - 4 || b.r.right > W - 4 || b.r.left < 4 || b.r.top < 0) bad.push(b.name + ' runs off the page'); });
  if (!ZM.on){ lineProblems().forEach(p => bad.push(p)); }
  if (edge) bad.push('page edge / 3D object ('+edge+' px within '+min+' px)');
  return bad;
}
// every line in every state a reader can reach: each step, the whole model after Pause, off, a picked part, three cutaway
// positions, and turned to each limit; what came out is counted, and anything within the margin of a text is a problem
function sweepLines(turned){
  const saved = snapshot(), out = {states:0, straight:0, one:0, two:0, dropped:[], hidden:0, fromBuild:0, problems:[], plain:{straight:0, one:0, two:0, dropped:[]}}, pin0 = pinned;
  const look = name => { drawArrows(); placeLines(); out.states++; if (linesFrom === 'build') out.fromBuild++;
    LABELS.forEach(L => count(name, L.id, L.path, L.seen)); if (LENS) count(name, 'lens', LENS.path(), true); BOXES.forEach(B => { if (B.part && pinned === B.part) count(name, 'box ' + B.part, B.path, B.seen); });
    const planned_ = !/turned|cutaway|picked/.test(name) && DATA.routes && DATA.routes[stateKey()]; if (planned_) LABELS.forEach((L, i) => { if (planned_.labels[i] && !L.path) out.problems.push(name + ': the label of ' + L.id + ' has lost its line' + whyLost(i, L.id)); });
    lineProblems().forEach(p => out.problems.push(name + ': ' + p)); if (NAMES.length) (out.names || (out.names = {}))[name] = NAMES.filter(N => N.shown).length; if (MECH && !/turned|cutaway|picked/.test(name)) round(name); if (RIDERS && !MECH && !/turned|cutaway|picked/.test(name)) travel(name); };
  // and those that go with a part between two positions, all the way (a line that has faded there does not count)
  const travel = name => { const v0 = Object.values(MOVERS).map(M0 => M0.v), put = f => { Object.values(MOVERS).forEach((M0, i) => { M0.v = f(M0, i); M0.g.matrix.copy(moverPose(M0.mv, M0.v)); M0.each.forEach(g => g(M0.v)); }); engine.updateMatrixWorld(true); rideLines(); };
    [...new Set(Object.values(MOVERS).map(M0 => M0.mv.by))].forEach(by => { for (let u=0;u<=20;u++){ put((M0, i) => M0.mv.by === by ? u/20 : v0[i]); out.travel = (out.travel || 0) + 1; lineProblems().forEach(p => out.problems.push(name + ', ' + by + ' at ' + (u/20).toFixed(2) + ': ' + p)); } }); put((M0, i) => v0[i]); };
  // the lines that go with moving parts, all the way through the turn that this state shows
  const round = name => { const t0 = MECH.theta(), n0 = MECH.gone(), S = !opening && !overview && stepIdx >= 0 && eng.fuelOn ? STEPS[stepIdx] : null, R = S && S.crank || [0, MECH.cyc], to = (th, n) => { MECH.set(th, n); updateModel(0); engine.updateMatrixWorld(true); rideLines(); };
    for (let n=0;n<Math.min(MECH.laps, 8);n++) for (let i=0;i<36;i++){ to(R[0] + (R[1] - R[0])*i/36, n); out.crank = (out.crank || 0) + 1; lineProblems().forEach(p => out.problems.push(name + ', crank at ' + Math.round(MECH.theta()) + ': ' + p)); } to(t0, n0); };
  // hidden: the part cannot be seen in that state, so there is nothing to point at; dropped: it can, but no clean way leads there
  const count = (name, id, P, seen) => { if (!seen){ out.hidden++; return; } const plain = !/turned|cutaway/.test(name); [out].concat(plain ? [out.plain] : []).forEach(o => { if (!P) o.dropped.push(name + ': ' + id); else o[['straight', 'one', 'two'][P.length - 2]]++; }); };
  const base = () => { az = CAM.az; el = CAM.el; pan = 0; };
  viewAnim = null; hover = null; pinned = null; stepBlend = 1;
  [1, 0.5, 0].forEach(c => { cutS = c; $('cut').value = c*1000; const cn = c === 1 ? '' : ', cutaway ' + c;
    const views = turned === false ? [[0, 0]] : [[0, 0], [AZ_MIN - CAM.az, EL_MIN - CAM.el], [AZ_MIN - CAM.az, EL_MAX - CAM.el], [AZ_MAX - CAM.az, EL_MIN - CAM.el], [AZ_MAX - CAM.az, EL_MAX - CAM.el]];
    const go = (name, v) => views.forEach((t, k) => { az = clamp(v.az + t[0], AZ_MIN, AZ_MAX); el = clamp(v.el + t[1], EL_MIN, EL_MAX); pan = v.pan; updateCamera(); look(name + cn + (k ? ', turned ' + k : '')); });
    opening = true; overview = true; settle(START_L); setStepUI(0); setStepCut(-1, true); applyCut(c); if (LENS) LENS.jump(0); go('opening page', stepView(-1));
    if (c === 1) Object.keys(parts).forEach(id => { pinned = id; look('opening page, picked ' + id); pinned = null; });
    opening = false;
    STEPS.forEach((S, i) => { overview = false; anew(i); setStepUI(i); setStepCut(i, true); applyCut(c); if (LENS) LENS.jump(i); go('step ' + (i + 1), stepView(i));
      if (c === 1){ base(); const v = stepView(i); az = v.az; el = v.el; pan = v.pan; updateCamera(); BOXES.forEach(B => { if (B.part){ pinned = B.part; look('step ' + (i + 1) + ', picked ' + B.part); pinned = null; } }); }
      overview = true; setStepCut(-1, true); applyCut(c); go('step ' + (i + 1) + ' after Pause', stepView(-1)); });
    if (STILL) return; overview = false; settle(0); setStepCut(-1, true); if (LENS) LENS.jump(-1); applyCut(c); go('off', stepView(-1)); });
  pinned = pin0; restore(saved); placeLines(); return out;
}
// what stands before the points that a label's line could go to
function whyLost(i, id){
  const n = {}, l = DATA.labels[i]; (l.anchors || []).concat(l.more || []).slice(0, 10).forEach(a => { const q = pointOf(a), w = a[3] ? mechPoint(a) : eWorld(q[0], q[1], q[2]*D2R); inFront = null; if (!anchorVisible(id, w)){ const k = inFront || 'its own outside'; n[k] = (n[k] || 0) + 1; } });
  const k = Object.keys(n).sort((a, b) => n[b] - n[a])[0]; return k ? ' (' + (k === id ? 'another piece of ' + id : k) + ' stands before it there)' : ' (another line or a text lies in its way there)';
}
// how much there is to see in the close-up: the share of neighbouring points that differ clearly in lightness. A plain surface has next to none
function lensInk(px, bw, bh){
  if (!LENS || !LENS.box) return null; const cx = (LENS.box.x + LENS.box.w/2)*bw/W, cy = (LENS.box.y + LENS.box.h/2)*bh/H, R = 0.9*LENS.box.w/2*bw/W, s = Math.max(1, Math.round(2*bw/W)); let n = 0, d = 0, bare = 0;
  const at = (x, y) => { const k = ((bh - 1 - Math.round(y))*bw + Math.round(x))*4; return px[k + 3] < 90 ? 255 : 0.3*px[k] + 0.59*px[k + 1] + 0.11*px[k + 2]; };
  for (let y=-R;y<R;y+=s) for (let x=-R;x<R;x+=s){ if (Math.hypot(x, y) > R - s) continue; const a = at(cx + x, cy + y); n++; if (a >= 254) bare++; if (Math.abs(a - at(cx + x + s, cy + y)) > 14 || Math.abs(a - at(cx + x, cy + y + s)) > 14) d++; }
  return n ? {ink:d/n, bare:bare/n} : null;
}
let lastInk = null;
function snapshot(){ return {lever:eng.lever, fuelOn:eng.fuelOn, q:Object.assign({}, Q), step:stepIdx, cut:cutS, az, el, pan, opening, overview, crank:MECH ? MECH.theta() : 0, gone:MECH ? MECH.gone() : 0, pos:POS && POS.k, movers:Object.values(MOVERS).map(M0 => M0.v)}; }
function restore(s){ if (MECH){ MECH.set(s.crank, s.gone); SPOOLS[MECH.driver].angle = s.crank*D2R*SPOOLS[MECH.driver].dir; } opening = s.opening; overview = s.overview; eng.lever = s.lever; eng.fuelOn = s.fuelOn; Object.assign(Q, s.q); if (POS) POS.k = s.pos; az = s.az; el = s.el; pan = s.pan; cutS = s.cut; $('cut').value = s.cut*1000; setStepUI(s.step); setStepCut(s.overview ? -1 : s.step, true); if (LENS) LENS.jump(s.step); applyCut(s.cut); drawLever(); bump(); if (RIDERS){ Object.values(MOVERS).forEach((M0, i) => { M0.v = s.movers[i]; }); updateMovers(0); } }
function settle(lever){ eng.leverAnim = null; setLever(lever, true); settleQuantities(); if (RIDERS){ Object.values(MOVERS).forEach(M0 => { M0.v = -1; }); updateMovers(0); engine.updateMatrixWorld(true); } }
// (for the checks) the slider at a place, with all that goes with it, at once
function standAt(k){ letGo(); POS.to = POS.go = null; POS.k = k; Q.play = posAt(k); settleQuantities(); Object.values(MOVERS).forEach(M0 => { M0.v = -1; }); updateMovers(0); engine.updateMatrixWorld(true); }
function checkAll(noLines){
  const saved = snapshot(), out = [];
  QORDER.forEach(k => { if (QDEF[k].type === 'clock') Q[k] = QDEF[k].start || 0; });      // the clocks at their start, so that every check looks at the same moments
  viewAnim = null; hover = null; pinned = null;
  [0, 0.5, 1].forEach(c => {
    cutS = c; $('cut').value = c*1000; applyCut(c);
    (STILL ? [1] : [IDLE_L, 1]).forEach(lv => {
      settle(lv);
      opening = false; overview = false;
      STEPS.forEach((S, i) => {
        anew(i); setStepUI(i); stepBlend = 1; prevStep = i; const v = stepView(i); az = v.az; el = v.el; pan = v.pan;
        setStepCut(i, true); if (LENS) LENS.jump(i); applyCut(c);
        drawArrows();
        checkNow(16).forEach(m => { const key = (m.includes('3D') || m.includes('arrow') || m.includes('close-up')) ? 'cut '+c+', lever '+lv.toFixed(2)+', step '+(i+1)+': '+m : m; if (!out.includes(key)) out.push(key); });
      });
    });
    opening = true; overview = true; settle(START_L); setStepUI(0); stepBlend = 1; prevStep = 0; setStepCut(-1, true); if (LENS) LENS.jump(0); applyCut(c); az = CAM.az; el = CAM.el; pan = 0; drawArrows();
    checkNow(16).forEach(m => { const key = 'cut '+c+', opening page: '+m; if (!out.includes(key)) out.push(key); });
    if (POS && c === 1){ [...POS.stops, ['', POS.opens]].forEach(([n, k]) => { standAt(k); if (n) checkNow(16).forEach(m => { const key = 'opening page, slider at '+n+': '+m; if (!out.includes(key)) out.push(key); }); }); }
    opening = false; overview = false;
    if (STILL) return;
    settle(0); az = CAM.az; el = CAM.el; pan = 0; setStepCut(-1, true); if (LENS) LENS.jump(-1); applyCut(c); drawArrows();
    checkNow(16).forEach(m => { const key = 'cut '+c+', off: '+m; if (!out.includes(key)) out.push(key); });
  });
  // and the opening page with every body that swells at either end of its way
  const by = [...new Set(SWELLS.map(w => w.by).filter(q => QDEF[q]))]; if (SWELLING && by.length){ opening = true; overview = true; cutS = 1; applyCut(1); settle(START_L); setStepUI(0); setStepCut(-1, true); applyCut(1); if (LENS) LENS.jump(0); az = CAM.az; el = CAM.el; pan = 0;
    let first = null;      // (a point that shows something else at rest already was chosen so)
    [['nothing swollen', {}], ...by.map(q => [q + ' at its end', {[q]:1}]), ['all that swells at its end', Object.fromEntries(by.map(q => [q, 1]))]].forEach(([n, h]) => { HOLD = Object.assign(Object.fromEntries(by.map(q => [q, 0])), h); settleQuantities(); engine.updateMatrixWorld(true); drawArrows(); const bad = checkNow(16), stray = strayEnds(); first = first || stray; bad.concat(stray.filter(q => !first.includes(q)).map(q => 'the line of ' + q + ' ends beside its part')).forEach(m => { const key = 'opening page, ' + n + ': ' + m; if (!out.includes(key)) out.push(key); }); }); HOLD = null; settleQuantities(); }
  restore(saved);
  if (!noLines) sweepLines().problems.forEach(p => out.push(p));
  return {viewport: innerWidth+'x'+innerHeight, blocks: blockRects().length, problems: out};
}
function readPage(){
  const on = [...document.querySelectorAll('.thumb')].map((b,i)=>b.classList.contains('on') ? i : -1).filter(i=>i>=0);
  const num = id => { const t = $(id).querySelector('text'); return t ? +(/-?\d+/.exec(t.textContent) || [NaN])[0] : NaN; };
  const layer = document.querySelector('#fact .layer.on');
  return {
    thumbs:on, count:$('count').textContent, caption:$('captext').textContent,
    lever:+$('lever').getAttribute('aria-valuenow'), leverText:$('lever').getAttribute('aria-valuetext'),
    gauges:GAUGES.map((g, i) => num('gauge'+i)),
    fact:layer ? {shown:+layer.dataset.idx, dot:[...document.querySelectorAll('#factDots button')].findIndex(b=>b.classList.contains('on'))} : null,
    glowVisible:glows.map(G => (G.type === 'flame' ? G.group : G.type === 'spark' ? G.g : G.mesh).visible)
  };
}
function model(){ const q = {}; Object.keys(Q).forEach(k => { q[k] = +(+Q[k]).toFixed(4); }); return {lever:+eng.lever.toFixed(3), on:eng.fuelOn, step:stepIdx, q}; }
function agree(){   // compare the page with the model
  const p = readPage(), m = model(), bad = [];
  if (m.on && opening){
    if (p.thumbs.length) bad.push('timeline shows a step on the opening page');
    if (p.count !== '') bad.push('count on the opening page');
    if (p.caption !== OPEN_CAP) bad.push('opening caption');
    if (!overview) bad.push('opening page not in overview');
  } else if (m.on || m.step >= 0){   // on, or switched off by its own event while a step shows (a kettle clicking off)
    if (p.thumbs.length !== 1 || p.thumbs[0] !== m.step) bad.push('timeline '+p.thumbs+' vs step '+m.step);
    if (p.count !== (m.step+1)+' / '+NSTEP) bad.push('count '+p.count);
    if (p.caption !== STEPS[m.step].caption) bad.push('caption');
  } else {
    if (p.thumbs.length) bad.push('timeline shows a step while off');
    if (p.caption !== OFF_CAP) bad.push('caption not off');
  }
  if (p.lever !== Math.round((POS ? POS.k : m.lever)*100)) bad.push('control '+p.lever+' vs '+m.lever);
  GAUGES.forEach((g, i) => { if (g.words || g.unit !== undefined){ if ($('gauge'+i).textContent !== gaugeSays(g, gaugeVal(i))) bad.push('gauge '+g.name); } else if (Math.abs(p.gauges[i] - gaugeVal(i)) > 0.51) bad.push('gauge '+g.name+' '+p.gauges[i]+' vs '+gaugeVal(i).toFixed(1));
    if (!!BYHAND[i] !== !!$('gauge'+i).querySelector('circle') || BYHAND[i] && Math.abs(+$('level'+i).getAttribute('aria-valuenow') - 100*gaugeSet(i)) > 0.6) bad.push('the handle of the gauge '+g.name); });
  glows.forEach((G, i) => { if (p.glowVisible[i] !== ((Q[G.sh.by || GLOW.by] || 0) > 0.02)) bad.push('glow '+G.type); });
  BOXES.forEach(B => { if (!B.part && (B.el.classList.contains('on') || B.vis)) bad.push('box without a part is linked'); });
  FRAMES.forEach((F, i) => { if (F.el.classList.contains('on') !== frameShown(F)) bad.push('frame ' + (i + 1) + ' of the strip is marked wrongly'); });
  if (FACTS.length){
    if (p.fact.shown !== factShown || p.fact.dot !== factShown) bad.push('fact card '+JSON.stringify(p.fact)+' vs '+factShown);
    const fs = factFor(cardSel() || stepFactPart()); if (fs >= 0 && factShown !== fs) bad.push('fact for selected part or step');
  }
  PICQ.forEach(q => { if (q.shown && q.notes) bad.push(...noteProblems(q)); });
  PICQ.forEach(q => { if (q.error) bad.push('side picture (' + q.name + ') could not be drawn: ' + q.error); });
  if (LENS && !LENS.busy()){
    const ls = m.on || m.step >= 0 ? m.step : -1;   // switched off by its own event, the step's close-up stays
    if (LENS.step() !== ls) bad.push('lens shows step '+LENS.step()+' vs '+ls);
    if (LENS.caption() !== LENS.captionOf(ls)) bad.push('lens caption');
  }
  if (!cutAnim.to){
    const want = stepCutTarget(overview ? -1 : stepIdx);
    Object.keys(want).forEach(k => { if (Math.abs(want[k][0] - LAYER[k][0]) > 1e-6 || Math.abs(want[k][1] - LAYER[k][1]) > 1e-6) bad.push('cut layer '+k); });
  }
  if (ZM.on !== upClose() || stage.classList.contains('inspect') !== ZM.on || VR.all !== ZM.on) bad.push('inspect state');
  if (!ZM.on && (az < AZ_MIN - 1e-6 || az > AZ_MAX + 1e-6 || el < EL_MIN - 1e-6 || el > EL_MAX + 1e-6)) bad.push('the page is shown from a side it was not laid out for');
  if (emphId() !== pinned || cardSel() !== pinned) bad.push('hover changes the drawing or the card');
  if (!emphId()){
    const zone = (stepIdx >= 0 && !overview) ? STEPS[stepIdx].zone : [];
    Object.values(parts).forEach(pp => { const out = zone.length > 0 && !zone.includes(pp.id), want = out && !WHITE ? LOOK.ghost/LOOK.ink.fade : 0; if (Math.abs(pp.qt - want) > 1e-6 || WHITE && pp.wt !== (out ? 1 : 0)) bad.push('spotlight '+pp.id); });
  }
  return {page:p, model:m, bad};
}

/* ---------------- start ---------------- */
document.title = DATA.meta.title;
fit();
addEventListener('resize', () => { fit(); bump(); PICQ.forEach(q => { if (q.keep && picKeep() > q.keep*1.2) q.done = false; }); });
applyCut(cutS);
overview = true;   // nothing chosen yet: the whole model, the plain cut, the base view
setStepUI(0); stepBlend = 1; prevStep = 0;
{ const v = stepView(-1); az = v.az; el = v.el; pan = v.pan; }
drawLever(); updateGauges(); uiReady = true;
engine.updateMatrixWorld(true); updateCamera(); placeLines();
if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { placeLines(); });
requestAnimationFrame(frame);

/* ---------------- the page checks itself ----------------
   Only with #check after the address (for the person who built the page): the full 16 px check over every step, cut
   and control setting, shown in a banner. A reader never sees a check, and none runs for one. */
const CHECKING = /(^#|[#&,])check\b/.test(location.hash), ASKED = +(/[#&,]step=(\d+)/.exec(location.hash) || [])[1] || 0, SHUT = /[#&,]shut\b/.test(location.hash), LEVER = (m => m && !STILL && !POS ? clamp(+m[1], 0, 1) : null)(/[#&,]lever=([\d.]+)/.exec(location.hash));     // #step=3: the page opens on that step, #shut: with the cutaway closed, #lever=0.2: with the control there (for a picture of it)
const SELF = {seen:new Set(), problems:[], ready:false, shown:false};
// a page that is opened for a picture (#at) says when it stands still and has really drawn: in its own markup, and to the page that frames it
let told = AT === null;
function tellDrawn(){
  if (told || !SELF.shown || viewAnim || cutAnim.to || stepBlend < 1 || (LENS && LENS.busy()) || !linesReady || linesA < 1 || performance.now() < 20000 && PICQ.some(q => !q.shown)) return;
  updateCamera(); renderFrame(); const gl = renderer.getContext(), w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, px = new Uint8Array(w*h*4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
  let n = 0; for (let i=3;i<px.length;i+=64) if (px[i] > 40) n++; if (n*16 < 0.004*w*h) return;
  told = true; const said = CHECKING ? $('checkBanner').dataset.all || $('checkBanner').textContent : ''; document.documentElement.dataset.drawn = 'yes'; if (window.parent !== window) window.parent.postMessage({illustrate:'drawn', said}, '*');
}
function showBanner(lines, ok){
  const b = $('checkBanner'); if (!b || !CHECKING) return;
  b.textContent = ok ? 'Layout check: no problems.' : 'Layout check found problems (shown for the page\u2019s author; fix the subject file and build again): ' + lines.slice(0, 3).join('; ') + (lines.length > 3 ? '; and ' + (lines.length - 3) + ' more.' : '.');
  b.dataset.all = ok ? '' : 'Layout check found problems:\n' + lines.join('\n');      // (the whole list, for scripts/look.py)
  b.classList.add('show'); if (!ok) console.warn('illustrate layout check:', lines);
}
function selfCheck(now){
  if (!CHECKING || !SELF.ready || viewAnim || cutAnim.to || stepBlend < 1 || ZM.on || ZM.z !== 1 || pinned || hand || (LENS && LENS.busy()) || !linesReady || now - lastMotion < 700) return;
  const key = (opening ? 'opening page' : !eng.fuelOn ? 'off' : 'step ' + (stepIdx + 1) + (overview ? ' (overview)' : '')) + (cutS < 0.99 ? ' at cutaway ' + cutS.toFixed(1) : '');
  if (SELF.seen.has(key)) return;
  SELF.seen.add(key);
  const bad = checkNow(16);
  if (bad.length){ SELF.problems.push(key + ': ' + bad[0]); showBanner(SELF.problems, false); }
}
(document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(() => setTimeout(() => {
  SELF.ready = true;
  // the side pictures first: they need the page to be free, and the sweep that follows keeps it busy for seconds
  const t1 = performance.now(), go = () => {
    const blank = document.hidden ? [] : PICQ.filter(q => !q.shown); if (blank.length && performance.now() - t1 < 15000){ setTimeout(go, 100); return; }
    const show = () => { if (SHUT){ cutS = 0; $('cut').value = 0; applyCut(0); linesA = 0; linesReady = false; bump(); } if (LEVER !== null){ settle(LEVER); bump(); } if (ASKED) goStep(clamp(ASKED, 1, NSTEP) - 1); SELF.shown = true; }; if (!CHECKING){ show(); return; }      // (the check first: it looks at every step itself)
    const r = checkAll(), a = agree().bad.concat(blank.map(q => 'side picture (' + q.name + ') is still blank')); showBanner(r.problems.concat(a), !r.problems.length && !a.length); show(); };
  if (CHECKING || ASKED || SHUT || LEVER !== null) go(); else SELF.shown = true;
}, 900));

window.__illustrate = {
  goStep, checkAll, checkNow, lensInk:() => { checkNow(16); return lastInk; }, advance, agree, model, readPage, settle,
  hold:q => { HOLD = q; settleQuantities(); bump(); }, strayEnds, swollen:() => Object.keys(SWOLLEN),
  setLever:(l)=>{ eng.leverAnim = null; setLever(l, true); if (eng.lever < IDLE_L && eng.lever >= OFF_L) setLever(IDLE_L, true); },
  fps:()=>new Promise(r=>{ const f0 = frames, t0 = performance.now(); setTimeout(()=>r(+((frames-f0)/((performance.now()-t0)/1000)).toFixed(1)), 2000); }),
  view:()=>[+(az/D2R).toFixed(1), +(el/D2R).toFixed(1)], pick:(x,y)=>pick(x,y),
  setView:(a,e)=>{ az = clamp(CAM.az + a*D2R, AZ_MIN, AZ_MAX); el = clamp(CAM.el + (e||0)*D2R, EL_MIN, EL_MAX); bump(); },
  corners:()=>{ const out = {}; [[AZ_MIN,EL_MIN],[AZ_MIN,EL_MAX],[AZ_MAX,EL_MIN],[AZ_MAX,EL_MAX]].forEach(([a,e]) => { az = a; el = e; drawArrows(); out[(a/D2R).toFixed(0)+','+(e/D2R).toFixed(0)] = checkNow(16); }); az = CAM.az; el = CAM.el; bump(); return out; },
  setCut:(s)=>{ cutS = s; $('cut').value = s*1000; applyCut(s); bump(); },
  pin:(id)=>{ pinned = id; pinnedSpool = null; }, hover:(id, sp)=>{ hover = id; hoverSpool = sp||null; },
  pe:(r,s,phDeg)=>projE(r, s, phDeg*D2R).map(Math.round),
  lines:()=>LABELS.map(L=>[L.id, L.path]).concat(LENS ? [['lens', LENS.path()]] : [], BOXES.filter(B=>B.part).map(B=>['box '+B.part, B.path])), linesFrom:()=>linesFrom, placeMs:()=>{ const q = placeMs.slice().sort((x, y) => x - y); return {n:q.length, median:Math.round(q[q.length >> 1]), worst:Math.round(q[q.length - 1])}; }, lineProblems, sweepLines, stateKey,
  info:()=>({calls:renderer.info.render.calls, triangles:renderer.info.render.triangles}),
  // the crank: where it stands, set to an angle, and where the bodies it moves are (for the checks)
  rooms:() => CHARGES.map(G => ({side:G.sh.side || 'above', low:G.g.position.y, high:G.g.position.y + G.g.scale.y, shows:G.g.visible, dense:G.dense, color:'#' + G.m.color.getHexString(), crown:G.sh.crown, end:G.sh.side === 'below' ? G.sh.bottom : G.sh.top, link:G.sh.link})),
  data:() => DATA, theta:() => MECH ? MECH.theta() : null,
  // the lines that go with a part between two positions: where each ends, where the drawn part has that point, how much of the line shows
  rides:() => { const on = +leadersEl.style.opacity || 0, out = [], add = (n, P, a, fa) => { const M0 = P && a && moverOf(a); if (!M0) return; const q = pointOf(a), w = projW(eLocal(q[0], q[1], q[2]*D2R).applyMatrix4(M0.g.matrixWorld)), e = P[P.length-1]; out.push({name:n, part:a[3].slice(5), v:M0.v, path:P.map(p => p.slice()), off:Math.hypot(w[0] - e[0], w[1] - e[1]), shows:on*(fa ?? 1)}); };
    if (!RIDERS || !linesReady) return out; engine.updateMatrixWorld(true); LABELS.forEach(L => add(L.id, L.path, L.ride, L.fa)); if (LENS) add('the magnifier', LENS.path(), LENS.ride, LENS.fader.fa); NAMES.forEach(N => (N.paths || []).forEach((P, k) => add('name ' + N.name, P, N.rides && N.rides[k], N.fades && N.fades[k] && N.fades[k].fa))); return out; },
  setTheta:th => { if (!MECH) return; MECH.set(th); SPOOLS[MECH.driver].angle = MECH.theta()*D2R*SPOOLS[MECH.driver].dir; settleQuantities(); updateModel(0); engine.updateMatrixWorld(true); rideLines(); },
  pose:(k, th) => MECH.pose(k, th).elements.slice(),
  position:() => POS && {k:POS.k, play:Q.play, stops:POS.stops, held:!!(HOLD && HOLD.play !== undefined), playing}, setPosition, standAt,
  gauges:() => GAUGES.map((g, i) => ({name:g.name, reads:gaugeSays(g, gaugeVal(i)), at:gaugeAt(i), handle:BYHAND[i] ? gaugeSet(i) : null})), setGauge,
  mech:() => MECH,
  // (for the checks) what a material has turned into, 0..1, and where the two ends of every spring tied to a moving part are now
  turns:() => TURNS.map(K => [K.by, +K.now().toFixed(3), '#' + K.m.uniforms.color.value.getHexString()]),
  springs:() => DATA.parts.flatMap(p => p.shapes.filter(s => s.type === 'coil' && s.held).map(s => { const o = NAMED[s.name].meshes[0], q = o.geometry.attributes.position, M0 = MOVERS[s.squeeze]; let a = 1e9, b = -1e9; for (let i=0;i<q.count;i++){ a = Math.min(a, q.getY(i)); b = Math.max(b, q.getY(i)); }
    return {name:s.name, from:a + s.wire, to:b - s.wire, wire:s.wire, turns:s.turns, held:s.held, rest:[s.from, s.to], moved:M0.v*M0.mv.shift[1]}; })),
  // a skin's openings and the water in the tanks (for the checks)
  gone:(name, s, ph) => { const S = shells.find(S => S.name === name && S.win); return S ? inWindow(S.win, s, ph*D2R) : null; },
  pools:() => POOLS.map(G => { const p = G.meshes[1].geometry.attributes.position.array, h = []; for (let i=0;i<p.length;i+=3) if (Math.abs(p[i+2]) > 1e-3) h.push(-p[i]);      // (where the tank is lower than the water, the surface has no width)
    return {by:G.sh.by, level:G.level(), low:Math.min(...h), high:Math.max(...h)}; }),
  names:()=>NAMES.map((N, i) => { const R = DATA.routes && DATA.routes[stateKey()]; return {name:N.name, part:N.id, shown:N.shown, planned:!!(R && R.names && R.names[i]), box:N.r, paths:N.paths, el:N.el}; }),
  frames:()=>FRAMES.map(F => ({el:F.el, step:F.f.step, drive:F.f.drive, on:F.on})), press:i=>pressFrame(FRAMES[i]),
  fact:()=>({shown:factShown, sel:cardSel(), ret:factReturn}), showFact,
  overview:()=>overview, pinned:()=>pinned, lens:()=>LENS ? LENS.state() : null,
  // the enlarged view: turned to an angle round the upright axis and a tilt, in degrees from the base view; what the canvas covers; whether it waits for the page's view
  turnTo:(a, e)=>{ if (close()){ viewAnim = null; turnTo(CAM.az + a*D2R, CAM.el + (e||0)*D2R); } }, cover:()=>[VR.x, VR.y, VR.w, VR.h], away:()=>!!ZM.home, freeTilt:()=>FREE_EL.map(e => (e - CAM.el)/D2R),
  zm:()=>({z:+ZM.z.toFixed(3), tz:+ZM.tz.toFixed(3), x:+ZM.x.toFixed(1), y:+ZM.y.toFixed(1), on:ZM.on}),
  // the piece it turns about and how far that is from the eye; the machine's outline where it is on the page now: left, top, right, bottom
  turnsAbout:()=>pivot ? {at:pivot.P.toArray(), page:projW(pivot.P), depth:ZM.dist - nearer(pivot.P)} : null, outline:()=>{ const O = outlineNow(), a = i => O.map(p => (p[i] - (i ? ZM.y : ZM.x))*ZM.z); return [Math.min(...a(0)), Math.min(...a(1)), Math.max(...a(0)), Math.max(...a(1))]; }, zoomAt:(x, y, z)=>zoomAt(x, y, z), leaveInspect:(v)=>leaveInspect(!!v),
  zoom:(x,y,k)=>{ if(!k){ fit(); return; } stage.style.transform='translate('+(-x*k)+'px,'+(-y*k)+'px) scale('+k+')'; scale=k; renderer.setPixelRatio((window.devicePixelRatio||1)*k); renderer.setSize(W,H,false); PXR.value = renderer.getPixelRatio(); },
  paintPictures:()=>{ if (!picT0) picT0 = performance.now(); PICQ.forEach(q => { if (!q.shown) paintPic(q, true); }); return PICQ.length; },
  side:()=>SIDE, notes:()=>PICQ.filter(q => q.notes).map(q => [q.name, q.notes.map(o => [o.n.text, o.r.map(v => +v.toFixed(1)), o.path && o.path.map(p => p.map(v => +v.toFixed(1)))])]),
  pictures:()=>PICQ.map(q => ({name:q.name, onPage:!q.last, done:!!q.shown, ms:q.ms, at:q.at, error:q.error || null})),
  selfCheck:()=>({seen:[...SELF.seen], problems:SELF.problems.slice()}),
  dbg:{parts, scene, renderer, LENS, camera, LAYER, Q, SPOOLS, NAMED}
};
