// 새 UV 위에 원래 색(텍스처 x 정점 색 x 접힌 곳 그늘)을 다시 그림. gcc -O3 -march=native -ffast-math -shared -fPIC
#include <math.h>
#include <string.h>
static inline float cl(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static void tex(const float *t, int w, int h, float u, float v, float *o) {
  float x = cl(u, 0, 1) * w - .5f, y = cl(v, 0, 1) * h - .5f;
  int x0 = (int)floorf(x), y0 = (int)floorf(y); float fx = x - x0, fy = y - y0;
  int x1 = x0 + 1, y1 = y0 + 1;
  x0 = x0 < 0 ? 0 : x0; y0 = y0 < 0 ? 0 : y0; x1 = x1 >= w ? w - 1 : x1; y1 = y1 >= h ? h - 1 : y1; if (x0 >= w) x0 = w - 1; if (y0 >= h) y0 = h - 1;
  const float *a = t + 3 * (y0 * (long)w + x0), *b = t + 3 * (y0 * (long)w + x1), *c = t + 3 * (y1 * (long)w + x0), *d = t + 3 * (y1 * (long)w + x1);
  for (int k = 0; k < 3; k++) o[k] = (a[k] * (1 - fx) + b[k] * fx) * (1 - fy) + (c[k] * (1 - fx) + d[k] * fx) * fy;
}
// uv: 삼각형마다 새 UV(px) 6, src: 원래 UV 6, col: 색(선형)+ao 12, mat: 삼각형마다 [그늘색 3, aoE, aoS, aoK, 텍스처 번호]
void bake(int W, int H, int n, const float *uv, const float *src, const float *col, const float *mat, const float **tx, const int *tw, const int *th, int ss, float *lit, float *shd, float *cov) {
  for (int i = 0; i < n; i++) {
    const float *p = uv + 6 * i, *q = src + 6 * i, *c = col + 12 * i, *m = mat + 7 * i; int ti = (int)m[6];
    float ax = p[0], ay = p[1], bx = p[2], by = p[3], cx = p[4], cy = p[5], D = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay);
    if (fabsf(D) < 1e-9f) continue;
    int x0 = (int)floorf(fminf(ax, fminf(bx, cx))) - 1, x1 = (int)ceilf(fmaxf(ax, fmaxf(bx, cx))) + 1, y0 = (int)floorf(fminf(ay, fminf(by, cy))) - 1, y1 = (int)ceilf(fmaxf(ay, fmaxf(by, cy))) + 1;
    x0 = x0 < 0 ? 0 : x0; y0 = y0 < 0 ? 0 : y0; x1 = x1 > W ? W : x1; y1 = y1 > H ? H : y1;
    for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) {
      float *L = lit + 3 * (y * (long)W + x), *S = shd + 3 * (y * (long)W + x), *V = cov + y * (long)W + x;
      for (int sy = 0; sy < ss; sy++) for (int sx = 0; sx < ss; sx++) {
        float X = x + (sx + .5f) / ss, Y = y + (sy + .5f) / ss;
        float w1 = ((X - ax) * (cy - ay) - (cx - ax) * (Y - ay)) / D, w2 = ((bx - ax) * (Y - ay) - (X - ax) * (by - ay)) / D, w0 = 1 - w1 - w2;
        if (w0 < -1e-4f || w1 < -1e-4f || w2 < -1e-4f) continue;
        float k[4], t[3] = {1, 1, 1};
        for (int j = 0; j < 4; j++) k[j] = w0 * c[j] + w1 * c[4 + j] + w2 * c[8 + j];
        if (ti >= 0) tex(tx[ti], tw[ti], th[ti], w0 * q[0] + w1 * q[2] + w2 * q[4], w0 * q[1] + w1 * q[3] + w2 * q[5], t);
        float a = cl((k[3] - (m[3] - m[4])) / (2 * m[4] + 1e-6f), 0, 1); a = a * a * (3 - 2 * a); a = 1 - m[5] * (1 - a);
        for (int j = 0; j < 3; j++) { float b = t[j] * k[j]; L[j] += b * (m[j] + (1 - m[j]) * a); S[j] += b * m[j]; }
        *V += 1;
      }
    }
  }
}
