"""직접 쓴 PMX 읽기: 형식대로 끝까지 읽히는지, 번호가 범위 안인지, 닫힌 메시인지 검사"""
import _path
import os, struct, sys
import numpy as np
class R:
    def __init__(s, b): s.b, s.p = b, 0
    def u(s, f):
        f = '<' + f; r = struct.unpack_from(f, s.b, s.p); s.p += struct.calcsize(f); return r if len(r) > 1 else r[0]
    def t(s): n = s.u('i'); x = s.b[s.p:s.p + n].decode('utf-16-le'); s.p += n; return x
def read(path):
    r = R(open(path, 'rb').read()); assert r.b[:4] == b'PMX ' ; r.p = 4; assert r.u('f') == 2.0 and r.u('B') == 8
    enc, auv, vs, ts, ms, bs, os_, rs = r.u('8B'); assert enc == 0
    U = {1: 'B', 2: 'H', 4: 'i'}; I = {1: 'b', 2: 'h', 4: 'i'}
    d = dict(name=[r.t() for _ in range(4)]); V = []
    for _ in range(r.u('i')):
        a = r.u('8f'); k = r.u('B'); n = {0: 1, 1: 2, 2: 4}[k]; bi = r.u(f'{n}' + I[bs]); bi = bi if n > 1 else (bi,)
        w = (1.0,) if k == 0 else (lambda x: (x, 1 - x))(r.u('f')) if k == 1 else r.u('4f'); V.append((a, bi, w, r.u('f')))
    n = r.u('i'); d['F'] = np.frombuffer(r.b, '<' + {2: 'u2', 4: 'i4'}[vs], n, r.p).reshape(-1, 3).astype(int); r.p += n * vs
    d['tex'] = [r.t() for _ in range(r.u('i'))]; M = []
    for _ in range(r.u('i')):
        x = dict(jp=r.t(), en=r.t(), dif=r.u('4f'), spec=r.u('4f'), amb=r.u('3f'), flag=r.u('B'), edge=r.u('5f'), tex=r.u(I[ts]), sph=r.u(I[ts]), mode=r.u('B')); sh = r.u('B'); x['toon'] = r.u('B' if sh else I[ts]); r.t(); x['n'] = r.u('i'); M.append(x)
    d['V'], d['M'] = V, M; B = []
    for _ in range(r.u('i')):
        b = dict(jp=r.t(), en=r.t(), pos=r.u('3f'), parent=r.u(I[bs]), level=r.u('i'), fl=r.u('H')); f = b['fl']
        b['tail'] = r.u(I[bs]) if f & 1 else r.u('3f')
        if f & 0x300: b['give'] = (r.u(I[bs]), r.u('f'))
        if f & 0x400: b['axis'] = r.u('3f')
        if f & 0x20: b['ik'] = (r.u(I[bs]), r.u('i'), r.u('f'), [(r.u(I[bs]), r.u('6f') if r.u('B') else None) for _ in range(r.u('i'))])
        B.append(b)
    d['B'] = B; O = []
    for _ in range(r.u('i')):
        jp, en, pn, ty = r.t(), r.t(), r.u('B'), r.u('B'); k = r.u('i'); O.append((jp, pn, ty, [(r.u(U[vs]), r.u('3f')) if ty == 1 else (r.u(I[ms]), r.u('B'), r.u('28f')) for _ in range(k)]))
    d['O'] = O; d['G'] = [(r.t(), r.t(), r.u('B'), [(lambda t: (t, r.u(I[os_] if t else I[bs])))(r.u('B')) for _ in range(r.u('i'))]) for _ in range(r.u('i'))]
    d['R'] = [dict(jp=r.t(), en=r.t(), bone=r.u(I[bs]), group=r.u('B'), mask=r.u('H'), shape=r.u('B'), f=r.u('14f'), kind=r.u('B')) for _ in range(r.u('i'))]
    d['J'] = [dict(jp=r.t(), en=r.t(), ty=r.u('B'), a=r.u(I[rs]), b=r.u(I[rs]), f=r.u('24f')) for _ in range(r.u('i'))]
    assert r.p == len(r.b), f'남은 바이트 {len(r.b) - r.p}'; return d
if __name__ == '__main__':
    p = sys.argv[1]; d = read(p); V = np.array([v[0] for v in d['V']]); n, nb = len(V), len(d['B']); F = d['F']; name = [b['jp'] for b in d['B']]
    bad = []
    if F.min() < 0 or F.max() >= n: bad.append('면 번호')
    if sum(m['n'] for m in d['M']) != F.size: bad.append('재질별 면 수')
    if any(not 0 <= i < nb for v in d['V'] for i in v[1]): bad.append('뼈 번호')
    if any(b['parent'] >= i for i, b in enumerate(d['B'])): bad.append('부모 순서')
    if any(not 0 <= m[k] < len(d['tex']) for m in d['M'] for k in ('tex', 'toon')): bad.append('그림 번호')
    if any(not os.path.exists(os.path.join(os.path.dirname(p), t.replace('\\', '/'))) for t in d['tex']): bad.append('그림 파일')
    if any(not 0 <= j[k] < len(d['R']) for j in d['J'] for k in 'ab'): bad.append('조인트')
    if len(set(name)) != nb: bad.append('뼈 이름 겹침')
    if any(len(b['jp'].encode('shift_jis')) > 15 for b in d['B']) or any(len(o[0].encode('shift_jis')) > 15 for o in d['O']): bad.append('이름 15바이트 초과: ' + ' '.join(x for x in name + [o[0] for o in d['O']] if len(x.encode('shift_jis')) > 15))
    S = np.array([sum(v[2]) for v in d['V']]); L = np.linalg.norm(V[:, 3:6], axis=1)
    k = np.round(V[:, :3] * 20000 / 2.378).astype(np.int64); inv = np.unique(k, axis=0, return_inverse=True)[1].reshape(-1); f = inv[F]; f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    c = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0, return_counts=True)[1]
    at = {b['jp']: np.array(b['pos']) for b in d['B']}; e = at['左ひじ'] - at['左腕']
    print(d['name'][:2], f"점 {n} 면 {len(F)} 재질 {len(d['M'])} 뼈 {nb} 표정 {len(d['O'])} 강체 {len(d['R'])} 조인트 {len(d['J'])}")
    print('문제', bad, '| 열린 변', int((c == 1).sum()), '홀수 변', int((c % 2).sum()), '| 가중치 합', S.min().round(4), S.max().round(4), '| 법선', L.min().round(3), L.max().round(3), '| 키', V[:, 1].max().round(2), '| 팔 각도', np.degrees(np.arctan2(-e[1], e[0])).round(1))
