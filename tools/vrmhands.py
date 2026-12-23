"""VRChat 판(VRM)의 손가락 뼈로 손동작 만들어 보기: python tools/vrmhands.py out.png"""
import _path
import sys
from vrmview import VRM
from shot import row
from PIL import Image
v = VRM(); F4 = ('Index', 'Middle', 'Ring', 'Little'); J = ('Proximal', 'Intermediate', 'Distal'); D = 3.14159 / 180
def hand(curl=(), open_=(), thumb=None):
    p = {}
    for side, s in (('left', 1), ('right', -1)):
        for f in F4:
            for j, a in zip(J, (83, 81, 81)): p[f'{side}{f}{j}'] = [0, 0, a * D * s] if f in curl else [0, dict(Index=-12, Middle=-3, Ring=5, Little=14)[f] * D * s * (j == 'Proximal'), -6 * D * s] if f in open_ else [0, 0, 0]
        T = {'fold': ([0, 24 * s, 20 * s], [0, 30 * s, 10 * s], [0, 40 * s, 0]), 'up': ([0, -14 * s, -8 * s], [0, -8 * s, 0], [0, -8 * s, 0])}.get(thumb, ([0, 0, 0],) * 3)
        for j, e in zip(('Metacarpal', 'Proximal', 'Distal'), T): p[f'{side}Thumb{j}'] = [x * D for x in e]
    return p
P = [('기본', hand()), ('주먹', hand(F4, thumb='fold')), ('펴기', hand(open_=F4, thumb='up')), ('가리키기', hand(F4[1:], F4[:1], 'fold')), ('브이', hand(F4[2:], F4[:2], 'fold')), ('락앤롤', hand(F4[1:3], ('Index', 'Little'), 'fold')), ('총', hand(F4[1:], F4[:1], 'up')), ('엄지', hand(F4, thumb='up'))]
R = []
for d in ([0, 1, .15], [.15, -.9, .5], [.35, .25, 1]):
    r = []
    for n, p in P: v.pose(**p); v.run(.05); r.append(v.shot(dir=d, center=[.418, .79, 0], height=.17, w=300, h=300))
    R.append(row(*r))
W = Image.new('RGB', (R[0].width, sum(i.height + 6 for i in R)), '#888'); y = 0
for i in R: W.paste(i, (0, y)); y += i.height + 6
W.save(sys.argv[1]); print(W.size, v.info); v.close()
