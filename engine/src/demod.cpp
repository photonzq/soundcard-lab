#include "demod.h"

#include <cmath>

// pi to 21 significant digits, more than a double holds; the literal rounds to the double nearest pi.
static const double kPi = 3.14159265358979323846;

void demod_reset(Demod* d) {
    *d = {};
}

void demod_add(Demod* d, const float* x, uint32_t stride, uint64_t first, uint64_t n, const DemodRef* ref,
               uint64_t win_start, uint64_t win_len) {
    if (win_len == 0) return;
    const uint64_t a = first > win_start ? first : win_start;
    const uint64_t win_end = win_start + win_len, end = first + n < win_end ? first + n : win_end;
    // Only the part of [first, first + n) that lies inside the window [win_start, win_start + win_len) is summed, so a
    // window can be filled piece by piece from successive packets and the sums do not depend on how it was cut.
    for (uint64_t i = a; i < end; ++i) {
        // The Hann window in its periodic ("DFT-even") form, w[k] = 0.5 - 0.5 cos(2 pi k / N) for k = 0 .. N - 1 with
        // N = win_len: w[0] = 0 and the window would reach 0 again at k = N, one frame after its end. It is the window
        // SciPy returns for hann(N, sym=False) (SciPy v1.18.1, scipy/signal/windows/_windows.py: hann returns
        // general_hamming(M, 0.5) on line 876; general_hamming, defined on line 1028, calls _general_cosine_impl on
        // line 1118; that function, lines 55-65, sums 0.5 + 0.5 cos over N + 1 points from -pi to pi, and _extend and
        // _truncate, lines 30-43, drop the last point; BSD-3-Clause licence).
        double w = 0.5 - 0.5 * std::cos(2.0 * kPi * static_cast<double>(i - win_start) / static_cast<double>(win_len));
        // The reference phase of frame i as a 64-bit fraction of a cycle (demod.h): the unsigned products and sums
        // wrap modulo 2^64, which is exactly a whole number of cycles, so the phase is exact at any index however far
        // from index0. 18446744073709551616 = 2^64, so p * 2 pi / 2^64 is the phase in radians in [0, 2 pi).
        uint64_t p = ref->phase0 + (i - ref->index0) * ref->step;  // modulo 2^64, like the oscillator
        double phi = static_cast<double>(p) * (2.0 * kPi / 18446744073709551616.0) + ref->extra_rad;
        const double c = std::cos(phi), s = std::sin(phi);
        double v = w * x[(i - first) * stride];
        d->sum_c += v * c;
        d->sum_s += v * s;
        d->cc += w * c * c;
        d->ss += w * s * s;
        d->cs += w * c * s;
        d->sum_w += w;
        ++d->frames;
    }
}

void demod_result(const Demod* d, double* amplitude, double* phase_rad) {
    // Fit x = C cos(phi) + S sin(phi) with the same Hann weights used for the projections.
    // The normal equations have rows (cc, cs) and (cs, ss), with right-hand side (sum_c, sum_s).
    // Solving the two equations accounts for the image at 2 phi, including when it aliases near DC.
    //
    // The derivation, a weighted linear least-squares fit with the two basis functions c = cos(phi), s = sin(phi):
    // minimising E = sum w (x - C c - S s)^2 over C and S, dE/dC = 0 and dE/dS = 0 give
    //   [ sum w c^2   sum w c s ] [C]   [ sum w x c ]          [ cc  cs ] [C]   [ sum_c ]
    //   [ sum w c s   sum w s^2 ] [S] = [ sum w x s ],  that is [ cs  ss ] [S] = [ sum_s ],
    // solved below by Cramer's rule: C = (ss sum_c - cs sum_s) / det and S = (cc sum_s - cs sum_c) / det with
    // det = cc ss - cs^2. The simpler projection 2 (sum_s + i sum_c) / sum_w, which the code used before, assumes
    // that cc = ss = sum_w / 2 and cs = 0, that is that the window averages cos(2 phi) and sin(2 phi) to zero; that
    // fails when the tone lies near 0 Hz or near fs/2, where 2 phi aliases close to 0 Hz and the window cannot remove
    // it, and the projection's result then depends on the tone's starting phase. The Gram matrix takes the image into
    // account exactly, whatever the window's length.
    const double det = d->cc * d->ss - d->cs * d->cs;
    // The test is relative to the scale of the sums: the trace cc + ss = sum w (c^2 + s^2) = sum_w, and for a
    // symmetric positive semi-definite 2 x 2 matrix with eigenvalues l1 >= l2 >= 0, det / trace^2 =
    // l1 l2 / (l1 + l2)^2, which is 1/4 for a balanced basis (cc = ss, cs = 0) and about l2 / l1, the inverse of the
    // condition number, when it is small. The bound 1e-8 therefore refuses a fit whose condition number exceeds about
    // 1e8, where the solution would amplify the rounding of the sums (relative 1e-16 in double) to 1e-8 and beyond.
    // The value is a design choice (commit d29aa9f0, which introduced the fit).
    if (!(det > 1e-8 * d->sum_w * d->sum_w)) {
        // The trace is sum_w. This relative determinant test rejects a nearly rank-one basis,
        // for example at exact Nyquist, where one quadrature cannot be measured.
        // At exactly fs/2 the phase advances by pi per frame, so cos(phi) and sin(phi) both alternate in sign with
        // the same pattern (-1)^k: the two basis functions are proportional, det = 0, and only one combination of C
        // and S can be measured.
        *amplitude = 0.0;
        *phase_rad = 0.0;
        return;
    }
    const double c = (d->ss * d->sum_c - d->cs * d->sum_s) / det;
    const double s = (d->cc * d->sum_s - d->cs * d->sum_c) / det;
    // C cos(phi) + S sin(phi) = A sin(phi + theta) = A cos(theta) sin(phi) + A sin(theta) cos(phi), so
    // S = A cos(theta) and C = A sin(theta): A = hypot(S, C), the peak amplitude, and theta = atan2(C, S).
    *amplitude = std::hypot(s, c);
    *phase_rad = std::atan2(c, s);
}
