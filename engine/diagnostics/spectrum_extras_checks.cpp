// Checks of the spectrum's rejection of clipped segments, its cross-spectrum and its equivalent count
// (framework_plan.md, Sections 51, 84.4 and 101), through the Welch API with known signals. Each check prints its
// value, the reference, the error and the tolerance, as in core_checks.cpp. No audio device is needed; the random
// numbers have fixed seeds. The correlation forms that the spectrum's cross row had moved to the correlation page's
// averager, whose checks are in correlation_checks.cpp (framework_plan.md, Section 145.9).
//
//  1. Rejection: of 20 segments, the 5 holding a sample at 0.9995 FS are counted and left out; with rejection off, all
//     20 are averaged.
//  2. Channel b taken with the opposite sign (plan Section 85.6): the cross-spectrum is exactly the negative; Off drops
//     the sign.
//  3. The equivalent count with overlapping segments against q = sum_i sum_k v_i v_k OC(t_k - t_i)^2 written out from
//     the weights and the window (plan Sections 84.4 and 101); without overlap exactly the count; with a hold; the
//     vector average's segments, each after a break, counted independent.
//  4. Two independent white noises: the averaged cross-spectrum's power over the channels' falls as 1/M, M the
//     equivalent count, at 50 and 96.875 % overlap.
//  5. The cross forms: 3 and 4, the correlation, are refused; 0, 1, 2 and 5 are taken.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <random>
#include <string>
#include <vector>

#include "spectrum.h"

static int g_failures = 0;
static int g_checks = 0;

static void check(const std::string& what, double value, double reference, double tolerance) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tolerance;
    ++g_checks;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL",
                what.c_str(), value, reference, err, tolerance);
}

static Welch make(uint32_t nfft, bool reject, CrossForm form) {
    WelchConfig c = {};
    c.nfft = nfft;
    c.hop = nfft / 2;
    c.channels = 2;
    c.window = WIN_HANN;
    c.sample_rate = 48000.0;
    c.detrend_mean = true;
    c.average = AVG_LINEAR;
    c.reject_overload = reject;
    Welch w;
    welch_init(&w, &c);
    welch_set_cross(&w, form, 0, 1);
    return w;
}

// Interleaved two-channel frames: a, and a delayed by `delay` frames (negative: earlier) plus noise of rms `extra`.
static std::vector<float> pair(size_t frames, int delay, double extra, bool lowpass, uint64_t seed) {
    std::mt19937_64 rng(seed);
    std::normal_distribution<double> g(0.0, 0.1);
    const size_t pad = 4096;
    std::vector<double> a(frames + 2 * pad);
    double y = 0.0;
    for (double& v : a) {
        const double x = g(rng);
        y = lowpass ? 0.95 * y + 0.05 * x * 4.0 : x;
        v = y;
    }
    std::vector<float> out(2 * frames);
    std::normal_distribution<double> e(0.0, extra > 0.0 ? extra : 1.0);  // sigma must be positive
    for (size_t i = 0; i < frames; ++i) {
        out[2 * i] = static_cast<float>(a[pad + i]);
        out[2 * i + 1] = static_cast<float>(a[pad + i - delay] + (extra > 0.0 ? e(rng) : 0.0));
    }
    return out;
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    const uint32_t nfft = 4096;
    std::printf("1. rejection of clipped segments\n");
    for (bool reject : {true, false}) {
        Welch w = make(1024, reject, CROSS_OFF);
        w.cfg.hop = 1024;  // segments without overlap, so that each clip lands in one segment
        std::vector<float> x(2 * 1024 * 20, 0.01f);
        for (int s : {2, 5, 9, 14, 18}) x[2 * (static_cast<size_t>(s) * 1024 + 500)] = 0.9995f;
        welch_feed(&w, x.data(), x.size() / 2, 0);
        const std::string what = reject ? "rejection on" : "rejection off";
        check(what + ": segments averaged", static_cast<double>(w.segments), reject ? 15.0 : 20.0, 0.0);
        check(what + ": segments rejected", static_cast<double>(w.rejected), reject ? 5.0 : 0.0, 0.0);
        welch_clear(&w);
        check(what + ": the count starts again with the average", static_cast<double>(w.rejected), 0.0, 0.0);
        welch_free(&w);
    }
    std::printf("2. channel b taken with the opposite sign: the cross-spectrum\n");
    {
        auto x = pair(nfft * 40, 37, 0.0, false, 7);
        for (size_t i = 0; i < x.size() / 2; ++i) x[2 * i + 1] = -x[2 * i + 1];
        Welch a = make(1024, false, CROSS_REAL), b = make(1024, false, CROSS_REAL);
        welch_set_cross(&b, CROSS_REAL, 0, 1, true);
        welch_feed(&a, x.data(), x.size() / 2, 0);
        welch_feed(&b, x.data(), x.size() / 2, 0);
        std::vector<double> ga(2 * welch_bins(&a)), gb(2 * welch_bins(&b));
        welch_cross(&a, false, ga.data());
        welch_cross(&b, false, gb.data());
        double worst = 0.0, big = 0.0;
        for (size_t k = 0; k < ga.size(); ++k) {
            worst = std::fmax(worst, std::fabs(ga[k] + gb[k]));
            big = std::fmax(big, std::fabs(ga[k]));
        }
        check("cross-spectrum taken with b's sign reversed: largest |G + G'| (exactly the negative)", worst, 0.0, 0.0);
        check("... of a cross-spectrum that is not zero (1 = largest |G| above 0)", big > 0.0 ? 1.0 : 0.0, 1.0, 0.0);
        welch_set_cross(&b, CROSS_OFF, 0, 1, true);
        check("Off drops the opposite sign (1 = still set)", b.cross_invert ? 1.0 : 0.0, 0.0, 0.0);
        welch_free(&a);
        welch_free(&b);
    }
    std::printf("3. the equivalent count with overlapping segments, against the weights and the window directly\n");
    {
        const uint32_t n = 1024;
        // q = sum_i sum_k v_i v_k OC(t_k - t_i)^2, OC(s) = sum_j w[j] w[j + s] / sum_j w[j]^2 over the j where both lie
        // in the segment, written out from the weights the average gives the segments it holds
        auto direct = [n](WindowKind win, const std::vector<double>& v, const std::vector<uint64_t>& t) {
            std::vector<double> wd(n);
            window_fill_d(win, n, wd.data());
            double w2 = 0.0;
            for (double x : wd) w2 += x * x;
            double q = 0.0;
            for (size_t i = 0; i < v.size(); ++i)
                for (size_t k = 0; k < v.size(); ++k) {
                    const uint64_t d = t[i] > t[k] ? t[i] - t[k] : t[k] - t[i];
                    if (d >= n) continue;
                    double l = 0.0;
                    for (uint64_t j = 0; j + d < n; ++j) l += wd[j] * wd[j + d];
                    q += v[i] * v[k] * (l / w2) * (l / w2);
                }
            return 1.0 / q;
        };
        // the weights after each segment enters: 1/(m + 1) for the mean, 1/N once the exponential has N segments
        auto weights = [](AverageMode avg, uint32_t count, size_t m) {
            std::vector<double> v;
            for (size_t j = 0; j < m; ++j) {
                double a = 1.0 / static_cast<double>(j + 1);
                if (avg == AVG_EXPONENTIAL && count > 0 && j + 1 > count) a = 1.0 / count;
                for (double& x : v) x *= 1.0 - a;
                v.push_back(j == 0 ? 1.0 : a);
            }
            return v;
        };
        struct Case {
            const char* name;
            WindowKind win;
            uint32_t hop;
            AverageMode avg;
            uint32_t count;
        };
        const Case cases[] = {{"Hann, 50 %, linear", WIN_HANN, 512, AVG_LINEAR, 0},
                              {"Hann, 96.875 %, linear", WIN_HANN, 32, AVG_LINEAR, 0},
                              {"HFT144D, 96.875 %, linear", WIN_HFT144D, 32, AVG_LINEAR, 0},
                              {"rectangular, 96.875 %, linear", WIN_RECT, 32, AVG_LINEAR, 0},
                              {"Hann, 87.5 %, exponential, N = 8", WIN_HANN, 128, AVG_EXPONENTIAL, 8},
                              {"HFT144D, 96.875 %, exponential, N = 16", WIN_HFT144D, 32, AVG_EXPONENTIAL, 16}};
        const size_t m = 60;
        for (const Case& cs : cases) {
            WelchConfig c = {n, cs.hop, 1, cs.win, 48000.0, true, cs.avg, cs.count};
            Welch w;
            welch_init(&w, &c);
            const size_t frames = (m - 1) * cs.hop + n;
            std::vector<float> x(frames, 0.01f);
            welch_feed(&w, x.data(), frames, 0);
            std::vector<uint64_t> t(m);
            for (size_t i = 0; i < m; ++i) t[i] = i * cs.hop;
            const double want = direct(cs.win, weights(cs.avg, cs.count, m), t), got = welch_equivalent_segments(&w);
            check(std::string(cs.name) + ", 60 segments: equivalent count", got, want, 1e-9 * want);
            welch_free(&w);
        }
        {  // without overlap, exactly the count, as before
            WelchConfig c = {n, n, 1, WIN_HANN, 48000.0, true, AVG_LINEAR, 0};
            Welch w;
            welch_init(&w, &c);
            std::vector<float> x(size_t{n} * 49, 0.01f);
            welch_feed(&w, x.data(), x.size(), 0);
            check("Hann, no overlap, 49 segments: equivalent count", welch_equivalent_segments(&w), 49.0, 0.0);
            welch_free(&w);
        }
        {  // a hold in the middle: segments 20 to 29 of the hop grid are formed but not added
            WelchConfig c = {n, 256, 1, WIN_HANN, 48000.0, true, AVG_LINEAR, 0};
            Welch w;
            welch_init(&w, &c);
            const size_t frames = 59 * 256 + n;
            std::vector<float> x(frames, 0.01f);
            std::vector<uint64_t> t;
            size_t fed = 0;
            for (size_t i = 0; i < 60; ++i) {  // feed segment by segment, so that the hold falls where it should
                const size_t end = i * 256 + n;
                welch_hold(&w, i >= 20 && i < 30);
                welch_feed(&w, x.data() + fed, end - fed, fed);
                fed = end;
                if (!(i >= 20 && i < 30)) t.push_back(i * 256);
            }
            const double want = direct(WIN_HANN, weights(AVG_LINEAR, 0, t.size()), t);
            check("Hann, 75 %, a hold of 10 segments in the middle: equivalent count", welch_equivalent_segments(&w),
                  want, 1e-9 * want);
            check("... segments in the average", static_cast<double>(w.segments), 50.0, 0.0);
            welch_free(&w);
        }
        {  // the vector average: each segment after a break, as live.cpp feeds triggered segments; they overlap by half
            WelchConfig c = {n, n, 1, WIN_HANN, 48000.0, true, AVG_LINEAR, 0};
            c.vector = true;
            Welch w;
            welch_init(&w, &c);
            std::vector<float> x(size_t{n} * 40, 0.01f);
            for (uint64_t k = 0; k < 30; ++k) {
                welch_break(&w);
                welch_set_shift(&w, 0.0);
                welch_feed(&w, x.data() + k * (n / 2), n, k * (n / 2));
            }
            check("vector average, 30 triggered segments overlapping by half: counted independent",
                  welch_equivalent_segments(&w), 30.0, 0.0);
            welch_free(&w);
        }
    }
    std::printf("4. two independent noises: the averaged cross-spectrum's power over the channels' falls as 1/M\n");
    {
        struct Case {
            const char* name;
            WindowKind win;
            uint32_t hop;
        };
        const uint32_t n = 1024;
        const Case cases[] = {{"Hann, 50 %", WIN_HANN, 512},
                              {"Hann, 96.875 %", WIN_HANN, 32},
                              {"HFT144D, 96.875 %", WIN_HFT144D, 32},
                              {"rectangular, 96.875 %", WIN_RECT, 32}};
        for (const Case& cs : cases) {
            double ratio = 0.0, mm = 0.0;
            const int trials = 8;
            for (int trial = 0; trial < trials; ++trial) {
                WelchConfig c = {n, cs.hop, 2, cs.win, 48000.0, true, AVG_LINEAR, 0};
                Welch w;
                welch_init(&w, &c);
                welch_set_cross(&w, CROSS_MAGNITUDE, 0, 1);
                std::mt19937_64 rng(1000 + trial);
                std::normal_distribution<double> g(0.0, 0.1);
                const size_t frames = 99 * size_t{cs.hop} + n;  // 100 segments
                std::vector<float> x(2 * frames);
                for (float& v : x) v = static_cast<float>(g(rng));
                welch_feed(&w, x.data(), frames, 0);
                const uint32_t bins = welch_bins(&w);
                std::vector<double> gab(2 * size_t{bins}), pa(bins), pb(bins);
                welch_cross(&w, false, gab.data());
                welch_power(&w, 0, pa.data());
                welch_power(&w, 1, pb.data());
                double num = 0.0, den = 0.0;
                for (uint32_t k = 8; k + 8 < bins; ++k) {  // away from 0 Hz (the mean removed) and Nyquist
                    num += gab[2 * k] * gab[2 * k] + gab[2 * k + 1] * gab[2 * k + 1];
                    den += pa[k] * pb[k];
                }
                ratio += num / den / trials;
                mm = welch_equivalent_segments(&w);
                welch_free(&w);
            }
            check(std::string(cs.name) + ", 100 segments: mean |G|^2 / mean P_a P_b times M (M = " +
                      std::to_string(mm).substr(0, 6) + ", counted independent 100)",
                  ratio * mm, 1.0, 0.15);
        }
    }
    std::printf("5. the cross forms: the correlation's 3 and 4 refused\n");
    {
        Welch w = make(1024, false, CROSS_OFF);
        for (uint32_t f = 0; f <= 6; ++f) {
            const bool want = f <= 2 || f == 5;
            check("form " + std::to_string(f) + (want ? " taken" : " refused") + " (1 = taken)",
                  welch_set_cross(&w, static_cast<CrossForm>(f), 0, 1) ? 1.0 : 0.0, want ? 1.0 : 0.0, 0.0);
        }
        welch_free(&w);
    }
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
