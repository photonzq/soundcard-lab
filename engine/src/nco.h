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

// Keep phase in the original 64-bit accumulator. Only its projection onto the unit circle
// is recurrent. Re-anchor at most 1024 samples apart, and immediately on a phase jump.
// A varying step (e.g. feedback following a swept tone) uses the exact projection until
// two consecutive increments agree, avoiding a second sin/cos pair on every sample.
constexpr uint32_t kNcoReload = 1024;

struct NcoRotator {
    uint64_t theta, step;
    double c, s, wc, ws;
    uint32_t left;
    enum State : uint8_t { EMPTY, HAVE_PHASE, HAVE_DELTA, ROTATING } state;
};

inline void nco_rotator_reset(NcoRotator* r) { *r = {}; }

// Form the step from the nearest quarter turn. In particular a small negative step
// must not round to a full turn before taking its sine. Axis-aligned steps are exact.
inline void nco_rotation_step(uint64_t step, double* wc, double* ws) {
    const uint64_t quadrant = (step + (uint64_t{1} << 61)) >> 62;
    const auto remainder = static_cast<int64_t>(step - (quadrant << 62));
    const double angle = static_cast<double>(remainder) * (kTwoPi / kTwoTo64);
    const double c = std::cos(angle), s = std::sin(angle);
    switch (quadrant) {
    case 0: *wc = c;  *ws = s;  break;
    case 1: *wc = -s; *ws = c;  break;
    case 2: *wc = -c; *ws = -s; break;
    default: *wc = s; *ws = -c; break;
    }
}

inline void nco_cos_sin_rotating(NcoRotator* r, uint64_t a, double* c, double* s) {
    const uint64_t delta = a - r->theta;  // modulo one turn, including wraparound
    if (r->left && delta == r->step) {
        const double next = r->c * r->wc - r->s * r->ws;
        r->s = r->s * r->wc + r->c * r->ws;
        r->c = next;
        --r->left;
    } else {
        nco_cos_sin_exact(a, &r->c, &r->s);
        if (r->state >= NcoRotator::HAVE_DELTA && delta == r->step) {
            // left == 0 can also mean a periodic reload. Reuse the step across reloads.
            if (r->state != NcoRotator::ROTATING) {
                nco_rotation_step(delta, &r->wc, &r->ws);
                r->state = NcoRotator::ROTATING;
            }
            r->left = kNcoReload - 1;
        } else {
            r->step = delta;
            r->state = r->state == NcoRotator::EMPTY ? NcoRotator::HAVE_PHASE : NcoRotator::HAVE_DELTA;
            r->left = 0;
        }
    }
    r->theta = a;
    *c = r->c;
    *s = r->s;
}
