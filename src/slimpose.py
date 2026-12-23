"""면을 줄일 때 오차를 함께 재는 자세들: 실제 동작에서 가장 크게 움직인 장면 10 + VRChat 에서 흔한 자세 5 (T, 팔 들기, 앞으로 뻗기, 앉기) + 모든 관절을 크게 돌린 자세 4. -> data/slim_pose.npy (자세, 뼈, 3, 4)"""
import re
import sys
import numpy as np
import rig
sys.path.append('checks')
import leak
import poke
from riglab import RigLab

js = re.search(r'fr = L\.pg\.evaluate\("""(.*?)""", (\[.*?\])\)', open('checks/pierce_hair.py', encoding='utf-8').read(), re.S).group(1)
K = rig.Skin(); L = RigLab(); A = []
for clip, sec, n in (('walk', 3, 1), ('run', 3, 1), ('dance', 17, 3), ('flip', 3, 3), ('turn', 9, 1), ('curtsy', 6, 1)):
    fr = np.array(L.pg.evaluate(js, [clip, sec])).reshape(-1, len(K.bones), 3, 4); H = np.array([K.head[i] for i in range(len(K.bones))]); q = np.einsum('fbij,bj->fbi', fr[..., :3], H) + fr[..., 3]; q = q - q.mean(1, keepdims=True)
    pick = [int(np.argmax(np.linalg.norm(q - q[0], axis=2).mean(1)))]      # 서로 가장 다른 장면들
    while len(pick) < n: d = np.min([np.linalg.norm(q - q[p], axis=2).mean(1) for p in pick], 0); pick.append(int(d.argmax()))
    A += [fr[p] for p in pick]
L.close(); rng = np.random.default_rng(7); E, rx = leak.more(K), poke.rx
sit = {'leg.L': rx(-82), 'leg.R': rx(-82), 'knee.L': rx(80), 'knee.R': rx(80), 'arm.L': rx(-30), 'arm.R': rx(-30), **{f'skirt{i}_1.{s}': rx(a) for s in 'LR' for i, a in ((1, -62), (2, -40), (3, -12), (4, 20))}}
A += [rig.pose(K, R)[:, :3] for R in (E['T'], E['up45'], E['up'], E['fwd85'], sit)]
for k in range(4):                                            # 관절마다 다른 쪽으로 크게 (손가락·팔꿈치·무릎·꼬리·머리카락·치마 모두)
    R = {}
    for b in K.bones:
        ax = rng.normal(size=3); ax /= np.linalg.norm(ax); R[b.name] = rig.rot(ax, float(rng.uniform(18, 46)) * (1 if b.kind == 'body' else .6))
    A.append(rig.pose(K, R)[:, :3])
A = np.array(A); np.save('data/slim_pose.npy', A.astype(np.float32)); print(A.shape, [b.kind for b in K.bones][:3], sorted({b.kind for b in K.bones}))
