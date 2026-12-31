# 뼈 무게: 늘어나면 안 되는 것, 비틀리는 곳

벨트, 단추, 리본, 브로치처럼 단단한 것과 허리·관절의 무게를 고치기 전에 읽는다. 흔들림은 [physics.md](physics.md).

## 1. 왜 늘어나나

점마다 뼈 무게가 다르면, 두 뼈가 서로 돌 때 점들이 서로 다른 거리를 움직여 조각이 늘어나거나 찌그러진다. 옷과 살이 붙어 있어서가 아니라 **한 조각 안에서 무게가 바뀌어서** 생긴다.

달리기에서 가슴 뼈는 허리 뼈에 대해 최대 26도 비틀린다 (걷기 15.8도, 춤 18.8도와 앞으로 22도). 예전에는 허리 → 가슴으로 무게가 바뀌는 구간(y 462~514)이 벨트(y 455~502)와 겹쳐 있어서 벨트가 천처럼 비틀렸다.

## 2. 실제 모델링에서 하는 방법 (2026-12-31 조사)

| 방법 | 언제 | 출처 |
|---|---|---|
| 뼈 하나에 100% | 벨트, 갑옷, 버클. 골반 아래에서 벨트 위까지의 점을 모두 골라 골반 뼈 1.0 을 주고, 그 밖의 경계만 부드럽게 | [Autodesk 3ds Max 튜토리얼](https://help.autodesk.com/cloudhelp/2015/ENU/3DSMax-Tutorial/files/GUID-4F676CAA-1C0A-465F-BD0E-19AF4B1F0B14.htm) [열람] |
| 조각 전체에 같은 무게 | 천 위의 단추. 뼈 하나에만 주면 늘어나지는 않아도 천 위에서 미끄러지므로, **바로 밑 천의 무게를 단추 전체에 똑같이** 복사 | [Polycount](https://polycount.com/discussion/136897/skinweighting-buttons-etc-in-maya) [열람], [Daz 포럼](https://www.daz3d.com/forums/discussion/236246/make-an-item-rigid-on-character) [열람] |
| 메시를 나눠 뼈에 매달기 | 칼, 장신구처럼 통째로 떼는 소품 | [Reallusion AccuRIG](https://manual.reallusion.com/Character-Creator-Pose-Tools/ENU/1.0/05-Prerequisite/Preparing-ZB-Model-for-AccuRIG.htm) [열람] |
| 비틀림을 등뼈 여러 개로 나누기 | 허리가 많이 도는 캐릭터. 게임에서는 등뼈 3~4개 | [MotionBuilder](https://download.autodesk.com/global/docs/motionbuilder2014/en_us/files/Character_assets_Defining_a_spine.htm) [제목], [게임 리깅 책](https://www.oreilly.com/library/view/a-complete-guide/9781000934786/xhtml/C_016_c13.xhtml) [제목] |
| 옷에 몸의 무게를 복사 | 몸에 붙는 천. 옷과 살이 같이 움직여 뚫리지 않음 | 위 글들에서 공통 |

[제목] 은 검색 결과의 요약만 본 것이다. MMD 에서 벨트를 다루는 글은 찾지 못했다.

## 3. 이 모델의 규칙

| 무엇 | 무게 | 코드 |
|---|---|---|
| 벨트, 금단추 | 허리 뼈(`spine`) 하나에 100% | `rig.Skin.weights` 의 `apron` |
| 가슴판 단추 | 조각마다 밑의 천 무게의 평균 하나 | 같은 곳 |
| 허리 리본 | 고리·매듭·꼬리 마디마다 제 뼈 | `rig.bits`, `rig.ribbon_lay` |
| 몸과 옷의 비틀림 | 허리 → 가슴은 y 470 → 400, 곧 벨트 위에서만 | `rig.Skin.TURN_Y` |
| 앞머리·구레나룻 위쪽 | 파츠가 아니라 정면에서 본 자리 | `rig.Skin.fringe` |
| 어깨 프릴 | 끝선은 소매, 박음선은 끈과 가슴판 | `rig.Skin.frill` |
| 겨드랑이의 살과 속감 | 거의 같은 무게. 몸의 칸 수를 바꾸면 번지는 폭도 바뀜 | `rig.Skin.bind`, `rig.Skin.soften` |
| 관절 | 넓게 섞음: `ELBOW` .19, `KNEE` (752,790)→(730,812), `ANKLE` (884,906)→(874,910). 좁으면 딱딱하게 꺾임 | `rig.py` |

- **단단한 조각을 새로 넣으면** 닫힌 조각마다 무게를 하나로 만든다. 점마다 다르면 반드시 늘어난다.
- **단단한 띠 밑의 몸과 옷도 같은 뼈를 따르게 한다.** 벨트만 고정하고 비틀림 구간을 그대로 두면 옷이 벨트 밖으로 나온다 (달리기 4.7px, 춤 14px).
- 세 판이 같은 무게(`build/parts_raw.pkl`)를 쓰므로 `rig.py` 한 곳만 고친다.
- 아직 안 맞는 것: 치마 앞의 작은 리본 둘은 치마 천의 무게를 따른다.

## 4. 고친 결과 (웹, 변 길이가 가장 많이 늘어난 비율)

| | 걷기 | 달리기 | 춤 |
|---|---|---|---|
| 벨트 | 36% → 0 | 46% → 0 | 60% → 0 |
| 금단추 | 37% → 0 | 47% → 0 | 45% → 0 |

대신 비틀림이 벨트 위로 모여, 달리기에서 블라우스와 가슴판의 늘어남은 커졌다 (가장 심한 0.5% 를 뺀 최대가 약 15% → 40%). 천이라 주름선이 비스듬해지는 정도로 보인다.

확인: 달리기 1.0 / 1.4 / 1.53초를 정면에서 확대해 본다. `./make.sh check shoulder ribbon_web leak limbs`.
