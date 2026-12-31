// claypost.js: the camera, after the light. A macro lens on a tabletop set: a band of sharp focus with the
// foreground and background going soft (tilt-shift), a little lens vignette and fine film grain.

import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const TILT = {
  uniforms: {
    tDiffuse: { value: null }, uDir: { value: new THREE.Vector2(1, 0) }, uRes: { value: new THREE.Vector2(1, 1) },
    uFocus: { value: 0.5 }, uBand: { value: 0.18 }, uBlur: { value: 2.5 }, uClear: { value: 0 },
  },
  vertexShader: /* glsl */`varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: /* glsl */`
    uniform sampler2D tDiffuse; uniform vec2 uDir; uniform vec2 uRes; uniform float uFocus; uniform float uBand; uniform float uBlur; uniform float uClear;
    varying vec2 vUv;
    void main(){
      float d = max(abs(vUv.y - uFocus) - uBand, 0.0);
      float r = clamp(d * 4.0, 0.0, 1.0) * uBlur;
      if (r <= 0.0) {
        vec4 c = texture2D(tDiffuse, vUv);
        if (uClear > 0.5) c.rgb /= max(c.a, 0.001);
        gl_FragColor = c;
        return;
      }
      vec2 stp = uDir / uRes * r * (uRes.y / 720.0) * 0.75;
      // A Gaussian (sigma 1.95 steps, reaching 5.2 steps) taken in 17 taps with precomputed normalized weights.
      // With fewer, wider taps a small bright spot in the blurred band, such as the highlight on a bead eye,
      // breaks up into a grid of dots.
      vec4 sum = texture2D(tDiffuse, vUv) * 0.1335712;
      sum += (texture2D(tDiffuse, vUv + stp * 0.65) + texture2D(tDiffuse, vUv - stp * 0.65)) * 0.1263530;
      sum += (texture2D(tDiffuse, vUv + stp * 1.30) + texture2D(tDiffuse, vUv - stp * 1.30)) * 0.1069555;
      sum += (texture2D(tDiffuse, vUv + stp * 1.95) + texture2D(tDiffuse, vUv - stp * 1.95)) * 0.0810150;
      sum += (texture2D(tDiffuse, vUv + stp * 2.60) + texture2D(tDiffuse, vUv - stp * 2.60)) * 0.0549128;
      sum += (texture2D(tDiffuse, vUv + stp * 3.25) + texture2D(tDiffuse, vUv - stp * 3.25)) * 0.0333063;
      sum += (texture2D(tDiffuse, vUv + stp * 3.90) + texture2D(tDiffuse, vUv - stp * 3.90)) * 0.0180769;
      sum += (texture2D(tDiffuse, vUv + stp * 4.55) + texture2D(tDiffuse, vUv - stp * 4.55)) * 0.0087794;
      sum += (texture2D(tDiffuse, vUv + stp * 5.20) + texture2D(tDiffuse, vUv - stp * 5.20)) * 0.0038155;
      gl_FragColor = sum;
      if (uClear > 0.5) gl_FragColor.rgb /= max(gl_FragColor.a, 0.001);   // a see-through edge keeps its own colour through the tone curve
    }`,
};

const FINISH = {
  uniforms: { tDiffuse: { value: null }, uVignette: { value: 0.28 }, uGrain: { value: 0.035 }, uSeed: { value: 0 }, uClear: { value: 0 }, uFlipY: { value: 0 }, uRes: { value: new THREE.Vector2(1, 1) } },
  vertexShader: /* glsl */`uniform float uFlipY; varying vec2 vUv; void main(){ vUv = uFlipY > 0.5 ? vec2(uv.x, 1.0 - uv.y) : uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: /* glsl */`
    uniform sampler2D tDiffuse; uniform float uVignette; uniform float uGrain; uniform float uSeed; uniform float uClear; uniform float uFlipY; uniform vec2 uRes;
    varying vec2 vUv;
    float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233)) + uSeed) * 43758.5453); }
    float luma(vec4 c){ return dot(c.rgb, vec3(0.299, 0.587, 0.114)); }
    // Dark clay in front of bright paper keeps steps along its edge: the samples are averaged as light, before the tone
    // curve. So look which way an edge runs and average along it (the short form of FXAA, by Timothy Lottes).
    vec4 smoothed(){
      vec2 px = 1.0 / uRes; vec4 m = texture2D(tDiffuse, vUv);
      float a = luma(texture2D(tDiffuse, vUv + px * vec2(-0.5, -0.5))), b = luma(texture2D(tDiffuse, vUv + px * vec2(0.5, -0.5)));
      float c = luma(texture2D(tDiffuse, vUv + px * vec2(-0.5, 0.5))), d = luma(texture2D(tDiffuse, vUv + px * vec2(0.5, 0.5))), l = luma(m);
      float lo = min(l, min(min(a, b), min(c, d))), hi = max(l, max(max(a, b), max(c, d)));
      if (hi - lo < max(0.04, hi * 0.1)) return m;
      vec2 dir = vec2((c + d) - (a + b), (a + c) - (b + d));
      dir = clamp(dir / (min(abs(dir.x), abs(dir.y)) + max((a + b + c + d) * 0.03, 0.008)), -4.0, 4.0) * px;
      vec4 near = 0.5 * (texture2D(tDiffuse, vUv - dir * 0.1667) + texture2D(tDiffuse, vUv + dir * 0.1667));
      vec4 far = 0.5 * near + 0.25 * (texture2D(tDiffuse, vUv - dir * 0.5) + texture2D(tDiffuse, vUv + dir * 0.5));
      float f = luma(far); return f < lo || f > hi ? near : far;
    }
    void main(){
      vec4 c = uClear > 0.5 ? texture2D(tDiffuse, vUv) : smoothed();
      vec2 q = vUv - 0.5; q.x *= uRes.x / uRes.y;
      c.rgb *= 1.0 - uVignette * smoothstep(0.35, 1.05, length(q));
      c.rgb += (h(floor(vUv * uRes)) - 0.5) * uGrain;
      if (uClear > 0.5) c.rgb *= c.a;
      else if (uFlipY > 0.5) c.a = 1.0;
      gl_FragColor = c;
    }`,
};

// Returns { composer, render(frame), set(opts) }. focus: screen height of the sharp band (0 bottom, 1 top).
// blur: 0 switches the lens off; 2.5 is a believable macro lens; 5 is a strong toy-model look.
export function clayLens(renderer, scene, camera, { focus = 0.45, band = 0.16, blur = 2.5, vignette = 0.28, grain = 0.03, clear = false, samples = 4 } = {}) {
  const size = renderer.getSize(new THREE.Vector2());
  let pr = renderer.getPixelRatio();
  const gl2 = renderer.capabilities.isWebGL2;
  const half = gl2 || (renderer.extensions.has('OES_texture_half_float') && renderer.extensions.has('OES_texture_half_float_linear'));
  const type = half ? THREE.HalfFloatType : THREE.UnsignedByteType;
  const useMsaa = gl2 && samples > 0;
  const rtScene = new THREE.WebGLRenderTarget(size.x * pr, size.y * pr, { type, samples: useMsaa ? samples : 0 });
  const composer = new EffectComposer(renderer, rtScene);
  const renderPass = new RenderPass(scene, camera);
  const h = new ShaderPass(TILT), v = new ShaderPass(TILT), outPass = new OutputPass(), f = new ShaderPass(FINISH);
  const ownPasses = [renderPass, h, v, outPass, f];
  // On WebGL2 with MSAA, EffectComposer clones renderTarget1 (4x MSAA) onto renderTarget2, making every fullscreen
  // post pass pay redundant MSAA resolves. Leave renderTarget1/renderTarget2 untouched for standard EffectComposer
  // semantics (custom passes, MaskPass, offscreen renderToScreen=false, custom reset targets), and lazily ping-pong
  // across two depthless non-MSAA targets only when the standard on-screen clayLens pass chain runs.
  const ownSet = new Set(ownPasses);
  let rtPost1 = null, rtPost2 = null, fastPost = false, customTarget = false;
  const disposePostTargets = () => { rtPost1?.dispose(); rtPost2?.dispose(); rtPost1 = rtPost2 = null; };
  if (gl2) {
    const ensurePostTargets = () => {
      const rt1 = composer.renderTarget1;
      if (rtPost1 && rtPost1.texture.type === rt1.texture.type) {
        if (rtPost1.width !== rt1.width || rtPost1.height !== rt1.height) {
          rtPost1.setSize(rt1.width, rt1.height);
          rtPost2.setSize(rt1.width, rt1.height);
        }
        return;
      }
      disposePostTargets();
      const opts = { type: rt1.texture.type, depthBuffer: false, samples: 0 };
      rtPost1 = new THREE.WebGLRenderTarget(rt1.width, rt1.height, opts);
      rtPost2 = new THREE.WebGLRenderTarget(rt1.width, rt1.height, opts);
    };
    const origSetSize = composer.setSize.bind(composer);
    const origReset = composer.reset.bind(composer);
    const origRender = composer.render.bind(composer);
    composer.swapBuffers = () => {
      const prev = composer.readBuffer;
      composer.readBuffer = composer.writeBuffer;
      composer.writeBuffer = fastPost && prev === composer.renderTarget1 ? rtPost2 : prev;
    };
    composer.setSize = (w, h2) => {
      origSetSize(w, h2);
      if (rtPost1) {
        rtPost1.setSize(composer.renderTarget1.width, composer.renderTarget1.height);
        rtPost2.setSize(composer.renderTarget1.width, composer.renderTarget1.height);
      }
    };
    composer.reset = (rt) => { if (rt !== undefined) customTarget = true; origReset(rt); disposePostTargets(); };
    composer.render = (deltaTime) => {
      fastPost = !customTarget
        && composer.renderTarget1.samples > 0
        && composer.renderToScreen !== false
        && composer.passes[0] === renderPass
        && renderPass.enabled !== false
        && renderPass.clear !== false
        && !renderPass.needsSwap
        && composer.passes.indexOf(renderPass, 1) === -1
        && composer.passes.every((p) => ownSet.has(p));
      if (!fastPost) return origRender(deltaTime);
      ensurePostTargets();
      composer.readBuffer = composer.renderTarget1;
      composer.writeBuffer = rtPost1;
      try { return origRender(deltaTime); } finally {
        fastPost = false;
        composer.readBuffer = composer.renderTarget1;
        composer.writeBuffer = composer.renderTarget2;
      }
    };
  }
  const origDispose = composer.dispose.bind(composer);
  composer.dispose = () => { origDispose(); disposePostTargets(); for (const p of ownPasses) p.dispose?.(); };
  composer.addPass(renderPass);
  v.uniforms.uDir.value.set(0, 1); v.uniforms.uClear.value = f.uniforms.uClear.value = clear ? 1 : 0;
  composer.addPass(h); composer.addPass(v); composer.addPass(outPass); composer.addPass(f);
  const set = (o = {}) => {
    const rw = composer.renderTarget1.width, rh = composer.renderTarget1.height;
    for (const p of [h, v]) {
      p.uniforms.uRes.value.set(rw, rh);
      if (o.focus != null) p.uniforms.uFocus.value = o.focus;
      if (o.band != null) p.uniforms.uBand.value = o.band;
      if (o.blur != null) { p.uniforms.uBlur.value = o.blur; p.enabled = o.blur > 0 || (clear && p === v); }   // two full screens of nothing otherwise
    }
    f.uniforms.uRes.value.set(rw, rh);
    if (o.vignette != null) f.uniforms.uVignette.value = o.vignette;
    if (o.grain != null) f.uniforms.uGrain.value = o.grain;
  };
  set({ focus, band, blur, vignette, grain });
  // Call after renderer.setSize / setPixelRatio.
  const setSize = () => {
    renderer.getSize(size); pr = renderer.getPixelRatio();
    composer.setPixelRatio(pr); composer.setSize(size.x, size.y); set({});
  };
  setSize(); // the composer takes its size from rt in device pixels; reset it to CSS pixels x pixel ratio
  return { composer, set, setSize, render(frame = 0) { f.uniforms.uSeed.value = (frame % 101) * 0.731; composer.render(); } };
}
