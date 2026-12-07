// 64-bit numerically controlled oscillator and cosine table with linear interpolation.
//
// Design (notes/Soundcard_measurement_apps_survey.md, Section 13.13):
//  - The phase of sample n is A(n) = A0 + n * step modulo 2^64; unsigned arithmetic wraps by definition, so the phase
//    never drifts, and the stimulus and the reference use the same step.
//  - step = round(f / fs * 2^64), computed in double: it carries 53 significant bits, so the frequency is set to about
//    one part in 10^16; whatever the step, the oscillator itself is exact.
//  - The interpolated 4096-entry table keeps spurs near -144 dBc (Table 24 of the notes); nco_cos_sin_exact gives
//    exact values at about ten times the cost.
#pragma once

#include <cmath>
#include <cstdint>

constexpr double kTwoPi = 6.283185307179586476925286766559;
constexpr double kTwoTo64 = 18446744073709551616.0;  // 2^64
constexpr double kTwoTo52 = 4503599627370496.0;      // 2^52

// Step for frequency f at sample rate fs; requires 0 <= f < fs / 2.
inline uint64_t nco_step(double f, double fs) {
    double x = f / fs;                       // below 0.5, so x * 2^64 < 2^63 fits in a signed 64-bit integer
    return static_cast<uint64_t>(std::llround(x * kTwoTo64));
}

// Phase of sample n, as a fraction of a cycle scaled to 2^64.
inline uint64_t nco_phase(uint64_t a0, uint64_t step, uint64_t n) { return a0 + n * step; }

// Phase in radians, [0, 2 pi).
inline double nco_radians(uint64_t a) { return static_cast<double>(a) * (kTwoPi / kTwoTo64); }

struct CosTable {
    double v[4097];  // v[i] = cos(2 pi i / 4096); one guard entry for interpolation
};

inline void cos_table_init(CosTable* t) {
    for (int i = 0; i <= 4096; ++i) t->v[i] = std::cos(kTwoPi * i / 4096.0);
}

// Cosine and sine of phase a: the top 12 bits select an entry, the next 52 bits interpolate to the next entry.
inline void nco_cos_sin(const CosTable* t, uint64_t a, double* c, double* s) {
    uint64_t i = a >> 52;
    double frac = static_cast<double>(a & ((uint64_t{1} << 52) - 1)) * (1.0 / kTwoTo52);
    *c = t->v[i] + frac * (t->v[i + 1] - t->v[i]);
    uint64_t j = (i - 1024) & 4095;  // sin(phi) = cos(phi - pi/2)
    *s = t->v[j] + frac * (t->v[j + 1] - t->v[j]);
}

// Exact cosine and sine of phase a.
inline void nco_cos_sin_exact(uint64_t a, double* c, double* s) {
    double phi = nco_radians(a);
    *c = std::cos(phi);
    *s = std::sin(phi);
}
