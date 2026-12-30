/* Fuzzy entropy (m = 2, exponent 2) of one window. exp(-v^2) is taken as
   (1 - v^2/256)^256 so the compiler can vectorise the pair loop. */
#include <math.h>
#include <stdlib.h>
#define MAXN 1024

static double phi(float t[3][MAXN], int n, int m) {
    double total = 0.0;
    for (int k = 1; k < n; k++) {
        float acc = 0.0f;
        for (int i = 0; i < n - k; i++) {
            float v = fabsf(t[0][i] - t[0][i + k]);
            float u = fabsf(t[1][i] - t[1][i + k]);
            v = v > u ? v : u;
            if (m == 3) {
                u = fabsf(t[2][i] - t[2][i + k]);
                v = v > u ? v : u;
            }
            float e = 1.0f - v * v * (1.0f / 256);
            e = e > 0 ? e : 0;
            e *= e; e *= e; e *= e; e *= e;
            e *= e; e *= e; e *= e; e *= e;
            acc += e;
        }
        total += acc;
    }
    return total / (n * (n - 1) / 2.0);
}

double fuzzy_entropy(const float *x, int size, float r) {
    float t[3][MAXN];
    int n = size - 2;
    double out[2];
    for (int p = 0; p < 2; p++) {
        int m = p + 2;
        for (int i = 0; i < n; i++) {
            float mean = 0;
            for (int j = 0; j < m; j++) mean += x[i + j];
            mean /= m;
            for (int j = 0; j < m; j++) t[j][i] = (x[i + j] - mean) / r;
        }
        out[p] = phi(t, n, m);
    }
    return log(out[0] + 1e-12) - log(out[1] + 1e-12);
}

/* one value per window of w samples, every step samples, r = 0.2 * window SD */
void fuzzy_entropy_windows(const float *x, int w, int step, int n, float *out) {
    #pragma omp parallel for schedule(dynamic, 64)
    for (int k = 0; k < n; k++) {
        const float *s = x + (size_t)k * step;
        double mean = 0, var = 0;
        for (int i = 0; i < w; i++) mean += s[i];
        mean /= w;
        for (int i = 0; i < w; i++) var += (s[i] - mean) * (s[i] - mean);
        out[k] = (float)fuzzy_entropy(s, w, (float)(0.2 * sqrt(var / w) + 1e-6));
    }
}
