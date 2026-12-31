"""모델링 기본 도구: 곡선, 격자 면, 두께 주기, 머리카락 다발, SDF 메시, 음영(AO), GLB 저장"""
import here                                                   # 저장소 맨 위에서 실행하는지 확인하고 build/ 를 만듦
import os

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

# ---------------------------------------------------------------- 좌표계
# 머리: 원본 삼면도 픽셀 1:1 (100px = 1). 몸: 원본 비례를 유지한 채 통째로 줄여 2.5등신
CX, NECK_D = 347.5, 845.0
HAIR_TOP = 104.0                      # 머리카락 정수리(정면 기준, 머리띠 아래)
CHIN = 336.0
SOLE = 945.0
HEADS = float(os.environ.get('HEADS', (945.0 - 104.0) / (336.0 - 104.0)))      # 등신: 원본 그대로 (약 3.6)
WIDE = float(os.environ.get('WIDE', 1.0))        # 몸 가로/세로 배율 비
HEAD_H = (CHIN - HAIR_TOP) / 100
CH = (HEADS - 1) * HEAD_H             # 턱 높이
KY = CH / ((SOLE - CHIN) / 100)       # 몸 세로 배율
KX = KZ = KY * WIDE                   # 넨드로이드 돌 공식 치수(가슴둘레/머리 높이)에 맞춘 폭
LONG = KY / 0.5714                    # 턱 아래로 내려오는 머리카락 길이 배율
EYE_Y, EYE_D, EYE_REF = 250.0, 30.0, 0.6   # 원본 그림의 시점: 눈높이(px), 거리, 1:1 로 보이는 깊이. 아래쪽일수록 위에서 내려다본 모양으로 그려져 있음


def H(px, py, d):
    """머리 좌표: 정면 px, 세로 py, 측면 px(d) -> 3D"""
    px, py, d = np.broadcast_arrays(np.asarray(px, float), np.asarray(py, float), np.asarray(d, float))
    return np.stack([(px - CX) / 100, CH + (CHIN - py) / 100, (NECK_D - d) / 100], -1)


def B(px, py, d):
    """몸 좌표"""
    px, py, d = np.broadcast_arrays(np.asarray(px, float), np.asarray(py, float), np.asarray(d, float))
    return np.stack([(px - CX) * KX / 100, (SOLE - py) * KY / 100, (NECK_D - d) * KZ / 100], -1)


DETAIL = float(os.environ.get('DETAIL', 1.0))   # 면 촘촘함 (움직이는 모델용 경량판은 0.5 안팎)


def res(n, lo=3, q=1.0):
    """세밀도를 반영한 칸 수"""
    lo = lo if DETAIL >= .45 else max(3, int(round(lo * .78)))
    return n if DETAIL >= 1 else max(lo, int(round(n * DETAIL * q)))


# ---------------------------------------------------------------- 보간
def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def prof(pts, kind='pchip'):
    """[(x, y), ...] -> 부드러운 1차원 함수 (범위 밖은 끝값)"""
    p = np.array([list(q) for q in pts], float)
    p = p[np.argsort(p[:, 0], kind='stable')]
    f = PchipInterpolator(p[:, 0], p[:, 1:]) if kind == 'pchip' else CubicSpline(p[:, 0], p[:, 1:])
    lo, hi, one = p[0, 0], p[-1, 0], p.shape[1] == 2

    def g(x):
        r = f(np.clip(x, lo, hi))
        return r[..., 0] if one else r
    g.spline = f; return g


def curve(points, n=None, ts=None, even=True):
    """점들을 지나는 매끄러운 곡선. even=True 면 길이 균등 간격"""
    p = np.asarray(points, float)
    d = np.sqrt(np.linalg.norm(np.diff(p, axis=0), axis=1))   # centripetal
    k = np.concatenate([[0], np.cumsum(np.maximum(d, 1e-6))])
    f = CubicSpline(k, p, bc_type='natural') if len(p) > 2 else (lambda t: p[0] + (p[1] - p[0]) * (np.asarray(t) / k[-1])[..., None])
    if not even:
        t = np.linspace(0, 1, n) if ts is None else np.asarray(ts)
        return f(t * k[-1])
    tt = np.linspace(0, k[-1], 1200)
    q = f(tt)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    want = (np.linspace(0, 1, n) if ts is None else np.asarray(ts)) * s[-1]
    return f(np.interp(want, s, tt))


def unit(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


# ---------------------------------------------------------------- 메시
BACK = [0, 3, 2, 1]                                          # 사각형 뒤집기: 나누는 대각선은 그대로 (얇은 판의 앞뒤가 서로 뚫지 않게)


class Mesh:
    def __init__(self, v, quads=None, tris=None, uv=None, col=None, mat=None, name=None, nrm=None, morph=None, line=None):
        self.v = np.asarray(v, float).reshape(-1, 3)
        self.q = np.asarray(quads if quads is not None else np.zeros((0, 4)), np.int64).reshape(-1, 4)
        self.t = np.asarray(tris if tris is not None else np.zeros((0, 3)), np.int64).reshape(-1, 3)
        self.uv = None if uv is None else np.asarray(uv, float).reshape(-1, 2)
        self.col = None if col is None else np.broadcast_to(np.asarray(col, float), (len(self.v), 3)).copy()
        self.mat, self.name, self.nrm = mat, name, nrm
        self.morph = morph or {}
        self.line = None if line is None else np.broadcast_to(np.asarray(line, float), (len(self.v),)).copy()
        self.ao = None

    def copy(self):
        m = Mesh(self.v.copy(), self.q.copy(), self.t.copy(), None if self.uv is None else self.uv.copy(), self.col,
                 self.mat, self.name, None if self.nrm is None else self.nrm.copy(), {k: d.copy() for k, d in self.morph.items()}, self.line)
        m.ao = None if self.ao is None else self.ao.copy()
        for k in ('tm', 'mats', 'sway', 'ao2', 'ao3', 'neck', 'lat', 'grid', 'asis', 'quilt'):
            if getattr(self, k, None) is not None:
                setattr(m, k, getattr(self, k))
        return m

    def tri(self):
        q = self.q
        a = np.stack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]], 1).reshape(-1, 3) if len(q) else np.zeros((0, 3), np.int64)
        return np.concatenate([a, self.t])

    def flip(self):
        self.q, self.t = self.q[:, BACK], self.t[:, ::-1]
        if self.nrm is not None:
            self.nrm = -self.nrm
        return self

    def moved(self, fn):
        m = self.copy()
        base = m.v
        m.v = fn(base)
        m.morph = {k: fn(base + d) - m.v for k, d in m.morph.items()}
        m.nrm = None
        return m

    def mirror(self):
        m = self.copy()
        s = np.array([-1.0, 1, 1])
        m.v = m.v * s
        m.morph = {k: d * s for k, d in m.morph.items()}
        if m.nrm is not None:
            m.nrm = m.nrm * s
        m.q, m.t = m.q[:, BACK], m.t[:, ::-1]
        if getattr(m, 'lat', None): m.lat = [dict(L, flip=not L['flip']) for L in m.lat]
        return m


def merge(ms, **kw):
    ms = [m for m in ms if m is not None and len(m.v)]
    v, q, t, uv, col, nrm, line, n = [], [], [], [], [], [], [], 0
    names = sorted({k for m in ms for k in m.morph})
    morph = {k: [] for k in names}
    for m in ms:
        v.append(m.v); q.append(m.q + n); t.append(m.t + n); n += len(m.v)
        uv.append(m.uv if m.uv is not None else np.zeros((len(m.v), 2)))
        col.append(m.col if m.col is not None else np.ones((len(m.v), 3)))
        line.append(m.line if m.line is not None else np.ones(len(m.v)))
        nrm.append(m.nrm if m.nrm is not None else normals(m))
        for k in names:
            morph[k].append(m.morph.get(k, np.zeros_like(m.v)))
    out = Mesh(np.concatenate(v), np.concatenate(q), np.concatenate(t),
               np.concatenate(uv) if any(m.uv is not None for m in ms) else None,
               np.concatenate(col) if any(m.col is not None for m in ms) else None,
               mat=ms[0].mat, name=ms[0].name, nrm=np.concatenate(nrm),
               morph={k: np.concatenate(x) for k, x in morph.items()},
               line=np.concatenate(line) if any(m.line is not None for m in ms) else None)
    for k, x in kw.items():
        setattr(out, k, x)
    return out


def normals(m, crease=None):
    """같은 자리 꼭짓점(UV 이음매)을 합쳐 계산하는 매끄러운 법선"""
    key = np.round(m.v * 20000).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    f = m.tri()
    a, b, c = m.v[f[:, 0]], m.v[f[:, 1]], m.v[f[:, 2]]
    fn = np.cross(b - a, c - a)
    acc = np.zeros((inv.max() + 1, 3))
    fu = unit(fn)
    for i, (p, q, r) in enumerate(((a, b, c), (b, c, a), (c, a, b))):
        ang = np.arccos(np.clip((unit(q - p) * unit(r - p)).sum(1), -1, 1))
        np.add.at(acc, inv[f[:, i]], fu * ang[:, None])
    return unit(acc[inv])


def grid(P, closed_u=False, closed_v=False, uv=None, **kw):
    """P[v, u, 3] -> 사각형 격자 면. u 오른쪽·v 위쪽일 때 앞면이 +Z"""
    P = np.asarray(P, float)
    nv, nu = P.shape[:2]
    idx = np.arange(nv * nu).reshape(nv, nu)
    a = np.concatenate([idx, idx[:, :1]], 1) if closed_u else idx
    a = np.concatenate([a, a[:1]], 0) if closed_v else a
    q = np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, 1:], a[1:, :-1]], -1).reshape(-1, 4)
    if uv is None:
        U, V = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv))
        uv = np.stack([U, V], -1)
    m = Mesh(P.reshape(-1, 3), q, uv=np.asarray(uv).reshape(-1, 2), **kw); m.grid = None if closed_u or closed_v else (1, nv, nu); return m      # grid: 격자 크기 (겹, 줄, 칸). lattice.of 가 씀


def seam(P):
    """닫힌 단면의 첫 열을 끝에 복제 (UV 이음매용)"""
    return np.concatenate([P, P[:, :1]], 1)


def volume(m):
    t = m.tri()
    return np.einsum('ij,ij->i', m.v[t[:, 0]], np.cross(m.v[t[:, 1]], m.v[t[:, 2]])).sum() / 6


def orient(m):
    c = m.v.mean(0)
    k = m.copy(); k.v = m.v - c
    return m.flip() if volume(k) < 0 else m


def outward(m, c):
    """c 에서 바깥을 보도록 면 방향 정렬"""
    n = normals(m)
    return m.flip() if (n * (m.v - np.asarray(c, float))).sum() < 0 else m


def boundary_edges(faces_q, faces_t):
    e = []
    if len(faces_q):
        e += [faces_q[:, [i, (i + 1) % 4]] for i in range(4)]
    if len(faces_t):
        e += [faces_t[:, [i, (i + 1) % 3]] for i in range(3)]
    e = np.concatenate(e)
    s = np.sort(e, 1)
    _, first, cnt = np.unique(s, axis=0, return_index=True, return_counts=True)
    return e[first[cnt == 1]]


def solidify(m, thick, bias=0.0, inner_col=None):
    """얇은 면에 두께를 준다. 바깥면은 그대로(bias 0), 안쪽 면을 새로 만들고 가장자리를 잇는다"""
    n = normals(m) if m.nrm is None else m.nrm
    th = np.broadcast_to(np.asarray(thick, float), (len(m.v),))[:, None]
    out, inn = m.v + n * th * bias, m.v - n * th * (1 - bias)
    k = len(m.v)
    e = boundary_edges(m.q, m.t)
    key = np.round(m.v * 20000).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    we = np.sort(inv[e], 1)                                  # UV 이음매(같은 자리 변)는 막지 않음
    _, ii, cc = np.unique(we, axis=0, return_inverse=True, return_counts=True)
    e = e[cc[ii.reshape(-1)] == 1]
    rim = np.stack([e[:, 1], e[:, 0], e[:, 0] + k, e[:, 1] + k], 1)
    col = m.col
    if inner_col is not None or col is not None:
        base = col if col is not None else np.ones((k, 3))
        ic = np.broadcast_to(np.asarray(inner_col, float), (k, 3)) if inner_col is not None else base
        col = np.concatenate([base, ic])
    r = Mesh(np.concatenate([out, inn]), np.concatenate([m.q, m.q[:, BACK] + k, rim]), np.concatenate([m.t, m.t[:, ::-1] + k]),
             None if m.uv is None else np.concatenate([m.uv, m.uv]), col, m.mat, m.name,
             line=None if m.line is None else np.concatenate([m.line, m.line]))
    r.morph = {x: np.concatenate([d, d]) for x, d in m.morph.items()}
    if getattr(m, 'grid', None) and m.grid[0] == 1 and len(m.v) == m.grid[1] * m.grid[2]: r.grid = (2, *m.grid[1:])
    return r


def shell(Po, Pi, uv=None, line=None, **kw):
    """바깥면과 안쪽면 격자를 가장자리로 이어 닫힌 판으로"""
    Po, Pi = np.asarray(Po, float), np.asarray(Pi, float)
    nv, nu = Po.shape[:2]
    m = grid(Po, uv=uv, **kw)
    k = nv * nu
    I = np.arange(k).reshape(nv, nu)
    loop = np.concatenate([I[0, :], I[1:, -1], I[-1, -2::-1], I[-2:0:-1, 0]])
    a, b = loop, np.roll(loop, -1)
    r = Mesh(np.concatenate([m.v, Pi.reshape(-1, 3)]), np.concatenate([m.q, m.q[:, BACK] + k, np.stack([b, a, a + k, b + k], 1)]),
                uv=np.concatenate([m.uv, m.uv]), col=None if m.col is None else np.concatenate([m.col, m.col]), mat=m.mat, name=m.name,
                line=None if line is None else np.concatenate([np.ravel(line), np.ravel(line)]))
    r.grid = (2, nv, nu); return r


def join(ms, name):
    """여러 닫힌 조각을 한 오브젝트로 묶음 (표정 변형 유지, 재질은 면마다)"""
    mats = list(dict.fromkeys(m.mat for m in ms))
    tm = np.concatenate([np.full(len(m.tri()), mats.index(m.mat)) for m in ms])
    ms = [m.copy() for m in ms]
    for m in ms:
        m.t, m.q = m.tri(), np.zeros((0, 4), np.int64)
    r = merge(ms, name=name, mat=mats[0])
    r.tm, r.mats = tm, mats
    return r


# ---------------------------------------------------------------- 다발·끈
def section(n=12, front=1.0, back=0.45, pow_=1.0):
    """단면: (폭 방향 -1..1, 두께 방향). 앞쪽이 볼록하고 뒤쪽은 납작"""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c, s = np.cos(a), np.sin(a)
    return np.stack([-c, np.where(s > 0, np.abs(s) ** pow_ * front, -np.abs(s) ** pow_ * back)], 1)


def strand(path, width, thick, out, n=44, sec=None, twist=None, uv_fn=None, cap=True, ease=1.0, **kw):
    """곡선을 따라가는 납작한 다발. width/thick: t->반폭/두께, out: 바깥 방향(점마다 또는 하나)"""
    sec = section() if sec is None else sec
    ts = 1 - (1 - np.linspace(0, 1, n)) ** ease               # ease > 1: 끝쪽을 더 촘촘히
    P = curve(path, ts=ts)
    T = unit(np.gradient(P, axis=0))
    O = np.asarray(out(ts, P) if callable(out) else np.broadcast_to(out, P.shape), float)
    N = unit(O - (O * T).sum(1, keepdims=True) * T)
    S = np.cross(T, N)                                       # 폭 방향
    if twist is not None:
        w = np.asarray(twist(ts))[:, None]
        N, S = N * np.cos(w) + S * np.sin(w), S * np.cos(w) - N * np.sin(w)
    wd, th = np.asarray(width(ts), float), np.asarray(thick(ts), float)
    # 급히 휘는 안쪽은 폭을 곡률 반지름보다 좁게 (접힘 방지)
    ds = np.maximum(np.linalg.norm(np.gradient(P, axis=0), axis=1), 1e-9)
    ks = ((np.gradient(T, axis=0) / ds[:, None]) * S).sum(1)
    side = np.sign(sec[None, :, 0]) == np.sign(ks)[:, None]
    wi = np.minimum(wd, .80 / np.maximum(np.abs(ks), 1e-6))
    for _ in range(4):
        wi = np.minimum(wd, np.convolve(np.pad(wi, 1, mode='edge'), [.25, .5, .25], 'valid'))
    W_ = np.where(side, wi[:, None], wd[:, None])
    R = P[:, None] + S[:, None] * (sec[None, :, 0:1] * W_[..., None]) + N[:, None] * (sec[None, :, 1:2] * th[:, None, None])
    m = grid(seam(R)[:, ::-1], **kw)
    if cap:
        k = R.shape[1]
        base = len(m.v)
        ends = []
        for row, rev in ((0, False), (n - 1, True)):
            ids = np.arange(k + 1) + row * (k + 1)
            c = len(m.v)
            m.v = np.vstack([m.v, P[row][None]])
            m.uv = np.vstack([m.uv, [[0.5, row / (n - 1)]]])
            tr = np.stack([ids[:-1], ids[1:], np.full(k, c)], 1)
            ends.append(tr if rev else tr[:, ::-1])
        m.t = np.concatenate([m.t] + ends)
        if m.line is not None and len(m.line) != len(m.v):
            m.line = np.concatenate([m.line, np.ones(len(m.v) - len(m.line))])
        if m.col is not None and len(m.col) != len(m.v):
            m.col = np.concatenate([m.col, np.repeat(m.col[-1:], len(m.v) - len(m.col), 0)])
        orient(m)
    if uv_fn is not None:
        m.uv = uv_fn(m.v)
    return m


def clump(surf, left, right, thick, n=36, nu=11, lift=0.0, back=0.35, pow_=0.75, uv_fn=None, **kw):
    """면 위에 붙는 머리카락 다발. left/right: 매개변수 공간의 왼쪽·오른쪽 가장자리 선(뿌리->끝)
    surf(a, b) -> (점, 바깥 법선). thick(t): 가운데 볼록 두께"""
    ts = np.linspace(0, 1, n)
    Lc, Rc = curve(left, n), curve(right, n)
    a = np.linspace(0, np.pi, nu)
    w = (1 - np.cos(a)) / 2
    A = Lc[:, None] * (1 - w[None, :, None]) + Rc[:, None] * w[None, :, None]
    P, N = surf(A[..., 0], A[..., 1])
    th = np.asarray(thick(ts), float)[:, None, None]
    lf = np.asarray(lift(ts) if callable(lift) else np.full(n, lift), float)[:, None, None]
    h = (np.sin(a) ** pow_)[None, :, None]
    F = P + N * (lf + th * h)
    K = P + N * (lf - th * back * h)
    ring = np.concatenate([F, K[:, -2:0:-1]], 1)             # 앞면 -> 뒷면으로 한 바퀴
    m = grid(seam(ring), **kw)
    # 방향 확인: 앞면 법선이 바깥을 향하도록
    nn = normals(m)[: n * (2 * nu - 1)].reshape(n, 2 * nu - 1, 3)
    if (nn[n // 3, nu // 2] * N[n // 3, nu // 2]).sum() < 0:
        m.flip()
    if uv_fn is not None:
        m.uv = uv_fn(m.v)
    return m


def tube(path, radius, n=24, k=10, up=(0, 0, 1), **kw):
    a = np.linspace(0, 2 * np.pi, k, endpoint=False)
    sec = np.stack([-np.cos(a), np.sin(a)], 1)
    r = radius if callable(radius) else (lambda t: np.full(len(t), radius))
    return strand(path, r, r, np.asarray(up, float), n=n, sec=sec, **kw)


def loft(rows, nu=48, power=2.0, start=0.0, close=False, **kw):
    """세로로 쌓는 타원 단면. rows: [y, 반폭x, 앞깊이z, 뒤깊이z, 중심x, 중심z(, 지수)]"""
    rows = np.asarray(rows, float)
    a = np.linspace(0, 2 * np.pi, nu, endpoint=False) + start
    s, c = np.sin(a), np.cos(a)
    P = []
    for r in rows:
        p = r[6] if len(r) > 6 else power
        x = np.sign(s) * np.abs(s) ** (2 / p) * r[1]
        z = np.where(c > 0, np.abs(c) ** (2 / p) * r[2], -np.abs(c) ** (2 / p) * r[3])
        P.append(np.stack([x + r[4], np.full(nu, r[0]), z + r[5]], -1))
    return grid(seam(np.array(P)), **kw)


def ellipsoid(c, r, nu=24, nv=14, rot=None, **kw):
    v = np.linspace(-np.pi / 2, np.pi / 2, nv)
    u = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    P = np.stack([np.cos(v)[:, None] * np.sin(u), np.repeat(np.sin(v)[:, None], nu, 1), np.cos(v)[:, None] * np.cos(u)], -1) * np.asarray(r, float)
    if rot is not None:
        P = P @ np.asarray(rot).T
    return grid(seam(P + np.asarray(c, float)), **kw)


# ---------------------------------------------------------------- SDF
def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def sd_capsule(p, a, b, r1, r2):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ba = b - a
    pa = p - a
    t = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    return np.linalg.norm(pa - t[..., None] * ba, axis=-1) - (r1 + (r2 - r1) * t)


def sd_ellipsoid(p, c, r):
    q = p - np.asarray(c, float)
    r = np.asarray(r, float)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def sd_box(p, c, half, r):
    q = np.abs(p - np.asarray(c, float)) - (np.asarray(half, float) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r


def sdf_mesh(f, lo, hi, cell, target=None, **kw):
    """음함수 -> 매끄러운 메시. target: 줄일 삼각형 수"""
    from skimage.measure import marching_cubes
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    n = np.ceil((hi - lo) / cell).astype(int) + 1
    ax = [lo[i] + np.arange(n[i]) * cell for i in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1)
    val = f(G.reshape(-1, 3)).reshape(n)
    v, fc, _, _ = marching_cubes(val, 0.0, spacing=(cell,) * 3, gradient_direction='ascent')
    v = v + lo
    if target and len(fc) > target:
        v, fc = decimate(v, fc, target)
    e = cell * 0.5

    def gradf(x):
        return np.stack([f(x + d) - f(x - d) for d in np.eye(3) * e], -1) / (2 * e)
    for _ in range(3):
        g = gradf(v)
        v = v - g * (f(v) / np.maximum((g * g).sum(-1), 1e-6))[:, None]
    m = Mesh(v, None, fc, **kw)
    m.nrm = unit(gradf(v))
    a, b, c = v[fc[:, 0]], v[fc[:, 1]], v[fc[:, 2]]
    if (np.cross(b - a, c - a) * m.nrm[fc[:, 0]]).sum() < 0:
        m.t = m.t[:, ::-1]
    return m


def decimate(v, f, target):
    import bpy
    me = bpy.data.meshes.new('d')
    me.from_pydata(v.tolist(), [], f.tolist())
    o = bpy.data.objects.new('d', me)
    bpy.context.scene.collection.objects.link(o)
    md = o.modifiers.new('d', 'DECIMATE')
    md.ratio = target / len(f)
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg).to_mesh()
    e.calc_loop_triangles()
    vv = np.array([x.co[:] for x in e.vertices])
    ff = np.array([x.vertices[:] for x in e.loop_triangles])
    bpy.data.objects.remove(o)
    return vv, ff


# ---------------------------------------------------------------- 색
def rgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255


def lin(c):
    c = rgb(c) if isinstance(c, str) else np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def ramp(x, stops):
    """x 값에 따른 색 (sRGB). stops: [(x, '#hex'), ...]"""
    s = sorted(stops)
    xs = np.array([a for a, _ in s])
    cs = np.array([rgb(b) for _, b in s])
    return np.stack([np.interp(x, xs, cs[:, i]) for i in range(3)], -1)
