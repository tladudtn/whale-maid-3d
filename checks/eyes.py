"""눈 메시의 칸: 세모 칸이 없는지, 흰자와 눈동자의 격자가 제 한가운데를 기준으로 놓였는지(가운데를 지나는 가로줄과 세로줄이 곧음), 두 눈이 대칭인지. python checks/eyes.py [parts.pkl ...]"""
import _path
import pickle, sys
import numpy as np
from geo import CH, CHIN, CX
from regular import regular

PAIRS = dict(eyeWhite='흰자', iris='눈동자', lashes='속눈썹', brows='눈썹')


def cross(m, mat):
    """재질 mat 의 앞면에서 -> (가운데 점이 둘레의 가로세로 한가운데에서 떨어진 거리, 가운데를 지나는 세로줄과 가로줄의 점 수, 그 줄이 휜 정도). 모두 원본 그림의 px"""
    T = m.tri(); tm = np.zeros(len(T), int) if getattr(m, 'tm', None) is None else np.asarray(m.tm); names = getattr(m, 'mats', None) or [m.mat]; i = np.unique(T[tm == names.index(mat)]); i = i[:len(i) // 2]      # 앞면이 먼저 놓임
    x, y = m.v[i, 0] * 100 + CX, CHIN + (CH - m.v[i, 1]) * 100; c = np.array([x.min() + x.max(), y.min() + y.max()]) / 2; k = np.hypot(x - c[0], y - c[1]).argmin(); a, b = np.abs(x - x[k]) < .3, np.abs(y - y[k]) < .3
    return np.hypot(x[k] - c[0], y[k] - c[1]), a.sum(), b.sum(), max(np.ptp(x[a]), np.ptp(y[b]))


if __name__ == '__main__':
    bad = []
    for f in sys.argv[1:] or ('build/parts.pkl', 'build/light.pkl', 'build/lite.pkl'):
        P = {p['id']: p for p in pickle.load(open(f, 'rb'))}; out = []
        for k, n in PAIRS.items():
            R, L = P[k]['meshes']; t, q, w = regular(R); d = np.abs(R.v * [-1, 1, 1] - L.v).max() * 100 if len(R.v) == len(L.v) else 9.; out.append(f'{n} {t} (사각형 {q:.0f}%, 어긋난 점 {w:.0f}%)')
            if q < 100: bad.append(f'{f} {n}: 세모 칸')
            if d > .01: bad.append(f'{f} {n}: 두 눈이 {d:.2f}px 다름')
        print(f, ' '.join(out))
        for k, mat in (('eyeWhite', 'eye_white'), ('iris', 'iris')):
            off, a, b, wob = cross(P[k]['meshes'][0], mat); print(f'  {PAIRS[k]} 가운데 점이 한가운데에서 {off:.2f}px, 가운데 세로줄 {a} 점·가로줄 {b} 점, 휜 정도 {wob:.3f}px')
            if off > .6 or min(a, b) < 5 or wob > .02: bad.append(f'{f} {PAIRS[k]}: 격자가 한가운데 기준이 아님')
    print('눈 격자 기준 안' if not bad else '눈 격자 문제: ' + ' / '.join(bad))
