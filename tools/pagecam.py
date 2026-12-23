"""뷰어 페이지를 열어 시계를 직접 넘기며 찍는 도구 (wires.py, motions.py 가 씀)"""
import _path
import here
import io, os
from PIL import Image
from playwright.sync_api import sync_playwright


class Page:
    def __init__(self, page='out/model.html', w=1300, h=1000):
        self.p = sync_playwright().start(); self.b = here.launch(self.p); self.pg = self.b.new_page(viewport={'width': w, 'height': h}); self.pg.on('pageerror', lambda e: print('pageerror', e))
        self.pg.goto('file://' + os.path.abspath(page)); self.pg.wait_for_function('window.ready', timeout=240000); self.pg.evaluate('debug.stop()')

    def move(self, m):
        """동작 고르기: still idle walk run turn wave dance curtsy flip"""
        self.pg.evaluate("(m) => { const s = document.getElementById('move'); s.value = m; s.dispatchEvent(new Event('change')); }", m)

    def step(self, n):
        """1/30초씩 n 번 넘김 (그리지 않으므로 빠름)"""
        self.pg.evaluate("(n) => { const D = debug, f = D.renderer.render; D.renderer.render = () => {}; for (let i = 0; i < n; i++) D.frame((window.__t = (window.__t || 1e6) + 1000 / 30)); D.renderer.render = f; }", n)

    def wire(self): self.pg.evaluate("() => document.getElementById('wire').click()"); self.step(3)

    def show(self, ids):
        """이 파츠들만 보이게"""
        self.pg.evaluate("(o) => { for (const k in debug.checks) debug.checks[k].checked = o.includes(k); debug.applyParts(); }", list(ids)); self.step(2)

    def chest(self): return self.pg.evaluate("() => { const r = debug.rig, v = r.X[r.id['chest']] || r.X[r.id['spine']]; return [v.x, v.y, v.z]; }")

    def shot(self, dir, center, height, wide=1.0):
        """화면 가운데를 세로 높이의 wide 배 너비로 잘라 냄"""
        self.pg.evaluate("""([c, d, h]) => { const D = debug, cam = D.camera; cam.clearViewOffset(); const l = Math.hypot(...d), r = h / 2 / Math.tan(cam.fov * Math.PI / 360);
          D.controls.target.set(...c); cam.position.set(c[0] + d[0] / l * r, c[1] + d[1] / l * r, c[2] + d[2] / l * r); cam.lookAt(...c); cam.updateMatrixWorld(); D.renderer.render(D.model.root.parent, cam); }""", [list(map(float, center)), list(map(float, dir)), float(height)])
        im = Image.open(io.BytesIO(self.pg.locator('#stage').screenshot())).convert('RGB'); w, h = im.size; c = min(round(h * wide), w); return im.crop(((w - c) // 2, 0, (w + c) // 2, h))

    def close(self): self.b.close(); self.p.stop()


def board(rows, path, gap=6):
    """그림 여러 장을 줄마다 이어 한 장으로"""
    w = max(sum(i.width + gap for i in r) for r in rows); h = sum(max(i.height for i in r) + gap for r in rows); W = Image.new('RGB', (w - gap, h - gap), '#888'); y = 0
    for r in rows:
        x = 0
        for i in r: W.paste(i, (x, y)); x += i.width + gap
        y += max(i.height for i in r) + gap
    W.save(path); print(path, W.size)
