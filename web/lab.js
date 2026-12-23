import * as THREE from 'three';
import { loadModel, setMorph, wear } from './model.js';
import { OUT, LIGHT, SHEET } from './toon.js';
const cv = document.createElement('canvas');
const r = new THREE.WebGLRenderer({ canvas: cv, antialias: true, stencil: true, preserveDrawingBuffer: true });
const scene = new THREE.Scene();
let model = null;
const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
window.load = async (b64, mo) => {
  const b = bytes(b64);
  if (model) scene.remove(model.root);
  model = await loadModel(b.buffer, mo ? bytes(mo) : null); scene.add(model.root); window.model = model;
  return Object.keys(model.parts).join(',');
};
window.snap = ({ dir = [0, 0, 1], center = [0, 3, 0], height = 6, w = 800, h = 800, persp = 0, morph = {}, hide = [], only = null, line = 1.25, lines = true, bg = '#ffffff', light = null, shaded = true, eye = null, clip = null, at = 0, view = '' }) => {
  if (model.rig) { if (!clip) model.rig.settle(view); else { model.rig.clip = null; model.rig.play(clip, 0); model.rig.settle(); model.rig.pose(0); model.rig.solve(0, true); for (let t = 0; t < at; t += 1 / 60) model.rig.update(1 / 60); } }
  r.setPixelRatio(1); r.setSize(w, h, false); r.setClearColor(bg, 1);
  let cam; const c = new THREE.Vector3(...center), d = new THREE.Vector3(...dir).normalize();
  if (persp) { cam = new THREE.PerspectiveCamera(persp, w / h, 0.1, 200); cam.position.copy(c).addScaledVector(d, height / 2 / Math.tan(persp * Math.PI / 360)); }
  else { cam = new THREE.OrthographicCamera(-height * w / h / 2, height * w / h / 2, height / 2, -height / 2, 0.1, 100); cam.position.copy(c).addScaledVector(d, 30); }
  cam.lookAt(c);
  if (eye) {                                                 // 눈높이에서 수평으로 보고, 화면만 아래로 넓힌 카메라 (원본 그림과 같은 원근)
    const [ey, D, ref = 0] = eye, n = 0.5, f = 200, hw = height * w / h / 2, side = new THREE.Vector3(d.z, 0, -d.x);
    cam = new THREE.PerspectiveCamera(); cam.position.set(0, ey, 0).addScaledVector(d, D); cam.lookAt(0, ey, 0); cam.updateMatrixWorld();
    const u = c.dot(side), R = D - ref;
    cam.projectionMatrix.makePerspective((u - hw) * n / R, (u + hw) * n / R, (c.y + height / 2 - ey) * n / R, (c.y - height / 2 - ey) * n / R, n, f);
    cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
  }
  if (light) LIGHT.value.set(...light).normalize();
  OUT.res.value.set(w, h); OUT.px.value = line;
  for (const p of Object.values(model.parts)) p.group.visible = only ? only.includes(p.id) : !hide.includes(p.id);
  wear(model, (id) => model.parts[id].group.visible);
  for (const o of model.outlines) o.visible = lines;
  for (const g of model.outlines.over || []) { const f = d.z; g.visible = f > 0.3; g.material.uniforms.opacity.value = g.userData.over * Math.min(1, Math.max(0, (f - 0.3) / 0.3)); }
  setMorph(model, morph);
  SHEET.value = view && !clip ? 1 : 0; r.clear(); r.render(scene, cam); SHEET.value = 0;
  return cv.toDataURL('image/png');
};
// 한 동작을 이어서 재생하며 여러 순간을 여러 방향에서 찍어 한 장으로. spin: 초당 화면 회전(라디안)
window.film = ({ clip, times, dirs, w = 260, h = 330, center = [0, 4.7, 0], height = 11, persp = 14, line = 1.4, spin = 0, hide = [], only = null, warm = 0, bg = '#ffffff' }) => {
  const g = model.rig, out = document.createElement('canvas'); out.width = times.length * (w + 4); out.height = dirs.length * (h + 4); const x2 = out.getContext('2d'); x2.fillStyle = '#888'; x2.fillRect(0, 0, out.width, out.height);
  g.clip = null; g.play(clip, 0); g.settle(); g.pose(0); g.solve(0, true); for (let i = 0; i < warm * 60; i++) g.update(1 / 60);
  r.setPixelRatio(1); r.setSize(w, h, false); r.setClearColor(bg, 1); OUT.res.value.set(w, h); OUT.px.value = line;
  for (const p of Object.values(model.parts)) p.group.visible = only ? only.includes(p.id) : !hide.includes(p.id);
  wear(model, (id) => model.parts[id].group.visible);
  const c = new THREE.Vector3(...center); let t = 0, az = 0;
  times.forEach((T, i) => {
    for (; t < T - 1e-6; t += 1 / 60) { if (spin) { const d = (typeof spin === 'number' ? spin : spin.reduce((a, [u, v]) => (t >= u ? v : a), 0)) / 60; az += d; g.spin(d); } g.update(1 / 60); }
    const f = {}; for (const [k, v] of Object.entries(g.face)) { if (k === 'happy' || k === 'blink') f[k + '_L'] = f[k + '_R'] = v; else f[k] = v; } setMorph(model, f);
    dirs.forEach((d0, j) => {
      const d = new THREE.Vector3(...d0).normalize().applyAxisAngle(new THREE.Vector3(0, 1, 0), az), cam = new THREE.PerspectiveCamera(persp, w / h, 0.1, 200); cam.position.copy(c).addScaledVector(d, height / 2 / Math.tan(persp * Math.PI / 360)); cam.lookAt(c);
      for (const o of model.outlines.over || []) { const q = d.z; o.visible = q > 0.3; o.material.uniforms.opacity.value = o.userData.over * Math.min(1, Math.max(0, (q - 0.3) / 0.3)); }
      r.clear(); r.render(scene, cam); x2.drawImage(cv, i * (w + 4), j * (h + 4));
    });
  });
  return out.toDataURL('image/png');
};
window.ready = true;
