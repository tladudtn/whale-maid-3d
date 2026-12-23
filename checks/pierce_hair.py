"""뒷머리가 허리 리본이나 등을, 옆머리가 가슴 쪽 옷을 뚫는지 검사 (서로 지나는 변의 수). python checks/pierce_hair.py [web|mmd 파일|vrm 파일]"""
import _path
import pickle, sys
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
import rig
from geo import *
from pierce import fringe, crossing, edges, pose_mats


class Pair:
    def __init__(self, f='build/parts.pkl'):
        P = {p['id']: p['meshes'] for p in pickle.load(open(f, 'rb'))}
        self.K = rig.Skin(); self.h = P['hairBack'][0]; self.th = self.h.tri(); self.eh = edges(self.th); self.to = {}
        a = P['apron'][0]; self.to['리본'] = (a, a.tri()[a.tm == a.mats.index('ribbon')])
        d = P['dress'][0]; x, y, dd = rig.px(d.v); T = d.tri(); self.to['등'] = (d, T[(dd[T] > 850).all(1) & (np.abs(x[T]) < 60).all(1) & (y[T] < 560).all(1)])
        # 옆머리(어깨 앞으로 내려온 가닥)와 가슴 쪽 옷: 앞치마·리본·원피스·소매를 한 덩어리로
        f = fringe(P); y = rig.px(f.v)[1]; T = f.tri(); self.f = f; self.tf = T[(y[T] > 300).all(1)]; self.ef = edges(self.tf); self.front = []
        for i in ('apron', 'dress', 'chest'):
            for m in P.get(i, []):
                x, y, dd = rig.px(m.v); T = m.tri(); T = T[(y[T] < 480).all(1) & (y[T] > 330).all(1) & (dd[T] < 860).all(1)]
                if len(T): self.front.append((m, T))

    def run(self, M):
        M = np.asarray(M, float)[:, :3]; h = rig.deform(self.h.v, self.h.bi, self.h.bw, M); RH = RayMeshIntersector(trimesh.Trimesh(h, self.th, process=False)); out = {}
        for k, (m, t) in self.to.items():
            v = rig.deform(m.v, m.bi, m.bw, M); a = crossing(RayMeshIntersector(trimesh.Trimesh(v, t, process=False)), h, self.eh); b = crossing(RH, v, edges(t))
            out[k] = int(a.sum() + b.sum())
        f = rig.deform(self.f.v, self.f.bi, self.f.bw, M); RF = RayMeshIntersector(trimesh.Trimesh(f, self.tf, process=False)); out['옆머리'] = 0; self.at = []
        for m, t in self.front:
            v = rig.deform(m.v, m.bi, m.bw, M); a = crossing(RayMeshIntersector(trimesh.Trimesh(v, t, process=False)), f, self.ef); b = crossing(RF, v, edges(t))
            out['옆머리'] += int(a.sum() + b.sum())
            if a.any(): self.at.append((m.name, rig.px(self.f.v[self.ef[a].reshape(-1)])))
        return out


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'pose'; C = Pair(*sys.argv[2:3]); tot = 0
    def show(lab, res, dt):
        global tot
        for k in (*C.to, '옆머리'):
            n = np.array([r[k] for r in res]); tot += (n > 0).sum(); print(f'{lab:10s} {k}: 장면 {len(n)}  뚫린 장면 {(n > 0).sum()}  최대 교차 {n.max()} ({n.argmax() * dt:.1f}초)')
    if mode == 'pose':
        for v in ('기본', 'front', 'side', 'back'): print(v, C.run(pose_mats(C.K, {} if v == '기본' else rig.drawing_pose(v, C.K))))
    elif mode == 'web':
        from riglab import RigLab
        L = RigLab()
        for clip, sec in (('idle', 8), ('walk', 4), ('run', 3), ('turn', 9), ('wave', 5), ('dance', 17), ('curtsy', 6), ('flip', 3)):
            fr = L.pg.evaluate("""([c, sec]) => { const r = window.model.rig, out = []; r.clip = null; r.play(c, 0); r.settle(); r.pose(0); r.solve(0, true); for (let k = 0; k < 60 * (sec + 1); k++) { r.update(1 / 60); if (k >= 30 && k % 6 === 0) out.push(Array.from(r.data)); } return out; }""", [clip, sec])
            show(clip, [C.run(np.array(f).reshape(-1, 3, 4)) for f in fr], .1)
        L.close()
    else:
        if mode == 'mmd':
            from mmdview import MMD
            info = pickle.load(open('build/pmx_info.pkl', 'rb')); name = {b['src']: b['name'] for b in info['bones'] if b['src']}
            b = MMD('/pmx/all.vmd', True); import pmx; KM = pmx.KM
            js = """([n, dt]) => { const o = []; for (let i = 0; i < n; i++) { window.helper.update(1 / 30); if (i % dt) continue; window.mesh.updateMatrixWorld(true); const s = window.mesh.skeleton, r = {}; s.bones.forEach((q, j) => { r[q.name] = q.matrixWorld.clone().multiply(s.boneInverses[j]).elements.slice(); }); o.push(r); } return o; }"""
            v = pickle.load(open('build/vmd_info.pkl', 'rb')); fr = b.pg.evaluate(js, [v['n'], 3]); b.close(); at = v['at'] + [('', v['n'])]
            parts = [(p, fr[i // 3:j // 3], .1) for (p, i), (_, j) in zip(at, at[1:])]
        else:
            from vrmview import VRM
            import human
            name = {q.name: human.bone_name(q.name) for q in C.K.bones}; KM = human.KV; b = VRM()
            parts = [(c, b.pg.evaluate("""([clip, n]) => window.motion(clip, n)""", [c, n]), .05) for c, n in (('stand', 90), ('twist', 240), ('legs', 240), ('bow', 240), ('spin', 270))]; b.close()
        AP = rig.pose(C.K, rig.arm_pose(C.K, pmx.DOWN)) if mode == 'mmd' else None
        Dg = np.diag([-1.0, 1, -1]) if mode == 'vrm' else np.eye(3)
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
            show(lab, res, dt)
    if mode != 'pose': print('뚫린 장면 합계', tot)
