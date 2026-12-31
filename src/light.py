"""움직이는 모델용 가벼운 판: 정밀 모델(build.py 가 남긴 build/parts_raw.pkl)에서 필요한 면만 남김
DETAIL=0.5 python src/light.py build/light.pkl  (MMD) | TRACK=1 DETAIL=0.32 python src/light.py build/lite.pkl  (VRChat: 얼굴은 페이스 트래킹이 든 가벼운 것으로)"""
import pickle
import sys

import bake
import face
import lean
import mats
import memo
import rig
import slim
from geo import *

def tuck(m, depth=1.5, turns=4):
    """속치마 프릴에서 치마 밑단 속에 끼워 둔 자리(앞 세 줄)를 줄인 치마의 겉면보다 depth px 안쪽에 둠.
    줄이면 밑단이 각지므로, 그대로 두면 프릴이 각진 면 밖으로 나와 밑단 위에 흰 조각이 네모나게 보임. 남은 줄이 밑단을 건너뛰므로 그 다음 줄까지의 칸을 보고,
    점만이 아니라 칸 속에서 밑단보다 위에 있는 표본을 모두 재서 (주름이 접힌 자리에서는 변의 가운데가 나옴) 칸의 네 점을 함께 옮김"""
    from trimesh import Trimesh
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    I = next(G for G in m.hi.lat if G['name'] == 'petticoat')['I']; at = np.full(len(m.hi.v), -1); at[m.src] = np.arange(len(m.src)); i = at[I]; k = np.where((i >= 0).any((0, 2)))[0]; i = i[:, k[:np.searchsorted(k, 3) + 1]]; i = i[:, :, (i >= 0).all((0, 1))]      # [겹, 줄, 칸]
    R = RayMeshIntersector(Trimesh(m.v, m.tri()[m.tm == m.mats.index('dress')], process=False)); px, back = rig.SXY, .25; w = np.linspace(0, 1, 7); a, b = (x.ravel() for x in np.meshgrid(w, w)); o = 0 * a; W = np.concatenate([np.where((a >= b)[:, None], np.stack([1 - a, a - b, b, o], 1), np.stack([1 - b, o, a, b - a], 1)), np.where((a + b <= 1)[:, None], np.stack([1 - a - b, a, o, b], 1), np.stack([o, 1 - b, a + b - 1, 1 - a], 1))]); n = 0      # 네모 칸은 실제로는 삼각형 둘이라, 두 대각선으로 접은 면 위의 표본을 모두 봄
    for _ in range(turns):
        c = np.stack([i[:, :-1, :-1], i[:, 1:, :-1], i[:, 1:, 1:], i[:, :-1, 1:]], -1).reshape(-1, 4); p = np.einsum('qk,ckx->cqx', W, m.v[c]).reshape(-1, 3); out = lambda x: unit((x - [0, 0, (NECK_D - 846) * px]) * [1, 0, 1]); u = out(p)
        loc, ri, _ = R.intersects_location(p - u * back, u, multiple_hits=True); s = np.linalg.norm(loc - (p - u * back)[ri], axis=1); far = np.zeros(len(p)); ok = s < .45; np.maximum.at(far, ri[ok], s[ok]); need = np.where((far > 0) & (rig.skirt_at(*rig.px(p))[1] < .998), depth * px - (far - back), 0).reshape(len(c), -1).max(1)      # 표본마다 겉면까지 남은 거리
        push = np.zeros(len(m.v)); np.maximum.at(push, c.ravel(), np.repeat(np.clip(need, 0, 8 * px), 4)); q = push[i].max(0); q[:, 0] = q[:, -1] = np.maximum(q[:, 0], q[:, -1]); push[i] = q[None]; k = push > 1e-5      # 겉과 속 두 겹, 이음매의 두 점은 함께
        if not k.any(): break
        m.v[k] -= out(m.v[k]) * push[k][:, None]; n = max(n, int(k.sum()))
    return n


lv = 'mmd' if DETAIL >= .45 else 'vrc'
P = pickle.load(open('build/parts_raw.pkl', 'rb')); K = rig.Skin()
if lv == 'vrc':
    F = memo.call(face.build)
    for p in P:
        if p['cat'] == '얼굴': p['meshes'] = F[dict(face='head', eyeWhite='eye_white', iris='iris', lashes='lash', brows='brow', mouth='mouth')[p['id']]]
K.bind(P)
if lv == 'vrc':
    T = rig.pose(K, rig.arm_pose(K, 8)); keep = []      # 그늘은 두 팔을 벌린 자세에서 계산 (팔 밑에 어두운 얼룩이 남지 않게)
    for p in P:
        for m in p['meshes']:
            keep.append((m, m.v, m.nrm)); m.rest = m.v; n = normals(m) if m.nrm is None else m.nrm; m.v, m.nrm = rig.deform(m.v, m.bi, m.bw, T), rig.deform_n(n, m.bi, m.bw, T)
    bake.bake_split(P, only={'face'})
    for m, v, k in keep: m.v, m.nrm = v, k; del m.rest
print(slim.all(P, lv, mats.table(), say=True))
print('프릴 뿌리를 넣은 점', tuck(next(p for p in P if p['id'] == 'dress')['meshes'][0]))      # 두 판 모두. MMD 는 v5.5 에서 허용 오차를 조금 늘리자 튀어나왔는데, 검사가 VRChat 판만 봐서 놓쳤음
if lv == 'vrc':
    lean.weights(P, K)                                       # 흔들림 뼈를 줄인 뼈대의 무게로 (뼈 번호는 그대로라 검사도 그대로 통함)
pickle.dump(P, open(sys.argv[1], 'wb'))
print('가벼운 판', lv, sum(len(m.tri()) for p in P for m in p['meshes']), '삼각형', sum(len(m.v) for p in P for m in p['meshes']), '점')
