"""VRM 0.x 저장기 (휴머노이드, MToon, 표정, 흔들림 뼈). VRM 0.x 는 -Z 를 보는 T 자세"""
import io
import json
import pickle
import struct
import sys

import numpy as np
from PIL import Image

import atlas
import human
import body
import mats
import outfit
import rig
from geo import *

R180 = np.array([-1.0, 1, -1])


def png(a, size=None):
    im = Image.fromarray(a)
    if size and im.width > size:
        im = im.resize((size, round(im.height * size / im.width)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, 'PNG'); return b.getvalue()


def write(C, img, credit, thumb=None):
    K = rig.Skin()
    ME, head, tail = human.meshes(C, K)
    k = human.KV
    B = bytearray(); views, acc, images, textures = [], [], [], []

    def view(b, target=None):
        while len(B) % 4:
            B.append(0)
        v = dict(buffer=0, byteOffset=len(B), byteLength=len(b))
        if target:
            v['target'] = target
        B.extend(b); views.append(v); return len(views) - 1

    def add(a, typ, ct, target=None, mm=False):
        d = dict(bufferView=view(a.tobytes(), target), componentType=ct, count=len(a), type=typ, byteOffset=0)
        if mm:
            d['min'], d['max'] = [float(x) for x in a.min(0)], [float(x) for x in a.max(0)]
        acc.append(d); return len(acc) - 1

    def thin(a):
        """일부 점만 움직이는 변형: 움직이는 점만 적음 (sparse)"""
        i = np.where(np.abs(a).max(1) > 1e-7)[0]
        if len(i) > .6 * len(a) or not len(i): return add(a, 'VEC3', 5126, 34962, True)
        a = np.where(np.isin(np.arange(len(a)), i)[:, None], a, 0).astype(np.float32); lo, hi = np.minimum(a.min(0), 0), np.maximum(a.max(0), 0); big = len(a) > 65535
        acc.append(dict(componentType=5126, count=len(a), type='VEC3', min=[float(x) for x in lo], max=[float(x) for x in hi],
                        sparse=dict(count=len(i), indices=dict(bufferView=view(i.astype(np.uint32 if big else np.uint16).tobytes()), byteOffset=0, componentType=5125 if big else 5123), values=dict(bufferView=view(a[i].tobytes()), byteOffset=0)))); return len(acc) - 1

    def texture(data, name):
        images.append(dict(name=name, mimeType='image/png', bufferView=view(data))); textures.append(dict(sampler=0, source=len(images) - 1)); return len(textures) - 1
    # ---- 뼈 노드
    nodes, nid = [], {}
    pos = head * R180 * k
    for i, b in enumerate(K.bones):
        p = None if b.parent is None else K.id[b.parent]
        nodes.append(dict(name=human.bone_name(b.name), translation=[float(x) for x in (pos[i] - (0 if p is None else pos[p]))], rotation=[0, 0, 0, 1], scale=[1, 1, 1]))
        nid[b.name] = i
    for i, b in enumerate(K.bones):
        if b.parent is not None:
            nodes[K.id[b.parent]].setdefault('children', []).append(i)
    ib = np.tile(np.eye(4), (len(K.bones), 1, 1)); ib[:, :3, 3] = -pos
    # 옆머리와 허리 리본의 끝을 알려 주는 뼈: 없으면 흔들림 계산이 끝을 7cm 앞의 가상 자리로 보아 옷에 파묻힘
    tip = lambda n: rig.W3(K.bones[K.id[n]].tail)
    for n, q in [('strand3.L', rig.W3(np.array([54, 417, 789.]))), ('strand3.R', rig.W3(np.array([-54, 417, 789.])))] + [(b + s, tip(b + s)) for b in ('bow3', 'bowl') if b + '.L' in K.id for s in ('.L', '.R')]:
        i = K.id[n]; nodes[i].setdefault('children', []).append(len(nodes)); nodes.append(dict(name=human.bone_name(n) + '_end', translation=[float(x) for x in q * R180 * k - pos[i]], rotation=[0, 0, 0, 1], scale=[1, 1, 1]))
    first = len(nodes)
    skin = dict(joints=list(range(len(K.bones))), skeleton=0, inverseBindMatrices=add(ib.transpose(0, 2, 1).astype(np.float32).reshape(-1, 16), 'MAT4', 5126))
    # ---- 재질
    MT = mats.table()
    SH = dict(face=(-.80, .94, .0), body=(-.55, .94, 1), hair=(-1.0, .95, 1), cloth=(-.50, .94, 1), eyes=(-1, 1, 0))      # 머리는 그려 넣은 그늘만 (뒤통수에 얼룩이 지지 않게)
    LINE = dict(face='#6b4038', body='#3a2c44', hair='#1d2654', cloth='#17193a')
    materials, props = [], []
    for g in human.MATS:
        big = {'body': 2048, 'hair': 2048, 'cloth': 4096}.get(g)
        t = texture(png(img[g][0], big), g); s = t if g == 'eyes' else texture(png(img[g][1], 1024), g + '_shade')
        materials.append(dict(name=g, pbrMetallicRoughness=dict(baseColorTexture=dict(index=t), metallicFactor=0, roughnessFactor=.9), extensions={'KHR_materials_unlit': {}}, alphaMode='OPAQUE', doubleSided=g == 'hair'))
        shift, toony, _ = SH[g]; ln = LINE.get(g)
        tp = {'_MainTex': t, '_ShadeTexture': s}
        if g in ('face', 'body', 'hair', 'cloth'):
            tp['_OutlineWidthTexture'] = texture(png(atlas.widths([c for c in C if c.group == g], 1024, 1024)), g + '_line')
        props.append(dict(name=g, shader='VRM/MToon', renderQueue=2000,
                          floatProperties={'_Cutoff': .5, '_BumpScale': 1, '_ReceiveShadowRate': 0 if g in ('face', 'eyes') else 1, '_ShadingGradeRate': 1, '_ShadeShift': shift, '_ShadeToony': toony, '_LightColorAttenuation': 0, '_IndirectLightIntensity': .1, '_RimLightingMix': 0, '_RimFresnelPower': 1, '_RimLift': 0,
                                           '_OutlineWidth': .055 if ln else 0, '_OutlineScaledMaxDistance': 1, '_OutlineLightingMix': 1, '_DebugMode': 0, '_BlendMode': 0, '_OutlineWidthMode': 1 if ln else 0, '_OutlineColorMode': 0, '_CullMode': 0 if g == 'hair' else 2, '_OutlineCullMode': 1, '_SrcBlend': 1, '_DstBlend': 0, '_ZWrite': 1},
                          vectorProperties={'_Color': [1, 1, 1, 1], '_ShadeColor': [1, 1, 1, 1], '_EmissionColor': [0, 0, 0, 1], '_OutlineColor': [*rgb(ln or '#000000').tolist(), 1], '_RimColor': [0, 0, 0, 1],
                                            **{q: [0, 0, 1, 1] for q in ('_MainTex', '_ShadeTexture', '_BumpMap', '_ReceiveShadowTexture', '_ShadingGradeTexture', '_SphereAdd', '_EmissionMap', '_OutlineWidthTexture')}},
                          textureProperties=tp, keywordMap={'MTOON_OUTLINE_WIDTH_WORLD': True, 'MTOON_OUTLINE_COLOR_FIXED': True} if ln else {}, tagMap={'RenderType': 'Opaque'}))
    # ---- 메시
    meshes, tris, where = [], 0, {}
    for name, m in ME:
        at = dict(POSITION=add((m['v'] * R180 * k).astype(np.float32), 'VEC3', 5126, 34962, True), NORMAL=add((m['n'] * R180).astype(np.float32), 'VEC3', 5126, 34962), TEXCOORD_0=add(m['uv'].astype(np.float32), 'VEC2', 5126, 34962),
                  JOINTS_0=add(m['bi'].astype(np.uint16), 'VEC4', 5123, 34962), WEIGHTS_0=add(m['bw'].astype(np.float32), 'VEC4', 5126, 34962))
        sh = human.shapes(m['morph']) if m['morph'] else []; keys = [n for n, _ in sh]
        tg = [dict(POSITION=thin((d * R180 * k).astype(np.float32))) for _, d in sh]
        prims = []
        for g, t in m['prim']:
            small = len(m['v']) < 65535
            p = dict(attributes=at, indices=add(t.reshape(-1).astype(np.uint16 if small else np.uint32), 'SCALAR', 5123 if small else 5125, 34963), material=human.MATS.index(g), mode=4)
            if tg:
                p['targets'] = tg; p['extras'] = dict(targetNames=keys)
            prims.append(p); tris += len(t)
        me = dict(name=name, primitives=prims)
        if tg:
            me['extras'] = dict(targetNames=keys); me['weights'] = [0.0] * len(keys)
        where[name] = (len(meshes), keys)
        meshes.append(me); nodes.append(dict(name=name, mesh=len(meshes) - 1, skin=0))
    # ---- 사람 뼈
    lc = lambda s: s[0].lower() + s[1:]
    hb = [dict(bone=lc(h), node=nid[n], useDefaultValues=True) for n, h in human.HUMAN.items()]
    fm, keys = where['Face']
    groups = [dict(name=n, presetName=p, isBinary=False, binds=[dict(mesh=fm, index=keys.index(q), weight=round(100 * w, 1)) for q, w in mix.items()], materialValues=[]) for n, p, mix in human.PRESET + human.PERFECT]
    # ---- 흔들림
    u = lambda x, y, d: rig.W3(np.array([x, y, d], float)) * R180 * k
    cg = []

    def coll(bone, pts):
        """pts: [(원본 px 자리, 반지름 px)]. VRM 0.x 는 z 부호가 반대"""
        o = []
        for p, r in pts:
            q = (p if len(p) == 3 and isinstance(p, np.ndarray) and p.dtype == float and abs(p).max() < 5 else u(*p)) - pos[nid[bone]]
            o.append(dict(offset=dict(x=float(q[0]), y=float(q[1]), z=float(-q[2])), radius=float(r * rig.SXY * k)))
        cg.append(dict(node=nid[bone], colliders=o)); return len(cg) - 1
    seg = lambda a, b, n: [pos[nid[a]] + (pos[nid[b]] - pos[nid[a]]) * t for t in np.linspace(0, 1, n)]
    H_ = coll('head', [((0, 230, 862), 84)]); T_ = coll('chest', [((0, 400, 848), 46), ((0, 446, 848), 46)]); W_ = coll('spine', [((0, 500, 848), 48), ((0, 545, 848), 48), ((0, 516, 912), 40)])      # 마지막은 허리 리본
    F_ = coll('chest', [((0, 405, 862), 85), ((-72, 405, 912), 100), ((72, 405, 912), 100)])      # 가슴 앞 옷 (옆머리용)
    # 허리 리본의 늘어진 꼬리가 치마에 얹히게, 마디 끝마다 바로 밑의 치마 뼈에 둥근 받침을 닮. 고리 밑의 받침은 치마가 많이 올라올 때만 닿음
    def prop(n, bones, r=40, hit=8, slack=1.0):
        q = tip(n); a, t = np.meshgrid(np.radians(np.linspace(120, 240, 121)), np.linspace(.05, 1, 100)); g = outfit.skirt_pos(a, t).reshape(-1, 3); o = unit(q - g[np.linalg.norm(g - q, axis=1).argmin()]); c = np.ravel(rig.px((q - o * (r + hit + slack) * rig.SXY)[None])); return [coll(b, [(tuple(c), r)]) for b in bones]
    RB = [prop(f'bow{i}{s}', b + ['skirt5_' + x for x in y]) for s in ('.L', '.R') for i, b, y in ((1, ['skirt4_1' + s], '1'), (2, ['skirt4_2' + s], '2'), (3, ['skirt4_2' + s], '2'))] if 'bow0' in K.id else []; RL = [prop('bowl' + s, ['skirt4_1' + s], slack=6) for s in ('.L', '.R')] if RB else []
    B_ = [coll(f'bow{i}{s}', [((x * g, y, d), 40)]) for s, g in (('.L', 1), ('.R', -1)) for i, x, y, d in ((1, 25, 560, 935), (3, 45, 592, 962))] if RB else []      # 허리 리본의 꼬리 (뒷머리용)
    A_ = [coll('arm' + s, [(p, 24) for p in seg('arm' + s, 'elbow' + s, 3)]) for s in ('.L', '.R')]
    G_ = [coll('leg' + s, [(p, 37) for p in seg('leg' + s, 'knee' + s, 5)[1:]]) for s in ('.L', '.R')] + [coll('knee' + s, [(p, 29) for p in seg('knee' + s, 'foot' + s, 4)[1:3]]) for s in ('.L', '.R')]
    Q_ = [coll(f'tail{i}', [(p, .9 * float(body.TAIL_R(rig.TAIL_F[i - 1] + (rig.TAIL_F[i] - rig.TAIL_F[i - 1]) * t)))]) for i in (1, 2, 3) for t, p in [(.5, seg(f'tail{i}', f'tail{i + 1}', 3)[1])]]      # 치마가 꼬리에 밀려나게
    LR = ('.L', '.R')

    def spring(c, roots, stiff, grav, drag, rad, cs):
        return dict(comment=c, stiffiness=stiff, gravityPower=grav, gravityDir=dict(x=0, y=-1, z=0), dragForce=drag, center=-1, hitRadius=float(rad * rig.SXY * k), bones=[nid[r] for r in roots], colliderGroups=cs)
    cloth = [spring('치마', [f'skirt{i}_1{s}' for i in (1, 2, 3, 4) for s in LR] + ['skirt5_1'], 1.5, .01, .5, 6, G_ + Q_)]      # 치마 -> 허리 리본 -> 머리카락 차례로 (앞의 것에 밀려남)
    if RB: cloth += [spring('허리 리본 꼬리', ['bow1' + s for s in LR], 2.0, .10, .5, 8, sum(RB, [])), spring('허리 리본 고리', ['bowl' + s for s in LR], 4.0, 0, .5, 8, sum(RL, []))]
    sec = dict(boneGroups=[*cloth, spring('뒷머리 가운데', ['hair0_1'], 4.0, .02, .55, 9, [H_, T_, W_, *B_]), spring('뒷머리 안쪽', ['hair1_1' + s for s in LR], 4.0, .02, .52, 9, [H_, T_, W_, *B_]), spring('뒷머리', [f'hair{i}_1{s}' for i in (2, 3) for s in LR], 3.6, .02, .46, 9, [H_, T_, W_]), spring('옆머리', ['strand1' + s for s in LR], 4.0, 0, .48, 6, [T_, F_]),
                           spring('바보털', ['ahoge1'], 3.4, 0, .45, 2, []), spring('귀', ['ear' + s for s in LR], 2.2, 0, .45, 2, []),
                           spring('꼬리', ['tail1'], 1.1, 0, .36, 4, [])], colliderGroups=cg)
    curve = lambda y: dict(curve=[0, 0, 0, 1, 1, 1, 1, 0], xRange=45, yRange=y)
    ext = dict(exporterVersion='whale-maid builder', specVersion='0.0',
               meta=dict(title='고래 메이드 (Whale Maid)', version='4.0', author='원작 上善无形 / 메이드 디자인 ZipZipPipe / 3D 모델링 Claude', contactInformation='', reference='上善无形 OC 「溟月」, maid design by ZipZipPipe', texture=-1, allowedUserName='Everyone', violentUssageName='Disallow', sexualUssageName='Disallow',
                         commercialUssageName='Disallow', otherPermissionUrl='', licenseName='CC_BY_NC_SA', otherLicenseUrl='https://creativecommons.org/licenses/by-nc-sa/4.0/'),
               humanoid=dict(humanBones=hb, armStretch=.05, legStretch=.05, upperArmTwist=.5, lowerArmTwist=.5, upperLegTwist=.5, lowerLegTwist=.5, feetSpacing=0, hasTranslationDoF=False),
               firstPerson=dict(firstPersonBone=nid['head'], firstPersonBoneOffset=dict(x=0, y=.06, z=0), meshAnnotations=[dict(mesh=i, firstPersonFlag='Auto') for i in range(len(meshes))], lookAtTypeName='Bone', lookAtHorizontalInner=curve(3.7), lookAtHorizontalOuter=curve(3.7), lookAtVerticalDown=curve(2.2), lookAtVerticalUp=curve(2.2)),
               blendShapeMaster=dict(blendShapeGroups=groups), secondaryAnimation=sec, materialProperties=props)
    if thumb is not None:
        ext['meta']['texture'] = texture(thumb, 'thumbnail')
    g = dict(asset=dict(version='2.0', generator='whale-maid builder (Python)', copyright=credit), scene=0, scenes=[dict(name='WhaleMaid', nodes=[0] + list(range(first, len(nodes))))], nodes=nodes, meshes=meshes, skins=[skin], materials=materials, textures=textures, images=images,
             samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)], accessors=acc, bufferViews=views, extensionsUsed=['KHR_materials_unlit', 'VRM'], extensions=dict(VRM=ext))
    while len(B) % 4:
        B.append(0)
    g['buffers'] = [dict(byteLength=len(B))]
    j = json.dumps(g, ensure_ascii=False, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    d = struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(B)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(B), 0x004E4942) + bytes(B)
    print(f'VRM 면 {tris:,} 메시 {len(meshes)} 재질 {len(materials)} 뼈 {len(K.bones)} 표정 {len(groups)} 크기 {len(d) / 1e6:.1f}MB')
    return d


if __name__ == '__main__':
    C, I = pickle.load(open(sys.argv[1], 'rb'))
    import credit
    th = open(sys.argv[3], 'rb').read() if len(sys.argv) > 3 else None
    open(sys.argv[2], 'wb').write(write(C, I, credit.EN, th))
