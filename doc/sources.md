# 참고한 자료와 라이선스

모델에 쓴 것과 배운 점만 둔다. 받아서 훑어보기만 한 것까지의 전체 목록은 [old-doc/sources.md](../old-doc/sources.md). 표시: **[열람]** 본문을 확인함, **[제목]** 검색 결과의 요약만 봄.

## 1. 결과물에 들어간 것

| 자료 | 라이선스 | 쓴 곳 |
|---|---|---|
| 원본 삼면도 (`data/sheet.jpg`). 캐릭터 上善无形 「溟月」, 메이드 디자인 ZipZipPipe | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | 모델 전체. 문구는 `src/credit.py` |
| 동작: [Mesh2Motion](https://github.com/Mesh2Motion/mesh2motion-app), Quaternius [Universal Animation Library](https://quaternius.com/packs/universalanimationlibrary.html) | 모델·동작 CC0, 코드 MIT | `data/presets/`, `src/retarget.py` |
| VRM Converter for VRChat 의 [`animations` 폴더](https://github.com/esperecyan/VRMConverterForVRChat/tree/master/animations) | 그 폴더만 CC0 | `src/unitypkg.py` |

## 2. 재기만 한 것 (저장소에 없음)

| 자료 | 라이선스 | 무엇을 쟀나 |
|---|---|---|
| VRoid 베타 샘플 Sendagaya Shino, HairSample Female ([madjin/vrm-samples](https://github.com/madjin/vrm-samples)) | CC0 (파일 안의 표기) | 이마~앞머리 간격, 가닥의 간격과 폭, 표정 비율 |
| SD 유니티짱 ([com.unity.toonshader](https://github.com/Unity-Technologies/com.unity.toonshader) 의 예제) | 표기 없음. 파일을 쓰지 않음 | SD 얼굴의 윤곽과 고리 |
| [VRCQuestTools](https://github.com/kurotu/VRCQuestTools) 의 `AvatarDynamics.cs`, [UniVRMExtensions](https://github.com/esperecyan/UniVRMExtensions), [UniVRM](https://github.com/vrm-c/UniVRM) | MIT | PhysBone 세는 법, 흔들림이 바뀌는 셈법 |

VRoid 샘플이라고 모두 CC0 는 아니다. 파일 안의 표기를 먼저 본다.

## 3. 배운 점

| 주제 | 자료 | 배운 점 |
|---|---|---|
| 단단한 것의 뼈 무게 | [skinning.md](skinning.md) 의 표 | 뼈 하나에 100%, 또는 조각 전체에 같은 무게 |
| 가닥의 구조 | [CHARM](https://arxiv.org/abs/2509.21114) [열람] | 가닥 하나 = 위치·폭·두께를 가진 점들의 줄 |
| 고르게 줄이기 | [Quadrilateral Mesh Simplification](https://www.sci.utah.edu/~csilva/papers/siggraph-asia2008.pdf) [열람] | 이어진 칸의 띠를 통째로 없앤다 |
| 가닥의 면 줄이기 | [note.com/mizuinokima](https://note.com/mizuinokima/n/ne0fc833730f2) [열람] | 단면에서 안 보이는 뒤쪽 면을 없앤다 |
| 얼굴·관절의 칸 | [Topology](https://michael-vl.github.io/learning-wiki/blender/topology/) [열람] | 눈과 입은 고리로, 굽는 관절에는 고리를 셋 이상. 변이 넷이 아닌 점은 평평한 곳에 |
| 뒷머리 속 막기 | [Blender 로 여자 캐릭터 만들기 7회](https://original-game.com/blender-female-character/7) [열람] | 뒷머리 안쪽에 면을 붙여 이마선·목덜미까지 막는다 |
| 두피 가리기 | [뒷머리 만들기](https://note.com/mizunovrcnote/n/na0b76d8edb03) [열람] | 두피가 안 보일 때까지 가닥을 조금씩 겹친다 |
| 속머리와 뼈 | [머리카락 무게 칠하기](https://note.com/mizunovrcnote/n/n2c817f6181ec) [열람] | 앞머리는 뼈 3개. 두피를 가리는 머리에는 뼈가 필요 없다 |
| 뼈의 수와 뿌리 | [흔들리는 머리의 뼈 자리](https://note.com/gasoko0150/n/ne1915874ff10) [열람] | 앞머리 2개, 긴 머리 4~5개. 뿌리가 높으면 미역처럼 흔들린다 |
| 등신 | [ちびキャラの体の比率](https://tips.clip-studio.com/ja-jp/articles/4829?org=1) [열람] | 치비는 1.75~3등신. 이 모델은 원본의 3.6등신을 따름 |
| 메이드복 | [メイド服](https://ja.wikipedia.org/wiki/%E3%83%A1%E3%82%A4%E3%83%89%E6%9C%8D) [열람] | 어두운 원피스, 흰 깃과 소매단, 프릴 앞치마, 머리 장식 |
| VRChat 등급 | [Avatar Performance Ranking](https://creators.vrchat.com/avatars/avatar-performance-ranking-system/) [열람] | PC Good 은 삼각형 70,000 이하. 종합은 **가장 나쁜 항목**을 따름 |
| PhysBone | [PhysBones](https://creators.vrchat.com/avatars/avatar-dynamics/physbones/) [열람] | 마지막 뼈를 움직이려면 끝 뼈가 있어야 한다 |
| 페이스 트래킹 | [공식 안내](https://creators.vrchat.com/avatars/face-tracking/) [열람] | 변형 이름이 정확히 같아야 이어진다 |
| VRM 흔들림 | [VRM 0.0 사양](https://github.com/vrm-c/vrm-specification/blob/master/specification/0.0/README.md) [열람] | 묶음마다 힘·중력·감쇠·반지름, 충돌체는 구 |

물리 값은 글이 아니라 직접 재면서 정했다 ([physics.md](physics.md)).

## 4. 문서에 나오는 다른 캐릭터

모델 파일과 코드는 이 저장소에 없고, 문서의 사진과 겪은 문제만 있다.

| 캐릭터 | 원본 | 이 저장소에서 가져간 것 |
|---|---|---|
| 세일러 치비 (`doc/sailor-chibi.jpg`) | AI 로 만든 그림 한 장 | v5.2 의 코드 전체. 이 저장소의 모델과 같은 조건(CC BY-NC-SA 4.0)으로 둠 |
| 갑옷 기사 (`doc/knight.jpg`, `knight-layers.jpg`, `knight-moves.jpg`) | Gemini 로 만든 그림 7장 | 재는 방법과 원칙, 동작 프리셋(CC0). 코드는 새로 짬 |

## 5. 새로 가져올 때

1. 라이선스를 먼저 본다: 파일 안의 표기, 저장소의 라이선스, 폴더마다 따로 있는 라이선스.
2. 결과물에 들어가면 `src/credit.py`, `src/pack.py`, `LICENSE.md`, 이 문서에 적는다.
3. 재기만 했으면 무엇을 쟀는지 이 문서에 적고, 받은 파일은 저장소에 넣지 않는다.
