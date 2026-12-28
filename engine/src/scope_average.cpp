// The scope's triggered average (scope_average.h; framework_plan.md, Section 52).
#include "scope_average.h"

#include <cmath>
#include <complex>
#include <cstdlib>
#include <cstring>

namespace {

constexpr double kPi = 3.14159265358979323846;

// The zeroth-order modified Bessel function of the first kind, by its series (converges fast for beta up to ~20).
// The series is I0(x) = sum_{k >= 0} (x^2 / 4)^k / (k!)^2, the case nu = 0 of
// I_nu(z) = (z/2)^nu sum_k (z^2/4)^k / (k! Gamma(nu + k + 1)) (NIST Digital Library of Mathematical Functions,
// Section 10.25(ii), Eq. 10.25.2, https://dlmf.nist.gov/10.25#E2; Harris 1978, Eq. (46a), p. 73, prints the same series
// beside the Kaiser window). Each term is the one before times q / k^2 with q = x^2 / 4, which is what the loop
// computes. All terms are positive, so there is no cancellation; the loop stops once a term falls below 1e-17 of the
// sum, below half the double precision's 2.2e-16, where adding more terms no longer changes the sum. The cap of 60
// terms is a guard: the argument here is at most kAvgBeta = 7, which needs 20 terms (x = 20 needs 35, x = 30 needs 44,
// counted with a port of this function).
double bessel_i0(double x) {
    double sum = 1.0, term = 1.0;
    const double q = 0.25 * x * x;
    for (int k = 1; k < 60; ++k) {
        term *= q / (static_cast<double>(k) * k);
        sum += term;
        if (term < 1e-17 * sum) break;
    }
    return sum;
}

// The 2 kAvgHalf taps for a point mu in [0, 1) past frame 0: taps[j + kAvgHalf - 1] multiplies frame j, j from
// -kAvgHalf + 1 to kAvgHalf. A windowed sinc, the window Kaiser's over |x| <= kAvgHalf.
// This is h(n) = w(n - D) sinc(n - D) of the windowing method (scope_average.h: Valimaki 1995, Eq. (3.39)) with
// n - D = x = j - mu: the value at the point mu is sum_j x[j] sinc(j - mu) w(j - mu), the ideal band-limited
// interpolation sum_j x[j] sinc(mu - j) (sinc being even) truncated to the 2 H frames nearest the point. The window is
// centred on the point, not on a frame, so it is symmetric about the point for every mu; x runs from -H + 1 - mu to
// H - mu, inside [-H, H], and at mu = 0 the last tap (x = H) falls on the window's edge, where `inside` is 0 and the
// tap is 0. The sinc's removable singularity at x = 0 (mu = 0, j = 0) takes its limit 1. The threshold 1e-12 is a
// choice: it catches only j = 0 with mu below 1e-12, where sin(pi x) / (pi x) differs from 1 by (pi x)^2 / 6 < 2e-24,
// so the limit is exact to double precision there.
void taps_for(double mu, double* taps) {
    const double norm = 1.0 / bessel_i0(kAvgBeta);
    for (int j = -kAvgHalf + 1; j <= kAvgHalf; ++j) {
        const double x = static_cast<double>(j) - mu;
        const double r = x / kAvgHalf, inside = 1.0 - r * r;
        const double win = inside > 0.0 ? bessel_i0(kAvgBeta * std::sqrt(inside)) * norm : 0.0;
        const double sinc = std::fabs(x) < 1e-12 ? 1.0 : std::sin(kPi * x) / (kPi * x);
        taps[j + kAvgHalf - 1] = sinc * win;
    }
}

}  // namespace

bool scope_average_init(ScopeAverage* a, uint32_t channels, uint64_t max_frames) {
    std::memset(a, 0, sizeof(*a));
    a->channels = channels;
    a->max_frames = max_frames;
    a->acc = static_cast<double*>(std::calloc(static_cast<size_t>(channels) * max_frames, sizeof(double)));
    return a->acc != nullptr;
}

void scope_average_free(ScopeAverage* a) {
    std::free(a->acc);
    a->acc = nullptr;
}

bool scope_average_set(ScopeAverage* a, ScopeAverageMode mode, uint32_t count, uint64_t span, uint64_t pre) {
    if (mode > SAVG_EXPONENTIAL || span < 2 || span > a->max_frames || pre > span) return false;
    if (mode == SAVG_EXPONENTIAL && count == 0) return false;
    a->mode = mode;
    a->count = count;
    a->span = span;
    a->pre = pre;
    a->held = false;
    scope_average_clear(a);
    return true;
}

void scope_average_clear(ScopeAverage* a) {
    a->records = 0;
    a->skipped = 0;
    ++a->generation;
}

uint64_t scope_average_first_frame(const ScopeAverage* a, double trigger_time) {
    // sample 0 of the record lies at t0 = trigger_time - pre; its interpolation reads frames floor(t0) - kAvgHalf + 1
    // to floor(t0) + kAvgHalf, and the last sample, span - 1, reads up to floor(t0) + span - 1 + kAvgHalf, so a record
    // needs span + 2 kAvgHalf - 1 frames from floor(t0) - kAvgHalf + 1; scope_average_record_frames asks for one more
    // (span + 2 kAvgHalf), which is read but multiplies no tap. A first frame below 0 is returned as 0, which would
    // misplace the record by the difference; the caller refuses such records first (live.cpp, `too_early`).
    const double t0 = trigger_time - static_cast<double>(a->pre);
    const double f = std::floor(t0) - (kAvgHalf - 1);
    return f > 0.0 ? static_cast<uint64_t>(f) : 0;
}

bool scope_average_add(ScopeAverage* a, const float* x, double trigger_time) {
    if (a->mode == SAVG_OFF || a->held || scope_average_complete(a)) return false;
    const double t0 = trigger_time - static_cast<double>(a->pre);
    const double mu = t0 - std::floor(t0);
    double taps[2 * kAvgHalf];
    taps_for(mu, taps);
    // weight of the new record: 1/(m + 1) for the mean, at least 1/N for the exponential (spectrum.cpp)
    // With m records in the average, acc += (v - acc) w is acc_new = acc (1 - w) + v w (framework_plan.md, Eq. 209):
    // w = 1/(m + 1) keeps acc the plain mean of the m + 1 records, and w = 1/N from the (N + 1)-th record on is the
    // SR785's exponential weighting (scope_average.h). The first record is copied, which is the same as w = 1.
    double w = 1.0 / static_cast<double>(a->records + 1);
    if (a->mode == SAVG_EXPONENTIAL && a->records + 1 > a->count) w = 1.0 / a->count;
    const uint32_t ch = a->channels;
    for (uint32_t c = 0; c < ch; ++c) {
        double* acc = a->acc + static_cast<size_t>(c) * a->span;
        for (uint64_t i = 0; i < a->span; ++i) {
            // sample i lies at t0 + i, between frames floor(t0) + i and + 1; in the record, frame floor(t0) + i is at
            // offset i + kAvgHalf - 1
            const float* p = x + (i * ch) + c;
            double v = 0.0;
            for (int j = 0; j < 2 * kAvgHalf; ++j) v += taps[j] * p[static_cast<size_t>(j) * ch];
            if (a->records == 0) acc[i] = v;
            else acc[i] += (v - acc[i]) * w;
        }
    }
    ++a->records;
    return true;
}

void scope_average_frames(const ScopeAverage* a, float* out) {
    const uint32_t ch = a->channels;
    for (uint32_t c = 0; c < ch; ++c) {
        const double* acc = a->acc + static_cast<size_t>(c) * a->span;
        for (uint64_t i = 0; i < a->span; ++i) out[i * ch + c] = static_cast<float>(acc[i]);
    }
}

// |G(f, mu)| of framework_plan.md, Eq. 212: a component e^{i 2 pi f n} read at the point mu by the taps comes out as
// sum_j h(j - mu) e^{i 2 pi f j} = e^{i 2 pi f mu} G(f, mu), so G is the interpolated value relative to the exact
// e^{i 2 pi f mu}, and |G| = 1 means no gain error (its phase, the delay error, is not returned).
double scope_average_gain(double f, double mu) {
    double taps[2 * kAvgHalf];
    taps_for(mu, taps);
    std::complex<double> g = 0.0;
    for (int j = -kAvgHalf + 1; j <= kAvgHalf; ++j)
        g += taps[j + kAvgHalf - 1] * std::polar(1.0, 2.0 * kPi * f * (static_cast<double>(j) - mu));
    return std::abs(g);
}
