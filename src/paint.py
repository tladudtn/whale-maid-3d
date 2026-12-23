"""텍스처: 원본 px 좌표 그대로 cairo 로 그림"""
import io

import cairocffi as cairo
import numpy as np

from geo import rgb, CX


class Canvas:
    def __init__(self, x0, y0, x1, y1, scale, bg=None):
        self.x0, self.y0, self.s = x0, y0, scale
        self.w, self.h = round((x1 - x0) * scale), round((y1 - y0) * scale)
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.w, self.h)
        c = self.c = cairo.Context(self.surf)
        c.scale(scale, scale)
        c.translate(-x0, -y0)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        if bg is not None:
            c.set_source_rgb(*rgb(bg)); c.paint()

    def src(self, col, a=1.0):
        self.c.set_source_rgba(*rgb(col), a)

    def path(self, pts, close=True):
        c = self.c
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        if close:
            c.close_path()

    def poly(self, pts, col, a=1.0):
        self.path(pts); self.src(col, a); self.c.fill()

    def smooth_path(self, pts, close=False, n=80):
        from geo import curve
        p = list(pts) + ([pts[0]] if close else [])
        self.path([tuple(q) for q in curve(p, n)], close)

    def blob(self, pts, col, a=1.0):
        self.smooth_path(pts, True); self.src(col, a); self.c.fill()

    def ellipse(self, x, y, rx, ry, col, a=1.0, rot=0.0):
        c = self.c
        c.save(); c.translate(x, y); c.rotate(rot); c.scale(rx, ry); c.arc(0, 0, 1, 0, 2 * np.pi); c.restore()
        self.src(col, a); c.fill()

    def stroke(self, pts, w, col, a=1.0, sm=True, taper=False, n=60):
        from geo import curve
        if taper:
            p = curve(pts, n)
            d = np.gradient(p, axis=0)
            d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
            nr = np.stack([d[:, 1], -d[:, 0]], 1)
            t = np.linspace(0, 1, n)
            prof = {True: np.sin(np.pi * t) ** 0.7, 'end': (1 - t) ** 0.8, 'start': t ** 0.8}[taper]
            h = nr * (w / 2 * prof)[:, None]
            self.poly([tuple(q) for q in np.concatenate([p + h, (p - h)[::-1]])], col, a)
            return
        self.smooth_path(pts) if sm else self.path(pts, False)
        self.src(col, a); self.c.set_line_width(w); self.c.stroke()

    def glow(self, x, y, rx, ry, col, a, stops=((0, 1), (0.45, 0.72), (0.75, 0.25), (1, 0))):
        g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
        r = rgb(col)
        for o, k in stops:
            g.add_color_stop_rgba(o, *r, a * k)
        c = self.c
        c.save(); c.translate(x, y); c.scale(rx, ry); c.set_source(g); c.arc(0, 0, 1, 0, 2 * np.pi); c.fill(); c.restore()

    def vgrad(self, y0, y1, stops):
        g = cairo.LinearGradient(0, y0, 0, y1)
        for o, col, a in stops:
            g.add_color_stop_rgba(o, *rgb(col), a)
        self.c.set_source(g)

    def array(self):
        self.surf.flush()
        a = np.frombuffer(self.surf.get_data(), np.uint8).reshape(self.h, self.surf.get_stride() // 4, 4)[:, :self.w]
        a = a[..., [2, 1, 0, 3]].astype(np.float32)
        al = np.maximum(a[..., 3:], 1)
        a[..., :3] = np.minimum(a[..., :3] * 255 / al, 255)
        return a.astype(np.uint8)

    def png(self, alpha=False, jpg=None):
        from PIL import Image
        a = self.array()
        im = Image.fromarray(a if alpha else a[..., :3])
        b = io.BytesIO()
        im.save(b, 'JPEG', quality=jpg, subsampling=0) if jpg else im.save(b, 'PNG')
        return b.getvalue()


def iris():
    """눈동자 두 개(왼쪽 화면, 오른쪽 화면). 빛은 두 눈 모두 같은 쪽에서"""
    c = Canvas(289.5, 245, 353.5, 283, 20, bg='#141a47')
    k = c.c
    ln = '#10163d'
    from face import IRIS_L, IRIS_R
    for right in (False, True):
        k.save()
        k.rectangle(321.5 if right else 289.5, 245, 32, 38); k.clip()
        f = (lambda p: [(611 - x, y) for x, y in p]) if right else (lambda p: p)     # 빛 방향은 두 눈이 같게
        if right:
            k.translate(32, 0)
        c.vgrad(247, 282, [(0, '#1f2858', 1), (0.30, '#2d3a78', 1), (0.52, '#3c50a0', 1), (0.8, '#5672c4', 1), (1, '#7d9be0', 1)])
        k.paint()
        c.vgrad(246, 268, [(0, '#1c2455', 1), (0.55, '#2b3875', 1), (1, '#222d68', 1)])
        c.path([(289, 245), (322, 245), (322, 268.5)] + [(305.6 + 15.5 * np.cos(t), 268.0 - 8.2 * np.sin(t)) for t in np.linspace(0, np.pi, 40)] + [(289, 268.5)])
        k.fill()
        for p, col, a in [([(294.5, 268), (299, 264.2), (300.5, 270), (298.6, 277.5), (296.4, 275)], '#4a66bc', .9),
                          ([(299.6, 266), (302.6, 268.5), (302.0, 273), (300.0, 277.6), (298.4, 273)], '#6286da', .85),
                          ([(311.6, 266.5), (315.2, 264.4), (317.6, 268.6), (316.6, 273.5), (313.6, 272.4)], '#4f79cc', .9),
                          ([(314.4, 270.4), (317.4, 271.4), (316.8, 275.4), (314.6, 276.8)], '#8fb2f4', .95)]:
            c.blob(f(p), col, a)
        x0 = 306.7 if not right else 304.3
        c.path([(x0 - 7.9, 283), (x0 + 7.9, 283)] + [(x0 + 7.9 * np.cos(t), 280.4 - 8.6 * np.sin(t)) for t in np.linspace(0, np.pi, 40)])
        c.vgrad(271, 282, [(0, '#97b1ec', 1), (1, '#b9cef6', 1)]); k.fill()
        x1 = 306.8 if not right else 304.6
        c.ellipse(x1, 262.4, 3.7, 7.8, '#1c2558')
        c.ellipse(x1, 261.0, 2.2, 5.0, '#2a3672', .8)
        for e in (IRIS_L, IRIS_R):
            c.smooth_path(e); c.vgrad(262, 281, [(0, ln, 1), (.45, ln, .95), (.80, '#27346f', .55), (1, '#4a63ac', .12)]); k.set_line_width(2.7); k.stroke()      # 아래로 갈수록 흐려지는 테두리
        c.stroke([(301.6, 281.6), (306, 282.2), (311, 281.4)], 1.1, '#8ba6df', .9)
        c.ellipse(306.1, 253.2, 4.3, 4.8, '#161d4b', .9)
        if right:
            c.ellipse(294.2, 271.6, 1.0, 1.25, '#ffffff', .95)
        k.restore()
    return c.png()


def eye_white():
    """흰자: 위쪽은 속눈썹 그늘, 아래로 갈수록 볼 색이 살짝 비침. 테두리는 눈꺼풀이 만듦"""
    c = Canvas(274, 240, 328, 288, 14, bg='#ffffff')
    c.vgrad(262, 283, [(0, '#ffffff', 0), (1, '#fdefea', 1)]); c.c.rectangle(274, 240, 54, 48); c.c.fill()
    c.poly([(270, 263), (270, 236), (332, 236), (332, 254.5), (324, 254.0), (318, 251.4), (308, 249.8), (299, 250.2), (292.4, 252.2), (287.6, 255.0), (284, 258.6), (281, 262.6)], '#d6d1e2')
    return c.png()


def skin(worn=True):
    """얼굴 피부: 볼터치, 앞머리 그늘(worn)"""
    c = Canvas(CX - 100, 115, CX + 100, 340, 5.12, bg='#feefe9')
    k = c.c
    # 앞머리 바로 아래의 옅은 그늘
    c.vgrad(150, 262, [(0, '#f7cfc4', .95), (0.55, '#f9d9cf', .8), (0.8, '#fce6de', .45), (1, '#feefe9', 0)])
    if worn: k.rectangle(CX - 100, 115, 200, 160); k.fill()
    for s in (-1, 1):
        x = CX + s * 43.5
        c.glow(x, 290.5, 26, 14.5, '#fbbfb6', .68)
    # 볼터치는 아래 눈꺼풀 바로 밑에서 시작 (눈을 감았을 때 눈꺼풀 이음매가 보이지 않게)
    c.vgrad(281.6, 287.5, [(0, '#feefe9', 1), (.35, '#feefe9', .75), (1, '#feefe9', 0)]); k.rectangle(CX - 76, 262, 152, 25.5); k.fill()
    for s in (-1, 1):
        x = CX + s * 43.5
        for i in range(4):
            u = x - 7.2 + i * 4.8
            c.stroke([(u + 1.7, 284.6 + i * .25), (u - 1.7, 293.2 + i * .25)], 0.8, '#f0a59c', .6, taper=True, n=16)
    c.ellipse(CX + .2, 285.6, .95, .75, '#d9b3a8')            # 코끝 점
    # 양옆은 순수한 피부색 (옆·뒤 면이 이 색을 씀)
    import cairocffi as cairo
    for s in (-1, 1):
        g = cairo.LinearGradient(CX + s * 78, 0, CX + s * 92, 0)
        g.add_color_stop_rgba(0, *rgb('#feefe9'), 0); g.add_color_stop_rgba(1, *rgb('#feefe9'), 1)
        k.set_source(g); k.rectangle(min(CX + s * 78, CX + s * 100), 115, 22, 225); k.fill()
    return c.png()
