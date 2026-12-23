"""GLB 저장기: 분류 > 파츠 > 메시 구조, 모프(표정), 정점 색, 텍스처, 재질 정보"""
import json
import struct

import numpy as np

from geo import lin, normals, smooth, unit


class Writer:
    def __init__(self, quant=False, box=None, skin=False):
        self.quant, self.box, self.skin = quant, box, skin    # box: 모든 메시가 함께 쓰는 (중심, 반폭), skin: 뼈 가중치도 저장
        self.bin = bytearray()
        self.views, self.acc, self.images, self.textures, self.materials = [], [], [], [], []
        self.meshes, self.nodes, self.mat_ids, self.ext = [], [], {}, set()

    def view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        v = {'buffer': 0, 'byteOffset': len(self.bin), 'byteLength': len(data)}
        if target:
            v['target'] = target
        self.bin += data
        self.views.append(v)
        return len(self.views) - 1

    def accessor(self, a, typ, comp, target=None, norm=False, minmax=False):
        d = {'bufferView': self.view(a.tobytes(), target), 'componentType': comp, 'count': len(a), 'type': typ}
        if norm:
            d['normalized'] = True
        if minmax:
            d['min'], d['max'] = a.min(0).tolist(), a.max(0).tolist()
        self.acc.append(d)
        return len(self.acc) - 1

    def packed(self, a, typ, comp, width, minmax=False, target=34962):
        """4바이트 정렬이 되도록 채운 정수 배열"""
        n, k = a.shape
        size = a.dtype.itemsize
        pad = np.zeros((n, width // size), a.dtype)
        pad[:, :k] = a
        d = {'bufferView': self.view(pad.tobytes(), target), 'componentType': comp, 'count': n, 'type': typ, 'normalized': True}
        self.views[-1]['byteStride'] = width
        if minmax:
            d['min'], d['max'] = a.min(0).tolist(), a.max(0).tolist()
        self.acc.append(d)
        return len(self.acc) - 1

    def material(self, name, spec):
        if name in self.mat_ids:
            return self.mat_ids[name]
        pbr = {'metallicFactor': 0.0, 'roughnessFactor': 1.0}
        m = {'name': name, 'pbrMetallicRoughness': pbr, 'extras': spec.get('extras', {})}
        def tex(data, name):
            self.images.append({'bufferView': self.view(data), 'mimeType': 'image/jpeg' if data[:2] == b'\xff\xd8' else 'image/png', 'name': name})
            self.textures.append({'source': len(self.images) - 1, 'sampler': 0})
            return {'index': len(self.textures) - 1}
        if spec.get('png'):
            swap = self.box is not None and spec.get('by')   # 페이지용: 다 입었을 때의 그림 + 벗겼을 때의 그림 (발광 자리에 담아 둠)
            pbr['baseColorTexture'] = tex(spec.get('on', spec['png']) if swap else spec['png'], name)
            if swap: m['emissiveTexture'] = tex(spec.get('off', spec['png']), name + '_off'); m['extras'] = dict(m['extras'], by=spec['by'])
        if spec.get('color') is not None:
            pbr['baseColorFactor'] = [*lin(spec['color']).tolist(), 1.0]
        if spec.get('double'):
            m['doubleSided'] = True
        if spec.get('unlit'):
            m['extensions'] = {'KHR_materials_unlit': {}}
            self.ext.add('KHR_materials_unlit')
        self.materials.append(m)
        self.mat_ids[name] = len(self.materials) - 1
        return self.mat_ids[name]

    def mesh(self, m, table, scale, pivot):
        spec = table[m.mat]
        n = unit(normals(m) if m.nrm is None else np.asarray(m.nrm, float))
        n = np.where(np.isfinite(n), n, 0)
        n[np.linalg.norm(n, axis=1) < .5] = (0, 1, 0)
        n = unit(n.astype(np.float32))
        used = m.tri()
        tm = getattr(m, 'tm', None)
        v = ((m.v - pivot) * scale).astype(np.float32)
        a, b, c = v[used[:, 0]], v[used[:, 1]], v[used[:, 2]]
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
        if m.morph:                                          # 표정 때 펼쳐지는 면은 남긴다
            for d in m.morph.values():
                w = v + (d * scale).astype(np.float32)
                a, b, c = w[used[:, 0]], w[used[:, 1]], w[used[:, 2]]
                area = np.maximum(area, np.linalg.norm(np.cross(b - a, c - a), axis=1))
        used = used[area > 0] if tm is None else used
        q = self.quant
        ctr, ext = np.zeros(3), 1.0
        i16 = lambda a: np.round(np.clip(a, -1, 1) * 32767).astype(np.int16)
        if q:
            ctr = (v.min(0) + v.max(0)) / 2
            ext = max(float(np.abs(v - ctr).max()), *[float(np.abs(d * scale).max()) for d in m.morph.values()] or [0]) * 1.0001 + 1e-9
            if self.box:
                ctr, ext = self.box
            self.ext.add('KHR_mesh_quantization')
            at = {'POSITION': self.packed(i16((v - ctr) / ext), 'VEC3', 5122, 8, True), 'NORMAL': self.packed(np.round(n * 127).astype(np.int8), 'VEC3', 5120, 4)}
            if m.uv is not None and any(table[k].get('png') for k in (getattr(m, 'mats', None) or [m.mat])):
                at['TEXCOORD_0'] = self.packed(np.round(np.clip(m.uv, 0, 1) * 65535).astype(np.uint16), 'VEC2', 5123, 4)
        else:
            at = {'POSITION': self.accessor(v, 'VEC3', 5126, 34962, minmax=True), 'NORMAL': self.accessor(n.astype(np.float32), 'VEC3', 5126, 34962)}
            if m.uv is not None:
                at['TEXCOORD_0'] = self.accessor(m.uv.astype(np.float32), 'VEC2', 5126, 34962)
        if m.col is not None:
            c = np.concatenate([lin(m.col), np.ones((len(m.col), 1))], 1)
            at['COLOR_0'] = self.accessor((np.clip(c, 0, 1) * 65535 + .5).astype(np.uint16), 'VEC4', 5123, 34962, norm=True)
        one = np.ones(len(m.v))                              # x = 접히는 곳 그늘(다 입었을 때), y = 외곽선 굵기, z = 그늘(파츠 단독), w = 그늘(삼면도 자세)
        x = np.clip(np.stack([one if m.ao is None else m.ao, one if m.line is None else m.line, one if getattr(m, 'ao2', None) is None else m.ao2, (one if m.ao is None else m.ao) if getattr(m, 'ao3', None) is None else m.ao3], 1), 0, 1)
        at['_SHADE'] = self.packed(np.round(x * 255).astype(np.uint8), 'VEC4', 5121, 4) if q else self.accessor((x * 65535 + .5).astype(np.uint16), 'VEC4', 5123, 34962, norm=True)
        cast = sorted(getattr(m, 'cast', None) or {}) if self.box is not None else []
        if cast:                                             # 그 파츠를 벗겨도 명암이 달라지지 않으면 뺌
            ex = [table[k].get('extras', {}) for k in (getattr(m, 'mats', None) or [m.mat]) if not table[k].get('extras', {}).get('flat')]
            lit = lambda a, e: smooth(e.get('aoE', .42) - e.get('aoS', .14), e.get('aoE', .42) + e.get('aoS', .14), a) * e.get('ao', 1)
            cast = [k for k in cast if any(max(np.abs(lit(m.ao, e) - lit(m.cast[k][1], e)).max(), np.abs(lit(m.ao2, e) - lit(m.cast[k][0], e)).max()) > .04 for e in ex)]
        if cast:                                             # 페이지용: 드리운 파츠마다 (그 파츠 하나가 어둡게 하는 양, 그 파츠만 빼면 밝아지는 양)
            c = np.stack([a for k in cast for a in (m.ao2 - m.cast[k][0], m.cast[k][1] - m.ao)], 1)
            for k in range(0, c.shape[1], 4): at[f'_CAST_{k // 4}'] = self.packed((np.round(np.clip(c[:, k:k + 4], 0, 1) * 51) * 5).astype(np.uint8), 'VEC4', 5121, 4)
        if self.skin:                                        # 뼈 번호 4개 + 가중치 4개
            if q:
                w8 = np.floor(m.bw * 255 + 1e-6).astype(int)
                for _ in range(4):                           # 합이 정확히 255 가 되게 나머지를 큰 것부터
                    miss = 255 - w8.sum(1); k = np.argmax(m.bw * 255 - w8, 1); w8[np.arange(len(w8)), k] += miss > 0
                at['JOINTS_0'] = self.accessor(m.bi.astype(np.uint8), 'VEC4', 5121, 34962); at['WEIGHTS_0'] = self.accessor(w8.astype(np.uint8), 'VEC4', 5121, 34962, norm=True)
            else:
                at['JOINTS_0'] = self.accessor(m.bi.astype(np.uint8), 'VEC4', 5121, 34962); at['WEIGHTS_0'] = self.accessor(m.bw.astype(np.float32), 'VEC4', 5126, 34962)
        small = len(m.v) < 65535
        prims = []
        for i, name in enumerate(m.mats if tm is not None else [m.mat]):
            f = used if tm is None else used[tm == i]
            if len(f):
                prims.append({'attributes': at, 'indices': self.accessor(f.reshape(-1).astype(np.uint16 if small else np.uint32), 'SCALAR', 5123 if small else 5125, 34963), 'material': self.material(name, table[name])})
        pr = prims[0]
        out = {'name': m.name, 'primitives': prims}
        if m.morph:
            names = sorted(m.morph)
            tg = [{'POSITION': self.packed(i16(m.morph[k] * scale / ext), 'VEC3', 5122, 8, True) if q else self.accessor((m.morph[k] * scale).astype(np.float32), 'VEC3', 5126, 34962, minmax=True)} for k in names]
            for x in prims:
                x['targets'] = tg
            out['weights'] = [0.0] * len(names)
            out['extras'] = {'targetNames': names}
        if cast:
            out.setdefault('extras', {})['cast'] = cast
        self.meshes.append(out)
        self.tris = getattr(self, 'tris', 0) + len(used)
        return len(self.meshes) - 1, ({'translation': np.asarray(ctr).tolist(), 'scale': [ext] * 3} if q and not self.box else {})

    def node(self, **k):
        self.nodes.append(k)
        return len(self.nodes) - 1

    def save(self, root, credit, extras, more=None):
        self.accessor_fix()
        g = {'asset': {'version': '2.0', 'generator': 'whale-maid builder (Python)', 'copyright': credit}, 'scene': 0,
             'scenes': [{'name': 'Scene', 'nodes': [root], 'extras': extras}], 'nodes': self.nodes, 'meshes': self.meshes,
             'materials': self.materials, 'accessors': self.acc, 'bufferViews': self.views}
        g.update(more or {})
        if self.images:
            g.update(images=self.images, textures=self.textures, samplers=[{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}])
        if self.ext:
            g['extensionsUsed'] = sorted(self.ext)
            if self.quant:
                g['extensionsRequired'] = ['KHR_mesh_quantization']
        while len(self.bin) % 4:
            self.bin.append(0)
        g['buffers'] = [{'byteLength': len(self.bin)}]
        j = json.dumps(g, ensure_ascii=False, separators=(',', ':')).encode()
        j += b' ' * (-len(j) % 4)
        return b''.join([struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(self.bin)), struct.pack('<II', len(j), 0x4E4F534A), j,
                         struct.pack('<II', len(self.bin), 0x004E4942), bytes(self.bin)])

    def accessor_fix(self):
        for a in self.acc:
            for k in ('min', 'max'):
                if k in a:
                    a[k] = [float(x) for x in np.atleast_1d(a[k])]


CATS = {'몸': 'body', '얼굴': 'face', '머리카락': 'hair', '의상': 'outfit', '장신구': 'accessory'}


def export(parts, mats, credit, scale=0.25, only=None, quant=False, extras=None, box=None, skel=None, clips=None):
    """parts: [dict(id, file, label, cat, pivot, meshes, head)]
    skel: rig.Skin (주면 뼈대가 든 GLB), clips: motion.tracks() 의 움직임, box: 페이지용(한 양자화 상자, 뼈는 페이지가 계산)"""
    w = Writer(quant, box, skel is not None or box is not None)
    cats, info = {}, []
    for p in parts:
        if only and p['id'] != only:
            continue
        if not p['meshes']:
            continue
        pv = np.zeros(3) if w.skin else np.asarray(p.get('pivot', (0, 0, 0)), float)
        kids = []
        for m in p['meshes']:
            i, tr = w.mesh(m, mats, scale, pv)
            kids.append(w.node(name=m.name, mesh=i, **({'skin': 0} if skel is not None else {}), **tr))
        ex = {'id': p['id'], 'label': p['label'], 'category': p['cat'], 'head': bool(p.get('head'))}
        n = w.node(name=p['file'], children=kids, translation=(pv * scale).tolist(), extras=ex)
        cats.setdefault(p['cat'], []).append(n)
        info.append(p['id'])
    top = [w.node(name=CATS[c], children=v) for c, v in cats.items()]
    more = {}
    if skel is not None:                                     # 뼈대와 움직임
        H = skel.head * scale; base = len(w.nodes)
        for i, b in enumerate(skel.bones):
            p = None if b.parent is None else skel.id[b.parent]
            w.node(name='bone_' + b.name, translation=(H[i] - (0 if p is None else H[p])).tolist())
        for i, b in enumerate(skel.bones):
            if b.parent is not None:
                w.nodes[base + skel.id[b.parent]].setdefault('children', []).append(base + i)
        ib = np.tile(np.eye(4), (len(H), 1, 1)); ib[:, :3, 3] = -H
        more['skins'] = [{'name': 'skeleton', 'skeleton': base, 'joints': [base + i for i in range(len(H))], 'inverseBindMatrices': w.accessor(ib.transpose(0, 2, 1).astype(np.float32).reshape(-1, 16), 'MAT4', 5126)}]
        top.append(base)
        an = []
        for name, c in (clips or {}).items():
            t = (np.arange(c['n'] + 1) / c['fps']).astype(np.float32); tt = w.accessor(t[:, None], 'SCALAR', 5126, minmax=True)
            loop = lambda x: np.concatenate([x, x[:1]])      # 처음과 끝이 이어지게
            sm, ch = [], []
            for j, bn in enumerate(c['bones']):
                q = c['q'][:, j]
                if np.abs(q - [0, 0, 0, 1]).max() < 1e-5:
                    continue
                sm.append({'input': tt, 'output': w.accessor(loop(q).astype(np.float32), 'VEC4', 5126), 'interpolation': 'LINEAR'}); ch.append({'sampler': len(sm) - 1, 'target': {'node': base + skel.id[bn], 'path': 'rotation'}})
            hp = skel.id['hips']
            sm.append({'input': tt, 'output': w.accessor(loop((H[hp] - H[skel.id['root']]) + c['shift'] * scale).astype(np.float32), 'VEC3', 5126), 'interpolation': 'LINEAR'}); ch.append({'sampler': len(sm) - 1, 'target': {'node': base + hp, 'path': 'translation'}})
            an.append({'name': name, 'samplers': sm, 'channels': ch})
        if an:
            more['animations'] = an
    root = w.node(name='whale_maid', children=top)
    data = w.save(root, credit, {'credit': credit, 'unitScale': scale, **(extras or {})}, more)
    return data, w.tris
