"""옷 속에 있어야 할 몸(몸통·위팔)이 밖에서 보이는지: 둘레 14방향에서 옷에 가려지지 않고 보이는 몸의 넓이(px²). python checks/leak.py [parts.pkl]"""
import _path
import pickle, sys
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
import poke, rig
from geo import *

VIEW = [unit(np.array([np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)])) for e, n in ((.12, 8), (.5, 6)) for a in np.arange(n) * 2 * np.pi / n]


def more(K):
    T = rig.arm_pose(K, 0); rz, rx = poke.rz, poke.rx; up = lambda e, s: {**T, 'arm.L': rz(e) @ T['arm.L'], 'arm.R': rz(-e) @ T['arm.R'], 'shoulder.L': rz(s), 'shoulder.R': rz(-s)}
    return {**poke.poses(K), 'up45': up(40, 8), 'up80': up(68, 16), 'fwd85': {'arm.L': rx(-85), 'arm.R': rx(-85)}, 'fwd140': {'arm.L': rx(-140), 'arm.R': rx(-140), 'shoulder.L': rz(8), 'shoulder.R': rz(-8)}, 'back45': {'arm.L': rx(45), 'arm.R': rx(45)}}


def leak(P, M):
    b = P['base']['meshes'][0]; v = rig.deform(b.v, b.bi, b.bw, M); x, y, d = rig.px(b.v); t = b.tri(); c0 = np.stack([x, y], 1)[t].mean(1); on = (np.abs(c0[:, 0]) < 104) & (c0[:, 1] > 372) & (c0[:, 1] < 540); t = t[on]; c0 = c0[on]
    V, F, n = [], [], 0
    for pid in ('dress', 'apron', 'chest', 'base', 'face'):
        for m in P[pid]['meshes']: w = rig.deform(m.v, m.bi, m.bw, M); V.append(w); F.append(m.tri() + n); n += len(w)
    R = RayMeshIntersector(trimesh.Trimesh(np.concatenate(V), np.concatenate(F), process=False)); c = v[t].mean(1); fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); ar = np.linalg.norm(fn, axis=1) / 2; fn = unit(fn); seen = np.zeros(len(t), bool)
    for w in VIEW:
        q = np.where((fn @ w > .15) & ~seen)[0]; seen[q[~R.intersects_any(c[q] + fn[q] * .002, np.tile(w, (len(q), 1)))]] = True
    return ar[seen].sum() * 1e4, c0[seen], ar[seen] * 1e4


if __name__ == '__main__':
    P = {p['id']: p for p in pickle.load(open(sys.argv[1] if len(sys.argv) > 1 else 'build/parts.pkl', 'rb'))}; K = rig.Skin()
    for nm, R in more(K).items():
        a, c, w = leak(P, rig.pose(K, R)); print(f'{nm:8s} 보이는 몸 {a:6.1f}px²', '' if not len(c) else f'|x| {np.abs(c[:, 0]).min():.0f}~{np.abs(c[:, 0]).max():.0f}  y {c[:, 1].min():.0f}~{c[:, 1].max():.0f}')
