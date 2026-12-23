"""와이어프레임 사진 (웹 페이지 그대로). python tools/wires.py out.png [파츠...] [--page=out/model.html]
파츠: hairBack, face 처럼 하나, 또는 sideL+sideR 처럼 묶음. 뒤에 @방향을 붙이면 그쪽에서만: headdress@0,1,.35   안 적으면 모두"""
import _path
import here
import pickle, sys
import numpy as np
from PIL import Image, ImageDraw
from pagecam import Page, board

if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; o = dict(x[2:].split('=', 1) for x in sys.argv[1:] if x.startswith('--')); P = {p['id']: p for p in pickle.load(open('build/parts.pkl', 'rb'))}
    L = Page(o.get('page', 'out/model.html')); L.move('still'); L.step(40); L.wire(); ims = []
    for g in a[1:] or list(P):
        g, _, d = g.partition('@'); g = g.split('+'); L.show(g); v = np.concatenate([m.v for i in g for m in P[i]['meshes']]); lo, hi = v.min(0), v.max(0); n = sum(len(m.tri()) for i in g for m in P[i]['meshes'])
        for q in [tuple(map(float, d.split(',')))] if d else [(0, .05, 1), (0, .05, -1)]:
            im = L.shot(q, (lo + hi) / 2, max(hi[1] - lo[1], (hi[0] - lo[0]) * .95, (hi[2] - lo[2]) * .8) * 1.08).resize((760, 760), Image.LANCZOS)
            ImageDraw.Draw(im).text((10, 6), '+'.join(P[i]['label'] for i in g) + f'  {n:,}', font=here.font(24), fill='#b00020'); ims.append(im)
    L.close(); board([ims[i:i + 4] for i in range(0, len(ims), 4)], a[0])
