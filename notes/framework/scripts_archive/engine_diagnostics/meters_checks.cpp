// Checks of the meter bank (engine/src/meters.h; notes/framework/interfaces.md, Section 19) on signals whose answers
// are known. Each check prints its value, the reference, the error and the tolerance.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <vector>

#include "meters.h"

static int g_failures = 0;

static void check(const char* what, double value, double reference, double tolerance) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tolerance;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.6g, reference %.6g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", what, value,
                reference, err, tolerance);
}

static constexpr double kPi = 3.14159265358979323846;

// The analytic A and C weightings of IEC 61672-1, Annex E, in dB, 0 at 1 kHz.
static double analytic_db(MeterWeighting w, double f) {
    const double f1 = 20.598997, f2 = 107.65265, f3 = 737.86223, f4 = 12194.217;
    auto ra = [&](double x) {
        const double s = x * x;
        return (f4 * f4 * s * s) / ((s + f1 * f1) * std::sqrt((s + f2 * f2) * (s + f3 * f3)) * (s + f4 * f4));
    };
    auto rc = [&](double x) {
        const double s = x * x;
        return (f4 * f4 * s) / ((s + f1 * f1) * (s + f4 * f4));
    };
    if (w == MW_A) return 20.0 * std::log10(ra(f) / ra(1000.0));
    if (w == MW_C) return 20.0 * std::log10(rc(f) / rc(1000.0));
    return 0.0;
}

// Feed a mono signal in blocks of 480 frames and return the last published row.
static std::vector<float> run(MeterBank* m, const std::vector<float>& x, uint64_t* intervals = nullptr) {
    uint64_t n = 0;
    for (size_t i = 0; i < x.size(); i += 480) {
        const size_t len = std::min<size_t>(480, x.size() - i);
        n += meters_feed(m, x.data() + i, i, len, false);
    }
    if (intervals) *intervals = n;
    return std::vector<float>(m->row, m->row + kMeterColumns);
}

static std::vector<float> tone(double fs, double f, double a, double seconds, double start = 0.0) {
    std::vector<float> x(static_cast<size_t>(seconds * fs));
    for (size_t i = 0; i < x.size(); ++i) {
        const double t = static_cast<double>(i) / fs;
        x[i] = t >= start ? static_cast<float>(a * std::sin(2.0 * kPi * f * t + 0.3)) : 0.0f;
    }
    return x;
}

static void check_weighting_filters() {
    std::printf("weighting filters against the analytic curves\n");
    const double fl[] = {20.0, 31.5, 100.0, 1000.0, 4000.0, 8000.0, 10000.0, 12500.0};
    for (double fs : {48000.0, 96000.0}) {
        double worst_a = 0.0, worst_c = 0.0;
        for (double f : fl) {
            worst_a = std::fmax(worst_a, std::fabs(20.0 * std::log10(meters_weighting_gain(fs, MW_A, f)) -
                                                   analytic_db(MW_A, f)));
            worst_c = std::fmax(worst_c, std::fabs(20.0 * std::log10(meters_weighting_gain(fs, MW_C, f)) -
                                                   analytic_db(MW_C, f)));
        }
        char name[128];
        std::snprintf(name, sizeof(name), "fs %.0f Hz: A, largest deviation from 20 Hz to 12.5 kHz (dB)", fs);
        check(name, worst_a, 0.0, fs < 60000.0 ? 0.75 : 0.25);
        std::snprintf(name, sizeof(name), "fs %.0f Hz: C, largest deviation from 20 Hz to 12.5 kHz (dB)", fs);
        check(name, worst_c, 0.0, fs < 60000.0 ? 0.75 : 0.25);
    }
    check("fs 48 kHz: A at 16 kHz, deviation (dB)",
          20.0 * std::log10(meters_weighting_gain(48000.0, MW_A, 16000.0)) - analytic_db(MW_A, 16000.0), -3.04, 0.1);
    check("fs 48 kHz: A at 1 kHz (dB)", 20.0 * std::log10(meters_weighting_gain(48000.0, MW_A, 1000.0)), 0.0, 1e-9);
}

// Below 27.1 kHz the A and C filters use the plain bilinear transform for their double pole at 12.2 kHz, which a
// transform prewarped to that frequency would put outside the unit circle at 16 to 24 kHz: a 1 kHz tone then reads
// its level through A and C, and 10 s of full-scale noise leaves every level finite.
static void check_low_rates() {
    std::printf("the A and C weightings at low sample rates\n");
    for (double fs : {16000.0, 22050.0, 24000.0}) {
        MeterBank m;
        meters_init(&m, fs, 1, 0.1);
        const std::vector<float> r = run(&m, tone(fs, 1000.0, 0.5, 2.0));
        char name[128];
        std::snprintf(name, sizeof name, "fs %.0f Hz: LAF of a 1 kHz tone of amplitude 0.5 (dB)", fs);
        check(name, r[MC_LAF], 20.0 * std::log10(0.5), 0.02);
        std::snprintf(name, sizeof name, "fs %.0f Hz: LCF of the same tone (dB)", fs);
        check(name, r[MC_LCF], 20.0 * std::log10(0.5), 0.02);
        std::vector<float> noise(static_cast<size_t>(10.0 * fs));
        uint64_t s = 99;
        for (float& v : noise) {
            s = s * 6364136223846793005ull + 1442695040888963407ull;
            v = static_cast<float>(2.0 * (static_cast<double>(s >> 11) / 9007199254740992.0) - 1.0);
        }
        MeterBank n;
        meters_init(&n, fs, 1, 0.1);
        const std::vector<float> q = run(&n, noise);
        const bool finite = std::isfinite(q[MC_LAF]) && std::isfinite(q[MC_LCF]) && q[MC_LAF] < 10.0 && q[MC_LCF] < 10.0;
        std::snprintf(name, sizeof name, "fs %.0f Hz: LAF and LCF of 10 s of full-scale noise finite, below +10 dB (1 = yes)",
                      fs);
        check(name, finite ? 1.0 : 0.0, 1.0, 0.0);
    }
}

static void check_tone_levels() {
    std::printf("a 1 kHz tone of amplitude 0.5 over 2 s\n");
    const double fs = 48000.0;
    MeterBank m;
    meters_init(&m, fs, 1, 0.1);
    uint64_t intervals = 0;
    const std::vector<float> r = run(&m, tone(fs, 1000.0, 0.5, 2.0), &intervals);
    const double level = 20.0 * std::log10(0.5);  // a sine of amplitude a reads 20 log10 a dB re a full-scale sine
    check("intervals of 0.1 s in 2 s", static_cast<double>(intervals), 20.0, 0.0);
    check("interval length (s)", r[MC_INTERVAL_S], 0.1, 1e-6);
    check("rms, 0.5 / sqrt(2) (FS)", r[MC_RMS], 0.5 / std::sqrt(2.0), 1e-4);
    check("mean (FS)", r[MC_MEAN], 0.0, 1e-4);
    // 48 samples per period miss the true peak by at most 1 - cos(pi / 48) of the amplitude.
    const double miss = 1.0 - std::cos(kPi / 48.0);
    check("peak to peak, 1.0 less up to 2 * 0.5 * (1 - cos(pi / 48)) (FS)", r[MC_PKPK], 1.0 - miss / 2.0, miss / 2.0);
    check("crest factor, sqrt(2) less up to the missed peak", r[MC_CREST], std::sqrt(2.0) * (1.0 - miss / 2.0),
          std::sqrt(2.0) * miss / 2.0);
    check("LZF, 20 log10 0.5 (dB)", r[MC_LZF], level, 0.02);
    // Slow (1 s) started from zero has reached 1 - exp(-2) of the mean square after 2 s.
    check("LZS, 10 log10(1 - e^-2) below the level after 2 s (dB)", r[MC_LZS],
          level + 10.0 * std::log10(1.0 - std::exp(-2.0)), 0.02);
    check("LAF equals LZF at 1 kHz (dB)", r[MC_LAF], level, 0.02);
    check("LCF equals LZF at 1 kHz (dB)", r[MC_LCF], level, 0.02);
    check("LZeq over 2 s (dB)", r[MC_LZEQ], level, 0.02);
    check("flags: valid, no break, no clipping", r[MC_FLAGS], 1.0, 0.0);
    check("Leq time (s)", r[MC_LEQ_SECONDS], 2.0, 1e-6);
}

static void check_weighted_tone() {
    std::printf("a 100 Hz tone: the A and C levels lie below the Z level by the weightings\n");
    const double fs = 48000.0;
    MeterBank m;
    meters_init(&m, fs, 1, 0.1);
    const std::vector<float> r = run(&m, tone(fs, 100.0, 0.5, 3.0));
    check("LAS - LZS, A at 100 Hz (dB)", r[MC_LAS] - r[MC_LZS], analytic_db(MW_A, 100.0), 0.05);
    check("LCS - LZS, C at 100 Hz (dB)", r[MC_LCS] - r[MC_LZS], analytic_db(MW_C, 100.0), 0.05);
}

static void check_time_weighting() {
    std::printf("time weighting: the decay after a tone stops\n");
    const double fs = 48000.0;
    // 2 s of tone, then silence; sample the levels 0.1 s and 0.6 s into the silence.
    std::vector<float> x = tone(fs, 1000.0, 0.5, 2.6);
    for (size_t i = static_cast<size_t>(2.0 * fs); i < x.size(); ++i) x[i] = 0.0f;
    MeterBank m;
    meters_init(&m, fs, 1, 0.1);
    double f1 = 0, f2 = 0, s1 = 0, s2 = 0;
    for (size_t i = 0; i < x.size(); i += 480) {
        if (meters_feed(&m, x.data() + i, i, 480, false)) {
            const double t = static_cast<double>(i + 480) / fs;
            if (std::fabs(t - 2.1) < 1e-6) { f1 = m.row[MC_LZF]; s1 = m.row[MC_LZS]; }
            if (std::fabs(t - 2.6) < 1e-6) { f2 = m.row[MC_LZF]; s2 = m.row[MC_LZS]; }
        }
    }
    const double slope_fast = 10.0 * std::log10(std::exp(1.0)) / 0.125;  // dB/s
    const double slope_slow = 10.0 * std::log10(std::exp(1.0)) / 1.0;
    check("Fast decays 34.7 dB/s: drop over 0.5 s (dB)", f1 - f2, 0.5 * slope_fast, 0.05);
    check("Slow decays 4.34 dB/s: drop over 0.5 s (dB)", s1 - s2, 0.5 * slope_slow, 0.05);
    check("largest Fast level since the reset (dB)", m.row[MC_LZFMAX], 20.0 * std::log10(0.5), 0.05);
}

static void check_leq_and_holds() {
    std::printf("Leq of a tone on for half the time, holds and reset\n");
    const double fs = 48000.0;
    MeterBank m;
    meters_init(&m, fs, 1, 0.5);
    std::vector<float> r = run(&m, tone(fs, 1000.0, 0.5, 4.0, 2.0));
    check("LZeq, 3.01 dB below the tone's level (dB)", r[MC_LZEQ], 20.0 * std::log10(0.5) - 10.0 * std::log10(2.0), 0.02);
    check("peak hold (FS)", r[MC_PEAK_HOLD], 0.5, 1e-3);
    meters_reset(&m);
    std::vector<float> y(static_cast<size_t>(fs), 0.0f);
    for (size_t i = 0; i < y.size(); ++i) y[i] = 0.25f;  // a constant after the reset
    r = run(&m, y);
    check("after the reset: peak hold of a constant 0.25 (FS)", r[MC_PEAK_HOLD], 0.25, 1e-6);
    check("after the reset: Leq time (s)", r[MC_LEQ_SECONDS], 1.0, 1e-6);
    check("a constant: mean 0.25 (FS)", r[MC_MEAN], 0.25, 1e-6);
    check("a constant: ac rms 0 (FS)", r[MC_AC_RMS], 0.0, 1e-4);
}

static void check_noise_weighting() {
    std::printf("white noise: LAeq - LZeq against the A filter's noise bandwidth\n");
    const double fs = 48000.0;
    const size_t n = static_cast<size_t>(20.0 * fs);
    std::vector<float> x(n);
    uint64_t s = 12345;
    for (size_t i = 0; i < n; ++i) {  // uniform noise from a 64-bit LCG, mean 0
        s = s * 6364136223846793005ULL + 1442695040888963407ULL;
        x[i] = static_cast<float>((static_cast<double>(s >> 11) / 9007199254740992.0 - 0.5) * 0.2);
    }
    MeterBank m;
    meters_init(&m, fs, 1, 1.0);
    const std::vector<float> r = run(&m, x);
    double acc = 0.0;
    const int steps = 240000;
    for (int i = 1; i < steps; ++i) {
        const double f = 0.5 * fs * i / steps;
        const double g = meters_weighting_gain(fs, MW_A, f);
        acc += g * g;
    }
    const double expected = 10.0 * std::log10(acc / steps);
    check("LAeq - LZeq of white noise (dB)", r[MC_LAEQ] - r[MC_LZEQ], expected, 0.1);
}

static void check_break_flag() {
    std::printf("a break in the data\n");
    MeterBank m;
    meters_init(&m, 48000.0, 1, 0.1);
    std::vector<float> x = tone(48000.0, 1000.0, 0.25, 0.05);
    meters_feed(&m, x.data(), 0, x.size(), false);
    meters_feed(&m, x.data(), 4800, x.size(), true);  // the second half of the interval follows a break
    check("flags of the interval with the break: valid and break", m.row[MC_FLAGS], 3.0, 0.0);
}

int main() {
    check_weighting_filters();
    check_low_rates();
    check_tone_levels();
    check_weighted_tone();
    check_time_weighting();
    check_leq_and_holds();
    check_noise_weighting();
    check_break_flag();
    if (g_failures == 0)
        std::printf("all checks passed\n");
    else
        std::printf("%d checks failed\n", g_failures);
    return g_failures ? 1 : 0;
}
