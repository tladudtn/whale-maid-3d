"""면을 줄인 세 판에서 되살아나기 쉬운 것: (1) 왼손과 오른손이 거울처럼 같은지, (2) 치마 밑단 위로 흰 프릴이 튀어나오는지. python checks/thin.py
(1) v5.5 까지, 시험 자세에서 왼손이 치마에 닿았다고 slim.nudge 가 새끼손가락의 점을 웹 1.2 / MMD 1.8 / VRChat 3px 밀어 마디가 단처럼 튀어나왔음
(2) v5.5 의 MMD 판에서 허용 오차를 조금 늘리자 되살아났는데, 검사가 VRChat 판만 봐서 놓쳤음. 그래서 늘 세 판을 함께 봄"""
import _path
import pickle, sys
import numpy as np
import rig
from scipy.spatial import cKDTree
from pierce_legs import hem

SAME = .3                                                    # 좌우의 차이 (px)


def hands(f):
    """손의 점마다 거울에 비춘 자리에서 가장 가까운 점까지의 거리 (px)와 원본 px 자리"""
    m = next(p for p in pickle.load(open(f, 'rb')) if p['id'] == 'base')['meshes'][0]; K = rig.Skin(); on = np.array([b.name.split('.')[0].rstrip('123') in ('hand', 'thumb', 'index', 'middle', 'ring', 'little') for b in K.bones]); i = (m.bw * on[m.bi]).sum(1) > .5; v = m.v[i]
    return cKDTree(v).query(v * [-1, 1, 1])[0] * 100, np.stack(rig.px(v), 1)


bad = 0
for n, f in (('웹', 'build/parts.pkl'), ('MMD', 'build/light.pkl'), ('VRChat', 'build/lite.pkl')):
    d, p = hands(f); k = d > SAME; H = hem(f); bad += k.any() + bool(H)
    print(f'{n:6s} 손의 점 {len(d)}  좌우가 {SAME}px 넘게 다른 점 {k.sum()} (최대 {d.max():.2f}px)' + (f' 가장 다른 자리 x, y, d {p[d.argmax()].round(0)}' if k.any() else '') + f'  밑단 위로 나온 프릴 ' + (f'{len(H)}곳 {H[:2]}' if H else '없음'))
print('줄인 판 이상 없음' if not bad else '줄인 판에 이상 있음')
