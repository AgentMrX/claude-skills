// claywasm.js: zero-dependency in-memory WebAssembly SIMD128 (f32x4) compiler and Surface Nets kernels for claykit.js.
// A single static kernel module (compiled once per process, shared with workers) runs coarse grid, sparse fine grid,
// markActive, Surface Nets + 4-tap tetrahedral normals/Newton projection, batched 5-tap AO, and direct Uint32 quad
// emission. Each pure SDF AST compiles into a tiny (~200-800 B, ~0.05 ms) evalSDF4 module invoked via call_indirect.

const I32 = 0x7f, F32 = 0x7d, V128 = 0x7b, VOID = 0x40;
const f32View = new DataView(new ArrayBuffer(4));

const uleb = (n) => {
  const out = [];
  let v = n >>> 0;
  do { let b = v & 0x7f; v >>>= 7; if (v) b |= 0x80; out.push(b); } while (v);
  return out;
};
const sleb = (n) => {
  const out = [];
  let v = n | 0;
  for (;;) {
    const b = v & 0x7f;
    v >>= 7;
    if ((v === 0 && (b & 0x40) === 0) || (v === -1 && (b & 0x40) !== 0)) { out.push(b); break; }
    out.push(b | 0x80);
  }
  return out;
};
const f32c = (x) => { f32View.setFloat32(0, x, true); return [0x43, f32View.getUint8(0), f32View.getUint8(1), f32View.getUint8(2), f32View.getUint8(3)]; };
const i32c = (x) => [0x41, ...sleb(x | 0)];
const simd = (op) => [0xfd, ...uleb(op)];
const sec = (id, body) => [id, ...uleb(body.length), ...body];
const str = (s) => [s.length, ...Array.from(s, (c) => c.charCodeAt(0))];
const f32x4c = (x) => [...f32c(x), ...simd(0x13)];
const i32x4c = (x) => [...i32c(x), ...simd(0x11)];
const v128c4 = (a, b, c, d) => {
  const out = [0xfd, 0x0c];
  for (const v of [a, b, c, d]) {
    f32View.setFloat32(0, v, true);
    out.push(f32View.getUint8(0), f32View.getUint8(1), f32View.getUint8(2), f32View.getUint8(3));
  }
  return out;
};

const WASM_SIMD = (() => {
  try {
    if (typeof WebAssembly !== 'object' || typeof WebAssembly.validate !== 'function') return false;
    const probe = new Uint8Array([
      0x00, 0x61, 0x73, 0x6d, 0x01, 0x00, 0x00, 0x00,
      ...sec(1, [1, 0x60, 1, V128, 1, V128]),
      ...sec(3, [1, 0]),
      ...sec(10, [1, 6, 0, 0x20, 0, 0xfd, 0x68, 0x0b]),
    ]);
    return WebAssembly.validate(probe);
  } catch { return false; }
})();

const WASM_MAX_PAGES = 8192; // 512 MiB upper bound for shared WebAssembly.Memory
let wasmCompileBlocked = false;
let wasmSharedMem = null;
function hasSharedWasmMem() {
  if (wasmSharedMem !== null) return wasmSharedMem;
  if (!WASM_SIMD || typeof SharedArrayBuffer !== 'function') return (wasmSharedMem = false);
  try { return (wasmSharedMem = new WebAssembly.Memory({ initial: 1, maximum: 2, shared: true }).buffer instanceof SharedArrayBuffer); }
  catch { return (wasmSharedMem = false); }
}

class FnBuilder {
  constructor(params, results) {
    this.params = params;
    this.results = results;
    this.locals = [];
    this.code = [];
  }
  local(type) { const idx = this.params.length + this.locals.length; this.locals.push(type); return idx; }
  emit(...bytes) { for (let i = 0; i < bytes.length; i++) this.code.push(bytes[i]); }
  get(l) { this.code.push(0x20, ...uleb(l)); }
  set(l) { this.code.push(0x21, ...uleb(l)); }
  tee(l) { this.code.push(0x22, ...uleb(l)); }
  i32(v) { this.emit(...i32c(v)); }
  f32(v) { this.emit(...f32c(v)); }
  f32x4(v) { this.emit(...f32x4c(v)); }
  i32x4(v) { this.emit(...i32x4c(v)); }
  v128(a, b, c, d) { this.emit(...v128c4(a, b, c, d)); }
  op(b) { this.code.push(b); }
  simd(op) { this.emit(...simd(op)); }
  call(idx) { this.code.push(0x10, ...uleb(idx)); }
  callIndirect(typeIdx) { this.code.push(0x11, ...uleb(typeIdx), 0x00); }
  loadF32(off = 0) { this.code.push(0x2a, 0x02, ...uleb(off)); }
  storeF32(off = 0) { this.code.push(0x38, 0x02, ...uleb(off)); }
  loadI32(off = 0) { this.code.push(0x28, 0x02, ...uleb(off)); }
  storeI32(off = 0) { this.code.push(0x36, 0x02, ...uleb(off)); }
  loadU8(off = 0) { this.code.push(0x2d, 0x00, ...uleb(off)); }
  storeV128(off = 0) { this.emit(0xfd, 0x0b, 0x02, ...uleb(off)); }
  loadSplatF32(off = 0) { this.emit(0xfd, 0x09, 0x02, ...uleb(off)); }
  extractF32(lane) { this.emit(0xfd, 0x1f, lane); }
  replaceF32(lane) { this.emit(0xfd, 0x20, lane); }
  finish() {
    const groups = [];
    for (const t of this.locals) {
      if (groups.length && groups[groups.length - 1][1] === t) groups[groups.length - 1][0]++;
      else groups.push([1, t]);
    }
    const decls = [...uleb(groups.length)];
    for (const [cnt, t] of groups) decls.push(...uleb(cnt), t);
    const body = [...decls, ...this.code, 0x0b];
    return [...uleb(body.length), ...body];
  }
}

// 4-wide value noise matching claykit.js vnoise(x, y, z, seed).
function buildVnoiseFn() {
  const b = new FnBuilder([V128, V128, V128, I32], [V128]);
  const xi = b.local(V128), yi = b.local(V128), zi = b.local(V128);
  const u = b.local(V128), v = b.local(V128), w = b.local(V128);
  const h000 = b.local(V128), h010 = b.local(V128), h001 = b.local(V128), h011 = b.local(V128);
  const tmp = b.local(V128), c0 = b.local(V128), a0 = b.local(V128), b0 = b.local(V128), p0 = b.local(V128), a1 = b.local(V128);

  const smooth = (pIdx, iIdx, sIdx) => {
    b.get(pIdx); b.simd(0x68); b.tee(tmp);
    b.simd(0xf8); b.set(iIdx);
    b.get(pIdx); b.get(tmp); b.simd(0xe5); b.tee(tmp);
    b.get(tmp); b.simd(0xe6);
    b.f32x4(3); b.f32x4(2); b.get(tmp); b.simd(0xe6); b.simd(0xe5);
    b.simd(0xe6); b.set(sIdx);
  };
  smooth(0, xi, u); smooth(1, yi, v); smooth(2, zi, w);

  b.get(xi); b.i32x4(374761393); b.simd(0xb5);
  b.get(yi); b.i32x4(668265263); b.simd(0xb5); b.simd(0xae);
  b.get(zi); b.i32x4(2147483647); b.simd(0xb5); b.simd(0xae);
  b.get(3); b.simd(0x11); b.simd(0xae);
  b.set(h000);

  const hashToF32 = () => {
    b.tee(tmp); b.get(tmp); b.i32(13); b.simd(0xad); b.simd(0x51);
    b.i32x4(1274126177); b.simd(0xb5);
    b.tee(tmp); b.get(tmp); b.i32(16); b.simd(0xad); b.simd(0x51);
    b.simd(0xfb); b.f32x4(1 / 4294967295); b.simd(0xe6);
  };
  const lerpPair = (hBase, dst) => {
    b.get(hBase); hashToF32(); b.tee(c0);
    b.get(hBase); b.i32x4(374761393); b.simd(0xae); hashToF32();
    b.get(c0); b.simd(0xe5); b.get(u); b.simd(0xe6); b.simd(0xe4);
    b.set(dst);
  };

  lerpPair(h000, a0);
  b.get(h000); b.i32x4(668265263); b.simd(0xae); b.set(h010);
  lerpPair(h010, b0);
  b.get(a0); b.get(b0); b.get(a0); b.simd(0xe5); b.get(v); b.simd(0xe6); b.simd(0xe4); b.set(p0);

  b.get(h000); b.i32x4(2147483647); b.simd(0xae); b.set(h001);
  lerpPair(h001, a1);
  b.get(h001); b.i32x4(668265263); b.simd(0xae); b.set(h011);
  lerpPair(h011, b0);
  b.get(p0);
  b.get(a1); b.get(b0); b.get(a1); b.simd(0xe5); b.get(v); b.simd(0xe6); b.simd(0xe4);
  b.get(p0); b.simd(0xe5); b.get(w); b.simd(0xe6); b.simd(0xe4);
  b.f32x4(2); b.simd(0xe6); b.f32x4(1); b.simd(0xe5);
  return b;
}

// 4-wide atan2(y, x) minimax polynomial (< 1e-6 rad max error across all quadrants).
function buildAtan2Fn() {
  const b = new FnBuilder([V128, V128], [V128]);
  const ax = b.local(V128), ay = b.local(V128), mn = b.local(V128), mx = b.local(V128);
  const t = b.local(V128), t2 = b.local(V128), r = b.local(V128), swap = b.local(V128);
  b.get(1); b.simd(0xe0); b.set(ax);
  b.get(0); b.simd(0xe0); b.set(ay);
  b.get(ax); b.get(ay); b.simd(0xe8); b.set(mn);
  b.get(ax); b.get(ay); b.simd(0xe9); b.set(mx);
  b.get(mn); b.get(mx); b.f32x4(1e-30); b.simd(0xe9); b.simd(0xe7); b.set(t);
  b.get(t); b.get(t); b.simd(0xe6); b.set(t2);
  b.f32x4(-0.01172120); b.get(t2); b.simd(0xe6); b.f32x4(0.05265332); b.simd(0xe4);
  b.get(t2); b.simd(0xe6); b.f32x4(-0.11643287); b.simd(0xe4);
  b.get(t2); b.simd(0xe6); b.f32x4(0.19354346); b.simd(0xe4);
  b.get(t2); b.simd(0xe6); b.f32x4(-0.33262347); b.simd(0xe4);
  b.get(t2); b.simd(0xe6); b.f32x4(0.99997726); b.simd(0xe4);
  b.get(t); b.simd(0xe6); b.set(r);
  b.get(ay); b.get(ax); b.simd(0x44); b.set(swap);
  b.f32x4(1.5707963267948966); b.get(r); b.simd(0xe5); b.get(r); b.get(swap); b.simd(0x52); b.set(r);
  b.f32x4(3.141592653589793); b.get(r); b.simd(0xe5); b.get(r); b.get(1); b.f32x4(0); b.simd(0x43); b.simd(0x52); b.set(r);
  b.get(r); b.simd(0xe1); b.get(r); b.get(0); b.f32x4(0); b.simd(0x43); b.simd(0x52); b.set(r);
  b.f32x4(0); b.get(r); b.get(mx); b.f32x4(0); b.simd(0x41); b.simd(0x52);
  return b;
}

// 4-wide cos(2*pi*u) degree-8 Taylor polynomial on [0, pi/2] (< 2.5e-5 max error).
function buildCos2piFn() {
  const b = new FnBuilder([V128], [V128]);
  const t = b.local(V128), s = b.local(V128), w = b.local(V128), neg = b.local(V128);
  b.get(0); b.get(0); b.f32x4(0.5); b.simd(0xe4); b.simd(0x68); b.simd(0xe5); b.simd(0xe0); b.set(t);
  b.get(t); b.f32x4(0.25); b.simd(0x44); b.set(neg);
  b.f32x4(0.5); b.get(t); b.simd(0xe5); b.get(t); b.get(neg); b.simd(0x52); b.set(s);
  b.get(s); b.f32x4(6.283185307179586); b.simd(0xe6); b.tee(s); b.get(s); b.simd(0xe6); b.set(w);
  b.f32x4(1 / 720); b.get(w); b.f32x4(1 / 40320); b.simd(0xe6); b.simd(0xe5);
  b.get(w); b.simd(0xe6); b.set(s);
  b.f32x4(1 / 24); b.get(s); b.simd(0xe5); b.get(w); b.simd(0xe6); b.set(s);
  b.f32x4(0.5); b.get(s); b.simd(0xe5); b.get(w); b.simd(0xe6); b.set(s);
  b.f32x4(1); b.get(s); b.simd(0xe5); b.set(s);
  b.get(s); b.simd(0xe1); b.get(s); b.get(neg); b.simd(0x52);
  return b;
}

// 4-wide coil evaluator reading flat f32 run/seg table at dataPtr + offset.
// Run layout (24 bytes): [cx, cy, cz, bound, segCount(i32), segBytePtr(i32)]
// Seg layout (52 bytes): [cx, cy, cz, bound, ax, ay, az, bax, bay, baz, invBb2, ra, dr]
function buildEvalCoilFn() {
  const b = new FnBuilder([V128, V128, V128, I32, I32], [V128]);
  const d = b.local(V128), dx = b.local(V128), dy = b.local(V128), dz = b.local(V128);
  const h = b.local(V128), e = b.local(V128);
  const rp = b.local(I32), sp = b.local(I32), sEnd = b.local(I32);

  b.f32x4(1e30); b.set(d);
  b.get(3); b.set(rp);
  b.op(0x02); b.op(VOID);
  b.op(0x03); b.op(VOID);
    b.get(rp); b.get(4); b.op(0x4e); b.op(0x0d); b.emit(...uleb(1));
    // Squared-distance bound check: distSq < (d + bound)^2 (or d + bound < 0 -> skip)
    b.get(d); b.get(rp); b.loadSplatF32(12); b.simd(0xe4); b.set(e); // lim = d + bound
    b.get(0); b.get(rp); b.loadSplatF32(0); b.simd(0xe5); b.tee(dx); b.get(dx); b.simd(0xe6);
    b.get(1); b.get(rp); b.loadSplatF32(4); b.simd(0xe5); b.tee(dy); b.get(dy); b.simd(0xe6); b.simd(0xe4);
    b.get(2); b.get(rp); b.loadSplatF32(8); b.simd(0xe5); b.tee(dz); b.get(dz); b.simd(0xe6); b.simd(0xe4);
    b.get(e); b.get(e); b.simd(0xe6); b.simd(0x43); // distSq < lim*lim
    b.get(e); b.f32x4(0); b.simd(0x44); b.simd(0x4e); // && lim > 0
    b.simd(0x53);
    b.op(0x04); b.op(VOID);
      b.get(rp); b.loadI32(20); b.set(sp);
      b.get(sp); b.get(rp); b.loadI32(16); b.i32(52); b.op(0x6c); b.op(0x6a); b.set(sEnd);
      b.op(0x02); b.op(VOID);
      b.op(0x03); b.op(VOID);
        b.get(sp); b.get(sEnd); b.op(0x4e); b.op(0x0d); b.emit(...uleb(1));
        b.get(d); b.get(sp); b.loadSplatF32(12); b.simd(0xe4); b.set(e);
        b.get(0); b.get(sp); b.loadSplatF32(0); b.simd(0xe5); b.tee(dx); b.get(dx); b.simd(0xe6);
        b.get(1); b.get(sp); b.loadSplatF32(4); b.simd(0xe5); b.tee(dy); b.get(dy); b.simd(0xe6); b.simd(0xe4);
        b.get(2); b.get(sp); b.loadSplatF32(8); b.simd(0xe5); b.tee(dz); b.get(dz); b.simd(0xe6); b.simd(0xe4);
        b.get(e); b.get(e); b.simd(0xe6); b.simd(0x43);
        b.get(e); b.f32x4(0); b.simd(0x44); b.simd(0x4e);
        b.simd(0x53);
        b.op(0x04); b.op(VOID);
          b.get(0); b.get(sp); b.loadSplatF32(16); b.simd(0xe5); b.set(dx);
          b.get(1); b.get(sp); b.loadSplatF32(20); b.simd(0xe5); b.set(dy);
          b.get(2); b.get(sp); b.loadSplatF32(24); b.simd(0xe5); b.set(dz);
          b.get(dx); b.get(sp); b.loadSplatF32(28); b.simd(0xe6);
          b.get(dy); b.get(sp); b.loadSplatF32(32); b.simd(0xe6); b.simd(0xe4);
          b.get(dz); b.get(sp); b.loadSplatF32(36); b.simd(0xe6); b.simd(0xe4);
          b.get(sp); b.loadSplatF32(40); b.simd(0xe6);
          b.f32x4(0); b.simd(0xe9); b.f32x4(1); b.simd(0xe8); b.set(h);
          b.get(dx); b.get(sp); b.loadSplatF32(28); b.get(h); b.simd(0xe6); b.simd(0xe5); b.tee(dx); b.get(dx); b.simd(0xe6);
          b.get(dy); b.get(sp); b.loadSplatF32(32); b.get(h); b.simd(0xe6); b.simd(0xe5); b.tee(dy); b.get(dy); b.simd(0xe6); b.simd(0xe4);
          b.get(dz); b.get(sp); b.loadSplatF32(36); b.get(h); b.simd(0xe6); b.simd(0xe5); b.tee(dz); b.get(dz); b.simd(0xe6); b.simd(0xe4);
          b.simd(0xe3);
          b.get(sp); b.loadSplatF32(44); b.get(sp); b.loadSplatF32(48); b.get(h); b.simd(0xe6); b.simd(0xe4);
          b.simd(0xe5); b.set(e);
          b.get(d); b.get(e); b.simd(0xe8); b.set(d);
        b.op(0x0b);
        b.get(sp); b.i32(52); b.op(0x6a); b.set(sp);
        b.op(0x0c); b.emit(...uleb(0));
      b.op(0x0b); b.op(0x0b);
    b.op(0x0b);
    b.get(rp); b.i32(24); b.op(0x6a); b.set(rp);
    b.op(0x0c); b.emit(...uleb(0));
  b.op(0x0b); b.op(0x0b);
  b.get(d);
  return b;
}

// Static Kernel 1: coarseSlab(x0, y0, z, step, cx, cy, outPtr, dataPtr) — invokes tbl[0](vx, vy, vz, dataPtr).
function buildCoarseSlabFn(evalTypeIdx) {
  const b = new FnBuilder([F32, F32, F32, F32, I32, I32, I32, I32], []);
  const j = b.local(I32), i = b.local(I32), ptr = b.local(I32);
  const vz = b.local(V128), vy = b.local(V128), vx = b.local(V128), vStep4 = b.local(V128), vx0 = b.local(V128), res = b.local(V128);
  b.get(2); b.simd(0x13); b.set(vz);
  b.get(3); b.f32(4); b.op(0x94); b.simd(0x13); b.set(vStep4);
  b.get(0); b.simd(0x13); b.v128(0, 1, 2, 3); b.get(3); b.simd(0x13); b.simd(0xe6); b.simd(0xe4); b.set(vx0);
  b.get(6); b.set(ptr);
  b.i32(0); b.set(j);
  b.op(0x02); b.op(VOID);
  b.op(0x03); b.op(VOID);
    b.get(j); b.get(5); b.op(0x4e); b.op(0x0d); b.emit(...uleb(1));
    b.get(1); b.get(j); b.op(0xb2); b.get(3); b.op(0x94); b.op(0x92); b.simd(0x13); b.set(vy);
    b.get(vx0); b.set(vx);
    b.i32(0); b.set(i);
    b.op(0x02); b.op(VOID);
    b.op(0x03); b.op(VOID);
      b.get(i); b.i32(4); b.op(0x6a); b.get(4); b.op(0x4a); b.op(0x0d); b.emit(...uleb(1));
      b.get(ptr);
      b.get(vx); b.get(vy); b.get(vz); b.get(7); b.i32(0); b.callIndirect(evalTypeIdx);
      b.storeV128(0);
      b.get(vx); b.get(vStep4); b.simd(0xe4); b.set(vx);
      b.get(ptr); b.i32(16); b.op(0x6a); b.set(ptr);
      b.get(i); b.i32(4); b.op(0x6a); b.set(i);
      b.op(0x0c); b.emit(...uleb(0));
    b.op(0x0b); b.op(0x0b);
    b.get(i); b.get(4); b.op(0x48);
    b.op(0x04); b.op(VOID);
      b.get(vx); b.get(vy); b.get(vz); b.get(7); b.i32(0); b.callIndirect(evalTypeIdx); b.set(res);
      for (let lane = 0; lane < 3; lane++) {
        b.get(i); b.i32(lane); b.op(0x6a); b.get(4); b.op(0x48);
        b.op(0x04); b.op(VOID);
          b.get(ptr); b.get(res); b.extractF32(lane); b.storeF32(lane * 4);
        b.op(0x0b);
      }
      b.get(ptr); b.get(4); b.get(i); b.op(0x6b); b.i32(2); b.op(0x74); b.op(0x6a); b.set(ptr);
    b.op(0x0b);
    b.get(j); b.i32(1); b.op(0x6a); b.set(j);
    b.op(0x0c); b.emit(...uleb(0));
  b.op(0x0b); b.op(0x0b);
  return b;
}

// Static Kernel 2: fineSlab(x0, y0, z, cell, nx, ny, far, coarseSlicePtr, fieldSlicePtr, njPtr, dataPtr)
function buildFineSlabFn(evalTypeIdx) {
  const b = new FnBuilder([F32, F32, F32, F32, I32, I32, F32, I32, I32, I32, I32], []);
  const j = b.local(I32), i = b.local(I32), bi = b.local(I32), cRowPtr = b.local(I32), fPtr = b.local(I32);
  const c0 = b.local(F32), c1 = b.local(F32);
  const vz = b.local(V128), vy = b.local(V128), vx = b.local(V128), vStep4 = b.local(V128), vx0 = b.local(V128), res = b.local(V128);

  b.get(2); b.simd(0x13); b.set(vz);
  b.get(3); b.f32(4); b.op(0x94); b.simd(0x13); b.set(vStep4);
  b.get(0); b.simd(0x13); b.v128(0, 1, 2, 3); b.get(3); b.simd(0x13); b.simd(0xe6); b.simd(0xe4); b.set(vx0);
  b.get(8); b.set(fPtr);
  b.i32(0); b.set(j);
  b.op(0x02); b.op(VOID);
  b.op(0x03); b.op(VOID);
    b.get(j); b.get(5); b.op(0x4e); b.op(0x0d); b.emit(...uleb(1));
    b.get(7); b.get(9); b.get(j); b.i32(2); b.op(0x74); b.op(0x6a); b.loadI32(0); b.i32(2); b.op(0x74); b.op(0x6a); b.set(cRowPtr);
    b.get(1); b.get(j); b.op(0xb2); b.get(3); b.op(0x94); b.op(0x92); b.simd(0x13); b.set(vy);
    b.get(vx0); b.set(vx);
    b.i32(0); b.set(i);
    b.i32(0); b.set(bi);
    b.op(0x02); b.op(VOID);
    b.op(0x03); b.op(VOID);
      b.get(i); b.i32(4); b.op(0x6a); b.get(4); b.op(0x4a); b.op(0x0d); b.emit(...uleb(1));
      b.get(cRowPtr); b.get(bi); b.i32(2); b.op(0x74); b.op(0x6a); b.loadF32(0); b.set(c0);
      b.get(cRowPtr); b.get(bi); b.i32(2); b.op(0x74); b.op(0x6a); b.loadF32(4); b.set(c1);
      b.get(c0); b.op(0x8b); b.get(6); b.op(0x5e);
      b.get(c1); b.op(0x8b); b.get(6); b.op(0x5e);
      b.op(0x71);
      b.op(0x04); b.op(VOID);
        b.get(fPtr); b.get(c0); b.storeF32(0);
        b.get(fPtr); b.get(c0); b.storeF32(4);
        b.get(fPtr); b.get(c1); b.storeF32(8);
        b.get(fPtr); b.get(c1); b.storeF32(12);
      b.op(0x05);
        b.get(fPtr); b.get(vx); b.get(vy); b.get(vz); b.get(10); b.i32(0); b.callIndirect(evalTypeIdx); b.storeV128(0);
      b.op(0x0b);
      b.get(vx); b.get(vStep4); b.simd(0xe4); b.set(vx);
      b.get(fPtr); b.i32(16); b.op(0x6a); b.set(fPtr);
      b.get(i); b.i32(4); b.op(0x6a); b.set(i);
      b.get(bi); b.i32(1); b.op(0x6a); b.set(bi);
      b.op(0x0c); b.emit(...uleb(0));
    b.op(0x0b); b.op(0x0b);
    b.get(i); b.get(4); b.op(0x48);
    b.op(0x04); b.op(VOID);
      b.get(cRowPtr); b.get(bi); b.i32(2); b.op(0x74); b.op(0x6a); b.loadF32(0); b.set(c0);
      b.get(i); b.i32(2); b.op(0x6a); b.get(4); b.op(0x48);
      b.op(0x04); b.op(F32);
        b.get(cRowPtr); b.get(bi); b.i32(2); b.op(0x74); b.op(0x6a); b.loadF32(4);
      b.op(0x05);
        b.get(c0);
      b.op(0x0b); b.set(c1);
      b.get(c0); b.op(0x8b); b.get(6); b.op(0x5e);
      b.get(c1); b.op(0x8b); b.get(6); b.op(0x5e);
      b.op(0x71);
      b.op(0x04); b.op(VOID);
        b.get(fPtr); b.get(c0); b.storeF32(0);
        b.get(i); b.i32(1); b.op(0x6a); b.get(4); b.op(0x48); b.op(0x04); b.op(VOID); b.get(fPtr); b.get(c0); b.storeF32(4); b.op(0x0b);
        b.get(i); b.i32(2); b.op(0x6a); b.get(4); b.op(0x48); b.op(0x04); b.op(VOID); b.get(fPtr); b.get(c1); b.storeF32(8); b.op(0x0b);
      b.op(0x05);
        b.get(vx); b.get(vy); b.get(vz); b.get(10); b.i32(0); b.callIndirect(evalTypeIdx); b.set(res);
        for (let lane = 0; lane < 3; lane++) {
          b.get(i); b.i32(lane); b.op(0x6a); b.get(4); b.op(0x48);
          b.op(0x04); b.op(VOID);
            b.get(fPtr); b.get(res); b.extractF32(lane); b.storeF32(lane * 4);
          b.op(0x0b);
        }
      b.op(0x0b);
      b.get(fPtr); b.get(4); b.get(i); b.op(0x6b); b.i32(2); b.op(0x74); b.op(0x6a); b.set(fPtr);
    b.op(0x0b);
    b.get(j); b.i32(1); b.op(0x6a); b.set(j);
    b.op(0x0c); b.emit(...uleb(0));
  b.op(0x0b); b.op(0x0b);
  return b;
}

// Static Kernel 3: vertsSlab(..., dataPtr) -> newWLen (or -1 on overflow)
function buildVertsSlabFn(evalTypeIdx) {
  const b = new FnBuilder([F32, F32, F32, F32, I32, I32, I32, I32, I32, I32, I32, I32, I32, I32, I32, I32, I32, I32], [I32]);
  const j = b.local(I32), bi = b.local(I32), i = b.local(I32), iEnd = b.local(I32);
  const bk = b.local(I32), bj = b.local(I32), nx1 = b.local(I32), ny1 = b.local(I32), mxy = b.local(I32);
  const baseRow = b.local(I32), cellRow = b.local(I32), p0 = b.local(I32), p1 = b.local(I32), nxyB = b.local(I32), nxB = b.local(I32);
  const mask = b.local(I32), cnt = b.local(I32), o3 = b.local(I32);
  const v = Array.from({ length: 8 }, () => b.local(F32));
  const sx = b.local(F32), sy = b.local(F32), sz = b.local(F32), t = b.local(F32), invN = b.local(F32);
  const px = b.local(F32), py = b.local(F32), pz = b.local(F32);
  const d0 = b.local(F32), d1 = b.local(F32), d2 = b.local(F32), d3 = b.local(F32);
  const gx = b.local(F32), gy = b.local(F32), gz = b.local(F32), gl = b.local(F32), dc = b.local(F32);
  const vTetX = b.local(V128), vTetY = b.local(V128), vTetZ = b.local(V128), vRes = b.local(V128);

  b.get(3); b.f32(0.25); b.op(0x94); b.simd(0x13); b.set(vRes);
  b.v128(1, -1, -1, 1); b.get(vRes); b.simd(0xe6); b.set(vTetX);
  b.v128(-1, -1, 1, 1); b.get(vRes); b.simd(0xe6); b.set(vTetY);
  b.v128(-1, 1, -1, 1); b.get(vRes); b.simd(0xe6); b.set(vTetZ);

  b.get(6); b.i32(2); b.op(0x75); b.set(bk);
  b.get(4); b.i32(1); b.op(0x6b); b.set(nx1);
  b.get(5); b.i32(1); b.op(0x6b); b.set(ny1);
  b.get(nx1); b.get(ny1); b.op(0x6c); b.set(mxy);
  b.get(4); b.i32(2); b.op(0x74); b.set(nxB);
  b.get(nxB); b.get(5); b.op(0x6c); b.set(nxyB);

  const CX = [0, 1, 0, 1, 0, 1, 0, 1], CY = [0, 0, 1, 1, 0, 0, 1, 1], CZ = [0, 0, 0, 0, 1, 1, 1, 1];
  const EA = [0, 2, 4, 6, 0, 1, 4, 5, 0, 1, 2, 3], EB = [1, 3, 5, 7, 2, 3, 6, 7, 4, 5, 6, 7];

  b.i32(0); b.set(j);
  b.op(0x02); b.op(VOID);
  b.op(0x03); b.op(VOID);
    b.get(j); b.get(ny1); b.op(0x4e); b.op(0x0d); b.emit(...uleb(1));
    b.get(j); b.i32(2); b.op(0x75); b.set(bj);
    b.get(10); b.get(bj); b.get(8); b.get(bk); b.op(0x6c); b.op(0x6a); b.op(0x6a); b.loadU8(0);
    b.op(0x04); b.op(VOID);
      b.get(9); b.get(j); b.get(5); b.get(6); b.op(0x6c); b.op(0x6a); b.get(nxB); b.op(0x6c); b.op(0x6a); b.set(baseRow);
      b.get(nx1); b.get(j); b.op(0x6c); b.get(mxy); b.get(6); b.op(0x6c); b.op(0x6a); b.set(cellRow);
      b.i32(0); b.set(bi);
      b.op(0x02); b.op(VOID);
      b.op(0x03); b.op(VOID);
        b.get(bi); b.get(7); b.op(0x4e); b.op(0x0d); b.emit(...uleb(1));
        b.get(11); b.get(bi); b.get(7); b.get(bj); b.get(8); b.get(bk); b.op(0x6c); b.op(0x6a); b.op(0x6c); b.op(0x6a); b.op(0x6a); b.loadU8(0);
        b.op(0x04); b.op(VOID);
          b.get(bi); b.i32(2); b.op(0x74); b.set(i);
          b.get(bi); b.i32(1); b.op(0x6a); b.i32(2); b.op(0x74); b.tee(iEnd);
          b.get(nx1); b.op(0x4a); b.op(0x04); b.op(VOID); b.get(nx1); b.set(iEnd); b.op(0x0b);
          b.op(0x02); b.op(VOID);
          b.op(0x03); b.op(VOID);
            b.get(i); b.get(iEnd); b.op(0x4e); b.op(0x0d); b.emit(...uleb(1));
            b.get(baseRow); b.get(i); b.i32(2); b.op(0x74); b.op(0x6a); b.tee(p0);
            b.get(nxyB); b.op(0x6a); b.set(p1);
            b.get(p0); b.loadF32(0); b.set(v[0]);
            b.get(p0); b.loadF32(4); b.set(v[1]);
            b.get(p0); b.get(nxB); b.op(0x6a); b.tee(p0); b.loadF32(0); b.set(v[2]);
            b.get(p0); b.loadF32(4); b.set(v[3]);
            b.get(p1); b.loadF32(0); b.set(v[4]);
            b.get(p1); b.loadF32(4); b.set(v[5]);
            b.get(p1); b.get(nxB); b.op(0x6a); b.tee(p1); b.loadF32(0); b.set(v[6]);
            b.get(p1); b.loadF32(4); b.set(v[7]);
            b.get(v[0]); b.f32(0); b.op(0x5d);
            for (let c = 1; c < 8; c++) { b.get(v[c]); b.f32(0); b.op(0x5d); b.i32(c); b.op(0x74); b.op(0x72); }
            b.tee(mask);
            b.i32(0); b.op(0x47); b.get(mask); b.i32(255); b.op(0x47); b.op(0x71);
            b.op(0x04); b.op(VOID);
              b.f32(0); b.set(sx); b.f32(0); b.set(sy); b.f32(0); b.set(sz); b.i32(0); b.set(cnt);
              for (let q = 0; q < 12; q++) {
                const a = EA[q], c = EB[q];
                b.get(mask); b.i32(1 << a); b.op(0x71); b.i32(0); b.op(0x47);
                b.get(mask); b.i32(1 << c); b.op(0x71); b.i32(0); b.op(0x47);
                b.op(0x47);
                b.op(0x04); b.op(VOID);
                  b.get(v[a]); b.get(v[a]); b.get(v[c]); b.op(0x93); b.op(0x95); b.set(t);
                  if (CX[a] === CX[c]) { if (CX[a]) { b.get(sx); b.f32(1); b.op(0x92); b.set(sx); } } else { b.get(sx); b.get(t); b.op(0x92); b.set(sx); }
                  if (CY[a] === CY[c]) { if (CY[a]) { b.get(sy); b.f32(1); b.op(0x92); b.set(sy); } } else { b.get(sy); b.get(t); b.op(0x92); b.set(sy); }
                  if (CZ[a] === CZ[c]) { if (CZ[a]) { b.get(sz); b.f32(1); b.op(0x92); b.set(sz); } } else { b.get(sz); b.get(t); b.op(0x92); b.set(sz); }
                  b.get(cnt); b.i32(1); b.op(0x6a); b.set(cnt);
                b.op(0x0b);
              }
              b.f32(1); b.get(cnt); b.op(0xb2); b.op(0x95); b.set(invN);
              b.get(0); b.get(i); b.op(0xb2); b.get(sx); b.get(invN); b.op(0x94); b.op(0x92); b.get(3); b.op(0x94); b.op(0x92); b.set(px);
              b.get(1); b.get(j); b.op(0xb2); b.get(sy); b.get(invN); b.op(0x94); b.op(0x92); b.get(3); b.op(0x94); b.op(0x92); b.set(py);
              b.get(2); b.get(6); b.op(0xb2); b.get(sz); b.get(invN); b.op(0x94); b.op(0x92); b.get(3); b.op(0x94); b.op(0x92); b.set(pz);
              b.get(px); b.simd(0x13); b.get(vTetX); b.simd(0xe4);
              b.get(py); b.simd(0x13); b.get(vTetY); b.simd(0xe4);
              b.get(pz); b.simd(0x13); b.get(vTetZ); b.simd(0xe4);
              b.get(17); b.i32(0); b.callIndirect(evalTypeIdx); b.set(vRes);
              b.get(vRes); b.extractF32(0); b.set(d0);
              b.get(vRes); b.extractF32(1); b.set(d1);
              b.get(vRes); b.extractF32(2); b.set(d2);
              b.get(vRes); b.extractF32(3); b.set(d3);
              b.get(d0); b.get(d1); b.op(0x93); b.get(d2); b.op(0x93); b.get(d3); b.op(0x92); b.set(gx);
              b.get(d2); b.get(d3); b.op(0x92); b.get(d0); b.op(0x93); b.get(d1); b.op(0x93); b.set(gy);
              b.get(d1); b.get(d3); b.op(0x92); b.get(d0); b.op(0x93); b.get(d2); b.op(0x93); b.set(gz);
              b.get(gx); b.get(gx); b.op(0x94); b.get(gy); b.get(gy); b.op(0x94); b.op(0x92); b.get(gz); b.get(gz); b.op(0x94); b.op(0x92); b.op(0x91); b.set(gl);
              b.get(gl); b.f32(0); b.op(0x5e);
              b.op(0x04); b.op(VOID);
                b.get(gx); b.get(gl); b.op(0x95); b.set(gx);
                b.get(gy); b.get(gl); b.op(0x95); b.set(gy);
                b.get(gz); b.get(gl); b.op(0x95); b.set(gz);
              b.op(0x0b);
              b.get(d0); b.get(d1); b.op(0x92); b.get(d2); b.op(0x92); b.get(d3); b.op(0x92); b.f32(0.25); b.op(0x94); b.set(dc);
              b.get(dc); b.op(0x8b); b.get(3); b.op(0x5d);
              b.op(0x04); b.op(VOID);
                b.get(px); b.get(gx); b.get(dc); b.op(0x94); b.op(0x93); b.set(px);
                b.get(py); b.get(gy); b.get(dc); b.op(0x94); b.op(0x93); b.set(py);
                b.get(pz); b.get(gz); b.get(dc); b.op(0x94); b.op(0x93); b.set(pz);
              b.op(0x0b);
              b.get(15); b.get(16); b.op(0x4e);
              b.op(0x04); b.op(VOID); b.i32(-1); b.op(0x0f); b.op(0x0b);
              b.get(15); b.i32(12); b.op(0x6c); b.set(o3);
              b.get(12); b.get(o3); b.op(0x6a); b.get(px); b.storeF32(0);
              b.get(12); b.get(o3); b.op(0x6a); b.get(py); b.storeF32(4);
              b.get(12); b.get(o3); b.op(0x6a); b.get(pz); b.storeF32(8);
              b.get(13); b.get(o3); b.op(0x6a); b.get(gx); b.storeF32(0);
              b.get(13); b.get(o3); b.op(0x6a); b.get(gy); b.storeF32(4);
              b.get(13); b.get(o3); b.op(0x6a); b.get(gz); b.storeF32(8);
              b.get(14); b.get(15); b.i32(2); b.op(0x74); b.op(0x6a); b.get(i); b.get(cellRow); b.op(0x6a); b.storeI32(0);
              b.get(15); b.i32(1); b.op(0x6a); b.set(15);
            b.op(0x0b);
            b.get(i); b.i32(1); b.op(0x6a); b.set(i);
            b.op(0x0c); b.emit(...uleb(0));
          b.op(0x0b); b.op(0x0b);
        b.op(0x0b);
        b.get(bi); b.i32(1); b.op(0x6a); b.set(bi);
        b.op(0x0c); b.emit(...uleb(0));
      b.op(0x0b); b.op(0x0b);
    b.op(0x0b);
    b.get(j); b.i32(1); b.op(0x6a); b.set(j);
    b.op(0x0c); b.emit(...uleb(0));
  b.op(0x0b); b.op(0x0b);
  b.get(15);
  return b;
}

// Static Kernel 4: occRange(posPtr, nrmPtr, outPtr, startV, endV, ao, aoReach, hasFloor, floorY, dataPtr)
function buildOccRangeFn(evalTypeIdx) {
  const b = new FnBuilder([I32, I32, I32, I32, I32, F32, F32, I32, F32, I32], []);
  const vi = b.local(I32), pBase = b.local(I32), nBase = b.local(I32), oBase = b.local(I32), k = b.local(I32);
  const px = b.local(V128), py = b.local(V128), pz = b.local(V128);
  const nx = b.local(V128), ny = b.local(V128), nz = b.local(V128);
  const qy = b.local(V128), occ = b.local(V128), fd = b.local(V128), a = b.local(V128), g = b.local(V128), bl = b.local(V128);
  const vFloor = b.local(V128), vInvReach = b.local(V128), vAoK = b.local(V128);
  const h = b.local(F32);

  b.get(8); b.simd(0x13); b.set(vFloor);
  b.f32(1); b.get(6); b.op(0x95); b.simd(0x13); b.set(vInvReach);
  b.get(5); b.f32(1.35); b.op(0x94); b.simd(0x13); b.set(vAoK);

  const emitLoad4 = (ptrParam, dstX, dstY, dstZ, baseLocal) => {
    b.f32x4(0); b.set(dstX); b.f32x4(0); b.set(dstY); b.f32x4(0); b.set(dstZ);
    for (let lane = 0; lane < 4; lane++) {
      b.get(vi); b.i32(lane); b.op(0x6a); b.tee(k);
      b.get(4); b.op(0x4e); b.op(0x04); b.op(VOID); b.get(4); b.i32(1); b.op(0x6b); b.set(k); b.op(0x0b);
      b.get(ptrParam); b.get(k); b.i32(12); b.op(0x6c); b.op(0x6a); b.set(baseLocal);
      b.get(dstX); b.get(baseLocal); b.loadF32(0); b.replaceF32(lane); b.set(dstX);
      b.get(dstY); b.get(baseLocal); b.loadF32(4); b.replaceF32(lane); b.set(dstY);
      b.get(dstZ); b.get(baseLocal); b.loadF32(8); b.replaceF32(lane); b.set(dstZ);
    }
  };

  b.get(3); b.set(vi);
  b.op(0x02); b.op(VOID);
  b.op(0x03); b.op(VOID);
    b.get(vi); b.get(4); b.op(0x4e); b.op(0x0d); b.emit(...uleb(1));
    emitLoad4(0, px, py, pz, pBase);
    emitLoad4(1, nx, ny, nz, nBase);
    b.f32x4(0); b.set(occ);
    let w = 1;
    for (let step = 1; step <= 5; step++) {
      b.get(6); b.f32(step / 5); b.op(0x94); b.set(h);
      b.get(px); b.get(nx); b.get(h); b.simd(0x13); b.simd(0xe6); b.simd(0xe4);
      b.get(py); b.get(ny); b.get(h); b.simd(0x13); b.simd(0xe6); b.simd(0xe4); b.tee(qy);
      b.get(pz); b.get(nz); b.get(h); b.simd(0x13); b.simd(0xe6); b.simd(0xe4);
      b.get(9); b.i32(0); b.callIndirect(evalTypeIdx); b.set(fd);
      b.get(7);
      b.op(0x04); b.op(VOID);
        b.get(fd); b.get(qy); b.get(vFloor); b.simd(0xe5); b.simd(0xe8); b.set(fd);
      b.op(0x0b);
      b.get(occ);
      b.get(h); b.simd(0x13); b.get(fd); b.simd(0xe5); b.f32x4(0); b.simd(0xe9);
      b.get(vInvReach); b.simd(0xe6); b.f32x4(w); b.simd(0xe6);
      b.simd(0xe4); b.set(occ);
      w *= 0.62;
    }
    b.f32x4(1); b.get(vAoK); b.get(occ); b.simd(0xe6); b.simd(0xe5); b.f32x4(0.25); b.simd(0xe9); b.set(a);
    b.get(a); b.f32x4(0.975); b.simd(0xe6); b.f32x4(0.01); b.simd(0xe4); b.set(g);
    b.get(a); b.f32x4(0.97); b.simd(0xe6); b.set(bl);
    for (let lane = 0; lane < 4; lane++) {
      b.get(vi); b.i32(lane); b.op(0x6a); b.get(4); b.op(0x48);
      b.op(0x04); b.op(VOID);
        b.get(2); b.get(vi); b.i32(lane); b.op(0x6a); b.i32(12); b.op(0x6c); b.op(0x6a); b.set(oBase);
        b.get(oBase); b.get(a); b.extractF32(lane); b.storeF32(0);
        b.get(oBase); b.get(g); b.extractF32(lane); b.storeF32(4);
        b.get(oBase); b.get(bl); b.extractF32(lane); b.storeF32(8);
      b.op(0x0b);
    }
    b.get(vi); b.i32(4); b.op(0x6a); b.set(vi);
    b.op(0x0c); b.emit(...uleb(0));
  b.op(0x0b); b.op(0x0b);
  return b;
}

// Static Kernel 5: emitQuads(fieldPtr, vidPtr, activeCellsPtr, activeCount, nx, ny, idxPtr) -> idxCount
function buildEmitQuadsFn() {
  const b = new FnBuilder([I32, I32, I32, I32, I32, I32, I32], [I32]);
  // 0=fieldPtr, 1=vidPtr, 2=activeCellsPtr, 3=activeCount, 4=nx, 5=ny, 6=idxPtr
  const mx = b.local(I32), mxy = b.local(I32), nxy = b.local(I32);
  const m = b.local(I32), cell0 = b.local(I32), k = b.local(I32), rem = b.local(I32), j = b.local(I32), i = b.local(I32);
  const here = b.local(I32), inside = b.local(I32), outP = b.local(I32);
  const va = b.local(I32), vb = b.local(I32), vc = b.local(I32), vd = b.local(I32);

  b.get(4); b.i32(1); b.op(0x6b); b.set(mx);
  b.get(mx); b.get(5); b.i32(1); b.op(0x6b); b.op(0x6c); b.set(mxy);
  b.get(4); b.get(5); b.op(0x6c); b.set(nxy);
  b.get(6); b.set(outP);

  const emitQuad = (loadA, loadB, loadC, loadD) => {
    const ldVid = (emitIdx, dst) => {
      b.get(1); emitIdx(); b.i32(2); b.op(0x74); b.op(0x6a); b.loadI32(0); b.set(dst);
    };
    ldVid(loadA, va); ldVid(loadB, vb); ldVid(loadC, vc); ldVid(loadD, vd);
    // if (va | vb | vc | vd) >= 0 (no sign bit set in any of the 4)
    b.get(va); b.get(vb); b.op(0x72); b.get(vc); b.op(0x72); b.get(vd); b.op(0x72); b.i32(0); b.op(0x4e);
    b.op(0x04); b.op(VOID);
      b.get(inside);
      b.op(0x04); b.op(VOID);
        b.get(outP); b.get(va); b.storeI32(0);
        b.get(outP); b.get(vb); b.storeI32(4);
        b.get(outP); b.get(vc); b.storeI32(8);
        b.get(outP); b.get(va); b.storeI32(12);
        b.get(outP); b.get(vc); b.storeI32(16);
        b.get(outP); b.get(vd); b.storeI32(20);
      b.op(0x05);
        b.get(outP); b.get(va); b.storeI32(0);
        b.get(outP); b.get(vc); b.storeI32(4);
        b.get(outP); b.get(vb); b.storeI32(8);
        b.get(outP); b.get(va); b.storeI32(12);
        b.get(outP); b.get(vd); b.storeI32(16);
        b.get(outP); b.get(vc); b.storeI32(20);
      b.op(0x0b);
      b.get(outP); b.i32(24); b.op(0x6a); b.set(outP);
    b.op(0x0b);
  };

  b.i32(0); b.set(m);
  b.op(0x02); b.op(VOID);
  b.op(0x03); b.op(VOID);
    b.get(m); b.get(3); b.op(0x4e); b.op(0x0d); b.emit(...uleb(1));
    b.get(2); b.get(m); b.i32(2); b.op(0x74); b.op(0x6a); b.loadI32(0); b.tee(cell0);
    b.get(mxy); b.op(0x6d); b.set(k);
    b.get(cell0); b.get(k); b.get(mxy); b.op(0x6c); b.op(0x6b); b.tee(rem);
    b.get(mx); b.op(0x6d); b.set(j);
    b.get(rem); b.get(j); b.get(mx); b.op(0x6c); b.op(0x6b); b.set(i);
    b.get(i); b.i32(0); b.op(0x47);
    b.get(j); b.i32(0); b.op(0x47); b.op(0x71);
    b.get(k); b.i32(0); b.op(0x47); b.op(0x71);
    b.op(0x04); b.op(VOID);
      // here = fieldPtr + (i + nx * (j + ny * k)) * 4
      b.get(0); b.get(i); b.get(4); b.get(j); b.get(5); b.get(k); b.op(0x6c); b.op(0x6a); b.op(0x6c); b.op(0x6a); b.i32(2); b.op(0x74); b.op(0x6a); b.set(here);
      b.get(here); b.loadF32(0); b.f32(0); b.op(0x5d); b.set(inside);
      // +1 edge
      b.get(inside); b.get(here); b.loadF32(4); b.f32(0); b.op(0x5d); b.op(0x47);
      b.op(0x04); b.op(VOID);
        emitQuad(
          () => { b.get(cell0); b.get(mx); b.op(0x6b); b.get(mxy); b.op(0x6b); },
          () => { b.get(cell0); b.get(mxy); b.op(0x6b); },
          () => { b.get(cell0); },
          () => { b.get(cell0); b.get(mx); b.op(0x6b); },
        );
      b.op(0x0b);
      // +nx edge
      b.get(inside); b.get(here); b.get(4); b.i32(2); b.op(0x74); b.op(0x6a); b.loadF32(0); b.f32(0); b.op(0x5d); b.op(0x47);
      b.op(0x04); b.op(VOID);
        emitQuad(
          () => { b.get(cell0); b.i32(1); b.op(0x6b); b.get(mxy); b.op(0x6b); },
          () => { b.get(cell0); b.i32(1); b.op(0x6b); },
          () => { b.get(cell0); },
          () => { b.get(cell0); b.get(mxy); b.op(0x6b); },
        );
      b.op(0x0b);
      // +nxy edge
      b.get(inside); b.get(here); b.get(nxy); b.i32(2); b.op(0x74); b.op(0x6a); b.loadF32(0); b.f32(0); b.op(0x5d); b.op(0x47);
      b.op(0x04); b.op(VOID);
        emitQuad(
          () => { b.get(cell0); b.i32(1); b.op(0x6b); b.get(mx); b.op(0x6b); },
          () => { b.get(cell0); b.get(mx); b.op(0x6b); },
          () => { b.get(cell0); },
          () => { b.get(cell0); b.i32(1); b.op(0x6b); },
        );
      b.op(0x0b);
    b.op(0x0b);
    b.get(m); b.i32(1); b.op(0x6a); b.set(m);
    b.op(0x0c); b.emit(...uleb(0));
  b.op(0x0b); b.op(0x0b);
  b.get(outP); b.get(6); b.op(0x6b); b.i32(2); b.op(0x76);
  return b;
}

// Build & cache the static kernel module (shared vs non-shared memory variant).
const kernelModCache = { shared: null, local: null };
function getKernelModule(shared = false) {
  if (!WASM_SIMD || wasmCompileBlocked) return null;
  const key = shared ? 'shared' : 'local';
  if (kernelModCache[key]) return kernelModCache[key];

  // Type 0 is ALWAYS evalSDF4 signature: (v128, v128, v128, i32) -> v128 for call_indirect!
  const evalSig = [0x60, 4, V128, V128, V128, I32, 1, V128];
  const fns = [
    buildVnoiseFn(),
    buildAtan2Fn(),
    buildCos2piFn(),
    buildEvalCoilFn(),
    buildCoarseSlabFn(0),
    buildFineSlabFn(0),
    buildVertsSlabFn(0),
    buildOccRangeFn(0),
    buildEmitQuadsFn(),
  ];
  const names = ['vnoise', 'atan2', 'cos2pi', 'coil', 'coarseSlab', 'fineSlab', 'vertsSlab', 'occRange', 'emitQuads'];

  const types = [evalSig];
  const typeMap = new Map([[`${V128},${V128},${V128},${I32}>${V128}`, 0]]);
  const fnTypeIdxs = [];
  for (const fn of fns) {
    const tk = fn.params.join(',') + '>' + fn.results.join(',');
    let ti = typeMap.get(tk);
    if (ti === undefined) {
      ti = types.length;
      typeMap.set(tk, ti);
      types.push([0x60, ...uleb(fn.params.length), ...fn.params, ...uleb(fn.results.length), ...fn.results]);
    }
    fnTypeIdxs.push(ti);
  }

  const typeSec = sec(1, [...uleb(types.length), ...types.flat()]);
  const memLimits = shared ? [0x03, ...uleb(1), ...uleb(WASM_MAX_PAGES)] : [0x00, ...uleb(1)];
  const impSec = sec(2, [
    2,
    ...str('env'), ...str('mem'), 0x02, ...memLimits,
    ...str('env'), ...str('tbl'), 0x01, 0x70, 0x00, 0x01,
  ]);
  const fnSec = sec(3, [...uleb(fnTypeIdxs.length), ...fnTypeIdxs.flatMap(uleb)]);
  const expSec = sec(7, [...uleb(names.length), ...names.flatMap((n, i) => [...str(n), 0x00, ...uleb(i)])]);
  const codeSec = sec(10, [...uleb(fns.length), ...fns.flatMap((fn) => fn.finish())]);
  const bytes = new Uint8Array([0x00, 0x61, 0x73, 0x6d, 0x01, 0x00, 0x00, 0x00, ...typeSec, ...impSec, ...fnSec, ...expSec, ...codeSec]);
  try {
    return (kernelModCache[key] = new WebAssembly.Module(bytes));
  } catch {
    wasmCompileBlocked = true;
    return null;
  }
}

function inspectAst(ast) {
  let nodes = 0, needNoise = false, needAtan2 = false, needCos = false, needCoil = false;
  const coils = [], seenCoils = new Set();
  const f32 = (...vals) => { for (const v of vals) if (typeof v !== 'number' || !Number.isFinite(Math.fround(v))) return false; return true; };
  const invOk = (...vals) => { for (const v of vals) if (v === 0 || !Number.isFinite(Math.fround(1 / v))) return false; return true; };
  const walk = (n) => {
    if (!n || ++nodes > 2000) return false;
    switch (n.t) {
      case 'sphere': return f32(n.cx, n.cy, n.cz, n.r);
      case 'ellipsoid': return f32(n.cx, n.cy, n.cz, n.rx, n.ry, n.rz, n.rMin) && invOk(n.rx, n.ry, n.rz) && (n.rMin <= 0 || invOk(n.rMin));
      case 'capsule': return f32(n.ax, n.ay, n.az, n.bax, n.bay, n.baz, n.bb2, n.ra, n.dr) && (n.bb2 === 0 || invOk(n.bb2));
      case 'box': return f32(n.cx, n.cy, n.cz, n.hx, n.hy, n.hz, n.r);
      case 'torus': return f32(n.cx, n.cy, n.cz, n.R, n.r);
      case 'cylinder': return f32(n.cx, n.cy, n.cz, n.radius, n.halfHeight, n.r);
      case 'cone': return f32(n.cx, n.cy, n.cz, n.r, n.hh, n.r1, n.r2, n.my, n.k2x, n.k2y, n.k2) && invOk(n.k2);
      case 'coil': {
        needCoil = true;
        if (!Array.isArray(n.runs)) return false;
        if (seenCoils.has(n)) return true;
        for (const r of n.runs) {
          if (!f32(r.c[0], r.c[1], r.c[2], r.bound)) return false;
          for (const s of r.segs) {
            if (!f32(s.c[0], s.c[1], s.c[2], s.bound, s.ax, s.ay, s.az, s.bax, s.bay, s.baz, s.bb2, s.ra, s.dr) || (s.bb2 !== 0 && !invOk(s.bb2))) return false;
          }
        }
        seenCoils.add(n);
        coils.push(n);
        return true;
      }
      case 'spiral': needAtan2 = true; return f32(n.cx, n.cy, n.cz, n.r0, n.r1, n.tube, n.b, n.eax, n.eaz, n.ebx, n.ebz) && invOk(n.b);
      case 'union': return Array.isArray(n.ch) && n.ch.length > 0 && n.ch.every(walk);
      case 'blend': return f32(n.k) && (n.k === 0 || invOk(n.k)) && Array.isArray(n.ch) && n.ch.length > 0 && n.ch.every(walk);
      case 'carve': return f32(n.k) && (n.k === 0 || invOk(n.k)) && walk(n.a) && walk(n.b);
      case 'intersect': return walk(n.a) && walk(n.b);
      case 'skin': return f32(n.thickness, n.k) && (n.k === 0 || invOk(n.k)) && walk(n.a) && walk(n.b);
      case 'inflate': return f32(n.r) && walk(n.ch);
      case 'move': return f32(n.dx, n.dy, n.dz) && walk(n.ch);
      case 'rotX': case 'rotY': case 'rotZ': return f32(n.c, n.s) && walk(n.ch);
      case 'scale': return f32(n.sx, n.sy, n.sz, n.m) && invOk(n.sx, n.sy, n.sz) && walk(n.ch);
      case 'squash': return f32(n.sx, n.sy, n.y0, n.m) && invOk(n.sx, n.sy) && walk(n.ch);
      case 'folds': needNoise = true; needCos = true; return f32(n.a[0], n.a[1], n.a[2], n.spacing, n.depth, n.seed) && invOk(n.spacing) && f32(n.a[0] / n.spacing, n.a[1] / n.spacing, n.a[2] / n.spacing) && Number.isInteger(n.seed) && Number.isSafeInteger(n.seed * 1442695041) && walk(n.ch);
      case 'noise': needNoise = true; return f32(n.scale, n.amount, n.seed) && Number.isInteger(n.seed) && Number.isSafeInteger(n.seed * 1442695041) && walk(n.ch);
      case 'handmade': {
        needNoise = true;
        nodes += n.cuts.length + n.pres.length;
        if (nodes > 2000 || !f32(n.s, n.amount, n.seed, n.dentSize) || !invOk(n.dentSize) || !f32((1 / n.dentSize) * (1 / n.dentSize)) || !Number.isInteger(n.seed) || !Number.isSafeInteger(n.seed * 1442695041) || !Number.isSafeInteger((n.seed + 9) * 1442695041)) return false;
        for (const c of n.cuts) if (!f32(c.p[0], c.p[1], c.p[2], c.n[0], c.n[1], c.n[2], c.depth, c.k, c.reach) || !invOk(c.k)) return false;
        for (const p of n.pres) if (!f32(p[0], p[1], p[2])) return false;
        return walk(n.ch);
      }
      default: return false;
    }
  };
  if (!walk(ast)) return null;
  return { needNoise, needAtan2, needCos, needCoil, coils };
}

function packCoils(coils) {
  if (!coils.length) return { coilMap: new Map(), words: null };
  let totalWords = 0;
  const coilMap = new Map();
  for (const n of coils) {
    const runStart = totalWords;
    const runWords = n.runs.length * 6;
    let segWords = 0;
    for (const r of n.runs) segWords += r.segs.length * 13;
    coilMap.set(n, { runOff: runStart * 4, runEnd: (runStart + runWords) * 4 });
    totalWords += runWords + segWords;
  }
  const buf = new ArrayBuffer(totalWords * 4);
  const f32 = new Float32Array(buf), i32 = new Int32Array(buf);
  let wp = 0;
  for (const n of coils) {
    const runBase = wp;
    wp += n.runs.length * 6;
    let rp = runBase;
    for (const r of n.runs) {
      f32[rp] = r.c[0]; f32[rp + 1] = r.c[1]; f32[rp + 2] = r.c[2]; f32[rp + 3] = r.bound;
      i32[rp + 4] = r.segs.length;
      i32[rp + 5] = wp * 4;
      rp += 6;
      for (const s of r.segs) {
        f32[wp] = s.c[0]; f32[wp + 1] = s.c[1]; f32[wp + 2] = s.c[2]; f32[wp + 3] = s.bound;
        f32[wp + 4] = s.ax; f32[wp + 5] = s.ay; f32[wp + 6] = s.az;
        f32[wp + 7] = s.bax; f32[wp + 8] = s.bay; f32[wp + 9] = s.baz;
        f32[wp + 10] = s.bb2 > 0 ? 1 / s.bb2 : 0;
        f32[wp + 11] = s.ra; f32[wp + 12] = s.dr;
        wp += 13;
      }
    }
  }
  return { coilMap, words: new Uint32Array(buf) };
}

function buildEvalSdfFn(ast, bounds, fnIds, coilMap) {
  const b = new FnBuilder([V128, V128, V128, I32], [V128]);
  const vPool = [];
  const takeV = () => (vPool.length ? vPool.pop() : b.local(V128));
  const freeV = (...ls) => { for (const l of ls) vPool.push(l); };

  const emitNeedEval = (c, vx, vy, vz, limLocal) => {
    if (c.bb) {
      const bb = c.bb;
      b.get(vx); b.f32x4(bb[0]); b.get(limLocal); b.simd(0xe5); b.simd(0x43);
      b.get(vx); b.f32x4(bb[3]); b.get(limLocal); b.simd(0xe4); b.simd(0x44); b.simd(0x50);
      b.get(vy); b.f32x4(bb[1]); b.get(limLocal); b.simd(0xe5); b.simd(0x43); b.simd(0x50);
      b.get(vy); b.f32x4(bb[4]); b.get(limLocal); b.simd(0xe4); b.simd(0x44); b.simd(0x50);
      b.get(vz); b.f32x4(bb[2]); b.get(limLocal); b.simd(0xe5); b.simd(0x43); b.simd(0x50);
      b.get(vz); b.f32x4(bb[5]); b.get(limLocal); b.simd(0xe4); b.simd(0x44); b.simd(0x50);
      b.get(limLocal); b.f32x4(0); b.simd(0x44); b.simd(0x4e);
      b.simd(0x4d); b.simd(0x53);
      return true;
    }
    if (c.t === 'ellipsoid' && c.rMin > 0) {
      const inv = 1 / c.rMin, s = takeV();
      b.f32x4(1); b.get(limLocal); b.f32x4(inv); b.simd(0xe6); b.simd(0xe4); b.set(s);
      b.get(vx); b.f32x4(c.cx); b.simd(0xe5); b.simd(0xe0); b.f32x4(c.rx); b.get(s); b.simd(0xe6); b.simd(0x44);
      b.get(vy); b.f32x4(c.cy); b.simd(0xe5); b.simd(0xe0); b.f32x4(c.ry); b.get(s); b.simd(0xe6); b.simd(0x44); b.simd(0x50);
      b.get(vz); b.f32x4(c.cz); b.simd(0xe5); b.simd(0xe0); b.f32x4(c.rz); b.get(s); b.simd(0xe6); b.simd(0x44); b.simd(0x50);
      b.get(limLocal); b.f32x4(0); b.simd(0x44); b.simd(0x4e);
      b.simd(0x4d); b.simd(0x53);
      freeV(s);
      return true;
    }
    return false;
  };

  const emitNode = (n, vx, vy, vz) => {
    switch (n.t) {
      case 'sphere': {
        const t = takeV();
        b.get(vx); b.f32x4(n.cx); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6);
        b.get(vy); b.f32x4(n.cy); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.get(vz); b.f32x4(n.cz); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3); b.f32x4(n.r); b.simd(0xe5);
        freeV(t);
        return;
      }
      case 'ellipsoid': {
        const px = takeV(), py = takeV(), pz = takeV(), k0 = takeV(), k1 = takeV(), t = takeV();
        const irx = 1 / n.rx, iry = 1 / n.ry, irz = 1 / n.rz;
        b.get(vx); b.f32x4(n.cx); b.simd(0xe5); b.f32x4(irx); b.simd(0xe6); b.tee(px); b.get(px); b.simd(0xe6);
        b.get(vy); b.f32x4(n.cy); b.simd(0xe5); b.f32x4(iry); b.simd(0xe6); b.tee(py); b.get(py); b.simd(0xe6); b.simd(0xe4);
        b.get(vz); b.f32x4(n.cz); b.simd(0xe5); b.f32x4(irz); b.simd(0xe6); b.tee(pz); b.get(pz); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3); b.set(k0);
        b.get(px); b.f32x4(irx); b.simd(0xe6); b.tee(t); b.get(t); b.simd(0xe6);
        b.get(py); b.f32x4(iry); b.simd(0xe6); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.get(pz); b.f32x4(irz); b.simd(0xe6); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3); b.set(k1);
        b.get(k1); b.f32x4(0); b.simd(0x41); b.set(t);
        b.f32x4(-n.rMin);
        b.get(k0); b.get(k0); b.f32x4(1); b.simd(0xe5); b.simd(0xe6);
        b.f32x4(1); b.get(k1); b.get(t); b.simd(0x52);
        b.simd(0xe7);
        b.get(t); b.simd(0x52);
        freeV(px, py, pz, k0, k1, t);
        return;
      }
      case 'capsule': {
        const pax = takeV(), pay = takeV(), paz = takeV(), h = takeV(), t = takeV();
        const invBb2 = n.bb2 > 0 ? 1 / n.bb2 : 0;
        b.get(vx); b.f32x4(n.ax); b.simd(0xe5); b.set(pax);
        b.get(vy); b.f32x4(n.ay); b.simd(0xe5); b.set(pay);
        b.get(vz); b.f32x4(n.az); b.simd(0xe5); b.set(paz);
        b.get(pax); b.f32x4(n.bax); b.simd(0xe6);
        b.get(pay); b.f32x4(n.bay); b.simd(0xe6); b.simd(0xe4);
        b.get(paz); b.f32x4(n.baz); b.simd(0xe6); b.simd(0xe4);
        b.f32x4(invBb2); b.simd(0xe6); b.f32x4(0); b.simd(0xe9); b.f32x4(1); b.simd(0xe8); b.set(h);
        b.get(pax); b.f32x4(n.bax); b.get(h); b.simd(0xe6); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6);
        b.get(pay); b.f32x4(n.bay); b.get(h); b.simd(0xe6); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.get(paz); b.f32x4(n.baz); b.get(h); b.simd(0xe6); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3);
        b.f32x4(n.ra); b.f32x4(n.dr); b.get(h); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe5);
        freeV(pax, pay, paz, h, t);
        return;
      }
      case 'box': {
        const qx = takeV(), qy = takeV(), qz = takeV(), t = takeV();
        b.get(vx); b.f32x4(n.cx); b.simd(0xe5); b.simd(0xe0); b.f32x4(n.hx - n.r); b.simd(0xe5); b.set(qx);
        b.get(vy); b.f32x4(n.cy); b.simd(0xe5); b.simd(0xe0); b.f32x4(n.hy - n.r); b.simd(0xe5); b.set(qy);
        b.get(vz); b.f32x4(n.cz); b.simd(0xe5); b.simd(0xe0); b.f32x4(n.hz - n.r); b.simd(0xe5); b.set(qz);
        b.get(qx); b.f32x4(0); b.simd(0xe9); b.tee(t); b.get(t); b.simd(0xe6);
        b.get(qy); b.f32x4(0); b.simd(0xe9); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.get(qz); b.f32x4(0); b.simd(0xe9); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3);
        b.get(qx); b.get(qy); b.simd(0xe9); b.get(qz); b.simd(0xe9); b.f32x4(0); b.simd(0xe8);
        b.simd(0xe4); b.f32x4(n.r); b.simd(0xe5);
        freeV(qx, qy, qz, t);
        return;
      }
      case 'torus': {
        const t = takeV();
        b.get(vx); b.f32x4(n.cx); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6);
        b.get(vz); b.f32x4(n.cz); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3); b.f32x4(n.R); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6);
        b.get(vy); b.f32x4(n.cy); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3); b.f32x4(n.r); b.simd(0xe5);
        freeV(t);
        return;
      }
      case 'cylinder': {
        const dx = takeV(), dy = takeV(), t = takeV();
        b.get(vx); b.f32x4(n.cx); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6);
        b.get(vz); b.f32x4(n.cz); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3); b.f32x4(n.radius - n.r); b.simd(0xe5); b.set(dx);
        b.get(vy); b.f32x4(n.cy); b.simd(0xe5); b.simd(0xe0); b.f32x4(n.halfHeight - n.r); b.simd(0xe5); b.set(dy);
        b.get(dx); b.get(dy); b.simd(0xe9); b.f32x4(0); b.simd(0xe8);
        b.get(dx); b.f32x4(0); b.simd(0xe9); b.tee(t); b.get(t); b.simd(0xe6);
        b.get(dy); b.f32x4(0); b.simd(0xe9); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3); b.simd(0xe4); b.f32x4(n.r); b.simd(0xe5);
        freeV(dx, dy, t);
        return;
      }
      case 'cone': {
        const qx = takeV(), qy = takeV(), ax = takeV(), ay = takeV(), bx = takeV(), by = takeV(), t = takeV();
        b.get(vx); b.f32x4(n.cx); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6);
        b.get(vz); b.f32x4(n.cz); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3); b.set(qx);
        b.get(vy); b.f32x4(n.my); b.simd(0xe5); b.set(qy);
        b.get(qx);
        b.get(qx); b.f32x4(n.r1); b.f32x4(n.r2); b.get(qy); b.f32x4(0); b.simd(0x43); b.simd(0x52); b.simd(0xe8);
        b.simd(0xe5); b.set(ax);
        b.get(qy); b.simd(0xe0); b.f32x4(n.hh); b.simd(0xe5); b.set(ay);
        b.f32x4(n.r2); b.get(qx); b.simd(0xe5); b.f32x4(n.k2x); b.simd(0xe6);
        b.f32x4(n.hh); b.get(qy); b.simd(0xe5); b.f32x4(n.k2y); b.simd(0xe6); b.simd(0xe4);
        b.f32x4(1 / n.k2); b.simd(0xe6); b.f32x4(0); b.simd(0xe9); b.f32x4(1); b.simd(0xe8); b.set(t);
        b.get(qx); b.f32x4(n.r2); b.simd(0xe5); b.f32x4(n.k2x); b.get(t); b.simd(0xe6); b.simd(0xe4); b.set(bx);
        b.get(qy); b.f32x4(n.hh); b.simd(0xe5); b.f32x4(n.k2y); b.get(t); b.simd(0xe6); b.simd(0xe4); b.set(by);
        b.f32x4(-1); b.f32x4(1);
        b.get(bx); b.f32x4(0); b.simd(0x43); b.get(ay); b.f32x4(0); b.simd(0x43); b.simd(0x4e);
        b.simd(0x52);
        b.get(ax); b.get(ax); b.simd(0xe6); b.get(ay); b.get(ay); b.simd(0xe6); b.simd(0xe4);
        b.get(bx); b.get(bx); b.simd(0xe6); b.get(by); b.get(by); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe8); b.simd(0xe3); b.simd(0xe6); b.f32x4(n.r); b.simd(0xe5);
        freeV(qx, qy, ax, ay, bx, by, t);
        return;
      }
      case 'coil': {
        const info = coilMap.get(n);
        b.get(vx); b.get(vy); b.get(vz);
        b.get(3); b.i32(info.runOff); b.op(0x6a);
        b.get(3); b.i32(info.runEnd); b.op(0x6a);
        b.call(fnIds.coil);
        return;
      }
      case 'spiral': {
        const dx = takeV(), dy = takeV(), dz = takeV(), r = takeV(), th = takeV(), n0 = takeV(), rr = takeV(), best = takeV(), t = takeV();
        b.get(vx); b.f32x4(n.cx); b.simd(0xe5); b.set(dx);
        b.get(vy); b.f32x4(n.cy); b.simd(0xe5); b.set(dy);
        b.get(vz); b.f32x4(n.cz); b.simd(0xe5); b.set(dz);
        b.get(dx); b.get(dx); b.simd(0xe6); b.get(dz); b.get(dz); b.simd(0xe6); b.simd(0xe4); b.simd(0xe3); b.set(r);
        b.get(dz); b.get(dx); b.call(fnIds.atan2); b.f32x4(3.141592653589793); b.simd(0xe4); b.set(th);
        b.get(r); b.f32x4(1 / n.b); b.simd(0xe6); b.get(th); b.simd(0xe5); b.f32x4(1 / 6.283185307179586); b.simd(0xe6); b.simd(0x68); b.set(n0);
        b.f32x4(1e30); b.set(best);
        for (const dn of [-1, 0, 1]) {
          b.get(th);
          b.get(n0);
          if (dn !== 0) { b.f32x4(dn); b.simd(0xe4); }
          b.f32x4(6.283185307179586); b.simd(0xe6); b.simd(0xe4); b.f32x4(n.b); b.simd(0xe6); b.set(rr);
          b.get(r); b.get(rr); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6);
          b.get(dy); b.get(dy); b.simd(0xe6); b.simd(0xe4); b.simd(0xe3); b.f32x4(n.tube); b.simd(0xe5);
          b.get(best); b.simd(0xe8);
          b.get(best);
          b.get(rr); b.f32x4(n.r0 - 1e-6); b.simd(0x46);
          b.get(rr); b.f32x4(n.r1 + 1e-6); b.simd(0x45); b.simd(0x4e);
          b.simd(0x52); b.set(best);
        }
        b.get(dx); b.f32x4(n.eax); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6);
        b.get(dy); b.get(dy); b.simd(0xe6); b.simd(0xe4);
        b.get(dz); b.f32x4(n.eaz); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3); b.f32x4(n.tube); b.simd(0xe5); b.get(best); b.simd(0xe8); b.set(best);
        b.get(dx); b.f32x4(n.ebx); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6);
        b.get(dy); b.get(dy); b.simd(0xe6); b.simd(0xe4);
        b.get(dz); b.f32x4(n.ebz); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
        b.simd(0xe3); b.f32x4(n.tube); b.simd(0xe5); b.get(best); b.simd(0xe8);
        freeV(dx, dy, dz, r, th, n0, rr, best, t);
        return;
      }
      case 'union': {
        const out = takeV();
        emitNode(n.ch[0], vx, vy, vz); b.set(out);
        for (let i = 1; i < n.ch.length; i++) {
          const c = n.ch[i];
          if (emitNeedEval(c, vx, vy, vz, out)) {
            b.op(0x04); b.op(VOID);
              emitNode(c, vx, vy, vz); b.get(out); b.simd(0xe8); b.set(out);
            b.op(0x0b);
          } else {
            emitNode(c, vx, vy, vz); b.get(out); b.simd(0xe8); b.set(out);
          }
        }
        b.get(out);
        freeV(out);
        return;
      }
      case 'blend': {
        const out = takeV(), e = takeV(), h = takeV(), lim = takeV();
        const k = n.k, invK = k !== 0 ? 1 / k : 0;
        emitNode(n.ch[0], vx, vy, vz); b.set(out);
        for (let i = 1; i < n.ch.length; i++) {
          const c = n.ch[i];
          const emitBlendStep = () => {
            emitNode(c, vx, vy, vz); b.set(e);
            if (k !== 0) {
              b.f32x4(k); b.get(out); b.get(e); b.simd(0xe5); b.simd(0xe0); b.simd(0xe5);
              b.f32x4(0); b.simd(0xe9); b.f32x4(invK); b.simd(0xe6); b.set(h);
              b.get(out); b.get(e); b.simd(0xe8);
              b.get(h); b.get(h); b.simd(0xe6); b.f32x4(k * 0.25); b.simd(0xe6);
              b.simd(0xe5); b.set(out);
            } else {
              b.get(out); b.get(e); b.simd(0xe8); b.set(out);
            }
          };
          if (k > 0) {
            b.get(out); b.f32x4(k); b.simd(0xe4); b.set(lim);
            if (emitNeedEval(c, vx, vy, vz, lim)) {
              b.op(0x04); b.op(VOID); emitBlendStep(); b.op(0x0b);
            } else emitBlendStep();
          } else emitBlendStep();
        }
        b.get(out);
        freeV(out, e, h, lim);
        return;
      }
      case 'carve': {
        const out = takeV(), d2 = takeV(), h = takeV(), lim = takeV();
        const k = n.k, invK = k !== 0 ? 1 / k : 0;
        emitNode(n.a, vx, vy, vz); b.set(out);
        const emitCarveStep = () => {
          emitNode(n.b, vx, vy, vz); b.simd(0xe1); b.set(d2);
          if (k !== 0) {
            b.f32x4(k); b.get(out); b.get(d2); b.simd(0xe5); b.simd(0xe0); b.simd(0xe5);
            b.f32x4(0); b.simd(0xe9); b.f32x4(invK); b.simd(0xe6); b.set(h);
            b.get(out); b.get(d2); b.simd(0xe9);
            b.get(h); b.get(h); b.simd(0xe6); b.f32x4(k * 0.25); b.simd(0xe6);
            b.simd(0xe4); b.set(out);
          } else {
            b.get(out); b.get(d2); b.simd(0xe9); b.set(out);
          }
        };
        if (k > 0 && (n.b.bb || (n.b.t === 'ellipsoid' && n.b.rMin > 0))) {
          b.f32x4(k); b.get(out); b.simd(0xe5); b.f32x4(0); b.simd(0xe9); b.set(lim);
          if (n.b.bb) {
            const bb = n.b.bb;
            b.get(vx); b.f32x4(bb[0]); b.get(lim); b.simd(0xe5); b.simd(0x43);
            b.get(vx); b.f32x4(bb[3]); b.get(lim); b.simd(0xe4); b.simd(0x44); b.simd(0x50);
            b.get(vy); b.f32x4(bb[1]); b.get(lim); b.simd(0xe5); b.simd(0x43); b.simd(0x50);
            b.get(vy); b.f32x4(bb[4]); b.get(lim); b.simd(0xe4); b.simd(0x44); b.simd(0x50);
            b.get(vz); b.f32x4(bb[2]); b.get(lim); b.simd(0xe5); b.simd(0x43); b.simd(0x50);
            b.get(vz); b.f32x4(bb[5]); b.get(lim); b.simd(0xe4); b.simd(0x44); b.simd(0x50);
            b.simd(0x4d); b.simd(0x53);
          } else {
            const inv = 1 / n.b.rMin;
            b.f32x4(1); b.get(lim); b.f32x4(inv); b.simd(0xe6); b.simd(0xe4); b.set(lim);
            b.get(vx); b.f32x4(n.b.cx); b.simd(0xe5); b.simd(0xe0); b.f32x4(n.b.rx); b.get(lim); b.simd(0xe6); b.simd(0x44);
            b.get(vy); b.f32x4(n.b.cy); b.simd(0xe5); b.simd(0xe0); b.f32x4(n.b.ry); b.get(lim); b.simd(0xe6); b.simd(0x44); b.simd(0x50);
            b.get(vz); b.f32x4(n.b.cz); b.simd(0xe5); b.simd(0xe0); b.f32x4(n.b.rz); b.get(lim); b.simd(0xe6); b.simd(0x44); b.simd(0x50);
            b.simd(0x4d); b.simd(0x53);
          }
          b.op(0x04); b.op(VOID); emitCarveStep(); b.op(0x0b);
        } else {
          emitCarveStep();
        }
        b.get(out);
        freeV(out, d2, h, lim);
        return;
      }
      case 'intersect': {
        const a = takeV();
        emitNode(n.a, vx, vy, vz); b.set(a);
        emitNode(n.b, vx, vy, vz); b.get(a); b.simd(0xe9);
        freeV(a);
        return;
      }
      case 'skin': {
        const d1 = takeV(), d2 = takeV(), h = takeV();
        const k = n.k, invK = k !== 0 ? 1 / k : 0;
        emitNode(n.a, vx, vy, vz); b.f32x4(n.thickness); b.simd(0xe5); b.set(d1);
        emitNode(n.b, vx, vy, vz); b.set(d2);
        if (k !== 0) {
          b.f32x4(k); b.get(d1); b.get(d2); b.simd(0xe5); b.simd(0xe0); b.simd(0xe5);
          b.f32x4(0); b.simd(0xe9); b.f32x4(invK); b.simd(0xe6); b.set(h);
          b.get(d1); b.get(d2); b.simd(0xe9);
          b.get(h); b.get(h); b.simd(0xe6); b.f32x4(k * 0.25); b.simd(0xe6); b.simd(0xe4);
        } else {
          b.get(d1); b.get(d2); b.simd(0xe9);
        }
        freeV(d1, d2, h);
        return;
      }
      case 'inflate': {
        emitNode(n.ch, vx, vy, vz); b.f32x4(n.r); b.simd(0xe5);
        return;
      }
      case 'move': {
        const nx = takeV(), ny = takeV(), nz = takeV();
        b.get(vx); b.f32x4(n.dx); b.simd(0xe5); b.set(nx);
        b.get(vy); b.f32x4(n.dy); b.simd(0xe5); b.set(ny);
        b.get(vz); b.f32x4(n.dz); b.simd(0xe5); b.set(nz);
        emitNode(n.ch, nx, ny, nz);
        freeV(nx, ny, nz);
        return;
      }
      case 'rotY': {
        const nx = takeV(), nz = takeV();
        b.f32x4(n.c); b.get(vx); b.simd(0xe6); b.f32x4(n.s); b.get(vz); b.simd(0xe6); b.simd(0xe4); b.set(nx);
        b.f32x4(-n.s); b.get(vx); b.simd(0xe6); b.f32x4(n.c); b.get(vz); b.simd(0xe6); b.simd(0xe4); b.set(nz);
        emitNode(n.ch, nx, vy, nz);
        freeV(nx, nz);
        return;
      }
      case 'rotX': {
        const ny = takeV(), nz = takeV();
        b.f32x4(n.c); b.get(vy); b.simd(0xe6); b.f32x4(n.s); b.get(vz); b.simd(0xe6); b.simd(0xe5); b.set(ny);
        b.f32x4(n.s); b.get(vy); b.simd(0xe6); b.f32x4(n.c); b.get(vz); b.simd(0xe6); b.simd(0xe4); b.set(nz);
        emitNode(n.ch, vx, ny, nz);
        freeV(ny, nz);
        return;
      }
      case 'rotZ': {
        const nx = takeV(), ny = takeV();
        b.f32x4(n.c); b.get(vx); b.simd(0xe6); b.f32x4(n.s); b.get(vy); b.simd(0xe6); b.simd(0xe5); b.set(nx);
        b.f32x4(n.s); b.get(vx); b.simd(0xe6); b.f32x4(n.c); b.get(vy); b.simd(0xe6); b.simd(0xe4); b.set(ny);
        emitNode(n.ch, nx, ny, vz);
        freeV(nx, ny);
        return;
      }
      case 'scale': {
        const nx = takeV(), ny = takeV(), nz = takeV();
        b.get(vx); b.f32x4(1 / n.sx); b.simd(0xe6); b.set(nx);
        b.get(vy); b.f32x4(1 / n.sy); b.simd(0xe6); b.set(ny);
        b.get(vz); b.f32x4(1 / n.sz); b.simd(0xe6); b.set(nz);
        emitNode(n.ch, nx, ny, nz);
        b.f32x4(n.m); b.simd(0xe6);
        freeV(nx, ny, nz);
        return;
      }
      case 'squash': {
        const nx = takeV(), ny = takeV(), nz = takeV();
        b.get(vx); b.f32x4(1 / n.sx); b.simd(0xe6); b.set(nx);
        b.f32x4(n.y0); b.get(vy); b.f32x4(n.y0); b.simd(0xe5); b.f32x4(1 / n.sy); b.simd(0xe6); b.simd(0xe4); b.set(ny);
        b.get(vz); b.f32x4(1 / n.sx); b.simd(0xe6); b.set(nz);
        emitNode(n.ch, nx, ny, nz);
        b.f32x4(n.m); b.simd(0xe6);
        freeV(nx, ny, nz);
        return;
      }
      case 'folds': {
        const a = takeV(), t = takeV();
        emitNode(n.ch, vx, vy, vz); b.set(a);
        b.get(vx); b.f32x4(n.a[0] / n.spacing); b.simd(0xe6);
        b.get(vy); b.f32x4(n.a[1] / n.spacing); b.simd(0xe6); b.simd(0xe4);
        b.get(vz); b.f32x4(n.a[2] / n.spacing); b.simd(0xe6); b.simd(0xe4);
        b.get(vx); b.f32x4(2.5); b.simd(0xe6);
        b.get(vy); b.f32x4(2.5); b.simd(0xe6);
        b.get(vz); b.f32x4(2.5); b.simd(0xe6);
        b.i32((n.seed * 1442695041) | 0); b.call(fnIds.vnoise); b.f32x4(0.6); b.simd(0xe6); b.simd(0xe4);
        b.call(fnIds.cos2pi); b.f32x4(0.5); b.simd(0xe6); b.f32x4(0.5); b.simd(0xe4);
        b.tee(t); b.get(t); b.simd(0xe6); b.f32x4(n.depth); b.simd(0xe6);
        b.set(t); b.get(a); b.get(t); b.simd(0xe5);
        freeV(a, t);
        return;
      }
      case 'noise': {
        const a = takeV();
        emitNode(n.ch, vx, vy, vz); b.set(a);
        b.get(a);
        b.get(vx); b.f32x4(n.scale); b.simd(0xe6);
        b.get(vy); b.f32x4(n.scale); b.simd(0xe6);
        b.get(vz); b.f32x4(n.scale); b.simd(0xe6);
        b.i32((n.seed * 1442695041) | 0); b.call(fnIds.vnoise); b.f32x4(n.amount); b.simd(0xe6);
        b.simd(0xe5);
        freeV(a);
        return;
      }
      case 'handmade': {
        const out = takeV(), orig = takeV(), mask = takeV(), t = takeV(), e = takeV(), h = takeV();
        const cutLimit = n.amount * 4 + 0.02;
        emitNode(n.ch, vx, vy, vz); b.set(orig);
        b.get(orig); b.f32x4(cutLimit); b.simd(0x45); b.set(mask);
        b.get(orig); b.set(out);
        b.get(mask); b.simd(0x53);
        b.op(0x04); b.op(VOID);
          for (const c of n.cuts) {
            const ex = takeV(), ey = takeV(), ez = takeV();
            b.get(vx); b.f32x4(c.p[0]); b.simd(0xe5); b.set(ex);
            b.get(vy); b.f32x4(c.p[1]); b.simd(0xe5); b.set(ey);
            b.get(vz); b.f32x4(c.p[2]); b.simd(0xe5); b.set(ez);
            b.get(ex); b.f32x4(c.n[0]); b.simd(0xe6);
            b.get(ey); b.f32x4(c.n[1]); b.simd(0xe6); b.simd(0xe4);
            b.get(ez); b.f32x4(c.n[2]); b.simd(0xe6); b.simd(0xe4);
            b.f32x4(c.depth); b.simd(0xe4);
            b.get(ex); b.get(ex); b.simd(0xe6);
            b.get(ey); b.get(ey); b.simd(0xe6); b.simd(0xe4);
            b.get(ez); b.get(ez); b.simd(0xe6); b.simd(0xe4);
            b.simd(0xe3); b.f32x4(c.reach); b.simd(0xe5); b.f32x4(0); b.simd(0xe9); b.f32x4(1.2); b.simd(0xe6);
            b.simd(0xe5);
            b.get(out); b.f32x4(c.depth * 1.5); b.simd(0xe4); b.simd(0xe8); b.set(e);
            b.f32x4(c.k); b.get(out); b.get(e); b.simd(0xe5); b.simd(0xe0); b.simd(0xe5);
            b.f32x4(0); b.simd(0xe9); b.f32x4(1 / c.k); b.simd(0xe6); b.set(h);
            b.get(out); b.get(e); b.simd(0xe9);
            b.get(h); b.get(h); b.simd(0xe6); b.f32x4(c.k * 0.25); b.simd(0xe6); b.simd(0xe4);
            b.get(out);
            b.get(e); b.get(out); b.f32x4(c.k); b.simd(0xe5); b.simd(0x44);
            b.simd(0x52); b.set(out);
            freeV(ex, ey, ez);
          }
          b.get(out);
          b.get(vx); b.f32x4(n.s); b.simd(0xe6);
          b.get(vy); b.f32x4(n.s); b.simd(0xe6);
          b.get(vz); b.f32x4(n.s); b.simd(0xe6);
          b.i32((n.seed * 1442695041) | 0); b.call(fnIds.vnoise); b.f32x4(0.75); b.simd(0xe6);
          b.get(vx); b.f32x4(n.s * 2.3); b.simd(0xe6);
          b.get(vy); b.f32x4(n.s * 2.3); b.simd(0xe6);
          b.get(vz); b.f32x4(n.s * 2.3); b.simd(0xe6);
          b.i32(((n.seed + 9) * 1442695041) | 0); b.call(fnIds.vnoise); b.f32x4(0.25); b.simd(0xe6);
          b.simd(0xe4); b.f32x4(n.amount); b.simd(0xe6); b.simd(0xe4); b.set(out);
          const invDent = 1 / n.dentSize;
          for (const p of n.pres) {
            b.get(vx); b.f32x4(p[0]); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6);
            b.get(vy); b.f32x4(p[1]); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
            b.get(vz); b.f32x4(p[2]); b.simd(0xe5); b.tee(t); b.get(t); b.simd(0xe6); b.simd(0xe4);
            b.f32x4(invDent * invDent); b.simd(0xe6); b.set(e);
            b.f32x4(1); b.get(e); b.simd(0xe5); b.f32x4(0); b.simd(0xe9); b.tee(h); b.get(h); b.simd(0xe6);
            b.f32x4(n.amount * 1.6); b.simd(0xe6); b.get(out); b.simd(0xe4); b.set(out);
          }
          b.get(out); b.get(orig); b.get(mask); b.simd(0x52); b.set(out);
        b.op(0x0b);
        b.get(out);
        freeV(out, orig, mask, t, e, h);
        return;
      }
    }
  };

  emitNode(ast, 0, 1, 2);
  const [b0, b1, b2, b3, b4, b5] = bounds;
  b.f32x4(b0); b.get(0); b.simd(0xe5); b.simd(0xe9);
  b.get(0); b.f32x4(b3); b.simd(0xe5); b.simd(0xe9);
  b.f32x4(b1); b.get(1); b.simd(0xe5); b.simd(0xe9);
  b.get(1); b.f32x4(b4); b.simd(0xe5); b.simd(0xe9);
  b.f32x4(b2); b.get(2); b.simd(0xe5); b.simd(0xe9);
  b.get(2); b.f32x4(b5); b.simd(0xe5); b.simd(0xe9);
  return b;
}

// Compile ONLY the tiny per-piece evalSDF4 module (~200-800 B, ~0.04 ms).
function compileWasmSDF(ast, bounds) {
  if (!WASM_SIMD || wasmCompileBlocked) return null;
  if (!Array.isArray(bounds) || bounds.length !== 6 || !bounds.every((v) => typeof v === 'number' && Number.isFinite(Math.fround(v)))) return null;
  const info = inspectAst(ast);
  if (!info) return null;
  const { coilMap, words: coilWords } = packCoils(info.coils);

  const types = [];
  const imports = [];
  const fnIds = {};
  let impCount = 0;
  const addImport = (name, params, results) => {
    const ti = types.length;
    types.push([0x60, ...uleb(params.length), ...params, ...uleb(results.length), ...results]);
    imports.push([...str('h'), ...str(name), 0x00, ...uleb(ti)]);
    return impCount++;
  };
  if (info.needNoise) fnIds.vnoise = addImport('vnoise', [V128, V128, V128, I32], [V128]);
  if (info.needAtan2) fnIds.atan2 = addImport('atan2', [V128, V128], [V128]);
  if (info.needCos) fnIds.cos2pi = addImport('cos2pi', [V128], [V128]);
  if (info.needCoil) fnIds.coil = addImport('coil', [V128, V128, V128, I32, I32], [V128]);

  const evalTypeIdx = types.length;
  types.push([0x60, 4, V128, V128, V128, I32, 1, V128]);
  const evalFn = buildEvalSdfFn(ast, bounds, fnIds, coilMap);

  const typeSec = sec(1, [...uleb(types.length), ...types.flat()]);
  const impSec = imports.length ? sec(2, [...uleb(imports.length), ...imports.flat()]) : [];
  const fnSec = sec(3, [1, ...uleb(evalTypeIdx)]);
  const expSec = sec(7, [1, ...str('eval'), 0x00, ...uleb(impCount)]);
  const codeSec = sec(10, [1, ...evalFn.finish()]);

  const bytes = new Uint8Array([0x00, 0x61, 0x73, 0x6d, 0x01, 0x00, 0x00, 0x00, ...typeSec, ...impSec, ...fnSec, ...expSec, ...codeSec]);
  try {
    return { module: new WebAssembly.Module(bytes), coilWords };
  } catch {
    return null;
  }
}

function writeCoilData(memBuf, dataPtr, coilWords) {
  if (!coilWords || !coilWords.length) return;
  const dst = new Uint32Array(memBuf, dataPtr, coilWords.length);
  dst.set(coilWords);
  let wp = 0;
  while (wp < coilWords.length) {
    const firstSegOff = coilWords[wp + 5];
    const runCount = ((firstSegOff - wp * 4) / 4) / 6;
    let maxSegEnd = firstSegOff;
    for (let r = 0; r < runCount; r++) {
      const rp = wp + r * 6;
      const segCount = coilWords[rp + 4];
      const segOff = coilWords[rp + 5];
      dst[rp + 5] = dataPtr + segOff;
      const end = segOff + segCount * 52;
      if (end > maxSegEnd) maxSegEnd = end;
    }
    wp = maxSegEnd / 4;
  }
}

const align16 = (n) => Math.ceil(n / 16) * 16;
const LOCAL_MAX_BYTES = 0x7fff0000;
const SHARED_MAX_BYTES = WASM_MAX_PAGES * 65536;

// Mark 4x4x4 coarse blocks that straddle or lie within `far` of the surface.
function markActiveBlocks(coarse, activeSlab, activeRow, activeBlock, cx, cy, bx, by, bz, far) {
  const cxy = cx * cy;
  activeSlab.fill(0);
  activeRow.fill(0);
  activeBlock.fill(0);
  for (let bk = 0; bk < bz; bk++) {
    const ck = bk * cxy;
    let slabOn = 0;
    for (let bj = 0; bj < by; bj++) {
      const cj = ck + bj * cx;
      let rowOn = 0;
      for (let bi = 0; bi < bx; bi++) {
        const p = cj + bi;
        const v0 = coarse[p], v1 = coarse[p + 1], v2 = coarse[p + cx], v3 = coarse[p + cx + 1];
        const v4 = coarse[p + cxy], v5 = coarse[p + cxy + 1], v6 = coarse[p + cxy + cx], v7 = coarse[p + cxy + cx + 1];
        const near = Math.abs(v0) <= far || Math.abs(v1) <= far || Math.abs(v2) <= far || Math.abs(v3) <= far
          || Math.abs(v4) <= far || Math.abs(v5) <= far || Math.abs(v6) <= far || Math.abs(v7) <= far;
        const neg = (v0 < 0) | ((v1 < 0) << 1) | ((v2 < 0) << 2) | ((v3 < 0) << 3) | ((v4 < 0) << 4) | ((v5 < 0) << 5) | ((v6 < 0) << 6) | ((v7 < 0) << 7);
        if (near || (neg !== 0 && neg !== 255)) { activeBlock[bi + bx * (bj + by * bk)] = 1; rowOn = 1; slabOn = 1; }
      }
      if (rowOn) activeRow[bj + by * bk] = 1;
    }
    if (slabOn) activeSlab[bk] = 1;
  }
}

function ensureMemBytes(mem, bytes, maxBytes = LOCAL_MAX_BYTES) {
  if (!(bytes >= 0 && bytes <= maxBytes)) return false;
  const cur = mem.buffer.byteLength;
  if (bytes <= cur) return true;
  const needPages = Math.ceil((bytes - cur) / 65536);
  try { mem.grow(needPages); return true; } catch { return false; }
}

// Fixed reserved vid region (up to 3.1M cells) initialized once to -1 and sparsely cleared per piece.
// Bytes [0..127] hold two 64-byte double-buffered parallel control blocks (ctrlSlot 0 and 1).
const VID_FIXED_PTR = 128;
const VID_FIXED_MAX = 3100000;
const VID_FIXED_END = align16(VID_FIXED_PTR + VID_FIXED_MAX * 4);

function initVidRegion(ctx, needCells, maxBytes = LOCAL_MAX_BYTES) {
  if (needCells > VID_FIXED_MAX) return false;
  if (ctx.vidReady >= needCells) return true;
  const endBytes = align16(VID_FIXED_PTR + needCells * 4);
  if (!ensureMemBytes(ctx.mem, endBytes, maxBytes)) return false;
  const view = new Int32Array(ctx.mem.buffer, VID_FIXED_PTR + ctx.vidReady * 4, needCells - ctx.vidReady);
  view.fill(-1);
  ctx.vidReady = needCells;
  return true;
}

// Single-threaded WASM SIMD128 context (used for small pieces and browsers without SharedArrayBuffer).
let localCtx = null;
function getLocalWasmCtx() {
  if (localCtx !== null) return localCtx;
  const kMod = getKernelModule(false);
  if (!kMod) return (localCtx = false);
  try {
    const mem = new WebAssembly.Memory({ initial: 32 }); // 2 MiB initial, grows on demand
    const tbl = new WebAssembly.Table({ initial: 1, element: 'anyfunc' });
    const kInst = new WebAssembly.Instance(kMod, { env: { mem, tbl } });
    return (localCtx = { mem, tbl, K: kInst.exports, vidReady: 0 });
  } catch {
    return (localCtx = false);
  }
}

// Persistent shared-memory WASM SIMD128 Node worker pool (up to 7 extra workers = 8 P-cores total).
let wasmPool = null;
export function killWasmPool(p = wasmPool, permanent = false) {
  if (!p) return;
  if (p.idleTimer) { clearTimeout(p.idleTimer); p.idleTimer = null; }
  p.broken = true;
  try { Atomics.store(p.ready, 1, 1); } catch {}
  for (const w of p.workers) { try { w.terminate(); } catch {} }
  if (wasmPool === p) wasmPool = permanent ? false : null;
}

function getWasmPool() {
  if (typeof process !== 'undefined' && process.env?.CLAY_SCULPT_WASM === '0') return false;
  if (wasmPool !== null) return wasmPool;
  if (!WASM_SIMD || wasmCompileBlocked) return (wasmPool = false);
  const builtin = typeof process !== 'undefined' && process.versions?.node ? process.getBuiltinModule?.bind(process) : null;
  if (!builtin) return (wasmPool = false);
  if (!hasSharedWasmMem()) return (wasmPool = false);
  const wt = builtin('node:worker_threads'), os = builtin('node:os');
  if (!wt || !wt.isMainThread) return (wasmPool = false);
  try { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 1, 0); } catch { return (wasmPool = false); }
  const envRaw = process.env.CLAY_SCULPT_THREADS;
  const envCap = envRaw != null && envRaw !== '' ? Number(envRaw) : NaN;
  // Cap default at 7 extra workers (8 total threads) to stay on performance cores on hybrid CPUs (e.g. M1/M2/M3).
  const maxExtra = Number.isInteger(envCap) && envCap >= 0 ? Math.max(0, envCap - 1) : 7;
  const count = Math.min(Math.max(0, (os?.availableParallelism?.() ?? 4) - 1), maxExtra);
  if (count === 0) return false;
  const kMod = getKernelModule(true);
  if (!kMod) return (wasmPool = false);

  let mem, tbl, kInst;
  try {
    mem = new WebAssembly.Memory({ initial: 1024, maximum: WASM_MAX_PAGES, shared: true }); // 64 MiB virtual
    tbl = new WebAssembly.Table({ initial: 1, element: 'anyfunc' });
    kInst = new WebAssembly.Instance(kMod, { env: { mem, tbl } });
  } catch {
    return (wasmPool = false);
  }

  const readyBuf = new SharedArrayBuffer(8), ready = new Int32Array(readyBuf);
  const workerSrc = `
const { parentPort, workerData } = process.getBuiltinModule('node:worker_threads');
const ready = new Int32Array(workerData.readyBuf);
const mem = workerData.mem;
const tbl = new WebAssembly.Table({ initial: 1, element: 'anyfunc' });
let K;
try {
  K = new WebAssembly.Instance(workerData.kMod, { env: { mem, tbl } }).exports;
} catch {
  Atomics.store(ready, 1, 1);
  process.exit(1);
}
parentPort.on('message', (j) => {
  const ctrl = new Int32Array(mem.buffer, j.ctrlPtr, 16);
  const waitPhase = (p) => {
    let cur;
    while ((cur = Atomics.load(ctrl, 0)) < p) {
      if (Atomics.load(ctrl, 11) || Atomics.load(ready, 1)) return false;
      Atomics.wait(ctrl, 0, cur, 50);
    }
    return !Atomics.load(ctrl, 11) && !Atomics.load(ready, 1);
  };
  const finishPhase = (slot) => { if (Atomics.add(ctrl, slot, 1) + 1 === j.totalWorkers) Atomics.notify(ctrl, slot); };
  try {
    const pInst = new WebAssembly.Instance(j.sdfMod, { h: K });
    tbl.set(0, pInst.exports.eval);
    const activeSlab = new Uint8Array(mem.buffer, j.activeSlabPtr, j.bz);
    const slabMeta = new Int32Array(mem.buffer, j.slabMetaPtr, (j.nz - 1) * 3);
    const cxy = j.cx * j.cy, nxy = j.nx * j.ny;
    // Phase 1: Coarse
    for (;;) {
      if (Atomics.load(ctrl, 11)) return;
      const k = Atomics.add(ctrl, 1, 1); if (k >= j.cz) break;
      K.coarseSlab(j.x0, j.y0, j.z0 + k * 4 * j.cell, 4 * j.cell, j.cx, j.cy, j.coarsePtr + k * cxy * 4, j.dataPtr);
    }
    finishPhase(2); if (!waitPhase(2)) return;
    // Phase 2: Fine (skipping completely inactive slabs)
    for (;;) {
      if (Atomics.load(ctrl, 11)) return;
      const k = Atomics.add(ctrl, 3, 1); if (k >= j.nz) break;
      const bk = k >> 2;
      if (bk < j.bz && !activeSlab[bk] && (bk === 0 || !activeSlab[bk - 1])) continue;
      const kC = Math.round(k / 4) * cxy;
      K.fineSlab(j.x0, j.y0, j.z0 + k * j.cell, j.cell, j.nx, j.ny, j.far, j.coarsePtr + kC * 4, j.fieldPtr + k * nxy * 4, j.njPtr, j.dataPtr);
    }
    finishPhase(4); if (!waitPhase(3)) return;
    // Phase 3: Surface Nets vertices + 4-tap tetrahedral normals + Newton
    let wLen = 0;
    for (;;) {
      if (Atomics.load(ctrl, 11) || Atomics.load(ctrl, 9)) break;
      const k = Atomics.add(ctrl, 5, 1); if (k >= j.nz - 1) break;
      if (!activeSlab[k >> 2]) { slabMeta[k * 3 + 2] = 0; continue; }
      const next = K.vertsSlab(j.x0, j.y0, j.z0, j.cell, j.nx, j.ny, k, j.bx, j.by, j.fieldPtr, j.activeRowPtr, j.activeBlockPtr, j.wPosPtr, j.wNrmPtr, j.wCellPtr, wLen, j.wCap, j.dataPtr);
      if (next < 0) { Atomics.store(ctrl, 9, 1); break; }
      slabMeta[k * 3] = j.wid; slabMeta[k * 3 + 1] = wLen; slabMeta[k * 3 + 2] = next - wLen;
      wLen = next;
    }
    finishPhase(6);
    if (j.ao > 0) {
      if (!waitPhase(4)) return;
      if (!Atomics.load(ctrl, 9)) {
        const totalV = Atomics.load(ctrl, 10);
        const chunk = 512;
        for (;;) {
          if (Atomics.load(ctrl, 11)) return;
          const s = Atomics.add(ctrl, 7, chunk); if (s >= totalV) break;
          const end = s + chunk < totalV ? s + chunk : totalV;
          K.occRange(j.posPtr, j.nrmPtr, j.colPtr, s, end, j.ao, j.aoReach, j.hasFloor, j.floorY, j.dataPtr);
        }
      }
      finishPhase(8);
    }
  } catch {
    Atomics.store(ctrl, 11, 1);
    for (const s of [0, 2, 4, 6, 8]) Atomics.notify(ctrl, s);
  }
});
parentPort.on('messageerror', () => { Atomics.store(ready, 1, 1); process.exit(1); });
Atomics.add(ready, 0, 1);
`;
  const workers = [];
  const poolObj = { workers, ready, mem, tbl, K: kInst.exports, broken: false, busy: false, idleTimer: null, keepAlive: false, vidReady: 0, ctrlSlot: 0 };
  try {
    for (let i = 0; i < count; i++) {
      const w = new wt.Worker(workerSrc, { eval: true, workerData: { readyBuf, mem, kMod } });
      w.on('error', () => killWasmPool(poolObj, true));
      w.on('exit', () => { if (!poolObj.broken) killWasmPool(poolObj, true); });
      w.unref();
      workers.push(w);
    }
  } catch {
    killWasmPool(poolObj, true);
    return (wasmPool = false);
  }
  return (wasmPool = poolObj);
}

// Spawn WASM worker pool early (e.g. before createGL()) so the ~20 ms worker startup overlaps GL init.
export function prewarmWasmPool({ keepAlive = false } = {}) {
  const p = getWasmPool();
  if (p && !p.broken) {
    if (keepAlive) {
      p.keepAlive = true;
      if (p.idleTimer) { clearTimeout(p.idleTimer); p.idleTimer = null; }
    } else if (!p.keepAlive && !p.busy && !p.idleTimer && wasmPool === p) {
      p.idleTimer = setTimeout(() => { if (!p.busy && !p.keepAlive && wasmPool === p) killWasmPool(p, false); }, 1500);
      p.idleTimer.unref?.();
    }
    return true;
  }
  return false;
}

// Execute full Surface Nets sculpt in WASM SIMD128 (parallel when >= 70k cells & pool available, else single-threaded).
// Returns { posArr, nrmArr, colArr, idxArr } (all standalone non-shared TypedArrays) or null to fall back to JS.
export function carveWasm(ast, bounds, { x0, y0, z0, cell, nx, ny, nz, cx, cy, cz, far, ao, aoReach, floor }) {
  if (!WASM_SIMD || wasmCompileBlocked) return null;
  if (typeof process !== 'undefined' && process.env?.CLAY_SCULPT_WASM === '0') return null;
  const totalCells = nx * ny * nz;
  // Check pool / local context availability before compiling per-piece WASM so CSP-blocked environments exit in O(1).
  const pool = totalCells >= 70000 ? getWasmPool() : false;
  const canParallel = Boolean(pool && !pool.broken && !pool.busy);
  const preCtx = canParallel ? null : getLocalWasmCtx();
  if (!canParallel && !preCtx) return null;

  const compiled = compileWasmSDF(ast, bounds);
  if (!compiled) return null;
  const { module: sdfMod, coilWords } = compiled;
  const bx = cx - 1, by = cy - 1, bz = cz - 1;
  const mx = nx - 1, cxy = cx * cy, nxy = nx * ny;
  const hasFloor = floor != null ? 1 : 0;
  const floorY = floor ?? 0;
  const vidCells = mx * (ny - 1) * (nz - 1);

  if (canParallel) {
    if (pool.idleTimer) { clearTimeout(pool.idleTimer); pool.idleTimer = null; }
    pool.busy = true;
    const { workers, ready, mem, tbl, K } = pool;
    const totalWorkers = workers.length + 1;
    let ctrl = null, dispatched = false;
    const abortParallel = () => {
      if (ctrl) { Atomics.store(ctrl, 11, 1); for (const s of [0, 2, 4, 6, 8]) Atomics.notify(ctrl, s); }
      killWasmPool(pool, true);
    };
    const waitDone = (slot, progressSlot) => {
      if (Atomics.add(ctrl, slot, 1) + 1 >= totalWorkers) return !Atomics.load(ctrl, 11) && !Atomics.load(ready, 1);
      let lastProg = Atomics.load(ctrl, progressSlot), lastDone = Atomics.load(ctrl, slot), stallSince = performance.now();
      for (;;) {
        const cur = Atomics.load(ctrl, slot);
        if (cur >= totalWorkers) return !Atomics.load(ctrl, 11) && !Atomics.load(ready, 1);
        if (Atomics.load(ctrl, 11) || Atomics.load(ready, 1)) return false;
        const prog = Atomics.load(ctrl, progressSlot);
        if (prog !== lastProg || cur !== lastDone) { lastProg = prog; lastDone = cur; stallSince = performance.now(); }
        else if (performance.now() - stallSince > (Atomics.load(ready, 0) < workers.length ? 2000 : 15000)) return false;
        Atomics.wait(ctrl, slot, cur, 50);
      }
    };
    try {
      const pInst = new WebAssembly.Instance(sdfMod, { h: K });
      tbl.set(0, pInst.exports.eval);
      const surfEst = nx * ny + ny * nz + nx * nz;
      const wCap = Math.min(Math.max(8192, Math.ceil((surfEst * 2.5) / totalWorkers) + 16384), 262144);
      const maxTotalV = Math.min(wCap * totalWorkers, totalCells);

      const useFixedVid = initVidRegion(pool, vidCells, SHARED_MAX_BYTES);
      if (!useFixedVid) pool.vidReady = 0;
      const ctrlPtr = pool.ctrlSlot * 64;
      pool.ctrlSlot ^= 1;
      let off = useFixedVid ? VID_FIXED_END : VID_FIXED_PTR;
      const dataPtr = off; off = align16(off + (coilWords ? coilWords.byteLength : 16));
      const coarsePtr = off; off = align16(off + cx * cy * cz * 4);
      const fieldPtr = off; off = align16(off + totalCells * 4);
      const njPtr = off; off = align16(off + ny * 4);
      const activeSlabPtr = off; off = align16(off + bz);
      const activeRowPtr = off; off = align16(off + by * bz);
      const activeBlockPtr = off; off = align16(off + bx * by * bz);
      const slabMetaPtr = off; off = align16(off + (nz - 1) * 3 * 4);
      const wPosPtrs = [], wNrmPtrs = [], wCellPtrs = [];
      for (let w = 0; w < totalWorkers; w++) {
        wPosPtrs.push(off); off = align16(off + wCap * 12);
        wNrmPtrs.push(off); off = align16(off + wCap * 12);
        wCellPtrs.push(off); off = align16(off + wCap * 4);
      }
      const posPtr = off; off = align16(off + maxTotalV * 12);
      const nrmPtr = off; off = align16(off + maxTotalV * 12);
      const colPtr = off; off = align16(off + (ao > 0 ? maxTotalV * 12 : 16));
      const activeCellsPtr = off; off = align16(off + maxTotalV * 4);
      const vidPtr = useFixedVid ? VID_FIXED_PTR : off;
      if (!useFixedVid) off = align16(off + vidCells * 4);
      const idxBaseOff = off;

      if (!ensureMemBytes(mem, idxBaseOff + 64, SHARED_MAX_BYTES)) throw 0;
      const buf = mem.buffer;
      ctrl = new Int32Array(buf, ctrlPtr, 16);
      for (let i = 0; i < 16; i++) Atomics.store(ctrl, i, 0);
      writeCoilData(buf, dataPtr, coilWords);
      const nj = new Int32Array(buf, njPtr, ny);
      for (let j = 0; j < ny; j++) nj[j] = Math.round(j / 4) * cx;

      Atomics.store(ctrl, 0, 1);
      dispatched = true;
      for (let w = 0; w < workers.length; w++) {
        workers[w].postMessage({
          sdfMod, ctrlPtr, dataPtr, coarsePtr, fieldPtr, njPtr, activeSlabPtr, activeRowPtr, activeBlockPtr, slabMetaPtr,
          wPosPtr: wPosPtrs[w + 1], wNrmPtr: wNrmPtrs[w + 1], wCellPtr: wCellPtrs[w + 1], wCap,
          posPtr, nrmPtr, colPtr,
          x0, y0, z0, cell, nx, ny, nz, cx, cy, cz, bx, by, bz, far,
          wid: w + 1, totalWorkers, ao, aoReach, hasFloor, floorY,
        });
      }

      for (;;) {
        if (Atomics.load(ctrl, 11)) break;
        const k = Atomics.add(ctrl, 1, 1); if (k >= cz) break;
        K.coarseSlab(x0, y0, z0 + k * 4 * cell, 4 * cell, cx, cy, coarsePtr + k * cxy * 4, dataPtr);
      }
      if (!waitDone(2, 1)) throw 0;

      const coarse = new Float32Array(buf, coarsePtr, cx * cy * cz);
      const activeSlab = new Uint8Array(buf, activeSlabPtr, bz);
      const activeRow = new Uint8Array(buf, activeRowPtr, by * bz);
      const activeBlock = new Uint8Array(buf, activeBlockPtr, bx * by * bz);
      markActiveBlocks(coarse, activeSlab, activeRow, activeBlock, cx, cy, bx, by, bz, far);

      Atomics.store(ctrl, 0, 2); Atomics.notify(ctrl, 0);
      for (;;) {
        if (Atomics.load(ctrl, 11)) break;
        const k = Atomics.add(ctrl, 3, 1); if (k >= nz) break;
        const bk = k >> 2;
        if (bk < bz && !activeSlab[bk] && (bk === 0 || !activeSlab[bk - 1])) continue;
        const kC = Math.round(k / 4) * cxy;
        K.fineSlab(x0, y0, z0 + k * cell, cell, nx, ny, far, coarsePtr + kC * 4, fieldPtr + k * nxy * 4, njPtr, dataPtr);
      }
      if (!waitDone(4, 3)) throw 0;

      Atomics.store(ctrl, 0, 3); Atomics.notify(ctrl, 0);
      const slabMeta = new Int32Array(buf, slabMetaPtr, (nz - 1) * 3);
      let wLen = 0;
      for (;;) {
        if (Atomics.load(ctrl, 11) || Atomics.load(ctrl, 9)) break;
        const k = Atomics.add(ctrl, 5, 1); if (k >= nz - 1) break;
        if (!activeSlab[k >> 2]) { slabMeta[k * 3 + 2] = 0; continue; }
        const next = K.vertsSlab(x0, y0, z0, cell, nx, ny, k, bx, by, fieldPtr, activeRowPtr, activeBlockPtr, wPosPtrs[0], wNrmPtrs[0], wCellPtrs[0], wLen, wCap, dataPtr);
        if (next < 0) { Atomics.store(ctrl, 9, 1); break; }
        slabMeta[k * 3] = 0; slabMeta[k * 3 + 1] = wLen; slabMeta[k * 3 + 2] = next - wLen;
        wLen = next;
      }
      if (!waitDone(6, 5)) throw 0;

      const overflow = Atomics.load(ctrl, 9) !== 0;
      let totalV = 0;
      if (!overflow) for (let k = 0; k < nz - 1; k++) totalV += slabMeta[k * 3 + 2];
      if (overflow || totalV > maxTotalV) {
        if (ao > 0) { Atomics.store(ctrl, 9, 1); Atomics.store(ctrl, 0, 4); Atomics.notify(ctrl, 0); if (!waitDone(8, 7)) throw 0; }
        dispatched = false;
      } else {
        let vidClean = true;
        try {
          if (useFixedVid) vidClean = false;
          const vid = new Int32Array(buf, vidPtr, vidCells);
          if (!useFixedVid) vid.fill(-1);
          const posOut = new Float32Array(buf, posPtr, totalV * 3);
          const nrmOut = new Float32Array(buf, nrmPtr, totalV * 3);
          const activeCells = new Int32Array(buf, activeCellsPtr, totalV);
          const wPosViews = wPosPtrs.map((p) => new Float32Array(buf, p, wCap * 3));
          const wNrmViews = wNrmPtrs.map((p) => new Float32Array(buf, p, wCap * 3));
          const wCellViews = wCellPtrs.map((p) => new Int32Array(buf, p, wCap));
          let dst = 0;
          for (let k = 0; k < nz - 1; k++) {
            const cnt = slabMeta[k * 3 + 2];
            if (!cnt) continue;
            const wid = slabMeta[k * 3], st = slabMeta[k * 3 + 1];
            posOut.set(wPosViews[wid].subarray(st * 3, (st + cnt) * 3), dst * 3);
            nrmOut.set(wNrmViews[wid].subarray(st * 3, (st + cnt) * 3), dst * 3);
            const cells = wCellViews[wid];
            for (let m = 0; m < cnt; m++) {
              const cId = cells[st + m];
              vid[cId] = dst + m;
              activeCells[dst + m] = cId;
            }
            dst += cnt;
          }
          let colArr = null;
          if (ao > 0) {
            Atomics.store(ctrl, 10, totalV);
            Atomics.store(ctrl, 0, 4); Atomics.notify(ctrl, 0);
            const chunk = 512;
            for (;;) {
              if (Atomics.load(ctrl, 11)) break;
              const s = Atomics.add(ctrl, 7, chunk); if (s >= totalV) break;
              const end = s + chunk < totalV ? s + chunk : totalV;
              K.occRange(posPtr, nrmPtr, colPtr, s, end, ao, aoReach, hasFloor, floorY, dataPtr);
            }
            if (!waitDone(8, 7)) throw 0;
            dispatched = false;
            colArr = new Float32Array(totalV * 3);
            colArr.set(new Float32Array(buf, colPtr, totalV * 3));
          } else {
            dispatched = false;
          }
          const idxNeed = idxBaseOff + Math.max(16, totalV * 18 * 4);
          if (!ensureMemBytes(mem, idxNeed, SHARED_MAX_BYTES)) throw 0;
          const idxCount = K.emitQuads(fieldPtr, vidPtr, activeCellsPtr, totalV, nx, ny, idxBaseOff);
          const curBuf = mem.buffer;
          if (useFixedVid) {
            const curVid = new Int32Array(curBuf, vidPtr, vidCells);
            const curCells = new Int32Array(curBuf, activeCellsPtr, totalV);
            for (let m = 0; m < totalV; m++) curVid[curCells[m]] = -1;
            vidClean = true;
          }
          const posArr = new Float32Array(totalV * 3); posArr.set(new Float32Array(curBuf, posPtr, totalV * 3));
          const nrmArr = new Float32Array(totalV * 3); nrmArr.set(new Float32Array(curBuf, nrmPtr, totalV * 3));
          const idxArr = totalV <= 65535 ? new Uint16Array(idxCount) : new Uint32Array(idxCount);
          idxArr.set(new Uint32Array(curBuf, idxBaseOff, idxCount));
          return { posArr, nrmArr, colArr, idxArr };
        } finally {
          if (!vidClean) pool.vidReady = 0;
        }
      }
    } catch {
      if (dispatched) abortParallel();
    } finally {
      pool.busy = false;
      if (!pool.broken && !pool.keepAlive && wasmPool === pool) {
        pool.idleTimer = setTimeout(() => { if (!pool.busy && !pool.keepAlive && wasmPool === pool) killWasmPool(pool, false); }, 1500);
        pool.idleTimer.unref?.();
      }
    }
  }

  // Single-threaded WASM SIMD128 path (small pieces, browsers without SharedArrayBuffer, or parallel overflow).
  const ctx = preCtx || getLocalWasmCtx();
  if (!ctx) return null;
  const { mem, tbl, K } = ctx;
  try {
    const pInst = new WebAssembly.Instance(sdfMod, { h: K });
    tbl.set(0, pInst.exports.eval);
    const surfEst = nx * ny + ny * nz + nx * nz;
    let cap = Math.min(Math.max(8192, Math.ceil(surfEst * 2.5) + 16384), totalCells);

    // Avoid committing the 12.4 MiB fixed vid hole for small single-threaded pieces (< 131k cells) unless already allocated.
    const useFixedVid = (ctx.vidReady >= vidCells || vidCells >= 131072) && initVidRegion(ctx, vidCells, LOCAL_MAX_BYTES);
    if (!useFixedVid) ctx.vidReady = 0;
    let off = useFixedVid ? VID_FIXED_END : VID_FIXED_PTR;
    const dataPtr = off; off = align16(off + (coilWords ? coilWords.byteLength : 16));
    const coarsePtr = off; off = align16(off + cx * cy * cz * 4);
    const fieldPtr = off; off = align16(off + totalCells * 4);
    const njPtr = off; off = align16(off + ny * 4);
    const activeSlabPtr = off; off = align16(off + bz);
    const activeRowPtr = off; off = align16(off + by * bz);
    const activeBlockPtr = off; off = align16(off + bx * by * bz);
    const dynBase = off;

    const layoutDyn = (c) => {
      let o = dynBase;
      const pPtr = o; o = align16(o + c * 12);
      const nPtr = o; o = align16(o + c * 12);
      const colP = o; o = align16(o + (ao > 0 ? c * 12 : 16));
      const cPtr = o; o = align16(o + c * 4);
      const vPtr = useFixedVid ? VID_FIXED_PTR : o;
      if (!useFixedVid) o = align16(o + vidCells * 4);
      return { pPtr, nPtr, colP, cPtr, vPtr, endOff: o };
    };
    let dyn = layoutDyn(cap);
    if (!ensureMemBytes(mem, dyn.endOff + 64)) return null;
    writeCoilData(mem.buffer, dataPtr, coilWords);
    const nj = new Int32Array(mem.buffer, njPtr, ny);
    for (let j = 0; j < ny; j++) nj[j] = Math.round(j / 4) * cx;

    for (let k = 0; k < cz; k++) K.coarseSlab(x0, y0, z0 + k * 4 * cell, 4 * cell, cx, cy, coarsePtr + k * cxy * 4, dataPtr);
    const coarse = new Float32Array(mem.buffer, coarsePtr, cx * cy * cz);
    let activeSlab = new Uint8Array(mem.buffer, activeSlabPtr, bz);
    const activeRow = new Uint8Array(mem.buffer, activeRowPtr, by * bz);
    const activeBlock = new Uint8Array(mem.buffer, activeBlockPtr, bx * by * bz);
    markActiveBlocks(coarse, activeSlab, activeRow, activeBlock, cx, cy, bx, by, bz, far);

    for (let k = 0; k < nz; k++) {
      const bk = k >> 2;
      if (bk < bz && !activeSlab[bk] && (bk === 0 || !activeSlab[bk - 1])) continue;
      const kC = Math.round(k / 4) * cxy;
      K.fineSlab(x0, y0, z0 + k * cell, cell, nx, ny, far, coarsePtr + kC * 4, fieldPtr + k * nxy * 4, njPtr, dataPtr);
    }

    let wLen = 0;
    for (;;) {
      wLen = 0;
      let overflow = false;
      for (let k = 0; k < nz - 1; k++) {
        if (!activeSlab[k >> 2]) continue;
        const next = K.vertsSlab(x0, y0, z0, cell, nx, ny, k, bx, by, fieldPtr, activeRowPtr, activeBlockPtr, dyn.pPtr, dyn.nPtr, dyn.cPtr, wLen, cap, dataPtr);
        if (next < 0) { overflow = true; break; }
        wLen = next;
      }
      if (!overflow) break;
      if (cap >= totalCells) return null;
      cap = Math.min(totalCells, cap * 2);
      dyn = layoutDyn(cap);
      if (!ensureMemBytes(mem, dyn.endOff + 64)) return null;
      // Non-shared WebAssembly.Memory.grow() detaches prior ArrayBuffer views.
      activeSlab = new Uint8Array(mem.buffer, activeSlabPtr, bz);
    }

    const colArr = ao > 0 ? new Float32Array(wLen * 3) : null;
    if (ao > 0 && wLen > 0) {
      K.occRange(dyn.pPtr, dyn.nPtr, dyn.colP, 0, wLen, ao, aoReach, hasFloor, floorY, dataPtr);
      colArr.set(new Float32Array(mem.buffer, dyn.colP, wLen * 3));
    }
    const idxPtr = dyn.endOff;
    if (!ensureMemBytes(mem, idxPtr + Math.max(16, wLen * 18 * 4))) return null;
    let vidClean = true;
    try {
      if (useFixedVid) vidClean = false;
      const vid = new Int32Array(mem.buffer, dyn.vPtr, vidCells);
      if (!useFixedVid) vid.fill(-1);
      const cells = new Int32Array(mem.buffer, dyn.cPtr, wLen);
      for (let m = 0; m < wLen; m++) vid[cells[m]] = m;
      const idxCount = K.emitQuads(fieldPtr, dyn.vPtr, dyn.cPtr, wLen, nx, ny, idxPtr);
      if (useFixedVid) {
        for (let m = 0; m < wLen; m++) vid[cells[m]] = -1;
        vidClean = true;
      }
      const curBuf = mem.buffer;
      const posArr = new Float32Array(wLen * 3); posArr.set(new Float32Array(curBuf, dyn.pPtr, wLen * 3));
      const nrmArr = new Float32Array(wLen * 3); nrmArr.set(new Float32Array(curBuf, dyn.nPtr, wLen * 3));
      const idxArr = wLen <= 65535 ? new Uint16Array(idxCount) : new Uint32Array(idxCount);
      idxArr.set(new Uint32Array(curBuf, idxPtr, idxCount));
      return { posArr, nrmArr, colArr, idxArr };
    } finally {
      if (!vidClean) ctx.vidReady = 0;
    }
  } catch {
    return null;
  }
}
