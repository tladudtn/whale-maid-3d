"""장신구: 메이드 머리띠, 리본(공용 나비 리본), 브로치, 지느러미 귀"""
import re

import numpy as np

import hair
import lattice
from geo import *
from paint import Canvas
from geo import rgb


def frame(n, up=(0, 1, 0)):
    """바깥 방향 n 을 보는 자리의 (오른쪽, 위, 바깥)"""
    n = unit(np.asarray(n, float))
    r = unit(np.cross(up, n))
    return r, np.cross(n, r), n


def every(n, **k):
    """n 칸 고리에서 판마다 고르게 남길 칸. every(24, web=12, mmd=8, vrc=6)"""
    return {a: tuple(range(0, n + 1, n // b)) for a, b in k.items()}


def bead(c, r, fr, n=24, m=9, cols=None, **kw):
    """단추·보석처럼 바깥을 보는 둥근 알. r: (가로, 세로, 두께). 꼭짓점이 바깥을 보게 놓아 정면 윤곽이 고른 다각형이 됨"""
    x, u, z = fr; q = ellipsoid(c, np.array([r[1], r[2], r[0]]), n, m, rot=np.stack([u, z, x], 1), **kw); q = orient(q); q.how = dict(cols=cols or every(n, web=12, mmd=12, vrc=8)); return q


def place(P, c, fr):
    r, u, n = fr
    return np.asarray(c, float) + P[..., 0:1] * r + P[..., 1:2] * u + P[..., 2:3] * n


def capdir(m, t, d):
    """막는 면이 d 방향을 보도록"""
    a, b, c = (m.v[t[:, i]] for i in range(3))
    return t if (np.cross(b - a, c - a).sum(0) * d).sum() > 0 else t[:, ::-1]


# ---------------------------------------------------------------- 나비 리본
def bow(c, fr, w, h, hk, depth, cell, name, mat='ribbon', droop=0.0, knot=None, tails=(), tail_cell=None, flare=0.12, nu=17, nv=15, knot_cell=None, asym=1.0, sk=0.0, pf=.93, zk=.55, dome=False):
    """w: 한쪽 고리 길이, h: 바깥 끝 반높이, hk: 매듭 쪽 반높이. cell: 텍스처 칸 (x0, y0, x1, y1). zk: 뒤쪽이 부푼 정도 (앞쪽의 몇 배. 높이 -1~1 의 함수도 됨), dome: 매듭의 위아래 끝을 둥글게 닫음"""
    nu, nv = res(nu, 7), res(nv, 7) | 1
    out = []
    box = lambda U, V, q: np.stack([q[0] + (q[2] - q[0]) * U, q[1] + (q[3] - q[1]) * V], -1)
    u = np.linspace(0, 1, nu)[None, :]
    v = np.linspace(-1, 1, nv)[:, None]
    for s in (1, -1):
        e = u ** .72
        half = (hk + (h - hk) * e) * (1 - .10 * smooth(.86, 1, u))
        y = v * half - droop * u ** 1.6 + (asym - 1) * u * h * .5
        x = w * u * (1 + flare * (1 - v ** 2) * -.35 * smooth(.6, 1, u)) * (1 - sk * (1 - v) / 2 * u) * (1 - .055 * np.abs(v) ** 7 * smooth(.72, 1, u)) + .02 * w
        puff = np.sin(np.pi * np.clip(u * pf + .05, 0, 1)) ** .62 * (1 - .30 * smooth(.86, 1, u) * (pf < .9))
        lens = np.clip(1 - v ** 2, 0, 1) ** .55
        fold = .28 * np.exp(-((v - .02) / .16) ** 2) * (1 - smooth(.15, .7, u)) + .16 * np.exp(-((np.abs(v) - .52) / .13) ** 2) * (1 - smooth(.2, .75, u))
        zf = depth * puff * (lens - fold) + depth * .10
        zb = -depth * (zk(v) if callable(zk) else zk) * puff * lens - depth * .10
        F = np.stack(np.broadcast_arrays(s * x, y, zf), -1)
        K = np.stack(np.broadcast_arrays(s * x, y, zb), -1)
        ring = np.concatenate([F, K[-2:0:-1]], 0)            # v 방향으로 한 바퀴
        U = np.broadcast_to(u, F.shape[:2]); V = np.broadcast_to((v + 1) / 2, F.shape[:2])
        uv = box(U, 1 - V, cell)
        uvr = np.concatenate([uv, uv[-2:0:-1]], 0)
        P_ = np.concatenate([ring, ring[:1]], 0)
        m = grid(place(P_, c, fr), uv=np.concatenate([uvr, uvr[:1]], 0), mat=mat, name=name + ('_loop_L' if s > 0 else '_loop_R'))
        # 바깥 끝·매듭 쪽 막기
        rows = P_.shape[0]
        idx = np.arange(rows * nu).reshape(rows, nu)
        for col in (0, nu - 1):
            ids = idx[:-1, col]
            k = len(m.v)
            m.v = np.vstack([m.v, m.v[ids].mean(0)[None]]); m.uv = np.vstack([m.uv, m.uv[ids].mean(0)[None]])
            nx = np.roll(ids, -1)
            t = np.stack([ids, nx, np.full(len(ids), k)], 1)
            m.t = np.concatenate([m.t, capdir(m, t, (1 if col else -1) * s * fr[0])])
        side_ = Mesh(m.v, m.q)
        if (normals(side_)[(nv // 2) * nu + nu // 2] * fr[2]).sum() < 0:
            m.q = m.q[:, ::-1]
        m.how = dict(share=(re.sub('_[LR]$', '', name) + '_loop', -1)); out.append(m)
    # 매듭
    kw, kh, kd = knot or (w * .16, hk * 1.25, depth * .75)
    ny = 11 if dome else 7
    yy = np.linspace(-1, 1, ny)[:, None]
    th = np.linspace(0, 2 * np.pi, 21)
    prof_ = (1 - .14 * (1 - yy ** 2)) * (1 - .25 * np.abs(yy) ** 6)
    close = 1.0
    if dome: a = yy * np.pi / 2; yy = np.sin(a); close = np.maximum(np.cos(a), 0) ** .5; prof_ = (1 - .14 * (1 - yy ** 2)) * close      # 끝으로 갈수록 오므려 한 점으로 닫음
    X = kw * np.sign(np.sin(th)) * np.abs(np.sin(th)) ** .8 * prof_
    Z = kd * np.sign(np.cos(th)) * np.abs(np.cos(th)) ** .8 * (1 - .22 * np.abs(yy) ** 4) * close + depth * .12
    m = grid(place(np.stack(np.broadcast_arrays(X, yy * kh, Z), -1), c, fr), mat=mat, name=name + '_knot')
    kc = knot_cell or cell
    m.uv = box(np.clip(.5 + m.uv[:, 0] * 0 + (np.tile(np.sin(th), ny)) * .45, 0, 1), 1 - m.uv[:, 1], kc)
    for row, rev in ((0, True), (ny - 1, False)):
        ids = np.arange(20) + row * 21
        k = len(m.v)
        m.v = np.vstack([m.v, m.v[ids].mean(0)[None]]); m.uv = np.vstack([m.uv, m.uv[ids].mean(0)[None]])
        t = np.stack([ids, ids + 1, np.full(20, k)], 1)
        m.t = np.concatenate([m.t, capdir(m, t, (-1 if rev else 1) * fr[1])])
    if (normals(Mesh(m.v, m.q))[3 * 21] * fr[2]).sum() < 0:      # 가운데 줄, 정면(th = 0) 점
        m.q = m.q[:, ::-1]
    out.append(m)
    # 꼬리: (x0, y0) -> 점들, 폭 시작/끝, 갈라진 끝 깊이
    for i, T in enumerate(tails):
        out.append(tail_strip([place(np.asarray(q, float), c, fr) for q in T['path']], T['w0'], T['w1'], fr, T.get('notch', .35), tail_cell or cell, f'{name}_tail_{i}', mat, T.get('wave', 0.0), T.get('skew', 0.0)))
    return out


def tail_strip(path, w0, w1, fr, notch, cell, name, mat, wave=0.0, skew=0.0, n=22, nv=9, th=.02, normals_=None, lift=None):
    """리본 꼬리: 끝이 V 자로 갈라진 얇은 띠. lift: 띠의 점마다 더 옮길 양 (길이 자리 0~1, 폭 자리 -1~1) -> 벡터"""
    n, nv = res(n, 7), res(nv, 5) | 1
    t = np.linspace(0, 1, n)
    C = curve(np.array(path), n)
    T = unit(np.gradient(C, axis=0))
    N = unit(np.asarray(fr[2] if normals_ is None else normals_, float) - (T @ np.asarray(fr[2], float))[:, None] * T) if normals_ is None else normals_(t, C, T)
    S = np.cross(N, T)
    v = np.linspace(-1, 1, nv)
    wd = (w0 + (w1 - w0) * t ** .9)[:, None]
    cut = smooth(.62, 1, t)[:, None] * (notch * w1 * (1 - np.abs(v)[None]) * -1 + skew * v[None] * w1)
    P_ = C[:, None] + S[:, None] * (v[None] * wd)[..., None] + T[:, None] * cut[..., None] + N[:, None] * (wave * np.sin(t[:, None] * np.pi * 1.6 + v[None] * 1.2) * t[:, None])[..., None]
    if lift is not None: P_ = P_ + lift(t[:, None], v[None])
    uv = np.stack([cell[0] + (cell[2] - cell[0]) * np.broadcast_to((v + 1) / 2, (n, nv)), cell[1] + (cell[3] - cell[1]) * np.broadcast_to(t[:, None], (n, nv))], -1)
    m = grid(P_, uv=uv, mat=mat, name=name)
    if (normals(m).mean(0) * N.mean(0)).sum() < 0:
        m.flip()
    m = solidify(m, th, .5); m.how = dict(share=(re.sub('(_[LR])?(_tail.*)?$', '', name) + '_tail', -1)); return m


# ---------------------------------------------------------------- 메이드 머리띠
def _band_curves(n):
    """머리띠 앞/뒤 가장자리 3D 곡선 (캐릭터 오른쪽 끝 -> 왼쪽 끝)"""
    out = []
    for q in (hair.BAND_F, hair.BAND_B):
        d, y = q[:, 0], q[:, 1]
        c = 868.0
        x = hair.Wd(y) * np.clip(1 - (np.clip(c - d, 0, None) / np.maximum(c - hair.Fd(y), .01)) ** 2.1, 0, 1) ** (1 / 2.1)
        x[0] = 0
        right = H(CX + x, y, d)
        left = right[::-1] * [-1, 1, 1]
        out.append(curve(np.concatenate([left[:-1], right]), n))
    return out


def headdress():
    n = 145 if DETAIL >= 1 else 73
    Fr, Bk = _band_curves(n)
    ctr = H(CX, 225, 862)
    mid = (Fr + Bk) / 2
    T = unit(np.gradient(mid, axis=0))
    back = Bk - Fr
    back = unit(back - (back * T).sum(1, keepdims=True) * T)
    N = unit(np.cross(back, T))
    N *= np.sign((N * (mid - ctr)).sum(1, keepdims=True))
    out = []
    # 띠
    k = np.linspace(0, 1, 5)
    P_ = np.stack([Fr * (1 - a) + Bk * a + N * (.026 + .040 * a + .010 * np.sin(np.pi * a)) for a in k])      # 뒤쪽을 들어 앞에서 띠가 보이게
    m = grid(P_, mat='frill', name='band')
    if (normals(m)[len(m.v) // 2] * N[n // 2]).sum() < 0:
        m.flip()
    m = solidify(m, .035)
    m.uv = np.stack([np.full(len(m.v), .32), np.full(len(m.v), .85)], 1); m.how = dict(sym=True, loose=.3)      # 파란 머리와 맞닿는 흰 테두리라 각이 잘 보임
    out.append(m)
    # 주름 장식: 위로 갈수록 넓어지는 둥근 주름 9개, 사이는 뒤로 접혀 들어감
    M = 9
    nv = res(10, 4)
    h_ = np.array([0, .20, .38, .52, .62, .69, .74, .775, .81, .90, 1.0]) if DETAIL >= 1 else np.array([0, .42, .66, .775, .82, 1.0])
    s = np.unique(np.concatenate([(k_ + .5 + c * h_ / 2) / M for k_ in range(M) for c in (1, -1)]).round(9))
    nu = len(s)
    idx = s * (n - 1)
    it = lambda a: np.stack([np.interp(idx, np.arange(n), a[:, i]) for i in range(3)], 1)
    base, nn, bb, tt = it(Bk * .72 + Fr * .28), unit(it(N)), unit(it(back)), unit(it(T))
    f = s * M - np.floor(np.minimum(s * M, M - 1e-6))
    c = (f - .5) * 2                                         # -1 이음매 .. 0 가운데 .. 1 이음매
    e = np.abs(c)
    top = np.where(e < .79, .84 + .16 * np.clip(1 - (e / .80) ** 3.6, 0, 1) ** .5, .76)      # 둥근 윗선, 골은 한 단 낮게
    Hh = prof([(0, .300), (.35, .312), (.65, .298), (1, .240)])(np.abs(s * 2 - 1)) * top
    v = np.linspace(0, 1, nv)[:, None]
    dirv = unit(nn * .88 + bb * .52)
    pleat = (smooth(.76, .82, e) * .040 * np.cos(np.pi / 2 * np.clip((1 - e) / .2, 0, 1)) ** .5 + smooth(.76, .82, e) * .012)[None] * v ** .8      # 이음매는 살짝 뒤로
    puff = (.050 * np.cos(np.pi / 2 * np.clip(e / .79, 0, 1)) ** .8)[None] * np.sin(np.pi * np.clip(v * .8, 0, 1))
    flare = (np.sign(c) * .026 * np.where(e < .79, smooth(.10, .77, e), 1 - smooth(.80, .98, e)))[None] * v ** 1.1
    side = unit(np.cross(dirv, tt))
    side *= np.sign((side * bb).sum(1, keepdims=True))
    G = base[None] + dirv[None] * (Hh[None] * v)[..., None] + side[None] * (pleat - puff)[..., None] + tt[None] * flare[..., None] + nn[None] * .02
    u = np.abs((s * M) % 2 - 1)                              # 왕복 UV
    uv = np.stack([np.broadcast_to(u, (nv, nu)), np.broadcast_to(v * .9 + .08, (nv, nu))], -1)
    m = grid(G, uv=uv, mat='frill', name='ruffle')
    if (normals(m)[len(m.v) // 2 + 3] * -side[nu // 2]).sum() < 0:
        m.flip()
    m = solidify(m, .024); m.how = dict(wave=M, loose=dict(mmd=.6, vrc=.8))      # 물결 사이의 골이 좁아, 성기면 앞뒤 겹이 서로 뚫음
    out.append(m)
    return out


def tex_frill():
    """주름 한 칸: 가로 0~1 (양끝이 이음매), 세로 0 붙는 쪽 -> 1 끝"""
    import cairocffi as cairo
    c = Canvas(0, 0, 1, 1, 288, bg='#fbf9fd')
    k = c.c
    for x, d in ((0, 1), (1, -1)):                           # 골의 그늘
        g = cairo.LinearGradient(x, 0, x + d * .15, 0)
        for o, al in ((0, .95), (.55, .75), (.62, .0)):
            g.add_color_stop_rgba(o, *rgb('#dbd6e8'), al)
        k.set_source(g); k.rectangle(0 if d > 0 else .85, 0, .15, 1); k.fill()
        c.poly([(x + d * .08, -.01), (x + d * .25, -.01), (x + d * .185, .22), (x + d * .125, .46), (x + d * .09, .62)], '#dbd6e8', .85)
        c.stroke([(x + d * .20, -.02), (x + d * .165, .20), (x + d * .115, .44), (x + d * .098, .70)], .020, '#a29dbd', .85, taper='end')
    c.blob([(.5, .37), (.445, .24), (.452, .12), (.5, .075), (.548, .12), (.555, .24)], '#dfdbea', .95)
    c.stroke([(.36, -.02), (.375, .10), (.40, .20)], .012, '#b5b0cb', .6, taper='end')
    c.stroke([(.64, -.02), (.625, .10), (.60, .20)], .012, '#b5b0cb', .6, taper='end')
    c.vgrad(0, .14, [(0, '#e4e0ee', .9), (1, '#fbf9fd', 0)]); k.rectangle(0, 0, 1, .14); k.fill()
    return c.png()


# ---------------------------------------------------------------- 머리 리본
RIB = {  # 리본 텍스처 칸 (0..1)
    'blue': (0, 0, .25, .5), 'blue_tail': (.25, 0, .375, .5), 'navy': (.5, 0, .75, .5), 'navy_tail': (.75, 0, .875, .5), 'gold': (.875, 0, 1, .5),
    'white': (0, .5, .25, 1), 'white_tail': (.25, .5, .375, 1), 'trim': (.5, .5, .75, 1), 'trim_tail': (.75, .5, .875, 1), 'plain_navy': (.875, .5, 1, 1), 'blue_knot': (.375, 0, .5, .5), 'white_knot': (.375, .5, .5, 1)}


def tex_ribbon():
    c = Canvas(0, 0, 8, 4, 128)
    k = c.c

    def cell(q, bg, fn):
        x0, y0, x1, y1 = q[0] * 8, q[1] * 4, q[2] * 8, q[3] * 4
        k.save(); k.rectangle(x0, y0, x1 - x0, y1 - y0); k.clip()
        c.src(bg); k.paint()
        k.translate(x0, y0); k.scale(x1 - x0, y1 - y0)
        fn(); k.restore()

    def folds(dark, line, light=None):
        def f():
            c.vgrad(0, 1, [(0, dark, 0), (.62, dark, 0), (1, dark, .85)]); k.rectangle(0, 0, 1, 1); k.fill()
            c.poly([(0, .0), (.20, .0), (.10, .42), (0, .46)], dark, .55)
            c.poly([(0, 1.0), (.26, 1.0), (.12, .60), (0, .54)], dark, .85)
            c.ellipse(.21, .50, .155, .085, line, .9)
            c.stroke([(.02, .40), (.20, .33), (.42, .30)], .022, line, .75, taper='end')
            c.stroke([(.02, .60), (.22, .68), (.46, .72)], .022, line, .75, taper='end')
            if light:
                c.poly([(.46, .08), (.90, .02), (.93, .14), (.55, .18)], light, .55)
        return f

    def tail(dark, light=None, trim=None):
        def f():
            c.vgrad(0, 1, [(0, dark, .95), (.32, dark, .25), (.6, dark, 0), (1, dark, 0)]); k.rectangle(0, 0, 1, 1); k.fill()
            if trim:
                c.stroke([(.19, .0), (.19, .80), (.5, .725), (.81, .80), (.81, .0)], .021, trim, 1, sm=False)
        return f
    cell(RIB['blue'], '#3f86d6', folds('#2f6cba', '#255392', '#5c9fe6'))
    cell(RIB['blue_tail'], '#3b7fce', tail('#25579b'))
    cell(RIB['blue_knot'], '#3f86d6', lambda: (c.vgrad(0, 1, [(0, '#5a9be2', 1), (.4, '#3f86d6', 1), (1, '#2b64ae', 1)]), k.rectangle(0, 0, 1, 1), k.fill()))
    cell(RIB['navy'], '#2f3663', folds('#232a50', '#191e3d', '#3d4678'))
    cell(RIB['navy_tail'], '#2d3460', tail('#1f2549', trim='#a98260'))
    cell(RIB['plain_navy'], '#2c3360', lambda: (c.vgrad(0, 1, [(0, '#1f2549', 1), (.4, '#2c3360', 1), (1, '#2f3767', 1)]), k.rectangle(0, 0, 1, 1), k.fill()))
    cell(RIB['gold'], '#cf9f74', lambda: (c.vgrad(0, 1, [(0, '#e4bd95', 1), (.45, '#cf9f74', 1), (1, '#a77650', 1)]), k.rectangle(0, 0, 1, 1), k.fill()))
    cell(RIB['white'], '#fbf9fd', folds('#ddd8e8', '#c9c3d8'))
    cell(RIB['white_tail'], '#fbf9fd', tail('#cfc9dd'))
    cell(RIB['white_knot'], '#fbf9fd', lambda: (c.vgrad(0, 1, [(0, '#fbf9fd', 1), (.55, '#f3f0f7', 1), (1, '#d7d1e2', 1)]), k.rectangle(0, 0, 1, 1), k.fill()))

    def trim():
        # 치마 리본: 남색 테두리 + 금색 안판 + 남색 꽃잎
        c.poly([(.04, .38), (.40, .245), (.855, .15), (.825, .5), (.855, .85), (.40, .755), (.04, .62)], '#c9996b')
        c.blob([(.02, .5), (.16, .37), (.36, .315), (.54, .36), (.62, .5), (.54, .64), (.36, .685), (.16, .63)], '#2b315d')
        c.ellipse(.24, .5, .17, .07, '#1a1f3f', .9)
        c.poly([(.64, .21), (.835, .17), (.815, .34)], '#dbb28a', .8)
    cell(RIB['trim'], '#2f3663', trim)
    cell(RIB['trim_tail'], '#2d3460', tail('#1f2549'))
    return c.png()


def hair_ribbons():
    out = []
    for s in (1, -1):
        a = 54.0
        c = np.array([1.262 * s, CH + (CHIN - 205.5) / 100, (NECK_D - 870.5) / 100])
        nrm = np.array([np.sin(np.radians(a)) * s, .10, np.cos(np.radians(a))])
        fr = frame(nrm)
        t = [dict(path=[(-.03, -.04, -.01), (-.075, -.15, .01), (-.115, -.29, .03)], w0=.045, w1=.072, notch=.45, skew=.12),
             dict(path=[(.03, -.04, -.01), (.085, -.15, .02), (.135, -.275, .04)], w0=.045, w1=.072, notch=.45, skew=-.12)]
        out += bow(c, fr, .268, .186, .062, .076, RIB['blue'], 'hair_ribbon' + ('_L' if s > 0 else '_R'), droop=.018, tails=t, tail_cell=RIB['blue_tail'], knot=(.042, .072, .060), knot_cell=RIB['blue_knot'])
    return out


def headband():
    """머리띠 + 양끝 리본을 한 메시로 (조각마다 닫힌 격자를 겹쳐 담음)"""
    joint = []
    for s in (1, -1):                                        # 띠 끝과 리본 매듭 사이 (리본 뒤에 가려짐)
        m = ellipsoid(H(CX + 117 * s, 204.5, 871), np.array([.115, .078, .078]), *((14, 9) if DETAIL >= .45 else (9, 6)), mat='ribbon', name='joint')
        m.uv = np.tile([[.44, .25]], (len(m.v), 1))
        joint.append(orient(m))
    ms = headdress() + hair_ribbons() + joint
    return [lattice.stack(ms, 'headband')]


# ---------------------------------------------------------------- 지느러미 귀
SWEEP = 46.0                                                 # 귀 끝이 뿌리보다 뒤로 간 거리(px). 원본 정면 폭은 그대로 두고 위에서 본 젖힘만 줄임 (49도 -> 평균 28도)


def fins():
    out = []
    nu, nv = res(56, 24), res(11, 6)
    u = 1 - (1 - np.linspace(0, 1, nu)) ** 1.25               # 둥근 끝 쪽을 촘촘히
    # 뿌리 -> 끝: 위 가장자리와 아래 가장자리 (길이 방향 px, 원본 측면·정면 공통 높이 y)
    top = prof([(0, 211), (.16, 213), (.30, 218.5), (.42, 226.5), (.57, 238.5), (.70, 247.5), (.82, 255), (.91, 260.3), (.955, 262.6), (.985, 264.8), (1, 268.2)])(u)
    bot = prof([(0, 270), (.10, 276), (.24, 283), (.42, 286.5), (.60, 285.5), (.78, 281), (.90, 276.4), (.955, 273.4), (.985, 271.2), (1, 268.6)])(u)
    teeth = np.zeros(nu)
    for x0, h in ((.17, 3.6), (.36, 4.2), (.56, 3.6), (.74, 2.6)):   # 아래 깃의 톱니
        teeth -= h * np.clip(1 - (u - x0) / .055, 0, 1) * (u >= x0)
    bot = bot + teeth
    v = np.linspace(0, 1, nv)[:, None]
    for s in (1, -1):
        px = 107.5 + 86 * u + 3 * np.sin(np.pi * u)               # 옆으로
        d = 873 + SWEEP * u ** 1.55                            # 뿌리는 거의 옆으로 나가고 끝으로 갈수록 뒤로 휨
        y = bot + (top - bot) * v
        # 가운데가 도톰하고 살짝 오목하게 휘어진 날개
        tx, td = np.gradient(px), np.gradient(d); q = np.hypot(tx, td)
        nx, nd = td / q, tx / q                               # 날개 면의 바깥 방향 (앞·옆)
        thick = (9.5 * (1 - u) ** .7 + 1.0) * np.clip(4 * v * (1 - v), 0, 1) ** .55 + .5
        bend = 5.0 * np.sin(np.pi * u) * (v - .4)

        def pt(o):
            return H(CX + (px + nx * o) * s, y, d - nd * o)
        F, K = pt(bend + thick), pt(bend - thick)
        ring = np.concatenate([F, K[-2:0:-1]], 0)
        V = np.concatenate([np.broadcast_to(v, (nv, nu)), np.broadcast_to(v, (nv, nu))[-2:0:-1]], 0)
        yy = np.concatenate([y, y[-2:0:-1]], 0)
        uv = np.stack([np.broadcast_to(u, V.shape), (yy - 215) / 75], -1)
        m = grid(np.concatenate([ring, ring[:1]], 0), uv=np.concatenate([uv, uv[:1]], 0), mat='fin', name='fin' + ('_L' if s > 0 else '_R'))
        m.how = dict(loose=dict(mmd=.7, vrc=.7)); out.append(lattice.stack([m], m.name))      # 뿌리가 구레나룻 바로 밑에서 나옴
    return out


def tex_fin():
    c = Canvas(0, 0, 1, 75, 1, bg='#353f71')
    c.surf = None
    import cairocffi as cairo
    W_, H_ = 512, 384
    c = Canvas(0, 0, W_, H_, 1, bg='#363f72')
    k = c.c
    q = lambda pts: [(x * W_, (y - 215) / 75 * H_) for x, y in pts]
    c.vgrad(0, H_, [(0, '#3a447a', 1), (.35, '#363f72', 1), (.7, '#2f3866', 1)]); k.paint()
    edge = [(-.02, 257), (.05, 262), (.12, 263), (.125, 258.5), (.20, 262.5), (.29, 264), (.30, 259), (.40, 263.5), (.49, 265), (.50, 261), (.62, 265), (.72, 266), (.86, 266.5), (1.02, 267.5)]
    c.path(q(edge + [(1.02, 295), (-.02, 295)])); c.src('#c9c8df'); k.fill()
    c.path(q(edge), False); c.src('#20264c'); k.set_line_width(4.5); k.stroke()
    for x0, x1, y0 in ((.12, .20, 258.5), (.30, .38, 259), (.50, .57, 261)):
        c.poly(q([(x0, y0 + 1.5), (x1, y0 + 6), (x0 + .015, y0 + 12)]), '#aeadcb', .8)
    c.path(q([(-.02, 270), (.2, 279), (.5, 281.5), (.8, 276), (1.02, 268.5), (1.02, 295), (-.02, 295)])); c.src('#dcdbea', .8); k.fill()
    return c.png()
