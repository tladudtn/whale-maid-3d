"""원본과 렌더를 같은 px 좌표에 놓고 눈동자, 속눈썹, 입, 턱 끝의 자리를 수치로 비교. 겹친 그림은 build/overlay.png. python tools/measure.py"""
import _path
import numpy as np
from shot import *
L = Lab('out/all_q.glb')
Z = 6; R = (205, 60, 490, 345)
a = np.asarray(crop(*R, Z)).astype(int); b = np.asarray(L.head_front(*R, Z, line=2.0)).astype(int)
L.close()
Image.fromarray(((a + b) // 2).astype(np.uint8)).save('build/overlay.png')
def box(im, x0, y0, x1, y1, fn):
    s = im[round((y0 - R[1]) * Z):round((y1 - R[1]) * Z), round((x0 - R[0]) * Z):round((x1 - R[0]) * Z)]
    m = fn(s[..., 0], s[..., 1], s[..., 2])
    ys, xs = np.where(m)
    lo = lambda v: np.percentile(v, 1.0); hi = lambda v: np.percentile(v, 99.0)
    return np.array([x0 + lo(xs) / Z, y0 + lo(ys) / Z, x0 + hi(xs) / Z, y0 + hi(ys) / Z])
iris = lambda r, g, b_: (b_ - r > 28) & (b_ > 60)
dark = lambda r, g, b_: (r + g + b_ < 210)
mouth = lambda r, g, b_: (r + g + b_ < 520)
T = [('왼눈 눈동자', (286, 250, 326, 284), iris), ('오른눈 눈동자', (368, 250, 408, 284), iris), ('왼눈 속눈썹', (272, 240, 326, 262), dark), ('오른눈 속눈썹', (368, 240, 422, 262), dark), ('입', (326, 300, 370, 313), mouth)]
print(f"{'':14s}{'원본 (x0 y0 x1 y1)':>34s}{'모델':>34s}   최대 차이(px)")
for n, bx, f in T:
    p, q = box(a, *bx, f), box(b, *bx, f)
    print(f'{n:12s}', np.round(p, 1), np.round(q, 1), round(float(np.abs(p - q).max()), 1))
# 턱 끝: 가운데 세로줄에서 피부가 끝나는 곳
def chin(im):
    c = im[:, round((347 - R[0]) * Z)]; y = np.arange(len(c)) / Z + R[1]
    ok = (y > 318) & (c.sum(1) < 560)
    return y[ok][0]
print('턱 끝 y', round(chin(a), 1), round(chin(b), 1))
# 등신: 정수리(머리카락)~턱, 턱~바닥
from geo import CH, HEAD_H
print('등신', round((CH + HEAD_H) / HEAD_H, 2))
