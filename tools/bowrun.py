"""움직이는 동안과 멈춘 뒤의 허리 리본 (뒷머리 숨김, 몸통의 뒤에서). python tools/bowrun.py out.png [비교할 판의 이름] [동작:초,초,초 ...] [--height=1.9] [--dir=.25,.25,-1] [--wire | --plain]
이름: ./make.sh keep 으로 남긴 판. 있으면 그 판을 윗줄에 놓음. 동작 뒤의 시간은 그 동작을 시작한 뒤, still 은 바로 앞 동작을 멈춘 뒤 (멈춤의 관성을 봄)
예: python tools/bowrun.py build/r.png v5.1 run:1.17,1.33,1.5 still:.1,.4   안 적으면 이대로.  백덤블링(flip)은 치마가 뒤집히는 1~1.9초를 찍지 말 것 (숫자는 checks/pierce_ribbon.py)"""
import _path
import sys
from PIL import Image, ImageDraw
import here
from pagecam import Page, board

SHOTS = ['still:1', 'run:1.17,1.33,1.5', 'still:.1,.2,.5']


def film(page, shots, d, h, wire, size=520):
    """한 판을 찍음 -> 그림들"""
    L = Page(page, w=1000, h=760); L.show([k for k in L.pg.evaluate('() => Object.keys(debug.checks)') if k != 'hairBack']); out = []
    if wire: L.wire()
    for s in shots:
        m, t = s.split(':'); L.move(m); at = 0
        for x in map(float, t.split(',')):
            n = round(x * 30); L.step(n - at); at = n
            c, e = L.pg.evaluate("(d) => { const r = debug.rig, i = r.id['spine'], f = (a) => r.X[i].clone().set(...a).applyQuaternion(r.W[i]); return [f([0, 0.42, -0.95]).add(r.X[i]).toArray(), f(d).toArray()]; }", d)      # 매듭 조금 아래, 몸통에서 본 방향
            im = L.shot(e, c, h, 1.0).resize((size, size), Image.LANCZOS); ImageDraw.Draw(im).text((8, 4), f'{m} {x:g}', font=here.font(20), fill='#b00020'); out.append(im)
    L.close(); return out


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; o = dict((x[2:].split('=', 1) + [''])[:2] for x in sys.argv[1:] if x.startswith('--')); old = [x for x in a[1:] if ':' not in x]; S = [x for x in a[1:] if ':' in x] or SHOTS
    d, h = list(map(float, o.get('dir', '.25,.25,-1').split(','))), float(o.get('height', 1.9)); W = [w for w in (False, True) if not (w and 'plain' in o) and not (not w and 'wire' in o)]
    board([film(p, S, d, h, w) for w in W for p in [f'build/keep/{k}/out/model.html' for k in old] + ['out/model.html']], a[0])
