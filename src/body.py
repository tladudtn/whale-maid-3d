"""몸: 목부터 발끝까지 이어진 닫힌 메시 하나, 꼬리 (하나로 합침)"""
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


def body_sdf(p):
    """p: 월드 좌표 (좌우 대칭이라 |x| 로 계산)"""
    q = p.copy(); q[:, 0] = np.abs(q[:, 0])
    x, y, d = q[:, 0] / SX, SOLE - q[:, 1] / S, NECK_D - q[:, 2] / SX
    u = SX
    torso = trunk(q, x, y, d, u)
    # 다리 (안쪽 허벅지는 살짝 붙음)
    leg = _loft(T_LEG, x, y, d) * u
    o = smin(torso, leg, 12 * u)
    # 목
    neck = sd_capsule(q, B3(*NECK_AX[0]), B3(*NECK_AX[1]), NECK_R * 1.0, NECK_R * 1.05)
    o = smin(o, neck, 12 * u)
    arm = upper_arm(q, u)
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
    th = [L(7.5, -3.0, 10.6), L(15.2, -8.0, 17.6), L(24.0, -14.0, 20.4)]
    e = smin(sd_capsule(q, th[0], th[1], 5.6 * h, 4.6 * h), sd_capsule(q, th[1], th[2], 4.6 * h, 3.7 * h), 1.5 * h)
    hand = smin(hand, e, 4.0 * h)
    arm = smin(arm, hand, 9 * h)
    o = smin(o, arm, 13 * u)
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


def nail(c, sd, fw, up, r, k, name, hl=.62, hw=.60, tk=.235, col='#f8ccc6', line=.3 if DETAIL >= .45 else 0.0):
    """손발톱: 살 위에 얇게 얹은 타원판. c: 가운데, sd·fw·up: 옆·끝·바깥 방향"""
    th, ph = np.linspace(-np.pi / 2, np.pi / 2, 7) if DETAIL >= .45 else np.array([-.35, .75, 1.45]), np.linspace(0, 2 * np.pi, res(16, 8) + 1); pw = lambda x: np.sign(x) * np.abs(x) ** .8
    G = c + sd * (np.cos(th)[:, None] * pw(np.cos(ph)))[..., None] * r * hw + fw * (np.cos(th)[:, None] * pw(np.sin(ph)))[..., None] * r * hl + up * np.sin(th)[:, None, None] * r * tk; G[:, -1] = G[:, 0]
    m = grid(k(G), mat='skin', name=name); m.col = np.repeat(rgb(col)[None], len(m.v), 0); m.line = np.full(len(m.v), line); return orient(solid.close(m))


def fingers(nails=True):
    """손가락 넷 쌍: 저마다 관절 자리에 고리(면 띠)가 있는 닫힌 통이라 마디마다 깨끗하게 굽음. 손바닥과 합치면 뿌리부터 골이 생김"""
    out = []; w, T, f, n, z = hand_frame(); h = SX * HAND_K; nu = 14 if DETAIL >= 1 else 10 if DETAIL >= .45 else 8; a = np.linspace(-np.pi, np.pi, nu + 1)
    for i, (nm, (zz, ln, sp, r0, r1)) in enumerate(FINGERS.items()):
        J = finger_joints(nm); e = unit(J[3] - J[2]); tc = J[3] - e * r1 * h; s0 = w + (f * 11.0 * LONGH + n * .2 + z * zz * .97) * h; K_ = np.array([s0, J[0], J[1], J[2], tc]); lp = lambda k, t: K_[k] * (1 - t) + K_[k + 1] * t
        if DETAIL >= 1: P = [lp(0, 0), lp(0, .55), lp(1, 0), lp(1, .28), lp(1, .56), lp(1, .82), lp(2, 0), lp(2, .24), lp(2, .5), lp(2, .76), lp(3, 0), lp(3, .28), lp(3, .64), tc]; cap = [22, 44, 66]
        elif DETAIL >= .45: P = [lp(0, 0), lp(1, 0), lp(1, .5), lp(1, .82), lp(2, .16), lp(2, .55), lp(2, .84), lp(3, .2), lp(3, .62), tc]; cap = [35, 66]
        else: P = [lp(0, 0), lp(1, 0), lp(1, .52), lp(2, 0), lp(2, .5), lp(3, 0), tc]; cap = [40, 68]
        P = np.array(P); q = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); jq = [np.linalg.norm(J[0] - s0)]; jq += [jq[0] + np.linalg.norm(J[1] - J[0])]; jq += [jq[1] + np.linalg.norm(J[2] - J[1])]
        R = np.interp(q, [0, jq[0], (jq[0] + jq[1]) / 2, jq[1], (jq[1] + jq[2]) / 2, jq[2], q[-1]], [r0 * .92, r0 * 1.04, r0 * .97, r0 * .5 + r1 * .5 + .10, r0 * .4 + r1 * .6 - .06, r0 * .25 + r1 * .75 + .02, r1]) * h
        N_ = np.concatenate([P, tc + e * r1 * h * .98 * np.sin(np.radians(cap))[:, None]]); R = np.concatenate([R, r1 * h * np.cos(np.radians(cap))]); G_ = np.gradient(N_, axis=0); t_ = unit(G_); up = unit(n - (t_ @ n)[:, None] * t_); sd = np.cross(t_, up)
        G = N_[:, None] + (sd[:, None] * np.cos(a)[None, :, None] + up[:, None] * np.sin(a)[None, :, None]) * R[:, None, None]; G[:, -1] = G[:, 0]
        s_ = np.repeat(np.concatenate([q, q[-1] + np.linspace(.2, .8, len(cap)) * r1 * h]) / q[-1], nu + 1); wd = (.42 * smooth(.80, 1.08, s_))[:, None]
        for s, k in ((1, 'L'), (-1, 'R')):
            fl = lambda v: v * np.array([s, 1, 1.0]); m = grid(fl(G), mat='skin', name=f'{nm}_{k}'); m.col = SKIN_C * (1 - wd) + BLUSH * wd; m.line = smooth(.20, .42, s_); m = orient(solid.close(m)); m.uv = np.tile([[(i + 1) / 16, 0.0]], (len(m.v), 1)); out.append(m)
            if nails:
                u1 = up[len(P) - 1]; fw = unit(e * .985 - u1 * .17); u2 = unit(u1 - fw * (u1 @ fw)); m = nail(tc + u2 * r1 * h * .86 + fw * r1 * h * .06, np.cross(u2, fw), fw, u2, r1 * h, fl, 'nail_' + k, hl=.80, hw=.62, tk=.17, col='#fbdad3', line=0.0); m.uv = np.tile([[(i + 1) / 16, 0.0]], (len(m.v), 1)); out.append(m)
    return out


# 손금 (손뼈 틀에서 본 (손끝 쪽, 엄지 쪽) 자리, 굵기): 엄지 두덩을 도는 선과 손가락 밑을 지나는 선. 가까이 봐야 보일 만큼 옅게
CREASE = [([(13.0, 9.4), (11.8, 6.0), (9.4, 3.3), (6.2, 1.8), (3.2, 1.4)], 1.0), ([(12.0, -9.6), (12.9, -5.8), (13.4, -1.6), (13.9, 2.2)], .8)]
PALM = (-2.0, 19.0, -16.0, 16.0)                              # 손바닥 그림이 덮는 자리 (손끝 쪽 처음·끝, 엄지 쪽 처음·끝)


def palm(m):
    """손바닥 면을 'palm' 재질로 나누고 그림 자리를 매김. 살색은 정점 색 그대로이고, 그림은 손금만 덧칠함 (가장자리는 흰색이라 이음매가 없음)"""
    w, T, f, n, z = hand_frame(); h = SX * HAND_K; q = (np.stack([np.abs(m.v[:, 0]), m.v[:, 1], m.v[:, 2]], 1) - w) / h; a, b, c = q @ f / LONGH, q @ n, q @ z; t = m.tri()
    on = (np.abs(m.v[:, 0]) > 100 * SX) & (a > PALM[0]) & (a < PALM[1]) & (c > PALM[2]) & (c < PALM[3]) & (b < -1.5) & (np.abs(m.uv[:, 0]) < 1e-6)
    fn = np.cross(m.v[t[:, 1]] - m.v[t[:, 0]], m.v[t[:, 2]] - m.v[t[:, 0]]); fn[:, 0] *= np.sign(m.v[t[:, 0], 0]); k = on[t].all(1) & (m.tm == m.mats.index('skin')) & ((fn @ n) < -.25 * np.linalg.norm(fn, axis=1))
    u = np.unique(t[k]); m.uv[u] = np.stack([(c[u] - PALM[2]) / (PALM[3] - PALM[2]), (a[u] - PALM[0]) / (PALM[1] - PALM[0])], 1); m.mats = m.mats + ['palm']; m.tm = np.where(k, len(m.mats) - 1, m.tm); return m


def tex_palm():
    """손금 그림: 흰 바탕(색을 바꾸지 않음)에 부드럽고 양 끝이 가는 선"""
    a0, a1, c0, c1 = PALM; c = Canvas(c0, a0, c1, a1, 14, bg='#ffffff')
    for pts, k in CREASE:
        p = [(y, x) for x, y in pts]
        for wd, al in ((2.8, .13), (1.6, .16), (.8, .18)): c.stroke(p, wd * k, '#f4d3cb', al, taper=True, n=48)
    return c.png()


def toes(nails=True):
    """발가락 다섯 쌍: 저마다 마디가 살짝 솟고 끝이 동그란 닫힌 통. 발과 합치면 사이에 또렷한 골이 생김. 발톱은 얇게 얹은 판"""
    out = []; n = 16 if DETAIL >= 1 else 10 if DETAIL >= .45 else 8; a = np.linspace(-np.pi, np.pi, n + 1)
    tt, cap = ([0, .22, .42, .60, .78, .92, 1.0], [22, 42, 60, 76]) if DETAIL >= 1 else ([0, .5, 1.0], [35, 66])
    for s, k in ((1, 'L'), (-1, 'R')):
        W_ = lambda x, y, d: B3((FX + x) * s, y, d)
        for nm, (a0, d0), (a1, d1), r in TOES:
            y1 = FOOT - r * .93; P = np.array([(a0, y1 - 4.6, d0), (a0 * .5 + a1 * .5, y1 - 3.0, d0 * .5 + d1 * .5 - .5), (a0 * .2 + a1 * .8, y1 - 1.0, d0 * .2 + d1 * .8), (a1, y1, d1)])
            C = curve(P, ts=np.array(tt)); R = np.interp(tt, [0, .3, .6, .85, 1], [.98, .90, .90, .98, 1.0]) * r; e = unit(C[-1] - curve(P, ts=np.array([.93]))[0])
            C = np.concatenate([C, C[-1] + e * r * .96 * np.sin(np.radians(cap))[:, None]]); R = np.concatenate([R, r * np.cos(np.radians(cap))]); T = unit(np.gradient(C, axis=0)); U = np.array([0, -1.0, 0]) - T * -T[:, 1:2]; U = unit(U); Sd = np.cross(T, U)
            G = C[:, None] + Sd[:, None] * (np.cos(a)[None, :, None] * R[:, None, None]) + U[:, None] * (np.sin(a) * np.where(np.sin(a) < 0, .94, 1.0))[None, :, None] * R[:, None, None]
            G[..., 1] = np.minimum(G[..., 1], FOOT - .15); G[:, -1] = G[:, 0]                 # 바닥에 닿는 자리는 납작하게
            ts = np.concatenate([tt, 1 + np.linspace(.1, .4, len(cap))]); m = grid(W_(G[..., 0], G[..., 1], G[..., 2]), mat='skin', name='toe_' + k)
            q = np.repeat(ts, n + 1); w = (.62 * smooth(.62, 1.3, q))[:, None]; m.col = SKIN_C * (1 - w) + BLUSH * w; m.line = smooth(.30, .72, q); out.append(orient(solid.close(m)))
            if nails:                                        # 발톱: 끝마디 위쪽 앞을 보는 납작한 타원판
                f = np.array([e[0], 0, e[2]]); f = unit(f); up = unit(np.array([0, -1.0, 0]) * .80 + f * .60); fw = unit(f - up * (f @ up)); sd = np.cross(up, fw); c = C[len(tt) - 1] + up * r * .84 + fw * r * .10
                out.append(nail(c, sd, fw, up, r, lambda G: W_(G[..., 0], G[..., 1], G[..., 2]), 'nail_' + k))
    return out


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
    """목 둘레 방향 th(0 앞, + 왼쪽)마다, 높이 y0(방향마다)에서 속옷 목둘레선 바로 아래까지 살 겉면을 따라 내려가는 점 [방향, n, (dx, y, d)] (px).
    몸의 음함수를 그대로 따라가므로 얼굴 메시의 목이 몸과 정확히 이어짐. under: 목둘레선을 지나 천 밑으로 들어가는 길이"""
    y = np.arange(318.0, 376.0, .25); A, Yg = np.meshgrid(th, y, indexing='ij'); c = NECK_AX[0][2] + (NECK_AX[1][2] - NECK_AX[0][2]) * (Yg - NECK_AX[0][1]) / (NECK_AX[1][1] - NECK_AX[0][1])
    at = lambda r: (np.sin(A) * r, c - np.cos(A) * r); f = lambda r: body_sdf(B3(at(r)[0].ravel(), Yg.ravel(), at(r)[1].ravel())).reshape(A.shape)
    r = np.arange(6.0, 72.0, 1.0); G = np.stack([f(np.full(A.shape, k)) for k in r]); k = np.argmax(G > 0, 0); lo, hi = r[np.maximum(k - 1, 0)], r[k]      # 축에서 바깥으로 나가며 처음 만나는 겉면
    lo, hi = np.broadcast_to(lo, A.shape).copy(), np.broadcast_to(hi, A.shape).copy()
    for _ in range(18): m = (lo + hi) / 2; i = f(m) < 0; lo, hi = np.where(i, m, lo), np.where(i, hi, m)
    x, d = at(lo); out = np.zeros((len(th), n, 3)); F = neckline(np.abs(x), d) - under
    for i in range(len(th)):
        e = np.argmax(F[i] > 0); assert F[i, e] > 0, '목둘레선을 못 만남'
        P = np.stack([x[i], y, d[i]], 1)[(y >= y0[i]) & (np.arange(len(y)) <= e)]; q = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); out[i] = np.stack([np.interp(np.linspace(0, q[-1], n), q, P[:, j]) for j in range(3)], 1)
    return out


class Stretch:
    """손목·발목 아래를 크게 늘린 공간. 여기서 면을 고르게 짜면 실제로는 손·발이 촘촘해짐"""
    def __init__(self):
        w, T, f, n, z = hand_frame()
        lim = lambda p: (p[:, 0] > 100 * SX) & (p[:, 1] > w[1] - 150 * S)
        # (기준점, 방향, 배율, 전이 길이, 골라내기, 늘어난 만큼 바깥으로 미는 방향)
        self.z = [(w, f, 2.9, 16 * SX, lambda p: lim(p) & ((p - w) @ f > 0), n * 26 * SX),
                  (B3(FX, 880, 846), np.array([0, -1.0, 0]), 1.7, 20 * SX, lambda p: (p - B3(0, 880, 846)) @ np.array([0, -1.0, 0]) > 0, np.array([30 * SX, 0, 0]))]
        self.t = []
        for _, _, k, reach, *_ in self.z:
            a = np.linspace(0, 1.2, 4001)
            sc = 1 + (k - 1) * smooth(0, reach, a)
            self.t.append((a, sc, np.concatenate([[0], np.cumsum((sc[1:] + sc[:-1]) / 2 * np.diff(a))])))

    def go(self, p, inv=False):
        g = np.sign(p[:, :1]); g[g == 0] = 1
        q = p * np.concatenate([g, np.ones((len(p), 2))], 1)
        for (o, f, k, r, sel, off), (a, sc, G) in zip(self.z, self.t):
            m = sel(q)
            d = q[m] - o
            if inv:
                b = np.interp(d @ f, G, a)
                c = np.interp(b, a, sc)[:, None]
                d = d - off * (c - 1)
                q[m] = o + f * b[:, None] + (d - (d @ f)[:, None] * f) / c
            else:
                h = d @ f
                c = np.interp(h, a, sc)[:, None]
                q[m] = o + f * np.interp(h, a, G)[:, None] + (d - h[:, None] * f) * c + off * (c - 1)
        q[:, 0] *= g[:, 0]
        return q


def remesh(v, t, faces, f, cell, loose=1.2):
    """좌우 대칭을 지키며 전부 사각형으로 다시 짜고, 표면에 다시 붙임. loose: 칸 가운데가 겉면에서 벗어나도 되는 정도 (cell 의 배수)"""
    import bpy
    import bmesh
    K = 40.0                                                 # 작은 치수에서는 QuadriFlow 가 변 길이를 0 으로 봄
    me = bpy.data.meshes.new('b'); W = Stretch(); me.from_pydata((W.go(v) * K).tolist(), [], t.tolist())
    o = bpy.data.objects.new('b', me); bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    md = o.modifiers.new('d', 'DECIMATE'); md.ratio = min(1, 110000 / len(t))
    bpy.ops.object.modifier_apply(modifier='d')
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.dissolve_degenerate(bm, dist=.02, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data); bm.free()
    src = o.data.copy(); best = None
    for k in range(12):                                      # 대칭축에서 면이 겹치거나, 칸이 지나치게 커서 겉면에서 벗어나는 경우가 있어 다시 짬
        o.data = src.copy()
        o.data.use_mirror_x = True
        r = bpy.ops.object.quadriflow_remesh(use_mesh_symmetry=True, use_preserve_sharp=False, use_preserve_boundary=False, smooth_normals=False, mode='FACES', target_faces=faces + (-1) ** k * 350 * ((k + 1) // 2), seed=1 + k)
        if 'FINISHED' not in r:
            continue
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=.02)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bad = sum(not e.is_manifold for e in bm.edges) + sum(not x.is_manifold for x in bm.verts)
        if bad:
            print('사각형', len(bm.faces), '열린 변', bad); bm.free(); continue
        bm.to_mesh(o.data); bm.free(); me = o.data
        vv = W.go(np.array([x.co[:] for x in me.vertices]) / K, True)
        q = np.array([p.vertices[:] for p in me.polygons if len(p.vertices) == 4], int).reshape(-1, 4)
        tt = np.array([p.vertices[:] for p in me.polygons if len(p.vertices) == 3], int).reshape(-1, 3)
        mid = np.abs(vv[:, 0]) < 1e-3
        vv = settle(f, vv, cell); vv[mid, 0] = 0
        off = np.abs(f(vv[q].mean(1))); far = float(off.max()) / cell      # 칸 가운데가 겉면에서 벗어난 정도 (칸이 크거나 접히면 커짐)
        print('사각형', len(q), '/', len(q) + len(tt), '열린 변 0, 겉면에서 벗어난 최대', round(far, 2))
        if best is None or far < best[0]: best = (far, vv, q, tt, mid)
        if far < loose: break
    if best is None:
        raise RuntimeError('사각 재배치 실패')
    _, vv, q, tt, mid = best; bpy.data.objects.remove(o)
    # 면을 따라 고르게 펴기: 삐뚤어진 칸 때문에 윤곽선에 생기는 작은 턱을 없앰
    e = np.concatenate([q[:, [i, (i + 1) % 4]] for i in range(4)] + [tt[:, [i, (i + 1) % 3]] for i in range(3)]) if len(tt) else np.concatenate([q[:, [i, (i + 1) % 4]] for i in range(4)])
    e = np.unique(np.sort(e, 1), axis=0); dg = np.bincount(e.ravel(), minlength=len(vv))[:, None]
    for _ in range(8):
        s = np.zeros_like(vv); np.add.at(s, e[:, 0], vv[e[:, 1]]); np.add.at(s, e[:, 1], vv[e[:, 0]]); n = unit(grad(f, vv, cell * .5)); d = s / np.maximum(dg, 1) - vv; d -= (d * n).sum(1, keepdims=True) * n
        vv = settle(f, vv + d * .5, cell, 2); vv[mid, 0] = 0
    return vv, q, tt


def slice_field(v, t, F, lock=None):
    """삼각형을 F=0 선에서 잘라 경계가 매끈하게. 선 가까이 있는 점은 선 위로 옮겨 얇은 조각이 생기지 않게 함"""
    v, F = v.copy(), F.copy()
    lock = np.zeros(len(v), bool) if lock is None else lock.copy()
    F[np.abs(F) < 1e-9] = 0
    edges_ = lambda: np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0)
    u = edges_()
    for _ in range(3):
        c = u[F[u[:, 0]] * F[u[:, 1]] < 0]
        w = F[c[:, 0]] / (F[c[:, 0]] - F[c[:, 1]])
        i = np.where(w < .5, c[:, 0], c[:, 1]); q = np.minimum(w, 1 - w)
        p = v[c[:, 0]] * (1 - w[:, None]) + v[c[:, 1]] * w[:, None]
        ok = (q < .22) & ~lock[i]
        i, q, p = i[ok], q[ok], p[ok]
        o = np.argsort(-q)                                   # 가장 가까운 교차점이 마지막에 남도록
        v[i[o]] = p[o]; F[i[o]] = 0
    s = np.sign(F).astype(int)
    cut = u[s[u[:, 0]] * s[u[:, 1]] < 0]
    w = F[cut[:, 0]] / (F[cut[:, 0]] - F[cut[:, 1]])
    base = len(v)
    idx = {(a, b): base + i for i, (a, b) in enumerate(map(tuple, cut))}
    e = lambda a, b: idx[(a, b) if a < b else (b, a)]
    out = []
    for a, b, c in t:
        q = (s[a], s[b], s[c])
        if not (1 in q and -1 in q):
            out.append((a, b, c)); continue
        if 0 in q:                                           # 꼭짓점 하나가 선 위: 둘로
            k = q.index(0)
            a, b, c = [(a, b, c), (b, c, a), (c, a, b)][k]
            m = e(b, c)
            out += [(a, b, m), (a, m, c)]; continue
        k = 0 if q[1] == q[2] else 1 if q[0] == q[2] else 2   # 혼자 다른 쪽
        a, b, c = [(a, b, c), (b, c, a), (c, a, b)][k]
        m, n = e(a, b), e(a, c)
        out += [(a, m, n), (m, b, c), (m, c, n)]
    nv = v[cut[:, 0]] * (1 - w[:, None]) + v[cut[:, 1]] * w[:, None]
    F = np.concatenate([F, np.zeros(len(cut))])
    return np.vstack([v, nv]), np.array(out), F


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


def unneck(v, t, kind):
    """목은 얼굴 메시가 목둘레 속까지 이어서 가짐(face.py): 몸에서는 떼어 내고, 목둘레 안쪽을 얕게 파인 안감으로 막음"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    k = np.flatnonzero(kind == 0); f = t[k]; n = len(v); e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]]])
    lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)[1]; top = np.unique(f)[np.argmax(v[np.unique(f), 1])]
    cut = k[lab[f[:, 0]] == lab[top]]; g = t[cut]; d = np.concatenate([g[:, [0, 1]], g[:, [1, 2]], g[:, [2, 0]]]); have = {(a, b) for a, b in d.tolist()}; nx = {a: b for a, b in d.tolist() if (b, a) not in have}
    a = next(iter(nx)); L = [a]
    while nx[L[-1]] != a: L.append(nx[L[-1]])
    assert len(L) == len(nx), '목둘레가 한 줄이 아님'
    L = np.array(L); p = v[L]; c = p.mean(0); m = len(L); i, j = np.arange(m), (np.arange(m) + 1) % m; rings, idx, T = [L], n, []
    new = [c * [0, 1, 1] + (p - c * [0, 1, 1]) * [f_, .55 if q else .8, f_] - [0, q_ * S, 0] for q, (f_, q_) in enumerate(((.90, 3.4), (.60, 7.6)))]
    for q in new: rings.append(np.arange(idx, idx + m)); idx += m
    for a_, b_ in zip(rings, rings[1:]): T += [np.stack([a_[i], a_[j], b_[j]], 1), np.stack([a_[i], b_[j], b_[i]], 1)]
    T.append(np.stack([rings[-1][i], rings[-1][j], np.full(m, idx)], 1)); v = np.concatenate([v] + new + [new[-1].mean(0)[None] - [0, .8 * S, 0]])
    keep = np.ones(len(t), bool); keep[cut] = False; T = np.concatenate(T); return v, np.concatenate([t[keep], T]), np.concatenate([kind[keep], np.full(len(T), 4)])


def body():
    cell = 1.0 * SX
    lo, hi = B3(-196, 948, 930), B3(196, 268, 762)
    v, t = march(body_sdf, np.minimum(lo, hi), np.maximum(lo, hi), cell)
    v, q, t = remesh(v, t, 17000 if DETAIL >= 1 else 4600 if DETAIL >= .45 else 2900, body_sdf, cell, 1.2 if DETAIL >= 1 else 2.6 if DETAIL >= .45 else 3.6)
    t = np.concatenate([np.stack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]], 1).reshape(-1, 3), t]) if len(q) else t
    # 속옷 경계에서 자르고 천 두께만큼 띄움
    BAND = 1.8
    v, t, F = slice_field(v, t, cloth_field(v)[0])
    on0 = np.abs(F) < 1e-9
    v, t, G = slice_field(v, t, cloth_field(v)[0] - BAND, on0)
    on0 = np.concatenate([on0, np.zeros(len(v) - len(on0), bool)]); on1 = np.abs(G) < 1e-9
    v, t, Y = slice_field(v, t, cloth_field(v)[1] - WAIST_Y, on0 | on1)
    k = len(v) - len(on0)
    on0, on1 = np.concatenate([on0, np.zeros(k, bool)]), np.concatenate([on1, np.zeros(k, bool)])
    keep = np.zeros(len(v), bool)
    for lv in (763.0, 766.0):                                # 그늘 경계에도 선을 둬서 번지지 않게
        v, t, G = slice_field(v, t, shade_field(v)[0] - lv, keep)
        k = len(v) - len(keep)
        keep = np.concatenate([keep, np.zeros(k, bool)]) | (np.abs(G) < 1e-9)
        on0, on1, Y = np.concatenate([on0, np.zeros(k, bool)]), np.concatenate([on1, np.zeros(k, bool)]), np.concatenate([Y, np.ones(k)])
    F, y = cloth_field(v)
    F[on0], F[on1] = 0, BAND
    y[np.abs(Y) < 1e-9] = WAIST_Y
    n = unit(grad(body_sdf, v, cell * .5))
    v = v + n * (np.clip(F / BAND, 0, 1) * 1.3 * SX)[:, None]
    skin, shirt, short, edge, lin_ = rgb('#feefe9'), rgb('#f6f3fa'), rgb('#e9e6f2'), rgb('#b9b3cb'), rgb('#c9c3d9')
    ft = F[t].mean(1); yt = y[t].mean(1)
    # 색이 바뀌는 곳에서만 꼭짓점을 나눔 (위치는 같음)
    kind = np.where(ft < 0, 0, np.where(ft < BAND, 1, np.where(yt < WAIST_Y, 2, 3)))
    v, t, kind = unneck(v, t, kind)
    key = np.stack([t.reshape(-1), np.repeat(kind, 3)], 1)
    u, inv = np.unique(key, axis=0, return_inverse=True)
    m = Mesh(v[u[:, 0]], None, inv.reshape(-1, 3), col=np.array([skin, edge, shirt, short, lin_])[u[:, 1]], mat='skin', name='body', line=np.where(u[:, 1] == 4, 0.0, 1.0))
    on = u[:, 1] == 0; m.col[on] = skin_col(m.v[on])
    m.mats = ['skin', 'plain']; m.tm = (kind > 0).astype(int)
    from geo import volume
    if volume(m) < 0:
        m.t = m.t[:, ::-1]
    m.nrm = normals(m)
    return m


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
