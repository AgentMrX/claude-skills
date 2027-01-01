// One picture: two shadow maps, soft shade in corners, the head itself, then colour, grain and glass on top.
import * as THREE from 'three';
import { HASH } from './glsl.js';
import { Glass, GLASS } from './glass.js';

const EXT = 46, RANGE = 120;                                       // cm: width and depth of the space that the shadows cover

/** draws one shader over the whole picture */
export class Quad {
  /** one triangle that covers the whole picture */
  constructor(renderer) {
    this.r = renderer;
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
    this.mesh.frustumCulled = false;
    this.scene = new THREE.Scene();
    this.scene.add(this.mesh);
    this.cam = new THREE.Camera();
  }

  /** material that works on a finished picture */
  make(frag, uniforms) {
    return new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms,
      fragmentShader: `precision highp float; varying vec2 vU;\n${frag}`,
      vertexShader: 'varying vec2 vU; void main(){ vU = uv; gl_Position = vec4(position.xy, 1., 1.); }' });
  }

  /** run one such material into a target */
  draw(mat, target) {
    this.mesh.material = mat;
    this.r.setRenderTarget(target);
    this.r.render(this.scene, this.cam);
  }
}

const SPACE = /* glsl */`
uniform sampler2D tD;
uniform vec4 uProj;                               // the four numbers of the lens
uniform vec2 uS, uNF;                             // size, near and far
float depthAt(vec2 u){ return uNF.x*uNF.y/(uNF.y - texture2D(tD, u).r*(uNF.y - uNF.x)); }
vec3 viewAt(vec2 u){ float z = depthAt(u); return vec3((u*2. - 1. + uProj.zw)*z/uProj.xy, -z); }
`;

const SHADE = /* glsl */`
void main(){
  if(texture2D(tD, vU).r >= .99999){ gl_FragColor = vec4(1.); return; }
  vec3 p = viewAt(vU);
  vec2 t = 1./uS;
  vec3 r = viewAt(vU + vec2(t.x, 0.)) - p, l = p - viewAt(vU - vec2(t.x, 0.)), u = viewAt(vU + vec2(0., t.y)) - p,
    d = p - viewAt(vU - vec2(0., t.y));
  vec3 n = normalize(cross(abs(r.z) < abs(l.z) ? r : l, abs(u.z) < abs(d.z) ? u : d));
  p += n*.015;
  float phi = ign(gl_FragCoord.xy)*6.2831853, R = 1.9, a = 0., sr = clamp(R*uProj.y/(-p.z*2.), 4.*t.y, .16);
  for(int i=0; i<TAPS; i++){
    vec3 q = viewAt(vU + vogel(i, TAPS, phi)*sr*vec2(uS.y/uS.x, 1.)) - p;
    float dd = dot(q, q);
    a += max(0., dot(q, n)/sqrt(dd + 1e-5) - .10)*max(0., 1. - dd/(R*R));
  }
  gl_FragColor = vec4(vec3(saturate(1. - a/float(TAPS)*2.3)), 1.);
}`;

const SOFTEN = /* glsl */`
uniform sampler2D tA;
void main(){
  float z = depthAt(vU), s = 0., w = 0.;
  for(int y=-2; y<=2; y++) for(int x=-2; x<=2; x++){
    vec2 u = vU + vec2(x, y)/uS;
    float k = exp(-abs(depthAt(u) - z)*3.) + 1e-4;
    s += texture2D(tA, u).r*k;
    w += k;
  }
  gl_FragColor = vec4(vec3(s/w), 1.);
}`;

const LAST = /* glsl */`
uniform sampler2D tC;
uniform float uT, uGrain;
uniform vec2 uGrade;                              // contrast, colour
float dice(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233)))*43758.5453); }
vec3 enc(vec3 c){ return mix(c*12.92, 1.055*pow(max(c, 0.), vec3(1./2.4)) - .055, step(.0031308, c)); }
vec3 grade(vec3 c){
  float l = dot(c, LUM), hi = max(max(c.r, c.g), c.b), st = hi > 0. ? 1. - min(min(c.r, c.g), c.b)/hi : 0.;
  c = max(l + (c - l)*(1. + uGrade.y*(uGrade.y > 0. ? 1.1*(1. - min(st, 1.)) : 1.)), 0.);      // weak colours gain most: skin stays skin
  vec3 q = saturate(c), e = q*q*(3. - 2.*q);
  return uGrade.x > 0. ? mix(c, mix(q, e, 1.35), uGrade.x*.85) : mix(c, .40 + (c - .40)*.45, -uGrade.x);
}
${GLASS}
void main(){
  vec2 p = gl_FragCoord.xy;
  vec3 c = grade(enc(texture2D(tC, vU).rgb));
  if(uGN > 0) c = liquid(c, p, vec2(textureSize(tC, 0)));
  float n = dice(p + uT) + dice(p + uT + 37.) - 1.;
  c += n*(1./255. + uGrain*.007*(1. - abs(2.*dot(c, vec3(.33)) - 1.)*.6));
  gl_FragColor = vec4(c, 1.);
}`;

const BACK = /* glsl */`
uniform vec3 a, b, c, uC, uTint;
uniform float uA;
void main(){
  vec2 q = (vU - uC.xy)*vec2(uA, 1.)/uC.z;
  float d = length(q*vec2(1., .86));
  vec3 k = mix(b, a, smoothstep(0., .95, vU.y));
  k = mix(k, b, smoothstep(.75, 1.7, d)*.45);
  gl_FragColor = vec4(mix(k, c, exp(-d*d*3.2)*.92)*uTint, 1.);
}`;

/** the way from the scene to the screen: depth, soft contact shadows, scene, glow, colours, grain, glass */
export class Picture {
  /** view = the page's viewer: it owns the scene, the strands and the uniforms U */
  constructor(view, phone) {
    const { r, U, scene } = view, map = n => new THREE.WebGLRenderTarget(n, n,
      { depthTexture: new THREE.DepthTexture(n, n, THREE.UnsignedIntType), minFilter: THREE.NearestFilter,
      magFilter: THREE.NearestFilter });
    Object.assign(this, { view, phone, casters: [], shade: new THREE.Scene() });
    this.shade.matrixWorldAutoUpdate = false;
    const q = this.quad = new Quad(r);
    this.maps = [map(phone ? 1024 : 2048), map(1024)];
    this.lamps = this.maps.map(() => new THREE.OrthographicCamera(-EXT / 2, EXT / 2, EXT / 2, -EXT / 2, 1, 1 + RANGE));
    U.uShadow0.value = this.maps[0].depthTexture;
    U.uShadow1.value = this.maps[1].depthTexture;
    U.uShInfo.value.set(1 / this.maps[0].width, RANGE, 1 / EXT);
    this.pre = map(4);
    this.ao0 = new THREE.WebGLRenderTarget(4, 4, { depthBuffer: false });
    this.ao1 = new THREE.WebGLRenderTarget(4, 4, { depthBuffer: false });
    this.main = new THREE.WebGLRenderTarget(4, 4, { samples: 4, type: THREE.HalfFloatType });
    this.aoU = { tD: { value: this.pre.depthTexture }, tA: { value: this.ao0.texture }, uProj: { value: new THREE.Vector4() },
      uS: { value: new THREE.Vector2() },
      uNF: { value: new THREE.Vector2() } };
    this.mShade = q.make(`#define TAPS ${phone ? 8 : 16}\n${HASH}${SPACE}${SHADE}`, this.aoU);
    this.mSoften = q.make(SPACE + SOFTEN, this.aoU);
    this.glass = new Glass(q);
    this.outU = { tC: { value: this.main.texture }, uT: { value: 0 }, uGrain: { value: 1 }, uGrade: { value: new THREE.Vector2() },
      ...this.glass.u };
    this.mLast = q.make(HASH + LAST, this.outU);
    this.back = { a: { value: null }, b: { value: null }, c: { value: null }, uC: { value: new THREE.Vector3(.5, .6, 1) }, uA: { value: 1 },
      uTint: { value: new THREE.Vector3(1, 1, 1) } };
    this.backdrop(193, 1);
    const bg = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), q.make(BACK, this.back));
    bg.renderOrder = -100;
    bg.frustumCulled = false;
    scene.add(bg);
  }

  /** colour of the background: hue in degrees, strength of the colour */
  backdrop(hue, strong) {
    const c = new THREE.Color(), hsl = {};
    for (const [k, hex] of [['a', '#2E4A52'], ['b', '#1B2E34'], ['c', '#5B7C83']]) {
      c.set(hex).getHSL(hsl, THREE.LinearSRGBColorSpace);
      c.setHSL(((hsl.h + (hue - 193) / 360) % 1 + 1) % 1, Math.min(1, hsl.s * strong), hsl.l, THREE.LinearSRGBColorSpace);
      this.back[k].value = new THREE.Vector3(c.r, c.g, c.b);
    }
  }

  /** a mesh that throws shadows, with the plain material that only writes depth */
  cast(mesh, material) {
    const m = new THREE.Mesh(mesh.geometry, material);
    m.frustumCulled = false;
    m.matrixAutoUpdate = false;
    this.shade.add(m);
    this.casters.push([mesh, m]);
  }

  /** size of all buffers in pixels */
  size(W, H) {
    this.main.setSize(W, H);
    const k = this.phone ? .4 : .5;
    for (const t of [this.pre, this.ao0, this.ao1]) t.setSize(Math.max(4, Math.round(W * k)), Math.max(4, Math.round(H * k)));
    this.glass.size(W, H);
  }

  /** the head as linear picture in this.main */
  draw(cam) {
    const { view, maps, lamps, shade, casters } = this, { r, U, scene, strands } = view, { width: W, height: H } = this.main,
      P = cam.projectionMatrix.elements;
    scene.updateMatrixWorld();
    cam.updateMatrixWorld();
    for (const [a, b] of casters) {
      b.matrixWorld.copy(a.matrixWorld);
      b.visible = a.visible && a.parent.visible;
    }
    const part = (f, pix) => {                                      // how many strands, and how wide a pixel is where they are
      for (const s of strands) {
        const k = s.kind === 0 || s.kind === 3 ? f : Math.min(1, f * 2);
        s.share(k);
        s.u.uWide.value = s.wide * Math.min(2.2, Math.sqrt(1 / k));
      }
      U.uPix.value.set(0, pix);
    };
    part(this.phone ? .25 : .4, EXT / maps[0].height);
    lamps.forEach((c, i) => {
      const d = U.uLDir.value[i], up = Math.abs(d.y) > .94;
      c.position.set(0, 0, .5).addScaledVector(d, RANGE / 2);
      c.up.set(0, up ? 0 : 1, up ? 1 : 0);
      c.lookAt(0, 0, .5);
      c.updateMatrixWorld();
      U.uShM.value[i].set(.5, 0, 0, .5, 0, .5, 0, .5, 0, 0, .5, .5, 0, 0, 0, 1).multiply(c.projectionMatrix).multiply(c.matrixWorldInverse);
      r.setRenderTarget(maps[i]);
      r.clear();
      r.render(shade, c);
    });
    const pix = h => 2 / (P[5] * h);
    part(.5, pix(this.pre.height));
    r.setRenderTarget(this.pre);
    r.clear();
    r.render(shade, cam);
    this.aoU.uProj.value.set(P[0], P[5], P[8], P[9]);
    this.aoU.uS.value.set(this.pre.width, this.pre.height);
    this.aoU.uNF.value.set(cam.near, cam.far);
    this.quad.draw(this.mShade, this.ao0);
    this.quad.draw(this.mSoften, this.ao1);
    U.uSSAO.value = this.ao1.texture;
    U.uRes.value.set(W, H);
    part(1, pix(H));
    const top = new THREE.Vector3(0, 4.5, 0).project(cam), far = cam.position.distanceTo(new THREE.Vector3(0, 3, 2));
    this.back.uA.value = W / H;
    this.back.uC.value.set(top.x * .5 + .5, top.y * .5 + .5, Math.min(1.4, Math.max(.42, 34 / far * P[5] / 2 * .72)));
    r.setRenderTarget(this.main);
    r.clear();
    r.render(scene, cam);
  }

  /** colour, grain and glass on top, to the screen or into a target */
  finish(target, withGlass, t) {
    const { width: W, height: H } = this.main, g = this.glass, U = this.view.U;
    this.outU.uT.value = t;
    if (withGlass) {
      g.light(U.uLDir.value[0], U.uLCol.value[0], this.view.cam);
      if (g.u.uGN.value) g.blur(this.main.texture, W, H);
    }
    const n = g.u.uGN.value;
    if (!withGlass) g.u.uGN.value = 0;
    this.quad.draw(this.mLast, target);
    g.u.uGN.value = n;
  }
}
