// Checks of the spectrum's correlation forms and its rejection of clipped segments (framework_plan.md, Section 51),
// through the Welch API with known signals. Each check prints its value, the reference, the error and the tolerance,
// as in core_checks.cpp. No audio device is needed; the random numbers have fixed seeds.
//
//  1. Channel b is channel a's white noise delayed by +37 and by -120 frames: the plain correlation's and the phase
//     transform's peaks lie at those lags, and their heights are 1.
//  2. Channel b is channel a delayed by 37 frames plus independent white noise of the same power: the plain peak is the
//     correlation coefficient 1/sqrt(2), the phase transform's peak still at lag 37.
//  3. Pink-ish (low-passed) noise delayed by 37 frames: the phase transform's peak is narrower than the plain one's.
//  4. Rejection: of 20 segments, the 5 holding a sample at 0.9995 FS are counted and left out; with rejection off, all
//     20 are averaged.
//  5. Channel b inverted (plan Section 85.6): both correlations read -1 at the true lag; with channel b taken with the
//     opposite sign the peak is at the lag with height 1; the cross-spectrum is exactly the negative; Off drops it.
//  6. One signal on both channels, its level and phase changing from segment to segment, reads 1 at lag 0 in the plain
//     correlation in every averaging mode, Peak hold and the vector average included, at an even and an odd length
//     (plan Section 101).
//  7. The equivalent count with overlapping segments against q = sum_i sum_k v_i v_k OC(t_k - t_i)^2 written out from
//     the weights and the window (plan Sections 84.4 and 101); without overlap exactly the count; with a hold; the
//     vector average's segments, each after a break, counted independent.
//  8. Two independent white noises: the averaged cross-spectrum's power over the channels' falls as 1/M, M the
//     equivalent count, at 50 and 96.875 % overlap.
//  9. The correlation forms take Hann whatever the spectrum's window, and the phase transform is not divided (plan
//     Section 101.3): a clean delay near the edge reads 1 in both forms with HFT144D and with Hann; with HFT144D the
//     right lag is found within 0.7 of N/4 in at least 190 of 200 noisy trials, at lag 0 and near the edge.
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

struct Peak {
    int lag;
    double height;
    double width;  // frames between the half-height points around the peak
};

static Peak peak_of(Welch& w, bool phat) {
    const uint32_t bins = welch_bins(&w), quarter = w.cfg.nfft / 4;
    std::vector<double> r(bins);
    welch_correlation(&w, phat, r.data());
    uint32_t best = 0;
    for (uint32_t i = 1; i < bins; ++i)
        if (r[i] > r[best]) best = i;
    uint32_t lo = best, hi = best;
    while (lo > 0 && r[lo] > 0.5 * r[best]) --lo;
    while (hi + 1 < bins && r[hi] > 0.5 * r[best]) ++hi;
    return {static_cast<int>(best) - static_cast<int>(quarter), r[best], static_cast<double>(hi - lo)};
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    const uint32_t nfft = 4096;
    std::printf("1. white noise, channel b delayed\n");
    for (int delay : {37, -120}) {
        for (bool phat : {false, true}) {
            Welch w = make(nfft, false, phat ? CROSS_CORRELATION_PHAT : CROSS_CORRELATION);
            const auto x = pair(nfft * 40, delay, 0.0, false, 7);
            welch_feed(&w, x.data(), x.size() / 2, 0);
            const Peak p = peak_of(w, phat);
            const std::string what = std::string(phat ? "phase transform" : "plain") + ", delay " + std::to_string(delay);
            check(what + ": lag of the peak (frames)", p.lag, delay, 0.0);
            check(what + ": height of the peak", p.height, 1.0, 0.03);
            welch_free(&w);
        }
    }
    std::printf("2. white noise delayed by 37 frames plus independent noise of the same power\n");
    for (bool phat : {false, true}) {
        Welch w = make(nfft, false, phat ? CROSS_CORRELATION_PHAT : CROSS_CORRELATION);
        const auto x = pair(nfft * 200, 37, 0.1, false, 11);
        welch_feed(&w, x.data(), x.size() / 2, 0);
        const Peak p = peak_of(w, phat);
        const std::string what = phat ? "phase transform" : "plain";
        check(what + ": lag of the peak (frames)", p.lag, 37, 0.0);
        if (!phat) check("plain: height, the correlation coefficient 1/sqrt(2)", p.height, 1.0 / std::sqrt(2.0), 0.03);
        welch_free(&w);
    }
    std::printf("3. low-passed noise delayed by 37 frames: the phase transform's peak is narrower\n");
    {
        Welch wp = make(nfft, false, CROSS_CORRELATION), wq = make(nfft, false, CROSS_CORRELATION_PHAT);
        const auto x = pair(nfft * 60, 37, 0.0, true, 13);
        welch_feed(&wp, x.data(), x.size() / 2, 0);
        welch_feed(&wq, x.data(), x.size() / 2, 0);
        const Peak a = peak_of(wp, false), b = peak_of(wq, true);
        check("plain: lag (frames)", a.lag, 37, 0.0);
        check("phase transform: lag (frames)", b.lag, 37, 0.0);
        check("phase transform's half-height width under a quarter of the plain one's (1 = yes)",
              b.width * 4.0 < a.width ? 1.0 : 0.0, 1.0, 0.0);
        std::printf("  (half-height widths: plain %.0f frames, phase transform %.0f frames)\n", a.width, b.width);
        welch_free(&wp);
        welch_free(&wq);
    }
    std::printf("4. rejection of clipped segments\n");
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
    std::printf("5. channel b inverted, and taken with the opposite sign\n");
    {
        auto x = pair(nfft * 40, 37, 0.0, false, 7);
        for (size_t i = 0; i < x.size() / 2; ++i) x[2 * i + 1] = -x[2 * i + 1];
        for (bool phat : {false, true}) {
            const CrossForm form = phat ? CROSS_CORRELATION_PHAT : CROSS_CORRELATION;
            const std::string what = std::string(phat ? "phase transform" : "plain") + ", b inverted";
            Welch w = make(nfft, false, form);
            welch_feed(&w, x.data(), x.size() / 2, 0);
            std::vector<double> r(welch_bins(&w));
            welch_correlation(&w, phat, r.data());
            check(what + ": the value at lag 37", r[nfft / 4 + 37], -1.0, 0.03);
            check("... taken with the opposite sign: set", welch_set_cross(&w, form, 0, 1, true) ? 1.0 : 0.0, 1.0, 0.0);
            welch_feed(&w, x.data(), x.size() / 2, 0);
            const Peak p = peak_of(w, phat);
            check(what + ", taken with the opposite sign: lag of the peak (frames)", p.lag, 37, 0.0);
            check(what + ", taken with the opposite sign: height of the peak", p.height, 1.0, 0.03);
            welch_free(&w);
        }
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
    std::printf("6. one signal on both channels reads 1 at lag 0 in the plain correlation, in every mode\n");
    {
        // Each segment holds white noise at a level that changes from segment to segment and a tone whose phase
        // changes, the same on both channels: the power rows of Peak hold (each bin's largest value) and of the vector
        // average (the power of the complex mean) then differ from the mean of the products.
        struct Mode {
            const char* name;
            AverageMode avg;
            bool vector;
            uint32_t count;
        };
        const Mode modes[] = {{"linear", AVG_LINEAR, false, 0},
                              {"exponential, N = 4", AVG_EXPONENTIAL, false, 4},
                              {"Peak hold", AVG_PEAK_HOLD, false, 0},
                              {"None", AVG_NONE, false, 0},
                              {"vector, linear", AVG_LINEAR, true, 0},
                              {"vector, exponential, N = 4", AVG_EXPONENTIAL, true, 4}};
        for (uint32_t n : {1024u, 1001u}) {
            for (const Mode& md : modes) {
                WelchConfig c = {};
                c.nfft = n;
                c.hop = n;
                c.channels = 2;
                c.window = WIN_HANN;
                c.sample_rate = 48000.0;
                c.detrend_mean = true;
                c.average = md.avg;
                c.average_count = md.count;
                c.vector = md.vector;
                Welch w;
                welch_init(&w, &c);
                welch_set_cross(&w, CROSS_CORRELATION, 0, 1);
                std::mt19937_64 rng(17);
                std::normal_distribution<double> g(0.0, 0.05);
                std::vector<float> seg(2 * size_t{n});
                for (int k = 0; k < 12; ++k) {
                    const double level = 1.0 + 0.8 * std::sin(1.3 * k), phase = 2.1 * k;
                    for (uint32_t i = 0; i < n; ++i) {
                        const double v =
                            level * g(rng) + 0.3 * std::sin(2.0 * 3.14159265358979323846 * 50.0 * i / n + phase);
                        seg[2 * i] = seg[2 * i + 1] = static_cast<float>(v);
                    }
                    if (md.vector) {  // as live.cpp feeds a triggered segment
                        welch_break(&w);
                        welch_set_shift(&w, 0.0);
                    }
                    welch_feed(&w, seg.data(), n, static_cast<uint64_t>(k) * n);
                }
                std::vector<double> r(welch_bins(&w));
                welch_correlation(&w, false, r.data());
                check("N = " + std::to_string(n) + ", " + md.name + ": the value at lag 0", r[n / 4], 1.0, 1e-9);
                welch_free(&w);
            }
        }
    }
    std::printf("7. the equivalent count with overlapping segments, against the weights and the window directly\n");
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
    std::printf("8. two independent noises: the averaged cross-spectrum's power over the channels' falls as 1/M\n");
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
    std::printf("9. the correlation forms take Hann whatever the spectrum's window;"
                " the phase transform is not divided\n");
    {
        const uint32_t n = 1024;
        // a clean delay of 170 frames, 0.66 of n/4: both forms read 1 there (the phase transform, divided by the
        // window's correlation, read 1/c_w: 4.4 with HFT144D's own frames)
        for (WindowKind win : {WIN_HFT144D, WIN_HANN}) {
            for (bool phat : {false, true}) {
                WelchConfig c = {n, n / 2, 2, win, 48000.0, true, AVG_LINEAR, 0};
                Welch w;
                welch_init(&w, &c);
                welch_set_cross(&w, phat ? CROSS_CORRELATION_PHAT : CROSS_CORRELATION, 0, 1);
                const auto x = pair(size_t{n} * 400, 170, 0.0, false, 29);
                welch_feed(&w, x.data(), x.size() / 2, 0);
                std::vector<double> r(welch_bins(&w));
                welch_correlation(&w, phat, r.data());
                const std::string what =
                    std::string(win == WIN_HANN ? "spectrum's window Hann" : "spectrum's window HFT144D") + ", " +
                    (phat ? "phase transform" : "plain") + ", a clean delay of 170 frames";
                check(what + ": the value at it", r[n / 4 + 170], 1.0, 0.03);
                welch_free(&w);
            }
        }
        // the right lag within the gateway's limit, 0.7 of n/4 (gateway/src/measure.h, kCorrLagFraction), over 200
        // trials of 4 frames at 50 % overlap; the common white noise of rms 0.1 on both channels, channel b later by
        // `delay`, and each channel's own noise of rms 0.1 sqrt(5), 7 dB above it; HFT144D as the spectrum's window
        const int limit = static_cast<int>(0.7 * (n / 4));
        for (int delay : {0, 170}) {
            for (bool phat : {false, true}) {
                int right = 0;
                for (int trial = 0; trial < 200; ++trial) {
                    const size_t frames = 3 * size_t{n / 2} + n;
                    std::mt19937_64 rng(5000 + trial);
                    std::normal_distribution<double> common(0.0, 0.1), own(0.0, 0.1 * std::sqrt(5.0));
                    std::vector<double> s(frames + 256);
                    for (double& v : s) v = common(rng);
                    std::vector<float> x(2 * frames);
                    for (size_t i = 0; i < frames; ++i) {
                        x[2 * i] = static_cast<float>(s[200 + i] + own(rng));
                        x[2 * i + 1] = static_cast<float>(s[200 + i - delay] + own(rng));
                    }
                    WelchConfig c = {n, n / 2, 2, WIN_HFT144D, 48000.0, true, AVG_LINEAR, 0};
                    Welch w;
                    welch_init(&w, &c);
                    welch_set_cross(&w, phat ? CROSS_CORRELATION_PHAT : CROSS_CORRELATION, 0, 1);
                    welch_feed(&w, x.data(), frames, 0);
                    std::vector<double> r(welch_bins(&w));
                    welch_correlation(&w, phat, r.data());
                    int best = 0;
                    double big = -1.0;
                    for (int lag = -limit; lag <= limit; ++lag) {
                        const double v = std::fabs(r[n / 4 + lag]);
                        if (v > big) {
                            big = v;
                            best = lag;
                        }
                    }
                    right += best == delay;
                    welch_free(&w);
                }
                check(std::string(phat ? "phase transform" : "plain") + ", HFT144D, 4 noisy frames, delay " +
                          std::to_string(delay) + ": the right lag in trials of 200 (at least 190)",
                      right, 200.0, 10.0);
            }
        }
    }
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
