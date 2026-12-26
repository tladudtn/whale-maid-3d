"""프리셋 동작(Mesh2Motion / Quaternius, CC0)을 우리 뼈대로 옮김

한 프레임(Pose)은 몸통·팔의 부모 기준 회전 + 골반 이동 + 발목 자리·발 회전·무릎 방향. 다리는 마지막에 발목 자리에서 거꾸로 풀어
비율이 달라도 발이 바닥에서 미끄러지거나 파묻히지 않게 함. 소매와 손이 치마·머리를 뚫는 자리는 팔을 어깨에서 돌려 비켜 줌
"""
import json
import os
import struct

import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.spatial.transform import Rotation as Ro

import outfit
import rig
from geo import *

RAW = 'data/presets/'
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)
I3 = np.eye(3)
SIDES = (('.L', '_l', 1), ('.R', '_r', -1))
UP = {'hips': ('pelvis',), 'spine': ('spine_01', 'spine_02'), 'chest': ('spine_03',), 'neck': ('neck_01',), 'head': ('head',)}
ARM = {'shoulder': 'clavicle', 'arm': 'upperarm', 'elbow': 'lowerarm', 'hand': 'hand'}
FING = {f'{a}{i}': f'{b}_0{i}' for a, b in (('thumb', 'thumb'), ('index', 'index'), ('middle', 'middle'), ('ring', 'ring'), ('little', 'pinky')) for i in (1, 2, 3)}


class Clip:
    """압축을 푼 GLB 하나 (뼈 계층, 쉬는 자세, 시간 t 의 자세)"""
    def __init__(self, name):
        d = open(f'{RAW}{name}.glb', 'rb').read(); n = struct.unpack('<I', d[12:16])[0]; self.j = j = json.loads(d[20:20 + n]); self.b = d[28 + n:]
        N = j['nodes']; self.par = [-1] * len(N)
        for i, q in enumerate(N):
            for c in q.get('children', []): self.par[c] = i
        self.id = {q.get('name', str(i)): i for i, q in enumerate(N)}
        self.T, self.R = np.array([q.get('translation', [0, 0, 0]) for q in N], float), np.array([q.get('rotation', [0, 0, 0, 1]) for q in N], float)
        a = j['animations'][0]; self.ch = []
        for c in a['channels']:
            s = a['samplers'][c['sampler']]
            if c['target']['path'] in ('translation', 'rotation'):
                self.ch.append((c['target']['node'], c['target']['path'], self.acc(s['input']).ravel(), self.acc(s['output']), s.get('interpolation', 'LINEAR')))
        self.dur = max(float(c[2][-1]) for c in self.ch)
        self.order, st = [], [i for i, p in enumerate(self.par) if p < 0]
        while st:
            i = st.pop(); self.order.append(i); st += N[i].get('children', [])
        self.rest = self.world(None)

    def acc(self, i):
        a = self.j['accessors'][i]; v = self.j['bufferViews'][a['bufferView']]; o = v.get('byteOffset', 0) + a.get('byteOffset', 0); t = CT[a['componentType']]; n = NC[a['type']]; w = np.dtype(t).itemsize * n; st = v.get('byteStride') or w
        r = np.frombuffer(self.b, np.uint8)[o:o + st * (a['count'] - 1) + w]
        r = np.stack([np.frombuffer(r[k * st:k * st + w].tobytes(), t) for k in range(a['count'])]).astype(float)
        return r / np.iinfo(t).max if a.get('normalized') else r

    def world(self, t):
        """-> (회전 [뼈, 3, 3], 자리 [뼈, 3])"""
        T, R = self.T.copy(), self.R.copy()
        if t is not None:
            for n, p, ti, v, ip in self.ch:
                if len(ti) == 1:
                    x = v[0]
                else:
                    k = int(np.clip(np.searchsorted(ti, t, 'right') - 1, 0, len(ti) - 2)); u = 0.0 if ip == 'STEP' else float(np.clip((t - ti[k]) / max(ti[k + 1] - ti[k], 1e-9), 0, 1)); a, b = v[k], v[k + 1]
                    if p == 'rotation':
                        b = -b if a @ b < 0 else b
                        x = a * (1 - u) + b * u; x = x / np.linalg.norm(x)
                    else:
                        x = a * (1 - u) + b * u
                (T if p == 'translation' else R)[n] = x
        m = Ro.from_quat(R).as_matrix(); W, P = np.zeros((len(T), 3, 3)), np.zeros((len(T), 3))
        for i in self.order:
            p = self.par[i]; W[i], P[i] = (m[i], T[i]) if p < 0 else (W[p] @ m[i], P[p] + W[p] @ T[i])
        return W, P


def slerp(a, b, k):
    r = Ro.from_matrix(a.T @ b).as_rotvec()
    return a @ Ro.from_rotvec(r * k).as_matrix()


def damp(m, k):
    return Ro.from_rotvec(Ro.from_matrix(m).as_rotvec() * k).as_matrix()


class Pose:
    """R: 부모 기준 회전(몸통·팔·발끝), shift: 골반 이동(px), A: 발목 자리(px, 쉬는 자리에서 옮긴 양), F: 발의 월드 회전, N: 무릎이 접히는 축(왼쪽 = +x), m: 표정
    무릎이 향하는 쪽은 (골반 -> 발목) x N. 향하는 쪽을 바로 적어 두면, 다리를 높이 접어 발목이 그쪽에 올 때 무릎이 뒤로 뒤집힘"""
    def __init__(self, R, shift, A, F, N, m=None):
        self.R, self.shift, self.A, self.F, self.N, self.m = R, np.asarray(shift, float), A, F, N, dict(m or {})

    def mix(self, o, k):
        if k <= 0: return self
        if k >= 1: return o
        R = {b: slerp(self.R.get(b, I3), o.R.get(b, I3), k) for b in set(self.R) | set(o.R)}
        L = lambda a, b: {s: a[s] * (1 - k) + b[s] * k for s in a}
        return Pose(R, self.shift * (1 - k) + o.shift * k, L(self.A, o.A), {s: slerp(self.F[s], o.F[s], k) for s in self.F}, L(self.N, o.N), {q: self.m.get(q, 0) * (1 - k) + o.m.get(q, 0) * k for q in set(self.m) | set(o.m)})


class Retarget:
    def __init__(self, M):
        self.M, self.K, self.P = M, M.K, M.P; self.WT = M.world(M.T); self.par = {b.name: b.parent for b in M.K.bones}
        P = self.P; self.leg = (np.linalg.norm(P('knee.L') - P('leg.L')) + np.linalg.norm(P('foot.L') - P('knee.L'))) / SXY_
        # 신발 밑창에서 바닥에 닿는 점들 (발목 기준): 뒤꿈치, 발볼, 앞코(발끝 뼈를 따라감)
        a = P('foot.L'); q = lambda d, y=945.0: rig.W3(np.array([54.0, y, d])) - a
        self.sole = (q(885), q(826)); self.tip, self.toe = q(781) - (P('toe.L') - a), P('toe.L') - a

    # ---------------------------------------------------------------- 프리셋 -> Pose 목록
    def take(self, name, n=None, t0=0.0, t1=None, fps=30, stride=(1, 1, 1), hips=(1, 1, 1), spread=0.0, torso=1.0, head=1.0, arm=1.0, finger=.8, flip=False, loop=True, air=1.0, travel=1.0, pelvis=1.0):
        """stride: 발 움직임 배율(옆, 위, 앞뒤), hips: 골반 이동 배율, spread: 팔을 옆으로 더 벌리는 각도, flip: 좌우를 바꿈,
        air: 뛰어오른 높이 배율(자세는 그대로), travel: 자리를 옮겨 다니는 정도(골반의 느린 이동 배율),
        pelvis: 골반이 돌고 기우는 정도 (짧은 다리에는 원본의 큰 골반 회전이 과함)"""
        c = Clip(name); t1 = c.dur if t1 is None else t1; n = n or int(round((t1 - t0) * fps)); ts = t0 + (t1 - t0) * np.arange(n) / (n if loop else max(n - 1, 1))
        W0, P0 = c.rest; g = c.id; L = np.linalg.norm(P0[g['calf_l']] - P0[g['thigh_l']]) + np.linalg.norm(P0[g['foot_l']] - P0[g['calf_l']]); k = self.leg / L
        out = []; roam = np.array([(c.world(t)[1][g['pelvis']] - P0[g['pelvis']]) * [1, 0, 1] for t in ts]); roam = gaussian_filter1d(roam, fps * .28, axis=0, mode='wrap' if loop else 'nearest') * (travel - 1)
        for i_, t in enumerate(ts):
            W, P = c.world(t); D = lambda b: W[g[b]] @ W0[g[b]].T; py = max(P[g['pelvis']][1] - P0[g['pelvis']][1], 0) * (1 - air); off = roam[i_] - [0, py, 0]
            X = np.diag([-1.0, 1, 1]) if flip else I3; sw = (lambda s: '_r' if s == '_l' else '_l') if flip else (lambda s: s); D_ = lambda b: X @ D(b) @ X
            G = {}
            for b, src in UP.items():
                G[b] = D_(src[0]) if len(src) == 1 else slerp(D_(src[0]), D_(src[1]), .5)
            if torso != 1 or head != 1:                      # 골반에 대한 등뼈의 굽힘, 가슴에 대한 머리의 움직임을 줄이거나 키움
                rel = {b: G[p].T @ G[b] for b, p in (('spine', 'hips'), ('chest', 'spine'), ('neck', 'chest'), ('head', 'neck'))}
                for b, p, q in (('spine', 'hips', torso), ('chest', 'spine', torso), ('neck', 'chest', head), ('head', 'neck', head)): G[b] = G[p] @ damp(rel[b], q)
            old = {'chest': D_('spine_03')}; G['hips'] = damp(G['hips'], pelvis)
            for s, e, sg in SIDES:
                for b, a in ARM.items(): G[b + s] = G['chest'] @ damp(old['chest'].T @ D_(a + sw(e)), 1.0) @ self.WT[b + s]
                if spread:                                   # 내린 팔일수록 더 벌림
                    u = unit(G['arm' + s] @ (self.P('elbow' + s) - self.P('arm' + s))); w = float(smooth(.15, .85, -(G['chest'].T @ u)[1])); r = G['chest'] @ rig.rot([0, 0, 1], spread * w * sg) @ G['chest'].T
                    for b in ('arm', 'elbow', 'hand'): G[b + s] = r @ G[b + s]
                for b, a in FING.items():                    # 마디마다 바로 앞 마디에 대해 줄임. 손에 대해 한꺼번에 줄이면, 주먹처럼 합쳐서 180도 넘게 굽은 손끝이 거꾸로 꺾임
                    q, r = ('hand', 'hand') if b[-1] == '1' else (f'{b[:-1]}{int(b[-1]) - 1}', FING[f'{b[:-1]}{int(b[-1]) - 1}'])
                    G[b + s] = G[q + s] @ self.WT[q + s].T @ damp(D_(r + sw(e)).T @ D_(a + sw(e)), finger * (.6 if b.startswith('thumb') else 1)) @ self.WT[b + s]
                G['toe' + s] = D_('ball' + sw(e))
            sh = X @ (P[g['pelvis']] - P0[g['pelvis']] + off) * k * np.array(hips); A, F, N = {}, {}, {}
            for s, e, sg in SIDES:
                e = sw(e); f = 'foot' + e; F[s] = D_(f); a = X @ (P[g[f]] - P0[g[f]] + off); y = P0[g[f]][1]
                b = [np.array([0, -y, -.05]), np.array([0, -y, P0[g['ball' + e]][2] - P0[g[f]][2]])]; tp = P0[g['ball_leaf' + e]] - P0[g['ball' + e]]; bl = P0[g['ball' + e]] - P0[g[f]]
                low = min([(F[s] @ q)[1] for q in b] + [(F[s] @ bl + D_('ball' + e) @ (tp + [0, -.012, 0]))[1]]); c_ = max(P[g[f]][1] + low - py, 0) * k      # 원본 발바닥이 바닥에서 뜬 높이
                ground = c_ * stride[1] - self.low(F[s], G['toe' + s]) / SXY_ - self.P('foot' + s)[1] / SXY_; w = float(smooth(.06, .30, P[g[f]][1] + low - py))      # 바닥 근처: 밑창 높이를 맞춤, 공중: 골반과의 관계를 그대로
                A[s] = np.array([a[0] * k * stride[0], ground * (1 - w) + a[1] * k * stride[1] * w, a[2] * k * stride[2]])
                N[s] = D_('thigh' + e) @ np.array([1.0, 0, 0])
            R = {b: G[b] if self.par[b] == 'root' else G[self.par[b]].T @ G[b] for b in G if not b.startswith('toe')}
            for s, _, _ in SIDES: R['toe' + s] = F[s].T @ G['toe' + s]
            out.append(Pose(R, sh, A, F, N))
        # 무릎이 접히는 축: 프리셋에 한두 프레임 튀는 곳이 있어(백덤블링의 오른 허벅지가 한 프레임에 56도 비틀림), 골반에서 본 값을 시간으로 고름
        mode = 'wrap' if loop else 'nearest'
        for s, _, _ in SIDES:
            x = np.array([p.R['hips'].T @ p.N[s] for p in out]); x = gaussian_filter1d(median_filter(x, (5, 1), mode=mode), 1.0, axis=0, mode=mode)
            for p, v in zip(out, x): p.N[s] = p.R['hips'] @ unit(v)
        return out

    def low(self, F, T):
        """발목에서 본, 신발 밑창의 가장 낮은 점 높이(단위)"""
        return min([(F @ q)[1] for q in self.sole] + [(F @ self.toe + T @ self.tip)[1]])

    # ---------------------------------------------------------------- 관절 자리
    def fk(self, p):
        """-> (월드 회전, 관절 자리) 단위: 모델"""
        G, X = {'root': I3}, {'root': self.P('root') * 0}
        for b in self.K.bones:
            n = b.name
            if n == 'root' or n.startswith(('leg', 'knee', 'foot', 'toe')) or (n not in p.R and b.kind != 'body'): continue
            q = b.parent; G[n] = G[q] @ p.R.get(n, I3)
            X[n] = self.P(n) + p.shift * SXY_ if n == 'hips' else X[q] + G[q] @ (self.P(n) - self.P(q))
        return G, X

    def pushes(self, G, X):
        """팔·손의 점들이 치마·몸통·머리 안에 든 깊이가 가장 큰 곳 -> {쪽: (점, 밀 방향, 깊이)}"""
        out = {}; loc = lambda b, x: G[b].T @ (x - X[b]) + self.P(b)
        for s, _, sg in SIDES:
            E, H_ = X['elbow' + s], X['hand' + s]; hd = X['middle1' + s]; tip = hd + G['middle1' + s] @ (self.P('middle3' + s) - self.P('middle1' + s))
            best = (0, None, None)
            for x, r in [(E * (1 - u) + H_ * u, q) for u, q in ((.0, 25), (.35, 27), (.7, 27), (1.0, 25))] + [(hd, 19), (tip, 15)]:
                q = loc('hips', x); y = (np.clip(945 - q[1] / SXY_, 0, 945)); t = (y - outfit.WAIST) / (outfit.HEM - outfit.WAIST)
                if -.15 < t < 1.12:                          # 치마 (앞치마 프릴까지)
                    tc = np.clip(t, 0, 1); a, b = (float(outfit.hw_(tc)) + r + 9) * SXY_, (float(outfit.fd_(tc) if q[2] > 0 else outfit.bd_(tc)) + r + 11) * SXY_; e = np.hypot(q[0] / a, q[2] / b)
                    if e < 1:
                        n = unit(np.array([q[0] / a ** 2 + sg * 1e-6, 0, q[2] / b ** 2])); d = (1 - e) / max(np.hypot(n[0] / a, n[2] / b), 1e-9)
                        if d > best[0]: best = (d, x, G['hips'] @ n)
                q = loc('chest', x); y = 945 - q[1] / SXY_
                if 372 < y < 510:                            # 가슴과 앞치마 프릴
                    a, b = (70 + r * .8) * SXY_, (58 + r * .8) * SXY_; e = np.hypot(q[0] / a, q[2] / b)
                    if e < 1:
                        n = unit(np.array([q[0] / a ** 2 + sg * 1e-6, 0, max(q[2], .02) / b ** 2])); d = (1 - e) / max(np.hypot(n[0] / a, n[2] / b), 1e-9)
                        if d > best[0]: best = (d, x, G['chest'] @ n)
                q = loc('head', x); c = rig.W3(np.array([0, 226.0, 862.0])); v = (q - c) / np.array([1.0, 1.04, .95]); l = np.linalg.norm(v); d = (119 + r) * SXY_ - l
                if d > best[0]: best = (d, x, G['head'] @ unit(v))
                c0, c1 = (rig.W3(np.array([z * sg, y_, d_])) for z, y_, d_ in ((104, 250, 874), (186, 266, 912))); u = np.clip((q - c0) @ (c1 - c0) / ((c1 - c0) @ (c1 - c0)), 0, 1); v = q - c0 - (c1 - c0) * u; l = np.linalg.norm(v); d = (20 + r) * SXY_ - l
                if d > best[0]: best = (d, x, G['head'] @ unit(v + np.array([0, 0, .02])))      # 지느러미 귀
            if best[1] is not None: out[s] = best
        return out

    def clear(self, ps, loop=True, sigma=1.6, rounds=3):
        """소매·손이 치마, 몸통, 머리, 귀를 뚫지 않게 어깨에서 돌려 비킴. 돌린 양은 시간으로 부드럽게"""
        for it in range(rounds):
            V = {s: np.zeros((len(ps), 3)) for s, _, _ in SIDES}
            for i, p in enumerate(ps):
                q = p
                for _ in range(7):
                    G, X = self.fk(q); B = self.pushes(G, X)
                    if not B: break
                    R = dict(q.R)
                    for s, (d, x, n) in B.items():
                        r = x - X['arm' + s]; ax = np.cross(r, n); l = np.linalg.norm(ax)
                        if l < 1e-6: continue
                        a = min(d / max(np.linalg.norm(r) * l / np.linalg.norm(r), 1e-6), .25); C = Ro.from_rotvec(ax / l * a).as_matrix(); par = G['shoulder' + s]
                        R['arm' + s] = par.T @ C @ par @ R['arm' + s]; V[s][i] = Ro.from_matrix(C @ Ro.from_rotvec(V[s][i]).as_matrix()).as_rotvec()
                    q = Pose(R, q.shift, q.A, q.F, q.N, q.m)
            if max(np.abs(v).max() for v in V.values()) < 1e-3: break
            # 가장 많이 비킨 값을 놓치지 않도록, 앞뒤로 조금 넓혀서 부드럽게
            for s in V:
                v = V[s]; m = np.linalg.norm(v, axis=1); w = np.stack([np.roll(m, j) if loop else np.r_[np.full(max(j, 0), 0), m, np.full(max(-j, 0), 0)][max(-j, 0):max(-j, 0) + len(m)] for j in range(-2, 3)]).max(0)
                v = gaussian_filter1d(v, sigma, axis=0, mode='wrap' if loop else 'nearest'); mm = np.linalg.norm(v, axis=1); w = gaussian_filter1d(w, sigma, mode='wrap' if loop else 'nearest'); V[s] = v * (np.where(mm > 1e-6, w / np.maximum(mm, 1e-6), 0).clip(0, 2.0))[:, None]
            new = []
            for i, p in enumerate(ps):
                G, _ = self.fk(p); R = dict(p.R)
                for s in V:
                    par = G['shoulder' + s]; R['arm' + s] = par.T @ Ro.from_rotvec(V[s][i]).as_matrix() @ par @ R['arm' + s]
                new.append(Pose(R, p.shift, p.A, p.F, p.N, p.m))
            ps = new
        return ps

    def solve(self, p):
        """Pose -> (회전 {뼈: 3x3}, 골반 이동 px, 표정)"""
        R = dict(p.R); h = R.get('hips', I3); shift = p.shift * SXY_
        for s, _, _ in SIDES:
            a, b, c = self.P('leg' + s), self.P('knee' + s), self.P('foot' + s); root = self.P('hips'); hip = root + shift + h @ (a - root); tgt = c + p.A[s] * SXY_
            L1, L2 = np.linalg.norm(b - a), np.linalg.norm(c - b); d = tgt - hip; D = np.linalg.norm(d); d = d / D; D2 = min(D, (L1 + L2) * .9985)
            q = (L1 ** 2 + D2 ** 2 - L2 ** 2) / (2 * L1 * D2); f = unit(np.cross(d, p.N[s])); u = d * q + f * np.sqrt(max(1 - q * q, 0)); low = unit(d * D2 - u * L1)
            # 허벅지: 쉬는 자세의 앞쪽이 무릎 방향을 보도록 비틂까지 맞춤
            ax = unit(np.cross(u, f)) if np.linalg.norm(np.cross(u, f)) > 1e-6 else h[:, 0] * -1; fr = lambda t, x: np.stack([x, t, np.cross(x, t)], 1)
            r0 = lambda t: fr(t, unit(np.cross(t, np.array([0, 0, 1.0])))); A = fr(u, ax) @ r0(unit(b - a)).T; B = fr(low, ax) @ r0(unit(c - b)).T
            R['leg' + s] = h.T @ A; R['knee' + s] = A.T @ B; R['foot' + s] = B.T @ p.F[s]
        return R, p.shift, p.m

    def calm(self, ps, sigma, bones=('shoulder', 'arm', 'elbow', 'hand'), loop=True):
        """프리셋에서 한두 프레임 사이에 튀는 회전을 시간으로 부드럽게 (쿼터니언 가우스 평균)"""
        for b in [n for n in ps[0].R if n.split('.')[0] in bones]:
            q = Ro.from_matrix(np.array([p.R[b] for p in ps])).as_quat()
            for i in range(1, len(q)):
                if q[i] @ q[i - 1] < 0: q[i] *= -1
            if loop and q[0] @ q[-1] < 0: continue
            q = gaussian_filter1d(q, sigma, axis=0, mode='wrap' if loop else 'nearest'); m = Ro.from_quat(q / np.linalg.norm(q, axis=1, keepdims=True)).as_matrix()
            for p, x in zip(ps, m): p.R[b] = x
        return ps

    def reach(self, ps, loop=True):
        """다리가 닿지 않는 순간에는 골반을 조금 낮춤 (시간으로 부드럽게)"""
        need = np.zeros(len(ps)); lim = self.leg * .994
        for i, p in enumerate(ps):
            h = p.R.get('hips', I3)
            for s, _, _ in SIDES:
                hip = self.P('hips') + p.shift * SXY_ + h @ (self.P('leg' + s) - self.P('hips')); d = (self.P('foot' + s) + p.A[s] * SXY_ - hip) / SXY_; r = np.hypot(d[0], d[2]); y = -d[1]
                if r < lim and y > 0: need[i] = max(need[i], y - np.sqrt(lim ** 2 - r ** 2))
        w = np.stack([np.roll(need, j) for j in range(-2, 3)]).max(0) if loop else need
        w = gaussian_filter1d(w, 1.5, mode='wrap' if loop else 'nearest')
        return [Pose(p.R, p.shift - [0, w[i], 0], p.A, p.F, p.N, p.m) for i, p in enumerate(ps)], float(need.max())


SXY_ = rig.SXY


def join(parts, over=9):
    """이어 붙이기. parts: [Pose 목록]. 앞뒤 over 프레임을 겹쳐 부드럽게 넘어감"""
    out = list(parts[0])
    for q in parts[1:]:
        n = min(over, len(out), len(q)); a = out[-n:]; out = out[:-n]
        for i in range(n):
            k = (i + 1) / (n + 1); out.append(a[i].mix(q[i], k * k * (3 - 2 * k)))
        out += q[n:]
    return out


def close(ps, over=9):
    """끝에서 처음으로 부드럽게 되돌아가도록 끝 over 프레임을 처음과 겹침"""
    n = over; head = ps[:n]; tail = ps[-n:]; out = []
    for i in range(n):
        k = (i + 1) / (n + 1); out.append(tail[i].mix(head[i], k * k * (3 - 2 * k)))
    return out + ps[n:-n]
