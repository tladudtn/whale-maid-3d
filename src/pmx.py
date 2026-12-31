"""MMD(PMX 2.0) 저장기: 표준 뼈 이름, 다리 IK, 비틀림 뼈, 표정, 물리(머리카락·치마·꼬리·허리 리본)"""
import functools
import io
import expr
import os
import pickle
import struct
import sys
import zipfile

import numpy as np
from PIL import Image

import body
import mats
import rig
from geo import *

HEIGHT = 20.0                                                # MMD 키 (정수리까지)
KM = HEIGHT / ((SOLE - HAIR_TOP) * rig.SXY)
DOWN = 40.0                                                  # 표준 A 자세: 팔이 수평에서 내려온 각도
F = np.array([1.0, 1.0, -1.0])                               # MMD 는 왼손 좌표계, 캐릭터가 -Z 를 봄


# ---------------------------------------------------------------- 뼈
FJ = {'thumb': '親指', 'index': '人指', 'middle': '中指', 'ring': '薬指', 'little': '小指'}
ZEN = '０１２３'


def bone_table(K, M):
    """[dict(name, en, src, parent, pos, tail, flags...)] 부모가 항상 앞"""
    at = lambda n, tail=False: (M[K.id[n]] @ np.append(rig.W3(K.bones[K.id[n]].tail) if tail else K.head[K.id[n]], 1))[:3] * F * KM
    B_ = []

    def add(name, en, parent, pos, tail=None, src=None, move=False, **k):
        B_.append(dict(name=name, en=en, parent=parent, pos=np.asarray(pos, float), tail=tail, src=src, move=move, **k))
    hip = at('hips'); wa = at('spine')
    add('全ての親', 'master', None, (0, 0, 0), tail='センター', move=True)
    add('センター', 'center', '全ての親', (0, hip[1] * .82, 0), tail=np.array([0, -hip[1] * .3, 0]), move=True)
    add('グルーブ', 'groove', 'センター', (0, hip[1] * .84, 0), tail=np.array([0, hip[1] * .06, 0]), move=True)
    add('上半身', 'upper body', 'グルーブ', wa, tail='上半身2', src='spine')
    add('上半身2', 'upper body2', '上半身', at('chest'), tail='首', src='chest')
    add('首', 'neck', '上半身2', at('neck'), tail='頭', src='neck')
    add('頭', 'head', '首', at('head'), tail=at('head', True) - at('head'), src='head')
    eye = at('eye.L')
    add('両目', 'eyes', '頭', (0, at('head', True)[1] + 1.2, eye[2]), tail=np.array([0, 0, -1.0]))
    for s, j, e in (('.L', '左', '_L'), ('.R', '右', '_R')):
        add(j + '目', 'eye' + e, '頭', at('eye' + s), tail=at('eye' + s, True) - at('eye' + s), src='eye' + s, give=('両目', .27))
    for s, j, e in (('.L', '左', '_L'), ('.R', '右', '_R')):
        add(j + '肩', 'shoulder' + e, '上半身2', at('shoulder' + s), tail=j + '腕', src='shoulder' + s)
        a, b, c = at('arm' + s), at('elbow' + s), at('hand' + s)
        add(j + '腕', 'arm' + e, j + '肩', a, tail=j + 'ひじ', src='arm' + s)
        add(j + '腕捩', 'arm twist' + e, j + '腕', a + (b - a) * .55, tail=None, axis=unit(b - a), twist=('arm' + s, 'elbow' + s))
        add(j + 'ひじ', 'elbow' + e, j + '腕捩', b, tail=j + '手首', src='elbow' + s)
        add(j + '手捩', 'wrist twist' + e, j + 'ひじ', b + (c - b) * .55, tail=None, axis=unit(c - b), twist=('elbow' + s, 'hand' + s))
        mid = at('middle1' + s)
        add(j + '手首', 'wrist' + e, j + '手捩', c, tail=mid - c, src='hand' + s)
        for f, jf in FJ.items():
            for i in (1, 2, 3):
                n = f'{j}{jf}{ZEN[i] if f != "thumb" else ZEN[i - 1]}'
                nx = f'{j}{jf}{ZEN[i + 1] if f != "thumb" else ZEN[i]}' if i < 3 else at(f'{f}3{s}', True) - at(f'{f}3{s}')
                pr = j + '手首' if i == 1 else f'{j}{jf}{ZEN[i - 1] if f != "thumb" else ZEN[i - 2]}'
                add(n, f'{f}{i}{e}', pr, at(f'{f}{i}{s}'), tail=nx, src=f'{f}{i}{s}')
    add('下半身', 'lower body', 'グルーブ', wa, tail=hip - wa, src='hips')
    for s, j, e in (('.L', '左', '_L'), ('.R', '右', '_R')):
        add(j + '足', 'leg' + e, '下半身', at('leg' + s), tail=j + 'ひざ', src='leg' + s)
        add(j + 'ひざ', 'knee' + e, j + '足', at('knee' + s), tail=j + '足首', src='knee' + s)
        add(j + '足首', 'ankle' + e, j + 'ひざ', at('foot' + s), tail=j + 'つま先', src='foot' + s)
        add(j + 'つま先', 'toe' + e, j + '足首', at('toe' + s), tail=at('toe' + s, True) - at('toe' + s), src='toe' + s)
    for s, j, e in (('.L', '左', '_L'), ('.R', '右', '_R')):
        add(j + '足ＩＫ', 'leg IK' + e, '全ての親', at('foot' + s), tail=np.array([0, 0, 1.3]), move=True, ik=(j + '足首', 40, 2.0, [(j + 'ひざ', True), (j + '足', False)]))
        add(j + 'つま先ＩＫ', 'toe IK' + e, j + '足ＩＫ', at('toe' + s), tail=np.array([0, -1.0, 0]), move=True, ik=(j + 'つま先', 3, 4.0, [(j + '足首', False)]))
    # ---- 흔들리는 뼈
    side = (('.L', '左', '_L'), ('.R', '右', '_R'))

    def chain(names, jn, en, parent):
        for i, n in enumerate(names):
            last = i == len(names) - 1
            add(jn(i), en(i), parent if i == 0 else jn(i - 1), at(n), tail=at(n, True) - at(n) if last else jn(i + 1), src=n, soft=True)
    # 머리카락 뿌리: 자리는 머리를 따라가되, 허리부터 고개까지의 회전은 60~70% 만 (회전 부여에 음수). 몸을 틀거나 고개를 기울여도 긴 머리 끝이 함께 휘둘리지 않음
    pr = '頭'
    for i, (n, k) in enumerate((('頭', -.4), ('首', -.4), ('上半身2', -.3), ('上半身', -.3))): q = '髪元' + ('' if i == 3 else str(i + 1)); add(q, f'hair base{i + 1}', pr, at('head'), tail=None, give=(n, k), hide=True); pr = q
    chain([f'hair0_{i + 1}' for i in range(5)], lambda i: f'後髪中{i + 1}', lambda i: f'hair back center{i + 1}', '髪元')
    for s, j, e in side:
        for k, nm in ((1, '後髪A'), (2, '後髪B'), (3, '後髪C')):
            chain([f'hair{k}_{i + 1}{s}' for i in range(5)], lambda i: f'{j}{nm}{i + 1}', lambda i: f'hair back{"ABC"[k - 1]}{i + 1}{e}', '髪元')
        chain([f'strand{i + 1}{s}' for i in range(4)], lambda i: f'{j}横髪{i + 1}', lambda i: f'side hair{i + 1}{e}', '髪元')
        chain([f'bang{i + 1}{s}' for i in range(2)], lambda i: f'{j}前髪{i + 1}', lambda i: f'bangs{i + 1}{e}', '頭')
        chain([f'sidelock{i + 1}{s}' for i in range(2)], lambda i: f'{j}もみあげ{i + 1}', lambda i: f'sidelock{i + 1}{e}', '頭')
        add(j + '耳', 'ear' + e, '頭', at('ear' + s), tail=at('ear' + s, True) - at('ear' + s), src='ear' + s, soft=True)
        for k in range(4):
            chain([f'skirt{k + 1}_{i + 1}{s}' for i in range(3)], lambda i: f'{j}スカート{k + 1}_{i + 1}', lambda i: f'skirt{k + 1}_{i + 1}{e}', '下半身')
    chain([f'bang{i + 1}' for i in range(2)], lambda i: f'前髪中{i + 1}', lambda i: f'bangs center{i + 1}', '頭')
    chain([f'ahoge{i + 1}' for i in range(3)], lambda i: f'アホ毛{i + 1}', lambda i: f'ahoge{i + 1}', '頭')
    chain([f'skirt5_{i + 1}' for i in range(3)], lambda i: f'後スカート{i + 1}', lambda i: f'skirt back{i + 1}', '下半身')
    # 꼬리의 뿌리. 보통은 하반신과 똑같이 움직이고, 함께 든 동작 파일만 열쇠를 넣어 뒤로 찬 다리를 옆으로 비킴 (motion.aside)
    add('尻尾元', 'tail base', '下半身', at('tail1'), tail='尻尾1')
    chain([f'tail{i + 1}' for i in range(6)], lambda i: f'尻尾{i + 1}', lambda i: f'tail{i + 1}', '尻尾元')
    # 허리 리본: 매듭은 벨트가 휘는 만큼만 가슴을 따라 돌고(회전 부여), 고리는 통째로, 늘어진 꼬리는 세 마디로 움직임
    add('腰リボン', 'waist ribbon', '上半身', at('bow0'), tail=at('bow0', True) - at('bow0'), src='bow0', soft=True, give=('上半身2', round(rig.BOW_TIE, 4)))
    for s, j, e in side:
        chain([f'bow{i + 1}{s}' for i in range(3)], lambda i: f'{j}腰リボン{i + 1}', lambda i: f'waist ribbon{i + 1}{e}', '腰リボン')
        add(j + '腰リボン輪', 'waist ribbon loop' + e, '腰リボン', at('bowl' + s), tail=at('bowl' + s, True) - at('bowl' + s), src='bowl' + s, soft=True)
    for i, u in ((1, '左'), (2, '右')):
        add(u + '尾びれ', 'fluke' + 'LR'[i - 1], '尻尾6', at(f'fluke{i}'), tail=at(f'fluke{i}', True) - at(f'fluke{i}'), src=f'fluke{i}', soft=True)
    return B_


# ---------------------------------------------------------------- 표정
def morph_table():
    """[(이름, 영어, 칸, {모델의 변형: 세기})]  칸: 1 눈썹 2 눈 3 입 4 기타. L/R 은 화면 기준이라 캐릭터 왼쪽 = _R.
    이름은 다른 사람이 만든 VMD 에서도 통하는 관례를 따름. 마지막 묶음은 표정 한 벌(expr.py)을 슬라이더 하나로"""
    b = lambda a, k=1: {a + '_L': k, a + '_R': k}
    T = [('まばたき', 'blink', 2, b('blink')), ('笑い', 'smile', 2, b('happy')),
         ('ウィンク', 'wink', 2, {'happy_R': 1}), ('ウィンク右', 'wink right', 2, {'happy_L': 1}), ('ウィンク２', 'wink2', 2, {'blink_R': 1}), ('ｳｨﾝｸ２右', 'wink2 right', 2, {'blink_L': 1}),
         ('びっくり', 'surprise', 2, {'surprise': 1}), ('じと目', 'half eyes', 2, {'half': 1}), ('キリッ', 'sharp eyes', 2, {'eye_angry': 1}), ('たれ目', 'droopy eyes', 2, {'eye_sad': 1}), ('微笑み', 'soft eyes', 2, {'eye_fun': 1}), ('うるうる', 'watery eyes', 2, {'eye_wet': 1}),
         ('あ', 'a', 3, {'mouth_open': 1}), ('い', 'i', 3, {'mouth_i': 1}), ('う', 'u', 3, {'mouth_u': 1}), ('え', 'e', 3, {'mouth_e': 1}), ('お', 'o', 3, {'mouth_o': 1}),
         ('ワ', 'laugh', 3, {'mouth_laugh': 1}), ('あ２', 'gasp', 3, {'mouth_gasp': 1}), ('▲', 'sorrow', 3, {'mouth_sorrow': 1}),
         ('にっこり', 'smile mouth', 3, {'smile_wide': 1}), ('にやり', 'grin', 3, {'smile_wide': 1.25}), ('∧', 'mouth down', 3, {'mouth_sad': 1}), ('むっ', 'cross mouth', 3, {'mouth_angry': 1}), ('ω', 'cat mouth', 3, {'mouth_cat': 1}),
         ('真面目', 'serious', 1, {'brow_angry': .45, 'brow_down': .35}), ('困る', 'sadness', 1, {'brow_sad': 1}), ('にこり', 'cheerful', 1, {'brow_up': .45}), ('怒り', 'anger', 1, {'brow_angry': 1}), ('上', 'brow up', 1, {'brow_up': 1}), ('下', 'brow down', 1, {'brow_down': 1})]
    F_ = {'smile': '微笑み顔', 'happy': '笑顔', 'wink': 'ウィンク顔', 'surprise': '驚き顔', 'angry': '怒り顔', 'sad': '悲しみ顔', 'cry': '泣きそう顔', 'sleepy': '眠い顔', 'cat': '猫顔'}
    T += [(jp, 'face ' + k, 4, expr.EXPRESS[k][1]) for k, jp in F_.items()]
    assert len({t[0] for t in T}) == len(T) and all(len(t[0].encode('cp932')) <= 15 for t in T)      # VMD 는 이름을 15바이트까지만 적음
    return T


BROWS = {'brow_angry', 'brow_sad', 'brow_up', 'brow_down'}

# ---------------------------------------------------------------- 재질
JP = {'base': ('体', 'body'), 'tail': ('尻尾', 'tail'), 'ears': ('耳', 'fin ears'), 'face': ('顔', 'face'), 'eyeWhite': ('白目', 'eye white'), 'iris': ('瞳', 'iris'), 'lashes': ('まつげ', 'eyelash'),
      'brows': ('眉', 'eyebrow'), 'mouth': ('口', 'mouth'), 'bangC': ('前髪中', 'bangs center'), 'bangL': ('前髪左', 'bangs left'), 'bangR': ('前髪右', 'bangs right'), 'sideL': ('もみあげ左', 'sidelock left'), 'sideR': ('もみあげ右', 'sidelock right'), 'ahoge': ('アホ毛', 'ahoge'), 'hairBack': ('後髪', 'back hair'), 'dress': ('ワンピース', 'dress'), 'apron': ('エプロン', 'apron'),
      'socks': ('靴下', 'socks'), 'shoes': ('靴', 'shoes'), 'headdress': ('カチューシャ', 'headband'), 'chest': ('胸リボン', 'chest ribbon'), 'skirtRibbons': ('スカートリボン', 'skirt ribbons')}
OFF = [('ワンピース消す', 'hide dress', ['dress', 'skirtRibbons', 'chest']), ('エプロン消す', 'hide apron', ['apron']), ('靴・靴下消す', 'hide shoes socks', ['shoes', 'socks']),
       ('頭飾り消す', 'hide headband', ['headdress']), ('耳消す', 'hide ears', ['ears']), ('尻尾消す', 'hide tail', ['tail']),
       ('前髪中消す', 'hide bangs center', ['bangC']), ('前髪左消す', 'hide bangs left', ['bangL']), ('前髪右消す', 'hide bangs right', ['bangR']), ('もみあげ消す', 'hide sidelocks', ['sideL', 'sideR']), ('アホ毛消す', 'hide ahoge', ['ahoge'])]
TOON = {'skin_face': 'face', 'skin': 'skin', 'palm': 'skin', 'neck': 'skin', 'hair_front': 'hair', 'hair_dome': 'hair', 'hair_lock': 'hair', 'tail': 'tail', 'dress': 'navy', 'sleeve': 'navy', 'corset': 'navy', 'shoe': 'navy', 'fin': 'navy', 'lining': 'navy',
        'gem': 'navy', 'gold': 'gold', 'ribbon': 'white', 'frill': 'white', 'plain': 'white', 'drawers': 'white', 'apron': 'white', 'bib': 'white'}
ORDER = list(JP)


def toon_png(e):
    """세로 띠: 위 = 빛, 아래 = 그늘"""
    d = 1 - (np.arange(256) + .5) / 256
    k = smooth(e['edge'] - e['soft'], e['edge'] + e['soft'], d)[:, None]
    c = rgb(e['shade']) * (1 - k) + k
    b = io.BytesIO(); Image.fromarray(np.repeat(np.round(c * 255).astype(np.uint8)[:, None], 32, 1)).save(b, 'PNG')
    return b.getvalue()


# ---------------------------------------------------------------- 물리
def euler(u, yaw=None):
    """로컬 Y 축을 u 로 보내는 회전 (Y-X-Z 순). yaw: 먼저 정해 둔 좌우 각도"""
    u = unit(np.asarray(u, float))
    if yaw is None:
        return np.array([np.arctan2(u[2], u[1]), 0.0, -np.arcsin(np.clip(u[0], -1, 1))])
    c, s = np.cos(yaw), np.sin(yaw)
    q = np.array([c * u[0] - s * u[2], u[1], s * u[0] + c * u[2]])
    return np.array([np.arctan2(q[2], q[1]), yaw, -np.arcsin(np.clip(q[0], -1, 1))])


def frame3(y, z):
    """로컬 Y = y, 로컬 Z 는 z 에 가장 가까운 쪽인 자리의 각도 (Y-X-Z 순)"""
    y = unit(np.asarray(y, float)); z = unit(z - (z @ y) * y); x = np.cross(y, z)
    return np.array([-np.arcsin(np.clip(z[1], -1, 1)), np.arctan2(z[0], z[2]), np.arctan2(x[1], y[1])])


def upright(u):
    """로컬 Y = u, 로컬 X = 수평. -> (회전, X 축 + 회전이 아래로 처지는 쪽이면 +1)"""
    u = unit(np.asarray(u, float))
    r = euler(u, np.arctan2(u[0], u[2]))
    d = (mat(r) @ rotx(1e-3) @ [0, 1, 0] - mat(r) @ [0, 1, 0])[1]
    return r, 1.0 if d < 0 else -1.0


import json as _json, os as _os
_SAG = 'data/sag.json'
SAG = _json.load(open(_SAG)) if _os.path.exists(_SAG) else {}      # 관절마다 물리 엔진이 한계를 넘겨 처지는 각도 (sagfit.py 로 잰 값)


def lift(name, lo, hi, down):
    """처지는 쪽 한계를 그만큼 위로 옮겨, 쉬는 자세가 그림과 같아지게"""
    a = SAG.get(name[1:] if name[0] in '左右' else name, 0.0)
    if a <= 0:
        return lo, hi
    lo, hi = list(lo), list(hi)
    if down < 0:
        lo[0] = min(a, hi[0] - 1.5)
    else:
        hi[0] = max(-a, lo[0] + 1.5)
    return lo, hi


FLIP = -1.0                                                  # Bullet 6 자유도 조인트는 각도 부호가 반대로 셈됨 (실험으로 확인)


def lims(sg, down, up, twist, side):
    """처지는 쪽 down, 반대쪽 up, 비틀림, 옆 (도) -> (하한, 상한)"""
    return ((-up, -twist, -side), (down, twist, side)) if sg * FLIP > 0 else ((-down, -twist, -side), (up, twist, side))


def physics(B_, K):
    """-> (강체들, 조인트들)"""
    idx = {b['name']: i for i, b in enumerate(B_)}
    px_ = rig.SXY * KM                                       # 원본 1px 의 MMD 길이
    pos = lambda n: B_[idx[n]]['pos']

    def tail(n):
        t = B_[idx[n]]['tail']
        return pos(t) if isinstance(t, str) else pos(n) + t
    R, J, ri = [], [], {}
    BODY, HAIR, SKIRT, SOFT, LEG, ARM, TAIL, LOCK, CHEST = range(9)      # LOCK 옆머리, CHEST 가슴 앞 옷
    ALL = lambda *g: sum(1 << i for i in g)
    HIT = {BODY: ALL(HAIR, LOCK), HAIR: ALL(BODY), LOCK: ALL(BODY, CHEST, ARM), CHEST: ALL(LOCK), SKIRT: ALL(LEG, TAIL), SOFT: 0, LEG: ALL(SKIRT), ARM: ALL(LOCK), TAIL: ALL(SKIRT)}

    def rigid(name, bone, shape, size, p, rot, group, mass=0.0, damp=(.5, .5), kind=0, friction=.5):
        ri[name] = len(R)
        R.append(dict(name=name, bone=idx[bone], shape=shape, size=np.asarray(size, float), pos=np.asarray(p, float), rot=np.asarray(rot, float), group=group, mask=HIT[group], mass=mass, damp=damp, kind=kind, friction=friction))

    def capsule(name, bone, a, b, r, **k):
        ln = np.linalg.norm(b - a)
        r = min(r, ln * .49) if k.get('fit') else r
        k.pop('fit', None)
        rigid(name, bone, 2, (r, max(ln - 2 * r * k.pop('short', 1.0), .02), 0), (a + b) / 2, euler(b - a), **k)

    def joint(name, a, b, p, rot, lo, hi, spring, mlo=(0, 0, 0), mhi=(0, 0, 0), mspring=(0, 0, 0)):
        J.append(dict(name=name, a=ri[a], b=ri[b], pos=np.asarray(p, float), rot=np.asarray(rot, float), mlo=mlo, mhi=mhi, lo=np.radians(lo), hi=np.radians(hi), mspring=mspring, spring=spring))
    P = lambda x, y, d: rig.W3(np.array([x, y, d], float)) * F * KM
    # 고정 강체 (뼈를 따라감)
    rigid('頭', '頭', 0, (86 * px_, 0, 0), P(0, 226, 862), (0, 0, 0), BODY)
    rigid('髪元', '髪元', 0, (4 * px_, 0, 0), pos('頭'), (0, 0, 0), SOFT)      # 머리카락 사슬을 매다는 자리 (아무것과도 부딪히지 않음)
    capsule('首', '首', pos('首'), pos('頭'), 17 * px_, group=BODY)
    rigid('上半身2', '上半身2', 1, (52 * px_, 40 * px_, 42 * px_), P(0, 424, 848), (0, 0, 0), BODY)
    rigid('上半身', '上半身', 1, (50 * px_, 30 * px_, 44 * px_), P(0, 505, 848), (0, 0, 0), BODY)
    # 가슴 앞 옷과 앞치마 프릴, 가슴 리본: 옆머리가 옷 속으로 들어가지 않게 (옆머리하고만 부딪힘). 팔을 들면 소매도 옆머리를 밀어냄
    rigid('胸', '上半身2', 0, (80 * px_, 0, 0), P(0, 405, 862), (0, 0, 0), CHEST)
    for j, s in (('左', 1), ('右', -1)):
        rigid(j + '胸', '上半身2', 0, (95 * px_, 0, 0), P(72 * s, 405, 912), (0, 0, 0), CHEST)
        rigid(j + '胸リボン', '上半身2', 0, (24 * px_, 0, 0), P(22 * s, 381, 802), (0, 0, 0), CHEST)      # 가슴 리본의 두 날개
    rigid('下半身', '下半身', 0, (54 * px_, 0, 0), P(0, 610, 852), (0, 0, 0), LEG)
    rigid('尻尾元', '尻尾元', 0, (4 * px_, 0, 0), pos('尻尾1'), (0, 0, 0), SOFT)      # 꼬리 첫 마디를 매다는 자리

    for j in '左右':
        rigid(j + '肩', j + '肩', 0, (24 * px_, 0, 0), pos(j + '腕'), (0, 0, 0), BODY)
        capsule(j + '腕', j + '腕', pos(j + '腕'), pos(j + 'ひじ'), 24 * px_, group=ARM)
        capsule(j + 'ひじ', j + 'ひじ', pos(j + 'ひじ'), pos(j + '手首'), 22 * px_, group=ARM)
        rigid(j + '手首', j + '手首', 0, (17 * px_, 0, 0), pos(j + '手首') + B_[idx[j + '手首']]['tail'] * .8, (0, 0, 0), ARM)
        capsule(j + '足', j + '足', pos(j + '足'), pos(j + 'ひざ'), 36 * px_, group=LEG, short=.4)
        capsule(j + 'ひざ', j + 'ひざ', pos(j + 'ひざ'), pos(j + '足首'), 28 * px_, group=LEG, short=.6)

    def soft(names, root, r, group, mass, damp, lim, spring, first=None, grow=1.0, fade=.8, ball=None, plate=None):
        """매달린 사슬. lim: 마디마다 (처짐, 들림, 비틀림, 옆) 허용 각도 (목록이면 마디마다 따로). 쉬는 자세가 곧 거의 가장 처진 자세
        plate: 납작한 가닥이면 마디마다 (반폭 px, 폭 쪽으로 옮길 px, 겉이 보는 방향). 캡슐 대신 상자로 지어 가닥의 두 가장자리도 옷에 부딪힘"""
        prev = root
        for i, n in enumerate(names):
            a, b = pos(n), tail(n)
            if ball and i < len(ball):                       # 굵은 마디는 공 모양 (마디보다 굵어 캡슐이 안 됨)
                rigid(n, n, 0, (ball[i] * px_, 0, 0), (a + b) / 2, euler(b - a), group, mass=mass * fade ** i, damp=damp, kind=1)
            elif plate:
                w, off, o = plate[i]; rt = frame3(b - a, o); rigid(n, n, 1, (w * px_, np.linalg.norm(b - a) * .46, 3.5 * px_), (a + b) / 2 + mat(rt)[:, 0] * off * px_, rt, group, mass=mass * fade ** i, damp=damp, kind=1)
            else:
                capsule(n, n, a, b, r * px_, group=group, mass=mass * fade ** i, damp=damp, kind=1, fit=True)
            q = np.array(lim[i] if isinstance(lim, list) else first if (i == 0 and first is not None) else lim, float) * grow ** i
            rest = [(pos(x) + tail(x)) / 2 for x in names[i:]]
            rt, sg = upright(np.average(rest, 0, fade ** np.arange(len(rest))) - a if i + 1 < len(names) else b - a)      # 남은 마디들의 무게중심 쪽 (무게를 넣어 셈: 옆으로 쏠리지 않게)
            lo, hi = lift(n, *lims(sg, *q), 1 if sg * FLIP > 0 else -1)
            joint(n, prev, n, a, rt, lo, hi, (spring,) * 3)
            prev = n
    # 끝으로 갈수록 덜 벌어지고(grow < 1) 빨리 잦아들어, 끝이 채찍처럼 튀지 않음
    soft([f'後髪中{i}' for i in range(1, 6)], '髪元', 14, HAIR, .8, (.86, .985), (1.2, 8.0, .6, 1.4), 45, first=(.8, 5.5, .5, 1.0), grow=.96)      # 가운데: 허리 리본 바깥으로 내려옴
    for j, sg in (('左', 1), ('右', -1)):                     # 머리카락이 허리 리본 속으로 들어가지 않게 (매듭과 같이 움직임)
        rigid(j + '腰リボン', '腰リボン', 0, (49 * px_, 0, 0), P(45 * sg, 502, 923), (0, 0, 0), BODY)
    rigid('腰リボン', '腰リボン', 0, (51 * px_, 0, 0), P(0, 536, 936), (0, 0, 0), BODY)
    for j in '左右':
        for nm, r, q in (('後髪A', 14, .5), ('後髪B', 13, .85), ('後髪C', 11, 1)):
            soft([f'{j}{nm}{i}' for i in range(1, 6)], '髪元', r, HAIR, .8, (.86, .985), (1.2, 9.5 * q, 1.5 * q, 3.0 * q), 45, first=(.8, 6 * q, 1.2 * q, 2.4 * q), grow=.92)
        s = 1 if j == '左' else -1; look = lambda t: np.array([np.sin(np.radians(t)) * s, .05, np.cos(np.radians(t))]) * F      # 가닥의 겉이 보는 쪽 (hair.side_strands 의 turn)
        side = lambda k: 1.0 if (mat(frame3(tail(f'{j}横髪{k}') - pos(f'{j}横髪{k}'), look(45)))[:, 0] * [s, 0, 0]).sum() > 0 else -1.0      # 상자의 폭 방향이 바깥(귀 쪽)이면 +1
        soft([f'{j}横髪{i}' for i in range(1, 5)], '髪元', 8, LOCK, .4, (.90, .988), (.4, 8, 1.6, 2.7), 70, first=(.3, 7, 1.2, 2.2), plate=[(w, o * side(k + 1), look(t)) for k, (w, o, t) in enumerate(((18, 4, 50), (20, 4, 46), (16, -2, 33), (12, 0, 34)))])
        soft([j + '耳'], '頭', 8, SOFT, .25, (.6, .95), (1.5, 11, 3, 6), 90)
    # 앞머리와 구레나룻 위쪽: 이마와 뺨 쪽(안)으로는 1도쯤만, 바깥으로는 조금 넉넉히. 처지는 쪽이 안인지 바깥인지는 마디가 기운 쪽에 달림
    for nm in ('前髪中', '左前髪', '右前髪', '左もみあげ', '右もみあげ'):
        ns = [f'{nm}{i}' for i in (1, 2)]; c = P(0, 226, 862); lim = []
        for i, n in enumerate(ns):
            u = unit(tail(ns[-1]) - pos(n)); o = tail(ns[-1]) - c; o[1] = 0; inn, out = (1.0, 4.0) if i == 0 else (1.2, 6.0); lim.append(((inn, out) if u @ unit(o) > 0 else (out, inn)) + ((1.0, 2.5) if i == 0 else (1.5, 4.0)))
        soft(ns, '頭', 9, SOFT, .12, (.88, .985), lim, 60, fade=.7)
    soft([f'アホ毛{i}' for i in (1, 2, 3)], '頭', 4, SOFT, .1, (.82, .98), (.5, 3.0, .9, 1.7), 60, fade=.5)
    soft([f'尻尾{i}' for i in range(1, 7)], '尻尾元', 26, TAIL, 1.5, (.97, .98), [(.3, 3, 1.6, 4)] + [(.4, u, 4, w) for u, w in ((5, 10), (3, 9), (2, 9), (2, 9), (2, 9))], 100, fade=.45, ball=[1.265 * float(body.TAIL_R((x + y) / 2)) for x, y in zip(rig.TAIL_F[:4], rig.TAIL_F[1:5])])     # 끝으로 갈수록 가볍게 (무거우면 처짐). 위로는 끝으로 갈수록 덜 말림 (지느러미가 치마 밑단에 닿지 않게). 공은 살보다 굵게: 치마의 프릴이 살에 닿기 전에 밀려남
    for u in '左右':
        soft([u + '尾びれ'], '尻尾6', 7, SOFT, .015, (.6, .95), (1.5, 9, 4, 8), 60)
    # 치마: 바깥으로는 크게, 안으로는 조금만 들어가는 판 + 옆 사슬끼리 한 바퀴 이어서 천처럼. 꼬리가 안에서 밀면 밀려남
    ring = [(f'左スカート{k}_', rig.SKIRT_A[k - 1]) for k in (4, 3, 2, 1)] + [(f'右スカート{k}_', -rig.SKIRT_A[k - 1]) for k in (1, 2, 3, 4)] + [('後スカート', 180)]
    for nm, a in ring:
        f = np.radians(a); yaw_m = np.pi - np.arctan2(np.sin(f), np.cos(f))      # 로컬 +Z 가 바깥을 보게 (왼손 좌표계)
        rear = abs(a) > 140; prev = '下半身'
        for i in range(1, 4):
            n = f'{nm}{i}'
            p, q = pos(n), tail(n)
            w = [30, 38, 46][i - 1] * px_ * (.72 if rear else 1)      # 뒤쪽 세 사슬은 간격이 좁음
            ln = np.linalg.norm(q - p)
            rigid(n, n, 1, (w, ln * .46, 1.6 * px_), (p + q) / 2, euler(q - p, yaw_m), SKIRT, mass=[1.0, .8, .6][i - 1] * (.8 if rear else 1), damp=(.86, .96), kind=1)
            out, ins = ((36, 22, 20) if abs(a) < 90 else (24, 14, 10) if abs(a) < 140 else (20, 12, 10))[i - 1], (.8, 1.0, 1.2)[i - 1]      # 앞은 앉거나 다리를 들 때 크게 들려야 함. 옆과 뒤를 앞만큼 풀어 두면 공중제비에서 우산처럼 뒤집힘
            ins *= .4 if rear else 1
            r0 = euler(q - p, yaw_m)                         # 로컬 X = 치마 둘레 방향
            outward = np.array([np.sin(f), 0, -np.cos(f)])
            sg = np.sign((mat(r0) @ rotx(1e-3) @ [0, 1, 0] - mat(r0) @ [0, 1, 0]) @ outward)
            lo, hi = lift(n, *lims(-sg, ins, out, 1.5, 1.2), 1 if -sg * FLIP > 0 else -1)           # 처지는 쪽 = 안쪽
            joint(n, prev, n, p, r0, lo, hi, (55, 20, 30))
            prev = n
    for (na, _), (nb, _) in zip(ring, ring[1:] + ring[:1]):
        for i in (2, 3):
            a, b = f'{na}{i}', f'{nb}{i}'
            g = .9 if i == 2 else 1.5
            joint(f'{a}-{b}', a, b, (tail(a) + tail(b)) / 2, (0, 0, 0), (-28, -28, -28), (28, 28, 28), (0, 0, 0), (-g,) * 3, (g,) * 3, (30, 30, 30))
    bow(K, idx, pos, tail, P, px_, rigid, joint, SOFT)
    return R, J


def bow(K, idx, pos, tail, P, px_, rigid, joint, group):
    """허리 리본. 고리와 꼬리 마디는 저마다 단단한 판. 부딪힘 대신, 판의 좌우 가장자리마다 바로 밑의 치마 강체와 '바깥으로만 떨어질 수 있는' 조인트로 이어 치마에 얹음:
    치마가 올라오면 밀려 올라가고, 치마가 물러나면 제 무게로 얹힘. 치마보다 훨씬 가벼워 치마의 움직임은 바꾸지 않음"""
    import outfit
    on = rig.ribbon_lay(K)['on']

    def rest(x, y):                                          # 치마 겉면의 (자리 px, 바깥 방향, 각도)
        z = 1.0; a = np.pi
        for _ in range(8): t = (y - outfit.WAIST) / (outfit.hem_y(a) - outfit.WAIST); a = np.pi - np.arcsin(np.clip(x / outfit.hw_(np.clip(t, 0, 1)), -.95, .95))
        n = outfit.finite_n(lambda q, r: outfit.skirt_pos(q, r, 0., 0.), np.array([a]), np.array([t]))[0]; q = np.concatenate([np.ravel(v) for v in rig.px(outfit.skirt_pos(np.array([a]), np.array([t])))]); return q, unit(n * np.sign(n @ [0, .5, -1.0])) * F, np.degrees(a)

    def tie(n, q, keep):                                     # 판 n 의 자리 q(px) 를 밑의 치마 강체에 얹음. keep: 쉬는 자리보다 치마 쪽으로 더 다가갈 수 있는 거리 (px)
        _, o, a = rest(q[0], q[1]); k = 1 if q[1] < 560 else 2; side = min([(abs(a - b), f'左スカート{i + 1}_') for i, b in enumerate(rig.SKIRT_A)] + [(abs(a - 360 + b), f'右スカート{i + 1}_') for i, b in enumerate(rig.SKIRT_A)] + [(abs(a - 180), '後スカート')])[1]
        m = 40 * px_; joint(f'{side}{k}-{n}', f'{side}{k}', n, P(*q), frame3(np.array([0, 1.0, 0]) - o * o[1], o), (-120, -80, -120), (120, 80, 120), (0, 0, 0), (-m, -m, -keep * px_), (m, m, 60 * px_))
    for s, j in (('.L', '左'), ('.R', '右')):
        g = 1 if s == '.L' else -1; prev = '腰リボン'
        for i in range(3):                                   # 늘어진 꼬리
            n = f'{j}腰リボン{i + 1}'; a, b = pos(n), tail(n); e = np.asarray(on[K.id[f'bow{i + 1}{s}']]['b']); c = np.ravel(rig.px(rig.W3(K.bones[K.id[f'bow{i + 1}{s}']].tail)[None])); _, o, _ = rest(c[0], c[1]); w = 15 + 29 * ((i + 1) / 3) ** .9      # w: 판의 반폭 (px)
            r = frame3(b - a, np.cross(b - a, e * F) * np.sign(np.cross(b - a, e * F) @ o)); rigid(n, n, 1, (w * .7 * px_, np.linalg.norm(b - a) * .46, 1.2 * px_), (a + b) / 2, r, group, mass=[.16, .12, .09][i], damp=(.90, .97), kind=1)
            sg = np.sign((mat(r) @ rotx(1e-3) @ [0, 1, 0] - mat(r) @ [0, 1, 0]) @ o); lo, hi = lims(-sg, *([(30, 55, 5, 6), (12, 40, 4, 1.2), (12, 40, 4, 1.2)][i])); joint(n, prev, n, a, r, lo, hi, (4, 6, 8)); prev = n
            for v in (-.8, .8): q = c + np.array([e[0], -e[1], -e[2]]) * v * w; tie(n, q, .4)
        n = j + '腰リボン輪'; a, b = pos(n), tail(n); o = np.array([0, .24, -1.0]) * F; r = frame3(b - a, o); rigid(n, n, 1, (16 * px_, np.linalg.norm(b - a) * .46, 8 * px_), (a + b) / 2, r, group, mass=.12, damp=(.92, .97), kind=1)      # 고리
        sg = np.sign((mat(r) @ rotx(1e-3) @ [0, 1, 0] - mat(r) @ [0, 1, 0]) @ o); lo, hi = lims(-sg, 1.5, 28, 3, 3); joint(n, '腰リボン', n, a, r, lo, hi, (30, 30, 30)); tie(n, np.array([50.0 * g, 541, 926]), 5)


def rotx(a):
    c, s = np.cos(a), np.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def roty(a):
    c, s = np.cos(a), np.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rotz(a):
    c, s = np.cos(a), np.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def mat(r):
    return roty(r[1]) @ rotx(r[0]) @ rotz(r[2])


# ---------------------------------------------------------------- 쓰기
class Out:
    def __init__(self):
        self.b = bytearray()

    def pack(self, f, *a):
        self.b += struct.pack('<' + f, *a)

    def text(self, s):
        e = s.encode('utf-16-le'); self.pack('i', len(e)); self.b += e

    def vec(self, v):
        self.pack(f'{len(v)}f', *[float(x) for x in v])


_table = functools.cache(mats.table)
_PNG = {}                                                    # 처짐을 맞추느라(sagfit) 여러 번 저장할 때 큰 그림을 다시 압축하지 않음. {묶음: (그림, PNG)}


def write(C, img, credit, comment):
    """C, img: atlas.build 결과 -> (pmx bytes, {경로: 파일})"""
    K = rig.Skin(); M = rig.pose(K, rig.arm_pose(K, DOWN))
    B_ = bone_table(K, M)
    idx = {b['name']: i for i, b in enumerate(B_)}
    src = {b['src']: i for i, b in enumerate(B_) if b['src']}
    src['root'] = idx['全ての親']
    tw = {b['twist'][0]: (i, b['twist']) for i, b in enumerate(B_) if b.get('twist')}
    MT = _table()
    # 재질별로 모음
    slots = {}
    for c in C:
        kind = 'eyes' if c.group == 'eyes' else TOON[c.mat]
        key = (ORDER.index(c.pid), kind, c.mat == 'lining')
        slots.setdefault(key, []).append(c)
    keys = sorted(slots, key=lambda k: (k[0], k[2], k[1] != 'navy', k[1]))
    V, N, U, BI, BW, L, T, mat_n, morph = [], [], [], [], [], [], [], [], {}
    n = 0
    MO = morph_table()
    names = [b.name for b in K.bones]
    for key in keys:
        cnt = 0
        for c in slots[key]:
            v, nn = rig.rebase(c.v, c.n, c.bi, c.bw, M)
            # 비틀림 뼈로 나눔
            w = np.zeros((len(v), len(B_)))
            for k in range(4):
                for bi in np.unique(c.bi[:, k]):
                    r = (c.bi[:, k] == bi) & (c.bw[:, k] > 0)
                    if not r.any():
                        continue
                    nm = names[bi]
                    if nm in tw:
                        ti, (a, b) = tw[nm]
                        A, E = K.head[K.id[a]], K.head[K.id[b]]
                        q = np.clip(((c.v[r] - A) @ (E - A)) / ((E - A) @ (E - A)), 0, 1)
                        q = smooth(.15, .95, q)
                        w[r, ti] += c.bw[r, k] * q; w[r, src[nm]] += c.bw[r, k] * (1 - q)
                    else:
                        w[r, src[nm]] += c.bw[r, k]
            i4, w4 = rig.top4(w)
            V.append(v * F * KM); N.append(unit(nn) * F); U.append(np.clip(c.uv, 0, 1)); BI.append(i4); BW.append(w4); L.append(np.clip(c.line, 0, 1))
            T.append(c.tri[:, ::-1] + n)
            for nm, _, _, mix in MO:
                d = sum((c.morph[a] * k for a, k in mix.items() if a in c.morph), np.zeros((len(v), 3)))
                i = np.where(np.abs(d).max(1) > 1e-6)[0]
                if len(i):
                    morph.setdefault(nm, []).append((i + n, d[i] * F * KM))
            cnt += c.tri.size; n += len(v)
        mat_n.append(cnt)
    V, N, U, BI, BW, L, T = (np.concatenate(x) for x in (V, N, U, BI, BW, L, T))
    files, tex = {}, []

    def texture(path, data):
        if path not in tex:
            tex.append(path); files[path.replace('\\', '/')] = data() if callable(data) else data      # 큰 그림은 처음 한 번만 PNG 로 (재질 34개가 다섯 장을 나눠 씀)
        return tex.index(path)

    def sheet_png(g):
        if g not in _PNG or _PNG[g][0] is not img[g][0]: _PNG[g] = img[g][0], png(img[g][0])
        return _PNG[g][1]

    def png(a):
        b = io.BytesIO(); Image.fromarray(a).save(b, 'PNG'); return b.getvalue()
    toon_of = {v: k for k, v in reversed(list(TOON.items()))}
    toon_of.update(white='plain', navy='dress', hair='hair_lock')
    slot = []
    for key, cnt in zip(keys, mat_n):
        pid, kind, lining = ORDER[key[0]], key[1], key[2]
        c = slots[key][0]
        ti = texture(f'tex\\{c.group}.png', lambda: sheet_png(c.group))
        jp, en = JP[pid]
        many = len({k[1] for k in keys if k[0] == key[0] and not k[2]}) > 1
        if lining:
            jp, en = jp + '_裏地', en + ' lining'
        elif many:
            q = {'navy': ('_紺', ' navy'), 'white': ('_白', ' white'), 'gold': ('_金具', ' metal'), 'eyes': ('_口内', ' mouth inside'), **({'skin': ('_首', ' neck')} if pid == 'face' else {})}.get(kind, ('', ''))
            jp, en = jp + q[0], en + q[1]
        e = MT[c.mat]['extras'] if kind == 'eyes' else MT[toon_of[kind]]['extras']
        edge = 'line' in e and not lining and kind != 'eyes'
        fl = 0x02 | 0x04 | (0x08 if kind not in ('eyes', 'face') else 0) | (0x10 if edge else 0)
        if kind == 'eyes':
            fl = 0
        if kind == 'hair':
            fl |= 0x01                                       # 양면
        if kind == 'hair':
            e = dict(e, edge=.15, soft=.05)                  # MMD 기본 조명에서 뒤통수에 얼룩 같은 그늘이 지지 않게
        to = texture(f'toon\\toon_{kind}.png', toon_png(e)) if kind != 'eyes' else texture('toon\\toon_flat.png', toon_png(dict(edge=.3, soft=.05, shade='#ffffff')))
        sp = ((.22, .22, .26), 40.0) if pid == 'shoes' and kind == 'navy' else ((.35, .30, .22), 30.0) if kind == 'gold' else ((0, 0, 0), 5.0)
        slot.append(dict(jp=jp, en=en, flags=fl, edge=rgb(e['line']) if edge else (0, 0, 0), size=.62 * e.get('lineW', 1.0) if edge else 0, tex=ti, toon=to, spec=sp, n=cnt, pid=pid))
    R, J = physics(B_, K)
    # ---- 쓰기
    o = Out()
    o.b += b'PMX '; o.pack('f', 2.0)
    vs = 2 if len(V) <= 65535 else 4
    bs = 1 if len(B_) <= 127 else 2
    rs = 1 if len(R) <= 127 else 2
    o.pack('B8B', 8, 0, 0, vs, 1, 1, bs, 1, rs)
    vi = {2: 'H', 4: 'i'}[vs]; bi_ = {1: 'b', 2: 'h'}[bs]; ri_ = {1: 'b', 2: 'h'}[rs]
    for s in ('クジラメイド', 'Whale Maid', comment[0], comment[1]):
        o.text(s)
    # 점
    o.pack('i', len(V))
    for i in range(len(V)):
        o.pack('8f', *V[i], *N[i], *U[i])
        w = BW[i]; k = int((w > 0).sum())
        if k == 1:
            o.pack('B' + bi_, 0, BI[i, 0])
        elif k == 2:
            o.pack('B2' + bi_ + 'f', 1, *BI[i, :2], w[0])
        else:
            o.pack('B4' + bi_ + '4f', 2, *BI[i], *w)
        o.pack('f', L[i])
    # 면
    o.pack('i', T.size); o.b += T.reshape(-1).astype({2: '<u2', 4: '<i4'}[vs]).tobytes()
    o.pack('i', len(tex))
    for t in tex:
        o.text(t)
    o.pack('i', len(slot))
    for m in slot:
        o.text(m['jp']); o.text(m['en'])
        o.pack('4f', 1, 1, 1, 1); o.vec(m['spec'][0]); o.pack('f', m['spec'][1]); o.pack('3f', .5, .5, .5)
        o.pack('B', m['flags']); o.vec([*m['edge'], 1.0]); o.pack('f', m['size'])
        o.pack('bbB', m['tex'], -1, 0)
        o.pack('Bb', 0, m['toon'])
        o.text(''); o.pack('i', m['n'])
    # 뼈
    soft = {b['name'] for b in B_ if b.get('soft')}
    o.pack('i', len(B_))
    for b in B_:
        o.text(b['name']); o.text(b['en']); o.vec(b['pos'])
        o.pack(bi_, -1 if b['parent'] is None else idx[b['parent']]); o.pack('i', 0)
        t = b['tail']
        fl = 0x0002 | (0 if b.get('hide') else 0x0008 | 0x0010) | (0x0004 if b['move'] else 0) | (0x0001 if isinstance(t, str) else 0) | (0x0020 if b.get('ik') else 0) | (0x0100 if b.get('give') else 0) | (0x0400 if b.get('axis') is not None else 0)
        o.pack('H', fl)
        if isinstance(t, str):
            o.pack(bi_, idx[t])
        else:
            o.vec(np.zeros(3) if t is None else t)
        if b.get('give'):
            o.pack(bi_ + 'f', idx[b['give'][0]], b['give'][1])
        if b.get('axis') is not None:
            o.vec(b['axis'])
        if b.get('ik'):
            tg, loop, lim, ln = b['ik']
            o.pack(bi_ + 'if', idx[tg], loop, lim); o.pack('i', len(ln))
            for q, limited in ln:
                o.pack(bi_ + 'B', idx[q], int(limited))
                if limited:
                    o.pack('6f', -np.pi, 0, 0, -np.radians(.5), 0, 0)
    # 표정
    mo = [m for m in MO if m[0] in morph]
    off = [x for x in OFF if any(s['pid'] in x[2] for s in slot)]
    o.pack('i', len(mo) + len(off))
    for nm, en, panel, _ in mo:
        o.text(nm); o.text(en); o.pack('BB', panel, 1)
        i, d = np.concatenate([x[0] for x in morph[nm]]), np.concatenate([x[1] for x in morph[nm]])
        o.pack('i', len(i))
        for a, q in zip(i, d):
            o.pack(vi + '3f', a, *q)
    for nm, en, pids in off:                                 # 옷·장신구 숨기기 (투명도 0)
        o.text(nm); o.text(en); o.pack('BB', 4, 8)
        ms = [i for i, s in enumerate(slot) if s['pid'] in pids]
        o.pack('i', len(ms))
        for i in ms:
            o.pack('bB', i, 0); o.pack('28f', *([1, 1, 1, 0] + [1, 1, 1] + [1] + [1, 1, 1] + [1, 1, 1, 0] + [0] + [1] * 4 + [1] * 4 + [1] * 4))
    # 표시 틀
    G = [('Root', 'Root', 1, ['全ての親']), ('表情', 'Exp', 1, None), ('センター', 'center', 0, ['センター', 'グルーブ']), ('ＩＫ', 'IK', 0, ['左足ＩＫ', '左つま先ＩＫ', '右足ＩＫ', '右つま先ＩＫ']),
         ('体(上)', 'upper body', 0, ['上半身', '上半身2', '首', '頭', '両目', '左目', '右目']), ('腕', 'arms', 0, [j + x for j in '左右' for x in ('肩', '腕', '腕捩', 'ひじ', '手捩', '手首')]),
         ('指', 'fingers', 0, [b['name'] for b in B_ if '指' in b['name']]), ('体(下)', 'lower body', 0, ['下半身', '尻尾元']), ('足', 'legs', 0, [j + x for j in '左右' for x in ('足', 'ひざ', '足首', 'つま先')])]
    for nm, en, key in (('髪', 'hair', ('髪', 'もみあげ', 'アホ毛')), ('スカート', 'skirt', ('スカート', '腰リボン')), ('尻尾・耳', 'tail ears', ('尻尾', '尾びれ', '耳'))):
        G.append((nm, en, 0, [b['name'] for b in B_ if b['name'] in soft and any(q in b['name'] for q in key)]))
    assert sorted(x for g in G if g[3] for x in g[3]) == sorted(b['name'] for b in B_ if not b.get('hide')), '표시 틀에 빠진 뼈'
    o.pack('i', len(G))
    for nm, en, sp, it in G:
        o.text(nm); o.text(en); o.pack('B', sp)
        if it is None:
            o.pack('i', len(mo) + len(off))
            for i in range(len(mo) + len(off)):
                o.pack('Bb', 1, i)
        else:
            o.pack('i', len(it))
            for x in it:
                o.pack('B' + bi_, 0, idx[x])
    # 물리
    o.pack('i', len(R))
    for r in R:
        o.text(r['name']); o.text(B_[r['bone']]['en']); o.pack(bi_, r['bone']); o.pack('BH', r['group'], r['mask']); o.pack('B', r['shape'])
        o.vec(r['size']); o.vec(r['pos']); o.vec(r['rot']); o.pack('5f', r['mass'], *r['damp'], 0.0, r['friction']); o.pack('B', r['kind'])
    o.pack('i', len(J))
    for j in J:
        o.text(j['name']); o.text(''); o.pack('B', 0); o.pack('2' + ri_, j['a'], j['b'])
        for k in ('pos', 'rot', 'mlo', 'mhi', 'lo', 'hi', 'mspring', 'spring'):
            o.vec(j[k])
    print(f'PMX 점 {len(V):,} 면 {len(T):,} 재질 {len(slot)} 뼈 {len(B_)} 표정 {len(mo)}+{len(off)} 강체 {len(R)} 조인트 {len(J)} 크기 {len(o.b) / 1e6:.1f}MB')
    return bytes(o.b), files, dict(bones=B_, slots=slot, rigid=R, joints=J)


# ---------------------------------------------------------------- VMD (움직임)
def vmd(frames, morphs, name='クジラメイド'):
    """frames: [(뼈, 프레임, 이동 xyz, 회전 xyzw)], morphs: [(표정, 프레임, 값)]"""
    sj = lambda s, n: s.encode('shift_jis')[:n].ljust(n, b'\0')
    b = bytearray(b'Vocaloid Motion Data 0002'.ljust(30, b'\0') + sj(name, 20))
    ease = [20, 20, 0, 0, 20, 20, 20, 20, 107, 107, 107, 107, 107, 107, 107, 107]
    ip = bytes((ease + ease[1:] + [0] + ease[2:] + [0, 0] + ease[3:] + [0, 0, 0])[:64])
    b += struct.pack('<I', len(frames))
    for n, f, t, q in sorted(frames, key=lambda x: x[1]):
        b += sj(n, 15) + struct.pack('<I7f', f, *t, *q) + ip
    b += struct.pack('<I', len(morphs))
    for n, f, w in sorted(morphs, key=lambda x: x[1]):
        b += sj(n, 15) + struct.pack('<If', f, w)
    b += struct.pack('<4I', 0, 0, 0, 0)
    return bytes(b)


def save(C, I):
    """build/pmx 에 저장"""
    import credit
    d, files, info = write(C, I, '', (credit.PMX_JP, credit.PMX_EN))
    os.makedirs('build/pmx/tex', exist_ok=True); os.makedirs('build/pmx/toon', exist_ok=True)
    open('build/pmx/whale_maid.pmx', 'wb').write(d)
    for k, x in files.items():
        open('build/pmx/' + k, 'wb').write(x)
    pickle.dump(info, open('build/pmx_info.pkl', 'wb'))


if __name__ == '__main__':
    save(*pickle.load(open(sys.argv[1], 'rb')))
