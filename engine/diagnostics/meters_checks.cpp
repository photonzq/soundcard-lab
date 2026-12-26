// Checks of the meter bank (engine/src/meters.h; notes/framework/interfaces.md, Sections 19 and 26.6) on signals whose
// answers are known. Each check prints its value, the reference, the error and the tolerance.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <vector>

#include "meters.h"
#include "nco.h"

static int g_failures = 0;
static int g_checks = 0;

static void check(const char* what, double value, double reference, double tolerance) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tolerance;
    ++g_checks;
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

// The bank switched off and on again by code 80 (Section 19.3): while off the engine feeds it nothing, and switched on
// from off it starts afresh (live_meters_init, as engine_main does), so that its first interval holds only what came
// after the pause. A loud tone before the pause, a quiet one after it, at a later input index.
static void check_restart() {
    std::printf("the bank switched off during a loud tone and on again during a quiet one\n");
    const double fs = 48000.0, loud = 0.5, quiet = 0.005;
    const double t_fast = 0.125, t_slow = 1.0, interval = 0.1;
    MeterBank m;
    meters_init(&m, fs, 1, interval);
    run(&m, tone(fs, 1000.0, loud, 2.0));
    const std::vector<float> after = tone(fs, 1000.0, quiet, interval);
    const uint64_t later = static_cast<uint64_t>(10.0 * fs);  // the input index where the bank comes on again

    MeterBank fresh = m;
    meters_init(&fresh, fs, 1, interval);  // what code 80 does when it switches the bank on from off
    const uint32_t done = meters_feed(&fresh, after.data(), later, after.size(), false);
    const double quiet_db = 20.0 * std::log10(quiet);
    // A 1 kHz tone's largest sample at 48 kHz lies at most this fraction below its peak (half a sample from it).
    const double sampled = 1.0 - std::cos(kPi / 48.0);
    check("fresh start: intervals completed by one interval of frames", done, 1, 0);
    check("fresh start: flags of the first interval (1 valid, no break)", fresh.row[MC_FLAGS], 1.0, 0.0);
    check("fresh start: time integrated (s)", fresh.row[MC_LEQ_SECONDS], interval, 1e-6);
    check("fresh start: peak hold, the quiet tone's (FS)", fresh.row[MC_PEAK_HOLD], quiet, quiet * sampled);
    check("fresh start: LZeq, the quiet tone's (dB)", fresh.row[MC_LZEQ], quiet_db, 0.05);
    // The time weightings rise from no signal, as after an open of the input: the level times 1 - exp(-T / tau).
    check("fresh start: LZF after one interval, rising with Fast from nothing (dB)", fresh.row[MC_LZF],
          quiet_db + 10.0 * std::log10(1.0 - std::exp(-interval / t_fast)), 0.1);
    check("fresh start: LZS after one interval, rising with Slow from nothing (dB)", fresh.row[MC_LZS],
          quiet_db + 10.0 * std::log10(1.0 - std::exp(-interval / t_slow)), 0.1);

    // Without the fresh start (a new interval only, as code 80 does while the bank is on) the time weightings and the
    // holds carry the loud tone across the pause: the Slow level stays near the loud tone's, some 39 dB too high.
    MeterBank kept = m;
    meters_set_interval(&kept, interval);
    meters_feed(&kept, after.data(), later, after.size(), false);
    const double ms_paused = m.ch[0].ms_slow[MW_Z];  // the Slow mean square as the pause left it
    const double ms_quiet = quiet * quiet / 2.0, k = std::exp(-interval / t_slow);
    check("without it: LZS after one interval, still near the loud tone's (dB)", kept.row[MC_LZS],
          10.0 * std::log10(2.0 * (ms_paused * k + ms_quiet * (1.0 - k))), 0.1);
    check("without it: peak hold, still the loud tone's (FS)", kept.row[MC_PEAK_HOLD], loud, loud * sampled);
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

// ---- harmonic readings (interfaces.md, Section 26.6) ----------------------------------------------------------------

static double ref_radians(const DemodRef& r, uint64_t n) { return nco_radians(r.phase0 + (n - r.index0) * r.step); }

// Two channels on input indices first .. first + n - 1, against the reference's phase phi: input 0 is
// 0.5 sin(phi) + 0.005 sin(2 phi + 0.7) + 0.002 sin(3 phi - 1.1) + 0.001 sin(5 phi + 0.2) + 0.003 (no 4th harmonic),
// input 1 is 0.1 sin(phi + 0.4). A second reference, if given, takes over from index `change` on.
static std::vector<float> harmonic_signal(const DemodRef& ref, uint64_t first, uint64_t n, const DemodRef* after = nullptr,
                                          uint64_t change = 0) {
    std::vector<float> x(2 * n);
    for (uint64_t i = 0; i < n; ++i) {
        const uint64_t idx = first + i;
        const double p = after && idx >= change ? ref_radians(*after, idx) : ref_radians(ref, idx);
        x[2 * i] = static_cast<float>(0.5 * std::sin(p) + 0.005 * std::sin(2 * p + 0.7) + 0.002 * std::sin(3 * p - 1.1) +
                                      0.001 * std::sin(5 * p + 0.2) + 0.003);
        x[2 * i + 1] = static_cast<float>(0.1 * std::sin(p + 0.4));
    }
    return x;
}

// Feed two-channel frames from index first in blocks of 480 (an interval of 4800 frames completes at most once per
// block) and keep the rows of every interval completed; after_break marks the first block.
static std::vector<std::vector<float>> feed_rows(MeterBank* m, const std::vector<float>& x, uint64_t first,
                                                 bool after_break = false) {
    std::vector<std::vector<float>> rows;
    const uint64_t n = x.size() / 2;
    for (uint64_t i = 0; i < n; i += 480) {
        const uint64_t len = std::min<uint64_t>(480, n - i);
        if (meters_feed(m, x.data() + 2 * i, first + i, len, after_break && i == 0) > 0)
            rows.emplace_back(m->row, m->row + 2 * kMeterColumns);
    }
    return rows;
}

static double degrees(double rad) { return rad * 180.0 / kPi; }

static void check_harmonic_readings() {
    std::printf("harmonic readings: known harmonics and phases on two inputs, both windows, intervals of 0.1 s\n");
    const double fs = 48000.0;
    const double thd = std::sqrt(0.005 * 0.005 + 0.002 * 0.002 + 0.001 * 0.001) / 0.5;
    for (double f : {1000.0, 997.0}) {
        for (HarmonicsWindow w : {HARM_PERIODS, HARM_HANN}) {
            char label[96], name[200];
            std::snprintf(label, sizeof label, "%.0f Hz, %s", f, w == HARM_HANN ? "Hann" : "whole periods");
            MeterBank m;
            meters_init(&m, fs, 2, 0.1);
            meters_harmonics_set(&m, true, w);
            const DemodRef ref = {123, 0x0123456789ABCDEFull, nco_step(f, fs), 0.0};
            meters_harmonics_reference(&m, true, &ref, 0, 0);
            const auto rows = feed_rows(&m, harmonic_signal(ref, 0, 48000), 0);
            int readings = 0;
            for (const auto& r : rows) readings += r[MC_H_FLAGS] == 3.0f;
            std::snprintf(name, sizeof name, "%s: intervals with a reading, of 10", label);
            check(name, readings, 10, 0);
            const float* r0 = rows.back().data();
            const float* r1 = r0 + kMeterColumns;
            std::snprintf(name, sizeof name, "%s: flags (a reading, on)", label);
            check(name, r0[MC_H_FLAGS], 3, 0);
            std::snprintf(name, sizeof name, "%s: f (Hz)", label);
            check(name, r0[MC_H_FREQ], f, 1e-3);
            std::snprintf(name, sizeof name, "%s: input 0, fundamental, 20 log10 0.5 (dB)", label);
            check(name, r0[MC_H_LEVEL], 20.0 * std::log10(0.5), 1e-4);
            std::snprintf(name, sizeof name, "%s: input 0, phase (degrees)", label);
            check(name, r0[MC_H_PHASE], 0.0, 1e-4);
            std::snprintf(name, sizeof name, "%s: input 0, THD of harmonics 2, 3 and 5 (dB)", label);
            check(name, r0[MC_H_THD], 20.0 * std::log10(thd), 1e-3);
            std::snprintf(name, sizeof name, "%s: input 0, 2nd harmonic, 20 log10(0.005 / 0.5) (dBc)", label);
            check(name, r0[MC_H2], -40.0, 1e-3);
            std::snprintf(name, sizeof name, "%s: input 0, 3rd harmonic (dBc)", label);
            check(name, r0[MC_H2 + 1], 20.0 * std::log10(0.002 / 0.5), 1e-3);
            std::snprintf(name, sizeof name, "%s: input 0, 4th harmonic (absent) below -120 dBc (1 = yes)", label);
            check(name, r0[MC_H2 + 2] < -120.0f, 1, 0);
            std::snprintf(name, sizeof name, "%s: input 0, 5th harmonic (dBc)", label);
            check(name, r0[MC_H2 + 3], 20.0 * std::log10(0.001 / 0.5), 1e-3);
            // 4800 frames hold 100 periods of 1 kHz and 99.7 of 997 Hz.
            std::snprintf(name, sizeof name, "%s: periods used", label);
            check(name, r0[MC_H_PERIODS], w == HARM_HANN ? 0 : (f == 1000.0 ? 100 : 99), 0);
            std::snprintf(name, sizeof name, "%s: input 1, fundamental, 20 log10 0.1 (dB)", label);
            check(name, r1[MC_H_LEVEL], -20.0, 1e-4);
            std::snprintf(name, sizeof name, "%s: input 1, phase, 0.4 rad (degrees)", label);
            check(name, r1[MC_H_PHASE], degrees(0.4), 1e-4);
        }
    }

    std::printf("harmonic readings: no reading across a change of the tone, a break, or while the tone is off\n");
    {
        // 1 kHz until input index 16900, then 1.5 kHz, phase-continuous; the change is announced while the meters have
        // read 14400 frames, ahead of its frames, with a ramp of 480 frames.
        MeterBank m;
        meters_init(&m, fs, 2, 0.1);
        meters_harmonics_set(&m, true, HARM_PERIODS);
        const DemodRef ref1 = {0, 0, nco_step(1000.0, fs), 0.0};
        const uint64_t change = 16900;
        const DemodRef ref2 = {change, ref1.phase0 + change * ref1.step, nco_step(1500.0, fs), 0.0};
        meters_harmonics_reference(&m, true, &ref1, 0, 0);
        const std::vector<float> x = harmonic_signal(ref1, 0, 48000, &ref2, change);
        auto rows = feed_rows(&m, std::vector<float>(x.begin(), x.begin() + 2 * 14400), 0);
        meters_harmonics_reference(&m, true, &ref2, change, 480);
        const auto more = feed_rows(&m, std::vector<float>(x.begin() + 2 * 14400, x.end()), 14400);
        rows.insert(rows.end(), more.begin(), more.end());
        check("interval 0.2 to 0.3 s, before the change: a reading (flags)", rows[2][MC_H_FLAGS], 3, 0);
        check("interval 0.2 to 0.3 s: f (Hz)", rows[2][MC_H_FREQ], 1000.0, 1e-3);
        check("interval 0.3 to 0.4 s, which holds the change at 0.352 s: no reading (flags: on only)",
              rows[3][MC_H_FLAGS], 2, 0);
        check("interval 0.3 to 0.4 s: frequency column empty", rows[3][MC_H_FREQ], 0, 0);
        check("interval 0.4 to 0.5 s, after the change and its ramp: a reading (flags)", rows[4][MC_H_FLAGS], 3, 0);
        check("interval 0.4 to 0.5 s: f (Hz)", rows[4][MC_H_FREQ], 1500.0, 1e-3);
        check("interval 0.4 to 0.5 s: input 0, fundamental (dB)", rows[4][MC_H_LEVEL], 20.0 * std::log10(0.5), 1e-4);
    }
    {
        // A change announced after its frames were read (late): the interval under way gives no reading; and a break.
        MeterBank m;
        meters_init(&m, fs, 2, 0.1);
        meters_harmonics_set(&m, true, HARM_HANN);
        const DemodRef ref = {0, 0, nco_step(1000.0, fs), 0.0};
        meters_harmonics_reference(&m, true, &ref, 0, 0);
        const std::vector<float> x = harmonic_signal(ref, 0, 48000);
        auto rows = feed_rows(&m, std::vector<float>(x.begin(), x.begin() + 2 * 12000), 0);
        meters_harmonics_reference(&m, true, &ref, 10000, 0);  // a change at 10000, announced at 12000
        auto more = feed_rows(&m, std::vector<float>(x.begin() + 2 * 12000, x.begin() + 2 * 24000), 12000);
        rows.insert(rows.end(), more.begin(), more.end());
        more = feed_rows(&m, std::vector<float>(x.begin() + 2 * 24000, x.end()), 24000, true);  // after a break
        rows.insert(rows.end(), more.begin(), more.end());
        check("a change announced late: the interval under way (0.2 to 0.3 s) gives no reading (flags)",
              rows[2][MC_H_FLAGS], 2, 0);
        check("the interval after it gives a reading (flags)", rows[3][MC_H_FLAGS], 3, 0);
        check("a break at 0.5 s: the interval that holds it gives no reading (flags)", rows[5][MC_H_FLAGS], 2, 0);
        check("the interval after the break gives a reading (flags)", rows[6][MC_H_FLAGS], 3, 0);
        // The tone stops: no reading, and no frame is read for it any more.
        const uint64_t fed = m.h_fed;
        meters_harmonics_reference(&m, false, nullptr, 0, 0);
        more = feed_rows(&m, harmonic_signal(ref, 48000, 9600), 48000);
        check("the tone stopped: no reading (flags: on only)", more.back()[MC_H_FLAGS], 2, 0);
        check("the tone stopped: frames read for the harmonics since", static_cast<double>(m.h_fed - fed), 0, 0);
        // Switched off: the columns are empty and nothing is read.
        meters_harmonics_reference(&m, true, &ref, 0, 0);
        meters_harmonics_set(&m, false, HARM_HANN);
        more = feed_rows(&m, harmonic_signal(ref, 57600, 9600), 57600);
        check("switched off: flags 0 (bit 1 clear)", more.back()[MC_H_FLAGS], 0, 0);
        check("switched off: frames read for the harmonics since", static_cast<double>(m.h_fed - fed), 0, 0);
    }
    {
        // Never switched on: columns 26 to 47 stay zero and nothing is read.
        MeterBank m;
        meters_init(&m, fs, 2, 0.1);
        const DemodRef ref = {0, 0, nco_step(1000.0, fs), 0.0};
        meters_harmonics_reference(&m, true, &ref, 0, 0);  // ignored while off
        const auto rows = feed_rows(&m, harmonic_signal(ref, 0, 48000), 0);
        double sum = 0.0;
        for (const auto& r : rows)
            for (uint32_t c = 0; c < 2; ++c)
                for (uint32_t k = MC_H_FLAGS; k < kMeterColumns; ++k) sum += std::fabs(r[c * kMeterColumns + k]);
        check("never on: columns 26 to 47 of every interval, sum of magnitudes", sum, 0, 0);
        check("never on: frames read for the harmonics", static_cast<double>(m.h_fed), 0, 0);
        check("the other columns still filled: rms of input 0 (FS)", rows.back()[MC_RMS],
              std::sqrt(0.125 + (0.005 * 0.005 + 0.002 * 0.002 + 0.001 * 0.001) / 2.0 + 0.003 * 0.003), 1e-4);
    }
}

// ---- the peaks of each method (meters.h, MeterPeakMethod; framework_plan.md, Sections 155.7 and 155.11) -------------

// a cos(2 pi f (n - c) / fs): with c = 0.5 and f = fs / m every peak lies midway between two samples, the worst place
static std::vector<float> cosine(double fs, double f, double a, double c, size_t frames) {
    std::vector<float> x(frames);
    for (size_t i = 0; i < frames; ++i)
        x[i] = static_cast<float>(a * std::cos(2.0 * kPi * f * (static_cast<double>(i) - c) / fs));
    return x;
}

// The row of the last interval of x (mono, 48 kHz, intervals of 0.1 s) read with a method.
static std::vector<float> run_method(uint32_t method, const std::vector<float>& x) {
    MeterBank m;
    meters_init(&m, 48000.0, 1, 0.1);
    meters_set_peaks(&m, method);
    return run(&m, x);
}

static double db(double r) { return 20.0 * std::log10(r); }

static void check_peak_methods() {
    std::printf("peaks of tones whose peaks fall midway between samples, by each method (plan Section 155.11)\n");
    const double fs = 48000.0;
    const size_t n = 9600;  // two intervals: the second is read, the steps long warmed up
    {
        const std::vector<float> r = run_method(MP_SAMPLES, cosine(fs, fs / 4, 0.5, 0.5, n));
        check("samples, a tone at fs/4: peak, 0.5 cos(pi/4) (FS)", r[MC_PEAK], 0.5 * std::cos(kPi / 4), 1e-6);
        check("  the row's method (0, the samples)", r[MC_PEAK_METHOD], MP_SAMPLES, 0);
    }
    for (int m : {4, 16}) {  // the parabola through the samples: Eq. (550) with L = 1, h / 2 = pi / m
        const std::vector<float> r = run_method(MP_PARABOLA, cosine(fs, fs / m, 0.5, 0.5, n));
        const double a = kPi / m, want = 0.5 * std::cos(a) * (1.0 + 0.5 * std::sin(a) * std::sin(a));
        char what[128];
        std::snprintf(what, sizeof what, "parabola, a tone at fs/%d: peak, Eq. (550) 0.5 cos(pi/%d)(1 + sin^2/2) (FS)", m,
                      m);
        check(what, r[MC_PEAK], want, 1e-6);
        std::snprintf(what, sizeof what, "  minimum, the same below (FS)");
        check(what, r[MC_MIN], -want, 1e-6);
    }
    {
        const std::vector<float> r = run_method(MP_PARABOLA, cosine(fs, fs / 4, 0.5, 0.5, n));
        check("  the row's method (1, the parabola)", r[MC_PEAK_METHOD], MP_PARABOLA, 0);
    }
    for (int m : {3, 4, 8}) {  // four points a frame and a parabola: within 0.05 dB (Table 371: -0.030 to +0.018)
        const std::vector<float> r = run_method(MP_OVERSAMPLE, cosine(fs, fs / m, 0.5, 0.5, n));
        char what[128];
        std::snprintf(what, sizeof what, "4x and a parabola, a tone at fs/%d: peak against 0.5 (dB)", m);
        check(what, db(r[MC_PEAK] / 0.5), 0.0, 0.05);
        std::snprintf(what, sizeof what, "  peak to peak against 1.0 (dB)");
        check(what, db(r[MC_PKPK] / 1.0), 0.0, 0.05);
    }
    {
        // 0.45 fs: its peaks take 20 places a period apart; the reading within -0.1 to +0.05 dB (Table 371: -0.085 to
        // +0.033 for a single peak at the worst place)
        const std::vector<float> r = run_method(MP_OVERSAMPLE, cosine(fs, 0.45 * fs, 0.5, 0.3, n));
        check("4x and a parabola, a tone at 0.45 fs: peak against 0.5 (dB; -0.1 to +0.05)", db(r[MC_PEAK] / 0.5),
              -0.025, 0.075);
        check("  the row's method (2, four points a frame)", r[MC_PEAK_METHOD], MP_OVERSAMPLE, 0);
        const std::vector<float> s = run_method(MP_SAMPLES, cosine(fs, 0.45 * fs, 0.5, 0.3, n));
        std::printf("  (the samples read %.3f dB against 0.5 here)\n", db(s[MC_PEAK] / 0.5));
    }
    for (uint32_t method : {MP_PARABOLA, MP_OVERSAMPLE}) {  // DC passes the steps unchanged (normalised taps)
        const std::vector<float> r = run_method(method, std::vector<float>(n, 0.5f));
        char what[128];
        std::snprintf(what, sizeof what, "method %u, DC of 0.5: maximum, minimum and peak (FS)", method);
        check(what, std::max({std::fabs(r[MC_MAX] - 0.5), std::fabs(r[MC_MIN] - 0.5), std::fabs(r[MC_PEAK] - 0.5)}),
              0.0, 1e-6);
    }
}

static void check_peak_over_flag() {
    std::printf("the flag of a true peak above full scale while no sample reaches it (flags bit 3)\n");
    const double fs = 48000.0;
    const size_t n = 9600;
    // a tone at fs/4 of 1.2, its peaks midway: the samples reach 1.2 cos(pi/4) = 0.849, the true peak 1.2
    const std::vector<float> loud = cosine(fs, fs / 4, 1.2, 0.5, n);
    const std::vector<float> r0 = run_method(MP_SAMPLES, loud), r1 = run_method(MP_PARABOLA, loud),
                             r2 = run_method(MP_OVERSAMPLE, loud);
    check("samples: no flag (flags 1, valid)", r0[MC_FLAGS], 1, 0);
    check("parabola: flagged (flags 9, valid + over), its peak 1.2 x 0.884", r1[MC_FLAGS], 9, 0);
    check("4x: flagged (flags 9, valid + over)", r2[MC_FLAGS], 9, 0);
    check("  4x: the true peak (FS)", r2[MC_PEAK], 1.2, 1.2 * 0.006);
    // a tone of 0.9: below full scale, no flag
    const std::vector<float> r3 = run_method(MP_OVERSAMPLE, cosine(fs, fs / 4, 0.9, 0.5, n));
    check("4x, a tone of 0.9: no flag (flags 1)", r3[MC_FLAGS], 1, 0);
    // a tone of 1.5 with peaks on samples: the samples reach full scale (Clipped), so no inter-sample flag
    const std::vector<float> r4 = run_method(MP_OVERSAMPLE, cosine(fs, fs / 4, 1.5, 0.0, n));
    check("4x, samples at 1.5: Clipped and no inter-sample flag (flags 5)", r4[MC_FLAGS], 5, 0);
}

static void check_peak_lag_and_break() {
    std::printf("the four points' lag of kMeterPeakLag frames, a break, and a new method\n");
    const double fs = 48000.0;
    {
        // one sample of 0.5 at frame 4790, 10 frames before the first interval ends: the samples put it in the first
        // interval; the four points stand for it 18 frames later, in the second, where every sample is 0
        std::vector<float> x(9600, 0.0f);
        x[4790] = 0.5f;
        MeterBank m;
        meters_init(&m, fs, 1, 0.1);
        meters_set_peaks(&m, MP_OVERSAMPLE);
        meters_feed(&m, x.data(), 0, 4800, false);
        check("4x: the first interval's maximum, the sample (FS)", m.row[MC_MAX], 0.5, 1e-6);
        meters_feed(&m, x.data() + 4800, 4800, 4800, false);
        check("  the second's, from the points made 18 frames late (FS)", m.row[MC_MAX], 0.5, 1e-6);
        MeterBank s;
        meters_init(&s, fs, 1, 0.1);
        meters_feed(&s, x.data(), 0, 4800, false);
        meters_feed(&s, x.data() + 4800, 4800, 4800, false);
        check("  with the samples the second's maximum is 0 (FS)", s.row[MC_MAX], 0.0, 0.0);
    }
    {
        // a tone of 0.9, then a break and a tone of 0.3: the steps start again, so the first interval after the break
        // holds no point of the loud tone
        MeterBank m;
        meters_init(&m, fs, 1, 0.1);
        meters_set_peaks(&m, MP_OVERSAMPLE);
        const std::vector<float> loud = cosine(fs, 1000.0, 0.9, 0.0, 4800), quiet = cosine(fs, 1000.0, 0.3, 0.0, 9600);
        meters_feed(&m, loud.data(), 0, 4800, false);
        check("4x: the loud interval's peak (FS; the steps' ripple, 0.01 dB)", m.row[MC_PEAK], 0.9, 1e-3);
        meters_feed(&m, quiet.data(), 4800, 4800, true);
        check("  the first interval after the break: the quiet tone's peak (FS)", m.row[MC_PEAK], 0.3, 1e-3);
        check("  flagged with the break (flags 3)", m.row[MC_FLAGS], 3, 0);
    }
    {
        // a new method starts the holds again
        MeterBank m;
        meters_init(&m, fs, 1, 0.1);
        const std::vector<float> loud = cosine(fs, 1000.0, 0.8, 0.0, 4800), quiet = cosine(fs, 1000.0, 0.4, 0.0, 4800);
        meters_feed(&m, loud.data(), 0, 4800, false);
        check("samples: the peak hold after a tone of 0.8 (FS)", m.row[MC_PEAK_HOLD], 0.8, 1e-4);
        meters_set_peaks(&m, MP_OVERSAMPLE);
        meters_feed(&m, quiet.data(), 4800, 4800, false);
        check("  after the method changed to 4x and a tone of 0.4 (FS)", m.row[MC_PEAK_HOLD], 0.4, 1e-3);
    }
}

int main() {
    check_weighting_filters();
    check_low_rates();
    check_tone_levels();
    check_weighted_tone();
    check_time_weighting();
    check_leq_and_holds();
    check_noise_weighting();
    check_restart();
    check_break_flag();
    check_harmonic_readings();
    check_peak_methods();
    check_peak_over_flag();
    check_peak_lag_and_break();
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
    if (g_failures == 0)
        std::printf("all checks passed\n");
    else
        std::printf("%d checks failed\n", g_failures);
    return g_failures ? 1 : 0;
}
