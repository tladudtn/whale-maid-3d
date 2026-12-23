"""three.js 의 MMD 로더 + 물리로 PMX 를 띄워 찍음"""
import here
import base64, functools, http.server, io, os, threading, urllib.parse
from PIL import Image
from playwright.sync_api import sync_playwright


def serve(root, **mount):
    """root 폴더를 보여 주는 서버. mount: {'pmx': 'build/pmx'} 이면 /pmx/... 가 그 폴더의 파일"""
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
        def translate_path(self, path):
            q = urllib.parse.unquote(path.split('?')[0]).lstrip('/')
            for a, b in mount.items():
                if q == a or q.startswith(a + '/'): return os.path.abspath(b + q[len(a):])
            return super().translate_path(path)
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=root)); threading.Thread(target=s.serve_forever, daemon=True).start(); return s


class MMD:
    def __init__(self, vmd=None, physics=True, patch=None, pmx='build/pmx'):
        self.s = serve('build/mmdjs', pmx=pmx)
        self.p = sync_playwright().start()
        self.b = here.launch(self.p)
        self.pg = self.b.new_page(); self.logs = []
        self.pg.on('console', lambda m: self.logs.append(m.text) if m.type in ('error', 'warning') else None); self.pg.on('pageerror', lambda e: self.logs.append('pageerror ' + str(e)))
        self.pg.goto(f'http://127.0.0.1:{self.s.server_port}/index.html'); self.pg.wait_for_function('window.ready', timeout=60000)
        self.pg.set_default_timeout(240000)
        self.info = self.boot(vmd, physics, patch)
    def boot(self, vmd=None, physics=True, patch=None): return self.pg.evaluate('([v, p, q]) => window.boot(v, p, q)', [vmd, physics, patch])
    def step(self, sec, dt=1 / 30): return self.pg.evaluate('([s, d]) => window.step(s, d)', [sec, dt])
    def shot(self, **o): return Image.open(io.BytesIO(base64.b64decode(self.pg.evaluate('o => window.shot(o)', o).split(',')[1]))).convert('RGB')
    def where(self, *n): return self.pg.evaluate('n => window.where(n)', list(n))
    def close(self):
        L = [x for x in dict.fromkeys(self.logs) if 'ReadPixels' not in x]
        if L: print('LOG', '\n'.join(L[:8]))
        self.b.close(); self.p.stop(); self.s.shutdown()
