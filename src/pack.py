"""배포 묶음 만들기"""
import os, pickle, shutil, sys, zipfile
import credit, human, lean, pmx, rig, track, unitypkg
sys.path.append('checks')
import vrcrank
I_ = pickle.load(open('build/pmx_info.pkl', 'rb')); tris = lambda f: sum(len(c.tri) for c in pickle.load(open(f, 'rb'))[0]); TM, TV = tris('build/light_atlas.pkl'), tris('build/lite_atlas.pkl')
TR = round(sum(len(m.tri()) for p in pickle.load(open('build/parts_raw.pkl', 'rb')) for m in p['meshes']) / 1e4)      # 정밀 모델의 삼각형 (만 개)
NAMES = human.names('build/lite_atlas.pkl')
NSHAPE, NKEY = len(NAMES), len([k for k in track.KEYS if k in NAMES]); GEST = ', '.join(f'{unitypkg.GESTURE[g]} = {nm}' for g, nm in sorted((f[3], unitypkg.LABEL[f[2]]) for f in unitypkg.FACES if f[3]))
OUT = 'out/release'; shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
LIC = f"""출처와 이용 조건
- 캐릭터 원작: 上善无形 「溟月(밍웨)」
- 메이드 디자인: ZipZipPipe
- 3D 모델: 원본 삼면도를 바탕으로 Claude 가 새로 만듦
- 동작: 걷기, 달리기, 돌기, 손 흔들기, 춤, 백덤블링은 Mesh2Motion·Quaternius 의 CC0 동작을 이 모델에 맞게 옮긴 것
- 표정: VRoid Studio 샘플 모델(CC0)의 입·눈·눈썹 비율을 재서 이 얼굴에 맞게 새로 만듦
- CC BY-NC-SA 4.0 (출처 표기, 비상업, 같은 조건으로 공유): {credit.URL}
- 고쳐 쓰거나 다른 사람에게 줄 때 이 출처를 함께 남겨 주세요.
"""
MMD = f"""고래 메이드 (Whale Maid) v4 - MMD용 (모델 판 {credit.VER})

[바로 움직여 보기: MMD (Windows)]
1. MMD 창에 whale_maid.pmx 를 끌어다 놓습니다.
2. motion 폴더의 all.vmd 를 끌어다 놓고 재생합니다. (모든 동작을 이어 붙인 것, 약 50초)
   tex 폴더와 toon 폴더는 pmx 파일 옆에 그대로 두세요.

[바로 움직여 보기: Blender (Linux, Windows, Mac)]
1. Blender 4.2 이상에서 Edit > Preferences > Get Extensions 를 열고 "MMD Tools" 를 설치합니다.
2. 3D 화면에서 N 키 > MMD 탭 > Scene Setup > Model: Import 로 whale_maid.pmx 를 엽니다.
3. 모델을 고른 채 Motion: Import 로 motion/all.vmd 를 엽니다.
4. Model Setup > Assembly: All 을 누르고 재생하면 머리카락, 치마, 꼬리가 흔들립니다.

[동작 파일: motion 폴더]
- idle.vmd 서 있기, walk.vmd 걷기, run.vmd 달리기, turn.vmd 좌우로 돌기, wave.vmd 손 흔들기
- dance.vmd 춤, curtsy.vmd 치맛자락 인사, flip.vmd 백덤블링, all.vmd 전체 이어서

[들어 있는 것]
- 뼈 {len(I_['bones'])}개: 표준 이름(センター, 上半身, 左腕, 左足ＩＫ 등)이라 다른 VMD 춤도 불러올 수 있습니다. 팔은 A 자세입니다.
- 흔들림: 강체 {len(I_['rigid'])}개, 조인트 {len(I_['joints'])}개 (앞머리, 구레나룻, 옆머리, 뒷머리, 바보털, 귀, 치마, 꼬리, 허리 리본)
- 허리 리본은 매듭, 고리, 꼬리가 저마다 뼈를 가진 단단한 조각입니다. 치마가 펄럭여도 늘어나지 않고, 제 무게로 조금 흔들리면서 치마에 밀려납니다. 치마 앞의 작은 리본은 바로 밑의 치마를 따라 움직입니다.
- 꼬리는 몸 가운데에서 치마 속을 지나 밑단 아래로 나옵니다. 관성으로 흔들리고, 꼬리가 밀면 치마가 밀려납니다.
  달리기처럼 다리를 뒤로 높이 차는 동작에서만, 꼬리 뿌리(뼈 尻尾元)가 그 다리를 피해 옆으로 비켜나도록 동작 파일에 적어 두었습니다.
- 앞머리와 구레나룻 위쪽은 뼈가 2개씩, 가슴 앞 옆머리는 4개씩, 뒷머리는 사슬마다 5개씩입니다. 앞머리는 이마 쪽으로 들어가지 않게 막아 두고 살랑이는 만큼만 흔들립니다.
- 뒷머리는 정수리에서 끝까지 이어진 가닥 23개(겉 12개, 안쪽 11개)이고, 허리 리본 바깥으로 내려옵니다. 그 속은 짧은 가닥 7개와 목덜미 속머리로 채워서 아래에서 봐도 비지 않습니다. 옆머리는 가슴 앞 옷 위에 얹힙니다.
- 목은 머리와 한 덩어리입니다. 턱 밑과 목덜미에서 이어져 내려와 옷깃 안에서 닫힙니다. (재질 이름 顔_首)
- 속옷(민소매 상의, 러플 드로어즈)은 몸과 한 덩어리입니다. 원피스를 꺼도 벗겨지지 않습니다.
- 손바닥에는 엄지 두덩, 손가락 밑 살, 옅은 손금이 있습니다.
- 눈을 감으면 눈꺼풀 면이 실제로 닫히고, 입 안에는 이와 혀가 있습니다.
- 표정 {len(pmx.morph_table())}개
  눈: まばたき, 笑い, ウィンク, ウィンク２, びっくり, じと目, キリッ(날카롭게), たれ目(처진 눈), 微笑み(눈웃음), うるうる(글썽임)
  입: あ, い, う, え, お, ワ(크게 웃기), あ２(놀람), ▲(울먹), にっこり, にやり, ∧, むっ(화난 입), ω
  눈썹: 真面目, 困る, にこり, 怒り, 上, 下
  한 번에 바꾸는 표정: 微笑み顔 미소, 笑顔 웃음, ウィンク顔 윙크, 驚き顔 놀람, 怒り顔 화남, 悲しみ顔 시무룩, 泣きそう顔 울먹, 眠い顔 졸림, 猫顔 고양이 입
- 부위 끄기 {len(pmx.OFF)}개: ワンピース消す(원피스), エプロン消す(앞치마), 靴・靴下消す(신발과 양말), 頭飾り消す(머리띠), 耳消す(귀), 尻尾消す(꼬리),
  前髪中消す(앞머리 가운데), 前髪左消す(앞머리 왼쪽), 前髪右消す(앞머리 오른쪽), もみあげ消す(구레나룻), アホ毛消す(바보털). 왼쪽·오른쪽은 캐릭터 기준입니다.
- 앞머리는 세 조각, 구레나룻은 좌우, 바보털은 하나로 재질이 나뉘어 있습니다. 조각을 끄면 뒤에 이마선까지 이어진 머리가 보입니다.
- 손가락은 좌우 30마디(손가락마다 뼈 3개)이고, 마디마다 굽는 자리에 면 띠가 있어 주먹과 펴기가 깨끗하게 됩니다.
- 신발과 양말을 끄면 발가락, 발톱, 발볼, 아치, 뒤꿈치가 있는 맨발이 나옵니다.
- 삼각형 {TM:,}개, 재질 {len(I_['slots'])}개
- 무늬, 색, 접힌 곳의 그늘은 정밀 모델(삼각형 약 {TR}만 개)에서 그림으로 옮겨 구웠습니다. 면이 적어도 무늬가 흐트러지지 않습니다.

[알아 두기]
- 3.6등신이라 어른 체형에 맞춘 춤에서는 손이 몸에 겹칠 수 있습니다.
- MMD 본체에서는 직접 열어 보지 못했습니다. three.js 의 MMD 로더와 물리 엔진으로 자세, 춤, 표정을 확인했습니다.

{LIC}"""
RANK, _bad, _ = vrcrank.stats(); assert not _bad, _bad      # SDK 창에 나올 숫자
if any(v > vrcrank.LIMIT[k][1] for k, v in RANK.items()): raise SystemExit(f'PC 등급 Good 을 넘음: {RANK}')
_m = rig.SXY * human.KV; _at = lambda p: f'좌우 {abs(p[0]) * _m * 100:.0f}, 높이 {(945 - p[1]) * _m * 100:.0f}, 앞 {(845 - p[2]) * _m * 100:.0f}'      # 원본 px -> 발밑에서 잰 cm
_bone = lambda n: human.bone_name(n); _ball = lean.balls()
PB = '\n'.join(f'  {_bone(r):13s} Pull {st / 4:.3g}, Spring {dr:g}, Radius {rad * _m * 100:.1f} cm, 충돌체: ' + (', '.join(dict.fromkeys(_bone(_ball[c][0]) for c in cs)) or '없음') for _, r, st, _, dr, rad, cs in lean.SPRINGS)
CO = '\n'.join(f'  {_bone(b):14s} 반지름 {r * _m * 100:.0f} cm ({_at(p)})' for b, p, r in _ball.values())
VRC = f"""고래 메이드 (Whale Maid) v4 - VRChat / Unity용 (모델 판 {credit.VER})

[준비: Arch Linux, 처음 한 번]
1. yay -S unityhub alcom        (paru 도 같습니다)
2. Unity Hub 에 로그인해 Personal 라이선스를 켜고, Unity 2022.3.22f1 을 "Windows Build Support (Mono)" 와 함께 설치합니다.
   - 에디터가 아무 말 없이 안 켜지면 AUR 의 gconf 를 설치합니다.
   - Windows Build Support 설치가 실패하면 cpio 를 설치합니다.
   Windows 라면 ALCOM 대신 VRChat Creator Companion 을 써도 됩니다.

[VRChat 아바타로 만들기]
1. ALCOM 에서 VRChat Avatars 프로젝트를 새로 만듭니다.
2. ALCOM 의 저장소 추가에 아래 주소를 넣고, 프로젝트에 "VRM Converter for VRChat" 을 더합니다.
   https://esperecyan.github.io/VRMConverterForVRChat/registry.json
3. 프로젝트를 Unity 로 열고 whale_maid.vrm 을 Assets 창에 끌어다 놓습니다. 같은 이름의 프리팹이 생깁니다.
4. 그 프리팹을 고른 뒤 위쪽 메뉴에서 VRM0 > Duplicate and Convert for VRChat 을 누릅니다. (버전에 따라 Dupuricate 로 적혀 있음)
   시점, 입 모양, 눈 깜빡임, 흔들리는 뼈(PhysBone {RANK['PhysBone 컴포넌트']}개), 손동작 표정 4개가 함께 설정됩니다.
5. VRChat SDK > Show Control Panel 에서 로그인하고 비공개(Private)로 올린 뒤 VRChat 에서 입습니다.
   - 업로드에는 New User 이상의 신뢰 등급이 필요합니다.
   - Linux 에서는 Build & Test 가 되지 않으므로 비공개 업로드로 확인합니다.

[이미 만든 아바타를 이 판으로 바꿀 때]
1. 예전 아바타를 고르고 Pipeline Manager 의 Blueprint ID 를 복사해 둡니다. (올린 적이 없으면 건너뜁니다)
2. Assets 에 새 폴더를 만들어 새 whale_maid.vrm 을 넣고 위의 3, 4 를 합니다. (같은 폴더에 넣으면 예전 것과 섞입니다)
3. whale_maid_face.unitypackage 도 다시 Import 하고, 새 아바타의 FX, Menu, Parameters 칸을 아래 [표정 2] 대로 채웁니다.
4. 새 아바타의 Pipeline Manager 에 1 의 ID 를 붙여 넣고 Attach 를 누르면 같은 아바타로 올라갑니다.
5. 새 아바타가 괜찮으면 예전 whale_maid 의 vrm, 프리팹, 딸린 폴더를 지웁니다.

[SDK 창의 숫자와 경고]
- PC 성능 등급은 Good 입니다. 삼각형 {RANK['삼각형']:,}, PhysBone 컴포넌트 {RANK['PhysBone 컴포넌트']}, 움직이는 뼈 {RANK['PhysBone 이 움직이는 뼈']}, 충돌체 {RANK['PhysBone 충돌체']}, 충돌 검사 {RANK['PhysBone 충돌 검사']}, 재질 {RANK['재질 칸']}
  옆에 함께 나오는 Recommended 는 가장 높은 등급(Excellent)의 기준입니다. 초록 표시면 고칠 것이 없습니다.
- "'Box' mipmap filtering" 경고: 유니티가 그림을 가져올 때의 기본값이라 파일에 미리 담을 수 없습니다. 경고 옆의 Auto Fix 를 한 번 누르면 됩니다.
  직접 바꾸려면 whale_maid.Textures 의 그림을 모두 고르고 Inspector 의 Advanced > Mipmap Filtering 을 Kaiser 로 바꾼 뒤 Apply 를 누릅니다.
- "Write Defaults disabled ... missing or empty" 경고: 이 판의 WhaleMaid_FX 에서는 나오지 않습니다. 그래도 나오면 FX 칸에 다른 컨트롤러가 들어 있는지 봅니다. (변환 도구가 만든 것에는 빈 클립이 있습니다)
- 따로 켜고 끌 부위를 나누면 메시가 늘어납니다. 합친 것까지 2개는 Good, 8개까지는 Medium 입니다.
- 다른 사람이 치마를 잡지 못하게 하려면 secondary 오브젝트의 PhysBone 가운데 Root Transform 이 SkirtRoot 인 것을 찾아 Allow Grabbing 을 False 로 바꿉니다.

[손가락: 변환만 해도 되는 것]
- 손가락마다 관절 3개, 좌우 30개가 Unity 사람 뼈로 이어져 있어 VRChat 의 기본 손동작이 그대로 나옵니다.
- VR: 컨트롤러를 쥐는 모양에 따라 주먹, 펴기, 가리키기 등이 나옵니다. 손가락을 따로 읽는 컨트롤러나 손 추적이면 손가락이 하나씩 움직입니다.
- 키보드: 왼쪽 Shift 는 왼손, 오른쪽 Shift 는 오른손입니다. 누른 채 F2 주먹, F3 펴기, F4 가리키기, F5 브이, F6 락앤롤, F7 손가락 총, F8 엄지 척, F1 풀기

[표정 1: 변환만 해도 되는 것]
- 말하면 입이 움직이고(입 모양 15개), 눈을 깜빡이고, 시선이 움직입니다.
- 손동작: 브이 = 웃음, 락앤롤 = 미소, 손가락 총 = 화남, 엄지 척 = 시무룩

[표정 2: 표정 9개를 손동작과 메뉴로 (whale_maid_face.unitypackage)]
1. 위에서 만든 프로젝트의 Assets 창에 whale_maid_face.unitypackage 를 끌어다 놓고 Import 를 누릅니다. Assets/WhaleMaid/Face 폴더가 생깁니다.
2. 변환된 아바타를 고르고 VRC Avatar Descriptor 에 아래 세 개를 끌어다 넣습니다.
   - Playable Layers > FX: WhaleMaid_FX
   - Expressions > Menu: WhaleMaid_Menu
   - Expressions > Parameters: WhaleMaid_Parameters
3. 손동작: {GEST}
   오른손이 먼저이고, 오른손이 비어 있으면 왼손을 따릅니다. 주먹은 비워 두어서 물건을 쥐어도 표정이 바뀌지 않습니다.
4. 원형 메뉴의 "표정"에서 고르면 그 표정으로 고정되고, 다시 누르면 풀립니다. 울먹, 졸림, 고양이 입은 메뉴에만 있습니다.
   "손동작으로 표정 바꾸기"를 끄면 손동작에 반응하지 않습니다.
   말하는 동안에는 눈과 눈썹은 표정 그대로 두고 입만 말하는 모양으로 바뀝니다.

[표정 3: 내 얼굴 움직임을 그대로 따라 하기 (VRChat 기본 페이스 트래킹)]
VRChat SDK 3.10.6 이상이 필요합니다. 셰이프 키 이름을 VRChat 의 트래킹 키 이름과 같게 만들어 두어서 자동으로 연결됩니다.
1. VRC Avatar Descriptor 의 Face Tracking 을 펴고 Enable 을 누른 뒤 Use All Tracking Keys 를 켭니다.
2. Add Mesh 를 누르고 아바타 안의 Body 를 넣습니다. (FBX 로 직접 만든 아바타는 Face)
3. LipSync 의 Mode 를 Viseme Blend Shape Face Tracking 으로, Eye Look 의 Eyelids Type 을 Face Tracking 으로 바꿉니다. Eye Gaze Mode 는 Bone Rotation 입니다.
4. Blendshapes Sets 를 펴고 Auto-Fill Blendshapes 를 누릅니다. 트래킹 키 {len(track.KEYS)}개 가운데 {NKEY}개가 채워집니다.
   비는 키: 시선 8개(눈 뼈가 대신 움직임), 콧구멍 4개, 혀 말기·비틀기 7개, 목 안쪽·목 4개
5. 업로드한 뒤 VRChat 설정의 Tracking & IK > Camera Tracking 에서 웹캠을 켭니다. (Selfie Expression)
   - Linux: 기본 Proton 에서는 VRChat 이 웹캠을 찾지 못합니다. 웹캠을 고친 비공식 Proton(proton-ge-rtsp)을 쓴 사람은 된다고 합니다. 아래 글의 마지막 답글을 보세요.
     https://ask.vrchat.com/t/selfie-expression-linux/43839
   - 얼굴 추적 장치나 VRCFaceTracking 은 OSC 로 들어옵니다.
   페이스 트래킹이 켜져 있는 동안 손동작 표정은 자동으로 쉬고, 메뉴에서 고른 표정은 그대로 나옵니다.
설정 안내(VRChat 공식): https://creators.vrchat.com/avatars/face-tracking/

[들어 있는 동작을 이모트로 쓸 때]
1. whale_maid_motions.fbx 를 Assets 에 넣고 Rig 를 Humanoid 로 바꿉니다. (서 있기, 걷기, 달리기, 돌기, 손 흔들기, 춤, 인사, 백덤블링)
2. 안에 든 애니메이션 클립을 아바타의 Action 컨트롤러에 넣습니다. 꼬리와 머리카락은 PhysBone 이 흔듭니다.

[변환 도구 없이 손으로 할 때]
whale_maid.fbx 와 textures 폴더를 Assets 에 넣고 Rig 를 Humanoid 로 바꿉니다. 재질마다 textures 의 같은 이름 그림(밝은 색)과 이름_shade 그림(그늘색)을 연결합니다.
PhysBone 은 아래 뼈 {len(lean.SPRINGS)}개를 Root Transform 으로 하나씩만 만들고 Multi Child Type 은 Ignore 로 둡니다. 사슬 끝의 _end 뼈까지 함께 들어갑니다.
{PB}
충돌체는 공 모양 {len(_ball)}개이고 Bones As Spheres 를 켭니다. 자리는 기본 자세에서 발밑부터 잰 cm 입니다.
{CO}
치마 앞의 작은 리본, 귀, 앞머리와 구레나룻 위쪽은 따로 흔들리지 않습니다. (치마, 머리와 한 몸. 움직이는 뼈가 Good 한계인 64개까지 차 있음)

[들어 있는 것]
- whale_maid.vrm: VRM 0.x, 사람 뼈 53개, 표정과 입 모양, 시선, 흔들림 설정 포함. VRM 을 읽는 다른 프로그램에서도 열립니다.
  iPhone 방식 얼굴 추적(퍼펙트 싱크 52개)도 들어 있어 VMagicMirror, Warudo 같은 방송용 프로그램에서 쓸 수 있습니다.
- whale_maid_face.unitypackage: 표정 9개의 애니메이션 클립, FX 컨트롤러, 메뉴, 매개변수
- 얼굴 셰이프 키 {NSHAPE}개: 부위별 {len(human.PART)}개(Eye_, Brow_, Mouth_), 표정 한 벌 {len(human.FACE)}개(Face_), 입 모양 15개(vrc.v_), 페이스 트래킹 {NKEY}개
- whale_maid.fbx, textures: Unity, Blender 용
- whale_maid_motions.fbx: 뼈대와 동작 8개
- whale_maid.blend: 고쳐 쓰기용 (그림 포함). Action Editor 에서 동작 8개를 골라 볼 수 있고, 꼬리와 머리카락의 흔들림도 들어 있습니다. Blender 5.2 로 저장했습니다.
- 삼각형 {TV:,}개 (PC 기준 7만 이하, 액세서리를 더 달 여유 약 {(70000 - TV) // 10000}만 {(70000 - TV) // 1000 % 10}천 개), 재질 {RANK['재질 칸']}개, 키 1.2 m
- 무늬, 색, 접힌 곳의 그늘은 정밀 모델(삼각형 약 {TR}만 개)에서 그림으로 옮겨 구웠습니다. 면이 적어도 무늬가 흐트러지지 않습니다.
- 메시 {len(human.MESHES)}개: Face, Body, Hair(뒷머리), Bangs_C / Bangs_L / Bangs_R(앞머리 세 조각), Sidelock_L / Sidelock_R(구레나룻), Ahoge(바보털), Dress, Apron, Shoes, Headband
  VRM 변환 도구는 이 메시들을 한 덩어리(Body)로 합칩니다. 따로 켜고 끌 부위가 있으면 변환 창의 Not Combine Renderer Object Names 에 그 이름을 적으세요. (예: Apron, Shoes, Ahoge)
- 맨발: Shoes 를 끄면 발가락, 발톱, 발볼, 아치, 뒤꿈치가 있는 발이 나옵니다. 굽 높이만큼(약 2 cm) 떠 보입니다.
- 앞머리 조각을 끄고 쓸 때는 Face 재질의 그림을 textures/face_bare.png 로 바꾸면 이마에 앞머리 그늘이 남지 않습니다.
- 꼬리는 몸 가운데에서 치마 속을 지나 밑단 아래로 나오고, 관성으로 늦게 따라옵니다. 걷거나 달릴 때 뒤로 간 다리에 밀려나고, 꼬리가 밀면 치마가 밀려납니다. 앉으면 치마가 무릎 위로 덮입니다.
  누가 꼬리를 다리 앞으로 당겨 놓으면 걸려 있을 수 있습니다. 몇 걸음 걸으면 풀립니다.
- 뒷머리는 정수리에서 끝까지 이어진 가닥 23개(겉 12개, 안쪽 11개)이고 허리 리본 바깥으로, 옆머리는 가슴 앞 옷 위로 내려옵니다. 뒷머리 속은 짧은 가닥 7개와 목덜미 속머리로 채웠습니다.
- 머리카락 끝 흔들림은 PhysBone 의 Pull(세게 되돌림)과 Spring(출렁임)에서 정합니다. 이미 Pull 이 가장 큰 값(1)이라, 더 줄이려면 Spring 을 내려 주세요. (Root Transform 이 HairBackRoot, HairSide1 인 것)
- 허리 리본은 치마와 따로 움직이는 단단한 조각이라 치마가 펄럭여도 늘어나지 않습니다. 매듭과 고리는 벨트에 붙어 있고, 늘어진 두 꼬리만 치마 위에 얹혀 흔들립니다. 치마 앞의 작은 리본은 바로 밑의 치마를 따라 움직입니다.
- 목은 Face 에 붙어 있습니다. 턱 밑과 목덜미에서 이어져 내려와 옷깃 안에서 닫힙니다.
- 속옷(민소매 상의, 러플 드로어즈)은 Body 와 한 덩어리입니다. Dress 를 꺼도 벗겨지지 않습니다.
- 손바닥에는 엄지 두덩, 손가락 밑 살, 옅은 손금이 있습니다.
- 눈을 감으면 눈꺼풀 면이 실제로 닫히고, 입 안에는 이와 혀가 있습니다.

[알아 두기]
- PC용입니다. Quest 등 모바일 기준(2만 삼각형)은 넘습니다.
- Unity 와 VRChat 에서는 직접 열어 보지 못했습니다. 모델은 three-vrm, glTF 검사기, Blender 다시 불러오기로 확인했고, unitypackage 는 파일 구조와 연결만 실제 유니티 파일과 맞춰 보았습니다.
- 유니티에서 표정 묶음이 이상하면 FX, Menu, Parameters 칸만 원래대로 돌리면 됩니다. 표정 1과 3은 그대로 됩니다.

{LIC}"""


def bundle(name, items, text):
    f = f'{OUT}/{name}.zip'
    with zipfile.ZipFile(f, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for a, src in items: z.write(src, f'{name}/{a}')
        z.writestr(f'{name}/읽어보기.txt', text.replace('\n', '\r\n').encode('utf-8-sig'))
    return f


P = 'build/pmx'; unitypkg.write('build/whale_maid_face.unitypackage')
bundle('whale_maid_v4_MMD', [('whale_maid.pmx', P + '/whale_maid.pmx'), *[(f'motion/{x}', f'{P}/{x}') for x in sorted(os.listdir(P)) if x.endswith('.vmd')]] + [(f'{d}/{x}', f'{P}/{d}/{x}') for d in ('tex', 'toon') for x in sorted(os.listdir(f'{P}/{d}'))], MMD)
bundle('whale_maid_v4_VRChat', [('whale_maid.vrm', 'build/whale_maid.vrm'), ('whale_maid.fbx', 'build/fbx/whale_maid.fbx'), ('whale_maid_face.unitypackage', 'build/whale_maid_face.unitypackage'), ('whale_maid_motions.fbx', 'build/fbx/whale_maid_motions.fbx'), ('whale_maid.blend', 'build/fbx/whale_maid.blend')] + [(f'textures/{x}', f'build/fbx/textures/{x}') for x in sorted(os.listdir('build/fbx/textures'))], VRC)
shutil.copy('out/whale_maid_v4.glb', OUT); shutil.copy('out/whale_maid_v4_parts.zip', OUT); shutil.copy('out/model.html', OUT + '/whale_maid_v4_viewer.html'); shutil.copy('build/cmp_all.png', OUT + '/whale_maid_v4_compare.png')
for x in sorted(os.listdir(OUT)): print(f'{os.path.getsize(OUT + "/" + x) / 1e6:6.1f} MB  {x}')
