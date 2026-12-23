"""공유용 페이지(out/site)의 데이터: page.glb 를 작은 파일로 나눔
   model/model.json      glTF (버퍼와 그림이 밖에 있음)
   model/<묶음>.b64.txt  파츠 묶음마다 버퍼 하나. 압축하지 않은 배열을 base64 로 적은 글
   model/motion.b64.txt  동작 표
   model/<이름>.png      그림
바뀌는 값은 없음. 정점 색은 화면에서 쓰는 sRGB 8비트로 미리 바꾸고(_TONE), 대부분 0 인 그늘 표(_CAST)는 0 이 아닌 줄만 적음"""
import base64, collections, gzip, json, os, shutil, struct, sys
import numpy as np
SRC, OUT = 'out/page.glb', 'out/site/model'
GROUP = {'base': 'body', 'tail': 'body', 'ears': 'body', 'face': 'face', 'eyeWhite': 'face', 'iris': 'face', 'lashes': 'face', 'brows': 'face', 'mouth': 'face',
         'bangC': 'hair_front', 'bangL': 'hair_front', 'bangR': 'hair_front', 'sideL': 'hair_front', 'sideR': 'hair_front', 'ahoge': 'hair_front', 'hairBack': 'hair_back',
         'dress': 'dress', 'apron': 'apron', 'socks': 'shoes_socks', 'shoes': 'shoes_socks', 'headdress': 'accessories', 'chest': 'accessories', 'skirtRibbons': 'accessories'}
T = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
N = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}

raw = open(SRC, 'rb').read(); n = struct.unpack('<I', raw[12:16])[0]
g = json.loads(raw[20:20 + n]); BIN = raw[20 + n + 8:]
views, accs = g['bufferViews'], g['accessors']
def view(i): v = views[i]; o = v.get('byteOffset', 0); return BIN[o:o + v['byteLength']]

owner = {}                                                    # 메시 번호 -> 파츠
def walk(i, part):
    nd = g['nodes'][i]; e = nd.get('extras', {}); part = e['id'] if 'category' in e else part
    if 'mesh' in nd: owner[nd['mesh']] = part
    for c in nd.get('children', []): walk(c, part)
for i in g['scenes'][0]['nodes']: walk(i, None)

bufs = collections.OrderedDict((k, bytearray()) for k in dict.fromkeys(GROUP.values())); order = list(bufs); new = []
def put(group, data, like=None):
    b = bufs[group]; b.extend(b'\0' * (-len(b) % 4)); v = {'buffer': order.index(group), 'byteOffset': len(b), 'byteLength': len(data)}
    for k in ('byteStride', 'target'):
        if like and k in like: v[k] = like[k]
    b.extend(data); new.append(v); return len(new) - 1

done, moved = {}, {}
def move(i, group):                                            # 버퍼 조각을 그대로 옮김 (한 번만)
    if i not in moved: moved[i] = put(group, view(i), views[i])
    return moved[i]
def srgb(a):                                                   # toon.js toneOf 와 같은 식
    v = a[:, :3].astype(np.float64) / 65535; s = np.where(v <= .0031308, v * 12.92, 1.055 * np.maximum(v, 1e-12) ** (1 / 2.4) - .055)
    return np.concatenate([np.floor(255 * s + .5).clip(0, 255), np.full((len(a), 1), 255)], 1).astype(np.uint8)
def accessor(i, group, name):
    if i in done: return done[i]
    a = dict(accs[i])
    if name == 'COLOR_0':
        x = np.frombuffer(view(a['bufferView']), np.uint16, a['count'] * 4, a.get('byteOffset', 0)).reshape(-1, 4)
        a = {'bufferView': put(group, srgb(x).tobytes()), 'componentType': 5121, 'count': a['count'], 'type': 'VEC4', 'normalized': True}
    elif name.startswith('_CAST'):
        x = np.frombuffer(view(a['bufferView']), np.uint8, a['count'] * 4, a.get('byteOffset', 0)).reshape(-1, 4); k = np.flatnonzero(x.any(1))
        if 0 < len(k) < .64 * len(x):
            a = {'componentType': 5121, 'count': len(x), 'type': 'VEC4', 'normalized': True,
                 'sparse': {'count': len(k), 'indices': {'bufferView': put(group, k.astype(np.uint16).tobytes()), 'componentType': 5123}, 'values': {'bufferView': put(group, x[k].tobytes())}}}
        else: a['bufferView'] = move(a['bufferView'], group)
    else:
        if 'bufferView' in a: a['bufferView'] = move(a['bufferView'], group)
        if 'sparse' in a:
            s = json.loads(json.dumps(a['sparse'])); a['sparse'] = s
            for k in ('indices', 'values'): s[k]['bufferView'] = move(s[k]['bufferView'], group)
    out.append(a); done[i] = len(out) - 1; return done[i]
out = []
for mi, m in enumerate(g['meshes']):
    group = GROUP[owner[mi]]
    for p in m['primitives']:
        p['attributes'] = {('_TONE' if k == 'COLOR_0' else k): accessor(i, group, k) for k, i in p['attributes'].items()}
        p['indices'] = accessor(p['indices'], group, 'index')
        for t in p.get('targets', []):
            for k in t: t[k] = accessor(t[k], group, 'morph')

shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT); files = {}
def text(name, data):
    s = base64.b64encode(data).decode(); s = '\n'.join(s[i:i + 1000] for i in range(0, len(s), 1000)) + '\n'
    open(f'{OUT}/{name}', 'w').write(s); files[name] = len(s)
for im in g['images']:
    f = im['name'] + '.png'; d = view(im.pop('bufferView')); open(f'{OUT}/{f}', 'wb').write(d); im['uri'] = f; files[f] = len(d)
for k, b in bufs.items(): text(k + '.b64.txt', bytes(b))
text('motion.b64.txt', gzip.decompress(open('build/page/motion.bin', 'rb').read()))
g['buffers'] = [{'name': k, 'uri': k + '.b64.txt', 'byteLength': len(b)} for k, b in bufs.items()]
g['bufferViews'], g['accessors'], g['files'] = new, out, files
g = {'asset': g.pop('asset'), 'files': g.pop('files'), **g}
line = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':'))
def dump(v):                                                   # 목록은 한 줄에 하나씩: 사람이 읽고 비교하기 쉽게
    if isinstance(v, list) and v and isinstance(v[0], dict): return '[\n' + ',\n'.join(line(x) for x in v) + '\n]'
    return line(v)
open(f'{OUT}/model.json', 'w').write('{\n' + ',\n'.join(f'{json.dumps(k)}: {dump(v)}' for k, v in g.items()) + '\n}\n')
total = 0
for r, _, fs in os.walk('out/site'):
    for f in sorted(fs): z = os.path.getsize(f'{r}/{f}'); total += z; print(f'{z / 1e3:9.1f} KB  {os.path.relpath(r, "out/site")}/{f}')
every = b''.join(open(f'{OUT}/{f}', 'rb').read() for f in files if f.endswith('.txt'))
print(f'합계 {total / 1e6:.2f} MB, 글 데이터 {len(every) / 1e6:.2f} MB (전송 때 gzip 이면 {len(gzip.compress(every, 6)) / 1e6:.2f} MB)')
