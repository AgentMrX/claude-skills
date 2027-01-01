// Shader text that several materials share. Everything is in linear light, cm and world directions (+x = the person's left).

// The head turns on the neck: full turn above uNeck.y, none below uNeck.x. Skin and hair use this; eyes, teeth and glasses turn as one
// piece.
export const POSE = /* glsl */`
uniform vec4 uHeadQ;
uniform vec3 uPivot, uHeadT;
uniform vec2 uNeck;
uniform float uBreath;
vec3 qrot(vec4 q, vec3 v){ return v + 2.*cross(q.xyz, cross(q.xyz, v) + q.w*v); }
float neckW(vec3 p){ return smoothstep(uNeck.x, uNeck.y, p.y + .24*p.z); }
vec4 poseQ(float w){ return normalize(mix(vec4(0.,0.,0.,1.), uHeadQ, w)); }
vec3 poseP(vec3 p, vec4 q, float w){ p = qrot(q, p - uPivot) + uPivot + uHeadT*w; p.y += uBreath; return p; }
`;

export const HASH = /* glsl */`
#define saturate(x) clamp(x, 0., 1.)
const vec3 LUM = vec3(.2126, .7152, .0722);
float sq(float x){ return x*x; }
float ign(vec2 p){ return fract(52.9829189*fract(dot(p, vec2(.06711056,.00583715)))); }
vec2 vogel(int i, int n, float phi){
  float r = sqrt((float(i) + .5)/float(n)), t = float(i)*2.399963 + phi;
  return vec2(cos(t), sin(t))*r;
}
`;

// The room as a formula: soft boxes over a graded surrounding. A rough surface sees the same boxes with wider edges.
export const ENV = /* glsl */`
#define NBOX 6
uniform vec3 uBoxN[NBOX], uBoxR[NBOX], uBoxU[NBOX], uBoxC[NBOX], uRoom[3];
vec3 envFrom(vec3 d, float rough, int first){
  vec3 c = mix(uRoom[1], d.y > 0. ? uRoom[0] : uRoom[2], smoothstep(0., 1., abs(d.y)));
  for(int i=0; i<NBOX; i++){
    float t = dot(d, uBoxN[i]);
    if(i < first || t <= .02) continue;
    vec2 q = abs(vec2(dot(d, uBoxR[i]), dot(d, uBoxU[i]))/t), q2 = q*q;
    float s = .03 + rough*1.3;
    float e = 1. - smoothstep(1. - min(s, .95), 1. + s, sqrt(sqrt(dot(q2, q2))));   // soft lights have round corners
    c += uBoxC[i]*e*(.75 + .25*exp(-dot(q, q)*1.2))/(1. + rough*1.5);
  }
  return c;
}
vec3 envAt(vec3 d, float rough){ return envFrom(d, rough, 0); }
vec3 envBrdf(vec3 F0, float rough, float ndv){                                        // Karis: how much of the room a surface mirrors
  vec4 r = rough*vec4(-1.,-.0275,-.572,.022) + vec4(1.,.0425,1.04,-.04);
  float a = min(r.x*r.x, exp2(-9.28*ndv))*r.x + r.y;
  vec2 ab = vec2(-1.04, 1.04)*a + r.zw;
  return F0*ab.x + ab.y;
}
`;

// Soft light from all sides as nine colours. Order of the basis: 1, y, z, x, xy, yz, 3zz-1, xz, xx-yy; result = light on a white surface.
export const SH = /* glsl */`
uniform vec3 uSH[9];
vec3 shIrr(vec3 n){
  vec3 c = uSH[0] + uSH[1]*n.y + uSH[2]*n.z + uSH[3]*n.x + uSH[4]*(n.x*n.y) + uSH[5]*(n.y*n.z);
  return max(vec3(0.), c + uSH[6]*(3.*n.z*n.z - 1.) + uSH[7]*(n.x*n.z) + uSH[8]*(n.x*n.x - n.y*n.y));
}
vec3 shIrr3(vec3 r, vec3 g, vec3 b){ return vec3(shIrr(r).r, shIrr(g).g, shIrr(b).b); }
`;

// Three lamps: main light, light from behind, fill. The first two throw soft shadows whose edge widens with the distance to what casts
// them.
export const LIGHTS = /* glsl */`
#define NL 3
uniform vec3 uLDir[NL], uLCol[NL];
uniform float uLSize[NL];
uniform sampler2D uShadow0, uShadow1;
uniform mat4 uShM[2];
uniform vec3 uShInfo, uShSoft;                    // texel, depth range (cm), 1/extent; softness of the two, softness slider
#ifndef SH_TAPS
#define SH_TAPS 22
#endif
#ifndef MINPEN
#define MINPEN 1.6*uShInfo.x
#endif
float shTap(sampler2D m, vec3 c){
  vec2 s = vec2(textureSize(m, 0)), f = c.xy*s - .5, i = floor(f), u = (i + .5)/s, t = 1./s;
  f -= i;
  vec4 v = step(vec4(c.z), vec4(texture2D(m, u).r, texture2D(m, u + vec2(t.x, 0.)).r, texture2D(m, u + vec2(0., t.y)).r,
    texture2D(m, u + t).r));
  return mix(mix(v.x, v.y, f.x), mix(v.z, v.w, f.x), f.y);
}
float pcss(sampler2D m, mat4 M, vec3 wp, vec3 n, vec3 L, float phi, float soft){
  vec3 c = (M*vec4(wp + n*(.05 + .10*(1. - saturate(dot(n, L)))), 1.)).xyz;
  if(any(greaterThan(abs(c.xy - .5), vec2(.495)))) return 1.;
  c.z -= .0006;
  float so = max(uShSoft.z, 0.), sr = .030*(1. + 1.4*so), zb = 0., nb = 0.;
  for(int i=0; i<14; i++){
    float d = texture2D(m, c.xy + vogel(i, 14, phi)*sr).r;
    if(d < c.z){ zb += d; nb += 1.; }
  }
  if(nb < .5) return 1.;
  zb /= nb;
  float hit = smoothstep(0., 3.5, nb)*smoothstep(.02, .32, (c.z - zb)*uShInfo.y);
  float pen = clamp((c.z - zb)*uShInfo.y*soft*uShInfo.z, MINPEN, .034*(1. + 1.7*so)), s = 0.;
  for(int i=0; i<SH_TAPS; i++){
    vec2 q = c.xy + vogel(i, SH_TAPS, phi)*pen;
    s += pen > .004 ? step(c.z, texture2D(m, q).r) : shTap(m, vec3(q, c.z));
  }
  return mix(1., s/float(SH_TAPS), hit);
}
float occl(sampler2D m, mat4 M, vec3 wp){                                           // cm of stuff between this point and the lamp
  vec3 c = (M*vec4(wp, 1.)).xyz;
  if(any(greaterThan(abs(c.xy - .5), vec2(.495)))) return 0.;
  return max(0., (c.z - texture2D(m, c.xy).r)*uShInfo.y);
}
float shadowOf(int i, vec3 wp, vec3 n, float phi){
  if(i == 0) return pcss(uShadow0, uShM[0], wp, n, uLDir[0], phi, uShSoft.x);
  if(i == 1) return pcss(uShadow1, uShM[1], wp, n, uLDir[1], phi, uShSoft.y);
  return 1.;
}
float occlOf(int i, vec3 wp){ return i == 0 ? occl(uShadow0, uShM[0], wp) : i == 1 ? occl(uShadow1, uShM[1], wp) : 0.; }
`;

// From light to screen. uCam 1 = like a phone camera (straight, then a soft shoulder), 0 = film (AgX by Troy Sobotka, as three.js has it).
export const TONE = /* glsl */`
uniform float uExpo, uCam;
uniform vec3 uLook;                               // lift, contrast, saturation
vec3 shoulder(vec3 c){ return mix(c, .6 + .4*(1. - exp(-(c - .6)/.4)), step(.6, c)); }
vec3 camTone(vec3 c){
  c = max(c*uExpo, 0.);
  c = max(mix(vec3(dot(c, LUM)), c, uLook.z), 0.);
  return shoulder(pow(max(c, 0.), vec3(uLook.y))*uLook.x);
}
vec3 agxCurve(vec3 x){
  vec3 x2 = x*x, x4 = x2*x2;
  return 15.5*x4*x2 - 40.14*x4*x + 31.96*x4 - 6.868*x2*x + .4298*x2 + .1191*x - .00232;
}
vec3 studioTone(vec3 c){
  if(uCam > .5) return camTone(c);
  const mat3 to2020 = mat3(.6274,.0691,.0164, .3293,.9195,.0880, .0433,.0113,.8956);
  const mat3 from2020 = mat3(1.6605,-.1246,-.0182, -.5876,1.1329,-.1006, -.0728,-.0083,1.1187);
  const mat3 inM = mat3(.856627,.137319,.111898, .095121,.761242,.076799, .048252,.101439,.811302);
  const mat3 outM = mat3(1.127101,-.141330,-.141330, -.110607,1.157824,-.110607, -.016494,-.016494,1.251936);
  c = inM*(to2020*max(c*uExpo, 0.));
  c = agxCurve(saturate((log2(max(c, 1e-10)) + 12.47393)/16.500));
  c = pow(max(c*uLook.x, 0.), vec3(uLook.y));
  c = mix(vec3(dot(c, LUM)), c, uLook.z);
  return saturate(from2020*pow(max(outM*c, 0.), vec3(2.2)));
}
`;

// Highlight of a rough surface (GGX) with a lamp of real size.
export const SHINE = /* glsl */`
float ggx(float a, float nh){ float d = (nh*a - nh)*nh + 1.; return a/(3.14159265*d*d); }                              // a = roughness^4
float smith(float a, float nl, float nv){ return .5/max(nl*sqrt(a + (1. - a)*nv*nv) + nv*sqrt(a + (1. - a)*nl*nl), 1e-5); }
float lobe(float rough, float size, float nl, float nv, float nh){  // size widens the spot
  float a0 = sq(sq(rough)), a = sq(sq(rough) + size*.30), n = mix(sq(sq(rough)/(sq(rough) + size*.30)), 1., .55);
  return ggx(max(a, a0), nh)*smith(max(a, a0), nl, nv)*n;
}
`;

// 0 skin, 1 clay, 2 wire
export const SURF = 'uniform int uSurf;\nconst vec3 CLAY = vec3(.47,.455,.44), NIGHT = vec3(.040,.066,.076);\n';
