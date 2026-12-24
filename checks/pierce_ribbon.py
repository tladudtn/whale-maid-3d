"""리본이 옷 속으로 파고드는지 검사: 리본의 점이 그 아래 천의 겉면보다 안쪽으로 들어간 깊이(px = 1/100).
python checks/pierce_ribbon.py [pose|web|mmd|vrm] [parts.pkl]. 기본 자세에서 이미 들어가 있는 만큼(매듭처럼 붙여 놓은 자리)은 빼고 셈
마지막 줄은 허리 리본이 제 모양을 지키는지: 조각마다 변의 길이가 기본 자세보다 가장 많이 줄고 늘어난 정도 (천처럼 늘어나면 수백 %)"""
import _path
import pickle, sys
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
import rig
from geo import *
from pierce import edges, pose_mats


class Rib:
    def __init__(self, f='build/parts.pkl'):
        P = {p['id']: p['meshes'] for p in pickle.load(open(f, 'rb'))}; self.K = K = rig.Skin(); self.sets = {}
        a = P['apron'][0]; t = a.tri(); rb = np.unique(t[a.tm == a.mats.index('ribbon')]); x, y, d = rig.px(a.v[rb]); tl = (y > 523) & (d > 905 + (y - 505) * .42)
        self.sets['허리 꼬리'] = (a, rb[tl]); self.sets['허리 고리'] = (a, rb[~tl & (np.abs(x) > 16)])
        c = P['chest'][0]; y = rig.px(c.v)[1]; self.sets['가슴 리본'] = (c, np.arange(len(c.v)))
        for m, s in zip(P['skirtRibbons'], ('왼', '오른')): self.sets['치마 리본 ' + s] = (m, np.arange(len(m.v)))
        # 천 겉면: 원피스 겉(안감 빼고), 앞치마의 리본이 아닌 겉
        D = P['dress'][0]; yy = rig.px(D.v)[1][D.tri()].mean(1); on = np.isin(D.tm, [i for i, k in enumerate(D.mats) if k == 'dress']) | (np.isin(D.tm, [i for i, k in enumerate(D.mats) if k == 'frill']) & (yy > 660)); A_ = np.isin(a.tm, [i for i, k in enumerate(a.mats) if k not in ('ribbon', 'lining')]); self.cloth = [(D, D.tri()[on]), (a, t[A_])]
        self.bow = {}                                        # 허리 리본 조각의 변 (0.15px 보다 긴 것)
        on = np.zeros(len(a.v), bool); on[rb] = True
        for i in rig.bow_bits(a, on):
            k = np.zeros(len(a.v), bool); k[i] = True; e = edges(t[k[t].all(1)]); l = np.linalg.norm(a.v[e[:, 0]] - a.v[e[:, 1]], axis=1); y = rig.px(a.v[i])[1]; self.bow.setdefault('꼬리' if y.max() > 600 else '고리·매듭', []).append((a, e[l > .0015], l[l > .0015]))
        self.rest = None; self.rest = {k: v for k, v in self.depth(np.tile(np.eye(4), (len(K.bones), 1, 1))).items()}

    def stretch(self, M):
        """{조각: (가장 줄어든 변, 가장 늘어난 변)} 길이의 비"""
        out = {}
        for k, L in self.bow.items():
            r = []
            for m, e, l in L: u, j = np.unique(e, return_inverse=True); v = rig.deform(m.v[u], m.bi[u], m.bw[u], np.asarray(M, float)[:, :3]); e = j.reshape(e.shape); r.append(np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1) / l)
            r = np.concatenate(r); out[k] = r.min(), r.max()
        return out

    def depth(self, M):
        """점마다 천 겉면 아래로 들어간 깊이 (px)"""
        M = np.asarray(M, float)[:, :3]; V, F, n = [], [], 0
        for m, t in self.cloth: v = rig.deform(m.v, m.bi, m.bw, M); V.append(v); F.append(t + n); n += len(v)
        T = trimesh.Trimesh(np.concatenate(V), np.concatenate(F), process=False); R = RayMeshIntersector(T); N = T.face_normals; out = {}
        hip, up = M[self.K.id['hips']], None
        for k, (m, i) in self.sets.items():
            p = rig.deform(m.v[i], m.bi[i], m.bw[i], M); b = 'chest' if k == '가슴 리본' else 'hips'; B_ = M[self.K.id[b]]
            q = m.v[i] - self.K.head[self.K.id[b]]; o = np.stack([m.v[i][:, 0], 0 * q[:, 1], m.v[i][:, 2] + .01], 1)
            if k == '가슴 리본': o = np.tile([[0, 0, 1.0]], (len(p), 1))
            o = unit(o) + ([0, .35, 0] if k != '가슴 리본' else [0, 0, 0]); o = unit(o @ B_[:3, :3].T)      # 몸에서 바깥쪽 (치마는 경사라 살짝 위로)
            loc, ri, ti = R.intersects_location(p + o * 1e-4, o, multiple_hits=True); dist = np.linalg.norm(loc - p[ri], axis=1); ok = ((N[ti] * o[ri]).sum(1) > .15) & (dist < .45); r = np.zeros(len(p))
            np.maximum.at(r, ri[ok], dist[ok]); r = r * 100; out[k] = r if self.rest is None else np.where(self.rest[k] > .4, 0, r)
        return out


def frames(mode, K):
    """(이름, [뼈 행렬], 간격)"""
    if mode == 'web':
        from riglab import RigLab
        L = RigLab(); js = """([c, sec, sp]) => { const r = window.model.rig, out = []; r.clip = null; r.play(c, 0); r.settle(); r.pose(0); r.solve(0, true); for (let k = 0; k < 60 * (sec + 1); k++) { if (sp) { const p = k % 150; r.spin(p < 24 ? sp : p >= 75 && p < 99 ? -sp : 0); } r.update(1 / 60); if (k >= 30 && k % 4 === 0) out.push(Array.from(r.data)); } return out; }"""
        for clip, sec, sp in (('idle', 5, 0), ('walk', 4, 0), ('run', 3, 0), ('turn', 9, 0), ('wave', 5, 0), ('dance', 17, 0), ('curtsy', 6, 0), ('flip', 3, 0), ('idle', 8, .06), ('idle', 8, .14), ('walk', 8, .10)):
            yield clip + (f' 화면돌림 {sp}' if sp else ''), [np.array(f).reshape(-1, 3, 4) for f in L.pg.evaluate(js, [clip, sec, sp])], 4 / 60
        L.close(); return
    import pmx
    if mode == 'mmd':
        from mmdview import MMD
        info = pickle.load(open('build/pmx_info.pkl', 'rb')); name = {b['src']: b['name'] for b in info['bones'] if b['src']}; b = MMD('/pmx/all.vmd', True); KM = pmx.KM
        js = """([n, dt]) => { const o = []; for (let i = 0; i < n; i++) { window.helper.update(1 / 30); if (i % dt) continue; window.mesh.updateMatrixWorld(true); const s = window.mesh.skeleton, r = {}; s.bones.forEach((q, j) => { r[q.name] = q.matrixWorld.clone().multiply(s.boneInverses[j]).elements.slice(); }); o.push(r); } return o; }"""
        v = pickle.load(open('build/vmd_info.pkl', 'rb')); fr = b.pg.evaluate(js, [v['n'], 3]); b.close(); at = v['at'] + [('', v['n'])]; parts = [(p, fr[i // 3:j // 3], .1) for (p, i), (_, j) in zip(at, at[1:])]; AP = rig.pose(K, rig.arm_pose(K, pmx.DOWN)); Dg = np.eye(3)
    else:
        from vrmview import VRM
        import human
        name = {q.name: human.bone_name(q.name) for q in K.bones}; KM = human.KV; b = VRM(); parts = [(c, b.pg.evaluate("""([clip, n]) => window.motion(clip, n)""", [c, n]), .05) for c, n in (('stand', 90), ('twist', 240), ('legs', 240), ('bow', 240), ('spin', 270))]; b.close(); AP = None; Dg = np.diag([-1.0, 1, -1])
    for lab, fr, dt in parts:
        o = []
        for r in fr:
            M = np.tile(np.eye(4), (len(K.bones), 1, 1))
            for i, q in enumerate(K.bones):
                e = r.get(name.get(q.name, ''))
                if e is not None: m = np.array(e).reshape(4, 4).T; M[i][:3, :3] = Dg @ m[:3, :3] @ Dg; M[i][:3, 3] = Dg @ m[:3, 3] / KM
                if AP is not None: M[i] = M[i] @ np.vstack([AP[i][:3], [0, 0, 0, 1]])
            o.append(M)
        yield lab, o, dt


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'pose'; C = Rib(*sys.argv[2:3]); tot = {k: [0, 0, 0.0] for k in C.sets}; shape = {}
    print('기본 자세에서 붙어 있는 점', {k: int((v > .4).sum()) for k, v in C.rest.items()})
    if mode == 'pose':
        for v in ('front', 'side', 'back'): print(v, {k: (int((r > .6).sum()), round(float(r.max()), 1)) for k, r in C.depth(pose_mats(C.K, rig.drawing_pose(v, C.K))).items()})
        sys.exit()
    for lab, fr, dt in frames(mode, C.K):
        R = [C.depth(M) for M in fr]; Q = [C.stretch(M) for M in fr]
        for k in C.bow: q = np.array([x[k] for x in Q]); shape.setdefault(k, []).append((lab, q[:, 0].min(), q[:, 1].max()))
        for k in C.sets:
            n = np.array([(r[k] > .8).sum() for r in R]); m = np.array([r[k].max() for r in R]); tot[k][0] += len(n); tot[k][1] += int((n > 0).sum()); tot[k][2] = max(tot[k][2], float(m.max()))
            if (n > 0).any(): print(f'{lab:18s} {k:9s} 장면 {len(n)}  파고든 장면 {(n > 0).sum()}  최대 점 {n.max()}  최대 깊이 {m.max():.1f}px ({m.argmax() * dt:.1f}초)')
    print('합계', {k: f'{v[1]}/{v[0]} 장면, 최대 {v[2]:.1f}px' for k, v in tot.items()})
    say = lambda L: f'{(min(x[1] for x in L) - 1) * 100:.1f}% ~ +{(max(x[2] for x in L) - 1) * 100:.1f}% ({max(L, key=lambda x: max(1 / x[1], x[2]))[0]})'
    for k, L in shape.items(): print(f'허리 리본의 모양: {k} 변 길이 {say(L)}')
