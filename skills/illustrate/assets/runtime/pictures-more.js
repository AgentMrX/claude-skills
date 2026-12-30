/* ---------------- everyday pieces ----------------
   General-purpose things in the same painted manner (light from the upper left, a soft core shadow, crisp white
   highlights, a thin dark ink line): people, a hand, household objects, vehicles, weather and nature, buildings,
   containers, and the subject's own outline. Each is drawn at a nominal size in its own frame and placed with
   (x, y) and a size; the anchor is the foot of the thing unless the piece says otherwise. */
(function(){
  const lg = (id, stops, x2, y2) => '<linearGradient id="'+id+'" x1="0" y1="0" x2="'+(x2 ?? 0)+'" y2="'+(y2 ?? 1)+'">'
    + stops.map(s => '<stop offset="'+s[0]+'" stop-color="'+s[1]+'"'+(s[2] !== undefined ? ' stop-opacity="'+s[2]+'"' : '')+'/>').join('') + '</linearGradient>';
  const rg = (id, stops, cx, cy, r) => '<radialGradient id="'+id+'" cx="'+cx+'" cy="'+cy+'" r="'+r+'">'
    + stops.map(s => '<stop offset="'+s[0]+'" stop-color="'+s[1]+'"'+(s[2] !== undefined ? ' stop-opacity="'+s[2]+'"' : '')+'/>').join('') + '</radialGradient>';
  const defs = [
    lg('b7white', [[0,'#ffffff'],[0.45,'#eef1f6'],[0.85,'#c6ccd8'],[1,'#d8dde6']], 1, 0),
    lg('b7whiteV', [[0,'#ffffff'],[0.5,'#eef1f6'],[1,'#bfc6d3']]),
    lg('b7chrome', [[0,'#f6f8fb'],[0.25,'#c3cad6'],[0.5,'#7c869a'],[0.7,'#e8ecf2'],[1,'#8a93a6']], 1, 0),
    lg('b7blue', [[0,'#a9d2f6'],[0.45,'#4f93d6'],[1,'#22508f']], 1, 0),
    lg('b7blueV', [[0,'#b9dcfa'],[0.5,'#5a9ee0'],[1,'#2a5c9c']]),
    lg('b7red', [[0,'#ffad9c'],[0.45,'#e8483a'],[1,'#9c1d16']], 1, 0),
    lg('b7redV', [[0,'#ff9c8a'],[0.5,'#e2402f'],[1,'#a51e16']]),
    lg('b7green', [[0,'#c9eea4'],[0.5,'#68b84a'],[1,'#2f7a2c']], 1, 0),
    lg('b7leaf', [[0,'#bde59a'],[0.55,'#5fae45'],[1,'#2b6d2a']]),
    lg('b7wood', [[0,'#c98a52'],[0.5,'#9a5d2d'],[1,'#6b3c1a']], 1, 0),
    lg('b7water', [[0,'#e3f4ff',0.95],[0.5,'#8fc9f2',0.9],[1,'#3f8fd0',0.9]], 1, 0),
    lg('b7roof', [[0,'#f08a6c'],[1,'#b2412c']]),
    lg('b7wall', [[0,'#fbf3e2'],[1,'#e6d6b8']], 1, 0),
    lg('b7grey', [[0,'#dfe3ea'],[0.5,'#a9b1bf'],[1,'#6f7889']], 1, 0),
    lg('b7greyV', [[0,'#e4e8ee'],[1,'#8f98a8']]),
    lg('b7yellow', [[0,'#fff3a6'],[0.5,'#ffcf2e'],[1,'#c98a06']], 1, 0),
    lg('b7copper', [[0,'#ffd3a8'],[0.5,'#d98a46'],[1,'#8f4a16']], 1, 0),
    lg('b7black', [[0,'#6b6f7c'],[0.5,'#2e313a'],[1,'#15161b']], 1, 0),
    lg('b7glassG', [[0,'#d9f3e4',0.85],[0.5,'#8fd0ad',0.75],[1,'#3c8d64',0.85]], 1, 0),
    lg('b7shirt', [[0,'#ffb7a2'],[0.5,'#ef6b4f'],[1,'#a8372a']], 1, 0),
    lg('b7jeans', [[0,'#8fb1e0'],[0.5,'#4f78b8'],[1,'#25467d']], 1, 0),
    lg('b7hair', [[0,'#7a5236'],[1,'#3d2616']]),
    lg('b7skin', [[0,'#ffdcc2'],[1,'#d99a72']], 1, 0),
    rg('b7sun', [[0,'#fffbe0'],[0.45,'#ffe25a'],[1,'#ffab1f']], 0.4, 0.38, 0.7),
    rg('b7bulb', [[0,'#fffdf0'],[0.5,'#fff3b8'],[1,'#ffd76a']], 0.4, 0.35, 0.75),
    rg('b7bulbOff', [[0,'#ffffff',0.9],[0.6,'#e8eef6',0.75],[1,'#b9c5d6',0.85]], 0.4, 0.35, 0.75),
    rg('b7halo', [[0,'#fff6c2',0.9],[0.5,'#ffe27a',0.4],[1,'#ffd04a',0]], 0.5, 0.5, 0.5),
    rg('b7drop', [[0,'#ffffff'],[0.45,'#bfe3fb'],[1,'#3d8fd4']], 0.38, 0.4, 0.75)
  ];
  document.body.insertAdjacentHTML('beforeend', '<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'+defs.join('')+'</defs></svg>');
})();
const LIB = (function(){
  const {f, ink, fine, P} = B6;
  const g = (x, y, k, s, flip) => '<g transform="translate('+f(x)+','+f(y)+') scale('+f(flip ? -k : k)+','+f(k)+')">'+s+'</g>';
  const sh = (cx, cy, rx, ry, op) => '<ellipse cx="'+f(cx)+'" cy="'+f(cy)+'" rx="'+f(rx)+'" ry="'+f(ry)+'" fill="url(#b6shadow)"'+(op ? ' opacity="'+f(op)+'"' : '')+'/>';
  const PAINTS = {red:['url(#b7red)', 'url(#b7redV)'], blue:['url(#b7blue)', 'url(#b7blueV)'], green:['url(#b7green)', 'url(#b7leaf)'], yellow:['url(#b7yellow)', 'url(#b7yellow)'],
    white:['url(#b7white)', 'url(#b7whiteV)'], grey:['url(#b7grey)', 'url(#b7greyV)'], black:['url(#b7black)', 'url(#b7black)']};
  const paint = (c, v) => (PAINTS[c] || PAINTS.red)[v ? 1 : 0];

  // a person, feet at (0, 0), 100 tall: casual clothes; poses stand, point, hold (an arm out holding something), sit
  function person(o){
    const pose = o.pose || 'stand', shirt = paint(o.shirt || 'red'), I = ink(0.9), sit = pose === 'sit';
    let s = sh(2, 0, 17, 2.6);
    const lift = sit ? 30 : 0;   // a seated body is lower
    // far arm
    if (pose === 'point') s += '<path d="M5,'+f(-79+lift)+' C11,'+f(-85+lift)+' 16,'+f(-90+lift)+' 21,'+f(-96+lift)+' L25.6,'+f(-101.4+lift)+' L29.6,'+f(-98.4+lift)+' L24.4,'+f(-92.4+lift)+' C19.6,'+f(-86.6+lift)+' 14.6,'+f(-81.4+lift)+' 9,'+f(-75.6+lift)+' Z" fill="'+shirt+'" '+I+'/>'
      + '<circle cx="28.2" cy="'+f(-101.6+lift)+'" r="3" fill="url(#b7skin)" '+I+'/>';
    else s += '<path d="M5,'+f(-80+lift)+' C9,'+f(-72+lift)+' 10,'+f(-63+lift)+' 9.4,'+f(-55+lift)+' L5.4,'+f(-55+lift)+' C5.4,'+f(-63+lift)+' 4.4,'+f(-71+lift)+' 1.4,'+f(-77+lift)+' Z" fill="'+shirt+'" '+I+'/>';
    // legs
    if (sit){
      s += '<path d="M-7,-20 L20,-22 C24,-22 25,-18 25,-15 L25,-2 L19,-2 L19,-14 L-7,-13 Z" fill="url(#b7jeans)" '+I+'/>';
      s += '<path d="M-8,-16 L16,-17 C19,-17 20,-14 20,-11 L20,-2 L14,-2 L14,-10 L-8,-9 Z" fill="url(#b7jeans)" opacity="0.9" '+I+'/>';
      s += '<path d="M18,-2.5 L26,-2.5 C29.5,-2 31,0 31,1 L18,1 Z" fill="#2c2b33" '+I+'/><path d="M13,-2.5 L21,-2.5 C24.5,-2 26,0 26,1 L13,1 Z" fill="#3a3942" '+I+'/>';
    } else {
      s += '<path d="M0.6,-49 C2.4,-36 3.4,-20 3.4,-6.4 L8.8,-6.4 C8.8,-20 8.4,-35 7.6,-49 Z" fill="url(#b7jeans)" '+I+'/>';
      s += '<path d="M-7.8,-49 C-7.8,-36 -7.2,-20 -6.8,-6.4 L-1.4,-6.4 C-1.2,-20 -0.6,-35 1.4,-49 Z" fill="url(#b7jeans)" '+I+'/>';
      s += '<path d="M2.8,-6.8 L9.2,-6.8 C13,-6.2 15.2,-3.4 15.2,-0.4 L2.8,-0.4 Z" fill="#2c2b33" '+I+'/><path d="M-7.2,-6.8 L-0.8,-6.8 C3,-6.2 5.2,-3.4 5.2,-0.4 L-7.4,-0.4 Z" fill="#3a3942" '+I+'/>';
    }
    // body and near arm
    s += '<path d="M-8.8,'+f(-79+lift)+' C-7.6,'+f(-84+lift)+' -3.6,'+f(-85.6+lift)+' 0,'+f(-85.6+lift)+' C3.6,'+f(-85.6+lift)+' 7.6,'+f(-84+lift)+' 8.8,'+f(-79+lift)+' C9.4,'+f(-70+lift)+' 8.8,'+f(-59+lift)+' 7.8,'+f(-47+lift)+' L-8,'+f(-47+lift)+' C-9,'+f(-59+lift)+' -9.4,'+f(-70+lift)+' -8.8,'+f(-79+lift)+' Z" fill="'+shirt+'" '+I+'/>';
    s += '<path d="M-6,'+f(-80+lift)+' C-4,'+f(-70+lift)+' -4.5,'+f(-60+lift)+' -5.5,'+f(-50+lift)+'" '+fine(1.6, '#ffffff')+' opacity="0.45"/>';
    if (pose === 'hold') s += '<path d="M-6,'+f(-79+lift)+' C-1,'+f(-73+lift)+' 6,'+f(-66+lift)+' 14,'+f(-63+lift)+' L15,'+f(-59+lift)+' C7,'+f(-60+lift)+' -1,'+f(-65+lift)+' -8.6,'+f(-72+lift)+' Z" fill="'+shirt+'" '+I+'/>'
      + '<circle cx="16.4" cy="'+f(-61+lift)+'" r="3.1" fill="url(#b7skin)" '+I+'/>';
    else s += '<path d="M-8.2,'+f(-80+lift)+' C-11.6,'+f(-72+lift)+' -12.2,'+f(-63+lift)+' -11.2,'+f(-55+lift)+' L-7.2,'+f(-55+lift)+' C-7.8,'+f(-62.6+lift)+' -7.2,'+f(-70.4+lift)+' -4.8,'+f(-77+lift)+' Z" fill="'+shirt+'" '+I+'/>'
      + '<circle cx="-9.2" cy="'+f(-52.6+lift)+'" r="2.9" fill="url(#b7skin)" '+I+'/>';
    // neck, head, hair
    s += '<path d="M-2.6,'+f(-88.6+lift)+' L2.6,'+f(-88.6+lift)+' L2.8,'+f(-85+lift)+' L-2.8,'+f(-85+lift)+' Z" fill="#d99a72" '+I+'/>';
    s += '<path d="M-5.4,'+f(-95.8+lift)+' C-5.6,'+f(-101.8+lift)+' -2,'+f(-104.6+lift)+' 1.6,'+f(-104.6+lift)+' C5.6,'+f(-104.6+lift)+' 8.2,'+f(-101.4+lift)+' 8,'+f(-96+lift)+' C9.4,'+f(-95.2+lift)+' 9.4,'+f(-93+lift)+' 7.8,'+f(-92.4+lift)+' C7,'+f(-89.6+lift)+' 4.6,'+f(-87.6+lift)+' 1.4,'+f(-87.6+lift)+' C-2.2,'+f(-87.6+lift)+' -5.2,'+f(-90.6+lift)+' -5.4,'+f(-95.8+lift)+' Z" fill="url(#b7skin)" '+I+'/>';
    s += '<path d="M-6,'+f(-95+lift)+' C-6.8,'+f(-103+lift)+' -2.4,'+f(-106.6+lift)+' 2,'+f(-106.4+lift)+' C6.2,'+f(-106.2+lift)+' 8.8,'+f(-103+lift)+' 8.4,'+f(-99+lift)+' C5.8,'+f(-101.4+lift)+' 1.6,'+f(-101.6+lift)+' -1.4,'+f(-99.6+lift)+' C-3,'+f(-98.4+lift)+' -4.4,'+f(-96.6+lift)+' -6,'+f(-95+lift)+' Z" fill="url(#b7hair)" '+I+'/>';
    s += '<circle cx="5.6" cy="'+f(-97.6+lift)+'" r="0.6" fill="#2a2a2a"/><path d="M4.2,'+f(-92.6+lift)+' C5,'+f(-92+lift)+' 6,'+f(-92+lift)+' 6.8,'+f(-92.6+lift)+'" '+fine(0.5, '#9a5a3c')+'/>';
    if (sit) s = '<path d="M-14,-31 L18,-31 L18,-27 L-14,-27 Z M-12,-27 L-10,0 M14,-27 L16,0" fill="url(#b7wood)" stroke="#5a3418" stroke-width="1.6"/>' + s;
    return s;
  }
  // a right hand seen from the side, palm down, fingers to the right; about 30 wide
  function hand(){
    let s = '<path d="M0,0 C4,-3.2 10,-4.4 16,-4.2 L27,-3.4 C29.6,-3.2 30.4,-1.2 28.6,-0.2 C30,0.8 29.8,2.8 27.6,3 C28.6,4.2 27.8,5.8 25.6,5.8 C26.2,7 25.2,8.2 23.4,8 L15,7.6 C10,8.8 4,8.6 0,6.4 Z" fill="url(#b7skin)" '+ink(0.9)+'/>';
    s += '<path d="M17,-0.6 L27.6,-0.4 M17,2.4 L26.8,3 M16,5 L24.6,5.8" '+fine(0.55, '#a8684a')+'/><path d="M13,-1.6 C15,-6 20,-7.4 22.4,-5.6 C21,-4.2 18,-2.6 16,-1" fill="url(#b7skin)" '+ink(0.8)+'/>';
    s += '<path d="M2,-1 C7,-3.2 12,-3.6 16,-3.4" '+fine(1.2, '#ffffff')+' opacity="0.5"/><path d="M-6,-1 L0,0 L0,6.4 L-6,7 Z" fill="url(#b7blue)" '+ink(0.8)+'/>';
    return s;
  }
  // a plug on its cable going into a wall socket; anchor: the socket's centre
  function plugSocket(o){
    let s = '<rect x="-14" y="-14" width="28" height="28" rx="4" fill="url(#b7white)" '+ink(0.9)+'/><circle cx="0" cy="0" r="9" fill="url(#b7whiteV)" '+ink(0.7)+'/>';
    s += '<rect x="-4.8" y="-3.4" width="2" height="5" rx="0.8" fill="#3a3b44"/><rect x="2.8" y="-3.4" width="2" height="5" rx="0.8" fill="#3a3b44"/>';
    if (o.plugged !== false){
      s += '<path d="M-7,-6 L7,-6 C9,-6 10,-4 10,-2 L10,6 C10,9 8,10 6,10 L-6,10 C-8,10 -10,9 -10,6 L-10,-2 C-10,-4 -9,-6 -7,-6 Z" fill="url(#b7black)" '+ink(0.8)+' transform="translate(0,1)"/>';
      s += '<path d="M-6,-3.6 L6,-3.6" '+fine(1.1, '#ffffff')+' opacity="0.45"/><path d="M0,11 C0,20 -6,24 -16,26 C-24,27.6 -30,30 -34,36" fill="none" stroke="#2e3039" stroke-width="2.6" stroke-linecap="round"/>';
      s += '<path d="M0,11 C0,20 -6,24 -16,26 C-24,27.6 -30,30 -34,36" fill="none" stroke="#7d8291" stroke-width="0.8" stroke-linecap="round" opacity="0.7"/>';
    }
    return s;
  }
  // a wall rocker switch; anchor: its centre
  function switchPiece(o){
    let s = '<rect x="-12" y="-16" width="24" height="32" rx="3.5" fill="url(#b7white)" '+ink(0.9)+'/>';
    s += o.on !== false ? '<path d="M-6,-10 L6,-10 L6,1 L-6,3 Z" fill="url(#b7whiteV)" '+ink(0.7)+'/><path d="M-6,3 L6,1 L6,10 L-6,10 Z" fill="#cfd4dd" '+ink(0.7)+'/><circle cx="0" cy="-6" r="1.2" fill="#e8483a"/>'
      : '<path d="M-6,-10 L6,-10 L6,-3 L-6,-1 Z" fill="#cfd4dd" '+ink(0.7)+'/><path d="M-6,-1 L6,-3 L6,10 L-6,10 Z" fill="url(#b7whiteV)" '+ink(0.7)+'/>';
    return s + '<path d="M-10,-14 L-10,13" '+fine(1.2, '#ffffff')+' opacity="0.7"/>';
  }
  // a light bulb standing on its screw cap, about 46 tall; lit: glowing with a halo
  function bulb(o){
    let s = o.lit ? '<circle cx="0" cy="-30" r="26" fill="url(#b7halo)"/>' : '';
    s += '<path d="M-6,-11 C-6,-16 -14,-20 -14,-30 C-14,-38.6 -7.6,-45 0,-45 C7.6,-45 14,-38.6 14,-30 C14,-20 6,-16 6,-11 Z" fill="'+(o.lit ? 'url(#b7bulb)' : 'url(#b7bulbOff)')+'" '+ink(0.9)+'/>';
    s += '<path d="M-3,-12 L-3,-24 C-3,-27 3,-27 3,-24 L3,-12 M-3,-24 C-1,-30 1,-30 3,-24" fill="none" stroke="'+(o.lit ? '#ff8a1f' : '#8a8f9c')+'" stroke-width="0.9"/>';
    s += '<path d="M-9,-36 C-8,-40 -4,-42 -1,-42.6" '+fine(1.6, '#ffffff')+' opacity="0.9"/>';
    s += '<path d="M-6.4,-11 L6.4,-11 L6.4,-2 C6.4,0 4,1.4 0,1.4 C-4,1.4 -6.4,0 -6.4,-2 Z" fill="url(#b7chrome)" '+ink(0.8)+'/>';
    s += '<path d="M-6.4,-8 L6.4,-9 M-6.4,-5 L6.4,-6 M-6.4,-2 L6.4,-3" '+fine(0.6, '#5c6374')+'/>';
    return s;
  }
  // a cylinder battery lying on its side, 40 long; anchor: its left end centre
  function battery(){
    let s = '<path d="M0,-8 L30,-8 L30,8 L0,8 Z" fill="url(#b7black)" '+ink(0.9)+'/><path d="M30,-8 L38,-8 L38,8 L30,8 Z" fill="url(#b7copper)" '+ink(0.9)+'/>';
    s += '<rect x="38" y="-3" width="2.6" height="6" rx="0.8" fill="url(#b7chrome)" '+ink(0.6)+'/><ellipse cx="0" cy="0" rx="2.4" ry="8" fill="url(#b7grey)" '+ink(0.8)+'/>';
    s += '<path d="M3,-5 L37,-5" '+fine(1.3, '#ffffff')+' opacity="0.55"/><path d="M14,0 L20,0 M17,-3 L17,3" stroke="#ffffff" stroke-width="1.2"/>';
    return s;
  }
  // a tap on a wall with a stream of water; anchor: where it meets the wall
  function tap(o){
    let s = '<rect x="-4" y="-12" width="8" height="16" rx="2" fill="url(#b7chrome)" '+ink(0.8)+'/>';
    s += '<path d="M4,-6 L22,-6 C27,-6 28,-3 28,1 L28,4 L22,4 L22,1 C22,0 21,0 20,0 L4,0 Z" fill="url(#b7chrome)" '+ink(0.9)+'/>';
    s += '<path d="M8,-6 L8,-13 L16,-13 L16,-6 Z" fill="url(#b7chrome)" '+ink(0.8)+'/><path d="M5,-17 L19,-17 L19,-13 L5,-13 Z" fill="url(#b7redV)" '+ink(0.8)+'/>';
    s += '<path d="M6,-4 L24,-4" '+fine(1.2, '#ffffff')+' opacity="0.8"/>';
    if (o.flow !== false) s += '<path d="M22.6,4 C22.4,16 23.6,30 23,44 L27,44 C26.6,30 27.8,16 27.4,4 Z" fill="url(#b7water)" '+ink(0.6, '#2d6fb0')+'/><path d="M24,8 C24,18 24.6,28 24.4,40" '+fine(0.8, '#ffffff')+' opacity="0.9"/>'
      + '<ellipse cx="25" cy="45" rx="7" ry="1.8" fill="#8fc9f2" opacity="0.7"/>';
    return s;
  }
  // an electric kettle, 56 tall, steam rising when hot
  function kettle(o){
    let s = sh(0, 0, 26, 2.4);
    s += '<path d="M-18,-4 L18,-4 L18,0 L-18,0 Z" fill="url(#b7black)" '+ink(0.8)+'/>';
    s += '<path d="M-16,-4 L-14,-44 C-13,-48 -9,-50 0,-50 C9,-50 13,-48 14,-44 L16,-4 Z" fill="url(#b7chrome)" '+ink(0.9)+'/>';
    s += '<path d="M14,-40 C24,-40 27,-30 25,-20 C23,-12 18,-10 16,-10 L16,-15 C20,-16 21,-22 21,-27 C21,-33 19,-35 14,-35 Z" fill="url(#b7black)" '+ink(0.8)+'/>';
    s += '<path d="M-14,-40 L-24,-48 L-26,-45 L-15,-34 Z" fill="url(#b7chrome)" '+ink(0.8)+'/><path d="M-6,-50 C-6,-54 6,-54 6,-50 Z" fill="url(#b7black)" '+ink(0.8)+'/>';
    s += '<path d="M-10,-44 L-12,-8" '+fine(2.2, '#ffffff')+' opacity="0.75"/><rect x="-3" y="-30" width="6" height="12" rx="2" fill="#bfe3fb" opacity="0.7" '+ink(0.5)+'/>';
    if (o.steam) s += '<path d="M-26,-50 C-30,-58 -22,-62 -26,-70 M-21,-52 C-24,-60 -17,-64 -20,-74" fill="none" stroke="#c9d6e6" stroke-width="2.4" stroke-linecap="round" opacity="0.85"/>';
    return s;
  }
  // a thermometer, 60 tall, filled to level (0..1); anchor: the bulb's bottom
  function thermometer(o){
    const lv = Math.max(0, Math.min(1, o.level ?? 0.6)), top = -10 - 44*lv;
    let s = '<path d="M-4,-8 L-4,-56 C-4,-60 4,-60 4,-56 L4,-8 Z" fill="url(#b7white)" '+ink(0.9)+'/><circle cx="0" cy="-6" r="7" fill="url(#b7red)" '+ink(0.9)+'/>';
    s += '<rect x="-1.6" y="'+f(top)+'" width="3.2" height="'+f(-8 - top)+'" fill="#e2402f"/>';
    for (let i=0;i<6;i++) s += '<path d="M4,'+f(-16 - i*7.6)+' L7,'+f(-16 - i*7.6)+'" '+fine(0.7, '#5c6374')+'/>';
    return s + '<path d="M-2.6,-54 L-2.6,-14" '+fine(0.9, '#ffffff')+' opacity="0.8"/><circle cx="-2.4" cy="-8.4" r="1.6" fill="#ffffff" opacity="0.7"/>';
  }
  // a wall clock showing a time; anchor: its centre, radius 24
  function clock(o){
    const h = (o.hour ?? 10)%12, m = o.minute ?? 10, ah = (h + m/60)/12*360 - 90, am = m/60*360 - 90, c = Math.cos, sn = Math.sin, R = Math.PI/180;
    let s = '<circle cx="1.4" cy="2" r="24" fill="#24304a" opacity="0.18"/><circle cx="0" cy="0" r="24" fill="url(#b7redV)" '+ink(1)+'/><circle cx="0" cy="0" r="19.6" fill="url(#b7white)" '+ink(0.7)+'/>';
    for (let i=0;i<12;i++){ const a = i*30*R, L = i%3 ? 2 : 3.6; s += '<path d="M'+f(17*c(a))+','+f(17*sn(a))+' L'+f((17 - L)*c(a))+','+f((17 - L)*sn(a))+'" stroke="#3a3b44" stroke-width="'+(i%3 ? 0.8 : 1.4)+'"/>'; }
    s += '<path d="M0,0 L'+f(10*c(ah*R))+','+f(10*sn(ah*R))+'" stroke="#1e1b25" stroke-width="2.2" stroke-linecap="round"/><path d="M0,0 L'+f(15*c(am*R))+','+f(15*sn(am*R))+'" stroke="#1e1b25" stroke-width="1.4" stroke-linecap="round"/>';
    return s + '<circle cx="0" cy="0" r="1.6" fill="#e2402f"/><path d="M-15,-9 C-12,-14 -7,-17 -2,-18" '+fine(1.4, '#ffffff')+'/>';
  }
  // a desk fan on its stand, about 70 tall; anchor: the middle of its base
  function deskFan(o){
    let s = sh(0, 0, 22, 2.4) + '<path d="M-18,-2 C-18,-6 -10,-8 0,-8 C10,-8 18,-6 18,-2 L18,0 L-18,0 Z" fill="'+paint(o.color || 'blue')+'" '+ink(0.9)+'/>';
    s += '<path d="M-2.4,-8 L-2.4,-34 L2.4,-34 L2.4,-8 Z" fill="url(#b7chrome)" '+ink(0.8)+'/>';
    s += '<circle cx="0" cy="-48" r="22" fill="#eef3f9" opacity="0.6" '+ink(0.9)+'/>';
    for (let i=0;i<3;i++){ const a = i*120 + 20; s += '<path d="M0,-48 C'+f(9*Math.cos((a-30)*Math.PI/180))+','+f(-48 + 9*Math.sin((a-30)*Math.PI/180))+' '+f(19*Math.cos((a-12)*Math.PI/180))+','+f(-48 + 19*Math.sin((a-12)*Math.PI/180))+' '+f(18*Math.cos(a*Math.PI/180))+','+f(-48 + 18*Math.sin(a*Math.PI/180))+' C'+f(15*Math.cos((a+18)*Math.PI/180))+','+f(-48 + 15*Math.sin((a+18)*Math.PI/180))+' '+f(6*Math.cos((a+40)*Math.PI/180))+','+f(-48 + 6*Math.sin((a+40)*Math.PI/180))+' 0,-48 Z" fill="'+paint(o.color || 'blue', true)+'" '+ink(0.7)+'/>'; }
    for (let i=0;i<10;i++){ const a = i*18*Math.PI/180; s += '<path d="M'+f(-22*Math.cos(a))+','+f(-48 - 22*Math.sin(a))+' L'+f(22*Math.cos(a))+','+f(-48 + 22*Math.sin(a))+'" '+fine(0.45, '#7d8291')+' opacity="0.8"/>'; }
    return s + '<circle cx="0" cy="-48" r="22" fill="none" '+ink(1.2)+'/><circle cx="0" cy="-48" r="4.2" fill="url(#b7chrome)" '+ink(0.8)+'/>';
  }
  // a hair dryer side on, nozzle to the right, about 64 long; kind heatGun draws a heat gun instead; anchor: under the handle
  function hairDryer(o){
    const hg = o.kind === 'heatGun', body = hg ? 'url(#b7yellow)' : paint(o.color || 'red'), bodyV = hg ? 'url(#b7yellow)' : paint(o.color || 'red', true);
    let s = sh(2, 0, 16, 2.2);
    s += '<path d="M-6,-2 L-10,-26 L2,-28 L8,-2 C8,0 6,1 1,1 L-3,1 C-5,1 -6,0 -6,-2 Z" fill="'+bodyV+'" '+ink(0.9)+'/>';
    s += '<rect x="-3.4" y="-20" width="3" height="7" rx="1" fill="#f4f6fa" '+ink(0.6)+'/><path d="M2,1 C4,6 -2,9 -8,10" fill="none" stroke="#2e3039" stroke-width="2" stroke-linecap="round"/>';
    s += '<path d="M-18,-40 C-18,-47 -12,-50 -4,-50 L26,-49 C30,-49 32,-46 32,-42 L32,-31 C32,-27 30,-24 26,-24 L-4,-23 C-12,-23 -18,-27 -18,-34 Z" fill="'+body+'" '+ink(1)+'/>';
    s += hg ? '<path d="M32,-44 L48,-41 L48,-32 L32,-29 Z" fill="url(#b7chrome)" '+ink(0.9)+'/><ellipse cx="48" cy="-36.5" rx="1.8" ry="4.6" fill="#3a2a20" '+ink(0.7)+'/>'
      : '<path d="M32,-46 L44,-43 C46,-42.6 46.6,-41 46.6,-39 L46.6,-34 C46.6,-32 46,-30.6 44,-30.2 L32,-27 Z" fill="url(#b7black)" '+ink(0.9)+'/>';
    s += '<ellipse cx="-17" cy="-36.6" rx="3.4" ry="13" fill="#6f7889" '+ink(0.8)+'/>';
    for (let i=-2;i<=2;i++) s += '<path d="M-19.6,'+f(-36.6 + i*4.4)+' L-14.4,'+f(-36.6 + i*4.4)+'" stroke="#2e313a" stroke-width="0.9"/>';
    return s + '<path d="M-10,-45 L26,-44.6" '+fine(1.8, '#ffffff')+' opacity="0.7"/>';
  }
  // a wall-mounted hand dryer blowing warm air down; anchor: the top of its wall plate
  function handDryer(o){
    let s = '<path d="M-26,0 L26,0 L24,30 C23,34 20,36 16,36 L-16,36 C-20,36 -23,34 -24,30 Z" fill="url(#b7white)" '+ink(1)+'/>';
    s += '<path d="M-18,36 L18,36 L14,41 L-14,41 Z" fill="url(#b7grey)" '+ink(0.8)+'/><path d="M-20,4 L-19,28" '+fine(2, '#ffffff')+' opacity="0.8"/>';
    s += '<circle cx="15" cy="10" r="3" fill="#7fc8f0" '+ink(0.6)+'/>';
    if (o.blowing !== false) s += B6.gust([[0, 42], [-1, 52], [1, 64], [0, 76]], 4, 9, 0.75) + B4.arrow([[0, 43], [0, 56], [0, 70]], 3, 4, 6, 9, 'hot', {w:0.8});
    return s;
  }
  // a car side on, nose right, about 100 long; anchor: the ground under its middle
  function car(o){
    const c = paint(o.color || 'red'), cv = paint(o.color || 'red', true);
    let s = sh(0, 0, 50, 3);
    s += '<path d="M-48,-10 C-48,-18 -44,-21 -38,-22 L-24,-24 L-12,-36 C-9,-39 -5,-40 0,-40 L18,-40 C24,-40 27,-38 31,-34 L40,-24 L46,-22 C50,-21 52,-18 52,-14 L52,-9 C52,-7 51,-6 49,-6 L-46,-6 C-47.4,-6 -48,-7.6 -48,-10 Z" fill="'+cv+'" '+ink(1)+'/>';
    s += '<path d="M-20,-24 L-10,-35 C-8,-37 -5,-37.6 -2,-37.6 L4,-37.6 L4,-24 Z" fill="url(#b6glass)" '+ink(0.8)+'/><path d="M8,-37.6 L18,-37.6 C22,-37.6 25,-36 28,-32.6 L35,-24 L8,-24 Z" fill="url(#b6glass)" '+ink(0.8)+'/>';
    s += '<path d="M-44,-18 L48,-17" '+fine(1.6, '#ffffff')+' opacity="0.7"/><path d="M5.6,-24 L5.6,-8 M-19,-21 L-19,-8 M34,-21 L34,-9" '+fine(0.6)+'/>';
    s += '<rect x="46" y="-19" width="5" height="3" rx="1" fill="#fff6c8" '+ink(0.6)+'/><rect x="-48" y="-18" width="3" height="3" rx="1" fill="#e2402f" '+ink(0.5)+'/>';
    [-28, 30].forEach(x => { s += B6.wheel(x, -6, 8.6) + '<circle cx="'+x+'" cy="-6" r="3.6" fill="url(#b7chrome)" '+ink(0.5)+'/>'; });
    return s;
  }
  // a bicycle side on, about 90 long; anchor: the ground under its middle
  function bicycle(o){
    const fr = paint(o.color || 'blue');
    let s = sh(0, 0, 44, 2.4);
    const wheel = x => '<circle cx="'+x+'" cy="-16" r="15" fill="none" stroke="#2e3039" stroke-width="3.2"/><circle cx="'+x+'" cy="-16" r="13.4" fill="none" stroke="#9aa2b0" stroke-width="0.7"/>'
      + [0, 30, 60, 90, 120, 150].map(a => '<path d="M'+f(x + 13*Math.cos(a*Math.PI/180))+','+f(-16 + 13*Math.sin(a*Math.PI/180))+' L'+f(x - 13*Math.cos(a*Math.PI/180))+','+f(-16 - 13*Math.sin(a*Math.PI/180))+'" '+fine(0.45, '#7d8291')+'/>').join('')
      + '<circle cx="'+x+'" cy="-16" r="2.2" fill="url(#b7chrome)" '+ink(0.5)+'/>';
    s += wheel(-28) + wheel(30);
    s += '<path d="M-28,-16 L-6,-16 L-14,-40 Z M-6,-16 L20,-42 L-14,-40 M20,-42 L30,-16" fill="none" stroke="'+fr.replace('url(#b7blue)', '#3f7fc6').replace('url(#b7red)', '#d8392b').replace('url(#b7green)', '#4f9a3a')+'" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>';
    s += '<path d="M-20,-44 L-9,-44" stroke="#2e3039" stroke-width="3" stroke-linecap="round"/><path d="M-14,-40 L-15,-44" stroke="#5c6374" stroke-width="1.6"/>';
    s += '<path d="M20,-42 L18,-50 L25,-52" fill="none" stroke="#2e3039" stroke-width="2" stroke-linecap="round"/><circle cx="-6" cy="-16" r="4" fill="url(#b7chrome)" '+ink(0.6)+'/>';
    return s;
  }
  // the sun with short rays; anchor: its centre, radius 18
  function sun(){
    let s = '<circle cx="0" cy="0" r="28" fill="url(#b7halo)"/>';
    for (let i=0;i<12;i++){ const a = i*30*Math.PI/180; s += '<path d="M'+f(22*Math.cos(a))+','+f(22*Math.sin(a))+' L'+f(30*Math.cos(a))+','+f(30*Math.sin(a))+'" stroke="#ffb31f" stroke-width="2.6" stroke-linecap="round"/>'; }
    return s + '<circle cx="0" cy="0" r="18" fill="url(#b7sun)" '+ink(0.9, '#c47a0a')+'/><path d="M-11,-7 C-9,-11 -5,-13 -1,-14" '+fine(1.6, '#ffffff')+' opacity="0.9"/>';
  }
  // a snowflake; anchor: its centre, radius 16
  function snowflake(){
    let s = '';
    for (let i=0;i<6;i++){ const a = i*60; s += '<g transform="rotate('+a+')"><path d="M0,0 L0,-16 M0,-6 L-4,-10 M0,-6 L4,-10 M0,-11 L-3,-14 M0,-11 L3,-14" fill="none" stroke="#5aa6e0" stroke-width="3.2" stroke-linecap="round"/>'
      + '<path d="M0,0 L0,-16 M0,-6 L-4,-10 M0,-6 L4,-10 M0,-11 L-3,-14 M0,-11 L3,-14" fill="none" stroke="#e9f6ff" stroke-width="1.4" stroke-linecap="round"/></g>'; }
    return s + '<circle cx="0" cy="0" r="2.4" fill="#e9f6ff" stroke="#5aa6e0" stroke-width="1"/>';
  }
  // a water drop; anchor: its bottom, 20 tall
  const drop = () => '<path d="M0,-20 C3,-14 8,-9 8,-5 C8,-0.6 4.4,2 0,2 C-4.4,2 -8,-0.6 -8,-5 C-8,-9 -3,-14 0,-20 Z" fill="url(#b7drop)" '+ink(0.8, '#2d6fb0')+'/><path d="M-4,-6 C-4,-9 -2.6,-11 -1,-13" '+fine(1.3, '#ffffff')+'/>';
  // a tree, about 70 tall; anchor: the foot of its trunk
  function tree(){
    let s = sh(0, 0, 20, 2.4) + '<path d="M-3.6,0 L-2.6,-26 L2.6,-26 L3.6,0 Z" fill="url(#b7wood)" '+ink(0.8)+'/>';
    const C = [[-12,-34,13],[11,-36,13],[0,-48,16],[-9,-56,11],[9,-58,11],[0,-30,12]];
    s += C.map(([x, y, r]) => '<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="#ffffff" '+ink(1.6)+'/>').join('') + C.map(([x, y, r]) => '<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="url(#b7leaf)"/>').join('');
    return s + '<path d="M-14,-46 C-12,-52 -8,-55 -3,-56 M4,-62 C7,-64 10,-64 13,-62" '+fine(1.6, '#e8f8d6')+' opacity="0.8"/>';
  }
  // a house, about 80 wide; anchor: the ground under its middle
  function house(){
    let s = sh(0, 0, 44, 2.6) + '<path d="M-34,0 L-34,-34 L34,-34 L34,0 Z" fill="url(#b7wall)" '+ink(1)+'/>';
    s += '<path d="M-40,-32 L0,-62 L40,-32 Z" fill="url(#b7roof)" '+ink(1)+'/><path d="M18,-50 L18,-62 L26,-62 L26,-44 Z" fill="#c9765a" '+ink(0.8)+'/>';
    s += '<path d="M-8,0 L-8,-22 L8,-22 L8,0 Z" fill="url(#b7wood)" '+ink(0.9)+'/><circle cx="4.6" cy="-11" r="1" fill="#f4d24a"/>';
    [[-27,-26],[14,-26]].forEach(([x, y]) => { s += '<rect x="'+x+'" y="'+y+'" width="13" height="12" fill="url(#b6glass)" '+ink(0.8)+'/><path d="M'+(x + 6.5)+','+y+' L'+(x + 6.5)+','+(y + 12)+' M'+x+','+(y + 6)+' L'+(x + 13)+','+(y + 6)+'" stroke="#ffffff" stroke-width="1.2"/>'; });
    return s + '<path d="M-30,-40 L-4,-58" '+fine(1.4, '#ffd2c2')+' opacity="0.8"/>';
  }
  // a factory with a chimney and smoke, about 100 wide; anchor: the ground under its middle
  function factory(o){
    let s = sh(0, 0, 54, 2.6) + '<path d="M-48,0 L-48,-30 L-30,-42 L-30,-30 L-12,-42 L-12,-30 L6,-42 L6,-30 L26,-30 L26,0 Z" fill="url(#b7grey)" '+ink(1)+'/>';
    s += '<path d="M30,0 L32,-70 L42,-70 L44,0 Z" fill="url(#b7redV)" '+ink(0.9)+'/><path d="M30,-62 L44,-62 M31,-50 L43,-50" '+fine(1, '#ffffff')+' opacity="0.6"/>';
    [-42, -24, -6, 12].forEach(x => { s += '<rect x="'+x+'" y="-22" width="10" height="9" fill="#fff0b0" '+ink(0.7)+'/>'; });
    if (o.smoke !== false) s += B6.cloud(44, -82, 22, {}) + B6.cloud(58, -94, 16, {});
    return s;
  }
  // a storage tank on legs, w wide, h tall; anchor: the ground under its middle
  function tank(o){
    const w = o.w || 40, h = o.h || 50, r = w/2;
    let s = sh(0, 0, r + 6, 2.4) + '<path d="M'+f(-r + 4)+',0 L'+f(-r + 6)+','+f(-h*0.3)+' M'+f(r - 4)+',0 L'+f(r - 6)+','+f(-h*0.3)+'" stroke="#5c6374" stroke-width="2.4"/>';
    s += '<path d="M'+f(-r)+','+f(-h*0.25)+' L'+f(-r)+','+f(-h + r*0.4)+' C'+f(-r)+','+f(-h - r*0.1)+' '+f(r)+','+f(-h - r*0.1)+' '+f(r)+','+f(-h + r*0.4)+' L'+f(r)+','+f(-h*0.25)+' C'+f(r)+','+f(-h*0.1)+' '+f(-r)+','+f(-h*0.1)+' '+f(-r)+','+f(-h*0.25)+' Z" fill="url(#b7white)" '+ink(1)+'/>';
    s += '<path d="M'+f(-r*0.7)+','+f(-h + r*0.3)+' L'+f(-r*0.7)+','+f(-h*0.3)+'" '+fine(2, '#ffffff')+' opacity="0.8"/>';
    return s + '<path d="M'+f(-r)+','+f(-h*0.55)+' C'+f(-r)+','+f(-h*0.45)+' '+f(r)+','+f(-h*0.45)+' '+f(r)+','+f(-h*0.55)+'" '+fine(0.6)+'/>';
  }
  // a bottle, 44 tall; anchor: its base
  const bottle = () => '<path d="M-8,0 L-8,-24 C-8,-28 -3.4,-30 -3.4,-34 L-3.4,-42 L3.4,-42 L3.4,-34 C3.4,-30 8,-28 8,-24 L8,0 Z" fill="url(#b7glassG)" '+ink(0.9, '#245c40')+'/>'
    + '<rect x="-4" y="-46" width="8" height="5" rx="1" fill="url(#b7redV)" '+ink(0.7)+'/><rect x="-8" y="-18" width="16" height="10" fill="url(#b7white)" '+ink(0.6)+'/><path d="M-5,-26 L-5,-3" '+fine(1.6, '#ffffff')+' opacity="0.8"/>';
  // a bucket, 30 tall; full: with water
  function bucket(o){
    let s = sh(0, 0, 16, 2) + '<path d="M-15,-28 L15,-28 L11,0 L-11,0 Z" fill="url(#b7blue)" '+ink(1)+'/><ellipse cx="0" cy="-28" rx="15" ry="3.4" fill="'+(o.full ? 'url(#b7water)' : '#2a4f86')+'" '+ink(0.9)+'/>';
    return s + '<path d="M-14,-28 C-14,-42 14,-42 14,-28" fill="none" stroke="#5c6374" stroke-width="1.4"/><path d="M-11,-24 L-8,-4" '+fine(1.6, '#ffffff')+' opacity="0.6"/>';
  }
  // the subject's own side outline (from its turned shapes), in a paint colour, fitted into w by h; anchor: top left
  function machineOutlineOld(o){
    if (typeof DATA === 'undefined' || !DATA.parts) return '';
    const bins = 48, segs = []; let s0 = Infinity, s1 = -Infinity, R = 0;
    DATA.parts.forEach(p => (p.shapes || []).forEach(q => { if (q.type !== 'revolve' && q.type !== 'lathe') return; q.profile.forEach(pt => { s0 = Math.min(s0, pt[1]); s1 = Math.max(s1, pt[1]); R = Math.max(R, pt[0]); }); segs.push(q.profile); }));
    if (!segs.length) return '';
    const e = new Array(bins + 1).fill(0), ds = (s1 - s0)/bins || 1;
    segs.forEach(pr => { for (let i=0;i<pr.length;i++){ const a = pr[i], b = pr[(i+1)%pr.length], n = Math.max(2, Math.ceil(Math.abs(b[1]-a[1])/ds*2)); for (let j=0;j<=n;j++){ const t = j/n, s = a[1] + (b[1]-a[1])*t, r = a[0] + (b[0]-a[0])*t, k = Math.round((s - s0)/ds); if (k >= 0 && k <= bins) e[k] = Math.max(e[k], r); } } });
    const w = o.w || 100, h = o.h || 40, kx = w/(s1 - s0 || 1), ky = Math.min(h/2/(R || 1), kx);
    const top = [], bot = []; e.forEach((r, i) => { if (r <= 0) return; top.push([i*ds*kx, h/2 - r*ky]); bot.push([i*ds*kx, h/2 + r*ky]); });
    return '<path d="'+P(top.concat(bot.reverse()))+'Z" fill="'+paint(o.color || 'grey')+'" '+ink(1)+'/><path d="'+P(top.map(p => [p[0], p[1] + 2]))+'" '+fine(1.4, '#ffffff')+' opacity="0.6"/>';
  }
  // an old canister vacuum cleaner on runners, side on, about 70 long with its hose; hose 'front' (sucking end up
  // and left) or 'back' (fixed to the blowing end, up and right); anchor: the ground under its middle
  function vacuumCleaner(o){
    const body = paint(o.color || 'red'), bodyV = paint(o.color || 'red', true);
    let s = sh(0, 0, 34, 2.6);
    s += '<rect x="-25" y="-7" width="50" height="4" rx="2" fill="url(#b7black)" '+ink(0.7)+'/>';
    s += '<path d="M-26,-31 L22,-31 C28.5,-31 31.5,-25.5 31.5,-18.5 C31.5,-11.5 28.5,-6 22,-6 L-26,-6 C-30.5,-6 -32.5,-11.5 -32.5,-18.5 C-32.5,-25.5 -30.5,-31 -26,-31 Z" fill="'+bodyV+'" '+ink(1)+'/>';
    s += '<rect x="6" y="-31" width="5" height="25" fill="url(#b7chrome)" '+ink(0.6)+'/>';
    s += '<ellipse cx="-31.5" cy="-18.5" rx="3.4" ry="11.2" fill="url(#b7chrome)" '+ink(0.8)+'/>';
    for (let i=0;i<4;i++) s += '<path d="M'+(18 + i*3)+',-26 L'+(18 + i*3)+',-11" stroke="#5a1410" stroke-width="1" opacity="0.55"/>';
    s += '<path d="M-24,-27 L20,-27" '+fine(2, '#ffffff')+' opacity="0.6"/>';
    s += '<path d="M-10,-31 C-10,-39 10,-39 10,-31" fill="none" stroke="#2e3039" stroke-width="2.6" stroke-linecap="round"/>';
    [-19, 19].forEach(x => { s += '<circle cx="'+x+'" cy="-3" r="3.2" fill="url(#b7black)" '+ink(0.6)+'/><circle cx="'+x+'" cy="-3" r="1.1" fill="url(#b7chrome)"/>'; });
    const back = o.hose === 'back', hp = back ? 'M31,-18.5 C40,-18 46,-24 47,-34 C48,-42 46,-50 41,-56' : 'M-33,-18.5 C-42,-18 -46,-26 -45,-36 C-44,-46 -40,-52 -34,-58';
    s += '<path d="'+hp+'" fill="none" stroke="#2e3039" stroke-width="6.4" stroke-linecap="round"/><path d="'+hp+'" fill="none" stroke="#6f7889" stroke-width="4" stroke-dasharray="1.6 1.6"/>';
    s += back ? '<path d="M38,-53 L44,-59 L48,-55 L42,-49 Z" fill="url(#b7chrome)" '+ink(0.7)+'/>' : '<path d="M-37,-55 L-31,-61 L-27,-57 L-33,-51 Z" fill="url(#b7chrome)" '+ink(0.7)+'/>';
    return s;
  }
  // an old poster or advertisement: aged paper, a printed double border and sun rays behind; w by h, anchor top left.
  // Put pieces on it (a product, a person) to make the advertisement
  function poster(o){
    const w = o.w || 90, h = o.h || 110, c = o.color === 'blue' ? '#3f6fb0' : o.color === 'green' ? '#4f8f3a' : '#c2402e';
    let s = '<rect x="1.6" y="2" width="'+f(w)+'" height="'+f(h)+'" fill="#24304a" opacity="0.16"/><rect x="0" y="0" width="'+f(w)+'" height="'+f(h)+'" fill="#f6ead0" '+ink(0.9)+'/>';
    const cx = w/2, cy = h*0.45, R = Math.min(w/2, h*0.4)*0.92;
    for (let i=0;i<16;i+=2){ const a0 = i*Math.PI/8, a1 = (i+1)*Math.PI/8; s += '<path d="M'+f(cx)+','+f(cy)+' L'+f(cx + R*Math.cos(a0))+','+f(cy + R*Math.sin(a0))+' L'+f(cx + R*Math.cos(a1))+','+f(cy + R*Math.sin(a1))+' Z" fill="'+c+'" opacity="0.13"/>'; }
    s += '<rect x="'+f(w*0.06)+'" y="'+f(h*0.05)+'" width="'+f(w*0.88)+'" height="'+f(h*0.9)+'" fill="none" stroke="'+c+'" stroke-width="1.6"/>';
    s += '<rect x="'+f(w*0.09)+'" y="'+f(h*0.075)+'" width="'+f(w*0.82)+'" height="'+f(h*0.85)+'" fill="none" stroke="'+c+'" stroke-width="0.6"/>';
    s += '<rect x="'+f(w*0.16)+'" y="'+f(h*0.8)+'" width="'+f(w*0.68)+'" height="'+f(h*0.08)+'" fill="'+c+'"/>';
    s += '<rect x="'+f(w*0.24)+'" y="'+f(h*0.11)+'" width="'+f(w*0.52)+'" height="'+f(h*0.05)+'" fill="'+c+'" opacity="0.85"/>';
    return s;
  }
  // rolling green hills from y down to bottom, across width; wind: streaks of moving air over them
  function hills(o){
    const W = o.width || 216, y = o.y, B = o.bottom || y + 40;
    let s = '<path d="M0,'+f(y + 6)+' C'+f(W*0.18)+','+f(y - 10)+' '+f(W*0.34)+','+f(y - 6)+' '+f(W*0.5)+','+f(y + 4)+' C'+f(W*0.66)+','+f(y + 12)+' '+f(W*0.82)+','+f(y - 14)+' '+f(W)+','+f(y - 2)+' L'+f(W)+','+f(B)+' L0,'+f(B)+' Z" fill="url(#b7leaf)" opacity="0.75"/>';
    s += '<path d="M0,'+f(y + 16)+' C'+f(W*0.22)+','+f(y + 2)+' '+f(W*0.45)+','+f(y + 8)+' '+f(W*0.6)+','+f(y + 18)+' C'+f(W*0.75)+','+f(y + 26)+' '+f(W*0.9)+','+f(y + 8)+' '+f(W)+','+f(y + 12)+' L'+f(W)+','+f(B)+' L0,'+f(B)+' Z" fill="url(#b7green)" '+ink(0.8)+'/>';
    if (o.wind){ for (let i=0;i<3;i++){ const yy = y - 22 - i*9, x0 = W*(0.08 + 0.22*i);
      s += '<path d="M'+f(x0)+','+f(yy)+' C'+f(x0 + W*0.15)+','+f(yy - 6)+' '+f(x0 + W*0.3)+','+f(yy + 5)+' '+f(x0 + W*0.45)+','+f(yy - 2)+'" fill="none" stroke="#8fc0e8" stroke-width="2.2" stroke-linecap="round" opacity="0.9"/>'; } }
    return s;
  }
  // a passenger train side on, nose right, about 120 long; anchor: the rail under its middle
  function train(o){
    const c = paint(o.color || 'blue');
    let s = '<rect x="-64" y="-1" width="128" height="2.4" fill="#5c6374"/>' + sh(0, 0, 60, 2);
    s += '<path d="M-60,-8 L-60,-34 C-60,-37 -58,-38 -55,-38 L34,-38 C46,-38 56,-30 60,-18 L62,-10 C62,-8 61,-8 59,-8 Z" fill="url(#b7whiteV)" '+ink(1)+'/>';
    s += '<path d="M-60,-18 L61,-18 L62,-10 C62,-8 61,-8 59,-8 L-60,-8 Z" fill="'+c+'" '+ink(0.8)+'/>';
    for (let i=0;i<6;i++) s += '<rect x="'+(-54 + i*14)+'" y="-32" width="10" height="9" rx="1.6" fill="url(#b6glass)" '+ink(0.6)+'/>';
    s += '<path d="M36,-32 L46,-32 C50,-30 53,-27 55,-23 L36,-23 Z" fill="url(#b6glass)" '+ink(0.7)+'/>';
    s += '<path d="M-56,-36 L40,-36" '+fine(1.4, '#ffffff')+' opacity="0.8"/>';
    [-48, -36, 30, 42].forEach(x => { s += B6.wheel(x, -4, 4.2); });
    return s;
  }
  // a cargo ship side on, bow right, on the water, about 130 long; anchor: the waterline under its middle
  function ship(o){
    let s = '<path d="M-60,-4 L66,-4 L58,8 L-56,8 Z" fill="url(#b7redV)" '+ink(0.9)+'/>';
    s += '<path d="M-62,-22 L70,-22 L66,-4 L-60,-4 Z" fill="url(#b7black)" '+ink(1)+'/><path d="M-58,-19 L66,-19" '+fine(1.2, '#ffffff')+' opacity="0.4"/>';
    const box = ['#d8392b', '#3f7fc6', '#f2b51c', '#4f9a3a', '#d8392b', '#3f7fc6'];
    for (let i=0;i<6;i++) for (let j=0;j<2;j++) s += '<rect x="'+(-30 + i*14)+'" y="'+(-34 - j*11)+'" width="13" height="10.4" fill="'+box[(i + j*3)%6]+'" '+ink(0.6)+'/>';
    s += '<path d="M-58,-22 L-58,-52 L-36,-52 L-36,-22 Z" fill="url(#b7whiteV)" '+ink(0.9)+'/>';
    for (let k=0;k<3;k++) s += '<rect x="-55" y="'+(-48 + k*8)+'" width="16" height="4" fill="url(#b6glass)" '+ink(0.5)+'/>';
    s += '<path d="M-52,-52 L-50,-62 L-44,-62 L-42,-52 Z" fill="url(#b7redV)" '+ink(0.8)+'/>';
    s += '<path d="M-72,10 C-60,6 -48,14 -36,10 C-24,6 -12,14 0,10 C12,6 24,14 36,10 C48,6 60,14 74,10 L74,16 L-72,16 Z" fill="url(#b7water)" '+ink(0.6, '#2d6fb0')+'/>';
    return s;
  }
  // a pipe run through points (view units), with flanges at the bends; r its radius
  function pipeRun(o){
    const pts = o.points || [[0, 0], [60, 0]], r = o.r || 5, col = o.color === 'red' ? '#d8392b' : o.color === 'blue' ? '#4f78b8' : o.color === 'yellow' ? '#e3a81a' : '#8f98a8';
    const d = P(pts);
    let s = '<path d="'+d+'" fill="none" stroke="#2e3039" stroke-width="'+f(2*r + 1.6)+'" stroke-linejoin="round" stroke-linecap="butt"/>';
    s += '<path d="'+d+'" fill="none" stroke="'+col+'" stroke-width="'+f(2*r)+'" stroke-linejoin="round" stroke-linecap="butt"/>';
    s += '<path d="'+P(pts.map(p => [p[0], p[1] - r*0.45]))+'" fill="none" stroke="#ffffff" stroke-width="'+f(r*0.45)+'" stroke-linejoin="round" opacity="0.55"/>';
    if (o.flanges !== false) for (let i=1;i<pts.length-1;i++){ const a = pts[i-1], b = pts[i], c = pts[i+1];
      [[a, b], [b, c]].forEach(([u, v], k) => { const dx = v[0]-u[0], dy = v[1]-u[1], L = Math.hypot(dx, dy) || 1, t = k === 0 ? 1 - (r*1.6)/L : (r*1.6)/L, x = u[0] + dx*t, y = u[1] + dy*t, nx = -dy/L, ny = dx/L;
        s += '<path d="M'+f(x + nx*r*1.45)+','+f(y + ny*r*1.45)+' L'+f(x - nx*r*1.45)+','+f(y - ny*r*1.45)+'" stroke="#2e3039" stroke-width="'+f(r*0.95)+'"/><path d="M'+f(x + nx*r*1.3)+','+f(y + ny*r*1.3)+' L'+f(x - nx*r*1.3)+','+f(y - ny*r*1.3)+'" stroke="'+col+'" stroke-width="'+f(r*0.55)+'"/>'; }); }
    return s;
  }
  // a countertop blender, about 70 tall: base with a knob, see-through jar with a drink and blades, lid; anchor: under its base
  const DRINK = {smoothie:'#ee6f86', green:'#8cc96a', milk:'#f7f2e8', juice:'#ffb340', water:'#a9d8f5', coffee:'#8a5632'};
  function blenderPiece(o){
    const c = paint(o.color || 'red'), dr = DRINK[o.drink || 'smoothie'] || DRINK.smoothie, fill = o.fill ?? 0.6;
    let s = sh(0, 0, 22, 2.4);
    s += '<path d="M-17,0 L-15,-22 C-14.6,-24 -12.6,-25 -10.6,-25 L10.6,-25 C12.6,-25 14.6,-24 15,-22 L17,0 Z" fill="'+c+'" '+ink(1)+'/>';
    s += '<circle cx="0" cy="-12" r="4.6" fill="url(#b7white)" '+ink(0.8)+'/><path d="M0,-12 L0,-15.8" stroke="#3a3b44" stroke-width="1.3" stroke-linecap="round"/>';
    s += '<path d="M-13,-21 L-11,-4" '+fine(1.6, '#ffffff')+' opacity="0.55"/>';
    const top = -70, yl = -27 - (top + 6 + 27)*-1*fill;
    s += '<path d="M-11,-25 L-10,-29 L10,-29 L11,-25 Z" fill="url(#b7black)" '+ink(0.8)+'/>';
    s += '<path d="M-10,-29 L-15,'+top+' L15,'+top+' L10,-29 Z" fill="#e6f3fb" fill-opacity="0.55" '+ink(0.9, '#5c7d97')+'/>';
    const lvl = -29 + (top + 29)*fill, wl = 10 + 5*fill;
    s += '<path d="M-10,-29 L'+f(-wl)+','+f(lvl)+' C'+f(-wl*0.4)+','+f(lvl + 4)+' '+f(wl*0.4)+','+f(lvl + 4)+' '+f(wl)+','+f(lvl)+' L10,-29 Z" fill="'+dr+'" fill-opacity="0.9"/>';
    s += '<path d="M-6,-32 L6,-35 M-6,-35 L6,-32" stroke="#e8ecf2" stroke-width="1.6" stroke-linecap="round"/>';
    s += '<path d="M-12,-34 L-14,-64" '+fine(1.8, '#ffffff')+' opacity="0.9"/>';
    s += '<path d="M15,-62 C22,-60 23,-40 15,-36" fill="none" stroke="#2e3039" stroke-width="3" stroke-linecap="round"/>';
    s += '<path d="M-16,'+top+' L16,'+top+' L15.5,'+(top - 4)+' L-15.5,'+(top - 4)+' Z" fill="url(#b7black)" '+ink(0.8)+'/><rect x="-3.5" y="'+(top - 7.5)+'" width="7" height="3.6" rx="1" fill="url(#b7black)" '+ink(0.6)+'/>';
    return s;
  }
  // a stand mixer with its bowl, about 64 wide; anchor: under its base
  function mixer(o){
    const c = paint(o.color || 'red');
    let s = sh(0, 0, 30, 2.4) + '<path d="M-28,0 L-28,-6 C-28,-8 -26,-9 -24,-9 L20,-9 C23,-9 24,-7 24,-5 L24,0 Z" fill="'+c+'" '+ink(0.9)+'/>';
    s += '<path d="M-26,-9 L-26,-44 C-26,-48 -22,-50 -18,-50 L-14,-50 L-14,-9 Z" fill="'+c+'" '+ink(0.9)+'/>';
    s += '<path d="M-24,-56 C-24,-62 -18,-64 -10,-64 L18,-62 C26,-61 28,-56 28,-51 C28,-46 24,-44 18,-44 L-18,-44 C-22,-44 -24,-48 -24,-52 Z" fill="'+c+'" '+ink(1)+'/>';
    s += '<path d="M-20,-60 L16,-59" '+fine(1.6, '#ffffff')+' opacity="0.6"/><path d="M8,-44 L8,-30" stroke="url(#b7chrome)" stroke-width="2.4"/><path d="M4,-30 C4,-22 12,-22 12,-30" fill="none" stroke="#9aa2b0" stroke-width="1.6"/>';
    s += '<path d="M-6,-30 L22,-30 C22,-18 16,-10 8,-10 C0,-10 -6,-18 -6,-30 Z" fill="url(#b7chrome)" '+ink(0.9)+'/><path d="M-2,-27 C-1,-20 2,-15 6,-13" '+fine(1.4, '#ffffff')+' opacity="0.8"/>';
    return s;
  }
  // a toaster, toast sticking out when 'toast'; about 44 wide; anchor: under its middle
  function toaster(o){
    const c = paint(o.color || 'grey');
    let s = sh(0, 0, 24, 2.4);
    if (o.toast !== false) s += '<path d="M-13,-27 C-13,-34 -3,-34 -3,-27 Z M3,-27 C3,-34 13,-34 13,-27 Z" fill="#e0a85a" '+ink(0.8)+'/>';
    s += '<path d="M-21,-2 L-21,-20 C-21,-27 -17,-29 -10,-29 L10,-29 C17,-29 21,-27 21,-20 L21,-2 C21,-1 20,0 18,0 L-18,0 C-20,0 -21,-1 -21,-2 Z" fill="'+c+'" '+ink(1)+'/>';
    s += '<path d="M-14,-29 L-2,-29 M2,-29 L14,-29" stroke="#2e3039" stroke-width="2.2" stroke-linecap="round"/><rect x="17" y="-20" width="6" height="3" rx="1" fill="url(#b7black)" '+ink(0.6)+'/>';
    return s + '<path d="M-18,-22 C-18,-26 -14,-27 -10,-27" '+fine(1.6, '#ffffff')+' opacity="0.8"/>';
  }
  // a mug with an optional curl of steam, 22 tall; anchor: its base
  function cup(o){
    const c = paint(o.color || 'blue');
    let s = sh(0, 0, 12, 1.6) + '<path d="M9,-17 C16,-17 16,-6 9,-6" fill="none" stroke="#2e3039" stroke-width="3.4"/><path d="M9,-17 C16,-17 16,-6 9,-6" fill="none" stroke="#e8ecf2" stroke-width="1.4"/>';
    s += '<path d="M-10,-21 L10,-21 L9,-2 C9,-1 8,0 6,0 L-6,0 C-8,0 -9,-1 -9,-2 Z" fill="'+c+'" '+ink(0.9)+'/><ellipse cx="0" cy="-21" rx="10" ry="2.2" fill="#6b3f22" '+ink(0.7)+'/>';
    if (o.steam) s += '<path d="M-3,-25 C-6,-30 0,-32 -3,-38 M3,-25 C0,-30 6,-33 3,-39" fill="none" stroke="#c9d6e6" stroke-width="1.8" stroke-linecap="round"/>';
    return s + '<path d="M-7,-17 L-6,-4" '+fine(1.3, '#ffffff')+' opacity="0.6"/>';
  }
  // a tall glass with a drink and a straw, 36 tall; anchor: its base
  function drinkGlass(o){
    const dr = DRINK[o.drink || 'smoothie'] || DRINK.smoothie;
    let s = sh(0, 0, 9, 1.4) + '<path d="M-7,-29 L-6,-2 C-6,-1 -5,0 -4,0 L4,0 C5,0 6,-1 6,-2 L7,-29 Z" fill="'+dr+'" fill-opacity="0.9"/>';
    s += '<path d="M2,-28 L9,-40 L11,-39 L4,-28" fill="#e2453c" '+ink(0.6)+'/>';
    s += '<path d="M-8,-35 L-6.5,-2 C-6.5,-0.6 -5.5,0.4 -4,0.4 L4,0.4 C5.5,0.4 6.5,-0.6 6.5,-2 L8,-35 Z" fill="#e6f3fb" fill-opacity="0.35" '+ink(0.8, '#5c7d97')+'/>';
    return s + '<path d="M-5.5,-31 L-4.5,-4" '+fine(1.3, '#ffffff')+'/><ellipse cx="0" cy="-29" rx="7" ry="1.6" fill="'+dr+'" opacity="0.9"/>';
  }
  // a bowl, 40 wide, with food in it; anchor: its base
  function bowl(o){
    const fd = DRINK[o.food || 'smoothie'] || '#ffb340';
    let s = sh(0, 0, 20, 2) + '<ellipse cx="0" cy="-15" rx="19" ry="3.6" fill="'+fd+'" '+ink(0.7)+'/>';
    s += '<path d="M-20,-15 C-20,-5 -12,0 -6,0 L6,0 C12,0 20,-5 20,-15 C20,-12 12,-11 0,-11 C-12,-11 -20,-12 -20,-15 Z" fill="'+paint(o.color || 'white')+'" '+ink(0.9)+'/>';
    return s + '<path d="M-16,-9 C-13,-5 -9,-3 -5,-2" '+fine(1.4, '#ffffff')+' opacity="0.8"/>';
  }
  // a piece of fruit: apple, orange, banana or strawberry; about 16 across; anchor: its base
  function fruit(o){
    const k = o.kind || 'apple';
    if (k === 'banana') return sh(0, 0, 14, 1.4) + '<path d="M-14,-6 C-8,0 8,0 14,-8 C15,-9 16,-8 15.5,-7 C10,4 -10,4 -15,-4 Z" fill="url(#b7yellow)" '+ink(0.9)+'/><path d="M14,-8 L16,-10" stroke="#5a3a1a" stroke-width="1.6"/>';
    if (k === 'strawberry') return sh(0, 0, 7, 1) + '<path d="M0,0 C-7,-5 -8,-12 -4,-14 L4,-14 C8,-12 7,-5 0,0 Z" fill="url(#b7redV)" '+ink(0.8)+'/><path d="M-5,-14 L-1,-17 L0,-14 L2,-17 L5,-14 Z" fill="url(#b7leaf)" '+ink(0.6)+'/>' + [[-3,-10],[1,-9],[3,-11],[-1,-5],[2,-5]].map(p => '<circle cx="'+p[0]+'" cy="'+p[1]+'" r="0.5" fill="#ffe08a"/>').join('');
    let s = sh(0, 0, 8, 1.2) + '<circle cx="0" cy="-8" r="8" fill="'+(k === 'orange' ? '#f59a2e' : 'url(#b7red)')+'" '+ink(0.9)+'/>';
    s += '<circle cx="-2.6" cy="-10.6" r="2.6" fill="#ffffff" opacity="0.5"/>';
    return s + (k === 'orange' ? '<circle cx="0.5" cy="-15.5" r="0.9" fill="#5a8a2a"/>' : '<path d="M0,-15 L0.6,-18 M0.6,-17 C3,-19 5,-18 5.5,-16 C3.5,-15.5 2,-16 0.6,-17" fill="url(#b7leaf)" stroke="#3a2a1a" stroke-width="0.8"/>');
  }
  // two or three ice cubes; anchor: their base
  function iceCubes(o){
    const n = o.count || 3; let s = '';
    for (let i=0;i<n;i++){ const x = (i - (n - 1)/2)*9, y = i % 2 ? -1 : 0, r = i % 2 ? 8 : -6;
      s += '<g transform="translate('+x+','+y+') rotate('+r+')"><rect x="-4.5" y="-9" width="9" height="9" rx="1.6" fill="#e6f5ff" fill-opacity="0.85" '+ink(0.7, '#6f9cc0')+'/><path d="M-3,-7.5 L1,-7.5" stroke="#ffffff" stroke-width="1.2"/></g>'; }
    return s;
  }
  // a cafe bar counter, w wide; (x, y) is the counter top's left end
  function barCounter(o){
    const w = o.w || 120, h = o.h || 40;
    let s = '<rect x="0" y="0" width="'+f(w)+'" height="5" rx="1.5" fill="url(#b7wood)" '+ink(0.9)+'/>';
    s += '<rect x="'+f(w*0.03)+'" y="5" width="'+f(w*0.94)+'" height="'+f(h - 5)+'" fill="url(#b7wall)" '+ink(0.9)+'/>';
    for (let i=1;i<4;i++) s += '<path d="M'+f(w*0.03 + w*0.94*i/4)+',7 L'+f(w*0.03 + w*0.94*i/4)+','+f(h - 2)+'" '+fine(0.7, '#b89a6a')+'/>';
    return s + '<path d="M2,1.4 L'+f(w - 2)+',1.4" '+fine(1.2, '#f2c99a')+' opacity="0.9"/>';
  }
  // a cook: a person in a white apron and a tall white hat (same poses as person)
  function cook(o){
    const lift = o.pose === 'sit' ? 30 : 0;
    let s = person(Object.assign({}, o, {shirt:o.shirt || 'white'}));
    s += '<path d="M-7.6,'+f(-76+lift)+' L7.6,'+f(-76+lift)+' L8.4,'+f(-45+lift)+' L-8.6,'+f(-45+lift)+' Z" fill="#ffffff" '+ink(0.8)+'/><path d="M-7.6,'+f(-66+lift)+' L7.8,'+f(-66+lift)+'" stroke="#c9d1dc" stroke-width="1.2"/>';
    s += '<path d="M-5,'+f(-103+lift)+' C-10,'+f(-106+lift)+' -9,'+f(-116+lift)+' -3,'+f(-115+lift)+' C-2,'+f(-121+lift)+' 6,'+f(-121+lift)+' 7,'+f(-115+lift)+' C12,'+f(-116+lift)+' 12,'+f(-106+lift)+' 8,'+f(-103+lift)+' Z" fill="#ffffff" '+ink(0.8)+'/>';
    return s + '<rect x="-5.4" y="'+f(-105+lift)+'" width="13.6" height="3.4" fill="#ffffff" '+ink(0.7)+'/>';
  }
  // a hand (stick) blender: a long body with a button and a blade guard at the bottom, about 60 tall; anchor: its bottom tip
  function handBlender(o){
    const c = paint(o.color || 'white');
    let s = '<path d="M-6,-60 C-6,-64 6,-64 6,-60 L5,-22 L-5,-22 Z" fill="'+c+'" '+ink(0.9)+'/><circle cx="0" cy="-48" r="2.6" fill="url(#b7redV)" '+ink(0.6)+'/>';
    s += '<rect x="-2" y="-22" width="4" height="14" fill="url(#b7chrome)" '+ink(0.7)+'/><path d="M-8,-8 C-8,-12 8,-12 8,-8 L7,0 L-7,0 Z" fill="url(#b7chrome)" '+ink(0.8)+'/>';
    return s + '<path d="M-4,-58 L-3.4,-26" '+fine(1.4, '#ffffff')+' opacity="0.7"/>';
  }
  // the subject's own silhouette, drawn by the build from the opening view, in a paint colour, fitted into w by h
  function subjectSilhouette(o){
    if (typeof DATA === 'undefined' || !DATA.silhouette) return machineOutlineOld(o);
    const S = DATA.silhouette, w = o.w || 100, h = o.h || 40, k = Math.min(w/S.w, h/S.h), x0 = (w - S.w*k)/2, y0 = (h - S.h*k)/2;
    let s = '<g transform="translate('+f(x0)+','+f(y0)+') scale('+f(k)+')">';
    s += '<path d="'+S.body+'" fill="'+paint(o.color || 'grey')+'" stroke="#1e1b25" stroke-width="'+f(1.1/k)+'" stroke-linejoin="round"/>';
    (S.inner || []).forEach(d => { s += '<path d="'+d+'" fill="none" stroke="#1e1b25" stroke-width="'+f(0.5/k)+'" stroke-linejoin="round" opacity="0.55"/>'; });
    return s + '</g>';
  }
  // settings for the stories of fun facts; put a person or a cook in front of them
  // a lab bench with flasks and a stand; (x, y) the left end of its top; w its width
  function labBench(o){
    const w = o.w || 110;
    let s = '<rect x="0" y="0" width="'+f(w)+'" height="5" fill="url(#b7greyV)" '+ink(0.9)+'/><rect x="'+f(w*0.05)+'" y="5" width="'+f(w*0.9)+'" height="30" fill="url(#b7white)" '+ink(0.8)+'/>';
    s += '<path d="M'+f(w*0.2)+',0 L'+f(w*0.2)+',-22 M'+f(w*0.2)+',-16 L'+f(w*0.34)+',-16" stroke="#5c6374" stroke-width="1.6"/>';
    s += '<path d="M'+f(w*0.31)+',-16 L'+f(w*0.31)+',-9 C'+f(w*0.24)+',-6 '+f(w*0.24)+',0 '+f(w*0.31)+',0 L'+f(w*0.37)+',0 C'+f(w*0.44)+',0 '+f(w*0.44)+',-6 '+f(w*0.37)+',-9 L'+f(w*0.37)+',-16 Z" fill="#bfe3fb" fill-opacity="0.8" '+ink(0.7, '#4a7aa8')+'/>';
    s += '<path d="M'+f(w*0.27)+',-4 C'+f(w*0.3)+',-2 '+f(w*0.4)+',-2 '+f(w*0.41)+',-4 L'+f(w*0.4)+',-1 L'+f(w*0.28)+',-1 Z" fill="#7cc35b"/>';
    s += '<rect x="'+f(w*0.55)+'" y="-14" width="6" height="14" rx="1" fill="#f7d36a" fill-opacity="0.85" '+ink(0.6)+'/><rect x="'+f(w*0.62)+'" y="-18" width="6" height="18" rx="1" fill="#ee6f86" fill-opacity="0.85" '+ink(0.6)+'/>';
    return s + '<path d="M'+f(w*0.72)+',0 L'+f(w*0.72)+',-10 L'+f(w*0.86)+',-10 L'+f(w*0.86)+',0" fill="none" stroke="#5c6374" stroke-width="1.4"/>';
  }
  // a stage with curtains and a spotlight; (x, y) the front edge's left end; w its width
  function stage(o){
    const w = o.w || 120, h = o.h || 80;
    let s = '<rect x="0" y="'+f(-h)+'" width="'+f(w)+'" height="'+f(h)+'" fill="#3a2f4a"/><path d="M0,'+f(-h)+' C'+f(w*0.1)+','+f(-h*0.5)+' '+f(w*0.05)+','+f(-h*0.2)+' '+f(w*0.15)+',0 L0,0 Z" fill="url(#b7redV)" '+ink(0.8)+'/>';
    s += '<path d="M'+f(w)+','+f(-h)+' C'+f(w*0.9)+','+f(-h*0.5)+' '+f(w*0.95)+','+f(-h*0.2)+' '+f(w*0.85)+',0 L'+f(w)+',0 Z" fill="url(#b7redV)" '+ink(0.8)+'/>';
    s += '<path d="M'+f(w*0.5)+','+f(-h)+' L'+f(w*0.3)+',0 L'+f(w*0.7)+',0 Z" fill="#fff6c2" opacity="0.35"/>';
    return s + '<rect x="0" y="0" width="'+f(w)+'" height="7" fill="url(#b7wood)" '+ink(0.9)+'/>';
  }
  // a shop counter with a till; (x, y) the left end of its top
  function shopCounter(o){
    const w = o.w || 110;
    let s = '<rect x="0" y="0" width="'+f(w)+'" height="5" fill="url(#b7wood)" '+ink(0.9)+'/><rect x="'+f(w*0.04)+'" y="5" width="'+f(w*0.92)+'" height="32" fill="url(#b7blueV)" '+ink(0.9)+'/>';
    s += '<path d="M'+f(w*0.65)+',0 L'+f(w*0.67)+',-12 L'+f(w*0.85)+',-12 L'+f(w*0.87)+',0 Z" fill="url(#b7greyV)" '+ink(0.8)+'/><rect x="'+f(w*0.69)+'" y="-18" width="'+f(w*0.12)+'" height="6" fill="#2e3039" '+ink(0.6)+'/><rect x="'+f(w*0.7)+'" y="-17" width="'+f(w*0.1)+'" height="4" fill="#7fe09a"/>';
    return s + '<path d="M'+f(w*0.1)+',12 L'+f(w*0.5)+',12" stroke="#ffffff" stroke-width="1.6" opacity="0.6"/>';
  }
  // an old television on legs, showing a simple picture; (x, y) the floor under its middle; size its width (60)
  function oldTV(o){
    let s = sh(0, 0, 26, 2) + '<path d="M-20,0 L-16,-10 M20,0 L16,-10" stroke="#3a2a1a" stroke-width="2"/>';
    s += '<rect x="-28" y="-52" width="56" height="42" rx="6" fill="url(#b7wood)" '+ink(1)+'/><rect x="-22" y="-47" width="36" height="32" rx="6" fill="#cfe4dd" '+ink(0.8)+'/>';
    s += '<path d="M-18,-22 C-10,-30 -2,-28 6,-36" stroke="#4a7a6a" stroke-width="1.6" fill="none"/><circle cx="21" cy="-40" r="2.4" fill="#2e3039"/><circle cx="21" cy="-32" r="2.4" fill="#2e3039"/>';
    return s + '<path d="M-6,-52 L-14,-64 M6,-52 L14,-64" stroke="#5c6374" stroke-width="1.2"/>';
  }
  // a workshop bench with tools on the wall; (x, y) the left end of its top
  function workbench(o){
    const w = o.w || 110;
    let s = '<rect x="0" y="-60" width="'+f(w)+'" height="44" fill="#e8dcc4" '+ink(0.7)+'/>';
    for (let i=0;i<5;i++) s += '<circle cx="'+f(w*(0.12 + i*0.18))+'" cy="-52" r="1.2" fill="#7a6a4a"/>';
    s += '<path d="M'+f(w*0.12)+',-50 L'+f(w*0.12)+',-30" stroke="#5c6374" stroke-width="3"/><path d="M'+f(w*0.3)+',-50 L'+f(w*0.3)+',-34 M'+f(w*0.26)+',-34 L'+f(w*0.34)+',-34" stroke="#d8392b" stroke-width="2.6"/>';
    s += '<path d="M'+f(w*0.48)+',-50 L'+f(w*0.48)+',-28" stroke="#3a3b44" stroke-width="2"/><path d="M'+f(w*0.45)+',-28 L'+f(w*0.51)+',-28" stroke="#3a3b44" stroke-width="3.4"/>';
    s += '<rect x="0" y="0" width="'+f(w)+'" height="6" fill="url(#b7wood)" '+ink(0.9)+'/><path d="M'+f(w*0.06)+',6 L'+f(w*0.06)+',34 M'+f(w*0.94)+',6 L'+f(w*0.94)+',34" stroke="#6b3c1a" stroke-width="3"/>';
    return s + '<rect x="'+f(w*0.6)+'" y="-7" width="'+f(w*0.22)+'" height="7" fill="url(#b7greyV)" '+ink(0.7)+'/>';
  }
  // a classroom board with chalk drawings; (x, y) its top left; w by h
  function classroomBoard(o){
    const w = o.w || 100, h = o.h || 56;
    let s = '<rect x="-3" y="-3" width="'+f(w + 6)+'" height="'+f(h + 6)+'" fill="url(#b7wood)" '+ink(0.9)+'/><rect x="0" y="0" width="'+f(w)+'" height="'+f(h)+'" fill="#2f5a45"/>';
    s += '<circle cx="'+f(w*0.25)+'" cy="'+f(h*0.45)+'" r="'+f(h*0.22)+'" fill="none" stroke="#f2f2f2" stroke-width="1.2" opacity="0.85"/><path d="M'+f(w*0.25)+','+f(h*0.45)+' L'+f(w*0.25 + h*0.22)+','+f(h*0.45)+'" stroke="#f2f2f2" stroke-width="1"/>';
    s += '<path d="M'+f(w*0.55)+','+f(h*0.3)+' L'+f(w*0.85)+','+f(h*0.3)+' M'+f(w*0.55)+','+f(h*0.5)+' L'+f(w*0.8)+','+f(h*0.5)+' M'+f(w*0.55)+','+f(h*0.7)+' L'+f(w*0.75)+','+f(h*0.7)+'" stroke="#f2f2f2" stroke-width="1.4" opacity="0.8"/>';
    return s + '<rect x="'+f(w*0.1)+'" y="'+f(h + 3)+'" width="'+f(w*0.8)+'" height="3" fill="url(#b7wood)"/>';
  }
  const machineOutline = subjectSilhouette;
  return {labBench, stage, shopCounter, oldTV, workbench, classroomBoard, blenderPiece, mixer, toaster, cup, drinkGlass, bowl, fruit, iceCubes, barCounter, cook, handBlender, person, hand, plugSocket, switchPiece, bulb, battery, tap, kettle, thermometer, clock, deskFan, hairDryer, handDryer, car, bicycle, sun, snowflake, drop, tree, house, factory, tank, bottle, bucket, machineOutline,
    vacuumCleaner, poster, hills, train, ship, pipeRun, g};
})();
