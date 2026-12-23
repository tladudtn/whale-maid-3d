"""팔을 내리거나 들 때 어깨의 천과 살이 뒤집혀 접히는 넓이를 잼 (px²). python checks/foldover.py [parts.pkl ...]"""
import _path
import pickle, sys
import numpy as np
import rig
from geo import *


def posed(K, down, fwd=0.0):
    """팔을 수평에서 down 도 내리고 fwd 도 앞으로 돌린 자세의 뼈 행렬 (기본 자세 기준)"""
    R = rig.arm_pose(K, down)
    if fwd:
        for s, t in ((1, '.L'), (-1, '.R')):
            a = np.radians(-fwd * s); c, q = np.cos(a), np.sin(a); R['arm' + t] = np.array([[c, 0, q], [0, 1, 0], [-q, 0, c]]) @ R['arm' + t]
    return rig.pose(K, R)


def folded(m, M, box=(34, 110, 340, 440)):
    """(뒤집힌 넓이, 그중 바깥(위·앞·뒤)을 보던 면의 넓이). 원래 면의 방향을 가중 평균 회전으로 옮긴 것과 새 면의 방향을 견줌"""
    t = m.tri(); x, y, d = rig.px(m.v); c = np.stack([np.abs(x), y], 1)[t].mean(1); k = (c[:, 0] > box[0]) & (c[:, 0] < box[1]) & (c[:, 1] > box[2]) & (c[:, 1] < box[3])
    if hasattr(m, 'mats'): k &= ~np.isin(np.array(m.mats)[m.tm], ['lining', 'plain'])
    t = t[k]; v = rig.deform(m.v, m.bi, m.bw, M); f = lambda q: np.cross(q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]]); n0, n1 = f(m.v), f(v)
    n = rig.deform_n(np.repeat(unit(n0), 3, 0), m.bi[t].reshape(-1, 4), m.bw[t].reshape(-1, 4), M).reshape(-1, 3, 3).mean(1); a = np.linalg.norm(n1, axis=1) / 2 * 1e4
    return a[(n1 * n).sum(1) < 0].sum(), a.sum()


if __name__ == '__main__':
    K = rig.Skin()
    for f in sys.argv[1:] or ['build/parts.pkl']:
        P = {p['id']: p for p in pickle.load(open(f, 'rb'))}
        for pid in ('base', 'dress', 'apron'):
            print(f[-24:], pid, ' '.join(f"{lab} {folded(P[pid]['meshes'][0], posed(K, *a))[0]:.0f}" for lab, a in (('내림80', (80,)), ('내림70', (70,)), ('내림60', (60,)), ('내림45', (45,)), ('수평', (0,)), ('위45', (-45,)), ('위80', (-80,)), ('앞40', (20, 40)), ('앞80', (20, 80)))))
