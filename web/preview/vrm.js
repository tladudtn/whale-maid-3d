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
// 함께 든 동작(달리기, 백덤블링 등)도 시험할 수 있게 받아 둠: { 이름: { fps, n, loop, bones, q: [장면][뼈] 쿼터니언, shift: [장면] 골반 이동(m) } }. 좌우 축은 그대로, 앞뒤와 도는 방향은 파일(-Z 를 봄)에 맞춤
window.real = {}; const qa = new THREE.Quaternion(), qb = new THREE.Quaternion();
const real = (c, t) => {
  const f = t * c.fps, i = c.loop ? Math.floor(f) % c.n : Math.min(Math.floor(f), c.n - 1), j = c.loop ? (i + 1) % c.n : Math.min(i + 1, c.n - 1), u = f - Math.floor(f), H = vrm.humanoid;
  c.bones.forEach((k, b) => { const p = c.q[i][b], q = c.q[j][b]; H.getNormalizedBoneNode(k).quaternion.copy(qa.set(-p[0], p[1], -p[2], p[3]).slerp(qb.set(-q[0], q[1], -q[2], q[3]), u)); });
  const h = H.getNormalizedBoneNode('hips'), p = c.shift[i], q = c.shift[j]; h.userData.rest ??= h.position.clone(); h.position.set(-(p[0] * (1 - u) + q[0] * u), p[1] * (1 - u) + q[1] * u, -(p[2] * (1 - u) + q[2] * u)).add(h.userData.rest);
};
// 시험 동작의 t 초 자세. VRM 0.x 는 -Z 를 봐서 x, z 축 회전의 방향이 반대라, 앞으로 숙이기·다리 앞으로 들기가 + 가 되게 부호를 맞춤
window.act = (clip, t, len) => {
  if (window.real[clip]) return real(window.real[clip], t);
  const H = vrm.humanoid, N = (k) => H.getNormalizedBoneNode(k).rotation, g = vrm.meta.metaVersion === '1' ? 1 : -1, s = Math.sin(t * 7), up = (x) => Math.max(0, x), ez = (x) => x * x * (3 - 2 * x);
  const bend = (k, a) => { N(k).x = a * g; }, leg = (q, hip, knee) => { N(q + 'UpperLeg').x = -hip * g; N(q + 'LowerLeg').x = knee * g; };
  N('leftUpperArm').z = -1.2 * g; N('rightUpperArm').z = 1.2 * g;
  if (clip === 'twist') { N('hips').y = .55 * s; bend('spine', .25 * Math.sin(t * 5)); }
  if (clip === 'legs') { leg('left', up(s), .9 * up(s)); leg('right', up(-s), .9 * up(-s)); }
  if (clip === 'bow') { const a = up(Math.sin(t * 3)); bend('hips', .35 * a); bend('spine', .35 * a); bend('chest', .15 * a); leg('left', .35 * a, 0); leg('right', .35 * a, 0); }
  if (clip === 'back') { const a = up(Math.sin(t * 3)); bend('hips', -.15 * a); bend('spine', -.25 * a); bend('head', -.25 * a); leg('left', -.15 * a, 0); leg('right', -.15 * a, 0); }
  if (clip === 'walk') { const a = Math.sin(t * 6), c = Math.cos(t * 6); leg('left', .55 * a, .15 + .7 * up(c)); leg('right', -.55 * a, .15 + .7 * up(-c)); N('hips').y = -.10 * a; N('spine').y = .14 * a; }
  if (clip === 'sit') { const e = ez(Math.min(1, t / .8, Math.max(0, (len - t) / .6))); leg('left', 1.45 * e, 1.40 * e); leg('right', 1.45 * e, 1.40 * e); bend('spine', .08 * e); }
  if (clip === 'spin') vrm.scene.rotation.y = vrm.scene.userData.y0 + 2 * Math.PI * ez(Math.min(1, t % 1.5));
};
window.begin = () => { const root = vrm.scene; root.userData.y0 ??= root.rotation.y; root.rotation.y = root.userData.y0; vrm.humanoid.resetNormalizedPose(); { const h = vrm.humanoid.getNormalizedBoneNode('hips'); if (h.userData.rest) h.position.copy(h.userData.rest); } window.act('stand', 0, 1); vrm.update(1 / 60); vrm.springBoneManager.reset(); for (let i = 0; i < 40; i++) vrm.update(1 / 60); };
// 동작을 sec 초까지 돌린 자세 (사진용). 돌고 있어도 카메라가 몸을 따라가게 돌아간 각도를 돌려줌
window.play = (clip, sec, len = 1e9) => { window.begin(); for (let i = 0; i < Math.round(sec * 60); i++) { window.act(clip, i / 60, len); vrm.update(1 / 60); } return vrm.scene.rotation.y - vrm.scene.userData.y0; };
// 흔들리는 뼈를 한 번 크게 뒤집어 놓고 sec 초 뒤에 제자리로 돌아왔는지: 끝 뼈마다 기본 자세에서 벗어난 거리(m)
// how: 숫자면 몸을 그만큼(라디안) 순간에 돌림 (모델을 읽은 뒤 돌리는 뷰어가 이렇게 됨), 글이면 뼈마다 아무 방향 (글이 같으면 늘 같은 방향)
window.kick = (how, sec, walk = 0) => {
  const root = vrm.scene, ends = [], v = new THREE.Vector3(), at = () => { root.updateMatrixWorld(true); return ends.map((o) => root.worldToLocal(o.getWorldPosition(new THREE.Vector3()))); };
  root.traverse((o) => { if (/_end(_[LR])?$/.test(o.name)) ends.push(o); }); window.begin(); vrm.springBoneManager.reset(); const rest = at(), y0 = root.userData.y0;
  if (typeof how === 'number') root.rotation.y = y0 + how;
  else { let h = 2166136261; for (const c of how) h = Math.imul(h ^ c.charCodeAt(0), 16777619); const rnd = () => { h = Math.imul(h ^ (h >>> 15), 2246822519) + 1 | 0; return (h >>> 8) / 8388608 - 1; };
    for (const j of vrm.springBoneManager.joints) { if (!j.child) continue; const a = j.bone.getWorldPosition(new THREE.Vector3()), l = j.child.getWorldPosition(new THREE.Vector3()).distanceTo(a); v.set(rnd(), rnd(), rnd()).normalize().multiplyScalar(l).add(a); j._currentTail.copy(v); j._prevTail.copy(v); } }
  for (let i = 0; i < Math.round(sec * 60); i++) vrm.update(1 / 60);
  if (walk) { for (let i = 0; i < walk * 60; i++) { window.act('walk', i / 60, walk); vrm.update(1 / 60); } vrm.humanoid.resetNormalizedPose(); window.act('stand', 0, 1); for (let i = 0; i < 120; i++) vrm.update(1 / 60); }      // 걷고 나서 다시 멈춤
  const now = at(), out = {}; ends.forEach((o, i) => { out[o.name] = now[i].distanceTo(rest[i]); }); root.rotation.y = y0; vrm.springBoneManager.reset(); return out;
};
// 흔들림까지 계산하면서 뼈 행렬을 모음 (파일 좌표 기준: 기본 자세 -> 지금)
window.motion = (clip, n, every = 3) => {
  const root = vrm.scene, bones = {}, out = [];
  root.traverse((o) => { if (o.isSkinnedMesh) o.skeleton.bones.forEach((b, j) => { bones[b.name] = [b, o.skeleton.boneInverses[j]]; }); });
  window.begin();
  for (let i = 0; i < n; i++) {
    window.act(clip, i / 60, n / 60); vrm.update(1 / 60); if (i % every) continue;
    root.updateMatrixWorld(true); const inv = root.matrixWorld.clone().invert(), r = {};
    for (const [k, [b, ib]] of Object.entries(bones)) r[k] = inv.clone().multiply(b.matrixWorld).multiply(ib).elements.slice();
    out.push(r);
  }
  root.rotation.y = root.userData.y0; vrm.humanoid.resetNormalizedPose(); return out;
};
window.ready = true;
