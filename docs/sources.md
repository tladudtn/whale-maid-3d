# 참고한 자료

무엇을 보고 만들었는지, 어디에 썼는지, 라이선스가 무엇인지. 2026-12-24 에 정리했다.

- 만드는 동안 한 웹 검색과 읽은 페이지의 기록은 남아 있지 않다. 대신 **그때 실제로 내려받은 파일**이 작업 공간에 남아 있어, 1절은 그 파일의 주소와 라이선스를 직접 열어 확인했다.
- 3절은 나중에 같은 주제로 다시 찾은 글이다. 당시에 본 글과 같다는 뜻은 아니다.
- 확인 표시: **[열람]** 본문을 확인함, **[제목]** 검색 결과의 제목과 주소만 확인함, **[미확인]** 열지 못함.

## 1. 실제로 내려받은 자료

### 결과물에 들어간 것

| 자료 | 라이선스 (확인한 곳) | 쓴 곳 |
|---|---|---|
| 원본 삼면도 (`data/sheet.jpg`). 캐릭터 上善无形 「溟月」, 메이드 디자인 ZipZipPipe | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/): 출처 표기, 비상업, 같은 조건으로 공유 | 모델 전체. 문구는 `src/credit.py` |
| 동작: [Mesh2Motion](https://github.com/Mesh2Motion/mesh2motion-app) (받은 판 342da14). Quaternius 의 [Universal Animation Library](https://quaternius.com/packs/universalanimationlibrary.html) 에서 온 것을 포함 | 모델·리그·동작 CC0, 코드 MIT (저장소의 `LICENSE-CC0.MD`, `LICENSE-MIT.MD`) | `data/presets/` 8개 → `src/retarget.py`, `src/motion.py` |
| VRM Converter for VRChat 의 [`animations` 폴더](https://github.com/esperecyan/VRMConverterForVRChat/tree/master/animations) (3fc1753) | 그 폴더만 CC0 (`animations/LICENSE.txt`), 도구 자체는 MPL-2.0 (`LICENSE.md`) | 표정 묶음의 파일 항목 구성 (`src/unitypkg.py`), 비교 검사 (`checks/unity_refs.sh`) |

### 재거나 비교하는 데만 쓴 것 (결과물과 저장소에 없음)

| 자료 | 라이선스 (확인한 곳) | 무엇을 봤나 |
|---|---|---|
| VRoid 베타 샘플 Sendagaya Shino ([madjin/vrm-samples](https://github.com/madjin/vrm-samples), e16eb18) | CC0 (VRM 파일 안의 `licenseName`) | 이마~앞머리 간격, 얼굴 단면, 표정에서 입·눈·눈썹이 움직이는 비율 → `src/face.py`, `src/expr.py`, [hair.md](hair.md) |
| VRoid 베타 샘플 HairSample Female (같은 곳) | CC0 (위와 같음) | 이마~앞머리 간격, 머리카락 가닥의 간격과 폭 → `src/backhair.py` |
| 같은 곳의 Sendagaya Shibu, Sakurada Fumiriya, Darkness Shibu, Orion(Polygonal Mind) | 모두 CC0 (위와 같음) | 받아서 훑어봄. 수치를 옮기지는 않음 |
| Seed-san (VirtualCast, 같은 곳) | VRM 라이선스 1.0 (파일 안의 `licenseUrl`) | 머리카락 구조와 셰이더 비교. 수치를 옮기지는 않음 |
| [VRM1_Constraint_Twist_Sample](https://github.com/pixiv/three-vrm) (pixiv) | VRM 라이선스 1.0 (파일 안의 `licenseUrl`) | 처음 만든 뷰어가 VRM 을 읽는지 시험 |
| SD 유니티짱 ([com.unity.toonshader](https://github.com/Unity-Technologies/com.unity.toonshader) 의 예제) | 받은 폴더에 표기가 없음. 유니티짱 캐릭터는 유니티짱 라이선스(UCL)로 알려져 있음 [미확인]. 파일을 가져다 쓰지 않음 | SD 캐릭터의 얼굴·손 구조 (v3 까지) |
| [chibi-character-kit](https://github.com/iihciyekub/chibi-character-kit) | 그림 자산은 열린 라이선스가 **아님** (`NOTICE.md`) | 눈으로만 비교. 가져온 것 없음 |
| [Modular Avatar](https://github.com/bdunderscore/modular-avatar) (9ba2320) | MIT, 단 `Editor/images` 의 로고는 제외 (`COPYING.md`) | 표정 클립 파일의 항목 구성 비교 (`checks/unity_refs.sh`) |
| [Combo Gesture Expressions](https://github.com/hai-vr/combo-gesture-expressions-av3) | MIT (`LICENSE`) | 손동작에 표정을 나누는 방식 |
| VRM Converter for VRChat 41.5.2 와 [UniVRMExtensions](https://github.com/esperecyan/UniVRMExtensions) 10.4.0 의 소스 | MPL-2.0, MIT | 흔들림이 PhysBone 으로 바뀌는 셈법 → `src/lean.py`. 변환기가 만드는 FX 에 빈 클립이 들어 있음 |
| [VRCQuestTools](https://github.com/kurotu/VRCQuestTools) 의 `AvatarDynamics.cs` | MIT (`LICENSE`) | PhysBone 의 뼈·충돌체·충돌 검사를 세는 법 → `checks/vrcrank.py` (식만 옮김) |
| [UniVRM](https://github.com/vrm-c/UniVRM) 의 흔들림 소스 (2026-12-09 판) | MIT (`LICENSE.txt`) | 길이가 0 인 뿌리 뼈가 가만히 있는지 → `src/lean.py` |
| [cmu-mocap](https://github.com/una-dinosauria/cmu-mocap) | 저장소에 라이선스 파일이 없음 | 동작 후보로 받았으나 쓰지 않음 |
| [blender_mmd_tools](https://github.com/MMD-Blender/blender_mmd_tools) | 확인 안 함 | PMX 확인용으로 받았으나 실행하지 않음 |

VRoid 샘플이라고 모두 CC0 는 아니다. [OpenGameArt 의 정리](https://opengameart.org/content/vroid-studio-cc0-models) [열람, 제3자]에 따르면 AvatarSample A~C 는 조건이 더 까다롭다. 다른 샘플을 쓰려면 파일 안의 표기를 먼저 본다.

## 2. 저장소에 처음부터 적혀 있던 글

| 자료 | 쓴 곳 | 배운 점 |
|---|---|---|
| [CHARM: 제어점으로 만드는 만화풍 머리카락](https://arxiv.org/abs/2509.21114) [열람] | `src/backhair.py`, `src/hair.py` | 가닥 하나는 위치·폭·두께를 가진 점들의 줄로 적을 수 있고, 그 값에서 격자 메시를 만들 수 있다 |
| [Quadrilateral Mesh Simplification](https://www.sci.utah.edu/~csilva/papers/siggraph-asia2008.pdf) (Daniels 외) [열람] | `src/lattice.py`, `src/quilt.py` | 사각형을 지키며 줄이려면 이어진 칸의 띠를 통째로 없앤다 |
| [arXiv 2411.16874](https://arxiv.org/abs/2411.16874) [열람] | 참고만 | 변을 하나씩 접으면 순서와 비용을 손봐도 사각형이 모두 남는다는 보장은 없다 |
| [VRoid 모델의 VRChat 성능 등급 올리기](https://note.com/mizuinokima/n/ne0fc833730f2) (水井軒間) [열람] | 참고만 | 가닥 단면에서 보이지 않는 뒤쪽 면을 없애면 겉모습을 크게 바꾸지 않고 줄어든다 |
| [VRChat 페이스 트래킹 공식 안내](https://creators.vrchat.com/avatars/face-tracking/) [열람] | `src/track.py` | 변형 이름이 정확히 같아야 이어지고, 기준은 Unified Expressions 다 |

`src/pack.py` 의 읽어보기에 나가는 링크 가운데 [VRM Converter 저장소 주소](https://esperecyan.github.io/VRMConverterForVRChat/registry.json)와 [Linux 웹캠 포럼 글](https://ask.vrchat.com/t/selfie-expression-linux/43839)은 이번에 열어 보지 못했다 [미확인].

## 3. 나중에 다시 찾아 확인한 글

| 주제 | 자료 | 배운 점 |
|---|---|---|
| 등신 | [ちびキャラの体の比率](https://tips.clip-studio.com/ja-jp/articles/4829?org=1) (CLIP STUDIO TIPS) [열람] | 치비는 대략 1.75~3등신. 이 모델의 3.6등신은 원본 그림을 따른 값이므로 일반 기준에 맞춰 줄이지 않는다 |
| 얼굴·관절의 칸 | [Topology](https://michael-vl.github.io/learning-wiki/blender/topology/) (개인 위키) [열람] | 눈과 입은 고리로 두르고, 굽는 관절에는 고리를 셋 이상. 변이 넷이 아닌 점은 접히는 선을 피해 평평한 곳에. 3갈래·5갈래 한 쌍으로 사각형을 지키며 줄 수를 줄일 수 있다 |
| 메이드복 | [メイド服](https://ja.wikipedia.org/wiki/%E3%83%A1%E3%82%A4%E3%83%89%E6%9C%8D) (위키백과) [열람] | 어두운 원피스, 흰 깃과 소매단, 프릴 앞치마, 머리 장식. 실제 모양의 기준은 `data/sheet.jpg` |
| VRM 흔들림 | [VRM 0.0 사양](https://github.com/vrm-c/vrm-specification/blob/master/specification/0.0/README.md) [열람] | 뼈 묶음마다 되돌아오는 힘·중력·감쇠·충돌 반지름. 충돌체는 뼈에 붙인 구 |
| VRChat 등급 | [Avatar Performance Ranking](https://creators.vrchat.com/avatars/avatar-performance-ranking-system/) [열람] | PC 는 삼각형 70,000 이하가 Good, 32,000 이하가 Excellent. 모바일은 20,000 을 넘으면 가장 낮은 등급. **종합 등급은 항목 가운데 가장 나쁜 것**을 따르므로 PhysBone 수도 함께 맞춘다 (`checks/vrcrank.py`) |
| PhysBone | [PhysBones](https://creators.vrchat.com/avatars/avatar-dynamics/physbones/) [열람] | 갈라지는 뿌리는 Multi Child Type 이 Ignore 면 움직이지 않는다. 마지막 뼈를 움직이려면 끝 뼈나 Endpoint Position 이 있어야 한다. 등급의 한계는 위 문서의 표 |
| SDK 의 'Box' mipmap 경고 | [피드백 게시판 글](https://feedback.vrchat.com/sdk-bug-reports/p/sdk-box-mipmap-filtering-alerts-break-normal-maps), [SDK 3.7.1 안내](https://creators.vrchat.com/releases/release-3-7-1) [열람] | 유니티의 기본값이 Box 라서 나온다. SDK 창의 Auto Fix 가 Kaiser 로 바꾸고, 그러면 VRChat 의 더 선명한 줄이기(DPID)가 쓰인다. 노멀맵에는 Box 가 맞는데, 이 모델에는 노멀맵이 없다 |
| glTF 압축 | [KHR_mesh_quantization](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_mesh_quantization/README.md) [열람] | 점 속성을 작은 정수로 담는 확장. 쓴 파일은 필수 확장으로 적어야 한다 (`src/glb.py`) |

머리카락 속과 뼈 (2026-12-26, v5.5 를 만들며 찾음)

| 주제 | 자료 | 배운 점 |
|---|---|---|
| 뒷머리 속 막기 | [Blender 로 여자 캐릭터 만들기 7회](https://original-game.com/blender-female-character/7) [열람] | 앞·옆·뒤가 틈 없이 겹치게 맞춘 뒤, 뒷머리 **안쪽**에 가르마마다 면을 붙이고 이마선·목덜미 쪽으로 늘려 구멍을 막는다. 뼈 이야기는 없음 |
| 두피 가리기 | [뒷머리 만들기](https://note.com/mizunovrcnote/n/na0b76d8edb03) (ミズノ) [열람] | 첫 가닥은 옆머리에서 뒤로 넘어가는 가닥. 이웃과 조금씩 겹치며 두피가 안 보일 때까지 더하고(한쪽 7가닥), 모든 방향에서 두피가 보이는지 확인 |
| 속머리와 뼈 | [머리카락 무게 칠하기](https://note.com/mizunovrcnote/n/n2c817f6181ec) (같은 이) [열람] | 앞머리는 줄마다 뼈 3개. 두피 가까운 머리는 머리 뼈의 몫을 크게. **두피를 가리려고 뒤통수에 붙인 머리에는 흔들림도 뼈도 필요 없음** |
| 뼈의 수와 뿌리 | [흔들리는 머리의 뼈 자리](https://note.com/gasoko0150/n/ne1915874ff10) (がそこ) [열람] | 앞머리·외가닥은 2개, 긴 머리는 4~5개. 흔들림이 시작되는 자리는 앞머리는 이마선 아래, 옆머리는 관자놀이 아래, 뒷머리는 귀뿌리 아래. 너무 많거나 뿌리가 높으면 물속의 미역처럼 흔들림 |

샘플에서 잰 흔들림 사슬 (CC0, 1절의 VRoid 베타 샘플. 관절 수는 끝점까지 센 것이라 움직이는 뼈는 하나 적음):

| 샘플 | 앞머리 | 옆머리 | 뒷머리 |
|---|---|---|---|
| Shino (긴 머리) | 7개, 관절 3 | 5개, 관절 4~5 | 3개, 관절 6~7 |
| Shibu (단발) | 9개, 관절 3~4 | 2개, 관절 3 | 3개, 관절 3 |
| Fumiriya (짧은 머리) | 7개, 관절 3 | 4개, 관절 2~3 | 2개, 관절 3 |
| HairSample Female (양갈래) | 3개, 관절 2 | 4개, 관절 2~3 | 없음 |
| 이 모델 v5.5 (웹, MMD) | 3개, 관절 3 | 위쪽 2개 관절 3, 아래쪽 2개 관절 5 | 7개, 관절 6 |

Shino, Shibu, HairSample 은 뒤통수에서 목덜미까지 두상에 붙은 머리카락 면이 따로 있고, 뒤 아래에서 봐도 뒤통수 맨살이 보이지 않는다. VRM 0.x 파일은 -Z 를 보므로, 앞뒤를 셀 때 파일의 좌표를 그대로 쓰면 앞머리와 뒷머리가 뒤바뀐다.

제목만 확인한 것: [넨도로이드 소개](https://www.goodsmile.com/en/aboutnendoroids), [CC 얼굴 토폴로지 안내](https://wiki.reallusion.com/Content_Dev:CC_Face_Topology_Guide), [OpenSubdiv 모델링 주의점](https://graphics.pixar.com/opensubdiv/docs/mod_notes.html), [PMX 2.1 형식 정리](https://notabug.org/bzt/model3d/src/master/docs/pmx_format.md?lang=fi-FI), [babylon-mmd 의 PMX 설명](https://noname0310.github.io/babylon-mmd/docs/reference/understanding-mmd-behaviour/introduction-to-pmx-and-pmd).

자료를 찾지 못한 주제: VRChat 손동작 공식 문서, three.js 스키닝 문서, 관성·충돌·물리 분리 설계를 다룬 글. 이 저장소의 물리 값은 글이 아니라 **직접 재면서** 정한 것이다 ([physics.md](physics.md)).

## 4. 자료를 새로 가져올 때

1. 라이선스를 먼저 본다. 파일 안의 표기(VRM 의 `meta`), 저장소의 `LICENSE`·`COPYING`·`NOTICE`, 폴더마다 따로 있는 라이선스까지 본다. 저장소 전체와 폴더의 조건이 다를 수 있다.
2. 결과물에 들어가면 `src/credit.py`, `src/pack.py`, `LICENSE.md`, 이 문서에 적는다.
3. 재기만 했으면 이 문서에 무엇을 쟀는지, 어느 파일인지 적는다. 받은 파일은 저장소에 넣지 않는다.
4. 받은 곳의 판(커밋 번호)을 함께 적는다.
