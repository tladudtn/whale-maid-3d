"""머리카락·치마·꼬리의 흔들림(페이지의 물리)을 움직임마다 계산해 GLB 애니메이션에 구워 넣음. build.py 와 web/build.mjs 다음에 실행"""
import os
import pickle

import numpy as np

import glb
import mats
import memo
import rig
from credit import KO as CREDIT

JS = """([id, warm, n]) => { const r = window.model.rig, soft = r.soft.map((s) => s.i).sort((a, b) => a - b), out = [], q = r.W[0].clone(); r.clip = null; r.play(id, 0); r.settle(); r.pose(0); r.solve(0, true);
  for (let i = 0; i < warm * 2; i++) r.update(1 / 60);
  for (let i = 0; i < n; i++) { const a = []; for (const k of soft) { q.copy(r.W[r.parent[k]]).invert().multiply(r.W[k]); a.push(q.x, q.y, q.z, q.w); } out.push(a); r.update(1 / 60); r.update(1 / 60); } return [soft, out]; }"""


def soft_tracks(TR, names):
    """{이름: (흔들리는 뼈 이름들, 부모 기준 회전 [n, 뼈, 4])}. 한두 바퀴를 먼저 돌려 되풀이가 자리 잡은 뒤의 한 바퀴를 씀"""
    from riglab import RigLab
    L = RigLab(); out = {}
    for name, c in TR.items():
        n = c['n']; warm = n * max(1, int(np.ceil(120 / n))); over = 8
        ids, q = L.pg.evaluate(JS, [name, warm, n + over]); q = np.array(q).reshape(n + over, -1, 4)
        for i in range(1, len(q)): f = (q[i] * q[i - 1]).sum(-1) < 0; q[i][f] *= -1
        gap = np.degrees(2 * np.arccos(np.clip(np.abs((q[0] * q[n]).sum(-1)), 0, 1)))
        for i in range(over):                                # 끝에서 처음으로 이어지는 자리를 매끄럽게: 처음 몇 프레임을 다음 바퀴의 값에서 넘어오게
            k = (i + 1) / (over + 1); k = k * k * (3 - 2 * k); a, b = q[n + i], q[i]; b = b * np.where((a * b).sum(-1, keepdims=True) < 0, -1, 1); m = a * (1 - k) + b * k; q[i] = m / np.linalg.norm(m, axis=-1, keepdims=True)
        out[name] = ([names[i] for i in ids], q[:n]); print(f'{name:7s} {n}프레임, 한 바퀴 뒤 어긋남 최대 {gap.max():.1f}도')
    L.close(); return out


def merge(TR, soft):
    """몸의 움직임 표에 흔들리는 뼈를 더함"""
    out = {}
    for name, c in TR.items():
        b, q = soft[name]; keep = [i for i, x in enumerate(c['bones']) if x not in b]
        out[name] = dict(c, bones=[c['bones'][i] for i in keep] + b, q=np.concatenate([c['q'][:, keep], q], 1))
    return out


if __name__ == '__main__':
    P = pickle.load(open('build/parts.pkl', 'rb')); K = rig.Skin(); D = pickle.load(open('build/tracks.pkl', 'rb')); S = memo.call(soft_tracks, D['tracks'], [b.name for b in K.bones], files=('out/lab.html', 'out/all_q.glb', 'out/page.glb', 'build/page/motion.bin')); full = merge(D['tracks'], S)
    pickle.dump(full, open('build/tracks_full.pkl', 'wb'))
    d, tris = glb.export(P, mats.table(), CREDIT, extras=D['info'], skel=K, clips=full); open('out/whale_maid_v4.glb', 'wb').write(d); print('GLB', round(os.path.getsize('out/whale_maid_v4.glb') / 1e6, 2), 'MB, 움직임', len(full), '개')
