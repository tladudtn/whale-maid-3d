"""움직임 확인: 동작마다 몇 순간을 찍어 한 장으로. python tools/motions.py out.png [동작:초,초,초:방향 ...]
예: python tools/motions.py build/m.png 'walk:1,1.5,2:0,.05,-1' 'turn:1,2,2.5:.7,.15,-.75'"""
import _path
import sys
from PIL import Image
from pagecam import Page, board

SHOTS = ['walk:1,1.5,2:0,.05,-1', 'run:1,1.27,1.53:.7,.15,-.75', 'turn:1,2,2.5:0,.15,-1', 'dance:2,4,6.67:.35,.1,-1', 'flip:.6,1,1.4:1,.1,-.3', 'curtsy:.67,1.33,2:.7,.15,-.75']
if __name__ == '__main__':
    L = Page(w=1000, h=760); R = []
    for s in sys.argv[2:] or SHOTS:
        m, t, d = s.split(':'); L.move(m); at = 0; R.append([])
        for x in map(float, t.split(',')):
            n = round(x * 30); L.step(n - at); at = n; c = L.chest(); im = L.shot(tuple(map(float, d.split(','))), (c[0], c[1] + .1, c[2] - .2), 6.4, .9); R[-1].append(im.resize((im.width * 2 // 3, im.height * 2 // 3), Image.LANCZOS))
    L.close(); board(R if len(sys.argv) > 2 else [a + b for a, b in zip(R[::2], R[1::2])], sys.argv[1])
