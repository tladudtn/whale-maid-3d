// 격자 조각의 줄 고르기: 줄 a 와 b 사이를 곧게 이었을 때 그 사이의 원래 줄들이 얼마나 벗어나는지 (한도의 몇 배인지)
#include <cmath>
#include <algorithm>
typedef float f;
// R 줄, M 가닥(줄을 가로지르는 선). X[R][M][3] 자리, IT[R][M] = 1/자리 한도, W[R][M] = 값 한도에 곱할 몫, N[R][M] 다른 자세·표정의 몫, F[R][M][D] 한도가 1 인 값, GO 묶음 경계, GM 여기부터 자세·표정 묶음, A[M] 가닥의 넓이(합 1), E[R][R] 결과
// 자리는 가장 많이 벗어난 점으로, 값(법선, 그림, 그늘, 다른 자세)은 가닥들의 넓이 평균(제곱)으로 봄. 좁은 가장자리 몇 점 때문에 줄이 늘어나지 않게
extern "C" void spans(int R, int M, int D, const f *X, const f *IT, const f *W, const f *N, const f *F, int G, const int *GO, int GM, const f *A, int span, f stop, f *E) {
    for (int i = 0; i < R * R; i++) E[i] = 1e9f;
    for (int a = 0; a + 1 < R; a++) for (int b = a + 1; b < R && b - a <= span; b++) {
        f far = 0, sum = 0, top = 0;
        for (int m = 0; m < M && far <= stop; m++) {
            const f *P0 = X + ((size_t)a * M + m) * 3, *P1 = X + ((size_t)b * M + m) * 3; f e[3] = {P1[0] - P0[0], P1[1] - P0[1], P1[2] - P0[2]}, l = e[0] * e[0] + e[1] * e[1] + e[2] * e[2], last = 0, wm = 0;
            const f *FA = F + ((size_t)a * M + m) * D, *FB = F + ((size_t)b * M + m) * D;
            for (int r = a + 1; r < b; r++) {
                size_t k = (size_t)r * M + m; const f *P = X + k * 3; f p[3] = {P[0] - P0[0], P[1] - P0[1], P[2] - P0[2]}, t = l > 1e-10f ? (p[0] * e[0] + p[1] * e[1] + p[2] * e[2]) / l : (f)(r - a) / (b - a);
                t = std::min(1.f, std::max(last, t)); last = t; f x = p[0] - t * e[0], y = p[1] - t * e[1], z = p[2] - t * e[2]; far = std::max(far, std::sqrt(x * x + y * y + z * z) * IT[k]); if (far > stop) break;
                const f *S = F + k * D; f w = W[k] * W[k], wn = w * N[k] * N[k];
                for (int g = 0; g < G; g++) { f q = 0; for (int j = GO[g]; j < GO[g + 1]; j++) { f d = S[j] - (FA[j] + t * (FB[j] - FA[j])); q += d * d; } q *= g >= GM ? wn : w; if (q > wm) wm = q; }
            }
            sum += A[m] * wm; if (wm > top) top = wm;
        }
        f v = std::max(far, std::max(1.6f * std::sqrt(sum), .12f * std::sqrt(top))); E[(size_t)a * R + b] = v; if (far > stop) break;
    }
}
