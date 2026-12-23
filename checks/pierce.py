"""꼬리가 치마를 뚫는지 검사. 꼬리 겉면의 점에서 치마 축 쪽으로 선을 그어, 축에 닿기 전에 치마를 만나면 그 점은 치마 밖 = 뚫고 나온 것
python checks/pierce.py            기본 자세와 삼면도 자세
python checks/pierce.py web        웹 뷰어의 모든 동작 (흔들림 계산 포함)
python checks/pierce.py mmd build/light.pkl    MMD 물리로 서 있기 -> 손 흔들기 -> 춤 -> 인사
python checks/pierce.py vrm build/lite.pkl     VRM 흔들림 (허리 비틀기, 다리 들기, 빠른 회전)"""
import _path
import pickle, sys
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
import rig
from geo import *
SX = rig.SXY
Z0 = (NECK_D - 846.0) * SX


FRINGE = ('bangC', 'bangL', 'bangR', 'sideL', 'sideR', 'ahoge')


def fringe(P, ids=FRINGE):
    """앞머리·구레나룻·바보털 조각을 검사용 한 덩어리로"""
    ms = [m for k in ids for m in P[k]]; n = np.cumsum([0] + [len(m.v) for m in ms]); r = Mesh(np.concatenate([m.v for m in ms]), None, np.concatenate([m.tri() + a for m, a in zip(ms, n)]), name='fringe')
    r.bi, r.bw = np.concatenate([m.bi for m in ms]), np.concatenate([m.bw for m in ms]); r.mats = ['hair']; r.tm = np.zeros(len(r.t), int); return r


def edges(t):
    return np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0)


def crossing(R, v, e):
    """선분 e 가운데 메시 R 의 면을 지나는 것"""
    o, d = v[e[:, 0]], v[e[:, 1]] - v[e[:, 0]]; ln = np.linalg.norm(d, axis=1)
    loc, ri, _ = R.intersects_location(o, d / np.maximum(ln, 1e-9)[:, None], multiple_hits=False)
    hit = np.zeros(len(e), bool); h = np.linalg.norm(loc - o[ri], axis=1); hit[ri[h < ln[ri]]] = True
    return hit


class Checker:
    def __init__(self, f='build/parts.pkl'):
        P = {p['id']: p['meshes'] for p in pickle.load(open(f, 'rb'))}
        self.K = rig.Skin(); self.t, self.d = P['tail'][0], P['dress'][0]
        y = SOLE - self.d.v[:, 1] / SX; T = self.d.tri(); self.T = T[(y[T] > 520).all(1) & (np.abs(self.d.v[T][:, :, 0]).max(1) / SX < 300)]      # 치마 부분만
        self.hip = self.K.id['hips']; self.Tt = self.t.tri(); self.et, self.ed = edges(self.Tt), edges(self.T)

    def run(self, M):
        """M: 뼈마다 3x4 또는 4x4 (기본 자세 -> 지금). -> (교차하는 선분 수, 꼬리 점마다 치마 밖으로 나온 깊이 px)"""
        M = np.asarray(M, float); A = np.linalg.inv(np.vstack([M[self.hip][:3], [0, 0, 0, 1]]))
        f = lambda m: (lambda q: q @ A[:3, :3].T + A[:3, 3])(rig.deform(m.v, m.bi, m.bw, M[:, :3]))
        t, d = f(self.t), f(self.d)
        D, T_ = (RayMeshIntersector(trimesh.Trimesh(*x, process=False)) for x in ((d, self.T), (t, self.Tt)))
        a, b = crossing(D, t, self.et), crossing(T_, d, self.ed)
        q = np.zeros(len(t))
        if a.any() or b.any():                               # 깊이: 교차한 곳 근처(8px)에서 축 쪽으로 치마를 만나는 꼬리 점
            from scipy.spatial import cKDTree
            c = np.concatenate([t[self.et[a]].mean(1), d[self.ed[b]].mean(1)]); near = np.where(cKDTree(c).query(t)[0] < 40 * SX)[0]
            r = np.stack([t[near, 0], 0 * near, t[near, 2] - Z0], 1); ln = np.linalg.norm(r, axis=1); u = -r / np.maximum(ln, 1e-9)[:, None]
            loc, ri, _ = D.intersects_location(t[near], u, multiple_hits=False); h = np.linalg.norm(loc - t[near][ri], axis=1); ok = h < np.minimum(ln[ri], 60 * SX); q[near[ri[ok]]] = h[ok] / SX
        return int(a.sum() + b.sum()), q


def pose_mats(K, R):
    M = []
    for i, b in enumerate(K.bones):
        T = np.eye(4); h = K.head[i]; r, o = R.get(b.name, (np.eye(3), np.zeros(3))); T[:3, :3] = r; T[:3, 3] = h - r @ h + o; M.append(T if b.parent is None else M[K.id[b.parent]] @ T)
    return np.array(M)


def report(name, r, t):
    c, q = r; n = (q > .5)
    y, x = SOLE - t.v[:, 1] / SX, t.v[:, 0] / SX
    print(f'{name:8s} 교차 {c:4d}  치마 밖으로 나온 깊이 최대 {q.max():5.1f}px' + (f'  (꼬리 자리 y {y[n].min():.0f}~{y[n].max():.0f}, x {x[n].min():.0f}~{x[n].max():.0f})' if c and n.any() else ''))


if __name__ == '__main__':
    C = Checker(*(sys.argv[2:3]))
    if len(sys.argv) < 2 or sys.argv[1] == 'pose':
        report('기본', C.run(pose_mats(C.K, {})), C.t)
        for v in ('front', 'side', 'back'): report(v, C.run(pose_mats(C.K, rig.drawing_pose(v, C.K))), C.t)
    elif sys.argv[1] in ('mmd', 'vrm'):
        import json
        if sys.argv[1] == 'mmd':
            from mmdview import MMD
            info = pickle.load(open('build/pmx_info.pkl', 'rb')); name = {b['src']: b['name'] for b in info['bones'] if b['src']}; k = None
            b = MMD('/pmx/all.vmd', True); import pmx; KM = pmx.KM
            js = """([n, dt]) => { const o = []; for (let i = 0; i < n; i++) { window.helper.update(1 / 30); if (i % dt) continue; window.mesh.updateMatrixWorld(true); const s = window.mesh.skeleton, r = {}; s.bones.forEach((q, j) => { r[q.name] = q.matrixWorld.clone().multiply(s.boneInverses[j]).elements.slice(); }); o.push(r); } return o; }"""
            v = pickle.load(open('build/vmd_info.pkl', 'rb')); fr = b.pg.evaluate(js, [v['n'], 3]); b.close(); at = v['at'] + [('', v['n'])]
            parts = [(p, fr[i // 3:j // 3], .1) for (p, i), (_, j) in zip(at, at[1:])]
        else:
            from vrmview import VRM
            import human
            name = {q.name: human.bone_name(q.name) for q in C.K.bones}; KM = human.KV; b = VRM()
            js = """([clip, n]) => window.motion(clip, n)"""
            parts = [(c, b.pg.evaluate(js, [c, n]), .05) for c, n in (('stand', 90), ('twist', 240), ('legs', 240), ('bow', 240), ('spin', 270))]; b.close()
        AP = rig.pose(C.K, rig.arm_pose(C.K, pmx.DOWN)) if sys.argv[1] == 'mmd' else None
        Dg = np.diag([-1.0, 1, -1]) if sys.argv[1] == 'vrm' else np.eye(3)      # VRM 0.x 파일은 -Z 를 봄
        tot = 0
        for lab, fr, dt in parts:
            res = []
            for r in fr:
                M = np.tile(np.eye(4), (len(C.K.bones), 1, 1))
                for i, q in enumerate(C.K.bones):
                    e = r.get(name.get(q.name, ''))
                    if e is not None:
                        m = np.array(e).reshape(4, 4).T; M[i][:3, :3] = Dg @ m[:3, :3] @ Dg; M[i][:3, 3] = Dg @ m[:3, 3] / KM
                    if AP is not None: M[i] = M[i] @ np.vstack([AP[i][:3], [0, 0, 0, 1]])      # MMD 의 기본 자세는 팔을 40도 내린 자세
                res.append(C.run(M))
            n = np.array([x[0] for x in res]); dp = np.array([x[1].max() for x in res]); w = int(n.argmax()); tot += (n > 0).sum()
            print(f'{lab:10s} 장면 {len(res)}  뚫린 장면 {(n > 0).sum():3d}  가장 심한 장면 {w * dt:.1f}초: 교차 {n[w]}, 깊이 {dp[w]:.1f}px | 깊이 최대 {dp.max():.1f}px')
            if '-v' in sys.argv: print('   뚫린 때(초):', [round(float(x), 1) for x in np.where(n > 0)[0] * dt][:60])
            if '-v' in sys.argv:
                for j in np.argsort(-n)[:5]:
                    if n[j]: report(f'   {j * dt:.1f}초', res[j], C.t)
        print('뚫린 장면 합계', tot)
    else:
        from riglab import RigLab
        L = RigLab(); bad = 0
        for clip, sec in (('idle', 8), ('walk', 4), ('run', 3), ('turn', 9), ('wave', 5), ('dance', 17), ('curtsy', 6), ('flip', 3)):
            fr = L.pg.evaluate("""([c, sec]) => { const r = window.model.rig, out = []; r.clip = null; r.play(c, 0); r.settle(); r.pose(0); r.solve(0, true); for (let k = 0; k < 60 * (sec + 1); k++) { r.update(1 / 60); if (k >= 30 && k % 6 === 0) out.push(Array.from(r.data)); } return out; }""", [clip, sec])
            q = [C.run(np.array(f).reshape(-1, 3, 4)) for f in fr]; n = np.array([x[0] for x in q]); dp = np.array([x[1].max() for x in q]); w = int(n.argmax())
            print(f'{clip:7s} 장면 {len(fr)}  뚫린 장면 {(n > 0).sum():2d}  가장 심한 장면 {.5 + w * .1:.1f}초: 교차 {n[w]}, 깊이 {dp[w]:.1f}px | 깊이 최대 {dp.max():.1f}px'); bad += (n > 0).sum()
        L.close(); print('뚫린 장면 합계', bad)
