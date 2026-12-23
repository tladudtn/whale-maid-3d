"""손 모양: 주먹, 펴기, 가리키기, 브이, 락앤롤, 총, 엄지 (VRChat 의 손동작 7개와 같은 모양). 페이지의 '손 모양'과 사진 도구(tools/hands.py)가 씀
VRChat 에서는 손가락 뼈 30개가 사람 뼈로 이어져 있어 기본 손동작 애니메이션이 이 모양을 만듦. 굽힘 각도는 유니티 사람 뼈의 손가락 범위를 끝까지 쓴 값(첫 마디 약 83도, 둘째·셋째 약 81도)"""
import numpy as np
import body
import rig
from geo import *

F4 = ('index', 'middle', 'ring', 'little'); FULL = (83, 81, 81); BACK = (-14, -6, -6)
SPREAD = dict(index=16, middle=5, ring=-6, little=-17)
FOLD, UP = 'fold', 'up'
HANDS = {'기본': {}, '주먹': dict(curl=F4, thumb=FOLD), '펴기': dict(open=F4, thumb=UP), '가리키기': dict(open=('index',), curl=('middle', 'ring', 'little'), thumb=FOLD, flat=1), '브이': dict(open=('index', 'middle'), curl=('ring', 'little'), thumb=FOLD),
         '락앤롤': dict(open=('index', 'little'), curl=('middle', 'ring'), thumb=FOLD, flat=1), '손가락 총': dict(open=('index',), curl=('middle', 'ring', 'little'), thumb=UP, flat=1), '엄지 척': dict(curl=F4, thumb=UP)}
IDS = {'주먹': 'fist', '펴기': 'open', '가리키기': 'point', '브이': 'victory', '락앤롤': 'rock', '손가락 총': 'gun', '엄지 척': 'thumb'}


def hand(kind, sides=(('.L', 1), ('.R', -1)), k=1.0):
    """{뼈: 3x3 회전(부모 기준, 월드 축)}"""
    h = HANDS[kind]; w, T, f, n, z = body.hand_frame(); R = {}
    for t, s in sides:
        m = np.array([s, 1, 1.0]); f_, n_, z_ = f * m, n * m, z * m; bend = np.cross(f_, -n_)            # 손바닥 쪽으로 굽는 축
        for nm in F4:
            on = nm in h.get('curl', ()); op = nm in h.get('open', ())
            for i in range(3): R[f'{nm}{i + 1}{t}'] = rig.rot(bend, (FULL[i] if on else BACK[i] if op else 0) * k)
            if op and not h.get('flat'): R[f'{nm}1{t}'] = R[f'{nm}1{t}'] @ rig.rot(np.cross(f_, z_), SPREAD[nm] * k)
        d = unit(f_ + z_ * .6); inn = lambda a, b: rig.rot(np.cross(d, -z_), a * k) @ rig.rot(np.cross(d, -n_), b * k)      # 엄지: 검지 쪽에서 새끼 쪽으로 접기, 손바닥 쪽으로 숙이기
        for i, (a, b) in enumerate({FOLD: ((18, 24), (26, 12), (34, 0)), UP: ((-14, -12), (-8, 0), (-8, 0))}.get(h.get('thumb'), ((0, 0),) * 3)): R[f'thumb{i + 1}{t}'] = inn(a, b)
    return R


def page(K):
    """페이지에 넣을 표: {이름: [표시 이름, [[뼈 번호, 회전]]]}"""
    import motion
    return {IDS[k]: [k, [[K.id[b], np.round(motion.quat(r), 5).tolist()] for b, r in hand(k).items()]] for k in IDS}
