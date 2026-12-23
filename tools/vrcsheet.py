"""VRChat 용 모델(whale_maid.vrm)의 얼굴 모음 사진. python tools/vrcsheet.py <png>"""
import _path
import here
import sys
from PIL import Image, ImageDraw, ImageFont
from vrmview import VRM

B = lambda *n: {k + s: 1 for k in n for s in ('Left', 'Right')}
ROWS = [('표정 9개 (손동작과 메뉴)', [('기본', {}), ('미소', {'Face_Smile': 1}), ('웃음', {'Face_Happy': 1}), ('윙크', {'Face_Wink': 1}), ('놀람', {'Face_Surprised': 1}), ('화남', {'Face_Angry': 1}), ('시무룩', {'Face_Sad': 1}), ('울먹', {'Face_Teary': 1}), ('졸림', {'Face_Sleepy': 1}), ('고양이 입', {'Face_Cat': 1})]),
        ('말할 때 입 모양 (15개 가운데 5개)', [('아', {'vrc.v_aa': 1}), ('이', {'vrc.v_ih': 1}), ('우', {'vrc.v_ou': 1}), ('에', {'vrc.v_e': 1}), ('오', {'vrc.v_oh': 1})]),
        ('페이스 트래킹 (79개 키, 여러 개가 겹쳐 움직임)', [('웃으며 말하기', {**B('MouthCornerPull', 'MouthCornerSlant', 'EyeSquint'), 'JawOpen': .8}), ('한쪽만 웃기', {'MouthCornerPullLeft': 1, 'MouthCornerSlantLeft': 1, 'EyeSquintLeft': .8}), ('입 오므리기', B('LipPuckerUpper', 'LipPuckerLower')), ('오 하고 놀라기', {**B('EyeWide', 'BrowInnerUp', 'BrowOuterUp'), **{k: .6 for k in B('LipFunnelUpper', 'LipFunnelLower')}, 'JawOpen': .5}), ('찡그리기', {**B('BrowLowerer', 'BrowPinch', 'EyeSquint', 'MouthFrown')}),
                                                         ('한쪽 눈 감기', {'EyeClosedLeft': 1}), ('이 드러내기', B('MouthUpperUp', 'MouthLowerDown', 'MouthStretch')), ('혀 내밀기', {'TongueOut': 1, 'JawOpen': .8}), ('턱 옆으로', {'JawLeft': 1, 'JawOpen': .4}), ('반쯤 감기', {k: .5 for k in B('EyeClosed')})])]
S, H_, CAP, TOP, GAP, K = 380, 340, 44, 66, 14, 2; COLS = 5; F = lambda n: here.font(n)

if __name__ == '__main__':
    v = VRM(); y = v.pg.evaluate("()=>{const b=window.vrm.humanoid.getNormalizedBoneNode('head'), p=b.position.clone(); b.getWorldPosition(p); return p.y}"); v.run(.2)
    rows = sum(-(-len(c) // COLS) for _, c in ROWS); W = Image.new('RGB', (COLS * S + (COLS + 1) * GAP, rows * (H_ + CAP + GAP) + len(ROWS) * TOP + GAP), '#fff'); d = ImageDraw.Draw(W); Y = 0
    for title, cells in ROWS:
        d.text((GAP + 4, Y + TOP / 2 + 6), title, font=F(30), fill='#232a4d', anchor='lm'); Y += TOP
        for i, (n, q) in enumerate(cells):
            miss = v.pg.evaluate("""q => { const seen = new Set(); window.vrm.scene.traverse((o) => { if (o.morphTargetDictionary) { o.morphTargetInfluences.fill(0); for (const [k, w] of Object.entries(q)) if (k in o.morphTargetDictionary) { o.morphTargetInfluences[o.morphTargetDictionary[k]] = w; seen.add(k); } } }); return Object.keys(q).filter((k) => !seen.has(k)); }""", q)
            assert not miss, miss
            x, y0 = GAP + i % COLS * (S + GAP), Y + i // COLS * (H_ + CAP + GAP); W.paste(v.shot(center=[0, y + .068, 0], height=.235, w=S * K, h=H_ * K).resize((S, H_), Image.LANCZOS), (x, y0)); d.text((x + S / 2, y0 + H_ + CAP / 2), n, font=F(24), fill='#232a4d', anchor='mm')
        Y += -(-len(cells) // COLS) * (H_ + CAP + GAP)
    v.close(); W.save(sys.argv[1]); print(W.size)
