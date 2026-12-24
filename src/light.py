"""움직이는 모델용 가벼운 판: 정밀 모델(build.py 가 남긴 build/parts_raw.pkl)에서 필요한 면만 남김
DETAIL=0.5 python src/light.py build/light.pkl  (MMD) | TRACK=1 DETAIL=0.32 python src/light.py build/lite.pkl  (VRChat: 얼굴은 페이스 트래킹이 든 가벼운 것으로)"""
import pickle
import sys

import bake
import face
import mats
import rig
import slim
from geo import *

lv = 'mmd' if DETAIL >= .45 else 'vrc'
P = pickle.load(open('build/parts_raw.pkl', 'rb')); K = rig.Skin()
if lv == 'vrc':
    F = face.build()
    for p in P:
        if p['cat'] == '얼굴': p['meshes'] = F[dict(face='head', eyeWhite='eye_white', iris='iris', lashes='lash', brows='brow', mouth='mouth')[p['id']]]
K.bind(P)                                                    # 가벼운 판은 허리 리본이 치마 천을 그대로 따라가므로 무게를 다시 매김 (rig.RIB_SWAY)
if lv == 'vrc':
    T = rig.pose(K, rig.arm_pose(K, 8)); keep = []      # 그늘은 두 팔을 벌린 자세에서 계산 (팔 밑에 어두운 얼룩이 남지 않게)
    for p in P:
        for m in p['meshes']:
            keep.append((m, m.v, m.nrm)); m.rest = m.v; n = normals(m) if m.nrm is None else m.nrm; m.v, m.nrm = rig.deform(m.v, m.bi, m.bw, T), rig.deform_n(n, m.bi, m.bw, T)
    bake.bake_split(P, only={'face'})
    for m, v, k in keep: m.v, m.nrm = v, k; del m.rest
print(slim.all(P, lv, mats.table(), say=True))
pickle.dump(P, open(sys.argv[1], 'wb'))
print('가벼운 판', lv, sum(len(m.tri()) for p in P for m in p['meshes']), '삼각형', sum(len(m.v) for p in P for m in p['meshes']), '점')
