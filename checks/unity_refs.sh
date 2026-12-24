#!/usr/bin/env bash
# checks/unity_package.py 가 항목 구성을 맞춰 볼 실제 유니티 파일을 받아 둠 (비교에만 쓰고 저장소에는 넣지 않음). 이미 있으면 아무것도 안 함
#   esperecyan/VRMConverterForVRChat 의 animations 폴더 (CC0. 도구 자체는 MPL-2.0), bdunderscore/modular-avatar (MIT)
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."; d=build/unity-ref; mkdir -p "$d"
get() { [ -s "$d/$(basename "$2")" ] || curl -fsSL "https://raw.githubusercontent.com/$1/$2" -o "$d/$(basename "$2")"; }
for f in FX.controller VRCExpressionsMenu.asset VRCExpressionParameters.asset; do get esperecyan/VRMConverterForVRChat/3fc17536b15f6add5610d8899636429b482d465d "animations/$f"; done
get bdunderscore/modular-avatar/9ba23209a661c4667e6c8bf0da529ecd8170a4aa UnitTests~/VRChatTests/BlendshapeSyncTests/BSTAnimation.anim
