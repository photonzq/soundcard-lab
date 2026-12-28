// The harmonic playback's sum (framework_plan.md, Section 133): Re(sum_{k=1..K} v_k C_k z^k) with C_k = (c[2k-2],
// c[2k-1]) the harmonics' complex amplitudes, z = exp(i phi) at the phase of the moment, and v_k the fade weights,
// w[k - k0] for k >= k0 and 1 below it (k0 = UINT32_MAX: no weights). One Horner chain waits for each step before
// it; four interleaved chains in w = z^4 (Eq. 514) do not, which is 2.7 times faster on the Linux test computer, and
// on x86-64 a copy built for AVX2 and FMA (harmonic_sum_avx2.cpp) is faster again, chosen once at run time on the
// processors and systems that have them. The copies agree to rounding (within 10^-13 of the sum of |C_k| by the
// checks, 2 to 4 x 10^-15 of it measured; below).
//
// The four chains are Eq. 514 (framework_plan.md, Section 133.2) with M = 4: sum_{k=1}^{K} C_k z^k =
// sum_{r=1}^{4} z^r sum_{j>=0} C_{r+4j} w^j with w = z^4, each inner sum by Horner's rule in w, so that the four chains
// of multiplications and additions do not wait for one another. The same split with two chains in x^2 is Boost.Math's
// "second order Horners rule" (Boost 1.86.0, boost/math/tools/detail/polynomial_horner3_8.hpp, line 8, and its
// evaluate_polynomial_c_imp for 8 coefficients, lines 90-106: two chains t[0] and t[1] in x2 = x * x, joined as
// t[0] x + t[1]; Boost Software License, Version 1.0). The figures (plan Section 133.2, Table 331;
// scripts_archive/harmonic_playback/harmonic_bench.cpp, built with g++ 13.3 and -O3 on the Linux test computer's
// Intel Core i7-7567U, for K = 864, 1728 and 2047 over 192 000 frames): one chain 3.30 to 3.38 ns a harmonic, four
// chains 1.22 to 1.26 ns, 2.7 times less, eight chains slower than four (SSE2's sixteen registers no longer hold eight
// chains), and AVX2 with fused multiply-add 0.95 ns, 1.29 times less again. Every method stays within 2 to 4 parts in
// 10^15 of sum_k |C_k| of a long double reference, and dsp_checks (check_harmonic_sum_and_budget) requires each copy,
// and the two copies against each other, to stay below 10^-13 of it. A fused multiply-add rounds once where the
// portable copy rounds twice, so the AVX2 copy's waveform differs from the portable one in its last bits.
#pragma once
#include <cstdint>

// The sum by the copy chosen for this processor.
double harmonic_sum(const double* c, uint32_t K, uint32_t k0, const double* w, double zr, double zi);
// The portable copy (SSE2 on x86-64), and whether the AVX2 and FMA copy is in use; for the checks and the console.
double harmonic_sum_generic(const double* c, uint32_t K, uint32_t k0, const double* w, double zr, double zi);
bool harmonic_sum_uses_avx2();
