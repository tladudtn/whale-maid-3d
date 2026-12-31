// 파이썬에서 느린 계산만 옮긴 것. src/quick.py 가 부름. 바깥 꾸러미를 쓰지 않아 rustc 만 있으면 됨 (here.rust)
//   광선    Rays: 삼각형을 상자 나무(BVH)에 담고 광선을 쏨. 끝(tmax)을 정해 두면 그 안만 찾음
//   밀기    Nudge: slim.nudge 의 한 바퀴. 자세마다 지은 나무를 다음 바퀴에 크기만 고쳐 다시 씀
//   동작    회전 계산, 팔이 옷을 비키는 계산(retarget.clear), 열쇠 덜어 내기(motion.thin)
// 여러 코어로 나눠도 답이 같게, 나눈 몫의 결과는 늘 차례대로 모음
#![allow(clippy::missing_safety_doc, clippy::too_many_arguments)]
use std::slice::{from_raw_parts as sl, from_raw_parts_mut as slm};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::sync::Mutex;

type V = [f64; 3];
type M = [f64; 9]; // 줄마다 셋
fn add(a: V, b: V) -> V { [a[0] + b[0], a[1] + b[1], a[2] + b[2]] }
fn sub(a: V, b: V) -> V { [a[0] - b[0], a[1] - b[1], a[2] - b[2]] }
fn mul(a: V, k: f64) -> V { [a[0] * k, a[1] * k, a[2] * k] }
fn dot(a: V, b: V) -> f64 { a[0] * b[0] + a[1] * b[1] + a[2] * b[2] }
fn cross(a: V, b: V) -> V { [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]] }
fn len(a: V) -> f64 { dot(a, a).sqrt() }
fn unit(a: V) -> V { mul(a, 1.0 / len(a).max(1e-12)) }
fn at(p: &[f64], i: usize) -> V { [p[i * 3], p[i * 3 + 1], p[i * 3 + 2]] }

/// 0..n 을 th 개의 줄기로 나눠 계산. 결과는 차례대로
fn share<T: Send, F: Fn(usize) -> T + Sync>(n: usize, th: usize, f: F) -> Vec<T> {
    if th < 2 || n < 2 { return (0..n).map(f).collect(); }
    let next = AtomicUsize::new(0); let out: Mutex<Vec<(usize, T)>> = Mutex::new(Vec::with_capacity(n));
    std::thread::scope(|s| for _ in 0..th.min(n) { s.spawn(|| loop {
        let i = next.fetch_add(1, Relaxed); if i >= n { break }
        let r = f(i); out.lock().unwrap().push((i, r));
    }); });
    let mut o = out.into_inner().unwrap(); o.sort_by_key(|x| x.0); o.into_iter().map(|x| x.1).collect()
}

// ---------------------------------------------------------------- 광선
const BIG: f32 = f32::INFINITY;
const PAD: f32 = 2e-6; // 상자를 이만큼 넉넉히: 상자는 f32 로 빠르게, 삼각형은 f64 로 정확히 봄 (모델의 크기는 10 안쪽)
const NONE: u32 = u32::MAX;
#[derive(Clone, Copy)]
struct Bx { lo: [f32; 3], hi: [f32; 3] }
const VOID: Bx = Bx { lo: [BIG; 3], hi: [-BIG; 3] };
impl Bx {
    fn of(p: &[V; 3]) -> Bx { let mut b = VOID; for k in 0..3 { b.lo[k] = p[0][k].min(p[1][k]).min(p[2][k]) as f32 - PAD; b.hi[k] = p[0][k].max(p[1][k]).max(p[2][k]) as f32 + PAD; } b }
    fn join(&mut self, o: &Bx) { for k in 0..3 { self.lo[k] = self.lo[k].min(o.lo[k]); self.hi[k] = self.hi[k].max(o.hi[k]); } }
    fn area(&self) -> f32 { let d = [self.hi[0] - self.lo[0], self.hi[1] - self.lo[1], self.hi[2] - self.lo[2]]; if d[0] < 0.0 { 0.0 } else { d[0] * d[1] + d[1] * d[2] + d[2] * d[0] } }
}
/// 네 갈래. kid: n 이 0 이면 다음 마디(없으면 NONE), 아니면 거기서부터 삼각형 n 개. 갈래의 번호는 늘 저보다 뒤
#[derive(Clone, Copy)]
#[repr(align(16))]
struct Node { lo: [[f32; 4]; 3], hi: [[f32; 4]; 3], kid: [u32; 4], n: [u32; 4] }
impl Node {
    fn set(&mut self, i: usize, b: &Bx) { for k in 0..3 { self.lo[k][i] = b.lo[k]; self.hi[k][i] = b.hi[k]; } }
    fn all(&self) -> Bx { let mut b = VOID; for i in 0..4 { for k in 0..3 { b.lo[k] = b.lo[k].min(self.lo[k][i]); b.hi[k] = b.hi[k].max(self.hi[k][i]); } } b }
}
struct Beam { o: [f32; 3], inv: [f32; 3] }
impl Beam {
    fn new(o: V, d: V) -> Beam { Beam { o: o.map(|x| x as f32), inv: d.map(|x| if x.abs() < 1e-30 { 1e30 } else { (1.0 / x) as f32 }) } }
    /// 네 갈래의 상자 가운데 0 ~ tmax 에서 지나는 것
    #[inline(always)]
    fn meets(&self, q: &Node, tmax: f32) -> [bool; 4] {
        let (mut a, mut b) = ([0f32; 4], [tmax; 4]);
        for k in 0..3 { for i in 0..4 { let x = (q.lo[k][i] - self.o[k]) * self.inv[k]; let y = (q.hi[k][i] - self.o[k]) * self.inv[k]; let (l, h) = if x < y { (x, y) } else { (y, x) }; a[i] = if l > a[i] { l } else { a[i] }; b[i] = if h < b[i] { h } else { b[i] }; } }
        let mut r = [false; 4]; for i in 0..4 { r[i] = a[i] <= b[i] * 1.000001; } r
    }
}
fn corner(v: &[f64], f: &[i64], i: usize) -> [V; 3] { [at(v, f[i * 3] as usize), at(v, f[i * 3 + 1] as usize), at(v, f[i * 3 + 2] as usize)] }

pub struct Rays { nodes: Vec<Node>, stir: Vec<Node>, id: Vec<u32>, tri: Vec<[V; 3]> } // tri: 세 점. stir: 지난번에 크기를 고칠 때 옮겨진 삼각형만 담은 상자 (옮기기 전과 뒤)
impl Rays {
    fn new(v: &[f64], f: &[i64]) -> Rays {
        let n = f.len() / 3; let bx: Vec<(Bx, [f32; 3])> = (0..n).map(|i| { let b = Bx::of(&corner(v, f, i)); (b, [0, 1, 2].map(|k| (b.lo[k] + b.hi[k]) * 0.5)) }).collect();
        let mut r = Rays { nodes: vec![], stir: vec![], id: (0..n as u32).collect(), tri: vec![] };
        if n > 0 { r.split(&bx, 0, n); }
        r.tri = r.id.iter().map(|&i| corner(v, f, i as usize)).collect(); r.size(); r
    }
    /// a..b 를 둘로 가름 (겉넓이가 가장 작아지는 자리에서)
    fn cut(&mut self, bx: &[(Bx, [f32; 3])], a: usize, b: usize) -> usize {
        let (mut lo, mut hi) = ([BIG; 3], [-BIG; 3]); for &i in &self.id[a..b] { let c = bx[i as usize].1; for k in 0..3 { lo[k] = lo[k].min(c[k]); hi[k] = hi[k].max(c[k]); } }
        const B: usize = 16; let slot = |c: f32, k: usize| (((c - lo[k]) / (hi[k] - lo[k]) * B as f32) as usize).min(B - 1); let mut best = (BIG, 0, 0);
        for k in 0..3 {
            if hi[k] - lo[k] <= 0.0 { continue }
            let mut bin = [(VOID, 0u32); B]; for &i in &self.id[a..b] { let q = &bx[i as usize]; let j = slot(q.1[k], k); bin[j].0.join(&q.0); bin[j].1 += 1; }
            let mut right = [BIG; B]; let (mut s, mut c) = (VOID, 0); for j in (1..B).rev() { s.join(&bin[j].0); c += bin[j].1; if c > 0 { right[j] = s.area() * c as f32; } }
            let (mut s, mut c) = (VOID, 0); for j in 0..B - 1 { s.join(&bin[j].0); c += bin[j].1; if c > 0 { let w = s.area() * c as f32 + right[j + 1]; if w < best.0 { best = (w, k, j); } } }
        }
        if best.0 == BIG { return (a + b) / 2; }
        let (x, y): (Vec<u32>, Vec<u32>) = self.id[a..b].iter().partition(|&&i| slot(bx[i as usize].1[best.1], best.1) <= best.2); let m = a + x.len(); self.id[a..m].copy_from_slice(&x); self.id[m..b].copy_from_slice(&y); m
    }
    fn split(&mut self, bx: &[(Bx, [f32; 3])], a: usize, b: usize) {
        let mut part = vec![(a, b)];
        while part.len() < 4 { let Some(k) = (0..part.len()).filter(|&k| part[k].1 - part[k].0 > 3).max_by_key(|&k| part[k].1 - part[k].0) else { break }; let (x, y) = part[k]; let m = self.cut(bx, x, y); part[k] = (x, m); part.push((m, y)); }
        let me = self.nodes.len(); self.nodes.push(Node { lo: [[BIG; 4]; 3], hi: [[-BIG; 4]; 3], kid: [NONE; 4], n: [0; 4] });
        for (k, (x, y)) in part.into_iter().enumerate() { if y - x <= 3 { self.nodes[me].kid[k] = x as u32; self.nodes[me].n[k] = (y - x) as u32; } else { self.nodes[me].kid[k] = self.nodes.len() as u32; self.split(bx, x, y); } }
    }
    fn size(&mut self) {
        for j in (0..self.nodes.len()).rev() { for i in 0..4 { let (k, n) = (self.nodes[j].kid[i], self.nodes[j].n[i]); if k == NONE { continue } let mut b = VOID; if n > 0 { for t in &self.tri[k as usize..(k + n) as usize] { b.join(&Bx::of(t)); } } else { b = self.nodes[k as usize].all(); } self.nodes[j].set(i, &b); } }
    }
    /// 점이 조금 옮겨진 뒤: 나무의 갈래는 그대로 두고 상자의 크기만 다시. 옮겨진 삼각형은 stir 에 적어 둠
    fn fit(&mut self, v: &[f64], f: &[i64]) {
        let was = std::mem::take(&mut self.tri); self.tri = self.id.iter().map(|&i| corner(v, f, i as usize)).collect(); self.size(); self.stir.clone_from(&self.nodes);
        for j in (0..self.stir.len()).rev() { for i in 0..4 { let (k, n) = (self.stir[j].kid[i], self.stir[j].n[i]); if k == NONE { continue } let mut b = VOID; if n > 0 { for t in k as usize..(k + n) as usize { if was[t] != self.tri[t] { b.join(&Bx::of(&was[t])); b.join(&Bx::of(&self.tri[t])); } } } else { b = self.stir[k as usize].all(); } self.stir[j].set(i, &b); } }
    }
    /// 이 광선이 옮겨진 삼각형의 상자를 지나는지. 아니면 만나는 것이 지난번과 같음
    fn stirred(&self, o: V, d: V, tmax: f64) -> bool {
        let r = Beam::new(o, d); let mut st = [0u32; 128]; let mut n = 1; if self.stir.is_empty() { return true; }
        while n > 0 { n -= 1; let q = &self.stir[st[n] as usize]; let m = r.meets(q, tmax as f32); for i in 0..4 { if m[i] && q.kid[i] != NONE { if q.n[i] > 0 { return true; } st[n] = q.kid[i]; n += 1; } } }
        false
    }
    /// 0 이상 tmax 이하에서 만나는 삼각형마다 f(거리, 번호) -> 새 tmax. 두 면이 맞닿은 변은 둘 다 만난 것으로 침
    #[inline(always)]
    fn walk<F: FnMut(f64, usize) -> f64>(&self, o: V, d: V, mut tmax: f64, mut f: F) {
        if self.nodes.is_empty() { return; }
        let r = Beam::new(o, d); let mut st = [0u32; 128]; let mut n = 1;
        while n > 0 {
            n -= 1; let q = &self.nodes[st[n] as usize]; let m = r.meets(q, tmax as f32);
            for c in 0..4 {
                if !m[c] || q.kid[c] == NONE { continue }
                if q.n[c] == 0 { st[n] = q.kid[c]; n += 1; continue }
                for t in q.kid[c] as usize..(q.kid[c] + q.n[c]) as usize {
                    let [p, a, b] = self.tri[t]; let (e1, e2) = (sub(a, p), sub(b, p)); let h = cross(d, e2); let det = dot(e1, h); if det.abs() < 1e-18 { continue }
                    let i = 1.0 / det; let s = sub(o, p); let u = dot(s, h) * i; if !(-1e-10..=1.0 + 1e-10).contains(&u) { continue }
                    let g = cross(s, e1); let v = dot(d, g) * i; if v < -1e-10 || u + v > 1.0 + 1e-10 { continue }
                    let r = dot(e2, g) * i; if r >= 0.0 && r <= tmax { tmax = f(r, self.id[t] as usize); if tmax < 0.0 { return; } }
                }
            }
        }
    }
    fn first(&self, o: V, d: V, tmax: f64) -> (f64, i64) {
        let mut b = (f64::INFINITY, -1i64); self.walk(o, d, tmax, |t, i| { if t < b.0 || t == b.0 && (i as i64) < b.1 { b = (t, i as i64); } b.0 }); b
    }
    /// 만나는 삼각형 모두, 가까운 것부터
    fn every(&self, o: V, d: V, tmax: f64, out: &mut Vec<(f64, usize)>) { out.clear(); self.walk(o, d, tmax, |t, i| { out.push((t, i)); tmax }); out.sort_by(|a, b| a.partial_cmp(b).unwrap()); }
}

#[no_mangle] pub unsafe extern "C" fn rays_new(v: *const f64, nv: usize, f: *const i64, nf: usize) -> *mut Rays { Box::into_raw(Box::new(Rays::new(sl(v, nv * 3), sl(f, nf * 3)))) }
#[no_mangle] pub unsafe extern "C" fn rays_free(r: *mut Rays) { drop(Box::from_raw(r)) }
#[no_mangle] pub unsafe extern "C" fn rays_first(r: *const Rays, o: *const f64, d: *const f64, n: usize, tmax: f64, id: *mut i64) {
    let (o, d, id) = (sl(o, n * 3), sl(d, n * 3), slm(id, n)); for i in 0..n { id[i] = (*r).first(at(o, i), at(d, i), tmax).1; }
}
type Hits = Vec<(f64, usize, usize)>; // 거리, 광선, 삼각형
#[no_mangle] pub unsafe extern "C" fn rays_all(r: *const Rays, o: *const f64, d: *const f64, n: usize, tmax: f64, count: *mut usize) -> *mut Hits {
    let (o, d) = (sl(o, n * 3), sl(d, n * 3)); let (mut h, mut q): (Hits, _) = (vec![], vec![]);
    for i in 0..n { (*r).every(at(o, i), at(d, i), tmax, &mut q); h.extend(q.iter().map(|&(t, j)| (t, i, j))); }
    *count = h.len(); Box::into_raw(Box::new(h))
}
/// 담아 둔 것을 옮겨 적고 버림
#[no_mangle] pub unsafe extern "C" fn hits_take(h: *mut Hits, t: *mut f64, ray: *mut i64, tri: *mut i64) {
    let h = Box::from_raw(h); let n = h.len(); let (t, ray, tri) = (slm(t, n), slm(ray, n), slm(tri, n)); for (i, x) in h.iter().enumerate() { t[i] = x.0; ray[i] = x.1 as i64; tri[i] = x.2 as i64; }
}

fn middle(v: &[f64], f: &[i64], i: usize) -> (V, V, f64) {
    let (a, b, c) = (at(v, f[i * 3] as usize), at(v, f[i * 3 + 1] as usize), at(v, f[i * 3 + 2] as usize)); let n = cross(sub(b, a), sub(c, a)); let l = len(n); (mul(add(add(a, b), c), 1.0 / 3.0), mul(n, 1.0 / l.max(1e-12)), l)
}

/// slim.top: 맨 위에 보이는 면(seen 에 1)과, 그 바로 밑 deep 안의 다른 면까지의 거리. 돌려주는 것의 '광선' 은 보이는 면들 가운데 몇째인지, '삼각형' 은 파츠 번호
#[no_mangle] pub unsafe extern "C" fn top(v: *const f64, nv: usize, f: *const i64, nf: usize, part: *const i64, lift: f64, deep: f64, th: usize, seen: *mut u8, count: *mut usize) -> *mut Hits {
    let (v, f, part, seen) = (sl(v, nv * 3), sl(f, nf * 3), sl(part, nf), slm(seen, nf)); let r = Rays::new(v, f); const C: usize = 4096;
    let got = share(nf.div_ceil(C), th, |c| {
        let mut out = vec![]; let mut q = vec![];
        for i in c * C..((c + 1) * C).min(nf) {
            let (p, n, l) = middle(v, f, i); if l <= 1e-9 { continue }
            let mut open = true; r.walk(add(p, mul(n, 2e-4)), n, f64::INFINITY, |_, _| { open = false; -1.0 }); if !open { continue }
            let d = mul(n, -1.0); let (t, _) = r.first(add(p, mul(n, lift)), d, lift * 2.0); if t < lift - 1e-7 { continue }      // 저보다 위에 다른 면이 없을 때만
            r.every(sub(p, mul(n, 1e-4)), d, deep, &mut q); let mut near: Vec<(i64, f64)> = vec![];
            for &(t, j) in &q { if t < deep { match near.iter_mut().find(|x| x.0 == part[j]) { Some(_) => {} None => near.push((part[j], t)) } } }
            near.sort_by_key(|x| x.0); out.push((i, near));
        }
        out
    });
    let mut h: Hits = vec![]; let mut k = 0; for (i, near) in got.into_iter().flatten() { seen[i] = 1; h.extend(near.into_iter().map(|(p, t)| (t, k, p as usize))); k += 1; }
    *count = h.len(); Box::into_raw(Box::new(h))
}

// ---------------------------------------------------------------- 밀기
struct Look { own: Vec<i64>, o: Vec<V>, d: Vec<V>, key: Vec<i64>, gap: Vec<f64>, n: Vec<V>, bones: Option<Vec<f64>>, tree: Option<Rays>, last: Vec<Option<[Push; 2]>> }      // last: 지난 바퀴의 답
pub struct Nudge { f: Vec<i64>, part: Vec<i64>, parts: i64, bi: Vec<i64>, bw: Vec<f64>, kind: Vec<u8>, lift: f64, looks: Vec<Look> }
const FIX: u8 = 1; const HAND: u8 = 2; const SLEEVE: u8 = 4; const FINGER: u8 = 8;

/// 뼈를 따라 옮긴 점(w = 1) 또는 방향(w = 0). m: 뼈마다 3x4
fn skin(p: &[f64], bi: &[i64], bw: &[f64], m: &[f64], w: f64) -> Vec<f64> {
    let mut out = vec![0.0; p.len()];
    for i in 0..p.len() / 3 { let x = at(p, i); for k in 0..4 { let b = bw[i * 4 + k]; if b == 0.0 { continue } let q = &m[bi[i * 4 + k] as usize * 12..][..12]; for r in 0..3 { out[i * 3 + r] += b * (q[r * 4] * x[0] + q[r * 4 + 1] * x[1] + q[r * 4 + 2] * x[2] + q[r * 4 + 3] * w); } } }
    out
}

#[no_mangle] pub unsafe extern "C" fn nudge_new(nb: usize, f: *const i64, nf: usize, part: *const i64, parts: i64, bi: *const i64, bw: *const f64, kind: *const u8, lift: f64) -> *mut Nudge {
    Box::into_raw(Box::new(Nudge { f: sl(f, nf * 3).to_vec(), part: sl(part, nf).to_vec(), parts, bi: sl(bi, nb * 4).to_vec(), bw: sl(bw, nb * 4).to_vec(), kind: sl(kind, nb).to_vec(), lift, looks: vec![] }))
}
#[no_mangle] pub unsafe extern "C" fn nudge_free(s: *mut Nudge) { drop(Box::from_raw(s)) }
/// 자세 하나를 더함. a, fa, pa: 정밀 모델의 그 자세의 점, 면, 면의 파츠. i: 보이는 면들. key, gap: top 이 준 것. n: 줄인 모델의 (기본 자세) 밀 방향. m: 뼈마다 3x4, 기본 자세면 없음
#[no_mangle] pub unsafe extern "C" fn nudge_add(s: *mut Nudge, a: *const f64, na: usize, fa: *const i64, nfa: usize, pa: *const i64, i: *const i64, ni: usize, key: *const i64, gap: *const f64, nk: usize, n: *const f64, m: *const f64, nm: usize) {
    let s = &mut *s; let (a, fa, pa) = (sl(a, na * 3), sl(fa, nfa * 3), sl(pa, nfa)); let n = sl(n, s.kind.len() * 3); let mut l = Look { own: vec![], o: vec![], d: vec![], key: sl(key, nk).to_vec(), gap: sl(gap, nk).to_vec(), n: vec![], bones: None, tree: None, last: vec![] };
    for &j in sl(i, ni) { let (p, q, _) = middle(a, fa, j as usize); l.own.push(pa[j as usize]); l.o.push(add(p, mul(q, s.lift))); l.d.push(mul(q, -1.0)); }
    if m.is_null() { l.n = (0..n.len() / 3).map(|i| at(n, i)).collect(); } else { let m = sl(m, nm * 12); let q = skin(n, &s.bi, &s.bw, m, 0.0); l.n = (0..q.len() / 3).map(|i| unit(at(&q, i))).collect(); l.bones = Some(m.to_vec()); }
    s.looks.push(l);
}

type Push = ([usize; 3], V);
/// 자세 하나에서 비집고 나온 표본의 수와, 옮길 양 (위에 있어야 할 면, 비집고 나온 면)
fn poke(l: &mut Look, s: (&[i64], &[i64], i64, &[i64], &[f64], &[u8], f64), b: &[f64], margin: f64) -> (usize, [Vec<Push>; 2]) {
    let (f, part, parts, bi, bw, kind, lift) = s; let moved; let v = match &l.bones { None => b, Some(m) => { moved = skin(b, bi, bw, m, 1.0); &moved } };
    match &mut l.tree { Some(t) => t.fit(v, f), None => l.tree = Some(Rays::new(v, f)) }
    let tree = l.tree.as_ref().unwrap(); let fresh = l.last.is_empty(); if fresh { l.last = vec![None; l.o.len()]; } let mut out = [vec![], vec![]]; let mut q = vec![]; let mut n = 0; let far = lift * 2.0; let tri = |j: usize| [f[j * 3] as usize, f[j * 3 + 1] as usize, f[j * 3 + 2] as usize];
    for c in 0..l.o.len() {
        let (o, d, own) = (l.o[c], l.d[c], l.own[c]); if !fresh && !tree.stirred(o, d, far) { if let Some([a, b]) = l.last[c] { n += 1; out[0].push(a); out[1].push(b); } continue }
        l.last[c] = None; let back = |j: usize| { let t = tri(j); let a = at(v, t[0]); dot(cross(sub(at(v, t[1]), a), sub(at(v, t[2]), a)), d) < 0.0 && part[j] == own };
        let h = tree.first(o, d, far); if h.1 < 0 || back(h.1 as usize) { continue }      // 제 겉면이 맨 위면 괜찮음
        tree.every(o, d, far, &mut q); let Some(&(sm, fm)) = q.iter().find(|x| x.0 < far && back(x.1)) else { continue }; let (sh, fh) = q[0];
        if sm - sh <= 1.5e-4 { continue }
        let Ok(k) = l.key.binary_search(&(c as i64 * parts + part[fh])) else { continue }; let g = l.gap[k]; if g <= 0.003 || g >= 0.06 { continue }      // 원래 바로 밑에 있던 면이 올라온 것만
        let (a, z) = (kind[tri(fm)[0]], kind[tri(fh)[0]]); if a & HAND > 0 && z & SLEEVE == 0 || z & HAND > 0 && a & SLEEVE == 0 { continue }
        n += 1; let mut both = [([0; 3], [0.0; 3]); 2];
        for (w, j, u, t, sg) in [(0, fm, fh, sm, 1.0), (1, fh, fm, sh, -1.0)] {
            let i = tri(j); let still = |j: usize| kind[tri(j)[0]] & (FIX | FINGER) > 0; let amt = if still(j) { 0.0 } else { (sm - sh + margin) * if still(u) { 1.0 } else { 0.5 } };
            let (p, a) = (add(o, mul(d, t)), at(v, i[0])); let (x, y, z) = (sub(at(v, i[1]), a), sub(at(v, i[2]), a), sub(p, a)); let (xx, xy, yy, zx, zy) = (dot(x, x), dot(x, y), dot(y, y), dot(z, x), dot(z, y)); let e = (xx * yy - xy * xy).max(1e-20); let (g, h) = ((yy * zx - xy * zy) / e, (xx * zy - xy * zx) / e);
            let mut bc = [1.0 - g - h, g, h].map(|x| x.clamp(0.0, 1.0)); let al = i.map(|k| -dot(l.n[k], d)); let mut den = 0.0; for k in 0..3 { if al[k].abs() <= 0.25 { bc[k] = 0.0; } den += bc[k] * bc[k] * al[k].abs(); }
            let mut mv = [0.0; 3]; if den > 1e-6 { for k in 0..3 { mv[k] = (bc[k] / den * amt * sg * al[k].signum()).clamp(-0.012, 0.012); } }
            both[w] = (i, mv); out[w].push((i, mv));
        }
        l.last[c] = Some(both);
    }
    (n, out)
}

/// 한 바퀴: 모든 자세에서 점마다 옮길 양(big 에 가장 큰 것). -> 비집고 나온 표본의 수
#[no_mangle] pub unsafe extern "C" fn nudge_round(s: *mut Nudge, b: *const f64, margin: f64, th: usize, big: *mut f64) -> usize {
    let s = &mut *s; let nb = s.kind.len(); let (b, big) = (sl(b, nb * 3), slm(big, nb)); let me = (&s.f[..], &s.part[..], s.parts, &s.bi[..], &s.bw[..], &s.kind[..], s.lift); let looks: Vec<Mutex<&mut Look>> = s.looks.iter_mut().map(Mutex::new).collect();
    let got = share(looks.len(), th, |z| poke(&mut looks[z].lock().unwrap(), me, b, margin)); let mut n = 0;
    for (c, out) in got { n += c; for o in out {      // 자세의 차례대로. 한 묶음 안에서는 묶음 앞의 값과 견주고, 같은 점이 여러 번 나오면 뒤의 것
        let on: Vec<[bool; 3]> = o.iter().map(|(i, m)| [0, 1, 2].map(|k| m[k].abs() > big[i[k]].abs())).collect(); for k in 0..3 { for ((i, m), y) in o.iter().zip(&on) { if y[k] { big[i[k]] = m[k]; } } }
    } }
    n
}

// ---------------------------------------------------------------- 동작
const I: M = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0];
fn mm(a: &M, b: &M) -> M { let mut r = [0.0; 9]; for i in 0..3 { for j in 0..3 { r[i * 3 + j] = a[i * 3] * b[j] + a[i * 3 + 1] * b[3 + j] + a[i * 3 + 2] * b[6 + j]; } } r }
fn tr(a: &M) -> M { [a[0], a[3], a[6], a[1], a[4], a[7], a[2], a[5], a[8]] }
fn mv(a: &M, x: V) -> V { [a[0] * x[0] + a[1] * x[1] + a[2] * x[2], a[3] * x[0] + a[4] * x[1] + a[5] * x[2], a[6] * x[0] + a[7] * x[1] + a[8] * x[2]] }
/// 회전 행렬 -> (x, y, z, w). 가장 큰 값을 기준으로 셈
fn quat(m: &M) -> [f64; 4] {
    let t = m[0] + m[4] + m[8]; let c = [m[0], m[4], m[8], t]; let mut k = 0; for i in 1..4 { if c[i] > c[k] { k = i; } }
    let mut q = [0.0; 4];
    if k < 3 { let (i, j) = (k, (k + 1) % 3); let l = (j + 1) % 3; q[i] = 1.0 - t + 2.0 * m[i * 4]; q[j] = m[j * 3 + i] + m[i * 3 + j]; q[l] = m[l * 3 + i] + m[i * 3 + l]; q[3] = m[l * 3 + j] - m[j * 3 + l]; }
    else { q = [m[7] - m[5], m[2] - m[6], m[3] - m[1], 1.0 + t]; }
    let n = (q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]).sqrt(); q.map(|x| x / n)
}
/// 회전축 x 각도 (0 ~ 180도)
fn vec(m: &M) -> V {
    let mut q = quat(m); if q[3] < 0.0 { q = q.map(|x| -x); }
    let s = (q[0] * q[0] + q[1] * q[1] + q[2] * q[2]).sqrt(); let a = 2.0 * s.atan2(q[3]); let k = if a <= 1e-3 { 2.0 + a * a / 12.0 + 7.0 * a.powi(4) / 2880.0 } else { a / (a / 2.0).sin() }; [q[0] * k, q[1] * k, q[2] * k]
}
fn turn(r: V) -> M {
    let a = len(r); let k = if a <= 1e-3 { 0.5 - a * a / 48.0 + a.powi(4) / 3840.0 } else { (a / 2.0).sin() / a }; let (x, y, z, w) = (r[0] * k, r[1] * k, r[2] * k, (a / 2.0).cos());
    [x * x - y * y - z * z + w * w, 2.0 * (x * y - z * w), 2.0 * (x * z + y * w), 2.0 * (x * y + z * w), -x * x + y * y - z * z + w * w, 2.0 * (y * z - x * w), 2.0 * (x * z - y * w), 2.0 * (y * z + x * w), -x * x - y * y + z * z + w * w]
}
unsafe fn m9(p: *const f64) -> M { sl(p, 9).try_into().unwrap() }
#[no_mangle] pub unsafe extern "C" fn damp(m: *const f64, k: f64, out: *mut f64) { slm(out, 9).copy_from_slice(&turn(mul(vec(&m9(m)), k))) }
#[no_mangle] pub unsafe extern "C" fn slerp(a: *const f64, b: *const f64, k: f64, out: *mut f64) { let a = m9(a); slm(out, 9).copy_from_slice(&mm(&a, &turn(mul(vec(&mm(&tr(&a), &m9(b))), k)))) }
/// 회전 행렬 n 개 -> 쿼터니언, w 는 0 이상
#[no_mangle] pub unsafe extern "C" fn quats(m: *const f64, n: usize, out: *mut f64) { let o = slm(out, n * 4); for i in 0..n { let mut q = quat(&m9(m.add(i * 9))); if q[3] < 0.0 { q = q.map(|x| -x); } o[i * 4..i * 4 + 4].copy_from_slice(&q); } }

/// 양 끝 사이의 직선(또는 구면 직선)으로 충분한 열쇠를 덜어 냄. v [n, w], ball: 쿼터니언이면 1 (어긋난 양은 도). keep 에 1
#[no_mangle] pub unsafe extern "C" fn thin(v: *const f64, n: usize, w: usize, ball: i32, tol: f64, keep: *mut u8) {
    let (v, keep) = (sl(v, n * w), slm(keep, n)); let row = |i: usize| &v[i * w..(i + 1) * w]; keep[0] = 1; keep[n - 1] = 1; let mut st = vec![(0, n - 1)];
    while let Some((a, b)) = st.pop() {
        if b - a < 2 { continue }
        let (p, q) = (row(a), row(b)); let mut c = 0.0; for k in 0..w { c += p[k] * q[k]; } let s = if ball != 0 && c < 0.0 { -1.0 } else { 1.0 }; let c = (c * s).min(1.0); let t = c.acos(); let line = ball == 0 || t < 1e-4; let mut best = (-1.0, 0);
        for i in a + 1..b {
            let u = (i - a) as f64 / (b - a) as f64; let (x, y) = if line { (1.0 - u, u * s) } else { ((t * (1.0 - u)).sin() / t.sin(), (t * u).sin() / t.sin() * s) }; let r = row(i); let (mut e, mut l, mut g) = (0.0, 0.0, 0.0);
            for k in 0..w { let z = p[k] * x + q[k] * y; e += (z - r[k]) * (z - r[k]); l += z * z; g += z * r[k]; }
            let e = if ball != 0 { (2.0 * (g / l.sqrt()).abs().min(1.0).acos()).to_degrees() } else { e.sqrt() }; if e > best.0 { best = (e, i); }
        }
        if best.0 > tol { keep[best.1] = 1; st.push((a, best.1)); st.push((best.1, b)); }
    }
}

/// 팔을 비키는 데 필요한 뼈: 골반 허리 가슴 목 머리, 그리고 양쪽의 어깨 위팔 팔꿈치 손 가운데손가락
const UPTO: [usize; 15] = [99, 0, 1, 2, 3, 2, 5, 6, 7, 8, 2, 10, 11, 12, 13];
pub struct Body { p: [V; 15], tip: [V; 2], px: f64, knots: Vec<f64>, cf: [Vec<f64>; 3], waist: f64, hem: f64, ball: V, ear: [[V; 2]; 2] }
impl Body {
    /// 치마의 반폭, 앞뒤 두께 (outfit.hw_, fd_, bd_ 의 마디마다의 3차식)
    fn cut(&self, which: usize, t: f64) -> f64 { let n = self.knots.len() - 1; let i = self.knots[1..n].iter().take_while(|&&k| t >= k).count(); let s = t - self.knots[i]; let c = &self.cf[which][i * 4..i * 4 + 4]; c[3] + c[2] * s + c[1] * s * s + c[0] * (s * s * s) }
    fn fk(&self, r: &[M; 15], shift: V) -> ([M; 15], [V; 15]) {
        let (mut g, mut x) = ([I; 15], [[0.0; 3]; 15]);
        for b in 0..15 { if b == 0 { g[0] = r[0]; x[0] = add(self.p[0], shift); } else { let q = UPTO[b]; g[b] = mm(&g[q], &r[b]); x[b] = add(x[q], mv(&g[q], sub(self.p[b], self.p[q]))); } }
        (g, x)
    }
    /// 한쪽 팔·손의 점들이 치마, 몸통, 머리, 귀 안에 든 깊이가 가장 큰 곳 -> (깊이, 점, 밀 방향)
    fn hit(&self, g: &[M; 15], x: &[V; 15], side: usize) -> Option<(f64, V, V)> {
        let (sg, a0, px) = (1.0 - 2.0 * side as f64, 5 + side * 5, self.px); let (e, h, hd) = (x[a0 + 2], x[a0 + 3], x[a0 + 4]); let tip = add(hd, mv(&g[a0 + 4], self.tip[side])); let mut best: Option<(f64, V, V)> = None; let mix = |u: f64| add(mul(e, 1.0 - u), mul(h, u));
        let loc = |b: usize, p: V| add(mv(&tr(&g[b]), sub(p, x[b])), self.p[b]); let mut put = |d: f64, p: V, n: V| if d > best.map_or(0.0, |b| b.0) { best = Some((d, p, n)); };
        for (p, r) in [(mix(0.0), 25.0), (mix(0.35), 27.0), (mix(0.7), 27.0), (mix(1.0), 25.0), (hd, 19.0), (tip, 15.0)] {
            let oval = |q: V, z: f64, a: f64, b: f64| { let e = (q[0] / a).hypot(q[2] / b); if e >= 1.0 { return None } let n = unit([q[0] / (a * a) + sg * 1e-6, 0.0, z / (b * b)]); Some(((1.0 - e) / (n[0] / a).hypot(n[2] / b).max(1e-9), n)) };
            let q = loc(0, p); let y = (945.0 - q[1] / px).clamp(0.0, 945.0); let t = (y - self.waist) / (self.hem - self.waist);
            if t > -0.15 && t < 1.12 { let c = t.clamp(0.0, 1.0); if let Some((d, n)) = oval(q, q[2], (self.cut(0, c) + r + 9.0) * px, (self.cut(if q[2] > 0.0 { 1 } else { 2 }, c) + r + 11.0) * px) { put(d, p, mv(&g[0], n)); } }
            let q = loc(2, p); let y = 945.0 - q[1] / px;
            if y > 372.0 && y < 510.0 { if let Some((d, n)) = oval(q, q[2].max(0.02), (70.0 + r * 0.8) * px, (58.0 + r * 0.8) * px) { put(d, p, mv(&g[2], n)); } }
            let q = loc(4, p); let v = sub(q, self.ball); let v = [v[0], v[1] / 1.04, v[2] / 0.95]; put((119.0 + r) * px - len(v), p, mv(&g[4], unit(v)));
            let [c0, c1] = self.ear[side]; let c = sub(c1, c0); let u = (dot(sub(q, c0), c) / dot(c, c)).clamp(0.0, 1.0); let v = sub(sub(q, c0), mul(c, u)); put((20.0 + r) * px - len(v), p, mv(&g[4], unit(add(v, [0.0, 0.0, 0.02]))));
        }
        best
    }
}
#[no_mangle] pub unsafe extern "C" fn body_new(p: *const f64, tip: *const f64, px: f64, knots: *const f64, nk: usize, cf: *const f64, waist: f64, hem: f64, ball: *const f64, ear: *const f64) -> *mut Body {
    let (p, t, e, c) = (sl(p, 45), sl(tip, 6), sl(ear, 12), sl(cf, 3 * (nk - 1) * 4)); let w = (nk - 1) * 4;
    Box::into_raw(Box::new(Body { p: std::array::from_fn(|i| at(p, i)), tip: [at(t, 0), at(t, 1)], px, knots: sl(knots, nk).to_vec(), cf: std::array::from_fn(|i| c[i * w..(i + 1) * w].to_vec()), waist, hem, ball: at(sl(ball, 3), 0), ear: [[at(e, 0), at(e, 1)], [at(e, 2), at(e, 3)]] }))
}
#[no_mangle] pub unsafe extern "C" fn body_free(b: *mut Body) { drop(Box::from_raw(b)) }
/// 자세 n 개마다 팔이 아무것도 안 뚫을 때까지(많아야 7번) 어깨에서 돌림. r [n, 15, 3, 3] 부모 기준 회전, shift [n, 3] 골반 이동(단위) -> out [n, 2, 3] 돌린 양(회전축 x 각도)
#[no_mangle] pub unsafe extern "C" fn clear(b: *const Body, r: *const f64, shift: *const f64, n: usize, th: usize, out: *mut f64) {
    let (b, r, shift, out) = (&*b, sl(r, n * 135), sl(shift, n * 3), slm(out, n * 6));
    let got = share(n, th, |i| {
        let mut q: [M; 15] = std::array::from_fn(|k| r[(i * 15 + k) * 9..][..9].try_into().unwrap()); let mut v = [[0.0; 3]; 2];
        for _ in 0..7 {
            let (g, x) = b.fk(&q, at(shift, i)); let hit = [b.hit(&g, &x, 0), b.hit(&g, &x, 1)]; if hit[0].is_none() && hit[1].is_none() { break }
            for s in 0..2 { let Some((d, p, m)) = hit[s] else { continue }; let a = 6 + s * 5; let ax = cross(sub(p, x[a]), m); let l = len(ax); if l < 1e-6 { continue }
                let c = turn(mul(ax, (d / l.max(1e-6)).min(0.25) / l)); let par = g[a - 1]; q[a] = mm(&mm(&mm(&tr(&par), &c), &par), &q[a]); v[s] = vec(&mm(&c, &turn(v[s]))); }
        }
        v
    });
    for (i, v) in got.iter().enumerate() { for s in 0..2 { out[i * 6 + s * 3..i * 6 + s * 3 + 3].copy_from_slice(&v[s]); } }
}
