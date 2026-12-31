"""동작을 흔들림까지 돌려 장면마다 뼈 행렬을 모음. 세 판 모두 우리 뼈대(rig.Skin)의 번호와 좌표로 맞춰 줌
frames.take('web'|'mmd'|'vrm', {동작: 몇 장면마다 하나(1 = 1/30초)}, root='.') -> {동작: [장면, 뼈, 3, 4]}. root: ./make.sh keep 으로 남긴 판의 폴더"""
import _path
import base64, pickle
import numpy as np
import here, memo, rig

SEC = dict(idle=4, walk=3, run=2, turn=9, wave=5, dance=17, curtsy=5.6, flip=3.3)      # 웹에서 보는 길이(초). 백덤블링은 두 번째 뛰는 데까지
# 웹에서 돌려 둘 차례: (동작, 장면 수(1/60초), 화면을 돌리는 각도). 동작을 바꿀 때 앞 동작의 흔들림이 조금 남아서, 차례나 길이가 다르면 같은 동작도 몇 px 다르게 나옴. 그래서 차례가 같은 검사끼리만 나눠 씀
SECS = dict(idle=8, walk=4, run=3, turn=9, wave=5, dance=17, curtsy=6, flip=3)
PLAIN = [(c, 60 * (s + 1), 0) for c, s in SECS.items()]      # 꼬리, 머리카락, 팔다리
SPUN = [('idle', 360, 0), *PLAIN[1:], ('idle', 540, .06), ('idle', 540, .14), ('walk', 540, .10)]      # 리본: 뒤의 셋은 화면을 돌리면서
FAST = dict(flip=1, run=1, walk=3, dance=3, turn=3)          # 빠른 동작 (skirt.py): 몇 장면마다 하나
PACK = "const pack = (A) => { const b = new Uint8Array(A.buffer); let s = ''; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768)); return btoa(s); };"      # 숫자를 글로 풀지 않고 그대로 넘김
WEB = """([c, n, sp]) => { %s const r = window.model.rig, w = r.data.length, o = new Float32Array(n * w); if (!(r.data instanceof Float32Array)) throw 'r.data'; r.clip = null; r.play(c, 0); r.settle(); r.pose(0); r.solve(0, true);
  for (let k = 0; k < n; k++) { if (sp) { const p = k %% 150; r.spin(p < 24 ? sp : p >= 75 && p < 99 ? -sp : 0); } r.update(1 / 60); o.set(r.data, k * w); } return [r.n, pack(o)]; }""" % PACK
MMD = """(n) => { %s const s = window.mesh.skeleton, w = s.bones.length * 16, o = new Float64Array(n * w); for (let i = 0; i < n; i++) { window.helper.update(1 / 30); window.mesh.updateMatrixWorld(true);
  s.bones.forEach((q, j) => o.set(q.matrixWorld.clone().multiply(s.boneInverses[j]).elements, i * w + j * 16)); } return pack(o); }""" % PACK


# 동작을 돌리는 일은 여러 검사가 똑같이 하므로, 한 번 돌린 것을 build/memo 에 두고 나눠 씀. 모든 장면을 담아 두고, 검사마다 볼 장면만 고름. browser: 크롬의 판 (바뀌면 다시 돌리게)
def _web(browser, root, clips):
    from riglab import RigLab
    L = RigLab(root); out = []
    for c in clips: n, b = L.pg.evaluate(WEB, list(c)); out.append(np.frombuffer(base64.b64decode(b), np.float32).reshape(-1, n, 3, 4))
    L.close(); return out


def _mmd(browser, root):
    """이어 붙인 동작 전체 [장면(1/30초), 뼈, 4, 4]"""
    import mmdview, pmx
    K = rig.Skin(); info = pickle.load(open('build/pmx_info.pkl', 'rb')); name = {b['src']: b['name'] for b in info['bones'] if b['src']}; n = pickle.load(open('build/vmd_info.pkl', 'rb'))['n']
    B = mmdview.MMD('/pmx/all.vmd', True, pmx=root + '/build/pmx'); at = {q: j for j, q in enumerate(B.pg.evaluate('() => window.mesh.skeleton.bones.map((b) => b.name)'))}
    F = np.concatenate([np.frombuffer(base64.b64decode(B.pg.evaluate(MMD, min(300, n - i))), float).reshape(-1, len(at), 4, 4) for i in range(0, n, 300)]).swapaxes(2, 3); B.close()
    AP = rig.pose(K, rig.arm_pose(K, pmx.DOWN)); M = np.tile(np.eye(4), (n, len(K.bones), 1, 1))      # AP: MMD 의 기본 자세는 팔을 40도 내린 자세
    for k, q in enumerate(K.bones):
        j = at.get(name.get(q.name, ''))
        if j is not None: M[:, k, :3, :3] = F[:, j, :3, :3]; M[:, k, :3, 3] = F[:, j, :3, 3] / pmx.KM
        M[:, k] = M[:, k] @ np.vstack([AP[k][:3], [0, 0, 0, 1]])
    return M


def _vrm(browser, vrm, clips, every):
    from vrmview import moves
    return [(c, np.array(F), dt) for c, F, dt in moves(rig.Skin(), vrm, clips, every)]


def web_film(root, clips):
    return memo.call(_web, here.browser(), root, clips, files=[f'{root}/{f}' for f in ('out/lab.html', 'out/all_q.glb', 'out/page.glb', 'build/page/motion.bin')], name='film', wait=True)


def mmd_film(root):
    here.preview(); return memo.call(_mmd, here.browser(), root, files=['build/mmdjs', f'{root}/build/pmx', 'build/pmx_info.pkl', 'build/vmd_info.pkl'], name='film', wait=True)


def vrm_film(vrm, clips, every):
    here.preview(); return memo.call(_vrm, here.browser(), vrm, clips, every, files=['build/vrmjs', vrm, 'build/tracks.pkl'], name='film', wait=True)


def clips(jobs=PLAIN, every=6, last=0):
    """웹의 동작마다 (이름, [뼈 행렬], 장면 간격 초). 처음 0.5초를 지나 1/60초의 every 배마다, 끝의 last 장면은 빼고"""
    for (c, n, sp), F in zip(jobs, web_film('.', jobs)): yield c + (f' 화면돌림 {sp}' if sp else ''), F[-(-30 // every) * every:n - last:every].astype(float), every / 60


def reel(every=3, root='.'):
    """MMD 의 동작마다 (이름, [뼈 행렬], 장면 간격 초). 이어 붙인 동작의 처음부터 every 장면(1/30초)마다"""
    M = mmd_film(root); v = pickle.load(open('build/vmd_info.pkl', 'rb')); at = v['at'] + [('', v['n'])]; F = M[::every]
    return [(p, F[i // every:j // every], every / 30) for (p, i), (_, j) in zip(at, at[1:])]


def moving(kind, **k): return clips(**k) if kind == 'web' else reel() if kind == 'mmd' else moves()


def moves(vrm='build/whale_maid.vrm', clips=None, every=3):
    from vrmview import CLIPS
    return vrm_film(vrm, tuple(clips or CLIPS), every)


def fast(want):
    """빠른 동작의 차례. 백덤블링만 처음부터 보고, 나머지는 1초를 돌린 뒤부터"""
    return [(c, round(60 * (SEC[c] + (c != 'flip'))), 0) for c in want]


def web(want, root='.'):
    J = fast(want); return {c: F[0 if c == 'flip' else 60:][2 * want[c] - 1::2 * want[c]].astype(float) for (c, _, _), F in zip(J, web_film(root, J))}


def mmd(want, root='.'):
    v = pickle.load(open('build/vmd_info.pkl', 'rb')); at = v['at'] + [('', v['n'])]; M = mmd_film(root)
    return {c: M[i:j:want[c], :, :3] for (c, i), (_, j) in zip(at, at[1:]) if c in want}


def vrm(want, root='.'):
    from vrmview import CLIPS
    n = dict(CLIPS, flip=168, run=184, dance=1028, turn=528, curtsy=336)
    return {c: F[::want[c], :, :3] for c, F, _ in moves(root + '/build/whale_maid.vrm', [(c, n[c]) for c in want], 2)}


def each(fn, X):
    """장면마다 fn 을 여러 프로세스로 나눠 돌림. 결과와 순서는 [fn(x) for x in X] 와 같음. 물리는 앞 장면에서 이어지므로 못 나누지만, 뚫렸는지 보는 것은 장면마다 따로임"""
    X = list(X)
    if memo.hands(len(X) or 1) < 2: return [fn(x) for x in X]
    with memo.fork(fn, len(X)) as p: return p.map(memo._go, X, chunksize=4)


def take(kind, want, root='.'): return dict(web=web, mmd=mmd, vrm=vrm)[kind](want, root)


if __name__ == '__main__':                                   # 검사들이 쓸 움직임을 미리 돌려 둠: python checks/frames.py web spun mmd vrm
    import sys
    for k in sys.argv[1:]: dict(web=lambda: web_film('.', PLAIN), spun=lambda: web_film('.', SPUN), fast=lambda: web_film('.', fast(FAST)), mmd=lambda: mmd_film('.'), vrm=moves)[k]()
