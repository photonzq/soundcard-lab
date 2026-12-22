// The harmonic playback's sum by four interleaved Horner chains (harmonic_sum.h; framework_plan.md, Section 133), and
// the choice, once at start, of the AVX2 and FMA copy on the x86-64 processors and systems that have them.
#include "harmonic_sum.h"

#if defined(SCM_HARMONIC_AVX2) && defined(_MSC_VER)
#include <intrin.h>
#endif

#if defined(SCM_HARMONIC_AVX2)
double harmonic_sum_avx2(const double* c, uint32_t K, uint32_t k0, const double* w, double zr, double zi);
#endif

// sum_k v_k C_k z^k = sum_{r=1..4} z^r A_r, A_r = sum_j v C_{r+4j} w^j with w = z^4 (Eq. 514): harmonic
// k = 4(j - 1) + r of group j goes to chain r, and each chain steps by Horner's rule in w, independently of the
// others. The groups that hold a harmonic above K or a weighted one go first, with their coefficients picked one by
// one; the rest need neither.
double harmonic_sum_generic(const double* c, uint32_t K, uint32_t k0, const double* w, double zr, double zi) {
    if (K == 0) return 0.0;
    const double z2r = zr * zr - zi * zi, z2i = 2.0 * zr * zi;
    const double z3r = z2r * zr - z2i * zi, z3i = z2r * zi + z2i * zr;
    const double z4r = z2r * z2r - z2i * z2i, z4i = 2.0 * z2r * z2i;
    double ar[4] = {0.0, 0.0, 0.0, 0.0}, ai[4] = {0.0, 0.0, 0.0, 0.0};
    const uint32_t J = (K + 3) / 4;
    // groups 1 .. plain: every harmonic at or below K, none weighted
    const uint32_t plain = (k0 - 1 < K ? k0 - 1 : K) / 4;
    for (uint32_t j = J; j > plain; --j) {
        for (uint32_t r = 0; r < 4; ++r) {
            const uint32_t k = 4 * (j - 1) + r + 1;
            double cr = 0.0, ci = 0.0;
            if (k <= K) {
                const double v = k >= k0 ? w[k - k0] : 1.0;
                cr = v * c[2 * (k - 1)];
                ci = v * c[2 * (k - 1) + 1];
            }
            const double tr = ar[r] * z4r - ai[r] * z4i + cr, ti = ar[r] * z4i + ai[r] * z4r + ci;
            ar[r] = tr;
            ai[r] = ti;
        }
    }
    for (uint32_t j = plain; j >= 1; --j) {
        const double* g = c + 8 * (j - 1);  // C_{4(j-1)+1} .. C_{4j}
        for (uint32_t r = 0; r < 4; ++r) {
            const double tr = ar[r] * z4r - ai[r] * z4i + g[2 * r], ti = ar[r] * z4i + ai[r] * z4r + g[2 * r + 1];
            ar[r] = tr;
            ai[r] = ti;
        }
    }
    return (ar[0] * zr - ai[0] * zi) + (ar[1] * z2r - ai[1] * z2i) + (ar[2] * z3r - ai[2] * z3i) +
           (ar[3] * z4r - ai[3] * z4i);
}

#if defined(SCM_HARMONIC_AVX2)
// AVX2 and FMA in the processor and their registers saved by the system (XGETBV), as the compilers' own checks test.
static bool avx2_fma_usable() {
#if defined(_MSC_VER)
    int r[4];
    __cpuid(r, 0);
    if (r[0] < 7) return false;
    __cpuid(r, 1);
    const bool fma = (r[2] & (1 << 12)) != 0, osxsave = (r[2] & (1 << 27)) != 0, avx = (r[2] & (1 << 28)) != 0;
    if (!fma || !osxsave || !avx || (_xgetbv(0) & 6) != 6) return false;
    __cpuidex(r, 7, 0);
    return (r[1] & (1 << 5)) != 0;
#else
    __builtin_cpu_init();
    return __builtin_cpu_supports("avx2") && __builtin_cpu_supports("fma");
#endif
}
#endif

using SumFn = double (*)(const double*, uint32_t, uint32_t, const double*, double, double);

static SumFn pick() {
#if defined(SCM_HARMONIC_AVX2)
    if (avx2_fma_usable()) return harmonic_sum_avx2;
#endif
    return harmonic_sum_generic;
}

static const SumFn g_sum = pick();

double harmonic_sum(const double* c, uint32_t K, uint32_t k0, const double* w, double zr, double zi) {
    return g_sum(c, K, k0, w, zr, zi);
}

bool harmonic_sum_uses_avx2() { return g_sum != harmonic_sum_generic; }
