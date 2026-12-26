"""격자 조각: 반듯한 줄과 칸으로 지은 닫힌 조각을, 격자를 깨지 않고 줄 수만 줄임. 남는 칸은 모두 사각형이고 점마다 변이 네 개씩 만남

1. 줄 고르기  모양이 휘는 곳에만 줄을 남김. 두 줄 사이를 곧게 이었을 때 벗어나는 만큼을 모두 재 두고(cxx/lattice.cpp), 가장 적은 줄로 한도를 지키는 묶음을 동적 계획법으로 고름
2. 자리 맞추기  남은 점을 원래 겉면에 가장 가깝게 옮김(최소제곱). 원래 점을 그대로 쓰면 볼록한 면이 늘 안쪽으로만 깎이는데, 안팎으로 고르게 나누면 같은 오차로 줄이 약 1/1.4 이면 됨
3. 확인  원래 점마다 새 면까지의 거리, 법선, 그림, 색, 그늘, 다른 자세에서의 자리를 재고, 한도를 넘으면 줄을 조금 늘려 다시

모양이 없는 조각(몸, 얼굴)은 slim.py 가 예전 방식으로 줄임"""
import ctypes as C_

import numpy as np

import here
from geo import Mesh, normals, unit, volume

Q = 20000
SOFT = dict(nrm=1.6, ao=1.8, col=1.5, line=1.5, uv=1.25)     # 값의 한도에 곱함. 남은 점의 값을 둘레에 고르게 맞추므로(최소제곱) 점을 골라 남기는 slim.py 보다 넉넉해도 눈에 띄지 않음
_lib = None


def engine():
    global _lib
    if _lib is None: _lib = C_.CDLL(here.compiled('src/cxx/lattice.cpp', 'g++')); _lib.spans.restype = None
    return _lib


# ---------------------------------------------------------------- 격자 붙이기
def _same(a, b): return np.abs(a - b).max() < .6 / Q


def rungs(n, h, one):
    """n 점 고리의 가로대 [(a, b)]: h 번 점에서 시작해 양쪽으로 한 칸씩. one: 첫 자리가 점 하나"""
    k = (n - one) // 2; a = (h + one + np.arange(k)) % n; b = (h - 1 - np.arange(k)) % n; return a, b, (n - one) % 2


def cap(p):
    """고리 p 를 막는 면 (고리 방향 그대로): 사각형 (a, a+1, b-1, b) 와 끝의 삼각형"""
    n = len(p)
    if n < 3: return [], []
    best = None
    for h in range(n):
        for one in (0, 1):
            a, b, odd = rungs(n, h, one); l = np.linalg.norm(p[a] - p[b], axis=1).sum() + (0 if not one else 1e-6)
            if best is None or l < best[0] - 1e-9: best = (l, h, one, a, b, odd)
    _, h, one, a, b, odd = best; q, t = [], []
    if one: t.append((h % n, a[0], b[0]))
    for i in range(len(a) - 1): q.append((a[i], a[i + 1], b[i + 1], b[i]))
    if odd: t.append((a[-1], (a[-1] + 1) % n, b[-1]))
    return q, t


def faces(L, K, J, v):
    """격자 L 에서 줄 K, 칸 J 만 남긴 면: 사각형 [점 넷], 재질, 칸 번호(대각선을 고를 때 겉과 속을 묶음). 삼각형은 마지막 점이 -1"""
    I = L['I']; A = I[:, K][:, :, J]; g = A[0]; r, c = g.shape; q, m, cell = [], [], []; mr = L['mr']; cid = np.arange((r - 1) * (c - 1)).reshape(r - 1, c - 1); mm = np.repeat(np.asarray(mr)[K[:-1]][:, None], c - 1, 1)
    def put(f, mt, ce): q.append(np.stack(f, -1).reshape(-1, 4)); m.append(np.broadcast_to(mt, f[0].shape).reshape(-1)); cell.append(np.broadcast_to(ce, f[0].shape).reshape(-1))
    put((g[:-1, :-1], g[:-1, 1:], g[1:, 1:], g[1:, :-1]), mm, cid)
    if len(A) == 2:
        h = A[1]; put((h[:-1, :-1], h[1:, :-1], h[1:, 1:], h[:-1, 1:]), mm, cid)
        if not L['cv']: put((g[0, 1:], g[0, :-1], h[0, :-1], h[0, 1:]), mr[0], -1); put((g[-1, :-1], g[-1, 1:], h[-1, 1:], h[-1, :-1]), mr[-1], -1)
        if not L['cu']: put((g[:-1, 0], g[1:, 0], h[1:, 0], h[:-1, 0]), mm[:, 0], -1); put((g[1:, -1], g[:-1, -1], h[:-1, -1], h[1:, -1]), mm[:, 0], -1)
    elif L['cu'] and not L['cv']:
        for i, back in ((0, True), (r - 1, False)):
            ids = g[i, :-1]
            if np.ptp(v[ids], axis=0).max() < .6 / Q: continue      # 한 점으로 모인 끝
            a, t = cap(v[ids]); f = [(*x,) for x in a] + [(*x, -1) for x in t]
            if not f: continue
            f = np.array(f); f = np.where(f[:, 3:] < 0, np.c_[f[:, [2, 1, 0]], f[:, 3]], f[:, ::-1]) if back else f; f = np.where(f < 0, -1, ids[np.maximum(f, 0)]); q.append(f); m.append(np.full(len(f), mr[0 if back else -1])); cell.append(np.full(len(f), -1))
    f, m, cell = np.concatenate(q), np.concatenate(m), np.concatenate(cell); return (f[:, [2, 1, 0, 3]] if L['flip'] else f), m, cell      # 뒤집어도 첫 점과 셋째 점이 그대로 마주 봄: 대각선은 fit 이 재어 본 그대로여야 함


def corners(L, dg, c):
    """pinch: 겉과 속이 둘레의 점을 함께 쓰는 판(손발톱). 모서리 칸의 대각선이 모서리를 지나야 겉과 속의 세모가 서로 겹치지 않음. c: 칸 쪽 점 수"""
    if not L.get('pinch'): return dg
    dg = np.array(dg).reshape(-1, c - 1); dg[[0, -1], [0, -1]] = 0; dg[[0, -1], [-1, 0]] = 1; return dg.reshape(-1)


def _tris(f, mt, v, w, diag=None):
    """사각형 -> 잇달은 삼각형 둘 (a, b, c), (a, c, d). 같은 자리에 모인 점은 하나로 보고 찌그러진 면은 뺌. w: 점마다 자리 번호, diag: 1 이면 다른 쪽 대각선"""
    T, tm = [], []; d = np.zeros(len(f), int) if diag is None else diag
    for x, m, k in zip(f.tolist(), mt.tolist(), d.tolist()):
        c = [i for i in x if i >= 0]; u = [c[i] for i in range(len(c)) if w[c[i]] != w[c[i - 1]]]
        if len({w[i] for i in u}) < 3: continue
        if len(u) == 3: T.append(u); tm.append(m); continue
        if len({w[i] for i in u}) < 4: continue
        if k: u = u[1:] + u[:1]
        T += [u[:3], [u[0], u[2], u[3]]]; tm += [m, m]
    return np.array(T, np.int64).reshape(-1, 3), np.array(tm, int)


def weld(v): return np.unique(np.round(v * Q).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)


def lat(m, R, C, S=1, base=0, turn=False, fr=(), fc=(), mr=None, I=None, **more):
    """m 의 점들이 [겹 S][줄 R][칸 C] 차례로 놓인 격자라고 보고 번호를 붙인 뒤, 면을 그 격자로 다시 이음 (열린 끝은 사다리로, 두 겹은 가장자리끼리 이음)
    turn: 점이 [칸][줄] 차례로 놓여 있음. fr, fc: 늘 남길 줄과 칸. mr: 줄 사이마다 재질 번호. more: rows=줄마다 허용 오차 배율 (자리, 값), wave=물결 수, sym=좌우 대칭, share=(묶음, 줄) 같은 묶음끼리 칸과 앞쪽 줄을 똑같이 (-1 이면 줄 모두), cols={판: 남길 칸}, pinch=겉과 속이 둘레를 함께 씀, lines={판: 남길 줄} 손수 정함 (안 적은 판은 알아서. 줄은 적은 첫 줄과 끝 줄 사이만 붙박음), loose=허용 오차 배율 (판마다 다르면 {판: 배율}), sink=줄인 뒤 속으로 더 넣을 px (두 겹 판. 성긴 판에서 위의 조각을 뚫고 나오지 않게)"""
    I = (np.arange(S * R * C).reshape((S, C, R) if turn else (S, R, C)) + base) if I is None else I; I = I.transpose(0, 2, 1) if turn else I; S, R, C = I.shape; m = m.copy(); v = m.v
    if S == 1 and _same(v[I[:, :, 0]], v[I[:, :, -1]]) and not _same(v[I[:, 0]], v[I[:, -1]]):
        for i in (0, -1):                                    # 거의 뾰족한 끝(1px 이하)은 점 하나로: 납작하게 겹친 점들 때문에 변이 두 번 쓰이지 않게
            if np.ptp(v[I[0, i]], axis=0).max() < .010: v[I[0, i]] = v[I[0, i, :-1]].mean(0)
    L = dict(I=I, cu=_same(v[I[:, :, 0]], v[I[:, :, -1]]), cv=_same(v[I[:, 0]], v[I[:, -1]]), flip=False, fr=tuple(fr), fc=tuple(fc), mr=np.zeros(R, int) if mr is None else np.r_[np.asarray(mr, int), np.asarray(mr, int)[-1:]], **more)
    tri = lambda: (lambda f, mt, ce: _tris(f, mt, v, w, np.where(ce >= 0, corners(L, np.zeros((R - 1) * (C - 1), int), C)[np.maximum(ce, 0)], 0)))(*faces(L, np.arange(R), np.arange(C), v)); w = weld(v); T, tm = tri(); k = Mesh(v - v[I].reshape(-1, 3).mean(0), None, T)
    if volume(k) < 0: L['flip'] = True; T, tm = tri()
    use = np.unique(np.r_[I.reshape(-1)]); re = np.full(len(v), -1); re[use] = np.arange(len(use)); r = m.copy()
    for a in ('v', 'uv', 'col', 'line', 'nrm', 'sway'):
        x = getattr(m, a, None)
        if x is not None: setattr(r, a, np.asarray(x)[use].copy())
    r.morph = {a: d[use] for a, d in m.morph.items()}; r.q = np.zeros((0, 4), np.int64); r.t = re[T]; r.nrm = None; L['I'] = re[I]; own = getattr(m, 'mats', None) or [m.mat]; r.mats, r.tm = list(own), tm; r.lat = [L]; return r


def of(m, **kw):
    """짓는 도구가 남긴 격자 크기로 lat 을 붙임. 고리가 줄 쪽으로 도는 조각(나비 리본의 고리)은 줄과 칸을 바꿈"""
    S, R, C = m.grid; I = np.arange(S * R * C).reshape(S, R, C); v = m.v
    if S == 1 and _same(v[I[:, 0]], v[I[:, -1]]) and not _same(v[I[:, :, 0]], v[I[:, :, -1]]): I = I.transpose(0, 2, 1)
    return lat(m, R, C, S, I=I, **kw)


def loop(parts, name, **how):
    """둥근 옷감 하나 = 단면을 따라 한 바퀴 도는 격자 (겉 -> 끝단 -> 안감 -> 처음). 겉과 안감이 줄을 따로 가지므로 안 보이는 안감은 훨씬 성기게 줄일 수 있음
    parts: dict(P=[줄, 칸, 3], mat, uv, col, line, loose(허용 오차 배율. 자리와 값을 따로 주려면 둘), lip=(앞, 뒤)) 를 차례로. 조각이 맞닿는 줄은 같은 자리에 두 번 (재질과 색이 바뀌는 곳)
    lip: 앞뒤에 덧댄 끝단 줄 수. 끝단은 겉면의 법선을 그대로 써서 모서리에 띠가 생기지 않음. 첫 줄과 끝 줄이 같은 자리가 아니면 양 끝을 막음"""
    from geo import grid
    mats = list(dict.fromkeys(p['mat'] for p in parts)); V, UV, C, LN, N, LO, mr, fr, r = [], [], [], [], [], [], [], [], 0
    for p in parts:
        P = np.asarray(p['P'], float); n, c = P.shape[:2]; a, b = p.get('lip', (0, 0)); q = normals(grid(P[a:n - b])).reshape(n - a - b, c, 3); N.append(np.concatenate([q[:1]] * a + [q] + [q[-1:]] * b).reshape(-1, 3)); V.append(P.reshape(-1, 3))
        for k, d, o in (('uv', (0., 0.), UV), ('col', (1., 1., 1.), C), ('line', 1., LN)): x = np.asarray(p.get(k, d), float); w = np.shape(d); o.append(np.broadcast_to(x if x.ndim > len(w) else x.reshape((1, 1) + w), (n, c, *w)).reshape(-1, *w))
        if r: fr += [r - 1, r]; mr.append(mats.index(p['mat']))
        mr += [mats.index(p['mat'])] * (n - 1); LO.append(np.tile(np.broadcast_to(p.get('loose', 1.), 2), (n, 1))); r += n
    m = Mesh(np.concatenate(V), uv=np.concatenate(UV), col=np.concatenate(C), line=np.concatenate(LN), mat=mats[0], name=name); m.mats = mats; m = lat(m, r, c, fr=fr, mr=mr, rows=np.concatenate(LO), **how); m.nrm = np.concatenate(N) * (-1 if m.lat[0]['flip'] else 1); return m


def stack(ms, name):
    """닫힌 격자 조각들을 그대로 한 메시에 담음. 재질은 조각마다"""
    ms = [m if getattr(m, 'lat', None) else of(m, **getattr(m, 'how', {})) for m in ms]      # m.how: 격자에 적어 둘 것 (loose, share, ...)
    mats, V, T, tm, LL, k = [], [], [], [], [], 0; get = lambda m, a, d: np.full((len(m.v), *np.shape(d)), d, float) if getattr(m, a, None) is None else np.asarray(getattr(m, a), float)
    for m in ms:
        own = getattr(m, 'mats', None) or [m.mat]; mats += [q for q in own if q not in mats]; ix = np.array([mats.index(q) for q in own]); T.append(m.tri() + k); tm.append(ix[m.tm] if getattr(m, 'tm', None) is not None else np.full(len(m.tri()), ix[0]))
        LL += [dict(L, I=L['I'] + k, mr=ix[L['mr']], name=L.get('name') or m.name) for L in m.lat]; k += len(m.v)
    r = Mesh(np.concatenate([m.v for m in ms]), None, np.concatenate(T), uv=np.concatenate([get(m, 'uv', (0., 0.)) for m in ms]), col=np.concatenate([get(m, 'col', (1., 1., 1.)) for m in ms]), mat=mats[0], name=name,
             nrm=np.concatenate([normals(m) if m.nrm is None else m.nrm for m in ms]), line=np.concatenate([get(m, 'line', 1.) for m in ms]))
    if any(m.morph for m in ms): r.morph = {a: np.concatenate([m.morph.get(a, np.zeros_like(m.v)) for m in ms]) for a in sorted({a for m in ms for a in m.morph})}
    r.mats, r.tm, r.lat = mats, np.concatenate(tm), LL; return r


def mix(m, bits, name):
    """격자가 아닌 메시 m(몸)에 격자 조각들을 얹어 한 메시로. 줄일 때는 split 으로 다시 나눔"""
    b = stack(bits, name); mats = list(m.mats) + [q for q in b.mats if q not in m.mats]; k = len(m.v); both = lambda a, d: np.concatenate([np.full((len(x.v), *np.shape(d)), d, float) if getattr(x, a, None) is None else np.asarray(getattr(x, a), float) for x in (m, b)]); ix = np.array([mats.index(q) for q in b.mats])
    r = Mesh(np.concatenate([m.v, b.v]), None, np.concatenate([m.tri(), b.tri() + k]), uv=both('uv', (0., 0.)), col=both('col', (1., 1., 1.)), mat=mats[0], name=name, nrm=np.concatenate([normals(x) if x.nrm is None else x.nrm for x in (m, b)]), line=both('line', 1.))
    r.mats, r.tm, r.lat = mats, np.r_[np.asarray(m.tm), ix[b.tm]], [dict(L, I=L['I'] + k, mr=ix[L['mr']]) for L in b.lat]; r.quilt = getattr(m, 'quilt', None); return r


def cut(m, use):
    """점 use(참/거짓) 만 남긴 메시와 원래 점 번호. 면은 세 점이 모두 남는 것만"""
    i = np.nonzero(use)[0]; re = np.full(len(m.v), -1); re[i] = np.arange(len(i)); T = m.tri(); k = use[T].all(1); r = Mesh(m.v[i], None, re[T[k]], mat=m.mat, name=m.name)
    for a, y in m.__dict__.items():
        if isinstance(y, np.ndarray) and y.shape[:1] == (len(m.v),) and a != 'v': setattr(r, a, y[i].copy())
    r.morph = {a: d[i] for a, d in m.morph.items()}; r.mats = m.mats; r.tm = np.asarray(m.tm)[k]; r.lat = None
    if getattr(m, 'cast', None): r.cast = {a: tuple(np.asarray(x)[i] for x in c) for a, c in m.cast.items()}
    return r, i, re


def split(m):
    """섞인 메시 -> (격자가 아닌 쪽, 격자 쪽)과 원래 점 번호. 모두 격자면 None"""
    on = np.zeros(len(m.v), bool); [on.__setitem__(L['I'].reshape(-1), True) for L in m.lat]
    if on.all(): return None
    a, ia, ra = cut(m, ~on); b, ib, re = cut(m, on); b.lat = [dict(L, I=re[L['I']]) for L in m.lat]; a.quilt = [dict(p, I=ra[p['I']]) for p in m.quilt] if getattr(m, 'quilt', None) else None; return a, ia, b, ib


def merge(a, b, like):
    """줄인 두 메시를 다시 하나로. a.src, b.src 는 like 의 점 번호"""
    k = len(a.v); r = Mesh(np.concatenate([a.v, b.v]), None, np.concatenate([a.tri(), b.tri() + k]), mat=like.mat, name=like.name)
    for n in a.__dict__:
        x, y = getattr(a, n), getattr(b, n, None)
        if n not in ('v', 'q', 't', 'tm') and isinstance(x, np.ndarray) and isinstance(y, np.ndarray) and len(x) == k and len(y) == len(b.v): setattr(r, n, np.concatenate([x, y]))
    r.morph = {n: np.concatenate([d, b.morph[n]]) for n, d in a.morph.items()}; r.mats, r.tm = like.mats, np.r_[a.tm, b.tm]; o = np.argsort(r.tm, kind='stable'); r.t, r.tm = r.t[o], r.tm[o]; r.lat = None; r.pal = np.r_[np.full(k, -1), np.where(b.pal >= 0, b.pal + k, -1)]
    if getattr(like, 'cast', None): r.cast = {n: tuple(np.concatenate([x, y]) for x, y in zip(a.cast[n], b.cast[n])) for n in like.cast}
    return r


# ---------------------------------------------------------------- 줄 고르기
def pick(E, lim, must, far, most):
    """가장 적은 줄. E[a, b]: a 와 b 사이를 곧게 이은 오차, far[a, b]: 두 줄 사이의 거리, must: 늘 남길 줄, most: 가장 먼 거리"""
    R = len(E); must = np.zeros(R, bool) if must is None else must; cost = np.full(R, np.inf); frm = np.zeros(R, int); cost[0] = 0; ok = (E <= lim) & (far <= most); idx = np.arange(R); ok[idx[:-1], idx[1:]] = True; c = 1 + .30 * np.minimum(E / max(lim, 1e-9), 1) ** 2 + .12 * np.minimum(far / most, 1) ** 2
    last = 0; lo = np.zeros(R, int)                          # 꼭 남길 줄을 건너뛰지 않음
    for i in range(R): lo[i] = last; last = i if must[i] else last
    for b in range(1, R):
        a = np.arange(lo[b], b); x = np.where(ok[a, b], cost[a] + c[a, b], np.inf); i = int(np.argmin(x)); cost[b], frm[b] = x[i], a[i]
    k = [R - 1]
    while k[-1] > 0: k.append(int(frm[k[-1]]))
    return np.array(k[::-1])


def _e(X, it, w, n, F, go, gm, area, span, stop):
    R, M = X.shape[:2]; area = area.sum(0) + 1e-12; area = area / area.sum(); p = lambda a, t: np.ascontiguousarray(a, t).ctypes.data_as(C_.POINTER({np.float32: C_.c_float, np.int32: C_.c_int}[t])); E = np.zeros((R, R), np.float32); f = [np.ascontiguousarray(a, np.float32) for a in (X, it, w, n, F)]
    engine().spans(R, M, F.shape[-1], *(p(a, np.float32) for a in f), len(go) - 1, p(np.asarray(go, np.int32), np.int32), int(gm), p(area, np.float32), int(span), C_.c_float(stop), E.ctypes.data_as(C_.POINTER(C_.c_float))); return E.astype(float)


def _near(p, a, b, c):
    """점마다 삼각형 위의 가장 가까운 자리의 무게중심 좌표 (n, 3)"""
    ab, ac, ap = b - a, c - a, p - a; dot = lambda x, y: (x * y).sum(-1); d1, d2 = dot(ab, ap), dot(ac, ap); bp = p - b; d3, d4 = dot(ab, bp), dot(ac, bp); cp = p - c; d5, d6 = dot(ab, cp), dot(ac, cp); va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    s = va + vb + vc; ok = np.abs(s) > 1e-30; s = np.where(ok, s, 1); W = np.stack([va / s, vb / s, vc / s], -1); z = lambda n, d: np.clip(n / np.where(np.abs(d) > 1e-30, d, 1), 0, 1)
    t = z(d1, d1 - d3); E1 = np.stack([1 - t, t, 0 * t], -1); t = z(d2, d2 - d6); E2 = np.stack([1 - t, 0 * t, t], -1); t = z(d4 - d3, (d4 - d3) + (d5 - d6)); E3 = np.stack([0 * t, 1 - t, t], -1)
    at = lambda w: w[..., :1] * a + w[..., 1:2] * b + w[..., 2:] * c; D = np.stack([dot(at(e) - p, at(e) - p) for e in (E1, E2, E3)]); e = np.choose(D.argmin(0)[..., None], (E1, E2, E3)); inn = ok & (W >= 0).all(-1); return np.where(inn[..., None], W, e)


class Piece:
    """격자 조각 하나의 원래 점들과 한도"""

    def __init__(s, m, L, tol, w, near, F, go, gm, area, span=70):
        """tol 자리 한도(단위), w 값 한도에 곱할 몫(1/배율), near 다른 자세·표정의 몫, F 한도가 1 인 값"""
        s.m, s.L, I = m, L, L['I']; s.I = I; s.S, s.R, s.C = I.shape; s.X = m.v[I]; s.it, s.w, s.n, s.F, s.go, s.gm, s.area = 1 / tol[I], w[I], near[I], F[I], go, gm, area[I]; s.pid = weld(m.v[I].reshape(-1, 3)).reshape(I.shape)
        S, R, C = I.shape; stop = 6.0; tr = lambda a: a.transpose(1, 0, 2, *range(3, a.ndim)).reshape(R, S * C, *a.shape[3:]); tc = lambda a: a.transpose(2, 0, 1, *range(3, a.ndim)).reshape(C, S * R, *a.shape[3:])
        s.ER = _e(tr(s.X), tr(s.it), tr(s.w), tr(s.n), tr(s.F), go, gm, tr(s.area), span, stop); s.EC = _e(tc(s.X), tc(s.it), tc(s.w), tc(s.n), tc(s.F), go, gm, tc(s.area), span, stop); vis = np.maximum(s.w, 1e-3)
        def far(X, W):                                       # 두 줄 사이 거리: 보이는 곳 위주로 (px)
            W = W / W.max(); D = np.linalg.norm(X[:, None] - X[None], axis=-1) if len(X) * X.shape[1] < 4000 else np.stack([np.linalg.norm(X - x, axis=-1) for x in X]); return (D * np.minimum(W[:, None], W[None])).max(-1) * 100
        s.farR, s.farC = far(tr(s.X), tr(np.minimum(vis, 1))), far(tc(s.X), tc(np.minimum(vis, 1)))
        l = np.linalg.norm(np.diff(s.X, axis=1), axis=-1); s.lr = np.concatenate([np.zeros((S, 1, C)), np.cumsum(l, 1)], 1); l = np.linalg.norm(np.diff(s.X, axis=2), axis=-1); s.lc = np.concatenate([np.zeros((S, R, 1)), np.cumsum(l, 2)], 2)
        must = lambda n, a: np.isin(np.arange(n), [x % n for x in a]); s.mr, s.mc = must(R, (0, -1, *L['fr'])), must(C, (0, -1, *L['fc'])); s.half = (C - 1) // 2 if L.get('sym') and C % 2 else 0
        if s.half: s.EC, s.farC = (np.maximum(e, e[::-1, ::-1].T) for e in (s.EC, s.farC)); s.mc = s.mc | s.mc[::-1]; s.mc[s.half] = True
        if L.get('wave'):                                    # 물결이 되풀이되는 프릴: 물결마다 같은 자리에 칸을 둠
            n = L['wave']; p = (C - 1) // n; assert p * n == C - 1, (L.get('name'), C, n); at = np.arange(n) * p; sq = lambda e, q: np.percentile(np.stack([e[a:a + p + 1, a:a + p + 1] for a in at]), q, axis=0); e, f = sq(np.minimum(s.EC, 1e6), 75), sq(s.farC, 100); s.EC = np.full((C, C), 1e9)
            for a in at: s.EC[a:a + p + 1, a:a + p + 1] = e; s.farC[a:a + p + 1, a:a + p + 1] = f; s.mc[a] = True

    def fix(s, E, must, K, a, b):
        """a ~ b 사이의 줄(또는 칸)을 K 로 붙박음"""
        E, must = getattr(s, E), getattr(s, must); E[a:b + 1, a:b + 1] = 1e9; E[K[:-1], K[1:]] = 0; must[a:b + 1] = False; must[K] = True

    def knots(s, lr, lc, most, least=4):
        h = s.half; cols = lambda t: pick(s.EC, t, s.mc, s.farC, most) if not h else (lambda j: np.r_[j, (s.C - 1 - j[::-1])[1:]])(pick(s.EC[:h + 1, :h + 1], t, s.mc[:h + 1], s.farC[:h + 1, :h + 1], most))
        K, J = pick(s.ER, lr, s.mr, s.farR, most), cols(lc); t = lc
        while s.L['cu'] and len(J) < least + 1 <= s.C and t > .02: t *= .8; J = cols(t)
        return K, J

    def fit(s, K, J, keep=.03, turns=3):
        """남은 점의 자리와 값을 정하고 오차를 잼 -> dict(자리, 값, 대각선, 오차(원래 점마다))"""
        from scipy.sparse import coo_matrix, diags
        from scipy.sparse.linalg import splu
        S, R, C = s.S, s.R, s.C; r, c = len(K), len(J); ci, cj = np.clip(np.searchsorted(K, np.arange(R), 'right') - 1, 0, r - 2), np.clip(np.searchsorted(J, np.arange(C), 'right') - 1, 0, c - 2)
        flat = np.abs(s.X[:, K[1:]] - s.X[:, K[:-1]]).max((0, 2, 3)) < .6 / Q; ci = np.where(flat[ci] & (ci > 0) & (K[ci] == np.arange(R)), ci - 1, ci); k0, k1, j0, j1 = K[ci], K[ci + 1], J[cj], J[cj + 1]
        def part(l, a, b, i, ax):
            la, lb = (np.take(l, x, ax) for x in (a, b)); d = lb - la; f = (i - a) / np.maximum(b - a, 1); f = f[None, :, None] if ax == 1 else f[None, None]; return np.where(d > 1e-7, (l - la) / np.where(d > 1e-7, d, 1), f)
        al, be = part(s.lr, k0, k1, np.arange(R), 1), part(s.lc, j0, j1, np.arange(C), 2); n = S * R * C; nc = S * r * c; sid = np.arange(S)[:, None, None]; at = lambda i, j: (sid * r * c + i[None, :, None] * c + j[None, None]) + np.zeros((S, R, C), int)
        ix = np.stack([at(ci, cj), at(ci, cj + 1), at(ci + 1, cj + 1), at(ci + 1, cj)], -1).reshape(n, 4); wt = np.stack([(1 - al) * (1 - be), (1 - al) * be, al * be, al * (1 - be)], -1).reshape(n, 4); g = s.I[:, K][:, :, J].reshape(-1); A = coo_matrix((wt.reshape(-1), (np.repeat(np.arange(n), 4), ix.reshape(-1))), shape=(n, nc)).tocsr()
        P = s.X.reshape(-1, 3); wv = (s.area * np.minimum(s.w, 1) ** 2).reshape(-1) + 1e-12; pos = s.pid[:, K][:, :, J].reshape(-1); f = s.F.reshape(n, -1); up = np.unique(pos, return_inverse=True)[1].reshape(-1); B = coo_matrix((np.ones(nc), (np.arange(nc), up)), shape=(nc, up.max() + 1)).tocsr(); AB = (A @ B).tocsr(); p0 = np.zeros((up.max() + 1, 3)); p0[up] = s.m.v[g]
        def solve(M, wv, y, y0): d = np.asarray(M.T @ wv).reshape(-1) + 1e-12; lu = splu((M.T @ diags(wv) @ M + diags(d * keep)).tocsc()); return lu.solve(np.asarray(M.T @ (wv[:, None] * y)) + (d * keep)[:, None] * y0)
        wx = wv.copy(); best = None; it, w, wn = s.it.reshape(-1), s.w.reshape(-1), s.n.reshape(-1); cell = (ci[None, :, None] * (c - 1) + cj[None, None] + np.zeros((S, R, C), int)).reshape(-1)
        for turn in range(turns):
            x = solve(AB, wx, P, p0)[up]; q = x[ix]; D = []
            for tri in (((0, 1, 2), (0, 2, 3)), ((1, 2, 3), (1, 3, 0))):
                D.append(np.minimum(*(np.linalg.norm((q[:, list(t)] * _near(P, *(q[:, k] for k in t))[..., None]).sum(1) - P, axis=1) for t in tri)))
            e = np.stack([d * it for d in D]); mx = np.zeros((2, (r - 1) * (c - 1))); [np.maximum.at(mx[k], cell, e[k]) for k in (0, 1)]; short = self_short(x, r, c, S); dg = corners(s.L, np.where(np.abs(mx[0] - mx[1]) < .04, short, mx[1] < mx[0]).astype(int), c); k = dg[cell]; ep = np.where(k, e[1], e[0])
            if best is None or ep.max() < best[0]: best = (ep.max(), x, dg, ep)
            wx = wv * (1 + (ep / max(ep.max(), 1e-6)) ** 2 * 3) * (wx / wv)
        _, x, dg, ep = best; fc = f[np.arange(n).reshape(S, R, C)[:, K][:, :, J].reshape(-1)]; ef = np.zeros(n); y = np.asarray(A @ fc) - f      # 값은 격자의 좌표로 비교 (한 점에 모인 끝에서도 칸이 섞이지 않게)
        for i in range(len(s.go) - 1): q = np.sqrt((y[:, s.go[i]:s.go[i + 1]] ** 2).sum(1)) * w * (wn if i >= s.gm else 1); ef = np.maximum(ef, q)
        return dict(K=K, J=J, x=x, g=g, dg=dg, ep=ep, ef=ef, A=A, wv=wv, pos=up)


def self_short(x, r, c, S):
    """칸마다 짧은 쪽 대각선 (1: 다른 쪽이 더 짧음)"""
    X = x.reshape(S, r, c, 3)[0]; return np.linalg.norm(X[1:, 1:] - X[:-1, :-1], axis=-1).reshape(-1) > 1.02 * np.linalg.norm(X[:-1, 1:] - X[1:, :-1], axis=-1).reshape(-1)


def judge(r, p):
    """(자리, 값) 이 한도의 몇 배인지. 자리: 99% 가 한도 안, 가장 먼 점도 1.4 배 안. 값: 넓이의 97% 가 한도 안, 99.5% 가 3 배 안 (정수리 꼭짓점처럼 넓이가 거의 없는 점은 봐 줌)"""
    a = r['wv'] / r['wv'].sum()
    def top(e, *q): o = np.argsort(e); c = np.cumsum(a[o]); return [float(e[o][min(int(np.searchsorted(c, x)), len(e) - 1)]) for x in q]
    v = top(r['ef'], .97, .995); return np.array([max(top(r['ep'], .99)[0], r['ep'].max() / 1.4), max(v[0], v[1] / 3)])


def least(L, bad, lim):
    """적은 것부터 늘어놓은 후보 L 에서 한도를 지키는 첫 번호 (둘로 나눠 찾고 바로 앞도 확인). 붙박은 줄이나 원래 점의 간격 때문에 다 넣어도 넘는 쪽은 그보다 나빠지지 않을 만큼만"""
    D = {}
    def at(i): D[i] = np.asarray(bad(i)) if i not in D else D[i]; return D[i]
    lo, hi = 0, len(L) - 1; goal = np.maximum(lim, 1.1 * at(hi))
    while lo < hi:
        i = (lo + hi) // 2
        if (at(i) <= goal).all(): hi = i
        else: lo = i + 1
    for i in range(max(hi - 4, 0), hi):
        if (at(i) <= goal).all(): return i
    return hi


def together(ps, most, lim, cols=.6, rows=.85):
    """이웃한 조각들이 같은 칸 수와 같은 줄을 쓰게 함: 칸 전부와 앞쪽 줄(0 ~ share)을 한꺼번에 골라 붙박음. 와이어가 조각을 건너 이어져 보임. 묶음의 줄로는 많이 벗어나는 조각은 빠짐"""
    C, R = ps[0].C, ps[0].R; j = ps[0].L['share'][1] % R; every = np.arange(R); pc = lambda a: np.percentile(a, 70, axis=0); top = lambda E, must, far: sorted({tuple(pick(E, t, must, far, most)) for t in np.geomspace(.2, 5, 30)}, key=len)      # 70%: 유난히 까다로운 한두 조각에 모두를 맞추지 않음
    h = ps[0].half; e, m, f = pc([p.EC for p in ps]), np.any([p.mc for p in ps], 0), np.max([p.farC for p in ps], 0)
    if ps[0].L.get('cols'): J = ps[0].J
    else: Js = [J for J in (top(e, m, f) if not h else [(*j, *(C - 1 - np.array(j)[::-1])[1:]) for j in top(e[:h + 1, :h + 1], m[:h + 1], f[:h + 1, :h + 1])]) if len(J) > (4 if ps[0].L['cu'] else 1)]; J = np.array(Js[least(Js, lambda i: pc([judge(p.fit(every, np.array(Js[i]), turns=1), p) for p in ps]), lim * cols)])
    for p in ps: p.fix('EC', 'mc', J, 0, C - 1); p.half = 0
    if not j: return
    must = np.any([p.mr[:j + 1] for p in ps], 0); must[j] = True; Ks = top(pc([p.ER[:j + 1, :j + 1] for p in ps]), must, np.max([p.farR[:j + 1, :j + 1] for p in ps], 0)); one = lambda K, p: judge(p.fit(np.r_[np.array(K), every[j + 1:]], J, turns=1), p)
    K = Ks[least(Ks, lambda i: pc([one(Ks[i], p) for p in ps]), lim * rows)]
    for p in ps:
        if (one(K, p) < 1.7 * np.maximum(lim, one(Ks[-1], p))).all(): p.fix('ER', 'mr', np.array(K), 0, j)


def reduce(ps, most, lim=1.0):
    """한도를 지키는 가장 적은 줄. most: 줄 사이의 가장 먼 거리(px). ps 가 여럿이면 (좌우 소매처럼) 모두 같은 줄과 칸을 씀 -> 조각마다의 결과"""
    q, C = ps[0], {}; pc = lambda a: np.percentile(a, 70, axis=0) if len(ps) > 1 else a[0]
    if len(ps) > 1:
        for e, how in (('ER', pc), ('EC', pc), ('farR', lambda a: np.max(a, 0)), ('farC', lambda a: np.max(a, 0)), ('mr', lambda a: np.any(a, 0)), ('mc', lambda a: np.any(a, 0))): setattr(q, e, how([getattr(p, e) for p in ps]))
    for t in np.geomspace(.35, 3.6, 16):                     # 줄과 칸에 오차를 나누는 몫을 바꿔 가며 후보를 모음
        for w in (.2, .35, .5, .65, .8): K, J = q.knots(t * w, t * (1 - w), most); C.setdefault((tuple(K), tuple(J)), t)
    L = sorted(C, key=lambda c: (len(c[0]) - 1) * (len(c[1]) - 1) - 1e-3 * C[c]); D = {}
    def bad(i): D[i] = [p.fit(np.array(L[i][0]), np.array(L[i][1])) for p in ps]; return pc([judge(r, p) for r, p in zip(D[i], ps)])
    return D[least(L, bad, lim)]


# ---------------------------------------------------------------- 메시 하나
def hidden(m, n=22, near=.22):
    """점마다 (다른 닫힌 조각 속에 묻혔는지, 밖이 보이는 정도 0~1). 묻힘: 바깥으로 쏜 선이 면의 뒷면을 먼저 만남. 보임: near 안에서 같은 파츠의 다른 면에 막히지 않은 선의 비율"""
    import trimesh
    from bake import hemi
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    R = RayMeshIntersector(trimesh.Trimesh(m.v, m.tri(), process=False)); nn = m.nrm if m.nrm is not None else normals(m); up = np.where(np.abs(nn[:, 1:2]) < .9, [[0, 1.0, 0]], [[1.0, 0, 0]]); t = unit(np.cross(up, nn)); b = np.cross(nn, t); D = hemi(n)
    d = (D[None, :, :1] * t[:, None] + D[None, :, 1:2] * b[:, None] + D[None, :, 2:] * nn[:, None]).reshape(-1, 3); o = np.repeat(m.v + nn * 2e-4, n, 0); loc, ri, ti = R.intersects_location(o, d, multiple_hits=False); back = np.zeros(len(d)); free = np.ones(len(d)); back[ri] = (R.mesh.face_normals[ti] * d[ri]).sum(1) > 0; free[ri] = np.linalg.norm(loc - o[ri], axis=1) > near; return back.reshape(-1, n).mean(1) > .6, free.reshape(-1, n).mean(1)


def shrink(m, level, scale, poses=None, mats=None, near=None, most=None, like=None, **over):
    """격자 조각으로 된 메시를 줄임 -> (메시, 통계). scale: 점마다 허용 오차 배율, near: 자리 오차에만 곱하는 배율, like: 짝이 고른 줄 (통계의 '줄')"""
    import slim
    L = {k: x * SOFT.get(k, 1) for k, x in dict(slim.LEVEL[level], **over).items()}; n = len(m.v); T = m.tri(); tm = np.zeros(len(T), int) if getattr(m, 'tm', None) is None else np.asarray(m.tm); sc = np.broadcast_to(np.asarray(scale, float), (n,)).copy(); nr = np.ones(n) if near is None else np.asarray(near, float)
    P = m.v[T]; a3 = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1); area = np.zeros(n); np.add.at(area, T.reshape(-1), np.repeat(a3 / 6, 3)); uvk = np.zeros(n)
    if m.uv is None: m.uv = np.zeros((n, 2))
    U = m.uv[T]; a2 = np.abs((U[:, 1, 0] - U[:, 0, 0]) * (U[:, 2, 1] - U[:, 0, 1]) - (U[:, 1, 1] - U[:, 0, 1]) * (U[:, 2, 0] - U[:, 0, 0]))
    for i in np.unique(tm): q = (tm == i) & (a2 > 1e-12); uvk[T[tm == i]] = np.sqrt(a3[q].sum() / a2[q].sum()) if q.any() else 0
    e = mats.get(m.mats[0], {}).get('extras', {}) if mats is not None and getattr(m, 'mats', None) else {}; F, go, gm = slim.features(m, np.arange(n), uvk, L, mats, poses, (e.get('aoE', .42), e.get('aoS', .14))); np0 = len(poses) if poses is not None and getattr(m, 'bi', None) is not None else 0
    if np0: F[:, go[-1 - np0]:] *= .7; F[:, go[-5]:] *= .5     # 다른 자세는 조금 넉넉하게, 관절을 마구 돌린 마지막 네 자세는 더
    hid, open_ = hidden(m); dark = 1 - np.clip(open_ / .14, 0, 1); sc = np.where(hid, np.maximum(sc, 1) * 6, sc * (1 + 3 * dark)); soft = np.where(hid, 1, 1 + 5 * dark)      # 속에 묻힌 점과 밖에서 거의 보이지 않는 점은 넉넉하게
    out, st = [], []; N0 = m.nrm if m.nrm is not None else normals(m)
    PS, most = [], most or L['long'] * 1.7; sc = sc * L['grid']
    for G in m.lat:
        x = G.get('loose', 1.0); s = sc * (x.get(level, 1.0) if isinstance(x, dict) else x); v = s * soft
        if G.get('rows') is not None: a = G['rows'][None, :, None]; s[G['I']] *= a[..., 0]; v[G['I']] *= a[..., 1]
        PS.append(Piece(m, G, s * L['pos'] / 100 * nr, 1 / v, 1 / nr, F, go, gm, area))
    if like is not None:                                     # 짝(왼쪽 양말)과 똑같은 줄과 칸
        for p, (K, J) in zip(PS, like): p.fix('ER', 'mr', K, 0, p.R - 1); p.fix('EC', 'mc', J, 0, p.C - 1); p.half = 0
    for G, p in zip(m.lat, PS) if like is None else ():
        if (G.get('cols') or {}).get(level): p.J = np.array(G['cols'][level]); p.fix('EC', 'mc', p.J, 0, p.C - 1); p.half = 0
        if (G.get('lines') or {}).get(level): k = np.array(G['lines'][level]); p.fix('ER', 'mr', k, k[0], k[-1])
    got = {}
    for g in dict.fromkeys(G['share'][0] for G in m.lat if G.get('share') and like is None):
        i = [k for k, p in enumerate(PS) if p.L.get('share') and p.L['share'][0] == g]; q = [PS[k] for k in i]
        if q[0].L['share'][1] < 0: got.update(zip(i, reduce(q, most)))      # 줄까지 모두 같게
        else: together(q, most, 1.0)
    for k, (G, p) in enumerate(zip(m.lat, PS)):
        r = got[k] if k in got else reduce([p], most)[0]; w = G.get('sink') or 0; w = w.get(level, 0) if isinstance(w, dict) else w
        if w: a, b = G['I']; D = np.zeros((n, 3)); D[a] = D[b] = unit(m.v[a] - m.v[b]); r['x'] = r['x'] - D[r['g']] * w / 100      # 다른 조각 밑에 까는 두 겹 판을 더 깊이
        out.append((G, p, r)); st.append((r['ep'].max(), r['ef'].max(), float((r['ep'] / p.it.reshape(-1))[~hid[p.I.reshape(-1)]].max(initial=0)) * 100))
    r = build(m, out, N0); return r, dict(줄=[(r_['K'], r_['J']) for _, _, r_ in out], 면=(len(T), len(r.tri())), 한도대비=max(x[0] for x in st), 최대px=max(x[2] for x in st), 조각=[(G.get('name'), p.I.shape, (len(r['K']), len(r['J'])), round(float(x[0]), 2), round(float(x[1]), 2)) for (G, p, r), x in zip(out, st)])


def build(m, out, N0):
    """고른 줄과 맞춘 값으로 새 메시를 만듦"""
    from scipy.sparse import coo_matrix, diags
    from scipy.sparse.linalg import splu
    V, T, tm, src, pal, k = [], [], [], [], [], 0; W = weld(m.v); vals = {a: np.asarray(getattr(m, a), float) for a in ('uv', 'col', 'line', 'ao', 'ao2', 'ao3', 'fix') if getattr(m, a, None) is not None}; vals = {a: v.reshape(len(m.v), -1) for a, v in vals.items()}; cast = getattr(m, 'cast', None) or {}
    for i in cast: vals[('cast', i, 0)], vals[('cast', i, 1)] = (np.asarray(x, float).reshape(-1, 1) for x in cast[i])
    vals['nrm'] = N0; new = {a: [] for a in vals}; lat_ = []
    for G, p, r in out:
        g, dg = r['g'], r['dg']; f, mt, cell = faces(G, r['K'], r['J'], m.v); u, inv = np.unique(g, return_index=True); at = np.full(len(m.v), -1); at[u] = np.arange(len(u)) + k; x = r['x'][inv]
        t, q = _tris(f, mt, m.v, W, np.where(cell >= 0, dg[np.maximum(cell, 0)], 0)); T.append(at[t]); tm.append(q); V.append(x); src.append(u); h = G['I'][:, r['K']][:, :, r['J']]; pal.append(np.full(len(u), -1)); [pal[-1].__setitem__(at[h[i].reshape(-1)] - k, at[h[1 - i].reshape(-1)]) for i in (0, 1) if len(h) == 2]; A, wv = r['A'], r['wv']; I = p.I.reshape(-1); nc = len(g); J = coo_matrix((np.ones(nc), (np.arange(nc), np.searchsorted(u, g))), shape=(nc, len(u))).tocsr(); AJ = (A @ J).tocsr()
        for a, y in vals.items():                            # 값도 둘레의 빠진 점까지 고르게 닮도록. 자리와 값이 같은 점(그림 이음매)은 함께
            y0 = y[u]; key = np.unique(np.c_[W[u], np.round(y0 * 2000)], axis=0, return_inverse=True)[1].reshape(-1); B = coo_matrix((np.ones(len(u)), (np.arange(len(u)), key)), shape=(len(u), key.max() + 1)).tocsr(); M = (AJ @ B).tocsr(); d = np.asarray(M.T @ wv).reshape(-1) + 1e-12; c0 = np.zeros((key.max() + 1, y.shape[1])); c0[key] = y0
            z = splu((M.T @ diags(wv) @ M + diags(d * .10)).tocsc()).solve(np.asarray(M.T @ (wv[:, None] * y[I])) + (d * .10)[:, None] * c0)[key]
            if a == 'nrm': ok = (z * y0).sum(1) > .3 * np.linalg.norm(z, axis=1); z = np.where(ok[:, None], unit(z), y0)
            else: z = np.clip(z, y[I].min(0), y[I].max(0))
            new[a].append(z)
        lat_.append(dict(name=G.get('name'), shape=(p.S, len(r['K']), len(r['J'])))); k += len(u)
    s = np.concatenate(src); r = m.copy(); r.v, r.t, r.q, r.tm = np.concatenate(V), np.concatenate(T), np.zeros((0, 4), np.int64), np.concatenate(tm); r.mats = list(getattr(m, 'mats', None) or [m.mat]); r.lat = None; r.shape = lat_; r.pal = np.concatenate(pal)      # pal: 두 겹 천에서 마주 보는 겹의 점
    for a, y in m.__dict__.items():                          # 뼈 번호와 무게는 원래 점의 값 그대로
        if isinstance(y, np.ndarray) and y.shape[:1] == (len(m.v),) and a not in ('v', 'q', 't', 'tm'): setattr(r, a, y[s].copy())
    for a in vals:
        z = np.concatenate(new[a])
        if isinstance(a, str): setattr(r, a, z if np.ndim(getattr(m, a, z)) == 2 else z[:, 0])
    if cast: r.cast = {i: tuple(np.concatenate(new[('cast', i, j)])[:, 0] for j in (0, 1)) for i in cast}
    r.morph = {a: d[s] for a, d in m.morph.items()}; o = np.argsort(r.tm, kind='stable') if not sorted_(r.tm) else None; r.src = s
    if o is not None: r.t, r.tm = r.t[o], r.tm[o]
    return r


def sorted_(a): return bool((np.diff(a) >= 0).all())
