"""움직임 만들기. 걷기·달리기·돌기·손 흔들기·춤·백덤블링은 프리셋(Mesh2Motion / Quaternius, CC0)을 retarget.py 로 옮긴 것,
서 있기와 치맛자락 인사는 시간의 함수로 적은 것. 웹 뷰어·GLB(회전 표)와 MMD(VMD)가 같은 자료를 씀

자세의 좌표: x 캐릭터 왼쪽, y 위, z 앞. 팔은 방향 벡터로, 다리는 발 자리로 적으면 관절 각도를 풀어 줌
"""
import numpy as np

import body
import memo
import retarget
import rig
from geo import *
from retarget import Pose, join, close

FPS = 30
TAU = 2 * np.pi
sin, cos = np.sin, np.cos
rx, ry, rz = (lambda a: rig.rot([1, 0, 0], a)), (lambda a: rig.rot([0, 1, 0], a)), (lambda a: rig.rot([0, 0, 1], a))


def ease(a, b, t):
    """a~b 초 사이에 0 -> 1"""
    return float(smooth(a, b, t))


def pulse(t, a, b, w=.35):
    return ease(a, a + w, t) * (1 - ease(b - w, b, t))


class Maker:
    def __init__(self):
        self.K = rig.Skin(); K = self.K
        self.P = lambda n: K.head[K.id[n]]
        self.T = rig.arm_pose(K, 0)                          # 기준: 팔을 벌리고 손바닥이 아래인 자세
        w, T, f, n, z = body.hand_frame()
        self.palm = {'.L': -n if n[0] > 0 else n}            # 손바닥 방향 (그림 자세)
        G = self.world(self.T)
        # T 자세에서 손바닥이 향하는 쪽
        self.palmT = {t: unit(G['hand' + t] @ (self.palm['.L'] * ([1, 1, 1] if t == '.L' else [-1, 1, 1]))) for t in ('.L', '.R')}

    def world(self, R):
        """부모 기준 회전 -> 월드 회전"""
        W = {}
        for b in self.K.bones:
            r = R.get(b.name, np.eye(3))
            W[b.name] = r if b.parent is None else W[b.parent] @ r
        return W

    def arm(self, R, side, up, low, palm=None, hand=None, curl=12, shoulder=None):
        """팔: 위팔 방향 up, 아래팔 방향 low, 손바닥 방향 palm (몸통 기준 벡터, 왼팔 기준으로 적고 오른팔은 좌우를 뒤집음)"""
        s = '.L' if side > 0 else '.R'
        fl = np.array([side, 1, 1.0])
        up, low = unit(np.array(up, float) * fl), unit(np.array(low, float) * fl)
        hand = low if hand is None else unit(np.array(hand, float) * fl)
        K = self.K
        if shoulder is not None:
            R['shoulder' + s] = rz(shoulder * side)
        Gs = R.get('shoulder' + s, np.eye(3))                # chest 기준
        a0, b0 = self.P('elbow' + s) - self.P('arm' + s), self.P('hand' + s) - self.P('elbow' + s)
        h0 = (self.P('middle1' + s) + self.P('ring1' + s)) / 2 - self.P('hand' + s)
        # 위팔: 방향을 맞춘 뒤 팔꿈치가 굽는 면에 맞게 비틂
        A = rig.between(a0, up)
        hinge = np.cross(up, low)
        B = rig.between(A @ b0, low) @ A
        if palm is not None:                                 # 손바닥이 보는 쪽으로 아래팔을 비틂
            p0 = B @ (self.palm['.L'] * fl); p0 = p0 - (p0 @ low) * low
            p1 = np.array(palm, float) * fl; p1 = p1 - (p1 @ low) * low
            if np.linalg.norm(p0) > 1e-3 and np.linalg.norm(p1) > 1e-3:
                p0, p1 = unit(p0), unit(p1)
                g = np.degrees(np.arctan2(np.cross(p0, p1) @ low, p0 @ p1))
                B = rig.rot(low, g) @ B
                A = rig.rot(up, g * .25) @ A
        H = rig.between(B @ h0, hand) @ B
        R['arm' + s] = Gs.T @ A
        R['elbow' + s] = A.T @ B
        R['hand' + s] = B.T @ H
        # 손가락: 손바닥 쪽으로 굽힘
        f = unit(h0); ax = np.cross(f, self.palm['.L'] * fl)
        c = np.broadcast_to(np.asarray(curl, float), (3,))
        for nm, k in (('index', .85), ('middle', 1.0), ('ring', 1.1), ('little', 1.2)):
            for i in (1, 2, 3):
                R[f'{nm}{i}{s}'] = rig.rot(ax, c[i - 1] * k)
        for i in (1, 2):
            R[f'thumb{i}{s}'] = rig.rot(ax, c[0] * .35)

    def leg(self, R, side, foot, pitch=0.0, yaw=0.0, hips=np.eye(3), shift=np.zeros(3), knee=(0, 0, 1)):
        """다리: 발목이 월드 자리 foot(쉬는 자세에서 움직인 양, px) 에 오도록 두 관절을 풂"""
        s = '.L' if side > 0 else '.R'
        p, k, a = self.P('leg' + s), self.P('knee' + s), self.P('foot' + s)
        root = self.P('hips')
        hip = root + shift + hips @ (p - root)
        tgt = a + np.array(foot, float) * rig.SXY
        L1, L2 = np.linalg.norm(k - p), np.linalg.norm(a - k)
        d = tgt - hip; D = np.linalg.norm(d); D2 = min(D, (L1 + L2) * .9995); d = d / D
        c = (L1 ** 2 + D2 ** 2 - L2 ** 2) / (2 * L1 * D2); q = np.sqrt(max(1 - c * c, 0))
        f = np.array(knee, float); f = unit(f - (f @ d) * d)
        u = d * c + f * q                                    # 허벅지 방향
        low = unit(hip + d * D2 - (hip + u * L1))
        A = rig.between(hips @ (k - p), u) @ hips
        B = rig.between(A @ (a - k), low) @ A
        F_ = ry(yaw) @ rx(pitch)
        R['leg' + s] = hips.T @ A; R['knee' + s] = A.T @ B; R['foot' + s] = B.T @ F_
        return hip + u * L1 + low * L2


def rest_arms(M, R, sway=0.0, k=1.0, fwd=0.0):
    """옆으로 자연스럽게 내린 팔. 팔꿈치가 살짝 굽고 손은 치마 옆에 떠 있음"""
    for s in (1, -1):
        M.arm(R, s, (.47, -.87, .00 + .03 * sway * s + fwd), (.37, -.90, .22 + .02 * sway * s + fwd), palm=(-.75, -.1, -.65), hand=(.44, -.88, .16), curl=(13, 17, 13))


def spread(R, k, side=(1, 1)):
    """치마를 들어 올리는 만큼 치마 뼈를 벌림"""
    for s, q in (('.L', side[0]), ('.R', side[1])):
        sg = 1 if s == '.L' else -1
        for i, a in ((1, 6), (2, 26), (3, 24), (4, 8)):
            R[f'skirt{i}_1{s}'] = rig.rot([-.15 if i < 3 else .2, 0, sg], a * k * q)


def pose(R, shift, feet, m=None, knee=None):
    """시간 함수로 적은 자세 -> Pose. feet: {1/-1: (옮김, 숙임 각도, 좌우 각도)}"""
    n = {1: '.L', -1: '.R'}
    return Pose(R, shift, {n[s]: np.array(f[0], float) for s, f in feet.items()}, {n[s]: ry(f[2] if len(f) > 2 else 0) @ rx(f[1]) for s, f in feet.items()}, {n[s]: unit(np.cross([0, 1.0, 0], np.array((knee or {}).get(s, (.06 * s, 0, 1)), float))) for s in feet}, m)


def soft(t, a, b):
    """처음과 끝이 모두 천천히인 0 -> 1 (가속·감속이 부드러움)"""
    x = float(np.clip((t - a) / (b - a), 0, 1)); return x * x * x * (x * (x * 6 - 15) + 10)


def idle(M, t, T=8.0):
    """숨쉬기 + 체중을 좌우로 천천히 옮김. 몸통이 먼저 가고 머리와 팔이 조금 늦게 따라감"""
    w = lambda lag=0.0: sin(TAU * (t - lag) / T) + .18 * sin(TAU * 2 * (t - lag) / T + .8); b = lambda lag=0.0: sin(TAU * (t - lag) / (T / 2.0) - .6)
    R = {'hips': rz(-1.9 * w()) @ ry(1.6 * w(.25)), 'spine': rx(.7 * b()) @ rz(1.7 * w(.12)) @ ry(-.8 * w(.2)), 'chest': rx(-1.2 * b(.08)) @ rz(1.2 * w(.22)) @ ry(-1.0 * w(.3)), 'neck': rx(.6 * b(.15)) @ rz(-.8 * w(.35)), 'head': rx(.9 * b(.3)) @ ry(3.4 * w(.6)) @ rz(-2.4 * w(.5))}
    rest_arms(M, R, w(.4))
    for s, n in ((1, '.L'), (-1, '.R')): R['shoulder' + n] = rz((1.1 * b(.05)) * s)
    lift = lambda s: max(0.0, -w() * s)                      # 체중이 빠진 쪽 무릎이 살짝 풀림
    f = {s: ((1.5 * s, 0, 2.0 * s), 0, 5 * s) for s in (1, -1)}
    m = {'blink': pulse(t, 2.55, 2.75, .08) + pulse(t, 5.6, 5.8, .08) + pulse(t, 5.95, 6.13, .07)}
    return pose(R, np.array([5.2 * w(), -2.6 - 1.0 * b(), .6 * w(.3)]), f, m)


def curtsy(M, t):
    """치맛자락을 살짝 들고 한 발을 뒤로 빼며 무릎을 굽히는 인사 (5.6초)"""
    g = soft(t, .15, 1.15) * (1 - soft(t, 4.25, 5.35))        # 치맛자락 잡기
    f_ = soft(t, .45, 1.35) * (1 - soft(t, 3.95, 5.0))        # 발 빼기
    d = soft(t, 1.05, 2.05) * (1 - soft(t, 3.0, 4.15))        # 무릎 굽히기
    h = soft(t, 1.25, 2.30) * (1 - soft(t, 3.2, 4.40))        # 고개는 조금 늦게
    b = sin(TAU * t / 2.8)
    R = {'hips': rx(5 * d) @ ry(-5 * f_), 'spine': rx(6 * d + .6 * b) @ ry(2 * f_), 'chest': rx(6 * d - 1.5 * g - .8 * b) @ ry(2 * f_), 'neck': rx(5 * h), 'head': rx(9 * h - 2 * g * (1 - h)) @ rz(4.5 * g * (1 - .6 * h)) @ ry(1.5 * f_)}
    lo = lambda a, c: np.array(a, float) * (1 - g) + np.array(c, float) * g
    for s in (1, -1):
        M.arm(R, s, lo((.47, -.87, .0), (.76, -.63, .06)), lo((.37, -.90, .22), (.55, -.80, .22)), palm=lo((-.75, -.1, -.65), (-.55, -.2, -.8)), hand=lo((.44, -.88, .16), (.36, -.92, .12)), curl=np.array([13, 17, 13]) + np.array([30, 34, 20]) * g)
    lift = 4 * f_ * (1 - f_)                                 # 발을 뺄 때 살짝 들어 옮김
    ft = {1: ((0, 0, 7 * f_), 0, 4), -1: ((17 * f_, 8.5 * f_ + 9 * lift, -28 * f_), 35 * f_ + 8 * lift, -4)}
    spread(R, .85 * g)
    shut = soft(t, 1.35, 1.7) * (1 - soft(t, 3.55, 3.95)) + pulse(t, 4.9, 5.08, .07); m = {'blink': shut, 'smile_wide': .85 * g, 'eye_fun': .4 * g * (1 - shut)}
    return pose(R, np.array([3 * f_, -2.0 - 27 * d - .8 * b, -4 * d]), ft, m, {1: (.10, 0, 1), -1: (-.16, 0, 1)})


def face(ps, fn, fps=FPS):
    """표정을 시간의 함수로 얹음"""
    return [Pose(p.R, p.shift, p.A, p.F, p.N, fn(i / fps)) for i, p in enumerate(ps)]


def turned(ps, yaw):
    """몸 전체를 세로축으로 돌림 (도)"""
    Y = ry(yaw); foot = {s: np.array([54.0 * g, 0, -13.5]) for s, g in (('.L', 1), ('.R', -1))}; out = []
    for p in ps:
        R = dict(p.R); R['hips'] = Y @ R['hips']
        out.append(Pose(R, Y @ p.shift, {s: Y @ (foot[s] + a) - foot[s] for s, a in p.A.items()}, {s: Y @ f for s, f in p.F.items()}, {s: Y @ n for s, n in p.N.items()}, p.m))
    return out


def hold(p, n):
    return [p] * n


def upright(T, ps, a, b, ground=(.75, .50, .45, .40, .34), air=.85, tuck=.45):
    """공중제비를 큰 머리·짧은 다리에 맞춤. a~b 프레임에 한 바퀴를 돈다고 보고, 그 기준에서 벗어나 숙인 각도를
    땅에서는 많이(ground: 골반, 허리, 가슴, 목, 머리), 공중에서는 조금(air) 줄이고, 공중에서 무릎을 덜 접음(tuck)"""
    names = ('hips', 'spine', 'chest', 'neck', 'head'); out = []
    for i, p in enumerate(ps):
        u = float(np.clip((i - a) / (b - a), 0, 1)); s_ = u * u * (3 - 2 * u); C = rx(-360 * s_); w = float(smooth(0, .22, u) * (1 - smooth(.78, 1, u)))
        G, _ = T.fk(p); R = dict(p.R); N = {b_: C @ retarget.damp(C.T @ G[b_], k * (1 - w) + air * w) for b_, k in zip(names, ground)}
        for b_, q in zip(names, ('root',) + names): R[b_] = N[b_] if q == 'root' else N[q].T @ N[b_]
        A = {}
        for s, v in p.A.items():                             # 발목: 골반에서 본 자리를 쉬는 자리 쪽으로 되돌림
            r0 = (M_foot(T, s) - T.P('hips')) / rig.SXY; q = r0 + v - p.shift; A[s] = v + (N['hips'] @ r0 - q) * tuck * w
        # 땅에서 몸을 세운 만큼 뒤로 뺀 골반도 되돌림
        out.append(Pose(R, p.shift * [1, 1, 1 - .5 * (1 - w)], A, p.F, {s: N['hips'] @ G['hips'].T @ v for s, v in p.N.items()}, p.m))      # 무릎의 축도 골반을 따라 돌림
    return out


def wide(T, ps, s, up, out, wag=.9, open_=.75):
    """들어 올린 팔(s: '.L'/'.R')의 팔꿈치를 옆으로 up 도 더 들고 아래팔을 바깥으로 out 도 기울임. 큰 머리에 손이 가리지 않게.
    wag: 좌우로 흔드는 폭을 키움, open_: 손가락을 폄"""
    from scipy.ndimage import gaussian_filter1d
    g = 1 if s == '.L' else -1; res = []; D = []
    for p in ps:
        G, X = T.fk(p); c = G['chest']; D.append(c.T @ unit(X['hand' + s] - X['elbow' + s]))
    D = np.array(D); w = smooth(-.15, .65, D[:, 1]); f = np.degrees(np.arctan2(D[:, 0], np.maximum(D[:, 1], .25))) * w; f = (f - gaussian_filter1d(f, 11, mode='nearest')) * wag * smooth(.6, 1, w)
    for p, k, q in zip(ps, w, f):
        G, X = T.fk(p); c = G['chest']; R = dict(p.R)
        a = c @ rz(up * k * g) @ c.T @ G['arm' + s]; e = c @ rz(-out * k * g - q) @ c.T @ G['elbow' + s]
        R['arm' + s] = G['shoulder' + s].T @ a; R['elbow' + s] = a.T @ e
        for n in retarget.FING:
            if n + s in R: R[n + s] = retarget.slerp(R[n + s], T.M.T.get(n + s, np.eye(3)), open_ * k)
        res.append(Pose(R, p.shift, p.A, p.F, p.N, p.m))
    return res


def clear_arm(T, ps, s, deg, at, half):
    """팔(s)을 at 번째 장면을 가운데로 앞뒤 half 장면에 걸쳐 옆으로 deg 도까지 더 벌림 (다리에 들린 치마 자락에 손이 닿는 순간에)"""
    g = 1 if s == '.L' else -1; res = []
    for i, p in enumerate(ps):
        k = float(np.cos(np.clip((i - at) / half, -1, 1) * np.pi / 2) ** 2); G, _ = T.fk(p); c = G['chest']; R = dict(p.R); R['arm' + s] = G['shoulder' + s].T @ c @ rz(deg * k * g) @ c.T @ G['arm' + s]; res.append(Pose(R, p.shift, p.A, p.F, p.N, p.m))
    return res


def M_foot(T, s):
    return T.P('foot' + s)


def neutral(T, ps, end=0.0, toe=5.0):
    """처음과 끝의 선 자세를 나란히 선 자세로 맞춤 (end: 끝에서 몸이 향하는 각도). 어긋난 양은 그 발이 공중에 떠서 움직이는 동안에만
    고치므로 디딘 발은 미끄러지지 않고, 이어 붙이는 자리에서도 발이 끌리지 않음"""
    yaw = lambda m: float(np.degrees(np.arctan2(m[0, 2], m[2, 2]))); foot = {'.L': np.array([54.0, 0, -13.5]), '.R': np.array([-54.0, 0, -13.5])}; Y = ry(end); near = lambda a: (a + 180) % 360 - 180
    G0, G1 = T.fk(ps[0])[0], T.fk(ps[-1])[0]; h0 = (yaw(G0['hips']) + yaw(G0['chest'])) / 2; h1 = near((yaw(G1['hips']) + yaw(G1['chest'])) / 2 - end); go = {}
    for s in foot:
        a = np.array([p.A[s] for p in ps]); v = np.r_[0, np.linalg.norm(np.diff(a, axis=0), axis=1)]; v = np.maximum(v - .8, 0); go[s] = np.cumsum(v) / max(v.sum(), 1e-6)
    k_ = (go['.L'] + go['.R']) / 2; k_ = k_ * k_ * (3 - 2 * k_); out = []
    for i, p in enumerate(ps):
        k = k_[i]; up = float(smooth(.35, .95, p.R['hips'][1, 1])); c = ry(-(h0 * (1 - k) + h1 * k) * up); R = dict(p.R); R['hips'] = c @ R['hips']; A, F, N = {}, {}, {}      # up: 몸이 서 있을 때만 방향을 고침
        for s, g in (('.L', 1), ('.R', -1)):
            q = go[s][i]; o0, o1 = ps[0].A[s] * [1, 0, 1], (ps[-1].A[s] - (Y @ foot[s] - foot[s])) * [1, 0, 1]; f0, f1 = yaw(ps[0].F[s]) - toe * g, near(yaw(ps[-1].F[s]) - end - toe * g); r = ry(-(f0 * (1 - q) + f1 * q) * up)
            A[s] = p.A[s] - o0 * (1 - q) - o1 * q; F[s] = r @ p.F[s]; N[s] = r @ p.N[s]
        s0, s1 = ps[0].shift * [1, 0, 1], ps[-1].shift * [1, 0, 1]; out.append(Pose(R, p.shift - s0 * (1 - k) - s1 * k, A, F, N, p.m))
    return out


def make(M):
    """-> {이름: dict(label, poses [Pose], wind 맞바람 세기, solved [(회전, 골반 이동, 표정)])}"""
    T = retarget.Retarget(M); C = {}

    def put(name, label, ps, wind=0.0, clear=True, loop=True):
        if clear: ps = T.clear(ps, loop)
        ps, need = T.reach(ps, loop)
        C[name] = dict(label=label, poses=ps, wind=wind, solved=[T.solve(p) for p in ps], need=need)
    blink = lambda *ts: (lambda t: {'blink': sum(pulse(t, a, a + .18, .07) for a in ts)})
    stand = [idle(M, i / FPS) for i in range(int(8 * FPS))]
    put('idle', '서 있기', stand)
    put('walk', '걷기', face(T.take('walk-female', 38, stride=(.95, 1.0, .82), hips=(.7, 1, 1), spread=13, head=.9, pelvis=.24), lambda t: {'smile_wide': .4, 'eye_fun': .15}), wind=.16)
    put('run', '달리기', face(T.take('run-female', 23, stride=(.8, .72, .66), hips=(.6, .8, .8), spread=16, torso=.85, head=.95, pelvis=.32), lambda t: {'mouth_laugh': .55, 'brow_up': .25}), wind=.75)
    # 왼쪽 -> 제자리 -> 오른쪽 -> 제자리: 돌 때 꼬리·머리카락·치마가 늦게 따라옴
    kw = dict(stride=(.9, 1, .85), spread=13, loop=False); L, R_ = neutral(T, T.take('turn-left-90', **kw), 90), neutral(T, T.take('turn-left-90', flip=True, **kw), -90)
    seq = join([L + hold(L[-1], 14), turned(R_, 90) + hold(turned(R_[-1:], 90)[0], 14), R_ + hold(R_[-1], 14), turned(L, -90) + hold(turned(L[-1:], -90)[0], 14)], 8)
    put('turn', '좌우로 돌기', face(close(seq, 8), blink(1.0, 3.2, 5.4, 7.0)))
    g = wide(T, T.take('greeting', 146, stride=(.62, 1, .9), spread=14, head=1.0), '.R', 34, 12); put('wave', '손 흔들기', face(g, lambda t: {'happy': pulse(t, 1.15, 3.95, .2), 'mouth_laugh': .85 * pulse(t, .85, 4.05, .3), 'brow_up': .3 * pulse(t, .85, 4.05, .3), 'blink': pulse(t, .25, .43, .07)}))
    kw = dict(stride=(.72, .9, .8), hips=(.8, .9, .8), spread=12)
    A, B, D_ = T.take('dance-simple', 34, **kw), T.take('dance-reach-hip', 72, **kw), T.take('dance-charleston', 66, travel=.3, **kw)
    A, B, D_ = (T.calm(q, .8) for q in (A, B, D_)); seq = close(join([A * 4, B * 2, A * 2, D_ * 3], 8), 8); n = len(seq) / FPS
    put('dance', '춤', face(seq, lambda t: {'mouth_laugh': (.5 + .3 * cos(TAU * t / 1.13)) * (1 - .6 * pulse(t, 4.6, 9.2, .4)), 'brow_up': .25, 'happy': pulse(t, 5.6, 8.6, .25) + pulse(t, 12.4, 15.2, .25)}))
    put('curtsy', '치맛자락 인사', [curtsy(M, i / FPS) for i in range(int(5.6 * FPS))])
    f = T.take('backflip', 72, stride=(.7, 1, .9), hips=(1, 1, .9), spread=9, torso=.9, air=.60, loop=False); f = T.calm(upright(T, neutral(T, f), 12, 50), 1.7, loop=False); f = clear_arm(T, f, '.R', 24, 32, 12); s0 = stand[0]      # 내려디딜 때 오른손이 허벅지에 들린 앞치마에 닿음
    seq = close(join([hold(s0, 14), f, hold(s0, 22)], 9), 6); a = 14 / FPS
    put('flip', '백덤블링', face(seq, lambda t: {'brow_angry': .7 * pulse(t, a, a + .75, .2), 'eye_angry': .6 * pulse(t, a, a + .75, .2), 'mouth_o': .7 * pulse(t, a + .55, a + 1.25, .15), 'happy': pulse(t, a + 1.75, a + 2.9, .2), 'mouth_laugh': .9 * pulse(t, a + 1.7, a + 2.9, .25), 'brow_up': .3 * pulse(t, a + 1.7, a + 2.9, .25)}))
    return C


def quat(m):
    """회전 행렬 -> (x, y, z, w)"""
    from scipy.spatial.transform import Rotation
    q = Rotation.from_matrix(m).as_quat()
    return q if q[3] >= 0 else -q


_MADE = {}


def _make(): return make(Maker())
def all_tracks(): return tracks(Maker())


def clips(M):
    if id(M) not in _MADE: _MADE[id(M)] = memo.call(_make)
    return _MADE[id(M)]


def tracks(M):
    """웹 뷰어·GLB용: {이름: dict(label, fps, n, wind, bones, q [n, 뼈, 4], shift [n, 3], morph)}"""
    out = {}
    for name, c in clips(M).items():
        S_ = c['solved']; bones = [b.name for b in M.K.bones if any(b.name in s[0] for s in S_)]
        q = np.array([[quat(s[0].get(b, np.eye(3))) for b in bones] for s in S_])
        for i in range(1, len(q)):                           # 부호가 튀지 않게
            f = (q[i] * q[i - 1]).sum(-1) < 0; q[i][f] *= -1
        keys = sorted({k for s in S_ for k in s[2]})
        out[name] = dict(label=c['label'], fps=FPS, n=len(S_), wind=c['wind'], bones=bones, q=q, shift=np.array([s[1] for s in S_]) * rig.SXY, keys=keys, morph=np.array([[s[2].get(k, 0) for k in keys] for s in S_]))
    return out


# ---------------------------------------------------------------- VMD
MORPH_JP = {'blink': 'まばたき', 'happy': '笑い', 'mouth_laugh': 'ワ', 'mouth_o': 'お', 'smile_wide': 'にっこり', 'brow_angry': '怒り', 'eye_angry': 'キリッ', 'eye_fun': '微笑み', 'brow_up': '上'}
SKIP = ('skirt', 'hair', 'tail', 'bow', 'strand', 'sidelock', 'bang', 'ahoge', 'fluke', 'ear', 'eye')


def thin(v, tol, dist):
    """이어진 열쇠 v[프레임] 에서 앞뒤 열쇠 사이의 직선으로 충분한 것을 덜어 냄 -> 남길 프레임. dist(a, b, 비율, 실제) = 어긋난 양"""
    keep = {0, len(v) - 1}; st = [(0, len(v) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2: continue
        e = [dist(v[a], v[b], (i - a) / (b - a), v[i]) for i in range(a + 1, b)]; k = int(np.argmax(e))
        if e[k] > tol: keep.add(a + 1 + k); st += [(a, a + 1 + k), (a + 1 + k, b)]
    return sorted(keep)


def apart(v, tol, dist):
    """thin 과 같지만 열쇠 사이를 늘 2프레임 이상 둠. MMD 는 바로 다음 프레임에 열쇠가 있으면 사이를 잇지 않고 한 번에 건너뛰므로,
    빠르게 도는 몸통이 계단처럼 끊기고 거기에 매달린 치마·꼬리·머리카락이 튐"""
    n = len(v); i = list(range(0, n, 2)); i = i if i[-1] == n - 1 else i[:-1] + [n - 1]; return [i[k] for k in thin(np.asarray(v)[i], tol, dist)]


def slerp_err(a, b, u, x):
    b = b if a @ b >= 0 else -b; c = min(a @ b, 1.0); t = np.arccos(c)
    q = a * (1 - u) + b * u if t < 1e-4 else (a * np.sin(t * (1 - u)) + b * np.sin(t * u)) / np.sin(t)
    return np.degrees(2 * np.arccos(min(abs(q / np.linalg.norm(q) @ x), 1.0)))


TRUNK = ('センター', '下半身', '上半身', '上半身2', '首', '頭', '尻尾元')      # 흔들리는 것이 매달린 뼈


def aside(M, S_, clear=.06):
    """꼬리 뿌리(尻尾元) 뼈의 회전: 뒤로 찬 다리를 꼬리가 옆으로 비키는 만큼 (페이지의 Rig.aside 와 같은 셈). 물리만으로는 다리가 꼬리를 세게 쳐서 치마까지 튐"""
    from scipy.ndimage import gaussian_filter1d
    P, F_ = M.P, rig.TAIL_F; o = P('tail1'); T = [(P(f'tail{k}') * (1 - u) + P(f'tail{k + 1}') * u, float(body.TAIL_R(F_[k - 1] * (1 - u) + F_[k] * u)) / 100) for k in (2, 3, 4) for u in (0, .5)]; ax = unit(np.cross(P('tail3') - P('tail2'), np.array([1.0, 0, 0]))); need = np.zeros((len(S_), 2))
    for i, (R, _, _) in enumerate(S_):                       # 모두 골반에서 본 자리
        for g, s in ((0, '.L'), (1, '.R')):
            A = R['leg' + s]; B = A @ R['knee' + s]; C = B @ R['foot' + s]; k = P('leg' + s) + A @ (P('knee' + s) - P('leg' + s)); f = k + B @ (P('foot' + s) - P('knee' + s)); t = f + C @ (P('toe' + s) - P('foot' + s)); side = 1 - 2 * g
            for a, b, r in ((k, f, .29), (f, t, .33)):
                for u in np.linspace(0, 1, 5):
                    c = a * (1 - u) + b * u
                    for p, w in T:
                        d = p - c; q = (r + w + clear) ** 2 - d @ d + d[0] ** 2
                        if q > 0: need[i, g] = max(need[i, g], np.arctan2(max(np.sqrt(q) + d[0] * side, 0), np.linalg.norm(p - o)))
    a = np.clip(need[:, 1] - need[:, 0], -.6, .6); a = gaussian_filter1d(a, 1.0); return [rig.rot(ax, float(np.degrees(x))) for x in a]


def to_vmd(M, S_):
    """푼 자세 목록 [(회전, 골반 이동 px, 표정)] -> VMD. MMD 의 기본 자세(팔 40도)를 기준으로 회전을 바꿔 적음.
    다리는 발 IK 와 관절 회전을 둘 다 적음: IK 가 시작부터 이미 맞아 있으므로 무릎이 엉뚱한 쪽으로 꺾이지 않음"""
    import pmx
    A = M.world(rig.arm_pose(M.K, pmx.DOWN)); K = M.K; P = M.P; par = {b.name: b.parent for b in K.bones}
    jp = {b['src']: b['name'] for b in pmx.bone_table(K, rig.pose(K, rig.arm_pose(K, pmx.DOWN))) if b['src']}
    lh = lambda r: (lambda q: np.array([-q[0], -q[1], q[2], q[3]]))(quat(r)); mv = lambda p: np.array([p[0], p[1], -p[2]]) * pmx.KM
    use = [b.name for b in K.bones if b.name in jp and not b.name.startswith(SKIP)]; rot, pos, mor = {}, {}, {}
    for R, shift, mo in S_:
        W = M.world(R); rel = {b: W[b] @ A[b].T for b in W}; sh = np.asarray(shift, float) * rig.SXY
        # 상반신·하반신은 등뼈 아래 끝에서 갈라져 돌므로, 골반을 축으로 돈 만큼 센터를 옮김
        pos.setdefault('センター', []).append(mv(sh + (np.eye(3) - rel['hips']) @ (P('hips') - P('spine')))); rot.setdefault('センター', []).append(np.array([0, 0, 0, 1.0]))
        for n in use:
            top = par[n] in (None, 'root') or n == 'spine'; rot.setdefault(jp[n], []).append(lh(rel[n] if top else rel[par[n]].T @ rel[n]))
        for s, j in (('.L', '左'), ('.R', '右')):
            hip = P('hips') + sh + rel['hips'] @ (P('leg' + s) - P('hips')); knee = hip + rel['leg' + s] @ (P('knee' + s) - P('leg' + s)); foot = knee + rel['knee' + s] @ (P('foot' + s) - P('knee' + s))
            pos.setdefault(j + '足ＩＫ', []).append(mv(foot - P('foot' + s))); rot.setdefault(j + '足ＩＫ', []).append(lh(rel['foot' + s]))
        for k, v in MORPH_JP.items(): mor.setdefault(v, []).append(float(np.clip(mo.get(k, 0), 0, 1)))
    rot['尻尾元'] = [lh(r) for r in aside(M, S_)]
    F_, Mo = [], []; zero = np.zeros(3)
    for n, q in rot.items():
        q = np.array(q)
        for i in range(1, len(q)):
            if q[i] @ q[i - 1] < 0: q[i] *= -1
        p = np.array(pos.get(n, [zero] * len(q))); leg = n[1:] in ('足', 'ひざ', '足首', '足ＩＫ'); pick = apart if n in TRUNK else thin
        ks = set(pick(q, .25 if leg else .4, slerp_err)) | (set(pick(p, .012, lambda a, b, u, x: np.linalg.norm(a * (1 - u) + b * u - x))) if n in pos else set())
        F_ += [(n, i, p[i], q[i]) for i in sorted(ks)]
    for n, v in mor.items():
        if max(v) > 0: Mo += [(n, i, v[i]) for i in thin(v, .02, lambda a, b, u, x: abs(a * (1 - u) + b * u - x))]
        else: Mo.append((n, 0, 0.0))
    return pmx.vmd(F_, Mo)


# MMD 용 파일: 이름 -> (동작, 되풀이 횟수). MMD 는 되풀이 재생이 끊기므로 짧은 동작은 여러 번 이어 붙임
VMD = {'idle': 2, 'walk': 8, 'run': 13, 'turn': 1, 'wave': 1, 'dance': 1, 'curtsy': 1, 'flip': 1}
ALL = (('idle', .5), ('wave', 1), ('walk', 4), ('run', 6), ('turn', 1), ('dance', 1), ('flip', 1), ('curtsy', 1))


def medley(M):
    """모든 동작을 차례로 이어 붙인 것 -> (푼 자세 목록, [(동작, 시작 프레임)])"""
    C = clips(M); T = retarget.Retarget(M); out, at = [], []
    for name, k in ALL:
        ps = C[name]['poses']; q = list(ps) * int(k) if k >= 1 else list(ps[:int(len(ps) * k)])
        at.append((name, max(len(out) - 14, 0))); out = join([out, q], 14) if out else q
    ps, _ = T.reach(out, False); return [T.solve(p) for p in ps], at


if __name__ == '__main__':
    import os
    import pickle
    M = Maker(); C = clips(M); os.makedirs('build/pmx', exist_ok=True)
    def one(n):                                              # 파일마다 따로 (여러 프로세스로)
        k = VMD[n]; d = to_vmd(M, C[n]['solved'] * k + C[n]['solved'][:1]); open(f'build/pmx/{n}.vmd', 'wb').write(d); print(f'{n}.vmd {len(d) // 1024} KB {len(C[n]["solved"]) * k / FPS:.1f}초')

    def every(_):
        S_, at = medley(M); d = to_vmd(M, S_); open('build/pmx/all.vmd', 'wb').write(d); pickle.dump(dict(n=len(S_), at=at), open('build/vmd_info.pkl', 'wb'))
        print(f'all.vmd {len(d) // 1024} KB {len(S_) / FPS:.1f}초 ', ', '.join(f'{a} {f / FPS:.1f}초' for a, f in at))
    memo.share(lambda n: one(n) if n else every(n), [None, *VMD])      # 가장 긴 것부터
