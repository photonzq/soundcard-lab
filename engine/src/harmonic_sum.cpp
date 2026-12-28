// The harmonic playback's sum by four interleaved Horner chains (harmonic_sum.h; framework_plan.md, Section 133), and
// the choice, once at start, of the AVX2 and FMA copy on the x86-64 processors and systems that have them.
//
// Why four chains: Horner's rule makes each step wait for the one before (a multiplication and an addition in a row),
// so one chain runs at the latency of that pair, not at the processor's throughput. Independent chains fill the
// waiting time. Plan Section 133.2 timed one, two, four and eight chains on the Linux test computer (Intel Core
// i7-7567U, g++ 13.3, -O3, Table 331): 3.30 to 3.38 ns a harmonic for one chain, 1.22 to 1.26 ns for four, and eight
// slower than four, "since SSE2's sixteen registers no longer hold eight chains". Four is that measured optimum, not a
// derived constant. All of them agree with a long double reference to 2 to 4 parts in 10^15 of the sum of the
// amplitudes (Table 331's last column).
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
//
// Derivation of Eq. 514 for four chains: write k = 4(j - 1) + r with r = 1 .. 4 and j = 1 .. J, J = ceil(K / 4) =
// (K + 3) / 4 in integer arithmetic. Then z^k = z^r (z^4)^(j - 1) = z^r w^(j - 1), and
//   sum_k v_k C_k z^k = sum_r z^r A_r,   A_r = sum_j v C_(4(j-1)+r) w^(j-1),
// each A_r a polynomial in w of degree J - 1 with the coefficients of every fourth harmonic, which Horner's rule
// evaluates from the highest coefficient down: A <- A w + C_(4(j-1)+r) for j = J, J - 1, .., 1. The steps of one
// chain depend on each other; the four chains do not. Only the real part is wanted, Re(z^r A_r) =
// Re(z^r) Re(A_r) - Im(z^r) Im(A_r), which is the last line. The powers z^2, z^3, z^4 come from complex products of
// z with itself (z^2 = z z, z^3 = z^2 z, z^4 = z^2 z^2).
// `plain` is the number of leading groups (j = 1 .. plain) in which every harmonic is at or below K and below k0, so
// neither the test k <= K nor a weight is needed there: floor(min(k0 - 1, K) / 4) groups of four. The groups above it,
// from J down to plain + 1, are done first with the tests, since Horner's rule starts from the highest coefficient.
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
//
// The procedure is Intel's: Intel 64 and IA-32 Architectures Software Developer's Manual, combined volumes, order
// number 325462-093 (https://cdrdv2-public.intel.com/929349/325462-093-sdm-vol-1-2abcd-3abcd-4.pdf), Volume 1:
//   - Section 14.3, "Detection of Intel AVX Instructions", p. 14-15, and Example 14-1, p. 14-16: CPUID.01H:ECX.OSXSAVE
//     [bit 27] = 1 (the system has enabled XGETBV), XGETBV with ECX = 0 and XCR0[2:1] = 11b (the system saves the XMM
//     and YMM state; the mask 06H), and CPUID.01H:ECX.AVX[bit 28] = 1;
//   - Section 14.5.3, "Detection of FMA", pp. 14-24 and 14-25: CPUID.01H:ECX.FMA[bit 12] = 1, with the mask
//     018001000H for OSXSAVE, AVX and FMA together;
//   - Section 14.7.1, "Detection of Intel AVX2", p. 14-31: CPUID.(EAX=07H, ECX=0H):EBX.AVX2[bit 5] = 1.
// The same bits are GCC's names in gcc/config/i386/cpuid.h at tag releases/gcc-14.2.0 (bit_FMA (1 << 12), line 32;
// bit_OSXSAVE (1 << 27), line 40; bit_AVX (1 << 28), line 41; bit_AVX2 (1 << 5), line 81), and GCC's own test of the
// XCR0 mask is XCR_AVX_ENABLED_MASK = XSTATE_SSE | XSTATE_YMM = 0x2 | 0x4 in gcc/common/config/i386/cpuinfo.h at the
// same tag, lines 707-748 (GPL 3 with the GCC Runtime Library Exception). The first CPUID (leaf 0) returns in EAX
// the largest basic leaf the processor supports; leaf 7 is read only when that is at least 7.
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
