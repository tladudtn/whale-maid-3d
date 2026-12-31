#!/usr/bin/env bash
# 만들기와 검사. 명령마다 화면에는 마지막 줄만 나오고, 전체 출력은 build/log/ 에 남음
usage() { cat <<'T'
./make.sh             전체: 모델 -> 페이지 -> MMD, VRChat -> 배포 묶음(out/release). 바뀐 것만 다시 계산 (MEMO=0 ./make.sh 이면 모두 다시)
./make.sh web         고치는 동안 빠르게: 모델 초안과 뷰어 페이지까지만 (비집고 나온 점을 미는 일은 ./make.sh 에서 한 번에). 검사는 ./make.sh check web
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
mkdir -p build/log build/pmx out

run() {                                                      # run 이름 '설명' 명령...   한꺼번에 돌릴 때(LANE)는 끝난 뒤에 한 줄로
  local n=$1 d=$2 t=$SECONDS; shift 2; [ -n "${LANE:-}" ] || printf '%s ... ' "$d"
  if "$@" >"build/log/$n.log" 2>&1; then printf '%s%d초 | %s\n' "${LANE:+$d ... }" $((SECONDS - t)) "$(grep -vE '^\s*$|GL Driver|^LOG' "build/log/$n.log" | tail -n 1 | cut -c1-160)"
  else printf '%s실패 (build/log/%s.log)\n%s\n' "${LANE:+$d ... }" "$n" "$(tail -n 40 "build/log/$n.log")"; exit 1; fi
}

roomy() { [ "$(nproc)" -ge 4 ] && [ "${JOBS:-4}" -ge 4 ] && [ "$(awk '/MemAvailable/{print int($2 / 1048576)}' /proc/meminfo)" -ge 7 ]; }      # 무거운 줄기 둘을 함께 돌릴 만한지 (코어 4개, 남은 메모리 7GB). 8GB 컴퓨터에서 한꺼번에 돌리다 메모리가 모자라 죽은 적이 있음

lanes() {                                                    # lanes 함수...   서로 상관없는 일들을 함께. 하나라도 실패하면 모두 끝난 뒤 멈춤
  local f p bad=0 P=()
  if ! roomy; then for f in "$@"; do $f; done; return; fi
  for f in "$@"; do (LANE=1; $f) & P+=($!); done
  for p in "${P[@]}"; do wait "$p" || bad=1; done
  [ $bad = 0 ] || exit 1
}

step() {                                                     # step 이름 '설명' --in 파일... --out 파일... -- 명령...   들어가는 것이 지난번과 같으면 건너뜀 (src/memo.py)
  local n=$1 d=$2; shift 2; run "$n" "$d" python src/memo.py step "$n" "$@"; }

model() {                                                    # model '설명' [again | draft]
  local d=$1; shift
  step model "$d" --in $([ "${1:-}" != again ] || echo build/parts_raw.pkl) --out build/{parts_raw,parts,tracks}.pkl build/page/{model,motion}.bin out/{page,all_q}.glb out/whale_maid_v4_parts.zip -- python src/build.py "$@"; }
page() {
  step page '뷰어 페이지' --in web/*.* build/page/{model,motion}.bin --out out/{lab,model,model-csp}.html out/site/index.html out/site/js -- node web/build.mjs page
  step site '공유용 페이지(여러 파일)' --in out/page.glb build/page/motion.bin --out out/site/model -- python src/mksite.py; }
soft() {
  local lab='out/lab.html out/all_q.glb out/page.glb build/page/motion.bin'
  step soft '흔들림을 GLB 동작에 굽기' --in build/{parts,tracks}.pkl $lab --out build/tracks_full.pkl out/whale_maid_v4.glb -- python src/softbake.py
  step thumb '대표 사진' --in $lab --out build/thumb.png -- python src/thumb.py; }
mmd() {
  step light 'MMD: 면 줄이기' --in build/parts_raw.pkl --out build/light.pkl -- env DETAIL=0.5 python src/light.py build/light.pkl
  step light_atlas 'MMD: 그림 굽기' --in build/light.pkl --out build/light_atlas.pkl -- python src/atlas.py build/light.pkl build/light_atlas.pkl mmd
  lanes vmd sag; }
vmd() { step vmd 'MMD: 동작' --in --out build/pmx/all.vmd build/vmd_info.pkl -- python src/motion.py; }
sag() {
  step sag 'MMD: PMX, 물리 처짐 보정' --in build/light_atlas.pkl build/mmdjs --out build/pmx/{whale_maid.pmx,tex,toon} build/pmx_info.pkl data/sag.json -- \
    bash -ec 'rm -rf build/pmx/tex build/pmx/toon; python src/sagfit.py build/light_atlas.pkl'; }
lite() {
  step lite 'VRChat: 면 줄이기' --in build/parts_raw.pkl --out build/lite.pkl -- env TRACK=1 DETAIL=0.32 python src/light.py build/lite.pkl
  step lite_atlas 'VRChat: 그림 굽기' --in build/lite.pkl --out build/lite_atlas.pkl -- python src/atlas.py build/lite.pkl build/lite_atlas.pkl; }
vrm() { step vrm 'VRChat: VRM' --in build/lite_atlas.pkl build/thumb.png --out build/whale_maid.vrm -- python src/vrm.py build/lite_atlas.pkl build/whale_maid.vrm build/thumb.png; }
fbx() { step fbx 'VRChat: FBX, blend' --in build/lite_atlas.pkl build/tracks_full.pkl --out build/fbx -- bash -ec 'rm -rf build/fbx; python src/fbx.py build/lite_atlas.pkl build/fbx'; }
vrc() { lite; lanes vrm fbx; }
light() { lanes mmd lite; lanes vrm fbx; }
views() { step views '삼면도와 비교' --in out/lab.html out/all_q.glb out/page.glb build/page/motion.bin data/sheet.jpg --out build/cmp_{all,d}.png -- python checks/views.py; }
faces() { step faces '표정 사진' --in out/lab.html out/all_q.glb out/page.glb build/page/motion.bin --out build/faces.png -- python tools/faces.py build/faces.png 4; }
vrcsheet() { step vrcsheet 'VRChat 얼굴 사진' --in build/whale_maid.vrm build/vrmjs --out build/vrcsheet.png -- python tools/vrcsheet.py build/vrcsheet.png; }
pack() {
  lanes views faces vrcsheet
  run pack '배포 묶음' python src/pack.py
  cp build/faces.png out/release/whale_maid_v4_expressions.png; cp build/vrcsheet.png out/release/whale_maid_v4_vrchat_face.png
}

keep() {                                                     # 비교에 쓰는 것만, 저장소와 같은 자리 이름으로
  local d="build/keep/$1" f; rm -rf "$d"; mkdir -p "$d/out" "$d/build/page"
  cp out/{lab,model}.html out/{all_q,page}.glb "$d/out/"; cp build/page/motion.bin "$d/build/page/"
  cp build/{parts,light,lite}.pkl "$d/build/"
  cp build/whale_maid.vrm "$d/build/"; cp -r build/pmx "$d/build/pmx"; echo "남김: $d ($(du -sh "$d" | cut -f1))"
}

T=$SECONDS
case "${1:-all}" in
  all) model '모델: 모양, 그늘, 뼈, 동작, 면 줄이기'; page; soft; light; pack ;;
  web) model '모델 초안: 모양, 그늘, 뼈, 동작, 면 줄이기' draft; page ;;
  again) model '모델: 면 줄이기부터' again; page; soft; light; pack ;;
  page) page ;;
  light) light ;;
  mmd) mmd ;;
  vrc) vrc ;;
  pack) pack ;;
  check) shift; exec python checks/run.py "$@" ;;
  keep) keep "${2:?이름을 적어 주세요. 예: ./make.sh keep v5.1}"; exit 0 ;;
  view) exec xdg-open out/model.html ;;
  *) usage; exit 1 ;;
esac
python src/memo.py trim
printf '끝. %d분 %d초\n' $(((SECONDS - T) / 60)) $(((SECONDS - T) % 60))
