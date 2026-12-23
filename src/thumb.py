"""VRM 표지 그림 (정사각형)"""
from riglab import RigLab
L = RigLab(); im = L.snap(dir=[.22, .02, 1], center=[.05, 6.75, 0], height=3.9, w=1024, h=1024, persp=12, line=2.6, view='front', bg='#dfe8f6'); im.resize((512, 512)).save('build/thumb.png'); L.close(); print('build/thumb.png')
