#!/usr/bin/env node
// Measure a picture and check clay against it, so that shapes come out right by numbers and not by eye.
//
//   node match.mjs plan picture.jpg [--box 0.1,0.05,0.9,0.95] [--height 2] [--tilt 0]
//       Lays a grid over the picture in scene units and writes plan.png and plan.json. y = 0 is the bottom of the subject,
//       x = 0 its middle, and the subject is --height units tall. Read where things are from it and model at those numbers.
//       The subject is found by itself on a plain background. In a photo, give --box: left, top, right, bottom of the
//       subject as parts of the picture. --tilt is how many degrees the picture looks down on it.
//   node match.mjs check scene.js [--at 0] [--only cat,ball] [--zoom -0.5,1.2,0.5,2]
//       Renders the clay from the front on the same grid and writes match.png: the picture, the clay, and the picture
//       with the clay's outline over it. Says how well the outlines agree and where they don't. --only names the groups
//       that are the subject. --zoom looks closer at one part of both, in scene units: x0,y0,x1,y1.
//   node match.mjs turn scene.js [--at 0] [--only cat]
//       Front, three-quarter, side and back in one picture, turn.png: what looks right from the front is often flat.
//
// Needs ffmpeg on PATH, to read pictures.
import fs from 'node:fs';
import path from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';

const [what, file, ...rest] = process.argv.slice(2), opt = (k, d) => { const i = rest.indexOf(`--${k}`); return i < 0 ? d : rest[i + 1]; };
const die = (m) => { console.error(m); process.exit(1); };
const numbers = (k, n) => { const v = opt(k); if (v === undefined) return null; const a = v.split(',').map(Number); if (a.length !== n || a.some((x) => !Number.isFinite(x))) die(`--${k} takes ${n} numbers with commas between them`); return a; };
if (!['plan', 'check', 'turn'].includes(what) || !file) die('node match.mjs plan picture.jpg | check scene.js | turn scene.js   (the top of this file says more)');
if (!fs.existsSync(file)) die(`There is no ${file} here.`);
const { min, max, round, floor, ceil, abs } = Math, at = Number(opt('at', 0)) || 0, only = opt('only', '');

// ---- pictures as plain RGBA
const ff = (args, input) => { const r = spawnSync('ffmpeg', ['-v', 'error', ...args], { input, maxBuffer: 1 << 29 }); if (r.error) die('ffmpeg is needed to read pictures, and it is not on PATH.'); if (r.status) die(String(r.stderr).trim().slice(-400)); return r.stdout; };
function load(f, longest) {
  // Through a PNG, whose header says the size after any turn that a phone photo asks for.
  const png = ff(['-i', f, '-frames:v', '1', ...(longest ? ['-vf', `scale=w='min(${longest},iw)':h='min(${longest},ih)':force_original_aspect_ratio=decrease`] : []), '-pix_fmt', 'rgba', '-f', 'image2pipe', '-c:v', 'png', '-']);
  const w = png.readUInt32BE(16), h = png.readUInt32BE(20); return { w, h, d: ff(['-f', 'png_pipe', '-i', '-', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'], png) };
}
const save = (im, f) => ff(['-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${im.w}x${im.h}`, '-i', '-', '-frames:v', '1', f], im.d);
const blank = (w, h, c = [255, 255, 255]) => { const d = Buffer.alloc(w * h * 4, 255); for (let i = 0; i < w * h; i++) { d[i * 4] = c[0]; d[i * 4 + 1] = c[1]; d[i * 4 + 2] = c[2]; } return { w, h, d }; };
const dot = (im, x, y, c, a = 1) => { if (x < 0 || y < 0 || x >= im.w || y >= im.h) return; const i = (y * im.w + x) * 4; for (let k = 0; k < 3; k++) im.d[i + k] = im.d[i + k] * (1 - a) + c[k] * a; im.d[i + 3] = 255; };
const paste = (to, im, X, Y) => { for (let y = 0; y < im.h; y++) im.d.copy(to.d, ((Y + y) * to.w + X) * 4, y * im.w * 4, (y + 1) * im.w * 4); };
// A window of the picture, in pixels that may lie outside it, at a new size. Averages when it shrinks.
function crop(im, x0, y0, x1, y1, w, h) {
  const out = blank(w, h), sx = (x1 - x0) / w, sy = (y1 - y0) / h, n = max(1, min(4, ceil(sx)));
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let r = 0, g = 0, b = 0;
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const u = floor(x0 + (x + (i + 0.5) / n) * sx), v = floor(y0 + (y + (j + 0.5) / n) * sy); if (u < 0 || v < 0 || u >= im.w || v >= im.h) { r += 255; g += 255; b += 255; continue; } const k = (v * im.w + u) * 4, a = im.d[k + 3] / 255; r += im.d[k] * a + 255 * (1 - a); g += im.d[k + 1] * a + 255 * (1 - a); b += im.d[k + 2] * a + 255 * (1 - a); }
    const k = (y * w + x) * 4, m = n * n; out.d[k] = r / m; out.d[k + 1] = g / m; out.d[k + 2] = b / m;
  }
  return out;
}
const cropMask = (m, W, H, x0, y0, x1, y1, w, h) => { const out = new Uint8Array(w * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const u = floor(x0 + (x + 0.5) * (x1 - x0) / w), v = floor(y0 + (y + 0.5) * (y1 - y0) / h); out[y * w + x] = u >= 0 && v >= 0 && u < W && v < H ? m[v * W + u] : 0; } return out; };

// The subject, where the picture has a plain background or none: everything the background does not reach from the edge.
function subject(im) {
  const { w, h, d } = im, edge = []; for (let x = 0; x < w; x++) edge.push(x, (h - 1) * w + x); for (let y = 0; y < h; y++) edge.push(y * w, y * w + w - 1);
  const mid = (k) => edge.map((i) => d[i * 4 + k]).sort((a, b) => a - b)[edge.length >> 1], c = [0, 1, 2, 3].map(mid);
  const near = (i) => (c[3] < 20 ? d[i * 4 + 3] < 40 : abs(d[i * 4] - c[0]) + abs(d[i * 4 + 1] - c[1]) + abs(d[i * 4 + 2] - c[2]) < 42);
  if (edge.filter(near).length < edge.length * 0.88) return null;
  const out = new Uint8Array(w * h), go = []; for (const i of edge) if (!out[i] && near(i)) { out[i] = 1; go.push(i); }
  while (go.length) { const i = go.pop(), x = i % w; for (const j of [x ? i - 1 : -1, x < w - 1 ? i + 1 : -1, i - w, i + w]) if (j >= 0 && j < w * h && !out[j] && near(j)) { out[j] = 1; go.push(j); } }
  for (let i = 0; i < w * h; i++) out[i] = out[i] ? 0 : 1; return out;
}
const boxOf = (m, w, h) => { const cols = new Uint32Array(w), rows = new Uint32Array(h); for (let i = 0; i < w * h; i++) if (m[i]) { cols[i % w]++; rows[floor(i / w)]++; } const a = (v) => [v.findIndex((n) => n > 1), v.findLastIndex((n) => n > 1) + 1], [x0, x1] = a(cols), [y0, y1] = a(rows); return x0 < 0 || y0 < 0 ? null : [x0, y0, x1, y1]; };

// ---- the grid, with its numbers in a small font of its own
const ROWS = { 0: [7, 5, 5, 5, 7], 1: [2, 6, 2, 2, 7], 2: [7, 1, 7, 4, 7], 3: [7, 1, 7, 1, 7], 4: [5, 5, 7, 1, 1], 5: [7, 4, 7, 1, 7], 6: [7, 4, 7, 5, 7], 7: [7, 1, 1, 2, 2], 8: [7, 5, 7, 5, 7], 9: [7, 5, 7, 1, 7], '-': [0, 0, 7, 0, 0], '.': [0, 0, 0, 0, 2] };
function label(im, text, X, Y, s = 2) { const w = text.length * 4 * s + s; for (let y = -s; y < 6 * s; y++) for (let x = -s; x < w - s; x++) dot(im, X + x, Y + y, [255, 255, 255], 0.85); [...text].forEach((ch, n) => ROWS[ch].forEach((row, j) => { for (let i = 0; i < 3; i++) if (row & (4 >> i)) for (let a = 0; a < s; a++) for (let b = 0; b < s; b++) dot(im, X + (n * 4 + i) * s + a, Y + j * s + b, [20, 20, 20]); })); }
const nice = (span) => [0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 5].find((s) => span / s <= 12) ?? 10;
function grid(im, [x0, y0, x1, y1]) {
  const step = nice(max(x1 - x0, y1 - y0)), X = (x) => round((x - x0) / (x1 - x0) * im.w), Y = (y) => round((y1 - y) / (y1 - y0) * im.h), name = (v) => String(Number(v.toFixed(2))).replace('-0.', '-.').replace(/^0\./, '.');
  for (let n = ceil(x0 / step); n * step <= x1; n++) for (let y = 0; y < im.h; y++) { dot(im, X(n * step), y, n ? [0, 90, 255] : [230, 0, 60], n ? 0.38 : 0.8); }
  for (let n = ceil(y0 / step); n * step <= y1; n++) for (let x = 0; x < im.w; x++) { dot(im, x, Y(n * step), n ? [0, 90, 255] : [230, 0, 60], n ? 0.38 : 0.8); }
  for (let n = ceil(x0 / step); n * step <= x1; n++) label(im, name(n * step), min(im.w - 30, X(n * step) + 4), im.h - 14);
  for (let n = ceil(y0 / step); n * step <= y1; n++) label(im, name(n * step), 4, max(4, min(im.h - 28, Y(n * step) + 4)));
  return im;
}
const outline = (im, m, c, r = 1) => { const { w, h } = im; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (m[y * w + x] && (!m[y * w + x - 1] || !m[y * w + x + 1] || !m[(y - 1) * w + x] || !m[(y + 1) * w + x]) && x && y && x < w - 1 && y < h - 1) for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) dot(im, x + i, y + j, c); };

// ---- the clay, seen from where the picture was: the scene is wrapped in one that brings a camera of its own
const SET = /^(ground|floor|set\b|wall|sky|backdrop)/i, dir = path.dirname(path.resolve(file)), made = [];
process.on('exit', () => { for (const f of made) fs.rmSync(f, { recursive: true, force: true }); });
function shoot(tag, { w, h, window, tilt = 0, clear = false, views = null }) {
  const base = path.join(dir, `.match-${process.pid}-${tag}`), wrap = `${base}.mjs`; made.push(wrap, `${base}.png`, `${base}-frames`);
  fs.writeFileSync(wrap, `import * as own from ${JSON.stringify(pathToFileURL(path.resolve(file)).href)};
export const meta = { ...own.meta, size: [${w}, ${h}], lens: false, loop: false, ...(${Boolean(views)} && { seconds: ${views?.length ?? 1}, fps: 1 }) };
export async function build(ctx) {
  const { THREE, scene, camera } = ctx, was = new Set(scene.children), made = await own.build({ ...ctx, aspect: ${w / h} });
  const only = ${JSON.stringify(only)}.split(',').filter(Boolean), found = only.map((n) => scene.getObjectByName(n));
  if (found.includes(undefined)) throw new Error('nothing in the scene is called ' + only[found.indexOf(undefined)] + '. There is: ' + scene.children.map((o) => o.name).filter(Boolean).join(', '));
  const holds = (o) => found.some((f) => { let k = false; o.traverse((c) => { k ||= c === f; }); return k; });
  // Everything the scene made that is the subject; the set is left out where only the outline counts.
  const mine = scene.children.filter((o) => !was.has(o) && !o.isLight && !o.isCamera && (only.length ? holds(o) : !${SET}.test(o.name))), window = ${JSON.stringify(window)}, views = ${JSON.stringify(views)};
  if (${clear}) for (const o of scene.children) if (!was.has(o) && !o.isLight && !mine.includes(o)) o.visible = false;
  return { update(t) {
    made?.update?.(${at}, Math.round(${at} * (own.meta?.fps ?? 12)), ${at});
    const box = new THREE.Box3(); scene.updateMatrixWorld(true); for (const o of mine) box.expandByObject(o);
    const mid = window ? new THREE.Vector3((window[0] + window[2]) / 2, (window[1] + window[3]) / 2, 0) : box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3());
    const high = window ? window[3] - window[1] : Math.max(size.y, Math.hypot(size.x, size.z) * ${h / w}) * 1.12, a = views ? views[Math.min(views.length - 1, Math.round(t))] * Math.PI / 180 : 0, down = ${tilt} * Math.PI / 180;
    // From far off through a long lens, so that a unit is the same length all over the picture.
    camera.fov = 6; camera.aspect = ${w / h}; const far = high / 2 / Math.tan(Math.PI / 60); camera.near = far * 0.5; camera.far = far * 2;
    camera.position.set(mid.x + Math.sin(a) * Math.cos(down) * far, mid.y + Math.sin(down) * far, mid.z + Math.cos(a) * Math.cos(down) * far); camera.lookAt(mid); camera.updateProjectionMatrix();
  } };
}\n`);
  const args = [path.join(import.meta.dirname, 'render.mjs'), wrap, ...(views ? ['--frames', '--workers', '1'] : ['--still', '0']), ...(clear ? ['--clear'] : []), '--nolens', '--grain', '0', '--ss', '1', '--fast', '--out', base];
  return new Promise((ok) => { const p = spawn(process.execPath, args, { cwd: dir, stdio: ['ignore', 'ignore', 'pipe'] }); let e = ''; p.stderr.on('data', (d) => { e += d; }); p.on('close', (code) => (code ? die(e.match(/Error: .*/)?.[0] ?? e.slice(-600)) : ok(views ? fs.readdirSync(`${base}-frames`).filter((f) => f.endsWith('.png')).sort().map((f) => load(path.join(`${base}-frames`, f))) : load(`${base}.png`)))); });
}

if (what === 'plan') {
  const im = load(file, 1400), mask = subject(im), given = numbers('box', 4), height = Number(opt('height', 2)) || 2, tilt = Number(opt('tilt', 0)) || 0;
  const box = given ? [given[0] * im.w, given[1] * im.h, given[2] * im.w, given[3] * im.h] : (mask && boxOf(mask, im.w, im.h)) ?? die('The background is not plain, so say where the subject is: --box left,top,right,bottom as parts of the picture, for example --box 0.2,0.1,0.85,0.95');
  if (!(box[2] > box[0] && box[3] > box[1])) die('--box is left,top,right,bottom, each from 0 to 1');
  const unit = (box[3] - box[1]) / height, mid = (box[0] + box[2]) / 2, window = [-mid / unit, (box[3] - im.h) / unit, (im.w - mid) / unit, box[3] / unit].map((v) => Number(v.toFixed(4)));
  fs.writeFileSync('plan.json', JSON.stringify({ picture: path.resolve(file), window, tilt, plain: Boolean(mask), subject: { width: Number(((box[2] - box[0]) / unit).toFixed(2)), height } }, null, 2));
  const k = 1200 / max(im.w, im.h), w = round(im.w * k), h = round(im.h * k); save(grid(crop(im, 0, 0, im.w, im.h, w, h), window), 'plan.png');
  console.log(`plan.png: the picture on a grid in scene units. The subject is ${((box[2] - box[0]) / unit).toFixed(2)} wide and ${height} high, standing on y = 0 with its middle at x = 0.\n${mask ? 'The background is plain, so check will also score the outline.' : 'The background is not plain, so check shows the outlines but cannot score them.'}`);
}

if (what === 'check') {
  const plan = fs.existsSync('plan.json') ? JSON.parse(fs.readFileSync('plan.json', 'utf8')) : die('Make the plan first: node match.mjs plan picture.jpg'), zoom = numbers('zoom', 4), window = zoom ?? plan.window, [x0, y0, x1, y1] = window;
  if (!(x1 > x0 && y1 > y0)) die('--zoom is x0,y0,x1,y1 with the smaller numbers first');
  const im = load(plan.picture, zoom ? 3000 : 1400), [a, b, c] = plan.window, unit = im.w / (c - a), top = plan.window[3], px = [(x0 - a) * unit, (top - y1) * unit, (x1 - a) * unit, (top - y0) * unit];
  const k = 620 / max(x1 - x0, y1 - y0), w = 2 * round((x1 - x0) * k / 2), h = 2 * round((y1 - y0) * k / 2), view = { w, h, window, tilt: plan.tilt };
  const [clay, bare] = await Promise.all([shoot('clay', view), shoot('bare', { ...view, clear: true })]);
  const mine = new Uint8Array(w * h); for (let i = 0; i < w * h; i++) mine[i] = bare.d[i * 4 + 3] > 127 ? 1 : 0;
  const mask = plan.plain ? cropMask(subject(im), im.w, im.h, ...px, w, h) : null, seen = crop(im, ...px, w, h), over = { w, h, d: Buffer.from(seen.d) };
  for (let i = 0; i < w * h * 4; i++) if (i % 4 < 3) over.d[i] = over.d[i] * 0.6 + 255 * 0.4; outline(over, mine, [230, 0, 160]);
  const sheet = blank(w * 3 + 20, h); [grid(seen, window), grid(clay, window), grid(over, window)].forEach((p, i) => paste(sheet, p, i * (w + 10), 0)); save(sheet, 'match.png');
  console.log('match.png: the picture, the clay, and the clay\'s outline (pink) over the picture.');
  if (mask) {
    let both = 0, any = 0; const cells = new Map(), step = nice(max(x1 - x0, y1 - y0)), tone = [[0, 0, 0, 0], [0, 0, 0, 0]];
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const i = y * w + x, p = mask[i], q = mine[i]; both += p & q; any += p | q;
      if (p & q) [crop.last ??= crop(im, ...px, w, h), bare].forEach((s, n) => { for (let j = 0; j < 3; j++) tone[n][j] += s.d[i * 4 + j]; tone[n][3]++; });
      if (p !== q) { const key = `${floor((x0 + x / k) / step)},${floor((y1 - y / k) / step)}`; cells.set(key, (cells.get(key) ?? 0) + (p ? 1 : -1)); }
    }
    const full = (step * k) ** 2, worst = [...cells].filter(([, n]) => abs(n) > full * 0.18).sort((m, n) => abs(n[1]) - abs(m[1])).slice(0, 8), hex = (t) => '#' + t.slice(0, 3).map((v) => round(v / max(1, t[3])).toString(16).padStart(2, '0')).join('');
    console.log(`The outlines agree ${round(both / max(1, any) * 100)}% (over 90 is very close).`);
    for (const [key, n] of worst) { const [cx, cy] = key.split(',').map((v) => Number(v) * step); console.log(`  ${n > 0 ? 'clay is missing' : 'too much clay  '} at x ${cx.toFixed(2)} to ${(cx + step).toFixed(2)}, y ${cy.toFixed(2)} to ${(cy + step).toFixed(2)}`); }
    console.log(`Average colour: picture ${hex(tone[0])}, clay under the lamp ${hex(tone[1])}.`);
  }
}

if (what === 'turn') {
  const views = await shoot('turn', { w: 480, h: 480, window: null, tilt: 8, clear: true, views: [0, 45, 90, 180] }), sheet = blank(views.length * 490 - 10, 480);
  views.forEach((v, i) => paste(sheet, crop(v, 0, 0, v.w, v.h, 480, 480), i * 490, 0)); save(sheet, 'turn.png'); console.log('turn.png: from the front, three-quarter, side and back.');
}
