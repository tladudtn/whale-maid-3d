#!/usr/bin/env bash
# 처음 한 번: 필요한 프로그램 확인 -> 파이썬 환경(venv/) -> 자바스크립트 꾸러미(node_modules/) -> 미리보기 묶음
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

miss=(); LIBS=$(ldconfig -p); FONTS=$(fc-list 2>/dev/null || true)
need() { command -v "$1" >/dev/null || miss+=("$2"); }              # 실행 파일, 아치 꾸러미 이름
lib() { [[ $LIBS == *"$1"* ]] || miss+=("$2"); }                     # 공유 라이브러리, 아치 꾸러미 이름
need uv uv; need node nodejs; need npm npm; need gcc gcc; need g++ gcc; need rustc rust; need fc-match fontconfig
lib libcairo.so.2 cairo; lib libGL.so.1 libglvnd; lib libXi.so.6 libxi; lib libXrender.so.1 libxrender; lib libXfixes.so.3 libxfixes; lib libSM.so.6 libsm; lib libxkbcommon.so.0 libxkbcommon
[ -n "${CHROME:-}" ] || command -v google-chrome-stable google-chrome chromium chromium-browser >/dev/null || miss+=(chromium)
[[ $FONTS == *NotoSansCJK* ]] || miss+=(noto-fonts-cjk)
if ((${#miss[@]})); then
  echo '빠진 프로그램이 있습니다. 설치한 뒤 ./setup.sh 를 다시 실행해 주세요.'
  echo "  sudo pacman -S --needed $(printf '%s\n' "${miss[@]}" | sort -u | tr '\n' ' ')"
  exit 1
fi

[ -x venv/bin/python ] || uv venv --quiet --managed-python --python 3.13 venv
uv pip install --quiet --python venv/bin/python -r requirements.txt
npm ci --silent --no-audit --no-fund
node web/build.mjs preview
PYTHONPATH=src venv/bin/python - <<'P'
import cv2, cairocffi, manifold3d, trimesh, xatlas, bpy, here, quick
from playwright.sync_api import sync_playwright
here.font(20); here.compiled('src/raster.c', 'gcc', '-ffast-math'); here.compiled('src/cxx/slim.cpp', 'g++'); here.compiled('src/cxx/lattice.cpp', 'g++'); quick.lib()
with sync_playwright() as p: b = here.launch(p); print('크롬', b.version, '| 블렌더', bpy.app.version_string); b.close()
P
echo '준비 끝. 전체 만들기: ./make.sh'
