"""README 의 그림 두 장을 지금 모델로 다시 만듦: docs/views.jpg (네 방향), docs/wires.jpg (와이어프레임). python tools/readme.py  (1분 안팎)
그림 파일 속(JPEG 주석)에 판 번호와 파츠별 삼각형 수를 적어 둠. checks/docs.py 가 기준(checks/baseline/closed.txt)과 견주어 옛 모델의 그림이면 알려 줌
v5.6 을 처음 올렸을 때 글만 맞추고 그림은 v5.5 그대로 남아 있었음"""
import _path
import pickle
import numpy as np
from PIL import Image, ImageDraw
import credit, here
from look import Look, view
from pagecam import Page, board

P = {p['id']: p for p in pickle.load(open('build/parts.pkl', 'rb'))}; N = {k: sum(len(m.tri()) for m in p['meshes']) for k, p in P.items()}
NOTE = f'v{credit.VER} ' + ', '.join(f'{k} {n:,}' for k, n in N.items())


def save(rows, name):
    board(rows, f'build/{name}.png'); Image.open(f'build/{name}.png').convert('RGB').save(f'docs/{name}.jpg', quality=88, comment=NOTE.encode())


def wires():
    L = Page(); L.move('still'); L.step(40); L.wire(); ims = []; FACE = 'face eyeWhite iris lashes brows mouth'.split(); HAIR = 'bangC bangL bangR sideL sideR'.split(); front, back = (0, .05, 1), (0, .05, -1)

    def put(text, *a): im = L.shot(*a).resize((760, 760), Image.LANCZOS); ImageDraw.Draw(im).text((10, 6), text, font=here.font(24), fill='#b00020', stroke_width=3, stroke_fill='#ffffff'); ims.append(im)

    for ids, d in ((FACE, front), (['face'], back), (HAIR, front), (['hairBack'], back), (['dress', 'apron'], front), (['dress', 'apron'], back)):
        L.show(ids); v = np.concatenate([m.v for i in ids for m in P[i]['meshes']]); lo, hi = v.min(0), v.max(0); put('+'.join(P[i]['label'] for i in ids) + f'  {sum(N[i] for i in ids):,}', d, (lo + hi) / 2, max(hi[1] - lo[1], (hi[0] - lo[0]) * .95, (hi[2] - lo[2]) * .8) * 1.08)
    at = lambda b: np.array(L.pg.evaluate('(b) => { const r = debug.rig; return r.X[r.id[b]].toArray(); }', b))
    L.show(['base']); put(f'윗몸과 팔 앞 (몸 전체 {N["base"]:,})', front, (at('chest') + at('elbow.L')) / 2 + [-.2, .42, 0], 2.05)
    L.show(list(P)); put('왼손', (1, .1, .45), at('hand.L') * .45 + at('middle2.L') * .55, 1.2); L.close(); save([ims[:4], ims[4:]], 'wires')


if __name__ == '__main__':
    L = Look(); save([[L.shot(*view(s)) for s in ('앞', '비스듬', '옆', '뒤')]], 'views'); L.close(); wires(); print(NOTE)
