#!/usr/bin/env node
// Render a clay scene headless, with no browser: stills, a contact sheet of poses, MP4, WebP and GIF, or export
// it as a 3D model.
//
//   node render.mjs <scene.js> [--still 1.5] [--sheet 6] [--mp4] [--webp] [--gif] [--width 640] [--out out/name]
//                              [--size hd|fullhd|4k|square|post|reel|small|1280x720] [--seconds 4] [--fps 12]
//                              [--light golden] [--nolens] [--grain 0] [--ss 2] [--frames] [--workers 4] [--stats]
//                              [--still end] [--crop x,y,w,h] [--loopcheck] [--clear] [--fast] [--watch]
//                              [--glb] [--obj] [--at 1.5] [--set] [--scale 0.05]
//   node render.mjs --serve    [--size hd] [--fast]   (warm JSON-lines stdio renderer for rapid iterative stills)
//   node render.mjs --version  (or -v; --help or -h prints this)
//
// --still takes seconds, or `end` for the last frame of the loop (to check that it closes onto --still 0).
// --crop x,y,w,h with --still writes only that box (in pixels of the delivered image) at --ss times the size, drawn
// at that size rather than blown up: zoom into a join, an eye or an edge to check it. --ss 4 zooms closer.
// --ss overrides supersampling (1–8; defaults to 1 on WebGL2 with MSAA lens, or 2 for --nolens, meta.lens = false,
// samples = 0, --crop, and WebGL1 fallback; --ss > 1 disables lens MSAA except with --crop).
// --frames writes raw PNG frames to <out>-frames/ (without writing MP4 or --clear WebP unless also passed);
// default video runs stream raw frames directly to ffmpeg without writing a frames folder.
// --workers N spreads looping video frames across N headless processes (auto-enabled on software GL).
// --loopcheck measures how far the last frame is from the first, against an ordinary step between two frames,
// and says whether the loop jumps where it wraps.
// --clear leaves out the paper behind the scene, so stills, --frames PNGs and WebP are see-through round the clay (MP4 cannot be,
// and with no floor there are no shadows on it): for a logo or a title over a page of any colour.
// --fast writes uncompressed lossless PNGs (zlib level 0) for rapid preview iteration.
// --watch (with --still) keeps the WebGL context, shaders, WASM pool and pure-AST sculpt cache warm and re-renders on file save.
// --serve runs a persistent JSON-lines stdio renderer: send one JSON object per line on stdin with
//   { scene, out?, still?, size?, fast?, clear?, nolens?, light?, grain?, fps?, seconds?, ss?, reload?, nocache? }
//   and receive { ok: true, file, width, height, ms, buildMs, shootMs, readMs, pngMs } or { ok: false, error }.
// --stats lists the pieces that cost most to sculpt and to draw, so you know which to make cheaper.
//
// --glb writes a binary glTF with the camera and the loop as stop-motion keyframes (or one pose with --at);
// --obj writes one pose (--at, default 0) as .obj and .mtl with the colours baked into the vertices. --set
// includes the backdrop, --scale turns scene units into metres. See ../assets/lib/clayexport.js.
//
// Needs Node 22+ and the packages in ../package.json (run `npm install` in the skill folder once). Uses headless-gl
// WebGL2 when available (with WebGL1 fallback); three.js stays pinned to 0.162.0 so WebGL1 still works everywhere.
// It needs no display: on Linux without a GPU it renders on the CPU. ffmpeg on PATH for --mp4, --webp and --gif.
//
// A scene is an ES module that exports `meta` and `build(ctx)`; see ../assets/scenes/ for worked examples.

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import readline from 'node:readline';
import v8 from 'node:v8';
import zlib from 'node:zlib';
import { spawn } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

// A scene written as a plain .js file in a project whose package.json names no "type" is an ES module all the same,
// and Node says so on the way in. That note reads like an error to somebody who only asked for a video.
const told = process.listeners('warning'); process.removeAllListeners('warning');
process.on('warning', (w) => { if (w.code !== 'MODULE_TYPELESS_PACKAGE_JSON') for (const f of told) f(w); });

const args = process.argv.slice(2);
if (!args[0] || args.includes('--help') || args.includes('-h')) { console.log(fs.readFileSync(new URL(import.meta.url)).toString().split('\n').slice(1).filter((l, i, a) => a.slice(0, i + 1).every((m) => m.startsWith('//'))).map((l) => l.replace(/^\/\/ ?/, '')).join('\n')); process.exit(0); }
// The version is in the npm package's package.json, three folders up. A copy installed as a skill has no such file.
if (args.includes('--version') || args.includes('-v')) {
  let version = null;
  try {
    const pkg = JSON.parse(fs.readFileSync(new URL('../../../package.json', import.meta.url), 'utf8'));
    if (pkg.name === 'claymation') version = pkg.version;
  } catch {}
  console.log(version ?? 'This is the skill copy of claymation, which has no version number.');
  process.exit(0);
}
// Every option render.mjs understands. A misspelled one used to be quietly ignored, so
// --szie 4k rendered at the normal size and --sill 1 rendered a whole video; now it stops.
const KNOWN_OPTS = ['help', 'version', 'serve', 'still', 'sheet', 'mp4', 'webp', 'gif', 'gif-width', 'width', 'out', 'size',
  'seconds', 'fps', 'light', 'nolens', 'grain', 'ss', 'frames', 'workers', 'stats', 'crop', 'loopcheck',
  'clear', 'fast', 'watch', 'glb', 'obj', 'at', 'set', 'scale'];
const editDistance = (a, b) => {
  const row = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    let prev = row[0]; row[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const cur = row[j];
      row[j] = Math.min(row[j] + 1, row[j - 1] + 1, prev + (a[i - 1] === b[j - 1] ? 0 : 1));
      prev = cur;
    }
  }
  return row[b.length];
};
for (const arg of args) {
  if (!arg.startsWith('--')) continue; // the scene path, and values like -1 or 1280x720
  const name = arg.slice(2).split('=', 1)[0];
  if (KNOWN_OPTS.includes(name)) continue;
  const near = KNOWN_OPTS.map((k) => [editDistance(name, k), k]).filter(([d]) => d <= 2).sort((a, b) => a[0] - b[0])[0];
  console.error(`Unknown option --${name}.${near ? ` Did you mean --${near[1]}?` : ''}`);
  process.exit(1);
}
const opt = (name, def) => {
  const eq = args.find((a) => a.startsWith('--' + name + '='));
  if (eq) return eq.slice(name.length + 3);
  const i = args.indexOf('--' + name);
  return i < 0 ? def : (args[i + 1] && !args[i + 1].startsWith('--') ? args[i + 1] : true);
};
const hasOpt = (name) => args.includes('--' + name) || args.some((a) => a.startsWith('--' + name + '='));
const serveMode = hasOpt('serve');
const watchMode = hasOpt('watch');
const fastPng = hasOpt('fast');
if (watchMode && (serveMode || !hasOpt('still'))) { console.error('--watch requires --still'); process.exit(1); }
if (serveMode || watchMode) process.env.CLAY_SCULPT_CACHE ??= '1';
const scenePath = serveMode ? null : path.resolve(args[0]);
if (!serveMode && !fs.existsSync(scenePath)) { console.error(`Scene file not found: ${scenePath}`); process.exit(1); }

const SIZES = { hd: [1280, 720], fullhd: [1920, 1080], '4k': [3840, 2160], square: [1080, 1080], post: [1080, 1350], reel: [1080, 1920], small: [640, 360] };
function parseSize(val) {
  if (Array.isArray(val)) return val.length === 2 ? val : [NaN, NaN];
  if (typeof val === 'string') {
    if (Object.hasOwn(SIZES, val)) return SIZES[val];
    const m = /^(\d+)x(\d+)$/.exec(val);
    if (m) return [Number(m[1]), Number(m[2])];
  }
  return [NaN, NaN];
}

// Fast lossless RGBA PNG writer using Node's native zlib (with a small CRC32 fallback for Node 22.0–22.1).
const PNG_SIG = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
let crcTable = null;
function crc32(buf) {
  if (typeof zlib.crc32 === 'function') return zlib.crc32(buf) >>> 0;
  if (!crcTable) {
    crcTable = new Uint32Array(256);
    for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1); crcTable[n] = c >>> 0; }
  }
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) c = crcTable[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function pngChunk(type, data) {
  const buf = Buffer.allocUnsafe(12 + data.length);
  buf.writeUInt32BE(data.length, 0);
  buf.write(type, 4, 4, 'ascii');
  data.copy(buf, 8);
  buf.writeUInt32BE(crc32(buf.subarray(4, 8 + data.length)), 8 + data.length);
  return buf;
}
function encodePNG(width, height, rgba, fast = fastPng) {
  const row = width * 4, raw = Buffer.allocUnsafe(height * (row + 1));
  const src = Buffer.isBuffer(rgba) ? rgba : Buffer.from(rgba.buffer, rgba.byteOffset, rgba.byteLength);
  for (let y = 0; y < height; y++) {
    const d = y * (row + 1);
    raw[d] = 0;
    src.copy(raw, d + 1, y * row, (y + 1) * row);
  }
  const ihdr = Buffer.allocUnsafe(13);
  ihdr.writeUInt32BE(width, 0); ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; ihdr[9] = 6; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  const zOpts = { level: fast ? 0 : 1 };
  return Buffer.concat([PNG_SIG, pngChunk('IHDR', ihdr), pngChunk('IDAT', zlib.deflateSync(raw, zOpts)), pngChunk('IEND', Buffer.alloc(0))]);
}

globalThis.self = globalThis;
const THREE = await import('three');
if (parseInt(THREE.REVISION) > 162) { console.error(`This needs three.js 0.162.0 and found r${THREE.REVISION}: newer releases drop WebGL1, which headless-gl fallback needs.\nRun: npm install three@0.162.0   (pages of your own can keep the newer one)`); process.exit(1); }
const NO_GL = 'Run `npm install` in the skill folder (Node 22 or newer), or, with the npm package, `npm install gl@10.0.0-rc.1`\n'
  + 'next to it (it is an optional dependency, so an install that skips those leaves it out). With npm 12, if gl still will not load, run\n'
  + '`npm install-scripts approve gl` and then `npm rebuild gl` there. If it still fails, view the scene in the browser\n'
  + 'instead: assets/stage/index.html?scene=<scene url>, served over http.';
let glMod, createGL;
try { glMod = await import('gl'); createGL = glMod.default; } catch (e) { console.error(`Could not load headless WebGL (gl): ${e.message}\n${NO_GL}`); process.exit(1); }
if (glMod.WebGLRenderingContext) globalThis.WebGLRenderingContext = glMod.WebGLRenderingContext;
if (glMod.WebGL2RenderingContext) globalThis.WebGL2RenderingContext = glMod.WebGL2RenderingContext;
const { createStage, DEFAULT_META } = await import('../assets/lib/claystage.js');
const { sculptCost, sculpted, LIGHTS } = await import('../assets/lib/claykit.js');
const { prewarmWasmPool, killWasmPool } = await import('../assets/lib/claywasm.js');

// Probe WebGL2 first (enables hardware 4x MSAA + async PBO readback); on headless Linux without DISPLAY (unless
// HEADLESS_GL_BACKEND is explicitly set), try Mesa surfaceless EGL GPU before falling back to SwiftShader.
function makeGL(w, h, preferGL2 = true) {
  const attrs = { alpha: true, preserveDrawingBuffer: true, antialias: false };
  const tries = [];
  if (preferGL2) {
    // Without a GPU the native library prints two alarming lines about libEGL before it falls back, so don't ask it.
    const gpu = ['/dev/dri', '/dev/nvidiactl', '/dev/dxg'].some((d) => fs.existsSync(d));
    if (process.platform === 'linux' && gpu && !process.env.DISPLAY && !process.env.HEADLESS_GL_BACKEND) {
      tries.push([{ ...attrs, failIfMajorPerformanceCaveat: true }, { contextType: 'webgl2', backend: 'opengles' }]);
    }
    tries.push([attrs, { contextType: 'webgl2' }]);
  }
  tries.push([attrs, undefined]);
  let lastErr;
  for (const [a, o] of tries) {
    try {
      const ctx = o ? createGL(w, h, a, o) : createGL(w, h, a);
      if (ctx) return { gl: ctx, isWebGL2: Boolean(globalThis.WebGL2RenderingContext && ctx instanceof globalThis.WebGL2RenderingContext) };
    } catch (e) { lastErr = e; }
  }
  if (lastErr) console.error(`No WebGL context: ${lastErr.message}`);
  return { gl: null, isWebGL2: false };
}

function flipOpaque(src, dst, w, h) {
  const row = w * 4;
  for (let y = 0; y < h; y++) {
    const d0 = y * row;
    src.copy(dst, d0, (h - 1 - y) * row, (h - y) * row);
    for (let i = 3; i < row; i += 4) dst[d0 + i] = 255;
  }
  return dst;
}

function applyClear(renderer, st) {
  renderer.setClearColor(0, 0);
  st.scene.background = null;
  for (const o of [st.set.root.children.filter((c) => c.isMesh), st.live?.bleeds ?? []].flat()) o.visible = false;
}

function enableGpuFlip(lens) {
  const last = lens?.composer?.passes?.at(-1);
  if (!last?.uniforms?.uFlipY || last.enabled === false || lens.composer.renderToScreen === false) return false;
  last.uniforms.uFlipY.value = 1;
  return true;
}

function createResolvePass(W, H, RW, RH, ss, clear) {
  const ssTex = new THREE.FramebufferTexture(RW, RH);
  const outRT = new THREE.WebGLRenderTarget(W, H, { type: THREE.UnsignedByteType, depthBuffer: false, samples: 0 });
  const resolveMat = new THREE.ShaderMaterial({
    uniforms: { tDiffuse: { value: ssTex }, uTexel: { value: new THREE.Vector2(1 / RW, 1 / RH) } },
    depthTest: false, depthWrite: false,
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
    fragmentShader: /* glsl */`
      uniform sampler2D tDiffuse; uniform vec2 uTexel; varying vec2 vUv;
      void main(){
        vec2 base = vec2(vUv.x, 1.0 - vUv.y) - uTexel * (float(${ss}) * 0.5 - 0.5);
        vec4 sum = vec4(0.0);
        for (int j = 0; j < ${ss}; j++) for (int i = 0; i < ${ss}; i++) {
          sum += texture2D(tDiffuse, base + uTexel * vec2(float(i), float(j)));
        }
        ${clear
          ? `float a = sum.a / ${ss * ss}.0; gl_FragColor = vec4(sum.a > 1e-4 ? sum.rgb / sum.a : vec3(0.0), a);`
          : `gl_FragColor = vec4(sum.rgb / ${ss * ss}.0, 1.0);`}
      }`,
  });
  const resolveGeo = new THREE.PlaneGeometry(2, 2);
  const resolveScene = new THREE.Scene();
  const resolveCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  resolveScene.add(new THREE.Mesh(resolveGeo, resolveMat));
  return {
    ssTex, outRT, scene: resolveScene, cam: resolveCam,
    dispose() { ssTex.dispose(); outRT.dispose(); resolveGeo.dispose(); resolveMat.dispose(); },
  };
}

function disposeStage(st) {
  if (!st) return;
  const geos = new Set(), mats = new Set(), texs = new Set(), rts = new Set(), lights = new Set(), inst = [];
  if (st.scene?.background?.isTexture) texs.add(st.scene.background);
  if (st.scene?.environment?.isTexture) texs.add(st.scene.environment);
  st.scene?.traverse((o) => {
    if (o.geometry) geos.add(o.geometry);
    if (o.material) {
      if (Array.isArray(o.material)) { for (const m of o.material) if (m) mats.add(m); }
      else mats.add(o.material);
    }
    if (o.isInstancedMesh) inst.push(o);
    if (o.isLight) {
      if (o.shadow?.map) rts.add(o.shadow.map);
      if (o.shadow?.mapPass) rts.add(o.shadow.mapPass);
      lights.add(o);
    }
  });
  for (const m of mats) {
    for (const v of Object.values(m)) if (v?.isTexture) texs.add(v);
    if (m.uniforms) for (const u of Object.values(m.uniforms)) if (u?.value?.isTexture) texs.add(u.value);
  }
  for (const o of inst) { try { o.dispose(); } catch {} }
  for (const rt of rts) { try { rt.dispose(); } catch {} }
  for (const t of texs) { try { t.dispose(); } catch {} }
  for (const g of geos) { try { g.dispose(); } catch {} }
  for (const m of mats) { try { m.dispose(); } catch {} }
  for (const l of lights) { try { l.dispose?.(); } catch {} }
  try { st.lens?.composer?.dispose?.(); } catch {}
}

// Persistent warm still renderer (--serve): keeps Node, Three.js, WebGL2 context, compiled shader programs,
// WASM SIMD128 worker pool, and pure-AST geometry cache hot across requests (JSON lines on stdin -> stdout).
if (serveMode) {
  // Keep stdout strictly reserved for JSON-lines responses so scene console calls never corrupt the stream.
  for (const k of ['log', 'info', 'debug', 'dir', 'table']) console[k] = (...a) => console.error(...a);
  const initSizeArg = opt('size', 'hd');
  const [initW, initH] = parseSize(initSizeArg);
  if (!(Number.isInteger(initW) && Number.isInteger(initH) && initW > 0 && initH > 0)) {
    console.error(`Unknown --size ${initSizeArg}. Use ${Object.keys(SIZES).join(', ')} or WxH.`); process.exit(1);
  }
  prewarmWasmPool({ keepAlive: true });
  const defaultSize = hasOpt('size') ? [initW, initH] : null;
  const parseNum = (v) => (typeof v === 'number' ? v : (typeof v === 'string' && v.trim() !== '' ? Number(v) : NaN));
  const canTryGL2 = Boolean(globalThis.WebGL2RenderingContext);
  let curW = initW, curH = initH;
  let { gl, isWebGL2 } = makeGL(curW, curH, canTryGL2);
  if (!gl) { console.error(`Could not make a WebGL context.\n${NO_GL}`); process.exit(1); }
  if (gl.drawingBufferWidth !== curW || gl.drawingBufferHeight !== curH) {
    const got = `${gl.drawingBufferWidth}x${gl.drawingBufferHeight}`;
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    console.error(`WebGL drawing buffer clamped to ${got} (requested ${curW}x${curH}).`);
    process.exit(1);
  }
  const resizeExt = gl.getExtension('STACKGL_resize_drawingbuffer');
  const canvas = { width: curW, height: curH, style: {}, addEventListener() {}, removeEventListener() {}, getContext: () => gl };
  const renderer = new THREE.WebGLRenderer({ canvas, context: gl, antialias: false, powerPreference: 'high-performance' });
  renderer.setSize(curW, curH, false);
  const modCache = new Map();
  let importSeq = 0;
  let readBuf = Buffer.allocUnsafe(curW * curH * 4);
  let flipBuf = null;
  let resolver = null, resolverKey = '';
  const copyOrigin = new THREE.Vector2(0, 0);

  const ensureSize = (rw, rh) => {
    if (rw === curW && rh === curH) return;
    if (!resizeExt) throw new Error(`STACKGL_resize_drawingbuffer unavailable to resize ${curW}x${curH} -> ${rw}x${rh}`);
    resizeExt.resize(rw, rh);
    if (gl.drawingBufferWidth !== rw || gl.drawingBufferHeight !== rh) {
      const got = `${gl.drawingBufferWidth}x${gl.drawingBufferHeight}`;
      curW = gl.drawingBufferWidth; curH = gl.drawingBufferHeight;
      canvas.width = curW; canvas.height = curH;
      renderer.setSize(curW, curH, false);
      throw new Error(`WebGL drawing buffer clamped to ${got} (requested ${rw}x${rh})`);
    }
    canvas.width = rw; canvas.height = rh;
    renderer.setSize(rw, rh, false);
    curW = rw; curH = rh;
  };
  const getResolver = (W, H, RW, RH, ss, isClear) => {
    const key = `${W}x${H}x${ss}x${isClear ? 1 : 0}`;
    if (resolverKey !== key) {
      resolver?.dispose();
      resolver = createResolvePass(W, H, RW, RH, ss, isClear);
      resolverKey = key;
    }
    return resolver;
  };

  let lastStage = null, serveClosed = false, stdoutBroken = false;
  const cleanupServe = () => {
    if (serveClosed) return;
    serveClosed = true;
    globalThis.cancelAnimationFrame ??= () => {};
    try {
      disposeStage(lastStage); lastStage = null;
      resolver?.dispose(); resolver = null; resolverKey = '';
      killWasmPool(undefined, true);
      renderer.dispose();
      gl.getExtension('WEBGL_lose_context')?.loseContext();
    } catch {}
  };
  const writeStdout = (text) => {
    if (stdoutBroken || process.stdout.destroyed || process.stdout.writableEnded) return Promise.resolve();
    const ok = process.stdout.write(text);
    if (ok) return Promise.resolve();
    return new Promise((resolve) => {
      const done = () => { process.stdout.off('drain', done); process.stdout.off('error', done); process.stdout.off('close', done); resolve(); };
      process.stdout.once('drain', done); process.stdout.once('error', done); process.stdout.once('close', done);
    });
  };
  process.stdout.on('error', (e) => {
    stdoutBroken = true;
    if (e?.code === 'EPIPE') { cleanupServe(); process.exit(0); }
  });
  const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  const handleReq = async (line) => {
    const trimmed = line.trim();
    if (!trimmed) return;
    const tReq = performance.now();
    let stage = null;
    try {
      const req = JSON.parse(trimmed);
      if (!req || typeof req !== 'object' || typeof req.scene !== 'string') throw new Error('Request requires a scene path');
      if (req.out != null && (typeof req.out !== 'string' || !req.out)) throw new Error('Invalid out path');
      const stillVal = req.still ?? 0;
      if (stillVal !== 'end' && !Number.isFinite(parseNum(stillVal))) {
        throw new Error(`Invalid still time ${stillVal}`);
      }
      const sp = path.resolve(req.scene);
      if (!fs.existsSync(sp)) throw new Error(`Scene file not found: ${sp}`);
      const st = fs.statSync(sp);
      const statKey = `${st.mtimeMs}:${st.ctimeMs}:${st.size}:${st.ino}`;
      let cached = modCache.get(sp);
      if (!cached || cached.statKey !== statKey || req.reload) {
        // Always append a unique query token so a failed first import never poisons Node's bare-URL ESM cache.
        const url = `${pathToFileURL(sp).href}?v=${++importSeq}`;
        const mod = await import(url);
        cached = { statKey, mod };
        modCache.set(sp, cached);
      }
      const mod = cached.mod;
      const base = { ...DEFAULT_META, ...(mod.meta || {}) };
      const [W, H] = req.size != null ? parseSize(req.size) : (defaultSize ?? parseSize(base.size));
      if (!(Number.isInteger(W) && Number.isInteger(H) && W > 0 && H > 0)) throw new Error(`Invalid size ${req.size ?? base.size}`);
      const ov = {};
      if (req.fps != null) {
        const n = parseNum(req.fps);
        if (!(Number.isFinite(n) && n > 0)) throw new Error(`Invalid fps ${req.fps}`);
        ov.fps = n;
      }
      if (req.seconds != null) {
        const n = parseNum(req.seconds);
        if (!(Number.isFinite(n) && n > 0)) throw new Error(`Invalid seconds ${req.seconds}`);
        ov.seconds = n;
      }
      if (req.grain != null) {
        const n = parseNum(req.grain);
        if (!(Number.isFinite(n) && n >= 0)) throw new Error(`Invalid grain ${req.grain}`);
      }
      if (req.light != null) {
        if (!Object.hasOwn(LIGHTS, req.light)) throw new Error(`Unknown light ${req.light}`);
        ov.light = req.light;
      }
      if (req.nolens) ov.lens = false;
      const isClear = Boolean(req.clear);
      const useL = ov.lens !== false && base.lens !== false;
      if (isClear && useL) ov.lens = { ...ov.lens, clear: true, vignette: 0 };
      const lensSamples = (typeof ov.lens === 'object' ? ov.lens?.samples : undefined)
        ?? (typeof base.lens === 'object' ? base.lens?.samples : undefined) ?? 4;
      let ss;
      if (req.ss != null) {
        ss = parseNum(req.ss);
        if (!Number.isInteger(ss) || ss < 1 || ss > 8) throw new Error(`Invalid ss ${req.ss}`);
      } else {
        ss = isWebGL2 && useL && lensSamples > 0 ? 1 : 2;
      }
      if (isWebGL2 && ss > 1 && useL) ov.lens = { ...ov.lens, samples: 0 };
      const RW = W * ss, RH = H * ss;
      renderer.setRenderTarget(null);
      renderer.setClearColor(0x000000, 1);
      ensureSize(RW, RH);
      const prevCache = process.env.CLAY_SCULPT_CACHE;
      if (req.nocache) process.env.CLAY_SCULPT_CACHE = '0';
      const tBuild0 = performance.now();
      try {
        stage = await createStage(mod, { renderer, width: W, height: H, headless: true, overrides: ov });
      } finally {
        if (req.nocache) { if (prevCache === undefined) delete process.env.CLAY_SCULPT_CACHE; else process.env.CLAY_SCULPT_CACHE = prevCache; }
      }
      if (isClear) applyClear(renderer, stage);
      if (req.grain != null) stage.lens?.set({ grain: Number(req.grain) });
      const useResolve = ss > 1 || isClear;
      const gpuFlip = !useResolve && enableGpuFlip(stage.lens);
      const tBuild1 = performance.now();

      const fps = stage.meta.fps, secs = req.seconds != null ? Number(req.seconds) : stage.meta.seconds;
      const t = stillVal === 'end' ? Math.round(secs * fps - 1) / fps : Number(stillVal);
      if (!Number.isFinite(t)) throw new Error(`Invalid still time ${stillVal}`);
      renderer.setRenderTarget(null);
      // Keep lastStage alive across shoot(t) so Three.js WebGLPrograms refcounts stay >= 1 (0 ms shader recompile),
      // then dispose the previous stage right after the new materials have acquired their compiled programs.
      stage.shoot(t);
      let activeRes = null;
      if (useResolve) {
        activeRes = getResolver(W, H, RW, RH, ss, isClear);
        renderer.copyFramebufferToTexture(copyOrigin, activeRes.ssTex);
        renderer.setRenderTarget(activeRes.outRT);
        renderer.render(activeRes.scene, activeRes.cam);
      }
      const prev = lastStage; lastStage = stage; stage = null;
      disposeStage(prev);
      const tShoot1 = performance.now();

      const needBytes = W * H * 4;
      if (readBuf.byteLength !== needBytes) readBuf = Buffer.allocUnsafe(needBytes);
      let pixels = readBuf;
      renderer.setRenderTarget(activeRes ? activeRes.outRT : null);
      if (activeRes || gpuFlip) {
        gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, readBuf);
      } else {
        if (!flipBuf || flipBuf.byteLength !== needBytes) flipBuf = Buffer.allocUnsafe(needBytes);
        gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, flipBuf);
        flipOpaque(flipBuf, readBuf, W, H);
      }
      renderer.setRenderTarget(null);
      const tRead1 = performance.now();

      const outBase = req.out || path.join('out', path.basename(sp, '.js'));
      const file = outBase.endsWith('.png') ? outBase : `${outBase}.png`;
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file, encodePNG(W, H, pixels, req.fast ?? fastPng));
      const tEnd = performance.now();
      await writeStdout(JSON.stringify({
        ok: true, file, width: W, height: H,
        ms: +(tEnd - tReq).toFixed(2),
        buildMs: +(tBuild1 - tBuild0).toFixed(2),
        shootMs: +(tShoot1 - tBuild1).toFixed(2),
        readMs: +(tRead1 - tShoot1).toFixed(2),
        pngMs: +(tEnd - tRead1).toFixed(2),
      }) + '\n');
    } catch (err) {
      await writeStdout(JSON.stringify({ ok: false, error: err?.message || String(err) }) + '\n');
    } finally {
      renderer.setRenderTarget(null);
      disposeStage(stage);
    }
  };
  const pendingLines = [];
  let draining = false, stdinClosed = false;
  const drainLines = async () => {
    if (draining) return;
    draining = true;
    while (pendingLines.length > 0) {
      const next = pendingLines.shift();
      if (pendingLines.length < 4 && !stdinClosed) rl.resume();
      await handleReq(next);
    }
    draining = false;
    if (stdinClosed) {
      if (!stdoutBroken && !process.stdout.destroyed && !process.stdout.writableEnded) {
        await new Promise((resolve) => {
          const done = () => { process.stdout.off('error', done); process.stdout.off('close', done); resolve(); };
          process.stdout.once('error', done); process.stdout.once('close', done);
          process.stdout.write('', done);
        });
      }
      cleanupServe();
      process.exit(0);
    }
  };
  rl.on('line', (line) => {
    pendingLines.push(line);
    if (pendingLines.length >= 4) rl.pause();
    drainLines();
  });
  rl.on('close', () => { stdinClosed = true; drainLines(); });
  process.once('SIGINT', () => { cleanupServe(); process.exit(130); });
  process.once('SIGTERM', () => { cleanupServe(); process.exit(143); });
  await new Promise(() => {});
}

const mod = await import(pathToFileURL(scenePath).href);
const base = { ...DEFAULT_META, ...(mod.meta || {}) };
const sizeArg = opt('size', null);
const [W, H] = sizeArg ? parseSize(sizeArg) : parseSize(base.size);
if (!(Number.isInteger(W) && Number.isInteger(H) && W > 0 && H > 0)) { console.error(`Unknown --size ${sizeArg}. Use ${Object.keys(SIZES).join(', ')} or WxH.`); process.exit(1); }
const overrides = {};
const fpsRaw = opt('fps', null);
if (fpsRaw != null) {
  const n = Number(fpsRaw);
  if (fpsRaw === true || !(Number.isFinite(n) && n > 0)) { console.error(`--fps must be a positive number, not ${fpsRaw}`); process.exit(1); }
  overrides.fps = n;
}
const secRaw = opt('seconds', null);
if (secRaw != null) {
  const n = Number(secRaw);
  if (secRaw === true || !(Number.isFinite(n) && n > 0)) { console.error(`--seconds must be a positive number, not ${secRaw}`); process.exit(1); }
}
const grainRaw = opt('grain', null);
if (grainRaw != null) {
  const n = Number(grainRaw);
  if (grainRaw === true || !(Number.isFinite(n) && n >= 0)) { console.error(`--grain must be a non-negative number, not ${grainRaw}`); process.exit(1); }
}
if (opt('light', null) != null) {
  // claySet falls back to reading the name as colours, so a typo would render a black picture without a word.
  const light = opt('light');
  if (!Object.hasOwn(LIGHTS, light)) { console.error(`Unknown --light ${light}. Use ${Object.keys(LIGHTS).join(', ')}.`); process.exit(1); }
  overrides.light = light;
}
if (opt('nolens', false)) overrides.lens = false;
const clear = opt('clear', false) !== false;
if (clear && ['mp4', 'gif', 'crop', 'sheet'].some((k) => args.includes('--' + k))) { console.error('--clear works with --still and --webp (or --frames)'); process.exit(1); }
const useLens = overrides.lens !== false && base.lens !== false;
const out = opt('out', path.join('out', path.basename(scenePath, '.js')));
fs.mkdirSync(path.dirname(out), { recursive: true });

const exporting = opt('glb', false) !== false || opt('obj', false) !== false;
if (exporting) overrides.lens = false;
const baseOverrides = { ...overrides };
const still = opt('still', null);
const sheet = opt('sheet', null);
if (sheet != null && sheet !== true) {
  const n = Number(sheet);
  if (!Number.isInteger(n) || n < 1) { console.error(`--sheet must be a positive integer, not ${sheet}`); process.exit(1); }
}
const crop = opt('crop', null);
const useCrop = still != null && crop != null;
const want = (k) => opt(k, false) !== false;
const wantFrames = want('frames');
const wantMp4 = want('mp4') || !(clear || want('gif') || want('webp') || wantFrames);
const wantWebp = want('webp') || (clear && !wantFrames);
const wantGif = want('gif');
const isVideo = !exporting && !want('stats') && !want('loopcheck') && still == null && sheet == null;
const smallRaw = opt('width', opt('gif-width', Math.min(W, 640)));
const small = Math.round(Number(smallRaw));
if (!(Number.isFinite(small) && small >= 2)) { console.error(`--width must be a positive number of pixels, not ${smallRaw}`); process.exit(1); }

const ssGiven = hasOpt('ss');
const ssRaw = opt('ss', null);
if (ssGiven) {
  const n = Number(ssRaw);
  if (ssRaw === true || !Number.isInteger(n) || n < 1 || n > 8) {
    console.error(`--ss must be a whole number from 1 to 8, not ${ssRaw}`); process.exit(1);
  }
}
const reqWorkers = opt('workers', null);
if (reqWorkers != null) {
  const n = Number(reqWorkers);
  if (reqWorkers === true || !Number.isInteger(n) || n < 1) {
    console.error(`--workers must be a positive integer, not ${reqWorkers}`); process.exit(1);
  }
}
let sliceEnv = null;
if (isVideo && process.env.CLAY_SLICE) {
  try { sliceEnv = JSON.parse(process.env.CLAY_SLICE); } catch (e) { console.error(`Invalid CLAY_SLICE: ${e.message}`); process.exit(1); }
  delete process.env.CLAY_SLICE;
}

// Pre-warm WASM SIMD128 worker pool right before makeGL() so the ~20 ms worker spawn overlaps GL init (~45 ms).
if (!sliceEnv) prewarmWasmPool({ keepAlive: watchMode });

// Open the WebGL context once at the target size: with WebGL2 + lens (4x MSAA + FXAA), ss=1 matches the browser
// stage without shading 4x pixels; --crop, --nolens, samples=0, WebGL1 fallback, and explicit --ss keep ss=2 (or requested).
const canTryGL2 = Boolean(globalThis.WebGL2RenderingContext);
const lensSamples = (typeof baseOverrides.lens === 'object' ? baseOverrides.lens?.samples : undefined)
  ?? (typeof base.lens === 'object' ? base.lens?.samples : undefined) ?? 4;
let ss = ssGiven ? Number(ssRaw) : (canTryGL2 && useLens && lensSamples > 0 && !useCrop ? 1 : 2);
let RW = exporting ? 64 : W * ss, RH = exporting ? 64 : H * ss;
let { gl, isWebGL2 } = makeGL(RW, RH, canTryGL2);
if (!gl) { killWasmPool(undefined, true); console.error(`Could not make a WebGL context.\n${NO_GL}`); process.exit(1); }
if (!exporting && !isWebGL2 && !ssGiven && ss === 1) {
  gl.getExtension('WEBGL_lose_context')?.loseContext();
  ss = 2; RW = W * ss; RH = H * ss;
  ({ gl, isWebGL2 } = makeGL(RW, RH, false));
  if (!gl) { killWasmPool(undefined, true); console.error(`Could not make a WebGL context.\n${NO_GL}`); process.exit(1); }
}
if (!exporting && (gl.drawingBufferWidth !== RW || gl.drawingBufferHeight !== RH)) {
  const got = `${gl.drawingBufferWidth}x${gl.drawingBufferHeight}`;
  gl.getExtension('WEBGL_lose_context')?.loseContext();
  killWasmPool(undefined, true);
  console.error(`WebGL drawing buffer clamped to ${got} (requested ${RW}x${RH}); try a smaller --size or --ss.`);
  process.exit(1);
}
const stageOverridesFor = (metaObj) => {
  const ov = { ...baseOverrides };
  const wantLens = ov.lens !== false && (metaObj?.lens !== false);
  if (clear && wantLens) ov.lens = { ...(typeof ov.lens === 'object' ? ov.lens : {}), clear: true, vignette: 0 };
  if (isWebGL2 && ss > 1 && !useCrop && wantLens && !exporting) ov.lens = { ...(typeof ov.lens === 'object' ? ov.lens : {}), samples: 0 };
  return ov;
};

const canvas = { width: RW, height: RH, style: {}, addEventListener() {}, removeEventListener() {}, getContext: () => gl };
let renderer = null, stage = null, resolvePass = null, glCleaned = false;
function cleanupGL() {
  if (glCleaned) return;
  glCleaned = true;
  globalThis.cancelAnimationFrame ??= () => {};
  try {
    killWasmPool(undefined, true);
    resolvePass?.dispose();
    disposeStage(stage);
    renderer?.dispose();
    gl.getExtension('WEBGL_lose_context')?.loseContext();
  } catch {}
}
const exit = (code = 0) => { cleanupGL(); process.exit(code); };

try {
renderer = new THREE.WebGLRenderer({ canvas, context: gl, antialias: false, powerPreference: 'high-performance' });
renderer.setSize(RW, RH, false);
const dbgInfo = gl.getExtension('WEBGL_debug_renderer_info');
const glRendererStr = String((dbgInfo && gl.getParameter(dbgInfo.UNMASKED_RENDERER_WEBGL)) || gl.getParameter(gl.RENDERER) || '');
const isSoftGL = /swiftshader|llvmpipe|softpipe|software/i.test(glRendererStr);
const maySpawnWorkers = isVideo && !sliceEnv && base.loop !== false
  && Math.round(Number(opt('seconds', base.seconds)) * Number(baseOverrides.fps ?? base.fps)) >= 8
  && (reqWorkers != null ? Number(reqWorkers) > 1 : isSoftGL);
const sculptWork = sliceEnv ? { from: v8.deserialize(fs.readFileSync(sliceEnv.sculptFile)) } : (maySpawnWorkers ? {} : null);

const tb = Date.now();
const initOverrides = stageOverridesFor(base);
stage = sculptWork
  ? await sculpted(sculptWork, () => createStage(mod, { renderer, width: W, height: H, headless: true, overrides: initOverrides }))
  : await createStage(mod, { renderer, width: W, height: H, headless: true, overrides: initOverrides });
if (sliceEnv && sculptWork) { sculptWork.pieces = null; sculptWork.from = null; }
if (clear) applyClear(renderer, stage);
const buildSeconds = (Date.now() - tb) / 1000;
if (grainRaw != null) stage.lens?.set({ grain: Number(grainRaw) });
const fps = stage.meta.fps;
const seconds = secRaw != null ? Number(secRaw) : stage.meta.seconds;

// GPU resolve pass (Y-flip + exact ss x ss box filter + --clear premultiplied-alpha unpremultiply) whenever
// ss > 1 or --clear (without --crop). Always renders the scene to the default framebuffer first so Three.js
// applies tone mapping and sRGB encoding even under --nolens / meta.lens = false.
const useResolve = !exporting && !useCrop && (ss > 1 || clear);
let gpuFlip = !exporting && !useCrop && !useResolve && enableGpuFlip(stage.lens);
const copyOrigin = new THREE.Vector2(0, 0);
resolvePass = useResolve ? createResolvePass(W, H, RW, RH, ss, clear) : null;

function renderCurrentResolved(st = stage) {
  renderer.setRenderTarget(null);
  st.redraw();
  if (resolvePass) {
    renderer.copyFramebufferToTexture(copyOrigin, resolvePass.ssTex);
    renderer.setRenderTarget(resolvePass.outRT);
    renderer.render(resolvePass.scene, resolvePass.cam);
  }
}
function renderResolved(t, st = stage) { st.pose(t); renderCurrentResolved(st); }

const frameBytes = W * H * 4;
let singleBuf = null, flipScratch = null;
const getSingleBuf = () => (singleBuf ??= Buffer.allocUnsafe(frameBytes));
const getFlipScratch = () => (flipScratch ??= Buffer.allocUnsafe(frameBytes));
function readResolved(dst = getSingleBuf(), flipped = gpuFlip) {
  renderer.setRenderTarget(resolvePass ? resolvePass.outRT : null);
  if (resolvePass || flipped) {
    gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, dst);
    return dst;
  }
  const scratch = getFlipScratch();
  gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, scratch);
  return flipOpaque(scratch, dst, W, H);
}
function shootRaw(t, dst = getSingleBuf(), st = stage, flipped = gpuFlip) { renderResolved(t, st); return readResolved(dst, flipped); }
function shootCurrentRaw(dst = getSingleBuf()) { renderCurrentResolved(); return readResolved(dst); }

// The box x, y, w, h (pixels of the delivered W x H image) straight from the supersampled render: ss times larger,
// with detail drawn at that size. Reads only the cropped sub-rectangle from GL.
function grabBox(x, y, w, h) {
  const X = Math.round(x * ss), Y = Math.round(y * ss), BW = Math.round(w * ss), BH = Math.round(h * ss);
  const px = Buffer.allocUnsafe(BW * BH * 4);
  renderer.setRenderTarget(null);
  gl.readPixels(X, RH - Y - BH, BW, BH, gl.RGBA, gl.UNSIGNED_BYTE, px);
  const outBuf = Buffer.allocUnsafe(BW * BH * 4), row = BW * 4;
  for (let j = 0; j < BH; j++) {
    px.copy(outBuf, j * row, (BH - 1 - j) * row, (BH - j) * row);
    for (let i = 3; i < row; i += 4) outBuf[j * row + i] = 255;
  }
  return { width: BW, height: BH, data: outBuf };
}

// Double-buffered async PBO pipeline (WebGL2) to overlap GPU rendering with readback and ffmpeg encoding.
// Allocates frame buffers from a reusable pool returned after consumers finish flushing each write.
async function streamFrames(start, end, onFrame) {
  const count = end - start;
  if (!(count > 0)) return;
  const freeBufs = [];
  const takeBuf = () => freeBufs.pop() || Buffer.allocUnsafe(frameBytes);
  const releaseBuf = (b) => { if (freeBufs.length < 8) freeBufs.push(b); };
  if (!isWebGL2 || count <= 1) {
    for (let i = start; i < end; i++) {
      renderResolved(i / fps);
      const buf = takeBuf();
      readResolved(buf);
      await onFrame(i, buf, releaseBuf);
    }
    return;
  }
  const pbos = [gl.createBuffer(), gl.createBuffer()];
  try {
    for (const pbo of pbos) {
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pbo);
      gl.bufferData(gl.PIXEL_PACK_BUFFER, frameBytes, gl.STREAM_READ);
    }
    gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
    const readSlot = async (idx) => {
      const buf = takeBuf();
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pbos[(idx - start) & 1]);
      if (useResolve || gpuFlip) {
        gl.getBufferSubData(gl.PIXEL_PACK_BUFFER, 0, buf);
      } else {
        const scratch = getFlipScratch();
        gl.getBufferSubData(gl.PIXEL_PACK_BUFFER, 0, scratch);
        flipOpaque(scratch, buf, W, H);
      }
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
      await onFrame(idx, buf, releaseBuf);
    };
    for (let i = start; i < end; i++) {
      renderResolved(i / fps);
      renderer.setRenderTarget(resolvePass ? resolvePass.outRT : null);
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pbos[(i - start) & 1]);
      gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, 0);
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
      if (i > start) await readSlot(i - 1);
    }
    await readSlot(end - 1);
  } finally {
    gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
    for (const pbo of pbos) gl.deleteBuffer(pbo);
  }
}

// Backpressure-safe write helper that never deadlocks if the target stream closes or errors mid-write.
function writeChunk(stream, buf, onDone) {
  if (stream.destroyed || stream.writableEnded || stream.errored) { onDone(); return null; }
  const ok = stream.write(buf, () => onDone());
  if (ok) return null;
  return new Promise((resolve) => {
    const fin = () => { stream.off('drain', fin); stream.off('error', fin); stream.off('close', fin); resolve(); };
    stream.once('drain', fin); stream.once('error', fin); stream.once('close', fin);
  });
}

if (sliceEnv) {
  const ws = fs.createWriteStream(sliceEnv.rawFile);
  let wsErr = null;
  ws.on('error', (e) => { wsErr = e; });
  try {
    await streamFrames(sliceEnv.start, sliceEnv.end, async (_i, buf, release) => {
      if (wsErr) { release(buf); throw wsErr; }
      const wait = writeChunk(ws, buf, () => release(buf));
      if (wait) await wait;
      if (wsErr) throw wsErr;
    });
    await new Promise((resolve, reject) => {
      if (wsErr) return reject(wsErr);
      ws.once('error', reject);
      ws.once('close', resolve);
      ws.end();
    });
  } finally { cleanupGL(); }
  process.exit(0);
}

const t0 = Date.now();
if (exporting) {
  const { toGLB, toOBJ } = await import('../assets/lib/clayexport.js');
  const at = opt('at', null) == null ? null : Number(opt('at'));
  const scale = Number(opt('scale', 1)), withSet = opt('set', false) !== false;
  const name = path.basename(out);
  if (opt('glb', false) !== false) {
    const buf = await toGLB(stage.scene, { stage, at, set: withSet, scale, name });
    fs.writeFileSync(`${out}.glb`, Buffer.from(buf));
    const moving = at == null && /"animations"/.test(Buffer.from(buf).subarray(20, 20 + Buffer.from(buf).readUInt32LE(12)).toString());
    console.log(`glb ${out}.glb (${(buf.byteLength / 1e6).toFixed(1)} MB, ${moving ? `${stage.meta.seconds} s of motion at ${fps} fps` : `posed at ${at ?? stage.meta.still ?? 0} s`}) in ${((Date.now() - tb) / 1000).toFixed(1)} s`);
  }
  if (opt('obj', false) !== false) {
    stage.pose(at ?? stage.meta.still ?? 0);
    const { obj, mtl } = toOBJ(stage.scene, { set: withSet, scale, name });
    fs.writeFileSync(`${out}.obj`, obj); fs.writeFileSync(`${out}.mtl`, mtl);
    console.log(`obj ${out}.obj + ${name}.mtl (${(obj.length / 1e6).toFixed(1)} MB, posed at ${at ?? stage.meta.still ?? 0} s)`);
  }
  exit(0);
}
if (opt('stats', false)) {
  // What a browser will have to carry: sculpt time (this machine), draw calls and triangles in view at t = 1.
  stage.shoot(Math.min(1, seconds)); let draws = 0, tris = 0;
  stage.scene.traverse((o) => { if (o.isMesh && o.visible && o.parent?.visible !== false) { draws++; const g = o.geometry; tris += (g.index ? g.index.count : g.attributes.position.count) / 3; } });
  console.log(`build ${buildSeconds.toFixed(1)} s, ${draws} meshes, ${(tris / 1e6).toFixed(2)} M triangles`);
  // Where that goes. Clones share one geometry: sculpted once, drawn as many times as there are copies.
  const byGeo = new Map();
  stage.scene.traverse((o) => {
    if (!o.isMesh || !o.geometry) return;
    const g = o.geometry, e = byGeo.get(g) || { copies: 0, mesh: o, cost: sculptCost(g), near: Infinity };
    e.copies++; byGeo.set(g, e);
    // How close the nearest copy comes to the lens, for the size of one sculpting cell on screen.
    if (!g.boundingSphere) g.computeBoundingSphere();
    const c = g.boundingSphere.center.clone().applyMatrix4(o.matrixWorld), sc = new THREE.Vector3().setFromMatrixScale(o.matrixWorld);
    e.near = Math.min(e.near, Math.max(0.05, c.distanceTo(stage.camera.position) - g.boundingSphere.radius * Math.max(sc.x, sc.y, sc.z)));
    e.scale = Math.max(e.scale || 0, sc.x, sc.y, sc.z);
  });
  const rows = [...byGeo.values()].map((e) => {
    const g = e.mesh.geometry, t = (g.index ? g.index.count : g.attributes.position.count) / 3;
    const c = e.mesh.material?.color, p = new THREE.Vector3(); e.mesh.getWorldPosition(p);
    let name = e.mesh.name; for (let o = e.mesh.parent; !name && o && o !== stage.scene; o = o.parent) name = o.name;
    // One cell on screen in pixels: cells under about half a pixel are triangles nobody can see.
    const px = e.cost?.cell && stage.camera.isPerspectiveCamera
      ? (e.cost.cell * e.scale * H) / (2 * e.near * Math.tan(THREE.MathUtils.degToRad(stage.camera.fov) / 2)) : null;
    return { ms: e.cost?.ms ?? 0, tris: t * e.copies, copies: e.copies, cell: e.cost?.cell, px,
      what: `${name ? name + ' ' : ''}${c ? '#' + c.getHexString() : ''} at ${p.toArray().map((v) => v.toFixed(2)).join(', ')}` };
  });
  const list = (title, key, fmt) => {
    const top = rows.filter((r) => r[key] > 0).sort((a, b) => b[key] - a[key]).slice(0, 6);
    if (!top.length) return;
    console.log(title);
    for (const r of top) console.log(`  ${fmt(r).padEnd(10)} ${r.what}${r.copies > 1 ? ` (x${r.copies})` : ''}${r.cell ? `, cell ${r.cell.toFixed(3)}` : ""}${r.px ? ` (${r.px.toFixed(1)} px)` : ""}`);
  };
  list('slowest to sculpt:', 'ms', (r) => `${(r.ms / 1000).toFixed(2)} s`);
  list('most triangles drawn:', 'tris', (r) => `${(r.tris / 1e3).toFixed(0)} k tris`);
  // Pieces sculpted much finer than the screen can show, with the detail that would look the same.
  const fine = rows.filter((r) => r.px != null && r.px < 0.5 && r.tris > 20e3).sort((a, b) => b.tris - a.tris).slice(0, 6);
  if (fine.length) {
    console.log(`finer than the screen (one cell on screen at ${W}x${H}, nearest copy):`);
    for (const r of fine) console.log(`  ${(r.px.toFixed(2) + ' px').padEnd(10)} ${r.what}${r.copies > 1 ? ` (x${r.copies})` : ''}: detail ${Math.round(1 / r.cell)} -> ${Math.max(20, Math.round(r.px / 0.75 / r.cell))} looks the same, about ${Math.round(100 * (1 - (r.px / 0.75) ** 2))}% fewer triangles`);
  }
  const warn = [];
  if (buildSeconds > 6) warn.push('sculpting takes long: lower detail on big flat pieces, reuse geometry for repeats');
  if (tris > 2e6) warn.push(fine.length ? 'heavy for phones: start with the pieces finer than the screen, above' : 'heavy for phones: lower detail on large pieces, clone repeated pieces');
  if (draws > 400) warn.push('many draw calls: merge small static pieces or clone fewer');
  for (const w of warn) console.log('  ! ' + w);
  exit(0);
}
if (opt('loopcheck', false)) {
  // Mean change per pixel between two frames, 0..255. A loop closes when its wrap (last frame -> first) is a
  // step like any other; a pose or a puff that does not go round cleanly shows as a wrap far bigger than a step.
  const n = Math.round(seconds * fps);
  if (!stage.meta.loop || n < 4) { console.log('not a loop (meta.loop is false, or under 4 frames): nothing to check'); exit(0); }
  const diff = (a, b) => { let d = 0; for (let i = 0; i < a.length; i += 4) d += Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]); return d / (a.length / 4) / 3; };
  // Hold the boil and the film grain still, so the numbers measure the poses, not the shimmer every frame has.
  const { boil } = await import('../assets/lib/claykit.js');
  stage.lens?.set({ grain: 0 });
  const bufA = Buffer.allocUnsafe(frameBytes), bufB = Buffer.allocUnsafe(frameBytes);
  const shootBuf = (t, dst) => { stage.pose(t); boil(0); return shootCurrentRaw(dst); };
  const steps = [];
  for (let k = 0; k < 6; k++) { const f = Math.floor((k + 0.5) * (n - 1) / 6); steps.push(diff(shootBuf(f / fps, bufA), shootBuf((f + 1) / fps, bufB))); }
  steps.sort((a, b) => a - b);
  const step = (steps[2] + steps[3]) / 2, wrap = diff(shootBuf((n - 1) / fps, bufA), shootBuf(0, bufB));
  const ratio = wrap / Math.max(step, 0.05);
  console.log(`wrap ${wrap.toFixed(2)} vs a typical step ${step.toFixed(2)} (mean change per pixel, 0-255): ${ratio.toFixed(1)}x`);
  if (ratio > 2) console.log(`  ! the loop jumps where it wraps: something does not go round a whole number of times in ${seconds} s. Compare --still end with --still 0`);
  else console.log('  loop closes');
  exit(ratio > 2 ? 2 : 0);
}
if (still != null) {
  const t = still === true ? 0 : still === 'end' ? Math.round(seconds * fps - 1) / fps : Number(still);
  if (!Number.isFinite(t)) { console.error(`--still takes seconds or "end", not ${still}`); exit(1); }
  if (useCrop) {
    const [x, y, w, h] = String(crop).split(',').map(Number);
    if (![x, y, w, h].every(Number.isFinite) || w <= 0 || h <= 0 || x < 0 || y < 0 || x + w > W || y + h > H) {
      console.error(`--crop takes x,y,w,h inside the ${W}x${H} image, like --crop 600,200,320,180`); exit(1);
    }
    stage.shoot(t);
    const file = `${out}-crop.png`, box = grabBox(x, y, w, h);
    fs.writeFileSync(file, encodePNG(box.width, box.height, box.data));
    console.log(`crop ${file} (${w}x${h} at ${x},${y}, drawn ${ss}x: ${box.width}x${box.height}) at ${t.toFixed(3)} s`);
  } else {
    const file = `${out}.png`;
    fs.writeFileSync(file, encodePNG(W, H, shootRaw(t)));
    console.log(`still ${file} (${W}x${H}) at ${t.toFixed(3)} s in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  }
  if (watchMode) {
    let ver = 0, timer = null, busy = false, dirty = false;
    const watchDir = path.dirname(scenePath), watchFile = path.basename(scenePath);
    const rerun = async () => {
      if (busy) { dirty = true; return; }
      busy = true;
      let nextStage = null;
      try {
        const tw0 = performance.now();
        const nextMod = await import(`${pathToFileURL(scenePath).href}?v=${++ver}`);
        const nextBase = { ...DEFAULT_META, ...(nextMod.meta || {}) };
        renderer.setRenderTarget(null);
        renderer.setClearColor(0x000000, 1);
        nextStage = await createStage(nextMod, { renderer, width: W, height: H, headless: true, overrides: stageOverridesFor(nextBase) });
        if (clear) applyClear(renderer, nextStage);
        if (grainRaw != null) nextStage.lens?.set({ grain: Number(grainRaw) });
        const nextGpuFlip = !exporting && !useCrop && !useResolve && enableGpuFlip(nextStage.lens);
        const nextFps = nextStage.meta.fps, nextSecs = secRaw != null ? Number(secRaw) : nextStage.meta.seconds;
        const nextT = still === true ? 0 : still === 'end' ? Math.round(nextSecs * nextFps - 1) / nextFps : Number(still);
        if (!Number.isFinite(nextT)) throw new Error(`Invalid still time ${still}`);
        if (useCrop) {
          const [x, y, w, h] = String(crop).split(',').map(Number);
          renderer.setRenderTarget(null);
          nextStage.shoot(nextT);
          const box = grabBox(x, y, w, h);
          fs.writeFileSync(`${out}-crop.png`, encodePNG(box.width, box.height, box.data));
        } else {
          fs.writeFileSync(`${out}.png`, encodePNG(W, H, shootRaw(nextT, getSingleBuf(), nextStage, nextGpuFlip)));
        }
        const prevStage = stage;
        stage = nextStage; nextStage = null; gpuFlip = nextGpuFlip;
        disposeStage(prevStage);
        console.log(`watch ${out}${useCrop ? '-crop' : ''}.png in ${(performance.now() - tw0).toFixed(0)} ms`);
      } catch (e) {
        console.error(`watch error: ${e?.message || e}`);
      } finally {
        disposeStage(nextStage);
        busy = false;
        if (dirty) { dirty = false; rerun(); }
      }
    };
    const watcher = fs.watch(watchDir, (_evt, filename) => {
      if (filename && filename !== watchFile) return;
      clearTimeout(timer);
      timer = setTimeout(rerun, 40);
    });
    watcher.on('error', (e) => console.error(`watch error: ${e?.message || e}`));
    const stopWatch = (sig) => { clearTimeout(timer); watcher.close(); cleanupGL(); process.exit(sig === 'SIGINT' ? 130 : 143); };
    process.once('SIGINT', () => stopWatch('SIGINT'));
    process.once('SIGTERM', () => stopWatch('SIGTERM'));
    console.log(`watching ${scenePath} (Ctrl+C to stop)`);
    await new Promise(() => {});
  }
  cleanupGL();
} else if (sheet != null) {
  const n = Number(sheet === true ? 6 : sheet), cols = Math.min(n, 3), rows = Math.ceil(n / cols);
  const tw = Math.floor(W / cols), th = Math.floor(H / cols);
  const bigW = tw * cols, bigH = th * rows, big = Buffer.alloc(bigW * bigH * 4);
  for (let i = 0; i < n; i++) {
    const p = shootRaw((seconds * i) / n);
    for (let y = 0; y < th; y++) for (let x = 0; x < tw; x++) {
      const s = (Math.floor(y * H / th) * W + Math.floor(x * W / tw)) * 4;
      const d = (((Math.floor(i / cols) * th) + y) * bigW + (i % cols) * tw + x) * 4;
      big[d] = p[s]; big[d + 1] = p[s + 1]; big[d + 2] = p[s + 2]; big[d + 3] = p[s + 3];
    }
  }
  fs.writeFileSync(`${out}-sheet.png`, encodePNG(bigW, bigH, big));
  console.log(`sheet ${out}-sheet.png (${n} poses over ${seconds} s)`);
  cleanupGL();
} else {
  const frames = Math.round(seconds * fps);
  if (!(frames >= 1)) { console.error(`--seconds (${seconds}) x --fps (${fps}) produces 0 frames`); exit(1); }
  const dir = `${out}-frames`;
  if (wantFrames) { fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true }); }
  const rawInput = ['-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${W}x${H}`, '-r', String(fps), '-i', 'pipe:0'];
  const ABORT = Symbol('abort');
  let signalExit = null, killing = false, failNow = null;
  const failWait = new Promise((r) => { failNow = r; });
  const encoders = [];
  const allEncDead = () => !wantFrames && encoders.length > 0 && encoders.every((e) => e.failed);
  const startEncoder = (label, file, ffArgs, softFail = false) => {
    const proc = spawn('ffmpeg', [...rawInput, ...ffArgs], { stdio: ['pipe', 'ignore', 'pipe'] });
    const entry = { label, file, proc, ok: false, failed: false, stdinBroken: false, err: null, done: null };
    let errText = '';
    proc.stdin.on('error', () => { entry.stdinBroken = true; });
    proc.stderr.on('data', (d) => { if (errText.length < 16384) errText += d; });
    entry.done = new Promise((resolve) => {
      proc.on('error', (e) => {
        entry.failed = true;
        if (!killing && signalExit == null) {
          if (softFail) { console.error(`${label} failed (does this ffmpeg have libwebp?): ${e.message}`); process.exitCode = 1; }
          else entry.err = e;
        }
        if (entry.err || allEncDead()) failNow();
        resolve();
      });
      proc.on('close', (code, sig) => {
        if (code === 0) { entry.ok = true; }
        else {
          entry.failed = true;
          if (!killing && signalExit == null) {
            const why = errText.trim().split('\n')[0] || (code != null ? `exited ${code}` : `killed by ${sig}`);
            if (softFail) { console.error(`${label} failed (does this ffmpeg have libwebp?): ${why}`); process.exitCode = 1; }
            else entry.err = new Error(`ffmpeg ${label} ${why}`);
          }
          if (entry.err || allEncDead()) failNow();
        }
        resolve();
      });
    });
    encoders.push(entry);
  };
  // GIF and WebP are for READMEs and posts, so they are scaled down (--width, 640 by default). WebP keeps the
  // soft clay gradients that a 256-colour GIF bands, at a fraction of the size: prefer it where it is shown.
  if (wantMp4) startEncoder(`mp4 ${out}.mp4`, `${out}.mp4`, ['-vf', 'fps=24', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-movflags', '+faststart', `${out}.mp4`]);
  if (wantWebp) {
    const scale = `scale=${small}:-2:flags=lanczos`;
    const vf = clear ? (small === W ? 'null' : `premultiply=inplace=1,${scale},unpremultiply=inplace=1`) : scale;
    startEncoder(`webp ${out}.webp`, `${out}.webp`, [...(vf !== 'null' ? ['-vf', vf] : []), ...(clear ? ['-pix_fmt', 'bgra'] : []), '-c:v', 'libwebp_anim', '-quality', '75', '-loop', '0', `${out}.webp`], true);
  }
  if (wantGif) startEncoder(`gif ${out}.gif`, `${out}.gif`, ['-vf', `scale=${small}:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=192:stats_mode=full[p];[b][p]paletteuse=dither=sierra2_4a`, '-loop', '0', `${out}.gif`]);

  let tmpDir = null;
  const children = [];
  const killProcs = () => {
    killing = true;
    for (const c of children) if (c.proc.exitCode === null && c.proc.signalCode === null) { try { c.proc.kill('SIGKILL'); } catch {} }
    for (const e of encoders) if (e.proc.exitCode === null && e.proc.signalCode === null) { try { e.proc.kill('SIGKILL'); } catch {} }
  };
  const onSignal = (sig) => {
    signalExit = sig === 'SIGINT' ? 130 : 143;
    killProcs();
    failNow();
  };
  process.once('SIGINT', onSignal);
  process.once('SIGTERM', onSignal);

  const checkAbort = () => {
    if (signalExit != null) throw ABORT;
    const fatal = encoders.find((e) => e.err) || children.find((c) => c.err);
    if (fatal) throw fatal.err;
    if (allEncDead()) throw ABORT;
  };
  const writeAll = async (buf, release) => {
    const active = encoders.filter((e) => !e.failed && !e.stdinBroken && !e.proc.stdin.destroyed);
    if (!active.length) { release(buf); return; }
    let left = active.length;
    const doneOne = () => { if (--left === 0) release(buf); };
    const waits = [];
    for (const e of active) {
      const w = writeChunk(e.proc.stdin, buf, doneOne);
      if (w) waits.push(w);
    }
    if (waits.length) await Promise.race([Promise.all(waits), failWait]);
  };
  const emitFrame = async (i, buf, release) => {
    try { checkAbort(); } catch (e) { release(buf); throw e; }
    if (wantFrames) fs.writeFileSync(path.join(dir, `f${String(i).padStart(4, '0')}.png`), encodePNG(W, H, buf));
    await writeAll(buf, release);
    checkAbort();
    if (i % 12 === 0) process.stdout.write(`frame ${i + 1}/${frames}\r`);
  };
  let workerCount = 1;
  if (stage.meta.loop && frames >= 8 && maySpawnWorkers) {
    if (reqWorkers != null) {
      workerCount = Math.min(frames, Math.max(1, Number(reqWorkers)));
    } else {
      let auto = Math.min(frames, Math.min(os.availableParallelism?.() ?? 4, 8));
      const maxRawBytes = 1024 * 1024 * 1024;
      while (auto > 1 && Math.ceil(frames * (auto - 1) / auto) * frameBytes > maxRawBytes) auto--;
      workerCount = auto;
    }
  }
  try {
    checkAbort();
    if (workerCount > 1) {
      tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'clay-workers-'));
      const sculptFile = path.join(tmpDir, 'sculpt.bin');
      fs.writeFileSync(sculptFile, v8.serialize(sculptWork.pieces));
      sculptWork.pieces = null; sculptWork.from = null;
      const scriptFile = fileURLToPath(import.meta.url);
      const chunks = [];
      for (let w = 0; w < workerCount; w++) {
        const s = Math.floor((frames * w) / workerCount), e = Math.floor((frames * (w + 1)) / workerCount);
        chunks.push({ s, e, rawFile: path.join(tmpDir, `c${w}.raw`) });
      }
      for (const c of chunks.slice(1)) {
        const proc = spawn(process.execPath, [scriptFile, ...args], {
          stdio: ['ignore', 'ignore', 'pipe'],
          env: { ...process.env, CLAY_SCULPT_THREADS: '1', CLAY_SLICE: JSON.stringify({ start: c.s, end: c.e, rawFile: c.rawFile, sculptFile }) },
        });
        const child = { ...c, proc, err: null, done: null };
        let errText = '';
        proc.stderr.on('data', (d) => { if (errText.length < 16384) errText += d; });
        child.done = new Promise((resolve) => {
          proc.on('error', (e) => { if (!killing && signalExit == null) child.err = e; failNow(); resolve(); });
          proc.on('close', (code, sig) => {
            if (code !== 0 && !killing && signalExit == null) {
              child.err = new Error(`render worker ${code != null ? `exited ${code}` : `killed by ${sig}`}: ${errText.trim()}`);
              failNow();
            }
            resolve();
          });
        });
        children.push(child);
      }
      await streamFrames(chunks[0].s, chunks[0].e, emitFrame);
      const chunkPool = [];
      const takeChunk = () => chunkPool.pop() || Buffer.allocUnsafe(frameBytes);
      const putChunk = (b) => { if (chunkPool.length < 4) chunkPool.push(b); };
      for (const c of children) {
        await Promise.race([c.done, failWait]);
        checkAbort();
        await c.done;
        checkAbort();
        const fd = fs.openSync(c.rawFile, 'r');
        try {
          for (let i = c.s; i < c.e; i++) {
            const buf = takeChunk();
            let off = 0;
            while (off < frameBytes) {
              const n = fs.readSync(fd, buf, off, frameBytes - off, null);
              if (n <= 0) throw new Error(`short read on worker chunk ${c.rawFile}`);
              off += n;
            }
            await emitFrame(i, buf, putChunk);
          }
        } finally { fs.closeSync(fd); fs.rmSync(c.rawFile, { force: true }); }
      }
    } else {
      if (sculptWork) { sculptWork.pieces = null; sculptWork.from = null; }
      await streamFrames(0, frames, emitFrame);
    }
    for (const e of encoders) if (!e.proc.stdin.destroyed) e.proc.stdin.end();
    console.log(`${frames} frames${wantFrames ? ` in ${dir}` : ''} (${((Date.now() - t0) / 1000).toFixed(2)} s)          `);
    await Promise.all(encoders.map((e) => e.done));
    for (const e of encoders) {
      if (e.ok) console.log(e.label);
      else fs.rmSync(e.file, { force: true });
    }
    if (signalExit == null) {
      const fatal = encoders.find((e) => e.err);
      if (fatal) throw fatal.err;
    }
  } catch (err) {
    const origErr = err !== ABORT ? err : null;
    killProcs();
    await Promise.all([...children.map((c) => c.done), ...encoders.map((e) => e.done)]);
    for (const e of encoders) if (!e.ok) fs.rmSync(e.file, { force: true });
    if (signalExit == null) {
      const fatal = origErr || encoders.find((e) => e.err)?.err || children.find((c) => c.err)?.err;
      if (fatal) throw fatal;
    }
  } finally {
    process.off('SIGINT', onSignal);
    process.off('SIGTERM', onSignal);
    if (tmpDir) fs.rmSync(tmpDir, { recursive: true, force: true });
    cleanupGL();
  }
  if (signalExit != null) process.exit(signalExit);
}
} finally {
  cleanupGL();
}
