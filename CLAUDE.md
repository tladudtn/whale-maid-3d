# 고래 메이드 3D 모델

삼면도 한 장(`data/sheet.jpg`)을 보고 **코드로** 만든 3D 모델. 파이썬이 모양·색·뼈대·동작을 만들고 웹 뷰어(html+js), MMD(PMX), VRChat(VRM·FBX·unitypackage) 세 판으로 내보낸다. 지금 판은 **v5.3** (v5.2 에서 VRChat 판만 바뀜). 손으로 고친 모델 파일은 없고, 고치려면 코드를 고친다.

- 사용자에게는 한국어로 답한다. 코드 주석도 한국어.
- 결과는 전/후 사진으로 보여 준다. 사용자는 원본 그림과 비교해서 판단한다. **원본과의 비교는 물어보지 말고 직접** 한다(`checks/views.py` 를 돌리고 `build/cmp_all.png`, `cmp_d.png` 를 열어 봄).
- 다음 할 일: `docs/next.md` / 버전별로 바뀐 것과 버린 방법: `docs/history.md`

**고치기 전에 읽을 것.** 코드만 보고 고치면 예전 문제가 되살아난다.

| 무엇을 고치나 | 먼저 읽을 문서 |
|---|---|
| 무엇이든 | `docs/pitfalls.md`: 되풀이된 문제, 원인, 막는 방법, 확인 명령 |
| 비율, 얼굴, 옷의 모양, 색 | `docs/reference.md`: 원본 그림을 px 로 재서 맞추는 방법, 기준 자리, 일부러 다르게 한 것 |
| 두상, 머리카락, 머리띠, 귀 | `docs/hair.md`: 머리카락이 두상에서 뜨는 거리, 지난 문제 |
| 흔들림, 충돌, 리본, 꼬리, 치마 | `docs/physics.md`: 웹·MMD·VRChat 의 물리 값과 분리 규칙 |
| 자료를 새로 가져올 때 | `docs/sources.md`: 참고한 자료와 라이선스 |

## 명령

모두 저장소 맨 위에서 실행한다.

| 명령 | 하는 일 | 2코어에서 걸린 시간 |
|---|---|---|
| `./setup.sh` | 처음 한 번. 빠진 프로그램 확인, venv, npm | 1분 안팎(내려받는 시간 제외) |
| `./make.sh` | 전체 다시 만들기 | 약 20분 |
| `./make.sh again` | 모양은 그대로, 면 줄이기부터 | 약 18분 |
| `./make.sh page` | `web/` 만 고쳤을 때 | 몇 초 |
| `./make.sh light` / `mmd` / `vrc` | 가벼운 판만 | 약 14분 (한쪽이면 절반) |
| `./make.sh check [이름]` | 검사 27가지. 기준과 달라진 줄만 나옴 | 약 9분 |
| `./make.sh keep 이름` | 지금 결과를 `build/keep/이름` 에 남김 (전/후 비교용, 약 300MB) | 1초 |
| `./make.sh view` | 브라우저로 뷰어 열기 | |

전체 만들기와 전체 검사는 오래 걸리니 백그라운드로 돌린다. 출력 전체는 `build/log/`, 검사 결과는 `build/check/`.

### 보는 도구 (`tools/`)

```bash
P=venv/bin/python
$P tools/look.py build/a.png 앞 뒤 얼굴                    # 정해 둔 방향. '방향;가운데;높이' 로 아무 데나
$P tools/look.py build/a.png 앞 --kind=mmd                 # mmd, vrm 판
$P tools/wires.py build/w.png hairBack bangC+bangL+bangR   # 뷰어의 와이어프레임 그대로
$P tools/motions.py build/m.png                            # 동작마다 몇 순간씩
$P tools/compare.py v5.1 build/c.png web                   # keep 으로 남긴 판과 전/후, 다른 화소
$P tools/regular.py build/parts.pkl                        # 파츠별 사각형 칸 비율, 불규칙한 점 비율
$P tools/slimcheck.py                                      # 정밀 모델과의 거리, 비집고 나온 자리
$P tools/prev.py hairBack --slim                           # 한 파츠만 다시 만들어 보기 (1분 안팎)
$P tools/grid.py build/prev_slim.pkl hairBack build/g.png  # 칸만 빠르게 그리기
$P tools/measure.py                                        # 눈동자, 입, 턱 자리를 원본과 px 로 비교
$P tools/faces.py build/f.png 4                            # 표정 모음 (VRChat 판은 vrcsheet.py)
$P tools/hands.py build/h.png                              # 손 모양 7가지 (VRChat 판은 vrmhands.py)
$P tools/sway.py web v5.1                                  # 머리카락 끝이 흔들리는 폭 (mmd, vrm 도 됨)
$P tools/bowrun.py build/r.png v5.1 --wire                 # 허리 리본: 달리는 중과 멈춘 뒤
```

만든 사진은 직접 열어 본 뒤 `xdg-open 파일` 로 사용자에게 띄워 준다. 사용법은 파일마다 맨 위에 적혀 있다.

## 만드는 순서

`make.sh` 가 이 순서로 부른다. 중간 결과는 모두 `build/`, 결과물은 `out/`.

1. `src/build.py`: `parts.build()` 로 파츠 23개(메시 31개)를 만들고 → 뼈 무게(`rig.Skin.bind`) → 그늘(`bake`) → `build/parts_raw.pkl`(정밀 모델, 삼각형 약 41만) → `slim.all(P, 'web')`(격자 조각은 `lattice.py`, 몸은 `quilt.py` 로 줄 단위. 두상은 처음부터 알맞은 칸 수라 줄이지 않음) → `build/parts.pkl` → GLB, 페이지 데이터
2. `web/build.mjs page`: `out/model.html`(파일 하나) 와 `out/site/`(공유용 여러 파일), `src/mksite.py` 가 데이터를 작은 파일로 나눔
3. `src/softbake.py`: 페이지의 흔들림 물리를 GLB 동작에 구움
4. MMD: `light.py`(DETAIL=0.5) → `atlas.py`(정밀 모델에서 그림 굽기) → `pmx.py` → `motion.py`(VMD) → `sagfit.py`(물리 처짐을 재서 `data/sag.json` 보정)
5. VRChat: `light.py`(TRACK=1 DETAIL=0.32, 얼굴은 페이스 트래킹용. 끝에서 `lean.weights` 가 흔들림 뼈의 무게를 합침) → `atlas.py` → `vrm.py` → `fbx.py`(bpy). 내보낼 때 `lean.skeleton` 이 안 쓰는 뼈를 뺌
6. `src/pack.py`: `out/release/` 배포 묶음과 읽어보기

`build/parts.pkl`(웹), `light.pkl`(MMD), `lite.pkl`(VRChat) 은 같은 모양의 목록이다: `[{id, file, label, cat, meshes: [Mesh], pivot, head}]`. `Mesh`(`geo.py`)에는 `v` 점, `tri()` 삼각형, `uv`, `col`, `nrm`, `ao`, `line`(외곽선 굵기), `bi`/`bw`(뼈 번호와 무게), `morph`(표정)가 있다. 사각형 칸은 삼각형 둘 `(a,b,c),(a,c,d)` 로 이어 적는다.

### 파일 찾기

| 고칠 것 | 파일 |
|---|---|
| 얼굴, 눈, 입, 표정 변형 | `face.py`, 표정 한 벌 `expr.py`, 페이스 트래킹 `track.py` |
| 앞머리·구레나룻·바보털 / 뒷머리 가닥 | `hair.py` / `backhair.py` |
| 몸의 모양(음함수), 꼬리 / 속옷 | `body.py` / `drawers.py` |
| 몸, 손, 발의 칸(줄이 지나가는 자리), 겨드랑이 골 | `figure.py`, 조각보 도구 `quilt.py` |
| 옷, 양말, 구두, 리본 / 머리띠, 귀, 리본 모양 | `outfit.py` / `acc.py` |
| 무늬 그림 / 재질 색 | `paint.py` 와 각 파일의 `tex_*` / `mats.py` |
| 뼈, 무게, 흔들림 뼈, 자세 | `rig.py` |
| VRChat 판의 흔들림(뼈 묶음, 충돌 공, 값) | `lean.py`. 읽어보기의 숫자도 여기서 나옴 |
| 동작 / 프리셋 옮기기 | `motion.py` / `retarget.py`, `data/presets/` |
| 격자 조각 겹치기, 줄 단위로 줄이기 (머리카락, 옷, 장신구, 꼬리) | `lattice.py`, `cxx/lattice.cpp` |
| 면 줄이기 전체, 파츠·재질별 허용 오차, 비집고 나온 자리 밀기 | `slim.py`(`looseness`, `CALM`, `nudge`), `cxx/slim.cpp` |
| 닫힌 메시, 합치기 | `solid.py`, `audit.py` |
| 뷰어 화면, 물리, 만화풍 셰이더 | `web/app.js`, `rig.js`, `toon.js`, `model.js` |
| 이 컴퓨터에 맞는 값(크롬, 글꼴, 컴파일) | `here.py` |

### 좌표

- 원본 그림의 px 를 그대로 쓴다. **100px = 1 단위**. 캐릭터의 왼쪽 = +X, 앞 = +Z, 위 = +Y. 발바닥이 0, 정수리가 약 8.5.
- 머리는 `H(px, py, d)`, 몸은 `B(px, py, d)`: 정면 px, 세로 y(아래로 커짐), 측면 px. `CX=347.5`, `CHIN=336`, `SOLE=945`, `NECK_D=845`.
- 거꾸로: `y = CHIN + (CH - Y) * 100`(머리), `d = NECK_D - Z * 100`.
- 파츠 이름의 L/R 은 캐릭터 기준. 표정 변형(`blink_L` 등)의 L/R 은 화면 기준이라 반대다.
- `DETAIL` 환경 변수가 칸 수를 정한다: 1.0 웹, 0.5 MMD, 0.32 VRChat.

## 꼭 지킬 것 (사용자가 하나씩 정한 것)

모양
- 원본 삼면도와 최대한 비슷하게. 비율은 원본의 약 3.6등신, 목은 가늘게(지금 가장 좁은 곳이 얼굴 너비의 19.8%. 20% 를 넘기지 않음), 손가락 비율 맞게.
- 얼굴과 머리 구조가 가장 중요하다. 와이어프레임으로 봐도 깔끔해야 한다.
- **모든 메시는 닫혀 있어야 한다** (구멍 0. `checks/closed.py`).
- 옷·장신구는 저마다 분리되는 모델이되 제자리에 붙어 있다. 눈, 눈썹, 속눈썹, 입도 따로. 앞머리는 가운데·왼쪽·오른쪽, 구레나룻 둘, 바보털로 나뉜 채 유지.
- 옷은 부품을 과하게 늘리지 않는다. 한 벌이 메시 하나.
- 손금은 옅게. 더 강조하지 않는다.

움직임
- **VRChat 판은 PC 성능 등급 Good 을 지킨다** (v5.3). PhysBone 6/8, 움직이는 뼈 64/64, 충돌체 8/8, 충돌 검사 109/128 로 뼈와 충돌체는 한계까지 차 있다. 하나를 더하려면 하나를 뺀다. `./make.sh check rank`
- 꼬리는 처음에 가운데. 동작에 따라 관성으로만 조금 흔들린다. 치마 속을 지나 밑단 아래로 나오고, 치마를 뚫지 않는다.
- 뒷머리는 허리 리본 **바깥**으로 곧게 내려온다. 그래서 뒤쪽 겹침(IoU .858)이 원본 그림보다 낮은 것이 정상이다.
- 머리카락 끝은 조금만 흔들린다.
- 허리 리본은 옷과 따로 움직이는 단단한 조각이다. 치마 천의 뼈 무게를 섞지 않고(섞으면 달릴 때 늘어남), 치마에 밀려나기만 한다. 옷에 파고들지도 않게 한다.

몸
- 속옷(민소매 상의, 러플 드로어즈)은 몸과 한 덩어리이고 벗길 수 없다. 맨몸 모델은 만들지 않는다. 속옷은 넉넉하고 비치지 않고 수수하게. 속바지를 가까이서 찍거나 아래에서 올려다보는 사진은 만들지 않는다.

출처
- 캐릭터 원작 上善无形 「溟月」, 메이드 디자인 ZipZipPipe, **CC BY-NC-SA 4.0**. `src/credit.py` 의 문구가 모든 파일과 페이지 아래에 들어간다. 지우지 않는다. 비상업.
- 새 자료를 가져올 때는 라이선스를 먼저 확인하고 `credit.py`, `pack.py` 에 적는다.

## 머리카락·옷·장신구의 메시 (v5.1 부터)

머리카락, 옷, 장신구, 꼬리, 지느러미 귀는 **반듯한 격자 조각을 겹쳐 담은 것**이다. 조각 하나하나가 닫힌 격자이고, 서로 불리언으로 합치지 않는다. 줄이기도 줄이나 칸을 통째로만 빼서, 남는 칸이 거의 모두 사각형이다(뾰족한 끝만 세모).

- 새 조각은 `grid()`/`shell()`/`plate()`/`tube_shell()`/`strand()` 로 만들어 `lattice.stack([조각…], 이름)` 에 넣으면 된다(격자인지 알아서 알아본다). 겉-단-안감이 한 바퀴 이어진 통은 `lattice.loop()`. **`solid.fuse` 나 `solid.Group` 으로 합치지 않는다** (이음매가 쪼개져 와이어프레임이 지저분해짐).
- 조각에 붙이는 줄이기 설정은 `m.how = dict(…)`: `loose` 허용 오차 배율, `cols={'web': [...]}`/`lines=…` 남길 칸·줄을 직접 정함, `wave=물결 수`(물결마다 같은 칸), `sym=True` 좌우 대칭, `share=(묶음, 줄)` 같은 줄·칸을 쓰는 조각들. 뜻은 `lattice.lat` 의 설명에 있다.
- **속에 묻히는 면은 넉넉히 띄운다.** 웹 판은 겉면에서 1.3px, VRChat 판은 3px 까지 벗어날 수 있다. 안감은 겉에서 4px 이상, 다른 옷 속에 들어가는 끝은 1.5px 이상.
- 줄인 뒤 비집고 나온 자리는 `slim.nudge` 가 점을 조금 밀어 없앤다(웹 1.2px, MMD 1.8px, VRChat 3px 까지). 면을 늘리지 않는다.
- 살갗은 겨드랑이 속감(`outfit.gusset`)이 가린다. 어깨, 소매, 진동둘레를 고치면 `./make.sh check leak` 을 본다.
- 물결 프릴은 물결 하나에 남길 칸을 손수 정한다(`cols=`). 오차에 맡기면 물결마다 3칸만 남아 끝선이 톱니처럼 각진다.

### 몸과 두상 (v5.2 부터)

- **몸**은 격자 조각을 줄을 맞대어 이은 조각보다(`figure.py`). 가슴 둘레 줄이 진동둘레를 지나 팔 둘레 줄이 되고, 손등·손바닥을 지나 손가락 줄이 된다. 줄마다 (묶음 이름, 번호)가 있고, 판마다 남길 번호는 `quilt.lines(이름, 칸 수, 웹, MMD, VRChat)` 한 줄에서 정한다. 조각의 가장자리는 **모든 판에 남는 줄**에 둔다(아니면 그 판에서 갈라짐).
- **두상**은 상자를 부풀린 격자다(`face.head_mesh`). 귀 뒤에서 네 칸이 두 칸으로 합쳐져 뒤통수는 절반 밀도다. `m.asis = True` 라 줄이지 않는다.
- 몸의 칸 수를 바꾸면 겨드랑이의 뼈 무게가 번지는 폭도 달라진다. `./make.sh check leak` 을 본다.

## 고칠 때 순서

1. `./make.sh keep 이전` 으로 지금 판을 남긴다.
2. 코드를 고치고 `tools/prev.py`, `tools/look.py` 로 빨리 확인한다. 원본 그림과도 비교한다.
3. `./make.sh`(면 줄이기만 바꿨으면 `again`) → `./make.sh check`.
4. '실패'는 반드시 고친다. '달라짐'은 숫자가 나빠졌는지 보고 판단한다. 일부러 바꾼 것이면 `./make.sh check --save` 로 기준을 새로 남긴다.
5. `tools/compare.py 이전 …` 으로 전/후 사진을 만들어 보여 주고, 무엇이 나빠졌는지도 말한다.
6. 커밋. `data/sag.json`(물리 처짐을 잰 값)은 MMD 판의 모양이나 물리가 바뀌면 함께 바뀐다. 같이 커밋한다.

모양을 바꿨는데 `slim.py` 가 `닫힘이 깨짐` 이나 `닫히지 않은 메시` 로 멈추면 원인은 거의 새 파츠의 메시다. `python checks/closed.py build/parts_raw.pkl` 로 먼저 확인한다.

## v5.3 기준 값

| | 웹 | MMD | VRChat |
|---|---|---|---|
| 삼각형 | 99,948 | 61,522 | 47,238 (7만 이하 유지) |
| 정밀 모델과의 거리 평균 / 99% | .129 / .78px | .248 / 1.29px | .354 / 1.77px |
| 기본 자세에서 비집고 나온 표본 | 4 | 13 | 15 |

거리와 비집고 나온 표본은 `tools/slimcheck.py` 로 잰 값. 삼면도 겹침(IoU) 앞 .922, 옆 .900, 뒤 .859. 나머지는 `checks/baseline/`.

**다른 컴퓨터에서는 삼각형 수가 조금 다르게 나온다.** CPU 마다 소수점 끝자리가 달라서다. 잘못된 것이 아니니 고치려 하지 말고, 처음 만든 뒤 `./make.sh check` 에 '실패'가 없는지만 본다. '비슷함'은 숫자가 3% 안에서 다른 것. (v5.1 을 다른 CPU 흉내로 만들어 봤을 때 웹 103,958, MMD 64,686, VRChat 47,364개였고 실패는 없었음)

## 알려진 한계

- **실제 Unity, VRChat, MMD 프로그램에서는 열어 보지 못했다.** three.js 의 MMD 로더, three-vrm, glTF 검사기, Blender 다시 불러오기로만 확인했다. 성능 등급은 SDK 창에 나온 v5.2 의 숫자(사용자의 화면)와 셈법이 똑같이 맞는 것까지 확인했다.
- 빠른 동작에서 꼬리가 치마를 스치는 장면이 남아 있다: 웹 3, MMD 10, VRChat 0. 백덤블링에서는 리본도 옷에 파고든다(웹에서 최대 45px).
- 움직일 때 허리 리본이 옷을 스치는 장면: 웹 꼬리 14/1217·고리 3/1217, MMD 꼬리 3/496·고리 6/496, VRChat 꼬리 36/567(최대 4.8px)·고리 0/567.
- VRChat 판은 웹보다 뼈가 적다: 귀(지느러미)는 머리와 한 몸이고, 허리 리본의 고리는 매듭과 한 몸이다. 1초에 한 바퀴 도는 시험에서는 치마 밑단에서 안감이 조금 비친다(33/567 장면).
- 움직일 때 구레나룻이 가슴 쪽 옷을 스치는 장면이 있다(`hair_web` 135, `hair_mmd` 116 장면. `hair_vrm` 50 장면은 대부분 뒷머리 끝과 허리 리본).
- 치마 앞의 작은 리본은 아직 치마 천의 무게를 따라가서, 달리기·춤에서 변 길이가 최대 74% 달라진다.
- v5.1 보다 나빠진 것: VRChat 표정 '화남+우' 를 겹쳤을 때 입가의 접힘(10.3 → 12.2px²), MMD 앞치마 아랫단의 뒤집힌 면(8.6 → 79px², 같은 흰색이라 눈에 안 띔). v5.2 보다 나빠진 것: VRChat 판을 비틀 때 뒷머리 끝이 허리 리본을 스치는 장면(2 → 22/80).

## 게시

공개 페이지: <https://claude.ai/artifact/2CqEmhtSxe12FAgJVEEMRU> (v5.2. 웹 판은 v5.3 에서 바뀌지 않아 다시 올릴 필요 없음). `out/site/` 폴더 전체가 게시본이다. 이 저장소를 고쳐도 페이지는 바뀌지 않는다. 다시 게시하기 전에 `./make.sh check site page` 를 통과시키고, **사용자가 하라고 했을 때만** 게시한다.
