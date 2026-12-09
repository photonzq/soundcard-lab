#include "demod.h"

#include <cmath>

static const double kPi = 3.14159265358979323846;

void demod_reset(Demod* d) {
    *d = {};
}

void demod_add(Demod* d, const float* x, uint32_t stride, uint64_t first, uint64_t n, const DemodRef* ref,
               uint64_t win_start, uint64_t win_len) {
    if (win_len == 0) return;
    const uint64_t a = first > win_start ? first : win_start;
    const uint64_t win_end = win_start + win_len, end = first + n < win_end ? first + n : win_end;
    for (uint64_t i = a; i < end; ++i) {
        double w = 0.5 - 0.5 * std::cos(2.0 * kPi * static_cast<double>(i - win_start) / static_cast<double>(win_len));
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
    const double det = d->cc * d->ss - d->cs * d->cs;
    if (!(det > 1e-8 * d->sum_w * d->sum_w)) {
        // The trace is sum_w. This relative determinant test rejects a nearly rank-one basis,
        // for example at exact Nyquist, where one quadrature cannot be measured.
        *amplitude = 0.0;
        *phase_rad = 0.0;
        return;
    }
    const double c = (d->ss * d->sum_c - d->cs * d->sum_s) / det;
    const double s = (d->cc * d->sum_s - d->cs * d->sum_c) / det;
    *amplitude = std::hypot(s, c);
    *phase_rad = std::atan2(c, s);
}
