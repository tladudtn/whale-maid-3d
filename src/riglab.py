"""페이지용 모델(뼈 계산은 페이지 코드)로 자세를 찍음"""
import base64, gzip
from shot import *
class RigLab(Lab):
    def __init__(self, root='.'):                            # root: 다른 판(백업 폴더)을 띄울 때
        import os; root = os.path.abspath(root); super().__init__(root + '/out/all_q.glb', root + '/out/lab.html')
        b = lambda p: base64.b64encode(p).decode()
        self.pg.evaluate('([a, b]) => window.load(a, b)', [b(open(root + '/out/page.glb', 'rb').read()), b(gzip.decompress(open(root + '/build/page/motion.bin', 'rb').read()))])
    def film(self, **k):
        import io
        return Image.open(io.BytesIO(base64.b64decode(self.pg.evaluate('o => window.film(o)', k).split(',')[1]))).convert('RGB')


if __name__ == '__main__':
    L = RigLab(); k = dict(center=[.2, 4.6, 0], height=9.9, w=620, h=760, persp=14, line=1.7)
    row(L.snap(dir=[0, .03, 1], **k), L.snap(dir=[0, .03, -1], back=True, **k), *[L.snap(dir=[.3, .05, 1], clip=c, at=t, **k) for c, t in (('idle', 2), ('wave', 2), ('walk', 2.25), ('dance', 5), ('dance', 6.9), ('curtsy', 2.3))]).save('build/rig.png'); L.close()
