"""두상과 머리카락 사이 간격: 머리카락이 두상에서 과하게 뜨거나, 두상이 비치거나 뚫고 나오는지. 브라우저 없이 build/*.pkl 만 봄
python checks/hairgap.py              세 판 (없는 파일은 건너뜀)
python checks/hairgap.py --shift=6    앞머리를 6px 앞으로 민 것처럼 재서, 검사가 잡는지 확인 (파일은 바꾸지 않음)
간격: 머리 중심에서 쏜 선이 두상을 나간 뒤 처음 만나는 머리카락까지 (중앙값 / 95% / 최대, px)
이마 띄움: 옆에서 본 윤곽으로, 머리카락 맨 앞이 이마 맨 앞보다 얼마나 앞인지 (px). '그림'은 원본 측면 그림에서 같은 방법으로 읽은 값
비침: 가려야 하는 두상(이마선 위, 뒤통수, 목덜미)이 열두 방향 정사영에서 보이는 넓이 (px², 가장 큰 방향). 네 방향은 아래에서 올려다봄
뚫음: 가려야 하는 두상이 머리카락 겉으로 나온 넓이 (px²)
속 조각: 정밀 모델에서는 속에 있던 조각(받침 층, 안쪽 가닥, 두피)이 줄인 판의 뒷머리 겉에 나온 넓이 (px², 뒤쪽 다섯 방향의 합). 뒤통수에 어두운 마름모로 보임"""
import _path
import os
import pickle
import sys
import numpy as np
import trimesh
from PIL import Image

import here
from geo import CH, CHIN, CX, NECK_D
from hair import HAIRLINE, NAPE

# 한계: v5.2 에서 잰 값보다 조금 위. 일부러 모양을 바꿨으면 그 값을 보고 다시 정할 것
GAP_MED = {'이마': 24, '정수리': 24, '옆': 24, '뒤통수': 24}     # 간격 중앙값: 잰 값 + 3px 안팎. 전체가 들뜨면 넘음
GAP_95 = {'이마': 28, '정수리': 30, '옆': 36, '뒤통수': 30}      # 간격 95%: 잰 값 + 4px 안팎. 한 조각만 들떠도 넘음
STAND = {160: 39, 180: 35, 200: 33, 220: 29}                     # 높이(px)별 이마 띄움: 잰 값 + 3px 안팎
SEEN = 60                                                        # 비침: v5.2 에서 2 / 3 / 27px² (웹 / MMD / VRChat). v5.1 은 귀 밑이 비쳐 131~150 이었음
POKE = 30                                                        # 뚫음: v5.2 에서 0 / 2 / 2px²
PEEP = {'웹': 700, 'MMD': 1200, 'VRChat': 2900}                 # 속 조각: v5.4 에서 332 / 804 / 2332px². v5.5 를 만들던 중 받침 층이 비집고 나왔을 때 VRChat 이 5536 이었음

VERSIONS = (('웹', 'build/parts.pkl'), ('MMD', 'build/light.pkl'), ('VRChat', 'build/lite.pkl'))
HAIR = ('bangC', 'bangL', 'bangR', 'sideL', 'sideR', 'ahoge', 'hairBack')
O = np.array([0.0, CH + (CHIN - 236) / 100, (NECK_D - 856) / 100])      # 머리 중심 (face.O 와 같은 자리)


def tm(meshes):
    v, f, k = [], [], 0
    for m in meshes:
        v.append(m.v); f.append(m.tri() + k); k += len(m.v)
    return trimesh.Trimesh(np.concatenate(v), np.concatenate(f), process=False)


def hits(mesh, org, d):
    """선마다 만난 거리 (선 번호, 거리)"""
    p, i, _ = mesh.ray.intersects_location(org, d, multiple_hits=True)
    return i, ((p - org[i]) * d[i]).sum(1)


def where(P):
    """3D 점 -> (앞 0 ~ 뒤 180 도, 높이 px)"""
    return np.abs(np.degrees(np.arctan2(P[:, 0], P[:, 2] - O[2]))), CHIN - (P[:, 1] - CH) * 100


def hidden(a, y):
    """늘 머리카락에 가려야 하는 두상: 앞·옆은 이마선보다 4px 위, 귀 뒤와 뒤는 목덜미 머리의 끝(골)보다 3px 위"""
    return np.where(a < 88, y < HAIRLINE(a) - 4, y < NAPE(180 - a) - 15)


def radial(skull, hair, n=60000):
    z = 1 - 2 * (np.arange(n) + .5) / n; t = np.arange(n) * np.pi * (3 - 5 ** .5); r = np.sqrt(1 - z * z)
    d = np.stack([r * np.cos(t), z, r * np.sin(t)], 1); org = np.repeat(O[None], n, 0)
    i, s = hits(skull, org, d); out = np.zeros(n); np.maximum.at(out, i, s)          # 두상을 마지막으로 나가는 거리
    a, y = where(org + d * out[:, None]); j, h = hits(hair, org, d)
    first, outer = np.full(n, np.inf), np.full(n, -np.inf)
    ok = h >= out[j] - .005; np.minimum.at(first, j[ok], h[ok])
    near = h >= out[j] - .15; np.maximum.at(outer, j[near], h[near])
    gap = (first - out) * 100
    zones = {'이마': (a < 50) & (y >= 150) & (y < 215), '정수리': y < 150, '옆': (a >= 50) & (a < 130) & (y >= 150) & (y < 260), '뒤통수': (a >= 130) & (y >= 150) & (y < 260)}
    G = {}
    for k, z_ in zones.items():
        g = gap[z_ & (out > 0) & (gap < 80)]; G[k] = (np.median(g), np.percentile(g, 95), g.max())
    poke = hidden(a, y) & (out > 0) & np.isfinite(outer) & (outer < out - .003)      # 바로 밑에는 머리카락이 있는데 겉에는 없음
    return G, float((4 * np.pi / n * (out[poke] * 100) ** 2).sum())


def ortho(dirn, lo, hi, step=.01):
    """dirn 쪽에서 들여다보는 평행한 선들 (1px 간격)"""
    w = np.asarray(dirn, float); w /= np.linalg.norm(w)
    u = np.cross([0, 1.0, 0] if abs(w[1]) < .9 else [0, 0, 1.0], w); u /= np.linalg.norm(u); v = np.cross(w, u)
    c = (lo + hi) / 2; R = np.linalg.norm(hi - lo) / 2; s = np.arange(-R, R, step) + step / 2
    org = c + w * 5 + (s[None, :, None] * u + s[:, None, None] * v).reshape(-1, 3)
    return org, np.repeat(-w[None], len(org), 0)


def seen(skull, hair):
    both = trimesh.util.concatenate([skull, hair]); n = len(skull.faces); lo, hi = skull.bounds; res = {}
    for name, w in (('앞', (0, 0, 1)), ('뒤', (0, 0, -1)), ('왼', (1, 0, 0)), ('오른', (-1, 0, 0)), ('위', (0, 1, .02)), ('왼뒤', (1, .3, -1)), ('오른뒤', (-1, .3, -1)), ('위뒤', (0, 1, -1)), ('아래', (0, -1, -.05)), ('아래뒤', (0, -1, -1)), ('왼아래뒤', (1, -1, -.8)), ('오른아래뒤', (-1, -1, -.8))):
        org, d = ortho(w, lo, hi)
        p, i, f = both.ray.intersects_location(org, d, multiple_hits=False)
        a, y = where(p)
        res[name] = int(((f < n) & hidden(a, y)).sum())
    k = max(res, key=res.get)
    return res[k], k


def peep(m, step=.02):
    """줄인 뒷머리 m (m.hi: 정밀 모델, m.src: 점마다 정밀 모델의 점) 의 겉에 새로 나온 속 조각 -> (넓이 px², 가장 큰 조각)"""
    hi = m.hi; nm = np.full(len(hi.v), '', object); res = {}
    for g in hi.lat: nm[g['I'].ravel()] = g['name']
    A, B = trimesh.Trimesh(hi.v, hi.tri(), process=False), trimesh.Trimesh(m.v, m.tri(), process=False); na, nb = nm[A.faces[:, 0]], nm[m.src][B.faces[:, 0]]
    for az in np.radians((-50, -25, 0, 25, 50)):
        d = np.array([np.sin(az), 0, np.cos(az)]); x = np.cross([0, 1, 0], d); u, v = np.meshgrid(np.arange(-3, 3, step), np.arange(2.2, 9, step)); o = u.reshape(-1, 1) * x + v.reshape(-1, 1) * [0, 1, 0] - d * 9; r = np.repeat(d[None], len(o), 0)
        a, b = A.ray.intersects_first(o, r), B.ray.intersects_first(o, r); k = np.where((a >= 0) & (b >= 0))[0]; k = k[(na[a[k]] != nb[b[k]]) & ~np.char.startswith(nb[b[k]].astype(str), 'b_')]
        p, i, f = A.ray.intersects_location(o[k], r[k], multiple_hits=True); s = ((p - o[k][i]) * d).sum(1); top, own = np.full(len(k), np.inf), np.full(len(k), np.inf); np.minimum.at(top, i, s); q = na[f] == nb[b[k]][i]; np.minimum.at(own, i[q], s[q])
        for n in nb[b[k]][own - top > .012]: res[n] = res.get(n, 0) + (step * 100) ** 2      # 정밀 모델에서 1.2px 넘게 속에 있던 것만
    return sum(res.values()), max(res, key=res.get, default='-')


def front_d(mesh, py, half=60):
    """높이 py 에서 정면 |x| <= half 를 앞에서 뒤로 훑어 맨 앞의 깊이(px)"""
    x = np.arange(-half, half + 1) / 100
    org = np.stack([x, np.full(len(x), CH + (CHIN - py) / 100), np.full(len(x), 5.0)], 1); d = np.repeat([[0, 0, -1.0]], len(x), 0)
    p, _, _ = mesh.ray.intersects_location(org, d, multiple_hits=False)
    return NECK_D - p[:, 2].max() * 100 if len(p) else np.nan


def drawn(py):
    """원본 측면 그림에서 높이 py 의 맨 왼쪽(앞) 화소"""
    a = np.asarray(Image.open(here.SHEET).convert('RGB')).astype(int)[py, 715:1000]
    return 715 + int(np.argmax(255 - a.min(-1) > 18))


def main():
    shift = float(next((x.split('=')[1] for x in sys.argv[1:] if x.startswith('--shift=')), 0))
    bad, done = [], 0
    for ver, path in VERSIONS:
        if not os.path.exists(path): print(ver, '건너뜀 (없음)', path); continue
        P = {p['id']: p['meshes'] for p in pickle.load(open(path, 'rb'))}; done += 1
        if shift:
            for k in ('bangC', 'bangL', 'bangR'):
                for m in P[k]: m.v = m.v + [0, 0, shift / 100]
        skull, hair = tm(P['face']), tm([m for k in HAIR for m in P[k]])
        G, poke = radial(skull, hair)
        for k, (med, p95, top) in G.items():
            print(f'{ver:6s} 간격 {k:4s} 중앙 {med:5.1f}  95% {p95:5.1f}  최대 {top:5.1f}')
            if med > GAP_MED[k]: bad.append(f'{ver} {k} 중앙 {med:.1f}>{GAP_MED[k]}')
            if p95 > GAP_95[k]: bad.append(f'{ver} {k} 95% {p95:.1f}>{GAP_95[k]}')
        row = []
        for py, lim in STAND.items():
            sk = front_d(skull, py); s = sk - front_d(hair, py); row.append(f'y{py} {s:.1f} (그림 {sk - drawn(py):.0f})')
            if not s <= lim: bad.append(f'{ver} 이마 띄움 y{py} {s:.1f}>{lim}')
        print(f'{ver:6s} 이마 띄움 ' + '  '.join(row))
        area, side = seen(skull, hair)
        print(f'{ver:6s} 비침 {area}px² ({side})  뚫음 {poke:.0f}px²')
        if area > SEEN: bad.append(f'{ver} 비침 {area}>{SEEN}')
        if poke > POKE: bad.append(f'{ver} 뚫음 {poke:.0f}>{POKE}')
        out, name = peep(P['hairBack'][0]); print(f'{ver:6s} 속 조각 {out:.0f}px² ({name})')
        if out > PEEP[ver]: bad.append(f'{ver} 속 조각 {out:.0f}>{PEEP[ver]}')
    if not done: raise SystemExit('build/*.pkl 이 없습니다. ./make.sh 를 먼저 돌리세요')
    print('간격 기준 넘음: ' + ', '.join(bad) if bad else '간격 기준 안')
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
