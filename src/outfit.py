"""의상: 원피스·앞치마·양말·구두·리본. 한 벌이 닫힌 메시 하나가 되도록 조각을 불리언으로 합침

구조는 실제 메이드복 재단을 따름
  원피스 = 몸판 + 두 번 부푼 소매(팔꿈치 위에서 한 번 조임) + 소맷단 + 치마 + 셔츠 깃 + 속치마 프릴
  앞치마 = 핀턱 가슴판 + 프릴 달린 어깨끈 + 허리 벨트 + 둥근 앞자락 + 뒤 리본
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import acc
import body
from acc import RIB, bow, frame
from body import S, SX, dense, limb, ring
from geo import *
from paint import Canvas
from solid import Group, fuse

NAVY, NAVY_D, GOLD, WHITE = rgb('#2f3664'), rgb('#232950'), rgb('#cf9f74'), rgb('#fbf9fd')
LINING, LINING_W = rgb('#2d3462'), rgb('#dfdaea')
Rad = np.radians
WALL = 2.4                                                   # 옷감 두께 (px)


def W(dx, y, d):
    return B(CX + dx, y, d)


# ---------------------------------------------------------------- 닫힌 판
def plate(P, thick, **kw):
    """격자 면 -> 법선 방향으로 thick 만큼 두꺼운 닫힌 판 (면이 가운데)"""
    P = np.asarray(P, float)
    n = normals(grid(P)).reshape(P.shape)
    t = np.broadcast_to(np.asarray(thick, float), P.shape[:2])[..., None]
    return shell(P + n * t / 2, P - n * t / 2, **kw)


def paint_(m, c):
    m.col = np.broadcast_to(np.asarray(c, float), (len(m.v), 3)).copy()
    return m


def rowline(w, n, at=.18):
    """프릴의 붙는 쪽은 외곽선을 없앰"""
    return np.broadcast_to(np.clip((w - at) / .18, 0, 1), (len(w), n))


# ---------------------------------------------------------------- 원피스 겉면
WAIST, HEM, NECK = 497.0, 713.0, 342.0
#        y    반폭   앞     뒤    중심 d
TOP = [(342, 23.0, 21.6, 24.5, 852), (347, 37, 29.5, 34, 852), (353, 51.5, 37, 43, 851), (363, 62.5, 46, 50.5, 850), (376, 67.5, 55, 53, 848), (394, 68.5, 66, 55, 846.5), (418, 67, 74.2, 56, 846),
       (440, 63.5, 73.6, 54.5, 846), (459, 60.5, 68.8, 52.5, 846), (478, 59.4, 67.0, 51.6, 846), (497, 61, 69, 53, 846)]
_top = PchipInterpolator([r[0] for r in TOP], np.array(TOP)[:, 1:])
hw_ = prof([(0, 61), (.12, 76), (.3, 100.5), (.5, 126.5), (.7, 149), (.86, 165), (1, 178)])
fd_ = prof([(0, 69), (.12, 80), (.3, 97), (.5, 113), (.7, 126.5), (.86, 136), (1, 143.5)])
bd_ = prof([(0, 53), (.12, 65), (.3, 90), (.5, 120), (.7, 149), (.86, 171), (1, 190)])


def hem_y(a):
    """치마 끝 높이: 앞이 가장 낮고 뒤로 갈수록 올라감 (세 그림의 끝단에서 역산)"""
    c = np.cos(a)
    return 681.0 + np.where(c > 0, 32.0, 13.0) * c


def under_hem(v):
    """점이 속치마 단보다 얼마나 아래에 있는지 px (꼬리에 지는 치마 그늘용)"""
    x, y, z = v[:, 0] / SX, SOLE - v[:, 1] / S, 846.0 - (NECK_D - v[:, 2] / SX)
    a = np.arctan2(x, z)
    return y - (hem_y(a) + 27 + 4 * smooth(Rad(25), Rad(85), np.abs(a)))


def fold(a, t):
    """치마 주름: 앞자락 밑은 잔잔하게, 옆·뒤는 크게"""
    k = 1 - .72 * smooth(Rad(58), Rad(34), np.abs(a)) * smooth(1.02, .80, t)
    return 1 + .040 * k * np.clip(t, 0, 1.2) ** 1.7 * (.66 * np.cos(9 * a + .3 * np.sin(a)) + .34 * np.cos(15 * a + .9))


def skirt_pos(a, t, off=0.0, folds=1.0):
    a, t = np.broadcast_arrays(np.asarray(a, float), np.asarray(t, float))
    k = lerp(1.0, fold(a, t), folds)
    s, c = np.sin(a), np.cos(a)
    e = lambda f: np.where(t <= 1, f(t), f(1.0) + (t - 1) * (f(1.0) - f(.9)) * 10 * .55)
    x = (e(hw_) * k + off) * s
    d = np.where(c > 0, -(e(fd_) * k + off) * c, -(e(bd_) * k + off) * c)
    return W(x, WAIST + (hem_y(a) - WAIST) * t, 846.0 + d)


def top_pos(a, y, off=0.0):
    a, y = np.broadcast_arrays(np.asarray(a, float), np.asarray(y, float))
    q = _top(np.clip(y, NECK, WAIST))
    s, c = np.sin(a), np.cos(a)
    return W((q[..., 0] + off) * s, y, q[..., 3] + np.where(c > 0, -(q[..., 1] + off) * c, -(q[..., 2] + off) * c))


def top_n(a, y, off):
    """몸판 겉면에서 법선 방향으로 off px 띄운 점"""
    a, y = np.broadcast_arrays(np.asarray(a, float), np.asarray(y, float))
    e, f = 1e-3, .05
    n = unit(np.cross(top_pos(a, np.minimum(y + f, WAIST)) - top_pos(a, np.maximum(y - f, NECK)), top_pos(a + e, y) - top_pos(a - e, y)))
    return top_pos(a, y) + n * np.asarray(off, float)[..., None] * SX


def finite_n(pos, a, t, ea=.02, et=.01):
    return unit(np.cross(pos(a, t + et) - pos(a, t - et), pos(a + ea, t) - pos(a - ea, t)))


def dress_rows(off, ytop, tend, nu, inner=False):
    """목둘레 -> 허리 -> 치마 끝까지 한 장으로 이어진 겉면"""
    a = np.linspace(-np.pi, np.pi, nu)[None]
    y = np.concatenate([np.linspace(NECK, 376, res(9, 5)), np.linspace(382, 490, res(15, 6))])[:, None]
    t = np.linspace(0, 1, res(22, 10))[:, None]
    P = [top_pos(a, y, off), skirt_pos(a, t, off)]
    V = [(y - NECK) / (WAIST - NECK) * TEX_TOP, TEX_TOP + (1 - TEX_TOP) * t]
    if inner:                                                # 위아래로 뚫고 나가도록 연장
        P = [top_pos(a, np.array([[NECK]]), off) + [0, 12 * S, 0]] + P + [skirt_pos(a, np.array([[tend]]), off)]
        V = [np.zeros((1, 1))] + V + [np.ones((1, 1))]
    P, V = np.concatenate(P), np.concatenate(V)
    P[:, -1] = P[:, 0]
    return P, np.stack([np.broadcast_to(a / (2 * np.pi) + .5, P.shape[:2]), np.broadcast_to(V, P.shape[:2])], -1)


TEX_TOP = 70 / 279                                           # 원피스 텍스처에서 몸판이 차지하는 비율


def ruffle(n, waves, share=.6):
    """프릴 물결: (길이 방향 위상, 골에서 1인 값, 물결 높이 -1~1)"""
    q = np.linspace(0, 1, n)
    ph = q * waves
    e = np.abs(ph - np.floor(np.minimum(ph, waves - 1e-6)) - .5) * 2
    return q, ph, e, share * np.cos(np.pi * e) + (1 - share) * np.cos(np.pi * np.clip(e * 1.35, 0, 1))


def frill_uv(ph, w, shape):
    return np.stack([np.broadcast_to(np.abs(ph % 2 - 1), shape), np.broadcast_to(.02 + w * .96, shape)], -1)


SLV = prof([(-.135, 9), (-.12, 19), (-.08, 28), (-.03, 32.5), (.04, 35.5), (.13, 38.4), (.20, 41.4), (.26, 41.2), (.31, 36.5), (.343, 29.6), (.365, 26.4), (.387, 27.2), (.43, 30.6), (.52, 34.8), (.64, 38.0), (.75, 38.8), (.82, 35.2), (.865, 28.2), (.885, 24.8)])


def sleeve(s, off=0.0, cavity=False):
    """두 번 부푼 소매. 부푼 곳은 모이는 자리 바로 위가 가장 큼"""
    t = np.concatenate([[-.134, -.12, -.10, -.075, -.045, -.012] if DETAIL >= 1 else [-.134, -.11, -.07, -.02], np.linspace(.02, .33, res(13, 7)), [.348, .365, .382], np.linspace(.41, .885, res(17, 8))])
    r = SLV(t) - off
    if cavity:
        t = np.concatenate([t, [.90, .95, 1.03]]); r = np.concatenate([r, [23.0, 23.6, 23.8]])
    g = np.exp(-((t - .365) / .05) ** 2) + np.exp(-((t - .885) / .055) ** 2)
    tt = np.arange(len(t)) / (len(t) - 1)
    amp = None if cavity else (lambda a, q: 1 + .036 * np.cos(a * 10) * np.interp(q, tt, g))
    m = limb(t, np.maximum(r, 1.5), s, res(40, 20), 'sleeve', 'sleeve', amp=amp)
    m.uv = np.stack([m.uv[:, 0], np.repeat((t + .14) / 1.025 * .60, res(40, 20) + 1)], 1)
    return m


def body_r(x, y, d):
    """몸판·치마 축에서 본 (점의 거리, 그 방향의 겉면까지 거리) px"""
    z = 846.0 - d
    a = np.arctan2(x, z)
    t = np.clip((y - WAIST) / (hem_y(a) - WAIST), 0, 1)
    g = _top(np.clip(y, NECK, WAIST))
    hw = np.where(y > WAIST, hw_(t), g[:, 0]); f = np.where(z > 0, np.where(y > WAIST, fd_(t), g[:, 1]), np.where(y > WAIST, bd_(t), g[:, 2]))
    return np.hypot(x, z), 1 / np.sqrt((np.sin(a) / hw) ** 2 + (np.cos(a) / f) ** 2)


def apart(m):
    """겨드랑이 아래에서는 소매가 몸판·치마에 닿기만 하고 파고들지 않게 밀어냄 (안 그러면 한 덩어리로 붙어 팔을 들 때 늘어남)"""
    x, y, d = m.v[:, 0] / SX, SOLE - m.v[:, 1] / S, NECK_D - m.v[:, 2] / SX
    z = 846.0 - d
    a = np.arctan2(x, z)
    for _ in range(3):                                       # 그 높이의 겉면까지의 거리
        t = np.clip((y - WAIST) / (hem_y(a) - WAIST), 0, 1)
        g = _top(np.clip(y, NECK, WAIST))
        hw = np.where(y > WAIST, hw_(t) * 1.02, g[:, 0]); f = np.where(z > 0, np.where(y > WAIST, fd_(t), g[:, 1]), np.where(y > WAIST, bd_(t) * 1.02, g[:, 2]))
        R = 1 / np.sqrt((np.sin(a) / hw) ** 2 + (np.cos(a) / f) ** 2)
    r = np.hypot(x, z)
    q = np.where(r < R + 8, R + 1.6 + (np.maximum(r, R - 34) - (R - 34)) * (6.4 / 42), r)
    k = smooth(404, 424, y)
    r2 = lerp(r, q, k)
    m.v[:, 0] *= r2 / r
    m.v[:, 2] = (NECK_D - 846.0 + z * r2 / r) * SX
    m.nrm = None
    return m


def cuff(s):
    t = np.array([.874, .878, .884, .91, .94, .97, .994, 1.0, 1.002])
    r = np.array([23.0, 25.8, 26.5, 26.7, 26.8, 26.9, 26.9, 26.3, 23.4])
    m = limb(t, r, s, res(40, 20), 'sleeve', 'cuff')
    m.uv = np.stack([m.uv[:, 0], np.repeat(np.interp(t, [.878, 1.0], [.66, .99]), res(40, 20) + 1)], 1)
    return m


def cuff_frill(s):
    nw = 9
    nr = res(7, 3)
    t = np.linspace(.990, 1.078, nr)
    a = np.linspace(-np.pi, np.pi, nw * res(10, 4) + 1)
    e = np.abs(((a / np.pi + 1) / 2 * nw) % 1 - .5) * 2
    q = (t - t[0]) / (t[-1] - t[0])

    def at(o):
        P, T, O, F = body.arm_frame(np.clip(t, 0, 1), s)
        P = P + T * (np.maximum(t - 1, 0) * body.ARM_L)[:, None]
        r = (prof([(.990, 24.9), (1.02, 26.3), (1.078, 30.6)])(t)[:, None] + o) * (1 + .080 * q[:, None] * np.cos(np.pi * e)[None])
        G = P[:, None] + (O[:, None] * np.cos(a)[None, :, None] + F[:, None] * np.sin(a)[None, :, None]) * r[..., None] * SX
        G[:, -1] = G[:, 0]
        return G
    uv = np.stack([np.broadcast_to(np.abs((a / np.pi + 1) / 2 * nw % 2 - 1), (nr, len(a))), np.broadcast_to((.04 + q * .94)[:, None], (nr, len(a)))], -1)
    return tube_shell(at(.65), at(-.65), uv, mat='frill', name='cuff_frill', line=rowline(q[:, None], len(a), .10))


def tube_shell(Po, Pi, uv, line=None, **kw):
    """한 바퀴 도는 판(첫 열 = 끝 열): 위아래 가장자리만 이음"""
    nv, nu = Po.shape[:2]
    m = grid(Po, uv=uv, **kw)
    k = nv * nu
    I = np.arange(k).reshape(nv, nu)
    rim = lambda a, b: np.stack([b, a, a + k, b + k], 1)
    m = Mesh(np.concatenate([m.v, Pi.reshape(-1, 3)]), np.concatenate([m.q, m.q[:, BACK] + k, rim(I[0, :-1], I[0, 1:]), rim(I[-1, 1:], I[-1, :-1])]), uv=np.concatenate([m.uv, m.uv]), mat=m.mat, name=m.name)
    if line is not None:
        m.line = np.concatenate([np.ravel(line), np.ravel(line)])
    return orient(m)


def collar():
    """셔츠 깃: 앞이 V 자로 열린 스탠드 + 목을 감싸고 앞에서 뾰족하게 내려오는 깃"""
    u0 = np.concatenate([np.linspace(0, .15, res(9, 5)), np.linspace(.15, .30, res(9, 4))[1:], np.linspace(.30, 1, res(24, 10))[1:]])
    u = np.concatenate([u0, u0[::-1][1:]])                   # 0 앞 중심 -> 1 뒤 중심 -> 0
    n = len(u)
    sg = np.where(np.arange(n) < len(u0), 1.0, -1.0)
    at = Rad(3.2 + 176.8 * u ** .92)                         # 접히는 선의 각도
    dr = 1 - smooth(Rad(3), Rad(60), at)                     # 1: V 의 맨 아래
    top = 337.5 + 16.0 * dr ** 1.1
    rt = 20.8 + 14.0 * dr ** 1.2
    R0 = lambda r, a, y: W(r * np.sin(a) * sg, y, 851 - (r - .4 * (np.cos(a) > 0)) * np.cos(a))
    q = np.linspace(0, 1, 5)[:, None]
    P = lambda o: R0((rt + lerp(5.0, 2.5, dr) * q ** 1.5) + o, at[None], top + lerp(11.5, 7.0, dr) * q)
    st = paint_(shell(P(1.0), P(-1.0), mat='plain', name='collar_stand'), rgb('#c6c2d8'))
    # 깃 가장자리: 안쪽 끝(0) - 뾰족한 바깥 끝(.15) - 옆 - 뒤
    side = lambda v: PchipInterpolator([.15, .20, .27, .38, .55, 1.0], v)(np.maximum(u, .15))
    ae = Rad(np.where(u < .15, np.interp(u, [0, .15], [5.6, 35.6]), side([35.6, 38.6, 49, 76, 101, 180])))
    ye = np.where(u < .15, np.interp(u, [0, .15], [364.6, 367.6]), side([367.6, 358.4, 351.0, 346.8, 346.4, 347.2]))
    T0 = R0(rt + .4, at, top)
    E = top_n(ae, ye, 5.2 + 1.2 * smooth(.3, .1, u)) * np.stack([sg, 0 * sg + 1, 0 * sg + 1], 1)
    w = np.linspace(0, 1, res(9, 5))[:, None, None]
    P = T0[None] * (1 - w) + E[None] * w
    P[..., 1] += (.9 + .5 * smooth(.2, .4, u))[None] * S * np.sin(np.pi * w[..., 0])
    # 가슴판(겉 4.4px)보다 안으로 들어간 점은 바깥으로
    y = SOLE - P[..., 1] / S
    g = _top(np.clip(y, NECK, WAIST))
    x, d = P[..., 0] / SX, NECK_D - P[..., 2] / SX - g[..., 3]
    c = (5.6 + 1.6 * smooth(.3, .1, u)) * smooth(0, .16, w[..., 0]) * smooth(341.6, 345.5, y)
    r = np.sqrt((x / (g[..., 0] + c)) ** 2 + (d / (np.where(d < 0, g[..., 1], g[..., 2]) + c)) ** 2)
    f = np.maximum(1, 1 / np.maximum(r, 1e-6)) * (y > 341.6) + (y <= 341.6)
    P = W(x * f, y, g[..., 3] + d * f)
    m = plate(P, .019, mat='plain', name='collar')
    k = (w[..., 0] * smooth(.42, .20, u)[None]).ravel()
    m.col = np.tile(lerp(rgb('#cfcadd')[None], rgb('#f1eff7')[None], k[:, None] ** 2.6), (2, 1))
    return [st, m]


def vneck():
    """깃 앞이 열려 목이 보이는 자리"""
    q = np.array([(-22, 326), (22, 326), (17.5, 340), (9.5, 347.5), (1.0, 354.0), (-1.0, 354.0), (-9.5, 347.5), (-17.5, 340)], float)
    P = np.stack([W(q[:, 0], q[:, 1], np.full(len(q), d)) for d in (780.0, 846.0)])
    return paint_(orient_closed(grid(seam(P), mat='plain', name='vneck')), rgb('#c6c2d8'))


def orient_closed(m):
    from solid import close
    return orient(close(m))


def petticoat():
    """치마 끝에서 이어지는 흰 프릴 (끊긴 곳 없이 한 바퀴)"""
    nw = 28                                                  # 짝수여야 무늬가 이어짐
    nu = nw * (9 if DETAIL >= 1 else 4) + 1
    q, ph, e, wave = ruffle(nu, nw, .55)
    a = (q * 2 - 1) * np.pi
    nr = res(7, 3)
    w = np.linspace(0, 1, nr)[:, None]
    root = skirt_pos(np.broadcast_to(a, (3, nu)), np.broadcast_to(np.array([[.966], [.984], [.999]]), (3, nu)), off=-WALL / 2)
    fl = .34 + .34 * smooth(Rad(25), Rad(85), np.abs(a))
    dirn = unit(np.stack([np.sin(a) * fl, np.full_like(a, -1.0), np.cos(a) * fl], -1))
    nout = np.stack([np.sin(a), 0 * a, np.cos(a)], -1)
    ln = (27.0 + 4.0 * smooth(Rad(25), Rad(85), np.abs(a))) * (1 - .07 * e ** 4) * S
    P = root[-1] + dirn * (w * ln)[..., None] + nout * (wave * 5.4 * smooth(.04, 1, w) * SX)[..., None]
    P = np.concatenate([root[:2], P]); P[:, -1] = P[:, 0]
    ww = np.concatenate([[[0.0], [0.05]], .10 + .90 * w])
    n = normals(grid(P)).reshape(P.shape); n[:, 0] = n[:, -1] = unit(n[:, 0] + n[:, -1])
    th = np.concatenate([[.005, .006, .008], np.full(nr - 1, .0145)])[:, None, None] / 2
    Po, Pi = P + n * th, P - n * th
    if ((Po - Pi)[-1] * nout).sum() < 0:                     # 바깥 면이 먼저
        Po, Pi = Pi, Po
    return tube_shell(Po, Pi, frill_uv(ph, ww, P.shape[:2]), mat='frill', name='petticoat', line=np.broadcast_to(smooth(.10, .22, ww), P.shape[:2]))


def armhole(s, r, mat, drop=0.0):
    """몸판과 소매를 잇는 팔 통로. drop: 겨드랑이 아래로 내린 둘째 통로 (속옷 겨드랑이가 틈으로 비치지 않게)"""
    m = orient(tube([W(48 * s, 386 + drop, 857), W(64 * s, 396 + drop, 859), W(82 * s, 412 + drop, 862)], r * SX, 8, res(26, 16), mat=mat, name='armhole'))
    m.uv = np.tile([[.5, .04]], (len(m.v), 1))
    return m


def tuck_lining(m, amt=10.0):
    """어깨 둘레의 안감을 몸 쪽으로 더 넣음. 겉감 바로 밑(1.5~4.5 px)에 두면 팔을 많이 내릴 때 겉감 위로 올라와, 외곽선을 그리는 프로그램(VRChat)에서 검은 얼룩으로 보임. 옷 속이라 밖에서는 안 보이는 자리"""
    t = m.tri(); lin = np.zeros(len(m.v), bool); lin[t[np.array(m.mats)[m.tm] == 'lining']] = True
    _, inv = np.unique(np.round(m.v * 20000).astype(np.int64), axis=0, return_inverse=True); inv = inv.reshape(-1); edge = np.zeros(inv.max() + 1, bool); edge[inv[~lin]] = True      # 다른 천과 만나는 점은 그대로
    x, y = np.abs(m.v[:, 0]) / SX, 945 - m.v[:, 1] / SX; w = smooth(36, 45, x) * smooth(112, 98, x) * smooth(352, 360, y) * smooth(450, 426, y) * lin * ~edge[inv]
    fn = np.cross(m.v[t[:, 1]] - m.v[t[:, 0]], m.v[t[:, 2]] - m.v[t[:, 0]]); n = np.zeros((len(edge), 3)); [np.add.at(n, inv[t[:, k]], fn) for k in range(3)]
    m.v = m.v + unit(n)[inv] * (w * amt * SX)[:, None]; m.nrm = None; return m


def dress():
    g = Group()
    P, uv = dress_rows(0, NECK, 1, res(145, 73) | 1)
    g.add(grid(P, uv=uv, mat='dress', name='dress'))
    for s in (1, -1):
        g.add([apart(sleeve(s)), apart(cuff(s))])
        g.add(armhole(s, 23.5 + WALL, 'sleeve'), armhole(s, 22.5 + WALL, 'sleeve', 15.0))      # 겨드랑이 통로의 벽 (팔을 들어도 틈이 없게)
    P, uv = dress_rows(-WALL, NECK, 1.12, res(97, 41) | 1, True)
    g.cut(paint_(grid(P, mat='lining', name='cavity'), LINING))
    for s in (1, -1):
        m = apart(sleeve(s, WALL, True)); m.mat = 'lining'
        g.cut(paint_(m, LINING))
    for s in (1, -1):                                        # 진동(겨드랑이 둘레)
        g.cut(paint_(armhole(s, 23.5, 'lining'), LINING), paint_(armhole(s, 22.5, 'lining', 15.0), LINING))
    g.cut(vneck())
    g.add(collar() + [apart(cuff_frill(1)), apart(cuff_frill(-1)), petticoat()])
    return [tuck_lining(g.mesh('dress', keep=1e-6))]


# ---------------------------------------------------------------- 앞치마
FR_A = prof([(0, 64), (.14, 64.5), (.30, 67), (.42, 77), (.50, 92), (.58, 109), (.70, 126), (.86, 134), (1, 133)])     # 어깨 프릴이 붙는 선: 각도
FR_Y = prof([(0, 461), (.14, 426), (.30, 388), (.42, 362.5), (.50, 352), (.58, 361.5), (.70, 386), (.86, 426), (1, 461)])  # 높이
TUCK = [9.5, 21.0, 33.5]                              # 핀턱 자리 (중심에서 px)


def bib():
    """흰 가슴판: 세로 핀턱과 가운데 단추단"""
    q = np.linspace(0, .5, 60)
    fa = lambda y: np.interp(y, FR_Y(q)[::-1], FR_A(q)[::-1])
    y = np.concatenate([np.linspace(351, 364, res(6, 4)), np.linspace(369, 463, res(20, 9))])[:, None]
    X = _top(y[:, 0])[:, 0:1] * np.sin(Rad(np.minimum(fa(y), 90)))
    k = np.minimum(X / 61.0, 1.0)
    cols = [0, 5]
    for c in TUCK:
        cols += [c - 1.3, c - .35, c + .35, c + 1.3]
    cols += [42, 47.6, 48.6, 50.0, 54]
    cols = np.array(cols, float)
    h = np.zeros(len(cols))
    for i, c in enumerate(cols):                             # 턱은 바깥쪽으로 접힌 계단
        for c0 in TUCK + [48.8]:
            u = c - c0
            h[i] += 1.0 * np.clip((1.4 - u) / 1.6, 0, 1) * smooth(-9, -.6, u) if u <= 1.4 else 0
    h[:2] += .9; h[2] += .9 - .0
    x = np.concatenate([-cols[::-1], cols[1:]]); hh = np.concatenate([h[::-1], h[1:]])
    xx = x[None] * k
    edge = np.concatenate([-X, X], 1)
    xx = np.concatenate([edge[:, :1], xx, edge[:, 1:]], 1)
    hh = np.concatenate([[0], hh, [0]])
    hw = _top(y[:, 0])[:, 0:1]
    a = np.arcsin(np.clip(xx / hw, -1, 1))
    # 어깨 위쪽에서는 옆을 넘어 뒤로 조금 넘어감
    af = Rad(fa(y))
    a[:, 0], a[:, -1] = -af[:, 0], af[:, 0]
    y0 = y
    y = y + 4.0 * smooth(Rad(26), Rad(4), np.abs(a)) * smooth(364, 351, y)                       # 앞 가운데는 V 아래에서 시작
    base = 3.3 - 1.7 * smooth(436, 453, y)
    bulge = base + hh[None] * .85 * smooth(350, 362, y) * (1 - .8 * smooth(440, 454, y))
    Po, Pi = top_n(a, y, bulge), top_n(a, y, np.full(a.shape, .7))
    uv = np.stack([np.broadcast_to(np.concatenate([[-66], x, [66]]) / 140 + .5, a.shape), np.broadcast_to((y0 - 343) / 122, a.shape)], -1)
    return shell(Po, Pi, uv=uv, mat='bib', name='bib')


def strap(s):
    """어깨를 넘어 뒤 허리까지 가는 끈"""
    q = np.linspace(.40, 1, res(34, 15))[:, None]
    u = np.linspace(-.06, 1, res(7, 4))[None]
    wx, wy = 25 * smooth(.42, .72, q) + 0 * q, 8.0 * smooth(.80, .55, q)
    y = FR_Y(q) - wy * u
    hw = _top(np.clip(y, NECK, WAIST))[..., 0]
    a = Rad(FR_A(q)) + (wx * u) / np.maximum(hw, 30) - Rad(14) * smooth(.52, .40, q) * u
    P = lambda o: top_n(a * s, y, np.broadcast_to(o, a.shape))
    cam = np.sin(np.pi * np.clip(u, 0, 1)) * .5
    m = shell(P(2.9 + cam - .9 * smooth(.88, .97, q)), P(.6), mat='plain', name='strap')
    m.col = np.tile(lerp(rgb('#dcd7e8')[None], WHITE[None], np.broadcast_to(smooth(350, 372, y), a.shape).reshape(-1, 1)), (2, 1))
    return m


def shoulder_frill(s):
    nw = 12
    n = nw * (9 if DETAIL >= 1 else 4) + 1
    q, ph, e, wave = ruffle(n, nw)
    A, Yb = Rad(FR_A(q)), FR_Y(q)
    wd = prof([(0, 11), (.10, 21), (.28, 31), (.40, 36), (.5, 38), (.60, 35), (.72, 28), (.90, 19), (1, 10)])(q) * (.9 + .1 * np.clip(1 - e ** 4, 0, 1) ** .5)
    w = np.linspace(0, 1, res(6, 4))[:, None]
    D_ = unit(np.stack([prof([(0, 1), (.5, 1), (.62, .80), (.72, .44), (.86, .42), (1, .8)])(q), prof([(0, .05), (.3, .06), (.42, .16), (.5, .24), (.58, .18), (.7, .08), (1, .05)])(q), prof([(0, .30), (.14, .16), (.30, .08), (.42, .04), (.5, -.06), (.62, -.55), (.72, -.96), (.86, -.96), (1, -.6)])(q)], 1))
    DR = prof([(0, 0), (.30, 1), (.42, 8), (.5, 13), (.58, 9), (.70, 1), (1, 0)])(q)        # 어깨 위에서 처지는 만큼
    base = top_n(A, Yb, np.full(n, 2.0))
    inn = top_n(A - Rad(4) * np.cos(np.pi * q), Yb - 2.0 * np.sin(np.pi * q), np.full(n, 1.8))
    D0 = unit(base - inn)
    T = unit(np.gradient(base, axis=0))
    Nn = unit(np.cross(T, D_))
    Nn *= np.sign((Nn * (base - W(0, 430, 850))).sum(1, keepdims=True))
    P = base[None] - D0[None] * (3.0 * (1 - smooth(0, .12, w)) * SX)[..., None] + D_[None] * (wd[None] * w)[..., None] * SX + Nn[None] * (wave * (3.4 - 1.5 * smooth(.6, .72, q)) * w + 1.5 * np.sin(np.pi * w))[..., None] * SX
    P[..., 1] -= DR[None] * w ** 2.2 * S
    m = plate(P, .0135, uv=frill_uv(ph, w, P.shape[:2]), mat='frill', name='shoulder_frill', line=rowline(w, n))
    m = orient(m)
    return m if s > 0 else m.mirror()


AP_IN = [(-61, 494), (-69.5, 503), (-79, 520), (-84, 540), (-86, 560), (-85.6, 580), (-82, 600), (-74, 617), (-60.5, 630), (-41, 639), (-21, 643.4), (0, 644.4)]      # 안쪽 천 (정면 그림 px)
AP_OUT = [(-68, 494), (-79, 503), (-94, 533), (-102.5, 565), (-102.5, 593), (-95, 624), (-76, 646), (-46, 660), (-20, 666.6), (0, 668)]                              # 프릴 끝


def seen(x, y, off):
    """정면 그림에서 (x, y) 에 보이는 치마 겉면(+off) 위의 자리 -> (각도, t)"""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    f, a = np.ones(x.shape), np.zeros(x.shape)
    t = (y - WAIST) / (HEM - WAIST)
    for _ in range(14):
        yy = EYE_Y + (y - EYE_Y) / f
        t = (yy - WAIST) / (hem_y(a) - WAIST)
        tc = np.clip(t, 0, 1)
        q = np.abs(x / f / (hw_(tc) + off)); q0 = .93          # 치마 윤곽 밖으로 나간 점도 접히지 않고 옆으로 이어지게
        a = np.sign(x) * np.where(q < q0, np.arcsin(np.minimum(q, q0)), np.arcsin(q0) + .5 * (1 - np.exp(-(np.maximum(q, q0) - q0) * 5.44)))
        z = (846.0 - NECK_D + (fd_(tc) + off) * np.cos(a)) * SX
        f = .5 * f + .5 * (EYE_D - EYE_REF) / (EYE_D - z)
    return a, t


def on_skirt(a, t, off):
    P = skirt_pos(a, np.maximum(t, 0), off=off)
    P[..., 1] += (np.maximum(t, 0) - t) * (HEM - WAIST) * S   # 허리 위로는 곧게
    return P


def ap_off(t):
    return 2.6 + 3.6 * smooth(.02, .34, t)


def panel():
    """둥근 앞자락 + 가장자리 프릴"""
    lf = curve(AP_IN, 60)
    ny, nx = res(26, 12), res(31, 15) | 1
    v = np.linspace(0, 1, ny)
    yy = 494 + 150.3 * np.sin(v * np.pi / 2) ** 1.12
    hwv = np.interp(yy, lf[:, 1], -lf[:, 0]); hwv[-1] = 1.5
    X = np.linspace(-1, 1, nx)[None] * hwv[:, None]
    Y = np.broadcast_to(yy[:, None], X.shape)
    soft = (1.3 * np.cos(X / 7.6) + .6 * np.cos(X / 4.1 + 1)) * smooth(585, 512, Y) * smooth(502, 516, Y)   # 허리에서 모인 잔주름
    uv = np.stack([(X + 95) / 190, (Y - 490) / 160], -1)
    A, T = seen(X, Y, 5)
    a = shell(on_skirt(A, T, ap_off(T) + soft), on_skirt(A, T, ap_off(T) - 1.7 + soft), uv=uv, mat='apron', name='apron')
    full = lambda c: np.concatenate([c, (c[::-1] * [-1, 1])[1:]])
    nw = 19
    n = nw * (10 if DETAIL >= 1 else 4) + 1
    s, ph, e, wave = ruffle(n, nw)
    C = curve(full(lf)[::3], n)
    O_ = curve(full(curve(AP_OUT, 60))[::3], n)
    D_ = O_ - C
    O_ = C + D_ * (.90 + .10 * np.clip(1 - e ** 4, 0, 1) ** .5)[:, None]
    grow = smooth(0, .07, s) * smooth(1, .93, s)
    w = np.linspace(0, 1, res(6, 4))[:, None, None]
    Q = (C - unit(D_) * 2.6)[None] * (1 - w) + O_[None] * w
    A, T = seen(Q[..., 0], Q[..., 1], 5)
    w = w[..., 0]
    P = on_skirt(A, T, ap_off(T) - .80 + 2.6 * smooth(.1, .6, w) + wave * 3.5 * w * (.35 + .65 * grow))
    f = plate(P, .0135, uv=frill_uv(ph, w, P.shape[:2]), mat='frill', name='apron_frill', line=rowline(w, n))
    return [a, f]


BELT = [(455.0, 62.4, 71.4, 54.4), (455.7, 64.6, 73.8, 56.6), (459, 65.0, 74.2, 57.0), (478, 63.8, 72.6, 56.0), (496, 65.6, 75.2, 58.0), (501.4, 66.2, 76.2, 59.4), (502.4, 64.2, 74.0, 57.4)]


def belt(g):
    """허리 벨트: 앞뒤로 도는 띠 하나"""
    nb = res(72, 36)
    m = ring([(y, a, b, c, 0, 846) for y, a, b, c in BELT], nb, 'corset', 'belt')
    m.uv = np.stack([m.uv[:, 0], (np.repeat([r[0] for r in BELT], nb + 1) - 454) / 49.5], 1)
    h = Group().add(m)
    yy = np.array([450, 455.4, 459, 478, 497.0])
    q = [(y, r[0] + .8, r[1] + .8, r[2] + .8, 0, 846) for y, r in zip(yy, _top(yy))] + [(y, hw_(t) + .8, fd_(t) + .8, bd_(t) + .8, 0, 846) for y, t in ((502, 5 / 195), (508, 11 / 195))]
    h.cut(paint_(ring(q, nb, 'lining', 'belt_in'), LINING))
    g.add(h)
    f = PchipInterpolator([r[0] for r in BELT[1:6]], np.array(BELT[1:6])[:, 1:4])
    b = []
    for x, y in ((-28, 469), (28, 469), (-28, 488.5), (28, 488.5)):
        hw, fd, _ = f(y)
        a = np.arcsin(x / hw)
        n = unit(np.array([np.sin(a) / hw, 0, np.cos(a) / fd]))
        b.append(orient(paint_(ellipsoid(W(x, y, 846 - fd * np.cos(a)) + n * .5 * SX, np.array([5.5, 5.5, 3.5]) * SX, res(18, 9), res(11, 6), rot=np.stack(frame(n), 1), mat='gold', name='belt_button'), GOLD)))
    return b


def back_bow():
    """허리 뒤 큰 리본: 바깥쪽이 처진 고리 + 갈라진 꼬리"""
    k = SX
    c = W(0, 505.5, 926)
    fr = frame([0, .24, -1.0])
    out = bow(c, fr, 73 * k, 36.5 * k, 11 * k, 25 * k, RIB['white'], 'back_ribbon', droop=8 * k, sk=.22, flare=.30, pf=.76, zk=.85, knot=(9.5 * k, 14 * k, 13 * k), knot_cell=RIB['white_knot'], nu=21, nv=17)
    out.append(orient(ellipsoid(W(0, 500, 912), np.array([8, 9, 15]) * k, 14, 9, mat='ribbon', name='joint')))     # 벨트와 잇는 속 매듭
    out[-1].uv = np.tile([[.45, .75]], (len(out[-1].v), 1))
    for s in (1, -1):
        P = np.array([W(5 * s, 514, 926), W(20 * s, 547, 946), W(39 * s, 581, 969), W(55 * s, 617, 992)])
        nn = np.array([.66 * s, .34, -.67])
        nrm = lambda t, C, T: unit(nn - (T @ nn)[:, None] * T)
        out.append(acc.tail_strip(P, 15 * k, 44 * k, fr, .42, RIB['white_tail'], 'back_ribbon_tail', 'ribbon', wave=1.2 * k, th=.017, normals_=nrm))
    return out


def apron():
    g = Group()
    g.add([bib(), strap(1), strap(-1), shoulder_frill(1), shoulder_frill(-1)] + panel())
    b = belt(g)
    k = SX
    for y in (404.5, 423.0, 441.5):                                # 앞단추
        p = top_n(np.array(0.0), np.array(y), np.array(4.6))
        b.append(orient(paint_(ellipsoid(p, np.array([4.3, 4.3, 2.6]) * k, res(16, 9), res(9, 5), mat='shoe', name='bib_button'), rgb('#2f3868'))))
    g.add(b)
    g.add(back_bow())
    return [g.mesh('apron', keep=1e-6)]


# ---------------------------------------------------------------- 양말·구두
FX = body.FX


def socks():
    """접어 내린 프릴이 달린 짧은 양말. 한 짝이 닫힌 메시 하나"""
    out = []
    for s in (1, -1):
        c = FX * s
        r = [(840, 26.0, 24.9, 26.1, c, 859), (847, 25.2, 24.2, 25.4, c, 858.6), (855, 24.4, 23.6, 24.6, c, 858.2), (863, 23.8, 23.2, 24.1, c, 857.9), (871, 23.4, 23.2, 23.8, c, 857.6), (882, 23.2, 25.6, 23.8, c, 857.2), (892, 23.6, 32.5, 24.2, c, 857),
             (900, 24.2, 39.0, 25.0, c, 856.5, 2.1), (907, 24.8, 49.0, 26.2, c, 855.5, 2.3), (915, 25.6, 58.0, 27.0, c, 854.5, 2.8), (922, 25.8, 60.2, 27.0, c, 854, 3.0), (927.6, 25.2, 59.6, 25.8, c, 854, 3.0), (930.4, 22.4, 55.5, 22, c, 854, 2.8), (931.3, 12, 37, 11, c, 851, 2.4)]      # 마지막 수: 발가락 쪽이 네모지게
        o = paint_(ring(dense(r, res(28, 13)), res(40, 18), 'plain', 'sock'), WHITE)
        i = [(829, 26.2, 24.9, 26.2, c, 859)] + [(q[0], q[1] - 1.7, q[2] - 1.7, q[3] - 1.7, *q[4:]) for q in r[:-2]] + [(929.0, 19.5, 52, 18, c, 854, 2.8)]
        g = Group().add(o)
        if DETAIL >= .45: g.cut(paint_(ring(dense(i, res(26, 11)), res(40, 18), 'plain', 'in'), LINING_W))      # 가벼운 판은 늘 발로 차 있는 속을 파지 않음
        nw = 11
        nu = nw * (8 if DETAIL >= 1 else 4 if DETAIL >= .45 else 3) + 1
        a = np.linspace(-np.pi, np.pi, nu)
        lob = np.abs(((a / np.pi + 1) / 2 * nw) % 1 - .5) * 2
        rows = np.array([(834.6, 32.0, 30.8, 32.0), (837.4, 30.4, 29.2, 30.4), (841, 28.1, 26.9, 28.1), (844, 27.3, 26.1, 27.3), (848, 28.6, 27.4, 28.6), (854, 27.9, 26.7, 27.9), (859, 29.6, 28.4, 29.6), (863.5, 31.6, 30.4, 31.6)])
        q = np.linspace(0, 1, 8)[:, None]

        def at(o_):
            k = 1 + (.010 + .055 * np.abs(q - .5) * 2) * np.cos(np.pi * lob)[None]
            sn, cs = np.sin(a), np.cos(a)
            y = rows[:, 0:1] - 1.6 * (lob[None] ** 2) * np.sign(q - .5) * (np.abs(q - .5) * 2) ** 3
            return W(c + (rows[:, 1:2] * k + o_) * sn, y, 859 + np.where(cs > 0, -(rows[:, 2:3] * k + o_) * cs, -(rows[:, 3:4] * k + o_) * cs))
        uv = np.stack([np.broadcast_to((a / np.pi + 1) / 2, (8, nu)), np.broadcast_to(q, (8, nu))], -1)
        f = tube_shell(at(0), at(-2.6), uv, mat='plain', name='sock_frill')
        e = np.resize(lob, len(f.v))
        qq = np.abs(f.uv[:, 1] - .5) * 2
        f.col = lerp(WHITE[None], rgb('#d9d4e4')[None], (smooth(.62, .95, e) * smooth(.15, .8, qq) * .9)[:, None])
        g.add(f)
        out.append(g.mesh('sock_L' if s > 0 else 'sock_R', keep=1e-7))
    return out


CD = 848.0


def _foot(a, grow=0.0, p=2.35):
    """발바닥 테두리 (dx, d)"""
    sa, ca = np.sin(a), np.cos(a)
    x = np.sign(sa) * np.abs(sa) ** (2 / p) * (30.5 + grow)
    fr = np.abs(ca) ** (2 / p)
    d = np.where(ca > 0, -fr * (70.5 + grow), fr * (39.5 + grow))
    return x * (1 - .10 * smooth(20, 40, d) - .03 * smooth(-30, -70, d)), d


def _upper(a, off=0.0, n=res(17, 8)):
    """갑피: 밑창 위 테두리 -> 발등이 열린 입구 (줄, 점, 3) px 좌표"""
    sa, ca = np.sin(a), np.cos(a)
    xo, do = _foot(a, -.9 - off)
    ox = np.sign(sa) * np.abs(sa) ** .90 * (25.6 - off)
    od = np.where(ca > 0, -np.abs(ca) ** .92 * (38.5 - off), np.abs(ca) ** .95 * (38.0 - off)) - 2.0
    oy = np.interp(od, [-41, -34, -18, 2, 22, 36], [911.0, 909.0, 903.0, 896.0, 887.0, 881.0])
    yb = 929.6 - 8.6 * smooth(0, 16, do)                     # 뒤축은 밑창이 높음
    R = []
    for q in np.linspace(0, 1, n):
        ph = q * np.pi / 2
        pw = 2 / (2.05 + .95 * smooth(.2, 1, ca))            # 구두코는 통통하게
        h, r = np.sin(ph) ** pw, np.cos(ph) ** pw
        R.append(np.stack([ox + (xo - ox) * r, yb + (oy + off * .6 - yb) * h, od + (do - od) * r], -1))
    return np.array(R), np.stack([ox, oy, od], -1)


def shoes():
    """메리제인: 통굽 밑창(앞판과 뒤축 사이 홈), 갑피, 발등 끈, 버클. 한 짝이 닫힌 메시 하나"""
    n = res(72, 32)
    a = np.linspace(-np.pi, np.pi, n + 1)

    def loft(R, cols, s, name='p'):
        P = np.array([W(FX * s + r[:, 0], r[:, 1], CD + r[:, 2]) for r in R])
        P[:, -1] = P[:, 0]
        m = grid(P, mat='shoe', name=name)
        m.col = np.repeat(np.array([rgb(c) for c in cols]), n + 1, 0)
        return m

    def outline(g, y):
        x, d = _foot(a, g)
        return np.stack([x, np.broadcast_to(y, x.shape), d], -1)
    out = []
    for s in (1, -1):
        _, d0 = _foot(a, 1.4)
        top = 928.2 - 8.6 * smooth(0, 16, d0)               # 앞창은 두툼하고 뒤축은 더 높음
        sole = loft([outline(-6.0, 945.0), outline(-3.0, 944.4), outline(-1.0, 942.6), outline(.2, 938.5), outline(.7, np.maximum(933.5, top + 2.2)), outline(.7, top + 1.6), outline(-.2, top), outline(-4.0, top - .2)],
                    ['#171b38', '#1b2041', '#20264b', '#242a53', '#252b55', '#252b55', '#1a1f40', '#1a1f40'], s, 'sole')
        U, rim = _upper(a)
        up = loft(list(U) + [np.stack([rim[:, 0] * .97, rim[:, 1] - .5, (rim[:, 2] + 2) * .97 - 2], -1)], ['#262c56'] + ['#2d3462'] * (len(U) - 2) + ['#343c6e', '#3a4275'], s, 'upper')
        # 끈: 발등을 넘어 양옆 갑피 속으로
        cx = FX * s
        pts = [(-25.4, 922, 854), (-27.8, 913, 851), (-26.0, 903, 842.5), (-18.6, 895.0, 831.6), (0, 891.0, 822.6), (18.6, 895.0, 831.6), (26.0, 903, 842.5), (27.8, 913, 851), (25.4, 922, 854)]
        ns = res(40, 20)
        C = curve([W(cx + x * s, y, d) for x, y, d in pts], ns)
        T = unit(np.gradient(C, axis=0))
        N = unit(C - W(cx, 905, 866)); N = unit(N - (N * T).sum(1, keepdims=True) * T)
        V = np.cross(T, N)
        th = np.linspace(0, 2 * np.pi, res(16, 8) + 1)[:-1]
        rr = lambda f, p: np.sign(f(th)) * np.abs(f(th)) ** (2 / p)
        R = C[:, None] + V[:, None] * (rr(np.cos, 5)[None, :, None] * 6.6 * SX) + N[:, None] * (rr(np.sin, 3)[None, :, None] * 1.9 * SX)
        st = orient_closed(paint_(grid(seam(R), mat='shoe', name='strap'), rgb('#343c6d')))
        g = Group().add([sole, up, st])
        # 발이 들어가는 속
        Ui, ri = _upper(a, 2.3)
        Ui = np.minimum(Ui, [1e9, 929.2, 1e9])
        base = outline(-4.8, 930.8)
        lift = np.stack([ri[:, 0], ri[:, 1] - 1.0, ri[:, 2]], -1)
        cav = loft([base] + list(Ui[1:]) + [lift, lift - [0, 6, 0]], ['#1a1f42'] * (len(Ui) + 2), s, 'cavity')
        # 끈은 속을 파낸 뒤에 다시 붙임 (끈 아래만 비도록)
        g = Group().add([sole, up]).cut(cav)
        # 앞판과 뒤축 사이 홈
        q = np.array([(834.5, 948), (838.5, 945.4), (843, 941.6), (848, 937.4), (853, 933.9), (856.4, 932.7), (858.4, 933.3), (858.9, 936), (858.9, 948), (834.5, 948)], float)      # (깊이, 높이): 비스듬히 올라갔다가 뒤축 앞면에서 곧게 내려옴
        G_ = np.stack([W(cx + x, q[:, 1], q[:, 0]) for x in np.linspace(-45, 45, 3)])
        g.cut(orient_closed(paint_(grid(G_, mat='shoe', name='notch'), rgb('#141833'))))
        g.add(st)
        # 버클: 바깥쪽 끈 위의 금색 사각 테
        i = round(28 / 39 * (ns - 1))
        f = (V[i] * np.sign(V[i][2] + 1e-9), T[i] * np.sign(T[i][1]), N[i])
        rr2 = np.linspace(0, 2 * np.pi, res(40, 16) + 1)
        sq = np.stack([np.sign(np.cos(rr2)) * np.abs(np.cos(rr2)) ** .4 * 8.8, np.sign(np.sin(rr2)) * np.abs(np.sin(rr2)) ** .4 * 7.4, 0 * rr2], 1)
        path = acc.place(sq * SX + [0, 0, 3.3 * SX], C[i], f)
        k8 = np.linspace(0, 2 * np.pi, res(8, 5) + 1)[:-1]
        ro = unit(path - path.mean(0))
        b = grid(seam(path[:, None] + (ro[:, None] * np.cos(k8)[None, :, None] + f[2] * np.sin(k8)[None, :, None]) * 1.55 * SX), mat='gold', name='buckle')
        g.add(orient(paint_(b, GOLD)))
        out.append(g.mesh('shoe_L' if s > 0 else 'shoe_R', keep=1e-6))
    return out


# ---------------------------------------------------------------- 리본
def chest_ribbon():
    """가슴 리본 + 꼬리 + 금테 브로치"""
    k = SX
    c = W(0, 377.5, 788.5)
    fr = frame([0, .20, 1.0])
    out = bow(c, fr, 42 * k, 16.8 * k, 8 * k, 9 * k, RIB['navy'], 'chest_ribbon', droop=4 * k, sk=.17, flare=.3, knot=(6 * k, 8 * k, 7.5 * k), knot_cell=RIB['plain_navy'])
    for s in (1, -1):
        y = np.array([381, 394, 406, 416.5]); x = np.array([4, 12, 18, 23]) * s
        r = np.array([5.8, 6.6, 6.8, 7.2])
        P = np.array([top_n(np.arcsin(x_ / 67), np.array(y_), np.array(r_)) for x_, y_, r_ in zip(x, y, r)])
        n0 = unit(np.array([.18 * s, .10, 1.0]))
        nrm = lambda t, C, T: unit(n0 - (T @ n0)[:, None] * T)
        out.append(acc.tail_strip(P, 6.5 * k, 11 * k, fr, .16, RIB['navy_tail'], 'chest_ribbon_tail', 'ribbon', skew=-.20 * s, normals_=nrm))
    p = np.asarray(c) + fr[2] * 8.6 * k
    R = np.stack(fr, 1)
    th = np.linspace(0, 2 * np.pi, res(44, 20) + 1)
    path = acc.place(np.stack([np.cos(th) * 7.4, np.sin(th) * 9.3, 0 * th], 1) * k, p, fr)
    ro = unit(path - path.mean(0))
    k8 = np.linspace(0, 2 * np.pi, res(10, 6) + 1)[:-1]
    b = orient(paint_(grid(seam(path[:, None] + (ro[:, None] * np.cos(k8)[None, :, None] + fr[2] * np.sin(k8)[None, :, None]) * 1.75 * k), mat='gold', name='brooch'), GOLD))
    gem = ellipsoid(p - fr[2] * .5 * k, np.array([6.9, 8.7, 4.5]) * k, res(28, 14), res(15, 7), rot=R, mat='gem', name='gem')
    q = (gem.v - p) @ R / k
    gem.uv = np.stack([q[:, 0] / 14.6 + .5, .5 - q[:, 1] / 18.2], 1)
    return [fuse(out + [b, orient(gem)], 'chest_ribbon')]


def skirt_ribbons():
    out = []
    k = SX
    for s in (1, -1):
        a, t = Rad(55) * s, (655 - WAIST) / (684 - WAIST)
        p = skirt_pos(a, t, 5.4)
        n = finite_n(lambda q, r: skirt_pos(q, r, 5.5, 0.0), np.array([a]), np.array([min(t, .97)]))[0]
        fr = frame(n if n[2] > 0 else -n)
        ro = Rad(8) * s
        fr = (fr[0] * np.cos(ro) + fr[1] * np.sin(ro), fr[1] * np.cos(ro) - fr[0] * np.sin(ro), fr[2])
        tl = [dict(path=[(-3 * k, -5 * k, 0), (-10 * k, -30 * k, 3 * k), (-15 * k, -59 * k, 5 * k)], w0=5 * k, w1=8.8 * k, notch=.5, skew=.15),
              dict(path=[(4 * k, -5 * k, 0), (14 * k, -28 * k, 3 * k), (24 * k, -52 * k, 5 * k)], w0=5 * k, w1=8.8 * k, notch=.5, skew=-.15)]
        nm = 'skirt_ribbon' + ('_L' if s > 0 else '_R')
        out.append(fuse(bow(p, fr, 31 * k, 22.5 * k, 7.6 * k, 6.2 * k, RIB['trim'], nm, droop=1.5 * k, flare=.25, tails=tl, tail_cell=RIB['trim_tail'], knot=(5.2 * k, 8 * k, 6.8 * k), knot_cell=RIB['gold']), nm))
    return out


# ---------------------------------------------------------------- 텍스처
def tex_dress(worn=False):
    """가로: 뒤-앞-뒤 (정면이 가운데), 세로: 목 -> 허리(70) -> 끝단. 치마는 1칸 = 원본 1px"""
    W_, H_ = 1000, 279
    c = Canvas(0, 0, W_, H_, 2.3, bg='#2f3664')
    k = c.c
    c.vgrad(0, 70, [(0, '#282e58', 1), (.5, '#2f3664', 1), (1, '#262c55', 1)]); k.rectangle(0, 0, W_, 70.5); k.fill()
    k.translate(0, 70)
    c.vgrad(0, 209, [(0, '#262c55', 1), (.25, '#2c3360', 1), (.7, '#303767', 1), (1, '#2d3462', 1)]); k.rectangle(0, 0, W_, 210); k.fill()
    # 접힌 주름 그늘: 겉면의 물결이 들어간 자리에
    A = np.linspace(-np.pi, np.pi, 1441)
    f = fold(A, np.ones_like(A))
    lo = [i for i in range(8, 1433) if f[i] == f[i - 8:i + 9].min() and f[i] < 1.0]
    rng = np.random.default_rng(3)
    for i in lo:
        x = (A[i] / (2 * np.pi) + .5) * W_
        front = abs(A[i]) < Rad(40)
        h = rng.uniform(62, 86) if not front else 28
        c.poly([(x - 7, 209.5), (x + 7, 209.5), (x + 1, 209 - h)], '#242a52', .85)
        c.stroke([(x + 5, 209.5), (x + 3.4, 209 - h * .45), (x + 1.4, 209 - h * .95)], 1.4, '#1a1f42', .9, taper='end')
    for i in range(16):                                      # 허리에서 내려오는 잔주름
        x = 31 + i * 62.5 + rng.uniform(-10, 10)
        c.stroke([(x, 0), (x + rng.uniform(-3, 3), 24), (x + rng.uniform(-6, 6), rng.uniform(44, 74))], 1.6, '#1c2145', .8, taper='end')
    o = curve(AP_OUT, 60); o = np.concatenate([o, (o[::-1] * [-1, 1])[1:]]); o = o[o[:, 1] > 500]
    ax, ay = seen(o[:, 0] * 1.012, o[:, 1] + 3.4, 0)           # 앞치마 그림자
    if worn: c.path(list(zip((ax / (2 * np.pi) + .5) * W_, ay * 209))); c.src('#1d2246', .92); k.fill()      # 앞치마를 입었을 때만
    g, g2 = '#c4946a', '#a67a56'
    c.path([(0, 185.4), (W_, 185.4)], False); c.src(g2); k.set_line_width(1.0); k.stroke()
    c.path([(0, 190.4), (W_, 190.4)], False); c.src(g); k.set_line_width(1.75); k.stroke()

    def motif(x, y, q=1.0, r0=0):
        """가는 붓으로 그린 십자 꽃: 잎 넷, 위로 뻗은 줄기, 잔 점"""
        for r in (0, 90, 180, 270):
            t = Rad(r + r0)
            u, v = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)])
            o = np.array([x, y])
            c.blob([tuple(o + u * a_ * q + v * b_ * q) for a_, b_ in ((.8, 0), (3.0, 1.15), (6.6, .5), (7.6, 0), (6.6, -.5), (3.0, -1.15))], g)
        c.ellipse(x, y, 1.15 * q, 1.15 * q, g)
        c.stroke([(x, y - 6 * q), (x + .5 * q, y - 9 * q), (x - .2 * q, y - 11.6 * q)], .75, g, .95, taper='end')
        for dx, dy in ((-4.6, -4.4), (4.5, -4.8), (-4.8, 4.2), (4.7, 4.4), (-2.6, -9.4), (3.2, -8.8)):
            c.ellipse(x + dx * q, y + dy * q, 1.05 * q, .55 * q, g, .95, dx * dy)
    c.path([(0, 208.4), (W_, 208.4)], False); c.src('#10132c'); k.set_line_width(1.7); k.stroke()     # 끝단 선
    for s_ in (1, -1):
        for d_, q in ((27, .82), (36, 1.02), (71, 1.08), (87, 1.25), (106, 1.18), (124, 1.18), (140, 1.18), (155.5, 1.18), (171.5, 1.18)):
            motif((.5 + s_ * d_ / 360) * W_, 172.0, q, 6 * s_)
        for d_ in (20, 42, 78.5, 96, 98.5, 114, 116.5, 131, 133, 147, 149, 162.5, 164.5, 179):
            c.ellipse((.5 + s_ * d_ / 360) * W_, 176.5 - 2.4 * (d_ % 2), .95, .95, g, .9)
    return c.png()


def tex_bib(worn=False):
    """가슴판: 가로 -70..70 px, 세로 343..465"""
    c = Canvas(-70, 343, 70, 465, 6.0, bg='#fbf9fd')
    k = c.c
    sh = '#dcd7e8'
    c.vgrad(343, 374, [(0, '#c9c3d8', 1), (.6, '#dcd7e8', .9), (1, '#fbf9fd', 0)]); k.rectangle(-70, 340, 140, 36); k.fill()
    k.save(); k.translate(0, 0)
    c.path([(-70, 444), (-44, 441), (-20, 444), (0, 441), (22, 444), (46, 441), (70, 444), (70, 466), (-70, 466)]); c.src(sh, .85); k.fill()
    k.restore()
    for s in (1, -1):
        for x in TUCK + [48.8]:
            c.poly([(s * (x + .2), 343), (s * (x + 2.1), 343), (s * (x + 1.6), 465), (s * (x + .2), 465)], sh, .60)
            c.stroke([(s * x, 343), (s * x, 400), (s * x, 466)], .62 if x < 48 else .8, '#a8a3bd', .95, sm=False)
        for y0, y1, x in ((372, 392, 43), (398, 414, 57), (420, 436, 56), (380, 396, 58)):   # 프릴 쪽 잔주름
            c.stroke([(s * x, y0), (s * (x - 2.5), (y0 + y1) / 2), (s * (x - 1), y1)], 1.3, '#c5bfd5', .9, taper=True)
    c.vgrad(388, 398, [(0, sh, .0), (1, sh, 0)])
    if worn: c.poly([(-24, 384), (24, 384), (18, 396), (-18, 396)], sh, .7)             # 리본 그늘 (리본을 달았을 때만)
    return c.png()


def whale(c, x, y, k=1.0):
    """앞치마의 고래 자수: 원본처럼 왼쪽을 보는 고래와 물줄기"""
    q = lambda pts: [(x + a * k, y + b * k) for a, b in pts]
    nv = '#34468f'
    c.blob(q([(-24.5, 6.0), (-23.6, -2.0), (-18.4, -9.0), (-10.0, -12.0), (-2.0, -9.4), (4.4, -3.0), (9.6, 3.2), (14.6, 4.0), (18.0, .2), (18.6, -4.4), (21.4, -3.6), (21.4, 3.2), (16.0, 9.4), (8.6, 11.8), (3.0, 11.2), (1.0, 13.6), (-4.0, 12.0), (-9.4, 8.4), (-16.0, 4.6)]), nv)
    c.blob(q([(18.4, -2.6), (13.6, -6.4), (13.2, -9.2), (17.4, -9.0), (20.0, -6.4), (22.6, -9.6), (26.6, -9.4), (25.8, -5.8), (21.4, -2.4)]), nv)
    c.blob(q([(-24.2, 6.6), (-16.4, 5.0), (-9.8, 8.8), (-4.4, 12.4), (-.4, 14.0), (-8.0, 16.4), (-16.0, 15.0), (-22.0, 11.2)]), '#fbfaff')
    c.stroke(q([(-24.4, 6.4), (-22.2, 11.2), (-16.0, 15.2), (-8.0, 16.6), (-.6, 14.2)]), .75, nv)
    c.ellipse(x - 15.6 * k, y + .8 * k, .95 * k, .95 * k, '#fbfaff'); c.ellipse(x - 9.6 * k, y + 4.0 * k, .8 * k, .8 * k, '#fbfaff')
    c.stroke(q([(-7.6, -15.6), (-7.4, -20.0), (-10.0, -22.4), (-12.4, -20.4)]), 1.2, nv)
    c.stroke(q([(-4.2, -16.4), (-1.4, -18.6), (2.2, -17.0)]), 1.2, nv)
    c.stroke(q([(-4.6, -19.6), (-2.6, -22.6), (.6, -23.0)]), 1.1, nv)


def tex_apron():
    c = Canvas(-95, 490, 95, 650, 5.2, bg='#fcfafe')
    k = c.c
    sh = '#dcd7e8'
    c.vgrad(490, 520, [(0, '#c9c3d8', 1), (.36, '#cfc9dd', .95), (1, '#fcfafe', 0)]); k.rectangle(-95, 490, 190, 32); k.fill()
    for p in ([(-34, 497), (-25, 497), (-12, 527), (-3, 536), (-16, 531)], [(-48, 497), (-43, 497), (-40, 534), (-36, 556), (-43, 536)], [(20, 497), (30, 497), (16, 532), (0, 549), (12, 530)],
              [(44, 497), (51, 497), (43, 535), (37, 552), (41, 528)], [(-6, 497), (3, 497), (0, 514)]):
        c.poly(p, sh, .8)
    for p in ([(22, 552), (30, 540), (17, 575), (14, 590)], [(-68, 616), (-46, 632), (-30, 638), (-52, 634)]):
        c.poly(p, sh, .45)
    s = curve(AP_IN, 60)
    ins = [(x * .925, 497 + (y - 497) * .955) for x, y in s if y > 499]
    for sg in (1, -1):
        c.path([(x * sg, y) for x, y in ins], False); c.src('#cbc5da'); k.set_line_width(1.1); k.stroke()
        c.path([(x * sg * 1.04, 497 + (y - 497) * 1.030) for x, y in ins], False); c.src('#e2deec'); k.set_line_width(.9); k.stroke()
    whale(c, 46.5, 600)
    return c.png()


def tex_sleeve():
    """세로 0~.60 소매, .66~.99 소맷단"""
    c = Canvas(0, 0, 360, 200, 2.8, bg='#2f3664')
    k = c.c
    vy = lambda t: (t + .14) / 1.025 * .60 * 200
    c.vgrad(0, 122, [(0, '#2a305b', 1), (.22, '#323969', 1), (.44, '#292f5a', 1), (.50, '#272d57', 1), (.76, '#323969', 1), (1, '#272d57', 1)]); k.rectangle(0, 0, 360, 126); k.fill()
    y0, y1 = vy(.365), vy(.885)
    rng = np.random.default_rng(8)
    for i in range(18):
        x = i * 20 + rng.uniform(-4, 4)
        for yy, up, ln in ((y0, -1, rng.uniform(9, 20)), (y0, 1, rng.uniform(10, 24)), (y1, -1, rng.uniform(12, 26))):
            c.stroke([(x, yy), (x + 1.5, yy + up * ln * .5), (x + rng.uniform(-3, 5), yy + up * ln)], 2.0, '#1c2145', .8, taper='end')
    c.path([(0, y0), (360, y0)], False); c.src('#1a1f42'); k.set_line_width(1.5); k.stroke()
    k.rectangle(0, 128, 360, 72); c.src('#2d3462'); k.fill()
    for y in (138.5, 193):
        c.path([(0, y), (360, y)], False); c.src('#c4946a'); k.set_line_width(3.6); k.stroke()
    for i in range(12):                                      # 작은 십자와 별을 번갈아
        x, y = 15 + i * 30, 165.5
        if i % 4 == 1:
            c.poly([(x + (8.6 if j % 2 == 0 else 3.9) * np.sin(np.pi * j / 5), y - (8.6 if j % 2 == 0 else 3.9) * np.cos(np.pi * j / 5) * 1.12) for j in range(10)], '#d0a177')
        else:
            z = 1.0 if i % 2 == 0 else .72
            for r in (0, 90, 180, 270):
                t = Rad(r)
                c.ellipse(x + 4.4 * z * np.cos(t), y + 4.9 * z * np.sin(t), 3.7 * z, 2.0 * z, '#d0a177', 1, t)
    return c.png()


def tex_corset():
    c = Canvas(-180, 454, 180, 502.5, 4, bg='#2b315d')
    k = c.c
    c.vgrad(454, 502.5, [(0, '#2f3665', 1), (.5, '#2b315d', 1), (1, '#252b53', 1)]); k.paint()
    for x in (-39, 39, -80, 80, -128, 128):
        c.stroke([(x, 454), (x * .985, 478), (x, 503)], 1.0, '#171b3a', .9)
    for y in (458.4, 498.0):
        c.path([(-180, y), (180, y)], False); c.src('#1d2246', .9); k.set_line_width(.9); k.stroke()
    return c.png()


def tex_gem():
    c = Canvas(0, 0, 1, 1, 128, bg='#2a7fd8')
    c.vgrad(0, 1, [(0, '#1f63bd', 1), (.5, '#2f8be0', 1), (1, '#6cc3f5', 1)]); c.c.paint()
    c.ellipse(.5, .74, .30, .17, '#8fdcfb', .8)
    c.ellipse(.34, .26, .13, .10, '#e6f6ff', .95, -.4)
    c.ellipse(.62, .20, .05, .04, '#e6f6ff', .8)
    return c.png()
