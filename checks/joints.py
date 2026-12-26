"""동작마다 무릎과 손가락이 사람처럼 굽는지. python checks/joints.py [동작 pkl]
무릎: 한 장면(1/30초)에 무릎이 향하는 쪽이 도는 각도, 무릎이 옆이나 뒤로 돌아간 각도. 손가락: 마디마다 굽은 각도와 한 장면에 바뀌는 각도
v5.5 까지 (1) 백덤블링에서 오른쪽 무릎이 4장면 동안 뒤로 뒤집혔고(한 장면에 149도) (2) 달리기, 손 흔들기, 춤, 백덤블링에서 주먹을 쥔 손끝이 124~134도까지 접혀 마디 속으로 들어갔음.
둘 다 src/retarget.py 가 프리셋을 옮길 때 생긴 것: 무릎은 접히는 축을 넘겨주고(solve), 손가락은 마디마다 바로 앞 마디에 대해 줄여야 함(take)"""
import _path
import pickle, sys
import numpy as np
import rig
from scipy.spatial.transform import Rotation as Ro

TURN, SIDE = 40, 75                                          # 무릎: 한 장면에 도는 각도, 접히는 축이 골반의 좌우 축에서 벗어난 각도의 한계
BEND, SNAP = (-10, 95), 45                                   # 손가락 한 마디가 굽는 범위, 한 장면에 바뀌는 각도


def main(f='build/tracks.pkl'):
    T = pickle.load(open(f, 'rb'))['tracks']; K = rig.Skin(); P = lambda n: K.head[K.id[n]]; bad = []
    for name, c in T.items():
        k = {b: i for i, b in enumerate(c['bones'])}; q = np.asarray(c['q'], float); m = lambda b: Ro.from_quat(q[:, k[b]] / np.linalg.norm(q[:, k[b]], axis=1, keepdims=True)).as_matrix() if b in k else np.tile(np.eye(3), (len(q), 1, 1)); o = []
        for s in ('.L', '.R'):                               # 골반에서 본 자리
            A = m('leg' + s); B = A @ m('knee' + s); a = P('leg' + s); kn = a + A @ (P('knee' + s) - a); ft = kn + B @ (P('foot' + s) - P('knee' + s)); d = ft - a; d /= np.linalg.norm(d, axis=1)[:, None]; v = kn - a; v = v - (v * d).sum(1)[:, None] * d; l = np.linalg.norm(v, axis=1); v /= np.maximum(l, 1e-9)[:, None]
            bent = l > .12; t = np.degrees(np.arccos(np.clip((v[1:] * v[:-1]).sum(1), -1, 1))) * (bent[1:] & bent[:-1]); w = np.degrees(np.arccos(np.clip(np.cross(v, d)[:, 0], -1, 1))) * bent; o.append((t.max(), int(t.argmax()), w.max(), int(w.argmax())))      # 접히는 축 = v x d, 왼쪽(+x)을 봐야 함
        print(f'{name:7s} ' + '  '.join(f'{n} 무릎: 한 장면에 도는 각도 최대 {a:.0f}도 ({i / c["fps"]:.2f}초), 옆으로 돌아간 각도 최대 {w:.0f}도' for n, (a, i, w, j) in zip(('왼', '오른'), o)))
        bad += [f'{name} {n} 무릎 {a:.0f}도/{w:.0f}도' for n, (a, i, w, j) in zip(('왼', '오른'), o) if a > TURN or w > SIDE]
        lo, hi, snap = 0, 0, 0
        for f in ('index', 'middle', 'ring', 'little'):
            for e in ('.L', '.R'):
                if f + '2' + e not in k: continue
                r = [Ro.from_quat(q[:, k[f'{f}{i}{e}']]) for i in (1, 2, 3)]; x = np.array([a.as_rotvec() for a in r]); ax = np.array([0, 0, -1.0 if e == '.L' else 1.0]) if np.abs(x[1]).max() < .2 else x[1][np.linalg.norm(x[1], axis=1).argmax()]; ax = ax / np.linalg.norm(ax)
                b = np.degrees(x @ ax); lo, hi = min(lo, b.min()), max(hi, b.max()); snap = max(snap, max(np.degrees((a[:-1].inv() * a[1:]).magnitude()).max() for a in r))
        print(f'{"":7s} 손가락: 한 마디가 굽는 각도 {lo:.0f}~{hi:.0f}도, 한 장면에 바뀌는 각도 최대 {snap:.0f}도'); bad += [f'{name} 손가락 {lo:.0f}~{hi:.0f}도/{snap:.0f}도'] if lo < BEND[0] or hi > BEND[1] or snap > SNAP else []
    print('무릎과 손가락 기준 안' if not bad else '무릎과 손가락 기준 넘음: ' + ', '.join(bad))


if __name__ == '__main__': main(*sys.argv[1:2])
