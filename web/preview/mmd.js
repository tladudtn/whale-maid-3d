import * as THREE from 'three';
import { MMDLoader } from 'three/addons/loaders/MMDLoader.js';
import { MMDAnimationHelper } from 'three/addons/animation/MMDAnimationHelper.js';
import { OutlineEffect } from 'three/addons/effects/OutlineEffect.js';
await Ammo().then((l) => { window.Ammo = l; });
const r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); r.outputColorSpace = THREE.LinearSRGBColorSpace; THREE.ColorManagement.enabled = false;
document.body.append(r.domElement);
const scene = new THREE.Scene(); scene.background = new THREE.Color(0xffffff);
scene.add(new THREE.AmbientLight(0xffffff, 3)); 
const dl = new THREE.DirectionalLight(0xffffff, 0); dl.position.set(-1, 1.6, 1.6); scene.add(dl);
const fx = new OutlineEffect(r);

// MMD 기본 셰이더: 색 = saturate(확산 x 조명(154/255) + 환경) x 텍스처 x 툰(0.5 - N·L/2) + 반사
const mmdMat = (m, toon, R) => {
  const e = R.ambient, d = R.diffuse, sp = R.specular;
  const q = new THREE.ShaderMaterial({ side: m.side, uniforms: { map: { value: m.map }, toon: { value: toon }, L: { value: new THREE.Vector3(.5, 1, .5).normalize() }, base: { value: new THREE.Vector3(...[0, 1, 2].map((c) => Math.min(1, d[c] * 154 / 255 + e[c]))) }, spec: { value: new THREE.Vector3(...sp).multiplyScalar(154 / 255) }, shin: { value: Math.max(1, R.shininess || 5) } },
    vertexShader: `varying vec2 vU; varying vec3 vN, vE;
#include <common>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
void main(){ vU = uv;
#include <beginnormal_vertex>
#include <morphnormal_vertex>
#include <skinbase_vertex>
#include <skinnormal_vertex>
vN = mat3(modelMatrix) * objectNormal;
#include <begin_vertex>
#include <morphtarget_vertex>
#include <skinning_vertex>
vec4 w = modelMatrix * vec4(transformed, 1.); vE = cameraPosition - w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform sampler2D map, toon; uniform vec3 L, base, spec; uniform float shin; varying vec2 vU; varying vec3 vN, vE;
void main(){ vec3 n = normalize(vN); float l = dot(n, L); vec3 c = base * texture2D(map, vU).rgb * texture2D(toon, vec2(.5, .5 - .5 * l)).rgb;
c += spec * pow(max(0., dot(n, normalize(normalize(vE) + L))), shin); gl_FragColor = vec4(c, 1.); }` });
  q.userData = m.userData; q.name = m.name; q.visible = m.visible; return q;
};
// 외곽선: 점마다 다른 굵기(엣지 배율)까지 반영
const edgeMat = (R) => new THREE.ShaderMaterial({ side: THREE.BackSide, visible: !!(R.flag & 16), uniforms: { col: { value: new THREE.Vector3(...R.edgeColor.slice(0, 3)) }, size: { value: R.edgeSize }, res: EDGE },
    vertexShader: `attribute float edge; uniform float size; uniform vec3 res; varying float vE;
#include <common>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
void main(){
#include <beginnormal_vertex>
#include <morphnormal_vertex>
#include <skinbase_vertex>
#include <skinnormal_vertex>
#include <begin_vertex>
#include <morphtarget_vertex>
#include <skinning_vertex>
vec4 p = projectionMatrix * modelViewMatrix * vec4(transformed, 1.); vec2 n = (projectionMatrix * modelViewMatrix * vec4(objectNormal, 0.)).xy * res.xy; n = length(n) > 1e-6 ? normalize(n) : vec2(0.);
p.xy += n / res.xy * 2. * size * edge * res.z * p.w; vE = edge * size; gl_Position = p; }`,
    fragmentShader: `uniform vec3 col; varying float vE; void main(){ if (vE < .02) discard; gl_FragColor = vec4(col, 1.); }` });
const EDGE = { value: new THREE.Vector3(700, 800, 2) };
let hull = null;
let helper, mesh, t = 0;
window.boot = async (vmd, physics, patch) => {
  if (mesh) { scene.remove(mesh); mesh = null; }
  const loader = new MMDLoader();
  await new Promise((ok, no) => {
    const done = (m, a) => { mesh = m; if (patch) new Function('mmd', patch)(m.geometry.userData.MMD); scene.add(m); helper = new MMDAnimationHelper({ pmxAnimation: true }); helper.add(m, { animation: a, physics, warmup: 60, unitStep: 1 / 65, maxStepNum: 8 }); ok(); };
    if (vmd) loader.loadWithAnimation('/pmx/whale_maid.pmx', vmd, (o) => done(o.mesh, o.animation), undefined, no); else loader.load('/pmx/whale_maid.pmx', (m) => done(m), undefined, no);
  });
  window.mesh = mesh; window.helper = helper;
  for (const m of mesh.material) for (const k of ['map', 'gradientMap']) if (m[k]) { while (!(m[k].image && (m[k].image.complete || m[k].image.width))) await new Promise((q) => setTimeout(q, 50)); m[k].colorSpace = ''; m[k].needsUpdate = true; }
  if (!window.oldLook) {
    const raw = await new Promise((ok, no) => loader.loadPMX('/pmx/whale_maid.pmx', ok, undefined, no)), T = {};
    for (const p of new Set(raw.materials.map((m) => raw.textures[m.toonIndex]))) { const x = await new THREE.TextureLoader().loadAsync('/pmx/' + p.replace(/\\/g, '/')); x.flipY = false; x.colorSpace = ''; x.wrapS = x.wrapT = THREE.ClampToEdgeWrapping; x.generateMipmaps = false; x.minFilter = x.magFilter = THREE.LinearFilter; T[p] = x; }
    mesh.material = mesh.material.map((m, i) => mmdMat(m, T[raw.textures[raw.materials[i].toonIndex]], raw.materials[i]));
    mesh.geometry.setAttribute('edge', new THREE.BufferAttribute(Float32Array.from(raw.vertices, (v) => v.edgeRatio), 1));
    if (hull) scene.remove(hull); hull = new THREE.SkinnedMesh(mesh.geometry, raw.materials.map(edgeMat)); hull.bindMode = 'detached'; hull.bind(mesh.skeleton, mesh.bindMatrix); hull.morphTargetInfluences = mesh.morphTargetInfluences; hull.morphTargetDictionary = mesh.morphTargetDictionary; hull.frustumCulled = false; mesh.frustumCulled = false; scene.add(hull);
  }
  return { bones: mesh.skeleton.bones.length, mats: mesh.material.length, morphs: Object.keys(mesh.morphTargetDictionary).length };
};
window.step = (sec, dt = 1 / 30) => { const n = Math.round(sec / dt); for (let i = 0; i < n; i++) helper.update(dt); t += sec; return t; };
window.shot = ({ dir = [0, 0, 1], center = [0, 10, 0], height = 23, w = 700, h = 800, outline = true }) => {
  r.setSize(w, h, false); const f = 14, c = new THREE.Vector3(...center), d = new THREE.Vector3(...dir).normalize();
  const cam = new THREE.PerspectiveCamera(f, w / h, 1, 500); cam.position.copy(c).addScaledVector(d, height / 2 / Math.tan(f * Math.PI / 360)); cam.lookAt(c);
  if (hull) { hull.visible = outline; EDGE.value.set(w, h, h / 800 * 2.0); r.render(scene, cam); } else (outline ? fx : r).render(scene, cam); return r.domElement.toDataURL('image/png');
};
window.where = (names) => names.map((n) => { const b = mesh.skeleton.bones.find((x) => x.name === n); const v = new THREE.Vector3(); b.getWorldPosition(v); return [n, ...v.toArray().map((x) => +x.toFixed(2))]; });
window.THREE = THREE; window.scene = scene; window.hullOf = () => hull;      // 사진 도구(tools/flip.py)가 몸 대신 그릴 도형을 더할 때 씀
window.ready = true;
