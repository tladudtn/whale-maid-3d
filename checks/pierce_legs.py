"""VRChat 판의 치마: (1) 앉거나 걸을 때 허벅지와 정강이가 치마 밖으로 나오는지, (2) 치마가 꺾일 때 안감이 겉감을 뚫고 비치는지,
(3) 서 있을 때 밑단 속에 끼워 둔 프릴 뿌리가 밑단 위로 튀어나오는지.
python checks/pierce_legs.py [lite.pkl] [vrm 파일]"""
import _path
import pickle, sys
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
import rig
from frames import each
from geo import *

AX = (NECK_D - 850) * rig.SXY                                # 치마 축의 깊이
B_ = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [.5, .5, 0], [0, .5, .5], [.5, 0, .5], [1 / 3, 1 / 3, 1 / 3], [.6, .2, .2], [.2, .6, .2], [.2, .2, .6]])      # 삼각형 안의 표본 자리


class Skirt:
    def __init__(self, f='build/lite.pkl'):
        P = {p['id']: p['meshes'] for p in pickle.load(open(f, 'rb'))}; self.K = rig.Skin(); self.hip = self.K.id['hips']; self.leg = b = P['base'][0]; x, y, d = rig.px(b.v); self.i = np.where((y > 640) & (y < 840) & (np.abs(x) < 110))[0]
        self.d = D = P['dress'][0]; T = D.tri(); x, y, _ = rig.px(D.v); mat = lambda n: D.tm == D.mats.index(n); low = (y[T] > 510).all(1) & (np.abs(x[T]) < 70 + np.clip(y[T] - 500, 0, 300) * .52).all(1)
        self.all, self.out, self.lin = T[(y[T] > 520).all(1) & (np.abs(x[T]) < 300).all(1)], T[low & mat('dress')], T[low & mat('lining')]; self.rest = None; self.rest = self.run(np.tile(np.eye(4), (len(self.K.bones), 1, 1)))[1]

    def run(self, M):
        """-> (다리의 점마다 치마 밖으로 나온 깊이, 안감의 표본마다 겉감 밖으로 나온 깊이) px"""
        M = np.asarray(M, float)[:, :3]; A = np.linalg.inv(np.vstack([M[self.hip], [0, 0, 0, 1]])); f = lambda m, i=slice(None): rig.deform(m.v[i], m.bi[i], m.bw[i], M) @ A[:3, :3].T + A[:3, 3]; p, d = f(self.leg, self.i), f(self.d)
        def inside(p, u, R, far):                            # 안쪽(u 의 반대)으로 far 안에서 천을 만나는 거리
            loc, ri, _ = R.intersects_location(p - u * 1e-4, -u, multiple_hits=False); h = np.full(len(p), 9.0); h[ri] = np.linalg.norm(loc - p[ri], axis=1); return np.where(h < far, h * 100, 0)
        u = p - np.stack([0 * p[:, 0], p[:, 1], 0 * p[:, 0] + AX], 1); ln = np.linalg.norm(u, axis=1); leg = inside(p, u / np.maximum(ln, 1e-9)[:, None], RayMeshIntersector(trimesh.Trimesh(d, self.all, process=False)), np.minimum(ln, .6))
        R = RayMeshIntersector(trimesh.Trimesh(d, self.out, process=False)); q = np.einsum('qk,tkc->tqc', B_, d[self.lin]).reshape(-1, 3); r = np.einsum('qk,tkc->tqc', B_, self.d.v[self.lin]).reshape(-1, 3); u = unit(unit((r - [0, 0, AX]) * [1, 0, 1]) + [0, .45, 0])
        lin = np.where(R.intersects_any(q + u * 1e-4, u), 0, inside(q, u, R, .25)); return leg, lin if self.rest is None else np.where(self.rest > .2, 0, lin)


def hem(f='build/lite.pkl', n=9):
    """밑단보다 위에 있는데 겉감 밖으로 나온 프릴의 표본: [(원본 px 자리 x, y, d, 나온 깊이 px)]"""
    D = next(p for p in pickle.load(open(f, 'rb')) if p['id'] == 'dress')['meshes'][0]; T = D.tri(); y = rig.px(D.v)[1]; R = RayMeshIntersector(trimesh.Trimesh(D.v, T[D.tm == D.mats.index('dress')], process=False)); t = T[(D.tm == D.mats.index('frill')) & (y[T] > 640).all(1)]
    a, b = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n)); k = a + b <= 1.0001; B = np.stack([1 - a[k] - b[k], a[k], b[k]], 1); p = np.einsum('qk,tkc->tqc', B, D.v[t]).reshape(-1, 3); x, y, d = rig.px(p); p = p[rig.skirt_at(x, y, d)[1] < .996]
    u = unit((p - [0, 0, (NECK_D - 846) * rig.SXY]) * [1, 0, 1]); loc, ri, _ = R.intersects_location(p - u * .25, u, multiple_hits=True); s = np.linalg.norm(loc - (p - u * .25)[ri], axis=1); far = np.zeros(len(p)); ok = s < .45; np.maximum.at(far, ri[ok], s[ok]); q = np.where(far > 0, (.25 - far) * 100, 0); i = np.where(q > .05)[0]
    return sorted(zip(*(z.round(1).tolist() for z in rig.px(p[i])), q[i].round(2).tolist()), key=lambda z: -z[3])


if __name__ == '__main__':
    from vrmview import moves
    C = Skirt(*sys.argv[1:2]); tot = [0, 0]; n = 0
    for clip, F, dt in moves(C.K, *sys.argv[2:3]):
        Q = each(C.run, F); n += len(F)
        for k, nm in enumerate(('다리가 치마 밖으로', '안감이 겉감 밖으로')):
            c = np.array([(q[k] > .5).sum() for q in Q]); m = np.array([q[k].max() for q in Q]); tot[k] += int((c > 0).sum())
            if c.any(): print(f'{clip:6s} {nm}: 장면 {len(F)} 가운데 {(c > 0).sum()}  가장 많은 점 {c.max()}  가장 깊은 곳 {m.max():.1f}px ({m.argmax() * dt:.1f}초)')
    print(f'합계 {n} 장면: 다리 {tot[0]}, 안감 {tot[1]}'); H = hem(*sys.argv[1:2]); print('밑단 위로 나온 프릴', f'{len(H)}곳 (x, y, d, 깊이 px) {H[:4]}' if H else '없음')
