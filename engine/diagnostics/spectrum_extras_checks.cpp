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
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
