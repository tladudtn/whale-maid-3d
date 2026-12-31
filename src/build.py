"""전체 빌드: 뼈가 든 정밀 GLB, 파츠별 GLB 묶음, 페이지용 압축본(모델 + 움직임)"""
import gzip
import expr
import json
import os
import pickle
import zipfile

import bake
import body
import glb
import handpose
import mats
import motion
import parts
import rig
import solid
from geo import *

from credit import KO as CREDIT


def weighted():
    """파츠 + 뼈 가중치 + 그늘(팔을 벌린 자세에서 계산)"""
    P = parts.build()
    for p in P:
        if p['cat'] != '얼굴':
            p['meshes'] = [m if getattr(m, 'lat', None) else solid.tidy_ok(m, .0012) for m in p['meshes']]
    K = rig.Skin(); K.bind(P); shade(P, K); return P, K


def shade(P, K, **how):
    """그늘은 팔을 벌린 자세에서 계산 (팔을 내린 자세로 하면 소매 그늘이 몸판과 치마에 짙게 남음)"""
    T = rig.pose(K, rig.arm_pose(K, 8)); keep = []
    for p in P:
        for m in p['meshes']:
            keep.append((m, m.v, m.nrm)); m.rest = m.v      # rest: 팔을 벌리기 전 자리 (손의 자리를 찾을 때 씀)
            m.v, m.nrm = rig.deform(m.v, m.bi, m.bw, T), rig.deform_n(m.nrm, m.bi, m.bw, T)
    bake.bake_split(P, **how)
    for m, v, n in keep:
        m.v, m.nrm = v, n; del m.rest


if __name__ == '__main__':
    import slim, sys
    M = mats.table()
    old = 'page' in sys.argv and 'motion' not in sys.argv      # page 뒤에 motion 을 붙이면 동작도 다시 (약 16초). 안 붙이면 build/tracks.pkl 의 것을 그대로 씀
    if 'page' in sys.argv: P, K = pickle.load(open(sys.argv[2], 'rb')), rig.Skin()      # python src/build.py page build/prev_slim.pkl: 이미 줄인 파츠로 GLB 와 페이지 데이터만 (tools/prev.py 로 고친 것을 뷰어에서 볼 때). 뼈 무게는 줄이기 전에 매겨 둔 것을 씀
    elif 'again' in sys.argv: P, K = pickle.load(open('build/parts_raw.pkl', 'rb')), rig.Skin(); K.bind(P)      # 면 줄이기부터 다시 (모양은 그대로일 때)
    else: P, K = weighted(); pickle.dump(P, open('build/parts_raw.pkl', 'wb'))
    if 'page' not in sys.argv: print(slim.all(P, 'web', M, say=True, draft='draft' in sys.argv))
    pickle.dump(P, open('build/parts.pkl', 'wb'))
    w, _, f, _, _ = body.hand_frame()
    INFO = {'chin': CH, 'headH': HEAD_H, 'lift': (SOLE - body.FOOT) * KY / 100, 'hand': (w + f * .22).tolist(), 'faces': {k: [n, m] for k, (n, m) in expr.EXPRESS.items()}}
    TR = pickle.load(open('build/tracks.pkl', 'rb'))['tracks'] if old else motion.tracks(motion.Maker())
    d, tris = glb.export(P, M, CREDIT, extras=INFO, skel=K, clips=TR)
    open('out/whale_maid_v4.glb', 'wb').write(d)
    pickle.dump(dict(info=INFO, tracks=TR), open('build/tracks.pkl', 'wb'))      # bake.py 가 흔들림을 계산해 넣을 때 씀
    # 페이지용: 상자 하나로 양자화, 뼈·움직임은 따로 담아 페이지가 직접 계산
    V = np.concatenate([m.v for p in P for m in p['meshes']]); lo, hi = V.min(0), V.max(0); ctr, ext = (lo + hi) / 2, float((hi - lo).max() / 2 * 1.02)
    r = lambda a, n=5: np.round(np.asarray(a, float), n).tolist()
    bones = [dict(n=b.name, p=-1 if b.parent is None else K.id[b.parent], h=r(K.head[i]), t=r(rig.W3(b.tail) if b.tail is not None else K.head[i] + [0, .1, 0]), k=b.kind) for i, b in enumerate(K.bones)]
    clips, blob = [], b''
    for name, c in TR.items():
        q = np.round(c['q'] * 32767).astype('<i2'); s = c['shift'].astype('<f4'); m_ = c['morph'].astype('<f4')
        clips.append(dict(id=name, label=c['label'], fps=c['fps'], n=c['n'], wind=c['wind'], bones=[K.id[b] for b in c['bones']], keys=c['keys'], at=len(blob))); blob += s.tobytes() + m_.tobytes() + q.tobytes()
        blob += b'\0' * (-len(blob) % 4)
    page = dict(INFO, q=[*r(ctr, 6), ext], box=[r(lo), r(hi)], bones=bones, clips=clips, front=rig.front_wall(P, K), lay=rig.ribbon_lay(K), hands=handpose.page(K), girth=r([body.TAIL_R(t) / 100 for a, b in zip(rig.TAIL_F[1:], rig.TAIL_F[2:]) for t in (a, (a + b) / 2)], 3), poses={v: [[K.id[n], r(motion.quat(R_)), r(o_)] for n, (R_, o_) in rig.drawing_pose(v, K).items()] for v in ('front', 'side', 'back')})
    q, _ = glb.export(P, M, CREDIT, scale=1.0, quant=True, extras=page, box=(ctr, ext))
    open('out/page.glb', 'wb').write(q)
    open('build/page/model.bin', 'wb').write(gzip.compress(q, 9, mtime=0)); open('build/page/motion.bin', 'wb').write(gzip.compress(blob, 9, mtime=0))
    # 검사용(뼈 없는 정지 모델)
    q, _ = glb.export(P, M, CREDIT, quant=True, extras=INFO); open('out/all_q.glb', 'wb').write(q)
    readme = ['고래 메이드 3D 모델 v4 - 파츠별 GLB', '', '모든 파일이 같은 기준점을 쓰므로 한 장면에 함께 불러오면 조립된 상태가 됩니다.', '필요 없는 파츠는 빼면 됩니다. 구두를 빼면 발바닥이 바닥에서 굽 높이만큼 떠 있으니 전체를 내려 주세요.', '움직이는 모델이 필요하면 뼈가 든 whale_maid_v4.glb 나 MMD·VRChat 묶음을 쓰세요.', '', CREDIT, '']
    with zipfile.ZipFile('out/whale_maid_v4_parts.zip', 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in P:
            one, n = glb.export(P, M, CREDIT, only=p['id'])
            z.writestr(f"{p['cat']}/{p['file']}.glb", one)
            readme.append(f"{p['cat']}/{p['file']}.glb  -  {p['label']} (삼각형 {n:,}개)")
        z.writestr('읽어보기.txt', '\ufeff' + '\r\n'.join(readme) + '\r\n')
    mb = lambda p: round(os.path.getsize(p) / 1e6, 2)
    print('전체', f'{tris:,}', '삼각형', mb('out/whale_maid_v4.glb'), 'MB | 파츠', len(P), '개', mb('out/whale_maid_v4_parts.zip'), 'MB | 페이지용', mb('build/page/model.bin'), '+', mb('build/page/motion.bin'), 'MB')
