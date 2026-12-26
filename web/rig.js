import * as THREE from 'three';

// 뼈대: 움직임 재생 + 흔들리는 뼈(머리카락·치마·꼬리·리본). 결과는 뼈마다 3x4 행렬로 텍스처에 담아 셰이더가 읽음
const V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion();
// 종류별: 되돌아가는 힘, 저항, 아래로 처지는 힘, 최대로 벌어지는 각도(도)
const SOFT = { hair: [30, 0.20, 1.0, 20], skirt: [46, 0.26, 0.6, 34], tail: [15, 0.085, 0.5, 20], ear: [70, 0.26, 0, 18], ribbon: [34, 0.24, 1.0, 14], bang: [60, 0.30, 0, 12] };
const STEP = 1 / 60;
// 머리카락: 마디마다 [되돌아가는 힘의 배수, 저항, 관성으로 벌어질 수 있는 각도의 배수]. 끝으로 갈수록 빨리 잦아들고 덜 벌어져, 끝이 채찍처럼 튀지 않음
const LOCKS = [[1, 0.34, 1], [1.1, 0.38, 0.9], [1.3, 0.42, 0.7], [1.6, 0.46, 0.5], [2, 0.5, 0.35]];
// 저항 가운데 공기가 아니라 몸과의 사이에서 생기는 몫 (클수록 몸을 바로 따라가고, 갑자기 돌거나 멈출 때만 뒤처짐)
const BOND = { tail: 0.35, hair: 0.5, bang: 0.6 };
// 앞머리와 구레나룻 위쪽: 뿌리 마디와 끝 마디의 [되돌아가는 힘, 저항, 처짐, 한계 각도, 관성으로 벌어지는 각도(도)]. 얼굴 앞이라 끝이 살랑이는 만큼만 움직이고, 이마와 뺨 쪽으로는 거의 들어가지 않음(GUARD: 라디안)
const FRINGE = { bang: [[76, 0.34, 0, 7, 2], [66, 0.38, 0, 9, 3]], sidelock: [[72, 0.34, 0, 7, 2], [60, 0.38, 0, 10, 3.4]] }, GUARD = 0.01, SLIDE = 0.3;
// 머리카락이 고개가 아니라 등(중력)을 따라 늘어지는 정도, 마디마다. 고개를 기울이거나 돌려도 끝은 거의 제자리에 늘어져 있음
const HANG = { hair: [0.35, 0.3, 0.35, 0.4, 0.45], strand: [0.2, 0.25, 0.3, 0.4], bang: [0.04, 0.05], sidelock: [0.04, 0.07] };
const TAIL = [[56, 0.32, 0, 6], [43, 0.29, 0, 10], [34, 0.26, 0, 13], [27, 0.24, 0, 15], [23, 0.22, 0, 15], [21, 0.21, 0, 15], [42, 0.25, 0, 12]], TALL = [1.8, 0.42];
// 허리 리본. 고리와 꼬리 마디(위에서부터 셋)마다 [되돌아가는 힘, 저항, 관성으로 벌어지는 각도(도)]
const LOOP = [110, 0.42, 4], TAILS = [[60, 0.42, 5], [70, 0.44, 4], [80, 0.45, 3]], SIDE = 0.7;      // SIDE: 치마가 옆으로 쏠릴 때 꼬리가 따라가는 몫
// 꼬리 마디가 앞 마디(첫 마디는 매듭)에서 돌 수 있는 각도(도): 판 안에서 옆으로, 치마 쪽으로, 치마 반대쪽으로, 비틀림. 리본은 판 안에서는 휘지 않으므로 옆으로는 뿌리에서만 돎
const BEND = [[13, 16, 80, 6], [0, 18, 60, 4], [0, 18, 60, 4]], EASE = 6;      // EASE: 치마에 밀려난 만큼이 되돌아오는 빠르기 (1초에)
// 몸이 통째로 돌 때 함께 따라 도는 정도 (0: 관성만, 1: 전혀 뒤처지지 않음). 빠르게 돌아도 머리카락이 등을 가로질러 엉키지 않게
const WITH = { hair: 0.62, bang: 0.78, ribbon: 0.55, skirt: 0.25, tail: 0.12, ear: 0.5 };
// 공중제비처럼 몸이 거꾸로 돌거나 높이 뛸 때 (this.air 0~1). 이때는 원심력이 중력의 두 배라, 치마와 꼬리는 발 쪽으로 뻗은 채 몸과 함께 돎.
// 종류마다 [구르는 회전과 옮겨 가는 거리를 몸과 함께하는 몫, 되돌아가는 힘의 배수, 한계 각도의 배수]
const AIR = { skirt: [0.92, 2.2, 0.4], tail: [0.88, 1.8, 0.7] };
// 치마 한 사슬이 다리에 들릴 때 바로 옆, 그다음 사슬이 함께 들리는 몫
const PULL = [0.5, 0.2];
// 치마와 꼬리 사이의 틈: 사슬과 사슬 가운데의 밑단까지 꼬리 밖에 있게
const UNDER = 0.10;
// 뒤로 찬 다리를 꼬리가 옆으로 비킴: 마디마다 나눠 도는 몫(뿌리에서 비키고 끝은 되돌아와, 꼬리 끝까지 크게 휘둘리지 않음), 다리와 꼬리 사이에 남기는 틈
const DODGE = [0.4, 0.6, 0, -0.6, -0.6, -0.4], CLEAR = 0.07;
// 맞바람(달리기)을 받는 정도
const WIND = { hair: 1, bang: 0.35, ribbon: 0.8, skirt: 0.45, tail: 0.5, ear: 0.5 };

export class Rig {
  constructor(info, motion) {
    const B = info.bones, n = B.length;
    this.n = n; this.id = Object.fromEntries(B.map((b, i) => [b.n, i]));
    this.parent = B.map((b) => b.p); this.kind = B.map((b) => b.k);
    this.h = B.map((b) => new THREE.Vector3(...b.h)); this.v = B.map((b, i) => new THREE.Vector3(...b.t).sub(this.h[i]));
    this.off = B.map((b, i) => (b.p < 0 ? this.h[i].clone() : this.h[i].clone().sub(this.h[b.p])));
    this.local = B.map(Q); this.X = B.map((_, i) => this.h[i].clone()); this.W = B.map(Q); this.S = new Float32Array(n).fill(1);
    this.scale = new Float32Array(n).fill(1);
    this.data = new Float32Array(n * 12);
    this.tex = new THREE.DataTexture(this.data, 3, n, THREE.RGBAFormat, THREE.FloatType); this.tex.needsUpdate = true;
    // 움직임 풀기
    this.clips = {};
    for (const c of info.clips) {
      let at = motion.byteOffset + c.at; const f = (k) => { const a = new Float32Array(motion.buffer.slice(at, at + k * 4)); at += k * 4; return a; };
      const shift = f(c.n * 3), morph = f(c.n * c.keys.length), q = new Int16Array(motion.buffer.slice(at, at + c.n * c.bones.length * 8));
      this.clips[c.id] = { ...c, shift, morph, q };
    }
    this.poses = Object.fromEntries(Object.entries(info.poses).map(([k, a]) => [k, a.map(([i, q, o]) => [i, new THREE.Quaternion(...q), new THREE.Vector3(...o)])]));
    this.move = new Map();                                   // 그림 자세에서만 쓰는 뼈 이동
    // 흔들리는 뼈
    this.soft = [];
    for (let i = 0; i < n; i++) if (SOFT[this.kind[i]]) this.soft.push({ i, k: this.tune(B[i].n, SOFT[this.kind[i]]), len: this.v[i].length(), cur: this.h[i].clone().add(this.v[i]), prev: this.h[i].clone().add(this.v[i]) });
    // 허리 높이의 뒷머리: 골반에서 본 깊이가 기본 자세보다 안쪽(허리 리본 쪽)으로 들어가지 않게 하는 벽
    for (const s of this.soft) if (/^hair[012]_[45]/.test(B[s.i].n)) s.wall = this.h[s.i].z + this.v[s.i].z - this.h[this.id.hips].z + 0.01;
    // 옆머리: 가슴에서 본 옷 앞면보다 안쪽으로 들어가지 않게. 가닥의 가장자리와 말린 끝까지 함께 살핌
    // (여유: 기본 자세에서 떠 있는 만큼까지만). 팔을 들면 소매에도 밀려남
    this.cloth = info.front; const ch = this.h[this.id.chest];
    for (const s of this.soft) if (/^strand/.test(B[s.i].n)) {
      const o = Math.sign(this.h[s.i].x), k = +B[s.i].n[6], at = (x, y, z) => new THREE.Vector3(x * o, y, z);
      // 살펴볼 자리(기본 자세의 px 를 가닥 뿌리에서 잰 것): 굵은 가닥의 가운데와 두 가장자리, 말린 끝. 뿌리 마디도 가닥 끝까지 살피므로, 어깨에 걸리면 가운데가 꺾이지 않고 가닥이 통째로 돌아 넘어옴
      const far = [[-.205, -.87, .395], [-.115, -1.12, .43], [-.02, -1.04, .345], [-.33, -.87, .45], [-.29, -1.24, .525], [-.105, -.76, .27], [-.34, -.83, .50], [.02, -.58, .10]], h1 = this.h[this.id['strand1' + B[s.i].n.slice(7)]];
      s.front = [this.v[s.i].clone(), ...far.map((p) => at(...p).add(h1).sub(this.h[s.i])).filter((v) => v.y < -0.12)].map((v) => { const p = this.h[s.i].clone().add(v).sub(ch); return [v, Math.min(0.08, (p.z - this.face_(p.x, p.y)) * 0.95)]; });
      s.arm = ['.L', '.R'].filter((q) => B[s.i].n.endsWith(q)).flatMap((q) => [[this.id['arm' + q], this.id['elbow' + q], 0.27], [this.id['elbow' + q], this.id['hand' + q], 0.25], [this.id['hand' + q], this.id['middle1' + q], 0.16]]);
    }
    for (const s of this.soft) { const m = /^(hair)\d_(\d)|^(strand|bang|sidelock)(\d)/.exec(B[s.i].n); if (m) s.hang = HANG[m[1] || m[3]][(m[2] || m[4]) - 1]; }
    // 앞머리: 머리 가운데에서 바깥을 보는 방향. 이 방향으로 잰 자리가 쉬는 자세보다 안쪽(이마, 뺨)으로 들어가지 않게 함
    for (const s of this.soft) if (this.kind[s.i] === 'bang') { const p = this.h[s.i].clone().add(this.v[s.i]).sub(this.h[this.id.head]); s.guard = new THREE.Vector3(p.x, 0, p.z + 0.15).normalize(); s.gd = V(); s.gr = V(); }
    this.springs = new Map(this.soft.map((s) => [s.i, s])); this.down = Q(); DODGE.forEach((k, j) => { this.springs.get(this.id['tail' + (j + 1)]).aside = k; });
    this.shift = V(); this.from = null; this.mix = 1; this.clip = null; this.time = 0; this.acc = 0; this.face = {}; this.wind = 0; this.clock = 0; this.air = 0; this.tall = TALL; this.bond = BOND;
    // 계산 순서: 몸 -> 꼬리(다리에 밀림) -> 치마(다리와 꼬리에 밀림)와 머리카락
    const all = B.map((_, i) => i), rank = (i) => (!this.springs.has(i) ? 0 : { tail: 1, skirt: 2, ribbon: 3 }[this.kind[i]] ?? 4); this.order = all.sort((i, j) => rank(i) - rank(j) || i - j);
    this.lay = info.lay; if (info.lay) this.sew(info.lay, B);
    // 바닥에 닿는 것: 꼬리는 굵기만큼 떠 있음. 꼬리 마디의 굵기
    const thick = { tail1: 0.26, tail2: 0.52, tail3: 0.62, tail4: 0.50, tail5: 0.36, tail6: 0.20, fluke1: 0.10, fluke2: 0.10 };
    for (const s of this.soft) { s.rad = thick[B[s.i].n] ?? 0.05; s.low = this.kind[s.i] === 'tail' ? s.rad + 0.04 : 0.06; }
    // 치마가 피하는 다리와 꼬리(꼬리는 치마 속을 지나 밑단 아래로 나옴), 머리카락이 피하는 몸 (뼈, 뼈, 반지름)
    const I = this.id;
    this.hit = { skirt: [[I.tail1, I.tail2, 0.58], [I.tail2, I.tail3, 0.78], [I.tail3, I.tail4, 0.82]].concat(['.L', '.R'].flatMap((s) => [[I['elbow' + s], I['hand' + s], 0.24], [I['hand' + s], I['middle2' + s], 0.19]])), hair: [[I.spine, I.chest, 0.60], [I.chest, I.neck, 0.52], [I.head, I.head, 0.90, new THREE.Vector3(0, 0.95, -0.16)], [I.bow0, I.bow0, 0.42, new THREE.Vector3(0, -0.34, -0.64)], ...['.L', '.R'].flatMap((s, i) => [[I['bow1' + s], I['bow2' + s], 0.28], [I['bow2' + s], I['bow3' + s], 0.31], ...[[0.36, 0.35, 0], [0.40, 0.95, 0], [0.28, 0.9, -0.28]].map(([r, k, x]) => [I['bow3' + s], I['bow3' + s], r, this.v[I['bow3' + s]].clone().multiplyScalar(k).add(V().set(i ? -x : x, 0, x * 0.6))])])], ribbon: [], bang: [], tail: [], ear: [] };
    // 치마 사슬이 놓인 세로 평면(바깥 방향)과, 이 마디부터 밑단까지 남은 길이. 다리·꼬리가 그 평면에서 차지하는 자리 위로 치마가 걸쳐짐
    for (const s of this.soft) if (this.kind[s.i] === 'skirt') {
      let r = s.i, e = s.i; while (this.kind[this.parent[r]] === 'skirt') r = this.parent[r];
      for (let k = B.findIndex((b) => b.p === e); k >= 0; k = B.findIndex((b) => b.p === e)) e = k;
      const o = this.h[e].clone().add(this.v[e]).sub(this.h[r]); o.y = 0; s.out = o.normalize(); s.reach = this.h[e].clone().add(this.v[e]).sub(this.h[s.i]).length();
    }
    // 둘러선 차례대로의 첫 마디. 천은 이어져 있으므로 한 사슬이 들리면 양옆 사슬도 함께 들림 (pull)
    this.ring = ['1_1.L', '2_1.L', '3_1.L', '4_1.L', '5_1', '4_1.R', '3_1.R', '2_1.R', '1_1.R'].map((n) => this.springs.get(I['skirt' + n])); this.ring.forEach((s, k) => { s.ring = k; }); this.up = new Float32Array(9);
    this.over = ['.L', '.R'].flatMap((s) => [[I['leg' + s], I['knee' + s], 0.43, 0.45, 5], [I['knee' + s], I['foot' + s], 0.40, 0.33, 4], [I['foot' + s], I['toe' + s], 0.33, 0.30, 2]]).concat([1, 2, 3, 4].map((k) => [I['tail' + k], I['tail' + (k + 1)], (k > 1 ? info.girth[k * 2 - 4] : 0.36) + UNDER, info.girth[k * 2 - 2] + UNDER, 3]));
    // 공중제비처럼 꼬리가 말려 올라올 때 꼬리지느러미가 치마 밑단에 박히지 않게 (바로 앞 순간의 밑단 자리를 씀)
    for (const s of this.soft) if (/^(tail[56]|fluke)/.test(B[s.i].n)) s.hem = ['skirt5_3', 'skirt4_3.L', 'skirt4_3.R'].flatMap((n) => [[I[n], I[n], 0.50, this.v[I[n]].clone()], [I[n], I[n], 0.45, this.v[I[n]].clone().multiplyScalar(0.3)]]);
    // 꼬리가 피하는 다리: [뼈, 뼈, 굵기, 살펴볼 점의 수, 어느 쪽 다리]. 달릴 때 뒤로 찬 다리가 꼬리를 지나가지 않게 함. 허벅지는 치마 속에서 처음부터 꼬리 뿌리에 닿아 있으므로 보지 않음
    this.legs = ['.L', '.R'].flatMap((s, k) => [[I['knee' + s], I['foot' + s], 0.29, 4], [I['foot' + s], I['toe' + s], 0.33, 2]].map((a) => [...a, k ? -1 : 1]));
    this.body = ['tail2', 'tail3', 'tail4'].flatMap((n, k) => [0, 0.5].map((t, j) => [this.h[I[n]].clone().addScaledVector(this.v[I[n]], t), info.girth[k * 2 + j]]));
    ['tail2', 'tail3', 'tail4', 'tail5'].forEach((n, k) => { this.springs.get(I[n]).girth = [info.girth[k * 2 + 1], info.girth[k * 2 + 2]]; });      // 마디 가운데와 끝의 진짜 굵기
    this.u = { o: V(), y: V(), t: V(), c: V(), q: Q() };
    this.t = { a: V(), b: V(), c: V(), d: V(), e: V(), f: V(), q: Q(), r: Q(), m: new THREE.Matrix4() };
    this.solve(0, true); this.upload();
  }

  // 뒷머리는 가운데일수록 등에 얹혀 덜 흔들리고, 바깥 다발일수록 많이 흔들림
  // 꼬리는 무거운 뿌리(치마 속)가 조금만, 끝으로 갈수록 크게 늦게 따라오며 한두 번 되흔들림. [되돌아가는 힘, 저항, 처짐, 한계 각도]
  // 좌우는 느슨하게(관성), 상하는 TALL 배 단단하고 더 빨리 잦아들게(걸음마다 위아래로 출렁이지 않게)
  tune(name, [a, b, c, lim]) {
    const m = /^hair(\d)_/.exec(name), t = /^tail(\d)/.exec(name);
    if (t) return TAIL[t[1] - 1];
    if (/^fluke/.test(name)) return TAIL[6];
    const f = /^(bang|sidelock)(\d)/.exec(name); if (f) return FRINGE[f[1]][f[2] - 1];
    const k = m ? [0.36, 0.44, 0.85, 1][+m[1]] : 1, j = /^(?:hair\d_|strand|ahoge)(\d)/.exec(name); if (!j) return [a / k, b, c * k, lim * k];
    // 마지막 값: 관성만으로 벌어질 수 있는 각도. 몸이나 옷에 밀릴 때는 lim 까지 벌어짐
    const [st, dr, free] = LOCKS[j[1] - (m ? 1 : 0)], side = /^strand/.test(name), w = m ? [0.34, 0.40, 0.60, 0.68][+m[1]] : side ? 0.48 : 0.6;
    return [a / w * st, dr, c * w, (side ? [30, 16, 13, 11][j[1] - 1] : lim) * k, lim * w * free];      // 옆머리: 뿌리 마디는 가닥이 통째로 어깨를 넘어올 만큼 넉넉히, 아래 마디는 꺾여 보이지 않을 만큼만
  }

  play(id, fade = 0.45) {
    if (id === this.clip) return;
    this.from = this.local.map((q) => q.clone()); this.fromShift = this.shift.clone(); this.mix = fade > 0 ? 0 : 1; this.fade = fade;
    this.clip = id; this.time = 0;
  }

  // 움직임 표에서 이번 순간의 자세
  pose(dt) {
    for (const q of this.local) q.identity();
    this.shift.set(0, 0, 0); this.face = {};
    const c = this.clips[this.clip]; this.wind += ((c ? c.wind || 0 : 0) - this.wind) * Math.min(1, dt * 3);
    if (c) {
      this.time = (this.time + dt) % (c.n / c.fps);
      const f = this.time * c.fps, i = Math.floor(f) % c.n, j = (i + 1) % c.n, u = f - Math.floor(f), nb = c.bones.length;
      for (let k = 0; k < nb; k++) {
        const a = (i * nb + k) * 4, b = (j * nb + k) * 4, q = this.local[c.bones[k]];
        let s = 0; for (let e = 0; e < 4; e++) s += c.q[a + e] * c.q[b + e]; s = s < 0 ? -1 : 1;
        q.set(c.q[a] * (1 - u) + c.q[b] * u * s, c.q[a + 1] * (1 - u) + c.q[b + 1] * u * s, c.q[a + 2] * (1 - u) + c.q[b + 2] * u * s, c.q[a + 3] * (1 - u) + c.q[b + 3] * u * s).normalize();
      }
      const g = (o, k) => c.shift[o * 3 + k];
      this.shift.set(g(i, 0) * (1 - u) + g(j, 0) * u, g(i, 1) * (1 - u) + g(j, 1) * u, g(i, 2) * (1 - u) + g(j, 2) * u);
      const m = c.keys.length; for (let k = 0; k < m; k++) this.face[c.keys[k]] = c.morph[i * m + k] * (1 - u) + c.morph[j * m + k] * u;
    }
    if (this.mix < 1 && this.from) {                          // 앞 동작에서 부드럽게 넘어옴
      this.mix = Math.min(1, this.mix + dt / this.fade);
      const k = this.mix * this.mix * (3 - 2 * this.mix);
      for (let i = 0; i < this.n; i++) this.local[i].copy(this.t.q.copy(this.from[i]).slerp(this.local[i], k));
      this.shift.lerpVectors(this.fromShift, this.shift, k);
      if (this.mix >= 1) this.from = null;
    }
  }

  // 부모부터 차례로 자리를 정함. 흔들리는 뼈는 끝점이 관성으로 뒤따름
  solve(steps, reset = false, still = false) {
    const { a, b, c, d, q, r } = this.t; this.laid = this.pulled = false;
    for (const i of this.order) {
      const p = this.parent[i], X = this.X[i], W = this.W[i];
      if (p < 0) { X.copy(this.off[i]); W.copy(this.local[i]); this.S[i] = this.scale[i]; continue; }
      a.copy(this.off[i]); if (this.kind[i] === 'body' && i === this.id.hips) a.add(this.shift);
      if (this.move.size && this.move.has(i)) a.add(this.move.get(i));
      X.copy(a).multiplyScalar(this.S[p]).applyQuaternion(this.W[p]).add(this.X[p]);
      W.copy(this.W[p]).multiply(this.local[i]); this.S[i] = this.S[p] * this.scale[i];
      if (i === this.id.hips) this.turn(X, W, reset || still);
      if (i === this.id.chest) this.plumb(W);
      if (this.kind[i] === 'knot') W.multiply(q.identity().slerp(this.local[this.lay.tie[0]], this.lay.tie[1]));      // 매듭: 벨트에서 붙은 자리의 천과 같이 돎
      const s = this.springs.get(i);
      if (!s) continue;
      if (i === this.id.tail1) this.aside(X, reset || still);
      if (s.sew) { this.drape(s, X, W, steps, reset || still); continue; }
      const len = s.len * this.S[i]; let edge = 0;
      if (s.guard) { s.gd.copy(s.guard).applyQuaternion(W); s.gr.copy(this.v[i]).applyQuaternion(W).normalize(); edge = s.gr.dot(s.gd) - GUARD; }
      if (s.hang && !reset && !still) W.slerp(this.down, s.hang);
      a.copy(this.v[i]).applyQuaternion(W).normalize();       // 쉬는 방향
      if (reset || still) { s.cur.copy(X).addScaledVector(a, len); s.prev.copy(s.cur); if (s.was) s.was.copy(s.cur); continue; }
      // 꼬리: 저항의 일부(bond)는 공기가 아니라 몸과의 사이에서 생김 → 천천히 움직일 때는 몸을 따라가고, 갑자기 돌거나 멈출 때만 크게 뒤처짐
      const tail = this.kind[i] === 'tail', fly = AIR[this.kind[i]], up = fly ? this.air : 0, bond = this.bond[this.kind[i]], go = bond ? (s.go ??= V()) : null;
      if (go) { s.was ??= s.cur.clone(); d.copy(X).addScaledVector(a, len); go.copy(d).sub(s.was).multiplyScalar(bond * (1 - up) / Math.max(steps, 1)); s.was.copy(d); }
      if (this.side && s.aside) { q.setFromAxisAngle(this.swing, this.side * s.aside); a.applyQuaternion(q); W.premultiply(q); }
      const [stiff_, drag, grav, lim_, free] = s.k, stiff = up ? stiff_ * (1 + (fly[1] - 1) * up) : stiff_, lim = up ? lim_ * (1 + (fly[2] - 1) * up) : lim_; let need = -9;
      if (s.out) { q.identity(); const by = s.ring >= 0 ? this.pull(s.ring) : 0; need = this.lift(s, X); const at = this.tilt(a), g = Math.max(need - at, by); need = Math.max(need, at + Math.min(by, 2 * by - 0.6)); if (g > 0) { a.applyAxisAngle(this.u.t, g); q.setFromAxisAngle(this.u.t, g); } r.copy(q); W.premultiply(r); }
      for (let e = 0; e < steps; e++) {
        b.copy(s.cur).sub(s.prev); if (go) b.sub(go); b.multiplyScalar(1 - drag);
        s.prev.copy(s.cur);
        c.copy(X).addScaledVector(a, len).sub(s.cur).multiplyScalar(stiff * STEP * STEP * 6);
        if (tail) {                                          // 좌우(골반의 가로축)와 나머지를 나눠 셈
          const l = this.t.e.set(1, 0, 0).applyQuaternion(this.W[this.id.hips]), v = b.dot(l) / (1 - drag), f = c.dot(l);
          const [ks, dg] = this.tall; b.multiplyScalar((1 - dg) / (1 - drag)).addScaledVector(l, v * (dg - drag)); c.multiplyScalar(ks).addScaledVector(l, f * (1 - ks));
        }
        if (go) b.add(go);
        s.cur.add(b).add(c); s.cur.y -= grav * STEP * STEP * 6 * len * 0.12;
        if (this.wind > 0.01) { const g = this.wind * WIND[this.kind[i]] * STEP * STEP * len; s.cur.z -= g * (13 + 3.5 * Math.sin(this.clock * 13 + i * 0.7)); s.cur.y += g * 3.2; }
        if (free) {                                          // 머리카락: 관성으로 벌어지는 각도를 먼저 제한하고, 그다음에 몸과 옷에 밀림
          d.copy(s.cur).sub(X).normalize(); const w = Math.acos(THREE.MathUtils.clamp(d.dot(a), -1, 1)), f = free * Math.PI / 180;
          if (w > f) { q.setFromUnitVectors(a, d); q.slerp(r.identity(), 1 - f / w); s.cur.copy(X).addScaledVector(d.copy(a).applyQuaternion(q), len); }
        }
        for (const h of this.hit[this.kind[i]]) this.push(h, s.cur, s.rad);
        if (s.hem) for (const h of s.hem) this.push(h, s.cur, 0.12);
        if (s.cur.y < s.low) { s.prev.y += (s.low - s.cur.y) * 0.4; s.cur.y = s.low; }
        if (s.arm) for (const h of s.arm) this.push(h, s.cur, 0.06);
        if (s.wall !== undefined) this.keep(s); else if (s.front) this.rest(s, X, W, a, len);
        else if (s.guard) {                                  // 옆으로 밀린 만큼(SLIDE 배)은 더 바깥에: 뺨은 둥글어서 옆으로 미끄러지면 살에 파묻힘
          c.copy(s.cur).sub(X); const n = c.dot(s.gd), l = c.addScaledVector(s.gr, -len).addScaledVector(s.gd, edge * len - n).length(), g = edge * len + SLIDE * l - n; if (g > 0) s.cur.addScaledVector(s.gd, g);
        }
        s.cur.sub(X); if (s.out) {                            // 치마: 옆 사슬과 이어진 천이라 옆으로는 조금만 밀리고, 다리 위로는 늘 걸쳐짐
          const l = s.cur.dot(this.u.t), m = len * 0.16; if (Math.abs(l) > m) s.cur.addScaledVector(this.u.t, Math.sign(l) * m - l);
          const g = need - this.tilt(s.cur); if (g > 0) s.cur.applyAxisAngle(this.u.t, g);
        }
        s.cur.setLength(len).add(X);
      }
      d.copy(s.cur).sub(X).normalize();
      const ang = Math.acos(THREE.MathUtils.clamp(d.dot(a), -1, 1)), mx = lim * Math.PI / 180;
      q.setFromUnitVectors(a, d);
      if (ang > mx) { q.slerp(r.identity(), 1 - mx / ang); d.copy(a).applyQuaternion(q); s.cur.copy(X).addScaledVector(d, len); }
      if (s.girth && this.shove(s, X, len)) { d.copy(s.cur).sub(X).normalize(); q.setFromUnitVectors(a, d); }
      W.premultiply(q);
    }
  }

  // 꼬리가 다리를 비키는 각도(side, + 는 캐릭터 왼쪽)와 축(swing). 쉬는 자리의 꼬리에 두 다리가 얼마나 들어왔는지로 정하고, 그만큼 흔들림째 함께 옮겨 늦지 않게 함
  aside(X, reset) {
    const h = this.id.hips, H = this.W[h], S = this.S[h], { b, c, d, e } = this.t, o = this.h[this.id.tail1], need = [0, 0]; e.set(1, 0, 0).applyQuaternion(H);
    for (const [p, rad] of this.body) {
      b.copy(p).sub(o); const l = b.length() * S; b.multiplyScalar(S).applyQuaternion(H).add(X); const arm = DODGE[0] * l + DODGE[1] * Math.max(l - this.v[this.id.tail1].length() * S, 0);
      for (const [i, j, r, n, g] of this.legs) for (let k = 0; k <= n; k++) {
        c.lerpVectors(this.X[i], this.X[j], k / n); d.copy(b).sub(c); const x = d.dot(e), R = (r + rad) * S + CLEAR, w = R * R - d.lengthSq() + x * x; if (w <= 0) continue;
        const over = Math.sqrt(w) + x * g; if (over > 0) need[g > 0 ? 0 : 1] = Math.max(need[g > 0 ? 0 : 1], Math.atan2(over, arm));
      }
    }
    const was = this.side || 0; this.side = reset ? 0 : THREE.MathUtils.clamp(need[1] - need[0], -0.6, 0.6); (this.swing ??= V()).copy(this.v[this.id.tail2]).applyQuaternion(H).cross(e).normalize();
    const g = this.side - was; if (Math.abs(g) < 1e-6 || reset) return;
    this.t.r.setFromAxisAngle(this.swing, g); for (const s of this.soft) if (this.kind[s.i] === 'tail') { for (const p of [s.cur, s.prev]) p.sub(X).applyQuaternion(this.t.r).add(X); if (s.was) s.was.sub(X).applyQuaternion(this.t.r).add(X); }
  }

  // 그래도 다리에 닿은 꼬리 마디를 밀어냄 (끝과 가운데)
  shove(s, X, len) {
    const { b, e, f } = this.t; f.copy(s.cur);             // push 가 c, d 를 씀
    for (const [i, j, r] of this.legs) {
      const h = [i, j, r]; b.lerpVectors(X, s.cur, 0.5); e.copy(b); this.push(h, b, s.girth[0]); s.cur.addScaledVector(b.sub(e), 2); this.push(h, s.cur, s.girth[1]); s.cur.sub(X).setLength(len).add(X);
    }
    return f.distanceToSquared(s.cur) > 1e-10;
  }

  // 허리 리본의 준비. 고리(bowl)와 꼬리 마디(bow1~3)는 천의 무게를 섞지 않은 단단한 조각. 조각마다 치마에 닿는지 볼 점(pts)이 있고, 리본 밑의 치마 겉면은 성긴 격자(cloth)로 앎
  sew(L, B) {
    const v3 = (a) => new THREE.Vector3(...a);
    this.cloth_ = L.cloth.map((a) => { const w = []; for (let k = 3; k < a.length; k += 2) w.push([a[k], a[k + 1]]); return { p: v3(a.slice(0, 3)), w, at: V(), up: V() }; });
    for (const s of this.soft) {
      const l = L.on[s.i]; if (!l) continue;
      const h = this.h[s.i], t = this.v[s.i].clone().normalize(), b = v3(l.b); b.addScaledVector(t, -b.dot(t)).normalize();      // t 길이 방향, b 폭 방향, n 판의 바깥 방향
      const m = /^bow(\d)/.exec(B[s.i].n), pts = l.pts.map((a) => { const p = v3(a.slice(0, 3)); return { r: p.clone().sub(h), gap: a[3], near: this.cloth_.filter((c) => c.p.distanceTo(p) < 0.42) }; });
      s.sew = { t, b, n: t.clone().cross(b), pts, w: l.w, p: h.clone().add(this.v[s.i]), push: Q(), A: Q(), k: m ? TAILS[m[1] - 1] : LOOP, bend: m && BEND[m[1] - 1] };
    }
    const last = (s) => { const c = this.soft.find((q) => this.parent[q.i] === s.i && q.sew); return c ? last(c) : s; };
    for (const s of this.soft) if (s.sew?.w && !this.springs.has(this.parent[s.i])) s.sew.end = last(s).sew;      // 뿌리 마디: 옆으로는 꼬리 끝이 얹힌 자리를 향함
  }

  // 리본 밑 치마 겉면의 지금 자리와 바깥 방향 (치마를 다 계산한 뒤 한 번)
  spread() {
    const { a, b, c } = this.t, [R, C] = this.lay.grid, G = this.cloth_;
    for (const g of G) { g.at.set(0, 0, 0); for (const [k, w] of g.w) g.at.addScaledVector(a.copy(g.p).sub(this.h[k]).multiplyScalar(this.S[k]).applyQuaternion(this.W[k]).add(this.X[k]), w); }
    for (let i = 0; i < R; i++) for (let j = 0; j < C; j++) {
      const at = (y, x) => G[Math.max(0, Math.min(R - 1, y)) * C + Math.max(0, Math.min(C - 1, x))].at;
      b.copy(at(i, j + 1)).sub(at(i, j - 1)); c.copy(at(i + 1, j)).sub(at(i - 1, j)); G[i * C + j].up.crossVectors(c, b).normalize();
    }
  }

  // 점 p 가 치마 겉면에서 바깥으로 떨어진 거리. n 에 그 자리의 바깥 방향을 담음
  above(p, near, n) {
    const { e } = this.t; let s = 0, w = 0; n.set(0, 0, 0);
    for (const g of near) { e.copy(p).sub(g.at); const k = 1 / (e.lengthSq() + 1e-3) ** 2; s += k * e.dot(g.up); w += k; n.addScaledVector(g.up, k); }
    n.normalize(); return s / w;
  }

  drape(s, X, W, steps, calm) {
    const { a, b, c, d, q, r } = this.t, L = s.sew, { t, n } = L, D = Math.PI / 180, len = s.len * this.S[s.i], A = L.A.copy(W), lim = (x, lo, hi) => Math.min(hi, Math.max(lo, x)), put = (ax, g) => A.multiply(q.setFromAxisAngle(ax, g));
    if (!this.laid) { this.laid = true; this.spread(); }
    if (L.w) {                                               // 꼬리: 쉬는 자세가 밑의 치마를 따라감. 옆으로는 뿌리에서만 돌고, 마디마다 치마에 붙거나 들리고 살짝 비틀림
      const [side, inn, out, roll] = L.bend, on = (l, v, w) => { v.set(0, 0, 0); for (const [k, x] of w) v.addScaledVector(b.copy(l.p).sub(this.h[k]).multiplyScalar(this.S[k]).applyQuaternion(this.W[k]).add(this.X[k]), x); return v.sub(X).applyQuaternion(r.copy(A).invert()); };
      if (L.end) { on(L.end, c, L.end.w); d.copy(L.end.p).sub(this.h[s.i]); put(n, lim(SIDE * (Math.asin(c.dot(L.b) / c.length()) - Math.asin(d.dot(L.b) / d.length())), -side * D, side * D)); }
      on(L, c, L.w); const up = Math.atan2(c.dot(n), c.dot(t)); put(L.b, -lim(up < -Math.PI / 2 ? up + 2 * Math.PI : up, -inn * D, out * D));      // 뒤집힌 치마는 바깥으로 젖혀진 것으로 봄
      r.set(0, 0, 0, 0); for (const [k, w] of L.w) { const g = this.W[k], u = r.dot(g) < 0 ? -w : w; r.set(r.x + g.x * u, r.y + g.y * u, r.z + g.z * u, r.w + g.w * u); }
      b.copy(L.b).applyQuaternion(r.normalize()).applyQuaternion(q.copy(A).invert()); put(t, lim(Math.asin(lim(b.dot(n), -1, 1)), -roll * D, roll * D));
    }
    if (calm) L.push.identity(); else L.push.slerp(q.identity(), 1 - Math.exp(-steps * STEP * EASE));
    A.multiply(L.push).normalize(); a.copy(t).applyQuaternion(A);
    const [stiff, drag, free] = L.k;
    if (calm) { s.cur.copy(X).addScaledVector(a, len); s.prev.copy(s.cur); }
    for (let e = calm ? steps : 0; e < steps; e++) {         // 관성: 끝점이 뒤따름
      b.copy(s.cur).sub(s.prev).multiplyScalar(1 - drag); s.prev.copy(s.cur); c.copy(X).addScaledVector(a, len).sub(s.cur).multiplyScalar(stiff * STEP * STEP * 6); s.cur.add(b).add(c);
      if (this.wind > 0.01) { const g = this.wind * WIND.ribbon * STEP * STEP * len * (L.w ? 1 : 0.4); s.cur.z -= g * (13 + 3.5 * Math.sin(this.clock * 13 + s.i * 0.7)); s.cur.y += g * 3.2; }
      s.cur.sub(X).setLength(len).add(X);
    }
    d.copy(s.cur).sub(X).normalize();
    if (L.w && !L.end) { b.copy(L.b).applyQuaternion(A); d.addScaledVector(b, -0.8 * d.dot(b)).normalize(); }      // 아래 마디는 판 안에서 거의 휘지 않음
    q.setFromUnitVectors(a, d); const g = Math.acos(lim(d.dot(a), -1, 1)) / (free * D); if (g > 0.05) q.slerp(r.identity(), 1 - Math.tanh(g) / g);
    W.copy(q).multiply(A).normalize();
    // 치마에 닿은 점이 있으면 조각을 통째로 돌려 밖으로 밀어냄
    for (let e = 0; e < 3; e++) { let hit = false;
      for (const o of L.pts) {
        a.copy(o.r).applyQuaternion(W); b.copy(a).add(X); const g = o.gap - this.above(b, o.near, c); if (g <= 0) continue;
        d.crossVectors(a, c); if (L.w) { b.copy(n).applyQuaternion(W); d.addScaledVector(b, -d.dot(b)); } const l = d.lengthSq(); if (l < 1e-6) continue;
        const x = Math.min(g / Math.sqrt(l), 0.5); q.setFromAxisAngle(d.multiplyScalar(1 / Math.sqrt(l)), x); W.premultiply(q).normalize(); r.copy(A).invert(); L.push.premultiply(r.multiply(q).multiply(A)).normalize(); hit = true;
      }
      if (!hit) break;
    }
    b.copy(t).applyQuaternion(W).multiplyScalar(len).add(X).sub(s.cur); s.cur.add(b); s.prev.add(b);
  }

  turn(X, W, reset) {
    this.tumble(X, W, reset);
    if (W.w * W.w + W.y * W.y < 0.15) return;                // 거꾸로 선 순간에는 정해지지 않음
    const yaw = 2 * Math.atan2(W.y, W.w); let dy = yaw - (this.yaw ?? yaw); this.yaw = yaw; dy = Math.atan2(Math.sin(dy), Math.cos(dy));
    if (reset || Math.abs(dy) < 1e-6 || Math.abs(dy) > 0.6) return;
    this.whirl(dy, (k) => WITH[k] || 0, X);
  }

  // 몸이 거꾸로 돌거나 높이 뛰는 중인지(air)를 살피고, 그동안은 앞뒤·좌우로 구르는 만큼 치마와 꼬리를 함께 돌림
  tumble(X, W, reset) {
    const { q, r } = this.t, P = (this.hip ??= { q: W.clone(), x: X.clone(), go: V(), dq: V() }), dt = this.dt || STEP, sm = THREE.MathUtils.smoothstep;
    P.go.copy(X).sub(P.x); P.x.copy(X); if (reset) { P.q.copy(W); P.go.set(0, 0, 0); this.air = 0; return; }
    const go = Math.max(sm(W.x * W.x + W.z * W.z, 0.06, 0.2), sm(Math.abs(P.go.y) / dt, 2.5, 5)); this.air += (go - this.air) * Math.min(1, dt * (go > this.air ? 20 : 3)); if (this.air < 1e-3) this.air = 0;
    q.copy(W).multiply(r.copy(P.q).invert()); P.q.copy(W); if (q.w < 0) q.set(-q.x, -q.y, -q.z, -q.w);
    const s = Math.hypot(q.x, q.y, q.z), g = 2 * Math.atan2(s, q.w); if (!this.air || g > 1.2) return;
    const d = P.dq.set(q.x, 0, q.z).multiplyScalar(s > 1e-9 ? g / s : 0), l = d.length(); if (l > 1e-9) d.multiplyScalar(1 / l); else d.set(1, 0, 0);
    for (const s of this.soft) { const k = AIR[this.kind[s.i]]; if (!k) continue; const f = k[0] * this.air; q.setFromAxisAngle(d, l * f); for (const p of [s.cur, s.prev]) p.addScaledVector(P.go, f).sub(X).applyQuaternion(q).add(X); }
  }

  // 머리카락이 늘어지는 기준 방향: 가슴이 향하는 쪽을 보되, 앞뒤·좌우로 숙인 만큼은 절반만 따라감 (거꾸로 설 때는 몸 그대로)
  plumb(W) {
    const { a, b, q } = this.t; a.set(0, 1, 0).applyQuaternion(W); b.set(0, 0, 1).applyQuaternion(W);
    this.down.copy(W); if (b.x * b.x + b.z * b.z > 0.05) this.down.slerp(q.setFromAxisAngle(a.set(0, 1, 0), Math.atan2(b.x, b.z)), 0.5 * (1 - THREE.MathUtils.smoothstep(W.x * W.x + W.z * W.z, 0.12, 0.30)));
  }

  // 흔들리는 것들을 세로축 둘레로 돌림
  whirl(dy, part, X) {
    const { b, q } = this.t; b.set(0, 1, 0);
    for (const s of this.soft) { q.setFromAxisAngle(b, dy * part(this.kind[s.i])); s.cur.sub(X).applyQuaternion(q).add(X); s.prev.sub(X).applyQuaternion(q).add(X); }
  }

  // 보는 사람이 캐릭터를 돌림(화면을 끌거나 자동 회전): 화면 기준으로는 몸이 도는 것이므로 꼬리·머리카락·치마가 관성으로 뒤에 남음
  spin(d) { if (Math.abs(d) > 1e-5) this.whirl(Math.max(-0.35, Math.min(0.35, d)), (k) => 1 - (WITH[k] || 0), this.X[this.id.hips]); }

  // 치마 사슬의 평면에서, 아래를 0 으로 잰 바깥쪽 벌어짐 각도
  tilt(d) { return Math.atan2(d.dot(this.u.o), -d.dot(this.u.y)); }

  // 다리와 꼬리에 걸리지 않는 가장 작은 벌어짐 각도 (천이 다리 위에 팽팽하게 걸쳐진 상태). 다리가 아무리 빨리 올라와도 치마는 늘 그 위에 있음
  lift(s, X) {
    const H = this.W[this.id.hips], S = this.S[this.id.hips], { o, y, t, c } = this.u, gap = 0.36; let need = -9;
    o.copy(s.out).applyQuaternion(H); y.set(0, 1, 0).applyQuaternion(H); t.crossVectors(o, y);
    for (const [i, j, r0, r1, n] of this.over) for (let k = 0; k <= n; k++) {
      const w = k / n, R = (r0 * (1 - w) + r1 * w) * S; c.lerpVectors(this.X[i], this.X[j], w).sub(X);
      const l = Math.abs(c.dot(t)) / (R + gap); if (l >= 1) continue;
      const m = R * Math.sqrt(1 - l * l), p = c.dot(o), q = -c.dot(y), D = Math.hypot(p, q), far = s.reach * S + m;
      if (D > far || (p < 0 && q < 0)) continue;
      const g = Math.atan2(p, q) + (D <= m ? Math.PI / 2 : Math.asin(m / D)), base = this.base ?? 0.45, f = Math.min(1, (far - D) / (0.35 * S));
      need = Math.max(need, f < 1 ? Math.min(g, base + (g - base) * f) : g);
    }
    return need;
  }

  // 이웃한 사슬이 다리에 들린 만큼의 일부 (k 번째 사슬). 사슬 사이의 천이 다리의 둥근 옆을 파고들지 않게 함
  pull(k) {
    const U = this.up, n = this.ring.length;
    if (!this.pulled) {
      this.pulled = true; const h = this.id.hips, { e, f } = this.t, G = this.ring.map((s) => { f.copy(this.off[s.i]).multiplyScalar(this.S[h]).applyQuaternion(this.W[h]).add(this.X[h]); const g = this.lift(s, f); return Math.max(0, g - this.tilt(e.copy(this.v[s.i]).applyQuaternion(this.W[h]).normalize())); });
      for (let i = 0; i < n; i++) U[i] = Math.max(...PULL.flatMap((w, j) => [w * G[(i + j + 1) % n], w * G[(i + n - j - 1) % n]]));
    }
    return U[k];
  }

  push([i, j, rad, off], p, extra) {
    const { c, d } = this.t, A = this.X[i], s = this.S[i];
    if (off) c.copy(off).multiplyScalar(s).applyQuaternion(this.W[i]).add(A);
    else { d.copy(this.X[j]).sub(A); const t = THREE.MathUtils.clamp(c.copy(p).sub(A).dot(d) / Math.max(d.lengthSq(), 1e-9), 0, 1); c.copy(A).addScaledVector(d, t); }
    d.copy(p).sub(c); const l = d.length(), R = rad * s + extra;
    if (l < R && l > 1e-6) p.copy(c).addScaledVector(d, R / l);
  }

  keep(s) {
    const h = this.id.hips, { c, r } = this.t, w = s.wall * this.S[h];
    c.copy(s.cur).sub(this.X[h]).applyQuaternion(r.copy(this.W[h]).invert());
    if (c.z > w) { c.z = w; s.cur.copy(c.applyQuaternion(this.W[h]).add(this.X[h])); }
  }

  // 옷 앞면 격자에서 이 자리의 깊이
  face_(x, y) {
    const G = this.cloth, u = Math.min(Math.abs(x) / G.step, G.nx - 1.001), v = (G.top - y) / G.step; if (v < 0 || v > G.ny - 1.001) return -9;
    const i = Math.floor(u), j = Math.floor(v), f = u - i, g = v - j, z = (a, b) => G.z[b * G.nx + a];
    return (z(i, j) * (1 - f) + z(i + 1, j) * f) * (1 - g) + (z(i, j + 1) * (1 - f) + z(i + 1, j + 1) * f) * g;
  }

  rest(s, X, W, a, len) {
    const h = this.id.chest, S = this.S[h], { c, d, q, r, e } = this.t; let need = 0;
    r.copy(this.W[h]).invert(); d.copy(s.cur).sub(X).normalize(); q.setFromUnitVectors(a, d);
    for (const [v, gap] of s.front) {
      const l = v.length(); c.copy(v).multiplyScalar(S).applyQuaternion(W).applyQuaternion(q).add(X).sub(this.X[h]).applyQuaternion(r).divideScalar(S);
      need = Math.max(need, (this.face_(c.x, c.y) + gap - c.z) * Math.min(1.6, s.len / l));
    }
    if (need > 0) s.cur.add(e.set(0, 0, Math.min(need, 0.6) * S).applyQuaternion(this.W[h]));
  }

  // 한 프레임. still: 흔들림 없이 자세 그대로
  update(dt, extra, still = false) {
    this.clock += dt; this.dt = dt; this.pose(dt); if (extra) extra(this);
    this.acc = Math.min(this.acc + dt, STEP * 5); const k = Math.floor(this.acc / STEP); this.acc -= k * STEP;
    this.solve(k, false, still); this.upload();
  }

  settle(view = '') {                                        // 기본 자세. view: 원본 삼면도 front/side/back 의 자세
    for (const q of this.local) q.identity(); this.shift.set(0, 0, 0); this.move.clear();
    for (const [i, q, o] of this.poses[view] || []) { this.local[i].copy(q); if (o.lengthSq() > 0) this.move.set(i, o); }
    this.solve(0, true); this.upload(); this.move.clear();
  }

  upload() {
    const { m } = this.t, D = this.data;
    for (let i = 0; i < this.n; i++) {
      const s = this.S[i]; m.makeRotationFromQuaternion(this.W[i]); const e = m.elements, X = this.X[i], h = this.h[i];
      for (let r = 0; r < 3; r++) { const x = e[r] * s, y = e[4 + r] * s, z = e[8 + r] * s, o = i * 12 + r * 4; D[o] = x; D[o + 1] = y; D[o + 2] = z; D[o + 3] = X.getComponent(r) - (x * h.x + y * h.y + z * h.z); }
    }
    this.tex.needsUpdate = true;
  }
}
