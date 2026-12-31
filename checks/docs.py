"""문서(CLAUDE.md, README.md, doc/. 예전 원본 old-doc/ 은 안 봄)가 지금 코드와 결과에 맞는지. python checks/docs.py
(1) 적힌 파일, 모듈의 함수와 값, 검사 이름, 링크가 실제로 있는지
(2) 적힌 숫자가 코드의 값, 검사 기준(checks/baseline)과 같은지. has(문서, 줄을 찾는 글, 그 줄에 있어야 하는 글…)
(3) 계산으로 꺼내기 어려운 값은 문서의 글과 코드의 글을 짝지어 둠. pair(문서, 문서의 글, 코드 파일, 코드의 글): 한쪽만 바뀌면 걸림
(4) README 의 그림이 지금 모델을 찍은 것인지. 그림 파일 속에 적어 둔 판 번호와 파츠별 삼각형 수로 봄 (tools/readme.py)
v5.5 까지는 눈으로만 맞춰서 옛 숫자가 스무 곳 넘게 남아 있었음. 순서: ./make.sh check → 기준을 남김(--save) → 이 검사 → 걸린 줄을 고침. 문서에 새 숫자를 적으면 여기에도 한 줄 더함"""
import _path
import ast, collections, glob, json, os, re, subprocess, sys
import numpy as np
from PIL import Image
import credit, run

DOCS = ['CLAUDE.md', 'README.md', 'LICENSE.md', *sorted(glob.glob('doc/*.md'))]; bad = []; count = 0
text = lambda f, _m={}: _m.get(f) or _m.setdefault(f, open(f, encoding='utf-8').read())
base = lambda n: text(f'checks/baseline/{n}.txt')


def say(d, line, *m): bad.append((d, line, ' '.join(map(str, m))))


# ---------------------------------------------------------------- (1) 이름
EXT = r'\.(?:py|js|mjs|cjs|cpp|rs|c|md|sh|json|npy|txt|glb|html|pkl|jpg|png|vrm|pmx|vmd|zip|blend|fbx|unitypackage|log)'
AT = ['', 'src/', 'src/cxx/', 'src/rust/', 'web/', 'web/preview/', 'checks/', 'tools/', 'doc/', 'data/', 'checks/baseline/']
MADE = re.compile(r'^(build|out)/|^(all|idle|walk|run|turn|wave|dance|curtsy|flip)\.vmd$|^(whale_maid\w*|model|model-csp|lab|parts|parts_raw|light|lite|cmp_all|cmp_d|overlay|strict|all_q|page)\.\w+$')      # 만들어지는 것: 저장소에 없음
ELSE = {'three.js', '읽어보기.txt', 'animations/LICENSE.txt', 'NOTICE.md', 'COPYING.md', 'LICENSE.txt', 'my.png'}      # 다른 프로그램이나 참고한 저장소의 이름, 예로 든 이름
GONE = set('_pinch GAP_W IN_D back_core back_dome RIB_SWAY Empty licenseUrl COPYING NOTICE HairSide1_L HairSide1 Tail1 _mmd _vrm fast_ c_0 c_1 tex_ rrggbb hairpin acc_hairpin checkout'.split())      # 옛 이름(지난 일로 적은 것), 만들어진 이름, 이름의 일부, guide.md 에서 예로 든 이름


def names():
    files = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'], capture_output=True, text=True).stdout.split('\n'); code = {f: text(f) for f in files if f.endswith(('.py', '.js', '.mjs', '.cjs', '.cpp', '.c', '.h', '.sh', '.html')) and os.path.exists(f)}
    words = set(re.findall(r'[A-Za-z_]\w*', '\n'.join(code.values()))); mod = {os.path.basename(f)[:-3]: set(re.findall(r'[A-Za-z_]\w*', s)) for f, s in code.items() if f.endswith('.py')}; checks = set(re.findall(r"^    '(\w+)':", text('checks/run.py'), re.M))
    for d in DOCS:
        for i, l in enumerate(text(d).split('\n'), 1):
            for p in set(re.findall(r'(?<![\w/.:-])((?:[\w-]+/)*[\w*<>.-]+' + EXT + r')\b', re.sub(r'https?://\S+', '', l))):
                if p in ELSE or MADE.search(p): continue
                g = re.sub(r'<[^>]*>', '*', p)
                if not any(glob.glob(b + g) for b in AT): say(d, i, '없는 파일', p)
            for q in re.findall(r'`([^`]+)`', re.sub(r'https?://\S+', '', l)):
                m = re.fullmatch(r'(\w+)\.([A-Za-z_]\w*)(?:\(.*\))?', q)
                if m and m[1] in mod and not re.search(EXT + '$', q) and m[2] not in mod[m[1]]: say(d, i, f'{m[1]}.py 에 없는 이름', q)
                for w in re.findall(r'[A-Za-z_]\w*', re.sub(r'#[0-9a-f]{6}\b|\S*' + EXT + r'\b', '', q), re.A):
                    if len(w) > 2 and w not in words and w not in GONE: say(d, i, '코드에 없는 이름', w, '<-', q[:80])
            for m in re.finditer(r'(?:make\.sh check|`check)((?: [a-z_]+)+)', l):
                for n in m[1].split():
                    if n not in checks and n not in run.GROUP: say(d, i, '없는 검사', n)
            for h in re.findall(r'\]\((?!http)([^)#]+)\)', l):
                if not os.path.exists(os.path.join(os.path.dirname(d), h)): say(d, i, '끊긴 링크', h)
    return checks


# ---------------------------------------------------------------- (2), (3) 숫자
def n(x, k=2):
    """문서에 적는 꼴의 숫자: .35, 1.5, 24, 97,938"""
    s = f'{float(x):,.{k}f}'; s = s.rstrip('0').rstrip('.') if '.' in s else s; return re.sub(r'^(-?)0\.', r'\1.', s)


def has(d, key, *want):
    global count
    L = [(i, l) for i, l in enumerate(text(d).split('\n'), 1) if key in l]
    if len(L) != 1: say(d, L[1][0] if L else 0, f'"{key}" 가 든 줄이 {len(L)}개 (하나여야 함)'); return
    for w in map(str, want):
        count += 1
        if w not in L[0][1].replace('**', ''): say(d, L[0][0], f'"{w}" 이어야 함:', L[0][1].strip()[:150])


def pair(d, a, f, b):
    global count; count += 1
    if a not in text(d): say(d, 0, f'이 글이 없음 (코드 {f} 의 "{b}" 와 짝): "{a}"')
    if b not in text(f): say(d, next((i for i, l in enumerate(text(d).split('\n'), 1) if a in l), 0), f'{f} 의 "{b}" 가 바뀜. 짝인 이 줄을 다시 볼 것: "{a}"')


def picture(f, ver, tri):
    global count; count += 1; s = Image.open(f).info.get('comment', b'').decode()
    if not s.startswith(f'v{ver} ') or dict(re.findall(r'(\w+) (\d[\d,]*)\b', s.split(' ', 1)[1])) != tri: say(f, 0, '옛 모델의 그림. python tools/readme.py 로 다시 만들 것')


def js(f, *k):
    """자바스크립트 파일의 class 앞에 적힌 상수들"""
    s = text(f); s = s[s.index('const SOFT'):s.index('export class')]; return json.loads(subprocess.run(['node', '-e', s + f'\nconsole.log(JSON.stringify({{{", ".join(k)}}}))'], capture_output=True, text=True, check=True).stdout)


def facts(checks):
    C, R, H, P, F, N, T = 'CLAUDE.md', 'README.md', 'doc/hair.md', 'doc/physics.md', 'doc/reference.md', 'doc/next.md', 'doc/pitfalls.md'; V, K = credit.VER, len(checks); num = lambda s: [float(x.replace(',', '')) for x in re.findall(r'-?\d+(?:,\d{3})*(?:\.\d+)?', s)]
    rows = lambda b, k='': [l for l in base(b).split('\n') if l.startswith(k) and l]; row = lambda b, k: (rows(b, k) or [''])[0]
    # 판 번호, 검사 수, 삼각형
    has(C, '지금 판은', f'v{V}'); has(C, ' 기준 값', f'v{V} 기준 값'); has(R, '# 고래 메이드 3D 모델 (', f'(v{V})'); has(R, '| `checks/` |', f'검사 {K}가지', f'v{V} 의 결과'); has(C, '| `./make.sh check [이름]` |', f'검사 {K}가지')
    if f'v{V} 의 결과' not in text('checks/run.py'): say('checks/run.py', 1, f'머리말의 판 번호가 v{V} 이 아님')
    tot = rows('closed', 'build/'); tri = [int(num(l.split('삼각형')[1])[0]) for l in tot]; mesh = int(num(tot[0].split('메시')[1])[0]); has(C, '| 삼각형 |', *(f'{t:,}' for t in tri)); has(C, '로 파츠', f'메시 {mesh}개'); has(T, '| 옷 부품이 너무 많음 |', f'({mesh}개)'); has('doc/history.md', f'| v{V} |', *(f'{a} {t:,}' for a, t in zip(('웹', 'MMD', 'VRChat'), tri)))
    for k, t in zip(('| 웹 뷰어', '| MMD | `out/', '| VRChat | `out/'), tri): has(R, k, f'{t:,}')
    web, _, vrc = [dict(re.findall(r'(\w+) (\d[\d,]*)\b', l.split(':')[1])) for l in rows('closed', '   파츠별')]; has(N, '지금 면이 많은 파츠(웹)', *(f'{a} {web[k]}' for a, k in (('몸·속바지', 'base'), ('뒷머리', 'hairBack'), ('원피스', 'dress'), ('앞치마·벨트', 'apron'), ('얼굴·목', 'face')))); has(N, 'Excellent(3.2만 이하)까지', f'{tri[2]:,}개', *(f'{a} {vrc[k]}' for a, k in (('몸', 'base'), ('원피스', 'dress'), ('뒷머리', 'hairBack'), ('앞치마', 'apron'))))
    for f in ('doc/views.jpg', 'doc/wires.jpg'): picture(f, V, web)
    D = [num(l.split('|', 1)[1].replace('99%', '')) for l in rows('thin', 'build/')]; has(C, '| 정밀 모델과의 거리', *(f'{n(d[0], 3)} / {n(d[1])}px' for d in D)); has(C, '| 기본 자세에서 비집고', ' | '.join(str(int(d[2])) for d in D[:2]) + f' | {int(D[2][2])}')
    # 삼면도와의 겹침, 윤곽, 눈·입·턱
    U = [num(l)[:3] for k in ('front', 'side', 'back') for l in rows('views', k + ' 겹침')]; has(C, '삼면도 겹침(IoU)', *(f'{a} {n(u[0], 3)}' for a, u in zip(('앞', '옆', '뒤'), U))); has(C, '그래서 뒤쪽 겹침(IoU', f'(IoU {n(U[2][0], 3)})'); has(F, '| IoU (', ' | '.join(f'{u[0]:.3f}' for u in U)); has(F, '| 원본만 / 모델만 |', ' | '.join(f'{n(u[1], 3)} / {n(u[2], 3)}' for u in U))
    for k, a in (('front', '| 정면 | '), ('side', '| 측면 앞 끝 d | '), ('back', '| 후면 | ')):
        q = dict(re.findall(r'(y\d+) (\d+→\d+)', row('views', k + ' 윤곽'))); w = ' | '.join(q.get(y, '') for y in ('y150', 'y205', 'y262', 'y336', 'y400', 'y500', 'y600', 'y700', 'y850')); has(F, a + q['y150'][:3], re.sub(r'\| +\|', '| |', w).strip(' |'))
    q = lambda k: row('views', k).split()[-1]; chin = num(row('views', '턱 끝')); has(F, '| 최대 차이 |', f"{q('왼눈 눈동자')} / {q('오른눈 눈동자')}px", f"{q('왼눈 속눈썹')} / {q('오른눈 속눈썹')}px", f"{q('입')}px", f'{abs(chin[0] - chin[1]):.1f}px', q('등신'))
    # 검사 결과: 뚫림, 흔들림
    tail = [int(num(rows(f'tail_{k}', '뚫린 장면 합계')[0])[0]) for k in ('web', 'mmd', 'vrm')]; hair = [int(num(rows(f'hair_{k}', '뚫린 장면 합계')[0])[0]) for k in ('web', 'mmd', 'vrm')]; side = [sum(int(re.search(r'뚫린 장면 (\d+)', l)[1]) for l in rows(f'hair_{k}') if '옆머리' in l) for k in ('web', 'mmd', 'vrm')]
    rib = [ast.literal_eval(rows(f'ribbon_{k}', '합계 ')[0][3:]) for k in ('web', 'mmd', 'vrm')]; r = [[(q[k].split()[0], q[k].split('최대 ')[1]) for k in ('허리 꼬리', '허리 고리')] for q in rib]; leg = [int(x) for x in num(row('legs_vrm', '합계'))]; vs = lambda t: re.sub(r'\.0px$', 'px', t)
    has(C, '꼬리가 치마를 스치는 장면', f'웹 {tail[0]}, MMD {tail[1]}, VRChat {tail[2]}'); has(C, '- 움직일 때 허리 리본이', f'웹 꼬리 {r[0][0][0]}·고리 {r[0][1][0]}', f'MMD 꼬리 {r[1][0][0]}·고리 {r[1][1][0]}', f'VRChat 꼬리 {r[2][0][0]}(최대 {vs(r[2][0][1])})·고리 {r[2][1][0]}')
    has(C, '- 움직일 때 옆머리가', f'`hair_web` {hair[0]}', f'`hair_mmd` {hair[1]}(그중 옆머리 {side[1]})', f'`hair_vrm` {hair[2]}(그중 옆머리 {side[2]})'); has(C, '- VRChat 판은 웹보다 뼈가 적다', f'({leg[2]}/{leg[0]} 장면)')
    has(P, '| 꼬리-치마 뚫린 장면 |', '| ' + ' | '.join(map(str, tail)) + ' |'); has(P, '| 머리카락-옷 뚫린 장면.', '| ' + ' | '.join(f'{a} ({b})' for a, b in zip(hair, side)) + ' |')
    has(P, '| 허리 리본 꼬리 / 고리 (최대 깊이) |', *(' / '.join(t[0].split('/')[0] for t in q) for q in r)); has(P, '| 앉거나 걸을 때 다리가', f'| {leg[1]} |'); has(P, '| 안감이 겉감 밖으로', f'| {leg[2]} (')
    S = base('sway'); sw = {k: [f'{x:.0f}' for x in num(re.sub(r'/\d+', '', row('sway', '  ' + k)))] for k in ('walk', 'run', 'turn')}; lim = {k: re.findall(r'/(\d+)', row('sway', '  ' + k)) for k in sw}; one = lambda k: num(next(l for l in S.split('\n') if k in l))[0]; tl = [num(l)[0] for l in S.split('[꼬리')[1].split('[리본')[0].split('\n')[1:5] if l.strip()]
    for k, a in (('walk', '| 걷기 머리 '), ('run', '| 달리기 | '), ('turn', '| 돌기 | ')): has(P, a + ('' if k == 'walk' else sw[k][0] + ' / ' + sw[k][1] + ' / ' + sw[k][2]), ' / '.join(sw[k][:5]) + 'px', ' / '.join(lim[k][:5]))
    has(P, '| 꼬리 서 있기 / 걷기', ' / '.join(f'{x:.0f}' for x in tl[:4]) + 'px'); sk = one('치마 리본'); has(P, '| 허리 리본 고리·매듭 / 꼬리, 치마 리본 |', f"{n(one('고리·매듭'), 1)} / {n(one('허리 리본 꼬리'), 1)} / {sk:.0f}%")
    for d, k in ((C, '- 치마 앞의 작은 리본은'), (N, '- 치마 앞의 작은 리본 둘은'), (P, '- 치마 리본: 흔들림 뼈가 없고')): has(d, k, f'최대 {sk:.0f}%')
    q = row('limbs', 'dance'); g = lambda k: (re.search(k + r' (\d+)장면', q) or [0, '0'])[1]; has(N, '- 춤에서 손이 치마를', f"치마를 {g('손-치마')}장면", f"앞머리를 {g('소매-앞머리')}장면", f"{num(q)[0]:.0f}장면 가운데")
    # 예전 판보다 나빠진 채로 남은 것
    hit = lambda k, w, c='': sum(int(re.search(r'뚫린 장면 (\d+)', l)[1]) for l in rows(f'hair_{k}', c) if re.search(r'\b' + w + ':', l)); fold = num(row('shoulder', 'build/parts.pkl dress').split('위45')[1]); face = num(row('fold', '  화남+ou'))[0]
    has(C, '- 예전 판보다 나빠진 채로 남은 것', f'→ {face:.1f}px²', f"→ {hit('vrm', '리본', 'twist')}/80)", f'→ {fold[0]:.0f}, 위 80도 1873 → {fold[2]:.0f})', f"→ {hit('mmd', '리본')})", f"→ {hit('vrm', '옆머리', 'twist')}/80)", f"→ {rib[0]['치마 리본 왼'].split()[0]})", f'→ {tl[2]:.0f}px', f'34 → {r[2][0][0]}, 대신 깊이는 4.6 → {vs(r[2][0][1])}')
    # 빠른 동작 (checks/skirt.py)
    for b, a in (('fast_web', '웹'), ('fast_mmd', 'MMD'), ('fast_vrm', 'VRChat')):
        for c, w in (('flip', '백덤블링'), ('run', '달리기')):
            q = re.match(r'\w+ +(\d+)장면  다리가 치마를 뚫음 (\d+)  꼬리가 치마를 뚫음 (\d+) \((\d+)px\)  허리 리본이 파고듦 (\d+) \((\d+)px\)  다리가 꼬리 속에 (\d+)px \(평균 ([\d.]+)\)(?:  치마 벌어짐 (\d+)도)?', row(b, c)).groups(); f = lambda x, d: f'{x} ({d}px)' if x != '0' else '0'
            has(P, f'| {a} {w} ', f'({q[0]})', f'→ {q[1]} |', f'→ {f(q[2], q[3])} |', f'→ {f(q[4], q[5])} |', f'→ {q[6]}px ({q[7]})', *([f'→ {q[8]}도'] if q[8] else []))
    # 두상과 머리카락의 간격
    G = lambda k: [num(row('hairgap', f'웹      간격 {a}').split(k)[1])[0] for a in ('이마', '정수리', '옆', '뒤통수')]; has(H, '| 간격 중앙값:', ' / '.join(f'{x:.1f}' for x in G('중앙'))); has(H, '| 간격 95%:', ' / '.join(f'{x:.1f}' for x in G('95%'))); up = re.findall(r'y\d+ ([\d.]+)', row('hairgap', '웹      이마 띄움')); has(H, '| 이마 띄움 y160', ' / '.join(up)); has(H, '원본 그림(49px)보다 덜 나온 것', f'y 200 에서 {up[2]}px'); has(F, '| 앞머리가 그림보다 뒤', f'이마 띄움 {up[2]}px')
    g = lambda k, w: [re.search(w + r' +(\d+)px²', row('hairgap', f'{a:6s} {k}'))[1] for a in ('웹', 'MMD', 'VRChat')]; has(H, '| 비침 (px²', ' / '.join(g('비침', '비침'))); has(H, '| 뚫음 (px²', ' / '.join(g('비침', '뚫음'))); has(H, '| 속 조각 (px²', ' / '.join(g('속 조각', '속 조각')))
    # 성능 등급
    k = {l[:20].strip(): num(l[20:]) for l in rows('rank') if '까지' in l}; q = [k[a] for a in ('PhysBone 컴포넌트', 'PhysBone 이 움직이는 뼈', 'PhysBone 충돌체', 'PhysBone 충돌 검사')]; has(C, '**VRChat 판은 PC 성능 등급 Good', *(f'{a} {x[0]:.0f}/{x[1]:.0f}' for a, x in zip(('PhysBone', '움직이는 뼈', '충돌체', '충돌 검사'), q)))
    for a, x in zip(('| PhysBone 컴포넌트 |', '| 움직이는 뼈 (Tr', '| 충돌체 |', '| 충돌 검사 (Col'), q): has(P, a, f'| {x[0]:.0f} | {x[1]:.0f} |')


def constants():
    """코드에 적힌 값"""
    import body, face, geo, hair, lean, outfit, rig, slim
    P, H, F, C = 'doc/physics.md', 'doc/hair.md', 'doc/reference.md', 'CLAUDE.md'; J = js('web/rig.js', *'SOFT LOCKS BOND FRINGE GUARD SLIDE HANG TAIL TALL LOOP TAILS SIDE BEND EASE WITH AIR PULL UNDER DODGE CLEAR WIND'.split()); L = lambda a, k=2: ', '.join(n(x, k) for x in a); neg = lambda s: s.replace('-', '−')
    has(P, '`hair [30', *(f'`{k} [{L(J["SOFT"][k])}]`' for k in ('hair', 'skirt', 'ear')))
    a = list(zip(*J['LOCKS'])); has(P, '| `LOCKS` |', '힘 ×' + L(a[0]), '저항 ' + L(a[1]), '×' + L(a[2])); has(P, '| `BOND` |', f"꼬리 {n(J['BOND']['tail'])}, 머리카락 {n(J['BOND']['hair'])}, 앞머리 {n(J['BOND']['bang'])}")
    has(P, '| `HANG` |', *(f"{a} {L(J['HANG'][k])}" for a, k in (('뒷머리', 'hair'), ('옆머리', 'strand'), ('앞머리', 'bang'), ('구레나룻 위쪽', 'sidelock')))); g = lambda q: ', '.join(f'{n(a)}/{n(b)}/{n(c)}/{n(d)}°/{n(e)}°' for a, b, c, d, e in q); has(P, '| `FRINGE`, `GUARD`, `SLIDE` |', g(J['FRINGE']['bang']), g(J['FRINGE']['sidelock']), f"· {n(J['GUARD'])} · {n(J['SLIDE'])}")
    has(P, '| `TAIL` |', ', '.join(f'{n(a)}/{n(b)}/{n(d)}°' for a, b, c, d in J['TAIL'])); has(P, '| `TALL` |', f"[{L(J['TALL'])}]"); has(P, '| `WITH` |', *(f"{a} {n(J['WITH'][k])}" for a, k in (('머리', 'hair'), ('앞머리', 'bang'), ('리본', 'ribbon'), ('치마', 'skirt'), ('꼬리', 'tail'), ('귀', 'ear')))); has(P, '| `WIND` |', *(f"{a} {n(J['WIND'][k])}" for a, k in (('머리', 'hair'), ('앞머리', 'bang'), ('리본', 'ribbon'), ('치마', 'skirt'), ('꼬리', 'tail'), ('귀', 'ear'))))
    q = lambda a: f'[{n(a[0])}, {n(a[1])}, {n(a[2])}°]'; has(P, '| `LOOP`, `TAILS`, `SIDE` |', q(J['LOOP']), ', '.join(map(q, J['TAILS'])), f"· {n(J['SIDE'])}"); has(P, '| `BEND`, `EASE` |', ', '.join('[' + ','.join(map(n, b)) + ']' for b in J['BEND']), f"· {n(J['EASE'])}")
    has(P, '| `AIR` |', *(f'{a} {L(J["AIR"][k])}' for a, k in (('치마', 'skirt'), ('꼬리', 'tail')))); has(P, '| `PULL` |', L(J['PULL'])); has(P, '| `UNDER` |', f"| {J['UNDER']:.2f} |".replace('0.', '.')); has(P, '| `DODGE`, `CLEAR` |', neg(L(J['DODGE'])), f"· {n(J['CLEAR'])}")
    W = 'web/rig.js'
    for a, b in (('`k` .36, .44, .85, 1 · `w` .34, .40, .60, .68 (옆머리 `w` .48, 바보털 .6)', "k = m ? [0.36, 0.44, 0.85, 1][+m[1]] : 1"), ('`w` .34, .40, .60, .68 (옆머리 `w` .48, 바보털 .6)', "w = m ? [0.34, 0.40, 0.60, 0.68][+m[1]] : side ? 0.48 : 0.6"), ('뒷머리는 1~5번째, 옆머리는 2~5번째, 바보털은 2~4번째', 'LOCKS[j[1] - (m ? 1 : 0)]'), ('가슴 .60, 목 .52, 머리 공 .90, 허리 리본 매듭 .42·꼬리 마디 .28~.40', "hair: [[I.spine, I.chest, 0.60], [I.chest, I.neck, 0.52], [I.head, I.head, 0.90, new THREE.Vector3(0, 0.95, -0.16)], [I.bow0, I.bow0, 0.42,"),
                 ('위팔 .27·아래팔 .25·손 .16', "this.id['elbow' + q], 0.27], [this.id['elbow' + q], this.id['hand' + q], 0.25], [this.id['hand' + q], this.id['middle1' + q], 0.16]"), ('꼬리 .58/.78/.82, 아래팔 .24, 손 .19', "[[I.tail1, I.tail2, 0.58], [I.tail2, I.tail3, 0.78], [I.tail3, I.tail4, 0.82]].concat(['.L', '.R'].flatMap((s) => [[I['elbow' + s], I['hand' + s], 0.24], [I['hand' + s], I['middle2' + s], 0.19]]))"),
                 ('허벅지 .43/.45, 종아리 .40/.33, 구두 .33/.30', "0.43, 0.45, 5], [I['knee' + s], I['foot' + s], 0.40, 0.33, 4], [I['foot' + s], I['toe' + s], 0.33, 0.30, 2]"), ('종아리 .29, 구두 .33', "[[I['knee' + s], I['foot' + s], 0.29, 4], [I['foot' + s], I['toe' + s], 0.33, 2]]"), ('(`lift`, 여유 `gap` .36)', 'gap = 0.36'), ('마디 길이의 16% 까지만', 'm = len * 0.16'), ('(.6 라디안 넘게)만', 'Math.min(by, 2 * by - 0.6)'), ('한 화면에 최대 5번', 'STEP * 5'), ('`STEP = 1/60`', 'const STEP = 1 / 60')): pair(P, a, W, b)
    has(P, '- 사슬 9개, 마디 3개.', f'[{L(rig.SKIRT_A)}]'); pair(P, '벨트에 붙어 함께 돎 (따로 안 돎, `rig.BOW_TIE` = 0)', 'src/rig.py', 'BOW_TIE = 0.0'); has('doc/skinning.md', '| 몸과 옷의 비틀림 |', 'y {} → {}'.format(*rig.Skin.TURN_Y)); has('doc/skinning.md', '예전에는 허리 → 가슴으로', f'벨트(y {outfit.BELT[0][0]:.0f}~{outfit.BELT[-1][0]:.0f})')
    for r in lean.SPRINGS: a = {'Skirt': '치마', 'WaistRibbon': '허리 리본 꼬리', 'HairBack': '뒷머리와 바보털', 'Tail': '꼬리'}.get(r[0], '옆머리 좌우'); has(P, f'| {a} (`', f'{r[2]:.1f} / {n(r[3])} / {n(r[4])} / {n(r[5])}')
    pair(P, '(v5.3 에서 90px, 지금 104px)', 'src/lean.py', "'꼬리': ('tail1', (0, 640, 870), 104)"); pair(P, '넓게(높이의 12~90%)', 'src/lean.py', 'SKIRT_BEND = (.12, .90)')
    X = 'src/pmx.py'
    for a, b in (('앞 36/22/20도, 옆(110도 사슬) 24/14/10, 뒤 20/12/10', '((36, 22, 20) if abs(a) < 90 else (24, 14, 10) if abs(a) < 140 else (20, 12, 10))[i - 1]'), ('마디마다 1.0 / .8 / .6, 뒤쪽 세 사슬은 그 8할', 'mass=[1.0, .8, .6][i - 1] * (.8 if rear else 1)'), ('꼬리 질량 .16/.12/.09, 고리 .12', 'mass=[.16, .12, .09][i]'), ('꼬리 굵기의 1.265배', 'ball=[1.265 * float(body.TAIL_R('), ('작게(5/3/2/2/2도)', '((5, 10), (3, 9), (2, 9), (2, 9), (2, 9))')): pair(P, a, X, b)
    for a, b in (('물리를 4초 돌려', 'b.step(4)'), ('최대 5번, 잰 값의 80%(`KEEP`)', 'KEEP = .8'), ('최대 5번, 잰 값의', 'for it in range(5)'), ('평균 처짐이 .8° 넘게', 'if mean > .8')): pair(P, a, 'src/sagfit.py', b)
    pair(P, '1/120초 비켜 세운다', 'src/mmdview.py', 'self.step(1 / 120, 1 / 120)'); pair(P, '걷기 .16, 달리기 .75', 'src/motion.py', "wind=.16"); pair(P, '걷기 .16, 달리기 .75', 'src/motion.py', "wind=.75")
    pair('doc/skinning.md', '`KNEE` (752,790)→(730,812), `ANKLE` (884,906)→(874,910)', 'src/rig.py', 'ELBOW, KNEE, ANKLE = .19, (730, 812), (874, 910)')
    # 머리카락
    B = 'src/backhair.py'; R = 'src/hair.py'; has(H, '| 돔(정수리', f'최대 {hair._W[:, 0].max():.0f}'); c = [getattr(__import__('backhair'), k)[-1][1] for k in ('C0', 'C1', 'C2', 'C3')]; has(H, '| 속 가닥 7 (`c_`)', f'y {min(c)}~{max(c)} 에서')
    for a, b in (('| 31 | 27 | 23.5 | 21.5 | 20.5 | 17.5 | 13 | 10 |', '(140, 31), (160, 27), (180, 23.5), (200, 21.5), (215, 20.5), (235, 17.5), (262, 13), (290, 10)'), ('| 30 | 25 | 18 | 12 | 7 | 4.4 |', '(140, 30), (172, 25), (196, 18), (214, 12), (230, 7), (248, 4.4)'), ('두상·목 겉에서 5.4px → 끝 2.3px', 'tip = 2.3'), ('뒤 가운데에서 ±102도, 뾰족한 끝 9개', 'nt, k, lim, ax = 9, 4, 102.0'), ('앞머리 면보다 5.6px 안 → 두상 + 2.7px', '(R - 5.6) * (1 - smooth(.25, 1, s)) + (F + 2.7)'), ('웹 4.8 / MMD 6.5 / VRChat 8.5px 이상', '4.8 if DETAIL >= 1 else 6.5 if DETAIL >= .45 else 8.5'), ('`AHOGE_D` = 841 + (c − 812)×0.9', '841.0 + (np.asarray(c, float) - 812.0) * .9'), ('y 226~292 에서 돔에서', 'smooth(226, 292, y)')): pair(H, a, R, b)
    for a, b in (('겉 3.6px, 속 2.2px', 'np.where(h > 0, 3.6, 2.2)'), ('`sheet()` 에서 10.5px 안쪽, y 300 부터', "off=-10.5, y0=k.pop('y0', 300.0)"), ('두상 속 y 246 에서', 'y0=246.0'), ('웹 1.2 / MMD 1.5 / VRChat 1.9px 안쪽, y 372 → 430 에서 서서히 4px 더', '(1.2, 1.5, 1.9)[lod] + 4.0 * smooth(372, 430, Y)'), ('1.8px 더 넣음 (`sink`)', 'sink=dict(vrc=1.8)')): pair(H, a, B, b)
    # 원본에서 잰 자리
    top = lambda a: a[a[:, 0].argmax()]; f, b = top(np.asarray(face._front)), top(np.asarray(face._prof_b)); y = np.linspace(200, 600, 4001); D = body.TAIL_C; r = np.linspace(0, 1, 2001)
    for a, *w in (('| 머리카락 정수리 |', f'y {hair._W[0, 1]:.0f}~{geo.HAIR_TOP:.0f}'), ('| 두상 꼭대기 / 턱 |', f'y {face.Y0} / {geo.CHIN:.0f}'), ('| 눈 가운데 |', f'({face.EYE_O[0]:.0f}, {face.EYE_O[1]})'), ('| 입 (다문 선) |', f'x {face.LIPS[0][0]}~{face.LIPS[-1][0]}, y {min(p[1] for p in face.LIPS)}~{max(p[1] for p in face.LIPS)}'), ('| 얼굴 반폭 |', f'최대 {f[0]:.1f} (y {f[1]:.0f})'), ('| 뒤통수 가장 뒤 |', f'd {b[0]:.1f} (y {b[1]:.0f})'), ('| 어깨(진동둘레) |', f'y {body.ARM_O[0]:.0f}, 안쪽 끝 반폭 {body.ARM_O[5]}'),
                  ('| 치마 끝 |', *(f'{a} {float(outfit.hem_y(np.radians(q))):.0f}' for a, q in (('앞', 0), ('옆', 90), ('뒤', 180)))), ('| 허리 뒤 리본 |', f'y {outfit.BOW[1]}, d {outfit.BOW[2]:.0f}'), ('| 다리 중심 |', f'±{body.FX:.0f}'), ('| 발 / 구두 바닥 |', f'y {body.FOOT} / {geo.SOLE:.0f}'), ('| 긴 머리 반폭 / 뒤 끝 |', f'최대 {hair.EX(y).max():.0f} (y {y[hair.EX(y).argmax()]:.0f}) / d {hair.EB(y).max():.0f} (y {y[hair.EB(y).argmax()]:.0f})'), ('| 꼬리 | (y', f'(y {D[0][1]:.0f}, d {D[0][2]:.0f}) → ({D[-1][1]:.0f}, {D[-1][2]:.0f}), 최대 반지름 {float(body.TAIL_R(r).max()):.1f}'), ('| 등신 | (945', f'= {geo.HEADS:g} |'), ('| 손가락 길이', ' / '.join(n(body.FINGERS[k][1]) for k in ('index', 'middle', 'ring', 'little')), f'길이 ×{body.LONGH}, 손 ×{body.HAND_K}')): has(F, a, *w)
    has(C, '- 줄인 뒤 비집고 나온 자리는', *(f'{a} {n(slim.PUSH[k] * 100)}px' for a, k in (('웹', 'web'), ('MMD', 'mmd'), ('VRChat', 'vrc'))))


if __name__ == '__main__':
    c = names(); facts(c); constants()
    for d, i, m in sorted(bad): print(f'{d}:{i}  {m}')
    print(f'문서 {len(DOCS)}개, 맞춰 본 숫자 {count}'); print('문서 이상 없음' if not bad else f'문서에 고칠 곳 {len(bad)}')
