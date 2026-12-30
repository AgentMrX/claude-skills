/* ================= the "book" style of the side pictures =================
   The small pictures in the reference books' boxes are pen and wash: a firm dark line, heavier on the side away from the
   light, laid over thin colour that leaves the paper white where the light falls. The thing itself floats on the page, with
   no room or sky behind it and hardly a shadow. The same props as in scenes.js are drawn here with other inks, another
   light and another pen. This is the page's own style; the scenes are the older one. */
const BOOK = (function(){
  // printed inks: a little duller and warmer than the bright paints of the scenes
  const INK = {red:'#d43d28', orange:'#e2742a', yellow:'#efcb38', lime:'#b3c94f', green:'#4a9455', leaf:'#7fa94b', teal:'#3c9488', sky:'#a9d3ea', blue:'#3b78b6', navy:'#33487e', purple:'#7c5a9e', pink:'#e5909c', rose:'#d2657a',
    white:'#f7f6f2', cream:'#f1e2bd', sand:'#e3c48c', grey:'#b3b8bf', dark:'#5b5c66', black:'#3a3940', brown:'#8a5a37', wood:'#cd9553', tan:'#d3a878', steel:'#c4ccd4', brass:'#dcae48', copper:'#cd7f4f', glass:'#d3e8f2',
    water:'#5aa7d6', snow:'#f4f8fb', stone:'#b7b0a2', earth:'#a5774b', brick:'#bf6a4c', concrete:'#cbc8c0', milk:'#f8f3e6', smoothie:'#e07c8e', juice:'#eda640', coffee:'#75482c', tea:'#b9702d', beer:'#dc9a30',
    cream2:'#fbf0d8', glow:'#f7cf6a', fire:'#ec7a2a', screen:'#8cc4dd', skin1:'#efc39a', skin2:'#d9a172', skin3:'#ad744b', skin4:'#7f5033', hairBlack:'#38302e', hairBrown:'#70472c', hairBlond:'#d8ac57', hairRed:'#b65c30', hairGrey:'#c2bfba'};
  const VS = `attribute float open; varying vec3 vN; varying vec3 vV; varying vec3 vP; varying vec3 vW; varying vec4 vS; varying float vO; uniform mat4 shadowM;
void main(){ vec4 w = modelMatrix*vec4(position, 1.0); vP = position; vW = w.xyz; vS = shadowM*w; vec4 mv = viewMatrix*w; vV = -mv.xyz; vN = normalMatrix*normal; vO = open; gl_Position = projectionMatrix*mv; }`;
  // the wash. Tones run from the paper's white through the ink's own colour to a deeper, layered one
  const WASH = `
  float g = surf.x, ndl = dot(n, L), sh = recv > 0.5 ? shadow(n) : 1.0; vec3 Uv = (viewMatrix*vec4(0.0, 1.0, 0.0, 0.0)).xyz;
  float lum = dot(col, vec3(0.3, 0.59, 0.11)), sat = max(col.r, max(col.g, col.b)) - min(col.r, min(col.g, col.b)), pale = smoothstep(0.72, 0.93, lum)*(1.0 - smoothstep(0.08, 0.30, sat));
  // an airbrush never leaves a flat face flat: the tone drifts across the whole thing; and the brush is never quite even
  vec3 q = (vW - ctr)/rad; float drift = dot(q, vec3(0.0, 0.10, 0.0)) + 0.11*dot((viewMatrix*vec4(q, 0.0)).xyz, vec3(-0.75, 0.35, 0.2));
  float br = noise(vec3(dot(vW, vec3(0.8, 0.5, 0.3))*3.0, dot(vW, vec3(-0.4, 0.8, 0.2))*14.0, vW.z*5.0)/rad*0.9) - 0.5;
  float tone = 0.53 + 0.47*ndl; tone = mix(tone*0.62, tone, mix(1.0, sh, 0.75)) + drift + 0.16*br;
  float rim = pow(1.0 - ndv, 2.2); tone += 0.20*rim*(1.0 - smoothstep(0.25, 0.6, tone));   // light thrown back into the dark edge
  vec3 deep = mix(col*col*(0.62 + 0.25*lum) + col*vec3(0.10, 0.08, 0.13), vec3(0.62, 0.67, 0.73), pale), lite = mix(col, vec3(1.0), pale > 0.5 ? 0.9 : 0.60);
  if (skin > 0.5) deep = col*vec3(0.80, 0.60, 0.50);
  vec3 o = mix(deep, col, smoothstep(0.16, 0.50, tone)); o = mix(o, lite, smoothstep(0.62, 1.02, tone)*(0.95 - 0.18*sat));
  vec3 r = reflect(-v, n), h = normalize(L + v); float nh = max(0.0, dot(n, h)), up = dot(Uv, r);
  if (surf.z > 0.0){   // metal is drawn as bands: paper, a dark horizon, a grey belly, light again at the edge
    float e = 0.55 + 0.45*smoothstep(0.10, 0.55, up + 0.35*br); e = mix(e, 0.10, smoothstep(-0.10, 0.02, up + 0.25*br)*(1.0 - smoothstep(0.06, 0.24, up + 0.25*br))); e = mix(e, 0.42 + 0.35*smoothstep(-0.4, -0.95, up), 1.0 - smoothstep(-0.14, -0.04, up));
    e -= 0.30*exp(-pow((r.x - 0.42)/0.20, 2.0)); e += 0.35*exp(-pow((r.x + 0.52)/0.18, 2.0)); e = clamp(e*mix(0.75, 1.0, sh) + 0.10*br, 0.0, 1.0);
    vec3 me = mix(col*vec3(0.20, 0.20, 0.25), col, smoothstep(0.0, 0.5, e)); me = mix(me, mix(col, vec3(1.0), 0.88), smoothstep(0.52, 0.92, e)); o = mix(o, me, surf.z); }
  float s = smoothstep(mix(0.90, 0.972, g), mix(0.985, 0.986, g), nh + 0.012*br)*smoothstep(0.2, 0.6, g + surf.y); o = mix(o, vec3(1.0), s*clamp(surf.y*1.5, 0.0, 0.92)*(0.3 + 0.7*sh));   // bare paper
  float a = op; float fr = pow(1.0 - ndv, 2.6);
  if (surf.w > 1.5){ a = op*0.62*smoothstep(0.05, 0.85, ndv); o = mix(col*vec3(0.80, 0.88, 0.96), vec3(1.0), 0.55*smoothstep(0.35, 0.95, tone)); }
  else if (surf.w > 0.0){ a = surf.w < 0.9 ? 0.80 : clamp(0.13 + 0.42*fr + 0.10*br, 0.0, 1.0); o = mix(col*vec3(0.80, 0.90, 0.97), o, surf.w < 0.9 ? 0.6 : 0.35); float st = smoothstep(0.93, 0.965, nh)*(1.0 - 0.0*g); a = max(a, 0.85*st*(1.0 - step(surf.w, 0.8))); o = mix(o, vec3(1.0), st); a *= op; }
  o = mix(o, mix(col, vec3(1.0), 0.25*pow(ndv, 3.0)), lit);
  a *= 1.0 - smoothstep(0.0, 1.0, vO + 0.35*br*step(0.02, vO));
  gl_FragColor = vec4(clamp(o, 0.0, 1.0), a);
}`;
  // the soft wash of shadow (or a patch of grass, water, snow) under a thing: densest where it touches, ragged at its edge
  const GROUND = `
varying vec3 vW; varying vec3 vP; uniform sampler2D tF; uniform mat4 footM; uniform vec3 c; uniform float rad; uniform float kind; uniform float dark; uniform float reach;
float h2(vec2 p){ return fract(sin(dot(p, vec2(41.3, 289.1)))*43758.5453); }
float n2(vec2 x){ vec2 i = floor(x), f = fract(x); f = f*f*(3.0 - 2.0*f); return mix(mix(h2(i), h2(i + vec2(1,0)), f.x), mix(h2(i + vec2(0,1)), h2(i + vec2(1,1)), f.x), f.y); }
void main(){ vec4 q = footM*vec4(vW, 1.0); vec2 uv = q.xy*0.5 + 0.5; float cov = 0.0;
  for (int i=0;i<28;i++){ float t = sqrt((float(i) + 0.5)/28.0), an = float(i)*2.39996; vec2 p = uv + vec2(cos(an), sin(an))*t*0.052 + vec2(0.012, 0.004); float z = textureLod(tF, p, 0.0).r; if (z < 0.9999) cov += exp(-(1.0 - z)*reach)*(1.0 - 0.4*t); }   // depth 1 is the ground
  cov /= 20.0; vec2 w = vW.xz/rad; float b = n2(w*9.0)*0.6 + n2(w*vec2(38.0, 13.0))*0.4 - 0.5;
  float sh = smoothstep(0.05, 0.95, cov + 0.22*b*step(0.02, cov))*dark; vec3 o = vec3(0.40, 0.40, 0.52); float a = sh;
  if (kind > 0.5){ float d = length(vP.xz); float pa = 1.0 - smoothstep(0.62, 0.98, d + 0.30*b + 0.10*(n2(w*22.0) - 0.5)); vec3 pc = mix(c, c*c*1.05, 0.30 + 0.9*b); if (kind > 1.5) pc = mix(pc, vec3(1.0), smoothstep(0.62, 0.72, n2(vW.xz/rad*vec2(5.0, 30.0)))*0.55); o = mix(pc, pc*vec3(0.52, 0.55, 0.62), sh*1.5); a = max(pa*0.92, sh); }
  gl_FragColor = vec4(o, a); }`;
  // normals, a number for each solid, and how strongly its folds are inked (0.3 to 1; toward 0 where a cut end fades out)
  const NVS = 'attribute float open; varying vec3 vN; varying float vO; void main(){ vN = normalMatrix*normal; vO = open; gl_Position = projectionMatrix*modelViewMatrix*vec4(position, 1.0); }';
  const NFS = 'uniform float oid; uniform float ln; varying vec3 vN; varying float vO; void main(){ vec3 n = normalize(vN); if (!gl_FrontFacing) n = -n; gl_FragColor = vec4(n.xy*0.5 + 0.5, oid, (0.3 + 0.7*ln)*(1.0 - smoothstep(0.1, 0.8, vO))); }';
  // the pen. It trembles a little and presses unevenly, is heavy on outlines away from the light, fine on folds inside,
  // and the wash beneath does not follow it to the hair
  const PEN = `
uniform sampler2D tC; uniform sampler2D tN; uniform sampler2D tD; uniform sampler2D tG; uniform vec2 px; uniform float k; uniform float near; uniform float far; uniform float unit; uniform vec3 top; uniform vec3 bot; uniform float bg; uniform float cloud; uniform float hor; uniform float asp; uniform float pen;
float lin(float d){ return near*far/(far - d*(far - near)); }
vec3 nrm(vec4 q){ vec2 e = q.xy*2.0 - 1.0; return vec3(e, sqrt(max(0.0, 1.0 - dot(e, e)))); }
float h2(vec2 p){ return fract(sin(dot(p, vec2(41.3, 289.1)))*43758.5453); }
float n2(vec2 x){ vec2 i = floor(x), f = fract(x); f = f*f*(3.0 - 2.0*f); return mix(mix(h2(i), h2(i + vec2(1,0)), f.x), mix(h2(i + vec2(0,1)), h2(i + vec2(1,1)), f.x), f.y); }
void main(){ vec2 uv0 = gl_FragCoord.xy*px, q = gl_FragCoord.xy/k; vec2 wob = (vec2(n2(q*0.045), n2(q*0.045 + 37.0)) - 0.5)*1.1 + (vec2(n2(q*0.16 + 9.0), n2(q*0.16 + 71.0)) - 0.5)*0.30;
  vec2 uv = uv0 + wob*k*px; float press = 0.74 + 0.52*n2(q*0.050 + 5.0);
  float dC = textureLod(tD, uv, 0.0).r; bool isBg = dC > 0.99999; vec4 nC = textureLod(tN, uv, 0.0); float zC = lin(dC), far1 = max(unit, zC*0.07);
  // outlines: how near is the edge of the drawing, or of a thing standing in front, and which way does it face
  float dist = 9.0, open = 0.0; vec2 dir = vec2(0.0); float inside = isBg ? 0.0 : nC.a;
  for (int j=0;j<4;j++){ float R = 0.24 + 0.24*float(j); for (int i=0;i<8;i++){ float an = float(i)*0.7854 + float(j)*0.39; vec2 e = vec2(cos(an), sin(an)); vec2 u = uv + e*R*k*px; float d = textureLod(tD, u, 0.0).r; bool b = d > 0.99999; bool jump = false;
      if (b != isBg) jump = true; else if (!b){ float z = lin(d); jump = abs(z - zC) > 0.16*far1 && abs(textureLod(tN, u, 0.0).b - nC.b) > 0.002; }
      if (jump){ dist = min(dist, R); bool out1 = b || (!isBg && lin(d) > zC); dir += out1 ? e : -e; float al = b ? inside : textureLod(tN, u, 0.0).a; open = max(open, max(al, isBg ? 0.0 : inside)); } } }
  float side = length(dir) > 0.01 ? dot(normalize(dir), vec2(0.55, -0.83)) : 0.0, wide = (0.44 + 0.24*side)*press*pen + 0.08;
  float ink = (1.0 - smoothstep(wide - 0.13, wide + 0.13, dist))*smoothstep(0.02, 0.16, open);
  // folds and joints inside
  float fold = 0.0; for (int i=0;i<4;i++){ vec2 d = i == 0 ? vec2(1,0) : i == 1 ? vec2(0,1) : i == 2 ? vec2(0.7071,0.7071) : vec2(0.7071,-0.7071); d *= px*k*0.36*press*pen;
    float da = textureLod(tD, uv + d, 0.0).r, db = textureLod(tD, uv - d, 0.0).r; if (da > 0.99999 || db > 0.99999 || isBg) continue; vec4 a = textureLod(tN, uv + d, 0.0), b = textureLod(tN, uv - d, 0.0); float za = lin(da), zb = lin(db); bool same = abs(a.b - b.b) < 0.002; float la = clamp((max(a.a, b.a) - 0.3)/0.7, 0.0, 1.0), lb = clamp((min(a.a, b.a) - 0.3)/0.7, 0.0, 1.0);
    fold = max(fold, smoothstep(0.014, 0.05, abs(1.0/za + 1.0/zb - 2.0/zC)*zC*zC/far1*(same ? 0.55 : 1.0)));
    if (!same) fold = max(fold, smoothstep(0.0, 0.5, la)); else fold = max(fold, smoothstep(0.35, 0.9, 1.0 - dot(nrm(a), nrm(b)))*lb*1.3); fold *= smoothstep(0.02, 0.2, max(a.a, b.a)); }
  vec4 g0 = textureLod(tG, uv, 0.0); float gi = 0.0; for (int i=0;i<4;i++){ vec2 d = i == 0 ? vec2(1,0) : i == 1 ? vec2(0,1) : i == 2 ? vec2(-1,0) : vec2(0,-1); vec4 g1 = textureLod(tG, uv + d*px*k*0.38*press*pen, 0.0); if (abs(g1.b - g0.b) > 0.002) gi = 1.0; }
  float occ = 0.0; if (!isBg){ for (int i=0;i<10;i++){ float t = (float(i) + 0.5)/10.0, a = float(i)*2.39996 + h2(floor(gl_FragCoord.xy))*6.28; vec2 d = vec2(cos(a), sin(a))*px*k*7.0*(0.15 + 0.85*t); float w1 = textureLod(tD, uv + d, 0.0).r, w2 = textureLod(tD, uv - d, 0.0).r; if (w1 > 0.99999 || w2 > 0.99999) continue;
      float dz = (1.0/lin(w1) + 1.0/lin(w2) - 2.0/zC)*zC*zC/far1; occ += smoothstep(0.004, 0.05, dz)*(1.0 - smoothstep(0.18, 0.5, dz)); } occ /= 7.0; }
  vec4 C = textureLod(tC, uv0 + vec2(0.16, -0.12)*k*px, 0.0); vec3 col = C.rgb; float al = C.a;
  if (al > 0.01){ vec3 u = col/al; float d1 = 1.0 - dot(u, vec3(0.3, 0.59, 0.11)); u *= 1.0 - 0.10*(h2(floor(gl_FragCoord.xy/k*3.0)) - 0.35)*smoothstep(0.05, 0.4, d1) - 0.05*(n2(q*1.7) - 0.5); u *= mix(vec3(1.0), vec3(0.70, 0.68, 0.76), min(1.0, occ)*(1.0 - ink)); col = u*al; }   // the paper's tooth, and hollows
  if (bg > 0.0){ float y = clamp((uv0.y - hor)/(1.0 - hor), 0.0, 1.0); vec3 sky = mix(bot, top, pow(y, 0.8)); float cl = smoothstep(0.42, 0.68, n2(vec2(uv0.x*asp*3.0 + 3.1, uv0.y*5.0))*0.6 + n2(vec2(uv0.x*asp*8.0, uv0.y*13.0))*0.4)*cloud; sky = mix(sky, vec3(1.0), cl*0.8); col += sky*bg*(1.0 - al); al = max(al, bg); }
  float I = clamp(max(max(ink, fold*0.88), gi*0.62), 0.0, 1.0)*0.94; vec3 K = vec3(0.105, 0.085, 0.10);
  gl_FragColor = vec4(col*(1.0 - I) + K*I, al*(1.0 - I) + I); }`;
  return {INK, VS, WASH, GROUND, NVS, NFS, PEN};
})();
