"""움직였을 때 몸이 옷 밖으로 나오는지: 몸 표면의 점에서 안쪽으로 쏜 선이 옷 겉면을 먼저 만나면 밖에 있는 것"""
import _path
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
import rig
from geo import *

rx, ry, rz = (lambda a: rig.rot([1, 0, 0], a)), (lambda a: rig.rot([0, 1, 0], a)), (lambda a: rig.rot([0, 0, 1], a))
def poses(K):
    T = rig.arm_pose(K, 0); A = rig.arm_pose(K, 35)
    up = {'arm.L': rz(115), 'arm.R': rz(-115), 'elbow.L': rz(25), 'elbow.R': rz(-25), 'shoulder.L': rz(14), 'shoulder.R': rz(-14)}
    fw = {'arm.L': rx(-85), 'arm.R': rx(-85), 'elbow.L': rx(-20), 'elbow.R': rx(-60)}
    back = {'arm.L': rx(40), 'arm.R': rx(40), 'elbow.L': rx(-60), 'elbow.R': rx(-20), 'chest': ry(18), 'spine': rx(12)}
    bend = {'spine': rx(25), 'chest': rx(15), 'head': rx(-20), 'arm.L': rz(40), 'arm.R': rz(-40), 'elbow.L': ry(-80), 'elbow.R': ry(80)}
    return dict(T=T, A=A, up=up, forward=fw, back=back, bend=bend)

def world(m, M):
    return rig.deform(m.v, m.bi, m.bw, M)

def outside(base, cloth, M, reach=.16):
    """-> 몸의 점마다 옷 밖으로 나온 깊이 (안 나왔으면 0)"""
    v, f, n = [], [], 0
    for m in cloth:
        v.append(world(m, M)); f.append(m.tri() + n); n += len(m.v)
    V, F = np.concatenate(v), np.concatenate(f)
    T = trimesh.Trimesh(V, F, process=False)
    R = RayMeshIntersector(T)
    p = world(base, M); nn = rig.deform_n(base.nrm, base.bi, base.bw, M)
    out = np.zeros(len(p))
    loc, ri, ti = R.intersects_location(p + nn * 1e-4, -nn, multiple_hits=False)
    fn = np.cross(V[F[ti, 1]] - V[F[ti, 0]], V[F[ti, 2]] - V[F[ti, 0]])
    d = np.linalg.norm(loc - p[ri], axis=1)
    hit = (np.einsum('ij,ij->i', fn, -nn[ri]) < 0) & (d < reach)
    out[ri[hit]] = d[hit]
    return out

if __name__ == '__main__':
    import pickle, sys
    P = {p['id']: p for p in pickle.load(open(sys.argv[1], 'rb'))}; K = rig.Skin()
    b = P['base']['meshes'][0]
    x, y, d = rig.px(b.v)
    for nm, R in poses(K).items():
        o = outside(b, P['dress']['meshes'], rig.pose(K, R)) / rig.SXY
        i = np.where(o > .3)[0]
        print(f'{nm:8s} 나온 점 {len(i):4d}', '' if not len(i) else f'최대 {o.max():.1f}px  y {y[i].min():.0f}~{y[i].max():.0f}  |x| {np.abs(x[i]).min():.0f}~{np.abs(x[i]).max():.0f}')
