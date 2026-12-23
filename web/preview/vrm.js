import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
const r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); document.body.append(r.domElement);
const scene = new THREE.Scene(); scene.background = new THREE.Color(0xffffff);
const dl = new THREE.DirectionalLight(0xffffff, Math.PI); dl.position.set(-.42, .62, .66); scene.add(dl);
let vrm;
window.boot = async () => {
  const l = new GLTFLoader(); l.register((p) => new VRMLoaderPlugin(p));
  const g = await l.loadAsync('/whale_maid.vrm'); vrm = g.userData.vrm; VRMUtils.rotateVRM0(vrm); scene.add(vrm.scene); window.vrm = vrm;
  vrm.scene.traverse((o) => { o.frustumCulled = false; });
  for (let i = 0; i < 60; i++) vrm.update(1 / 60);
  return { meta: [vrm.meta.title, vrm.meta.licenseName, vrm.meta.metaVersion], human: Object.keys(vrm.humanoid.humanBones).length, expr: vrm.expressionManager.expressions.map((e) => e.expressionName), joints: vrm.springBoneManager.joints.size, colliders: vrm.springBoneManager.colliders.length, look: vrm.lookAt?.applier?.constructor.name };
};
window.pose = (p) => { for (const [k, [x, y, z]] of Object.entries(p)) vrm.humanoid.getNormalizedBoneNode(k).rotation.set(x, y, z); };
window.face = (f) => { vrm.expressionManager.resetValues?.(); for (const e of vrm.expressionManager.expressions) vrm.expressionManager.setValue(e.expressionName, f[e.expressionName] ?? 0); };
window.step = (sec, fn) => { const n = Math.round(sec * 60); for (let i = 0; i < n; i++) vrm.update(1 / 60); };
window.look = (yaw, pitch) => { vrm.lookAt.autoUpdate = false; vrm.lookAt.yaw = yaw; vrm.lookAt.pitch = pitch; };
window.shot = ({ dir = [0, 0, 1], center = [0, .6, 0], height = 1.38, w = 600, h = 760 }) => {
  r.setSize(w, h, false); const f = 14, c = new THREE.Vector3(...center), d = new THREE.Vector3(...dir).normalize();
  const cam = new THREE.PerspectiveCamera(f, w / h, .1, 100); cam.position.copy(c).addScaledVector(d, height / 2 / Math.tan(f * Math.PI / 360)); cam.lookAt(c); r.render(scene, cam); return r.domElement.toDataURL('image/png');
};
// 흔들림까지 계산하면서 뼈 행렬을 모음 (파일 좌표 기준: 기본 자세 -> 지금)
window.motion = (clip, n) => {
  const root = vrm.scene, H = vrm.humanoid, bones = {}, out = [], y0 = root.rotation.y, N = (k) => H.getNormalizedBoneNode(k).rotation;
  root.traverse((o) => { if (o.isSkinnedMesh) o.skeleton.bones.forEach((b, j) => { bones[b.name] = [b, o.skeleton.boneInverses[j]]; }); });
  H.resetNormalizedPose(); N('leftUpperArm').z = 1.2; N('rightUpperArm').z = -1.2; vrm.update(1 / 60); vrm.springBoneManager.reset(); for (let i = 0; i < 40; i++) vrm.update(1 / 60);
  for (let i = 0; i < n; i++) {
    const t = i / 60, s = Math.sin(t * 7);
    if (clip === 'twist') { N('hips').y = 0.55 * s; N('spine').x = 0.25 * Math.sin(t * 5); }
    if (clip === 'legs') { N('leftUpperLeg').x = -1.0 * Math.max(0, s); N('rightUpperLeg').x = -1.0 * Math.max(0, -s); N('leftLowerLeg').x = 0.9 * Math.max(0, s); N('rightLowerLeg').x = 0.9 * Math.max(0, -s); }
    if (clip === 'bow') { N('hips').x = 0.45 * Math.max(0, Math.sin(t * 3)); N('spine').x = 0.35 * Math.max(0, Math.sin(t * 3)); }
    if (clip === 'spin') { const k = Math.min(1, (t % 1.5) / 1.0); root.rotation.y = y0 + 2 * Math.PI * k * k * (3 - 2 * k); }
    vrm.update(1 / 60); if (i % 3) continue;
    root.updateMatrixWorld(true); const inv = root.matrixWorld.clone().invert(), r = {};
    for (const [k, [b, ib]] of Object.entries(bones)) r[k] = inv.clone().multiply(b.matrixWorld).multiply(ib).elements.slice();
    out.push(r);
  }
  root.rotation.y = y0; H.resetNormalizedPose(); return out;
};
window.ready = true;
