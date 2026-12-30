/* ---------------- scene pieces and the picture renderer ----------------
   Larger reusable things built from the pieces above, then PIC: every piece by name with named parameters, as the
   subject data writes them ({"piece":"airliner","x":6,"y":63,"scale":1.05}). Parameters are checked by the
   validator against scripts/pieces.json before a page is built. */
const SCENE = (function(){
  const {f, ink, fine, P} = B6;
  // a runway seen from the side: grass beyond, the edge line, centre-line dashes and tyre marks; y: the tyre line
  function runway(gy, w, bottom){
    let s = '<path d="M0,'+f(gy - 1.5)+' L'+w+','+f(gy - 1.5)+' L'+w+','+bottom+' L0,'+bottom+' Z" fill="url(#b6tarmac)"/><path d="M0,'+f(gy - 7.5)+' L'+w+','+f(gy - 7.5)+' L'+w+','+f(gy - 1.5)+' L0,'+f(gy - 1.5)+' Z" fill="url(#b6grass)"/>';
    s += '<path d="M0,'+f(gy - 1.1)+' L'+w+','+f(gy - 1.1)+'" '+fine(0.8, '#f4f6f8')+'/>';
    for (let x=4; x<w; x+=28) s += '<path d="M'+x+','+f(gy + 12)+' L'+(x + 14)+','+f(gy + 12)+'" stroke="#f4f6f8" stroke-width="1.6"/>';
    s += '<path d="M2,'+f(gy + 5)+' C70,'+f(gy + 4)+' 150,'+f(gy + 4.4)+' '+(w - 2)+','+f(gy + 4)+'" '+fine(1.3, '#3a3f49')+' opacity="0.32"/>';
    return s;
  }
  const ground = (y, w, bottom) => '<path d="M0,'+y+' L'+w+','+y+' L'+w+','+bottom+' L0,'+bottom+' Z" fill="url(#b6ground)"/><path d="M0,'+y+' L'+w+','+y+'" '+fine(0.8, '#9fb486')+'/>';
  const at = (x, y, x0, y0, s) => '<g transform="translate('+f(x - x0)+','+f(y - y0)+')">'+s+'</g>';
  // a piece of airliner wing seen from below and in front: swept with a pylon for an engine, or straight
  function wingMount(x, y, kind){
    if (kind === 'straight') return at(x, y, 90, 11, '<path d="M90,13 L158,11 L160,19 L92,21 Z" fill="url(#b6paint)" '+ink(0.8)+'/><path d="M90,13 L158,11" '+fine(1, '#ffffff')+'/>');
    return at(x, y, 8, 4, '<path d="M8,8 L68,4 L80,10 L20,16 Z" fill="url(#b6paint)" '+ink(0.8)+'/><path d="M8,8 L68,4" '+fine(1, '#ffffff')+'/>'
      + '<path d="M28,15 L54,13 L56,22 L32,24 Z" fill="url(#b6paint)" '+ink(0.7)+'/>');
  }
  // the body of a turboprop's nacelle behind its propeller, with the exhaust stub
  function turbopropBody(x, y){
    return at(x, y, 104, 19, '<path d="M104,20 L140,19 C148,24 150,34 146,44 L140,50 L110,50 C104,44 102,30 104,20 Z" fill="url(#b6paint)" '+ink(0.9)+'/>'
      + '<path d="M140,36 L150,37 L150,42 L140,42 Z" fill="url(#b6steel)" '+ink(0.6)+'/>'
      + '<path d="M108,24 L136,23.4" '+fine(1.4, '#ffffff')+'/><path d="M104,35 C108,36 112,36.4 118,36.4" '+fine(0.5)+'/>');
  }
  // a slim turbojet: bare metal, heat-tinted toward the back, a convergent nozzle with petals, a hot jet
  function turbojet(x, y){
    let s = B6.jet(208, 40, 27, 6.4);
    s += '<path d="M166,30.4 L198,31.2 L208,34.4 L208,45.6 L198,48.8 L166,49.6 Z" fill="url(#b6steel)" '+ink(0.9)+'/>';
    s += '<path d="M182,30.8 L208,34.4 L208,45.6 L182,49.2 Z" fill="url(#b6heat)"/>';
    s += '<path d="M198,31.2 L208,34.4 L208,45.6 L198,48.8" fill="none" '+ink(0.8)+'/>';
    [178, 190].forEach(x => { s += '<path d="M'+x+','+f(30.6 + (x - 166)*0.025)+' L'+x+','+f(49.4 - (x - 166)*0.025)+'" '+fine(0.5)+'/>'; });
    [182].forEach(x => { for (let j=0;j<5;j++) s += '<circle cx="'+f(x + 1.4)+'" cy="'+f(33 + j*3.4)+'" r="0.35" fill="#4c5164"/>'; });
    for (let i=0;i<5;i++) s += '<path d="M'+f(199.5 + i*1.8)+','+f(32 + i*0.55)+' L'+f(199.5 + i*1.8)+','+f(48 - i*0.55)+'" '+fine(0.35, '#3a3d48')+'/>';
    s += '<ellipse cx="166" cy="40" rx="4" ry="9.8" fill="url(#b6paintH)" '+ink(0.9)+'/><ellipse cx="166.8" cy="40" rx="2.6" ry="7.6" fill="#1a2234"/>';
    s += B6.fanFace(167.2, 40, 2, 6.8, 12, {});
    s += '<path d="M170,34.4 L196,35.2" '+fine(1.4, '#ffffff')+' opacity="0.9"/>';
    return at(x, y, 166, 40, s);
  }
  // a pointed dark nose cone with a white spiral painted on the side facing us
  function swirlCone(cx, cy, R){
    const len = R*1.25, tipX = cx - len, r = R*0.34, rad = t => r*Math.min(1, Math.pow(t, 0.8)*1.04 + 0.02);
    const top = [], bot = []; for (let i=0;i<=24;i++){ const t = i/24; top.push([tipX + t*len, cy - rad(t)]); bot.push([tipX + t*len, cy + rad(t)]); }
    const out = P(top.concat(bot.reverse()))+'Z';
    let c = '<path d="'+out+'" fill="url(#b6navy)"/>';
    let run = [], runs = [];
    for (let i=3;i<=140;i++){ const t = i/140, a = 0.9 + TAU*1.6*t, z = Math.cos(a);
      if (z > 0.05) run.push([tipX + t*len + z*r*0.1, cy - rad(t)*Math.sin(a)]); else if (run.length){ runs.push(run); run = []; } }
    if (run.length) runs.push(run);
    runs.forEach(rn => { if (rn.length > 1) c += '<path d="'+P(rn)+'" fill="none" stroke="#ffffff" stroke-width="'+f(r*0.24)+'" stroke-linecap="round"/>'; });
    c += '<path d="M'+f(tipX + len*0.3)+','+f(cy - rad(0.3)*0.6)+'L'+f(cx - 4)+','+f(cy - r*0.62)+'" '+fine(r*0.14, '#ffffff')+' opacity="0.45"/>';
    return c + '<path d="'+out+'" fill="none" '+ink(1)+'/>';
  }
  // an engine on a test stand seen from the front left, its cowl running back to the right
  function testEngine(cx, cy, R, depth, o){
    o = o || {}; const k = 0.42, gy = o.ground || 100;
    let s = '';
    s += '<path d="M'+f(cx + depth*0.28)+','+f(cy + R*0.8)+' L'+f(cx + depth*0.2)+','+f(gy)+' M'+f(cx + depth*0.72)+','+f(cy + R*0.8)+' L'+f(cx + depth*0.82)+','+f(gy)+'" stroke="#b07a06" stroke-width="4.6"/>';
    s += '<path d="M'+f(cx + depth*0.28)+','+f(cy + R*0.8)+' L'+f(cx + depth*0.2)+','+f(gy)+' M'+f(cx + depth*0.72)+','+f(cy + R*0.8)+' L'+f(cx + depth*0.82)+','+f(gy)+'" stroke="#ffd34a" stroke-width="2.2"/>';
    s += '<path d="M'+f(cx)+','+f(cy - R)+'L'+f(cx + depth)+','+f(cy - R*0.94)+'L'+f(cx + depth)+','+f(cy + R*0.94)+'L'+f(cx)+','+f(cy + R)+'Z" fill="url(#b6paint)" '+ink(1)+'/>';
    s += '<path d="M'+f(cx + R*k + 3)+','+f(cy - R*0.55)+'L'+f(cx + depth)+','+f(cy - R*0.52)+'" '+fine(R*0.13, '#ffffff')+' opacity="0.9"/>';
    s += '<path d="M'+f(cx + depth*0.42)+','+f(cy - R*0.97)+'A'+f(R*k)+','+f(R*0.97)+' 0 0 1 '+f(cx + depth*0.42)+','+f(cy + R*0.97)+'" '+fine(0.6)+'/>';
    s += '<path d="M'+f(cx + depth*0.1)+','+f(cy + R*0.84)+' L'+f(cx + depth*0.9)+','+f(cy + R*0.8)+'" '+fine(0.45)+'/>';
    s += '<ellipse cx="'+f(cx)+'" cy="'+f(cy)+'" rx="'+f(R*k)+'" ry="'+f(R)+'" fill="url(#b6paintH)" '+ink(1.1)+'/>';
    s += '<ellipse cx="'+f(cx + R*k*0.16)+'" cy="'+f(cy)+'" rx="'+f(R*k*0.8)+'" ry="'+f(R*0.86)+'" fill="#18202f"/>';
    s += B6.fanFace(cx + R*k*0.26, cy + R*0.02, R*k*0.68, R*0.8, o.blades || 18, {});
    if (o.cone) s += swirlCone(cx + R*k*0.26, cy, R);
    s += '<path d="M'+f(cx - R*k*0.5)+','+f(cy - R*0.72)+'A'+f(R*k)+','+f(R)+' 0 0 1 '+f(cx + R*k*0.1)+','+f(cy - R*0.99)+'" '+fine(R*0.08, '#ffffff')+'/>';
    return s;
  }
  // a red gun barrel on a yellow stand, its pivot at (x, y), aimed up by angle degrees, firing hailstones
  function hailGun(x, y, angle, shots){
    let s = at(x, y, 58, 77, '<path d="M40,100 L55,77 L61,77 L76,100 L70,100 L58,83 L46,100 Z" fill="url(#b6yelBody)" '+ink(0.9)+'/>');
    s += '<g transform="translate('+f(x)+','+f(y)+') rotate('+f(-angle)+')"><path d="M-18,-6 L44,-4.8 L44,4.8 L-18,6 Z" fill="url(#b6redBody)" '+ink(0.9)+'/>'
      + '<rect x="-22" y="-7.8" width="7.6" height="15.6" rx="3" fill="url(#b6redBody)" '+ink(0.9)+'/><rect x="38.4" y="-6.2" width="5.6" height="12.4" rx="2" fill="url(#b6redBody)" '+ink(0.9)+'/>'
      + '<ellipse cx="44" cy="0" rx="2" ry="4.3" fill="#2a1d22" '+ink(0.8)+'/><path d="M-14,-3.6 L37,-3" '+fine(1.2, '#ffffff')+' opacity="0.7"/></g>';
    const mx = x + 44*Math.cos(angle*D2R), my = y - 44*Math.sin(angle*D2R), dx = Math.cos(angle*D2R), dy = -Math.sin(angle*D2R);
    (shots || []).forEach((t, i) => { const px = mx + dx*t, py = my + dy*t + i*0.4;
      s += '<path d="M'+f(px - 14)+','+f(py + 1.8)+'L'+f(px - 3)+','+f(py)+'" '+fine(2.2, '#a8d8f6')+' opacity="0.75"/><circle cx="'+f(px)+'" cy="'+f(py)+'" r="3.4" fill="url(#b6hail)" '+ink(0.6, '#2d5f8c')+'/>'; });
    return s;
  }
  function rain(x, y, n, dx, len){ let s = ''; for (let i=0;i<n;i++){ const px = x + i*dx; s += '<path d="M'+f(px)+','+f(y)+' l-4,'+f(len + (i%3)*5)+'" '+fine(0.8, '#7fa6c8')+' opacity="0.7"/>'; } return s; }
  const hail = (x, y, r) => '<circle cx="'+f(x)+'" cy="'+f(y)+'" r="'+f(r)+'" fill="url(#b6hail)" '+ink(0.6, '#2d5f8c')+'/>';
  // hot gas streaming past from the left, glowing at its heart
  function hotGas(w, h){
    let s = '<rect x="0" y="0" width="216" height="112" fill="#ff9b3d" opacity="0.18"/><rect x="0" y="0" width="216" height="112" fill="url(#b6glowR)"/>';
    s += '<g filter="url(#b6blur3)" opacity="0.75">';
    for (let i=0;i<10;i++){ const y = 6 + i*10.4, c = ['#ffb347','#ff7f32','#ffd36b','#ff9a3a'][i%4];
      s += '<path d="M-12,'+f(y)+' C50,'+f(y - 4)+' 120,'+f(y + 4)+' 228,'+f(y - 1)+'" fill="none" stroke="'+c+'" stroke-width="'+f(4 + (i%3)*2.4)+'" stroke-linecap="round"/>'; }
    s += '</g>';
    for (let i=0;i<7;i++){ const y = 12 + i*14, x = 8 + (i*37)%150;
      s += '<path d="M'+f(x)+','+f(y)+' l26,-1.2" fill="none" stroke="#fff6d0" stroke-width="1.3" stroke-linecap="round" opacity="0.85"/>'; }
    return (w === 216 && h === 112) ? s : '<g transform="scale('+f(w/216)+','+f(h/112)+')">'+s+'</g>';
  }
  // a strip of a turbine disc with the slot a blade root sits in
  const discSlot = (y, w, bottom, sx, sw) => '<path d="M0,'+f(y)+' L'+f(w)+','+f(y)+' L'+f(w)+','+f(bottom)+' L0,'+f(bottom)+' Z" fill="url(#b6steel)" '+ink(0.8)+'/><path d="M0,'+f(y + 1.6)+' L'+f(w)+','+f(y + 1.6)+'" '+fine(1, '#ffffff')+' opacity="0.8"/>'
    + '<path d="M'+f(sx)+','+f(y)+' L'+f(sx + sw)+','+f(y)+' L'+f(sx + sw)+','+f(bottom)+' L'+f(sx)+','+f(bottom)+' Z" fill="#3a3f4c"/>';
  // a turbine blade; film: a thin film of cooler air wrapping it; cooling: small arrows out of its holes
  function blade(x, y, h, o){
    o = o || {}; const b = B6.turbineBlade(x, y, h), q = h/94, X = d => f(x + d*q), Y = v => f(y + (v - 112)*q);
    let s = '';
    if (o.film) s += '<g filter="url(#b6blur1)" opacity="0.8"><path d="M'+X(-19)+','+Y(90)+' C'+X(-26)+','+Y(62)+' '+X(-24)+','+Y(36)+' '+X(-13)+','+Y(12)+' C'+X(-2)+','+Y(9)+' '+X(9)+','+Y(10)+' '+X(15)+','+Y(13)+' C'+X(21)+','+Y(38)+' '+X(23)+','+Y(64)+' '+X(19)+','+Y(90)+'" fill="none" stroke="#bfe6ff" stroke-width="5"/></g>';
    s += b.svg;
    if (o.cooling) b.holes.forEach((p, i) => { s += i < 5 ? B4.arrow([[p[0] - 1, p[1]], [p[0] - 8, p[1] - 3], [p[0] - 15, p[1] - 5]], 2.6, 3.4, 4.4, 6.6, 'sky', {w:0.7, th:0.8})
      : B4.arrow([[p[0] + 1, p[1]], [p[0] + 8, p[1] - 3.5], [p[0] + 15, p[1] - 6]], 2.6, 3.4, 4.4, 6.6, 'sky', {w:0.7, th:0.8}); });
    return s;
  }
  const sightLine = p => '<path d="M'+f(p[0][0])+','+f(p[0][1])+' C'+f(p[1][0])+','+f(p[1][1])+' '+f(p[2][0])+','+f(p[2][1])+' '+f(p[3][0])+','+f(p[3][1])+'" '+fine(0.6, '#6d6880')+' stroke-dasharray="2 2.4"/>';
  // the hot core of a flame seen from the side, pointing right (as in a combustion chamber)
  function flameSide(x, cy, len, ht){
    const T_ = pts => pts.map(p => [x + (p[0] - 26)*len/34, cy + (p[1] - 28)*ht/25]);
    const c = (a) => f(a[0])+','+f(a[1]);
    const o = T_([[26,28],[29,18],[41,15.5],[60,20],[52,24],[52,32],[60,36],[41,40.5],[29,38]]);
    const i = T_([[31,28],[34,23],[41,21.6],[50,23.6],[46.6,26],[46.6,30],[50,32.4],[41,34.4],[34,33]]);
    const d = q => 'M'+c(q[0])+' C'+c(q[1])+' '+c(q[2])+' '+c(q[3])+' C'+c(q[4])+' '+c(q[5])+' '+c(q[6])+' C'+c(q[7])+' '+c(q[8])+' '+c(q[0])+' Z';
    return '<path d="'+d(o)+'" fill="url(#b4hot)" '+B4.ink(1.2, '#b3361a')+'/><path d="'+d(i)+'" fill="#fff4b8"/>';
  }
  return {runway, ground, wingMount, turbopropBody, turbojet, swirlCone, testEngine, hailGun, rain, hail, hotGas, discSlot, blade, sightLine, flameSide};
})();

const PIC = (function(){
  const PAINT = {yellow:'url(#b4yel)', yellowH:'url(#b4yelH)', green:'url(#b4grn)', greenH:'url(#b4grnH)', steel:'url(#b4steel)', sky:'url(#b4sky)',
    hot:'url(#b4hot)', red:'url(#b4red)', ring:'url(#b4ring)', navy:'url(#b4navyL)', paint:'url(#b6paint)', redBody:'url(#b6redBody)', yellowBody:'url(#b6yelBody)'};
  const paint = v => v === undefined ? undefined : v === false ? false : (typeof v === 'string' && v[0] === '#') ? v : PAINT[v];
  const pieces = {
    arrow: p => B4.arrow(p.points, p.w0, p.w1, p.head[0], p.head[1], p.kind || 'sky', {w:p.line, op:p.op, shine:p.shine, th:p.thick}),
    turn: p => B4.turn(p.cx, p.cy, p.rx, p.ry, p.from, p.to, p.w, p.kind || 'red', p.line !== undefined ? {w:p.line} : undefined),
    shell: p => { const S = B4.shell(p.x0, p.x1, p.cy, p.r, p.k ?? 0.34, {taper:p.taper, contours:p.contours, lip:p.lip});
      return p.layer === 'front' ? S.lip : p.layer === 'back' ? S.body + S.lines : S.body + S.lines + S.lip; },
    tube: p => B4.tube(p.x0, p.x1, p.cy, p.r, p.k ?? 0.34, paint(p.fill || 'steel'), {face:paint(p.face), w:p.line}),
    disc: p => B4.disc(p.cx, p.cy, p.r, p.k ?? 0.34, paint(p.fill || 'steel'), p.line),
    fanFront: p => B4.fanFace(p.cx, p.cy, p.r, p.k ?? 0.34, p.n, {noseLen:p.noseLen, nose:paint(p.nose), blade:p.blade, bladeSh:p.bladeShade}),
    glow: p => '<ellipse cx="'+B6.f(p.cx)+'" cy="'+B6.f(p.cy)+'" rx="'+B6.f(p.rx)+'" ry="'+B6.f(p.ry)+'" fill="url(#b4glow)"/>',
    flameSide: p => SCENE.flameSide(p.x, p.cy, p.length, p.height),
    shadow: p => B6.shadow(p.cx, p.cy, p.rx, p.ry, p.op),
    airliner: p => B6.airliner(p.x, p.y, p.scale ?? 1, {reverse:!!p.reverse}),
    nacelle: p => B6.nacelle(p.x, p.y, p.length, p.radius, {reverse:!!p.reverse, blades:p.blades}),
    propeller: p => B6.propeller(p.cx, p.cy, p.r, p.n, {k:p.k, phase:p.phase}),
    jet: p => B6.jet(p.x, p.y, p.length, p.h),
    cloud: p => B6.cloud(p.cx, p.cy, p.w, {dark:!!p.dark}),
    flame: p => B6.flame(p.x, p.y, p.w, p.h, p.lean),
    worker: p => B6.worker(p.x, p.y, p.h, {point:!!p.point}),
    turbineBlade: p => SCENE.blade(p.x, p.y, p.h, {film:!!p.film, cooling:!!p.cooling}),
    gust: p => B6.gust(p.points, p.r0, p.r1, p.op),
    wheel: p => B6.wheel(p.cx, p.cy, p.r),
    fanFace: p => B6.fanFace(p.cx, p.cy, p.rx, p.ry, p.n, {}),
    runway: p => SCENE.runway(p.y, p.width, p.bottom),
    ground: p => SCENE.ground(p.y, p.width, p.bottom),
    wingMount: p => SCENE.wingMount(p.x, p.y, p.kind),
    turbopropBody: p => SCENE.turbopropBody(p.x, p.y),
    turbojet: p => SCENE.turbojet(p.x, p.y),
    testEngine: p => SCENE.testEngine(p.cx, p.cy, p.r, p.depth, {blades:p.blades, cone:!!p.cone, ground:p.ground}),
    hailGun: p => SCENE.hailGun(p.x, p.y, p.angle, p.shots),
    rain: p => SCENE.rain(p.x, p.y, p.n, p.spacing, p.length),
    hail: p => SCENE.hail(p.x, p.y, p.r),
    hotGas: p => SCENE.hotGas(p.width, p.height),
    discSlot: p => SCENE.discSlot(p.y, p.width, p.bottom, p.slotX, p.slotWidth),
    sightLine: p => SCENE.sightLine(p.points),
    person: p => LIB.g(p.x, p.y, (p.h || 100)/100, LIB.person(p), p.flip),
    hand: p => LIB.g(p.x, p.y, (p.size || 30)/30, LIB.hand(p), p.flip),
    plugSocket: p => LIB.g(p.x, p.y, (p.size || 28)/28, LIB.plugSocket(p), p.flip),
    switch: p => LIB.g(p.x, p.y, (p.size || 32)/32, LIB.switchPiece(p)),
    bulb: p => LIB.g(p.x, p.y, (p.size || 46)/46, LIB.bulb(p)),
    battery: p => LIB.g(p.x, p.y, (p.size || 40)/40, LIB.battery(p), p.flip),
    tap: p => LIB.g(p.x, p.y, (p.size || 44)/44, LIB.tap(p), p.flip),
    kettle: p => LIB.g(p.x, p.y, (p.size || 56)/56, LIB.kettle(p), p.flip),
    thermometer: p => LIB.g(p.x, p.y, (p.size || 60)/60, LIB.thermometer(p)),
    clock: p => LIB.g(p.x, p.y, (p.size || 48)/48, LIB.clock(p)),
    deskFan: p => LIB.g(p.x, p.y, (p.size || 70)/70, LIB.deskFan(p), p.flip),
    hairDryer: p => LIB.g(p.x, p.y, (p.size || 64)/64, LIB.hairDryer(p), p.flip),
    handDryer: p => LIB.g(p.x, p.y, (p.size || 52)/52, LIB.handDryer(p)),
    car: p => LIB.g(p.x, p.y, (p.size || 100)/100, LIB.car(p), p.flip),
    bicycle: p => LIB.g(p.x, p.y, (p.size || 90)/90, LIB.bicycle(p), p.flip),
    sun: p => LIB.g(p.x, p.y, (p.size || 36)/36, LIB.sun(p)),
    snowflake: p => LIB.g(p.x, p.y, (p.size || 32)/32, LIB.snowflake(p)),
    drop: p => LIB.g(p.x, p.y, (p.size || 20)/20, LIB.drop(p)),
    tree: p => LIB.g(p.x, p.y, (p.size || 70)/70, LIB.tree(p), p.flip),
    house: p => LIB.g(p.x, p.y, (p.size || 80)/80, LIB.house(p), p.flip),
    factory: p => LIB.g(p.x, p.y, (p.size || 100)/100, LIB.factory(p), p.flip),
    tank: p => LIB.g(p.x, p.y, 1, LIB.tank(p)),
    bottle: p => LIB.g(p.x, p.y, (p.size || 44)/44, LIB.bottle(p)),
    bucket: p => LIB.g(p.x, p.y, (p.size || 30)/30, LIB.bucket(p)),
    machineOutline: p => LIB.g(p.x, p.y, 1, LIB.machineOutline(p)),
    labBench: p => LIB.g(p.x, p.y, 1, LIB.labBench(p)),
    stage: p => LIB.g(p.x, p.y, 1, LIB.stage(p)),
    shopCounter: p => LIB.g(p.x, p.y, 1, LIB.shopCounter(p)),
    oldTV: p => LIB.g(p.x, p.y, (p.size || 60)/60, LIB.oldTV(p)),
    workbench: p => LIB.g(p.x, p.y, 1, LIB.workbench(p)),
    classroomBoard: p => LIB.g(p.x, p.y, 1, LIB.classroomBoard(p)),
    blender: p => LIB.g(p.x, p.y, (p.size || 70)/70, LIB.blenderPiece(p), p.flip),
    mixer: p => LIB.g(p.x, p.y, (p.size || 64)/64, LIB.mixer(p), p.flip),
    toaster: p => LIB.g(p.x, p.y, (p.size || 44)/44, LIB.toaster(p), p.flip),
    cup: p => LIB.g(p.x, p.y, (p.size || 22)/22, LIB.cup(p), p.flip),
    drinkGlass: p => LIB.g(p.x, p.y, (p.size || 36)/36, LIB.drinkGlass(p), p.flip),
    bowl: p => LIB.g(p.x, p.y, (p.size || 40)/40, LIB.bowl(p)),
    fruit: p => LIB.g(p.x, p.y, (p.size || 16)/16, LIB.fruit(p), p.flip),
    iceCubes: p => LIB.g(p.x, p.y, (p.size || 9)/9, LIB.iceCubes(p)),
    barCounter: p => LIB.g(p.x, p.y, 1, LIB.barCounter(p)),
    cook: p => LIB.g(p.x, p.y, (p.h || 100)/100, LIB.cook(p), p.flip),
    handBlender: p => LIB.g(p.x, p.y, (p.size || 60)/60, LIB.handBlender(p), p.flip),
    vacuumCleaner: p => LIB.g(p.x, p.y, (p.size || 70)/70, LIB.vacuumCleaner(p), p.flip),
    poster: p => LIB.g(p.x, p.y, 1, LIB.poster(p)),
    hills: p => LIB.hills(p),
    train: p => LIB.g(p.x, p.y, (p.size || 120)/120, LIB.train(p), p.flip),
    ship: p => LIB.g(p.x, p.y, (p.size || 130)/130, LIB.ship(p), p.flip),
    pipeRun: p => LIB.pipeRun(p),
    // drawn by the build only (thumbnails from the subject's own outline): a filled path
    path: p => '<path d="'+String(p.d).replace(/[^MLZ0-9 .\-]/g, '')+'" fill="'+(String(p.fill).match(/^(url\(#[a-zA-Z0-9]+\)|#[0-9a-fA-F]{3,6}|none)$/) ? p.fill : 'none')+'" stroke="'+(String(p.line || '#555').match(/^#[0-9a-fA-F]{3,6}$/) ? p.line : '#555')+'" stroke-width="'+(+p.w || 0.6)+'" stroke-linejoin="round"/>',
    group: p => '<g transform="translate('+B6.f(p.x || 0)+','+B6.f(p.y || 0)+') scale('+B6.f(p.scale ?? 1)+')">'+items(p.items || [])+'</g>'
  };
  function items(list){
    return list.map(it => { const fn = pieces[it.piece]; if (!fn){ console.warn('illustrate: unknown piece '+it.piece); return ''; }
      try { return fn(it); } catch (e){ console.warn('illustrate: piece '+it.piece+' failed: '+e.message); return ''; } }).join('');
  }
  return {render:pic => items(pic.items || []), pieces};
})();
