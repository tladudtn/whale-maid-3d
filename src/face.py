"""얼굴: 눈구멍과 입안이 실제로 파인 닫힌 머리 메시 + 눈알·눈동자·속눈썹·눈썹·입을 각각 별도 메시로.

구조는 만화풍 캐릭터 얼굴 메시에서 공통으로 쓰는 방식을 따름 (수치와 구조만 참고, 메시는 모두 새로 계산):
  - 눈과 입 둘레는 고리 모양 면, 코끝도 작은 고리
  - 눈꺼풀은 두께가 있고 눈알은 그 안쪽에 있음. 눈을 감으면 윗눈꺼풀이 내려와 눈알을 덮음
  - 입술은 실제로 갈라져 있고 안쪽에 입안·이·혀가 있음
  - 목은 머리와 한 덩어리. 턱 밑과 뒤통수에서 오목하게 흘러내려 속옷 목둘레 속에서 끝남 (몸과 떼어 놓으면 흉상처럼 보임)
"""
import os

import numpy as np

import track
from geo import *

TRACK = os.environ.get('TRACK') == '1'                       # VRChat 판만: 페이스 트래킹용 변형까지 만듦

# ---------------------------------------------------------------- 머리 윤곽 (원본 px)
_front = curve([(0, 117), (32, 119.5), (57, 130), (75, 151), (86.5, 180), (92, 210), (92.8, 236), (90.5, 258), (86, 274.5),
                (79, 289), (69.5, 301), (58.5, 311.5), (45.5, 321.3), (28, 329.6), (12.5, 333.8), (0, 334.8)], 900)
_prof_b = curve([(868, 117), (901, 120), (931, 133), (953, 155), (967, 183), (972.5, 211), (970, 239), (959, 264), (940, 285),
                 (914, 301.5), (884, 313), (854, 322.5), (826, 330), (808, 333.8), (798, 334.8)], 900)
# 가운데 옆모습 선: 원본 측면 그림에서 읽음 (콧대 - 코끝 - 입 - 턱)
LINE = prof([(117, 868), (120, 841), (131, 816), (151, 796), (179, 782.5), (205, 775.2), (230, 771.6), (245, 770.8), (256, 770.4), (264, 770.7), (269.5, 769.4), (273.4, 765.8), (276, 760.6),
             (278, 757.4), (280, 756.6), (285, 757.8), (290, 759.4), (296, 761.4), (301.5, 763.4), (304.5, 765.2), (307, 766.4), (311, 768.2), (316, 770.8), (321, 773.8), (326, 777.6), (330, 782.2), (333, 788), (334.8, 797)])
# 코와 입 언저리를 뺀 얼굴 앞면
BASE = prof([(117, 868), (120, 841), (131, 816), (151, 796), (179, 782.5), (205, 775.2), (230, 771.8), (245, 771.8), (256, 772.4), (264, 773), (272, 773.8), (280, 774.4), (290, 774.2), (300, 773.6), (308, 774),
             (316, 776), (323, 779.4), (329, 784.2), (333, 790), (334.8, 797)])
_cent = prof([(117, 868), (150, 866), (190, 861), (235, 857), (262, 852), (285, 843), (302, 832), (316, 820), (326, 810), (331, 804), (334.8, 797.5)])      # 가장 넓은 자리의 깊이 (턱선이 뒤로 눕게)
_pw = prof([(117, 2.05), (170, 2.15), (225, 2.25), (262, 2.2), (300, 2.15), (320, 2.05), (334.8, 2.0)])      # 앞면이 평평한 정도


def _by_y(c):
    y = np.maximum.accumulate(c[:, 1])
    return lambda q: np.interp(q, y, c[:, 0])


w_ = _by_y(_front)
b_ = _by_y(_prof_b)
Y0, Y1 = 117.4, 334.6
_rs = prof([(245, 9), (264, 9), (272, 8.8), (279, 8.5), (285, 10.2), (292, 11.5), (300, 12), (308, 13), (320, 18), (334, 24)])
_rq = prof([(245, 2), (268, 1.8), (276, 1.62), (281, 1.58), (288, 1.62), (298, 1.75), (310, 2), (334, 2)])


def ridge(x, y):
    """콧대·코끝·입 언저리가 앞면보다 나온 양"""
    return (BASE(y) - LINE(y)) * np.exp(-(np.abs(x) / _rs(y)) ** _rq(y))


# ---------------------------------------------------------------- 눈알: 원본 측면에서 눈동자가 보이는 깊이와 폭에 맞춘 공
BX, BY, BD, BR = 15.0, 262.5, 860.0, 75.0
LID = 5.0                                                    # 눈꺼풀 겉면이 눈알보다 나온 양


def ball(x, y):
    """눈알 겉면의 깊이. x: 가운데에서 옆으로 px"""
    return BD - np.sqrt(np.maximum(BR ** 2 - (np.abs(x) - BX) ** 2 - (y - BY) ** 2, 1.0))


def _socket(x, y):
    """눈 둘레가 눈알을 감싸는 정도: 눈구멍 안 1 -> 눈썹·볼·관자놀이에서 0"""
    a = np.abs(x) - 46
    q = np.hypot(a / np.where(a < 0, 25, 27), (y - 264.5) / np.where(y < 264.5, 20, 19.5))
    return 1 - smooth(1.0, 1.72, q)


def _bump(x, y):
    """기본 앞면에서 앞으로(+) 나오거나 안으로(-) 들어간 양"""
    d0 = _plain(x, y); d1 = d0 - ridge(x, y)
    return d0 - (d1 + _socket(x, y) * (ball(x, y) - LID - d1))


def _plain(x, y):
    """눈·코·입이 없는 앞면의 깊이"""
    w, c, p = w_(y), _cent(y), _pw(y)
    return c - (c - BASE(y)) * np.clip(1 - (np.abs(x) / w) ** p, 0, 1) ** (1 / p)


def inside(x, y, d, plain=False):
    """머리 음함수 (px). 안쪽 < 0"""
    over = np.maximum(Y0 - y, 0) + np.maximum(y - Y1, 0)
    y = np.clip(y, Y0, Y1)
    w, c = np.maximum(w_(y), 1e-3), _cent(y)
    fr = np.maximum(c - BASE(y), 1e-3)
    br = np.maximum(b_(y) - c, 1e-3)
    dd = d if plain else d + _bump(x, y) * smooth(852, 830, d)
    front = dd < c
    p = np.where(front, _pw(y), 2.0)
    k = np.where(front, (c - dd) / fr, (dd - c) / br)
    return (np.abs(x) / w) ** p + np.maximum(k, 0) ** p - 1 + over


def front_d(px, py):
    """정면에서 본 (px, py) 위치의 얼굴 겉면 깊이(측면 px). 눈구멍 위에서는 감은 눈꺼풀 자리"""
    x = np.asarray(px, float) - CX
    y = np.clip(np.asarray(py, float), Y0, Y1)
    return _plain(x, y) - _bump(x, y)


def _lift(fn, px, py, off):
    px, py = np.broadcast_arrays(np.asarray(px, float), np.asarray(py, float))
    P = H(px, py, fn(px, py))
    e = 0.6
    dx = H(px + e, py, fn(px + e, py)) - H(px - e, py, fn(px - e, py))
    dy = H(px, py - e, fn(px, py - e)) - H(px, py + e, fn(px, py + e))
    n = unit(np.cross(dx, dy))
    return P + n * np.asarray(off, float)[..., None] / 100 if np.ndim(off) else P + n * off / 100


def on_face(px, py, off=0.0):
    """얼굴 겉면 위의 3D 점 (off: px 만큼 바깥으로)"""
    return _lift(front_d, px, py, off)


def ahead(px, py, off=0.0):
    """얼굴 겉면에서 정면 쪽으로만 off px 나온 점 (정면에서 본 자리는 그대로)"""
    px, py = np.broadcast_arrays(np.asarray(px, float), np.asarray(py, float))
    return H(px, py, front_d(px, py) - np.asarray(off, float))


def on_ball(px, py, off=0.0):
    """눈알 겉면 위의 3D 점"""
    return _lift(lambda a, b: ball(np.asarray(a) - CX, b), px, py, off)


# ---------------------------------------------------------------- 눈·입의 모양 (화면 왼쪽 눈 기준 px. 오른쪽은 좌우 대칭)
LASH_TOP = [(323, 254.6), (320.7, 249.6), (318, 246.4), (313, 243.7), (308, 242.1), (302, 241.3), (296, 241.5), (290, 243), (284, 245.4), (280, 248), (276, 252), (272.3, 255.9), (266.8, 257.8)]
LASH_BOT = [(323, 254.6), (319.3, 252.3), (315, 250.4), (310, 248.9), (303, 248.3), (296, 249.0), (290, 250.8), (285, 253.2), (281.2, 256), (278, 258.4), (274.5, 259.3), (271, 259.0), (266.8, 257.9)]
WEDGE_OUT = [(270.6, 257.6), (272.2, 259.6), (274.4, 262.6), (277.2, 266.5), (280, 269.6), (282.8, 271.9)]
WEDGE_IN = [(281.4, 255.2), (279.4, 258.2), (279.1, 261.4), (280, 266), (281.4, 269.8), (282.8, 271.9)]
SPIKES = [([(281.6, 246.4), (279, 247.0), (276.2, 247.3)], [(278.6, 250.0), (277.8, 248.5), (276.2, 247.4)]),
          ([(315.6, 244.6), (318.6, 245.6), (321.8, 247.5)], [(317.6, 247.4), (319.4, 247.2), (321.8, 247.6)])]
IRIS_L = [(296.6, 246), (293.8, 250), (291.9, 255), (290.9, 260.5), (291.1, 266), (292.6, 271), (295.4, 275.6), (298.8, 279.2), (302.4, 281.3), (305.8, 281.7)]
IRIS_R = [(313.8, 246), (316.6, 250), (318.7, 255), (319.8, 260.5), (319.7, 266), (318.9, 271), (317, 275.6), (314.2, 279.2), (310.2, 281.2), (305.8, 281.7)]
CREASE = [(303.6, 238.6), (308.6, 238.0), (313, 238.5), (317, 239.9), (320.4, 241.9)]
BROW = [(278, 221.4), (285, 217.2), (294, 214.0), (303, 212.8), (311, 213.2), (318, 215.0)]
# 화날 때, 슬플 때의 눈썹: 앞머리 밑으로 내려와 보이게 (프리셋: 화남 13px 내려오고 18도, 슬픔 14px 내려오고 안쪽이 올라감)
BROW_ANGRY = [(277.5, 223.6), (285, 224.4), (294, 226.4), (303, 229.2), (311.5, 232.6), (319.6, 236.4)]
BROW_SAD = [(276.6, 231.8), (284.6, 228.6), (293.6, 225.4), (302.6, 222.6), (311, 220.6), (318.8, 219.8)]
# 눈구멍: 안쪽 눈구석 -> 위 -> 바깥 눈구석, 바깥 눈구석 -> 아래 -> 안쪽 눈구석. 윗선은 속눈썹 띠에 가려짐
OPEN_TOP = [(323.0, 256.6), (321.4, 252.4), (318.4, 250.4), (314.6, 248.9), (309.6, 247.6), (303, 247.0), (296, 247.7), (290, 249.5), (285, 251.9), (281.4, 254.9), (279.2, 257.8), (278.4, 260.8)]
OPEN_BOT = [(278.4, 260.8), (279.4, 264.6), (281.9, 269.0), (285.8, 273.8), (291.2, 278.2), (298, 281.0), (305.8, 281.7), (312.4, 280.2), (317.6, 275.9), (320.9, 269.4), (322.6, 262.6), (323.0, 256.6)]
EYE_O = np.array([301.0, 264.5])
# 감은 눈 / 웃는 눈의 속눈썹 중심선 (안쪽 -> 바깥쪽)
SHUT = [(322.5, 264.5), (316, 269.6), (308, 272.8), (299, 273.6), (290, 271.8), (281.5, 267.6), (274.5, 262.4), (267.5, 259.2)]
GLAD = [(323, 268.0), (317.6, 263.0), (311, 259.2), (303, 257.2), (294.4, 257.2), (286, 259.6), (278.4, 263.8), (270.6, 269.4)]
# 위·아래 눈꺼풀이 만나는 선 (감은 눈의 속눈썹 선 바로 뒤)
SEAM = {'blink': [(322.6, 264.2)] + SHUT[1:6] + [(277.6, 264.8)], 'happy': [(322.4, 267.4)] + GLAD[1:6] + [(278.6, 261.8)]}

_c = CX - 346.5
LIPS = [(334.6 + _c, 304.6), (336.2 + _c, 306.1), (339.4 + _c, 307.5), (343 + _c, 308.3), (346.5 + _c, 308.5), (350 + _c, 308.3), (353.6 + _c, 307.5), (356.8 + _c, 306.1), (358.4 + _c, 304.6)]
_X = lambda q: [(CX + x, y) for x, y in q]
_mir = lambda q: _X(q + [(-x, y) for x, y in q[-2::-1]])     # 왼쪽 절반(가운데까지)만 적고 좌우 대칭으로
_arc = lambda rx, ry, cy, up: _X([(rx * np.cos(u), cy - ry * np.sin(u) * up) for u in np.linspace(np.pi, 0, 9)])
# 벌린 입: 이름 -> (윗선, 아랫선), 다문 입: 이름 -> (선, 굵기)
# 표정의 모양은 VRoid 샘플 얼굴(CC0)의 표정 프리셋에서 잰 비율을 작은 입에 맞춰 줄인 것: 웃는 입의 윗선은 거의 평평하고(휨 9% 안팎) 옆으로 넓음
OPENED = {'mouth_open': (_mir([(-11.6, 305.6), (-10.4, 302.9), (-7.6, 301.5), (-3.6, 301.0), (0, 301.0)]), _mir([(-11.6, 305.6), (-10.0, 310.6), (-7.0, 314.0), (-3.6, 315.5), (0, 316.0)])),
          'mouth_laugh': (_mir([(-17.0, 302.2), (-14.6, 301.6), (-10.0, 301.5), (-5.0, 301.8), (0, 302.0)]), _mir([(-17.0, 302.2), (-14.4, 309.6), (-9.8, 315.8), (-5.0, 318.8), (0, 319.6)])),
          'mouth_gasp': (_mir([(-9.0, 308.6), (-8.4, 304.8), (-6.2, 301.9), (-3.2, 300.5), (0, 300.1)]), _mir([(-9.0, 308.6), (-8.0, 312.6), (-5.8, 315.0), (-3.0, 316.2), (0, 316.5)])),
          'mouth_sorrow': (_mir([(-5.6, 310.6), (-4.7, 308.4), (-3.4, 306.8), (-1.7, 305.8), (0, 305.5)]), _mir([(-5.6, 310.6), (-4.7, 311.6), (-3.3, 312.3), (-1.7, 312.7), (0, 312.8)])),
          'mouth_o': (_arc(6.0, 6.0, 307.6, 1), _arc(6.0, 6.8, 307.6, -1)),
          'mouth_i': (_X([(-12.6, 302.8), (-9, 303.6), (-4.5, 304.2), (0, 304.4), (4.5, 304.2), (9, 303.6), (12.6, 302.8)]), _X([(-12.6, 302.8), (-10.6, 306.4), (-5.6, 308.9), (0, 309.6), (5.6, 308.9), (10.6, 306.4), (12.6, 302.8)])),
          'mouth_u': (_arc(3.1, 2.9, 307.6, 1), _arc(3.1, 3.1, 307.6, -1)),
          'mouth_e': (_mir([(-12.4, 304.6), (-9.6, 304.2), (-5.0, 304.0), (0, 304.0)]), _mir([(-12.4, 304.6), (-10.4, 307.8), (-5.8, 310.9), (0, 311.6)]))}
ROUND = ('mouth_o', 'mouth_u', 'mouth_gasp', 'mouth_sorrow')      # 둥근 입: 테두리가 입꼬리에서 가늘어지지 않고 이어짐
CLOSED = {'smile_wide': (_mir([(-16.4, 303.0), (-13.4, 304.4), (-9.0, 306.0), (-4.5, 306.9), (0, 307.2)]), 1.15),
          'mouth_angry': (_mir([(-8.4, 311.4), (-6.6, 309.7), (-3.8, 308.0), (0, 307.2)]), 1.35),
          'mouth_sad': (_X([(-10.6, 310.6), (-8.2, 308.6), (-4.6, 306.9), (0, 306.2), (4.6, 306.9), (8.2, 308.6), (10.6, 310.6)]), 1.1),
          'mouth_cat': (_X([(-13.4, 303.6), (-11.4, 307.0), (-7.2, 308.8), (-3.0, 307.4), (0, 304.6), (3.0, 307.4), (7.2, 308.8), (11.4, 307.0), (13.4, 303.6)]), 1.15)}

EXPR = ['blink_L', 'blink_R', 'happy_L', 'happy_R', 'surprise', 'half', 'brow_angry', 'brow_sad', 'brow_up', 'brow_down',
        'eye_angry', 'eye_sad', 'eye_fun', 'eye_wet', 'mouth_open', 'mouth_i', 'mouth_u', 'mouth_e', 'mouth_o', 'mouth_laugh', 'mouth_gasp', 'mouth_sorrow', 'smile_wide', 'mouth_angry', 'mouth_sad', 'mouth_cat']

# 눈꺼풀이 움직이는 양(px, + 아래로). 안쪽 눈구석 0 -> 바깥 눈구석 1. VRoid 프리셋의 모양에 눈 높이 비율(1.27)을 곱하고, 눈꼬리의 오르내림을 더 뚜렷하게 함
_PU = np.array([-.1, 0, .02, .06, .13, .24, .37, .51, .65, .77, .86, .95, 1, 1.3])
LIDS = {'eye_angry': (np.array([0, .2, 1.4, 3.4, 5.6, 6.9, 6.9, 5.4, 3.2, 1.4, .1, -1.0, -1.6, -2.6]), np.array([0, 0, 0, 0, -.2, -.5, -.9, -1.2, -1.4, -1.4, -1.4, -1.5, -1.6, -2.0])),
        'eye_sad': (np.array([-.4, -.4, .2, .9, 1.9, 3.6, 5.6, 6.8, 7.0, 6.4, 5.4, 4.0, 3.2, 3.6]), np.array([0, 0, -.5, -1.2, -2.0, -2.9, -3.7, -4.0, -3.6, -2.4, -.8, 1.6, 3.2, 3.6])),
        'eye_fun': (np.array([.1, .1, 1.0, 1.1, 1.2, 2.0, 3.0, 3.3, 3.0, 2.5, 2.0, 1.4, 1.0, 1.0]), np.array([0, 0, -1.0, -2.2, -3.4, -4.9, -6.0, -6.2, -5.6, -4.2, -2.6, -.4, 1.0, 1.0]))}


def lid_shift(name, x, low=False):
    """눈꺼풀이 움직이는 양. x: 화면 왼쪽 눈 기준 px"""
    return np.interp((323.0 - np.asarray(x, float)) / 44.6, _PU, (LIDS.get(name) or track.LIDS[name])[int(low)])


def lid_names(tag):
    """[(변형 이름, 눈꺼풀 표의 이름)]. tag: 화면 기준 L/R"""
    return [(k, k) for k in LIDS] + ([(k + track.SIDE[tag], k) for k in track.LIDS] if TRACK else [])


def alias(morph):
    """감은 눈은 페이스 트래킹에서도 같은 모양을 씀"""
    for a, b in (('blink_L', 'EyeClosedRight'), ('blink_R', 'EyeClosedLeft')):
        if TRACK and a in morph: morph[b] = morph[a]
    return morph


def _mx(p, s):
    """s=-1: 화면 왼쪽 눈(그대로), s=+1: 오른쪽 눈(대칭)"""
    p = np.array(p, float)
    if s > 0:
        p[..., 0] = 2 * CX - p[..., 0]
    return p


def lid_drop(x):
    """반쯤 감았을 때 윗눈꺼풀이 내려오는 양 (양끝은 그대로). x: 화면 왼쪽 눈 기준 px"""
    return 9.6 * np.sin(np.pi * np.clip((x - 266.8) / 56.2, 0, 1)) ** .75


# ---------------------------------------------------------------- 머리 메시: 사각형만, 눈·코·입 둘레는 고리
O = np.array([0.0, 236.0, 856.0])                            # 머리 중심 (dx, py, d)


def project(dirs, near=None):
    """중심에서 dirs 방향으로 나가 표면을 만나는 점 (near: 이미 표면 근처인 점의 거리)"""
    if near is not None:
        lo, hi = near * 0.9, near * 1.1
        for _ in range(14):
            m = (lo + hi) / 2
            i = inside(*(O + dirs * m[:, None]).T) < 0
            lo, hi = np.where(i, m, lo), np.where(i, hi, m)
        return O + dirs * lo[:, None]
    ts = np.linspace(0, 190, 191)                            # 첫 번째로 빠져나가는 지점을 찾음
    g = np.array([inside(*(O + dirs * t).T) for t in ts])
    k = np.argmax(g > 0, 0)
    lo, hi = ts[np.maximum(k - 1, 0)], ts[k]
    for _ in range(26):
        m = (lo + hi) / 2
        i = inside(*(O + dirs * m[:, None]).T) < 0
        lo, hi = np.where(i, m, lo), np.where(i, hi, m)
    return O + dirs * lo[:, None]


def under(x, d):
    """머리 아랫면의 높이 py (x 옆으로 px, d 깊이)"""
    x, d = np.broadcast_arrays(np.asarray(x, float), np.asarray(d, float)); lo, hi = np.full(x.shape, 262.0), np.full(x.shape, 337.0)
    for _ in range(26): m = (lo + hi) / 2; i = inside(x, m, d, True) < 0; lo, hi = np.where(i, m, lo), np.where(i, hi, m)
    return lo


# 목 고리의 자리 (턱 밑의 오목한 곡선, 그 아래 목 옆면): 고리 수마다 곡선에서 가장 덜 벗어나는 자리를 찾아 둔 것 (웹·MMD .30px, VRChat .62px)
NECK_AT = {True: ((0, .2, .425, .625, .825), (.012, .175, .338, .412, .538, .688, 1.0)), False: ((0, .3, .625, .9), (.162, .4, .625, 1.0))}


def neck_rings(th, hi):
    """목의 고리들 [(점, 3) px], 고리마다 목을 따라 내려간 정도 (0 머리 아랫면, 1 목둘레 속). th: 고리 위 점의 방향 (0 앞, + 왼쪽). 마지막 고리는 속옷 목둘레선 바로 아래"""
    import body
    c = (1 - np.cos(th)) / 2; deg = np.degrees(np.arccos(np.cos(th)))
    r0 = np.interp(deg, [0, 45, 90, 135, 180], [27.5, 28.5, 30, 36, 42]); y1 = np.interp(deg, [0, 40, 80, 180], [345.0, 342.5, 337.5, 336.0])      # 오목한 곡선이 시작하는 자리(축에서의 거리)와 목에 닿는 높이
    ax = 849.8; ts, qs = NECK_AT[hi]; L = body.neck_line(th, y1, [0, .1, *qs]); D = np.stack([np.sin(th), -np.cos(th)], 1)
    up = lambda r: np.concatenate([D[:, :1] * r[:, None], under(D[:, 0] * r, ax + D[:, 1] * r)[:, None], ax + D[:, 1:] * r[:, None]], 1)
    P0, P1 = up(r0), L[:, 0]; T0, T1 = unit(up(r0 - 1.0) - P0), unit(L[:, 1] - L[:, 0]); k = np.linalg.norm(P1 - P0, axis=1)[:, None] * 1.15; out = []
    for t in ts:                                             # 에르미트 곡선: 머리 아랫면과 목 옆면에 모두 매끈하게 닿음
        out.append(P0 * (2 * t ** 3 - 3 * t ** 2 + 1) + T0 * k * (t ** 3 - 2 * t ** 2 + t) + P1 * (3 * t ** 2 - 2 * t ** 3) + T1 * k * (t ** 3 - t ** 2))
    return out + [L[:, i] for i in range(2, L.shape[1])], [np.interp(t, (0, .11, .23, .36, .50, .66, .83, 1), range(8)) / 17 for t in ts] + [(7 + 10 * q) / 17 for q in qs]


def disc(a, b):
    """정사각형 [-1,1]² -> 원판"""
    return a * np.sqrt(1 - b * b / 2), b * np.sqrt(1 - a * a / 2)


def _loop(top, bot, n):
    """두 선(구석 -> 구석)을 이은 고리 n 점: 앞 절반은 top, 뒤 절반은 bot (점마다 짝이 맞음)"""
    k = n // 2
    return np.concatenate([curve(top, k + 1)[:-1], curve(bot, k + 1)[:-1]])


def _untangle(R, R0, eps=.2, it=400):
    """고리들 사이의 사각형이 뒤집히지 않게 점을 조금씩 밀어 냄. R: (고리, 점, 2) 지금 자리, R0: 평소 자리. 첫 고리와 마지막 고리는 고정"""
    R = np.array(R, float); nr, n = R.shape[:2]; k = np.arange(n); k1 = (k + 1) % n
    ar = lambda a, b, c: .5 * ((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]))
    sg = np.sign(np.median(ar(R0[0], R0[0][k1], R0[1])))
    I = np.concatenate([np.stack([i * n + k, i * n + k1, (i + 1) * n + k1, (i + 1) * n + k], 1) for i in range(nr - 1)])
    X = R.reshape(-1, 2); w = np.ones(len(X)); w[:n] = 0; w[-n:] = 0
    for _ in range(it):
        p = [X[I[:, j]] for j in range(4)]
        a1, a2 = sg * ar(p[0], p[1], p[2]), sg * ar(p[0], p[2], p[3]); b1, b2 = sg * ar(p[1], p[2], p[3]), sg * ar(p[1], p[3], p[0])
        alt = np.minimum(b1, b2) > np.minimum(a1, a2)        # 두 대각선 가운데 덜 접히는 쪽
        T = np.concatenate([np.where(alt[:, None], I[:, [1, 2, 3]], I[:, [0, 1, 2]]), np.where(alt[:, None], I[:, [1, 3, 0]], I[:, [0, 2, 3]])]); A = np.concatenate([np.where(alt, b1, a1), np.where(alt, b2, a2)])
        q = A < eps
        if not q.any():
            break
        T, A = T[q], A[q]; a, b, c = X[T[:, 0]], X[T[:, 1]], X[T[:, 2]]
        g = [.5 * sg * np.stack([u[:, 1] - v[:, 1], v[:, 0] - u[:, 0]], 1) for u, v in ((b, c), (c, a), (a, b))]
        den = sum(w[T[:, j]] * (g[j] ** 2).sum(1) for j in range(3)); lam = np.where(den > 1e-9, (eps * 1.05 - A) / np.maximum(den, 1e-9), 0)
        dx, cnt = np.zeros_like(X), np.zeros(len(X))
        for j in range(3):
            d = (w[T[:, j]] * lam)[:, None] * g[j]; l = np.linalg.norm(d, axis=1, keepdims=True); d *= np.minimum(1, .6 / np.maximum(l, 1e-9))
            np.add.at(dx, T[:, j], d); np.add.at(cnt, T[:, j], 1)
        X = X + dx / np.maximum(cnt, 1)[:, None]
    return X.reshape(nr, n, 2)


def _spread(X, Q, ring, hold, stiff=None):
    """고리 ring 의 움직임을 이웃한 살로 퍼뜨리는 함수를 만듦. 점마다 이웃의 평균값 좌표(제자리에서는 자기 자리가 되는 무게)로 움직이고, hold 의 점은 움직이지 않음"""
    from scipy.sparse import csr_matrix, identity
    from scipy.sparse.linalg import splu
    n = len(X); nb = [set() for _ in range(n)]
    for q in Q:
        for i in range(4): a, b = q[i], q[(i + 1) % 4]; nb[a].add(b); nb[b].add(a)
    known = np.zeros(n, bool); known[ring] = True; known[hold] = True; seen = np.zeros(n, bool); st = list(ring)
    while st:                                                # 입술에서 이어진 점만
        i = st.pop()
        for j in nb[i]:
            if not seen[j] and not known[j]: seen[j] = True; st.append(j)
    free = np.flatnonzero(seen); at = np.full(n, -1); at[free] = np.arange(len(free)); R, C, W = [], [], []
    for i in free:
        J = np.array(sorted(nb[i])); d = X[J] - X[i]; o = np.argsort(np.arctan2(d[:, 1], d[:, 0])); J, d = J[o], d[o]; l = np.linalg.norm(d, axis=1)
        e = np.roll(d, -1, 0); t = np.tan(np.clip(np.mod(np.arctan2(d[:, 0] * e[:, 1] - d[:, 1] * e[:, 0], (d * e).sum(1)), 2 * np.pi), 0, 3.0) / 2)
        w = (t + np.roll(t, 1)) / np.maximum(l, 1e-6); w = w * stiff((X[J] + X[i]) / 2) if stiff else w; w /= w.sum(); R += [at[i]] * len(J); C += list(J); W += list(w)
    A = csr_matrix((W, (R, C)), (len(free), n)); lu = splu((identity(len(free)) - A[:, free]).tocsc()); B = A[:, ring]

    def go(sh):
        out = np.zeros((n, 2)); out[free] = lu.solve(np.asarray(B @ sh)); return out
    return go


def _settle(X, T, U, W, lock, eps=.18, it=600):
    """여러 모양을 겹친 묶음(W [묶음, 모양])마다 뒤집히는 삼각형을 찾아, 그 묶음을 이루는 모양들의 움직임 U [모양, 점, 2] 를 나눠 고침"""
    U = U.copy(); area = lambda p: .5 * ((p[..., 1, 0] - p[..., 0, 0]) * (p[..., 2, 1] - p[..., 0, 1]) - (p[..., 1, 1] - p[..., 0, 1]) * (p[..., 2, 0] - p[..., 0, 0]))
    a0 = area(X[T]); sg = np.sign(np.median(a0)); ok = a0 * sg > .02; T, a0 = T[ok], a0[ok] * sg; e_ = np.minimum(eps, .25 * a0); share = W / (W ** 2).sum(1, keepdims=True); has = (W != 0).astype(float); left = 0
    for i in range(it):
        p = (X + np.einsum('cs,svk->cvk', W, U))[:, T]; A = area(p) * sg; c, t = np.nonzero(A < e_); left = len(c)
        if not left: break
        a, b, d = p[c, t, 0], p[c, t, 1], p[c, t, 2]; g = [.5 * sg * np.stack([u[:, 1] - v[:, 1], v[:, 0] - u[:, 0]], 1) for u, v in ((b, d), (d, a), (a, b))]; w = [lock[T[t, j]] for j in range(3)]
        den = sum(w_ * (g_ ** 2).sum(1) for w_, g_ in zip(w, g)); lam = np.where(den > 1e-9, (e_[t] * 1.1 - A[c, t]) / np.maximum(den, 1e-9), 0); dx, cnt = np.zeros((len(W), len(X), 2)), np.zeros((len(W), len(X)))
        for j in range(3):
            q = (w[j] * lam)[:, None] * g[j]; l = np.linalg.norm(q, axis=1, keepdims=True); np.add.at(dx, (c, T[t, j]), q * np.minimum(1, .5 / np.maximum(l, 1e-9))); np.add.at(cnt, (c, T[t, j]), w[j] > 0)
        dx /= np.maximum(cnt, 1)[..., None]; U += np.einsum('cs,cvk->svk', share, dx) / np.maximum(np.einsum('cs,cv->sv', has, (cnt > 0).astype(float)), 1)[..., None]
    print(f'겹침 고르기: 묶음 {len(W)} 모양 {len(U)} 되풀이 {i + 1} 남은 접힘 {left}')
    return U


def blends(names):
    """함께 쓰일 만한 변형 묶음 [{이름: 세기}]: 한 모양씩, 표정을 지은 채 말하기, 페이스 트래킹이 여러 개 겹칠 때"""
    import expr, human
    S = lambda *n: {k + s: 1.0 for k in n for s in ('Left', 'Right')}; rng = np.random.default_rng(11); has = set(names); out = [{k: f} for k in names for f in (.5, 1.0)]
    face_ = [{k: w for k, w in q.items() if k in has} for _, q in expr.EXPRESS.values()]; face_ = [q for q in face_ if q] + [{'smile_wide': .5}]; talk = [q for q in human.VISEME.values() if q]
    add = lambda *q: {k: sum(x.get(k, 0.0) for x in q) for k in {k for x in q for k in x}}
    out += [add(a, b) for a in face_ for b in talk]
    keys = [k for k in names if k in track.KEYS]
    if keys:
        smile, frown, pucker, funnel = S('MouthCornerPull', 'MouthCornerSlant'), S('MouthFrown', 'MouthStretch'), S('LipPuckerUpper', 'LipPuckerLower'), S('LipFunnelUpper', 'LipFunnelLower'); teeth = S('MouthUpperUp', 'MouthLowerDown'); J = lambda w: {'JawOpen': w}
        base = [smile, frown, pucker, funnel, teeth, S('MouthDimple', 'MouthStretch'), S('MouthPress', 'MouthTightener'), S('LipSuckUpper', 'LipSuckLower')]
        out += base + [add(q, J(w)) for q in base for w in (.4, .8, 1.0)] + [add(J(1.0), {'MouthClosed': 1.0}), add(smile, S('MouthDimple')), add(smile, teeth, J(.5))]
        for a in ('JawLeft', 'JawRight'): out += [add(q, {a: 1.0}) for q in (smile, frown, J(1.0), funnel)]
        out += [add(q, b) for q in (smile, frown) for b in talk]
        for _ in range(260): out.append({k: float(rng.uniform(0, .75)) for k in rng.choice(keys, 7, replace=False)})
    return [{k: w for k, w in q.items() if k in has} for q in out]


class _Net:
    """점(px 3D)과 사각형을 쌓는 그릇"""

    def __init__(self):
        self.p, self.q, self.m = [], [], []

    def add(self, pts):
        i = len(self.p); self.p += [np.asarray(x, float) for x in pts]
        return list(range(i, i + len(pts)))

    def ring(self, a, b, mat=0, back=False):
        n = len(a)
        for i in range(n):
            j = (i + 1) % n
            self.q.append((a[j], a[i], b[i], b[j]) if back else (a[i], a[j], b[j], b[i])); self.m.append(mat)


def head_mesh():
    hi = DETAIL >= .5                                        # MMD 까지는 자세한 얼굴, VRChat 만 가벼운 얼굴
    # 가로, 세로, 앞뒤 칸 수. KT: 여기까지는 얼굴과 같은 촘촘함, 바로 뒤 한 줄에서 네 칸이 두 칸으로 줄고 뒤통수는 절반 (머리카락에 덮이는 자리)
    NU, NV, ND, KT = (32, 32, 8, 3) if hi else (26, 24, 7, 2)
    # 앞면 격자에서 고리로 바꿀 자리 (칸 번호)
    BL = dict(eyeL=((2, 12), (14, 24)), eyeR=((20, 30), (14, 24)), nose=((14, 18), (18, 22)), mouth=((11, 21), (24, 30))) if hi else \
        dict(eyeL=((2, 9), (11, 19)), eyeR=((17, 24), (11, 19)), nose=((11, 15), (14, 18)), mouth=((9, 17), (19, 23)))
    NK = ((10, 22), (2, 6)) if hi else ((9, 17), (1, 5))      # 아랫면에서 목이 나오는 자리 (가로 칸, 앞뒤 칸)
    N = _Net(); ids = {}; RIM = 2 if TRACK else 0; NECKM = 2 + TRACK      # 눈 속 면, 목의 재질 번호

    def g(i, j, k):
        """상자 격자 점. k: 0 앞면 .. ND 뒷면"""
        if (i, j, k) not in ids:
            u, v, w = i / NU * 2 - 1, j / NV * 2 - 1, 1 - k / ND * 2
            a = np.tan(np.array([u, v, w]) * np.pi / 4)
            d = np.array([a[0], a[1] * 1.05, -a[2] * 0.8])   # py 는 아래로, d 는 뒤로 증가
            ids[(i, j, k)] = N.add([d / np.linalg.norm(d)])[0]
        return ids[(i, j, k)]

    def q(*a):
        N.q.append(a); N.m.append(0)
    hole = lambda i, j: any(a[0] <= i < a[1] and b[0] <= j < b[1] for a, b in BL.values())
    for i in range(NU):
        for j in range(NV):
            if not hole(i, j): q(g(i, j, 0), g(i, j + 1, 0), g(i + 1, j + 1, 0), g(i + 1, j, 0))
    # 앞면 둘레를 도는 띠: 목 왼쪽 끝에서 시작해 아래 -> 오른쪽 -> 위 -> 왼쪽. [(둘레 번호, 앞뒤 번호, 네 점)]
    (n0, n1), (k0, k1) = NK
    ring = [(i, NV) for i in range(n0, NU)] + [(NU, j) for j in range(NV, 0, -1)] + [(i, 0) for i in range(NU, 0, -1)] + [(0, j) for j in range(NV)] + [(i, NV) for i in range(n0)]
    M = len(ring); at = lambda s, k: (*ring[s % M], k); band = []; assert M % 4 == 0 and (n1 - n0) % 4 == 0
    for k in range(KT): band += [(s, k, (at(s, k + 1), at(s + 1, k + 1), at(s + 1, k), at(s, k))) for s in range(M)]
    for s in range(0, M, 4):                                 # 네 칸 -> 두 칸 (사각형 여섯)
        t, c, b = [at(s + a, KT) for a in range(5)], [at(s + a, KT + .5) for a in (1, 2, 3)], [at(s + a, KT + 1) for a in (0, 2, 4)]
        band += [(s, KT, x) for x in ((b[0], c[0], t[1], t[0]), (c[0], c[1], t[2], t[1]), (c[1], c[2], t[3], t[2]), (c[2], b[2], t[4], t[3]), (b[0], b[1], c[1], c[0]), (b[1], b[2], c[2], c[1]))]
    for k in range(KT + 1, ND): band += [(s, k, (at(s, k + 1), at(s + 2, k + 1), at(s + 2, k), at(s, k))) for s in range(0, M, 2)]
    neck_ = [x for s, k, x in band if s < n1 - n0 and k0 <= k < k1]      # 목이 나오는 자리의 칸: 떼어 두었다가 목 아래 끝을 막는 데 씀
    for s, k, x in band:
        if not (s < n1 - n0 and k0 <= k < k1): q(*(g(*p) for p in x))
    # 뒷면: 둘레 점을 하나 걸러 이은 바둑판. 네 귀퉁이는 가장 가까운 점 (없으면 옆면 쪽)
    rb = NU - n0; rt = rb + NV; lt = rt + NU; lb = lt + NV; rb += rb % 2; rt -= rt % 2; lt += lt % 2; lb -= lb % 2; na, nb_ = (lt - rt) // 2, (rt - rb) // 2; assert (rb + M - lb) // 2 == na and (lb - lt) // 2 == nb_

    def back(a, b):
        edge = ring[lt - 2 * a] if b == 0 else ring[(lb + 2 * a) % M] if b == nb_ else ring[lt + 2 * b] if a == 0 else ring[rt - 2 * b] if a == na else None
        if edge: return g(*edge, ND)
        u, v = a / na, b / nb_; return g(ring[lt - 2 * a][0] * (1 - v) + ring[(lb + 2 * a) % M][0] * v, ring[lt + 2 * b][1] * (1 - u) + ring[rt - 2 * b][1] * u, ND)
    for a in range(na):
        for b in range(nb_): q(back(a, b), back(a + 1, b), back(a + 1, b + 1), back(a, b + 1))
    nb = len(N.p)                                            # 여기까지는 방향, 이 뒤로는 px 자리
    dirs = np.array(N.p)
    P = np.zeros((nb, 3)); P[:] = project(dirs)
    N.p = list(P)
    S = lambda xy, dz=0.0: np.concatenate([xy - [CX, 0], (front_d(xy[:, 0], xy[:, 1]) + dz)[:, None]], 1)      # 정면 px -> (dx, y, d)
    fixed, post, mv, seat = set(), [], {}, {}

    def perim(key, turn):
        """블록 둘레 점: 오른쪽(+x) 가운데에서 시작해 위로 도는 순서 (turn=-1 이면 왼쪽 가운데에서 시작)"""
        (i0, i1), (j0, j1) = BL[key]
        jm = (j0 + j1) // 2
        r = [(i1, j) for j in range(jm, j0, -1)] + [(i, j0) for i in range(i1, i0, -1)] + [(i0, j) for j in range(j0, j1)] + [(i, j1) for i in range(i0, i1)] + [(i1, j) for j in range(j1, jm, -1)]
        if turn < 0:
            r = [(i0 + i1 - i, j) for i, j in r]
        return r

    # ---- 눈: 바깥 고리 -> 눈꺼풀 가장자리 -> 두께 -> 눈알 뒤로 도는 주머니
    for key, s in (('eyeL', -1), ('eyeR', 1)):
        per = perim(key, -s)                                 # 안쪽 눈구석에서 시작
        n = len(per)
        e = _mx(_loop(OPEN_TOP, OPEN_BOT, n), s); c = _mx(EYE_O, s)
        out = unit(e - c)
        prev = [ids[(i, j, 0)] for i, j in per]
        rings = []
        for off, fx in ((17, 0), (10.5, 0), (5.2, 1), (1.5, 1), (0, 1)):      # 가벼운 얼굴도 눈둘레 고리 수는 같게 (감은 눈이 접히지 않게)
            cur = N.add(S(e + out * off)); N.ring(prev, cur, 0, s > 0); rings.append(cur); prev = cur
            if fx:
                fixed |= set(cur)
        seat[key] = (s, n, e, c, out, [prev0 for prev0 in rings], [ids[(i, j, 0)] for i, j in per])
        deep = lambda xy, dz: np.concatenate([xy - [CX, 0], (ball(xy[:, 0] - CX, xy[:, 1]) + dz)[:, None]], 1)
        for off, dz in ((0.0, -1.6), (5.4, -1.9), (6.4, 2.6)):
            cur = N.add(deep(e + out * off, dz)); N.ring(prev, cur, RIM, s > 0); fixed |= set(cur); post.append((key, cur, off, dz)); prev = cur
        (i0, i1), (j0, j1) = BL[key]                         # 주머니 바닥
        idx = {ij: v for ij, v in zip(per, prev)}
        rad = e + out * 6.4 - c
        for i in range(i0 + 1, i1):
            for j in range(j0 + 1, j1):
                a, b = disc((i - i0) / (i1 - i0) * 2 - 1, (j - j0) / (j1 - j0) * 2 - 1)
                r = np.hypot(a, b); th = np.arctan2(b, a)
                ang = np.arctan2(rad[:, 1], rad[:, 0]); o = np.argsort(ang)
                R_ = np.interp(th, ang[o], np.linalg.norm(rad, axis=1)[o], period=2 * np.pi)
                idx[(i, j)] = N.add(deep(np.array([[c[0] + R_ * r * np.cos(th), c[1] + R_ * r * np.sin(th)]]), 2.6))[0]
                fixed.add(idx[(i, j)])
        for i in range(i0, i1):
            for j in range(j0, j1):
                N.q.append((idx[(i, j)], idx[(i, j + 1)], idx[(i + 1, j + 1)], idx[(i + 1, j)])); N.m.append(RIM)
    # ---- 코끝
    per = perim('nose', 1); (i0, i1), (j0, j1) = BL['nose']
    dj = lambda i, j: disc((i - i0) / (i1 - i0) * 2 - 1, (j - j0) / (j1 - j0) * 2 - 1)
    prev = [ids[(i, j, 0)] for i, j in per]
    for rx, ry, cy, fx in ((9.0, 9.2, 279.2, 1), (6.0, 6.2, 279.2, 1), (3.0, 3.3, 279.4, 1)) if hi else ((5.0, 6.0, 279.2, 1),):
        cur = N.add(S(np.array([[CX + dj(i, j)[0] * rx, cy + dj(i, j)[1] * ry] for i, j in per]))); N.ring(prev, cur); prev = cur
        if fx:
            fixed |= set(cur)
    idx = {ij: v for ij, v in zip(per, prev)}
    for i in range(i0 + 1, i1):
        for j in range(j0 + 1, j1):
            a, b = dj(i, j); idx[(i, j)] = N.add(S(np.array([[CX + a * rx, cy + .6 * (1 - np.hypot(a, b)) + b * ry]])))[0]; fixed.add(idx[(i, j)])
    for i in range(i0, i1):
        for j in range(j0, j1):
            q(idx[(i, j)], idx[(i, j + 1)], idx[(i + 1, j + 1)], idx[(i + 1, j)])
    # ---- 입: 바깥 고리 -> 입술 선 -> 입술 두께 -> 입안
    per = perim('mouth', 1); n = len(per); k = n // 2
    lips = np.array(LIPS)[::-1]                              # 오른쪽 구석에서 시작
    e = _loop(lips, lips[::-1], n); up = np.arange(n) < k; up[0] = False
    dn = np.arange(n) > k
    slit = e + np.stack([0 * e[:, 0], np.where(up, -.07, np.where(dn, .07, 0))], 1)
    th = np.pi * np.arange(n) / k                            # 0: 오른쪽 구석, pi/2: 위, pi: 왼쪽 구석
    ell = lambda rx, ry, cy: np.stack([CX + rx * np.sign(np.cos(th)) * np.abs(np.cos(th)) ** .9, cy - ry * np.sin(th)], 1)
    prev = [ids[(i, j, 0)] for i, j in per]; rings = []
    yc, sn = slit[0, 1], np.abs(np.sin(th))

    def around(ox, oy, wx=(1, .30, .10, .03, 0), hy=(0, .74, .93, .99, 1)):
        """입술 선을 넓힌 고리. 입꼬리 다음 점부터는 거의 바로 위·아래로 벌어짐: 입꼬리가 뾰족하게 올라가거나 내려가도 면이 접히지 않게"""
        i = np.arange(n); far = np.minimum(np.minimum(i, n - i), np.abs(i - k)); w = lambda c: np.interp(far, range(len(c)), c)
        return np.stack([slit[:, 0] + ox * w(wx) * np.sign(np.cos(th)), slit[:, 1] + oy * w(hy) * np.where(up, -1, 1)], 1)
    for xy, fx in ((around(8.6, 8.8, (1, .62, .32, .13, .04, 0), (0, .48, .78, .93, .99, 1)), 0), (around(4.2, 4.6), 1), (slit, 1)) if hi else ((around(5.0, 5.4), 1), (slit, 1)):
        cur = N.add(S(xy)); N.ring(prev, cur); rings.append(cur); prev = cur
        if fx:
            fixed |= set(cur)
    seat['mouth'] = (n, k, slit, rings, [ids[(i, j, 0)] for i, j in per], up, dn)
    lip2 = slit + np.stack([0 * th, np.where(up, -1.0, np.where(dn, 1.0, 0)) * np.abs(np.sin(th)) ** .5], 1)
    cur = N.add(S(lip2, 3.2)); N.ring(prev, cur, 1); fixed |= set(cur); post.append(('mouth', cur, lip2 - slit, 3.2)); prev = cur
    cav = lambda f, dz: S(ell(17.5 * f, 11.8 * f, 309.6), dz)
    for f, dz in ((1.0, 6.5), (.98, 14.0)):
        cur = N.add(cav(f, dz)); N.ring(prev, cur, 1); fixed |= set(cur); prev = cur
    (i0, i1), (j0, j1) = BL['mouth']
    idx = {ij: v for ij, v in zip(per, prev)}
    for i in range(i0 + 1, i1):
        for j in range(j0 + 1, j1):
            a, b = disc((i - i0) / (i1 - i0) * 2 - 1, (j - j0) / (j1 - j0) * 2 - 1)
            xy = np.array([[CX + 17.1 * a, 309.6 + 11.5 * b]])
            idx[(i, j)] = N.add(S(xy, 14.0 + 7.0 * (1 - np.hypot(a, b) ** 2)))[0]; fixed.add(idx[(i, j)])
    for i in range(i0, i1):
        for j in range(j0, j1):
            N.q.append((idx[(i, j)], idx[(i, j + 1)], idx[(i + 1, j + 1)], idx[(i + 1, j)])); N.m.append(1)

    # ---- 목: 머리 아랫면의 고리 -> 오목하게 이어지는 턱 밑·목덜미 -> 목 -> 목둘레 속 -> 막음
    per = [(i, k0) for i in range(n1, n0, -1)] + [(n0, k) for k in range(k0, k1)] + [(i, k1) for i in range(n0, n1, 2)] + [(n1, k) for k in range(k1, k0, -1)]
    dk = lambda i, k: disc((i - n0) / (n1 - n0) * 2 - 1, (k - k0) / (k1 - k0) * 2 - 1); ab = np.array([dk(i, k) for i, k in per]); nk = {}
    a0 = np.arctan2(ab[:, 0], -ab[:, 1]); th = np.unwrap(a0) * .3 + ((n1 - n0) / 2 - np.arange(len(per))) * 2 * np.pi / len(per) * .7      # 고리 점의 방향: 앞이 조금 더 촘촘
    rings_, down = neck_rings(th, hi); prev = [ids[(i, NV, k)] for i, k in per]
    for j, R in enumerate(rings_):
        cur = N.add(R); N.ring(prev, cur, NECKM if j > 1 else 0); fixed |= set(cur); prev = cur      # 턱 밑 안쪽부터는 몸과 같은 살 재질 (그늘이 몸과 이어지게)
        for i in cur: nk[i] = down[j]
    idx = {(i, NV, k): v for (i, k), v in zip(per, prev)}; c = rings_[-1].mean(0); new = [p for p in dict.fromkeys(p for x in neck_ for p in x) if p not in idx]
    for p, v in zip(new, N.add([c + [0, 1.0, 0]] * len(new))): idx[p] = v; fixed.add(v); nk[v] = 1.0
    nb_ = {p: set() for p in new}
    for x in neck_:
        N.q.append(tuple(idx[p] for p in x)); N.m.append(NECKM)
        for a, b in zip(x, x[1:] + x[:1]): [nb_[p].add(o) for p, o in ((a, b), (b, a)) if p in nb_]
    for _ in range(150):                                     # 막음면의 안쪽 점은 이웃 평균으로 펴 둠
        for p in new: N.p[idx[p]] = np.mean([N.p[idx[o]] for o in nb_[p]], 0)

    # ---- 고르게 펴기: 고정하지 않은 점만 이웃 평균으로 옮긴 뒤 표면으로 되돌림
    P = np.array(N.p); Q = np.array(N.q); qm = np.array(N.m); n = len(P)
    free = np.setdiff1d(np.arange(n), np.array(sorted(fixed)))
    e_ = np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]], Q[:, [3, 0]]]); e_ = np.unique(np.sort(e_, 1), axis=0)
    half = np.zeros(n, bool); half[[v for p, v in ids.items() if p[2] == KT + .5]] = True
    wt = np.where(half[e_[:, 0]] != half[e_[:, 1]], .42, 1.0)          # 칸이 줄어드는 줄이 다른 줄만큼 넓어지게
    deg = np.bincount(e_[:, 0], wt, n) + np.bincount(e_[:, 1], wt, n)
    P[free] = project(unit(P[free] - O))
    for it in range(140):
        s = np.stack([np.bincount(e_[:, 0], wt * P[e_[:, 1], a], n) + np.bincount(e_[:, 1], wt * P[e_[:, 0], a], n) for a in range(3)], 1)
        T = P[free] * .4 + s[free] / deg[free, None] * .6
        P[free] = project(unit(T - O), np.linalg.norm(T - O, axis=1))
    P[free, 0][np.abs(P[free, 0]) < 1e-6] = 0
    for key in ('eyeL', 'eyeR'):                             # 눈구석의 아주 작은 접힘도 풂
        chain = seat[key][5][::-1]; R = np.array([P[r][:, :2] + [CX, 0] for r in chain] + [P[seat[key][6]][:, :2] + [CX, 0]]); R2 = _untangle(R, R, .25)
        for i in range(1, len(chain)):
            q_ = np.abs(R2[i] - R[i]).max(1) > 1e-6; P[np.array(chain[i])[q_]] = S(R2[i][q_])
    to3 = lambda p: H(p[:, 0] + CX, p[:, 1], p[:, 2])
    v = to3(P)
    m = Mesh(v, Q, mat='skin_face', name='head'); m.asis = True      # 칸 수를 여기서 정했으므로 더 줄이지 않음
    m.tm, m.mats = np.repeat(qm, 2), ['skin_face', 'mouth_in'] + ['skin_rim'] * TRACK + ['neck']
    if volume(m) < 0:
        m.flip()

    # ---- 표정: 눈꺼풀과 입술이 실제로 움직임
    D = {}

    def move(name, ids_, xy, dz=0.0, fn=None):
        """정면 px 자리 xy 로 (겉면을 따라) 옮김"""
        t = (fn or S)(xy, dz) if fn else S(xy, dz)
        d = D.setdefault(name, np.zeros((n, 3)))
        d[ids_] = to3(t) - v[ids_]
    for key in ('eyeL', 'eyeR'):
        s, ne, e, c, out, rings, per0 = seat[key]
        half = ne // 2; tag = 'L' if s < 0 else 'R'
        top = np.arange(ne) <= half; top[0] = False; top[half] = False
        xl = _mx(e, s)[:, 0]                                 # 화면 왼쪽 눈 기준 x
        shut = {}
        for nm, c_ in SEAM.items():                          # 위 점 k 와 아래 점 ne-k 가 같은 자리로 모임
            t_ = curve(np.array(c_), half + 1); t_ = _mx(np.concatenate([t_[:-1], t_[::-1][:-1]]), s)
            shut[nm] = t_ - e
        room_ = np.maximum(e[(-np.arange(ne)) % ne][:, 1] - e[:, 1], 0)      # 아래 눈꺼풀까지 남은 높이
        dr = np.zeros((ne, 2)); dr[top, 1] = np.minimum(lid_drop(xl[top]), .72 * room_[top])
        dr[top, 1] = np.minimum(dr[top, 1], np.maximum(e[half, 1] + .3 * np.abs(e[top, 0] - e[half, 0]) - e[top, 1], 0))      # 바깥 눈구석보다 아래로 꺾이지 않게
        wide = np.zeros((ne, 2)); a = np.sin(np.pi * np.arange(ne) / half); wide[:, 1] = np.where(a > 0, -3.2 * np.abs(a) ** .8, 1.0 * np.abs(a))
        chain = [rings[-1 - i] for i in range(len(rings))]
        up_ = (1, .94, .74, .46, .20)                        # 고리마다 따라가는 정도: 위, 아래
        dn_ = {'happy': (1, .13, .10, .06, .02)}; dn0 = (1, .55, .30, .14, .05)
        low = np.arange(ne) > half; corner = (np.arange(ne) % half) == 0
        lids = {}
        for nm, tb_ in lid_names(tag):
            lids[nm] = np.zeros((ne, 2)); lids[nm][:, 1] = np.where(low, lid_shift(tb_, xl, True), lid_shift(tb_, xl)); lids[nm][corner, 1] = lid_shift(tb_, xl[corner])
        for nm, sh in ((f'blink_{tag}', shut['blink']), (f'happy_{tag}', shut['happy']), ('half', dr), ('surprise', wide), *lids.items()):
            away = smooth(0, 2.5, (sh * out).sum(1))         # 눈꺼풀이 눈 바깥쪽으로 가는 자리는 둘레 고리도 함께 따라감 (고리를 넘어가 접히지 않게)
            # 감은 눈의 양끝: 고리를 '감긴 선을 일정한 폭으로 둘러싼 모양'에 맞춤 (끝이 뾰족하게 꺾여도 면이 접히지 않게)
            wrap = None
            if nm[:5] in ('blink', 'happy'):
                rim = e + sh; tg = unit(np.gradient(rim[:half + 1], axis=0)); nu = np.stack([tg[:, 1], -tg[:, 0]], 1); nu *= -np.sign(nu[:, 1:2])
                kk_ = np.arange(ne); ur = np.where(kk_ <= half, kk_, ne - kk_); dr_ = nu[ur] * np.where(low, -1, 1)[:, None]
                far = np.minimum(ur, half - ur); ends = np.where((ur <= half // 2)[:, None], -tg[0], tg[half]); dr_ = unit(np.where(corner[:, None], ends, dr_ + ends * np.interp(far, [1, 2, 3], [.35, .1, 0])[:, None]))
                near = np.interp(far, range(7), (1, .92, .72, .46, .24, .08, 0)) if hi else np.interp(far, range(5), (1, .85, .5, .2, 0))
                # 첫 고리만 그 모양에 맞추고, 바깥 고리들은 안쪽 고리와 바깥 틀 사이에서 이웃 평균으로 자연스럽게 따라가게 품
                R0 = [P[r][:, :2] + [CX, 0] for r in chain] + [P[per0][:, :2] + [CX, 0]]
                U = [sh * np.where(low, dn_.get(nm[:5], dn0)[i], up_[i])[:, None] for i in range(len(chain))] + [np.zeros((ne, 2))]
                U[1] = U[1] + (rim + dr_ * 1.5 - R0[1] - U[1]) * near[:, None]
                wl = lambda a, b: 1 / np.maximum(np.linalg.norm(a - b, axis=1), .5)[:, None]
                for _ in range(200):
                    for i in range(2, len(chain)):
                        a_, b_, c_, d_ = wl(R0[i], R0[i - 1]), wl(R0[i], R0[i + 1]), wl(R0[i], np.roll(R0[i], 1, 0)), wl(R0[i], np.roll(R0[i], -1, 0))
                        U[i] = (a_ * U[i - 1] + b_ * U[i + 1] + c_ * np.roll(U[i], 1, 0) + d_ * np.roll(U[i], -1, 0)) / (a_ + b_ + c_ + d_)
                fit = _untangle([a + b for a, b in zip(R0, U)], R0, .25)
                wrap = lambda i: fit[i]
            for i, r in enumerate(chain):
                fd = dn_.get(nm[:5], dn0)[i]
                f = np.where(low, fd, np.where(corner, (up_[i] + fd) / 2, up_[i]))
                f = (f + (np.maximum(f, up_[i]) - f) * away)[:, None]
                xy = P[r][:, :2] + [CX, 0]
                to = xy + sh * f
                if wrap and i:
                    to = wrap(i)
                move(nm, r, to)
            for kk, cur, off, dz in post:
                if kk == key and off == 0.0:
                    xy = e + sh; t = np.concatenate([xy - [CX, 0], (ball(xy[:, 0] - CX, xy[:, 1]) + dz)[:, None]], 1)
                    D[nm][cur] = to3(t) - v[cur]
    # 입: 입술 선의 움직임을 둘레 살로 고르게 퍼뜨림. 퍼뜨리는 계산이 선형이라, 표정·말하는 입·페이스 트래킹을 겹쳐 더해도 한 모양을 크게 지은 것과 같아 살이 접히지 않음
    nm_, k, slit, rings, per0, up, dn = seat['mouth']
    cx_ = lambda c_: curve(np.array(c_), k + 1); lipr = np.array(rings[-1]); inner_ = [cur for kk, cur, _, _ in post if kk == 'mouth']; sp = S(slit)
    hold = np.zeros(n, bool); hold[[i for key in ('eyeL', 'eyeR') for r in seat[key][5] for i in r]] = True      # 눈둘레는 그대로
    hold |= np.hypot(P[:, 0] / 6.5, (P[:, 1] - 279.4) / 6.5) < 1                                                  # 코끝도 그대로
    hold |= (np.hypot(P[:, 0] / 44, (P[:, 1] - 305) / 40) > 1) | (P[:, 2] > 822) | (P[:, 1] > 334) | (np.abs(P[:, 0]) > .84 * w_(np.clip(P[:, 1], Y0, Y1)))      # 얼굴 윤곽은 그대로
    hold[list(nk)] = True                                    # 목도 그대로
    near_ = lambda p: (np.minimum(np.hypot(*(p - sp[0, :2]).T), np.hypot(*(p - sp[k, :2]).T)) + 2) ** -2.0      # 입꼬리에 가까운 살일수록 입꼬리와 한 덩어리로
    spread = _spread(P[:, :2], Q[qm == 0], lipr, np.flatnonzero(hold), near_); move_ = {}

    def mouth(name, sh, field=None):
        """sh: 입술 고리의 점마다 옮길 양 [2k, 2]. field: 볼·턱처럼 살이 따로 움직이는 몫 (점 -> 옆, 아래, 앞)"""
        g = (lambda p: np.stack(np.broadcast_arrays(*field(p)), 1)) if field else (lambda p: np.zeros((len(p), 3)))
        a_ = g(sp); f1 = g(P); f1[:, :2] += spread(sh - a_[:, :2])
        for cur in (lipr, *inner_): f1[cur] = np.concatenate([sh, a_[:, 2:]], 1)      # 입술 안쪽 테두리는 입술 선과 똑같이
        move_[name] = f1
    for name, (tp, bt) in {**OPENED, **{a: (b[0], b[0]) for a, b in CLOSED.items()}}.items():
        t_, b_2 = cx_(tp)[::-1], cx_(bt)[::-1]
        tgt = np.concatenate([t_[:-1], b_2[::-1][:-1]])
        gap_ = np.where(up, -.07, np.where(dn, .07, 0)); mouth(name, tgt + np.stack([0 * gap_, gap_], 1) - slit)
    if TRACK:                                                # 페이스 트래킹: 입술과 볼·턱의 살
        nil = np.zeros((k + 1, 2)); lip = track.lips(cx_(LIPS), {a: (cx_(b), cx_(c_)) for a, (b, c_) in OPENED.items()})
        for name in dict.fromkeys([*lip, *track.FIELDS]):
            U, L_, _ = lip.get(name, (nil, nil, 0))
            mouth(name, np.concatenate([U[::-1][:-1], L_[:-1]]), (lambda p: track.field(name, p[:, 0], p[:, 1], p[:, 2])) if name in track.FIELDS else None)
    # 겹쳐 쓰일 만한 묶음 전부에서 살이 접히지 않게 모든 모양의 살을 함께 조금씩 고침 (입술 선은 그대로)
    names_ = list(move_); W_ = np.array([[c_.get(q_, 0.0) for q_ in names_] for c_ in blends(names_)])
    use = ~hold & (P[:, 2] < 822); use[lipr] = True; Tq = np.concatenate([Q[qm == 0][:, [0, 1, 2]], Q[qm == 0][:, [0, 2, 3]], Q[qm == 0][:, [1, 2, 3]], Q[qm == 0][:, [1, 3, 0]]]); nk_ = np.zeros(n, bool); nk_[list(nk)] = True; near = use[Tq].any(1) & (P[Tq][:, :, 2] < 830).all(1) & ~nk_[Tq].any(1)
    ids_ = np.unique(Tq[near]); back = np.full(n, -1); back[ids_] = np.arange(len(ids_)); lock = np.ones(len(ids_)); lock[hold[ids_]] = 0; lock[back[lipr]] = 0
    U_ = _settle(P[ids_, :2], back[Tq[near]], np.stack([move_[q_][ids_, :2] for q_ in names_]), W_, lock)
    for q_, u_ in zip(names_, U_): move_[q_][ids_, :2] = u_
    for name, f1 in move_.items():
        q0 = P[:, :2] + [CX, 0] + (move_['JawOpen'][:, :2] if name == 'MouthClosed' else 0); q1 = q0 + f1[:, :2]      # 옮긴 만큼 얼굴 곡면을 따라 깊이도 바꿈. 입 다물기는 늘 벌린 턱과 함께 쓰이므로 벌린 자리에서부터 셈
        D[name] = np.concatenate([f1[:, :2] * [1, -1], (f1[:, 2] - (front_d(q1[:, 0], q1[:, 1]) - front_d(q0[:, 0], q0[:, 1])) * smooth(845, 820, P[:, 2]))[:, None]], 1) / 100
    m.morph = alias({a: d for a, d in D.items()})
    # 사각형마다 접히지 않는 쪽 대각선을 고름: 평소와 모든 표정(절반만 움직였을 때도)에서 두 삼각형이 더 나란한 쪽
    states = [m.v] + [m.v + d * f for d in m.morph.values() for f in (.5, 1)]

    def flat(q):
        lo = np.ones(len(q))
        for p in states:
            a, b, c, d = (p[q[:, i]] for i in range(4)); n1, n2 = np.cross(b - a, c - a), np.cross(c - a, d - a)
            l1, l2 = np.linalg.norm(n1, axis=1), np.linalg.norm(n2, axis=1); ok = np.minimum(l1, l2) > 4e-6
            lo = np.where(ok, np.minimum(lo, (n1 * n2).sum(1) / np.maximum(l1 * l2, 1e-15)), lo)
        return lo
    r = np.roll(m.q, -1, 1); k = flat(r) > flat(m.q) + .02; m.q[k] = r[k]

    # ---- 텍스처 좌표: 앞면은 정면 그대로, 옆·뒤는 피부색만 있는 가장자리
    side = np.clip((P[:, 2] - 826) / 22, 0, 1)
    x = np.where(P[:, 2] > 847, np.sign(P[:, 0] + 1e-9) * 99, P[:, 0] * (1 - side) + np.sign(P[:, 0]) * 97 * side)
    m.neck = np.zeros(n); m.neck[list(nk)] = list(nk.values())
    vy = np.where((P[:, 2] > 847) | (m.neck > .05), 338.5, P[:, 1])      # 뒤쪽과 목은 맨 아랫줄(순수한 피부색)
    m.uv = np.stack([(x + 100) / 200, (vy - 115) / 225], 1)
    # ---- 만화풍 음영: 눈두덩·코에 얼룩이 지지 않게 앞면은 눈·코·입이 없는 곡면의 법선을 씀
    N0 = normals(m)
    e = .8
    gx = [(inside(P[:, 0] + (a == 0) * e, P[:, 1] + (a == 1) * e, _s(P) + (a == 2) * e, True) - inside(P[:, 0] - (a == 0) * e, P[:, 1] - (a == 1) * e, _s(P) - (a == 2) * e, True)) for a in range(3)]
    N1 = unit(np.stack([gx[0], -gx[1], -gx[2]], 1))
    k = (1 - smooth(.80, .95, np.abs(P[:, 0]) / np.maximum(w_(np.clip(P[:, 1], Y0, Y1)), 1))) * smooth(150, 185, P[:, 1]) * smooth(331, 318, P[:, 1]) * (P[:, 2] < 830)
    k = .86 * k * (1 - .75 * np.exp(-(P[:, 0] / 10) ** 2 - ((P[:, 1] - 279) / 11) ** 2))      # 코는 옆에서 윤곽선이 살아나게 실제 법선을 더 씀
    m.nrm = unit(N0 * (1 - k[:, None]) + N1 * k[:, None])
    # 외곽선: 눈구멍과 입 언저리에는 그리지 않음
    a = np.abs(P[:, 0]) - 46
    ln = np.where(P[:, 2] < 835, smooth(1.0, 1.28, np.hypot(a / 25.5, (P[:, 1] - 264.5) / 19.5)), 1.0)
    ln *= np.clip(1 - 1.25 * np.exp(-(np.maximum(np.abs(np.abs(P[:, 0]) - 9.5) - 1.5, 0) / 3.2) ** 2 - (np.maximum(np.abs(P[:, 1] - 279) - 9, 0) / 6) ** 2), 0, 1)      # 콧방울 옆 골 (정면에서 줄이 보이지 않게)
    ln *= np.clip(1 - 1.2 * np.exp(-(np.maximum(np.abs(np.abs(P[:, 0]) - 17.5) - 2, 0) / 2.5) ** 2 - (np.maximum(np.abs(P[:, 1] - 304) - 3, 0) / 2.5) ** 2), 0, 1)      # 입꼬리 바깥: 웃을 때 접히며 점이 찍히지 않게
    if TRACK: ln *= np.where(P[:, 2] < 835, smooth(1.0, 1.35, np.hypot(P[:, 0] / 24, (P[:, 1] - 305) / 14)), 1.0)      # 입 둘레 전체: 여러 변형이 겹치면 접히며 선이 비칠 수 있음
    ln[seat['mouth'][3][-1]] = 0
    r = seat['mouth'][3][-2]; ln[r] = smooth(8, 3, np.abs(P[r, 0]))
    inner = np.unique(np.concatenate([c_ for _, c_, _, _ in post] + [Q[qm == 1].ravel()])); ln[inner] = 0
    ln = ln * (1 - smooth(.86, .97, m.neck))                 # 목둘레 속으로 들어가는 끝
    m.line = ln
    m.px = P
    tr = m.tri(); a, b, c = (P[tr[:, i]] for i in range(3))
    print('얼굴 면', len(Q), '점', n)
    return m


def _s(P):
    """점 P 와 같은 방향의, 눈·코·입이 없는 곡면 위 깊이 (앞면이 아니면 그대로)"""
    x, y = P[:, 0], np.clip(P[:, 1], Y0, Y1)
    return np.where((P[:, 2] < 830) & (np.abs(x) < .97 * w_(y)), _plain(np.clip(x, -.97 * w_(y), .97 * w_(y)), y), P[:, 2])


# ---------------------------------------------------------------- 얼굴에 얹는 얇은 닫힌 판
LAYER = 0.30                                                 # 눈썹·속눈썹·입선 층의 두께(px)


def lay(P2, off, col=None, morphs=None, uv=None, on=on_face, thick=LAYER, **kw):
    """정면 px 격자 -> 곡면에 얹힌 얇은 닫힌 판. off: 점마다 다르게 줄 수 있음. morphs: 이름 -> (격자, off) 또는 격자"""
    two = lambda g, o: (on(g[..., 0], g[..., 1], o), on(g[..., 0], g[..., 1], o - thick))
    F, K = two(P2, off)
    m = shell(F, K, uv=uv, **kw)
    fz = lambda A: np.cross(A[1:, 1:] - A[:-1, :-1], A[1:, :-1] - A[:-1, 1:])[..., 2].sum()
    z = [fz(F)] + [fz(two(*(t if isinstance(t, tuple) else (t, off)))[0]) for t in (morphs or {}).values()]
    if z[int(np.argmax(np.abs(z)))] < 0:                     # 펼쳐졌을 때 앞을 보도록
        m.flip()
    f = unit(on(P2[..., 0], P2[..., 1], 1.0) - on(P2[..., 0], P2[..., 1], 0.0)).reshape(-1, 3)
    m.nrm = np.concatenate([f, -f])
    if col is not None:
        c = np.asarray(col, float).reshape(-1, 3)
        m.col = np.concatenate([c, c])
    base = np.concatenate([F.reshape(-1, 3), K.reshape(-1, 3)])
    for k, t in (morphs or {}).items():
        a, b = two(*(t if isinstance(t, tuple) else (t, off)))
        m.morph[k] = np.concatenate([a.reshape(-1, 3), b.reshape(-1, 3)]) - base
    return m


def strip3(P2, off, morphs, col, th=.36, **kw):
    """휘어 접힌 띠(속눈썹): 두께를 띠 면의 실제 법선 방향으로 줌"""
    def grid3(t):
        A = ahead(t[0][..., 0], t[0][..., 1], t[1])
        n = unit(np.cross(np.gradient(A, axis=1), np.gradient(A, axis=0)))
        return A, n
    A, n = grid3((P2, off)); sg = np.sign((n * [0, .5, 1.0]).sum()) or 1.0
    two = lambda t: (lambda a, b: (a + b * sg * th / 200, a - b * sg * th / 200))(*grid3(t))
    F, K = two((P2, off))
    m = shell(F, K, **kw)
    if volume(m) < 0:
        m.flip()
    m.nrm = np.concatenate([(n * sg).reshape(-1, 3), -(n * sg).reshape(-1, 3)])
    c = np.asarray(col, float).reshape(-1, 3); m.col = np.concatenate([c, c])
    base = np.concatenate([F.reshape(-1, 3), K.reshape(-1, 3)])
    for k, t in morphs.items():
        a, b = two(t); m.morph[k] = np.concatenate([a.reshape(-1, 3), b.reshape(-1, 3)]) - base
    return m


per = lambda a, b: a if DETAIL >= .45 else b                 # 눈의 칸 수: (웹과 MMD, VRChat). 지을 때 정하고 더 줄이지 않음 (변을 하나씩 줄이면 칸이 제각각이 됨)


def dish(p, q, nr):
    """원판을 사각형 칸으로: 가운데는 가로 p x 세로 q 칸의 네모 격자, 그 둘레는 고리 nr 겹. 변이 넷이 아닌 점은 네모의 네 귀퉁이뿐. 앞쪽 2(p+q) 점이 둘레
    -> 사각형, 둘레 점의 각도, 점마다 (세로 가운데 줄인지, 가로 가운데 줄인지), 이웃 행렬"""
    n = 2 * (p + q); at = lambda r, i: r * n + i % n; k = nr * n; I = np.full((p + 1, q + 1), -1)
    side = [(i, 0) for i in range(p)] + [(p, j) for j in range(q)] + [(p - i, q) for i in range(p)] + [(0, q - j) for j in range(q)]
    for t, ij in enumerate(side): I[ij] = at(nr, t)          # 네모의 둘레 = 가장 안쪽 고리
    k += n
    for i in range(1, p):
        for j in range(1, q): I[i, j] = k; k += 1
    Q = [(at(r, i), at(r, i + 1), at(r + 1, i + 1), at(r + 1, i)) for r in range(nr) for i in range(n)] + [(I[i, j], I[i + 1, j], I[i + 1, j + 1], I[i, j + 1]) for i in range(p) for j in range(q)]
    A = np.zeros((k, k)); mid = np.zeros((k, 2), bool)
    for f in Q:
        for x, y in zip(f, f[1:] + f[:1]): A[x, y] = A[y, x] = 1
    if p % 2 == 0: mid[np.r_[I[p // 2], [at(r, t) for r in range(nr) for t in (p // 2, p + q + p // 2)]].astype(int), 0] = True
    if q % 2 == 0: mid[np.r_[I[:, q // 2], [at(r, t) for r in range(nr) for t in (p + q // 2, -(q // 2))]].astype(int), 1] = True
    return np.array(Q), (np.arange(n) + q / 2) * 2 * np.pi / n, mid, np.diag(A.sum(1)) - A


def fill(line, net):
    """dish 의 칸을 닫힌 선 line(촘촘한 점) 안에 펼침. 선의 가로세로 한가운데가 기준: 둘레 점은 거기서 고른 각도로 뻗은 자리, 가운데를 지나는 가로줄과 세로줄은 곧고, 나머지 점은 이웃의 평균 자리"""
    _, th, mid, L = net; lo, hi = line.min(0), line.max(0); c, h = (lo + hi) / 2, (hi - lo) / 2; u = (line - c) / h; a = np.arctan2(u[:, 1], u[:, 0]); o = np.argsort(a); n = len(th)
    at = lambda t: np.interp(t, a[o], np.hypot(*u[o].T), period=2 * np.pi)[:, None] * np.stack([np.cos(t), np.sin(t)], 1); r = at(th); d = at(th + np.pi / n) - (r + np.roll(r, -1, 0)) / 2; r = r + (d + np.roll(d, 1, 0)) / 4      # 점 사이를 곧게 이으면 늘 안쪽으로만 깎이므로, 깎이는 양의 절반만큼 바깥에 놓아 안팎으로 나눔 (같은 칸 수로 오차가 절반)
    X = np.zeros((len(L), 2)); X[:n] = r
    for k in (0, 1): hold = mid[:, k].copy(); X[hold, k] = 0; hold[:n] = True; X[~hold, k] = np.linalg.solve(L[np.ix_(~hold, ~hold)], -L[np.ix_(~hold, hold)] @ X[hold, k]) if (~hold).any() else 0
    return c + h * X


def disc_plate(A, net, off, thick, uv=None, morphs=None, on=on_ball, **kw):
    """net(dish) 의 칸으로 된 점 A 를 곡면 위에 닫힌 판으로. morphs: 이름 -> 옮긴 점 또는 (옮긴 점, 그 표정에서의 앞뒤 자리)"""
    Q, r = net[0], np.arange(len(net[1])); N = len(A); two = lambda A, o: np.concatenate([on(A[:, 0], A[:, 1], o), on(A[:, 0], A[:, 1], o - thick)]); s = np.roll(r, -1); v = two(A, off)
    m = Mesh(v, np.concatenate([Q, Q[:, BACK] + N, np.stack([s, r, r + N, s + N], 1)]), uv=np.concatenate([uv(A)] * 2) if uv else None, **kw)
    if volume(m) < 0: m.flip()
    f = unit(on(A[:, 0], A[:, 1], 1.0) - on(A[:, 0], A[:, 1], 0.0)); m.nrm = np.concatenate([f, -f])
    for k, t in (morphs or {}).items(): m.morph[k] = two(*(t if isinstance(t, tuple) else (t, off))) - v
    return m


def oval(c, ax, ay): t = np.linspace(0, 2 * np.pi, 240, endpoint=False); return np.asarray(c, float) + np.stack([np.cos(t) * ax, np.sin(t) * ay], 1)


def ladder(top, bot, n, k):
    """두 선 사이의 고른 격자 [k 줄, n 칸막이, 2]. 0 번 줄이 bot. 칸막이는 가운데 줄을 따라 고른 간격으로 서고, 두 선을 되도록 짧고 곧게 가로지름"""
    N = 260; a, b = curve(top, N), curve(bot, N); D = np.linalg.norm(a[:, None] - b[None], axis=2) + .02; C = np.full((N, N), np.inf); F = np.zeros((N, N), int); C[0, 0] = 0
    for i in range(N):                                       # 두 선의 점을 차례대로 짝지을 때 가로지르는 길이의 합이 가장 작은 길
        for j in range(N):
            if i or j: o = ((C[i - 1, j] + .5 * D[i, j]) if i else np.inf, (C[i, j - 1] + .5 * D[i, j]) if j else np.inf, (C[i - 1, j - 1] + D[i, j]) if i and j else np.inf); F[i, j] = int(np.argmin(o)); C[i, j] = o[F[i, j]]
    i = j = N - 1; P = [(i, j)]
    while i or j: f = F[i, j]; i, j = i - (f != 1), j - (f != 0); P.append((i, j))
    P = np.array(P[::-1], float) / (N - 1); s = np.linspace(0, 1, 600); u = P.sum(1) / 2; P = np.stack([np.interp(s, u, P[:, 0]), np.interp(s, u, P[:, 1])], 1); w = np.hanning(121); w /= w.sum()      # 짝을 부드럽게 폄 (양 끝은 그대로)
    P = np.stack([np.convolve(np.r_[2 * x[0] - x[60:0:-1], x, 2 * x[-1] - x[-2:-62:-1]], w, 'valid') for x in P.T], 1); P = (P - P[0]) / (P[-1] - P[0]); m = (curve(top, ts=P[:, 0]) + curve(bot, ts=P[:, 1])) / 2; l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(m, axis=0), axis=1))]; at = np.interp(np.linspace(0, 1, n) * l[-1], l, s); G = []
    for c, q in ((top, P[:, 0]), (bot, P[:, 1])):            # 깎이는 양의 절반만큼 바깥에 놓음 (fill 과 같음). 양 끝은 그대로
        p, h = curve(c, ts=np.interp(at, s, q)), curve(c, ts=np.interp((at[1:] + at[:-1]) / 2, s, q)); d = h - (p[1:] + p[:-1]) / 2; p[1:-1] += (d[1:] + d[:-1]) / 4; G.append(p)
    w = np.linspace(0, 1, k)[:, None, None]; return G[1] * (1 - w) + G[0] * w


def eye_parts(s):
    """한쪽 눈 -> {부위: [메시]}"""
    tag = 'L' if s < 0 else 'R'                              # 화면 기준 왼쪽/오른쪽
    out = {k: [] for k in ('white', 'iris', 'light', 'lash', 'brow')}
    side = lambda **k: {(f'{a}_{tag}' if a in ('blink', 'happy') else a): b for a, b in k.items()}

    def put(g, off, morphs, **kw):
        return lay(_mx(g, s), off, morphs={k: ((_mx(t[0], s), t[1]) if isinstance(t, tuple) else _mx(t, s)) for k, t in morphs.items()}, **kw)
    even = lambda p, n: curve(np.concatenate([p, p[:1]]), n + 1)[:-1]
    # --- 흰자: 눈구멍보다 조금 크게. 가장자리는 눈꺼풀 뒤로 들어감. 칸은 흰자의 한가운데를 기준으로 (눈동자도 제 한가운데를 기준으로)
    e = _loop(OPEN_TOP, OPEN_BOT, 400); net = dish(6, 4, per(2, 1)); A = fill(e + unit(e - EYE_O) * 4.2, net)
    uv = lambda A: np.stack([(_mx(A, s)[:, 0] - 274) / 54, (A[:, 1] - 240) / 48], -1)
    out['white'].append(disc_plate(_mx(A, s), net, 0.0, 1.6, uv, mat='eye_white', name=f'eye_white_{tag}'))
    # --- 눈동자: 위쪽은 눈꺼풀 뒤로 이어짐
    net = dish(*per((6, 8, 1), (4, 6, 1))); A = fill(even(np.array([(305.3, 242.6), (309.8, 243.5)] + IRIS_R + IRIS_L[-2::-1] + [(300.8, 243.5)]), 400), net)
    uv = lambda A: np.stack([(_mx(A, s)[:, 0] - 289.5) / 64 + (0 if s < 0 else 0.5), (A[:, 1] - 245) / 38], -1)
    sm = lambda z: _mx(np.array([305.5, 263.5]) + (A - [305.5, 264]) * z, s)
    out['iris'].append(disc_plate(_mx(A, s), net, 0.9, .3, uv, morphs={'surprise': sm(.76), **({n_ + track.SIDE[tag]: sm(z_) for n_, z_ in track.IRIS.items()} if TRACK else {})}, mat='iris', name=f'iris_{tag}'))
    # --- 하이라이트 (양쪽 모두 화면 위쪽 가운데)
    dot = lambda k: dish(k, k, 0); c = np.array([306.1, 253.2]); net = dot(per(4, 3)); G = fill(oval(c, 3.35, 3.85), net)
    out['light'].append(disc_plate(_mx(G, s), net, 1.35, .3, morphs={'surprise': _mx(np.array([305.5, 264]) + (G - [305.5, 264]) * [.9, .86], s), 'half': _mx(G + [0, 7.5], s),
        **{k: _mx(c + d + (G - c) * q, s) for k, d, q in (('eye_angry', np.array([0, 5.6]), .86), ('eye_sad', np.array([0, 6.4]), 1.0), ('eye_fun', np.array([0, 1.6]), 1.0), ('eye_wet', np.array([-.4, 3.0]), 1.36))}}, mat='eye_light', name=f'eye_light_{tag}'))
    # 눈물이 고인 눈의 반짝임 둘: 평소에는 아주 작게 흰자 속에 숨어 있음
    for i, (cx, cy, ax, ay, k) in enumerate(((299.6, 270.6, 3.5, 2.7, per(4, 3)), (312.2, 266.6, 1.7, 1.7, per(3, 2)))):
        c1 = np.array([cx, cy]); net = dot(k); G = fill(oval(c1, ax, ay), net)
        out['light'].append(disc_plate(_mx(c1 + (G - c1) * .05, s), net, -.8, .2, morphs={'eye_wet': (_mx(G, s), 1.35)}, mat='eye_light', name=f'eye_wet{i}_{tag}'))

    # --- 속눈썹: 눈꺼풀 가장자리에 붙어 앞으로 뻗은 굵은 윗선 + 바깥 아래로 꺾인 가닥 + 짧은 가닥 둘
    dark, brown = rgb('#15100f'), rgb('#5c2620')
    nl, K = per(24, 16), 4                               # 칸막이 수, 폭 쪽 줄 수 (칸이 네모에 가깝게)
    S = ladder(LASH_TOP, LASH_BOT, nl, K); rows = np.linspace(0, 4, K)
    ts = np.linspace(0, 1, nl)
    half = 2.45 * np.sin(np.pi * np.clip(ts, 0, 1)) ** 0.62 + 0.06

    def along(c, th, ts_=ts, k=K):
        p = curve(c, ts=ts_)
        t = unit(np.gradient(p, axis=0))
        nrm = np.stack([t[:, 1], -t[:, 0]], 1)
        if nrm[len(p) // 2, 1] > 0:
            nrm = -nrm                                       # 위쪽(py 감소)을 향하게
        w_k = np.linspace(-1, 1, k)[:, None, None]
        return p[None] + nrm[None] * (th[:, None] if np.ndim(th) else th) * w_k
    # 맨 앞줄은 눈알 쪽으로 접혀 들어가 아래에서 봐도 눈꺼풀 두께가 드러나지 않음
    ends = np.sin(np.pi * np.clip(ts, 0, 1)) ** .7
    tuck = lambda g: np.concatenate([g[:1] - np.stack([0 * ts, .25 * ends], -1)[None], g], 0)
    high = lambda a, *b: np.r_[a, np.interp(rows, range(5), b)][:, None]      # 줄마다 뜬 높이: 접힌 줄, 그 뒤로 아래 -> 위
    jut = high(0, .8, 1.7, 2.6, 3.5, 4.3) * (.22 + .78 * ends)[None] + .3; jut[0] = .4 - 3.5 * ends      # 접힌 줄은 양 끝에서도 다음 줄(.476)보다 낮게. 높으면 끝에서 앞뒤 면이 꼬여 뒤집혀 보임
    flat = high(.5, .8, 1.5, 2.2, 2.9, 3.4) * (.35 + .65 * ends)[None]
    up = S.copy(); up[..., 1] -= 3.2 * np.sin(np.pi * ts) ** 0.8
    drop = S.copy(); drop[..., 1] += lid_drop(S[..., 0])
    mix = np.clip(smooth(281, 272, S[..., 0]) * 0.75 + smooth(315, 323, S[..., 0]) * 0.8, 0, 1); mix = np.concatenate([mix[:1], mix], 0)
    st = side(blink=(tuck(along(SHUT, half)), flat), happy=(tuck(along(GLAD, half * 1.05)), flat), surprise=(tuck(up), jut), half=(tuck(drop), jut))
    slide = lambda G, nm, k=1.0: np.stack([G[..., 0], G[..., 1] + k * lid_shift(nm, G[..., 0])], -1)
    st.update({nm: (tuck(slide(S, t_)), jut) for nm, t_ in lid_names(tag)})
    out['lash'].append(strip3(_mx(tuck(S), s), jut, {k: (_mx(g, s), o) for k, (g, o) in st.items()}, lerp(dark, brown, mix[..., None]), mat='lash', name=f'lash_upper_{tag}'))
    # 갈라져 나오는 가닥의 뿌리는 굵은 선 바로 뒤에 숨김 (두 격자가 서로 뚫고 엇갈리지 않게)
    fine = [curve(r_, 200) for r_ in np.stack([S[..., 0], S[..., 1], jut[1:]], -1)]; fine = np.concatenate([fine[i] * (1 - w) + fine[i + 1] * w for i in range(K - 1) for w in np.linspace(0, 1, 9)])
    under = lambda G: fine[np.linalg.norm(G[..., None, :] - fine[:, :2], axis=-1).argmin(-1), 2] - .5      # 점마다 굵은 선의 가장 가까운 곳보다 조금 낮은 높이
    nw = per(8, 6); W2 = ladder(WEDGE_OUT, WEDGE_IN, nw, 3); t2 = np.linspace(0, 1, nw)
    flick = lambda a, b, th: along([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.5), b], th * (1 - t2) + 0.05, t2, 3)
    sh = flick((276.5, 264.6), (269.0, 267.4), 1.5)
    gl = flick((275.5, 264.8), (268.2, 266.0), 1.4)
    dn = W2.copy(); dn[..., 1] += 0.8
    mix = smooth(256, 262, W2[..., 1])
    ow = lerp(np.clip(under(W2), .3, 1.3), 1.3 * (1 - .3 * t2)[None], smooth(.12, .5, t2)[None])
    out['lash'].append(put(W2, ow, side(blink=(sh, 1.9), happy=(gl, 1.9), surprise=(dn, ow), half=(W2 + [0, .5], ow), **{nm: (slide(W2, t_), ow) for nm, t_ in lid_names(tag)}), col=lerp(dark, brown, mix[..., None]), on=ahead, mat='lash', name=f'lash_outer_{tag}'))
    for i, (a, b) in enumerate(SPIKES):
        ns = per(5, 4); G = ladder(a, b, ns, 2); t3 = np.linspace(0, 1, ns)
        if i == 0:
            s1, s2 = ((283.5, 268.6), (277.6, 270.6)), ((281.5, 259.6), (275.0, 257.4))
        else:
            s1, s2 = ((317.5, 268.3), (321.5, 268.8)), ((318.0, 261.5), (322.4, 262.0))
        mk = lambda pq: along([pq[0], ((pq[0][0] + pq[1][0]) / 2, (pq[0][1] + pq[1][1]) / 2), pq[1]], 0.75 * (1 - t3) + 0.04, t3, 2)
        u2 = G.copy(); u2[..., 1] -= 2.0
        d2 = G.copy(); d2[..., 1] += lid_drop(G[..., 0])
        so = under(G) + smooth(0, 1, t3)[None]               # 굵은 선의 윗가장자리 뒤에서 갈라져 나감
        out['lash'].append(put(G, so, side(blink=(mk(s1), 2.4), happy=(mk(s2), 2.4), surprise=(u2, so), half=(d2, so), **{nm: (slide(G, t_), so) for nm, t_ in lid_names(tag)}), col=np.repeat(dark[None], G.shape[0] * G.shape[1], 0), on=ahead, mat='lash', name=f'lash_tip{i}_{tag}'))
    # 쌍꺼풀 선
    tc = np.linspace(0, 1, per(10, 7))
    C = along(CREASE, 0.52 * np.sin(np.pi * np.clip(tc, 0.02, 0.98)) ** 0.7 + 0.04, tc, 2)
    cr = lambda y: np.stack([C[..., 0] - 3, C[..., 1] + y], -1)
    out['lash'].append(put(C, 0.6 if DETAIL >= .5 else 1.5, side(blink=cr(9), happy=cr(5.5), surprise=cr(-3.2), half=cr(5.5), eye_angry=slide(C, 'eye_angry', .75), eye_sad=slide(C, 'eye_sad', .8), eye_fun=slide(C, 'eye_fun', .7), **{nm: slide(C, t_, .7) for nm, t_ in lid_names(tag)[len(LIDS):]}), col=np.repeat(rgb('#d6a49c')[None], C.shape[0] * C.shape[1], 0), mat='line_soft', name=f'crease_{tag}'))

    # --- 눈썹
    tb = np.linspace(0, 1, per(16, 12))
    th = 0.66 * np.sin(np.pi * np.clip(tb * 0.96 + 0.02, 0, 1)) ** 0.55 + 0.08
    Bz = along(BROW, th, tb, 2)
    mv = lambda dy_, tilt=0.0: np.stack([Bz[..., 0], Bz[..., 1] + dy_ + tilt * (Bz[..., 0] - 300) / 20], -1)
    out['brow'].append(put(Bz, 1.1, side(blink=mv(1.6), happy=mv(-2.6), surprise=mv(-6.0), half=mv(1.2), brow_angry=along(BROW_ANGRY, th * 1.55, tb, 2), brow_sad=along(BROW_SAD, th * 1.35, tb, 2), brow_up=mv(-5.5), brow_down=mv(4.2), **({n_ + track.SIDE[tag]: track.brow(n_, Bz) for n_ in track.BROWS} if TRACK else {})), col=np.repeat(rgb('#3b4680')[None], Bz.shape[0] * Bz.shape[1], 0), mat='brow', name=f'brow_{tag}'))
    return out


# ---------------------------------------------------------------- 입
LO = .95 if TRACK else .5                                    # 입술 선이 살에서 뜬 높이(px). 여러 변형이 겹치는 VRChat 판은 조금 더 띄움


def mouth_parts():
    """입술 선, 벌린 입의 테두리, 윗니, 혀. 입안 벽은 머리 메시에 이어져 있음"""
    n = 41 if DETAIL > .8 else 37 if DETAIL >= .5 else 25     # 경량판은 입술 고리의 점(18칸, 12칸)과 자리가 겹치게
    t = np.linspace(0, 1, n)

    def ribbon2(c, th, k=3):
        p = curve(c, ts=t)
        d = unit(np.gradient(p, axis=0))
        nr = np.stack([d[:, 1], -d[:, 0]], 1)
        w = np.linspace(-1, 1, k)[:, None, None]
        return p[None] + nr[None] * np.broadcast_to(th, (n,))[None, :, None] * w

    edge = np.abs(t - 0.5) * 2
    th0 = 0.10 + 0.52 * smooth(0.10, 0.9, edge) * (1 - 0.35 * smooth(0.965, 1.0, edge))
    th1 = np.full(n, 0.72) * (1 - 0.6 * smooth(0.94, 1.0, edge))
    line0 = ribbon2(LIPS, th0)
    dark, soft = rgb('#4b2a26'), rgb('#ecc9bf')
    col = lerp(soft, dark, smooth(0.15, 0.75, edge)[None, :, None]).repeat(3, 0)
    M = {k: (np.repeat(curve(tp, ts=t)[None], 3, 0), LO - 1.0) for k, (tp, _) in OPENED.items()}
    M.update({k: ribbon2(c, th0 * w) for k, (c, w) in CLOSED.items()})
    r0 = curve(LIPS, ts=t); lip = track.lips(r0, {a: (curve(b, ts=t), curve(c, ts=t)) for a, (b, c) in OPENED.items()}) if TRACK else {}
    M.update({k: (line0 + U + w * (r0 - line0), LO + .5 - 1.5 * w) for k, (U, _, w) in lip.items()})      # 벌어질수록 다문 선은 테두리 뒤로 숨음
    out = [lay(line0, LO + .5, on=ahead, col=col, morphs=M, mat='mouth_line', name='mouth_line')]
    c0 = curve(LIPS, ts=t)[None]
    rep = lambda q, n_: np.repeat(curve(q, ts=t)[None], n_, 0)
    # 벌린 입의 테두리: 평소에는 두께 0
    hid = np.repeat(c0, 3, 0) + np.array([[[0, .03]], [[0, 0]], [[0, -.03]]])
    for i, (off, name) in ((1, (LO, 'mouth_lower')), (0, (LO - .04, 'mouth_upper'))):
        M = {k: (ribbon2(q[i], np.full(n, .72) * (.8 if k == 'mouth_u' else 1) if k in ROUND else th1), LO) for k, q in OPENED.items()}
        M.update({k: (rep(q, 3), LO - .1) for k, (q, _) in CLOSED.items()})
        if i:                                                # ω 입은 가운데까지 진한 선으로
            M['mouth_cat'] = (ribbon2(CLOSED['mouth_cat'][0], th1 * .66), LO + .55)
            M['mouth_angry'] = (ribbon2(CLOSED['mouth_angry'][0], th1 * .78), LO + .55); M['mouth_sad'] = (ribbon2(CLOSED['mouth_sad'][0], th1 * .62), LO + .55)
        M.update({k: (hid + A[i] + A[2] * (ribbon2(LIPS, th1) - r0), off) for k, A in lip.items()})
        out.append(lay(hid, off, on=ahead, col=np.repeat(dark[None], 3 * n, 0), morphs=M, mat='mouth_line', name=name))
    # 윗니: 윗입술 바로 뒤의 휜 띠
    a = np.linspace(-1, 1, res(21, 11)); b = np.linspace(0, 1, 4)[:, None]
    T = np.stack(np.broadcast_arrays(CX + 10.4 * a, 306.3 - 2.9 * np.abs(a) ** 2 - 2.6 * smooth(.55, 1, np.abs(a)) - 5.6 * b), -1)
    out.append(lay(T, -4.6, on=ahead, thick=1.6, morphs={'mouth_o': T - [0, 3.4], 'mouth_u': T - [0, 3.4], 'mouth_gasp': T - [0, 7.0], 'mouth_sorrow': T - [0, 3.0], 'mouth_open': T - [0, 3.2], 'mouth_laugh': np.stack([CX + (T[..., 0] - CX) * 1.62, T[..., 1] - .8], -1), **({'JawOpen': T - [0, 3.0], **{f'LipFunnel{a}{b}': T - [0, 1.2] for a in ('Upper', 'Lower') for b in ('Left', 'Right')}, **{a + b: T + [0, 1.3] for a in ('MouthUpperUp', 'MouthLowerDown') for b in ('Left', 'Right')}} if TRACK else {})}, mat='teeth', name='teeth'))
    # 혀
    m = ellipsoid((0, 0, 0), (1, 1, 1), 20, res(12, 8), mat='tongue', name='tongue')
    x, y = CX + 8.6 * m.v[:, 0], 317.0 - 5.6 * m.v[:, 1]
    m.v = H(x, y, front_d(np.full(len(x), CX), np.full(len(x), 312.0)) + 11.0 - 6.0 * m.v[:, 2])
    m = orient(m)
    if TRACK:
        p = np.stack([m.v[:, 0] * 100, CHIN - (m.v[:, 1] - CH) * 100, NECK_D - m.v[:, 2] * 100], 1); m.morph = {k: H(q[:, 0] + CX, q[:, 1], q[:, 2]) - m.v for k, q in track.tongue(p).items()}
    out.append(m)
    return out


def build():
    """얼굴 파츠. 오브젝트 수: 머리 1, 흰자 2, 눈동자(하이라이트 포함) 2, 속눈썹(쌍꺼풀 포함) 2, 눈썹 2, 입(이·혀 포함) 1"""
    out = {'head': [head_mesh()], 'eye_white': [], 'iris': [], 'lash': [], 'brow': [], 'mouth': [join(mouth_parts(), 'mouth')]}
    for s in (-1, 1):
        e = eye_parts(s)
        for g in e.values():
            for q in g: alias(q.morph)
        t = 'R' if s < 0 else 'L'                            # 이름은 캐릭터 기준 왼쪽/오른쪽
        out['eye_white'].append(join(e['white'], 'eye_white_' + t))
        out['iris'].append(join(e['iris'] + e['light'], 'iris_' + t))
        out['lash'].append(join(e['lash'], 'eyelash_' + t))
        out['brow'].append(join(e['brow'], 'eyebrow_' + t))
        for k in ('eye_white', 'iris', 'lash', 'brow'): out[k][-1].asis = True      # 칸 수를 여기서 정했으므로 더 줄이지 않음
    return out
