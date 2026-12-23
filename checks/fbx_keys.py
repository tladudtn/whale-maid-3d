"""FBX 를 다시 불러와 셰이프 키가 VRM 과 같은 모양인지: 키마다 움직인 점의 자리와 양을 비교"""
import _path
import os, pickle, bpy, numpy as np, human, rig
from scipy.spatial import cKDTree
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=os.path.abspath('build/fbx/whale_maid.fbx'))
o = next(x for x in bpy.data.objects if x.type == 'MESH' and x.name.startswith('Face')); kb = o.data.shape_keys.key_blocks; n = len(o.data.vertices); R = np.array(o.matrix_world.to_3x3()); g = lambda k: (lambda a: (k.data.foreach_get('co', a), a.reshape(-1, 3))[1])(np.zeros(n * 3, np.float32)) @ R.T
B = g(kb[0]); C, I = pickle.load(open('build/lite_atlas.pkl', 'rb')); K = rig.Skin(); ME, head, tail = human.meshes(C, K); m = dict(ME)['Face']; Z = lambda v: np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1) * human.KV
V = Z(m['v']); d, i = cKDTree(B).query(V); print('점', n, 'VRM 점', len(V), '가장 먼 짝', round(d.max() * 1000, 3), 'mm'); bad = 0; S = dict(human.shapes(m['morph'])); names = [k.name for k in kb][1:]
print('키', len(names), '이름 차이', set(names) ^ set(S) or '없음')
for k in kb[1:]:
    e = np.linalg.norm((g(k) - B)[i] - Z(S[k.name]), axis=1).max() * 1000
    if e > .05: bad += 1; print('  다름', k.name, round(e, 3), 'mm')
print('어긋난 키', bad)
