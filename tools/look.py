"""아무 판이나 원하는 방향에서 찍기. python tools/look.py out.png '방향;가운데;높이' ... [--kind=web|mmd|vrm] [--keep=이름] [--glb=build/prev.glb] [--hide=dress,apron] [--only=hairBack] [--view=front]
자주 쓰는 방향은 이름으로도 됨: 앞 뒤 옆 비스듬 얼굴 상체 치마 치마뒤 뒷머리 머리띠 손 구두 (안 적으면 모두)
방향: 보는 쪽 (0,0,1 = 앞 / 0,0,-1 = 뒤 / 1,0,0 = 캐릭터의 왼쪽). 가운데와 높이: 웹 판의 단위 (1 = 원본 그림 100px, 발바닥이 0, 정수리가 약 8.5). MMD 와 VRM 도 같은 값으로 적으면 알아서 바꿈
예: python tools/look.py build/a.png '0,.05,1;0,4.75,0;9.8' '.15,.02,1;0,6.9,0;3.4'
--keep: ./make.sh keep 으로 남겨 둔 판 / --glb: tools/prev.py 가 만든 미리보기 / --hide, --only, --view 는 web 에서만 (view: front, side, back. 뼈가 없는 정지 모델이라 꼬리 자세는 그대로임. 원본 그림과 겹쳐 보려면 checks/views.py)"""
import _path
import sys
from pagecam import board

NAMES = {'앞': '0,.05,1;0,4.75,0;9.8', '뒤': '0,.05,-1;0,4.75,0;9.8', '옆': '1,.05,.05;0,4.75,0;9.8', '비스듬': '.6,.3,.8;0,4.75,0;9.8', '얼굴': '.15,.02,1;0,6.9,0;3.4', '상체': '.5,.15,.9;0,5,0;2.8', '치마': '-.4,.1,.9;0,3,0;4.2', '치마뒤': '-.5,.2,-.9;0,3,0;4.2',
         '뒷머리': '.4,.15,-.9;0,5.6,0;5.2', '머리띠': '.3,.35,.9;0,8.4,0;2.6', '손': '.3,.1,1;-1.9,3.4,0;1.3', '구두': '.6,.35,.8;0,.55,0;1.6'}


def view(s): d, c, h = NAMES.get(s, s).split(';'); return [float(x) for x in d.split(',')], [float(x) for x in c.split(',')], float(h)


class Look:
    def __init__(self, kind='web', keep='', glb=''):
        r = f'build/keep/{keep}/' if keep else ''; self.kind = kind; self.k = 1.0
        if kind == 'web':
            from shot import Lab
            self.L = Lab(glb or r + 'out/all_q.glb', r + 'out/lab.html')
        elif kind == 'vrm':
            import human
            from vrmview import VRM
            self.L = VRM(vrm=r + 'build/whale_maid.vrm'); self.L.run(1.0); self.k = human.KV
        elif kind == 'mmd':
            import pmx
            from mmdview import MMD
            self.L = MMD(physics=True, pmx=r + 'build/pmx'); self.L.step(2.0); self.k = pmx.KM
        else: raise SystemExit('--kind 는 web, mmd, vrm 가운데 하나')

    def shot(self, d, c, h, size=900, **o):
        c, h = [x * self.k for x in c], h * self.k
        if self.kind == 'web': return self.L.snap(dir=d, center=c, height=h, w=size, h=size, persp=14, line=1.6, clip=None, **o)
        return self.L.shot(dir=d, center=c, height=h, w=size, h=size, **(dict(outline=True) if self.kind == 'mmd' else {}))

    def close(self): self.L.close()


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; o = dict(x[2:].split('=', 1) for x in sys.argv[1:] if x.startswith('--')); L = Look(o.pop('kind', 'web'), o.pop('keep', ''), o.pop('glb', ''))
    for k in ('hide', 'only'):
        if k in o: o[k] = o[k].split(',')
    ims = [L.shot(*view(s), **o) for s in a[1:] or list(NAMES)]; L.close(); board([ims[i:i + 4] for i in range(0, len(ims), 4)], a[0])
