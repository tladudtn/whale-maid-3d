"""흔들림이 지나치지 않은지, 단단한 장식이 늘어나지 않는지 (웹 페이지의 물리로 잼).
python checks/swaycheck.py [다른 저장소 폴더]     폴더를 주면 그 폴더의 out/, build/ 를 읽기만 해서 검사
(1) 머리카락 끝이 흔들리는 폭  (2) 꼬리: 서 있으면 가운데, 걷기·달리기·돌기에서 좌우 폭  (3) 허리 리본과 치마 리본의 변 길이 변화
마지막 줄이 '흔들림 기준 안' 이면 통과. 넘으면 1 로 끝남. build.py 와 web/build.mjs page 다음에 실행 (1분 안팎, 크롬 하나)"""
import _path
import os, pickle, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import rig
import sway
from riglab import RigLab

# (1) 머리카락 끝 흔들림 폭 (px, 머리에서 본 끝점. 옆머리만 가슴에서 봄: v5.5 부터 가슴 앞 옷에 얹혀 있어, 고개만 움직여도 머리에서 본 폭이 커짐). v5.1 에서 잰 값의 약 1.15배: CPU 차이는 지나가고, 숫자를 만지면 걸리게.
#     참고로 '끝이 너무 흔들림' 말을 들었던 v4.5 는 걷기 77 / 118 / 37 / 61, 달리기 172 / 284 / 124 / 73 (docs/physics.md)
HAIR_MAX = {
    #        뒷머리 가운데, 뒷머리 바깥, 옆머리(가슴에서), 바보털, 앞머리
    'walk': (36, 44, 38, 23, 10),    # v5.4: 31, 38, 34, 18, - / v5.5: 31, 38, 32, 18, 8
    'run':  (80, 175, 63, 38, 15),   # v5.4: 69, 151, 55, 32, - / v5.5: 69, 151, 53, 32, 12
    'turn': (100, 130, 80, 46, 18),  # v5.4: 87, 112, 73, 39, - / v5.5: 87, 112, 56, 39, 15
}
# (2) 꼬리 끝(여섯째 마디의 끝)의 좌우 자리, 골반에서 본 px
TAIL_REST = 2.0                                              # 서 있을 때: 한쪽으로 쏠리면 안 됨 (사용자 요청)
TAIL_SIDE = {'walk': 105, 'run': 135, 'turn': 135}        # 좌우 가장 먼 거리: v5.1 값(90, 118, 115)의 약 1.15배. 꼬리 끝은 골반에서 3.5 단위쯤 떨어져 있음
# (3) 변 길이가 기본 자세보다 줄거나 늘어난 가장 큰 비율 (%)
BOW_LOOP = 3.0                                               # 허리 리본의 고리·매듭: 단단한 조각 (뼈 하나씩)
BOW_TAIL = 8.0                                               # 늘어진 꼬리: 뼈 세 개로 휘는 만큼만
SKIRT_RIBBON = 85.0                                          # 치마 리본은 치마 천의 무게를 따라가 늘어남: v5.1 값(73.9%)의 약 1.15배. 줄이려면 리본에 제 뼈를 줘야 함
EDGE_MIN, SKIRT_EDGE = .0015, .04                            # 0.15px 보다 짧은 변은 비율이 뜻이 없어 뺌. 늘어나는 것이 정해진 치마 리본은 4px 이상의 변만 (2px 안팎의 변은 면을 줄일 때마다 새로 생기거나 없어져 값이 튐)

RESET = "r.clip = null; r.clock = 0; r.acc = 0; r.wind = 0;"  # 앞에서 돌린 것에 결과가 달라지지 않게
TAIL_JS = """([id, sec]) => { const r = window.model.rig, H = r.id.hips, i = r.id.tail6, v = r.X[0].clone(), q = r.W[0].clone(), out = []; %s
  if (id) r.play(id, 0); r.settle(); r.pose(0); r.solve(0, true);
  for (let k = 0; k < 60 * (sec + 1); k++) { r.update(1 / 60); if (k >= 60) out.push(v.copy(r.springs.get(i).cur).sub(r.X[H]).applyQuaternion(q.copy(r.W[H]).invert()).x); } return out; }""" % RESET
MATS_JS = """([id, sec]) => { const r = window.model.rig, out = []; %s r.play(id, 0); r.settle(); r.pose(0); r.solve(0, true);
  for (let k = 0; k < 60 * (sec + 1); k++) { r.update(1 / 60); if (k >= 30 && k %% 4 === 0) out.push(Array.from(r.data)); } return out; }""" % RESET


def edges(t):
    return np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0)


def pieces(m, t):
    """삼각형 t 를 이어진 조각으로 나눔 (같은 자리의 점은 하나로)"""
    w = np.unique(np.round(m.v * 20000).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1); q = w[t]; n = len(w)
    c = connected_components(coo_matrix((np.ones(len(q) * 2), (np.r_[q[:, 0], q[:, 1]], np.r_[q[:, 1], q[:, 2]])), shape=(n, n)), directed=False)[1]
    return [t[c[q[:, 0]] == k] for k in np.unique(c[q[:, 0]])]


def ribbons(root):
    """[(묶음, 메시, 변)]"""
    P = {p['id']: p['meshes'] for p in pickle.load(open(f'{root}/build/parts.pkl', 'rb'))}; out = []
    a = P['apron'][0]; t = a.tri()
    for q in pieces(a, t[a.tm == a.mats.index('ribbon')]):
        out.append(('허리 리본 꼬리' if rig.px(a.v[np.unique(q)])[1].max() > 600 else '허리 리본 고리·매듭', a, edges(q)))
    return out + [('치마 리본', m, edges(m.tri())) for m in P['skirtRibbons']]


def stretch(m, e, M, least=EDGE_MIN):
    """변 길이 변화의 가장 큰 비율 (%). M: [장면, 뼈, 3, 4]"""
    l = np.linalg.norm(m.v[e[:, 0]] - m.v[e[:, 1]], axis=1); e, l = e[l > least], l[l > least]
    u, j = np.unique(e, return_inverse=True); e = j.reshape(e.shape); worst = 0.0
    for F in M:
        v = rig.deform(m.v[u], m.bi[u], m.bw[u], F); worst = max(worst, float(np.abs(np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1) / l - 1).max()))
    return worst * 100


def main():
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.'); bad = []
    R = ribbons(root); L = RigLab(root)
    L.pg.evaluate("() => { window.names = Object.entries(window.model.rig.id).sort((a, b) => a[1] - b[1]).map((e) => e[0]); }")

    def over(name, v, lim, unit):
        if v > lim: bad.append(f'{name} {v:.1f}{unit} (기준 {lim:g})')
        return f'{v:.1f}/{lim:g}' + (' 넘음' if v > lim else '')

    print('[머리카락 끝 흔들림 폭 px, 잰 값/기준]')
    for clip, lim in HAIR_MAX.items():
        L.pg.evaluate("() => { const r = window.model.rig; %s }" % RESET)
        q = sway.sway(L, (clip,))[clip]; L.pg.evaluate("() => { const r = window.model.rig; %s window.frame_ = 'chest'; }" % RESET); q['옆머리'] = sway.sway(L, (clip,))[clip]['옆머리']; L.pg.evaluate("() => { window.frame_ = 'head'; }")
        print(f'  {clip:5s} ' + ' · '.join(f'{g} {over(f"{clip} {g}", q[g][0], l, "px")}' for (g, _), l in zip(sway.GROUP, lim)))

    print('[꼬리 끝 좌우 px]')
    x = np.array(L.pg.evaluate(TAIL_JS, [None, 4])) * 100
    print('  서 있기 ' + over('꼬리 쏠림', float(np.abs(x).max()), TAIL_REST, 'px'))
    for clip, sec in (('walk', 4), ('run', 3), ('turn', 9)):
        x = np.array(L.pg.evaluate(TAIL_JS, [clip, sec])) * 100
        print(f'  {clip:5s} ' + over(f'{clip} 꼬리 좌우', float(np.abs(x).max()), TAIL_SIDE[clip], 'px') + f'  (평균 {x.mean():+.1f})')

    print('[리본 변 길이 변화 %, 달리기·춤]')
    worst = {}
    for clip, sec in (('run', 3), ('dance', 17)):
        M = np.array(L.pg.evaluate(MATS_JS, [clip, sec])); M = M.reshape(len(M), -1, 3, 4)
        for k, m, e in R: worst[k] = max(worst.get(k, 0), stretch(m, e, M, SKIRT_EDGE if k == '치마 리본' else EDGE_MIN))
    L.close()
    for k, lim in (('허리 리본 고리·매듭', BOW_LOOP), ('허리 리본 꼬리', BOW_TAIL), ('치마 리본', SKIRT_RIBBON)):
        if k not in worst: bad.append(f'{k} 조각을 찾지 못함'); continue
        print(f'  {k} ' + over(k, worst[k], lim, '%'))
    print('흔들림 기준 넘음: ' + ', '.join(bad) if bad else '흔들림 기준 안')
    sys.exit(bool(bad))


if __name__ == '__main__': main()
