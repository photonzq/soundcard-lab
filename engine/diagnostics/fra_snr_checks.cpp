// Checks of the FRA's signal-to-noise ratio (framework_plan.md, Section 45): each method's noise estimate against the
// error that noise actually leaves on the measured response, over many trials with Gaussian white noise of known
// level. Each check prints its value, the reference, the error and the tolerance, as in core_checks.cpp. No audio
// device is needed; the random numbers have fixed seeds, so every run gives the same numbers.
//
//  1. The stepped sine with one input (fra_stepped_snr, Eqs. 156 and 157): the mean of the estimate over 4000 trials
//     against |H|^2 / E|dH|^2 of the whole window's fit (fra_stepped_point), for M = 16, 6 and 4 segments; and that
//     error against the Hann window's 6 sigma^2 / (W A^2).
//  2. The stepped sine with two inputs: the same against the error of H1 (fra_stepped_pair), noise on both inputs.
//  3. The periodic excitation (fra_periodic_noise, Eqs. 159 and 160): the power of the noise impulse's spectrum against
//     that of the response's error, over the bins of 200 Hz to 8 kHz, for 4 and 5 periods, and with a noisy recorded
//     reference.
//  4. The synchronised sweep (Eqs. 161 and 162): the noise impulse cut after the impulse from the longer record against
//     the impulse's error, in three bands; and the rejected design, the same frames without the longer record, which
//     lacks the noise of the sweep's last frequencies.
//  5. H_r, the ratio of the two inputs' whole-window fits (fra_stepped_ratio; plan Section 175): without noise, equal
//     to the response at the fundamental with harmonics and offsets on both inputs, and to H1 and H2 for pure sines;
//     with noise on the reference alone, its mean over 16000 trials against H (1 - e^(-S)) (plan Eq. 574).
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
#include "generator.h"

static int g_failures = 0;
static int g_checks = 0;
static const double kPi = 3.14159265358979323846;
static const uint32_t kFs = 48000;
static const double kTwo64 = 18446744073709551616.0;

static void check(const std::string& what, double value, double reference, double tolerance) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tolerance;
    ++g_checks;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL",
                what.c_str(), value, reference, err, tolerance);
}

static uint64_t step_of(double f) { return static_cast<uint64_t>(f / kFs * kTwo64); }

static double phase_of(uint64_t step, uint64_t n) {
    const uint64_t p = n * step;  // modulo 2^64, as the oscillator
    return static_cast<double>(p) * (2.0 * kPi / kTwo64);
}

// 1. One input: y = G A sin(phi + theta) + noise; the stimulus is A at the reference's phase.
static void check_stepped_single(double f, double window_s, uint32_t expected_m) {
    const uint64_t W = static_cast<uint64_t>(std::llround(window_s * kFs));
    const uint64_t step = step_of(f);
    const double A = 0.1, G = 0.5, theta = 0.7;
    const std::complex<double> h_true = std::polar(G, theta);
    // the noise for a whole-window SNR of 30 dB by the Hann window's error 6 sigma^2 / (W A^2)
    const double sigma = std::sqrt(G * G * A * A * static_cast<double>(W) / 6000.0);
    std::mt19937_64 rng(1000 + expected_m);
    std::normal_distribution<double> noise(0.0, sigma);
    std::vector<float> y(W);
    const int trials = 4000;
    double sum_snr = 0.0, sum_err = 0.0;
    uint32_t m_used = 0;
    for (int t = 0; t < trials; ++t) {
        for (uint64_t n = 0; n < W; ++n)
            y[n] = static_cast<float>(G * A * std::sin(phase_of(step, n) + theta) + noise(rng));
        SteppedPoint p;
        fra_stepped_point(nullptr, 0, y.data(), 1, 0, W, 0, 0, step, A, 0, W, 1, &p);
        sum_err += std::norm(std::complex<double>(p.h_re, p.h_im) - h_true);
        sum_snr += fra_stepped_snr(nullptr, 0, y.data(), 1, 0, W, 0, 0, step, A, 0, W, &m_used);
    }
    const double err = sum_err / trials, snr_ref = std::norm(h_true) / err, snr_mean = sum_snr / trials;
    char what[160];
    std::snprintf(what, sizeof what, "stepped sine, one input, %.0f Hz, window %.2f s", f, window_s);
    check(std::string(what) + ": segments M", m_used, expected_m, 0.0);
    check(std::string(what) + ": whole window's error against 6 sigma^2 / (W A^2) (ratio)",
          err / (6.0 * sigma * sigma / (static_cast<double>(W) * A * A)), 1.0, 0.06);
    check(std::string(what) + ": mean SNR estimate against |H|^2 / E|dH|^2 (ratio)", snr_mean / snr_ref, 1.0,
          expected_m == 4 ? 0.08 : 0.06);
    std::printf("  (SNR %.2f dB by the trials' error, mean estimate %.2f dB)\n", 10.0 * std::log10(snr_ref),
                10.0 * std::log10(snr_mean));
}

// 2. Two inputs: x = A sin(phi) + noise, y = G A sin(phi + theta) + noise; H1 from fra_stepped_pair.
static void check_stepped_pair() {
    const double f = 1000.0, window_s = 0.24;
    const uint64_t W = static_cast<uint64_t>(std::llround(window_s * kFs));
    const uint64_t step = step_of(f);
    const double A = 0.1, G = 0.5, theta = 0.7;
    const std::complex<double> h_true = std::polar(G, theta);
    const double sigma_y = std::sqrt(G * G * A * A * static_cast<double>(W) / 6000.0), sigma_x = 0.5 * sigma_y / G;
    std::mt19937_64 rng(2024);
    std::normal_distribution<double> unit(0.0, 1.0);
    std::vector<float> xy(2 * W);
    const int trials = 4000;
    double sum_snr = 0.0, sum_err = 0.0;
    for (int t = 0; t < trials; ++t) {
        for (uint64_t n = 0; n < W; ++n) {
            const double phi = phase_of(step, n);
            xy[2 * n] = static_cast<float>(A * std::sin(phi) + sigma_x * unit(rng));
            xy[2 * n + 1] = static_cast<float>(G * A * std::sin(phi + theta) + sigma_y * unit(rng));
        }
        SteppedPair p;
        fra_stepped_pair(xy.data(), xy.data() + 1, 2, W, step, &p);
        sum_err += std::norm(p.h1 - h_true);
        sum_snr += fra_stepped_snr(xy.data(), 2, xy.data() + 1, 2, 0, W, 0, 0, step, A, 0, W, nullptr);
    }
    const double err = sum_err / trials, snr_ref = std::norm(h_true) / err, snr_mean = sum_snr / trials;
    check("stepped sine, two inputs, 1000 Hz, window 0.24 s, noise on both: mean SNR estimate against "
          "|H|^2 / E|dH1|^2 (ratio)", snr_mean / snr_ref, 1.0, 0.06);
    std::printf("  (SNR %.2f dB by the trials' error of H1, mean estimate %.2f dB)\n", 10.0 * std::log10(snr_ref),
                10.0 * std::log10(snr_mean));
}

// 3. Periodic white noise, order 13, through a delay and a gain with a little colour (a two-tap filter), P periods
// after a lead-in; the reference rendered (dx null) or recorded with noise.
static void check_periodic(uint32_t P, bool noisy_reference) {
    const uint32_t N = 8192, ramp = kFs / 200;
    const uint64_t length = static_cast<uint64_t>(N) * (P + 1);
    Generator g;
    gen_init(&g, 1, kFs);
    const int s = gen_add_periodic_noise(&g, 1, N, false, 100.0, 10000.0, 0.05, 1, 0, length, ramp);
    g.src[s].ramp_frames = ramp;
    std::vector<float> played(length);
    gen_render(&g, 0, static_cast<uint32_t>(length), played.data());
    gen_free(&g);
    const uint32_t D = 50;
    const double c0 = 0.6, c1 = -0.2;
    const auto h_true = [&](double f) {
        const double w = 2.0 * kPi * f / kFs;
        return std::polar(1.0, -w * D) * (c0 + c1 * std::polar(1.0, -w));
    };
    const double sigma = 2e-3, sigma_x = noisy_reference ? 1e-3 : 0.0;
    std::mt19937_64 rng(3000 + P + (noisy_reference ? 100 : 0));
    std::normal_distribution<double> unit(0.0, 1.0);
    FftRealD* fft = fft_reald_create(N);
    std::vector<double> xm(N), ym(N), sy(N), sx(N), ey(N), ex(N), dy(N), dx(N), ir(N), nir(N), spec(N + 2), work(N);
    std::vector<double> nspec(N + 2);
    double err_power = 0.0, noise_power = 0.0;
    const int trials = 20;
    for (int t = 0; t < trials; ++t) {
        std::fill(xm.begin(), xm.end(), 0.0);
        std::fill(ym.begin(), ym.end(), 0.0);
        std::fill(sy.begin(), sy.end(), 0.0);
        std::fill(sx.begin(), sx.end(), 0.0);
        for (uint32_t p = 1; p <= P; ++p) {
            const double sign = (p & 1u) ? -1.0 : 1.0;
            for (uint32_t i = 0; i < N; ++i) {
                const uint64_t n = static_cast<uint64_t>(p) * N + i;
                const double xin = played[n] + sigma_x * unit(rng);
                const double yin = c0 * (n >= D ? played[n - D] : 0.0) + c1 * (n >= D + 1 ? played[n - D - 1] : 0.0) +
                                   sigma * unit(rng);
                xm[i] += noisy_reference ? xin : played[n];
                ym[i] += yin;
                sy[i] += sign * yin;
                sx[i] += sign * xin;
            }
            if ((p & 1u) == 0) {
                ey = sy;
                ex = sx;
            }
        }
        const uint32_t even = P & ~1u;
        const double scale = 1.0 / std::sqrt(static_cast<double>(even) * P);
        for (uint32_t i = 0; i < N; ++i) {
            xm[i] /= P;
            ym[i] /= P;
            dy[i] = ey[i] * scale;
            dx[i] = ex[i] * scale;
        }
        fra_periodic_deconvolve(xm.data(), ym.data(), N, kFs, 100.0, 10000.0, ir.data());
        fra_periodic_noise(xm.data(), ym.data(), noisy_reference ? dx.data() : nullptr, dy.data(), N, kFs, 100.0,
                           10000.0, nir.data());
        fft_reald_forward(fft, ir.data(), spec.data(), work.data());
        fft_reald_forward(fft, nir.data(), nspec.data(), work.data());
        for (uint32_t k = 0; k <= N / 2; ++k) {
            const double f = static_cast<double>(k) * kFs / N;
            if (f < 200.0 || f > 8000.0) continue;
            err_power += std::norm(std::complex<double>(spec[2 * k], spec[2 * k + 1]) - h_true(f));
            noise_power += std::norm(std::complex<double>(nspec[2 * k], nspec[2 * k + 1]));
        }
    }
    fft_reald_destroy(fft);
    char what[200];
    std::snprintf(what, sizeof what, "periodic white noise, order 13, %u periods, %s: noise impulse's power against the "
                  "response's error, 200 Hz to 8 kHz (ratio)", P,
                  noisy_reference ? "recorded reference with noise" : "reference from the output");
    check(what, noise_power / err_power, 1.0, 0.05);
}

// 4. A synchronised sweep of 1 s from 100 Hz to 10 kHz through the same delay and two-tap filter, recorded as run_sweep
// records it: b = 0.1 s ahead, an alignment search of 0.2 s, a tail of 0.2 s, the sweep arriving at u0 = b + 0.05 s.
struct SweepBands {
    double ratio[3];  // the noise window's power over the impulse's error, per band
};

static SweepBands sweep_bands(bool longer_record) {
    const uint64_t b = kFs / 10, s = kFs / 5, tail = kFs / 5, latency = kFs / 20;
    double L_rate = 0.0;
    const uint64_t Ts = gen_sweep_frames(SWEEP_SYNCHRONIZED, 100.0, 10000.0, kFs, kFs, &L_rate);
    Generator g;
    gen_init(&g, 1, kFs);
    gen_add_sweep(&g, 1, SWEEP_SYNCHRONIZED, 100.0, 10000.0, kFs, 0.5, kFs / 50, 0, 0);
    std::vector<float> sweep(Ts);
    gen_render(&g, 0, static_cast<uint32_t>(Ts), sweep.data());
    gen_free(&g);
    const uint64_t R = b + s + Ts + tail, u0 = b + latency, a = s + tail, L = a + b;
    const uint64_t extra = a + u0;  // Eq. (162)
    const uint64_t record = longer_record ? R + extra : R;
    uint32_t fft_length = 4;
    while (fft_length < 2 * record) fft_length *= 2;
    const uint32_t D = 50;
    const double c0 = 0.6, c1 = -0.2, sigma = 1e-3;
    std::vector<float> x(record, 0.0f), y0(record, 0.0f), y(record);
    for (uint64_t i = 0; i < Ts; ++i) x[u0 + i] = sweep[i];
    for (uint64_t n = 0; n < record; ++n)
        y0[n] = static_cast<float>(c0 * (n >= D ? x[n - D] : 0.0f) + c1 * (n >= D + 1 ? x[n - D - 1] : 0.0f));
    std::vector<double> ir0(fft_length), ir(fft_length);
    fra_sweep_deconvolve(x.data(), y0.data(), static_cast<uint32_t>(record), kFs, 100.0, 10000.0, fft_length,
                         ir0.data());
    // the window's spectra: L frames, a rectangular gate, zero-padded
    uint32_t n_out = 4;
    while (n_out < L) n_out *= 2;
    FftRealD* fft = fft_reald_create(n_out);
    std::vector<double> buf(n_out), spec(n_out + 2), work(n_out);
    const auto window_power = [&](const std::vector<double>& c, int64_t offset, std::vector<double>& power) {
        std::fill(buf.begin(), buf.end(), 0.0);
        for (int64_t j = 0; j < static_cast<int64_t>(L); ++j) {
            const int64_t frame = j - static_cast<int64_t>(b) + offset;
            buf[j] = c[static_cast<size_t>((frame + fft_length) % fft_length)];
        }
        fft_reald_forward(fft, buf.data(), spec.data(), work.data());
        power.resize(n_out / 2 + 1);
        for (uint32_t k = 0; k <= n_out / 2; ++k) power[k] = spec[2 * k] * spec[2 * k] + spec[2 * k + 1] * spec[2 * k + 1];
    };
    std::vector<double> diff(fft_length), p_err, p_noise;
    const double edges[4] = {150.0, 500.0, 2000.0, 9000.0};
    double err_band[3] = {}, noise_band[3] = {};
    std::mt19937_64 rng(longer_record ? 4001 : 4002);
    std::normal_distribution<double> unit(0.0, 1.0);
    const int trials = 4;
    for (int t = 0; t < trials; ++t) {
        for (uint64_t n = 0; n < record; ++n) y[n] = static_cast<float>(y0[n] + sigma * unit(rng));
        fra_sweep_deconvolve(x.data(), y.data(), static_cast<uint32_t>(record), kFs, 100.0, 10000.0, fft_length,
                             ir.data());
        for (uint32_t i = 0; i < fft_length; ++i) diff[i] = ir[i] - ir0[i];
        window_power(diff, 0, p_err);                         // the impulse's error on [-b, a)
        window_power(ir, static_cast<int64_t>(L), p_noise);  // the noise impulse: frames [a, a + L)
        for (uint32_t k = 0; k <= n_out / 2; ++k) {
            const double f = static_cast<double>(k) * kFs / n_out;
            for (int band = 0; band < 3; ++band)
                if (f >= edges[band] && f < edges[band + 1]) {
                    err_band[band] += p_err[k];
                    noise_band[band] += p_noise[k];
                }
        }
    }
    fft_reald_destroy(fft);
    SweepBands out;
    for (int band = 0; band < 3; ++band) out.ratio[band] = noise_band[band] / err_band[band];
    return out;
}

static void check_sweep() {
    const char* names[3] = {"150 to 500 Hz", "500 Hz to 2 kHz", "2 to 9 kHz"};
    const SweepBands longer = sweep_bands(true);
    for (int band = 0; band < 3; ++band)
        check(std::string("synchronised sweep, longer record (Eq. 162): noise impulse's power against the impulse's "
                          "error, ") + names[band] + " (ratio)", longer.ratio[band], 1.0, 0.15);
    const SweepBands plain = sweep_bands(false);
    std::printf("  (rejected design, the same frames without the longer record: ratios %.3f, %.3f, %.3f)\n",
                plain.ratio[0], plain.ratio[1], plain.ratio[2]);
    check("rejected design, without the longer record: noise impulse's power against the impulse's error, 2 to 9 kHz, "
          "is under one half", plain.ratio[2] < 0.5 ? 1.0 : 0.0, 1.0, 0.0);
}

// 5. H_r (fra_stepped_ratio): x the reference, y the response, interleaved, 16 periods of 1 kHz (768 frames at 48 kHz),
// the fewest a step's dwell holds (fra_step_dwell_s).
static void check_stepped_ratio() {
    const double f = 1000.0, A = 0.1;
    const uint64_t W = 768;
    const uint64_t step = step_of(f);
    // the response at f and at 2 f
    const std::complex<double> h_f = std::polar(0.5, 0.7), h_2f = std::polar(0.2, -1.1);
    std::vector<float> xy(2 * W);
    // a. no noise: a second harmonic of 10 % and an offset on the reference, the response weighting its fundamental and
    // its second harmonic differently, with an offset of its own; the samples are floats, so the error is the
    // rounding of 24-bit mantissas, about 1e-7 of the amplitude, which 2e-6 covers (a choice)
    for (uint64_t n = 0; n < W; ++n) {
        const double phi = phase_of(step, n);
        xy[2 * n] = static_cast<float>(A * std::sin(phi) + 0.1 * A * std::sin(2.0 * phi + 0.3) + 0.02);
        xy[2 * n + 1] = static_cast<float>(std::abs(h_f) * A * std::sin(phi + std::arg(h_f)) +
                                           std::abs(h_2f) * 0.1 * A * std::sin(2.0 * phi + 0.3 + std::arg(h_2f)) - 0.01);
    }
    std::complex<double> hr;
    const bool fitted = fra_stepped_ratio(xy.data(), 2, 0, 1, W, step, &hr);
    check("H_r, no noise, a harmonic and an offset on both inputs: fitted", fitted ? 1.0 : 0.0, 1.0, 0.0);
    check("H_r, no noise, a harmonic and an offset on both inputs: |H_r - H(f)| / |H(f)|",
          std::abs(hr - h_f) / std::abs(h_f), 0.0, 2e-6);
    // pure sines: H_r, H1 and H2 the same response
    for (uint64_t n = 0; n < W; ++n) {
        const double phi = phase_of(step, n);
        xy[2 * n] = static_cast<float>(A * std::sin(phi));
        xy[2 * n + 1] = static_cast<float>(std::abs(h_f) * A * std::sin(phi + std::arg(h_f)));
    }
    SteppedPair pair;
    const bool paired = fra_stepped_pair(xy.data(), xy.data() + 1, 2, W, step, &pair);
    fra_stepped_ratio(xy.data(), 2, 0, 1, W, step, &hr);
    check("H_r, pure sines: fra_stepped_pair valid", paired ? 1.0 : 0.0, 1.0, 0.0);
    check("H_r, pure sines: |H_r - H1| / |H|", std::abs(hr - pair.h1) / std::abs(h_f), 0.0, 2e-6);
    check("H_r, pure sines: |H_r - H2| / |H|", std::abs(hr - pair.h2) / std::abs(h_f), 0.0, 2e-6);
    // b. noise on the reference alone, for a whole-window SNR S = W A^2 / (6 sigma^2) of 2 by the Hann window's error
    // (check 1): E[H_r] = H (1 - e^(-S)), plan Eq. 574 with the whole window's SNR in place of M S. The response has no
    // noise, so its fit is exact and H / H_r is the reference's fit over A: S is estimated from those, as
    // |mean u|^2 / (mean |u|^2 - |mean u|^2). The mean of 1 / (1 + z) has heavy tails: over 16000 trials its standard
    // deviation at S = 2 is about 0.011 (0.0215 for 4000, from 400 repetitions of z complex Gaussian), so 0.05 is
    // about 4.5 of them, a choice; 1 - e^(-2) = 0.865 sets the bias 12 of them away from no bias.
    const double S = 2.0;
    const double sigma_x = A * std::sqrt(static_cast<double>(W) / (6.0 * S));
    std::mt19937_64 rng(5175);
    std::normal_distribution<double> unit(0.0, 1.0);
    const int trials = 16000;
    std::complex<double> sum_ratio = {}, sum_u = {};
    double sum_u2 = 0.0;
    int used = 0;
    for (int t = 0; t < trials; ++t) {
        for (uint64_t n = 0; n < W; ++n) {
            const double phi = phase_of(step, n);
            xy[2 * n] = static_cast<float>(A * std::sin(phi) + sigma_x * unit(rng));
            xy[2 * n + 1] = static_cast<float>(std::abs(h_f) * A * std::sin(phi + std::arg(h_f)));
        }
        if (!fra_stepped_ratio(xy.data(), 2, 0, 1, W, step, &hr)) continue;
        ++used;
        sum_ratio += hr / h_f;
        const std::complex<double> u = h_f / hr;
        sum_u += u;
        sum_u2 += std::norm(u);
    }
    const double count = static_cast<double>(used);
    const std::complex<double> mean_ratio = sum_ratio / count, mean_u = sum_u / count;
    const double s_est = std::norm(mean_u) / (sum_u2 / used - std::norm(mean_u));
    check("H_r, noise on the reference: trials fitted", used, trials, 0.0);
    check("H_r, noise on the reference: the reference's whole-window SNR from the trials against the design's 2",
          s_est, S, 0.1);
    check("H_r, noise on the reference: mean of Re(H_r / H) against 1 - e^(-S)", mean_ratio.real(),
          1.0 - std::exp(-s_est), 0.05);
    check("H_r, noise on the reference: mean of Im(H_r / H)", mean_ratio.imag(), 0.0, 0.05);
}

int main() {
    std::printf("the stepped sine with one input: segments' scatter against the whole window's error\n");
    check_stepped_single(1000.0, 0.24, 16);
    check_stepped_single(100.0, 0.24, 6);
    check_stepped_single(100.0, 0.16, 4);
    std::printf("the stepped sine with two inputs\n");
    check_stepped_pair();
    std::printf("the periodic excitation: the alternating sum of the periods\n");
    check_periodic(4, false);
    check_periodic(5, false);
    check_periodic(4, true);
    std::printf("the synchronised sweep: the noise after the impulse\n");
    check_sweep();
    std::printf("the stepped sine with two inputs: H_r, the ratio of the whole-window fits\n");
    check_stepped_ratio();
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
