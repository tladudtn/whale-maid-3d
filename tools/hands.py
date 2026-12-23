"""손 모양 검사: 주먹, 펴기, 가리키기, 브이, 락앤롤, 총, 엄지. python tools/hands.py out.png [parts.pkl] [모양 이름들]   (VRChat 판의 뼈로는 tools/vrmhands.py)
각도는 유니티 사람 뼈의 손가락 범위(첫 마디 약 83도, 둘째·셋째 약 81도, 벌림 20/7.5/7.5/20도)를 끝까지 썼을 때"""
import _path
import pickle, sys
import numpy as np
import body, glb, mats, rig
from geo import *
from shot import Lab
from PIL import Image, ImageDraw

from handpose import HANDS, hand


def posed(m, K, R):
    M = rig.pose(K, R); r = m.copy(); r.v = rig.deform(m.v, m.bi, m.bw, M); r.nrm = rig.deform_n(normals(m) if m.nrm is None else m.nrm, m.bi, m.bw, M); r.tm, r.mats = m.tm, m.mats; return r


if __name__ == '__main__':
    P = {p['id']: p for p in pickle.load(open(sys.argv[2] if len(sys.argv) > 2 else 'build/parts.pkl', 'rb'))}; b = P['base']['meshes'][0]; K = rig.Skin()
    b.bi, b.bw = rig.top4(K.weights('base', b)); b.nrm = normals(b)
    x, y, d = rig.px(b.v); T = b.tri(); on = ((x[T] > 118) & (y[T] > 520) & (y[T] < 720)).all(1); b.tm = b.tm[on]; b.t = T[on]; b.q = np.zeros((0, 4), int)
    names = sys.argv[3:] or list(HANDS); W = Image.new('RGB', (300 * len(names), 300 * 4), '#888'); dr = ImageDraw.Draw(W); w, T_, f, n, z = body.hand_frame(); c = w + f * .17
    for i, nm in enumerate(names):
        q = posed(b, K, hand(nm)); q.ao = None; one = [dict(id='base', file='body', label='몸', cat='몸', meshes=[q], pivot=(0, 0, 0), head=False)]
        import bake; bake.bake_split(one, rays=40); open('build/fist.glb', 'wb').write(glb.export(one, mats.table(), 'x', quant=True)[0]); L = Lab('build/fist.glb')
        for j, d_ in enumerate((n, -n, z, f + n * .2)): W.paste(L.snap(dir=(d_ / np.linalg.norm(d_)).tolist(), center=c.tolist(), height=.78, w=296, h=296, persp=12, line=1.8), (i * 300 + 2, j * 300 + 2))
        L.close()
    W.save(sys.argv[1]); print(W.size, names)
