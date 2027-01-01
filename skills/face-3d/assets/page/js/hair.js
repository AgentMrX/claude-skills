// Hair as single strands: ribbons that always face the viewer, each with its own colour, highlight and shade.
// Strands thinner than a sample are drawn fewer but wider, so the whole keeps its thickness at any distance.
import * as THREE from 'three';
import { POSE, HASH, SH, ENV, LIGHTS, TONE } from './glsl.js';

const KIND = { scalp: 0, brow: 1, lash: 2, beard: 3 };

const STRAND = /* glsl */`
precision highp usampler2D;
attribute vec3 c0, c1;
attribute float tone;
uniform usampler2D tP;                            // points of all strands: place in the box; width and openness in one number
uniform sampler2D tM, tQ;                         // how the root moved and turned with the skin
uniform vec3 uMin, uMax;
uniform vec4 uBeard;                              // length in cm, darkness, share of grey, how much below the skin
uniform vec2 uPix, uBlk;
uniform float uWMax, uWide, uMinPx, uCut;
uniform int uK, uTexW, uMW;
varying vec3 vW, vT, vC, vVN;
varying vec2 vS, vX;
varying float vA, vO, vLen;
flat varying float vId;
${POSE}
float open_;
vec4 pt(int s, int j){
  int t = s*uK + clamp(j, 0, uK - 1);
  uvec4 u = texelFetch(tP, ivec2(t%uTexW, t/uTexW), 0);
  open_ = float(u.w & 255u)/255.;
  return vec4(mix(uMin, uMax, vec3(u.xyz)/65535.), float(u.w >> 8)/255.*uWMax);
}
void drop(){ vA = 0.; gl_Position = vec4(2., 2., 2., 1.); }
void main(){
  int s = gl_InstanceID, j = int(position.y + .5);
  float at = float(j), last = float(uK - 1), hs = fract(float(s)*.38196601);
  vec4 a = pt(s, j);
  vO = open_;
  vec4 r = pt(s, 0);
  vec3 t = pt(s, j + 1).xyz - pt(s, j - 1).xyz;
  vId = fract(float(s)*.61803398875);
  vLen = 0.;
  vX = vec2(1., 0.);
  float cut = uCut;
  #if KIND==3
    float full = distance(pt(s, 1).xyz, r.xyz)*last, len = min(uBeard.x*(.72 + .5*hs), full);
    if(len < .012){ drop(); return; }
    cut = len/max(full, 1e-4);
    vLen = len;
  #endif
  if(cut < .999){                                                                     // shorter hair: the same strand, cut off
    float g = at*cut;
    int g0 = int(floor(g));
    vec4 A = pt(s, g0), B = pt(s, g0 + 1);
    a = mix(A, B, g - float(g0));
    t = B.xyz - A.xyz;
    if(length(t) < 1e-5) t = a.xyz - pt(s, g0 - 1).xyz;
    a.w = r.w*(1. - .8*pow(at/last, 2.2));
  }
  ivec2 mt = ivec2(s%uMW, s/uMW);
  vec4 mv = texelFetch(tM, mt, 0), q = normalize(texelFetch(tQ, mt, 0));
  vec3 lo = qrot(q, a.xyz - r.xyz), root = r.xyz + mv.xyz;
  t = qrot(q, t);
  #if KIND==2
    float up = step(0., mv.w), shut = up*smoothstep(.15, 1., r.x > 0. ? uBlk.x : uBlk.y), le = length(lo.yz);
    if(shut > .001 && le > 1e-4){                                                      // lashes of a shut eye hang down
      float e0 = atan(lo.y, lo.z), e1 = mix(e0, -.62 + .22*clamp(e0, -1., 1.), shut), an = e0 - e1, cs = cos(an), sn = sin(an);
      le *= 1. - .17*shut;
      lo = vec3(lo.x*(1. - .42*shut), le*sin(e1), le*cos(e1) + .03*shut);
      t = vec3(t.x, t.y*cs - t.z*sn, t.y*sn + t.z*cs);
    }
  #endif
  float w = neckW(r.xyz);
  vec4 hq = poseQ(w);
  vec3 p = poseP(root + lo, hq, w);
  t = normalize(qrot(hq, t) + 1e-6);
  vW = p;
  vT = t;
  vS = vec2(position.x, at/last);
  vC = mix(c0*c0, c1*c1, at/last*cut);
  vVN = normalize(qrot(hq, (r.xyz - vec3(0., KIND == 3 ? -3. : 3.5, KIND == 3 ? 1. : -.5))*vec3(1.,1.,.9)));
  #if KIND==3
    vC = fract(float(s)*.7548777) < uBeard.z ? vec3(.42,.41,.39)*(.6 + .7*hs) : vC*uBeard.y;
  #endif
  vec4 view = viewMatrix*vec4(p, 1.);
  bool flatView = projectionMatrix[3][3] > .5;
  float pix = flatView ? uPix.y : uPix.y*-view.z, wm = max(max(pt(s, uK/3).w, r.w), 1e-5), least = pix*uMinPx*.30, keep = wm*uWide/least;
  vec3 tv = (viewMatrix*vec4(t, 0.)).xyz, side = normalize(cross(tv, flatView ? vec3(0.,0.,1.) : normalize(-view.xyz)) + 1e-6);
  #if KIND==0
    { float far = .80*(1. - smoothstep(.18, .55, wm*uWide/pix)), l = max(dot(vC, vec3(.2126,.7152,.0722)), 1e-4);
      // far away a strand takes the tone of its neighbours
      vC *= pow(mix(pow(l, .8), tone*tone, far), 1.25)/l;
      }
  #endif
  #if KIND==1
    vX = vec2(a.w*uWide*1.1*.5/pix, 0.);  // brow hairs: thinner than a pixel means see-through
    float hp = vX.x + .56;
    vX.y = position.x*hp;
    vA = 1.;
    view.xyz += side*position.x*hp*pix;
    gl_Position = projectionMatrix*view;
    return;
  #endif
  vA = smoothstep(-.05, .05, keep - vId*.95);
  if(vA <= 0.){ drop(); return; }
  view.xyz += side*position.x*max(wm*uWide, least)*clamp(a.w/wm, .12, 1.)*.5;
  gl_Position = projectionMatrix*view;
}`;

const PAINT = /* glsl */`
precision highp float;
varying vec3 vW, vT, vC, vVN;
varying vec2 vS, vX;
varying float vA, vO, vLen;
flat varying float vId;
uniform sampler2D uSSAO;
uniform vec4 uBeard, uHair;  // uHair: grey (-1 all dark, 1 all grey), gloss, tilt of the scales, width of the highlight
uniform vec3 uDye;
uniform vec2 uRes;
uniform float uAOK;
uniform int uSurf;
#define SH_TAPS 8
${HASH}${SH}${ENV}${LIGHTS}${TONE}
float bell(float b, float t){ return exp(-.5*t*t/(b*b))/(2.5066283*b); }
float Fr(float c){ return .0465 + .9535*pow(1. - c, 5.); }
// Marschner as Karis simplified it: light off the surface, through the strand, and once around inside it (the coloured second highlight)
vec3 fibre(vec3 base, vec3 L, vec3 V, vec3 T, float rough, float back, float gloss){
  float vl = dot(V, L), sl = clamp(dot(T, L), -1., 1.), sv = clamp(dot(T, V), -1., 1.), ctd = cos(.5*abs(asin(sv) - asin(sl)));
  vec3 Lp = L - sl*T, Vp = V - sv*T, S;
  float cp = dot(Lp, Vp)*inversesqrt(dot(Lp, Lp)*dot(Vp, Vp) + 1e-4), chp = sqrt(saturate(.5 + .5*cp)), tilt = uHair.z, b = rough*rough;
  float sa = sin(-2.*tilt), ca = cos(-2.*tilt), st = 2.*sa*(ca*chp*sqrt(max(0., 1. - sv*sv)) + sa*sv);
  S = vec3(bell(b*1.4142*max(chp, .12), sl + sv - st)*.25*chp*Fr(sqrt(saturate(.5 + .5*vl)))*gloss*2.*mix(1., back, saturate(-vl)));
  float a = ctd/(1.19 + .36*ctd*ctd), h = chp*(1. + a*(.6 - .8*cp)), f = Fr(ctd*sqrt(saturate(1. - h*h)));
  S += bell(b*.6, sl + sv - tilt)*sq(1. - f)*pow(base, vec3(.5*sqrt(max(0., 1. - h*a*h*a))/ctd))*exp(-3.65*cp - 3.98)*back;
  f = Fr(ctd*.5);
  S += bell(b*2., sl + sv - 4.*tilt)*sq(1. - f)*f*pow(base, vec3(.8/ctd))*exp(17.*cp - 16.78);
  return S;
}
void main(){
  if(uSurf != 0) discard;
  float n = ign(gl_FragCoord.xy + vId*31.), al = vA*(1. - smoothstep(.86, 1., vS.y)*.6), phi = n*6.2831853;
  #if KIND==1
    al = vA*saturate((min(vX.y + .55, vX.x) - max(vX.y - .55, -vX.x))/1.1);             // share of the pixel that the hair covers
    if(al < .03) discard;
  #else
    al = min(1., floor(al*4. + fract(n*7.13 + vId*13.7))*.25 + .001);
    if(al < .2) discard;
  #endif
  vec3 T = normalize(vT), V = normalize(cameraPosition - vW), VN = normalize(vVN), base = vC*uDye*(.8 + .4*fract(vId*7.3)), col = vec3(0.);
  if(KIND != 2 && uHair.x < 0.) base = mix(base, min(base, vec3(.0125,.0108,.0092)*(.35 + 1.9*sq(fract(vId*37.1)))),
    smoothstep(-.08, .08, -uHair.x*1.16 - fract(vId*91.73)));
  if(KIND != 2 && uHair.x > 0.) base = mix(base, max(base, vec3(.25,.248,.242)*(.45 + .9*fract(vId*37.1))),
    .92*smoothstep(-.08, .08, uHair.x*1.16 - fract(vId*91.73)));
  vec3 fn = normalize(V - T*dot(V, T)), sN = normalize(mix(fn, VN, KIND == 0 ? .62 : .85));
  float gloss = uHair.y*(KIND == 0 ? 1. : KIND == 3 ? .55 : KIND == 1 ? .10 : .22), ro;
  #if KIND==0
    ro = mix(.12, 1., smoothstep(0., .45, vO));  // dark between the locks, light where the strand lies open
  #elif KIND==3
    ro = mix(1. - .72*smoothstep(.12, .95, uBeard.x), 1., smoothstep(0., .75, vS.y*vLen/max(min(uBeard.x, 1.6), .05)));
  #else
    ro = mix(.8, 1., vS.y);
  #endif
  float shade = mix(1., texture2D(uSSAO, gl_FragCoord.xy/uRes).r, uAOK*(KIND == 0 ? .35 : .7));
  ro *= shade;
  for(int i=0; i<NL; i++){
    vec3 L = uLDir[i];
    float s, back;
    #if KIND==2
      s = max(shadowOf(i, vW, VN, phi), .12);
      back = s*.5;
    #else
      float o = 0.;
      for(int k=0; k<4; k++){ vec2 q = vogel(k, 4, phi)*.10; o += occlOf(i, vW + vec3(q.x, q.y, q.x*q.y) + L*.06); }
      o *= .25;                                                                        // cm of hair and head between here and the lamp
      s = i < 2 ? exp(-o*2.6)*.92 + .08*exp(-o*.6) : .55;
      back = i < 2 ? exp(-o*3.) : .2;
      if(KIND == 0) s *= smoothstep(-.30, .42, dot(VN, L))*(i < 2 ? mix(1., ro, .35) : ro);
      if(KIND == 1 && i < 2){ s = max(exp(-o*1.3), .12); back = s*.5; }
    #endif
    vec3 lc = uLCol[i]*3.14159*s*mix(ro, 1., .35);
    float wrap = saturate((dot(sN, L) + .55)/1.9375), rough = KIND == 0 ? uHair.w + .10*fract(vId*3.7) : .34 + .10*fract(vId*3.7);
    col += lc*(fibre(max(base, vec3(.004)), L, V, T, rough, back, gloss)*saturate(dot(VN, L)*1.6 + .75) + base*wrap*.3024);
  }
  col += shIrr(sN)*ro*base*.8;
  if(KIND == 0) col += shIrr(VN)*mix(vec3(dot(base, LUM)), base, .5)*.05*mix(.45, 1., shade);  // light scattered between the strands
  col += envAt(reflect(-V, normalize(mix(fn, VN, .35))), .55)*.030*gloss*ro*(.6 + .4*fract(vId*5.1));
  gl_FragColor = vec4(studioTone(col), saturate(al));
}`;

const v3 = a => new THREE.Vector3(...a), A = v3([0, 0, 0]), B = v3([0, 0, 0]), C = v3([0, 0, 0]), X = v3([0, 0, 0]), Y = v3([0, 0, 0]),
  Z = v3([0, 0, 0]);
const M = new THREE.Matrix4(), Q0 = new THREE.Quaternion(), Q1 = new THREE.Quaternion();

/** turn of a triangle: x along its first edge, z out of it */
function frame(a, b, c, q) {
  X.subVectors(b, a).normalize();
  Z.crossVectors(X, Y.subVectors(c, a)).normalize();
  Y.crossVectors(Z, X);
  return q.setFromRotationMatrix(M.makeBasis(X, Y, Z));
}

/** one group of strands (hair of the head, brows, lashes, beard) with its picture and its shadow */
export class Strands {
  /** one group of strands (hair, brows, lashes or beard) as ribbons that are built in the vertex shader */
  constructor(U, pack, g, own, phone) {
    const { get } = pack, k = g.points, n = phone && g.name === 'scalp' ? Math.ceil(g.count / 2) : g.count, kind = KIND[g.name] ?? 0;
    Object.assign(this, { name: g.name, n, kind, tri: get(g.tri), bary: get(g.bary), sleeping: new Uint8Array(n).fill(1) });
    const W = 4096 - 4096 % k, H = Math.ceil(n * k / W), a = new Uint16Array(W * H * 4), pos = get(g.pos), wd = get(g.width),
      op = get(g.open);
    for (let i = 0; i < n * k; i++) {
      a[i * 4] = pos[i * 3];
      a[i * 4 + 1] = pos[i * 3 + 1];
      a[i * 4 + 2] = pos[i * 3 + 2];
      a[i * 4 + 3] = wd[i] * 256 + op[i];
    }
    const tP = new THREE.DataTexture(a, W, H, THREE.RGBAIntegerFormat, THREE.UnsignedShortType);
    tP.internalFormat = 'RGBA16UI';
    tP.needsUpdate = true;
    const mw = 512, mh = Math.ceil(n / mw), tex = d => { const t = new THREE.DataTexture(d, mw, mh, THREE.RGBAFormat, THREE.FloatType);
      t.needsUpdate = true; return t; };
    this.mv = new Float32Array(mw * mh * 4);
    this.qt = new Float32Array(mw * mh * 4);
    for (let i = 0; i < n; i++) this.qt[i * 4 + 3] = 1;
    this.tM = tex(this.mv);
    this.tQ = tex(this.qt);
    const geo = new THREE.InstancedBufferGeometry(), strip = [], idx = [];
    for (let j = 0; j < k; j++) {
      strip.push(-1, j, 0, 1, j, 0);
      if (j) idx.push(j * 2 - 2, j * 2 - 1, j * 2, j * 2 - 1, j * 2 + 1, j * 2);
    }
    geo.setAttribute('position', new THREE.Float32BufferAttribute(strip, 3));
    geo.setIndex(idx);
    for (const [key, size] of [['c0', 3], ['c1', 3], ['tone', 1]]) geo.setAttribute(key, new THREE.InstancedBufferAttribute(get(g[key]),
      size, true));
    geo.instanceCount = n;
    this.geo = geo;
    this.u = { tP: { value: tP }, tM: { value: this.tM }, tQ: { value: this.tQ }, uMin: { value: v3(g.box[0]) },
      uMax: { value: v3(g.box[1]) }, uWMax: { value: g.wmax },
      uK: { value: k }, uTexW: { value: W }, uMW: { value: mw }, uWide: { value: n < g.count ? Math.SQRT2 : 1 },
        uMinPx: { value: kind === 0 ? 1.25 : 1.1 },
      uCut: { value: 1 }, uDye: { value: new THREE.Vector3(1, 1, 1) } };
    const make = (frag, more) => new THREE.ShaderMaterial({ vertexShader: STRAND, fragmentShader: frag, side: THREE.DoubleSide,
      defines: { KIND: kind },
      uniforms: { ...U, ...own, ...this.u }, ...more });
    this.mesh = new THREE.Mesh(geo, make(PAINT, kind === 1 ? { transparent: true, depthWrite: false } : { alphaToCoverage: true }));
    this.shadow = new THREE.Mesh(geo, make('varying float vA; void main(){ if(vA < .5) discard; gl_FragColor = vec4(1.); }', {}));
    for (const m of [this.mesh, this.shadow]) m.frustumCulled = false;
    this.mesh.renderOrder = 2;
  }

  /** share of the strands that is drawn: the order in the pack is mixed, so any first part is an even thinning */
  share(f) { this.geo.instanceCount = Math.ceil(this.n * f); }

  /** roots move and turn with the triangle of skin they grow from */
  follow(shape) {
    const { pos, rest } = shape.part.skin, { tri, bary, mv, qt, n, sleeping } = this, lash = this.kind === 2;
    let changed = false;
    for (let i = 0; i < n; i++) {
      const a = tri[i * 3] * 3, b = tri[i * 3 + 1] * 3, c = tri[i * 3 + 2] * 3;
      let far = 0;
      for (let q = 0; q < 3; q++) far = Math.max(far, Math.abs(pos[a + q] - rest[a + q]), Math.abs(pos[b + q] - rest[b + q]),
        Math.abs(pos[c + q] - rest[c + q]));
      if (far < 2e-3 && sleeping[i]) continue;                      // most of the scalp never moves
      const wa = bary[i * 3] / 255, wb = bary[i * 3 + 1] / 255, wc = bary[i * 3 + 2] / 255, sum = wa + wb + wc || 1, o = i * 4;
      sleeping[i] = far < 2e-3 ? 1 : 0;
      changed = true;
      for (let q = 0; q < 3; q++) mv[o + q] = ((pos[a + q] - rest[a + q]) * wa + (pos[b + q] - rest[b + q]) * wb
        + (pos[c + q] - rest[c + q]) * wc) / sum;
      if (lash) {
        const E = shape.eye[rest[a] > 0 ? 'L' : 'R'], u = A.fromArray(rest, a).sub(X.set(...E.c)), v = B.copy(u).add(Y.fromArray(mv, o));
        // a lid pulled wide open tilts its lashes less
        const up = u.y > (shape.lidMiddle?.[rest[a] > 0 ? 'L' : 'R'] ?? 0), f = up && v.y > u.y ? .3 : 1;
        mv[o + 3] = up ? 1 : -1;
        Q1.identity().slerp(Q0.setFromUnitVectors(u.normalize(), v.normalize()), f);
      } else {
        frame(A.fromArray(rest, a), B.fromArray(rest, b), C.fromArray(rest, c), Q0).invert();
        frame(A.fromArray(pos, a), B.fromArray(pos, b), C.fromArray(pos, c), Q1).multiply(Q0);
      }
      Q1.toArray(qt, o);
    }
    if (changed || !this.ready) this.tM.needsUpdate = this.tQ.needsUpdate = this.ready = true;
  }
}
