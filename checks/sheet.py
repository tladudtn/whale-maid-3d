"""원본과 같은 px 자리에 정사영으로 그려 윤곽·색을 비교"""
import _path
import sys
import numpy as np
from shot import *
from PIL import ImageChops
Z = 2
BC = 1445.5                                                  # 후면 그림의 몸 중심
V = {'front': ((100, 25, 690, 960), [0, 0, 1], lambda x: x - PX), 'side': ((715, 25, 1130, 960), [1, 0, 0], lambda x: x - 845.0), 'back': ((1160, 25, 1760, 960), [0, 0, -1], lambda x: x - BC)}
def snap(L, name, **o):
    (x0, y0, x1, y1), d, f = V[name]
    w, h = x1 - x0, y1 - y0
    m = f((x0 + x1) / 2) / 100
    c = [m, 0, 0] if name == 'front' else [0, 0, -m] if name == 'side' else [-m, 0, 0]
    c[1] = (945.0 - (y0 + y1) / 2) / 100
    return L.snap(dir=d, center=c, height=h / 100, w=w * Z, h=h * Z, line=2.0, eye=[(945.0 - 250) / 100, 30.0, 0.6], **o)
def orig(name):
    (x0, y0, x1, y1), *_ = V[name]
    return ORIG.crop((x0, y0, x1, y1)).resize(((x1 - x0) * Z, (y1 - y0) * Z), Image.LANCZOS)
def mask(im, th=18):
    a = np.asarray(im).astype(int)
    return (255 - a.min(-1)) > th
if __name__ == '__main__':
    L = Lab('out/all_q.glb')
    from scipy.ndimage import binary_fill_holes
    for n in V:
        a, b = orig(n), snap(L, n)
        ma, mb = binary_fill_holes(mask(a)), binary_fill_holes(mask(b))
        print(n, '겹침(IoU)', round((ma & mb).sum() / (ma | mb).sum(), 3), '원본만', round((ma & ~mb).sum() / ma.sum(), 3), '모델만', round((mb & ~ma).sum() / ma.sum(), 3))
        d = np.full((*ma.shape, 3), 255, np.uint8); d[ma & mb] = (205, 210, 225); d[ma & ~mb] = (230, 70, 70); d[mb & ~ma] = (60, 120, 240)
        d = Image.fromarray(d)
        row(a, b, d).save(f'build/v_{n}.png')
    L.close()


def zoom(L, name, x0, y0, x1, y1, z, **o):
    """원본의 네모 영역과 같은 자리를 나란히"""
    _, d, f = V[name]
    m = f((x0 + x1) / 2) / 100
    c = [m, 0, 0] if name == 'front' else [0, 0, -m] if name == 'side' else [-m, 0, 0]
    c[1] = (945.0 - (y0 + y1) / 2) / 100
    return row(crop(x0, y0, x1, y1, z), L.snap(dir=d, center=c, height=(y1 - y0) / 100, w=round((x1 - x0) * z), h=round((y1 - y0) * z), line=2.2, eye=[(945.0 - 250) / 100, 30.0, 0.6], **o))
