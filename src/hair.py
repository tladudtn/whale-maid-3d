"""머리카락: 앞머리(원본 선을 그대로 딴 다발), 옆머리, 뒷머리 돔과 물결 다발"""
import numpy as np
from scipy.ndimage import map_coordinates, spline_filter

import face
import lattice
import memo
import solid
from geo import *
from paint import Canvas

CD = prof([(97.6, 871), (103, 866), (114, 862), (140, 860), (340, 860)])           # 높이별 극좌표 중심(측면 px)
# ---------------------------------------------------------------- 머리카락 돔 (정면·후면 폭, 측면 앞뒤)
_W = curve([(0, 98.0), (10, 98.6), (20, 100.4), (35, 105.2), (49, 112.2), (66, 124.6), (81, 139), (92.5, 154), (101, 171), (107, 191), (111.5, 215),
            (114.5, 242), (116, 268), (117, 300), (117, 340)], 1200)
# 앞쪽 윤곽: 원본 측면 그림의 앞머리는 코끝보다 28px 앞이라 위에서 보면 부리처럼 튀어나옴. 이마에서 머리 너비의 10~14% 만 떨어지게 당김 (비슷한 캐릭터 모델들의 범위)
_F = curve([(872, 98.0), (850, 99.0), (830, 101.6), (814, 106), (800, 112.6), (787, 121.2), (775, 132.4), (765.6, 146.6), (758.6, 163), (754.4, 180), (752.4, 197), (751.8, 212), (752.2, 226), (754, 240),
            (757.2, 255), (762, 270), (770, 290), (779, 312), (790, 340)], 1200)
_K = curve([(872, 98.0), (893, 99.0), (915, 102), (935, 111), (955, 125), (973, 145), (985, 167), (992, 189), (995, 211), (996, 235), (996, 265),
            (996, 300), (996, 340)], 1200)
Wd, Fd, Kd = (face._by_y(c) for c in (_W, _F, _K))
YA = np.arange(97.0, 341.0, 0.5)
AA = np.radians(np.arange(-184.0, 185.0, 1.0))


def _ray(fn):
    """중심에서 각도 a 로 나간 거리표. fn(x, y, d) < 0 이 안쪽"""
    A, Y = np.meshgrid(AA, YA)
    lo, hi = np.zeros(A.shape), np.full(A.shape, 200.0)
    for _ in range(34):
        m = (lo + hi) / 2
        i = fn(m * np.sin(A), Y, CD(Y) - m * np.cos(A)) < 0
        lo, hi = np.where(i, m, lo), np.where(i, hi, m)
    return lo


def _dome(x, y, d, p=2.1):
    c = 868.0
    w = np.maximum(Wd(y), .01)
    fr, br = np.maximum(c - Fd(y), .01), np.maximum(Kd(y) - c, .01)
    k = np.where(d < c, (c - d) / fr, (d - c) / br)
    return (np.abs(x) / w) ** p + np.maximum(k, 0) ** p - 1


def _facein(x, y, d):
    return face.inside(x, np.clip(y, 120, 326), d)


def _far(): return _ray(_dome), _ray(_facein)


R_dome, R_face = memo.call(_far)                             # 이 파일은 거의 모든 명령이 불러오므로 계산해 둔 표를 씀 (3.7초 -> 0.3초)


def _front_shell():
    """앞머리 면: 이마에서 고르게 띄운 둥근 면. 위에서 보면 둥글고, 눈높이 아래 관자놀이에서는 얼굴에 바짝 붙음 (옆에서 눈이 보이게)"""
    A, Y = np.meshgrid(np.degrees(AA), YA); a = np.abs(A)
    mid = prof([(140, 31), (160, 27), (180, 23.5), (200, 21.5), (215, 20.5), (235, 17.5), (262, 13), (290, 10), (340, 10)])(Y)          # 가운데
    side = prof([(140, 30), (172, 25), (196, 18), (214, 12), (230, 7), (248, 4.4), (340, 3.8)])(Y)                                # 관자놀이
    k = smooth(20, 46, a)
    near = R_face[np.minimum(np.arange(len(YA)), int(np.searchsorted(YA, 284.0)))]      # 턱으로 좁아지는 자리에서는 볼 폭을 그대로 이어 받음 (끝이 턱 밑으로 말려 들어가지 않게)
    tgt = np.minimum(R_dome, near + mid * (1 - k) + side * k)
    m = smooth(126, 168, Y) * (1 - smooth(70, 93, a))
    out = R_dome * (1 - m) + tgt * m
    out = np.minimum(out, R_dome - 3.0 * smooth(64, 34, a) * smooth(108, 138, Y) - 2.5 * smooth(34, 62, a) * (1 - smooth(195, 232, Y)))      # 다발 두께만큼 안으로
    out += 3.5 * np.exp(-((a - 84) / 17) ** 2 - ((Y - 246) / 40) ** 2)
    # 아래로 갈수록 옆머리 끝이 턱 쪽으로 말림
    low = smooth(268, 312, Y)
    side = smooth(60, 84, a) * (1 - smooth(100, 130, a))
    return out * (1 - low * side * 0.13)


T_front = spline_filter(_front_shell(), order=3)
T_dome = spline_filter(R_dome, order=3)


def _look(T, a, y):
    if np.ndim(a) == 0 and np.ndim(y) == 0:
        return float(_look(T, np.array([a], float), np.array([y], float))[0])
    a, y = np.broadcast_arrays(np.asarray(a, float), np.asarray(y, float))
    return map_coordinates(T, [(np.asarray(y, float) - YA[0]) * 2, (np.degrees(a) + 180.0) % 360.0 + 4.0], order=3, prefilter=False, mode='nearest')


def _surf(T):
    def pos(a, y, off=0.0):
        r = _look(T, a, np.clip(y, 98.2, 339))
        return H(CX + (r + off) * np.sin(a), y, CD(y) - (r + off) * np.cos(a))

    def f(a, y):
        a, y = np.broadcast_arrays(np.asarray(a, float), np.asarray(y, float))
        e, g = np.radians(1.2), 1.4
        du = pos(a + e, y) - pos(a - e, y)
        dv = pos(a, y - g) - pos(a, y + g)
        n = np.cross(du, dv)
        top = np.array([0.0, 1.0, 0.0])
        n = unit(n)
        k = smooth(100.2, 98.6, y)[..., None]
        return pos(a, y), unit(n * (1 - k) + top * k)
    return f


front = _surf(T_front)
dome = _surf(T_dome)
UF = lambda a, y: np.stack([(np.degrees(a) + 118) / 236, (y - 95) / 230], -1)                       # 앞머리 텍스처
UB = lambda a, y: np.stack([((np.degrees(a) % 360) - 60) / 240, (y - 95) / 250], -1)               # 뒷머리 돔 텍스처


def to_a(px, py, T=None):
    """정면 px -> 각도 (앞머리 면 위)"""
    T = T_front if T is None else T
    px, py = np.broadcast_arrays(np.asarray(px, float), np.asarray(py, float))
    x = np.abs(px - CX)
    lo, hi = np.zeros(px.shape), np.full(px.shape, np.radians(90.0))
    for _ in range(30):
        m = (lo + hi) / 2
        i = _look(T, m, py) * np.sin(m) < x
        lo, hi = np.where(i, m, lo), np.where(i, hi, m)
    return np.sign(px - CX) * lo


def P(pts):
    """정면 px 점들 -> (각도, y)"""
    p = np.array(pts, float)
    return np.stack([to_a(p[:, 0], p[:, 1]), p[:, 1]], 1)


def D(pts):
    p = np.array(pts, float)
    return np.stack([np.radians(p[:, 0]), p[:, 1]], 1)


def _on_dome(d, y):
    """돔 위에서 측면 (d, y) 를 지나는 점의 각도(도)"""
    d, y = np.asarray(d, float), np.asarray(y, float)
    c, F = 868.0, Fd(y)
    x = Wd(y) * np.clip(1 - (np.clip(c - d, 0, None) / np.maximum(c - F, .01)) ** 2.1, 0, 1) ** (1 / 2.1)
    return np.degrees(np.arctan2(x, CD(y) - d))


# 머리띠: 앞 가장자리와 뒤 가장자리 (측면 px)
# 원본 측면 그림은 32도나 뒤로 누워 있어 입체로는 지나치게 기울어 보임 -> 12도쯤으로 세움
BAND_F = np.array([(841.0, 99.9), (843.0, 103.4), (845.6, 110.5), (849.4, 123), (854.6, 145), (859.0, 168), (862.2, 188), (864.4, 204)])
BAND_B = np.array([(851.0, 98.9), (853.2, 101.4), (856.0, 107), (859.6, 118), (864.6, 139), (869.0, 163), (872.2, 185), (874.4, 204.6)])


def band_line(k):
    """k=0 앞 가장자리, 1 뒤 가장자리 -> |각도|(도)에서 높이"""
    q = BAND_F * (1 - k) + BAND_B * k
    a = _on_dome(q[:, 0], q[:, 1])
    a[0] = 0
    return prof(np.stack([np.maximum.accumulate(a + np.arange(len(a)) * 1e-3), q[:, 1]], 1)), a[-1]


# ---------------------------------------------------------------- 앞머리 다발 (정면 px)
CB1 = ([(338, 125), (326, 142), (317.6, 162), (313.8, 182), (313.2, 200), (315, 218), (320, 234), (327.4, 249), (336.4, 258)],
       [(346, 125), (339, 145), (334, 168), (332, 195), (331, 220), (331, 238), (333.4, 250), (336.4, 258)])
CB2 = ([(343, 124), (333.6, 146), (328, 168), (327, 192), (328, 216), (330.6, 237), (337, 246.5), (349, 256.6), (365.2, 262.8)],
       [(352, 124), (357, 146), (360, 168), (361, 192), (360, 216), (359.4, 236), (360.6, 248), (362.6, 256), (365.2, 262.8)])
CB3 = ([(349, 125), (353.6, 145), (355.6, 168), (356, 192), (356, 214), (357.6, 234), (361.4, 251.4)],
       [(356, 128), (367.4, 146), (375.6, 168), (380, 190), (378.4, 206), (373, 226), (361.4, 251.4)])
LB1 = ([(321, 126), (306, 144), (295, 168), (289.6, 194), (287.2, 216), (288.2, 231), (291.4, 243.4)],
       [(332, 128), (322, 148), (315, 172), (312.6, 189), (305, 205), (297.4, 225.6), (291.4, 243.4)])
LB2 = ([(316, 124), (296, 143), (281, 165), (270, 189), (261, 215), (257, 240), (258, 262), (266, 281), (291.6, 295.4)],
       [(320, 130), (305, 150), (295, 176), (290.6, 200), (286.4, 219), (278.6, 236), (270.4, 255), (273.2, 272), (291.6, 295.4)])
# 화면 오른쪽 앞머리는 대칭이 아니라서 따로 땀
RB1 = ([(361, 128), (371.6, 148), (377.6, 170), (378.2, 190), (384.2, 205), (393, 224), (402, 242.6)],
       [(373, 126), (388, 144), (399, 168), (404.6, 194), (405.6, 216), (404.8, 231), (402, 242.6)])
RB2 = ([(374, 130), (389, 150), (399, 176), (403, 200), (405.0, 219), (412.8, 236), (424.2, 255), (421.8, 272), (403.4, 295.4)],
       [(378, 124), (398, 143), (413, 165), (424, 189), (433, 215), (437, 240), (436, 262), (428, 281), (403.4, 295.4)])
LOCK_COLS = dict(web=(0, 2, 4, 6, 8, 10, 12, 16, 20, 24), mmd=(0, 3, 6, 9, 12, 18, 24), vrc=(0, 3, 6, 9, 12, 24))      # 줄일 때 남기는 단면의 점: 0~12 겉, 12~24 속
ARCH = [(338, 125), (329, 120.8), (320, 124.6), (305, 140), (291, 158), (279, 180), (272, 200), (268.8, 220), (268.6, 240), (270.6, 258), (274, 272), (280.4, 288)]


def front_hair():
    out = []

    def add(name, L, R, th, lift=0.0, n=34, mirror=False, root=0.22, tip=0.35, back=0.5, conv=P, line=1.0, sink=2.2, rise=0.34, loose=1.0):
        n, nu = n + 6, 13                                    # 정밀 모델. 줄이는 것은 lattice.py
        full = lambda t: th * np.clip(t / root, 0, 1) ** 0.8 * np.minimum(1, ((1 - t) / tip + 1e-4)) ** 0.6 + 0.35
        lf = lambda t: (lift + sink) * smooth(0, rise, t) - sink      # 뿌리는 바탕 면 속에서 서서히 솟아 나옴 (다발 끝이 잘린 단으로 보이지 않게)
        m = clump(front, conv(L), conv(R), lambda t: full(t) / 100, n=n, nu=nu, lift=lambda t: lf(t) / 100, back=back, pow_=0.8, mat='hair_front', name=name)
        ts = np.linspace(0, 1, n)
        A = curve(conv(L), n), curve(conv(R), n)
        w = (1 - np.cos(np.linspace(0, np.pi, nu))) / 2
        g = A[0][:, None] * (1 - w[None, :, None]) + A[1][:, None] * w[None, :, None]
        g = np.concatenate([g, g[:, -2:0:-1]], 1)
        g = np.concatenate([g, g[:, :1]], 1)
        m.uv = UF(g[..., 0], g[..., 1]).reshape(-1, 2)
        ln = np.repeat((line * np.clip(ts / 0.18, 0.0, 1) * np.clip((1 - ts) / 0.1, .35, 1))[:, None], 2 * nu - 1, 1)
        m.line = ln.reshape(-1); m.how = dict(cols=LOCK_COLS, loose=loose); out.append(m)
        if mirror: r = m.mirror(); r.uv = m.uv * [-1, 1] + [1, 0]; r.name = name + '_L'; r.how = m.how; out.append(r)

    add('bang_center_1', *CB1, 4.4, 0.7)
    add('bang_center_2', *CB2, 5.4, 2.6, n=46)
    add('bang_center_3', *CB3, 4.4, 0.9)
    add('bang_inner_R', *LB1, 5.0, 1.1)
    add('bang_outer_R', *LB2, 4.8, 0.3, n=42)
    add('bang_inner_L', *RB1, 5.0, 1.1)
    add('bang_outer_L', *RB2, 4.8, 0.3, n=42)
    # 옆머리 세 겹 (각도, y)
    a1 = P([(338, 122)] + ARCH[1:] + [(283.2, 298.5), (290.4, 308.8)])      # 아래 끝은 세 겹의 끝을 이어 원본 정면·측면 그림의 둥근 끝선 하나로 맞춤 (저마다 앞쪽 끝이 뾰족하고 뒤로 갈수록 올라감)
    b1 = np.concatenate([P([(319, 109.5), (289, 128), (268, 154), (254, 184)]), D([(-68, 214), (-75, 242), (-80, 262), (-83, 276), (-83.2, 286), (-81.5, 293), (-78.5, 298.3), (-74.5, 301.7), (-70, 304), (-63, 305.7), (-54, 307.2)]), P([(290.4, 308.8)])])
    add('side_1', b1, a1, 6.6, 1.0, n=56, conv=np.asarray, root=0.3, mirror=True)
    a2 = D([(-49, 113.5), (-51, 134), (-53, 160), (-57, 190), (-63, 220), (-69, 250), (-75, 270), (-80, 284), (-83, 292)])
    b2 = D([(-60, 117.5), (-73, 134), (-80, 160), (-85, 190), (-89, 220), (-92.5, 245), (-93.5, 262), (-91.5, 275), (-87.5, 285), (-83, 292)])
    add('side_2', b2, a2, 8.0, 1.2, n=50, conv=np.asarray, root=0.6, mirror=True, loose=1.6)
    a3 = D([(-66, 121), (-74, 138), (-78, 164), (-81, 194), (-84, 224), (-87, 248), (-89.5, 264), (-91.5, 276)])
    b3 = D([(-74, 134), (-82, 152), (-89, 180), (-94, 206), (-96.5, 228), (-98.5, 246), (-98, 260), (-95.5, 269), (-91.5, 276)])
    add('side_3', b3, a3, 7.5, 0.4, n=46, conv=np.asarray, root=0.6, mirror=True, loose=1.3)
    # 조각별로 나눔: 앞머리 셋(가운데 C, 캐릭터 왼쪽 L, 오른쪽 R)과 구레나룻 둘. 조각마다 머리띠부터 이마 위까지 빈틈을 메우는 바탕 면이 밑에 깔림
    sets = {k: [m] for k, m in bases().items()}
    for q in out:
        L_ = q.v[:, 0].mean() > 0; sets['bangC' if q.name.startswith('bang_center') else ('bang' if q.name.startswith('bang') else 'side') + ('L' if L_ else 'R')].append(q)
    return sets


THIN = dict(web=1.5, mmd=1.2, vrc=1.0)                      # 얇은 판(3px)의 허용 오차 배율: 가벼운 판에서 겉과 속이 엇갈려 뒤집히지 않게
BASE_LOW = prof([(0, 204), (9, 198), (13, 184), (17.5, 180), (22, 186), (30, 204), (42, 214), (56, 236), (72, 262), (86, 262), (98, 236)])      # 바탕 면의 아래 끝 (각도 -> 높이)


def bases():
    """바탕 면 다섯 장. 경계는 원본 정면 그림의 가르마·결 선. 줄과 칸이 가르마를 따라 흐르는 격자 하나씩 (잘라 내지 않아 이음매가 쪼개지지 않음)"""
    deg = lambda p: np.stack([np.degrees(P(p)[:, 0]), np.array(p, float)[:, 1]], 1); low = lambda a: BASE_LOW(np.abs(a))
    def cutoff(c):                                           # 선을 바탕의 아래 끝까지 이어 자름
        c = np.concatenate([c, [[c[-1, 0], 345.0]]]); c = curve(c, 400) if len(c) < 3 else np.stack([np.interp(np.linspace(0, 1, 800), np.linspace(0, 1, len(c)), c[:, k]) for k in (0, 1)], 1); k = int(np.argmax(c[:, 1] >= low(c[:, 0]))); return c[:k + 1]
    def even(c, n): d = np.r_[0, np.cumsum(np.hypot(np.diff(c[:, 0]) * 1.2, np.diff(c[:, 1])))]; t = np.linspace(0, d[-1], n); return np.stack([np.interp(t, d, c[:, k]) for k in (0, 1)], 1)
    arch = cutoff(curve(deg(ARCH), 200)); cL = cutoff(curve(deg([(338, 125), (330.5, 135.5), (324, 145), (317, 165), (314, 181), (313, 190)]), 120)); cR = cutoff(curve(deg([(353, 125), (360, 134.5), (368.7, 146), (376.2, 168), (379, 190)]), 120)); a0 = abs(cL[0, 0])
    head = np.array([[0, 121.6], [-a0 * .55, 122.6]]); yb, lim = band_line(.6)

    def patch(L, R, name, n, m, down=.004, ease_=1.0, wide=(0, 0)):
        """두 선 L, R (위 -> 아래) 사이의 격자 (줄 n, 칸 m). 아래 끝은 바탕의 끝선에 맞춤. wide: 이웃 조각 밑으로 더 넣는 각도"""
        L, R = even(L, n), even(R, n); L = L + np.c_[-wide[0] * np.linspace(0, 1, n) ** .5, 0 * L[:, 1]]; R = R + np.c_[wide[1] * np.linspace(0, 1, n) ** .5, 0 * R[:, 1]]; u = np.linspace(0, 1, m)[None, :, None]; G = L[:, None] * (1 - u) + R[:, None] * u
        G[..., 1] += np.linspace(0, 1, n)[:, None] ** 3 * (low(G[-1, :, 0]) - G[-1, :, 1]); A, Y = np.radians(G[..., 0]), G[..., 1]; p, nn = front(A, Y); q = grid(p + nn * down, uv=UF(A, Y), mat='hair_front', name='front_base_' + name)
        if (normals(q).reshape(n, m, 3)[n // 2, m // 2] * nn[n // 2, m // 2]).sum() < 0: q.flip()
        q.line = np.zeros(len(q.v)); N = normals(q).reshape(n, m, 3); N[0] = N[1]; q.nrm = N.reshape(-1, 3); q = solidify(q, .030); q.how = dict(loose=THIN); return q      # 거의 다발에 덮이는 면. 한 점으로 모이는 첫 줄은 다음 줄의 방향으로 두께를 줌
    mir = lambda c: c * [-1, 1]; top = np.array([[-a0 * f, y] for f, y in ((1, 125), (.55, 122.6), (0, 121.6))]); out = {}
    # 가운데: 위쪽 끝은 가르마 (왼쪽 끝 - 가운데 - 오른쪽 끝)
    n, m = 25, 23; L, R = even(cL, n), even(np.concatenate([mir(cL[:1]), cR]), n); u = np.linspace(0, 1, m); G = L[:, None] * (1 - u[None, :, None]) + R[:, None] * u[None, :, None]; w = 1 - np.linspace(0, 1, n)[:, None]
    G[..., 1] += w ** 2 * (np.interp(np.abs(G[0, :, 0]), [0, a0 * .55, a0], [121.6, 122.6, 125.0]) - G[0, :, 1]) + (1 - w) ** 3 * (low(G[-1, :, 0]) - G[-1, :, 1]); G[..., 0] += (2 * u - 1)[None] * 1.4 * (1 - w) ** .5; A, Y = np.radians(G[..., 0]), G[..., 1]; p, nn = front(A, Y)
    q = grid(p + nn * .001, uv=UF(A, Y), mat='hair_front', name='front_base_C')
    if (normals(q).reshape(n, m, 3)[n // 2, m // 2] * nn[n // 2, m // 2]).sum() < 0: q.flip()
    q.line = np.zeros(len(q.v)); q = out['bangC'] = solidify(q, .030); q.how = dict(loose=THIN)
    out['bangR'] = patch(arch, cL, 'R', 27, 21, .002, wide=(1.2, 0)); out['bangL'] = patch(cR, mir(arch), 'L', 27, 21, .002, wide=(0, 1.2))
    # 구레나룻: 가운데 가르마에서 머리띠를 따라 옆으로 돌아 내려옴. 안쪽 선 = 가르마와 결 선, 바깥 선 = 머리띠 밑과 뒤쪽 끝
    inner = np.concatenate([head, arch]); a = np.linspace(0, 98, 160); outer = np.concatenate([np.stack([-a, yb(a)], 1), [[-98.0, float(low(98.0))]]]); n, m = 61, 19; e_ = np.linspace(0, 1, n)
    I_, O_ = even(inner, n), even(outer, n); u = 1 - (1 - np.linspace(0, 1, m)) ** 1.2; G = I_[:, None] * (1 - u[None, :, None]) + O_[:, None] * u[None, :, None]; G[..., 1] += e_[:, None] ** 4 * (low(G[-1, :, 0]) - G[-1, :, 1]); A, Y = np.radians(G[..., 0]), G[..., 1]; p, nn = front(A, Y)
    q = grid(p + nn * .004, uv=UF(A, Y), mat='hair_front', name='front_base_side')
    if (normals(q).reshape(n, m, 3)[n // 2, m // 2] * nn[n // 2, m // 2]).sum() < 0: q.flip()
    q.line = np.zeros(len(q.v)); q = solidify(q, .030); out['sideR'] = q; r = q.mirror(); r.uv = q.uv * [-1, 1] + [1, 0]; out['sideL'] = r; q.how = r.how = dict(loose=THIN); return out


HAIRLINE = prof([(0, 151), (14, 150), (28, 154), (44, 166), (58, 182), (72, 197), (79, 213), (83, 243), (87, 284), (92, 300), (101, 304), (112, 305)])      # 이마선 (각도 -> 높이). 옆은 귀 앞으로 내려오고, 귀 뒤에서는 턱 뒤까지 내려와 구레나룻과 뒷머리 사이로 맨살이 보이지 않게 함


def scalp():
    """이마선까지 이어진 두피 쪽 머리: 앞머리 조각을 떼어도 머리가 비어 보이지 않게. 머리띠 밑에서 뒷머리와 이어짐"""
    y1, l1 = band_line(1.0); y0, l0 = band_line(.35); lim = l0 + 14
    ns, k = 14 if DETAIL >= .45 else 8, res(4, 2)            # 결 무늬 한 칸씩 나눈 줄
    e = np.linspace(-lim, lim, ns + 1); a = np.concatenate([np.linspace(e[i], e[i + 1], k + 1) for i in range(ns)]); u = np.tile(np.linspace(.08, .92, k + 1), ns)
    aa = np.abs(a); top, mid = y1(np.minimum(aa, l1)), y0(np.minimum(aa, l0)); low = HAIRLINE(aa) + 2.4 * np.abs(np.sin(np.radians(a * 9 + 20)))
    v = np.linspace(0, 1, res(10, 5))[:, None]; Y = np.concatenate([[top - .4, mid + .2], mid + 2.6 + (low - mid - 2.6) * v])
    A = np.repeat(np.radians(a)[None], len(Y), 0); R, F = _look(T_front, A, Y), _look(spline_filter(R_face, order=3), A, Y); dm = _look(T_dome, A, Y)
    sd = smooth(l0 - 13, l0 + 1, np.broadcast_to(aa, Y.shape)) * smooth(278, 254, Y); s = np.clip((Y - mid) / (low - mid), 0, 1); r = (R - 5.6) * (1 - smooth(.25, 1, s)) + (F + 2.7) * smooth(.25, 1, s); r = np.minimum(r, R - (4.8 if DETAIL >= 1 else 6.5 if DETAIL >= .45 else 8.5)); r[:2] = (dm - 1.7)[:2]; r = r * (1 - sd) + (dm - 1.7) * sd      # 머리띠에 가려지는 자리에서 한 단 내려가, 앞머리 바탕보다 늘 안쪽에 있음
    pos = lambda r: H(CX + r * np.sin(A), Y, CD(Y) - r * np.cos(A)); V = (Y - top) / (low - top)
    m = shell(pos(r)[::-1], pos(r - 2.4)[::-1], uv=np.stack([(np.broadcast_to(u, Y.shape) + 2) / 4, .10 + .78 * V], -1)[::-1], line=(.7 * smooth(.35, .8, V))[::-1], mat='hair_lock', name='scalp')
    m.col = np.repeat((rgb('#4862ac') * np.array([.86, .89, .95]))[None], len(m.v), 0); m = orient(m); m.how = dict(loose=dict(web=2.4, mmd=1.8, vrc=1.2)); return m      # 앞머리를 떼어야 보이는 곳


NAPE = prof([(0, 330), (23, 329), (45, 326), (68, 319), (91, 311), (102, 307)])      # 목덜미 머리의 끝 (뒤 가운데에서 잰 각도 -> 높이). 깃 위에서 끝나, 고개를 돌려도 깃을 스치지 않음


def nape():
    """목덜미 속머리(襟足): 뒤통수에서 목덜미까지 두상에 바짝 붙은 한 겹. 아래나 뒤에서 올려다볼 때 뒷머리 속으로 맨살이 보이지 않게 함. 끝은 목에 붙은 뾰족한 잔머리
    두상에 붙은 곳의 뼈는 머리만, 목에 붙은 끝은 밑의 살갗을 따라감(rig.py). 두상 아랫면과 목이 만나는 곡선(face.neck_rings)을 그대로 따라가므로, 목을 고쳐도 살 속에 묻히지 않음"""
    nt, k, lim, ax = 9, 4, 102.0, 849.8; e = np.linspace(-lim, lim, nt + 1); phi = np.concatenate([np.linspace(e[i], e[i + 1], k + 1) for i in range(nt)]); u = np.tile(np.linspace(0, 1, k + 1), nt); a = np.radians(phi); saw = 1 - np.abs(2 * u - 1)
    rings = np.stack(face.neck_rings(np.pi - a, True)[0]); rr, ry = np.hypot(rings[..., 0], rings[..., 2] - ax), rings[..., 1]      # 목으로 이어지는 곡선 [고리, 방향]
    Y = 252 + (ry[0] - 252) * np.linspace(0, 1, 120)[:, None]; A = np.broadcast_to(a, Y.shape); lo, hi = np.zeros(Y.shape), np.full(Y.shape, 160.0)
    for _ in range(26): m = (lo + hi) / 2; q = face.inside(m * np.sin(A), Y, ax + m * np.cos(A)) < 0; lo, hi = np.where(q, m, lo), np.where(q, hi, m)
    r, y = np.concatenate([lo, rr[1:]]), np.concatenate([Y, ry[1:]]); n = res(16, 7); w = np.linspace(0, 1, n)[:, None]; out = []
    for c in range(len(a)):                                  # 방향마다: 두상 -> 목 곡선을 끝 높이까지 고르게 나눔
        end = NAPE(abs(phi[c])) - 12 * (1 - saw[c]); q = curve(np.stack([r[:, c], y[:, c]], 1), 400); l = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; l1 = np.interp(end, np.maximum.accumulate(q[:, 1]) + np.arange(400) * 1e-7, l); T = np.gradient(q, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9; out.append([np.interp(w[:, 0] * l1, l, z) for z in (*q.T, *T.T)])
    r, y, tr, ty = np.transpose(out, (1, 2, 0)); tip = 2.3; thin = smooth(1.0, .55, w)
    def pos(o): x, yy = r + ty * o, y - tr * o; return H(CX + x * np.sin(a), yy, ax + x * np.cos(a))
    m = shell(pos(tip + (5.4 - tip) * thin)[::-1], pos(tip - 1.5 - 1.2 * thin)[::-1], uv=np.stack([np.broadcast_to((np.repeat(np.arange(nt) % 4, k + 1) + .08 + .84 * u) / 4, y.shape), .06 + .88 * np.broadcast_to(w, y.shape)], -1)[::-1], mat='hair_lock', name='nape')
    m.col = hair_col(m.v) * .95; m.line = np.tile((.8 * smooth(.55, .95, np.broadcast_to(w, y.shape)))[::-1].reshape(-1), 2); m = orient(m); keep = tuple(i * (k + 1) + j for i in range(nt) for j in (0, 2, 4))
    m.how = dict(loose=2.0, cols=dict.fromkeys(('web', 'mmd', 'vrc'), keep)); return m


# ---------------------------------------------------------------- 턱 아래로 내려오는 긴 머리: 원본 세 그림의 윤곽선
# 높이(px)별 가로 단면. EX: 정면·후면에서 본 반폭, EC: 옆면이 놓이는 깊이, EB: 뒤쪽 끝의 깊이
EX = prof([(200, 113.5), (260, 117), (300, 121.5), (325, 128), (345, 135), (365, 147), (385, 162), (400, 172), (415, 178), (437, 181), (460, 178), (480, 171), (500, 166), (600, 160)])
EC = prof([(200, 868), (260, 868), (300, 872), (340, 882), (380, 905), (410, 926), (440, 943), (470, 950), (600, 952)])
EB = prof([(200, 994), (260, 996), (300, 997), (320, 1000), (340, 1008), (355, 1017), (370, 1030), (385, 1043), (400, 1053), (415, 1060), (432, 1065), (450, 1066), (470, 1065), (500, 1061), (600, 1052)])
ED = lambda y: EB(y) - EC(y)
def env(phi, y, off=0.0):
    """머리카락 바깥면 위의 점. phi: 뒤 가운데 0, 캐릭터 왼쪽 + (도), off: 바깥쪽 px"""
    phi, y, off = np.broadcast_arrays(np.asarray(phi, float), np.asarray(y, float), np.asarray(off, float))
    a = np.radians(phi)
    return H(CX + (EX(y) + off) * np.sin(a), y, EC(y) + (ED(y) + off) * np.cos(a))


def sheet(phi, y, off=0.0):
    """뒷머리 겉면 한 장: 정수리 쪽은 돔, 목덜미 아래는 그림의 윤곽"""
    phi, y, off = np.broadcast_arrays(np.asarray(phi, float), np.asarray(y, float), np.asarray(off, float))
    q, n = dome(np.radians(180.0 - phi), np.minimum(y, 338.0))
    k = smooth(226, 292, y)[..., None]
    return (q + n * off[..., None] / 100) * (1 - k) + env(phi, y, off) * k


HAIR_Y = [(290, '#4862ac'), (380, '#4a65b1'), (425, '#4c6ab8'), (465, '#5077c6'), (500, '#5a87d4'), (535, '#6494db'), (595, '#6a9ade')]


def hair_col(v):
    return ramp(CHIN + (CH - v[:, 1]) * 100, HAIR_Y)


LOCK_W = [(0, .22), (.12, .60), (.30, .95), (.48, 1.0), (.62, .93), (.73, .76), (.83, .54), (.92, .27), (1, .01)]


def lock(name, pts, width, thick, out_dir, var=0, n=40, wprof=None, sec=None, line=1.0, nu=13, tprof=None, ease=1.35, col=None, dark=.80):
    """긴 다발. pts: 3D 점들, width/thick: px"""
    n, nu = res(n, 13), res(nu, 6)
    wp = prof(wprof or LOCK_W)
    tp = prof(tprof or [(0, .12), (.13, .5), (.3, 1), (.7, .9), (.9, .5), (1, .03)])
    sec = section(nu, 1.0, .5, .85) if sec is None else sec
    m = strand(pts, lambda t: wp(t) * width / 100, lambda t: tp(t) * thick / 100, out_dir, n=n, sec=sec, ease=ease, mat='hair_lock', name=name)
    k = len(sec) + 1
    m.uv = np.stack([(np.abs((m.uv[:, 0] * 2) % 2 - 1) * .92 + .04 + var % 4) / 4, m.uv[:, 1]], 1)
    m.col = hair_col(m.v) if col is None else col(m)
    inner = np.concatenate([np.tile(np.append(sec[:, 1], sec[0, 1])[::-1] < -1e-6, n), [False] * (len(m.v) - n * k)])
    k_ = smooth(.75, 1.75, np.abs(m.v[inner, 0]))[:, None]   # 목 뒤는 어둡고, 옆으로 퍼진 부분은 밝게
    m.col[inner] *= np.array([dark, dark - .01, dark + .06]) * (1 - k_) + np.array([.97, .97, .985]) * k_
    m.line = np.full(len(m.v), line) * np.clip((1 - m.uv[:, 1]) / 0.05, .35, 1) * np.clip(m.uv[:, 1] / .12, 0, 1)
    return m


def flow(name, pts, w, th, var=0, n=46, nu=12, wprof=None, tprof=None, keep=.55, line=1.0, root=.30, c0=(0.0, 900.0), **k):
    """끝이 말리는 긴 다발. pts: (가운데에서 옆으로 px, 높이 px, 깊이 px). 앞부분은 머리 겉면을 따라 눕고(keep 까지),
    그 뒤로는 비틀림 없이 곡선을 따라 돌아서 어느 쪽으로 말려도 초승달 모양 끝이 됨"""
    p = np.asarray(pts, float)
    P0 = H(CX + p[:, 0], p[:, 1], p[:, 2])

    def out(ts, P):
        T = unit(np.gradient(P, axis=0))
        x, y, d = P[:, 0] * 100, CHIN + (CH - P[:, 1]) * 100, NECK_D - P[:, 2] * 100
        o = unit(np.stack([x / np.maximum(EX(y), 1) ** 2, 0 * x, -(d - EC(y)) / np.maximum(ED(y), 1) ** 2], 1))
        N = unit(o - (o * T).sum(1, keepdims=True) * T)
        i0 = max(1, int(np.searchsorted(ts, keep)))
        for i in range(i0, len(ts)):                         # 비틀림 없는 틀
            v = np.cross(T[i - 1], T[i]); c = float(T[i - 1] @ T[i])
            q = N[i - 1]
            q = q + np.cross(v, q) + np.cross(v, np.cross(v, q)) / (1 + max(c, -.9))
            N[i] = unit(q - (q @ T[i]) * T[i])
        return N
    wp = wprof or [(0, .02), (.05, .30), (.15, .72), (.34, 1), (.56, 1), (.70, .90), (.81, .70), (.90, .44), (.96, .20), (1, .01)]
    tp = tprof or [(0, .02), (.05, .25), (.18, .8), (.36, 1), (.60, 1), (.74, 1.02), (.85, .88), (.93, .52), (1, .02)]
    m = lock(name, P0, w / 2, th / 2, out, var=var, n=n, nu=nu, wprof=wp, tprof=tp, line=1.0, sec=section(res(nu, 6), 1.0, .92, .92), **k)
    t = m.uv[:, 1]
    m.line = line * smooth(root - .12, root + .16, t) * np.clip((1 - t) / .04, .35, 1)
    return m


def back_hair():
    """뒷머리 조각들: 정수리에서 끝까지 이어진 가닥(backhair.py), 받침 층, 목 옆 안쪽 면, 귀 뒤의 가는 가닥"""
    import backhair
    S, out = backhair.strands(); out = out + [backhair.under(S)]
    # 안쪽 면: 목 옆과 다발 사이로 뒤가 비치지 않게 옆쪽에 한 겹 더 (좌우 한 장씩). 겉은 어둡게, 앞에서 보이는 안은 밝게
    na, ny = res(49, 11), res(24, 8)
    ph = np.linspace(0, 1, na)
    end = 418 + 62 * smooth(.0, .50, ph) + 14 * smooth(.45, .62, ph) - 15 * smooth(.66, 1.0, ph) ** .8      # 뒤쪽 끝은 비스듬히 올라가 겉 다발에 숨고, 옆은 소매와 리본 사이를 메움
    tip = np.array([0, .19, .43, .62, .84, 1.0]); u = np.interp(ph, tip, range(6)); long = np.interp(u, range(6), [0, 9, 2, 11, 3, 6])
    end = end + long - 21 * np.abs(np.sin(np.pi * u)) ** .62      # 끝은 길이가 다른 가닥처럼 뾰족하게
    y0_ = 256 + 0 * ph
    Y = y0_ + (end - y0_) * np.linspace(0, 1, ny)[:, None]
    for s in (1, -1):
        i0 = 18 + 28 * smooth(338, 392, Y)
        a_ = s * (i0 + ph[None] * (prof([(256, 88), (285, 92), (310, 95), (336, 98), (365, 99.5), (395, 100.5), (420, 105), (445, 111), (470, 114.5), (500, 114)])(Y) - i0))
        inn = lambda o: sheet(a_, Y, -11 - 6 * smooth(270, 330, Y) - 6 * smooth(300, 380, Y) * smooth(60, 20, np.abs(a_)) + o)
        uv = np.stack([(120 - a_) / 240, (Y - 95) / 410], -1)
        m = shell(inn(0)[::-1], inn(-4.0)[::-1], uv=uv[::-1], mat='hair_dome', name='back_inner' + ('_L' if s > 0 else '_R'))
        k_ = (smooth(.98, 1.46, np.abs(m.v[:, 0])) * smooth(CH + .60, CH - .10, m.v[:, 1]))[:, None]
        k_[:len(k_) // 2] *= .25
        m.col = np.array([.74, .78, .87]) * (1 - k_) + np.array([.97, .97, .99]) * k_
        f_ = np.tile((smooth(.02, .55, np.broadcast_to(ph, Y.shape)) * smooth(258, 330, Y) * smooth(1.0, .45, np.linspace(0, 1, ny)[:, None]))[::-1].reshape(-1), len(m.v) // Y.size)[:, None]      # 가장자리는 모두 겉면 색으로 풀림 (끝이 잘린 판으로 보이지 않게)
        m.col = 1 - (1 - m.col) * f_
        m.line = np.zeros(len(m.v)); m = orient(m); m.how = dict(loose=dict(web=2.4, mmd=2.0, vrc=1.5), share=('back_inner', -1)); out.append(m)

    # 삐져나온 가는 가닥: 귀 뒤 좌우 (원본의 고리 모양 틈)
    for s in (1, -1):
        pts = H(CX + np.array([108, 126, 138, 152, 165, 174.5, 177, 170, 150]) * s, [276, 297, 317, 335, 350, 365, 380, 396, 410], [872, 880, 890, 901, 910, 916, 917, 916, 926])      # 두 끝은 맨 옆 가닥의 앞쪽 가장자리 밑으로 들어감
        w = [(0, .5), (.2, 1), (.55, .82), (.8, .9), (1, .5)]
        m = lock('wisp' + ('_L' if s > 0 else '_R'), pts, 6.4, 4.6, [0.3 * s, .2, 1.0], var=1, n=34, nu=9, wprof=w, dark=.95)
        m.line = (np.ones(len(m.v)) if m.line is None else m.line) * smooth(.985, .90, m.uv[:, 1])      # 머리 속에 묻힌 끝은 테두리를 그리지 않음
        out.append(m)
    return out


def side_strands():
    """귀 앞에서 어깨 앞으로 내려오는 옆머리 세 가닥. 원본의 정면과 측면 그림에서 모두 넓게 보이도록, 얼굴 옆 모서리를 비스듬히 감싸는 방향으로 놓음 (자리는 두 그림의 테두리를 재서 정함)
    굵은 가닥 A 는 턱 옆에서 가슴 앞으로, 가닥 B 는 그 뒤에서 귀 밑까지 채우고, 가는 가닥 C 는 A 의 안쪽 가장자리에서 갈라짐"""
    out = []
    grad = lambda m: ramp(CHIN + (CH - m.v[:, 1]) * 100, [(292, '#3c5298'), (304, '#40589f'), (322, '#4862ac'), (345, '#4a68b3'), (372, '#4a6fba'), (392, '#4d7cc6'), (408, '#5588d2'), (420, '#5f90d8')])      # 뿌리는 위쪽 큰 가닥의 그늘
    for s in (1, -1):
        t_ = '_L' if s > 0 else '_R'
        def add(name, pts, turn, w, wide, th, **k):
            """pts: (가운데에서 옆으로, 높이, 깊이), turn: 높이 -> 겉이 보는 쪽 (0 앞, 90 옆), w: 가장 넓은 반폭, wide: 높이 -> 그 몇 배"""
            p = np.array(pts, float); q = prof(turn); y = curve(p, 60)[:, 1]; b = np.array(wide, float)
            def face_(ts, X): a = np.radians(q(CHIN + (CH - X[:, 1]) * 100)); return np.stack([np.sin(a) * s, 0 * a + .05, np.cos(a)], 1)
            out.append(lock(name + t_, H(CX + p[:, 0] * s, p[:, 1], p[:, 2]), w, th, face_, col=grad, wprof=list(zip(np.linspace(0, 1, 60), np.interp(y, b[:, 0], b[:, 1]))), sec=section(res(k.get('nu', 13), 6), 1.0, .34, .85), **k))      # 속은 납작하게: 옷 위에 얹히는 쪽
        # 뿌리는 위쪽 큰 가닥의 끝 바로 위에서, 뺨에 붙은 자리에서 시작 (더 올리면 위쪽 가닥이 흔들릴 때 밖으로 비집고 나옴)
        add('front_strand', [(86, 272, 846), (85, 284, 845), (83, 295, 843.5), (80.5, 306, 841), (78, 320, 838), (75.5, 333, 833), (71, 346, 823.5), (65, 359, 812), (61.5, 371, 804.5), (63, 382, 801.5), (68.5, 393, 801.5), (73.5, 402, 801), (72, 410, 798), (65, 415, 794.5), (55, 418, 790)],
            [(300, 51), (330, 49), (350, 42), (368, 30), (388, 30), (402, 38), (418, 30)], 18, [(272, .5), (282, .85), (292, .98), (306, 1), (335, 1), (347, .92), (359, .85), (371, .82), (382, .77), (393, .67), (402, .57), (410, .46), (415, .29), (418, .02)], 7.5, var=2, n=46)
        add('front_strand_b', [(97, 268, 867), (96, 280, 866), (94.5, 292, 862.5), (92.5, 305, 858.5), (91, 320, 854), (91.5, 333, 849), (92, 344, 842), (90.5, 352, 834.5), (87.5, 359, 827.5), (82, 365, 821), (73.5, 370, 815.5)],
            [(300, 58), (330, 56), (350, 54), (371, 45)], 11.5, [(268, .5), (280, .9), (292, 1), (325, 1), (335, .95), (344, .78), (352, .58), (359, .44), (365, .33), (370, .02)], 6, var=3, n=38, nu=11)
        add('front_strand_c', [(70, 322, 827), (65, 338, 818), (58.5, 352, 808.5), (52.5, 366, 797), (49.5, 376, 792.5), (51, 384, 791.5), (58, 391, 793.5)], [(330, 40), (360, 26), (391, 24)], 5.0, [(322, .3), (336, 1), (376, .85), (384, .6), (391, .02)], 5, var=1, n=30, nu=9)
    return out


AHOGE_D = lambda c: 841.0 + (np.asarray(c, float) - 812.0) * .9          # 원본 측면 그림에서는 머리띠에 붙어 있음. 머리띠를 바로 세운 만큼(29px) 뒤로 옮겨 정수리 위에 놓음


def ahoge():
    """바보털: 머리띠 앞에 붙은 뿌리에서 나와 정수리 위로 휘어진 가닥"""
    c = np.array([(818, 108), (811, 100.5), (802.5, 91.5), (798.5, 78), (804, 62), (816, 50), (834, 42.5), (854, 42), (871, 49), (880.5, 61), (879.5, 74)], float)
    f = np.array([(329, 108), (322.5, 100.5), (315.5, 91), (311.5, 78), (314, 63), (322, 51), (336, 43), (353, 41.5), (369, 47), (381, 57), (387.5, 69)], float)
    # 정면·측면 그림이 둘 다 고리로 보이도록 비스듬히 놓음
    k = np.array([0, .25, .6, .9] + [1.0] * 7)               # 원근 때문에 낮아 보이는 만큼 고리를 올리고 옆으로 옮김 (뿌리는 그대로)
    x = 345.5 + (f[:, 0] - 346.5) + 4.0 * k
    pts = H(x, (c[:, 1] + f[:, 1]) / 2 - .5 - 6.5 * k, AHOGE_D(c[:, 0]))
    wp = prof([(0, .10), (.05, .20), (.16, .66), (.34, 1), (.55, .92), (.8, .5), (1, .02)])
    m = strand(pts, lambda t: wp(t) * .066, lambda t: wp(t) * .046, [-.18, .25, 1.0], n=res(48, 18), sec=section(res(12, 6), 1, .8, .9), mat='hair_lock', name='ahoge')
    m.uv = np.stack([np.full(len(m.v), .055), m.uv[:, 1]], 1)
    m.col = np.repeat(rgb('#4d67b3')[None], len(m.v), 0)
    return [lattice.stack([m], 'ahoge')]


def front_pieces():
    """앞머리 셋 + 구레나룻 둘. 조각마다 닫힌 메시 하나"""
    sets = front_hair()
    for q in side_strands(): sets['sideL' if q.v[:, 0].mean() > 0 else 'sideR'].append(q)
    return {k: [lattice.stack(v, dict(bangC='bangs_C', bangL='bangs_L', bangR='bangs_R', sideL='sidelock_L', sideR='sidelock_R')[k])] for k, v in sets.items()}      # 다발은 바탕에 얹힐 뿐이라 합치지 않음 (합치면 이음매가 잘게 쪼개짐)


def back_piece():
    m = lattice.stack(back_hair() + [scalp(), nape()], 'hair_back')      # 가닥은 서로 얹힐 뿐 뚫지 않으므로 합치지 않음 (합치면 이음매가 톱니처럼 쪼개짐)
    # 안쪽(등을 보는 쪽)은 조각에 상관없이 높이로만 정한 한 가지 어두운 색: 겹친 자리가 얼룩지지 않게
    x, y, d = m.v[:, 0] * 100, CHIN + (CH - m.v[:, 1]) * 100, NECK_D - m.v[:, 2] * 100
    o = unit(np.stack([x / np.maximum(EX(y), 1) ** 2, 0 * x, -(d - EC(y)) / np.maximum(ED(y), 1) ** 2], 1))
    t = m.tri(); w = solid.weld_ids(m.v); f = unit(np.cross(m.v[t[:, 1]] - m.v[t[:, 0]], m.v[t[:, 2]] - m.v[t[:, 0]]))
    most = np.full(w.max() + 1, -1.0)                        # 점마다, 닿은 면 가운데 가장 바깥을 보는 정도 (바깥 면과 이어진 자리는 물들이지 않음)
    for i in range(3):
        np.maximum.at(most, w[t[:, i]], (f * o[t[:, i]]).sum(1))
    k = (smooth(.0, -.40, most[w]) * smooth(285, 340, y))[:, None]
    lk = np.zeros(len(m.v), bool); lk[t[m.tm == m.mats.index('hair_lock')]] = True
    tone = np.array([.80, .835, .92]); m.col = m.col * (1 - k) + np.where(lk[:, None], hair_col(m.v), 1.0) * tone * k
    return [m]


# ---------------------------------------------------------------- 텍스처
BASE, LINE, DARK, HI = '#4a64af', '#25316b', '#364a90', '#6485d6'


def tex_front():
    S = 8.6
    c = Canvas(0, 0, 236, 230 / 1.0 * 1.0, S, bg=BASE)
    k = c.c
    q = lambda pts, cv=P: [(np.degrees(a) + 118, y - 95) for a, y in cv(pts)]
    mir = lambda pts: [(236 - x, y) for x, y in pts]

    def both(fn, pts):
        fn(pts); fn(mir(pts))
    # 위·아래 은은한 명암
    c.vgrad(0, 60, [(0, '#4660aa', 1), (1, BASE, 1)]); k.rectangle(0, 0, 236, 40); k.fill()
    # 가운데 앞머리 끝: 피부가 비치는 연보라
    import cairocffi as cairo
    c.path(q([(313, 212), (330, 208), (350, 208), (377, 212), (380, 240), (366, 268), (336, 266), (312, 240)]))
    c.vgrad(210 - 95, 262 - 95, [(0, '#4f67b1', 0), (.35, '#6072b5', .75), (.7, '#7b82bb', .95), (1, '#8f90c0', 1)]); k.fill()
    both(lambda p: (c.path(p), c.vgrad(212 - 95, 246 - 95, [(0, '#4f67b1', 0), (1, '#6a78b8', .85)]), k.fill()), q([(312, 208), (287, 208), (284, 246), (300, 246)]))
    # 앞머리 바깥 가닥과 옆머리도 끝이 살짝 밝게 (높이로만 정함: 가닥이 넓어져도 경계가 보이지 않게)
    both(lambda p: (c.path(p), c.vgrad(262 - 95, 310 - 95, [(0, '#4a64af', 0), (1, '#5d74bb', .75)]), k.fill()), q([(-34, 250), (-118, 250), (-118, 324), (-34, 324)], D))
    # 가르마 그늘
    both(lambda p: c.blob(p, DARK, .8), q([(337.6, 125.4), (331, 121), (325, 121.6), (318, 126.6), (309, 136.6), (316, 131.6), (324, 127.4), (331, 125)]))
    # 결 선
    both(lambda p: c.stroke(p, 0.525, LINE, .95), q(ARCH))
    for pts, w, al, tp in [([(341.6, 127), (333, 144), (328.4, 164), (328, 182), (332, 200), (341, 220), (350, 233)], .85, .7, 'end'),
                           ([(355.6, 176), (355.6, 200), (355.8, 220), (357.6, 236), (361, 250)], .95, .85, 'start'),
                           ([(356, 128), (364, 140), (370.6, 156), (374.6, 172), (377, 190)], .95, .8, 'start'),
                           ([(329.4, 128), (326.4, 132), (324.6, 138)], .7, .5, 'end'),
                           ([(326.4, 216), (328, 228), (331, 240)], .8, .7, 'start'), ([(347, 254), (351, 258), (353.6, 261)], .6, .6, 'start')]:
        c.stroke(q(pts), w * .52, LINE, al, taper=tp)
    c.stroke(q([(322, 147), (317.4, 162), (314, 180), (313.2, 192)]), .5, LINE, .85, taper='start')
    both(lambda p: c.stroke(p, 0.475, LINE, .8, taper='start'), q([(293, 194), (289.4, 207), (287.4, 220), (287.6, 230)]))
    both(lambda p: c.stroke(p, 0.4, LINE, .45, taper=True), q([(281, 196), (275.6, 214), (274, 234), (276, 250)]))
    # 옆머리 결 (각도 좌표)
    for pts, w, al in [([(-73, 178), (-76.5, 208), (-77, 240), (-74, 270), (-68, 292)], .9, .6), ([(-60, 206), (-60.6, 236), (-59, 262), (-53, 284)], .8, .42),
                       ([(-91, 176), (-94, 204), (-94.4, 236), (-90, 264)], .8, .5), ([(-66, 250), (-64, 272), (-57, 290)], .7, .4)]:
        both(lambda p: c.stroke(p, w * .52, LINE, al, taper=True), q(pts, D))
    # 하이라이트: 원본의 빛 조각 (모서리가 둥글고 아래로 갈수록 옅어짐)
    def soft(p, al):
        y = [v for _, v in p]
        k.push_group(); c.path(p); c.src('#6684d2'); k.fill_preserve(); k.set_line_width(1.1); k.stroke(); k.pop_group_to_source()
        g = cairo.LinearGradient(0, min(y), 0, max(y) + 1)
        for o, m in ((0, .55), (.25, 1), (.6, .85), (1, .38)):
            g.add_color_stop_rgba(o, 0, 0, 0, al * m)
        k.mask(g)
    for pts, al in [([(331.2, 168.6), (333, 171.4), (341, 172.6), (350, 171.8), (353.2, 170), (353.4, 183.4), (349, 184), (345, 187), (338, 186.8), (333.6, 183.4), (331.2, 183.4)], .95),
                    ([(356.6, 171), (359.6, 171.4), (359.6, 181.4), (357, 182)], .85), ([(363.6, 171), (366.6, 171.4), (366.2, 182.4), (363.6, 182.8)], .85), ([(320.6, 168), (323.6, 168.4), (323.2, 180), (320.6, 179.4)], .8)]:
        soft(q(pts), al)
    for pts, al in [([(294.8, 161), (299, 163.6), (301.2, 167.6), (298, 175.8), (291.8, 174.6), (289.8, 170.6)], .9), ([(302.6, 167.6), (304.8, 168), (300.6, 176.2), (299.8, 175.8)], .7),
                    ([(272.8, 150.6), (279, 149.4), (281.2, 157), (277.2, 164.2), (273.4, 166), (271.6, 159)], .95), ([(283, 157.2), (284.8, 158), (280.6, 167.6), (279.6, 167)], .7)]:
        both(lambda p: soft(p, al), q(pts))
    for pts, al in [([(-68, 150), (-74, 152), (-76, 162), (-70, 163)], .8), ([(-79, 156), (-81, 157), (-83, 166), (-81, 166)], .7)]:
        both(lambda p: soft(p, al), q(pts, D))
    return c.png()


def _sheet_phi(kind):
    """원본 후면(px, y) / 측면(d, y) 좌표 -> 겉면의 각도"""
    f = np.linspace(-89, 89, 357) if kind == 'back' else np.linspace(0, 100, 201)

    def g(pts):
        o = []
        for a, y in pts:
            p = sheet(f, np.full(len(f), float(y)))
            if kind == 'back':
                o.append((np.interp(1445.5 - a, p[:, 0] * 100, f), y))
            else:
                d = NECK_D - p[:, 2] * 100
                j = int(np.argmax(d)); o.append((np.interp(-a, -d[j:], f[j:]), y))
        return o
    return g


def hexof(c):
    return '#%02x%02x%02x' % tuple(int(round(x * 255)) for x in np.clip(c, 0, 1))


def tex_dome():
    """뒷머리 겉면: 가로 각도 120 ~ -120 도, 세로 95~505. 원본 뒷모습·옆모습의 결을 그대로 옮김"""
    c = Canvas(0, 0, 240, 410, 5.4, bg=BASE)
    yy = np.arange(196, 508, 6.0); b0 = np.array([int(BASE[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    mixed = lambda y: hexof(b0 + (hair_col(np.array([[0, CH + (CHIN - y) / 100, 0]]))[0] - b0) * float(smooth(200, 288, y)))      # 바탕색에서 가닥 색으로 단 없이
    c.vgrad(yy[0] - 95, 505 - 95, [((y - yy[0]) / (505 - yy[0]), mixed(y), 1) for y in yy if y <= 505])
    c.c.rectangle(0, yy[0] - 95, 240, 410); c.c.fill()
    gb, gs = _sheet_phi('back'), _sheet_phi('side')
    qb = lambda pts: [(120 - f, y - 95) for f, y in gb(pts)]
    qs = lambda pts, s=1: [(120 - s * f, y - 95) for f, y in gs(pts)]
    LINE_, SH = '#2c3a7c', '#3f58a4'
    # 결 선: 정수리에서 어깨까지는 가닥 가운데를 따라 흐르는 가는 선만 (각도, 높이). 가닥 사이의 선은 모양이 스스로 만듦
    for f0, f1, y0, y1, al in [(-36.5, -35.0, 122, 258, .55), (-22.0, -21.0, 200, 281, .45), (-7.6, -6.6, 134, 216, .42), (6.6, 7.4, 222, 283, .55), (21.8, 20.6, 118, 206, .52), (34.8, 36.4, 204, 281, .5),
                               (50.8, 49.6, 150, 256, .5), (-49.4, -50.8, 196, 279, .5), (64.2, 65.2, 206, 280, .42), (-65.2, -64.0, 160, 262, .45), (78.4, 79.2, 214, 282, .4), (-79.2, -78.4, 222, 283, .4)]:
        t = np.linspace(0, 1, 9); c.stroke([(120 - (f0 + (f1 - f0) * k + .5 * np.sin(np.pi * k)), y0 + (y1 - y0) * k - 95) for k in t], .48, LINE_, al, taper=True)
    # 목 옆 안쪽 면의 결 (앞에서 어깨 너머로 보이는 자리)
    for pts, w, al, tp in [([(963, 330), (970, 345), (990, 380), (1006, 410), (1014, 440), (1016, 462)], 1.0, .8, True), ([(923, 330), (931, 350), (951, 376), (976, 396), (998, 421), (1012, 446)], 1.0, .85, True),
                           ([(895, 328), (905, 354), (925, 394), (940, 424)], .9, .6, True), ([(960, 410), (972, 440), (973, 460), (964, 484)], .85, .6, True), ([(982, 404), (996, 432), (996, 460), (988, 484)], .85, .5, True)]:
        for s in (1, -1):
            c.stroke(qs(pts, s), w * .50, LINE_, al, taper=tp)
    # 빛: 원본의 짧은 빛 조각 (모서리가 둥근 네모)
    for pts, al in [([(1368, 158), (1375, 143), (1380, 146), (1379, 157), (1373, 164)], .80), ([(1379, 156), (1388, 158), (1385, 170), (1377, 167)], .75), ([(1406, 164), (1426, 170), (1425, 181), (1404, 176)], .85),
                    ([(1434, 175), (1438, 175), (1438, 182), (1434, 182)], .7), ([(1494, 168), (1501, 165), (1501, 172), (1495, 174)], .65), ([(1514, 158), (1519, 154), (1518, 161), (1515, 163)], .55), ([(1523, 145), (1526, 142), (1528, 151), (1526, 152)], .7)]:
        k = c.c; k.push_group(); c.path(qb(pts)); c.src('#6787d6'); k.fill_preserve(); k.set_line_width(1.6); k.stroke(); k.pop_group_to_source(); k.paint_with_alpha(al * .85)
    return c.png()


def tex_lock():
    """긴 다발 결 4종 (정점 색에 곱함)"""
    c = Canvas(0, 0, 4, 4, 192, bg='#ffffff')
    k = c.c
    L, S = '#959dc8', '#cdd2ea'
    sets = [([[(.38, .10), (.44, .36), (.36, .62), (.48, .93)]], [[(.0, .3), (.16, .5), (.10, .8), (.0, .9)]]),
            ([[(.60, .16), (.52, .42), (.62, .70), (.54, .95)]], [[(1, .2), (.82, .45), (.90, .75), (1, .85)]]),
            ([[(.46, .22), (.55, .48), (.44, .74), (.52, .95)]], []),
            ([[(.56, .08), (.48, .34), (.58, .64), (.50, .93)]], [[(1, .4), (.80, .6), (.88, .85), (1, .95)]])]
    for i, (lines, shades) in enumerate(sets):
        k.save(); k.rectangle(i, 0, 1, 4); k.clip()
        for s in shades:
            c.blob([(i + x, y * 4) for x, y in s], S, .9)
        for ln in lines:
            c.stroke([(i + x, y * 4) for x, y in ln], .020, L, .85, taper=True, n=70)
        k.restore()
    return c.png()
