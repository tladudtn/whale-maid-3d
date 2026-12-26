"""VRChat 판의 흔들림 뼈 줄이기: PhysBone 성능 등급을 Good 안에 맞춤 (웹과 MMD 는 원래 뼈대를 그대로 씀)

VRM Converter for VRChat 는 흔들림의 '뿌리 뼈'마다 VRCPhysBone 하나, 충돌 공마다 충돌체 하나를 만든다. 그래서
- 여러 사슬을 공통 부모(뿌리) 아래로 모아 뿌리 하나만 적음. 갈라지는 뿌리는 PhysBone 이 움직이지 않음 (Multi Child Type: Ignore)
- 뿌리는 첫 사슬의 첫 뼈와 **같은 자리**에 둠. VRM 을 읽는 다른 프로그램은 뿌리도 흔들려 하는데, 길이가 0 이면 가만히 있음
- 사슬마다 '도는 뼈 둘 + 끝 뼈'. 끝 뼈(_end)가 없으면 PhysBone 의 마지막 뼈가 움직이지 않음
등급 세는 법과 한계는 checks/vrcrank.py, 설명은 docs/physics.md"""
import numpy as np

import outfit
import rig
from geo import *

SKIRT_T = (.03, .46, 1.0)                                    # 치마 사슬의 관절 둘과 끝 (0 허리, 1 밑단)
SKIRT_BEND = (.12, .90)                                      # 두 관절의 무게가 바뀌는 구간: 넓게 펴서 한 곳에서 꺾이지 않게
HAIR_YS = (298., 418., 556.)                                 # 뒷머리 사슬의 관절 둘과 끝 (원본 px)
HAIR = {'0': ['0'], '1': ['1', '2'], '2': ['3']}             # 새 사슬: 합칠 원래 사슬. 26도와 52도는 하나로
TAIL = ([1, 2], [3, 4], [5], [6])                            # 꼬리: 합칠 원래 마디 (꼬리 끝 두 갈래는 마지막에)
LR = ('.L', '.R')


def groups(K):
    """[(뿌리 이름 또는 None, 부모, [(뼈 이름들, 관절 자리들, 끝 자리)])]. 자리는 모델 좌표"""
    at = lambda n, end=False: rig.W3(getattr(K.bones[K.id[n]], 'tail' if end else 'head')); mid = lambda a: np.mean(a, 0)
    sk = lambda j, s: [outfit.skirt_pos(np.pi if j == 5 else np.radians(rig.SKIRT_A[j - 1]) * s, t, 0.0, 0.0) for t in SKIRT_T]
    skirt = [([f'skirt{j}_1{t}', f'skirt{j}_2{t}'], sk(j, s)) for j in (1, 2, 3, 4) for s, t in ((1, '.L'), (-1, '.R'))] + [(['skirt5_1', 'skirt5_2'], sk(5, 1))]

    def lock(c, t):
        """뒷머리 사슬: 합친 사슬들의 가운데를 지나는 선에서 새 관절 높이의 자리"""
        P = mid([[at(f'hair{o}_1{t}'), *(at(f'hair{o}_{r}{t}', True) for r in range(1, 6))] for o in HAIR[c]]); y = SOLE - P[:, 1] / rig.SXY
        return [np.array([np.interp(h, y, P[:, k]) for k in range(3)]) for h in HAIR_YS]
    hair = [([f'hair{c}_1{t}', f'hair{c}_2{t}'], lock(c, t)) for c in HAIR for t in (('',) if c == '0' else LR)] + [(['ahoge1'], [at('ahoge1'), at('ahoge3', True)])]
    side = [(None, 'head', [([f'strand1{t}', f'strand2{t}'], [at('strand1' + t), at('strand3' + t), rig.W3(np.array([55 * s, 418, 790.]))])]) for s, t in ((1, '.L'), (-1, '.R'))]
    tail = [([f'tail{i + 1}' for i in range(len(TAIL))], [at(f'tail{q[0]}') for q in TAIL] + [at('tail6', True)])]
    bow = [([f'bow1{t}', f'bow2{t}'], [at('bow1' + t), at('bow2' + t), at('bow3' + t, True)]) for t in LR] if 'bow0' in K.id else []
    return [('skirtRoot', 'hips', skirt), ('hairRoot', 'head', hair), *side, (None, 'hips', tail)] + ([('bow0', None, bow)] if bow else [])      # bow0(매듭)은 원래 있는 뼈


OLD = ('skirt', 'hair', 'ahoge', 'strand', 'bang', 'sidelock', 'tail', 'fluke', 'bow1', 'bow2', 'bow3', 'bowl', 'ear')


def merge(K):
    """{원래 뼈: 새 뼈}. 치마와 뒷머리는 자리를 보고 나누므로 (사슬, None)"""
    M = {f'skirt{j}_{r}{t}': (f'skirt{j}_%d{t}', None) for j in (1, 2, 3, 4) for r in (1, 2, 3) for t in LR}; M.update({f'skirt5_{r}': ('skirt5_%d', None) for r in (1, 2, 3)})
    M.update({f'hair{o}_{r}{t}': (f'hair{c}_%d{t}', None) for c, q in HAIR.items() for o in q for r in range(1, 6) for t in (('',) if c == '0' else LR)})
    M.update({f'ahoge{i}': 'ahoge1' for i in (1, 2, 3)}); M.update({f'strand{i}{t}': f'strand{k}{t}' for i, k in ((1, 1), (2, 1), (3, 2), (4, 2)) for t in LR})
    M.update({f'{a}{i}{t}': 'head' for i in (1, 2) for a, q in (('bang', ('', *LR)), ('sidelock', LR)) for t in q})      # 앞머리와 구레나룻 위쪽: 뼈 수가 Good 의 한계까지 차 있어 머리에 붙임
    M.update({f'tail{i}': f'tail{k + 1}' for k, q in enumerate(TAIL) for i in q}); M.update({f'fluke{i}': f'tail{len(TAIL)}' for i in (1, 2)})
    M.update({f'bow{i}{t}': f'bow{k}{t}' for i, k in ((1, 1), (2, 2), (3, 2)) for t in LR}); M.update({f'bowl{t}': 'bow0' for t in LR}); M.update({f'ear{t}': 'head' for t in LR})      # 고리는 매듭과, 귀는 머리와 한 몸
    return {a: b for a, b in M.items() if a in K.id}


def source():
    """{새 뼈: [원래 뼈들]}: 구워 둔 동작(.blend)을 옮길 때 새 뼈의 회전 = 이 뼈들의 평균"""
    M = {f'skirt{j}_{k}{t}': [f'skirt{j}_{r}{t}' for r in q] for j in (1, 2, 3, 4, 5) for t in (('',) if j == 5 else LR) for k, q in ((1, (1,)), (2, (2, 3)))}
    M |= {f'hair{c}_{k}{t}': [f'hair{o}_{r}{t}' for o in q for r in rs] for c, q in HAIR.items() for t in (('',) if c == '0' else LR) for k, rs in ((1, (1, 2)), (2, (3, 4, 5)))}
    M |= {f'strand{k}{t}': [f'strand{r}{t}' for r in q] for t in LR for k, q in ((1, (1, 2)), (2, (3, 4)))} | {f'bow{k}{t}': [f'bow{r}{t}' for r in q] for t in LR for k, q in ((1, (1,)), (2, (2, 3)))}
    return M | {'ahoge1': ['ahoge1', 'ahoge2', 'ahoge3']} | {f'tail{k + 1}': [f'tail{r}' for r in q] for k, q in enumerate(TAIL)}


def weights(P, K):
    """파츠의 뼈 무게를 줄인 뼈대로 옮김. 뼈 번호는 원래 뼈대(K)의 것을 그대로 쓰므로 검사와 포즈 코드가 그대로 통함"""
    S_ = rig.S_; I = K.id; M = merge(K); old = np.array([I[a] for a in M]); Y1, Y2, Y3 = HAIR_YS
    for p in P:
        for m in p['meshes']:
            r = np.where((np.isin(m.bi, old) & (m.bw > 0)).any(1))[0]
            if not len(r): continue
            W = np.zeros((len(r), len(K.bones))); k = np.arange(len(r))
            for j in range(m.bi.shape[1]): np.add.at(W, (k, m.bi[r, j]), m.bw[r, j])
            x, y, d = rig.px(m.v[r]); V = W.copy(); V[:, old] = 0
            lo = {'s': S_(*SKIRT_BEND, rig.skirt_at(x, y, d)[1]), 'h': S_(Y2 - (Y2 - Y1) * .48, Y2 + (Y3 - Y2) * .48, y)}      # 아래 뼈의 몫
            for a, b in M.items():
                w = W[:, I[a]]
                if not w.any(): continue
                if isinstance(b, tuple): q = lo[a[0]]; V[:, I[b[0] % 1]] += w * (1 - q); V[:, I[b[0] % 2]] += w * q
                else: V[:, I[b]] += w
            bi, bw = rig.top4(V); m.bi, m.bw = m.bi.copy(), m.bw.copy(); m.bi[r], m.bw[r] = bi, bw


def skeleton(K, out, head, tail):
    """내보낼 뼈대로 바꿈: 안 쓰는 뼈를 빼고, 관절을 옮기고, 묶음의 뿌리와 끝 뼈를 더함 -> (head, tail). out 의 뼈 번호도 새로 매김. 끝 뼈(무게 없음)는 맨 뒤에 모음"""
    G = groups(K); bones, H_, T_, ends = [], [], [], []

    def add(name, parent, kind, h, t): bones.append(rig.Bone(name, parent, (0, 0, 0), None, kind)); H_.append(np.asarray(h, float)); T_.append(np.asarray(t, float))
    for i, b in enumerate(K.bones):
        if not b.name.startswith(OLD): add(b.name, b.parent, b.kind, head[i], tail[i])
    for root, parent, chains in G:
        q = chains[0][1]                                     # 갈라지는 뿌리는 첫 사슬과 같은 자리
        if root in K.id: H_[[b.name for b in bones].index(root)] = q[0]
        elif root: add(root, parent, 'root', q[0], q[1])
        for names, at in chains:
            for j, n in enumerate(names): add(n, names[j - 1] if j else root or parent, K.bones[K.id[n]].kind, at[j], at[j + 1])
            ends.append((end_of(names[0]), names[-1], 'end', at[-1], at[-1] + unit(at[-1] - at[-2]) * .06))
    for e in ends: add(*e)
    new = {b.name: i for i, b in enumerate(bones)}; to = np.array([new.get(b.name, -1) for b in K.bones])
    for _, m in out:
        k = to[m['bi']]; bad = (k < 0) & (m['bw'] > 0)
        if bad.any(): raise SystemExit(f'줄인 뼈대에 없는 뼈의 무게가 남음: { {K.bones[i].name for i in np.unique(m["bi"][bad])} }')
        m['bi'] = np.maximum(k, 0).astype(m['bi'].dtype)
    K.bones, K.head, K.id = bones, np.array(H_), new; return K.head, np.array(T_)


def end_of(first):
    """사슬의 첫 뼈 이름 -> 끝 뼈 이름 (skirt1_1.L -> skirt1_end.L, tail1 -> tail_end)"""
    s = first[-2:] if first[-2:] in LR else ''; return (first[:-2] if s else first).rstrip('1').rstrip('_') + '_end' + s


# 충돌 공은 모두 8개까지 (Good). {이름: (뼈, 원본 px 자리, 반지름 px)}. 변환하면 '점(관절)과 공'으로만 부딪히므로(bonesAsSpheres), 얇은 다리 대신
# 앞면만 다리 앞에 맞춘 큰 공을 뒤로 물려 둠: 앉을 때 치마가 옆으로 미끄러지지 않고 앞으로 밀림. 서 있을 때는 아무 관절에도 닿지 않아야 함 (checks/vrcrank.py)
# 치마에 닿는 공은 모두 치마 속 가운데 쪽에 둠: 어느 방향에서 밀어도 바깥으로 밀려나도록
def balls():
    at = lambda a, b, t, back, s: (float((a[0] + (b[0] - a[0]) * t) * s), a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t + back); hip, knee, foot = (40, 638, 855.), (51.5, 770, 852.5), (54, 893, 858.5); B = {}
    for s, t in ((1, '.L'), (-1, '.R')): B |= {'허벅지' + t: ('leg' + t, at(hip, knee, .75, 30, s), 85), '정강이' + t: ('knee' + t, at(knee, foot, .30, 40, s), 95)}
    return B | {'꼬리': ('tail1', (0, 640, 870), 104),           # 치마 뒤를 꼬리 밖으로 밀어냄. 다리에 밀려난 꼬리가 치마를 뚫지 않을 만큼 큼. 꼬리 굵기에 맞춘 작은 공을 치마 가까이 두면, 크게 흔들린 사슬이 공 안쪽에 갇혀 못 돌아옴 (checks/settle.py)
                '가슴': ('chest', (0, 417, 910), 125),        # 옆머리가 옷 속으로 들어가지 않게. 크고 뒤로 물린 공이라 가운데뿐 아니라 어깨 앞(|x| 85)까지 옷 앞면과 비슷함
                '리본 받침': ('skirt5_1', (0, 641, 922), 90),     # 허리 리본의 두 꼬리가 치마 위에 얹힘
                '등': ('spine', (0, 700, 850), 226)}           # 뒷머리가 허리 리본 바깥에 머무름


# (이름, 뿌리 뼈, 단단함, 중력, 끌림, 닿는 반지름 px, 부딪히는 공). 치마 -> 리본 -> 머리카락 차례 (앞의 것에 밀려남)
# 변환기가 바꾸는 값: Pull = 단단함 / 4 (그래서 4 를 넘기지 않음), Spring = 끌림, Gravity = 중력 / 20, Immobile(World) = 1, 이름은 PhysBone 의 Parameter 가 됨 (그래서 영문)
# 치마·리본·꼬리는 함께 고칠 것: 치마가 무르면 백덤블링에서 다리와 리본이 치마를 뚫고, 치마만 단단하고 꼬리가 무르면 늦게 따라온 꼬리가 치마 뒤를 뚫음 (checks/skirt.py vrm)
SPRINGS = [('Skirt', 'skirtRoot', 2.5, .01, .3, 6, ['허벅지.L', '허벅지.R', '정강이.L', '정강이.R', '꼬리']),
           ('WaistRibbon', 'bow0', 4.0, 0, .4, 8, ['리본 받침']),
           ('HairBack', 'hairRoot', 4.0, .02, .50, 9, ['등']),
           ('HairSide_L', 'strand1.L', 4.0, 0, .48, 6, ['가슴']), ('HairSide_R', 'strand1.R', 4.0, 0, .48, 6, ['가슴']),
           ('Tail', 'tail1', 2.2, 0, .3, 10, ['정강이.L', '정강이.R'])]      # 걷거나 달릴 때 뒤로 간 다리가 꼬리를 밀어냄. '꼬리' 공이 작으면(90) 밀려난 꼬리가 치마를 뚫음. 허벅지 공까지 달면 다리가 더 안 들어가지만, 앞으로 넘어간 꼬리가 두 허벅지에 걸려 못 돌아옴 (checks/settle.py)
