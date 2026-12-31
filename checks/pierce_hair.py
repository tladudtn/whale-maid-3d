"""뒷머리가 허리 리본이나 등을, 옆머리가 가슴 쪽 옷을 뚫는지 검사 (서로 지나는 변의 수). python checks/pierce_hair.py [web|mmd 파일|vrm 파일]"""
import _path
import pickle, sys
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
import rig
from frames import each, moving
from geo import *
from pierce import fringe, crossing, edges, pose_mats


class Pair:
    def __init__(self, f='build/parts.pkl'):
        P = {p['id']: p['meshes'] for p in pickle.load(open(f, 'rb'))}
        self.K = rig.Skin(); self.h = P['hairBack'][0]; self.th = self.h.tri(); self.eh = edges(self.th); self.to = {}
        a = P['apron'][0]; t = a.tri()[a.tm == a.mats.index('ribbon')]; self.to['리본'] = (a, t, edges(t))
        d = P['dress'][0]; x, y, dd = rig.px(d.v); T = d.tri(); t = T[(dd[T] > 850).all(1) & (np.abs(x[T]) < 60).all(1) & (y[T] < 560).all(1)]; self.to['등'] = (d, t, edges(t))
        # 옆머리(어깨 앞으로 내려온 가닥)와 가슴 쪽 옷: 앞치마·리본·원피스·소매를 한 덩어리로
        f = fringe(P); y = rig.px(f.v)[1]; T = f.tri(); self.f = f; self.tf = T[(y[T] > 300).all(1)]; self.ef = edges(self.tf); self.front = []
        for i in ('apron', 'dress', 'chest'):
            for m in P.get(i, []):
                x, y, dd = rig.px(m.v); T = m.tri(); T = T[(y[T] < 480).all(1) & (y[T] > 330).all(1) & (dd[T] < 860).all(1)]
                if len(T): self.front.append((m, T, edges(T)))

    def run(self, M):
        M = np.asarray(M, float)[:, :3]; h = rig.deform(self.h.v, self.h.bi, self.h.bw, M); RH = RayMeshIntersector(trimesh.Trimesh(h, self.th, process=False)); out = {}
        for k, (m, t, e) in self.to.items():
            v = rig.deform(m.v, m.bi, m.bw, M); a = crossing(RayMeshIntersector(trimesh.Trimesh(v, t, process=False)), h, self.eh); b = crossing(RH, v, e)
            out[k] = int(a.sum() + b.sum())
        f = rig.deform(self.f.v, self.f.bi, self.f.bw, M); RF = RayMeshIntersector(trimesh.Trimesh(f, self.tf, process=False)); out['옆머리'] = 0; self.at = []
        for m, t, e in self.front:
            v = rig.deform(m.v, m.bi, m.bw, M); a = crossing(RayMeshIntersector(trimesh.Trimesh(v, t, process=False)), f, self.ef); b = crossing(RF, v, e)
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
    else:
        for lab, fr, dt in moving(mode): show(lab, each(C.run, fr), dt)
    if mode != 'pose': print('뚫린 장면 합계', tot)
