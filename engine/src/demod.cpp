#include "demod.h"

#include <cmath>

static const double kPi = 3.14159265358979323846;

void demod_reset(Demod* d) {
    d->sum_c = 0.0;
    d->sum_s = 0.0;
    d->sum_w = 0.0;
    d->frames = 0;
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
        double v = w * x[(i - first) * stride];
        d->sum_c += v * std::cos(phi);
        d->sum_s += v * std::sin(phi);
        d->sum_w += w;
        ++d->frames;
    }
}

void demod_result(const Demod* d, double* amplitude, double* phase_rad) {
    if (d->sum_w <= 0.0) {
        *amplitude = 0.0;
        *phase_rad = 0.0;
        return;
    }
    // x = A sin(phi + theta) = A (sin phi cos theta + cos phi sin theta); over many cycles the weighted means of
    // sin^2 and cos^2 are 1/2 and that of sin cos is 0, so sum_s = (A/2) cos theta sum_w and sum_c = (A/2) sin theta
    // sum_w.
    *amplitude = 2.0 * std::hypot(d->sum_s, d->sum_c) / d->sum_w;
    *phase_rad = std::atan2(d->sum_c, d->sum_s);
}
