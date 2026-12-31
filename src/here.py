"""이 컴퓨터에 맞는 값을 한곳에: 저장소 위치, 중간 결과 폴더(build/), 크롬, 글꼴, C 코드 컴파일, 함께 돌릴 일의 수"""
import functools
import os
import shutil
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.realpath(os.getcwd()) != os.path.realpath(ROOT):
    raise SystemExit(f'저장소 맨 위에서 실행해 주세요:  cd {ROOT}')
os.makedirs('build/page', exist_ok=True); os.makedirs('out', exist_ok=True)

SHEET = 'data/sheet.jpg'                                     # 원본 삼면도
JOBS = int(os.environ.get('JOBS') or min(os.cpu_count() or 2, 8))      # 면 줄이기를 나눠 돌릴 프로세스 수
# 그래픽카드와 상관없이 같은 그림이 나오게 CPU 로 그림
CHROME_ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox', '--ignore-gpu-blocklist', '--disable-background-networking', '--disable-component-update', '--no-first-run']


def chrome():
    c = os.environ.get('CHROME') or next((p for p in map(shutil.which, ('google-chrome-stable', 'google-chrome', 'chromium', 'chromium-browser')) if p), None)
    if not c: raise SystemExit('크롬이 없습니다. google-chrome 이나 chromium 을 설치하거나 CHROME=/실행/파일 을 지정해 주세요')
    return c


@functools.cache
def browser():
    """크롬의 판. 판이 바뀌면 저장해 둔 움직임과 검사 결과를 쓰지 않음"""
    return subprocess.run([chrome(), '--version'], capture_output=True, text=True).stdout.strip()


def launch(p):
    """검사와 사진용 크롬. p: sync_playwright()"""
    import seen
    return seen.watch(p.chromium.launch(executable_path=chrome(), args=CHROME_ARGS))


def font(size, bold=True):
    """한글 글꼴 (Noto Sans CJK KR)"""
    from PIL import ImageFont
    n = f'NotoSansCJK-{"Bold" if bold else "Regular"}.ttc'
    for d in ('/usr/share/fonts/opentype/noto/', '/usr/share/fonts/noto-cjk/', '/usr/share/fonts/google-noto-cjk/'):
        if os.path.exists(d + n): return ImageFont.truetype(d + n, size, index=1)
    f, i = subprocess.run(['fc-match', '-f', '%{file}\n%{index}', 'Noto Sans CJK KR' + (':bold' if bold else '')], capture_output=True, text=True, check=True).stdout.split('\n')
    return ImageFont.truetype(f, size, index=int(i) & 0xffff)


def compiled(src, cc, *flags):
    """C, C++, Rust 코드를 build/ 에 컴파일해 둠 (소스가 바뀌었을 때만 다시). -> .so 경로"""
    so = 'build/' + os.path.splitext(os.path.basename(src))[0] + '.so'
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        with tempfile.TemporaryDirectory(dir='build') as d:      # 여러 프로세스가 동시에 컴파일해도 되게 저마다 제 폴더에서 만든 뒤 한 번에 바꿔 넣음 (rustc 는 결과 옆에 이름이 같은 중간 파일을 두므로, 결과의 이름만 다르게 하면 서로 덮어써서 멈춤)
            tmp = os.path.join(d, os.path.basename(so)); subprocess.run([cc, *flags, '-o', tmp, src] if cc == 'rustc' else [cc, '-O3', '-march=native', '-shared', '-fPIC', '-w', *flags, '-o', tmp, src, '-lm'], check=True); os.replace(tmp, so)
    return os.path.abspath(so)


def preview():
    """MMD, VRM 시험 페이지(build/mmdjs, build/vrmjs)가 web/preview 의 코드보다 낡았으면 다시 만듦. 저장소를 새로 받은 뒤 ./setup.sh 를 또 돌리지 않아도 되게"""
    old = [f'build/{d}/bundle.js' for d in ('mmdjs', 'vrmjs')]; new = max(os.path.getmtime(f) for f in ('web/build.mjs', 'web/preview/mmd.js', 'web/preview/vrm.js'))
    if not all(os.path.exists(f) and os.path.getmtime(f) >= new for f in old): subprocess.run(['node', 'web/build.mjs', 'preview'], check=True)
