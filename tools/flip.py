"""백덤블링·달리기처럼 빠른 동작의 옷 물리를 그림으로. 몸(base)은 끄고 다리(주황)와 몸통·팔(회색)을 캡슐로 대신 그림. python tools/flip.py out.png [web|mmd] [비교할 판의 이름] [동작:초,초,초 ...] [--dir=side,back] [--height=5.6] [--per=8] [--wire]
이름: ./make.sh keep 으로 남긴 판. 있으면 그 판을 윗줄에 놓음. --dir: side(왼쪽에서) side2 back front. 뒷머리와 옆머리는 가려서 뺌
예: python tools/flip.py build/f.png web 이전 flip:.6,.8,1,1.2,1.4,1.5,1.6,1.8        장면마다의 숫자는 checks/skirt.py -v"""
import _path
import base64, io, pickle, sys
from PIL import Image, ImageDraw
import here

DIR = dict(side=(1, .06, 0), side2=(-1, .06, 0), back=(-.3, .08, -1), front=(.3, .08, 1))
LIMB = (('leg', 'knee', .41, .40, 1), ('knee', 'foot', .36, .28, 1), ('arm', 'elbow', .2, .18, 0), ('elbow', 'hand', .18, .14, 0))      # 이음 두 곳, 양 끝의 굵기, 다리인지
CAPS = [(a + s, b + s, p, q, c) for a, b, p, q, c in LIMB for s in ('.L', '.R')] + [('hips', 'spine', .62, .5, 0), ('spine', 'chest', .5, .5, 0)]
# 캡슐을 만들고 관절 자리에 맞추는 코드. 두 화면이 같이 씀: T = three.js, at(i, 끝) = 관절 자리, k = 배율
JS = """(T, S, L, k, at) => { const sun = (c) => new T.ShaderMaterial({ uniforms: { c: { value: new T.Color(c) } }, vertexShader: 'varying vec3 n; void main(){ n = normalize(normalMatrix * normal); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: 'uniform vec3 c; varying vec3 n; void main(){ gl_FragColor = vec4(c * (.66 + .34 * max(0., n.y * .6 + n.z * .6)), 1.); }' });
  const M = L.map(([a, b, p, q, leg]) => { const m = sun(leg ? '#e8a23c' : '#9aa0a8'), g = [new T.CylinderGeometry(q * k, p * k, 1, 24, 1, true), new T.SphereGeometry(p * k, 24, 16), new T.SphereGeometry(q * k, 24, 16)].map((x) => new T.Mesh(x, m)); S.add(...g); return g; });
  window.dummy = () => L.forEach((_, i) => { const A = at(i, 0), B = at(i, 1), d = B.clone().sub(A), l = d.length(), [c, s, e] = M[i]; c.position.copy(A).addScaledVector(d, .5); c.scale.set(1, l, 1); c.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), d.normalize()); s.position.copy(A); e.position.copy(B); }); }"""


def label(im, t, size): im = im.resize((size, size), Image.LANCZOS); ImageDraw.Draw(im).text((8, 4), t, font=here.font(size // 18), fill='#b00020'); return im


def web(root, shots, dirs, h, wire, size=440):
    from pagecam import Page
    P = Page(root + '/out/model.html', w=620, h=620); L = [list(c) for c in CAPS]; P.pg.evaluate('(L) => { const D = debug, r = D.rig; (' + JS + ')(D.THREE, D.model.root.parent, L, 1, (i, e) => r.X[r.id[L[i][e]]]); }', L)
    P.show([i for i in P.pg.evaluate('() => Object.keys(debug.checks)') if i not in ('base', 'hairBack', 'sideL', 'sideR')]); out = []
    if wire: P.wire()
    for m, ts in shots:
        P.move('still'); P.step(30); P.move(m); at = 0
        for t in ts:
            n = round(t * 30); P.step(n - at); at = n; c = P.pg.evaluate('() => { window.dummy(); return debug.rig.X[debug.rig.id.hips].toArray(); }'); out.append([label(P.shot(DIR[d], c, h), f'{m} {t:g}초', size) for d in dirs])
    P.close(); return out


def mmd(root, shots, dirs, h, wire, size=440):
    import pmx
    from mmdview import MMD
    info = pickle.load(open('build/pmx_info.pkl', 'rb')); name = {b['src']: b['name'] for b in info['bones'] if b['src']}; L = [[name[a], name[b], p, q, c] for a, b, p, q, c in CAPS]; at = dict(pickle.load(open('build/vmd_info.pkl', 'rb'))['at']); B = MMD('/pmx/all.vmd', True, pmx=root + '/build/pmx')
    B.pg.evaluate('([L, k]) => { const f = (n) => window.mesh.skeleton.bones.find((b) => b.name === n), J = L.map((l) => [f(l[0]), f(l[1])]), T = window.THREE; (' + JS + ')(T, window.scene, L, k, (i, e) => { const v = new T.Vector3(); J[i][e].getWorldPosition(v); return v; }); }', [L, pmx.KM])
    B.pg.evaluate("() => { const h = window.hullOf(); window.mesh.material.forEach((x, i) => { if (/ワンピ|エプロン|スカート|リボン|尻尾|靴/.test(x.name)) return; x.visible = false; h.material[i].visible = false; }); }"); out, now = [], 0
    for m, ts in sorted(shots, key=lambda s: at[s[0]]):      # 이어 붙인 동작을 앞에서부터 넘기므로 순서대로
        for t in ts:
            k = at[m] + round(t * 30); B.pg.evaluate('(n) => { for (let i = 0; i < n; i++) window.helper.update(1 / 30); }', k - now); now = k; c = B.pg.evaluate("(n) => { window.mesh.updateMatrixWorld(true); window.dummy(); const v = new window.THREE.Vector3(); window.mesh.skeleton.bones.find((b) => b.name === n).getWorldPosition(v); return v.toArray(); }", name['hips'])
            out.append([label(B.shot(dir=list(DIR[d]), center=c, height=h * pmx.KM, w=size, h=size), f'{m} {t:g}초', size) for d in dirs])
    B.close(); return out


if __name__ == '__main__':
    from pagecam import board
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; o = dict((x[2:].split('=', 1) + [''])[:2] for x in sys.argv[1:] if x.startswith('--')); kind = 'mmd' if 'mmd' in a[1:] else 'web'; old = [x for x in a[1:] if ':' not in x and x not in ('web', 'mmd')]
    S = [(m, [float(t) for t in ts.split(',')]) for m, ts in (x.split(':') for x in a[1:] if ':' in x)] or [('flip', [.6, .8, 1, 1.2, 1.4, 1.5, 1.6, 1.8])]; dirs = o.get('dir', 'side').split(','); per = int(o.get('per', 8)); rows = []
    R = [dict(web=web, mmd=mmd)[kind](r, S, dirs, float(o.get('height', 5.6)), 'wire' in o) for r in [f'build/keep/{k}' for k in old] + ['.']]
    for i in range(0, len(R[0]), per): rows += [[c[j] for c in r[i:i + per]] for r in R for j in range(len(dirs))]
    board(rows, a[0])
