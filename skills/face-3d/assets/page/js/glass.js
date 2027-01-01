// Liquid glass: every element with data-glass="radius" becomes a slab drawn over the finished picture. Its round edge bends what lies
// behind,
// its middle is frosted so that text stays readable, and its bright line comes from the lamp that lights the face.
import * as THREE from 'three';

const MOST = 6;

export const GLASS = /* glsl */`
uniform sampler2D tB;                             // the picture, blurred
uniform vec4 uGR[${MOST}], uGS[${MOST}];          // middle and half size; radius, strength, tint, width of the round edge (pixels)
uniform vec3 uGL, uGC, uGT;                       // direction and colour of the lamp, colour of the glass
uniform float uGPx;
uniform int uGN;
float slab(vec2 p, vec2 h, float r){ vec2 q = abs(p) - h + r; return min(max(q.x, q.y), 0.) + length(max(q, 0.)) - r; }
vec2 rim(vec2 p, vec2 h, float r){
  vec2 q = abs(p) - h + r, n = q.x > 0. && q.y > 0. ? normalize(q) : (q.x > q.y ? vec2(1.,0.) : vec2(0.,1.));
  return n*vec2(p.x < 0. ? -1. : 1., p.y < 0. ? -1. : 1.);
}
// colours bend differently
vec3 behind(sampler2D t, vec2 a, vec2 b, vec2 c){ return vec3(texture2D(t, a).r, texture2D(t, b).g, texture2D(t, c).b); }
vec3 glassAt(vec2 px, vec2 n, float d, float edge, float tint, vec2 q, float hm, vec2 size){
  float t = saturate(-d/edge), slope = (1. - t)/max(sqrt(max(1. - (1. - t)*(1. - t), 0.)), .18), bend = edge*.95*min(slope, 2.6)*(1. - t);
  vec2 a = (px - n*bend*.94)/size, b = (px - n*bend)/size, e = (px - n*bend*1.07)/size;
  vec3 c = grade(enc(max(mix(behind(tC, a, b, e), behind(tB, a, b, e), smoothstep(0., min(30.*uGPx, .85*hm), -d)), 0.)));
  const vec3 Y = vec3(.3,.59,.11);
  c = mix(mix(vec3(dot(c, Y)), c, 1.18), uGT, tint*smoothstep(-.1, .8, t));
  float l = max(dot(c, Y), 1e-3);
  c *= mix(1., pow(1. + pow(l/.272, 4.), -.25), smoothstep(0., .7, t));                 // never brighter than white text can bear
  vec2 L = normalize(normalize(uGL.xy + vec2(1e-4))*2.4 - q*.8);
  float k = dot(n, L), hi = pow(max(k, 0.), 2.5), lo = pow(max(-k, 0.), 4.), w = -d/uGPx, line = 1. - smoothstep(.3, 1.3, w);
  c *= 1. - .25*exp(-(w - 2.6)*(w - 2.6)/1.6);
  return c + uGC*(line*(.14 + .90*hi + .50*lo) + pow(1. - t, 3.)*(.03 + .15*hi + .05*lo) + .035*smoothstep(-.35, 1.5, dot(q, L)));
}
vec3 liquid(vec3 c, vec2 px, vec2 size){
  for(int i=0; i<${MOST}; i++){
    if(i >= uGN) break;
    vec4 r = uGR[i], s = uGS[i];
    vec2 p = px - r.xy;
    float d = slab(p, r.zw, s.x);
    if(s.y <= .003 || d > 60.*uGPx) continue;
    c *= 1. - .30*s.y*exp(-max(slab(p + vec2(0., 10.*uGPx), r.zw, s.x), 0.)/(17.*uGPx))*smoothstep(-1., 1., d);  // soft shadow under it
    float k = smoothstep(.75, -.75, d)*s.y;
    if(k > 0.) c = mix(c, glassAt(px, rim(p, r.zw, s.x), d, s.w, s.z, p/r.zw, min(r.z, r.w), size), k);
  }
  return c;
}`;

/** the glass panes of the interface: finds them in the page and prepares the blurred picture behind them */
export class Glass {
  /** materials that make the picture small and blur it */
  constructor(quad) {
    const vec = () => Array.from({ length: MOST }, () => new THREE.Vector4()), buf = { depthBuffer: false, type: THREE.HalfFloatType };
    this.quad = quad;
    this.a = new THREE.WebGLRenderTarget(4, 4, buf);
    this.b = new THREE.WebGLRenderTarget(4, 4, buf);
    this.u = { tB: { value: this.a.texture }, uGR: { value: vec() }, uGS: { value: vec() }, uGL: { value: new THREE.Vector3(-.6, .7, .3) },
      uGPx: { value: 1 },
      uGC: { value: new THREE.Vector3(1, 1, 1) }, uGT: { value: new THREE.Vector3(.075, .115, .13) }, uGN: { value: 0 } };
    this.blurU = { tI: { value: null }, uT: { value: new THREE.Vector2() } };
    this.small = quad.make(`uniform sampler2D tI; uniform vec2 uT; void main(){ vec3 c = vec3(0.);
      for(int y=-1; y<=1; y+=2) for(int x=-1; x<=1; x+=2) c += texture2D(tI, vU + vec2(x, y)*uT).rgb;
      gl_FragColor = vec4(min(c*.25, vec3(4.)), 1.); }`, this.blurU);
    this.soft = quad.make(`uniform sampler2D tI; uniform vec2 uT; void main(){ vec3 c = vec3(0.); float w = 0.;
      for(int i=-7; i<=7; i++){ float f = float(i), k = exp(-f*f/22.); c += texture2D(tI, vU + uT*f).rgb*k; w += k; }
      gl_FragColor = vec4(c/w, 1.); }`, this.blurU);
    this.key = '';
  }

  size(W, H) { for (const t of [this.a, this.b]) t.setSize(Math.max(4, W >> 2), Math.max(4, H >> 2)); }

  /** find the slabs on the page; true when one has moved. k = picture pixels per page pixel */
  measure(k, H) {
    let n = 0, key = '';
    for (const e of this.els ||= [...document.querySelectorAll('[data-glass]')]) {
      const r = e.getBoundingClientRect(), seen = +getComputedStyle(e).opacity;
      if (n >= MOST || r.width < 2 || r.height < 2 || seen < .01 || r.left >= innerWidth || r.top >= innerHeight || r.right <= 0
        || r.bottom <= 0) continue;
      this.u.uGR.value[n].set((r.left + r.width / 2) * k, H - (r.top + r.height / 2) * k, r.width / 2 * k, r.height / 2 * k);
      this.u.uGS.value[n].set(Math.min(+e.dataset.glass || 24, r.height / 2, r.width / 2) * k, seen, +e.dataset.tint || .5,
        Math.min(r.height * .5, 24) * k);
      key += [r.left, r.top, r.width, r.height, seen].map(x => x.toFixed(2)) + ';';
      n++;
    }
    this.u.uGN.value = n;
    this.u.uGPx.value = k;
    const moved = key !== this.key;
    this.key = key;
    return moved;
  }

  /** the lamp of the face also lights the edges of the glass */
  light(dir, col, cam) {
    this.u.uGL.value.copy(dir).transformDirection(cam.matrixWorldInverse);
    const m = Math.max(col.x, col.y, col.z, 1e-3), s = Math.min(1.15, .45 + .5 * Math.sqrt(m));
    this.u.uGC.value.set(.35 + .65 * col.x / m, .35 + .65 * col.y / m, .35 + .65 * col.z / m).multiplyScalar(s);
  }

  /** blurred copy of the picture at a quarter of its size */
  blur(src, W, H) {
    const { a, b, blurU, quad } = this, pass = (mat, from, to, x, y) => { blurU.tI.value = from; blurU.uT.value.set(x, y);
      quad.draw(mat, to); };
    pass(this.small, src, a, 1 / W, 1 / H);
    for (const s of [1.6, 3.1]) {
      pass(this.soft, a.texture, b, s / a.width, 0);
      pass(this.soft, b.texture, a, 0, s / a.height);
    }
  }
}
