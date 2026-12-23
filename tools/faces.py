"""표정 정면 사진: 페이지의 표정 메뉴에 있는 것과 기본 표정을 정면에서 찍어 한 장으로. python tools/faces.py <저장할 png> [가로 칸 수]"""
import _path
import here
import sys
from PIL import Image, ImageDraw, ImageFont
from riglab import RigLab
import geo

import expr

FACES = [('기본', {})] + list(expr.EXPRESS.values())
S, K, GAP, CAP, BG = 800, 2, 22, 88, '#eef1fb'                # 한 칸 크기, 크게 그려 줄이는 배율, 사이, 이름 칸, 배경

if __name__ == '__main__':
    out = sys.argv[1]; cols = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    L = RigLab(*sys.argv[3:4]); ims = [L.snap(dir=[0, 0, 1], center=[0, geo.CH + .86, .35], height=3.15, w=S * K, h=S * K, persp=18, morph=m, line=3.0, bg=BG).resize((S, S), Image.LANCZOS) for _, m in FACES]; L.close()
    rows = -(-len(ims) // cols); W = Image.new('RGB', (cols * S + (cols + 1) * GAP, rows * (S + CAP) + (rows + 1) * GAP), '#ffffff'); d = ImageDraw.Draw(W)
    f = here.font(52)
    for i, ((n, _), im) in enumerate(zip(FACES, ims)):
        x, y = GAP + (i % cols) * (S + GAP), GAP + (i // cols) * (S + CAP + GAP); W.paste(im, (x, y)); d.text((x + S / 2, y + S + CAP / 2), n, font=f, fill='#232a4d', anchor='mm')
    W.save(out); print(W.size)
