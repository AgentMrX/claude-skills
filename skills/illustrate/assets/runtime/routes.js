/* ================= leader lines =================
   Every thin line of the page (a label's leader, the magnifier's hairline, a side box's) is routed here. The rule is
   the reference books' own: a leader runs straight when it can; when something is in its way it leaves the text by a
   short 45 degree leg and then runs level or upright to the part; a second bend only when that is not enough. No line
   comes nearer than LINE.margin to any text, runs through the magnifier or touches another line; one that cannot is
   not drawn. scripts/route.py is the same router, step for step: the build routes the same lines with it. */
const LINE = LAYOUT.lines;
const ROUTE = (function(){
  const Q2 = Math.SQRT1_2, DIR = [[1, 0], [Q2, Q2], [0, 1], [-Q2, Q2], [-1, 0], [-Q2, -Q2], [0, -1], [Q2, -Q2]];
  const M = LINE.margin, LEG = LINE.minLeg, C = LINE.cost;
  // does the segment touch the rectangle grown by m?
  function hits(a, b, r, m){
    const x0 = r[0] - m, y0 = r[1] - m, x1 = r[2] + m, y1 = r[3] + m;
    if ((a[0] <= x0 && b[0] <= x0) || (a[0] >= x1 && b[0] >= x1) || (a[1] <= y0 && b[1] <= y0) || (a[1] >= y1 && b[1] >= y1)) return false;
    let t0 = 0, t1 = 1; const dx = b[0] - a[0], dy = b[1] - a[1];
    for (const [p, q] of [[-dx, a[0] - x0], [dx, x1 - a[0]], [-dy, a[1] - y0], [dy, y1 - a[1]]]){
      if (Math.abs(p) < 1e-9){ if (q <= 0) return false; continue; }
      const t = q/p; if (p < 0){ if (t > t0) t0 = t; } else if (t < t1) t1 = t; if (t0 >= t1) return false; }
    return true;
  }
  function pointSeg(p, a, b){ const vx = b[0]-a[0], vy = b[1]-a[1], l = vx*vx + vy*vy, t = l < 1e-9 ? 0 : Math.max(0, Math.min(1, ((p[0]-a[0])*vx + (p[1]-a[1])*vy)/l)); return Math.hypot(p[0]-a[0]-t*vx, p[1]-a[1]-t*vy); }
  function segGap(a, b, c, d){
    const o = (p, q, r) => (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0]);
    if (o(a, b, c)*o(a, b, d) < 0 && o(c, d, a)*o(c, d, b) < 0) return 0;
    return Math.min(pointSeg(a, c, d), pointSeg(b, c, d), pointSeg(c, a, b), pointSeg(d, a, b));
  }
  function lineGap(P, S){ let g = 1e9; for (let i=0;i<P.length-1;i++) for (let j=0;j<S.length-1;j++) g = Math.min(g, segGap(P[i], P[i+1], S[j], S[j+1])); return g; }
  // may this path be drawn? null when not, else what its closeness to text costs
  function clear(P, L, world){
    let near = 0;
    for (const r of world.rects){ if (r === L.own) continue; let n = false; for (let i=0;i<P.length-1;i++){ if (hits(P[i], P[i+1], r, M)) return null; if (!n && hits(P[i], P[i+1], r, M + 6)) n = true; } if (n) near += C.near; }
    const o = world.circle; if (o) for (let i=0;i<P.length-1;i++) if (pointSeg([o[0], o[1]], P[i], P[i+1]) < (L.lens ? (i ? o[2] + M : o[2] - 0.6) : o[2] + M)) return null;
    return near;
  }
  const len = P => { let s = 0; for (let i=1;i<P.length;i++) s += Math.hypot(P[i][0]-P[i-1][0], P[i][1]-P[i-1][1]); return s; };
  // S + a*d + b*e = E, both legs long enough
  function two(S, E, d, e){ const x = E[0]-S[0], y = E[1]-S[1], k = d[0]*e[1] - d[1]*e[0], a = (x*e[1] - y*e[0])/k, b = (d[0]*y - d[1]*x)/k; return a >= LEG && b >= LEG ? [a, b] : null; }
  const step = (p, d, a) => [p[0] + d[0]*a, p[1] + d[1]*a];
  function paths(L, bends){   // [[path, cost, end], ...] with this many bends, whatever is in their way
    const out = [];
    (bends ? L.ends.slice(0, LINE.bendEnds) : L.ends).forEach((E, ei) => {   // bent lines try only the likeliest points
      if (bends === 0){
        const st = L.lens ? [{p:step(L.lens, unit(L.lens, E.p), L.lens[2]), n:unit(L.lens, E.p), k:0}].concat(L.starts) : L.starts;
        st.forEach(S => { const u = unit(S.p, E.p), t = u[0]*S.n[0] + u[1]*S.n[1]; if (t < LINE.outward || Math.hypot(E.p[0]-S.p[0], E.p[1]-S.p[1]) < LEG) return; out.push([[S.p, E.p], S.k + E.k + (L.lens ? (1 - t)*C.rim : 0), ei]); });
        return;
      }
      L.starts.forEach(S => { if (L.lens && S.n[0]*(E.p[0]-S.p[0]) + S.n[1]*(E.p[1]-S.p[1]) <= 0) return; DIR.forEach((d, i) => { const t = d[0]*S.n[0] + d[1]*S.n[1]; if (t < 0.6) return; const k = S.k + E.k + (L.lens ? (1 - t)*C.rim : 0);
        [1, 7].forEach(q => { const e = DIR[(i + q) % 8];
          if (bends === 1){ const s = two(S.p, E.p, d, e); if (!s) return; const diag = i % 2 ? s[0] : s[1]; out.push([[S.p, step(S.p, d, s[0]), E.p], k + C.bend + (i % 2 ? 0 : C.levelFirst) + Math.max(0, diag - LINE.shortLeg)*C.longDiagonal, ei]); return; }
          LINE.jogs.forEach(a => { const P1 = step(S.p, d, a); [0, 2*q % 8].forEach(w => { const f = DIR[(i + w) % 8], s = two(P1, E.p, e, f); if (!s) return; out.push([[S.p, P1, step(P1, e, s[0]), E.p], k + C.twoBends, ei]); }); }); }); }); });
    });
    return out;
  }
  function unit(a, b){ const x = b[0]-a[0], y = b[1]-a[1], l = Math.hypot(x, y) || 1; return [x/l, y/l]; }
  // the drawable paths of one line with up to so many bends, best first
  function options(L, world, bends, fixed){
    const out = [], per = {}; for (let n=0;n<=bends;n++) paths(L, n).forEach(([P, k, e]) => { const w = clear(P, L, world); if (w === null) return; let c = len(P) + k + w; for (const F of fixed){ const g = lineGap(P, F); if (g < LINE.apart) return; if (g < LINE.bunch) c += C.bunch; } out.push({P, c, e, i:out.length}); });
    // the best few for every point it may go to, so that there is always another way to weigh
    return out.sort((a, b) => Math.abs(a.c - b.c) > 1e-6 ? a.c - b.c : a.i - b.i).filter(o => (per[o.e] = (per[o.e] || 0) + 1) <= LINE.perEnd).slice(0, LINE.keep);
  }
  // one path for each line, none touching another, for the least cost; a line may be left out, at a price
  function choose(given){
    const n = given.length, order = given.map((l, i) => i).sort((a, b) => given[a].length - given[b].length || a - b), lists = order.map(i => given[i]);   // the line with the least choice first
    const floor = new Array(n + 1).fill(0); for (let i=n-1;i>=0;i--) floor[i] = floor[i+1] + Math.min(C.drop, lists[i].length ? lists[i][0].c : C.drop);
    let best = 1e18, pick = null, nodes = 0; const cur = [], seen = new Map(); lists.forEach((l, i) => l.forEach((o, j) => { o.id = i*1000 + j; }));
    const gap = (a, b) => { const k = a.id*100000 + b.id; let g = seen.get(k); if (g === undefined){ g = lineGap(a.P, b.P); seen.set(k, g); } return g; };
    (function go(i, c){ if (c + floor[i] >= best - (best < 1e17 ? LINE.slack : 0) || nodes++ > LINE.nodes) return; if (i === n){ best = c; pick = cur.slice(); return; }
      for (const o of lists[i]){ let k = o.c, ok = true; for (const p of cur){ if (!p) continue; const g = gap(o, p); if (g < LINE.apart){ ok = false; break; } if (g < LINE.bunch) k += C.bunch; } if (!ok) continue; cur.push(o); go(i + 1, c + k); cur.pop(); }
      cur.push(null); go(i + 1, c + C.drop); cur.pop(); })(0, 0);
    const back = new Array(n).fill(null); if (pick) order.forEach((i, j) => { back[i] = pick[j]; }); return {pick:back, cost:best};
  }
  function solve(lines, world, fixed){
    if (!lines.length) return {paths:[], cost:0};
    let r = null; for (let b=0;b<=2;b++){ const lists = lines.map(L => options(L, world, b, fixed || [])); r = choose(lists); if (r.pick.every(p => p)) break; }
    return {paths:r.pick.map(p => p ? p.P : null), cost:r.cost};
  }
  // labels first, so that they keep their place from step to step; the magnifier's hairline finds its way round them, and only
  // when it cannot (or only with two bends) are all of them weighed together
  function page(labels, lens, boxes, world){
    let a = solve(labels, world), l = lens ? solve([lens], world, a.paths.filter(p => p)) : {paths:[null], cost:0};
    if (lens && (!l.paths[0] || l.paths[0].length > 3)){ const j = solve(labels.concat([lens]), world); if (j.paths[labels.length] && j.cost < a.cost + l.cost - C.joint) { a = {paths:j.paths.slice(0, -1)}; l = {paths:[j.paths[labels.length]]}; } }
    const fixed = a.paths.concat(l.paths).filter(p => p), b = [];
    boxes.forEach(B => { const r = solve([B], world, fixed).paths[0]; b.push(r); if (r) fixed.push(r); });
    return {labels:a.paths, lens:l.paths[0], boxes:b};
  }
  // the lines of a small label (scripts/route.py, name_lines): one, straight or with one bend, or a fork of two or three
  // straight ones that leave the text at one point. null when there is no clean way
  function name(J, world, fixed){
    if (J.targets.length === 1){ for (let b=0;b<=1;b++){ const o = options({starts:J.starts, ends:J.targets[0], own:J.own}, world, b, fixed); if (o.length) return {paths:[o[0].P], cost:o[0].c}; } return null; }
    let best = null; for (const S of J.starts){ const got = []; let cost = S.k, ok = true;
      for (const g of J.targets){ let one = null; for (const E of g){ const P = [S.p, E.p], dx = E.p[0] - S.p[0], dy = E.p[1] - S.p[1], n = Math.hypot(dx, dy) || 1; if ((dx*S.n[0] + dy*S.n[1])/n < LINE.outward || n < LINE.minLeg) continue; const w = clear(P, J, world); if (w === null || fixed.some(F => lineGap(P, F) < LINE.apart)) continue; const k = 0.6*n + w + E.k; if (!one || k < one.k - 1e-9) one = {P, k}; } if (!one){ ok = false; break; } got.push(one.P); cost += one.k; }
      if (ok && (!best || cost < best.cost - 1e-9)) best = {paths:got, cost}; }
    return best;
  }
  // a finished route, allowing for rounding
  function legal(P, L, world){ for (let i=0;i<P.length-1;i++){ if (world.rects.some(r => r !== L.own && hits(P[i], P[i+1], r, M - 0.4))) return false; if (world.circle && pointSeg(world.circle, P[i], P[i+1]) < world.circle[2] + (L.lens ? (i ? 5.5 : -1) : M - 0.4)) return false; } return true; }
  return {page, name, solve, clear, legal, lineGap, hits, pointSeg, len};
})();
// where a line may leave a text: the usual place first, then its other lines and sides. r: the text's own rectangle
function textStarts(side, r, lx, lines){
  const g = LINE.gap, k = LINE.cost, h = (r[3] - r[1])/Math.max(1, lines), out = [], w = r[2] - r[0], add = (x, y, nx, ny, c) => out.push({p:[x, y], n:[nx, ny], k:c});
  if (side === 'L' || side === 'R'){ const x = side === 'L' ? r[2] + g : r[0] - g, n = side === 'L' ? 1 : -1; for (let i=0;i<lines;i++) add(x, r[1] + 10 + i*h, n, 0, i*k.otherLine); const X = side === 'L' ? r[2] - 16 : r[0] + 16; add(X, r[1] - g, 0, -1, k.otherSide); add(X, r[3] + g, 0, 1, k.otherSide); }
  else { const y = side === 'T' ? r[3] + g : r[1] - g, n = side === 'T' ? 1 : -1; add(lx, y, 0, n, 0); [0.1, 0.5, 0.85].forEach(f => add(r[0] + w*f, y, 0, n, k.otherLine)); const Y = side === 'T' ? r[3] - h/2 : r[1] + h/2; add(r[0] - g, Y, -1, 0, k.otherSide); add(r[2] + g, Y, 1, 0, k.otherSide); }
  return out;
}
function nameStarts(r){
  const g = LAYOUT.names.gap, x = (r[0] + r[2])/2, y = (r[1] + r[3])/2, out = [{p:[r[2] + g, y], n:[1, 0], k:0}, {p:[r[0] - g, y], n:[-1, 0], k:0}, {p:[x, r[3] + g - 2], n:[0, 1], k:2}, {p:[x, r[1] - g + 1], n:[0, -1], k:2}];
  [0.2, 0.8].forEach(f => { const X = r[0] + (r[2] - r[0])*f; out.push({p:[X, r[3] + g - 2], n:[0, 1], k:5}, {p:[X, r[1] - g + 1], n:[0, -1], k:5}); }); return out;
}
function rimStarts(c){ const out = []; for (let i=0;i<24;i++){ const a = i*Math.PI/12, n = [Math.cos(a), Math.sin(a)]; out.push({p:[c[0] + n[0]*c[2], c[1] + n[1]*c[2]], n, k:0}); } return out; }
function boxStarts(r){ const g = 0.6, out = []; for (let i=1;i<6;i++){ const x = r[0] + (r[2]-r[0])*i/6, y = r[1] + (r[3]-r[1])*i/6; out.push({p:[r[2] + g, y], n:[1, 0], k:0}, {p:[r[0] - g, y], n:[-1, 0], k:0}, {p:[x, r[1] - g], n:[0, -1], k:0}, {p:[x, r[3] + g], n:[0, 1], k:0}); } return out; }
