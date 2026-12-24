# 다음 할 일

## 1. 머리카락 칸을 고르게 (사용자가 물어본 것, 아직 시작 안 함)

와이어프레임에서 머리카락 등의 칸이 들쭉날쭉한 것. 휘고 흔들리는 곳(머리카락, 치마, 관절, 얼굴)은 고르게 하는 것이 맞고, 평평하거나 가려진 곳은 들쭉날쭉해도 괜찮다고 답해 두었다.

지금 값 (`tools/regular.py build/parts.pkl`, 불규칙한 점 = 변 네 개가 만나지 않는 점):

| 파츠 | 불규칙한 점 | 까닭 |
|---|---|---|
| 얼굴 | 5% | 괜찮음 |
| 뒷머리 | 11% | 원래 격자는 고른데 v5.0 의 면 줄이기가 줄의 일부만 접은 곳 |
| 머리띠 프릴 | 33% | 조각을 불리언으로 합친 이음매 |
| 앞머리 셋 | 35~45% | 〃 (`hair.front_pieces()` 의 `solid.fuse`) |
| 구레나룻 둘 | 40~42% | 〃 |

### 1-1. 뒷머리: 줄을 통째로만 접기 (작은 변경)

`slim.slim(..., run=0, tidy=0)` 이면 뿌리에서 끝까지 이어진 줄만 접는다. 미리 재 본 값:

| 판 | 지금: 삼각형 / 불규칙한 점 | 줄 전체만 접으면 | 판 전체 삼각형 |
|---|---|---|---|
| 웹 | 22,202 / 11% | 29,974 / 4% | 약 15.9만 |
| MMD | 12,780 / 15% | 20,222 / 5% | 약 9.7만 |
| VRChat | 7,508 / 20% | 12,624 / 7% | 약 6.7만 (7만 미만이라 들어감) |

`slim.all()` 안의 `over` 목록(파츠마다 `slim.slim` 에 더 넘기는 값)에서 `hairBack` 에 `run=0, tidy=0` 을 더하면 된다. 바보털(`ahoge`)도 같은 방법으로 4% → 2%, 삼각형은 80개쯤 는다. VRChat 은 여유가 약 3천으로 줄어드니 1-2 까지 할 생각이면 뒷머리 가닥의 칸 수(`backhair.rows`, `backhair.mesh` 의 `n`, `sec`)를 처음부터 줄이는 것도 함께 볼 것.

### 1-2. 앞머리, 구레나룻, 머리띠 프릴: 합치지 않은 가닥으로 다시 만들기 (큰 변경)

줄 전체만 접어도 앞머리 45%, 구레나룻 46%, 머리띠 33% 에서 내려가지 않았다. 불리언으로 합친 이음매가 원인이라 만드는 방법을 바꿔야 한다.

- 뒷머리(`backhair.py`)와 같은 방식: 가닥 하나 = 뿌리에서 끝까지 이어진 격자 하나, 닫힌 채로 두고 `solid.stack` 으로 한 메시에 담는다. 가닥끼리는 얹힐 뿐 뚫지 않게 `backhair.relax` 처럼 간격을 벌린다.
- 뿌리는 두피(`hair.scalp()`) 속에 넣어 이음매가 보이지 않게 한다.
- 파츠는 지금처럼 가운데·왼쪽·오른쪽, 구레나룻 좌우로 나뉜 채 유지한다.
- 머리띠 프릴(`acc.headband()`)은 주름 한 바퀴를 격자 하나로 만들고 띠 위에 얹는다.
- 원본 정면의 앞머리 선과 이마 간격을 바꾸지 않는다: `views` 앞 .922 이상, `tools/compare.py` 로 얼굴과 앞머리 확인.

### 확인

```bash
./make.sh keep v5.0        # 시작하기 전에
venv/bin/python tools/regular.py build/keep/v5.0/build/parts.pkl build/parts.pkl
venv/bin/python tools/wires.py build/w.png hairBack bangC+bangL+bangR sideL+sideR headdress
venv/bin/python tools/compare.py v5.0 build/c.png web 앞 옆 얼굴 뒷머리 머리띠
./make.sh check closed views hair_web hair_mmd hair_vrm
```

## 2. 실제 프로그램에서 열어 보기 (사용자의 데스크톱에서만 가능)

지금까지는 대신하는 도구로만 확인했다. `out/release/` 의 묶음 안 `읽어보기.txt` 에 순서가 있다.

- Unity 2022.3.22f1 + ALCOM + VRM Converter for VRChat 으로 변환되는지, 표정 묶음(`whale_maid_face.unitypackage`)의 손동작과 메뉴가 되는지
- Blender 의 MMD Tools 나 MMD 에서 `whale_maid.pmx` 와 `all.vmd` 가 재생되는지, 물리가 튀지 않는지

문제가 나오면 화면을 찍어 두고 `pmx.py`, `vrm.py`, `unitypkg.py` 에서 고친다.

## 3. 남아 있는 작은 것

- MMD 허리 리본이 옷에 파고드는 장면: 꼬리 34/496, 고리 26/496 (v4.9 는 16, 17). 가벼운 판에서 리본 밑 치마 면이 성겨져서 생김.
- 팔을 앞으로 140도까지 들 때 겨드랑이로 보이는 속옷 66px² (v4.9 는 41).
- 뒷머리 가닥이 서로 눌린 자리에서 앞뒤 면이 0.6px 쯤 엇갈린 곳이 있음 (`checks/inside.py`, 보이는 넓이의 약 0.2%). 같은 색이라 눈에는 안 띔. 1-2 를 할 때 `backhair.relax` 에 두께의 아래 한계를 두면 없어질 것으로 보임 (아직 해 보지 않음).
