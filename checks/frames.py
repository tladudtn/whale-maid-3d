"""동작을 흔들림까지 돌려 장면마다 뼈 행렬을 모음. 세 판 모두 우리 뼈대(rig.Skin)의 번호와 좌표로 맞춰 줌
frames.take('web'|'mmd'|'vrm', {동작: 몇 장면마다 하나(1 = 1/30초)}, root='.') -> {동작: [장면, 뼈, 3, 4]}. root: ./make.sh keep 으로 남긴 판의 폴더"""
import _path
import pickle
import numpy as np
import memo, rig

SEC = dict(idle=4, walk=3, run=2, turn=9, wave=5, dance=17, curtsy=5.6, flip=3.3)      # 웹에서 돌리는 길이(초). 백덤블링은 두 번째 뛰는 데까지
WEB = """([c, sec, every, warm]) => { const r = window.model.rig, o = []; r.clip = null; r.play(c, 0); r.settle(); r.pose(0); r.solve(0, true);
  for (let k = 0; k < 60 * (sec + warm); k++) { r.update(1 / 60); if (k >= 60 * warm && k % every === every - 1) o.push(Array.from(r.data)); } return o; }"""
MMD = """([a, b, dt]) => { const o = []; for (let i = 0; i < b; i++) { window.helper.update(1 / 30); if (i < a || (i - a) % dt) continue; window.mesh.updateMatrixWorld(true);
  const s = window.mesh.skeleton, r = {}; s.bones.forEach((q, j) => { r[q.name] = q.matrixWorld.clone().multiply(s.boneInverses[j]).elements.slice(); }); o.push(r); } return o; }"""


def web(want, root='.'):
    from riglab import RigLab
    L = RigLab(root); out = {c: np.array(L.pg.evaluate(WEB, [c, SEC[c], 2 * n, 0 if c == 'flip' else 1]), float).reshape(-1, L.pg.evaluate('window.model.rig.n'), 3, 4) for c, n in want.items()}; L.close(); return out


def mmd(want, root='.'):
    import mmdview, pmx
    K = rig.Skin(); info = pickle.load(open('build/pmx_info.pkl', 'rb')); name = {b['src']: b['name'] for b in info['bones'] if b['src']}; v = pickle.load(open('build/vmd_info.pkl', 'rb')); at = v['at'] + [('', v['n'])]
    B = mmdview.MMD('/pmx/all.vmd', True, pmx=root + '/build/pmx'); AP = rig.pose(K, rig.arm_pose(K, pmx.DOWN)); out = {}; now = 0      # AP: MMD 의 기본 자세는 팔을 40도 내린 자세
    for (c, i), (_, j) in zip(at, at[1:]):
        if c not in want: continue
        F = B.pg.evaluate(MMD, [i - now, j - now, want[c]]); now = j; R = []
        for r in F:
            M = np.tile(np.eye(4), (len(K.bones), 1, 1))
            for k, q in enumerate(K.bones):
                e = r.get(name.get(q.name, ''))
                if e is not None: m = np.array(e).reshape(4, 4).T; M[k][:3, :3] = m[:3, :3]; M[k][:3, 3] = m[:3, 3] / pmx.KM
                M[k] = M[k] @ np.vstack([AP[k][:3], [0, 0, 0, 1]])
            R.append(M[:, :3])
        out[c] = np.array(R)
    B.close(); return out


def vrm(want, root='.'):
    from vrmview import CLIPS, moves
    n = dict(CLIPS, flip=168, run=184, dance=1028, turn=528, curtsy=336)
    return {c: np.array(F)[::want[c], :, :3] for c, F, _ in moves(rig.Skin(), root + '/build/whale_maid.vrm', [(c, n[c]) for c in want], 2)}


def each(fn, X):
    """장면마다 fn 을 여러 프로세스로 나눠 돌림. 결과와 순서는 [fn(x) for x in X] 와 같음. 물리는 앞 장면에서 이어지므로 못 나누지만, 뚫렸는지 보는 것은 장면마다 따로임"""
    X = list(X)
    if memo.hands(len(X) or 1) < 2: return [fn(x) for x in X]
    with memo.fork(fn, len(X)) as p: return p.map(memo._go, X, chunksize=4)


def take(kind, want, root='.'): return dict(web=web, mmd=mmd, vrm=vrm)[kind](want, root)
