"""표정 한 벌: 이름 -> (보이는 이름, {모델의 변형: 세기}). 페이지, VRM, FBX 가 함께 씀. L/R 은 화면 기준(캐릭터의 왼쪽 눈 = _R)"""
B = lambda k, v=1.0: {k + '_L': v, k + '_R': v}
EXPRESS = {
    'smile': ('미소', {'smile_wide': 1, 'eye_fun': .55, 'brow_up': .35}),
    'happy': ('웃음', {**B('happy'), 'mouth_laugh': 1, 'brow_up': .3}),
    'wink': ('윙크', {'happy_R': 1, 'mouth_laugh': .7, 'brow_up': .2}),
    'surprise': ('놀람', {'surprise': 1, 'mouth_gasp': 1}),
    'angry': ('화남', {'brow_angry': 1, 'eye_angry': 1, 'mouth_angry': 1}),
    'sad': ('시무룩', {'brow_sad': 1, 'eye_sad': 1, 'mouth_sad': .75}),
    'cry': ('울먹', {'brow_sad': 1, 'eye_sad': .6, 'eye_wet': 1, 'mouth_sorrow': 1}),
    'sleepy': ('졸림', {'half': 1, 'brow_down': .3}),
    'cat': ('고양이 입', {'mouth_cat': 1, 'eye_fun': .35, 'brow_up': .4}),
    'blink': ('눈 감기', B('blink')),
}
