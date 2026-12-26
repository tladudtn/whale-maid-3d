"""몸의 모양(음함수)과 색, 꼬리. 몸의 칸은 figure.py 가 이 모양 위에 짬"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import lattice
import solid
from geo import *
from paint import Canvas

S = KY / 100                                                 # 몸 1px 의 실제 길이(세로)
SX = KX / 100                                                # 가로·앞뒤
NECK_R = .178                                                # 목 반지름: 원본의 목/얼굴 폭 비율(18~19%)


def B3(dx, y, d):
    return B(CX + dx, y, d)


# ---------------------------------------------------------------- 옷에 쓰는 단면 쌓기·팔 따라가기
def ring(rows, nu=48, mat='skin', name='m', col=None, power=2.0, amp=None):
    """rows: [y, 반폭x, 앞깊이, 뒤깊이, 중심 dx, 중심 d (,지수)] (원본 px). a=0 정면, + 캐릭터 왼쪽. 양 끝은 solid.close 가 막음"""
    rows = np.asarray(rows, float)
    a = np.linspace(-np.pi, np.pi, nu + 1)
    s, c = np.sin(a), np.cos(a)
    P = []
    for i, r in enumerate(rows):
        p = r[6] if len(r) > 6 else power
        k = 1.0 if amp is None else amp(a, i / (len(rows) - 1))
        x = np.sign(s) * np.abs(s) ** (2 / p) * r[1] * k
        d = np.where(c > 0, -np.abs(c) ** (2 / p) * r[2], np.abs(c) ** (2 / p) * r[3]) * k
        P.append(B(CX + r[4] + x, r[0], r[5] + d))
    P = np.array(P)
    P[:, -1] = P[:, 0]
    U = np.broadcast_to((a + np.pi) / (2 * np.pi), P.shape[:2])
    V = np.broadcast_to(np.linspace(0, 1, len(rows))[:, None], P.shape[:2])
    m = grid(P, uv=np.stack([U, V], -1), mat=mat, name=name)
    if col is not None:
        m.col = np.broadcast_to(np.asarray(col, float), (len(m.v), 3)).copy()
    ax = np.array([P[..., 0].mean(), 0, P[..., 2].mean()])
    if (normals(m) * ((m.v - ax) * [1, 0, 1])).sum() < 0:
        m.flip()
    return m


def dense(rows, n):
    """단면 몇 개를 부드럽게 채움"""
    r = np.array([list(q) + [2.0] * (7 - len(q)) for q in rows], float)
    k = np.concatenate([[0], np.cumsum(np.maximum(np.abs(np.diff(r[:, 0])), 1e-3))])
    return PchipInterpolator(k / k[-1], r)(np.linspace(0, 1, n))


SH, EL, WR = np.array([71, 394, 860.]), np.array([95, 459, 866.]), np.array([148, 575, 863.])


def arm_axis(t):
    """어깨 -> 손목 중심선 (dx, y, d)"""
    return curve([SH, (82.5, 424, 864), EL, (119.5, 515, 867), WR], ts=np.atleast_1d(t))


def arm_frame(t, s):
    """중심선 위의 (점, 축, 바깥쪽, 앞쪽) 3D"""
    t = np.atleast_1d(t)
    p = arm_axis(t)
    e = 1e-3
    q = arm_axis(np.clip(t + e, 0, 1)) - arm_axis(np.clip(t - e, 0, 1))
    P = B(CX + p[:, 0] * s, p[:, 1], p[:, 2])
    T = unit(B(CX + q[:, 0] * s, q[:, 1], q[:, 2]) - B(CX, 0, 0))
    F = np.array([0, 0, 1.0]) - T * T[:, 2:3]
    F = unit(F)
    O = np.cross(T, F)
    O *= np.sign(O[:, :1]) * s
    return P, T, O, F


ARM_L = 201 * S                                              # 어깨~손목 길이


def limb(ts, radii, s, nu=32, mat='skin', name='arm', col=None, amp=None, uvbox=(0, 0, 1, 1)):
    """팔 중심선을 따라가는 통. radii: 각 위치 반지름(px)"""
    ts = np.asarray(ts, float)
    P, T, O, F = arm_frame(np.clip(ts, 0, 1), s)
    P = P + T * ((np.maximum(ts - 1, 0) + np.minimum(ts, 0)) * ARM_L)[:, None]
    r = np.asarray(radii, float)[:, None]
    a = np.linspace(-np.pi, np.pi, nu + 1)
    k = np.ones((len(ts), nu + 1)) if amp is None else amp(a[None], np.arange(len(ts))[:, None] / (len(ts) - 1))
    G = P[:, None] + (O[:, None] * np.cos(a)[None, :, None] + F[:, None] * np.sin(a)[None, :, None]) * (r * k)[..., None] * SX
    G[:, -1] = G[:, 0]
    U = np.broadcast_to((a + np.pi) / (2 * np.pi), G.shape[:2]); V = np.broadcast_to(np.linspace(0, 1, len(ts))[:, None], G.shape[:2])
    x0, y0, x1, y1 = uvbox
    m = grid(G, uv=np.stack([x0 + (x1 - x0) * U, y0 + (y1 - y0) * V], -1), mat=mat, name=name)
    ax = P[np.repeat(np.arange(len(ts)), nu + 1)]
    if (normals(m) * (m.v - ax)).sum() < 0:
        m.flip()
    if col is not None:
        m.col = np.broadcast_to(np.asarray(col, float), (len(m.v), 3)).copy()
    return m


# ---------------------------------------------------------------- 몸 음함수
TORSO = [(352, 30, 25, 27, 0, 852), (361, 50, 34, 38, 0, 852), (373, 59, 46, 44, 0, 851), (400, 61, 60, 46.5, 0, 849), (425, 60, 66.5, 48, 0, 848), (452, 56, 61.5, 47.5, 0, 847),
         (478, 54.5, 59.5, 46, 0, 847), (505, 57, 60.5, 48, 0, 848), (540, 67, 64, 56, 0, 850), (575, 74, 64.5, 61, 0, 852), (606, 76, 60, 61.5, 0, 853), (634, 70, 50, 54, 0, 854), (656, 50, 36, 40, 0, 855), (668, 26, 20, 22, 0, 855)]
FX = 54.0                                                    # 다리 중심 (좌우 px)
LEG = [(600, 34, 40, 43, 36, 854), (632, 37.5, 39.5, 41, 38.5, 855), (662, 35.0, 35.5, 37, 42.5, 854.5), (700, 31.2, 30.6, 31.0, 48, 853.8), (745, 27.8, 26.8, 26.4, 52.2, 853.5), (780, 27.0, 26.2, 26.0, 54.6, 857), (805, 26.2, 25.2, 25.4, 55.2, 859.5),
       (832, 24.2, 22.8, 24.0, 54.4, 859), (854, 21.0, 20.4, 21.0, FX, 858), (872, 18.0, 18.4, 18.2, FX, 858.6), (886, 16.6, 17.4, 15.4, FX, 859.6), (898, 16.2, 17.0, 14.8, FX, 861), (910, 13, 13, 13, FX, 861)]
FOOT = 928.6                                                 # 발바닥 높이: 구두 밑창(통굽) 두께만큼 바닥에서 떠 있음
WAIST_Y, LEG_Y = 572.0, 681.0                                # 속옷 경계 (바지 쪽은 drawers.py 의 속바지가 덮음)
ARM_O = (397.0, 857.0, 34.0, 28.0, 33.0, 50.5)               # 진동둘레: 가운데 (높이, 깊이), 반지름 (세로, 앞, 뒤), 안쪽 끝 (가로)
NECK_O = (852.0, 33.5, 35.0, 31.0)                           # 목둘레: 가운데 깊이, 반지름 (옆, 앞, 뒤)


def neckline(x, d):
    """위에서 내려다본 목둘레 타원까지의 거리(px). 안쪽(목) < 0"""
    e = d - NECK_O[0]; return (np.hypot(x / NECK_O[1], e / np.where(e < 0, NECK_O[2], NECK_O[3])) - 1) * 33


def _table(rows):
    r = np.array(rows, float)
    y = np.linspace(r[0, 0], r[-1, 0], 400)
    return y, PchipInterpolator(r[:, 0], r[:, 1:])(y)


def _loft(tab, x, y, d):
    """단면을 쌓은 모양까지의 거리(가로 px 단위 어림)"""
    ty, v = tab
    q = np.clip(y, ty[0], ty[-1])
    hw, fd, bd, cx, cd = (np.interp(q, ty, v[:, i]) for i in range(5))
    e, w = x - cx, d - cd
    z = np.where(w < 0, fd, bd)
    k = np.sqrt((e / hw) ** 2 + (w / z) ** 2)
    g = np.sqrt((e / hw ** 2) ** 2 + (w / z ** 2) ** 2)
    r = np.where(k > 1e-6, k * (k - 1) / np.maximum(g, 1e-9), -np.minimum(hw, z))
    dy = np.abs(y - q) * (KY / KX)
    return np.where(dy > 0, np.sqrt(np.maximum(r, 0) ** 2 + dy ** 2) + np.minimum(r, 0) * 0, np.maximum(r, -40))


T_TORSO, T_LEG = _table([(r[0], r[1] - 2.0 * float(smooth(385, 418, r[0]) * smooth(520, 470, r[0])), *r[2:]) for r in TORSO]), _table(LEG)      # 겨드랑이 아래 옆구리는 살짝 들어감


LONGH = 1.20                                                 # 손가락 방향으로 길게
HAND_K = 1.14                                                # 손 크기


def hand_frame():
    P, T, O, F = arm_frame(np.array([1.0]), 1)
    w = P[0] + T[0] * 10 * S
    f = unit(np.array([.70, -.71, .06]))                     # 손가락 방향: 바깥으로 살짝 벌어진 아래쪽
    n = np.array([.68, .66, -.30]); n = unit(n - f * (n @ f))   # 손등
    z = np.cross(f, n)
    z = z if z[2] > 0 else -z                                # 앞쪽(검지·엄지)
    return w, T[0], f, n, z


NECK_AX = ((0, 300, 849.2), (0, 366, 853.4))                 # 목의 축: 위로 갈수록 살짝 앞으로


def trunk(q, x, y, d, u):
    """몸통. 목 옆에서 어깨 끝까지 한 줄로 내려오는 경사(승모근, 빗장뼈)를 더해 팔과 만나는 자리에 턱이 없음"""
    o = _loft(T_TORSO, x, y, d) * u
    o = smin(o, sd_capsule(q, B3(12, 353.5, 856), B3(44, 371.5, 858), 8.6 * u, 13.2 * u), 5 * u)
    return smin(o, sd_capsule(q, B3(36, 376, 856), B3(68.5, 393, 860), 16.6 * u, 18.4 * u), 6 * u)


def upper_arm(q, u):
    """어깨부터 손목까지의 팔"""
    t = np.linspace(0, 1.03, 9)
    ax = arm_axis(np.clip(t, 0, 1))
    r = np.interp(t, [0, .12, .3, .5, .72, .9, 1.03], [19.2, 19.0, 17.8, 17.2, 16.0, 13.9, 12.2]) * u      # 손목으로 갈수록 가늘게 (팔 끝이 손등에 턱을 만들지 않게)
    A = B(CX + ax[:, 0], ax[:, 1], ax[:, 2])
    arm = None
    for i in range(len(t) - 1):
        e = sd_capsule(q, A[i], A[i + 1], r[i], r[i + 1])
        arm = e if arm is None else np.minimum(arm, e)
    return arm


def _q(p): q = np.array(p, float); q[:, 0] = np.abs(q[:, 0]); return q, q[:, 0] / SX, SOLE - q[:, 1] / S, NECK_D - q[:, 2] / SX


def trunk_sdf(p):
    """팔을 뺀 몸통·목·다리 (좌우 대칭이라 |x| 로 계산)"""
    q, x, y, d = _q(p); u = SX
    o = smin(trunk(q, x, y, d, u), _loft(T_LEG, x, y, d) * u, 12 * u)      # 안쪽 허벅지는 살짝 붙음
    return smin(o, sd_capsule(q, B3(*NECK_AX[0]), B3(*NECK_AX[1]), NECK_R * 1.0, NECK_R * 1.05), 12 * u)


def leg_sdf(p):
    """다리 하나와 발 (발가락은 figure.py 의 통)"""
    q, x, y, d = _q(p); return foot_sdf(q, _loft(T_LEG, x, y, d) * SX, SX)


def arm_sdf(p, thumb=True):
    """어깨부터 손바닥과 엄지까지 (손가락 넷은 figure.py 의 통)"""
    q = _q(p)[0]; u = SX; arm = upper_arm(q, u)
    # 손
    w, T, f, n, z = hand_frame()
    h = u * HAND_K
    L = lambda a, b, c: w + (f * a * LONGH + n * b + z * c) * h
    M = np.stack([f, n, z], 1)
    ph = np.array([11.0 * LONGH, 6.7, 14.0]) * h
    k = (q - L(10.9, 0, 0)) @ M                              # 손바닥: 손가락 뿌리(손가락뼈가 시작하는 자리) 조금 앞에서 끝남
    hand = sd_ellipsoid(k, (0, 0, 0), ph * [1.02, 1.0, 1.0])
    hand = smin(hand, sd_box(k, (.6 * h, 0, 0), ph * [.80, .84, .92], 5.0 * h), 3 * h)
    hand = smin(hand, sd_capsule(q, w - T * 12 * h, L(6, 0, 0), 10.2 * h, 10.0 * h), 12 * h)
    pad = lambda c, r: sd_ellipsoid((q - L(*c)) @ M, (0, 0, 0), np.array(r) * h)      # 손바닥 살: 엄지 두덩, 새끼 두덩, 손가락 밑 볼록살, 가운데는 살짝 오목하게
    hand = smin(hand, np.minimum(pad((6.4, -4.7, 6.8), (8.0 * LONGH, 4.4, 5.6)), pad((6.0, -4.5, -7.4), (9.0 * LONGH, 4.0, 4.9))), 2.4 * h)
    for zz in (10.3, 3.6, -3.3, -9.8): hand = smin(hand, pad((15.4, -3.5, zz * .96), (3.3 * LONGH, 3.9, 3.3)), 1.8 * h)
    e = pad((10.6, -11.7, -.8), (6.2 * LONGH, 5.7, 5.8)); k_ = np.maximum(2.6 * h - np.abs(hand + e), 0) / (2.6 * h); hand = np.maximum(hand, -e) + k_ * k_ * 2.6 * h * .25
    th = [L(*c) for c in THUMB]
    e = smin(sd_capsule(q, th[0], th[1], 5.6 * h, 4.6 * h), sd_capsule(q, th[1], th[2], 4.6 * h, 3.7 * h), 1.5 * h)
    return smin(arm, smin(hand, e, 4.0 * h) if thumb else hand, 9 * h)


THUMB = ((7.5, -3.0, 10.6), (15.2, -8.0, 17.6), (24.0, -14.0, 20.4))      # 엄지의 축 (손뼈 틀)


def body_sdf(p):
    """p: 월드 좌표"""
    q, u = _q(p)[0], SX
    o = smin(trunk_sdf(p), arm_sdf(p), 13 * u)
    pit = sd_ellipsoid(q, B3(63.5, 440, 864), np.array([8.5, 30, 22]) * u)      # 겨드랑이의 오목한 자리
    o = np.maximum(o, -pit) + np.maximum(5 * u - np.abs(o + pit), 0) ** 2 / (5 * u) * .25
    return foot_sdf(q, o, u)


# 발가락: (이름, 뿌리 (가로, 깊이), 끝 (가로, 깊이), 반지름). 가로는 발 가운데에서 바깥쪽 +, px
TOES = [('엄지', (-9.2, 822.0), (-10.9, 804.8), 6.3), ('둘째', (-1.0, 820.5), (-1.7, 803.6), 4.45), ('셋째', (5.2, 821.5), (5.5, 805.8), 4.1), ('넷째', (10.8, 824.0), (11.9, 809.4), 3.85), ('새끼', (15.4, 828.0), (16.9, 814.8), 3.45)]


def foot_sdf(q, o, u):
    """발: 뒤꿈치, 발등, 발볼(엄지 쪽·새끼 쪽), 안쪽 아치, 복사뼈. 발가락은 toes() 가 따로 만듦. o: 다리까지의 거리, u: 1px"""
    g = lambda a, b, c: B3(FX + a, b, c); e3 = lambda *r: np.array(r) * u; el = lambda c, r: sd_ellipsoid(q, g(*c), e3(*r))
    ft = el((0, 912.0, 864.2), (15.2, 17.6, 14.6))                                                                          # 뒤꿈치
    ft = smin(ft, sd_capsule(q, g(0, 898, 854.5), g(-.6, 915.5, 829), 15.0 * u, 10.8 * u), 9 * u)                             # 발등
    ft = smin(ft, sd_capsule(q, g(3.4, 917.5, 862), g(4.8, 919, 830), 11.6 * u, 10.4 * u), 6 * u)                             # 바깥쪽 옆선
    ball = smin(el((-8.8, 919.6, 824.5), (10.4, 9.8, 11.6)), el((9.6, 921.0, 829.0), (9.8, 8.4, 11.4)), 9 * u)                # 발볼
    ft = smin(ft, ball, 8 * u)
    for a, y, d in ((-13.4, 884.5, 857.0), (13.6, 887.5, 861.0)): ft = smin(ft, el((a, y, d), (4.0, 6.0, 5.6)), 7 * u)        # 복사뼈
    o = smin(o, ft, 7 * u)
    arch = el((-19.0, 936.0, 846.0), (20.5, 18.5, 18.5)); h = np.maximum(6 * u - np.abs(o + arch), 0) / (6 * u); o = np.maximum(o, -arch) + h * h * 6 * u * .25      # 안쪽 아치
    fl = (SOLE - FOOT) * S - q[:, 1]; k = 1.6 * u; h = np.maximum(k - np.abs(o - fl), 0) / k                                     # 바닥에 닿는 자리는 평평하게, 모서리는 둥글게
    return np.where(q[:, 1] < (SOLE - 870) * S, np.maximum(o, fl) + h * h * k * .25, o)


SKIN_C, BLUSH = rgb('#feefe9'), rgb('#f9cfc5')


def palm_w(v):
    """손바닥 쪽의 혈색 (0~1): 두덩과 손가락 밑 볼록살"""
    w, T, f, n, z = hand_frame(); h = SX * HAND_K; q = (np.stack([np.abs(v[:, 0]), v[:, 1], v[:, 2]], 1) - w) / h; a, b, c = q @ f / LONGH, q @ n, q @ z
    g = lambda a0, c0, ra, rc, k: k * np.exp(-((a - a0) / ra) ** 2 - ((c - c0) / rc) ** 2)
    s = g(6.4, 7.4, 5.6, 4.6, .46) + g(6.2, -8.2, 6.6, 3.8, .42) + sum(g(15.6, zz * .96, 2.4, 2.8, .42) for zz in (10.3, 3.6, -3.3, -9.8))
    return np.clip(s, 0, .52) * smooth(-1.2, -4.6, b) * ((a > -6) & (np.abs(v[:, 0]) > 100 * SX))


def cuff_w(v):
    """손목부터 손바닥 가운데까지 (0~1). 소매 끝이 손에 드리우는 그늘의 경계를 고르게 할 자리"""
    w, T, f, n, z = hand_frame(); a = (np.stack([np.abs(v[:, 0]), v[:, 1], v[:, 2]], 1) - w) @ f / (SX * HAND_K * LONGH); return smooth(-34, -24, a) * smooth(17, 10, a) * (np.abs(v[:, 0]) > 100 * SX)


def skin_col(v):
    """몸의 살색: 발과 손바닥에 옅은 홍조"""
    w = palm_w(v)[:, None]; return foot_col(v) * (1 - w) + BLUSH * w


def foot_col(v):
    """발의 살색: 뒤꿈치, 발볼, 복사뼈, 발바닥에 옅은 홍조"""
    x, y, d = np.abs(v[:, 0]) / SX - FX, SOLE - v[:, 1] / S, NECK_D - v[:, 2] / SX; p = np.stack([x, y, d], 1)
    w = sum(k * np.exp(-(((p - np.array(c)) / np.array(r)) ** 2).sum(1)) for c, r, k in (((0, 917, 878), (11, 9, 8), .62), ((-9, 929, 823), (8, 5, 8), .55), ((9, 929, 829), (7, 5, 7), .45), ((0, 929, 864), (9, 5, 9), .5), ((16.5, 887.5, 861), (4, 5, 5), .4), ((-16.5, 884.5, 857), (4, 5, 5), .4)))
    return SKIN_C * (1 - np.clip(w, 0, .7)[:, None]) + BLUSH * np.clip(w, 0, .7)[:, None]


# 손가락: 이름 -> (가로 자리, 길이, 끝이 벌어지는 정도, 뿌리 굵기, 끝 굵기). 뼈(rig.py)도 이 값을 씀
FINGERS = {'index': (10.6, 22.0, 1.7, 4.05, 3.65), 'middle': (3.7, 24.6, .5, 4.15, 3.75), 'ring': (-3.4, 23.2, -.7, 4.05, 3.65), 'little': (-10.1, 18.8, -2.0, 3.75, 3.35)}


def finger_joints(nm):
    """손뼈 틀에서 본 관절 넷 (첫째, 둘째, 셋째 마디의 시작과 손끝). 왼손, 월드 좌표"""
    zz, ln, sp, *_ = FINGERS[nm]; w, T, f, n, z = hand_frame(); h = SX * HAND_K; L = lambda a, b, c: w + (f * a * LONGH + n * b + z * c) * h
    return np.array([L(16.5, .6, zz), L(16.5 + ln * .42, .3, zz + sp * .4), L(16.5 + ln * .72, -.5, zz + sp * .7), L(16.5 + ln + 3.4, -1.8, zz + sp)])


def nail(f, c, sd, fw, up, r, k, name, hl=.62, hw=.60, sag=.30, col='#f8ccc6', line=.3 if DETAIL >= .45 else 0.0):
    """손발톱: 손가락 겉면을 따라 휜 모서리 둥근 판. f: 손가락의 거리 함수, c: 축 위의 가운데, sd·fw·up: 옆·끝·바깥 방향, sag: 손끝 너머로 뻗은 자리가 처지는 정도
    칸은 눈동자처럼 네모 격자 하나 (한 점에 몰리는 부채꼴 없음). 앞뒤 두 장이 둘레의 점을 함께 써서 닫힘. 둘레는 살 바로 위에, 뒷장은 살 속에 묻힘"""
    a, b, lip = (3, 3, .055) if DETAIL >= 1 else (2, 2, .09); s, t = np.meshgrid(np.linspace(-1, 1, a + 1), np.linspace(-1, 1, b + 1)); p, q = 2.6, 1 - 2 ** (-1 / 2.6); x, y = hw * s * (1 - q * t ** 2), hl * t * (1 - q * s ** 2)      # 네모의 네 변이 모서리 둥근 네모(|x|^p + |y|^p = 1)의 둘레에 놓이게
    at = lambda h: c + r * (sd * x[..., None] + fw * y[..., None] + up * h[..., None]); H_ = np.linspace(1.5, 0, 151); d = np.stack([f(at(np.full(x.shape, h)).reshape(-1, 3)).reshape(x.shape) for h in H_]); skin = H_[np.argmax(d < 0, 0)] * (d < 0).any(0)
    base = np.maximum(skin, np.sqrt(1 - x ** 2) - .04 - sag * np.maximum(y, 0) ** 2); edge = np.zeros(x.shape, bool); edge[[0, -1]] = True; edge[:, [0, -1]] = True
    m = shell(k(at(base + np.where(edge, lip, lip + .07))), k(at(base + np.where(edge, lip, -.30))), mat='skin', name=name); m = orient(m); m.col = np.repeat(rgb(col)[None], len(m.v), 0); m.line = np.full(len(m.v), line)
    every = lambda n: dict.fromkeys(('web', 'mmd', 'vrc'), tuple(range(n + 1))); m.how = dict(cols=every(a), lines=every(b), pinch=True); return m      # 칸 수를 지을 때 정함


# 손금 (손뼈 틀에서 본 (손끝 쪽, 엄지 쪽) 자리, 굵기): 엄지 두덩을 도는 선과 손가락 밑을 지나는 선. 가까이 봐야 보일 만큼 옅게
CREASE = [([(13.0, 9.4), (11.8, 6.0), (9.4, 3.3), (6.2, 1.8), (3.2, 1.4)], 1.0), ([(12.0, -9.6), (12.9, -5.8), (13.4, -1.6), (13.9, 2.2)], .8)]
PANT = (552.0, 704.0, 851.0)                                 # 속바지 그림이 덮는 높이, 둘레 각도를 재는 중심 깊이
PALM = (-2.0, 19.0, -16.0, 16.0)                              # 손바닥 그림이 덮는 자리 (손끝 쪽 처음·끝, 엄지 쪽 처음·끝)


def tex_palm():
    """손금 그림: 흰 바탕(색을 바꾸지 않음)에 부드럽고 양 끝이 가는 선"""
    a0, a1, c0, c1 = PALM; c = Canvas(c0, a0, c1, a1, 14, bg='#ffffff')
    for pts, k in CREASE:
        p = [(y, x) for x, y in pts]
        for wd, al in ((2.8, .13), (1.6, .16), (.8, .18)): c.stroke(p, wd * k, '#f4d3cb', al, taper=True, n=48)
    return c.png()


def march(f, lo, hi, cell, coarse=4):
    """성긴 격자로 표면 근처를 찾고 그 근처만 촘촘히 계산하는 등위면 추출. x 는 0 이 격자면에 놓임"""
    from scipy.ndimage import zoom
    from skimage.measure import marching_cubes
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    C = cell * coarse
    n0 = np.ceil((hi - lo) / C).astype(int) + 1
    nx = int(np.ceil(max(-lo[0], hi[0]) / C)); lo[0] = -nx * C; n0[0] = 2 * nx + 1
    ax = [lo[i] + np.arange(n0[i]) * C for i in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1)
    c0 = f(G.reshape(-1, 3)).reshape(n0)
    n1 = (n0 - 1) * coarse + 1
    fine = zoom(c0, n1 / n0, order=1, grid_mode=False).astype(np.float32)
    assert fine.shape == tuple(n1)
    near = np.abs(c0) < C * 1.9
    mask = np.zeros(n1, bool)
    I = np.argwhere(near)
    r = np.arange(-coarse, coarse + 1)
    for dx in r:
        for dy in r:
            for dz in r:
                J = I * coarse + [dx, dy, dz]
                J = J[((J >= 0) & (J < n1)).all(1)]
                mask[J[:, 0], J[:, 1], J[:, 2]] = True
    K = np.argwhere(mask)
    for a in range(0, len(K), 400000):
        k = K[a:a + 400000]
        fine[k[:, 0], k[:, 1], k[:, 2]] = f(lo + k * cell)
    v, t, _, _ = marching_cubes(fine, 0.0, spacing=(cell,) * 3, gradient_direction='ascent')
    return v + lo, t


def grad(f, x, e):
    return np.stack([f(x + d) - f(x - d) for d in np.eye(3) * e], -1) / (2 * e)


def settle(f, v, cell, n=6):
    """점을 표면(f=0)으로 옮김. 오목한 골에서는 기울기가 0 에 가까우므로 한 번에 움직이는 거리를 제한"""
    for _ in range(n):
        g = grad(f, v, cell * .5)
        st = g * (f(v) / np.maximum((g * g).sum(-1), .3))[:, None]
        L = np.linalg.norm(st, axis=1, keepdims=True)
        v = v - st * np.minimum(1, .6 * cell / np.maximum(L, 1e-9))
    return v


def neck_line(th, y0, n, under=2.8):
    """목 둘레 방향 th(0 앞, + 왼쪽)마다, 높이 y0(방향마다)에서 속옷 목둘레선 바로 아래까지 살 겉면을 따라 내려가는 점 [방향, n, (dx, y, d)] (px). n: 점 수, 또는 내려간 정도 (0~1) 들
    몸의 음함수를 그대로 따라가므로 얼굴 메시의 목이 몸과 정확히 이어짐. under: 목둘레선을 지나 천 밑으로 들어가는 길이"""
    y = np.arange(318.0, 376.0, .25); A, Yg = np.meshgrid(th, y, indexing='ij'); c = NECK_AX[0][2] + (NECK_AX[1][2] - NECK_AX[0][2]) * (Yg - NECK_AX[0][1]) / (NECK_AX[1][1] - NECK_AX[0][1])
    at = lambda r: (np.sin(A) * r, c - np.cos(A) * r); f = lambda r: body_sdf(B3(at(r)[0].ravel(), Yg.ravel(), at(r)[1].ravel())).reshape(A.shape)
    r = np.arange(6.0, 72.0, 1.0); G = np.stack([f(np.full(A.shape, k)) for k in r]); k = np.argmax(G > 0, 0); lo, hi = r[np.maximum(k - 1, 0)], r[k]      # 축에서 바깥으로 나가며 처음 만나는 겉면
    lo, hi = np.broadcast_to(lo, A.shape).copy(), np.broadcast_to(hi, A.shape).copy()
    for _ in range(18): m = (lo + hi) / 2; i = f(m) < 0; lo, hi = np.where(i, m, lo), np.where(i, hi, m)
    x, d = at(lo); at_ = np.linspace(0, 1, n) if np.ndim(n) == 0 else np.array(n, float); out = np.zeros((len(th), len(at_), 3)); F = neckline(np.abs(x), d) - under
    for i in range(len(th)):
        e = np.argmax(F[i] > 0); assert F[i, e] > 0, '목둘레선을 못 만남'
        P = np.stack([x[i], y, d[i]], 1)[(y >= y0[i]) & (np.arange(len(y)) <= e)]; q = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); out[i] = np.stack([np.interp(at_ * q[-1], q, P[:, j]) for j in range(3)], 1)
    return out


def cloth_field(p):
    """속옷 영역(> 0, 가로 px 단위): 목둘레·진동둘레·바지 끝"""
    x, y, d = np.abs(p[:, 0]) / SX, SOLE - p[:, 1] / S, NECK_D - p[:, 2] / SX
    neck = neckline(x, d)
    # 민소매: 어깨 끝을 감싸는 타원 모양 진동둘레. 그 바깥과 팔은 살
    q = np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1)
    e = d - ARM_O[1]; hole = (np.hypot((y - ARM_O[0]) / ARM_O[2], e / np.where(e < 0, ARM_O[3], ARM_O[4])) - 1) * 30
    hole = -smin(-hole, x - ARM_O[5], 8.0)                   # 등과 가슴 쪽은 x 로 끊어 세로로 곧은 선
    arm = smin(hole, (upper_arm(q, SX) - trunk(q, x, y, d, SX)) / SX * .8 + 2.0, 5.0)
    leg = (LEG_Y - y) * KY / KX
    return np.minimum(np.minimum(neck, arm), leg), y


def shade_field(p):
    """치마 그늘 경계용 높이(물결 포함), 다리 여부"""
    y = SOLE - p[:, 1] / S
    x = np.abs(p[:, 0]) / SX
    return y - 10.0 - 3.2 * np.sin((x - FX) * .16 + p[:, 2] * 9), (y > 690) & (x < 110)


# ---------------------------------------------------------------- 꼬리
# 기본 자세: 정중앙 뒤로 내려와 밑단 아래로 나온 뒤 끝이 살짝 들림. 원본 삼면도의 꼬리 자세는 tailpose.json (삼면도 보기에서만 씀)
TAIL_C = [(0, 566.0, 846.0), (0, 594.3, 865.1), (0, 622.8, 884.3), (0, 651.4, 903.6), (0, 680.0, 922.6), (0, 708.8, 941.4), (0, 737.3, 960.6), (0, 764.5, 981.3), (0, 789.2, 1005.2), (0, 808.4, 1033.6), (0, 818.9, 1066.3), (0, 818.2, 1100.5), (0, 805.2, 1132.1), (0, 782.8, 1158.1)]
TAIL_R = prof([(0, 2), (.012, 14), (.035, 26), (.08, 43), (.16, 57), (.25, 65), (.36, 69.5), (.47, 70.5), (.60, 65.5), (.70, 56.5), (.78, 48), (.85, 39.5), (.91, 32), (.95, 27.5), (.975, 23), (.987, 15), (1, 3)])
TAIL_ROOT = B(CX, 640, 905)


def tail():
    k = SX
    n, nu = res(50, 22), res(32, 14)
    C = curve([B(CX + x, y, d) for x, y, d in TAIL_C], n)
    T = unit(np.gradient(C, axis=0))
    t = np.linspace(0, 1, n)
    up = np.array([0, 1.0, 0])
    N = unit(up - (T @ up)[:, None] * T)
    Sd = np.cross(T, N)
    a = np.linspace(-np.pi, np.pi, nu + 1)
    r = TAIL_R(t) * k
    A = T[-1]
    side = fluke_up(A)
    off = (N[:, None] * np.cos(a)[None, :, None] + Sd[:, None] * np.sin(a)[None, :, None]) * r[:, None, None]
    # 끝으로 갈수록 지느러미 면에 맞춰 납작하게
    sd = unit(side - (T @ side)[:, None] * T)
    comp = (off * sd[:, None]).sum(-1, keepdims=True)
    off = off - sd[:, None] * comp * (.80 * smooth(.62, .97, t))[:, None, None]
    G = C[:, None] + off
    G[:, -1] = G[:, 0]
    U = np.broadcast_to((a + np.pi) / (2 * np.pi), G.shape[:2]); V = np.broadcast_to(t[:, None], G.shape[:2])
    out = [grid(G, uv=np.stack([U, V], -1), mat='tail', name='tail_body')]
    # 꼬리지느러미 (가로 = 벌어지는 방향, 세로 = 꼬리 축): 정면·측면 그림을 비스듬한 면 위로 펼친 윤곽
    half = curve([(17, -10), (30, 2), (48, 14), (68, 29), (86, 50), (98, 75), (106, 102), (109, 126), (106, 146), (100, 153)], 40)
    back = curve([(100, 153), (95, 141), (85, 129), (68, 121), (50, 116), (34, 111), (18, 102), (6, 91), (0, 81)], 40)
    span = np.array([1.0, 0, 0])
    o = C[-1] - A * 15 * k
    kf = k
    nx, ny = res(27, 13), res(13, 7) | 1
    for s in (1, -1):
        u = np.linspace(0, 1, nx)
        Lf = curve(np.concatenate([[(-3, -16)], half]), ts=u ** .9)
        Bk = curve(np.concatenate([[(-3, 79)], back[::-1]]), ts=u ** .9)
        v = np.linspace(0, 1, ny)[:, None]
        X = Bk[None, :, 0] * (1 - v) + Lf[None, :, 0] * v
        Y = Bk[None, :, 1] * (1 - v) + Lf[None, :, 1] * v
        lens = np.clip(4 * v * (1 - v), 0, 1) ** .5
        th = (8.5 * (1 - u) ** .8 + 2.2)[None] * lens
        cup = 14 * (np.abs(X) / 109) ** 2                    # 양끝이 살짝 휘어짐
        pt = lambda h: o + (span * (X * s)[..., None] + A * Y[..., None] + side * (h + cup)[..., None]) * kf
        F, K = pt(th), pt(-th)
        g_ = np.concatenate([F, K[-2:0:-1]], 0)
        # 앞 가장자리의 밝은 띠, 두 갈래 사이의 짧은 골
        ed = smooth(.80, .96, v) * smooth(.02, .20, u)[None]; gv = 1 - .15 * smooth(6, 1, np.abs(X)) * smooth(56, 76, Y)
        ed, gv = (np.concatenate([a_, a_[-2:0:-1], a_[:1]], 0) for a_ in (np.broadcast_to(ed, X.shape), gv))
        f_ = grid(np.concatenate([g_, g_[:1]], 0), uv=np.stack([.5 + .15 * ed, np.full(ed.shape, .985)], -1), mat='tail', name='fluke')
        f_.col = np.repeat(gv.reshape(-1, 1), 3, 1)
        out.append(f_)
    return [lattice.stack(out, 'tail')]


def fluke_up(A):
    """꼬리지느러미 면의 법선: 고래처럼 가로로 벌어지고 위를 봄"""
    u = np.array([0, 1.0, 0]); return unit(u - A * (A @ u))


def fluke_tips():
    """꼬리지느러미 양 끝 자리 (왼쪽, 오른쪽)"""
    C = curve([B(CX + x, y, d) for x, y, d in TAIL_C], 50)
    A = unit(np.gradient(C, axis=0))[-1]
    span = np.array([1.0, 0, 0])
    o = C[-1] - A * 15 * SX
    return o + (span * 100 + A * 153) * SX, o + (-span * 100 + A * 153) * SX


belly_w = prof([(0, .50), (.45, .46), (.7, .37), (.86, .20), (.94, .05), (1, 0)])      # 꼬리 아래쪽 밝은 배의 폭 (둘레의 절반을 1 로)


def tex_tail():
    c = Canvas(0, 0, 2, 2, 256, bg='#3f55a1')
    k = c.c
    # u: 0 = 아래(배) .5 = 등, 1 = 아래. v: 0 뿌리 -> 1 끝
    c.vgrad(0, 2, [(0, '#33468c', 1), (.35, '#3e54a0', 1), (1, '#4058a6', 1)]); k.paint()
    w = belly_w
    v = np.linspace(0, 1, 80)
    for x0, d in ((0, 1), (2, -1)):
        c.poly([(x0, -.01)] + [(x0 + d * (w(q) + .012), q * 2) for q in v] + [(x0, 2)], '#27356f')
        c.poly([(x0, -.01)] + [(x0 + d * w(q), q * 2) for q in v] + [(x0, 2)], '#d3d3e6')
        c.poly([(x0, -.01)] + [(x0 + d * w(q) * .55, q * 2) for q in v] + [(x0, 2)], '#c0c0da')
    import cairocffi as cairo
    g = cairo.LinearGradient(1.0, 0, 1.3, 0)                 # 지느러미 앞 가장자리용 밝은 띠
    for q, h in ((0, '#4058a6'), (.35, '#4560b0'), (1, '#6085d6')):
        g.add_color_stop_rgb(q, *rgb(h))
    k.set_source(g); k.rectangle(1.0, 1.945, .32, .055); k.fill()
    for x, y, rx, ry in ((1.17, 1.41, .016, .030), (1.18, 1.505, .009, .014), (1.19, 1.62, .014, .040)):      # 원본 측면 그림의 광택 자리
        c.ellipse(x, y, rx, ry, '#7f9be0', .85)
    return c.png()
