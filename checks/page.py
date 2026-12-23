"""완성 페이지를 실제로 열어 버튼을 눌러가며 확인"""
import _path
import here
import os, sys
from playwright.sync_api import sync_playwright
f = sys.argv[1] if len(sys.argv) > 1 else 'out/model.html'
with sync_playwright() as p:
    b = here.launch(p)
    pg = b.new_page(viewport={'width': 1400, 'height': 1050})
    logs = []
    pg.on('console', lambda m: logs.append(m.text) if m.type in ('error', 'warning') and 'GPU stall' not in m.text else None)
    pg.on('pageerror', lambda e: logs.append(f'pageerror: {e}'))
    pg.goto('file://' + os.path.abspath(f)); pg.wait_for_function('window.ready', timeout=120000)
    pg.evaluate('debug.stop()')
    def snap(n, k=1):
        # 전환 애니메이션은 그리지 않고 시계만 돌림
        pg.evaluate("""k => { const r = debug.renderer, f = r.render; r.render = () => {}; for (let i = 0; i < k; i++) debug.frame((window.__t = (window.__t || 1e6) + 50)); r.render = f; debug.frame((window.__t += 50)); }""", k)
        pg.locator('#stage').screenshot(path=f'build/p_{n}.png', timeout=120000)
    snap('three', 40)
    pg.click('#sheet'); snap('sheet', 5); pg.click('#sheet')
    for m, k in (('wave', 40), ('walk', 45), ('dance', 100), ('curtsy', 48)):
        pg.select_option('#move', m); snap('mv_' + m, k)
    pg.select_option('#move', 'dance'); snap('mv_spin', 142)
    pg.select_option('#move', 'still')
    for v in ('front', 'side', 'back'): pg.click(f'[data-view={v}]'); snap(v, 40)
    pg.select_option('#move', 'idle'); pg.click('[data-view=face]'); snap('face', 40)
    for e in ('smile', 'happy', 'wink', 'surprise', 'angry', 'sad', 'cry', 'sleepy', 'cat', 'blink'): pg.select_option('#face', e); snap('ex_' + e, 30)
    pg.select_option('#face', 'auto'); pg.click('[data-view=hand]'); snap('hand', 40)
    pg.click('#explode'); snap('explode', 90)
    pg.click('#explode'); pg.click('#parts'); pg.click('#bodyOnly'); snap('body', 80); pg.click('#noAcc'); snap('noacc', 5); pg.click('#allOn'); pg.click('#parts')
    pg.evaluate("document.getElementById('head').value = 120; document.getElementById('head').dispatchEvent(new Event('input'))"); snap('bighead', 10)
    pg.evaluate("document.getElementById('head').value = 100; document.getElementById('head').dispatchEvent(new Event('input'))"); pg.check('#wire'); pg.click('[data-view=three]'); snap('wire', 40)
    clash = pg.evaluate('''() => { const gl = debug.renderer.getContext(); return debug.renderer.info.programs.flatMap((p) => { const g = p.program, A = new Set(); for (let i = 0; i < gl.getProgramParameter(g, gl.ACTIVE_ATTRIBUTES); i++) A.add(gl.getActiveAttrib(g, i).name); const r = []; for (let i = 0; i < gl.getProgramParameter(g, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(g, i).name; if (A.has(n)) r.push(p.name + ':' + n); } return r; }); }''')
    print('셰이더 이름 겹침:', clash or '없음', '| 빈 재질:', pg.evaluate('debug.drawn.bad.length'))
    print('\n'.join(logs[:10]) or '오류 없음'); b.close()
