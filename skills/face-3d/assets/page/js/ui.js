// The settings panel. All values live in the viewer; this file shows them and passes on what people move.
import { HEAD, GAZE, LIFE, DIRECTION, POWER, TONE, PHOTO, BACKDROP, SKIN, HAIR, BEARD, EYE, GLASSES, STRENGTH } from './settings.js';

const byId = id => document.getElementById(id), hold = (a, b, x) => Math.min(b, Math.max(a, x)), THUMB = 20, KEYS = '1234567890-=';
const CAMERA = [['az', 'Around the head', -180, 180, '°'], ['el', 'Height', -25, 60, '°'], ['dist', 'Distance', 14, 260, ' cm'],
  ['mm', 'Lens', 18, 200, ' mm']]
  .map(([id, t, min, max, u]) => ({ id, t, min, max, u, d: id === 'mm' ? 54 : 0, step: 1, cam: true }));
const ICON = {
  glasses: '<circle cx="6.6" cy="13" r="4.1"/><circle cx="17.4" cy="13" r="4.1"/>'
    + '<path d="M10.6 12c.6-1.1 2.2-1.1 2.8 0M2.5 12 1.5 10.5M21.5 12l1-1.5"/>',
  front: '<path d="M4.5 12a7.5 7.5 0 1 0 2.4-5.5M6.7 3v3.9h3.9"/>',
  save: '<path d="M12 4v10.5m-4-4 4 4 4-4M5 19.5h14"/>',
  settings: '<path d="M4 7h9M17.5 7H20M4 12h3M11.5 12H20M4 17h10M18.5 17H20"/>'
    + '<circle cx="15.2" cy="7" r="2.1"/><circle cx="9.2" cy="12" r="2.1"/><circle cx="16.2" cy="17" r="2.1"/>',
};

/** new element: attributes, on = listeners, text only as text */
function el(tag, a = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(a)) {
    if (k === 'on') Object.entries(v).forEach(([n, f]) => e.addEventListener(n, f));
    else if (v != null && v !== false) e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...kids.filter(k => k != null && k !== ''));
  return e;
}

/** the settings panel, the round buttons, the pads and the keys */
export class UI {
  /** find the places in the page */
  constructor() {
    this.canvas = byId('view');
    Object.assign(this, { panel: byId('panel'), tabs: byId('tabs'), body: byId('body'), quick: byId('quick'), rows: {}, syncs: [], pads: [],
      tab: 'face', open: true });
  }

  // ---------- loading ----------
  progress(x) {
    byId('bar').style.transform = `scaleX(${x.toFixed(3)})`;
    if (x >= 1) document.body.classList.add('ready');
  }

  /** say in plain words why the head cannot be shown */
  fail(e) {
    document.body.classList.add('failed');
    byId('msg').textContent = /WebGL/i.test(String(e)) ? 'This browser has 3D graphics turned off, so the head cannot be shown.'
      : 'The head could not be loaded. ' + String(e.message || e);
  }

  /** the graphics card has dropped the picture: offer to load it again */
  paused(on) {
    document.body.classList.toggle('paused', on);
    byId('msg').textContent = 'The picture was paused to save memory.';
    byId('msg').after(this.button('Load again', () => location.reload()));
  }

  /** one sentence for people who use a screen reader */
  say(t) {
    byId('live').textContent = '';
    setTimeout(() => { byId('live').textContent = t; }, 40);
  }

  // ---------- parts ----------
  text(p, v) {
    if (p.ends && v <= p.min + .005) return p.ends[0];
    if (p.ends && v >= p.max - .005) return p.ends[1];
    const x = v * (p.k || 1), n = p.step >= 1 || p.k ? String(Math.round(x)) : x.toFixed(1);
    return n.replace('-', '−').replace(/^−(0(\.0)?)$/, '$1') + (p.u || '');
  }

  read(p, side) { return p.cam ? this.v.camGet()[p.id] : this.v.value(p.id, side); }
  start(p, side) { return p.cam ? p.id === 'dist' ? this.v.home() : p.d : this.v.rest(p.id, side); }

  /** one line: name, slider (two when left and right move alone), value that is also the way back */
  row(p, title) {
    const v = this.v, tracks = el('div', { class: 'tracks' }), r = { p, show: [0, 0], inputs: [] };
    const track = side => {
      const name = `${title}: ${p.t}${side == null ? '' : side ? ', right side of the face' : ', left side of the face'}`;
      const input = el('input', { type: 'range', min: p.min, max: p.max, step: p.step, 'aria-label': name, class: p.hue ? 'hue' : null }),
        tick = el('i', { class: 'tick' });
      const q = { input, tick, side, box: el('span', { class: 'track' }, input, tick) }, done = () => { r.held = false; r.from = null; };
      let grip = null;  // a finger only counts once it goes sideways; otherwise it wants to scroll
      input.addEventListener('pointerdown', e => { grip = e.pointerType === 'touch' ? { x: e.clientX, at: input.value } : null; });
      input.addEventListener('pointermove', e => { if (grip && Math.abs(e.clientX - grip.x) > 6) grip.go = true; });
      input.addEventListener('input', () => {
        if (grip && !grip.go) { input.value = grip.at; return; }
        r.held = true;
        if (side == null && p.pair) r.from ||= [v.value(p.id, 0), v.value(p.id, 1)];
        if (p.cam) v.camSet({ [p.id]: +input.value });
        else v.put(p.id, +input.value, side, r.from);
        r.show = [this.read(p, 0), this.read(p, 1)];
        this.paint(r);
      });
      for (const n of ['change', 'pointerup', 'pointercancel', 'blur']) input.addEventListener(n,
        () => { done(); setTimeout(() => { grip = null; }, 60); });
      input.addEventListener('dblclick', () => this.reset(r, side));
      input.addEventListener('keydown', e => {
        if (e.key !== 'Backspace' && e.key !== 'Delete') return;
        this.reset(r, side);
        e.preventDefault();
      });
      return q;
    };
    r.one = track(null);
    tracks.append(r.one.box);
    if (p.pair) {
      r.two = [track(1), track(0)];                                  // the person's right side stands on the left, as in the picture
      r.two.forEach(q => tracks.append(q.box));
    }
    r.val = el('button', { type: 'button', class: 'val', tabindex: '-1', on: { click: () => this.reset(r, null) } });
    r.e = el('div', { class: 'row', 'data-id': p.id }, el('span', { class: 'name', 'aria-hidden': 'true' }, p.t), tracks, r.val);
    r.show = [this.read(p, 0), this.read(p, 1)];
    this.now.push(r);
    this.paint(r);
    return r.e;
  }

  /** one row back to its start value */
  reset(r, side) {
    const { p } = r;
    if (p.cam) this.v.camSet({ [p.id]: this.start(p) });
    else this.v.back(p.id, side);
    this.say(`${p.t} is back at its start`);
  }

  /** draw one line from r.show */
  paint(r) {
    const { p } = r, split = !!(r.two && !this.v.state.both), list = split ? r.two : [r.one], base = p.min < 0 && p.max > 0 ? 0 : p.face
      || p.cam ? p.min : p.d;
    const pos = x => `calc(${THUMB / 2}px + (100% - ${THUMB}px) * ${hold(0, 1, (x - p.min) / (p.max - p.min)).toFixed(4)})`,
      mid = a => (a[0] + a[1]) / 2;
    if (r.split !== split) {
      r.split = split;
      r.one.box.hidden = split;
      r.two?.forEach(q => { q.box.hidden = !split; });
      r.e.classList.toggle('split', split);
    }
    let changed = false;
    for (const q of list) {
      const x = q.side == null && p.pair ? mid(r.show) : r.show[q.side || 0], s = q.side == null && p.pair
        ? mid([this.start(p, 0), this.start(p, 1)]) : this.start(p, q.side || 0);
      if (Math.abs(+q.input.value - x) > p.step * .49) q.input.value = x;
      q.input.style.setProperty('--a', base === p.min ? '0px' : pos(Math.min(base, x)));
      q.input.style.setProperty('--b', pos(Math.max(base, x)));
      q.input.setAttribute('aria-valuetext', this.text(p, x));
      q.tick.hidden = p.cam || Math.abs(s - base) < (p.max - p.min) * .02 || Math.abs(s - x) < (p.max - p.min) * .012;
      q.tick.style.left = pos(s);
      changed ||= !p.cam && Math.abs(s - x) > Math.max(p.step * .6, (p.max - p.min) * .003);
    }
    const t = split ? list.map(q => this.text({ ...p, u: '', ends: null }, r.show[q.side])).join(' / ') : this.text(p, p.pair ? mid(r.show)
      : r.show[0]);
    if (r.txt !== t) r.val.textContent = r.txt = t;
    r.val.classList.toggle('changed', changed);
    r.val.disabled = !changed && !p.cam;
    r.val.title = changed ? 'Back to the start value' : '';
    r.val.setAttribute('aria-label', changed ? `${p.t}: back to the start value` : `${p.t}: ${t}`);
  }

  button(t, f) { return el('button', { type: 'button', class: 'act', on: { click: f } }, t); }

  /** buttons of which one is chosen */
  chips(label, list, now, choose, cls = '') {
    const box = el('div', { class: 'chips ' + cls, role: 'group', 'aria-label': label }),
      all = list.map(([k, t, tip]) => [k, el('button', { type: 'button', title: tip, on: { click: () => choose(k) } }, t)]);
    box.append(...all.map(b => b[1]));
    this.syncs.push(() => all.forEach(([k, b]) => b.setAttribute('aria-pressed', k === now())));
    return box;
  }

  /** a switch; now() tells its state, set(on) changes it */
  toggle(t, now, set) {
    const b = el('button', { type: 'button', class: 'switch', role: 'switch', on: { click: () => set(!now()) } }, el('span', {}, t),
      el('i', { 'aria-hidden': 'true' }));
    this.syncs.push(() => b.setAttribute('aria-checked', !!now()));
    return b;
  }

  /** a heading with its rows */
  group(title, list, ...extra) {
    const sides = list.some(p => p.pair) ? el('div', { class: 'sides', 'aria-hidden': 'true' }, el('span', {}, 'Right side'),
      el('span', {}, 'Left side')) : null;
    return el('section', {}, title && el('h3', {}, title), ...extra, sides, ...list.map(p => this.row(p, title)));
  }

  foot(name, what) { return el('div', { class: 'foot' },
    this.button(name, () => { this.v.reset(what); this.say(name.replace('Reset', '') + ' is back at its start'); })); }

  /** a ball to drag: the dot shows where the head looks, or where the lamp stands */
  pad(kind, [ax, ay], label) {
    const v = this.v, light = kind === 'light', b = el('div', { class: 'ball ' + kind, 'aria-hidden': 'true', title: label }, el('i')),
      k = light ? 1.5 : .9;
    let g = null;
    b.addEventListener('pointerdown', e => {
      b.setPointerCapture(e.pointerId);
      g = [e.clientX, e.clientY, v.value(ax), v.value(ay), b.classList.contains('behind') ? -1 : 1];
    });
    b.addEventListener('pointermove', e => {
      if (!g) return;
      const x = g[2] + (e.clientX - g[0]) * k * g[4];
      v.put(ax, light ? ((x + 540) % 360) - 180 : x);
      v.put(ay, g[3] - (e.clientY - g[1]) * k);
    });
    for (const n of ['pointerup', 'pointercancel']) b.addEventListener(n, () => { g = null; });
    b.addEventListener('dblclick', () => { v.back(ax); v.back(ay); });
    const sin = x => Math.sin(x * Math.PI / 180), put = (n, x) => b.style.setProperty(n, x), max = kind === 'gaze' ? 1.4 : 1;
    this.pads.push(() => {
      let x = sin(v.value(ax)) * max, y = sin(v.value(ay)) * max;
      if (light) {
        const d = v.U.uLDir.value[0].clone().transformDirection(v.cam.matrixWorldInverse), c = v.U.uLCol.value[0],
          m = Math.max(c.x, c.y, c.z, .001);
        [x, y] = [d.x, d.y];
        b.classList.toggle('behind', d.z < 0);
        put('--c', `rgb(${[c.x, c.y, c.z].map(q => Math.round(255 * (q / m) ** .45))})`);
      }
      put('--x', (50 + 46 * x).toFixed(1) + '%');
      put('--y', (50 - 46 * y).toFixed(1) + '%');
      put('--r', v.value('tilt') + 'deg');
    });
    return el('figure', {}, b, el('figcaption', {}, label));
  }

  // ---------- the panel ----------
  build(v) {
    this.v = v;
    const J = v.J, s = v.state, items = Object.values(v.items), glasses = items.filter(i => i.glasses),
      face = J.sliders.map(q => ({ step: .01, k: 100, u: '%', ...q, t: q.label, face: true }));
    const page = (id, name, fill) => {
      this.now = this.rows[id] = [];
      this.tabs.append(el('button', { type: 'button', role: 'tab', id: 'tab-' + id, 'aria-controls': 'page-' + id,
        on: { click: () => this.show(id) } }, name));
      this.body.append(el('div', { role: 'tabpanel', id: 'page-' + id, 'aria-labelledby': 'tab-' + id, class: 'page' }, ...fill()));
    };
    const groups = Object.entries(J.sliderGroups).map(([k, t]) => [k, t, face.filter(p => p.group === k)]).filter(g => g[2].length);
    page('face', 'Face', () => [
      el('section', { class: 'first' }, el('h3', {}, 'Start from'),
        this.chips('Mood', J.moods.map((m, i) => [m.key, m.label, KEYS[i] && `Key ${KEYS[i]}`]), () => s.mood, k => v.setMood(k), 'tight'),
        this.row(STRENGTH, 'Mood'), this.toggle('Move left and right together', () => s.both, x => { s.both = x; })),
      ...groups.map(([k, t, list]) => (k === 'more' ? el('details', {}, el('summary', {}, t), ...list.map(p => this.row(p, t)))
        : this.group(t, list))),
      this.foot('Reset the face', ['face'])]);
    page('head', 'Head', () => [
      el('div', { class: 'pads' }, this.pad('head', ['turn', 'nod'], 'Turn the head'), this.pad('gaze', ['lookX', 'lookY'],
        'Move the eyes')),
      this.group('Head', HEAD), this.group('Eyes', GAZE), this.group('Life', LIFE, this.toggle('Eyes follow the pointer', () => s.follow,
        x => { s.follow = x; })),
      this.foot('Reset the head', ['head', 'gaze', 'life'])]);
    page('light', 'Light', () => [
      el('section', { class: 'first' }, el('h3', {}, 'Start from'), this.chips('Light', J.light.sets.map(k => [k, k]), () => s.light,
        k => v.setLight(k), 'even')),
      this.group('Main light', DIRECTION, this.pad('light', ['around', 'height'], 'Move the main light')),
      this.group('Strength', POWER), this.group('Character', TONE), this.group('Picture', PHOTO), this.group('Background', BACKDROP),
        this.foot('Reset the light', ['light'])]);
    page('look', 'Look', () => [
      items.length ? el('section', { class: 'first' }, el('h3', {}, 'Wear'),
        ...items.map(i => this.toggle(i.label || (i.glasses ? 'Glasses' : 'Shirt'), () => s.wear[i.name], x => v.setWear(i.name, x))),
        ...(glasses.length ? GLASSES.filter(p => p.id !== 'lens' || glasses.some(g => g.lens)).map(p => this.row(p, 'Glasses')) : [])) : '',
      this.group('Skin', SKIN), v.has.hair ? this.group('Hair', HAIR) : '',
      v.has.beard ? this.group('Beard', BEARD, this.chips('Beard', [[0, 'Shaved'], [1.5, 'Stubble'], [5, 'Short'], [10, 'Full']],
        () => v.set.beard, k => this.grow(k), 'even')) : '',
      this.group('Eyes', EYE), this.foot('Reset the look', ['look'])]);
    page('view', 'View', () => [
      el('section', { class: 'first' }, el('h3', {}, 'Look from'),
        this.chips('View', [[0, 'Front'], [-40, 'Left'], [40, 'Right'], [90, 'Side'], [180, 'Back']],
          () => (v.moved && v.facing === 0 ? null : v.facing), k => v.view(k), 'even')),
      el('section', {}, el('h3', {}, 'Surface'), this.chips('Surface', [['skin', 'Skin'], ['clay', 'Clay'], ['wire', 'Wire']],
        () => s.surface, k => v.setSurface(k), 'even'),
        v.has.hair ? this.toggle('Hair', () => s.hair, x => v.setHair(x)) : ''),
      this.group('Camera', CAMERA), el('div', { class: 'foot' }, this.button('Reset the view', () => this.home()),
        this.button('Save picture', () => this.save())),
      this.about(J.meta)]);
    if (glasses.length) this.dock('glasses', 'Glasses', 'Glasses (key G)', () => this.wearGlasses(), () => s.wear[glasses[0].name]);
    this.dock('front', 'Front', 'Look from the front again (key R)', () => this.home());
    this.dock('save', 'Save', 'Save a picture', () => this.save());
    this.gear = this.dock('settings', 'Settings', 'Show or hide the settings (key P)', () => this.toggleOpen(), null, byId('gear'));
    this.gear.setAttribute('aria-controls', 'panel');
    this.keys(J);
    this.show('face');
    this.toggleOpen(!(innerHeight < 420 && innerWidth < 700), true);
  }

  /** what was measured and what is only a guess, in plain words; then the two licence lines that must stay with every copy */
  about(meta) {
    const guess = Object.entries(meta.guesses || {}).map(([k, t]) => (typeof t === 'string' ? t : Array.isArray(t) ? t.join(', ') : k)),
      box = el('section', { class: 'about' }, el('h3', {}, 'About this head'));
    box.append(el('p', {}, guess.length ? 'Guessed, not measured: ' + guess.join('; ') + '.' : 'Every part was measured in the videos.'),
      el('p', {}, 'Drawn with three.js, © three.js authors, MIT licence.'),
      el('p', {}, 'Head shape based on ICT-FaceKit, © 2020 USC Institute for Creative Technologies, MIT licence.'));
    return box;
  }

  /** a round button with a drawing; now() tells whether it is on */
  dock(id, t, tip, f, now, to = this.quick) {
    const b = el('button', { type: 'button', title: tip, 'aria-label': t, on: { click: f } });
    b.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"
      stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[id]}</svg>`;
    b.append(el('span', {}, t));
    if (now) this.syncs.push(() => b.setAttribute('aria-pressed', !!now()));
    to.append(b);
    return b;
  }

  /** arrow keys and letters */
  keys(J) {
    const v = this.v;
    this.canvas.addEventListener('keydown', e => {
      const c = v.camGet(), go = { ArrowLeft: { az: c.az - 5 }, ArrowRight: { az: c.az + 5 }, ArrowUp: { el: Math.min(60, c.el + 5) },
        ArrowDown: { el: Math.max(-25, c.el - 5) },
        PageUp: { dist: Math.max(14, c.dist / 1.1) }, PageDown: { dist: Math.min(260, c.dist * 1.1) } }[e.key];
      if (!go || e.metaKey || e.ctrlKey || e.altKey) return;
      v.camSet(go);
      e.preventDefault();
    });
    this.tabs.addEventListener('keydown', e => {
      const b = [...this.tabs.children], i = b.indexOf(document.activeElement), d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (i < 0 || !d) return;
      const n = b[(i + d + b.length) % b.length];
      this.show(n.id.slice(4));
      n.focus();
      e.preventDefault();
    });
    addEventListener('keydown', e => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const i = KEYS.indexOf(e.key), f = { g: () => this.wearGlasses(), r: () => this.home(),
        p: () => this.toggleOpen() }[e.key.toLowerCase()];
      if (i >= 0 && J.moods[i]) v.setMood(J.moods[i].key);
      else if (f) f();
    });
  }

  /** glasses on or off */
  wearGlasses() {
    const g = Object.values(this.v.items).find(i => i.glasses);
    if (g) this.v.setWear(g.name, !this.v.state.wear[g.name]);
  }

  /** view from the front, head and eyes straight */
  home() {
    this.v.view(0);
    this.v.moved = false;
  }

  /** the beard buttons let it grow or shave it off while one looks */
  grow(mm) {
    const v = this.v, from = v.set.beard, t0 = performance.now(), calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const step = () => {
      const k = calm ? 1 : Math.min(1, (performance.now() - t0) / 700);
      v.put('beard', from + (mm - from) * k);
      if (k < 1) requestAnimationFrame(step);
    };
    step();
  }

  async save() {
    await this.v.save();
    this.say('Picture saved');
  }

  /** open one page of the panel */
  show(id) {
    this.tab = id;
    for (const b of this.tabs.children) {
      const on = b.id === 'tab-' + id;
      b.setAttribute('aria-selected', on);
      b.tabIndex = on ? 0 : -1;
    }
    for (const p of this.body.children) p.hidden = p.id !== 'page-' + id;
    this.body.scrollTop = 0;
  }

  /** open or close the panel; first = without movement */
  toggleOpen(on = !this.open, first) {
    this.open = on;
    document.body.classList.toggle('closed', !on);
    if (!on && this.panel.contains(document.activeElement)) this.gear.focus({ preventScroll: true });
    this.panel.inert = !on;
    this.gear.setAttribute('aria-expanded', on);
    if (!first) this.v.reframe();
  }

  /** every picture: lit buttons, gliding sliders, pads */
  frame(dt) {
    const s = this.v.state, now = JSON.stringify([s, this.v.set.beard, this.v.facing, this.v.moved]), k = 1 - Math.exp(-dt * 14);
    if (now !== this.last) {
      this.last = now;
      this.syncs.forEach(f => f());
      this.body.classList.toggle('apart', !s.both);
    }
    if (!this.open) return;
    for (const r of this.rows[this.tab]) {
      const to = [this.read(r.p, 0), this.read(r.p, 1)], near = (r.p.max - r.p.min) * 1e-3;
      r.show = r.show.map((x, i) => (r.held || r.p.cam || Math.abs(to[i] - x) < near ? to[i] : x + (to[i] - x) * k));
      const key = r.show.map(x => x.toFixed(3)) + s.both + this.v.rest?.(r.p.cam ? 'turn' : r.p.id).toFixed(3);
      if (key !== r.key) { r.key = key; this.paint(r); }
    }
    this.pads.forEach(f => f());
  }

  /** what the panel and the buttons cover, so that the head stands in the free part */
  insets() {
    const p = this.panel, q = this.quick, side = matchMedia('(min-width: 761px), (max-height: 520px)').matches,
      r = { top: 0, right: 0, bottom: 0, left: 0 };
    if (side) {
      r.bottom = innerHeight - q.offsetTop + 8;
      if (this.open) r.right = innerWidth - p.offsetLeft + 8;
    } else {
      r.top = q.offsetTop + q.offsetHeight + 12;
      if (this.open) r.bottom = innerHeight - p.offsetTop + 4;
    }
    return r;
  }
}
