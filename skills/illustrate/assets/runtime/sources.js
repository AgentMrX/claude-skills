/* ---------------- sources: the list of what each claim of the page rests on ----------------
   The control stands in the row of Reset view, at its right end; under the page, at its full size, where a narrow window
   shows the page small. The list lies over the page in the window's own px, so that it can be read at any scale, and nothing
   of the page moves for it. It holds what the drawing simplifies, the facts, the side boxes,
   the proportions that were measured, and the credits. */
(() => {
  const btn = $('sources'), row = btn.parentNode, panel = $('sourceList'), body = panel.querySelector('div');
  const web = u => /^https?:\/\//i.test(u || '') ? u : null;
  const link = (name, u) => web(u) ? '<a href="' + esc(u).replace(/"/g, '&quot;') + '" target="_blank" rel="noopener">' + esc(name) + '</a>' : esc(name);
  const entry = (claim, S) => '<li>' + (claim ? '<p>' + esc(claim) + '</p>' : '') + S.map(s => '<p class="from">' + link(s.name, s.url)
    + [].concat(s.quote || []).map(q => ' <q>' + esc(q) + '</q>').join('') + '</p>').join('') + '</li>';
  const group = (title, items) => items.length ? '<h3>' + esc(title) + '</h3><ul role="list">' + items.join('') + '</ul>' : '';
  const html = group(word('simplifies'), (DATA.simplified || []).map(t => entry(t, [])))
    + group(word('facts'), (DATA.facts || []).filter(f => f.source).map(f => entry(f.text, [f.source])))
    + (DATA.boxes || []).map(b => group(b.title, (b.sources || []).map(s => entry('', [s])))).join('')
    + group(word('proportions'), (DATA.measured || []).map(m => entry(m.what.charAt(0).toLocaleUpperCase(LANG) + m.what.slice(1), m.sources)))
    + group(word('creditsTitle'), (DATA.credits || []).map(c => '<li><p class="from">' + link(c.name, c.url) + '</p><p>' + esc(word('credit', c)) + '</p></li>'));
  if (!html){ btn.remove(); panel.remove(); return; }
  body.innerHTML = html;
  const small = window.matchMedia('(orientation:portrait) and (max-width:600px)');
  // above the control, from the left edge of the cutaway's block and no higher than the page's title; what does not fit scrolls inside
  const place = () => {
    const home = small.matches ? document.body : row; if (btn.parentNode !== home) home.appendChild(btn);
    if (panel.hidden) return;
    const r = btn.getBoundingClientRect(), left = small.matches ? 0 : row.getBoundingClientRect().left;
    panel.style.fontSize = 13*clamp(scale, 1, 2) + 'px';
    panel.style.left = clamp(left, 12, Math.max(12, innerWidth - panel.offsetWidth - 12)) + 'px';
    panel.style.bottom = (innerHeight - r.top + 10) + 'px'; panel.style.maxHeight = (r.top - 10 - (small.matches ? 12 : Math.max(12, stageY + 80*scale))) + 'px';
  };
  const show = (on, back) => {
    panel.hidden = !on; btn.setAttribute('aria-expanded', String(on)); place();
    if (on){ panel.scrollTop = 0; panel.focus({preventScroll:true}); } else if (back) btn.focus({preventScroll:true});
  };
  btn.hidden = false;
  btn.addEventListener('click', () => show(panel.hidden, true));
  const outside = e => { if (!panel.hidden && !panel.contains(e.target) && !btn.contains(e.target)) show(false); };
  document.addEventListener('pointerdown', outside, true); document.addEventListener('focusin', outside);
  // before the page's own keys: Escape shuts the list alone, and the arrows and the space bar scroll it
  window.addEventListener('keydown', e => {
    if (panel.hidden) return;
    if (e.key === 'Escape'){ show(false, true); e.preventDefault(); e.stopPropagation(); }
    else if (panel.contains(e.target)) e.stopPropagation();
  }, true);
  addEventListener('resize', place); small.addEventListener('change', place); place();
})();
