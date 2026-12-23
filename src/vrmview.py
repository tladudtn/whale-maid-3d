"""three-vrm 으로 VRM 을 띄워 찍음"""
import here
import mmdview
class VRM(mmdview.MMD):
    def __init__(self, vrm='build/whale_maid.vrm'):
        from playwright.sync_api import sync_playwright
        self.s = mmdview.serve('build/vrmjs', **{'whale_maid.vrm': vrm})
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
