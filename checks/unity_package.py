"""유니티 묶음 검사: 파일 안 번호가 서로 맞는지, 다른 파일을 가리키는 GUID 가 있는지, 항목 구성이 실제 파일(참고본)과 같은지"""
import _path
import re, sys, tarfile
REF = 'build/unity-ref/'                                     # checks/unity_refs.sh 가 받아 두는 실제 유니티 파일
t = tarfile.open(sys.argv[1]); F = {}
for m in t.getmembers():
    g, k = m.name.split('/'); F.setdefault(g, {})[k] = t.extractfile(m).read().decode()
byname = {v['pathname']: (g, v) for g, v in F.items()}; print(len(F), '항목'); bad = 0
SDK = '67cc4cb7839cd3741b63733d5adf0442'


def docs(s):
    """{번호: (클래스, 항목 이름 순서, 본문)}"""
    out = {}
    for p in re.split(r'^--- ', s, flags=re.M)[1:]:
        h, b = p.split('\n', 1); c, i = re.match(r'!u!(\d+) &(-?\d+)', h).groups(); assert i not in out, i; out[i] = (int(c), [l.split(':')[0] for l in b.split('\n') if re.match(r'  \w', l)], b)
    return out


ref = {}
for n in ('FX.controller', 'VRCExpressionsMenu.asset', 'VRCExpressionParameters.asset'):
    for i, (c, k, b) in docs(open(REF + n).read()).items():
        s = re.search(r'm_Script: \{fileID: (-?\d+)', b); ref.setdefault((c, s and s[1]), k)
for i, (c, k, b) in docs(open(REF + 'BSTAnimation.anim').read()).items(): ref.setdefault((c, None), k)      # 유니티가 저장한 실제 표정 클립
for p, (g, v) in sorted(byname.items()):
    assert re.search(r'^guid: (\w+)$', v['asset.meta'], re.M)[1] == g and re.fullmatch('[0-9a-f]{32}', g), p
    if 'asset' not in v or p.endswith('.txt'): continue
    D = docs(v['asset']); main = re.search(r'mainObjectFileID: (\d+)', v['asset.meta'])[1]; assert main in D, p
    for i, (c, k, b) in D.items():
        for f, gg in re.findall(r'\{fileID: (-?\d+)(?:, guid: (\w+), type: \d)?\}', b):
            if gg and gg != SDK:
                if gg not in F or f not in docs(F[gg]['asset']): bad += 1; print(p, '없는 파일을 가리킴', gg)
            elif not gg and f != '0' and f not in D: bad += 1; print(p, i, '없는 번호', f)
        s = re.search(r'm_Script: \{fileID: (-?\d+)', b); r = ref.get((c, s and s[1]))
        if r is None: print(p, '참고본에 없는 종류', c); continue
        if k != r and not (c == 1102 and set(k) == set(r)): bad += 1; print(p, c, '항목 차이', [x for x in k if x not in r], [x for x in r if x not in k])
import human                                                 # 클립이 움직이는 변형이 모델에 정말 있는지, 유니티가 쓰는 이름 해시와 맞는지
import zlib
N = human.names('build/lite_atlas.pkl'); used = set()
for p, (g, v) in byname.items():
    if not p.endswith('.anim'): continue
    b = v['asset']; at = re.findall(r'attribute: blendShape\.(\S+)\n    path: (\S*)', b.split('m_EditorCurves')[0]); used |= {x for x, _ in at}
    h = re.findall(r'      path: (\d+)\n      attribute: (\d+)', b); ok = [(str(zlib.crc32(q.encode())), str(zlib.crc32(x.encode()))) for x, q in at]
    if h != ok: bad += 1; print(p, '이름 해시가 다름', h[:1], ok[:1])
print('클립이 쓰는 변형', len(used), '모델에 없는 것', used - N or '없음')
print('문제', bad)
c = docs(byname['Assets/WhaleMaid/Face/WhaleMaid_FX.controller'][1]['asset']); from collections import Counter; print(Counter(v[0] for v in c.values()))
