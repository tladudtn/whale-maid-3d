"""MMD 물리에서 사슬이 얼마나 처지는지 재서 관절 한계를 보정: python src/sagfit.py build/light_atlas.pkl"""
import json, pickle, subprocess, sys
import numpy as np
from scipy.spatial.transform import Rotation as Rt
from mmdview import MMD
import pmx

KEEP = .8                                                    # 실제 MMD 와 조금 다를 수 있어 잰 값의 80% 만 씀


def angles():
    info = pickle.load(open('build/pmx_info.pkl', 'rb')); J = {j['name']: j for j in info['joints'] if '-' not in j['name'] and '腰リボン' not in j['name']}; N = list(J)      # 허리 리본은 치마에 얹혀 쉬므로 재지 않음
    b = MMD(physics=True); b.step(4)
    if not b.pg.evaluate("() => { const c = window.helper.objects.get(window.mesh).physics.constraints[0].constraint; return c.setParam !== undefined }"):
        print('주의: 관절 단단함(STOP ERP)이 MMD 와 다름')
    Q = b.pg.evaluate("n => n.map((x) => window.mesh.skeleton.bones.find((b) => b.name === x).quaternion.toArray())", N); b.close()
    out = {}
    for n, q in zip(N, Q):
        x, y, z, w = q; m = pmx.mat(J[n]['rot']); M = m.T @ Rt.from_quat([-x, -y, z, w]).as_matrix() @ m
        out[n] = np.degrees(Rt.from_matrix(M).as_rotvec())[0] * pmx.FLIP * (1 if abs(J[n]['lo'][0]) < abs(J[n]['hi'][0]) else -1)      # 음수 = 처짐
    return out


L = {}
for it in range(5):
    json.dump(L, open('data/sag.json', 'w'), ensure_ascii=False)
    subprocess.run([sys.executable, 'src/pmx.py', sys.argv[1]], check=True, stdout=subprocess.DEVNULL)
    a = angles(); g = {}
    for n, x in a.items():
        g.setdefault(n[1:] if n[0] in '左右' else n, []).append(x)
    mean = -np.mean([min(np.mean(x), 0) for x in g.values()]); print(f'{it}회: 처짐 평균 {mean:.2f}도, 가장 큰 곳', sorted(((round(float(np.mean(x)), 2), n) for n, x in g.items()))[:4])
    if it == 4:
        if mean > .8: raise SystemExit('보정해도 처짐이 줄지 않음: web/build.mjs 의 물리 미리보기(mmd-order)나 pmx.py 의 강체를 확인할 것')
        break
    for n, x in g.items():
        L[n] = round(float(np.clip(L.get(n, 0) - .8 * np.mean(x), 0, 14)), 3)
L = {n: round(x * KEEP, 2) for n, x in L.items()}
json.dump(L, open('data/sag.json', 'w'), ensure_ascii=False, indent=0); subprocess.run([sys.executable, 'src/pmx.py', sys.argv[1]], check=True)
print(L)
