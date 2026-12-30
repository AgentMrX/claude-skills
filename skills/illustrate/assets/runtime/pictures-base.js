/* ================= illustration library =================
   Small painted pictures for the side boxes, the fun-fact card and the step thumbnails, built only from the
   pieces below (see reference/library.md). One light from the upper left, form shading with gradients, crisp
   highlights, contact shadows, a thin dark ink line. Every piece is a function of position and size; PIC.render
   turns a picture written as data ({view, items}) into SVG. */
const B3 = {};
(function(){
  const f = v => (+v).toFixed(2);
  const P = pts => 'M'+pts.map(p => f(p[0])+','+f(p[1])).join('L');

  // the outline of an arrow along a centre line, its width easing from w0 to w1, with a head
  function outline(pts, w0, w1, hl, hw){
    const Q = [pts[0]]; for (let i=1;i<pts.length;i++){ const q = Q[Q.length-1]; if (Math.hypot(pts[i][0]-q[0], pts[i][1]-q[1]) > 0.3) Q.push(pts[i]); }
    let L = 0; const acc = [0]; for (let i=1;i<Q.length;i++){ L += Math.hypot(Q[i][0]-Q[i-1][0], Q[i][1]-Q[i-1][1]); acc.push(L); }
    hl = Math.min(hl, L*0.5); const cut = L - hl, S = [], T = [];
    for (let i=0;i<Q.length;i++){
      if (acc[i] >= cut){ const t = (cut - acc[i-1])/((acc[i] - acc[i-1]) || 1); S.push([Q[i-1][0] + (Q[i][0]-Q[i-1][0])*t, Q[i-1][1] + (Q[i][1]-Q[i-1][1])*t]); T.push(cut/L); break; }
      S.push(Q[i]); T.push(acc[i]/L);
    }
    const left = [], right = [];
    for (let i=0;i<S.length;i++){
      const a = S[Math.max(0, i-1)], b = S[Math.min(S.length-1, i+1)];
      let dx = b[0]-a[0], dy = b[1]-a[1]; const l = Math.hypot(dx, dy) || 1; dx /= l; dy /= l;
      const h = (w0 + (w1 - w0)*T[i])/2;
      left.push([S[i][0] - dy*h, S[i][1] + dx*h]); right.push([S[i][0] + dy*h, S[i][1] - dx*h]);
    }
    const tip = Q[Q.length-1], base = S[S.length-1]; let dx = tip[0]-base[0], dy = tip[1]-base[1]; const l = Math.hypot(dx, dy) || 1; dx /= l; dy /= l;
    const out = left.concat([[base[0] - dy*hw/2, base[1] + dx*hw/2], tip, [base[0] + dy*hw/2, base[1] - dx*hw/2]], right.reverse());
    return {d:P(out)+'Z', spine:S};
  }
  B3.outline = outline;
})();
// shared paint: the metal of the lever knob, the handle of a level (that of the Cutaway slider), a soft blur for shadows
(function(){
  const g = (id, stops, x2, y2) => '<linearGradient id="'+id+'" x1="0" y1="0" x2="'+(x2 ?? 0)+'" y2="'+(y2 ?? 1)+'">'
    + stops.map(s => '<stop offset="'+s[0]+'" stop-color="'+s[1]+'"'+(s[2] !== undefined ? ' stop-opacity="'+s[2]+'"' : '')+'/>').join('') + '</linearGradient>';
  const METAL = [[0,'#6c6786'],[0.12,'#c7c6d6'],[0.27,'#fafafd'],[0.42,'#cfcfdc'],[0.63,'#7e7997'],[0.8,'#3e3852'],[0.92,'#625d7a'],[1,'#332e45']];
  const defs = [g('b3metal', METAL), g('b3metalH', METAL, 1, 0),
    '<radialGradient id="levelKnob" cx="0.38" cy="0.32" r="0.92"><stop offset="0" stop-color="#ffffff"/><stop offset="0.7" stop-color="#d6d6dc"/><stop offset="1" stop-color="#b9b9c2"/></radialGradient>',
    '<filter id="b3blur" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2.2"/></filter>'];
  document.body.insertAdjacentHTML('beforeend', '<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'+defs.join('')+'</defs></svg>');
})();
const B4 = {};
(function(){
  const lg = (id, stops, x2, y2) => '<linearGradient id="'+id+'" x1="0" y1="0" x2="'+(x2 ?? 0)+'" y2="'+(y2 ?? 1)+'">'
    + stops.map(s => '<stop offset="'+s[0]+'" stop-color="'+s[1]+'"'+(s[2] !== undefined ? ' stop-opacity="'+s[2]+'"' : '')+'/>').join('') + '</linearGradient>';
  const rg = (id, stops, cx, cy, r, fx, fy) => '<radialGradient id="'+id+'" cx="'+cx+'" cy="'+cy+'" r="'+r+'"'+(fx !== undefined ? ' fx="'+fx+'" fy="'+fy+'"' : '')+'>'
    + stops.map(s => '<stop offset="'+s[0]+'" stop-color="'+s[1]+'"'+(s[2] !== undefined ? ' stop-opacity="'+s[2]+'"' : '')+'/>').join('') + '</radialGradient>';
  const YEL = [[0,'#fffbd8'],[0.28,'#ffeb6e'],[0.68,'#ffc826'],[1,'#dd9a0b']], GRN = [[0,'#e6fccf'],[0.28,'#a6ec80'],[0.68,'#4fc243'],[1,'#2a8a2c']];
  const defs = [
    lg('b4sky', [[0,'#e6f5ff'],[0.3,'#9dd3fb'],[0.7,'#45a0ec'],[1,'#2a74cc']]),
    lg('b4hot', [[0,'#fff6b8'],[0.3,'#ffd13f'],[0.65,'#ff8f2c'],[1,'#ea5a26']]),
    lg('b4red', [[0,'#ffb6a6'],[0.35,'#ff6450'],[0.75,'#dd2d20'],[1,'#a91a10']]),
    lg('b4yel', YEL), lg('b4yelH', YEL, 1, 0), lg('b4grn', GRN), lg('b4grnH', GRN, 1, 0),
    lg('b4shell', [[0,'#ffffff',0.8],[0.45,'#e4ecf7',0.6],[1,'#b4c5dc',0.8]]),
    lg('b4ring', [[0,'#f4f8fd'],[0.45,'#c9d6e7'],[1,'#8297b5']]),
    lg('b4steel', [[0,'#fbfcfe'],[0.4,'#d6dee9'],[1,'#8c9bb3']]),
    lg('b4redBody', [[0,'#ffa695'],[0.4,'#f2402f'],[1,'#a91b12']]),
    lg('b4yelBody', [[0,'#fff3a0'],[0.45,'#ffd02a'],[1,'#c98a06']]),
    lg('b4orange', [[0,'#ffc27c'],[0.5,'#ff8a24'],[1,'#d25c0c']], 1, 0),
    lg('b4skin', [[0,'#ffdcc2'],[1,'#e09d76']], 1, 0),
    lg('b4bronze', [[0,'#b8691e'],[0.3,'#ffd690'],[0.55,'#f5ac4c'],[1,'#b4641c']], 1, 0),
    lg('b4navyL', [[0,'#5a74a3'],[1,'#1d2b48']]),
    lg('b4ground', [[0,'#eef4e6'],[1,'#d6e4c4']]),
    rg('b4navy', [[0,'#56709f'],[0.7,'#28395e'],[1,'#172339']], 0.45, 0.5, 0.6),
    rg('b4flame', [[0,'#fffde8'],[0.3,'#ffe45c'],[0.62,'#ff9b2b'],[0.88,'#f2562b',0.95],[1,'#e23c22',0]], 0.5, 0.9, 0.9, 0.5, 1),
    rg('b4ice', [[0,'#ffffff'],[0.55,'#d3f0ff'],[1,'#74bff0']], 0.35, 0.3, 0.75),
    rg('b4cloud', [[0,'#ffffff'],[0.6,'#e4ebf6'],[1,'#aebdd4']], 0.4, 0.3, 0.8),
    rg('b4glow', [[0,'#fff3b0',0.95],[0.55,'#ffbe55',0.55],[1,'#ff8a2a',0]], 0.5, 0.55, 0.6)
  ];
  document.body.insertAdjacentHTML('beforeend', '<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'+defs.join('')+'</defs></svg>');
})();
Object.assign(B4, (function(){
  const f = v => (+v).toFixed(2), INK = '#1f1b26';
  const ink = (w, c) => 'stroke="'+(c || INK)+'" stroke-width="'+f(w ?? 1)+'" stroke-linejoin="round" stroke-linecap="round"';
  const P = pts => 'M'+pts.map(p => f(p[0])+','+f(p[1])).join('L');
  const KIND = {sky:['url(#b4sky)','#1f5aa8'], hot:['url(#b4hot)','#c4421a'], red:['url(#b4red)','#8e140c'], yel:['url(#b4yel)','#b07a06'], grn:['url(#b4grn)','#22702a']};
  // a fat arrow with a visible thickness: its darker underside, the shaded body, a confident outline, a highlight
  function arrow(pts, w0, w1, hl, hw, kind, o){
    o = o || {};
    const O = B3.outline(pts, w0, w1, hl, hw), K = KIND[kind] || KIND.sky, th = o.th ?? Math.max(1, (w0 + w1)*0.12), lw = o.w ?? 1.1;
    let s = '<g'+(o.op !== undefined ? ' opacity="'+f(o.op)+'"' : '')+(o.id ? ' id="'+o.id+'"' : '')+'>';
    s += '<path d="'+O.d+'" transform="translate(0,'+f(th)+')" fill="'+K[1]+'" '+ink(lw)+'/>';
    s += '<path d="'+O.d+'" fill="'+(o.fill || K[0])+'" '+ink(lw)+'/>';
    const sp = O.spine;
    if (sp.length > 1 && o.shine !== false){
      const hp = [];
      for (let i=0;i<sp.length;i++){
        const a = sp[Math.max(0, i-1)], b = sp[Math.min(sp.length-1, i+1)]; let dx = b[0]-a[0], dy = b[1]-a[1]; const l = Math.hypot(dx, dy) || 1; dx /= l; dy /= l;
        let nx = dy, ny = -dx; if (ny > 0){ nx = -nx; ny = -ny; }
        const w = (w0 + (w1 - w0)*i/(sp.length-1))*0.24; hp.push([sp[i][0] + nx*w, sp[i][1] + ny*w]);
      }
      s += '<path d="'+P(hp.slice(1, Math.max(2, hp.length - 1)))+'" fill="none" stroke="#ffffff" stroke-opacity="0.75" stroke-width="'+f((w0 + w1)*0.11)+'" stroke-linecap="round"/>';
    }
    return s + '</g>';
  }
  // a turning arrow round an ellipse (angles in degrees, 0 = right, 90 = down)
  function turn(cx, cy, rx, ry, a0, a1, w, kind, o){
    const pts = []; for (let i=0;i<=24;i++){ const a = (a0 + (a1 - a0)*i/24)*D2R; pts.push([cx + rx*Math.cos(a), cy + ry*Math.sin(a)]); }
    return arrow(pts, w*0.85, w, w*1.5, w*2.3, kind || 'red', o);
  }
  // a see-through casing seen from the front left: a pale body, contour rings, and its front lip (drawn last)
  function shell(x0, x1, cy, r, k, o){
    o = o || {}; const t = o.taper || 1, rx = r*k, r1 = r*t;
    const body = '<path d="M'+f(x0)+','+f(cy-r)+'L'+f(x1)+','+f(cy-r1)+'A'+f(r1*k)+','+f(r1)+' 0 0 1 '+f(x1)+','+f(cy+r1)+'L'+f(x0)+','+f(cy+r)+'Z" fill="url(#b4shell)" '+ink(1, '#5d7499')+'/>';
    let lines = '';
    (o.contours || [0.5]).forEach(c => { const x = x0 + (x1 - x0)*c, rr = r + (r1 - r)*c;
      lines += '<path d="M'+f(x)+','+f(cy-rr)+'A'+f(rr*k)+','+f(rr)+' 0 0 1 '+f(x)+','+f(cy+rr)+'" fill="none" '+ink(0.9, '#7d92b4')+' opacity="0.85"/>'; });
    const lw = o.lip || r*0.15, ri = r - lw, xi = x0 + lw*0.35;
    const lip = '<path d="M'+f(x0)+','+f(cy-r)+'A'+f(rx)+','+f(r)+' 0 1 0 '+f(x0)+','+f(cy+r)+'A'+f(rx)+','+f(r)+' 0 1 0 '+f(x0)+','+f(cy-r)+'Z'
      + 'M'+f(xi)+','+f(cy-ri)+'A'+f(ri*k)+','+f(ri)+' 0 1 1 '+f(xi)+','+f(cy+ri)+'A'+f(ri*k)+','+f(ri)+' 0 1 1 '+f(xi)+','+f(cy-ri)+'Z" fill-rule="evenodd" fill="url(#b4ring)" '+ink(1.1)+'/>';
    return {body, lines, lip};
  }
  // a cylinder seen from the front left: the body, a light streak, its round front face
  function tube(x0, x1, cy, r, k, fill, o){
    o = o || {}; const rx = r*k;
    let s = '<path d="M'+f(x0)+','+f(cy-r)+'L'+f(x1)+','+f(cy-r)+'A'+f(rx)+','+f(r)+' 0 0 1 '+f(x1)+','+f(cy+r)+'L'+f(x0)+','+f(cy+r)+'Z" fill="'+fill+'" '+ink(o.w ?? 1)+'/>';
    if (r > 2.5) s += '<path d="M'+f(x0 + rx + 1)+','+f(cy - r*0.52)+'L'+f(x1 - 1)+','+f(cy - r*0.52)+'" stroke="#ffffff" stroke-opacity="0.7" stroke-width="'+f(Math.max(0.8, r*0.17))+'" stroke-linecap="round"/>';
    if (o.face !== false) s += '<ellipse cx="'+f(x0)+'" cy="'+f(cy)+'" rx="'+f(rx)+'" ry="'+f(r)+'" fill="'+(o.face || fill)+'" '+ink(o.w ?? 1)+'/>';
    return s;
  }
  // a rotor disc or blade row seen nearly edge on
  const disc = (cx, cy, r, k, fill, w) => '<ellipse cx="'+f(cx)+'" cy="'+f(cy)+'" rx="'+f(Math.max(1.6, r*k*0.36))+'" ry="'+f(r)+'" fill="'+fill+'" '+ink(w ?? 0.9)+'/>';
  // a fan seen from the front left: a dark disc, broad light blades, a nose cone
  function fanFace(cx, cy, r, k, n, o){
    o = o || {}; const rx = r*k, p = (a, rr) => [cx + rx*rr*Math.cos(a), cy + r*rr*Math.sin(a)];
    let s = '<ellipse cx="'+f(cx)+'" cy="'+f(cy)+'" rx="'+f(rx)+'" ry="'+f(r)+'" fill="url(#b4navy)" '+ink(1)+'/>';
    for (let i=0;i<n;i++){
      const a = (o.phase || 0.3) + i*TAU/n, w = TAU/n*0.5, lit = 0.5 + 0.5*Math.cos(a + 2.0);
      s += '<path d="'+P([p(a, 0.3), p(a + 0.1, 0.94), p(a + w + 0.2, 0.94), p(a + w*0.6, 0.3)])+'Z" fill="'+mixHex(o.bladeSh || '#8fa4c6', o.blade || '#eef4fc', lit)+'" '+ink(0.6, '#1a2238')+'/>';
    }
    const nl = o.noseLen ?? r*0.5, nr = r*0.3;
    s += '<path d="M'+f(cx - nl)+','+f(cy)+'C'+f(cx - nl*0.5)+','+f(cy - nr*0.8)+' '+f(cx - nl*0.12)+','+f(cy - nr)+' '+f(cx)+','+f(cy - nr)+'A'+f(nr*k)+','+f(nr)+' 0 0 1 '+f(cx)+','+f(cy + nr)
      + 'C'+f(cx - nl*0.12)+','+f(cy + nr)+' '+f(cx - nl*0.5)+','+f(cy + nr*0.8)+' '+f(cx - nl)+','+f(cy)+'Z" fill="'+(o.nose || 'url(#b4steel)')+'" '+ink(0.9)+'/>';
    return s;
  }
  const shadow = (cx, cy, rx, ry, op) => '<ellipse cx="'+f(cx)+'" cy="'+f(cy)+'" rx="'+f(rx)+'" ry="'+f(ry)+'" fill="#24304a" opacity="'+f(op ?? 0.14)+'" filter="url(#b3blur)"/>';
  return {f, ink, P, INK, arrow, turn, shell, tube, disc, fanFace, shadow};
})());
const B6 = {};
(function(){
  const lg = (id, stops, x2, y2) => '<linearGradient id="'+id+'" x1="0" y1="0" x2="'+(x2 ?? 0)+'" y2="'+(y2 ?? 1)+'">'
    + stops.map(s => '<stop offset="'+s[0]+'" stop-color="'+s[1]+'"'+(s[2] !== undefined ? ' stop-opacity="'+s[2]+'"' : '')+'/>').join('') + '</linearGradient>';
  const rg = (id, stops, cx, cy, r, fx, fy) => '<radialGradient id="'+id+'" cx="'+cx+'" cy="'+cy+'" r="'+r+'"'+(fx !== undefined ? ' fx="'+fx+'" fy="'+fy+'"' : '')+'>'
    + stops.map(s => '<stop offset="'+s[0]+'" stop-color="'+s[1]+'"'+(s[2] !== undefined ? ' stop-opacity="'+s[2]+'"' : '')+'/>').join('') + '</radialGradient>';
  const PAINT = [[0,'#ffffff'],[0.3,'#f7f9fc'],[0.58,'#dfe4ec'],[0.8,'#b3bccb'],[0.92,'#9ea8b9'],[1,'#c3cad6']];
  const defs = [
    lg('b6paint', PAINT), lg('b6paintH', PAINT, 1, 0),
    lg('b6red', [[0,'#ff9a8a'],[0.25,'#f0483a'],[0.7,'#c0281e'],[0.9,'#9c1d16'],[1,'#c43a2e']]),
    lg('b6redH', [[0,'#ff8676'],[0.4,'#e8392c'],[1,'#a51e16']], 1, 0.3),
    lg('b6steel', [[0,'#f1f4f8'],[0.22,'#cdd4de'],[0.5,'#98a2b3'],[0.72,'#68728a'],[0.88,'#59627a'],[1,'#8e98ab']]),
    lg('b6heat', [[0,'#8f9ab0',0],[0.55,'#7d7ea6',0.35],[0.8,'#9c79a8',0.5],[1,'#c99657',0.65]], 1, 0),
    lg('b6tyre', [[0,'#565964'],[0.35,'#2c2e35'],[1,'#17181c']]),
    lg('b6glass', [[0,'#b7e0fb'],[0.45,'#4f7fb4'],[1,'#1d2f50']]),
    lg('b6tarmac', [[0,'#a2a7b0'],[0.2,'#8c929c'],[1,'#666c77']]),
    lg('b6grass', [[0,'#cfe9a6'],[1,'#94c66a']]),
    lg('b6ground', [[0,'#eef3e4'],[1,'#d5e2c2']]),
    lg('b6blade', [[0,'#22252c'],[0.4,'#555b69'],[0.55,'#6f7685'],[1,'#1e2026']], 1, 0),
    lg('b6bronze', [[0,'#7c3f0e'],[0.22,'#d88f3c'],[0.42,'#ffe4ad'],[0.58,'#f2b35e'],[0.85,'#b8681e'],[1,'#8a4812']], 1, 0),
    lg('b6bronzeV', [[0,'#ffe0a4'],[0.5,'#e09a46'],[1,'#94511a']]),
    lg('b6hivis', [[0,'#f6ff8c'],[0.5,'#d9ec2a'],[1,'#98a812']], 1, 0),
    lg('b6navy', [[0,'#56688c'],[0.5,'#2c3956'],[1,'#151c2e']], 1, 0),
    lg('b6skin', [[0,'#ffd9bc'],[1,'#d99a72']], 1, 0),
    lg('b6jet', [[0,'#ffffff'],[0.18,'#fff6c8'],[0.45,'#ffc24a'],[0.75,'#ff7a2a',0.85],[1,'#ef4a26',0]], 1, 0),
    lg('b6redBody', [[0,'#ffa695'],[0.35,'#f2402f'],[0.8,'#a91b12'],[1,'#c43a2e']]),
    lg('b6yelBody', [[0,'#fff3a0'],[0.4,'#ffd02a'],[0.85,'#c98a06'],[1,'#e0a516']]),
    rg('b6fan', [[0,'#6a7fa8'],[0.55,'#2f3d5e'],[1,'#121a2c']], 0.42, 0.45, 0.62),
    rg('b6hub', [[0,'#e8ecf2'],[0.6,'#a2abb9'],[1,'#5d6576']], 0.38, 0.35, 0.7),
    rg('b6spin', [[0,'#ffb3a8'],[0.45,'#e8392c'],[1,'#8f150e']], 0.35, 0.3, 0.75),
    rg('b6cloud', [[0,'#ffffff'],[0.55,'#eef2f8'],[0.85,'#bfcadb'],[1,'#9fadc4']], 0.4, 0.3, 0.75),
    rg('b6cloudD', [[0,'#d3dbe7'],[0.55,'#98a5bb'],[1,'#68758d']], 0.45, 0.3, 0.8),
    rg('b6hail', [[0,'#ffffff'],[0.55,'#e3f4ff'],[1,'#7fbfeb']], 0.35, 0.3, 0.75),
    rg('b6gust', [[0,'#ffffff',0.95],[0.45,'#dff1ff',0.75],[1,'#b5dcfa',0]], 0.5, 0.5, 0.5),
    rg('b6glowR', [[0,'#fff0b0',0.9],[0.5,'#ffb04a',0.45],[1,'#ff7a2a',0]], 0.5, 0.5, 0.5),
    rg('b6shadow', [[0,'#1c2233',0.42],[1,'#1c2233',0]], 0.5, 0.5, 0.5),
    '<filter id="b6blur1" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="1.1"/></filter>',
    '<filter id="b6blur3" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="2.6"/></filter>'
  ];
  document.body.insertAdjacentHTML('beforeend', '<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'+defs.join('')+'</defs></svg>');
})();
Object.assign(B6, (function(){
  const f = v => (+v).toFixed(2), INK = '#1e1b25', INK2 = '#4c5164';
  const ink = (w, c) => 'stroke="'+(c || INK)+'" stroke-width="'+f(w ?? 0.9)+'" stroke-linejoin="round" stroke-linecap="round"';
  const fine = (w, c) => 'fill="none" stroke="'+(c || INK2)+'" stroke-width="'+f(w ?? 0.5)+'" stroke-linecap="round"';
  const P = pts => 'M'+pts.map(p => f(p[0])+','+f(p[1])).join('L');
  const g = (x, y, k, s) => '<g transform="translate('+f(x)+','+f(y)+')'+(k !== 1 ? ' scale('+f(k)+')' : '')+'">'+s+'</g>';
  const shadow = (cx, cy, rx, ry, op) => '<ellipse cx="'+f(cx)+'" cy="'+f(cy)+'" rx="'+f(rx)+'" ry="'+f(ry)+'" fill="url(#b6shadow)"'+(op ? ' opacity="'+f(op)+'"' : '')+'/>';
  // a tyre and wheel seen side on
  const wheel = (cx, cy, r, far) => '<circle cx="'+f(cx)+'" cy="'+f(cy)+'" r="'+f(r)+'" fill="url(#b6tyre)" '+ink(0.7)+(far ? ' opacity="0.85"' : '')+'/>'
    + '<circle cx="'+f(cx)+'" cy="'+f(cy)+'" r="'+f(r*0.5)+'" fill="url(#b6hub)" '+ink(0.4)+'/>'
    + '<path d="M'+f(cx - r*0.62)+','+f(cy - r*0.55)+'A'+f(r*0.86)+','+f(r*0.86)+' 0 0 1 '+f(cx + r*0.1)+','+f(cy - r*0.86)+'" '+fine(r*0.16, '#8a8e9a')+'/>';
  // a fan seen in an intake: dark disc, broad twisted blades catching light, a spinner
  function fanFace(cx, cy, rx, ry, n, o){
    o = o || {};
    let s = '<ellipse cx="'+f(cx)+'" cy="'+f(cy)+'" rx="'+f(rx)+'" ry="'+f(ry)+'" fill="url(#b6fan)"/>';
    const p = (t, rr) => [cx + rx*rr*Math.cos(t), cy + ry*rr*Math.sin(t)];
    for (let i=0;i<n;i++){
      const a = (o.phase || 0.2) + i*TAU/n, w = TAU/n*0.62, lit = 0.5 + 0.5*Math.cos(a + 2.3);
      s += '<path d="'+P([p(a, 0.3), p(a + 0.1, 0.96), p(a + w + 0.18, 0.96), p(a + w*0.55, 0.3)])+'Z" fill="'+mixHex('#3e4d6e', '#dfe7f3', lit*0.9)+'" stroke="#141a2a" stroke-width="0.35"/>';
    }
    const sr = ry*0.26, sx = sr*rx/ry*1.4;
    s += '<ellipse cx="'+f(cx + rx*0.05)+'" cy="'+f(cy)+'" rx="'+f(sx)+'" ry="'+f(sr)+'" fill="url(#b6hub)" '+ink(0.5)+'/>';
    s += '<path d="M'+f(cx - sx*0.3)+','+f(cy - sr*0.5)+'C'+f(cx)+','+f(cy - sr*0.2)+' '+f(cx + sx*0.3)+','+f(cy + sr*0.1)+' '+f(cx + sx*0.45)+','+f(cy + sr*0.6)+'" '+fine(Math.max(0.4, sr*0.12), '#ffffff')+'/>';
    return s;
  }
  // an airliner's engine nacelle seen from the front left, intake to the left: length L, radius R.
  // o.reverse opens the reverser: the sleeve slides back and shows the cascade of turning vanes
  function nacelle(x, y, L, R, o){
    o = o || {}; const k = 0.4, rx = R*k, open = o.reverse ? L*0.17 : 0;
    const xs = x + L*0.6, xe = x + L + open, Rr = R*0.88, rc = R*0.48;
    let s = '';
    // the core cowl, nozzle and plug behind the fan cowl
    s += '<path d="M'+f(xe - 3)+','+f(y - rc)+'L'+f(xe + L*0.2)+','+f(y - rc*0.82)+'A'+f(rc*0.82*k)+','+f(rc*0.82)+' 0 0 1 '+f(xe + L*0.2)+','+f(y + rc*0.82)+'L'+f(xe - 3)+','+f(y + rc)+'Z" fill="url(#b6steel)" '+ink(0.8)+'/>';
    s += '<path d="M'+f(xe + L*0.2)+','+f(y - rc*0.55)+'C'+f(xe + L*0.27)+','+f(y - rc*0.5)+' '+f(xe + L*0.34)+','+f(y - rc*0.15)+' '+f(xe + L*0.37)+','+f(y)+'C'+f(xe + L*0.34)+','+f(y + rc*0.15)+' '+f(xe + L*0.27)+','+f(y + rc*0.5)+' '+f(xe + L*0.2)+','+f(y + rc*0.55)+'Z" fill="url(#b6steel)" '+ink(0.7)+'/>';
    s += '<path d="M'+f(xe + L*0.02)+','+f(y - rc*0.9)+'L'+f(xe + L*0.18)+','+f(y - rc*0.8)+'" '+fine(rc*0.25, '#3c3f4a')+' opacity="0.5"/>';
    if (o.reverse){
      s += '<rect x="'+f(xs)+'" y="'+f(y - R*0.97)+'" width="'+f(open)+'" height="'+f(R*1.94)+'" fill="#2b2f3a" '+ink(0.7)+'/>';
      for (let i=1;i<9;i++){ const yy = y - R*0.97 + R*1.94*i/9; s += '<path d="M'+f(xs + 0.8)+','+f(yy + 1.2)+'L'+f(xs + open - 0.8)+','+f(yy - 1.2)+'" '+fine(0.8, '#a9b3c6')+'/>'; }
    }
    const body = (x0, x1, r0, r1) => '<path d="M'+f(x0)+','+f(y - r0)+'L'+f(x1)+','+f(y - r1)+'A'+f(r1*k)+','+f(r1)+' 0 0 1 '+f(x1)+','+f(y + r1)+'L'+f(x0)+','+f(y + r0)+'Z" fill="url(#b6paint)" '+ink(0.9)+'/>';
    s += body(xs + open, xe, R*0.99, Rr) + body(x, xs, R, R*0.99);
    s += '<path d="M'+f(xs + open + 1)+','+f(y - R*0.55)+'L'+f(xe - 2)+','+f(y - Rr*0.55)+'" '+fine(R*0.14, '#ffffff')+' opacity="0.85"/>';
    s += '<path d="M'+f(x + rx + 2)+','+f(y - R*0.52)+'L'+f(xs - 1)+','+f(y - R*0.52)+'" '+fine(R*0.16, '#ffffff')+' opacity="0.9"/>';
    s += '<path d="M'+f(x + L*0.32)+','+f(y - R)+'A'+f(R*k)+','+f(R)+' 0 0 1 '+f(x + L*0.32)+','+f(y + R)+'" '+fine(0.5)+'/>';
    s += '<path d="M'+f(x + L*0.12)+','+f(y + R*0.82)+'L'+f(xs - 2)+','+f(y + R*0.82)+'" '+fine(0.45)+'/>';
    s += '<ellipse cx="'+f(x)+'" cy="'+f(y)+'" rx="'+f(rx)+'" ry="'+f(R)+'" fill="url(#b6paintH)" '+ink(1)+'/>';
    s += '<ellipse cx="'+f(x + rx*0.18)+'" cy="'+f(y)+'" rx="'+f(rx*0.78)+'" ry="'+f(R*0.86)+'" fill="#1a2234" '+ink(0.5)+'/>';
    s += fanFace(x + rx*0.3, y + R*0.02, rx*0.66, R*0.78, o.blades || 16, {});
    s += '<path d="M'+f(x - rx*0.45)+','+f(y - R*0.75)+'A'+f(rx)+','+f(R)+' 0 0 1 '+f(x + rx*0.15)+','+f(y - R*0.99)+'" '+fine(R*0.1, '#ffffff')+'/>';
    return s;
  }
  // an airliner seen side on from a little above, nose to the left, red and white livery, landing gear down.
  // Drawn in its own units: 230 long, fuselage 22 deep; o.reverse opens the near engine's reverser.
  function airliner(x, y, k, o){
    o = o || {}; let s = '';
    s += '<path d="M118,-9 L146,-21 L152,-21 L150,-9 Z" fill="#c9d0dc" '+ink(0.7)+'/>';
    s += '<path d="M168,-10 L195,-55 C197,-57.5 201,-58 210,-58 L216,-58 L213,-9 Z" fill="url(#b6redH)" '+ink(0.9)+'/>';
    s += '<path d="M196,-53 L172,-12" '+fine(1.1, '#ffb2a8')+' opacity="0.8"/><path d="M207.5,-55 L208,-11" '+fine(0.5, '#6e130d')+'/>';
    s += '<circle cx="202" cy="-34" r="6.4" fill="#ffffff" opacity="0.92"/><path d="M198,-31 C200,-38 205,-39 207,-37 C204,-35 202,-33 202,-30 Z" fill="#d8342a"/>';
    s += '<path d="M123,8 L123,36" stroke="#5a5f6c" stroke-width="3.2"/><path d="M123,14 L131,26" stroke="#6b7180" stroke-width="1.6"/>';
    s += wheel(129.5, 38.4, 5.6, true) + wheel(118.5, 38.4, 5.6, true);
    s += '<path d="M0,2.5 C0,-5.5 7.5,-11 22,-11 L168,-11 C190,-11 210,-9.5 228,-6 L230,-3.4 C229,-2 228,-1.4 226,-1 C210,2.5 190,8 172,11 L24,11 C10,11 1,8 0,2.5 Z" fill="url(#b6paint)" '+ink(1)+'/>';
    s += '<path d="M3,6 C10,10 18,11 26,11 L172,11 C182,9.5 190,7.6 198,5.6 L196,4 C186,6 176,7.6 166,7.8 L24,7.8 C14,7.8 8,7 3,6 Z" fill="#c9d0dc" opacity="0.65"/>';
    s += '<path d="M14,1.4 L172,1.4 C186,1.2 200,-1 214,-3.6 L214,-1.2 C200,1.4 186,3.6 172,3.9 L14,3.9 C13,3.2 13,2.1 14,1.4 Z" fill="url(#b6red)"/>';
    s += '<path d="M14,4.6 L172,4.6 C186,4.4 200,2.2 212,0" '+fine(0.6, '#1f4f9a')+'/>';
    for (let wx=34; wx<162; wx+=5.1){ if ((wx > 86 && wx < 92) || (wx > 98 && wx < 104)) continue; s += '<rect x="'+f(wx)+'" y="-5.6" width="2.4" height="3.4" rx="1.1" fill="url(#b6glass)"/>'; }
    [[26,-8,6.4,12.6],[160,-8,6,12.2],[89.2,-6.6,3.6,8],[100.6,-6.6,3.6,8]].forEach(([dx, dy, w, h]) => { s += '<rect x="'+dx+'" y="'+dy+'" width="'+w+'" height="'+h+'" rx="1.4" '+fine(0.55)+'/>'; });
    s += '<path d="M8,-4.2 L13,-7.4 L17.8,-8.2 L18.2,-5.4 L10.2,-3.4 Z" fill="url(#b6glass)" '+ink(0.5)+'/><path d="M19.4,-8.3 L24,-8.4 L24,-5.6 L19.7,-5.4 Z" fill="url(#b6glass)" '+ink(0.5)+'/>';
    s += '<path d="M9.4,-4.6 L13.4,-7" '+fine(0.6, '#ffffff')+'/><path d="M5.2,-6 C4,-3 4,2 5,6" '+fine(0.45)+'/>';
    s += '<path d="M24,-9.2 L166,-9.2" '+fine(0.9, '#ffffff')+' opacity="0.9"/>';
    s += '<path d="M194,-4 L214,-11.6 L226,-11.6 L221,-5 L204,0.6 Z" fill="url(#b6paint)" '+ink(0.8)+'/>';
    s += '<path d="M25,9 L25,34" stroke="#5a5f6c" stroke-width="2.6"/><path d="M25,15 L30,22" stroke="#6b7180" stroke-width="1.2"/>';
    s += wheel(28, 37.2, 4.4, true) + wheel(23.5, 37.2, 4.4);
    s += '<path d="M86,6 L142,7.5 L170,29 L152,30 Z" fill="#aeb9c9" '+ink(0.8)+'/>';
    s += '<path d="M86,6 L142,7.5 L168,27.6 L151,28.4 Z" fill="url(#b6paint)" '+ink(0.9)+'/>';
    s += '<path d="M118,7 L131,7.3 L150,22 L142,22.3 Z" fill="#dfe4ec" '+ink(0.5)+'/>';
    [[121,9.6],[127,9.8],[133,14.4],[139,19.2]].forEach(([sx, sy]) => { s += '<path d="M'+sx+','+sy+' l7,-2.8 l3.8,3 l-7,2.6 Z" fill="#c9d0dc" '+ink(0.45)+'/>'; });
    s += '<path d="M168,27.6 L173,12 L175.6,12.6 L171.4,28 Z" fill="url(#b6red)" '+ink(0.7)+'/>';
    s += '<path d="M88,7.2 L150,27.4" '+fine(0.9, '#ffffff')+' opacity="0.9"/>';
    s += '<path d="M83,14 L116,12 L118,9 L94,8.6 Z" fill="url(#b6paint)" '+ink(0.7)+'/>';
    // main gear on the near side, behind the engine that hangs outboard of it
    s += '<path d="M116,10 L116,36" stroke="#5a5f6c" stroke-width="3.4"/><path d="M116,10 L116,36" stroke="#9aa2b0" stroke-width="1" opacity="0.7"/><path d="M116,15 L108,25" stroke="#6b7180" stroke-width="1.6"/>';
    s += wheel(121.5, 39.6, 6.2) + wheel(110.4, 39.6, 6.2);
    s += nacelle(66, 25, 54, 12.5, {reverse:o.reverse});
    return g(x, y, k, s);
  }
  // a soft gust of moving air along a path: overlapping blurred puffs, growing and fading
  function gust(pts, r0, r1, op){
    let s = '<g filter="url(#b6blur1)" opacity="'+f(op ?? 0.9)+'">';
    const n = 10;
    for (let i=0;i<n;i++){ const t = i/(n-1), q = Math.min(Math.floor(t*(pts.length-1)), pts.length-2), u = t*(pts.length-1) - q;
      const x = pts[q][0] + (pts[q+1][0] - pts[q][0])*u, y = pts[q][1] + (pts[q+1][1] - pts[q][1])*u, r = r0 + (r1 - r0)*t;
      s += '<ellipse cx="'+f(x)+'" cy="'+f(y)+'" rx="'+f(r*1.5)+'" ry="'+f(r)+'" fill="url(#b6gust)" opacity="'+f(1 - t*0.55)+'"/>'; }
    return s + '</g>';
  }
  // a propeller seen from the front left: blades round a red spinner, a faint disc where it turns
  function propeller(cx, cy, R, n, o){
    o = o || {}; const k = o.k || 0.34;
    let s = '<ellipse cx="'+f(cx)+'" cy="'+f(cy)+'" rx="'+f(R*k)+'" ry="'+f(R)+'" fill="#c9d3e2" opacity="0.28"/>';
    const blades = [];
    for (let i=0;i<n;i++){ const a = (o.phase ?? -1.45) + i*TAU/n, ca = Math.cos(a), sa = Math.sin(a);
      const tip = [cx + R*k*ca, cy + R*sa], root = [cx + R*0.1*k*ca, cy + R*0.1*sa], nx = -sa*k, ny = ca, w = R*0.2;
      const pt = t => [root[0] + (tip[0] - root[0])*t, root[1] + (tip[1] - root[1])*t];
      const side = (t, ww) => { const p = pt(t); return [p[0] + nx*ww, p[1] + ny*ww*0.35]; };
      const d = P([side(0, w*0.7), side(0.35, w), side(0.8, w*0.75), side(0.97, w*0.4), side(0.97, -w*0.3), side(0.8, -w*0.5), side(0.35, -w*0.6), side(0, -w*0.5)])+'Z';
      const tipD = P([side(0.86, w*0.68), side(0.97, w*0.4), side(0.97, -w*0.3), side(0.86, -w*0.45)])+'Z';
      blades.push({depth:ca, s:'<path d="'+d+'" fill="url(#b6blade)" '+ink(0.7)+'/><path d="'+tipD+'" fill="#ffd23a" '+ink(0.5)+'/>'});
    }
    blades.sort((a, b) => a.depth - b.depth);
    blades.filter(b => b.depth < 0).forEach(b => { s += b.s; });
    const sr = R*0.16;
    s += '<path d="M'+f(cx - sr*2.4)+','+f(cy)+'C'+f(cx - sr*1.6)+','+f(cy - sr*0.9)+' '+f(cx - sr*0.4)+','+f(cy - sr)+' '+f(cx + sr*0.4)+','+f(cy - sr)+'L'+f(cx + sr*0.4)+','+f(cy + sr)+'C'+f(cx - sr*0.4)+','+f(cy + sr)+' '+f(cx - sr*1.6)+','+f(cy + sr*0.9)+' '+f(cx - sr*2.4)+','+f(cy)+'Z" fill="url(#b6spin)" '+ink(0.8)+'/>';
    s += '<path d="M'+f(cx - sr*1.7)+','+f(cy - sr*0.45)+'C'+f(cx - sr*1.1)+','+f(cy - sr*0.75)+' '+f(cx - sr*0.4)+','+f(cy - sr*0.8)+' '+f(cx + sr*0.2)+','+f(cy - sr*0.8)+'" '+fine(sr*0.22, '#ffd9d3')+'/>';
    blades.filter(b => b.depth >= 0).forEach(b => { s += b.s; });
    return s;
  }
  // a hot narrow jet with shock diamonds, from (x, y) to the right, length L, half-height h
  function jet(x, y, L, h){
    let s = '<path d="M'+f(x)+','+f(y - h)+'C'+f(x + L*0.3)+','+f(y - h*0.9)+' '+f(x + L*0.7)+','+f(y - h*0.45)+' '+f(x + L)+','+f(y)+'C'+f(x + L*0.7)+','+f(y + h*0.45)+' '+f(x + L*0.3)+','+f(y + h*0.9)+' '+f(x)+','+f(y + h)+'Z" fill="url(#b6jet)" filter="url(#b6blur1)"/>';
    for (let i=0;i<4;i++){ const cx = x + L*(0.12 + i*0.17), rx = L*0.055*(1 - i*0.15), ry = h*0.55*(1 - i*0.2);
      s += '<ellipse cx="'+f(cx)+'" cy="'+f(y)+'" rx="'+f(rx)+'" ry="'+f(ry)+'" fill="#ffffff" opacity="'+f(0.85 - i*0.17)+'"/>'; }
    return s;
  }
  // a cloud: billows with one outline; o.dark makes it a storm cloud
  function cloud(cx, cy, w, o){
    o = o || {}; const k = w/60, B = [[-19,3,11],[-7,-5,13.5],[8,-6,12],[20,1,10.5],[3,4,15],[-12,6,10],[14,7,10]];
    const c = (sw, fill) => B.map(([x, y, r]) => '<circle cx="'+f(cx + x*k)+'" cy="'+f(cy + y*k)+'" r="'+f(r*k)+'" fill="'+fill+'"'+(sw ? ' '+ink(sw) : '')+'/>').join('');
    return c(1.9, '#ffffff') + c(0, o.dark ? 'url(#b6cloudD)' : 'url(#b6cloud)')
      + '<ellipse cx="'+f(cx + 2*k)+'" cy="'+f(cy + 10*k)+'" rx="'+f(24*k)+'" ry="'+f(4*k)+'" fill="#4e5a72" opacity="0.4" filter="url(#b6blur1)"/>';
  }
  // a flame tongue: yellow at the heart, orange, red at the edge
  function flame(x, y, w, h, lean){
    lean = lean || 0;
    const sh = (ww, hh, l) => 'M'+f(x - ww/2)+','+f(y)+'C'+f(x - ww*0.62)+','+f(y - hh*0.42)+' '+f(x - ww*0.14 + l*0.6)+','+f(y - hh*0.66)+' '+f(x + l)+','+f(y - hh)+'C'+f(x + ww*0.16 + l*0.6)+','+f(y - hh*0.6)+' '+f(x + ww*0.66)+','+f(y - hh*0.4)+' '+f(x + ww/2)+','+f(y)+'Z';
    return '<path d="'+sh(w*1.12, h*1.04, lean)+'" fill="#e8492a" opacity="0.5" filter="url(#b6blur1)"/>'
      + '<path d="'+sh(w, h, lean)+'" fill="#f0602c" '+ink(0.6, '#9e2a16')+'/>'
      + '<path d="'+sh(w*0.72, h*0.78, lean*0.85)+'" fill="#ff9e30"/>'
      + '<path d="'+sh(w*0.44, h*0.52, lean*0.7)+'" fill="#ffe066"/>'
      + '<path d="'+sh(w*0.2, h*0.26, lean*0.5)+'" fill="#fffbe0"/>';
  }
  // a ground worker, feet at (x, y), h tall, three-quarter view facing right: overalls, hi-vis vest,
  // ear defenders; o.point raises the far arm toward the upper right
  function worker(x, y, h, o){
    o = o || {}; const k = h/100, I = ink(0.9/k);
    let s = '<ellipse cx="2" cy="0" rx="16" ry="2.6" fill="url(#b6shadow)"/>';
    if (o.point) s += '<path d="M5,-79 C11,-85 16,-90 21,-96 L25.6,-101.4 L29.6,-98.4 L24.4,-92.4 C19.6,-86.6 14.6,-81.4 9,-75.6 Z" fill="url(#b6navy)" '+I+'/>'
      + '<path d="M25.6,-101.4 C26.4,-104.4 29,-106 30.4,-105 C31.8,-104 31.2,-100.8 29.6,-98.4 Z" fill="url(#b6skin)" '+I+'/>';
    else s += '<path d="M5,-80 C9,-72 10,-63 9.4,-55 L5.4,-55 C5.4,-63 4.4,-71 1.4,-77 Z" fill="url(#b6navy)" '+I+'/>';
    s += '<path d="M0.6,-49 C2.4,-36 3.4,-20 3.4,-6.4 L8.8,-6.4 C8.8,-20 8.4,-35 7.6,-49 Z" fill="#1f2a44" '+I+'/>';
    s += '<path d="M-7.8,-49 C-7.8,-36 -7.2,-20 -6.8,-6.4 L-1.4,-6.4 C-1.2,-20 -0.6,-35 1.4,-49 Z" fill="url(#b6navy)" '+I+'/>';
    s += '<path d="M-7.2,-16 L-1.2,-16 M3.6,-16 L8.8,-16" stroke="#e3ef55" stroke-width="'+f(1/k)+'"/>';
    s += '<path d="M2.8,-6.8 L9.2,-6.8 C13,-6.2 15.2,-3.4 15.2,-0.4 L2.8,-0.4 Z" fill="#26252b" '+I+'/>';
    s += '<path d="M-7.2,-6.8 L-0.8,-6.8 C3,-6.2 5.2,-3.4 5.2,-0.4 L-7.4,-0.4 Z" fill="#33323a" '+I+'/>';
    s += '<path d="M-8.8,-79 C-7.6,-84 -3.6,-85.6 0,-85.6 C3.6,-85.6 7.6,-84 8.8,-79 C9.4,-70 8.8,-59 7.8,-47 L-8,-47 C-9,-59 -9.4,-70 -8.8,-79 Z" fill="url(#b6navy)" '+I+'/>';
    s += '<path d="M-8.2,-78 C-6.6,-82.6 -3.2,-83.6 -1.6,-83 L-1,-70 L1.6,-70 L2.4,-83 C4,-83.6 7,-82.4 8.2,-78 C8.8,-70 8.4,-61 7.4,-52 L-7.6,-52 C-8.6,-61 -8.8,-70 -8.2,-78 Z" fill="url(#b6hivis)" '+I+'/>';
    s += '<path d="M-8.2,-64 L8.6,-64 L8.5,-61.4 L-8.2,-61.4 Z M-7.9,-57.6 L8.1,-57.6 L8,-55 L-7.9,-55 Z" fill="#eef2f6" stroke="#9aa2ae" stroke-width="'+f(0.35/k)+'"/>';
    s += '<path d="M-8.2,-80 C-11.6,-72 -12.2,-63 -11.2,-55 L-7.2,-55 C-7.8,-62.6 -7.2,-70.4 -4.8,-77 Z" fill="url(#b6navy)" '+I+'/>';
    s += '<path d="M-11.2,-55.4 C-12,-52.4 -11,-49.4 -9,-49.2 C-7,-49.2 -6.6,-52.4 -7.2,-55.2 Z" fill="#3a3a42" '+I+'/>';
    s += '<path d="M-2.6,-88.6 L2.6,-88.6 L2.8,-85 L-2.8,-85 Z" fill="#d99a72" '+I+'/>';
    s += '<path d="M-5.4,-95.8 C-5.6,-101.8 -2,-104.6 1.6,-104.6 C5.6,-104.6 8.2,-101.4 8,-96 C9.4,-95.2 9.4,-93 7.8,-92.4 C7,-89.6 4.6,-87.6 1.4,-87.6 C-2.2,-87.6 -5.2,-90.6 -5.4,-95.8 Z" fill="url(#b6skin)" '+I+'/>';
    s += '<path d="M-5.8,-96 C-6.2,-102.6 -2.2,-105.8 1.8,-105.8 C5.6,-105.8 8.4,-103.4 8.2,-99.6 C6,-101.6 2.2,-102 -0.8,-100.4 C-2.6,-99.4 -4,-97.6 -5.8,-96 Z" fill="#4a3324" '+I+'/>';
    s += '<path d="M-1.8,-104.8 C0.6,-107.2 5,-107 6.6,-104.4" fill="none" stroke="#2d2f38" stroke-width="'+f(1/k)+'"/>';
    s += '<ellipse cx="0" cy="-96.4" rx="2.6" ry="3.4" fill="#e33a2c" '+I+'/><ellipse cx="0.4" cy="-97" rx="1" ry="1.5" fill="#ff8f84"/>';
    s += '<path d="M5.2,-95.6 L6.4,-95.6" stroke="#5a3a28" stroke-width="'+f(0.7/k)+'"/><circle cx="5.6" cy="-98" r="'+f(0.4/k)+'" fill="#2a2a2a"/>';
    return g(x, y, k, s);
  }
  // a turbine blade on its fir-tree root, front left view, with cooling holes; returns {svg, holes}
  function turbineBlade(x, y, h){
    const k = h/100, I = ink(1/k), Pt = (px, py) => [x + px*k, y + py*k];
    let s = '';
    s += '<path d="M-11,0 L11,0 L11,-2.5 L8.4,-4.6 L11,-6.6 L8.4,-8.7 L11,-10.7 L8.4,-12.8 L11,-15 L-11,-15 L-8.4,-12.8 L-11,-10.7 L-8.4,-8.7 L-11,-6.6 L-8.4,-4.6 L-11,-2.5 Z" fill="url(#b6bronze)" '+I+'/>';
    s += '<path d="M11,-15 L16,-18.4 L16,-3.4 L11,0 Z" fill="#8f4c14" '+I+'/>';
    s += '<path d="M-22,-15 L16,-15 L25,-21.5 L-13,-21.5 Z" fill="url(#b6bronzeV)" '+I+'/><path d="M-22,-15 L16,-15 L16,-17.8 L-22,-17.8 Z" fill="#a85e1c" '+I+'/>';
    s += '<path d="M-9.6,-22 C-18,-45 -17,-73 -8.6,-98 L-13,-97 C-21.4,-73.6 -22.4,-45.6 -15,-22 Z" fill="#9c5418" '+I+'/>';
    s += '<path d="M-9.6,-22 C-18,-45 -17,-73 -8.6,-98 C-2.4,-99.2 3,-98.8 8.6,-96.6 C12.8,-75 15,-47 13,-22 Z" fill="url(#b6bronze)" '+I+'/>';
    s += '<path d="M-1.6,-22 C-6,-46 -5,-72 0.4,-98.4 C3.6,-98.6 6.2,-98 8.6,-96.6 C12.8,-75 15,-47 13,-22 Z" fill="#7a3e0e" opacity="0.28"/>';
    s += '<path d="M-8.6,-25 C-15.4,-47 -14.6,-72 -7.4,-95" '+fine(1.8/k, '#fff4dc')+' opacity="0.95"/>';
    s += '<path d="M-8.6,-98 C-2.4,-99.2 3,-98.8 8.6,-96.6 L6.6,-100.6 C1,-102.4 -5.2,-102.6 -10.6,-101.2 Z" fill="url(#b6bronzeV)" '+I+'/>';
    const holes = [[-12.8,-35],[-13.8,-47],[-13.6,-59],[-12.2,-71],[-10.2,-83],[3.6,-37],[4.2,-51],[4.6,-65],[4.2,-79]];
    holes.forEach(p => { s += '<ellipse cx="'+p[0]+'" cy="'+p[1]+'" rx="1.1" ry="1.5" fill="#3e1e08"/>'; });
    return {svg:g(x, y, k, s), holes:holes.map(p => Pt(p[0], p[1]))};
  }
  return {f, ink, fine, P, g, INK, shadow, wheel, fanFace, nacelle, airliner, gust, propeller, jet, cloud, flame, worker, turbineBlade};
})());
