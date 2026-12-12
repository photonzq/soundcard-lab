// Checks of the impulse methods' periodic excitations (framework_plan.md, Section 40; interfaces.md, Section 13): the
// level asked for as the peak or as the rms (fra_excitation_amplitude), and the averaged, circular deconvolution
// (fra_periodic_deconvolve) on a known device, without and with noise, against the exact response and against the
// noise the averaging should leave. Each check prints its value, the reference, the error and the tolerance, as in
// core_checks.cpp. No audio device is needed.
//
// The device: a delay of D = 100 frames and a resonant low-pass (the biquad of the audio EQ cookbook, f0 = 2 kHz,
// Q = 2), y[n] = (b0 x[n-D] + b1 x[n-D-1] + b2 x[n-D-2] - a1 y[n-1] - a2 y[n-2]), whose response is
// H(f) = e^{-i w D} (b0 + b1 z + b2 z^2) / (1 + a1 z + a2 z^2), z = e^{-i w}, w = 2 pi f / fs. Each excitation is built
// as prepare_sweep (engine/src/fra_run.cpp) builds it: periodic noise of 100 Hz to 10 kHz or an MLS of order 14,
// P + 1 periods with ramps of 5 ms, the ramp out after the last period. The run's data path is followed: periods 1 to
// P of the excitation (the reference, as the output renders it) and of the response are averaged frame by frame and
// divided on the period's bins. The comparison takes the bins from 200 Hz to 8 kHz.
#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <random>
#include <string>
#include <vector>

#include "fft.h"
#include "fra.h"
#include "fra_run.h"
#include "generator.h"

static int g_failures = 0;
static int g_checks = 0;
static const double kPi = 3.14159265358979323846;
static const uint32_t kFs = 48000;
static const uint32_t kDelay = 100;

static void check(const std::string& what, double value, double reference, double tolerance) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tolerance;
    ++g_checks;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL",
                what.c_str(), value, reference, err, tolerance);
}

struct Biquad {
    double b0, b1, b2, a1, a2;
};

static Biquad lowpass(double f0, double q) {
    const double w0 = 2.0 * kPi * f0 / kFs, c = std::cos(w0), alpha = std::sin(w0) / (2.0 * q), a0 = 1.0 + alpha;
    return {(1.0 - c) / 2.0 / a0, (1.0 - c) / a0, (1.0 - c) / 2.0 / a0, -2.0 * c / a0, (1.0 - alpha) / a0};
}

static std::complex<double> device_response(const Biquad& b, double f) {
    const double w = 2.0 * kPi * f / kFs;
    const std::complex<double> z = std::polar(1.0, -w);
    return std::polar(1.0, -w * kDelay) * (b.b0 + b.b1 * z + b.b2 * z * z) / (1.0 + b.a1 * z + b.a2 * z * z);
}

static std::vector<double> device(const Biquad& b, const std::vector<float>& x) {
    std::vector<double> y(x.size(), 0.0);
    double y1 = 0.0, y2 = 0.0;
    for (size_t n = 0; n < x.size(); ++n) {
        const auto at = [&](size_t k) { return n >= kDelay + k ? static_cast<double>(x[n - kDelay - k]) : 0.0; };
        const double v = b.b0 * at(0) + b.b1 * at(1) + b.b2 * at(2) - b.a1 * y1 - b.a2 * y2;
        y[n] = v;
        y2 = y1;
        y1 = v;
    }
    return y;
}

// The excitation of a run (excitation 2 white, 3 pink, 5 speech-shaped, 4 MLS), rendered from its start: P + 1 periods
// of N frames, then its ramp out and silence, `extra` frames past the train.
struct Played {
    std::vector<float> x;
    uint32_t period;
    double peak, rms;  // as fra_excitation_amplitude gives them
};

static Played play(uint32_t excitation, uint32_t order, uint32_t periods, double level_dbfs, bool level_rms,
                   uint32_t extra) {
    Played out = {};
    FraSettings cfg = {};
    cfg.excitation = excitation;
    cfg.order = order;
    cfg.points = periods;
    cfg.level_rms = level_rms;
    cfg.swept = true;
    const uint32_t period = (1u << order) - (excitation == 4 ? 1u : 0u);
    const uint64_t length = static_cast<uint64_t>(period) * (periods + 1);
    const uint32_t ramp = kFs / 200;
    const double level = std::pow(10.0, level_dbfs / 20.0);
    Generator g;
    gen_init(&g, 1, kFs);
    int n;
    if (excitation == 4) {
        n = gen_add_mls(&g, 1, order, fra_excitation_amplitude(cfg, nullptr, 0, level, &out.peak, &out.rms), 0, length,
                        ramp);
    } else {
        n = gen_add_periodic_noise(&g, 1, period, excitation == 3, 100.0, 10000.0, 1.0, 1, 0, length, ramp,
                                   excitation == 5);
        g.src[n].amplitude = fra_excitation_amplitude(cfg, &g.src[n], period, level, &out.peak, &out.rms);
    }
    g.src[n].ramp_frames = ramp;
    out.x.resize(length + extra);
    gen_render(&g, 0, static_cast<uint32_t>(out.x.size()), out.x.data());
    gen_free(&g);
    out.period = period;
    return out;
}

// The run's data path: the means of periods 1 .. P of x and y, divided on the period's bins; H on those bins.
static std::vector<std::complex<double>> measure(const std::vector<float>& x, const std::vector<double>& y,
                                                 uint32_t N, uint32_t P, std::vector<double>* x_spectrum_power) {
    std::vector<double> xm(N, 0.0), ym(N, 0.0), ir(N), H(2 * (N / 2 + 1)), work(N);
    for (uint32_t p = 1; p <= P; ++p)
        for (uint32_t i = 0; i < N; ++i) {
            xm[i] += x[static_cast<size_t>(p) * N + i];
            ym[i] += y[static_cast<size_t>(p) * N + i];
        }
    for (uint32_t i = 0; i < N; ++i) {
        xm[i] /= P;
        ym[i] /= P;
    }
    std::vector<std::complex<double>> out;
    if (!fra_periodic_deconvolve(xm.data(), ym.data(), N, kFs, 100.0, 10000.0, ir.data())) return out;
    FftRealD* f = fft_reald_create(N);
    fft_reald_forward(f, ir.data(), H.data(), work.data());
    if (x_spectrum_power) {
        std::vector<double> X(2 * (N / 2 + 1));
        fft_reald_forward(f, xm.data(), X.data(), work.data());
        x_spectrum_power->resize(N / 2 + 1);
        for (uint32_t k = 0; k <= N / 2; ++k) (*x_spectrum_power)[k] = X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1];
    }
    fft_reald_destroy(f);
    for (uint32_t k = 0; k <= N / 2; ++k) out.emplace_back(H[2 * k], H[2 * k + 1]);
    return out;
}

static double rms_dbfs_of(const std::vector<float>& x, size_t first, size_t n) {
    double ss = 0.0;
    for (size_t i = first; i < first + n; ++i) ss += static_cast<double>(x[i]) * x[i];
    return 20.0 * std::log10(std::sqrt(ss / n) * std::sqrt(2.0));
}

static double peak_dbfs_of(const std::vector<float>& x, size_t first, size_t n) {
    double p = 0.0;
    for (size_t i = first; i < first + n; ++i) p = std::max(p, std::fabs(static_cast<double>(x[i])));
    return 20.0 * std::log10(p);
}

static const char* name_of(uint32_t excitation) {
    switch (excitation) {
    case 2: return "periodic white noise";
    case 3: return "periodic pink noise";
    case 5: return "periodic speech-shaped noise";
    case 4: return "MLS";
    }
    return "?";
}

// The level asked for as the peak and as the rms (AES17: dB re a full-scale sine's rms), against one period of what is
// played after the lead-in, and the peak and rms that the run reports.
static void check_levels() {
    std::printf("the excitation's level, asked for as the peak or as the rms (order 14, -20 dBFS)\n");
    for (uint32_t excitation : {2u, 3u, 5u, 4u}) {
        for (bool level_rms : {false, true}) {
            const Played p = play(excitation, 14, 1, -20.0, level_rms, 0);
            const double peak = peak_dbfs_of(p.x, p.period, p.period), rms = rms_dbfs_of(p.x, p.period, p.period);
            const std::string what = std::string(name_of(excitation)) + ", level as the " + (level_rms ? "rms" : "peak");
            check(what + ": played " + (level_rms ? "rms" : "peak") + " (dBFS)", level_rms ? rms : peak, -20.0, 1e-4);
            check(what + ": reported peak against played (dB)", 20.0 * std::log10(p.peak), peak, 1e-4);
            check(what + ": reported rms against played (dB)", 20.0 * std::log10(p.rms), rms, 1e-4);
            if (level_rms) std::printf("  (%s: crest factor %.2f dB, peak %.2f dBFS for an rms of -20 dBFS re a "
                                       "full-scale sine)\n", name_of(excitation), peak - rms + 3.0103, peak);
        }
    }
    // A sweep is a sine: its rms re a full-scale sine's is its peak, so the two settings play the same.
    FraSettings cfg = {};
    cfg.excitation = 0;
    for (bool level_rms : {false, true}) {
        cfg.level_rms = level_rms;
        double peak = 0.0, rms = 0.0;
        const double a = fra_excitation_amplitude(cfg, nullptr, 0, 0.1, &peak, &rms);
        check(std::string("sweep, level 0.1 as the ") + (level_rms ? "rms" : "peak") + ": amplitude (FS)", a, 0.1, 0.0);
    }
}

// Without noise: the response measured on the period's bins against the device's, for every excitation, one period
// and four averaged. The error left is the float32 rounding of the rendered excitation.
static void check_noiseless(const Biquad& b) {
    std::printf("the averaged, circular deconvolution on a known device, without noise (order 14)\n");
    for (uint32_t excitation : {2u, 3u, 5u, 4u}) {
        for (uint32_t P : {1u, 4u}) {
            const Played p = play(excitation, 14, P, -20.0, true, 0);
            const std::vector<double> y = device(b, p.x);
            const auto H = measure(p.x, y, p.period, P, nullptr);
            double worst = H.empty() ? 1e9 : 0.0;
            uint32_t bins = 0;
            for (uint32_t k = 0; k < H.size(); ++k) {
                const double f = static_cast<double>(k) * kFs / p.period;
                if (f < 200.0 || f > 8000.0) continue;
                const std::complex<double> t = device_response(b, f);
                worst = std::max(worst, std::abs(H[k] - t) / std::abs(t));
                ++bins;
            }
            check(std::string(name_of(excitation)) + ", " + std::to_string(P) + " period(s) averaged: largest relative "
                  "error over " + std::to_string(bins) + " bins, 200 Hz to 8 kHz", worst, 0.0, 1e-4);
        }
    }
}

// For context, not a check: the noise left on H, over the same bins, by the averaged periods (as measured above), by
// the division of the whole record of the same train at once (how the periodic runs were divided before averaging:
// fra_sweep_deconvolve over the train and a tail of 0.5 s), and by a synchronized sweep of 100 Hz to 10 kHz of the
// same length and the same rms (a sine: its peak is its rms re a full-scale sine's). Both whole-record divisions take
// the first N frames of their impulse responses, which leaves a bias of their own (the band-limited response's tail);
// their noise alone is the noisy result less the noiseless one through the same cut. One line per P, in three bands
// and over all the bins compared, read by scripts_archive/fig_periodic.py.
static void context_line(const Biquad& b, const Played& p, const std::vector<std::complex<double>>& H, uint32_t P) {
    const double sigma = 1e-3;
    const uint32_t N = p.period;
    const uint64_t frames = static_cast<uint64_t>(N) * (P + 1);
    std::mt19937_64 rng(0xc0ffee + P);
    std::normal_distribution<double> noise(0.0, sigma);
    // the noise part of H from a whole record x (float) and the device's response to it
    const auto whole_record_noise = [&](const std::vector<float>& xs) {
        const uint32_t record = static_cast<uint32_t>(xs.size());
        const std::vector<double> clean = device(b, xs);
        std::vector<double> noisy = clean;
        for (double& v : noisy) v += noise(rng);
        uint32_t nfft = 4;
        while (nfft < 2 * record) nfft *= 2;
        const auto cut_H = [&](const std::vector<double>& ys) {
            std::vector<float> yf(ys.size());
            for (size_t i = 0; i < ys.size(); ++i) yf[i] = static_cast<float>(ys[i]);
            std::vector<double> ir(nfft), Hs(2 * (N / 2 + 1)), work(N), cut(N);
            fra_sweep_deconvolve(xs.data(), yf.data(), record, kFs, 100.0, 10000.0, nfft, ir.data());
            for (uint32_t i = 0; i < N; ++i) cut[i] = ir[i];
            FftRealD* f = fft_reald_create(N);
            fft_reald_forward(f, cut.data(), Hs.data(), work.data());
            fft_reald_destroy(f);
            return Hs;
        };
        const std::vector<double> Hn = cut_H(noisy), Hc = cut_H(clean);
        std::vector<std::complex<double>> d(N / 2 + 1);
        for (uint32_t k = 0; k <= N / 2; ++k) d[k] = {Hn[2 * k] - Hc[2 * k], Hn[2 * k + 1] - Hc[2 * k + 1]};
        return d;
    };
    std::vector<float> train = p.x;  // the same train, then 0.5 s of silence
    train.resize(train.size() + kFs / 2, 0.0f);
    const auto old = whole_record_noise(train);
    Generator g;
    gen_init(&g, 1, kFs);
    double L = 0.0;
    const uint64_t played = gen_sweep_frames(SWEEP_SYNCHRONIZED, 100.0, 10000.0, frames, kFs, &L);
    gen_add_sweep(&g, 1, SWEEP_SYNCHRONIZED, 100.0, 10000.0, frames, 0.1, kFs / 50, 0, 0);
    std::vector<float> xs(played + kFs / 2);
    gen_render(&g, 0, static_cast<uint32_t>(xs.size()), xs.data());
    gen_free(&g);
    const auto sweep = whole_record_noise(xs);
    double a[4] = {0, 0, 0, 0}, o[4] = {0, 0, 0, 0}, w[4] = {0, 0, 0, 0}, n[4] = {0, 0, 0, 0};
    for (uint32_t k = 0; k <= N / 2; ++k) {
        const double fk = static_cast<double>(k) * kFs / N;
        if (fk < 200.0 || fk > 8000.0) continue;
        const int j = fk < 1000.0 ? 0 : fk < 4000.0 ? 1 : 2;
        for (int q : {j, 3}) {
            a[q] += std::norm(H[k] - device_response(b, fk));
            o[q] += std::norm(old[k]);
            w[q] += std::norm(sweep[k]);
            n[q] += 1;
        }
    }
    const auto r = [&](const double* v, int q) { return std::sqrt(v[q] / n[q]); };
    std::printf("  (table: P %u, T %.4f s; rms error of H, averaged / whole record / synchronized sweep: "
                "200 Hz-1 kHz %.3e / %.3e / %.3e, 1-4 kHz %.3e / %.3e / %.3e, 4-8 kHz %.3e / %.3e / %.3e, "
                "all %.3e / %.3e / %.3e)\n", P, static_cast<double>(frames) / kFs, r(a, 0), r(o, 0), r(w, 0), r(a, 1),
                r(o, 1), r(w, 1), r(a, 2), r(o, 2), r(w, 2), r(a, 3), r(o, 3), r(w, 3));
}

// With white noise of sigma = 1e-3 FS added to the response: the error left on bin k has the expected power
// E|dH_k|^2 = N sigma^2 / (P |X_k|^2), with X_k the mean period's spectrum, so its rms over the bins compared falls as
// 1 / sqrt(P). The measured rms against that prediction, for P = 1 to 32 (white noise) and 1, 4 and 16 (MLS); and,
// for context, context_line.
static void check_noise(const Biquad& b) {
    std::printf("the averaged deconvolution with noise on the response (sigma 1e-3 FS, -20 dBFS rms, order 14)\n");
    const double sigma = 1e-3;
    double first = 0.0;
    for (uint32_t excitation : {2u, 4u}) {
        for (uint32_t P : excitation == 2 ? std::vector<uint32_t>{1, 2, 4, 8, 16, 32} : std::vector<uint32_t>{1, 4, 16}) {
            const Played p = play(excitation, 14, P, -20.0, true, 0);
            std::vector<double> y = device(b, p.x);
            std::mt19937_64 rng(0x5eed + P);
            std::normal_distribution<double> noise(0.0, sigma);
            for (double& v : y) v += noise(rng);
            std::vector<double> xpow;
            const auto H = measure(p.x, y, p.period, P, &xpow);
            double err2 = 0.0, pred2 = 0.0;
            uint32_t bins = 0;
            for (uint32_t k = 0; k < H.size() && !H.empty(); ++k) {
                const double f = static_cast<double>(k) * kFs / p.period;
                if (f < 200.0 || f > 8000.0) continue;
                err2 += std::norm(H[k] - device_response(b, f));
                pred2 += p.period * sigma * sigma / (P * xpow[k]);
                ++bins;
            }
            const double measured = std::sqrt(err2 / bins), predicted = std::sqrt(pred2 / bins);
            check(std::string(name_of(excitation)) + ", " + std::to_string(P) + " period(s): rms error of H over " +
                      std::to_string(bins) + " bins against sqrt(N sigma^2 / (P |X|^2)) (ratio)",
                  measured / predicted, 1.0, 0.1);
            if (excitation == 2 && P == 1) first = measured;
            if (excitation == 2 && (P == 4 || P == 16))
                check("periodic white noise: rms error with 1 period over that with " + std::to_string(P) +
                          " (sqrt P = " + std::to_string(static_cast<int>(std::lround(std::sqrt(P)))) + ")",
                      first / measured, std::sqrt(static_cast<double>(P)), 0.15 * std::sqrt(static_cast<double>(P)));
            if (excitation == 2) context_line(b, p, H, P);
        }
    }
}

int main() {
    std::printf("checks of the impulse methods' periodic excitations\n");
    const Biquad b = lowpass(2000.0, 2.0);
    check_levels();
    check_noiseless(b);
    check_noise(b);
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
