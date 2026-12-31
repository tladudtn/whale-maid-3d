"""검사를 한꺼번에 돌리고 기준(checks/baseline = v5.6 의 결과)과 달라진 줄만 보여 줌. 전체 결과는 build/check/<이름>.txt
python checks/run.py                모두
python checks/run.py closed page    고른 것만
python checks/run.py web            웹 판만 보는 것 (고치는 동안)
python checks/run.py --save [이름]   지금 결과를 새 기준으로 (모양을 일부러 바꿔 숫자가 달라졌을 때)
'실패'는 반드시 고쳐야 하는 것이고, '달라짐'은 나빠졌는지 직접 판단할 것
읽는 파일과 코드가 지난번과 같은 검사는 돌리지 않고 그 결과를 씀. MEMO=0 을 앞에 붙이면 모두 다시 돌림"""
import _path
import here
import memo
import os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

PY = sys.executable; W = 'build/check'; BASE = 'checks/baseline'
py = lambda s: [PY, *s.split()]
CHECKS = {                                                   # 이름: (설명, 명령들, 꼭 지켜야 하는 것: 결과에 있어야 하는 글(정규식, 몇 번) 또는 있으면 안 되는 글)
    'closed': ('닫힌 메시', [py('checks/closed.py')], [(r'열린 메시 \[\]', 3)], None),
    'thin': ('줄인 세 판: 좌우 손가락, 밑단 프릴, 정밀 모델과의 거리', [py('checks/thin.py'), py('tools/slimcheck.py')], [(r'^줄인 판 이상 없음$', 1)], None),
    'eyes': ('눈 메시의 칸과 가운데 정렬', [py('checks/eyes.py')], [(r'^눈 격자 기준 안$', 1)], None),
    'valid': ('GLB, VRM 형식', [['node', 'checks/validate.cjs', 'build/whale_maid.vrm', 'out/whale_maid_v4.glb']], [(r'errors 0 ', 2)], None),
    'pmx': ('PMX 형식', [py('checks/pmx_read.py build/pmx/whale_maid.pmx')], [(r'문제 \[\] \| 열린 변 0 홀수 변 0', 1)], None),
    'inside': ('뒤집혀 보이는 면', [py('checks/inside.py')], [], None),
    'fold': ('표정을 겹쳤을 때 얼굴 접힘', [['env', 'TRACK=1', 'DETAIL=0.32', *py('checks/face_fold.py')]], [], None),
    'shoulder': ('팔을 들 때 어깨 접힘', [py('checks/foldover.py')], [], None),
    'views': ('삼면도와 겹침, 윤곽 폭, 눈·입·턱 자리', [py('checks/views.py'), py('tools/measure.py')], [], None),
    'page': ('뷰어 페이지, 휴대폰 크기', [py('checks/page.py'), py('checks/mobile.py')], [(r'오류 없음', 2), (r'셰이더 이름 겹침: 없음 \| 빈 재질: 0', 1)], None),
    'strict': ('까다로운 휴대폰 드라이버 흉내', [py(f'checks/strict.py out/model.html {W}/strict_{m}.png {m}') for m in ('names', 'tones', 'all')], [(r'오류 없음', 3)], None),
    'site': ('공유용 페이지 = 뷰어 페이지', [py('checks/sitetest.py')], [(r'다른 픽셀 0 /', 7)], r'다른 픽셀 [1-9]'),
    'leak': ('옷 밖으로 나온 몸', [py('checks/leak.py')], [(r'보이는 몸 +0\.0px²', 11)], None),
    'hairgap': ('두상-머리카락 간격', [py('checks/hairgap.py')], [(r'^간격 기준 안$', 1)], None),
    'sway': ('흔들림 폭, 단단한 리본', [py('checks/swaycheck.py')], [(r'^흔들림 기준 안$', 1)], None),
    'tail_web': ('꼬리-치마 (웹)', [py('checks/pierce.py web')], [], None),
    'tail_mmd': ('꼬리-치마 (MMD)', [py('checks/pierce.py mmd build/light.pkl')], [], None),
    'tail_vrm': ('꼬리-치마 (VRM)', [py('checks/pierce.py vrm build/lite.pkl')], [], None),
    'hair_web': ('머리카락-옷 (웹)', [py('checks/pierce_hair.py web')], [], None),
    'hair_mmd': ('머리카락-옷 (MMD)', [py('checks/pierce_hair.py mmd build/light.pkl')], [], None),
    'hair_vrm': ('머리카락-옷 (VRM)', [py('checks/pierce_hair.py vrm build/lite.pkl')], [], None),
    'ribbon_web': ('리본-옷 (웹)', [py('checks/pierce_ribbon.py web')], [], None),
    'ribbon_mmd': ('리본-옷 (MMD)', [py('checks/pierce_ribbon.py mmd build/light.pkl')], [], None),
    'ribbon_vrm': ('리본-옷 (VRM)', [py('checks/pierce_ribbon.py vrm build/lite.pkl')], [], None),
    'limbs': ('팔다리-옷 (웹)', [py('checks/pierce_all.py')], [], None),
    'legs_vrm': ('다리·안감·프릴-치마 (VRM)', [py('checks/pierce_legs.py')], [(r'^합계 \d+ 장면: 다리 0,', 1), (r'^밑단 위로 나온 프릴 없음$', 1)], None),
    'joints': ('동작의 무릎과 손가락', [py('checks/joints.py')], [(r'^무릎과 손가락 기준 안$', 1)], None),
    'fast_web': ('빠른 동작의 다리·치마·리본·꼬리 (웹, 1/30초마다)', [py('checks/skirt.py web')], [(r'^빠른 동작 기준 안$', 1)], None),
    'fast_mmd': ('빠른 동작의 다리·치마·리본·꼬리 (MMD)', [py('checks/skirt.py mmd')], [(r'^빠른 동작 기준 안$', 1)], None),
    'fast_vrm': ('빠른 동작의 다리·치마·리본·꼬리 (VRM)', [py('checks/skirt.py vrm')], [(r'^빠른 동작 기준 안$', 1)], None),
    'settle': ('흔들림이 제자리로 돌아오는지 (VRM)', [py('checks/settle.py')], [(r'^못 돌아온 사슬 없음$', 1)], None),
    'rank': ('VRChat 성능 등급', [py('checks/vrcrank.py')], [(r'^PC 등급 (Excellent|Good) 이상$', 1)], None),
    'docs': ('문서에 적힌 이름과 숫자', [py('checks/docs.py')], [(r'^문서 이상 없음$', 1)], None),
    'unity': ('유니티 묶음, FBX', [['bash', 'checks/unity_refs.sh'], py(f'src/unitypkg.py {W}/face.unitypackage'), py(f'checks/unity_package.py {W}/face.unitypackage'), py('checks/unity_fx.py'), py('checks/fbx_keys.py')], [(r'모델에 없는 것 없음', 1), (r'^문제 0$', 1), (r'어긋남 0 ', 1), (r'빈 클립을 든 상태 없음', 1), (r'이름 차이 없음', 1)], None),
}
GROUP = dict(web=['shoulder', 'views', 'page', 'site', 'leak', 'sway', 'tail_web', 'hair_web', 'ribbon_web', 'limbs', 'joints', 'fast_web'])      # 웹 판만 보는 검사 (./make.sh web 다음에)
NOISE = re.compile(r'GL Driver|^LOG|404|agent-proxy|DeprecationWarning')
NUM = re.compile(r'-?\d+(?:,\d{3})*(?:\.\d+)?')


# ---------------------------------------------------------------- 안 바뀐 검사는 건너뛰기
# 검사를 돌리는 동안 읽은 파일과 불러온 모듈을 적어 두고(src/seen.py), 다음에 그 내용이 모두 같으면 지난번 결과를 그대로 씀. 다른 프로그램(git, node)을 부르는 검사는 무엇을 읽는지 다 알 수 없으므로 늘 다시 돌림
NOTE = f'{memo.DIR}/check'
OURS = re.compile(r'run-driver|--version|fc-match|ldconfig -p|^ld -t |gcc -Wl,-t ')      # 결과에 영향이 없거나 따로 살피는 것: 크롬을 다루는 프로그램, 크롬의 판 묻기, 글꼴과 시스템 라이브러리 찾기 (파이썬 꾸러미가 부름)


def listing(d): return memo._hex(*sorted(os.listdir(d))) if os.path.isdir(d) else 'none'


def basis(n, mods, saved):
    """검사가 기댄 코드: 실제로 불러온 모듈 안에서만 따라감 (웹 검사는 pmx.py 를 고쳐도 그대로). 저장한 움직임을 꺼내 썼으면 그것을 만드는 코드도"""
    main = [(m, '__main__') for c in CHECKS[n][1] for x in c for m in re.findall(r'(?:checks|tools|src)/(\w+)\.py$', x)]
    return memo._hex(repr([c[1:] if c[0] == PY else c for c in CHECKS[n][1]]).replace(PY, 'python'), here.browser(), memo.code(*main, ('geo', '*'), only=frozenset(mods) | {m for m, _ in main}), *(memo.code(k) for k in sorted(saved)))


def recall(n):
    """지난번 결과. 기댄 것이 하나라도 다르면 None"""
    ok, r = memo.load('check', n)
    if not ok: return None
    try: same = r['basis'] == basis(n, r['mods'], r['saved']) and all(memo.file(f) == h for f, h in r['files'].items()) and all(listing(d) == h for d, h in r['dirs'].items())
    except (OSError, SyntaxError): return None
    return r['out'] if same else None


def record(n, log, start, out):
    """다음에 견줄 수 있게 적어 둠. 다 알 수 없거나 도는 동안 바뀐 것이 있으면 적지 않음"""
    L = [x.split('\t', 1) for x in dict.fromkeys(open(log, encoding='utf-8').read().splitlines())] if os.path.exists(log) else []; got = {k: [v for q, v in L if q == k] for k in 'rwlpmc'}; put = set(); read = []
    for k, v in L:
        if k == 'w': put.add(v)
        elif k == 'r' and v not in put: read.append(v)        # 제가 쓴 것을 다시 읽은 것은 빼고
    if not L or any(not OURS.search(p) for p in got['p']) or any(c[0] != PY and c[0] != 'env' for c in CHECKS[n][1]): return
    if any(os.path.exists(f) and not os.path.isdir(f) and os.path.getmtime(f) >= start for f in read): return
    files = {f: memo.file(f) for f in read}; files.update({f: memo.file(f) for f in put if os.path.isfile(f)}); mods = {m.split('.')[0] for m in got['m']}; saved = {tuple(c.split(' ', 1)) for c in got['c']}      # 쓴 것(사진)도 그대로 남아 있어야 건너뜀
    memo.save('check', n, dict(basis=basis(n, mods, saved), mods=mods, saved=saved, files=files, dirs={d: listing(d) for d in got['l']}, out=out))


def one(n, jobs):
    """-> (결과 줄들, 멈춘 명령, 걸린 시간. 건너뛰었으면 None)"""
    t = time.time(); out, crash = recall(n), ''
    if out is not None: open(f'{W}/{n}.txt', 'w', encoding='utf-8').write('\n'.join(out) + '\n'); return out, '', None
    out = []; log = f'{W}/seen/{n}.txt'
    if os.path.exists(log): os.remove(log)
    for c in CHECKS[n][1]:
        r = subprocess.run(c, capture_output=True, text=True, env={**os.environ, 'JOBS': str(jobs), 'SEEN': log}); out += [re.sub(r'\s*\[ANGLE[^\]]*\]', '', l.rstrip()) for l in (r.stdout + (r.stderr if r.returncode else '')).splitlines()]
        if r.returncode: crash = ' '.join(c[1:]); break
    out = [l for l in out if l and not NOISE.search(l)]; open(f'{W}/{n}.txt', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    if not crash: record(n, log, t, out)
    return out, crash, time.time() - t


FILM = dict(tail_web='web', hair_web='web', ribbon_web='spun', limbs='web', fast_web='fast', tail_mmd='mmd', hair_mmd='mmd', ribbon_mmd='mmd', fast_mmd='mmd', tail_vrm='vrm', hair_vrm='vrm', ribbon_vrm='vrm', legs_vrm='vrm')      # 여러 검사가 함께 쓰는 움직임 (frames.py)
FIRST = ['fast_vrm', 'hair_web', 'page', 'strict', 'fast_web', 'views', 'inside', 'fold', 'site', 'thin']      # 오래 걸리는 것부터 시작해, 끝에 하나만 남아 도는 시간을 줄임


def close(a, b):
    """글은 같고 숫자만 조금(3% 또는 0.15) 다른지"""
    x, y = ([float(q.replace(',', '')) for q in NUM.findall(s)] for s in (a, b))
    return NUM.sub('#', a) == NUM.sub('#', b) and all(abs(p - q) <= max(.15, .03 * abs(p)) for p, q in zip(x, y))


def main():
    a = [y for x in sys.argv[1:] if x != '--save' for y in GROUP.get(x, [x])]; want = a or list(CHECKS); os.makedirs(f'{W}/seen', exist_ok=True); fail = 0
    for n in want:
        if n not in CHECKS: raise SystemExit(f'그런 검사가 없습니다: {n}\n' + ' '.join(CHECKS))
    if '--save' in sys.argv:
        os.makedirs(BASE, exist_ok=True)
        for n in want: open(f'{BASE}/{n}.txt', 'w', encoding='utf-8').write(open(f'{W}/{n}.txt', encoding='utf-8').read())
        print('새 기준으로 저장:', ' '.join(want)); return
    here.preview()
    k = min(max(2, here.JOBS // 2), len(want))               # 한꺼번에 돌릴 검사 수. 남는 코어는 검사마다 장면을 나눠 보는 데 씀 (frames.each)
    with ThreadPoolExecutor(k) as ex:    # 크롬이 CPU 로 그리므로 절반만 함께
        jobs = max(1, here.JOBS // k); left = [n for n in want if recall(n) is None]; film = sorted({f for n in left for f in FILM.get(n, '').split()})
        [ex.submit(subprocess.run, [*py('checks/frames.py'), f], capture_output=True) for f in film if memo.USE]      # 움직임부터. 그동안 움직임을 안 쓰는 검사를 돌림
        order = sorted(want, key=lambda n: (n in left and n in FILM, FIRST.index(n) if n in FIRST else 99)); done = {n: ex.submit(one, n, jobs) for n in order}
        for n in want:
            out, crash, t = done[n].result(); took = '바뀐 것 없음, 지난 결과' if t is None else f'{t:.0f}초'
            d, _, must, never = CHECKS[n]; s = '\n'.join(out); base = open(f'{BASE}/{n}.txt', encoding='utf-8').read().splitlines() if os.path.exists(f'{BASE}/{n}.txt') else None
            broke = [f'"{r}" 가 {len(re.findall(r, s, re.M))}번 (꼭 {k}번)' for r, k in must if len(re.findall(r, s, re.M)) != k] + ([f'"{never}" 가 있음'] if never and re.search(never, s) else [])
            if crash or broke:
                fail += 1; print(f'실패    {d}  ({took}, {W}/{n}.txt)', flush=True); print('\n'.join('    ' + x for x in ([f'명령이 멈춤: {crash}', *out[-12:]] if crash else broke)), flush=True); continue
            if base is None: print(f'기준 없음 {d}  ({took}, {W}/{n}.txt)', flush=True); continue
            diff = [(x, y) for x, y in zip(base, out) if not close(x, y)]; extra = [('', y) for y in out[len(base):]] + [(x, '') for x in base[len(out):]]; same = base == out
            print(f"{'같음  ' if same else '비슷함 ' if not diff + extra else '달라짐 '}  {d}  ({took})" + ('' if same else f'  {W}/{n}.txt'), flush=True)
            for x, y in (diff + extra)[:8]: print(f'    기준 {x[:200]}\n    지금 {y[:200]}', flush=True)
            if len(diff + extra) > 8: print(f'    ... {len(diff + extra) - 8}줄 더', flush=True)
    print('\n실패', fail); sys.exit(fail > 0)


if __name__ == '__main__': main()
