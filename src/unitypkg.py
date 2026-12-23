"""VRChat 표정 묶음(.unitypackage): 손동작과 메뉴로 표정을 바꾸는 FX 컨트롤러, 표정 클립, 표현 메뉴, 매개변수.
파일 형식은 VRM Converter for VRChat 에 들어 있는 실제 FX.controller / VRCExpressions*.asset (CC0) 의 항목 구성을 그대로 따름"""
import gzip
import hashlib
import io
import sys
import tarfile
import zlib

import credit
import expr
import human

ROOT = 'Assets/WhaleMaid/Face'
VRC = 'guid: 67cc4cb7839cd3741b63733d5adf0442, type: 3'       # VRCSDK3A
MENU, PARAM, TRACK = -340790334, -1506855854, -646210727
HEAD = '%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
OBJ = '  m_CorrespondingSourceObject: {fileID: 0}\n  m_PrefabInstance: {fileID: 0}\n  m_PrefabAsset: {fileID: 0}\n'
guid = lambda path: hashlib.md5(('whale-maid/' + path).encode()).hexdigest()
fid = lambda *k: int(hashlib.md5('/'.join(map(str, k)).encode()).hexdigest()[:15], 16) or 1      # 파일 안 번호

# 번호(메뉴), 클립 이름, 표정(expr.py), 손동작(없으면 None), 눈을 표정이 맡는지 (맡으면 켜진 동안 자동 깜빡임이 멈춤: 감은 눈이 두 번 겹치지 않게)
FACES = [(1, 'Smile', 'smile', 5, 0), (2, 'Happy', 'happy', 4, 1), (3, 'Wink', 'wink', 3, 1), (4, 'Surprised', 'surprise', 2, 1), (5, 'Angry', 'angry', 6, 0), (6, 'Sad', 'sad', 7, 0), (7, 'Teary', 'cry', None, 0), (8, 'Sleepy', 'sleepy', None, 1), (9, 'Cat', 'cat', None, 0)]
LABEL = {k: n for k, (n, _) in expr.EXPRESS.items()}
MOUTH = lambda k: k.startswith('mouth') or k.startswith('smile')
FULL = {key: {human.PART[k]: round(100 * v, 2) for k, v in expr.EXPRESS[e][1].items()} for _, key, e, *_ in FACES}      # 표정 그대로
TALK = {key: {human.PART[k]: round(100 * v, 2) for k, v in expr.EXPRESS[e][1].items() if not MOUTH(k)} for _, key, e, *_ in FACES}      # 말하는 동안: 눈과 눈썹만 (입은 입 모양 15개가 맡음)
SHAPES = sorted({k for q in FULL.values() for k in q})
GESTURE = {1: '주먹', 2: '손 펴기', 3: '가리키기', 4: '브이', 5: '락앤롤', 6: '손가락 총', 7: '엄지 척'}
PATHS = ('Body', 'Face')                                      # VRM Converter 로 바꾼 아바타는 Body 한 덩어리, FBX 로 직접 만든 아바타는 Face


def clip(name, on):
    """표정 클립: 표정에 쓰는 변형을 빠짐없이 적음 (Write Defaults 를 쓰지 않아도 앞 표정이 남지 않음). on: {변형: 세기}, None 이면 빈 클립"""
    cur, bind = '', ''
    for p in PATHS:
        for s in SHAPES if on is not None else ():
            cur += f'''  - curve:
      serializedVersion: 2
      m_Curve:
      - serializedVersion: 3
        time: 0
        value: {on.get(s, 0):g}
        inSlope: 0
        outSlope: 0
        tangentMode: 136
        weightedMode: 0
        inWeight: 0.33333334
        outWeight: 0.33333334
      m_PreInfinity: 2
      m_PostInfinity: 2
      m_RotationOrder: 4
    attribute: blendShape.{s}
    path: {p}
    classID: 137
    script: {{fileID: 0}}
'''
            bind += f'''    - serializedVersion: 2
      path: {zlib.crc32(p.encode())}
      attribute: {zlib.crc32(s.encode())}
      script: {{fileID: 0}}
      typeID: 137
      customType: 20
      isPPtrCurve: 0
'''
    sec = lambda k, v: f'  {k}:\n{v}' if v else f'  {k}: []\n'
    return HEAD + f'''--- !u!74 &7400000
AnimationClip:
  m_ObjectHideFlags: 0
{OBJ}  m_Name: {name}
  serializedVersion: 6
  m_Legacy: 0
  m_Compressed: 0
  m_UseHighQualityCurve: 1
  m_RotationCurves: []
  m_CompressedRotationCurves: []
  m_EulerCurves: []
  m_PositionCurves: []
  m_ScaleCurves: []
{sec('m_FloatCurves', cur)}  m_PPtrCurves: []
  m_SampleRate: 60
  m_WrapMode: 0
  m_Bounds:
    m_Center: {{x: 0, y: 0, z: 0}}
    m_Extent: {{x: 0, y: 0, z: 0}}
  m_ClipBindingConstant:
{sec('  genericBindings', bind)}    pptrCurveMapping: []
  m_AnimationClipSettings:
    serializedVersion: 2
    m_AdditiveReferencePoseClip: {{fileID: 0}}
    m_AdditiveReferencePoseTime: 0
    m_StartTime: 0
    m_StopTime: 0
    m_OrientationOffsetY: 0
    m_Level: 0
    m_CycleOffset: 0
    m_HasAdditiveReferencePose: 0
    m_LoopTime: 0
    m_LoopBlend: 0
    m_LoopBlendOrientation: 0
    m_LoopBlendPositionY: 0
    m_LoopBlendPositionXZ: 0
    m_KeepOriginalOrientation: 0
    m_KeepOriginalPositionY: 1
    m_KeepOriginalPositionXZ: 0
    m_HeightFromFeet: 0
    m_Mirror: 0
{sec('m_EditorCurves', cur)}  m_EulerEditorCurves: []
  m_HasGenericRootTransform: 0
  m_HasMotionFloatCurves: 0
  m_Events: []
'''


VOICE = 0.1                                                  # 목소리가 이만큼 커지면 입을 입 모양에 완전히 넘김
IF, IFNOT, GREATER, LESS, EQUALS, NOTEQUAL = 1, 2, 3, 4, 6, 7


def controller():
    """FX: 메뉴로 고른 표정 > 오른손 > 왼손. 얼굴 트래킹이 켜져 있거나 메뉴에서 손동작 표정을 끄면 손동작은 무시"""
    out, states, anys = [], [], []

    def tree(key, a, b):
        """목소리 크기(Voice)로 섞음: 조용하면 a, 말하면 b"""
        i = fid('tree', key); kids = ''.join(f'''  - serializedVersion: 2
    m_Motion: {{fileID: 7400000, guid: {guid(m)}, type: 2}}
    m_Threshold: {t}
    m_Position: {{x: 0, y: 0}}
    m_TimeScale: 1
    m_CycleOffset: 0
    m_DirectBlendParameter: Voice
    m_Mirror: 0
''' for m, t in ((a, 0), (b, VOICE)))
        out.append((i, f'''--- !u!206 &{i}
BlendTree:
  m_ObjectHideFlags: 1
{OBJ}  m_Name: {key}
  m_Childs:
{kids}  m_BlendParameter: Voice
  m_BlendParameterY: Voice
  m_MinThreshold: 0
  m_MaxThreshold: {VOICE}
  m_UseAutomaticThresholds: 0
  m_NormalizedBlendValues: 0
  m_BlendType: 0
'''))
        return f'{{fileID: {i}}}'
    one = lambda m: f'{{fileID: 7400000, guid: {guid(m)}, type: 2}}'

    def state(key, name, motion, beh, y):
        s = fid('state', key); b = ''.join(f'  - {{fileID: {x}}}\n' for x in beh)
        out.append((s, f'''--- !u!1102 &{s}
AnimatorState:
  serializedVersion: 6
  m_ObjectHideFlags: 1
{OBJ}  m_Name: {name}
  m_Speed: 1
  m_CycleOffset: 0
  m_Transitions: []
''' + (f'  m_StateMachineBehaviours:\n{b}' if b else '  m_StateMachineBehaviours: []\n') + f'''  m_Position: {{x: 50, y: 50, z: 0}}
  m_IKOnFeet: 0
  m_WriteDefaultValues: 0
  m_Mirror: 0
  m_SpeedParameterActive: 0
  m_MirrorParameterActive: 0
  m_CycleOffsetParameterActive: 0
  m_TimeParameterActive: 0
  m_Motion: {motion}
  m_Tag: 
  m_SpeedParameter: 
  m_MirrorParameter: 
  m_CycleOffsetParameter: 
  m_TimeParameter: 
'''))
        return s

    def tracking(key, eyes, mouth):
        """1: 자동(깜빡임·시선, 말하는 입), 2: 표정이 맡음"""
        i = fid('track', key)
        out.append((i, f'''--- !u!114 &{i}
MonoBehaviour:
  m_ObjectHideFlags: 3
{OBJ}  m_GameObject: {{fileID: 0}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: {TRACK}, {VRC}}}
  m_Name: 
  m_EditorClassIdentifier: 
  trackingHead: 0
  trackingLeftHand: 0
  trackingRightHand: 0
  trackingHip: 0
  trackingLeftFoot: 0
  trackingRightFoot: 0
  trackingLeftFingers: 0
  trackingRightFingers: 0
  trackingEyes: {eyes}
  trackingMouth: {mouth}
  debugString: 
'''))
        return i

    def go(dst, *cond):
        i = fid('go', dst, *cond); c = ''.join(f'  - m_ConditionMode: {m}\n    m_ConditionEvent: {p}\n    m_EventTreshold: {v}\n' for p, m, v in cond)
        out.append((i, f'''--- !u!1101 &{i}
AnimatorStateTransition:
  m_ObjectHideFlags: 1
{OBJ}  m_Name: 
  m_Conditions:
{c}  m_DstStateMachine: {{fileID: 0}}
  m_DstState: {{fileID: {dst}}}
  m_Solo: 0
  m_Mute: 0
  m_IsExit: 0
  serializedVersion: 3
  m_TransitionDuration: 0.1
  m_TransitionOffset: 0
  m_ExitTime: 0
  m_HasExitTime: 0
  m_HasFixedDuration: 1
  m_InterruptionSource: 0
  m_OrderedInterruption: 1
  m_CanTransitionToSelf: 0
''')); anys.append(i)

    def machine(key, name, kids, any_, default):
        i = fid('machine', key); ch = ''.join(f'  - serializedVersion: 1\n    m_State: {{fileID: {s}}}\n    m_Position: {{x: {x}, y: {y}, z: 0}}\n' for s, x, y in kids); a = ''.join(f'  - {{fileID: {x}}}\n' for x in any_)
        out.append((i, f'''--- !u!1107 &{i}
AnimatorStateMachine:
  serializedVersion: 6
  m_ObjectHideFlags: 1
{OBJ}  m_Name: {name}
  m_ChildStates:
{ch}  m_ChildStateMachines: []
''' + (f'  m_AnyStateTransitions:\n{a}' if a else '  m_AnyStateTransitions: []\n') + f'''  m_EntryTransitions: []
  m_StateMachineTransitions: {{}}
  m_StateMachineBehaviours: []
  m_AnyStatePosition: {{x: 50, y: 20, z: 0}}
  m_EntryPosition: {{x: 50, y: 120, z: 0}}
  m_ExitPosition: {{x: 800, y: 120, z: 0}}
  m_ParentStateMachinePosition: {{x: 800, y: 20, z: 0}}
  m_DefaultState: {{fileID: {default}}}
'''))
        return i
    empty = state('empty', 'Empty', one('Empty.anim'), [], 0); base = machine('base', 'Base Layer', [(empty, 300, 120)], [], empty)
    neutral = state('neutral', 'Neutral', one('Face_Neutral.anim'), [tracking('neutral', 1, 1)], 0); kids = [(neutral, 420, 20)]
    free = [('FaceLock', EQUALS, 0), ('FaceGesture', IF, 0), ('UserFaceTracking', IFNOT, 0)]
    for k, (n, key, _, g, eye) in enumerate(FACES):
        s = state(key, key, one(f'Face_{key}.anim') if FULL[key] == TALK[key] else tree(key, f'Face_{key}.anim', f'Face_{key}_Talk.anim'), [tracking(key, 2 if eye else 1, 1)], 0); kids.append((s, 420, 80 + 60 * k)); go(s, ('FaceLock', EQUALS, n))
        if g: go(s, *free, ('GestureRight', EQUALS, g)); go(s, *free, ('GestureRight', LESS, 2), ('GestureLeft', EQUALS, g))
    go(neutral, ('FaceLock', EQUALS, 0), ('GestureRight', LESS, 2), ('GestureLeft', LESS, 2)); go(neutral, ('FaceLock', EQUALS, 0), ('FaceGesture', IFNOT, 0)); go(neutral, ('FaceLock', EQUALS, 0), ('UserFaceTracking', IF, 0))
    face = machine('face', 'Face', kids, anys, neutral)
    P = [('GestureLeft', 3, 0), ('GestureRight', 3, 0), ('FaceLock', 3, 0), ('FaceGesture', 4, 1), ('UserFaceTracking', 4, 0), ('Voice', 1, 0)]
    pr = ''.join(f'  - m_Name: {n}\n    m_Type: {t}\n    m_DefaultFloat: 0\n    m_DefaultInt: 0\n    m_DefaultBool: {b}\n    m_Controller: {{fileID: 9100000}}\n' for n, t, b in P)
    ly = ''.join(f'''  - serializedVersion: 5
    m_Name: {n}
    m_StateMachine: {{fileID: {m}}}
    m_Mask: {{fileID: 0}}
    m_Motions: []
    m_Behaviours: []
    m_BlendingMode: 0
    m_SyncedLayerIndex: -1
    m_DefaultWeight: {w}
    m_IKPass: 0
    m_SyncedLayerAffectsTiming: 0
    m_Controller: {{fileID: 9100000}}
''' for n, m, w in (('Base Layer', base, 0), ('Face', face, 1)))
    main = f'''--- !u!91 &9100000
AnimatorController:
  m_ObjectHideFlags: 0
{OBJ}  m_Name: WhaleMaid_FX
  serializedVersion: 5
  m_AnimatorParameters:
{pr}  m_AnimatorLayers:
{ly}'''
    return HEAD + main + ''.join(t for _, t in sorted(out))


def mono(script, name, body):
    return HEAD + f'''--- !u!114 &11400000
MonoBehaviour:
  m_ObjectHideFlags: 0
{OBJ}  m_GameObject: {{fileID: 0}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: {script}, {VRC}}}
  m_Name: {name}
  m_EditorClassIdentifier: 
{body}'''


uq = lambda s: '"' + ''.join(c if ord(c) < 128 else f'\\u{ord(c):04X}' for c in s) + '"'      # 유니티가 쓰는 방식: 한글은 \uXXXX


def menu(name, items):
    """items: (보이는 이름, 'toggle', 매개변수, 값) 또는 (보이는 이름, 'menu', 파일)"""
    b = '  controls:\n'
    for n, kind, *a in items:
        sub = kind == 'menu'
        b += f'''  - name: {uq(n)}
    icon: {{fileID: 0}}
    type: {103 if sub else 102}
    parameter:
      name: {'' if sub else a[0]}
    value: {1 if sub else a[1]}
    style: 0
    subMenu: {f'{{fileID: 11400000, guid: {guid(a[0])}, type: 2}}' if sub else '{fileID: 0}'}
    subParameters: []
    labels: []
'''
    return mono(MENU, name, b)


def params():
    rows = [('VRCEmote', 0, 0, 0), ('FaceLock', 0, 0, 0), ('FaceGesture', 2, 1, 1)]      # 이름, 종류(0 정수, 2 예/아니오), 저장, 처음 값
    return mono(PARAM, 'WhaleMaid_Parameters', '  parameters:\n' + ''.join(f'  - name: {n}\n    valueType: {t}\n    saved: {s}\n    defaultValue: {d}\n    networkSynced: 1\n' for n, t, s, d in rows))


def files():
    """{이름: 내용}"""
    F = {f'Face_{k}.anim': clip('Face_' + k, FULL[k]) for _, k, *_ in FACES}; F.update({f'Face_{k}_Talk.anim': clip(f'Face_{k}_Talk', TALK[k]) for _, k, *_ in FACES if FULL[k] != TALK[k]}); F['Face_Neutral.anim'] = clip('Face_Neutral', {}); F['Empty.anim'] = clip('Empty', None); F['WhaleMaid_FX.controller'] = controller(); F['WhaleMaid_Parameters.asset'] = params()
    t = [(LABEL[e], 'toggle', 'FaceLock', n) for n, _, e, *_ in FACES]
    F['WhaleMaid_Menu.asset'] = menu('WhaleMaid_Menu', [('표정', 'menu', 'WhaleMaid_Menu_Face.asset'), ('손동작으로 표정 바꾸기', 'toggle', 'FaceGesture', 1), ('이모트', 'menu', 'WhaleMaid_Menu_Emote.asset')])
    F['WhaleMaid_Menu_Face.asset'] = menu('WhaleMaid_Menu_Face', t[:7] + [('더 보기', 'menu', 'WhaleMaid_Menu_Face2.asset')]); F['WhaleMaid_Menu_Face2.asset'] = menu('WhaleMaid_Menu_Face2', t[7:])
    F['WhaleMaid_Menu_Emote.asset'] = menu('WhaleMaid_Menu_Emote', [(n, 'toggle', 'VRCEmote', i + 1) for i, n in enumerate(('손 흔들기', '박수', '가리키기', '환호', '춤', '백덤블링', '시무룩', '쓰러지기'))])
    return F


def meta(name):
    m = {'anim': 7400000, 'controller': 9100000, 'asset': 11400000}[name.rsplit('.', 1)[1]]
    return f'fileFormatVersion: 2\nguid: {guid(name)}\nNativeFormatImporter:\n  externalObjects: {{}}\n  mainObjectFileID: {m}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n'


def write(path):
    F = files(); b = io.BytesIO()
    with tarfile.open(fileobj=b, mode='w', format=tarfile.USTAR_FORMAT) as t:
        def put(n, data):
            i = tarfile.TarInfo(n); d = data.encode(); i.size = len(d); i.mode = 0o644; t.addfile(i, io.BytesIO(d))
        for d in ('Assets/WhaleMaid', ROOT):
            g = guid(d); put(f'{g}/asset.meta', f'fileFormatVersion: 2\nguid: {g}\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {{}}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n'); put(f'{g}/pathname', d)
        for n, s in sorted(F.items()):
            g = guid(n); put(f'{g}/asset', s); put(f'{g}/asset.meta', meta(n)); put(f'{g}/pathname', f'{ROOT}/{n}')
        n = 'LICENSE.txt'; g = guid(n); put(f'{g}/asset', credit.KO + '\n' + credit.EN + '\n'); put(f'{g}/asset.meta', f'fileFormatVersion: 2\nguid: {g}\nTextScriptImporter:\n  externalObjects: {{}}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n'); put(f'{g}/pathname', f'{ROOT}/{n}')
    open(path, 'wb').write(gzip.compress(b.getvalue(), 9, mtime=0)); print('unitypackage', len(F), '개 파일', len(b.getvalue()) // 1024, 'KB')


if __name__ == '__main__':
    write(sys.argv[1])
