"""페이스 트래킹 변형을 마구 겹쳤을 때 얼굴 면이 접히는지: 정면에서 뒤집힌 넓이(px^2). TRACK=1 DETAIL=0.32 python checks/face_fold.py [무작위로 겹쳐 볼 횟수]"""
import _path
import sys
import numpy as np
import expr, face, track
from geo import *

m = face.head_mesh(); T = m.tri(); X = lambda v: np.stack([v[..., 0] * 100, -v[..., 1] * 100], -1)
ar = lambda p: .5 * ((p[T[:, 1], 0] - p[T[:, 0], 0]) * (p[T[:, 2], 1] - p[T[:, 0], 1]) - (p[T[:, 1], 1] - p[T[:, 0], 1]) * (p[T[:, 2], 0] - p[T[:, 0], 0]))
a0 = ar(X(m.v)); front = (m.px[T][:, :, 2] < 812).all(1) & (np.abs(a0) > .05) & (m.tm == 0); sg = np.sign(np.median(a0[front])); front &= a0 * sg > .05

def fold(q):
    v = m.v + sum((m.morph[k] * w for k, w in q.items() if k in m.morph), np.zeros_like(m.v)); a = ar(X(v)) * sg; bad = front & (a < -.02); c = X(m.v)[T].mean(1)
    return -a[bad].sum(), [tuple(np.round(x).astype(int).tolist()) for x in c[bad][np.argsort(a[bad])[:3]] - [0, -(CH + CHIN / 100) * 100]]
S = lambda *n: {k + s: 1 for k in n for s in ('Left', 'Right')}
sets = {k: {k: 1} for k in track.KEYS if k in m.morph}
sets.update({'웃기': S('MouthCornerPull', 'MouthCornerSlant'), '웃기+벌림': {**S('MouthCornerPull', 'MouthCornerSlant'), 'JawOpen': 1}, '웃기+볼': {**S('MouthCornerPull', 'MouthCornerSlant', 'CheekSquint', 'MouthDimple', 'EyeSquint')}, '찡그림': S('MouthFrown', 'MouthStretch'), '오므림': S('LipPuckerUpper', 'LipPuckerLower'), '오': S('LipFunnelUpper', 'LipFunnelLower'),
             '오+벌림': {**S('LipFunnelUpper', 'LipFunnelLower'), 'JawOpen': .8}, '벌림+다묾': {'JawOpen': 1, 'MouthClosed': 1}, '이 보임': S('MouthUpperUp', 'MouthLowerDown'), '벌림+이 보임': {**S('MouthUpperUp', 'MouthLowerDown'), 'JawOpen': .7}, '오므림+벌림': {**S('LipPuckerUpper', 'LipPuckerLower'), 'JawOpen': .4}, '감음': S('EyeClosed'), '감음+볼': S('EyeClosed', 'CheekSquint', 'EyeSquint')})
sets.update({n: q for n, q in expr.EXPRESS.values()})
import human                                                 # 표정을 지은 채 말하기: 표정 9 x 입 모양 14
for n, q in expr.EXPRESS.values():
    for vn, vq in human.VISEME.items():
        if vq: sets[f'{n}+{vn}'] = {k: q.get(k, 0) + vq.get(k, 0) for k in {*q, *vq}}
rng = np.random.default_rng(3); K = [k for k in track.KEYS if k in m.morph]
for i in range((int(sys.argv[1]) if len(sys.argv) > 1 else 40) if K else 0): sets[f'무작위{i}'] = {k: float(rng.uniform(0, .7)) for k in rng.choice(K, 7, replace=False)}
r = sorted(((fold(q), n) for n, q in sets.items()), key=lambda x: -x[0][0]); print('접힌 넓이 큰 순서:'); [print(f'  {n:24s} {a:6.2f} px^2  {w}') for (a, w), n in r[:14]]; print('접힘 없음', sum(a < .02 for (a, _), _ in r), '/', len(r))
