"""면을 줄인 결과가 정밀 모델과 얼마나 다른지: 표면 거리(px), 다른 천이나 뒷면이 비집고 나온 자리. python tools/slimcheck.py [build/parts.pkl build/light.pkl build/lite.pkl] [--pose]
--pose: 시험 자세 19개에서도 셈 (몇 분 걸림)"""
import _path
import pickle, sys
from collections import Counter
import numpy as np
import trimesh
import rig, slim

if __name__ == '__main__':
    R = {p['id']: p for p in pickle.load(open('build/parts_raw.pkl', 'rb'))}; A = [m for p in R.values() for m in p['meshes']]; N = [m.name for m in A]; PO = np.load('data/slim_pose.npy').astype(float)
    top = lambda o, q: ' | '.join('%s<-%s %d' % (*k, v) for k, v in Counter((N[a], N[b]) for a, b in zip(o, q)).most_common(6))
    for f in [x for x in sys.argv[1:] if not x.startswith('--')] or ('build/parts.pkl', 'build/light.pkl', 'build/lite.pkl'):
        P = {p['id']: p for p in pickle.load(open(f, 'rb'))}; B = [m for p in P.values() for m in p['meshes']]; D = []; lite = 'lite' in f
        for k in R:
            if lite and R[k]['cat'] == '얼굴': continue        # VRChat 판의 얼굴은 페이스 트래킹용으로 따로 만든 것이라 거리를 재지 않음
            v = np.concatenate([m.v for m in R[k]['meshes']]); V, F, n = [], [], 0
            for m in P[k]['meshes']: V.append(m.v); F.append(m.tri() + n); n += len(m.v)
            s = v[np.random.default_rng(0).permutation(len(v))[:3000]]; D.append(trimesh.proximity.closest_point(trimesh.Trimesh(np.concatenate(V), np.concatenate(F), process=False), s)[1] * 100)
        D = np.concatenate(D); o, _, q, _, _ = slim.poke(A, B); print(f'{f}: 삼각형 {sum(len(m.tri()) for m in B):,} | 벗어난 거리 평균 {D.mean():.3f}px, 99% {np.percentile(D, 99):.2f}px | 비집고 나온 표본 {len(o)}  {top(o, q)}', flush=True)
        for j, M in enumerate(PO if '--pose' in sys.argv else ()):
            g = lambda L: np.concatenate([rig.deform(m.v, m.bi, m.bw, M) for m in L]); o, _, q, _, _ = slim.poke(A, B, g(A), g(B)); print(f'  자세 {j:2d}: {len(o):3d}  {top(o, q)}', flush=True)
