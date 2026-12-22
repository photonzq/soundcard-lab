// Before-and-after benchmark of the engine's cost fixed in framework_plan.md, Section 137, the harmonic fit's Gram
// matrix (performance_review.md, C11): built twice, against the engine library of main and against the same library
// with the fix (cost_bench_run.sh), and run on the Linux computer only. Every case prints its median time and a hash of
// what it computed (FNV-1a over the bytes).
//   fit      harmonics_measure, ten harmonics of 997 Hz in 1 s at 192 kHz, Hann and whole periods, one channel and
//            eight (the Gram matrix is shared by the channels; each channel adds its own projections)
//   meters   the meters' frame-by-frame path alone: harmonics_basis and harmonics_fit_frame over 1 s at 192 kHz,
//            then the factorisation
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <vector>

#include "harmonics.h"

static uint64_t fnv(uint64_t h, const void* p, size_t n) {
    const unsigned char* b = static_cast<const unsigned char*>(p);
    for (size_t i = 0; i < n; ++i) h = (h ^ b[i]) * 1099511628211ull;
    return h;
}
static const uint64_t kFnv0 = 1469598103934665603ull;
static const double kPi = 3.14159265358979323846;

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

static double median(std::vector<double> v) {
    std::sort(v.begin(), v.end());
    return v[v.size() / 2];
}

static void report(const char* name, const std::vector<double>& t, uint64_t hash) {
    std::printf("%-58s median %12.4f ms  (min %12.4f, %zu runs)  hash %016llx\n", name, 1e3 * median(t),
                1e3 * *std::min_element(t.begin(), t.end()), t.size(), static_cast<unsigned long long>(hash));
    std::fflush(stdout);
}

static uint64_t step_of(double f, double fs) {
    return static_cast<uint64_t>(std::llround(f / fs * 18446744073709551616.0));  // f / fs times 2^64, as nco_step
}

static void bench_fit(uint32_t channels, HarmonicsWindow w) {
    const double fs = 192000.0, f = 997.0;
    const uint64_t n = 192000;
    std::vector<float> x(static_cast<size_t>(n) * channels);
    for (uint64_t i = 0; i < n; ++i)
        for (uint32_t c = 0; c < channels; ++c) {
            double v = 0.0;
            for (int k = 1; k <= 10; ++k) v += 0.5 / (k * k) * std::sin(2.0 * kPi * f * k * i / fs + 0.3 * k + c);
            x[i * channels + c] = static_cast<float>(v);
        }
    const DemodRef ref = {0, 0, step_of(f, fs), 0.0};
    const uint32_t mask = channels >= 32 ? 0xFFFFFFFFu : (1u << channels) - 1u;
    std::vector<HarmonicsResult> out(channels);
    std::vector<double> t;
    uint64_t h = kFnv0;
    for (int run = 0; run < 7; ++run) {
        const double t0 = now_s();
        const char* why = harmonics_measure(x.data(), channels, mask, 0, n, &ref, 0, w, out.data());
        t.push_back(now_s() - t0);
        if (why) std::printf("fit refused: %s\n", why);
        if (run == 0)
            for (const HarmonicsResult& r : out) {
                h = fnv(h, r.amplitude, sizeof r.amplitude);
                h = fnv(h, r.phase, sizeof r.phase);
            }
    }
    char name[96];
    std::snprintf(name, sizeof name, "fit: harmonics_measure, %u channel%s, 1 s at 192 kHz, %s", channels,
                  channels == 1 ? "" : "s", w == HARM_HANN ? "Hann" : "whole periods");
    report(name, t, h);
}

static void bench_meters_path() {
    const double fs = 192000.0, f = 997.0;
    const uint64_t n = 192000;
    const DemodRef ref = {0, 0, step_of(f, fs), 0.0};
    std::vector<double> t;
    uint64_t h = kFnv0;
    double b[kHarmonicsBasis];
    for (int run = 0; run < 7; ++run) {
        const double t0 = now_s();
        HarmonicsFit fit;
        harmonics_fit_start(&fit, 10);
        for (uint64_t i = 0; i < n; ++i) {
            harmonics_basis(&ref, 10, i, b);
            harmonics_fit_frame(&fit, b, harmonics_weight(HARM_HANN, i, n));
        }
        const bool ok = harmonics_fit_factor(&fit);
        t.push_back(now_s() - t0);
        if (run == 0) {
            h = fnv(h, &ok, sizeof ok);
            h = fnv(h, fit.gram, sizeof fit.gram);
        }
    }
    report("meters: harmonics_basis and harmonics_fit_frame, 1 s at 192 kHz", t, h);
}

int main() {
    bench_fit(1, HARM_HANN);
    bench_fit(1, HARM_PERIODS);
    bench_fit(8, HARM_HANN);
    bench_meters_path();
    return 0;
}
