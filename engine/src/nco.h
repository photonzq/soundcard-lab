// 64-bit numerically controlled oscillator and cosine table with linear interpolation.
//
// Design (notes/Soundcard_measurement_apps_survey.md, Section 13.13):
//  - The phase of sample n is A(n) = A0 + n * step modulo 2^64; unsigned arithmetic wraps by definition, so the phase
//    never drifts, and the stimulus and the reference use the same step. The wrap is guaranteed by the language:
//    "Unsigned integers shall obey the laws of arithmetic modulo 2^n" (ISO/IEC 14882:2017, [basic.fundamental]
//    paragraph 4; working draft N4659, https://timsong-cpp.github.io/cppwp/n4659/basic.fundamental). A 2^64 phase is
//    therefore one full cycle and an overflow of the accumulator is exactly a wrap of the phase by 2 pi.
//  - This is the phase accumulator of direct digital synthesis (DDS). Its "tuning equation" is
//    f_o = M f_c / 2^n (Analog Devices, Tutorial MT-085, "Fundamentals of Direct Digital Synthesis (DDS)",
//    Rev. 0, 10/08, Eq. 1 and Figure 3, "Digital Phase Wheel", p. 3; the copy read is
//    notes/sources/software_stack/dds/ADI_MT-085_DDS.pdf). In the symbols of this file M = step (the "delta phase"
//    word), f_c = fs (the sample clock) and n = 64 (the accumulator's width), so f = step fs / 2^64, which nco_step
//    inverts.
//  - step = round(f / fs * 2^64), computed in double: it carries 53 significant bits, so the frequency is set to about
//    one part in 10^16 (2^-53 = 1.1e-16 of itself); whatever the step, the oscillator itself is exact, because the
//    integer recurrence A(n + 1) = A(n) + step has no rounding at all.
//  - The interpolated 4096-entry table keeps spurs near -144 dBc (Table 24 of the notes, -144.5 dBc measured);
//    nco_cos_sin_exact gives exact values at about ten times the cost. The number follows from the error of linear
//    interpolation. With table spacing h = 2 pi / 4096 and u in [0, 1) the fraction between two entries, the
//    interpolated cosine errs by e(phi) = (h^2 / 2) u (1 - u) cos(phi) to leading order (the remainder of linear
//    interpolation, -f''(phi) h^2 u (1 - u) / 2 with f'' = -cos). Its largest value is h^2 / 8 = 2.94e-7 (-130.6 dB;
//    the survey's Eq. 32). Expanding u (1 - u) = 1/6 - sum_{k >= 1} cos(2 pi k u) / (pi^2 k^2) splits it into a gain
//    error h^2 / 12 = 1.96e-7 (the "amplitude bias" 2.0e-7 of Table 24, which is not a spur) and, from k = 1, a line of
//    amplitude h^2 / (2 pi^2) multiplying cos(phi): two spurs of amplitude h^2 / (4 pi^2) = 1 / 4096^2 = 5.96e-8, which
//    is 20 log10(5.96e-8) = -144.5 dBc, at the harmonics 4095 and 4097 of the tone, folded into the band.
#pragma once

#include <cmath>
#include <cstdint>

// 2 pi to 31 significant digits (more than double holds; the compiler rounds it to the nearest double).
constexpr double kTwoPi = 6.283185307179586476925286766559;
constexpr double kTwoTo64 = 18446744073709551616.0;  // 2^64
constexpr double kTwoTo52 = 4503599627370496.0;      // 2^52

// Step for frequency f at sample rate fs; requires 0 <= f < fs / 2.
// The tuning equation f = step fs / 2^64 (MT-085, Eq. 1, see above) solved for the step and rounded to the nearest
// integer. f / fs is formed first so that the product with 2^64 (an exact power of two, which only shifts the
// exponent) adds no rounding; std::llround then rounds half away from zero. The restriction f < fs / 2 keeps
// x * 2^64 below 2^63, the largest value a long long (the return type of llround) can hold; the cast to uint64_t is
// then exact. A frequency at or above fs / 2 would overflow llround, whose result is then unspecified.
inline uint64_t nco_step(double f, double fs) {
    double x = f / fs;                       // below 0.5, so x * 2^64 < 2^63 fits in a signed 64-bit integer
    return static_cast<uint64_t>(std::llround(x * kTwoTo64));
}

// Phase of sample n, as a fraction of a cycle scaled to 2^64.
inline uint64_t nco_phase(uint64_t a0, uint64_t step, uint64_t n) { return a0 + n * step; }

// Phase in radians, [0, 2 pi).
// The conversion of a to double rounds it to 53 significant bits, an error of at most 2^-53 of the phase, that is at
// most 2 pi 2^-53 = 7e-16 rad; a phase just under 2^64 can round up to exactly 2^64 and so give 2 pi itself, which
// sin and cos treat as 0, so the half-open interval is exact only up to that rounding.
inline double nco_radians(uint64_t a) { return static_cast<double>(a) * (kTwoPi / kTwoTo64); }

// 4096 = 2^12 entries per cycle, so that the top 12 bits of the 64-bit phase address the table directly (a >> 52) and
// the quarter turn needed for the sine is exactly 1024 entries; the size, with linear interpolation, sets the spurs at
// -144.5 dBc (header; survey Table 24, where the 65 536-entry plain table reached only -96.3 dBc).
struct CosTable {
    double v[4097];  // v[i] = cos(2 pi i / 4096); one guard entry for interpolation
};

inline void cos_table_init(CosTable* t) {
    for (int i = 0; i <= 4096; ++i) t->v[i] = std::cos(kTwoPi * i / 4096.0);
}

// Cosine and sine of phase a: the top 12 bits select an entry, the next 52 bits interpolate to the next entry.
// The 52 low bits fit the 53-bit significand of a double, so frac = (low bits) / 2^52 is exact. The sine reuses the
// same fraction: 1024 entries are exactly a quarter cycle, so phi - pi/2 has the same position between entries as phi
// and only the entry index moves; the mask & 4095 wraps i - 1024 (unsigned, modulo 2^64) back into 0 .. 4095. The
// guard entry v[4096] = cos(2 pi) = v[0] lets index 4095 interpolate towards it without a second mask.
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
//
// The recurrence is the complex rotation (c + i s)(wc + i ws) = (c wc - s ws) + i (s wc + c ws), with
// wc + i ws = exp(i 2 pi step / 2^64): one complex product per sample instead of a sine and a cosine. Each product
// rounds its two results to double, adding an error of a few times 2^-53 = 1.1e-16 to the phasor's magnitude and
// angle; the errors accumulate over the products, at most linearly with their number, so after k products the phasor
// can be off by about k times a few 1e-16. Recomputing c and s exactly from the integer phase (nco_cos_sin_exact)
// every kNcoReload samples bounds k: with 1024 the largest complex error measured over 1.2 million test phases was
// 1.64e-13 (notes/framework/performance_review.md, "Lock-in"; framework_plan.md, Section 22). 1024 is a design
// choice that trades that bound against the cost of one exact sine and cosine per 1024 samples. The same recurrence
// is GNU Radio's gr::blocks::rotator::rotate
// (gr-blocks/include/gnuradio/blocks/rotator.h, tag v3.10.11.0, lines 36 to 48; GPL-3.0-or-later), which, unlike
// this one, only renormalises the phasor's magnitude every 512 samples and so lets its phase error grow; here the
// re-anchor to the exact 64-bit phase removes the magnitude and the phase error together.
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
//
// How: a quarter turn is 2^62 phase units. quadrant = (step + 2^61) >> 62 rounds step / 2^62 to the nearest whole
// quarter and is always 0, 1, 2 or 3: a step within an eighth of a turn below a full turn makes the 64-bit sum wrap
// to a small value and so gives quadrant 0, its nearest quarter being the full turn. remainder = step - quadrant 2^62,
// read as a signed integer, lies in [-2^61, 2^61), at most an eighth of a turn either way. Only this small remainder
// is converted to an angle, so its sine and cosine keep full relative precision, and the exact quarter turns are
// applied by swapping and negating: exp(i (q pi/2 + r)) = i^q exp(i r). Example: a step of -5 (2^64 - 5 unsigned)
// would, converted directly, round to 2^64, an angle of 2 pi whose sine is -2.4e-16 instead of -1.7e-18; here it gives
// quadrant 0 and remainder -5. A step that is an exact multiple of 2^62 has remainder 0, so c = 1, s = 0 and the
// rotation is exactly one of 1, i, -1, -i.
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

// The states: EMPTY (no phase seen), HAVE_PHASE (one phase seen, no increment yet), HAVE_DELTA (an increment seen
// once) and ROTATING (the same increment seen twice in a row, so the rotation factor wc + i ws is formed and the
// recurrence runs). Any change of the increment, a phase jump included, falls back to the exact values at once and
// re-learns the increment; the exact path costs one sine and cosine, the rotating path one complex product.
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
