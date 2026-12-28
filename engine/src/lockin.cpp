#include "lockin.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <vector>

#include "nco.h"

static const double kPi = 3.14159265358979323846;  // pi to 21 digits, rounded to the nearest double
static const uint64_t kQuarter = uint64_t{1} << 62;  // a quarter cycle of a 64-bit phase
// (a 64-bit phase counts 2^64 per cycle, nco.h, so 2^62 is a quarter cycle, pi / 2)

// Settling time x = t / tau of n cascaded identical first-order RC sections to reach target fraction p (0.99) of a
// unit step. The step response is the Erlang(n, 1) CDF: F_n(x) = 1 - exp(-x) * sum_{q=0}^{n-1} x^q / q!, with exact
// derivative F_n'(x) = exp(-x) * x^{n-1} / (n-1)!. Solved once at startup by Newton-Raphson (for n = 1, exact -ln(1-p))
// so there is zero runtime cost in the audio path. Open-source equivalent: SciPy `scipy.stats.gamma.ppf(0.99, n)`
// (https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.gamma.html).
// Why the Erlang CDF: the impulse response of n sections of time constant tau is the n-fold convolution of
// exp(-t / tau) / tau, which is the gamma density t^(n-1) exp(-t / tau) / ((n-1)! tau^n); its integral, the step
// response, is the regularized incomplete gamma function P(n, x) = 1 - exp(-x) e_{n-1}(x) with
// e_{n-1}(x) = sum_{q=0}^{n-1} x^q / q! (NIST DLMF, Version 1.2.9, Eqs. 8.4.9 and 8.4.11, https://dlmf.nist.gov/8.4,
// with n + 1 there being n here). The results, 4.605, 6.638, 8.406 and 10.045 time constants, are the 99 % settling
// times that lock-in makers tabulate as 4.6, 6.6, 8.4 and 10.0 TC (Zurich Instruments, MFIA User Manual, "Signal
// Processing Basics", Table 3) and round up to 5T, 7T, 9T and 10T (SR830 manual, p. 3-21; lockin.h).
// The Newton iteration: f(x) = exp(-x) e_{n-1}(x) - (1 - p) decreases, with f'(x) = -exp(-x) x^(n-1) / (n-1)!, and is
// convex for x > n - 1, where the gamma density falls. From a start x0 > n - 1 below the root, Newton's steps
// therefore rise monotonically to the root without overshoot (the tangent of a convex function lies below it), and
// from a start above the root the first step lands below it and the same holds. The start -ln(1 - p) + 1.8 (n - 1)
// is the one-section quantile plus 1.8 time constants per further section, the mean slope of the exact quantiles
// ((10.045 - 4.605) / 3 = 1.81), so the start lies within 0.25 of the root for n <= 4. The cap of 32 iterations and
// the relative tolerance 1e-14 (about 45 units of the double's roundoff 2^-53) are design choices; quadratic
// convergence reaches the tolerance in a few steps (plan Section 167.2 found the result within 2e-15 of SciPy's).
static double erlang_step_quantile(uint32_t n, double p) {
    if (n == 0) return 0.0;
    const double tail = 1.0 - p;
    if (n == 1) return -std::log(tail);
    double x = -std::log(tail) + 1.8 * static_cast<double>(n - 1);  // strictly in the monotone right tail
    for (int iter = 0; iter < 32; ++iter) {
        double term = 1.0, sum = 1.0;
        for (uint32_t q = 1; q < n; ++q) {
            term *= x / static_cast<double>(q);
            sum += term;
        }
        const double ex = std::exp(-x);
        const double f = ex * sum - tail;   // want f(x) = 0
        const double df = -ex * term;       // d/dx [exp(-x) sum_{q=0}^{n-1} x^q/q!] = -exp(-x) x^{n-1}/(n-1)!
        if (!(std::fabs(df) > 0.0)) break;
        const double step = f / df;
        x -= step;
        if (std::fabs(step) <= 1e-14 * x) break;
    }
    return x;
}

static const double kSettle99[5] = {
    0.0,
    erlang_step_quantile(1, 0.99),  // ~= 4.605170186
    erlang_step_quantile(2, 0.99),  // ~= 6.638352068
    erlang_step_quantile(3, 0.99),  // ~= 8.405946915
    erlang_step_quantile(4, 0.99),  // ~= 10.04511751
};

void lockin_filter_figures(uint32_t poles, double tau, double sync_seconds, double* enbw, double* settle) {
    // The mean's figures: the mean over T has the impulse response 1 / T on [0, T), so by Parseval
    // int_{-inf}^{inf} |H(f)|^2 df = int h(t)^2 dt = T / T^2 = 1 / T, and the one-sided integral is half of it,
    // 1 / (2T) (plan Table 37). Its step response is a ramp that reaches 1 at T exactly.
    if (poles == 0) {  // a mean over T seconds: |H|^2 = sinc^2(f T), integral 1 / (2T); settles in T
        if (enbw) *enbw = 1.0 / (2.0 * sync_seconds);
        if (settle) *settle = sync_seconds;
        return;
    }
    // For n cascaded first-order analog sections, |H(f)|^2 = [1 + (2 pi f tau)^2]^(-n). Substituting u = 2 pi f tau in
    // ENBW = int_0^inf |H(f)|^2 df gives Gamma(n - 1/2) / [4 sqrt(pi) Gamma(n) tau] = [(2n - 3)!! / (2^(n+1) (n-1)!)] / tau,
    // which satisfies the recurrence g[1] = 1/4, g[n] = g[n-1] * (2n - 3) / (2n - 2): exact binary rationals folded at
    // compile time (1/4, 1/8, 3/32, 5/64).
    // The integral step by step: with t = u^2, int_0^inf (1 + u^2)^-n du = (1/2) int_0^inf t^(-1/2) (1 + t)^-n dt
    // = (1/2) B(1/2, n - 1/2) by DLMF Eq. 5.12.3, int_0^inf t^(a-1) / (1 + t)^(a+b) dt = B(a, b) (NIST DLMF,
    // Version 1.2.9, https://dlmf.nist.gov/5.12), with a = 1/2, b = n - 1/2, and B(a, b) = Gamma(a) Gamma(b) /
    // Gamma(a + b) (Eq. 5.12.1) gives sqrt(pi) Gamma(n - 1/2) / (2 Gamma(n)); dividing by 2 pi tau (df = du / (2 pi
    // tau)) gives the formula above. The same four values are the ENBW column of the SR830 manual's table, 1/(4T),
    // 1/(8T), 3/(32T), 5/(64T) (Revision 2.5, p. 3-21), and Zurich Instruments' NEPBW of 0.2500, 0.1250, 0.0937 and
    // 0.0781 / TC (MFIA User Manual, "Signal Processing Basics", Table 2; lockin.h gives both sources).
    static constexpr double g[5] = {0.0, 1.0 / 4.0, 1.0 / 8.0, 3.0 / 32.0, 5.0 / 64.0};
    if (enbw) *enbw = g[poles] / tau;
    if (settle) *settle = kSettle99[poles] * tau;
}

// ---- the figures of a chain: a mean over L frames, sections, K means over D frames (interfaces.md, Section 16.7) ----

// The step response of n first-order sections of tau at t seconds after the step (the gamma distribution's CDF).
// P(n, t / tau) = 1 - exp(-x) sum_{q=0}^{n-1} x^q / q!, x = t / tau (DLMF Eqs. 8.4.9 and 8.4.11; erlang_step_quantile).
static double sections_step(uint32_t n, double tau, double t) {
    if (t <= 0.0) return 0.0;
    const double x = t / tau;
    double term = 1.0, sum = 1.0;
    for (uint32_t q = 1; q < n; ++q) {
        term *= x / q;
        sum += term;
    }
    return 1.0 - std::exp(-x) * sum;
}

// The filter's step response at t: a mean over T seconds (T > 0) followed by n sections (n = 0 or 1), or n sections.
static double filter_step(double T, uint32_t n, double tau, double t) {
    if (t <= 0.0) return 0.0;
    if (T <= 0.0) return sections_step(n, tau, t);
    if (n == 0) return t >= T ? 1.0 : t / T;
    // the mean, then one section: (1/T) times the integral over u from 0 to min(t, T) of 1 - exp(-(t - u)/tau)
    const double a = t < T ? t : T;
    return (a - tau * (std::exp(-(t - a) / tau) - std::exp(-t / tau))) / T;
}

// The chain's step response at t: the filter's, through K means over D frames (frame weights 1 for K = 1, a triangle
// of 2D - 1 frames for K = 2).
static double chain_step(double fs, double T, uint32_t n, double tau, uint32_t D, uint32_t K, double t) {
    if (D <= 1 || K == 0) return filter_step(T, n, tau, t);
    double acc = 0.0;
    if (K == 1) {
        for (uint32_t l = 0; l < D; ++l) acc += filter_step(T, n, tau, t - l / fs);
        return acc / D;
    }
    for (uint32_t l = 0; l + 1 < 2 * D; ++l) {
        const double w = l < D ? l + 1.0 : 2.0 * D - 1.0 - l;
        acc += w * filter_step(T, n, tau, t - l / fs);
    }
    return acc / (static_cast<double>(D) * D);
}

// The integral over 0 to fs/2 of |H|^2 on the frame rate: a mean over L frames (L > 1), n sections, K means over D
// frames (D > 1). Composite Simpson's rule between the zeros of the fastest factor, and on a geometric grid around the
// sections' corner below them, so that a narrow filter is resolved too.
// The factors, with w = 2 pi f / fs: a section y += a (u - y) has H = a / (1 - b e^{-i w}), b = 1 - a, and
// |1 - b e^{-i w}|^2 = 1 - 2 b cos w + b^2 = (1 - b)^2 + 4 b sin^2(w / 2), so |H|^2 = a^2 / (a^2 + 4 b sin^2(w / 2));
// a mean over L frames has |H| = |sin(w L / 2) / (L sin(w / 2))| (the Dirichlet kernel), and K means over D frames
// the same with D, to the power K. Composite Simpson's rule is NIST DLMF Eq. 3.5.7 (Version 1.2.9,
// https://dlmf.nist.gov/3.5), with the error -((b - a) / 180) h^4 f''''(xi) of Eq. 3.5.8: between two zeros of the
// fastest factor the integrand is one smooth lobe, so 16 panels (an even number, as the rule needs) per lobe make the
// error small; 16 is a design choice. Below the first zero, where the sections' corner f_c = 1 / (2 pi tau) may lie
// far lower, the grid starts at f_c / 16 (four octaves below the corner, where the sections' |H|^2 is
// (1 + 1/256)^-n, within n / 256 of 1) and doubles, so that a narrow filter is resolved with the same 16 panels per
// octave; both values are design choices.
static double band_power(double fs, uint64_t L, uint32_t n, double tau, uint32_t D, uint32_t K) {
    const double a = n ? -std::expm1(-1.0 / (fs * tau)) : 0.0, b = 1.0 - a;
    const bool rect = L > 1, means = D > 1 && K > 0;
    auto power = [&](double f) {
        const double w = 2.0 * kPi * f / fs, s = std::sin(0.5 * w);
        double v = 1.0;
        // |1 - b exp(-i w)|^2 = (1-b)^2 + 4 b sin^2(w/2), avoiding cancellation near DC.
        if (n) v *= std::pow(a * a / (a * a + 4.0 * b * s * s), static_cast<double>(n));
        if (rect && s != 0.0) {
            const double r = std::sin(0.5 * w * static_cast<double>(L)) / (static_cast<double>(L) * s);
            v *= r * r;
        }
        if (means && s != 0.0) {
            const double c = std::sin(0.5 * w * D) / (D * s);
            v *= std::pow(c * c, static_cast<double>(K));
        }
        return v;
    };
    const double half = 0.5 * fs;
    double step = half;
    if (means) step = std::fmin(step, fs / D);
    if (rect) step = std::fmin(step, fs / static_cast<double>(L));
    double total = 0.0, lo = 0.0;
    auto simpson = [&](double x0, double x1) {
        const int m = 16;  // panels, even
        const double h = (x1 - x0) / m;
        double acc = power(x0) + power(x1);
        for (int q = 1; q < m; ++q) acc += (q % 2 ? 4.0 : 2.0) * power(x0 + q * h);
        return acc * h / 3.0;
    };
    if (n) {  // around the corner, below the first zero
        double f = 1.0 / (2.0 * kPi * tau) / 16.0;
        while (f < step && f < half) {
            total += simpson(lo, f);
            lo = f;
            f *= 2.0;
        }
    }
    // From lo on, the intervals end at the multiples of step (the zeros of the fastest mean) and at fs/2. The 1e-12
    // added before the ceiling makes a lo that sits on a multiple of step, up to rounding, start at the next one
    // instead of producing an empty interval first (an empty one would add nothing anyway: hi > lo is tested).
    for (double k = std::ceil(lo / step + 1e-12); lo < half; k += 1.0) {
        const double hi = std::fmin(k * step, half);
        if (hi > lo) total += simpson(lo, hi);
        lo = hi;
    }
    return total;
}

// The autocorrelation of K means over D frames at lags 0 .. K (D - 1), each mean with a gain of 1: the K means' frame
// weights convolved with themselves, 2K boxes of D frames, read from the centre on.
static std::vector<double> means_autocorrelation(uint32_t D, uint32_t K) {
    std::vector<double> w(1, 1.0);
    for (uint32_t q = 0; q < 2 * K; ++q) {
        std::vector<double> next(w.size() + D - 1, 0.0);
        double run = 0.0;  // the sum of the last D values of w
        for (size_t i = 0; i < next.size(); ++i) {
            if (i < w.size()) run += w[i];
            if (i >= D && i - D < w.size()) run -= w[i - D];
            next[i] = run;
        }
        w.swap(next);
    }
    const size_t centre = static_cast<size_t>(K) * (D - 1);
    const double norm = std::pow(static_cast<double>(D), 2.0 * K);
    std::vector<double> r(centre + 1);
    for (size_t m = 0; m <= centre; ++m) r[m] = w[centre + m] / norm;
    return r;
}

void lockin_chain_figures(double fs, uint64_t L, uint32_t poles, double tau, uint32_t D, uint32_t K, double* enbw,
                          double* settle) {
    const bool rect = L > 1, means = D > 1 && K > 0;
    const double T = rect ? static_cast<double>(L) / fs : 0.0;
    double e = 0.0, st = 0.0;  // the filter's own
    if (rect && poles == 0) lockin_filter_figures(0, 0.0, T, &e, &st);
    else lockin_filter_figures(poles ? poles : 1, tau, 0.0, &e, &st);
    if (rect && poles == 0) {
        // the mean alone, then the means: the noise bandwidth (fs/2) sum h^2, from the autocorrelations of the two
        // parts, a triangle (L - |m|) / L^2 and the means'; the step response ends at T + K (D - 1) / fs
        // Why (fs/2) sum h^2: by Parseval's theorem for a sequence h[k] sampled at fs, sum_k h[k]^2 =
        // (1 / fs) int_{-fs/2}^{fs/2} |H|^2 df = (2 / fs) int_0^{fs/2} |H|^2 df. And for a cascade h = a * b,
        // sum_k h[k]^2 = sum_m r_a[m] r_b[m] with r[m] = sum_k x[k] x[k + m] each part's autocorrelation; the mean of
        // L frames, weights 1 / L, has r[m] = (L - |m|) / L^2.
        if (means) {
            const std::vector<double> r = means_autocorrelation(D, K);
            const double Ld = static_cast<double>(L);
            double sum = r[0] / Ld;
            for (size_t m = 1; m < r.size() && m < L; ++m) sum += 2.0 * (Ld - m) / (Ld * Ld) * r[m];
            e = 0.5 * fs * sum;
            st = T + K * (D - 1.0) / fs;
        }
    } else if (rect && !means && poles == 1) {
        // a mean over L frames, then one section: the section's noise bandwidth times the sum over m of the mean's
        // autocorrelation (L - |m|) / L^2 times the section's, normalized, b^|m| with b = 1 - alpha
        // (the section's impulse response a b^k has r[m] = a^2 b^|m| / (1 - b^2), so r[m] / r[0] = b^|m|; the chain's
        // sum h^2 over the section's own is then sum_m r_mean[m] b^|m|, the factor applied to the section's ENBW)
        const double b = std::exp(-1.0 / (fs * tau)), Ld = static_cast<double>(L);
        double sum = 1.0 / Ld, bm = 1.0;
        for (uint64_t m = 1; m < L; ++m) {
            bm *= b;
            sum += 2.0 * (Ld - m) / (Ld * Ld) * bm;
        }
        e *= sum;
    } else if (rect || means) {
        e *= band_power(fs, L, poles, tau, D, K) / band_power(fs, L, poles, tau, 1, 0);
    }
    if ((rect && poles > 0) || (means && !(rect && poles == 0))) {
        // the time at which the chain's step response reaches 99 %, by bisection; the filter's own settling time plus
        // the length of the mean and of the means bounds it from above
        // (a mean over a window W of a rising step response reaches at time t at least the value the response had at
        // t - W, so each stage delays the 99 % point by at most its own length; the 2 frames are a margin, a design
        // choice). The step response rises monotonically, so bisection keeps the 99 % point between lo and hi. It
        // stops at a hundredth of a frame, a design choice far finer than the frame grid the result is used on; the
        // cap of 80 halvings is a guard: even hi = 1.1e5 s (more than 10.05 x kMaxTau) at a sample rate of 768 kHz
        // needs log2(1.1e5 x 768000 / 0.01) = 43 of them.
        double lo = 0.0, hi = T + (poles ? kSettle99[poles] * tau : 0.0) + (means ? K * (D - 1.0) / fs : 0.0) + 2.0 / fs;
        for (int it = 0; it < 80 && hi - lo > 0.01 / fs; ++it) {  // to a hundredth of a frame
            const double mid = 0.5 * (lo + hi);
            if (chain_step(fs, T, poles, tau, means ? D : 1, K, mid) >= 0.99) hi = mid;
            else lo = mid;
        }
        st = hi;
    }
    if (enbw) *enbw = e;
    if (settle) *settle = st;
}

void lockin_init(LockinBank* k, double fs, uint32_t channels) {
    std::memset(k, 0, sizeof(*k));
    k->fs = fs;
    k->channels = channels;
    k->D = 1;
    k->K = 2;
    k->requested_rate = fs;
    k->tap.demod = -1;  // no zoom tap (zoom.h)
}

// A demodulator's noise bandwidth and settling time with the bank's means (they depend on D and K).
static void demod_figures(const LockinBank* k, Demodulator* d) {
    double e = 0.0, st = 0.0;
    if (d->cfg.poles == 0) lockin_chain_figures(k->fs, d->L, 0, 0.0, k->D, k->K, &e, &st);
    else lockin_chain_figures(k->fs, 1, d->cfg.poles, d->cfg.tau, k->D, k->K, &e, &st);
    d->enbw = e;
    d->settle_s = st;
    d->settle_frames = st * k->fs;
    // the overload flag's hold after the last clipped sample (the user's choice): 7 time constants of the sections,
    // when 0.09 % (one section) to 8.2 % (four) of that sample's effect is still to come; for the synchronous mean
    // its length and the means', after which the sample has left the output
    // (1 - P(n, 7) = exp(-7) sum_{q<n} 7^q / q! = 9.1e-4, 7.3e-3, 0.030 and 0.082 for n = 1 to 4, sections_step's
    // formula; the user's choice is recorded in interfaces.md, Section 16.3, flags column)
    d->overload_hold = d->cfg.poles > 0 ? 7.0 * d->cfg.tau * k->fs
                                        : static_cast<double>(d->L) + k->K * (k->D - 1.0);
}

static void clear_means(Demodulator* d) {
    d->ms_r = d->ms_i = d->mp_r = d->mp_i = d->mq_r = d->mq_i = 0.0;
}

// Auto phase's sums emptied (its state stays).
static void ap_clear(Demodulator* d) {
    std::memset(d->ap_r, 0, sizeof(d->ap_r));
    std::memset(d->ap_i, 0, sizeof(d->ap_i));
    std::memset(d->ap_n, 0, sizeof(d->ap_n));
    d->ap_head = d->ap_used = 0;
}

// Auto phase's length: kAutophaseTaus time constants, or as many lengths of the synchronous mean, in frames; the sums
// emptied.
static void ap_setup(const LockinBank* k, Demodulator* d) {
    const double unit = d->cfg.poles > 0 ? d->cfg.tau * k->fs : static_cast<double>(d->L);
    d->ap_need = kAutophaseTaus * unit;
    d->ap_block = d->ap_need / kAutophaseBlocks;
    ap_clear(d);
}

// Whether the output at capture index idx has whole means: after a change of D at capture index c, the K blocks of D
// frames it averages, idx - K D + 1 to idx, all lie at or after c (means_whole_at = c + K D - 1). After a reset of
// the demodulator (means_whole_at 0) the means start with its filter, from rest, and its outputs are the chain's
// settling instead.
static bool means_whole(const Demodulator* d, uint64_t idx) {
    return idx >= d->means_whole_at;
}

static void free_demod(Demodulator* d) {
    std::free(d->sbuf);
    std::free(d->hist);
    std::free(d->hblk);
    d->sbuf = nullptr;
    d->hist = nullptr;
    d->hblk = nullptr;
}

// ---- the statistics' blocks (framework_plan.md, Section 103) ------------------------------------------------------
// The history's ring is cut into blocks of kStatsBlock outputs at fixed positions. Each block keeps seven doubles: its
// count n, its shift (its first output's X and Y), the means of X and Y less the shift and their sums of squared
// deviations M, kept by Welford's update on the shifted outputs (Eq. 415). Shifting by one of the block's own outputs
// keeps the update's rounding to about n u however far the mean lies above the spread (T. F. Chan, G. H. Golub and
// R. J. LeVeque, The American Statistician 37(3), 242-247, 1983, Section 3, Eq. 3.5; their Table 1 gives N kappa u
// unshifted). The block that holds hpos keeps only its outputs before hpos, those written since it began to be filled
// again; in a full ring its outputs from hpos on, the oldest in the window, are summed directly when the statistics are
// asked for. lockin_stats merges the blocks by Chan's rule (Eq. 416; Eq. 1.5b of that paper): at most
// ceil(nw / kStatsBlock) merges and kStatsBlock outputs (Eq. 417), where two passes over the history read 2 nw outputs.
// The paper's title is "Algorithms for computing the sample variance: analysis and recommendations",
// https://doi.org/10.1080/00031305.1983.10483115. Its equations as cited here were checked in the paper's version as
// Yale University Department of Computer Science Technical Report 222 (DTIC accession ADA133112): Section 3,
// "Computations with shifted data", Eq. (3.2) kappa~^2 = 1 + (N / S)(xbar - d)^2 for data shifted by d, Eq. (3.4)
// kappa~^2 < 1 + N when d is one of the data, and Eq. (3.5) E[kappa~^2] = 2 when that datum is drawn at random (pp.
// 9-10 of the report); Eq. (1.5b), the merge of two parts' sums of squares (p. 2); and the error bound N kappa u of
// the updating algorithms in the report's Table 2.1 (p. 4), the table called Table 1 above. Welford's update is
// B. P. Welford, "Note on a method for calculating corrected sums of squares and products", Technometrics 4(3),
// 419-420, 1962, https://doi.org/10.1080/00401706.1962.10490022, in the form of Chan, Golub and LeVeque's
// Eqs. (1.3a) and (1.3b): M_j = M_{j-1} + (x_j - M_{j-1}) / j and S_j = S_{j-1} + (j - 1)(x_j - M_{j-1})^2 / j
// (p. 1 of the report), which blk_add computes as S += dx (x - M_j) with dx = x - M_{j-1}, the same increment.

static uint32_t stats_blocks(uint32_t nw) { return (nw + kStatsBlock - 1) / kStatsBlock; }

static void blk_add(double* b, double x, double y) {  // one output more: Welford on the outputs less the block's first
    if (b[0] == 0.0) {
        b[1] = x;
        b[2] = y;
    }
    b[0] += 1.0;
    const double sx = x - b[1], sy = y - b[2];
    const double dx = sx - b[3], dy = sy - b[4];
    b[3] += dx / b[0];
    b[4] += dy / b[0];
    b[5] += dx * (sx - b[3]);
    b[6] += dy * (sy - b[4]);
}

// Block b into the sums a, both of seven (Chan's rule). a keeps the shift of the first block merged into it, and b's
// mean is taken in that frame, (b's shift - a's shift) + b's shifted mean: two outputs of one window lie close
// together, so their difference is exact or rounds at the spread's scale, never at the mean's, and nothing cancels
// however far the mean lies above the spread.
// Chan's rule written with means (Eq. 1.5b with T / n = mean): n = n_a + n_b, delta = mean_b - mean_a,
// mean = mean_a + delta n_b / n, M = M_a + M_b + delta^2 n_a n_b / n; below f = n_b / n, so delta^2 a[0] f is
// delta^2 n_a n_b / n.
static void blk_merge(double* a, const double* b) {
    if (b[0] == 0.0) return;
    if (a[0] == 0.0) {
        std::memcpy(a, b, 7 * sizeof(double));
        return;
    }
    const double ox = (b[1] - a[1]) + b[3], oy = (b[2] - a[2]) + b[4];  // b's means in a's frame
    const double n = a[0] + b[0], f = b[0] / n;
    const double dx = ox - a[3], dy = oy - a[4];
    a[3] += dx * f;
    a[4] += dy * f;
    a[5] += b[5] + dx * dx * a[0] * f;
    a[6] += b[6] + dy * dy * a[0] * f;
    a[0] = n;
}

// Every block again from the history (after its outputs were turned, or kept in a new window): the blocks wholly
// written from all their outputs, the one holding hpos from its outputs before hpos.
static void stats_rebuild(Demodulator* d) {
    const uint32_t nb = stats_blocks(d->nw), c = d->hpos / kStatsBlock;
    const bool full = d->hcount == d->nw;
    std::memset(d->hblk, 0, 7 * static_cast<size_t>(nb) * sizeof(double));
    for (uint32_t b = 0; b < nb; ++b) {
        if (!full && b > c) break;  // not written since the statistics started
        const uint32_t start = b * kStatsBlock;
        const uint32_t end = b == c ? d->hpos : std::min(start + kStatsBlock, d->nw);
        for (uint32_t q = start; q < end; ++q) blk_add(d->hblk + 7 * b, d->hist[2 * q], d->hist[2 * q + 1]);
    }
}

// No output held: the history and every block empty.
static void stats_clear(Demodulator* d) {
    d->hpos = d->hcount = 0;
    if (d->hblk) std::memset(d->hblk, 0, 7 * static_cast<size_t>(stats_blocks(d->nw)) * sizeof(double));
}

void lockin_free(LockinBank* k) {
    for (uint32_t j = 0; j < kMaxDemods; ++j) free_demod(&k->d[j]);
    std::memset(k, 0, sizeof(*k));
}

// The reference frequency h f_r of a demodulator's settings, as far as it is known (a PLL's is known once it tracks).
static double ref_hz_of(const LockinBank* k, const DemodConfig* c) {
    double f = 0.0;
    if (c->ref == REF_OSCILLATOR) f = c->freq;
    // a 64-bit phase step per frame is step / 2^64 cycles per frame (kTwoTo64 = 2^64, nco.h), times fs frames a second
    else if (c->ref == REF_GENERATOR) f = static_cast<double>(c->gen_step) / kTwoTo64 * k->fs;
    else if (c->ref == REF_PLL && c->pll < kMaxPlls) f = k->pll_on[c->pll] ? pll_frequency(&k->pll[c->pll]) : 0.0;
    if (f <= 0.0 && c->ref == REF_PLL && c->pll < kMaxPlls) f = k->pll[c->pll].cfg.f_start;
    return f * c->harmonic;
}
static double ref_hz(const LockinBank* k, const Demodulator* d) { return ref_hz_of(k, &d->cfg); }

// The length in frames of a synchronous mean over `periods` periods of ref (Hz), as a double, so that a length beyond
// any integer is seen as such (Eq. 529) before it becomes one.
static double sync_frames(uint32_t periods, double fs, double ref) {
    return std::round(static_cast<double>(periods) * fs / ref);
}

double lockin_ref_hz(const LockinBank* k, uint32_t j) {
    if (j >= kMaxDemods || !k->d[j].enabled) return 0.0;
    return ref_hz(k, &k->d[j]);
}

// Using the analog n-section model, |H(r/2)| = [1 + (pi r tau)^2]^(-n/2).
// Setting this magnitude to 0.01 (-40 dB) gives the minimum output rate r used here.
// (plan Section 22, Eq. 30: (1 + (pi r tau)^2)^(n/2) = 100 gives (pi r tau)^2 = 100^(2/n) - 1; lockin.h header.)
static double min_rate(const Demodulator* d) {
    const double n = d->cfg.poles;
    return std::sqrt(std::pow(100.0, 2.0 / n) - 1.0) / (kPi * d->cfg.tau);
}

static uint32_t stats_outputs(const LockinBank* k, double window);

static void choose_D(LockinBank* k) {
    double need = k->requested_rate;
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        const Demodulator* d = &k->d[j];
        if (!d->enabled) continue;
        double r = d->cfg.poles == 0 ? 2.0 * k->fs / static_cast<double>(d->L) : min_rate(d);
        if (r > need) need = r;
    }
    if (need > k->fs) need = k->fs;
    const uint64_t fs = static_cast<uint64_t>(std::llround(k->fs));
    uint32_t best = 1;
    // The divisors of the (whole) sample rate in rising order, so that fs / D is a whole output rate (lockin.h); the
    // last one whose rate still meets the need is the largest D. The 1e-9 Hz slack keeps a rate equal to the need up
    // to the rounding of the division from being refused; it is a design choice far below any rate's step.
    for (uint64_t D = 1; D <= fs; ++D) {
        if (fs % D != 0) continue;
        if (static_cast<double>(fs) / static_cast<double>(D) + 1e-9 < need) break;
        best = static_cast<uint32_t>(D);
    }
    const bool changed = best != k->D;
    k->D = best;
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        Demodulator* d = &k->d[j];
        if (!d->enabled) continue;
        if (changed) {  // the blocks of the means follow D: their sums start again, the filters do not
            clear_means(d);
            d->means_index = k->next_index;
            d->means_whole_at = k->next_index + static_cast<uint64_t>(k->K) * k->D - 1;
        }
        demod_figures(k, d);
    }
    // A statistics window counts outputs, so it depends on the rate: when the rate changes, every demodulator's
    // statistics start again (their history holds outputs at the old rate); otherwise they go on, so that setting or
    // switching off one demodulator leaves the others' statistics alone.
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        Demodulator* d = &k->d[j];
        if (!d->enabled) continue;
        const uint32_t nw = stats_outputs(k, d->cfg.stats_window);
        if (nw != d->nw || !d->hist) {
            std::free(d->hist);
            std::free(d->hblk);
            d->hist = static_cast<double*>(std::calloc(2 * static_cast<size_t>(nw), sizeof(double)));
            d->hblk = static_cast<double*>(std::calloc(7 * static_cast<size_t>(stats_blocks(nw)), sizeof(double)));
            if (!d->hist || !d->hblk) {  // out of memory: no statistics (the push and the snapshot skip them)
                std::free(d->hist);
                std::free(d->hblk);
                d->hist = d->hblk = nullptr;
            }
            d->nw = nw;
            d->hpos = d->hcount = 0;
        } else if (changed) {
            stats_clear(d);
        }
    }
}

static void reset_demod(Demodulator* d, uint64_t index) {
    std::memset(d->zr, 0, sizeof(d->zr));
    std::memset(d->zi, 0, sizeof(d->zi));
    if (d->sbuf) std::memset(d->sbuf, 0, 2 * static_cast<size_t>(d->L) * sizeof(double));
    d->spos = d->sfilled = 0;
    d->sr = d->si = 0.0;
    clear_means(d);
    d->means_whole_at = 0;  // the means start from rest with the filter: its outputs are the chain's settling
    d->reset_index = index;
    stats_clear(d);
    d->overload = false;
    d->overload_last = 0;
    nco_rotator_reset(&d->nco);
    ap_clear(d);  // a wait for Auto phase is cancelled: its outputs belonged to the filter that started again
    d->ap_state = LOCKIN_AP_NONE;
}

// An angle in radians as a 64-bit phase: its fraction of a cycle in [0, 1) times 2^64 (kTwoTo64, nco.h).
// For a negative angle smaller in size than about 1e-16 cycle, cycles - floor(cycles) rounds to exactly 1.0, and
// 1.0 x 2^64 does not fit a uint64_t, which would make the cast undefined ([conv.fpint] paragraph 1 of the C++20 draft
// N4861); a NaN or infinite angle would reach the cast as NaN. Such an angle comes out as phase 0: the fraction is
// taken as 0 unless it lies in [0, 1), the test written so that a NaN fails it.
static uint64_t phase_of_rad(double rad) {
    double cycles = rad / (2.0 * kPi);
    cycles -= std::floor(cycles);
    if (!(cycles >= 0.0 && cycles < 1.0)) cycles = 0.0;
    return static_cast<uint64_t>(cycles * kTwoTo64);
}

const char* lockin_demod_problem(const LockinBank* k, uint32_t j, const DemodConfig* c) {
    if (j >= kMaxDemods) return "no such demodulator";
    if (c->a >= k->channels) return "channel A not in the input";
    if (c->input == LI_DIFFERENCE && c->b >= k->channels) return "channel B not in the input";
    if (c->input == LI_DIFFERENCE && c->b == c->a) return "channels A and B are the same";
    if (c->harmonic == 0) return "harmonic must be 1 or more";
    if (c->poles > 4) return "filter poles must be 0 to 4";
    if (c->poles > 0 && !(c->tau > 0.0)) return "time constant must be above 0";
    if (c->poles > 0 && !(c->tau <= kMaxTau)) return "time constant at most 10000 s";  // a reply holds 63 characters
    if (c->poles == 0) {  // the synchronous mean's length, at the reference frequency as far as it is known
        const double f = ref_hz_of(k, c);
        if (f > 0.0 && !(sync_frames(c->sync_periods > 0 ? c->sync_periods : 1, k->fs, f) <=
                         static_cast<double>(kMaxSyncFrames)))
            return "mean longer than 2^26 frames";  // a synchronous mean; a reply holds 63 characters
    }
    if (c->ref > REF_PLL) return "reference kind out of range";
    if (c->ref == REF_PLL && c->pll >= kMaxPlls) return "no such PLL for the reference";
    if (c->ref == REF_OSCILLATOR && !(c->freq > 0.0)) return "oscillator Hz must be above 0";
    if (c->ref == REF_OSCILLATOR && !(c->freq * c->harmonic < 0.5 * k->fs))
        return "oscillator harmonic must be below Nyquist";
    if (c->ratio_to >= 0 && static_cast<uint32_t>(c->ratio_to) == j) return "ratio to itself not allowed";
    if (c->ratio_to >= 0 && static_cast<uint32_t>(c->ratio_to) >= kMaxDemods) return "no such demodulator for ratio";
    return nullptr;
}

const char* lockin_pll_problem(const LockinBank* k, uint32_t p, const PllConfig* c) {
    if (p >= kMaxPlls) return "no such PLL";
    if (c->channel >= k->channels) return "PLL channel not in the input";
    if (!(c->bandwidth > 0.0)) return "loop bandwidth must be above 0";
    // A start frequency (0: from the zero crossings) must lie below fs / 2: the oscillator's step delta0 * 2^64
    // (pll.cpp) is then below 2^63 and fits its conversion, and a tone at or above fs / 2 is not one the input holds.
    if (!(c->f_start >= 0.0 && c->f_start < 0.5 * k->fs)) return "start frequency must be below half the sample rate";
    return nullptr;
}

bool lockin_set_demod(LockinBank* k, uint32_t j, const DemodConfig* c, double* enbw, double* settle) {
    if (lockin_demod_problem(k, j, c)) return false;
    Demodulator* d = &k->d[j];
    free_demod(d);
    std::memset(d, 0, sizeof(*d));
    d->cfg = *c;
    d->enabled = true;
    d->osc_step = c->ref == REF_OSCILLATOR ? nco_step(c->freq, k->fs) : 0;
    // theta = h P - offset_phase = h P - (quarter cycle for a sine reference) + phi_0, so that phi_0 is subtracted from
    // the result's phase.
    d->offset_phase = (c->ref == REF_PLL ? 0 : kQuarter) - phase_of_rad(c->phase_offset);
    d->ref_hz = ref_hz(k, d);
    if (c->poles == 0) {
        if (!(d->ref_hz > 0.0) || c->sync_periods == 0) return d->enabled = false;
        const double L = sync_frames(c->sync_periods, k->fs, d->ref_hz);
        if (!(L <= static_cast<double>(kMaxSyncFrames))) return d->enabled = false;  // lockin_demod_problem says why
        // at least 2 frames, a design choice: a mean of one frame would filter nothing
        d->L = L < 2.0 ? 2 : static_cast<uint64_t>(L);
        d->sbuf = static_cast<double*>(std::calloc(2 * static_cast<size_t>(d->L), sizeof(double)));
        if (!d->sbuf) return d->enabled = false;
    } else {
        // alpha = 1 - exp(-1 / (fs tau)) (lockin.h), computed as -expm1(-x): for long time constants x is tiny
        // (x = 2.1e-9 for tau = 1e4 s at 48 kHz), and 1 - exp(-x) would cancel to about 7 correct digits, while
        // expm1 returns e^x - 1 to full precision for small x.
        d->alpha = -std::expm1(-1.0 / (k->fs * c->tau));
    }
    choose_D(k);  // also the figures of every demodulator, this one's with the bank's means
    reset_demod(d, k->next_index);
    ap_setup(k, d);
    if (enbw) *enbw = d->enbw;
    if (settle) *settle = d->settle_s;
    return true;
}

const char* lockin_retune(LockinBank* k, uint32_t j, double freq, uint64_t index, bool* restarted) {
    if (restarted) *restarted = false;
    if (j >= kMaxDemods) return "no such demodulator";
    Demodulator* d = &k->d[j];
    if (!d->enabled) return "demodulator is off";
    if (d->cfg.ref != REF_OSCILLATOR) return "reference is not an oscillator";
    if (!(freq > 0.0)) return "oscillator Hz must be above 0";
    if (!(freq * d->cfg.harmonic < 0.5 * k->fs)) return "h times Hz must be below fs/2";
    // a synchronous mean's new length, checked before anything changes (Eq. 529; kMaxSyncFrames)
    const double L_new = d->cfg.poles == 0 ? sync_frames(d->cfg.sync_periods, k->fs, freq * d->cfg.harmonic) : 0.0;
    if (!(L_new <= static_cast<double>(kMaxSyncFrames)))
        return "mean longer than 2^26 frames";
    const uint64_t step = nco_step(freq, k->fs);
    // the phase at `index` is kept: base' + step' index = base + step index (64-bit, wrapping)
    d->osc_base += (d->osc_step - step) * index;
    d->osc_step = step;
    d->cfg.freq = freq;
    d->ref_hz = ref_hz(k, d);
    if (d->cfg.poles == 0) {  // the mean's length is a whole number of the new periods: it starts again at it
        const uint64_t L = static_cast<uint64_t>(L_new);
        double* b = static_cast<double*>(std::calloc(2 * static_cast<size_t>(L < 2 ? 2 : L), sizeof(double)));
        if (!b) return "no memory for the mean";
        std::free(d->sbuf);
        d->sbuf = b;
        d->L = L < 2 ? 2 : L;
        choose_D(k);
        const uint32_t ap = d->ap_state;  // a wait for Auto phase goes on, from sums started again at the new length
        reset_demod(d, index);
        ap_setup(k, d);
        d->ap_state = ap;
        if (restarted) *restarted = true;
    } else {
        d->reset_index = index;  // the settled flag waits a settling time from here; nothing else starts again
        ap_clear(d);  // but Auto phase's sums hold the old frequency's outputs: they start again (a wait goes on)
    }
    return nullptr;
}

void lockin_demod_off(LockinBank* k, uint32_t j) {
    if (j >= kMaxDemods) return;
    free_demod(&k->d[j]);
    std::memset(&k->d[j], 0, sizeof(Demodulator));
    choose_D(k);
}

bool lockin_set_pll(LockinBank* k, uint32_t p, const PllConfig* c) {
    if (lockin_pll_problem(k, p, c)) return false;
    pll_init(&k->pll[p], c, k->fs);
    k->pll_on[p] = true;
    return true;
}

void lockin_pll_off(LockinBank* k, uint32_t p) {
    if (p < kMaxPlls) k->pll_on[p] = false;
}

void lockin_set_delta(LockinBank* k, double delta) {
    k->delta = delta;
    k->delta_known = true;
}

double lockin_set_rate(LockinBank* k, double rate) {
    k->requested_rate = rate > 0.0 ? rate : k->fs;
    choose_D(k);
    return lockin_rate(k);
}

bool lockin_set_means(LockinBank* k, uint32_t K) {
    if (K != 1 && K != 2) return false;
    if (K == k->K) return true;
    k->K = K;
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        Demodulator* d = &k->d[j];
        if (!d->enabled) continue;
        reset_demod(d, k->next_index);
        demod_figures(k, d);
    }
    return true;
}

void lockin_restart(LockinBank* k, uint64_t index) {
    for (uint32_t j = 0; j < kMaxDemods; ++j)
        if (k->d[j].enabled) reset_demod(&k->d[j], index);
    for (uint32_t p = 0; p < kMaxPlls; ++p)
        if (k->pll_on[p]) pll_break(&k->pll[p]);
}

bool lockin_restart_demod(LockinBank* k, uint32_t j, uint64_t index) {
    if (j >= kMaxDemods || !k->d[j].enabled) return false;
    reset_demod(&k->d[j], index);  // no PLL is broken: it is the reference of every demodulator set to it
    return true;
}

const char* lockin_reset_command(LockinBank* k, int32_t target, uint64_t index) {
    if (target == -1) {
        lockin_restart(k, index);
        return "all filters and PLLs restarted";  // fits CommandRecord::reply[64] (interfaces.md, Section 8.3)
    }
    // the gateway's reply names the demodulator ("demodulator 3: filters started again")
    if (target < 0 || !lockin_restart_demod(k, static_cast<uint32_t>(target), index)) return nullptr;
    return "filters started again";
}

// The 64-bit reference phase of demodulator d at capture index n, before the harmonic and the offset.
static bool reference_phase(const LockinBank* k, const Demodulator* d, uint64_t n, uint64_t* P) {
    const DemodConfig* c = &d->cfg;
    switch (c->ref) {
    case REF_OSCILLATOR: *P = d->osc_base + d->osc_step * n; return true;
    case REF_GENERATOR: {
        // The tone's phase at output index n - Delta (lockin.h): the whole frames of Delta move the index, and the
        // fraction frac moves the phase back by frac steps, step x frac rounded to a 64-bit phase. The products and
        // differences wrap modulo 2^64, a whole number of cycles.
        if (!k->delta_known) return false;
        const double fl = std::floor(k->delta), frac = k->delta - fl;
        const uint64_t n_out = n - static_cast<uint64_t>(static_cast<int64_t>(fl));  // n - floor(delta)
        const uint64_t sub = static_cast<uint64_t>(std::llround(static_cast<double>(c->gen_step) * frac));
        *P = c->gen_phase0 + c->gen_step * (n_out - c->gen_index0) - sub;
        return true;
    }
    case REF_PLL:
        if (!k->pll_on[c->pll] || k->pll[c->pll].state != PLL_TRACK) return false;
        *P = pll_phase(&k->pll[c->pll]);
        return true;
    }
    return false;
}

// Whether the output at capture index idx counts as settled, as lockin_settled tells for the latest: the filter's
// settling time since it started, and K + 1 blocks of the means since the last change of D.
static bool settled_at(const LockinBank* k, const Demodulator* d, uint64_t idx) {
    const uint64_t next = idx + 1;
    return d->enabled && next >= d->reset_index && static_cast<double>(next - d->reset_index) >= d->settle_frames &&
           next >= d->means_index && next - d->means_index >= static_cast<uint64_t>(k->K + 1) * k->D;
}

// Auto phase's sums of the newest blocks, newest first, until they cover ap_need frames or run out; returns the frames
// they cover.
static double ap_sum(const Demodulator* d, double* re, double* im) {
    double sr = 0.0, si = 0.0, n = 0.0;
    for (uint32_t q = 0; q < d->ap_used && n < d->ap_need; ++q) {
        const uint32_t b = (d->ap_head + kAutophaseBlocks + 1 - q) % (kAutophaseBlocks + 1);
        sr += d->ap_r[b];
        si += d->ap_i[b];
        n += d->ap_n[b];
    }
    *re = sr;
    *im = si;
    return n;
}

// Half a frame of slack: the weights are whole frames (D per output) but ap_need = 10 tau fs need not be whole.
static bool ap_covered(const Demodulator* d) {
    double re, im;
    return d->ap_need > 0.0 && ap_sum(d, &re, &im) >= d->ap_need - 0.5;
}

// One settled output into the newest block, weighted by the w frames it stands for; a full block makes way for a new
// one, which takes the place of the oldest.
static void ap_add(Demodulator* d, double x, double y, double w) {
    if (d->ap_used == 0) {
        d->ap_head = 0;
        d->ap_used = 1;
    } else if (d->ap_n[d->ap_head] >= d->ap_block) {
        d->ap_head = (d->ap_head + 1) % (kAutophaseBlocks + 1);
        d->ap_r[d->ap_head] = d->ap_i[d->ap_head] = d->ap_n[d->ap_head] = 0.0;
        if (d->ap_used < kAutophaseBlocks + 1) ++d->ap_used;
    }
    d->ap_r[d->ap_head] += w * x;
    d->ap_i[d->ap_head] += w * y;
    d->ap_n[d->ap_head] += w;
}

// Turn the demodulator's phase offset by `extra` (rad) and everything that holds its output with it: the filter's
// states, the synchronous mean, the means before each output, the latest output, the statistics' history and Auto
// phase's sums, so that the output goes on in the new phase without settling again.
static void turn_demod(Demodulator* d, double extra) {
    d->cfg.phase_offset = std::remainder(d->cfg.phase_offset + extra, 2.0 * kPi);
    d->offset_phase = (d->cfg.ref == REF_PLL ? 0 : kQuarter) - phase_of_rad(d->cfg.phase_offset);
    // A larger offset phi_0 subtracts more from the result's phase (lockin_set_demod), so everything held turns by
    // -extra: (re + i im) exp(-i extra) = (re c + im s) + i (im c - re s).
    const double c = std::cos(extra), s = std::sin(extra);
    auto rotate = [&](double* re, double* im) {
        const double r = *re, i = *im;
        *re = r * c + i * s;
        *im = i * c - r * s;
    };
    for (uint32_t q = 0; q < 4; ++q) rotate(&d->zr[q], &d->zi[q]);
    if (d->sbuf)
        for (uint64_t q = 0; q < d->L; ++q) rotate(&d->sbuf[2 * q], &d->sbuf[2 * q + 1]);
    rotate(&d->sr, &d->si);
    rotate(&d->ms_r, &d->ms_i);  // the sums of the means
    rotate(&d->mp_r, &d->mp_i);
    rotate(&d->mq_r, &d->mq_i);
    rotate(&d->X, &d->Y);
    for (uint32_t q = 0; q < d->hcount; ++q) rotate(&d->hist[2 * q], &d->hist[2 * q + 1]);
    if (d->hblk) stats_rebuild(d);  // the blocks of the turned outputs
    for (uint32_t q = 0; q < kAutophaseBlocks + 1; ++q) rotate(&d->ap_r[q], &d->ap_i[q]);
}

// Auto phase applied: the mean phase of the newest ap_need frames of settled outputs becomes 0.
static void ap_apply(Demodulator* d) {
    double re, im;
    ap_sum(d, &re, &im);
    turn_demod(d, std::atan2(im, re));
    d->ap_state = LOCKIN_AP_APPLIED;
}

uint32_t lockin_feed(LockinBank* k, const float* frames, uint64_t first, uint64_t n, LockinOutput* out, uint32_t max_out) {
    if (k->have_prev && first != k->next_index) lockin_restart(k, first);
    k->have_prev = true;
    k->next_index = first + n;
    const uint32_t ch = k->channels;
    uint32_t count = 0;
    // the sqrt(2) of Z = sqrt(2) LP{x exp(-i ...)}, which makes |Z| the rms value (lockin.h; plan Eq. 25)
    const double r2 = std::sqrt(2.0);
    // The zoom's tap (zoom.h): the tapped demodulator's product, frame by frame, before its sections. Taken after a
    // restart of the filters above, so that its reset_index is the one this feed runs with.
    LockinTap* tap = &k->tap;
    Demodulator* tapped = nullptr;
    tap->first = first;
    tap->n = 0;
    tap->active = false;
    if (tap->demod >= 0 && static_cast<uint32_t>(tap->demod) < kMaxDemods && k->d[tap->demod].enabled) {
        tap->active = true;
        tap->offset_phase = k->d[tap->demod].offset_phase;
        tap->reset_index = k->d[tap->demod].reset_index;
        if (tap->buf != nullptr && n <= tap->cap) {
            tapped = &k->d[tap->demod];
            tap->n = n;
        }
    }
    if (!n) return 0;
    // Oscillator and generator references are affine within one packet. Apply fractional
    // latency, harmonic and offset once here. Unsigned addition reproduces the absolute
    // phase at each index exactly, even across wrap, packet boundaries and retunes.
    uint64_t theta[kMaxDemods], increment[kMaxDemods];
    Demodulator* active[kMaxDemods];
    uint32_t enabled = 0;
    for (auto& d : k->d) {
        if (!d.enabled) continue;
        const auto& c = d.cfg;
        active[enabled] = &d;
        if (c.ref != REF_PLL) {
            uint64_t phase = 0;
            d.ref_missing = !reference_phase(k, &d, first, &phase);
            theta[enabled] = phase * c.harmonic - d.offset_phase;
            increment[enabled] = (c.ref == REF_OSCILLATOR ? d.osc_step : c.gen_step) * c.harmonic;
            if (d.ref_missing) nco_rotator_reset(&d.nco);
        }
        ++enabled;
    }
    uint32_t r = static_cast<uint32_t>(first % k->D);
    for (uint64_t i = 0; i < n; ++i) {
        const uint64_t idx = first + i;
        const float* fr = frames + i * ch;
        const bool emit = r == 0;
        const double pos = emit ? static_cast<double>(k->D - 1) : static_cast<double>(r - 1);  // in its block of D
        if (++r == k->D) r = 0;
        for (uint32_t j = 0; j < enabled; ++j) {
            Demodulator* d = active[j];
            const DemodConfig* c = &d->cfg;
            double x = fr[c->a];
            // 0.999 FS = -0.0087 dBFS, the overload threshold (lockin.h, Demodulator::overload), a design choice
            if (std::fabs(x) >= 0.999) d->overload_last = idx + 1;
            if (c->input == LI_DIFFERENCE) {
                if (std::fabs(fr[c->b]) >= 0.999) d->overload_last = idx + 1;
                x -= fr[c->b];
            }
            double cs = 0.0, sn = 0.0;
            if (c->ref == REF_PLL) {
                // The loop updates after this sample. Its phase need not have a constant step.
                uint64_t phase;
                d->ref_missing = !reference_phase(k, d, idx, &phase);
                if (!d->ref_missing) nco_cos_sin_exact(phase * c->harmonic - d->offset_phase, &cs, &sn);
            } else if (!d->ref_missing) {
                nco_cos_sin_rotating(&d->nco, theta[j], &cs, &sn);
                theta[j] += increment[j];
            }
            // the product sqrt(2) x exp(-i theta) = sqrt(2) x (cos theta - i sin theta)
            const double input = d->ref_missing ? 0.0 : r2 * x;
            const double ur = input * cs, ui = -input * sn;
            if (d == tapped) {  // the product as it enters the sections; NaN without a reference
                double* tz = tap->buf + 2 * i;
                tz[0] = d->ref_missing ? std::numeric_limits<double>::quiet_NaN() : ur;
                tz[1] = d->ref_missing ? std::numeric_limits<double>::quiet_NaN() : ui;
            }
            double yr, yi;
            // The mean over L frames is a running sum: add the newest product, subtract the one L frames back. Each
            // add and subtract rounds and the errors would accumulate without bound over hours, so the sum is formed
            // afresh from the buffer once per L frames; the sections are y += alpha (u - y), n in a row.
            if (c->poles == 0) {  // the mean over L frames
                double* b = d->sbuf + 2 * d->spos;
                d->sr += ur - b[0];
                d->si += ui - b[1];
                b[0] = ur;
                b[1] = ui;
                if (++d->spos == d->L) {
                    d->spos = 0;
                    double tr = 0.0, ti = 0.0;  // recompute the sums once per window, so rounding cannot accumulate
                    for (uint64_t q = 0; q < d->L; ++q) tr += d->sbuf[2 * q], ti += d->sbuf[2 * q + 1];
                    d->sr = tr;
                    d->si = ti;
                }
                if (d->sfilled < d->L) ++d->sfilled;
                yr = d->sr / static_cast<double>(d->L);
                yi = d->si / static_cast<double>(d->L);
            } else {
                double pr = ur, pi = ui;
                for (uint32_t q = 0; q < c->poles; ++q) {
                    d->zr[q] += d->alpha * (pr - d->zr[q]);
                    d->zi[q] += d->alpha * (pi - d->zi[q]);
                    pr = d->zr[q];
                    pi = d->zi[q];
                }
                yr = pr;
                yi = pi;
            }
            // Two cascaded D-frame boxcars give weights 1, 2, ..., D, ..., 2, 1 over the latest 2D-1 samples.
            // In chronological block order (pos = 0..D-1), their unnormalized weights are D-pos in this block
            // and pos in the preceding block. The plain and position-weighted sums give the result at each
            // output without running either boxcar at every intermediate frame.
            d->ms_r += yr;
            d->ms_i += yi;
            d->mp_r += pos * yr;
            d->mp_i += pos * yi;
            if (emit) {
                const double Dd = static_cast<double>(k->D);
                // An output whose K blocks of means do not all lie after the last change of D (means_whole) has no
                // value: the sums started again empty while the filter went on, so that it would read about 0, then
                // about half (interfaces.md, Section 16.2). Its frame is NaN and the latest X, Y stay at the last
                // whole output.
                if (means_whole(d, idx)) {
                    if (k->K == 1) {
                        d->X = d->ms_r / Dd;
                        d->Y = d->ms_i / Dd;
                    } else {  // (D S_this - P_this + P_last) / D^2: the triangle over this block and the last
                        d->X = (Dd * d->ms_r - d->mp_r + d->mq_r) / (Dd * Dd);
                        d->Y = (Dd * d->ms_i - d->mp_i + d->mq_i) / (Dd * Dd);
                    }
                }
                d->mq_r = d->mp_r;
                d->mq_i = d->mp_i;
                d->ms_r = d->ms_i = d->mp_r = d->mp_i = 0.0;
                d->out_index = idx;
                // overload: a clipped sample within the hold before this output (the filter still carries it)
                d->overload = d->overload_last != 0 &&
                              static_cast<double>(idx + 1 - d->overload_last) < d->overload_hold;
            }
        }
        for (uint32_t p = 0; p < kMaxPlls; ++p)
            if (k->pll_on[p]) pll_feed(&k->pll[p], fr[k->pll[p].cfg.channel], idx);
        if (!emit) continue;
        // Ratios, then the statistics, then the output.
        double X[kMaxDemods], Y[kMaxDemods];
        for (uint32_t j = 0; j < kMaxDemods; ++j) {
            X[j] = k->d[j].X;
            Y[j] = k->d[j].Y;
        }
        bool whole[kMaxDemods];
        for (uint32_t j = 0; j < kMaxDemods; ++j) whole[j] = k->d[j].enabled && means_whole(&k->d[j], idx);
        for (uint32_t j = 0; j < kMaxDemods; ++j) {
            Demodulator* d = &k->d[j];
            if (!d->enabled) continue;
            // The ratio Z_d / Z_q = Z_d conj(Z_q) / |Z_q|^2: amplitude ratio and phase difference (lockin.h). A divisor
            // that is off or exactly 0 gives 0 rather than a division by zero.
            if (d->cfg.ratio_to >= 0) {
                const Demodulator* q = &k->d[d->cfg.ratio_to];
                const double m = q->X * q->X + q->Y * q->Y;
                if (q->enabled && m > 0.0) {
                    X[j] = (d->X * q->X + d->Y * q->Y) / m;
                    Y[j] = (d->Y * q->X - d->X * q->Y) / m;
                } else {
                    X[j] = Y[j] = 0.0;
                }
            }
            // an output without a value stays out of the statistics, and so does one before the filter has settled
            // (for a ratio, its divisor too): the mean and the spread start at the settled point, 99 % of a step
            // (kSettle99; impedance_plan.md, Section 9.4, the user's choice)
            if (d->hist && whole[j] && settled_at(k, d, idx) &&
                (d->cfg.ratio_to < 0 || settled_at(k, &k->d[d->cfg.ratio_to], idx))) {
                d->hist[2 * d->hpos] = X[j];
                d->hist[2 * d->hpos + 1] = Y[j];
                blk_add(d->hblk + 7 * (d->hpos / kStatsBlock), X[j], Y[j]);
                d->hpos = (d->hpos + 1) % d->nw;
                if (d->hcount < d->nw) ++d->hcount;
                // a block about to be written again starts empty: it then holds only its new outputs, and a snapshot
                // sums the old ones still in the window directly (framework_plan.md, Section 103)
                if (d->hpos % kStatsBlock == 0)
                    std::memset(d->hblk + 7 * (d->hpos / kStatsBlock), 0, 7 * sizeof(double));
            }
            // Auto phase's sums: the settled outputs with a value (a ratio's divisor settled too), each standing for
            // the D frames since the last
            if (whole[j] && settled_at(k, d, idx) &&
                (d->cfg.ratio_to < 0 || settled_at(k, &k->d[d->cfg.ratio_to], idx)))
                ap_add(d, X[j], Y[j], static_cast<double>(k->D));
        }
        if (count < max_out) {
            LockinOutput* o = &out[count++];
            o->index = idx;
            // a demodulator that is off, or whose means are not whole after a change of D, has no value: NaN, so that
            // a reader tells it from a reading of zero (a plot leaves it out, a CSV leaves its cell empty;
            // interfaces.md, Section 16.2)
            const float none = std::numeric_limits<float>::quiet_NaN();
            for (uint32_t j = 0; j < kMaxDemods; ++j) {
                o->xy[2 * j] = whole[j] ? static_cast<float>(X[j]) : none;
                o->xy[2 * j + 1] = whole[j] ? static_cast<float>(Y[j]) : none;
            }
            // each PLL as it stands after this frame (lockin.h, kLockinPllColumns)
            for (uint32_t p = 0; p < kMaxPlls; ++p) {
                float* q = o->xy + 2 * kMaxDemods + kLockinPllColumns * p;
                if (!k->pll_on[p]) {
                    q[0] = q[1] = q[2] = q[3] = none;
                    continue;
                }
                const Pll* pl = &k->pll[p];
                const bool tracking = pl->state == PLL_TRACK;
                const double f = pll_frequency(pl);
                const float hi = static_cast<float>(f);
                q[0] = tracking ? hi : none;
                q[1] = tracking ? static_cast<float>(f - static_cast<double>(hi)) : none;
                q[2] = pl->locked ? 1.0f : 0.0f;
                q[3] = tracking ? static_cast<float>(pll_phase_error_rms(pl)) : none;
            }
        }
    }
    // A waiting Auto phase whose sums now cover its time applies here, between packets: the reference's phase is
    // taken once for a packet as it starts, so a new offset within one would leave the rest of that packet demodulated
    // at the old phase while the filter's states had turned.
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        Demodulator* d = &k->d[j];
        if (d->enabled && d->ap_state == LOCKIN_AP_WAITING && ap_covered(d)) ap_apply(d);
    }
    return count;
}

// The history length, in outputs, of a statistics window at the bank's output rate.
// At least 2 outputs, the fewest a sample deviation needs (it divides by m - 1); at most 2^20, the history's limit
// (plan Section 103.1: n_w = min(round(T_w fs / D), 2^20), 16 MiB of (X, Y) doubles per demodulator, 2.9 h at 100
// outputs a second), a design choice.
static uint32_t stats_outputs(const LockinBank* k, double window) {
    uint32_t nw = static_cast<uint32_t>(std::llround(window * k->fs / k->D));
    if (nw < 2) nw = 2;
    if (nw > (1u << 20)) nw = 1u << 20;
    return nw;
}

void lockin_set_stats(LockinBank* k, double window, bool reset, uint32_t reset_mask) {
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        Demodulator* d = &k->d[j];
        if (!d->enabled) continue;
        if (window > 0.0) {
            d->cfg.stats_window = window;
            const uint32_t nw = stats_outputs(k, window);
            if (nw != d->nw || !d->hist) {
                double* h = static_cast<double*>(std::calloc(2 * static_cast<size_t>(nw), sizeof(double)));
                double* b =
                    static_cast<double*>(std::calloc(7 * static_cast<size_t>(stats_blocks(nw)), sizeof(double)));
                if (!h || !b) {  // out of memory: the old window stays
                    std::free(h);
                    std::free(b);
                    continue;
                }
                // the newest outputs that fit, oldest first, at the start of the new history
                const uint32_t m = d->hist ? (d->hcount < nw ? d->hcount : nw) : 0;
                for (uint32_t q = 0; q < m; ++q) {
                    const uint32_t src = (d->hpos + d->nw - m + q) % d->nw;
                    h[2 * q] = d->hist[2 * src];
                    h[2 * q + 1] = d->hist[2 * src + 1];
                }
                std::free(d->hist);
                std::free(d->hblk);
                d->hist = h;
                d->hblk = b;
                d->nw = nw;
                d->hcount = m;
                d->hpos = m % nw;
                stats_rebuild(d);  // the blocks of the outputs kept
            }
        }
        if (reset && ((reset_mask >> j) & 1u)) stats_clear(d);
    }
}

void lockin_stats(const LockinBank* k, uint32_t j, double* mx, double* my, double* sx, double* sy) {
    const Demodulator* d = &k->d[j];
    // the blocks merged (Chan), and in a full ring the oldest outputs, those from hpos on in its block, summed directly
    // (framework_plan.md, Section 103): the mean and the sample deviation of two passes over the history, to rounding
    double a[7] = {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
    const uint32_t m = d->hcount;
    if (m > 0 && d->hblk != nullptr) {
        const uint32_t nb = stats_blocks(d->nw), c = d->hpos / kStatsBlock;
        const bool full = m == d->nw;
        for (uint32_t b = 0; b < nb && (full || b <= c); ++b) blk_merge(a, d->hblk + 7 * b);
        if (full) {
            double o[7] = {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
            const uint32_t end = std::min((c + 1) * kStatsBlock, d->nw);
            for (uint32_t q = d->hpos; q < end; ++q) blk_add(o, d->hist[2 * q], d->hist[2 * q + 1]);
            blk_merge(a, o);
        }
    }
    // the mean is the shift plus the shifted mean; the sample deviation sqrt(M / (m - 1)) (plan Section 103.1)
    if (mx) *mx = a[1] + a[3];
    if (my) *my = a[2] + a[4];
    if (sx) *sx = m > 1 ? std::sqrt(a[5] / (m - 1)) : 0.0;
    if (sy) *sy = m > 1 ? std::sqrt(a[6] / (m - 1)) : 0.0;
}

bool lockin_settled(const LockinBank* k, uint32_t j) {
    const Demodulator* d = &k->d[j];
    // the filter and the means since the filter started; and, after a change of D, K whole blocks since the means did
    return d->enabled && static_cast<double>(k->next_index - d->reset_index) >= d->settle_frames &&
           k->next_index - d->means_index >= static_cast<uint64_t>(k->K + 1) * k->D;
}

LockinAutophase lockin_autophase(LockinBank* k, uint32_t j) {
    if (j >= kMaxDemods || !k->d[j].enabled) return LOCKIN_AP_NONE;
    Demodulator* d = &k->d[j];
    d->ap_state = LOCKIN_AP_WAITING;
    if (ap_covered(d)) ap_apply(d);  // enough in hand: at once; otherwise lockin_feed applies it
    return static_cast<LockinAutophase>(d->ap_state);
}

const char* lockin_set_phase(LockinBank* k, uint32_t j, double phase) {
    if (j >= kMaxDemods) return "no such demodulator";
    Demodulator* d = &k->d[j];
    if (!d->enabled) return "demodulator is off";
    if (!std::isfinite(phase)) return "phase offset is not a number";
    turn_demod(d, std::remainder(phase - d->cfg.phase_offset, 2.0 * kPi));
    d->cfg.phase_offset = std::remainder(phase, 2.0 * kPi);  // the value asked for, not the old one plus the turn
    d->offset_phase = (d->cfg.ref == REF_PLL ? 0 : kQuarter) - phase_of_rad(d->cfg.phase_offset);
    d->ap_state = LOCKIN_AP_NONE;
    return nullptr;
}

LockinAutophase lockin_autophase_state(const LockinBank* k, uint32_t j, double* offset, double* left_s) {
    if (offset) *offset = 0.0;
    if (left_s) *left_s = 0.0;
    if (j >= kMaxDemods || !k->d[j].enabled) return LOCKIN_AP_NONE;
    const Demodulator* d = &k->d[j];
    if (offset) *offset = d->cfg.phase_offset;
    if (d->ap_state == LOCKIN_AP_WAITING && left_s) {
        // the settling still to come (of the divisor too, for a ratio), then the settled outputs still missing
        auto settling = [k](const Demodulator* q) {
            const double since =
                k->next_index >= q->reset_index ? static_cast<double>(k->next_index - q->reset_index) : 0.0;
            return std::max(0.0, q->settle_frames - since);
        };
        double wait = settling(d);
        if (d->cfg.ratio_to >= 0) wait = std::max(wait, settling(&k->d[d->cfg.ratio_to]));
        double re, im;
        const double have = ap_sum(d, &re, &im);
        *left_s = (wait + std::max(0.0, d->ap_need - have)) / k->fs;
    }
    return static_cast<LockinAutophase>(d->ap_state);
}
