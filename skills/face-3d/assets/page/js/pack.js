// Loads the data pack: from the page itself (single file) or from the folder data/ beside it.
import * as THREE from 'three';

const KIND = { f32: Float32Array, u32: Uint32Array, u16: Uint16Array, i16: Int16Array, u8: Uint8Array };

const count = a => a.shape.reduce((x, y) => x * y, 1);

/** content of an element of the single file: base64, and for the big files squeezed with deflate */
async function inside(el) {
  const s = atob(el.textContent.trim()), a = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i);
  const squeezed = el.hasAttribute('data-z');
  el.remove();                                                    // the text is not needed twice in memory
  if (!squeezed) return a.buffer;
  if (!window.DecompressionStream) throw new Error('This browser is too old. It needs Safari 16.4, Chrome 103 or Firefox 113, or newer.');
  return new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer();
}

/** back to the plain buffer: deliver.py stores first all lowest bytes, then the next ones, and whole numbers as difference to the
 *  point before */
function unfold(J, key, squeezed) {
  const from = new Uint8Array(squeezed), out = new ArrayBuffer(J.buffers[key].bytes);
  let at = 0;
  for (const a of Object.values(J.arrays)) {
    if (a.buf !== key) continue;
    const Kind = KIND[a.type], n = count(a), w = Kind.BYTES_PER_ELEMENT, to = new Uint8Array(out, a.off, n * w);
    for (let b = 0; b < w; b++) {
      for (let i = 0; i < n; i++) to[i * w + b] = from[at++];
    }
    if (a.type === 'u8' || a.type === 'f32') continue;
    const x = new Kind(out, a.off, n), row = a.shape.length > 1 ? a.shape.at(-1) : 1;
    for (let i = row; i < n; i++) x[i] += x[i - row];
  }
  return out;
}

/** bytes of one file of the pack; `tell` hears how many bytes have arrived */
async function bytes(name, tell) {
  const el = document.getElementById('d:' + name);
  if (el) return inside(el);
  const r = await fetch('data/' + name);
  if (!r.ok) throw new Error(`data/${name} is missing (${r.status})`);
  if (!r.body) return r.arrayBuffer();
  const parts = [], reader = r.body.getReader();
  let n = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    parts.push(value);
    n += value.length;
    tell(value.length);
  }
  const out = new Uint8Array(n);
  parts.reduce((at, p) => (out.set(p, at), at + p.length), 0);
  return out.buffer;
}

/** picture as a texture; every browser decodes it the same way (upright, colours untouched) */
async function texture(name, info, limit, tell) {
  const el = document.getElementById('d:' + info.file), im = new Image();
  im.src = el ? 'data:image/jpeg;base64,' + el.textContent.trim() : 'data/' + info.file;
  if (el) el.remove();
  await im.decode();
  tell(1);
  let src = im;
  if (im.width > limit) {
    src = document.createElement('canvas');
    src.width = limit;
    src.height = Math.round(im.height * limit / im.width);
    const g = src.getContext('2d');
    g.imageSmoothingQuality = 'high';
    g.drawImage(im, 0, 0, src.width, src.height);
  }
  const t = new THREE.Texture(src);
  t.name = name;
  t.flipY = false;                                                // v runs down, as in the pictures
  t.colorSpace = info.srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.anisotropy = 8;
  t.needsUpdate = true;
  return t;
}

/** one flat texture for everything the pack does not hold */
export function flat(r, g, b, srgb = false) {
  const t = new THREE.DataTexture(new Uint8Array([r, g, b, 255]), 1, 1);
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.needsUpdate = true;
  return t;
}

/** the whole pack: J = pack.json, get(name) = typed array, tex(name) = texture or null */
export async function loadPack(progress, phone) {
  const noTell = () => {}, J = JSON.parse(new TextDecoder().decode(await bytes('pack.json', noTell))), buf = {};
  if (J.version !== 1) throw new Error('This page and its data are from different versions. Pack it again.');
  const files = Object.entries(J.textures), total = Object.values(J.buffers).reduce((a, b) => a + b.bytes, 0);
  let got = 0, pictures = 0;
  const show = () => progress(.75 * Math.min(1, got / total) + .25 * pictures / Math.max(files.length, 1));
  const T = {}, eye = /iris|sclera/;
  await Promise.all([
    ...Object.entries(J.buffers).map(async ([k, b]) => {
      const single = !!document.getElementById('d:' + b.file), raw = await bytes(b.file, n => { got += n; show(); });
      buf[k] = single ? unfold(J, k, raw) : raw;
    }),
    ...files.map(async ([k, t]) => {
      T[k] = await texture(k, t, phone && !eye.test(k) ? 2048 : 8192, () => { pictures++; show(); });
    }),
  ]);
  const cache = {};
  const get = name => {
    if (cache[name]) return cache[name];
    const a = J.arrays[name];
    if (!a) throw new Error('missing in the data pack: ' + name);
    return cache[name] = new KIND[a.type](buf[a.buf], a.off, count(a));
  };
  return { J, get, tex: name => T[name] || null };
}
