"""VRM·FBX 공통: 파츠 묶음, 사람 뼈 이름, 표정 묶음, T 자세 데이터"""
import numpy as np

import expr
import rig
import track
from geo import *

HEIGHT = 1.20                                                # 정수리까지 (m)
KV = HEIGHT / ((SOLE - HAIR_TOP) * rig.SXY)
MESHES = [('Face', ['face', 'eyeWhite', 'iris', 'lashes', 'brows', 'mouth']), ('Body', ['base', 'tail', 'ears']), ('Hair', ['hairBack']),
          ('Bangs_C', ['bangC']), ('Bangs_L', ['bangL']), ('Bangs_R', ['bangR']), ('Sidelock_L', ['sideL']), ('Sidelock_R', ['sideR']), ('Ahoge', ['ahoge']), ('Dress', ['dress', 'skirtRibbons', 'chest']),
          ('Apron', ['apron']), ('Shoes', ['socks', 'shoes']), ('Headband', ['headdress'])]
MATS = ['face', 'eyes', 'body', 'hair', 'cloth']
_F = {'thumb': ('Thumb', ('Proximal', 'Intermediate', 'Distal')), 'index': ('Index', ('Proximal', 'Intermediate', 'Distal')), 'middle': ('Middle', ('Proximal', 'Intermediate', 'Distal')), 'ring': ('Ring', ('Proximal', 'Intermediate', 'Distal')), 'little': ('Little', ('Proximal', 'Intermediate', 'Distal'))}
HUMAN = {'hips': 'Hips', 'spine': 'Spine', 'chest': 'Chest', 'neck': 'Neck', 'head': 'Head'}
for t, S_ in (('.L', 'Left'), ('.R', 'Right')):
    HUMAN.update({'eye' + t: S_ + 'Eye', 'shoulder' + t: S_ + 'Shoulder', 'arm' + t: S_ + 'UpperArm', 'elbow' + t: S_ + 'LowerArm', 'hand' + t: S_ + 'Hand', 'leg' + t: S_ + 'UpperLeg', 'knee' + t: S_ + 'LowerLeg', 'foot' + t: S_ + 'Foot', 'toe' + t: S_ + 'Toes'})
    for f, (n, j) in _F.items():
        for i in (1, 2, 3):
            HUMAN[f'{f}{i}{t}'] = S_ + n + j[i - 1]


def bone_name(n):
    """사람 뼈는 유니티 이름, 나머지는 알아보기 쉬운 이름"""
    if n in HUMAN:
        return HUMAN[n]
    if n == 'root':
        return 'Root'
    s = {'.L': '_L', '.R': '_R'}.get(n[-2:], ''); b = n[:-2] if s else n
    for a, c in (('hair', 'HairBack'), ('strand', 'HairSide'), ('sidelock', 'Sidelock'), ('bang', 'Bangs'), ('ahoge', 'Ahoge'), ('skirt', 'Skirt'), ('bow0', 'WaistRibbon'), ('bowl', 'WaistRibbonLoop'), ('bow', 'WaistRibbon'), ('tail', 'Tail'), ('fluke', 'TailFin'), ('ear', 'Ear')):
        if b.startswith(a):
            return c + b[len(a):] + s
    return n


# 표정. 모델의 변형 이름에서 L/R 은 화면 기준이라 캐릭터의 왼쪽 눈 = _R. 내보낼 때는 캐릭터 기준의 알아보기 쉬운 이름으로 바꿈
PART = {'blink_R': 'Eye_Close_L', 'blink_L': 'Eye_Close_R', 'happy_R': 'Eye_Joy_L', 'happy_L': 'Eye_Joy_R', 'surprise': 'Eye_Surprised', 'half': 'Eye_Half', 'eye_angry': 'Eye_Angry', 'eye_sad': 'Eye_Sad', 'eye_fun': 'Eye_Smile', 'eye_wet': 'Eye_Teary',
        'brow_angry': 'Brow_Angry', 'brow_sad': 'Brow_Sad', 'brow_up': 'Brow_Up', 'brow_down': 'Brow_Down', 'mouth_open': 'Mouth_A', 'mouth_i': 'Mouth_I', 'mouth_u': 'Mouth_U', 'mouth_e': 'Mouth_E', 'mouth_o': 'Mouth_O',
        'mouth_laugh': 'Mouth_Laugh', 'mouth_gasp': 'Mouth_Gasp', 'mouth_sorrow': 'Mouth_Small', 'smile_wide': 'Mouth_Smile', 'mouth_angry': 'Mouth_Angry', 'mouth_sad': 'Mouth_Frown', 'mouth_cat': 'Mouth_Cat'}
FACE = {'smile': 'Face_Smile', 'happy': 'Face_Happy', 'wink': 'Face_Wink', 'surprise': 'Face_Surprised', 'angry': 'Face_Angry', 'sad': 'Face_Sad', 'cry': 'Face_Teary', 'sleepy': 'Face_Sleepy', 'cat': 'Face_Cat'}      # 표정 한 벌을 슬라이더 하나로
I_, A_, U_, O_, E_ = 'mouth_i', 'mouth_open', 'mouth_u', 'mouth_o', 'mouth_e'
VISEME = {'sil': {}, 'pp': {U_: .10}, 'ff': {I_: .35}, 'th': {A_: .30, O_: .10}, 'dd': {I_: .5, A_: .25}, 'kk': {A_: .4, I_: .35}, 'ch': {I_: .85}, 'ss': {I_: .75}, 'nn': {A_: .18, I_: .5}, 'rr': {I_: .4, O_: .3},
          'aa': {A_: 1}, 'e': {E_: 1}, 'ih': {I_: 1}, 'oh': {O_: 1}, 'ou': {U_: .92}}


def shapes(morph):
    """모델의 변형 -> [(내보낼 이름, 옮긴 양)]: 부위별 26, 표정 한 벌 9, 입 모양(vrc.v_*) 15, 페이스 트래킹 79"""
    zero = np.zeros_like(next(iter(morph.values()))); mix = lambda q: sum((morph[k] * w for k, w in q.items()), zero.copy())
    out = [(n, morph[k]) for k, n in PART.items() if k in morph] + [(n, mix(expr.EXPRESS[k][1])) for k, n in FACE.items()]
    for n, q in VISEME.items():
        d = mix(q)
        if not q: d[int(np.abs(morph[A_]).sum(1).argmax())] += [0, -.0006, 0]      # 아무것도 안 움직이는 변형은 유니티가 지우므로, 보이지 않을 만큼만 움직임
        out.append(('vrc.v_' + n, d))
    return out + [(k, morph[k]) for k in track.KEYS if k in morph]


def names(path):
    """경량판 묶음(pickle)에 들어갈 얼굴 셰이프 키 이름 전부"""
    import pickle
    has = {k for c in pickle.load(open(path, 'rb'))[0] for k in c.morph}
    return {n for k, n in PART.items() if k in has} | set(FACE.values()) | {'vrc.v_' + n for n in VISEME} | {k for k in track.KEYS if k in has}


# VRM 표정: (이름, 표준 이름, {내보낸 변형: 세기}). 뒤의 52개는 iPhone 방식(퍼펙트 싱크) 이름
PRESET = [('Neutral', 'neutral', {}), ('A', 'a', {'Mouth_A': 1}), ('I', 'i', {'Mouth_I': 1}), ('U', 'u', {'Mouth_U': 1}), ('E', 'e', {'Mouth_E': 1}), ('O', 'o', {'Mouth_O': 1}),
          ('Blink', 'blink', {'Eye_Close_L': 1, 'Eye_Close_R': 1}), ('Blink_L', 'blink_l', {'Eye_Close_L': 1}), ('Blink_R', 'blink_r', {'Eye_Close_R': 1}),
          ('Joy', 'joy', {'Face_Happy': 1}), ('Angry', 'angry', {'Face_Angry': 1}), ('Sorrow', 'sorrow', {'Face_Sad': 1}), ('Fun', 'fun', {'Face_Smile': 1}),
          ('LookUp', 'lookup', {}), ('LookDown', 'lookdown', {}), ('LookLeft', 'lookleft', {}), ('LookRight', 'lookright', {}),
          ('Surprised', 'unknown', {'Face_Surprised': 1}), ('Teary', 'unknown', {'Face_Teary': 1}), ('Wink', 'unknown', {'Face_Wink': 1}), ('Sleepy', 'unknown', {'Face_Sleepy': 1}), ('CatMouth', 'unknown', {'Face_Cat': 1})]
PERFECT = [(n, 'unknown', {k: 1 for k in v}) for n, v in track.ARKIT.items()]


def posed(C, K, down=0.0):
    """조각들을 T 자세로 -> 뼈 자리와 함께"""
    M = rig.pose(K, rig.arm_pose(K, down))
    out = []
    for c in C:
        v, n = rig.rebase(c.v, c.n, c.bi, c.bw, M); out.append(dict(c=c, v=v, n=n))
    head = np.array([(M[i] @ np.append(K.head[i], 1))[:3] for i in range(len(K.bones))])
    tail = np.array([(M[i] @ np.append(rig.W3(b.tail) if b.tail is not None else K.head[i] + [0, .1, 0], 1))[:3] for i, b in enumerate(K.bones)])
    return out, head, tail


def trim(K, out, head, tail):
    """허리 리본 뼈에 붙은 점이 하나도 없으면(앞치마 없이 내보낼 때) 그 뼈를 뺌"""
    b = [i for i, q in enumerate(K.bones) if q.name.startswith('bow')]
    if not b or any((np.isin(m['bi'], b) & (m['bw'] > 0)).any() for _, m in out): return head, tail
    keep = np.array([i for i in range(len(K.bones)) if i not in b]); to = np.zeros(len(K.bones), int); to[keep] = np.arange(len(keep))
    for _, m in out: m['bi'] = to[m['bi']].astype(m['bi'].dtype)
    K.bones = [K.bones[i] for i in keep]; K.id = {q.name: i for i, q in enumerate(K.bones)}; K.head = K.head[keep]; return head[keep], tail[keep]


def meshes(C, K, down=0.0):
    """[(이름, dict(v, n, uv, bi, bw, morph, prim: [(재질, 삼각형)]))]"""
    Q, head, tail = posed(C, K, down)
    out = []
    for name, pids in MESHES:
        V, N, U, BI, BW, L, prim, n = [], [], [], [], [], [], {}, 0
        keys = sorted({k for q in Q if q['c'].pid in pids for k in q['c'].morph})
        mo = {k: [] for k in keys}
        for q in sorted((q for q in Q if q['c'].pid in pids), key=lambda q: (MATS.index(q['c'].group), pids.index(q['c'].pid))):
            c = q['c']
            V.append(q['v']); N.append(q['n']); U.append(c.uv); BI.append(c.bi); BW.append(c.bw); L.append(c.line)
            prim.setdefault(c.group, []).append(c.tri + n); n += len(c.v)
            for k in keys:
                mo[k].append(c.morph.get(k, np.zeros((len(c.v), 3))))
        cat = np.concatenate
        out.append((name, dict(v=cat(V), n=unit(cat(N)), uv=np.clip(cat(U), 0, 1), bi=cat(BI), bw=cat(BW), line=cat(L), morph={k: cat(d) for k, d in mo.items()}, prim=[(g, cat(t)) for g, t in prim.items()])))
    return (out, *trim(K, out, head, tail))
