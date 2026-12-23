"""재질표: 색·그늘색·외곽선 (extras 는 뷰어의 만화풍 재질이 읽음)"""
import paint
import hair
import acc
import body
import drawers
import outfit

# png: 그 재질만의 그림, on: by 에 적은 파츠를 모두 입었을 때 쓰는 그림(그 파츠가 드리운 그늘을 그려 넣은 것). 페이지는 파츠를 벗기면 png 로 바꾸고, 그림을 바꿀 수 없는 파일에는 png 만 넣음
SKIN = dict(shade='#ecc9c6', edge=0.30, soft=0.07, aoE=0.72, aoS=0.08)
def table():
    m = {}
    m['skin_face'] = dict(png=paint.skin(), off=paint.skin(False), by=['bangL', 'bangC', 'bangR'], extras=dict(SKIN, edge=0.16, soft=0.06, ao=0.6, aoE=0.36, line='#6b4038', lineW=0.95))
    m['skin'] = dict(extras=dict(SKIN, line='#6b4038', lineW=0.95))
    m['neck'] = dict(color='#feefe9', extras=dict(SKIN, line='#6b4038', lineW=0.95))      # 얼굴 메시에 붙은 목: 몸과 같은 살색과 그늘
    m['palm'] = dict(png=body.tex_palm(), extras=dict(SKIN, line='#6b4038', lineW=0.95))      # 손바닥: 살색 위에 손금만 그린 그림
    fl = dict(flat=1)
    m['eye_white'] = dict(png=paint.eye_white(), extras=fl, unlit=True)
    m['iris'] = dict(png=paint.iris(), extras=fl, unlit=True)
    m['eye_light'] = dict(extras=fl, color='#ffffff', unlit=True)
    m['lash'] = dict(extras=dict(fl, over=1.0), unlit=True, double=True)
    m['brow'] = dict(extras=dict(fl, over=0.8), unlit=True, double=True)
    m['line_soft'] = dict(extras=fl, unlit=True, double=True)
    m['mouth_line'] = dict(extras=fl, unlit=True, double=True)
    m['mouth_in'] = dict(extras=fl, color='#8f3b46', unlit=True)
    m['skin_rim'] = dict(extras=fl, color='#f0cfc6', unlit=True)      # 눈꺼풀 두께와 눈 속 (VRChat 판): 외곽선이 없는 재질이라 눈 가장자리에 실선이 비치지 않음
    m['tongue'] = dict(extras=fl, color='#ee8d92', unlit=True)
    m['teeth'] = dict(extras=fl, color='#ffffff', unlit=True)
    HAIR = dict(shade='#c0c8e0', edge=0.27, soft=0.035, aoE=0.15, aoS=0.06, line='#1d2654', lineW=1.0, rim='#0d1530', rimP=0.70)
    m['hair_front'] = dict(png=hair.tex_front(), extras=dict(HAIR, mask=1), double=True)
    m['hair_dome'] = dict(png=hair.tex_dome(), extras=HAIR, double=True)
    m['hair_lock'] = dict(png=hair.tex_lock(), extras=HAIR, double=True)      # 크게 흔들려 뒤집힌 자리도 머리색으로 보이게
    WHITE = dict(shade='#dad6e8', edge=0.30, soft=0.05, aoE=0.44, aoS=0.12, line='#2b2a45', lineW=0.95)
    NAVY = dict(shade='#b4b6d2', edge=0.32, soft=0.05, line='#10132c', lineW=1.0, rim='#0a0d22', rimP=0.68)
    m['frill'] = dict(png=acc.tex_frill(), extras=WHITE)
    m['ribbon'] = dict(png=acc.tex_ribbon(), extras=dict(WHITE, shade='#c2c0dc', line='#141735'))
    m['plain'] = dict(extras=WHITE)
    m['drawers'] = dict(png=drawers.tex(), extras=WHITE)
    m['dress'] = dict(png=outfit.tex_dress(), on=outfit.tex_dress(True), by=['apron'], extras=NAVY)
    m['lining'] = dict(extras=dict(shade='#b4b6d2', edge=0.32, soft=0.05))      # 안감: 외곽선 없음
    m['bib'] = dict(png=outfit.tex_bib(), on=outfit.tex_bib(True), by=['chest'], extras=WHITE)
    m['sleeve'] = dict(png=outfit.tex_sleeve(), extras=NAVY)
    m['corset'] = dict(png=outfit.tex_corset(), extras=NAVY)
    m['apron'] = dict(png=outfit.tex_apron(), extras=WHITE)
    m['shoe'] = dict(extras=dict(NAVY, spec='#8f97c0', specP=0.972))
    m['gold'] = dict(extras=dict(shade='#b58a78', edge=0.42, soft=0.08, line='#4a2d1c', lineW=0.8, spec='#f3dcb8', specP=0.955))
    m['gem'] = dict(png=outfit.tex_gem(), extras=dict(shade='#a9c4ee', edge=0.25, soft=0.1))
    m['tail'] = dict(png=body.tex_tail(), extras=dict(NAVY, shade='#cbcad6', edge=0.30))      # 그늘 색은 원본 그림에서 잰 비율
    m['fin'] = dict(png=acc.tex_fin(), extras=NAVY)
    return m
