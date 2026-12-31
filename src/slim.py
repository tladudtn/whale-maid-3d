"""면 줄이기: 칸(사각형)의 흐름을 지키면서, 빼도 모양이 달라지지 않는 줄을 통째로 뺌.
남은 점은 모두 원래 점 그대로라서 그림 좌표, 색, 법선, 뼈 무게, 표정 변형이 바뀌지 않음"""
import heapq
import here
import memo
import numpy as np

Q = 20000


def topo(m):
    """붙어 있는 모서리를 따라 점을 묶음 (그림 이음매에서 갈라진 점은 한 점으로, 우연히 같은 자리에 놓인 다른 조각의 점은 따로). -> 삼각형, 점마다 묶음 번호"""
    T = m.tri(); pid = np.unique(np.round(m.v * Q).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)
    p = pid[T]; ok = (p[:, 0] != p[:, 1]) & (p[:, 1] != p[:, 2]) & (p[:, 0] != p[:, 2]); T, p = T[ok], p[ok]; keep = np.nonzero(ok)[0]
    n = len(T); c = np.arange(n * 3).reshape(n, 3)          # 모서리 번호
    par = np.arange(n * 3)
    def find(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    he = {}
    for f in range(n):
        for k in range(3): he.setdefault((p[f, k], p[f, (k + 1) % 3]), []).append((f, k))
    bad = 0; opp = np.full((n, 3), -1)
    for (a, b), L in he.items():
        R = he.get((b, a), [])
        if len(L) == 1 and len(R) == 1: q = [(L[0], R[0])]
        else:                                                # 같은 자리에 여러 조각: 점 번호가 이어진 짝만
            q = []
            for (f, k) in L:
                r = [(g, j) for (g, j) in R if T[g, j] == T[f, (k + 1) % 3] or T[g, (j + 1) % 3] == T[f, k]]
                if len(r) == 1: q.append(((f, k), r[0]))
                else: bad += 1
        for (f, k), (g, j) in q:
            opp[f, k] = g * 3 + j
            for x, y in ((c[f, k], c[g, (j + 1) % 3]), (c[f, (k + 1) % 3], c[g, j])):
                x, y = find(x), find(y)
                if x != y: par[x] = y
    root = np.array([find(x) for x in range(n * 3)]); tv = np.unique(root, return_inverse=True)[1].reshape(n, 3)
    return T, tv, opp, keep, bad


def quads(m, T, tv, opp, tm=None):
    """삼각형 둘을 사각형으로 짝지음. 대각선으로 쓰인 변을 네 모서리가 직각에 가까운 순서로 고름"""
    v = m.v; n = len(T); E = []
    fn = np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]]); ar = np.linalg.norm(fn, axis=1); fn = fn / np.maximum(ar, 1e-20)[:, None]
    f, k = np.nonzero(opp >= 0); g, j = opp[f, k] // 3, opp[f, k] % 3; s = f < g; f, k, g, j = f[s], k[s], g[s], j[s]
    a, b = T[f, k], T[f, (k + 1) % 3]; same = (T[g, (j + 1) % 3] == a) & (T[g, j] == b)      # 그림 이음매는 대각선이 될 수 없음
    if tm is not None: same &= tm[f] == tm[g]
    c, d = T[f, (k + 2) % 3], T[g, (j + 2) % 3]; P = np.stack([v[a], v[d], v[b], v[c]], 1)      # 사각형: a d b c
    e = np.roll(P, -1, 1) - P; L = np.linalg.norm(e, axis=2); u = e / np.maximum(L, 1e-12)[..., None]; ang = np.degrees(np.arccos(np.clip(-(u * np.roll(u, 1, 1)).sum(2), -1, 1)))
    flat = (fn[f] * fn[g]).sum(1); dev = np.abs(ang - 90).max(1); nxt = (np.abs(f - g) == 1) & (np.minimum(f, g) % 1 == 0)
    ok = same & (flat > np.cos(np.radians(50))) & (dev < 72) & (np.abs(ang.sum(1) - 360) < 25)
    if len(m.q): was = same & nxt & (np.maximum(f, g) < 2 * len(m.q)) & (np.minimum(f, g) % 2 == 0) & (flat > .17); ok |= was; dev = np.where(was, 0, dev)      # 처음부터 사각형으로 지은 칸은 그대로
    score = dev - 8 * nxt + np.degrees(np.arccos(np.clip(flat, -1, 1))) * .35; i = np.nonzero(ok)[0]; i = i[np.argsort(score[i])]
    used = np.zeros(n, bool); F, M, src = [], [], []
    for q in i:
        if used[f[q]] or used[g[q]]: continue
        used[f[q]] = used[g[q]] = True; x, y = f[q], g[q]; kk, jj = k[q], j[q]
        F.append((T[x, kk], T[y, (jj + 2) % 3], T[x, (kk + 1) % 3], T[x, (kk + 2) % 3])); M.append((tv[x, kk], tv[y, (jj + 2) % 3], tv[x, (kk + 1) % 3], tv[x, (kk + 2) % 3])); src.append(x)
    for x in np.nonzero(~used)[0]: F.append(tuple(T[x])); M.append(tuple(tv[x])); src.append(x)
    return F, M, src


PUSH = dict(web=.012, mmd=.018, vrc=.03)                    # 비집고 나온 자리의 점을 옮길 수 있는 거리 (단위)
LEVEL = {      # 허용 오차: pos 자리(px), nrm 법선(라디안쯤), uv 그림이 밀리는 양(px), col 색, ao 그늘, line 외곽선 굵기, pose 다른 자세에서의 자리(pos 의 몇 배), morph 표정(px), long 가장 긴 변(px), grid 격자 조각의 자리와 값에 곱하는 배율
    'web': dict(pos=.42, nrm=.105, uv=.70, col=.024, ao=.18, line=.18, pose=2.4, morph=.22, long=24, quad=21, tri=9, warp=45, run=5, least=3.5, face=.28, most=1.0, grid=1.37),
    'mmd': dict(pos=1.05, nrm=.22, uv=1.5, col=.046, ao=.34, line=.34, pose=2.2, morph=.36, long=36, quad=18, tri=7, warp=54, run=4, least=2.6, face=.42, most=1.6, grid=1.04),
    'vrc': dict(pos=2.5, nrm=.42, uv=3.0, col=.095, ao=.58, line=.58, pose=2.0, morph=.50, long=54, quad=14, tri=6, warp=66, run=3, least=2.0, face=.45, most=2.9, grid=.62)}
CALM = {'frill': 1.9, ('headdress', 'frill'): 1.0, 'dress': 1.4, 'sleeve': 1.3, 'apron': 1.3, 'plain': 1.2, 'corset': 1.2}      # 격자로 지은 옷에서 재질마다 곱하는 배율: 넓고 완만한 천과 잔물결은 1px 쯤 벗어나도 눈에 띄지 않음
CLOTH = {'dress', 'apron', 'socks', 'shoes', 'headdress', 'chest', 'skirtRibbons', 'base'}      # 앞뒷면이 있는 얇은 천이 든 파츠
_lib = None


def engine():
    global _lib
    import ctypes as C
    if _lib is None: _lib = C.CDLL(here.compiled('src/cxx/slim.cpp', 'g++')); _lib.slim.restype = C.c_long; _lib.project.restype = None
    return _lib


def features(m, w, uvk, L, M, poses, shade):
    """점마다 맞춰야 할 값. 묶음마다 허용 오차를 1 로 맞춰 줌. w: 쓰는 점 번호, uvk: 그림 좌표 1 의 실제 길이, shade: 그늘이 색으로 바뀌는 구간 (가운데, 반폭)"""
    from geo import normals, smooth
    n = m.nrm if m.nrm is not None else normals(m); G = [n[w] / L['nrm'], m.uv[w] * uvk[:, None] / (L['uv'] / 100)]
    if m.col is not None: G.append(m.col[w] / L['col'])
    if m.line is not None: G.append(m.line[w][:, None] / L['line'])
    e, s = shade; f = lambda a: smooth(e - s - .06, e + s + .06, np.asarray(a, float)[w])[:, None] / L['ao']
    for k in ('ao', 'ao2', 'ao3', 'fix'):
        if getattr(m, k, None) is not None: G.append(f(getattr(m, k)))
    for a, b in (getattr(m, 'cast', None) or {}).values(): G += [f(a), f(b)]
    if getattr(m, 'neck', None) is not None: G.append(np.asarray(m.neck, float)[w].reshape(len(w), -1) / .06)
    if getattr(m, 'sway', None) is not None: r = np.ptp(m.sway) or 1; G.append(np.asarray(m.sway, float)[w].reshape(len(w), -1) / max(r * .06, 1e-6))
    gm = len(G)                                              # 여기부터 표정과 자세 (near 로 함께 조이는 묶음)
    for d in m.morph.values(): G.append(d[w] / (L['morph'] / 100))
    if poses is not None and getattr(m, 'bi', None) is not None:
        import rig
        for M_ in poses: G.append((rig.deform(m.v[w], m.bi[w], m.bw[w], M_)) / (L['pos'] * L['pose'] / 100))
    return np.concatenate(G, 1).astype(np.float32), np.r_[0, np.cumsum([g.shape[1] for g in G])].astype(np.int32), gm


def mates(m, T, tv, nv):
    """좌우로 짝이 되는 점. 대부분이 짝을 이루는 메시만 (머리카락처럼 일부러 다르게 만든 것은 None)"""
    from scipy.spatial import cKDTree
    p = np.zeros((nv, 3)); p[tv.reshape(-1)] = m.v[T.reshape(-1)]; t = cKDTree(p); d, i = t.query(p * [-1, 1, 1]); ok = (d < 6e-4) & (i[i] == np.arange(nv)); return np.where(ok, i, -1) if ok.mean() > .8 else None


def twins(m, T, tv, nv, gn, far=.065):
    """얇은 천의 겉면과 안쪽 면에서 서로 마주 보는 점의 짝 (-1: 없음). 짝은 늘 함께 접어서 두 면이 나란히 남음"""
    import trimesh
    from scipy.spatial import cKDTree
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    p = np.zeros((nv, 3)); n = np.zeros((nv, 3)); p[tv.reshape(-1)] = m.v[T.reshape(-1)]; np.add.at(n, tv.reshape(-1), gn[T.reshape(-1)]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    e = np.concatenate([tv[:, [0, 1]], tv[:, [1, 2]], tv[:, [2, 0]]]); l = np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1); el = np.bincount(e.ravel(), np.repeat(l, 2), nv) / np.maximum(np.bincount(e.ravel(), minlength=nv), 1)
    R = RayMeshIntersector(trimesh.Trimesh(m.v, T, process=False)); loc, ri, ti = R.intersects_location(p - n * 3e-4, -n, multiple_hits=False); h = np.linalg.norm(loc - p[ri], axis=1); ok = ((R.mesh.face_normals[ti] * -n[ri]).sum(1) > .3) & (h < far); ri, loc, h = ri[ok], loc[ok], h[ok]
    d, c = cKDTree(p).query(loc, k=6); good = ((n[c] * n[ri][:, None]).sum(2) < -.3) & (d < .62 * el[ri][:, None] + .002) & (c != ri[:, None]); d = np.where(good, d, 9.0); j = d.argmin(1); tw = np.full(nv, -1); k = d[np.arange(len(j)), j] < 8; tw[ri[k]] = c[np.arange(len(j)), j][k]
    return np.where((tw >= 0) & (tw[tw] == np.arange(nv)), tw, -1)


def slim(m, level='web', scale=1.0, poses=None, mats=None, target=0, log=False, near=None, pair=False, hold=None, **over):
    """줄인 메시. scale: 파츠마다 허용 오차 배율 (숫자 또는 점마다), near: 자리 오차에만 곱하는 배율 (겹친 천이 비집고 나오는 곳을 조일 때), pair: 얇은 천의 앞뒷면을 늘 함께 접음, hold: 빼지 않을 점"""
    import ctypes as C
    from geo import Mesh, normals
    L = dict(LEVEL[level], **over); T, tv, opp, keep, bad = topo(m); tm = np.zeros(len(T), int) if getattr(m, 'tm', None) is None else np.asarray(m.tm)[keep]
    assert bad == 0 and (opp >= 0).all(), (m.name, '닫히지 않은 메시'); F, Mt, src = quads(m, T, tv, opp, tm)
    nf = len(F); fn = np.array([len(f) for f in F], np.int32); fw = np.array([list(f) + [-1] * (4 - len(f)) for f in F]); fv = np.array([list(f) + [-1] * (4 - len(f)) for f in Mt], np.int32); fm = tm[np.array(src)].astype(np.int32)
    # 모서리: (점, 재질, 이어진 점) 이 같으면 하나
    ok = fw >= 0; key = np.stack([fw[ok], np.repeat(fm[:, None], 4, 1)[ok], fv[ok]], 1); uq, inv = np.unique(key, axis=0, return_inverse=True); fc = np.full(fw.shape, -1, np.int32); fc[ok] = inv.reshape(-1); w = uq[:, 0]; nc = len(uq)
    par = np.arange(nc)
    def find(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for f in range(nf):
        a = find(fc[f, 0])
        for k in range(1, fn[f]): par[find(fc[f, k])] = a
    ch = np.array([find(x) for x in range(nc)], np.int32)
    # 그림 좌표 1 의 실제 길이 (재질마다)
    P = m.v[T]; a3 = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1); uvk = np.zeros(nc)
    if m.uv is None: m.uv = np.zeros((len(m.v), 2))
    U = m.uv[T]; a2 = np.abs((U[:, 1, 0] - U[:, 0, 0]) * (U[:, 2, 1] - U[:, 0, 1]) - (U[:, 1, 1] - U[:, 0, 1]) * (U[:, 2, 0] - U[:, 0, 0]))
    for i in np.unique(tm): q = (tm == i) & (a2 > 1e-12); uvk[uq[:, 1] == i] = np.sqrt(a3[q].sum() / a2[q].sum()) if q.any() else 0
    gn = normals(Mesh(m.v, None, T)); e = {}
    if mats is not None and getattr(m, 'mats', None): e = mats.get(m.mats[0], {}).get('extras', {})
    F_, go, gm = features(m, w, uvk, L, mats, poses, (e.get('aoE', .42), e.get('aoS', .14)))
    sc = np.asarray(scale, float)[w] if np.ndim(scale) else np.full(nc, float(scale)); nr = np.ones(nc) if near is None else np.asarray(near, float)[w]; tol = sc * L['pos'] / 100 * nr; nv = tv.max() + 1; lock = np.zeros(nv, np.uint8)
    if hold is not None: lock[uq[np.asarray(hold)[w], 2]] = 1
    d = lambda a, t: np.ascontiguousarray(a, t).ctypes.data_as(C.POINTER({np.float64: C.c_double, np.float32: C.c_float, np.int32: C.c_int, np.uint8: C.c_ubyte}[t]))
    p_, on_, tol_, sc_, nr_, F2, go_, ch_, fn_, fv_, fc_, fm_, fd_ = (np.ascontiguousarray(a, t) for a, t in ((m.v[w], np.float64), (gn[w], np.float64), (tol, np.float64), (sc, np.float64), (1 / nr ** 2, np.float64), (F_, np.float32), (go, np.int32), (ch, np.int32), (fn, np.int32), (fv, np.int32), (fc, np.int32), (fm, np.int32), (np.zeros(nf), np.int32)))
    tw = np.ascontiguousarray(twins(m, T, tv, nv, gn), np.int32) if pair else None
    mi = mates(m, T, tv, nv); mi_ = None if mi is None else np.ascontiguousarray(mi, np.int32)
    par_ = np.array([L['long'] / 100, L['quad'], L['tri'], L['warp'], L['run'], target, L.get('least', 0), L.get('tidy', 1), L.get('flat', 1)], float); st = np.zeros(8); so, sw = np.zeros((nc, 3), np.int32), np.zeros((nc, 3))
    n = engine().slim(C.c_int(nc), d(p_, np.float64), d(on_, np.float64), d(tol_, np.float64), d(sc_, np.float64), d(nr_, np.float64), C.c_int(gm), d(F2, np.float32), C.c_int(F2.shape[1]), C.c_int(len(go) - 1), d(go_, np.int32), d(ch_, np.int32), C.c_int(int(nv)), None if mi_ is None else d(mi_, np.int32), None if tw is None else d(tw, np.int32), d(lock, np.uint8), C.c_int(nf),
                 d(fn_, np.int32), d(fv_, np.int32), d(fc_, np.int32), d(fm_, np.int32), d(fd_, np.int32), d(par_, np.float64), C.c_int(int(log)), d(st, np.float64), d(so, np.int32), d(sw, np.float64))
    area = np.zeros(len(m.v)); np.add.at(area, T.reshape(-1), np.repeat(a3 / 6, 3)); r = settle(rebuild(m, w, fn_[:n], fc_[:n], fm_[:n], fd_[:n]), m, w, so, sw, area[w])
    return r, dict(면=(len(T), int(st[4])), 사각형=float((fn_[:n] == 4).sum() * 2 / max(st[4], 1)), 한도대비=float(st[0]), 최대px=float(st[1] * 100), 평균px=float(st[2] * 100))


def rebuild(m, w, fn, fc, fm, fd):
    """남은 면으로 메시를 다시 만듦. 사각형은 잇달은 삼각형 둘 (a, b, c), (a, c, d)"""
    # 사각형의 대각선이 다른 변과 같은 두 점을 이으면 (겹친 변) 반대쪽으로 나눔
    pid = np.unique(np.round(m.v[w] * Q).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1); fd = fd.copy(); E = {}
    key = lambda a, b: (min(pid[a], pid[b]), max(pid[a], pid[b]))
    for f in range(len(fn)):
        for k in range(fn[f]): e = key(fc[f, k], fc[f, (k + 1) % fn[f]]); E[e] = E.get(e, 0) + 1
    J = np.nonzero(fn == 4)[0]; two = {f: (key(fc[f, 0], fc[f, 2]), key(fc[f, 1], fc[f, 3])) for f in J}
    for f in sorted(J, key=lambda f: sum(e not in E for e in two[f])):                  # 고를 수 있는 대각선이 하나뿐인 칸부터
        if two[f][fd[f]] in E and two[f][fd[f] ^ 1] not in E: fd[f] ^= 1
        e = two[f][fd[f]]; E[e] = E.get(e, 0) + 1
    T, tm = [], []; o = np.lexsort((np.arange(len(fn)), fm))
    for f in o:
        c = [int(w[x]) for x in fc[f, :fn[f]]]
        if len(c) == 4 and fd[f] == 1: c = c[1:] + c[:1]
        T.append(c[:3]); tm.append(fm[f])
        if len(c) == 4: T.append([c[0], c[2], c[3]]); tm.append(fm[f])
    T = np.array(T); use, inv = np.unique(T, return_inverse=True); nv = len(m.v); r = m.copy()
    if r.nrm is None:
        from geo import normals
        r.nrm = normals(m)
    for k, x in list(m.__dict__.items()):
        if isinstance(x, np.ndarray) and x.shape[:1] == (nv,) and k not in ('q', 't', 'tm'): setattr(r, k, (r.nrm if k == 'nrm' else x)[use].copy())
    r.nrm = r.nrm if len(r.nrm) == len(use) else r.nrm[use]; r.morph = {k: d[use] for k, d in m.morph.items()}; r.q = np.zeros((0, 4), np.int64); r.t = inv.reshape(-1, 3).astype(np.int64)
    if getattr(m, 'cast', None): r.cast = {k: tuple(np.asarray(a)[use] for a in v) for k, v in m.cast.items()}
    if getattr(m, 'tm', None) is not None: r.tm = np.array(tm)
    r.src = use; return r                                     # src: 원래 점 번호


def settle(r, m, w, so, sw, area, keep=.12):
    """남은 점의 법선과 그늘을, 둘레의 빠진 점까지 고르게 닮도록 다시 정함 (가장 가까운 점 하나의 값을 그대로 쓰면 잔주름의 값이 얼룩처럼 남음)"""
    from scipy.sparse import coo_matrix, diags
    from scipy.sparse.linalg import splu
    from geo import normals, unit
    at = np.full(len(m.v), -1); at[r.src] = np.arange(len(r.src)); c = at[w[so]]; ok = (c >= 0).all(1); n = len(r.src); i = np.nonzero(ok)[0]; k = len(i); area = np.maximum(area[i], 1e-9)
    A = coo_matrix((sw[i].reshape(-1), (np.repeat(np.arange(k), 3), c[i].reshape(-1))), shape=(k, n)).tocsr(); W = diags(area); d = np.asarray(A.T @ area).reshape(-1) + 1e-12; lu = splu((A.T @ W @ A + diags(d * keep)).tocsc())
    fit = lambda y, y0: lu.solve(np.asarray(A.T @ (area[:, None] * y)) + (d * keep)[:, None] * y0)
    N = m.nrm if m.nrm is not None else normals(m); q = fit(N[w[i]], r.nrm); good = (q * r.nrm).sum(1) > .3 * np.linalg.norm(q, axis=1); r.nrm = np.where(good[:, None], unit(q), r.nrm)
    def one(y, y0): y, y0 = (np.asarray(a, float) for a in (y, y0)); return np.clip(fit(y[w[i]][:, None], y0[:, None])[:, 0], min(y.min(), 0), max(y.max(), 1)).astype(y0.dtype)
    for a in ('ao', 'ao2', 'ao3', 'fix'):
        if getattr(m, a, None) is not None: setattr(r, a, one(getattr(m, a), getattr(r, a)))
    if getattr(m, 'cast', None): r.cast = {a: tuple(one(x, y) for x, y in zip(m.cast[a], r.cast[a])) for a in m.cast}
    return r


def looseness(m, pid, level='web'):
    """점마다 허용 오차 배율: 스스로 가려진 안쪽, 안감, 머리카락 밑의 뒤통수, 속바지 장식은 넉넉하게"""
    from geo import smooth
    L = LEVEL[level]; near = L['face'] / L['pos']; n = len(m.v); s = np.ones(n) if getattr(m, 'ao2', None) is None else 1 + 1.3 * smooth(.45, .18, np.asarray(m.ao2, float)); T = m.tri(); tm = np.asarray(m.tm) if getattr(m, 'tm', None) is not None else np.zeros(len(T), int); names = getattr(m, 'mats', None) or [m.mat]; hid = np.zeros(n, bool)
    for i, nm in enumerate(names):
        k = np.zeros(n, bool); k[T[tm == i]] = True
        if nm == 'lining': s[k] = np.maximum(s[k], 2.4)
        elif pid == 'base' and nm in ('frill', 'ribbon'): s[k] *= CALM.get(nm, 1.0); hid |= k      # 원피스 속의 장식 (살과 천은 quilt 가 줄을 정함)
        elif getattr(m, 'lat', None) and pid in CLOTH: s[k] *= CALM.get((pid, nm), CALM.get(nm, 1.0))
    if pid in ('eyeWhite', 'iris', 'lashes', 'brows', 'mouth'): s = np.full(n, near * (.45 if pid == 'iris' else .9))      # 눈과 입은 가장 가까이서 보는 곳. 눈동자의 둥근 테는 더
    if pid == 'hairBack':
        import hair
        from geo import CH, CHIN, H, NECK_D, unit
        x, y, d = m.v[:, 0] * 100, CHIN + (CH - m.v[:, 1]) * 100, NECK_D - m.v[:, 2] * 100; o = unit(np.stack([x / np.maximum(hair.EX(y), 1) ** 2, 0 * x, -(d - hair.EC(y)) / np.maximum(hair.ED(y), 1) ** 2], 1)); s = np.maximum(s, 1 + .8 * smooth(.05, -.5, (m.nrm * o).sum(1))) * (1 - .42 * smooth(440, 500, y))      # 늘어진 끝은 허공에 뜬 윤곽이라 조금 더 자세히
        if level != 'web': s = s * .85                      # 테두리 선이 가닥마다 그려져 각이 더 잘 보임
    if pid not in FACE: s = np.minimum(s, dict(web=.022, mmd=.032, vrc=.045)[level] * np.where(hid, 2.3, 1) * np.sqrt(patch(m)) * 100 / L['pos'])      # 단추처럼 작은 조각은 크기에 맞춰 (지름 12px 이면 0.25~0.5px 까지). hid: 치마 속의 장식은 덜 자세히
    if pid in ('bangC', 'bangL', 'bangR', 'sideL', 'sideR'): s = s * dict(web=.62, mmd=.55, vrc=.65)[level]      # 얼굴 둘레라 가장 가까이서 봄
    if pid == 'ahoge': s = s * .22                            # 바보털은 허공에 뜬 둥근 윤곽이라 각이 잘 보임
    if pid == 'shoes' and level == 'vrc': s = s * .85         # 1.0 이면 갑피의 입구 선이 톱니처럼 됨
    s = np.minimum(s, L['most'] / L['pos'])                  # 어디서든 옷 두께(2~3px)를 넘게 벗어나지 않음
    return s


def patch(m):
    """점마다 그 점이 든 같은 재질 조각의 넓이 (여럿이면 가장 작은 것)"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    T = m.tri(); tm = np.zeros(len(T), int) if getattr(m, 'tm', None) is None else np.asarray(m.tm); p = np.unique(np.round(m.v * Q).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)[T]; a = np.linalg.norm(np.cross(m.v[T[:, 1]] - m.v[T[:, 0]], m.v[T[:, 2]] - m.v[T[:, 0]]), axis=1) / 2; o = np.full(len(m.v), 1e9)
    for i in np.unique(tm): k = tm == i; q = p[k]; n = p.max() + 1; c = connected_components(coo_matrix((np.ones(len(q) * 2), (np.r_[q[:, 0], q[:, 1]], np.r_[q[:, 1], q[:, 2]])), shape=(n, n)), directed=False)[1][q[:, 0]]; A = np.bincount(c, a[k]); np.minimum.at(o, T[k].reshape(-1), np.repeat(A[c], 3))
    return o


def skin(P):
    """모든 파츠를 한 덩어리로 (겹침 검사용): 점, 면, 면마다 파츠 번호"""
    V, F, O, a = [], [], [], 0
    for i, m in enumerate(P): t = m.tri(); V.append(m.v); F.append(t + a); O.append(np.full(len(t), i)); a += len(m.v)
    return np.concatenate(V), np.concatenate(F), np.concatenate(O)


UP = .03                                                    # 면에서 이만큼 띄운 자리에서 안쪽으로 광선을 쏘아 봄 (단위)


def top(va, FA, OA):
    """정밀 모델의 한 자세에서 맨 위에 보이는 면들(표본은 면의 한가운데)과, 그 바로 밑 6px 안의 다른 면까지의 거리 -> 면 번호, 열쇠(표본 번호 * 파츠 수 + 파츠), 거리. 줄인 모델과 상관없어 웹과 MMD 가 함께 씀"""
    import trimesh
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    K = OA.max() + 1; RA = RayMeshIntersector(trimesh.Trimesh(va, FA, process=False)); p, fn, l = mid(va, FA); i = np.nonzero((l > 1e-9) & ~RA.intersects_any(p + fn * 2e-4, fn))[0]; i = i[RA.intersects_first(p[i] + fn[i] * UP, -fn[i]) == i]      # 위가 비어 있는 자리만
    loc, ri, ti = RA.intersects_location(p[i] - fn[i] * 1e-4, -fn[i], multiple_hits=True); s = np.linalg.norm(loc - p[i][ri], axis=1); k = s < .06; key, at = np.unique(ri[k] * K + OA[ti[k]], return_inverse=True); g = np.full(len(key), 9.0); np.minimum.at(g, at, s[k]); return i, key, g


def mid(v, F):
    """면마다 (한가운데, 법선, 넓이의 두 배)"""
    t = v[F]; n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); l = np.linalg.norm(n, axis=1); return t.mean(1), n / np.maximum(l, 1e-12)[:, None], l


def poke(A, B, V0=None, V1=None, up=UP, seen=None):
    """줄이기 전(A)에는 맨 위에 보이던 자리인데, 줄인 뒤(B)에는 그 위로 다른 천이나 제 뒷면이 비집고 나온 곳. V0, V1: 다른 자세의 점 (없으면 기본 자세)
    seen: 정밀 모델에서 맨 위에 보이는 면 번호 (top 이 준 것. 없으면 여기서 찾음)
    -> 보이던 쪽의 파츠와 자리, 비집고 나온 쪽의 파츠와 자리, 두 쪽이 저마다 지켜야 할 거리 (더하면 원래 두 면 사이의 0.8)"""
    import trimesh
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    a, FA, OA = skin(A); b, FB, OB = skin(B); a, b = (a if V0 is None else V0), (b if V1 is None else V1); ray = lambda v, f: RayMeshIntersector(trimesh.Trimesh(v, f, process=False)); RB = ray(b, FB)
    p, n, l = mid(a, FA); NB = np.cross(b[FB[:, 1]] - b[FB[:, 0]], b[FB[:, 2]] - b[FB[:, 0]])      # 표본: 원래 면의 한가운데
    i = top(a, FA, OA)[0] if seen is None else seen; o, d = p[i] + n[i] * up, -n[i]          # 위가 비어 있는 자리만
    f = RB.intersects_first(o, d); c = np.nonzero((f >= 0) & ~((OB[f] == OA[i]) & ((NB[f] * d).sum(1) < 0)))[0]
    if not len(c): return np.zeros(0, int), np.zeros((0, 3)), np.zeros(0, int), np.zeros((0, 3)), np.zeros((0, 2))
    loc, ri, ti = RB.intersects_location(o[c], d[c], multiple_hits=True); s = np.linalg.norm(loc - o[c][ri], axis=1); own = (OB[ti] == OA[i[c]][ri]) & ((NB[ti] * d[c][ri]).sum(1) < 0) & (s < up * 2)
    first = np.full(len(c), 9.0); np.minimum.at(first, ri[own], s[own]); h = np.full(len(c), 9.0); np.minimum.at(h, ri, s); w = (first < 8) & (first - h > 1.5e-4)
    loc, ri, ti = ray(a, FA).intersects_location(p[i[c]] + d[c] * 1e-4, d[c], multiple_hits=True); s = np.linalg.norm(loc - p[i[c]][ri], axis=1); same = OA[ti] == OB[f[c]][ri]; g = np.full(len(c), 9.0); np.minimum.at(g, ri[same], s[same]); w &= (g > .003) & (g < .06)      # 원래 바로 밑에 있던 면이 올라온 것만 (맞닿아 만나는 금과, 옆 가장자리가 조금 옮겨 앉은 것은 뺌)
    q = c[w]; mine, his = np.abs(up - first[w]), np.abs(up - h[w] + g[w]); k = .8 * g[w] / np.maximum(mine + his, 1e-9); return OA[i[q]], p[i[q]], OB[f[q]], p[i[q]] + d[q] * g[w][:, None], np.c_[mine * k, his * k]


def nudge(B, ids, poses, cap, VA, FA, OA, T, rounds=14, margin=.0012, say=False):
    """줄인 뒤 다른 천이 비집고 나온 자리를, 면을 늘리지 않고 점을 조금 옮겨서 없앰: 위에 있어야 할 면의 점은 바깥으로, 비집고 나온 면의 점은 안으로. 자세마다 되풀이. cap: 한 점이 옮겨질 수 있는 거리(단위), margin: 띄울 거리
    VA, FA, OA, T: 정밀 모델의 자세마다의 점, 면, 면의 파츠, top 의 결과. 자세 하나하나는 서로 상관없으므로 여러 프로세스로 나눠 계산하고, 옮길 양은 자세의 차례대로 모음 (차례가 바뀌면 결과가 달라짐)"""
    import rig, trimesh
    from geo import normals, unit
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    b0, FB, OB = skin(B); at = np.cumsum([0] + [len(m.v) for m in B]); fixed = np.array([i in FACE for i in ids]); N = np.concatenate([m.nrm if m.nrm is not None else normals(m) for m in B]); w = np.unique(np.round(b0 * Q).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1); cnt = np.bincount(w)
    # 얇은 천: 마주 보는 겹의 점도 함께 옮김
    mates_ = np.full(len(b0), -1); [mates_.__setitem__(slice(at[k], at[k + 1]), np.where(m.pal >= 0, m.pal + at[k], -1)) for k, m in enumerate(B) if getattr(m, 'pal', None) is not None]
    thick = np.zeros(len(b0)); k = np.nonzero(mates_ >= 0)[0]; g = b0[k] - b0[mates_[k]]; l = np.linalg.norm(g, axis=1); k, g, l = k[l > 1e-4], g[l > 1e-4], l[l > 1e-4]; ok = (g * N[k]).sum(1) > .2 * l; k, g, l = k[ok], g[ok], l[ok]
    N = N.copy(); N[k] = g / l[:, None]; thick[k] = l        # 얇은 천은 두께 방향으로만 밈 (가장자리 점의 법선은 옆을 향해, 그대로 밀면 윤곽이 들쭉날쭉해짐). thick: 처음 두께
    tris = [None] + [q for q in poses]; b = b0.copy(); hist = []; hand, sleeve, finger = limbs(B); alone = lambda i, j: (hand[FB[i, 0]] & ~sleeve[FB[j, 0]]) | (hand[FB[j, 0]] & ~sleeve[FB[i, 0]])      # 손과 소매 아닌 것의 짝. 손가락끼리도 뺌: 시험 자세에서 손가락이 서로 파고들 때 손가락 사이의 점이 밀림. 소매와의 짝에서도 손가락(finger)은 그대로 두고 소매만 밂. 손목과 손등은 프릴에 가려지므로 소매와 반씩 옮김 (소매만 다 밀면 프릴의 두 겹이 뒤집힘)
    ray = lambda v, f: RayMeshIntersector(trimesh.Trimesh(v, f, process=False)); K = len(B)
    def ready(z):
        i, key, g = T[z]; p, fn, _ = mid(VA[z], FA); M_ = tris[z]; return OA[i], p[i] + fn[i] * UP, -fn[i], key, g, N if M_ is None else np.concatenate([rig.deform_n(N[at[k]:at[k + 1]], m.bi, m.bw, M_) for k, m in enumerate(B)])
    R = [ready(z) for z in range(len(tris))]                 # 자세마다 한 번만

    def one(a):
        """자세 하나에서 -> 비집고 나온 표본의 수, [(면의 세 점, 옮길 양)] 위에 있어야 할 면과 비집고 나온 면"""
        z, b = a; M_ = tris[z]; vb = b if M_ is None else np.concatenate([rig.deform(b[at[k]:at[k + 1]], m.bi, m.bw, M_) for k, m in enumerate(B)]); out = []
        own, o, d, key, g, nb = R[z]; RB = ray(vb, FB); NB = np.cross(vb[FB[:, 1]] - vb[FB[:, 0]], vb[FB[:, 2]] - vb[FB[:, 0]]); f = RB.intersects_first(o, d); c = np.nonzero((f >= 0) & ~((OB[f] == own) & ((NB[f] * d).sum(1) < 0)))[0]
        if not len(c): return 0, out
        loc, ri, ti = RB.intersects_location(o[c], d[c], multiple_hits=True); s = np.linalg.norm(loc - o[c][ri], axis=1); mine = (OB[ti] == own[c][ri]) & ((NB[ti] * d[c][ri]).sum(1) < 0) & (s < UP * 2); od = np.lexsort((s, ri))
        fm = np.full(len(c), -1); sm = np.full(len(c), 9.0); fh = np.full(len(c), -1); sh = np.full(len(c), 9.0)
        for j in od[::-1]: fh[ri[j]], sh[ri[j]] = j, s[j]
        for j in od[::-1]:
            if mine[j]: fm[ri[j]], sm[ri[j]] = j, s[j]
        y = c * K + OB[ti[np.maximum(fh, 0)]]; j = np.minimum(np.searchsorted(key, y), len(key) - 1); gap = np.where(key[j] == y, g[j], 9.0) if len(key) else np.full(len(c), 9.0); q = np.nonzero((fm >= 0) & (sm < 8) & (sm - sh > 1.5e-4) & (gap > .003) & (gap < .06) & ~alone(ti[np.maximum(fm, 0)], ti[np.maximum(fh, 0)]))[0]      # 원래 바로 밑에 있던 면이 올라온 것만. 손은 소매 말고는 어떤 천 속에도 있지 않으므로, 어떤 자세에서 치마에 닿았다고 손가락을 밀면 안 됨
        for (j, sg) in ((fm, 1.0), (fh, -1.0)):
            e = j[q]; F3 = FB[ti[e]]; P = loc[e]; u = ti[(fh if sg > 0 else fm)[q]]; ok = ~fixed[OB[ti[e]]] & ~finger[F3[:, 0]]; oth = fixed[OB[u]] | finger[FB[u, 0]]; amt = (sm[q] - sh[q] + margin) * np.where(oth, 1.0, .5) * ok
            bc = bary(P, vb[F3[:, 0]], vb[F3[:, 1]], vb[F3[:, 2]]); al = -(nb[F3] * d[c[q]][:, None]).sum(2); bc = bc * (np.abs(al) > .25); den = (bc ** 2 * np.abs(al)).sum(1); mv = np.where(den[:, None] > 1e-6, bc / np.maximum(den, 1e-6)[:, None], 0) * (amt * sg)[:, None] * np.sign(al)
            out.append((F3, np.clip(mv, -.012, .012)))
        return len(q), out
    pool = memo.fork(one, len(tris)) if here.JOBS > 1 else None
    for it in range(rounds):
        D = np.zeros(len(b)); n = 0; todo = [(z, b) for z in range(len(tris))]
        for k_, out in (pool.imap(memo._go, todo) if pool else map(one, todo)):
            n += k_
            for F3, mv in out: r = np.abs(mv) > np.abs(D[F3]); [np.put(D, F3[r[:, k], k], mv[r[:, k], k]) for k in range(3)]
        hist.append(n)
        if say: print('   밀기', it, n, flush=True)
        if n <= 5: break
        V = N * D[:, None]; k = mates_ >= 0; big = np.zeros(len(b), bool); big[k] = (np.abs(D[mates_[k]]) > np.abs(D[k])) & ((V[k] * V[mates_[k]]).sum(1) >= 0); V[big] = V[mates_[big]]      # 마주 보는 점은 더 많이 옮겨지는 쪽을 따라감 (두 겹이 서로 뚫어 벌어지는 중이면 그대로)
        L = np.linalg.norm(V, axis=1); o = np.lexsort((L, w)); last = np.r_[np.nonzero(np.diff(w[o]))[0], len(o) - 1]; V = V[o[last]][w]      # 같은 자리의 점은 함께
        x = b + V - b0; L = np.linalg.norm(x, axis=1); b = b0 + x * np.minimum(1, np.where(finger, 0, cap) / np.maximum(L, 1e-9))[:, None]
        i = np.nonzero(k)[0]; j = mates_[i]; g = thick[i] * .6 - ((b[i] - b[j]) * N[i]).sum(1); f = (thick[i] > 0) & (g > 0); b[i[f]] += N[i[f]] * (g[f] * .5)[:, None]      # 두께가 6할 아래로 눌리면 두 겹을 다시 벌림 (앞뒤 면이 뒤집히지 않게)
    if pool: pool.terminate()
    for k, m in enumerate(B): m.v = b[at[k]:at[k + 1]].copy()
    return hist


def strip(m):
    """nudge 가 정밀 모델에서 보는 것만: 점, 면, 뼈 무게"""
    from geo import Mesh
    r = Mesh(m.v, None, m.tri()); r.bi, r.bw = m.bi, m.bw; return r


def sight(A, poses):
    """정밀 모델의 기본 자세와 자세마다 -> 점들, 면, 면의 파츠, 보이는 자리(top)"""
    import rig
    a, FA, OA = skin(A); VA = [a] + [np.concatenate([rig.deform(m.v, m.bi, m.bw, M_) for m in A]) for M_ in poses]; return VA, FA, OA, memo.many([(top, (v, FA, OA)) for v in VA])


def _push(A, B, ids, poses, cap):
    """nudge 를 저장해 두고 쓸 수 있게 -> 옮긴 점들, 기록"""
    h = nudge(B, ids, poses, cap, *sight(A, poses)); return [m.v for m in B], h


def limbs(B):
    """(손의 점, 소매와 팔의 점, 손가락의 점): 뼈 무게로 가름. 점을 밀 때(nudge)만 씀"""
    import rig
    K = rig.Skin(); nm = [b.name.split('.')[0].rstrip('123') for b in K.bones]; own = lambda *n: np.isin(nm, n); G = own('thumb', 'index', 'middle', 'ring', 'little'); H, S = G | own('hand'), own('arm', 'elbow'); f = lambda q: np.concatenate([(m.bw * q[m.bi]).sum(1) > .5 for m in B]); return f(H), f(S), f(G)


def bary(p, a, b, c):
    """삼각형 안의 무게중심 좌표"""
    u, v, w = b - a, c - a, p - a; d = lambda x, y: (x * y).sum(1); uu, uv, vv, wu, wv = d(u, u), d(u, v), d(v, v), d(w, u), d(w, v); q = np.maximum(uu * vv - uv * uv, 1e-20); s, t = (vv * wu - uv * wv) / q, (uu * wv - uv * wu) / q; return np.clip(np.stack([1 - s - t, s, t], 1), 0, 1)


def asis(m):
    """고른 격자로 지은 몸과 얼굴: 칸 수를 지을 때 정했으므로 줄이지 않고 그대로 씀"""
    import copy
    from geo import normals
    r = copy.copy(m); T = m.tri(); tm = np.zeros(len(T), int) if getattr(m, 'tm', None) is None else np.asarray(m.tm); o = np.argsort(tm, kind='stable'); r.v, r.q, r.t = m.v.copy(), np.zeros((0, 4), np.int64), T[o].astype(np.int64); r.src = np.arange(len(m.v))
    if getattr(m, 'tm', None) is not None: r.tm = tm[o]
    if r.nrm is None: r.nrm = normals(m)
    return r, dict(면=(len(T), len(T)), 사각형=1.0, 한도대비=0.0, 최대px=0.0, 평균px=0.0)


def _one(a):
    """(다른 프로세스에서) 메시 하나 줄이기"""
    import audit
    m, level, s, near, M, over, like = a
    import lattice
    if getattr(m, 'asis', None): return asis(m)
    if getattr(m, 'quilt', None) and not getattr(m, 'lat', None):      # 몸: 판마다 정해 둔 줄만 남김
        import quilt
        r = quilt.thin(m, level); assert audit.edges(audit.weld(r)) == (0, 0), (m.name, level, '닫힘이 깨짐'); n = len(r.tri()); return r, dict(면=(len(m.tri()), n), 사각형=1.0, 한도대비=0.0, 최대px=0.0, 평균px=0.0)
    two = lattice.split(m) if getattr(m, 'lat', None) else None
    if two is not None:                                      # 몸: 살과 천은 조각보(quilt), 그 위의 프릴·끈·리본·손발톱은 저마다 격자로
        a, ia, b, ib = two; cutn = lambda x, i: x if x is None or np.ndim(x) == 0 else np.asarray(x)[i]; ra, sa = _one((a, level, cutn(s, ia), cutn(near, ia), M, over, None)); rb, sb = _one((b, level, cutn(s, ib), cutn(near, ib), M, over, None)); ra.src, rb.src = ia[ra.src], ib[rb.src]
        return lattice.merge(ra, rb, m), dict(sb, 면=tuple(x + y for x, y in zip(sa['면'], sb['면'])), 한도대비=max(sa['한도대비'], sb['한도대비']), 최대px=max(sa['최대px'], sb['최대px']))
    if getattr(m, 'lat', None):                              # 격자로 지은 조각: 줄을 통째로만 뺌
        r, st = lattice.shrink(m, level, s, poses=_PO, mats=M, near=near, like=like, **{k: v for k, v in over.items() if k != 'pair'}); assert audit.edges(audit.weld(r)) == (0, 0), (m.name, '닫힘이 깨짐'); return r, st
    r, st = slim(m, level, s, poses=_PO, mats=M, near=near, **over)
    if audit.edges(audit.weld(r)) != (0, 0):
        for t in range(6):                                   # 드물게 두 칸의 대각선이 겹치면 허용 오차를 조금 바꿔 다시
            r, st = slim(m, level, s * (.97 - .03 * t), poses=_PO, mats=M, near=near, **over)
            if audit.edges(audit.weld(r)) == (0, 0): break
        else: raise AssertionError((m.name, '닫힘이 깨짐'))
    return r, st


def _job(a, po):
    """_one 을 저장해 두고 쓸 수 있게 (시험 자세까지 넘겨받음)"""
    _set(po); return _one(a)


def _set(po):
    global _PO
    _PO = po


def all(P, level, M, poses='data/slim_pose.npy', rounds=4, say=False, pairs=('vrc',), few=12, draft=False):
    """모든 파츠를 줄임. 줄이고 나서 기본 자세, 시험 자세, 표정마다 비집고 나온 자리를 찾아 점을 조금 밀어 없애고(nudge), 그래도 남은 자리는 그 둘레만 조여 다시 줄이기를 되풀이.
    mmd, vrc 는 무늬·색·그늘을 정밀 모델에서 그림으로 구우므로(atlas.fine) 얼굴 말고는 그 오차를 보지 않음 (mmd 의 외곽선 굵기는 점마다 담김)
    draft: 고치는 동안 보는 초안. 처음 한 번만 줄이고, 비집고 나온 자리를 찾거나 밀지 않음. 줄인 메시는 저장되어 전체를 만들 때 그대로 씀"""
    PO = np.load(poses).astype(float); A = [m for p in P for m in p['meshes']]; ids = [p['id'] for p in P for m in p['meshes']]; used = {n for m in A for n in getattr(m, 'mats', None) or [m.mat]}; M = {n: dict(extras={k: x for k, x in M[n].get('extras', {}).items() if k in ('aoE', 'aoS')}) for n in sorted(used) if n in M}      # 재질에서 쓰는 것만 넘김 (색을 바꿨다고 다시 줄이지 않게)
    B, fine, text = memo.call(_all, A, ids, level, M, PO, 0 if draft else rounds, say, pairs, few, name='slim'); k = 0
    for p in P:
        for i in range(len(p['meshes'])):
            p['meshes'][i] = B[k]
            if fine[k]: B[k].hi = A[k]                       # 그림을 구울 때 쓸 정밀 메시
            k += 1
    return text


def _all(A, ids, level, M, PO, rounds, say, pairs, few):
    """-> 줄인 메시들, 메시마다 정밀 메시가 필요한지, 요약"""
    import rig
    from scipy.spatial import cKDTree
    S = [looseness(m, i, level) for m, i in zip(A, ids)]; N = [np.ones(len(m.v)) for m in A]; engine()
    px = LEVEL[level]['pos'] / 100; ps = px * LEVEL[level]['pose']; KD = [cKDTree(m.v) for m in A]; B, st = [None] * len(A), [None] * len(A); todo = range(len(A)); free = {} if level == 'web' else dict(uv=1e3, col=1e3, ao=1e3, **({} if level == 'mmd' else dict(line=1e3))); over = [{} if i in FACE else dict(free, pair=i in CLOTH and level in pairs) for i in ids]; cat = lambda f, L: np.concatenate([f(m) for m in L]); fc = [k for k, i in enumerate(ids) if i in FACE]; names = sorted({n for k in fc for n in A[k].morph}); hist = []
    at = {m.name: k for k, m in enumerate(A)}; twin = {k: at[m.name[:-1] + 'L'] for k, m in enumerate(A) if getattr(m, 'lat', None) and m.name.endswith('_R') and m.name[:-1] + 'L' in at}; twin = {k: j for k, j in twin.items() if [G['I'].shape for G in A[k].lat] == [G['I'].shape for G in A[j].lat]}      # 좌우 짝: 왼쪽에서 고른 줄을 오른쪽도 그대로
    turns = [k for k in todo if k not in twin], [k for k in todo if k in twin]      # 왼쪽 먼저
    if not rounds:
        for some in turns:
            some.sort(key=lambda k: -len(A[k].v))
            for k, (r, x) in zip(some, memo.many([(_job, ((A[k], level, S[k], N[k], M, over[k], st[twin[k]]['줄'] if k in twin else None), PO)) for k in some])): B[k], st[k] = r, x
        a, b = (sum(x['면'][i] for x in st) for i in (0, 1)); return B, [bool(x) for x in over], f'면 줄이기({level}) 초안 {a:,} -> {b:,}. 비집고 나온 자리는 아직 밀지 않음'
    base = [None] * len(A); best = None; real = PO[:-4]; pushed = []                              # 실제로 쓰는 자세 (뒤의 넷은 관절을 마구 돌린 자세라 뺌)
    G = [strip(m) for m in A]; VA, FA, OA, T = sight(G, real)
    AF = [A[k] for k in fc]; _, FF, OF = skin(AF); morphed = lambda m, e: m.v + m.morph[e] if e in m.morph else m.v; VF = [np.concatenate([morphed(m, e) for m in AF]) for e in names]; TF = memo.many([(top, (v, FF, OF)) for v in VF])
    for it in range(rounds):
        todo = set(todo); todo |= {j for k, j in twin.items() if k in todo} | {k for k, j in twin.items() if j in todo}
        for k, j in twin.items(): N[k] = N[j] = np.minimum(N[k], N[j])
        old = [x for x in st]
        for some in ([k for k in todo if k not in twin], [k for k in todo if k in twin]):
            some.sort(key=lambda k: -len(A[k].v)); [(B.__setitem__(k, r), st.__setitem__(k, x)) for k, (r, x) in zip(some, memo.many([(_job, ((A[k], level, S[k], N[k], M, over[k], st[twin[k]]['줄'] if k in twin else None), PO)) for k in some]))]
        if say and it: print('  ', '; '.join(f'{A[k].name} ' + ' '.join(f'{x[0]} {x[2][0]}x{x[2][1]}->{y[2][0]}x{y[2][1]}' for x, y in zip(old[k]['조각'], st[k]['조각']) if x[2] != y[2]) for k in sorted(todo) if old[k] and '조각' in old[k]))
        for k in todo: base[k] = B[k].v.copy()
        for m, v in zip(B, base): m.v = v.copy()         # 늘 밀기 전 자리에서 다시 시작 (되풀이할수록 자꾸 멀어지지 않게)
        V, h = memo.call(_push, G, B, ids, real, PUSH[level]); pushed.append(h)      # 조여도 달라진 줄이 없으면 지난번과 같은 결과
        for m, v in zip(B, V): m.v = v
        def note(L, r):                                  # 그래도 남은 자리를 기본 자세의 점 번호로 바꿔 모음
            own, x, by, y, g = r
            for o, z, j in ((own, x, 0), (by, y, 1)):
                for k in np.unique(o): hit.setdefault(L[k], []).append(np.c_[z, g[:, j]][o == k])
            return len(own)
        split = lambda v, L: np.split(v, np.cumsum([len(m.v) for m in L])[:-1]); every = list(range(len(A))); FB = [B[k] for k in fc]
        W = []; R = memo.share(lambda z: poke(A, B, VA[z], None if z == 0 else cat(lambda m: rig.deform(m.v, m.bi, m.bw, real[z - 1]), B), seen=T[z][0]), range(len(VA)))      # 자세마다
        for z, x in enumerate(R):
            hit = {}; n = note(every, x); V = split(VA[z], A)
            if z == 0: hist.append([n, 0]); W.append((hit, KD, 1.0, px))
            else: hist[-1][1] += n; W.append((hit, {k: cKDTree(V[k]) for k in hit}, 1.0, ps))
        n = 0
        for z, x in enumerate(memo.share(lambda z: poke(AF, FB, VF[z], cat(lambda m: morphed(m, names[z]), FB), seen=TF[z][0]), range(len(names)))):      # 표정마다
            hit = {}; n += note(every[:len(fc)], x); V = split(VF[z], AF); W.append(({fc[k]: y for k, y in hit.items()}, {fc[k]: cKDTree(V[k]) for k in hit}, 1.0, px))
        hist[-1].append(n); C = {}
        for h, *_ in W: [C.__setitem__(k, C.get(k, 0) + sum(map(len, z))) for k, z in h.items()]
        todo = {k for k, c in C.items() if c > few + 16 * sum(map(len, W[0][0].get(k, ())))}      # 한두 표본만 걸린 메시는 그대로 둠 (줄 하나를 더 남길 만큼은 아님)
        if say: print(it, sum(len(m.tri()) for m in B), '민 자리', pushed[-1], '남음', hist[-1], '다시', [A[k].name for k in todo], flush=True)
        score = hist[-1][0] * 8 + hist[-1][1] + hist[-1][2] * 8      # 기본 자세에서 보이는 것이 더 나쁨
        if best is None or score < best[0]: best = (score, it, [(m, m.v.copy()) for m in B], list(st))
        if it == rounds - 1 or not todo or it > best[1] or (it and hist[-1][0] <= 3 and hist[-1][1] <= 60): break      # 조였는데 나아지지 않으면 그만
        for h, kd, k_, u in W:
            for k, z in h.items():
                if k in todo: _tight(N[k], kd[k], np.concatenate(z), S[k] * u, k_, low=.45 if getattr(A[k], 'lat', None) else .06)      # 격자는 한 점을 조여도 줄이 통째로 남으므로 덜 조임
    B, st = [m for m, _ in best[2]], best[3]                  # 가장 깨끗했던 판을 씀
    for m, v in best[2]: m.v = v
    a, b = sum(x['면'][0] for x in st), sum(x['면'][1] for x in st)
    return B, [bool(x) for x in over], f"면 줄이기({level}) {a:,} -> {b:,} ({b / a * 100:.0f}%), 가장 많이 벗어난 자리 {max(x['최대px'] for x in st):.2f}px, 비집고 나온 표본(기본/자세/표정) " + ' -> '.join('/'.join(map(str, h)) for h in hist)


def _tight(N, kd, x, tol, k=1.0, rad=.03, low=.06):
    """걸린 자리의 점들만 조임 (자리마다 가장 가까운 셋과 rad 안). 한 번에 적어도 1할은 더, low 배까지만"""
    j = kd.query(x[:, :3], k=3)[1]; t = N * .9 * k
    for a, b, g in zip(j, kd.query_ball_point(x[:, :3], rad), x[:, 3]): z = np.union1d(a, np.asarray(b, int)); N[z] = np.maximum(np.minimum(np.minimum(N[z], t[z]), g * k / tol[z]), low)


FACE = ('face', 'eyeWhite', 'iris', 'lashes', 'brows', 'mouth')


if __name__ == '__main__':
    import pickle, sys, time, mats
    src, level, out = sys.argv[1:4]; P = pickle.load(open(src, 'rb')); n = {m.name: len(m.tri()) for p in P for m in p['meshes']}; t = time.time(); print(all(P, level, mats.table(), say=True))
    for p in P:
        for m in p['meshes']: k = len(m.tri()); print('%-13s %-16s 면 %6d -> %6d (%4.1f%%)' % (p['id'], m.name, n[m.name], k, k / n[m.name] * 100))
    pickle.dump(P, open(out, 'wb')); print('%.0f초' % (time.time() - t))
