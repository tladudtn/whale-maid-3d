"""삼면도와 완성 모델(그림 자세)을 같은 시점에서 비교: 겹침 비율, 나란히 놓은 그림"""
import _path
import sys
import numpy as np
from scipy.ndimage import binary_fill_holes
from riglab import RigLab
from sheet import V, orig, snap, mask, row, Z
from PIL import Image
L = RigLab(); out = {}
for n in V:
    a, b = orig(n), snap(L, n, view=n); out[n] = (a, b)
    ma, mb = binary_fill_holes(mask(a)), binary_fill_holes(mask(b))
    print(n, '겹침(IoU)', round((ma & mb).sum() / (ma | mb).sum(), 3), '원본만', round((ma & ~mb).sum() / ma.sum(), 3), '모델만', round((mb & ~ma).sum() / ma.sum(), 3))
    d = np.full((*ma.shape, 3), 255, np.uint8); d[ma & mb] = (205, 210, 225); d[ma & ~mb] = (230, 70, 70); d[mb & ~ma] = (60, 120, 240); out[n] += (Image.fromarray(d),)
A = row(*out['front'][:2], *out['side'][:2], *out['back'][:2]); A.resize((2560, round(2560 * A.height / A.width)), Image.LANCZOS).save('build/cmp_all.png')
row(out['front'][2], out['side'][2], out['back'][2]).resize((1300, round(1300 * 1870 / (1180 + 830 + 1200 + 16))), Image.LANCZOS).save('build/cmp_d.png')
L.close()
