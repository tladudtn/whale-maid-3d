"""까다로운 휴대폰 드라이버 흉내: python checks/strict.py page.html out.png [names|tones|all]
names: 정점 속성과 유니폼의 이름이 같은 프로그램을 거부 / tones: 정점 색을 그림에서 읽는 셰이더를 거부 / none: 그대로"""
import _path
import here
import os, sys
from playwright.sync_api import sync_playwright
PATCH = """(() => { const M = %r, G = WebGL2RenderingContext.prototype, bad = new WeakSet(), src = new WeakMap(); window.refused = 0; let cur = null;
  const link = G.linkProgram, get = G.getProgramParameter, use = G.useProgram, log = G.getProgramInfoLog, ss = G.shaderSource; G.shaderSource = function (s, t) { src.set(s, t); return ss.call(this, s, t); };
  G.linkProgram = function (p) { link.call(this, p); let no = false;
    if (M === 'names') { const A = new Set(), n = get.call(this, p, this.ACTIVE_ATTRIBUTES); for (let i = 0; i < n; i++) A.add(this.getActiveAttrib(p, i).name); const m = get.call(this, p, this.ACTIVE_UNIFORMS); for (let i = 0; i < m; i++) if (A.has(this.getActiveUniform(p, i).name)) no = true; }
    if (M === 'tones') no = (this.getAttachedShaders(p) || []).some((s) => /define TONE/.test(src.get(s) || ''));
    if (no) { bad.add(p); window.refused++; } };
  G.getProgramParameter = function (p, k) { return k === this.LINK_STATUS && bad.has(p) ? false : get.call(this, p, k); };
  G.getProgramInfoLog = function (p) { return bad.has(p) ? 'emulated driver error: program refused' : log.call(this, p); };
  G.useProgram = function (p) { cur = p; return use.call(this, p); };
  for (const k of ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced', 'drawRangeElements']) { const f = G[k]; G[k] = function (...a) { if (cur && bad.has(cur)) return; return f.apply(this, a); }; } })();"""


def run(page, out, mode, turn=-.62, views=()):
    with sync_playwright() as p:
        b = here.launch(p)
        cx = b.new_context(viewport={'width': 412, 'height': 800}, device_scale_factor=2.8, is_mobile=True, has_touch=True, color_scheme='dark'); cx.add_init_script(PATCH % mode)
        pg = cx.new_page(); L = []; pg.on('pageerror', lambda e: L.append('pageerror ' + str(e)[:200])); pg.on('console', lambda m: L.append(m.text[:160]) if m.type == 'error' else None)
        pg.goto('file://' + os.path.abspath(page)); pg.wait_for_function('window.ready', timeout=120000); pg.evaluate('debug.stop()')
        step = """k => { const r = debug.renderer, f = r.render; r.render = () => {}; for (let i = 0; i < k; i++) debug.frame((window.__t = (window.__t || 1e6) + 50)); r.render = f; debug.frame((window.__t += 50)); }"""
        pg.evaluate(step, 40); pg.screenshot(path=out.replace('.png', '_a.png'), timeout=120000)
        pg.evaluate("""(a) => { const t = debug.controls.target, d = debug.camera.position.clone().sub(t), r = Math.hypot(d.x, d.z); debug.camera.position.set(t.x + r * Math.sin(a), t.y + d.y, t.z + r * Math.cos(a)); debug.controls.update(); }""", turn)
        pg.evaluate(step, 1); pg.screenshot(path=out, timeout=120000)
        note = pg.evaluate("(document.getElementById('note') && !document.getElementById('note').hidden) ? document.getElementById('note').textContent : ''"); n = pg.evaluate('window.refused')
        b.close(); return n, note, L


if __name__ == '__main__':
    n, note, L = run(sys.argv[1], sys.argv[2], sys.argv[3]); print('거부된 프로그램', n, '| 안내문:', note or '없음', '|', '; '.join(dict.fromkeys(L))[:400] or '오류 없음')
