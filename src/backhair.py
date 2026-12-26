"""뒷머리 가닥: 정수리에서 끝까지 이어진 넓은 가닥 12개를 나란히 놓고 가장자리만 기와처럼 겹침.
그 밑에는 반 칸 어긋난 안쪽 가닥과 받침 층. 합치기(불리언)를 하지 않아 와이어가 가닥을 따라 곧게 흐름.
비율은 VRoid 샘플 모델(CC0)을 재서 정함: 간격 약 14도, 폭은 길이의 30~50% 에서 가장 넓고 60% 부터 가늘어짐"""
import numpy as np
from scipy.interpolate import PchipInterpolator, make_interp_spline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

import hair
import lattice
from hair import EB, EC, ED, EX, band_line, dome, hair_col, sheet
from geo import *

NF = 420                                                     # 가운데 선을 나누는 수
SPAN = 86.0                                                  # 뒤 가운데에서 옆 끝까지 (도)
YS = 290.0                                                   # 이 높이 위는 돔 무늬(빛 조각), 아래는 가닥 무늬
SPLIT = 440.0                                                # 이 높이까지는 이웃과 맞닿아 있고, 밑으로는 갈라짐
px = lambda P: (P[..., 0] * 100, CHIN + (CH - P[..., 1]) * 100, NECK_D - P[..., 2] * 100)
phi_of = lambda x, y, d: np.degrees(np.arctan2(x / EX(y), (d - EC(y)) / ED(y)))
off_of = lambda x, y, d: (np.hypot(x / EX(y), (d - EC(y)) / ED(y)) - 1) * (EX(y) + ED(y)) / 2

# 아래쪽 가운데 선 (가운데에서 옆으로 px, 높이 px, 깊이 px): 시험판에서 고른 말린 끝 모양
B1 = [(178, 437, 946), (187, 459, 952), (188, 478, 957), (185, 495, 960), (189, 509, 966), (201, 514, 973), (213, 504, 981)]
B2 = [(165, 440, 973), (168, 472, 971), (172, 502, 962), (178, 523, 956), (177, 540, 955), (168, 554, 963), (155, 560, 976)]
B3 = [(144, 440, 1013), (147, 471, 1007), (149, 499, 995), (150, 521, 991), (147, 538, 996), (136, 550, 1009), (120, 553, 1022)]
B4 = [(115, 438, 1047), (118, 466, 1046), (113, 497, 1036), (106, 523, 1031), (106, 543, 1036), (101, 557, 1050), (86, 558, 1071)]
B5 = [(66, 436, 1076), (71, 462, 1077), (72, 491, 1066), (67, 519, 1054), (58, 545, 1047), (52, 564, 1048), (51, 581, 1056), (57, 592, 1067)]
B6 = [(21, 436, 1080), (25, 461, 1083), (30, 486, 1076), (32, 511, 1064), (28, 535, 1056), (19, 553, 1058), (6, 563, 1069), (-7, 561, 1082)]
B7 = [(-20, 436, 1080), (-20, 461, 1084), (-23, 486, 1077), (-29, 512, 1064), (-37, 537, 1056), (-48, 555, 1057), (-61, 561, 1068), (-72, 555, 1082)]
B8 = [(-64, 436, 1076), (-70, 462, 1076), (-74, 491, 1065), (-73, 519, 1053), (-66, 544, 1046), (-55, 561, 1048), (-42, 568, 1058), (-31, 564, 1070)]
# 안쪽 가닥 (바깥 가닥 사이로 끝만 보임)
I0 = [(0, 440, 1067), (-3, 474, 1067), (-5, 506, 1054), (-3, 536, 1043), (3, 561, 1040), (8, 580, 1043), (9, 594, 1050)]
I1 = [(43, 442, 1056), (49, 468, 1053), (54, 492, 1043), (51, 516, 1034), (43, 540, 1031), (35, 557, 1033), (25, 568, 1040), (15, 571, 1049)]
I2 = [(87, 436, 1045), (90, 464, 1046), (86, 494, 1036), (79, 521, 1030), (76, 547, 1029), (81, 567, 1028), (91, 580, 1023), (103, 581, 1017)]
I3 = [(114, 440, 1022), (118, 470, 1028), (117, 499, 1018), (119, 521, 1005), (127, 537, 997), (139, 547, 992), (152, 547, 992)]
I4 = [(145, 440, 978), (148, 471, 975), (151, 498, 966), (153, 518, 960), (152, 534, 963), (145, 545, 970), (133, 548, 980)]
I5 = [(165, 438, 945), (163, 464, 942), (159, 487, 938), (158, 506, 936), (162, 520, 935), (171, 527, 937)]
# 속 가닥 (목덜미에서 나와 뒷머리 속을 채움): 두상과 바깥 가닥 사이의 빈 자리를 한 겹 더 막아, 아래에서 올려다봐도 속이 비어 보이지 않게 함
# 허리 리본(높이 482 부터) 위에서 끝남
C0 = [(0, 440, 1020), (-1, 452, 1020), (-2, 464, 1017), (0, 474, 1012)]
C1 = [(62, 440, 1012), (64, 451, 1011), (65, 462, 1008), (62, 471, 1004)]
C2 = [(108, 440, 990), (111, 450, 989), (112, 461, 986), (109, 470, 983)]
C3 = [(134, 440, 958), (137, 449, 957), (138, 458, 955), (136, 466, 953)]
BROAD = [(0, 1.0), (.18, 1.0), (.34, .96), (.48, .84), (.60, .70), (.70, .60), (.80, .505), (.91, .265), (1, .0)]      # 바깥 가닥 (폭을 넓힌 만큼 끝은 도로 좁힘)
WIDE = [(0, 1.0), (.18, 1.0), (.36, .93), (.52, .82), (.66, .74), (.80, .58), (.91, .30), (1, .0)]      # 갈라진 뒤의 폭: 천천히 가늘어지다 끝에서 말림


ease = lambda y: smooth(292, 438, y)                        # 등 뒤로 퍼지는 몫: 목덜미부터 서서히


def _mirror(p, dy=0.0, dx=0.0):
    """좌우를 똑같게 하지 않음: 끝으로 갈수록 dy, dx 만큼 다르게"""
    q = np.array(p, float); t = np.linspace(0, 1, len(q)) ** 1.3
    q[:, 1] += dy * t; q[:, 0] = -(q[:, 0] + dx * t); return q


class Strand:
    """가닥 하나. top: 정수리 쪽 각도, line: 아래쪽 가운데 선, rank: 겹칠 때 위아래 (큰 쪽이 위)"""

    def __init__(s, name, rank, line, w, th, top=None, off=0.0, y0=None, wprof=WIDE, var=0, tone=1.0, line_=1.0, hw=6.0):
        s.ta = s.tb = s.roll = 0.0      # 단면의 기울기·휨 (px): 이웃한 가닥과 가장자리 높이를 맞추는 몫
        s.name, s.rank, s.low, s.w, s.th, s.off, s.y0, s.wp, s.var, s.tone, s.ink, s.hw0 = name, rank, np.array(line, float), w, th, off, y0, prof(wprof), var, tone, line_, hw
        s.a1 = float(phi_of(*s.low[0])); s.top = s.a1 if top is None else top; s.L = s.R = None; s.eL = s.eR = s.fade = 0.0; s.sL = s.sR = False

    def center(s, y):
        """윗부분의 각도: 정수리에서는 고르게, 내려오면서 제 갈라지는 자리로"""
        return s.top + (s.a1 - s.top) * smooth(190, SPLIT - 6, y)

    def build(s):
        lo = s.low; y0 = 98.0 if s.y0 is None else s.y0; Y = np.linspace(y0, SPLIT - 12, 170)
        s.ease = ease(Y); of = s.off + (float(off_of(*lo[0])) - s.off) * s.ease; A = sheet(s.center(Y), Y, of)
        if s.y0 is None: A[0] = H(CX, 98.0, 871.0)
        P = np.concatenate([A, H(CX + lo[:, 0], lo[:, 1], lo[:, 2])]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; ok = np.r_[True, np.diff(d) > 1e-6]
        f = make_interp_spline(d[ok], P[ok], 3); s.s = np.linspace(0, d[-1], NF); C = f(s.s); C = np.stack([gaussian_filter1d(C[:, k], 2.5, mode='nearest') for k in range(3)], 1); C[0], C[-1] = P[0], P[-1]
        for sg, y1, wd in ((22, 436, 34), (13, 446, 34)):      # 등에 붙은 부분과 늘어진 부분이 만나는 자리가 각지지 않게 둥글림
            q = np.stack([gaussian_filter1d(C[:, k], sg, mode='nearest') for k in range(3)], 1); y = px(C)[1]; up_ = np.arange(NF) < int(np.argmax(y > 484)) if (y > 484).any() else smooth(1.0, .74, np.arange(NF) / NF); C = C + (q - C) * (np.exp(-((y - y1) / wd) ** 2) * up_ * (1 - smooth(446, 484, y)))[:, None]
        T = unit(np.gradient(C, axis=0)); x, y, dd = px(C); s.sj = float(np.interp(SPLIT, np.maximum.accumulate(y) + np.arange(NF) * 1e-7, s.s))
        o = unit(np.stack([x / np.maximum(EX(y), 1) ** 2, 0 * x, -(dd - EC(y)) / np.maximum(ED(y), 1) ** 2], 1)); N = unit(o - (o * T).sum(1, keepdims=True) * T)
        e = sheet(np.array([s.top + 3.0]), np.array([330.0])) - sheet(np.array([s.top - 3.0]), np.array([330.0])); i = int(np.argmin(np.abs(y - 330))); W = np.cross(N, T); sg = 1 if (W[i] * e[0]).sum() > 0 else -1; W = W * sg
        r_ = np.arcsin(np.clip(s.ta / (s.w / 2), -.8, .8)) * smooth(330, 428, y) + np.radians(s.roll) * smooth(436, 478, y); N = unit(N * np.cos(r_)[:, None] - W * np.sin(r_)[:, None])
        for j in range(int(np.searchsorted(s.s, s.sj + .30 * (d[-1] - s.sj))), NF):      # 말리는 자리부터는 비틀림 없는 틀
            v = np.cross(T[j - 1], T[j]); c = float(T[j - 1] @ T[j]); q = N[j - 1]; q = q + np.cross(v, q) + np.cross(v, np.cross(v, q)) / (1 + max(c, -.9)); N[j] = unit(q - (q @ T[j]) * T[j])
        W = np.cross(N, T) * sg
        t = np.clip((s.s - s.sj) / (d[-1] - s.sj), 0, 1); w = s.w / 200 * np.maximum(s.wp(t), 0)
        ks = ((np.gradient(T, axis=0) / np.maximum(np.linalg.norm(np.gradient(C, axis=0), axis=1), 1e-9)[:, None]) * W).sum(1); lim = .82 / np.maximum(np.abs(gaussian_filter1d(ks, 3)), 1e-6)      # 급히 휘는 안쪽은 접히지 않게 좁힘
        s.wl = np.where(ks < 0, np.minimum(w, lim), w); s.wr = np.where(ks > 0, np.minimum(w, lim), w)
        s.wl, s.wr = (np.minimum(w, gaussian_filter1d(q, 4, mode='nearest')) for q in (s.wl, s.wr)); s.wl[-1] = s.wr[-1] = 0
        s.yo, s.of = Y, of; s.C0, s.N, s.T, s.W, s.y, s.t = C, N, T, W, y, t; s.k = np.maximum.accumulate(smooth(SPLIT - 62, SPLIT + 12, y)); s.push = np.zeros(NF)
        s.h = s.th / 200 * np.clip(np.maximum(s.wp(t), 0) ** .75 * 1.08, 0, 1) if s.y0 is None else s.th / 200 * np.clip(np.maximum(s.wp(t), 0) ** .6, 0, 1); return s

    # ---- 폭과 두께 (윗부분은 이웃과의 경계, 아랫부분은 제 폭)
    def edges(s, y):
        """윗부분의 왼쪽·오른쪽 가장자리까지의 각도 (겹치는 몫 포함)"""
        c = s.center(y)
        return (c - s.L(y), s.R(y) - c) if s.L else (np.full(len(y), s.hw0),) * 2

    def step(s, y, u):
        """이웃과 겹칠 때의 단차 (px). 정수리 쪽은 낮게, 갈라지는 자리는 높게. 맨 옆 경계(sL, sR)는 늘 바짝"""
        y = np.asarray(y, float).reshape(-1, 1); f = .70 + .30 * smooth(296, 384, y) + .55 * smooth(392, 452, y) * (1 - s.fade); q = 1 - s.fade * ease(y)
        return (s.eL * (1 if s.sL else f) * (1 - u) + s.eR * (1 if s.sR else f) * (1 + u)) / 2 * q

    def surf(s, i, u, h):
        """가운데 선의 i 번째에서 단면 (u: -1 왼쪽 ~ 1 오른쪽, h: 1 겉 ~ -1 속) 의 자리. i 는 소수도 됨"""
        g = lambda a: np.stack([np.interp(i, np.arange(NF), a[:, k]) for k in range(3)], 1) if a.ndim == 2 else np.interp(i, np.arange(NF), a)
        C = g(s.C0 + s.N * s.push[:, None]); N, W, y, k, wl, wr, th = unit(g(s.N)), unit(g(s.W)), g(s.y), g(s.k), g(s.wl), g(s.wr), g(s.h); x_, y_, d_ = px(C); yy = np.minimum(y_, SPLIT + 14)
        root = np.clip((y - 98) / 60, 0, 1) if s.y0 is None else smooth(s.y0, s.y0 + 40, y); hl, hr = s.edges(yy); hl, hr = hl * (1 if s.y0 is None else root), hr * (1 if s.y0 is None else root)
        lift = s.step(y, u[None]) * (root * (1 - smooth(.25, .7, g(s.t))))[:, None]
        lift = lift + (s.ta * u[None] + s.tb * u[None] ** 2) * ease(yy)[:, None] * (1 - k)[:, None]; bend = s.tb * u[None] ** 2 * (k * (1 - smooth(.0, .35, g(s.t))))[:, None]
        b_ = np.where(h > 0, 3.6, 2.2)[None] * (root * (1 if s.y0 is None else 1.2))[:, None] / 100
        pc, of = s.center(yy), np.interp(yy, s.yo, s.of); U = sheet(pc[:, None] + np.where(u < 0, u, 0)[None] * hl[:, None] + np.where(u > 0, u, 0)[None] * hr[:, None], np.repeat(yy[:, None], len(u), 1), of[:, None] + 100 * (h[None] * b_) + lift)
        U = U + ((C - sheet(pc, yy, of)) * smooth(103, 130, y)[:, None])[:, None]
        V = C[:, None] + W[:, None] * (np.where(u < 0, u, 0)[None] * wl[:, None] + np.where(u > 0, u, 0)[None] * wr[:, None])[..., None] + N[:, None] * (h[None] * th[:, None] + (lift + bend) / 100)[..., None]
        return U * (1 - k[:, None, None]) + V * k[:, None, None]


def ring(nu, nb, p=2.3, flat=.62):
    """단면: 겉은 볼록(nu 점), 속은 납작(nb 점)"""
    a = np.linspace(-1, 1, nu); a = np.sign(a) * np.abs(a) ** .92; b = np.linspace(1, -1, nb + 2)[1:-1]
    return np.concatenate([a, b]), np.concatenate([1 - np.abs(a) ** p, -flat * (1 - np.abs(b) ** p)])


def layout():
    """가닥 목록과 이웃 사이의 경계"""
    out = [('1R', _mirror(B1, -4, 3), 39, 12), ('2R', _mirror(B2, -8, 3), 46, 13), ('3R', _mirror(B3, -5, -3), 50, 13), ('4R', _mirror(B4, 3, 3), 53, 13), ('8', B8, 52, 13), ('7', B7, 48, 14),
           ('6', B6, 48, 14), ('5', B5, 52, 13), ('4L', B4, 53, 13), ('3L', B3, 50, 13), ('2L', B2, 46, 13), ('1L', B1, 39, 12)]
    n = len(out); wid = np.array([13.6, 14.6, 15.0, 13.9, 14.6, 13.8, 14.6, 13.9, 14.8, 14.3, 14.6, 13.9]); e = -SPAN + np.r_[0, np.cumsum(wid)] / wid.sum() * 2 * SPAN      # 정수리 쪽 경계 (조금씩 다르게)
    RANK = dict(zip('12345678', (3.0, 2.5, 2.7, 2.9, 2.8, 2.75, 2.88, 2.85)))      # 갈라지는 자리에서 바깥에 놓인 가닥이 위. 정수리까지 같은 순서로 겹침
    A = [Strand('b_' + nm, RANK[nm[0]], ln, w, th, wprof=BROAD, top=(e[i] + e[i + 1]) / 2, var=i % 4) for i, (nm, ln, w, th) in enumerate(out)]
    yb, lim = band_line(.35); o_ = np.linspace(.3, lim, 200); yy = np.maximum.accumulate(yb(o_)) + np.arange(200) * 1e-6      # 맨 앞 가장자리는 머리띠 선을 따라감 (.3도: 좌우 가닥의 변이 꼭 겹치지 않게)
    front = lambda y: np.where(y < yy[-1], 180 - np.interp(y, yy, o_), 180 - lim)
    low = [s.a1 for s in A]; ov = 1.35
    def edge(i):
        if i == 0: return lambda y: -front(y)
        if i == n: return front
        a, b = e[i], (low[i - 1] + low[i]) / 2; return lambda y: a + (b - a) * smooth(200, SPLIT - 14, y)
    E = [edge(i) for i in range(n + 1)]; c_ = [float(off_of(*s.low[0])) for s in A]; m_ = [c_[0] + 13.5] + [(c_[i] + c_[i + 1]) / 2 for i in range(n - 1)] + [c_[-1] + 13.5]      # 맨 옆 가닥은 앞이 들려 뒤를 조금 봄
    for i, s in enumerate(A): s.ta, s.tb = (m_[i + 1] - m_[i]) / 2, (m_[i + 1] + m_[i]) / 2 - c_[i]
    A[0].roll, A[-1].roll = -20.0, 20.0
    for i, s in enumerate(A):
        s.L = (lambda f, k: lambda y: f(y) - k * np.clip((y - 98) / 50, 0, 1))(E[i], ov if i else 0); s.R = (lambda f, k: lambda y: f(y) + k * np.clip((y - 98) / 50, 0, 1))(E[i + 1], ov if i < n - 1 else 0)
        side = lambda a, b: {a, b} in ({0, 1}, {n - 1, n - 2}); up = lambda a, b: (.7 if side(a, b) else 2.2) if A[a].rank > A[b].rank else (-1.3 if side(a, b) else -1.9)      # 맨 옆 경계는 앞에서 비스듬히 보이므로 바짝 붙임
        s.eL = up(i, i - 1) if i else -7.0; s.eR = up(i, i + 1) if i < n - 1 else -7.0; s.fade = 0.0 if 0 < i < n - 1 else 1.0; s.sL, s.sR = i in (1, n - 1), i in (0, n - 2)
    # 안쪽 가닥: 바깥 가닥 밑에서 시작 (뿌리는 보이지 않음)
    inn = lambda nm, ln, w, th=10, **k: Strand('i_' + nm, k.pop('rank', 1.0), ln, w, th, off=-10.5, y0=k.pop('y0', 300.0), tone=.93, line_=.85, **k)
    A += [inn('0', I0, 30, var=3, rank=.9), inn('1L', I1, 30, var=1, rank=1.0), inn('1R', _mirror(I1, 5, -2), 30, var=2, rank=1.05), inn('2L', I2, 31, var=0, rank=1.2), inn('2R', _mirror(I2, -5, 3), 31, var=3, rank=1.2),
          inn('3L', I3, 31, var=2, rank=1.1), inn('3R', _mirror(I3, 4, 0), 31, var=0, rank=1.1), inn('4L', I4, 29, var=1, rank=1.0), inn('4R', _mirror(I4, -4, 2), 29, var=2, rank=1.0), inn('5L', I5, 25, th=9, var=3, rank=1.1), inn('5R', _mirror(I5, 4, 0), 25, th=9, var=1, rank=1.1)]
    cur = lambda nm, ln, w, off, hw, **k: Strand('c_' + nm, k.pop('rank', .5), ln, w, 9, off=off, y0=246.0, tone=.90, line_=.8, hw=hw, wprof=[(0, 1), (.3, .84), (.6, .56), (.85, .24), (1, 0)], **k)
    A += [cur('0', C0, 40, -45, 15.5, var=0, rank=.6), cur('1L', C1, 38, -42, 15.5, var=2), cur('1R', _mirror(C1, 5, -2), 38, -42, 15.5, var=1), cur('2L', C2, 36, -36, 15.0, var=3, rank=.55), cur('2R', _mirror(C2, -5, 2), 36, -36, 15.0, var=0, rank=.55),
          cur('3L', C3, 32, -28, 14.0, var=1), cur('3R', _mirror(C3, 4, 1), 32, -28, 14.0, var=2)]
    return [s.build() for s in A]


def relax(S, it=70, gap=.006, seen=None):
    """만나는 가닥을 위아래 순서대로 벌림: 위 가닥의 속면이 아래 가닥의 겉면 위에 놓이게"""
    U = np.array([-1, -.6, -.2, .2, .6, 1.0]); fl = .62 * (1 - np.abs(U) ** 2.3); worst = 0; y_ = np.array([s.y for s in S]); act = [np.where((s.y > SPLIT - 26) & (np.arange(NF) < NF - 3))[0] for s in S]
    for k in range(it):
        C = [s.C0 + s.N * s.push[:, None] for s in S]; tr = [cKDTree(c) for c in C]; up = [np.zeros(NF) for _ in S]; dn = [np.zeros(NF) for _ in S]; worst, who = 0, ''
        for i, a in enumerate(S):
            I = act[i]; w = np.where(U[None] < 0, a.wl[I, None], a.wr[I, None]); P = C[i][I][:, None] + a.W[I][:, None] * (U[None] * w)[..., None] - a.N[I][:, None] * (fl[None] * a.h[I, None])[..., None]; Q = P.reshape(-1, 3)
            for j, b in enumerate(S):
                if a.rank <= b.rank: continue
                m = tr[j].query(Q, distance_upper_bound=.42)[1]; ok = (m < NF) & np.isin(m, act[j])
                if not ok.any(): continue
                r = np.repeat(np.arange(len(I)), len(U))[ok]; m = m[ok]; v = Q[ok] - C[j][m]; la, lo, nr = ((v * q[m]).sum(1) for q in (b.W, b.T, b.N)); wb = np.where(la < 0, b.wl[m], b.wr[m]) + .008; ca = (a.N[I[r]] * b.N[m]).sum(1)
                h = np.clip(1 - (np.abs(la) / np.maximum(wb, 1e-4)) ** 2.3, 0, 1); need = np.where((np.abs(la) < wb) & (np.abs(lo) < .05) & (ca > .25), b.h[m] * h + gap - nr, 0); need = np.where(nr > -.20 - b.h[m], need, 0); hit = need > 0
                if not hit.any(): continue
                q = np.minimum(need[hit], .05)
                if need[hit].max() > worst: worst, who = need[hit].max(), a.name + ' / ' + b.name
                f = .7 if b.rank >= 2 else .45; np.maximum.at(up[i], I[r[hit]], q * f); np.maximum.at(dn[j], m[hit], q * (1 - f))
        for s, u, d in zip(S, up, dn):
            g = gaussian_filter1d(np.maximum(u, gaussian_filter1d(u, 6)) - np.maximum(d, gaussian_filter1d(d, 6)), 7, mode='nearest'); s.push = np.clip(s.push + g * .85, -.16, .20) * smooth(SPLIT - 62, SPLIT + 14, s.y); s.push = gaussian_filter1d(s.push, 5.0, mode='nearest') if k < it - 4 else s.push
        if worst < .002: break
    if seen is not None: seen.append((k + 1, worst * 100, who))
    return S


COLS = dict(b=dict(web=(0, 1, 3, 6, 9, 11, 12, 14, 16, 18), mmd=(0, 2, 4, 8, 10, 12, 15, 18), vrc=(0, 3, 6, 9, 12, 18)), i=dict(web=(0, 2, 4, 6, 8, 10, 12, 14, 16), mmd=(0, 2, 5, 8, 10, 13, 16), vrc=(0, 3, 7, 10, 16)))      # 줄일 때 남기는 단면의 점: 겉은 촘촘히, 속은 성기게
JT, JS = 34, 50                                              # 바깥 가닥의 줄: 정수리 ~ JT(무늬가 바뀌는 높이) ~ JS(갈라지는 높이) ~ 끝


def rows(s, n, Y=None):
    """줄 자리: 고르게 나누되 급히 말리는 끝은 더 촘촘히. Y: 갈라지기 전까지 모든 가닥이 함께 쓰는 높이"""
    T = s.T; k = np.linalg.norm(np.gradient(T, axis=0), axis=1) / np.maximum(np.gradient(s.s), 1e-9); w = 1 + .34 * gaussian_filter1d(np.minimum(k, 9), 6); w[-12:] = np.maximum(w[-12:], w[-13] * 1.3)
    c = np.r_[0, np.cumsum((w[1:] + w[:-1]) / 2)]; i = np.interp(np.linspace(0, c[-1], n), c, np.arange(NF))
    if Y is None: return i, 0
    e = int(np.argmax(s.y > SPLIT + 8)); u = np.interp(Y, np.maximum.accumulate(s.y[:e]) + np.arange(e) * 1e-7, np.arange(e)); u[0] = 0; a = np.interp(u[-1], np.arange(NF), c); return np.r_[u, np.interp(np.linspace(a, c[-1], n - len(u) + 1)[1:], c, np.arange(NF))], JT


def levels(S):
    """바깥 가닥들이 함께 쓰는 높이: 가닥마다 고르게 나눈 높이의 평균"""
    def one(s): e = int(np.argmax(s.y > SPLIT + 8)); y = np.maximum.accumulate(s.y[:e]) + np.arange(e) * 1e-7; l = lambda v: np.interp(v, y, s.s[:e]); g = lambda a, b, n: np.interp(np.linspace(l(a), l(b), n), s.s[:e], y); return np.r_[g(98.0, YS, JT + 1), g(YS, SPLIT - 6, JS - JT + 1)[1:]]
    return np.mean([one(s) for s in S if s.y0 is None], 0)


def mesh(s, n, sec, Y=None):
    u, h = sec; m = len(u); i, j = rows(s, n, Y); P = s.surf(i, u, h); y = np.interp(i, np.arange(NF), s.y)
    if s.y0 is None: P[0] = H(CX, 98.0, 871.0)
    else: P[0] = P[0].mean(0)
    P[-1] = s.C0[-1] + s.N[-1] * s.push[-1]; X, Y, D = px(P); up = np.arange(n) <= j
    V, UV, C, L, F, tm, TT = [], [], [], [], [], [], []; base = 0; st = np.interp(i, np.arange(NF), s.s); a, b = s.s[-1], (st[j] if s.y0 is None else 0.0); t = np.clip((st - b) / (a - b), 0, 1)
    ink = s.ink * (np.interp(y, [150, 215, 300, 380, 450], [0, .16, .45, .72, 1.0]) if s.y0 is None else smooth(s.y0 + 60, s.y0 + 130, y)) * np.clip((1 - t) / .05, .35, 1)
    soft = 1 - .9 * (np.where(u < 0, -u, 0) * s.sL + np.where(u > 0, u, 0) * s.sR)[None] * (1 - smooth(424, 456, y))[:, None]      # 맨 옆 경계는 갈라지기 전까지 선을 거의 긋지 않음 (끊어진 선이 보이지 않게)
    for part, (r0, r1) in enumerate(((0, j), (j, n - 1))):
        if r1 <= r0: continue
        q = P[r0:r1 + 1]; k = r1 - r0 + 1; x_, y_, d_ = X[r0:r1 + 1], Y[r0:r1 + 1], D[r0:r1 + 1]
        if part == 0: ph = np.degrees(np.arctan2(q[..., 0], -(q[..., 2] - (NECK_D - 871 + 3 * smooth(98, 126, y_)) / 100))); fi = phi_of(x_, np.maximum(y_, 200), d_); w = smooth(180, 240, y_); uv = np.stack([(120 - (ph * (1 - w) + fi * w)) / 240, (y_ - 95) / 410], -1); uv[0, :, 0] = uv[1, :, 0]; col = np.ones((k, m, 3))
        else: uv = np.stack([np.broadcast_to(((u + 1) / 2 * .92 + .04 + s.var) / 4, (k, m)), np.broadcast_to((.04 + .96 * t[r0:r1 + 1])[:, None], (k, m))], -1); col = hair_col(q.reshape(-1, 3)).reshape(k, m, 3) * s.tone
        g = np.arange(k * m).reshape(k, m); f = np.stack([g[:-1], np.roll(g, -1, 1)[:-1], np.roll(g, -1, 1)[1:], g[1:]], -1).reshape(-1, 4) + base
        V.append(q.reshape(-1, 3)); UV.append(uv.reshape(-1, 2)); C.append(col.reshape(-1, 3)); TT.append(np.repeat(np.interp(i[r0:r1 + 1], np.arange(NF), s.t), m)); L.append((ink[r0:r1 + 1, None] * soft[r0:r1 + 1]).reshape(-1)); tq = np.stack([f[:, [0, 1, 2]], f[:, [0, 2, 3]]], 1).reshape(-1, 3); F.append(tq); tm.append(np.full(len(tq), part)); base += k * m
    v = np.concatenate(V); nr = len(v) // m; I = np.arange(nr * m).reshape(nr, m); two = s.y0 is None      # 무늬가 바뀌는 줄은 두 번 들어 있음
    r = Mesh(v, None, np.concatenate(F), uv=np.concatenate(UV), col=np.concatenate(C), line=np.concatenate(L), name=s.name); r.mats = ['hair_dome', 'hair_lock']
    r = lattice.lat(r, nr, m + 1, I=np.concatenate([I, I[:, :1]], 1)[None], fr=(j, j + 1) if two else (), share=('b', JS + 1) if two else ('i', 0), cols=COLS['b' if two else 'i'], mr=np.r_[np.zeros(j + 1, int), np.ones(nr - j - 2, int)] if two else np.ones(nr - 1, int))
    r.nrm = normals(r); X, Y, D = px(r.v); r.nrm = unit(r.nrm * np.stack([0 * Y + 1, 1 - .85 * smooth(.78, .52, np.concatenate(TT)), 0 * Y + 1], 1))      # 정수리에서 등까지는 머리 겉면의 법선을 섞어, 가닥이 있어도 그늘이 매끈하게
    a = phi_of(X, np.maximum(Y, 200), D); o = dome(np.radians(180 - a), np.minimum(Y, 338))[1]; e = unit(np.stack([X / np.maximum(EX(Y), 1) ** 2, 0 * X, -(D - EC(Y)) / np.maximum(ED(Y), 1) ** 2], 1)); w = smooth(226, 292, Y)[:, None]; o = unit(o * (1 - w) + e * w)
    k = (np.interp(Y, [98, 260, 360, 440, 500], [1.0, .96, .80, .45, .0]) * ((r.nrm * o).sum(1) > -.15))[:, None]; r.nrm = unit(r.nrm * (1 - k) + o * k); return r


def under(S):
    """받침 층: 가닥 사이로 속이 비치지 않게 정수리에서 등까지 한 겹. 가닥의 안쪽 면을 따라 바짝 붙어, 스치는 각도에서도 가닥 밑으로 뒤가 비치지 않음"""
    out = [s for s in S if s.y0 is None]; n = len(out); lod = 0 if DETAIL >= 1 else 1 if DETAIL >= .45 else 2; n1, n2 = ((10, 11), (6, 10), (4, 8))[lod]; y = np.r_[101 + (246 - 101) * np.linspace(0, 1, n1) ** 1.35, np.linspace(246, 404, n2)[1:]]; ph = []
    for i, s in enumerate(out):      # 가닥마다 세 줄: 이웃과 겹치는 띠의 바로 바깥 두 줄과 가운데
        l, r_ = s.L(y), s.R(y); w = 2.7 * np.clip((y - 98) / 50, 0, 1) + .35; ph += [l + (w if i else .5)] + ([s.center(y)] if lod == 0 else []) + [r_ - (w if i < n - 1 else .5)]
    a = np.stack(ph, 1); Y = np.repeat(y[:, None], a.shape[1], 1); low = np.full(a.shape, 99.0); root = np.clip((Y - 98) / 60, 0, 1)
    for s in out:
        c = s.center(y)[:, None]; hl, hr = (q[:, None] for q in s.edges(y)); u = np.where(a < c, (a - c) / np.maximum(hl, 1e-6), (a - c) / np.maximum(hr, 1e-6)); v = np.clip(u, -1, 1)
        lift = s.step(y, v) * root + (s.ta * v + s.tb * v ** 2) * ease(Y)
        o = np.interp(y, s.yo, s.of)[:, None] + lift - 2.2 * .62 * root * (1 - np.abs(v) ** 2.3); low = np.where(np.abs(u) < 1.06, np.minimum(low, o), low)
    low = low - ((1.2, 1.5, 1.9)[lod] + 4.0 * smooth(372, 430, Y)); g = lambda o: sheet(a, Y, low - o)
    m = orient(shell(g(0)[::-1], g(3.0 * np.clip((Y - 97) / 26, .1, 1))[::-1], mat='hair_lock', name='under')); m.uv = np.tile([[.10, .5]], (len(m.v), 1)); m.col = hair_col(m.v) * .93; m.line = np.zeros(len(m.v)); return lattice.of(m, loose=1.8, sink=dict(vrc=1.8))      # VRChat 판에서는 가닥의 면이 안으로 1~2px 들어오므로 더 깊이 (안 그러면 뒤통수에 어두운 마름모가 비집고 나옴)


def strands(info=None):
    S = relax(layout(), seen=info); lod = 0 if DETAIL >= 1 else 1 if DETAIL >= .45 else 2; n, n2 = 84, 52; sec, sec2 = ring(13, 5), ring(11, 5); Y = levels(S)      # 정밀 모델. 줄이는 것은 lattice.py
    return S, [mesh(s, n, sec, Y) if s.y0 is None else mesh(s, n2, sec2) for s in S]
