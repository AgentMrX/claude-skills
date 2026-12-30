/* ---------------- the levels at the top right: which of them the reader can set, and how ----------------
   A gauge follows quantities, and most of those follow the page's one control. Where a value is a plain function of that control,
   one place of the control for each value, the gauge can be set by hand: the control goes to the place at which the gauge reads
   the wanted value. A value that goes by a clock or a crank, that is stored or only ever rises, that a switch turns on and off, or
   that stands still over a good part of the control's way has no such place, and its gauge only shows. */
const LEVELS = (function(){
  const FINE = 200, STANDS = 0.1;      // places of the control that are compared; the share of its way over which a value may stand still
  // the value of a quantity once everything has settled, with the control at c (hold: what a step holds); null when the control does not say it
  function rest(MO, name, c, hold){
    const D = MO.quantities || {}, stored = new Set((MO.events || []).flatMap(e => Object.keys(e.set || {})));
    const all = (L, f) => { const v = L.map(q => at(q, 1)); return v.some(x => x === null) ? null : f(v); };
    let deep = 0;
    const at = k => {
      if (k === 'drive') return MO.position ? null : c;
      if (hold && hold[k] !== undefined && hold[k] !== null) return hold[k];
      if (MO.position && k === 'play') return interp(MO.position.way, c);
      const d = D[k]; if (!d || stored.has(k) || deep > 40) return null;
      deep++;
      const one = f => { const v = at(d.of); return v === null ? null : f(v); };
      const v = d.type === 'table' ? one(x => interp(d.points, x)) : d.type === 'lag' ? at(d.target) : d.type === 'pow' ? one(x => (d.scale ?? 1)*Math.pow(Math.max(0, x), d.exp))
        : d.type === 'abs' ? one(x => Math.abs(x)*(d.scale ?? 1)) : d.type === 'pos' ? one(x => Math.max(0, x)*(d.scale ?? 1))
        : d.type === 'sum' ? all(d.terms.map(t => t[0]), V => V.reduce((a, x, i) => a + x*d.terms[i][1], 0)) : d.type === 'mul' ? all(d.of, V => V.reduce((a, x) => a*x, 1)) : null;
      deep--; return v;
    };
    return at(name);
  }
  // one gauge: null when it only shows, else {at: its value with the control at c, to: the place of the control for a value}
  function of(MO, g){
    const P = MO.position, D = MO.drive || {};
    if (g.words) return P ? {words:true} : null;
    if (!P && (MO.still || D.kind === 'switch' || (MO.events || []).some(e => e.set && e.set.drive !== undefined))) return null;
    const lo = P ? 0 : D.idle, at = (c, hold) => rest(MO, g.of, c, hold), C = Array.from({length:FINE + 1}, (_, i) => lo + (1 - lo)*i/FINE), V = C.map(c => at(c));
    if (V.some(v => v === null || !isFinite(v))) return null;
    const way = Math.sign(V[FINE] - V[0]), off = P ? V[0] : at(0); let still = 0;
    if (Math.abs(V[FINE] - V[0]) < 0.05 || (V[0] - off)*way < -1e-6) return null;
    for (let i=1;i<=FINE;i++){ const d = (V[i] - V[i-1])*way; if (d < -1e-6) return null; if (d < 1e-5) still++; }
    if (still > STANDS*FINE) return null;
    // a control with an off mark rests at 0 or from its lowest working place up; of values between those two the nearer one is taken
    const to = v => { let a = lo, b = 1; for (let i=0;i<40;i++){ const m = (a + b)/2; if ((at(m) - v)*way < 0) a = m; else b = m; } const c = (a + b)/2; return !P && Math.abs(v - off) < Math.abs(v - at(c)) ? 0 : c; };
    return {at, to, way};
  }
  return {of, rest};
})();
