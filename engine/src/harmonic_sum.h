// The harmonic playback's sum (framework_plan.md, Section 133): Re(sum_{k=1..K} v_k C_k z^k) with C_k = (c[2k-2],
// c[2k-1]) the harmonics' complex amplitudes, z = exp(i phi) at the phase of the moment, and v_k the fade weights,
// w[k - k0] for k >= k0 and 1 below it (k0 = UINT32_MAX: no weights). One Horner chain waits for each step before
// it; four interleaved chains in w = z^4 (Eq. 514) do not, which is 2.7 times faster on the Linux test computer, and
// on x86-64 a copy built for AVX2 and FMA (harmonic_sum_avx2.cpp) is faster again, chosen once at run time on the
// processors and systems that have them. The copies agree to rounding (about 1e-14 of the sum of |C_k|).
#pragma once
#include <cstdint>

// The sum by the copy chosen for this processor.
double harmonic_sum(const double* c, uint32_t K, uint32_t k0, const double* w, double zr, double zi);
// The portable copy (SSE2 on x86-64), and whether the AVX2 and FMA copy is in use; for the checks and the console.
double harmonic_sum_generic(const double* c, uint32_t K, uint32_t k0, const double* w, double zr, double zi);
bool harmonic_sum_uses_avx2();
