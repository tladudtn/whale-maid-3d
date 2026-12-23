"""속바지: 메이드복 안에 입는 넉넉한 드로워즈. 몸과 합쳐 닫힌 메시 하나로 만듦 (따로 벗길 수 없음).
허리와 다리 밴드에 잡힌 주름, 남색 끈, 프릴, 작은 리본, 옆솔기 박음질, 앞치마와 같은 고래 자수"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import body
from acc import RIB, bow, frame
from geo import *
from paint import Canvas
from solid import Group, stack

W, Rad, S, SX, SOLE, NECK_D = body.B3, np.radians, body.S, body.SX, body.SOLE, body.NECK_D
Y0, Y1 = 552.0, 704.0                                        # 그림이 덮는 높이
CD = 851.0                                                   # 둘레 각도를 재는 중심 깊이
#       y    반폭   앞    뒤   중심dx 중심d    (y 가 클수록 아래)
HIP = body._table([(558, 73.4, 66.4, 61.2, 0, 851.4), (566, 75.0, 67.2, 62.6, 0, 851.7), (572, 78.4, 69.6, 65.2, 0, 852), (584, 83.6, 71.8, 68.6, 0, 852.4), (606, 87.0, 70.2, 70.0, 0, 853), (630, 86.6, 63.4, 64.4, 0, 854),
                   (650, 76, 55, 56, 0, 854.6), (664, 58, 43, 46, 0, 855), (673, 38, 30, 33, 0, 855), (679, 20, 16, 19, 0, 855)])
LEG = body._table([(612, 42.5, 46.0, 47.0, 37.2, 854.5), (632, 46.6, 48.4, 47.4, 38.6, 855), (650, 47.0, 47.8, 46.0, 41.0, 854.7), (663, 44.8, 45.4, 44.2, 42.8, 854.5), (673, 40.6, 41.2, 41.2, 44.3, 854.3), (680, 36.4, 36.6, 37.6, 45.3, 854.2),
                   (684, 35.2, 35.4, 36.6, 45.9, 854.1), (690, 34.6, 34.8, 36.0, 46.8, 854.0)])


def field(p):
    """천 겉면까지의 거리 (월드 좌표, 좌우 대칭)"""
    x, y, d = np.abs(p[:, 0]) / SX, SOLE - p[:, 1] / S, NECK_D - p[:, 2] / SX
    return smin(body._loft(HIP, x, y, d), body._loft(LEG, x, y, d), 11.0) * SX


def _px(v): return v[:, 0] / SX, SOLE - v[:, 1] / S, NECK_D - v[:, 2] / SX


def _at(tab, y): return [np.interp(y, tab[0], tab[1][:, i]) for i in range(5)]


def cloth():
    """부푼 천: 음함수로 만들어 면을 고르게 다시 짜고, 밴드 가까이에 주름을 잡음"""
    cell = 1.15 * SX; lo, hi = W(-100, 700, 940), W(100, 550, 770)
    v, t = body.march(field, np.minimum(lo, hi), np.maximum(lo, hi), cell)
    v, q, t = body.remesh(v, t, 3200 if DETAIL >= 1 else 1300 if DETAIL >= .45 else 400, field, cell, 99)
    t = np.concatenate([np.stack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]], 1).reshape(-1, 3), t]) if len(q) else t
    v, t, F = body.slice_field(v, t, v[:, 0].copy())         # 가운데 선: 그림의 이음매가 여기 놓임
    v[np.abs(F) < 1e-9, 0] = 0
    if DETAIL >= .45:                                        # 주름: 밴드에 가까울수록 깊음
        x, y, d = _px(v); n = unit(grad_(v, cell)); s = np.where(x < 0, -1, 1); cx, cd = np.interp(y, LEG[0], LEG[1][:, 3]), 854.4
        a = np.arctan2(np.abs(x) - cx, cd - d); b = np.arctan2(np.abs(x), CD - d)
        leg = np.cos(11 * a + 1.1 * np.sin(2 * a + s) + .5 * s) * smooth(632, 672, y) * (1 - .75 * smooth(676, 683, y)); hip = np.cos(15 * b + 1.2 * np.sin(3 * b)) * smooth(612, 576, y) * (1 - .8 * smooth(572, 567, y))
        v = v + n * ((leg * 1.75 + hip * 1.15) * (1 if DETAIL >= 1 else .7) * SX)[:, None]; v[np.abs(F) < 1e-9, 0] = 0
    x, y, d = _px(v); u = np.arctan2(x, CD - d) / (2 * np.pi) + .5; back = (np.abs(x) < 1e-6) & (d > CD)
    f = t.reshape(-1); right = np.repeat(x[t].mean(1) > 0, 3); k = np.where(back[f] & right, 1, 0); key, inv = np.unique(np.stack([f, k], 1), axis=0, return_inverse=True)      # 뒤 가운데 선에서만 그림이 갈라짐
    uu = np.where(back[key[:, 0]], key[:, 1].astype(float), u[key[:, 0]])
    m = Mesh(v[key[:, 0]], None, inv.reshape(-1, 3), uv=np.stack([uu, (y[key[:, 0]] - Y0) / (Y1 - Y0)], 1), mat='drawers', name='drawers')
    if volume(m) < 0: m.t = m.t[:, ::-1]
    return m


def grad_(v, cell): return body.grad(field, v, cell * .5)


def _round(tab, y, a, off, cx=0.0):
    """단면표 tab 을 높이 y 에서 a 방향으로 off 만큼 띄운 점 (y, off 는 [줄, 1], a 는 [칸])"""
    hw, f, b, c, cd = (np.asarray(q) for q in _at(tab, y)); sn, cs = np.sin(a), np.cos(a)
    return c + cx, (hw + off) * sn, cd + np.where(cs > 0, -(f + off) * cs, -(b + off) * cs)


def ruffle(tab, rows, nw, per, name, s=0, wave=.05):
    """밴드에 물린 프릴: rows [(y, 겉으로 뜬 px, 물결 크기)]. s: 다리 쪽 (0 이면 허리)"""
    from outfit import tube_shell
    r = np.array(rows, float); n = nw * per + 1; a = np.linspace(-np.pi, np.pi, n); e = np.abs(((a / np.pi + 1) / 2 * nw) % 1 - .5) * 2; k = 8 if DETAIL >= 1 else 5 if DETAIL >= .45 else 4; q = np.linspace(0, 1, k); z = np.linspace(0, 1, len(r))
    y, off, w = (PchipInterpolator(z, r[:, i])(q)[:, None] for i in range(3))

    def at(o):
        near = 1 - (.72 * smooth(.15, .95, -np.sin(a))[None] if s else 0)      # 두 다리 사이에서는 덜 벌어져 서로 닿지 않음
        c, x, d = _round(tab, np.clip(y, tab[0][0], tab[0][-1]), a, (off + w * np.cos(np.pi * e)[None]) * near + o); P = W((c + x) * (s or 1), y + .35 * w * e[None] ** 2 * np.sign(y - r[len(r) // 2, 0]), d); P[:, -1] = P[:, 0]; return P
    uv = np.stack([np.broadcast_to(np.abs((a / np.pi + 1) / 2 * nw % 2 - 1), (k, n)), np.broadcast_to(.03 + .94 * np.abs(q[:, None] * 2 - 1) if s else .97 - .94 * q[:, None], (k, n))], -1)
    return tube_shell(at(.6), at(-.6), uv, mat='frill', name=name)


def cord(tab, y0, y1, off, name, s=0):
    """밴드 위에 두른 남색 끈"""
    n = res(56, 16 if DETAIL < .45 else 22) + 1; a = np.linspace(-np.pi, np.pi, n); h = y1 - y0
    y = np.array([y0, y0 + .12 * h, y0 + .5 * h, y1 - .12 * h, y1])[:, None]; o = np.array([-3.0, off - .35, off, off - .35, -3.0])[:, None]
    if DETAIL < .45: y, o = y[[0, 1, 3, 4]], o[[0, 2, 2, 4]]
    c, x, d = _round(tab, y, a, o); P = W((c + x) * (s or 1), np.broadcast_to(y, x.shape), d); P[:, -1] = P[:, 0]; q = RIB['plain_navy']
    uv = np.stack([np.broadcast_to(q[0] + (q[2] - q[0]) * (.5 + .4 * np.cos(a)), x.shape), np.broadcast_to(q[1] + (q[3] - q[1]) * np.linspace(.12, .9, len(y))[:, None], x.shape)], -1)
    return orient(grid(P, uv=uv, mat='ribbon', name=name))


def pillow(pts, c, fr, zf, zb, cell, box, name):
    """윤곽 점 몇 개로 된 도톰한 판 (VRChat 판의 작은 리본용). box: 그림 칸에 맞출 윤곽의 범위"""
    p = np.array(pts, float); n = len(p); P = np.concatenate([np.c_[p, np.zeros(n)], [[*p.mean(0), zf]], [[*p.mean(0), -zb]]]); r_, u_, n_ = fr; i = np.arange(n); j = (i + 1) % n
    (x0, y0, x1, y1), q = box, np.clip((P[:, :2] - box[:2]) / (np.array(box[2:]) - box[:2]), .02, .98); uv = np.stack([cell[0] + (cell[2] - cell[0]) * q[:, 0], cell[1] + (cell[3] - cell[1]) * (1 - q[:, 1])], 1)
    return orient(Mesh(np.asarray(c) + P @ np.stack([r_, u_, n_]), None, np.concatenate([np.stack([i, j, np.full(n, n)], 1), np.stack([j, i, np.full(n, n + 1)], 1)]), uv=uv, mat='ribbon', name=name))


def tie(tab, a, y, off, size, name, s=1, tail=1.0):
    """끈을 묶은 작은 리본"""
    k = SX * size; c, x, d = (float(q) for q in _round(tab, np.array(y), np.array(a), off)); p = W((c + x) * s, y, d); n = np.array([np.sin(a) * s, .06, np.cos(a)]); fr = frame(n)
    if DETAIL < .45:
        out = [pillow([(-.6 * g * k, -2.0 * k), (g * 7 * k, -5.0 * k), (g * 12.2 * k, -5.6 * k), (g * 11.4 * k, 0), (g * 12.2 * k, 5.2 * k), (g * 7 * k, 5.0 * k), (-.6 * g * k, 2.0 * k)], p, fr, 3.4 * k, 1.6 * k, RIB['navy'], (0, -5.8 * k, 12.4 * k, 5.4 * k) if g > 0 else (0, -5.8 * k, -12.4 * k, 5.4 * k), name + str(g)) for g in (1, -1)]
        tl = [pillow([(g * .2 * k, -1 * k), (g * 3.4 * k, -10 * k * (.4 + .6 * tail)), (g * 6.2 * k, -11 * k * (.4 + .6 * tail)), (g * 2.4 * k, -.6 * k)], p, fr, 1.1 * k, 1.0 * k, RIB['plain_navy'], (-7 * k, -12 * k, 7 * k, 0), name + 't' + str(g)) for g in (1, -1)]
        return out + tl + [pillow([(-2.3 * k, -3 * k), (2.3 * k, -3 * k), (2.3 * k, 3 * k), (-2.3 * k, 3 * k)], p, fr, 4.6 * k, 1.5 * k, RIB['plain_navy'], (-2.4 * k, -3.1 * k, 2.4 * k, 3.1 * k), name + 'k')]
    T = [dict(path=[(-1.0 * k, -1.5 * k, 0), (-4.0 * k, -8 * k, .8 * k), (-6.5 * k, -15 * k * tail, 1.0 * k)], w0=1.6 * k, w1=2.5 * k, notch=.35), dict(path=[(1.2 * k, -1.5 * k, 0), (4.4 * k, -7 * k, .8 * k), (8.0 * k, -13 * k * tail, 1.0 * k)], w0=1.6 * k, w1=2.5 * k, notch=.35)]
    return bow(p, fr, 12.5 * k, 6.0 * k, 2.4 * k, 3.0 * k, RIB['navy'], name, droop=1.0 * k, flare=.2, tails=T if DETAIL >= .45 else (), tail_cell=RIB['navy_tail'], knot=(2.2 * k, 3.0 * k, 3.0 * k), knot_cell=RIB['plain_navy'], nu=11, nv=9)


def wear(b):
    """몸(body.body 의 결과)에 입혀 닫힌 메시 하나로"""
    b = b.copy(); b.sway = np.zeros(len(b.v)); t = b.tri(); b.sway[np.unique(t[b.tm == b.mats.index('plain')])] = 1.0; b.mat = 'skin'; per = 6 if DETAIL >= 1 else 4 if DETAIL >= .45 else 3
    g, bits = Group().add(b).add(cloth()), []; put = (lambda *m: g.add(*m)) if DETAIL >= .45 else (lambda *m: bits.extend(x for q in m for x in (q if isinstance(q, list) else [q])))      # 가벼운 판은 장식을 합치지 않고 닫힌 조각 그대로 얹음 (잘게 쪼개지는 면을 아낌)
    put(ruffle(HIP, [(553.5, 5.4, 1.7), (560, 2.6, .7), (566, 1.6, .2)], 22 if DETAIL >= .45 else 10, per, 'drawers_waist'), cord(HIP, 565.0, 570.4, 3.6, 'drawers_cord'), tie(HIP, 0.0, 568.0, 4.2, 1.0, 'drawers_bow'))
    for s, k in ((1, 'L'), (-1, 'R')):
        put(ruffle(LEG, [(672.5, 7.2, 1.6), (678.5, 4.2, .7), (683, 2.6, .2), (687, 3.4, .5), (693, 7.2, 1.8), (700, 11.0, 3.0)], 13 if DETAIL >= .45 else 8, per, 'drawers_frill_' + k, s), cord(LEG, 680.6, 685.8, 4.4, 'drawers_band_' + k, s), tie(LEG, Rad(48), 683.0, 5.2, .82, 'drawers_tie_' + k, s, .7))
    import body as bd
    put(*bd.fingers(), *bd.toes())                            # 손가락·발가락과 손발톱
    m = g.mesh('body', keep=1e-6); t = m.tri(); i = m.mats.index('skin'); m.mats = m.mats + ['plain']; m.tm = np.where((m.tm == i) & (m.sway[t].mean(1) > .5), len(m.mats) - 1, m.tm); m.sway = None; m = bd.palm(m)
    return stack([m] + bits, 'body') if bits else m


def tex():
    """둘레를 펼친 그림: 가로 = 각도(앞이 가운데), 세로 = 높이"""
    from outfit import whale
    R = 1.22 * 180; c = Canvas(-R, Y0, R, Y1, 4.2, bg='#fbf9fe'); k = c.c; rng = np.random.default_rng(21); X = lambda deg: deg * 1.22
    c.vgrad(566, 592, [(0, '#d8d2e5', .95), (.45, '#e6e2ef', .7), (1, '#fbf9fe', 0)]); k.rectangle(-R, 556, 2 * R, 36); k.fill()
    for a0, a1 in ((-158, -20), (20, 158)): c.vgrad(650, 684, [(0, '#fbf9fe', 0), (.6, '#ebe7f2', .7), (1, '#d8d2e5', .95)]); k.rectangle(X(a0), 650, X(a1 - a0), 40); k.fill()
    for i in range(16):                                      # 천이 늘어지며 생긴 길고 옅은 주름
        x = -R + (i + .5) * 2 * R / 16 + rng.uniform(-6, 6); t = rng.uniform(584, 604); b = rng.uniform(-7, 7)
        if 24 < abs(x / 1.22) < 156: c.stroke([(x, t), (x + b * .4, t + 26), (x + b, t + rng.uniform(44, 66))], 5.0, '#e9e5f1', .85, taper=True)
    for y, up, n, lo, hi in ((571, 1, 40, 9, 26), (680, -1, 44, 10, 30)):      # 밴드에 잡힌 주름: 넓은 그늘 + 가는 선
        for i in range(n):
            x = -R + (i + .5) * 2 * R / n + rng.uniform(-2.2, 2.2); ln = rng.uniform(lo, hi); b = rng.uniform(-2.5, 2.5)
            if up < 0 and not 22 < abs(x / 1.22) < 158: continue      # 가운데는 매끈하게
            c.stroke([(x, y), (x + b * .3, y + up * ln * .5), (x + b, y + up * ln)], 4.6, '#ddd8e9', .9, taper='end')
            if i % 3: c.stroke([(x + 1.4, y), (x + 1.4 + b * .3, y + up * ln * .4), (x + 1.4 + b, y + up * ln * .75)], .95, '#a59fbf', .9, taper='end')
    for s in (1, -1):                                        # 옆솔기와 박음질
        x = X(88) * s; c.path([(x, 572), (x, 680)], False); c.src('#bdb7d1'); k.set_line_width(.8); k.stroke()
        for q in (-2.6, 2.6): c.path([(x + q, 576), (x + q, 676)], False); c.src('#cfc9de'); k.set_line_width(.65); k.set_dash([2.4, 1.8]); k.stroke(); k.set_dash([])
    for y, a0, a1 in ((575.6, -180, 180), (676.2, -156, -22), (676.2, 22, 156)): c.path([(X(a0), y), (X(a1), y)], False); c.src('#c6c0d8'); k.set_line_width(.6); k.set_dash([2.4, 1.8]); k.stroke(); k.set_dash([])
    k.save(); k.translate(X(40), 632); k.scale(1.02, 1); whale(c, 0, 0, .56); k.restore()
    return c.png()
