// The harmonic playback's sum for AVX2 and FMA (harmonic_sum.h; framework_plan.md, Section 133): the four chains of
// Eq. 514 side by side in one 256-bit register, their real parts in one and their imaginary parts in another. This file
// is built with AVX2 and FMA (engine/CMakeLists.txt) and called only after harmonic_sum.cpp has found them usable, so
// it includes nothing the rest of the engine shares: an inline function compiled here with AVX2 could otherwise be the
// one the linker keeps for every caller.
#include <immintrin.h>

#include <cstdint>

// A group's four harmonics, C_{4(j-1)+1} .. C_{4j}, from eight doubles (re, im pairs) into the lanes' order 1, 3, 2, 4:
// unpacklo of [r1 i1 r2 i2] and [r3 i3 r4 i4] gives [r1 r3 r2 r4], unpackhi [i1 i3 i2 i4]; the lanes keep that order
// throughout, and the powers of z they are multiplied by at the end follow it.
//
// The instructions' semantics, from the Intel 64 and IA-32 Architectures Software Developer's Manual, order number
// 325462-093 (https://cdrdv2-public.intel.com/929349/325462-093-sdm-vol-1-2abcd-3abcd-4.pdf):
//   - VUNPCKLPD, VEX.256 (_mm256_unpacklo_pd), Volume 2B, p. 4-754: DEST[63:0] = SRC1[63:0], DEST[127:64] =
//     SRC2[63:0], DEST[191:128] = SRC1[191:128], DEST[255:192] = SRC2[191:128]. It interleaves within each 128-bit
//     half, which is why the order comes out 1, 3, 2, 4 and not 1, 2, 3, 4. VUNPCKHPD, VEX.256 (_mm256_unpackhi_pd),
//     Volume 2B, p. 4-746, takes the upper element of each half in the same way.
//   - VFMADD...PD (_mm256_fmadd_pd(a, b, c) = a b + c), Volume 2C, pp. 5-207 to 5-213, and VFNMADD...PD
//     (_mm256_fnmadd_pd(a, b, c) = -(a b) + c), Volume 2C, pp. 5-305 to 5-311, each rounded once.
// So one Horner step of the four chains is tr = ar wr + (-(ai wi) + gr) and ti = ar wi + (ai wr + gi), the complex
// product A w plus C of harmonic_sum_generic, with two roundings instead of four; that is why the plan (Section 133.2)
// notes that the AVX2 copy's waveform differs from the generic copy's in its last bits.
double harmonic_sum_avx2(const double* c, uint32_t K, uint32_t k0, const double* w, double zr, double zi) {
    if (K == 0) return 0.0;
    const double z2r = zr * zr - zi * zi, z2i = 2.0 * zr * zi;
    const double z3r = z2r * zr - z2i * zi, z3i = z2r * zi + z2i * zr;
    const double z4r = z2r * z2r - z2i * z2i, z4i = 2.0 * z2r * z2i;
    const __m256d wr = _mm256_set1_pd(z4r), wi = _mm256_set1_pd(z4i);
    __m256d ar = _mm256_setzero_pd(), ai = _mm256_setzero_pd();
    const uint32_t J = (K + 3) / 4;
    const uint32_t plain = (k0 - 1 < K ? k0 - 1 : K) / 4;
    // The lane order 1, 3, 2, 4 that the unpack instructions produce (see above), for the groups whose coefficients
    // are picked one by one, so that both loops leave every chain in the same lane.
    static const uint32_t lane_r[4] = {0, 2, 1, 3};  // lane l holds chain lane_r[l] + 1
    for (uint32_t j = J; j > plain; --j) {
        double cr[4], ci[4];
        for (uint32_t l = 0; l < 4; ++l) {
            const uint32_t k = 4 * (j - 1) + lane_r[l] + 1;
            cr[l] = ci[l] = 0.0;
            if (k <= K) {
                const double v = k >= k0 ? w[k - k0] : 1.0;
                cr[l] = v * c[2 * (k - 1)];
                ci[l] = v * c[2 * (k - 1) + 1];
            }
        }
        const __m256d gr = _mm256_loadu_pd(cr), gi = _mm256_loadu_pd(ci);
        const __m256d tr = _mm256_fmadd_pd(ar, wr, _mm256_fnmadd_pd(ai, wi, gr));
        const __m256d ti = _mm256_fmadd_pd(ar, wi, _mm256_fmadd_pd(ai, wr, gi));
        ar = tr;
        ai = ti;
    }
    for (uint32_t j = plain; j >= 1; --j) {
        const double* g = c + 8 * (j - 1);
        const __m256d v0 = _mm256_loadu_pd(g), v1 = _mm256_loadu_pd(g + 4);
        const __m256d gr = _mm256_unpacklo_pd(v0, v1), gi = _mm256_unpackhi_pd(v0, v1);
        const __m256d tr = _mm256_fmadd_pd(ar, wr, _mm256_fnmadd_pd(ai, wi, gr));
        const __m256d ti = _mm256_fmadd_pd(ar, wi, _mm256_fmadd_pd(ai, wr, gi));
        ar = tr;
        ai = ti;
    }
    // Re(sum_r z^r A_r), the lanes in the order 1, 3, 2, 4
    const __m256d pr = _mm256_setr_pd(zr, z3r, z2r, z4r), pi = _mm256_setr_pd(zi, z3i, z2i, z4i);
    const __m256d re = _mm256_fnmadd_pd(ai, pi, _mm256_mul_pd(ar, pr));
    double out[4];
    _mm256_storeu_pd(out, re);
    return (out[0] + out[2]) + (out[1] + out[3]);
}
