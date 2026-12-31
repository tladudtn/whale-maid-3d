"""삼면도와 완성 모델(그림 자세)을 같은 시점에서 비교: 겹침 비율, 높이마다의 윤곽 폭, 나란히 놓은 그림. python checks/views.py [다른 판의 폴더]"""
import _path
import sys
import numpy as np
from scipy.ndimage import binary_fill_holes, label
from riglab import RigLab
from sheet import V, orig, snap, mask, row, Z
from PIL import Image
YS = dict(front=(150, 205, 262, 336, 400, 500, 600, 700, 850), side=(150, 205, 262, 336, 400, 500, 600, 850), back=(150, 205, 262, 336, 400, 500, 600))      # 윤곽을 재는 높이(px). 정면·후면은 양 끝의 거리, 측면은 앞 끝의 깊이


def body(m): k, _ = label(m); return k == np.bincount(k[k > 0]).argmax()      # 옆 그림에서 넘어온 조각은 빼고 몸만
def edge(m, n, y): i = np.where(m[round((y - V[n][0][1]) * Z)])[0] / Z + V[n][0][0]; return i[0] if n == 'side' else i[-1] - i[0]


L = RigLab(*sys.argv[1:2]); out = {}
for n in V:
    a, b = orig(n), snap(L, n, view=n); out[n] = (a, b)
    ma, mb = binary_fill_holes(mask(a)), binary_fill_holes(mask(b))
    print(n, '겹침(IoU)', round((ma & mb).sum() / (ma | mb).sum(), 3), '원본만', round((ma & ~mb).sum() / ma.sum(), 3), '모델만', round((mb & ~ma).sum() / ma.sum(), 3))
    qa, qb = body(ma), body(mb); at = [y for y in YS[n] if all(m[round((y - V[n][0][1]) * Z)].any() for m in (qa, qb))]      # 등신이 낮으면 위쪽 높이에는 아무것도 없음
    print(n, '윤곽', '앞 끝 깊이' if n == 'side' else '폭', '(그림→모델 px)', ' '.join(f'y{y} {edge(qa, n, y):.0f}→{edge(qb, n, y):.0f}' for y in at))
    d = np.full((*ma.shape, 3), 255, np.uint8); d[ma & mb] = (205, 210, 225); d[ma & ~mb] = (230, 70, 70); d[mb & ~ma] = (60, 120, 240); out[n] += (Image.fromarray(d),)
A = row(*out['front'][:2], *out['side'][:2], *out['back'][:2]); A.resize((2560, round(2560 * A.height / A.width)), Image.LANCZOS).save('build/cmp_all.png')
row(out['front'][2], out['side'][2], out['back'][2]).resize((1300, round(1300 * 1870 / (1180 + 830 + 1200 + 16))), Image.LANCZOS).save('build/cmp_d.png')
L.close()
