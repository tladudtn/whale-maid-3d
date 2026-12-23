"""GLB 를 실제 뷰어 셰이더로 그려 원본과 나란히 저장"""
import here
import base64, io, json, os, sys
from PIL import Image
from playwright.sync_api import sync_playwright
ORIG = Image.open(here.SHEET).convert('RGB')
from geo import CX as PX, CHIN, CH

class Lab:
    def __init__(self, glb, page='out/lab.html'):
        self.p = sync_playwright().start()
        self.b = here.launch(self.p)
        self.pg = self.b.new_page()
        self.logs = []
        self.pg.on('console', lambda m: self.logs.append(m.text) if m.type in ('error', 'warning') else None)
        self.pg.on('pageerror', lambda e: self.logs.append(f'pageerror: {e}'))
        self.pg.goto('file://' + os.path.abspath(page)); self.pg.wait_for_function('window.ready')
        self.pg.evaluate('b => window.load(b)', base64.b64encode(open(glb, 'rb').read()).decode())

    def snap(self, **o):
        u = self.pg.evaluate('o => window.snap(o)', o)
        return Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGB')

    def head_front(self, x0, y0, x1, y1, z, **o):
        """원본 정면 px 영역과 1:1 로 맞는 정사영"""
        c = [((x0 + x1) / 2 - PX) / 100, CH + (CHIN - (y0 + y1) / 2) / 100, 0]
        return self.snap(dir=[0, 0, 1], center=c, height=(y1 - y0) / 100, w=round((x1 - x0) * z), h=round((y1 - y0) * z), **o)

    def head_side(self, x0, y0, x1, y1, z, **o):
        """원본 측면(왼쪽을 봄) -> 캐릭터의 왼쪽(-X 방향을 보는 카메라 = +X 에서)"""
        c = [0, CH + (CHIN - (y0 + y1) / 2) / 100, (845.0 - (x0 + x1) / 2) / 100]
        return self.snap(dir=[1, 0, 0], center=c, height=(y1 - y0) / 100, w=round((x1 - x0) * z), h=round((y1 - y0) * z), **o)

    def close(self):
        if self.logs: print('LOG', '\n'.join(self.logs[:8]))
        self.b.close(); self.p.stop()

def crop(x0, y0, x1, y1, z):
    return ORIG.crop((x0, y0, x1, y1)).resize((round((x1 - x0) * z), round((y1 - y0) * z)), Image.LANCZOS)

def row(*ims, gap=8):
    h = max(i.height for i in ims); w = sum(i.width for i in ims) + gap * (len(ims) - 1)
    c = Image.new('RGB', (w, h), '#888'); x = 0
    for i in ims: c.paste(i, (x, 0)); x += i.width + gap
    return c
