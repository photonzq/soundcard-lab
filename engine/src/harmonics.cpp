#include "harmonics.h"

#include <cmath>
#include <cstring>

namespace {
constexpr double kPi = 3.14159265358979323846;
constexpr double kTwoTo64 = 18446744073709551616.0;  // 2^64
constexpr uint32_t B = kHarmonicsBasis;              // the stride of the Gram matrix's rows

// The harmonics below 0.49 fs at f / fs = r, at most k_max.
uint32_t harmonics_below_limit(double r, uint32_t k_max) {
    uint32_t K = 0;
    while (K < k_max && static_cast<double>(K + 1) * r < kHarmonicsLimit) ++K;
    return K;
}
}  // namespace

const char* harmonics_plan(uint64_t step, uint64_t n, uint32_t k_max, HarmonicsWindow window, uint32_t* harmonics,
                           uint64_t* frames, uint64_t* periods) {
    *harmonics = 0;
    *frames = 0;
    *periods = 0;
    if (k_max == 0 || k_max > kHarmonicsMax) k_max = kHarmonicsMax;
    const double r = static_cast<double>(step) / kTwoTo64;  // f / fs
    if (step == 0 || step >= (uint64_t{1} << 63) || !(r < kHarmonicsLimit)) return "f not in (0, 0.49 fs)";
    // The periods the range holds. f / fs carries the 64-bit step's rounding (a part in 10^16), so a range of exactly m
    // periods can come out a hair short of m: within 1e-9 of a period it counts as m.
    const double cycles = static_cast<double>(n) * r + 1e-9;
    if (!(cycles >= 2.0)) return "fewer than two periods";
    *harmonics = harmonics_below_limit(r, k_max);
    if (window == HARM_HANN) {
        *frames = n;
        return nullptr;
    }
    // The largest whole number of periods the range holds, and the frames they span, rounded. The product n r can land
    // on the next whole number by rounding, so the frame count is checked against the range and the count lowered.
    uint64_t m = static_cast<uint64_t>(std::floor(cycles));
    uint64_t used = static_cast<uint64_t>(std::llround(static_cast<double>(m) / r));
    while (used > n && m > 2) used = static_cast<uint64_t>(std::llround(static_cast<double>(--m) / r));
    if (used > n) return "fewer than two periods";
    *frames = used;
    *periods = m;
    return nullptr;
}

double harmonics_weight(HarmonicsWindow window, uint64_t i, uint64_t frames) {
    if (window != HARM_HANN) return 1.0;
    // The same Hann as demod_add's, over the range's n frames.
    return 0.5 - 0.5 * std::cos(2.0 * kPi * static_cast<double>(i) / static_cast<double>(frames));
}

void harmonics_basis(const DemodRef* ref, uint32_t harmonics, uint64_t n, double* b) {
    const uint64_t p = ref->phase0 + (n - ref->index0) * ref->step;  // modulo 2^64, like the oscillator
    const double phi = static_cast<double>(p) * (2.0 * kPi / kTwoTo64) + ref->extra_rad;
    const double c1 = std::cos(phi), s1 = std::sin(phi);
    b[0] = 1.0;
    double c = c1, s = s1;
    for (uint32_t k = 1; k <= harmonics; ++k) {
        b[2 * k - 1] = c;
        b[2 * k] = s;
        // cos and sin of (k + 1) phi by the angle-addition formulas: the rounding grows by about one unit in the last
        // place per harmonic, some 1e-15 at the tenth, far below any input's resolution.
        const double cn = c * c1 - s * s1;
        s = s * c1 + c * s1;
        c = cn;
    }
}

void harmonics_fit_start(HarmonicsFit* f, uint32_t harmonics) {
    std::memset(f, 0, sizeof(*f));
    if (harmonics > kHarmonicsMax) harmonics = kHarmonicsMax;
    f->harmonics = harmonics;
    f->basis = 2 * harmonics + 1;
}

void harmonics_fit_frame(HarmonicsFit* f, const double* b, double w) {
    const uint32_t K = f->harmonics;
    f->sum_cos[0] += w;
    for (uint32_t k = 1; k <= K; ++k) {
        f->sum_cos[k] += w * b[2 * k - 1];
        f->sum_sin[k] += w * b[2 * k];
    }
    if (K == 0) return;
    // cos and sin of (K + 1) phi to 2K phi, by the basis's own recurrence continued from its last harmonic
    const double c1 = b[1], s1 = b[2];
    double c = b[2 * K - 1], s = b[2 * K];
    for (uint32_t k = K + 1; k <= 2 * K; ++k) {
        const double cn = c * c1 - s * s1;
        s = s * c1 + c * s1;
        c = cn;
        f->sum_cos[k] += w * c;
        f->sum_sin[k] += w * s;
    }
}

// The Gram matrix from the sums, by the product-to-sum identities: with C_j = sum w cos(j phi) and
// S_j = sum w sin(j phi) (S_0 = 0, S_-j = -S_j),
//   sum w cos(m phi) cos(n phi) = (C_|m-n| + C_m+n) / 2,   sum w sin(m phi) sin(n phi) = (C_|m-n| - C_m+n) / 2,
//   sum w sin(m phi) cos(n phi) = (S_m+n + S_m-n) / 2,     sum w cos(m phi) sin(n phi) = (S_m+n - S_m-n) / 2,
// and the constant's row C_0, C_k, S_k. Row i holds the basis function b_i: 0 the constant, 2k - 1 cos(k phi), 2k
// sin(k phi).
static void gram_from_sums(HarmonicsFit* f) {
    const uint32_t nb = f->basis;
    const double* C = f->sum_cos;
    const double* S = f->sum_sin;
    const auto s_signed = [S](int d) { return d >= 0 ? S[d] : -S[-d]; };
    double* g = f->gram;
    g[0] = C[0];
    for (uint32_t i = 1; i < nb; ++i) {
        const int m = static_cast<int>((i + 1) / 2);
        const bool i_cos = (i % 2) == 1;
        double* row = g + i * B;
        row[0] = i_cos ? C[m] : S[m];
        for (uint32_t j = 1; j <= i; ++j) {
            const int n = static_cast<int>((j + 1) / 2);
            const bool j_cos = (j % 2) == 1;
            const int dif = m - n, sum = m + n;
            const double cd = C[dif >= 0 ? dif : -dif];
            if (i_cos && j_cos)
                row[j] = 0.5 * (cd + C[sum]);
            else if (!i_cos && !j_cos)
                row[j] = 0.5 * (cd - C[sum]);
            else if (!i_cos)  // sin(m phi) cos(n phi)
                row[j] = 0.5 * (S[sum] + s_signed(dif));
            else  // cos(m phi) sin(n phi)
                row[j] = 0.5 * (S[sum] - s_signed(dif));
        }
    }
}

bool harmonics_fit_factor(HarmonicsFit* f) {
    const uint32_t nb = f->basis;
    double* g = f->gram;
    gram_from_sums(f);
    for (uint32_t i = 0; i < nb; ++i) f->diag[i] = g[i * B + i];
    for (uint32_t j = 0; j < nb; ++j) {
        double d = g[j * B + j];
        for (uint32_t k = 0; k < j; ++k) d -= g[j * B + k] * g[j * B + k];
        // A pivot that has lost all but 1e-10 of its own sum means that basis function is (nearly) a combination of the
        // ones before it over these frames: a harmonic at or too near 0 Hz or fs/2, or too few frames to tell them apart.
        if (!(d > 1e-10 * f->diag[j]) || !std::isfinite(d)) {
            f->factored = false;
            return false;
        }
        const double l = std::sqrt(d);
        g[j * B + j] = l;
        for (uint32_t i = j + 1; i < nb; ++i) {
            double v = g[i * B + j];
            for (uint32_t k = 0; k < j; ++k) v -= g[i * B + k] * g[j * B + k];
            g[i * B + j] = v / l;
        }
    }
    f->factored = true;
    return true;
}

void harmonics_fit_result(const HarmonicsFit* f, const double* s, HarmonicsResult* out) {
    for (uint32_t k = 0; k < kHarmonicsMax; ++k) out->amplitude[k] = out->phase[k] = 0.0;
    out->harmonics = f->harmonics;
    out->thd = 0.0;
    out->dc = 0.0;
    if (!f->factored) return;
    const uint32_t nb = f->basis;
    const double* g = f->gram;
    double y[kHarmonicsBasis], c[kHarmonicsBasis];
    for (uint32_t i = 0; i < nb; ++i) {  // L y = s
        double v = s[i];
        for (uint32_t k = 0; k < i; ++k) v -= g[i * B + k] * y[k];
        y[i] = v / g[i * B + i];
    }
    for (uint32_t i = nb; i-- > 0;) {  // L^T c = y
        double v = y[i];
        for (uint32_t k = i + 1; k < nb; ++k) v -= g[k * B + i] * c[k];
        c[i] = v / g[i * B + i];
    }
    out->dc = c[0];
    double ss = 0.0;
    for (uint32_t k = 1; k <= f->harmonics; ++k) {
        const double ck = c[2 * k - 1], sk = c[2 * k];  // x ~ C cos + S sin = a sin(k phi + theta)
        out->amplitude[k - 1] = std::hypot(ck, sk);
        out->phase[k - 1] = std::atan2(ck, sk);
        if (k >= 2) ss += ck * ck + sk * sk;
    }
    out->thd = out->amplitude[0] > 0.0 ? std::sqrt(ss) / out->amplitude[0] : 0.0;
}

const char* harmonics_measure(const float* x, uint32_t stride, uint32_t mask, uint64_t first, uint64_t n,
                              const DemodRef* ref, uint32_t k_max, HarmonicsWindow window, HarmonicsResult* out) {
    uint32_t K = 0;
    uint64_t frames = 0, periods = 0;
    if (const char* why = harmonics_plan(ref->step, n, k_max, window, &K, &frames, &periods)) return why;
    if (mask == 0) return "empty channel mask";
    HarmonicsFit fit;
    harmonics_fit_start(&fit, K);
    const uint32_t nb = fit.basis;
    double sums[32][kHarmonicsBasis];  // one row per channel of the mask (mask bits 0 to 31)
    std::memset(sums, 0, sizeof(sums));
    double b[kHarmonicsBasis];
    for (uint64_t i = 0; i < frames; ++i) {
        const double w = harmonics_weight(window, i, frames);
        harmonics_basis(ref, K, first + i, b);
        harmonics_fit_frame(&fit, b, w);
        const float* frame = x + i * stride;
        for (uint32_t m = mask, c = 0; m != 0; m >>= 1, ++c)
            if (m & 1u) harmonics_project(nb, b, w * static_cast<double>(frame[c]), sums[c]);
    }
    if (!harmonics_fit_factor(&fit)) return "harmonics not resolved";
    for (uint32_t m = mask, c = 0; m != 0; m >>= 1, ++c) {
        if (!(m & 1u)) continue;
        harmonics_fit_result(&fit, sums[c], &out[c]);
        out[c].frames = frames;
        out[c].periods = periods;
    }
    return nullptr;
}

DemodRef harmonics_tone_reference(uint64_t index0, uint64_t phase0, uint64_t step, double delta,
                                  uint64_t* change_index) {
    // n_out = n_in - delta: the whole frames of delta move the index, its fraction delays the phase by step times it.
    const double fl = std::floor(delta), frac = delta - fl;
    const uint64_t shift = static_cast<uint64_t>(static_cast<int64_t>(fl));  // modulo 2^64, as the lock-in's
    const uint64_t sub = static_cast<uint64_t>(std::llround(static_cast<double>(step) * frac));
    DemodRef r = {index0 + shift, phase0 - sub, step, 0.0};
    if (change_index) *change_index = index0 + shift;
    return r;
}
