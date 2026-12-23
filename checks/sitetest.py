"""나눈 페이지(out/site)를 게시 환경처럼 열어 단일 파일 페이지와 비교. python checks/sitetest.py [opaque]
서버가 보안 규칙(CSP)을 붙이고, sandbox 틀(iframe) 안에서 연다. opaque: allow-same-origin 도 없는 가장 엄한 경우"""
import _path
import here
import sys, io, os, http.server, threading, functools
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
HARD = 'opaque' in sys.argv
CSP = "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; font-src 'self' data:"
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory='out/site', **k)
    def do_GET(self):
        if self.path == '/frame': b = f'<!DOCTYPE html><style>html,body,iframe{{margin:0;width:100%;height:100%;border:0;display:block}}</style><iframe name="art" src="/index.html" sandbox="allow-scripts{"" if HARD else " allow-same-origin"}"></iframe>'.encode(); self.send_response(200); self.send_header('Content-Type', 'text/html'); self.end_headers(); self.wfile.write(b); return
        super().do_GET()
    def end_headers(self):
        if self.path != '/frame':
            self.send_header('Content-Security-Policy', CSP if not HARD else CSP.replace("'self'", f'http://127.0.0.1:{PORT}'))
            if HARD: self.send_header('Access-Control-Allow-Origin', '*')
        super().end_headers()
    def log_message(self, *a): pass
s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); PORT = s.server_port; threading.Thread(target=s.serve_forever, daemon=True).start()
STEP = "(k) => { const D = debug, f = D.renderer.render; D.renderer.render = () => {}; for (let i = 0; i < k; i++) D.frame((window.__t = (window.__t || 1e6) + 50)); D.renderer.render = f; D.frame((window.__t += 50)); }"
ACTS = [('처음', "() => { document.getElementById('move').value = 'still'; }"), ('앞치마 끔', "() => document.querySelector('[data-part=apron]').click()"), ('맨발', "() => { document.getElementById('allOn').click(); document.getElementById('barefoot').click(); document.querySelector('[data-view=foot]').click(); }"),
        ('얼굴', "() => { document.getElementById('allOn').click(); document.getElementById('face').value = 'happy'; document.querySelector('[data-view=face]').click(); }"),
        ('춤', "() => { document.getElementById('face').value = 'auto'; document.getElementById('move').value = 'dance'; document.getElementById('hands').value = 'victory'; document.querySelector('[data-view=three]').click(); }"),
        ('분해', "() => document.getElementById('explode').click()"), ('삼면도', "() => { document.getElementById('explode').click(); document.getElementById('sheet').click(); }")]
def run(pg, frame):
    for _ in range(1800):                                      # wait_for_function 은 eval 을 써서 보안 규칙에 막힘
        if frame.evaluate('() => !!window.ready'): break
        pg.wait_for_timeout(100)
    else: raise SystemExit('열리지 않음: ' + frame.evaluate("() => document.getElementById('loading')?.textContent || ''") + ' ' + ' | '.join(logs))
    frame.evaluate('() => debug.stop()'); r = []
    for _, js in ACTS:
        frame.evaluate(js); frame.evaluate(STEP, 90); pg.wait_for_timeout(400); r.append(np.asarray(Image.open(io.BytesIO(pg.screenshot())).convert('RGB')).astype(int))
    return r
with sync_playwright() as p:
    b = here.launch(p); logs = []; res = []
    for url in (None, 'file://' + os.path.abspath('out/model.html')):
        pg = b.new_page(viewport={'width': 1000, 'height': 760}); pg.on('pageerror', lambda e: logs.append(f'pageerror {e}')); pg.on('console', lambda m: logs.append(m.text) if m.type == 'error' else None)
        pg.on('requestfailed', lambda q: logs.append('실패 ' + q.url)); outside = []; pg.on('request', lambda q: outside.append(q.url) if not q.url.startswith((f'http://127.0.0.1:{PORT}', 'file:', 'blob:', 'data:')) else None)
        pg.goto(url or f'http://127.0.0.1:{PORT}/frame'); f = pg.main_frame
        if not url:
            for _ in range(100):
                f = pg.frame('art')
                if f: break
                pg.wait_for_timeout(50)
        res.append(run(pg, f)); print('외부 접속', outside or '없음'); pg.close()
    b.close()
for (n, _), a, c in zip(ACTS, *res): d = np.abs(a - c).max(2); print(f'{n:8s} 다른 픽셀 {np.count_nonzero(d > 2)} / {d.size}, 가장 큰 차이 {d.max()}')
print('\n'.join(l for l in logs if 'favicon' not in l) or '오류 없음')
Image.fromarray(np.concatenate([np.concatenate(res[0][:4], 1), np.concatenate(res[0][4:] + [res[0][0] * 0 + 255], 1)], 0).astype(np.uint8)).save('build/site.png')
