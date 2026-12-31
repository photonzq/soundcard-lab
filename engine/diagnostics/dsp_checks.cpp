// Checks of the engine's signal generation and processing: the generator's sources, the spectrum's averaging and
// cross-spectra, the scope trigger and its persistence picture, the frequency-response methods and the harmonic
// demodulator. Each check prints its value, the reference, the error and the tolerance, as in core_checks.cpp. No audio
// device is needed.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <limits>
#include <new>
#include <string>
#include <thread>
#include <vector>

#include "db_levels.h"
#include "demod.h"
#include "feedback.h"
#include "fft.h"
#include "gen_commands.h"
#include "gen_filter.h"
#include "generator.h"
#include "harmonic_sum.h"
#include "harmonics.h"
#include "ingest.h"
#include "live.h"
#include "lockin.h"
#include "nco.h"
#include "fra.h"
#include "auto_level.h"
#include "fra_run.h"
#include "refine.h"
#include "persistence.h"
#include "rec_trigger.h"
#include "spectrum.h"
#include "trigger.h"
#include "xcorr.h"
#include "xspectrum.h"

static int g_failures = 0;
static int g_checks = 0;
static const double kPiD = 3.14159265358979323846;
static const uint32_t kFs = 48000;

static void check(const char* what, double value, double reference, double tolerance) {
    double err = std::fabs(value - reference);
    bool ok = err <= tolerance;
    ++g_checks;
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

// Edges on frames (framework_plan.md, Section 126.6): at fs / N every edge of a pulse one frame wide and of a 50 %
// square falls on a frame, a 64-bit phase a little short of it where N times the step falls short of 2^64. Such an edge
// was once put on the wrong side of its frame, a whole step off in one to three of the first periods at 323 of these
// frequencies; every period must now repeat the last one's samples.
static void check_edges_on_frames() {
    std::printf("band-limited edges that fall on frames: every period the same\n");
    int bad_freqs = 0;
    double worst = 0.0;
    for (int shape_case = 0; shape_case < 2; ++shape_case) {
        for (int N = 8; N <= 400; ++N) {
            if (shape_case == 1 && N % 2) continue;
            const double d = shape_case == 0 ? 1.0 / N : 0.5;
            const int periods = 400;
            Generator g;
            gen_init(&g, 1, kFs);
            gen_add_wave(&g, 1, WAVE_SQUARE, static_cast<double>(kFs) / N, 0.5, d, 0.0, 0, UINT64_MAX, 0);
            std::vector<float> y = render(&g, static_cast<uint32_t>((periods + 1) * N));
            gen_free(&g);
            double w = 0.0;
            for (int i = 0; i < periods * N; ++i) w = std::max(w, std::fabs(static_cast<double>(y[i]) - y[i + N]));
            if (w > 1e-6) ++bad_freqs;
            worst = std::max(worst, w);
        }
    }
    check("frequencies fs/N, N = 8 to 400, a pulse one frame wide and a 50 % square: any period unlike the next",
          bad_freqs, 0, 0);
    check("  the largest difference between a sample and the one a period later (FS)", worst, 0.0, 1e-6);
    // the case found first: 1000 Hz, frames 48 and 49 as frames 96 and 97
    Generator g;
    gen_init(&g, 1, kFs);
    gen_add_wave(&g, 1, WAVE_SQUARE, 1000.0, 0.5, 1.0 / 48.0, 0.0, 0, UINT64_MAX, 0);
    std::vector<float> y = render(&g, 200);
    gen_free(&g);
    check("1000 Hz, a pulse one frame wide: frame 48 as frame 96 (FS)", y[48], y[96], 1e-6);
    check("  frame 49 as frame 97 (FS)", y[49], y[97], 1e-6);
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

    // The speech spectrum of IEC 60268-16 (framework_plan.md, Section 106.9): over one period of 65536 frames, each
    // octave's power against Table A.4's levels (as the AIJ benchmark A-21 prints them), no power outside the seven
    // octaves, pink within an octave (power times bin number constant), and the time the table takes to build.
    {
        const uint32_t S = 65536;
        const double table_a4[7] = {-2.5, 0.5, 0.0, -6.0, -12.0, -18.0, -24.0};
        const char* names[7] = {"125 Hz", "250 Hz", "500 Hz", "1 kHz", "2 kHz", "4 kHz", "8 kHz"};
        gen_init(&g, 1, kFs);
        const auto t0 = std::chrono::steady_clock::now();
        const int src = gen_add_sti_speech_noise(&g, 1, S, 20.0, 20000.0, 0.1, 7, 0, UINT64_MAX, 0);
        const double build_ms =
            std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
        std::vector<float> sp = render(&g, 2 * S);
        gen_free(&g);
        check("speech noise: added", src >= 0 ? 1.0 : 0.0, 1.0, 0.0);
        double ms = 0.0, rep_s = 0.0;
        for (uint32_t i = 0; i < S; ++i) {
            ms += static_cast<double>(sp[i]) * sp[i];
            rep_s = std::max(rep_s, static_cast<double>(std::fabs(sp[i] - sp[i + S])));
        }
        check("speech noise: rms (FS)", std::sqrt(ms / S), 0.1, 1e-6);
        check("speech noise: the second period repeats the first", rep_s, 0.0, 0.0);
        FftReal* fs_ = fft_real_create(S);
        std::vector<float> sps(S + 2), wsp(S);
        fft_real_forward(fs_, sp.data(), sps.data(), wsp.data());
        fft_real_destroy(fs_);
        double pw[7] = {0, 0, 0, 0, 0, 0, 0}, outside = 0.0, inside = 0.0, pk_lo = 1e300, pk_hi = 0.0;
        for (uint32_t k = 1; k < S / 2; ++k) {
            const double re = sps[2 * k], im = sps[2 * k + 1];
            const double pk = re * re + im * im;
            const double fk = static_cast<double>(k) * kFs / S;
            int o = -1;
            for (int band = -3; band <= 3; ++band) {
                const double fm = 1000.0 * std::pow(10.0, 0.3 * band);
                if (fk >= fm * std::pow(10.0, -0.15) && fk < fm * std::pow(10.0, 0.15)) o = band + 3;
            }
            if (o < 0) {
                outside += pk;
                continue;
            }
            pw[o] += pk;
            inside += pk;
            if (o == 3) pk_lo = std::min(pk_lo, pk * k), pk_hi = std::max(pk_hi, pk * k);
        }
        for (int o = 0; o < 7; ++o) {
            char what[96];
            std::snprintf(what, sizeof(what), "speech noise: %s octave re the 500 Hz octave (dB)", names[o]);
            check(what, 10.0 * std::log10(pw[o] / pw[2]), table_a4[o] - table_a4[2], 1e-3);
        }
        check("speech noise: power outside the seven octaves / inside", outside / inside, 0.0, 1e-9);
        check("speech noise: pink within the 1 kHz octave (largest / smallest power x bin - 1)", pk_hi / pk_lo - 1.0,
              0.0, 1e-4);
        std::printf("  (speech noise: a table of %u frames built in %.2f ms)\n", S, build_ms);
    }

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

// The windows against their sources (framework_plan.md, Section 63; the sources are cited in engine/src/spectrum.cpp,
// window_fill_d): the equivalent noise bandwidth N sum(w^2) / (sum w)^2 against the value each source prints (Heinzel,
// Ruediger and Schilling 2002: rectangular Eq. 56, Hann Eq. 71, 4-term Blackman-Harris Eq. 81, HFT90D Eq. 171,
// HFT116D Eq. 175, HFT144D Eq. 179, to half a unit of the last printed digit) or, for SciPy's flat top and the 7-term
// Blackman-Harris window, whose sources print none, against (a0^2 + sum_k a_k^2 / 2) / a0^2 of their coefficients;
// the value at the ends, w(0), zero for Heinzel's flat tops (his Eq. 161); and the leakage of a tone between bins.
static void check_windows() {
    std::printf("the windows against their sources\n");
    struct Ref {
        WindowKind kind;
        const char* name;
        double nenbw;  // bins
        double tol;
    };
    const Ref refs[kWindowKinds] = {
        {WIN_RECT, "rectangular (Heinzel Eq. 56)", 1.0000, 5e-5},
        {WIN_HANN, "Hann (Heinzel Eq. 71)", 1.5000, 5e-5},
        {WIN_BLACKMAN_HARRIS, "Blackman-Harris, 4 terms (Heinzel Eq. 81)", 2.0044, 5e-5},
        {WIN_FLATTOP, "SciPy's flat top (from its coefficients)", 3.7702464474434287, 1e-12},
        {WIN_BLACKMAN_HARRIS_7, "Blackman-Harris, 7 terms (from its coefficients)", 2.6319050184450474, 1e-12},
        {WIN_HFT90D, "HFT90D (Heinzel Eq. 171)", 3.8832, 5e-5},
        {WIN_HFT116D, "HFT116D (Heinzel Eq. 175)", 4.2186, 5e-5},
        {WIN_HFT144D, "HFT144D (Heinzel Eq. 179)", 4.5386, 5e-5},
        // Albrecht, ICASSP 2001, Table 2, p. 3084, row "7-term", printed to five decimals
        {WIN_ALBRECHT7, "Albrecht's minimum-sidelobe window, 7 terms (Albrecht, Table 2)", 2.63025, 5e-6},
    };
    const uint32_t n = 8192;
    for (const Ref& r : refs) {
        WelchConfig c = {n, n / 2, 1, r.kind, static_cast<double>(kFs), true};
        Welch w;
        welch_init(&w, &c);
        char what[160];
        std::snprintf(what, sizeof(what), "%s: equivalent noise bandwidth (bins)", r.name);
        check(what, welch_enbw_bins(&w), r.nenbw, r.tol);
        welch_free(&w);
    }
    std::vector<double> win(n);
    for (WindowKind k : {WIN_HFT90D, WIN_HFT116D, WIN_HFT144D}) {
        window_fill_d(k, n, win.data());
        double peak = 0;
        for (double v : win) peak = std::max(peak, std::fabs(v));
        char what[160];
        std::snprintf(what, sizeof(what), "%s: w(0) over the peak, 0 for a continuous end (Heinzel Eq. 161)",
                      window_name(k));
        check(what, win[0] / peak, 0.0, 1e-15);
    }
    // A -20 dBFS tone at 1000 Hz, between bins at 8192 points (170.67 bins), one segment from index 0, the mean level
    // from 10 to 12 kHz: SciPy's flat top leaks -151.0 dBFS there in this segment (floor_flicker_tool, Section 63);
    // HFT144D's leakage lies below the float32 tone's own rounding, near -204 dBFS.
    Generator g;
    gen_init(&g, 1, kFs);
    gen_add_tone(&g, 1, 1000.0, 0.1, 0.0, 0, UINT64_MAX, 0);
    const std::vector<float> x = render(&g, n);
    gen_free(&g);
    for (WindowKind k : {WIN_FLATTOP, WIN_HFT144D}) {
        WelchConfig c = {n, n, 1, k, static_cast<double>(kFs), true};
        c.average = AVG_NONE;
        Welch w;
        welch_init(&w, &c);
        welch_feed(&w, x.data(), n, 0);
        std::vector<double> p(welch_bins(&w));
        welch_power(&w, 0, p.data());
        double s = 0;
        int m = 0;
        for (uint32_t b = 0; b < p.size(); ++b) {
            const double f = b * welch_bin_hz(&w);
            if (f >= 10000.0 && f <= 12000.0) {
                s += p[b];
                ++m;
            }
        }
        const double level = 10 * std::log10(2 * s / m);
        char what[160];
        std::snprintf(what, sizeof(what), "%s: a -20 dBFS tone between bins, mean level 10 to 12 kHz (dBFS)",
                      window_name(k));
        if (k == WIN_FLATTOP)
            check(what, level, -151.0, 0.1);
        else
            check(what, level < -190.0 ? 1 : 0, 1, 0);
        welch_free(&w);
    }
}

// HFT144D as the engine's spectrum gives it, against G. Heinzel, A. Ruediger, R. Schilling (2002), Figure 44, p. 80
// (framework_plan.md, Section 84): a float32 tone of 0.5 FS from the generator at 1000 + d bins of an 8192-point
// transform, one segment, no average; the level at bin k is 10 log10 (2 P_k), so that 20 log10 0.5 is the tone's.
// The expected values are the window's response from its coefficients (hft144d_verify.py): Heinzel's e_max,
// +0.0021 dB (Eq. 181), at 0.3203 bins and -0.0021 dB at half a bin; half the 3 dB width of 4.4697 bins (Eq. 180),
// 2.234906 bins, at -3.000 dB; the near-in sidelobe, -144.1 dB at 7.073 bins (p. 47), -144.065 dB at 7.07328 bins.
static void check_hft144d_response() {
    std::printf("HFT144D in the engine's spectrum, against Heinzel et al. 2002, Figure 44\n");
    const uint32_t n = 8192;
    const double amp = 0.5, ref = 20.0 * std::log10(amp);
    // the level at bin `bin` of a tone at `bins` bins, in dB relative to the tone
    const auto level_at = [&](double bins, uint32_t bin) {
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_tone(&g, 1, bins * kFs / n, amp, 0.0, 0, UINT64_MAX, 0);
        const std::vector<float> x = render(&g, n);
        gen_free(&g);
        WelchConfig c = {n, n, 1, WIN_HFT144D, static_cast<double>(kFs), true};
        c.average = AVG_NONE;
        Welch w;
        welch_init(&w, &c);
        welch_feed(&w, x.data(), n, 0);
        std::vector<double> p(welch_bins(&w));
        welch_power(&w, 0, p.data());
        welch_free(&w);
        return 10.0 * std::log10(2.0 * p[bin]) - ref;
    };
    check("on a bin's centre: 0 dB (dB)", level_at(1000.0, 1000), 0.0, 1e-5);
    check("0.3203 bins off: e_max, +0.002130 dB (Heinzel Eq. 181: +0.0021) (dB)", level_at(1000.3203, 1000), 0.002130,
          1e-5);
    check("half a bin off: -0.002130 dB (dB)", level_at(1000.5, 1000), -0.002130, 1e-5);
    double worst = 0.0;
    for (int i = 0; i <= 50; ++i) worst = std::max(worst, std::fabs(level_at(1000.0 + 0.01 * i, 1000)));
    check("the largest error from 0 to 0.5 bins in steps of 0.01: 0.00213 dB (Heinzel Eq. 181: 0.0021) (dB)", worst,
          0.00213, 2e-5);
    check("2.234906 bins off: -3.000 dB, half the 3 dB width of Heinzel Eq. 180 (dB)", level_at(1000.765094, 1003),
          -3.0, 1e-3);
    check("7.07328 bins off: the near-in sidelobe, -144.065 dB (Heinzel p. 47: -144.1 at 7.073) (dB)",
          level_at(1000.92672, 1008), -144.065, 0.2);
}

// The dB levels of the published spectrum and the gateway's spectrogram rows (db_levels.h; performance_review.md,
// "The dB conversion timed"), through the compiler's vector log10 from a file built with fast-math, or the portable
// logarithm under clang: each float against the scalar form the engine had, x > 1e-30 ? 10 log10 x : -300, for 20 000
// powers log-uniform over 30 decades from 0.5 down, the floor's inputs and a NaN among them, at the two scales the
// engine uses (1, the density; 2, the power), out of place and in place. The benchmark found every float equal; a
// vector logarithm a few units in the last place from the scalar one could change a float by one step, so up to one
// in a thousand may differ, by at most one float step at 300 dB (2^-15 = 3.05e-5 dB).
static void check_db_levels() {
    std::printf("db_levels: the dB conversion against the scalar log10\n");
    const size_t n = 20000;
    std::vector<double> p(n), q(n);
    std::vector<float> got(n);
    uint64_t s = 88172645463325252ull;
    for (size_t i = 0; i < n; ++i) {
        s = s * 6364136223846793005ull + 1442695040888963407ull;  // Knuth's MMIX constants
        p[i] = 0.5 * std::pow(10.0, -30.0 * (static_cast<double>(s >> 11) / 9007199254740992.0));
    }
    const double special[] = {0.0, 1e-35, 0.5e-30, std::numeric_limits<double>::quiet_NaN(), -1.0, 0.5, 1e-30};
    for (size_t k = 0; k < sizeof special / sizeof special[0]; ++k) p[11 * k + 5] = special[k];
    for (const double scale : {1.0, 2.0}) {
        for (const bool in_place : {false, true}) {
            std::vector<double> work = p;
            db_levels(work.data(), scale, n, got.data(), in_place ? work.data() : q.data());
            size_t differ = 0;
            double worst = 0.0;
            bool floors = true;
            for (size_t i = 0; i < n; ++i) {
                const double x = scale * p[i];
                const float want = static_cast<float>(x > 1e-30 ? 10.0 * std::log10(x) : -300.0);
                if (std::memcmp(&want, &got[i], sizeof want) != 0) {
                    ++differ;
                    worst = std::max(worst, static_cast<double>(std::fabs(got[i] - want)));
                }
                if (!(x > 1e-30) && got[i] != -300.0f) floors = false;
            }
            char what[160];
            std::snprintf(what, sizeof what, "  scale %g, %s: share of floats unlike the scalar form's", scale,
                          in_place ? "in place" : "out of place");
            check(what, static_cast<double>(differ) / n, 0.0, 1e-3);
            check("    the largest difference (dB)", worst, 0.0, 3.06e-5);
            check("    every power not above 1e-30, and the NaN, reads -300 dB exactly (1 = yes)", floors ? 1.0 : 0.0,
                  1.0, 0.0);
        }
    }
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

    // RACE-8: the tone moved from 500 Hz to 1 kHz at output index 4800; with Delta = 123.25 the change reaches the input at
    // 4923.25. Before it the triggers lie on the old grid (500 Hz from index 0, every 96 frames from 123.25), from it on
    // the new one (1 kHz from 4800, every 48 frames from 4923.25), which here starts where the old one's 50th falls.
    std::memset(&tc, 0, sizeof(tc));
    tc.type = TRIG_GENERATOR;
    tc.prev_index0 = 0;
    tc.prev_phase0 = 0;
    tc.prev_step = nco_step(500.0, kFs);
    tc.prev_delta = 123.25;
    tc.ref_index0 = 4800;
    tc.ref_phase0 = 0;
    tc.ref_step = nco_step(1000.0, kFs);
    tc.ref_delta = 123.25;
    tc.switch_index = 4923.25;
    trig_init(&d, &tc);
    k = trig_scan(&d, nullptr, 1, 4600, 480, t.data(), 100);
    double worst_before = 0.0, worst_after = 0.0;
    uint32_t before = 0;
    for (uint32_t i = 0; i < k; ++i) {
        if (t[i] < 4923.25) {
            ++before;
            worst_before = std::max(worst_before, std::fabs(t[i] - (123.25 + 96.0 * std::round((t[i] - 123.25) / 96.0))));
        } else {
            worst_after = std::max(worst_after, std::fabs(t[i] - (4923.25 + 48.0 * std::round((t[i] - 4923.25) / 48.0))));
        }
    }
    check("RACE-8: before the switch, the old grid's triggers (3 of 500 Hz in 4600 .. 4923.25)", before, 3, 0);
    check("RACE-8: ... on the old grid (largest error, frames)", worst_before, 0.0, 1e-6);
    check("RACE-8: from the switch, the new grid's (4923.25 .. 5080: 4)", k - before, 4, 0);
    check("RACE-8: ... on the new grid (largest error, frames)", worst_after, 0.0, 1e-6);
    tc.prev_step = 0;  // the tone started at 4800: no trigger before the switch
    trig_init(&d, &tc);
    k = trig_scan(&d, nullptr, 1, 4600, 480, t.data(), 100);
    check("RACE-8: a tone just started: the first trigger at the switch", k > 0 ? t[0] : -1.0, 4923.25, 1e-9);
    tc.prev_step = nco_step(500.0, kFs);  // the tone stopped at 4800: the old grid's triggers, then none
    tc.ref_step = 0;
    trig_init(&d, &tc);
    k = trig_scan(&d, nullptr, 1, 4600, 960, t.data(), 100);
    check("RACE-8: a tone stopped: only the old grid's 3 triggers before the switch", k, 3, 0);
    check("RACE-8: ... the last before the switch", k > 0 ? t[k - 1] : -1.0, 123.25 + 96.0 * 49, 1e-6);

    // Scope modes on the clean sine, fed in blocks of 480 frames. Normal mode with one trigger at a time (the
    // persistence off) takes the first trigger of a block and passes over the others that come while it waits, one
    // trace per block; with every trace (the persistence on) it takes every trigger whose trace does not overlap the one
    // before (holdoff 0; a span of two periods takes every other trigger). Auto mode without a trigger in sight (level
    // above the signal) gives untriggered traces.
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
    int counts[4] = {0, 0, 0, 0};  // normal one at a time, single, auto, normal every trace
    double worst_x0 = 0.0;
    // The reference for normal mode: the rule of interfaces.md, Section 24.1, applied to the detector's own trigger
    // times. A trigger is accepted when its trace starts at or after the end of the trace accepted before it; it
    // becomes a trace once its post-trigger frames have arrived, here by the end of the second.
    uint32_t by_rule = 0;
    {
        TriggerDetector rd;
        trig_init(&rd, &sc.trigger);
        std::vector<double> rt(4000);
        const uint32_t rk = trig_scan(&rd, clean.data(), 1, 0, n, rt.data(), 4000);
        uint64_t accepted_end = 0;
        for (uint32_t i = 0; i < rk; ++i) {
            if (rt[i] + 1.0 < static_cast<double>(sc.pre_frames)) continue;
            const uint64_t start = static_cast<uint64_t>(std::floor(rt[i])) + 1 - sc.pre_frames;
            if (start < accepted_end) continue;
            accepted_end = start + sc.span;
            if (start + sc.span <= n) ++by_rule;
        }
    }
    for (int mode = 0; mode < 4; ++mode) {
        ScopeState s;
        sc.mode = mode == 1 ? TRIG_SINGLE : (mode == 2 ? TRIG_AUTO : TRIG_NORMAL);
        sc.trigger.level = mode == 2 ? 0.9 : 0.0;  // auto: the level is never reached
        scope_init(&s, &sc);
        scope_every_trace(&s, mode == 3);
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
    std::printf("  (traces in 1 s: normal %d one trigger at a time and %d every trace, single %d, auto without triggers "
                "%d)\n", counts[0], counts[3], counts[1], counts[2]);
    check("scope, normal mode, one trigger at a time: one trace per block of 480 frames, here 100", counts[0], 100, 0);
    check("scope, normal mode, every trace: a trace at every trigger whose trace does not overlap the one before",
          counts[3], by_rule, 0);
    check("scope, single mode: one trace", counts[1], 1, 0);
    check("scope, auto mode without triggers: one trace per auto time-out of 4800 frames", counts[2], 10, 0);
    check("scope: trigger lies pre_frames after the trace's start (largest excess, frames)", worst_x0, 0.0, 1e-9);
}

// ---- the scope's persistence picture --------------------------------------------------------------------------------

// The weighted hits of one pixel of channel c: row r from the top, column x.
static double hits_at(const Persist* p, uint32_t c, uint32_t r, uint32_t x) {
    return p->hits[(static_cast<uint64_t>(c) * p->cfg.height + r) * p->cfg.width + x];
}

// Scope traces fed as one piece of n frames and then taken until none is ready; returns how many.
static uint32_t traces_in_one_piece(ScopeState* s, const float* x, uint32_t n, double* worst_from_grid) {
    ScopeTrace tr;
    uint32_t count = 0;
    *worst_from_grid = 0.0;
    bool got = scope_feed(s, x, 1, 0, n, true, n, &tr);
    while (got) {
        ++count;
        *worst_from_grid = std::max(*worst_from_grid, std::fabs(tr.trigger_time - 48.0 * std::round(tr.trigger_time / 48.0)));
        got = scope_feed(s, nullptr, 1, n, 0, true, n, &tr);
    }
    return count;
}

// The pictures the live processor publishes with a length in seconds (interfaces.md, Section 24.4): a stream of one
// channel in heap memory, fed in packets of 2 ms (96 frames) with a poll of the live processor after each, as the
// engine's main loop polls every 2 ms. A pulse of 1 ms at 0.5 FS every 0.5 s gives a trace at 2 a second (normal mode,
// rising edge at 0.25 FS); the picture, 64 x 32 over -1 .. 1 FS, fades over 2 s and may be published 10 times a second.
// For 5 s the pulses come, then 5 s of silence. A picture goes out only when traces were counted (or after a setting),
// not while the picture only fades, since the page fades it (Section 24.5): one picture per trace in the first 5 s,
// none after. Before this rule the pictures went out 10 times a second while traces came and, in seconds, while the
// picture still faded (4.5 s after the last trace with a length of 2 s).
static void check_persist_publishing() {
    std::printf("scope persistence: the pictures published with a length in seconds\n");
    const uint64_t capacity = 1u << 17, blocks = 1024, packet = 96;
    const StreamLayout layout = stream_layout(capacity, 1, blocks);
    void* stream_mem = ::operator new(static_cast<size_t>(layout.total_bytes), std::align_val_t(4096));
    std::memset(stream_mem, 0, static_cast<size_t>(layout.total_bytes));
    StreamViews v;
    check("publishing: stream set up", stream_init(stream_mem, layout.total_bytes, 1, kFs, 1, capacity, packet, blocks, &v),
          1, 0);
    Ingest in;
    ingest_init(&in, &v.ring, &v.blocks, nullptr, FMT_F32, 1, kFs, packet, kFs);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 1, 1000, 8192, req);
    const uint64_t res_bytes = results_layout_bytes(req, kLiveSlots);
    void* res_mem = ::operator new(static_cast<size_t>(res_bytes), std::align_val_t(4096));
    std::memset(res_mem, 0, static_cast<size_t>(res_bytes));
    results_init(res_mem, res_bytes, req, kLiveSlots, 1);
    Live L;
    check("publishing: live processor set up", live_init(&L, &v, res_mem, 0, 1, kFs, 8192), 1, 0);
    check("publishing: persistence slot found", live_persist_init(&L, kPersistSlot), 1, 0);
    reader_start_at(&L.reader, 0);
    LiveScopeSettings ss;
    std::memset(&ss, 0, sizeof(ss));
    ss.scope.trigger.type = TRIG_EDGE;
    ss.scope.trigger.slope = SLOPE_RISING;
    ss.scope.trigger.level = 0.25;
    ss.scope.trigger.hysteresis = 0.01;
    ss.scope.mode = TRIG_NORMAL;
    ss.scope.span = 480;
    ss.scope.pre_frames = 120;
    ss.scope.auto_timeout = 4800;
    ss.max_points = 1000;
    live_set_scope(&L, &ss);
    PersistConfig pc;
    std::memset(&pc, 0, sizeof(pc));
    pc.width = 64;
    pc.height = 32;
    pc.flags = PERSIST_ON | PERSIST_SECONDS;
    pc.length = 2.0;
    for (uint32_t c = 0; c < kPersistMaxChannels; ++c) {
        pc.y_min[c] = -1.0f;
        pc.y_max[c] = 1.0f;
    }
    check("publishing: persistence set (64 x 32, 2 s, 10 pictures a second)", live_set_persist(&L, &pc, 10.0, 7.0), 1, 0);
    ResultSlotControl* ctl = results_control(res_mem, kPersistSlot);
    std::vector<float> pkt(packet);
    uint64_t written = 0;
    // Feed `seconds` of capture, the pulses on or off; count the pictures published after the first poll (the picture
    // a setting asks for), and note the capture time of the last one.
    double last_picture_s = -1.0;
    auto feed = [&](double seconds, bool pulses) {
        const uint64_t before = ctl->published.load(std::memory_order_acquire);
        const uint64_t end = written + static_cast<uint64_t>(seconds * kFs);
        while (written < end) {
            for (uint64_t i = 0; i < packet; ++i) {
                const uint64_t k = (written + i) % 24000;  // a pulse of 48 frames from frame 12000 of every 0.5 s
                pkt[i] = pulses && k >= 12000 && k < 12048 ? 0.5f : 0.0f;
            }
            ingest_packet(&in, pkt.data(), static_cast<uint32_t>(packet), written, written * 10000000ull / kFs, 0);
            written += packet;
            const uint64_t n0 = ctl->published.load(std::memory_order_acquire);
            live_poll(&L);
            if (ctl->published.load(std::memory_order_acquire) != n0) last_picture_s = static_cast<double>(written) / kFs;
        }
        return ctl->published.load(std::memory_order_acquire) - before;
    };
    ingest_packet(&in, pkt.data(), static_cast<uint32_t>(packet), 0, 0, 0);  // silence, and the setting's picture
    written = packet;
    live_poll(&L);
    const uint64_t with_traces = feed(5.0 - static_cast<double>(packet) / kFs, true);
    const double last_trace_s = L.persist.last_u, picture_s = last_picture_s;
    const uint64_t traces = L.persist.records;
    // The latest picture, of the last trace: published at the first poll after the trace's post-trigger frames came.
    std::vector<float> vals(64 * 32 / 4);
    ResultBuffer hdr;
    const uint64_t number = results_read(res_mem, kPersistSlot, &hdr, vals.data(), vals.size());
    PersistResultInfo info;
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    const uint8_t* px = reinterpret_cast<const uint8_t*>(vals.data());
    uint8_t top = 0;
    for (uint32_t i = 0; i < 64 * 32; ++i) top = std::max(top, px[i]);
    const uint64_t after = feed(5.0, false);
    std::printf("  (traces counted: %llu, the last at %.4f s; pictures published: %llu in the 5 s with traces, %.1f a "
                "second, and %llu in the 5 s after the last trace; the last picture at %.3f s)\n",
                static_cast<unsigned long long>(traces), last_trace_s, static_cast<unsigned long long>(with_traces),
                static_cast<double>(with_traces) / 5.0, static_cast<unsigned long long>(after), last_picture_s);
    check("publishing: a trace every 0.5 s for 5 s (traces counted)", static_cast<double>(traces), 10, 0);
    check("publishing: traces at 2 a second, pictures allowed at 10: one picture per trace", static_cast<double>(with_traces),
          10, 0);
    check("publishing: no traces for 5 s, the picture only fading: no picture", static_cast<double>(after), 0, 0);
    // The fade beside the picture: exp(-ln(255) (t - u_last) / 2 s), t the capture time of the poll that published it
    // and u_last the trigger time of the last trace (7.5 ms of post-trigger frames and up to one 2 ms poll before it).
    const double fade_expected = std::exp(-std::log(255.0) * (picture_s - last_trace_s) / 2.0);
    std::printf("  (the last trace's picture: published %.4f s after its trigger, fade %.6f)\n", picture_s - last_trace_s,
                info.fade);
    check("fade field: the picture's fade at its publication, exp(-ln(255) (t - u_last) / L)", info.fade, fade_expected,
          1e-12);
    check("fade field: below 1, as the time since the trace makes it (1 = yes)", info.fade < 1.0 ? 1 : 0, 1, 0);
    check("fade field: the bytes without the fade, the brightest 255", top, 255, 0);
    check("rows: the first row touched, the pulse's top at 0.5 FS (row (1 - 0.5) 16)", info.first_row, 8, 0);
    check("rows: the end of the rows touched, after the baseline's row 16", info.end_row, 17, 0);
    uint32_t outside = 0;
    for (uint32_t i = 0; i < 64 * 32; ++i) outside += (i / 64 < info.first_row || i / 64 >= info.end_row) && px[i] ? 1u : 0u;
    check("rows: lit bytes outside them", outside, 0, 0);
    check("no picture while only fading: the latest picture is still the last trace's (result number)",
          static_cast<double>(results_read(res_mem, kPersistSlot, &hdr, vals.data(), vals.size())),
          static_cast<double>(number), 0);
    // A clear (the same settings again) publishes at the next poll, although no trace comes: empty, nothing touched.
    live_set_persist(&L, &pc, 10.0, 8.0);
    check("a clear: one picture at the next poll without traces", static_cast<double>(feed(0.01, false)), 1, 0);
    results_read(res_mem, kPersistSlot, &hdr, vals.data(), vals.size());
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    check("a clear: no rows touched (first_row 1000 + end_row)", info.first_row * 1000.0 + info.end_row, 0, 0);
    check("a clear: fade 1 before the first trace", info.fade, 1.0, 0.0);
    live_free(&L);
    ingest_free(&in);
    ::operator delete(res_mem, std::align_val_t(4096));
    ::operator delete(stream_mem, std::align_val_t(4096));
}

// The recording trigger (rec_trigger.h; recording.md, Section 7): the bursts it writes, the ring of 64, a break, the
// generator's phase, and its slot as live_poll publishes it.
static void check_rec_trigger() {
    std::printf("recording trigger: bursts, the ring, a break, the generator, the slot\n");
    // A pulse train: each pulse steps from 0 to 0.5 between frames a - 1 and a and stays 10 frames, so that a rising
    // edge at level 0.25 crosses at a - 0.5 exactly (linear interpolation, trigger.cpp).
    auto pulses = [](uint64_t n, uint64_t first_pulse, uint64_t period, uint64_t count) {
        std::vector<float> x(static_cast<size_t>(n), 0.0f);
        for (uint64_t k = 0; k < count; ++k)
            for (uint64_t i = first_pulse + k * period; i < first_pulse + k * period + 10 && i < n; ++i) x[i] = 0.5f;
        return x;
    };
    TriggerConfig cfg = {};
    cfg.type = TRIG_EDGE;
    cfg.slope = SLOPE_RISING;
    cfg.level = 0.25;
    cfg.hysteresis = 0.01;
    // 200 pulses at 1 kHz from frame 10000, then one pulse at frame 30000; min_gap 10 ms = 480 frames: a record takes the
    // triggers within 480 frames of its first, ten of them (48 k < 480 for k = 0 .. 9).
    std::vector<float> x = pulses(40000, 10000, 48, 200);
    for (uint64_t i = 30000; i < 30010; ++i) x[i] = 0.5f;
    RecTrigger t;
    rec_trig_set(&t, &cfg, 480, 3);
    uint32_t found = 0;
    for (uint64_t at = 0; at < x.size(); at += 96)  // in packets of 96 frames, as the engine feeds them
        found += rec_trig_feed(&t, x.data() + at, 1, at, std::min<uint64_t>(96, x.size() - at), true);
    check("bursts: triggers found (200 + 1)", found, 201, 0);
    check("bursts: triggers counted", static_cast<double>(t.triggers), 201, 0);
    check("bursts: records written, 200 / 10 + 1", static_cast<double>(t.count), 21, 0);
    check("bursts: record 1 first, frame 10000 - 0.5", rec_trig_record(&t, 1).first, 9999.5, 1e-9);
    check("bursts: record 1 last, 9999.5 + 9 x 48", rec_trig_record(&t, 1).last, 10431.5, 1e-9);
    check("bursts: record 2 first, 9999.5 + 10 x 48", rec_trig_record(&t, 2).first, 10479.5, 1e-9);
    check("bursts: record 20 last, 9999.5 + 199 x 48", rec_trig_record(&t, 20).last, 19551.5, 1e-9);
    check("bursts: record 21, the lone pulse (first)", rec_trig_record(&t, 21).first, 29999.5, 1e-9);
    check("bursts: record 21, the lone pulse (last = first)", rec_trig_record(&t, 21).last, 29999.5, 1e-9);
    check("bursts: each record spans less than min_gap (record 20: last - first)",
          rec_trig_record(&t, 20).last - rec_trig_record(&t, 20).first, 432, 0);
    check("scan: first frame scanned", static_cast<double>(t.start_index), 0, 0);
    check("scan: end scanned, the frames fed", static_cast<double>(t.scanned_end), 40000, 0);
    check("generation kept", static_cast<double>(t.generation), 3, 0);

    // The ring: 1000 pulses at 1 kHz make 100 records; the newest 64 stay, records 37 to 100.
    std::vector<float> y = pulses(60000, 1000, 48, 1000);
    rec_trig_set(&t, &cfg, 480, 4);
    rec_trig_feed(&t, y.data(), 1, 0, y.size(), true);
    check("ring: records written", static_cast<double>(t.count), 100, 0);
    check("ring: record 37, the oldest kept (first: 999.5 + 360 x 48)", rec_trig_record(&t, 37).first, 18279.5, 1e-9);
    check("ring: record 100, the newest (last: 999.5 + 999 x 48)", rec_trig_record(&t, 100).last, 48951.5, 1e-9);

    // A break: a piece that ends low and one that starts high is a rising step, but not across a break.
    std::vector<float> lo(96, 0.0f), hi(96, 0.5f);
    rec_trig_set(&t, &cfg, 480, 5);
    rec_trig_feed(&t, lo.data(), 1, 0, 96, true);
    check("break: a step across a break is no trigger", rec_trig_feed(&t, hi.data(), 1, 96, 96, false), 0, 0);
    rec_trig_set(&t, &cfg, 480, 6);
    rec_trig_feed(&t, lo.data(), 1, 0, 96, true);
    check("break: the same step without a break is one", rec_trig_feed(&t, hi.data(), 1, 96, 96, true), 1, 0);
    check("break: at frame 96 - 0.5", rec_trig_record(&t, 1).first, 95.5, 1e-9);

    // The generator's phase: a tone of 1 kHz from output frame 0 at phase 0, Delta = 100.25 frames: triggers at
    // 100.25 + 48 k for every whole k, the tone's phase being periodic, so the first at or after frame 0 is
    // 100.25 - 2 x 48 = 4.25; records of ten.
    TriggerConfig g = {};
    g.type = TRIG_GENERATOR;
    g.ref_index0 = 0;
    g.ref_phase0 = 0;
    g.ref_step = nco_step(1000.0, kFs);
    g.ref_delta = 100.25;
    rec_trig_set(&t, &g, 480, 7);
    const uint32_t gfound = rec_trig_feed(&t, nullptr, 1, 0, 4800, true);
    check("generator: triggers in 0.1 s at 1 kHz", gfound, 100, 0);
    check("generator: records of ten", static_cast<double>(t.count), 10, 0);
    check("generator: record 1 first, Delta - 2 x 48", rec_trig_record(&t, 1).first, 4.25, 1e-6);
    check("generator: record 1 last, 4.25 + 9 x 48", rec_trig_record(&t, 1).last, 436.25, 1e-6);

    // The slot, through live_poll: packets of 96 frames, a pulse every 0.25 s.
    const uint64_t capacity = 1u << 17, blocks = 1024, packet = 96;
    const StreamLayout layout = stream_layout(capacity, 2, blocks);
    void* stream_mem = ::operator new(static_cast<size_t>(layout.total_bytes), std::align_val_t(4096));
    std::memset(stream_mem, 0, static_cast<size_t>(layout.total_bytes));
    StreamViews v;
    check("slot: stream set up", stream_init(stream_mem, layout.total_bytes, 1, kFs, 2, capacity, packet, blocks, &v), 1,
          0);
    Ingest in;
    ingest_init(&in, &v.ring, &v.blocks, nullptr, FMT_F32, 2, kFs, packet, kFs);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t res_bytes = results_layout_bytes(req, kLiveSlots);
    void* res_mem = ::operator new(static_cast<size_t>(res_bytes), std::align_val_t(4096));
    std::memset(res_mem, 0, static_cast<size_t>(res_bytes));
    results_init(res_mem, res_bytes, req, kLiveSlots, 1);
    Live L;
    check("slot: live processor set up", live_init(&L, &v, res_mem, 0, 1, kFs, 8192), 1, 0);
    check("slot: found", live_rec_trigger_init(&L, kRecTriggerSlot), 1, 0);
    reader_start_at(&L.reader, 0);
    TriggerConfig c1 = cfg;
    c1.channel = 1;  // the second channel: the first stays silent
    TriggerConfig c9 = cfg;
    c9.channel = 2;
    check("slot: channel 2 of a stereo input refused (1 = refused)", live_set_rec_trigger(&L, &c9, 480, 9) ? 0 : 1, 1, 0);
    check("slot: set on channel 1", live_set_rec_trigger(&L, &c1, 480, 9), 1, 0);
    ResultSlotControl* ctl = results_control(res_mem, kRecTriggerSlot);
    std::vector<float> pkt(2 * packet);
    uint64_t written = 0;
    auto feed = [&](double seconds, bool with_pulses) {
        const uint64_t before = ctl->published.load(std::memory_order_acquire);
        const uint64_t end = written + static_cast<uint64_t>(seconds * kFs);
        while (written < end) {
            for (uint64_t i = 0; i < packet; ++i) {
                const uint64_t k = (written + i) % 12000;  // a pulse of 10 frames from frame 6000 of every 0.25 s
                pkt[2 * i] = 0.0f;
                pkt[2 * i + 1] = with_pulses && k >= 6000 && k < 6010 ? 0.5f : 0.0f;
            }
            ingest_packet(&in, pkt.data(), static_cast<uint32_t>(packet), written, written * 10000000ull / kFs, 0);
            written += packet;
            live_poll(&L);
        }
        return ctl->published.load(std::memory_order_acquire) - before;
    };
    const uint64_t pub_pulses = feed(1.0, true);
    std::vector<float> vals(4 * kRecTrigRecords);
    ResultBuffer hdr;
    results_read(res_mem, kRecTriggerSlot, &hdr, vals.data(), vals.size());
    RecTriggerResultInfo info;
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    const double* rv = reinterpret_cast<const double*>(vals.data());
    check("slot: kind 12", hdr.kind, RES_REC_TRIGGER, 0);
    check("slot: four records in 1 s (pulses at 0.125, 0.375, 0.625, 0.875 s)", static_cast<double>(info.count), 4, 0);
    check("slot: points, two per record", hdr.points, 8, 0);
    check("slot: record 1 first, frame 6000 - 0.5", rv[0], 5999.5, 1e-9);
    check("slot: record 4 last, frame 42000 - 0.5", rv[7], 41999.5, 1e-9);
    check("slot: generation", static_cast<double>(info.generation), 9, 0);
    check("slot: channel", info.channel, 1, 0);
    check("slot: on", info.on, 1, 0);
    check("slot: min_gap", static_cast<double>(info.min_gap), 480, 0);
    check("slot: level", info.level, 0.25, 0);
    // the latest publication is at most 50 ms (2400 frames) old: its scanned end lies within that of the newest frame
    check("slot: end scanned, within the 50 ms between publications (written - 1200 +- 1200)",
          static_cast<double>(hdr.end_index), static_cast<double>(written) - 1200.0, 1200.0);
    // published: at the setting's first poll, at each of the 4 triggers' polls and every 50 ms of capture in between:
    // 20 to 25 in 1 s
    check("slot: publications in 1 s with 4 triggers, 20 to 25 (22.5 +- 2.5)", static_cast<double>(pub_pulses), 22.5,
          2.5);
    const uint64_t pub_quiet = feed(1.0, false);
    check("slot: publications in 1 s of silence, every 50 ms (20 +- 1)", static_cast<double>(pub_quiet), 20, 1);
    results_read(res_mem, kRecTriggerSlot, &hdr, vals.data(), vals.size());
    check("slot: end scanned keeps up in silence (written - 1200 +- 1200)", static_cast<double>(hdr.end_index),
          static_cast<double>(written) - 1200.0, 1200.0);
    live_rec_trigger_off(&L);
    const uint64_t pub_off = feed(1.0, true);
    results_read(res_mem, kRecTriggerSlot, &hdr, vals.data(), vals.size());
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    check("slot: switched off, published once", static_cast<double>(pub_off), 1, 0);
    check("slot: switched off, on 0", info.on, 0, 0);
    check("slot: switched off, the records stay (count)", static_cast<double>(info.count), 4, 0);
    live_free(&L);
    ingest_free(&in);
    ::operator delete(res_mem, std::align_val_t(4096));
    ::operator delete(stream_mem, std::align_val_t(4096));
}

// The X-Y picture (persistence.h, PERSIST_XY; framework_plan.md, Section 76.7): persist_add_xy on its own.
static void check_xy_persistence() {
    std::printf("X-Y picture: two channels against each other, every frame\n");
    // A circle of radius 0.5 FS, x = 0.5 cos and y = 0.5 sin of a 100 Hz phase at 48 kHz (480 frames a turn, 10 turns
    // in 4800 frames), on 64 x 64 pixels over -1 .. 1 FS on both axes, 32 pixels per FS: centre (32, 32), radius 16.
    const uint32_t n = 4800, W = 64, H = 64;
    std::vector<float> fr(2 * n), far_right(2 * n);
    for (uint32_t i = 0; i < n; ++i) {
        const double t = 2.0 * kPiD * 100.0 * i / kFs;
        fr[2 * i] = static_cast<float>(0.5 * std::cos(t));
        fr[2 * i + 1] = static_cast<float>(0.5 * std::sin(t));
        far_right[2 * i] = static_cast<float>(1.5 + 0.25 * std::cos(t));  // wholly right of the picture
        far_right[2 * i + 1] = fr[2 * i + 1];
    }
    PersistConfig pc;
    std::memset(&pc, 0, sizeof(pc));
    pc.width = W;
    pc.height = H;
    pc.flags = PERSIST_ON | PERSIST_PER_SAMPLE | PERSIST_SECONDS | PERSIST_XY;
    pc.length = 0.0;  // infinite: every interval adds 1 in all
    pc.x_channel = 0;
    pc.y_channel = 1;
    pc.x_min = -1.0f;
    pc.x_max = 1.0f;
    pc.y_min[0] = -1.0f;
    pc.y_max[0] = 1.0f;
    Persist p;
    std::memset(&p, 0, sizeof(p));
    check("X-Y picture set (1 = yes)", persist_set(&p, &pc, 2), 1, 0);
    check("X-Y picture: one picture of two channels", p.channels, 1, 0);
    const auto sum = [&]() {
        double s = 0.0;
        for (uint32_t i = 0; i < W * H; ++i) s += p.hits[i];
        return s;
    };
    persist_add_xy(&p, fr.data(), 2, 0, n, n / static_cast<double>(kFs), true);
    check("one run: the hits add up to its 4799 intervals", sum(), 4799.0, 1e-9);
    check("one run: frames counted", static_cast<double>(p.records), 4800.0, 0);
    // Every pixel the circle crosses has its centre within half a diagonal (0.7071 pixels) of the circle.
    double worst = 0.0;
    uint32_t lit = 0;
    for (uint32_t r = 0; r < H; ++r)
        for (uint32_t c = 0; c < W; ++c)
            if (p.hits[r * W + c] > 0.0) {
                ++lit;
                const double d = std::fabs(std::hypot(c + 0.5 - 32.0, r + 0.5 - 32.0) - 16.0);
                worst = std::max(worst, d);
            }
    check("one run: each lit pixel's centre from the circle (pixels, at most half a diagonal)", worst, 0.0, 0.7072);
    check("one run: the centre pixel dark (hits)", p.hits[32 * W + 32], 0.0, 0);
    std::printf("    (%u pixels lit)\n", lit);
    std::vector<double> whole(p.hits, p.hits + W * H);
    std::vector<uint8_t> bytes(W * H);
    persist_encode(&p, 0, 1.0, bytes.data());
    check("one run: the brightest byte", *std::max_element(bytes.begin(), bytes.end()), 255, 0);
    // The same frames in ten pieces of 480, each joined to the one before: the same picture as the one run.
    persist_clear(&p);
    for (uint32_t k = 0; k < 10; ++k)
        persist_add_xy(&p, fr.data() + 2 * 480 * k, 2, 480 * k, 480, (480.0 * (k + 1)) / kFs, true);
    double diff = 0.0;
    for (uint32_t i = 0; i < W * H; ++i) diff = std::max(diff, std::fabs(p.hits[i] - whole[i]));
    check("ten joined pieces: the picture of the one run (largest difference in hits)", diff, 0.0, 0);
    // A break before the sixth piece: the line from piece five's last frame to piece six's first is not drawn.
    persist_clear(&p);
    for (uint32_t k = 0; k < 10; ++k)
        persist_add_xy(&p, fr.data() + 2 * 480 * k, 2, 480 * k, 480, (480.0 * (k + 1)) / kFs, k != 5);
    check("a break between two pieces: one interval fewer", sum(), 4798.0, 1e-9);
    // A piece that does not follow on (another first index) is not joined either.
    persist_clear(&p);
    persist_add_xy(&p, fr.data(), 2, 0, 480, 0.01, true);
    persist_add_xy(&p, fr.data() + 2 * 480, 2, 481, 480, 0.02, true);
    check("a piece that does not follow on: not joined (intervals)", sum(), 2.0 * 479.0, 1e-9);
    // A run wholly outside the levels adds nothing.
    persist_clear(&p);
    persist_add_xy(&p, far_right.data(), 2, 0, n, 0.1, true);
    check("a run right of the picture: no hits", sum(), 0.0, 0);
    // In seconds, a length of 2 s: a run at 1 s, then one at 3 s, weighs 255 times as much: the hits add up to
    // 4799 (1 + 255).
    pc.length = 2.0;
    check("length 2 s set (1 = yes)", persist_set(&p, &pc, 2), 1, 0);
    persist_add_xy(&p, fr.data(), 2, 0, n, 1.0, true);
    persist_add_xy(&p, fr.data(), 2, 10 * n, n, 3.0, true);
    check("2 s later a run weighs 255 times as much (all hits over 4799 x 256)", sum() / (4799.0 * 256.0), 1.0, 1e-12);
    check("the fade 2 s after the latest run, 1/255", persist_fade(&p, 5.0) * 255.0, 1.0, 1e-12);
    // The frames the picture holds (persist_xy_held, plan Eq. 291): with a length of 2 s at the stream's 48 000 frames
    // a second, those numbered within the last 96 000 before the latest frame counted, the frames lost at a break left
    // out; pieces of 480 frames, 3 s of them unless the case says otherwise.
    pc.rate = kFs;
    check("frames held: length 2 s at 48 kHz set (1 = yes)", persist_set(&p, &pc, 2), 1, 0);
    const auto feed = [&](uint32_t pieces, uint32_t lost) {  // pieces 0 .. pieces - 1, all but the piece `lost`
        for (uint32_t k = 0; k < pieces; ++k)
            if (k != lost) persist_add_xy(&p, fr.data(), 2, 480ull * k, 480, 480.0 * (k + 1) / kFs, true);
    };
    const auto held = [&]() { return static_cast<double>(persist_xy_held(&p)); };
    feed(300, 300);
    check("frames held: 3 s of input, those of the last 2 s (frames)", held(), 96000, 0);
    check("  and the frames counted, all 3 s (frames)", static_cast<double>(p.records), 144000, 0);
    persist_clear(&p);
    feed(300, 250);
    check("frames held: a piece lost 0.49 s before the end, within the 2 s: left out (frames)", held(), 95520, 0);
    persist_clear(&p);
    feed(300, 50);
    check("frames held: a piece lost 2.49 s before the end, before the 2 s: all 96 000 (frames)", held(), 96000, 0);
    persist_clear(&p);
    feed(100, 100);
    check("frames held: 1 s of input, shorter than the length: all of it (frames)", held(), 48000, 0);
    persist_clear(&p);
    for (uint32_t k = 0; k < 300; k += 2)  // every other piece lost: 100 spans of 480 within the last 2 s
        persist_add_xy(&p, fr.data(), 2, 480ull * k, 480, 480.0 * (k + 1) / kFs, true);
    check("frames held: every other piece lost, 100 spans within the 2 s (frames)", held(), 48000, 0);
    persist_clear(&p);
    feed(300, 300);
    persist_add_xy(&p, fr.data(), 2, 0, 480, 3.01, true);  // the frame numbers start again
    check("frames held: frame numbers that start again are counted from there (frames)", held(), 480, 0);
    pc.length = 0.0;
    check("frames held: infinite length set (1 = yes)", persist_set(&p, &pc, 2), 1, 0);
    feed(300, 300);
    check("frames held: an infinite length holds every frame since the clear (frames)", held(), 144000, 0);
    persist_clear(&p);
    check("frames held: none after a clear (frames)", held(), 0, 0);
    // Refused: a channel the stream does not have, an empty range on either axis.
    PersistConfig bad = pc;
    bad.y_channel = 2;
    check("refused: channel 3 of a stream of 2 (1 = refused)", persist_set(&p, &bad, 2) ? 0 : 1, 1, 0);
    bad = pc;
    bad.x_min = bad.x_max;
    check("refused: an empty range along x (1 = refused)", persist_set(&p, &bad, 2) ? 0 : 1, 1, 0);
    bad = pc;
    bad.y_max[0] = -2.0f;
    check("refused: a range along y the wrong way round (1 = refused)", persist_set(&p, &bad, 2) ? 0 : 1, 1, 0);
    persist_free(&p);
}

// The traces the scope's picture holds (persist_held, plan Section 81): one channel, traces of 48 frames whose
// trigger times are 0.15 s apart unless the case says otherwise, so that no trigger time falls on the edge of the
// length.
static void check_persist_held() {
    std::printf("scope persistence: the traces the picture holds\n");
    Persist p;
    std::memset(&p, 0, sizeof(p));
    PersistConfig pc;
    std::memset(&pc, 0, sizeof(pc));
    pc.width = 64;
    pc.height = 32;
    pc.flags = PERSIST_ON;
    pc.length = 8.0;
    for (uint32_t c = 0; c < kPersistMaxChannels; ++c) {
        pc.y_min[c] = -1.0f;
        pc.y_max[c] = 1.0f;
    }
    std::vector<float> fr(48, 0.0f);
    const auto add = [&](uint64_t k, uint64_t step) {  // trace k, triggered at frame k * step + 24
        return persist_add(&p, fr.data(), 1, k * step, 48, static_cast<double>(k * step + 24), 24, 48, kFs);
    };
    const auto held = [&](double now) { return static_cast<double>(persist_held(&p, now)); };
    const uint64_t step = 7200;  // 0.15 s at 48 kHz
    check("held: length 8 traces set (1 = yes)", persist_set(&p, &pc, 1), 1, 0);
    check("held: none before the first trace (traces)", held(0.0), 0, 0);
    for (uint64_t k = 0; k < 5; ++k) add(k, step);
    check("held: 5 traces of a length of 8, all of them (traces)", held(1.0), 5, 0);
    for (uint64_t k = 5; k < 20; ++k) add(k, step);
    check("held: 20 traces of a length of 8, the last 8 (traces)", held(3.0), 8, 0);
    check("  while the traces counted are all 20 (traces)", static_cast<double>(p.records), 20, 0);
    persist_clear(&p);
    check("held: none after a clear (traces)", held(3.0), 0, 0);
    pc.flags = PERSIST_ON | PERSIST_SECONDS;
    pc.length = 2.0;
    check("held: length 2 s set (1 = yes)", persist_set(&p, &pc, 1), 1, 0);
    for (uint64_t k = 0; k < 7; ++k) add(k, step);
    check("held: 7 traces in 0.9 s, shorter than 2 s: all of them (traces)", held(0.9005), 7, 0);
    for (uint64_t k = 7; k < 20; ++k) add(k, step);
    // the latest trigger at 19 x 0.15 + 0.0005 = 2.8505 s: those after 0.8505 s are k = 6 .. 19
    check("held: 20 traces in 2.85 s, those of the last 2 s, 14 (traces)", held(2.8505), 14, 0);
    check("held: 1.5 s after the latest trace, those of the last 2 s, 4 (traces)", held(4.3505), 4, 0);
    check("held: 3 s after the latest trace, none (traces)", held(5.8505), 0, 0);
    check("held: a time before the latest trace counts from the latest trace (traces)", held(1.0), 14, 0);
    // More traces within the length than the ring holds: traces of 2 frames every 4 frames (12 000 a second) for 3 s,
    // 36 000 traces; those triggered after the latest minus 2 s are the last 24 000, estimated within one.
    persist_clear(&p);
    std::vector<float> two(2, 0.0f);
    for (uint64_t k = 0; k < 36000; ++k)
        persist_add(&p, two.data(), 1, 4 * k, 2, static_cast<double>(4 * k + 1), 1, 2, kFs);
    check("held: 36 000 traces in 3 s, more within 2 s than the ring's 16 384: 24 000 (traces)",
          held(static_cast<double>(4 * 35999 + 1) / kFs), 24000, 1);
    pc.length = 0.0;
    check("held: infinite length set (1 = yes)", persist_set(&p, &pc, 1), 1, 0);
    for (uint64_t k = 0; k < 20; ++k) add(k, step);
    check("held: an infinite length holds every trace since the clear (traces)", held(3.0), 20, 0);
    persist_free(&p);
}

static void check_persistence() {
    std::printf("scope persistence: every trace, and the picture of them\n");
    // With every trace (the persistence on), every trigger in a piece becomes a trace, however many there are: 1 s of a
    // 1 kHz sine fed as one piece has its rising zero crossings at 48 m frames, m = 1 .. 999; with a span of 24 frames
    // (half a period) no two traces overlap, so all 999 are taken, although the detector reports 64 triggers per scan.
    // With one trigger at a time the first is taken and the others in the piece are passed over.
    const uint32_t n = kFs;
    std::vector<float> sine(n);
    for (uint32_t i = 0; i < n; ++i) sine[i] = static_cast<float>(0.5 * std::sin(2.0 * kPiD * 1000.0 * i / kFs));
    ScopeConfig sc;
    std::memset(&sc, 0, sizeof(sc));
    sc.trigger.type = TRIG_EDGE;
    sc.trigger.slope = SLOPE_RISING;
    sc.trigger.level = 0.0;
    sc.mode = TRIG_NORMAL;
    sc.span = 24;
    sc.pre_frames = 12;
    sc.auto_timeout = 4800;
    ScopeState s;
    scope_init(&s, &sc);
    double worst = 0.0;
    check("one trigger at a time: one trace from one piece of 1 s", traces_in_one_piece(&s, sine.data(), n, &worst), 1,
          0);
    scope_init(&s, &sc);
    scope_every_trace(&s, true);
    check("one piece of 1 s with 999 rising edges: every edge gives a trace", traces_in_one_piece(&s, sine.data(), n, &worst),
          999, 0);
    check("each trace's trigger at its crossing (largest distance from 48 m, frames)", worst, 0.0, 1e-3);
    // The generator trigger likewise: a 1 kHz tone from index 0 with Delta = 0.25 frames triggers at 48 m + 0.25; the
    // trigger at 0.25 has too few frames before it, so m = 1 .. 999 give traces.
    sc.trigger.type = TRIG_GENERATOR;
    sc.trigger.ref_index0 = 0;
    sc.trigger.ref_phase0 = 0;
    sc.trigger.ref_step = nco_step(1000.0, kFs);
    sc.trigger.ref_delta = 0.25;
    scope_init(&s, &sc);
    scope_every_trace(&s, true);
    check("generator trigger, one piece of 1 s: every trigger gives a trace",
          traces_in_one_piece(&s, nullptr, n, &worst), 999, 0);
    check("generator trigger: at 48 m + 0.25 (largest distance from 48 m, frames)", worst, 0.25, 1e-6);

    // The picture: 64 columns by 32 rows over levels -1 .. 1 FS (16 rows per FS: a level v lies on row (1 - v) 16), a
    // span of 640 frames with the trigger 320 frames in. A trace's first frame lies 0.3 frames after the left edge, so
    // sample j lies at column 0.03 + 0.1 j: no sample and no midpoint between two samples falls on a column border.
    PersistConfig pc;
    std::memset(&pc, 0, sizeof(pc));
    pc.width = 64;
    pc.height = 32;
    pc.flags = PERSIST_ON;
    pc.length = 8.0;
    for (uint32_t c = 0; c < kPersistMaxChannels; ++c) {
        pc.y_min[c] = -1.0f;
        pc.y_max[c] = 1.0f;
    }
    const uint64_t span = 640, pre = 320;
    std::vector<float> tr(span);
    uint64_t first = 1000;
    auto add = [&](Persist* p, double t_offset = 0.0) {
        const bool ok = persist_add(p, tr.data(), 1, first, span, static_cast<double>(first + pre) - 0.3 + t_offset, pre,
                                    span, kFs);
        first += span;
        return ok;
    };
    auto flat = [&](float v) { std::fill(tr.begin(), tr.end(), v); };
    Persist p;
    std::memset(&p, 0, sizeof(p));
    PersistConfig bad = pc;
    bad.width = 66;
    check("persistence refuses a width that is not a multiple of 4", persist_set(&p, &bad, 1), 0, 0);
    bad = pc;
    bad.y_min[0] = 1.0f;
    check("persistence refuses an empty level range", persist_set(&p, &bad, 1), 0, 0);

    // Fading in records (length 8): record 0 on row 8 (0.5 FS), records 1 .. 7 on row 16, record 8 on row 24 (-0.5 FS).
    // A hit 8 records old counts exp(-8 ln(255) / 8) = 1/255 of a fresh one.
    check("persistence set: 64 x 32, length 8 records", persist_set(&p, &pc, 1), 1, 0);
    flat(0.5f);
    add(&p);
    flat(0.0f);
    for (int k = 1; k <= 7; ++k) add(&p);
    flat(-0.5f);
    add(&p);
    check("records: a hit 8 records old over a fresh hit (length 8)", hits_at(&p, 0, 8, 10) / hits_at(&p, 0, 24, 10),
          1.0 / 255.0, 1e-12);

    // A trace that overlaps the one counted before it is not counted.
    first -= span / 2;
    const uint64_t records = p.records;
    check("a trace overlapping the one before is skipped", add(&p) ? 1 : 0, 0, 0);
    check("the skipped trace is counted as skipped", static_cast<double>(p.skipped), 1, 0);
    check("the skipped trace is not counted as a record", static_cast<double>(p.records - records), 0, 0);
    first += span;

    // Fading in seconds (length 0.5 s): a trace, then another 0.5 s (24000 frames) later: the first counts 1/255; the
    // whole picture fades by exp(-ln(255) dt / 0.5 s) after the latest trace, so that its brightest pixel, 255 at once,
    // reads 255 sqrt(1/255) = 16 after another 0.5 s.
    pc.flags = PERSIST_ON | PERSIST_SECONDS;
    pc.length = 0.5;
    check("persistence set: length 0.5 s", persist_set(&p, &pc, 1), 1, 0);
    flat(0.5f);
    add(&p);
    first += 24000 - span;
    flat(-0.5f);
    add(&p);
    check("seconds: a hit 0.5 s old over a fresh hit (length 0.5 s)", hits_at(&p, 0, 8, 10) / hits_at(&p, 0, 24, 10),
          1.0 / 255.0, 1e-9);
    const double t_last = p.last_u;
    check("seconds: no fade at the latest trace", persist_fade(&p, t_last), 1.0, 0.0);
    check("seconds: fade 0.5 s after the latest trace", persist_fade(&p, t_last + 0.5), 1.0 / 255.0, 1e-12);
    // The live processor publishes the bytes of fade 1 and the fade beside them; these faded bytes are what the page's
    // fade must show (interfaces.md, Section 24.5), checked against its rule below.
    std::vector<uint8_t> img(64 * 32);
    persist_encode(&p, 0, persist_fade(&p, t_last + 0.5), img.data());
    check("seconds: the brightest pixel 0.5 s after the latest trace (byte)", img[24 * 64 + 10], 16, 0);
    uint32_t pr_first = 99, pr_end = 99;
    persist_rows(&p, &pr_first, &pr_end);
    check("seconds: rows touched, the traces' rows 8 and 24 (first_row 1000 + end_row)", pr_first * 1000.0 + pr_end,
          8025.0, 0);

    // The page's fade (Section 24.5): it receives the bytes b of fade 1 and shows a pixel through the colour of index
    // round(b sqrt(F)), where the engine's faded byte is round(255 sqrt(F s)). b lies within half a step of 255 sqrt(s),
    // so before rounding the two lie within sqrt(F) / 2 <= 1/2 of each other and differ by one step at most. Every share
    // s = i / 2047 of a 64 x 32 picture, at five fades:
    {
        Persist q;
        std::memset(&q, 0, sizeof(q));
        PersistConfig qc = pc;
        qc.flags = PERSIST_ON;
        qc.length = 0.0;
        persist_set(&q, &qc, 1);
        for (uint32_t i = 0; i < 64 * 32; ++i) q.hits[i] = i / 2047.0;
        q.extent[0] = {1.0, 0, 32};
        q.records = 1;
        std::vector<uint8_t> b1(64 * 32), bf(64 * 32);
        persist_encode(&q, 0, 1.0, b1.data());
        uint32_t largest = 0, differ = 0, steps = 0;
        const double fades[] = {0.81, 0.5, 0.1, 1.0 / 255.0, 1e-5};
        for (double f : fades) {
            persist_encode(&q, 0, f, bf.data());
            const double g = std::sqrt(f);
            for (uint32_t i = 0; i < 64 * 32; ++i) {
                const uint32_t page = static_cast<uint32_t>(b1[i] * g + 0.5), e = bf[i];
                const uint32_t d = page > e ? page - e : e - page;
                largest = std::max(largest, d);
                differ += d ? 1u : 0u;
                steps += bf[i] != 0 ? 1u : 0u;
            }
        }
        std::printf("  (the page's fade against the engine's faded bytes: %u of %u pixels a step apart, at 5 fades)\n",
                    differ, 5u * 64u * 32u);
        check("page's fade: round(b sqrt(F)) against the engine's round(255 sqrt(F s)), largest difference (steps)", largest,
              0, 1);
        check("page's fade: the faded pictures are lit (lit bytes > 0, 1 = yes)", steps > 0 ? 1 : 0, 1, 0);
        persist_free(&q);
    }

    // Rescaling: with a length of 1 record a trace weighs 255 times the one before, and the buffer is rescaled every
    // 108 records or so. 200 records alternating between rows 8 and 24: row 24 holds the odd records, each 255 times
    // the even one before it, so its hits are 255 times row 8's, however often the buffer was rescaled.
    pc.flags = PERSIST_ON;
    pc.length = 1.0;
    check("persistence set: length 1 record", persist_set(&p, &pc, 1), 1, 0);
    for (int k = 0; k < 200; ++k) {
        flat(k % 2 == 0 ? 0.5f : -0.5f);
        add(&p);
    }
    std::printf("  (the weights' origin moved to record %.0f by rescaling)\n", p.u0);
    check("rescaled: the buffer was rescaled (weights' origin after record 100)", p.u0 > 100.0 ? 1 : 0, 1, 0);
    check("rescaled: the odd records over the even ones", hits_at(&p, 0, 24, 10) / hits_at(&p, 0, 8, 10), 255.0,
          255.0 * 1e-9);

    // Counting per record: a step from -0.9 FS (row 30.4) to +0.9 FS (row 1.6) between samples 324 and 325, both in
    // column 32. One trace hits every pixel at most once: 32 columns on row 30, 31 on row 1, and rows 1 .. 30 of column
    // 32, 93 pixels.
    pc.length = 0.0;  // infinite persistence: the hits are plain counts
    check("persistence set: infinite, per record", persist_set(&p, &pc, 1), 1, 0);
    for (uint64_t j = 0; j < span; ++j) tr[j] = j <= 324 ? -0.9f : 0.9f;
    add(&p);
    double top = 0.0, edge = 0.0;
    uint32_t lit = 0;
    for (uint32_t r = 0; r < 32; ++r)
        for (uint32_t x = 0; x < 64; ++x) {
            const double h = hits_at(&p, 0, r, x);
            top = std::max(top, h);
            if (h > 0.0) ++lit;
            if (x == 32) edge += h;
        }
    check("per record: no pixel counted twice in one trace (largest hits)", top, 1.0, 0.0);
    check("per record: pixels hit by the step (32 + 31 flat, 30 in the step's column)", lit, 93, 0);
    check("per record: the step's column filled from row 1 to row 30 (hits)", edge, 30.0, 0.0);
    persist_encode(&p, 0, 1.0, img.data());
    uint32_t full = 0;
    for (uint8_t b : img) full += b == 255 ? 1u : 0u;
    check("per record: every pixel hit by the one trace reads 255", full, 93, 0);
    // Two traces on row 8 and one on row 24: row 24 holds half the hits of row 8 and reads 255 sqrt(1/2) = 180.
    persist_clear(&p);
    flat(0.5f);
    add(&p);
    add(&p);
    flat(-0.5f);
    add(&p);
    persist_encode(&p, 0, 1.0, img.data());
    check("share: a pixel with the most hits (byte)", img[8 * 64 + 10], 255, 0);
    check("share: a pixel with half the most hits, 255 sqrt(1/2) (byte)", img[24 * 64 + 10], 180, 0);

    // Counting per sample: every interval between two samples adds one, shared among the pixels its line crosses in
    // proportion to the time it spends in each. The step's trace has 639 intervals. A flat pixel holds the time the
    // trace spends in its column, one column of 0.1 column per interval: 10 intervals. The step's own interval crosses
    // 28.8 rows (30.4 to 1.6), so each row it crosses whole holds 1/28.8 of it, rows 2 .. 29 together 28/28.8 (the
    // levels are single precision, 0.9f = 0.899999976, so the step crosses 2 x 0.9f x 16 = 28.7999992 rows).
    pc.flags = PERSIST_ON | PERSIST_PER_SAMPLE;
    check("persistence set: infinite, per sample", persist_set(&p, &pc, 1), 1, 0);
    for (uint64_t j = 0; j < span; ++j) tr[j] = j <= 324 ? -0.9f : 0.9f;
    add(&p);
    double total = 0.0, steep = 0.0;
    for (uint32_t r = 0; r < 32; ++r)
        for (uint32_t x = 0; x < 64; ++x) {
            const double h = hits_at(&p, 0, r, x);
            total += h;
            if (x == 32 && r >= 2 && r <= 29) steep += h;
        }
    check("per sample: one per interval in all (639 intervals)", total, 639.0, 1e-9);
    check("per sample: a flat pixel holds the time of the 10 intervals in its column", hits_at(&p, 0, 30, 10), 10.0,
          1e-12);
    const double rows_crossed = 2.0 * static_cast<double>(0.9f) * 16.0;
    check("per sample: a row the step crosses whole holds 1/28.8 of its interval", hits_at(&p, 0, 15, 32),
          1.0 / rows_crossed, 1e-12);
    check("per sample: rows 2 .. 29 of the step's column hold 28/28.8 of it", steep, 28.0 / rows_crossed, 1e-12);
    // A line that leaves the levels counts only its time inside them: a step from 0 FS (row 16) to 100 FS (row -1584)
    // spends 16 of its 1600 rows, 0.01 of its time, in the picture; the 324 intervals before it lie on row 16 and the
    // 314 after it outside. In all 324.01.
    persist_clear(&p);
    for (uint64_t j = 0; j < span; ++j) tr[j] = j <= 324 ? 0.0f : 100.0f;
    add(&p);
    total = 0.0;
    for (uint32_t r = 0; r < 32; ++r)
        for (uint32_t x = 0; x < 64; ++x) total += hits_at(&p, 0, r, x);
    check("per sample: a line leaving the levels counts its time inside them (324 + 0.01)", total, 324.01, 1e-9);
    persist_free(&p);
    check_persist_publishing();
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

    // The image of a 23,998 Hz tone in a 48 kHz stream lies 4 Hz from DC after mixing.
    const uint32_t near_frames = kFs / 20;
    const uint64_t near_step = nco_step(kFs / 2.0 - 2.0, kFs);
    for (uint32_t i = 0; i < near_frames; ++i) {
        const double phi = nco_radians(i * near_step);
        xs[i] = static_cast<float>(0.5 * std::sin(phi));
        ys[i] = static_cast<float>(0.5 * std::cos(phi));
    }
    SteppedPair pair{};
    check("stepped sine near Nyquist: pair usable",
          fra_stepped_pair(xs.data(), ys.data(), 1, near_frames, near_step, &pair), 1, 0);
    const std::complex<double> quadrature(0.0, 1.0);
    check("stepped sine near Nyquist: H1 agrees with +90 degrees", std::abs(pair.h1 - quadrature), 0, 1e-5);
    check("stepped sine near Nyquist: H2 agrees with +90 degrees", std::abs(pair.h2 - quadrature), 0, 1e-5);
    check("stepped sine near Nyquist: coherence", pair.coherence, 1, 1e-10);
    SteppedPoint single{};
    check("stepped sine near Nyquist: single channel usable",
          fra_stepped_point(nullptr, 0, ys.data(), 1, 0, near_frames, 0, 0, near_step, 0.5, 0, near_frames, 1, &single),
          1, 0);
    check("stepped sine near Nyquist: single channel agrees with +90 degrees",
          std::abs(std::complex<double>(single.h_re, single.h_im) - quadrature), 0, 1e-5);
    check("stepped sine at Nyquist: paired quadratures unresolved",
          fra_stepped_pair(ys.data(), ys.data(), 1, near_frames, uint64_t{1} << 63, &pair), 0, 0);
}

// ---- the engine's harmonic demodulator (harmonics.h; interfaces.md, Section 26) ------------------------------------

static uint64_t g_noise_state = 0x9E3779B97F4A7C15ull;
static double noise_uniform() {  // xorshift64*, (0, 1)
    g_noise_state ^= g_noise_state >> 12;
    g_noise_state ^= g_noise_state << 25;
    g_noise_state ^= g_noise_state >> 27;
    return (static_cast<double>((g_noise_state * 2685821657736338717ull) >> 11) + 0.5) * (1.0 / 9007199254740992.0);
}
static double noise_gaussian() {  // Box-Muller
    return std::sqrt(-2.0 * std::log(noise_uniform())) * std::cos(2.0 * kPiD * noise_uniform());
}
static double ref_radians(const DemodRef& r, uint64_t n) {
    return nco_radians(r.phase0 + (n - r.index0) * r.step) + r.extra_rad;
}
static double wrap_pi(double x) { return std::remainder(x, 2.0 * kPiD); }

// The fit's Gram matrix formed from its 4K + 1 weighted sums of cos(j phi) and sin(j phi) (framework_plan.md, Section
// 135; performance_review.md, C11): on samples in double precision, with no rounding of the input to float, both
// windows at a whole and at a fractional number of frames per period give the harmonics' amplitudes and phases and the
// constant to within 1e-12 FS, which a matrix formed wrongly from the sums could not.
static void check_harmonics_gram_sums() {
    std::printf("the harmonic fit's Gram matrix from its 4K + 1 sums, on double-precision samples\n");
    const uint64_t n = 24000, first = 1000000;
    const double a[10] = {0.5, 1e-3, 3e-4, 0.0, 1e-4, 0.0, 5e-5, 0.0, 2e-5, 1e-5};
    double th[10];
    for (int k = 0; k < 10; ++k) th[k] = wrap_pi(0.7 * (k + 1) - 1.0);
    const double dc = 2e-3;
    for (double f : {1000.0, 1007.07})
        for (HarmonicsWindow w : {HARM_PERIODS, HARM_HANN}) {
            const DemodRef ref = {first - 1234, 0x0123456789ABCDEFull, nco_step(f, kFs), 0.0};
            uint32_t K = 0;
            uint64_t frames = 0, periods = 0;
            harmonics_plan(ref.step, n, 0, w, &K, &frames, &periods);
            HarmonicsFit fit;
            harmonics_fit_start(&fit, K);
            double s[kHarmonicsBasis] = {}, b[kHarmonicsBasis];
            for (uint64_t i = 0; i < frames; ++i) {
                const double phi = ref_radians(ref, first + i);
                double v = dc;
                for (int k = 0; k < 10; ++k) v += a[k] * std::sin((k + 1) * phi + th[k]);
                const double wt = harmonics_weight(w, i, frames);
                harmonics_basis(&ref, K, first + i, b);
                harmonics_fit_frame(&fit, b, wt);
                harmonics_project(fit.basis, b, wt * v, s);
            }
            char name[200];
            std::snprintf(name, sizeof name, "%.2f Hz, %s: factorised (1 = yes)", f,
                          w == HARM_HANN ? "Hann" : "whole periods");
            const bool ok = harmonics_fit_factor(&fit);
            check(name, ok, 1, 0);
            if (!ok) continue;
            HarmonicsResult r;
            harmonics_fit_result(&fit, s, &r);
            double worst = std::fabs(r.dc - dc);
            for (int k = 0; k < 10; ++k) {
                worst = std::fmax(worst, std::fabs(r.amplitude[k] - a[k]));
                if (a[k] > 0.0) worst = std::fmax(worst, a[k] * std::fabs(wrap_pi(r.phase[k] - th[k])));
            }
            std::snprintf(name, sizeof name, "  the largest error of a_k, a_k theta_k and the constant (FS)");
            check(name, worst, 0.0, 1e-12);
        }
}

static void check_harmonics() {
    std::printf("the harmonic demodulator on a block with known harmonics, both windows, with and without a whole number "
                "of frames per period\n");
    // Harmonics 1 to 10 of known amplitudes and phases (4, 6 and 8 absent) and a constant, on 0.5 s at 48 kHz, read
    // against a reference whose phase origin lies 1234 frames before the range.
    const uint64_t n = 24000, first = 1000000;
    const double a[10] = {0.5, 1e-3, 3e-4, 0.0, 1e-4, 0.0, 5e-5, 0.0, 2e-5, 1e-5};
    double th[10];
    for (int k = 0; k < 10; ++k) th[k] = wrap_pi(0.7 * (k + 1) - 1.0);
    const double dc = 2e-3;
    double ss = 0.0;
    for (int k = 1; k < 10; ++k) ss += a[k] * a[k];
    const double thd_true = std::sqrt(ss) / a[0];
    // 1000 Hz: 48 frames per period, 500 periods in the range. 1007.07 Hz: 47.66 frames per period, 503 whole periods
    // span 23974.5003 frames, so the window's frame count rounds by half a frame, the most it can.
    for (double f : {1000.0, 1007.07}) {
        const DemodRef ref = {first - 1234, 0x0123456789ABCDEFull, nco_step(f, kFs), 0.0};
        std::vector<float> x(n);
        double peak = 0.0;
        for (uint64_t i = 0; i < n; ++i) {
            const double phi = ref_radians(ref, first + i);
            double v = dc;
            for (int k = 0; k < 10; ++k) v += a[k] * std::sin((k + 1) * phi + th[k]);
            x[i] = static_cast<float>(v);
            peak = std::fmax(peak, std::fabs(v));
        }
        // The input is float32: each sample is rounded by at most 2^-24 of the peak, and a fitted coefficient (a weighted
        // mean of 2 x b with |b| <= 1, nearly orthogonal basis) moves by at most about twice that per quadrature.
        const double tol = 4.0 * peak / 16777216.0;
        for (HarmonicsWindow w : {HARM_PERIODS, HARM_HANN}) {
            char label[160], name[256];
            std::snprintf(label, sizeof label, "%.2f Hz (%.4f frames per period), %s", f, kFs / f,
                          w == HARM_HANN ? "Hann" : "whole periods");
            HarmonicsResult r;
            const char* why = harmonics_measure(x.data(), 1, 1u, first, n, &ref, 0, w, &r);
            std::snprintf(name, sizeof name, "%s: read (1 = yes)", label);
            check(name, why == nullptr, 1, 0);
            if (why) continue;
            // Whole periods: 500 periods of 48 frames; 503 periods of 47.66 frames, 23974.5003 rounded to 23975.
            const uint64_t periods = w == HARM_HANN ? 0 : (f == 1000.0 ? 500 : 503);
            const uint64_t frames = w == HARM_HANN ? n : (f == 1000.0 ? 24000 : 23975);
            std::snprintf(name, sizeof name, "%s: frames used", label);
            check(name, static_cast<double>(r.frames), static_cast<double>(frames), 0);
            std::snprintf(name, sizeof name, "%s: periods used", label);
            check(name, static_cast<double>(r.periods), static_cast<double>(periods), 0);
            std::snprintf(name, sizeof name, "%s: harmonics read (all 10 lie below 0.49 fs)", label);
            check(name, r.harmonics, 10, 0);
            double worst_a = 0.0, worst_p = 0.0;
            for (int k = 0; k < 10; ++k) {
                worst_a = std::fmax(worst_a, std::fabs(r.amplitude[k] - a[k]));
                if (a[k] > 0.0) worst_p = std::fmax(worst_p, a[k] * std::fabs(wrap_pi(r.phase[k] - th[k])));
            }
            std::snprintf(name, sizeof name, "%s: largest |a_k error| over k = 1 to 10 (FS; tolerance 4 x 2^-24 x peak)",
                          label);
            check(name, worst_a, 0.0, tol);
            std::snprintf(name, sizeof name, "%s: largest a_k |theta_k error| over the harmonics present (FS)", label);
            check(name, worst_p, 0.0, tol);
            std::snprintf(name, sizeof name, "%s: THD (ratio; tolerance 4 x the amplitudes' over a_1)", label);
            check(name, r.thd, thd_true, 4.0 * tol / a[0]);
            std::snprintf(name, sizeof name, "%s: the constant (FS)", label);
            check(name, r.dc, dc, tol);
            if (w != HARM_PERIODS) continue;
            // The plain mean of 2 x exp(-i k phi) over the same frames: what the fit reduces to when fs / f is whole.
            std::complex<double> s2(0.0, 0.0), s4(0.0, 0.0);
            for (uint64_t i = 0; i < r.frames; ++i) {
                const double phi = ref_radians(ref, first + i);
                s2 += static_cast<double>(x[i]) * std::polar(1.0, -2.0 * phi);
                s4 += static_cast<double>(x[i]) * std::polar(1.0, -4.0 * phi);
            }
            const double plain2 = 2.0 * std::abs(s2) / static_cast<double>(r.frames);
            const double plain4 = 2.0 * std::abs(s4) / static_cast<double>(r.frames);
            if (f == 1000.0) {
                check("1000.00 Hz, whole periods: the fit equals the plain mean (2nd harmonic, FS)", r.amplitude[1],
                      plain2, 1e-12);
            } else {
                // The frame count rounds by up to half a frame: the leakage of the fundamental onto a harmonic stays
                // below a_1 / (2 frames), the contract's bound; the fit removes it altogether.
                check("1007.07 Hz, whole periods: the absent 4th harmonic, against a_1 / (2 frames) (FS)",
                      r.amplitude[3], 0.0, a[0] / (2.0 * static_cast<double>(r.frames)));
                std::printf("  (a plain mean over the same %llu frames reads the absent 4th harmonic at %.3g FS and the "
                            "2nd at an error of %.3g FS; a_1 / (2 frames) = %.3g FS)\n",
                            static_cast<unsigned long long>(r.frames), plain4, std::fabs(plain2 - a[1]),
                            a[0] / (2.0 * static_cast<double>(r.frames)));
            }
        }
    }

    // Refusals of the plan.
    const DemodRef r1k = {0, 0, nco_step(1000.0, kFs), 0.0};
    std::vector<float> z(96, 0.0f);
    HarmonicsResult rr;
    check("95 frames at 1 kHz (1.98 periods): refused",
          harmonics_measure(z.data(), 1, 1u, 0, 95, &r1k, 0, HARM_PERIODS, &rr) != nullptr, 1, 0);
    check("96 frames at 1 kHz (2 periods): read",
          harmonics_measure(z.data(), 1, 1u, 0, 96, &r1k, 0, HARM_PERIODS, &rr) == nullptr, 1, 0);
    const DemodRef high = {0, 0, nco_step(0.49 * kFs, kFs), 0.0};
    std::vector<float> zz(4800, 0.0f);
    check("f at 0.49 fs: refused", harmonics_measure(zz.data(), 1, 1u, 0, 4800, &high, 0, HARM_HANN, &rr) != nullptr, 1,
          0);
    const DemodRef k3 = {0, 0, nco_step(7000.0, kFs), 0.0};
    harmonics_measure(zz.data(), 1, 1u, 0, 4800, &k3, 0, HARM_HANN, &rr);
    check("7 kHz: harmonics below 0.49 fs (3 x 7 kHz < 23.52 kHz < 4 x 7 kHz)", rr.harmonics, 3, 0);
    check("7 kHz, K = 2 asked for: harmonics read",
          harmonics_measure(zz.data(), 1, 1u, 0, 4800, &k3, 2, HARM_HANN, &rr) == nullptr ? rr.harmonics : 0, 2, 0);

    std::printf("its noise floor on white noise against plan Eq. (113): 200 blocks of 0.5 s at 48 kHz, a tone of 0.1 FS "
                "and noise of 1e-4 FS rms, harmonics 2 to 10 (absent)\n");
    // Without a harmonic, each reading a_k^2 is the noise in the reading's bandwidth B: E[a_k^2] = 4 sigma^2 B / N for N
    // frames used (a sine of peak a has power a^2 / 2 in one bin of fs / N, white noise of variance sigma^2 has
    // 2 sigma^2 / N there). B is 1 bin for whole periods and 1.5 for Hann (plan, Eq. 113). Each a_k^2 is the sum of two
    // squared Gaussian quadratures, so its standard deviation equals its mean, and the mean of M = 200 x 9 readings
    // lies within 4 / sqrt(M) of the expectation unless a 4-sigma event occurs.
    const uint32_t blocks = 200;
    const double sigma = 1e-4, tone = 0.1;
    struct Case {
        double f;
        HarmonicsWindow w;
        double bins;
    };
    const Case cases[] = {{1000.0, HARM_PERIODS, 1.0}, {1000.0, HARM_HANN, 1.5}, {1007.07, HARM_PERIODS, 1.0}};
    for (const Case& c : cases) {
        const DemodRef ref = {0, 0, nco_step(c.f, kFs), 0.0};
        std::vector<float> x(n);
        double sum = 0.0;
        uint64_t used = 0;
        uint32_t count = 0;
        for (uint32_t b = 0; b < blocks; ++b) {
            for (uint64_t i = 0; i < n; ++i)
                x[i] = static_cast<float>(tone * std::sin(ref_radians(ref, i)) + sigma * noise_gaussian());
            HarmonicsResult r;
            if (harmonics_measure(x.data(), 1, 1u, 0, n, &ref, 0, c.w, &r)) continue;
            used = r.frames;
            for (int k = 1; k < 10; ++k, ++count) sum += r.amplitude[k] * r.amplitude[k];
        }
        const double mean = sum / count, expect = 4.0 * sigma * sigma * c.bins / static_cast<double>(used);
        char name[256];
        std::snprintf(name, sizeof name,
                      "%.2f Hz, %s: mean a_k^2 over 4 sigma^2 B / N, B = %.1f bin (%u readings, spread allowed "
                      "4 / sqrt(%u))", c.f, c.w == HARM_HANN ? "Hann" : "whole periods", c.bins, count, count);
        check(name, mean / expect, 1.0, 4.0 / std::sqrt(static_cast<double>(count)));
        std::printf("  (floor %.2f dBc measured, %.2f dBc expected)\n", 10.0 * std::log10(mean / (tone * tone)),
                    10.0 * std::log10(expect / (tone * tone)));
    }

    std::printf("the stepped sine's distortion rows against the shared demodulator\n");
    // A square-like wave: odd harmonics 1/k to the 9th and a 2nd of 0.01, 0.2 s at 1 kHz, as fra_run reads a step.
    const uint64_t m = 9600, sstep = nco_step(1000.0, kFs);
    std::vector<float> y(m);
    for (uint64_t i = 0; i < m; ++i) {
        const double phi = nco_radians(i * sstep);
        double v = 0.01 * std::sin(2.0 * phi);
        for (int k = 1; k <= 9; k += 2) v += 0.4 / k * std::sin(k * phi);
        y[i] = static_cast<float>(v);
    }
    SteppedPoint sp;
    fra_stepped_point(nullptr, 0, y.data(), 1, 0, m, 0, 0, sstep, 0.5, 0, m, kHarmonicsMax, &sp);
    const DemodRef sref = {0, 0, sstep, 0.0};
    HarmonicsResult hr;
    harmonics_measure(y.data(), 1, 1u, 0, m, &sref, 0, HARM_HANN, &hr);
    check("stepped sine at 1 kHz: harmonics read", sp.harmonics, 10, 0);
    check("row 6, THD (dBc), against the shared function's", 20.0 * std::log10(sp.thd), 20.0 * std::log10(hr.thd),
          1e-12);
    for (uint32_t k = 2; k <= 4; ++k) {
        char name[128];
        std::snprintf(name, sizeof name, "row %u, harmonic %u (dBc), against the shared function's", 5 + k, k);
        check(name, 20.0 * std::log10(sp.harmonic[k - 2]), 20.0 * std::log10(hr.amplitude[k - 1] / hr.amplitude[0]),
              1e-12);
    }
    double s9 = 0.01 * 0.01, s5 = 0.01 * 0.01;
    for (int k = 3; k <= 9; k += 2) {
        s9 += (0.4 / k) * (0.4 / k);
        if (k <= 5) s5 += (0.4 / k) * (0.4 / k);
    }
    check("stepped sine: THD counts harmonics 2 to 10 (the 7th and 9th included)", sp.thd, std::sqrt(s9) / 0.4, 1e-5);
    std::printf("  (THD %.3f dB to the 10th harmonic, %.3f dB if it stopped at the 5th as before)\n",
                20.0 * std::log10(std::sqrt(s9) / 0.4), 20.0 * std::log10(std::sqrt(s5) / 0.4));
    fra_stepped_point(nullptr, 0, y.data(), 1, 0, m, 0, 0, nco_step(10000.0, kFs), 0.5, 0, m, kHarmonicsMax, &sp);
    check("stepped sine at 10 kHz: harmonics read (2 x 10 kHz < 0.49 fs < 3 x 10 kHz)", sp.harmonics, 2, 0);
    fra_stepped_point(nullptr, 0, y.data(), 1, 0, m, 0, 0, nco_step(12000.0, kFs), 0.5, 0, m, kHarmonicsMax, &sp);
    check("stepped sine at 12 kHz: no harmonic below 0.49 fs, THD 0", sp.harmonics + sp.thd, 1, 0);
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

// The harmonic playback's sum by four interleaved chains (framework_plan.md, Section 133.4): the portable copy and the
// copy in use (AVX2 and FMA where the processor has them) against a long double sum of the same harmonics, for one to
// 2047 harmonics, with and without fade weights, relative to the sum of |C_k|; and the harmonics' budget across the
// sources: two 30 Hz harmonic tables at 192 kHz share 2047 a frame, one plays its 2047, and at 48 kHz two play in full.
static void check_harmonic_sum_and_budget() {
    std::printf("harmonic playback: four chains, the AVX2 and FMA copy, the budget (plan Section 133.4)\n");
    std::printf("  the copy in use: %s\n", harmonic_sum_uses_avx2() ? "AVX2 and FMA" : "the portable code");
    uint64_t seed = 12345;
    auto next = [&]() {  // a uniform value in [-1, 1)
        seed = seed * 6364136223846793005ULL + 1442695040888963407ULL;
        return static_cast<double>(seed >> 11) / 4503599627370496.0 - 1.0;
    };
    std::vector<double> c(2 * kMaxCycleHarmonics), w(kMaxCycleHarmonics);
    for (double& x : c) x = next();
    for (double& x : w) x = 0.5 + 0.5 * next();
    double worst_generic = 0.0, worst_used = 0.0, worst_apart = 0.0;
    for (uint32_t K : {1u, 2u, 3u, 4u, 5u, 7u, 64u, 863u, 864u, 2047u}) {
        double l1 = 0.0;
        for (uint32_t k = 0; k < K; ++k) l1 += std::hypot(c[2 * k], c[2 * k + 1]);
        for (uint32_t k0 : {UINT32_MAX, 1u, K > 6 ? K - 5 : 1u, K > 230 ? K - 229 : 1u}) {
            for (int p = 0; p < 7; ++p) {
                const long double phi = 2.0L * 3.141592653589793238462643383279502884L * (p + 0.37L) / 7.0L;
                const double zr = static_cast<double>(cosl(phi)), zi = static_cast<double>(sinl(phi));
                long double ref = 0.0L;
                for (uint32_t k = 1; k <= K; ++k) {
                    const long double v = k >= k0 ? w[k - k0] : 1.0L;
                    ref += v * (c[2 * (k - 1)] * cosl(k * phi) - c[2 * (k - 1) + 1] * sinl(k * phi));
                }
                const double a = harmonic_sum_generic(c.data(), K, k0, w.data(), zr, zi);
                const double b = harmonic_sum(c.data(), K, k0, w.data(), zr, zi);
                worst_generic = std::max(worst_generic, static_cast<double>(std::fabs(a - ref)) / l1);
                worst_used = std::max(worst_used, static_cast<double>(std::fabs(b - ref)) / l1);
                worst_apart = std::max(worst_apart, std::fabs(a - b) / l1);
            }
        }
    }
    check("the portable copy against long double, over sum |C| (below 1e-13)", worst_generic < 1e-13 ? 0 : 1, 0, 0);
    check("the copy in use against long double, over sum |C| (below 1e-13)", worst_used < 1e-13 ? 0 : 1, 0, 0);
    check("the two copies apart, over sum |C| (below 1e-13)", worst_apart < 1e-13 ? 0 : 1, 0, 0);
    std::printf("    largest differences: portable %.3g, in use %.3g, apart %.3g\n", worst_generic, worst_used,
                worst_apart);
    // the budget: a square's table at 30 Hz, 2047 harmonics below 0.45 fs at 192 kHz (0.45 x 192000 / 30 = 2880)
    std::vector<float> sq(4096);
    for (size_t i = 0; i < sq.size(); ++i) sq[i] = i < sq.size() / 2 ? 0.5f : -0.5f;
    std::vector<float> out(480 * 2);
    for (int n_src : {1, 2}) {
        Generator g;
        gen_init(&g, 1, 192000);
        for (int i = 0; i < n_src; ++i)
            gen_add_table(&g, 1, sq.data(), 4096, TABLE_HARMONIC, 30.0, 0.25, 0, UINT64_MAX, 0);
        gen_render(&g, 0, 480, out.data());
        char name[160];
        std::snprintf(name, sizeof(name), "%d source(s) at 30 Hz, 192 kHz: harmonics a frame (budget 2047)", n_src);
        check(name, g.harmonics_frame, n_src == 1 ? 2047 : 2046, 0);
        std::snprintf(name, sizeof(name), "  the first source's band lowered by the budget (1 = lowered)");
        check(name, g.src[0].budget_cut > 0.0 ? 1 : 0, n_src == 1 ? 0 : 1, 0);
        gen_free(&g);
    }
    {
        Generator g;
        gen_init(&g, 1, 48000);
        for (int i = 0; i < 2; ++i) gen_add_table(&g, 1, sq.data(), 4096, TABLE_HARMONIC, 30.0, 0.25, 0, UINT64_MAX, 0);
        gen_render(&g, 0, 480, out.data());
        check("2 sources at 30 Hz, 48 kHz: harmonics a frame, 720 each in full (budget 8188)", g.harmonics_frame, 1440,
              0);
        gen_free(&g);
    }
}

static void check_spectrum_requests() {
    std::printf("spectrum: cross-spectrum, holding, hop and equivalent count\n");
    check("hop for nfft 1024, overlap 0.5", welch_hop_from_overlap(1024, 0.5), 512, 0);
    check("hop for nfft 8192, overlap 0.875", welch_hop_from_overlap(8192, 0.875), 1024, 0);
    check("hop for nfft 1000, overlap 1/3", welch_hop_from_overlap(1000, 1.0 / 3.0), 667, 0);
    // The highest overlap taken, 31/32 (framework_plan.md, Section 132): taken at 31/32, refused above it, below 0 and
    // as NaN; at 31/32 the hop is nfft/32 at every length from 256 to 524 288 points.
    check("overlap 0.96875 taken (1 = taken)", welch_overlap_ok(0.96875) ? 1 : 0, 1, 0);
    check("overlap 0.97 refused (0 = refused)", welch_overlap_ok(0.97) ? 1 : 0, 0, 0);
    check("overlap 0.9999 refused (0 = refused)", welch_overlap_ok(0.9999) ? 1 : 0, 0, 0);
    check("overlap -0.1 refused (0 = refused)", welch_overlap_ok(-0.1) ? 1 : 0, 0, 0);
    check("overlap NaN refused (0 = refused)", welch_overlap_ok(std::numeric_limits<double>::quiet_NaN()) ? 1 : 0, 0, 0);
    {
        int differ = 0;
        for (uint32_t n = 256; n <= 524288; n *= 2)
            if (welch_hop_from_overlap(n, kWelchMaxOverlap) != n / 32) ++differ;
        check("at the highest overlap the hop is nfft/32, 256 to 524288 points (lengths that differ)", differ, 0, 0);
    }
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
        std::vector<float> x(256 * 128, 0.1f);
        welch_feed(&w, x.data(), 256 * 3, 0);
        check("exponential average, N = 4, after 3 segments: equivalent count", welch_equivalent_segments(&w), 3, 0);
        welch_feed(&w, x.data(), 256, 256 * 3);
        check("exponential average, N = 4, at the end of the arithmetic mean", welch_equivalent_segments(&w), 4, 0);
        welch_feed(&w, x.data(), 256, 256 * 4);
        // Four weights of 3/16 and one of 1/4.
        check("exponential average, N = 4, first EMA update", welch_equivalent_segments(&w), 64.0 / 13.0, 1e-12);
        welch_feed(&w, x.data(), 256 * 123, 256 * 5);
        check("exponential average, N = 4, approaches 2N - 1", welch_equivalent_segments(&w), 7, 1e-12);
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
        // the Erlang(4, 1) quantile at 0.99: scipy.stats.gamma.ppf(0.99, 4) = 10.045117514831617 time constants
        check("filter figures: settling to 99 % (s)", settle, 10.045117514831617 * 0.05, 1e-9);
        lockin_set_rate(&k, 100.0);
        check("output rate: 100 Hz asked, 100 Hz used", lockin_rate(&k), 100.0, 0.0);
        std::vector<LockinOutput> o = run_bank(&k, x, 1);
        const LockinOutput& last = o.back();
        check("generator reference: X = A cos(theta) / sqrt(2)", last.xy[0], A * std::cos(th) / std::sqrt(2.0), 2e-7);
        check("generator reference: Y = A sin(theta) / sqrt(2)", last.xy[1], A * std::sin(th) / std::sqrt(2.0), 2e-7);
        check("generator reference: settled after the settling time", lockin_settled(&k, 0), 1, 0);
        // the seven demodulators that are off: NaN in every frame (interfaces.md, Section 16.2)
        {
            size_t finite = 0;
            for (const LockinOutput& q : o)
                for (uint32_t c2 = 2; c2 < 2 * kMaxDemods; ++c2) finite += std::isfinite(q.xy[c2]) ? 1 : 0;
            check("demodulators 2 to 8 off: values that are not NaN in their columns", static_cast<double>(finite), 0.0, 0.0);
        }
        // Auto-phase: the mean phase of the newest 10 time constants of settled outputs becomes 0, and R stays; 3 s of
        // the tone hold them, so it applies at once.
        check("auto-phase: applied at once with 10 tau of settled outputs in hand (1 = applied)",
              lockin_autophase(&k, 0) == LOCKIN_AP_APPLIED ? 1 : 0, 1, 0);
        double off = 0.0;
        lockin_autophase_state(&k, 0, &off, nullptr);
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
    // A running demodulator while another, switched on, raises the bank's output rate and, switched off, lowers it
    // again (interfaces.md, Section 16.2): its filter goes on and only the means before each output start again with
    // the new D, so that its first K = 2 outputs after each change have no value (NaN; they read about 0 and about
    // half before means_whole). Demodulator 1 on a steady sine x = A sin(2 pi f n / fs), 4 poles, tau 50 ms, settled
    // at 100 Sa/s: after each change, the outputs without a value, and the largest departure of the others' R from
    // A / sqrt(2), relative to it.
    {
        const double f = 1000.0, A = 0.1, R0 = A / std::sqrt(2.0);
        const uint32_t n = 4 * kFs;
        std::vector<float> x(n);
        for (uint32_t i = 0; i < n; ++i) x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * i / fs));
        LockinBank k;
        lockin_init(&k, fs, 1);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = f;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        lockin_set_rate(&k, 100.0);
        std::vector<LockinOutput> out(kFs);
        const auto feed = [&](uint32_t from, uint32_t to) {
            std::vector<LockinOutput> got;
            for (uint32_t i = from; i < to; i += 480) {
                const uint32_t m = std::min<uint32_t>(480, to - i);
                const uint32_t c2 = lockin_feed(&k, x.data() + i, i, m, out.data(), static_cast<uint32_t>(out.size()));
                got.insert(got.end(), out.begin(), out.begin() + c2);
            }
            return got;
        };
        // and the outputs that depart by more than 1e-6, printed: how many, and the first ones with their R / R0;
        // none counts the outputs without a value, the first ones
        size_t none = 0;
        const auto departure = [&](const std::vector<LockinOutput>& o) {
            double e = 0.0;
            size_t bad = 0;
            none = 0;
            for (size_t i = 0; i < o.size(); ++i) {
                if (!std::isfinite(o[i].xy[0]) || !std::isfinite(o[i].xy[1])) {
                    if (none == i) ++none;  // counted only while they lead
                    else e = INFINITY;      // an output without a value later than the first: a failure
                    continue;
                }
                const double d = std::fabs(std::hypot(o[i].xy[0], o[i].xy[1]) - R0) / R0;
                e = std::fmax(e, d);
                if (d > 1e-6 && bad++ < 4)
                    std::printf("    output %zu after the change (capture index %llu): R / R0 = %.6f\n", i,
                                static_cast<unsigned long long>(o[i].index), std::hypot(o[i].xy[0], o[i].xy[1]) / R0);
            }
            std::printf("    outputs departing by more than 1e-6: %zu of %zu\n", bad, o.size());
            return e;
        };
        feed(0, 2 * kFs);  // its own settling, 0.5 s, well within the first 2 s
        DemodConfig c2 = demod_defaults();
        c2.ref = REF_OSCILLATOR;
        c2.freq = 3000.0;
        c2.tau = 0.001;
        lockin_set_demod(&k, 1, &c2, nullptr, nullptr);
        const double hi = lockin_rate(&k);
        check("demodulator 2 on with tau 1 ms: the output rate above 100 Sa/s (1 = yes)", hi > 100.0 ? 1.0 : 0.0, 1.0, 0.0);
        const std::vector<LockinOutput> up = feed(2 * kFs, 3 * kFs);
        lockin_demod_off(&k, 1);
        check("demodulator 2 off: the output rate back to 100 Sa/s", lockin_rate(&k), 100.0, 0.0);
        const std::vector<LockinOutput> down = feed(3 * kFs, 4 * kFs);
        std::printf("    output rate with demodulator 2 on: %g Sa/s; outputs %zu and %zu\n", hi, up.size(), down.size());
        check("rate raised: demodulator 1's largest departure of R from A / sqrt(2) (relative)", departure(up), 0.0, 1e-6);
        check("rate raised: demodulator 1's first outputs without a value (K = 2)", static_cast<double>(none), 2.0, 0.0);
        check("rate lowered: demodulator 1's largest departure of R from A / sqrt(2) (relative)", departure(down), 0.0, 1e-6);
        check("rate lowered: demodulator 1's first outputs without a value (K = 2)", static_cast<double>(none), 2.0, 0.0);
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
        // the PLL's columns of the lock-in stream (lockin.h, kLockinPllColumns; framework_plan.md, Section 92): the
        // frequency as two 32-bit parts whose sum is the PLL's own, its lock and its phase error at the last output;
        // PLL 2, off, NaN in all four
        {
            const float* q = o.back().xy + 2 * kMaxDemods;
            const double f_sum = static_cast<double>(q[0]) + static_cast<double>(q[1]);
            check("PLL columns: f_hi + f_lo against pll_frequency (Hz)", f_sum, pll_frequency(p), 1e-9);
            check("PLL columns: f_hi alone against pll_frequency, within a 32-bit step at 1 kHz (Hz)",
                  static_cast<double>(q[0]), pll_frequency(p), std::ldexp(1.0, 9 - 23));
            check("PLL columns: the lock (1 = locked)", q[2], 1.0, 0.0);
            check("PLL columns: the phase error rms against pll_phase_error_rms (rad)", q[3], pll_phase_error_rms(p),
                  1e-7 * pll_phase_error_rms(p) + 1e-12);
            size_t finite = 0;
            for (const LockinOutput& r : o)
                for (uint32_t c2 = 0; c2 < kLockinPllColumns; ++c2)
                    finite += std::isfinite(r.xy[2 * kMaxDemods + kLockinPllColumns + c2]) ? 1 : 0;
            check("PLL columns: PLL 2 off, values that are not NaN in its columns", static_cast<double>(finite), 0.0, 0.0);
            // before it tracks: no frequency, lock 0 (the first output comes before the zero crossings' 0.25 s)
            check("PLL columns: the first output, before tracking: f_hi NaN (1 = NaN)", std::isnan(o.front().xy[2 * kMaxDemods]) ? 1 : 0, 1, 0);
            check("PLL columns: the first output, before tracking: lock 0", o.front().xy[2 * kMaxDemods + 2], 0.0, 0.0);
        }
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
// The statistics take only settled outputs (impedance_plan.md, Section 9.4): a tone switched on at once into a demodulator
// just set (4 poles, tau 50 ms: settled after 10.045 tau = 0.502 s), at 100 outputs per second. Before the settled
// point no output is held; 0.8 s after the start about 30 are, and their mean is within 1 % of A / sqrt 2, where the
// mean of every output since the start would lie far below it.
static void check_lockin_stats_settled() {
    std::printf("lock-in: statistics from settled outputs only\n");
    const double fs = kFs, f = 1000.0, A = 0.2;
    LockinBank k;
    lockin_init(&k, fs, 1);
    DemodConfig c = demod_defaults();  // 4 poles, tau 50 ms, window 1 s
    c.ref = REF_OSCILLATOR;
    c.freq = f;
    lockin_set_demod(&k, 0, &c, nullptr, nullptr);
    lockin_set_rate(&k, 100.0);
    uint64_t next = 0;
    auto feed = [&](double seconds) {
        const uint64_t n = static_cast<uint64_t>(seconds * fs);
        std::vector<float> x(n);
        for (uint64_t i = 0; i < n; ++i)
            x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(next + i) / fs));
        std::vector<LockinOutput> o(n / k.D + 16);
        for (uint64_t i = 0; i < n; i += 480)
            lockin_feed(&k, x.data() + i, next + i, std::min<uint64_t>(480, n - i), o.data(), static_cast<uint32_t>(o.size()));
        next += n;
    };
    double mx, my;
    feed(0.4);
    check("0.4 s after the start, before the settled point: settled (0 = no)", lockin_settled(&k, 0), 0, 0);
    check("0.4 s after the start: no output held in the statistics", k.d[0].hcount, 0, 0);
    feed(0.4);
    lockin_stats(&k, 0, &mx, &my, nullptr, nullptr);
    check("0.8 s after the start: settled (1 = yes)", lockin_settled(&k, 0), 1, 0);
    check("0.8 s: the outputs held, those after the settled point at 0.502 s (28 to 30)", k.d[0].hcount, 29, 2);
    check("0.8 s: their mean X within 1 % of A / sqrt 2 (relative)", mx / (A / std::sqrt(2.0)) - 1.0, 0.0, 0.01);
    lockin_free(&k);
}

// One demodulator's statistics started again, the other's kept (code 65's mask; impedance_plan.md, Section 9.5).
static void check_lockin_stats_reset_one() {
    std::printf("lock-in: statistics of one demodulator started again\n");
    const double fs = kFs, f = 1000.0;
    LockinBank k;
    lockin_init(&k, fs, 1);
    DemodConfig c = demod_defaults();  // 4 poles, tau 50 ms, window 1 s
    c.ref = REF_OSCILLATOR;
    c.freq = f;
    lockin_set_demod(&k, 0, &c, nullptr, nullptr);
    lockin_set_demod(&k, 1, &c, nullptr, nullptr);
    lockin_set_rate(&k, 100.0);
    const uint64_t n = static_cast<uint64_t>(2.0 * fs);
    std::vector<float> x(n);
    for (uint64_t i = 0; i < n; ++i) x[i] = static_cast<float>(0.2 * std::sin(2.0 * kPiD * f * static_cast<double>(i) / fs));
    std::vector<LockinOutput> o(n / k.D + 16);
    for (uint64_t i = 0; i < n; i += 480)
        lockin_feed(&k, x.data() + i, i, std::min<uint64_t>(480, n - i), o.data(), static_cast<uint32_t>(o.size()));
    check("2 s: both demodulators hold the 1 s window (outputs)", k.d[0].hcount + k.d[1].hcount, 200, 0);
    lockin_set_stats(&k, 0.0, true, 1u << 1);
    check("demodulator 2's statistics started again (outputs)", k.d[1].hcount, 0, 0);
    check("demodulator 1's statistics kept (outputs)", k.d[0].hcount, 100, 0);
    lockin_free(&k);
}

// The statistics kept in blocks (framework_plan.md, Section 103) against two passes over the history, as lockin_stats
// computed them before: a window of 5000 outputs (four blocks of 1024 and one of 904) at one output per frame, filled
// and wrapped two and a half times with a snapshot after every 333 frames, the outputs turned by Auto phase, the
// window shortened to 700 outputs (less than one block) and lengthened to 3000, and the statistics started again. The
// means and the sample deviations agree within 1e-12 of their size; the counts are those the history holds.
static void check_lockin_stats_blocks() {
    std::printf("lock-in: statistics in blocks against two passes over the history\n");
    const double fs = kFs, f = 1000.0, A = 0.2;
    LockinBank k;
    lockin_init(&k, fs, 1);
    DemodConfig c = demod_defaults();
    c.ref = REF_OSCILLATOR;
    c.freq = f;
    c.poles = 1;
    c.tau = 0.001;
    c.stats_window = 5000.0 / fs;
    lockin_set_demod(&k, 0, &c, nullptr, nullptr);
    lockin_set_rate(&k, fs);  // one output a frame
    check("one output a frame (decimation)", k.D, 1, 0);
    check("the window's outputs", k.d[0].nw, 5000, 0);
    uint64_t next = 0, lcg = 12345;
    std::vector<LockinOutput> o(400);
    auto feed = [&](uint64_t n) {
        std::vector<float> x(n);
        for (uint64_t i = 0; i < n; ++i) {
            lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
            const double noise = static_cast<double>(lcg >> 11) / 4503599627370496.0 - 1.0;
            x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(next + i) / fs) + 1e-3 * noise);
        }
        for (uint64_t i = 0; i < n; i += 333) {
            const uint64_t m = std::min<uint64_t>(333, n - i);
            lockin_feed(&k, x.data() + i, next + i, m, o.data(), static_cast<uint32_t>(o.size()));
        }
        next += n;
    };
    // the worst relative difference over the snapshots of one phase
    auto worst_after = [&](uint64_t frames, uint64_t step) {
        double worst = 0.0;
        for (uint64_t done = 0; done < frames; done += step) {
            feed(std::min(step, frames - done));
            const Demodulator* d = &k.d[0];
            const uint32_t m = d->hcount;
            double ax = 0, ay = 0, bx = 0, by = 0;
            for (uint32_t q = 0; q < m; ++q) {
                ax += d->hist[2 * q];
                ay += d->hist[2 * q + 1];
            }
            if (m > 0) {
                ax /= m;
                ay /= m;
            }
            for (uint32_t q = 0; q < m; ++q) {
                bx += (d->hist[2 * q] - ax) * (d->hist[2 * q] - ax);
                by += (d->hist[2 * q + 1] - ay) * (d->hist[2 * q + 1] - ay);
            }
            const double rx = m > 1 ? std::sqrt(bx / (m - 1)) : 0.0, ry = m > 1 ? std::sqrt(by / (m - 1)) : 0.0;
            double mx, my, sx, sy;
            lockin_stats(&k, 0, &mx, &my, &sx, &sy);
            const double scale_m = std::max(std::hypot(ax, ay), 1e-30), scale_s = std::max(std::hypot(rx, ry), 1e-30);
            worst = std::max({worst, std::fabs(mx - ax) / scale_m, std::fabs(my - ay) / scale_m,
                              std::fabs(sx - rx) / scale_s, std::fabs(sy - ry) / scale_s});
        }
        return worst;
    };
    check("filled and wrapped: worst relative difference", worst_after(13000, 333), 0.0, 1e-12);
    check("filled and wrapped: outputs held", k.d[0].hcount, 5000, 0);
    check("Auto phase applied (1)", lockin_autophase(&k, 0), LOCKIN_AP_APPLIED, 0);
    check("after Auto phase turned the outputs: worst relative difference", worst_after(3000, 250), 0.0, 1e-12);
    lockin_set_stats(&k, 700.0 / fs, false);
    check("window of 700 outputs, the newest kept", k.d[0].hcount, 700, 0);
    check("window of 700 outputs: worst relative difference", worst_after(2000, 111), 0.0, 1e-12);
    lockin_set_stats(&k, 3000.0 / fs, false);
    check("window of 3000 outputs: worst relative difference", worst_after(7000, 333), 0.0, 1e-12);
    lockin_set_stats(&k, 0.0, true);
    check("started again: no output held", k.d[0].hcount, 0, 0);
    check("started again, refilled: worst relative difference", worst_after(4000, 333), 0.0, 1e-12);
    lockin_free(&k);
}

// The statistics of outputs whose mean lies far above their spread (framework_plan.md, Section 103): a 4-pole
// demodulator of tau 50 ms at one output per frame, a tone of 0.2 with noise of 1e-6: X is about 0.141 and its
// deviation over the window, mostly the end of the filter's settling, about 6e-7, the mean about 2 x 10^5 times the
// deviation. Each block shifts its outputs by its own first one, so the means and the deviations agree with a
// compensated (Kahan) two-pass reference within 1e-10 of the deviation; plain two passes in double (the statistics
// before the blocks) are printed beside them for comparison.
static void check_lockin_stats_precise() {
    std::printf("lock-in: statistics of outputs far above their spread, against a compensated two-pass reference\n");
    const double fs = kFs, f = 1000.0, A = 0.2;
    LockinBank k;
    lockin_init(&k, fs, 1);
    DemodConfig c = demod_defaults();  // 4 poles, tau 50 ms
    c.ref = REF_OSCILLATOR;
    c.freq = f;
    c.stats_window = 5000.0 / fs;
    lockin_set_demod(&k, 0, &c, nullptr, nullptr);
    lockin_set_rate(&k, fs);  // one output a frame
    const uint64_t n = 48000;  // 1 s: settled after 10 tau = 0.5 s, then 0.5 s of outputs, more than the window holds
    std::vector<float> x(n);
    uint64_t lcg = 777;
    for (uint64_t i = 0; i < n; ++i) {
        lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
        const double noise = static_cast<double>(lcg >> 11) / 4503599627370496.0 - 1.0;
        x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(i) / fs) + 1e-6 * noise);
    }
    std::vector<LockinOutput> o(512);
    for (uint64_t i = 0; i < n; i += 480)
        lockin_feed(&k, x.data() + i, i, std::min<uint64_t>(480, n - i), o.data(), static_cast<uint32_t>(o.size()));
    const Demodulator* d = &k.d[0];
    const uint32_t m = d->hcount;
    check("the window full (outputs)", m, 5000, 0);
    // compensated sums: Kahan's summation in both passes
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
    const double ry = ksum([&](uint32_t q) { return d->hist[2 * q + 1]; }) / m;
    const double sxr =
        std::sqrt(ksum([&](uint32_t q) { return (d->hist[2 * q] - rx) * (d->hist[2 * q] - rx); }) / (m - 1));
    const double syr =
        std::sqrt(ksum([&](uint32_t q) { return (d->hist[2 * q + 1] - ry) * (d->hist[2 * q + 1] - ry); }) / (m - 1));
    double mx, my, sx, sy;
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    // plain two passes in double, as lockin_stats computed them before the blocks
    double px = 0, bx = 0;
    for (uint32_t q = 0; q < m; ++q) px += d->hist[2 * q];
    px /= m;
    for (uint32_t q = 0; q < m; ++q) bx += (d->hist[2 * q] - px) * (d->hist[2 * q] - px);
    const double psx = std::sqrt(bx / (m - 1));
    std::printf("   X: mean %.17g, deviation %.17g (the mean over the deviation %.3g)\n", rx, sxr, rx / sxr);
    std::printf("   deviation of X, relative error: blocks %.3g, plain two passes %.3g\n", std::fabs(sx - sxr) / sxr,
                std::fabs(psx - sxr) / sxr);
    check("mean X against the reference, relative to the deviation", (mx - rx) / sxr, 0.0, 1e-10);
    check("mean Y against the reference, relative to the deviation of X", (my - ry) / sxr, 0.0, 1e-10);
    check("deviation of X against the reference (relative)", (sx - sxr) / sxr, 0.0, 1e-10);
    check("deviation of Y against the reference, relative to its own size", (sy - syr) / std::max(syr, 1e-300), 0.0,
          1e-10);
    lockin_free(&k);
}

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

// Command 53 (LOCKIN_RESET, interfaces.md, Section 16.4) through lockin_reset_command, as the engine executes it: a
// target 0 to 7 starts only that demodulator's filter again (its statistics with it); the other demodulator keeps its
// filter and statistics, and the PLL keeps its lock, also when the demodulator started again is the one that follows
// it. A target that is off or out of range is refused and changes nothing; -1 starts every filter again and breaks the
// PLL's lock, as a break in the capture stream does. Demodulator 1 follows a PLL on input 2, a reference 50 ppm above
// 1 kHz, and measures input 1, 0.7 rad ahead of it (as in check_lockin); demodulator 2 has a fixed oscillator on input 1.
static void check_lockin_restart() {
    std::printf("lock-in: restart of one demodulator or of all (command 53)\n");
    const double fs = kFs, fr = 1000.0 * (1.0 + 50e-6);
    const uint64_t n = 14 * kFs;
    std::vector<float> x(2 * n);
    for (uint64_t i = 0; i < n; ++i) {
        const double psi = 2.0 * kPiD * fr * static_cast<double>(i) / fs;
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
    DemodConfig o = demod_defaults();
    o.ref = REF_OSCILLATOR;
    o.freq = fr;
    o.tau = 0.02;
    lockin_set_demod(&k, 1, &o, nullptr, nullptr);
    lockin_set_rate(&k, 100.0);
    uint64_t next = 0;
    LockinOutput last = {};
    auto feed = [&](double seconds) {  // the next `seconds` of the signal, in blocks of 480 frames
        const uint64_t end = std::min<uint64_t>(n, next + static_cast<uint64_t>(seconds * fs));
        std::vector<LockinOutput> out(500);
        for (; next < end; next += 480) {
            const uint64_t m = std::min<uint64_t>(480, end - next);
            const uint32_t got = lockin_feed(&k, x.data() + 2 * next, next, m, out.data(), 500);
            if (got) last = out[got - 1];
        }
    };
    feed(12.0);
    const Pll* p = &k.pll[0];
    check("before: the PLL locked (1 = yes)", p->locked, 1, 0);
    check("before: demodulator 1 settled (1 = yes)", lockin_settled(&k, 0), 1, 0);
    check("before: demodulator 2 settled (1 = yes)", lockin_settled(&k, 1), 1, 0);
    const uint32_t held1 = k.d[0].hcount;

    const char* said = lockin_reset_command(&k, 1, k.next_index);
    check("target 1 (demodulator 2): accepted (1 = yes)", said != nullptr, 1, 0);
    check("target 1: the reply says its filters started again (1 = yes)",
          said != nullptr && std::strcmp(said, "filters started again") == 0, 1, 0);
    check("target 1: the reply fits CommandRecord::reply[64] (1 = fits)",
          said != nullptr && std::strlen(said) < 64, 1, 0);
    check("target 1: demodulator 2 starts again (outputs held)", k.d[1].hcount, 0, 0);
    check("target 1: demodulator 2 settling again (1 = settled)", lockin_settled(&k, 1), 0, 0);
    check("target 1: demodulator 1 keeps its statistics (outputs held)", k.d[0].hcount, held1, 0);
    check("target 1: demodulator 1 still settled (1 = yes)", lockin_settled(&k, 0), 1, 0);
    check("target 1: the PLL keeps its lock (1 = locked)", p->locked, 1, 0);
    check("target 1: the PLL keeps its reference's history (1 = kept)", p->have_prev, 1, 0);

    said = lockin_reset_command(&k, 0, k.next_index);
    check("target 0 (demodulator 1, on the PLL): accepted (1 = yes)", said != nullptr, 1, 0);
    check("target 0: demodulator 1 starts again (outputs held)", k.d[0].hcount, 0, 0);
    check("target 0: the PLL it follows keeps its lock (1 = locked)", p->locked, 1, 0);
    check("target 0: the PLL keeps its reference's history (1 = kept)", p->have_prev, 1, 0);
    feed(1.0);
    check("1 s after target 0: demodulator 1 settled again (1 = yes)", lockin_settled(&k, 0), 1, 0);
    check("1 s after target 0: its phase against the reference, the PLL's lock intact (rad)",
          std::atan2(last.xy[1], last.xy[0]), 0.7, 1e-3);
    check("1 s after target 0: its R (FS rms)", std::hypot(last.xy[0], last.xy[1]), 0.1 / std::sqrt(2.0), 1e-5);

    const uint32_t held1b = k.d[0].hcount, held2b = k.d[1].hcount;
    check("target 5, a demodulator that is off: refused (1 = refused)", lockin_reset_command(&k, 5, k.next_index) == nullptr,
          1, 0);
    check("target 8, beyond the bank: refused (1 = refused)", lockin_reset_command(&k, 8, k.next_index) == nullptr, 1, 0);
    check("target -2: refused (1 = refused)", lockin_reset_command(&k, -2, k.next_index) == nullptr, 1, 0);
    check("refused targets: demodulator 1 untouched (outputs held)", k.d[0].hcount, held1b, 0);
    check("refused targets: demodulator 2 untouched (outputs held)", k.d[1].hcount, held2b, 0);
    check("refused targets: the PLL keeps its lock (1 = locked)", p->locked, 1, 0);

    said = lockin_reset_command(&k, -1, k.next_index);
    check("target -1 (all): accepted (1 = yes)", said != nullptr, 1, 0);
    check("target -1: the reply names all filters and PLLs (1 = yes)",
          said != nullptr && std::strcmp(said, "all filters and PLLs restarted") == 0, 1, 0);
    check("target -1: the reply fits CommandRecord::reply[64] (1 = fits)",
          said != nullptr && std::strlen(said) < 64, 1, 0);
    check("target -1: demodulator 1 starts again (outputs held)", k.d[0].hcount, 0, 0);
    check("target -1: demodulator 2 starts again (outputs held)", k.d[1].hcount, 0, 0);
    check("target -1: the PLL's lock is broken, it finds its phase again (1 = locked)", p->locked, 0, 0);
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
        const double held = g->src[src].amplitude;
        f->out[0].valid = false;
        ctl_render(ctl, g, 10 * kFs + 5280, 480);
        check("controller: invalid observation holds the actuator", g->src[src].amplitude, held, 0);
        f->out[0] = {12 * kFs, 0, 0, true, 0};
        ctl_render(ctl, g, 10 * kFs + 5760, 480);
        check("controller: recovery does not integrate the gap", g->src[src].amplitude, held, 0);
        f->out[0].index += 480;
        ctl_render(ctl, g, 10 * kFs + 6240, 480);
        check("controller: the next valid sample integrates its own interval",
              g->src[src].amplitude, held + cc.ki * setpoint * 480 / kFs, 1e-12);
        gen_commands_free(q);
        delete q;
        gen_free(g);
        delete g;
        delete ctl;
        delete f;
    }
}

// ---- interfaces.md, Section 16.7: the means before each output, and the fast demodulators' one-period mean ---------
// The numbers come from framework_plan.md, Section 26 (Eqs. 55 and 56, checks 9 to 13 of lockin_alias_checks.py).

// |H| of n first-order sections on the frame rate, at frequency f.
static double sections_gain(double f, double fs, double tau, uint32_t n) {
    const double a = 1.0 - std::exp(-1.0 / (fs * tau)), b = 1.0 - a, w = 2.0 * kPiD * f / fs;
    return std::pow(a / std::sqrt(1.0 - 2.0 * b * std::cos(w) + b * b), static_cast<double>(n));
}

// |H| of K means over D frames at frequency f (Eq. 55).
static double means_gain(double f, double fs, uint32_t D, uint32_t K) {
    const double x = kPiD * f / fs;
    return std::pow(std::fabs(std::sin(D * x) / (D * std::sin(x))), static_cast<double>(K));
}

// The impulse response of n digital first-order sections of tau, `len` frames long.
static std::vector<double> sections_impulse(double fs, double tau, uint32_t n, size_t len) {
    const double a = 1.0 - std::exp(-1.0 / (fs * tau));
    std::vector<double> h(len, 0.0);
    h[0] = 1.0;
    for (uint32_t q = 0; q < n; ++q) {
        double y = 0.0;
        for (size_t i = 0; i < len; ++i) h[i] = y += a * (h[i] - y);
    }
    return h;
}

// A running mean over D frames of x, with zeros before the start.
static std::vector<double> running_mean(const std::vector<double>& x, uint32_t D) {
    std::vector<double> y(x.size());
    double s = 0.0;
    for (size_t i = 0; i < x.size(); ++i) {
        s += x[i];
        if (i >= D) s -= x[i - D];
        y[i] = s / D;
    }
    return y;
}

static double sum_squares(const std::vector<double>& h) {
    double s = 0.0;
    for (double v : h) s += v * v;
    return s;
}

// The overload flag holds for 7 time constants after the last clipped sample (the user's choice): one full-scale
// sample in a quiet tone raises it at the next output, it still stands 6.5 tau later and is gone by 7.5 tau.
static void check_overload_hold() {
    std::printf("lock-in: the overload flag holds 7 time constants after a clipped sample\n");
    const double fs = kFs, tau = 0.05;
    const uint64_t clip = kFs;  // the clipped sample, after 1 s of a tone at 0.3
    std::vector<float> x(3 * kFs);
    for (size_t i = 0; i < x.size(); ++i) x[i] = static_cast<float>(0.3 * std::sin(2.0 * kPiD * 1000.0 * i / fs));
    x[clip] = 1.0f;
    LockinBank k;
    lockin_init(&k, fs, 1);
    lockin_set_rate(&k, 1000.0);
    DemodConfig c = demod_defaults();
    c.ref = REF_OSCILLATOR;
    c.freq = 1000.0;
    c.poles = 1;
    c.tau = tau;
    lockin_set_demod(&k, 0, &c, nullptr, nullptr);
    std::vector<LockinOutput> out(4096);
    uint64_t fed = 0;
    const auto feed_to = [&](uint64_t end) {  // whole outputs only: stop at the last output frame before `end`
        end -= end % k.D;
        if (end > fed) lockin_feed(&k, x.data() + fed, fed, end - fed + 1, out.data(), 4096), fed = end + 1;
    };
    feed_to(clip - 10 * k.D);
    check("before the clipped sample: no overload (1 = flag)", k.d[0].overload ? 1.0 : 0.0, 0.0, 0.0);
    feed_to(clip + 2 * k.D);
    check("at the next outputs: overload (1 = flag)", k.d[0].overload ? 1.0 : 0.0, 1.0, 0.0);
    feed_to(clip + static_cast<uint64_t>(6.5 * tau * fs));
    check("6.5 time constants later: still overload (1 = flag)", k.d[0].overload ? 1.0 : 0.0, 1.0, 0.0);
    feed_to(clip + static_cast<uint64_t>(7.5 * tau * fs));
    check("7.5 time constants later: cleared (1 = flag)", k.d[0].overload ? 1.0 : 0.0, 0.0, 0.0);
    lockin_free(&k);
}

// Setting or switching off one demodulator leaves another's statistics alone while the output rate stays; a change
// of the rate starts every demodulator's statistics again, since their history holds outputs at the old rate.
static void check_stats_kept() {
    std::printf("lock-in: statistics kept while the output rate stays\n");
    const double fs = kFs;
    // 6 s of the tone: one pole of 1 s settles to 99 % in 4.6 s, and the statistics take only settled outputs
    // (impedance_plan.md, Section 9.4), so the window of 1 s is full of them
    std::vector<float> x(6 * kFs);
    for (uint32_t i = 0; i < 6 * kFs; ++i) x[i] = static_cast<float>(0.3 * std::sin(2.0 * kPiD * 1000.0 * i / fs));
    LockinBank k;
    lockin_init(&k, fs, 1);
    lockin_set_rate(&k, 100.0);
    DemodConfig c = demod_defaults();
    c.ref = REF_OSCILLATOR;
    c.freq = 1000.0;
    c.poles = 1;
    c.tau = 1.0;  // the rate rule asks 31.8 Hz: 100 outputs per second stay
    lockin_set_demod(&k, 0, &c, nullptr, nullptr);
    run_bank(&k, x, 1);
    const double before = k.d[0].hcount;
    check("demodulator 1: outputs in its statistics after 6 s at 100 Hz (the 1 s window)", before, 100.0, 1.0);
    lockin_set_demod(&k, 1, &c, nullptr, nullptr);
    check("demodulator 2 set at the same rate: demodulator 1's statistics kept (outputs)", k.d[0].hcount, before, 0.0);
    lockin_demod_off(&k, 1);
    check("demodulator 2 off: demodulator 1's statistics kept (outputs)", k.d[0].hcount, before, 0.0);
    c.tau = 0.01;  // the rule asks 3183 Hz: the rate changes
    lockin_set_demod(&k, 1, &c, nullptr, nullptr);
    check("demodulator 2 with a faster filter raises the rate (Hz, 1 = above 3000)", lockin_rate(&k) > 3000.0 ? 1.0 : 0.0,
          1.0, 0.0);
    check("  and demodulator 1's statistics start again (outputs)", k.d[0].hcount, 0.0, 0.0);
    lockin_free(&k);
}

static void check_lockin_means() {
    std::printf("lock-in: means before each output (interfaces.md, Section 16.7)\n");
    const double fs = kFs, fout = 100.0, B = 0.5;
    const double tau1 = std::sqrt(100.0 * 100.0 - 1.0) / (kPiD * fout);  // one section at the rate rule's limit
    // a bank at 100 outputs per second, one demodulator on an oscillator at fr with n sections of tau, K means
    const auto make = [&](LockinBank* k, double fr, uint32_t n, double tau, uint32_t K) {
        lockin_init(k, fs, 1);
        lockin_set_means(k, K);
        lockin_set_rate(k, fout);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = fr;
        c.poles = n;
        c.tau = tau;
        lockin_set_demod(k, 0, &c, nullptr, nullptr);
    };
    {
        LockinBank k;
        make(&k, 1000.0, 1, tau1, 2);
        check("defaults: K = 2 means, D = 480 frames at 100 outputs per second", k.K * 1000.0 + k.D, 2480.0, 0.0);
        lockin_free(&k);
    }
    // 1. A line at f_r + f_out: both its residues (f_out and -(2 f_r + f_out)) are multiples of the output rate and land
    //    on 0 Hz; picking would leave |H(f_out)| of it, -46.0 dB at the rule's limit (Table 48); the means leave none.
    std::printf("  (picking would leave %.1f dB of the line: |H(f_out)| of one section at the rule's limit)\n",
                20.0 * std::log10(sections_gain(fout, fs, tau1, 1)));
    for (uint32_t K = 1; K <= 2; ++K) {
        const uint32_t n = 10 * kFs;
        std::vector<float> x(n);
        for (uint32_t i = 0; i < n; ++i) x[i] = static_cast<float>(B * std::cos(2.0 * kPiD * 1100.0 * i / fs));
        LockinBank k;
        make(&k, 1000.0, 1, tau1, K);
        std::vector<LockinOutput> o = run_bank(&k, x, 1);
        double mx = 0.0, my = 0.0;
        size_t m = 0;
        for (size_t i = o.size() - 400; i < o.size(); ++i, ++m) mx += o[i].xy[0], my += o[i].xy[1];
        check(K == 1 ? "a line at f_r + f_out, K = 1: constant error left, relative to the line"
                     : "a line at f_r + f_out, K = 2: constant error left, relative to the line",
              std::hypot(mx / m, my / m) / (B / std::sqrt(2.0)), 0.0, 1e-6);
        lockin_free(&k);
    }
    // 2. A line at f_r + 1.01 f_out, whose residue folds to 1 Hz (check 9): one mean leaves -86.2 dB, two -126.3 dB.
    for (uint32_t K = 1; K <= 2; ++K) {
        const double fr = 225.0;  // the second residue folds to 49 Hz, away from 1 Hz
        const uint32_t n = 18 * kFs;
        std::vector<float> x(n);
        for (uint32_t i = 0; i < n; ++i) x[i] = static_cast<float>(B * std::cos(2.0 * kPiD * (fr + 1.01 * fout) * i / fs));
        LockinBank k;
        make(&k, fr, 1, tau1, K);
        std::vector<LockinOutput> o = run_bank(&k, x, 1);
        double cr = 0.0, ci = 0.0;  // the 1 Hz component over 10 s of outputs after 6 s (19 time constants)
        size_t m = 0;
        for (const LockinOutput& q : o) {
            if (q.index < 6u * kFs || m >= 1000) continue;
            const double t = static_cast<double>(q.index) / fs, c = std::cos(2.0 * kPiD * t), s = std::sin(2.0 * kPiD * t);
            cr += q.xy[0] * c + q.xy[1] * s;  // Z exp(-i 2 pi t)
            ci += q.xy[1] * c - q.xy[0] * s;
            ++m;
        }
        const double amp = std::hypot(cr / m, ci / m) / (B / std::sqrt(2.0));
        const double ref = sections_gain(1.01 * fout, fs, tau1, 1) * means_gain(1.01 * fout, fs, k.D, K);
        check(K == 1 ? "the 1 Hz wobble from a line at f_r + 1.01 f_out, K = 1 (dB), against Eq. (55) times the section"
                     : "the 1 Hz wobble from a line at f_r + 1.01 f_out, K = 2 (dB), against Eq. (55) times the section",
              20.0 * std::log10(amp), 20.0 * std::log10(ref), 0.05);
        check(K == 1 ? "  and against the plan's -86.2 dB (check 9)" : "  and against the plan's -126.3 dB (check 9)",
              20.0 * std::log10(amp), K == 1 ? -86.2 : -126.3, 0.1);
        lockin_free(&k);
    }
    // 3. K = 2 from two sums per block equals two means in cascade over the filtered values (check 13): a bank at the
    //    full rate gives the filtered value of every frame, the bank at 100 outputs per second its means.
    {
        const uint32_t D = 480, n = 20 * D;
        std::vector<float> x(n);
        uint64_t seed = 12345;
        for (uint32_t i = 0; i < n; ++i) {
            seed = seed * 6364136223846793005ull + 1442695040888963407ull;
            x[i] = static_cast<float>(0.2 * (static_cast<double>(seed >> 11) / 9007199254740992.0 - 0.5));
        }
        LockinBank full, dec;
        lockin_init(&full, fs, 1);
        lockin_set_rate(&full, fs);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = 1000.0;
        c.poles = 1;
        c.tau = tau1;
        lockin_set_demod(&full, 0, &c, nullptr, nullptr);
        make(&dec, 1000.0, 1, tau1, 2);
        std::vector<double> yr(n), yi(n);
        LockinOutput tmp[2];
        for (uint32_t i = 0; i < n; ++i) {
            lockin_feed(&full, x.data() + i, i, 1, tmp, 2);
            yr[i] = full.d[0].X;
            yi[i] = full.d[0].Y;
        }
        const std::vector<double> rr = running_mean(running_mean(yr, D), D), ri = running_mean(running_mean(yi, D), D);
        double worst = 0.0, scale = 0.0;
        lockin_feed(&dec, x.data(), 0, 1, tmp, 2);  // frame 0 is an output
        for (uint32_t b = 0; b + 1 < n / D; ++b) {
            const uint64_t first = 1 + static_cast<uint64_t>(b) * D;  // the D frames up to the next output
            lockin_feed(&dec, x.data() + first, first, D, tmp, 2);
            const uint64_t at = first + D - 1;
            if (b < 2) continue;
            worst = std::max(worst, std::hypot(dec.d[0].X - rr[at], dec.d[0].Y - ri[at]));
            scale = std::max(scale, std::hypot(rr[at], ri[at]));
        }
        std::printf("  (largest output %.3g)\n", scale);
        check("K = 2 from two sums per block against two means in cascade: largest difference", worst, 0.0, 1e-15);
        lockin_free(&full);
        lockin_free(&dec);
    }
    // 4. The noise bandwidth with the means (check 11): command 50's figure over the sections' own, against the same
    //    ratio from the impulse response, (fs/2) sum h^2; the plan finds 1.0 and 1.4 % less for one section, 1.8 and
    //    3.4 % for four, at the rule's limit.
    for (uint32_t n : {1u, 4u}) {
        const double tau = std::sqrt(std::pow(100.0, 2.0 / n) - 1.0) / (kPiD * fout);
        const uint32_t D = 480;
        const std::vector<double> hs = sections_impulse(fs, tau, n, static_cast<size_t>(40.0 * fs * tau) + 4 * D);
        const double e0 = sum_squares(hs);
        double base = 0.0;
        lockin_filter_figures(n, tau, 0.0, &base, nullptr);
        for (uint32_t K = 1; K <= 2; ++K) {
            std::vector<double> hk = hs;
            for (uint32_t q = 0; q < K; ++q) hk = running_mean(hk, D);
            double e = 0.0;
            lockin_chain_figures(fs, 1, n, tau, D, K, &e, nullptr);
            const double fall = 100.0 * (1.0 - e / base), ref = 100.0 * (1.0 - sum_squares(hk) / e0);
            char name[160];
            std::snprintf(name, sizeof name, "noise bandwidth, %u section(s), K = %u: fall with the means (%%), against "
                          "the impulse response", n, K);
            check(name, fall, ref, 0.01);
            const double plan = n == 1 ? (K == 1 ? 1.0 : 1.4) : (K == 1 ? 1.8 : 3.4);
            check("  and against the plan's rounded figure (%)", fall, plan, 0.06);
        }
    }
    // 5. The settling time with the means lies between the sections' own and that plus K (D - 1) / fs, and the bank's
    //    first output at 99 % of a tone switched on at its start comes within one output period after it.
    {
        const double A = 0.4;
        double e = 0.0, st = 0.0, st0 = 0.0;
        lockin_filter_figures(1, tau1, 0.0, nullptr, &st0);
        lockin_chain_figures(fs, 1, 1, tau1, 480, 2, &e, &st);
        check("settling with K = 2: above the section's own (s, 1 = yes)", st >= st0 ? 1.0 : 0.0, 1.0, 0.0);
        check("settling with K = 2: at most the section's own plus 2 (D - 1) / fs (1 = yes)",
              st <= st0 + 2.0 * 479.0 / fs + 1e-12 ? 1.0 : 0.0, 1.0, 0.0);
        const uint32_t n = 4 * kFs;
        std::vector<float> x(n);
        for (uint32_t i = 0; i < n; ++i) x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * 1000.0 * i / fs));
        LockinBank k;
        make(&k, 1000.0, 1, tau1, 2);
        check("the bank reports that settling time (s)", k.d[0].settle_s, st, 1e-12);
        std::vector<LockinOutput> o = run_bank(&k, x, 1);
        double first = -1.0;
        for (const LockinOutput& q : o)
            if (first < 0.0 && std::hypot(q.xy[0], q.xy[1]) >= 0.99 * A / std::sqrt(2.0)) first = static_cast<double>(q.index);
        std::printf("  (settling: section %.4f s, with the means %.4f s; first output at 99 %% at frame %.0f)\n", st0, st, first);
        check("the first output at 99 % comes within one output period after the settling time (frames)",
              first - st * fs, 240.0, 240.0 + 1.0);
        // 6. A change of K starts the filters again; the same K changes nothing.
        check("settled before the change (1 = yes)", lockin_settled(&k, 0) ? 1.0 : 0.0, 1.0, 0.0);
        lockin_set_means(&k, 2);
        check("the same K: still settled (1 = yes)", lockin_settled(&k, 0) ? 1.0 : 0.0, 1.0, 0.0);
        lockin_set_means(&k, 1);
        check("K changed to 1: not settled, the filter started again (1 = yes)", lockin_settled(&k, 0) ? 0.0 : 1.0, 1.0, 0.0);
        check("K = 3 is refused (1 = refused)", lockin_set_means(&k, 3) ? 0.0 : 1.0, 1.0, 0.0);
        lockin_free(&k);
    }
}

static bool says(const char* why, const char* part);  // below, with the refusals

static void check_fast_mean() {
    std::printf("fast demodulators: a mean over one period, then one section (interfaces.md, Section 16.7)\n");
    const double fs = kFs, A = 0.5, psi = 0.7, tau = 0.5e-3;
    // 1. At 1 kHz, read every 480 frames (a render block of 10 ms): the 2f term lands on 0 Hz at that read rate, and
    //    two sections of 0.5 ms would leave 2.5 % of the signal (check 10); the mean and one section leave none.
    {
        FastLockin* f = new FastLockin;
        fast_init(f, fs, nullptr);
        FastConfig c = {true, 0, FAST_OSCILLATOR, 0, 1000.0, 1, 0.0, 2, tau};
        fast_set(f, 0, &c);
        TestRing ring(1 << 16, 1);
        fast_feed(f, &ring.r, 0);
        std::vector<float> pkt(480);
        double sr = 0.0, si = 0.0;
        uint32_t m = 0;
        FastOut o = {};
        for (uint64_t n0 = 0; n0 < kFs / 2; n0 += 480) {
            for (uint32_t i = 0; i < 480; ++i)
                pkt[i] = static_cast<float>(A * std::cos(2.0 * kPiD * 1000.0 * static_cast<double>(n0 + i) / fs + psi));
            ring.write(pkt.data(), 480);
            fast_feed(f, &ring.r, ring_write_count(&ring.r));
            fast_latest(f, 0, &o);
            if (n0 >= kFs / 10) sr += o.x, si += o.y, ++m;
        }
        // a cosine A cos(phi + psi) is a sine A sin(phi + psi + pi/2): X = A cos(psi + pi/2) / sqrt 2, and so on
        const double zr = A * std::cos(psi + kPiD / 2.0) / std::sqrt(2.0), zi = A * std::sin(psi + kPiD / 2.0) / std::sqrt(2.0);
        std::printf("  (two sections of 0.5 ms would leave %.4f of the signal)\n", std::pow(sections_gain(2000.0, fs, tau, 1), 2));
        check("1 kHz read every 480 frames: the mean of the reads against Z, relative error",
              std::hypot(sr / m - zr, si / m - zi) / (A / std::sqrt(2.0)), 0.0, 1e-6);
        check("the mean's length L at 1 kHz (frames)", static_cast<double>(o.L), 48.0, 0.0);
        delete f;
    }
    // 2. At 1003 Hz, L = 48 frames and 48 x 1003 / 48000 = 1.003 periods: the mean leaves 3.0e-3 of the 2f term (check
    //    12), which the section then attenuates by its |H(2 f_d)|.
    {
        const double fd = 1003.0;
        FastLockin* f = new FastLockin;
        fast_init(f, fs, nullptr);
        FastConfig c = {true, 0, FAST_OSCILLATOR, 0, fd, 1, 0.0, 2, tau};
        fast_set(f, 0, &c);
        TestRing ring(1 << 16, 1);
        fast_feed(f, &ring.r, 0);
        double cr = 0.0, ci = 0.0;
        const uint32_t skip = 4800, N = 24000;  // 0.5 s holds 1003 periods of 2006 Hz
        for (uint32_t n = 0; n < skip + N; ++n) {
            const float v = static_cast<float>(A * std::cos(2.0 * kPiD * fd * n / fs + psi));
            ring.write(&v, 1);
            fast_feed(f, &ring.r, ring_write_count(&ring.r));
            if (n < skip) continue;
            FastOut o;
            fast_latest(f, 0, &o);
            const double ph = 2.0 * kPiD * 2.0 * fd * n / fs;  // the 2f term turns at -2 f_d: Z exp(+i 2 (2 pi f_d) t)
            cr += o.x * std::cos(ph) - o.y * std::sin(ph);
            ci += o.x * std::sin(ph) + o.y * std::cos(ph);
        }
        const double left = std::hypot(cr / N, ci / N) / (A / std::sqrt(2.0)) / sections_gain(2.0 * fd, fs, tau, 1);
        const double L = 48.0, eps = L * fd / fs - 1.0;
        const double ref = std::fabs(std::sin(2.0 * kPiD * eps)) / (L * std::fabs(std::sin(2.0 * kPiD * fd / fs)));
        check("1003 Hz: the 2f term the mean leaves, relative, against |sin 2 pi eps| / (L |sin(2 pi f_d / fs)|)", left, ref,
              1e-3 * ref);
        check("  and against the plan's 3.0e-3 (check 12)", left, 3.0e-3, 0.05e-3);
        delete f;
    }
    // 3. The mean follows a reference tone that is retuned: 1000 Hz, then 800 Hz from output index 28800 (60 packets).
    {
        static RefHistory refs[kMaxTones];
        for (auto& h : refs) h.count.store(0);
        const uint64_t step1 = nco_step(1000.0, fs), step2 = nco_step(800.0, fs), at = 28800;
        refs[0].p[0] = {0, 0, step1};
        refs[0].p[1] = {at, step1 * at, step2};
        refs[0].count.store(2);
        FastLockin* f = new FastLockin;
        fast_init(f, fs, refs);
        fast_set_delta(f, 0.0);
        FastConfig c = {true, 0, FAST_GENERATOR, 0, 0.0, 1, 0.0, 2, tau};
        fast_set(f, 0, &c);
        TestRing ring(1 << 17, 1);
        fast_feed(f, &ring.r, 0);
        std::vector<float> pkt(480);
        FastOut before = {}, o = {};
        for (uint64_t m0 = 0; m0 < 2 * at; m0 += 480) {
            for (uint32_t i = 0; i < 480; ++i) {
                uint64_t P = 0;
                ref_phase_at(&refs[0], m0 + i, &P);
                pkt[i] = static_cast<float>(A * std::sin(nco_radians(P)));
            }
            ring.write(pkt.data(), 480);
            fast_feed(f, &ring.r, ring_write_count(&ring.r));
            if (m0 + 480 == at) fast_latest(f, 0, &before);
        }
        fast_latest(f, 0, &o);
        check("retuned reference: L before, at 1000 Hz (frames)", static_cast<double>(before.L), 48.0, 0.0);
        check("retuned reference: L after, at 800 Hz (frames)", static_cast<double>(o.L), 60.0, 0.0);
        check("retuned reference: X after (FS rms)", o.x, A / std::sqrt(2.0), 2e-6);
        check("retuned reference: Y after (FS rms)", o.y, 0.0, 2e-6);
        check("retuned reference: valid (1 = yes)", o.valid ? 1.0 : 0.0, 1.0, 0.0);
        delete f;
    }
    // 4. The figures of command 56 for the mean and one section, against the digital filter: the noise bandwidth's
    //    ratio to the section's own from the impulse response, and the settling time from the step response.
    {
        const uint64_t L = 48;
        double e = 0.0, st = 0.0, e0 = 0.0;
        fast_figures(fs, 2, tau, L, &e, &st);
        lockin_filter_figures(1, tau, 0.0, &e0, nullptr);
        const std::vector<double> hs = sections_impulse(fs, tau, 1, static_cast<size_t>(60.0 * fs * tau) + 2 * L);
        const std::vector<double> hc = running_mean(hs, static_cast<uint32_t>(L));
        check("mean and one section: noise bandwidth over the section's (ratio), against the impulse response", e / e0,
              sum_squares(hc) / sum_squares(hs), 1e-4);
        std::vector<double> stp(hc.size());
        double acc = 0.0;
        for (size_t i = 0; i < hc.size(); ++i) stp[i] = acc += hc[i];
        size_t n99 = 0;
        while (n99 < stp.size() && stp[n99] < 0.99) ++n99;
        std::printf("  (mean of 48 frames and one section of 0.5 ms: ENBW %.2f Hz against %.2f Hz, settles in %.3f ms)\n", e,
                    e0, 1e3 * st);
        check("mean and one section: settling time (frames), against the digital step response", st * fs,
              static_cast<double>(n99 + 1), 1.5);
        double e1 = 0.0;
        fast_figures(fs, 1, tau, 0, &e1, nullptr);
        check("one section: the figures as before (Hz)", e1, e0, 0.0);
    }
    // 5. An oscillator below 1 Hz has no room for its period in the mean's history and is refused.
    {
        FastLockin* f = new FastLockin;
        fast_init(f, fs, nullptr);
        FastConfig c = {true, 0, FAST_OSCILLATOR, 0, 0.5, 1, 0.0, 2, tau};
        check("one-period mean below 1 Hz: refused with its reason (1 = yes)", says(fast_problem(f, 0, &c), "1 Hz") ? 1.0 : 0.0,
              1.0, 0.0);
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
    double long_enbw = 0.0;
    lockin_chain_figures(kFs, 1, 1, 10000.0, 480, 2, &long_enbw, nullptr);
    check("lock-in: ENBW of a very long pole followed by the output means", long_enbw, 2.499998833337367e-5, 1e-10);
    DemodConfig aliased = c;
    aliased.freq = kFs / 2.0;
    check("demodulator: exactly Nyquist refused", says(lockin_demod_problem(&k, 0, &aliased), "Nyquist"), 1, 0);
    aliased.freq = kFs / 4.0;
    aliased.harmonic = 3;
    check("demodulator: an oscillator harmonic above Nyquist refused",
          says(lockin_demod_problem(&k, 0, &aliased), "Nyquist"), 1, 0);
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
          says(fast_problem(f, 0, &fc), "fs/2") ? 1.0 : 0.0, 1.0, 0.0);
    check("fast demodulator: and the setter refuses it (1 = refused)", fast_set(f, 0, &fc) ? 0.0 : 1.0, 1.0, 0.0);
    fc.freq = 1000.0;
    check("fast demodulator: valid settings give no reason (1 = none)", fast_problem(f, 0, &fc) ? 0.0 : 1.0, 1.0, 0.0);

    CtlConfig cc = {true, 0, CTL_R, ACT_AMPLITUDE, 0, 0.01, 0.0, 1.0, 0.0, 1.5, 0.0};
    check("controller: an amplitude limit above 1 FS peak named (1 = yes)",
          says(ctl_problem(ctl, &cc), "0 to 1 FS") ? 1.0 : 0.0, 1.0, 0.0);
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

// ---- the filter on each generator source (interfaces.md, Section 25.6) ---------------------------------------------
//
// The filters come from gen_filter_coefficients.py (SciPy, fs = 48 kHz): a fourth-order Butterworth high-pass at 20 Hz,
// whose slowest pole (0.998999) is the slow case of plan Section 31.3, a peaking section, a 255-tap FIR, and a parallel
// group. The reference of every exact kind is the filter run in double-double arithmetic (about 32 significant digits)
// on the source's own waveform from kGfHistory frames before the compared window, by when the slowest pole has decayed
// by 0.998999^48000 = e^-48: the steady state of the given coefficients. The engine's exact output is compared with it
// twice: its double value before rounding (to 1e-12) and its float32 output (to 2^-24 of full scale; rounding a value
// below 1 to float errs by at most 2^-25).

// b0, b1, b2, a1, a2: Butterworth high-pass 20 Hz (order 4), peaking 1 kHz Q 2 +6 dB
static const double kGfSos[3][5] = {
    {0.996585268514311, -1.993170537028622, 0.996585268514311, -1.9951674183225134, 0.9951742556729883},
    {1.0, -2.0, 1.0, -1.9979914349390582, 0.9979982819673131},
    {1.0224727682198582, -1.938116580557223, 0.9323677439107332, -1.938116580557223, 0.9548405121305915},
};
// a parallel group: resonance 3 kHz Q 5, first-order low-pass 8 kHz
static const double kGfPar[2][5] = {
    {0.03685785422024734, 0.0, -0.03685785422024734, -1.7796546307698309, 0.9262842915595053},
    {0.36602540378443865, 0.36602540378443865, 0.0, -0.26794919243112275, 0.0},
};
// for DC: low shelf 200 Hz +6 dB, an inverting section
static const double kGfDc[2][5] = {
    {1.0064455778511419, -1.9686123523200318, 0.9631200582728409, -1.9688501073857254, 0.9693278810582894},
    {-1.0, 0.0, 0.0, 0.0, 0.0},
};
// firwin2, 255 taps: 1 to 2 kHz, 0.5 at 8 kHz, 0.1 at fs / 2
static const double kGfFir[255] = {
    -1.7243588206675288e-07, -9.81968110992798e-07, 3.787292055252522e-07, 5.280804498029515e-07,
    1.8730604340379506e-06, 8.62895307478106e-07, 1.080086644050535e-06, -1.0002782685811652e-07,
    1.2069149454764382e-06, 1.0364063276923521e-06, 2.2845060639095804e-06, 5.538664026203146e-07,
    3.202112732054701e-07, -1.6926215710387095e-06, -3.9430157416548464e-07, -9.03144874476293e-07,
    6.078772814426203e-07, -1.7565406766623478e-06, -1.960519295844784e-06, -4.408559002662033e-06,
    -2.0829362350524507e-06, -2.033955253812125e-06, 9.663128966191368e-07, -1.3691530678211172e-06,
    -6.830190235526791e-07, -3.159121999043991e-06, 1.0074905075956565e-06, 1.8346435918601345e-06,
    6.536400198443898e-06, 3.3471026167328074e-06, 3.978781384889683e-06, -2.2968620178154827e-07,
    4.545605640939765e-06, 4.297647497045838e-06, 9.14033315718937e-06, 2.634419271540499e-06,
    1.327983645070765e-06, -6.652532683561986e-06, -1.7963248103460363e-06, -3.4911685830392814e-06,
    2.4007474708778575e-06, -6.87812421003476e-06, -8.233032957504073e-06, -1.7947092626440053e-05,
    -8.99004868418418e-06, -8.24425487450946e-06, 3.517082643724579e-06, -5.2939229197521755e-06,
    -3.1405246680698916e-06, -1.252626799057644e-05, 3.349741686566147e-06, 7.310072041259329e-06,
    2.5181617079076556e-05, 1.3486899155748683e-05, 1.512861474521484e-05, -4.7186953710888706e-07,
    1.692201050232516e-05, 1.6807042695994757e-05, 3.436840034449005e-05, 1.0791901673154182e-05,
    4.897846478358348e-06, -2.4045455065082267e-05, -7.109580406656621e-06, -1.2287341288495792e-05,
    8.476548335164932e-06, -2.4329763015416458e-05, -3.0485791016213543e-05, -6.48563508819287e-05,
    -3.366662526957043e-05, -2.9625539512716662e-05, 1.1811247890094476e-05, -1.853241089010513e-05,
    -1.2262072057096472e-05, -4.4912433613323896e-05, 1.0739402021555203e-05, 2.680363780408934e-05,
    9.024791622678892e-05, 5.000419249460847e-05, 5.433947955899437e-05, -7.385300213612766e-07,
    6.0942854117944015e-05, 6.297511040071523e-05, 0.00012652648756623255, 4.200448470450425e-05,
    1.787939166558629e-05, -8.911397278416156e-05, -2.8187299264525016e-05, -4.5720774854432613e-05,
    3.1817171341587407e-05, -9.333190829477521e-05, -0.00012193378592849333, -0.0002587777563998558,
    -0.00013913650472878128, -0.0001212408862231845, 4.735831547698779e-05, -7.73933577890523e-05,
    -5.5565971229808106e-05, -0.00019794884599426746, 4.554945900906835e-05, 0.00012592666085486828,
    0.0004273139828812293, 0.0002477061300969628, 0.0002718517468640248, -9.417133378617219e-07,
    0.0003256934797532509, 0.00035636510137430016, 0.0007363534221827021, 0.0002617287006033223,
    0.00011203995701568637, -0.0005976288711832116, -0.00020665694400821778, -0.00034417275427070016,
    0.0002562298597563341, -0.0008210253510199828, -0.0011876516913815701, -0.0027571888994496127,
    -0.0016707137515621076, -0.001630729105990506, 0.0007252187660462556, -0.0014126577720828218,
    -0.0012670713176137403, -0.005600627956997552, 0.0016875491528777775, 0.006948704935877511,
    0.03838782254734467, 0.04637847549372664, 0.185579495944443, 0.4708323160807292,
    0.1855794959444397, 0.04637847549372697, 0.03838782254734404, 0.006948704935877487,
    0.0016875491528774357, -0.005600627956997208, -0.001267071317613829, -0.001412657772082387,
    0.0007252187660463353, -0.0016307291059904972, -0.0016707137515622158, -0.002757188899449777,
    -0.0011876516913816608, -0.0008210253510198814, 0.0002562298597565918, -0.0003441727542709703,
    -0.00020665694400807922, -0.0005976288711825975, 0.00011203995701536029, 0.0002617287006029234,
    0.0007363534221827804, 0.0003563651013743894, 0.0003256934797529933, -9.417133379855316e-07,
    0.0002718517468639676, 0.00024770613009705806, 0.0004273139828815154, 0.00012592666085475997,
    4.554945900915032e-05, -0.0001979488459939088, -5.556597123000744e-05, -7.739335778906398e-05,
    4.735831547666287e-05, -0.000121240886223176, -0.0001391365047283338, -0.000258777756399959,
    -0.00012193378592829858, -9.33319082947264e-05, 3.1817171341293866e-05, -4.572077485442725e-05,
    -2.8187299264556302e-05, -8.911397278429268e-05, 1.787939166558109e-05, 4.2004484704480904e-05,
    0.00012652648756626263, 6.297511040061733e-05, 6.094285411803918e-05, -7.385300215063207e-07,
    5.4339479559297406e-05, 5.000419249482361e-05, 9.024791622651566e-05, 2.680363780403265e-05,
    1.0739402021683587e-05, -4.4912433613229564e-05, -1.226207205699632e-05, -1.8532410890196265e-05,
    1.1811247889891623e-05, -2.9625539512507452e-05, -3.366662526930548e-05, -6.48563508819993e-05,
    -3.0485791016242217e-05, -2.4329763015379293e-05, 8.476548334989346e-06, -1.2287341288501975e-05,
    -7.1095804065310345e-06, -2.4045455065349387e-05, 4.89784647832176e-06, 1.0791901673209767e-05,
    3.436840034443732e-05, 1.6807042696013077e-05, 1.6922010502395166e-05, -4.718695370901986e-07,
    1.5128614745142176e-05, 1.3486899155810755e-05, 2.518161707909529e-05, 7.310072041258936e-06,
    3.3497416868796044e-06, -1.2526267990701003e-05, -3.1405246684957184e-06, -5.293922919738833e-06,
    3.517082644042788e-06, -8.24425487466131e-06, -8.990048684182074e-06, -1.794709262664655e-05,
    -8.233032957321031e-06, -6.878124210067981e-06, 2.40074747083726e-06, -3.491168582864714e-06,
    -1.7963248104220798e-06, -6.6525326836265896e-06, 1.3279836450172893e-06, 2.6344192716163434e-06,
    9.14033315714182e-06, 4.2976474971264484e-06, 4.545605640917303e-06, -2.296862018498368e-07,
    3.978781384903666e-06, 3.3471026167997624e-06, 6.536400198492918e-06, 1.8346435918683744e-06,
    1.007490507567173e-06, -3.1591219990442874e-06, -6.830190235577141e-07, -1.3691530678390154e-06,
    9.663128966298441e-07, -2.0339552537718157e-06, -2.0829362350364375e-06, -4.4085590026460445e-06,
    -1.9605192958496803e-06, -1.7565406766453256e-06, 6.078772814416235e-07, -9.031448744801164e-07,
    -3.943015741955049e-07, -1.6926215710344949e-06, 3.2021127321572933e-07, 5.538664025644679e-07,
    2.2845060639278682e-06, 1.0364063277189238e-06, 1.206914945463736e-06, -1.0002782685716046e-07,
    1.0800866440278558e-06, 8.628953074591864e-07, 1.873060434053278e-06, 5.280804498208742e-07,
    3.7872920549490725e-07, -9.819681110081513e-07, -1.7243588204984854e-07,
};

static const int64_t kGfHistory = 48000;
static const double kGfFloatTol = 1.0 / 16777216.0;  // 2^-24
static const double kGfDoubleTol = 1e-12;

static GenFilter* gf_new(const double (*sos)[5], uint32_t S, const double (*par)[5], uint32_t P, const double* fir,
                         uint32_t L) {
    GenFilter* f = static_cast<GenFilter*>(std::calloc(1, sizeof(GenFilter)));
    f->fs = kFs;
    for (uint32_t j = 0; j < S; ++j) std::memcpy(f->sos[j], sos[j], 5 * sizeof(double));
    for (uint32_t j = 0; j < P; ++j) std::memcpy(f->sos[S + j], par[j], 5 * sizeof(double));
    f->sections = S + P;
    f->parallel = P;
    for (uint32_t m = 0; m < L; ++m) f->fir[m] = fir[m];
    f->taps = L;
    return f;
}

// Double-double arithmetic: a value as an unevaluated sum hi + lo (two-sum and the fused multiply-add keep the error).
struct DD {
    double hi, lo;
};
static inline DD dd_sum(double a, double b) {
    const double s = a + b, bb = s - a;
    return {s, (a - (s - bb)) + (b - bb)};
}
static inline DD dd_add(DD a, DD b) {
    const DD s = dd_sum(a.hi, b.hi);
    const double e = s.lo + a.lo + b.lo, h = s.hi + e;
    return {h, e - (h - s.hi)};
}
static inline DD dd_mul(DD a, double b) {
    const double p = a.hi * b, e = std::fma(a.hi, b, -p) + a.lo * b, h = p + e;
    return {h, e - (h - p)};
}

// The reference filter: the same sections (transposed direct form II, the cascade, then the parallel group summed)
// and FIR, in double-double.
struct DdFilter {
    const GenFilter* f;
    std::vector<DD> st, hist;
    uint32_t pos = 0;
    explicit DdFilter(const GenFilter* g)
        : f(g), st(2 * static_cast<size_t>(g->sections) + 2, DD{0.0, 0.0}),
          hist(2 * static_cast<size_t>(g->taps) + 2, DD{0.0, 0.0}) {}
    DD section(uint32_t j, DD x) {
        const double* q = f->sos[j];
        DD* s = &st[2 * static_cast<size_t>(j)];
        const DD y = dd_add(dd_mul(x, q[0]), s[0]);
        s[0] = dd_add(dd_add(dd_mul(x, q[1]), dd_mul(y, -q[3])), s[1]);
        s[1] = dd_add(dd_mul(x, q[2]), dd_mul(y, -q[4]));
        return y;
    }
    double step(double in) {
        DD x = {in, 0.0};
        const uint32_t nc = f->sections - f->parallel;
        for (uint32_t j = 0; j < nc; ++j) x = section(j, x);
        if (f->parallel > 0) {
            DD sum = {0.0, 0.0};
            for (uint32_t j = nc; j < f->sections; ++j) sum = dd_add(sum, section(j, x));
            x = sum;
        }
        const uint32_t L = f->taps;
        if (L > 0) {
            pos = pos == 0 ? L - 1 : pos - 1;
            hist[pos] = x;
            hist[pos + L] = x;
            DD y = {0.0, 0.0};
            for (uint32_t m = 0; m < L; ++m) y = dd_add(y, dd_mul(hist[pos + m], f->fir[m]));
            x = y;
        }
        return x.hi + x.lo;
    }
};

// The reference's output for frames [from, to) of a waveform x(n), the filter started kGfHistory frames earlier.
template <class X>
static std::vector<double> gf_reference(const GenFilter* f, X x, int64_t from, int64_t to) {
    DdFilter d(f);
    for (int64_t n = from - kGfHistory; n < from; ++n) d.step(x(n));
    std::vector<double> y;
    y.reserve(static_cast<size_t>(to - from));
    for (int64_t n = from; n < to; ++n) y.push_back(d.step(x(n)));
    return y;
}

// A tone's or wave's 64-bit phase at any frame, also before its start (the phase runs on backwards).
static uint64_t gf_phase(const ToneState& t, int64_t n) {
    return t.phase0 + static_cast<uint64_t>(n - static_cast<int64_t>(t.index0)) * t.step;
}

// Re sum_k w_k c_k z^k, as the table's harmonic mode plays it (generator.cpp, harmonic_value).
static double gf_harmonics(const double* c, uint32_t n_coef, uint64_t P, uint64_t step) {
    const double f = static_cast<double>(step) / kTwoTo64;
    uint32_t K = n_coef;
    const double kmax = 0.45 / f;
    if (kmax < K) K = static_cast<uint32_t>(kmax);
    double zr, zi;
    nco_cos_sin_exact(P, &zr, &zi);
    double ar = 0.0, ai = 0.0;
    for (uint32_t k = K; k >= 1; --k) {
        double w = 1.0;
        const double fk = k * f;
        if (fk > 0.40) w = 0.5 + 0.5 * std::cos(kPiD * (fk - 0.40) / 0.05);
        const double cr = w * c[2 * (k - 1)], ci = w * c[2 * (k - 1) + 1];
        const double tr = ar * zr - ai * zi + cr, ti = ar * zi + ai * zr + ci;
        ar = tr;
        ai = ti;
    }
    return ar * zr - ai * zi;
}

static void gf_report(const char* kind, double out_err, double dbl_err) {
    char what[200];
    std::snprintf(what, sizeof(what), "%s: float32 output against the filtered steady state (largest, FS)", kind);
    check(what, out_err, 0.0, kGfFloatTol);
    if (dbl_err >= 0.0) {
        std::snprintf(what, sizeof(what), "%s: the value before rounding against it (largest)", kind);
        check(what, dbl_err, 0.0, kGfDoubleTol);
    }
}

static int64_t gf_mod(int64_t n, int64_t L) { return ((n % L) + L) % L; }

// A FIR of an even length that is not symmetric (plan Section 64): 256 taps decaying as 0.97^m, one of them negative,
// as an imported minimum-phase design might be.
static std::vector<double> gf_asym_fir() {
    std::vector<double> h(256);
    double sum = 0.0;
    for (size_t m = 0; m < h.size(); ++m) sum += h[m] = std::pow(0.97, static_cast<double>(m));
    h[3] = -0.4 * h[3];
    for (double& v : h) v /= sum;
    return h;
}

static void check_gen_filter_response() {
    std::printf("generator filter: the response H(f) of Eq. 86 against the impulse response\n");
    const std::vector<double> asym = gf_asym_fir();
    GenFilter* fl[5] = {gf_new(kGfSos, 3, nullptr, 0, nullptr, 0), gf_new(kGfSos, 2, kGfPar, 2, nullptr, 0),
                        gf_new(nullptr, 0, nullptr, 0, kGfFir, 255), gf_new(kGfSos, 3, kGfPar, 2, kGfFir, 255),
                        gf_new(nullptr, 0, nullptr, 0, asym.data(), 256)};
    const char* names[5] = {"sections (high-pass 20 Hz, peaking 1 kHz)", "a parallel group after the high-pass",
                            "a 255-tap FIR", "sections, a parallel group and an FIR",
                            "a 256-tap FIR that is not symmetric (plan Section 64)"};
    const double freqs[7] = {5.0, 20.0, 50.0, 1000.0, 3000.0, 15000.0, 23900.0};
    const uint32_t N = 60000;  // the slowest pole decays by 0.998999^60000 = e^-60
    for (int i = 0; i < 5; ++i) {
        DdFilter d(fl[i]);
        std::vector<double> h(N);
        for (uint32_t n = 0; n < N; ++n) h[n] = d.step(n == 0 ? 1.0 : 0.0);
        double worst = 0.0;
        for (double f : freqs) {
            const uint64_t step = nco_step(f, kFs);
            DD sr = {0.0, 0.0}, si = {0.0, 0.0};
            for (uint32_t n = 0; n < N; ++n) {
                const double a = nco_radians(static_cast<uint64_t>(n) * step);
                sr = dd_add(sr, DD{h[n] * std::cos(a), 0.0});
                si = dd_add(si, DD{-h[n] * std::sin(a), 0.0});
            }
            double re, im;
            gf_response_step(fl[i], step, &re, &im);
            worst = std::max(worst, std::hypot(re - (sr.hi + sr.lo), im - (si.hi + si.lo)));
        }
        char what[200];
        std::snprintf(what, sizeof(what), "H of %s against the DFT of its impulse response, 5 Hz to 23.9 kHz (largest)",
                      names[i]);
        check(what, worst, 0.0, kGfDoubleTol);
    }
    // At a bin of a period the two forms agree: k fs / n with n a power of two is exactly a 64-bit phase step.
    double worst = 0.0;
    for (uint64_t k : {1ull, 3ull, 700ull, 2047ull}) {
        double r1, i1, r2, i2;
        gf_response_bin(fl[3], k, 4096, &r1, &i1);
        gf_response_step(fl[3], k << 52, &r2, &i2);
        worst = std::max(worst, std::hypot(r1 - r2, i1 - i2));
    }
    check("H at the bins of a period of 4096 against H at the same phase steps (largest)", worst, 0.0, kGfDoubleTol);
    for (GenFilter* f : fl) std::free(f);
}

// A filtered wave keeps at most the 2047 harmonics harmonic_value plays a frame (performance_review.md, "Suggested
// optimizations", C13): at 21 Hz all 1028 below 0.45 fs (0.45 x 48 000 / 21 = 1028.6), at 1 Hz 2047 of 21 600, at
// 1e-5 Hz 2047 of 2.16e9 (which asked for 34.6 GB before), and at 1e-6 Hz, where 2.16e10 does not fit 32 bits, 2047.
static void check_gen_filter_wave_cap() {
    std::printf("generator filter: a filtered wave keeps at most the harmonics it plays\n");
    GenFilter* F = gf_new(kGfSos, 3, nullptr, 0, kGfFir, 255);
    for (const auto& c : {std::pair<double, uint32_t>{21.0, 1028}, {1.0, 2047}, {1e-5, 2047}, {1e-6, 2047}}) {
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_wave(&g, 1, WAVE_SQUARE, c.first, 0.5, 0.5, 0.0, 0, UINT64_MAX, 480);
        const char* why = gf_prepare(F, &g.src[0], 480);
        char what[96];
        std::snprintf(what, sizeof(what), "square at %g Hz: built, harmonics kept", c.first);
        check(what, why == nullptr ? static_cast<double>(g.src[0].n_coef) : -1.0, c.second, 0);
        gen_free(&g);
    }
    std::free(F);
}

static void check_gen_filter_exact() {
    std::printf("generator filter: every exact kind against the steady state of the filter (Eqs. 87 to 90)\n");
    GenFilter* F = gf_new(kGfSos, 3, nullptr, 0, kGfFir, 255);
    const int64_t W0 = kGfHistory, W1 = kGfHistory + 4800;
    // Tones, A |H| sin(phi + arg H): 50 Hz, near the high-pass, and 997 Hz, on the peaking section.
    for (double f : {50.0, 997.0}) {
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_tone(&g, 1, f, 0.5, 0.3, 0, UINT64_MAX, 480);
        Source& s = g.src[0];
        gf_attach_tone(&s.gf, F, s.tone.step, 480);
        const std::vector<float> out = render(&g, static_cast<uint32_t>(W1));
        const ToneState t = s.tone;
        const std::vector<double> ref =
            gf_reference(F, [&](int64_t n) { return 0.5 * std::sin(nco_radians(gf_phase(t, n))); }, W0, W1);
        double eo = 0.0, ed = 0.0;
        for (int64_t n = W0; n < W1; ++n) {
            eo = std::max(eo, std::fabs(out[n] - ref[n - W0]));
            ed = std::max(ed, std::fabs(0.5 * gf_tone_sin(&s.gf, static_cast<uint64_t>(n), gf_phase(t, n), t.step) -
                                        ref[n - W0]));
        }
        char kind[64];
        std::snprintf(kind, sizeof(kind), "tone %g Hz", f);
        gf_report(kind, eo, ed);
        gen_free(&g);
    }
    // A stepped sine: each step with |H(f_k)|, arg H(f_k) in its measuring window, and the pilot filtered as a periodic
    // sequence of its own length.
    {
        Generator g;
        gen_init(&g, 1, kFs);
        const double fr[3] = {100.0, 1000.0, 5000.0};
        gen_add_stepped_sine(&g, 1, fr, 3, 0.5, 9600, 4800, 240, 480, 0);
        Source& s = g.src[0];
        s.seed = 0x3eda12u;
        s.steps->pilot = 2048;
        s.steps->prelude = 2048 + 480;
        const char* why = gf_prepare(F, &s, 480);
        check("stepped sine: built with the filter (1 = yes)", why == nullptr && s.gf.steps != nullptr, 1, 0);
        const StepSchedule st = *s.steps;
        const std::vector<float> out = render(&g, static_cast<uint32_t>(st.prelude + st.begin[st.n]));
        double eo = 0.0, ed = 0.0;
        for (uint32_t k = 0; k < st.n; ++k) {
            double fk;
            uint64_t step, start, w0, wn;
            gen_step_info(&g, 0, k, &fk, &step, &start, &w0, &wn);
            const int64_t a = static_cast<int64_t>(w0), b = a + static_cast<int64_t>(wn), s0 = static_cast<int64_t>(start);
            const auto x = [&](int64_t n) { return 0.5 * std::sin(nco_radians(static_cast<uint64_t>(n - s0) * step)); };
            const std::vector<double> ref = gf_reference(F, x, a, b);
            for (int64_t n = a; n < b; ++n) {
                eo = std::max(eo, std::fabs(out[n] - ref[n - a]));
                ed = std::max(ed, std::fabs(0.5 * gf_step_sin(&s.gf, k, static_cast<uint64_t>(n - s0) * step) - ref[n - a]));
            }
        }
        gf_report("stepped sine, three steps in their measuring windows", eo, ed);
        const int64_t P = static_cast<int64_t>(st.pilot);
        const auto p = [&](int64_t n) {
            const int64_t rel = gf_mod(n, P), edge = std::min(rel, P - 1 - rel);
            const double fade = edge < static_cast<int64_t>(st.ramp)
                                    ? 0.5 - 0.5 * std::cos(kPiD * static_cast<double>(edge) / st.ramp) : 1.0;
            return 0.5 * fade * gen_noise_value(&s, static_cast<uint64_t>(rel)) / std::sqrt(3.0);
        };
        const std::vector<double> ref = gf_reference(F, p, 0, P);
        eo = ed = 0.0;
        for (int64_t n = 0; n < P; ++n) {
            eo = std::max(eo, std::fabs(out[n] - ref[n]));
            ed = std::max(ed, std::fabs(0.5 * gf_pilot_value(&s.gf, static_cast<uint64_t>(n)) - ref[n]));
        }
        gf_report("stepped sine's pilot, against the filter's periodic steady state", eo, ed);
        gen_free(&g);
    }
    // Waves by harmonic synthesis, C_k H(k f) (Eqs. 88, 89): the reference filters the same wave synthesised with
    // H = 1 (which the next check compares with the band-limited wave).
    {
        struct Shape {
            WaveShape shape;
            double duty;
            const char* name;
        };
        const Shape shapes[5] = {{WAVE_SQUARE, 0.5, "square"}, {WAVE_SQUARE, 0.3, "pulse, duty 0.3"},
                                 {WAVE_TRIANGLE, 0.5, "triangle"}, {WAVE_TRIANGLE, 0.3, "triangle, symmetry 0.3"},
                                 {WAVE_SAWTOOTH, 0.5, "sawtooth"}};
        GenFilter* I = gf_new(nullptr, 0, nullptr, 0, nullptr, 0);
        bool harmonic = true;
        for (const Shape& sh : shapes) {
            Generator g;
            gen_init(&g, 1, kFs);
            gen_add_wave(&g, 1, sh.shape, 437.0, 0.4, sh.duty, 0.7, 0, UINT64_MAX, 480);
            gen_add_wave(&g, 0, sh.shape, 437.0, 0.4, sh.duty, 0.7, 0, UINT64_MAX, 480);  // H = 1, not played
            gf_prepare(F, &g.src[0], 480);
            gf_prepare(I, &g.src[1], 480);
            harmonic = harmonic && g.src[0].kind == SRC_TABLE && g.src[0].table_play == TABLE_HARMONIC;
            const std::vector<float> out = render(&g, static_cast<uint32_t>(W1));
            const Source& a = g.src[0];
            const Source& u = g.src[1];
            const std::vector<double> ref = gf_reference(
                F, [&](int64_t n) { return gf_harmonics(u.coef, u.n_coef, gf_phase(u.tone, n), u.tone.step); }, W0, W1);
            double eo = 0.0, ed = 0.0;
            for (int64_t n = W0; n < W1; ++n) {
                eo = std::max(eo, std::fabs(out[n] - ref[n - W0]));
                ed = std::max(ed, std::fabs(gf_harmonics(a.coef, a.n_coef, gf_phase(a.tone, n), a.tone.step) - ref[n - W0]));
            }
            char kind[96];
            std::snprintf(kind, sizeof(kind), "wave 437 Hz, %s", sh.name);
            gf_report(kind, eo, ed);
            gen_free(&g);
        }
        check("filtered waves play as the table's harmonic mode (1 = yes)", harmonic, 1, 0);
        // H = 1 against the band-limited edges: 500 Hz (a period of 96 frames), 100 periods, the DFT at each harmonic
        // below 0.40 fs. The edges' kernel has a passband to about 0.40 fs and a stopband at -140 dB (generator.cpp):
        // its ripple, 1e-7 of a harmonic by that design, times the largest harmonic (4 A / pi = 0.51 FS), and the
        // aliases at -140 dB, which fall on the harmonics' bins at fs = 96 f, stay below 1e-7 FS.
        for (const Shape& sh : shapes) {
            Generator g;
            gen_init(&g, 2, kFs);
            gen_add_wave(&g, 1, sh.shape, 500.0, 0.4, sh.duty, 0.7, 0, UINT64_MAX, 0);
            gen_add_wave(&g, 2, sh.shape, 500.0, 0.4, sh.duty, 0.7, 0, UINT64_MAX, 0);
            gf_prepare(I, &g.src[0], 0);
            const uint32_t N = 9600;
            const std::vector<float> out = render(&g, 2 * N);
            gen_free(&g);
            std::vector<double> xa(N), xb(N), Xa(N + 2), Xb(N + 2), work(N);
            for (uint32_t i = 0; i < N; ++i) {
                xa[i] = out[2 * (N + i)];
                xb[i] = out[2 * (N + i) + 1];
            }
            FftRealD* p = fft_reald_create(N);
            fft_reald_forward(p, xa.data(), Xa.data(), work.data());
            fft_reald_forward(p, xb.data(), Xb.data(), work.data());
            fft_reald_destroy(p);
            double worst = 0.0;
            for (uint32_t h = 1; 500.0 * h < 0.40 * kFs; ++h) {
                const uint32_t k = 100 * h;
                worst = std::max(worst, std::hypot(Xa[2 * k] - Xb[2 * k], Xa[2 * k + 1] - Xb[2 * k + 1]) * 2.0 / N);
            }
            char what[160];
            std::snprintf(what, sizeof(what),
                          "%s, H = 1: harmonics below 0.40 fs against the band-limited wave (largest, FS)", sh.name);
            check(what, worst, 0.0, 1e-7);
        }
        std::free(I);
    }
    // DC times H(0), through a filter without the high-pass (which would make it 0): a shelf and an inverting section,
    // H(0) about -2.
    {
        GenFilter* Fdc = gf_new(kGfDc, 2, kGfPar, 2, kGfFir, 255);
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_dc(&g, 1, 0.3, 0, UINT64_MAX, 480);
        gf_prepare(Fdc, &g.src[0], 480);
        const std::vector<float> out = render(&g, static_cast<uint32_t>(W1));
        const std::vector<double> ref = gf_reference(Fdc, [](int64_t) { return 0.3; }, W0, W1);
        double eo = 0.0, ed = 0.0;
        for (int64_t n = W0; n < W1; ++n) {
            eo = std::max(eo, std::fabs(out[n] - ref[n - W0]));
            ed = std::max(ed, std::fabs(0.3 * gf_dc_gain(&g.src[0].gf, static_cast<uint64_t>(n)) - ref[n - W0]));
        }
        gf_report("DC times H(0)", eo, ed);
        gen_free(&g);
        std::free(Fdc);
    }
    // Tables played frame by frame, filtered circularly (Eq. 90): a periodic noise, a multitone, an MLS of odd length.
    for (int kind = 0; kind < 3; ++kind) {
        Generator g;
        gen_init(&g, 1, kFs);
        const double tf[4] = {100.0, 1000.0, 5000.0, 15000.0}, ta[4] = {0.1, 0.1, 0.1, 0.1};
        for (uint32_t mask : {1u, 0u}) {  // the filtered table, then an unfiltered copy that is not played
            if (kind == 0) gen_add_periodic_noise(&g, mask, 4096, false, 20.0, 20000.0, 0.2, 7, 0, UINT64_MAX, 480);
            if (kind == 1)
                gen_add_multitone(&g, mask, 8192, tf, ta, 4, PHASES_SCHROEDER, 0, 0, UINT64_MAX, 480, nullptr);
            if (kind == 2) gen_add_mls(&g, mask, 9, 0.25, 0, UINT64_MAX, 480);
        }
        const Source& u = g.src[1];
        const int64_t L = u.table_len;
        std::vector<double> in(static_cast<size_t>(L)), circ(static_cast<size_t>(L));
        for (int64_t m = 0; m < L; ++m) in[m] = u.amplitude * static_cast<double>(u.table[m]);
        gf_filter_periodic(F, in.data(), static_cast<uint32_t>(L), circ.data());
        gf_prepare(F, &g.src[0], 480);
        const int64_t w1 = W0 + std::max<int64_t>(4800, L);
        const std::vector<float> out = render(&g, static_cast<uint32_t>(w1));
        const std::vector<double> ref = gf_reference(F, [&](int64_t n) { return in[gf_mod(n, L)]; }, W0, w1);
        double eo = 0.0, ed = 0.0;
        for (int64_t n = W0; n < w1; ++n) {
            eo = std::max(eo, std::fabs(out[n] - ref[n - W0]));
            ed = std::max(ed, std::fabs(circ[gf_mod(n, L)] - ref[n - W0]));
        }
        const char* names[3] = {"periodic noise, 4096 frames", "multitone, 8192 frames", "MLS of order 9, 511 frames"};
        gf_report(names[kind], eo, ed);
        gen_free(&g);
    }
    std::free(F);
}

// The streaming filter over blocks (plan Section 71). A stream run a block at a time gives exactly the values it gives
// one frame at a time, however the frames are cut and across its history's move to the buffer's start (every output
// adds its terms in tap order); and gf_stream_block gives, frame for frame, what the per-frame formula of plan Section 31
// gives: the new filter, the cross-fade from the old one over its frames, and after the source's end the free response,
// exact for d frames and faded over r, d counting the old filter's taps on the frames inside the cross-fade. The
// formula is written out here again, on streams run one frame at a time, as the reference.
static void ref_tail(const GfSource& f, uint64_t* exact, uint64_t* fade) {
    uint64_t d = 0;
    bool iir = false;
    const GfStream* run[2] = {f.stream, f.fade_frames != 0 ? f.fading : nullptr};
    for (const GfStream* st : run) {
        if (st == nullptr) continue;
        if (st->taps > 0 && st->taps - 1u > d) d = st->taps - 1u;
        iir = iir || st->sections > 0;
    }
    *exact = d + (iir ? f.hold : 0);
    *fade = iir ? f.ramp : 0;
}

static double ref_stream_value(GfSource& f, uint64_t end, uint64_t n, double x) {
    double y = f.stream != nullptr ? gf_stream_run(f.stream, x) : x;
    if (f.fade_frames != 0) {
        const uint64_t u = n - f.fade_start;
        if (u < f.fade_frames) {
            const double y0 = f.fading != nullptr ? gf_stream_run(f.fading, x) : x;
            const double w = 0.5 - 0.5 * std::cos(kPiD * static_cast<double>(u) / f.fade_frames);
            y = y0 + w * (y - y0);
        } else {
            f.fade_frames = 0;
        }
    }
    if (n >= end) {
        if (f.cut) return 0.0;
        uint64_t d, r;
        ref_tail(f, &d, &r);
        const uint64_t after = n - end;
        if (after >= d) {
            if (after - d >= r) return 0.0;
            y *= 0.5 + 0.5 * std::cos(kPiD * static_cast<double>(after - d) / static_cast<double>(r));
        }
    }
    return y;
}

static void check_gen_filter_blocks() {
    std::printf("generator filter: the streaming filter over blocks against frame by frame (plan Section 71)\n");
    const std::vector<double> asym = gf_asym_fir();
    GenFilter* Fa = gf_new(kGfSos, 3, kGfPar, 2, asym.data(), 256);  // the new filter: sections, parallel group, FIR
    std::vector<double> long_fir(600);
    for (size_t m = 0; m < long_fir.size(); ++m) long_fir[m] = std::cos(0.37 * static_cast<double>(m)) / 600.0;
    GenFilter* Fb = gf_new(kGfSos, 2, nullptr, 0, long_fir.data(), 600);  // the old one, a longer FIR
    const uint32_t N = 30000;  // past the history's room (kGfHistoryRoom) more than once
    std::vector<double> x(N);
    uint64_t r = 7;
    for (uint32_t n = 0; n < N; ++n) {
        r = r * 6364136223846793005ULL + 1442695040888963407ULL;
        x[n] = static_cast<double>(r >> 11) / 9007199254740992.0 - 0.5;
    }
    const uint32_t cuts[] = {1, 7, 31, 32, 33, 255, 256, 257, 1000, 8192, 8193};
    {
        GfStream* one = gf_stream_new(Fa);
        GfStream* blk = gf_stream_new(Fa);
        std::vector<double> y1(N), y2(N);
        for (uint32_t n = 0; n < N; ++n) y1[n] = gf_stream_run(one, x[n]);
        for (uint32_t done = 0, c = 0; done < N; ++c) {
            const uint32_t m = std::min(cuts[c % 11], N - done);
            gf_stream_run_block(blk, x.data() + done, y2.data() + done, m);
            done += m;
        }
        uint32_t differ = 0;
        for (uint32_t n = 0; n < N; ++n) differ += y1[n] != y2[n];
        check("a stream run a block at a time (1 to 8193 frames) against one frame at a time: frames that differ",
              differ, 0, 0);
        std::free(one);
        std::free(blk);
    }
    // The cross-fade from the old filter over 4800 frames from frame 0, and the source's end after it (frame 20480)
    // or inside it (frame 2000, where the old filter's 599 taps count in the tail's exact part).
    for (const uint64_t end : {uint64_t(20480), uint64_t(2000)}) {
        GfSource fr{}, fb{};
        for (GfSource* f : {&fr, &fb}) {
            f->stream = gf_stream_new(Fa);
            f->fading = gf_stream_new(Fb);
            f->fade_start = 0;
            f->fade_frames = 4800;
            f->ramp = 4800;
        }
        Source src{};
        src.kind = SRC_NOISE;
        src.start_index = 0;
        src.stop_index = end;  // input_end: the stop index plus the ramp, 0 frames here
        src.ramp_frames = 0;
        std::vector<double> yr(N), yb(N);
        for (uint32_t n = 0; n < N; ++n) yr[n] = ref_stream_value(fr, end, n, x[n]);
        for (uint32_t done = 0, c = 0; done < N; ++c) {
            const uint32_t m = std::min(cuts[c % 11], N - done);
            gf_stream_block(&fb, &src, done, m, x.data() + done, yb.data() + done);
            done += m;
        }
        uint32_t differ = 0, zeros = 0;
        for (uint32_t n = 0; n < N; ++n) {
            differ += yr[n] != yb[n];
            zeros += yb[n] == 0.0;
        }
        char what[200];
        std::snprintf(what, sizeof(what), "gf_stream_block (cut into 1 to 8193 frames), end at frame %u, against the "
                      "per-frame formula: frames that differ", static_cast<unsigned>(end));
        check(what, differ, 0, 0);
        std::snprintf(what, sizeof(what), "  the same: the cross-fade over in both (fade_frames 0)");
        check(what, fr.fade_frames + fb.fade_frames, 0, 0);
        std::snprintf(what, sizeof(what), "  the same: frames silent after the tail (at least the last 1000, 1 = yes)");
        check(what, zeros >= 1000 && yb[N - 1] == 0.0, 1, 0);
        gf_source_free(&fr);
        gf_source_free(&fb);
    }
    std::free(Fa);
    std::free(Fb);
}

static void check_gen_filter_streaming() {
    std::printf("generator filter: the streaming kinds against an offline filter\n");
    GenFilter* F = gf_new(kGfSos, 3, kGfPar, 2, kGfFir, 255);  // the cascade, a parallel group and the FIR
    // White noise from zero state at its start.
    {
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_noise(&g, 1, 0.1, 3, false, 0, UINT64_MAX, 0);
        const char* why = gf_prepare(F, &g.src[0], 480);
        check("white noise: given a stream (1 = yes)", why == nullptr && g.src[0].gf.stream != nullptr, 1, 0);
        const uint32_t N = 20000;
        const std::vector<float> out = render(&g, N);
        DdFilter d(F);
        GfStream* s = gf_stream_new(F);
        double eo = 0.0, ed = 0.0;
        for (uint32_t n = 0; n < N; ++n) {
            const double x = 0.1 * gen_noise_value(&g.src[0], n);
            const double r = d.step(x);
            eo = std::max(eo, std::fabs(out[n] - r));
            ed = std::max(ed, std::fabs(gf_stream_run(s, x) - r));
        }
        std::free(s);
        check("white noise: float32 output against the offline filter (largest, FS)", eo, 0.0, kGfFloatTol);
        check("white noise: the streaming filter in double against it (largest)", ed, 0.0, kGfDoubleTol);
        gen_free(&g);
    }
    // White noise through a FIR of an even length that is not symmetric (plan Section 64), the vector sum's path
    {
        const std::vector<double> asym = gf_asym_fir();
        GenFilter* Fa = gf_new(kGfSos, 3, nullptr, 0, asym.data(), 256);
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_noise(&g, 1, 0.1, 5, false, 0, UINT64_MAX, 0);
        const char* why = gf_prepare(Fa, &g.src[0], 480);
        check("white noise, 256 taps not symmetric: given a stream (1 = yes)",
              why == nullptr && g.src[0].gf.stream != nullptr, 1, 0);
        const uint32_t N = 20000;
        const std::vector<float> out = render(&g, N);
        DdFilter d(Fa);
        GfStream* s = gf_stream_new(Fa);
        double eo = 0.0, ed = 0.0;
        for (uint32_t n = 0; n < N; ++n) {
            const double x = 0.1 * gen_noise_value(&g.src[0], n);
            const double r = d.step(x);
            eo = std::max(eo, std::fabs(out[n] - r));
            ed = std::max(ed, std::fabs(gf_stream_run(s, x) - r));
        }
        std::free(s);
        check("white noise, 256 taps not symmetric: float32 output against the offline filter (largest, FS)", eo, 0.0,
              kGfFloatTol);
        check("white noise, 256 taps not symmetric: the streaming filter in double against it (largest)", ed, 0.0,
              kGfDoubleTol);
        gen_free(&g);
        std::free(Fa);
    }
    // A sweep, and the filter's free response after its end: exact for the FIR's length, then faded over the ramp.
    {
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_sweep(&g, 1, SWEEP_EXPONENTIAL, 20.0, 20000.0, 24000, 0.5, 0, 0, 0);
        gf_prepare(F, &g.src[0], 480);
        const SweepState sw = g.src[0].sweep;
        const uint64_t E = sw.frames, D = F->taps - 1, R = 480;
        check("sweep: frames it plays on after its end (FIR length - 1 + ramp)",
              static_cast<double>(gf_tail_frames(&g.src[0].gf)), static_cast<double>(D + R), 0);
        const uint32_t N = static_cast<uint32_t>(E + D + R + 480);
        const std::vector<float> out = render(&g, N);
        DdFilter d(F);
        double eo = 0.0, after = 0.0;
        for (uint32_t n = 0; n < N; ++n) {
            const double x = n < E ? 0.5 * std::sin(gen_sweep_phase(&sw, n / static_cast<double>(kFs), kFs)) : 0.0;
            double r = d.step(x);
            if (n >= E + D) r *= n - E - D < R ? 0.5 + 0.5 * std::cos(kPiD * static_cast<double>(n - E - D) / R) : 0.0;
            eo = std::max(eo, std::fabs(out[n] - r));
            if (n >= E + D + R) after = std::max(after, std::fabs(static_cast<double>(out[n])));
        }
        check("sweep: float32 output against the offline filter, its free response and fade included (largest, FS)",
              eo, 0.0, kGfFloatTol);
        check("sweep: silent after the fade (largest, FS)", after, 0.0, 0.0);
        gen_free(&g);
    }
    std::free(F);
}

// Render blocks of 480 frames through the command queue, as output_render does.
static void gf_blocks(GenCommandQueue* q, Generator* g, uint64_t* n, uint32_t blocks, std::vector<float>* out) {
    std::vector<float> buf(480 * g->channels);
    for (uint32_t b = 0; b < blocks; ++b) {
        gen_commands_apply(q, g, *n);
        gen_render(g, *n, 480, buf.data());
        out->insert(out->end(), buf.begin(), buf.end());
        *n += 480;
        gen_commands_reclaim(q);
    }
}

static double gf_largest_step(const std::vector<float>& x, size_t from, size_t to) {
    double m = 0.0;
    for (size_t i = from + 1; i < to; ++i) m = std::max(m, std::fabs(static_cast<double>(x[i]) - x[i - 1]));
    return m;
}

static void check_gen_filter_changes() {
    std::printf("generator filter: changes while a source plays\n");
    const uint32_t R = 480;
    GenFilter* F = gf_new(kGfSos, 3, nullptr, 0, kGfFir, 255);
    GenFilter* F2 = gf_new(kGfSos, 2, kGfPar, 2, nullptr, 0);
    // The bound on a step of A m(n) sin(theta(n) + a(n)) while m and a move by a raised cosine over R frames, whose
    // slope is at most pi / (2 R) per frame: A [|m1 - m0| pi / (2R) + max(m0, m1) (2 pi f / fs + |a1 - a0| pi / (2R))],
    // the unfiltered tone's own step A 2 pi f / fs scaled by the response, plus the move's; and 2^-24 for rounding.
    const auto bound = [&](double A, double f, double m0, double a0, double m1, double a1) {
        const double r = kPiD / (2.0 * R), da = std::fabs(std::remainder(a1 - a0, 2.0 * kPiD));
        return A * (std::fabs(m1 - m0) * r + std::max(m0, m1) * (2.0 * kPiD * f / kFs + da * r)) + kGfFloatTol;
    };
    const auto resp = [](const GenFilter* f, double hz, double* m, double* a) {
        double re = 1.0, im = 0.0;
        if (f != nullptr) gf_response_step(f, nco_step(hz, kFs), &re, &im);
        *m = std::hypot(re, im);
        *a = std::atan2(im, re);
    };
    // A filtered tone; its filter switched off, then its frequency changed as the controller changes it.
    {
        Generator g;
        gen_init(&g, 1, kFs);
        GenCommandQueue* q = new GenCommandQueue;
        gen_commands_init(q, R);
        GenCommand c = {};
        c.kind = GC_FILTER_SET;
        c.tone = 0;
        c.filter = gf_filter_copy(F);
        gen_commands_post(q, &c);
        GenCommand t = {GC_TONE_SET, 0, 1, 0, 1000.0, 0.5};
        gen_commands_post(q, &t);
        uint64_t n = 0;
        std::vector<float> x;
        gf_blocks(q, &g, &n, 100, &x);  // 48 000 frames
        const int si = q->source[0];
        check("tone started in a filtered slot plays through it (1 = yes)",
              si >= 0 && g.src[si].gf.exact == 1 && g.src[si].gf.filter == q->filter[0], 1, 0);
        double m0, a0, m1, a1;
        resp(F, 1000.0, &m0, &a0);
        resp(nullptr, 1000.0, &m1, &a1);
        GenCommand off = {};
        off.kind = GC_FILTER_SET;
        off.tone = 0;
        gen_commands_post(q, &off);
        gf_blocks(q, &g, &n, 10, &x);
        check("filter switched off: largest step across the move, against the bound", gf_largest_step(x, 47500, 49500),
              0.0, bound(0.5, 1000.0, m0, a0, m1, a1));
        const uint64_t step = nco_step(1000.0, kFs);
        double worst = 0.0;
        for (size_t i = 48000 + R; i < x.size(); ++i)
            worst = std::max(worst, std::fabs(x[i] - 0.5 * std::sin(nco_radians(static_cast<uint64_t>(i) * step))));
        check("filter switched off: after the ramp the tone is the unfiltered one (largest, FS)", worst, 0.0,
              kGfFloatTol);
        // filter on again, then a retune by gen_retune at a block's first index, as the controller's actuator does
        c.filter = gf_filter_copy(F);
        gen_commands_post(q, &c);
        gf_blocks(q, &g, &n, 20, &x);
        const size_t at = x.size();
        gen_retune(&g, q->source[0], 1200.0, 0.0, n);
        gf_blocks(q, &g, &n, 10, &x);
        resp(F, 1200.0, &m1, &a1);
        check("filtered tone retuned 1000 -> 1200 Hz: largest step across it, against the bound",
              gf_largest_step(x, at - 480, at + 2 * R), 0.0, bound(0.5, 1200.0, m0, a0, m1, a1));
        const int s2 = q->source[0];
        worst = 0.0;
        for (uint64_t i = n - 2400; i < n; ++i) {  // in the steady state again: A |H(1200)| sin(phi + arg H(1200))
            const double v = 0.5 * m1 * std::sin(nco_radians(gen_tone_phase(&g, s2, i)) + a1);
            worst = std::max(worst, std::fabs(x[i] - v));
        }
        check("filtered tone after the retune: the response at the new frequency (largest, FS)", worst, 0.0,
              kGfFloatTol);
        gen_commands_free(q);
        delete q;
        gen_free(&g);
    }
    // A streaming source: the old and the new filter side by side for the ramp, the new from zero state, cross-faded.
    {
        Generator g, staging;
        gen_init(&g, 1, kFs);
        gen_init(&staging, 1, kFs);
        GenCommandQueue* q = new GenCommandQueue;
        gen_commands_init(q, R);
        SourceRequest r = {};
        r.kind = SRK_WHITE_NOISE;
        r.channel_mask = 1;
        r.amplitude = 0.1;
        r.seed = 11;
        r.fade_s = -1.0;  // no ramp, so that the input is the noise itself
        Source s;
        double info;
        const char* why;
        gen_commands_build(&staging, &r, R, &s, &info, &why);
        gf_prepare(F, &s, R);
        GenCommand c = {};
        c.kind = GC_SOURCE_SET;
        c.tone = 0;
        c.source = s;
        gen_commands_post(q, &c);
        uint64_t n = 0;
        std::vector<float> x;
        gf_blocks(q, &g, &n, 50, &x);
        const uint64_t C = n;  // the change starts at this block
        GenCommand f = {};
        f.kind = GC_FILTER_SET;
        f.tone = kGfSourceSlot0;
        f.filter = gf_filter_copy(F2);
        f.stream = gf_stream_new(F2);
        gen_commands_post(q, &f);
        gf_blocks(q, &g, &n, 10, &x);
        const Source* played = &g.src[q->slot_source[0]];
        DdFilter da(F), db(F2);
        double worst = 0.0;
        for (uint64_t i = 0; i < n; ++i) {
            const double in = 0.1 * gen_noise_value(played, i);
            const double ya = da.step(in);
            double y = ya;
            if (i >= C) {
                const double yb = db.step(in), u = static_cast<double>(i - C);
                y = i - C < R ? ya + (0.5 - 0.5 * std::cos(kPiD * u / R)) * (yb - ya) : yb;
            }
            worst = std::max(worst, std::fabs(x[i] - y));
        }
        check("white noise, filter changed: output against the two offline filters cross-faded (largest, FS)", worst,
              0.0, kGfFloatTol);
        check("white noise, filter changed: the old filter handed back after the cross-fade (1 = yes)",
              played->gf.fading == nullptr && played->gf.fade_frames == 0, 1, 0);
        gen_commands_free(q);
        delete q;
        gen_free(&g);
        gen_free(&staging);
    }
    // DC: H(0), about -2 (phase pi), moves to 1 over the ramp when the filter is switched off; its value m cos(a)
    // passes through 0 on the way.
    {
        GenFilter* Fdc = gf_new(kGfDc, 2, kGfPar, 2, kGfFir, 255);
        Generator g, staging;
        gen_init(&g, 1, kFs);
        gen_init(&staging, 1, kFs);
        GenCommandQueue* q = new GenCommandQueue;
        gen_commands_init(q, R);
        SourceRequest r = {};
        r.kind = SRK_DC;
        r.channel_mask = 1;
        r.amplitude = 0.3;
        Source s;
        double info;
        const char* why;
        gen_commands_build(&staging, &r, R, &s, &info, &why);
        gf_prepare(Fdc, &s, R);
        GenCommand c = {};
        c.kind = GC_SOURCE_SET;
        c.tone = 1;
        c.source = s;
        gen_commands_post(q, &c);
        GenCommand f = {};
        f.kind = GC_FILTER_SET;
        f.tone = kGfSourceSlot0 + 1;
        f.filter = gf_filter_copy(Fdc);
        gen_commands_post(q, &f);
        uint64_t n = 0;
        std::vector<float> x;
        gf_blocks(q, &g, &n, 10, &x);
        double re, im;
        gf_response_step(Fdc, 0, &re, &im);
        check("DC: the value through the filter, 0.3 H(0) (FS)", x.back(), 0.3 * re, kGfFloatTol);
        f.filter = nullptr;
        gen_commands_post(q, &f);
        const size_t at = x.size();
        gf_blocks(q, &g, &n, 10, &x);
        // |d(m cos a)| <= |dm| + m |da|, each move at most pi / (2R) of its whole change per frame
        const double r0 = kPiD / (2.0 * R), m0 = std::hypot(re, im), da = std::fabs(std::atan2(im, re));
        check("DC, filter switched off: largest step, against 0.3 (|m1 - m0| + max(m) |a1 - a0|) pi / (2R)",
              gf_largest_step(x, at - 2, at + R + 2), 0.0,
              0.3 * (std::fabs(1.0 - m0) + std::max(1.0, m0) * da) * r0 + kGfFloatTol);
        check("DC, filter switched off: the value after the ramp (FS)", x.back(), 0.3, kGfFloatTol);
        gen_commands_free(q);
        delete q;
        gen_free(&g);
        gen_free(&staging);
        std::free(Fdc);
    }
    std::free(F);
    std::free(F2);
}

// The FRA's swept and periodic runs through the filter of its slot (interfaces.md, Section 25.3), each excitation built
// as prepare_sweep in fra_run.cpp builds it (-12 dBFS, 20 Hz to 20 kHz, ramps of 5 ms) and filtered as fra_start filters
// it (the streaming filter, gf_prepare_stream), through a loopback stand-in: the input is the output, recorded for the
// excitation and 0.5 s after it. Without a recorded reference input the run divides by the rendered output, or, with a
// filter on the slot, by the excitation that fra_excitation_reference renders without the filter. For the sweeps
// fra_sweep_deconvolve gives the impulse response from the whole record; for the periodic excitations (one lead-in
// period and seven averaged, as run_periodic reads them) fra_periodic_deconvolve gives it from the means of periods 1
// to 7, on the period's own bins. Its DFT is compared, bin by bin from 100 Hz to 10 kHz, with H of the filter (Eq. 86),
// or with 1 without a filter. Only bins where the reference holds at least 1e-4 of its largest power are compared:
// there the deconvolution's regularisation (1e-8 of that power, fra.cpp) shrinks the response by at most 1e-4, and the
// tolerance is twice that for the float32 rounding of the reference and the response.
static int fra_excitation(Generator* st, int method, uint64_t* length) {
    const double amplitude = std::pow(10.0, -12.0 / 20.0);
    int n = -1;
    if (method < 2) {
        const SweepKind kind = method == 0 ? SWEEP_SYNCHRONIZED : SWEEP_LINEAR;
        n = gen_add_sweep(st, 1, kind, 20.0, 20000.0, kFs, amplitude, kFs / 50, 0, 0);  // 1 s, fades of 20 ms
        *length = st->src[n].sweep.frames;
    } else {
        const uint32_t period = method == 2 ? 4096u : 4095u;  // order 12; a lead-in period and 7 averaged
        *length = 8ull * period;
    }
    const uint32_t ramp = static_cast<uint32_t>(std::min<uint64_t>(kFs / 200, *length / 4));
    // the periodic excitations ramp out after their last period, as prepare_sweep plays them
    if (method == 2) n = gen_add_periodic_noise(st, 1, 4096, false, 20.0, 20000.0, 1.0, 1, 0, *length, ramp, false);
    if (method == 3) n = gen_add_mls(st, 1, 12, amplitude, 0, *length, ramp);
    Source& s = st->src[n];
    s.ramp_frames = ramp;
    if (method == 2) {  // scaled to its peak, as prepare_sweep does
        FraSettings cfg = {};
        cfg.excitation = 2;
        double peak = 0.0, rms = 0.0;
        s.amplitude = fra_excitation_amplitude(cfg, &s, 4096, amplitude, &peak, &rms);
    }
    return n;
}

struct FraMeasure {
    double worst;   // largest relative error over the compared bins
    double at_1k;   // |H| measured at the compared bin nearest 1 kHz
    double h_1k;    // |H| expected there
    uint32_t bins;  // bins compared
};

// The periodic runs (run_periodic): the means of periods 1 .. 7 of `excitation` and `response` (a lead-in period
// before them), divided on the period's bins, compared with H of `expect` (null: 1) as fra_measure compares.
static FraMeasure fra_measure_periodic(const std::vector<float>& excitation, const std::vector<float>& response,
                                       uint32_t N, const GenFilter* expect) {
    const uint32_t P = 7;
    std::vector<double> xm(N, 0.0), ym(N, 0.0), ir(N), H(N + 2), X(N + 2), work(N);
    for (uint32_t p = 1; p <= P; ++p)
        for (uint32_t i = 0; i < N; ++i) {
            xm[i] += excitation[static_cast<size_t>(p) * N + i] / static_cast<double>(P);
            ym[i] += response[static_cast<size_t>(p) * N + i] / static_cast<double>(P);
        }
    fra_periodic_deconvolve(xm.data(), ym.data(), N, kFs, 20.0, 20000.0, ir.data());
    FftRealD* f = fft_reald_create(N);
    fft_reald_forward(f, ir.data(), H.data(), work.data());
    fft_reald_forward(f, xm.data(), X.data(), work.data());
    fft_reald_destroy(f);
    double xmax = 0.0;
    for (uint32_t k = 0; k <= N / 2; ++k) xmax = std::max(xmax, X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1]);
    FraMeasure m = {0.0, 0.0, 0.0, 0};
    double nearest = 1e300;
    for (uint32_t k = static_cast<uint32_t>(100.0 * N / kFs); k <= static_cast<uint32_t>(10000.0 * N / kFs); ++k) {
        if (X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1] < 1e-4 * xmax) continue;
        double tr = 1.0, ti = 0.0;
        if (expect != nullptr) gf_response_bin(expect, k, N, &tr, &ti);
        m.worst = std::max(m.worst, std::hypot(H[2 * k] - tr, H[2 * k + 1] - ti) / std::hypot(tr, ti));
        ++m.bins;
        const double d = std::fabs(static_cast<double>(k) * kFs / N - 1000.0);
        if (d < nearest) {
            nearest = d;
            m.at_1k = std::hypot(H[2 * k], H[2 * k + 1]);
            m.h_1k = std::hypot(tr, ti);
        }
    }
    return m;
}

// Deconvolve `response` by `excitation` (its frames, then zeros, as run_sweep places them) and compare with H of
// `expect` (null: 1). A periodic excitation (period > 0) goes to fra_measure_periodic.
static FraMeasure fra_measure(const std::vector<float>& excitation, const std::vector<float>& response, uint32_t record,
                              const GenFilter* expect, uint32_t period = 0) {
    if (period > 0) return fra_measure_periodic(excitation, response, period, expect);
    uint32_t nfft = 4;
    while (nfft < 2 * record) nfft *= 2;  // as prepare_sweep chooses it
    std::vector<float> reference(record, 0.0f);
    for (size_t i = 0; i < excitation.size() && i < record; ++i) reference[i] = excitation[i];
    std::vector<double> ir(nfft), H(nfft + 2), X(nfft + 2), xd(nfft, 0.0), work(nfft);
    fra_sweep_deconvolve(reference.data(), response.data(), record, kFs, 20.0, 20000.0, nfft, ir.data());
    for (uint32_t i = 0; i < record; ++i) xd[i] = reference[i];
    FftRealD* p = fft_reald_create(nfft);
    fft_reald_forward(p, ir.data(), H.data(), work.data());
    fft_reald_forward(p, xd.data(), X.data(), work.data());
    fft_reald_destroy(p);
    double xmax = 0.0;
    for (uint32_t k = 0; k <= nfft / 2; ++k) xmax = std::max(xmax, X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1]);
    FraMeasure m = {0.0, 0.0, 0.0, 0};
    double nearest = 1e300;
    for (uint32_t k = static_cast<uint32_t>(100.0 * nfft / kFs); k <= static_cast<uint32_t>(10000.0 * nfft / kFs); ++k) {
        if (X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1] < 1e-4 * xmax) continue;
        double tr = 1.0, ti = 0.0;
        if (expect != nullptr) gf_response_bin(expect, k, nfft, &tr, &ti);
        m.worst = std::max(m.worst, std::hypot(H[2 * k] - tr, H[2 * k + 1] - ti) / std::hypot(tr, ti));
        ++m.bins;
        const double d = std::fabs(static_cast<double>(k) * kFs / nfft - 1000.0);
        if (d < nearest) {
            nearest = d;
            m.at_1k = std::hypot(H[2 * k], H[2 * k + 1]);
            m.h_1k = std::hypot(tr, ti);
        }
    }
    return m;
}

static void check_fra_generator_filter() {
    std::printf("FRA through the filter of its slot: swept and periodic runs through a loopback\n");
    GenFilter* F = gf_new(kGfSos, 3, nullptr, 0, kGfFir, 255);
    const char* names[4] = {"synchronized sweep", "linear sweep", "periodic noise", "MLS"};
    for (int method = 0; method < 4; ++method) {
        for (int filtered = 0; filtered < 2; ++filtered) {
            Generator ref_g, out_g;  // two copies of the excitation: one for the reference, one played
            gen_init(&ref_g, 1, kFs);
            gen_init(&out_g, 1, kFs);
            uint64_t length = 0;
            fra_excitation(&ref_g, method, &length);
            fra_excitation(&out_g, method, &length);
            const uint32_t record = static_cast<uint32_t>(length) + kFs / 2;
            const uint32_t period = method == 2 ? 4096u : method == 3 ? 4095u : 0u;
            if (filtered) {  // as fra_start does for swept and periodic runs, the hold covering the recorded tail
                gf_prepare_stream(F, &out_g.src[0], 480);
                out_g.src[0].gf.hold = record - length;
            }
            const std::vector<float> played = render(&out_g, record);  // the output ring, and the loopback's input
            std::vector<float> excitation;
            fra_excitation_reference(ref_g.src[0], kFs, length, excitation);
            const std::vector<float> ring(played.begin(), played.begin() + static_cast<std::ptrdiff_t>(length));
            char what[200];
            if (!filtered) {
                double d = 0.0;
                for (uint64_t i = 0; i < length; ++i) d = std::max(d, std::fabs(static_cast<double>(excitation[i]) - played[i]));
                std::snprintf(what, sizeof(what),
                              "%s: the excitation rendered for the reference against the output without a filter "
                              "(largest, FS)", names[method]);
                check(what, d, 0.0, 0.0);
                const FraMeasure m = fra_measure(ring, played, record, nullptr, period);  // the output is the reference
                std::snprintf(what, sizeof(what), "%s, no filter: measured response against 1 over %u bins (largest relative)",
                              names[method], m.bins);
                check(what, m.worst, 0.0, 2e-4);
            } else {
                const FraMeasure m = fra_measure(excitation, played, record, F, period);
                std::snprintf(what, sizeof(what),
                              "%s, filter on the FRA's slot: measured response against H of the filter over %u bins "
                              "(largest relative)", names[method], m.bins);
                check(what, m.worst, 0.0, 2e-4);
                const FraMeasure old = fra_measure(ring, played, record, F, period);
                std::printf("  (%s: the output as the reference, as before, would measure |H| = %.6f near 1 kHz, where "
                            "the filter's is %.6f)\n", names[method], old.at_1k, old.h_1k);
                if (method >= 2) {  // the exact, circular filtering against the same reference: not a linear filtering
                    Generator ex_g;
                    gen_init(&ex_g, 1, kFs);
                    fra_excitation(&ex_g, method, &length);
                    gf_prepare(F, &ex_g.src[0], 480);
                    const std::vector<float> exact = render(&ex_g, record);
                    gen_free(&ex_g);
                    const FraMeasure e = fra_measure(excitation, exact, record, F, period);
                    std::printf("  (%s: played by the exact, circular filtering instead, the run would err by %.3g)\n",
                                names[method], e.worst);
                }
            }
            gen_free(&ref_g);
            gen_free(&out_g);
        }
    }
    std::free(F);
}

// ---- the FRA's replies --------------------------------------------------------------------------------------------
// A stream in heap memory, laid out as the engine lays one out in a mapping (core_checks.cpp's TestStream).
struct HeapStream {
    void* mem = nullptr;
    StreamViews v = {};
    explicit HeapStream(uint32_t rate, uint64_t capacity = uint64_t{1} << 17, uint32_t channels = 2) {
        const StreamLayout L = stream_layout(capacity, channels, 256);
        mem = ::operator new(static_cast<size_t>(L.total_bytes), std::align_val_t(4096));
        std::memset(mem, 0, static_cast<size_t>(L.total_bytes));
        stream_init(mem, L.total_bytes, 1, rate, channels, capacity, 480, 256, &v);
    }
    ~HeapStream() { ::operator delete(mem, std::align_val_t(4096)); }
    HeapStream(const HeapStream&) = delete;
    HeapStream& operator=(const HeapStream&) = delete;
};

// A text the FRA gives the gateway as a command's reply: it fits the reply's 63 characters (CommandRecord.reply,
// interfaces.md, Section 8.3) and is the one that names the cause.
static void check_fra_text(const char* what, const char* text, const char* expected) {
    const std::string shown = text != nullptr ? text : "(no refusal)";
    check((std::string(what) + ": \"" + shown + "\" fits a reply (1 = at most 63 characters)").c_str(),
          text != nullptr && std::strlen(text) <= 63 ? 1.0 : 0.0, 1.0, 0.0);
    check((std::string(what) + ": names its cause (1 = \"" + expected + "\")").c_str(),
          text != nullptr && std::strcmp(text, expected) == 0 ? 1.0 : 0.0, 1.0, 0.0);
}

// The FRA's refusals at the start (fra_start, fra_start_external) and a run's failure, each split by its cause and
// short enough for the reply, so that the FRA page shows them whole (ui_audit.md, FRA-4).
static void check_fra_replies() {
    std::printf("FRA replies: each fits the 63 characters of a reply and names its cause\n");
    HeapStream in(kFs), out(kFs), in44(44100), small(kFs, uint64_t{1} << 12), mid(kFs, uint64_t{1} << 16);
    HeapStream in1800(1800), out1800(1800);
    OutputCounters counters{};
    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, 0);
    const uint64_t search = 24000;
    // a stepped sine on output 1, response input 1, no reference input: valid as it is
    const FraSettings stepped = {100.0, 10000.0, -20.0, 0.07, 0.24, 20, 0, 0, -1, true, false, 0.0, 0.0, 0u, 0u, 0.0, 1u};
    // a logarithmic sweep of 2 s with a tail of 1 s
    FraSettings swept = stepped;
    swept.swept = true;
    swept.normalize = false;
    swept.sweep_s = 2.0;
    swept.tail_s = 1.0;
    swept.points = 1;
    const auto start = [&](const FraSettings& cfg, const StreamViews& input, const StreamViews& output,
                           uint32_t rate = kFs, double limit = 1.0, uint64_t frames = 24000) {
        Generator* g = new Generator;
        gen_init(g, output.ring.channels, rate);
        FraRun run;
        StreamViews i = input, o = output;
        const char* why = fra_start(run, cfg, *g, *q, i, o, counters, limit, frames, nullptr);
        gen_free(g);
        delete g;
        return why;
    };
    struct Case {
        const char* what;
        FraSettings cfg;
        const char* expected;
    };
    FraSettings c;
    std::vector<Case> cases;
    const auto add = [&](const char* what, const FraSettings& cfg, const char* expected) {
        cases.push_back({what, cfg, expected});
    };
    c = stepped; c.low_hz = 0.0; add("start at 0 Hz", c, "Start: above 0 Hz.");
    c = stepped; c.high_hz = 50.0; add("stop below the start", c, "Stop must be above start.");
    c = stepped; c.high_hz = 30000.0; add("stop at 30 kHz, 48 kHz rate", c, "Stop must be below Nyquist.");
    c = stepped; c.level_dbfs = -std::numeric_limits<double>::infinity();
    add("stimulus peak of minus infinity dBFS", c, "Stimulus level must be finite.");
    c = stepped; c.level_dbfs = 3.0; add("stimulus peak +3 dBFS", c, "Stimulus above the level limit.");
    c = stepped; c.output_mask = 4u; add("output 3 of 2", c, "Invalid stimulus outputs.");
    c = stepped; c.response = 5; add("response input 6 of 2", c, "No such response input.");
    c = stepped; c.reference = 5; add("reference input 6 of 2", c, "No such reference input.");
    c = stepped; c.reference = 0; add("reference input = response input", c, "Choose two different inputs.");
    c = stepped; c.points = 1; add("1 point", c, "Points: at least 2.");
    c = stepped; c.points = 4294967295; add("4294967295 points", c, "Too many points for the range.");
    c = stepped; c.settle_s = 0.004; add("settle 4 ms, under the 5 ms ramp", c, "Settle: at least 5 ms.");
    c = stepped; c.dwell_s = 0.0; add("dwell 0 s", c, "Minimum dwell: above 0 ms.");
    // Each step's dwell (framework_plan.md, Section 90, Eq. 335): 16 periods under 16 / 0.24 s = 66.7 Hz, the minimum
    // dwell above it.
    check("Eq. 335: a step at 10 Hz with a minimum of 0.24 s dwells 16 periods (s)", fra_step_dwell_s(0.24, 10.0), 1.6,
          1e-12);
    check("Eq. 335: a step at 66.67 Hz dwells the minimum, 16 periods there (s)", fra_step_dwell_s(0.24, 16.0 / 0.24),
          0.24, 1e-12);
    check("Eq. 335: a step at 10 kHz dwells the minimum (s)", fra_step_dwell_s(0.24, 10000.0), 0.24, 0);
    c = stepped; c.low_hz = 100.0; c.high_hz = 100.0001; c.points = 100;
    add("100 points between 100 and 100.0001 Hz", c, "Too many points for the range.");
    c = swept; c.tail_s = 0.0; add("sweep: tail 0 s", c, "Decay tail: above 0 s.");
    c = swept; c.high_hz = 100.0; add("sweep: 100 to 100 Hz", c, "Stop must be above start.");
    c = swept; c.excitation = 7; add("sweep: excitation 7", c, "Unknown excitation.");
    c = swept; c.excitation = 4; c.order = 3; add("MLS of order 3", c, "Sequence order: 4 to 19.");
    // fra_impulse_review.md, finding 5: order 20 never fits the impulse result; an MLS of order 4 is shorter than the gate
    c = swept; c.excitation = 2; c.order = 20; add("periodic white noise of order 20", c, "Sequence order: 4 to 19.");
    c = swept; c.excitation = 4; c.order = 4; add("MLS of order 4", c, "MLS order: 5 to 19.");
    // fra_impulse_review.md, finding 1: the excitation's margins beyond the analysis band, 0 to 4 octaves each
    c = swept; c.excite_below_oct = 4.01; add("sweep: 4.01 octaves below the band", c, "Excitation margins: 0 to 4 octaves.");
    c = swept; c.excite_above_oct = -0.5; add("sweep: -0.5 octaves above the band", c, "Excitation margins: 0 to 4 octaves.");
    c = swept; c.excitation = 4; c.order = 12; c.points = 65536; add("MLS averaged 65536 times", c, "Periods averaged: 1 to 65535.");
    c = swept; c.sweep_s = 0.0; add("sweep of 0 s", c, "Sweep: above 0 s.");
    c = swept; c.excitation = 4; c.order = 17; c.points = 8;  // a period of 131071 frames, an input ring of 131072
    add("MLS of order 17 into an input ring of 131072 frames", c, "Period too long for buffers.");
    c = swept; c.excitation = 2; c.order = 12; c.points = 4; c.level_rms = true; c.level_dbfs = -1.0;
    add("periodic white noise at an rms of -1 dBFS", c, "Peak above the level limit.");
    for (const Case& k : cases) check_fra_text(k.what, start(k.cfg, in.v, out.v), k.expected);
    check_fra_text("input at 44.1 kHz, output at 48 kHz", start(stepped, in44.v, out.v), "Input and output rates differ.");
    check_fra_text("search of 400000 frames and a tail of 3 s",
                   [&] { FraSettings t = swept; t.tail_s = 3.0; return start(t, in.v, out.v, kFs, 1.0, 400000); }(),
                   "Tail too long at this rate.");
    check_fra_text("sweep of 2 s into an input ring of 65536 frames", start(swept, mid.v, out.v),
                   "Sweep too long for the buffers.");
    check_fra_text("stepped sine with an input ring of 4096 frames", start(stepped, small.v, out.v),
                   "Buffers too short to align.");
    {
        FraSettings t = stepped;
        t.low_hz = 10.0;  // 16 periods of 10 Hz: a dwell of 1.6 s, 76800 frames
        check_fra_text("dwell of 1.6 s with an input ring of 65536 frames", start(t, mid.v, out.v),
                       "Dwell too long for the buffers.");
    }
    {
        FraSettings t = stepped;
        t.high_hz = 800.0;
        check_fra_text("normalized at 1 kHz at a rate of 1800 Hz", start(t, in1800.v, out1800.v, 1800),
                       "Rate too low to normalize.");
    }

    // The external trigger (fra_start_external).
    FraSettings ext = swept;
    ext.excitation = 6;
    ext.sweep_s = 5.0;  // the timeout
    ext.trigger_level = 0.1;
    const auto external = [&](const FraSettings& cfg, const StreamViews& input) {
        FraRun run;
        StreamViews i = input;
        return fra_start_external(run, cfg, i);
    };
    c = ext; c.sweep_s = 0.0; check_fra_text("external: timeout 0 s", external(c, in.v), "Trigger timeout: above 0 s.");
    c = ext; c.tail_s = 0.0; check_fra_text("external: tail 0 s", external(c, in.v), "Decay tail: above 0 s.");
    c = ext; c.trigger_level = 0.0; check_fra_text("external: trigger level 0", external(c, in.v),
                                                    "Trigger level: 1e-5 to 1 FS.");
    c = ext; c.low_hz = 0.0; check_fra_text("external: start at 0 Hz", external(c, in.v), "Start: above 0 Hz.");
    c = ext; c.high_hz = 100.0; check_fra_text("external: 100 to 100 Hz", external(c, in.v),
                                                "Stop must be above start.");
    c = ext; c.high_hz = 30000.0; check_fra_text("external: stop at 30 kHz", external(c, in.v),
                                                  "Stop must be below Nyquist.");
    c = ext; c.response = 5; check_fra_text("external: response input 6 of 2", external(c, in.v),
                                             "No such response input.");
    c = ext; c.reference = 5; check_fra_text("external: reference input 6 of 2", external(c, in.v),
                                              "No such reference input.");
    c = ext; c.reference = 0; check_fra_text("external: reference input = response input", external(c, in.v),
                                              "Choose two different inputs.");
    c = ext; c.tail_s = 2.0; check_fra_text("external: tail of 2 s into an input ring of 65536 frames", external(c, mid.v),
                                             "Tail too long for the buffers.");

    // A run that fails: the generator refuses the excitation (its start frame UINT64_MAX), and the run ends with
    // the text the gateway reads with the status.
    {
        Generator* g = new Generator;
        gen_init(g, 2, kFs);
        FraRun run;
        StreamViews i = in.v, o = out.v;
        const char* why = fra_start(run, stepped, *g, *q, i, o, counters, 1.0, search, nullptr);
        check("a valid stepped sine starts (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
        if (why == nullptr) {
            q->fra_start.store(UINT64_MAX, std::memory_order_relaxed);
            q->fra_ticket.store(run.id, std::memory_order_release);
            for (int k = 0; k < 300 && fra_active(run); ++k) std::this_thread::sleep_for(std::chrono::milliseconds(10));
            fra_poll(run, q, nullptr);
            check("  the generator refused it: the run failed (1 = yes)",
                  run.state.load() == FRA_FAILED ? 1.0 : 0.0, 1.0, 0.0);
            check_fra_text("  the run's end", run.message, "The generator could not start.");
        }
        gen_free(g);
        delete g;
    }
    delete q;
}

// ---- the FRA's delay alignment (framework_plan.md, Section 89) --------------------------------------------------

// A loop through a device, the check playing the render and the capture threads: the output ring filled from a
// generator, and the input ring, whose index runs kAhead frames ahead of the output's for the same instant (the streams'
// random offset). Input 0 holds `gain` times the output's channel 0 delayed by kDelay frames, plus Gaussian noise of
// rms `noise`; input 1 holds the output's channel 0 delayed by kDelay frames (a reference input).
struct FraLoop {
    static constexpr uint64_t kAhead = 5000, kDelay = 137, kSearch = 24000;
    HeapStream in{kFs, uint64_t{1} << 19}, out{kFs, uint64_t{1} << 19};
    Generator* play = new Generator;
    GenCommandQueue* q = new GenCommandQueue;
    OutputCounters counters{};
    std::vector<float> line;  // the output's channel 0 from index 0
    double gain = 0.5, noise = 0.0;
    uint64_t delay = kDelay;  // the path's delay in frames (a longer one for the search's checks, Section 89.8)
    uint64_t state = 0x2545F4914F6CDD1Dull;  // the noise's own generator: the other checks' sequences stay as they were
    // A device with a response of its own on input 0 (the automatic refinement's checks, plan Section 108.10): a
    // biquad b / a (a[0] = 1) before the gain, off unless `filtered`.
    bool filtered = false;
    double fb[3] = {1.0, 0.0, 0.0}, fa[3] = {1.0, 0.0, 0.0}, fz[2] = {0.0, 0.0};
    // the command thread's staging generator for the refinement's passes (fra_refine_poll)
    Generator* pass_staging = new Generator;
    FraLoop() {
        gen_init(play, 2, kFs);
        gen_init(pass_staging, 2, kFs);
        gen_commands_init(q, 0);
        const std::vector<float> zeros(2 * kAhead, 0.0f);
        ring_write(&in.v.ring, zeros.data(), kAhead);
    }
    ~FraLoop() {
        gen_commands_free(q);
        gen_free(play);
        gen_free(pass_staging);
        delete play;
        delete pass_staging;
        delete q;
    }
    FraLoop(const FraLoop&) = delete;
    FraLoop& operator=(const FraLoop&) = delete;
    double uniform() {  // xorshift64*, (0, 1)
        state ^= state >> 12;
        state ^= state << 25;
        state ^= state >> 27;
        return (static_cast<double>((state * 2685821657736338717ull) >> 11) + 0.5) * (1.0 / 9007199254740992.0);
    }
    double gaussian() { return std::sqrt(-2.0 * std::log(uniform())) * std::cos(2.0 * kPiD * uniform()); }
    // n frames more of both streams, in packets of 240 frames, the generator's queued changes applied at each
    void advance(uint64_t n) {
        std::vector<float> o(2 * 240), i(2 * 240);
        for (uint64_t done = 0; done < n;) {
            const uint32_t k = static_cast<uint32_t>(std::min<uint64_t>(240, n - done));
            const uint64_t first = ring_write_count(&out.v.ring);
            gen_commands_apply(q, play, first);
            gen_render(play, first, k, o.data());
            for (uint32_t f = 0; f < k; ++f) line.push_back(o[2 * f]);
            ring_write(&out.v.ring, o.data(), k);
            for (uint32_t f = 0; f < k; ++f) {
                const uint64_t m = first + f;  // this instant's output index; its input index is m + kAhead
                const double x = m >= delay ? line[m - delay] : 0.0;
                double d = x;
                if (filtered) {  // transposed direct form II
                    d = fb[0] * x + fz[0];
                    fz[0] = fb[1] * x - fa[1] * d + fz[1];
                    fz[1] = fb[2] * x - fa[2] * d;
                }
                i[2 * f] = static_cast<float>(gain * d + (noise > 0.0 ? noise * gaussian() : 0.0));
                i[2 * f + 1] = static_cast<float>(x);
            }
            ring_write(&in.v.ring, i.data(), k);
            done += k;
        }
    }
    // Both streams run until the run ends, at most 25 times faster than real time and at most 400000 frames past the
    // run's start: less than the rings hold, so that no frame the run reads is overwritten however late its worker reads
    // on a busy computer, and more than any run here needs. Then the run's worker is joined (waited for up to 30 s).
    void drive(FraRun& run) {
        const uint64_t from = ring_write_count(&out.v.ring);
        for (int k = 0; k < 2000 && fra_active(run) && ring_write_count(&out.v.ring) - from < 400000; ++k) {
            fra_refine_poll(run, *pass_staging, *q, nullptr);  // the command thread's part of a refinement pass
            advance(2400);
            std::this_thread::sleep_for(std::chrono::milliseconds(2));
        }
        for (int k = 0; k < 3000 && fra_active(run); ++k) std::this_thread::sleep_for(std::chrono::milliseconds(10));
        fra_poll(run, q, nullptr);
    }
    // A run (fra_start) on the streams `keys`, driven to its end; *first is the output index of its first frame.
    const char* stepped(FraRun& run, const FraSettings& cfg, const FraStreamKeys& keys, uint64_t* first) {
        Generator* staging = new Generator;
        gen_init(staging, 2, kFs);
        run.keys = keys;
        const char* why = fra_start(run, cfg, *staging, *q, in.v, out.v, counters, 1.0, kSearch, nullptr);
        gen_free(staging);
        delete staging;
        *first = ring_write_count(&out.v.ring);  // the generator applies the run's source at the next packet
        if (why == nullptr) drive(run);
        return why;
    }
    // The alignment alone (fra_align_start) of `seconds`, driven to its end.
    const char* align(FraRun& run, const FraSettings& cfg, double seconds, const FraStreamKeys& keys, uint64_t* first) {
        Generator* staging = new Generator;
        gen_init(staging, 2, kFs);
        run.keys = keys;
        const char* why = fra_align_start(run, cfg, seconds, *staging, *q, in.v, out.v, counters, 1.0, kSearch, nullptr);
        gen_free(staging);
        delete staging;
        *first = ring_write_count(&out.v.ring);
        if (why == nullptr) drive(run);
        return why;
    }
    double peak(uint64_t from, uint64_t to) const {  // the largest |output| over [from, to)
        double p = 0.0;
        for (uint64_t m = from; m < to && m < line.size(); ++m) p = std::max(p, std::fabs(static_cast<double>(line[m])));
        return p;
    }
    double rms(uint64_t from, uint64_t to) const {
        double s = 0.0;
        for (uint64_t m = from; m < to; ++m) s += static_cast<double>(line[m]) * line[m];
        return std::sqrt(s / static_cast<double>(to - from));
    }
};

// The table of a stepped run through the loop: every point at the device's gain (single channel: re the stimulus as
// played; two channels: re the reference input) and 0 degrees, the path's delay being removed by the alignment.
static void check_alignment_table(const char* label, const FraRun& run, double gain) {
    double worst_db = 0.0, worst_deg = 0.0;
    for (const auto& c : run.table) {
        worst_db = std::max(worst_db, std::fabs(static_cast<double>(c[1]) - 20.0 * std::log10(gain)));
        worst_deg = std::max(worst_deg, std::fabs(static_cast<double>(c[2])));
    }
    char name[256];
    std::snprintf(name, sizeof name, "%s: points measured", label);
    check(name, static_cast<double>(run.table.size()), 5.0, 0.0);
    std::snprintf(name, sizeof name, "%s: largest |gain - 20 log10 %.2f| over the points (dB)", label, gain);
    check(name, worst_db, 0.0, 0.01);
    std::snprintf(name, sizeof name, "%s: largest |phase| over the points (degrees)", label);
    check(name, worst_deg, 0.0, 0.1);
}

// An external trigger right after Align delay on the same run (fra_impulse_review.md, finding 3): its impulse is
// published, with the new run's ID, although the run before was an alignment, which publishes nothing.
static void check_external_after_align() {
    std::printf("FRA: an external trigger right after Align delay publishes its impulse (fra_impulse_review.md, 3)\n");
    const FraSettings cfg = {1000.0, 5000.0, -20.0, 0.07, 0.24, 5, 0, 0, -1, false, false, 0.0, 0.0, 0u, 0u, 0.0, 1u};
    const FraStreamKeys keys = {1, 2, 1, 1};
    FraLoop loop;
    FraRun run;
    uint64_t first = 0;
    const char* why = loop.align(run, cfg, 0.5, keys, &first);
    check("Align delay: complete (1 = yes)", why == nullptr && run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t res_bytes = results_layout_bytes(req, kLiveSlots);
    void* res = ::operator new(static_cast<size_t>(res_bytes), std::align_val_t(4096));
    std::memset(res, 0, static_cast<size_t>(res_bytes));
    results_init(res, res_bytes, req, kLiveSlots, 1);
    FraSettings ext = cfg;
    ext.swept = true;
    ext.excitation = 6;
    ext.low_hz = 100.0;
    ext.high_hz = 10000.0;
    ext.sweep_s = 5.0;  // the timeout
    ext.tail_s = 0.05;
    ext.trigger_level = 0.1;
    // A start clears the end text of the run before (fra_impulse_review.md, 9): Align delay's is gone while the
    // external run waits for its trigger, which comes only after this.
    const std::string aligned_text = run.message != nullptr ? run.message : "";
    why = fra_start_external(run, ext, loop.in.v);
    check("external trigger: started (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check(("  the run before's end text (\"" + aligned_text + "\") cleared at the start (1 = empty while waiting)")
              .c_str(),
          !aligned_text.empty() && run.message != nullptr && run.message[0] == '\0' ? 1.0 : 0.0, 1.0, 0.0);
    const uint64_t ext_id = run.id;
    // The input: silence written for a while, so that the run's first look at the ring comes before the pulse, then a
    // pulse of 0.5 on input 1 and the tail after it.
    std::vector<float> packet(2 * 240);
    uint64_t pulse_at = 0;
    for (int p = 0; p < 140; ++p) {
        std::fill(packet.begin(), packet.end(), 0.0f);
        if (p == 100) {
            pulse_at = ring_write_count(&loop.in.v.ring) + 10;
            packet[2 * 10] = 0.5f;
        }
        ring_write(&loop.in.v.ring, packet.data(), 240);
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    for (int k = 0; k < 500 && fra_active(run); ++k) std::this_thread::sleep_for(std::chrono::milliseconds(10));
    fra_poll(run, loop.q, res);
    check("external trigger: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    ResultBuffer hdr;
    std::vector<float> vals(2 * kImpulseMaxFrames);
    const uint64_t number = results_read(res, kImpulseSlot, &hdr, vals.data(), vals.size());
    ImpulseResultInfo info{};
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    check("external trigger: its impulse published (1 = a result in the slot)", number > 0 ? 1.0 : 0.0, 1.0, 0.0);
    check("  with the external run's ID (1 = yes)", number > 0 && info.run_id == ext_id ? 1.0 : 0.0, 1.0, 0.0);
    check("  the pulse at the trigger, 0.1 s from the first frame (value)",
          number > 0 && hdr.first_index + 4800 == pulse_at ? vals[4800] : -1.0, 0.5, 0.0);
    // one input divides nothing: no unity channel (fra_impulse_review.md, finding 1)
    check("  one input: no unity channel (1 = flag clear)", number > 0 && !(hdr.flags & RESF_UNITY) ? 1.0 : 0.0,
          1.0, 0.0);

    // The same pulse on both inputs with input 1 the reference, the margins asked for and ignored: the division of
    // the pulse by itself, whose unity channel must equal the impulse, flagged, and the band played the start to
    // the stop.
    ext.reference = 1;
    ext.excite_below_oct = 1.0;
    ext.excite_above_oct = 1.0;
    const std::string first_text = run.message != nullptr ? run.message : "";
    why = fra_start_external(run, ext, loop.in.v);
    check("external trigger, two inputs: started (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check(("  the run before's end text (\"" + first_text + "\") cleared at the start (1 = empty while waiting)")
              .c_str(),
          !first_text.empty() && run.message != nullptr && run.message[0] == '\0' ? 1.0 : 0.0, 1.0, 0.0);
    for (int p = 0; p < 140; ++p) {
        std::fill(packet.begin(), packet.end(), 0.0f);
        if (p == 100) {
            packet[2 * 10] = 0.5f;
            packet[2 * 10 + 1] = 0.5f;
        }
        ring_write(&loop.in.v.ring, packet.data(), 240);
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    for (int k = 0; k < 500 && fra_active(run); ++k) std::this_thread::sleep_for(std::chrono::milliseconds(10));
    fra_poll(run, loop.q, res);
    check("external trigger, two inputs: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    std::vector<float> vals3(3 * kImpulseMaxFrames);
    const uint64_t number2 = results_read(res, kImpulseSlot, &hdr, vals3.data(), vals3.size());
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    const bool flagged = number2 > number && (hdr.flags & RESF_UNITY) != 0;
    check("  the unity channel flagged (1 = RESF_UNITY)", flagged ? 1.0 : 0.0, 1.0, 0.0);
    double worst = flagged ? 0.0 : 1.0, top = 0.0;
    for (uint32_t j = 0; flagged && j < hdr.points; ++j) {
        const float u = vals3[static_cast<size_t>(hdr.channels - 1) * hdr.points + j];
        worst = std::max(worst, std::fabs(static_cast<double>(u) - vals3[j]));
        top = std::max(top, std::fabs(static_cast<double>(vals3[j])));
    }
    check("  the unity channel equals the impulse for y = x (largest |difference| / max|impulse|)",
          top > 0.0 ? worst / top : 1.0, 0.0, 0.0);
    check("  the band played starts at the start, margins ignored (Hz)", info.excite_low_hz, 100.0, 0.0);
    check("  and ends at the stop (Hz)", info.excite_high_hz, 10000.0, 0.0);
    ::operator delete(res, std::align_val_t(4096));
}

// The cross-spectrum's equivalent count of overlapping segments (xspec_equivalent; framework_plan.md, Eq. 578), its
// breaks, and the segments it leaves out for an input at the overload level (Section 176.9): 10 Hann segments of 4096
// frames half a segment apart are worth 10 / (1 + 2 (1 - 1/10) / 36) = 100 / 10.5, two such runs split by a break or a
// jump of the index 400 / 21, and an overloaded frame in segments 1 and 2 leaves runs of 1 and 7 segments, D = 1 + 7 +
// 2 (6) / 36 = 25 / 3 and M = 64 / D = 7.68, with H1 and the coherence untouched by the frame left out.
static void check_cross_spectrum_runs() {
    std::printf("cross-spectrum: equivalent count, breaks and overloaded segments (plan Eq. 578, Section 176.9)\n");
    const uint32_t nfft = 4096, hop = nfft / 2, frames = nfft + 9 * hop;  // exactly 10 segments
    uint64_t state = 0x9E3779B97F4A7C15ull;
    const auto uniform = [&state]() {  // xorshift64*, from -0.5 to 0.5: no frame near the overload level
        state ^= state >> 12;
        state ^= state << 25;
        state ^= state >> 27;
        const double u = static_cast<double>((state * 2685821657736338717ull) >> 11) / 9007199254740992.0;
        return static_cast<float>(u - 0.5);
    };
    std::vector<float> x(2 * frames), y(2 * frames);
    for (uint32_t i = 0; i < 2 * frames; ++i) {
        x[i] = uniform();
        y[i] = 0.5f * x[i];  // exact in single precision: H1 = 0.5 and a coherence of 1
    }
    XSpectrum xs;
    WelchConfig cfg = {};
    cfg.nfft = nfft;
    cfg.hop = hop;
    cfg.channels = 2;
    cfg.window = WIN_HANN;
    cfg.sample_rate = kFs;
    cfg.detrend_mean = true;
    const bool ready = xspec_init(&xs, &cfg);
    check("xspec_init (1 = ready)", ready ? 1.0 : 0.0, 1.0, 0.0);
    if (!ready) return;
    xspec_set_overload(&xs, 0.999);
    xspec_feed(&xs, x.data(), 1, y.data(), 1, frames, 0);
    check("one run: segments", static_cast<double>(xs.segments), 10.0, 0.0);
    check("one run: equivalent count against 100 / 10.5 (Eq. 578 at m = 10)", xspec_equivalent(&xs), 100.0 / 10.5,
          1e-12);
    xspec_break(&xs);
    xspec_feed(&xs, x.data() + frames, 1, y.data() + frames, 1, frames, frames);
    check("a break, then 10 more: segments", static_cast<double>(xs.segments), 20.0, 0.0);
    check("two runs of 10: equivalent count against 400 / 21", xspec_equivalent(&xs), 400.0 / 21.0, 1e-12);
    xspec_clear(&xs);
    xspec_feed(&xs, x.data(), 1, y.data(), 1, frames, 0);
    xspec_feed(&xs, x.data() + frames, 1, y.data() + frames, 1, frames, 1000000);  // the index jumps
    check("a jump of the index between two runs of 10: equivalent count against 400 / 21", xspec_equivalent(&xs),
          400.0 / 21.0, 1e-12);
    // frame 5000 lies in segments 1 (2048 to 6143) and 2 (4096 to 8191): at the overload level on x, and out of line
    // with x on y, so that the two segments, if averaged, would lower the coherence
    std::vector<float> xo(x.begin(), x.begin() + frames), yo(y.begin(), y.begin() + frames);
    xo[5000] = 0.9995f;
    yo[5000] = -0.3f;
    xspec_clear(&xs);
    xspec_feed(&xs, xo.data(), 1, yo.data(), 1, frames, 0);
    check("an overloaded frame in segments 1 and 2: segments averaged", static_cast<double>(xs.segments), 8.0, 0.0);
    check("  segments left out", static_cast<double>(xs.rejected), 2.0, 0.0);
    check("  equivalent count against 64 / (25 / 3) = 7.68", xspec_equivalent(&xs), 7.68, 1e-12);
    check("  the first segment averaged starts at frame", static_cast<double>(xs.first_start), 0.0, 0.0);
    check("  the newest starts at frame 9 x 2048", static_cast<double>(xs.last_start), 9.0 * hop, 0.0);
    const uint32_t bins = xspec_bins(&xs);
    std::vector<double> h1(2 * bins), coh(bins);
    xspec_response(&xs, 0.0, h1.data(), nullptr, coh.data(), nullptr, nullptr);
    double worst_h = 0.0, worst_c = 0.0;
    for (uint32_t k = 1; k < bins - 1; ++k) {
        worst_h = std::max(worst_h, std::hypot(h1[2 * k] - 0.5, h1[2 * k + 1]));
        worst_c = std::max(worst_c, 1.0 - coh[k]);
    }
    check("  H1 against 0.5: largest |H1 - 0.5| over the bins", worst_h, 0.0, 1e-12);
    check("  largest 1 - coherence over the bins", worst_c, 0.0, 1e-12);
    // the same frames without the threshold: the two segments averaged, the coherence lowered
    xspec_clear(&xs);
    xspec_set_overload(&xs, 0.0);
    xspec_feed(&xs, xo.data(), 1, yo.data(), 1, frames, 0);
    double lowest = 1.0;
    xspec_response(&xs, 0.0, nullptr, nullptr, coh.data(), nullptr, nullptr);
    for (uint32_t k = 1; k < bins - 1; ++k) lowest = std::min(lowest, coh[k]);
    check("  without the threshold: segments averaged", static_cast<double>(xs.segments), 10.0, 0.0);
    check("  and the coherence lowered somewhere (1 = below 1 - 1e-6)", lowest < 1.0 - 1e-6 ? 1.0 : 0.0, 1.0, 0.0);
    xspec_free(&xs);
}

// The FRA's external mode running free (fra_start_free; framework_plan.md, Sections 176.9 and 176.10) on an input
// stream written here: the response y[n] = 0.5 x[n - 37] on input 0 and the reference x on input 1, with the delay of
// 37 frames given in seconds. The run is stopped after the data, and its slot holds H1 and H2 at -6.02 dB and 0
// degrees, a coherence of 1, the counts of what it met, and the equivalent count for the segments averaged. Then with a
// gap in the stream and an overloaded reference frame (a break, two segments left out), with noise on the response
// (the SNR row against Eq. 575), an input that delivers nothing (the run fails after 3 s, its average kept), and the
// refusals at the start.
static void check_fra_free_run() {
    std::printf("FRA: the external mode running free (plan Sections 176.9 and 176.10)\n");
    HeapStream in(kFs, uint64_t{1} << 19);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t res_bytes = results_layout_bytes(req, kLiveSlots);
    void* res = ::operator new(static_cast<size_t>(res_bytes), std::align_val_t(4096));
    std::memset(res, 0, static_cast<size_t>(res_bytes));
    results_init(res, res_bytes, req, kLiveSlots, 1);
    uint64_t state = 0x2545F4914F6CDD1Dull;
    const auto uniform = [&state]() {  // xorshift64*, from -0.5 to 0.5
        state ^= state >> 12;
        state ^= state << 25;
        state ^= state >> 27;
        return static_cast<double>((state * 2685821657736338717ull) >> 11) / 9007199254740992.0 - 0.5;
    };
    std::vector<double> past;  // the reference written so far, for the response 37 frames later
    constexpr uint64_t kLag = 37;
    // n frames of both inputs in packets of 480, a millisecond apart: the reference uniform from -0.5 to 0.5, the
    // response half of it 37 frames later plus uniform noise of the given width; `over` sets one reference frame (its
    // index in this call) to 0.9995 FS and the response 37 frames after it out of line with it
    const auto write = [&](uint64_t n, double noise, int64_t over) {
        std::vector<float> packet(2 * 480);
        for (uint64_t done = 0; done < n;) {
            const uint32_t k = static_cast<uint32_t>(std::min<uint64_t>(480, n - done));
            for (uint32_t f = 0; f < k; ++f) {
                const int64_t j = static_cast<int64_t>(done + f);
                double xv = uniform();
                if (j == over) xv = 0.9995;
                past.push_back(xv);
                const size_t m = past.size() - 1;
                double yv = m >= kLag ? 0.5 * past[m - kLag] : 0.0;
                if (over >= 0 && j == over + static_cast<int64_t>(kLag)) yv = -0.3;
                if (noise > 0.0) yv += noise * uniform();
                packet[2 * f] = static_cast<float>(yv);
                packet[2 * f + 1] = static_cast<float>(xv);
            }
            ring_write(&in.v.ring, packet.data(), k);
            done += k;
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
        }
    };
    // a gap of n frames as the capture thread records one: its record first, then its zeros, which are not data, in
    // packets of 480 frames as the stream's largest write
    const auto gap = [&](uint32_t n) {
        BlockRecord rec = {};
        rec.first_index = ring_write_count(&in.v.ring);
        rec.frames = n;
        rec.flags = BLK_GAP;
        blocks_append(&in.v.blocks, &rec);
        const std::vector<float> zeros(2 * 480, 0.0f);
        for (uint32_t done = 0; done < n; done += 480)
            ring_write(&in.v.ring, zeros.data(), std::min<uint32_t>(480, n - done));
        past.insert(past.end(), n, 0.0);  // the response after the gap answers these zeros for 37 frames
    };
    FraSettings cfg = {};
    cfg.low_hz = 100.0;
    cfg.high_hz = 10000.0;
    cfg.dwell_s = 0.02;  // 960 frames: segments of 1024, bins 46.875 Hz apart
    cfg.response = 0;
    cfg.reference = 1;
    cfg.delay_s = static_cast<double>(kLag) / kFs;
    std::vector<float> vals(static_cast<size_t>(kXRows) * kXMaxBins);
    ResultBuffer hdr;
    XResponseResultInfo info{};
    const auto read = [&]() {
        const uint64_t number = results_read(res, kXResponseSlot, &hdr, vals.data(), vals.size());
        std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
        return number;
    };
    // the run started, the data written after its reader's first look, half a second for its results, then stopped
    const auto run_on = [&](FraRun& run, const std::function<void()>& data) {
        run.results = res;
        const char* why = fra_start_free(run, cfg, in.v);
        check_fra_text("  start", why == nullptr ? "(no refusal)" : why, "(no refusal)");
        if (why != nullptr) return false;
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
        data();
        std::this_thread::sleep_for(std::chrono::milliseconds(500));
        fra_cancel(run, nullptr);
        for (int k = 0; k < 500 && fra_active(run); ++k) std::this_thread::sleep_for(std::chrono::milliseconds(10));
        fra_poll(run, nullptr, res);
        return true;
    };
    // the largest error of the gains (dB) and phases (degrees) of H1 and H2 against -6.0206 dB and 0, and the largest
    // 1 - coherence, over the published bins
    const auto worst = [&](double* gain_db, double* phase_deg, double* coherence) {
        const uint32_t p = hdr.points;
        *gain_db = *phase_deg = *coherence = p > 0 ? 0.0 : 1e9;
        for (uint32_t c = 0; c < p; ++c) {
            for (const uint32_t row : {1u, 3u})
                *gain_db = std::max(*gain_db, std::fabs(vals[size_t{row} * p + c] - 20.0 * std::log10(0.5)));
            for (const uint32_t row : {2u, 4u})
                *phase_deg = std::max(*phase_deg, std::fabs(static_cast<double>(vals[size_t{row} * p + c])));
            *coherence = std::max(*coherence, 1.0 - vals[5 * size_t{p} + c]);
        }
    };
    double g = 0.0, ph = 0.0, co = 0.0;
    // 1. clean data: about 2 s, some 185 segments
    {
        FraRun run;
        if (run_on(run, [&] { write(96000, 0.0, -1); })) {
            const uint64_t number = read();
            check("  clean: stopped complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
            check_fra_text("  clean: the run's end", run.message, "Averaging stopped.");
            check("  clean: a result of the run in the slot (1 = kind 15, run's ID, complete)",
                  number > 0 && hdr.kind == RES_XRESPONSE && info.run_id == run.id && (hdr.flags & RESF_COMPLETE)
                      ? 1.0 : 0.0, 1.0, 0.0);
            check("  clean: segment 1024 frames", hdr.nfft, 1024.0, 0.0);
            check("  clean: hop 512 frames", hdr.hop, 512.0, 0.0);
            check("  clean: first bin ceil(100 / 46.875)", info.first_bin, 3.0, 0.0);
            check("  clean: bins floor(10000 / 46.875) - 3 + 1", hdr.points, 211.0, 0.0);
            check("  clean: the first bin's frequency (Hz)", hdr.points > 0 ? vals[0] : -1.0, 140.625, 0.0);
            check("  clean: the delay taken out (frames)", info.delay_frames, 37.0, 1e-9);
            check("  clean: many segments averaged (1 = more than 150)", info.segments > 150 ? 1.0 : 0.0, 1.0, 0.0);
            const double m = static_cast<double>(info.segments);
            check("  clean: equivalent count against m / (1 + (1 - 1/m) / 18), Eq. 578", info.equivalent,
                  m / (1.0 + (1.0 - 1.0 / m) / 18.0), 1e-9 * m);
            check("  clean: breaks", static_cast<double>(info.breaks), 0.0, 0.0);
            check("  clean: segments left out", static_cast<double>(info.rejected), 0.0, 0.0);
            check("  clean: frames missed", static_cast<double>(info.missed), 0.0, 0.0);
            worst(&g, &ph, &co);
            check("  clean: H1 and H2 gains against 20 log10 0.5 (largest error, dB)", g, 0.0, 1e-4);
            check("  clean: H1 and H2 phases against 0 (largest, degrees)", ph, 0.0, 1e-4);
            check("  clean: largest 1 - coherence", co, 0.0, 1e-6);
            double snr_low = 1e9;
            for (uint32_t c = 0; c < hdr.points; ++c)
                snr_low = std::min(snr_low, double{vals[6 * size_t{hdr.points} + c]});
            check("  clean: lowest SNR (1 = at least 120 dB: no noise)", snr_low >= 120.0 ? 1.0 : 0.0, 1.0, 0.0);
        }
    }
    // 2. a gap of 0.1 s between two stretches of 1 s, and an overloaded reference frame in the second
    {
        FraRun run;
        if (run_on(run, [&] {
                write(48000, 0.0, -1);
                gap(4800);
                write(48000, 0.0, 20000);
            })) {
            const uint64_t number = read();
            check("  gap and overload: stopped complete with a result (1 = yes)",
                  run.state.load() == FRA_COMPLETE && number > 0 && info.run_id == run.id ? 1.0 : 0.0, 1.0, 0.0);
            check("  gap and overload: breaks", static_cast<double>(info.breaks), 1.0, 0.0);
            check("  gap and overload: segments left out (the frame lies in two)", static_cast<double>(info.rejected),
                  2.0, 0.0);
            // three runs of segments half a segment apart: D = m + 2 (m - 3) / 36 (Eq. 578 for each run, summed)
            const double m = static_cast<double>(info.segments);
            check("  gap and overload: equivalent count against m^2 / (m + (m - 3) / 18)", info.equivalent,
                  m * m / (m + (m - 3.0) / 18.0), 1e-9 * m);
            worst(&g, &ph, &co);
            check("  gap and overload: H1 and H2 gains against 20 log10 0.5 (largest error, dB)", g, 0.0, 1e-4);
            check("  gap and overload: largest 1 - coherence (the frame out of line left out)", co, 0.0, 1e-6);
        }
    }
    // 3. noise on the response, uniform from -0.25 to 0.25 against the signal 0.5 x, uniform from -0.25 to 0.25: equal
    // powers, S / N = 1, so the SNR row reads 10 log10 M on average (Eq. 575, M gamma^2 / (1 - gamma^2) with
    // gamma^2 = S / (S + N) = 1/2)
    {
        FraRun run;
        if (run_on(run, [&] { write(96000, 0.5, -1); })) {
            read();
            double mean_db = 0.0;
            for (uint32_t c = 0; c < hdr.points; ++c) mean_db += vals[6 * size_t{hdr.points} + c];
            mean_db /= std::max(1u, hdr.points);
            std::printf("  (noise: %llu segments, equivalent %.2f; mean SNR over %u bins %.3f dB)\n",
                        static_cast<unsigned long long>(info.segments), info.equivalent, hdr.points, mean_db);
            check("  noise S/N = 1: mean SNR over the bins against 10 log10 M (dB)", mean_db,
                  10.0 * std::log10(info.equivalent), 0.3);
        }
    }
    // 4. an input that delivers nothing: the run fails after 3 s, its result (no segment) in the slot
    {
        FraRun run;
        run.results = res;
        const char* why = fra_start_free(run, cfg, in.v);
        check_fra_text("  stalled input: start", why == nullptr ? "(no refusal)" : why, "(no refusal)");
        for (int k = 0; k < 600 && fra_active(run); ++k) std::this_thread::sleep_for(std::chrono::milliseconds(10));
        fra_poll(run, nullptr, res);
        const uint64_t number = read();
        check("  stalled input: failed (1 = yes)", run.state.load() == FRA_FAILED ? 1.0 : 0.0, 1.0, 0.0);
        check_fra_text("  stalled input: the run's end", run.message, "The input stopped: the average so far is kept.");
        check("  stalled input: its result in the slot, no bins (1 = yes)",
              number > 0 && info.run_id == run.id && hdr.points == 0 && (hdr.flags & RESF_PARTIAL) ? 1.0 : 0.0, 1.0,
              0.0);
    }
    // 5. the refusals
    {
        FraRun run;
        FraSettings c = cfg;
        c.reference = -1;
        check_fra_text("  no reference input", fra_start_free(run, c, in.v),
                       "No output ticked: choose a reference input.");
        c = cfg;
        c.dwell_s = 6.0;  // 288000 frames
        check_fra_text("  a dwell of 6 s at 48 kHz", fra_start_free(run, c, in.v),
                       "Dwell too long: segments hold at most 262144 frames.");
        c = cfg;
        c.dwell_s = 0.001;  // 64 frames, bins 750 Hz apart
        c.high_hz = 110.0;
        check_fra_text("  100 to 110 Hz with bins 750 Hz apart", fra_start_free(run, c, in.v),
                       "No FFT bin between Start and Stop: lengthen the dwell.");
        c = cfg;
        c.delay_s = 0.5;  // 24000 frames against segments of 1024
        check_fra_text("  a delay of 0.5 s against segments of 1024 frames", fra_start_free(run, c, in.v),
                       "Delay: from 0 to below a segment's length.");
        c.delay_s = -0.001;
        check_fra_text("  a delay of -1 ms", fra_start_free(run, c, in.v),
                       "Delay: from 0 to below a segment's length.");
        c = cfg;
        c.reference = 0;
        check_fra_text("  the reference input = the response input", fra_start_free(run, c, in.v),
                       "Choose two different inputs.");
        check("  refused starts leave the run idle (1 = yes)", run.state.load() == FRA_IDLE ? 1.0 : 0.0, 1.0, 0.0);
    }
    ::operator delete(res, std::align_val_t(4096));
}

// The External trigger averaged over hits (start_hits and run_hits in fra_run.cpp; framework_plan.md, Sections
// 176.3 and 176.9) on an input stream written here: a hammer's force, half sines of 1 ms, on input 1 (the
// reference), and the response of one mode at f0 = 200 Hz with the damping ratio 0.01, its decay rate
// sigma = 2 pi f0 0.01 = 12.57 / s, on input 0, both with an offset. With the exponential window of tau_w = 0.2 s on
// the response, H1 must be the mode's response with the decay rate sigma + 1 / tau_w = 17.57 / s (plan Eq. 577), read
// here from H1's half-power bandwidth as pi times its width in Hz, and not the mode's own. Six hits are written: four
// kept, one with a second hit 0.3 s after the first and one whose force reaches 0.9995 FS, both left out. Then a stop
// after two hits of ten, a timeout after one, and the refusals.
static void check_fra_hits() {
    std::printf("FRA: the External trigger averaged over hits (plan Sections 176.3 and 176.9, Eq. 577)\n");
    HeapStream in(kFs, uint64_t{1} << 19);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t res_bytes = results_layout_bytes(req, kLiveSlots);
    void* res = ::operator new(static_cast<size_t>(res_bytes), std::align_val_t(4096));
    std::memset(res, 0, static_cast<size_t>(res_bytes));
    results_init(res, res_bytes, req, kLiveSlots, 1);
    // the mode: h[k] = A r^k sin(k theta), r = e^(-sigma / fs), theta = 2 pi f0 / fs, as the recursion
    // y[k] = 2 r cos(theta) y[k - 1] - r^2 y[k - 2] + A r sin(theta) f[k - 1] gives it
    const double f0 = 200.0, zeta = 0.01, sigma = 2.0 * kPiD * f0 * zeta, amp = 0.02, tau_w = 0.2;
    const double r = std::exp(-sigma / kFs), theta = 2.0 * kPiD * f0 / kFs;
    const double force_offset = 0.002, response_offset = -0.003;
    double y1 = 0.0, y2 = 0.0, f1 = 0.0;
    // `seconds` of both inputs from now, with force pulses (half sines of 48 frames, 1 ms) of the given peaks starting
    // the given seconds in, in packets of 480 frames a millisecond apart
    const auto write = [&](double seconds, std::vector<std::pair<double, double>> pulses) {
        const uint64_t n = static_cast<uint64_t>(std::llround(seconds * kFs));
        std::vector<float> packet(2 * 480);
        for (uint64_t done = 0; done < n;) {
            const uint32_t k = static_cast<uint32_t>(std::min<uint64_t>(480, n - done));
            for (uint32_t j = 0; j < k; ++j) {
                const uint64_t t = done + j;
                double f = 0.0;
                for (const auto& [at_s, height] : pulses) {
                    const auto start = static_cast<uint64_t>(std::llround(at_s * kFs));
                    if (t >= start && t < start + 48)
                        f += height * std::sin(kPiD * static_cast<double>(t - start) / 48.0);
                }
                const double y = 2.0 * r * std::cos(theta) * y1 - r * r * y2 + amp * r * std::sin(theta) * f1;
                y2 = y1;
                y1 = y;
                f1 = f;
                packet[2 * j] = static_cast<float>(y + response_offset);
                packet[2 * j + 1] = static_cast<float>(f + force_offset);
            }
            ring_write(&in.v.ring, packet.data(), k);
            done += k;
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
        }
    };
    FraSettings cfg = {};
    cfg.low_hz = 20.0;
    cfg.high_hz = 1000.0;
    cfg.response = 0;
    cfg.reference = 1;
    cfg.swept = true;
    cfg.excitation = 6;
    cfg.sweep_s = 5.0;  // the Trigger timeout
    cfg.tail_s = 1.0;   // records of 0.1 + 1 s, 52800 frames, padded to 65536
    cfg.trigger_level = 0.1;
    cfg.hits = 4;
    cfg.tau_w_s = tau_w;
    std::vector<float> vals(static_cast<size_t>(kXRows) * kXMaxBins);
    ResultBuffer hdr;
    XResponseResultInfo info{};
    const auto read = [&]() {
        const uint64_t number = results_read(res, kXResponseSlot, &hdr, vals.data(), vals.size());
        std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
        return number;
    };
    const auto wait_end = [&](FraRun& run) {
        for (int k = 0; k < 1500 && fra_active(run); ++k) std::this_thread::sleep_for(std::chrono::milliseconds(10));
        fra_poll(run, nullptr, res);
    };
    {
        FraRun run;
        run.results = res;
        const char* why = fra_start_external(run, cfg, in.v);
        check_fra_text("  four hits: start", why == nullptr ? "(no refusal)" : why, "(no refusal)");
        if (why == nullptr) {
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
            write(0.3, {});
            write(1.3, {{0.0, 0.5}});
            write(1.3, {{0.0, 0.4}});
            write(1.3, {{0.0, 0.45}, {0.3, 0.3}});  // a second hit 0.3 s after the first: left out
            write(1.3, {{0.0, 0.9995}});            // the force at 0.9995 FS: left out
            write(1.3, {{0.0, 0.45}});
            write(1.3, {{0.0, 0.35}});
            write(0.3, {});
            wait_end(run);
            const uint64_t number = read();
            check("  four hits: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
            check_fra_text("  four hits: the run's end", run.message, "Measurement complete.");
            check("  four hits: the run's result in the slot (1 = kind 15, run's ID, complete, a record per hit)",
                  number > 0 && hdr.kind == RES_XRESPONSE && info.run_id == run.id && (hdr.flags & RESF_COMPLETE) &&
                          info.mode == 2
                      ? 1.0 : 0.0, 1.0, 0.0);
            check("  four hits: records averaged", static_cast<double>(info.segments), 4.0, 0.0);
            check("  four hits: records left out (the second hit and the overload)", static_cast<double>(info.rejected),
                  2.0, 0.0);
            check("  four hits: equivalent count (independent records)", info.equivalent, 4.0, 1e-12);
            check("  four hits: the transform, 52800 frames padded to", hdr.nfft, 65536.0, 0.0);
            check("  four hits: the window's time constant reported (s)", info.tau_w_s, tau_w, 0.0);
            const uint32_t p = hdr.points;
            const double bin = static_cast<double>(kFs) / 65536.0;
            // H1 against the mode with its decay rate raised by 1 / tau_w (Eq. 577), as a z-domain response
            const double rw = std::exp(-(sigma + 1.0 / tau_w) / kFs);
            double worst = p > 0 ? 0.0 : 1.0, lowest_coherence = 1.0, peak = 0.0;
            uint32_t peak_c = 0;
            for (uint32_t c = 0; c < p; ++c) {
                const double w = 2.0 * kPiD * (info.first_bin + c) / 65536.0;
                const std::complex<double> z1 = std::polar(1.0, -w);
                const std::complex<double> model = amp * rw * std::sin(theta) * z1 /
                                                   (1.0 - 2.0 * rw * std::cos(theta) * z1 + rw * rw * z1 * z1);
                const std::complex<double> h1 = std::polar(std::pow(10.0, vals[size_t{p} + c] / 20.0),
                                                           vals[2 * size_t{p} + c] * kPiD / 180.0);
                worst = std::max(worst, std::abs(h1 / model - 1.0));
                lowest_coherence = std::min(lowest_coherence, static_cast<double>(vals[5 * size_t{p} + c]));
                if (std::norm(h1) > peak) {
                    peak = std::norm(h1);
                    peak_c = c;
                }
            }
            check("  four hits: H1 against the mode with sigma + 1 / tau_w (largest |H1 / model - 1|)", worst, 0.0,
                  0.01);
            check("  four hits: largest 1 - coherence (a linear structure without noise)", 1.0 - lowest_coherence, 0.0,
                  1e-6);
            // the half-power bandwidth: where |H1|^2 falls to half its peak on either side, between bins by linear
            // interpolation; the decay rate is pi times it (a lightly damped mode: its width is 2 zeta f0, and
            // sigma = zeta 2 pi f0)
            const auto level = [&](uint32_t c) {
                return std::pow(10.0, vals[size_t{p} + c] / 10.0);  // |H1|^2 from its dB
            };
            double left = 0.0, right = 0.0;
            for (uint32_t c = peak_c; c > 0; --c)
                if (level(c - 1) < peak / 2) {
                    left = (c - 1) + (peak / 2 - level(c - 1)) / (level(c) - level(c - 1));
                    break;
                }
            for (uint32_t c = peak_c; c + 1 < p; ++c)
                if (level(c + 1) < peak / 2) {
                    right = c + (level(c) - peak / 2) / (level(c) - level(c + 1));
                    break;
                }
            const double sigma_read = kPiD * (right - left) * bin;
            std::printf("  (decay rate read from H1's half-power width: %.3f / s; the mode's own %.3f / s, with the "
                        "window's 1 / tau_w %.3f / s)\n", sigma_read, sigma, sigma + 1.0 / tau_w);
            check("  four hits: decay rate read from H1 against sigma + 1 / tau_w, Eq. 577 (1 / s)", sigma_read,
                  sigma + 1.0 / tau_w, 0.03 * (sigma + 1.0 / tau_w));
        }
    }
    // a stop after two hits of ten keeps them; a timeout after one hit keeps it, the run failed (2 s: room for the
    // writes, whose millisecond sleeps may last a timer tick of up to 16 ms)
    {
        FraRun run;
        run.results = res;
        FraSettings c = cfg;
        c.hits = 10;
        const char* why = fra_start_external(run, c, in.v);
        if (why == nullptr) {
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
            write(0.3, {});
            write(1.3, {{0.0, 0.5}});
            write(1.3, {{0.0, 0.4}});
            for (int k = 0; k < 300 && run.done.load() < 2; ++k)
                std::this_thread::sleep_for(std::chrono::milliseconds(10));
            fra_cancel(run, nullptr);
            wait_end(run);
            read();
        }
        check("  stopped after two hits of ten: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0,
              0.0);
        check_fra_text("  stopped after two hits of ten: the run's end", run.message, "Averaging stopped.");
        check("  stopped after two hits of ten: records averaged", static_cast<double>(info.segments), 2.0, 0.0);
    }
    {
        FraRun run;
        run.results = res;
        FraSettings c = cfg;
        c.sweep_s = 2.0;  // the Trigger timeout
        const char* why = fra_start_external(run, c, in.v);
        if (why == nullptr) {
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
            write(0.3, {});
            write(1.3, {{0.0, 0.5}});
            wait_end(run);
            read();
        }
        check("  one hit, then none within 2 s: failed (1 = yes)", run.state.load() == FRA_FAILED ? 1.0 : 0.0, 1.0,
              0.0);
        check_fra_text("  one hit, then none: the run's end", run.message,
                       "Trigger timed out: the hits so far are kept.");
        check("  one hit, then none: its record kept in the slot", static_cast<double>(info.segments), 1.0, 0.0);
    }
    {
        FraRun run;
        FraSettings c = cfg;
        c.reference = -1;
        check_fra_text("  hits without a reference input", fra_start_external(run, c, in.v),
                       "Averaging hits needs a reference input.");
        c = cfg;
        c.tau_w_s = -0.1;
        check_fra_text("  a time constant of -0.1 s", fra_start_external(run, c, in.v),
                       "Window time constant: 0 s or more.");
        c = cfg;
        c.tail_s = 6.0;  // 4800 + 288000 frames, above 2^18
        check_fra_text("  a decay tail of 6 s at 48 kHz", fra_start_external(run, c, in.v),
                       "Decay tail too long to average hits.");
    }
    ::operator delete(res, std::align_val_t(4096));
}

// The excitation beyond the analysis band and the unity path's impulse (fra_impulse_review.md, finding 1, options B
// and D): the band played for given margins (fra_excitation_band); the unity path's impulse of a sweep and of a period
// against the division of the reference by itself, which it must equal, against a device 0.5 x[n - 137], whose
// impulse must be half of it 137 frames later, and its shape, even and largest at lag 0.
static void check_excitation_band_and_unity() {
    std::printf("FRA: the band the excitation plays and the unity path's impulse (fra_impulse_review.md, finding 1)\n");
    FraSettings cfg = {};
    cfg.low_hz = 100.0;
    cfg.high_hz = 10000.0;
    double f1 = 0.0, f2 = 0.0;
    fra_excitation_band(cfg, 48000.0, &f1, &f2);
    check("no margins: the band played starts at the start (Hz)", f1, 100.0, 0.0);
    check("no margins: and ends at the stop (Hz)", f2, 10000.0, 0.0);
    cfg.excite_below_oct = 1.0;
    cfg.excite_above_oct = 0.5;
    fra_excitation_band(cfg, 48000.0, &f1, &f2);
    check("1 octave below 100 Hz (Hz)", f1, 50.0, 1e-12);
    check("half an octave above 10 kHz: 10 kHz sqrt 2 (Hz)", f2, 10000.0 * std::sqrt(2.0), 1e-9);
    cfg.excite_above_oct = 2.0;
    fra_excitation_band(cfg, 48000.0, &f1, &f2);
    check("2 octaves above 10 kHz at 48 kHz: at most 0.45 fs (Hz)", f2, 21600.0, 0.0);
    cfg.high_hz = 23000.0;
    fra_excitation_band(cfg, 48000.0, &f1, &f2);
    check("a stop of 23 kHz, above 0.45 fs: the band played ends at the stop (Hz)", f2, 23000.0, 0.0);
    cfg.high_hz = 10000.0;
    cfg.excitation = 6;
    fra_excitation_band(cfg, 48000.0, &f1, &f2);
    check("external trigger: margins ignored, the start (Hz)", f1, 100.0, 0.0);
    check("external trigger: margins ignored, the stop (Hz)", f2, 10000.0, 0.0);

    // A synchronised sweep of 50 Hz to 14.1 kHz in 1 s, the band of 100 Hz to 10 kHz with these margins.
    const double lo = 50.0, hi = 10000.0 * std::sqrt(2.0);
    double L = 0.0;
    const uint64_t frames = gen_sweep_frames(SWEEP_SYNCHRONIZED, lo, hi, kFs, kFs, &L);
    Generator g;
    gen_init(&g, 1, kFs);
    gen_add_sweep(&g, 1, SWEEP_SYNCHRONIZED, lo, hi, kFs, 0.5, 960, 0, 0);
    const uint32_t n = static_cast<uint32_t>(frames) + 4800;
    std::vector<float> x = render(&g, n);
    gen_free(&g);
    std::vector<float> y(n, 0.0f);
    for (uint32_t i = 137; i < n; ++i) y[i] = 0.5f * x[i - 137];
    uint32_t nfft = 1;
    while (nfft < 2 * n) nfft <<= 1;
    std::vector<double> b(nfft), self(nfft), h(nfft);
    const bool ran = fra_sweep_unity(x.data(), n, kFs, lo, hi, nfft, b.data()) &&
                     fra_sweep_deconvolve(x.data(), x.data(), n, kFs, lo, hi, nfft, self.data()) &&
                     fra_sweep_deconvolve(x.data(), y.data(), n, kFs, lo, hi, nfft, h.data());
    check("sweep: the unity path's impulse and both divisions ran (1 = yes)", ran ? 1.0 : 0.0, 1.0, 0.0);
    double bmax = 0.0, d_self = 0.0, d_device = 0.0, d_even = 0.0;
    uint32_t at = 0;
    for (uint32_t j = 0; j < nfft; ++j) {
        if (std::fabs(b[j]) > bmax) bmax = std::fabs(b[j]), at = j;
        d_self = std::max(d_self, std::fabs(b[j] - self[j]));
        d_device = std::max(d_device, std::fabs(h[(j + 137) % nfft] - 0.5 * b[j]));
        d_even = std::max(d_even, std::fabs(b[j] - b[(nfft - j) % nfft]));
    }
    check("sweep: largest |b - the division of x by x| / max|b|", d_self / bmax, 0.0, 1e-12);
    check("sweep: largest |h(lag + 137) - 0.5 b(lag)| / max|b| for y = 0.5 x[n - 137]", d_device / bmax, 0.0, 1e-9);
    check("sweep: b even, largest |b(lag) - b(-lag)| / max|b|", d_even / bmax, 0.0, 1e-12);
    check("sweep: b largest at lag 0 (frames)", static_cast<double>(at), 0.0, 0.0);

    // One period of 8192 frames of deterministic noise, as fra_periodic_deconvolve takes it.
    const uint32_t N = 8192;
    std::vector<double> xp(N), bp(N), sp(N);
    uint64_t s = 0x9E3779B97F4A7C15ull;
    for (uint32_t i = 0; i < N; ++i) {
        s ^= s >> 12;
        s ^= s << 25;
        s ^= s >> 27;
        xp[i] = (static_cast<double>((s * 2685821657736338717ull) >> 11) / 9007199254740992.0 - 0.5) * 0.4;
    }
    const bool ran_p = fra_periodic_unity(xp.data(), N, kFs, lo, hi, bp.data()) &&
                       fra_periodic_deconvolve(xp.data(), xp.data(), N, kFs, lo, hi, sp.data());
    check("period: the unity path's impulse and the division ran (1 = yes)", ran_p ? 1.0 : 0.0, 1.0, 0.0);
    double pmax = 0.0, dp = 0.0;
    for (uint32_t j = 0; j < N; ++j) {
        pmax = std::max(pmax, std::fabs(bp[j]));
        dp = std::max(dp, std::fabs(bp[j] - sp[j]));
    }
    check("period: largest |b - the division of x by x| / max|b|", dp / pmax, 0.0, 1e-12);
}

static void check_fra_alignment() {
    std::printf("FRA delay alignment: a stepped run without a reference input keeps its pilot's alignment for the next "
                "on the same streams, which plays no pilot; Align delay; the pilot found at quality >= 6 / sqrt(N)\n");
    const uint64_t pilot = 16800, gap = 4800, settle = 3360;  // 0.35 s, 0.10 s and 70 ms at 48 kHz
    const double offset = static_cast<double>(FraLoop::kAhead + FraLoop::kDelay);
    // 5 points 1 to 5 kHz at -20 dBFS on output 1, response input 1, no reference input, not normalized
    const FraSettings cfg = {1000.0, 5000.0, -20.0, 0.07, 0.24, 5, 0, 0, -1, false, false, 0.0, 0.0, 0u, 0u, 0.0, 1u};
    const FraStreamKeys k1 = {1, 1, 1, 1}, k2 = {1, 2, 1, 1}, k3 = {1, 3, 1, 1}, k4 = {1, 4, 1, 1};
    FraLoop loop;
    FraRun run;
    uint64_t first = 0;

    // 1. No alignment kept: the run plays its pilot, aligns on it and keeps the alignment.
    const char* why = loop.stepped(run, cfg, k1, &first);
    check("run 1 (none kept): started (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check("run 1: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    check_alignment_table("run 1", run, 0.5);
    check("run 1: offset found (frames; kAhead + kDelay)", run.info.offset_frames, offset, 0.01);
    check("run 1: first window after the pilot, the gap and the settling (frames from the excitation's input index)",
          static_cast<double>(run.first) - (static_cast<double>(first) + offset), static_cast<double>(pilot + gap + settle),
          0.0);
    check("run 1: its pilot played (rms over the pilot's middle; uniform noise of peak 0.1: 0.1 / sqrt 3)",
          loop.rms(first + 240, first + pilot - 240), 0.1 / std::sqrt(3.0), 0.002);
    const FraAlignment* kept = fra_alignment_now(run, k1);
    check("run 1: an alignment kept (1 = yes)", kept != nullptr ? 1.0 : 0.0, 1.0, 0.0);
    if (kept == nullptr) return;
    check("  its offset (frames)", kept->offset_frames, offset, 0.01);
    check("  its quality (1 for a scaled, delayed copy)", kept->quality, 1.0, 0.001);
    check("  taken by a run's own pilot (1 = yes)", kept->by_run ? 1.0 : 0.0, 1.0, 0.0);
    check("  the pilot's length (s)", kept->seconds, 0.35, 0.0);
    const double kept_offset = kept->offset_frames;
    const auto kept_at = kept->at;

    // 2. The same streams: the run plays no pilot and uses the alignment kept.
    why = loop.stepped(run, cfg, k1, &first);
    check("run 2 (kept, same streams): started (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check("run 2: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    check_alignment_table("run 2", run, 0.5);
    check("run 2: the offset used is the one kept (frames)", run.info.offset_frames, kept_offset, 0.0);
    check("run 2: first window after the gap and the settling only (frames)",
          static_cast<double>(run.first) - (static_cast<double>(first) + offset), static_cast<double>(gap + settle), 0.0);
    check("run 2: silence before the first step, no pilot (largest |output| over the 0.10 s)",
          loop.peak(first, first + gap), 0.0, 0.0);
    check("run 2: found no alignment of its own (1 = none)", run.found_ready.load() ? 0.0 : 1.0, 1.0, 0.0);

    // 3. A reopened stream (other keys): the alignment is dropped and the run aligns again.
    why = loop.stepped(run, cfg, k2, &first);
    check("run 3 (a stream reopened): started (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check("run 3: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    check("run 3: first window after its own pilot (frames)",
          static_cast<double>(run.first) - (static_cast<double>(first) + offset), static_cast<double>(pilot + gap + settle),
          0.0);
    kept = fra_alignment_now(run, k2);
    check("run 3: the new alignment kept with the new streams (1 = yes)", kept != nullptr ? 1.0 : 0.0, 1.0, 0.0);
    if (kept == nullptr) return;
    const auto kept3_at = kept->at;

    // 4. A reference input: the run aligns on its own pilot, neither using nor replacing the alignment kept.
    FraSettings paired = cfg;
    paired.reference = 1;
    why = loop.stepped(run, paired, k2, &first);
    check("run 4 (reference input 2): started (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check("run 4: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    check_alignment_table("run 4", run, 0.5);
    check("run 4: first window after its own pilot (frames)",
          static_cast<double>(run.first) - (static_cast<double>(first) + offset), static_cast<double>(pilot + gap + settle),
          0.0);
    check("run 4: kept nothing (1 = none found)", run.found_ready.load() ? 0.0 : 1.0, 1.0, 0.0);
    kept = fra_alignment_now(run, k2);
    check("run 4: the alignment kept is still run 3's (1 = yes)",
          kept != nullptr && kept->at == kept3_at && kept->at != kept_at ? 1.0 : 0.0, 1.0, 0.0);

    // 5. Align delay (code 79): the pilot alone, found and kept; no steps follow it.
    why = loop.align(run, cfg, 0.5, k2, &first);
    check("Align delay 0.5 s: started (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check("Align delay: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    check_fra_text("Align delay: its end", run.message, "Delay aligned.");
    check("Align delay: counts no steps (total)", static_cast<double>(run.total), 0.0, 0.0);
    check("Align delay: no table (columns)", static_cast<double>(run.table.size()), 0.0, 0.0);
    check("Align delay: nothing after its pilot (largest |output| over the 0.5 s that follow)",
          loop.peak(first + 24000, first + 48000), 0.0, 0.0);
    kept = fra_alignment_now(run, k2);
    check("Align delay: kept (1 = yes)", kept != nullptr ? 1.0 : 0.0, 1.0, 0.0);
    if (kept == nullptr) return;
    check("  its offset (frames)", kept->offset_frames, offset, 0.01);
    check("  taken by Align delay, not by a run (1 = yes)", kept->by_run ? 0.0 : 1.0, 1.0, 0.0);
    check("  the pilot's length (s)", kept->seconds, 0.5, 0.0);
    fra_alignment_forget(run);
    check("forgotten: none kept (1 = none)", fra_alignment_now(run, k2) == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    {
        uint64_t unused = 0;
        check_fra_text("Align delay of 0.05 s", loop.align(run, cfg, 0.05, k2, &unused), "Align time: at least 0.1 s.");
        check_fra_text("Align delay of 20 s with rings of 524288 frames", loop.align(run, cfg, 20.0, k2, &unused),
                       "Align time exceeds the buffers.");
        FraSettings c = cfg;
        c.response = 5;
        check_fra_text("Align delay on response input 6 of 2", loop.align(run, c, 1.0, k2, &unused),
                       "No such response input.");
    }

    // 6. The acceptance (the user's choice): unrelated noise passes the former quality >= 0.02 at 0.35 s, 48 kHz, over
    // 24000 lags (its largest correlation about sqrt(2 ln 24000) / sqrt(16800) = 0.034), and stays under 6 / sqrt(N).
    {
        std::vector<float> x(pilot), y(pilot + FraLoop::kSearch);
        for (float& v : x) v = static_cast<float>(2.0 * loop.uniform() - 1.0);
        for (float& v : y) v = static_cast<float>(loop.gaussian());
        const DelayEstimate d = estimate_pilot_delay(x.data(), static_cast<uint32_t>(pilot), y.data(), y.size());
        std::printf("  (unrelated noise: largest correlation over the lags %.4f)\n", d.quality);
        check("unrelated noise, 0.35 s: above the former 0.02 (1 = yes)", d.quality >= 0.02 ? 1.0 : 0.0, 1.0, 0.0);
        check("unrelated noise, 0.35 s: under 6 / sqrt(16800) = 0.0463 (1 = yes)",
              d.quality < kFraPilotSigmas / std::sqrt(16800.0) ? 1.0 : 0.0, 1.0, 0.0);
    }
    loop.gain = 0.0;  // no path: noise of 0.05 rms alone at the response input
    loop.noise = 0.05;
    why = loop.stepped(run, cfg, k3, &first);
    check("no path, noise only: the run started (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check_fra_text("no path, noise only: the run's end", run.message, "No alignment signal found.");
    check("no path: kept nothing (1 = none)", fra_alignment_now(run, k3) == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    // A weak path: the pilot's rms 0.1 / sqrt 3 times g against noise of 0.05 rms, a per-sample signal-to-noise ratio
    // b = (0.0577 g / 0.05)^2 = 1e-3 (-30 dB) for g = 0.02739, and quality sqrt(b / (1 + b)) = 0.0316 with a scatter
    // of 1 / sqrt(N): 3 s (N = 144000) find it above 6 / sqrt(N) = 0.0158.
    loop.gain = 0.05 * std::sqrt(1e-3) / (0.1 / std::sqrt(3.0));
    why = loop.align(run, cfg, 3.0, k4, &first);
    check("weak path (-30 dB per sample), Align delay 3 s: complete (1 = yes)",
          why == nullptr && run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    kept = fra_alignment_now(run, k4);
    check("weak path: kept (1 = yes)", kept != nullptr ? 1.0 : 0.0, 1.0, 0.0);
    if (kept == nullptr) return;
    check("  its offset (frames)", kept->offset_frames, offset, 0.5);
    check("  its quality (sqrt(b / (1 + b)), scatter 1 / sqrt(144000) = 0.0026)", kept->quality,
          std::sqrt(1e-3 / (1.0 + 1e-3)), 0.008);

    // 7. The pilot's search (Sections 89.8 and 89.9): the run's search of 0.5 s (kSearch, 24000 frames) widened by
    // FraRun::pilot_search_extra_s, the engine's --pilot-search-s less 0.5 s: 0 by default, 1.5 s (72000 frames) for
    // --pilot-search-s 2; as far as the input ring holds it after the pilot, never below the search.
    {
        HeapStream ring19(kFs, uint64_t{1} << 19), ring16(kFs, uint64_t{1} << 16);  // largest write 480 frames
        check("fra_pilot_search: by default (extra 0), 0.35 s pilot, ring 2^19: the search alone, 24000 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, pilot, ring19.v, 0.0)), 24000.0, 0.0);
        check("fra_pilot_search: extra 1.5 s, 0.35 s pilot, ring 2^19: 24000 + 72000 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, pilot, ring19.v, 1.5)), 96000.0, 0.0);
        check("fra_pilot_search: extra 1.5 s, 9 s pilot, ring 2^19: what the ring holds after it, 524288 - 480 - "
              "432000 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, 432000, ring19.v, 1.5)), 91808.0, 0.0);
        check("fra_pilot_search: extra 1.5 s, 0.35 s pilot, ring 2^16: 65536 - 480 - 16800 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, pilot, ring16.v, 1.5)), 48256.0, 0.0);
        check("fra_pilot_search: extra 1.5 s, 1.25 s pilot, ring 2^16: never below the search, 24000 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, 60000, ring16.v, 1.5)), 24000.0, 0.0);
    }
    {
        FraLoop far;
        far.delay = 36000;  // 0.75 s, past the 0.5 s search, inside 2.0 s
        FraRun run1;  // the default: the search alone
        uint64_t at = 0;
        const char* w = far.stepped(run1, cfg, {2, 3, 1, 1}, &at);
        check("a 0.75 s path, by default: the run started (1 = no refusal)", w == nullptr ? 1.0 : 0.0, 1.0, 0.0);
        check_fra_text("  the run's end, the path past the 0.5 s search", run1.message, "No alignment signal found.");
        FraRun run2;
        run2.pilot_search_extra_s = 1.5;  // --pilot-search-s 2
        w = far.stepped(run2, cfg, {2, 1, 1, 1}, &at);
        check("a 0.75 s path, --pilot-search-s 2: the stepped run completes (1 = yes)",
              w == nullptr && run2.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
        check("  its offset (frames; kAhead + 36000)", run2.info.offset_frames, 5000.0 + 36000.0, 0.01);
        check_alignment_table("  the 0.75 s path", run2, 0.5);
        FraLoop farther;
        farther.delay = 100800;  // 2.1 s, past 24000 + 72000 frames
        FraRun run3;
        run3.pilot_search_extra_s = 1.5;
        w = farther.stepped(run3, cfg, {2, 2, 1, 1}, &at);
        check("a 2.1 s path, --pilot-search-s 2, past its search: the run started (1 = no refusal)",
              w == nullptr ? 1.0 : 0.0, 1.0, 0.0);
        check_fra_text("  the run's end", run3.message, "No alignment signal found.");
    }
}

// A stepped run whose points dwell differently (framework_plan.md, Section 90, Eq. 335), through the same loop: from
// 20 Hz to 2 kHz in 5 points with a minimum dwell of 240 ms, so that 20 Hz dwells 16 periods, 0.8 s, 63.2 Hz 16 of its
// periods, 0.253 s, and 200 Hz, 632 Hz and 2 kHz the minimum. Under the rule before every point dwelt 0.8 s.
static void check_fra_dwell_per_point() {
    std::printf("FRA dwell per point: a stepped run from 20 Hz to 2 kHz, each point the longer of 240 ms and 16 of its "
                "own periods (plan Section 90)\n");
    const FraSettings cfg = {20.0, 2000.0, -20.0, 0.07, 0.24, 5, 0, 0, -1, false, false, 0.0, 0.0, 0u, 0u, 0.0, 1u};
    const FraStreamKeys keys = {1, 1, 1, 1};
    FraLoop loop;
    FraRun run;
    uint64_t first = 0;
    const char* why = loop.stepped(run, cfg, keys, &first);
    check("dwell per point: started (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check("dwell per point: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    check_alignment_table("dwell per point", run, 0.5);
    check("dwell per point: the result's shortest dwell, 240 ms at 200 Hz to 2 kHz (s)", run.info.dwell_s, 0.24, 1e-12);
    check("dwell per point: the result's longest dwell, 16 periods of 20 Hz (s)", run.info.dwell_max_s, 0.8, 1e-12);
    // The schedule worked out here from Eq. 335 alone: the pilot (0.35 s) and 0.10 s of silence, then per step the
    // settle (70 ms), the step's own dwell, the 5 ms ramp down and the 20 ms gap, at 48 kHz.
    const uint64_t prelude = 16800 + 4800, settle = 3360, ramp = 240, gap = 960;
    uint64_t at = prelude, tone_end = 0;
    for (int k = 0; k < 5; ++k) {
        const double f = 20.0 * std::pow(100.0, k / 4.0);
        const uint64_t dwell = static_cast<uint64_t>(std::llround(std::max(0.24, 16.0 / f) * 48000.0));
        tone_end = at + settle + dwell;  // the end of this step's window, where its ramp down starts
        at = tone_end + ramp + gap;
    }
    check("dwell per point: the run's length from the dwells (frames; 129503 = 2.70 s, 0.8 s a point before: 236400)",
          static_cast<double>(at), 129503.0, 0.0);
    check("dwell per point: the last step's tone at full level just before its ramp (largest |output|; -20 dBFS)",
          loop.peak(first + tone_end - 480, first + tone_end), 0.1, 0.002);
    check("dwell per point: silence after the last ramp, through the gap and 0.1 s more (largest |output|)",
          loop.peak(first + tone_end + ramp, first + at + 4800), 0.0, 0.0);

    // The same run with a reference input, as the Impedance page runs its sweeps (U1 the reference, U2 the response,
    // normalization off; impedance_plan.md, Section 9.7): each step's window is read on both inputs over its own dwell.
    FraSettings paired = cfg;
    paired.reference = 1;
    why = loop.stepped(run, paired, keys, &first);
    check("dwell per point, reference input 2 (as the Impedance page): started (1 = no refusal)",
          why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check("dwell per point, reference input 2: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0,
          0.0);
    check_alignment_table("dwell per point, reference input 2", run, 0.5);
    double worst_coherence = 0.0;
    for (const auto& c : run.table)
        worst_coherence = std::max(worst_coherence, std::fabs(1.0 - static_cast<double>(c[5])));
    check("dwell per point, reference input 2: largest |1 - coherence| over the points", worst_coherence, 0.0, 1e-6);
    // H1 and the coherence compare the two inputs, which carry the same signal wherever a window lies; the THD reads
    // the response against the step's generated tone, so it shows that each window held its own tone at full level
    // (on another step's tone or on silence there is no fundamental to read, and the row stays empty)
    double worst_thd = -1e9;
    int thd_read = 0;
    for (const auto& c : run.table)
        if (std::isfinite(c[6])) {
            worst_thd = std::max(worst_thd, static_cast<double>(c[6]));
            ++thd_read;
        }
    check("dwell per point, reference input 2: points whose window held its tone (THD read)", thd_read, 5.0, 0.0);
    char thd_name[160];
    std::snprintf(thd_name, sizeof thd_name, "dwell per point, reference input 2: largest THD over the points, %.1f dBc, "
                  "below -100 dBc (a pure tone; 1 = yes)", worst_thd);
    check(thd_name, worst_thd < -100.0 ? 1.0 : 0.0, 1.0, 0.0);
    check("dwell per point, reference input 2: the result's shortest dwell (s)", run.info.dwell_s, 0.24, 1e-12);
    check("dwell per point, reference input 2: the result's longest dwell, 16 periods of 20 Hz (s)",
          run.info.dwell_max_s, 0.8, 1e-12);
    check("dwell per point, reference input 2: the last step's tone at full level just before its ramp (largest "
          "|output|)", loop.peak(first + tone_end - 480, first + tone_end), 0.1, 0.002);
    check("dwell per point, reference input 2: silence after the last ramp, through the gap and 0.1 s more (largest "
          "|output|)", loop.peak(first + tone_end + ramp, first + at + 4800), 0.0, 0.0);
}

// The automatic refinement's passes inside a stepped run (fra_run.cpp; framework_plan.md, Section 108.10): a device
// with a resonance (a biquad low-pass at 1.1 kHz, Q 5, times 0.5: +8 dB at its peak) measured from 300 Hz to 3 kHz in 6
// points, the rule on with the decided settings. Each pass's points must be the rule's on the table measured before it
// (replayed here as the worker applies it: the table's levels, phases and SNRs as stored, on ln f of the steps' exact
// frequencies, a frequency the table could not tell from another's left out), and every point the device's response,
// the passes placed by the run's own offset without a pilot.
static void check_fra_refinement() {
    std::printf("FRA automatic refinement: passes inside a stepped run, the rule's points measured on the run's "
                "alignment (plan Section 108.10)\n");
    const double f0 = 1100.0, q = 5.0;
    const double w0 = 2.0 * kPiD * f0 / kFs, alpha = std::sin(w0) / (2.0 * q), cw = std::cos(w0), a0 = 1.0 + alpha;
    const double b[3] = {(1.0 - cw) / 2.0 / a0, (1.0 - cw) / a0, (1.0 - cw) / 2.0 / a0};
    const double a[3] = {1.0, -2.0 * cw / a0, (1.0 - alpha) / a0};
    const auto device = [&](double f) {  // the response on input 0 re the output, 0.5 times the biquad's
        const std::complex<double> z1 = std::polar(1.0, -2.0 * kPiD * f / kFs), z2 = z1 * z1;
        return 0.5 * (b[0] + b[1] * z1 + b[2] * z2) / (a[0] + a[1] * z1 + a[2] * z2);
    };
    const FraSettings cfg = {300.0, 3000.0, -20.0, 0.01, 0.02, 6, 0, 0, -1, false, false, 0.0, 0.0, 0u, 0u, 0.0, 1u};
    const FraStreamKeys keys = {7, 7, 7, 7};
    // the grid's frequencies as prepare_steps places them
    std::vector<double> grid;
    for (int k = 0; k < 6; ++k) grid.push_back(cfg.low_hz * std::pow(cfg.high_hz / cfg.low_hz, k / 5.0));
    grid.back() = cfg.high_hz;
    const double grid_step = std::log(cfg.high_hz / cfg.low_hz) / 5.0;
    // The run's table replayed: the grid's columns, then each pass's, the rule's on the columns before it. Returns ""
    // or the first disagreement, with the passes and points added.
    const auto replay = [&](const FraRun& run, const RefineSettings& s, int* passes, int64_t* added) -> std::string {
        std::vector<double> freq;  // the columns' exact frequencies, as the worker keeps them
        size_t next = 0;
        for (; next < grid.size(); ++next) {
            if (next >= run.table.size() || run.table[next][0] != static_cast<float>(grid[next]))
                return "grid column " + std::to_string(next);
            freq.push_back(grid[next]);
        }
        *passes = 0;
        *added = 0;
        for (;;) {
            std::vector<size_t> order(freq.size());
            for (size_t i = 0; i < order.size(); ++i) order[i] = i;
            std::stable_sort(order.begin(), order.end(), [&](size_t x, size_t y) { return freq[x] < freq[y]; });
            std::vector<RefinePoint> pts;
            std::vector<double> have;
            for (size_t i : order) {
                const auto& c = run.table[i];
                pts.push_back({std::log(freq[i]), c[1], c[2], refine_sigma_db(c[10])});
                have.push_back(freq[i]);
            }
            const int64_t room = s.cap > 0 ? s.cap - *added : -1;
            if (room == 0) break;
            std::vector<double> pass;
            for (double u : refine_positions(pts, grid_step, s, room)) {
                const double f = std::exp(u);
                const float ff = static_cast<float>(f);
                const auto above = std::lower_bound(have.begin(), have.end(), f);
                if ((above != have.end() && static_cast<float>(*above) == ff) ||
                    (above != have.begin() && static_cast<float>(*(above - 1)) == ff) ||
                    (!pass.empty() && static_cast<float>(pass.back()) == ff))
                    continue;
                pass.push_back(f);
            }
            if (pass.empty()) break;
            for (double f : pass) {
                if (next >= run.table.size() || run.table[next][0] != static_cast<float>(f))
                    return "pass " + std::to_string(*passes + 1) + ", column " + std::to_string(next);
                freq.push_back(f);
                ++next;
            }
            ++*passes;
            *added += static_cast<int64_t>(pass.size());
        }
        if (next != run.table.size()) return std::to_string(run.table.size() - next) + " columns beyond the rule's";
        return "";
    };
    // Every point against the device's response. A run without a reference input aligns on its pilot through the
    // device, whose group delay moves the correlation's peak: its offset exceeds the path's delay (kAhead + kDelay) by
    // delta frames, and every point it measures, the grid's and the passes' alike, carries the phase 360 f delta / fs
    // on top of the device's; a point measured on another offset would not.
    const auto accuracy = [&](const FraRun& run, double* worst_db, double* worst_deg) {
        *worst_db = *worst_deg = 0.0;
        const double delta = run.info.reference_channel >= 0
            ? 0.0 : run.info.offset_frames - static_cast<double>(FraLoop::kAhead + FraLoop::kDelay);
        std::printf("  (the alignment's offset beyond the path's delay: %.3f frames)\n", delta);
        size_t at = 0;
        for (size_t i = 0; i < run.table.size(); ++i) {
            const auto& c = run.table[i];
            const double f = static_cast<double>(c[0]);
            const std::complex<double> h = device(f);
            *worst_db = std::max(*worst_db, std::fabs(static_cast<double>(c[1]) - 20.0 * std::log10(std::abs(h))));
            const double expect = std::arg(h) * 180.0 / kPiD + 360.0 * f * delta / kFs;
            const double e = std::fabs(std::remainder(static_cast<double>(c[2]) - expect, 360.0));
            if (e > *worst_deg) {
                *worst_deg = e;
                at = i;
            }
        }
        if (!run.table.empty())
            std::printf("  (the largest phase error at column %zu of %zu, %.3f Hz)\n", at, run.table.size(),
                        static_cast<double>(run.table[at][0]));
    };
    RefineSettings on;  // the decided settings: T 2 dB, R 100, k 3, a cap of 200, the phase and trend tests off
    on.on = true;
    for (int with_reference = 0; with_reference < 2; ++with_reference) {
        const char* label = with_reference ? "refinement, reference input 2" : "refinement, single input";
        FraLoop loop;
        loop.filtered = true;
        std::copy(b, b + 3, loop.fb);
        std::copy(a, a + 3, loop.fa);
        FraRun run;
        run.refine_next = on;  // as code 89 sets it
        FraSettings c = cfg;
        c.reference = with_reference ? 1 : -1;
        uint64_t first = 0;
        const char* why = loop.stepped(run, c, keys, &first);
        char name[256];
        std::snprintf(name, sizeof name, "%s: started (1 = no refusal)", label);
        check(name, why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
        std::snprintf(name, sizeof name, "%s: complete (1 = yes)", label);
        check(name, run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
        std::snprintf(name, sizeof name, "%s: code 89's setting taken by the start (1 = cleared)", label);
        check(name, run.refine_next.on ? 0.0 : 1.0, 1.0, 0.0);
        int passes = 0;
        int64_t added = 0;
        const std::string disagree = replay(run, on, &passes, &added);
        std::printf("  (%s: %d passes, %lld points added: %s)\n", label, passes, static_cast<long long>(added),
                    disagree.empty() ? "every column the grid's or the rule's" : disagree.c_str());
        std::snprintf(name, sizeof name, "%s: the table's columns the grid's, then each pass's the rule's (1 = yes)",
                      label);
        check(name, disagree.empty() ? 1.0 : 0.0, 1.0, 0.0);
        std::snprintf(name, sizeof name, "%s: passes posted (as replayed)", label);
        check(name, run.passes, passes, 0.0);
        std::snprintf(name, sizeof name, "%s: points added (as replayed, some)", label);
        check(name, static_cast<double>(run.added), static_cast<double>(added > 0 ? added : -1), 0.0);
        std::snprintf(name, sizeof name, "%s: the status's steps, the grid's 6 and those added", label);
        check(name, run.total, 6.0 + static_cast<double>(added), 0.0);
        std::snprintf(name, sizeof name, "%s: steps measured", label);
        check(name, run.done.load(), 6.0 + static_cast<double>(added), 0.0);
        double worst_db = 0.0, worst_deg = 0.0;
        accuracy(run, &worst_db, &worst_deg);
        std::snprintf(name, sizeof name, "%s: largest |gain - the device's| over every point (dB)", label);
        check(name, worst_db, 0.0, 0.02);
        std::snprintf(name, sizeof name, "%s: largest |phase - the device's and the alignment's| over every point "
                      "(degrees)", label);
        check(name, worst_deg, 0.0, 0.2);
    }
    // the cap: 5 points added at most
    {
        FraLoop loop;
        loop.filtered = true;
        std::copy(b, b + 3, loop.fb);
        std::copy(a, a + 3, loop.fa);
        FraRun run;
        RefineSettings capped = on;
        capped.cap = 5;
        run.refine_next = capped;
        uint64_t first = 0;
        loop.stepped(run, cfg, keys, &first);
        int passes = 0;
        int64_t added = 0;
        const std::string disagree = replay(run, capped, &passes, &added);
        check("refinement, a cap of 5: the columns the grid's and the rule's (1 = yes)", disagree.empty() ? 1.0 : 0.0,
              1.0, 0.0);
        check("refinement, a cap of 5: points added", static_cast<double>(run.added), 5.0, 0.0);
    }
    // a run started without code 89 does not refine
    {
        FraLoop loop;
        loop.filtered = true;
        std::copy(b, b + 3, loop.fb);
        std::copy(a, a + 3, loop.fa);
        FraRun run;
        uint64_t first = 0;
        loop.stepped(run, cfg, keys, &first);
        check("no code 89: the grid's 6 points only", static_cast<double>(run.table.size()), 6.0, 0.0);
    }
}

// ---- automatic refinement's rule (refine.h; framework_plan.md, Sections 108 and 108.10) --------------------------

// The rule's passes on a known response over the FRA page's default grid, 100 Hz to 10 kHz in 20 log-spaced points,
// as scripts_archive/auto_refinement/refine_check_references.py runs them: every point measured exactly, each with the
// same SNR (NaN: no noise margin), passes until no interval qualifies or the cap is reached.
struct RefineOutcome {
    int passes = 0;
    int64_t added = 0;
    double highest = 0.0, lowest = 0.0;  // dB
    double smallest = 0.0;               // the smallest spacing on ln f over the finest spacing allowed
};

template <class Response>
static RefineOutcome refine_outcome(Response response, const RefineSettings& s, double snr_db) {
    const double lo = 100.0, hi = 10000.0;
    const int n = 20;
    std::vector<double> f(n);
    for (int i = 0; i < n; ++i) f[i] = lo * std::pow(hi / lo, static_cast<double>(i) / (n - 1));
    f[n - 1] = hi;
    const double grid_step = std::log(f[1] / f[0]);
    const double sigma = refine_sigma_db(snr_db);
    const auto point = [&](double u) {
        const std::complex<double> h = response(std::exp(u));
        return RefinePoint{u, 20.0 * std::log10(std::abs(h)), std::arg(h) * 180.0 / kPiD, sigma};
    };
    std::vector<RefinePoint> pts;
    for (double x : f) pts.push_back(point(std::log(x)));
    RefineOutcome out;
    for (;;) {
        const int64_t room = s.cap > 0 ? s.cap - out.added : -1;
        const std::vector<double> next = refine_positions(pts, grid_step, s, room);
        if (next.empty()) break;
        ++out.passes;
        out.added += static_cast<int64_t>(next.size());
        for (double u : next) pts.push_back(point(u));
        std::sort(pts.begin(), pts.end(), [](const RefinePoint& a, const RefinePoint& b) { return a.u < b.u; });
    }
    out.highest = out.lowest = pts[0].level_db;
    out.smallest = 1e300;
    for (size_t i = 0; i < pts.size(); ++i) {
        out.highest = std::max(out.highest, pts[i].level_db);
        out.lowest = std::min(out.lowest, pts[i].level_db);
        if (i > 0) out.smallest = std::min(out.smallest, (pts[i].u - pts[i - 1].u) / (grid_step / s.finest));
    }
    return out;
}

static void check_refine() {
    std::printf("automatic refinement's rule on known responses over the FRA's default grid, against "
                "refine_check_references.py (plan Section 108.10)\n");
    using cd = std::complex<double>;
    const auto lowpass2 = [](double f0, double q) {
        return [=](double f) {
            const cd s(0.0, f / f0);
            return 1.0 / (1.0 + s / q + s * s);
        };
    };
    const auto notch = [](double f0, double q, double depth_db) {
        return [=](double f) {
            const cd s(0.0, f / f0);
            const double zp = 1.0 / (2.0 * q), zz = zp * std::pow(10.0, depth_db / 20.0);
            return (1.0 + 2.0 * zz * s + s * s) / (1.0 + 2.0 * zp * s + s * s);
        };
    };
    const auto butter4 = [](double f0) {
        return [=](double f) {
            const cd s(0.0, f / f0);
            cd h = 1.0;
            for (double q : {0.54119610, 1.30656296}) h = h / (1.0 + s / q + s * s);
            return h;
        };
    };
    const auto flat = [](double) { return cd(1.0, 0.0); };
    const auto delayed = [](double tau) { return [=](double f) { return std::exp(cd(0.0, -2.0 * kPiD * f * tau)); }; };
    const double nan = std::numeric_limits<double>::quiet_NaN();
    RefineSettings s;  // the decided defaults: T 2 dB, R 200, k 3; no cap here, the phase and trend tests off
    s.on = true;
    s.cap = 0;
    struct Expect {
        int passes;
        int64_t added;
        double highest, lowest, smallest;
    };
    const auto compare = [](const char* what, const RefineOutcome& o, const Expect& e) {
        std::printf("  %s\n", what);
        check("    passes", o.passes, e.passes, 0);
        check("    points added", static_cast<double>(o.added), static_cast<double>(e.added), 0);
        check("    highest level measured (dB)", o.highest, e.highest, 1e-8);
        check("    lowest level measured (dB)", o.lowest, e.lowest, 1e-8);
        check("    smallest spacing over the finest", o.smallest, e.smallest, 1e-6);
    };
    compare("resonance, Q 50 at 1.1 kHz: the 3563A's test with the extreme test", refine_outcome(lowpass2(1100.0, 50.0), s, nan),
            {4, 65, 33.977617943, -38.238573840, 1.25});
    compare("notch, 40 dB deep, Q 5 at 1 kHz: its depth found by the extreme test",
            refine_outcome(notch(1000.0, 5.0, -40.0), s, nan), {3, 53, -0.001771911, -40.000000000, 1.052631579});
    compare("Butterworth, 4th order at 1 kHz", refine_outcome(butter4(1000.0), s, nan),
            {1, 37, -0.000000044, -80.000000044, 40.0});
    compare("flat: nothing added", refine_outcome(flat, s, nan), {0, 0, 0.0, 0.0, 200.0});
    {
        RefineSettings p = s;
        p.phase = true;  // P = 30 degrees
        compare("flat delayed by 1 ms, the phase test on", refine_outcome(delayed(1e-3), p, nan),
                {4, 106, 0.0, 0.0, 4.166666667});
    }
    {
        RefineSettings t = s;
        t.trend = true;
        compare("Butterworth at 1 kHz, the trend test in place of the 3563A's", refine_outcome(butter4(1000.0), t, nan),
                {1, 2, -0.000000044, -80.000000044, 100.0});
    }
    compare("resonance at 1.1 kHz, every point at 20 dB SNR (3 sigma of a difference 2.61 dB)",
            refine_outcome(lowpass2(1100.0, 50.0), s, 20.0), {3, 52, 33.849776761, -38.238573840, 2.5});
    compare("resonance at 1.1 kHz, every point at 40 dB SNR: as without noise",
            refine_outcome(lowpass2(1100.0, 50.0), s, 40.0), {4, 65, 33.977617943, -38.238573840, 1.25});
    {
        RefineSettings c = s;
        c.cap = 20;
        compare("resonance at 1.1 kHz, a cap of 20 points", refine_outcome(lowpass2(1100.0, 50.0), c, nan),
                {1, 20, 33.243203135, -38.238573840, 18.181818182});
    }
    {
        RefineSettings r = s;
        r.finest = 10.0;
        compare("resonance at 1.1 kHz, the finest spacing 1/10 of the grid's", refine_outcome(lowpass2(1100.0, 50.0), r, nan),
                {2, 39, 33.243203135, -38.238573840, 1.0});
    }
    check("a point's scatter at 20 dB SNR, (20 / ln 10) / sqrt(2 SNR) (dB)", refine_sigma_db(20.0), 0.614185146371, 1e-11);
    check("  its phase's scatter, 1 / sqrt(2 SNR) rad (degrees)", refine_phase_sigma_deg(refine_sigma_db(20.0)),
          4.051423422707, 1e-11);
    check("3 sigma of a difference of two points at 22.298 dB SNR (dB)", 3.0 * std::sqrt(2.0) * refine_sigma_db(22.298111320404),
          2.0, 1e-9);
    check("a point without an SNR: no margin (dB)", refine_sigma_db(nan), 0.0, 0.0);
    // the phase-only quantity (the Sweeps page comparing the phase): levels NaN, the phase test alone
    {
        RefineSettings p = s;
        p.phase = true;
        std::vector<RefinePoint> pts = {{0.0, nan, 0.0, 0.0}, {1.0, nan, 50.0, 0.0}, {2.0, nan, 60.0, 0.0}};
        const std::vector<double> next = refine_positions(pts, 1.0, p, -1);
        // a turn of 50 degrees weighs T 50 / 30 = 3.33 dB, so ceil(3.33 / 2) - 1 = 1 point; 10 degrees splits nothing
        check("phase alone, turns of 50 and 10 degrees: one point added", static_cast<double>(next.size()), 1.0, 0);
        check("  in the middle of the first interval", next.empty() ? nan : next[0], 0.5, 1e-12);
    }
}

// The live retune of a fixed oscillator (command 76, LOCKIN_RETUNE; interfaces.md, Section 16.8): the bank's
// lockin_retune and the fast demodulators' fast_retune.
// Auto phase from the newest 10 time constants of settled outputs, the user's choice (interfaces.md, Section 16.4;
// framework_plan.md, Section 58): asked while too few are in hand it waits and says the time it still needs, then
// applies on its own; it averages the newest 10 time constants only, whatever the statistics window; a Set, a Restart
// and a restart of every filter cancel a wait, and a retune starts its sums again while the wait goes on.
static void check_autophase() {
    std::printf("lock-in: auto phase from the newest 10 time constants of settled outputs\n");
    const double fs = kFs, f = 1000.0, A = 0.2, tau = 0.05;  // 4 poles of 50 ms (demod_defaults): 10 tau = 0.5 s
    const double th1 = 0.4, th2 = -1.1;
    // x = A sin(2 pi f n / fs + theta) from capture index `first` on: the fixed oscillator's sine at phase theta
    auto tone = [&](uint64_t first, uint64_t count, double th) {
        std::vector<float> x(count);
        for (uint64_t i = 0; i < count; ++i)
            x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(first + i) / fs + th));
        return x;
    };
    auto feed = [&](LockinBank* k, uint64_t* at, double seconds, double th) {
        const std::vector<float> x = tone(*at, static_cast<uint64_t>(std::llround(seconds * fs)), th);
        std::vector<LockinOutput> out(4096);
        for (uint64_t i = 0; i < x.size(); i += 480) {
            const uint64_t m = std::min<uint64_t>(480, x.size() - i);
            lockin_feed(k, x.data() + i, *at + i, m, out.data(), static_cast<uint32_t>(out.size()));
        }
        *at += x.size();
    };
    auto start = [&](LockinBank* k, double* settle) {
        lockin_init(k, fs, 1);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = f;
        lockin_set_demod(k, 0, &c, nullptr, nullptr);
        lockin_set_rate(k, 100.0);  // outputs every 10 ms
        *settle = k->d[0].settle_s;  // the chain's, with the means at this rate's D
    };
    auto state = [](const LockinBank* k, double* off, double* left) {
        return static_cast<double>(lockin_autophase_state(k, 0, off, left));
    };
    double off = 0.0, left = 0.0, settle = 0.0;
    {
        LockinBank k;
        start(&k, &settle);
        uint64_t at = 0;
        feed(&k, &at, 0.25, th1);
        check("asked 0.25 s after the Set, the filter still settling: it waits (2 = waiting)",
              static_cast<double>(lockin_autophase(&k, 0)), LOCKIN_AP_WAITING, 0);
        state(&k, &off, &left);
        check("waiting: the offset stays as set (rad)", off, 0.0, 0.0);
        check("waiting: the time still needed, the settling still to come and 10 tau (s)", left,
              settle - 0.25 + 10.0 * tau, 1e-9);
        feed(&k, &at, settle - 0.25 + 10.0 * tau - 0.05, th1);
        check("50 ms short of 10 tau of settled outputs: still waiting (2 = waiting)", state(&k, &off, &left),
              LOCKIN_AP_WAITING, 0);
        check("  the time still needed: 50 ms, to within an output (s)", left, 0.05, 0.0101);
        feed(&k, &at, 0.1, th1);
        check("100 ms later: applied on its own (1 = applied)", state(&k, &off, &left), LOCKIN_AP_APPLIED, 0);
        // The 10 tau start as the filter has settled to 99 %, when the start-up transient of the 2 f term, which the
        // first section passes at about 1 / (4 pi f tau) = 1/628 of its size at first, still turns the phase by about
        // 1e-6 rad: hence 1e-5 rad here, and 1e-6 FS on outputs of 0.14 FS.
        check("  the new offset equals the tone's phase (rad)", off, th1, 1e-5);
        check("  the latest output turned with it: Y (FS)", k.d[0].Y, 0.0, 1e-6);
        check("  the latest output turned with it: X equals R (FS)", k.d[0].X, A / std::sqrt(2.0), 1e-6);
        feed(&k, &at, 0.2, th1);
        check("  the outputs 0.2 s after it: Y, no kick from the turn (FS)", k.d[0].Y, 0.0, 1e-6);
        lockin_free(&k);
    }
    {
        // the tone's phase steps from th1 to th2 after 2 s; 1.5 s later the newest 10 tau lie 1 to 1.5 s after the
        // step, when the four sections have let through all but about 3e-6 of it
        LockinBank k;
        start(&k, &settle);
        lockin_set_stats(&k, 3.0, false);  // a statistics window of 3 s, holding both phases
        uint64_t at = 0;
        feed(&k, &at, 2.0, th1);
        feed(&k, &at, 1.5, th2);
        double mx, my;
        lockin_stats(&k, 0, &mx, &my, nullptr, nullptr);
        std::printf("  the statistics window's mean phase (3 s, both phases), the rule before: %.4f rad\n",
                    std::atan2(my, mx));
        check("phase stepped 1.5 s ago: applied at once (1 = applied)", static_cast<double>(lockin_autophase(&k, 0)),
              LOCKIN_AP_APPLIED, 0);
        state(&k, &off, nullptr);
        check("  the offset is the phase after the step: the newest 10 tau only (rad)", off, th2, 1e-5);
        lockin_free(&k);
    }
    {
        LockinBank k;
        start(&k, &settle);
        lockin_set_stats(&k, 0.1, false);  // a statistics window of 0.1 s, a fifth of 10 tau
        uint64_t at = 0;
        feed(&k, &at, 1.5, th1);
        check("statistics window 0.1 s, shorter than 10 tau: applied at once all the same (1 = applied)",
              static_cast<double>(lockin_autophase(&k, 0)), LOCKIN_AP_APPLIED, 0);
        state(&k, &off, nullptr);
        check("  the offset equals the tone's phase (rad)", off, th1, 1e-6);
        lockin_free(&k);
    }
    {
        LockinBank k;
        start(&k, &settle);
        uint64_t at = 0;
        feed(&k, &at, 0.25, th1);
        lockin_autophase(&k, 0);
        lockin_restart_demod(&k, 0, at);
        check("a Restart while it waits cancels it (0 = none)", state(&k, &off, &left), LOCKIN_AP_NONE, 0);
        lockin_autophase(&k, 0);
        lockin_restart(&k, at);
        check("a restart of every filter while it waits cancels it (0 = none)", state(&k, &off, &left), LOCKIN_AP_NONE, 0);
        lockin_autophase(&k, 0);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = f;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        check("a Set while it waits cancels it (0 = none)", state(&k, &off, &left), LOCKIN_AP_NONE, 0);
        feed(&k, &at, 1.5, th1);
        lockin_autophase(&k, 0);
        state(&k, &off, nullptr);
        check("asked again with 1.5 s in hand: the offset equals the tone's phase (rad)", off, th1, 1e-6);
        lockin_free(&k);
    }
    {
        LockinBank k;
        start(&k, &settle);
        uint64_t at = 0;
        feed(&k, &at, 1.5, th1);
        lockin_autophase(&k, 0);  // applied: 1.5 s holds the settling (0.51 s at this rate) and 10 tau
        state(&k, &off, nullptr);
        check("before the retune: applied, the offset equals the phase (rad)", off, th1, 1e-6);
        DemodConfig c = demod_defaults();  // Set again, at phase offset 0: the filter from rest
        c.ref = REF_OSCILLATOR;
        c.freq = f;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        feed(&k, &at, 0.25, th1);
        lockin_autophase(&k, 0);
        bool restarted = true;
        lockin_retune(&k, 0, 1100.0, at, &restarted);
        check("a retune while it waits: the wait goes on (2 = waiting)", state(&k, &off, &left), LOCKIN_AP_WAITING, 0);
        check("  the time still needed: the settling from the retune and 10 tau, the sums started again (s)", left,
              settle + 10.0 * tau, 1e-9);
        lockin_free(&k);
    }
}

static void check_lockin_retune() {
    std::printf("lock-in: a fixed oscillator retuned live (command 76)\n");
    const double fs = kFs, A1 = 0.2, p1 = 0.3, f1 = 1000.0, A2 = 0.1, p2 = 1.1, f2 = 1500.0;
    auto signal = [&](uint64_t i) {  // two tones, so that a retune from f1 to f2 reads the second one
        const double t = static_cast<double>(i) / fs;
        return static_cast<float>(A1 * std::cos(2.0 * kPiD * f1 * t + p1) + A2 * std::cos(2.0 * kPiD * f2 * t + p2));
    };
    // 1. The bank: demodulator 0 retuned from f1 to f2; demodulator 1 set at f2 at the same frame, for the phase.
    {
        const uint64_t n = 5 * kFs;
        std::vector<float> x(n);
        for (uint64_t i = 0; i < n; ++i) x[i] = signal(i);
        LockinBank k;
        lockin_init(&k, fs, 1);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = f1;
        c.tau = 0.02;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        lockin_set_rate(&k, 100.0);
        uint64_t next = 0;
        LockinOutput last = {};
        auto feed = [&](double seconds) {
            const uint64_t end = std::min<uint64_t>(n, next + static_cast<uint64_t>(seconds * fs));
            std::vector<LockinOutput> out(500);
            for (; next < end; next += 480) {
                const uint64_t m = std::min<uint64_t>(480, end - next);
                const uint32_t got = lockin_feed(&k, x.data() + next, next, m, out.data(), 500);
                if (got) last = out[got - 1];
            }
        };
        feed(2.0);
        check("before: settled at f1 (1 = yes)", lockin_settled(&k, 0), 1, 0);
        check("before: R at f1 (FS rms)", std::hypot(last.xy[0], last.xy[1]), A1 / std::sqrt(2.0), 1e-4);
        const Demodulator* d = &k.d[0];
        const uint64_t n0 = k.next_index, P_before = d->osc_base + d->osc_step * n0;
        double zr[4], zi[4];
        std::memcpy(zr, d->zr, sizeof(zr));
        std::memcpy(zi, d->zi, sizeof(zi));
        const uint32_t held = d->hcount;
        bool restarted = true;
        const char* problem = lockin_retune(&k, 0, f2, n0, &restarted);
        check("retune to f2: accepted (1 = yes)", problem == nullptr, 1, 0);
        check("retune to f2: the sections' filter not started again (1 = started)", restarted, 0, 0);
        check("the oscillator's phase at the retune frame kept exactly (1 = equal)",
              d->osc_base + d->osc_step * n0 == P_before, 1, 0);
        check("the oscillator's step is f2's (1 = equal)", d->osc_step == nco_step(f2, fs), 1, 0);
        check("the sections' state kept (1 = equal)",
              std::memcmp(zr, d->zr, sizeof(zr)) == 0 && std::memcmp(zi, d->zi, sizeof(zi)) == 0, 1, 0);
        check("the statistics kept (outputs held)", d->hcount, held, 0);
        check("the settled flag waits again (1 = settled)", lockin_settled(&k, 0), 0, 0);
        c.freq = f2;
        lockin_set_demod(&k, 1, &c, nullptr, nullptr);  // a fresh Set at f2 at the same frame: phase base 0
        feed(2.0);
        check("2 s after: settled at f2 (1 = yes)", lockin_settled(&k, 0), 1, 0);
        const double r0 = std::hypot(last.xy[0], last.xy[1]), t0 = std::atan2(last.xy[1], last.xy[0]);
        const double t1 = std::atan2(last.xy[3], last.xy[2]);
        check("2 s after: R at f2 (FS rms)", r0, A2 / std::sqrt(2.0), 1e-4);
        // Z = LP{x exp(-i P)}: the retuned oscillator's phase is the fresh one's plus the base, so theta is less by it
        const double want = t1 - nco_radians(d->osc_base);
        check("2 s after: its phase, the fresh Set's less the phase base (rad, wrapped)",
              std::remainder(t0 - want, 2.0 * kPiD), 0.0, 1e-4);
        check("2 s after: the fresh Set's R at f2 alike (FS rms)",
              std::hypot(last.xy[2], last.xy[3]), A2 / std::sqrt(2.0), 1e-4);

        // refusals change nothing
        const uint64_t step = d->osc_step, base = d->osc_base;
        const char* why = lockin_retune(&k, 5, f1, k.next_index, nullptr);
        check("demodulator 6, off: refused as 'demodulator is off' (1 = yes)",
              why != nullptr && std::strcmp(why, "demodulator is off") == 0, 1, 0);
        why = lockin_retune(&k, 0, 0.0, k.next_index, nullptr);
        check("0 Hz: refused (1 = yes)", why != nullptr && std::strcmp(why, "oscillator Hz must be above 0") == 0, 1, 0);
        why = lockin_retune(&k, 0, 0.5 * fs, k.next_index, nullptr);
        check("fs/2: refused (1 = yes)",
              why != nullptr && std::strcmp(why, "h times Hz must be below fs/2") == 0, 1, 0);
        why = lockin_retune(&k, 8, f1, k.next_index, nullptr);
        check("demodulator 9, beyond the bank: refused (1 = yes)", why != nullptr, 1, 0);
        DemodConfig g = demod_defaults();
        g.ref = REF_PLL;
        g.pll = 0;
        lockin_set_demod(&k, 2, &g, nullptr, nullptr);
        why = lockin_retune(&k, 2, f1, k.next_index, nullptr);
        check("a demodulator on a PLL: refused as 'reference is not an oscillator' (1 = yes)",
              why != nullptr && std::strcmp(why, "reference is not an oscillator") == 0, 1, 0);
        check("the refusals left demodulator 1's oscillator alone (1 = yes)", d->osc_step == step && d->osc_base == base,
              1, 0);
        const char* replies[] = {"demodulator is off", "reference is not an oscillator", "oscillator Hz must be above 0",
                                 "h times Hz must be below fs/2", "retuned, mean started again"};
        size_t longest = 0;
        for (const char* r : replies) longest = std::max(longest, std::strlen(r));
        check("the replies fit CommandRecord::reply[64] (longest, characters)", static_cast<double>(longest) < 64, 1, 0);

        // a Set after a retune starts from phase base 0 again
        c.freq = f1;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        check("a Set after a retune: phase base 0 (1 = yes)", d->osc_base == 0, 1, 0);

        // the synchronous mean: its length follows the new period, and it starts again
        DemodConfig s = demod_defaults();
        s.ref = REF_OSCILLATOR;
        s.freq = f1;
        s.poles = 0;
        s.sync_periods = 2;
        lockin_set_demod(&k, 3, &s, nullptr, nullptr);
        check("synchronous mean of 2 periods at 1 kHz: L (frames)", static_cast<double>(k.d[3].L), 96, 0);
        feed(0.5);
        why = lockin_retune(&k, 3, f2, k.next_index, &restarted);
        check("synchronous mean retuned to 1.5 kHz: accepted (1 = yes)", why == nullptr, 1, 0);
        check("  its mean started again (1 = yes)", restarted, 1, 0);
        check("  L at 1.5 kHz (frames)", static_cast<double>(k.d[3].L), 64, 0);
        check("  its statistics start again (outputs held)", k.d[3].hcount, 0, 0);
        feed(0.5);
        check("  0.5 s after: settled again (1 = yes)", lockin_settled(&k, 3), 1, 0);
        lockin_free(&k);
    }
    // 2. A fast demodulator: one section of 20 ms at f1, retuned to f2 after 0.5 s, on f2's tone alone (one section
    //    leaves the 2f term at 1/(4 pi f2 tau) = 1/377 of R).
    {
        const double tau = 20e-3;
        auto tone2 = [&](uint64_t i) {
            return static_cast<float>(A2 * std::cos(2.0 * kPiD * f2 * static_cast<double>(i) / fs + p2));
        };
        FastLockin* f = new FastLockin;
        fast_init(f, fs, nullptr);
        FastConfig c = {true, 0, FAST_OSCILLATOR, 0, f1, 1, 0.0, 1, tau};
        fast_set(f, 0, &c);
        TestRing ring(1 << 16, 1);
        fast_feed(f, &ring.r, 0);
        std::vector<float> pkt(480);
        uint64_t written = 0;
        FastOut o = {};
        auto feed = [&](uint64_t frames) {
            for (uint64_t done = 0; done < frames; done += 480) {
                for (uint32_t i = 0; i < 480; ++i) pkt[i] = tone2(written + i);
                ring.write(pkt.data(), 480);
                written += 480;
                fast_feed(f, &ring.r, ring_write_count(&ring.r));
            }
            fast_latest(f, 0, &o);
        };
        feed(kFs / 2);
        check("fast, before: valid (1 = yes)", o.valid, 1, 0);
        const uint64_t phase_before = f->osc_phase[0];
        const char* why = fast_retune(f, 0, f2);
        check("fast retune to f2: accepted (1 = yes)", why == nullptr, 1, 0);
        feed(480);
        check("fast, one packet after: the phase accumulator went on at the new step (1 = yes)",
              f->osc_phase[0] == phase_before + 480 * nco_step(f2, fs), 1, 0);
        check("fast, one packet after: not valid while the section settles again (1 = valid)", o.valid, 0, 0);
        feed(3 * kFs / 10);
        check("fast, 0.3 s after: valid (1 = yes)", o.valid, 1, 0);
        check("fast, 0.3 s after: R at f2 (FS rms)", std::hypot(o.x, o.y), A2 / std::sqrt(2.0), 5e-4);
        why = fast_retune(f, 1, f1);
        check("fast demodulator 2, off: refused as 'fast demodulator is off' (1 = yes)",
              why != nullptr && std::strcmp(why, "fast demodulator is off") == 0, 1, 0);
        why = fast_retune(f, 0, 0.5 * fs);
        check("fast, fs/2: refused (1 = yes)", why != nullptr, 1, 0);
        c.freq = f1;
        fast_set(f, 0, &c);
        feed(480);
        check("fast, a Set after a retune: the accumulator starts at 0 again (1 = yes)",
              f->osc_phase[0] == 480 * nco_step(f1, fs), 1, 0);
        delete f;
    }
}

// A phase offset set live (command 78; interfaces.md, Section 16.9): a demodulator of the bank turned at once without
// settling again, a phase beyond pi taken to -pi to pi, a waiting Auto phase cancelled, the refusals; a fast
// demodulator turned at its next packet and still valid, a retune and a new phase taken together, a Set after them.
// The lock-in's upper bounds (framework_plan.md, Section 147.5, fix B): a time constant above 10^4 s, which past
// 2.86e307 s made the noise bandwidth's sum loop for ever (Eq. 528), and a synchronous mean longer than 2^26 frames,
// which at 1e-20 Hz wrapped to a buffer of no size (Eq. 529), are refused with their reasons, also by a retune, which
// then changes nothing. The bounds are checked without allocating them: lockin_demod_problem only computes. Each
// reason fits the 63 characters of a command's reply (interfaces.md, Section 8.3).
static void check_lockin_limits() {
    std::printf("lock-in: the time constant's and the synchronous mean's upper bounds\n");
    LockinBank k;
    lockin_init(&k, kFs, 1);
    DemodConfig c = demod_defaults();
    c.ref = REF_OSCILLATOR;
    c.freq = 1000.0;
    c.tau = 1e308;
    const char* why = lockin_demod_problem(&k, 0, &c);
    check("tau of 1e308 s refused, naming 10000 s within 63 characters (1 = yes)",
          why != nullptr && std::strstr(why, "10000 s") && std::strlen(why) <= 63, 1, 0);
    check("  and the demodulator not set (1 = refused)", !lockin_set_demod(&k, 0, &c, nullptr, nullptr), 1, 0);
    c.tau = kMaxTau;
    check("tau of 10000 s accepted (1 = yes)", lockin_demod_problem(&k, 0, &c) == nullptr, 1, 0);
    c.poles = 0;
    c.sync_periods = 1;
    c.freq = 1e-20;
    why = lockin_demod_problem(&k, 0, &c);
    check("synchronous mean at 1e-20 Hz refused, naming 2^26 within 63 characters (1 = yes)",
          why != nullptr && std::strstr(why, "2^26") && std::strlen(why) <= 63, 1, 0);
    check("  and the demodulator not set (1 = refused)", !lockin_set_demod(&k, 0, &c, nullptr, nullptr), 1, 0);
    c.freq = kFs / static_cast<double>(kMaxSyncFrames);  // exactly 2^26 frames a period
    check("a mean of exactly 2^26 frames accepted (1 = yes)", lockin_demod_problem(&k, 0, &c) == nullptr, 1, 0);
    c.freq = kFs / static_cast<double>(kMaxSyncFrames + 1);
    check("a mean of 2^26 + 1 frames refused (1 = yes)", lockin_demod_problem(&k, 0, &c) != nullptr, 1, 0);
    c.freq = 1000.0;
    check("a mean at 1 kHz set (1 = yes)", lockin_set_demod(&k, 0, &c, nullptr, nullptr), 1, 0);
    bool restarted = false;
    why = lockin_retune(&k, 0, 1e-20, 0, &restarted);
    check("its retune to 1e-20 Hz refused, naming 2^26 (1 = yes)", why != nullptr && std::strstr(why, "2^26"), 1, 0);
    check("  the demodulator keeps 1 kHz (Hz)", k.d[0].cfg.freq, 1000.0, 0);
    check("  and its mean's length (frames)", static_cast<double>(k.d[0].L), 48.0, 0);
    lockin_free(&k);
}

static void check_lockin_phase() {
    std::printf("lock-in: a phase offset set live\n");
    const double fs = kFs, f = 1000.0, A = 0.2, th = 0.7;
    auto tone = [&](uint64_t i) {  // x = A sin(2 pi f i / fs + th): theta = th with the offset 0
        return static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(i) / fs + th));
    };
    {
        LockinBank k;
        lockin_init(&k, fs, 1);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = f;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        lockin_set_rate(&k, 100.0);
        uint64_t at = 0;
        std::vector<LockinOutput> out(4096);
        auto feed = [&](double seconds) {
            const uint64_t n = static_cast<uint64_t>(std::llround(seconds * fs));
            std::vector<float> x(n);
            for (uint64_t i = 0; i < n; ++i) x[i] = tone(at + i);
            for (uint64_t i = 0; i < n; i += 480)
                lockin_feed(&k, x.data() + i, at + i, std::min<uint64_t>(480, n - i), out.data(),
                            static_cast<uint32_t>(out.size()));
            at += n;
        };
        feed(1.5);
        check("before: theta equals the tone's phase (rad)", std::atan2(k.d[0].Y, k.d[0].X), th, 1e-6);
        const char* why = lockin_set_phase(&k, 0, th);
        check("the offset set to the tone's phase: accepted (1 = yes)", why == nullptr, 1, 0);
        check("  the latest output turned at once: Y (FS)", k.d[0].Y, 0.0, 1e-8);
        check("  the filter did not start again: still settled (1 = yes)", lockin_settled(&k, 0), 1, 0);
        feed(0.05);
        check("  one time constant later: Y, no settling (FS)", k.d[0].Y, 0.0, 1e-7);
        check("  one time constant later: X equals R (FS)", k.d[0].X, A / std::sqrt(2.0), 1e-7);
        check("  the offset in force (rad)", k.d[0].cfg.phase_offset, th, 0.0);
        why = lockin_set_phase(&k, 0, th + 2.0 * kPiD);
        check("th + 2 pi: taken to -pi to pi, th again (rad)", k.d[0].cfg.phase_offset, th, 1e-12);
        feed(0.05);
        check("  and Y stays 0 (FS)", k.d[0].Y, 0.0, 1e-7);
        lockin_restart_demod(&k, 0, at);
        feed(0.1);
        check("a Restart, then Auto phase asked while the filter settles: it waits (2 = waiting)",
              static_cast<double>(lockin_autophase(&k, 0)), LOCKIN_AP_WAITING, 0);
        why = lockin_set_phase(&k, 0, 0.1);
        check("  a phase set meanwhile cancels the wait (0 = none)",
              static_cast<double>(lockin_autophase_state(&k, 0, nullptr, nullptr)), LOCKIN_AP_NONE, 0);
        why = lockin_set_phase(&k, 1, 0.0);
        check("demodulator 2, off: refused as 'demodulator is off' (1 = yes)",
              why != nullptr && std::strcmp(why, "demodulator is off") == 0, 1, 0);
        why = lockin_set_phase(&k, 0, std::numeric_limits<double>::quiet_NaN());
        check("NaN: refused as 'phase offset is not a number' (1 = yes)",
              why != nullptr && std::strcmp(why, "phase offset is not a number") == 0, 1, 0);
        check("  the offset unchanged (rad)", k.d[0].cfg.phase_offset, 0.1, 0.0);
        why = lockin_set_phase(&k, 8, 0.0);
        check("demodulator 9, beyond the bank: refused (1 = yes)", why != nullptr, 1, 0);
        lockin_free(&k);
    }
    {
        // poles 2: the one-period mean, which nulls the 2f term, then one section of 20 ms
        FastLockin* fl = new FastLockin;
        fast_init(fl, fs, nullptr);
        FastConfig c = {true, 0, FAST_OSCILLATOR, 0, f, 1, 0.0, 2, 20e-3};
        check("fast demodulator, a one-period mean and one section: set (1 = yes)", fast_set(fl, 0, &c), 1, 0);
        TestRing ring(1 << 16, 1);
        fast_feed(fl, &ring.r, 0);
        std::vector<float> pkt(480);
        uint64_t written = 0;
        FastOut o = {};
        auto feed = [&](uint64_t frames) {
            for (uint64_t done = 0; done < frames; done += 480) {
                for (uint32_t i = 0; i < 480; ++i) pkt[i] = tone(written + i);
                ring.write(pkt.data(), 480);
                written += 480;
                fast_feed(fl, &ring.r, ring_write_count(&ring.r));
            }
            fast_latest(fl, 0, &o);
        };
        feed(kFs / 2);
        check("fast, before: valid (1 = yes)", o.valid, 1, 0);
        check("fast, before: theta equals the tone's phase (rad)", std::atan2(o.y, o.x), th, 1e-6);
        const uint64_t since = fl->frames_since_set[0];
        const char* why = fast_rephase(fl, 0, th);
        check("fast, the offset set to the tone's phase: accepted (1 = yes)", why == nullptr, 1, 0);
        feed(480);
        check("fast, one packet after: still valid, nothing settles again (1 = yes)", o.valid, 1, 0);
        check("  the frames since the Set go on (frames)", static_cast<double>(fl->frames_since_set[0] - since), 480, 0);
        check("  Y (FS)", o.y, 0.0, 1e-6);
        check("  X equals R (FS)", o.x, A / std::sqrt(2.0), 1e-6);
        why = fast_rephase(fl, 1, 0.0);
        check("fast demodulator 2, off: refused as 'fast demodulator is off' (1 = yes)",
              why != nullptr && std::strcmp(why, "fast demodulator is off") == 0, 1, 0);
        why = fast_rephase(fl, 0, std::numeric_limits<double>::quiet_NaN());
        check("fast, NaN: refused as 'phase offset is not a number' (1 = yes)",
              why != nullptr && std::strcmp(why, "phase offset is not a number") == 0, 1, 0);
        const uint64_t phase_before = fl->osc_phase[0];
        fast_retune(fl, 0, 1100.0);
        fast_rephase(fl, 0, -0.5);
        feed(480);
        check("fast, a retune and a new phase before one packet: the accumulator went on (1 = yes)",
              fl->osc_phase[0] == phase_before + 480 * nco_step(1100.0, fs), 1, 0);
        check("  the new phase taken (rad)", fl->cfg[0].phase_offset, -0.5, 0.0);
        check("  the new frequency taken (Hz)", fl->cfg[0].freq, 1100.0, 0.0);
        c.freq = f;
        fast_set(fl, 0, &c);
        feed(480);
        check("fast, a Set after them: the accumulator starts at 0 again (1 = yes)",
              fl->osc_phase[0] == 480 * nco_step(f, fs), 1, 0);
        check("  at the Set's phase (rad)", fl->cfg[0].phase_offset, 0.0, 0.0);
        delete fl;
    }
}

// The automatic level's rule alone (auto_level.h; framework_plan.md, Section 143.7): the true level of an overflowing
// sine from its share of samples at full scale (Eq. 525), and the rule's answers: in the band, at a ceiling, a turn of
// direction, the count of tries, an overflow lowering the drive without being a direction, a point left out when it
// still overflows at its last try, and the other input's ceiling.
static void check_auto_level_rule() {
    std::printf("automatic level: Eq. 525 and the rule of Section 143.7\n");
    // the shares of a sampled sine past full scale by 0.1, 1 and 3 dB (plan Section 143.7)
    check("Eq. 525: the level from a share of 0.0964 (dBFS)", auto_level_from_share(0.0964), 0.1, 0.005);
    check("  from 0.2997 (dBFS)", auto_level_from_share(0.2997), 1.0, 0.005);
    check("  from 0.4992 (dBFS)", auto_level_from_share(0.4992), 3.0, 0.005);
    {
        // the share of a sampled sine of peak 10^(2/20), its samples with |x| >= 0.99999, against Eq. 525
        const double a = std::pow(10.0, 2.0 / 20.0);
        std::vector<float> x(48000);
        for (size_t i = 0; i < x.size(); ++i) x[i] = static_cast<float>(a * std::sin(2.0 * kPiD * 997.0 * i / 48000.0));
        check("  a sampled sine at +2 dBFS: its share read back as its level (dBFS)",
              auto_level_from_share(auto_level_share(x.data(), 1, x.size(), FMT_F32)), 2.0, 0.01);
        // the same sine through a 16-bit converter: clipped to the codes -32768 .. 32767 and read back as
        // convert_to_samples reads int16 (code / 32768), so that its positive rail is 32767 / 32768; with the input's
        // format the share counts both rails and reads back +2 dBFS, while the other formats' threshold (0.99999)
        // misses the positive rail and counts about half the share (sample_at_full_scale, sample.h)
        std::vector<float> q(x.size());
        for (size_t i = 0; i < x.size(); ++i) {
            const double code = std::clamp(std::nearbyint(a * std::sin(2.0 * kPiD * 997.0 * i / 48000.0) * 32768.0),
                                           -32768.0, 32767.0);
            q[i] = static_cast<float>(code / 32768.0);
        }
        check("  the sine read from a 16-bit input: its share with the int16 rails read back as its level (dBFS)",
              auto_level_from_share(auto_level_share(q.data(), 1, q.size(), FMT_I16)), 2.0, 0.01);
        check("  the same samples with the 0.99999 threshold: the positive rail missed, about half the share",
              auto_level_share(q.data(), 1, q.size(), FMT_F32) / auto_level_share(q.data(), 1, q.size(), FMT_I16),
              0.5, 0.02);
        check("  sample_at_full_scale: +32767/32768 is the int16 rail (1 = yes)",
              sample_at_full_scale(32767.0f / 32768.0f, FMT_I16) ? 1.0 : 0.0, 1.0, 0.0);
        check("  sample_at_full_scale: +32766/32768 is not (1 = yes)",
              sample_at_full_scale(32766.0f / 32768.0f, FMT_I16) ? 1.0 : 0.0, 0.0, 0.0);
        check("  sample_at_full_scale: +32767/32768 of a 24-bit or float stream is not (1 = yes)",
              sample_at_full_scale(32767.0f / 32768.0f, FMT_I24) ? 1.0 : 0.0, 0.0, 0.0);
        check("  sample_at_full_scale: a NaN counts as clipped (1 = yes)",
              sample_at_full_scale(std::numeric_limits<float>::quiet_NaN(), FMT_F32) ? 1.0 : 0.0, 1.0, 0.0);
    }
    AutoLevelSettings s;  // the user's defaults: -1 dBFS, +-2 dB, ceilings -0.5 dBFS, start -15.5 dBFS, 4 tries
    s.on = true;
    AutoLevelReading r;
    {
        AutoLevelPoint pt;
        pt.drive_dbfs = -15.5;
        r.held_dbfs = -2.5;  // in the band
        const AutoLevelDecision d = auto_level_rule(s, pt, r);
        check("in the band: done, marked 0 (1 = yes)", d.done && d.mark == AL_IN_BAND ? 1.0 : 0.0, 1.0, 0.0);
        check("  the next point's first drive, Eq. 523 (dBFS)", d.next_dbfs, -15.5 + (-1.0 + 2.5), 1e-12);
    }
    {
        AutoLevelPoint pt;
        pt.drive_dbfs = -15.5;
        r.held_dbfs = -10.0;
        AutoLevelDecision d = auto_level_rule(s, pt, r);
        check("below the band: measured again, raised by Eq. 523 (dBFS)", d.done ? 1.0 : pt.drive_dbfs, -6.5, 1e-12);
        r.held_dbfs = 2.0;  // overshoot past the band: the next change turns back
        d = auto_level_rule(s, pt, r);
        check("  then above the band: a turn of direction, done, marked 2 (1 = yes)",
              d.done && d.mark == AL_TURNED ? 1.0 : 0.0, 1.0, 0.0);
    }
    {
        AutoLevelPoint pt;
        pt.drive_dbfs = -15.5;
        r.held_dbfs = -40.0;  // far below: the drive goes to its ceiling, and no further
        AutoLevelDecision d = auto_level_rule(s, pt, r);
        check("far below: raised to the ceiling (dBFS)", pt.drive_dbfs, -0.5, 1e-12);
        r.held_dbfs = -25.0;
        d = auto_level_rule(s, pt, r);
        check("  still below at the ceiling: done, marked 1 (1 = yes)", d.done && d.mark == AL_AT_CEILING ? 1.0 : 0.0,
              1.0, 0.0);
    }
    {
        AutoLevelSettings two = s;  // a target of -30 dBFS, so that the drive stays clear of its ceiling
        two.tries = 2;
        two.target_dbfs = -30.0;
        AutoLevelPoint pt;
        pt.drive_dbfs = -40.0;
        r.held_dbfs = -36.0;  // 4 dB below: raised to -34 dBFS
        auto_level_rule(two, pt, r);
        r.held_dbfs = -33.0;  // a device that compresses: still 3 dB below, raised the same way again
        const AutoLevelDecision d = auto_level_rule(two, pt, r);
        check("at the count of tries: done, marked 3 (1 = yes)", d.done && d.mark == AL_TRIES ? 1.0 : 0.0, 1.0, 0.0);
    }
    {
        AutoLevelPoint pt;
        pt.drive_dbfs = -0.5;
        AutoLevelReading over;
        over.overflow = true;
        over.held_dbfs = 3.0;  // from the share at full scale
        AutoLevelDecision d = auto_level_rule(s, pt, over);
        check("an overflow: measured again, lowered by Eq. 523 from the true level (dBFS)", d.done ? 1.0 : pt.drive_dbfs,
              -0.5 - 4.0, 1e-12);
        check("  not a direction (0)", static_cast<double>(pt.direction), 0.0, 0.0);
        r.held_dbfs = -7.0;  // now below the band: raised, which is no turn after an overflow
        d = auto_level_rule(s, pt, r);
        check("  then below the band: raised, not a turn (1 = measured again)", d.done ? 0.0 : 1.0, 1.0, 0.0);
    }
    {
        AutoLevelSettings one = s;
        one.tries = 1;
        AutoLevelPoint pt;
        pt.drive_dbfs = -0.5;
        AutoLevelReading over;
        over.overflow = true;
        over.held_dbfs = 2.0;
        const AutoLevelDecision d = auto_level_rule(one, pt, over);
        check("an overflow at the last try: left out, marked 4 (1 = yes)", d.done && d.mark == AL_CLIPPED ? 1.0 : 0.0,
              1.0, 0.0);
        check("  the next point's first drive lowered (dBFS)", d.next_dbfs, -0.5 - 3.0, 1e-12);
    }
    {
        AutoLevelPoint pt;
        pt.drive_dbfs = -5.0;
        AutoLevelReading o;
        o.held_dbfs = -1.0;  // in the band, but the other input 0.7 dB above its ceiling
        o.other_dbfs = 0.2;
        const AutoLevelDecision d = auto_level_rule(s, pt, o);
        check("the other input above its ceiling: measured again, lowered to put it there (dBFS)",
              d.done ? 1.0 : pt.drive_dbfs, -5.0 - 0.7, 1e-12);
    }
    AutoLevelSettings bad = s;
    bad.band_db = 0.0;
    check("a band of 0 dB refused (1 = invalid)", auto_level_valid(bad) ? 0.0 : 1.0, 1.0, 0.0);
    bad = s;
    bad.start_dbfs = 0.0;  // above the ceiling
    check("a start above the ceiling refused (1 = invalid)", auto_level_valid(bad) ? 0.0 : 1.0, 1.0, 0.0);
}

// The automatic level in stepped runs through the loopback stand-in (FraLoop): a device of known gain on input 1
// (index 0) and the output itself on input 2 (index 1). Each point's drive and mark against Eq. 523, the response
// unchanged by the levels, the steps counted, and the refusals.
static void check_fra_auto_level() {
    std::printf("FRA automatic level: one step at a time through a loopback of known gain (plan Section 143.7)\n");
    // 5 points 1 to 5 kHz on output 1, response input 1, no reference input, not normalized; the level is the start's
    const FraSettings cfg = {1000.0, 5000.0, -40.0, 0.07, 0.24, 5, 0, 0, -1, false, false, 0.0, 0.0, 0u, 0u, 0.0, 1u};
    const FraStreamKeys keys = {7, 7, 7, 7};
    struct Case {
        const char* label;
        double gain;
        int reference;
        uint32_t hold;
        double target, start, other_ceiling;
        uint32_t tries;
        double drive;      // every point's drive after the first point's tries (dBFS)
        uint32_t mark;     // every point's mark but the first's where it differs
        double first_mark; // the first point's mark
        double total;      // the status's steps: the points and the second tries
        bool first_left;   // the first point left out (no value)
    };
    const double g6 = 20.0 * std::log10(0.5);  // -6.0206 dB
    const Case cases[] = {
        {"response held, gain 0.5", 0.5, -1, AL_HOLD_RESPONSE, -20.0, -40.0, -0.5, 4, -20.0 - g6, AL_IN_BAND, 0, 6,
         false},
        {"an overflow at the start, gain 2", 2.0, -1, AL_HOLD_RESPONSE, -1.0, -0.5, -0.5, 4, -1.0 + g6, AL_IN_BAND, 0, 6,
         false},
        {"an overflow at the only try, gain 2", 2.0, -1, AL_HOLD_RESPONSE, -1.0, -0.5, -0.5, 1, -1.0 + g6, AL_IN_BAND, 4,
         5, true},
        {"the drive at its ceiling, gain 0.05", 0.05, -1, AL_HOLD_RESPONSE, -1.0, -15.5, -0.5, 4, -0.5, AL_AT_CEILING, 1,
         6, false},
        {"reference held, gain 0.5", 0.5, 1, AL_HOLD_REFERENCE, -20.0, -40.0, -0.5, 4, -20.0, AL_IN_BAND, 0, 6, false},
        {"the reference less the response held, gain 0.5", 0.5, 1, AL_HOLD_DIFFERENCE, -20.0, -40.0, -0.5, 4,
         -20.0 - g6, AL_IN_BAND, 0, 6, false},
        {"the other input's ceiling, gain 0.25", 0.25, 1, AL_HOLD_RESPONSE, -1.0, -15.5, -10.0, 4, -10.0, AL_AT_CEILING,
         1, 6, false},
    };
    for (const Case& k : cases) {
        FraLoop loop;
        loop.gain = k.gain;
        FraRun run;
        AutoLevelSettings al;
        al.on = true;
        al.hold = k.hold;
        al.target_dbfs = k.target;
        al.start_dbfs = k.start;
        al.other_ceiling_dbfs = k.other_ceiling;
        al.tries = k.tries;
        run.auto_next = al;  // as code 22 sets it
        FraSettings c = cfg;
        c.reference = k.reference;
        uint64_t first = 0;
        const char* why = loop.stepped(run, c, keys, &first);
        char name[256];
        std::snprintf(name, sizeof name, "%s: started and complete (1 = yes)", k.label);
        check(name, why == nullptr && run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
        if (why != nullptr || run.state.load() != FRA_COMPLETE) {
            std::printf("  (%s: %s)\n", k.label, why ? why : run.message);
            continue;
        }
        std::snprintf(name, sizeof name, "%s: code 22's setting taken by the start (1 = cleared)", k.label);
        check(name, run.auto_next.on ? 0.0 : 1.0, 1.0, 0.0);
        std::snprintf(name, sizeof name, "%s: points measured", k.label);
        check(name, static_cast<double>(run.table.size()), 5.0, 0.0);
        std::snprintf(name, sizeof name, "%s: the status's steps, the points and the second tries", k.label);
        check(name, static_cast<double>(run.total), k.total, 0.0);
        double worst_drive = 0.0, worst_gain = 0.0;
        bool marks = true;
        for (size_t i = 0; i < run.table.size(); ++i) {
            const auto& col = run.table[i];
            if (i == 0) {
                marks = marks && static_cast<double>(col[12]) == k.first_mark;
                if (k.first_left) {
                    std::snprintf(name, sizeof name, "%s: the first point left out, no value (1 = yes)", k.label);
                    check(name, std::isnan(col[1]) ? 1.0 : 0.0, 1.0, 0.0);
                    continue;
                }
            } else {
                marks = marks && static_cast<uint32_t>(col[12]) == k.mark;
                // After a point left out, the next point's drive comes from the overflow's share at full scale (Eq.
                // 525), measured on 1 kHz at 48 kHz, where each period holds the same 48 phases: the share moves in
                // steps of 1/48, some 0.45 dB of level at +5.5 dBFS. That point is accepted inside the band at its
                // first try; the points after it take Eq. 523's exact level.
                if (k.first_left && i == 1) {
                    std::snprintf(name, sizeof name, "%s: the point after it, from the share (dBFS)", k.label);
                    check(name, static_cast<double>(col[11]), k.drive, 0.5);
                    worst_gain = std::max(worst_gain, std::fabs(static_cast<double>(col[1]) - 20.0 * std::log10(k.gain)));
                    continue;
                }
                worst_drive = std::max(worst_drive, std::fabs(static_cast<double>(col[11]) - k.drive));
            }
            worst_gain = std::max(worst_gain, std::fabs(static_cast<double>(col[1]) - 20.0 * std::log10(k.gain)));
        }
        std::snprintf(name, sizeof name, "%s: the largest |drive - %.3f dBFS| after the %s point (dB)", k.label,
                      k.drive, k.first_left ? "second" : "first");
        check(name, worst_drive, 0.0, 0.05);
        std::snprintf(name, sizeof name, "%s: the marks as expected (1 = yes)", k.label);
        check(name, marks ? 1.0 : 0.0, 1.0, 0.0);
        std::snprintf(name, sizeof name, "%s: the largest |H1 - 20 log10 %.2f| over the points (dB)", k.label, k.gain);
        check(name, worst_gain, 0.0, 0.01);
    }
    // refusals at the start
    {
        FraLoop loop;
        FraRun run;
        AutoLevelSettings al;
        al.on = true;
        al.hold = AL_HOLD_REFERENCE;
        run.auto_next = al;
        uint64_t first = 0;
        const char* why = loop.stepped(run, cfg, keys, &first);
        check("the reference held without a reference input refused (1 = yes)",
              why != nullptr && std::strcmp(why, "Auto level needs a reference.") == 0 ? 1.0 : 0.0, 1.0, 0.0);
        check("  the setting cleared by the refused start (1 = yes)", run.auto_next.on ? 0.0 : 1.0, 1.0, 0.0);
    }
    {
        FraLoop loop;
        FraRun run;
        AutoLevelSettings al;
        al.on = true;
        al.band_db = -1.0;
        run.auto_next = al;
        uint64_t first = 0;
        const char* why = loop.stepped(run, cfg, keys, &first);
        check("an invalid setting refused at the start (1 = yes)",
              why != nullptr && std::strcmp(why, "Auto level settings invalid.") == 0 ? 1.0 : 0.0, 1.0, 0.0);
    }
    // a normalized run: the 1 kHz point measured as any, the result normalized by it
    {
        FraLoop loop;
        loop.gain = 0.5;
        FraRun run;
        AutoLevelSettings al;
        al.on = true;
        al.target_dbfs = -20.0;
        run.auto_next = al;
        FraSettings c = cfg;
        c.low_hz = 2000.0;  // the 1 kHz point outside the range: measured last and hidden
        c.normalize = true;
        uint64_t first = 0;
        const char* why = loop.stepped(run, c, keys, &first);
        check("normalized, 1 kHz outside the range: complete and normalized (1 = yes)",
              why == nullptr && run.state.load() == FRA_COMPLETE && run.info.normalized == 1u ? 1.0 : 0.0, 1.0, 0.0);
        check("  its columns the grid's alone", static_cast<double>(run.table.size()), 5.0, 0.0);
        check("  the 1 kHz value it normalizes by (dB)", run.info.norm_db, g6, 0.01);
    }
}

int main() {
    std::printf("checks of the engine's signal generation and processing\n");
    check_waves();
    check_edges_on_frames();
    check_noise_kinds();
    check_mls_sweep_table_burst();
    check_averaging();
    check_windows();
    check_hft144d_response();
    check_db_levels();
    check_cross_spectrum();
    check_trigger();
    check_rec_trigger();
    check_persistence();
    check_persist_held();
    check_xy_persistence();
    check_fra();
    check_harmonics();
    check_harmonics_gram_sums();
    check_precision();
    check_harmonic_sum_and_budget();
    check_spectrum_requests();
    check_lockin();
    check_autophase();
    check_lockin_phase();
    check_lockin_stats();
    check_lockin_stats_settled();
    check_lockin_stats_reset_one();
    check_lockin_stats_blocks();
    check_lockin_stats_precise();
    check_lockin_restart();
    check_lockin_retune();
    check_lockin_limits();
    check_feedback();
    check_stats_kept();
    check_overload_hold();
    check_lockin_means();
    check_fast_mean();
    check_named_refusals();
    check_gen_filter_response();
    check_gen_filter_exact();
    check_gen_filter_wave_cap();
    check_gen_filter_streaming();
    check_gen_filter_blocks();
    check_gen_filter_changes();
    check_fra_generator_filter();
    check_fra_replies();
    check_fra_alignment();
    check_external_after_align();
    check_cross_spectrum_runs();
    check_fra_free_run();
    check_fra_hits();
    check_excitation_band_and_unity();
    check_fra_dwell_per_point();
    check_refine();
    check_fra_refinement();
    check_auto_level_rule();
    check_fra_auto_level();
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
    std::printf("%s\n", g_failures ? "SOME CHECKS FAILED" : "all checks passed");
    return g_failures ? 1 : 0;
}
