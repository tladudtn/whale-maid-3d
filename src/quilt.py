"""조각보: 줄을 맞대어 이은 격자 조각들. 몸처럼 여러 갈래로 나뉘는 모양을, 끊긴 줄이 없는 고른 사각형 칸으로 지음.
줄마다 (묶음, 번호) 이름이 있고 묶음마다 판(web, mmd, vrc)별로 남길 번호를 정해 둠. 줄을 통째로만 빼므로 어느 판이든 칸이 고르고, 이웃 조각과 이어진 채로 줄어듦.
    Q = Quilt(); I = Q.new(점 [줄, 칸, 3]); Q.patch(I, 줄 이름들, 칸 이름들, g='살', mat='skin'); Q.cap(고리, 칸 이름들, …); Q.relax(…); Q.mirror(가운데 점); m = Q.mesh('body')"""
import numpy as np

import lattice
from geo import Mesh, normals, unit

LEVELS = ('web', 'mmd', 'vrc')
KEEP = {}


def lines(name, n, web, mmd, vrc):
    """줄 묶음: n 칸. 판마다 몇 칸으로 고르게 나눌지, 또는 남길 줄 번호"""
    KEEP[name] = {}
    for lv, k in zip(LEVELS, (web, mmd, vrc)):
        i = np.round(np.linspace(0, n, k + 1)).astype(int) if np.ndim(k) == 0 else np.asarray(k, int); assert i[0] == 0 and i[-1] == n and (np.diff(i) > 0).all(), (name, lv); KEEP[name][lv] = set(i.tolist())
    return n


def run(name, a, b): return [(name, i) for i in (range(a, b + 1) if b >= a else range(a, b - 1, -1))]


def _mask(keys, lv): return np.array([k[1] in KEEP[k[0]][lv] for k in keys])


class Quilt:
    def __init__(self): self.x, self.P = np.zeros((0, 3)), []

    def new(self, P):
        """점을 더하고 번호를 돌려줌 (모양은 P 그대로)"""
        P = np.asarray(P, float); i = np.arange(P[..., 0].size).reshape(P.shape[:-1]) + len(self.x); self.x = np.concatenate([self.x, P.reshape(-1, 3)]); return i

    def patch(self, I, r, c, g='', mat='skin'):
        """격자 조각. I: 점 번호 [줄, 칸], r·c: 줄과 칸의 이름, g: 색이 갈리는 묶음 (묶음이 다르면 맞닿는 줄에서 점을 나눠 가짐)"""
        I = np.asarray(I); assert I.shape == (len(r), len(c)), (I.shape, len(r), len(c)); self.P.append(dict(I=I, r=list(r), c=list(c), g=g, mat=mat, cap=False)); return I

    def cap(self, ring, c, g='', mat='skin'):
        """고리(번호, 처음과 끝이 같지 않음)를 사다리 모양의 칸으로 막음"""
        self.P.append(dict(I=np.asarray(ring), r=[], c=list(c), g=g, mat=mat, cap=True))

    def edges(self):
        E = [np.stack([a.reshape(-1), b.reshape(-1)], 1) for p in self.P if not p['cap'] for a, b in ((p['I'][:, 1:], p['I'][:, :-1]), (p['I'][1:], p['I'][:-1]))]
        E = np.sort(np.concatenate(E), 1); return np.unique(E[E[:, 0] != E[:, 1]], axis=0)

    def relax(self, free, surf, n=200, mid=(), lam=.6, w=None, each=4, cell=.01):
        """free 인 점들을 이웃 평균 쪽으로 옮기되 겉면(surf = 0) 위에 머물게 함. mid: x = 0 에 머물 점, w(두 끝 자리) -> 변마다 당기는 힘"""
        from scipy.sparse import coo_matrix
        from body import grad, settle
        free = np.unique(np.asarray(free)); on = np.zeros(len(self.x), bool); on[free] = True; E = self.edges(); E = E[on[E].any(1)]; mid = np.intersect1d(free, np.asarray(mid, int)); im = np.isin(free, mid)
        at = np.full(len(self.x), -1); at[free] = np.arange(len(free)); a, b = np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]]; k = on[a]; a, b = a[k], b[k]
        for i in range(n):
            if i % 25 == 0: v = np.ones(len(a)) if w is None else np.asarray(w(self.x[a], self.x[b]), float); A = coo_matrix((v, (at[a], b)), shape=(len(free), len(self.x))).tocsr(); s = np.asarray(A.sum(1)).ravel()[:, None]
            p = self.x[free]; d = (A @ self.x) / s - p; d[im, 0] = 0
            if surf is not None:
                if i % each == 0: N = unit(grad(surf, p, cell * .5))
                d -= (d * N).sum(1, keepdims=True) * N
            p = p + d * lam
            if surf is not None and i % each == each - 1: p = settle(surf, p, cell, 1)
            p[im, 0] = 0; self.x[free] = p
        if surf is not None: self.x[free] = settle(surf, self.x[free], cell, 5); self.x[mid, 0] = 0

    def mirror(self, mid, tag=''):
        """x = 0 위의 점(mid)은 함께 쓰고 나머지를 좌우로 뒤집어 더함. tag: 뒤집은 쪽 묶음 이름에 붙임. -> 점마다 맞은편 점 번호"""
        mid = np.asarray(mid, int); n = len(self.x); o = np.setdiff1d(np.arange(n), mid); m = np.arange(n); m[o] = n + np.arange(len(o)); self.x[mid, 0] = 0; self.x = np.concatenate([self.x, self.x[o] * [-1, 1, 1]])
        self.P += [dict(p, I=m[p['I']][..., ::-1], c=p['c'][::-1], g=p['g'] + tag) for p in self.P]; return m

    def join(self, o):
        """다른 조각보를 그대로 더함 (이어지지 않은 덩어리)"""
        k = len(self.x); self.x = np.concatenate([self.x, o.x]); self.P += [dict(p, I=p['I'] + k) for p in o.P]; return self

    def orient(self):
        """맞닿은 조각끼리 면이 같은 쪽을 보게 조각째 뒤집고, 이어진 덩어리마다 바깥을 보게 함"""
        D, to = {}, [[] for _ in self.P]
        for k, p in enumerate(self.P):
            I = p['I']; L = [np.r_[I, I[:1]]] if p['cap'] else [I[0], I[-1][::-1], I[:, -1], I[:, 0][::-1]]
            for a in L:
                for x, y in zip(a[:-1].tolist(), a[1:].tolist()):
                    if x == y: continue
                    s = 1 if x < y else -1
                    for j, t in D.get((min(x, y), max(x, y)), []): to[k].append((j, s * t)); to[j].append((k, s * t))
                    D.setdefault((min(x, y), max(x, y)), []).append((k, s))
        sg = {}
        for k in range(len(self.P)):
            if k in sg: continue
            sg[k] = 1; todo, one = [k], [k]
            while todo:
                i = todo.pop()
                for j, t in to[i]:
                    if j not in sg: sg[j] = -sg[i] * t; todo.append(j); one.append(j)
                    else: assert j == i or sg[j] == -sg[i] * t, '면 방향이 맞지 않는 조각'
            if sum(sg[i] * self.fill(self.P[i], self.x[self.P[k]['I'].flat[0]]) for i in one) < 0: sg.update({i: -sg[i] for i in one})
        for k, s in sg.items():
            if s < 0: p = self.P[k]; p['I'], p['c'] = p['I'][..., ::-1], p['c'][::-1]

    def fill(self, p, o):
        """조각이 점 o 와 이루는 부피 (면 방향에 따라 부호가 다름)"""
        x = self.x[p['I']] - o; det = lambda a, b, c: np.einsum('...i,...i', a, np.cross(b, c)).sum()
        if p['cap']: return det(np.broadcast_to(x.mean(0), x.shape), x, np.roll(x, -1, 0))
        a, b, c, d = x[:-1, :-1], x[:-1, 1:], x[1:, 1:], x[1:, :-1]; return det(a, b, c) + det(a, c, d)

    def mesh(self, name):
        """-> Mesh. m.at: 점마다 조각보의 점 번호, m.g: 색 묶음. m.quilt: 판마다 남길 줄 (thin 이 씀)"""
        self.orient(); G = list(dict.fromkeys((p['g'], p['mat']) for p in self.P)); mats = list(dict.fromkeys(g[1] for g in G)); n = len(self.x); K = np.concatenate([p['I'].reshape(-1) + n * G.index((p['g'], p['mat'])) for p in self.P]); u, inv = np.unique(K, return_inverse=True); inv = inv.reshape(-1); L, k = [], 0
        for p in self.P: s = p['I'].size; L.append(dict(I=inv[k:k + s].reshape(p['I'].shape), cap=p['cap'], mt=mats.index(p['mat']), r={v: _mask(p['r'], v) for v in LEVELS}, c={v: _mask(p['c'], v) for v in LEVELS})); k += s
        at, g = u % n, u // n; m = Mesh(self.x[at], None, np.zeros((0, 3), np.int64), mat=mats[0], name=name); m.mats, m.quilt = mats, L; m.at, m.g = at, np.array([G[i][0] for i in g]); m.t, m.tm = faces(m); f = Mesh(self.x, None, at[m.t]); m.nrm = normals(f)[at]; return m


def _split(q, v):
    """사각형 -> 삼각형 둘: 더 평평하게 접히는 대각선으로 (거의 같으면 한 방향으로)"""
    a, b, c, d = (v[q[:, i]] for i in range(4)); N = lambda x, y, z: unit(np.cross(y - x, z - x)); k = (N(b, c, d) * N(b, d, a)).sum(1) > (N(a, b, c) * N(a, c, d)).sum(1) + 1e-3; q = np.where(k[:, None], np.roll(q, -1, 1), q); return np.stack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]], 1).reshape(-1, 3)


def faces(m, level=None):
    """조각보의 삼각형과 재질 번호. level: 그 판에 남길 줄만"""
    T, tm = [], []
    for p in m.quilt:
        I = p['I'] if level is None else p['I'][p['c'][level]] if p['cap'] else p['I'][p['r'][level]][:, p['c'][level]]
        if p['cap']: a, t = lattice.cap(m.v[I]); f = np.concatenate([_split(I[np.array(a)], m.v) if a else np.zeros((0, 3), int), I[np.array(t, int)].reshape(-1, 3)])
        else: f = _split(np.stack([I[:-1, :-1], I[:-1, 1:], I[1:, 1:], I[1:, :-1]], -1).reshape(-1, 4), m.v)
        T.append(f); tm.append(np.full(len(f), p['mt']))
    T, tm = np.concatenate(T).astype(np.int64), np.concatenate(tm); o = np.argsort(tm, kind='stable'); return T[o], tm[o]


def thin(m, level):
    """level 판에 남길 줄만 가진 메시. 그늘은 사라지는 둘레 점까지 고르게 닮도록 평균"""
    T, tm = faces(m, level); use, inv = np.unique(T, return_inverse=True); n = len(m.v); r = m.copy()
    # 점마다 가장 가까운 남는 줄과 칸의 점
    S, W = [], []
    for p in m.quilt:
        near = lambda k: np.abs(np.arange(len(k))[:, None] - np.nonzero(k)[0][None]).argmin(1); c = np.nonzero(p['c'][level])[0][near(p['c'][level])]
        if p['cap']: S.append(p['I']); W.append(p['I'][c]); continue
        q = np.nonzero(p['r'][level])[0][near(p['r'][level])]; S.append(p['I'].reshape(-1)); W.append(p['I'][q][:, c].reshape(-1))
    S, W = np.concatenate(S), np.concatenate(W); cnt = np.maximum(np.bincount(W, minlength=n), 1e-9); calm = lambda x: np.bincount(W, np.asarray(x, float)[S], n) / cnt
    for k, x in list(m.__dict__.items()):
        if isinstance(x, np.ndarray) and x.shape[:1] == (n,) and k not in ('q', 't', 'tm'): setattr(r, k, (calm(x).astype(x.dtype) if k in ('ao', 'ao2', 'ao3', 'fix') else x)[use].copy())
    if getattr(m, 'cast', None): r.cast = {a: tuple(calm(x)[use].astype(np.asarray(x).dtype) for x in c) for a, c in m.cast.items()}
    r.morph = {a: d[use] for a, d in m.morph.items()}; r.q = np.zeros((0, 4), np.int64); r.t = inv.reshape(-1, 3).astype(np.int64); r.tm, r.src, r.quilt = tm, use, None; return r

