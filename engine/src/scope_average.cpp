// The scope's triggered average (scope_average.h; framework_plan.md, Section 52).
#include "scope_average.h"

#include <cmath>
#include <complex>
#include <cstdlib>
#include <cstring>

namespace {

constexpr double kPi = 3.14159265358979323846;

// The zeroth-order modified Bessel function of the first kind, by its series (converges fast for beta up to ~20).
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

double scope_average_gain(double f, double mu) {
    double taps[2 * kAvgHalf];
    taps_for(mu, taps);
    std::complex<double> g = 0.0;
    for (int j = -kAvgHalf + 1; j <= kAvgHalf; ++j)
        g += taps[j + kAvgHalf - 1] * std::polar(1.0, 2.0 * kPi * f * (static_cast<double>(j) - mu));
    return std::abs(g);
}
