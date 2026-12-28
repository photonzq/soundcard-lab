#include "gen_filter.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstring>

#include "fft.h"
#include "gen_commands.h"
#include "generator.h"
#include "input_filter.h"
#include "nco.h"
#include "vector_kernels.h"

static const double kPi = 3.14159265358979323846;

// ---- the response (plan, Eq. 86) ------------------------------------------------------------------------------------
//
// A section's numerator and denominator are evaluated around the nearer of z^-1 = 1 and z^-1 = -1: with
// t = 1 - z^-1 = 2 sin^2(w/2) + i sin w, b0 + b1 z^-1 + b2 z^-2 = (b0 + b1 + b2) - (b1 + 2 b2) t + b2 t^2, and likewise
// with v = 1 + z^-1 near the Nyquist frequency. A high-pass or a low corner puts zeros or poles near z = 1, where
// b0 + b1 cos w + b2 cos 2w cancels to a small remainder that the rounding of cos w (1e-16) would spoil by a relative
// 1e-16 / w^2; in this form every term is of the size of the result, and the three coefficients are summed with their
// rounding errors kept (sum3), so the response holds to about 1e-15 even at a few hertz.
//
// Derivation: with z^-1 = 1 - t, z^-2 = (1 - t)^2 = 1 - 2t + t^2, so
// b0 + b1 (1 - t) + b2 (1 - 2t + t^2) = (b0 + b1 + b2) - (b1 + 2 b2) t + b2 t^2. With z^-1 = v - 1 instead,
// b0 + b1 (v - 1) + b2 (v - 1)^2 = (b0 - b1 + b2) + (b1 - 2 b2) v + b2 v^2. On the unit circle z^-1 = exp(-i w), so
// t = 1 - cos w + i sin w = 2 sin^2(w/2) + i sin w and v = 1 + cos w - i sin w = 2 cos^2(w/2) - i sin w; both are
// formed from sin(w/2) and cos(w/2) without the cancellation of 1 - cos w. The denominator 1 + a1 z^-1 + a2 z^-2 is
// treated the same way with b0 = 1. At a low frequency, a high-pass section's numerator sum b0 + b1 + b2 is near 0
// and its value comes from the t and t^2 terms, which are now computed directly rather than as a small difference.

// a + b + c rounded once (two-sum of each addition, the errors added at the end).
// Each addition is Knuth's error-free TwoSum: x = fl(a + b), z = fl(x - a), y = fl((a - (x - z)) + (b - z)) with
// a + b = x + y exactly (T. Ogita, S. M. Rump and S. Oishi, "Accurate Sum and Dot Product", SIAM J. Sci. Comput.
// 26(6), 1955-1988, 2005, https://doi.org/10.1137/030601818, Algorithm 3.1 and Eq. (3.1); here x = s, z = bb,
// y = e1). Chaining it over the three terms and adding the two error terms at the end is their cascaded summation,
// Algorithm 4.1 (Sum2s), with n = 3: res = fl(pi_3 + sigma_3), sigma_3 = q_2 + q_3 (here t + (e1 + e2)). Its result
// obeys |res - s| <= eps |s| + gamma_{n-1}^2 sum |p_i| (their Proposition 4.5, Eq. (4.8), for the equivalent
// Algorithm 4.4), the accuracy of a sum computed in twice the working precision (their abstract). Page numbers of the
// authors' preprint, https://www.tuhh.de/ti3/paper/rump/OgRuOi05.pdf: Algorithm 3.1 on p. 7, Algorithm 4.1 on p. 9,
// Proposition 4.5 on p. 12.
static double sum3(double a, double b, double c) {
    const double s = a + b, bb = s - a, e1 = (a - (s - bb)) + (b - bb);
    const double t = s + c, cc = t - s, e2 = (s - (t - cc)) + (c - cc);
    return t + (e1 + e2);
}

struct Near {
    bool one;       // around z^-1 = 1 (otherwise -1)
    double tr, ti;  // t = 1 - z^-1, or v = 1 + z^-1
};

// Which expansion point is nearer: |sin(w/2)| <= |cos(w/2)| exactly when cos w = cos^2(w/2) - sin^2(w/2) >= 0, that
// is for w within a quarter cycle of 0, where z^-1 is nearer to 1 than to -1. s1 = 2 sin(w/2) cos(w/2) = sin w.
static Near near_of(double w) {
    const double sh = std::sin(0.5 * w), ch = std::cos(0.5 * w), s1 = 2.0 * sh * ch;
    Near p;
    p.one = std::fabs(sh) <= std::fabs(ch);  // cos w >= 0
    if (p.one) {
        p.tr = 2.0 * sh * sh;
        p.ti = s1;
    } else {
        p.tr = 2.0 * ch * ch;
        p.ti = -s1;
    }
    return p;
}

// c0 + c1 t + c2 t^2 by Horner's rule.
static void quad(double c0, double c1, double c2, const Near& p, double* re, double* im) {
    const double ur = c1 + c2 * p.tr, ui = c2 * p.ti;
    *re = c0 + p.tr * ur - p.ti * ui;
    *im = p.tr * ui + p.ti * ur;
}

static void section_at(const double* q, const Near& p, double* re, double* im) {
    double nr, ni, dr, di;
    if (p.one) {
        quad(sum3(q[0], q[1], q[2]), -(q[1] + 2.0 * q[2]), q[2], p, &nr, &ni);
        quad(sum3(1.0, q[3], q[4]), -(q[3] + 2.0 * q[4]), q[4], p, &dr, &di);
    } else {
        quad(sum3(q[0], -q[1], q[2]), q[1] - 2.0 * q[2], q[2], p, &nr, &ni);
        quad(sum3(1.0, -q[3], q[4]), q[3] - 2.0 * q[4], q[4], p, &dr, &di);
    }
    // the complex quotient N / D = N conj(D) / |D|^2
    const double dd = dr * dr + di * di;
    *re = (nr * dr + ni * di) / dd;
    *im = (ni * dr - nr * di) / dd;
}

static void cmul(double* ar, double* ai, double br, double bi) {
    const double r = *ar * br - *ai * bi, i = *ar * bi + *ai * br;
    *ar = r;
    *ai = i;
}

// The sections' part of H at the angle w (rad per frame): the cascade's product times the parallel group's sum.
static void sections_at(const GenFilter* f, double w, double* re, double* im) {
    double hr = 1.0, hi = 0.0;
    if (f != nullptr && f->sections > 0) {
        const Near p = near_of(w);
        const uint32_t nc = f->sections - f->parallel;
        for (uint32_t j = 0; j < nc; ++j) {
            double sr, si;
            section_at(f->sos[j], p, &sr, &si);
            cmul(&hr, &hi, sr, si);
        }
        if (f->parallel > 0) {
            double pr = 0.0, pi = 0.0;
            for (uint32_t j = nc; j < f->sections; ++j) {
                double sr, si;
                section_at(f->sos[j], p, &sr, &si);
                pr += sr;
                pi += si;
            }
            cmul(&hr, &hi, pr, pi);
        }
    }
    *re = hr;
    *im = hi;
}

// The FIR's part, sum_m h_m z^-m, with z^-m = exp(-i angle(m)). The exact angle of every 32nd delay is taken from
// `angle` (which reduces it exactly, from the 64-bit phase or from k m mod n) and the delays between are reached by
// multiplying by z^-1, so the rounding grows over 32 products at most (about 1e-14) while the cost stays near one
// complex multiply-add per tap.
// (32 is a design choice between the two costs: each complex product adds a relative error of a few times
// 2^-53 = 1.1e-16, so 31 of them stay below about 32 x 3 x 1.1e-16 = 1e-14, and one sine and cosine per 32 taps adds
// little to the 32 multiply-adds.)
template <class Angle>
static void fir_at(const GenFilter* f, Angle angle, double* re, double* im) {
    double sr = 0.0, si = 0.0;
    if (f != nullptr && f->taps > 0) {
        const double a1 = angle(1);
        const double rc = std::cos(a1), rs = -std::sin(a1);
        double zr = 1.0, zi = 0.0;
        for (uint32_t m = 0; m < f->taps; ++m) {
            if ((m & 31u) == 0) {
                const double a = angle(m);
                zr = std::cos(a);
                zi = -std::sin(a);
            }
            sr += f->fir[m] * zr;
            si += f->fir[m] * zi;
            const double t = zr * rc - zi * rs;
            zi = zr * rs + zi * rc;
            zr = t;
        }
    } else {
        sr = 1.0;
    }
    *re = sr;
    *im = si;
}

void gf_response_step(const GenFilter* f, uint64_t step, double* re, double* im) {
    double hr, hi, fr, fi;
    sections_at(f, nco_radians(step), &hr, &hi);
    fir_at(f, [step](uint32_t m) { return nco_radians(static_cast<uint64_t>(m) * step); }, &fr, &fi);
    cmul(&hr, &hi, fr, fi);
    *re = hr;
    *im = hi;
}

// At bin k of a period of n frames the delay m has the angle 2 pi k m / n; (k m) mod n is taken in integers first,
// exactly (k < n and m < 4095, so the product fits 64 bits for any period a table can have), so the angle stays
// in [0, 2 pi) without the rounding a large k m / n would carry.
void gf_response_bin(const GenFilter* f, uint64_t k, uint64_t n, double* re, double* im) {
    k %= n;
    double hr, hi, fr, fi;
    sections_at(f, 2.0 * kPi * static_cast<double>(k) / static_cast<double>(n), &hr, &hi);
    fir_at(f, [k, n](uint32_t m) { return 2.0 * kPi * static_cast<double>((k * m) % n) / static_cast<double>(n); },
           &fr, &fi);
    cmul(&hr, &hi, fr, fi);
    *re = hr;
    *im = hi;
}

double gf_max_pole(const GenFilter* f) {
    double pm = 0.0;
    for (uint32_t j = 0; f != nullptr && j < f->sections; ++j) {
        const double p = filter_section_pole(f->sos[j]);
        if (p > pm) pm = p;
    }
    return pm;
}

// ---- the exact paths ------------------------------------------------------------------------------------------------

// The Fourier coefficients of the waves as wave_value (generator.cpp) plays them, framework_plan.md, Section 31,
// Eq. (89): with c_k = integral_0^1 x(phi) exp(-i 2 pi k phi) dphi and C_k = 2 c_k for k >= 1. Derivation by the
// derivative rule c_k(x') = i 2 pi k c_k(x), the derivatives being impulses at the edges:
//   square: x' = 2A [delta(phi) - delta(phi - d)], so i 2 pi k c_k = 2A (1 - e^{-i 2 pi k d}) and
//           C_k = 2A (1 - e^{-i 2 pi k d}) / (i pi k);
//   triangle: x'' = (2A / (d (1 - d))) [delta(phi) - delta(phi - d)] (the slope rises by 2A / d + 2A / (1 - d) at 0
//           and falls by as much at d), so -4 pi^2 k^2 c_k = (2A / (d (1 - d))) (1 - e^{-i 2 pi k d}) and
//           C_k = -A (1 - e^{-i 2 pi k d}) / (pi^2 k^2 d (1 - d));
//   sawtooth: x' = 2A - 2A delta(phi) (slope 2A per cycle, a jump of -2A at 0), so for k >= 1 i 2 pi k c_k = -2A and
//           C_k = 2 i A / (pi k).
// The three formulas were checked off line against the FFT of the sampled waves (k = 1 to 7, duty 0.3). The real and
// imaginary parts of 1 - e^{-i 2 pi k d} = 2 sin^2(pi k d) + i sin(2 pi k d) are formed from the half angle, again to
// avoid the cancellation of 1 - cos at small k d.
void gf_wave_harmonics(uint32_t shape, double a, double d, uint64_t D, uint32_t n, double* c) {
    for (uint32_t k = 1; k <= n; ++k) {
        // 1 - exp(-i 2 pi k d) = 2 sin^2(pi k d) + i sin(2 pi k d), the angle from the duty's 64-bit phase times k
        // (exact modulo one cycle, and the same edge the band-limited wave puts at phase D)
        const double ang = nco_radians(static_cast<uint64_t>(k) * D);
        const double sh = std::sin(0.5 * ang);
        const double er = 2.0 * sh * sh, ei = std::sin(ang);
        const double kk = static_cast<double>(k);
        double cr = 0.0, ci = 0.0;
        switch (shape) {
        case WAVE_SQUARE:  // 2 A (1 - e^{-i 2 pi k d}) / (i pi k)
            cr = 2.0 * a * ei / (kPi * kk);
            ci = -2.0 * a * er / (kPi * kk);
            break;
        case WAVE_TRIANGLE: {  // -A (1 - e^{-i 2 pi k d}) / (pi^2 k^2 d (1 - d))
            const double g = -a / (kPi * kPi * kk * kk * d * (1.0 - d));
            cr = g * er;
            ci = g * ei;
            break;
        }
        default:  // sawtooth: 2 i A / (pi k)
            ci = 2.0 * a / (kPi * kk);
            break;
        }
        c[2 * (k - 1)] = cr;
        c[2 * (k - 1) + 1] = ci;
    }
}

bool gf_filter_periodic(const GenFilter* f, const double* in, uint32_t n, double* out) {
    if (f == nullptr || (f->sections == 0 && f->taps == 0)) {
        std::memcpy(out, in, static_cast<size_t>(n) * sizeof(double));
        return true;
    }
    FftRealD* p = fft_reald_create(n);
    double* X = static_cast<double*>(std::malloc((static_cast<size_t>(n) + 2) * sizeof(double)));
    double* F = static_cast<double*>(std::calloc(static_cast<size_t>(n) + 2, sizeof(double)));
    double* work = static_cast<double*>(std::malloc(static_cast<size_t>(n) * sizeof(double)));
    double* fold = static_cast<double*>(std::calloc(n, sizeof(double)));
    bool ok = p && X && F && work && fold && fft_reald_forward(p, in, X, work) == 0;
    // Circular filtering (plan, Eq. 90): the steady-state output of a filter driven by a sequence of period n is again
    // of period n, with each DFT bin k multiplied by H at the bin's frequency k fs / n. So the period is transformed,
    // every bin multiplied by the sections' H (evaluated exactly at 2 pi k / n) and the FIR's H, and transformed back;
    // the result is what the filter would play after its transient has died away, with no start-up.
    if (ok && f->taps > 0) {
        // The FIR folded onto the period, h_p[r] = sum_q h[r + q n]: its DFT is the FIR's response at the bins exactly.
        // (Because exp(-i 2 pi k (r + q n) / n) = exp(-i 2 pi k r / n), the taps r + q n all contribute to bin k with
        // the phase of tap r.)
        for (uint32_t m = 0; m < f->taps; ++m) fold[m % n] += f->fir[m];
        ok = fft_reald_forward(p, fold, F, work) == 0;
    }
    if (ok) {
        for (uint32_t k = 0; k <= n / 2; ++k) {
            double hr, hi;
            sections_at(f, 2.0 * kPi * static_cast<double>(k) / static_cast<double>(n), &hr, &hi);
            if (f->taps > 0) cmul(&hr, &hi, F[2 * k], F[2 * k + 1]);
            double xr = X[2 * k], xi = X[2 * k + 1];
            cmul(&xr, &xi, hr, hi);
            X[2 * k] = xr;
            X[2 * k + 1] = xi;
        }
        ok = fft_reald_inverse(p, X, out) == 0;
    }
    fft_reald_destroy(p);
    std::free(X);
    std::free(F);
    std::free(work);
    std::free(fold);
    return ok;
}

// ---- render thread --------------------------------------------------------------------------------------------------

// The response at index n, along the move if one is under way.
// The magnitude and the phase move along the rising half of a raised cosine (Hann) over move_frames, the same ramp
// shape as the generator's envelopes (generator.h, "Ramps"), so a change of the filter or of the frequency changes
// the tone's level and phase with a continuous slope.
static void response_now(GfSource* f, uint64_t n, double* m, double* a) {
    if (f->move_frames != 0) {
        const uint64_t u = n - f->move_start;
        if (u < f->move_frames) {
            const double w = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(u) / f->move_frames);
            *m = f->mag0 + w * (f->mag1 - f->mag0);
            *a = f->arg0 + w * (f->arg1 - f->arg0);
            return;
        }
        f->move_frames = 0;
    }
    *m = f->mag1;
    *a = f->arg_target;
}

void gf_move(GfSource* f, uint64_t n, double mag, double arg) {
    double m, a;
    response_now(f, n, &m, &a);
    f->mag0 = m;
    f->arg0 = a;
    f->mag1 = mag;
    // std::remainder(x, 2 pi) returns x - 2 pi round(x / 2 pi), in [-pi, pi]: the target phase is unwrapped to within
    // half a turn of the present one, so the move turns the phase by at most pi
    f->arg1 = a + std::remainder(arg - a, 2.0 * kPi);  // the shorter way round
    f->arg_target = arg;
    f->move_start = n;
    f->move_frames = f->ramp;
}

static void respond(const GenFilter* nf, uint64_t step, double* mag, double* arg) {
    double re, im;
    gf_response_step(nf, step, &re, &im);
    *mag = std::hypot(re, im);
    *arg = std::atan2(im, re);
}

// Eq. (87) of the plan: in steady state a sine through a linear filter comes out as |H(f)| sin(phi + arg H(f)), so the
// tone is played with its own phase phi and the filter's gain and phase shift at the tone's frequency, which is exact
// at every frame and needs no filter state.
double gf_tone_sin(GfSource* f, uint64_t n, uint64_t phase, uint64_t step) {
    if (step != f->step) {  // a retune has reached this frame: the response at the new frequency, moved to
        double mag, arg;
        respond(f->filter, step, &mag, &arg);
        f->step = step;
        gf_move(f, n, mag, arg);
    }
    double m, a;
    response_now(f, n, &m, &a);
    return m * std::sin(nco_radians(phase) + a);
}

double gf_dc_gain(GfSource* f, uint64_t n) {
    double m, a;
    response_now(f, n, &m, &a);
    return m * std::cos(a);
}

double gf_step_sin(const GfSource* f, uint32_t k, uint64_t phase) {
    return f->steps[2 * k] * std::sin(nco_radians(phase) + f->steps[2 * k + 1]);
}

double gf_pilot_value(const GfSource* f, uint64_t rel) { return f->steps[2 * static_cast<size_t>(f->n_steps) + rel]; }

void gf_attach_tone(GfSource* f, const GenFilter* nf, uint64_t step, uint32_t ramp) {
    f->filter = nf;
    f->ramp = ramp;
    f->step = step;
    f->move_frames = 0;
    f->exact = nf != nullptr ? 1u : 0u;
    if (nf == nullptr) return;
    respond(nf, step, &f->mag1, &f->arg_target);
    f->arg1 = f->arg_target;
}

void gf_set_tone_filter(GfSource* f, const GenFilter* nf, uint64_t step, uint64_t n, uint32_t ramp) {
    if (!f->exact) {  // it played unfiltered: the move starts from H = 1
        f->exact = 1;
        f->mag1 = 1.0;
        f->arg1 = f->arg_target = 0.0;
        f->move_frames = 0;
    }
    f->filter = nf;
    f->ramp = ramp;
    f->step = step;
    double mag, arg;
    respond(nf, step, &mag, &arg);
    gf_move(f, n, mag, arg);
}

void gf_set_dc_filter(GfSource* f, const GenFilter* nf, uint64_t n, uint32_t ramp) {
    if (!f->exact) {
        f->exact = 1;
        f->mag1 = 1.0;
        f->arg1 = f->arg_target = 0.0;
        f->move_frames = 0;
    }
    f->ramp = ramp;
    double mag, arg;
    respond(nf, 0, &mag, &arg);
    gf_move(f, n, mag, arg);
}

// One second-order section, H(z) = (b0 + b1 z^-1 + b2 z^-2) / (1 + a1 z^-1 + a2 z^-2) with q = (b0, b1, b2, a1, a2),
// in the transposed direct form II: y = b0 x + s1; s1 <- b1 x - a1 y + s2; s2 <- b2 x - a2 y. This is line for line
// SciPy's section loop (scipy/signal/_sosfilt.pyx, tag v1.14.1, _sosfilt_float, lines 49 to 54; BSD-3-Clause), whose
// sos rows are (b0, b1, b2, a0, a1, a2) with a0 = 1, so its sos[s, 4] and sos[s, 5] are q[3] and q[4] here and its
// zi[s, 0], zi[s, 1] are st[0], st[1] (framework_plan.md, reference [D6], scipy.signal.sosfilt). The transposed form
// needs two states per section and keeps them of the size of the signal, which suits 64-bit floating point.
static inline double run_section(const double* q, double* st, double x) {  // transposed direct form II
    const double y = q[0] * x + st[0];
    st[0] = q[1] * x - q[3] * y + st[1];
    st[1] = q[2] * x - q[4] * y;
    return y;
}

static inline double run_sections(GfStream* s, double x) {
    const uint32_t nc = s->sections - s->parallel;
    for (uint32_t j = 0; j < nc; ++j) x = run_section(s->sos + 5 * j, s->state + 2 * j, x);
    if (s->parallel > 0) {  // every parallel section takes the cascade's output; their outputs add
        double sum = 0.0;
        for (uint32_t j = nc; j < s->sections; ++j) sum += run_section(s->sos + 5 * j, s->state + 2 * j, x);
        x = sum;
    }
    return x;
}

// Room for m more FIR inputs (m <= kGfHistoryRoom): when they would pass the buffer's end, the newest taps - 1 inputs
// move to its start.
static inline void history_room(GfStream* s, uint32_t m) {
    const uint32_t keep = s->taps - 1;
    if (s->wpos + m <= keep + kGfHistoryRoom) return;
    std::memmove(s->lin, s->lin + (s->wpos - keep), static_cast<size_t>(keep) * sizeof(double));
    s->wpos = keep;
}

// The sections frame by frame, then the FIR over the block at once with the processor's vector instructions (plan
// Section 71): every output adds its terms in tap order, so one frame at a time gives the same values.
void gf_stream_run_block(GfStream* s, const double* x, double* y, uint32_t n) {
    const uint32_t L = s->taps;
    for (uint32_t done = 0; done < n;) {
        uint32_t m = n - done;
        if (L > 0) {
            if (m > kGfHistoryRoom) m = kGfHistoryRoom;
            history_room(s, m);
            double* in = s->lin + s->wpos;
            for (uint32_t i = 0; i < m; ++i) in[i] = run_sections(s, x[done + i]);
            vk_fir_block(s->fir, L, in, y + done, m);
            s->wpos += m;
        } else {
            for (uint32_t i = 0; i < m; ++i) y[done + i] = run_sections(s, x[done + i]);
        }
        done += m;
    }
}

double gf_stream_run(GfStream* s, double x) {
    double y;
    gf_stream_run_block(s, &x, &y, 1);
    return y;
}

bool gf_streaming_kind(uint32_t k) {
    return k == SRC_NOISE || k == SRC_PINK || k == SRC_SWEEP || k == SRC_PASS || k == SRC_CONTROL || k == SRC_STREAM;
}

// The first index from which the source's own value is zero for good (as source_ended in gen_commands.cpp counts it).
static uint64_t input_end(const Source* s) {
    uint64_t e = UINT64_MAX;
    if (s->stop_index != UINT64_MAX) e = s->stop_index + s->ramp_frames;
    if (s->kind == SRC_SWEEP && s->sweep.period == 0 && s->start_index + s->sweep.frames < e)
        e = s->start_index + s->sweep.frames;
    return e;
}

// After the end: the free response exactly for the FIR's length (after which an FIR alone is silent), then, if there
// are sections, for the source's hold (an FRA run's recording), and then a raised-cosine fade over the ramp.
// (An FIR of L taps fed zeros is exactly silent L - 1 frames after its last non-zero input; a recursive section's
// free response decays only exponentially and never reaches zero, hence the fade, which ends it without a step.)
static void tail_parts(const GfSource* f, uint64_t* exact, uint64_t* fade) {
    uint64_t d = 0;
    bool iir = false;
    const GfStream* run[2] = {f->stream, f->fade_frames != 0 ? f->fading : nullptr};
    for (const GfStream* s : run) {
        if (s == nullptr) continue;
        if (s->taps > 0 && s->taps - 1u > d) d = s->taps - 1u;
        iir = iir || s->sections > 0;
    }
    *exact = d + (iir ? f->hold : 0);
    *fade = iir ? f->ramp : 0;
}

uint64_t gf_tail_frames(const GfSource* f) {
    if (f->cut || (f->stream == nullptr && f->fade_frames == 0)) return 0;
    uint64_t d, r;
    tail_parts(f, &d, &r);
    return d + r;
}

// Frame by frame as it was (plan Section 31), the filters over the block at once (plan Section 71): the new filter on
// every frame; the old one (or the unfiltered value) on the frames inside the cross-fade, which ends at the first frame
// past it; and after the source's end the free response, exact for d frames, then faded over r. A frame inside the
// cross-fade counts the old filter's taps in d, as frame by frame it did; a frame after the cross-fade does not.
void gf_stream_block(GfSource* f, const Source* s, uint64_t n0, uint32_t count, const double* x, double* y) {
    double y0[kGfBlock];
    for (uint32_t done = 0; done < count;) {
        const uint32_t m = count - done < kGfBlock ? count - done : kGfBlock;
        const uint64_t n = n0 + done;
        const double* xb = x + done;
        double* yb = y + done;
        if (f->stream != nullptr)
            gf_stream_run_block(f->stream, xb, yb, m);
        else
            std::memcpy(yb, xb, static_cast<size_t>(m) * sizeof(double));
        const bool fading = f->fade_frames != 0;
        uint64_t d_in = 0, r_in = 0;  // the tail's lengths for the frames inside the cross-fade
        uint32_t inside = 0;          // frames of this block inside the cross-fade
        if (fading) {
            tail_parts(f, &d_in, &r_in);
            const uint64_t u0 = n - f->fade_start;
            if (u0 < f->fade_frames) inside = static_cast<uint32_t>(std::min<uint64_t>(m, f->fade_frames - u0));
            if (inside > 0) {
                if (f->fading != nullptr)
                    gf_stream_run_block(f->fading, xb, y0, inside);
                else
                    std::memcpy(y0, xb, static_cast<size_t>(inside) * sizeof(double));
                // the cross-fade from the old filter's output y0 to the new one's yb, weighted by the rising half
                // of a raised cosine (generator.h, "Ramps")
                for (uint32_t i = 0; i < inside; ++i) {
                    const double w = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(u0 + i) / f->fade_frames);
                    yb[i] = y0[i] + w * (yb[i] - y0[i]);
                }
            }
            if (inside < m) f->fade_frames = 0;  // the old filter goes back to the command thread at the next block
        }
        const uint64_t end = input_end(s);
        if (n + m > end) {
            uint64_t d_out, r_out;
            tail_parts(f, &d_out, &r_out);
            for (uint32_t i = 0; i < m; ++i) {
                if (n + i < end) continue;
                if (f->cut) {
                    yb[i] = 0.0;
                    continue;
                }
                const uint64_t d = i < inside ? d_in : d_out, r = i < inside ? r_in : r_out;
                const uint64_t after = n + i - end;
                if (after >= d) {
                    if (after - d >= r)
                        yb[i] = 0.0;
                    else
                        yb[i] *= 0.5 + 0.5 * std::cos(kPi * static_cast<double>(after - d) / static_cast<double>(r));
                }
            }
        }
        done += m;
    }
}

double gf_stream_value(GfSource* f, const Source* s, uint64_t n, double x) {
    double y;
    gf_stream_block(f, s, n, 1, &x, &y);
    return y;
}

GfStream* gf_stream_change(GfSource* f, GfStream* s, uint64_t n) {
    if (f->fade_frames != 0 || f->fading != nullptr || f->next != nullptr) {
        // a cross-fade runs (or its old filter is not back yet): this change waits for it; one that waited is dropped
        GfStream* dropped = f->next;
        f->next = s;
        return dropped;
    }
    f->fading = f->stream;  // null: the cross-fade comes from the unfiltered value
    f->stream = s;
    f->fade_start = n;
    f->fade_frames = f->ramp;  // 0: at once
    return nullptr;
}

void gf_stream_promote(GfSource* f, uint64_t n) {
    if (f->fade_frames != 0 || f->fading != nullptr || f->next == nullptr) return;
    f->fading = f->stream;
    f->stream = f->next;
    f->next = nullptr;
    f->fade_start = n;
    f->fade_frames = f->ramp;
}

// ---- command thread -------------------------------------------------------------------------------------------------

GenFilter* gf_filter_copy(const GenFilter* f) {
    if (f == nullptr) return nullptr;
    GenFilter* c = static_cast<GenFilter*>(std::malloc(sizeof(GenFilter)));
    if (c != nullptr) std::memcpy(c, f, sizeof(GenFilter));
    return c;
}

GfStream* gf_stream_new(const GenFilter* f) {
    const uint32_t S = f != nullptr ? f->sections : 0, L = f != nullptr ? f->taps : 0;
    const size_t history = L > 0 ? static_cast<size_t>(L) - 1 + kGfHistoryRoom : 0;
    const size_t bytes = sizeof(GfStream) + sizeof(double) * (7 * static_cast<size_t>(S) + L + history);
    GfStream* s = static_cast<GfStream*>(std::calloc(1, bytes));  // the state starts at zero
    if (s == nullptr) return nullptr;
    double* p = reinterpret_cast<double*>(s + 1);
    s->sections = S;
    s->parallel = f != nullptr ? f->parallel : 0;
    s->taps = L;
    s->sos = p;
    s->state = p + 5 * static_cast<size_t>(S);
    s->fir = s->state + 2 * static_cast<size_t>(S);
    s->lin = s->fir + L;
    s->wpos = L > 0 ? L - 1 : 0;  // the history before the first input: zeros
    for (uint32_t j = 0; j < S; ++j) std::memcpy(s->sos + 5 * j, f->sos[j], 5 * sizeof(double));
    if (L > 0) std::memcpy(s->fir, f->fir, L * sizeof(double));
    return s;
}

void gf_source_free(GfSource* f) {
    std::free(f->steps);
    std::free(f->stream);
    std::free(f->fading);
    std::free(f->next);
    f->steps = nullptr;
    f->stream = f->fading = f->next = nullptr;
}

// A wave becomes the harmonic mode of a table: C_k H(k f) for every harmonic below 0.45 fs, which harmonic_value plays
// with its fade above 0.40 fs; the tone state (start phase, coherence) stays the wave's.
static const char* prepare_wave(const GenFilter* f, Source* s) {
    const uint64_t step = s->tone.step;
    const double fc = static_cast<double>(step) / kTwoTo64;
    if (!(fc > 0.0)) return nullptr;
    // 0.45 fs: the top of the harmonic playback band (generator.cpp, counted_at; plan Section 31, after Eq. 88)
    const double kmax = 0.45 / fc;  // as harmonic_value limits it
    // and at most the kMaxCycleHarmonics harmonic_value plays a frame, capped in double before the conversion: a very
    // low frequency would otherwise ask for harmonics never played, gigabytes of them, or overflow 32 bits
    // (performance_review.md, "Suggested optimizations", C13)
    const uint32_t K = kmax < 1.0 ? 0u : kmax >= kMaxCycleHarmonics ? kMaxCycleHarmonics : static_cast<uint32_t>(kmax);
    double* c = static_cast<double*>(std::malloc(2 * (static_cast<size_t>(K) + 1) * sizeof(double)));
    if (c == nullptr) return "no memory for the filter";
    const uint64_t D = static_cast<uint64_t>(s->duty * kTwoTo64);  // the edge the band-limited wave uses
    gf_wave_harmonics(s->shape, s->amplitude, s->duty, D, K, c);
    for (uint32_t k = 1; k <= K; ++k) {
        double hr, hi;
        gf_response_step(f, static_cast<uint64_t>(k) * step, &hr, &hi);
        cmul(&c[2 * (k - 1)], &c[2 * (k - 1) + 1], hr, hi);
    }
    s->kind = SRC_TABLE;
    s->table_play = TABLE_HARMONIC;
    s->coef = c;
    s->n_coef = K;
    s->amplitude = 1.0;  // the harmonics carry it
    return nullptr;
}

const char* gf_wave_harmonic(const GenFilter* f, Source* s) {
    if (s->kind != SRC_WAVE) return nullptr;
    return prepare_wave(f, s);
}

// A table played frame by frame: one period filtered circularly in double (Eq. 90), with the amplitude, rounded once.
static const char* prepare_native(const GenFilter* f, Source* s) {
    const uint32_t L = s->table_len;
    double* in = static_cast<double*>(std::calloc(L, sizeof(double)));
    double* out = static_cast<double*>(std::malloc(static_cast<size_t>(L) * sizeof(double)));
    bool ok = in != nullptr && out != nullptr;
    if (ok) {
        for (uint32_t m = 0; m < L; ++m) in[m] = s->amplitude * static_cast<double>(s->table[m]);
        ok = gf_filter_periodic(f, in, L, out);
    }
    if (ok)
        for (uint32_t m = 0; m < L; ++m) s->table[m] = static_cast<float>(out[m]);
    std::free(in);
    std::free(out);
    if (!ok) return "no memory for the filter";
    s->amplitude = 1.0;  // the table carries it, so the output is rounded once
    return nullptr;
}

// A table played by phase: its harmonics (from the table when it is interpolated) times H(k f), played by harmonic
// synthesis. Harmonics above 0.45 fs at the table's frequency are never played and are left at zero.
static const char* prepare_phase_table(const GenFilter* f, Source* s) {
    const uint32_t L = s->table_len;
    if (s->table_play != TABLE_HARMONIC) {
        const uint32_t K = (L - 1) / 2;
        double* c = static_cast<double*>(std::calloc(2 * (static_cast<size_t>(K) + 1), sizeof(double)));
        double* in = static_cast<double*>(std::malloc(static_cast<size_t>(L) * sizeof(double)));
        double* work = static_cast<double*>(std::malloc(static_cast<size_t>(L) * sizeof(double)));
        double* X = static_cast<double*>(std::malloc((static_cast<size_t>(L) + 2) * sizeof(double)));
        FftRealD* p = fft_reald_create(L);
        bool ok = c && in && work && X && p;
        if (ok) {
            for (uint32_t m = 0; m < L; ++m) in[m] = s->table[m];
            ok = fft_reald_forward(p, in, X, work) == 0;
        }
        if (ok)
            for (uint32_t k = 1; k <= K; ++k) {  // as gen_add_table makes them (the mean is left out)
                c[2 * (k - 1)] = 2.0 * X[2 * k] / L;
                c[2 * (k - 1) + 1] = 2.0 * X[2 * k + 1] / L;
            }
        fft_reald_destroy(p);
        std::free(in);
        std::free(work);
        std::free(X);
        if (!ok) {
            std::free(c);
            return "no memory for the filter";
        }
        std::free(s->coef);
        s->coef = c;
        s->n_coef = K;
        s->table_play = TABLE_HARMONIC;
    }
    const uint64_t step = s->tone.step;
    const double fc = static_cast<double>(step) / kTwoTo64;
    const double kmax = fc > 0.0 ? 0.45 / fc : 0.0;
    if (s->n_coef > kMaxCycleHarmonics) s->n_coef = kMaxCycleHarmonics;  // never played beyond it (C13)
    for (uint32_t k = 1; k <= s->n_coef; ++k) {
        double* c = &s->coef[2 * (k - 1)];
        if (static_cast<double>(k) > kmax) {
            c[0] = c[1] = 0.0;
            continue;
        }
        double hr, hi;
        gf_response_step(f, static_cast<uint64_t>(k) * step, &hr, &hi);
        cmul(&c[0], &c[1], hr, hi);
    }
    return nullptr;
}

// A stepped sine: |H(f_k)| and arg H(f_k) per step, then the pilot burst (its fade times the uniform noise of rms
// 1 / sqrt 3, as gen_render plays it) filtered as a periodic sequence of its own length, so that it starts and ends
// within its frames.
static const char* prepare_steps(const GenFilter* f, Source* s) {
    const StepSchedule* st = s->steps;
    const uint32_t n = st->n;
    const uint64_t pilot = st->pilot;
    double* a = static_cast<double*>(std::malloc((2 * static_cast<size_t>(n) + pilot + 1) * sizeof(double)));
    double* x = pilot > 0 ? static_cast<double*>(std::malloc(pilot * sizeof(double))) : nullptr;
    if (a == nullptr || (pilot > 0 && x == nullptr)) {
        std::free(a);
        std::free(x);
        return "no memory for the filter";
    }
    for (uint32_t k = 0; k < n; ++k) respond(f, st->step[k], &a[2 * k], &a[2 * k + 1]);
    bool ok = true;
    if (pilot > 0) {
        for (uint64_t rel = 0; rel < pilot; ++rel) {
            const uint64_t edge = rel < pilot - 1 - rel ? rel : pilot - 1 - rel;
            const double fade =
                edge < st->ramp ? 0.5 - 0.5 * std::cos(kPi * static_cast<double>(edge) / st->ramp) : 1.0;
            x[rel] = fade * gen_noise_value(s, rel) / std::sqrt(3.0);
        }
        // filtered circularly over its own length, so that the filtered pilot is still exactly `pilot` frames long
        // (its filtered tail wraps onto its start instead of running past its end); the raised-cosine edges make the
        // wrapped part small
        ok = gf_filter_periodic(f, x, static_cast<uint32_t>(pilot), a + 2 * static_cast<size_t>(n));
    }
    std::free(x);
    if (!ok) {
        std::free(a);
        return "no memory for the filter";
    }
    s->gf.steps = a;
    s->gf.n_steps = n;
    return nullptr;
}

const char* gf_prepare(const GenFilter* f, Source* s, uint32_t ramp) {
    s->gf.ramp = ramp;
    if (f == nullptr) return nullptr;
    switch (s->kind) {
    case SRC_DC:
        s->gf.exact = 1;
        respond(f, 0, &s->gf.mag1, &s->gf.arg_target);
        s->gf.arg1 = s->gf.arg_target;
        return nullptr;
    case SRC_WAVE: return prepare_wave(f, s);
    case SRC_TABLE: return s->table_play == TABLE_NATIVE ? prepare_native(f, s) : prepare_phase_table(f, s);
    case SRC_STEPPED_SINE: return prepare_steps(f, s);
    case SRC_TONE: return nullptr;  // tones are given the render thread's copy when they start (gen_commands.cpp)
    default: break;
    }
    if (!gf_streaming_kind(s->kind)) return nullptr;
    return gf_prepare_stream(f, s, ramp);
}

const char* gf_prepare_stream(const GenFilter* f, Source* s, uint32_t ramp) {
    s->gf.ramp = ramp;
    if (f == nullptr) return nullptr;
    if (f->taps > kGfMaxStreamTaps) return "streaming kind: over 1023 taps";
    s->gf.stream = gf_stream_new(f);
    return s->gf.stream != nullptr ? nullptr : "no memory for the filter";
}

// ---- the command thread's filters -----------------------------------------------------------------------------------

static void stage_clear(GfStage* st) {
    st->load = -1;
    st->sections = 0;
    std::memset(st->taps, 0, sizeof(st->taps));
}

bool gf_bank_init(GfBank* b) {
    std::memset(b, 0, sizeof(*b));
    b->stage = static_cast<GfStage*>(std::calloc(kGfSlots, sizeof(GfStage)));
    b->request = static_cast<SourceRequest*>(std::calloc(kGfSlots, sizeof(SourceRequest)));
    if (b->stage == nullptr || b->request == nullptr) {
        gf_bank_free(b);
        return false;
    }
    for (uint32_t f = 0; f < kGfSlots; ++f) stage_clear(&b->stage[f]);
    return true;
}

void gf_bank_free(GfBank* b) {
    for (GenFilter*& f : b->filter) {
        std::free(f);
        f = nullptr;
    }
    for (float*& t : b->arb_table) {
        std::free(t);
        t = nullptr;
    }
    std::free(b->stage);
    std::free(b->request);
    b->stage = nullptr;
    b->request = nullptr;
}

void gf_bank_reset(GfBank* b, double fs, uint32_t ramp) {
    for (GenFilter*& f : b->filter) {
        std::free(f);
        f = nullptr;
    }
    for (float*& t : b->arb_table) {
        std::free(t);
        t = nullptr;
    }
    for (uint32_t f = 0; f < kGfSlots; ++f) {
        if (b->stage != nullptr) stage_clear(&b->stage[f]);
        b->active[f] = 0;
        b->harmonic[f] = 0;
        b->posted[f] = 0;
        b->burst_period[f] = b->burst_on[f] = 0;
    }
    b->fs = fs;
    b->ramp = ramp;
}

const char* gf_bank_load_section(GfBank* b, uint32_t f, int64_t index, int64_t load, const double* c) {
    if (f >= kGfSlots) return "filter slot out of range";
    if (index < 0 || index >= static_cast<int64_t>(kGfMaxSections)) return "section index out of range";
    GfStage* st = &b->stage[f];
    if (load != st->load) {  // a new load number starts the staging afresh
        stage_clear(st);
        st->load = load;
    }
    std::memcpy(st->sos[index], c, 5 * sizeof(double));
    st->sections |= uint64_t{1} << index;
    return nullptr;
}

const char* gf_bank_load_taps(GfBank* b, uint32_t f, int64_t first, int64_t load, const double* t) {
    if (f >= kGfSlots) return "filter slot out of range";
    if (first < 0) return "tap index out of range";
    GfStage* st = &b->stage[f];
    if (load != st->load) {
        stage_clear(st);
        st->load = load;
    }
    for (int64_t i = 0; i < 8; ++i) {
        const int64_t m = first + i;
        if (m >= static_cast<int64_t>(kGfMaxTaps)) break;  // beyond any FIR's length: ignored
        st->fir[m] = t[i];
        st->taps[m / 64] |= uint64_t{1} << (m % 64);
    }
    return nullptr;
}

// What plays in slot f as far as the command thread knows: the kind of the last request started there (code 40),
// while it is not switched off and, once the render thread has taken it, while the render thread reports the slot
// playing (a sweep that ran once ends by itself). 0: nothing, or a tone slot, or the FRA's slot.
static uint32_t playing_kind(const GfBank* b, const GenCommandQueue* q, uint32_t f) {
    if (f < kGfSourceSlot0 || f >= kGfFraSlot || !b->active[f]) return 0;
    const bool taken = q->tail.load(std::memory_order_acquire) >= b->posted[f];
    if (taken && !((q->slot_playing.load(std::memory_order_relaxed) >> (f - kGfSourceSlot0)) & 1u)) return 0;
    return b->request[f].kind;
}

static bool rebuilt_kind(uint32_t k) {
    return k == SRK_WAVE || k == SRK_PERIODIC_NOISE || k == SRK_MULTITONE || k == SRK_MLS || k == SRK_TABLE;
}

static bool streamed_kind(uint32_t k) {
    return k == SRK_WHITE_NOISE || k == SRK_PINK_NOISE || k == SRK_SWEEP || k == SRK_PASS || k == SRK_CONTROL;
}

// Set slot f's filter to nf (owned; null: none) and apply it to what plays there.
static const char* set_filter(GfBank* b, GenCommandQueue* q, Generator* staging, uint32_t f, GenFilter* nf,
                              bool rebuild, int* code) {
    const uint32_t kind = playing_kind(b, q, f);
    if (nf != nullptr && streamed_kind(kind) && nf->taps > kGfMaxStreamTaps) {
        std::free(nf);
        return "streaming kind: over 1023 taps";
    }
    GenFilter* rf = gf_filter_copy(nf);  // the render thread's copy
    GfStream* stream = streamed_kind(kind) ? gf_stream_new(nf) : nullptr;
    Source src;
    std::memset(&src, 0, sizeof(src));
    bool rebuilt = false;
    const char* why = nullptr;
    if ((nf != nullptr && rf == nullptr) || (streamed_kind(kind) && stream == nullptr)) why = "no memory for the filter";
    if (why == nullptr && rebuild && rebuilt_kind(kind)) {
        // built again from its request with the new filter, to replace the playing one frame for frame in phase
        double info = 0.0;
        if (!gen_commands_build(staging, &b->request[f], b->ramp, &src, &info, &why)) {
            if (why == nullptr || why[0] == 0) why = "source could not be built";
        } else {
            src.burst_period = b->burst_period[f];
            src.burst_on = b->burst_on[f];
            why = gf_prepare(nf, &src, b->ramp);
            if (why == nullptr && b->harmonic[f]) why = gf_wave_harmonic(nullptr, &src);  // modulated (gen_mod.h)
            if (why != nullptr) gen_source_release(&src);
            rebuilt = why == nullptr;
        }
    }
    const uint64_t head = q->head.load(std::memory_order_relaxed);
    const uint64_t room = kGenQueue - (head - q->tail.load(std::memory_order_acquire));
    if (why == nullptr && room < (rebuilt ? 2u : 1u)) {
        *code = 4;
        why = "output queue full";
    }
    if (why != nullptr) {
        if (rebuilt) gen_source_release(&src);
        std::free(rf);
        std::free(stream);
        std::free(nf);
        return why;
    }
    GenCommand c = {};
    c.kind = GC_FILTER_SET;
    c.tone = f;
    c.filter = rf;
    c.stream = stream;
    gen_commands_post(q, &c);  // room was checked; only this thread posts
    if (rebuilt) {
        GenCommand s = {};
        s.kind = GC_SOURCE_SET;
        s.tone = f - kGfSourceSlot0;
        s.source = src;
        gen_commands_post(q, &s);
        b->posted[f] = q->head.load(std::memory_order_relaxed);
    }
    std::free(b->filter[f]);
    b->filter[f] = nf;
    return nullptr;
}

const char* gf_bank_apply(GfBank* b, GenCommandQueue* q, Generator* staging, uint32_t f, double fs_designed,
                          int64_t S, int64_t load, int64_t P, int64_t L, bool fra_runs, bool rebuild, int* code) {
    *code = 3;
    if (f >= kGfSlots) {
        *code = 2;
        return "filter slot out of range";
    }
    if (S < 0 || S > static_cast<int64_t>(kGfMaxSections)) return "sections: 0 to 48";
    if (P < 0 || P > static_cast<int64_t>(kGfMaxParallel)) return "parallel sections: 0 to 8";
    if (P > S) return "more parallel than sections";
    if (L < 0 || L > static_cast<int64_t>(kGfMaxTaps)) return "taps: 0 to 4095";  // any length (plan Section 64)
    // A filter's coefficients hold for the rate they were designed for; a rate within half a hertz of the output's is
    // accepted (sample rates are whole numbers of hertz, so any two different rates differ by at least 1 Hz), and the
    // negated comparison also refuses a NaN.
    if (!(std::fabs(fs_designed - b->fs) < 0.5)) return "designed for another rate";
    const GfStage* st = &b->stage[f];
    if (S > 0 || L > 0) {
        bool staged = load == st->load;
        // the bit mask of sections 0 .. S - 1; S >= 64 is guarded because a shift by 64 bits is undefined, though
        // S <= 48 here
        const uint64_t need = S >= 64 ? ~uint64_t{0} : (uint64_t{1} << S) - 1u;
        staged = staged && (st->sections & need) == need;
        for (int64_t m = 0; staged && m < L; ++m) staged = (st->taps[m / 64] >> (m % 64)) & 1u;
        if (!staged) return "not all staged under this load";
    }
    // a section is stable when both poles lie strictly inside the unit circle (largest pole modulus below 1, from
    // input_filter.h's filter_section_pole, which returns 2 for a non-finite coefficient, so that is refused too)
    for (int64_t j = 0; j < S; ++j)
        if (!(filter_section_pole(st->sos[j]) < 1.0)) return "section not finite or stable";
    for (int64_t m = 0; m < L; ++m)
        if (!std::isfinite(st->fir[m])) return "an FIR tap is not finite";
    if (f == kGfFraSlot && fra_runs) return "the FRA runs in this slot";
    GenFilter* nf = static_cast<GenFilter*>(std::calloc(1, sizeof(GenFilter)));
    if (nf == nullptr) return "no memory for the filter";
    nf->sections = static_cast<uint32_t>(S);
    nf->parallel = static_cast<uint32_t>(P);
    nf->taps = static_cast<uint32_t>(L);
    nf->fs = fs_designed;
    std::memcpy(nf->sos, st->sos, sizeof(double) * 5 * static_cast<size_t>(S));
    std::memcpy(nf->fir, st->fir, sizeof(double) * static_cast<size_t>(L));
    return set_filter(b, q, staging, f, nf, rebuild, code);
}

const char* gf_bank_off(GfBank* b, GenCommandQueue* q, Generator* staging, uint32_t f, bool fra_runs, bool rebuild,
                        int* code) {
    *code = 3;
    if (f >= kGfSlots) {
        *code = 2;
        return "filter slot out of range";
    }
    if (b->filter[f] == nullptr) return nullptr;  // nothing to remove
    if (f == kGfFraSlot && fra_runs) return "the FRA runs in this slot";
    return set_filter(b, q, staging, f, nullptr, rebuild, code);
}

uint32_t gf_bank_bits(const GfBank* b) {
    uint32_t bits = 0;
    for (uint32_t f = 0; f < kGfSlots; ++f)
        if (b->filter[f] != nullptr) bits |= 1u << f;
    return bits;
}

const char* gf_bank_prepare(const GfBank* b, uint32_t f, Source* s) {
    if (f >= kGfSlots) return nullptr;
    return gf_prepare(b->filter[f], s, b->ramp);
}

const char* gf_bank_prepare_stream(const GfBank* b, uint32_t f, Source* s) {
    if (f >= kGfSlots) return nullptr;
    return gf_prepare_stream(b->filter[f], s, b->ramp);
}

void gf_bank_started(GfBank* b, uint32_t f, const SourceRequest* r, const GenCommandQueue* q) {
    if (f >= kGfSlots) return;
    std::free(b->arb_table[f]);
    b->arb_table[f] = nullptr;
    b->request[f] = *r;
    if (r->kind == SRK_TABLE && r->table_data != nullptr && r->table_len > 0) {
        float* copy = static_cast<float*>(std::malloc(static_cast<size_t>(r->table_len) * sizeof(float)));
        if (copy != nullptr) {
            std::memcpy(copy, r->table_data, static_cast<size_t>(r->table_len) * sizeof(float));
            b->arb_table[f] = copy;
            b->request[f].table_data = copy;
        } else {
            b->request[f].table_data = nullptr;
            b->request[f].table_len = 0;
        }
    }
    b->active[f] = 1;
    b->posted[f] = q->head.load(std::memory_order_relaxed);
    b->burst_period[f] = b->burst_on[f] = 0;
}

void gf_bank_burst(GfBank* b, uint32_t f, uint64_t period, uint64_t on) {
    if (f >= kGfSlots) return;
    b->burst_period[f] = period;
    b->burst_on[f] = on;
}

void gf_bank_stopped(GfBank* b, uint32_t f) {
    if (f < kGfSlots) {
        b->active[f] = 0;
        std::free(b->arb_table[f]);
        b->arb_table[f] = nullptr;
        if (b->request != nullptr) {
            b->request[f].table_data = nullptr;
            b->request[f].table_len = 0;
        }
    }
}
