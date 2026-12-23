"""휴대폰 크기 + 다크 모드 + 외부 접근 차단(CSP) 상태에서 확인"""
import _path
import here
import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = here.launch(p)
    cx = b.new_context(viewport={'width': 390, 'height': 780}, device_scale_factor=2, is_mobile=True, has_touch=True, color_scheme='dark')
    pg = cx.new_page(); logs = []
    pg.on('console', lambda m: logs.append(m.text) if m.type in ('error', 'warning') and 'GPU stall' not in m.text else None)
    pg.on('pageerror', lambda e: logs.append(f'pageerror: {e}'))
    pg.goto('file://' + os.path.abspath('out/model-csp.html')); pg.wait_for_function('window.ready', timeout=120000)
    pg.evaluate('debug.stop()')
    step = """k => { const r = debug.renderer, f = r.render; r.render = () => {}; for (let i = 0; i < k; i++) debug.frame((window.__t = (window.__t || 1e6) + 50)); r.render = f; debug.frame((window.__t += 50)); }"""
    def snap(n, k=1): pg.evaluate(step, k); pg.screenshot(path=f'build/m_{n}.png', timeout=120000)
    snap('a', 60)
    pg.tap('[data-view=face]'); pg.select_option('#face', 'happy'); snap('b', 40)
    pg.tap('#parts'); pg.tap('#noAcc'); snap('c', 40)
    w = pg.evaluate('[document.documentElement.scrollWidth, innerWidth]')
    print('가로 넘침', w, '|', '\n'.join(logs[:6]) or '오류 없음'); b.close()
