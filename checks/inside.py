"""뒤집힌 자리 검사: 닫힌 메시라면 어느 방향에서 봐도 맨 앞에 보이는 면은 앞면이어야 함.
얇은 천이나 머리 가닥의 앞뒤 면이 살짝 엇갈린 자리도 걸림 (뒷머리의 약 0.2%, 깊이 0.6px 쯤이라 눈에는 안 띔). python checks/inside.py [parts.pkl ...]"""
import _path
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector


def check(m, step=.012, tol=2e-4):
    """-> 뒤집혀 보이는 면 번호와 넓이(px²)"""
    t = m.tri(); T = trimesh.Trimesh(m.v, t, process=False); R = RayMeshIntersector(T)
    n = np.cross(m.v[t[:, 1]] - m.v[t[:, 0]], m.v[t[:, 2]] - m.v[t[:, 0]]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-15
    c, r = (m.v.min(0) + m.v.max(0)) / 2, np.linalg.norm(m.v.max(0) - m.v.min(0)) / 2 + .1
    bad = {}
    for d in ([0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [.7, .1, .7], [-.7, .1, .7], [.7, .1, -.7], [-.7, .1, -.7], [0, .7, .7], [0, -.7, .7], [0, .7, -.7], [0, -.7, -.7]):
        d = np.array(d, float) / np.linalg.norm(d); a = np.cross(d, [0, 1, 0] if abs(d[1]) < .9 else [1, 0, 0]); a /= np.linalg.norm(a); b = np.cross(d, a)
        g = np.arange(-r, r, max(step, r / 420)); U, V = np.meshgrid(g, g)
        o = c + d * (r + 1) + U.reshape(-1, 1) * a + V.reshape(-1, 1) * b
        loc, ri, ti = R.intersects_location(o, np.repeat(-d[None], len(o), 0), multiple_hits=False)
        k = (n[ti] @ d) < -.03
        cell = (g[1] - g[0]) ** 2 * 1e4
        for i in ti[k]:
            bad[i] = bad.get(i, 0) + cell
    return bad


if __name__ == '__main__':
    import pickle, sys, rig
    for f in sys.argv[1:] or ('build/parts.pkl', 'build/light.pkl', 'build/lite.pkl'):
        print(f)
        for p in pickle.load(open(f, 'rb')):
            for m in p['meshes']:
                b = check(m); s = sum(b.values())
                if s > 1.5:
                    x, y, d = rig.px(m.v); i = np.array([k for k, _ in sorted(b.items(), key=lambda q: -q[1])[:5]]); q = m.tri()[i]
                    print('  ', m.name, f'뒤집혀 보이는 넓이 {s:.1f}px²', [(round(x[a].mean()), round(y[a].mean()), round(d[a].mean()), round(float(b[k]), 1)) for a, k in zip(q, i)])
