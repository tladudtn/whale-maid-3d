"""새 동작에서 다리·손·소매가 치마, 앞치마, 얼굴, 머리카락을 뚫는지 (서로 지나는 변의 수). python checks/pierce_all.py [동작 이름들]"""
import _path
import pickle, sys
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
import rig
from frames import each
from geo import *
from pierce import fringe, crossing, edges

DUR = dict(idle=8, walk=4, run=3, turn=9, wave=5, dance=17, curtsy=6, flip=3)


class All:
    def __init__(self, f='build/parts.pkl'):
        P = {p['id']: p['meshes'] for p in pickle.load(open(f, 'rb'))}; self.K = rig.Skin(); px = lambda m: rig.px(m.v)
        def cut(m, fn):
            x, y, d = px(m); t = m.tri(); k = fn(x, y, d, t, m); return (m, t[k], edges(t[k]))
        al = lambda c, t: c[t].all(1); mat = lambda m, *n: np.isin(m.tm, [m.mats.index(q) for q in n if q in m.mats])
        base, dress, apron = P['base'][0], P['dress'][0], P['apron'][0]; X = np.abs
        S = {'다리': [cut(base, lambda x, y, d, t, m: al((y > 655) & (X(x) < 100), t))] + [cut(m, lambda x, y, d, t, m: al(y > 0, t)) for m in P['socks'] + P['shoes']],
             '손': [cut(base, lambda x, y, d, t, m: al((y > 590) & (X(x) > 128), t))],
             '소매': [cut(dress, lambda x, y, d, t, m: mat(m, 'sleeve', 'frill', 'gold') & al((X(x) > 95) & (y > 470) & (y < 640) & (X(x) > 95 + (y - 470) * .33), t))],
             '치마': [cut(dress, lambda x, y, d, t, m: al((y > 505) & (X(x) < 70 + np.clip(y - 500, 0, 300) * .52), t))], '앞치마': [cut(apron, lambda x, y, d, t, m: al((y > 505) & (d < 850), t))],
             '얼굴': [cut(P['face'][0], lambda x, y, d, t, m: al(y > 0, t))], '앞머리': [cut(fringe(P), lambda x, y, d, t, m: al(y > 0, t))], '귀': [cut(m, lambda x, y, d, t, m: al(y > 0, t)) for m in P['ears']], '뒷머리': [cut(P['hairBack'][0], lambda x, y, d, t, m: al(y > 0, t))]}
        self.S = S; self.pairs = [('다리', '치마'), ('다리', '앞치마'), ('손', '치마'), ('손', '앞치마'), ('소매', '치마'), ('소매', '앞치마'), ('손', '얼굴'), ('손', '앞머리'), ('손', '귀'), ('소매', '얼굴'), ('소매', '앞머리'), ('소매', '귀')]

    def run(self, M):
        V = {}; R = {}; out = {}
        for k, L in self.S.items():
            V[k] = [rig.deform(m.v, m.bi, m.bw, M) for m, _, _ in L]
        def ray(k, i):
            if (k, i) not in R: R[(k, i)] = RayMeshIntersector(trimesh.Trimesh(V[k][i], self.S[k][i][1], process=False))
            return R[(k, i)]
        for a, b in self.pairs:
            n = 0; at = []
            for i, (m, t, e) in enumerate(self.S[a]):
                for j, (m2, t2, e2) in enumerate(self.S[b]):
                    if not len(t) or not len(t2): continue
                    lo = np.maximum(V[a][i][t].min((0, 1)), V[b][j][t2].min((0, 1))); hi = np.minimum(V[a][i][t].max((0, 1)), V[b][j][t2].max((0, 1)))
                    if (lo > hi).any(): continue
                    c = crossing(ray(b, j), V[a][i], e); d = crossing(ray(a, i), V[b][j], e2); n += int(c.sum() + d.sum())
            out[a + '-' + b] = n
        return out


if __name__ == '__main__':
    from riglab import RigLab
    A = All(); L = RigLab(); want = sys.argv[1:] or list(DUR)
    for c in want:
        fr = L.pg.evaluate("""([c, sec]) => { const r = window.model.rig, out = []; r.clip = null; r.play(c, 0); r.settle(); r.pose(0); r.solve(0, true); for (let k = 0; k < 60 * (sec + .5); k++) { r.update(1 / 60); if (k >= 30 && k % 6 === 0) out.push(Array.from(r.data)); } return out; }""", [c, DUR[c]])
        Q = each(lambda f: A.run(np.array(f).reshape(-1, 3, 4)), fr); print(f'{c:7s} 장면 {len(fr)}', ' | '.join(f"{k} {sum(q[k] > 0 for q in Q)}장면(최대 {max(q[k] for q in Q)}, {.5 + .1 * int(np.argmax([q[k] for q in Q])):.1f}초)" for k in Q[0] if any(q[k] for q in Q)) or '없음', flush=True)
    L.close()
