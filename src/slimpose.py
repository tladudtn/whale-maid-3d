"""면을 줄일 때 오차를 함께 재는 자세들: 실제 동작에서 가장 크게 움직인 장면 10 + VRChat 에서 흔한 자세 5 (T, 팔 들기, 앞으로 뻗기, 앉기) + 모든 관절을 크게 돌린 자세 4. -> data/slim_pose.npy (자세, 뼈, 3, 4)
장면은 있던 파일과 같은 것을 다시 고름. 새로 고르려면 --new
지금 파일은 일부러 v5.5 에서 녹화한 것을 둠: 그때의 백덤블링은 치마가 뒤집히고 발목이 크게 꺾여 더 혹독한 시험임. v5.6 의 얌전한 동작으로 다시 녹화했더니 양말이 17칸 → 9칸으로 줄고
구두 입구가 각졌음. 그래서 뼈 수가 바뀌어 꼭 필요할 때만 돌리고(--force 로 억지로), 그 뒤에는 구두·양말·치마가 거칠어지지 않았는지 봄"""
import os
import re
import sys
import numpy as np
import rig
sys.path.append('checks')
import leak
import poke
from riglab import RigLab

OLD = np.load('data/slim_pose.npy') if os.path.exists('data/slim_pose.npy') else None
if OLD is not None and OLD.shape[1] == len(rig.Skin().bones) and not {'--force', '--new'} & set(sys.argv): raise SystemExit('뼈 수가 그대로라 다시 녹화하지 않음 (이유는 이 파일 맨 위에). 그래도 하려면 --force')
js = re.search(r'fr = L\.pg\.evaluate\("""(.*?)""", (\[.*?\])\)', open('checks/pierce_hair.py', encoding='utf-8').read(), re.S).group(1)
K = rig.Skin(); L = RigLab(); A = []
for clip, sec, n in (('walk', 3, 1), ('run', 3, 1), ('dance', 17, 3), ('flip', 3, 3), ('turn', 9, 1), ('curtsy', 6, 1)):
    fr = np.array(L.pg.evaluate(js, [clip, sec])).reshape(-1, len(K.bones), 3, 4); H = np.array([K.head[i] for i in range(len(K.bones))]); q = np.einsum('fbij,bj->fbi', fr[..., :3], H) + fr[..., 3]; q = q - q.mean(1, keepdims=True)
    if OLD is not None and '--new' not in sys.argv: pick = [int(np.abs(fr[:, :6] - o[None, :6]).max((1, 2, 3)).argmin()) for o in OLD[len(A):len(A) + n]]      # 전에 고른 장면 그대로 (뼈를 더해도 다른 파츠의 결과가 흔들리지 않게)
    else:
        pick = [int(np.argmax(np.linalg.norm(q - q[0], axis=2).mean(1)))]      # 서로 가장 다른 장면들
        while len(pick) < n: d = np.min([np.linalg.norm(q - q[p], axis=2).mean(1) for p in pick], 0); pick.append(int(d.argmax()))
    A += [fr[p] for p in pick]
L.close(); rng = np.random.default_rng(7); E, rx = leak.more(K), poke.rx
sit = {'leg.L': rx(-82), 'leg.R': rx(-82), 'knee.L': rx(80), 'knee.R': rx(80), 'arm.L': rx(-30), 'arm.R': rx(-30), **{f'skirt{i}_1.{s}': rx(a) for s in 'LR' for i, a in ((1, -62), (2, -40), (3, -12), (4, 20))}}
A += [rig.pose(K, R)[:, :3] for R in (E['T'], E['up45'], E['up'], E['fwd85'], sit)]
turn = lambda g, k: (lambda ax: rig.rot(ax / np.linalg.norm(ax), float(g.uniform(18, 46)) * k))(g.normal(size=3)); rib, bng = np.random.default_rng(11), np.random.default_rng(13)      # rib, bng: 허리 리본과 앞머리·옆머리 끝은 난수를 따로 씀 (그 뼈를 고쳐도 다른 파츠의 시험 자세는 그대로)
for k in range(4):                                            # 관절마다 다른 쪽으로 크게 (손가락·팔꿈치·무릎·꼬리·머리카락·치마 모두)
    R = {}
    for b in K.bones:
        if b.kind in ('ribbon', 'knot'): R.update({b.name: turn(rib, .3)} if b.kind == 'ribbon' else {}); continue
        if b.kind == 'bang' or b.name[:7] == 'strand4': R[b.name] = turn(bng, .25 if b.kind == 'bang' else .4); continue
        R[b.name] = turn(rng, 1 if b.kind == 'body' else .6)
        if b.name[:-2] == 'skirt4_3': turn(rng, 1); turn(rng, 1)      # v5.1 까지 리본 뼈가 있던 자리의 난수
    A.append(rig.pose(K, R)[:, :3])
A = np.array(A); np.save('data/slim_pose.npy', A.astype(np.float32)); print(A.shape, [b.kind for b in K.bones][:3], sorted({b.kind for b in K.bones}))
