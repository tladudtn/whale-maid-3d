"""FX 컨트롤러 흉내: 매개변수의 모든 조합에서 가게 될 상태가 꼭 하나인지 (둘이면 두 표정 사이를 왔다 갔다 함), 우선순위가 설명과 같은지"""
import _path
import itertools, re, sys, unitypkg as U
s = U.files()['WhaleMaid_FX.controller']; D = {}
for p in re.split(r'^--- ', s, flags=re.M)[1:]:
    h, b = p.split('\n', 1); c, i = re.match(r'!u!(\d+) &(-?\d+)', h).groups(); D[i] = (int(c), b)
name = {i: re.search(r'm_Name: (.*)', b)[1] for i, (c, b) in D.items() if c == 1102}
face = next(b for c, b in D.values() if c == 1107 and 'm_Name: Face\n' in b); T = []
for i in re.findall(r'  - \{fileID: (\d+)\}', face.split('m_AnyStateTransitions:')[1].split('m_EntryTransitions')[0]):
    b = D[i][1]; T.append((name[re.search(r'm_DstState: \{fileID: (\d+)\}', b)[1]], [(int(m), p, float(v)) for m, p, v in re.findall(r'm_ConditionMode: (\d+)\n    m_ConditionEvent: (\S+)\n    m_EventTreshold: (\S+)', b)]))
ok = lambda q, c: all({1: q[p] != 0, 2: q[p] == 0, 3: q[p] > v, 4: q[p] < v, 6: q[p] == v, 7: q[p] != v}[m] for m, p, v in c)
lab = {n: k for n, k, *_ in U.FACES}; ges = {g: k for _, k, _, g, _ in U.FACES if g}; bad = 0; n = 0
for lock, fg, ft, l, r in itertools.product(range(10), (0, 1), (0, 1), range(8), range(8)):
    q = dict(FaceLock=lock, FaceGesture=fg, UserFaceTracking=ft, GestureLeft=l, GestureRight=r); go = {d for d, c in T if ok(q, c)}; n += 1
    want = lab[lock] if lock else 'Neutral' if not fg or ft else ges.get(r) or ges.get(l) or 'Neutral'
    if go != {want}: bad += 1; print(q, go, want) if bad < 6 else None
print('조합', n, '어긋남', bad, '| 전환', len(T))
# SDK 경고 'Write Defaults 를 끈 상태의 클립이 없거나 비었음': 상태마다 클립(섞는 상태는 그 안의 클립 모두)에 움직이는 값이 하나는 있어야 함
F = U.files(); clips = {U.guid(k): 'attribute:' in v for k, v in F.items() if k.endswith('.anim')}; empty = []
for i, (c, b) in D.items():
    if c != 1102 or 'm_WriteDefaultValues: 1' in b: continue
    m = re.search(r'm_Motion: \{fileID: (-?\d+)(?:, guid: (\w+))?', b); g = [m[2]] if m[2] else re.findall(r'm_Motion: \{fileID: 7400000, guid: (\w+)', D[m[1]][1]) if m[1] in D else []
    if not g or not all(clips.get(x) for x in g): empty.append(name[i])
print('상태', len(name), '빈 클립을 든 상태', empty or '없음')
