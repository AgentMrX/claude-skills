// Teeth, gums, tongue, clothes and glasses: one plain shaded surface with a few numbers per part, and the clear lens.
import * as THREE from 'three';
import { HASH, SH, ENV, LIGHTS, TONE, SHINE, SURF } from './glsl.js';

const VERT = /* glsl */`
attribute vec2 ao;
attribute float part;
varying vec3 vW, vN, vO;
varying vec2 vAO;
flat varying float vPart;
uniform float uBreathe;
void main(){
  vec3 p = position;
  p.y += uBreathe;
  vec4 w = modelMatrix*vec4(p, 1.);
  vW = w.xyz;
  vN = mat3(modelMatrix)*normal;
  vO = position;
  vAO = ao;
  vPart = part;
  gl_Position = projectionMatrix*viewMatrix*w;
}`;

const FRAG = /* glsl */`
precision highp float;
varying vec3 vW, vN, vO;
varying vec2 vAO;
flat varying float vPart;
uniform sampler2D uSSAO;
uniform vec4 uCol[8], uFeel[8];                   // per part: colour and clear coat; roughness, metal, sheen, fine bumps
uniform vec2 uRes, uCut;
uniform float uAOK, uOpen, uFade, uMouth;
#define SH_TAPS 12
${SURF}${HASH}${SH}${ENV}${LIGHTS}${TONE}${SHINE}
float cell(vec3 p){ return fract(sin(dot(p, vec3(17.1,59.7,113.5)))*43758.5453); }
float noise(vec3 p){
  vec3 i = floor(p), f = fract(p);
  f = f*f*(3. - 2.*f);
  float r = 0.;
  for(int k=0; k<8; k++){ vec3 o = vec3(k&1, (k>>1)&1, (k>>2)&1), w = mix(1. - f, f, o); r += w.x*w.y*w.z*cell(i + o); }
  return r;
}
void main(){
  int k = int(vPart + .5);
  vec4 c = uCol[k], m = uFeel[k];
  float fade = uFade*smoothstep(uCut.x, uCut.y, vO.y);
  if(fade < 1. && ign(gl_FragCoord.xy) > fade) discard;
  vec3 V = normalize(cameraPosition - vW), gN = normalize(vN)*(gl_FrontFacing ? 1. : -1.), N = gN;
  float phi = ign(gl_FragCoord.xy)*6.2831853, rough = m.x, ao = mix(1., texture2D(uSSAO, gl_FragCoord.xy/uRes).r, uAOK);
  if(m.w > 0. && uSurf == 0){                                                         // woven or wet surface: small irregular bumps
    float d = max(length(fwidth(vO))*3., 1e-4), fine = 1. - smoothstep(.05, .22, d);
    vec3 q = vO*mix(16., 7., uMouth), g = vec3(noise(q + vec3(.3,0.,0.)), noise(q + vec3(0.,.3,0.)), noise(q + vec3(0.,0.,.3))) - noise(q);
    N = normalize(gN - (g - gN*dot(g, gN))*m.w*fine*3.);
  }
  float in_ = 1.;                                                                       // how much light finds its way into the mouth
  vec3 alb = c.rgb*(uMouth > .5 ? 1. : .97 + .06*noise(vO*.8));
  if(uMouth > .5){  // inside the mouth: dark while it is shut, depth stays dark
    float front = smoothstep(7., 10., vO.z);
    float open_ = smoothstep(0., .34, uOpen);                                           // 5 mm between the lips already show the front teeth
    in_ = mix(.06, 1., smoothstep(4., 9.2, vO.z))*mix(.25, 1., mix(uOpen, open_, front));
    ao = mix(1., ao, .7)*mix(pow(saturate(mix(vAO.x, vAO.y, uOpen)), .7), 1., mix(.55*uOpen, .75*open_, front)*front)*in_;
    alb = mix(dot(alb, LUM)*vec3(1.25,.90,.76), alb, smoothstep(5.8, 9.4, vO.z));  // side teeth stand in the red light of the mouth
  }
  if(uSurf == 1) alb = CLAY;
  if(uSurf == 2) alb = NIGHT;
  float metal = uSurf == 0 ? m.y : 0., coat = uSurf == 0 ? c.a : 0., ndv = clamp(dot(N, V), .001, 1.);
  vec3 F0 = mix(vec3(.04), alb, metal), body = alb*(1. - metal), dif = vec3(0.), spc = vec3(0.);
  for(int i=0; i<NL; i++){
    vec3 L = uLDir[i], H = normalize(L + V);
    float nl = dot(N, L), wrap = uMouth*.25, w = saturate((nl + wrap)/(1. + wrap)), s = w > 0. ? shadowOf(i, vW, gN, phi) : 0.;
    if(uMouth > .5) s = max(s, .60*smoothstep(0., .34, uOpen)*smoothstep(7.5, 10., vO.z));
    dif += uLCol[i]*w*s*mix(1., ao, uMouth > .5 ? 1. : .5);
    if(nl <= 0.) continue;
    float nh = saturate(dot(N, H)), F = pow(1. - saturate(dot(V, H)), 5.);
    vec3 lc = uLCol[i]*3.14159*nl*s*mix(1., ao, .7)*in_*in_;
    spc += lc*(F0 + (1. - F0)*F)*lobe(rough, uLSize[i], nl, ndv, nh);
    if(coat > 0.) spc += lc*(.04 + .96*F)*lobe(.10, uLSize[i]*.4, nl, ndv, nh)*coat;
  }
  dif += shIrr(N)*ao;
  if(m.z > 0. && uSurf == 0) dif += (shIrr(N)*ao + uLCol[0]*.15)*pow(1. - ndv, 3.)*m.z*1.6;       // cloth: the fuzz at its edge
  vec3 R = reflect(-V, N);
  spc += envAt(R, rough)*envBrdf(F0, rough, ndv)*ao*(uMouth > .5 ? .5*in_ : 1.);
  if(coat > 0.) spc += envAt(R, .03)*(.04 + mix(.96, .30, uMouth)*pow(1. - ndv, 5.))*coat*ao*in_;
  if(uSurf == 2) spc *= .3;
  gl_FragColor = vec4(studioTone(body*dif + spc), 1.);
}`;

/** shared by all plain parts. rows: per part {color, coat, rough, metal, sheen, bumps} */
export function makeThing(U, rows, more = {}) {
  const fill = f => Array.from({ length: 8 }, (_, i) => new THREE.Vector4(...f(rows[Math.min(i, rows.length - 1)])));
  return new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, side: more.side ?? THREE.DoubleSide,
    uniforms: { ...U, uCol: { value: fill(r => [...r.color, r.coat || 0]) },
      uFeel: { value: fill(r => [r.rough ?? .5, r.metal || 0, r.sheen || 0, r.bumps || 0]) },
      uCut: { value: new THREE.Vector2(...(more.cut || [-1e4, -9999])) }, uFade: { value: 1 }, uMouth: { value: more.mouth ? 1 : 0 },
      uBreathe: more.breathe ? U.uBreath : { value: 0 } } });
}

/** thin lens: lets the light pass, both faces mirror, the coating leaves a blue-violet rest */
export function makeLens(U, tint = 0) {
  return new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneMinusSrcAlphaFactor, uniforms: { ...U, uFade: { value: 1 }, uTint: { value: tint } },
    vertexShader: `varying vec3 vW, vN;
      void main(){
        vec4 w = modelMatrix*vec4(position, 1.); vW = w.xyz; vN = mat3(modelMatrix)*normal;
        gl_Position = projectionMatrix*viewMatrix*w; }`,
    fragmentShader: /* glsl */`
      precision highp float;
      varying vec3 vW, vN;
      uniform float uFade, uTint;
      ${SURF}${HASH}${ENV}${TONE}
      void main(){
        vec3 N = normalize(vN), V = normalize(cameraPosition - vW);
        if(dot(N, V) < 0.) N = -N;
        float f = pow(1. - saturate(dot(N, V)), 5.);
        vec3 a = envAt(reflect(-V, N), 0.)*(vec3(.0036,.0040,.0066) + .96*f), b = envAt(reflect(-V, normalize(N + vec3(.05,.07,0.))),
          .02)*(vec3(.0030,.0032,.0074) + .90*f);
        vec3 tone = studioTone(a + b);
        float al = max(saturate(.028 + f*.9), uTint*.86);
        if(uSurf != 0){ al *= .5; tone = vec3(dot(tone, LUM))*.45; }
        gl_FragColor = vec4((tone + vec3(.0008,.0011,.0010))*uFade, al*uFade);
      }` });
}
