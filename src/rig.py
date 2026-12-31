"""뼈대와 가중치. 자리는 모두 원본 px (좌우 dx, 높이 y, 깊이 d)"""
import json
import os

import numpy as np
from scipy.spatial import cKDTree

import acc
import body
import face
import hair
import outfit
from geo import *

W3 = lambda p: B(CX + np.asarray(p, float)[..., 0], np.asarray(p, float)[..., 1], np.asarray(p, float)[..., 2])
px = lambda v: (v[:, 0] / SXY, SOLE - v[:, 1] / SXY, NECK_D - v[:, 2] / SXY)
SXY = KY / 100                                               # 원본 비율에서는 가로·세로 배율이 같음
S_ = smooth

SKIRT_A = [22, 66, 110, 150]                                 # 치마 사슬의 각도 (좌우 대칭). 뒤 가운데(180)에 하나 더 (skirt5)
SKIRT_T = [.03, .36, .69, 1.04]
HAIR_A = [0, 26, 52, 80]                                     # 뒷머리 사슬
HAIR_YS = [298, 350, 405, 460, 514, 568]
TAIL_F = [.05, .22, .38, .54, .69, .84, .985]
STRAND = [(84, 294, 842.5), (77.5, 324, 836.8), (68.5, 352, 818), (63.5, 381, 802), (72.5, 406, 799.5)]      # 가슴 앞 옆머리의 관절 (굵은 가닥의 가운데 선)
BANG_Y, LOCK_Y = (166, 214, 262), (212, 256, 302)            # 앞머리와 구레나룻 위쪽 가닥의 관절 높이 (원본 px). 이마선과 관자놀이 위는 머리에 붙어 있음


class Bone:
    def __init__(self, name, parent, head, tail=None, kind='body'):
        self.name, self.parent, self.head, self.tail, self.kind = name, parent, np.asarray(head, float), None if tail is None else np.asarray(tail, float), kind


def _tail_curve():
    C = curve(np.array(body.TAIL_C, float), 400)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); s /= s[-1]
    return lambda f: np.stack([np.interp(f, s, C[:, i]) for i in range(3)], -1)


def skeleton():
    """[Bone] 부모가 먼저. 이름 끝 .L 은 캐릭터 기준 왼쪽(+x)"""
    B_ = []
    add = lambda *a, **k: B_.append(Bone(*a, **k))
    add('root', None, (0, 945, 845))
    add('hips', 'root', (0, 612, 853), (0, 566, 850))
    add('spine', 'hips', (0, 566, 850), (0, 482, 848))
    add('chest', 'spine', (0, 482, 848), (0, 358, 852))
    add('neck', 'chest', (0, 358, 852), (0, 324, 850))
    add('head', 'neck', (0, 324, 850), (0, 110, 860))
    w, T, f, n, z = body.hand_frame()
    to = lambda p: np.array([p[0] / SXY, SOLE - p[1] / SXY, NECK_D - p[2] / SXY])
    tq = _tail_curve()(np.array(TAIL_F))                     # 꼬리가 치마보다 앞에: 치마가 꼬리를 피해 움직이도록 먼저 계산됨
    for i in range(len(tq) - 1):
        add(f'tail{i + 1}', 'hips' if i == 0 else f'tail{i}', tq[i], tq[i + 1], 'tail')
    q = [to(outfit.skirt_pos(np.pi, tt, 0.0, 0.0)) for tt in SKIRT_T]
    for i in range(3):
        add(f'skirt5_{i + 1}', 'hips' if i == 0 else f'skirt5_{i}', q[i], q[i + 1], 'skirt')
    h = SXY * body.HAND_K
    L = lambda a, b, c: to(w + (f * a * body.LONGH + n * b + z * c) * h)
    ax = lambda t: body.arm_axis(np.array([t]))[0]
    for s, t in ((1, '.L'), (-1, '.R')):
        m = np.array([s, 1, 1.0])
        add('eye' + t, 'head', (face.BX * s, face.BY, face.BD), (42 * s, face.BY, 790))      # 눈알의 중심: 눈동자가 눈알 겉면을 따라 돎
        add('shoulder' + t, 'chest', (18 * s, 378, 857), (64 * s, 389, 860))
        add('arm' + t, 'shoulder' + t, (64 * s, 389, 860), ax(.50) * m)
        add('elbow' + t, 'arm' + t, ax(.50) * m, to(w) * m)
        add('hand' + t, 'elbow' + t, to(w) * m, L(16.5, 0, 0) * m)
        th = [L(7.5, -3.0, 10.6), L(15.2, -8.0, 17.6), L(20.0, -11.2, 19.2), L(25.5, -14.8, 20.8)]
        for i in range(3):
            add(f'thumb{i + 1}' + t, 'hand' + t if i == 0 else f'thumb{i}' + t, th[i] * m, th[i + 1] * m, 'finger')
        for nm in FINGERS:
            q = [to(p) for p in body.finger_joints(nm)]
            for i in range(3):
                add(f'{nm}{i + 1}' + t, 'hand' + t if i == 0 else f'{nm}{i}' + t, q[i] * m, q[i + 1] * m, 'finger')
        add('leg' + t, 'hips', (40 * s, 638, 855), (51.5 * s, 770, 852.5))
        add('knee' + t, 'leg' + t, (51.5 * s, 770, 852.5), (54 * s, 893, 858.5))
        add('foot' + t, 'knee' + t, (54 * s, 893, 858.5), (54 * s, 924, 824))
        add('toe' + t, 'foot' + t, (54 * s, 924, 824), (54 * s, 926, 792))
        add('ear' + t, 'head', (106 * s, 250, 874), (190 * s, 265, 873 + acc.SWEEP), 'ear')
        P = np.array(STRAND, float) * m
        for i in range(3):
            add(f'strand{i + 1}' + t, 'head' if i == 0 else f'strand{i}' + t, P[i], P[i + 1], 'hair')
        for k, a in enumerate(HAIR_A[1:]):
            q = [to(hair.env(a * s, np.array([y]), np.array([-14.0]))[0]) for y in HAIR_YS]
            for i in range(len(q) - 1):
                add(f'hair{k + 1}_{i + 1}' + t, 'head' if i == 0 else f'hair{k + 1}_{i}' + t, q[i], q[i + 1], 'hair')
        for k, a in enumerate(SKIRT_A):
            q = [to(outfit.skirt_pos(np.radians(a) * s, tt, 0.0, 0.0)) for tt in SKIRT_T]
            for i in range(3):
                add(f'skirt{k + 1}_{i + 1}' + t, 'hips' if i == 0 else f'skirt{k + 1}_{i}' + t, q[i], q[i + 1], 'skirt')
    q = [to(hair.env(0, np.array([y]), np.array([-14.0]))[0]) for y in HAIR_YS]      # 가운데도 리본 바깥으로 그대로 내려옴
    for i in range(len(q) - 1):
        add(f'hair0_{i + 1}', 'head' if i == 0 else f'hair0_{i}', q[i], q[i + 1], 'hair')
    up, dn = body.fluke_tips()
    add('fluke1', 'tail6', tq[-1], to(up), 'tail'); add('fluke2', 'tail6', tq[-1], to(dn), 'tail')
    a = np.array([(-24, 104, hair.AHOGE_D(814.5)), (-27.4, 68, hair.AHOGE_D(799.8)), (-2, 38.5, hair.AHOGE_D(834)), (42, 59.5, hair.AHOGE_D(880.2))], float)
    for i in range(3):
        add(f'ahoge{i + 1}', 'head' if i == 0 else f'ahoge{i}', a[i], a[i + 1], 'hair')
    # 허리 리본: 매듭(bow0)은 벨트에 붙어 가고(가슴 관절에 머리를 두고 가슴 회전의 BOW_TIE 만큼만 돎), 고리(bowl)는 통째로, 꼬리(bow1~3)는 세 마디로 따로 흔들림
    add('bow0', 'spine', (0, 482, 848), outfit.BOW, 'knot')
    for s, t in ((1, '.L'), (-1, '.R')):
        q = outfit.tail_mid(s, np.linspace(0, 1, 4))
        for i in range(3): add(f'bow{i + 1}{t}', f'bow{i}' + (t if i else ''), q[i], q[i + 1], 'ribbon')
        add('bowl' + t, 'bow0', outfit.BOW, (62 * s, 540, 934), 'ribbon')      # 끝: 고리의 바깥쪽 아래 모서리
    # 앞머리 세 묶음(가운데, 좌, 우)과 구레나룻의 위쪽 큰 가닥: 마디 둘씩. 가닥마다 넣지 않고 묶음으로 움직여, 서로 파고들지 않음
    on = lambda q: to(np.ravel(hair.front(q[:, 0], q[:, 1])[0]))
    for t, s, xs in (('', 1, (0, 0, 0)), ('.L', 1, (47, 70, 72)), ('.R', -1, (47, 70, 72))):
        q = [on(hair.P([(hair.CX + x * s, y)])) for x, y in zip(xs, BANG_Y)]
        for i in range(2): add(f'bang{i + 1}{t}', 'head' if i == 0 else f'bang{i}{t}', q[i], q[i + 1], 'bang')
    for s, t in ((1, '.L'), (-1, '.R')):
        add('strand4' + t, 'strand3' + t, np.array(STRAND[3]) * [s, 1, 1], np.array(STRAND[4]) * [s, 1, 1], 'hair')
        q = [on(hair.D([(a * s, y)])) for a, y in zip((73, 78, 80), LOCK_Y)]
        for i in range(2): add(f'sidelock{i + 1}{t}', 'head' if i == 0 else f'sidelock{i}{t}', q[i], q[i + 1], 'bang')
    return B_


def front_wall(P, K, step=10.0, nx=13, ys=(336.0, 456.0)):
    """가슴에서 본 옷 앞면 (페이지의 옆머리가 이보다 안쪽으로 들어가지 않음): |x| 와 높이 격자마다 가장 앞쪽 천의 깊이"""
    import trimesh
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    V, F, n = [], [], 0
    for p in P:
        if p['id'] in ('apron', 'dress', 'chest'):
            for m in p['meshes']: V.append(m.v); F.append(m.tri() + n); n += len(m.v)
    R = RayMeshIntersector(trimesh.Trimesh(np.concatenate(V), np.concatenate(F), process=False))
    x, y = np.meshgrid(np.arange(-130, 130.1, 2), np.arange(ys[0] - 8, ys[1] + 8.1, 2)); o = H(CX + x, y, np.full(x.shape, 600.0)).reshape(-1, 3)
    loc, i, _ = R.intersects_location(o, np.repeat([[0, 0, -1.0]], len(o), 0), multiple_hits=False)
    z = np.full(len(o), -9.0); z[i] = loc[:, 2]; z = z.reshape(x.shape); h = K.head[K.id['chest']]; ny = int(round((ys[1] - ys[0]) / step)) + 1; out = np.zeros((ny, nx))
    for j in range(ny):
        for k in range(nx):
            q = (np.abs(np.abs(x) - k * step) < step / 2 + 1.1) & (np.abs(y - ys[0] - j * step) < step / 2 + 1.1); out[j, k] = max(z[q].max(), h[2] - .2)
    top = H(CX, ys[0], NECK_D)[1]
    return dict(step=step / 100, nx=nx, ny=ny, top=round(float(top - h[1]), 4), z=np.round(out - h[2], 3).reshape(-1).tolist())


ARM_R = lambda t: np.interp(t, [0, .3, .5, .72, 1.03], [19.6, 18.2, 17.5, 16.4, 14.4])     # 팔 굵기 (반지름 px)
FINGERS = body.FINGERS
BOW_TIE = 0.0                                               # 매듭이 가슴 회전을 따르는 몫. 벨트가 허리 뼈에만 붙어 있으므로 매듭도 돌지 않음


def ribbon_lay(K):
    """페이지가 허리 리본을 흔들 때 쓰는 것. 리본은 치마 천의 무게를 섞지 않은 단단한 조각이라, 치마가 올라오면 조각을 통째로 밀어냄
    tie: [가슴뼈, 매듭이 가슴 회전을 따르는 몫], grid: 리본 밑 치마 겉면 [줄, 칸], cloth: 그 점마다 [x, y, z, 뼈, 무게, ...]
    on: {뼈 번호: b 조각의 폭 방향, pts 치마에 닿는지 볼 점 [x, y, z, 치마에서 띄울 거리], w 꼬리 마디의 끝이 얹힌 천의 무게 [[뼈, 무게]]}"""
    def cloth(a, t):                                         # 치마 겉면의 자리와 무게 (dress 와 같은 식)
        v = outfit.skirt_pos(a, t).reshape(-1, 3); x, y, d = px(v); W = K.new(len(v)); K.torso(W, y, neck=False); K.skirt(W, x, y, d, y > 494); return v, *top4(W)
    a, t = np.meshgrid(np.radians(np.linspace(128, 232, 14)), np.linspace(.05, .95, 11)); C, ci, cw = cloth(a, t); A, T = np.meshgrid(np.radians(np.linspace(120, 240, 241)), np.linspace(.02, 1, 200)); F, fi, fw = cloth(A, T); near = cKDTree(F)
    r = lambda x, n=4: np.round(np.asarray(x, float), n).tolist(); pair = lambda i, w: [[int(q), round(float(k), 4)] for q, k in zip(i, w) if k > 0]
    out = dict(tie=[K.id['chest'], round(BOW_TIE, 4)], grid=list(a.shape), cloth=[r(p) + sum(pair(i, w), []) for p, i, w in zip(C, ci, cw)], on={}); L, R_, _, _, *tl = outfit.back_bow()
    for m, tail, sd in ((L, 0, '.L'), (R_, 0, '.R'), (tl[0], 1, '.L'), (tl[1], 1, '.R')):
        G = m.v[:int(np.prod(m.grid))].reshape(*m.grid, 3); gap = near.query(G.reshape(-1, 3))[0].reshape(m.grid)
        if not tail:                                         # 고리: 치마 쪽 겉면에서 길이마다 치마에 가장 가까운 점과 아래 모서리
            G, gap = G[0], gap[0]; n = G.shape[1]; c = [(gap[:, j].argmin(), j) for j in np.linspace(.18, 1, 6) * (n - 1) // 1 for j in [int(j)]] + [(G[:, j, 1].argmin(), j) for j in np.linspace(.4, 1, 4) * (n - 1) // 1 for j in [int(j)]]; b = K.id['bowl' + sd]
            out['on'][b] = dict(b=[0, 0, -1], pts=[r([*G[q], min(.75 * gap[q], .02)]) for q in dict.fromkeys(c)]); continue
        k = int(gap[1].mean() < gap[0].mean()); G, gap = G[k], gap[k]; n, w = gap.shape; f = np.linspace(0, 1, n)      # 치마 쪽 겹
        for j in range(3):
            b = K.id[f'bow{j + 1}{sd}']; tip = W3(K.bones[b].tail); q = near.query(tip)[1]; rows = [int(round(x * (n - 1))) for x in (np.linspace(j, j + 1, 4)[(0 if j == 0 else 1):] / 3)]; e = unit(G[rows[-2], -1] - G[rows[-2], 0]); e = e * np.sign(np.cross(unit(tip - K.head[b]), e) @ (tip - F[q]))
            out['on'][b] = dict(b=r(e), pts=[r([*G[i, c], min(.7 * gap[i, c], .03)]) for i in rows for c in (0, w // 4, w // 2, 3 * w // 4, w - 1)], w=pair(fi[q], fw[q]))
    return out


# ---------------------------------------------------------------- 가중치
def skirt_at(x, y, d):
    """치마 겉면에서 본 점의 각도(라디안, 앞이 0)와 높이(0 허리, 1 밑단)"""
    a = np.zeros(len(x)); t = (y - outfit.WAIST) / (outfit.HEM - 19 - outfit.WAIST)
    for _ in range(3):
        tc = np.clip(t, 0, 1)
        z = -(d - 846)
        a = np.arctan2(x / outfit.hw_(tc), z / np.where(z > 0, outfit.fd_(tc), outfit.bd_(tc)))
        t = (y - outfit.WAIST) / (outfit.hem_y(a) - outfit.WAIST)
    return a, t


class Skin:
    def __init__(self):
        self.bones = skeleton()
        self.id = {b.name: i for i, b in enumerate(self.bones)}
        self.head = W3(np.array([b.head for b in self.bones]))
        t = np.linspace(-.16, 1.0, 240)
        self.axis = np.concatenate([body.arm_axis(np.zeros(1)) + (body.arm_axis(np.array([.02])) - body.arm_axis(np.zeros(1))) / .02 * t[t < 0][:, None], body.arm_axis(t[t >= 0])])
        self.axis_t, self.axis_k = t, cKDTree(self.axis)

    def new(self, n):
        return np.zeros((n, len(self.bones)))

    TURN_Y = (470, 400)                                      # 허리에서 가슴으로 넘어가는 높이(px). 벨트(455~502) 위에 둠: 벨트는 허리 뼈에만 붙은 단단한 띠라, 그 높이의 몸과 옷도 허리를 따라야 벌어지거나 뚫지 않음

    def torso(self, W, y, k=1.0, neck=True):
        """등뼈를 따라 위아래로 섞음"""
        a1, a2 = S_(594, 548, y), S_(*self.TURN_Y, y)
        a3, a4 = (S_(366, 349, y), S_(334, 317, y)) if neck else (0 * y, 0 * y)
        for nm, w in (('hips', 1 - a1), ('spine', a1 * (1 - a2)), ('chest', a2 * (1 - a3)), ('neck', a3 * (1 - a4)), ('head', a4)):
            W[:, self.id[nm]] += w * k

    def mix(self, W, idx, w):
        """이미 있는 가중치 위에 idx 뼈를 w 만큼 덮음"""
        W *= (1 - w)[:, None]
        W[np.arange(len(W)), idx] += w

    def lr(self, name, x):
        return np.where(x >= 0, self.id[name + '.L'], self.id[name + '.R'])

    ELBOW, KNEE, ANKLE = .19, (730, 812), (874, 910)         # 관절이 휘는 폭: 넓을수록 꺾이지 않고 둥글게 휨 (팔은 길이에 대한 비율, 다리는 px)

    def arm(self, W, x, y, d, member):
        soft = self.ELBOW
        """팔: 어깨 -> 위팔 -> 아래팔 -> 손. member: 팔에 속하는 정도"""
        p = np.stack([np.abs(x), y, d], 1)
        rho, i = self.axis_k.query(p)
        t = self.axis_t[i]
        out = body._loft(body.T_TORSO, np.abs(x), y, d)
        a = np.maximum(S_(6, 32, out), S_(.10, .34, t)) * member(rho, t)
        # 어깨 위쪽은 관절을 지나는 세로 면을 사이에 두고 섞음: 팔을 들어도 공처럼 돌아 움푹 파이지 않음. 겨드랑이 쪽은 위의 식 그대로 (천이 날개처럼 늘어나지 않게)
        a = np.maximum(a, S_(46, 80, np.abs(x)) * S_(432, 404, y) * S_(ARM_R(t) + 14, ARM_R(t) + 2, rho))
        self.mix(W, self.lr('shoulder', x), .7 * S_(22, 56, np.abs(x)) * S_(440, 394, y) * (y < 445))
        self.mix(W, self.lr('arm', x), a)
        self.mix(W, self.lr('elbow', x), S_(.50 - soft, .50 + soft, t) * (a > .5))
        return rho, t, a

    def legs(self, W, x, y, d):
        ax = np.abs(x)
        lg = np.maximum(S_(604, 672, y) * S_(1, 20, ax), S_(664, 690, y))
        self.mix(W, self.lr('leg', x), lg)
        self.mix(W, self.lr('knee', x), S_(*self.KNEE, y))
        self.mix(W, self.lr('foot', x), S_(*self.ANKLE, y))
        self.mix(W, self.lr('toe', x), S_(830, 816, d) * (y > 900))

    def fingers(self, W, x, y, d, code):
        """손: 손목 앞쪽은 손뼈, 그 뒤는 가장 가까운 손가락 마디"""
        w, T, f, n, z = body.hand_frame()
        P = W3(np.stack([np.abs(x), y, d], 1))
        h = SXY * body.HAND_K
        q = (P - w) / h
        a, b, c = q @ f / body.LONGH, q @ n, q @ z
        on = (np.abs(x) > 100) & (y > 555) & (y < 700)
        self.mix(W, self.lr('hand', x), S_(-7, 5, (P - w) @ T / h) * on)
        i = np.where(on & (a > 2))[0]
        if not len(i):
            return
        best, bone, frac = np.full(len(i), 1e9), np.zeros(len(i), int), np.zeros(len(i))
        side = np.where(x[i] >= 0, '.L', '.R')
        for nm in ['thumb'] + list(FINGERS):
            J = np.array([self.bones[self.id[f'{nm}{k}.L']].head for k in (1, 2, 3)] + [self.bones[self.id[f'{nm}3.L']].tail])
            p = np.stack([np.abs(x[i]), y[i], d[i]], 1)
            for k in range(3):
                e = J[k + 1] - J[k]
                u = np.clip(((p - J[k]) @ e) / (e @ e), 0, 1)
                r = np.linalg.norm(p - J[k] - u[:, None] * e, axis=1) - (.9 if nm == 'thumb' else 0)
                r = r + np.where((code[i] > 0) & (code[i] != (0 if nm == 'thumb' else list(FINGERS).index(nm) + 1)), 1e3, 0)      # 손가락 통의 점은 그 손가락 뼈만 따름
                m = r < best
                best[m] = r[m]; frac[m] = (k + u)[m]
                bone[m] = [self.id[f'{nm}1{s}'] for s in side[m]]
        root = np.where(np.isin(bone, [self.id['thumb1.L'], self.id['thumb1.R']]), S_(5.5, 11.5, np.maximum(a[i], c[i] * .8 - 2)) * (c[i] > 6), S_(13.5, 20.5, a[i]))
        sub = np.zeros((len(W), 3))
        s1, s2 = S_(.82, 1.18, frac), S_(1.80, 2.20, frac)
        for k, w_ in enumerate(((1 - s1), s1 * (1 - s2), s1 * s2)):
            sub[i, k] = w_ * root
        keep = 1 - sub.sum(1)
        W *= keep[:, None]
        for k in range(3):
            W[i, bone + k] += sub[i, k]

    def chain(self, W, names, s, stops, k):
        """사슬: s 가 stops 를 지날 때마다 다음 마디로. k: 전체 비중 (n,)"""
        w = np.ones(len(s))
        for i, nm in enumerate(names):
            nx = S_(stops[i + 1] - (stops[i + 1] - stops[i]) * .48, stops[i + 1] + (stops[i + 1] - stops[i]) * .48, s) if i + 1 < len(names) else 0 * s
            W[:, self.id[nm]] += w * (1 - nx) * k
            w = w * nx

    def fringe(self, x, y):
        """앞머리와 구레나룻 위쪽 큰 가닥의 무게. 파츠에 상관없이 정면에서 본 자리로만 정함: 겹쳐 있는 가닥(앞머리 바깥 가닥과 구레나룻, 바탕 면과 다발)이 같은 자리에서는 똑같이 움직여, 흔들려도 서로 비집고 나오지 않음
        이마선 위는 머리. 가운데 -> 옆 -> 구레나룻 차례로 다음 묶음에 넘어감"""
        a = np.abs(x); c, s = 1 - S_(14, 50, a), S_(56, 74, a); W = self.new(len(x)); kb, ks = S_(150, 192, y), S_(198, 236, y)
        self.chain(W, ['bang1', 'bang2'], y, BANG_Y, c * kb)
        for q, sd in ((1, '.L'), (-1, '.R')): on = x * q > 0; self.chain(W, ['bang1' + sd, 'bang2' + sd], y, BANG_Y, (1 - c) * (1 - s) * kb * on); self.chain(W, ['sidelock1' + sd, 'sidelock2' + sd], y, LOCK_Y, s * ks * on)
        W[:, self.id['head']] = 1 - W.sum(1); return W

    def skirt(self, W, x, y, d, on):
        """치마 겉면의 각도·높이로 여덟 사슬에 나눔. on: 치마로 볼 점"""
        i = np.where(on)[0]
        if not len(i):
            return
        x, y, d = x[i], y[i], d[i]
        a, t = skirt_at(x, y, d); k = S_(-.01, .17, t)
        V = np.zeros((len(i), len(self.bones)))
        A = [(-180, 4, '')] + [(-q, j, '.R') for j, q in reversed(list(enumerate(SKIRT_A)))] + [(q, j, '.L') for j, q in enumerate(SKIRT_A)] + [(180, 4, '')]      # 뒤 가운데에서 이어짐
        deg = np.degrees(a)
        for m, (q, j, sd) in enumerate(A):
            w = np.ones(len(i))
            if m > 0:
                w = np.where(deg < q, S_(A[m - 1][0], q, deg), w)
            if m < len(A) - 1:
                w = np.where(deg >= q, 1 - S_(q, A[m + 1][0], deg), w)
            if w.max() > 0:
                self.chain(V, [f'skirt{j + 1}_{r}{sd}' for r in (1, 2, 3)], t, SKIRT_T, w)
        W[i] = W[i] * (1 - k)[:, None] + V * k[:, None]

    def onto_arm(self, x, y, d):
        """소매 위의 점 -> 그 안쪽 팔 표면의 자리"""
        p = np.stack([np.abs(x), y, d], 1)
        rho, i = self.axis_k.query(p)
        c = self.axis[i]
        q = c + (p - c) * np.minimum(1, ARM_R(self.axis_t[i]) / np.maximum(rho, 1e-6))[:, None]
        return q[:, 0] * np.where(x >= 0, 1, -1), q[:, 1], q[:, 2]

    def soften(self, m, W, free, radius):
        """free 인 점의 가중치를 메시를 따라 반경 radius(px) 만큼 번지게 함"""
        key = np.round(m.v * 20000).astype(np.int64)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.reshape(-1)
        k = len(first)
        f = inv[m.tri()]
        e = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0); e = e[e[:, 0] != e[:, 1]]
        fr = np.zeros(k, bool); fr[inv[free]] = True
        e = e[fr[e[:, 0]] | fr[e[:, 1]]]
        ln = np.linalg.norm(m.v[first[e[:, 0]]] - m.v[first[e[:, 1]]], axis=1) / SXY
        q = 1 / np.maximum(ln, 1.2)                          # 가까운 이웃일수록 크게
        from scipy.sparse import coo_matrix
        A = coo_matrix((np.r_[q, q], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(k, k)).tocsr()
        dg = np.maximum(np.asarray(A.sum(1)).ravel(), 1e-9)
        g = np.zeros((k, W.shape[1])); g[inv] = W
        for _ in range(int(np.clip(np.ceil(4 * (radius / np.median(ln)) ** 2 / 2), 4, 160))):
            g[fr] = .5 * g[fr] + .5 * ((A[fr] @ g) / dg[fr][:, None])
        return g[inv]

    def samples(self, m, W, tri_on):
        """겉면 위에 촘촘히 뿌린 점 (자리, 법선, 가중치)"""
        t = m.tri()[tri_on]
        a, b, c = (m.v[t[:, i]] for i in range(3))
        fn = np.cross(b - a, c - a); ar = np.linalg.norm(fn, axis=1) / 2
        n = np.maximum(1, np.ceil(ar / (2.6 * SXY) ** 2)).astype(int)
        i = np.repeat(np.arange(len(t)), n)
        rng = np.random.default_rng(3); r = rng.random((len(i), 2)); s = np.sqrt(r[:, 0])
        u = np.stack([1 - s, s * (1 - r[:, 1]), s * r[:, 1]], 1)
        u[np.r_[True, i[1:] != i[:-1]]] = 1 / 3
        T = t[i]
        p, N = (m.v[T] * u[..., None]).sum(1), unit(fn)[i]
        return cKDTree(p), cKDTree(np.concatenate([p, N * self.TURN], 1)), np.einsum('nk,nkj->nj', u, W[T])

    TURN = 14 * SXY                                          # 방향이 다른 면은 이만큼 멀리 있는 것으로 침

    def copy_from(self, v, n, sign, cloth=None):
        """가까운 겉면의 가중치. sign -1: 법선이 반대인 면에서 (안감 -> 맞은편 겉면), 0: 방향 무시"""
        near, near6, W = cloth or self.outer
        d, i = near.query(v, k=8) if sign == 0 else near6.query(np.concatenate([v, unit(n) * self.TURN * sign], 1), k=8)
        w = 1 / np.maximum(d, .3 * SXY) ** 4                 # 가장 가까운 몇 점의 평균
        w /= w.sum(1, keepdims=True)
        return np.einsum('nk,nkj->nj', w, W[i])

    def frill(self, m, W, k=.4):
        """어깨 프릴: 박음선은 끈과 가슴판의 가장자리와 똑같이 움직이고, 끝으로 갈수록 밑의 소매를 따라감 (끝에서 k 만큼, 벨트에 닿는 두 끝은 빼고)"""
        on = np.zeros(len(m.v), bool); on[np.r_[piece(m, 'strap'), piece(m, 'bib')]] = True; seam = self.samples(m, W, on[m.tri()].all(1)); f = np.hanning(27)[1:-1] / np.hanning(27).sum()
        for L in m.lat:
            if L['name'] != 'shoulder_frill': continue
            I = L['I']; S, R, C = I.shape; v = m.v[I].mean(0); A = self.copy_from(v[0], None, 0, seam); B = np.apply_along_axis(lambda c: np.convolve(np.pad(c, 12, mode='edge'), f, 'valid'), 1, self.copy_from(v.reshape(-1, 3), None, 0, self.sleeve).reshape(R, C, -1))      # B: 물결 두 개 폭으로 고르게
            w = k * np.r_[0, np.linspace(0, 1, R - 1)][:, None, None] ** 1.5 * (S_(.08, .34, np.linspace(0, 1, C)) * S_(.92, .68, np.linspace(0, 1, C)))[:, None]; W[I] = A * (1 - w) + B * w

    def bind(self, P):
        """모든 파츠의 뼈 무게를 정함 (m.bi, m.bw). 마지막에 겨드랑이의 몸이 바로 위 천의 무게를 60% 되물려받아, 둘이 거의 같이 움직임"""
        for p in P:
            for m in p['meshes']:
                m.nrm = normals(m) if m.nrm is None else m.nrm; m.bi, m.bw = top4(self.weights(p['id'], m))
        B_ = {p['id']: p['meshes'] for p in P}
        if 'base' in B_ and 'dress' in B_:
            m = B_['base'][0]; x, y, d = px(m.v); ax = np.abs(x); W = self.new(len(x)); r = np.arange(len(x))
            for k in range(4): np.add.at(W, (r, m.bi[:, k]), m.bw[:, k])
            on = S_(36, 50, ax) * S_(376, 394, y) * S_(484, 452, y); i = np.where(on > 0)[0]; s = (.6 * on[i] * S_(26, 14, self.outer[0].query(m.v[i])[0] / SXY))[:, None]
            W[i] = W[i] * (1 - s) + self.copy_from(m.v[i], None, 0) * s
            if self.gusset: s = (.75 * on[i] * S_(11.5, 9, self.gusset[0].query(m.v[i])[0] / SXY))[:, None]; W[i] = W[i] * (1 - s) + self.copy_from(m.v[i], None, 0, self.gusset) * s      # 겨드랑이 속감에 붙은 살갗은 속감을 따라감
            m.bi, m.bw = top4(self.soften(m, W, on > .02, 3.0))

    # ---- 파츠별
    def weights(self, pid, m):
        x, y, d = px(m.v)
        n = len(m.v)
        W = self.new(n)
        tri = m.tri()
        mats = getattr(m, 'mats', None) or [m.mat]
        tm = getattr(m, 'tm', None)
        tm = np.zeros(len(tri), int) if tm is None else tm
        of = lambda *names: np.isin(np.arange(n), tri[np.isin(tm, [mats.index(q) for q in names if q in mats])])
        I = self.id
        if pid == 'base':
            self.torso(W, y)
            far = (np.abs(x) > 96) & (y > 480)               # 몸통에서 떨어진 곳은 모두 팔 (손목이 굵어지는 곳에 몸통 뼈가 섞이지 않게)
            self.arm(W, x, y, d, lambda r, t: np.maximum(S_(ARM_R(t) + 7, ARM_R(t) + 1.5, r), far))
            self.legs(W, x, y, d)
            self.fingers(W, x, y, d, np.where(of('skin') & ~of('palm') & (np.abs(x) > 100), np.round((np.zeros(n) if m.uv is None else m.uv[:, 0]) * 16), 0).astype(int))
            sh = (np.abs(x) > 34) & (np.abs(x) < 140) & (y > 358) & (y < 480)
            W = self.soften(m, W, sh, 8.0); self.bare = self.samples(m, W, ((np.abs(x) < 150) & (y > 345) & (y < 520))[tri].all(1))      # 어깨·겨드랑이: 부드럽게. 원피스가 이 무게를 물려받음
        elif pid in ('face', 'eyeWhite', 'lashes', 'brows', 'mouth'):
            W[:, I['head']] = 1
            nk = getattr(m, 'neck', None)
            if nk is not None:                               # 목: 턱 밑에서 아래로 갈수록 머리 -> 목 -> 가슴. 목둘레에서는 몸통과 같은 식이라 벌어지지 않음
                V = self.new(n); a3 = S_(366, 349, y); V[:, I['chest']] = 1 - a3; V[:, I['neck']] = a3
                k = S_(.02, .58, nk)[:, None]; W = W * (1 - k) + V * k
            if pid == 'face': self.nape = self.samples(m, W, ((y > 292) & (d > 838))[tri].all(1))      # 목덜미의 잔머리가 물려받음
        elif pid == 'iris':
            W[np.arange(n), self.lr('eye', x)] = 1
        elif pid == 'ears':
            W[:, I['head']] = 1
            self.mix(W, self.lr('ear', x), S_(106, 132, np.abs(x)))
        elif pid == 'headdress':
            W[:, I['head']] = 1
        elif pid in ('bangC', 'bangL', 'bangR'): W = self.fringe(x, y)
        elif pid == 'ahoge':                                 # 바보털: 곡선을 따라간 위치
            W[:, I['head']] = 1
            c = np.concatenate([[self.bones[I[f'ahoge{i}']].head for i in (1, 2, 3)], [self.bones[I['ahoge3']].tail]])
            q = curve(c, 80); f = cKDTree(q).query(np.stack([x, y, d], 1))[1] / 79 * 3
            V = self.new(n); self.chain(V, ['ahoge1', 'ahoge2', 'ahoge3'], f, [0, 1, 2, 3], np.ones(n))
            k = S_(0, .30, f); W = W * (1 - k)[:, None] + V * k[:, None]
        elif pid in ('sideL', 'sideR'):                      # 구레나룻: 위쪽 큰 가닥은 두 마디, 어깨로 내려오는 가닥은 네 마디
            W = self.fringe(x, y); st = of('hair_lock'); W[st] = 0; W[st, I['head']] = 1
            for s, sd in ((1, '.L'), (-1, '.R')):
                V = self.new(n); self.chain(V, [f'strand{i}{sd}' for i in (1, 2, 3, 4)], y, [p[1] for p in STRAND], np.ones(n))
                k = np.where(st & (x * s > 0), S_(288, 318, y), 0)
                W = W * (1 - k)[:, None] + V * k[:, None]
        elif pid == 'hairBack':
            W[:, I['head']] = 1
            u, w_ = x / hair.EX(y), (d - hair.EC(y)) / hair.ED(y)
            aa = np.abs(np.degrees(np.arctan2(u, w_)))
            aa = np.minimum(aa, 80)
            k = S_(296, 336, y); k[piece(m, 'scalp', 'nape')] = 0      # 두상에 붙은 머리는 머리만 따라감
            V = self.new(n)
            for j, q in enumerate(HAIR_A):
                w = np.ones(n)
                if j > 0:
                    w = np.where(aa < q, S_(HAIR_A[j - 1], q, aa), w)
                if j < len(HAIR_A) - 1:
                    w = np.where(aa >= q, 1 - S_(q, HAIR_A[j + 1], aa), w)
                if j == 0:
                    self.chain(V, [f'hair0_{r + 1}' for r in range(5)], y, HAIR_YS, w)
                else:
                    for s, sd in ((1, '.L'), (-1, '.R')):
                        self.chain(V, [f'hair{j}_{r + 1}{sd}' for r in range(5)], y, HAIR_YS, w * ((x * s > 0) | ((x == 0) & (s > 0))))
            W = W * (1 - k)[:, None] + V * k[:, None]
            i = piece(m, 'nape')
            if len(i) and getattr(self, 'nape', None) is not None: k = S_(300, 312, y[i])[:, None]; W[i] = W[i] * (1 - k) + self.copy_from(m.v[i], None, 0, self.nape) * k      # 목에 붙은 잔머리는 밑의 살갗과 같이 움직임
        elif pid == 'dress':
            self.torso(W, y, neck=False)
            sl = of('sleeve') | (of('frill') & (y < 645) & (np.abs(x) > 100) & (y > 540))
            rho, t = self.axis_k.query(np.stack([np.abs(x), y, d], 1)); t = self.axis_t[t]
            r_, R_ = outfit.body_r(x, y, d)
            sl |= of('lining') & (t > .42) & (rho < outfit.SLV(np.clip(t, -.13, .88)) + 3) & (np.abs(x) > 60) & (r_ > R_ + 3)      # 소매 속 아래쪽은 겉과 같은 식 (치마 안감은 빼고)
            inner = of('lining') & (np.abs(x) > 34) & (y > 372) & (y < 492) & ~sl
            # 소매: 그 안쪽 팔 표면과 같은 값 (팔이 옷을 뚫지 않게)
            ax_, ay_, ad_ = self.onto_arm(x, y, d)
            V = self.new(n); self.torso(V, ay_, neck=False)
            self.arm(V, ax_, ay_, ad_, lambda r, q: np.ones(n))
            # 몸판: 몸통 + 어깨
            self.mix(W, self.lr('shoulder', x), .7 * S_(22, 56, np.abs(x)) * S_(440, 394, y) * (y < 445))
            W = np.where(sl[:, None], V, W)
            free = of('dress', 'sleeve') & (np.abs(x) > 30) & (np.abs(x) < 150) & (y > 366) & (y < 488)
            if getattr(self, 'bare', None) is not None:      # 어깨·겨드랑이의 천은 같은 쪽을 보는 몸의 무게를 물려받음 (팔을 크게 들어도 몸이 천 밖으로 나오지 않게)
                i = np.where(free)[0]; ax = np.abs(x[i]); k = (S_(30, 44, ax) * S_(150, 128, ax) * S_(366, 378, y[i]) * S_(488, 462, y[i]))[:, None]
                W[i] = W[i] * (1 - k) + self.copy_from(m.v[i], m.nrm[i], 1, self.bare) * k
            # 소매 머리: 진동둘레 쪽은 어깨에 남고 아래로 갈수록 팔을 따라감. 팔을 들어도 소매가 끈과 어깨 프릴을 덮치지 않고 그 밑에 눌려 있음 (겨드랑이 쪽은 그대로)
            gus = piece(m, 'gusset'); i = np.setdiff1d(np.where(of('sleeve') & (y < 480) & (np.abs(x) < 150))[0], gus); p = np.stack([np.abs(x), y, d], 1)[i]; rho, j = self.axis_k.query(p); T = unit(np.gradient(self.axis, axis=0))[j]; o = unit(np.array([1.0, 0, 0]) - T * T[:, :1])      # o: 팔의 바깥쪽
            J, H = self.lr('arm', x[i]), self.lr('shoulder', x[i]); mv = S_(-.6, .1, ((p - self.axis[j]) * o).sum(1) / np.maximum(rho, 1e-6)) * np.maximum(W[i, J] - np.clip((self.axis_t[j] + .25) / .47, 0, 1), 0); W[i, J] -= mv; W[i, H] += mv * .7; W[i, I['chest']] += mv * .3
            for _ in range(2): W = self.soften(m, W, free, 4.0 if getattr(self, 'bare', None) is not None else 11.0)
            if getattr(self, 'bare', None) is not None: k = .75 * S_(400, 384, y[gus])[:, None]; W[gus] = W[gus] * (1 - k) + self.copy_from(m.v[gus], None, 0, self.bare) * k      # 어깨 위쪽의 속감은 살갗에 더 붙어 다님
            self.skirt(W, x, y, d, ~sl & ~inner & (y > 494))
            # 안감: 맞은편 겉면과 같은 값
            gus = np.isin(np.arange(n), gus)[tri].all(1); self.outer = self.samples(m, W, np.isin(tm, [mats.index(q) for q in ('dress', 'sleeve')]) & ~gus)
            self.gusset = self.samples(m, W, gus) if gus.any() else None
            self.under = self.samples(m, W, tm == mats.index('dress'))      # 리본, 끈, 가슴판이 얹히는 천 (소매는 빼고)
            self.sleeve = self.samples(m, W, (tm == mats.index('sleeve')) & ~gus)      # 어깨 프릴이 얹히는 천
            W[inner] = self.copy_from(m.v[inner], m.nrm[inner], -1)
        elif pid == 'apron':
            self.torso(W, y, neck=False)
            low = of('apron') | (of('frill') & (y > 488)) | (of('plain', 'lining') & (y > 503))
            self.skirt(W, x, y, d, low)
            top = ~low & (y < 452) & ~of('ribbon')           # 가슴판·끈·어깨 프릴: 바로 아래 원피스를 따라감
            if getattr(self, 'outer', None) is not None:
                i = np.where(top)[0]; k = S_(452, 436, y[i])[:, None]
                W[i] = W[i] * (1 - k) + self.copy_from(m.v[i], None, 0, self.under) * k      # 소매가 아니라 몸판을 따라감: 팔을 움직여도 끈은 어깨에 붙어 있음
                W = self.soften(m, W, top & (np.abs(x) > 40), 9.0); self.frill(m, W)
            for i in bits(m, np.ones(n, bool)):              # 벨트와 단추: 단단한 것은 조각 하나에 같은 무게만 줌 (점마다 다르면 몸을 비틀 때 천처럼 늘어남). 벨트와 금단추는 허리 뼈, 가슴판 단추는 붙은 자리의 천
                if of('corset', 'gold')[i].any(): W[i] = 0; W[i, I['spine']] = 1
                elif of('shoe')[i].any(): W[i] = W[i].mean(0)
            rb = of('ribbon')
            if rb.any():                                     # 허리 리본: 조각마다 제 뼈만 따름. 치마 천의 무게를 섞으면 치마가 펄럭일 때 천처럼 늘어나고 찌그러지므로 섞지 않음
                for i in bits(m, rb):
                    sd = '.L' if x[i].mean() > 0 else '.R'; W[i] = 0
                    if y[i].max() > 600:                     # 늘어진 꼬리: 세 마디
                        c = outfit.tail_mid(1 if sd == '.L' else -1, np.linspace(0, 1, 100)); f = cKDTree(c).query(np.stack([x[i], y[i], d[i]], 1))[1] / 99
                        V = self.new(len(i)); self.chain(V, [f'bow{k}{sd}' for k in (1, 2, 3)], f, [0, 1 / 3, 2 / 3, 1], np.ones(len(i))); W[i] = V
                    else: W[i, I['bowl' + sd if np.abs(x[i]).max() > 50 else 'bow0']] = 1      # 고리는 통째로 하나. 매듭과 속 매듭은 벨트에 붙어 감
        elif pid in ('socks', 'shoes'):
            self.torso(W, y); self.legs(W, x, y, d)
            if pid == 'shoes':                               # 단단한 신발: 앞코만 살짝 꺾임
                W[:] = 0
                W[np.arange(n), self.lr('foot', x)] = 1
                self.mix(W, self.lr('toe', x), S_(826, 806, d))
        elif pid == 'chest':
            W[:, I['chest']] = 1
        elif pid == 'skirtRibbons':                          # 점마다 바로 밑의 치마 천과 같은 가중치
            W[:] = self.copy_from(m.v, None, 0, self.under)
        elif pid == 'tail':
            W[:, I['hips']] = 1
            q = _tail_curve()(np.linspace(0, 1, 300))
            f = cKDTree(q).query(np.stack([x, y, d], 1))[1] / 299
            V = self.new(n); self.chain(V, [f'tail{i + 1}' for i in range(6)], f, TAIL_F, np.ones(n))
            k = S_(.0, .12, f)
            W = W * (1 - k)[:, None] + V * k[:, None]
            up, dn = (self.bones[I[q_]] for q_ in ('fluke1', 'fluke2'))
            for b in (up, dn):
                e = b.tail - b.head
                u = ((np.stack([x, y, d], 1) - b.head) @ e) / (e @ e)
                lat = x * np.sign(b.tail[0])
                self.mix(W, np.full(n, I[b.name]), S_(.12, .50, u) * S_(6, 30, lat) * (f > .9))
        else:
            raise KeyError(pid)
        # 같은 자리 점은 같은 가중치 (이음매가 벌어지지 않게)
        key = np.round(m.v * 20000).astype(np.int64)
        _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.reshape(-1)
        A = np.zeros((inv.max() + 1, W.shape[1])); np.add.at(A, inv, W)
        W = A[inv]
        W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
        return W


def piece(m, *names):
    """겹쳐 넣은 조각(lattice.stack) 가운데 이름이 names 인 것의 점 번호"""
    j = [L['I'].reshape(-1) for L in getattr(m, 'lat', None) or [] if L['name'] in names]; return np.unique(np.concatenate(j)) if j else np.zeros(0, int)


def bits(m, on):
    """점 on 을 이루는 닫힌 조각마다의 점 번호. 허리 리본이면 고리 둘, 매듭, 속 매듭, 늘어진 꼬리 둘"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    w = np.unique(np.round(m.v * 20000).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1); t = m.tri(); q = w[t[on[t].all(1)]]; n = len(w)
    c = connected_components(coo_matrix((np.ones(len(q) * 2), (np.r_[q[:, 0], q[:, 1]], np.r_[q[:, 1], q[:, 2]])), shape=(n, n)), directed=False)[1][w]; return [np.where(c == k)[0] for k in np.unique(c[on])]      # 한 점으로 모인 끝의 겹친 점까지


def top4(W):
    """영향이 큰 뼈 4개만 -> (뼈 번호, 가중치)"""
    i = np.argsort(-W, 1)[:, :4]
    w = np.take_along_axis(W, i, 1)
    w[w < .012] = 0
    w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
    i[w == 0] = 0
    return i, w


# ---------------------------------------------------------------- 자세
def rot(axis, deg):
    a = unit(np.asarray(axis, float)); t = np.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K


def between(u, v):
    """방향 u 를 v 로 돌리는 회전"""
    u, v = unit(np.asarray(u, float)), unit(np.asarray(v, float))
    c = np.cross(u, v); s = np.linalg.norm(c)
    return np.eye(3) if s < 1e-9 else rot(c / s, np.degrees(np.arctan2(s, u @ v)))


def pose(skin, R):
    """R: {뼈 이름: 부모 기준 3x3 회전(월드 축)} -> 뼈마다 4x4 (기본 자세 -> 새 자세). 허리 리본의 매듭(bow0)은 가슴 회전의 BOW_TIE 만큼 저절로 돎"""
    from scipy.spatial.transform import Rotation
    if 'chest' in R: R = {'bow0': Rotation.from_rotvec(Rotation.from_matrix(R['chest']).as_rotvec() * BOW_TIE).as_matrix(), **R}
    M = []
    for i, b in enumerate(skin.bones):
        T = np.eye(4)
        h = skin.head[i]
        r = R.get(b.name, np.eye(3))
        T[:3, :3] = r; T[:3, 3] = h - r @ h
        M.append(T if b.parent is None else M[skin.id[b.parent]] @ T)
    return np.array(M)


def arm_pose(skin, down):
    """팔 전체를 수평에서 down 도 내린 자세로 (0 = T 자세). 손가락은 팔 방향으로 펴고 손바닥은 아래로"""
    R = {}
    for s, t in ((1, '.L'), (-1, '.R')):
        g = np.array([s * np.cos(np.radians(down)), -np.sin(np.radians(down)), 0])
        P = lambda n: skin.head[skin.id[n + t]]
        hand_end = (P('middle1') + P('ring1')) / 2
        up, lo, ha = P('elbow') - P('arm'), P('hand') - P('elbow'), hand_end - P('hand')
        a = between(up, g)
        b = between(a @ lo, g)
        c = between(b @ a @ ha, g)
        up = c @ b @ a @ (body.hand_frame()[3] * [s, 1, 1]); to = np.array([0, 1.0, 0]); to = unit(to - g * (to @ g)); c = between(up - g * (up @ g), to) @ c      # 손등이 정확히 위를 보게 (유니티·MMD 의 손바닥 기준과 같게)
        R['arm' + t] = a; R['elbow' + t] = a.T @ b @ a; R['hand' + t] = (b @ a).T @ c @ (b @ a)
    return R


def drawing_pose(view, skin=None):
    """원본 삼면도는 그림마다 꼬리 자세가 다름. 보기(front/side/back)마다 {뼈: (부모 기준 회전, 이동)}.
    꼬리 각도(data/tailpose.json)는 tools/tailfit.py 가 그림의 윤곽에 맞춰 찾은 값. 후면 그림은 꼬리가 치마 위에 그려져 있지만,
    사용자 요청대로 치마 속을 지나 밑단 아래로만 나오게 함"""
    J = json.load(open('data/tailpose.json'))[view]
    rv = lambda v: rot(v, np.degrees(np.linalg.norm(v))) if np.linalg.norm(v) > 1e-9 else np.eye(3)
    R = {n: (rv(np.array(v)), np.zeros(3)) for n, v in J.items() if n != 'shift'}
    I = np.eye(3); skin = skin or Skin()
    if view == 'side':
        R['ahoge1'] = (rot([0, 1, 0], 35), np.zeros(3))
        R['leg.R'] = (rot([1, 0, 0], -1.8), np.zeros(3))      # 먼 쪽 다리가 살짝 앞으로 보임
        P = lambda n, k=0: W3(getattr(skin.bones[skin.id[n]], 'tail' if k else 'head'))
        th, fi = unit(P('thumb3.L', 1) - P('thumb1.L')), unit(P('middle3.L', 1) - P('middle1.L'))
        R['thumb1.L'] = (between(th, unit(fi * .85 + th * .15)), np.zeros(3))      # 엄지를 손에 붙임
        for s, t in ((1, '.L'), (-1, '.R')):                 # 꼬리에 들린 치마 뒤
            for j, a in ((3, -3), (4, -6)):
                f = np.radians(SKIRT_A[j - 1]) * s; R[f'skirt{j}_1{t}'] = (rot([np.cos(f), 0, -np.sin(f)], a), np.zeros(3))
        R['skirt5_1'] = (rot([-1, 0, 0], -7), np.zeros(3))
    if view in ('front', 'back'):                             # 그림의 손은 조금 더 벌어지고 아래로 처짐
        for s, t in ((1, '.L'), (-1, '.R')):
            R['elbow' + t] = (rot([0, 0, 1], 3.0 * s), np.zeros(3)); R['hand' + t] = (rot([0, 0, 1], -12.0 * s), np.zeros(3))
    if view == 'front':
        R['leg.R'] = (rot([0, 0, 1], -1.7), np.zeros(3))
    if view == 'back':
        R['tail1'] = (R['tail1'][0], np.array(J['shift']))
        R['ahoge1'] = (rot([0, 1, 0], 180), np.array([.41, 0, .24]))      # 뿌리 쪽은 머리띠 프릴 뒤에 가려지게
    return R


def deform(v, idx, w, M):
    h = np.concatenate([v, np.ones((len(v), 1))], 1)
    return sum(w[:, k:k + 1] * np.einsum('nij,nj->ni', M[idx[:, k], :3], h) for k in range(4))


def deform_n(n, idx, w, M):
    return unit(sum(w[:, k:k + 1] * np.einsum('nij,nj->ni', M[idx[:, k], :3, :3], n) for k in range(4)))


def rebase(v, n, idx, w, M, keep=(.6, .1, 388, 416)):
    """다른 기준 자세(T 자세, A 자세)로 저장할 점과 법선.
    deform 으로 옮긴 자리를 저장하면, 팔을 도로 내릴 때 두 번 섞이면서 어깨처럼 무게가 나뉜 자리가 오그라들어 천이 뒤집힘.
    거꾸로 푼 자리를 저장하면 팔을 원래 각도로 내렸을 때 원래 모양이 그대로 나오지만, 팔을 들면 그 자리가 부풂.
    keep: 거꾸로 푼 자리를 쓰는 몫. (어깨 위, 그 아래, 바뀌기 시작하는 높이, 끝나는 높이) 어깨 위는 내린 팔에, 옆구리 쪽은 든 팔에 맞춤"""
    B = np.linalg.inv(M); A = sum(w[:, k, None, None] * B[idx[:, k]] for k in range(4)); A = A / A[:, 3:4, 3:4]
    p, q = np.linalg.solve(A[:, :3, :3], (v - A[:, :3, 3])[..., None])[..., 0], unit(np.linalg.solve(A[:, :3, :3], n[..., None])[..., 0])
    a, b, y0, y1 = keep; k = (b + (a - b) * S_(y1, y0, px(v)[1]))[:, None]
    return p * k + deform(v, idx, w, M) * (1 - k), unit(q * k + deform_n(n, idx, w, M) * (1 - k))
