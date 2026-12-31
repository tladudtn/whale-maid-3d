"""접히는 곳·가려진 곳 그늘(AO)을 정점마다 계산"""
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector

import memo
from geo import DETAIL, normals, prof, smooth, unit

FRINGE = {'bangL', 'bangC', 'bangR', 'sideL', 'sideR', 'ahoge'}                # 앞머리 조각
NOAO = {'eyeWhite', 'iris', 'lashes', 'brows', 'mouth'}
BODY_ = {'base', 'face', 'dress', 'apron', 'tail', 'chest', 'skirtRibbons', 'socks', 'shoes'}
SEEN = {'base': {'base', 'face', 'dress'}, 'face': {'face', 'ears', *FRINGE}, **{k: BODY_ for k in ('dress', 'apron', 'chest', 'skirtRibbons')}, 'tail': {'tail', 'dress'}}      # 그늘을 드리우는 파츠 (흔들리는 머리카락 그늘은 옷에 남기지 않음)


def hemi(n, seed=1):
    """코사인 분포 반구 방향"""
    i = np.arange(n) + .5
    r = np.sqrt(i / n)
    t = np.pi * (1 + 5 ** .5) * i
    return np.stack([r * np.cos(t), r * np.sin(t), np.sqrt(1 - r * r)], 1)


def _cast(rt, org, dirs, dist, rays, buried=False):
    """점마다 rays 개의 광선이 가까운 면에 막히는 정도 (점, 광선). buried: 밖에서 볼 수 없는 정도도 = 면의 뒷면을 먼저 만난 광선의 비율 (다른 닫힌 조각 속에 들어가 있으면 1 에 가까움). 광선이 하나도 빠져나가지 못하면 (소매 속의 몸판) 1"""
    loc, ri, ti = rt.intersects_location(org, dirs, multiple_hits=False)
    h = np.zeros(len(org), np.float32); h[ri] = np.clip(1 - np.linalg.norm(loc - org[ri], axis=1) / dist, 0, 1) ** .7
    if not buried: return h.reshape(-1, rays)
    k = np.zeros(len(org), np.float32); k[ri] = (rt.mesh.face_normals[ti] * dirs[ri]).sum(1) > 0
    out = np.ones(len(org), np.float32); out[ri] = 0; return h.reshape(-1, rays), np.maximum(k.reshape(-1, rays).mean(1), out.reshape(-1, rays).mean(1) < .5 / rays)


def _calm(m, back, more=None):
    """이웃 평균으로 얼룩을 없애는 함수를 돌려줌 (같은 자리의 점은 한 값). back: 밖에서 볼 수 없는 정도. 겹쳐 담은 조각 속에 묻힌 점은 밖에 드러난 이웃의 값을 씀 (묻힌 점의 어둠이 겉면으로 번지지 않게)"""
    f = m.tri(); e = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0)
    _, inv = np.unique(np.round(m.v * 20000).astype(np.int64), axis=0, return_inverse=True); inv = inv.reshape(-1); k = inv.max() + 1; cnt = np.bincount(inv, minlength=k)
    e = np.unique(np.sort(inv[e], 1), axis=0); e = e[e[:, 0] != e[:, 1]]; deg = np.bincount(e.ravel(), minlength=k)

    deep = (np.bincount(inv, back, k) / cnt > .35) & bool(getattr(m, 'lat', None)); A = np.concatenate([e, e[:, ::-1]])

    def go(ao):
        g = np.bincount(inv, ao, k) / cnt; know = ~deep
        for _ in range(6 if deep.any() else 0):
            q = A[know[A[:, 1]] & ~know[A[:, 0]]]
            if not len(q): break
            s, n = np.bincount(q[:, 0], g[q[:, 1]], k), np.bincount(q[:, 0], minlength=k); new = n > 0; g = np.where(new, s / np.maximum(n, 1), g); know = know | new
        for _ in range(2):
            s = np.bincount(e[:, 0], g[e[:, 1]], k) + np.bincount(e[:, 1], g[e[:, 0]], k); g = np.where(deg > 0, .5 * g + .5 * s / np.maximum(deg, 1), g)
        if more is not None:                                 # more: 더 고르게 할 자리 (0~1)
            M_ = np.bincount(inv, more, k) / cnt
            for _ in range(max(round(16 * DETAIL ** .9), 4)):
                s = np.bincount(e[:, 0], g[e[:, 1]], k) + np.bincount(e[:, 1], g[e[:, 0]], k); g = g * (1 - M_) + M_ * (.4 * g + .6 * s / np.maximum(deg, 1))
        return g[inv]
    return go


def bake_split(parts, rays=72, dist=.62, only=None):
    """그늘을 '드리운 파츠'별로 나눠 계산. 파츠를 벗기면 그 파츠가 드리운 그늘만 없앨 수 있음
    m.ao 다 입었을 때, m.ao2 그 파츠만, m.ao3 다 입은 삼면도 자세, m.fix 벗길 수 없는 파츠(몸·얼굴)의 그늘만
    m.cast {드리운 파츠: (그 파츠 하나만 더 있을 때, 그 파츠만 빠졌을 때)}"""
    use = [p for p in parts if p['id'] not in NOAO and p['meshes']]; G = {p['id']: [(m.v, m.tri()) for m in p['meshes']] for p in use}; todo = [p for p in use if not only or p['id'] in only]
    for p, r in zip(todo, memo.many([(_part, (p['id'], p['meshes'], {i: g for i, g in G.items() if i == p['id'] or i in SEEN.get(p['id'], G)}, rays, dist)) for p in todo], name='bake')):
        for m, q in zip(p['meshes'], r): vars(m).update(q)
    return sum(len(m.v) for p in use for m in p['meshes'])


def _part(me, meshes, G, rays, dist):
    """파츠 하나의 그늘. G: {저와 저에게 그늘을 드리우는 파츠: [(점, 면)]} -> 메시마다 {ao, ao2, ao3, fix, cast}"""
    R, box, res = {}, {}, []
    for i, g in G.items():
        v, f, n = [], [], 0
        for a, t in g: v.append(a); f.append(t + n); n += len(a)
        v = np.concatenate(v); R[i] = RayMeshIntersector(trimesh.Trimesh(v, np.concatenate(f), process=False)); box[i] = (v.min(0) - dist, v.max(0) + dist)
    from body import cuff_w
    D = hemi(rays); occ = [i for i in R if i != me]
    for m in meshes:
        nn = unit(normals(m) if m.nrm is None else m.nrm); up = np.where(np.abs(nn[:, 1:2]) < .9, [[0, 1.0, 0]], [[1.0, 0, 0]]); t = unit(np.cross(up, nn)); b = np.cross(nn, t)
        dirs = D[None, :, 0:1] * t[:, None] + D[None, :, 1:2] * b[:, None] + D[None, :, 2:3] * nn[:, None]; org = m.v + nn * .012
        cast = lambda i, q: _cast(R[i], np.repeat(org[q], rays, 0), dirs[q].reshape(-1, 3), dist, rays)
        own, back = _cast(R[me], np.repeat(org, rays, 0), dirs.reshape(-1, 3), dist, rays, True); calm = _calm(m, back, cuff_w(getattr(m, 'rest', m.v)) if me == 'base' else None); H = {}
        if me == 'base':                                 # 어깨 위: 팔을 벌린 자세에서 접힌 살이 스스로에게 남기는 얼룩은 없앰
            x, y = np.abs(m.v[:, 0]) * 100, 945 - m.v[:, 1] * 100; w = smooth(42, 50, x) * smooth(124, 104, x) * smooth(.05, .40, nn[:, 1]) * (y < 408); own *= (1 - w)[:, None].astype(np.float32)
            w = smooth(46, 54, x) * smooth(106, 90, x) * smooth(392, 404, y) * smooth(476, 458, y); own *= (1 - .8 * w)[:, None].astype(np.float32)      # 겨드랑이 뒤의 접힌 자리도
        for i in occ:
            q = np.nonzero(((m.v > box[i][0]) & (m.v < box[i][1])).all(1))[0]
            if len(q):
                h = cast(i, q)
                if h.max() > 0: H[i] = (q, h)

        def shade(ids):
            a = own.copy()
            for i in ids: q, h = H[i]; a[q] = np.maximum(a[q], h)
            return calm(1 - a.mean(1))
        m.ao, m.ao2, m.fix = shade(H), shade([]), shade([i for i in H if i in ('base', 'face')])
        one = {i: shade([i]) for i in H}; out = {i: shade([j for j in H if j != i]) for i in H}
        if me == 'base' and 'dress' in H:                # 치마가 다리에 드리우는 그늘 (경계가 물결 모양)
            from body import shade_field
            y, leg = shade_field(m.v); sk = lambda a: np.where(leg, np.minimum(np.maximum(a, .75), np.interp(y, [763, 766], [.2, 1.0])), a)
            m.ao = sk(m.ao); one = {i: sk(a) if i == 'dress' else a for i, a in one.items()}; out = {i: a if i == 'dress' else sk(a) for i, a in out.items()}
        if me == 'tail' and 'dress' in H:
            # 밑단 바로 아래 꼬리에 지는 치마 그늘: 등 쪽은 짧고 배 쪽은 길게. 삼면도 자세는 밑단에 걸리는 자리가 달라 따로 (경계는 원본 측면·정면 그림에서 읽음)
            from body import belly_w
            from outfit import under_hem
            u, v = m.uv[:, 0], m.uv[:, 1]; lo = np.where(np.minimum(u, 1 - u) < belly_w(v) / 2, .43, .15)      # 밝은 배는 옅게
            band = lambda a, h: np.minimum(np.maximum(a, .75), lo + (1 - lo) * np.clip(h, 0, 1)); k = np.sqrt(np.maximum(1 - np.sin(np.pi * u), 0)); hem = (under_hem(m.v) - 14 - 40 * k) / 14 + .5
            m.ao3 = band(m.ao, (v - prof([(0, .62), (.16, .67), (.28, .68), (.41, .65), (.5, .64), (.59, .65), (.72, .68), (.84, .67), (1, .62)])(u)) / .032 + .5)
            sk = lambda a: np.where(v < .8, band(a, hem), np.maximum(a, .75))
            m.ao = sk(m.ao); one = {i: sk(a) if i == 'dress' else a for i, a in one.items()}; out = {i: a if i == 'dress' else sk(a) for i, a in out.items()}
        m.cast = {i: (one[i], out[i]) for i in H if max((m.ao2 - one[i]).max(), (out[i] - m.ao).max()) > .05}
        res.append({k: getattr(m, k) for k in ('ao', 'ao2', 'ao3', 'fix', 'cast') if k in vars(m)})
    return res
