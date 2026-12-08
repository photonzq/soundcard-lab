// Checks of the engine's signal generation and processing: the generator's sources, the spectrum's averaging and
// cross-spectra, the scope trigger, and the frequency-response methods. Each check prints its value, the reference,
// the error and the tolerance, as in core_checks.cpp. No audio device is needed.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

#include "demod.h"
#include "feedback.h"
#include "fft.h"
#include "gen_commands.h"
#include "generator.h"
#include "lockin.h"
#include "nco.h"
#include "fra.h"
#include "spectrum.h"
#include "trigger.h"
#include "xspectrum.h"

static int g_failures = 0;
static const double kPiD = 3.14159265358979323846;
static const uint32_t kFs = 48000;

static void check(const char* what, double value, double reference, double tolerance) {
    double err = std::fabs(value - reference);
    bool ok = err <= tolerance;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", what, value,
                reference, err, tolerance);
}

static std::vector<float> render(Generator* g, uint32_t frames, uint64_t first = 0) {
    std::vector<float> out(static_cast<size_t>(frames) * g->channels);
    gen_render(g, first, frames, out.data());
    return out;
}

// Amplitude of the component at frequency f (Hz) over the whole block, by demodulation with a Hann window.
static double amplitude_at(const std::vector<float>& x, double f) {
    Demod d;
    demod_reset(&d);
    DemodRef ref = {0, 0, nco_step(f, kFs), 0.0};
    demod_add(&d, x.data(), 1, 0, x.size(), &ref, 0, x.size());
    double a, ph;
    demod_result(&d, &a, &ph);
    return a;
}

// Power spectrum of one block of n frames, |X_k|^2, with the 7-term Blackman-Harris window and a double-precision
// FFT: its sidelobes lie below -180 dB, so the measurement shows the generator's floor rather than its own (the 4-term
// window stops at -92 dB).
static std::vector<double> power_spectrum(const std::vector<float>& x, uint32_t n) {
    std::vector<double> w(n), xd(n), X(n + 2), work(n);
    window_fill_d(WIN_BLACKMAN_HARRIS_7, n, w.data());
    for (uint32_t i = 0; i < n; ++i) xd[i] = x[i] * w[i];
    FftRealD* f = fft_reald_create(n);
    fft_reald_forward(f, xd.data(), X.data(), work.data());
    fft_reald_destroy(f);
    std::vector<double> p(n / 2 + 1);
    for (uint32_t k = 0; k <= n / 2; ++k) p[k] = X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1];
    return p;
}

// The largest spectral line that is not within `guard` bins of a harmonic of f0 (all orders up to fs / 2), between
// 20 Hz and f_max, relative to the largest line, in dB. Aliased harmonics land between the harmonics.
static double largest_alias_db(const std::vector<double>& p, uint32_t n, double f0, double f_max, int guard) {
    const double bin = static_cast<double>(kFs) / n;
    std::vector<char> near(p.size(), 0);
    for (double f = f0; f < kFs / 2.0; f += f0) {
        long c = std::lround(f / bin);
        for (long k = c - guard; k <= c + guard; ++k)
            if (k >= 0 && k < static_cast<long>(p.size())) near[k] = 1;
    }
    double top = *std::max_element(p.begin(), p.end()), worst = 0.0;
    for (size_t k = static_cast<size_t>(20.0 / bin); k < p.size() && k * bin < f_max; ++k)
        if (!near[k]) worst = std::max(worst, p[k]);
    return 10.0 * std::log10(worst / top);
}

// ---- generator ------------------------------------------------------------------------------------------------------

static void check_waves() {
    std::printf("band-limited square, triangle and sawtooth\n");
    const uint32_t n = 1u << 16;
    const double f0 = 1234.5, A = 0.5;
    Generator g;
    gen_init(&g, 1, kFs);
    gen_add_wave(&g, 1, WAVE_SQUARE, f0, A, 0.5, 0.0, 0, UINT64_MAX, 0);
    std::vector<float> sq = render(&g, n);
    gen_free(&g);
    for (int k = 1; k <= 7; k += 2) {
        char what[96];
        std::snprintf(what, sizeof(what), "square: harmonic %d against 4A/(pi k) (dB)", k);
        check(what, 20.0 * std::log10(amplitude_at(sq, k * f0) / (4.0 * A / (kPiD * k))), 0.0, 0.01);
    }
    std::vector<double> p = power_spectrum(sq, n);
    double bl = largest_alias_db(p, n, f0, 0.39 * kFs, 10);
    // The same square without the corrections, for comparison.
    std::vector<float> naive(n);
    for (uint32_t i = 0; i < n; ++i) {
        double ph = f0 * i / kFs;
        naive[i] = static_cast<float>((ph - std::floor(ph)) < 0.5 ? A : -A);
    }
    double nv = largest_alias_db(power_spectrum(naive, n), n, f0, 0.39 * kFs, 10);
    std::printf("  (largest line between the harmonics: %.1f dB band-limited, %.1f dB without the corrections)\n", bl, nv);
    check("square: aliases below -130 dB of the fundamental", bl < -130.0, 1, 0);

    gen_init(&g, 1, kFs);
    gen_add_wave(&g, 1, WAVE_TRIANGLE, f0, A, 0.5, 0.0, 0, UINT64_MAX, 0);
    std::vector<float> tri = render(&g, n);
    gen_free(&g);
    for (int k = 1; k <= 5; k += 2) {
        char what[96];
        std::snprintf(what, sizeof(what), "triangle: harmonic %d against 8A/(pi k)^2 (dB)", k);
        check(what, 20.0 * std::log10(amplitude_at(tri, k * f0) / (8.0 * A / (kPiD * kPiD * k * k))), 0.0, 0.01);
    }
    double tl = largest_alias_db(power_spectrum(tri, n), n, f0, 0.39 * kFs, 10);
    std::printf("  (triangle: largest line between the harmonics %.1f dB)\n", tl);
    check("triangle: aliases below -130 dB", tl < -130.0, 1, 0);

    gen_init(&g, 1, kFs);
    gen_add_wave(&g, 1, WAVE_SAWTOOTH, f0, A, 0.5, 0.0, 0, UINT64_MAX, 0);
    std::vector<float> saw = render(&g, n);
    gen_free(&g);
    for (int k = 1; k <= 3; ++k) {
        char what[96];
        std::snprintf(what, sizeof(what), "sawtooth: harmonic %d against 2A/(pi k) (dB)", k);
        check(what, 20.0 * std::log10(amplitude_at(saw, k * f0) / (2.0 * A / (kPiD * k))), 0.0, 0.01);
    }
    double sl = largest_alias_db(power_spectrum(saw, n), n, f0, 0.39 * kFs, 10);
    std::printf("  (sawtooth: largest line between the harmonics %.1f dB)\n", sl);
    check("sawtooth: aliases below -130 dB", sl < -130.0, 1, 0);

    // A pulse of duty 0.2 has zero mean, and its harmonic k has amplitude (4A/(pi k)) |sin(pi k d)|.
    gen_init(&g, 1, kFs);
    gen_add_wave(&g, 1, WAVE_SQUARE, f0, A, 0.2, 0.0, 0, UINT64_MAX, 0);
    std::vector<float> pu = render(&g, n);
    gen_free(&g);
    double mean = 0.0;
    for (float v : pu) mean += v;
    mean /= n;
    check("pulse 20 %: mean (FS)", mean, 0.0, 2e-3);
    check("pulse 20 %: harmonic 2 (dB)", 20.0 * std::log10(amplitude_at(pu, 2 * f0) /
                                                           (4.0 * A / (kPiD * 2) * std::fabs(std::sin(kPiD * 2 * 0.2)))),
          0.0, 0.01);
}

static void check_noise_kinds() {
    std::printf("pink noise, periodic noise and multitone\n");
    const uint32_t n = 1u << 20;
    Generator g;
    gen_init(&g, 1, kFs);
    gen_add_pink(&g, 1, 0.1, 42, 0, UINT64_MAX, 0);
    std::vector<float> x = render(&g, n);
    // The same frames when rendered in blocks of another length: a function of the index.
    std::vector<float> y(n);
    for (uint32_t i = 0; i < n; i += 777) gen_render(&g, i, std::min<uint32_t>(777, n - i), y.data() + i);
    gen_free(&g);
    double diff = 0.0, ss = 0.0;
    for (uint32_t i = 0; i < n; ++i) {
        diff = std::max(diff, static_cast<double>(std::fabs(x[i] - y[i])));
        ss += static_cast<double>(x[i]) * x[i];
    }
    check("pink: the same frames whatever the blocks", diff, 0.0, 0.0);
    // The slow rows limit the estimate: row k holds about n / 2^(k+1) independent values, so the mean square has a
    // relative scatter of (1/17) sqrt(sum_k 2 * 2^(k+1) / n) = 0.029 for n = 2^20, and the rms half of it, 1.5 %.
    check("pink: rms / set rms (three times the 1.5 % scatter)", std::sqrt(ss / n) / 0.1, 1.0, 0.045);
    // Slope of the density over 100 Hz to 10 kHz, by a least-squares line through 10 log10(P) against log2(f).
    Welch w;
    WelchConfig cfg = {4096, 2048, 1, WIN_HANN, static_cast<double>(kFs), true};
    welch_init(&w, &cfg);
    welch_feed(&w, x.data(), n, 0);
    std::vector<double> p(welch_bins(&w));
    welch_density(&w, 0, p.data());
    double sx = 0, sy = 0, sxx = 0, sxy = 0, m = 0, worst = 0.0;
    std::vector<double> lx, ly;
    for (uint32_t k = 1; k < p.size(); ++k) {
        double f = k * welch_bin_hz(&w);
        if (f < 100.0 || f > 10000.0) continue;
        double a = std::log2(f), b = 10.0 * std::log10(p[k]);
        lx.push_back(a);
        ly.push_back(b);
        sx += a, sy += b, sxx += a * a, sxy += a * b, m += 1;
    }
    welch_free(&w);
    double slope = (m * sxy - sx * sy) / (m * sxx - sx * sx), icpt = (sy - slope * sx) / m;
    for (size_t i = 0; i < lx.size(); ++i) worst = std::max(worst, std::fabs(ly[i] - (icpt + slope * lx[i])));
    std::printf("  (pink: largest deviation from the line %.2f dB, Welch estimate with 511 segments)\n", worst);
    check("pink: slope (dB per octave)", slope, -10.0 * std::log10(2.0), 0.3);

    // Periodic noise: one period's spectrum is flat in the band and zero outside it.
    const uint32_t L = 8192;
    gen_init(&g, 1, kFs);
    gen_add_periodic_noise(&g, 1, L, false, 100.0, 10000.0, 0.2, 7, 0, UINT64_MAX, 0);
    std::vector<float> pn = render(&g, 2 * L);
    gen_free(&g);
    double rms = 0.0, rep = 0.0;
    for (uint32_t i = 0; i < L; ++i) {
        rms += static_cast<double>(pn[i]) * pn[i];
        rep = std::max(rep, static_cast<double>(std::fabs(pn[i] - pn[i + L])));
    }
    check("periodic noise: rms (FS)", std::sqrt(rms / L), 0.2, 1e-6);
    check("periodic noise: the second period repeats the first", rep, 0.0, 0.0);
    FftReal* f = fft_real_create(L);
    std::vector<float> spec(L + 2), work(L);
    fft_real_forward(f, pn.data(), spec.data(), work.data());
    double in_lo = 1e30, in_hi = 0.0, out_hi = 0.0;
    for (uint32_t k = 1; k < L / 2; ++k) {
        double mag = std::hypot(spec[2 * k], spec[2 * k + 1]);
        double fk = static_cast<double>(k) * kFs / L;
        if (fk >= 100.0 && fk <= 10000.0) in_lo = std::min(in_lo, mag), in_hi = std::max(in_hi, mag);
        else out_hi = std::max(out_hi, mag);
    }
    check("periodic noise: in-band bins equal (largest / smallest - 1)", in_hi / in_lo - 1.0, 0.0, 1e-4);
    check("periodic noise: out-of-band bins / in-band bins", out_hi / in_lo, 0.0, 1e-4);

    // Multitone: 30 tones from 50 Hz to 15 kHz, equal amplitudes, on bins of a 65536-frame period.
    const uint32_t M = 65536;
    std::vector<double> fr(30), am(30, 0.02);
    for (int i = 0; i < 30; ++i) fr[i] = 50.0 * std::pow(15000.0 / 50.0, i / 29.0);
    double crest_s = 0.0, crest_r = 0.0, crest_z = 0.0;
    gen_init(&g, 1, kFs);
    gen_add_multitone(&g, 1, M, fr.data(), am.data(), 30, PHASES_SCHROEDER, 0, 0, UINT64_MAX, 0, &crest_s);
    std::vector<float> mt = render(&g, M);
    gen_free(&g);
    gen_init(&g, 1, kFs);
    gen_add_multitone(&g, 1, M, fr.data(), am.data(), 30, PHASES_RANDOM, 3, 0, UINT64_MAX, 0, &crest_r);
    gen_free(&g);
    gen_init(&g, 1, kFs);
    gen_add_multitone(&g, 1, M, fr.data(), am.data(), 30, PHASES_ZERO, 0, 0, UINT64_MAX, 0, &crest_z);
    gen_free(&g);
    std::printf("  (multitone crest factors: Schroeder %.2f, random %.2f, zero phases %.2f)\n", crest_s, crest_r, crest_z);
    check("multitone: zero phases give the largest crest factor", crest_z > std::max(crest_s, crest_r), 1, 0);
    FftReal* fm = fft_real_create(M);
    std::vector<float> sm(M + 2), wm(M);
    fft_real_forward(fm, mt.data(), sm.data(), wm.data());
    double worst_amp = 0.0;
    for (int i = 0; i < 30; ++i) {
        long k = std::lround(fr[i] * M / kFs);
        double a = 2.0 * std::hypot(sm[2 * k], sm[2 * k + 1]) / M;
        worst_amp = std::max(worst_amp, std::fabs(a / 0.02 - 1.0));
    }
    check("multitone: every tone's amplitude (largest relative error)", worst_amp, 0.0, 1e-5);
    fft_real_destroy(f);
    fft_real_destroy(fm);
}

static void check_mls_sweep_table_burst() {
    std::printf("maximum-length sequences, sweeps, tables and bursts\n");
    int good = 0;
    for (uint32_t m = 2; m <= 20; ++m) {
        Generator g;
        gen_init(&g, 1, kFs);
        if (gen_add_mls(&g, 1, m, 1.0, 0, UINT64_MAX, 0) >= 0) ++good;
        gen_free(&g);
    }
    check("MLS: orders 2 to 20 have the full period 2^m - 1", good, 19, 0);
    {
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_mls(&g, 1, 10, 1.0, 0, UINT64_MAX, 0);
        const uint32_t L = 1023;
        std::vector<float> s = render(&g, L);
        gen_free(&g);
        double worst = 0.0, zero = 0.0;
        for (uint32_t lag = 0; lag < L; ++lag) {
            double acc = 0.0;
            for (uint32_t i = 0; i < L; ++i) acc += static_cast<double>(s[i]) * s[(i + lag) % L];
            if (lag == 0) zero = acc;
            else worst = std::max(worst, std::fabs(acc + 1.0));
        }
        check("MLS order 10: autocorrelation at lag 0", zero, 1023.0, 0.0);
        check("MLS order 10: autocorrelation elsewhere + 1 (largest)", worst, 0.0, 0.0);
    }
    {
        double L = 0.0;
        uint64_t frames = gen_sweep_frames(SWEEP_SYNCHRONIZED, 20.0, 20000.0, 5 * kFs, kFs, &L);
        check("synchronized sweep: f1 L is a whole number", 20.0 * L - std::round(20.0 * L), 0.0, 1e-9);
        check("synchronized sweep: length = L ln(f2 / f1) fs (frames)", static_cast<double>(frames),
              std::round(L * std::log(1000.0) * kFs), 0.0);
        // The instantaneous frequency at the end, from the phase's numerical derivative.
        SweepState sw = {SWEEP_SYNCHRONIZED, 20.0, 20000.0, L, frames, 0, 0};
        double T = static_cast<double>(frames) / kFs, dt = 1e-6;
        double fend = (gen_sweep_phase(&sw, T, kFs) - gen_sweep_phase(&sw, T - dt, kFs)) / (2.0 * kPiD * dt);
        // The length is rounded to whole frames, so the end lies up to half a frame from T = L ln(f2 / f1), and the
        // frequency there, f1 exp(t / L), up to f2 * 0.5 / (fs L) from f2.
        check("synchronized sweep: frequency at the end (Hz)", fend, 20000.0, 20000.0 * 0.5 / (kFs * L));
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_sweep(&g, 1, SWEEP_LINEAR, 100.0, 1000.0, kFs, 0.5, 0, 0, 1000);
        std::vector<float> s = render(&g, 2 * kFs);
        gen_free(&g);
        SweepState lin = {SWEEP_LINEAR, 100.0, 1000.0, 0.0, kFs, 0, 0};
        double worst = 0.0;
        for (uint32_t i = 1000; i < 1000 + kFs; ++i)
            worst = std::max(worst, std::fabs(s[i] - 0.5 * std::sin(gen_sweep_phase(&lin, (i - 1000.0) / kFs, kFs))));
        check("linear sweep: frames against 0.5 sin(phase) (largest)", worst, 0.0, 1e-6);
        check("linear sweep: silent before its start and after its end", std::fabs(s[999]) + std::fabs(s[1000 + kFs]), 0.0, 0.0);
    }
    {
        // One cycle of a sine in 64 points, played at 1 kHz with cubic and linear interpolation.
        std::vector<float> tab(64);
        for (int i = 0; i < 64; ++i) tab[i] = static_cast<float>(std::sin(2.0 * kPiD * i / 64.0));
        double err[2] = {0, 0};
        TablePlay modes[2] = {TABLE_CUBIC, TABLE_LINEAR};
        for (int m = 0; m < 2; ++m) {
            Generator g;
            gen_init(&g, 1, kFs);
            gen_add_table(&g, 1, tab.data(), 64, modes[m], 1000.0, 1.0, 0, UINT64_MAX, 0);
            std::vector<float> s = render(&g, 4800);
            gen_free(&g);
            uint64_t step = nco_step(1000.0, kFs);
            for (uint32_t i = 0; i < 4800; ++i)
                err[m] = std::max(err[m], std::fabs(s[i] - std::sin(2.0 * kPiD * static_cast<double>(i * step) / kTwoTo64)));
        }
        std::printf("  (64-point sine table at 1 kHz: largest error %.2e cubic, %.2e linear)\n", err[0], err[1]);
        check("table, cubic interpolation: largest error", err[0], 0.0, 1e-4);
        check("table, linear interpolation: largest error", err[1], 0.0, 1.3e-3);
    }
    {
        Generator g;
        gen_init(&g, 1, kFs);
        int s = gen_add_tone(&g, 1, 1000.0, 0.5, 0.0, 0, UINT64_MAX, 48);
        gen_set_burst(&g, s, 4800, 2400);
        std::vector<float> x = render(&g, 9600);
        gen_free(&g);
        double off = 0.0, on = 0.0;
        for (uint32_t i = 2400; i < 4800; ++i) off = std::max(off, static_cast<double>(std::fabs(x[i])));
        for (uint32_t i = 4800 + 100; i < 4800 + 2300; ++i) on = std::max(on, static_cast<double>(std::fabs(x[i])));
        check("burst: silent in the off time", off, 0.0, 0.0);
        check("burst: full amplitude in the on time (peak)", on, 0.5, 1e-4);
    }
    {
        Generator g;
        gen_init(&g, 2, kFs);
        gen_add_dc(&g, 2, 0.25, 100, UINT64_MAX, 0);
        std::vector<float> x = render(&g, 200);
        gen_free(&g);
        check("DC: value on its channel only", x[2 * 150 + 1] + std::fabs(x[2 * 150]) + std::fabs(x[2 * 50 + 1]), 0.25, 0.0);
    }
}

// ---- spectrum averaging and cross-spectra ---------------------------------------------------------------------------

// Feed one segment of a sine of amplitude a (bin-centred, so its power bin reads a^2 / 2) into a Welch estimate.
static void feed_sine_segment(Welch* w, uint32_t n, double a, uint64_t first) {
    std::vector<float> x(n);
    for (uint32_t i = 0; i < n; ++i) x[i] = static_cast<float>(a * std::sin(2.0 * kPiD * 64.0 * i / n));
    welch_feed(w, x.data(), n, first);
}

static void check_averaging() {
    std::printf("spectrum averaging modes\n");
    const uint32_t n = 1024;
    const double amps[4] = {0.1, 0.4, 0.2, 0.3};
    double expect[4];
    // Linear (mean of the powers), exponential with N = 2 (mean of the first two, then weight 1/2), peak, latest.
    double p[4];
    for (int i = 0; i < 4; ++i) p[i] = amps[i] * amps[i] / 2.0;
    expect[0] = (p[0] + p[1] + p[2] + p[3]) / 4.0;
    double e = p[0];
    e += (p[1] - e) / 2.0;
    e += (p[2] - e) / 2.0;
    e += (p[3] - e) / 2.0;
    expect[1] = e;
    expect[2] = p[1];
    expect[3] = p[3];
    const AverageMode modes[4] = {AVG_LINEAR, AVG_EXPONENTIAL, AVG_PEAK_HOLD, AVG_NONE};
    const char* names[4] = {"linear", "exponential, N = 2", "peak hold", "latest segment"};
    for (int m = 0; m < 4; ++m) {
        Welch w;
        WelchConfig cfg = {n, n, 1, WIN_RECT, static_cast<double>(kFs), false, modes[m], 2};
        if (modes[m] == AVG_LINEAR) cfg.average_count = 0;
        welch_init(&w, &cfg);
        for (int i = 0; i < 4; ++i) feed_sine_segment(&w, n, amps[i], static_cast<uint64_t>(i) * n);
        std::vector<double> out(welch_bins(&w));
        welch_power(&w, 0, out.data());
        char what[96];
        std::snprintf(what, sizeof(what), "average, %s: power at the sine's bin (FS^2)", names[m]);
        check(what, out[64], expect[m], 1e-6 * expect[m]);  // float32 frames and a float FFT: about 1e-7 relative
        welch_free(&w);
    }
    Welch w;
    WelchConfig cfg = {n, n, 1, WIN_RECT, static_cast<double>(kFs), false, AVG_LINEAR, 2};
    welch_init(&w, &cfg);
    for (int i = 0; i < 4; ++i) feed_sine_segment(&w, n, amps[i], static_cast<uint64_t>(i) * n);
    std::vector<double> out(welch_bins(&w));
    welch_power(&w, 0, out.data());
    check("linear average of 2 stops at 2 segments (FS^2)", out[64], (p[0] + p[1]) / 2.0, 1e-6 * (p[0] + p[1]) / 2.0);
    check("linear average of 2: complete", welch_complete(&w), 1, 0);
    welch_free(&w);
    WelchConfig hc = {4096, 4096, 1, WIN_HANN, static_cast<double>(kFs), false};
    welch_init(&w, &hc);
    check("Hann window: equivalent noise bandwidth (bins)", welch_enbw_bins(&w), 1.5, 1e-9);
    welch_free(&w);
}

static void check_cross_spectrum() {
    std::printf("cross-spectral frequency response (H1, H2, coherence)\n");
    // y = h * x + noise, with h = 0.5 delta[n - 3] + 0.25 delta[n - 7] and white noise on y at 1/10 of the signal rms.
    const uint32_t n = 1u << 19, nfft = 4096;
    Generator g;
    gen_init(&g, 1, kFs);
    gen_add_noise(&g, 1, 0.3, 11, true, 0, UINT64_MAX, 0);
    std::vector<float> x = render(&g, n);
    gen_free(&g);
    gen_init(&g, 1, kFs);
    gen_add_noise(&g, 1, 1.0, 99, true, 0, UINT64_MAX, 0);
    std::vector<float> nz = render(&g, n);
    gen_free(&g);
    std::vector<float> y(n, 0.0f);
    double sig = 0.0, ns = 0.0;
    for (uint32_t i = 0; i < n; ++i) {
        double v = 0.5 * (i >= 3 ? x[i - 3] : 0.0f) + 0.25 * (i >= 7 ? x[i - 7] : 0.0f);
        sig += v * v;
        y[i] = static_cast<float>(v);
    }
    const double nrms = 0.1 * std::sqrt(sig / n);
    for (uint32_t i = 0; i < n; ++i) {
        y[i] += static_cast<float>(nrms * nz[i]);
        ns += (nrms * nz[i]) * (nrms * nz[i]);
    }
    XSpectrum xs;
    WelchConfig cfg = {nfft, nfft / 2, 1, WIN_HANN, static_cast<double>(kFs), true};
    xspec_init(&xs, &cfg);
    xspec_feed(&xs, x.data(), 1, y.data(), 1, n, 0);
    const uint32_t bins = xspec_bins(&xs);
    std::vector<double> h1(2 * bins), h2(2 * bins), coh(bins);
    xspec_response(&xs, 0.0, h1.data(), h2.data(), coh.data(), nullptr, nullptr);
    double worst_mag = 0.0, worst_ph = 0.0, coh_mean = 0.0;
    int cnt = 0;
    for (uint32_t k = 40; k < bins - 40; k += 37) {
        double w = 2.0 * kPiD * k / nfft;
        double tr = 0.5 * std::cos(3 * w) + 0.25 * std::cos(7 * w), ti = -0.5 * std::sin(3 * w) - 0.25 * std::sin(7 * w);
        double tm = std::hypot(tr, ti), hm = std::hypot(h1[2 * k], h1[2 * k + 1]);
        worst_mag = std::max(worst_mag, std::fabs(20.0 * std::log10(hm / tm)));
        double dph = std::atan2(h1[2 * k + 1] * tr - h1[2 * k] * ti, h1[2 * k] * tr + h1[2 * k + 1] * ti);
        worst_ph = std::max(worst_ph, std::fabs(dph));
        coh_mean += coh[k];
        ++cnt;
    }
    coh_mean /= cnt;
    const double snr = sig / ns;
    // With noise on y only, the coherence is S / (S + N) at every bin where |H| is flat; here |H| varies, so the check
    // uses the band average against the mean signal-to-noise ratio, loosely.
    std::printf("  (H1 over %d bins: largest error %.3f dB and %.4f rad; mean coherence %.4f, S/(S+N) = %.4f)\n", cnt,
                worst_mag, worst_ph, coh_mean, snr / (snr + 1.0));
    check("H1: magnitude against the true response (largest, dB)", worst_mag, 0.0, 0.2);
    check("H1: phase against the true response (largest, rad)", worst_ph, 0.0, 0.03);
    check("coherence: band mean against S / (S + N)", coh_mean, snr / (snr + 1.0), 0.02);
    // A delay of 2.5 frames on y is removed by xspec_response.
    std::vector<float> yd(n, 0.0f);
    for (uint32_t i = 3; i < n; ++i) yd[i] = 0.5f * (x[i - 2] + x[i - 3]);  // a half-band average: delay 2.5 frames
    xspec_clear(&xs);
    xspec_feed(&xs, x.data(), 1, yd.data(), 1, n, 0);
    xspec_response(&xs, 2.5, h1.data(), nullptr, nullptr, nullptr, nullptr);
    uint32_t k = 300;
    check("delay of 2.5 frames removed: phase at bin 300 (rad)", std::atan2(h1[2 * k + 1], h1[2 * k]), 0.0, 1e-3);
    xspec_free(&xs);
}

// ---- trigger --------------------------------------------------------------------------------------------------------

static void check_trigger() {
    std::printf("scope trigger\n");
    // A 1 kHz sine of amplitude 0.5 with noise of rms 0.02: a rising trigger at 0.1 with hysteresis 0.1 fires once
    // per period, at the interpolated crossing.
    const uint32_t n = kFs;
    const double f = 1000.0, A = 0.5, L = 0.1;
    std::vector<float> clean(n), noisy(n);
    Generator g;
    gen_init(&g, 1, kFs);
    gen_add_noise(&g, 1, 0.02, 5, true, 0, UINT64_MAX, 0);
    std::vector<float> nz = render(&g, n);
    gen_free(&g);
    for (uint32_t i = 0; i < n; ++i) {
        clean[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * i / kFs));
        noisy[i] = clean[i] + nz[i];
    }
    TriggerConfig tc;
    std::memset(&tc, 0, sizeof(tc));
    tc.type = TRIG_EDGE;
    tc.slope = SLOPE_RISING;
    tc.level = L;
    tc.hysteresis = 0.1;
    TriggerDetector d;
    trig_init(&d, &tc);
    std::vector<double> t(4000);
    uint32_t k = trig_scan(&d, noisy.data(), 1, 0, n, t.data(), 4000);
    check("edge with hysteresis: one trigger per period in 1 s of a noisy 1 kHz sine", k, 1000, 1);
    tc.hysteresis = 0.0;
    trig_init(&d, &tc);
    uint32_t k0 = trig_scan(&d, noisy.data(), 1, 0, n, t.data(), 4000);
    std::printf("  (without hysteresis the same signal gives %u triggers)\n", k0);
    trig_init(&d, &tc);
    k = trig_scan(&d, clean.data(), 1, 0, n, t.data(), 4000);
    // Exact crossings: sin(2 pi f t / fs) = L / A, t = fs (asin(L / A) / (2 pi) + m) / f.
    double worst = 0.0;
    const double t0 = kFs * std::asin(L / A) / (2.0 * kPiD * f);
    for (uint32_t i = 0; i < k; ++i) worst = std::max(worst, std::fabs(t[i] - (t0 + i * kFs / f)));
    check("edge on a clean sine: interpolated crossing against the exact one (largest, frames)", worst, 0.0, 0.01);
    tc.slope = SLOPE_FALLING;
    trig_init(&d, &tc);
    k = trig_scan(&d, clean.data(), 1, 0, n, t.data(), 4000);
    check("falling edge: one trigger per period", k, 1000, 0);

    // Pulses of 10, 20 and 30 frames above 0.5, repeated; a pulse-width trigger "longer than 25" fires on the 30s.
    std::vector<float> pul(3000, 0.0f);
    for (int r = 0; r < 10; ++r)
        for (int w = 0; w < 3; ++w) {
            int start = r * 300 + w * 100 + 10, width = 10 * (w + 1);
            for (int i = start; i < start + width; ++i) pul[i] = 1.0f;
        }
    std::memset(&tc, 0, sizeof(tc));
    tc.type = TRIG_PULSE_WIDTH;
    tc.level = 0.5;
    tc.pulse = PULSE_LONGER;
    tc.width_max = 25.0;
    trig_init(&d, &tc);
    k = trig_scan(&d, pul.data(), 1, 0, pul.size(), t.data(), 4000);
    check("pulse width longer than 25 frames: triggers on the 30-frame pulses", k, 10, 0);
    check("pulse width: trigger at the trailing edge (frames)", t[0], 210.0 + 30.0 - 0.5, 1e-9);
    tc.pulse = PULSE_INSIDE;
    tc.width_min = 15.0;
    tc.width_max = 25.0;
    trig_init(&d, &tc);
    k = trig_scan(&d, pul.data(), 1, 0, pul.size(), t.data(), 4000);
    check("pulse width inside 15 to 25 frames: triggers on the 20-frame pulses", k, 10, 0);

    // Window: a ramp leaving the band [-0.2, 0.2] upwards.
    std::vector<float> ramp(200);
    for (int i = 0; i < 200; ++i) ramp[i] = static_cast<float>(-0.5 + i * 0.005);
    std::memset(&tc, 0, sizeof(tc));
    tc.type = TRIG_WINDOW;
    tc.low = -0.2;
    tc.high = 0.2;
    tc.window_when = WINDOW_EXIT;
    tc.hysteresis = 0.01;
    trig_init(&d, &tc);
    k = trig_scan(&d, ramp.data(), 1, 0, 200, t.data(), 10);
    check("window exit: one trigger", k, 1, 0);
    check("window exit: at the crossing of the upper limit (frames)", t[0], (0.2 + 0.5) / 0.005, 1e-3);

    // Generator trigger: a tone from index 1000 at 1 kHz; with Delta = 123.25 frames the trigger times are
    // 1000 + m * 48 + 123.25.
    std::memset(&tc, 0, sizeof(tc));
    tc.type = TRIG_GENERATOR;
    tc.ref_index0 = 1000;
    tc.ref_phase0 = 0;
    tc.ref_step = nco_step(1000.0, kFs);
    tc.ref_delta = 123.25;
    trig_init(&d, &tc);
    k = trig_scan(&d, nullptr, 1, 2000, 480, t.data(), 100);
    worst = 0.0;
    for (uint32_t i = 0; i < k; ++i) {
        double m = std::round((t[i] - 1123.25) / 48.0);
        worst = std::max(worst, std::fabs(t[i] - (1123.25 + m * 48.0)));
    }
    check("generator trigger: triggers in 480 frames of a 1 kHz tone", k, 10, 0);
    check("generator trigger: at n_out + Delta (largest error, frames)", worst, 0.0, 1e-6);

    // Scope modes on the clean sine, fed in blocks of 480 frames: normal mode takes traces at triggers 1 period
    // apart (holdoff 0); auto mode without a trigger in sight (level above the signal) gives untriggered traces.
    ScopeConfig sc;
    std::memset(&sc, 0, sizeof(sc));
    sc.trigger.type = TRIG_EDGE;
    sc.trigger.slope = SLOPE_RISING;
    sc.trigger.level = 0.0;
    sc.mode = TRIG_NORMAL;
    sc.span = 96;
    sc.pre_frames = 24;
    sc.holdoff = 0;
    sc.auto_timeout = 4800;
    int counts[3] = {0, 0, 0};
    double worst_x0 = 0.0;
    for (int mode = 0; mode < 3; ++mode) {
        ScopeState s;
        sc.mode = mode == 0 ? TRIG_NORMAL : (mode == 1 ? TRIG_SINGLE : TRIG_AUTO);
        sc.trigger.level = mode == 2 ? 0.9 : 0.0;  // auto: the level is never reached
        scope_init(&s, &sc);
        for (uint32_t b = 0; b < n; b += 480) {
            ScopeTrace tr;
            uint64_t end = b + 480;
            bool fed = false;
            while (scope_feed(&s, fed ? nullptr : clean.data() + b, 1, b, fed ? 0 : 480, true, end, &tr)) {
                fed = true;
                ++counts[mode];
                if (tr.triggered) {
                    // The trace's first frame lies pre_frames - 1 to pre_frames frames before the trigger.
                    double x0 = static_cast<double>(tr.first_index) - tr.trigger_time;
                    worst_x0 = std::max(worst_x0, std::fabs(x0 + sc.pre_frames - 0.5) - 0.5);
                }
            }
        }
    }
    std::printf("  (traces in 1 s: normal %d, single %d, auto without triggers %d)\n", counts[0], counts[1], counts[2]);
    check("scope, normal mode: at most one trace per block of 480 frames, here 100", counts[0], 100, 0);
    check("scope, single mode: one trace", counts[1], 1, 0);
    check("scope, auto mode without triggers: one trace per auto time-out of 4800 frames", counts[2], 10, 0);
    check("scope: trigger lies pre_frames after the trace's start (largest excess, frames)", worst_x0, 0.0, 1e-9);
}

// ---- frequency response from a sweep and from stepped sines ---------------------------------------------------------

static void check_fra() {
    std::printf("frequency response from a sweep and from a stepped sine\n");
    // A synchronized sweep 20 Hz to 20 kHz, 2 s; y = 0.5 x[n - 100] + 0.25 x[n - 107] + 0.05 x[n - 100]^2.
    double L = 0.0;
    const uint64_t frames = gen_sweep_frames(SWEEP_SYNCHRONIZED, 20.0, 20000.0, 2 * kFs, kFs, &L);
    Generator g;
    gen_init(&g, 1, kFs);
    gen_add_sweep(&g, 1, SWEEP_SYNCHRONIZED, 20.0, 20000.0, 2 * kFs, 0.5, 2400, 0, 0);
    const uint32_t n = static_cast<uint32_t>(frames) + 4800;
    std::vector<float> x = render(&g, n);
    gen_free(&g);
    std::vector<float> y(n, 0.0f);
    for (uint32_t i = 107; i < n; ++i) {
        double a = x[i - 100];
        y[i] = static_cast<float>(0.5 * a + 0.25 * x[i - 107] + 0.05 * a * a);
    }
    uint32_t nfft = 1;
    while (nfft < 2 * n) nfft <<= 1;
    std::vector<double> ir(nfft);
    bool ok = fra_sweep_deconvolve(x.data(), y.data(), n, kFs, 20.0, 20000.0, nfft, ir.data());
    check("sweep deconvolution ran", ok, 1, 0);
    // The response is band-limited to 20 Hz - 20 kHz, and the band edges ring for a long time (the error of a window of
    // T frames is about 1 / (pi (f - f_lo) T)), so the window takes the whole response except the region before it
    // where the harmonic responses lie: frames 100 - 4096 .. 100 + nfft / 2. Compare with H = 0.5 + 0.25 e^(-i w 7).
    const uint32_t nout = nfft;
    std::vector<double> H(nout + 2);
    fra_ir_to_response(ir.data(), nfft, 100, 4096, nfft / 2, 16, nout, H.data());
    double worst = 0.0;
    for (double f : {200.0, 1000.0, 5000.0, 10000.0}) {
        uint32_t k = static_cast<uint32_t>(std::lround(f * nout / kFs));
        double fk = static_cast<double>(k) * kFs / nout, w = 2.0 * kPiD * fk * 7.0 / kFs;
        double tr = 0.5 + 0.25 * std::cos(w), ti = -0.25 * std::sin(w);
        worst = std::max(worst, std::fabs(20.0 * std::log10(std::hypot(H[2 * k], H[2 * k + 1]) / std::hypot(tr, ti))));
    }
    std::printf("  (largest error of |H| at 200 Hz, 1, 5 and 10 kHz: %.4f dB)\n", worst);
    check("sweep: linear response against the true one (largest, dB)", worst, 0.0, 0.05);
    // The squared term's response lies L ln 2 before the linear one, i.e. at frame 100 - L ln 2 fs (mod nfft).
    const double expect = 100.0 - fra_harmonic_delay(L, 2) * kFs;
    int64_t lo = static_cast<int64_t>(std::floor(expect)) - 200, best = lo;
    double bestv = 0.0;
    for (int64_t j = lo; j < lo + 400; ++j) {
        int64_t m = ((j % static_cast<int64_t>(nfft)) + nfft) % nfft;
        if (std::fabs(ir[m]) > bestv) bestv = std::fabs(ir[m]), best = j;
    }
    // The squared term's 2nd harmonic is a cosine, 90 degrees from the stimulus, so its response is a Hilbert-transformed
    // pulse whose largest value lies a few frames from the centre.
    check("sweep: the 2nd harmonic's response at 100 - L ln 2 fs (frames)", static_cast<double>(best), expect, 5.0);

    // Stepped sine at 997 Hz through y = 0.5 x + 0.05 x^2 + 0.01 x^3 with x of amplitude 0.5.
    const uint32_t m = 9600;
    std::vector<float> xs(m), ys(m);
    const uint64_t step = nco_step(997.0, kFs);
    for (uint32_t i = 0; i < m; ++i) {
        double v = 0.5 * std::sin(2.0 * kPiD * static_cast<double>(i * step) / kTwoTo64);
        xs[i] = static_cast<float>(v);
        ys[i] = static_cast<float>(0.5 * v + 0.05 * v * v + 0.01 * v * v * v);
    }
    SteppedPoint sp;
    fra_stepped_point(xs.data(), 1, ys.data(), 1, 0, m, 0, 0, step, 0.0, 0, m, 3, &sp);
    // Fundamental: 0.5 * 0.5 + 0.01 * (3/4) 0.5^3; 2nd: 0.05 * 0.5^2 / 2; 3rd: 0.01 * 0.5^3 / 4.
    const double a1 = 0.25 + 0.01 * 0.75 * 0.125, a2 = 0.05 * 0.25 / 2.0, a3 = 0.01 * 0.125 / 4.0;
    check("stepped sine: |H| = Y / X", std::hypot(sp.h_re, sp.h_im), a1 / 0.5, 1e-5);
    check("stepped sine: 2nd harmonic / fundamental", sp.harmonic[0], a2 / a1, 1e-5);
    check("stepped sine: 3rd harmonic / fundamental", sp.harmonic[1], a3 / a1, 1e-5);
}

// ---- precision of the generator, and the high-dynamic-range window -------------------------------------------------

static void check_precision() {
    std::printf("precision for a high dynamic range\n");
    const uint32_t n = 1u << 16;
    // The 7-term Blackman-Harris window's largest sidelobe, from a 16-times zero-padded transform of the window.
    {
        const uint32_t m = 4096, pad = 16 * m;
        std::vector<double> w(m), x(pad, 0.0), X(pad + 2), work(pad);
        window_fill_d(WIN_BLACKMAN_HARRIS_7, m, w.data());
        for (uint32_t i = 0; i < m; ++i) x[i] = w[i];
        FftRealD* f = fft_reald_create(pad);
        fft_reald_forward(f, x.data(), X.data(), work.data());
        fft_reald_destroy(f);
        double peak = X[0] * X[0], side = 0.0;
        for (uint32_t k = 8 * 16; k <= pad / 2; ++k) side = std::max(side, X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1]);
        check("7-term Blackman-Harris: largest sidelobe beyond 8 bins (dB)", 10.0 * std::log10(side / peak) < -178.0, 1, 0);
        std::printf("  (largest sidelobe %.1f dB)\n", 10.0 * std::log10(side / peak));
    }
    // A tone: every frame against the exact sine, and the largest line that is not the tone.
    {
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_tone(&g, 1, 1234.5, 0.5, 0.0, 0, UINT64_MAX, 0);
        std::vector<float> x = render(&g, n);
        gen_free(&g);
        const uint64_t step = nco_step(1234.5, kFs);
        double worst = 0.0;
        for (uint32_t i = 0; i < n; ++i)
            worst = std::max(worst, std::fabs(x[i] - 0.5 * std::sin(nco_radians(static_cast<uint64_t>(i) * step))));
        check("tone: largest difference from the exact sine (FS, float32 rounding is 3e-8 at 0.5)", worst, 0.0, 3.1e-8);
        double spur = largest_alias_db(power_spectrum(x, n), n, 1234.5, 0.5 * kFs, 10);
        std::printf("  (tone: largest other line %.1f dB of the tone)\n", spur);
        check("tone: no other line above -150 dB", spur < -150.0, 1, 0);
    }
    // Harmonic playback of a 64-point table holding harmonics 1 to 5: every frame against the exact sum.
    {
        const double amp[5] = {0.5, 0.1, 0.05, 0.02, 0.01}, ph[5] = {0.0, 0.3, 1.1, 2.0, 0.7};
        std::vector<float> tab(64);
        for (int i = 0; i < 64; ++i) {
            double v = 0.0;
            for (int k = 0; k < 5; ++k) v += amp[k] * std::cos(2.0 * kPiD * (k + 1) * i / 64.0 + ph[k]);
            tab[i] = static_cast<float>(v);
        }
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_table(&g, 1, tab.data(), 64, TABLE_HARMONIC, 1234.5, 1.0, 0, UINT64_MAX, 0);
        std::vector<float> x = render(&g, n);
        gen_free(&g);
        const uint64_t step = nco_step(1234.5, kFs);
        double worst = 0.0;
        for (uint32_t i = 0; i < n; ++i) {
            double phi = nco_radians(static_cast<uint64_t>(i) * step), v = 0.0;
            for (int k = 0; k < 5; ++k) v += amp[k] * std::cos((k + 1) * phi + ph[k]);
            worst = std::max(worst, std::fabs(x[i] - v));
        }
        std::printf("  (harmonic playback of a 64-point table: largest error %.2e, i.e. %.1f dB of the fundamental)\n",
                    worst, 20.0 * std::log10(worst / 0.5));
        check("table, harmonic playback: largest error (the table's own float32 rounding allows 1e-7)", worst, 0.0, 2e-7);
        // A square of 256 points (harmonics to 127) at 1234.5 Hz: the harmonics above 0.45 fs are left out, so nothing
        // folds back.
        std::vector<float> sq(256);
        for (int i = 0; i < 256; ++i) sq[i] = i < 128 ? 0.5f : -0.5f;
        gen_init(&g, 1, kFs);
        gen_add_table(&g, 1, sq.data(), 256, TABLE_HARMONIC, 1234.5, 1.0, 0, UINT64_MAX, 0);
        std::vector<float> y = render(&g, n);
        gen_free(&g);
        double al = largest_alias_db(power_spectrum(y, n), n, 1234.5, 0.5 * kFs, 10);
        std::printf("  (harmonic playback of a 256-point square: largest line between the harmonics %.1f dB)\n", al);
        check("table, harmonic playback: no aliases above -140 dB", al < -140.0, 1, 0);
    }
    // A multitone table built with the double-precision inverse FFT: the floor between its lines.
    {
        const uint32_t M = 65536;
        std::vector<double> fr(30), am(30, 0.02);
        for (int i = 0; i < 30; ++i) fr[i] = 50.0 * std::pow(15000.0 / 50.0, i / 29.0);
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_multitone(&g, 1, M, fr.data(), am.data(), 30, PHASES_SCHROEDER, 0, 0, UINT64_MAX, 0, nullptr);
        std::vector<float> x = render(&g, M);
        gen_free(&g);
        std::vector<double> xd(x.begin(), x.end()), X(M + 2), work(M);
        FftRealD* f = fft_reald_create(M);
        fft_reald_forward(f, xd.data(), X.data(), work.data());
        fft_reald_destroy(f);
        std::vector<char> tone(M / 2 + 1, 0);
        for (int i = 0; i < 30; ++i) tone[std::lround(fr[i] * M / kFs)] = 1;
        double floor_ = 0.0;
        for (uint32_t k = 1; k < M / 2; ++k)
            if (!tone[k]) floor_ = std::max(floor_, std::hypot(X[2 * k], X[2 * k + 1]) * 2.0 / M);
        std::printf("  (multitone: largest bin between the lines %.1f dB of a tone)\n", 20.0 * std::log10(floor_ / 0.02));
        check("multitone: floor between the lines below -140 dB of a tone", 20.0 * std::log10(floor_ / 0.02) < -140.0, 1, 0);
    }
}

// ---- the cross-spectrum in the spectrum, holding, the hop rule ----------------------------------------------------

static void check_spectrum_requests() {
    std::printf("spectrum: cross-spectrum, holding, hop and equivalent count\n");
    check("hop for nfft 1024, overlap 0.5", welch_hop_from_overlap(1024, 0.5), 512, 0);
    check("hop for nfft 8192, overlap 0.875", welch_hop_from_overlap(8192, 0.875), 1024, 0);
    check("hop for nfft 1000, overlap 1/3", welch_hop_from_overlap(1000, 1.0 / 3.0), 667, 0);
    // Independent white noise on two channels: |G_ab| / sqrt(G_aa G_bb) falls 10 dB from 4 to 400 segments.
    {
        const uint32_t nfft = 1024, hop = 512;
        Generator g;
        gen_init(&g, 2, kFs);
        gen_add_noise(&g, 1, 0.1, 21, true, 0, UINT64_MAX, 0);
        gen_add_noise(&g, 2, 0.1, 22, true, 0, UINT64_MAX, 0);
        double level[2];
        const uint32_t counts[2] = {4, 400};
        for (int r = 0; r < 2; ++r) {
            const uint32_t frames = nfft + (counts[r] - 1) * hop;
            std::vector<float> x = render(&g, frames);
            Welch w;
            WelchConfig cfg = {nfft, hop, 2, WIN_HANN, static_cast<double>(kFs), true};
            welch_init(&w, &cfg);
            welch_set_cross(&w, CROSS_MAGNITUDE, 0, 1);
            welch_feed(&w, x.data(), frames, 0);
            const uint32_t bins = welch_bins(&w);
            std::vector<double> pa(bins), pb(bins), xg(2 * bins);
            welch_power(&w, 0, pa.data());
            welch_power(&w, 1, pb.data());
            welch_cross(&w, false, xg.data());
            double acc = 0.0;
            for (uint32_t k = 10; k < bins - 10; ++k) acc += std::hypot(xg[2 * k], xg[2 * k + 1]) / std::sqrt(pa[k] * pb[k]);
            level[r] = 10.0 * std::log10(acc / (bins - 20));
            check(r == 0 ? "segments in the average (4)" : "segments in the average (400)", static_cast<double>(w.segments),
                  counts[r], 0);
            welch_free(&w);
        }
        gen_free(&g);
        std::printf("  (uncorrelated floor: %.2f dB at 4 segments, %.2f dB at 400)\n", level[0], level[1]);
        check("cross-spectrum: the uncorrelated floor falls 10 dB from 4 to 400 segments (dB)", level[0] - level[1], 10.0, 1.5);
    }
    // A sine common to both channels reads A^2 / 2 in the cross-spectrum, as in the power spectrum.
    {
        const uint32_t nfft = 4800;
        std::vector<float> x(2 * 48000);
        for (uint32_t i = 0; i < 48000; ++i) {
            double v = 0.25 * std::sin(2.0 * kPiD * 1000.0 * i / kFs);
            x[2 * i] = static_cast<float>(v);
            x[2 * i + 1] = static_cast<float>(v);
        }
        Welch w;
        WelchConfig cfg = {nfft, nfft / 2, 2, WIN_HANN, static_cast<double>(kFs), true};
        welch_init(&w, &cfg);
        welch_set_cross(&w, CROSS_REAL, 0, 1);
        welch_feed(&w, x.data(), 48000, 0);
        std::vector<double> xg(2 * welch_bins(&w));
        welch_cross(&w, false, xg.data());
        check("cross-spectrum: a common sine of amplitude 0.25 reads A^2 / 2 (FS^2)", xg[200], 0.25 * 0.25 / 2.0, 1e-9);
        welch_free(&w);
    }
    // Holding: 10 segments, hold, 10 more, continue, 10 more: the mean of segments 1 to 10 and 21 to 30.
    {
        const uint32_t n = 1024;
        Welch w;
        WelchConfig cfg = {n, n, 1, WIN_RECT, static_cast<double>(kFs), false};
        welch_init(&w, &cfg);
        double expect = 0.0;
        for (int i = 0; i < 30; ++i) {
            if (i == 10) welch_hold(&w, true);
            if (i == 20) welch_hold(&w, false);
            double a = 0.01 * (i + 1);
            std::vector<float> x(n);
            for (uint32_t j = 0; j < n; ++j) x[j] = static_cast<float>(a * std::sin(2.0 * kPiD * 64.0 * j / n));
            welch_feed(&w, x.data(), n, static_cast<uint64_t>(i) * n);
            if (i < 10 || i >= 20) expect += a * a / 2.0;
        }
        std::vector<double> p(welch_bins(&w));
        welch_power(&w, 0, p.data());
        check("hold: segments in the average", static_cast<double>(w.segments), 20, 0);
        check("hold: the mean of segments 1 to 10 and 21 to 30 (FS^2)", p[64], expect / 20.0, 1e-6 * expect / 20.0);
        welch_free(&w);
    }
    {
        Welch w;
        WelchConfig cfg = {256, 256, 1, WIN_HANN, static_cast<double>(kFs), true, AVG_EXPONENTIAL, 4};
        welch_init(&w, &cfg);
        std::vector<float> x(256 * 10, 0.1f);
        welch_feed(&w, x.data(), 256 * 3, 0);
        check("exponential average, N = 4, after 3 segments: equivalent count", welch_equivalent_segments(&w), 3, 0);
        welch_feed(&w, x.data(), 256 * 7, 256 * 3);
        check("exponential average, N = 4, settled: equivalent count 2N - 1", welch_equivalent_segments(&w), 7, 0);
        welch_free(&w);
    }
}

// ---- the lock-in -----------------------------------------------------------------------------------------------------

// Run a bank over frames in blocks of 480 and return the outputs.
static std::vector<LockinOutput> run_bank(LockinBank* k, const std::vector<float>& frames, uint32_t ch) {
    const uint64_t n = frames.size() / ch;
    std::vector<LockinOutput> out(n / k->D + 16), all;
    for (uint64_t i = 0; i < n; i += 480) {
        uint64_t m = std::min<uint64_t>(480, n - i);
        uint32_t c = lockin_feed(k, frames.data() + i * ch, i, m, out.data(), static_cast<uint32_t>(out.size()));
        all.insert(all.end(), out.begin(), out.begin() + c);
    }
    return all;
}

static DemodConfig demod_defaults() {
    DemodConfig c;
    std::memset(&c, 0, sizeof(c));
    c.harmonic = 1;
    c.poles = 4;
    c.tau = 0.05;
    c.stats_window = 1.0;
    c.ratio_to = -1;
    return c;
}

static void check_lockin() {
    std::printf("lock-in: demodulators and the PLL\n");
    const double fs = kFs;
    // Generator reference through Delta = 123.25 frames: x = 0.3 sin(phi_gen(n - Delta) + 0.5).
    {
        const uint32_t n = 3 * kFs;
        const double f = 1234.5, A = 0.3, th = 0.5, delta = 123.25;
        std::vector<float> x(n);
        const uint64_t step = nco_step(f, fs);
        for (uint32_t i = 0; i < n; ++i)
            x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * (static_cast<double>(step) / kTwoTo64) * (i - delta) + th));
        LockinBank k;
        lockin_init(&k, fs, 1);
        lockin_set_delta(&k, delta);
        DemodConfig c = demod_defaults();
        c.ref = REF_GENERATOR;
        c.gen_step = step;
        double enbw = 0.0, settle = 0.0;
        lockin_set_demod(&k, 0, &c, &enbw, &settle);
        check("filter figures: 4 poles, tau 50 ms: noise bandwidth (Hz)", enbw, 5.0 / 64.0 / 0.05, 1e-12);
        check("filter figures: settling to 99 % (s)", settle, 10.04512069 * 0.05, 1e-9);
        lockin_set_rate(&k, 100.0);
        check("output rate: 100 Hz asked, 100 Hz used", lockin_rate(&k), 100.0, 0.0);
        std::vector<LockinOutput> o = run_bank(&k, x, 1);
        const LockinOutput& last = o.back();
        check("generator reference: X = A cos(theta) / sqrt(2)", last.xy[0], A * std::cos(th) / std::sqrt(2.0), 2e-7);
        check("generator reference: Y = A sin(theta) / sqrt(2)", last.xy[1], A * std::sin(th) / std::sqrt(2.0), 2e-7);
        check("generator reference: settled after the settling time", lockin_settled(&k, 0), 1, 0);
        // Auto-phase: the mean phase becomes 0 and R stays.
        double off = lockin_autophase(&k, 0);
        check("auto-phase: the new offset equals the phase (rad)", off, th, 1e-6);
        std::vector<float> more(x.begin(), x.begin() + kFs);  // continue with one more second of the same tone
        for (uint32_t i = 0; i < kFs; ++i)
            more[i] = static_cast<float>(A * std::sin(2.0 * kPiD * (static_cast<double>(step) / kTwoTo64) * (n + i - delta) + th));
        std::vector<LockinOutput> o2(200);
        uint32_t m2 = 0;
        for (uint32_t i = 0; i < kFs; i += 480)
            m2 += lockin_feed(&k, more.data() + i, n + i, 480, o2.data() + m2, 200 - m2);
        check("auto-phase: Y after it", o2[m2 - 1].xy[1], 0.0, 2e-7);
        check("auto-phase: X after it equals R", o2[m2 - 1].xy[0], A / std::sqrt(2.0), 2e-7);
        lockin_free(&k);
    }
    // Fixed oscillator at the second harmonic: x = 0.1 sin(2 phi + 0.3), phi = 2 pi f n / fs.
    {
        const uint32_t n = 2 * kFs;
        const double f = 437.0;
        std::vector<float> x(n);
        for (uint32_t i = 0; i < n; ++i) x[i] = static_cast<float>(0.1 * std::sin(2.0 * (2.0 * kPiD * f * i / fs) + 0.3));
        LockinBank k;
        lockin_init(&k, fs, 1);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = f;
        c.harmonic = 2;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        std::vector<LockinOutput> o = run_bank(&k, x, 1);
        const double R = std::hypot(o.back().xy[0], o.back().xy[1]);
        check("oscillator, harmonic 2: R (FS rms)", R, 0.1 / std::sqrt(2.0), 1e-7);
        check("oscillator, harmonic 2: phase (rad)", std::atan2(o.back().xy[1], o.back().xy[0]), 0.3, 1e-5);
        lockin_free(&k);
    }
    // Noise alone: the scatter of X against sqrt(S ENBW), 2 poles, tau = 10 ms.
    {
        const uint32_t n = 20 * kFs;
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_noise(&g, 1, 1e-3, 77, true, 0, UINT64_MAX, 0);
        std::vector<float> x = render(&g, n);
        gen_free(&g);
        LockinBank k;
        lockin_init(&k, fs, 1);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = 1000.0;
        c.poles = 2;
        c.tau = 0.01;
        double enbw = 0.0;
        lockin_set_demod(&k, 0, &c, &enbw, nullptr);
        lockin_set_rate(&k, 1000.0);
        std::vector<LockinOutput> o = run_bank(&k, x, 1);
        double s2 = 0.0;
        uint32_t m = 0;
        for (size_t i = o.size() / 20; i < o.size(); ++i, ++m) s2 += static_cast<double>(o[i].xy[0]) * o[i].xy[0];
        const double S = 2.0 * 1e-6 / fs;
        std::printf("  (noise: std(X) %.4g against sqrt(S ENBW) %.4g)\n", std::sqrt(s2 / m), std::sqrt(S * enbw));
        check("noise: std(X) / sqrt(S ENBW)", std::sqrt(s2 / m) / std::sqrt(S * enbw), 1.0, 0.05);
        lockin_free(&k);
    }
    // The 2f term at 10 Hz: the synchronous mean over one period has none; 2 poles of 0.1 s leave about -44 dB.
    {
        const uint32_t n = 4 * kFs;
        const double f = 10.0, A = 0.5;
        std::vector<float> x(n);
        for (uint32_t i = 0; i < n; ++i) x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * i / fs));
        double ripple[2];
        for (int mode = 0; mode < 2; ++mode) {
            LockinBank k;
            lockin_init(&k, fs, 1);
            DemodConfig c = demod_defaults();
            c.ref = REF_OSCILLATOR;
            c.freq = f;
            c.poles = mode == 0 ? 0 : 2;
            c.tau = 0.1;
            c.sync_periods = 1;
            lockin_set_demod(&k, 0, &c, nullptr, nullptr);
            lockin_set_rate(&k, 1000.0);
            std::vector<LockinOutput> o = run_bank(&k, x, 1);
            double lo = 1e9, hi = -1e9;
            for (size_t i = o.size() / 2; i < o.size(); ++i) {
                lo = std::min(lo, static_cast<double>(o[i].xy[0]));
                hi = std::max(hi, static_cast<double>(o[i].xy[0]));
            }
            ripple[mode] = (hi - lo) / 2.0 / (A / std::sqrt(2.0));
            lockin_free(&k);
        }
        std::printf("  (2f ripple at 10 Hz: synchronous mean %.2e, 2 poles of 0.1 s %.2e = %.1f dB)\n", ripple[0], ripple[1],
                    20.0 * std::log10(ripple[1]));
        check("synchronous mean: no 2f ripple (relative)", ripple[0], 0.0, 1e-6);
        check("2 poles, tau 0.1 s: 2f ripple near -44 dB (dB)", 20.0 * std::log10(ripple[1]), -44.0, 1.0);
    }
    // Difference input: hum common to both channels drops out.
    {
        const uint32_t n = 2 * kFs;
        std::vector<float> x(2 * n);
        for (uint32_t i = 0; i < n; ++i) {
            double s = 0.01 * std::sin(2.0 * kPiD * 700.0 * i / fs), hum = 0.3 * std::sin(2.0 * kPiD * 700.0 * i / fs + 1.0);
            x[2 * i] = static_cast<float>(s + hum);
            x[2 * i + 1] = static_cast<float>(hum);
        }
        LockinBank k;
        lockin_init(&k, fs, 2);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = 700.0;
        c.input = LI_DIFFERENCE;
        c.a = 0;
        c.b = 1;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        std::vector<LockinOutput> o = run_bank(&k, x, 2);
        check("difference input: the common hum drops out (R, FS rms)", std::hypot(o.back().xy[0], o.back().xy[1]),
              0.01 / std::sqrt(2.0), 3e-7);
        lockin_free(&k);
    }
    // Ratio: response and reference drift together in amplitude; their ratio stays 0.4 at 0.3 rad.
    {
        const uint32_t n = 4 * kFs;
        std::vector<float> x(2 * n);
        for (uint32_t i = 0; i < n; ++i) {
            double g = 1.0 + 0.3 * std::sin(2.0 * kPiD * 0.2 * i / fs);  // a slow common drift
            double ph = 2.0 * kPiD * 1000.0 * i / fs;
            x[2 * i] = static_cast<float>(g * 0.2 * std::sin(ph + 0.4));
            x[2 * i + 1] = static_cast<float>(g * 0.5 * std::sin(ph + 0.1));
        }
        LockinBank k;
        lockin_init(&k, fs, 2);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = 1000.0;
        c.tau = 0.005;
        DemodConfig r = c;
        r.a = 1;
        lockin_set_demod(&k, 1, &r, nullptr, nullptr);
        c.ratio_to = 1;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        std::vector<LockinOutput> o = run_bank(&k, x, 2);
        double worst = 0.0;
        for (size_t i = o.size() / 4; i < o.size(); ++i) {
            double m = std::hypot(o[i].xy[0], o[i].xy[1]), p = std::atan2(o[i].xy[1], o[i].xy[0]);
            worst = std::max(worst, std::max(std::fabs(m - 0.4), std::fabs(p - 0.3)));
        }
        std::printf("  (ratio under a 30 %% amplitude drift: largest error %.2e)\n", worst);
        check("ratio: amplitude ratio and phase difference stay put under drift (largest error)", worst, 0.0, 1e-4);
        lockin_free(&k);
    }
    // Output rate: 1 Hz asked with one pole of 0.1 s needs >= 31.8 / 0.1 s = 318 Hz; the next whole rate is 320 Hz.
    {
        LockinBank k;
        lockin_init(&k, fs, 1);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = 1000.0;
        c.poles = 1;
        c.tau = 0.1;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        check("output rate raised to the filter's bound, a divisor of fs (Hz)", lockin_set_rate(&k, 1.0), 320.0, 0.0);
        lockin_free(&k);
    }
    // PLL on a reference 50 ppm above 1 kHz, started from its zero crossings; a demodulator on the PLL measures a
    // signal 0.7 rad ahead of the reference (cosine convention).
    {
        const uint32_t n = 12 * kFs;
        const double fr = 1000.0 * (1.0 + 50e-6);
        std::vector<float> x(2 * n);
        for (uint32_t i = 0; i < n; ++i) {
            double psi = 2.0 * kPiD * fr * i / fs;
            x[2 * i] = static_cast<float>(0.1 * std::cos(psi + 0.7));
            x[2 * i + 1] = static_cast<float>(0.5 * std::cos(psi));
        }
        LockinBank k;
        lockin_init(&k, fs, 2);
        PllConfig pc = {1, 0.0, 10.0, 0.01, 0.01};
        lockin_set_pll(&k, 0, &pc);
        DemodConfig c = demod_defaults();
        c.ref = REF_PLL;
        c.pll = 0;
        c.tau = 0.02;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        std::vector<LockinOutput> o = run_bank(&k, x, 2);
        const Pll* p = &k.pll[0];
        std::printf("  (PLL: frequency %.6f Hz, phase error rms %.2e rad, amplitude %.6f, locked %d)\n", pll_frequency(p),
                    pll_phase_error_rms(p), p->amplitude, p->locked ? 1 : 0);
        check("PLL: locked", p->locked, 1, 0);
        check("PLL: frequency (Hz)", pll_frequency(p), fr, 1e-4);
        check("PLL: reference amplitude (FS rms)", p->amplitude, 0.5 / std::sqrt(2.0), 1e-4);
        check("demodulator on the PLL: R (FS rms)", std::hypot(o.back().xy[0], o.back().xy[1]), 0.1 / std::sqrt(2.0), 1e-5);
        check("demodulator on the PLL: phase against the reference (rad)", std::atan2(o.back().xy[1], o.back().xy[0]), 0.7, 1e-3);
        lockin_free(&k);
    }
}

// ---- feedback: fast demodulators and the controller (feedback.h; framework_plan.md, Section 24.2) ------------------

// An input ring for the checks, with no lossless reader (its read count follows the writes).
struct TestRing {
    RingCounts counts;
    std::vector<float> data;
    Ring r;
    TestRing(uint64_t capacity, uint32_t channels) : data(static_cast<size_t>(capacity) * channels) {
        counts.write_count.store(0);
        counts.read_count.store(0);
        counts.hold.store(0);
        ring_view(&r, &counts, data.data(), capacity, channels);
    }
    void write(const float* x, uint64_t n) {
        ring_write(&r, x, n);
        counts.read_count.store(counts.write_count.load());
    }
};

// The 2f term that n equal poles of tau leave on a demodulator of a tone at f: (A / sqrt 2) |H(2 f)|^n, plus the
// float32 rounding of the samples.
static double ripple_bound(double A, double f, uint32_t poles, double tau) {
    const double h = 1.0 / std::sqrt(1.0 + std::pow(2.0 * kPiD * 2.0 * f * tau, 2));
    return A / std::sqrt(2.0) * std::pow(h, poles) + 1e-6;
}

// The statistics window (command 65, LOCKIN_STATS): a window that changes keeps the newest outputs that fit, a reset
// empties the statistics, and neither starts the filters again. A tone of amplitude A1 for 2 s, then A2: an oscillator
// reference at its frequency gives X = A / sqrt 2, Y = 0 once the filter has settled.
static void check_lockin_stats() {
    std::printf("lock-in: statistics window and reset\n");
    const double fs = kFs, f = 1000.0, A1 = 0.2, A2 = 0.05;
    LockinBank k;
    lockin_init(&k, fs, 1);
    DemodConfig c = demod_defaults();  // 4 poles, tau 50 ms, window 1 s
    c.ref = REF_OSCILLATOR;
    c.freq = f;
    lockin_set_demod(&k, 0, &c, nullptr, nullptr);
    lockin_set_rate(&k, 100.0);
    uint64_t next = 0;
    auto feed = [&](double A, double seconds) {  // the tone continues phase-coherently from frame `next`
        const uint64_t n = static_cast<uint64_t>(seconds * fs);
        std::vector<float> x(n);
        for (uint64_t i = 0; i < n; ++i)
            x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(next + i) / fs));
        std::vector<LockinOutput> o(n / k.D + 16);
        for (uint64_t i = 0; i < n; i += 480)
            lockin_feed(&k, x.data() + i, next + i, std::min<uint64_t>(480, n - i), o.data(), static_cast<uint32_t>(o.size()));
        next += n;
    };
    double mx, my, sx, sy;
    feed(A1, 2.0);
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    check("window 1 s at 100 Sa/s: outputs held", k.d[0].hcount, 100, 0);
    check("window 1 s: mean X = A1 / sqrt 2", mx, A1 / std::sqrt(2.0), 1e-6);
    check("window 1 s: standard deviation of X of a steady tone", sx, 0.0, 1e-6);
    lockin_set_stats(&k, 3.0, false);
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    check("window widened to 3 s: room for 300 outputs", k.d[0].nw, 300, 0);
    check("window widened: the 100 outputs held are kept", k.d[0].hcount, 100, 0);
    check("window widened: mean X unchanged", mx, A1 / std::sqrt(2.0), 1e-6);
    check("window widened: the demodulator's setting follows (s)", k.d[0].cfg.stats_window, 3.0, 0.0);
    feed(A2, 2.0);
    check("2 s more: the 3 s window is full (outputs)", k.d[0].hcount, 300, 0);
    lockin_set_stats(&k, 0.5, false);
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    check("window narrowed to 0.5 s: 50 outputs", k.d[0].hcount, 50, 0);
    check("window narrowed: the newest 50 kept, mean X = A2 / sqrt 2", mx, A2 / std::sqrt(2.0), 1e-6);
    check("window narrowed: mean Y = 0", my, 0.0, 1e-6);
    lockin_set_stats(&k, 0.0, true);
    check("reset: no outputs held", k.d[0].hcount, 0, 0);
    check("reset: the window stays 0.5 s (outputs)", k.d[0].nw, 50, 0);
    check("reset: the filter is not started again (settled)", lockin_settled(&k, 0), 1, 0);
    feed(A2, 0.2);
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    check("0.2 s after the reset: 20 outputs", k.d[0].hcount, 20, 0);
    check("after the reset: mean X = A2 / sqrt 2 at once (no settling)", mx, A2 / std::sqrt(2.0), 1e-6);
    lockin_free(&k);
}

static void check_feedback() {
    std::printf("fast demodulators and the controller\n");
    const double A = 0.5, phi = 0.7;
    // 1. a fixed oscillator: a sine A sin(2 pi f n / fs + phi) gives X = A cos(phi) / sqrt 2, Y = A sin(phi) / sqrt 2
    {
        FastLockin* f = new FastLockin;
        fast_init(f, kFs, nullptr);
        FastConfig c = {true, 0, FAST_OSCILLATOR, 0, 1000.0, 1, 0.0, 2, 0.01};
        check("fast demodulator: settings accepted (1 = yes)", fast_set(f, 0, &c) ? 1.0 : 0.0, 1.0, 0.0);
        TestRing ring(1 << 16, 1);
        fast_feed(f, &ring.r, 0);  // starts at index 0
        std::vector<float> pkt(480);
        for (uint64_t n0 = 0; n0 < kFs; n0 += 480) {
            for (uint32_t i = 0; i < 480; ++i)
                pkt[i] = static_cast<float>(A * std::sin(2.0 * kPiD * 1000.0 * static_cast<double>(n0 + i) / kFs + phi));
            ring.write(pkt.data(), 480);
            fast_feed(f, &ring.r, ring_write_count(&ring.r));
        }
        FastOut o;
        fast_latest(f, 0, &o);
        const double tol = 1.2 * ripple_bound(A, 1000.0, 2, 0.01);  // 2.6e-5: the 2f term after two poles
        check("fast oscillator: X (FS rms)", o.x, A * std::cos(phi) / std::sqrt(2.0), tol);
        check("fast oscillator: Y (FS rms)", o.y, A * std::sin(phi) / std::sqrt(2.0), tol);
        check("fast oscillator: valid after settling (1 = yes)", o.valid ? 1.0 : 0.0, 1.0, 0.0);
        check("fast oscillator: index of the newest frame", static_cast<double>(o.index), kFs - 1.0, 0.0);
        delete f;
    }
    // 2. a generator reference retuned on the way, with a fractional offset: the history keeps the phase right
    {
        static RefHistory refs[kMaxTones];
        for (auto& h : refs) h.count.store(0);
        const uint64_t step1 = nco_step(1000.0, kFs), step2 = nco_step(1100.0, kFs), at = 50000;
        const uint64_t phase_at = step1 * at;
        refs[0].p[0] = {0, 0, step1};
        refs[0].p[1] = {at, phase_at, step2};
        refs[0].count.store(2);
        uint64_t P = 0;
        ref_phase_at(&refs[0], at + 10, &P);
        check("reference history: phase after the retune (exact, 64-bit)", static_cast<double>(P - (phase_at + 10 * step2)),
              0.0, 0.0);
        FastLockin* f = new FastLockin;
        fast_init(f, kFs, refs);
        const double delta = 1234.25;
        fast_set_delta(f, delta);
        FastConfig c = {true, 0, FAST_GENERATOR, 0, 0.0, 1, 0.0, 2, 0.01};
        fast_set(f, 0, &c);
        TestRing ring(1 << 17, 1);
        fast_feed(f, &ring.r, 0);
        // the tone as it arrives: its phase at the output index m - delta, from the same steps
        const auto tone_rad = [&](double nd) {
            const double r1 = 2.0 * kPiD * nco_radians(step1) / (2.0 * kPiD);  // radians per frame
            const double r2 = 2.0 * kPiD * nco_radians(step2) / (2.0 * kPiD);
            return nd < static_cast<double>(at) ? r1 * nd : r1 * static_cast<double>(at) + r2 * (nd - static_cast<double>(at));
        };
        std::vector<float> pkt(480);
        FastOut before = {};
        for (uint64_t m0 = 0; m0 < 2 * kFs; m0 += 480) {
            for (uint32_t i = 0; i < 480; ++i) {
                const double nd = static_cast<double>(m0 + i) - delta;
                pkt[i] = nd < 0.0 ? 0.0f : static_cast<float>(A * std::sin(tone_rad(nd)));
            }
            ring.write(pkt.data(), 480);
            fast_feed(f, &ring.r, ring_write_count(&ring.r));
            if (m0 + 480 == 48000) fast_latest(f, 0, &before);  // before the retune reaches the input
        }
        FastOut o;
        fast_latest(f, 0, &o);
        const double tol1 = 1.2 * ripple_bound(A, 1000.0, 2, 0.01), tol2 = 1.2 * ripple_bound(A, 1100.0, 2, 0.01);
        check("generator reference before the retune: X (FS rms)", before.x, A / std::sqrt(2.0), tol1);
        check("generator reference before the retune: Y (FS rms)", before.y, 0.0, tol1);
        check("generator reference after the retune: X (FS rms)", o.x, A / std::sqrt(2.0), tol2);
        check("generator reference after the retune: Y (FS rms)", o.y, 0.0, tol2);
        delete f;
    }
    // 3. the controller in a simulated loop: the output, delayed by D frames and scaled by G, is the input; the
    //    controller holds R of a fast demodulator on the tone at the setpoint through the tone's amplitude
    {
        const double G = 0.5, setpoint = 0.02;
        const uint64_t D = 2400;  // 50 ms
        Generator* g = new Generator;
        gen_init(g, 1, kFs);
        const int src = gen_add_tone(g, 1, 1000.0, 0.1, 0.0, 0, UINT64_MAX, 0);
        GenCommandQueue* q = new GenCommandQueue;
        gen_commands_init(q, 0);
        q->source[0] = src;
        q->freq[0] = 1000.0;
        q->amplitude[0] = 0.1;
        Controller* ctl = new Controller;
        FastLockin* f = new FastLockin;
        ctl_init(ctl, kFs, f, q);
        fast_init(f, kFs, ctl->refs);
        fast_set_delta(f, static_cast<double>(D));
        FastConfig fc = {true, 0, FAST_GENERATOR, 0, 0.0, 1, 0.0, 1, 0.005};
        fast_set(f, 0, &fc);
        // integral control: R = G u / sqrt 2, so ki = k sqrt 2 / G gives a loop rate of k per second
        const double k = 2.0;
        CtlConfig cc = {true, 0, CTL_R, ACT_AMPLITUDE, 0, setpoint, 0.0, k * std::sqrt(2.0) / G, 0.0, 0.5, 0.0};
        check("controller: settings accepted (1 = yes)", ctl_set(ctl, &cc) ? 1.0 : 0.0, 1.0, 0.0);
        TestRing ring(1 << 17, 1);
        fast_feed(f, &ring.r, 0);
        std::vector<float> hist, out(480), in(480);
        for (uint64_t n0 = 0; n0 < 10 * kFs; n0 += 480) {
            ctl_render(ctl, g, n0, 480);
            gen_render(g, n0, 480, out.data());
            hist.insert(hist.end(), out.begin(), out.end());
            for (uint32_t i = 0; i < 480; ++i) {
                const uint64_t m = n0 + i;
                in[i] = m >= D ? static_cast<float>(G * hist[m - D]) : 0.0f;
            }
            ring.write(in.data(), 480);
            fast_feed(f, &ring.r, ring_write_count(&ring.r));
        }
        CtlState st;
        CtlConfig got;
        ctl_latest(ctl, &st, &got);
        FastOut o;
        fast_latest(f, 0, &o);
        check("controller: R held at the setpoint (FS rms)", std::hypot(o.x, o.y), setpoint, 1e-4);
        // the controller holds the measured R, 2f ripple included, so the amplitude may differ by the ripple's share
        const double u_ref = setpoint * std::sqrt(2.0) / G;
        const double share = ripple_bound(1.0, 1000.0, 1, 0.005) * std::sqrt(2.0);  // |H(2 f)| of one pole: 1.6 %
        check("controller: the tone's amplitude (FS peak)", g->src[src].amplitude, u_ref, 1.2 * share * u_ref);
        check("controller: acting, not held (flags 1 + 2)", static_cast<double>(st.flags & 7u), 3.0, 0.0);
        ctl_off(ctl);
        ctl_render(ctl, g, 10 * kFs, 480);
        ctl_latest(ctl, &st, &got);
        check("controller: off (flags 0)", static_cast<double>(st.flags), 0.0, 0.0);
        // switched on with limits that do not hold the tone's present amplitude: it must not step the output
        const double a_now = g->src[src].amplitude;
        CtlConfig high = cc;
        high.out_min = 0.2;  // above the present amplitude (about 0.057)
        check("controller: limits above the present amplitude accepted (1 = yes)", ctl_set(ctl, &high) ? 1.0 : 0.0, 1.0,
              0.0);
        for (uint64_t n0 = 10 * kFs; n0 < 10 * kFs + 4800; n0 += 480) ctl_render(ctl, g, n0, 480);
        ctl_latest(ctl, &st, &got);
        check("controller: not started, the present value outside the limits (flag 32)",
              static_cast<double>(st.flags & 32u), 32.0, 0.0);
        check("controller: the amplitude unchanged (FS peak)", g->src[src].amplitude, a_now, 0.0);
        check("controller: the readout gives the present value (FS peak)", st.output, a_now, 1e-12);
        CtlConfig over = cc;
        over.out_max = 1.5;
        check("controller: an amplitude limit above 1 FS peak refused (1 = refused)", ctl_set(ctl, &over) ? 0.0 : 1.0,
              1.0, 0.0);
        ctl_set(ctl, &cc);  // limits 0 to 0.5 again: it starts
        ctl_render(ctl, g, 10 * kFs + 4800, 480);
        ctl_latest(ctl, &st, &got);
        check("controller: with limits that hold the present value it starts (flag 32 gone)",
              static_cast<double>(st.flags & 32u), 0.0, 0.0);
        gen_commands_free(q);
        delete q;
        gen_free(g);
        delete g;
        delete ctl;
        delete f;
    }
}

// Refusals that name the setting (usability review, Section 2): each problem function gives the reason its setter
// refuses, and null exactly when the setter accepts.
static bool says(const char* why, const char* part) { return why != nullptr && std::strstr(why, part) != nullptr; }

static void check_named_refusals() {
    std::printf("refusals that name the setting\n");
    LockinBank k;
    lockin_init(&k, kFs, 2);
    DemodConfig c = demod_defaults();
    c.ref = REF_OSCILLATOR;
    c.freq = 1000.0;
    check("demodulator: valid settings give no reason (1 = none)", lockin_demod_problem(&k, 0, &c) ? 0.0 : 1.0, 1.0, 0.0);
    DemodConfig bad = c;
    bad.a = 5;
    check("demodulator: channel A named (1 = yes)", says(lockin_demod_problem(&k, 0, &bad), "channel A") ? 1.0 : 0.0, 1.0, 0.0);
    check("demodulator: and the setter refuses it (1 = refused)", lockin_set_demod(&k, 0, &bad, nullptr, nullptr) ? 0.0 : 1.0,
          1.0, 0.0);
    bad = c;
    bad.tau = 0.0;
    check("demodulator: the time constant named (1 = yes)", says(lockin_demod_problem(&k, 0, &bad), "time constant") ? 1.0 : 0.0,
          1.0, 0.0);
    bad = c;
    bad.ratio_to = 0;
    check("demodulator: a ratio to itself named (1 = yes)", says(lockin_demod_problem(&k, 0, &bad), "itself") ? 1.0 : 0.0, 1.0,
          0.0);
    PllConfig pc = {};
    pc.channel = 0;
    pc.bandwidth = 0.0;
    check("PLL: the loop bandwidth named (1 = yes)", says(lockin_pll_problem(&k, 0, &pc), "bandwidth") ? 1.0 : 0.0, 1.0, 0.0);
    lockin_free(&k);

    FastLockin* f = new FastLockin;
    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, 0);
    Controller* ctl = new Controller;
    ctl_init(ctl, kFs, f, q);
    fast_init(f, kFs, ctl->refs);
    FastConfig fc = {true, 0, FAST_OSCILLATOR, 0, 30000.0, 1, 0.0, 1, 0.005};
    check("fast demodulator: an oscillator above half the sample rate named (1 = yes)",
          says(fast_problem(f, 0, &fc), "half the sample rate") ? 1.0 : 0.0, 1.0, 0.0);
    check("fast demodulator: and the setter refuses it (1 = refused)", fast_set(f, 0, &fc) ? 0.0 : 1.0, 1.0, 0.0);
    fc.freq = 1000.0;
    check("fast demodulator: valid settings give no reason (1 = none)", fast_problem(f, 0, &fc) ? 0.0 : 1.0, 1.0, 0.0);

    CtlConfig cc = {true, 0, CTL_R, ACT_AMPLITUDE, 0, 0.01, 0.0, 1.0, 0.0, 1.5, 0.0};
    check("controller: an amplitude limit above 1 FS peak named (1 = yes)",
          says(ctl_problem(ctl, &cc), "0 to 1 FS peak") ? 1.0 : 0.0, 1.0, 0.0);
    cc.out_max = 0.5;
    cc.out_min = 0.6;
    check("controller: a minimum above the maximum named (1 = yes)", says(ctl_problem(ctl, &cc), "minimum") ? 1.0 : 0.0, 1.0,
          0.0);
    cc.out_min = 0.0;
    check("controller: valid settings give no reason (1 = none)", ctl_problem(ctl, &cc) ? 0.0 : 1.0, 1.0, 0.0);
    gen_commands_free(q);
    delete q;
    delete ctl;
    delete f;
}

int main() {
    std::printf("checks of the engine's signal generation and processing\n");
    check_waves();
    check_noise_kinds();
    check_mls_sweep_table_burst();
    check_averaging();
    check_cross_spectrum();
    check_trigger();
    check_fra();
    check_precision();
    check_spectrum_requests();
    check_lockin();
    check_lockin_stats();
    check_feedback();
    check_named_refusals();
    std::printf("%s\n", g_failures ? "SOME CHECKS FAILED" : "all checks passed");
    return g_failures ? 1 : 0;
}
