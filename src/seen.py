"""돌고 있는 검사가 무엇을 읽고 썼는지 적어 둠. checks/run.py 가 이것을 보고, 읽은 것이 지난번과 같은 검사를 건너뜀
환경 변수 SEEN 에 적을 파일이 있을 때만 켜짐 (_path.py). 한 줄에 하나: 종류, 탭, 경로
r 읽음  w 씀  l 폴더 안을 훑음  p 다른 프로그램을 부름  m 불러온 모듈  c 저장한 결과가 기댄 코드 (memo.key)"""
import os
import sys

FD = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def note(kind, x):
    """저장소 밖의 것, 코드(memo.py 가 이름 단위로 봄), 저장해 둔 것(build/memo. 그것이 기댄 파일은 memo.file 이 적음)은 빼고 적음"""
    if FD is None: return
    if kind in 'rwl':
        try: x = os.path.relpath(os.path.abspath(os.fsdecode(x)), ROOT)
        except (TypeError, ValueError): return
        if x.startswith(('..', 'venv', 'node_modules', '.git' + os.sep, 'build/memo', 'build/log', 'build/check/seen')) or x.endswith(('.py', '.pyc')) or '__pycache__' in x: return
    os.write(FD, f'{kind}\t{x}\n'.encode())


def hook(e, a):
    if e == 'open':
        if not isinstance(a[0], int): note('w' if (a[2] or 0) & (os.O_WRONLY | os.O_RDWR) or set(a[1] or '') & set('wax+') else 'r', a[0])
    elif e == 'import': note('m', a[0])
    elif e == 'os.rename': note('w', a[1])
    elif e in ('os.listdir', 'os.scandir') and os.path.basename(os.fsdecode(a[0] or '.') if not isinstance(a[0], int) else '') not in ('src', 'checks', 'tools'): note('l', a[0] or '.')      # 코드 폴더는 파이썬이 모듈을 찾느라 훑음
    elif e == 'ctypes.dlopen': a[0] and os.path.isabs(os.fsdecode(a[0])) and note('r', a[0])
    elif e in ('os.system', 'os.exec', 'os.posix_spawn'): note('p', repr(a[0]))
    elif e == 'subprocess.Popen': note('p', ' '.join(map(str, a[1] if not isinstance(a[1], (str, bytes)) else [a[1]])).replace('\n', ' ')[:300])


def start(f):
    global FD
    FD = os.open(f, os.O_WRONLY | os.O_APPEND | os.O_CREAT); sys.addaudithook(hook)


def watch(browser):
    """브라우저가 스스로 여는 파일(file://)은 파이썬을 거치지 않으므로 따로 적음"""
    if FD is None: return browser
    from urllib.parse import unquote, urlparse
    see = lambda r: r.url.startswith('file:') and note('r', unquote(urlparse(r.url).path)); page, ctx = browser.new_page, browser.new_context
    def new_page(**k): p = page(**k); p.on('request', see); return p
    def new_context(**k): c = ctx(**k); c.on('request', see); return c
    browser.new_page, browser.new_context = new_page, new_context; return browser
