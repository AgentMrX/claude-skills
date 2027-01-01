// Skin: light that goes under the surface, two layers of shine, pores, lips, lid edges, and the inside of mouth and eye sockets.
import * as THREE from 'three';
import { POSE, HASH, SH, ENV, LIGHTS, TONE, SHINE, SURF } from './glsl.js';
import { flat } from './pack.js';

const VERT = /* glsl */`
attribute vec4 tangent, lid;
attribute vec3 region, lip;
attribute vec2 ao, extra;
attribute float tile;
varying vec3 vP, vN, vLip, vH;
varying vec4 vT, vLid;
varying vec2 vU, vAO, vExtra;
varying float vKind;
${POSE}
void main(){
  float w = neckW(position);
  vec4 q = poseQ(w);
  vP = poseP(position, q, w);
  vN = qrot(q, normal);
  vH = position;
  vT = vec4(qrot(q, tangent.xyz), tangent.w);
  vU = uv;
  vAO = ao;
  vLid = lid;
  vLip = lip;
  vExtra = extra;
  vKind = tile;
  gl_Position = projectionMatrix*viewMatrix*vec4(vP, 1.);
}`;

const FRAG = /* glsl */`
precision highp float;
varying vec3 vP, vN, vLip, vH;
varying vec4 vT, vLid;
varying vec2 vU, vAO, vExtra;
varying float vKind;
uniform sampler2D uMap, uRelief, uScalp, uPore, uSSS, uSSAO;
uniform vec4 uSkinA, uSkinB;                      // shine, redness, tan, pores; evenness, lip colour, lines, bounce between skin and skin
uniform vec3 uTone, uPaint, uLip;                 // mean colour of the skin, colour under the hair, correction of the lips
uniform float uFilm;                              // how much colour goes in so that the film curve gives the right colour back
uniform vec2 uRes, uBlk;
uniform float uFace, uPoreN, uOpen, uAOK, uEyeSoft, uHairOn, uBeardLen;
#define MINPEN .0042
${SURF}${HASH}${SH}${ENV}${LIGHTS}${TONE}${SHINE}

// light that enters the skin beside the edge of the shade and comes out in it (Penner): one look-up per colour, because each colour travels
// its own way
vec3 under(vec3 r, vec3 g, vec3 b, vec3 L, float curv){
  float k = .45*max(uShSoft.z, 0.);
  vec3 d = (vec3(dot(r, L), dot(g, L), dot(b, L)) + k)/(1. + k)*.5 + .5;
  vec3 w = vec3(texture2D(uSSS, vec2(d.x, curv)).r, texture2D(uSSS, vec2(d.y, curv)).g, texture2D(uSSS, vec2(d.z, curv)).b)/(1. + .45*k);
  return vec3(mix(w.r, w.g, .35), w.g, mix(w.b, w.g, .8));                          // the edge of the shade is brown-pink, never orange
}
// light that comes through thin parts (ears), by the way it has inside in cm
vec3 through(float cm){
  float e = -cm*cm*100.;
  return vec3(.233,.455,.649)*exp(e/.0064) + vec3(.1,.336,.344)*exp(e/.0484) + vec3(.118,.198,0.)*exp(e/.187)
    + vec3(.113,.007,.007)*exp(e/.567) + vec3(.358,.004,0.)*exp(e/1.99) + vec3(.078,0.,0.)*exp(e/7.41);
}

void main(){
  vec3 V = normalize(cameraPosition - vP), gN = normalize(vN)*(gl_FrontFacing ? 1. : -1.);
  bool skin = uSurf == 0, face = uFace > .5, mouth = vKind > 1.5 && vKind < 2.5, socket = vKind > 2.5;
  if(uFace < .5 && vKind > .5 && vKind < 1.5 && !gl_FrontFacing) discard;            // the open lower end of the neck
  float ndg = abs(dot(gN, V)), phi = ign(gl_FragCoord.xy)*6.2831853;
  float ear = vExtra.x, curv = clamp(vExtra.y*(1. + .7*min(uShSoft.z, 0.)), .02, .98);
  float rim = saturate(vLid.x), lashes = vLid.y, lidUp = vLid.z, lidLow = vLid.w, lip = face ? vLip.x : 0., low = vLip.z;

  // colour
  vec3 alb = texture2D(uMap, vU).rgb;
  float size = float(textureSize(uMap, 0).x), lod = log2(size/110.);
  vec3 wide = textureLod(uMap, vU, lod).rgb;
  float l0 = max(dot(alb, LUM), 1e-3), l1 = max(dot(wide, LUM), 1e-3);
  // blotches move towards the colour around them, their brightness stays
  float even = uSkinB.x*(1. - lip)*(1. - rim)*smoothstep(.45, .75, l0/l1);
  alb = max(alb - l0*clamp(alb/l0 - wide/l1, -.3, .3)*even, 0.);
  alb *= mix(vec3(1.), uLip, lip);
  if(skin){
    alb *= pow(vec3(1.13,.90,.86), vec3((uSkinA.y*1.3 + (uCam < .5 ? .13 : 0.))*(1. - .5*lip)))*pow(vec3(.70,.60,.52),
      vec3(uSkinA.z*(uSkinA.z > 0. ? 1. : .55)));
    float line = 1. - saturate(dot(textureLod(uMap, vU, max(lod - 2., 0.)).rgb, LUM)/l1);
    alb *= 1. - saturate(line*2.)*uSkinB.z*.6*(1. - lip)*(1. - rim);
    if(uCam < .5){  // the film curve drains skin of its colour: a little more goes in
      float l = max(dot(alb, LUM), 1e-3);
      vec3 k = pow(max(alb/l, 1e-3), vec3(mix(uFilm, min(uFilm, 1.), lip)));
      alb = k*l/dot(k, LUM);
    }
    alb = mix(alb, alb*pow(vec3(1.10,.72,.80), vec3(uSkinB.y)), lip);
  }
  float paint = texture2D(uScalp, vU).r*uHairOn;                                      // skin between dense hairs is dark, not pale
  alb = mix(alb*mix(vec3(1.), vec3(.45,.40,.38), paint), uPaint, smoothstep(.30, .85, paint)*.88);
  float tone = sqrt(dot(uTone, LUM)/.26);                                             // pink parts follow the depth of the skin
  rim = smoothstep(.25, 1., rim);                                                     // the wet edge of a lid is a fine line, not a ribbon
  alb = mix(alb, vec3(.38,.195,.168)*tone, rim*.8);
  alb *= mix(vec3(1.), vec3(.36,.31,.29), lashes*.9);
  alb = mix(alb, alb*vec3(.86,.85,.86), lidUp*.6);
  alb *= mix(vec3(1.), vec3(.95,.92,.985), lidLow*.8);
  if(mouth) alb = mix(vec3(.30,.085,.075), vec3(.44,.165,.155), vLip.x)*tone;
  if(socket) alb = vec3(.40,.15,.13)*tone;

  // small shape of the surface: from the photos (fine and soft), pores as a tiling pattern
  vec4 rel = texture2D(uRelief, vU);
  vec2 fine = rel.xy*2. - 1., soft = textureLod(uRelief, vU, log2(size/512.) + .5).xy*2. - 1., ps = vU*uPoreN;
  vec3 pore = texture2D(uPore, ps).xyz*2. - 1.;
  float graze = mix(.28, 1., smoothstep(.05, .75, ndg)), near = 1. - smoothstep(.5, 1., fwidth(ps.x)*64.);
  float pores = near*uSkinA.w*(1. - lip)*(1. - rim)*(1. - paint);
  if(mouth || socket){ fine = soft = vec2(0.); pores = 0.; }
  vec2 mic = pore.xy*.24*pores*graze;
  float calm = 1. - .45*max(uSkinA.x - .5, 0.);
  vec2 slope = fine*graze*calm*(1. + uSkinB.z)*mix(1., mix(1.35, .85, low), lip), wideSlope = soft*calm*(1. + uSkinB.z);
  if(uSurf == 1){ slope = soft*.8; wideSlope = slope; mic = vec2(0.); }
  if(uSurf == 2){ slope = wideSlope = mic = vec2(0.); }
  vec3 T = normalize(vT.xyz - gN*dot(gN, vT.xyz) + 1e-5), B = cross(gN, T)*vT.w;
  vec3 N = normalize(T*(slope.x*.85 + mic.x) + B*(slope.y*.85 + mic.y) + gN);          // for light
  vec3 Nd = normalize(T*wideSlope.x + B*wideSlope.y + gN);                             // for light that spreads inside
  vec3 Ns = normalize(T*(slope.x*1.25 + mic.x*1.3) + B*(slope.y*1.25 + mic.y*1.3) + gN);// for shine
  vec3 Nr = normalize(mix(Nd, gN, .6)), Nb = normalize(mix(Nd, N, .5));
  float ndv = clamp(dot(N, V), .001, 1.);

  // roughness: measured map, slider, lips, wet edges; what the pixel cannot resolve makes it rougher
  float rough = mouth || socket ? .40 : clamp(rel.b*.85 + .12, .30, .95), oily = 1. - smoothstep(.40, .70, rel.b);
  rough = clamp(rough*pow(uSkinA.x > .5 ? .68 : .52, uSkinA.x - .5)*.86, .14, 1.);
  rough = mix(rough, mix(.50, mix(.45, .29, low), smoothstep(.05, .45, 1. - vLip.y)), lip);      // drier at the border, moist inside
  rough = mix(mix(rough, .36, rim*.7), .8, paint);
  vec3 dn = max(abs(dFdx(Ns)), abs(dFdy(Ns)));
  rough = sqrt(min(1., rough*rough + min(.12, dot(dn, dn)*.55)));

  // how open the place lies: baked (mouth shut and open) and seen on the screen
  float ssao = mix(1., texture2D(uSSAO, gl_FragCoord.xy/uRes).r, uAOK), bake = mix(vAO.x, vAO.y, uOpen);
  if(skin) bake = mix(bake, .13 + .87*pow(max(bake, .02), 1.45), ear);
  float eyeK = max(lidUp, lidLow)*(skin ? 1. : .5);
  bake = mix(bake, pow(max(bake, .02), .55), eyeK);
  if(lip > 0.) bake = mix(bake, max(bake, .55), lip*low*saturate(uOpen*1.4)*smoothstep(-.2, .5, gN.y));
  float ao = pow(bake, 1.05)*sqrt(ssao), cav = skin ? mix(smoothstep(.04, .36, bake), 1., max(.75*ear, float(mouth || socket))) : 1.;
  vec3 white = saturate(alb), a2 = 2.0404*white - .3324, b2 = -4.7951*white + .6417, c2 = 2.7552*white + .6903;
  vec3 aoC = skin ? max(vec3(ao), pow(vec3(ao), vec3(1.,.93,.92))) : vec3(ao);  // light that bounces from skin to skin fills the hollows
  if(skin) aoC = mix(aoC, max(aoC, ((ao*a2 + b2)*ao + c2)*ao), cav*uSkinB.w);
  if(skin && ear > .01) alb *= mix(vec3(1.), mix(vec3(1.30,.72,.75), vec3(1.16,.94,.97), smoothstep(.05, .55, bake)), ear*.8);
  if(socket) aoC = max(aoC, vec3(.42));                                               // corner of the eye beside the ball: pink, not black
  if(uSurf == 1) alb = CLAY;
  if(uSurf == 2) alb = NIGHT;

  // lamps
  vec3 dif = vec3(0.), spc = vec3(0.), fuzz = vec3(0.), F0 = vec3(skin ? .028 : .035);
  float front = smoothstep(4.5, 6.5, vP.z), edge = skin ? pow(1. - saturate(dot(Nd, V)), 3.5)*.085*(1. - lip) : 0.;
  float sideNose = skin ? smoothstep(6.4, 7.6, vH.z)*(1. - smoothstep(2., 3., abs(vH.x)))*(1. - smoothstep(4.6, 5.6, vH.y))*(1. - lip) : 0.;
  float gloss = skin ? mix(mix(.35, 1.2, oily)*mix(.45, 1.45, saturate(uSkinA.x)), 1., max(lip, rim)) : .6;
  if(uSurf == 2) gloss = .25;
  for(int i=0; i<NL; i++){
    vec3 L = uLDir[i], w = skin ? under(Nr, Nd, Nb, L, curv) : vec3(max(dot(Nd, L), 0.));
    float nl = dot(N, L), fk = edge*saturate(dot(gN, L)*.6 + .4), s = 1.;
    vec3 power = (w + fk)*uLCol[i];
    if(i < 2){
      s = 0.;
      if(nl > 0. || power.r + power.g + power.b > .0008) s = shadowOf(i, vP, gN, phi);
      // the brow's shadow ends softly on the lid
      if(eyeK > .01) s = mix(s, max(s, shadowOf(i, vP + L*2.4 + vec3(0.,0.,1.7), gN, phi)), eyeK*uEyeSoft);
      vec2 q = fract(floor(gl_FragCoord.xy)*.5)*2. - .5;                              // mean of four neighbours: no dots in soft edges
      s = saturate(s - q.x*dFdx(s));
      s = saturate(s - q.y*dFdy(s));
      if(i == 1) s *= mix(1., smoothstep(.12, .55, dot(gN, L)), front)*(1. - .94*sideNose);  // the light from behind only grazes the face
    } else s = bake;
    vec3 ss = skin ? mix(vec3(s), pow(vec3(s), mix(vec3(1.), vec3(.84,.94,.93), cav)), .8) : vec3(s);     // edge of a shadow: a little red
    float mao = mix(1., ao, mix(.55, .92, ear));
    dif += uLCol[i]*w*ss*mao;
    if(skin && i < 2 && ear > .05) dif += uLCol[i]*through((occlOf(i, vP - gN*.09) + .07)*.62)*saturate(.35 - dot(gN, L))*1.5*mao*ear;
    if(nl > 0.){
      vec3 H = normalize(L + V);
      float nh = saturate(dot(Ns, H)), F = F0.x + (1. - F0.x)*pow(1. - saturate(dot(V, H)), 5.);
      float D = mix(lobe(min(1., rough*1.45), uLSize[i], nl, ndv, nh), lobe(rough*.78, uLSize[i], nl, ndv, nh), .72);
      spc += uLCol[i]*3.14159*nl*s*F*D*mix(1., ao, .7)*(i == 1 ? mix(.25, 1., smoothstep(.05, .45, ndv))*(skin ? .35 : 1.) : 1.)*gloss;
    }
    if(lip > .01 && skin){  // film of moisture on the red of the lips: small broken glints
      float inner = 1. - vLip.y;
      vec3 Nl = normalize(mix(gN, N, .55) + vec3(0.,.55,0.)*low*smoothstep(.22, .62, inner));
      float n2 = max(dot(Nl, L), 0.), wet = lip*mix(.08, 1., low)*smoothstep(.10, .32, inner)*uSkinA.x*smoothstep(.05, .45, ndv);
      spc += uLCol[i]*3.14159*n2*s*.06*lobe(.148, uLSize[i]*.117, n2, clamp(dot(Nl, V), .001, 1.), saturate(dot(Nl, normalize(L + V))))*wet;
    }
    if(skin) fuzz += uLCol[i]*fk*s;
  }

  // light from all sides, and the room mirrored in the skin
  vec3 amb = shIrr3(skin ? Nr : Nd, Nd, skin ? Nb : Nd)*aoC;
  dif += amb;
  if(skin) fuzz += amb*pow(1. - ndv, 4.)*.05;
  vec3 R = reflect(-V, Ns);
  float so = saturate(pow(ndv + ao, exp2(-16.*rough - 1.)) - 1. + ao)*mix(1., bake, .5);
  vec3 er = mix(envAt(R, min(1., rough*1.1)), envAt(R, rough*.65), .7)*mix(1., smoothstep(-.35, .35, R.z), front*.8);
  spc += er*envBrdf(F0, rough, ndv)*so*(skin ? .5*gloss : .6);
  float neck = (1. - smoothstep(-8., -5., vP.y))*(1. - smoothstep(3.5, 6., vP.z));
  spc *= (1. - .6*neck)*(1. - .85*lashes);
  if(skin){
    float deep = mix(.22, 1., cav);                                                   // nostrils: soft dark red-brown inside
    dif *= deep;
    spc *= deep*deep;
    fuzz *= deep;
    dif += (1. - cav)*vec3(.020,.010,.009)*(.4 + shIrr(vec3(0.,0.,1.)));
    if(mouth){
      dif *= mix(.25, 1., smoothstep(3., 8.5, vP.z));
      spc *= .35;
    }
    if(socket) spc *= .3;
  }
  vec3 col = alb*dif;
  if(skin && uCam < .5){                                                              // the film curve makes dark skin too colourful
    float k = (1. - smoothstep(.55, 2.1, dot(dif, LUM)))*(1. - .7*lip)*(1. - .6*ear)*cav, l = max(dot(col, LUM), 1e-5);
    vec3 q = pow(max(col/l, 1e-3), vec3(1. - .21*k));
    col = q*l/dot(q, LUM);
  }
  col += fuzz*mix(vec3(1.,.86,.76), alb/max(.05, max(alb.r, alb.g)), .5) + spc;
  gl_FragColor = vec4(studioTone(col), 1.);
}`;

/** material of one of the two halves of the skin */
export function makeSkin(U, pack, tile, shared) {
  const tex = (k, d) => ({ value: pack.tex(`${tile}_${k}`) || d }), relief = pack.tex(tile + '_relief');
  const grey = flat(188, 142, 122, true), smoothSkin = flat(128, 128, 143), none = flat(0, 0, 0);
  if (relief) relief.generateMipmaps = true;
  return new THREE.ShaderMaterial({
    vertexShader: VERT, fragmentShader: FRAG, side: tile === 'head' ? THREE.DoubleSide : THREE.FrontSide,
    uniforms: { ...U, ...shared, uMap: tex('albedo', grey), uRelief: tex('relief', smoothSkin), uScalp: tex('scalp', none),
      uFace: { value: tile === 'face' ? 1 : 0 }, uPoreN: { value: tile === 'face' ? 9 : 11 } },
  });
}

/** depth only, for shadows and for the soft shade in corners; `posed` parts turn with the neck */
export function makeDepth(U, posed) {
  const vert = posed ? `${POSE} void main(){
    float w = neckW(position); gl_Position = projectionMatrix*viewMatrix*vec4(poseP(position, poseQ(w), w), 1.); }`
    : 'void main(){ gl_Position = projectionMatrix*modelViewMatrix*vec4(position, 1.); }';
  return new THREE.ShaderMaterial({ vertexShader: vert, fragmentShader: 'void main(){ gl_FragColor = vec4(1.); }', side: THREE.DoubleSide,
    uniforms: posed ? { uHeadQ: U.uHeadQ, uPivot: U.uPivot, uHeadT: U.uHeadT, uNeck: U.uNeck, uBreath: U.uBreath } : {} });
}

/** table for under(): x = angle to the lamp, y = how strongly the surface is bent (1/mm, 0 to .35). Sum of six blurs of skin (d'Eon) */
export function sssTable() {
  const W = 128, H = 32, half = THREE.DataUtils.toHalfFloat, d = new Uint16Array(W * H * 4);
  const layers = [[.0064, .233, .455, .649], [.0484, .1, .336, .344], [.187, .118, .198, 0], [.567, .113, .007, .007],
    [1.99, .358, .004, 0], [7.41, .078, 0, 0]];
  for (let y = 0; y < H; y++) {
    const r = 1 / Math.max(.004, (y + .5) / H * .35), rays = [], sum = [0, 0, 0];
    for (let i = 0; i < 90; i++) {
      const a = (2 * (i + .5) / 90 - 1), u = Math.sign(a) * Math.abs(a) ** 2.2 * Math.PI, way = 2 * r * Math.sin(u / 2), w = [0, 0, 0];
      for (const [v, ...rgb] of layers) rgb.forEach((k, c) => { w[c] += k * Math.exp(-way * way / (2 * v)) / (2 * Math.PI * v)
        * Math.abs(a) ** 1.2; });
      w.forEach((k, c) => { sum[c] += k; });
      rays.push([u, w]);
    }
    for (let x = 0; x < W; x++) {
      const th = Math.acos((x + .5) / W * 2 - 1), k = (y * W + x) * 4;
      for (let c = 0; c < 3; c++) d[k + c] = half(rays.reduce((s, [u, w]) => s + Math.max(0, Math.cos(th + u)) * w[c], 0) / sum[c]);
      d[k + 3] = half(1);
    }
  }
  const t = new THREE.DataTexture(d, W, H, THREE.RGBAFormat, THREE.HalfFloatType);
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  return t;
}

/** tiling pattern of pores: an irregular net of cells with a small pit in each */
export function poreTexture() {
  const n = 512, cells = 30, h = new Float32Array(n * n), pts = [], px = new Uint8Array(n * n * 4);
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let j = 0; j < cells; j++) for (let i = 0; i < cells; i++) pts.push([(i + rnd()) / cells * n, (j + rnd()) / cells * n, .5 + rnd()]);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const ci = x * cells / n | 0, cj = y * cells / n | 0;
    let d1 = 1e9, d2 = 1e9, deep = 1;
    for (let b = -1; b < 2; b++) for (let a = -1; a < 2; a++) {
      const p = pts[(cj + b + cells) % cells * cells + (ci + a + cells) % cells];
      let dx = Math.abs(p[0] - x), dy = Math.abs(p[1] - y);
      dx = Math.min(dx, n - dx);
      dy = Math.min(dy, n - dy);
      const d = Math.hypot(dx, dy * 1.15);
      if (d < d1) [d2, d1, deep] = [d1, d, p[2]];
      else if (d < d2) d2 = d;
    }
    h[y * n + x] = Math.min(1, (d2 - d1) / 7) * .55 - Math.exp(-d1 * d1 / 7) * .8 * deep;
  }
  const g = (x, y) => h[(y + n) % n * n + (x + n) % n];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const nx = (g(x - 1, y) - g(x + 1, y)) * .9, ny = (g(x, y + 1) - g(x, y - 1)) * .9, l = Math.hypot(nx, ny, 1);
    px.set([(nx / l * .5 + .5) * 255, (ny / l * .5 + .5) * 255, (1 / l * .5 + .5) * 255, 255], (y * n + x) * 4);
  }
  const t = new THREE.DataTexture(px, n, n);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.anisotropy = 8;
  t.needsUpdate = true;
  return t;
}
