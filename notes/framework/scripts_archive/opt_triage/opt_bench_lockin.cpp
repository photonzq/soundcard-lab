// Before-and-after benchmark of the lock-in's statistics (performance_review.md, "Suggested optimizations", C18;
// framework_plan.md, Section 102), built against the engine library of main and against the same library with the
// statistics in blocks (opt_bench_lockin.sh), run on the Linux computer only. Eight demodulators at one output per frame
// (48 kHz), each with a statistics window of 2^20 outputs, filled; then one snapshot's statistics (lockin_stats for all
// eight, as live_lockin_snapshot calls them ten times a second), and the feed of one second of frames with the
// histories full (the push into the history now also updates a block). A second case takes the defaults' window, 30 s at
// 100 outputs a second (3000 outputs). Every case prints its median time; demodulator 1's mean and sample deviation are
// printed to the last digit, so that the two builds' results can be compared. A last case measures the accuracy where
// the mean lies far above the spread (about 3 x 10^4 times), against a compensated (Kahan) two-pass reference.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

#include "lockin.h"

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

static double median(std::vector<double> v) {
    std::sort(v.begin(), v.end());
    return v[v.size() / 2];
}

static void report(const char* name, const std::vector<double>& t) {
    std::printf("%-48s median %12.4f ms  (min %12.4f, %zu runs)\n", name, 1e3 * median(t),
                1e3 * *std::min_element(t.begin(), t.end()), t.size());
}

struct Lcg {
    uint64_t s;
    double next() {
        s = s * 6364136223846793005ull + 1442695040888963407ull;
        return static_cast<double>(s >> 11) / 4503599627370496.0 - 1.0;
    }
};

static const double kPi = 3.14159265358979323846;

static void run_case(const char* label, double rate, double window, uint32_t demods, uint64_t fill_frames) {
    const double fs = 48000.0;
    LockinBank k;
    lockin_init(&k, fs, 1);
    for (uint32_t j = 0; j < demods; ++j) {
        DemodConfig c;
        std::memset(&c, 0, sizeof(c));
        c.ref = REF_OSCILLATOR;
        c.freq = 1000.0 + 37.0 * j;
        c.harmonic = 1;
        c.poles = rate >= fs ? 1 : 4;
        c.tau = rate >= fs ? 0.001 : 0.05;
        c.stats_window = window;
        c.ratio_to = -1;
        lockin_set_demod(&k, j, &c, nullptr, nullptr);
    }
    lockin_set_rate(&k, rate);
    std::printf("%s: decimation %u, window %u outputs\n", label, k.D, k.d[0].nw);
    Lcg r{2024};
    uint64_t next = 0;
    const uint64_t chunk = 4800;
    std::vector<float> x(chunk);
    std::vector<LockinOutput> o(chunk / k.D + 16);
    auto feed = [&](uint64_t n) {
        for (uint64_t done = 0; done < n; done += chunk) {
            const uint64_t m = std::min(chunk, n - done);
            for (uint64_t i = 0; i < m; ++i)
                x[i] = static_cast<float>(0.2 * std::sin(2.0 * kPi * 1000.0 * static_cast<double>(next + i) / fs) +
                                          1e-3 * r.next());
            lockin_feed(&k, x.data(), next, m, o.data(), static_cast<uint32_t>(o.size()));
            next += m;
        }
    };
    feed(fill_frames);
    std::printf("    outputs held: %u of %u\n", k.d[0].hcount, k.d[0].nw);
    std::vector<double> t;
    double mx = 0, my = 0, sx = 0, sy = 0;
    for (int rep = 0; rep < 21; ++rep) {
        const double t0 = now_s();
        for (uint32_t j = 0; j < demods; ++j) lockin_stats(&k, j, &mx, &my, &sx, &sy);
        t.push_back(now_s() - t0);
    }
    char name[96];
    std::snprintf(name, sizeof(name), "%s: one snapshot's statistics", label);
    report(name, t);
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    std::printf("    demodulator 1: mean X %.17g, mean Y %.17g, deviation X %.17g, deviation Y %.17g\n", mx, my, sx, sy);
    std::vector<double> tf;
    for (int rep = 0; rep < 5; ++rep) {
        const double t0 = now_s();
        feed(48000);
        tf.push_back(now_s() - t0);
    }
    std::snprintf(name, sizeof(name), "%s: feeding 1 s, histories full", label);
    report(name, tf);
    lockin_free(&k);
}

// The statistics' accuracy where the mean lies far above the spread: one demodulator of 4 poles and tau 50 ms at one
// output per frame, a tone of 0.2 with noise of 1e-6, a window of 2^20 outputs; the mean and the deviation of X from
// lockin_stats against a compensated (Kahan) two-pass reference over the same history.
static void precision_case() {
    const double fs = 48000.0;
    LockinBank k;
    lockin_init(&k, fs, 1);
    DemodConfig c;
    std::memset(&c, 0, sizeof(c));
    c.ref = REF_OSCILLATOR;
    c.freq = 1000.0;
    c.harmonic = 1;
    c.poles = 4;
    c.tau = 0.05;
    c.stats_window = 1048576.0 / fs;
    c.ratio_to = -1;
    lockin_set_demod(&k, 0, &c, nullptr, nullptr);
    lockin_set_rate(&k, fs);
    Lcg r{31};
    const uint64_t total = 1048576 + 30000, chunk = 4800;
    std::vector<float> x(chunk);
    std::vector<LockinOutput> o(chunk + 16);
    for (uint64_t next = 0; next < total; next += chunk) {
        for (uint64_t i = 0; i < chunk; ++i)
            x[i] = static_cast<float>(0.2 * std::sin(2.0 * kPi * 1000.0 * static_cast<double>(next + i) / fs) +
                                      1e-6 * r.next());
        lockin_feed(&k, x.data(), next, chunk, o.data(), static_cast<uint32_t>(o.size()));
    }
    const Demodulator* d = &k.d[0];
    const uint32_t m = d->hcount;
    auto ksum = [&](auto term) {
        double s = 0.0, comp = 0.0;
        for (uint32_t q = 0; q < m; ++q) {
            const double yv = term(q) - comp;
            const double t = s + yv;
            comp = (t - s) - yv;
            s = t;
        }
        return s;
    };
    const double rx = ksum([&](uint32_t q) { return d->hist[2 * q]; }) / m;
    const double sxr =
        std::sqrt(ksum([&](uint32_t q) { return (d->hist[2 * q] - rx) * (d->hist[2 * q] - rx); }) / (m - 1));
    double mx, my, sx, sy;
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    std::printf("precision, %u outputs: X mean %.17g, deviation %.6g, mean over deviation %.3g\n", m, rx, sxr, rx / sxr);
    std::printf("    lockin_stats against the compensated reference: mean %.3g of the deviation, deviation %.3g "
                "relative\n", (mx - rx) / sxr, (sx - sxr) / sxr);
    lockin_free(&k);
}

int main() {
    std::printf("lock-in statistics benchmark (performance_review.md, C18)\n");
    run_case("2^20 outputs, 8 demodulators", 48000.0, 1048576.0 / 48000.0, 8, 1048576 + 24000);
    run_case("2^20 outputs, 1 demodulator", 48000.0, 1048576.0 / 48000.0, 1, 1048576 + 24000);
    run_case("defaults: 3000 outputs, 8 demodulators", 100.0, 30.0, 8, 48000 * 32);
    precision_case();
    return 0;
}
