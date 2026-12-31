"""Rust 로 옮긴 느린 계산(src/rust/quick.rs)을 부르는 곳. 처음 쓸 때 build/quick.so 로 컴파일됨 (here.compiled)
검사(checks/)의 뚫림 검사는 일부러 이것을 쓰지 않고 Embree 로 광선을 쏨: 만드는 쪽의 잘못을 같은 코드로 보면 놓치므로"""
import ctypes as C
import multiprocessing

import numpy as np

import here

_lib = None
_D, _I, _N, _P = C.c_double, C.c_int64, C.c_size_t, C.c_void_p


def lib():
    global _lib
    if _lib is None:
        L = C.CDLL(here.compiled('src/rust/quick.rs', 'rustc', '--crate-type', 'cdylib', '--edition', '2021', '-C', 'opt-level=3', '-C', 'target-cpu=native'))
        for n, r, a in (('rays_new', _P, (_P, _N, _P, _N)), ('rays_free', None, (_P,)), ('rays_first', None, (_P, _P, _P, _N, _D, _P)), ('rays_all', _P, (_P, _P, _P, _N, _D, _P)), ('hits_take', None, (_P,) * 4),
                        ('top', _P, (_P, _N, _P, _N, _P, _D, _D, _N, _P, _P)), ('nudge_new', _P, (_N, _P, _N, _P, _I, _P, _P, _P, _D)), ('nudge_free', None, (_P,)), ('nudge_add', None, (_P, _P, _N, _P, _N, _P, _P, _N, _P, _P, _N, _P, _P, _N)), ('nudge_round', _N, (_P, _P, _D, _N, _P)),
                        ('damp', None, (_P, _D, _P)), ('slerp', None, (_P, _P, _D, _P)), ('quats', None, (_P, _N, _P)), ('thin', None, (_P, _N, _N, C.c_int, _D, _P)), ('body_new', _P, (_P, _P, _D, _P, _N, _P, _D, _D, _P, _P)), ('body_free', None, (_P,)), ('clear', None, (_P, _P, _P, _N, _N, _P))):
            f = getattr(L, n); f.restype, f.argtypes = r, a
        _lib = L
    return _lib


def cores():
    """나눠 쓸 스레드 수. 이미 여러 프로세스로 나눈 일(memo.many) 속이면 하나만"""
    return here.JOBS if multiprocessing.parent_process() is None else 1


def f8(x): return np.ascontiguousarray(x, np.float64)
def i8(x): return np.ascontiguousarray(x, np.int64)


def _hits(h, n):
    t, r, i = np.zeros(n.value), np.zeros(n.value, np.int64), np.zeros(n.value, np.int64); lib().hits_take(h, t.ctypes, r.ctypes, i.ctypes); return t, r, i


# ---------------------------------------------------------------- 광선
class Rays:
    def __init__(self, v, f): v, f = f8(v), i8(f); self.h = lib().rays_new(v.ctypes, len(v), f.ctypes, len(f))
    def __del__(self): self.h and lib().rays_free(self.h)

    def first(self, o, d, far=np.inf):
        """광선마다 처음 만나는 삼각형 (없으면 -1). d: 길이 1, far: 이보다 먼 것은 안 봄"""
        o, d = f8(o), f8(d); r = np.zeros(len(o), np.int64); lib().rays_first(self.h, o.ctypes, d.ctypes, len(o), far, r.ctypes); return r

    def all(self, o, d, far):
        """-> 만난 거리, 광선 번호, 삼각형 번호. 광선마다 가까운 것부터"""
        o, d, n = f8(o), f8(d), _N(); return _hits(lib().rays_all(self.h, o.ctypes, d.ctypes, len(o), far, C.byref(n)), n)


def top(v, F, part, lift, deep):
    """slim.top 의 계산 -> 보이는 면들, (거리, 그 면들 가운데 몇째, 파츠)"""
    v, F, part, n, seen = f8(v), i8(F), i8(part), _N(), np.zeros(len(F), np.uint8); h = lib().top(v.ctypes, len(v), F.ctypes, len(F), part.ctypes, lift, deep, cores(), seen.ctypes, C.byref(n)); return np.nonzero(seen)[0], *_hits(h, n)


class Nudge:
    """slim.nudge 의 한 바퀴. fixed, hand, sleeve, finger: 점마다 (참, 거짓)"""

    def __init__(self, F, part, bi, bw, fixed, hand, sleeve, finger, lift):
        F, part, bi, bw = i8(F), i8(part), i8(bi), f8(bw); kind = (fixed * 1 + hand * 2 + sleeve * 4 + finger * 8).astype(np.uint8); assert bi.shape == bw.shape == (len(kind), 4); self.h = lib().nudge_new(len(kind), F.ctypes, len(F), part.ctypes, int(part.max()) + 1, bi.ctypes, bw.ctypes, kind.ctypes, lift)

    def __del__(self): lib().nudge_free(self.h)

    def add(self, a, FA, OA, seen, key, gap, N, M):
        """자세 하나. a: 정밀 모델의 점, seen, key, gap: slim.top 의 결과, N: 기본 자세에서 밀 방향, M: 뼈 행렬 (기본 자세면 None)"""
        a, FA, OA, seen, key, gap, N = f8(a), i8(FA), i8(OA), i8(seen), i8(key), f8(gap), f8(N); M = None if M is None else f8(np.asarray(M)[:, :3]); lib().nudge_add(self.h, a.ctypes, len(a), FA.ctypes, len(FA), OA.ctypes, seen.ctypes, len(seen), key.ctypes, gap.ctypes, len(key), N.ctypes, None if M is None else M.ctypes, 0 if M is None else len(M))

    def round(self, b, margin):
        """-> 비집고 나온 표본의 수, 점마다 옮길 양"""
        b = f8(b); D = np.zeros(len(b)); n = lib().nudge_round(self.h, b.ctypes, margin, cores(), D.ctypes); return n, D


# ---------------------------------------------------------------- 동작
def damp(m, k):
    """회전 m 을 k 배만큼만"""
    m, r = f8(m), np.empty((3, 3)); lib().damp(m.ctypes, k, r.ctypes); return r


def slerp(a, b, k):
    a, b, r = f8(a), f8(b), np.empty((3, 3)); lib().slerp(a.ctypes, b.ctypes, k, r.ctypes); return r


def quats(m):
    """회전 행렬들 [..., 3, 3] -> (x, y, z, w), w >= 0"""
    m = f8(m); r = np.empty((*m.shape[:-2], 4)); lib().quats(m.ctypes, r.size // 4, r.ctypes); return r


def thin(v, tol, ball):
    """앞뒤 열쇠를 잇는 선으로 충분한 것을 덜어 냄 -> 남길 번호. ball: 쿼터니언 (tol 은 도)"""
    v = f8(v); v = v.reshape(len(v), -1); k = np.zeros(len(v), np.uint8); lib().thin(v.ctypes, *v.shape, ball, tol, k.ctypes); return np.nonzero(k)[0].tolist()


CHAIN = ('hips', 'spine', 'chest', 'neck', 'head', *(b + s for s in ('.L', '.R') for b in ('shoulder', 'arm', 'elbow', 'hand', 'middle1')))      # quick.rs 의 UPTO 와 같은 차례


class Body:
    """팔을 비킬 때 보는 몸: 관절 자리, 가운데손가락의 끝, 치마 윤곽(outfit 의 hw_, fd_, bd_), 머리 공, 귀"""

    def __init__(self, P, px, skirt, waist, hem, ball, ear):
        p = f8([P(b) for b in CHAIN]); tip = f8([P('middle3' + s) - P('middle1' + s) for s in ('.L', '.R')]); x = f8(skirt[0].spline.x); c = f8([f.spline.c[:, :, 0].T for f in skirt]); assert all((f.spline.x == x).all() for f in skirt); ball, ear = f8(ball), f8(ear); self.h = lib().body_new(p.ctypes, tip.ctypes, px, x.ctypes, len(x), c.ctypes, waist, hem, ball.ctypes, ear.ctypes)

    def __del__(self): lib().body_free(self.h)

    def clear(self, R, shift):
        """R: [장면, CHAIN, 3, 3], shift: [장면, 3] (단위) -> 양쪽 팔을 돌릴 양 [장면, 2, 3]"""
        R, shift = f8(R), f8(shift); out = np.zeros((len(R), 2, 3)); lib().clear(self.h, R.ctypes, shift.ctypes, len(R), cores(), out.ctypes); return out
