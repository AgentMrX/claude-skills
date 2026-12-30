/* ---------------- steps ---------------- */
const OFF_CAP = DATA.meta.offCaption || word('offCaption');
const OPEN_CAP = DATA.meta.opening || word('opening');
let stepIdx = 0, prevStep = -1, stepT0 = -1e9, playing = false, playTimer = 0;
// the page opens with nothing chosen: the whole model, no step yet, an inviting caption; Play or next goes to step 1
let opening = true;
let overview = false;   // after Pause or letting go: the whole model as if nothing were picked, until a step is chosen

/* ---------------- parts emphasis ----------------
   Only a click changes the drawing: hovering gives light feedback (cursor, the label's underline and leader, a
   box's rule, the inspect name tag) but never a fade. A pinned part makes the rest strongly see-through; a step
   spotlights its parts and ghosts the rest a little less. */
let hover = null, hoverSpool = null, pinned = null, pinnedSpool = null;
const emphId = () => pinned;
function release(){
  pinned = null; pinnedSpool = null;
  if (stepIdx >= 0 && !overview){ overview = true; setStepCut(-1); bump(); }      // (the lines were laid for the step: they are laid anew)
}
const emphSpool = () => pinned ? pinnedSpool : null;
function updateEmphasis(dt){
  if (pinned !== lastPinShown){ lastPinShown = pinned;
    $('pickhint').textContent = word((ZM.on ? 'turn' : pinned ? 'back' : 'hint') + (byTouch ? 'Touch' : 'Mouse'));
    LABELS.concat(NAMES).forEach(L => L.el && L.el.setAttribute('aria-pressed', String(pinned === L.id))); }
  const em = emphId(), zone = (!em && stepIdx >= 0 && !overview) ? STEPS[stepIdx].zone : [];
  Object.values(parts).forEach(p => {
    const strong = (pinned && em === pinned && LOOK.ink.fadePin) ? LOOK.ink.fadePin/LOOK.ink.fade : 1;
    if (em){ p.qt = em !== p.id ? strong : 0; p.et = em === p.id ? 1 : 0; }
    else if (zone.length){ p.qt = zone.includes(p.id) ? 0 : LOOK.ghost/LOOK.ink.fade; p.et = zone.includes(p.id) ? 0.45 : 0; }
    else { p.qt = 0; p.et = 0; }
    p.st = em ? (em === p.id ? 1 : -1) : zone.length ? (zone.includes(p.id) ? 1 : -1) : 0;      // for the lines: 1 what the step is about, -1 the others, 0 all alike
    // white instead of faded; a picked part still ghosts the rest as ever
    const w0 = p.w || 0; if (WHITE){ p.wt = !em && zone.length && !zone.includes(p.id) ? 1 : 0; if (p.wt) p.qt = 0; }
    const k = RM ? 1 : Math.min(1, dt*10), q0 = p.q, e0 = p.e;
    p.s = (p.s || 0) + (p.st - (p.s || 0))*k; if (Math.abs(p.s - p.st) < 0.002) p.s = p.st;
    p.q += (p.qt - p.q)*k; p.e += (p.et - p.e)*k;
    if (Math.abs(p.q-p.qt) < 0.002) p.q = p.qt; if (Math.abs(p.e-p.et) < 0.002) p.e = p.et;
    if (WHITE){ p.w = w0 + (p.wt - w0)*k; if (Math.abs(p.w - p.wt) < 0.002) p.w = p.wt; }
    if (p.q === q0 && p.e === e0 && p.inited && (p.w || 0) === w0) return;
    p.inited = true;
    const fq = Math.min(0.92, LOOK.ink.fade*p.q);
    p.mats.forEach(m => { m.uniforms.quiet.value = fq; m.uniforms.ink.value.w = p.e;
      if (m.userData.clear && m.uniforms.rim){   // a see-through part in the spotlight: a stronger rim and body, so it stands out
        if (m.userData.rim0 === undefined){ m.userData.rim0 = m.uniforms.rim.value; m.userData.body0 = m.uniforms.body.value; }
        m.uniforms.rim.value = m.userData.rim0*(1 + 1.8*p.e); m.uniforms.body.value = Math.min(0.95, m.userData.body0*(1 + 0.9*p.e)); } });
    eachCap(p, (m, c) => m.color.copy(c).lerp(PAPER, fq));
    if (WHITE){ p.mats.forEach(m => { if (m.uniforms.white) m.uniforms.white.value = p.w; else m.uniforms.quiet.value = Math.max(fq, 0.7*p.w); }); eachCap(p, m => m.color.lerp(PAPER, 0.45*p.w)); }      // a cut face stays a little warm, so that it still reads as cut
  });
  LABELS.forEach(L => {
    const on = em === L.id || (!em && zone.includes(L.id)), q = (!!em && em !== L.id) || (!em && zone.length > 0 && !zone.includes(L.id));
    const hv = hover === L.id;
    L.el.classList.toggle('on', on); L.el.classList.toggle('q', q); L.el.classList.toggle('hov', hv);
    L.line.setAttribute('stroke', q && !hv ? '#c9c9c9' : '#1a1a1a');
    L.line.setAttribute('stroke-width', em === L.id ? 1.5 : hv ? 1.15 : 0.85);
  });
  NAMES.forEach(N => {
    const on = em === N.id || (!em && zone.includes(N.id)), q = (!!em && em !== N.id) || (!em && zone.length > 0 && !zone.includes(N.id)), hv = hover === N.id;
    N.el.classList.toggle('on', on); N.el.classList.toggle('q', q); N.el.classList.toggle('hov', hv);
    N.lines.forEach(l => { l.setAttribute('stroke', q && !hv ? '#d2d2d2' : on || hv ? '#1a1a1a' : '#555'); l.setAttribute('stroke-width', em === N.id ? 1.1 : hv ? 0.95 : 0.7); });
  });
  LEGEND.forEach(G => G.el.classList.toggle('q', em ? !G.parts.includes(em) : zone.length > 0 && !G.parts.some(p => zone.includes(p))));
  showNames();
  BOXES.forEach(B => { const on = !!B.part && em === B.part; B.el.classList.toggle('on', on); B.el.classList.toggle('q', !!em && !on);
    B.el.classList.toggle('hov', !!B.part && hover === B.part);
    B.op += ((on && B.vis ? 1 : 0) - B.op)*(RM ? 1 : Math.min(1, dt*8)); B.line.style.opacity = B.op.toFixed(3); });
}

/* ---------------- the cut a step asks for ----------------
   Each step may open some layers wider where its part needs room; the slider scales whatever the step asks for.
   While it moves it is rebuilt about fourteen times a second. */
const cutAnim = {from:null, to:null, t0:0, dur:850, last:0};
function stepCutTarget(i){
  const out = {};
  Object.keys(LAYER_BASE).forEach(k => { const c = i >= 0 && STEPS[i].cut ? STEPS[i].cut[k] : null; out[k] = c ? c.map(a => a*D2R) : LAYER_BASE[k].slice(); });
  return out;
}
function setStepCut(i, instant){
  const to = stepCutTarget(i);
  if (instant || RM){ Object.keys(to).forEach(k => { LAYER[k] = to[k]; }); cutAnim.to = null; applyCut(cutS); return; }
  cutAnim.from = {}; Object.keys(LAYER).forEach(k => { cutAnim.from[k] = LAYER[k].slice(); });
  cutAnim.to = to; cutAnim.t0 = clock(); cutAnim.last = 0;
}
function stepCut(now){
  if (!cutAnim.to) return;
  const k = clamp((now - cutAnim.t0)/cutAnim.dur, 0, 1), e = ease(k);
  if (k < 1 && now - cutAnim.last < 70) return;
  Object.keys(cutAnim.to).forEach(key => { const a = cutAnim.from[key], b = cutAnim.to[key]; LAYER[key] = [a[0] + (b[0]-a[0])*e, a[1] + (b[1]-a[1])*e]; });
  cutAnim.last = now; applyCut(cutS); bump();      // (no line is laid before the cut has come to rest)
  if (k >= 1) cutAnim.to = null;
}

/* ---------------- cut slider, views ---------------- */
let cutS = 1;
$('cut').addEventListener('input', e => { cutS = e.target.value/1000; applyCut(cutS); $('cut').setAttribute('aria-valuetext', word(cutS < 0.2 ? 'closed' : cutS < 0.75 ? 'seeThrough' : 'open')); bump(); });
if (!/^en\b/.test(LANG)) (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => { document.querySelector('#cutctl .ticks').style.marginLeft = $('cut').offsetLeft + 'px'; });      // the slider begins where its word ends
$('reset').onclick = () => { if (ZM.tz > 1){ leaveInspect(true); return; } const v = stepView(overview ? -1 : stepIdx); camTo(v.az, v.el, 650, v.pan); };
function stepView(i){
  if (i < 0) return {az:CAM.az, el:CAM.el, pan:0};
  const c = STEPS[i].camera || [0, 0];
  return {az:CAM.az + c[0]*D2R, el:CAM.el + c[1]*D2R, pan:STEPS[i].pan || 0};
}
function camTo(a, e, dur, p){
  if (p === undefined) p = pan;
  if (ZM.home){ ZM.home = {az:a, el:e, pan:p}; az -= TAU*Math.round((az - a)/TAU); }   // from wherever the reader has turned it, the short way round
  const d1 = viewDist(a, e);
  if (RM || !dur){ az = a; el = e; pan = p; ZM.dist = d1; bump(); viewAnim = null; return; }
  viewAnim = {az0:az, el0:el, az1:a, el1:e, p0:pan, p1:p, d0:ZM.dist, d1, t0:clock(), dur}; bump();
}

/* ---------------- labels in fixed slots ----------------
   Each label sits in a slot of the page (assigned by the build, or named in the data); its leader runs to
   one of its anchor points that can be seen, by the route routes.js finds. */
const PART = {}; DATA.parts.forEach(p => { PART[p.id] = p; });
const LABELS = DATA.labels.map(l => { const S = LAYOUT.slots[l.slot]; return {id:l.part, side:S.side, x:S.x, y:S.y, w:S.w, lx:S.lx, name:PART[l.part].name, t:l.text, a:l.anchors, more:l.more || []}; });
const labelsEl = $('labels'), leadersEl = $('leaders');
$('ov').insertAdjacentHTML('afterbegin', '<defs><filter id="halo" x="-5%" y="-5%" width="110%" height="110%"><feMorphology in="SourceAlpha" operator="dilate" radius="1.3" result="d"/>'
  + '<feFlood flood-color="#ffffff" flood-opacity="0.9"/><feComposite in2="d" operator="in"/><feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>');
leadersEl.setAttribute('filter', 'url(#halo)');
LABELS.forEach(L => {
  const d = document.createElement('div'); d.className = 'lab ' + L.side;
  const nm = document.createElement('span'); nm.className = 'nm'; nm.textContent = L.name; d.appendChild(nm); d.appendChild(document.createTextNode(word('nameEnd') + L.t));
  d.setAttribute('role', 'button'); d.tabIndex = 0; d.setAttribute('aria-pressed', 'false'); d.dataset.part = L.id; d.dataset.block = 'label:' + L.id; if (L.side === 'L') d.style.textAlign = 'right';
  d.style.left = L.x + 'px'; d.style.top = L.y + 'px'; d.style.width = L.w + 'px';
  labelsEl.appendChild(d);
  const ln = leaderLine('0.85');
  L.el = d; L.line = ln;
  d.addEventListener('mouseenter', () => { hover = L.id; hoverSpool = null; });
  d.addEventListener('mouseleave', () => { if (hover === L.id) hover = null; });
  d.addEventListener('click', e => { e.stopPropagation(); if (pinned === L.id) release(); else { pinned = L.id; pinnedSpool = null; } });
  d.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' '){ e.preventDefault(); e.stopPropagation(); d.click(); } });
});
/* ---------------- small labels: bare names ----------------
   Chosen and placed by the build (scripts/names.py) in room that everything else left over. Here too they come last: the
   labels, the magnifier and the boxes have their lines first, and a name shows only when the drawing keeps clear of it in
   the view on the page and its own line finds a way. Its box, its points and the views it must leave are the build's. */
const NAMES = (DATA.names || []).map(n => ({id:n.part, name:n.name, rows:n.lines, r:n.box, to:n.to, turn:n.turn, steps:n.steps, paths:null, shown:true}));
NAMES.forEach((N, i) => {
  const d = document.createElement('div'), first = DATA.routes && DATA.routes.open && DATA.routes.open.names && DATA.routes.open.names[i], side = first ? first[0][0][0] - N.r[2] : 0; d.className = 'small';
  N.rows.forEach((t, k) => { if (k) d.appendChild(document.createElement('br')); const s = document.createElement('span'); s.textContent = t; d.appendChild(s); });
  d.setAttribute('role', 'button'); d.setAttribute('aria-label', N.name); d.setAttribute('aria-pressed', 'false'); d.tabIndex = 0; d.dataset.part = N.id; d.dataset.block = 'name:' + N.name;
  d.style.cssText = 'left:' + N.r[0] + 'px;top:' + N.r[1] + 'px;width:' + (N.r[2] - N.r[0]) + 'px;text-align:' + (side > 0 ? 'right' : first && first[0][0][0] < N.r[0] ? 'left' : 'center');
  labelsEl.appendChild(d); N.el = d; N.lines = N.to.map(() => leaderLine('0.7'));
  d.addEventListener('mouseenter', () => { hover = N.id; hoverSpool = null; });
  d.addEventListener('mouseleave', () => { if (hover === N.id) hover = null; });
  d.addEventListener('click', e => { e.stopPropagation(); if (pinned === N.id) release(); else { pinned = N.id; pinnedSpool = null; } });
  d.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' '){ e.preventDefault(); e.stopPropagation(); d.click(); } });
});
/* ---------------- the legend of the systems ----------------
   Small, in room the build found free in every step and every turned view. In a step, or with a part picked, the systems
   it is about stay dark and the others step back, as the labels do; the colour chips always keep their colour. */
const LEGEND = DATA.legend && SYSTEMS ? (function(){
  const G = DATA.legend, el = document.createElement('ul'), n = G.columns.length; el.id = 'legend'; el.dataset.block = 'legend'; el.setAttribute('aria-label', word('colours'));
  el.style.cssText = 'left:' + G.box[0] + 'px;top:' + G.box[1] + 'px;width:' + (G.box[2] - G.box[0]) + 'px;height:' + (G.box[3] - G.box[1]) + 'px';
  const rows = SYSTEMS.map((s, i) => { const li = document.createElement('li'), chip = document.createElement('i'), c = new T.Color(LOOK.system[s.color]).multiply(PAL3[3]);
    li.style.cssText = 'left:' + G.columns[i % n] + 'px;top:' + Math.floor(i/n)*G.line + 'px'; chip.style.background = '#' + c.getHexString(); li.append(chip, s.name); el.appendChild(li); return {el:li, parts:s.parts}; });
  labelsEl.appendChild(el); return rows;
})() : [];
// does the drawing keep clear of this name in the view on the page (or the one it is moving to)? The build tried the plain
// views, and turned ones at five angles across by three up and down
function nameClear(N){
  const i = opening || overview || stepIdx < 0 ? -1 : stepIdx, p = stepView(i), v = viewAnim ? {az:viewAnim.az1, el:viewAnim.el1, pan:viewAnim.p1} : {az, el, pan};
  if (Math.abs(v.az - p.az) < 2e-3 && Math.abs(v.el - p.el) < 2e-3 && Math.abs(v.pan - p.pan) < 1e-3) return i < 0 || N.steps[i] === '1';
  if (Math.abs(v.pan) > 1e-3) return false;
  const V = LOOK.view, A = [V.azMin, V.azMin/2, 0, V.azMax/2, V.azMax], E = [V.elMin, 0, V.elMax], a = clamp((v.az - AZ0)/D2R, A[0], A[4]), e = clamp((v.el - EL0)/D2R, E[0], E[2]);
  for (let y=0;y<3;y++) for (let x=0;x<5;x++) if (N.turn[y*5 + x] !== '1' && a > (A[x-1] ?? -1e9) && a < (A[x+1] ?? 1e9) && e > (E[y-1] ?? -1e9) && e < (E[y+1] ?? 1e9)) return false;
  return true;
}
// their lines, after all the others. In a plain view the build's plan holds even where the page has led the labels' lines
// its own way: what it left out stays out, what it placed keeps its line as long as that is still clean
function placeNames(world, others){
  const built = DATA.routes && DATA.routes[stateKey()];
  const fixed = others.filter(P => P), hit = (P, r) => { for (let i=0;i<P.length-1;i++) if (ROUTE.hits(P[i], P[i+1], r, LINE.margin)) return true; return false; };
  NAMES.forEach((N, i) => { N.paths = null; if (!nameClear(N) || fixed.some(P => hit(P, N.r))) return;
    const rects = world.rects.concat(NAMES.filter(o => o !== N).map(o => o.r)), W2 = {rects, circle:world.circle}, own = N.r, all = N.to.map(g => g.map((a, k) => { const e = endPoint(a, [N.id], k*2); return {p:e.p, k:e.k, e}; }).filter(x => x.e.on)), at = P => all.flat().find(x => Math.hypot(x.p[0] - P[P.length-1][0], x.p[1] - P[P.length-1][1]) < 1.5);
    const B0 = built && built.names && built.names[i], B = B0 && (MECH || RIDERS || BORNES) ? B0.map(P => atPlan(P, all.flat().map(x => x.e))) : B0; let got = null;
    if (built && built.names && !B) return;   // the build left it out here: rows of blades stand before its part, or there is no way
    // the build has looked, more strictly than the page does, whether the points can be seen in this very view: no rays here
    if (B && B.every((P, k) => at(P) && ROUTE.legal(RIDERS && !MECH ? B0[k] : P, {own}, W2) && fixed.every(F => ROUTE.lineGap(P, F) >= LINE.apart - (RIDERS && !MECH ? 1.5 : 0.5)))) got = B;
    for (let n=0;!got && n<12;n++){ const targets = all.map(g => g.filter(x => x.e.known() !== false)); if (targets.some(g => !g.length)) break; const r = ROUTE.name({starts:nameStarts(own), targets, own}, W2, fixed); if (!r) break; if (r.paths.every(P => { const x = at(P); return x && x.e.seen(); })) got = r.paths; }
    if (got){ N.paths = got; N.rides = got.map(P => rideOf(P, all.flat().map(x => x.e))); if (SWELLING) N.ats = got.map(P => endOf(P, all.flat().map(x => x.e))); fixed.push(...got); } });
  NAMES.forEach(N => N.lines.forEach((l, k) => { const P = N.paths && N.paths[k]; l.setAttribute('d', P ? pathOf(P) : ''); }));
}
function showNames(){ NAMES.forEach(N => { const on = !!N.paths && nameClear(N); if (on === N.shown) return; N.shown = on; N.el.classList.toggle('gone', !on); N.el.tabIndex = on ? 0 : -1; N.lines.forEach(l => { l.style.display = on ? '' : 'none'; }); }); }
function leaderLine(w){ const l = document.createElementNS(NS, 'path'); l.setAttribute('stroke', '#1a1a1a'); l.setAttribute('stroke-width', w); l.setAttribute('fill', 'none'); l.setAttribute('stroke-linejoin', 'miter'); leadersEl.appendChild(l); return l; }
let lastPinShown;

/* ---------------- side boxes: neighbouring topics ---------------- */
// a side picture is a small 3D scene painted once into its own canvas (scenes.js), one per frame after the page has opened
const PICQ = [], PICW = [214, 242, 214];
const picOf = o => SIDE === 'book' ? o.bookPicture || o.picture : o.picture || o.bookPicture, picTall = (o, base) => (o.bookPicture || {}).height || (o.picture || {}).height || base;
function picCanvas(of, w, cls, name){ const pic = picOf(of), c = document.createElement('canvas'), h = picTall(of, cls === 'factpic' ? 112 : 108), noted = SIDE === 'book' && pic.notes && pic.notes.length; c.className = noted ? 'pic' : cls; c.setAttribute('aria-hidden', 'true'); c.style.aspectRatio = w + ' / ' + h; c.width = 1; c.height = 1; const q = {c, pic, w, h, name, done:false, last:cls === 'factpic' && FACTS.length > 0 && of !== FACTS[0]}; PICQ.push(q); if (!noted) return c;
  const d = document.createElement('div'), s = document.createElementNS(NS, 'svg'); d.className = cls + ' noted'; s.setAttribute('viewBox', '0 0 ' + w + ' ' + h); d.append(c, s); q.svg = s; return d; }
/* the few words a book picture carries: small captions in the picture, each with a hairline to its part. The lines are
   routed like the page's own (routes.js), at 1.6 times the size, because everything in a small picture sits closer */
let noteInk = null;
function placeNotes(q, spot){
  if (!noteInk) noteInk = document.createElement('canvas').getContext('2d'); noteInk.font = '11.5px ' + getComputedStyle(document.body).fontFamily;   // the hidden facts' pictures are not on the page yet, so the words are measured here
  const K = 1.6, lh = 12.5; q.svg.textContent = ''; const add = (n, a) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); q.svg.appendChild(e); return e; };
  const N = q.pic.notes.map(n => { const L = n.text.split('\n'), right = n.align === 'right', t = add('text', {x:n.at[0], y:n.at[1] + 9.6, 'text-anchor':right ? 'end' : 'start'}); L.forEach((l, i) => { const p = document.createElementNS(NS, 'tspan'); p.setAttribute('x', n.at[0]); if (i) p.setAttribute('dy', lh); p.textContent = l; t.appendChild(p); });
    const W = Math.max(...L.map(l => noteInk.measureText(l).width)), x = right ? n.at[0] - W : n.at[0]; return {n, lines:L.length, r:[x, n.at[1], x + W, n.at[1] + L.length*lh], to:n.to ? spot(n.to) : null}; });
  const big = r => r.map(v => v*K), world = {rects:N.map(o => big(o.r)), circle:null}, J = N.filter(o => o.to), lines = J.map(o => { const r = big(o.r), c = [(r[0] + r[2])/2, (r[1] + r[3])/2], d = [o.to[0]*K - c[0], o.to[1]*K - c[1]];
    const starts = [['L', d[0]], ['R', -d[0]], ['T', d[1]], ['B', -d[1]]].filter(s => s[1] > 0).flatMap(s => textStarts(s[0], r, c[0], o.lines)); return {starts, ends:[{p:[o.to[0]*K, o.to[1]*K], k:0}], own:null}; });
  const R = ROUTE.solve(lines, world).paths; J.forEach((o, i) => { o.path = R[i] ? R[i].map(p => [p[0]/K, p[1]/K]) : null; if (o.path) add('path', {d:'M' + o.path.map(p => p[0].toFixed(2) + ' ' + p[1].toFixed(2)).join('L')}); }); q.notes = N;
}
// what is wrong with a picture's captions: over the drawing, over each other, outside the picture, or without their line
function noteProblems(q){
  const out = [], N = q.notes || []; if (!N.length) return out; const k = 2, c = document.createElement('canvas'), W = c.width = q.w*k, H = c.height = q.h*k, g = c.getContext('2d', {willReadFrequently:true}); g.drawImage(q.c, 0, 0, W, H); const px = g.getImageData(0, 0, W, H).data;
  N.forEach((o, i) => { const nm = 'side picture (' + q.name + '), caption "' + o.n.text.replace('\n', ' ') + '"', [x0, y0, x1, y1] = o.r;
    if (x0 < -0.5 || y0 < -0.5 || x1 > q.w + 0.5 || y1 > q.h + 0.5){ out.push(nm + ' runs out of the picture'); return; } N.slice(i + 1).forEach(p => { if (Math.max(p.r[0] - x1, x0 - p.r[2], p.r[1] - y1, y0 - p.r[3]) < 2) out.push(nm + ' touches another caption'); });
    let n = 0, all = 0; for (let y=Math.max(0, Math.ceil((y0 + 1)*k));y<Math.min(H, (y1 - 1)*k);y++) for (let x=Math.max(0, Math.ceil(x0*k));x<Math.min(W, x1*k);x++){ all++; if (px[(y*W + x)*4 + 3] > 60) n++; } if (n > all*0.004) out.push(nm + ' lies over the drawing'); if (o.to && !o.path) out.push(nm + ' has no clean way to its part'); });
  return out;
}
let picT0 = 0;
// kept as sharp as this window shows it (a window made much larger later has them painted again)
const picKeep = () => clamp(Math.ceil((window.devicePixelRatio || 1)*scale*2.4)/2, 1.5, 3);
function paintPic(q, sync){
  const t = performance.now(), keep = picKeep(), end = e => { q.shown = true; q.at = q.at || Math.round(performance.now() - picT0); q.c.classList.add('done'); if (e){ q.error = e.message; console.error('side picture (' + q.name + '):', e); } };
  q.done = true; q.keep = keep; try { const G = q.shared; if (G && !G.views) G.views = sharedViews(G.pics, q.w, q.h, G.like);
    const spot = paintScene(q.c, q.pic, q.w, q.h, Object.assign({keep, sync, shown:() => end(), failed:end}, G ? {view:G.views[q.i], zoom:1, shift:undefined} : {})); if (q.svg){ placeNotes(q, spot); if (document.fonts && document.fonts.status !== 'loaded') document.fonts.ready.then(() => placeNotes(q, spot)); } } catch (e) { end(e); } q.ms = Math.round(performance.now() - t);
}
// right after the machine's first frame: the pictures the reader sees, together; then the other facts', one in a frame
function paintNext(){
  if (!picT0) picT0 = performance.now(); const wait = PICQ.filter(q => !q.done); if (!wait.length || !VIG.ready()) return;
  const now = wait.filter(q => !q.last); (now.length ? now : wait.slice(0, 1)).forEach(q => paintPic(q, false));
}
const BOX_EL = ['box1', 'box2'].map($);
const BOXES = (DATA.boxes || []).map((b, i) => ({el:BOX_EL[i], part:b.part || null, a:b.anchors || [], data:b}));
BOX_EL.forEach((el, i) => { if (!BOXES[i]) el.remove(); });
stage.classList.toggle('wide', isWide((DATA.boxes || [])[1])); stage.classList.toggle('many', NSTEP > 5);
// a strip or a row: the frames, each a picture with its caption. A frame that names a step or a setting of the control is a
// button: it brings the machine to that state, and it is marked for as long as the machine is in it
const FRAMES = [];
function buildFrames(B){
  const b = B.data, n = b.frames.length, pics = framePics(b), w = frameW(n), shared = {pics, like:b.kind === 'strip' ? 'strip' : b.toScale === false ? 'apart' : 'row', views:null}, host = document.createElement('div'); host.className = 'frames n' + n;
  b.frames.forEach((f, i) => { const go = f.step !== undefined || f.drive !== undefined, el = document.createElement(go ? 'button' : 'div'); el.className = 'frame' + (go ? ' go' : ''); el.innerHTML = '<div class="sidepic"></div><p>' + (b.numbered ? '<span class="num">' + (i + 1) + '.</span>' : '') + richText(f.caption) + '</p>';
    const c = picCanvas({bookPicture:pics[i]}, w, 'pic', b.title + ', frame ' + (i + 1)), q = PICQ[PICQ.length-1]; q.shared = shared; q.i = i; el.querySelector('.sidepic').appendChild(c); host.appendChild(el);
    if (go){ el.type = 'button'; el.title = f.step !== undefined ? word('showStep', {n:f.step}) : word('setControl', {n:Math.round(f.drive*100)}); const F = {el, f, on:false, set:false}; FRAMES.push(F); el.addEventListener('click', e => { e.stopPropagation(); pressFrame(F); }); } });
  return host;
}
const atDrive = F => F.set && Math.abs((eng.leverAnim ? eng.leverAnim.to : eng.lever) - F.f.drive) < 0.02;   // the control was set by this frame and nobody has moved it since
const frameShown = F => F.f.step !== undefined ? !opening && !overview && stepIdx === F.f.step - 1 && !FRAMES.some(atDrive) : atDrive(F);
function pressFrame(F){
  stopPlay(); const was = F.on; FRAMES.forEach(q => { q.set = false; });
  if (F.f.step !== undefined){ if (was) showAll(); else goStep(F.f.step - 1); return; }
  if (was) return; F.set = true; HOLD = null; eng.leverAnim = {from:eng.lever, to:F.f.drive, t0:clock(), dur:RM ? 0 : 500};
}
function updateFrames(){ FRAMES.forEach(F => { const on = frameShown(F); if (on === F.on) return; F.on = on; F.el.classList.toggle('on', on); F.el.setAttribute('aria-pressed', on ? 'true' : 'false'); }); }
BOXES.forEach(B => {
  const b = B.data, caps = b.captions || [];
  B.el.setAttribute('aria-label', b.title);
  if (isWide(b)){ B.el.innerHTML = '<h2>'+(b.toScale === false && b.kind === 'row' ? '<span class="apart">'+esc(word('notToScale'))+'</span>' : '')+esc(b.title)+'</h2>'; B.el.appendChild(buildFrames(B)); }
  else {
    B.el.innerHTML = '<h2>'+esc(b.title)+'</h2><div class="sidepic"></div>'
      + '<div class="sidecaps n'+caps.length+'">'+caps.map(c => '<p>'+richText(c)+'</p>').join('')+'</div>';
    B.el.querySelector('.sidepic').appendChild(picCanvas(b, PICW[BOXES.indexOf(B)], 'pic', b.title));
  }
  B.line = leaderLine('0.9'); B.line.style.opacity = '0'; B.op = 0; B.vis = false;
  if (!B.part){ B.el.classList.add('nopart'); return; }
  B.el.dataset.part = B.part;
  B.el.addEventListener('mouseenter', () => { hover = B.part; hoverSpool = null; });
  B.el.addEventListener('mouseleave', () => { if (hover === B.part) hover = null; });
  B.el.addEventListener('click', e => { e.stopPropagation(); if (pinned === B.part) release(); else { pinned = B.part; pinnedSpool = null; } });
});
function esc(t){ return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
// captions may open with a bold lead: "**Turbofan:** this one, on most airliners."
function richText(t){ return esc(t).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>'); }
function stageRect(el){ const sr = stage.getBoundingClientRect(), r = el.getBoundingClientRect();
  return {x:(r.left-sr.left)/scale, y:(r.top-sr.top)/scale, w:r.width/scale, h:r.height/scale}; }
const ray = new T.Raycaster();
function blocks(obj){ if (obj.userData.outer && !shellPick && !obj.userData.face) return false; if (obj.userData.air) return false; return true; }
// Can the reader see this point of part id? Turned walls are followed through their section (a ray through all their
// triangles costs a hundred times as much), everything else by a ray. Rows of blades are left out: they turn, and what
// shows between them now would be hidden a moment later.
let stillThings = null, sightM = null;
function wallHit(S, o, d, far){   // how far along the ray (o + t*d, in the machine's frame) the wall is met, or Infinity
  if (!S.box){ const L = asLoops(S.loops), all = [].concat(...L); S.box = [Math.max(...all.map(p => p[0])), Math.min(...all.map(p => p[1])), Math.max(...all.map(p => p[1]))]; S.edges = [].concat(...L.map(l => l.map((p, i) => [p, l[(i + 1) % l.length]]))); }
  const [R, s0, s1] = S.box; let t0 = 0, t1 = far; const A = d.x*d.x + d.z*d.z, B = o.x*d.x + o.z*d.z, C = o.x*o.x + o.z*o.z - R*R;
  if (A > 1e-12){ const q = B*B - A*C; if (q <= 0) return Infinity; const w = Math.sqrt(q); t0 = Math.max(t0, (-B - w)/A); t1 = Math.min(t1, (-B + w)/A); } else if (C > 0) return Infinity;
  if (Math.abs(d.y) > 1e-9){ const a = (s0 - o.y)/d.y, b = (s1 - o.y)/d.y; t0 = Math.max(t0, Math.min(a, b)); t1 = Math.min(t1, Math.max(a, b)); } else if (o.y < s0 || o.y > s1) return Infinity;
  if (t0 >= t1) return Infinity;
  const N = 24, open = S.rb - S.ra > 0.002, mid = (S.ra + S.rb)/2, half = (S.rb - S.ra)/2, at = t => [Math.hypot(o.x + d.x*t, o.z + d.z*t), o.y + d.y*t]; let P = at(t0 - 1e-6);
  for (let i=1;i<=N;i++){ const t = t0 + (t1 - t0)*i/N, Q1 = at(t + (i === N ? 1e-6 : 0)), x0 = Math.min(P[0], Q1[0]), x1 = Math.max(P[0], Q1[0]), y0 = Math.min(P[1], Q1[1]), y1 = Math.max(P[1], Q1[1]); let best = Infinity;
    for (const [u, v] of S.edges){ if ((u[0] < x0 && v[0] < x0) || (u[0] > x1 && v[0] > x1) || (u[1] < y0 && v[1] < y0) || (u[1] > y1 && v[1] > y1)) continue;
      const ex = v[0] - u[0], ey = v[1] - u[1], fx = Q1[0] - P[0], fy = Q1[1] - P[1], k = fx*ey - fy*ex; if (Math.abs(k) < 1e-14) continue; const m = ((u[0] - P[0])*ey - (u[1] - P[1])*ex)/k, n = ((u[0] - P[0])*fy - (u[1] - P[1])*fx)/k; if (m < 0 || m > 1 || n < 0 || n > 1) continue;
      const th = t0 + (t1 - t0)*(i - 1 + m)/N; if (open && Math.abs(angDiff(Math.atan2(o.x + d.x*th, o.z + d.z*th), mid)) < half) continue; if (S.win && inWindow(S.win, o.y + d.y*th, Math.atan2(o.x + d.x*th, o.z + d.z*th))) continue; if (th < best) best = th; }
    if (best < Infinity) return best; P = Q1; }
  return Infinity;
}
let inFront = null;      // (for the page's own check: the part that stood before the last point asked for)
function anchorVisible(id, wpt){
  const turnedWalls = shells.filter(S => S.loops);
  if (!stillThings){ const own = new Set(); turnedWalls.forEach(S => { own.add(S.mesh); own.add(S.cap); }); stillThings = pickables.filter(o => !o.isInstancedMesh && !own.has(o) && !(DATA.view && DATA.view.base && o.userData.turning)); }      // (single blades that turn before a face hide nothing for long)
  const dir = wpt.clone().sub(camera.position), dist = dir.length(); dir.normalize(); let mine = Infinity, other = Infinity, skin = false;
  sightM = (sightM || new T.Matrix4()).copy(engine.matrixWorld).invert(); const o = camera.position.clone().applyMatrix4(sightM), d = dir.clone().transformDirection(sightM);
  for (const S of turnedWalls){ const m0 = Array.isArray(S.mesh.material) ? S.mesh.material[0] : S.mesh.material, glass = !!(m0.userData && m0.userData.clear), seeThrough = glass || (S.outer && !shellPick);
    if (S.id !== id && seeThrough) continue; if (S.id === id && S.outer && !shellPick && !glass) continue; const t = wallHit(S, o, d, dist + 1); if (S.id === id) mine = Math.min(mine, t); else if (t < other){ other = t; skin = S.outer; } if (other < dist - 0.5 && mine > other && S.id !== id && !turnedWalls.some(Q => Q.id === id)) return false; }
  ray.set(camera.position, dir); ray.near = 0; ray.far = dist + 1;
  for (const h of ray.intersectObjects(stillThings, false)){
    if (!h.object.visible || cutAway(h)) continue;
    const m0 = Array.isArray(h.object.material) ? h.object.material[0] : h.object.material, glass = !!(m0 && m0.userData && m0.userData.clear);
    if (h.object.userData.part === id && (glass || blocks(h.object))){ mine = Math.min(mine, h.distance); break; }
    if (glass || !blocks(h.object) || h.object.userData.fine) continue;   // what stands behind glass, or behind fine threads, can be seen
    inFront = h.object.userData.part || null; if (h.distance < other){ other = h.distance; skin = h.object.userData.outer || h.object.userData.gone; } break;
  }
  return mine <= other || other > dist - (skin && shutUp() ? 0.02*EXTENT.R : 0.5);
}
// with the cutaway shut, what a skin covers is out of sight, however close it lies under it
const shutUp = () => cutFrac < 0.02 && shellPick;
// The parts that are nothing but bodies that swell: a point that lies on one at rest may lie beside it later. Asked by a ray: is it this part that
// the page shows at that very place?
const SWOLLEN = (() => { const of = {}, on = {}; DATA.parts.forEach(p => (p.shapes || []).forEach(s => { if (s.type === 'body') of[s.name] = s; })); const goes = s => !!s && ((s.by || []).length > 0 || !!s.wave || s.over && ((of[s.over] || {}).by || []).length > 0);
  DATA.parts.forEach(p => { const S = (p.shapes || []).filter(s => !s.auto); if (S.length && S.every(s => ['body', 'hollow', 'inlay', 'units'].includes(s.type)) && S.some(s => goes(s.type === 'body' ? s : of[s.of || s.on]))) on[p.id] = true; }); return on; })(), SWELLING = Object.keys(SWOLLEN).length > 0;
let lax = false;
function showsPart(id, wpt){
  const dir = wpt.clone().sub(camera.position); ray.set(camera.position, dir.normalize()); ray.near = 0; ray.far = Infinity;
  for (const h of ray.intersectObjects(pickables, false)){ const m = Array.isArray(h.object.material) ? h.object.material[0] : h.object.material; if (!h.object.visible || h.object.userData.air || h.object.userData.fine || m && m.userData && m.userData.clear || cutAway(h)) continue; return h.object.userData.part === id; }
  return false;
}
// the ends of the lines that have come to lie beside their part: [the label's name]
function strayEnds(){
  if (!SWELLING) return []; camera.updateMatrixWorld(); engine.updateMatrixWorld(true);
  const off = (id, P, a) => { if (!P || !SWOLLEN[id] || !a || a[3]) return false; const q = pointOf(a); return !showsPart(id, eWorld(q[0], q[1], q[2]*D2R)); };
  return LABELS.filter(L => off(L.id, L.path, L.at)).map(L => L.name).concat(NAMES.filter(N => N.shown && (N.paths || []).some((P, k) => off(N.id, P, N.ats && N.ats[k]))).map(N => N.name));
}
// the control has been moved and all that follows it has come to rest: a line that now ends beside its part is laid anew
let leverWas = null;
function layAfterLever(){
  if (!SWELLING || !linesReady || SWEEP || eng.leverAnim) return; if (leverWas === null){ leverWas = eng.lever; return; } if (Math.abs(eng.lever - leverWas) < 0.02 || QORDER.some(k => QDEF[k].type === 'lag' && Math.abs(Q[k] - qTarget(QDEF[k])) > 0.02)) return;
  leverWas = eng.lever; if (strayEnds().length) bump();
}
let linesA = 1, linesReady = false, linesKey = '';
// the page rectangle a text really covers (its longest line, not its column)
function textRect(el, whole){
  const sr = stage.getBoundingClientRect(), b = el.getBoundingClientRect(); let x0 = b.left, x1 = b.right;
  if (!whole){ const g = document.createRange(); g.selectNodeContents(el); const q = [...g.getClientRects()].filter(r => r.width > 0.5); if (q.length){ x0 = Math.min(...q.map(r => r.left)); x1 = Math.max(...q.map(r => r.right)); } }
  return [(x0 - sr.left)/scale, (b.top - sr.top)/scale, (x1 - sr.left)/scale, (b.bottom - sr.top)/scale];
}
const TIGHT = new Set(['intro', 'pickhint']);
// everything a line must keep clear of: all text and controls, the boxes and the card, and the magnifier
function lineWorld(){
  const rects = []; document.querySelectorAll('[data-block]').forEach(el => { if (el.dataset.block === 'lens' || el.dataset.block.startsWith('name:') || !el.offsetWidth || BOXES.some(B => B.part && B.el === el)) return; rects.push(textRect(el, !(TIGHT.has(el.dataset.block) || el.dataset.block.startsWith('label:')))); });
  const w = {rects, of:{}}; BOXES.forEach(B => { if (B.part) rects.push(w.of[B.part] = textRect(B.el, true)); });
  if (LENS){ rects.push(LENS.captionRect()); w.circle = LENS.circle; } return w;
}
// the points a line may go to: the part's own anchors, then (only when those do not do) other points of the part. Whether
// the reader can see a point costs a ray through the whole machine, so it is asked late and remembered
// is this hit in the part of a solid that the cut has taken away? (rays know nothing of clipping planes). Asked where whole
// walls are clipped: in machines with a crank, in those whose size the build gives (DATA.extent), and wherever a plate is cut
const CUT_WALLS = !!(MECH || DATA.extent || DATA.parts.some(p => (p.shapes || []).some(s => s.type === 'plate' && s.clip)));
// a point in a hole through a solid: the twin of the shader's test
function inHole(q, p){ const d = p.clone().sub(V3(...q.at)), a = V3(...q.axis), u = V3(...q.u), x = d.dot(u), y = d.dot(a.clone().cross(u)); return Math.abs(d.dot(a)) <= q.deep && (q.r ? x*x + y*y < q.r*q.r : Math.abs(x) < q.half[0] && Math.abs(y) < q.half[1]); }
function cutAway(h){ const m = Array.isArray(h.object.material) ? h.object.material[0] : h.object.material; if (m && m.userData.windows){ const p = h.object.worldToLocal(h.point.clone()); return inWindow(m.userData.windows, p.y, Math.atan2(p.x, p.z)); } if (m && m.userData.holed){ const p = h.object.worldToLocal(h.point.clone()); if (m.userData.holed.some(q => inHole(q, p))) return true; } if (!CUT_WALLS) return false; const C = m && m.clippingPlanes, v = m && m.userData.voids; if (v){ const p = h.object.worldToLocal(h.point.clone()); return v.A.some((a, i) => { const b = v.B[i], d = new T.Vector3(b.x - a.x, b.y - a.y, b.z - a.z), t = p.clone().sub(a).dot(d)/d.dot(d); return !(b.w > 0.5 && (t < 0 || t > 1)) && p.distanceTo(d.multiplyScalar(clamp(t, 0, 1)).add(a)) < a.w; }); } return !!(C && C.length && C.every(q => q.distanceToPoint(h.point) < 1e-4)); }
// where a point on a moving part is now, and where it is at the crank angle this view was planned for
// (a point's fourth member names the body it is fixed to: one that the crank moves, or "move part", a part between two positions)
const RIDERS = Object.values(DATA.routes || {}).some(R => R.at), moverOf = a => typeof a[3] === 'string' && a[3].startsWith('move ') ? MOVERS[a[3].slice(5)] : null;
// ("on body": it goes along with a body that swells. Only what has no place that stays on it whatever the body does)
const borneOf = a => typeof a[3] === 'string' && a[3].startsWith('on ') ? a[3].slice(3) : null, BORNES = [].concat(...DATA.labels.map(l => (l.anchors || []).concat(l.more || [])), ...(DATA.names || []).map(n => [].concat(...n.to))).some(borneOf);
const mechPoint = (a, th) => { const q = pointOf(a), p = eLocal(q[0], q[1], q[2]*D2R), M0 = moverOf(a); if (borneOf(a)) return (th ? p : borneBy(borneOf(a), p)).applyMatrix4(engine.matrixWorld); return (M0 ? p.applyMatrix4(moverPose(M0.mv, th ? th[a[3].slice(5)] ?? 0 : Math.max(0, M0.v))) : MECH.carry(a[3], p, th)).applyMatrix4(engine.matrixWorld); };
const planned = a => borneOf(a) ? {} : moverOf(a) ? ((DATA.routes && DATA.routes[stateKey()]) || {}).at : MECH.ref(opening || overview || stepIdx < 0 ? null : STEPS[stepIdx]);
const atPlan = (P, ends) => { if (!P) return P; const e = P[P.length-1], E = ends.find(x => x.p0 && Math.hypot(x.p0[0] - e[0], x.p0[1] - e[1]) < 1.5); return E ? P.slice(0, -1).concat([E.p]) : P; };
const rideOf = (P, ends) => { if (!P) return null; const e = P[P.length-1], E = ends.find(x => x.p0 && Math.hypot(x.p[0] - e[0], x.p[1] - e[1]) < 1.5); return E ? E.a : null; };
// the point that a line ends at
const endOf = (P, ends) => { if (!P) return null; const e = P[P.length-1], E = ends.find(x => Math.hypot(x.p[0] - e[0], x.p[1] - e[1]) < 1.5); return E ? E.a : null; };
// the line of a moving part's label goes with it: only its far end moves. Where parts follow different things (MANY), no plan knows
// every place they can stand in together: a line that would run into something fades there
const MANY = !!DATA.motion && !!DATA.motion.quantities && !!DATA.motion.quantities.play && new Set(Object.values(MOVERS).map(M0 => M0.mv.by)).size > 1;
function rideLines(dt){ if (!(MECH || RIDERS || BORNES) || !linesReady) return; const go = (P, a, l) => { if (l.dataset.stop) return; P[P.length-1] = projW(mechPoint(a)); l.setAttribute('d', pathOf(P)); };
  LABELS.forEach(L => { if (L.ride && L.path) go(L.path, L.ride, L.line); }); NAMES.forEach(N => { if (N.paths) N.paths.forEach((P, k) => { if (N.rides && N.rides[k]) go(P, N.rides[k], N.lines[k]); }); });
  if (!RIDERS) return; BOXES.forEach(B => { if (B.ride && B.path) go(B.path, B.ride, B.line); }); if (LENS && LENS.ride && LENS.path()) LENS.rideTo(projW(mechPoint(LENS.ride)));
  // where a line would run into something, or its point is out of sight, it fades and comes back; nothing is led another way
  let stray = false; const fade = (o, a, span, set, P) => { const M0 = a && moverOf(a), on = !M0 || (span ? M0.v > span[0] - 0.03 && M0.v < span[1] + 0.03 : linesFrom !== 'page' || !P || wayClear(P)) && (!M0 || !MANY || !P || wayClear(P)) && !(M0 && fadedOut(a[3].slice(5))), was = o.fa ?? 1; o.fa = RM || dt === undefined ? (on ? 1 : 0) : clamp(was + (on ? 1 : -1)*dt/0.16, 0, 1); if (o.fa !== was) set(o.fa.toFixed(2)); if (!on) stray = true; };
  LABELS.forEach(L => fade(L, L.ride, L.span, v => { L.line.style.opacity = v; }, L.path)); NAMES.forEach(N => (N.rides || []).forEach((a, k) => { N.fades = N.fades || []; fade(N.fades[k] = N.fades[k] || {}, a, N.spans && N.spans[k], v => { N.lines[k].style.opacity = v; }, N.paths && N.paths[k]); }));
  if (LENS) fade(LENS.fader, LENS.ride, LENS.span, v => LENS.fadeLine(v), LENS.path());
  // a part that has come to rest somewhere else than this view was planned for (a switch that jumped, a lever the reader moved): the lines are placed once more, as after a turn
  const still = !SWEEP && Object.values(MOVERS).every(M0 => M0.mv.each ? M0.calm : Math.abs(M0.v - clamp(qInput(M0.mv.by), 0, 1)) < 0.01), off = stray || (linesFrom === 'page' && Object.values(MOVERS).some(M0 => apart(M0.mv, M0.v, M0.placed) > 0.1));
  strayT = still && off ? strayT + (dt || 0) : 0; if (strayT > 0.5){ strayT = 0; bump(); } }
let strayT = 0, restT = 0, WAY = null;
// a line that the page has laid itself was right where its part stood then: as the part goes on, is it still clear of every text, of
// the magnifier and of the other lines?
function wayClear(P){
  if (!WAY) return true; const lens = LENS && P === LENS.path(), hit = (r, m) => { for (let i=0;i<P.length-1;i++) if (ROUTE.hits(P[i], P[i+1], r, m)) return true; return false; };
  if (WAY.rects.some(r => hit(r, LINE.margin - 0.5))) return false; const c = WAY.circle; if (c) for (let i=0;i<P.length-1;i++) if (ROUTE.pointSeg(c, P[i], P[i+1]) < c[2] + (lens ? (i ? 5 : -1) : 5)) return false;
  const on = NAMES.filter(N => N.shown); if (on.some(N => !(N.paths || []).includes(P) && hit(N.r, LINE.margin - 0.5))) return false;
  return !LABELS.map(L => L.path).concat(LENS ? [LENS.path()] : [], ...on.map(N => N.paths.includes(P) ? [] : N.paths)).some(S => S && S !== P && ROUTE.lineGap(P, S) < LINE.apart - 0.5);
}
// new lines are laid when the parts between two positions have come to rest (at most 1.5 s later); once laid they go with them
function atRest(dt){ if (!RIDERS || !viewAnim && !cutAnim.to && (SWEEP || Object.values(MOVERS).every(M0 => M0.calm))){ restT = 0; return true; } restT += dt; return restT > 1.5; }
const carried = () => RIDERS && Object.values(MOVERS).some(M0 => apart(M0.mv, M0.v, M0.placed) > 0.02);
function endPoint(a, ids, k){ let beside = false; const q = pointOf(a), wp = a[3] ? mechPoint(a) : eWorld(q[0], q[1], q[2]*D2R), s = projW(wp); let v; return {p:s, k, a, p0:a[3] ? projW(mechPoint(a, planned(a))) : null, on:s[0] > 4 && s[0] < W - 4 && s[1] > 4 && s[1] < H - 4, known:() => v || (lax && beside ? true : v), seen(){ if (v === undefined){ v = this.on && ids.some(id => anchorVisible(id, wp)); if (v && SWELLING && !a[3] && ids.some(id => SWOLLEN[id]) && !ids.some(id => SWOLLEN[id] ? showsPart(id, wp) : id && !SWOLLEN[id])){ v = false; beside = true; } } return this.known(); }}; }
const farther = (e, p) => ({p:e.p, k:e.k + LINE.cost.moreFar*Math.hypot(e.p[0] - p[0], e.p[1] - p[1]), e});
function endSet(id, anchors, more){
  const own = anchors.map((a, i) => endPoint(a, [id], i*LINE.cost.otherAnchor)), rest = more.map(a => endPoint(a, [id], LINE.cost.morePoint));
  return {own, rest, list:deep => own.map(e => ({p:e.p, k:e.k, e})).concat(deep ? rest.map(e => own.length ? farther(e, own[0].p) : {p:e.p, k:e.k, e}) : [])};
}
function lensSet(sets){      // (never a point of a part that moves away: this line stands still)
  const t = LENS.target(), spot = endPoint(t.spot, t.zone, 0), near = LABELS.map((L, i) => !t.only && !t.named && t.zone.includes(L.id) ? sets[i].own.filter(e => !e.a[3] || moverOf(e.a)) : []).flat(), rest = (t.only ? [] : t.points).filter(a => !a[3] || moverOf(a)).map(a => endPoint(a, t.zone, LINE.cost.morePoint)); spot.always = true;
  const away = t.away && (opening || overview || stepIdx < 0);      // the step's own cut leaves it standing, the plain cut does not
  return {own:away ? near : [spot].concat(near), rest, list:deep => (away ? [] : [{p:spot.p, k:spot.known() === false ? LINE.cost.hiddenAnchor : 0, e:spot}]).concat(near.map(e => ({p:e.p, k:e.k + LINE.cost.otherAnchor, e})), deep ? rest.map(e => farther(e, spot.p)) : [])};
}
// which of the states the build has routed is on the page now, if any (the plain views, not turned, cut fully open)
function stateKey(){
  if (cutS < 0.995 || viewAnim || cutAnim.to || ZM.z !== 1) return null;
  const v = stepView(opening || overview || stepIdx < 0 ? -1 : stepIdx); if (Math.abs(az - v.az) > 1e-3 || Math.abs(el - v.el) > 1e-3 || Math.abs(pan - v.pan) > 1e-3) return null;
  return opening && (!RIDERS || eng.fuelOn) ? 'open' : stepIdx < 0 ? 'off' : (overview ? 'o' : 's') + stepIdx;
}
// the build's own routes for this state, when the page (its real text sizes, what can really be seen) agrees with them
function builtRoutes(jobs, world){
  const plan = DATA.routes && DATA.routes[stateKey()]; if (!plan) return null; let R = plan;      // margins are judged on the plan; with a crank the build has followed its lines through the whole turn
  if (MECH || RIDERS || BORNES) R = Object.assign({}, R, {labels:R.labels.map((P, i) => jobs.labels[i] ? atPlan(P, jobs.labels[i].set.own.concat(jobs.labels[i].set.rest)) : P)});
  if (RIDERS){ if (jobs.lens) R.lens = atPlan(R.lens, jobs.lens.set.own.concat(jobs.lens.set.rest)); R.boxes = R.boxes.map((P, i) => jobs.boxes[i] ? atPlan(P, jobs.boxes[i].set.own.concat(jobs.boxes[i].set.rest)) : P);
    // come to rest where a line of this plan is not right: the page looks for its own
    const S = plan.spans, out = (P, J, sp) => { const a = P && sp && rideOf(P, J.set.own.concat(J.set.rest)), M0 = a && moverOf(a); return M0 && (M0.v < sp[0] - 0.03 || M0.v > sp[1] + 0.03) && Math.abs(M0.v - clamp(qInput(M0.mv.by), 0, 1)) < 0.01; };
    if (S && !SWEEP && !HOLD && (R.labels.some((P, i) => out(P, jobs.labels[i], S.labels && S.labels[i])) || jobs.lens && out(R.lens, jobs.lens, S.lens))) return null; }
  // (whether a point can be seen changes as a crank turns: the build has judged it at this view's own crank angle)
  const fits = (P, J, P0) => P === null || (J && ROUTE.legal(P0 || P, J, world) && (J.set.own.concat(J.set.rest)).some((E, i) => Math.hypot(E.p[0] - P[P.length-1][0], E.p[1] - P[P.length-1][1]) < 1.5 && (MECH || E.a[3] || E.seen() || (J.lens && i === 0))));
  if (R.labels.length !== jobs.labels.length || !R.labels.every((P, i) => P ? fits(P, jobs.labels[i], plan.labels[i]) : (plan.hidden || []).includes(i)) || (jobs.lens ? !fits(R.lens, jobs.lens, RIDERS ? plan.lens : null) : R.lens !== null) || R.boxes.length !== jobs.boxes.length || !R.boxes.every((P, i) => fits(P, jobs.boxes[i], RIDERS ? plan.boxes[i] : null))) return null;
  const all = plan.labels.concat([plan.lens], plan.boxes).filter(P => P); for (let i=0;i<all.length;i++) for (let j=i+1;j<all.length;j++) if (ROUTE.lineGap(all[i], all[j]) < LINE.apart - 0.5) return null;
  return R;
}
function lineJobs(world){
  const labels = LABELS.map(L => { const r = textRect(L.el), n = Math.max(1, Math.round((r[3] - r[1])/17.955)); return {id:L.id, set:endSet(L.id, L.a, L.more), starts:textStarts(L.side, r, L.x + L.w*(L.lx || 0.3), n)}; });
  const lens = LENS ? {id:'lens', lens:LENS.circle, set:lensSet(labels.map(J => J.set)), starts:rimStarts(LENS.circle)} : null;
  const boxes = BOXES.filter(B => B.part).map(B => ({id:B.part, B, set:endSet(B.part, B.a, B.data.more || []), own:world.of[B.part], starts:boxStarts(world.of[B.part])}));
  return {labels, lens, boxes};
}
// routes as if every point could be seen, then asks about the points it chose, and tries again without those that cannot:
// a few rays instead of a hundred. A part none of whose first points can be seen is taken to be hidden
function pageRoutes(jobs, world){      // (a label whose every point lies beside its part now keeps the best of them)
  const R = wayRoutes(jobs, world); if (!SWELLING || R.labels.every(P => P)) return R; lax = true; try { return wayRoutes(jobs, world); } finally { lax = false; }
}
function wayRoutes(jobs, world){
  const all = jobs.labels.concat(jobs.lens ? [jobs.lens] : [], jobs.boxes); let R = null;
  for (const deep of [false, true]){
    for (let n=0;n<40;n++){
      all.forEach(J => { const l = J.set.list(deep).filter(x => x.e.on), blind = l.filter(x => x.e.known() === false && !x.e.always).length; J.ends = blind >= 5 ? l.filter(x => x.e.known() || x.e.always) : l.filter(x => x.e.known() !== false || x.e.always); J.ends.sort((a, b) => a.k - b.k); });
      R = ROUTE.page(jobs.labels, jobs.lens, jobs.boxes, world); let sure = true;
      all.forEach((J, i) => { const P = i < jobs.labels.length ? R.labels[i] : jobs.lens && i === jobs.labels.length ? R.lens : R.boxes[i - jobs.labels.length - (jobs.lens ? 1 : 0)]; if (!P) return; const x = J.ends.find(x => x.p === P[P.length-1]); if (x && x.e.known() === undefined && !x.e.seen()) sure = false; });
      if (sure) break;
    }
    if (R.labels.every(P => P) && R.boxes.every(P => P) && (!jobs.lens || (R.lens && R.lens.length < 4))) return R;
  }
  return R;
}
let linesFrom = '';
const pathOf = P => 'M' + P.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join('L');
const placeMs = [];   // how long the last placements took, for the checks
function placeLines(){
  const t0 = performance.now();
  camera.updateMatrixWorld(); engine.updateMatrixWorld(true);
  const world = lineWorld(), jobs = lineJobs(world), got = builtRoutes(jobs, world), R = got || pageRoutes(jobs, world); linesFrom = got ? 'build' : 'page';
  LABELS.forEach((L, i) => { L.path = R.labels[i]; L.ride = rideOf(L.path, jobs.labels[i].set.own.concat(jobs.labels[i].set.rest)); L.at = SWELLING ? endOf(L.path, jobs.labels[i].set.own.concat(jobs.labels[i].set.rest)) : null; L.vis = !!L.path; L.seen = L.vis || (jobs.labels[i].ends || []).length > 0; L.line.setAttribute('d', L.path ? pathOf(L.path) : ''); L.line.style.display = L.vis ? '' : 'none'; L.el.classList.toggle('hid', !L.vis); });
  if (LENS) LENS.route(R.lens);
  if (RIDERS){ const S = got && DATA.routes[stateKey()].spans || {}; LABELS.forEach((L, i) => { L.span = S.labels ? S.labels[i] : null; }); if (LENS){ LENS.ride = jobs.lens ? rideOf(R.lens, jobs.lens.set.own.concat(jobs.lens.set.rest)) : null; LENS.span = S.lens || null; } NAMES.forEach((N, i) => { N.spans = S.names ? S.names[i] : null; }); Object.values(MOVERS).forEach(M0 => { M0.placed = M0.v; });
    WAY = world; }
  BOXES.forEach(B => { B.path = null; B.vis = false; }); jobs.boxes.forEach((J, i) => { const B = J.B; B.path = R.boxes[i]; B.vis = !!B.path; B.seen = B.vis || (J.ends || []).length > 0; B.line.setAttribute('d', B.path ? pathOf(B.path) : ''); if (RIDERS) B.ride = rideOf(B.path, J.set.own.concat(J.set.rest)); });
  if (NAMES.length){ placeNames(world, LABELS.map(L => L.path).concat(LENS ? [LENS.path()] : [], BOXES.map(B => B.path))); showNames(); }
  placeMs.push(performance.now() - t0); if (placeMs.length > 400) placeMs.shift();
  linesReady = true; linesKey = LENS ? LENS.key() : '';
  stopLines();
  if (RIDERS) rideLines();   // a line that is not right where its part stands now starts faded
}
// with the cutaway shut, the magnifier's line to something inside ends where it comes to the case; it does not run on across it
// (a label whose part is covered then turns pale and has no line: see anchorVisible)
function stopLines(){
  const shut = shutUp() && Object.keys(CUT_BOX).length > 0, l = LENS && LENS.line, P = LENS && LENS.path(); if (!l || !P) return; delete l.dataset.stop; if (!shut) return;
  const skins = pickables.filter(o => o.visible && (o.userData.outer || o.userData.gone)), at = new T.Vector2(), hit = p => { at.set((p[0] - VR.x)/VR.w*2 - 1, 1 - (p[1] - VR.y)/VR.h*2); ray.setFromCamera(at, camera); ray.near = 0; ray.far = Infinity; return ray.intersectObjects(skins, false).find(h => { const m = Array.isArray(h.object.material) ? h.object.material[0] : h.object.material; return !(m.userData.holed && cutAway(h)); }); };
  const h = hit(P[P.length-1]); if (!h || ray.intersectObjects(pickables.filter(o => o.visible && !skins.includes(o) && !o.userData.air), false).some(q => q.distance < h.distance)) return;
  for (let i=0;i<P.length-1;i++){ const a = P[i], b = P[i+1], on = t => [a[0] + (b[0] - a[0])*t, a[1] + (b[1] - a[1])*t]; for (let k=1;k<=14;k++) if (hit(on(k/14))){ let x = (k - 1)/14, y = k/14; for (let j=0;j<5;j++){ const m = (x + y)/2; if (hit(on(m))) y = m; else x = m; }
    l.dataset.stop = '1'; l.setAttribute('d', pathOf(P.slice(0, i + 1).concat([on(y)]))); return; } }
}
// the twin of the build's rule: no line within the margin of any text, through the magnifier, or against another line
function lineProblems(){
  const world = lineWorld(), bad = [], all = LABELS.map(L => [L.id, L.fa === 0 ? null : L.path, null]).concat(LENS ? [['the magnifier', LENS.fader.fa === 0 ? null : LENS.path(), LENS.circle]] : [], BOXES.filter(B => B.part && pinned === B.part).map(B => ['box ' + B.data.title, B.path, null, world.of[B.part]])).filter(q => q[1]);
  all.forEach(([n, P, lens, own]) => { world.rects.forEach(r => { if (r === own) return; for (let i=0;i<P.length-1;i++) if (ROUTE.hits(P[i], P[i+1], r, LINE.margin - 0.5)){ bad.push('line of ' + n + ' / text at ' + r.map(Math.round)); break; } });
    if (world.circle) for (let i=0;i<P.length-1;i++) if (ROUTE.pointSeg(world.circle, P[i], P[i+1]) < world.circle[2] + (lens ? (i ? 5 : -1) : 5)){ bad.push('line of ' + n + ' / the magnifier'); break; } });
  for (let i=0;i<all.length;i++) for (let j=i+1;j<all.length;j++) if (ROUTE.lineGap(all[i][1], all[j][1]) < LINE.apart - 1) bad.push('line of ' + all[i][0] + ' / line of ' + all[j][0]);
  // the small labels: no line over one of them, theirs over no text and no other line (the prongs of a fork leave from one point)
  const on = NAMES.filter(N => N.shown && !(N.fades || []).some(q => q.fa === 0)), over = (P, r) => { for (let i=0;i<P.length-1;i++) if (ROUTE.hits(P[i], P[i+1], r, LINE.margin - 0.5)) return true; return false; };
  on.forEach((N, i) => { all.forEach(([n, P]) => { if (over(P, N.r)) bad.push('line of ' + n + ' / the name ' + N.name); });
    N.paths.forEach(P => { if (world.rects.some(r => over(P, r)) || on.some(o => o !== N && over(P, o.r))) bad.push('line of the name ' + N.name + ' / a text'); if (world.circle && P.slice(1).some((q, k) => ROUTE.pointSeg(world.circle, P[k], q) < world.circle[2] + 5)) bad.push('line of the name ' + N.name + ' / the magnifier');
      all.forEach(([n, S]) => { if (ROUTE.lineGap(P, S) < LINE.apart - 1) bad.push('line of the name ' + N.name + ' / line of ' + n); }); on.slice(i + 1).forEach(o => o.paths.forEach(S => { if (ROUTE.lineGap(P, S) < LINE.apart - 1) bad.push('line of the name ' + N.name + ' / line of the name ' + o.name); })); }); });
  return bad;
}

/* ---------------- flows: fine streaks carried through the drawing ----------------
   Short comet lines ride along each flow's passage (between its inner and outer radius tables), all round the
   axis. The depth buffer hides them behind metal, so they show through the cut and in the open air. A gas flow
   turns from cold to hot along its heat table as the heat quantity rises. */
let stepBlend = 1;
function zoneW(step, flow, s){
  if (step < 0) return 1;
  const z = STEPS[step].flows || []; let w = LOOK.flow.base;
  for (const e of z) if (e.flow === flow) w = Math.max(w, LOOK.flow.base + (1 - LOOK.flow.base)*smooth((s - (e.from ?? -1e9) + 1)/2)*smooth(((e.to ?? 1e9) + 1 - s)/2));
  return w;
}
const FLOWS = DATA.flows || [];
// a pinned part strengthens the flows it claims (all of a flow it owns, or a stretch of one) and quietens the rest
function flowZone(F, s){
  const em = emphId();
  let z = zoneW(stepIdx, F.id, s);
  if (stepBlend < 1 && prevStep !== stepIdx) z = zoneW(prevStep, F.id, s) + (z - zoneW(prevStep, F.id, s))*stepBlend;
  if (!em) return z;
  const owner = FLOWS.find(G => (G.parts || []).some(c => c.part === em && c.from === undefined && c.to === undefined));
  const mine = (F.parts || []).find(c => c.part === em && s >= (c.from ?? -1e9) && s <= (c.to ?? 1e9));
  if (owner) return owner === F ? 1 : LOOK.flow.base;
  if (mine) return 1;
  return Math.min(z, 0.6);
}
const LOFTS = [];
DATA.parts.forEach(pp => (pp.shapes || []).forEach(sh => { if (sh.type === 'loft' && !sh.auto) LOFTS.push(sh); }));
function LOFT_WARP(s, u, ph){
  for (const sh of LOFTS){
    const st = sh.sections; if (s < st[0].s || s > st[st.length-1].s + (st[st.length-1].s - st[0].s)*0.6) continue;
    let k = 0; while (k < st.length - 2 && s > st[k+1].s) k++;
    const A = st[k], B = st[Math.min(k+1, st.length-1)], t = clamp((s - A.s)/Math.max(B.s - A.s, 1e-6), 0, 1), e = t*t*(3-2*t);
    const w = A.w + (B.w - A.w)*e - sh.thickness, h = A.h + (B.h - A.h)*e - sh.thickness, rd = (A.round ?? 1) + ((B.round ?? 1) - (A.round ?? 1))*e;
    const n = 2 + (1 - rd)*6, c = Math.cos(ph), sn = Math.sin(ph), x = h*Math.sign(sn)*Math.pow(Math.abs(sn), 2/n), z = w*Math.sign(c)*Math.pow(Math.abs(c), 2/n);
    const r0 = Math.max(w, h), k2 = Math.min(1, u)*(s > st[st.length-1].s ? 1 + (s - st[st.length-1].s)/Math.max(r0*6, 1e-6) : 1);
    return [x*k2*0.92, s, z*k2*0.92];
  }
  return null;
}
// how strong a streak is at s of a flow that goes from a to b: it comes in over 2 and goes out over 2.5 (a ray of light over 0.4).
// On a short way both together take no more than two thirds of it, so that it shows (outline.flow_ends counts the same)
function flowEnds(s, a, b, ray){ const o = ray ? 0.4 : 2.5, k = Math.min(1, (b - a)/1.5/(2 + o)) || 1; return smooth((s - a)/(2*k))*smooth((b - s)/(o*k)); }
const STREAKS = FLOWS.length ? (function(){
  const F = LOOK.flow;
  const lanes = {};
  FLOWS.forEach(fl => {
    if (fl.path){   // a flow along a line (current in a wire, water in a pipe): positions are lengths along it
      const pts = fl.path.map(pointOf);
      for (let i=1;i<pts.length;i++){ while (pts[i][2] - pts[i-1][2] > 180) pts[i][2] -= 360; while (pts[i][2] - pts[i-1][2] < -180) pts[i][2] += 360; }
      const V = pts.map(p => eLocal(p[0], p[1], p[2]*D2R)), cum = [0];
      for (let i=1;i<V.length;i++) cum.push(cum[i-1] + V[i].distanceTo(V[i-1]));
      const Lt = cum[cum.length-1] || 1;
      const at = s => { s = clamp(s, 0, Lt); let i = 1; while (i < cum.length-1 && cum[i] < s) i++; const k = (s - cum[i-1])/((cum[i] - cum[i-1]) || 1), a = V[i-1], b = V[i]; return [a.x + (b.x - a.x)*k, a.y + (b.y - a.y)*k, a.z + (b.z - a.z)*k]; };
      const vv = typeof fl.speed === 'number' ? fl.speed : 1, turns = fl.sharp ? V.map((v, i) => i && i < V.length - 1 && V[i+1].clone().sub(v).normalize().dot(v.clone().sub(V[i-1]).normalize()) < 0.9995 ? cum[i] : -1).filter(x => x >= 0) : null;      // (a ray of light is straight between two of these)
      lanes[fl.id] = {fl, turns, s0:0, s1:Lt, v:Array.isArray(fl.speed) ? fl.speed : [[0, vv], [Lt, vv]], at};
    } else lanes[fl.id] = {fl, s0:fl.from, s1:fl.to, v:Array.isArray(fl.speed) ? fl.speed : [[fl.from, typeof fl.speed === 'number' ? fl.speed : 1], [fl.to, typeof fl.speed === 'number' ? fl.speed : 1]], band:s => [interp(fl.inner, s), interp(fl.outer, s)]};
  });
  const P = [];
  let seed = 7; const rnd = () => { seed = (seed*16807) % 2147483647; return (seed - 1)/2147483646; };
  FLOWS.forEach(fl => {
    const L = lanes[fl.id], n = fl.count || 192;
    if (L.at){ for (let k=0;k<n;k++) P.push({ln:fl.id, ph:0, f:fl.spread ? rnd()*2 - 1 : 0, s:(k + 0.5)/n*(L.s1 - L.s0)}); return; }
    const nf = F.across, per = F.per, nph = Math.round(n/(nf*per));
    for (let a=0;a<nph;a++) for (let b=0;b<nf;b++){
      const ph = (a + 0.5*(b % 2))*TAU/nph, f = (b + 0.5)/nf, s0 = rnd()*(L.s1 - L.s0);
      for (let k=0;k<per;k++) P.push({ln:fl.id, ph, f, s:L.s0 + (s0 + k*(L.s1 - L.s0)/per) % (L.s1 - L.s0)});
    }
  });
  const N = P.length;
  const VS = `
attribute vec3 tail; attribute vec3 head; attribute vec2 corner; attribute vec4 rgba; attribute float wid;
uniform vec2 res; varying vec4 vC; varying float vS;
void main(){
  vec4 a = projectionMatrix * modelViewMatrix * vec4(tail, 1.0);
  vec4 b = projectionMatrix * modelViewMatrix * vec4(head, 1.0);
  vec2 d = (b.xy/b.w - a.xy/a.w) * res; float l = length(d); d = l > 1e-4 ? d/l : vec2(1.0, 0.0);
  vec4 p = mix(a, b, corner.x);
  p.xy += vec2(-d.y, d.x) * corner.y * (wid + 1.0) / res * p.w;
  vC = vec4(rgba.rgb, rgba.a * corner.x * corner.x); vS = corner.y;
  gl_Position = p;
}`;
  const FS = `varying vec4 vC; varying float vS;
void main(){
  gl_FragColor = vec4(vC.rgb, vC.a * (1.0 - smoothstep(0.45, 1.0, abs(vS))));
  #include <colorspace_fragment>
}`;
  const g = new T.BufferGeometry(), A = n => new T.BufferAttribute(new Float32Array(4*N*n), n).setUsage(T.DynamicDrawUsage);
  const tail = A(3), head = A(3), rgba = A(4), wid = A(1), corner = new T.BufferAttribute(new Float32Array(4*N*2), 2), idx = [];
  for (let i=0;i<N;i++){ [[0,-1],[0,1],[1,-1],[1,1]].forEach((c, k) => corner.setXY(4*i+k, c[0], c[1])); const b = 4*i; idx.push(b, b+2, b+1, b+1, b+2, b+3); }
  g.setAttribute('position', tail); g.setAttribute('tail', tail); g.setAttribute('head', head); g.setAttribute('corner', corner);
  g.setAttribute('rgba', rgba); g.setAttribute('wid', wid); g.setIndex(idx);
  const mat = new T.ShaderMaterial({uniforms:{res:RES}, vertexShader:VS, fragmentShader:FS, transparent:true, depthWrite:false});
  const mesh = new T.Mesh(g, mat); mesh.frustumCulled = false; mesh.renderOrder = 2; engine.add(mesh);
  const hot = new T.Color(F.col.hot), c = new T.Color();
  const colOf = {}; FLOWS.forEach(fl => { colOf[fl.id] = new T.Color(F.col[fl.kind] || F.col.cold); });
  return {
    mesh,
    advance(dt){ P.forEach(p => { const L = lanes[p.ln]; p.s += dt*6*(Q[L.fl.rate] || 0)*interp(L.v, p.s)*(L.fl.back ? -1 : 1); if (p.s > L.s1) p.s = L.s0 + (p.s - L.s1) % (L.s1 - L.s0); else if (p.s < L.s0) p.s = L.s1 - (L.s0 - p.s) % (L.s1 - L.s0); }); },
    draw(){
      P.forEach((p, i) => {
        const L = lanes[p.ln], fl = L.fl, v = interp(L.v, p.s), s1 = p.s, ray = fl.kind === 'light', s0 = Math.max(ray ? (L.turns ? L.turns.reduce((a, x) => x < p.s ? x : a, L.s0) : L.s0) : -1e9, p.s - F.len*(ray ? 3.2 : 1)*v*(fl.back ? -1 : 1)), rate = Q[fl.rate] || 0;
        // spread: streaks side by side across a wide pipe, in the plane that faces the reader
        const pt = L.at && fl.spread ? s0 => { const s = clamp(s0, L.s0, L.s1), q = L.at(s), e = L.at(Math.min(s + 0.1, L.s1)), b = L.at(Math.max(s - 0.1, L.s0)), x = e[0] - b[0], y = e[1] - b[1], l = Math.hypot(x, y) || 1, w = fl.spread*p.f; return [q[0] - y/l*w, q[1] + x/l*w, q[2]]; } : L.at ? L.at : s => { const b = L.band(s), r = b[0] + (b[1] - b[0])*p.f, w = LOFT_WARP(s, r/Math.max(b[1], 1e-6), p.ph);
          return w || [r*Math.sin(p.ph), s, r*Math.cos(p.ph)]; };
        const h = pt(s1), t = pt(s0);
        const z = flowZone(fl, s1), ends = flowEnds(s1, L.s0, L.s1, ray)*(fl.entry !== undefined && s1 < fl.entry ? F.open : 1);
        const a = smooth(rate/0.06)*ends*((ray ? 0.3 : F.rest) + (F.on - (ray ? 0.3 : F.rest))*clamp((z - F.base)/(1 - F.base), 0, 1));     // (rays of light are long and never quite fade: they are drawn as lines, not as a stream)
        c.copy(colOf[fl.id]);
        if (fl.kind === 'gas' && fl.heat) c.lerp(hot, clamp(interp(fl.heat.along, s1)*(Q[fl.heat.by] || 0), 0, 1));
        else if (fl.kind === 'hot') c.copy(hot);
        for (let k=0;k<4;k++){ const j = 4*i+k; tail.setXYZ(j, t[0], t[1], t[2]); head.setXYZ(j, h[0], h[1], h[2]); rgba.setXYZW(j, c.r, c.g, c.b, a); wid.setX(j, F.w[fl.kind] ?? 1.05); }
      });
      tail.needsUpdate = head.needsUpdate = rgba.needsUpdate = wid.needsUpdate = true;
    }
  };
})() : null;
// a thin red arrow: a line with a small filled head (force and motion marks)
function fineArrow(pts, col, op, w, hl, hw){
  let L = 0; for (let i=1;i<pts.length;i++) L += Math.hypot(pts[i][0]-pts[i-1][0], pts[i][1]-pts[i-1][1]);
  if (L < 2) return '';
  hl = Math.min(hl, L*0.5);
  const S = [pts[0]]; let acc = 0, cutL = L - hl;
  for (let i=1;i<pts.length;i++){ const d = Math.hypot(pts[i][0]-pts[i-1][0], pts[i][1]-pts[i-1][1]);
    if (acc + d >= cutL){ const t = (cutL - acc)/(d || 1); S.push([pts[i-1][0] + (pts[i][0]-pts[i-1][0])*t, pts[i-1][1] + (pts[i][1]-pts[i-1][1])*t]); break; }
    acc += d; S.push(pts[i]); }
  const tip = pts[pts.length-1], base = S[S.length-1]; let dx = tip[0]-base[0], dy = tip[1]-base[1]; const l = Math.hypot(dx, dy) || 1; dx /= l; dy /= l;
  const f = p => p[0].toFixed(1)+','+p[1].toFixed(1);
  return '<path d="M'+S.map(f).join('L')+'" fill="none" stroke="'+col+'" stroke-width="'+w+'" stroke-linecap="round" stroke-linejoin="round" opacity="'+op.toFixed(2)+'"/>'
    + '<path d="M'+f(tip)+'L'+f([base[0]-dy*hw/2, base[1]+dx*hw/2])+'L'+f([base[0]+dx*hl*0.18, base[1]+dy*hl*0.18])+'L'+f([base[0]+dy*hw/2, base[1]-dx*hw/2])+'Z" fill="'+col+'" opacity="'+op.toFixed(2)+'"/>';
}
// the step's force and motion marks over the hero, in red: turning arcs and a push
// where a window crosses the outline of the hull, that outline stays as one thin line: the edge of the skin taken away
let goneKey = '', goneNow = '';
function goneLines(){
  const key = [az, el, pan, ZM.z, ZM.x, ZM.y, ZM.dist, WINDOWED.map(S => S.win.open.value.x), overview || opening || stepIdx < 0].join(); if (key === goneKey) return goneNow; goneKey = key;
  let out = ''; const inv = engine.matrixWorld.clone().invert(), e = camera.position.clone().applyMatrix4(inv), A = Math.hypot(e.x, e.z), pe = Math.atan2(e.x, e.z), near = pickables.filter(o => !o.isInstancedMesh && !shells.some(S => S.mesh === o || S.cap === o) && !(o.material.userData && o.material.userData.clear));
  const free = p => { const w = p.clone().applyMatrix4(engine.matrixWorld), d = w.clone().sub(camera.position), L = d.length(); ray.set(camera.position, d.normalize()); ray.near = 0; ray.far = L - 0.02; return !ray.intersectObjects(near, false).length; };
  WINDOWED.forEach(S => { const W = S.win, f = W.open.value.x, op = smooth((f - 0.5)/0.5)*(overview || opening || stepIdx < 0 ? 0.8 : 0.5); if (op < 0.02 || S.inner) return;
    W.list.forEach(w => [1, -1].forEach(sg => { let run = []; const flush = () => { if (run.length > 1) out += '<path d="' + pathOf(run) + '" fill="none" stroke="#33363f" stroke-width="0.9" stroke-opacity="' + op.toFixed(2) + '"/>'; run = []; }, N = 40, h = 1e-3*(w.s1 - w.s0);
      for (let i=0;i<=N;i++){ const s = w.s0 + (w.s1 - w.s0)*i/N, r = wallPair(W.loop, s)[0], k = (wallPair(W.loop, s + h)[0] - wallPair(W.loop, s - h)[0])/(2*h), c = (r + k*(e.y - s))/A; if (Math.abs(c) >= 1){ flush(); continue; }
        const ph = pe + sg*Math.acos(c); if (inWindow(W, s, ph) && free(eLocal(r, s, ph))) run.push(projE(r, s, ph)); else flush(); } flush(); })); });
  return goneNow = out;
}
function drawArrows(){
  if (STREAKS) STREAKS.draw();
  let html = WINDOWED.length ? goneLines() : '';
  const TU = LOOK.turn, run = smooth(runningQ()*10); if (ZM.home) lookAtMarks();
  STEPS.forEach((S, k) => {
    if (!S.marks || !S.marks.length) return;
    const w0 = (stepIdx === k ? stepBlend : (prevStep === k ? 1 - stepBlend : 0))*run;
    if (w0 <= 0.02) return;
    S.marks.forEach(mk => {
      const w = (mk.by ? w0*clamp(Q[mk.by] || 0, 0, 1) : w0)*(ZM.home ? mk.__seen ?? 1 : 1); if (w <= 0.02) return;
      if (mk.type === 'push'){ const a = pointOf(mk.from), b = pointOf(mk.to); html += fineArrow([projE(a[0], a[1], a[2]*D2R), projE(b[0], b[1], b[2]*D2R)], TU.col, w, TU.push[0], TU.push[1], TU.push[2]); }
      else { const pts = []; for (let i=0;i<=24;i++){ const ph = (mk.from + (mk.to - mk.from)*i/24)*D2R; pts.push(mk.about ? projW(eLocal(radius(mk.r, mk.s), mk.s, ph).applyMatrix4(MECH.frame(mk.about)).applyMatrix4(engine.matrixWorld)) : projE(radius(mk.r, mk.s), mk.s, ph)); } html += fineArrow(pts, TU.col, w, TU.w, TU.hl, TU.hw); }
    });
  });
  $('arrows').innerHTML = html;
}
// the red marks are drawn over the machine, for the side that the page shows. Once the reader has turned it, a mark shows as far
// as it could be seen from there: one that the machine now hides fades, and comes back with the page's view
let marksKey = '', marksT = 0, marksAt = 0;
function markPoints(mk){
  if (mk.type === 'push'){ const a = pointOf(mk.from), b = pointOf(mk.to); return [0.1, 0.5, 0.9].map(u => eWorld(a[0] + (b[0] - a[0])*u, a[1] + (b[1] - a[1])*u, (a[2] + (b[2] - a[2])*u)*D2R)); }
  const F = mk.about ? MECH.frame(mk.about) : null, r = radius(mk.r, mk.s); return [0.05, 0.3, 0.55, 0.8, 1].map(u => { const p = eLocal(r, mk.s, (mk.from + (mk.to - mk.from)*u)*D2R); return (F ? p.applyMatrix4(F) : p).applyMatrix4(engine.matrixWorld); });
}
function lookAtMarks(){
  const now = clock(), key = [stepIdx, az.toFixed(2), el.toFixed(2)].join(), list = STEPS.flatMap((S, k) => k === stepIdx && S.marks ? S.marks : []);
  if (key !== marksKey && now - marksT > 60 && list.length){ marksT = now; if (marksAt >= list.length - 1) marksKey = key;
    const behind = Math.cos(az - ZM.home.az) < 0.1;
    const near = pickables.filter(o => !o.isInstancedMesh), mk = list[marksAt = (marksAt + 1) % list.length];      // one mark at a time; blades are too many to ask, and never all that stands in the way
    { const P = markPoints(mk), free = P.map(p => { const d = p.clone().sub(camera.position), L = d.length(); ray.set(camera.position, d.normalize()); ray.near = 0; ray.far = L - 0.02*EXTENT.R;
        return !ray.intersectObjects(near, false).some(h => !h.object.userData.air && !(h.object.userData.outer && !shellPick) && !cutAway(h) && blocks(h.object)); }).filter(Boolean).length/P.length;
      // a mark that lies inside a solid (on the axis of a piston) is in nobody's sight: it goes with the side it was drawn for
      if (mk.__open === undefined) mk.__open = free; mk.__want = mk.__open > 0.3 ? Math.min(1, free/mk.__open) : behind ? 0 : 1; } }
  list.forEach(mk => { const s = mk.__seen ?? 1; mk.__seen = s + ((mk.__want ?? 1) - s)*0.2; });
}

/* ---------------- fun facts: one short sentence, a picture that carries it, and where it comes from ---------------- */
const FACTS = DATA.facts || [];
function factFor(id){ return id ? FACTS.findIndex(f => f.part === id) : -1; }
const factCard = $('fact');
let factShown = -1, factLayer = 0, factReturn = 0, factSel = null, overCard = false;
if (!FACTS.length) factCard.remove();
else {
  if (RM) factCard.classList.add('rm');
  FACTS.forEach((F, i) => {
    const b = document.createElement('button'); b.type = 'button'; b.setAttribute('aria-label', word('factOf', {i:i + 1, n:FACTS.length})); b.innerHTML = '<i></i>';
    b.addEventListener('click', e => { e.stopPropagation(); factReturn = 0; showFact(i); });
    $('factDots').appendChild(b);
  });
  if (FACTS.length < 2) $('factDots').style.visibility = 'hidden';
  factCard.addEventListener('mouseenter', () => { overCard = true; });
  factCard.addEventListener('mouseleave', () => { overCard = false; });
}
function factHTML(i){ const F = FACTS[i], src = '<p class="src">'+esc(word('source'))+'<a href="'+esc(F.source.url)+'" target="_blank" rel="noopener">'+esc(F.source.name)+'</a></p>';
  return '<p>'+esc(F.text)+'</p>'+src; }
const FACT_PIC = FACTS.map((F, i) => picCanvas(F, PICW[2], 'factpic', 'fact ' + (i + 1)));
// a story with a surprise is a fun fact; a plain, useful one says so
const KICK = {fun:word('didYouKnow'), info:word('goodToKnow')};
function setKick(i){ const t = KICK[FACTS[i].kind || 'fun']; factCard.querySelector('.kick b').textContent = t; factCard.setAttribute('aria-label', t); }
function showFact(i){
  if (i === factShown || !FACTS.length) return;
  factShown = i;
  const L = [$('factA'), $('factB')], next = L[1 - factLayer], cur = L[factLayer];
  next.innerHTML = factHTML(i); next.appendChild(FACT_PIC[i]); next.dataset.idx = i; setKick(i);
  next.classList.add('on'); next.removeAttribute('aria-hidden');
  cur.classList.remove('on'); cur.setAttribute('aria-hidden', 'true');
  factLayer = 1 - factLayer;
  [...$('factDots').children].forEach((b, k) => { b.classList.toggle('on', k === i); b.setAttribute('aria-pressed', k === i ? 'true' : 'false'); });
}
if (FACTS.length){ $('factA').innerHTML = factHTML(0); $('factA').appendChild(FACT_PIC[0]); $('factA').dataset.idx = 0; setKick(0); factShown = 0; factLayer = 0;
  [...$('factDots').children].forEach((b, k) => { b.classList.toggle('on', k === 0); b.setAttribute('aria-pressed', k === 0 ? 'true' : 'false'); }); }
// a click keeps a part selected; hovering never changes the card
const cardSel = () => pinned;
// with nothing picked, a step shows the fact about its own part when there is one
const stepFactPart = () => (stepIdx >= 0 && !overview) ? (STEPS[stepIdx].zone.find(id => factFor(id) >= 0) || null) : null;
function updateFact(now){
  if (!FACTS.length) return;
  const sel = cardSel() || stepFactPart();
  if (sel !== factSel){
    factSel = sel;
    const f = factFor(sel);
    if (f >= 0){ factReturn = 0; showFact(f); }
    else if (!sel) factReturn = now + (RM ? 0 : 700);   // back to the headline fact after a moment
  }
  if (factReturn && now >= factReturn && !overCard){ factReturn = 0; showFact(0); }
}

/* ---------------- step thumbnails ----------------
   A step's own picture when the data gives one; otherwise drawn from the subject itself: its side outline, the
   step's parts in yellow, and the step's mark. */
const AUTO_THUMB = (function(){
  // the side envelope of each part from its turned shapes: [[s, rmax], ...]
  const env = {}, bins = 40, s0 = EXTENT.s0, s1 = EXTENT.s1, ds = (s1 - s0)/bins || 1;
  DATA.parts.forEach(p => { const e = new Array(bins + 1).fill(0);
    (p.shapes || []).forEach(sh => { if (sh.type !== 'revolve' && sh.type !== 'lathe' && sh.type !== 'blades') return;
      if (sh.type === 'blades'){ (Array.isArray(sh.at) ? sh.at : [sh.at]).forEach(s => { const i = Math.round((s - s0)/ds); if (i >= 0 && i <= bins) e[i] = Math.max(e[i], radius(sh.tip, s)); }); return; }
      const pts = sh.profile; for (let i=0;i<pts.length;i++){ const a = pts[i], b = pts[(i+1)%pts.length];
        const n = Math.max(2, Math.ceil(Math.abs(b[1]-a[1])/ds*2)); for (let j=0;j<=n;j++){ const t = j/n, s = a[1] + (b[1]-a[1])*t, r = a[0] + (b[0]-a[0])*t, k = Math.round((s - s0)/ds); if (k >= 0 && k <= bins) e[k] = Math.max(e[k], r); } } });
    env[p.id] = e; });
  const all = new Array(bins + 1).fill(0); Object.values(env).forEach(e => e.forEach((r, i) => { all[i] = Math.max(all[i], r); }));
  const X = i => 6 + i*(86/bins), Y = r => r/(EXTENT.R || 1)*22;
  const shape = (e, fill, stroke, op) => { const top = [], bot = []; e.forEach((r, i) => { if (r <= 0) return; top.push([X(i), 28 - Y(r)]); bot.push([X(i), 28 + Y(r)]); });
    if (top.length < 2) return ''; return '<path d="'+B4.P(top.concat(bot.reverse()))+'Z" fill="'+fill+'" stroke="'+stroke+'" stroke-width="1" opacity="'+op+'"/>'; };
  return i => {
    let s = shape(all, 'url(#b4shell)', '#5d7499', 1);
    STEPS[i].zone.forEach(id => { if (env[id]) s += shape(env[id], 'url(#b4yel)', '#b07a06', 1); });
    const m = STEPS[i].mark;
    if (m === 'in') s += B4.arrow([[-3, 28], [14, 28]], 7, 8, 7, 12, 'sky', {w:1.3});
    else if (m === 'out') s += B4.arrow([[86, 28], [101, 28]], 7, 9, 7, 12, 'hot', {w:1.3});
    else if (m === 'turn') s += B4.turn(50, 28, 8.5, 18, 120, 240, 5, 'red', {w:1.3});
    else if (m === 'heat') s += '<ellipse cx="50" cy="28" rx="16" ry="12" fill="url(#b4glow)"/>';
    else if (m === 'squeeze') s += B4.arrow([[-3, 28], [20, 28], [44, 28]], 15, 5, 7, 10, 'sky', {w:1.3});
    return s;
  };
})();
function thumbSvg(i){ return STEPS[i].thumb ? PIC.render(STEPS[i].thumb) : AUTO_THUMB(i); }
const timeline = $('timeline');
STEPS.forEach((S, i) => {
  const b = document.createElement('button'); b.type = 'button'; b.className = 'thumb'; b.dataset.block = 'step'+(i+1);
  b.setAttribute('aria-label', word('step', {n:i + 1, name:S.name}));
  const vb = S.thumb ? S.thumb.view.join(' ') : '-2 2 102 52';
  b.innerHTML = '<svg viewBox="'+vb+'" aria-hidden="true">'+thumbSvg(i)+'</svg><span><b>'+(i+1)+'</b>'+esc(S.name)+'</span>';
  b.addEventListener('click', () => { stopPlay(); goStep(i); });
  timeline.appendChild(b);
});

/* ---------------- the control and the gauges ---------------- */
const LV = {top:12, bot:112, x:16};
const leverY = l => LV.bot - (LV.bot - LV.top)*l;
const DL = DRV.labels || [word('off'), word('idle'), word('full')];
$('thrT').textContent = POS ? POS.name : DRV.name;
const SWITCH = DRV.kind === 'switch';
function drawSwitch(){
  const on = eng.fuelOn, k = clamp(eng.lever/Math.max(START_L, 1e-6), 0, 1), y = LV.bot - 22 - (LV.bot - LV.top - 44)*k;
  let s = '<rect x="'+(LV.x-9)+'" y="'+(LV.top+6)+'" width="18" height="'+(LV.bot-LV.top-12)+'" rx="9" fill="'+(on ? '#e9f3e4' : '#f4f4f7')+'" stroke="#8d8d95" stroke-width="0.8"/>';
  [[LV.top+16, DL[DL.length-1]], [LV.bot-16, DL[0]]].forEach(([ty, t]) => { s += '<text x="'+(LV.x+18)+'" y="'+(ty+4).toFixed(1)+'" font-size="12" fill="#6e6e6e" font-family="inherit">'+esc(t)+'</text>'; });
  s += '<circle cx="'+LV.x+'" cy="'+(y+1.2).toFixed(1)+'" r="8" fill="#2c2838" opacity="0.18"/>';
  s += '<circle cx="'+LV.x+'" cy="'+y.toFixed(1)+'" r="8" fill="url(#b3metal)" stroke="#4a4656" stroke-width="0.7"/>';
  $('leverSvg').innerHTML = s;
  const lv = $('lever'); lv.setAttribute('role', 'switch'); lv.setAttribute('aria-checked', on ? 'true' : 'false');
  lv.setAttribute('aria-valuenow', Math.round(eng.lever*100)); lv.setAttribute('aria-valuetext', lower(on ? DL[DL.length-1] : DL[0]));
}
// the slider of a position: a tick and a name at each stop, the first at the foot; no off and no idle
let posDrawn = '';
function drawPosition(){
  const y = leverY(POS.k), key = y.toFixed(1); if (key === posDrawn) return; posDrawn = key;
  const near = POS.stops.reduce((a, b) => Math.abs(b[1] - POS.k) < Math.abs(a[1] - POS.k) ? b : a), at = Math.abs(near[1] - POS.k) < 0.02, i = POS.stops.findIndex(s => s[1] > POS.k), lv = $('lever');
  let s = '<rect x="'+(LV.x-4.5)+'" y="'+(LV.top-6)+'" width="9" height="'+(LV.bot-LV.top+12)+'" rx="4.5" fill="#f4f4f7" stroke="#8d8d95" stroke-width="0.8"/>';
  s += '<rect x="'+(LV.x-1.2)+'" y="'+(LV.top-2)+'" width="2.4" height="'+(LV.bot-LV.top+4)+'" rx="1.2" fill="#6a6874"/>';
  POS.stops.forEach(([n, k]) => { const ty = leverY(k), on = at && near[1] === k;
    s += '<path d="M'+(LV.x+12)+','+ty.toFixed(1)+' L'+(LV.x+17)+','+ty.toFixed(1)+'" stroke="#7a7a82" stroke-width="0.8"/>';
    s += '<text data-stop="'+k+'" x="'+(LV.x+20)+'" y="'+(ty+4).toFixed(1)+'" font-size="12" fill="'+(on ? '#1a1a1a' : '#6e6e6e')+'" font-family="inherit" style="cursor:pointer">'+esc(n)+'</text>'; });
  s += knobSvg(y); $('leverSvg').innerHTML = s;
  lv.setAttribute('aria-valuenow', Math.round(POS.k*100)); lv.setAttribute('aria-valuetext', at ? lower(near[0]) : word('between', {a:lower(POS.stops[i-1][0]), b:lower(POS.stops[i][0])}));
}
const knobSvg = y => '<rect x="'+(LV.x-10.5)+'" y="'+(y-5.4).toFixed(1)+'" width="21" height="11" rx="3.4" fill="#2c2838" opacity="0.18" transform="translate(0.8,1.2)"/>'
  + '<rect x="'+(LV.x-10.5)+'" y="'+(y-5.5).toFixed(1)+'" width="21" height="11" rx="3.4" fill="url(#b3metal)" stroke="#4a4656" stroke-width="0.7"/>'
  + '<path d="M'+(LV.x-6)+','+(y-1.2).toFixed(1)+' L'+(LV.x+6)+','+(y-1.2).toFixed(1)+' M'+(LV.x-6)+','+(y+1.4).toFixed(1)+' L'+(LV.x+6)+','+(y+1.4).toFixed(1)+'" stroke="#5a5668" stroke-width="0.6" stroke-linecap="round" opacity="0.8"/>';
function drawLever(){
  if (POS) return drawPosition();
  if (SWITCH) return drawSwitch();
  const y = leverY(eng.lever), idleY = leverY(IDLE_L);
  let s = '<rect x="'+(LV.x-4.5)+'" y="'+(LV.top-6)+'" width="9" height="'+(LV.bot-LV.top+12)+'" rx="4.5" fill="#f4f4f7" stroke="#8d8d95" stroke-width="0.8"/>';
  s += '<rect x="'+(LV.x-1.2)+'" y="'+(LV.top-2)+'" width="2.4" height="'+(LV.bot-LV.top+4)+'" rx="1.2" fill="#6a6874"/>';
  s += '<path d="M'+(LV.x-9)+','+(idleY+0.5).toFixed(1)+' L'+(LV.x-5)+','+(idleY+0.5).toFixed(1)+'" stroke="#6a6a72" stroke-width="0.8"/>';
  [[LV.top, DL[2]], [idleY, DL[1]], [LV.bot, DL[0]]].forEach(([ty, t]) => {
    s += '<path d="M'+(LV.x+13)+','+ty.toFixed(1)+' L'+(LV.x+18)+','+ty.toFixed(1)+'" stroke="#7a7a82" stroke-width="0.8"/>';
    s += '<text x="'+(LV.x+23)+'" y="'+(ty+4).toFixed(1)+'" font-size="12" fill="#6e6e6e" font-family="inherit">'+esc(t)+'</text>';
  });
  $('leverSvg').innerHTML = s + knobSvg(y);
  const lv = $('lever'), thr = clamp((eng.lever - IDLE_L)/(1 - IDLE_L), 0, 1);
  lv.setAttribute('aria-valuenow', Math.round(eng.lever*100));
  lv.setAttribute('aria-valuetext', !eng.fuelOn ? lower(DL[0]) : thr < 0.01 ? lower(DL[1]) : word('percentSaid', {n:Math.round(thr*100)}));
}
const GAUGES = (MO.gauges || []).slice(0, 2), BYHAND = GAUGES.map(g => LEVELS.of(MO, g));      // BYHAND: how a gauge is set by hand, or null
(function(){ const host = $('gauges');
  host.innerHTML = GAUGES.map((g, i) => '<div class="g"><div class="t" id="gaugeT'+i+'">'+esc(g.name)+'</div><div class="level" id="level'+i+'"'+(BYHAND[i] ? ' role="slider" tabindex="0" aria-labelledby="gaugeT'+i+'" aria-valuemin="0" aria-valuemax="100"' : '')+'><svg id="gauge'+i+'" '+(BYHAND[i] ? 'aria-hidden="true"' : 'role="img"')+'></svg></div></div>').join(''); })();
if (POS){ const w = GAUGES.length ? 86 : 200; $('lever').style.width = w+'px'; $('leverSvg').setAttribute('width', w); $('leverSvg').setAttribute('viewBox', '0 0 '+w+' 128'); $('power').style.gap = '8px'; }
if (STILL && !POS){ $('lever').parentElement.style.display = 'none'; if (!GAUGES.length) $('power').style.display = 'none'; }
const gaugeShown = GAUGES.map(() => -1);
const gaugeVal = i => 100*(Q[GAUGES[i].of] || 0);
// a gauge of a part reads in its own unit; one of words says the word of the nearest stop
const gaugeSays = (g, v) => g.words ? g.words[POS.stops.reduce((a, s, i) => Math.abs(s[1] - POS.k) < Math.abs(POS.stops[a][1] - POS.k) ? i : a, 0)] : g.unit !== undefined ? Math.round(v*g.most/100)+g.unit : word('percent', {n:Math.round(v)});
// how far along its line a gauge stands (0..1), and its handle: where the control has set it, which the value follows in its own time
const gaugeAt = i => clamp(GAUGES[i].words ? interp(POS.stops.map((s, k, S) => [s[1], k/(S.length - 1)]), POS.k) : gaugeVal(i)/100, 0, 1);
const gaugeSet = i => BYHAND[i].words || POS ? gaugeAt(i) : clamp(BYHAND[i].at(eng.lever, HOLD) ?? 0, 0, 1);
// a level: the line of the Cutaway slider, thick as far as the value goes, and the number; for words a tick at each stop and the word below
const gaugeLine = g => ({w:g.line || (g.words ? 108 : 70), y:g.words ? 7 : 10});
function drawGauge(i, t){
  const g = GAUGES[i], n = g.words ? g.words.length : 2, {w, y} = gaugeLine(g), X = k => (1 + (w - 2)*k).toFixed(1), e = $('gauge'+i), high = g.words ? 32 : 20;
  e.setAttribute('width', 118); e.setAttribute('height', high); e.setAttribute('viewBox', '0 0 118 '+high);
  let s = '<path d="M1,'+y+' H'+(w - 1)+'" stroke="#a3a3a8" stroke-width="1"/>';
  for (let k=0;k<n;k++) s += '<path d="M'+X(k/(n - 1))+','+(y - 3)+' v6" stroke="#a3a3a8" stroke-width="1"/>';
  if (!g.words) s += '<path d="M1,'+y+' H'+X(gaugeAt(i))+'" stroke="#4a4a52" stroke-width="3"/>';
  s += BYHAND[i] ? '<circle cx="'+X(gaugeSet(i))+'" cy="'+y+'" r="5.5" fill="url(#levelKnob)" stroke="#6d6d74"/>' : '<path d="M'+X(gaugeAt(i))+','+(y - 5)+' v10" stroke="#4a4a52" stroke-width="2.4"/>';
  if (BYHAND[i]) s += '<rect class="hold" x="-7" y="'+(y - 12)+'" width="'+(w + 14)+'" height="'+(g.words ? 22 : 24)+'" fill="transparent"/>';
  e.innerHTML = s + '<text x="'+(g.words ? 0 : w + 10)+'" y="'+(g.words ? 28 : 15)+'" font-size="15" fill="#1a1a1a" font-family="inherit" style="font-variant-numeric:tabular-nums">'+esc(t)+'</text>';
}
function updateGauges(){
  GAUGES.forEach((g, i) => { const v = gaugeVal(i), t = gaugeSays(g, v), h = BYHAND[i] ? gaugeSet(i) : 0, k = t+' '+gaugeAt(i).toFixed(3)+' '+h.toFixed(3); if (k === gaugeShown[i]) return; gaugeShown[i] = k;
    if (BYHAND[i]){ $('level'+i).setAttribute('aria-valuenow', Math.round(100*h)); $('level'+i).setAttribute('aria-valuetext', t); }
    else $('gauge'+i).setAttribute('aria-label', g.unit !== undefined || g.words ? g.name+': '+t : g.name+' '+word('percentSaid', {n:Math.round(v)}));
    drawGauge(i, t); });
}
// the reader sets the control: also where that switches the machine on, the chosen place counts and not what the first step holds
function setControl(l){ eng.leverAnim = null; setLever(l, true); HOLD = null; eng.leverAnim = null; }
// a gauge set to a share of its line, 0..1: the hand control goes where the gauge reads that
function setGauge(i, k){
  const S = BYHAND[i]; if (!S) return; k = clamp(k, 0, 1);
  if (S.words){ const s = POS.stops[Math.round(k*(POS.stops.length - 1))][1]; if (POS.go ? POS.go.to !== s : Math.abs(POS.k - s) > 1e-3 || playing || HOLD) setPosition(s, true); return; }
  if (POS){ setPosition(S.to(k)); return; }
  setControl(S.to(k));
}
// the keys of the hand control, for its own slider and for the gauges that set it
function controlKey(key){
  if (POS){
    const k = POS.go ? POS.go.to : POS.to ?? POS.k, up = POS.stops.find(s => s[1] > k + 0.01), down = POS.stops.slice().reverse().find(s => s[1] < k - 0.01);
    if (key === 'ArrowUp' || key === 'ArrowRight') setPosition(k + 0.05); else if (key === 'ArrowDown' || key === 'ArrowLeft') setPosition(k - 0.05);
    else if (key === 'PageUp') setPosition(up ? up[1] : 1, true); else if (key === 'PageDown') setPosition(down ? down[1] : 0, true);
    else if (key === 'Home') setPosition(0, true); else if (key === 'End') setPosition(1, true); else return false;
    return true;
  }
  let l = eng.lever;
  if (key === 'ArrowUp' || key === 'ArrowRight') l = l < IDLE_L ? IDLE_L : l + 0.05;
  else if (key === 'ArrowDown' || key === 'ArrowLeft') l = l <= IDLE_L + 1e-6 ? 0 : Math.max(IDLE_L, l - 0.05);
  else if (key === 'PageUp') l = Math.max(IDLE_L, l + 0.2);
  else if (key === 'PageDown') l = l <= IDLE_L + 1e-6 ? 0 : Math.max(IDLE_L, l - 0.2);
  else if (key === 'Home') l = 0; else if (key === 'End') l = 1;
  else return false;
  setControl(l); return true;
}
BYHAND.forEach((S, i) => { if (!S) return;
  const el = $('level'+i), {w} = gaugeLine(GAUGES[i]); let off = null;
  const at = e => { const r = $('gauge'+i).getBoundingClientRect(); return ((e.clientX - r.left)/(r.width/118) - 1)/(w - 2); }, end = () => { off = null; };
  el.addEventListener('pointerdown', e => { if (!e.target.classList.contains('hold')) return;
    try { el.setPointerCapture(e.pointerId); } catch (err) {}
    const d = at(e) - gaugeSet(i); off = Math.abs(d)*w < 8 ? d : 0; if (!off || POS || playing || HOLD) setGauge(i, at(e) - off); e.preventDefault(); el.focus({focusVisible:false}); });
  el.addEventListener('pointermove', e => { if (off !== null) setGauge(i, at(e) - off); });
  el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end);
  // up is more on the gauge, also where the gauge falls as the control rises; words go from stop to stop
  const DOWN = {ArrowUp:'ArrowDown', ArrowRight:'ArrowLeft', PageUp:'PageDown', Home:'End'}, UP = Object.fromEntries(Object.entries(DOWN).map(q => q.reverse())), STOP = {ArrowUp:'PageUp', ArrowRight:'PageUp', ArrowDown:'PageDown', ArrowLeft:'PageDown'};
  el.addEventListener('keydown', e => { const k = S.words ? STOP[e.key] || e.key : S.way < 0 ? DOWN[e.key] || UP[e.key] || e.key : e.key; if (controlKey(k)){ e.preventDefault(); e.stopPropagation(); } });
});
(function(){
  const lv = $('lever'); let drag = null;
  const yOf = e => { const r = $('leverSvg').getBoundingClientRect(); return (e.clientY - r.top)/(r.height/128); };
  const flip = () => { eng.leverAnim = {from:eng.lever, to:eng.fuelOn ? 0 : START_L, t0:clock(), dur:RM ? 0 : 220}; HOLD = null; if (!eng.fuelOn && stepIdx < 0) setStepUI(0); };
  if (POS){
    const at = e => (LV.bot - yOf(e))/(LV.bot - LV.top), end = () => { drag = null; lv.classList.remove('drag'); };
    lv.addEventListener('pointerdown', e => {
      const x = (e.clientX - $('leverSvg').getBoundingClientRect().left)/(lv.getBoundingClientRect().height/128); e.preventDefault();
      if (x > LV.x + 13){ const s = POS.stops.reduce((a, b) => Math.abs(b[1] - at(e)) < Math.abs(a[1] - at(e)) ? b : a); if (Math.abs(leverY(s[1]) - yOf(e)) < 14) setPosition(s[1], true); return; }      // on a stop's name: gently there
      try { lv.setPointerCapture(e.pointerId); } catch (err) {}
      lv.classList.add('drag'); const off = at(e) - POS.k; drag = {off:Math.abs(off) < 0.09 ? off : 0}; setPosition(at(e) - drag.off);
    });
    lv.addEventListener('pointermove', e => { if (drag) setPosition(at(e) - drag.off); });
    lv.addEventListener('pointerup', end); lv.addEventListener('pointercancel', end);
    lv.addEventListener('keydown', e => { if (controlKey(e.key)){ e.preventDefault(); e.stopPropagation(); } });
    return;
  }
  if (SWITCH){
    lv.addEventListener('click', e => { flip(); e.preventDefault(); });
    lv.addEventListener('keydown', e => {
      if (e.key === ' ' || e.key === 'Enter' || ((e.key === 'ArrowUp' || e.key === 'ArrowRight') && !eng.fuelOn) || ((e.key === 'ArrowDown' || e.key === 'ArrowLeft') && eng.fuelOn)){ flip(); e.preventDefault(); e.stopPropagation(); }
    });
    return;
  }
  lv.addEventListener('pointerdown', e => {
    try { lv.setPointerCapture(e.pointerId); } catch (err) {}
    eng.leverAnim = null; lv.classList.add('drag');
    const y = yOf(e), ky = leverY(eng.lever);
    drag = {off: Math.abs(y - ky) < 9 ? y - ky : 0};
    setControl((LV.bot - (y - drag.off))/(LV.bot - LV.top)); e.preventDefault();
  });
  lv.addEventListener('pointermove', e => { if (!drag) return; setLever((LV.bot - (yOf(e) - drag.off))/(LV.bot - LV.top), true); });
  const end = () => {
    if (!drag) return; drag = null; lv.classList.remove('drag');
    if (eng.lever < IDLE_L) setLever(eng.lever < OFF_L ? 0 : IDLE_L, true);
  };
  lv.addEventListener('pointerup', end); lv.addEventListener('pointercancel', end);
  lv.addEventListener('keydown', e => { if (controlKey(e.key)){ e.preventDefault(); e.stopPropagation(); } });
})();

/* ---------------- player ---------------- */
function setStepUI(i){
  if (i !== stepIdx){ prevStep = stepIdx; stepT0 = clock(); stepBlend = RM ? 1 : 0; if (uiReady) setStepCut(overview ? -1 : i); if (LENS) LENS.setStep(i);
    const sw = i >= 0 && !opening && STEPS[i].sweep; HOLD = (i >= 0 && !opening && (STEPS[i].hold || sw)) ? (sw ? Object.assign({}, STEPS[i].hold, {[sw.of]:sw.from}) : STEPS[i].hold) : null; SWEEP = sw ? {w:sw, t:0} : null;
    EVENTS.forEach(e => { if (HOLD && HOLD[e.when] !== undefined) e.on = !(e.above !== undefined ? HOLD[e.when] >= e.above : HOLD[e.when] <= e.below); });   // a step that holds what an event watches looks at it afresh: it fires if the held value meets its condition, not for what is left over from before
    if (HOLD && HOLD.drive !== undefined) eng.leverAnim = {from:eng.lever, to:HOLD.drive, t0:clock(), dur:RM ? 0 : 380, keep:true}; }
  stepIdx = i;
  const shown = (opening && i >= 0) ? -1 : i;
  $('count').textContent = shown >= 0 ? (i+1)+' / '+NSTEP : '';
  $('count').style.display = shown >= 0 ? '' : 'none';
  $('captext').textContent = (opening && i >= 0) ? OPEN_CAP : i >= 0 ? STEPS[i].caption : OFF_CAP;
  document.querySelectorAll('.thumb').forEach((b, k) => { b.classList.toggle('on', k === shown); b.setAttribute('aria-pressed', k === shown ? 'true' : 'false'); });
  if (uiReady) updateGauges();
}
// the opening page stands at the first step without its moment: a step that holds or sweeps something is entered from the start
function anew(i){ if (i === stepIdx && !HOLD && (STEPS[i].hold || STEPS[i].sweep)) stepIdx = -1; }
function goStep(i){
  i = (i + NSTEP) % NSTEP;
  if (!eng.fuelOn) startEngine();
  hand = null;
  const back = overview; overview = false;
  if (opening){ opening = false; if (LENS) LENS.openingDone(i); anew(i); }
  else if (POS) anew(i);      // (the reader had taken over: the step shows its moment again)
  home1();   // a step brings the page back
  setStepUI(i);
  if (back && uiReady) setStepCut(i);
  const v = stepView(i); camTo(v.az, v.el, 1050, v.pan);
  bump();
}
const PLAY_SVG = '<path d="M5,2.5 L15.5,9 L5,15.5 Z" fill="currentColor"/>', PAUSE_SVG = '<rect x="4" y="3" width="3.6" height="12" fill="currentColor"/><rect x="10.4" y="3" width="3.6" height="12" fill="currentColor"/>';
function stopPlay(){ playing = false; clearInterval(playTimer); $('playIcon').innerHTML = PLAY_SVG; $('play').setAttribute('aria-label', word('play')); }
// Pause opens the whole model again: nothing picked, no step spotlight, the base cut and the base view
function showAll(){
  if (POS) letGo();
  overview = true; pinned = null; pinnedSpool = null; hover = null; hoverSpool = null; home1();
  setStepCut(-1); const v = stepView(-1); camTo(v.az, v.el, 900, v.pan); bump();
}
function togglePlay(){
  if (playing){ stopPlay(); showAll(); return; }
  playing = true; $('playIcon').innerHTML = PAUSE_SVG; $('play').setAttribute('aria-label', word('pause'));
  goStep(stepIdx < 0 || opening ? 0 : stepIdx + 1); playOn();
}
function playOn(){ clearInterval(playTimer); if (playing && !ZM.on) playTimer = setInterval(() => goStep(stepIdx + 1), 4200); }   // while the reader looks closely the steps wait
$('prev').onclick = () => { stopPlay(); goStep(stepIdx < 0 || opening ? NSTEP-1 : stepIdx - 1); };
$('next').onclick = () => { stopPlay(); goStep(stepIdx < 0 || opening ? 0 : stepIdx + 1); };
$('play').onclick = togglePlay;
document.addEventListener('keydown', e => {
  const tag = e.target && e.target.tagName;
  if (e.key === 'Escape' && ZM.tz > 1){ leaveInspect(true); e.preventDefault(); return; }
  if (tag === 'INPUT' || (e.target && (e.target.id === 'lever' || e.target.classList.contains('level')))) return;
  if (e.key === 'ArrowRight'){ stopPlay(); goStep(stepIdx < 0 || opening ? 0 : stepIdx + 1); e.preventDefault(); }
  else if (e.key === 'ArrowLeft'){ stopPlay(); goStep(stepIdx < 0 || opening ? NSTEP-1 : stepIdx - 1); e.preventDefault(); }
  else if ((e.key === ' ' || e.code === 'Space') && tag !== 'BUTTON'){ togglePlay(); e.preventDefault(); }
});

/* ---------------- pointer: hover, pick, turn, turn by hand ---------------- */
const ndc = new T.Vector2();
const aim = (px, py) => { ndc.set((px - VR.x)/VR.w*2-1, -((py - VR.y)/VR.h*2-1)); ray.setFromCamera(ndc, camera); };   // the line of sight through a point of the page
const PSIZE = {};   // each part's size (its bounding sphere), so picking can prefer the small part behind the glass
let psized = false;
function sizeParts(){ psized = true; pickables.forEach(o => { if (!o.geometry || !o.geometry.attributes || !o.geometry.attributes.position) return; o.geometry.computeBoundingSphere(); const r = o.geometry.boundingSphere ? o.geometry.boundingSphere.radius : 0; const id = o.userData.part; PSIZE[id] = Math.max(PSIZE[id] || 0, isFinite(r) ? r : 0); }); }
function pick(px, py){
  if (!psized) sizeParts();
  scene.updateMatrixWorld(); camera.updateMatrixWorld();
  aim(px, py); ray.near = 0; ray.far = Infinity;
  const hits = ray.intersectObjects(pickables, false);
  let inAir = null, seeThrough = null;
  const clearOf = o => { const ms = Array.isArray(o.material) ? o.material : [o.material]; return ms.every(m => m && m.userData && m.userData.clear); };
  for (const h of hits){
    const o = h.object, id = o.userData.part;
    if (o.userData.air){ inAir = inAir || id; continue; }
    if (o.userData.outer && !shellPick || cutAway(h)) continue;
    if (clearOf(o)){ if (!seeThrough) seeThrough = {id, spool:o.userData.spool || null}; continue; }   // glass and liquids: look behind first
    // pointing through an open passage at its far wall means the passage itself
    if (inAir && AIR[inAir].has(id)) return {id:inAir, spool:null};
    if (seeThrough && PSIZE[id] > 0.6*PSIZE[seeThrough.id]) return seeThrough;   // behind it, only something smaller wins
    return {id, spool:o.userData.spool || null};
  }
  return seeThrough || (inAir ? {id:inAir, spool:null} : null);
}
function stagePt(e){ const r = stage.getBoundingClientRect(); return [(e.clientX - r.left)/scale, (e.clientY - r.top)/scale]; }
const HS = HAND ? SPOOLS[HAND.spool] : null;
const canHandSpin = () => !!HS && !eng.fuelOn && Object.values(SPOOLS).every(S => S === HS || Math.abs(Q[S.speed] || 0) < 0.01) && Math.abs(Q[HS.speed] || 0) < HAND.max + 0.02;
const invE = new T.Matrix4();
function handAngle(px, py){   // where the pointer meets the plane of the hand-turned rotor, as an angle round the axis
  aim(px, py);
  invE.copy(MECH && HS.linked ? new T.Matrix4().multiplyMatrices(engine.matrixWorld, MECH.frame(HS.axis)) : engine.matrixWorld).invert();
  const o = ray.ray.origin.clone().applyMatrix4(invE), d = ray.ray.direction.clone().transformDirection(invE);
  if (Math.abs(d.y) < 1e-4) return null;
  const t = (HAND.plane - o.y)/d.y; if (t < 0) return null;
  const x = o.x + d.x*t, z = o.z + d.z*t; return Math.atan2(x, z);
}
const handPart = id => HAND && HAND.parts.includes(id);
/* Up close the machine turns all the way round its upright axis, and tips from a little below to well above (never over
   the top, where left and right would change places). It turns about its own middle or, when the reader has moved that out of
   the middle of the view, about the piece that stands there instead: that piece keeps its place and its distance from the eye, so turning never enlarges
   or shrinks it, and a whole turn ends where it began. ZM.home keeps the view the page is waiting for: zooming out, a step or Pause brings the
   machine back to it by the short way, and only then do labels, lines and close-ups return. */
const FREE_EL = [LOOK.view.free[0]*D2R, LOOK.view.free[1]*D2R];
let pivot = null;
function middle(){      // the point on the main axis to turn about: the machine's own middle while that is well within the view, else the nearest to it that is (or is clearly nearer to being so)
  const c = [VR.x + VR.w/2, VR.y + VR.h/2]; aim(c[0], c[1]); ray.near = 0; ray.far = Infinity;
  const hit = ray.intersectObjects(pickables, false).find(h => !h.object.userData.air && !cutAway(h)); invE.copy(engine.matrixWorld).invert(); let s;
  if (hit) s = hit.point.clone().applyMatrix4(invE).y;
  else { const o = ray.ray.origin.clone().applyMatrix4(invE), d = ray.ray.direction.clone().transformDirection(invE), q = 1 - d.y*d.y; s = q > 1e-3 ? o.y - d.y*(o.x*d.x + o.z*d.z)/q : S_MID; }
  const s1 = clamp(s, EXTENT.s0, EXTENT.s1); let P, best = Infinity;
  for (let i=0;i<=40;i++){ const q = eWorld(0, S_MID + (s1 - S_MID)*i/40, 0), p = projW(q), out = Math.max(1, Math.abs(p[0] - c[0])/360) + Math.max(1, Math.abs(p[1] - c[1])/240); if (out < best - 0.15 || out === 2 && best > 2){ best = out; P = q; } }
  return P;
}
const flatAt = P => { const p = projW(P); return [ZM.x + p[0]/ZM.z, ZM.y + p[1]/ZM.z]; };   // where a point would be on the page, not enlarged
function turnTo(a, e, from){
  if (!ZM.home){ ZM.home = from || {az, el, pan}; ZM.dist = ZM.dist0 = viewDist(az, el); marksKey = ''; STEPS.forEach(S => (S.marks || []).forEach(mk => { mk.__seen = mk.__want = 1; })); }
  if (!pivot){ updateCamera(); const P = middle(), q = flatAt(P), d = ZM.dist - nearer(P), half = (EXTENT.s1 - EXTENT.s0)/2; pivot = {P, d, d1:clamp(d, ZM.dist0 - half, ZM.dist0 + half), az, el, gone:0, off:[q[0] - ZM.tx, q[1] - ZM.ty]}; }
  az = a; el = clamp(e, FREE_EL[0], FREE_EL[1]);
  // (d1 is d, but for a reader who turned one end near, moved to the other and turned that near too, and so on: each time a
  // little closer. Only then the distance goes back, by the first quarter of the turn, to what a single turn can give)
  pivot.gone = Math.max(pivot.gone, Math.min(1, (Math.abs(az - pivot.az) + Math.abs(el - pivot.el))/(Math.PI/2)));
  ZM.dist = lerp(pivot.d, pivot.d1, smooth(pivot.gone)) + nearer(pivot.P); updateCamera();
  const q = flatAt(pivot.P); moveTo(q[0] - pivot.off[0], q[1] - pivot.off[1], true); bump();
}
const nearer = P => { const c = Math.cos(el); return (P.x - TARGET.x)*c*Math.sin(az) + (P.y - TARGET.y)*Math.sin(el) + (P.z - TARGET.z)*c*Math.cos(az); };   // how much nearer to the eye than the point the camera looks at
/* How far the enlarged machine can be moved: the middle of the page stays within the machine's outline as it is seen now, or at
   most LOOSE page px outside it. So every edge of it can be brought to the middle, at any zoom and from any side, and it is
   never lost. The outline is the convex one round the machine's outermost points, so it changes smoothly as the machine turns. */
const LOOSE = 160;
let FAR = null;
function farPoints(){     // the machine's outermost points in some 160 directions, once
  const N = 160, D = [...Array(N).keys()].map(i => { const y = 1 - 2*(i + 0.5)/N, r = Math.sqrt(1 - y*y), t = i*2.39996; return [r*Math.cos(t), y, r*Math.sin(t)]; }), best = D.map(() => -Infinity), at = D.map(() => null), v = new T.Vector3(), M = new T.Matrix4(), one = new T.Matrix4();
  engine.updateMatrixWorld(true);
  pickables.filter(o => !o.userData.air && o.geometry.attributes.position).forEach(o => { const p = o.geometry.attributes.position, im = o.isInstancedMesh ? o.count : 1, ball = new T.Box3().setFromBufferAttribute(p).getBoundingSphere(new T.Sphere()), b = new T.Sphere();
    for (let k=0;k<im;k++){ M.copy(o.matrixWorld); if (o.isInstancedMesh){ o.getMatrixAt(k, one); M.multiply(one); }
      b.copy(ball).applyMatrix4(M); const J = []; for (let j=0;j<N;j++) if (!(D[j][0]*b.center.x + D[j][1]*b.center.y + D[j][2]*b.center.z + b.radius <= best[j])) J.push(j);      // (only the directions in which this piece may reach furthest)
      if (J.length) for (let i=0;i<p.count;i++){ v.fromBufferAttribute(p, i).applyMatrix4(M); if (v.x !== v.x) continue; for (const j of J){ const d = D[j][0]*v.x + D[j][1]*v.y + D[j][2]*v.z; if (d > best[j]){ best[j] = d; at[j] = [v.x, v.y, v.z]; } } } } });
  return [...new Set(at.filter(Boolean).map(p => p.join()))].map(p => new T.Vector3(...p.split(',').map(Number)));
}
function outlineNow(){     // on the page, not enlarged; the middle of the page belongs to it, so the opening view is always allowed
  if (!FAR) FAR = farPoints(); updateCamera();
  const P = FAR.map(flatAt).concat([[W/2, H/2]]).sort((a, b) => a[0] - b[0] || a[1] - b[1]), side = L => { const h = []; L.forEach(p => { while (h.length > 1 && (h[h.length-1][0] - h[h.length-2][0])*(p[1] - h[h.length-2][1]) - (h[h.length-1][1] - h[h.length-2][1])*(p[0] - h[h.length-2][0]) <= 0) h.pop(); h.push(p); }); h.pop(); return h; };
  return side(P).concat(side(P.slice().reverse()));
}
function moveTo(x, y, now){     // the enlarged view goes to (x, y), as far as it may; now: at once, not eased
  const z = ZM.tz, c = [x + W/2/z, y + H/2/z], O = outlineNow(); let inside = true, d = Infinity, n = c;
  O.forEach((a, i) => { const b = O[(i + 1) % O.length], u = [b[0] - a[0], b[1] - a[1]], w = [c[0] - a[0], c[1] - a[1]]; if (u[0]*w[1] - u[1]*w[0] < 0) inside = false;
    const t = clamp((u[0]*w[0] + u[1]*w[1])/(u[0]*u[0] + u[1]*u[1] || 1), 0, 1), q = [a[0] + u[0]*t, a[1] + u[1]*t], e = Math.hypot(c[0] - q[0], c[1] - q[1]); if (e < d){ d = e; n = q; } });
  if (!inside && d > LOOSE/z){ const k = 1 - LOOSE/z/d; x += (n[0] - c[0])*k; y += (n[1] - c[1])*k; }
  if (now){ ZM.x += x - ZM.tx; ZM.y += y - ZM.ty; }
  ZM.tx = x; ZM.ty = y;
}
const close = () => ZM.tz > ZOOM_ON, upClose = () => close() || ZM.z > ZOOM_ON || Math.hypot(ZM.x, ZM.y) > 30 || !!ZM.home;
let drag = null, byTouch = !!window.matchMedia && matchMedia('(pointer:coarse) and (hover:none)').matches;
// a finger is less steady than a mouse and a phone shows the page small: both are reckoned in screen px, not page px
const slack = () => byTouch ? 10/scale : 4, turnRate = () => byTouch ? Math.min(1, scale/0.64) : 1;
/* Two zooms, never both. With a finger on the drawing two fingers zoom the drawing; anywhere else (texts, boxes, bare paper) they
   enlarge the page, as the browser does everywhere. While the page is enlarged it is the browser's: fingers on the drawing move and
   shrink the page too, so nobody is caught in it, and only a tap still reaches the drawing. */
const VIS = window.visualViewport, enlarged = () => !!VIS && VIS.scale > 1.01;
if (VIS) VIS.addEventListener('resize', () => { const t = enlarged() ? 'auto' : ''; if (canvas.style.touchAction !== t) canvas.style.touchAction = t; });
canvas.addEventListener('pointerdown', e => {
  if (ZM.home && !close()) return;   // on its way back to the page
  const p = stagePt(e), hit = pick(p[0], p[1]);
  try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
  if (hit && handPart(hit.id) && canHandSpin()){
    const a = handAngle(p[0], p[1]);
    if (a !== null){ hand = {a, target:HS.angle, t:clock(), w:0}; hover = null; canvas.classList.add('grabbing'); bump(); return; }
  }
  const from = viewAnim ? {az:viewAnim.az1, el:viewAnim.el1, pan:viewAnim.p1} : {az, el, pan};
  viewAnim = null;
  drag = {x:p[0], y:p[1], az:az, el:el, moved:false, from};
});
canvas.addEventListener('pointermove', e => {
  const p = stagePt(e);
  if (hand){ const a = handAngle(p[0], p[1]); if (a === null) return; hand.target += angDiff(a, hand.a); hand.a = a; return; }
  if (drag){
    if (!drag.moved && Math.hypot(p[0]-drag.x, p[1]-drag.y) > slack()){ drag.moved = true; canvas.classList.add('grabbing'); if (byTouch){ drag.x = p[0]; drag.y = p[1]; } }
    if (byTouch && enlarged()) return;
    const k = turnRate(), dx = (p[0]-drag.x)*k, dy = (p[1]-drag.y)*k;
    if (drag.moved && close()) turnTo(drag.az - dx*0.0065, drag.el + dy*0.0045, drag.from);
    else if (drag.moved){ az = clamp(drag.az - dx*0.0065, AZ_MIN, AZ_MAX); el = clamp(drag.el + dy*0.0045, EL_MIN, EL_MAX); bump(); }
    return;
  }
  const hit = pick(p[0], p[1]);
  const spinnable = hit && handPart(hit.id) && canHandSpin();
  canvas.classList.toggle('grab', !!spinnable); canvas.classList.toggle('hit', !!hit && !spinnable);
  hover = hit ? hit.id : null; hoverSpool = hit ? hit.spool : null;
});
function endPointer(e){
  if (hand){ Q[HS.speed] = clamp(hand.w/(HS.max*HS.dir), -HAND.max, HAND.max); hand = null; canvas.classList.remove('grabbing'); return; }
  if (!drag) return;
  // a click (no drag) on a part picks it; on the picked part again, or on empty space, it lets go of everything
  if (!drag.moved && e){ const p = stagePt(e), hit = pick(p[0], p[1]); if (hit && pinned !== hit.id){ pinned = hit.id; pinnedSpool = hit.spool; } else release(); }
  canvas.classList.remove('grabbing'); drag = null;
}
canvas.addEventListener('pointerup', endPointer);
canvas.addEventListener('pointercancel', () => endPointer(null));
canvas.addEventListener('pointerleave', () => { if (!drag && !hand) hover = null; });
document.addEventListener('click', e => { if (e.target === document.body || e.target === document.documentElement || e.target === stage) release(); });

/* ---------------- inspect: zoom and move about the hero ----------------
   The wheel zooms toward the point under the pointer, up to ZOOM_MAX. Above 1x the page around the drawing goes
   away and the canvas covers the whole window, so the drawing may grow over all of it; the title, caption, transport
   and cutaway keep a paper backing. A plain drag turns the drawing, all the way round; a right-, middle- or Shift-drag
   moves the enlarged view. On a touch screen one finger turns, two zoom and move. Back to the page: wheel or pinch
   out, Back to page, Escape, a step, Play or Pause. */
let panDrag = null, lastPtr = [0, 0];
const home1 = () => { ZM.tz = 1; ZM.tx = ZM.ty = 0; };
function zoomAt(px, py, z1){
  z1 = clamp(z1, 1, ZOOM_MAX); const z0 = ZM.tz; if (z1 === z0) return; pivot = null;
  if (z1 > 1.0005){
    let x = ZM.tx + px/z0 - px/z1, y = ZM.ty + py/z0 - py/z1;      // what is under the pointer stays there
    if (z1 < z0){ const k = 1 - 1/z1, f = Math.max(0, z1 - 1.35)*1e4 + 1700*(z1 - 1); x = clamp(x, ZB.x0*k - f, ZB.x1*k + f); y = clamp(y, ZB.y0*k - f, ZB.y1*k + f); }      // nearly out again: back toward the page's own place
    ZM.tz = z1; moveTo(x, y);
  } else home1();
  if (ZM.home && !close() && !viewAnim){      // out again: the machine goes back to the page's view
    const h = ZM.home, t = Math.abs(az - h.az - TAU*Math.round((az - h.az)/TAU))/D2R; home1(); drag = null; canvas.classList.remove('grabbing'); camTo(h.az, h.el, 420 + 4*t, h.pan); }
  bump();
}
function leaveInspect(view){
  home1();
  if (view){ const v = stepView(overview ? -1 : stepIdx); camTo(v.az, v.el, 900, v.pan); }
  bump();
}
function stepZoom(dt){
  const k = RM ? 1 : 1 - Math.exp(-dt*14), z0 = ZM.z;
  ZM.z = 1/(1/ZM.z + (1/ZM.tz - 1/ZM.z)*k); const x0 = ZM.x, y0 = ZM.y; ZM.x += (ZM.tx - ZM.x)*k; ZM.y += (ZM.ty - ZM.y)*k;      // (1/z, x and y go together: the point zoomed at stands still all the while)
  if (Math.abs(ZM.z - ZM.tz) < 0.0008 && Math.hypot(ZM.x - ZM.tx, ZM.y - ZM.ty) < 0.1){ ZM.z = ZM.tz; ZM.x = ZM.tx; ZM.y = ZM.ty; }
  if (ZM.z !== z0 || ZM.x !== x0 || ZM.y !== y0) bump();
  if (ZM.home && !close() && !viewAnim){ const h = ZM.home; az = h.az; el = h.el; pan = h.pan; ZM.home = null; bump(); }
  const on = upClose(), still = clock() - lastMotion > 260;
  if (on !== ZM.on){ ZM.on = on; VR.still = still; cover(on); playOn(); stage.classList.toggle('inspect', on); $('reset').textContent = word(on ? 'backToPage' : 'resetView'); lastPinShown = undefined; }
  if (on && still !== VR.still){ VR.still = still; cover(true); }
  INNER.forEach(([m, src]) => { m.visible = on && src.visible; });
  if (on){ const t = ZM.tz.toLocaleString(LANG + '-u-nu-latn', {minimumFractionDigits:1, maximumFractionDigits:1})+'\u00d7'; if ($('zoomInd').textContent !== t) $('zoomInd').textContent = t; }
  else if ($('zoomInd').textContent) $('zoomInd').textContent = '';
  const id = on ? (hover || pinned) : null, tag = $('partTag');
  if (id){
    const nm = PART[id] ? PART[id].name : id;
    if (tag.textContent !== nm) tag.textContent = nm;
    tag.style.left = Math.min(VR.x + VR.w - 160, lastPtr[0] + 14).toFixed(0)+'px'; tag.style.top = Math.min(VR.y + VR.h - 30, lastPtr[1] + 18).toFixed(0)+'px';
    tag.classList.add('show');
  } else tag.classList.remove('show');
}
stage.addEventListener('wheel', e => {
  e.preventDefault();
  const p = stagePt(e), d = e.deltaY*(e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1);
  zoomAt(p[0], p[1], ZM.tz*Math.exp(-d*(e.ctrlKey ? 0.01 : 0.0015)));
}, {passive:false});
canvas.addEventListener('contextmenu', e => { if (ZM.on) e.preventDefault(); });
canvas.addEventListener('mousedown', e => { if (e.button === 1) e.preventDefault(); });
canvas.addEventListener('pointerdown', e => {
  if (!ZM.on || !(e.button === 1 || e.button === 2 || e.shiftKey)) return;
  const p = stagePt(e); panDrag = {x:p[0], y:p[1]};
  try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
  canvas.classList.add('grabbing'); e.stopImmediatePropagation();
}, true);
canvas.addEventListener('pointermove', e => {
  lastPtr = stagePt(e);
  if (!panDrag) return;
  if (close()){ const p = lastPtr; pivot = null; moveTo(ZM.tx - (p[0] - panDrag.x)/ZM.tz, ZM.ty - (p[1] - panDrag.y)/ZM.tz, true); panDrag = {x:p[0], y:p[1]}; }
  bump(); e.stopImmediatePropagation();
}, true);
// two fingers: apart and together zooms about the point between them, and moving them moves the enlarged view. One of them may
// have come down on a label or a box beside the drawing
const fingers = new Map(); let pinch = null, onDrawing = false;
const between = () => { const [a, b] = [...fingers.values()]; return {d:Math.max(20, Math.hypot(a[0] - b[0], a[1] - b[1])), m:[(a[0] + b[0])/2, (a[1] + b[1])/2]}; };
stage.addEventListener('pointerdown', e => {
  if (byTouch !== (e.pointerType === 'touch')){ byTouch = !byTouch; lastPinShown = undefined; }
  if (!byTouch) return; if (e.isPrimary){ fingers.clear(); pinch = null; onDrawing = false; }
  if (e.target.closest('#lever,#cut')) return;
  fingers.set(e.pointerId, stagePt(e)); onDrawing = onDrawing || e.target === canvas; if (fingers.size < 2 || !onDrawing || enlarged()) return;
  if (fingers.size === 2){ endPointer(null); const q = between(); pinch = {d:q.d, m:q.m, z:ZM.tz}; }
  e.stopImmediatePropagation();
}, true);
stage.addEventListener('pointermove', e => {
  if (!fingers.has(e.pointerId)) return; fingers.set(e.pointerId, stagePt(e)); if (!pinch || fingers.size !== 2) return;
  const q = between(); if (close()){ pivot = null; moveTo(ZM.tx - (q.m[0] - pinch.m[0])/ZM.tz, ZM.ty - (q.m[1] - pinch.m[1])/ZM.tz); }
  pinch.m = q.m; zoomAt(q.m[0], q.m[1], pinch.z*q.d/pinch.d); e.stopImmediatePropagation();
}, true);
const liftFinger = e => { if (!fingers.delete(e.pointerId) || !pinch) return; if (!fingers.size) pinch = null; e.stopImmediatePropagation(); };   // the finger that stays down after a pinch turns nothing
stage.addEventListener('pointerup', liftFinger, true);
stage.addEventListener('pointercancel', liftFinger, true);
const endPan = e => { if (!panDrag) return; panDrag = null; canvas.classList.remove('grabbing'); if (e) e.stopImmediatePropagation(); };
canvas.addEventListener('pointerup', endPan, true);
canvas.addEventListener('pointercancel', endPan, true);

/* ---------------- per-frame model update ---------------- */
let tSec = 0;
function updateModel(dt){
  Object.values(SPOOLS).forEach(S => { if (!S.linked) S.group.rotation.y = S.angle; });
  POOLS.forEach(G => G.set(Q[G.sh.by] || 0));
  if (MECH) MECH.place();
  CHARGES.forEach(G => { if (G.look) G.look(clamp(Q[G.sh.by] || 0, 0, 1)); const b = G.dense*(!G.look && G.sh.by ? clamp(Q[G.sh.by] || 0, 0, 1) : 1); G.g.visible = b > 0.02; G.m.uniforms.body.value = 0.72*b + 0.2*Math.max(0, b - 0.7)/0.3; });
  const flick = RM ? 1 : 1 + 0.06*Math.sin(tSec*23.0)*Math.sin(tSec*7.3) + 0.03*Math.sin(tSec*41.0);
  glows.forEach(G => {
    const b = clamp(Q[G.sh.by || GLOW.by] || 0, 0, 1);
    if (G.type === 'flame'){
      G.group.visible = b > 0.02;
      G.group.scale.set(1, (0.42 + 0.58*b)*flick, 1);
      G.matO.color.set(mixHex('#e0682a', '#f7a23c', b)); G.matI.color.set(mixHex('#ffc23a', '#fff2b8', b));
    } else if (G.type === 'spark'){ G.g.visible = b > 0.02; G.g.scale.setScalar((0.55 + 0.45*b)*flick); G.g.quaternion.copy(camera.quaternion); G.ms.forEach(m => { m.opacity = clamp(b*1.4, 0, 1); });
    } else if (G.type === 'aura'){ G.mesh.visible = b > 0.02; G.m.uniforms.opacity.value = 0.6*b*flick; }
    else { G.mesh.visible = b > 0.02; G.m.uniforms.opacity.value = (0.55 + 0.4*b)*flick; }
  });
  const gb = clamp(Q[GLOW.by] || 0, 0, 1);
  hotMats.forEach(m => { m.uniforms.glow.value = 0.55*gb*flick; });
  TURNS.forEach(K => K.set(qInput(K.by)));
}
