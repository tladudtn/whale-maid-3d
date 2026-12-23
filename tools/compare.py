"""전/후 비교: 남겨 둔 판과 지금 판을 같은 각도로 찍어 위아래로 놓고, 맨 아래 줄에 다른 화소를 빨갛게. python tools/compare.py 이름 out.png [web|mmd|vrm] [방향;가운데;높이 ...]
이름: ./make.sh keep 이름 으로 남긴 판. 숫자는 캐릭터가 차지한 화소 가운데 눈에 띄게 달라진 비율"""
import _path
import sys
import numpy as np
from PIL import Image
from look import Look, NAMES, view
from pagecam import board

if __name__ == '__main__':
    old, out = sys.argv[1:3]; kind = sys.argv[3] if len(sys.argv) > 3 else 'web'; V = sys.argv[4:] or list(NAMES); R = []
    for keep in (old, ''): L = Look(kind, keep); R.append([L.shot(*view(s), size=640) for s in V]); L.close()
    D = []
    for s, a, b in zip(V, *R):
        a, b = np.asarray(a).astype(int), np.asarray(b).astype(int); d = np.abs(a - b).max(-1); fg = max((765 - a.sum(-1) > 40).sum(), 1); print(f'{s:10s} 다른 화소 {(d > 12).sum() / fg * 100:6.2f}%  크게 다른 화소 {(d > 48).sum() / fg * 100:6.2f}%')
        h = np.full((*d.shape, 3), 255, np.uint8); h[..., 1] = h[..., 2] = 255 - np.clip(d * 3, 0, 255); D.append(Image.fromarray(h))
    small = lambda r: [i.resize((420, 420), Image.LANCZOS) for i in r]; board([small(R[0]), small(R[1]), small(D)], out)
