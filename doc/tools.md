# 도구 활용 방법

모두 저장소 맨 위에서 돌린다. `P=venv/bin/python`. 사용법은 파일마다 맨 위에도 적혀 있다. 처음이면 [guide.md](guide.md) 부터.

## 1. 하려는 일로 찾기

| 하려는 일 | 명령 | 볼 것 |
|---|---|---|
| **재기** | | |
| 원본을 눈금과 함께 확대 | `$P tools/crop.py build/c.png 230 100 470 345 4` | 눈금 숫자가 코드의 px |
| 높이마다 윤곽을 숫자로 | `$P tools/crop.py rows 100 940 20` | y 마다 정면, 옆, 뒤의 구간 |
| 새 그림을 좌표에 맞추기 | `$P tools/mksheet.py …` | [guide.md](guide.md) 5-2 |
| **만들기** | | |
| 파츠 하나만 다시 | `$P tools/prev.py hairBack` | `build/prev.glb`. 대개 10~20초, 얼굴 30초, 몸(`base`) 1분 |
| 초안과 뷰어까지 | `./make.sh web` | 1~2px 비집고 나온 자리가 남을 수 있음 |
| 뷰어 코드만 고쳤을 때 | `./make.sh page` | |
| 전부 | `./make.sh` | |
| **보기** | | |
| 아무 방향에서 | `$P tools/look.py build/a.png 앞 얼굴 '.6,.3,.8;0,6.9,0;3.4'` | '보는 방향;가운데;담을 높이' |
| 파츠를 벗기거나 하나만 | `tools/look.py … --hide=dress,apron`, `--only=hairBack` | |
| 방금 만든 파츠 | `tools/look.py … --glb=build/prev.glb` | |
| MMD, VRChat 판 | `tools/look.py … --kind=mmd`, `--kind=vrm` | |
| 와이어프레임 | `$P tools/wires.py build/w.png hairBack` | 칸이 고른지, 한 점에 몰리지 않는지 |
| 동작의 순간들 | `$P tools/motions.py build/m.png 'run:1,1.2,1.4:-.7,.1,.7'` | '동작:초:보는 방향' |
| 백덤블링, 달리기의 옷 | `$P tools/flip.py build/f.png web` | |
| 표정 / 손 모양 | `$P tools/faces.py build/f.png 4` / `$P tools/hands.py build/h.png` | |
| **비교하기** | | |
| 원본과 | `$P checks/views.py` | `build/cmp_all.png`, `build/cmp_d.png` |
| 눈, 입, 턱의 자리 | `$P tools/measure.py` | px 차이와 `build/overlay.png` |
| 고치기 전과 | `./make.sh keep 이전` → 고침 → `$P tools/compare.py 이전 build/c.png web` | 맨 아랫줄의 빨간 화소가 바뀐 곳 |
| **검사하기** | | |
| 웹 판만 / 모두 | `./make.sh check web` / `./make.sh check` | '실패'는 고치고 '달라짐'은 판단 |
| 고른 것만 | `./make.sh check closed leak` | 결과 전체는 `build/check/` |
| 줄인 판이 얼마나 다른지 | `$P tools/slimcheck.py` | 거리(px), 비집고 나온 표본 |
| 칸이 얼마나 고른지 | `$P tools/regular.py build/parts.pkl` | 사각형 칸의 비율 |

## 2. 작업마다 도구를 부르는 때

어느 작업이든 틀은 같다. **시작 전에 재고 남긴다 → 고치는 동안은 빠른 것만 → 넘어가기 전에 원본과 비교하고 검사한다.**

| 때 | 부르는 것 | 왜 이때인가 |
|---|---|---|
| 시작 전 | `./make.sh keep 이전`(전체를 한 번 만든 뒤라야 됨), `tools/crop.py` | 고친 뒤에는 이전 판을 다시 만들 수 없고, 재지 않으면 눈대중이 됨 |
| 숫자를 바꿀 때마다 | `tools/prev.py 파츠` → `tools/look.py … --glb=build/prev.glb` | 10초~1분. 뷰어까지 만들면 1분 안팎, 전체는 10분 |
| 파츠 하나가 맘에 들면 | `./make.sh web` → `checks/views.py` → `./make.sh check web` | 다른 파츠와 붙는 자리, 뼈 무게, 흔들림은 여기서만 보임 |
| 그 작업이 끝나면 | `./make.sh` → `./make.sh check` → `tools/compare.py 이전 …` | 가벼운 판의 문제는 여기서만 보임. 오래 걸리니 뒤에서 돌림 |

작업마다 무엇을 부르는지:

| 작업 | 시작 전 | 고치는 동안 | 넘어가기 전 |
|---|---|---|---|
| **재기** | `tools/mksheet.py`(새 그림일 때), `tools/crop.py rows` | `tools/crop.py` 로 확대해 읽기 | 읽은 값을 [reference.md](reference.md) 의 표에 적음 |
| **몸** | `crop.py rows` 로 팔다리 폭 | `prev.py base`, `look.py 앞 옆 뒤` | `checks/views.py`, `check closed leak` |
| **얼굴, 표정** | `crop.py` 8배로 눈과 입 | `prev.py face,eyeWhite,iris,lashes,brows,mouth`, `look.py 얼굴` | `tools/measure.py`(2px 안. 새 캐릭터면 먼저 눈·입의 상자와 색을 바꿈), `tools/faces.py`, `check eyes fold` |
| **머리카락** | `crop.py` 로 가닥의 끝. [hair.md](hair.md) | `prev.py bangC`, `look.py 얼굴 뒷머리` 와 위·아래에서 | `check hairgap`, `tools/wires.py` |
| **옷** | `crop.py rows` 로 치마와 소매 폭 | `prev.py dress --slim`, `look.py 상체 치마` | `check closed leak inside`, `tools/wires.py`, 하나씩 벗겨 보기 |
| **무늬, 색** | `crop.py` 로 무늬의 자리 | `prev.py`, `look.py` | 원본 옆에 두고 봄 (`build/cmp_all.png`) |
| **뼈 무게** | `tools/motions.py` 로 지금 모습. [skinning.md](skinning.md) | `./make.sh web`, `motions.py` 로 달리기를 가까이서 | `check shoulder leak sway` |
| **동작** | `motions.py`, `check joints` | `./make.sh web`, `motions.py` | `check joints limbs fast_web`, `tools/flip.py` |
| **흔들림** | `tools/sway.py web`. [physics.md](physics.md) | `./make.sh page`, `tools/bowrun.py`, `flip.py` | `check sway hair_web ribbon_web tail_web fast_web` |
| **면 줄이기** | `tools/slimcheck.py`, `regular.py`. [mesh.md](mesh.md) | `prev.py 파츠 --slim` → `tools/grid.py` | `./make.sh again`, `check closed thin inside`, 세 판을 확대해서 |
| **MMD, VRChat** | 웹 판이 다 된 뒤에 시작 | `./make.sh mmd` 또는 `vrc`, `look.py --kind=` | `check pmx valid rank unity`, `fast_mmd`, `fast_vrm` |
| **문서, 공개** | `./make.sh check` 에 실패 없음 | `tools/readme.py` | `check docs site page` |

- **`prev.py` 로는 움직임, 다른 파츠와의 뼈 무게, 가벼운 판을 판단하지 않는다.** 모양과 색만 본다.
- `web/` 만 고쳤으면 모델을 다시 만들지 않는다. `./make.sh page` 면 된다.
- 사진은 찍기만 하지 말고 **열어 본다**. 검사를 통과해도 그림이 이상하면 끝난 것이 아니다.
- `check --save` 는 일부러 바꾼 것이 그림으로도 확인된 뒤에만 한다. 먼저 하면 나빠진 것이 새 기준이 된다.
- 전체 만들기와 전체 검사는 겹쳐 돌리지 않는다(메모리가 모자랄 수 있음).

한 번 도는 예 (앞치마):

```bash
./make.sh keep 이전
$P tools/prev.py apron && $P tools/look.py build/a.png 상체 --glb=build/prev.glb      # 맘에 들 때까지 되풀이
./make.sh web && $P checks/views.py && ./make.sh check web
./make.sh && ./make.sh check                                                          # 끝에 한 번
$P tools/compare.py 이전 build/c.png web
```

## 3. 이상한 것의 원인 찾기

1. **무엇인지:** 이상한 조각이 어느 파츠인지는 하나씩 벗겨서 찾는다. 벗겼을 때 사라지는 파츠가 범인이다.

   ```bash
   for i in dress apron hairBack; do $P tools/look.py build/no_${i}.png 치마 --hide=$i; done
   ```

2. **언제부터인지:** `keep` 으로 남긴 판이 있으면 `tools/look.py … --keep=이전` 으로 같은 자리를 찍는다.
3. **모양인지 움직임인지:** `tools/look.py` 는 서 있는 모델이다. 여기서도 보이면 모양이나 색, 안 보이면 뼈 무게나 흔들림 쪽이다.
4. **줄이면서 생겼는지:** `$P tools/look.py build/a.png 치마 --glb=build/prev.glb`(줄이기 전)에서 멀쩡하면 면 줄이기 쪽이다.
5. 원인을 알았으면 [pitfalls.md](pitfalls.md) 에서 같은 증상을 찾는다.

## 4. 숫자를 읽을 때

- **IoU 는 윤곽만 본다.** 얼룩, 뚫림, 뭉개진 무늬는 거의 안 나타난다. 그림을 연다.
- 움직임 검사의 숫자는 시작 시각에 따라 달라진다. 한 번 잰 값으로 나아졌다고 하지 않는다.
- 화면 속도(fps)는 브라우저 창이 묶을 수 있다. 빨라졌는지는 한 장을 셈하고 그리는 데 걸린 ms 로 본다. 자동으로 여는 크롬은 그래픽 카드를 안 쓸 때가 있어 그리는 속도를 재는 데 맞지 않는다.

## 5. 쓰는 프로그램

| 프로그램 | 하는 일 |
|---|---|
| Python: numpy, scipy, trimesh, scikit-image | 모양, 뼈 무게, 동작, 전체 흐름 |
| cairo, Pillow, OpenCV | 무늬 그림 그리기, 원본과 비교 |
| C++ (`src/cxx/`), C | 면 줄이기, 그림 굽기 |
| Rust (`src/rust/quick.rs`) | 광선, 점 밀기, 동작 옮기기처럼 느린 계산 |
| three.js, esbuild | 웹 뷰어와 흔들림 물리, 파일 하나로 묶기 |
| Chromium + Playwright | 뷰어를 자동으로 열어 사진과 검사 |
| Blender (`bpy`) | VRChat 용 FBX |

3D 프로그램으로 빚거나, 이미지를 3D 로 바꿔 주는 AI 를 쓰지 않는다.
