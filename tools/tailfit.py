"""삼면도 보기의 꼬리 자세: 세 그림의 꼬리 윤곽에 맞는 관절 각도를 지금 값(data/tailpose.json)에서 시작해 다시 맞춤. 꼬리 모양이나 꼬리 뼈를 바꿨을 때만 필요
DETAIL=.5 python tools/tailfit.py [--save]   data/tailpose.json = 보기 -> {뼈: 회전 벡터, shift: 이동}. --save 가 없으면 값만 보여 줌 (나아진 보기만 바꿈)"""
import _path
import here
import ctypes, json, sys
import cma, cv2
import numpy as np
from scipy.spatial.transform import Rotation as Ro
import body, outfit, rig
from geo import *
lib = ctypes.CDLL(here.compiled('src/tri.c', 'gcc')); p_ = lambda a: a.ctypes.data_as(ctypes.c_void_p)
K = rig.Skin(); m = body.tail()[0]; bi, bw = rig.top4(K.weights('tail', m)); Tr = m.tri().astype(np.int32)
wv = prof([(0, .50), (.45, .46), (.7, .37), (.86, .20), (.94, .05), (1, 0)])
uc, vc = m.uv[Tr][..., 0], m.uv[Tr][..., 1].mean(1); us = np.minimum(uc, 1 - uc).mean(1) * 2
BEL = np.where(us < wv(vc), 2, 1).astype(np.uint8)
NAMES = [f'tail{i}' for i in range(1, 7)] + ['fluke1', 'fluke2']
LIFT = (SOLE - body.FOOT) * KY / 100 * 0
front = dict(box=(440, 680, 700, 940), eye='front', tail=[(452, 730), (475, 733), (490, 721.7), (500, 743), (510, 760), (523, 773), (541.7, 782.3), (545, 765), (556, 742), (575, 720), (600, 703), (625, 695), (636, 694.5), (645, 696), (647, 700), (640, 707), (630, 717), (624, 733), (622, 755), (618, 772), (610, 790), (597, 806.7), (607, 815), (615, 830), (619, 850), (625, 870), (635, 885), (642, 896), (642, 900), (635, 903), (620, 904.5), (600, 900), (580, 890), (560, 872), (548, 852), (538, 830), (513, 836.7), (486.7, 838.3), (460, 836), (440, 828), (440, 735)],
             belly=[(440, 797), (460, 815), (483, 825), (513, 826.5), (546, 823), (538, 830), (513, 836.7), (486.7, 838.3), (460, 836), (440, 828)], care=[(474, 940), (474, 735), (490, 721), (520, 701), (545, 680), (700, 680), (700, 940)])
side = dict(box=(890, 660, 1240, 940), eye='side', tail=[(941, 720), (960, 714), (1000, 700), (1024.7, 688), (1045.7, 730), (1064, 761.7), (1080.7, 776.7), (1099, 785), (1120, 750), (1145, 722.5), (1170, 706), (1195, 698), (1209, 698.5), (1215, 703.7), (1200, 717.5), (1191, 740), (1186, 765), (1175, 792.5), (1153.7, 815.5), (1167.5, 835), (1172.5, 865), (1182.5, 892.5), (1197.5, 912.5), (1194, 917), (1182.5, 918), (1157.5, 913.7), (1132.5, 900), (1112.5, 877.5), (1097.5, 852.5), (1091, 837.5), (1070.7, 839), (1054, 840), (1020.7, 835), (987, 823), (954, 805), (920.7, 773), (895.7, 737)],
            belly=[(895.7, 737), (920.7, 773), (954, 805), (987, 823), (1020.7, 835), (1054, 840), (1090, 836), (1099, 833), (1054, 830), (1020.7, 816.7), (987, 790), (960.7, 760), (941, 729)], care=[(890, 745), (900, 737), (941, 727), (1000, 704), (1026, 684), (1060, 660), (1240, 660), (1240, 940), (890, 940)])
back = dict(box=(1290, 540, 1600, 960), eye='back', tail=[(1439.5, 543), (1457, 543), (1484, 629), (1519, 614), (1522, 657.6), (1516.6, 703.5), (1505, 749), (1486.8, 790.6), (1477.6, 822.7), (1505, 836), (1530, 857), (1558, 891.6), (1568.5, 928), (1564.8, 945.7), (1558, 936), (1541, 923), (1513, 918), (1481, 914.5), (1462, 907), (1448, 895), (1440, 884.7), (1434, 893.9), (1415.7, 907.6), (1397, 914.5), (1365, 918), (1337.7, 922.7), (1319, 935), (1311, 945.7), (1307, 930), (1308, 919), (1319, 896), (1337.7, 868.6), (1365, 841), (1409.7, 822.7), (1404, 786), (1392.7, 749), (1381, 703.5), (1376.7, 657.6), (1381, 614), (1411, 629)],
            belly=[(1521, 667), (1518.9, 680.5), (1509.7, 712.7), (1498, 749), (1485.4, 786), (1480, 809), (1486.8, 790.6), (1505, 749), (1516.6, 703.5), (1522, 660)], care=[(1290, 635), (1376, 616), (1385, 612), (1411, 632), (1440, 545), (1457, 545), (1484, 632), (1505, 614), (1520, 612), (1600, 632), (1600, 960), (1290, 960)])
def project(v, eye):
    x, Y, z = v.T
    if eye == 'front': h, dep, cx, sg = x, z, 347.5, 1
    elif eye == 'side': h, dep, cx, sg = -z, x, 845.0, 1
    else: h, dep, cx, sg = -x, -z, 1445.5, 1
    s = (EYE_D - EYE_REF) / (EYE_D - dep)
    return np.stack([cx + h * 100 * s, EYE_Y + ((SOLE - Y * 100) - EYE_Y) * s, dep], 1)
def poly(pts, box, sc): x0, y0, x1, y1 = box; a = np.zeros((int((y1 - y0) * sc), int((x1 - x0) * sc)), np.uint8); cv2.fillPoly(a, [np.round((np.array(pts) - [x0, y0]) * sc * 16).astype(np.int32)], 1, shift=4); return a
def matrices(par, shift):
    R = {n: Ro.from_rotvec(par[i]).as_matrix() for i, n in enumerate(NAMES)}
    M = rig.pose(K, R).copy()
    if shift is not None:
        for n in NAMES: M[K.id[n]][:3, 3] += shift
    return M
def fit(V, use_shift, x0=None, iters=260, lam=.012, sc=.5, seed=1, sig=.18, ref=None, cap=.55):
    box = V['box']; tg = poly(V['tail'], box, sc); tb = poly(V['belly'], box, sc) & tg; care = poly(V['care'], box, sc).astype(np.float32)
    h, w = tg.shape; bl = lambda a: cv2.GaussianBlur(a.astype(np.float32), (0, 0), 2.2)
    Tg, Tb = bl(tg), bl(tb); n = 24 + (3 if use_shift else 0); base = m.v
    def render(x):
        P = x[:24].reshape(8, 3); M = matrices(P, x[24:] if use_shift else None)
        q = project(rig.deform(base, bi, bw, M), V['eye']); q[:, :2] = (q[:, :2] - box[:2]) * sc
        zb = np.full((h, w), -1e9, np.float32); out = np.zeros((h, w), np.uint8); q = q.astype(np.float32).copy()
        lib.fill(p_(q), p_(Tr), p_(BEL), len(Tr), w, h, p_(zb), p_(out)); return out
    wr = np.r_[np.repeat([1, 1, 1, 1, 1, 1, 2.0, 2.0], 3), [.15] * (n - 24)]
    def cost(x):
        o = render(x); d = (bl(o > 0) - Tg) * care; e = (bl(o == 2) - Tb) * care
        return float((d * d).sum() / Tg.sum() + .5 * (e * e).sum() / max(Tb.sum(), 1) * .5 + lam * (wr * (x - (0 if ref is None else ref)) ** 2).sum() + .35 * (np.maximum(np.linalg.norm(x[:24].reshape(8, 3), axis=1) - cap, 0) ** 2).sum())
    x0 = np.zeros(n) if x0 is None else x0
    es = cma.CMAEvolutionStrategy(x0, sig, dict(maxiter=iters, popsize=20, verbose=-9, seed=seed))
    while not es.stop(): X = es.ask(); es.tell(X, [cost(x) for x in X])
    x = es.result.xbest; o = render(x); c = care > 0
    iou = ((o > 0) & (tg > 0) & c).sum() / (((o > 0) | (tg > 0)) & c).sum(); o0 = render(np.zeros(n)); iou0 = ((o0 > 0) & (tg > 0) & c).sum() / (((o0 > 0) | (tg > 0)) & c).sum()
    return x, iou, iou0, cost(x)


SXY = rig.SXY


def outside(q):
    """치마 밖으로 나온 정도 px (밑단보다 위에 있는 점만)"""
    x, y, d = q[:, 0] / SXY, SOLE - q[:, 1] / SXY, NECK_D - q[:, 2] / SXY
    a = np.arctan2(x, 846.0 - d); hem = outfit.hem_y(a) + 30
    r, R = outfit.body_r(x, np.minimum(y, outfit.hem_y(a)), d); R = R + np.clip(y - outfit.hem_y(a), 0, 30) * .5
    return np.maximum(r - (R - 13), 0) * (y < hem) * (y > 560)


V = dict(back, care=[(1290, 703), (1600, 703), (1600, 960), (1290, 960)])      # 뒤에서는 밑단 아래만 보임


def solve(x0, seed, sig, iters=320, sc=.5, cap=.60):
    box = V['box']; tg = poly(V['tail'], box, sc); tb = poly(V['belly'], box, sc) & tg; care = poly(V['care'], box, sc).astype(np.float32); h, w = tg.shape
    bl = lambda a: cv2.GaussianBlur(a.astype(np.float32), (0, 0), 2.2); Tg, Tb = bl(tg), bl(tb)

    def render(x):
        q3 = rig.deform(m.v, bi, bw, matrices(x[:24].reshape(8, 3), x[24:])); q = project(q3, 'back'); q[:, :2] = (q[:, :2] - box[:2]) * sc
        zb = np.full((h, w), -1e9, np.float32); out = np.zeros((h, w), np.uint8); q = q.astype(np.float32).copy(); lib.fill(p_(q), p_(Tr), p_(BEL), len(Tr), w, h, p_(zb), p_(out)); return out, q3
    wr = np.r_[np.repeat([1, 1, 1, 1, 1, 1, 2.0, 2.0], 3), 1, .4, 1]

    def cost(x):
        o, q3 = render(x); d = (bl(o > 0) - Tg) * care; e = (bl(o == 2) - Tb) * care; u = outside(q3)
        return float((d * d).sum() / Tg.sum() * 1.6 + .2 * (e * e).sum() / max(Tb.sum(), 1) + .006 * (wr * x ** 2).sum() + .35 * (np.maximum(np.linalg.norm(x[:24].reshape(8, 3), axis=1) - cap, 0) ** 2).sum() + .004 * u.max() + .02 * u.mean())
    es = cma.CMAEvolutionStrategy(x0, sig, dict(maxiter=iters, popsize=20, verbose=-9, seed=seed))
    while not es.stop(): X = es.ask(); es.tell(X, [cost(x) for x in X])
    x = es.result.xbest; o, q3 = render(x); c = care > 0
    return x, ((o > 0) & (tg > 0) & c).sum() / (((o > 0) | (tg > 0)) & c).sum(), cost(x), outside(q3).max()


if __name__ == '__main__':
    J = json.load(open('data/tailpose.json')); res_ = {}; x0_ = lambda v: np.concatenate([J[v][n] for n in NAMES])
    def take(name, x, a0, a, shift, more=''):                # 겹침이 나아졌을 때만 새 값으로
        print(name, '윤곽 겹침', round(float(a0), 3), '->', round(float(a), 3), '' if a > a0 else '(지금 값 유지)', '각도', np.round(np.degrees(np.linalg.norm(x[:24].reshape(8, 3), axis=1))).astype(int).tolist(), more, flush=True)
        res_[name] = dict({n: np.round(x[3 * i:3 * i + 3], 4).tolist() for i, n in enumerate(NAMES)}, shift=shift) if a > a0 else J[name]
    for name, q in (('front', front), ('side', side)):
        x0 = x0_(name); a0 = fit(q, False, x0, iters=1, sig=1e-6, ref=x0, cap=.9)[1]; x, a, _, _ = fit(q, False, x0, iters=170, sig=.06, ref=x0, lam=.02, cap=.9); take(name, x, a0, a, [0, 0, 0])
    x0 = np.r_[x0_('back'), J['back']['shift']]; a0 = solve(x0, 1, 1e-6, iters=1, cap=.8)[1]; x, a, _, u = solve(x0, 1, .07, iters=200, cap=.8); take('back', x, a0, a, np.round(x[24:], 4).tolist(), f'치마 밖 {float(u):.1f}px')      # 뒤는 밑단 아래만 잼
    if '--save' in sys.argv: json.dump(res_, open('data/tailpose.json', 'w'), indent=0); print('data/tailpose.json 에 저장')
