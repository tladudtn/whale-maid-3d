"""머리카락 끝이 흔들리는 폭(px)과 빠르기: 머리나 가슴에서 본 끝점. python tools/sway.py web|mmd|vrm [비교할 판의 이름]
이름: ./make.sh keep 으로 남긴 판. 그 판의 몇 % 인지도 적음 (web 만)"""
import _path
import pickle, sys
import numpy as np
import rig
from riglab import RigLab
GROUP = (('뒷머리 가운데', ('hair0', 'hair1')), ('뒷머리 바깥', ('hair2', 'hair3')), ('옆머리', ('strand',)), ('더듬이', ('ahoge',)))
K = rig.Skin(); TIP = [b.name for b in K.bones if b.kind == 'hair' and not any(c.parent == b.name for c in K.bones)]


JS = """([id, n, warm]) => { const r = window.model.rig, H = r.id[{ world: 'chest' }[window.frame_] || window.frame_ || 'head'], q = r.W[0].clone(), v = r.X[0].clone(), S = r.soft.filter((s) => r.kind[s.i] === 'hair' && !r.kind.some((k, j) => k === 'hair' && r.parent[j] === s.i)).map((s) => s.i), out = [];
  r.clip = null; r.play(id, 0); r.settle(); r.pose(0); r.solve(0, true); for (let i = 0; i < warm * 2; i++) r.update(1 / 60);
  const rest = S.map((i) => r.h[i].clone().add(r.v[i]).sub(r.h[H]).toArray());
  for (let i = 0; i < n * 2; i++) { r.update(1 / 60); if (window.frame_ === 'world') q.identity(); else q.copy(r.W[H]).invert(); out.push(S.map((k) => v.copy(r.springs.get(k).cur).sub(r.X[H]).applyQuaternion(q).toArray())); }
  return [S.map((i) => window.names[i]), rest, out]; }"""


def sway(L, clips=('idle', 'walk', 'run', 'turn', 'wave', 'dance', 'curtsy', 'flip')):
    """{동작: {묶음: (폭 px, 빠르기 px/초)}}  폭 = 가장 많이 움직인 방향의 끝에서 끝, 묶음 안에서 가장 큰 것"""
    out = {}
    for c in clips:
        n = L.pg.evaluate("id => window.model.rig.clips[id].n", c); names, rest, X = L.pg.evaluate(JS, [c, n, max(n, 90)]); X = np.array(X) * 100
        for g, pre in GROUP:
            i = [k for k, nm in enumerate(names) if nm.startswith(pre)]; w, s = [], []
            for k in i:
                p = X[:, k] - X[:, k].mean(0); a = np.linalg.svd(p, full_matrices=False)[2][0]; q = p @ a; w.append(np.percentile(q, 99) - np.percentile(q, 1)); s.append(np.abs(np.diff(X[:, k], axis=0)).sum(1).mean() * 60)
            out.setdefault(c, {})[g] = (max(w), max(s))
    return out



def stat(P, dt):
    """P [n, 끝점, 3] px -> {묶음: (폭, 빠르기)}"""
    out = {}
    for g, pre in GROUP:
        w, s = [], []
        for k, n in enumerate(TIP):
            if not n.startswith(pre): continue
            p = P[:, k] - P[:, k].mean(0); a = np.linalg.svd(p, full_matrices=False)[2][0]; q = p @ a; w.append(np.percentile(q, 99) - np.percentile(q, 1)); s.append(np.abs(np.diff(P[:, k], axis=0)).sum(1).mean() / dt)
        out[g] = (max(w), max(s))
    return out


def mmd():
    from mmdview import MMD
    import pmx
    info = pickle.load(open('build/pmx_info.pkl', 'rb')); by = {b['src']: b for b in info['bones'] if b['src']}; v = pickle.load(open('build/vmd_info.pkl', 'rb')); b = MMD('/pmx/all.vmd', True); nm = [by[t]['name'] for t in TIP]
    tl = [by[t]['tail'] if not isinstance(by[t]['tail'], str) else [0, -1, 0] for t in TIP]
    js = """([n, nm, tl, ch]) => { const V = window.mesh.position.constructor, s = window.mesh.skeleton.bones, B = nm.map((x) => s.find((q) => q.name === x)), C = s.find((q) => q.name === ch), o = [], v = new V(), c = new V();
      for (let i = 0; i < n; i++) { window.helper.update(1 / 30); window.mesh.updateMatrixWorld(true); C.getWorldPosition(c); o.push(B.map((q, k) => v.set(tl[k][0], tl[k][1], -tl[k][2]).applyMatrix4(q.matrixWorld).sub(c).toArray())); } return o; }"""
    X = np.array(b.pg.evaluate(js, [v['n'], nm, [list(map(float, t)) for t in tl], '上半身2'])) / pmx.KM * 100; b.close(); at = v['at'] + [('', v['n'])]
    return {p: stat(X[i + 6:j - 2], 1 / 30) for (p, i), (_, j) in zip(at, at[1:])}


def vrm():
    from vrmview import VRM
    import human
    b = VRM(); T = np.array([rig.W3(K.bones[K.id[t]].tail) for t in TIP]); C = K.head[K.id['chest']]; D = np.diag([-1.0, 1, -1]); out = {}
    for c, n in (('stand', 90), ('twist', 240), ('legs', 240), ('bow', 240), ('spin', 270)):
        X = []
        for r in b.pg.evaluate("([c, n]) => window.motion(c, n)", [c, n]):
            def go(name, p): m = np.array(r[human.bone_name(name)]).reshape(4, 4).T; return D @ (m[:3, :3] @ (D @ p * human.KV) + m[:3, 3]) / human.KV
            m = np.array(r[human.bone_name('head')]).reshape(4, 4).T; R = D @ m[:3, :3] @ D; c0 = go('head', K.head[K.id['head']]); X.append([R.T @ (go(t, p) - c0) for t, p in zip(TIP, T)])      # 머리에서 본 자리: 관성으로 뒤처지는 몫만
        out[c] = stat(np.array(X) * 100, .05)
    b.close(); return out


def show(r, base=None):
    print(f"{'동작':8s}" + ''.join(f'{g:>20s}' for g, _ in GROUP))
    for c, q in r.items(): print(f'{c:8s}' + ''.join(f'{q[g][0]:8.0f}px {q[g][1]:5.0f}/s' + (f' {q[g][0] / max(base[c][g][0], 1e-6) * 100:3.0f}%' if base else '') for g, _ in GROUP))


if __name__ == '__main__':
    kind = sys.argv[1] if len(sys.argv) > 1 else 'web'
    if kind != 'web': show(dict(mmd=mmd, vrm=vrm)[kind]()); sys.exit()
    b = None
    for root in ([f'build/keep/{sys.argv[2]}'] if len(sys.argv) > 2 else []) + ['.']:
        L = RigLab(root); L.pg.evaluate("() => { window.names = Object.entries(window.model.rig.id).sort((a, b) => a[1] - b[1]).map((e) => e[0]); }"); r = sway(L); L.close(); print('---', root); show(r, b); b = b or r
