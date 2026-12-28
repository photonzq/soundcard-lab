// Shared by the stepped FRA pilot and the gateway's noise-burst measurement.
//
// The sub-sample part of a delay from the slope of the cross-spectrum's phase. The estimator, its derivation and its
// scatter against the pilot's length are in framework_plan.md, Section 24.6 ("Fractional alignment of a stepped-sine
// run and the length of its pilot"); the steps are repeated here next to the code that does them.
//
// Why the phase is a straight line: a delay of d frames (d need not be whole) multiplies bin k of a DFT of length n by
// exp(-i 2 pi k d / n) (the DFT's shift theorem), so the cross-spectrum S[k] = conj(X[k]) Y[k] of a reference x
// and a copy y delayed by d has the phase -2 pi k d / n plus whatever phase the path itself adds. With
// d = lag + frac, lag the whole frames already found from the correlation peak and |frac| <= 1/2, multiplying S[k]
// by exp(+i 2 pi k lag / n) leaves phi[k] = -2 pi k frac / n: a line through the origin in k whose slope
// a = -2 pi frac / n gives frac.
#pragma once

#include <cmath>
#include <complex>
#include <cstddef>
#include <cstdint>
#include <vector>

// The fraction of a frame beyond the integer `lag` from the cross-spectrum S (bins 0 .. n/2 of an rfft of length n):
// With the integer lag and any polarity inversion removed, the phase is -2 pi k frac / n, which cannot wrap
// for |frac| <= 0.5. Fit a least-squares slope through the origin over the bins whose magnitude is at least
// `rel` of the largest, weighted by the magnitude.
// False if fewer than 8 bins qualify or the slope lies beyond half a frame.
//
// Why no unwrapping is needed: the bins run to k = n/2, so |phi[k]| = 2 pi k |frac| / n <= pi |frac| <= pi/2 for
// |frac| <= 1/2, and atan2's principal value in (-pi, pi] already is the true phase. A path whose own phase turns by
// more than pi/2 inside the band breaks this assumption; the residual phase of such a path is what Section 24.6
// calls the bias that a single scalar delay cannot remove.
//
// The threshold `rel` (both callers, engine/src/xcorr.cpp for the FRA's pilot and gateway/src/delta_est.cpp, pass
// 0.1: Section 24.6's "bins below 10 percent of the largest cross-spectrum magnitude" are skipped) keeps out bins
// where the reference has little energy and the phase is mostly noise. The minimum of 8 bins and the half-frame
// bound are the fallback rule of Section 24.6: with fewer bins, or a slope that would put the fraction beyond half a
// frame (which the integer lag should already have absorbed), the callers keep their parabolic interpolation of the
// correlation peak instead. The count of 8 is a design choice.
inline bool delta_phase_slope_fraction(const std::vector<std::complex<double>>& S, int64_t lag, size_t n, double rel,
                                double* frac, bool inverted = false) {
    constexpr double kPi = 3.14159265358979323846;
    const size_t nb = S.size();
    if (nb == 0) return false;
    std::vector<std::complex<double>> R(nb);
    std::vector<double> mag(nb);
    double mmax = 0.0;
    for (size_t k = 0; k < nb; ++k) {
        // Undo the integer delay and reverse the sign of an inverted cross-spectrum. Its pi offset
        // would otherwise put the principal phase near +/-pi instead of near zero.
        // The rotation by exp(+i 2 pi k lag / n) is the inverse of the shift theorem's factor exp(-i 2 pi k lag / n)
        // for a delay of `lag` frames, so it advances the copy by exactly those whole frames in the frequency domain.
        const double ang = 2.0 * kPi * static_cast<double>(k) * static_cast<double>(lag) / static_cast<double>(n);
        R[k] = S[k] * std::complex<double>(std::cos(ang), std::sin(ang));
        if (inverted) R[k] = -R[k];
        mag[k] = std::abs(R[k]);
        if (mag[k] > mmax) mmax = mag[k];
    }
    const double floor_mag = rel * mmax;
    size_t used = 0;
    double num = 0.0, den = 0.0;
    // Bin 0 is skipped: its phase is 0 or pi whatever the delay (a real DC term), and with k = 0 it would add nothing
    // to either sum of the fit below anyway.
    for (size_t k = 1; k < nb; ++k) {
        if (!(mag[k] >= floor_mag)) continue;
        ++used;
        const double kk = static_cast<double>(k);
        const double phi = std::atan2(R[k].imag(), R[k].real());
        num += mag[k] * kk * phi;
        den += mag[k] * kk * kk;
    }
    if (used < 8 || !(den > 0)) return false;
    // After removing the integer delay, an unwrapped residual of d samples has phase -2 pi k d/n.
    // The weighted fit through zero minimizes sum |R[k]| (phi[k] - slope*k)^2.
    // Derivation (Section 24.6 writes it in omega_k = 2 pi k / n, which only rescales the slope): with weights
    // w_k = |R[k]|, J(a) = sum_k w_k (phi_k - a k)^2 has dJ/da = -2 sum_k w_k k (phi_k - a k) = 0 at
    // a = (sum_k w_k k phi_k) / (sum_k w_k k^2) = num / den, and d2J/da2 = 2 den > 0 makes it the minimum.
    // Then phi_k = -2 pi k frac / n gives frac = -a n / (2 pi). The weights |R[k]| (not |R[k]|^2) are Section 24.6's
    // choice; they favour the bins where both signals are strong, whose phase scatters least.
    const double slope = num / den;  // radians per bin
    const double f = -slope * static_cast<double>(n) / (2 * kPi);
    if (!(std::fabs(f) <= 0.5)) return false;
    *frac = f;
    return true;
}
