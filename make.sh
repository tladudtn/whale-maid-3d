#!/usr/bin/env bash
# 만들기와 검사. 명령마다 화면에는 마지막 줄만 나오고, 전체 출력은 build/log/ 에 남음
usage() { cat <<'T'
./make.sh             전체: 모델 -> 페이지 -> MMD, VRChat -> 배포 묶음(out/release)
./make.sh again       모양은 그대로 두고 면 줄이기(src/slim.py)부터 다시
./make.sh page        페이지 코드(web/)만 바꿨을 때
./make.sh light       MMD, VRChat 판만 다시 (./make.sh mmd, ./make.sh vrc 로 한쪽만)
./make.sh pack        out/release 의 배포 묶음과 사진만 다시
./make.sh check [이름]  검사. 기준(checks/baseline)과 달라진 줄만 보여 줌
./make.sh keep 이름   지금 결과를 build/keep/이름 에 남김 (나중에 tools/compare.py 로 전/후 비교)
./make.sh view        브라우저로 뷰어 열기
T
}
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
[ -x venv/bin/python ] || { echo '먼저 ./setup.sh 를 실행해 주세요.'; exit 1; }
export PYTHONUNBUFFERED=1 PATH="$PWD/venv/bin:$PATH"
mkdir -p build/log out

run() {                                                      # run 이름 '설명' 명령...
  local n=$1 d=$2 t=$SECONDS; shift 2; printf '%s ... ' "$d"
  if "$@" >"build/log/$n.log" 2>&1; then printf '%d초 | %s\n' $((SECONDS - t)) "$(grep -vE '^\s*$|GL Driver|^LOG' "build/log/$n.log" | tail -n 1 | cut -c1-160)"
  else echo "실패 (build/log/$n.log)"; tail -n 40 "build/log/$n.log"; exit 1; fi
}

page() { run page '뷰어 페이지' node web/build.mjs page; run site '공유용 페이지(여러 파일)' python src/mksite.py; }
soft() { run soft '흔들림을 GLB 동작에 굽기' python src/softbake.py; run thumb '대표 사진' python src/thumb.py; }
mmd() {
  run light 'MMD: 면 줄이기' env DETAIL=0.5 python src/light.py build/light.pkl
  run light_atlas 'MMD: 그림 굽기' python src/atlas.py build/light.pkl build/light_atlas.pkl mmd
  rm -rf build/pmx/tex build/pmx/toon; rm -f build/pmx/*.pmx build/pmx/*.vmd
  run pmx 'MMD: PMX' python src/pmx.py build/light_atlas.pkl
  run vmd 'MMD: 동작' python src/motion.py
  run sag 'MMD: 물리 처짐 보정' python src/sagfit.py build/light_atlas.pkl
}
vrc() {
  run lite 'VRChat: 면 줄이기' env TRACK=1 DETAIL=0.32 python src/light.py build/lite.pkl
  run lite_atlas 'VRChat: 그림 굽기' python src/atlas.py build/lite.pkl build/lite_atlas.pkl
  run vrm 'VRChat: VRM' python src/vrm.py build/lite_atlas.pkl build/whale_maid.vrm build/thumb.png
  rm -rf build/fbx; run fbx 'VRChat: FBX, blend' python src/fbx.py build/lite_atlas.pkl build/fbx
}
pack() {
  run views '삼면도와 비교' python checks/views.py
  run pack '배포 묶음' python src/pack.py
  run faces '표정 사진' python tools/faces.py out/release/whale_maid_v4_expressions.png 4
  run vrcsheet 'VRChat 얼굴 사진' python tools/vrcsheet.py out/release/whale_maid_v4_vrchat_face.png
}

keep() {                                                     # 비교에 쓰는 것만, 저장소와 같은 자리 이름으로
  local d="build/keep/$1" f; rm -rf "$d"; mkdir -p "$d/out" "$d/build/page"
  cp out/{lab,model}.html out/{all_q,page}.glb "$d/out/"; cp build/page/motion.bin "$d/build/page/"
  for f in parts_raw parts light lite light_atlas lite_atlas; do cp "build/$f.pkl" "$d/build/"; done
  cp build/whale_maid.vrm "$d/build/"; cp -r build/pmx "$d/build/pmx"; echo "남김: $d ($(du -sh "$d" | cut -f1))"
}

T=$SECONDS
case "${1:-all}" in
  all) run model '모델: 모양, 그늘, 뼈, 동작, 면 줄이기' python src/build.py; page; soft; mmd; vrc; pack ;;
  again) run model '모델: 면 줄이기부터' python src/build.py again; page; soft; mmd; vrc; pack ;;
  page) page ;;
  light) mmd; vrc ;;
  mmd) mmd ;;
  vrc) vrc ;;
  pack) pack ;;
  check) shift; exec python checks/run.py "$@" ;;
  keep) keep "${2:?이름을 적어 주세요. 예: ./make.sh keep v5.0}"; exit 0 ;;
  view) exec xdg-open out/model.html ;;
  *) usage; exit 1 ;;
esac
printf '끝. %d분 %d초\n' $(((SECONDS - T) / 60)) $(((SECONDS - T) % 60))
