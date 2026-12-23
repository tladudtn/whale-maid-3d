import * as THREE from 'three';

// 만화풍 재질: 두 단계 명암(경계 부드러움 조절) + 가장자리 빛 + 접히는 곳 그늘(_SHADE.x)
export const LIGHT = { value: new THREE.Vector3(-0.42, 0.62, 0.66).normalize() };
export const APART = { value: 0 };                             // 0 다 입은 상태의 그늘, 1 파츠 단독 그늘
export const SHEET = { value: 0 };                             // 1 삼면도 자세의 그늘 (밑단이 꼬리에 걸리는 자리가 다름)
// 뼈: 정점마다 뼈 4개의 행렬을 섞음. box: 양자화된 좌표를 원래 크기로 (xyz 중심, w 반폭). 뼈가 없는 모델이면 on = 0
export const BONES = { tex: { value: null }, box: { value: new THREE.Vector4(0, 0, 0, 1) } };
export const skinPars = `
      attribute vec4 skinIndex, skinWeight; uniform highp sampler2D bones; uniform vec4 box;
      mat4 boneAt(float f){ int k = int(f + 0.5); vec4 a = texelFetch(bones, ivec2(0, k), 0), b = texelFetch(bones, ivec2(1, k), 0), c = texelFetch(bones, ivec2(2, k), 0);
        return mat4(a.x, b.x, c.x, 0.0, a.y, b.y, c.y, 0.0, a.z, b.z, c.z, 0.0, a.w, b.w, c.w, 1.0); }`;
export const skinCode = `
        #ifdef RIG
          mat4 sk = skinWeight.x * boneAt(skinIndex.x) + skinWeight.y * boneAt(skinIndex.y) + skinWeight.z * boneAt(skinIndex.z) + skinWeight.w * boneAt(skinIndex.w);
          transformed = (sk * vec4(transformed * box.w + box.xyz, 1.0)).xyz;
        #endif
        vec4 e = modelViewMatrix * vec4(transformed, 1.0);`;
const skinNormal = `
        #ifdef RIG
          objectNormal = mat3(sk) * objectNormal;
        #endif`;
const rigged = (m) => { if (BONES.tex.value) { m.defines = { ...m.defines, RIG: '' }; m.uniforms.bones = BONES.tex; m.uniforms.box = BONES.box; } return m; };
export const OUT = { px: { value: 1.25 }, res: { value: new THREE.Vector2(1, 1) }, on: { value: 1 }, dpr: { value: 1 } };
const srgb = (h) => new THREE.Color(h);

// 정점 색은 작은 그림에 담아 두고 정점 번호로 읽음. three.js 의 color 속성을 쓰면 셰이더의 다른 이름과 겹칠 수 있는데,
// 일부 휴대폰 드라이버는 그런 셰이더를 거부해서 면이 통째로 사라짐
// attr: COLOR_0 (선형, 16비트) 또는 _TONE (이미 sRGB 8비트로 바꿔 둔 같은 값)
export function toneOf(attr) {
  const n = attr.count, W = 256, H = Math.ceil(n / W), d = new Uint8Array(W * H * 4).fill(255);
  if (attr.array instanceof Uint8Array) d.set(attr.array);
  else for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) { const v = attr.getComponent(i, k); d[i * 4 + k] = Math.round(255 * (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055)); }
  const t = new THREE.DataTexture(d, W, H); t.needsUpdate = true; return t;
}
const tonePars = `
      #ifdef TONE
        uniform highp sampler2D tones;
        vec3 toneAt(int i){ int y = i / 256; vec3 c = texelFetch(tones, ivec2(i - y * 256, y), 0).rgb; return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c)); }
      #endif`;

// tones: 정점 색 그림 (없으면 재질 색만)
export function toon(src, tones = null) {
  const u = src.userData || {};
  const m = new THREE.ShaderMaterial({
    name: src.name, side: src.side, defines: {},
    uniforms: {
      map: { value: src.map }, apart: APART, sheet: SHEET, tint: { value: src.color.clone() }, light: LIGHT, tones: { value: tones },
      shade: { value: srgb(u.shade || '#c9bfd8') },            // 그늘에서 곱해지는 색
      edge: { value: u.edge ?? 0.08 }, soft: { value: u.soft ?? 0.05 },
      aoK: { value: u.ao ?? 1 }, aoE: { value: u.aoE ?? 0.42 }, aoS: { value: u.aoS ?? 0.14 }, rim: { value: srgb(u.rim || '#000000') }, rimP: { value: u.rimP ?? 0.62 },
      flatK: { value: u.flat ? 1 : 0 }, spec: { value: srgb(u.spec || '#000000') }, specP: { value: u.specP ?? 0.93 }, opacity: { value: 1 },
    },
    vertexShader: `
      attribute vec4 _shade; uniform float apart, sheet;
      ${skinPars}${tonePars}
      varying vec3 vN; varying vec3 vE; varying vec2 vU; varying vec3 vC; varying float vA;
      #include <common>
      #include <morphtarget_pars_vertex>
      void main(){
        #include <beginnormal_vertex>
        #include <begin_vertex>
        #include <morphtarget_vertex>
        vU = uv;
        vC = vec3(1.0);
        #ifdef TONE
          vC = toneAt(gl_VertexID);
        #endif
        vA = mix(mix(_shade.x, _shade.w, sheet), _shade.z, apart);
        ${skinCode}${skinNormal}
        vN = normalMatrix * objectNormal; vE = -e.xyz;
        gl_Position = projectionMatrix * e;
      }`,
    fragmentShader: `
      uniform sampler2D map; uniform vec3 tint, light, shade, rim, spec; uniform float edge, soft, aoK, aoE, aoS, rimP, flatK, specP, opacity;
      varying vec3 vN; varying vec3 vE; varying vec2 vU; varying vec3 vC; varying float vA;
      #include <common>
      void main(){
        vec3 base = tint * vC;
        #ifdef USE_MAP
          vec4 t = texture2D(map, vU); base *= t.rgb;
        #endif
        vec3 n = normalize(vN); if (!gl_FrontFacing) n = -n;
        vec3 v = isOrthographic ? vec3(0.0, 0.0, 1.0) : normalize(vE);
        float d = dot(n, light) * 0.5 + 0.5;
        float k = smoothstep(edge - soft, edge + soft, d) * mix(1.0, smoothstep(aoE - aoS, aoE + aoS, vA), aoK);
        vec3 c = mix(base * shade, base, max(k, flatK));
        float f = 1.0 - max(dot(n, v), 0.0);
        c += rim * smoothstep(rimP, rimP + 0.12, f) * smoothstep(0.35, 0.7, d) * (1.0 - flatK);
        c += spec * smoothstep(specP, specP + 0.012, dot(n, normalize(light + v)));
        gl_FragColor = vec4(c, opacity);
        #include <colorspace_fragment>
      }`,
  });
  if (src.map) m.defines.USE_MAP = '';
  if (tones) m.defines.TONE = '';
  return rigged(m);
}

// 외곽선: 법선 방향으로 부풀린 뒷면. 화면에서 거의 같은 굵기, 가까이 보면 조금 굵게
export function outline(src) {
  const u = src.userData || {};
  return rigged(new THREE.ShaderMaterial({
    name: 'outline', side: THREE.BackSide, polygonOffset: true, polygonOffsetFactor: 1.5, polygonOffsetUnits: 2,
    uniforms: { line: { value: srgb(u.line || '#1b1d3a') }, px: OUT.px, res: OUT.res, w: { value: u.lineW ?? 1 }, z: { value: u.lineZ ?? 0 } },
    vertexShader: `
      attribute vec4 _shade; uniform float px, w, z; uniform vec2 res; varying vec3 vN, vE;
      ${skinPars}
      #include <common>
      #include <morphtarget_pars_vertex>
      void main(){
        #include <beginnormal_vertex>
        #include <begin_vertex>
        #include <morphtarget_vertex>
        ${skinCode}${skinNormal}
        vec3 n = normalize(normalMatrix * objectNormal); vN = n; vE = isPerspectiveMatrix(projectionMatrix) ? -e.xyz : vec3(0.0, 0.0, 1.0);
        vec4 p = projectionMatrix * e;
        // 1px 에 해당하는 눈 공간 길이
        float s = 2.0 * p.w / (projectionMatrix[1][1] * res.y);
        e.xyz += n * s * px * w * _shade.y;
        e.z -= z;
        gl_Position = projectionMatrix * e;
      }`,
    // 크게 흔들려 뒤집힌 면(법선이 보는 쪽)에서는 선이 면을 덮지 않게 버림
    fragmentShader: `uniform vec3 line; varying vec3 vN, vE; void main(){ if (dot(normalize(vN), normalize(vE)) > 0.4) discard; gl_FragColor = vec4(line, 1.0); 
      #include <colorspace_fragment>
    }`,
  }));
}

// 와이어프레임 선: 사각형을 나눈 대각선은 빼고 이음. 모델링한 면의 흐름이 그대로 보임
export function wireGeometry(g) {
  const ix = g.index.array, P = g.attributes.position, n = ix.length / 3, skip = new Uint8Array(n * 3), pt = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()], rest = [];
  for (let t = 0; t < n; t++) {                              // 사각형에서 나온 삼각형 둘은 잇달아 놓여 있음: (a, b, c), (a, c, d)
    const a = t * 3, b = a + 3;
    if (t + 1 < n && ix[a] === ix[b] && ix[a + 2] === ix[b + 1]) { skip[a + 2] = 1; skip[b] = 1; t++; } else rest.push(t);
  }
  const far = new Map(), key = (i, j) => (i < j ? i * 4194304 + j : j * 4194304 + i);
  for (const t of rest) {                                    // 나머지(다듬거나 합친 면): 이웃한 두 삼각형에서 모두 가장 긴 변이면 대각선으로 봄
    for (let k = 0; k < 3; k++) pt[k].fromBufferAttribute(P, ix[t * 3 + k]);
    const l = [0, 1, 2].map((k) => pt[k].distanceToSquared(pt[(k + 1) % 3])), m = l.indexOf(Math.max(...l)), e = key(ix[t * 3 + m], ix[t * 3 + (m + 1) % 3]);
    if (far.has(e)) { skip[t * 3 + m] = 1; skip[far.get(e)] = 1; } else far.set(e, t * 3 + m);
  }
  const seen = new Set(), out = [];
  for (let i = 0; i < ix.length; i++) if (!skip[i]) { const j = i % 3 === 2 ? i - 2 : i + 1, e = key(ix[i], ix[j]); if (!seen.has(e)) { seen.add(e); out.push(ix[i], ix[j]); } }
  const r = new THREE.BufferGeometry(); r.attributes = g.attributes; r.morphAttributes = g.morphAttributes; r.morphTargetsRelative = g.morphTargetsRelative; r.setIndex(out); return r;
}

export function wire() {
  return rigged(new THREE.ShaderMaterial({ transparent: true, depthWrite: false,
    vertexShader: `#include <common>
      #include <morphtarget_pars_vertex>
      ${skinPars}
      void main(){
        #include <begin_vertex>
        #include <morphtarget_vertex>
        ${skinCode} e.xyz *= 0.9992; gl_Position = projectionMatrix * e; }`,
    fragmentShader: 'void main(){ gl_FragColor = vec4(0.10, 0.13, 0.30, 0.42); }' }));
}
