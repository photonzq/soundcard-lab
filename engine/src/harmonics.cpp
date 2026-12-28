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
    // The periodic ("DFT-even") Hann of Heinzel, Ruediger and Schilling 2002, Eq. (17), p. 12 (see harmonics.h):
    // w_i = (1 - cos(2 pi i / n)) / 2 for i = 0 .. n - 1, normalised equivalent noise bandwidth 1.5 bins (their
    // Eq. 71, p. 31). Dividing by n rather than n - 1 makes w_0 = 0 and leaves the last weight just above 0, so
    // that the window repeated end to end would be periodic with period n.
    return 0.5 - 0.5 * std::cos(2.0 * kPi * static_cast<double>(i) / static_cast<double>(frames));
}

void harmonics_basis(const DemodRef* ref, uint32_t harmonics, uint64_t n, double* b) {
    // The phase in units of 2^-64 turn: unsigned 64-bit arithmetic wraps modulo 2^64, which is exactly one turn, so
    // the product (n - index0) * step needs no reduction and holds the phase exactly however far n lies from index0
    // (also for n < index0, where the difference wraps). Only the conversion to radians below rounds, to the 53 bits
    // of a double: an error of at most 2^-53 turn.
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
        // The formulas (NIST DLMF Eqs. 4.21.3 and 4.21.2, https://dlmf.nist.gov/4.21) with u = k phi, v = phi:
        // cos(u + v) = cos u cos v - sin u sin v and sin(u + v) = sin u cos v + cos u sin v. One unit in the last place
        // of a double is 2^-52 = 2.2e-16 near 1, so ten steps leave about 10 * 2.2e-16 = 2.2e-15; a 24-bit input's
        // resolution is 2^-23 = 1.2e-7 FS.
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
// The identities are NIST DLMF Eqs. 4.21.15 to 4.21.17 (https://dlmf.nist.gov/4.21): 2 sin u sin v =
// cos(u - v) - cos(u + v), 2 cos u cos v = cos(u - v) + cos(u + v), 2 sin u cos v = sin(u - v) + sin(u + v), with
// u = m phi and v = n phi, summed with the weights. The last line above is the third with u and v exchanged:
// cos(m phi) sin(n phi) = (sin((n - m) phi) + sin((n + m) phi)) / 2 = (S_m+n - S_m-n) / 2, since S_-j = -S_j. The
// constant's row is the case n = 0 (cos 0 = 1). The matrix is formed once per fit from 4K + 1 sums (plan Section
// 137.3, Eq. 520).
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

// The Cholesky factorisation G = L L^T in place, in the order of Reference-LAPACK's unblocked DPOTF2 for a lower
// triangle (SRC/dpotf2.f at tag v3.12.0, https://github.com/Reference-LAPACK/lapack/blob/v3.12.0/SRC/dpotf2.f, lines
// 191-216, the UPLO = 'L' branch; modified BSD licence). The mapping: its AJJ = A(J,J) - DDOT(J-1, A(J,1), LDA,
// A(J,1), LDA) (lines 199-200) is d below; its SQRT (lines 205-206) is l; its DGEMV('No transpose', ...) followed by
// DSCAL(N-J, ONE/AJJ, ...) (lines 211-213) is the inner loop over i, which subtracts row i's dot product with row j
// and divides by l. DPOTF2 stops only at AJJ <= 0 or NaN (line 201); this code stops earlier, at a relative pivot
// below 1e-10 (see the test), since a basis that is nearly dependent would give harmonics of no meaning.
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
        // What the ratio measures: for a Gram matrix, d_j = |b_j|_w^2 - |P b_j|_w^2, with P the weighted projection
        // onto the span of b_0 .. b_(j-1), so d_j / diag_j = sin^2(angle between b_j and that span). The threshold is
        // an angle with sin = 1e-5, at which the fit would amplify an error in the data by up to about 1e5 in that
        // coefficient. The value 1e-10 is a design choice.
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
    // Amplitude and phase from the two coefficients: a sin(k phi + theta) = a sin(theta) cos(k phi) +
    // a cos(theta) sin(k phi) (DLMF Eq. 4.21.2), so C = a sin(theta) and S = a cos(theta), a = hypot(C, S) and
    // theta = atan2(C, S). IEEE Std 1241-2010's Eqs. (B.9) to (B.11), p. 109, are the same conversion for a cosine
    // reference, phi = atan2(B0, A0) of A cos(2 pi f0 t + phi), which differs by pi/2. THD is
    // sqrt(a_2^2 + ... + a_K^2) / a_1 (plan Section 35; IEEE Std 1241-2010, Clause 8.8.1, p. 52, relative to the
    // fundamental).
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
    // The fraction's phase, step * frac in units of 2^-64 turn, is formed in double: a step below 2^63 carries 53
    // significant bits, so the product is exact to about 2^(63 - 53) = 1024 units, 5.6e-17 turn, before llround.
    const double fl = std::floor(delta), frac = delta - fl;
    const uint64_t shift = static_cast<uint64_t>(static_cast<int64_t>(fl));  // modulo 2^64, as the lock-in's
    const uint64_t sub = static_cast<uint64_t>(std::llround(static_cast<double>(step) * frac));
    DemodRef r = {index0 + shift, phase0 - sub, step, 0.0};
    if (change_index) *change_index = index0 + shift;
    return r;
}
