// 면 줄이기 엔진. 사각형 띠(코드)를 접는 일을 되풀이. 빠진 점은 모두 표본으로 남겨 두고, 새 면 위의 가장 가까운 자리와의 차이
// (거리, 법선, 색, 그림 좌표, 그늘, 다른 자세와 표정에서의 자리)를 잰다. 하나라도 한도(1.0)를 넘으면 접지 않는다.
#include <vector>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cstdlib>
using std::vector;
typedef double R;
struct V3 { R x, y, z; };
static inline V3 operator-(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static inline V3 operator+(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
static inline V3 operator*(V3 a, R k) { return {a.x * k, a.y * k, a.z * k}; }
static inline R dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V3 cross(V3 a, V3 b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static inline R len(V3 a) { return std::sqrt(dot(a, a)); }

struct Face { int n, v[4], c[4], m, diag; bool alive; vector<int> s; };
static int NC, D, G, NV; static const R *P, *ON, *TOL, *FSC, *NK; static int GM; static const float *F; static const int *GO;
static vector<Face> FC; static vector<vector<int>> VF; static vector<int> CH, TO, UI, CTO, FI; static vector<char> LOCK;
static R LMAX, AQ, AT, WARP; static long evals = 0;
static inline V3 pos(int c) { return {P[c * 3], P[c * 3 + 1], P[c * 3 + 2]}; }
static inline V3 onr(int c) { return {ON[c * 3], ON[c * 3 + 1], ON[c * 3 + 2]}; }

struct NF { int f, n, v[4], c[4], diag; };                     // 바뀐 뒤의 면
static R ang(V3 a, V3 b, V3 c) { V3 p = a - b, q = c - b; R l = len(p) * len(q); if (l < 1e-18) return 0; R k = dot(p, q) / l; return std::acos(k < -1 ? -1 : k > 1 ? 1 : k) * 57.29577951308232; }
static void shape(int n, const int *c, R &lo, R &hi) { lo = 999; hi = 0; for (int k = 0; k < n; k++) { R a = ang(pos(c[(k + n - 1) % n]), pos(c[k]), pos(c[(k + 1) % n])); lo = std::min(lo, a); hi = std::max(hi, a); } }
static V3 trin(int a, int b, int c) { return cross(pos(b) - pos(a), pos(c) - pos(a)); }
static bool facing(int a, int b, int c, R k) { V3 n = trin(a, b, c), o = onr(a) + onr(b) + onr(c); R l = len(n) * len(o); return l < 1e-20 ? false : dot(n, o) > k * l; }
static int pickdiag(const int *c, bool &ok) {                  // 0: 0-2, 1: 1-3. 짧은 쪽. 면이 뒤집히면 다른 쪽
    int d = len(pos(c[0]) - pos(c[2])) <= len(pos(c[1]) - pos(c[3])) * 1.02 ? 0 : 1;
    for (int t = 0; t < 2; t++, d ^= 1) {
        bool g = d == 0 ? facing(c[0], c[1], c[2], .15) && facing(c[0], c[2], c[3], .15) : facing(c[1], c[2], c[3], .15) && facing(c[1], c[3], c[0], .15);
        if (g) { ok = true; return d; }
    }
    ok = false; return d;
}
static R warp(const int *c, int d) { V3 a = d == 0 ? trin(c[0], c[1], c[2]) : trin(c[1], c[2], c[3]), b = d == 0 ? trin(c[0], c[2], c[3]) : trin(c[1], c[3], c[0]); R l = len(a) * len(b); return l < 1e-22 ? 180 : std::acos(std::max(-1.0, std::min(1.0, dot(a, b) / l))) * 57.29577951308232; }

// 점과 삼각형 사이의 가장 가까운 자리 (무게중심 좌표)
static R closest(V3 p, V3 a, V3 b, V3 c, R w[3]) {
    V3 ab = b - a, ac = c - a, ap = p - a; R d1 = dot(ab, ap), d2 = dot(ac, ap);
    auto fin = [&](R u, R v, R t) { w[0] = u; w[1] = v; w[2] = t; V3 q = a * u + b * v + c * t - p; return dot(q, q); };
    if (d1 <= 0 && d2 <= 0) return fin(1, 0, 0);
    V3 bp = p - b; R d3 = dot(ab, bp), d4 = dot(ac, bp); if (d3 >= 0 && d4 <= d3) return fin(0, 1, 0);
    R vc = d1 * d4 - d3 * d2; if (vc <= 0 && d1 >= 0 && d3 <= 0) { R v = d1 / (d1 - d3); return fin(1 - v, v, 0); }
    V3 cp = p - c; R d5 = dot(ab, cp), d6 = dot(ac, cp); if (d6 >= 0 && d5 <= d6) return fin(0, 0, 1);
    R vb = d5 * d2 - d1 * d6; if (vb <= 0 && d2 >= 0 && d6 <= 0) { R t = d2 / (d2 - d6); return fin(1 - t, 0, t); }
    R va = d3 * d6 - d5 * d4; if (va <= 0 && (d4 - d3) >= 0 && (d5 - d6) >= 0) { R t = (d4 - d3) / ((d4 - d3) + (d5 - d6)); return fin(0, 1 - t, t); }
    R s = va + vb + vc; if (std::fabs(s) < 1e-30) return fin(1, 0, 0); return fin(va / s, vb / s, vc / s);
}
static R feat(int s, const int *c, const R *w, R lim) {
    const float *S = F + (size_t)s * D, *A = F + (size_t)c[0] * D, *B = F + (size_t)c[1] * D, *C = F + (size_t)c[2] * D; R m = 0;
    for (int g = 0; g < G; g++) { R q = 0; for (int k = GO[g]; k < GO[g + 1]; k++) { R e = S[k] - (w[0] * A[k] + w[1] * B[k] + w[2] * C[k]); q += e * e; } if (g >= GM) q *= NK[s]; if (q > m) { m = q; if (m > lim * lim) return std::sqrt(m); } }
    return std::sqrt(m);
}
static R fit(int s, int n, const int *c, int diag, R lim, R &dist) {      // 표본 하나와 면 하나의 차이
    V3 p = pos(s); R w[3], best = 1e30; int T[2][3], nt = 1; dist = 1e30;
    if (n == 3) { T[0][0] = c[0]; T[0][1] = c[1]; T[0][2] = c[2]; }
    else if (diag == 0) { int q[2][3] = {{c[0], c[1], c[2]}, {c[0], c[2], c[3]}}; memcpy(T, q, sizeof q); nt = 2; }
    else { int q[2][3] = {{c[1], c[2], c[3]}, {c[1], c[3], c[0]}}; memcpy(T, q, sizeof q); nt = 2; }
    for (int t = 0; t < nt; t++) {
        R d = std::sqrt(closest(p, pos(T[t][0]), pos(T[t][1]), pos(T[t][2]), w)); if (d < dist) dist = d;
        R e = d / TOL[s]; if (e >= best || e > lim) { if (e < best) best = e; continue; }
        R z = FSC[s], g = feat(s, T[t], w, (std::min(lim, best) + 1e-9) * z) / z; e = std::max(e, g); if (e < best) best = e;
    }
    return best;
}

struct Op { vector<int> u, v; };
struct Res { bool ok; R cost; vector<R> err; int cut; };
static vector<int> A_; static vector<NF> N_; static vector<vector<int>> NI; static vector<int> NIx;      // 바뀌는 면, 새 면, 점마다 새 면
static vector<int> stampF; static int stF = 0;

static void incident(int x, vector<int> &out) {                // 바뀐 뒤 점 x 에 닿는 면: 그대로인 면은 번호, 새 면은 -(i+1)
    out.clear(); for (int f : VF[x]) if (FI[f] < 0) out.push_back(f); for (int i : NI[x]) out.push_back(-(i + 1));
}
static inline void get(int q, int &n, const int *&v, const int *&c, int &d) { if (q >= 0) { Face &f = FC[q]; n = f.n; v = f.v; c = f.c; d = f.diag; } else { NF &f = N_[-q - 1]; n = f.n; v = f.v; c = f.c; d = f.diag; } }

static Res eval(const Op &op, R lim, bool commit) {
    evals++; int m = op.u.size(); Res r; r.ok = true; r.cost = 0; r.cut = 0; r.err.assign(m, 0.0); const R INF = 1e9; vector<int> cm, touched;
    auto fail = [&](int i, R e) { if (e > r.err[i]) r.err[i] = e; if (e > lim) r.ok = false; };
    for (int i = 0; i < m; i++) if (TO[op.u[i]] >= 0 || TO[op.v[i]] >= 0 || UI[op.u[i]] >= 0) { for (int j = 0; j < i; j++) { TO[op.u[j]] = -1; UI[op.u[j]] = -1; UI[op.v[j]] = -1; } r.ok = false; r.cost = INF; std::fill(r.err.begin(), r.err.end(), INF); return r; }
        else { TO[op.u[i]] = op.v[i]; UI[op.u[i]] = i; }
    A_.clear(); N_.clear();
    for (int i = 0; i < m; i++) {
        int u = op.u[i], v = op.v[i]; if (TO[v] >= 0 || LOCK[u]) { fail(i, INF); continue; }
        bool edge = false;
        for (int f : VF[u]) {
            Face &q = FC[f]; int a = 0; while (q.v[a] != u) a++; int x = (a + 1) % q.n, y = (a + q.n - 1) % q.n, b = q.v[x] == v ? x : q.v[y] == v ? y : -1;
            if (b >= 0) { edge = true; int cu = q.c[a], cv = q.c[b]; if (CTO[cu] < 0) { CTO[cu] = cv; cm.push_back(cu); } else if (CTO[cu] != cv) fail(i, INF); }
            else if (q.n == 4 && q.v[(a + 2) % 4] == v) fail(i, INF);
        }
        if (!edge) fail(i, INF);
        for (int f : VF[u]) { Face &q = FC[f]; int a = 0; while (q.v[a] != u) a++; if (CTO[q.c[a]] < 0) { fail(i, INF); } if (FI[f] < 0) { FI[f] = A_.size(); A_.push_back(f); } }
    }
    auto pairsof = [&](int f, R e) { Face &q = FC[f]; for (int k = 0; k < q.n; k++) if (UI[q.v[k]] >= 0) fail(UI[q.v[k]], e); };
    // 새 면 만들기
    int before = 0, after = 0;
    for (int f : A_) {
        Face &q = FC[f]; NF nf; nf.f = f; nf.n = 0; before += q.n - 2; bool bad = false;
        int vv[4], cc[4]; for (int k = 0; k < q.n; k++) { int t = TO[q.v[k]]; vv[k] = t < 0 ? q.v[k] : t; cc[k] = t < 0 ? q.c[k] : CTO[q.c[k]]; if (cc[k] < 0) { bad = true; cc[k] = q.c[k]; } }
        for (int k = 0; k < q.n; k++) { int j = (k + 1) % q.n; if (vv[k] == vv[j]) { if (cc[k] != cc[j]) bad = true; continue; } nf.v[nf.n] = vv[k]; nf.c[nf.n++] = cc[k]; }
        if (nf.n < 3) { nf.n = 0; }
        else { for (int a = 0; a < nf.n; a++) for (int b = a + 1; b < nf.n; b++) if (nf.v[a] == nf.v[b]) bad = true; }
        if (bad) { pairsof(f, INF); }
        nf.diag = 0; after += nf.n ? nf.n - 2 : 0; N_.push_back(nf);
    }
    r.cut = before - after;
    if (r.ok || lim > 1e8) {}
    // 새 면을 점마다 모음
    vector<int> X;
    for (int i = 0; i < (int)N_.size(); i++) for (int k = 0; k < N_[i].n; k++) { int x = N_[i].v[k]; if (NI[x].empty()) X.push_back(x); NI[x].push_back(i); }
    auto clean = [&]() { for (int x : X) NI[x].clear(); for (int f : A_) FI[f] = -1; for (int c : cm) CTO[c] = -1; for (int i = 0; i < m; i++) { TO[op.u[i]] = -1; UI[op.u[i]] = -1; } };
    vector<int> I; 
    // 이어짐: 점마다 면이 한 바퀴로 이어져야 함 (닫힘이 유지됨)
    for (int x : X) {
        incident(x, I); int k = I.size(); bool good = k >= 3; static thread_local int pr[256], nx[256];
        if (k > 250) good = false;
        if (good) for (int j = 0; j < k; j++) { int n, d; const int *v, *c; get(I[j], n, v, c, d); int a = 0; while (v[a] != x) a++; pr[j] = v[(a + n - 1) % n]; nx[j] = v[(a + 1) % n]; }
        if (good) { int cur = nx[0], cnt = 1; for (; cnt <= k; cnt++) { if (cur == pr[0]) break; int w = -1; for (int j = 0; j < k; j++) if (pr[j] == cur) { w = w < 0 ? j : -2; } if (w < 0) { good = false; break; } cur = nx[w]; } if (good && cnt != k) good = false; }
        if (good) for (int a = 0; a < k && good; a++) for (int b = a + 1; b < k; b++) if (nx[a] == nx[b]) { good = false; break; }
        if (!good) for (int i : NI[x]) pairsof(N_[i].f, INF);
    }
    // 생김새: 모서리 각, 길이, 뒤집힘
    for (auto &nf : N_) if (nf.n) {
        Face &q = FC[nf.f]; bool good = true; R lo, hi, l0, h0; shape(nf.n, nf.c, lo, hi); shape(q.n, q.c, l0, h0);
        R mn = nf.n == 4 ? AQ : AT, mx = nf.n == 4 ? 180 - AQ * .8 : 180 - AT * 2;
        if (lo < mn && lo < l0 - 1.5) good = false; if (hi > mx && hi > h0 + 1.5) good = false;
        R ln = 0, lo_ = 0; for (int k = 0; k < nf.n; k++) ln = std::max(ln, len(pos(nf.c[k]) - pos(nf.c[(k + 1) % nf.n]))); for (int k = 0; k < q.n; k++) lo_ = std::max(lo_, len(pos(q.c[k]) - pos(q.c[(k + 1) % q.n])));
        if (ln > LMAX && ln > lo_ * 1.02) good = false;
        if (nf.n == 4) { bool ok; nf.diag = pickdiag(nf.c, ok); if (!ok) good = false; else if (warp(nf.c, nf.diag) > WARP) good = false; }
        else if (!facing(nf.c[0], nf.c[1], nf.c[2], .1)) good = false;
        if (!good) pairsof(nf.f, INF);
    }
    // 표본: 빠진 점과, 바뀌는 면에 얹혀 있던 예전 표본
    struct Mv { int s, q; }; static vector<Mv> mv; mv.clear();
    auto place = [&](int s, const vector<int> &cand, R &e) { int bq = 0; bool any = false; e = 1e8; R bd = 1e30; for (int q : cand) { int n, d; const int *v, *c; get(q, n, v, c, d); if (CH[c[0]] != CH[s]) continue; R ds, x = fit(s, n, c, d, std::min(e, 50.0), ds); if (!any || x < e || (x == e && ds < bd)) { e = x; bq = q; bd = ds; any = true; } } if (any) mv.push_back({s, bq}); return any; };
    vector<int> cand;
    if (r.ok || !commit) {
        for (int i = 0; i < m; i++) if (r.err[i] < INF) {
            incident(op.v[i], I); static vector<int> seen; seen.clear();
            for (int f : VF[op.u[i]]) { Face &q = FC[f]; int a = 0; while (q.v[a] != op.u[i]) a++; int c = q.c[a]; if (std::find(seen.begin(), seen.end(), c) != seen.end()) continue; seen.push_back(c); R e; if (!place(c, I, e)) e = 1e8; fail(i, e); }
        }
        for (int i = 0; i < (int)A_.size(); i++) if (!FC[A_[i]].s.empty()) {
            Face &q = FC[A_[i]]; cand.clear(); R worst = 0; for (int k = 0; k < q.n; k++) if (TO[q.v[k]] >= 0) { incident(TO[q.v[k]], I); for (int z : I) if (std::find(cand.begin(), cand.end(), z) == cand.end()) cand.push_back(z); }
            for (int s : q.s) { R e; if (!place(s, cand, e)) e = 1e8; worst = std::max(worst, e); if (worst > lim && commit) break; }
            pairsof(A_[i], worst);
        }
    }
    for (R e : r.err) r.cost = std::max(r.cost, e); r.ok = r.cost <= lim;
    if (r.ok && commit) {
        for (int f : A_) { Face &q = FC[f]; for (int k = 0; k < q.n; k++) { auto &L = VF[q.v[k]]; L.erase(std::remove(L.begin(), L.end(), f), L.end()); } q.s.clear(); }
        for (auto &nf : N_) { Face &q = FC[nf.f]; if (!nf.n) { q.alive = false; q.n = 0; continue; } q.n = nf.n; q.diag = nf.diag; for (int k = 0; k < nf.n; k++) { q.v[k] = nf.v[k]; q.c[k] = nf.c[k]; VF[nf.v[k]].push_back(nf.f); } }
        for (auto &x : mv) FC[x.q >= 0 ? x.q : N_[-x.q - 1].f].s.push_back(x.s);
    }
    clean(); return r;
}

// 얇은 천: 겉면과 안쪽 면의 짝을 함께 접음. 짝이 어긋나면 그 자리는 접을 수 없음
static vector<int> LM, US; static int usk = 0; static vector<int> UST, VST;
static Res evalC(const Op &o, R lim, bool commit) {
    if (LM.empty()) return eval(o, lim, commit);
    int n = o.u.size(); Op e = o; vector<int> src(n); vector<char> bad(n, 0); usk++; bool any = false; for (int i = 0; i < n; i++) { src[i] = i; UST[o.u[i]] = usk; US[o.u[i]] = i; } for (int i = 0; i < n; i++) VST[o.v[i]] = usk;
    for (int i = 0; i < n; i++) { int a = LM[o.u[i]], b = LM[o.v[i]]; if (a < 0 || VF[a].empty()) continue; if (b < 0 || VF[b].empty() || a == b) { bad[i] = 1; any = true; continue; }
        if (UST[a] == usk && US[a] < n) { if (o.v[US[a]] != b) { bad[i] = 1; any = true; } continue; } if (VST[a] == usk || UST[b] == usk) { bad[i] = 1; any = true; continue; }
        e.u.push_back(a); e.v.push_back(b); src.push_back(i); UST[a] = usk; US[a] = n + 1; }
    if (any && commit) { Res r; r.ok = false; r.cost = 1e9; r.cut = 0; r.err.assign(n, 0.0); for (int i = 0; i < n; i++) if (bad[i]) r.err[i] = 1e9; return r; }
    Res q = eval(e, lim, commit), r; r.ok = q.ok && !any; r.cost = any ? 1e9 : q.cost; r.cut = q.cut; r.err.assign(n, 0.0); for (size_t i = 0; i < src.size(); i++) r.err[src[i]] = std::max(r.err[src[i]], q.err[i]); for (int i = 0; i < n; i++) if (bad[i]) r.err[i] = 1e9; return r;
}

static int across(int f, int a, int b) { for (int g : VF[a]) if (g != f) { Face &q = FC[g]; for (int k = 0; k < q.n; k++) if (q.v[k] == a && (q.v[(k + 1) % q.n] == b || q.v[(k + q.n - 1) % q.n] == b)) return g; } return -1; }
struct Chord { vector<int> u, v; bool closed; };
static vector<unsigned char> seenQ;                             // 면마다 지난 방향 (1, 2)
static void trace(int f0, int k0, Chord &C) {
    C.u.clear(); C.v.clear(); C.closed = false; Face &q = FC[f0]; int k = k0; seenQ[f0] |= 1 << (k & 1);
    vector<int> fu, fv, bu, bv; int a = q.v[(k + 3) % 4], b = q.v[(k + 2) % 4], s0 = q.v[k], s1 = q.v[(k + 1) % 4], f = f0; fu.push_back(a); fv.push_back(b);
    while (true) { int g = across(f, a, b); if (g < 0 || FC[g].n != 4) break; Face &h = FC[g]; int j = 0; while (h.v[j] != a) j++; bool cw = h.v[(j + 1) % 4] == b; int na = cw ? h.v[(j + 3) % 4] : h.v[(j + 1) % 4], nb = h.v[(j + 2) % 4]; int e = cw ? j : (j + 3) % 4;
        if (g == f0 && ((e & 1) == (k & 1))) { C.closed = true; break; } if (seenQ[g] & (1 << (e & 1))) break; seenQ[g] |= 1 << (e & 1); a = na; b = nb; f = g; fu.push_back(a); fv.push_back(b); }
    if (!C.closed) { a = s0; b = s1; f = f0; bu.push_back(a); bv.push_back(b);
        while (true) { int g = across(f, a, b); if (g < 0 || FC[g].n != 4) break; Face &h = FC[g]; int j = 0; while (h.v[j] != a) j++; bool cw = h.v[(j + 1) % 4] == b; int na = cw ? h.v[(j + 3) % 4] : h.v[(j + 1) % 4], nb = h.v[(j + 2) % 4]; int e = cw ? j : (j + 3) % 4;
            if (seenQ[g] & (1 << (e & 1))) break; seenQ[g] |= 1 << (e & 1); a = na; b = nb; f = g; bu.push_back(a); bv.push_back(b); }
        std::reverse(bu.begin(), bu.end()); std::reverse(bv.begin(), bv.end()); }
    C.u = bu; C.v = bv; C.u.insert(C.u.end(), fu.begin(), fu.end()); C.v.insert(C.v.end(), fv.begin(), fv.end());
}
static vector<int> mark; static int mk = 0;
static bool distinct(const vector<int> &u, const vector<int> &v) { mk++; for (int x : u) { if (mark[x] == mk) return false; mark[x] = mk; } for (int x : v) if (mark[x] == mk) return false; return true; }

static R width(const Chord &C) { R w = 0; for (size_t i = 0; i < C.u.size(); i++) { int a = C.u[i], b = C.v[i]; Face &q = FC[VF[a][0]]; int k = 0; while (q.v[k] != a) k++; Face &h = FC[VF[b][0]]; int j = 0; while (h.v[j] != b) j++; w += len(pos(q.c[k]) - pos(h.c[j])); } return w / C.u.size(); }
static R spanlen(const Chord &C, int s, int i, int n) { R w = 0; const vector<int> &U = s ? C.v : C.u; for (int k = i; k + 1 < i + n; k++) { int a = U[k], b = U[k + 1]; Face &q = FC[VF[a][0]]; int x = 0; while (q.v[x] != a) x++; Face &h = FC[VF[b][0]]; int y = 0; while (h.v[y] != b) y++; w += len(pos(q.c[x]) - pos(h.c[y])); } return w; }
// 줄이 끝나는 자리를 가지런히: 한 띠를 끝낸 자리에서 가로지르는 줄에 표시를 남기고, 다음 띠도 되도록 표시가 있는 자리에서 끝냄
static vector<unsigned char> MARK; static vector<int> MI;        // MI: 좌우로 짝이 되는 점 (-1: 없음)
static long mirror(const Op &o, R lim) {                         // 한쪽을 접었으면 반대쪽도 똑같이
    if (MI.empty()) return 0; Op m; for (size_t i = 0; i < o.u.size(); i++) { int u = MI[o.u[i]], v = MI[o.v[i]]; if (u < 0 || v < 0 || u == v) return 0; if (VF[u].empty() || VF[v].empty()) continue; m.u.push_back(u); m.v.push_back(v); }
    if (m.u.empty()) return 0; Res r = evalC(m, lim, true); return r.ok ? r.cut : 0;
}
static int straight(int u, int v) {                             // 변 u-v 를 v 너머로 곧게 이은 점. 규칙적인 점이 아니면 -1
    auto &L = VF[v]; if (L.size() != 4) return -1; int x[2], n = 0; for (int f : L) { Face &q = FC[f]; if (q.n != 4) return -1; int k = 0; while (q.v[k] != v) k++; int a = q.v[(k + 1) % 4], b = q.v[(k + 3) % 4]; if (a != u && b != u) { if (n < 2) x[n] = f; n++; } }
    if (n != 2) return -1; Face &p = FC[x[0]], &q = FC[x[1]]; int k = 0; while (p.v[k] != v) k++; int j = 0; while (q.v[j] != v) j++; int a = p.v[(k + 1) % 4], b = p.v[(k + 3) % 4], c = q.v[(j + 1) % 4], d = q.v[(j + 3) % 4]; return a == c || a == d ? a : b == c || b == d ? b : -1;
}
static void markline(int u, int v) { for (int t = 0; t < 2; t++) { int a = t ? v : u, b = t ? u : v; for (int k = 0; k < 600; k++) { MARK[b] = 1; if (!MI.empty() && MI[b] >= 0) MARK[MI[b]] = 1; int w = straight(a, b); if (w < 0) break; a = b; b = w; if (b == u || b == v) { MARK[b] = 1; break; } } } }
static long pass(R lim, int minrun, R minlen) {                // 좁은 띠부터 접음 (칸이 고르게 커짐). minrun: 일부만 접을 때의 가장 짧은 길이 (0: 통째로만)
    long cut = 0; std::fill(seenQ.begin(), seenQ.end(), 0); int n0 = FC.size(); struct Cand { R e; int f, k; };
    vector<Cand> L; Chord C;
    for (int f = 0; f < n0; f++) if (FC[f].alive && FC[f].n == 4) for (int k = 0; k < 2; k++) if (!(seenQ[f] & (1 << k))) { trace(f, k, C); L.push_back({width(C), f, k}); }
    std::sort(L.begin(), L.end(), [](const Cand &a, const Cand &b) { return a.e < b.e; }); R wl = L.empty() ? 0 : L[L.size() / 3].e * 1.5;
    for (auto &c : L) {
        if (!FC[c.f].alive || FC[c.f].n != 4) continue;
        std::fill(seenQ.begin(), seenQ.end(), 0); trace(c.f, c.k, C); int n = C.u.size(); if (width(C) > std::max(wl, c.e * 1.35)) continue;      // 그새 넓어진 띠는 다음 차례에
        vector<R> E[2]; bool done = false; R best = 1e30; int side = -1; R ml = minlen * width(C);
        for (int s = 0; s < 2; s++) { Op o; o.u = s ? C.v : C.u; o.v = s ? C.u : C.v; if (!distinct(o.u, o.v)) { E[s].assign(n, 1e9); continue; } Res r = evalC(o, lim, false); E[s] = r.err; if (r.ok && r.cost < best) { best = r.cost; side = s; } }
        if (side >= 0) { Op o; o.u = side ? C.v : C.u; o.v = side ? C.u : C.v; Res r = evalC(o, lim, true); if (r.ok) { cut += r.cut + mirror(o, lim); done = true; } }
        if (!done) {                                           // 이음매처럼 옮길 수 없는 자리가 있으면 그 자리만 반대쪽으로 (다른 까닭으로는 줄을 꺾지 않음)
            int s = -1; for (int t = 0; t < 2 && s < 0; t++) { bool all = true; for (int i = 0; i < n; i++) if (E[t][i] > lim && !(E[t][i] >= 1e9 && E[t ^ 1][i] <= lim)) { all = false; break; } if (all) s = t; }
            if (s >= 0) { Op o; for (int i = 0; i < n; i++) { int t = E[s][i] > lim ? s ^ 1 : s; o.u.push_back(t ? C.v[i] : C.u[i]); o.v.push_back(t ? C.u[i] : C.v[i]); } if (distinct(o.u, o.v)) { Res r = evalC(o, lim, true); if (r.ok) { cut += r.cut + mirror(o, lim); done = true; } } }
        }
        if (!done && minrun > 0) {                             // 되는 구간만
            for (int tries = 0; tries < 6 && !done; tries++) {
                int bs = -1, bi = 0, bl = 0;
                for (int s = 0; s < 2; s++) for (int i = 0; i < n;) { if (E[s][i] > lim) { i++; continue; } int j = i; while (j < n && E[s][j] <= lim) j++; if (j - i > bl) { bl = j - i; bi = i; bs = s; } i = j; }
                if (bl < minrun || spanlen(C, bs, bi, bl) < ml) break;
                int a0 = bi, b0 = bi + bl - 1; auto on = [&](int i) { return MARK[C.u[i]] && MARK[C.v[i]]; };      // 표시된 자리로 당김
                if (a0 > 0 || C.closed) { for (int i = a0; i <= a0 + bl * 2 / 5; i++) if (on(i)) { a0 = i; break; } }
                if (b0 < n - 1 || C.closed) { for (int i = b0; i >= b0 - bl * 2 / 5; i--) if (on(i)) { b0 = i; break; } }
                if (b0 - a0 + 1 >= minrun && spanlen(C, bs, a0, b0 - a0 + 1) >= ml) { bi = a0; bl = b0 - a0 + 1; }
                int ea = bi > 0 ? bi - 1 : C.closed ? n - 1 : -1, eb = bi + bl < n ? bi + bl : C.closed ? 0 : -1; Op o; for (int i = bi; i < bi + bl; i++) { o.u.push_back(bs ? C.v[i] : C.u[i]); o.v.push_back(bs ? C.u[i] : C.v[i]); }
                if (!distinct(o.u, o.v)) { E[bs][bi + bl / 2] = 1e9; continue; }
                Res t = evalC(o, lim, false); if (t.ok && t.cut > 0) { if (bi > 0 || C.closed) markline(C.u[bi], C.v[bi]); if (bi + bl < n || C.closed) markline(C.u[bi + bl - 1], C.v[bi + bl - 1]); (void)ea; (void)eb; } Res r = evalC(o, lim, true); if (r.ok && r.cut > 0) { cut += r.cut + mirror(o, lim); done = true; } else { for (int i = 0; i < bl; i++) E[bs][bi + i] = std::max(E[bs][bi + i], r.err[i]); if (r.ok) break; }
            }
        }
    }
    return cut;
}
static long tidy(R lim, bool quad) {                            // 삼각형이 모인 자리: 변 하나씩 접음
    long cut = 0; struct Ed { R e; int a, b; }; vector<Ed> L; Op o; o.u.resize(1); o.v.resize(1);
    for (int f = 0; f < (int)FC.size(); f++) if (FC[f].alive && FC[f].n == 3) { Face &q = FC[f]; for (int k = 0; k < 3; k++) { int a = q.v[k], b = q.v[(k + 1) % 3], g = across(f, a, b); if (g < 0) continue; if (FC[g].n == 3 ? g > f : quad) L.push_back({len(pos(q.c[k]) - pos(q.c[(k + 1) % 3])), a, b}); } }
    std::sort(L.begin(), L.end(), [](const Ed &a, const Ed &b) { return a.e < b.e; });
    for (auto &c : L) {
        if (VF[c.a].empty() || VF[c.b].empty()) continue; bool adj = false; int nt = 0, nq = 0; for (int f : VF[c.a]) { Face &q = FC[f]; for (int k = 0; k < q.n; k++) if (q.v[k] == c.b) { adj = true; (q.n == 3 ? nt : nq)++; } } if (!adj || nt == 0 || (nq && !quad)) continue;
        R e[2]; for (int s = 0; s < 2; s++) { o.u[0] = s ? c.b : c.a; o.v[0] = s ? c.a : c.b; e[s] = evalC(o, lim, false).cost; } int s = e[0] <= e[1] ? 0 : 1; if (e[s] > lim) continue;
        o.u[0] = s ? c.b : c.a; o.v[0] = s ? c.a : c.b; Res r = evalC(o, lim, true); if (r.ok) cut += r.cut + mirror(o, lim);
    }
    return cut;
}
static long pairup(R flat, R amin) {                            // 삼각형 둘을 사각형으로
    struct Q { R e; int f, g, a, b; }; vector<Q> L; long n = 0;
    for (int f = 0; f < (int)FC.size(); f++) if (FC[f].alive && FC[f].n == 3) { Face &q = FC[f]; for (int k = 0; k < 3; k++) { int a = q.v[k], b = q.v[(k + 1) % 3], g = across(f, a, b); if (g <= f || FC[g].n != 3) continue; Face &h = FC[g]; int j = 0; while (h.v[j] != b) j++; if (h.v[(j + 1) % 3] != a || h.c[j] != q.c[(k + 1) % 3] || h.c[(j + 1) % 3] != q.c[k]) continue;
            int c[4] = {q.c[k], h.c[(j + 2) % 3], q.c[(k + 1) % 3], q.c[(k + 2) % 3]}; R lo, hi; shape(4, c, lo, hi); V3 x = trin(q.c[0], q.c[1], q.c[2]), y = trin(h.c[0], h.c[1], h.c[2]); R l = len(x) * len(y), t = l < 1e-22 ? 180 : std::acos(std::max(-1.0, std::min(1.0, dot(x, y) / l))) * 57.2958; if (lo < amin || hi > 180 - amin * .8 || t > flat) continue; L.push_back({std::max(90 - lo, hi - 90) + t * .7, f, g, a, b}); } }
    std::sort(L.begin(), L.end(), [](const Q &a, const Q &b) { return a.e < b.e; });
    for (auto &c : L) { Face &q = FC[c.f], &h = FC[c.g]; if (!q.alive || !h.alive || q.n != 3 || h.n != 3) continue; int k = 0; while (q.v[k] != c.a) k++; int j = 0; while (h.v[j] != c.b) j++; if (q.v[(k + 1) % 3] != c.b || h.v[(j + 1) % 3] != c.a) continue;
        int nv[4] = {q.v[k], h.v[(j + 2) % 3], q.v[(k + 1) % 3], q.v[(k + 2) % 3]}, nc[4] = {q.c[k], h.c[(j + 2) % 3], q.c[(k + 1) % 3], q.c[(k + 2) % 3]};
        // 같은 두 점을 잇는 변이 이미 다른 사각형에도 있으면 (겹친 변) 건너뜀
        for (int x = 0; x < 3; x++) { auto &I = VF[h.v[x]]; I.erase(std::remove(I.begin(), I.end(), c.g), I.end()); }
        for (int x = 0; x < 4; x++) { q.v[x] = nv[x]; q.c[x] = nc[x]; } q.n = 4; q.diag = 0; VF[nv[1]].push_back(c.f); for (int s : h.s) q.s.push_back(s); h.s.clear(); h.alive = false; h.n = 0; n++; }
    return n;
}
// 줄 펴기: 점을 가까이 있던 '빠진 원래 점' 가운데 이웃들 한가운데에 더 가까운 것으로 바꿈. 값은 모두 원래 점의 것이라 오차가 새로 생기지 않음
static vector<int> OT, TC;                                      // 모서리 번호 -> 원래 점, 원래 점 -> 모서리 번호 (갈라진 점은 -1)
static bool slide(int x, int s, R lim) {
    auto &L = VF[x]; int c0 = -1; for (int f : L) { Face &q = FC[f]; int k = 0; while (q.v[k] != x) k++; if (c0 < 0) c0 = q.c[k]; else if (c0 != q.c[k]) return false; } if (CH[c0] != CH[s]) return false;
    int m = L.size(); if (m > 60) return false; static NF nf[64]; vector<int> S; bool has = false; S.push_back(c0);
    for (int i = 0; i < m; i++) { Face &q = FC[L[i]]; NF &g = nf[i]; g.f = L[i]; g.n = q.n; for (int k = 0; k < q.n; k++) { g.v[k] = q.v[k]; g.c[k] = q.v[k] == x ? s : q.c[k]; } g.diag = 0;
        R lo, hi, l0, h0; shape(g.n, g.c, lo, hi); shape(q.n, q.c, l0, h0); R mn = g.n == 4 ? AQ : AT, mx = g.n == 4 ? 180 - AQ * .8 : 180 - AT * 2; if (lo < mn && lo < l0) return false; if (hi > mx && hi > h0) return false;
        for (int k = 0; k < g.n; k++) { R a = len(pos(g.c[k]) - pos(g.c[(k + 1) % g.n])); if (a > LMAX && a > len(pos(q.c[k]) - pos(q.c[(k + 1) % q.n])) * 1.001) return false; }
        if (g.n == 4) { bool ok; g.diag = pickdiag(g.c, ok); if (!ok || warp(g.c, g.diag) > std::max(WARP, warp(q.c, q.diag))) return false; } else if (!facing(g.c[0], g.c[1], g.c[2], .1)) return false;
        for (int z : q.s) if (z == s) has = true; else S.push_back(z); }
    if (!has) return false; static vector<int> to; to.assign(S.size(), 0);
    for (size_t i = 0; i < S.size(); i++) { R b = 1e8; int bi = -1; for (int j = 0; j < m; j++) { if (CH[nf[j].c[0]] != CH[S[i]]) continue; R ds, e = fit(S[i], nf[j].n, nf[j].c, nf[j].diag, std::min(b, 50.0), ds); if (e < b) { b = e; bi = j; } } if (b > lim) return false; to[i] = bi; }
    for (int i = 0; i < m; i++) { Face &q = FC[nf[i].f]; q.s.clear(); q.diag = nf[i].diag; for (int k = 0; k < q.n; k++) q.c[k] = nf[i].c[k]; }
    for (size_t i = 0; i < S.size(); i++) FC[nf[to[i]].f].s.push_back(S[i]); return true;
}
static int around(int x, int nb[8]) {                          // 점 둘레의 이웃을 차례로
    auto &L = VF[x]; int m = L.size(); if (m > 8) return 0; int pr[8], nx[8]; for (int i = 0; i < m; i++) { Face &q = FC[L[i]]; int k = 0; while (q.v[k] != x) k++; pr[i] = q.v[(k + q.n - 1) % q.n]; nx[i] = q.v[(k + 1) % q.n]; }
    int c = nx[0]; for (int i = 0; i < m; i++) { nb[i] = c; int w = -1; for (int t = 0; t < m; t++) if (pr[t] == c) w = t; if (w < 0) return 0; c = nx[w]; } return m;
}
static inline V3 at(int x) { Face &q = FC[VF[x][0]]; int k = 0; while (q.v[k] != x) k++; return pos(q.c[k]); }
static R bent(V3 p, const V3 *q, V3 &d) {                       // 마주 보는 이웃을 잇는 두 직선에서 벗어난 만큼. d: 곧게 펴는 방향
    d = {0, 0, 0}; R s = 0; for (int t = 0; t < 2; t++) { V3 a = q[t], b = q[t + 2], e = b - a; R l = dot(e, e); if (l < 1e-18) continue; R k = dot(p - a, e) / l; k = std::max(.12, std::min(.88, k)); V3 z = a + e * k - p; d = d + z; s += dot(z, z); } return std::sqrt(s);
}
static bool glide(int x, int s, R lim) {                        // 짝이 있으면 함께 옮김. 짝이 못 옮기면 되돌림
    int y = LM.empty() ? -1 : LM[x]; if (y < 0 || VF[y].empty()) return slide(x, s, lim); int z = LM[OT[s]]; if (z < 0 || TC[z] < 0) return false; int c0 = -1; { Face &q = FC[VF[x][0]]; int k = 0; while (q.v[k] != x) k++; c0 = q.c[k]; }
    if (!slide(x, s, lim)) return false; if (slide(y, TC[z], lim)) return true; slide(x, c0, std::max(lim, 1.2)); return false;
}
static long relax(R lim) {
    long n = 0; int nb[8]; for (int x = 0; x < NV; x++) if (VF[x].size() == 4) {
        int c0 = -1; bool one = true; for (int f : VF[x]) { Face &q = FC[f]; int k = 0; while (q.v[k] != x) k++; if (c0 < 0) c0 = q.c[k]; else if (c0 != q.c[k]) one = false; } if (!one || around(x, nb) != 4) continue;
        V3 q[4]; R el = 0; for (int i = 0; i < 4; i++) { q[i] = at(nb[i]); el += len(q[i] - pos(c0)) / 4; } V3 p = pos(c0), o = onr(c0), d; R l = dot(o, o); auto fl = [&](V3 e) { return l > 0 ? e - o * (dot(e, o) / l) : e; };
        for (int i = 0; i < 4; i++) q[i] = p + fl(q[i] - p); R b0 = bent(p, q, d); if (b0 < .16 * el) continue; V3 t = p + d;
        vector<std::pair<R, int>> K; for (int f : VF[x]) for (int s : FC[f].s) if (TC[OT[s]] >= 0) { V3 e = p + fl(pos(s) - p), z; R g = bent(e, q, z); if (g < .62 * b0) K.push_back({g + .15 * len(e - t), s}); }
        std::sort(K.begin(), K.end()); for (size_t i = 0; i < K.size() && i < 5; i++) { int s = K[i].second; if (glide(x, s, lim)) { n++; if (!MI.empty() && MI[x] >= 0 && MI[x] != x && !VF[MI[x]].empty()) { int z = MI[OT[s]]; if (z >= 0 && TC[z] >= 0 && glide(MI[x], TC[z], lim)) n++; } break; } }
    }
    return n;
}
static long tris() { long t = 0; for (auto &f : FC) if (f.alive) t += f.n - 2; return t; }

extern "C" long slim(int nc, const R *p, const R *on, const R *tol, const R *fsc, const R *nk, int gm, const float *ft, int d, int g, const int *go, const int *ch, int nv, const int *mir, const int *lay, const unsigned char *lock, int nf, int *fn, int *fv, int *fc, int *fm, int *fd, const R *par, int log, R *stat, int *so, R *sw) {
    NC = nc; P = p; ON = on; TOL = tol; FSC = fsc; NK = nk; GM = gm; F = ft; D = d; G = g; GO = go; NV = nv; CH.assign(ch, ch + nc); LOCK.assign(lock, lock + nv); FC.assign(nf, Face()); VF.assign(nv, {}); TO.assign(nv, -1); UI.assign(nv, -1); CTO.assign(nc, -1); FI.assign(nf, -1); NI.assign(nv, {}); seenQ.assign(nf, 0); mark.assign(nv, 0); mk = 0; MARK.assign(nv, 0); OT.assign(nc, -1); TC.assign(nv, -2); for (int f = 0; f < nf; f++) for (int k = 0; k < fn[f]; k++) { int c = fc[f * 4 + k], v = fv[f * 4 + k]; if (OT[c] < 0) { OT[c] = v; TC[v] = TC[v] == -2 ? c : -1; } } MI.clear(); if (mir) MI.assign(mir, mir + nv); LM.clear(); if (lay) LM.assign(lay, lay + nv); US.assign(nv, 0); UST.assign(nv, 0); VST.assign(nv, 0); usk = 0; evals = 0;
    LMAX = par[0]; AQ = par[1]; AT = par[2]; WARP = par[3]; int minrun = (int)par[4]; long target = (long)par[5];
    for (int f = 0; f < nf; f++) { Face &q = FC[f]; q.n = fn[f]; q.m = fm[f]; q.diag = fd[f]; q.alive = true; for (int k = 0; k < q.n; k++) { q.v[k] = fv[f * 4 + k]; q.c[k] = fc[f * 4 + k]; VF[q.v[k]].push_back(f); } }
    long t0 = tris(); R ml = par[6]; (void)t0;
    auto say = [&](const char *k, long a, long b, long c) { if (log) printf("  %s 띠 %ld  변 %ld  묶음 %ld -> %ld\n", k, a, b, c, tris()); };
    pairup(25, 38);
    for (int it = 0; it < 40; it++) { long a = pass(1.0, 0, 0); say("통째로", a, 0, 0); if (a < 4 || tris() <= target) break; }
    if (par[7] > 0) for (int it = 0; it < 6; it++) { long b = tidy(.8, false), c = pairup(25, 38), a = pass(1.0, 0, 0); say("다듬기", a, b, c); if (a + b < std::max(4L, tris() / 400) || tris() <= target) break; }
    auto few = [&](long a) { return a < std::max(4L, tris() / 500) || tris() <= target; };
    auto flat = [&](int k) { if (par[8] <= 0) return; long n = 0; for (int i = 0; i < k; i++) { long a = relax(1.0); n += a; if (a < 10) break; } if (log) printf("  줄 펴기 %ld\n", n); };
    if (minrun > 0) {
        for (int it = 0; it < 14; it++) { long a = pass(1.0, minrun, ml), b = par[7] > 0 ? tidy(1.0, false) : 0, c = pairup(28, 34); say("일부  ", a, b, c); if (few(a + b)) break; }
        flat(6);
        if (par[7] > 0) for (int it = 0; it < 8; it++) { long b = tidy(1.0, true), c = pairup(32, 30), a = pass(1.0, minrun, ml); say("이음매", a, b, c); if (few(a + b)) break; }
        flat(6);
        for (int it = 0; it < 5; it++) { long a = pass(1.0, std::max(3, minrun - 1), ml * .7), b = par[7] > 0 ? tidy(1.0, true) : 0, c = pairup(32, 30); say("짧은  ", a, b, c); if (few(a + b)) break; }
        flat(14); pairup(32, 30);
    }
    // 원래 점마다 새 면 위의 자리 (모서리 셋과 무게): 법선처럼 평균해서 맞출 값에 씀
    for (int c = 0; c < nc; c++) for (int k = 0; k < 3; k++) { so[c * 3 + k] = c; sw[c * 3 + k] = k == 0; }
    for (auto &f : FC) if (f.alive) for (int s : f.s) { R b = 1e30; for (int t = 0; t < f.n - 2; t++) { int c[3]; if (f.n == 3) { c[0] = f.c[0]; c[1] = f.c[1]; c[2] = f.c[2]; } else { int o = f.diag; c[0] = f.c[o]; c[1] = f.c[(o + 1 + t) % 4]; c[2] = f.c[(o + 2 + t) % 4]; } R w[3], d = closest(pos(s), pos(c[0]), pos(c[1]), pos(c[2]), w); if (d < b) { b = d; for (int k = 0; k < 3; k++) { so[s * 3 + k] = c[k]; sw[s * 3 + k] = w[k]; } } } }
    // 남은 오차
    R worst = 0, dm = 0; double sum = 0; long ns = 0;
    int o = 0; for (auto &f : FC) if (f.alive) { for (int s : f.s) { R ds, e = fit(s, f.n, f.c, f.diag, 1e9, ds); worst = std::max(worst, e); dm = std::max(dm, ds); sum += ds; ns++; } fn[o] = f.n; fm[o] = f.m; fd[o] = f.diag; for (int k = 0; k < 4; k++) { fv[o * 4 + k] = k < f.n ? f.v[k] : -1; fc[o * 4 + k] = k < f.n ? f.c[k] : -1; } o++; }
    stat[0] = worst; stat[1] = dm; stat[2] = ns ? sum / ns : 0; stat[3] = evals; stat[4] = tris(); return o;
}

// 점마다 정밀 메시의 같은 조각에서, 법선 방향으로 앞뒤 reach 안에서 만나는 자리. 없으면 가장 가까운 자리 (방향이 다른 면은 kn 만큼 먼 것으로 침)
// 무늬 좌표가 어림한 값(qu)에서 30px 넘게 동떨어진 면은 빼고 찾음 (이음매 건너편을 잡지 않게). of: 면 번호, ow: 무게중심 좌표
#include <unordered_map>
extern "C" void project(int nq, const R *q, const R *qn, const R *qu, const int *qc, int nf, const int *f, const int *fcmp, const R *v, const R *vu, R cell, R kn, R reach, int *of, R *ow) {
    std::unordered_map<long long, vector<int>> H; H.reserve(nf * 2); auto key = [](long long x, long long y, long long z) { return ((x + (1 << 20)) << 42) | ((y + (1 << 20)) << 21) | (z + (1 << 20)); }; auto V = [&](int i) { return V3{v[i * 3], v[i * 3 + 1], v[i * 3 + 2]}; }; vector<V3> fnr(nf);
    for (int i = 0; i < nf; i++) { V3 a = V(f[i * 3]), b = V(f[i * 3 + 1]), c = V(f[i * 3 + 2]), n = cross(b - a, c - a); R l = len(n); fnr[i] = l > 1e-20 ? n * (1 / l) : V3{0, 0, 0}; R lo[3] = {std::min(a.x, std::min(b.x, c.x)), std::min(a.y, std::min(b.y, c.y)), std::min(a.z, std::min(b.z, c.z))}, hi[3] = {std::max(a.x, std::max(b.x, c.x)), std::max(a.y, std::max(b.y, c.y)), std::max(a.z, std::max(b.z, c.z))}; int g[2][3]; for (int k = 0; k < 3; k++) { g[0][k] = (int)std::floor(lo[k] / cell); g[1][k] = (int)std::floor(hi[k] / cell); }
        for (int x = g[0][0]; x <= g[1][0]; x++) for (int y = g[0][1]; y <= g[1][1]; y++) for (int z = g[0][2]; z <= g[1][2]; z++) H[key(x, y, z)].push_back(i); }
    for (int i = 0; i < nq; i++) {
        V3 p{q[i * 3], q[i * 3 + 1], q[i * 3 + 2]}, n{qn[i * 3], qn[i * 3 + 1], qn[i * 3 + 2]}; int gx = (int)std::floor(p.x / cell), gy = (int)std::floor(p.y / cell), gz = (int)std::floor(p.z / cell); R best = 1e30; of[i] = -1; auto off = [&](int t, const R *w) { R du = 0, dv = 0; for (int k = 0; k < 3; k++) { du += w[k] * vu[f[t * 3 + k] * 2]; dv += w[k] * vu[f[t * 3 + k] * 2 + 1]; } return std::hypot(du - qu[i * 2], dv - qu[i * 2 + 1]) > .3 ? .5 : 0.0; };
        { int lo[3], hi[3]; R a[3] = {p.x, p.y, p.z}, e[3] = {n.x, n.y, n.z}; for (int k = 0; k < 3; k++) { R x = std::fabs(e[k]) * reach; lo[k] = (int)std::floor((a[k] - x) / cell); hi[k] = (int)std::floor((a[k] + x) / cell); }
          for (int x = lo[0]; x <= hi[0]; x++) for (int y = lo[1]; y <= hi[1]; y++) for (int z = lo[2]; z <= hi[2]; z++) { auto it = H.find(key(x, y, z)); if (it == H.end()) continue;
              for (int t : it->second) { if (fcmp[t] != qc[i]) continue; R k = dot(n, fnr[t]); if (k < .12) continue; V3 A = V(f[t * 3]), B = V(f[t * 3 + 1]), C = V(f[t * 3 + 2]); R h = dot(A - p, fnr[t]) / k; if (std::fabs(h) > std::min(best, reach)) continue; V3 q = p + n * h, u = B - A, w = C - A, r = q - A;
                  R uu = dot(u, u), uw = dot(u, w), ww = dot(w, w), ru = dot(r, u), rw = dot(r, w), D = uu * ww - uw * uw; if (std::fabs(D) < 1e-24) continue; R b = (ru * ww - rw * uw) / D, c = (rw * uu - ru * uw) / D; if (b < -1e-3 || c < -1e-3 || b + c > 1.001) continue; R o[3] = {1 - b - c, b, c}, d = std::fabs(h) + off(t, o); if (d >= std::min(best, reach)) continue; best = d; of[i] = t; for (int k = 0; k < 3; k++) ow[i * 3 + k] = o[k]; } }
          if (of[i] >= 0) continue; }
        for (int r = 0; r < 14 && best > (r - 1) * cell; r++) for (int x = -r; x <= r; x++) for (int y = -r; y <= r; y++) for (int z = -r; z <= r; z++) { if (std::max(std::abs(x), std::max(std::abs(y), std::abs(z))) != r) continue; auto it = H.find(key(gx + x, gy + y, gz + z)); if (it == H.end()) continue;
            for (int t : it->second) { if (fcmp[t] != qc[i]) continue; R pen = kn * (1 - dot(n, fnr[t])); if (pen >= best) continue; R w[3], d = std::sqrt(closest(p, V(f[t * 3]), V(f[t * 3 + 1]), V(f[t * 3 + 2]), w)) + pen; if (d >= best) continue; d += off(t, w); if (d < best) { best = d; of[i] = t; ow[i * 3] = w[0]; ow[i * 3 + 1] = w[1]; ow[i * 3 + 2] = w[2]; } } }
    }
}
