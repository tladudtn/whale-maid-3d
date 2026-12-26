"""three-vrm 으로 VRM 을 띄워 찍음"""
import here
import mmdview
import numpy as np

CLIPS = (('stand', 90), ('twist', 240), ('legs', 240), ('bow', 240), ('back', 240), ('spin', 270), ('walk', 200), ('sit', 180))      # 시험 동작과 길이(1/60초). 자세는 web/preview/vrm.js 의 act


def real(names):
    """함께 든 동작(build/tracks.pkl)을 시험 페이지에 넘길 꼴로. 손가락은 뺌"""
    import pickle
    import human
    T = pickle.load(open('build/tracks.pkl', 'rb'))['tracks']; out = {}
    for n in names:
        c = T[n]; k = [i for i, b in enumerate(c['bones']) if b in human.HUMAN and not b.startswith(('eye', 'thumb', 'index', 'middle', 'ring', 'little'))]; nm = [human.HUMAN[c['bones'][i]] for i in k]
        out[n] = dict(fps=c['fps'], n=c['n'], loop=n in ('walk', 'run'), bones=[x[0].lower() + x[1:] for x in nm], q=np.asarray(c['q'])[:, k].round(5).tolist(), shift=(np.asarray(c['shift']) * human.KV).round(5).tolist())
    return out


def moves(K, vrm='build/whale_maid.vrm', clips=CLIPS, every=3):
    """시험 동작마다 (이름, [뼈마다 4x4 (기본 자세 -> 지금, 모델 좌표)], 장면 간격 초). 뼈 번호는 원래 뼈대(rig.Skin)의 것이고, 줄인 뼈대에 없는 뼈는 무게도 없으므로 그대로 둠"""
    import human
    D = np.diag([-1.0, 1, -1]); name = [human.bone_name(b.name) for b in K.bones]; b = VRM(vrm); out = []; b.pg.evaluate('r => { window.real = r; }', real([c for c, _ in clips if c in ('run', 'flip', 'dance', 'turn', 'curtsy')]))      # VRM 0.x 파일은 -Z 를 봄
    for clip, n in clips:
        F = []
        for r in b.pg.evaluate('([c, n, k]) => window.motion(c, n, k)', [clip, n, every]):
            M = np.tile(np.eye(4), (len(name), 1, 1))
            for i, q in enumerate(name):
                if q in r: m = np.array(r[q]).reshape(4, 4).T; M[i][:3, :3] = D @ m[:3, :3] @ D; M[i][:3, 3] = D @ m[:3, 3] / human.KV
            F.append(M)
        out.append((clip, F, every / 60))
    b.close(); return out


class VRM(mmdview.MMD):
    def __init__(self, vrm='build/whale_maid.vrm'):
        from playwright.sync_api import sync_playwright
        here.preview(); self.s = mmdview.serve('build/vrmjs', **{'whale_maid.vrm': vrm})
        self.p = sync_playwright().start()
        self.b = here.launch(self.p)
        self.pg = self.b.new_page(); self.logs = []
        self.pg.on('console', lambda m: self.logs.append(m.text) if m.type in ('error', 'warning') else None); self.pg.on('pageerror', lambda e: self.logs.append('pageerror ' + str(e)))
        self.pg.goto(f'http://127.0.0.1:{self.s.server_port}/index.html'); self.pg.wait_for_function('window.ready', timeout=60000); self.pg.set_default_timeout(240000)
        self.info = self.pg.evaluate('() => window.boot()')
    def pose(self, **p): self.pg.evaluate('p => window.pose(p)', p)
    def face(self, **f): self.pg.evaluate('f => window.face(f)', f)
    def run(self, sec): self.pg.evaluate('s => window.step(s)', sec)
    def look(self, y, p): self.pg.evaluate('([y, p]) => window.look(y, p)', [y, p])
