"""VRChat 페이스 트래킹용 변형 (SDK 3.10.6 의 Face Tracking 키 이름 그대로라 Auto-Fill 이 짝을 찾음).
Left/Right 는 캐릭터 기준. 값이 여러 개 겹쳐 들어오므로 모두 '쉬는 자리에서 옮긴 양'으로 적고, 더해도 입이 찢어지지 않게 입꼬리는 위아래 입술이 같은 양만큼 움직임

시선(EyeLook*)은 눈 뼈가 맡고, 얼굴에 보이지 않는 곳(목, 입천장 등)은 만들지 않음"""
import numpy as np

SIDE = {'L': 'Right', 'R': 'Left'}                           # 화면 기준 꼬리표 -> 캐릭터 기준
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))

# ---------------------------------------------------------------- 눈꺼풀: (위, 아래), 자리는 face._PU (안쪽 -.1 0 .02 .06 .13 .24 .37 .51 .65 .77 .86 .95 1 1.3)
LIDS = {'EyeWide': (np.array([0, 0, -.3, -1.5, -2.4, -3.0, -3.5, -4.0, -4.2, -4.0, -3.2, -1.6, -.4, -.4]), np.array([0, 0, 0, .3, .6, .9, 1.1, 1.1, 1.0, .7, .4, .1, -.4, -.4])),
        'EyeSquint': (np.array([0, 0, .6, .8, 1.0, 1.5, 2.1, 2.3, 2.1, 1.7, 1.3, .8, .5, .5]), np.array([0, 0, -1.1, -2.6, -4.1, -5.9, -7.1, -7.3, -6.6, -4.9, -3.0, -.6, .5, .5])),
        'CheekSquint': (np.zeros(14), np.array([0, 0, -.5, -1.2, -1.9, -2.7, -3.3, -3.4, -3.0, -2.2, -1.3, -.3, 0, 0]))}
IRIS = {'EyeDilation': 1.13, 'EyeConstrict': .74}


def brow(name, G):
    """눈썹 격자(화면 왼쪽 눈 기준 px)를 옮김. 바깥 278 -> 안쪽 318"""
    u = np.clip((G[..., 0] - 278) / 40, 0, 1); z = 0 * u
    dx, dy = {'BrowLowerer': (z, 7.4 + 1.6 * u), 'BrowPinch': (2.6 * u, .4 + 3.4 * u), 'BrowInnerUp': (z, -7.0 * u ** 1.2), 'BrowOuterUp': (z, -6.0 * (1 - u))}[name]
    return np.stack([G[..., 0] + dx, G[..., 1] + dy], -1)


BROWS = ('BrowLowerer', 'BrowPinch', 'BrowInnerUp', 'BrowOuterUp')


# ---------------------------------------------------------------- 입술: 이름 -> (윗입술 옮김, 아랫입술 옮김, 벌어진 입 테두리가 나타나는 정도)
def lips(rest, shapes):
    """rest: 다문 입술 선 [n, 2] (화면 왼쪽 -> 오른쪽), shapes: {이름: (윗선, 아랫선)} 같은 자리의 표정 모양"""
    x = np.linspace(-1, 1, len(rest)); sg = np.sign(x); bump = (1 - x * x) ** .8; e = np.abs(x) ** 1.6; z = 0 * x
    xy = lambda a, b: np.stack([a + z, b + z], 1); out = {}
    part = {'Right': 1 - smooth(-.35, .35, x), 'Left': smooth(-.35, .35, x)}      # 캐릭터의 오른쪽 = 화면 왼쪽. 둘을 더하면 1

    def put(n, U, L=None, w=0.0):
        L = U if L is None else L; c = (U[[0, -1]] + L[[0, -1]]) / 2; U, L = U.copy(), L.copy()
        for A in (U, L):                                     # 입꼬리는 반드시 같은 자리로 (가까운 점도 부드럽게)
            for i, side in ((0, 1), (-1, -1)): A += (c[i] - A[i])[None] * np.clip(1 - (x * side + 1) / .35, 0, 1)[:, None] ** 2
        out[n] = (U, L, w)

    def both(n, U, L=None, w=0.0):
        for s, p in part.items(): put(n + s, U * p[:, None], None if L is None else L * p[:, None], w * .5)
    A, O = shapes['mouth_open'], shapes['mouth_o']
    ju, jl = (A[0] - rest) * (.35 + .65 * e ** 3)[:, None] * [.35, 1], (A[1] - rest) * [.35, 1]      # 옆으로는 조금만: 오므린 입과 겹쳐도 입꼬리 둘레가 잘록해지지 않게
    put('JawOpen', ju, jl, 1.0); cu = xy(0, 1.6 * bump); put('MouthClosed', cu, ju + cu - jl, -1.0)
    for s, g in (('Left', 1), ('Right', -1)):
        put('Jaw' + s, xy(g * (2.0 - 1.0 * bump), 0), xy(g * (2.0 + 1.2 * bump), 0)); put('MouthUpper' + s, xy(g * (1.6 + 1.7 * bump), 0), xy(g * 1.6 * (1 - bump), 0)); put('MouthLower' + s, xy(g * 1.6 * (1 - bump), 0), xy(g * (1.6 + 1.7 * bump), 0))
    put('JawForward', xy(0, .3 * bump), xy(0, .5 * bump)); put('JawBackward', xy(0, 0), xy(0, -.3 * bump)); put('JawClench', xy(.9 * sg * e, -.7 * bump)); put('JawMandibleRaise', xy(0, -1.0 * bump))
    both('LipSuckUpper', xy(0, 1.3 * bump), xy(0, .5 * bump)); both('LipSuckLower', xy(0, -.4 * bump), xy(0, -1.3 * bump)); both('LipSuckCorner', xy(-2.0 * sg * e, 0))
    fu, fl = O[0] - rest, O[1] - rest; ce = xy(fl[-1, 0] * sg * np.abs(x), fl[0, 1] * e)      # 오므려 벌린 입(오): 입꼬리가 모이는 몫은 네 키가 나눠 가짐
    both('LipFunnelUpper', .5 * ce + (fu - ce), .5 * ce, .35); both('LipFunnelLower', .5 * ce, .5 * ce + (fl - ce), .35)
    pk = xy(-.54 * (rest[:, 0] - rest[:, 0].mean()), 2.4 * e - .5 * bump); both('LipPuckerUpper', .5 * pk); both('LipPuckerLower', .5 * pk)
    both('MouthUpperUp', xy(0, -3.2 * bump), xy(0, 0), .5); both('MouthUpperDeepen', xy(.6 * sg * bump * e, -.8 * bump), xy(0, 0), .15); both('MouthLowerDown', xy(0, 0), xy(0, 3.6 * bump), .5); both('NoseSneer', xy(0, -1.2 * bump), xy(0, 0), .25)
    both('MouthCornerPull', xy(3.6 * sg * e, -2.5 * e + .3 * bump)); both('MouthCornerSlant', xy(.3 * sg * e, -2.2 * e)); both('MouthFrown', xy(-.8 * sg * e, 4.4 * e - 1.0 * bump)); both('MouthStretch', xy(4.2 * sg * e, 1.2 * e - .5 * bump)); both('MouthDimple', xy(1.8 * sg * e, -.4 * e))
    put('MouthRaiserUpper', xy(0, -1.0 * bump)); put('MouthRaiserLower', xy(0, -2.2 * bump)); both('MouthPress', xy(.6 * sg * e, -.9 * bump)); both('MouthTightener', xy(-2.2 * sg * e, 0))
    return out


# ---------------------------------------------------------------- 볼·턱·코: 정면 px 자리의 살을 옮김 -> (옆, 아래, 앞) px
def field(name, x, y, d):
    """x: 얼굴 가운데 기준 px(화면 오른쪽 +), y: 아래로 +, d: 뒤로 +. 없는 이름이면 None"""
    g = lambda cx, cy, rx, ry: np.exp(-((x - cx) / rx) ** 2 - ((y - cy) / ry) ** 2) * smooth(850, 815, d); z = 0 * x
    jaw = smooth(302, 325, y) * smooth(92, 48, np.abs(x)) * smooth(862, 815, d)
    for s, k in (('Left', 1), ('Right', -1)):                # 캐릭터의 왼쪽 = 화면 오른쪽
        if name == 'CheekPuff' + s: w = g(52 * k, 299, 19, 17); return 3.0 * k * w, z, 3.8 * w
        if name == 'CheekSuck' + s: w = g(52 * k, 301, 17, 15); return -2.4 * k * w, z, -2.6 * w
        if name == 'CheekSquint' + s: w = g(46 * k, 290, 22, 10); return z, -1.8 * w, 1.2 * w
        if name == 'NoseSneer' + s: w = g(6 * k, 281, 5, 5); return z, -1.3 * w, .3 * w
        if name == 'Jaw' + s: return 3.0 * k * jaw, z, z
    return {'JawOpen': (z, 3.4 * jaw, z), 'JawForward': (z, z, 2.2 * jaw), 'JawBackward': (z, z, -1.8 * jaw), 'JawMandibleRaise': (z, -1.4 * jaw, z), 'MouthRaiserLower': (z, -.8 * jaw, z)}.get(name)


WIDE = ('JawOpen', 'MouthClosed', 'MouthLowerDown', 'LipFunnel')      # 입을 크게 벌리는 것: 바깥 고리는 조금만 따라감. 나머지는 거의 함께 움직여 겹쳐도 접히지 않게


FIELDS = [a + s for a in ('CheekPuff', 'CheekSuck', 'CheekSquint', 'NoseSneer', 'Jaw') for s in ('Left', 'Right')] + ['JawOpen', 'JawForward', 'JawBackward', 'JawMandibleRaise', 'MouthRaiserLower']


def tongue(P):
    """혀 점들 P [n, 3] (px: 옆, 아래, 뒤) -> {이름: 옮긴 자리}"""
    x, y, d = P.T; c = P.mean(0); out = {}
    tip = smooth(c[2] + 6, c[2] - 6, d)                      # 앞쪽 끝일수록 많이
    out['TongueOut'] = np.stack([c[0] + (x - c[0]) * .82, y + 3.0 * tip - 1.0, d - 17.0 * tip - 1.0], 1)
    out['TongueUp'] = np.stack([x, y - 5.5 * tip, d - 1.0 * tip], 1); out['TongueDown'] = np.stack([x, y + 3.5 * tip, d - 1.5 * tip], 1)
    for s, k in (('Left', 1), ('Right', -1)): out['Tongue' + s] = np.stack([x + 5.0 * k * tip, y, d], 1)
    return out


# VRChat 의 전체 키 (순서 그대로): 검사와 설명서에 씀
KEYS = ['EyeLookOutRight', 'EyeLookInRight', 'EyeLookUpRight', 'EyeLookDownRight', 'EyeLookOutLeft', 'EyeLookInLeft', 'EyeLookUpLeft', 'EyeLookDownLeft', 'EyeClosedRight', 'EyeClosedLeft', 'EyeDilationRight', 'EyeDilationLeft', 'EyeConstrictRight', 'EyeConstrictLeft', 'EyeSquintRight', 'EyeSquintLeft', 'EyeWideRight', 'EyeWideLeft',
        'BrowPinchRight', 'BrowPinchLeft', 'BrowLowererRight', 'BrowLowererLeft', 'BrowInnerUpRight', 'BrowInnerUpLeft', 'BrowOuterUpRight', 'BrowOuterUpLeft', 'NasalDilationRight', 'NasalDilationLeft', 'NasalConstrictRight', 'NasalConstrictLeft', 'CheekSquintRight', 'CheekSquintLeft', 'CheekPuffRight', 'CheekPuffLeft', 'CheekSuckRight', 'CheekSuckLeft',
        'JawOpen', 'JawRight', 'JawLeft', 'JawForward', 'JawBackward', 'JawClench', 'JawMandibleRaise', 'MouthClosed', 'LipSuckUpperRight', 'LipSuckUpperLeft', 'LipSuckLowerRight', 'LipSuckLowerLeft', 'LipSuckCornerRight', 'LipSuckCornerLeft', 'LipFunnelUpperRight', 'LipFunnelUpperLeft', 'LipFunnelLowerRight', 'LipFunnelLowerLeft',
        'LipPuckerUpperRight', 'LipPuckerUpperLeft', 'LipPuckerLowerRight', 'LipPuckerLowerLeft', 'MouthUpperUpRight', 'MouthUpperUpLeft', 'MouthUpperDeepenRight', 'MouthUpperDeepenLeft', 'NoseSneerRight', 'NoseSneerLeft', 'MouthLowerDownRight', 'MouthLowerDownLeft', 'MouthUpperRight', 'MouthUpperLeft', 'MouthLowerRight', 'MouthLowerLeft',
        'MouthCornerPullRight', 'MouthCornerPullLeft', 'MouthCornerSlantRight', 'MouthCornerSlantLeft', 'MouthFrownRight', 'MouthFrownLeft', 'MouthStretchRight', 'MouthStretchLeft', 'MouthDimpleRight', 'MouthDimpleLeft', 'MouthRaiserUpper', 'MouthRaiserLower', 'MouthPressRight', 'MouthPressLeft', 'MouthTightenerRight', 'MouthTightenerLeft',
        'TongueOut', 'TongueUp', 'TongueDown', 'TongueRight', 'TongueLeft', 'TongueRoll', 'TongueBendDown', 'TongueCurlUp', 'TongueSquish', 'TongueFlat', 'TongueTwistRight', 'TongueTwistLeft', 'SoftPalateClose', 'ThroatSwallow', 'NeckFlexRight', 'NeckFlexLeft']
# iPhone 방식(ARKit 52, 퍼펙트 싱크) 이름 -> 위 키의 조합 (VRM 표정으로 적어 둠. 모양은 새로 만들지 않음)
_S = ('Left', 'Right')
ARKIT = {'BrowInnerUp': ['BrowInnerUpLeft', 'BrowInnerUpRight'], 'CheekPuff': ['CheekPuffLeft', 'CheekPuffRight'], 'JawForward': ['JawForward'], 'JawLeft': ['JawLeft'], 'JawRight': ['JawRight'], 'JawOpen': ['JawOpen'], 'MouthClose': ['MouthClosed'],
         'MouthFunnel': [f'LipFunnel{a}{s}' for a in ('Upper', 'Lower') for s in _S], 'MouthPucker': [f'LipPucker{a}{s}' for a in ('Upper', 'Lower') for s in _S], 'MouthLeft': ['MouthUpperLeft', 'MouthLowerLeft'], 'MouthRight': ['MouthUpperRight', 'MouthLowerRight'],
         'MouthRollUpper': ['LipSuckUpperLeft', 'LipSuckUpperRight'], 'MouthRollLower': ['LipSuckLowerLeft', 'LipSuckLowerRight'], 'MouthShrugUpper': ['MouthRaiserUpper'], 'MouthShrugLower': ['MouthRaiserLower'], 'TongueOut': ['TongueOut']}
for _s in _S:
    ARKIT.update({'BrowDown' + _s: ['BrowLowerer' + _s, 'BrowPinch' + _s], 'BrowOuterUp' + _s: ['BrowOuterUp' + _s], 'CheekSquint' + _s: ['CheekSquint' + _s], 'EyeBlink' + _s: ['EyeClosed' + _s], 'EyeSquint' + _s: ['EyeSquint' + _s], 'EyeWide' + _s: ['EyeWide' + _s],
                  'EyeLookDown' + _s: [], 'EyeLookIn' + _s: [], 'EyeLookOut' + _s: [], 'EyeLookUp' + _s: [], 'MouthDimple' + _s: ['MouthDimple' + _s], 'MouthFrown' + _s: ['MouthFrown' + _s], 'MouthLowerDown' + _s: ['MouthLowerDown' + _s], 'MouthPress' + _s: ['MouthPress' + _s],
                  'MouthSmile' + _s: ['MouthCornerPull' + _s, 'MouthCornerSlant' + _s], 'MouthStretch' + _s: ['MouthStretch' + _s], 'MouthUpperUp' + _s: ['MouthUpperUp' + _s], 'NoseSneer' + _s: ['NoseSneer' + _s]})
