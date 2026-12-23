"""닫힌 메시 도구: 구멍 막기, 여러 조각을 겹친 부분 없이 하나로 합치기(불리언)"""
import manifold3d as m3
import numpy as np

from geo import DETAIL, Mesh, normals, unit

Q = 1 / 20000                                                # 같은 점으로 볼 거리


def weld_ids(v, q=Q):
    key = np.round(v / q).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return first[inv.reshape(-1)]


def tris(m):
    """합쳤을 때 찌그러지지 않는 삼각형만"""
    w = weld_ids(m.v)
    f = m.tri()
    g = w[f]
    ok = (g[:, 0] != g[:, 1]) & (g[:, 1] != g[:, 2]) & (g[:, 0] != g[:, 2])
    return f[ok], g[ok], w


def open_edges(m):
    """짝이 없는 방향 변 (구멍 가장자리), 겹친 변 수"""
    f, g, _ = tris(m)
    e = np.concatenate([g[:, [0, 1]], g[:, [1, 2]], g[:, [2, 0]]])
    n = len(m.v)
    key, rev = e[:, 0] * n + e[:, 1], e[:, 1] * n + e[:, 0]
    u, c = np.unique(key, return_counts=True)
    lone = e[~np.isin(key, rev)]
    return lone, int((c > 1).sum())


def close(m):
    """구멍마다 가운데 점을 만들어 부채꼴로 막음"""
    lone, dup = open_edges(m)
    if not len(lone):
        return m
    nxt = {}
    for a, b in lone:                                        # 막는 면은 반대 방향
        nxt.setdefault(b, []).append(a)
    loops = []
    while nxt:
        s = next(iter(nxt))
        loop, c = [s], s
        while True:
            n = nxt[c].pop()
            if not nxt[c]:
                del nxt[c]
            if n == s or n not in nxt:
                break
            loop.append(n); c = n
        loops.append(loop)
    v, uv, col, line, sway, t = [m.v], [m.uv], [m.col], [m.line], [getattr(m, 'sway', None)], [m.t]
    k = len(m.v)
    for lp in loops:
        ids = np.array(lp)
        v.append(m.v[ids].mean(0)[None])
        for arr, src in ((uv, m.uv), (col, m.col)):
            if src is not None:
                arr.append(src[ids].mean(0)[None])
        for arr, src in ((line, m.line), (sway, getattr(m, 'sway', None))):
            if src is not None:
                arr.append(src[ids].mean(keepdims=True))
        t.append(np.stack([ids, np.roll(ids, -1), np.full(len(ids), k)], 1))
        k += 1
    m.v, m.t = np.concatenate(v), np.concatenate(t)
    if m.uv is not None:
        m.uv = np.concatenate(uv)
    if m.col is not None:
        m.col = np.concatenate(col)
    if m.line is not None:
        m.line = np.concatenate(line)
    if getattr(m, 'sway', None) is not None:
        m.sway = np.concatenate(sway)
    for q, d in m.morph.items():
        m.morph[q] = np.concatenate([d] + [d[np.array(lp)].mean(0)[None] for lp in loops])
    m.nrm = None
    return m


def solid(m):
    """Mesh -> (Manifold, 원본 번호). 속성: 법선 3, UV 2, 색 3, 외곽선, 흔들림"""
    close(m)
    f, g, w = tris(m)
    a, b, c = (m.v[f[:, i]] for i in range(3))
    if np.einsum('ij,ij->', a - m.v.mean(0), np.cross(b - m.v.mean(0), c - m.v.mean(0))) < 0:
        m.flip()
        f = f[:, ::-1]
    n = normals(m)
    k = len(m.v)
    one = np.ones(k)
    p = np.concatenate([m.v, n, m.uv if m.uv is not None else np.zeros((k, 2)), m.col if m.col is not None else np.ones((k, 3)),
                        np.stack([one if m.line is None else m.line, np.zeros(k) if getattr(m, 'sway', None) is None else m.sway], 1)], 1).astype(np.float32)
    used = np.unique(f)
    re = np.full(k, -1); re[used] = np.arange(len(used))
    p, f = p[used], re[f]
    wu = weld_ids(m.v[used])
    src = np.where(wu != np.arange(len(used)))[0]
    i = m3.Manifold.reserve_ids(1)
    ms = m3.Mesh(vert_properties=p, tri_verts=f.astype(np.uint32), merge_from_vert=src.astype(np.uint32), merge_to_vert=wu[src].astype(np.uint32),
                 run_index=np.array([0, f.size], np.uint32), run_original_id=np.array([i], np.uint32))
    s = m3.Manifold(ms)
    if s.status() != m3.Error.NoError:
        lone, dup = open_edges(m)
        raise ValueError(f'{m.name}: {s.status()} 열린 변 {len(lone)} 겹친 변 {dup}')
    return s, i


def part_twins(v, ids, n, eps=1.6e-4):
    """이어지지 않은 두 점이 같은 자리에 있으면(면끼리 맞닿음) 각자 안쪽으로 조금 옮김"""
    for _ in range(6):
        key = np.round(v / Q).astype(np.int64)
        _, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        pair = np.unique(np.stack([inv, ids], 1), axis=0)
        k, c = np.unique(pair[:, 0], return_counts=True)
        bad = np.isin(inv, k[c > 1])
        if not bad.any():
            break
        m = np.zeros((ids.max() + 1, 3)); np.add.at(m, ids, n)
        v[bad] -= unit(m[ids[bad]] + 1e-9) * eps
    return v


class Group:
    """더하고 빼면서 하나의 닫힌 메시로 만들기. 재질은 조각마다 따로 유지"""

    def __init__(self):
        self.mat, self.neg, self.s = {}, set(), None

    def _in(self, ms):
        out = []
        for m in (ms if isinstance(ms, (list, tuple)) else [ms]):
            if isinstance(m, Group):
                self.mat.update(m.mat); self.neg |= m.neg
                out.append((m.s, None))
                continue
            s, i = solid(m)
            self.mat[i] = m.mat
            out.append((s, i))
        return out

    def add(self, *ms):
        for m in ms:
            q = [s for s, _ in self._in(m)]
            q = q + ([self.s] if self.s is not None else [])
            self.s = m3.Manifold.batch_boolean(q, m3.OpType.Add) if len(q) > 1 else q[0]
        return self

    def cut(self, *ms):
        for m in ms:
            got = self._in(m)
            self.neg |= {i for _, i in got if i is not None}
            q = m3.Manifold.batch_boolean([s for s, _ in got], m3.OpType.Add) if len(got) > 1 else got[0][0]
            self.s = self.s - q
        return self

    def clip(self, *ms):
        """주어진 조각과 겹치는 부분만 남김"""
        for m in ms:
            for s, _ in self._in(m): self.s = self.s ^ s
        return self

    def mesh(self, name, keep=None):
        """keep: 부피가 이보다 작은 떨어진 부스러기는 버림"""
        s = self.s
        if keep is not None:
            p = [x for x in s.decompose() if x.volume() > keep]
            s = m3.Manifold.compose(p) if hasattr(m3.Manifold, 'compose') else m3.Manifold.batch_boolean(p, m3.OpType.Add)
        o = s.to_mesh()
        p, f = np.asarray(o.vert_properties, float), np.asarray(o.tri_verts).astype(np.int64)
        ri, ro = np.asarray(o.run_index).astype(int) // 3, np.asarray(o.run_original_id).astype(int)
        mats = sorted({self.mat[i] for i in ro})
        tm = np.zeros(len(f), int)
        n = p[:, 3:6].copy()
        for a, b, i in zip(ri[:-1], ri[1:], ro):
            tm[a:b] = mats.index(self.mat[i])
            if i in self.neg:
                n[np.unique(f[a:b])] *= -1
        # 같은 점을 정확히 같은 위치로 (merge 정보)
        v = p[:, :3].copy()
        mf, mt = np.asarray(o.merge_from_vert).astype(int), np.asarray(o.merge_to_vert).astype(int)
        v[mf] = v[mt]
        top = np.arange(len(v)); top[mf] = mt
        v = part_twins(v, top, n)
        m = Mesh(v, None, f, p[:, 6:8], p[:, 8:11], mats[0], name, unit(n), line=np.clip(p[:, 11], 0, 1))
        m.sway = np.clip(p[:, 12], 0, 1)
        # 보간으로 법선이 사라진 곳은 면에서 다시
        bad = np.linalg.norm(m.nrm, axis=1) < .5
        if bad.any():
            m.nrm[bad] = normals(m)[bad]
        m.tm, m.mats = tm, mats
        return m


def stack(ms, name):
    """합치지 않고 닫힌 조각들을 그대로 한 메시에 담음 (가벼운 판에서 겹치는 자리의 면이 잘게 쪼개지지 않게). 재질은 조각마다 따로"""
    mats, tm, k = [], [], 0; F = []
    for m in ms:
        close(m); t = m.tri(); own = getattr(m, 'mats', None) or [m.mat]; mats += [q for q in own if q not in mats]
        tm.append(np.array([mats.index(q) for q in own])[getattr(m, 'tm', None) if getattr(m, 'tm', None) is not None else np.zeros(len(t), int)]); F.append(t + k); k += len(m.v)
    r = Mesh(np.concatenate([m.v for m in ms]), None, np.concatenate(F), uv=np.concatenate([np.zeros((len(m.v), 2)) if m.uv is None else m.uv for m in ms]), col=np.concatenate([np.ones((len(m.v), 3)) if m.col is None else m.col for m in ms]), mat=mats[0], name=name,
             nrm=np.concatenate([normals(m) if m.nrm is None else m.nrm for m in ms]), line=np.concatenate([np.ones(len(m.v)) if m.line is None else m.line for m in ms]))
    r.mats, r.tm = mats, np.concatenate(tm)
    return r


def union(ms, name, **k):
    """합친 결과에서 서로 다른 면이 딱 맞닿은 변이 있으면 조각을 아주 조금(0.03px 이하) 움직여 다시 합침"""
    import audit
    rng = np.random.default_rng(1)
    for t in range(12):
        src = []
        for m in ms:
            c = m.copy()
            if t:
                c.v = c.v + rng.uniform(-3e-4, 3e-4, 3)
            src.append(c)
        g = Group()
        g.add(src)
        r = g.mesh(name, **k)
        if audit.edges(audit.weld(r)) == (0, 0):
            return r
    raise ValueError(f'{name}: 맞닿은 변이 남음')


def fuse(ms, name, **k):
    """장신구 묶기: 보통은 합치고, VRChat 판에서는 닫힌 조각을 그대로 겹쳐 담음"""
    return stack(ms, name) if DETAIL < .45 else union(ms, name, **k)


def _collapse(m, eps):
    """eps(단위) 보다 짧은 변의 두 끝을 한 점으로. 면이 뒤집히는 자리는 건드리지 않음"""
    w = weld_ids(m.v)
    u, g = np.unique(w, return_inverse=True)
    V = m.v[u].copy()
    F = g[m.tri()]
    tm = getattr(m, 'tm', None)
    par = np.arange(len(u))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    e = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
    e = e[e[:, 0] != e[:, 1]]
    L = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)
    e = e[L < eps]; e = e[np.argsort(L[L < eps])]
    inc = [[] for _ in range(len(u))]
    for i, t in enumerate(F):
        for a in t:
            inc[a].append(i)
    nb = [set() for _ in range(len(u))]
    for a, b, c in F:
        nb[a] |= {b, c}; nb[b] |= {a, c}; nb[c] |= {a, b}
    alive = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    n0 = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    # 재질·UV 가 갈리는 점은 자리를 지킴
    tag = np.bincount(g, minlength=len(u))
    for a, b in e:
        a, b = find(a), find(b)
        if a == b or np.linalg.norm(V[a] - V[b]) >= eps * 1.5:
            continue
        if tag[a] < tag[b]:
            a, b = b, a                                      # b 를 a 로
        na, nb_ = {find(x) for x in nb[a]} - {a}, {find(x) for x in nb[b]} - {b}
        if len((na & nb_) - {a, b}) != 2:                    # 이어진 모양이 바뀌는 합치기는 하지 않음
            continue
        ok = True
        for i in inc[b]:
            if not alive[i]:
                continue
            t = [find(x) for x in F[i]]
            if a in t:
                continue
            q = [V[a] if x == b else V[x] for x in t]
            nn = np.cross(q[1] - q[0], q[2] - q[0]); p = [V[x] for x in t]; oo = np.cross(p[1] - p[0], p[2] - p[0])
            if nn @ oo < .5 * np.linalg.norm(nn) * np.linalg.norm(oo) or np.linalg.norm(nn) < 1e-12:
                if np.linalg.norm(oo) > 2e-7:
                    ok = False; break
        if not ok:
            continue
        par[b] = a
        for i in inc[b]:
            t = [find(x) for x in F[i]]
            if len(set(t)) < 3:
                alive[i] = False
        inc[a] = inc[a] + inc[b]; nb[a] = (na | nb_) - {a, b}
    r = m.copy()
    root = np.array([find(a) for a in range(len(u))])
    moved = root[g] != g
    r.v = V[root[g]]
    r.t = m.tri()[alive]; r.q = np.zeros((0, 4), np.int64)
    if tm is not None:
        r.tm = tm[alive]
    # 옮겨진 점은 같은 자리로 간 점들 가운데 UV 가 이어지는 것이 없으므로 원래 UV 를 유지 (0.3px 이내라 보이지 않음)
    used = np.unique(r.t); re = np.full(len(r.v), -1); re[used] = np.arange(len(used))
    for k in ('v', 'uv', 'col', 'nrm', 'line', 'sway', 'ao', 'ao2', 'ao3'):
        x = getattr(r, k, None)
        if x is not None:
            setattr(r, k, x[used])
    r.morph = {k: d[used] for k, d in m.morph.items()}
    r.t = re[r.t]
    return r


def tidy(m, eps=.0035):
    """짧은 변 정리. 닫힘이 깨지면 더 약하게 다시"""
    import audit
    if m.morph:
        return m
    for k in (1, .7, .45, .25):
        r = _collapse(m, eps * k)
        if audit.strict(r):
            return r
    return m


def tidy_ok(m, th=.0012):
    """아주 짧은 변을 줄이되, 그 때문에 닫힘이 깨지면 더 약하게 다시"""
    import audit
    for t in (th, th * .75, th * .5, th * .25):
        r = tidy(m, t)
        if audit.strict(r):
            return r
    return m
