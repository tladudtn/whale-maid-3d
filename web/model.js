import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { toon, outline, toneOf, BONES } from './toon.js';
import { Rig } from './rig.js';

// GLB 를 읽어 파츠 목록을 만들고 만화풍 재질·외곽선을 입힌다
// source: GLB 의 ArrayBuffer, 또는 나눠 담은 모델 { json: glTF, buffers: [ArrayBuffer] } (data.js)
// motion: 움직임 표 (뼈가 든 페이지용 모델에서만)
export async function loadModel(source, motion) {
  const loader = new GLTFLoader();
  // 텍스처를 <img> 로 읽음 (blob 접근이 막힌 미리보기에서도 보이도록)
  loader.register((parser) => {
    parser.textureLoader = new THREE.TextureLoader(parser.options.manager);
    if (source.buffers) parser.loadBuffer = async (i) => source.buffers[i];
    return { name: 'img_texture_loader' };
  });
  const gltf = await loader.parseAsync(source.json || source, '');
  for (const im of source.json?.images || []) if (im.uri?.startsWith('blob:')) URL.revokeObjectURL(im.uri);
  const root = gltf.scene.getObjectByName('whale_maid');
  root.scale.setScalar(1 / gltf.scene.userData.unitScale);
  const info = gltf.scene.userData, rig = info.bones ? new Rig(info, motion) : null;
  BONES.tex.value = rig ? rig.tex : null; if (rig) BONES.box.value.set(...info.q);
  const mats = new Map(), lines = new Map(), parts = {}, outlines = [];
  const byAttr = new Map(), byGeo = new Map();
  const tone = (g) => {                                      // 파츠의 정점 색 -> 그림 한 장 (같은 정점을 나눠 쓰는 재질끼리 공유)
    if (byGeo.has(g)) return byGeo.get(g);
    const a = g.attributes.color || g.attributes._tone; let t = null;
    if (a) { if (!byAttr.has(a)) byAttr.set(a, toneOf(a)); t = byAttr.get(a); g.deleteAttribute('color'); g.deleteAttribute('_tone'); }
    byGeo.set(g, t); return t;
  };
  const meshes = [], casts = new Map();
  root.traverse((o) => { if (o.isMesh) meshes.push(o); if (o.userData.category) { parts[o.userData.id] = { group: o, ...o.userData, file: o.name, home: o.position.clone(), meshes: [] }; } });
  for (const o of meshes) {
    const src = o.material, u = src.userData || {};
    for (const t of [src.map, src.emissiveMap]) if (t) { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; }
    const g = o.geometry, a = g.attributes._shade;
    if (o.userData.cast) {                                   // 다른 파츠가 드리운 그늘: 드리운 파츠마다 (혼자 어둡게 하는 양, 빼면 밝아지는 양)
      if (!casts.has(a)) casts.set(a, { ids: o.userData.cast, all: a.array.slice(), d: o.userData.cast.map((_, k) => g.attributes['_cast_' + (k >> 1)].array), key: '' });
      for (let k = 0; g.attributes['_cast_' + k]; k++) g.deleteAttribute('_cast_' + k);
    }
    const t = tone(o.geometry), key = src.uuid + (t ? t.uuid : '');
    if (!mats.has(key)) mats.set(key, toon(src, t));
    if (u.line && !lines.has(src)) lines.set(src, outline(src));
    o.userData.src = src; o.userData.tones = t;
    o.material = mats.get(key);
    o.frustumCulled = false;
    let p = o.parent; while (p && !(p.userData.id in parts)) p = p.parent;
    if (p) parts[p.userData.id].meshes.push(o);
    if (u.line) {
      const l = new THREE.Mesh(o.geometry, lines.get(src));
      l.morphTargetInfluences = o.morphTargetInfluences; l.morphTargetDictionary = o.morphTargetDictionary;
      l.userData.outline = true; l.frustumCulled = false; l.name = o.name + '_line';
      o.add(l); outlines.push(l);
    }
    // 앞머리 위로 비쳐 보이는 눈썹·속눈썹
    if (u.over) {
      const m = toon(src, t); m.uniforms.opacity.value = u.over; m.transparent = true; m.depthWrite = false; m.depthFunc = THREE.GreaterDepth;
      m.stencilWrite = true; m.stencilRef = 1; m.stencilFunc = THREE.EqualStencilFunc; m.stencilZPass = THREE.KeepStencilOp;
      const g = new THREE.Mesh(o.geometry, m); g.morphTargetInfluences = o.morphTargetInfluences; g.morphTargetDictionary = o.morphTargetDictionary;
      g.renderOrder = 10; g.userData.over = u.over; g.frustumCulled = false; g.name = o.name + '_over'; o.add(g); outlines.over = (outlines.over || []).concat(g);
    }
    if (u.mask) { const m = o.material; m.stencilWrite = true; m.stencilRef = 1; m.stencilFunc = THREE.AlwaysStencilFunc; m.stencilZPass = THREE.ReplaceStencilOp; o.renderOrder = 1; }
    else o.renderOrder = u.over ? 2 : 0;
  }
  return { gltf, root, rig, parts, meshes, outlines, casts, credit: gltf.scene.userData.credit };
}

// 파츠를 벗기면 그 파츠가 드리운 그늘만 걷어 냄. on(id): 지금 입고 있는지
export function wear(model, on) {
  for (const [attr, c] of model.casts) {
    const off = c.ids.map((id) => !on(id)), key = off.join(); if (key === c.key) continue; c.key = key;
    const a = attr.array, b = c.all, any = off.includes(true);
    for (let i = 0; i < attr.count * 4; i += 4) {
      let x = b[i], w = b[i + 3];
      if (any) {                                             // 그것만 있을 때와 그것만 없을 때, 두 어림 가운데 밝은 쪽 (하나만 벗기거나 하나만 남기면 정확한 값)
        const all = b[i], own = b[i + 2]; let p = own, q = all;
        for (let k = 0; k < off.length; k++) { const d = c.d[k], j = i + (k & 1) * 2; if (off[k]) q += d[j + 1]; else p -= d[j]; }
        x = w = Math.max(0, Math.min(Math.max(own, all), Math.max(p, q)));
      }
      a[i] = x; a[i + 3] = w;
    }
    attr.needsUpdate = true;
  }
  for (const o of model.meshes) { const s = o.userData.src; if (s.emissiveMap && o.material.uniforms) o.material.uniforms.map.value = s.userData.by.every(on) ? s.map : s.emissiveMap; }
}

// 정점 색을 못 읽는 기기: 재질마다 평균 색 하나로 그림 (눈동자·귀와 같은 가장 단순한 셰이더)
export function plainTones(model) {
  const lin = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  for (const o of model.meshes) {
    const t = o.userData.tones; if (!t) continue;
    const d = t.image.data, ix = o.geometry.index, s = [0, 0, 0]; let n = 0;
    for (let k = 0; k < ix.count; k += 3) { const i = ix.getX(k) * 4; for (let c = 0; c < 3; c++) s[c] += lin(d[i + c] / 255); n++; }
    const swap = (m) => { const r = toon(o.userData.src); r.uniforms.tint.value.multiply(new THREE.Color(s[0] / n, s[1] / n, s[2] / n)); for (const k of ['transparent', 'depthWrite', 'depthFunc', 'stencilWrite', 'stencilRef', 'stencilFunc', 'stencilZPass']) r[k] = m[k]; r.uniforms.opacity.value = m.uniforms.opacity.value; m.dispose(); return r; };
    o.material = swap(o.material);
    for (const g of model.outlines.over || []) if (g.parent === o) g.material = swap(g.material);
  }
}

// 첫 화면을 그리기 전에, 실제로 쓰는 화면에 재질마다 작은 칸 하나씩 그려 보고 아무것도 안 그려진 파츠를 찾음 (기기마다 다른 그래픽 드라이버 문제를 스스로 알아챔)
export function blanks(renderer, scene, model) {
  const L = 7, N = 8, S = 32, list = model.meshes.filter((o) => o.geometry.index.count >= 3000 && !/^(lining|mouth)/.test(o.userData.src.name)), R = Math.ceil(list.length / N);
  const gl = renderer.getContext(), dpr = renderer.getPixelRatio(), cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 60), b = new THREE.Box3(), v = new THREE.Vector3(), q = BONES.box.value;
  cam.layers.set(L); renderer.setPixelRatio(1); renderer.setSize(N * S, R * S, false); renderer.setScissorTest(true); model.root.updateWorldMatrix(true, true);
  list.forEach((o, i) => {
    const p = o.geometry.attributes.position, ix = o.geometry.index; b.makeEmpty();
    for (let k = 0; k < ix.count; k += 11) b.expandByPoint(v.fromBufferAttribute(p, ix.getX(k)));
    const r = b.getSize(v).length() / 2 * (BONES.tex.value ? q.w : 1), c = b.getCenter(new THREE.Vector3()); if (BONES.tex.value) c.multiplyScalar(q.w).add(v.set(q.x, q.y, q.z)); c.applyMatrix4(o.matrixWorld);
    const h = r * o.matrixWorld.getMaxScaleOnAxis(); cam.left = cam.bottom = -h; cam.right = cam.top = h; cam.updateProjectionMatrix(); cam.position.set(c.x, c.y, c.z + 30); cam.lookAt(c);
    const x = (i % N) * S, y = Math.floor(i / N) * S; renderer.setViewport(x, y, S, S); renderer.setScissor(x, y, S, S);
    o.layers.enable(L); renderer.render(scene, cam); o.layers.disable(L);
  });
  const px = new Uint8Array(N * S * R * S * 4), on = list.map(() => 0); gl.readPixels(0, 0, N * S, R * S, gl.RGBA, gl.UNSIGNED_BYTE, px);
  renderer.setScissorTest(false); renderer.clear(); renderer.setPixelRatio(dpr);
  for (let y = 0; y < R * S; y++) for (let x = 0; x < N * S; x++) if (px[(y * N * S + x) * 4 + 3] > 0) { const i = Math.floor(y / S) * N + Math.floor(x / S); if (i < on.length) on[i]++; }
  return { bad: list.filter((_, i) => !on[i]), on, names: list.map((o) => o.name + '/' + o.userData.src.name) };
}

export function setMorph(model, weights) {
  for (const o of model.meshes) {
    if (!o.morphTargetDictionary) continue;
    for (const [k, i] of Object.entries(o.morphTargetDictionary)) o.morphTargetInfluences[i] = weights[k] ?? 0;
  }
}
