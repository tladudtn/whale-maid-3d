"""백덤블링과 달리기처럼 빠른 동작에서 다리, 치마, 허리 리본, 꼬리가 서로 뚫는지 1/30초마다 봄. python checks/skirt.py web|mmd|vrm [동작,동작] [--root=build/keep/이름] [-v]
다른 뚫림 검사는 0.1초마다만 봐서, 두세 장면 만에 지나가는 것을 놓침 (v5.5 의 백덤블링: 다리가 치마를 뚫고, 리본이 43px, 꼬리가 60px 파고들었음)
-v: 문제가 있는 장면마다 때와 숫자"""
import _path
import pickle, sys
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
import frames
import rig
from geo import *
from pierce import Checker, crossing, edges
from pierce_ribbon import Rib

PKL = dict(web='parts', mmd='light', vrm='lite')
CLIPS = dict(web=dict(flip=1, run=1, walk=3, dance=3, turn=3), mmd=dict(run=2, dance=3, flip=1), vrm=dict(flip=1, run=2, walk=2, sit=2))      # 동작: 몇 장면마다 하나
# 한계 {동작: (다리가 치마를 뚫은 장면, 꼬리가 치마를 뚫은 장면, 그 깊이 px, 리본이 파고든 깊이 px, 다리가 꼬리 속에 들어간 깊이 px, 치마가 벌어진 각도)}. '*': 나머지 동작
# 웹은 우리 계산이라 늘 같은 값이 나옴. MMD 는 강체 시뮬레이션이라 시작 시각만 조금 달라도 숫자가 튀므로, 다섯 번 잰 값 가운데 가장 큰 것보다 조금 위. VRChat 판은 VRM 뷰어로 흉내 낸 것
# 참고로 v5.5 는 웹 백덤블링 7, 2, 60, 43, 1, 74 / 달리기 0, 6, 0, 0, 40, 12, MMD 백덤블링 0, 6, 55, 7, 36, 67 / 달리기 0, 6, 1, 3, 61, 8, VRChat 백덤블링 30, 15, 60, 44, 0 / 달리기 0, 0, 0, 0, 55 / 걷기 0, 0, 0, 0, 41
LIMIT = dict(web={'flip': (0, 0, 0, .8, 5, 35), 'run': (0, 0, 0, .8, 10, 20), '*': (0, 0, 0, .8, 8, 30)},
             mmd={'flip': (2, 5, 70, 20, 40, 62), 'run': (0, 1, 5, 5, 55, 12), '*': (0, 1, 5, 10, 40, 25)},
             vrm={'flip': (14, 2, 3, 2, 5, 999), 'run': (0, 2, 1, 1, 48, 999), 'walk': (0, 1, 1, 1, 10, 999), '*': (0, 0, 0, 1, 5, 999)})


class Fast:
    def __init__(self, f='build/parts.pkl'):
        P = {p['id']: p['meshes'] for p in pickle.load(open(f, 'rb'))}; self.K = K = rig.Skin(); self.hip = K.id['hips']; self.D = D = P['dress'][0]; T = D.tri(); x, y, _ = rig.px(D.v); self.T = T[(y[T] > 520).all(1) & (np.abs(x[T]) < 300).all(1)]; self.ed = edges(self.T)
        cut = lambda k, lo: [(m, t, edges(t)) for m in P[k] for x, y, _ in [rig.px(m.v)] for t in [m.tri()[(y[m.tri()] > lo).all(1) & (np.abs(x[m.tri()]) < 110).all(1)]]]
        self.leg, self.low = cut('base', 655) + cut('socks', 0) + cut('shoes', 0), cut('base', 735) + cut('socks', 0) + cut('shoes', 0)      # low: 치마 밖으로 나온 무릎 아래. 허벅지와 꼬리 뿌리는 치마 속에서 처음부터 닿아 있음
        self.rib, self.tail = Rib(f), Checker(f); y = rig.px(D.v)[1]; self.hem = np.where((y > 660) & (np.asarray(rig.skirt_at(*rig.px(D.v))[1]) > .9))[0]; self.rest = D.v[self.hem]

    def run(self, M):
        """한 장면 -> (다리-치마 교차, 꼬리-치마 교차, 꼬리가 나온 깊이, 허리 리본이 파고든 깊이, 다리가 꼬리 속에 들어간 깊이, 치마가 벌어진 각도)"""
        A = np.linalg.inv(np.vstack([M[self.hip], [0, 0, 0, 1]])); f = lambda m: rig.deform(m.v, m.bi, m.bw, M) @ A[:3, :3].T + A[:3, 3]; mesh = lambda v, t: trimesh.Trimesh(v, t, process=False)
        d = f(self.D); R = RayMeshIntersector(mesh(d, self.T)); leg = 0
        for m, t, e in self.leg: v = f(m); leg += int(crossing(R, v, e).sum()) + int(crossing(RayMeshIntersector(mesh(v, t)), d, self.ed).sum())
        c, q = self.tail.run(M); b = self.rib.depth(M); w = mesh(f(self.tail.t), self.tail.Tt); lo, hi = w.bounds; p = np.concatenate([f(m)[np.unique(t)] for m, t, _ in self.low]); p = p[((p > lo) & (p < hi)).all(1)]; p = p[w.contains(p)] if len(p) else p; deep = float(trimesh.proximity.closest_point(w, p)[1].max() * 100) if len(p) else 0.0
        # 치마가 벌어진 각도: 허리에서 밑단의 점을 본 방향이 바깥으로 돈 만큼
        o = self.rest * [1, 0, 1] - [0, 0, (NECK_D - 850) * rig.SXY]; o = unit(o); top = lambda v: np.arctan2(((v - o * .62 - [0, 0, (NECK_D - 850) * rig.SXY]) * o).sum(1), (SOLE - 500) * rig.SXY - v[:, 1]); g = top(d[self.hem]) - top(self.rest); g = (g + np.pi) % (2 * np.pi) - np.pi
        return leg, c, float(q.max()), float(max(b['허리 꼬리'].max(), b['허리 고리'].max())), deep, float(np.degrees(np.percentile(g, 95)))


def main(kind, clips=None, root='.', say=False):
    F = Fast(f'{root}/build/{PKL[kind]}.pkl'); want = {c: CLIPS[kind].get(c, 1) for c in clips} if clips else CLIPS[kind]; bad = []
    for c, X in frames.take(kind, want, root).items():
        Q = np.array(frames.each(F.run, X)); leg, tail, rib = Q[:, 0] > 0, Q[:, 1] > 0, Q[:, 3] > .8; r = (leg.sum(), tail.sum(), Q[:, 2].max(), Q[:, 3].max(), Q[:, 4].max(), Q[:, 5].max()); L = LIMIT[kind].get(c, LIMIT[kind]['*'])
        print(f'{c:6s} {len(Q):3d}장면  다리가 치마를 뚫음 {r[0]}  꼬리가 치마를 뚫음 {r[1]} ({r[2]:.0f}px)  허리 리본이 파고듦 {rib.sum()} ({r[3]:.0f}px)  다리가 꼬리 속에 {r[4]:.0f}px (평균 {Q[:, 4].mean():.1f})' + (f'  치마 벌어짐 {r[5]:.0f}도' if kind != 'vrm' else ''), flush=True)
        if say: [print(f'   {i * want[c] / 30:.2f}초 다리-치마 {q[0]:.0f} 꼬리-치마 {q[1]:.0f} ({q[2]:.0f}px) 리본 {q[3]:.1f}px 다리-꼬리 {q[4]:.0f}px 벌어짐 {q[5]:.0f}도') for i, q in enumerate(Q) if leg[i] or tail[i] or rib[i] or q[4] > 5]
        bad += [f'{c} {n} {v:.0f} (한계 {l})' for n, v, l in zip(('다리-치마 장면', '꼬리-치마 장면', '꼬리 깊이', '리본 깊이', '다리-꼬리 깊이', '벌어짐'), r, L) if v > l]
    print('빠른 동작 기준 안' if not bad else '빠른 동작 기준 넘음: ' + ', '.join(bad)); return bad


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('-')]; root = next((x[7:] for x in sys.argv if x.startswith('--root=')), '.'); main(a[0] if a else 'web', a[1].split(',') if len(a) > 1 else None, root, '-v' in sys.argv)
