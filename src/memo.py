"""한 번 계산한 것을 build/memo 에 두고, 결과가 달라질 까닭이 없으면 다시 씀

같은지 보는 것 (하나라도 다르면 다시 계산):
  코드    그 함수가 쓰는 함수·값을 이름 단위로 끝까지 따라가 모은 문장들. 파일 단위로 보면 rig.py 가 거의 모든 파일을 불러와서 무엇을 고쳐도 전부 다시 하게 됨. 주석과 설명글은 보지 않음
  자료    넘겨받은 값의 내용, 코드에 이름이 적힌 data/ 와 src/ 의 파일
  환경    DETAIL 같은 환경 변수, 꾸러미 판
함수가 넘겨받지 않고 읽는 build/, out/ 의 파일은 저절로 알 수 없으므로 files= 로 적어 줘야 함

python src/memo.py step 이름 --in 파일… --out 파일… -- 명령…    들어가는 것이 지난번과 같고 결과물이 그대로 있으면 명령을 건너뜀
python src/memo.py why 모듈.함수                                그 함수가 기대는 코드의 목록
MEMO=0 이면 저장한 것을 쓰지 않고 모두 다시 계산 (새 결과는 저장함)"""
import ast
import fcntl
import functools
import glob
import hashlib
import os
import pickle
import re
import subprocess
import sys

import numpy as np

import here
import seen

DIR = 'build/memo'
LIMIT = 3e9                                                  # 저장해 두는 양 (바이트). 넘으면 오래 안 쓴 것부터 지움
ENV = ('DETAIL', 'TRACK', 'HEADS', 'WIDE')
USE = os.environ.get('MEMO') != '0'
WHERE = ('src', 'checks', 'tools')


def _hex(*parts):
    h = hashlib.blake2b(digest_size=20)
    for p in parts: b = p if isinstance(p, bytes) else str(p).encode(); h.update(b'%d:' % len(b)); h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- 코드
@functools.cache
def path(mod): return next((f for f in (f'{d}/{mod}.py' for d in WHERE) if os.path.exists(f)), None)


def _main(s): return isinstance(s, ast.If) and isinstance(s.test, ast.Compare) and isinstance(s.test.left, ast.Name) and s.test.left.id == '__name__'


class Module:
    """파일 하나의 맨 바깥 문장들과, 이름마다 그 이름을 정하는 문장"""

    def __init__(self, name):
        self.body = ast.parse(open(path(name), encoding='utf-8').read()).body; self.bind, self.stars, self.loose = {}, [], []
        for i, s in enumerate(self.body):
            if _main(s) or isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant): continue
            if isinstance(s, (ast.FunctionDef, ast.ClassDef)): to = [s.name]
            elif isinstance(s, (ast.Import, ast.ImportFrom)):
                if isinstance(s, ast.ImportFrom) and s.names[0].name == '*': self.stars.append(s.module); continue
                to = [a.asname or a.name.split('.')[0] for a in s.names]
            elif isinstance(s, (ast.Assign, ast.AnnAssign, ast.AugAssign)):      # D['x'] = … 는 D 를 정하는 문장으로 봄
                to = [n.id for t in (s.targets if isinstance(s, ast.Assign) else [s.target]) for n in ast.walk(t) if isinstance(n, ast.Name)]
            else: self.loose.append(i); to = [n.id for n in ast.walk(s) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]      # for, if 처럼 무엇을 바꾸는지 모르는 문장은 이 파일을 쓰는 모두가 기댐
            for n in to: self.bind.setdefault(n, []).append(i)


module = functools.cache(Module)


@functools.cache
def _writes(mod, name):
    """함수가 바깥의 목록이나 사전에 무엇을 적어 두는지 (quilt.lines 가 KEEP 에 적는 것처럼)"""
    M = module(mod); own = M.bind.get(name, ())
    for i in own:
        s = M.body[i]
        if isinstance(s, ast.ImportFrom) and path(s.module or '') and s.module != mod: return any(_writes(s.module, a.name) for a in s.names if (a.asname or a.name) == name)
        if isinstance(s, ast.FunctionDef):
            here_ = {a.arg for a in ast.walk(s.args) if isinstance(a, ast.arg)} | {n.id for n in ast.walk(s) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            for n in ast.walk(s):
                t = n.value if isinstance(n, (ast.Subscript, ast.Attribute)) and isinstance(n.ctx, ast.Store) else n.func.value if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ('append', 'extend', 'add', 'update', 'setdefault', 'insert') else None
                while isinstance(t, (ast.Subscript, ast.Attribute)): t = t.value
                if isinstance(t, ast.Name) and t.id not in here_ and t.id in M.bind: return True
                if isinstance(n, ast.Global): return True
    return not own and any(_writes(x, name) for x in M.stars)


@functools.cache
def _always(mod):
    """그 파일을 쓰는 모두가 기대는 문장: 이름을 정하지 않는 것과, 정하면서 바깥에 무엇을 적어 두는 것. 뒤의 것은 이름이 아니라 적어 둔 표로 찾아 쓰기도 해서 (figure.py 의 lines('손가락', …))"""
    M = module(mod); top = {a.asname or a.name: a.name for s in M.body if isinstance(s, ast.Import) for a in s.names if path(a.name)}; out = list(M.loose)
    for i, s in enumerate(M.body):
        if isinstance(s, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            for n in ast.walk(s):
                if isinstance(n, ast.Call) and (isinstance(n.func, ast.Name) and _writes(mod, n.func.id) or isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id in top and _writes(top[n.func.value.id], n.func.attr)): out.append(i); break
    return out


@functools.cache
def _text(mod, i):
    s = module(mod).body[i]
    for n in ast.walk(s):                                    # 설명글은 빼고 봄
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and len(n.body) > 1 and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant): n.body = n.body[1:]
    return ast.dump(s)


@functools.cache
def _uses(mod, i):
    """문장 하나가 쓰는 것: {(모듈, 이름)}, 적혀 있는 파일들. 이름 '*' 은 그 모듈 전부"""
    s = module(mod).body[i]; out, files, alias, skip = set(), set(), {}, set()
    for n in ast.walk(s):
        if isinstance(n, ast.Import):
            for a in n.names:
                if path(a.name): alias[a.asname or a.name] = a.name
        elif isinstance(n, ast.ImportFrom) and path(n.module or ''): out |= {(n.module, a.name) for a in n.names}
    top = {a.asname or a.name: a.name for j in range(len(module(mod).body)) if isinstance(b := module(mod).body[j], ast.Import) for a in b.names if path(a.name)}
    for n in ast.walk(s):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and (m := alias.get(n.value.id) or top.get(n.value.id)): out.add((m, n.attr)); skip.add(id(n.value)); out.add((mod, n.value.id))
    for n in ast.walk(s):
        if isinstance(n, ast.Name) and id(n) not in skip:
            out.add((mod, n.id)); m = alias.get(n.id) or top.get(n.id)
            if m: out.add((m, '*'))
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith(('data/', 'src/')) and n.value not in ('src/', 'data/'):
            files |= {f for f in ([n.value] if os.path.isfile(n.value) else glob.glob(n.value + '*' + ('/*' if os.path.isdir(n.value.rstrip('/')) and not n.value.endswith('/') else ''))) if os.path.isfile(f)}
    return frozenset(out), frozenset(files)


@functools.cache
def reach(*roots, only=None):
    """(모듈, 이름)들이 끝까지 기대는 문장 {(모듈, 번호)}, 파일들. only: 이 모듈들 안에서만 따라감"""
    todo, seen, st, files = list(roots), set(), set(), set()
    def take(m, i):
        if (m, i) in st: return
        st.add((m, i)); u, f = _uses(m, i); todo.extend(u); files.update(f)
    while todo:
        k = todo.pop()
        if k in seen or not path(k[0]) or only is not None and k[0] not in only: continue
        seen.add(k); m, name = k; M = module(m); [take(m, i) for i in _always(m)]
        if name == '*': [take(m, i) for i in range(len(M.body)) if not _main(M.body[i])]; todo += [(x, '*') for x in M.stars]
        elif name == '__main__': [take(m, i) for i in range(len(M.body)) if not isinstance(M.body[i], (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom))]
        elif name in M.bind:
            for i in M.bind[name]:
                s = M.body[i]
                if isinstance(s, ast.ImportFrom): todo += [(s.module, a.name) for a in s.names if (a.asname or a.name) == name]
                elif isinstance(s, ast.Import): todo += [(a.name, '') for a in s.names if (a.asname or a.name) == name]
                else: take(m, i)
        else: todo += [(x, name) for x in M.stars]
    return frozenset(st), frozenset(files)


@functools.cache
def _file(f, at, size): return hashlib.blake2b(open(f, 'rb').read(), digest_size=20).hexdigest()


def inside(f):
    """폴더면 그 안의 파일 모두"""
    return sorted(os.path.join(d, x) for d, _, n in os.walk(f) for x in n) if os.path.isdir(f) else [f]


def file(f):
    """파일의 내용 (폴더면 그 안의 모두). .pkl 은 담긴 값으로 봄 (같은 값도 만든 길에 따라 바이트가 다를 수 있음)"""
    seen.note('r', f)                                        # 저장한 것을 꺼내 써도, 그것이 기댄 파일은 검사가 읽은 것으로 침
    if not os.path.exists(f): return 'none'
    if os.path.isdir(f): return _hex(*(f'{x} {file(x)}' for x in inside(f)))
    q = os.stat(f)
    if not f.endswith('.pkl'): return _file(f, q.st_mtime_ns, q.st_size)
    side = f'{DIR}/files/{f.replace("/", "+")}'; tag = f'{q.st_mtime_ns} {q.st_size} '
    if os.path.exists(side) and (s := open(side).read()).startswith(tag): return s[len(tag):]
    h, _ = value(pickle.load(open(f, 'rb'))); os.makedirs(f'{DIR}/files', exist_ok=True); open(side, 'w').write(tag + h); return h


@functools.cache
def _base(): return _hex(sys.version, *(_file(f, 0, 0) for f in ('requirements.txt', 'package-lock.json')))


def code(*roots, without=(), only=None):
    st, files = reach(*roots, only=only); return _hex(_base(), *(os.environ.get(e, '') for e in ENV), *(f'{m} {_text(m, i)}' for m, i in sorted(st)), *(f'{f} {file(f)}' for f in sorted(files) if f not in without))


# ---------------------------------------------------------------- 자료
def value(x):
    """값의 내용 -> 이름, 들어 있는 우리 클래스 {(모듈, 이름)}. 같은 물건을 나눠 가졌는지는 보지 않음"""
    h = hashlib.blake2b(digest_size=20); kinds, on = set(), []
    def go(x):
        if isinstance(x, np.ndarray):
            if x.dtype == object: h.update(b'O'); go(x.shape); go(x.ravel().tolist()); return
            h.update(f'A{x.dtype.str}{x.shape}'.encode()); h.update(np.ascontiguousarray(x))
        elif x is None or isinstance(x, (bool, int, float, complex, str, np.generic)): s = f'{type(x).__name__}{x!r}'.encode(); h.update(b'%d:' % len(s)); h.update(s)
        elif isinstance(x, (bytes, bytearray)): h.update(b'B%d:' % len(x)); h.update(x)
        elif isinstance(x, (list, tuple)): h.update(f'{type(x).__name__}{len(x)}:'.encode()); [go(y) for y in x]
        elif isinstance(x, (set, frozenset)): s = sorted(value(y)[0] for y in x); h.update(f'S{len(s)}'.encode() + ''.join(s).encode())
        elif isinstance(x, dict):
            h.update(b'D%d:' % len(x))
            for k, v in x.items(): go(k); go(v)
        elif hasattr(x, '__dict__') and path(type(x).__module__.replace('__main__', '-')):
            back = next((i for i, y in enumerate(on) if x is y), None)
            if back is not None: h.update(b'^%d' % back); return      # 제 안에 저를 담은 것 (atlas 의 조각)
            on.append(x); kinds.add((type(x).__module__, type(x).__qualname__)); h.update(type(x).__qualname__.encode()); go(vars(x)); on.pop()
        else: raise TypeError(f'내용을 볼 수 없는 값: {type(x)}')
    go(x); return h.hexdigest(), kinds


# ---------------------------------------------------------------- 저장
def key(fn, args=(), files=()):
    m = fn.__module__; m = os.path.basename(sys.modules[m].__file__)[:-3] if m == '__main__' else m
    v, kinds = value(args); [seen.note('c', f'{a} {b}') for a, b in ((m, fn.__qualname__), *sorted(kinds))]; return _hex(m, fn.__qualname__, code((m, fn.__qualname__), *sorted(kinds)), v, *(f'{f} {file(f)}' for f in files))


def load(name, k):
    """-> (있는지, 값)"""
    f = f'{DIR}/{name}/{k}.pkl'
    if not USE or not os.path.exists(f): return False, None
    try: r = pickle.load(open(f, 'rb'))
    except Exception: return False, None                     # 쓰다 만 파일이면 다시 계산
    os.utime(f); return True, r


def save(name, k, r):
    os.makedirs(f'{DIR}/{name}', exist_ok=True); f = f'{DIR}/{name}/{k}.pkl'; t = f'{f}.{os.getpid()}'
    with open(t, 'wb') as o: pickle.dump(r, o, 5)
    os.replace(t, f)


def call(fn, *args, files=(), name=None, wait=False):
    """fn(*args). 전에 같은 것을 계산했으면 저장한 값. 넘겨받은 값을 고치는 함수에는 쓰지 말 것 (고친 것이 남지 않음). wait: 여러 프로세스가 한꺼번에 부를 때 한 번만 계산"""
    name = name or fn.__qualname__; k = key(fn, args, files); ok, r = load(name, k)
    if ok: return r
    if not wait: r = fn(*args); save(name, k, r); return r
    os.makedirs(f'{DIR}/{name}', exist_ok=True)
    with open(f'{DIR}/{name}/{k[:12]}.lock', 'w') as f:      # 다른 프로세스가 같은 것을 계산하고 있으면 기다렸다가 그 결과를 씀
        fcntl.flock(f, fcntl.LOCK_EX); ok, r = load(name, k)
        if not ok: r = fn(*args); save(name, k, r)
    return r


def hands(n):
    """일 n 개를 나눌 프로세스 수: JOBS 까지, 프로세스마다 남은 메모리가 0.7GB 는 되게 (그늘 계산이 하나에 0.5GB 쯤 씀)"""
    try: gb = next(int(l.split()[1]) for l in open('/proc/meminfo') if l.startswith('MemAvailable')) / 1048576
    except (OSError, StopIteration): gb = 99                 # 리눅스가 아니면 모름
    return max(1, min(here.JOBS, n, int(gb / .7)))


def fork(fn, n):
    """fn(항목)을 n 개로 나눠 돌릴 프로세스들. 갈라질 때 메모리를 그대로 물려받으므로 fn 은 람다여도 되고, 큰 자료를 보내지 않아도 됨"""
    import multiprocessing as mp
    global _FN
    _FN = fn; return mp.get_context('fork').Pool(hands(n))


def _go(x): return _FN(x)


def share(fn, items):
    """[fn(항목)] 을 여러 프로세스로 나눠서, 차례는 그대로"""
    items = list(items)
    if hands(len(items)) < 2: return [fn(x) for x in items]
    with fork(fn, len(items)) as pool: return pool.map(_go, items, chunksize=1)


def many(jobs, files=(), name=None):
    """[(함수, 넘길 값들)] -> 결과들. 저장한 것이 없는 것만 여러 프로세스로 나눠 계산"""
    K = [key(f, a, files) for f, a in jobs]; N = [name or f.__qualname__ for f, _ in jobs]; R = [load(n, k) for n, k in zip(N, K)]; todo = [i for i, r in enumerate(R) if not r[0]]
    if todo:
        with fork(lambda i: jobs[i][0](*jobs[i][1]), len(todo)) as pool:
            for i, r in zip(todo, pool.imap(_go, todo)): save(N[i], K[i], r); R[i] = True, r
    return [r for _, r in R]


def trim():
    """오래 안 쓴 것을 지움"""
    F = sorted(((os.stat(f).st_mtime, os.path.getsize(f), f) for f in glob.glob(f'{DIR}/*/*.pkl')), reverse=True); n = 0
    for _, s, f in F:
        n += s
        if n > LIMIT: os.remove(f)


# ---------------------------------------------------------------- 단계
def step(a):
    """명령 하나를 돌리되, 들어가는 것(코드, 자료, --in)이 지난번과 같고 결과물(--out)도 그때 그대로면 건너뜀. 결과물이 data/ 에 있으면 들어가는 것으로는 보지 않음"""
    i, o, c = a.index('--in'), a.index('--out'), a.index('--'); name, ins, outs, cmd = a[0], a[i + 1:o], a[o + 1:c], a[c + 1:]; note = f'{DIR}/step/{name}.pkl'
    os.environ.update(x.split('=', 1) for x in cmd if x.split('=')[0] in ENV and '=' in x)      # env DETAIL=0.5 python …
    roots = [(m, '__main__') for m in re.findall(r'(?:src|checks|tools)/(\w+)\.py', ' '.join(cmd))]; now = _hex(*cmd, code(*roots, without=outs), *(f'{f} {file(f)}' for f in ins))
    made = lambda: [(f, os.stat(f).st_mtime_ns, os.stat(f).st_size) for x in outs for f in inside(x)]
    if USE and os.path.exists(note) and all(map(os.path.exists, outs)) and pickle.load(open(note, 'rb')) == (now, made()): print('바뀐 것 없음'); return 0
    if os.path.exists(note): os.remove(note)
    r = subprocess.run(cmd).returncode; lost = [f for f in outs if not os.path.exists(f)]
    if r: return r if r > 0 else 1
    if lost: print('만들어지지 않은 결과물:', *lost); return 1
    os.makedirs(f'{DIR}/step', exist_ok=True); pickle.dump((now, made()), open(note, 'wb')); return 0


if __name__ == '__main__':
    if sys.argv[1:2] == ['step']: sys.exit(step(sys.argv[2:]))
    if sys.argv[1:2] == ['why']:
        st, files = reach(tuple(sys.argv[2].rsplit('.', 1))); by = {}
        for m, i in sorted(st): s = module(m).body[i]; by.setdefault(m, []).append(getattr(s, 'name', None) or ast.unparse(s).split('=')[0].strip()[:40])
        for m, x in by.items(): print(f'{m:10s} {len(x):3d}/{len(module(m).body)}  ' + ', '.join(x)[:400])
        print('파일', *sorted(files))
    elif sys.argv[1:2] == ['trim']: trim()
    else: raise SystemExit(__doc__)
