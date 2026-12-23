"""와이어프레임이 얼마나 일정한지: 파츠마다 사각형 칸의 비율, 네 변이 만나지 않는 점(불규칙한 점)의 비율. python tools/regular.py [parts.pkl] [비교할 parts.pkl]"""
import _path
import pickle, sys
import numpy as np


def regular(m):
    """-> 삼각형 수, 사각형 칸 %, 불규칙한 점 %"""
    p = np.unique(np.round(m.v * 20000).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1); T = p[m.tri()]; tm = getattr(m, 'tm', None); n, i, F = len(T), 0, []
    while i < n:                                             # 사각형은 (a,b,c),(a,c,d) 로 이어 적혀 있음
        if i + 1 < n and T[i, 0] == T[i + 1, 0] and T[i, 2] == T[i + 1, 1] and (tm is None or tm[i] == tm[i + 1]): F.append((*T[i], T[i + 1, 2])); i += 2
        else: F.append(tuple(T[i])); i += 1
    E = np.array(list({(min(a, b), max(a, b)) for f in F for a, b in zip(f, f[1:] + f[:1])})); val = np.bincount(E.ravel()); val = val[val > 0]
    return n, np.mean([len(f) == 4 for f in F]) * 100, np.mean(val != 4) * 100


if __name__ == '__main__':
    R = [{(p['id'], m.name): regular(m) for p in pickle.load(open(f, 'rb')) for m in p['meshes']} for f in sys.argv[1:3] or ['build/parts.pkl']]
    print(f"{'파츠':20s}" + '   삼각형  사각형칸  불규칙점' * len(R))
    for k in R[0]: print(f'{k[1]:22s}' + ''.join('%8d %7.0f%% %7.0f%%   ' % r[k] if k in r else '' for r in R))
