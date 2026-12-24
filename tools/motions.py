"""움직임 확인: 동작마다 몇 순간을 찍어 한 장으로. python tools/motions.py out.png [동작:초,초,초:방향 ...] [--height=6.4]
--height: 화면에 담을 높이 (안 적으면 온몸 10.8, 작을수록 가까이)
예: python tools/motions.py build/m.png 'walk:1,1.5,2:0,.05,-1' 'turn:1,2,2.5:.7,.15,-.75'"""
import _path
import sys
from PIL import Image
from pagecam import Page, board

SHOTS = ['walk:1,1.5,2:0,.05,-1', 'run:1,1.27,1.53:.7,.15,-.75', 'turn:1,2,2.5:0,.15,-1', 'dance:2,4,6.67:.35,.1,-1', 'flip:.6,1,1.4:1,.1,-.3', 'curtsy:.67,1.33,2:.7,.15,-.75']
if __name__ == '__main__':
    H = next((float(x[9:]) for x in sys.argv if x.startswith('--height=')), 10.8); A = [x for x in sys.argv[2:] if not x.startswith('--')]; L = Page(w=1000, h=760); R = []
    for s in A or SHOTS:
        m, t, d = s.split(':'); L.move(m); at = 0; R.append([])
        for x in map(float, t.split(',')):
            n = round(x * 30); L.step(n - at); at = n; c = L.chest(); im = L.shot(tuple(map(float, d.split(','))), (c[0], c[1] + .1, c[2] - .2), H, .9); R[-1].append(im.resize((im.width * 2 // 3, im.height * 2 // 3), Image.LANCZOS))
    L.close(); board(R if A else [a + b for a, b in zip(R[::2], R[1::2])], sys.argv[1])
