"""그림을 px 눈금과 함께 크게 보고, 높이마다 윤곽(속은 채워서 봄)의 자리를 숫자로 읽음
python tools/crop.py out.png x0 y0 x1 y1 배율 [눈금 간격] [--im=그림]     눈금은 10px 마다, 다섯 칸마다 붉은 선
python tools/crop.py rows y0 y1 간격 [--im=그림]                          y | 정면 | 옆 | 뒤 마다 '왼쪽-오른쪽' 구간
--im 이 없으면 삼면도(data/sheet.jpg). 구간이 여럿이면 팔, 몸통, 다리가 떨어져 있는 것"""
import _path
import sys
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_fill_holes
import here

VIEW = {'정면': (0, 700), '옆': (700, 1140), '뒤': (1140, 1800)}      # 삼면도에서 그림마다의 x 범위


def crop(R, x0, y0, x1, y1, z, g=10):
    q = R.crop([round(v) for v in (x0, y0, x1, y1)]).resize((round((x1 - x0) * z), round((y1 - y0) * z)), Image.LANCZOS); d = ImageDraw.Draw(q); f = here.font(12, False); c = lambda v: (90, 160, 255) if v % (5 * g) else (255, 60, 60)
    for x in np.arange(np.ceil(x0 / g) * g, x1, g):
        d.line([((x - x0) * z, 0), ((x - x0) * z, q.height)], fill=c(x))
        if g * z >= 34 or not x % (5 * g): d.text(((x - x0) * z + 2, 0), f'{x:g}', fill=(0, 0, 0), font=f)
    for y in np.arange(np.ceil(y0 / g) * g, y1, g):
        d.line([(0, (y - y0) * z), (q.width, (y - y0) * z)], fill=c(y))
        if g * z >= 16 or not y % (5 * g): d.text((2, (y - y0) * z), f'{y:g}', fill=(0, 0, 0), font=f)
    return q


def runs(on, gap=3):
    """참인 구간들 [(왼쪽, 오른쪽)]. gap 보다 좁은 틈은 이어서 봄"""
    e = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0])).reshape(-1, 2).tolist(); o = []
    for a, b in e:
        if o and a - o[-1][1] < gap: o[-1][1] = b
        else: o.append([a, b])
    return [(a, b) for a, b in o if b - a > 2]


if __name__ == '__main__':
    im = [x[5:] for x in sys.argv if x.startswith('--im=')]; a = [x for x in sys.argv[1:] if not x.startswith('--')]; need = 4 if a[:1] == ['rows'] else 6
    if len(a) < need: raise SystemExit(__doc__)
    R = Image.open(im[0] if im else here.SHEET).convert('RGB'); v = [float(x) for x in a[1:]]
    if a[0] == 'rows':
        A = binary_fill_holes(255 - np.asarray(R).astype(int).min(-1) > 18); view = {'그림': (0, R.width)} if im else VIEW; print('y', *view, sep=' | ')
        for y in np.arange(*v).astype(int): print(y, *(' '.join(f'{p + x0}-{q + x0}' for p, q in runs(A[y, x0:x1])) or '-' for x0, x1 in view.values()), sep=' | ')
    else: q = crop(R, *v); q.save(a[0]); print(a[0], q.size)
