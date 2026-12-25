"""Blender 로 FBX(.blend 도) 만들기: 유니티 휴머노이드 뼈 이름, 표정·입모양(vrc.v_*) 셰이프 키"""
import os
import pickle
import sys

import bpy
import numpy as np
from PIL import Image

import human
import lean
import rig
from geo import *

Z = lambda v: np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)      # Y 위 -> Blender 의 Z 위 (-Y 를 봄)


CLIP = {'idle': 'Idle', 'walk': 'Walk', 'run': 'Run', 'turn': 'Turn', 'wave': 'Wave', 'dance': 'Dance', 'curtsy': 'Curtsy', 'flip': 'Backflip'}


def motions(ao, K, tracks, soft=True):
    """움직임 표 -> Blender 액션 (뼈마다 회전 열쇠, 골반은 자리도). soft: 머리카락·치마·꼬리의 흔들림까지 넣음. 표는 원래 뼈대(F)의 것이라, 회전을 모두 구한 뒤 줄인 뼈대(K)의 뼈로 옮김"""
    from scipy.spatial.transform import Rotation as Ro
    Zm = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float); F = rig.Skin(); MT = rig.pose(F, rig.arm_pose(F, 0))[:, :3, :3]; up = [-1 if b.parent is None else F.id[b.parent] for b in F.bones]; par = [-1 if b.parent is None else K.id[b.parent] for b in K.bones]; src = lean.source(); out = []
    B = {b.name: np.array(b.matrix_local.to_3x3()) for b in ao.data.bones}

    def mean(W):
        """회전 여럿의 평균 [장면, 뼈, 3, 3] -> [장면, 3, 3]"""
        q = Ro.from_matrix(W.reshape(-1, 3, 3)).as_quat().reshape(*W.shape[:2], 4); q = q * np.where((q * q[:, :1]).sum(-1, keepdims=True) < 0, -1, 1); return Ro.from_quat(q.sum(1)).as_matrix()
    ao.animation_data_create()
    for name, c in tracks.items():
        n = c['n'] + 1; W = np.tile(np.eye(3), (n, len(F.bones), 1, 1)); at = {b: i for i, b in enumerate(c['bones'])}; loop = lambda x: np.concatenate([x, x[:1]])
        for i, b in enumerate(F.bones):                      # 월드 회전 -> T 자세 기준
            r = Ro.from_quat(loop(c['q'][:, at[b.name]])).as_matrix() if b.name in at else np.tile(np.eye(3), (n, 1, 1)); W[:, i] = r if up[i] < 0 else W[:, up[i]] @ r
        W = W @ MT.transpose(0, 2, 1)[None]; D = np.zeros((n, len(K.bones), 3, 3))
        for i, b in enumerate(K.bones): D[:, i] = mean(W[:, [F.id[x] for x in src[b.name]]]) if b.name in src else W[:, F.id[b.name]] if b.name in F.id else D[:, par[i]]
        act = bpy.data.actions.new(CLIP[name]); act.use_fake_user = True; slot = act.slots.new(id_type='OBJECT', name='Armature'); bag = act.layers.new('Layer').strips.new(type='KEYFRAME').channelbag(slot, ensure=True); fr = np.arange(n, dtype=np.float32) + 1

        def curve(path, i, v):
            k = np.array([0, n - 1]) if np.ptp(v) < 1e-5 else np.arange(n)      # 안 움직이는 뼈도 처음과 끝은 적음 (동작을 바꿀 때 앞 동작의 자세가 남지 않게)
            f = bag.fcurves.new(path, index=i); f.keyframe_points.add(len(k)); f.keyframe_points.foreach_set('co', np.stack([fr[k], v[k].astype(np.float32)], 1).ravel()); f.keyframe_points.foreach_set('interpolation', np.full(len(k), 1, np.int32)); f.update()
        for i, b in enumerate(K.bones):
            hb = human.bone_name(b.name)
            if b.name == 'root' or b.kind in ('root', 'end') or (not soft and b.kind not in ('body', 'eye')): continue
            r = D[:, i] if par[i] < 0 else D[:, par[i]].transpose(0, 2, 1) @ D[:, i]; q = Ro.from_matrix(B[hb].T @ (Zm @ r @ Zm.T) @ B[hb]).as_quat()
            for k in range(1, n):
                if q[k] @ q[k - 1] < 0: q[k] *= -1
            p = f'pose.bones["{hb}"].'
            for j, k in enumerate((3, 0, 1, 2)): curve(p + 'rotation_quaternion', j, q[:, k])
            if b.name == 'hips':
                t = loop(c['shift']) * human.KV @ Zm.T @ B[hb]
                for j in range(3): curve(p + 'location', j, t[:, j])
        out.append((act, slot, n))
    ao.animation_data.action, ao.animation_data.action_slot = out[0][:2]
    for pb in ao.pose.bones: pb.rotation_mode = 'QUATERNION'
    return out


def build(C, img, outdir, credit):
    os.makedirs(outdir + '/textures', exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    K = rig.Skin(); ME, head, tail = human.meshes(C, K); head, tail = lean.skeleton(K, ME, head, tail); k = human.KV
    H_, T_ = Z(head) * k, Z(tail) * k
    arm = bpy.data.armatures.new('Armature'); ao = bpy.data.objects.new('Armature', arm); sc.collection.objects.link(ao)
    bpy.context.view_layer.objects.active = ao; ao.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    for i, b in enumerate(K.bones):
        if b.name == 'root':
            continue
        e = arm.edit_bones.new(human.bone_name(b.name)); e.head = H_[i]; e.tail = T_[i] if np.linalg.norm(T_[i] - H_[i]) > .004 else H_[i] + [0, 0, .01]
        if b.parent and b.parent != 'root':
            e.parent = arm.edit_bones[human.bone_name(b.parent)]
    bpy.ops.object.mode_set(mode='OBJECT')
    import io, mats
    from atlas import srgb8
    sk = mats.table()['skin_face']; bare = np.asarray(Image.open(io.BytesIO(sk['off'])).convert('RGB'))      # 앞머리를 끄고 쓸 때: 이마에 앞머리 그늘이 없는 그림
    Image.fromarray(bare).save(f'{outdir}/textures/face_bare.png'); Image.fromarray(srgb8(lin(bare / 255.) * lin(sk['extras']['shade']))).resize((1024, round(bare.shape[0] * 1024 / bare.shape[1])), Image.LANCZOS).save(f'{outdir}/textures/face_bare_shade.png')
    mt = {}
    for g in human.MATS:
        for tag, a in (('', img[g][0]), ('_shade', img[g][1])):
            if tag and g == 'eyes':
                continue
            im = Image.fromarray(a); lim = (2048 if g == 'hair' else 4096) if not tag else 1024
            im = im.resize((lim, round(im.height * lim / im.width)), Image.LANCZOS) if im.width > lim else im
            im.save(f'{outdir}/textures/{g}{tag}.png')
        m = bpy.data.materials.new(g.capitalize()); m.use_nodes = True; nt = m.node_tree
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f'{outdir}/textures/{g}.png'); b = nt.nodes['Principled BSDF']
        nt.links.new(t.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = 1.0
        if 'Specular IOR Level' in b.inputs:
            b.inputs['Specular IOR Level'].default_value = 0
        m.use_backface_culling = True
        mt[g] = m
    tris = 0
    for name, m in ME:
        key = np.round(m['v'] * 20000).astype(np.int64)      # 같은 자리 점을 하나로 (이음매 없는 닫힌 메시)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.reshape(-1)
        F, G = np.concatenate([t for _, t in m['prim']]), np.concatenate([np.full(len(t), i) for i, (_, t) in enumerate(m['prim'])])
        W = inv[F]; ok = (W[:, 0] != W[:, 1]) & (W[:, 1] != W[:, 2]) & (W[:, 0] != W[:, 2]); F, W, G = F[ok], W[ok], G[ok]
        # 같은 세 점을 쓰는 앞뒤 한 쌍(두께 0인 조각)은 함께 뺌: 불러올 때 한쪽만 지워져 구멍이 생기지 않게
        _, iv, ct = np.unique(np.sort(W, 1), axis=0, return_inverse=True, return_counts=True); ok = ct[iv.reshape(-1)] != 2; F, W, G = F[ok], W[ok], G[ok]
        me = bpy.data.meshes.new(name); me.from_pydata((Z(m['v'][first]) * k).tolist(), [], W.tolist())
        for g, _ in m['prim']:
            me.materials.append(mt[g])
        me.polygons.foreach_set('material_index', G.astype(np.int32)); me.polygons.foreach_set('use_smooth', np.ones(len(W), bool))
        uv = me.uv_layers.new(name='UVMap'); q = m['uv'][F.reshape(-1)] * [1, -1] + [0, 1]; uv.data.foreach_set('uv', q.astype(np.float32).ravel())
        me.normals_split_custom_set((Z(m['n'])[F.reshape(-1)]).tolist())
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.parent = ao
        bi, bw = m['bi'][first], m['bw'][first]
        for i, b in enumerate(K.bones):
            w = np.where(bi == i, bw, 0).sum(1); idx = np.where(w > 0)[0]
            if len(idx):
                vg = o.vertex_groups.new(name=human.bone_name(b.name))
                for x in np.unique(np.round(w[idx], 3)):
                    vg.add(idx[np.round(w[idx], 3) == x].tolist(), float(x), 'REPLACE')
        md = o.modifiers.new('Armature', 'ARMATURE'); md.object = ao
        if m['morph']:
            o.shape_key_add(name='Basis', from_mix=False); base = Z(m['v'][first]) * k
            for n, d in human.shapes(m['morph']):
                s = o.shape_key_add(name=n, from_mix=False); s.data.foreach_set('co', (base + Z(d[first]) * k).astype(np.float32).ravel()); s.value = 0
        tris += len(W)
    sc['credit'] = credit
    f = outdir + '/whale_maid.fbx'
    bpy.ops.export_scene.fbx(filepath=f, object_types={'ARMATURE', 'MESH'}, apply_unit_scale=True, apply_scale_options='FBX_SCALE_ALL', use_mesh_modifiers=False, mesh_smooth_type='OFF', add_leaf_bones=False, primary_bone_axis='Y', secondary_bone_axis='X', bake_anim=False, path_mode='RELATIVE', axis_forward='-Z', axis_up='Y')
    sc.render.fps = 30
    if os.path.exists('build/tracks_full.pkl'):
        full = pickle.load(open('build/tracks_full.pkl', 'rb'))
        # 유니티용: 몸의 움직임만 (흔들림은 PhysBone 이 함)
        acts = motions(ao, K, full, False); sc.frame_end = max(n for _, _, n in acts); g = outdir + '/whale_maid_motions.fbx'
        bpy.ops.object.select_all(action='DESELECT'); ao.select_set(True)
        bpy.ops.export_scene.fbx(filepath=g, use_selection=True, object_types={'ARMATURE'}, apply_unit_scale=True, apply_scale_options='FBX_SCALE_ALL', add_leaf_bones=False, primary_bone_axis='Y', secondary_bone_axis='X', bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.2, axis_forward='-Z', axis_up='Y')
        for x, _, _ in acts: bpy.data.actions.remove(x)
        acts = motions(ao, K, full); sc.frame_end = acts[0][2]; print('동작', len(acts), '개', f'motions.fbx {os.path.getsize(g) / 1e6:.1f}MB')
    for i in bpy.data.images:
        if i.filepath:
            i.pack()
    bpy.ops.wm.save_as_mainfile(filepath=outdir + '/whale_maid.blend', compress=True)
    print(f'FBX 면 {tris:,} 크기 {os.path.getsize(f) / 1e6:.1f}MB, blend {os.path.getsize(outdir + "/whale_maid.blend") / 1e6:.1f}MB')


def reread(f):
    """다시 불러와 확인"""
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=f)
    a = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    print('뼈', len(a.data.bones), '배율', [round(x, 3) for x in a.scale], '처음 뼈', [b.name for b in a.data.bones][:6])
    for o in bpy.data.objects:
        if o.type == 'MESH':
            me = o.data; import bmesh; b = bmesh.new(); b.from_mesh(me)
            zs = [(o.matrix_world @ v.co)[:] for v in me.vertices]; zs = np.array(zs)
            print(f'{o.name:9s} 면 {len(me.polygons):6d} 열린 변 {sum(e.is_boundary for e in b.edges)} 재질 {[m.name for m in me.materials]} 셰이프 키 {len(me.shape_keys.key_blocks) if me.shape_keys else 0} 뼈 묶음 {len(o.vertex_groups)} 높이 {zs[:, 2].min():.3f}~{zs[:, 2].max():.3f}m 그림 {[n.image.name for m in me.materials for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]}'); b.free()


if __name__ == '__main__':
    C, I = pickle.load(open(sys.argv[1], 'rb'))
    import credit; out = os.path.abspath(sys.argv[2]); build(C, I, out, credit.EN)
    reread(out + '/whale_maid.fbx')
