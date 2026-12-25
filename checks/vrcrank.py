"""VRChat 성능 등급(PC): VRM Converter for VRChat 로 바꿨을 때 SDK 창에 나올 숫자를 VRM 에서 바로 셈. 하나라도 Good 을 넘으면 실패.
python checks/vrcrank.py [vrm 파일]
세는 법: 흔들림의 뿌리 뼈마다 VRCPhysBone 하나, 충돌 공마다 VRCPhysBoneCollider 하나. 흔들리는 뼈 = 뿌리와 그 아래 뼈 모두(끝 뼈도).
충돌 검사 = (뼈 - 뿌리 - 갈라지는 뿌리의 바로 아래 뼈들) x 충돌체. v5.2 를 이렇게 세면 SDK 창에 나온 26 / 95 / 42 / 592 와 똑같음
등급 표: creators.vrchat.com 의 Performance Ranks. 셈법: kurotu/VRCQuestTools 의 AvatarDynamics.cs (docs/sources.md)"""
import _path
import json, struct, sys
import numpy as np

RANK = ('Excellent', 'Good', 'Medium', 'Poor')
LIMIT = {'삼각형': (32000, 70000, 70000, 70000), '재질 칸': (4, 8, 16, 32), '스킨 메시': (1, 2, 8, 16), '뼈': (75, 150, 256, 400), '그림 메모리 MB': (40, 75, 110, 150),
         'PhysBone 컴포넌트': (4, 8, 16, 32), 'PhysBone 이 움직이는 뼈': (16, 64, 128, 256), 'PhysBone 충돌체': (4, 8, 16, 32), 'PhysBone 충돌 검사': (32, 128, 256, 512), '크기 m': (2.5, 4, 5, 5)}


def read(f):
    b = open(f, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; return json.loads(b[20:20 + n]), b[28 + n:]


def under(N, r):
    """뼈 r 과 그 아래 뼈 모두"""
    out, st = [], [r]
    while st: i = st.pop(); out.append(i); st += N[i].get('children', [])
    return out


def places(j):
    N = j['nodes']; W = np.zeros((len(N), 3)); st = [(r, np.zeros(3)) for r in j['scenes'][0]['nodes']]
    while st: i, p = st.pop(); W[i] = p + N[i].get('translation', [0, 0, 0]); st += [(c, W[i]) for c in N[i].get('children', [])]
    return W


def stats(f='build/whale_maid.vrm'):
    """-> ({항목: 값}, [문제], (가장 좁은 틈 mm, 어디))"""
    j, blob = read(f); N, S, A = j['nodes'], j['extensions']['VRM']['secondaryAnimation'], j['accessors']; W = places(j); G, CG = S['boneGroups'], S['colliderGroups']; bad = []
    comp = bones = check = 0; used = set(); tight = (9e9, '')
    for g in G:
        cs = sorted(set(g['colliderGroups'])); used |= set(cs); balls = [(W[CG[c]['node']] + np.array([o['offset']['x'], o['offset']['y'], -o['offset']['z']]), o['radius'], N[CG[c]['node']]['name']) for c in cs for o in CG[c]['colliders']]
        if g['stiffiness'] > 4: bad.append(f'{g["comment"]}: 단단함이 4 를 넘으면 Pull 이 1 을 넘음')
        for r in g['bones']:
            L = under(N, r); split = [i for i in L if len(N[i].get('children', [])) > 1]; comp += 1; bones += len(L); check += (len(L) - 1 - sum(len(N[i]['children']) for i in split)) * len(balls)
            if split and split != [r]: bad.append(f'{N[r]["name"]}: 갈라지는 뼈는 뿌리 하나여야 함')
            if split and np.linalg.norm(W[N[r]['children'][0]] - W[r]) > 1e-6: bad.append(f'{N[r]["name"]}: 갈라지는 뿌리가 첫 사슬과 같은 자리가 아님 (VRM 앱에서 통째로 흔들림)')
            bad += [f'{N[i]["name"]}: 끝 뼈가 없어 마지막 마디가 움직이지 않음' for i in L if not N[i].get('children') and not N[i]['name'].rstrip('LR').rstrip('_').endswith('_end')]
            fixed = {r} | (set(N[r].get('children', [])) if r in split else set())      # 자리가 움직이지 않는 관절
            for i in set(L) - fixed:
                for p, rad, nm in balls: d = (np.linalg.norm(W[i] - p) - rad - g['hitRadius']) * 1000; tight = min(tight, (d, f'{N[i]["name"]} - {nm} 의 공'))
    tri = sum(A[p['indices']]['count'] // 3 for m in j['meshes'] for p in m['primitives']); q = [(A[p['attributes']['POSITION']]['min'], A[p['attributes']['POSITION']]['max']) for m in j['meshes'] for p in m['primitives']]; box = np.max([b for _, b in q], 0) - np.min([a for a, _ in q], 0)
    mem = 0
    for im in j['images']:                                   # 유니티 기본값: 가장 긴 변 2048, 1바이트/화소(BC7), 밉맵까지 4/3 배
        v = j['bufferViews'][im['bufferView']]; w, h = struct.unpack('>II', blob[v['byteOffset'] + 16:v['byteOffset'] + 24]); k = min(1, 2048 / max(w, h)); mem += w * h * k * k * 4 / 3 / 2 ** 20 if im['name'] != 'thumbnail' else 0
    have = {'삼각형': tri, '재질 칸': len(j['materials']), '스킨 메시': 1, '뼈': len(j['skins'][0]['joints']), '그림 메모리 MB': round(mem, 1), 'PhysBone 컴포넌트': comp, 'PhysBone 이 움직이는 뼈': bones,
            'PhysBone 충돌체': sum(len(CG[c]['colliders']) for c in used), 'PhysBone 충돌 검사': check, '크기 m': round(float(box.max()), 2)}      # 스킨 메시: 변환기가 하나로 합침
    if tight[0] < 0: bad.append('기본 자세에서 공이 관절을 밀고 있음')
    return have, bad, tight


def main(f='build/whale_maid.vrm'):
    have, bad, tight = stats(f); worst = 0
    for k, v in have.items():
        r = next((i for i, x in enumerate(LIMIT[k]) if v <= x), 4); worst = max(worst, r); print(f'{k:16s} {v:>9,}  (Good {LIMIT[k][1]:,} 까지)  {(*RANK, "VeryPoor")[r]}')
    print(f'기본 자세에서 공과 관절의 가장 좁은 틈 {tight[0]:.1f}mm ({tight[1]})')
    for b in bad: print('문제', b)
    print('PC 등급 ' + (*RANK, 'VeryPoor')[worst] + (' 이상' if worst <= 1 else '')); sys.exit(bool(bad) or worst > 1)


if __name__ == '__main__': main(*sys.argv[1:2])
