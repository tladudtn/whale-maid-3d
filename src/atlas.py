"""색·무늬·그늘을 새 UV 한 장에 굽기 (정점 색을 못 쓰는 MMD·VRM·FBX 용)"""
import ctypes
import io

import cv2
import here
import numpy as np
import xatlas
from PIL import Image

import mats
import memo
from geo import *

GROUP = {'skin': 'body', 'palm': 'body', 'neck': 'body', 'tail': 'body', 'fin': 'body', 'hair_front': 'hair', 'hair_lock': 'hair', 'hair_dome': 'hair', 'skin_face': 'face'}
EYES = ('eye_white', 'iris', 'eye_light', 'lash', 'line_soft', 'brow', 'mouth_line', 'mouth_in', 'tongue', 'teeth', 'skin_rim')
# 재질별 촘촘함 (1 = 묶음 평균)
DENS = {'skin': 1.0, 'palm': 2.2, 'neck': 1.0, 'tail': .8, 'fin': 1.1, 'hair_front': 1.5, 'hair_lock': .85, 'hair_dome': .8, 'dress': 1.0, 'sleeve': 1.0, 'apron': 1.15, 'bib': 1.15, 'corset': 1.1, 'ribbon': 1.0, 'frill': .8,
        'lining': .22, 'plain': .85, 'drawers': 1.3, 'shoe': .7, 'gold': 1.2, 'gem': 2.0}
PLAIN = {'base': .45, 'socks': .5}


def group_of(pid, mat):
    return 'eyes' if mat in EYES else 'body' if pid == 'base' else GROUP.get(mat, 'cloth')


class Chunk:
    """(파츠, 재질) 하나: 새 UV 를 가진 삼각형 묶음"""
    def __init__(self, **k):
        self.__dict__.update(k)


def split(P):
    """파츠 -> 재질별 조각"""
    out = []
    for p in P:
        for m in p['meshes']:
            t = m.tri(); tm = getattr(m, 'tm', None); ms = getattr(m, 'mats', None) or [m.mat]
            tm = np.zeros(len(t), int) if tm is None else tm
            for i, k in enumerate(ms):
                f = t[tm == i]
                if len(f):
                    u, inv = np.unique(f, return_inverse=True)
                    one = np.ones(len(u))
                    out.append(Chunk(hi=getattr(m, 'hi', None), src0=getattr(m, 'src', np.arange(len(m.v)))[u], pid=p['id'], obj=m.name, mat=k, group=group_of(p['id'], k), src=u, tri=inv.reshape(-1, 3), v=m.v[u], n=m.nrm[u] if m.nrm is not None else normals(m)[u],
                                     uv0=np.zeros((len(u), 2)) if m.uv is None else m.uv[u], col=np.ones((len(u), 3)) if m.col is None else m.col[u],
                                     ao=one if m.ao is None else getattr(m, 'fix', m.ao)[u], line=one if m.line is None else m.line[u], bi=m.bi[u], bw=m.bw[u], morph={a: d[u] for a, d in m.morph.items()}))
    return out


def take(c, i, tri, uv):
    """점 번호 i 로 다시 늘어놓음"""
    r = Chunk(**c.__dict__)
    for k in ('src', 'src0', 'v', 'n', 'uv0', 'col', 'ao', 'line', 'bi', 'bw'):
        setattr(r, k, getattr(c, k)[i])
    r.morph = {a: d[i] for a, d in c.morph.items()}
    r.tri, r.uv = tri, uv
    return r


def fine(c, step=.022):
    """그림을 구울 때만 쓰는 잘게 나눈 조각: 가벼운 면을 2px 남짓으로 나누고, 점마다 정밀 메시의 같은 자리에서 무늬 좌표·색·그늘·선 굵기를 가져옴"""
    import ctypes as C
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    import slim
    h = c.hi; T = h.tri(); nv = len(h.v); tm = np.zeros(len(T), int) if getattr(h, 'tm', None) is None else np.asarray(h.tm)
    F = T[tm == (getattr(h, 'mats', None) or [h.mat]).index(c.mat)]
    comp = connected_components(coo_matrix((np.ones(len(F) * 2), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), shape=(nv, nv)), directed=False)[1]
    # uk: 무늬 좌표 1 의 실제 길이
    hu = np.zeros((nv, 2)) if h.uv is None else np.asarray(h.uv, float); p, q = h.v[F], hu[F]; a3 = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum()
    a2 = np.abs((q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0])).sum(); uk = np.sqrt(a3 / a2) if a2 > 1e-12 else 0.0
    P = c.v[c.tri]; e = np.max([np.linalg.norm(P[:, i] - P[:, (i + 1) % 3], axis=1) for i in range(3)], 0); lv = np.clip(np.ceil(e / step), 1, 40).astype(int); O = [[] for _ in range(6)]; a = 0
    for n in np.unique(lv):                                  # 같은 수로 나누는 면끼리 한꺼번에
        f = c.tri[lv == n]; ij = np.array([(i, j) for i in range(n + 1) for j in range(n + 1 - i)]); at = {tuple(x): q for q, x in enumerate(ij)}
        w = np.c_[n - ij.sum(1), ij] / n; w2 = w * .998 + .002 / 3      # w2: 아주 살짝 안쪽 (이음매 위의 점이 건너편을 잡지 않게)
        s = np.array([(at[i, j], at[i + 1, j], at[i, j + 1]) for i in range(n) for j in range(n - i)] + [(at[i + 1, j], at[i + 1, j + 1], at[i, j + 1]) for i in range(n - 1) for j in range(n - 1 - i)])
        g = lambda x, w: np.einsum('ka,fad->fkd', w, x[f]).reshape(-1, x.shape[1])
        for o, x in zip(O, (g(c.v, w2), g(c.uv0, w2), g(c.n, w), g(c.uv, w), np.repeat(comp[c.src0[f[:, 0]]], len(w)), (s[None] + np.arange(len(f))[:, None, None] * len(w)).reshape(-1, 3) + a)): o.append(x)
        a += len(f) * len(w)
    V, E, N, U, K, t = (np.concatenate(o) for o in O); of, ow = np.zeros(len(V), np.int32), np.zeros((len(V), 3)); D, I = C.POINTER(C.c_double), C.POINTER(C.c_int)
    d, i = (lambda x: np.ascontiguousarray(x, np.float64)), (lambda x: np.ascontiguousarray(x, np.int32)); A = [d(V), d(unit(N)), d(E * uk), i(K), i(F), i(comp[F[:, 0]]), d(h.v), d(hu * uk)]; p = [x.ctypes.data_as(D if x.dtype == np.float64 else I) for x in A]
    slim.engine().project(C.c_int(len(V)), *p[:4], C.c_int(len(F)), *p[4:], C.c_double(.05), C.c_double(.03), C.c_double(.05), of.ctypes.data_as(I), ow.ctypes.data_as(D))
    assert (of >= 0).all(), (c.pid, c.mat, '정밀 메시에서 짝을 못 찾은 점', int((of < 0).sum()))
    j = F[of]; g = lambda x: (np.asarray(x, float)[j] * ow.reshape(-1, 3, *[1] * (np.ndim(x) - 1))).sum(1); one = np.ones(nv)
    return Chunk(mat=c.mat, pid=c.pid, group=c.group, tri=t, uv=U, v=V, uv0=g(hu), col=np.ones((len(V), 3)) if h.col is None else g(h.col), ao=g(one if h.ao is None else getattr(h, 'fix', h.ao)), line=g(one if h.line is None else h.line))


def slim_tri(c, h=.0012):
    """높이가 0.12px 보다 얇은 바늘 모양 면"""
    a, b, d = (c.v[c.tri[:, i]] for i in range(3))
    ar = np.linalg.norm(np.cross(b - a, d - a), axis=1)
    ln = np.max([np.linalg.norm(b - a, axis=1), np.linalg.norm(d - b, axis=1), np.linalg.norm(a - d, axis=1)], 0)
    return ar < h * np.maximum(ln, 1e-9)


def unwrap(cs, size, pad=5):
    """한 묶음을 정사각형 한 장에 펼침"""
    def run(sub, **o):
        A = xatlas.Atlas(); info = []
        for c in sub:
            k = (PLAIN.get(c.pid, DENS['plain']) if c.mat == 'plain' else DENS[c.mat]) * 100
            bad = slim_tri(c)
            u, inv = np.unique(c.tri[~bad], return_inverse=True)
            A.add_mesh((c.v[u] * k).astype(np.float32), inv.reshape(-1, 3).astype(np.uint32), c.n[u].astype(np.float32))
            info.append((c, bad, u, k))
        co = xatlas.ChartOptions(); co.max_iterations = 2; co.normal_deviation_weight = o.get('dev', 1.6); co.max_cost = o.get('cost', 3.0); co.normal_seam_weight = 1.0; co.max_boundary_length = o.get('most', 0.0)
        po = xatlas.PackOptions(); po.padding = pad; po.bilinear = True; po.create_image = False
        if o.get('tpu'):
            po.texels_per_unit = o['tpu']
        else:
            po.resolution = size
        A.generate(co, po)
        return A, info

    def blur(A, info):
        """심하게 찌그러져 그림이 흐려질 면의 넓이 (px²): 그림의 촘촘함이 보통의 절반도 안 되는 면"""
        n = 0
        for i, (c, _, u, k) in enumerate(info):
            vm, f, uv = A[i]; f = f.astype(int); area = lambda x: np.linalg.norm(np.cross(x[f][:, 1] - x[f][:, 0], x[f][:, 2] - x[f][:, 0]), axis=1); a3 = area(c.v[u[vm.astype(int)]]) * k * k; a2 = area(np.c_[uv * [A.width, A.height], np.zeros(len(uv))]); n += a3[np.sqrt(a2 / np.maximum(a3, 1e-9)) < .45 * A.texels_per_unit].sum() / 2 / k / k * 1e4
        return n
    # 치마 한 바퀴를 도는 프릴이 한 줄로 길게 펼쳐지면 그림이 몇 배로 커지거나(보통은 1.2~1.3배), 그 조각만 찌그러져 주름 그늘이 흐려짐. 그럴 때만 조각의 둘레를 제한해 나눠 펼침
    score = lambda A, info: (max(A.width, A.height) > size * 1.3, blur(A, info) > 2500, max(A.width, A.height)); A, info = run(cs)
    for most in (800.0, 400.0):
        if not any(score(A, info)[:2]): break
        B = run(cs, most=most)
        if score(*B) < score(A, info): A, info = B
    out = []
    for i, (c, bad, u, k) in enumerate(info):
        vm, f, uv = A[i]
        vm = u[vm.astype(int)]; f = f.astype(int)
        uv = uv.astype(float)
        if bad.any():                                        # 바늘 면: 모양은 그대로 두고 색 자리만 가장 가까운 점에서
            from scipy.spatial import cKDTree
            t = c.tri[bad]
            q = lambda i: np.concatenate([c.v[i], c.uv0[i] * .05], 1)
            near = cKDTree(q(vm)).query(q(t[:, 0]))[1]       # 면마다 색 자리 하나
            key = np.stack([t.reshape(-1), np.repeat(near, 3)], 1)
            u2, inv = np.unique(key, axis=0, return_inverse=True)
            f = np.concatenate([f, len(vm) + inv.reshape(-1, 3)])
            vm, uv = np.concatenate([vm, u2[:, 0]]), np.concatenate([uv, uv[u2[:, 1]]])
        out.append(take(c, vm, f, uv))
    ut = A.utilization; ut = ut[0] if hasattr(ut, '__len__') else ut
    print(f'  펼친 조각 {A.chart_count}, 크기 {A.width}x{A.height}, 채움 {ut:.2f}, 장수 {A.atlas_count}, 바늘 면 {sum(int(b.sum()) for _, b, _, _ in info)}, 흐린 넓이 {blur(A, info):.0f}px²')
    if max(A.width, A.height) > size * 1.8:
        raise ValueError('펼치기 실패: 지나치게 늘어난 조각이 있음')
    return out


def _tex(png):
    a = np.asarray(Image.open(io.BytesIO(png)).convert('RGB')).astype(np.float32) / 255
    return np.ascontiguousarray(lin(a).astype(np.float32))


def srgb8(a):
    a = np.clip(a, 0, 1)
    a = np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)
    return np.round(a * 255).astype(np.uint8)


def paint(cs, W, H, M, ao=.8):
    """-> (밝은 색 그림, 그늘 색 그림) uint8 RGB"""
    lib = ctypes.CDLL(here.compiled('src/raster.c', 'gcc', '-ffast-math'))
    names = sorted({c.mat for c in cs if M[c.mat].get('png')}); T = [_tex(M[k]['png']) for k in names]
    uv, src, col, mt = [], [], [], []
    for c in cs:
        e = M[c.mat]['extras']; f = c.tri; n = len(f)
        base = lin(M[c.mat].get('color') or '#ffffff')
        uv.append((c.uv * [W, H])[f].reshape(n, 6)); src.append(c.uv0[f].reshape(n, 6))
        col.append(np.concatenate([lin(c.col) * base, c.ao[:, None]], 1)[f].reshape(n, 12))
        flat = e.get('flat')
        mt.append(np.tile([*(np.ones(3) if flat else lin(e['shade'])), e.get('aoE', .42), e.get('aoS', .14), 0 if flat else e.get('ao', 1) * ao, names.index(c.mat) if c.mat in names else -1], (n, 1)))
    a = [np.ascontiguousarray(np.concatenate(x), np.float32) for x in (uv, src, col, mt)]
    L, S, V = np.zeros((H, W, 3), np.float32), np.zeros((H, W, 3), np.float32), np.zeros((H, W), np.float32)
    fp = ctypes.POINTER(ctypes.c_float); P_ = lambda x: x.ctypes.data_as(fp)
    tx = (fp * max(1, len(T)))(*[P_(t) for t in T]); ip = ctypes.c_int * max(1, len(T))
    lib.bake(W, H, len(a[0]), *[P_(x) for x in a], tx, ip(*[t.shape[1] for t in T]), ip(*[t.shape[0] for t in T]), 3, P_(L), P_(S), P_(V))
    ok = V > 0
    out = []
    # 빈 곳은 가장 가까운 색으로 채움 (축소해서 볼 때 이음매가 드러나지 않게)
    d, lab = cv2.distanceTransformWithLabels((~ok).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    idx = np.zeros(lab.max() + 1, np.int64); yy, xx = np.nonzero(ok); idx[lab[yy, xx]] = yy * W + xx
    for I in (L, S):
        I = I / np.maximum(V, 1)[..., None]
        u = srgb8(I)
        out.append(u.reshape(-1, 3)[idx[lab]].copy())
    return out


def widths(cs, W, H):
    """외곽선 굵기 그림 (흰색 = 보통 굵기, 검정 = 없음)"""
    q = []
    for c in cs:
        c = getattr(c, 'fine', c); r = Chunk(**c.__dict__)
        r.col = np.repeat((np.zeros(len(c.v)) if c.mat == 'lining' else np.clip(c.line, 0, 1))[:, None], 3, 1); q.append(r)
    M = {c.mat: dict(extras=dict(flat=1, shade='#ffffff')) for c in cs}
    return paint(q, W, H, M, 0)[0][..., 0]


# ---------------------------------------------------------------- 눈·입: 원래 그림 + 색띠
EW, EH = 2048, 1024


def eyes_sheet(cs, M):
    im = np.zeros((EH, EW, 3), np.uint8) + 255
    put = lambda png, x, y: im.__setitem__((slice(y, y + png.shape[0]), slice(x, x + png.shape[1])), png)
    rd = lambda k: np.asarray(Image.open(io.BytesIO(M[k]['png'])).convert('RGB'))
    iris, white = rd('iris'), rd('eye_white')
    put(iris, 0, 0); put(white, 1288, 0)
    im[760:764, :1280] = iris[-1:]; im[:760, 1280:1284] = iris[:, -1:]; im[:672, 1284:1288] = white[:, :1]; im[672:676, 1288:2044] = white[-1:]; im[:672, 2044:] = white[:, -1:]
    out, y = [], 776
    done = {}
    for c in cs:
        if c.mat == 'iris':
            uv = np.clip(c.uv0, 0, 1) * [1280 / EW, 760 / EH]
        elif c.mat == 'eye_white':
            uv = (np.clip(c.uv0, 0, 1) * [756, 672] + [1288, 0]) / [EW, EH]
        else:                                                # 두 색 사이의 짧은 띠 (둘레를 같은 색으로 넓게 채워 축소해도 섞이지 않게)
            q = c.col * rgb(M[c.mat].get('color') or '#ffffff')
            if c.mat not in done:
                lum = q.sum(1); a, b = q[lum.argmin()], q[lum.argmax()]
                w = np.clip((np.arange(400) - 168) / 64, 0, 1)[None, :, None]
                col_, row_ = divmod(len(done), 5); y0, x0 = y + row_ * 48, col_ * 420      # 다섯 줄씩 옆으로
                assert x0 + 400 <= 1284 and y0 + 48 <= EH, '색띠가 그림 밖으로 나감'
                im[y0:y0 + 48, x0:x0 + 400] = srgb8(lin(a) * (1 - w) + lin(b) * w)
                done[c.mat] = (a, b, y0, x0)
            a, b, yy, xx = done[c.mat]
            e = lin(b) - lin(a)
            k = ((lin(q) - lin(a)) @ e) / max(e @ e, 1e-9) if e @ e > 1e-9 else np.zeros(len(q))
            uv = np.stack([(xx + 168 + np.clip(k, 0, 1) * 64) / EW, np.full(len(q), (yy + 24) / EH)], 1)
        r = Chunk(**c.__dict__); r.uv = uv; out.append(r)
    return out, im


def sheet(cs, size, M, ao):
    """묶음 하나를 펼치고 그림을 구움 -> (조각들, (밝은 그림, 그늘 그림))"""
    cs = unwrap(cs, size)
    for c in cs: c.fine = fine(c) if c.hi is not None else c; c.hi = None
    return cs, paint([c.fine for c in cs], size, size, M, ao)


def build(P, size, ao=.8):
    """size: {'body': 2048, ...} -> (조각들, {묶음: (밝은 그림, 그늘 그림)})"""
    M = mats.table(); C = split(P); out, img = [], {}
    G = ('body', 'hair', 'cloth'); of = lambda g: [c for c in C if c.group == g]      # 묶음끼리는 상관없으므로 함께, 바뀐 묶음만
    for g, (cs, im) in zip(G, memo.many([(sheet, (of(g), size[g], {k: M[k] for k in sorted({c.mat for c in of(g)})}, ao)) for g in G])): img[g] = im; out += cs
    f = [Chunk(**c.__dict__) for c in C if c.group == 'face']
    for c in f:
        c.uv = c.uv0
    a = np.asarray(Image.open(io.BytesIO(M['skin_face']['png'])).convert('RGB'))
    img['face'] = [a, srgb8(lin(a / 255.) * lin(M['skin_face']['extras']['shade']))]; out += f
    e, im = eyes_sheet([c for c in C if c.group == 'eyes'], M)
    img['eyes'] = [im, im]; out += e
    return out, img


if __name__ == '__main__':
    import pickle, sys, time
    import atlas
    t = time.time()
    P = pickle.load(open(sys.argv[1], 'rb'))
    big = len(sys.argv) > 3 and sys.argv[3] == 'mmd'
    C, I = atlas.build(P, {'body': 2048, 'hair': 4096 if big else 2048, 'cloth': 4096})
    pickle.dump((C, I), open(sys.argv[2], 'wb'))
    for k, (a, b) in I.items():
        Image.fromarray(a).save(f'build/atlas_{k}.png')
    print('점', sum(len(c.v) for c in C), '삼각형', sum(len(c.tri) for c in C), f'{time.time() - t:.0f}초')
