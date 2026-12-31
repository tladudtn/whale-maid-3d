# 고래 메이드 3D 모델 (v5.6)

```bash
./setup.sh        # 처음 한 번 (빠진 프로그램이 있으면 설치 명령을 알려 줌)
./make.sh         # 전체 만들기
./make.sh view    # 브라우저로 보기
```

![여러 방향에서 본 모습](doc/views.jpg)

삼면도 한 장(`data/sheet.jpg`)을 보고 코드로 만든 3D 모델입니다. 모델 파일을 손으로 고친 곳은 없고, 이 저장소의 코드가 처음부터 끝까지 다시 만듭니다.

| 판 | 결과 | 삼각형 |
|---|---|---|
| 웹 뷰어 (html + js) | `out/model.html`(파일 하나), `out/site/`(공유용), `out/whale_maid_v4.glb` | 96,298 |
| MMD | `out/release/whale_maid_v4_MMD.zip` (PMX, 물리, 동작 8개와 이어 붙인 것) | 61,958 |
| VRChat | `out/release/whale_maid_v4_VRChat.zip` (VRM, FBX, blend, 표정 묶음). PC 성능 등급 Good | 47,666 |

공개된 뷰어: <https://claude.ai/artifact/2CqEmhtSxe12FAgJVEEMRU>

## claude-code 로 이어서 작업하기

```bash
cd whale-maid-3d
claude
```

`CLAUDE.md` 를 알아서 읽습니다. 구조, 좌표, 지금까지 정한 것, 검사 방법이 거기에 있고, 무엇을 고칠 때 어느 문서를 먼저 읽을지도 적혀 있습니다. 첫 말로는 이런 것이 좋습니다.

- `doc/next.md 1 진행하려는데 순서 알려줘` (Unity, MMD 에서 실제로 열어 보기)
- `앞머리 가운데 가닥을 조금 짧게 해줘` (모양 고치기: 전/후 사진을 만들어 보여 줍니다)

## 폴더

| 폴더 | 내용 |
|---|---|
| `src/` | 모델을 만들고 내보내는 파이썬 코드 |
| `web/` | 뷰어 페이지 (three.js) |
| `checks/` | 검사 34가지와 v5.6 의 결과(`baseline/`) |
| `tools/` | 사진, 와이어프레임, 전/후 비교 |
| `data/` | 원본 삼면도, 동작 프리셋(CC0), 잰 값 |
| `doc/` | 모델링에 필요한 것만 추린 문서. 아래 표 |
| `old-doc/` | 추리기 전의 문서 원본 (v5.6 까지. 더 고치지 않음) |
| `build/`, `out/` | 만들어지는 것 (저장소에는 넣지 않음) |

| 문서 | 내용 |
|---|---|
| [pitfalls.md](doc/pitfalls.md) | 되풀이된 문제: 증상, 원인, 막는 방법, 확인 명령 |
| [reference.md](doc/reference.md) | 원본 삼면도를 px 로 재서 거의 같게 맞추는 방법, 기준 자리, 비율, 색 |
| [hair.md](doc/hair.md) | 두상과 머리카락: 뜨는 거리, 지난 문제, 간격 검사 |
| [physics.md](doc/physics.md) | 머리카락·꼬리·치마·리본의 관성, 충돌, 분리 규칙 (웹, MMD, VRChat) |
| [skinning.md](doc/skinning.md) | 뼈 무게: 벨트·단추처럼 늘어나면 안 되는 것, 허리의 비틀림 |
| [feedback.md](doc/feedback.md) | 웹 세션에서 사용자가 정한 것 |
| [sources.md](doc/sources.md) | 참고한 자료, 어디에 썼는지, 라이선스 |
| [history.md](doc/history.md) | 버전 기록, 해 보고 버린 방법 |
| [next.md](doc/next.md) | 다음 할 일, 남아 있는 문제 |

![와이어프레임](doc/wires.jpg)

## 출처와 이용 조건

캐릭터 원작 上善无形 「溟月(밍웨)」, 메이드 디자인 ZipZipPipe, [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). 비상업, 출처 표기, 같은 조건으로 공유. 자세한 것은 [LICENSE.md](LICENSE.md).
