"""닫힘 검사: 같은 자리 꼭짓점을 합친 뒤, 면이 하나뿐인 변(구멍)과 셋 이상인 변을 셈"""
import numpy as np


def weld(m, q=20000):
    key = np.round(m.v * q).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    f = inv.reshape(-1)[m.tri()]
    return f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]


def edges(f):
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
    _, c = np.unique(e, axis=0, return_counts=True)
    return int((c == 1).sum()), int((c > 2).sum())


def shells(f):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    u, i = np.unique(f, return_inverse=True)
    i = i.reshape(f.shape)
    g = coo_matrix((np.ones(len(i) * 2), (np.r_[i[:, 0], i[:, 1]], np.r_[i[:, 1], i[:, 2]])), shape=(len(u),) * 2)
    return connected_components(g, directed=False)[0]


def report(parts, detail=True):
    bad = 0
    for p in parts:
        o = [(m.name, *edges(weld(m))) for m in p['meshes']]
        op = [x for x in o if x[1]]
        bad += len(op)
        print(f"{p['label']:<14s} 조각 {len(o):3d}  열린 조각 {len(op):3d}", (' '.join(f'{n}({k})' for n, k, _ in op))[:170] if detail else '')
    return bad


def strict(m):
    """불리언 도구가 받아들이는 완전한 닫힌 메시인지 (모든 변이 정확히 두 면, 방향 일치)"""
    import solid
    if edges(weld(m)) != (0, 0):
        return False
    try:
        return solid.solid(m.copy())[0].status().name == 'NoError'
    except Exception:
        return False
