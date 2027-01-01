// The eyes: white, iris behind a clear bulging front that bends the light, the shade of the lids and lashes, and the mirrored lamps.
import * as THREE from 'three';
import { HASH, SH, ENV, LIGHTS, TONE, SURF } from './glsl.js';
import { flat } from './pack.js';

const VERT = /* glsl */`
varying vec3 vP, vW, vN;
varying mat3 vM;
void main(){
  vec4 w = modelMatrix*vec4(position, 1.);
  vP = position;
  vW = w.xyz;
  vM = mat3(modelMatrix);
  vN = vM*normal;
  gl_Position = projectionMatrix*viewMatrix*w;
}`;

const FRAG = /* glsl */`
precision highp float;
varying vec3 vP, vW, vN;
varying mat3 vM;
uniform sampler2D uIris, uWhite, uSSAO;
uniform mat4 uHeadInv;                            // world -> head
uniform vec3 uC;                                  // middle of the ball in the head
uniform vec4 uEyeLook;  // brightness of the white, of the iris, strength of the mirrored lamps, iris in film light
uniform vec2 uLidX, uRes;
uniform float uLidU[9], uLidL[9], uR, uIR, uIrisZ, uPupil, uTexPupil, uSide, uAOK, uFlesh;
#define SH_TAPS 12
${SURF}${HASH}${SH}${ENV}${LIGHTS}${TONE}
float rnd(vec2 p){ return fract(sin(dot(p, vec2(41.7,289.3)))*43758.5453); }
float noise(vec2 p){
  vec2 i = floor(p), f = fract(p);
  f = f*f*(3. - 2.*f);
  return mix(mix(rnd(i), rnd(i + vec2(1,0)), f.x), mix(rnd(i + vec2(0,1)), rnd(i + vec2(1,1)), f.x), f.y);
}
void main(){
  vec3 N = normalize(vN), V = normalize(cameraPosition - vW), hp = (uHeadInv*vec4(vW, 1.)).xyz - uC;
  mat3 toHead = mat3(uHeadInv);
  float phi = ign(gl_FragCoord.xy)*6.2831853, rr = length(vP.xy)/uIR;
  if(vP.z < 0.) rr = 3.;

  // where the lids are now: distance to the upper and the lower edge
  float wide = uLidX.y - uLidX.x, ux = saturate((hp.x - uLidX.x)/wide), lx = ux*7.999, f = fract(lx);
  int k = int(lx);
  float yu = mix(uLidU[k], uLidU[k+1], f), yl = mix(uLidL[k], uLidL[k+1], f), du = yu - hp.y, dl = hp.y - yl;
  float inner = (uSide > 0. ? ux : 1. - ux)*wide, outer = wide - inner, ends = min(ux, 1. - ux);
  float hairs = noise(vec2(hp.x*19. + hp.y*5., hp.y*2.3)), da = max(du - .06*hairs, 0.);
  float ao = exp(-.55*exp(-da/.06) - .85*exp(-da/.24))*mix(.84, 1., smoothstep(-.02, .09, dl))*mix(.45, 1., smoothstep(-.02, .42, yu - yl));
  ao *= mix(1., texture2D(uSSAO, gl_FragCoord.xy/uRes).r, uAOK*.6);
  float aside = smoothstep(.38, .75, abs((toHead*V).x));                              // from the side one looks in under the lashes
  ao *= mix(1., mix(mix(.50, .85, aside), 1., smoothstep(.02, .60, da)), smoothstep(.42, .78, uSide > 0. ? ux : 1. - ux));

  // white: from the photo, duller and pinker towards the corners, flesh in the inner corner, moist edge of the lower lid
  float ang = acos(clamp(normalize(vP).z, -1., 1.))/1.5707963;
  vec2 dir = normalize(vP.xy + 1e-6);
  vec3 white = texture2D(uWhite, .5 + .5*vec2(dir.x, -dir.y)*min(ang, 1.)).rgb*uEyeLook.x;
  white = min(white, vec3(.60,.57,.55)*uEyeLook.x);                                    // no eye is as white as paper
  white *= mix(vec3(.62,.54,.52), vec3(1.), smoothstep(0., .15, ends))*mix(vec3(.82,.75,.74), vec3(1.), smoothstep(-.02, .36, ends));
  float ci = inner + .07*(noise(hp.xy*11.) - .5), flesh = 1. - smoothstep(.24, .40, ci);
  vec3 pink = vec3(.40,.17,.145)*uFlesh;
  white = mix(white*mix(vec3(.98,.80,.80), vec3(1.), smoothstep(.36, .72, inner)), pink*(.72 + .56*noise(hp.xy*24.)), flesh);
  white = mix(white, pink, .6*(1. - smoothstep(.02, .24, outer + .05*(noise(hp.xy*15.) - .5))));
  float edge = (1. - smoothstep(.015, .065, dl))*.8;
  white = mix(white, vec3(.42,.22,.19)*uFlesh, edge*(1. - flesh));

  // iris: the view bends at the clear front and meets a flat disc behind it
  vec3 vl = transpose(vM)*V, nl = normalize(transpose(vM)*N), bent = refract(-vl, nl, 1./1.336);
  vec3 ip = vP + bent*max((uIrisZ - vP.z)/min(bent.z, -.05), 0.);
  float ir = length(ip.xy)/uIR, a = atan(ip.y, ip.x), rp = uPupil;
  float rm = ir < rp ? ir/rp*uTexPupil : mix(uTexPupil, 1., (ir - rp)/(1. - rp));     // the pupil opens, the fibres stretch with it
  vec3 iris = texture2D(uIris, vec2(cos(a), -sin(a))*min(rm, 1.)*.5 + .5).rgb*uEyeLook.y*(uCam < .5 ? uEyeLook.w : 1.);
  iris = mix(vec3(.004), iris, smoothstep(rp - .035, rp + .045, ir));
  iris *= 1. - .45*.6*smoothstep(.86, 1.02, ir);
  vec3 dw = toHead*(vM*(ip - vP));
  float irisAo = mix(.22, 1., smoothstep(-.04, .50, du - dw.y - .09*hairs));
  float far = smoothstep(.12, .55, -dot(vP.xy, vl.xy)/uIR)*(1. - smoothstep(1.05, 1.16, rr));
  float lim = smoothstep(.90, 1.085, rr)*(1. - far);                                   // soft change from iris to white
  iris *= 1. - .55*far*smoothstep(.75, 1., rr);

  // light
  float s0 = 1.;
  vec3 col = vec3(0.), shine = vec3(0.), axis = vM*vec3(0.,0.,1.), Ns = normalize(mix(N, axis, .25));
  for(int i=0; i<NL; i++){
    vec3 L = uLDir[i], H = normalize(L + V), lc = uLCol[i]*shadowOf(i, vW, N, phi);
    if(i == 0) s0 = lc.g/max(uLCol[0].g, 1e-3);
    col += lc*saturate((vec3(dot(Ns, L)) + vec3(.42,.30,.25))/vec3(1.42,1.30,1.25))*white*lim*ao;
    vec2 ld = normalize((transpose(vM)*L).xy + 1e-4);
    float glow = .80 + .40*pow(saturate(.5 - .5*dot(ip.xy/uIR, ld)), 1.6);  // the front gathers light on the far side of the iris
    col += lc*saturate(dot(axis, L)*.75 + .25)*iris*glow*(1. - lim)*irisAo*mix(1., ao, .35);
    float nh = saturate(dot(N, H)), al = .0016 + uLSize[i]*.02, D = al/(3.14159*sq(nh*nh*(al - 1.) + 1.));
    shine += lc*min(D, 40.)*(.02 + .98*pow(1. - saturate(dot(V, H)), 5.))*saturate(dot(N, L))*(i == 0 ? .06 : .25)*uEyeLook.z;
  }
  vec3 amb = shIrr(Ns)*ao;
  col += mix(shIrr(Ns)*irisAo*mix(1., ao, .35)*iris*.9, amb*white, lim);

  // what the wet front mirrors: the soft boxes, but not what brow, nose and temple hide
  vec2 wob = vec2(noise(vP.xy*9.), noise(vP.yx*9. + 4.)) - .5, bump = vec2(noise(hp.xy*21.), noise(hp.yx*21. + 5.)) - .5;
  vec3 Nw = normalize(N + vM*vec3(wob*.05*lim + bump*flesh*lim*1.2, 0.)), R = reflect(-V, Nw), Rh = toHead*R;
  float F = .022 + .978*pow(1. - saturate(dot(Nw, V)), 5.);
  vec3 ref = envAt(R, .07 + .10*lim)*(1. - .88*smoothstep(.45, .80, Rh.y))*uEyeLook.z;
  ref = mix(ref, shIrr(-R)*vec3(.20,.125,.10), smoothstep(0., .3, -uSide*Rh.x)*(1. - smoothstep(.36, .60, Rh.z/length(Rh.xz))));
  ref *= 1. - .95*lim*smoothstep(.2, .5, uSide*Rh.x)*(1. - smoothstep(0., .45, Rh.z));
  shine += ref*F*smoothstep(-.04, .10, du - R.y*.02)*smoothstep(-.03, .06, dl)*mix(mix(.35, .04, lim), 1., ao)*1.5;
  shine *= 1. - .65*far;
  float wetLine = exp(-sq((dl - .050)/.014))*smoothstep(.55, .85, noise(vec2(hp.x*23. + 3., 1.5)))*smoothstep(.35, .75,
    noise(vec2(hp.x*9., 7.5)));
  shine += shIrr(vec3(0.,.5,.86))*wetLine*.30;
  col += shine;
  if(uSurf == 1) col = CLAY*(shIrr(N) + uLCol[0]*saturate(dot(N, uLDir[0]))*s0)*ao*mix(1., .72, 1. - smoothstep(.98, 1.02, rr));
  if(uSurf == 2) col = NIGHT*.8*(1. + 3.*shIrr(N)*ao)*(1. + .9*(1. - smoothstep(0., .05, abs(rr - 1.))));
  gl_FragColor = vec4(studioTone(col), 1.);
}`;

/** ball with the bulge of the clear front, +z = the way it looks; dense rings in front */
function ball(E) {
  const prof = E.prof, at = a => { const q = a * 60 / Math.PI, i = Math.min(prof.length - 2, q | 0); return prof[i]
    + (prof[i + 1] - prof[i]) * (q - i); };
  const pos = [], idx = [], n = 96;
  for (let i = 0; i <= n; i++) {
    const u = i / n, a = Math.PI * (.45 * u + .55 * u ** 3) * .98, r = at(a);
    for (let j = 0; j <= n; j++) {
      const t = j / n * 2 * Math.PI;
      pos.push(r * Math.sin(a) * Math.cos(t), r * Math.sin(a) * Math.sin(t), r * Math.cos(a));
      if (i < n && j < n) {
        const p = i * (n + 1) + j, q = p + n + 1;
        idx.push(p, q, q + 1, p, q + 1, p + 1);
      }
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  const N = g.attributes.normal, v = new THREE.Vector3(), w = new THREE.Vector3();
  for (let i = 0; i <= n; i++) {                                    // first and last column are the same line of the ball
    const a = i * (n + 1), b = a + n;
    v.fromBufferAttribute(N, a).add(w.fromBufferAttribute(N, b)).normalize();
    if (i === 0) for (let j = 0; j <= n; j++) N.setXYZ(j, 0, 0, 1);
    else for (const k of [a, b]) N.setXYZ(k, v.x, v.y, v.z);
  }
  return g;
}

/** both eyes as children of the head; aim() turns them, lids() tells them where the lids are */
export class Eyes {
  /** both eyes with their wet edge, hung into the group of the head */
  constructor(U, pack, shape, head) {
    this.shape = shape;
    this.e = {};
    const flesh = Math.sqrt(U.uTone.value.dot(new THREE.Vector3(.2126, .7152, .0722)) / .26);
    for (const s of ['L', 'R']) {
      const E = shape.eye[s], tex = (k, d) => ({ value: pack.tex(E.tex[k]) || d }), val = value => ({ value });
      const u = { uIris: tex('iris', flat(96, 62, 40, true)), uWhite: tex('sclera', flat(196, 186, 178, true)),
        uC: val(new THREE.Vector3(...E.c)), uR: val(E.r),
        uIR: val(E.irisR), uIrisZ: val(E.irisZ), uPupil: val(E.pupil), uTexPupil: val(E.texPupil || E.pupil),
          uSide: val(s === 'L' ? 1 : -1), uLidX: val(new THREE.Vector2(-1, 1)),
        uLidU: val(new Float32Array(9)), uLidL: val(new Float32Array(9)), uFlesh: val(flesh) };
      const mesh = new THREE.Mesh(ball(E), new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG,
        uniforms: { ...U, ...u } }));
      mesh.position.set(...E.c);
      mesh.frustumCulled = false;
      head.add(mesh);
      this.e[s] = { mesh, u, E };
    }
  }

  /** where each eye looks, in degrees */
  aim(gaze) {
    for (const s of ['L', 'R']) this.e[s].mesh.rotation.set(-gaze[s][1] * Math.PI / 180, gaze[s][0] * Math.PI / 180, 0, 'YXZ');
  }

  /** opening of the pupil: 1 = as in the videos */
  pupil(k) {
    for (const s of ['L', 'R']) this.e[s].u.uPupil.value = Math.min(.72, Math.max(.12, this.e[s].E.pupil * k));
  }

  /** take over the lines of the lids after the face has moved */
  lids() {
    for (const s of ['L', 'R']) {
      const l = this.shape.lidLine(s), u = this.e[s].u;
      u.uLidX.value.set(...l.x);
      u.uLidU.value.set(l.up);
      u.uLidL.value.set(l.lo);
    }
  }
}
