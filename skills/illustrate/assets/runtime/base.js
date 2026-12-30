/* ================= illustrate runtime: base =================
   The fixed player that draws a subject described as data (see reference/spec.md). Nothing in the runtime is
   about any one subject: everything about the subject comes from DATA. The page's behaviour (white page, labels
   in fixed slots, overview on opening, click to pin, steps with spotlight, cut and camera, the lens, bounded zoom,
   cutaway slider, transport, the 16 px rule) is the same for every subject and is not configurable. */
const T = window.THREE;
const W = 1280, H = 800;
const RM = !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) || location.hash === '#reduced-motion';
const D2R = Math.PI/180, TAU = Math.PI*2;
const NS = 'http://www.w3.org/2000/svg';
const $ = id => document.getElementById(id);
const clamp = (x,a,b) => Math.max(a, Math.min(b, x));
const lerp = (a,b,t) => a + (b-a)*t;
const smooth = t => { t = clamp(t,0,1); return t*t*(3-2*t); };
const ease = t => { t = clamp(t,0,1); return t<.5 ? 4*t*t*t : 1-Math.pow(-2*t+2,3)/2; };
function mixHex(a, b, t){
  const pa = parseInt(a.slice(1),16), pb = parseInt(b.slice(1),16);
  const c = [16,8,0].map(sh => Math.round(((pa>>sh)&255)*(1-t) + ((pb>>sh)&255)*t));
  return '#'+c.map(v => v.toString(16).padStart(2,'0')).join('');
}
function interp(tab, s){
  if (s <= tab[0][0]) return tab[0][1];
  for (let i=1;i<tab.length;i++) if (s <= tab[i][0]){ const a = tab[i-1], b = tab[i]; return a[1] + (b[1]-a[1])*(s-a[0])/((b[0]-a[0])||1); }
  return tab[tab.length-1][1];
}
// the page never stays blank: anything that stops the drawing is said in plain words on the page
function fail(msg){ const e = new Error(msg); e.illustrate = true; throw e; }
const DATA = (function(){
  const el = $('illustrate-data');
  if (!el) fail('The subject data is missing from this page. Build it again with scripts/build.py.');
  let d; try { d = JSON.parse(el.textContent); } catch (e) { fail('The subject data in this page is not valid JSON ('+e.message+'). Build it again with scripts/build.py.'); }
  const need = ['meta', 'parts', 'steps', 'labels', 'motion'];
  const miss = need.filter(k => !d || d[k] === undefined);
  if (miss.length) fail('The subject data is incomplete (missing: '+miss.join(', ')+'). Build it again with scripts/build.py.');
  if (!Array.isArray(d.parts) || !d.parts.length || !Array.isArray(d.steps) || !d.steps.length) fail('The subject data has no parts or no steps.');
  return d;
})();
// the page's own words, in the language of the page (words.json; the build puts in the one table that is needed, for a language it lacks the subject file brings them)
const LANG = DATA.meta.language || 'en', WORDS = /*@@WORDS@@*/null;
const word = (k, v) => WORDS[k].replace(/\{(\w+)\}/g, (m, q) => v && q in v ? v[q] : m);
const lower = t => /^en\b/.test(LANG) ? t.toLowerCase() : t;     // what is read out inside a phrase; other languages keep the letters as written (a German noun, a Turkish \u0130)
if (!T || !T.WebGLRenderer) fail('The drawing library did not load.');
const LAYOUT = /*@@LAYOUT@@*/null;
// an upright subject (standing on its base) uses its own label slots: two columns either side of a tall drawing
if (LAYOUT && typeof DATA !== 'undefined' && DATA && DATA.orientation === 'upright' && LAYOUT.slotsUpright) LAYOUT.slots = DATA.view && DATA.view.slots === 'narrow' ? LAYOUT.slotsNarrow : LAYOUT.slotsUpright;
// and a lying one that is drawn tall and narrow has places on both sides of it as well
else if (LAYOUT && typeof DATA !== 'undefined' && DATA && DATA.view && DATA.view.slots === 'both') LAYOUT.slots = LAYOUT.slotsBoth;
