"""파츠의 칸(사각형)만 빠르게 그림: 앞과 뒤, 대각선 없이. 삼각형 칸은 분홍. python tools/grid.py build/parts.pkl hairBack out.png [x0,y0,x1,y1]
영역은 웹 단위 (1 = 원본 100px). 페이지에서 보이는 그대로의 와이어프레임은 tools/wires.py"""
import _path
import pickle, sys
import numpy as np
from PIL import Image, ImageDraw


def draw(m, sgn=1, W=900, box=None):
    T = m.tri(); v = m.v * np.array([sgn, 1, sgn]); vis = np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]])[:, 2] > 0
    lo, hi = (v.min(0), v.max(0)) if box is None else (np.array([*box[:2], -99]), np.array([*box[2:], 99])); s = min((W - 20) / (hi[0] - lo[0]), (W - 20) / (hi[1] - lo[1])); X = (v[:, 0] - (lo[0] + hi[0]) / 2) * s + W / 2; Y = W / 2 - (v[:, 1] - (lo[1] + hi[1]) / 2) * s
    im = Image.new('RGB', (W * 2, W * 2), 'white'); D = ImageDraw.Draw(im); F = []; i = 0
    while i < len(T):
        if i + 1 < len(T) and T[i, 0] == T[i + 1, 0] and T[i, 2] == T[i + 1, 1]: F.append(((*T[i], T[i + 1, 2]), vis[i] or vis[i + 1])); i += 2
        else: F.append((tuple(T[i]), vis[i])); i += 1
    for c, on in sorted(F, key=lambda f: v[list(f[0]), 2].mean()):
        if on: D.polygon([(X[a] * 2, Y[a] * 2) for a in c], fill='#eef1fb' if len(c) == 4 else '#ffd9d0', outline='#27325f')
    return im.resize((W, W), Image.LANCZOS)


if __name__ == '__main__':
    P = {p['id']: p for p in pickle.load(open(sys.argv[1], 'rb'))}; m = P[sys.argv[2]]['meshes'][0]; box = [float(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else None
    W = Image.new('RGB', (1810, 900), '#888'); W.paste(draw(m, 1, box=box), (0, 0)); W.paste(draw(m, -1, box=box), (910, 0)); W.save(sys.argv[3]); print(sys.argv[3], W.size, f'{len(m.tri()):,}', '삼각형')
