"""몸의 격자: 몸통·팔·손이 한 덩어리, 다리·발이 한 덩어리씩. 모양은 body.py 의 음함수를 그대로 쓰고, 여기서는 줄이 어디로 지나갈지만 정함.
가슴 둘레 줄은 진동둘레의 네 변에서 팔 둘레 줄이 되고, 팔 둘레 줄은 손등·손바닥을 지나 손가락 줄이 됨. 다리 둘레 줄은 발목에서 부채꼴로 돌아 발가락 줄이 됨"""
import numpy as np

import body
from body import B3, FX, NECK_D, S, SOLE, SX, grad, march, settle
from geo import *
from quilt import KEEP, Quilt, lines, run

px = lambda p: (p[..., 0] / SX, SOLE - p[..., 1] / S, NECK_D - p[..., 2] / SX)      # 월드 -> (가로, 높이, 깊이) px
BAND, LIFT = 1.8, 1.3 * SX                                   # 속옷 끝단의 폭(px)과 천이 살에서 뜬 거리

# ---------------------------------------------------------------- 줄 묶음 (칸 수, 판마다 남길 칸)
TR = lines('허리', 24, 12, 8, 6)                             # 허리 -> 겨드랑이
AS = lines('진동', 16, (0, 3, 5, 7, 9, 11, 13, 16), (0, 3, 5, 8, 11, 13, 16), (0, 3, 5, 8, 11, 13, 16))      # 진동둘레의 앞뒤 변 = 팔의 앞뒤 = 손의 엄지 쪽과 새끼 쪽. 3 과 13 사이가 엄지 자리
AT = lines('진동끝', 16, 8, (0, 3, 5, 8, 11, 13, 16), 4)      # 진동둘레의 위아래 변 = 팔의 바깥과 안 = 손등과 손바닥. 0, 8, 16 이 손가락 사이
TB, TF = lines('등', 12, 6, 4, 3), lines('가슴', 12, 6, 4, 3)
TY = lines('어깨', 6, 3, 2, 2)                               # 어깨 위 -> 목둘레
ONE = lines('끝단', 1, 1, 1, 1)


# ---------------------------------------------------------------- 도구
def isoline(v, t, f):
    """메시 위에서 f = 0 인 선들 [점들] (닫힌 고리만)"""
    f = np.where(np.abs(f) < 1e-9, 1e-9, f); s = f[t] > 0; k = s.any(1) & ~s.all(1); t, s = t[k], s[k]; E = np.zeros((len(t), 3, 2), int) - 1
    for i, (a, b) in enumerate(((0, 1), (1, 2), (2, 0))): x = s[:, a] != s[:, b]; E[x, i] = np.sort(t[x][:, [a, b]], 1)
    e = E[E[..., 0] >= 0].reshape(-1, 2, 2); u, inv = np.unique(e[..., 0] * len(v) + e[..., 1], return_inverse=True); inv = inv.reshape(-1, 2); a, b = u // len(v), u % len(v); w = (f[a] / (f[a] - f[b]))[:, None]; X = v[a] * (1 - w) + v[b] * w
    nx = [[] for _ in u]; seen, out = np.zeros(len(u), bool), []
    for i, j in inv: nx[i].append(j); nx[j].append(i)
    for i in range(len(u)):
        if seen[i]: continue
        L = [i]; seen[i] = True
        while (q := [j for j in nx[L[-1]] if not seen[j]]): L.append(q[0]); seen[q[0]] = True
        if len(L) > 8 and L[0] in nx[L[-1]]: out.append(X[L])
    return out


def even(P, n, closed=False):
    """이은 선을 길이가 고른 n 칸으로"""
    P = np.concatenate([P, P[:1]]) if closed else P; k = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; t = np.linspace(0, k[-1], n + 1); return np.stack([np.interp(t, k, P[:, i]) for i in range(3)], 1)


def around(L, z, n):
    """팔을 도는 고리 L 을 바깥쪽 가운데(깊이 z)에서 시작해 앞 -> 안쪽 -> 뒤로 한 바퀴 n 칸"""
    x, y, d = px(L); q = np.roll(d, -1) - z; i = np.nonzero((d - z) * q <= 0)[0]; w = (d[i] - z) / (d[i] - z - q[i] + 1e-12); C = L[i] * (1 - w[:, None]) + np.roll(L, -1, 0)[i] * w[:, None]; o = C @ np.array([.75, .66, 0]); a, b = i[o.argmax()], i[o.argmin()]; A, B_ = C[o.argmax()], C[o.argmin()]
    m = len(L); f = np.concatenate([A[None], L[[(a + 1 + k) % m for k in range((b - a) % m)]], B_[None]]); g = np.concatenate([B_[None], L[[(b + 1 + k) % m for k in range((a - b) % m)]], A[None]])
    if px(f)[2].mean() > z: f, g = g[::-1], f[::-1]
    return np.concatenate([even(f, n // 2), even(g, n - n // 2)[1:-1]])


def taut(a, b): return 1 / np.maximum(np.linalg.norm(a - b, axis=1), 1e-3)      # 칸의 간격은 그대로 두고 줄만 곧게 펼 때의 당기는 힘


def level(v, t, a, b):
    """겉면 위에서 a 인 점은 0, b 인 점은 1, 그 사이는 고르게 변하는 값"""
    from scipy.sparse import coo_matrix, diags
    from scipy.sparse.linalg import spsolve
    i, j = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]).T; l = 1 / np.maximum(np.linalg.norm(v[i] - v[j], axis=1), 1e-3); W = coo_matrix((l, (i, j)), shape=(len(v),) * 2).tocsr(); W = W + W.T; L = diags(np.asarray(W.sum(1)).ravel()) - W
    f = np.nonzero(~a & ~b)[0]; u = b.astype(float); u[f] = spsolve(L[f][:, f].tocsc() + diags(np.full(len(f), 1e-9)), -(L[f][:, b] @ np.ones(int(b.sum())))); return u


def cast(f, O, D, r0, r1, n=48):
    """O 에서 D 방향으로 r0 부터 나가며 처음 만나는 겉면"""
    r = np.linspace(r0, r1, n); G = np.stack([f(O + D * k) for k in r]); k = np.argmax(G > 0, 0); assert (G.max(0) > 0).all() and (k > 0).all(), '겉면을 못 만남'; lo, hi = r[k - 1], r[k]
    for _ in range(20): m = (lo + hi) / 2; i = f(O + D * m[:, None]) < 0; lo, hi = np.where(i, m, lo), np.where(i, hi, m)
    return O + D * lo[:, None]


# ---------------------------------------------------------------- 몸통
def rims():
    """속옷 끝단의 두 줄 (바깥은 천 두께만큼 떠 있음): 진동둘레 64칸 (위에서 시작해 앞으로), 목둘레 반쪽 40칸 (뒤에서 앞으로). -> {이름: (살 쪽 줄, 천 쪽 줄)}"""
    lo, hi = B3(-118, 478, 912), B3(118, 342, 800); v, t = march(body.body_sdf, np.minimum(lo, hi), np.maximum(lo, hi), 1.25 * S); F = body.cloth_field(v)[0]; out = {'arm': [], 'neck': [], '겉면': (v, t)}
    for c in (0.0, BAND):
        for L in isoline(v, t, F - c):
            x, y, d = px(L); a = np.abs(x).max() < 45
            if a:
                i = np.argsort(x); L = L[x >= 0]; x, y, d = px(L); k = np.argsort(np.arctan2(x, d - 852)); L = np.concatenate([[L[k[0]] * [0, 1, 1]], L[k], [L[k[-1]] * [0, 1, 1]]]); p = even(L, TB + AT + TF)
            elif x.mean() > 0: p = around(L, 855, 2 * (AS + AT))
            else: continue
            for _ in range(3): q = p.copy(); r = np.roll(p, 1, 0) + np.roll(p, -1, 0); p = .5 * p + .25 * r if not a else np.concatenate([p[:1], .5 * p[1:-1] + .25 * r[1:-1], p[-1:]])      # 등위면의 잔 떨림을 고름
            p = settle(body.body_sdf, p, .01, 4); n = unit(grad(body.body_sdf, p, .005)); p = p + n * (LIFT * c / BAND); p[[0, -1], 0] *= 0 if a else 1; out['neck' if a else 'arm'].append(p)
    return out


def trunk(Q, R):
    """몸통의 오른쪽 반(x >= 0)을 지음. -> 점 번호: 진동둘레 고리(천 쪽), 목둘레 줄(천 쪽), 허리 줄, x = 0 에 놓인 점"""
    f = lambda p: body.body_sdf(p) - LIFT; f0 = lambda p: body.trunk_sdf(p) - LIFT; n = TB + AT + TF; j0, j1 = TB, TB + AT; r1, r2, r3 = TR, TR + AS, TR + AS + TY; X = np.zeros((r3 + 1, n + 1, 3)); on = np.ones(X.shape[:2], bool); on[r1 + 1:r2, j0 + 1:j1] = False
    A = R['arm'][1]; ring = [(r2, j0 + 8 + k) for k in range(8)] + [(r2 - k, j1) for k in range(AS)] + [(r1, j1 - k) for k in range(AT)] + [(r1 + k, j0) for k in range(AS)] + [(r2, j0 + k) for k in range(8)]; ri, rj = np.array(ring).T
    # 가장자리: 허리, 목둘레, 진동둘레
    a = np.linspace(0, np.pi, 241); o = B3(0 * a, 0 * a + 578.0, 0 * a + 851.0); w = cast(f0, o, np.stack([np.sin(a), 0 * a, -np.cos(a)], 1), .1, 1.2); X[0] = even(w, n); X[r3] = R['neck'][1]; X[ri, rj] = A
    lay = lambda a, b, k: a + (b - a) * np.linspace(0, 1, k + 1)[:, None]
    for j in (j0, j1): X[:r1 + 1, j] = lay(X[0, j], X[r1, j], r1); X[r2:, j] = lay(X[r2, j], X[r3, j], TY)
    for j in (0, n):                                         # 앞뒤 가운데
        y = np.interp(np.arange(r3 + 1), [0, r1, r2, r3], [578, 428, px(X[r3, j])[1] + 14, px(X[r3, j])[1]]); X[:, j] = cast(f0, B3(0 * y, y, 0 * y + 851), np.repeat([[0, 0, 1.0 if j else -1.0]], r3 + 1, 0), .05, 1.2); X[r3, j] = R['neck'][1][0 if j == 0 else -1]
    for i in range(r3 + 1):
        for a, b in ((0, j0), (j1, n)): X[i, a:b + 1] = lay(X[i, a], X[i, b], b - a) if i not in (0, r3) else X[i, a:b + 1]
    for j in range(j0 + 1, j1): X[:r1 + 1, j] = lay(X[0, j], X[r1, j], r1); X[r2:, j] = lay(X[r2, j], X[r3, j], TY)
    I = np.full(X.shape[:2], -1); I[on] = Q.new(X[on]); c = run('등', 0, TB) + run('진동끝', 1, AT) + run('가슴', 1, TF)
    Q.patch(I[:r1 + 1], run('허리', 0, TR), c, '천', 'plain'); Q.patch(I[r1:r2 + 1, :j0 + 1], run('진동', 0, AS), c[:j0 + 1], '천', 'plain'); Q.patch(I[r1:r2 + 1, j1:], run('진동', 0, AS), c[j1:], '천', 'plain'); Q.patch(I[r2:], run('어깨', 0, TY), c, '천', 'plain')
    fix = np.zeros(X.shape[:2], bool); fix[0] = fix[r3] = True; fix[ri, rj] = True; free, mid = I[on & ~fix], np.r_[I[:, 0], I[:, -1]]; Q.x[free] = settle(f0, Q.x[free], .02, 25); Q.relax(free, f0, 200, mid); Q.relax(free, f, 500, mid); return I[ri, rj], I[r3], I[0], mid


# ---------------------------------------------------------------- 팔
AR, SHO = lines('팔', 60, (0, 2, 4, 6, 8, 11, 14, 17, 20, 23, 27, 30, 33, 36, 39, 42, 45, 48, 51, 54, 57, 60), (0, 3, 6, 9, 13, 17, 22, 27, 32, 36, 40, 44, 48, 52, 56, 60), 10), 27                    # SHO: 여기까지는 어깨의 곡면을 따라가는 줄, 그 아래는 팔의 축에 수직인 줄
N = 2 * (AS + AT)                                            # 팔 둘레 칸 수 (64). 칸 번호 c: 0 바깥(손등), 16 앞(엄지 쪽), 32 안(손바닥), 48 뒤(새끼 쪽)


def ring_keys(a, b):
    """팔 둘레 칸 a..b 의 줄 이름 (진동둘레의 네 변에서 이어받음)"""
    def key(c): c %= N; return ('진동끝', 8 + c) if c <= 8 else ('진동', 24 - c) if c <= 24 else ('진동끝', 40 - c) if c <= 40 else ('진동', c - 40) if c <= 56 else ('진동끝', c - 56)
    return [key(c) for c in (range(a, b + 1) if b >= a else range(a, b - 1, -1))]


def loop_(ids): ids = np.asarray(ids); return np.concatenate([ids, ids[..., :1]], -1)      # 고리의 첫 칸을 끝에 이음


def arm(Q, A, B, shell_):
    """진동둘레 A(천 쪽 점 번호) -> 끝단 -> B(살 쪽 자리) -> 손목. -> 손목 고리의 점 번호, 손목에서의 틀 (점, 바깥, 앞)"""
    B_ = Q.new(B); Q.patch(np.stack([loop_(A), loop_(B_)]), run('끝단', 0, 1), ring_keys(0, N), '끝단', 'plain')
    u = np.linspace(0, 1, 400); w = 1 + .5 * np.exp(-((u - .17) / .15) ** 2) + .4 * smooth(.8, 1, u); k = np.r_[0, np.cumsum((w[1:] + w[:-1]) / 2)]; t = np.r_[np.zeros(SHO), np.interp(np.linspace(0, 1, AR - SHO + 1), k / k[-1], .40 + .60 * u)]      # 팔꿈치와 손목 둘레는 조금 촘촘히
    m0 = SHO; P, T, O, F = body.arm_frame(t, 1); a = np.arange(N) * 2 * np.pi / N; X = np.zeros((AR + 1, N, 3)); X[0] = B
    for i in range(m0, AR + 1): D = O[i] * np.cos(a)[:, None] + F[i] * np.sin(a)[:, None]; X[i] = cast(body.body_sdf, np.repeat(P[i][None], N, 0), D, .04, .34)
    v, tr = shell_; q = v - P[m0]; far = v[:, 0] > .2; k = far & (body.cloth_field(v)[0] < 0); h = level(v, tr, ~k, k & (q @ T[m0] > 0) & (v[:, 0] > .6))      # 어깨: 진동둘레에서 0, 팔 쪽 고리에서 1 인 고른 값의 등고선이 줄
    W = np.stack([B] + [around(max(isoline(v, tr, h - s), key=len), 855 + 10 * s, N) for s in np.linspace(0, 1, 91)[1:-1] ** 1.6] + [X[m0]])
    for c in range(N): X[:m0 + 1, c] = even(W[:, c], m0)      # 칸을 따라 길이가 고르게 (어깨 바깥은 길고 겨드랑이는 짧음)
    X[1:m0] = settle(body.body_sdf, X[1:m0].reshape(-1, 3), .01, 6).reshape(m0 - 1, N, 3)
    I = np.concatenate([B_[None], Q.new(X[1:])]); Q.patch(loop_(I), run('팔', 0, AR), ring_keys(0, N), '살'); Q.relax(I[1:m0 + 3].reshape(-1), body.body_sdf, 40, w=taut); return I[-1], (P[-1], O[-1], F[-1])


# ---------------------------------------------------------------- 갈래진 끝 (손가락, 발가락)
class Digit:
    """손가락·발가락 하나: 축 위의 점 K 와 반지름 R 을 따라가는 통. 이웃과 겹치는 옆면은 두 원이 만나는 골에서 납작하게 맞대므로, 서로 파고들지 않고 따로 굽힐 수 있음
    K [점, 3], R [점] (월드), up·side: 등 쪽과 옆 방향 (side 는 c 가 커지는 쪽), end: 끝을 둥글게 마무리할 반지름"""
    def __init__(self, K, R, up, side): self.K, self.R, self.up, self.side = np.asarray(K, float), np.asarray(R, float), up, side; self.q = np.r_[0, np.cumsum(np.linalg.norm(np.diff(self.K, axis=0), axis=1))]; self.e = unit(self.K[-1] - self.K[-2])

    def at(self, u):
        """u: 축을 따라간 자리 (마디 번호 + 소수). 마지막 점을 지나면 끝의 반구: 소수 부분 x 90도 -> 가운데, 반지름, 틀(축, 위, 옆)"""
        n = len(self.K) - 1; v = np.minimum(u, n); C = np.stack([np.interp(v, range(n + 1), self.K[:, i]) for i in range(3)], -1); r = np.interp(v, range(n + 1), self.R); a = np.radians(90) * np.maximum(u - n, 0); C = C + self.e * (np.sin(a) * self.R[-1] * .98)[..., None]; r = r * np.cos(a)
        g = np.stack([np.interp(np.clip(v + s, 0, n), range(n + 1), self.K[:, i]) for s in (-.22, .22) for i in range(3)], -1); t = unit(g[..., 3:] - g[..., :3]); up = unit(self.up - t * (t @ self.up)[..., None]); s = unit(self.side - t * (t @ self.side)[..., None] - up * (up @ self.side)[..., None]); return C, r, t, up, s

    def along(self, ax, w):
        """방향 ax 로 잰 높이 w 에서의 가운데와 반지름 (이웃과의 골을 잴 때)"""
        n = len(self.K) - 1; u = np.linspace(0, n + 1, 60 * (n + 1)); C, r, *_ = self.at(u); h = C @ ax; o = np.argsort(h); return np.stack([np.interp(w, h[o], C[o, i]) for i in range(3)], -1), np.where(w > h.max(), 0, np.interp(w, h[o], r[o]))

    def sdf(self, p):
        d = None
        for a, b, ra, rb in zip(self.K, self.K[1:], self.R, self.R[1:]): e = sd_capsule(p, a, b, ra, rb); d = e if d is None else np.minimum(d, e)
        return d


def cleft(a, b, ax, w, side):
    """이웃한 두 통 a(side 쪽), b 의 골: 높이 w 에서 골이 놓인 면까지 각각의 거리와, 골이 시작하는 반각 (라디안)"""
    ca, ra = a.along(ax, w); cb, rb = b.along(ax, w); g = np.maximum((ca - cb) @ side, 1e-6); mb = g / 2 + (rb ** 2 - ra ** 2) / (2 * g); ma = g - mb; ang = lambda m, r: np.arccos(np.clip(m / np.maximum(r, 1e-9), -1, 1)); on = (ra > 0) & (rb > 0); return np.where(on, ma, 9), np.where(on, ang(ma, ra), 0), np.where(on, mb, 9), np.where(on, ang(mb, rb), 0)


LEAST, CREVICE = np.radians(26), .10                         # 골이 없는 자리에서도 옆면 칸이 차지하는 반각, 맞댄 옆면 사이의 틈 (px)


def rings(D, k, us, ax, top, bot, gap):
    """갈래 k 의 고리들 [줄, 칸, 3]. D: 갈래들 (c 가 커지는 쪽이 0 번), top·bot: 등 쪽과 바닥 쪽 칸 수 (끝 갈래는 옆을 돌아 하나로 이어지므로 top 만), gap: 골 사이 칸 수.
    칸 차례: 등 -> side 쪽 옆 -> 바닥 -> 반대쪽 옆"""
    d = D[k]; C, r, t, up, s = d.at(us); w = C @ ax; far = np.full(len(us), 9.0); m0, b0, m1, b1 = far, 0 * far, far, 0 * far
    if k: _, _, m0, b0 = cleft(D[k - 1], d, ax, w, d.side)    # side 쪽 이웃
    if k < len(D) - 1: m1, b1, _, _ = cleft(d, D[k + 1], ax, w, d.side)
    b0, b1 = np.maximum(b0, LEAST), np.maximum(b1, LEAST); lin = lambda a, b, n: a[:, None] + (b - a)[:, None] * np.arange(n) / n; pi = np.pi
    if k == 0: A = [lin(pi - b1, -(pi - b1), top), lin(-(pi - b1), -(pi + b1), gap)]
    elif k == len(D) - 1: A = [lin(-b0, -(2 * pi - b0), top), lin(b0, -b0, gap)]
    else: A = [lin(pi - b1, b0, top), lin(b0, -b0, gap), lin(-b0, -(pi - b1), bot), lin(-(pi - b1), -(pi + b1), gap)]
    A = np.concatenate(A, 1); x = np.clip(r[:, None] * np.cos(A), -(m1 - CREVICE * SX / 2)[:, None], (m0 - CREVICE * SX / 2)[:, None]); y = r[:, None] * np.sin(A); return C[:, None] + s[:, None] * x[..., None] + up[:, None] * y[..., None]


def clefts(D, f, ax, side, up, o, back, n, X, CT):
    """갈래 사이의 골 바닥: 갈래가 없는 몸(f)의 앞 끝을 위에서 아래로 지나는 짧은 선 [n + 1 점] 들. 양 끝을 마지막 고리 X 의 제자리에 넣음. o: 앞 끝 근처의 점, back: 거기서 얼마나 안쪽에서 쏘아 찾을지"""
    V = []
    for k in range(len(D) - 1):
        cb, rb = D[k + 1].along(ax, o @ ax); _, _, m, _ = cleft(D[k], D[k + 1], ax, o @ ax, side); y = float(np.sqrt(max(rb ** 2 - m ** 2, (.25 * rb) ** 2))); c = cb + side * m; c = c + ax * (o @ ax - back - c @ ax)
        V.append(cast(f, c + up * np.linspace(y, -y, n + 1)[:, None], np.repeat(ax[None], n + 1, 0), 0, back * 2.5)); X[CT[0][k]], X[CT[1][k]] = V[-1][0], V[-1][-1]
    return V


def branch(Q, K, D, V, CT, key, us, ax, fam, names, low=None):
    """고리 K(점 번호)를 갈래들로 나눠 끝까지 지음. V: 갈래 사이 골, CT: 골이 놓인 칸 (등, 바닥), us: 갈래마다 고리 자리, fam: 줄 묶음 (틈, 뿌리, 마디). -> 겉면 위에서 펴 줄 점들"""
    n, N, free = len(D), len(K), []; Tc, Bc = CT; gp = len(V[0]) - 1; gap = [np.r_[K[Tc[k] % N], Q.new(V[k][1:-1]), K[Bc[k] % N]] for k in range(n - 1)]; gk = run(fam[0], 0, gp); c = lambda a, b: K[np.arange(a, b + 1) % N]; nr = max(i for i in KEEP[fam[1]]['web'])
    for k in range(n):
        if k == 0: ids, ks, top, bot = np.r_[c(Tc[0], Bc[0]), gap[0][::-1][1:-1]], key(Tc[0], Bc[0]) + gk[::-1][1:], Bc[0] - Tc[0], 0
        elif k == n - 1: b = Tc[-1] + N; ids, ks, top, bot = np.r_[c(Bc[-1], b), gap[-1][1:-1]], key(Bc[-1], b) + gk[1:], b - Bc[-1], 0
        else: ids, ks, top, bot = np.r_[c(Tc[k], Tc[k - 1]), gap[k - 1][1:-1], c(Bc[k - 1], Bc[k]), gap[k][::-1][1:-1]], key(Tc[k], Tc[k - 1]) + gk[1:-1] + key(Bc[k - 1], Bc[k]) + gk[::-1][1:], Tc[k - 1] - Tc[k], Bc[k] - Bc[k - 1]
        G = rings(D, k, us[k], ax, top, bot, gp)
        if low is not None: G[..., 1] = np.maximum(G[..., 1], low)      # 바닥에 닿는 자리는 납작하게
        x0 = Q.x[ids]; g = x0 + (G[0] - x0) * (np.arange(nr + 1) / nr)[:, None, None]; J = np.concatenate([ids[None], Q.new(g[1:]), Q.new(G[1:])]); Q.patch(loop_(J[:nr + 1]), run(fam[1], 0, nr), ks, names[k]); Q.patch(loop_(J[nr:]), run(fam[2], 0, len(G) - 1), ks, names[k]); Q.cap(J[-1], ks[:-1], names[k])
        flat = np.zeros(G.shape[1], bool); flat[np.arange(top, top + gp + 1) % len(flat)] = True      # 맞댄 옆면과 골은 그대로 두고 등과 바닥만 폄
        if bot: flat[np.arange(top + gp + bot, top + 2 * gp + bot + 1) % len(flat)] = True
        free.append(J[1:nr, ~flat].reshape(-1))
    return free


# ---------------------------------------------------------------- 손
HA, HB, HC = lines('손목', 6, 3, 2, 2), lines('엄지', 4, 2, 2, 1), lines('손바닥', 4, 2, 2, 2)      # 손목 -> 엄지가 갈라지는 자리 -> 손가락 뿌리
GP = lines('손가락 틈', 4, 2, 2, 2)
FA, FB = lines('손가락 뿌리', 4, 2, 2, 1), lines('손가락', 24, 12, (0, 3, 6, 9, 12, 15, 18, 21, 24), (0, 4, 8, 12, 17, 21, 24))
FU = np.interp(np.arange(25) / 2, range(13), [1.58, 1.80, 2.0, 2.25, 2.5, 2.75, 3.0, 3.28, 3.64, 4.0, 4.25, 4.49, 4.73])      # 손가락 고리의 자리: 마디 둘레와 끝이 촘촘
TA = lines('엄지마디', 22, 11, (0, 3, 6, 8, 11, 14, 17, 19, 22), (0, 4, 8, 12, 16, 19, 22))
CT = [8, 0, -8], [24, 32, 40]                                # 손가락 사이 골이 놓이는 칸 (손등, 손바닥): 검지-중지, 중지-약지, 약지-새끼
TH, PM = (11, 21), 43                                        # 엄지가 나오는 칸, 손금 그림이 덮는 칸의 끝 (21 부터)


def digits_hand():
    w, T, f, n, z = body.hand_frame(); h = SX * body.HAND_K; out = []
    for nm, (zz, ln, sp, r0, r1) in body.FINGERS.items():
        J = body.finger_joints(nm); tc = J[3] - unit(J[3] - J[2]) * r1 * h; s0 = w + (f * 11.0 * body.LONGH + n * .2 + z * zz * .97) * h; out.append(Digit([s0, J[0], J[1], J[2], tc], np.array([r0 * .92, r0 * 1.04, r0 * .5 + r1 * .5 + .10, r0 * .25 + r1 * .75 + .02, r1]) * h, n, z))
    return out


def hand(Q, W, end):
    """손목 고리 W(점 번호) -> 손바닥, 엄지, 손가락 넷. end: 손목에서의 팔의 틀 (점, 바깥, 앞)"""
    w, T, f, n, z = body.hand_frame(); h = SX * body.HAND_K; at = lambda a, b, c: w + (f * np.asarray(a)[..., None] + n * np.asarray(b)[..., None] + z * np.asarray(c)[..., None]) * h; D = digits_hand(); palm = lambda p: body.arm_sdf(p, False)
    tubes = lambda p: np.min([d.sdf(p) for d in D], 0); whole = lambda p: smin(body.arm_sdf(p), tubes(p), 1.3 * h); R = HA + HB + HC; X = np.zeros((R + 1, N, 3)); X[0] = Q.x[W]; phi = np.arange(N) * 2 * np.pi / N
    # 손바닥 고리: 팔의 축에 수직인 면에서 손의 축에 수직인 면으로 돌아감
    A0 = (end[0] - w) @ f / h; A = np.interp(np.arange(R + 1), [0, HA, HA + HB, R], [A0, 1.0, 14.5, 23.0])
    for k in range(1, R + 1):
        s = float(smooth(A0, 4, A[k])); c = at(A[k], .1, 0) * s + (end[0] + T * (A[k] - A0) * h) * (1 - s); u, v = unit(end[1] * (1 - s) + n * s), unit(end[2] * (1 - s) + z * s); X[k] = cast(palm, np.repeat(c[None], N, 0), unit(u * np.cos(phi)[:, None] * (1 - .5 * s) + v * np.sin(phi)[:, None]), .01, .5)
    V = clefts(D, palm, f, z, n, w + f * 25.5 * h, 8.5 * h, GP, X[R], CT)
    on = np.ones((R + 1, N), bool); on[HA + 1:HA + HB, TH[0] + 1:TH[1]] = False; I = np.full(on.shape, -1); I[0] = W; on[0] = False; I[on] = Q.new(X[on]); key = run('손목', 0, HA), run('엄지', 0, HB), run('손바닥', 0, HC); a, b = TH
    Q.patch(loop_(I[:HA + 1]), key[0], ring_keys(0, N), '살'); Q.patch(I[HA:HA + HB + 1, :a + 1], key[1], ring_keys(0, a), '살'); Q.patch(I[HA:HA + HB + 1, b:PM + 1], key[1], ring_keys(b, PM), '손바닥', 'palm'); Q.patch(loop_(I)[HA:HA + HB + 1, PM:], key[1], ring_keys(PM, N), '살')
    for u, v, g, t in ((0, b, '살', 'skin'), (b, PM, '손바닥', 'palm'), (PM, N, '살', 'skin')): Q.patch(loop_(I)[HA + HB:, u:v + 1], key[2], ring_keys(u, v), g, t)
    free = [I[1:R + 1].reshape(-1)]; fix = [I[R, c % N] for c in (*CT[0], *CT[1])]
    free += branch(Q, I[R], D, V, CT, ring_keys, [FU] * 4, f, ('손가락 틈', '손가락 뿌리', '손가락'), list(body.FINGERS))
    # 엄지
    e = np.r_[I[HA, a:b], I[HA:HA + HB, b], I[HA + HB, b:a:-1], I[HA + HB:HA:-1, a]]; ek = ring_keys(a, b) + run('엄지', 0, HB)[1:] + ring_keys(b, a)[1:] + run('엄지', HB, 0)[1:]; m = len(e); th = np.array([at(p[0] * body.LONGH, p[1], p[2]) for p in body.THUMB]); t0, t1 = unit(th[1] - th[0]), unit(th[2] - th[1]); psi = (np.arange(m) - (b - a) / 2) * 2 * np.pi / m; Y = np.zeros((TA + 1, m, 3)); Y[0] = Q.x[e]
    for k in range(8, TA + 1):
        s = min((k - 8) / 8, 1); t = unit(t0 + t1) if k == 8 else t1; u = unit(-f + t * (f @ t)); v = np.cross(t, u); v *= -np.sign(v @ n); d = u * np.cos(psi)[:, None] + v * np.sin(psi)[:, None]; c = th[1] + (th[2] - th[1]) * s
        if k <= 16: Y[k] = cast(body.arm_sdf, np.repeat(c[None], m, 0), d, .005, .2)
        else: q = np.radians([0, 15, 30, 44, 56, 66, 75][k - 16]); r = 3.7 * h; Y[k] = c + t * r * np.sin(q) + d * r * np.cos(q)
    for k in range(1, 8): Y[k] = Y[0] + (Y[8] - Y[0]) * k / 8
    J = np.concatenate([e[None], Q.new(Y[1:])]); Q.patch(loop_(J), run('엄지마디', 0, TA), ek, '살'); Q.cap(J[-1], ek[:-1], '살'); free.append(J[1:8].reshape(-1))
    free = np.setdiff1d(np.concatenate(free), fix); Q.x[free] = settle(whole, Q.x[free], .02, 12); Q.relax(free, whole, 260); return I


# ---------------------------------------------------------------- 다리와 발
LN = 60                                                      # 다리 둘레 칸 수. 칸 번호: 0 앞(정강이 -> 발등), 15 바깥, 30 뒤(종아리 -> 발꿈치 -> 발바닥), 45 안쪽
ZT, ZB, ZS, ZG = lines('발등', 6, 3, 2, 2), lines('발바닥', 4, 2, 2, 1), lines('새끼 쪽', 8, 4, (0, 3, 5, 8), (0, 3, 5, 8)), lines('엄지발 쪽', 22, (0, 2, 5, 7, 10, 12, 15, 17, 20, 22), (0, 3, 6, 9, 13, 16, 19, 22), (0, 3, 6, 9, 13, 16, 19, 22))
ZC = [15, 9, 3, -3], [23, 27, 31, 35]                        # 발가락 사이 골이 놓이는 칸 (발등, 발바닥): 새끼-넷째 … 둘째-엄지
LU, LM, LL, FT = lines('허벅지', 24, 8, 6, 4), lines('그늘', 1, 1, 1, 1), lines('종아리', 24, 8, 6, 4), lines('발', 24, 12, 8, 6); LG = LU + LM + LL      # 그늘: 치마 그늘이 끝나는 물결 (칸 하나의 폭이 번지는 폭)
ZR, ZF = lines('발가락 뿌리', 4, 2, 2, 1), lines('발가락', 12, (0, 3, 6, 8, 10, 12), 4, 3); lines('발가락 틈', 4, 2, 2, 2)


def leg_keys(a, b):
    def key(c):
        c %= LN; c = c - LN if c > 57 else c
        for lo, fam in ((-3, '발등'), (3, '발등'), (9, '발등'), (15, '새끼 쪽'), (23, '발바닥'), (27, '발바닥'), (31, '발바닥'), (35, '엄지발 쪽')):
            if c >= lo: r = (fam, c - lo)
        return r
    return [key(c) for c in (range(a, b + 1) if b >= a else range(a, b - 1, -1))]


def digits_foot():
    """발가락 다섯 (새끼부터): 마디가 살짝 솟고 끝이 동그람"""
    out = []
    for nm, (a0, d0), (a1, d1), r in body.TOES[::-1]:
        y1 = body.FOOT - r * .93; P = np.array([(a0, y1 - 4.6, d0), (a0 * .5 + a1 * .5, y1 - 3.0, d0 * .5 + d1 * .5 - .5), (a0 * .2 + a1 * .8, y1 - 1.0, d0 * .2 + d1 * .8), (a1, y1, d1)]); t = np.array([0, .22, .42, .60, .78, .92, 1.0]); C = curve(P, ts=t)
        out.append(Digit(B3(FX + C[:, 0], C[:, 1], C[:, 2]), np.interp(t, [0, .3, .6, .85, 1], [.98, .90, .90, .98, 1.0]) * r * SX, np.array([0, 1.0, 0]), np.array([1.0, 0, 0])))
    return out


def leg(Q):
    """왼다리 하나: 속바지 속에서 시작해 발가락까지. 위 끝은 막음"""
    f = body.leg_sdf; a = np.arange(LN) * 2 * np.pi / LN; sn, cs = np.sin(a)[:, None], np.cos(a)[:, None]; ex, ez = np.array([1.0, 0, 0]), np.array([0, 0, 1.0]); y0, y1 = 662.0, 884.0; ty, tv = body.T_LEG; ys = np.r_[np.linspace(y0, 773, LU + 1), np.linspace(776, y1, LL + 1)]
    wave = lambda p: 3.2 * np.sin((np.abs(p[:, 0]) / SX - FX) * .16 + p[:, 2] * 9); amp = np.r_[smooth(LU - 6, LU, np.arange(LU + 1)), smooth(6, 0, np.arange(LL + 1))]; X = []      # body.shade_field 와 같은 물결
    for y, k in zip(ys, amp):
        h = np.full(LN, y)
        for _ in range(4 if k > 0 else 1): p = cast(f, B3(np.interp(h, ty, tv[:, 3]), h, np.interp(h, ty, tv[:, 4])), ex * sn + ez * cs, .05, .6); h = y + k * wave(p)
        X.append(p)
    X = np.stack(X)
    # 발: 고리가 발목에서 부채꼴로 돌아 앞을 봄. 칸을 따라 길이가 고르게 다시 나눔
    P = np.array([(y1, float(np.interp(y1, ty, tv[:, 4]))), (907.0, 860.0), (916.5, 822.0)]); W = [X[-1]]
    for t in np.linspace(0, 1, 60)[1:]:
        c = P[0] * (1 - t) ** 2 + P[1] * 2 * t * (1 - t) + P[2] * t * t; g = (P[1] - P[0]) * (1 - t) + (P[2] - P[1]) * t; g = g / np.hypot(*g); v = np.array([0, -g[1], g[0]]); W.append(cast(f, np.repeat(B3(FX, c[0], c[1])[None], LN, 0), ex * sn + v * cs, .02, .6))      # g: 나아가는 방향 (아래, 뒤 +)
    W = np.stack(W); D = digits_foot(); front = lambda p: f(p); Y = np.stack([even(W[:, c], FT) for c in range(LN)], 1); V = clefts(D, front, ez, ex, np.array([0, 1.0, 0]), B3(FX, 918, 816), .16, 4, Y[-1], ZC)
    I = np.concatenate([Q.new(X), Q.new(Y[1:])]); J = I[:, np.arange(-3, LN - 2) % LN]; Q.patch(J[:LG + 1], run('허벅지', 0, LU) + run('종아리', 0, LL), leg_keys(-3, LN - 3), '살'); Q.patch(J[LG:], run('발', 0, FT), leg_keys(-3, LN - 3), '살'); Q.cap(I[0], leg_keys(0, LN - 1), '살')      # 고리를 잇는 자리는 늘 남는 칸에
    us = []
    for d in D:                                              # 발가락마다 발 앞 끝을 벗어나는 자리에서 고리가 시작
        q = np.linspace(0, 6, 121); C, *_ = d.at(q); o = np.argmax(front(C) > .012); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; us.append(np.r_[np.interp(np.linspace(np.interp(max(q[o], 1.6), q, l), l[-1], 7), l, q)[:-1], 6 + np.array([0, .20, .38, .54, .68, .79, .87])])
    low = float(B3(0, body.FOOT - .15, 0)[1]); free = [I[LG + 1:].reshape(-1)] + branch(Q, I[-1], D, V, ZC, leg_keys, us, ez, ('발가락 틈', '발가락 뿌리', '발가락'), [t[0] for t in body.TOES[::-1]], low)
    tubes = lambda p: np.min([d.sdf(p) for d in D], 0); whole = lambda p: np.maximum(smin(f(p), tubes(p), 1.4 * SX), low - p[:, 1]); free = np.setdiff1d(np.concatenate(free), [I[-1, c % LN] for c in (*ZC[0], *ZC[1])]); Q.x[free] = settle(whole, Q.x[free], .02, 12); tip = np.setdiff1d(free, I[LG:-9]); Q.relax(tip, whole, 160); Q.relax(free, whole, 40, w=taut); return I


# ---------------------------------------------------------------- 속바지 천
PH, PB, PR, PL = lines('속바지 둘레', 36, 18, 12, 9), lines('속바지 밑', 12, 6, 4, 3), lines('속바지 허리', 16, 8, (0, 3, 5, 8, 11, 13, 16), 4), lines('속바지 단', 6, 3, 2, 2)


def pants(Q, f, y0, y1, cx, cd):
    """부푼 천의 오른쪽 반: 허리 둘레 줄이 앞뒤 가운데에서 갈라져 다리 둘레 줄이 됨. f: 천 겉면까지의 거리, y0·y1: 허리와 다리 끝의 높이, cx·cd: 다리 가운데. -> 허리 고리, 다리 끝 고리, x = 0 에 놓인 점"""
    a = np.linspace(0, np.pi, 241); W = cast(f, B3(0 * a, 0 * a + y0, 0 * a + cd), np.stack([np.sin(a), 0 * a, -np.cos(a)], 1), .1, 1.4); L = PH + PB; t = (np.arange(L) - PH / 2) * 2 * np.pi / L; ring = lambda y: cast(f, np.repeat(B3(cx, y, cd)[None], L, 0), np.stack([np.cos(t), 0 * t, np.sin(t)], 1), .05, 1.4)      # 칸 번호: 0 뒤 가운데 … 바깥 … 36 앞 가운데 … 다리 사이
    top = even(W, PH); end = ring(y1); q = np.radians(np.linspace(48, 132, PB + 1)); G = cast(f, np.repeat(B3(0, 628, cd)[None], PB + 1, 0), np.stack([0 * q, -np.sin(q), np.cos(q)], 1), .05, 1.6); mid = np.zeros((L, 3)); o = B3(cx, 650, cd); g = end - end.mean(0); mid = o + g * 1.25
    mid[PH] = G[0]; mid[PH + 1:] = G[1:-1]; mid[0] = G[-1]; X = top + (mid[:PH + 1] - top) * (np.arange(PR + 1) / PR)[:, None, None]; Y = mid + (end - mid) * (np.arange(PL + 1) / PL)[:, None, None]
    I = Q.new(X); K = np.concatenate([np.r_[I[-1], Q.new(mid[PH + 1:])][None], Q.new(Y[1:])]); c = run('속바지 둘레', 0, PH); Q.patch(I, run('속바지 허리', 0, PR), c, '속바지', 'drawers'); Q.patch(loop_(K), run('속바지 단', 0, PL), c + run('속바지 밑', 1, PB), '속바지', 'drawers'); Q.cap(K[-1], c + run('속바지 밑', 1, PB)[:-1], '속바지', 'drawers')
    m = np.unique(np.r_[I[:, 0], I[:, -1], K[0, PH:]]); free = np.setdiff1d(np.r_[I[1:].reshape(-1), K[:-1].reshape(-1)], []); Q.x[free] = settle(f, Q.x[free], .02, 25); Q.relax(free, f, 400, m); return I[0], K[-1], m


# ---------------------------------------------------------------- 합치기
LI = lines('안감', 2, 2, 2, 1)
SKIN, SHIRT, EDGE, LINER = '살', '천', '끝단', '안감'


def build(f, *cloth):
    """몸 전체 (정밀한 칸). f, cloth: 속바지 천까지의 거리와 pants 에 넘길 치수"""
    Q, R = Quilt(), rims(); A, C, W, mid = trunk(Q, R); w, fr = arm(Q, A, R['arm'][0], R['겉면']); hand(Q, w, fr); col = run('등', 0, TB) + run('진동끝', 1, AT) + run('가슴', 1, TF); whole = col + col[1:-1][::-1]
    # 목둘레: 끝단을 지나 안쪽을 얕게 파인 안감으로 막음 (목은 얼굴 메시가 목둘레 속까지 이어서 가짐)
    p = R['neck'][0]; e = Q.new(p); c = p.mean(0) * [0, 1, 1]; L = np.stack([e] + [Q.new(c + (p - c) * [k, h, k] - [0, dy * S, 0]) for k, h, dy in ((.90, .8, 3.4), (.60, .55, 7.6))]); Q.patch(np.stack([C, e]), run('끝단', 0, 1), col, EDGE, 'plain'); Q.patch(L, run('안감', 0, LI), col, LINER, 'plain')
    m = Q.mirror(np.r_[mid, L[:, 0], L[:, -1]]); full = lambda r: np.r_[r, m[r[1:-1]][::-1]]; Q.cap(full(L[-1]), whole, LINER, 'plain'); Q.cap(full(W), whole, SHIRT, 'plain')
    o = Quilt(); leg(o); o.mirror([]); Q.join(o)
    o = Quilt(); w, _, mid = pants(o, f, *cloth); m = o.mirror(mid, ' 오른쪽'); k = run('속바지 둘레', 0, PH); o.cap(full(w), k + k[1:-1][::-1], '속바지', 'drawers'); Q.join(o)
    return dress(hollow(Q.mesh('body')))


def hollow(m, deep=3.5):
    """옷 속에 묻히는 겨드랑이 골을 deep px 깊게 함. 팔을 크게 들거나 앞으로 뻗어도 살갗이 속감(outfit.gusset)을 비집고 나오지 않음"""
    x, y, d = px(m.v); q = np.sqrt(((np.abs(x) - 69) / 14) ** 2 + ((y - 424) / 26) ** 2 + ((d - 858) / 30) ** 2); m.v = m.v - normals(m) * (smooth(1.25, .5, q) * deep * SX)[:, None]; return m


def dress(m):
    """색, 외곽선 굵기, 그림 자리"""
    v, g = m.v, m.g; n = len(v); on = lambda *k: np.isin(g, k); a = np.stack([np.abs(v[:, 0]), v[:, 1], v[:, 2]], 1); m.col = np.repeat(rgb('#ffffff')[None], n, 0); m.line = np.where(on(LINER), 0.0, 1.0); m.uv = np.zeros((n, 2))
    for k, c in ((SHIRT, '#f6f3fa'), (EDGE, '#b9b3cb'), (LINER, '#c9c3d9')): m.col[on(k)] = rgb(c)
    toes = [t[0] for t in body.TOES[::-1]]; k = on(SKIN, '손바닥', *body.FINGERS, *toes); m.col[k] = body.skin_col(v[k])
    for D, names, lo, hi, amt in ((digits_hand(), list(body.FINGERS), .80, 1.08, .42), (digits_foot(), toes, .62, 1.3, .62)):      # 손끝과 발끝의 혈색
        for i, (d, nm) in enumerate(zip(D, names)):
            k = np.nonzero(on(nm))[0]; u = np.linspace(0, len(d.K), 40 * len(d.K)); x, *_ = d.at(u); j = np.linalg.norm(a[k][:, None] - x[None], axis=2).argmin(1); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(x, axis=0), axis=1))] / d.q[-1]; t = (amt * smooth(lo, hi, l[j]))[:, None]; m.col[k] = m.col[k] * (1 - t) + body.BLUSH * t
            if amt < .5: m.uv[k, 0] = (i + 1) / 16           # 손가락 번호: 뼈 무게를 매길 때 씀 (rig.fingers)
    x, y, d = px(v); k = on('속바지', '속바지 오른쪽'); r = on('속바지 오른쪽'); u = np.arctan2(np.abs(x), body.PANT[2] - d) / (2 * np.pi); m.uv[k] = np.stack([np.where(r, .5 - u, .5 + u), (y - body.PANT[0]) / (body.PANT[1] - body.PANT[0])], 1)[k]      # 앞 가운데가 .5, 뒤 가운데에서 그림이 갈라짐
    w, T, f, nn, z = body.hand_frame(); q = (a - w) / (SX * body.HAND_K); P = body.PALM; k = on('손바닥'); m.uv[k] = np.clip(np.stack([(q @ z - P[2]) / (P[3] - P[2]), (q @ f / body.LONGH - P[0]) / (P[1] - P[0])], 1), 0, 1)[k]; return m


def nails():
    """손발톱: 살 위에 얇게 얹은 타원판"""
    out = []
    for s, k in ((1, 'L'), (-1, 'R')):
        F = lambda p: p * np.array([s, 1, 1.0])
        for i, d in enumerate(digits_hand()): c, r, t, up, _ = d.at(4.0); fw = unit(d.e * .985 - up * .17); u = unit(up - fw * (up @ fw)); m = body.nail(c + u * r * .86 + fw * r * .06, np.cross(u, fw), fw, u, r, F, 'nail_' + k, hl=.80, hw=.62, tk=.17, col='#fbdad3', line=0.0); m.uv = np.tile([[(i + 1) / 16, 0.0]], (len(m.v), 1)); out.append(m)
        for d in digits_foot(): c, r, *_ = d.at(6.0); f = unit(d.e * [1, 0, 1]); up = unit(np.array([0, .80, 0]) + f * .60); fw = unit(f - up * (f @ up)); out.append(body.nail(c + up * r * .84 + fw * r * .10, np.cross(up, fw), fw, up, r, F, 'nail_' + k))
    return out
