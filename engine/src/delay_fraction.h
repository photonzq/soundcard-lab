// Shared by the stepped FRA pilot and the gateway's noise-burst measurement.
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
        const double ang = 2.0 * kPi * static_cast<double>(k) * static_cast<double>(lag) / static_cast<double>(n);
        R[k] = S[k] * std::complex<double>(std::cos(ang), std::sin(ang));
        if (inverted) R[k] = -R[k];
        mag[k] = std::abs(R[k]);
        if (mag[k] > mmax) mmax = mag[k];
    }
    const double floor_mag = rel * mmax;
    size_t used = 0;
    double num = 0.0, den = 0.0;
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
    const double slope = num / den;  // radians per bin
    const double f = -slope * static_cast<double>(n) / (2 * kPi);
    if (!(std::fabs(f) <= 0.5)) return false;
    *frac = f;
    return true;
}
