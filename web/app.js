import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { read } from './data.js';
import { loadModel, setMorph, plainTones, blanks, wear } from './model.js';
import { OUT, APART, SHEET, wire, wireGeometry } from './toon.js';

const $ = (id) => document.getElementById(id);
const calmUser = matchMedia('(prefers-reduced-motion: reduce)');
const renderer = new THREE.WebGLRenderer({ canvas: $('view'), antialias: true, alpha: true, stencil: true });
let ratio = Math.min(devicePixelRatio, 2);
renderer.setPixelRatio(ratio);
const scene = new THREE.Scene();
const FOV = 18;
const camera = new THREE.PerspectiveCamera(FOV, 1, 0.5, 160);

let failed = false;
const model = await read((k) => { if (!failed) $('loading').textContent = `모델을 불러오는 중 ${Math.round(k * 100)}%`; }).then((d) => loadModel(...d)).catch((e) => {
  failed = true; $('loading').textContent = '모델을 불러오지 못했습니다. 인터넷 연결을 확인하고 새로고침해 주세요.'; throw e;
});
const P = model.parts, rig = model.rig, B = rig.id;
scene.add(model.root);
// 그리기 검사: 겉면이 비는 기기에서는 단순한 셰이더로 바꾸고, 원인을 화면에 적음
const trouble = [];
renderer.debug.onShaderError = (gl, p, a, b) => { trouble.push([gl.getShaderInfoLog(a), gl.getShaderInfoLog(b), gl.getProgramInfoLog(p)].map((s) => (s || '').replace(/\0/g, '').trim()).find(Boolean) || '연결 실패'); };
let drawn = blanks(renderer, scene, model), simple = false;
if (drawn.bad.length) { simple = true; plainTones(model); drawn = blanks(renderer, scene, model); }
if (simple) {
  const gl = renderer.getContext(), x = gl.getExtension('WEBGL_debug_renderer_info'), gpu = gl.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
  $('note').textContent = (drawn.bad.length ? `이 기기에서 그려지지 않는 면이 있습니다 (${drawn.bad.length}곳).` : '이 기기에 맞춰 색을 단순하게 그렸습니다.') + ` 이 글이 보이게 캡처해 보내 주시면 고칠 수 있습니다. [${gpu}] ${(trouble[0] || '오류 기록 없음').slice(0, 180)}`;
  $('note').hidden = false;
}
const INFO = model.gltf.scene.userData;   // chin 턱 높이, headH 머리 높이, lift 구두 굽 높이, hand 손 위치, box 전체 크기, clips 움직임

// 분해 보기에서 각 파츠가 옮겨 가는 거리 (머리 하나 = 2.3)
const MOVE = {
  base: [0, 0, 0], tail: [0.7, 0.1, 0], face: [0, 1.0, 0], ears: [0, 1.05, 0], headdress: [0, 2.3, 0],
  bangC: [-5.5, 0.75, 0], bangL: [-5.05, 1.0, 0], bangR: [-5.95, 1.0, 0], sideL: [-4.75, 0.1, 0], sideR: [-6.25, 0.1, 0], ahoge: [-5.5, 1.55, 0], hairBack: [5.6, 0.7, 0],
  eyeWhite: [-2.75, 1.75, 0.6], iris: [-2.75, 1.0, 0.6], lashes: [2.75, 1.7, 0.6], brows: [2.75, 1.45, 0.6], mouth: [2.75, 1.6, 0.6],
  dress: [-5.0, -1.2, 0], apron: [5.2, -2.1, 0], chest: [2.7, -0.55, 0], skirtRibbons: [5.2, -2.55, 0], socks: [-2.0, 1.2, 0], shoes: [-2.0, 0.15, 0],
};

// 바닥 그림자
const blob = document.createElement('canvas'); blob.width = blob.height = 128;
{ const c = blob.getContext('2d'), g = c.createRadialGradient(64, 64, 8, 64, 64, 64); g.addColorStop(0, 'rgba(14,17,44,.46)'); g.addColorStop(0.55, 'rgba(14,17,44,.20)'); g.addColorStop(1, 'rgba(14,17,44,0)'); c.fillStyle = g; c.fillRect(0, 0, 128, 128); }
const shadow = new THREE.Mesh(new THREE.PlaneGeometry(4.6, 3.7), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(blob), transparent: true, depthWrite: false }));
shadow.rotation.x = -Math.PI / 2; shadow.renderOrder = -5;
scene.add(shadow);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true; controls.dampingFactor = 0.09;
controls.autoRotateSpeed = 2.4; controls.minDistance = 3; controls.maxDistance = 90;

// --- 시점 --- 정면·측면·후면은 원본 그림처럼 눈높이에서 수평으로 보고 화면만 아래로 옮김 (level)
const BOX = new THREE.Box3(new THREE.Vector3(...INFO.box[0]), new THREE.Vector3(...INFO.box[1]));
const C = BOX.getCenter(new THREE.Vector3()), S = BOX.getSize(new THREE.Vector3());
const EYE_Y = 6.95, FACE = [0, INFO.chin + 0.69, 0.35], wide = 2 * Math.max(BOX.max.x, -BOX.min.x) * 1.04;
const VIEWS = {
  front: { dir: [0, 0, 1], target: [0, C.y, 0], size: [wide, S.y * 1.07], level: true },
  side: { dir: [1, 0, 0], target: [0, C.y, C.z], size: [S.z * 1.08, S.y * 1.07], level: true },
  back: { dir: [0, 0, -1], target: [0, C.y, 0], size: [wide, S.y * 1.07], level: true },
  three: { dir: [0.52, 0.08, 0.85], target: [0.15, C.y, -0.1], size: [6.0, S.y * 1.06] },
  face: { dir: [0.24, 0.03, 0.97], target: FACE, size: [2.7, 2.5], follow: 'head' },
  hand: { dir: [0.92, 0.12, 0.5], target: INFO.hand, size: [1.05, 1.05], follow: 'hand.L' },
  foot: { dir: [0.5, 0.42, 0.9], target: [0, 0.55, 0.2], size: [2.5, 2.1], near: true },
  explode: { dir: [0.05, 0.03, 1], target: [0, 5.0, 0], size: [15.8, 12.4], near: true },
};
const roomOf = () => Math.max(0, $('head').value / 100 - 1) * 3.0;      // 머리를 키우면 필요한 여유
let view = 'front', shift = 0;                               // shift: 화면을 아래로 옮기는 양 (실제 길이)
const fitDistance = (name, extra = roomOf()) => {
  const { size } = VIEWS[name], t = Math.tan(THREE.MathUtils.degToRad(FOV / 2));
  return Math.max((size[1] + (VIEWS[name].follow || VIEWS[name].near ? 0 : extra)) / (2 * t), size[0] / (2 * t * camera.aspect)) + (VIEWS[name].follow || name === 'foot' ? 0.6 : 1);
};
let fly = null;
const followAt = new THREE.Vector3();
function setView(name, instant = false) {
  view = name;
  const v = VIEWS[name], to = new THREE.Vector3(...v.dir).normalize().multiplyScalar(fitDistance(name));
  const more = v.follow || v.near ? 0 : roomOf() / 2, tgt = new THREE.Vector3(...v.target), sh = v.level ? EYE_Y - C.y - more : 0;
  if (!v.level) tgt.y += more;
  if (v.level) tgt.y = EYE_Y;
  if (v.follow) tgt.add(rig.X[B[v.follow]]).sub(rig.h[B[v.follow]]);
  if (instant || calmUser.matches) { fly = null; shift = sh; controls.target.copy(tgt); camera.position.copy(tgt).add(to); controls.update(); return; }
  fly = { t: 0, s0: new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target)), s1: new THREE.Spherical().setFromVector3(to), a: controls.target.clone(), b: tgt, h0: shift, h1: sh };
  let d = fly.s1.theta - fly.s0.theta; d = ((d + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI; fly.s1.theta = fly.s0.theta + d;
}
function stepFly(dt) {
  if (!fly) return;
  fly.t = Math.min(1, fly.t + dt / 0.55);
  const k = 1 - (1 - fly.t) ** 3, s = fly.s0.clone();
  s.radius += (fly.s1.radius - s.radius) * k; s.phi += (fly.s1.phi - s.phi) * k; s.theta += (fly.s1.theta - s.theta) * k;
  controls.target.lerpVectors(fly.a, fly.b, k); shift = fly.h0 + (fly.h1 - fly.h0) * k;
  camera.position.setFromSpherical(s).add(controls.target);
  if (fly.t >= 1) fly = null;
}
controls.addEventListener('start', () => { fly = null; });
// 얼굴·손을 가까이 볼 때는 움직임을 따라감
function follow() {
  const f = VIEWS[view].follow; if (!f) return;
  const now = rig.X[B[f]], d = new THREE.Vector3().subVectors(now, followAt);
  if (followAt.lengthSq() && d.length() < 2) { if (fly) fly.b.add(d); controls.target.add(d); camera.position.add(d); }
  followAt.copy(now);
}
function lens(h) {
  const dist = camera.position.distanceTo(controls.target), px = shift / (2 * Math.tan(THREE.MathUtils.degToRad(FOV / 2)) * dist) * h, w = h * camera.aspect;
  if (Math.abs(px) > 0.5) camera.setViewOffset(w, h, 0, px, w, h); else if (camera.view?.enabled) camera.clearViewOffset();
}

function lines(h, dist) {
  // 멀리서는 가늘게, 얼굴을 가까이 보면 조금 굵게
  OUT.res.value.set(renderer.domElement.width, renderer.domElement.height);
  OUT.px.value = Math.max(1.1, h * renderer.getPixelRatio() / 1000 * 1.75) * THREE.MathUtils.clamp((26 / dist) ** 0.45, 0.8, 1.8);
}

const FRINGE = ['bangC', 'bangL', 'bangR', 'sideL', 'sideR'];
// 앞머리 위로 비치는 눈썹·속눈썹: 앞에서만. 비스듬히 보면 먼 쪽 눈부터 먼저 사라짐
const v3 = new THREE.Vector3(), v4 = new THREE.Vector3();
function overlays(dir) {
  const f = v3.set(0, 0, 1).applyQuaternion(rig.W[B.head]).dot(dir);
  const r = v3.set(1, 0, 0).applyQuaternion(rig.W[B.head]).dot(dir), show = FRINGE.some((k) => P[k].group.visible) && explode < 0.02;
  for (const g of model.outlines.over || []) {
    const far = r * (/_L/.test(g.name) ? 1 : -1) < 0, k = THREE.MathUtils.clamp(far ? (f - 0.5) / 0.2 : (f - 0.3) / 0.3, 0, 1);
    g.visible = show && k > 0; g.material.uniforms.opacity.value = g.userData.over * k;
  }
}

// 삼면도: 원본과 같은 원근(눈높이, 거리 30)으로 정면·측면·후면을 나란히
const flat = new THREE.PerspectiveCamera();
function renderSheet(w, h) {
  renderer.setScissorTest(true); SHEET.value = 1;
  const cw = w / 3, D = 30, ref = 0.6, n = 0.5, far = 160;
  // 세 그림의 배율을 같게: 가장 넓은 그림이 들어가는 크기
  const mid = [(BOX.max.x + BOX.min.x) / 2, C.z - 0.16, 0], height = Math.max(S.y * 1.08, Math.max(S.x * 1.03, S.z * 1.16) * h / cw), hw = height * cw / h / 2, R = D - ref;
  [[0, 0, 1], [1, 0, 0], [0, 0, -1]].forEach((d, i) => {
    rig.settle(['front', 'side', 'back'][i]);                 // 그림마다 다른 꼬리 자세
    const dir = new THREE.Vector3(...d), u = i === 1 ? -mid[1] : mid[i];
    flat.position.copy(dir).multiplyScalar(D).setY(EYE_Y); flat.lookAt(0, EYE_Y, 0); flat.updateMatrixWorld();
    flat.projectionMatrix.makePerspective((u - hw) * n / R, (u + hw) * n / R, (C.y + height / 2 - EYE_Y) * n / R, (C.y - height / 2 - EYE_Y) * n / R, n, far);
    flat.projectionMatrixInverse.copy(flat.projectionMatrix).invert();
    overlays(dir); lines(h, 24);
    renderer.setViewport(i * cw, 0, cw, h); renderer.setScissor(i * cw, 0, cw, h);
    renderer.render(scene, flat);
  });
  renderer.setScissorTest(false); renderer.setViewport(0, 0, w, h); SHEET.value = 0;
}

function resize() {
  const { clientWidth: w, clientHeight: h } = $('stage');
  if (!w || !h) return;
  renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
}
new ResizeObserver(() => {
  const before = fitDistance(view); resize();
  camera.position.sub(controls.target).multiplyScalar(fitDistance(view) / before).add(controls.target);
}).observe($('stage'));
resize(); setView('front', true);

// --- 파츠 켜기/끄기 ---
const checks = {};
for (const cat of ['의상', '장신구', '머리카락', '얼굴', '몸']) {
  const box = document.createElement('fieldset');
  box.append(Object.assign(document.createElement('legend'), { textContent: cat }));
  for (const p of Object.values(P).filter((q) => q.category === cat)) {
    const l = document.createElement('label'), c = Object.assign(document.createElement('input'), { type: 'checkbox', checked: true });
    c.dataset.part = p.id; checks[p.id] = c; c.addEventListener('change', applyParts); l.append(c, p.label); box.append(l);
  }
  $('partList').append(box);
}
function applyParts() {
  for (const id in P) P[id].group.visible = checks[id].checked;
  // 벗긴 파츠가 드리운 그늘만 없애고, 분해하면 파츠마다 자기 그늘만 남긴다
  wear(model, (id) => !explodeTarget && checks[id].checked); APART.value = explodeTarget ? 1 : 0;
}
const preset = (fn) => { for (const id in P) checks[id].checked = fn(P[id]); applyParts(); };
$('allOn').addEventListener('click', () => preset(() => true));
$('noAcc').addEventListener('click', () => preset((p) => p.category !== '장신구'));
$('barefoot').addEventListener('click', () => preset((p) => !['socks', 'shoes'].includes(p.id)));
$('bodyOnly').addEventListener('click', () => preset((p) => ['몸', '머리카락', '얼굴'].includes(p.category)));
$('parts').addEventListener('click', () => { const open = $('panel').hidden; $('panel').hidden = !open; $('parts').setAttribute('aria-pressed', String(open)); });

let explodeTarget = 0, explode = 0, sheet = false;
function setExplode(on) { explodeTarget = on ? 1 : 0; $('explode').setAttribute('aria-pressed', String(on)); applyParts(); }
function setSheet(on) { sheet = on; controls.enabled = !on; $('sheet').setAttribute('aria-pressed', String(on)); if (!on) rig.solve(0, true); }
document.querySelectorAll('[data-view]').forEach((b) => b.addEventListener('click', () => {
  setSheet(false); setExplode(false); $('spin').checked = false; controls.autoRotate = false; setView(b.dataset.view);
}));
$('sheet').addEventListener('click', () => { const on = !sheet; setExplode(false); explode = 0; setSheet(on); });
$('explode').addEventListener('click', () => { const on = !explodeTarget; setSheet(false); setExplode(on); setView(on ? 'explode' : 'three'); });
$('spin').addEventListener('change', (e) => { controls.autoRotate = e.target.checked; });

// --- 외곽선·와이어프레임 ---
const wires = [];
function applyStyle() {
  const on = $('wire').checked;
  if (on && !wires.length) { const mat = wire(); for (const o of model.meshes) {
    const w = new THREE.LineSegments(wireGeometry(o.geometry), mat); w.morphTargetInfluences = o.morphTargetInfluences; w.morphTargetDictionary = o.morphTargetDictionary; w.frustumCulled = false; w.renderOrder = 5; o.add(w); wires.push(w);
  } }
  for (const w of wires) w.visible = on;
  for (const l of model.outlines) l.visible = $('line').checked && !on;
}
$('line').addEventListener('change', applyStyle);
$('wire').addEventListener('change', applyStyle);

// --- 표정 ---
const FACES = { auto: ['동작에 맞춤', {}], ...INFO.faces };      // expr.py 의 표정 표
for (const [k, [name]] of Object.entries(FACES)) $('face').append(new Option(name, k));
const KEYS = [...new Set(model.meshes.flatMap((o) => Object.keys(o.morphTargetDictionary || {})))];
const now_ = Object.fromEntries(KEYS.map((k) => [k, 0]));

// --- 동작 ---
for (const c of INFO.clips) $('move').append(new Option(c.label, c.id));
$('move').append(new Option('멈춤 (기본 자세)', 'still'));
$('move').value = calmUser.matches ? 'still' : 'idle';
$('move').addEventListener('change', () => { setSheet(false); if (explodeTarget) { setExplode(false); setView('three'); } leap = $('move').value === 'flip' ? 2.4 : 0; setRoom(); });
rig.play($('move').value, 0);

// --- 손 모양 --- 손가락 뼈 30개를 움직임 위에 덮음. 바꾸면 부드럽게 넘어감
$('hands').append(new Option('동작에 맞춤', 'auto'));
for (const [k, [name]] of Object.entries(INFO.hands)) $('hands').append(new Option(name, k));
const grip = { w: 0, q: new Map(INFO.hands.fist[1].map(([i]) => [i, new THREE.Quaternion()])), to: Object.fromEntries(Object.entries(INFO.hands).map(([k, v]) => [k, v[1].map(([i, q]) => [i, new THREE.Quaternion(...q)])])) };
function hold(r, dt) {
  const key = $('hands').value, k = 1 - Math.exp(-dt * 11), on = key !== 'auto';
  if (on) for (const [i, q] of grip.to[key]) { if (grip.w < 0.01) grip.q.get(i).copy(q); else grip.q.get(i).slerp(q, k); }
  grip.w += ((on ? 1 : 0) - grip.w) * k; if (grip.w > 0.004) for (const [i, q] of grip.q) r.local[i].slerp(q, grip.w);
}

// --- 머리 크기: 목을 기준으로 머리만 키우거나 줄임 ---
let headK = 1, drop = 0;
const heads = (k) => { const y = rig.h[B.head].y; return (y + (INFO.chin + INFO.headH - y) * k) / (INFO.headH * k); };
let room = 0, big = 0, leap = 0;                           // 위쪽 여유: 커진 머리 + 뛰어오르는 높이
function setHead() {
  headK = $('head').value / 100; $('headOut').textContent = heads(headK).toFixed(1) + '등신'; big = Math.max(0, headK - 1) * 3.0; setRoom();
}
function setRoom() {
  const next = big + leap, d = next - room; room = next;
  if (!d || VIEWS[view].follow || VIEWS[view].near) return;
  const k = fitDistance(view, room) / fitDistance(view, room - d);
  controls.target.y += VIEWS[view].level ? 0 : d / 2; if (VIEWS[view].level) shift -= d / 2;
  camera.position.y += VIEWS[view].level ? 0 : d / 2; camera.position.sub(controls.target).multiplyScalar(k).add(controls.target);
}
$('head').addEventListener('input', setHead);

// 눈동자는 보는 사람을 조금 따라오고, 서 있을 때는 고개도 살짝 돌림
const gaze = { yaw: 0, pitch: 0 }, qa = new THREE.Quaternion(), eu = new THREE.Euler(0, 0, 0, 'YXZ');
function look(r, dt, on) {
  v3.copy(camera.position).sub(r.X[B.head]); v3.y -= 0.7; v3.applyQuaternion(qa.copy(r.W[r.parent[B.head]]).invert()).normalize();
  const yaw = Math.atan2(v3.x, v3.z), pitch = Math.asin(THREE.MathUtils.clamp(v3.y, -1, 1)), see = on && Math.abs(yaw) < 1.25 ? 1 - THREE.MathUtils.smoothstep(Math.abs(yaw), 0.85, 1.25) : 0;
  const k = Math.min(1, dt * 5); gaze.yaw += (yaw * see - gaze.yaw) * k; gaze.pitch += (pitch * see - gaze.pitch) * k;
  const lim = (v, m) => THREE.MathUtils.clamp(v, -m, m);
  if (r.clip === 'idle') r.local[B.head].multiply(qa.setFromEuler(eu.set(-lim(gaze.pitch * 0.25, 0.10), lim(gaze.yaw * 0.28, 0.16), 0)));
  for (const e of ['eye.L', 'eye.R']) r.local[B[e]].multiply(qa.setFromEuler(eu.set(-lim(gaze.pitch * 0.11, 0.036), lim(gaze.yaw * 0.125, 0.064), 0)));
}

let last = 0, slow = 0, seen = 0, clock = 0, azim = null;
function frame(now) {
  const raw = Math.max((now - last) / 1000, 0), dt = Math.min(raw, 0.05); last = now; clock += dt;
  // 느린 기기에서는 해상도를 낮춰 끊김을 줄임
  if (raw < 0.5 && !document.hidden && seen++ > 20) { slow = slow * 0.96 + raw * 0.04; if (slow > 0.045 && ratio > 1) { ratio = Math.max(1, ratio - 0.35); renderer.setPixelRatio(ratio); resize(); slow = 0.02; } }
  explode += (explodeTarget - explode) * Math.min(1, dt * 7);
  if (Math.abs(explodeTarget - explode) < 0.002) explode = explodeTarget;
  for (const id in P) { const o = MOVE[id]; P[id].group.position.set(o[0] * explode, o[1] * explode, o[2] * explode); }
  rig.scale[B.head] = headK;
  // 구두를 벗기면 굽 높이만큼 내려와 발바닥이 바닥에 닿음
  drop += ((explode > 0.4 || checks.shoes.checked ? 0 : -INFO.lift) - drop) * Math.min(1, dt * 9);
  model.root.position.y = drop;
  const { clientWidth: w, clientHeight: h } = $('stage');
  const want = explodeTarget || explode > 0.01 ? 'still' : $('move').value, still = want === 'still';
  if (!sheet) {
    rig.play(want);
    // 화면을 좌우로 돌리면 캐릭터가 도는 것으로 보고 꼬리·머리카락·치마에 관성을 줌
    const az = controls.getAzimuthalAngle(), da = Math.atan2(Math.sin(az - (azim ?? az)), Math.cos(az - (azim ?? az))); azim = az; if (!still) rig.spin(da);
    rig.update(dt, (r) => { look(r, dt, !still); hold(r, dt); });
  }
  shadow.visible = explode < 0.4; shadow.position.set(rig.X[B.hips].x * 0.8 + 0.1, -0.006, rig.X[B.hips].z - 0.15);
  const key = $('face').value, goal = { ...FACES[key][1] };
  if (!sheet && !still) {
    if (key === 'auto') for (const [k, v] of Object.entries(rig.face)) { if (k === 'happy' || k === 'blink') goal[k + '_L'] = goal[k + '_R'] = v; else goal[k] = v; }
    if (['auto', 'smile', 'cat', 'sad', 'cry', 'angry'].includes(key) && !(goal.happy_L > 0.2) && clock % 4.2 > 4.04) goal.blink_L = goal.blink_R = 1;
  }
  for (const k of KEYS) now_[k] += ((goal[k] ?? 0) - now_[k]) * Math.min(1, dt * (k.startsWith('blink') ? 34 : 13));
  if (now_.blink_L > 0.5) now_.happy_L = now_.happy_R = Math.min(now_.happy_L, 1 - now_.blink_L);
  // 눈을 감는 동안에는 눈매를 바꾸는 몫을 빼서, 감긴 눈이 아래로 지나치지 않게 함
  const shut = Math.max(now_.blink_L ?? 0, now_.blink_R ?? 0); setMorph(model, shut > 0.01 ? { ...now_, ...Object.fromEntries(['eye_angry', 'eye_sad', 'eye_fun', 'half'].map((k) => [k, (now_[k] ?? 0) * (1 - shut)])) } : now_);
  if (sheet) { renderSheet(w, h); return; }
  follow(); stepFly(dt); if (!fly) controls.update(dt);
  lens(h); overlays(v4.copy(camera.position).sub(controls.target).normalize()); lines(h, camera.position.distanceTo(controls.target)); renderer.render(scene, camera);
}
applyParts(); applyStyle(); setHead();
renderer.setAnimationLoop(frame);
$('loading').remove();
window.debug = { drawn, renderer, camera, controls, model, rig, P, checks, applyParts, frame, setView, THREE, now_, get ratio() { return ratio; }, stop: () => renderer.setAnimationLoop(null) };
window.partIds = Object.values(P).map((p) => [p.id, p.file]);
window.ready = true;
