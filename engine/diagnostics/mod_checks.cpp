// Plain check runner for the modulation on the generator's rows (gen_mod.h; framework_plan.md, Section 105). Each
// check prints its value, its reference or limit, the error and the tolerance; the program returns 1 if any fails.
//
// The generator runs at fs = 65536 Hz and every line is read from a 65536-point transform of the output after the
// modulation has faded in, so that every whole number of hertz is a bin and no line leaks. The output is float32, whose
// rounding lies near -190 dB per bin; the floor the plan sets is -140 dBc (1e-7 of the carrier's amplitude A).
//
//   1. AM by the row's own sine: the carrier A and two sidebands A m / 2 (plan Eq. 390), nothing else above the floor;
//      the suppressed carrier: the sidebands alone.
//   2. PM and FM by the row's own sine: the lines A |J_n(beta)| at f_c + n f_m (Eq. 393), beta = delta f / f_m for FM.
//   3. AM by a square, a sawtooth and a triangle: with fewer than 32 harmonics in the band, the Fourier series' lines
//      exactly (a carrier of 5000 Hz and 1300 Hz, so that no line folded about 0 Hz meets another); with more (50 Hz),
//      the upper sidebands in the band's lower 85 % within the edge kernel's ripple, and no line above the floor off the
//      lines |f_c +- k f_m| (an alias, folded about fs/2) or beyond 1.12 times the band.
//   4. FM by a triangle, a square and a sawtooth, by the series and by the kernel: the output frame by frame against
//      A sin(theta_c + 2 pi (delta f / f_m) S(x)) from the engine's own shape function; and the kernel's S of a square
//      and a sawtooth against the integral of its s (Simpson's rule), with a zero mean.
//   5. AM on a white noise: the product of the unmodulated noise and 1 + m sin, frame by frame.
//   6. Continuity: a tone whose depth, modulating frequency, shape and angle part change while it plays (smooth shapes,
//      whose own steps are bounded): no step between frames larger than the signals' largest.
//   7. The corrected integrator: its response against the integral 15 frames late, and FM of a tone by another row (a
//      300 Hz tone of 1 FS) giving the lines J_n(3); PM by that row giving J_n(1).
//   8. The rows' order and loops: the command's parsing refuses a row taking itself, loops are found, the render order
//      puts a row after those it takes.
//   9. A wave modulated in phase, played from its harmonics: harmonic k's lines (4 A / (pi k)) |J_n(k beta)|.
//  10. AM by an input through the pass block, and the rings the pass-through must read.
//  11. The modulators' phase references through the command queue.
//  12. FM of a sawtooth played from its harmonics, counted at the highest instantaneous frequency: no alias.
//  13. AM by a square whose edges fall on frames: every period the same (Section 126.6).
//  14. AM of a square played from its harmonics (framework_plan.md, Section 129): the top line B_m of each kind of
//      modulator; by the row's own sine, the harmonics above the fundamental kept below 0.45 fs - f_m with their
//      sidebands exactly and nothing else above the floor; by the row's own square (by the series and by the kernel)
//      and by another row with a stated band, no line off the products' grid (100 Hz, 1000 Hz), where a line folded
//      about fs/2 would fall; a row without a stated band makes no room.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <vector>
#if defined(_LIBCPP_VERSION)
#include <math.h>  // jn (bessel_j, below)
#endif

#include "fft.h"
#include "gen_commands.h"
#include "gen_filter.h"
#include "gen_mod.h"
#include "generator.h"
#include "nco.h"

static int g_failures = 0;
static const double kPi = 3.14159265358979323846;
static const uint32_t kFs = 65536;
static const uint32_t kN = 65536;

// The Bessel function of the first kind J_n(x) of integer order: std::cyl_bessel_j, which LLVM's libc++ (Android's
// NDK) lacks; there the C library's jn (POSIX; FreeBSD's implementation in Android's libm) gives it.
static double bessel_j(int n, double x) {
#if defined(_LIBCPP_VERSION)
    return jn(n, x);
#else
    return std::cyl_bessel_j(n, x);
#endif
}

static void check(const char* name, double value, double reference, double tolerance) {
    const double error = std::fabs(value - reference);
    const bool ok = error <= tolerance;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name, value,
                reference, error, tolerance);
}

static void check_at_most(const char* name, double value, double limit) {
    const bool ok = value <= limit;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, at most %.9g\n", ok ? "ok  " : "FAIL", name, value, limit);
}

static Generator* new_gen() {
    Generator* g = new Generator;
    gen_init(g, 1, kFs);
    gen_mod_attach(g, 480);
    return g;
}

static void free_gen(Generator* g) {
    gen_free(g);
    delete g;
}

// frames 0 .. total - 1 rendered in blocks of 480 (the chunks inside are 256)
static std::vector<float> render(Generator* g, uint64_t total, uint64_t from = 0) {
    std::vector<float> out(total);
    for (uint64_t n = 0; n < total; n += 480) {
        const uint32_t k = static_cast<uint32_t>(std::min<uint64_t>(480, total - n));
        gen_render(g, from + n, k, out.data() + n);
    }
    return out;
}

// the peak amplitude of every bin of the last kN frames
static std::vector<double> lines(const std::vector<float>& x) {
    FftRealD* p = fft_reald_create(kN);
    std::vector<double> in(kN), X(kN + 2), work(kN), amp(kN / 2 + 1);
    const size_t off = x.size() - kN;
    for (uint32_t i = 0; i < kN; ++i) in[i] = x[off + i];
    fft_reald_forward(p, in.data(), X.data(), work.data());
    fft_reald_destroy(p);
    for (uint32_t k = 0; k <= kN / 2; ++k)
        amp[k] = (k == 0 || k == kN / 2 ? 1.0 : 2.0) * std::hypot(X[2 * k], X[2 * k + 1]) / kN;
    return amp;
}

// Compare the expected lines (bin -> amplitude) and the largest other bin, both against the floor A 1e-7.
// line_tol: 2e-9 of A, about the accuracy of the library's Bessel functions and far below the -140 dBc floor
static void compare_lines(const char* what, const std::vector<double>& amp, const std::map<uint32_t, double>& expect,
                          double A, double line_tol = 2e-9) {
    double worst = 0.0, other = 0.0;
    for (const auto& kv : expect) {
        if (kv.first >= amp.size()) continue;
        worst = std::max(worst, std::fabs(amp[kv.first] - kv.second));
    }
    for (uint32_t k = 0; k < amp.size(); ++k)
        if (expect.find(k) == expect.end()) other = std::max(other, amp[k]);
    char name[160];
    std::snprintf(name, sizeof(name), "%s: largest error of the expected lines / A", what);
    check(name, worst / A, 0.0, line_tol);
    std::snprintf(name, sizeof(name), "%s: largest other bin / A (the -140 dBc floor)", what);
    check_at_most(name, other / A, 1e-7);
}

static ModSet am_set(uint32_t kind, uint32_t shape, double m, double fm, double phase, double band) {
    ModSet s = {};
    s.am.kind = kind;
    s.am.from = MOD_OWN;
    s.am.shape = shape;
    s.am.depth = m;
    s.am.freq = fm;
    s.am.phase = phase;
    s.am.band = band;
    return s;
}

static ModSet angle_set(uint32_t kind, uint32_t shape, double dev, double fm, double phase, double band) {
    ModSet s = {};
    s.angle.kind = kind;
    s.angle.from = MOD_OWN;
    s.angle.shape = shape;
    s.angle.depth = dev;
    s.angle.freq = fm;
    s.angle.phase = phase;
    s.angle.band = band;
    return s;
}

static int tone(Generator* g, uint32_t row, double f, double A, uint32_t mask = 1) {
    const int n = gen_add_tone(g, mask, f, A, 0.0, 0, UINT64_MAX, 480);
    g->src[n].slot = row;
    return n;
}

static const double kFc = 5000.0, kA = 0.5;
static double band_of(double fc) { return 0.45 * kFs - fc; }

// 1 -------------------------------------------------------------------------------------------------------------------
static void am_sine() {
    std::printf("1. AM by the row's own sine (Eq. 390)\n");
    for (uint32_t kind : {AM_ON, AM_SUPPRESSED}) {
        Generator* g = new_gen();
        tone(g, 0, kFc, kA);
        const double m = 0.3, fm = 100.0;
        ModSet s = am_set(kind, MOD_SINE, m, fm, 0.4, band_of(kFc));
        gen_mod_set(g, 0, &s, 0);
        const std::vector<double> amp = lines(render(g, 3 * kN));
        std::map<uint32_t, double> e = {{static_cast<uint32_t>(kFc - fm), kA * m / 2},
                                        {static_cast<uint32_t>(kFc + fm), kA * m / 2}};
        if (kind == AM_ON) e[static_cast<uint32_t>(kFc)] = kA;
        compare_lines(kind == AM_ON ? "AM, m 0.3 at 100 Hz" : "AM with its carrier suppressed", amp, e, kA);
        free_gen(g);
    }
}

// 2 -------------------------------------------------------------------------------------------------------------------
static void bessel_lines(std::map<uint32_t, double>* e, double fc, double fm, double beta, double A) {
    for (int k = -60; k <= 60; ++k) {
        const double j = std::fabs(bessel_j(std::abs(k), beta)) * A;
        if (j < 1e-12 * A) continue;
        const double f = fc + k * fm;
        if (f <= 0.0 || f >= 0.5 * kFs) continue;
        (*e)[static_cast<uint32_t>(std::llround(f))] = j;
    }
}

static void angle_sine() {
    std::printf("2. PM and FM by the row's own sine (Eq. 393)\n");
    struct Case {
        uint32_t kind;
        double dev, fm, beta;
        const char* name;
    } cases[] = {{ANGLE_PM, 1.5, 200.0, 1.5, "PM, beta 1.5 at 200 Hz"},
                 {ANGLE_FM, 600.0, 200.0, 3.0, "FM, 600 Hz at 200 Hz (beta 3)"}};
    for (const Case& c : cases) {
        Generator* g = new_gen();
        tone(g, 0, kFc, kA);
        ModSet s = angle_set(c.kind, MOD_SINE, c.dev, c.fm, 1.1, band_of(kFc));
        gen_mod_set(g, 0, &s, 0);
        const std::vector<double> amp = lines(render(g, 3 * kN));
        std::map<uint32_t, double> e;
        bessel_lines(&e, kFc, c.fm, c.beta, kA);
        compare_lines(c.name, amp, e, kA);
        free_gen(g);
    }
}

// 3 -------------------------------------------------------------------------------------------------------------------
static double coef(uint32_t shape, uint32_t k) {  // as gen_mod.cpp's series
    switch (shape) {
    case MOD_TRIANGLE: return k % 2 == 0 ? 0.0 : ((((k - 1) / 2) % 2 == 0) ? 8.0 : -8.0) / (kPi * kPi * k * k);
    case MOD_SQUARE: return k % 2 == 0 ? 0.0 : 4.0 / (kPi * k);
    case MOD_SAWTOOTH: return (k % 2 == 1 ? 2.0 : -2.0) / (kPi * k);
    default: return k == 1 ? 1.0 : 0.0;
    }
}

static void am_shapes() {
    std::printf("3. AM by a square, a sawtooth and a triangle\n");
    const char* names[] = {"sine", "triangle", "square", "sawtooth"};
    const double m = 0.5;
    const double band = band_of(kFc);
    for (uint32_t shape : {MOD_TRIANGLE, MOD_SQUARE, MOD_SAWTOOTH}) {
        // the series: 1300 Hz leaves 18 harmonics below the band
        {
            Generator* g = new_gen();
            tone(g, 0, kFc, kA);
            const double fm = 1300.0;
            ModSet s = am_set(AM_ON, shape, m, fm, 0.0, band);
            gen_mod_set(g, 0, &s, 0);
            const std::vector<double> amp = lines(render(g, 3 * kN));
            std::map<uint32_t, double> e = {{static_cast<uint32_t>(kFc), kA}};
            for (uint32_t k = 1; k * fm < band; ++k) {
                const double b = std::fabs(coef(shape, k)) * kA * m / 2;
                if (b == 0.0) continue;
                e[static_cast<uint32_t>(kFc + k * fm)] = b;
                if (kFc - k * fm > 0) e[static_cast<uint32_t>(kFc - k * fm)] = b;
                else e[static_cast<uint32_t>(k * fm - kFc)] = b;  // folded about 0 Hz (no overlap here)
            }
            char name[96];
            std::snprintf(name, sizeof(name), "AM by a %s at 1300 Hz, its series cut at the band", names[shape]);
            compare_lines(name, amp, e, kA);
            free_gen(g);
        }
        // the kernel: 50 Hz leaves 489 harmonics below the band; a carrier of 5010 Hz keeps the lines folded about 0 Hz
        // off the upper sidebands' grid
        {
            Generator* g = new_gen();
            const double fc = 5010.0, bnd = band_of(fc);
            tone(g, 0, fc, kA);
            const double fm = 50.0;
            ModSet s = am_set(AM_ON, shape, m, fm, 0.0, bnd);
            gen_mod_set(g, 0, &s, 0);
            const std::vector<double> amp = lines(render(g, 3 * kN));
            double worst = 0.0, alias = 0.0, beyond = 0.0;
            for (uint32_t bin = 1; bin < amp.size(); ++bin) {
                const double up = std::fabs(bin - fc), down = bin + fc;  // |f_c +- k f_m| for some k
                const bool line = std::fmod(up, fm) == 0.0 || std::fmod(down, fm) == 0.0;
                if (!line) {
                    alias = std::max(alias, amp[bin]);
                    continue;
                }
                if (bin < fc || std::fmod(up, fm) != 0.0) continue;  // the lower sidebands
                const uint32_t k = static_cast<uint32_t>(std::llround(up / fm));
                if (k == 0) continue;
                if (up > 1.12 * bnd) {
                    beyond = std::max(beyond, amp[bin]);
                    continue;
                }
                if (up <= 0.85 * bnd) {
                    const double want = std::fabs(coef(shape, k)) * kA * m / 2;
                    worst = std::max(worst, std::fabs(amp[bin] - want));
                }
            }
            char name[128];
            std::snprintf(name, sizeof(name), "AM by a %s at 50 Hz (kernel): lines below 0.85 of the band, error / A",
                          names[shape]);
            check_at_most(name, worst / kA, 1e-7);
            std::snprintf(name, sizeof(name), "AM by a %s at 50 Hz (kernel): largest alias off the grid / A",
                          names[shape]);
            check_at_most(name, alias / kA, 1e-7);
            std::snprintf(name, sizeof(name), "AM by a %s at 50 Hz (kernel): largest line beyond 1.12 band / A",
                          names[shape]);
            check_at_most(name, beyond / kA, 1e-7);
            free_gen(g);
        }
    }
}

// 4 -------------------------------------------------------------------------------------------------------------------
static void fm_shapes() {
    std::printf("4. FM by a triangle, a square and a sawtooth\n");
    const char* names[] = {"sine", "triangle", "square", "sawtooth"};
    for (uint32_t shape : {MOD_TRIANGLE, MOD_SQUARE, MOD_SAWTOOTH}) {
        for (double fm : {1500.0, 100.0}) {  // the series and the kernel
            Generator* g = new_gen();
            const double fc = 12000.0, dev = 2.0 * fm, band = band_of(fc);
            tone(g, 0, fc, kA);
            ModSet s = angle_set(ANGLE_FM, shape, dev, fm, 0.0, band);
            gen_mod_set(g, 0, &s, 0);
            const std::vector<float> y = render(g, kN);
            // after the fade: A sin(theta_c + 2 pi (dev / fm) S(x)), the tone and its modulator from output frame 0
            const uint64_t step = nco_step(fc, kFs), mstep = nco_step(fm, kFs);
            double worst = 0.0;
            for (uint64_t n = 4096; n < kN; n += 7) {
                const double x = static_cast<double>(n * mstep) / kTwoTo64;
                const double S = gen_mod_shape_at(shape, fm, band, kFs, x, true);
                const double th = nco_radians(n * step) + 2.0 * kPi * (dev / fm) * S;
                worst = std::max(worst, std::fabs(y[n] - kA * std::sin(th)));
            }
            char name[128];
            std::snprintf(name, sizeof(name), "FM by a %s at %g Hz, deviation %g Hz: frame by frame, error / A",
                          names[shape], fm, dev);
            check(name, worst / kA, 0.0, 2e-7);
            free_gen(g);
        }
    }
    // the kernel's S of a square and a sawtooth is the integral of its s, with a zero mean
    for (uint32_t shape : {MOD_SQUARE, MOD_SAWTOOTH}) {
        const double fm = 100.0, band = band_of(12000.0);
        const uint32_t M = 1 << 16;  // points per cycle, for Simpson's rule
        double integral = 0.0, worst = 0.0, mean = 0.0;
        const double S0 = gen_mod_shape_at(shape, fm, band, kFs, 0.0, true);
        double prev = gen_mod_shape_at(shape, fm, band, kFs, 0.0, false);
        for (uint32_t j = 1; j <= M; ++j) {
            const double x0 = static_cast<double>(j - 1) / M, x1 = static_cast<double>(j) / M;
            const double mid = gen_mod_shape_at(shape, fm, band, kFs, 0.5 * (x0 + x1), false);
            const double end = gen_mod_shape_at(shape, fm, band, kFs, x1, false);
            integral += (prev + 4.0 * mid + end) / (6.0 * M);
            prev = end;
            const double S1 = gen_mod_shape_at(shape, fm, band, kFs, x1, true);
            worst = std::max(worst, std::fabs((S1 - S0) - integral));
            mean += S1 / M;
        }
        char name[128];
        std::snprintf(name, sizeof(name), "the kernel's S of a %s against the integral of its s", names[shape]);
        check(name, worst, 0.0, 1e-9);
        std::snprintf(name, sizeof(name), "the kernel's S of a %s: its mean over a cycle", names[shape]);
        check(name, mean, 0.0, 1e-9);
    }
}

// 5 -------------------------------------------------------------------------------------------------------------------
static void am_noise() {
    std::printf("5. AM on a white noise: the product, frame by frame\n");
    Generator* g = new_gen();
    Generator* h = new_gen();
    const int a = gen_add_noise(g, 1, 0.2, 77, true, 0, UINT64_MAX, 0);
    g->src[a].slot = 4;
    const int b = gen_add_noise(h, 1, 0.2, 77, true, 0, UINT64_MAX, 0);
    h->src[b].slot = 4;
    const double m = 0.7, fm = 37.0, ph = 0.3;
    ModSet s = am_set(AM_ON, MOD_SINE, m, fm, ph, 0.45 * kFs);
    gen_mod_set(g, 4, &s, 0);
    const uint64_t total = 4 * 480 * 10;
    const std::vector<float> y = render(g, total), x = render(h, total);
    double worst = 0.0;
    const uint64_t fade = 480;  // the queue's ramp of this check's block
    for (uint64_t n = fade; n < total; ++n) {
        const double gfac = 1.0 + m * std::sin(2.0 * kPi * fm * n / kFs + ph);
        const double want = static_cast<double>(x[n]) * gfac;
        const double tol = 2.0 * std::fabs(want) * 6e-8 + 1e-12;
        worst = std::max(worst, std::fabs(y[n] - want) / tol);
    }
    check_at_most("AM on noise: largest error / (2 float32 roundings of the product)", worst, 1.0);
    free_gen(g);
    free_gen(h);
}

// 6 -------------------------------------------------------------------------------------------------------------------
static void continuity() {
    std::printf("6. Continuity across changes\n");
    Generator* g = new_gen();
    tone(g, 0, 3000.0, kA);
    std::vector<float> y(5 * kN / 2);
    struct Change {
        uint64_t at;
        ModSet s;
    } changes[] = {{0, am_set(AM_ON, MOD_SINE, 0.2, 100.0, 0.0, band_of(3000.0))},
                   {20000, am_set(AM_ON, MOD_SINE, 0.8, 100.0, 0.0, band_of(3000.0))},
                   {40000, am_set(AM_ON, MOD_TRIANGLE, 0.8, 300.0, 0.5, band_of(3000.0))},
                   {60000, angle_set(ANGLE_PM, MOD_SINE, 2.0, 50.0, 0.0, band_of(3000.0))},
                   {90000, angle_set(ANGLE_FM, MOD_TRIANGLE, 400.0, 40.0, 0.0, band_of(3000.0))},
                   {130000, ModSet{}}};
    size_t c = 0;
    for (uint64_t n = 0; n < y.size(); n += 480) {
        while (c < sizeof(changes) / sizeof(changes[0]) && changes[c].at <= n) {
            gen_mod_set(g, 0, &changes[c].s, n);
            ++c;
        }
        const uint32_t k = static_cast<uint32_t>(std::min<uint64_t>(480, y.size() - n));
        gen_render(g, n, k, y.data() + n);
    }
    // The largest step the signals allow: the carrier's A (1 + m) 2 pi f_i / fs at the highest instantaneous frequency
    // f_i (3000 Hz plus FM's 400 Hz and a quarter more while it fades in), plus A m times the triangle's slope 4 f_m / fs
    // at 300 Hz, plus the fades' own change, A 1.6 pi / (2 ramp).
    const double fmax = 3000.0 + 1.25 * 400.0;
    const double bound = kA * 1.8 * 2.0 * kPi * fmax / kFs + kA * 0.8 * 4.0 * 300.0 / kFs + kA * 1.6 * kPi / (2.0 * 480);
    double step = 0.0;
    for (size_t n = 1; n < y.size(); ++n) step = std::max(step, std::fabs(static_cast<double>(y[n]) - y[n - 1]));
    check_at_most("largest step between frames through five changes", step, bound);
    free_gen(g);
}

// 7 -------------------------------------------------------------------------------------------------------------------
static void integrator() {
    std::printf("7. The corrected integrator, and modulation by another row\n");
    double worst = 0.0;
    for (double f = 1.0; f <= 0.30 * kFs; f *= 1.07) {
        const double w = 2.0 * kPi * f / kFs;
        double hr = 0.0, hi = 0.0;
        for (int j = 0; j < kModFirTaps; ++j) {
            hr += kModFir[j] * std::cos(w * j);
            hi -= kModFir[j] * std::sin(w * j);
        }
        // the running sum exp(i w/2) / (2 i sin(w/2)), against 1/(i w) exp(-i w 15)
        const double sr = std::cos(w / 2) / (2 * std::sin(w / 2)), si = -std::sin(w / 2) / (2 * std::sin(w / 2));
        // (1 / (2 i sin)) exp(i w/2) = (cos + i sin) / (2 i sin) = sin/(2 sin) - i cos/(2 sin)
        const double ar = 0.5, ai = -std::cos(w / 2) / (2 * std::sin(w / 2));
        (void)sr;
        (void)si;
        const double tr = hr * ar - hi * ai, ti = hr * ai + hi * ar;  // the whole
        const double ir = -std::sin(w * kModFirDelay) / w, ii = -std::cos(w * kModFirDelay) / w;  // e^{-iwD}/(iw)
        const double den = std::hypot(ir, ii);
        worst = std::max(worst, std::hypot(tr - ir, ti - ii) / den);
    }
    check_at_most("the running sum and its FIR against the integral 15 frames late, up to 0.30 fs", worst, 5e-10);
    for (uint32_t kind : {ANGLE_FM, ANGLE_PM}) {
        Generator* g = new_gen();
        tone(g, 0, kFc, kA);
        tone(g, 4, 300.0, 1.0, 0);  // the modulating row: 1 FS at 300 Hz, on no output
        ModSet s = {};
        s.angle.kind = kind;
        s.angle.from = MOD_ROW;
        s.angle.src = 4;
        s.angle.depth = kind == ANGLE_FM ? 900.0 : 1.0;
        gen_mod_set(g, 0, &s, 0);
        const std::vector<double> amp = lines(render(g, 3 * kN));
        std::map<uint32_t, double> e;
        bessel_lines(&e, kFc, 300.0, kind == ANGLE_FM ? 3.0 : 1.0, kA);
        compare_lines(kind == ANGLE_FM ? "FM by another row, 900 Hz per FS of a 300 Hz tone (beta 3)"
                                       : "PM by another row, 1 rad per FS of a 300 Hz tone",
                      amp, e, kA, 1e-8);
        free_gen(g);
    }
}

// 8 -------------------------------------------------------------------------------------------------------------------
static void order_and_loops() {
    std::printf("8. The rows' order and loops\n");
    double args[8] = {};
    int64_t iargs[4] = {};
    ModSet s;
    iargs[0] = AM_ON + 16 * MOD_ROW + 65536 * 5;  // row 5 taking row 5
    args[0] = 0.5;
    const char* why = gen_mod_parse(5, args, iargs, kFs, &s);
    check("a row taking itself is refused (1 = refused)", why != nullptr ? 1.0 : 0.0, 1.0, 0.0);
    iargs[0] = AM_ON + 16 * MOD_OWN;
    args[1] = 0.6 * kFs;
    why = gen_mod_parse(5, args, iargs, kFs, &s);
    check("a modulating frequency above fs/2 is refused (1 = refused)", why != nullptr ? 1.0 : 0.0, 1.0, 0.0);
    args[1] = 10.0;
    args[3] = 0.0;
    why = gen_mod_parse(5, args, iargs, kFs, &s);
    check("a good setting is read (1 = read)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check("its band defaults to 0.45 fs", s.am.band, 0.45 * kFs, 1e-9);
    ModSet rows[kModRows] = {};
    rows[4].am.kind = AM_ON;
    rows[4].am.from = MOD_ROW;
    rows[4].am.src = 5;
    rows[5].angle.kind = ANGLE_FM;
    rows[5].angle.from = MOD_ROW;
    rows[5].angle.src = 6;
    check("a chain 4 <- 5 <- 6 is no loop (0)", gen_mod_loop(rows) ? 1.0 : 0.0, 0.0, 0.0);
    rows[6].am.kind = AM_ON;
    rows[6].am.from = MOD_ROW;
    rows[6].am.src = 4;
    check("4 <- 5 <- 6 <- 4 is a loop (1)", gen_mod_loop(rows) ? 1.0 : 0.0, 1.0, 0.0);
    // the render order of the chain
    Generator* g = new_gen();
    for (uint32_t r = 4; r <= 6; ++r) {
        ModSet m = rows[r];
        if (r == 6) m = ModSet{};
        gen_mod_set(g, r, &m, 0);
    }
    uint32_t order[kGfSlots];
    const uint32_t n = gen_mod_order(g, order);
    int at[kGfSlots];
    for (uint32_t k = 0; k < n; ++k) at[order[k]] = static_cast<int>(k);
    check("every row once in the order", n, kGfSlots, 0.0);
    check("row 6 before row 5 (1 = yes)", at[6] < at[5] ? 1.0 : 0.0, 1.0, 0.0);
    check("row 5 before row 4 (1 = yes)", at[5] < at[4] ? 1.0 : 0.0, 1.0, 0.0);
    // a loop that reached the render thread: its rows' row inputs give 0, nothing breaks
    gen_mod_set(g, 6, &rows[6], 1000000);
    tone(g, 4, 1000.0, 0.3);
    tone(g, 5, 2000.0, 0.3);
    tone(g, 6, 3000.0, 0.3);
    const std::vector<float> y = render(g, 2 * 480 * 10, 2000000);
    bool finite = true;
    for (float v : y) finite = finite && std::isfinite(v);
    gen_mod_order(g, order);
    check("a loop: the rows broken (bits 4, 5 and 6)", g->mod->broken & 0x70u, 0x70u, 0.0);
    check("a loop: the output finite (1 = yes)", finite ? 1.0 : 0.0, 1.0, 0.0);
    free_gen(g);
}

// 9 -------------------------------------------------------------------------------------------------------------------
static void wave_pm() {
    std::printf("9. A wave modulated in phase, played from its harmonics\n");
    Generator* g = new_gen();
    const double f = 1000.0, beta = 0.05, fm = 100.0;
    const int n = gen_add_wave(g, 1, WAVE_SQUARE, f, kA, 0.5, 0.0, 0, UINT64_MAX, 480);
    g->src[n].slot = 4;
    gf_wave_harmonic(nullptr, &g->src[n]);
    check("the wave became a harmonic table (8 = SRC_TABLE)", g->src[n].kind, SRC_TABLE, 0.0);
    ModSet s = angle_set(ANGLE_PM, MOD_SINE, beta, fm, 0.0, band_of(f));
    gen_mod_set(g, 4, &s, 0);
    const std::vector<double> amp = lines(render(g, 3 * kN));
    double worst = 0.0;
    for (uint32_t k = 1; k <= 9; k += 2)
        for (int j = -4; j <= 4; ++j) {
            const double want = 4.0 * kA / (kPi * k) * std::fabs(bessel_j(std::abs(j), k * beta));
            const uint32_t bin = static_cast<uint32_t>(k * f + j * fm);
            worst = std::max(worst, std::fabs(amp[bin] - want));
        }
    check("harmonics 1 to 9, sidebands to the 4th: largest error / A", worst / kA, 0.0, 2e-9);
    free_gen(g);
}

// 10 ------------------------------------------------------------------------------------------------------------------
static void input_am() {
    std::printf("10. AM by an input through the pass block\n");
    Generator* g = new_gen();
    Generator* h = new_gen();
    tone(g, 0, kFc, kA);
    tone(h, 0, kFc, kA);
    ModSet s = {};
    s.am.kind = AM_ON;
    s.am.from = MOD_INPUT;
    s.am.src = 1;
    s.am.ring = PASS_RAW;
    s.am.depth = 0.5;
    gen_mod_set(g, 0, &s, 0);
    check("the pass-through reads the raw ring (bit 1)", gen_mod_input_rings(g), 2u, 0.0);
    const uint32_t B = 480, C = 2;
    std::vector<float> data(static_cast<size_t>(B) * C), gate(B, 1.0f), y(B), x(B);
    double worst = 0.0;
    for (uint64_t n0 = 0; n0 < 40 * B; n0 += B) {
        for (uint32_t i = 0; i < B; ++i) {
            data[static_cast<size_t>(i) * C + 0] = 0.9f;  // the other channel
            data[static_cast<size_t>(i) * C + 1] = static_cast<float>(0.8 * std::sin(2.0 * kPi * 300.0 * (n0 + i) / kFs));
        }
        g->pass = PassBlock{{nullptr, data.data()}, {nullptr, gate.data()}, C, B};
        gen_render(g, n0, B, y.data());
        gen_render(h, n0, B, x.data());
        if (n0 < 2 * B) continue;  // the fade in
        for (uint32_t i = 0; i < B; ++i) {
            const double want = static_cast<double>(x[i]) * (1.0 + 0.5 * data[static_cast<size_t>(i) * C + 1]);
            worst = std::max(worst, std::fabs(y[i] - want));
        }
    }
    check("AM by input 2 of the raw ring: largest error / A", worst / kA, 0.0, 2e-7);
    free_gen(g);
    free_gen(h);
}

// 11 ------------------------------------------------------------------------------------------------------------------
static void references() {
    std::printf("11. The modulators' phase references through the command queue\n");
    Generator* g = new_gen();
    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, 480);
    GenCommand c = {};
    c.kind = GC_MOD_SET;
    c.tone = 2;
    c.mod = angle_set(ANGLE_FM, MOD_SINE, 100.0, 7.5, 0.75, 0.45 * kFs);
    c.mod.am = am_set(AM_ON, MOD_SQUARE, 0.5, 3.0, -1.0, 0.45 * kFs).am;
    gen_commands_post(q, &c);
    gen_commands_apply(q, g, 1000);
    uint64_t p0 = 0, st = 0;
    const bool angle_ok = gen_commands_mod_reference(q, 2, 1, &p0, &st);
    check("the angle part's reference is there (1)", angle_ok ? 1.0 : 0.0, 1.0, 0.0);
    check("its step (nco_step of 7.5 Hz)", static_cast<double>(st), static_cast<double>(nco_step(7.5, kFs)), 0.0);
    check("its phase at output frame 0, cycles", static_cast<double>(p0) / kTwoTo64, 0.75 / (2.0 * kPi), 1e-15);
    const bool am_ok = gen_commands_mod_reference(q, 2, 0, &p0, &st);
    check("the AM part's reference is there (1)", am_ok ? 1.0 : 0.0, 1.0, 0.0);
    check("its phase at output frame 0, cycles", static_cast<double>(p0) / kTwoTo64, 1.0 - 1.0 / (2.0 * kPi), 1e-15);
    check("row 3 has none (0)", gen_commands_mod_reference(q, 3, 1, &p0, &st) ? 1.0 : 0.0, 0.0, 0.0);
    gen_commands_free(q);
    delete q;
    free_gen(g);
}

// 12 ------------------------------------------------------------------------------------------------------------------
static void fm_harmonics() {
    std::printf("12. FM of a sawtooth played from its harmonics: no alias\n");
    Generator* g = new_gen();
    const double f = 2000.0, fm = 50.0, dev = 200.0;
    const int n = gen_add_wave(g, 1, WAVE_SAWTOOTH, f, kA, 0.5, 0.0, 0, UINT64_MAX, 480);
    g->src[n].slot = 4;
    gf_wave_harmonic(nullptr, &g->src[n]);
    ModSet s = angle_set(ANGLE_FM, MOD_SINE, dev, fm, 0.0, band_of(f));
    gen_mod_set(g, 4, &s, 0);
    const std::vector<double> amp = lines(render(g, 3 * kN));
    double alias = 0.0;
    for (uint32_t bin = 1; bin < amp.size(); ++bin)
        if (bin % 50 != 0) alias = std::max(alias, amp[bin]);
    check_at_most("largest bin off the 50 Hz grid / A (an alias)", alias / kA, 1e-7);
    free_gen(g);
}

// Edges on frames (framework_plan.md, Section 126.6): a carrier at 8 f_m, in cosine phase so that it peaks at the
// frames where the square's edges fall, amplitude-modulated by its own square at f_m = fs / N, the band-limiting kernel
// in use, where N times the oscillator's step falls short of 2^64 by at most 1024, so that the first periods' rising
// edges lie a few phase units after their frames. Such an edge was put on its frame, the square a whole step off there;
// every period must now repeat the last one's samples. (A row of DC is not modulated, so a carrier is needed.)
static void edges_on_frames() {
    std::printf("13. AM by a square whose edges fall on frames: every period the same\n");
    int found = 0;
    for (int N = 500; N < 4000 && found < 3; ++N) {
        const double fm = static_cast<double>(kFs) / N;
        const uint64_t step = nco_step(fm, kFs), r = uint64_t(0) - static_cast<uint64_t>(N) * step;
        if (r == 0 || r > 1024) continue;  // N steps short of 2^64 by 1 to 1024
        ++found;
        Generator* g = new_gen();
        const int n = gen_add_tone(g, 1, 8.0 * fm, kA, 0.5 * kPi, 0, UINT64_MAX, 0);
        g->src[n].slot = 0;
        ModSet s = am_set(AM_ON, MOD_SQUARE, 0.5, fm, 0.0, band_of(8.0 * fm));
        gen_mod_set(g, 0, &s, 0);
        const int periods = 40;
        const std::vector<float> y = render(g, static_cast<uint64_t>(periods + 1) * N);
        free_gen(g);
        double worst = 0.0, hi = 0.0;
        // from the second period on: the first holds the modulation's fade-in (480 frames, new_gen); the edges that
        // fell wrong lay in the first periods after it, at frame N and on
        for (int i = N; i < periods * N; ++i) {
            worst = std::max(worst, std::fabs(static_cast<double>(y[i]) - y[i + N]));
            hi = std::max(hi, std::fabs(static_cast<double>(y[i])));
        }
        // kA (1 + 0.5 s), s from -1 to 1: the carrier's peaks reach 1.5 kA where s = 1
        check("  the output reaches 1.5 times the carrier's amplitude, the square's upper level (1 = yes)",
              hi > 1.49 * kA ? 1 : 0, 1, 0);
        char name[128];
        std::snprintf(name, sizeof(name), "N = %d (%.4f Hz, %llu phase units short): largest change from one period to "
                      "the next (FS)", N, fm, static_cast<unsigned long long>(r));
        check(name, worst, 0.0, 1e-6);
    }
    check("frequencies found with edges a few phase units after their frames", found, 3, 0);
}

// 14 ------------------------------------------------------------------------------------------------------------------
// A 50 % square of 1000 Hz played from its harmonics (C_k = 4 A / (pi k) for odd k), amplitude-modulated in row 4.
static Generator* am_wave(int* n) {
    Generator* g = new_gen();
    *n = gen_add_wave(g, 1, WAVE_SQUARE, 1000.0, kA, 0.5, 0.0, 0, UINT64_MAX, 480);
    g->src[*n].slot = 4;
    gf_wave_harmonic(nullptr, &g->src[*n]);
    return g;
}

// the largest bin off the grid of `grid` Hz, over A: where a product line folded about fs/2 = 32768 Hz would fall
static double off_grid(const std::vector<double>& amp, uint32_t grid) {
    double worst = 0.0;
    for (uint32_t bin = 1; bin < amp.size(); ++bin)
        if (bin % grid != 0) worst = std::max(worst, amp[bin]);
    return worst / kA;
}

static void wave_am() {
    std::printf("14. AM of a square played from its harmonics: room for the sidebands, nothing folded\n");
    const double fs = kFs, f = 1000.0, top = 0.45 * fs, half = 0.225 * fs;
    // the top lines (gen_mod.h)
    {
        int n;
        Generator* g = am_wave(&n);
        ModSet s = am_set(AM_ON, MOD_SINE, 1.0, 7100.0, 0.0, band_of(f));
        gen_mod_set(g, 4, &s, 0);
        check("B_m of the own sine of 7100 Hz, Hz", gen_mod_am_top_hz(g, 4), 7100.0, 0.0);
        s = am_set(AM_ON, MOD_SQUARE, 1.0, 1100.0, 0.0, half);
        gen_mod_set(g, 5, &s, 0);
        check("B_m of the own square of 1100 Hz in a band of 0.225 fs (13 harmonics, the series), Hz",
              gen_mod_am_top_hz(g, 5), 13 * 1100.0, 1e-9);
        s = am_set(AM_ON, MOD_SQUARE, 1.0, 300.0, 0.0, half);
        gen_mod_set(g, 6, &s, 0);
        check("B_m of the own square of 300 Hz in a band of 0.225 fs (49 harmonics, the kernel), Hz",
              gen_mod_am_top_hz(g, 6), half, 1e-9);
        check("a row without amplitude part: B_m 0", gen_mod_am_top_hz(g, 7), 0.0, 0.0);
        free_gen(g);
        const double a[8] = {0.5, 0.0, 0.0, 3000.0, 0.0, 0.0, 0.0, 0.0};
        int64_t ia[4] = {AM_ON + 16 * MOD_ROW + 65536 * 5, 0, 0, 0};
        ModSet r;
        const char* why = gen_mod_parse(4, a, ia, fs, &r);
        check("AM by another row: its stated band of 3000 Hz is kept, Hz", why == nullptr ? r.am.band : -1.0, 3000.0,
              0.0);
        ia[0] = 0;
        ia[1] = ANGLE_PM + 16 * MOD_ROW + 65536 * 5;
        const double b[8] = {0.0, 0.0, 0.0, 0.0, 0.5, 0.0, 0.0, 3000.0};
        why = gen_mod_parse(4, b, ia, fs, &r);
        check("PM by another row: the band is not kept, Hz", why == nullptr ? r.angle.band : -1.0, 0.0, 0.0);
    }
    // the row's own sine: every line known
    {
        const double fm = 7100.0, m = 1.0;
        int n;
        Generator* g = am_wave(&n);
        ModSet s = am_set(AM_ON, MOD_SINE, m, fm, 0.0, band_of(f));
        gen_mod_set(g, 4, &s, 0);
        const std::vector<double> amp = lines(render(g, 3 * kN));
        free_gen(g);
        // harmonic k is kept while k f + f_m <= 0.45 fs, faded by the raised cosine from 0.40 fs to 0.45 fs counted at
        // k f + f_m (generator.cpp, harmonic_value); its sidebands at k f +- f_m (|k f - f_m| below 0 Hz) take m / 2
        std::map<uint32_t, double> expect;
        int kept = 0;
        for (uint32_t k = 1; k * f <= 0.5 * fs; k += 2) {
            const double at = k == 1 ? k * f : k * f + fm;
            double w = at > top ? 0.0 : at > 0.40 * fs ? 0.5 + 0.5 * std::cos(kPi * (at - 0.40 * fs) / (0.05 * fs)) : 1.0;
            const double c = 4.0 * kA / (kPi * k) * w;
            if (c == 0.0) continue;
            kept = static_cast<int>(k);
            expect[static_cast<uint32_t>(k * f)] = c;
            expect[static_cast<uint32_t>(k * f + fm)] = c * m / 2.0;
            expect[static_cast<uint32_t>(std::fabs(k * f - fm))] = c * m / 2.0;
        }
        check("the highest harmonic kept: k f + f_m below 0.45 fs (21)", kept, 21, 0);
        compare_lines("AM by the own sine of 7100 Hz", amp, expect, kA);
        double gone = 0.0;
        for (uint32_t k = 23; k <= 29; k += 2) gone = std::max(gone, amp[k * 1000]);
        check_at_most("harmonics 23 to 29, beyond 0.45 fs - f_m: largest / A", gone / kA, 1e-7);
    }
    // the row's own square, by the series (1100 Hz, 13 harmonics) and by the kernel (300 Hz), in half the band
    for (const double fm : {1100.0, 300.0}) {
        int n;
        Generator* g = am_wave(&n);
        ModSet s = am_set(AM_ON, MOD_SQUARE, 1.0, fm, 0.0, half);
        gen_mod_set(g, 4, &s, 0);
        const std::vector<double> amp = lines(render(g, 3 * kN));
        free_gen(g);
        char name[160];
        std::snprintf(name, sizeof(name), "AM by the own square of %g Hz in 0.225 fs: largest bin off the 100 Hz grid / A"
                      " (a line folded)", fm);
        check_at_most(name, off_grid(amp, 100), 1e-7);
        std::snprintf(name, sizeof(name), "  and harmonic 17, beyond 0.45 fs - B_m: its bin / A");
        if (fm == 1100.0) check_at_most(name, amp[17000] / kA, 1e-7);
    }
    // another row, a tone of 5000 Hz at A, with the band 5000 Hz stated, and without one: harmonic 25 at 25 kHz, below
    // 0.40 fs and so not faded, lies beyond 0.45 fs - 5000 Hz; the 29th's upper sideband, 34 kHz, folds to 31 536 Hz
    for (const double band : {5000.0, 0.0}) {
        int n;
        Generator* g = am_wave(&n);
        tone(g, 5, 5000.0, kA);
        ModSet s = {};
        s.am.kind = AM_ON;
        s.am.from = MOD_ROW;
        s.am.src = 5;
        s.am.depth = 1.0;
        s.am.band = band;
        gen_mod_set(g, 4, &s, 0);
        const std::vector<double> amp = lines(render(g, 3 * kN));
        free_gen(g);
        if (band > 0.0) {
            check_at_most("AM by another row, band 5000 Hz stated: largest bin off the 1000 Hz grid / A (a line folded)",
                          off_grid(amp, 1000), 1e-7);
            check_at_most("  and harmonic 25, beyond 0.45 fs - 5000 Hz: its bin / A", amp[25000] / kA, 1e-7);
        } else {
            check("AM by another row, no band stated: harmonic 25 as without modulation, / A", amp[25000] / kA,
                  4.0 / (kPi * 25), 1e-6);
        }
    }
}

int main() {
    am_sine();
    angle_sine();
    am_shapes();
    fm_shapes();
    am_noise();
    continuity();
    integrator();
    order_and_loops();
    wave_pm();
    input_am();
    references();
    fm_harmonics();
    edges_on_frames();
    wave_am();
    std::printf("%s: %d failure(s)\n", g_failures == 0 ? "PASS" : "FAIL", g_failures);
    return g_failures == 0 ? 0 : 1;
}
