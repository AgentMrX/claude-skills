/* ================= machines with more than one axis =================
   A crank that drives a piston through a rod, cams that push valves, a pair of gears. Every motion follows from the
   crank's angle alone (degrees; 0 is top dead centre at the start of the cycle), by the same laws as scripts/mech.py:
   keep the two alike. A machine without `axes` never comes here (MECH is null). */
const MECH = DATA.axes ? (function(){
  const RAD = Math.PI/180, V = (x, y, z) => new T.Vector3(x, y, z), loc = (r, s, ph) => V(r*Math.sin(ph*RAD), s, r*Math.cos(ph*RAD));
  const AX = {}, links = DATA.links || {}, spools = DATA.spools || {}, CY = DATA.cycle, cyc = CY.kind === 'four-stroke' ? 720 : 360, start = CY.start || 0;
  Object.keys(DATA.axes).forEach(k => { const a = DATA.axes[k], y = a.toward === 'along' ? V(0, 1, 0) : loc(1, 0, a.toward), z = a.toward === 'along' ? V(0, 0, 1) : V(0, 1, 0);
    AX[k] = new T.Matrix4().makeBasis(new T.Vector3().crossVectors(y, z), y, z).setPosition(loc(...a.at)); });
  const col = (m, i) => new T.Vector3().setFromMatrixColumn(m, i), org = m => new T.Vector3().setFromMatrixPosition(m), axisOf = s => AX[spools[s].axis];
  const alike = (a, b) => { const q = col(axisOf(a), 1).dot(col(axisOf(b), 1)); return q > 0.9999 ? 1 : q < -0.9999 ? -1 : 0; };
  // how fast each shaft turns for one turn of the crank
  const rate = {}; rate[CY.crank] = spools[CY.crank].dir || 1;
  for (let n=0;n<=Object.keys(links).length;n++) Object.values(links).forEach(k => { if (k.type !== 'gears' && k.type !== 'timing' || !(k.from in rate) || k.to in rate) return;
    rate[k.to] = k.type === 'gears' ? -(alike(k.from, k.to) > 0 ? 1 : -1)*rate[k.from]*k.teeth[0]/k.teeth[1] : (k.dir || 1)*Math.abs(rate[k.from])*k.ratio; });
  // the crank's angle begins again at 0 after every cycle, but a geared shaft need not be back where it began by then (8 teeth
  // on 32: a quarter turn). over: how far such a shaft gets in one cycle; n below: the whole cycles gone by before this one
  const mod = (a, n) => ((a % n) + n) % n, over = {}, angle = (s, th, n) => (rate[s] || 0)*th + (n && over[s] ? mod(n*over[s], 360) : 0);
  Object.keys(rate).forEach(s => { const a = mod(rate[s]*cyc, 360); if (a > 1e-6 && a < 360 - 1e-6) over[s] = a; });
  // after so many cycles every shaft is back at once (40: later, or never)
  let laps = 1; while (laps < 40 && Object.values(over).some(a => Math.abs(laps*a/360 - Math.round(laps*a/360)) > 1e-6)) laps++;
  const slide = (R, L, th) => { const a = th*RAD; return R*Math.cos(a) + Math.sqrt(Math.max(0, L*L - Math.pow(R*Math.sin(a), 2))); };
  // (an eccentric is a follower with a rod: a round disc set off its shaft, in a ring at the end of that rod; it never rests)
  const lift = (k, th) => { if (k.rod){ const a = 2*Math.PI*(th - k.highest)/cyc, e = k.lift/2; return e*Math.cos(a) + Math.sqrt(k.rod*k.rod - Math.pow(e*Math.sin(a), 2)) - k.rod; } const u = mod(th - k.opens, cyc)/(k.closes - k.opens); return u < 1 ? k.lift*Math.pow(Math.sin(Math.PI*u), 2) : 0; };
  const way = k => k.pushes ? (k.pushes === 'down' ? -1 : 1) : org(axisOf(k.cam)).y > org(axisOf(CY.crank)).y ? -1 : 1;
  function pose(key, th, n){
    if (key.startsWith('about ')) return AX[key.slice(6)].clone();
    if (key.startsWith('spool ')){ const s = key.slice(6); return axisOf(s).clone().multiply(new T.Matrix4().makeRotationY(angle(s, th, n)*RAD)); }
    const [name, end] = key.split('.'), k = links[name];
    if (k.type === 'follower' && end === 'rod'){ const F = axisOf(k.cam), A = AX[k.axis], a = (nose(name) + angle(k.cam, th))*RAD, e = k.lift/2, off = org(A).applyMatrix4(F.clone().invert()).y, foot = org(F).applyMatrix4(A.clone().invert()).y;
      const pin = V(e*Math.sin(a), off, e*Math.cos(a)).applyMatrix4(F), top = V(0, foot + way(k)*(k.rod + lift(k, th)), 0).applyMatrix4(A), y = col(F, 1), z = top.sub(pin).divideScalar(k.rod);
      return new T.Matrix4().makeBasis(new T.Vector3().crossVectors(y, z), y, z).setPosition(pin); }
    if (k.type === 'follower'){ const m = AX[k.axis].clone(); return m.setPosition(org(m).addScaledVector(col(m, 1), lift(k, th)*way(k))); }
    const F = axisOf(k.crank), a = angle(k.crank, th)*RAD, pin = V(k.throw*Math.sin(a), 0, k.throw*Math.cos(a)).applyMatrix4(F), top = V(0, org(F).y + slide(k.throw, k.rod, th), 0);
    if (end !== 'rod') return new T.Matrix4().makeTranslation(top.x, top.y, top.z);
    const y = col(F, 1), z = top.clone().sub(pin).divideScalar(k.rod);
    return new T.Matrix4().makeBasis(new T.Vector3().crossVectors(y, z), y, z).setPosition(pin);
  }
  // ---- outlines, [x, z] about a shaft: the cam that gives its valve this lift through the roller, and a gear's teeth
  function camOutline(name, n){
    const k = links[name]; if (k.rod){ const t = nose(name)*RAD, P = []; for (let i=0;i<n;i++){ const a = 2*Math.PI*i/n; P.push([k.lift/2*Math.sin(t) + k.base*Math.sin(a), k.lift/2*Math.cos(t) + k.base*Math.cos(a)]); } return P; }
    const w = 360*(k.closes - k.opens)/cyc, c0 = k.base + k.roller, P = [], turn = nose(name)*RAD, ct = Math.cos(turn), st = Math.sin(turn);
    for (let i=0;i<n;i++){ const a = -180 + 360*i/n, u = (a + w/2)/w, on = u > 0 && u < 1, h = on ? k.lift*Math.pow(Math.sin(Math.PI*u), 2) : 0, dh = on ? k.lift*Math.PI/(w*RAD)*Math.sin(2*Math.PI*u) : 0;
      const s = Math.sin(a*RAD), c = Math.cos(a*RAD), r = c0 + h, tx = dh*s + r*c, tz = dh*c - r*s, L = Math.hypot(tx, tz), x = r*s + k.roller*tz/L, z = r*c - k.roller*tx/L;
      P.push([x*ct + z*st, z*ct - x*st]); }
    return P;
  }
  function nose(name){ const k = links[name], up = col(AX[k.axis], 1).multiplyScalar(way(k)), R = axisOf(k.cam).clone().setPosition(0, 0, 0).invert(), q = up.applyMatrix4(R); return Math.atan2(q.x, q.z)/RAD - angle(k.cam, k.rod ? k.highest : (k.opens + k.closes)/2); }
  function mesh(k){
    const A = axisOf(k.from), B = axisOf(k.to), dir = (F, p) => { const q = p.applyMatrix4(F.clone().invert()); return Math.atan2(q.x, q.z)/RAD; }, pa = dir(A, org(B))*k.teeth[0]/360;
    return dir(B, org(A)) - (alike(k.from, k.to) > 0 ? 0.5 - pa : pa - 0.5)*360/k.teeth[1];
  }
  function gearOutline(name, end){
    const k = links[name], z = k.teeth[end === 'to' ? 1 : 0], m = k.module, rp = z*m/2, ra = rp + 0.92*m, rf = rp - 1.15*m, ph = end === 'to' ? mesh(k) : 0, P = [];
    for (let i=0;i<z;i++) [[-0.36, rf], [-0.245, rp], [-0.12, ra], [0.12, ra], [0.245, rp], [0.36, rf]].forEach(([f, r]) => { const a = (360*(i + f)/z + ph)*RAD; P.push([r*Math.sin(a), r*Math.cos(a)]); });
    return P;
  }
  // where a follower's roller stands on its own axis while the valve is shut, and the way it lies
  function roller(name){ const k = links[name], F = axisOf(k.cam), I = AX[k.axis].clone().invert(), y = col(F, 1).applyMatrix4(I.clone().setPosition(0, 0, 0)); return {s:org(F).applyMatrix4(I).y + way(k)*(k.base + k.roller), phi:Math.atan2(y.x, y.z)/RAD, radius:k.roller}; }
  const keyOf = sh => { const k = links[sh.link]; return sh.type === 'cam' ? 'spool ' + k.cam : sh.type === 'gear' ? 'spool ' + k[sh.end] : sh.type === 'roller' ? sh.link : sh.rides || (sh.spool && spools[sh.spool].axis ? 'spool ' + sh.spool : sh.about ? 'about ' + sh.about : null); };
  // one group for everything fixed to the same body; the machine's group holds them all
  const groups = {}; let host = null, theta = start, gone = 0, moved = -1;
  function group(key){ if (!groups[key]){ const g = new T.Group(); g.userData.body = key; g.matrixAutoUpdate = false; g.matrix.copy(pose(key, theta, gone)); host.add(g); groups[key] = g; } return groups[key]; }
  const each = [];        // springs and the gas in the cylinder: what changes its shape as the crank turns
  function place(){ if (moved === theta) return; moved = theta; Object.keys(groups).forEach(k => { if (!k.startsWith('about ')){ groups[k].matrix.copy(pose(k, theta, gone)); groups[k].matrixWorldNeedsUpdate = true; } }); each.forEach(f => f(theta)); }
  const lay = Object.values((DATA.cut || {}).layers || {}), half = lay.length ? lay.reduce((a, b) => b[1] - b[0] > a[1] - a[0] ? b : a) : [-90, 90];
  return {cyc, start, links, half, pose, lift, slide, way, camOutline, gearOutline, roller, keyOf, group, place, each, driver:CY.crank, frame:k => AX[k],
    mount(g){ host = g; }, theta:() => theta, gone:() => gone, laps,
    // put at an angle of one cycle (the first, unless said), or moved on to an angle: the short way round, over the end of the cycle too
    set(th, n){ theta = mod(th, cyc); if (gone !== (n || 0)){ gone = n || 0; moved = -1; } },
    to(th){ const t = mod(th, cyc); gone += theta - t > cyc/2 ? 1 : t - theta > cyc/2 ? -1 : 0; theta = t; },
    moves:key => !!key && !key.startsWith('about '),
    // does this mesh look the same at every crank angle?
    still(o){ if (o.userData.flex || o.material.userData && o.material.userData.gas) return false; for (let q = o; q && q !== host; q = q.parent) if (q.userData.body && !q.userData.body.startsWith('about ')) return false; return true; },
    // a point of a moving body, given where it is on the opening page: where it is now (or at th)
    carry(key, p, th){ return p.applyMatrix4(pose(key, start).invert()).applyMatrix4(th === undefined ? pose(key, theta, gone) : pose(key, th)); },
    ref(S){ return !S || !S.crank ? start : S.moment !== undefined ? S.moment : (S.crank[0] + S.crank[1])/2; },
    table(P){ const t = mod(theta, cyc); let i = 0; while (i < P.length && P[i][0] <= t) i++; const n = P.length, a = i ? P[i-1] : [P[n-1][0] - cyc, P[n-1][1]], b = i < n ? P[i] : [P[0][0] + cyc, P[0][1]]; return a[1] + (b[1] - a[1])*(t - a[0])/((b[0] - a[0]) || 1); },
    // a step goes through its own stretch of the turn slowly, rests a moment at its end and comes round again quickly
    dwell:0,
    advance(st, dt, w, pace){
      if (!st){ this.dwell = 0; this.to(theta + w*360*dt); return; }
      const p = mod(theta - st[0], cyc), span = st[1] - st[0];
      if (p < span){ const q = p + span/3.0*pace*dt; if (q < span){ this.to(st[0] + q); this.dwell = 0; } else this.to(st[1] - 1e-3); if (q >= span && (this.dwell += dt) > 0.8) this.to(st[1]); }
      else { const q = p + (cyc - span)/1.1*dt; this.to(q >= cyc ? st[0] : st[0] + q); this.dwell = 0; }
    }};
})() : null;
