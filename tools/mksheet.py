"""새 캐릭터의 그림(정면, 옆, 뒤) -> 이 코드의 좌표에 맞춘 삼면도. 머리(정수리~턱)를 232px 로, 발바닥을 y 945 로 맞춤
python tools/mksheet.py out.jpg 정면 옆 뒤     그림마다 '파일:x0,x1,가운데 x,정수리 y,턱 y,발바닥 y' (그 그림의 px. x0~x1 은 오려 낼 폭)
예: python tools/mksheet.py build/sheet.jpg my.png:60,560,310,120,480,1400 my.png:600,1000,800,120,480,1400 my.png:1050,1550,1300,120,480,1400
px 는 python tools/crop.py out.png x0 y0 x1 y1 배율 50 --im=my.png 로 읽음. 옆 그림은 왼쪽을 보고 있어야 하고(오른쪽을 보면 먼저 뒤집음), 가운데 x 는 목의 가운데
끝에 나오는 등신(geo.HEADS)과 머리·몸의 자리 바꾸는 식을 적어 둘 것. 결과를 data/sheet.jpg 에 넣으면 checks/views.py 가 그것과 비교함"""
import _path
import sys
import numpy as np
from PIL import Image
from geo import CHIN, CX, HAIR_TOP, NECK_D, SOLE

W, H, AT = 1800, 1008, (CX, NECK_D, 1445.5); HEAD = CHIN - HAIR_TOP      # AT: 삼면도에서 세 그림의 가운데 x


def place(out, spec, cx):
    """그림 하나를 오려 배율을 맞추고 붙임 -> 등신"""
    f, q = spec.rsplit(':', 1); x0, x1, c, top, chin, sole = map(float, q.split(','))
    if not (x0 < c < x1 and top < chin < sole): raise SystemExit(f'순서가 맞지 않음: {spec}  (x0 < 가운데 < x1, 정수리 < 턱 < 발바닥)')
    k = HEAD / (chin - top); pad = (sole - top) * .04; im = Image.open(f).convert('RGBA'); im = Image.alpha_composite(Image.new('RGBA', im.size, 'white'), im).convert('RGB')
    y0 = max(top - pad, 0); px, py = cx + (x0 - c) * k, SOLE + (y0 - sole) * k; w, h = round((x1 - x0) * k), round((sole + pad - y0) * k)
    if py < 0: raise SystemExit(f'등신이 {(sole - top) / (chin - top):.2f} 라 위로 넘침. 이 코드의 삼면도에는 4등신 안팎까지 들어감')
    q = np.asarray(im.resize((w, h), Image.LANCZOS, box=(x0, y0, x1, min(sole + pad, im.height)))); a, b = round(px), round(py); s = out[b:b + h, max(a, 0):a + w]; s[:] = np.minimum(s, q[:s.shape[0], max(-a, 0):][:, :s.shape[1]]); return (sole - top) / (chin - top)


if __name__ == '__main__':
    if len(sys.argv) != 5: raise SystemExit(__doc__)
    out = np.full((H, W, 3), 255, np.uint8); hd = [place(out, s, c) for s, c in zip(sys.argv[2:], AT)]; Image.fromarray(out).save(sys.argv[1], quality=95); h = hd[0]; chin = SOLE - (h - 1) * HEAD; ky = (SOLE - chin) / (SOLE - CHIN)
    print(sys.argv[1], '| 등신 정면 %.3f 옆 %.3f 뒤 %.3f' % tuple(hd), '' if max(hd) - min(hd) < .06 else '<- 그림끼리 비율이 다름. 어느 그림을 따를지 정할 것')
    print(f'geo.HEADS = {h:.3f} | 삼면도의 정수리 y {SOLE - h * HEAD:.0f}, 턱 y {chin:.0f}, 발바닥 y {SOLE:.0f}')
    print(f'코드에 적는 px  머리: x 그대로, y = 삼면도 y - {chin - CHIN:.1f}' + ('' if abs(ky - 1) < .005 else f'  |  몸: x = {CX} + (삼면도 x - {CX}) / {ky:.3f}, y = {SOLE:.0f} - ({SOLE:.0f} - 삼면도 y) / {ky:.3f}'))
