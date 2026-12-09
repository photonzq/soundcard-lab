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
    // For x = A sin(phi + theta), x (sin(phi) + i cos(phi)) = (A/2) [exp(i theta) - exp(-i(2 phi + theta))].
    // When the Hann window averages the second term away, 2 (sum_s + i sum_c) / sum_w gives A exp(i theta).
    // The residual image is at twice the tone frequency modulo fs. Near DC or Nyquist it is close to baseband,
    // so the amplitude and phase can depend on the starting phase even when the window contains many tone cycles.
    *amplitude = 2.0 * std::hypot(d->sum_s, d->sum_c) / d->sum_w;
    *phase_rad = std::atan2(d->sum_c, d->sum_s);
}
