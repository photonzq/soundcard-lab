#include "generator.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstring>

#include "fft.h"
#include "harmonic_sum.h"
#include "playback.h"

static const double kPi = 3.14159265358979323846;

// ---- the band-limited step and ramp ---------------------------------------------------------------------------------
//
// h(t): a windowed sinc with cutoff kFc (cycles per frame) and a Kaiser window of half-width kZ frames, normalised to
// unit area. H(t) is its integral and Q(t) the integral of H. A step of height J at time t_e becomes
// naive + J r(n - t_e) with r = H - u, and a change S of slope becomes naive + S q(n - t_e) with
// q = Q - max(t, 0); both corrections vanish beyond kZ frames from the event.
//
// The method. H is the band-limited step, "BLEP" (E. Brandt, "Hard Sync Without Aliasing", Proc. International
// Computer Music Conference (ICMC) 2001, author's copy https://www.cs.cmu.edu/~eli/papers/icmc01-hardsync.pdf:
// Section 4.2, p. 2, the windowed-sinc table with its oversampling factor Omega, number of zero crossings N_z and
// window; Section 6.1, p. 3, where the windowed sinc is integrated in advance into a band-limited step, the BLEP,
// which is placed instead of an impulse; Section 6.3, p. 4, mixing a band-limited step in at each discontinuity, and
// band-limited ramps for
// waveforms whose first derivative jumps, such as the triangle). Brandt prefers a minimum-phase step (MinBLEP) to
// avoid look-ahead; this generator knows every event's time in advance from the 64-bit phase, so it keeps the
// symmetric, linear-phase step, whose correction r = H - u extends kZ frames to both sides of the event.
// Q is the band-limited ramp, "BLAMP", and q = Q - max(t, 0) its residual (F. Esqueda, V. Valimaki and S. Bilbao,
// "Rounding Corners with BLAMP", Proc. 19th Int. Conference on Digital Audio Effects (DAFx-16), Brno, 2016,
// pp. 121-128, Section 2: the ramp r(t) = t u(t), Eq. (2); the BLEP as the integral of the band-limited impulse,
// Eq. (5); the BLAMP as its integral, Eqs. (6) and (7), p. 122; and Fig. 2 with the following paragraph, p. 122:
// the BLAMP residual is the BLAMP minus the trivial ramp, centred at the exact time of each corner, sampled at the
// frames and scaled by the change of slope). Esqueda et al. integrate an ideal sinc
// (their Eqs. 4 to 7); here the sinc is Kaiser-windowed and integrated numerically, so that both residuals have a
// finite length of 2 kZ frames.
//
// For a high dynamic range: kFc = 0.45, kZ = 48 and a Kaiser beta of 14.5 give a passband to about 0.40 fs and a
// stopband from about 0.50 fs at about -140 dB (the Kaiser design rule A = 140 dB: beta = 0.1102 (A - 8.7) = 14.5,
// transition (A - 7.95) / (14.36 * 2 kZ) = 0.096 fs), so a harmonic above fs / 2 folds back at about -140 dB below
// the step's own spectrum. The rule is Kaiser's empirical design formula for the window method:
// beta = 0.1102 (A - 8.7) for A > 50 dB, and the filter order N - 1 = (A - 7.95) / (2.285 Delta_omega) with
// Delta_omega the transition width in rad per sample (SciPy, scipy/signal/_fir_filter_design.py, tag v1.14.1:
// kaiser_beta, lines 36 to 71, the formula on lines 65 and 66; kaiserord, lines 117 to 248, the order on line 246,
// "numtaps = (A - 7.95) / 2.285 / (np.pi * width) + 1" with width a fraction of the Nyquist frequency; BSD-3-Clause;
// both docstrings cite A. V. Oppenheim and R. W. Schafer, "Discrete-Time Signal Processing", pp. 475-476).
// Substitution: Delta_omega = 2 pi Delta_f with Delta_f in cycles per frame, so N - 1 = (A - 7.95) /
// (2.285 * 2 pi * Delta_f) = (A - 7.95) / (14.357 Delta_f). The kernel spans 2 kZ = 96 frames, so N - 1 = 96 and
// Delta_f = (140 - 7.95) / (14.357 * 96) = 0.0958; centred on kFc = 0.45 the band runs from 0.45 - 0.048 = 0.402
// (passband edge) to 0.45 + 0.048 = 0.498 (stopband edge), and beta = 0.1102 * (140 - 8.7) = 14.47, rounded to 14.5.
// The stopband edge lies 0.498 / 0.45 = 1.107 times above the cutoff, the figure gen_mod.h quotes for the stretched
// kernel. The choice of A = 140 dB (with kFc and kZ following from it) is a design choice made "for a high dynamic
// range" (commit 22c2bce7, "Precision for a high dynamic range": "the band-limiting kernel of the waves stops at about
// -140 dB"); it lies 10 dB above the float32 output's -150 dB rounding.
// h, H and Q are tabulated at kO points per frame: H by 4-point Gauss-Legendre quadrature of h over
// each interval, Q by the exact integral of the cubic Hermite interpolant of H, and both are read by cubic Hermite
// interpolation with their known derivatives (H' = h, Q' = H), which keeps the tables' error near 1e-12, far below
// the float32 output. kO = 512 is a design choice (Brandt's Omega, Section 4.2, which he sets to 64 with linear
// interpolation), with the table error of about 1e-12 as its outcome.
static const int kZ = 48;
static const int kO = 512;
static const int kBlepN = 2 * kZ * kO + 1;
static const double kFc = 0.45;
static const double kBeta = 14.5;
static_assert(kZ == kGenEdgeHalfWidth, "the edge kernel's half-width as generator.h states it");
static double s_h[kBlepN];
static double s_H[kBlepN];
static double s_Q[kBlepN];
static bool s_blep_ready = false;

// The modified Bessel function of the first kind and order zero by its power series,
// I_0(x) = sum_{k >= 0} (x^2 / 4)^k / (k!)^2: NIST DLMF, Eq. 10.25.2 (https://dlmf.nist.gov/10.25.E2),
// I_nu(z) = (z/2)^nu sum_k (z^2/4)^k / (k! Gamma(nu + k + 1)), with nu = 0 so that Gamma(k + 1) = k!; the same series
// that Harris prints under the Kaiser-Bessel window (Proc. IEEE 66(1), 1978, Section V-I, Eq. (46a), p. 73). Each
// term follows from the last by the factor q / k^2 with q = x^2 / 4. All terms are positive, so the sum has no
// cancellation; the loop stops once a term falls below 1e-17 of the sum, under half a unit in the last place of a
// double (2^-53 = 1.1e-16), so further terms could not change the result. At the largest argument used, x = 14.5,
// that takes 29 terms; the cap of 500 is only a guard against a non-terminating loop and is never reached for the
// arguments here.
static double bessel_i0(double x) {
    double sum = 1.0, term = 1.0, q = 0.25 * x * x;
    for (int k = 1; k < 500; ++k) {
        term *= q / (static_cast<double>(k) * k);
        sum += term;
        if (term < 1e-17 * sum) break;
    }
    return sum;
}

// h(t) before normalisation: the ideal low-pass of cutoff kFc cycles per frame, 2 kFc sinc(2 kFc t) with
// sinc(x) = sin(pi x) / (pi x) (unit area, its spectrum 1 below kFc and 0 above), times the Kaiser window
// w(t) = I_0(beta sqrt(1 - (t / kZ)^2)) / I_0(beta) on |t| < kZ. The window is Kaiser's (Harris, 1978, Section V-I,
// Eq. (46a), p. 73, with his N / 2 = kZ and pi alpha = beta; SciPy, scipy/signal/windows/_windows.py, tag v1.14.1,
// kaiser, definition in the docstring on lines 1143 and 1144 and code on lines 1228 and 1229, BSD-3-Clause). i0b is
// I_0(beta), passed in so that it is computed once. The window makes the truncated sinc's area slightly different
// from 1, which blep_init corrects by dividing by the computed area.
static double kernel(double t, double i0b) {
    if (t <= -kZ || t >= kZ) return 0.0;
    double x = 2.0 * kFc * t;
    double sinc = (x == 0.0) ? 1.0 : std::sin(kPi * x) / (kPi * x);
    double r = t / kZ, arg = 1.0 - r * r;
    return 2.0 * kFc * sinc * bessel_i0(kBeta * std::sqrt(arg > 0.0 ? arg : 0.0)) / i0b;
}

static void blep_init() {
    if (s_blep_ready) return;
    const double i0b = bessel_i0(kBeta), d = 1.0 / kO;
    // 4-point Gauss-Legendre quadrature on [-1, 1] (exact for polynomials up to degree 7), computed once in blep_init()
    // from the closed-form roots of the Legendre polynomial P_4(x) = (35 x^4 - 30 x^2 + 3) / 8 = 0:
    //   x_i = +/- sqrt((15 +/- 2*sqrt(30)) / 35),
    //   w_i = 2 / ((1 - x_i^2) * [P_4'(x_i)]^2) = (18 -/+ sqrt(30)) / 36.
    // References: M. Abramowitz & I. A. Stegun (eds.), Handbook of Mathematical Functions (NBS AMS 55, 1964),
    // formula 25.4.29 (p. 887, which gives these weights) and Table 25.4 (from p. 916); NIST DLMF §3.5(v) "Gauss
    // Quadrature", Eq. 3.5.21, https://dlmf.nist.gov/3.5#v ; open-source equivalent: SciPy
    // `scipy.special.roots_legendre(4)`
    // (https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.roots_legendre.html).
    // Each closed form rounds to the double nearest the exact value except w_in, one unit in the last place above it;
    // the literals these replaced were each within one unit as well (framework_plan.md, Section 167).
    const double r30 = std::sqrt(30.0);
    const double x_in = std::sqrt((15.0 - 2.0 * r30) / 35.0);
    const double x_out = std::sqrt((15.0 + 2.0 * r30) / 35.0);
    const double w_in = (18.0 + r30) / 36.0;
    const double w_out = (18.0 - r30) / 36.0;
    const double gx[4] = {-x_out, -x_in, x_in, x_out};
    const double gw[4] = {w_out, w_in, w_in, w_out};
    for (int j = 0; j < kBlepN; ++j) s_h[j] = kernel(-kZ + j * d, i0b);
    s_H[0] = 0.0;
    for (int j = 1; j < kBlepN; ++j) {
        const double mid = -kZ + (j - 0.5) * d;
        double acc = 0.0;
        for (int g = 0; g < 4; ++g) acc += gw[g] * kernel(mid + 0.5 * d * gx[g], i0b);
        s_H[j] = s_H[j - 1] + 0.5 * d * acc;
    }
    const double area = s_H[kBlepN - 1];
    for (int j = 0; j < kBlepN; ++j) {
        s_h[j] /= area;
        s_H[j] /= area;
    }
    // Q(t_j) = Q(t_{j-1}) + integral of H over [t_{j-1}, t_j]. H between two nodes is taken as its cubic Hermite
    // interpolant p (the same one hermite() reads), fixed by p(0) = H0, p(d) = H1, p'(0) = h0, p'(d) = h1 with H' = h.
    // Its integral is exact: integral_0^d p = d (H0 + H1) / 2 + d^2 (h0 - h1) / 12. (Derivation: write p in the
    // Hermite basis of hermite() below with u = x / d; the basis functions integrate over u in [0, 1] to 1/2, 1/12,
    // 1/2 and -1/12, each derivative term carrying a factor d, and dx = d du gives the factors d and d^2.) This is the
    // trapezoidal rule with its end correction, the first term of the Euler-Maclaurin formula, and it is exact for
    // any cubic, so Q inherits the accuracy of H's interpolant rather than adding a quadrature error of its own.
    s_Q[0] = 0.0;
    for (int j = 1; j < kBlepN; ++j)  // the integral of the cubic Hermite interpolant of H over the interval
        s_Q[j] = s_Q[j - 1] + 0.5 * d * (s_H[j - 1] + s_H[j]) + d * d / 12.0 * (s_h[j - 1] - s_h[j]);
    s_blep_ready = true;
}

// Cubic Hermite interpolation of a table f with derivative table df (per frame) at t.
// With u in [0, 1) the position between nodes j and j + 1 and d = 1 / kO the node spacing in frames, the cubic that
// matches the values f_j, f_{j+1} and the slopes df_j, df_{j+1} at both ends is
// p(u) = (2u^3 - 3u^2 + 1) f_j + (u^3 - 2u^2 + u) d df_j + (-2u^3 + 3u^2) f_{j+1} + (u^3 - u^2) d df_{j+1}:
// each basis polynomial is 1 (or has slope 1) at one end condition and 0 at the other three, which can be checked by
// evaluating it and its derivative at u = 0 and u = 1; the slopes are multiplied by d because the derivative tables
// are per frame while u runs over one node interval. Because the exact derivatives are known (H' = h, Q' = H), this
// interpolant errs only at fourth order in d, far less than linear interpolation would.
static inline double hermite(const double* f, const double* df, double t) {
    double x = (t + kZ) * kO;
    int j = static_cast<int>(x);
    if (j >= kBlepN - 1) return f[kBlepN - 1];
    const double u = x - j, d = 1.0 / kO;
    const double u2 = u * u, u3 = u2 * u;
    return (2 * u3 - 3 * u2 + 1) * f[j] + (u3 - 2 * u2 + u) * d * df[j] + (-2 * u3 + 3 * u2) * f[j + 1] +
           (u3 - u2) * d * df[j + 1];
}

static inline double blep_r(double t) {
    if (t <= -kZ || t >= kZ) return 0.0;
    return hermite(s_H, s_h, t) - (t >= 0.0 ? 1.0 : 0.0);
}

static inline double blep_q(double t) {
    if (t <= -kZ || t >= kZ) return 0.0;
    return hermite(s_Q, s_H, t) - (t > 0.0 ? t : 0.0);
}

double gen_blep_residual(double t) {
    blep_init();
    return blep_r(t);
}

double gen_blep_ramp_residual(double t) {
    blep_init();
    return blep_q(t);
}

// ---- set-up ---------------------------------------------------------------------------------------------------------

void gen_init(Generator* g, uint32_t channels, uint32_t sample_rate) {
    std::memset(g, 0, sizeof(*g));
    g->channels = channels;
    g->sample_rate = sample_rate;
    cos_table_init(&g->table);
    blep_init();
}

void gen_free(Generator* g) {
    for (uint32_t i = 0; i < g->n_sources; ++i) {
        if (g->src[i].kind == SRC_STREAM && g->src[i].play != nullptr)  // the view loses its user (playback.h)
            g->src[i].play->users.fetch_sub(1, std::memory_order_acq_rel);
        g->src[i].play = nullptr;
        std::free(g->src[i].steps);
        std::free(g->src[i].table);
        std::free(g->src[i].coef);
        gf_source_free(&g->src[i].gf);
    }
    g->n_sources = 0;
    gen_mod_detach(g);
}

static Source* new_source(Generator* g, SourceKind kind, uint32_t mask, double amplitude, uint64_t start,
                          uint64_t stop, uint32_t ramp) {
    if (g->n_sources >= kMaxSources) return nullptr;
    Source* s = &g->src[g->n_sources];
    std::memset(s, 0, sizeof(*s));
    s->kind = kind;
    s->channel_mask = mask;
    s->amplitude = amplitude;
    s->start_index = start;
    s->stop_index = stop;
    s->ramp_frames = ramp;
    s->slot = kNoSlot;  // gen_commands.cpp gives a row's sources their row
    return s;
}

// 64-bit phase of an angle in radians (2^64 = one cycle).
// cycles - floor(cycles) reduces the angle to [0, 1) of a cycle for either sign, and the product with 2^64 (exact
// scaling) is truncated to the integer phase. The reduction is exact in double, but the conversion of the angle to
// cycles carries the double's relative precision of the input angle: an angle of 1000 rad keeps about 2^-53 * 159
// cycles = 1.8e-14 of a cycle. One edge: a negative angle smaller in magnitude than about 2^-54 cycles gives
// cycles - floor(cycles) = 1 - tiny, which rounds to exactly 1.0, and 1.0 * 2^64 does not fit uint64_t (an
// out-of-range conversion, undefined behaviour); gen_mod_phase64 in gen_mod.h avoids this by rounding to a signed
// value instead. Here the fraction is taken as 0 unless it lies in [0, 1), so that such an angle, and a NaN or
// infinite one, gives phase 0 (the test is written so that a NaN fails it).
static uint64_t phase_of(double rad) {
    double cycles = rad / (2.0 * kPi);
    cycles -= std::floor(cycles);
    if (!(cycles >= 0.0 && cycles < 1.0)) cycles = 0.0;
    return static_cast<uint64_t>(cycles * kTwoTo64);
}

static void tone_init(ToneState* t, uint64_t index0, double phase_rad, double freq_hz, uint32_t fs) {
    std::memset(t, 0, sizeof(*t));
    t->index0 = index0;
    t->phase0 = phase_of(phase_rad);
    t->step = nco_step(freq_hz, fs);
}

int gen_add_tone(Generator* g, uint32_t channel_mask, double freq_hz, double amplitude, double phase_rad,
                 uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames) {
    Source* s = new_source(g, SRC_TONE, channel_mask, amplitude, start_index, stop_index, ramp_frames);
    if (!s) return -1;
    tone_init(&s->tone, start_index, phase_rad, freq_hz, g->sample_rate);
    return static_cast<int>(g->n_sources++);
}

// A stepped sine with each step's dwell from `dwells`, or `one` for every step where it is null.
static int add_stepped_sine(Generator* g, uint32_t channel_mask, const double* freqs, const uint64_t* dwells,
                            uint64_t one, uint32_t n, double amplitude, uint64_t settle, uint64_t ramp, uint64_t gap,
                            uint64_t start_index) {
    if (n == 0 || settle < ramp) return -1;
    Source* s = new_source(g, SRC_STEPPED_SINE, channel_mask, amplitude, start_index, UINT64_MAX, 0);
    if (!s) return -1;
    // any number of steps: the frequencies, phase steps, dwells and starts follow the schedule in one allocation, freed
    // with it
    const size_t bytes = sizeof(StepSchedule) + static_cast<size_t>(n) * (sizeof(double) + 2 * sizeof(uint64_t)) +
                         (static_cast<size_t>(n) + 1) * sizeof(uint64_t);
    s->steps = static_cast<StepSchedule*>(std::calloc(1, bytes));
    if (!s->steps) return -1;
    StepSchedule* st = s->steps;
    st->freq = reinterpret_cast<double*>(st + 1);
    st->step = reinterpret_cast<uint64_t*>(st->freq + n);
    st->dwell = st->step + n;
    st->begin = st->dwell + n;
    st->n = n;
    st->begin[0] = 0;
    for (uint32_t k = 0; k < n; ++k) {
        st->freq[k] = freqs[k];
        st->step[k] = nco_step(freqs[k], g->sample_rate);
        st->dwell[k] = dwells != nullptr ? dwells[k] : one;
        st->begin[k + 1] = st->begin[k] + settle + st->dwell[k] + ramp + gap;
    }
    st->settle = settle;
    st->ramp = ramp;
    st->gap = gap;
    return static_cast<int>(g->n_sources++);
}

int gen_add_stepped_sine(Generator* g, uint32_t channel_mask, const double* freqs, uint32_t n, double amplitude,
                         uint64_t settle, uint64_t dwell, uint64_t ramp, uint64_t gap, uint64_t start_index) {
    return add_stepped_sine(g, channel_mask, freqs, nullptr, dwell, n, amplitude, settle, ramp, gap, start_index);
}

int gen_add_stepped_sine_dwells(Generator* g, uint32_t channel_mask, const double* freqs, const uint64_t* dwells,
                                uint32_t n, double amplitude, uint64_t settle, uint64_t ramp, uint64_t gap,
                                uint64_t start_index) {
    if (dwells == nullptr) return -1;
    return add_stepped_sine(g, channel_mask, freqs, dwells, 0, n, amplitude, settle, ramp, gap, start_index);
}

uint32_t gen_step_at(const StepSchedule* st, uint64_t rel) {
    const uint64_t* b = st->begin;
    if (rel >= b[st->n]) return st->n;
    // the last start at or before rel: begin rises with k, and begin[0] = 0 <= rel
    return static_cast<uint32_t>(std::upper_bound(b, b + st->n + 1, rel) - b - 1);
}

int gen_add_pilot(Generator* g, uint32_t channel_mask, double amplitude, uint64_t pilot, uint64_t ramp, uint64_t gap,
                  uint64_t start_index) {
    if (pilot < 2 * ramp + 2) return -1;
    Source* s = new_source(g, SRC_STEPPED_SINE, channel_mask, amplitude, start_index, UINT64_MAX, 0);
    if (!s) return -1;
    // the schedule and its one start, begin[0] = 0, in one allocation
    s->steps = static_cast<StepSchedule*>(std::calloc(1, sizeof(StepSchedule) + sizeof(uint64_t)));
    if (!s->steps) return -1;
    StepSchedule* st = s->steps;
    st->n = 0;  // no steps: the renderer finds every frame after the prelude beyond the last step, and plays silence
    st->freq = nullptr;
    st->step = nullptr;
    st->dwell = nullptr;
    st->begin = reinterpret_cast<uint64_t*>(st + 1);
    st->settle = ramp;
    st->ramp = ramp;
    st->gap = gap;
    st->pilot = pilot;
    st->prelude = pilot + gap;
    return static_cast<int>(g->n_sources++);
}

int gen_add_noise(Generator* g, uint32_t channel_mask, double rms, uint64_t seed, bool gaussian, uint64_t start_index,
                  uint64_t stop_index, uint32_t ramp_frames) {
    Source* s = new_source(g, SRC_NOISE, channel_mask, rms, start_index, stop_index, ramp_frames);
    if (!s) return -1;
    s->seed = seed;
    s->gaussian = gaussian ? 1u : 0u;
    return static_cast<int>(g->n_sources++);
}

int gen_add_pink(Generator* g, uint32_t channel_mask, double rms, uint64_t seed, uint64_t start_index,
                 uint64_t stop_index, uint32_t ramp_frames) {
    Source* s = new_source(g, SRC_PINK, channel_mask, rms, start_index, stop_index, ramp_frames);
    if (!s) return -1;
    s->seed = seed;
    return static_cast<int>(g->n_sources++);
}

int gen_add_wave(Generator* g, uint32_t channel_mask, WaveShape shape, double freq_hz, double amplitude, double duty,
                 double phase_rad, uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames) {
    if (!(duty > 0.0 && duty < 1.0) || shape > WAVE_SAWTOOTH || !(freq_hz > 0.0)) return -1;
    Source* s = new_source(g, SRC_WAVE, channel_mask, amplitude, start_index, stop_index, ramp_frames);
    if (!s) return -1;
    s->shape = shape;
    s->duty = duty;
    tone_init(&s->tone, start_index, phase_rad, freq_hz, g->sample_rate);
    return static_cast<int>(g->n_sources++);
}

int gen_add_dc(Generator* g, uint32_t channel_mask, double value, uint64_t start_index, uint64_t stop_index,
               uint32_t ramp_frames) {
    Source* s = new_source(g, SRC_DC, channel_mask, value, start_index, stop_index, ramp_frames);
    if (!s) return -1;
    return static_cast<int>(g->n_sources++);
}

int gen_add_pass(Generator* g, uint32_t channel_mask, uint32_t input, uint32_t ring, double gain, uint64_t start_index,
                 uint64_t stop_index, uint32_t ramp_frames) {
    if (ring > PASS_RAW) return -1;
    Source* s = new_source(g, SRC_PASS, channel_mask, gain, start_index, stop_index, ramp_frames);
    if (!s) return -1;
    s->pass_input = input;
    s->pass_ring = ring;
    return static_cast<int>(g->n_sources++);
}

int gen_add_stream(Generator* g, PlaybackView* play, uint32_t channel_mask, double amplitude, uint64_t start_index,
                   uint64_t stop_index, uint32_t ramp_frames) {
    if (play == nullptr || play->hdr == nullptr) return -1;
    const uint32_t C = play->ring.channels;
    if (C == 0 || C > kPlaybackMaxChannels) return -1;
    Source* s = new_source(g, SRC_STREAM, channel_mask, amplitude, start_index, stop_index, ramp_frames);
    if (!s) return -1;
    s->play = play;
    for (uint32_t c = 0; c < C; ++c) {  // the routing and the gains as they stand at the start: no fade
        s->play_out[c] = playback_mask(play->hdr, c);
        const float gc = playback_gain(play->hdr, c);
        s->play_gain[c] = std::isfinite(gc) && gc >= 0.0f ? gc : 0.0f;
    }
    s->play_channels = C;
    // The pause ramp R (10 ms when the row's ramp is 0, at least one frame) and the low-water margin W = 0.05 fs
    // (50 ms) are the design choices of framework_plan.md, Section 48, Eq. (181): ramp out when the ring holds fewer
    // than B + R frames (B the block), play again when it holds B + R + W.
    s->play_ramp = ramp_frames > 0 ? ramp_frames : std::max<uint32_t>(1, static_cast<uint32_t>(0.01 * g->sample_rate));
    s->play_pos = s->play_ramp;  // the start's ramp is the envelope's; the pause ramp starts open
    s->play_flush_seen = play->hdr->flush_request.load(std::memory_order_acquire);
    s->play_low_water = static_cast<uint32_t>(0.05 * g->sample_rate);  // 50 ms past the block and the ramp
    return static_cast<int>(g->n_sources++);
}

int gen_add_control(Generator* g, uint32_t channel_mask, uint32_t quantity, uint32_t demod, double scale,
                    double offset, uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames) {
    if (quantity > CQ_CONTROLLER) return -1;
    Source* s = new_source(g, SRC_CONTROL, channel_mask, scale, start_index, stop_index, ramp_frames);
    if (!s) return -1;
    s->ctl_quantity = quantity;
    s->ctl_demod = demod;
    s->ctl_offset = offset;
    return static_cast<int>(g->n_sources++);
}

uint64_t gen_sweep_frames(SweepKind kind, double f1, double f2, uint64_t frames, double fs, double* L) {
    const double T = static_cast<double>(frames) / fs;
    *L = 0.0;
    if (kind == SWEEP_LINEAR) return frames;
    const double lr = std::log(f2 / f1);
    if (kind == SWEEP_EXPONENTIAL) {
        *L = T / lr;
        return frames;
    }
    // With phi(t) = 2 pi f1 L [exp(t/L) - 1], phi(t + L log(k)) - k phi(t) = 2 pi f1 L (k - 1).
    // Choose whole f1 L for the synchronized sweep so the shifted fundamental and the kth harmonic have
    // the same phase modulo 2 pi. Recompute the duration from the resulting L.
    // (Derivation: phi(t + L ln k) = 2 pi f1 L [k exp(t/L) - 1] and k phi(t) = 2 pi f1 L [k exp(t/L) - k]; their
    // difference is 2 pi f1 L (k - 1), a multiple of 2 pi for every k exactly when f1 L is a whole number. This is
    // Novak, Lotton and Simon's synchronisation condition, J. Audio Eng. Soc. 63(10), 786-798, 2015,
    // https://doi.org/10.17743/jaes.2015.0071, Section 3.2, Eqs. (18) and (19), and Section 3.4, Eqs. (30) to (32):
    // k = round(f1 T~ / ln(f2 / f1)) for the requested length T~, L = k / f1, T = L ln(f2 / f1). "cycles" below is
    // their k; at least one cycle is kept so that L > 0.)
    double cycles = std::round(f1 * T / lr);
    if (cycles < 1.0) cycles = 1.0;
    *L = cycles / f1;
    return static_cast<uint64_t>(std::llround(*L * lr * fs));
}

double gen_sweep_phase(const SweepState* sw, double t, double fs) {
    // Phase is the integral of 2 pi f(t). For an exponential sweep f(t) = f1 exp(t/L), expm1 preserves
    // the first samples' precision when t/L is small.
    // Both laws are Farina's (AES 108th Convention, 2000, preprint 5093, Section 2): the linear sweep's
    // f(t) = omega1 t + (omega2 - omega1) t^2 / (2 T) on printed p. 5 and the exponential sweep
    // sin[K (e^(t/L) - 1)], K = 2 pi f1 L, on printed p. 6. exp(t/L) - 1 computed as exp(t/L) - 1.0 would lose the
    // leading digits to cancellation for t much smaller than L; std::expm1 returns it to full relative precision.
    if (sw->kind == SWEEP_LINEAR) {
        const double T = static_cast<double>(sw->frames) / fs;
        return 2.0 * kPi * (sw->f1 * t + (sw->f2 - sw->f1) * t * t / (2.0 * T));
    }
    return 2.0 * kPi * sw->f1 * sw->L * std::expm1(t / sw->L);
}

int gen_add_sweep(Generator* g, uint32_t channel_mask, SweepKind kind, double f1, double f2, uint64_t frames,
                  double amplitude, uint64_t fade, uint64_t period, uint64_t start_index) {
    if (!(f1 > 0.0) || !(f2 > 0.0) || f1 == f2 || frames == 0 || kind > SWEEP_LINEAR) return -1;
    if (kind != SWEEP_LINEAR && f2 < f1) return -1;
    Source* s = new_source(g, SRC_SWEEP, channel_mask, amplitude, start_index, UINT64_MAX, 0);
    if (!s) return -1;
    SweepState* sw = &s->sweep;
    sw->kind = kind;
    sw->f1 = f1;
    sw->f2 = f2;
    sw->frames = gen_sweep_frames(kind, f1, f2, frames, g->sample_rate, &sw->L);
    // the two fades together may not exceed the sweep, and a repetition period shorter than one sweep is lengthened
    // to the sweep, so that a sweep is never cut by the next one's start
    sw->fade = 2 * fade <= sw->frames ? fade : sw->frames / 2;
    sw->period = (period > 0 && period < sw->frames) ? sw->frames : period;
    return static_cast<int>(g->n_sources++);
}

int gen_add_table(Generator* g, uint32_t channel_mask, const float* table, uint32_t length, TablePlay play,
                  double freq_hz, double amplitude, uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames,
                  double phase_rad) {
    if (length < 2 || play > TABLE_HARMONIC || (play != TABLE_NATIVE && !(freq_hz > 0.0)) ||
        (play == TABLE_HARMONIC && length < 3))
        return -1;
    float* copy = static_cast<float*>(std::malloc(static_cast<size_t>(length) * sizeof(float)));
    if (!copy) return -1;
    std::memcpy(copy, table, static_cast<size_t>(length) * sizeof(float));
    Source* s = new_source(g, SRC_TABLE, channel_mask, amplitude, start_index, stop_index, ramp_frames);
    if (!s) {
        std::free(copy);
        return -1;
    }
    s->table = copy;
    s->table_len = length;
    s->table_play = play;
    if (play != TABLE_NATIVE) tone_init(&s->tone, start_index, phase_rad, freq_hz, g->sample_rate);
    if (play == TABLE_HARMONIC) {
        // C_k = A_k - i B_k of t(phi) = sum_k A_k cos(2 pi k phi) + B_k sin(2 pi k phi), k = 1 .. (length - 1) / 2,
        // from the double-precision FFT, X_k = sum_n t_n exp(-2 pi i k n / L) = (L / 2) C_k; the mean and the Nyquist
        // term are left out.
        // Why L / 2: a component A cos(2 pi k n / L) + B sin(2 pi k n / L) with 0 < k < L / 2 equals
        // Re[(A - i B) exp(i 2 pi k n / L)] = ((A - i B) e^{+} + (A + i B) e^{-}) / 2, and only the e^{+} part
        // correlates with exp(-i 2 pi k n / L) over the L samples, giving L (A - i B) / 2; hence C_k = 2 X_k / L. The
        // FFT's output holds bin k as the pair X[2k] (real part), X[2k + 1] (imaginary part). K = (length - 1) / 2 is
        // the last bin strictly below the Nyquist bin L / 2 for either parity of L, and the reason a table needs at
        // least 3 samples here (K >= 1).
        const uint32_t K = (length - 1) / 2;
        double* c = static_cast<double*>(std::malloc(2 * static_cast<size_t>(K) * sizeof(double)));
        double* in = static_cast<double*>(std::malloc(static_cast<size_t>(length) * sizeof(double)));
        double* work = static_cast<double*>(std::malloc(static_cast<size_t>(length) * sizeof(double)));
        double* X = static_cast<double*>(std::malloc((static_cast<size_t>(length) + 2) * sizeof(double)));
        FftRealD* f = fft_reald_create(length);
        bool ok = c && in && work && X && f;
        if (ok) {
            for (uint32_t n = 0; n < length; ++n) in[n] = table[n];
            ok = fft_reald_forward(f, in, X, work) == 0;
        }
        if (ok)
            for (uint32_t k = 1; k <= K; ++k) {
                c[2 * (k - 1)] = 2.0 * X[2 * k] / length;
                c[2 * (k - 1) + 1] = 2.0 * X[2 * k + 1] / length;
            }
        fft_reald_destroy(f);
        std::free(in);
        std::free(work);
        std::free(X);
        if (!ok) {
            std::free(c);
            std::free(copy);
            return -1;
        }
        s->coef = c;
        s->n_coef = K;
    }
    return static_cast<int>(g->n_sources++);
}

// SplitMix64's output step, used statelessly: line for line S. Vigna's public-domain splitmix64.c, next()
// (https://prng.di.unimi.it/splitmix64.c, "a fixed-increment version of Java 8's SplittableRandom"). It adds
// GOLDEN_GAMMA = 0x9E3779B97F4A7C15 = floor(2^64 / phi) (G. L. Steele Jr., D. Lea & C. H. Flood, "Fast Splittable
// Pseudorandom Number Generators", OOPSLA 2014, pp. 453-472, doi:10.1145/2660193.2660195, Fig. 16, p. 465) and applies
// D. Stafford's Mix13 finalizer (shifts 30, 27, 31; multipliers 0xBF58476D1CE4E5B9, 0x94D049BB133111EB; "Better Bit
// Mixing - Improving on MurmurHash3's 64-bit Finalizer", 2011,
// http://zimbry.blogspot.com/2011/09/better-bit-mixing-improving-on.html). The paper's own mix64 is MurmurHash3's
// finalizer (shifts 33); it uses Mix13 only as mix64variant13 for new gammas. Each noise sample is thus a deterministic
// stateless function of (seed, index).
static uint64_t mix64(uint64_t x) {
    x += 0x9E3779B97F4A7C15ull;
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ull;
    x = (x ^ (x >> 27)) * 0x94D049BB133111EBull;
    return x ^ (x >> 31);
}

// A uniform double in the open interval (0, 1) from 64 random bits. The top 53 bits (x >> 11) fill a double's 53-bit
// significand exactly, and the scale 1 / 9007199254740992 = 2^-53 maps them to k / 2^53; this is the conversion
// S. Vigna recommends, (x >> 11) * 0x1.0p-53, which makes every dyadic rational k / 2^53 equally likely
// (https://prng.di.unimi.it/, section "Generating uniform doubles in the unit interval"). Adding 0.5 shifts
// the grid to (k + 1/2) / 2^53, symmetric about 1/2 and never 0 or 1, so that log(u) in the Box-Muller transform
// below is always finite. The smallest value, 2^-54, bounds the Gaussian at sqrt(-2 ln 2^-54) = 8.65 standard
// deviations.
static double unit_open(uint64_t x) { return (static_cast<double>(x >> 11) + 0.5) * (1.0 / 9007199254740992.0); }

// A table of `length` frames from half a spectrum (bins 0 .. length / 2 as re, im pairs), by the inverse FFT in double
// precision, rounded once to float; the float FFT's own rounding (about 1e-7 of the rms per bin) would otherwise set
// the floor between the lines of a multitone.
static float* table_from_spectrum(const double* half, uint32_t length) {
    FftRealD* f = fft_reald_create(length);
    double* tmp = static_cast<double*>(std::malloc(static_cast<size_t>(length) * sizeof(double)));
    float* out = static_cast<float*>(std::malloc(static_cast<size_t>(length) * sizeof(float)));
    bool ok = f && tmp && out && fft_reald_inverse(f, half, tmp) == 0;
    if (ok)
        for (uint32_t i = 0; i < length; ++i) out[i] = static_cast<float>(tmp[i]);
    fft_reald_destroy(f);
    std::free(tmp);
    if (!ok) {
        std::free(out);
        return nullptr;
    }
    return out;
}

// n & (n - 1) clears the lowest set bit, so it is zero exactly for powers of two. At least 4 samples, because the
// periodic tables use the bins 1 to n / 2 - 1 (no mean, no Nyquist bin), and n / 2 - 1 >= 1 needs n >= 4.
static bool power_of_two(uint32_t n) { return n >= 4 && (n & (n - 1)) == 0; }

// The spectra of periodic noise (gen_add_periodic_noise and gen_add_sti_speech_noise).
enum PeriodicShape { PS_WHITE, PS_PINK, PS_SPEECH_SHAPED, PS_STI_SPEECH };

// IEC 60268-16:2020 Table A.4, male speech: the octave levels relative to the A-weighted speech level, 125 Hz to 8 kHz,
// in dB (as the Architectural Institute of Japan's benchmark A-21 prints the table,
// https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html; framework_plan.md, Section 106).
static const double kStiSpeechOctaveDb[7] = {-2.5, 0.5, 0.0, -6.0, -12.0, -18.0, -24.0};

// The octave of IEC 60268-16's seven (0 for 125 Hz .. 6 for 8 kHz) whose base-10 band holds f, -1 for none: the
// midbands 1000 x 10^(0.3 m), m = -3 .. 3, with the edges 10^(+-0.15) of a midband (IEC 61260-1; plan Eq. 174).
// In the standard's terms the octave ratio is G = 10^(3/10), the exact midbands f_m = f_r G^(x/b) with f_r = 1000 Hz
// and b = 1, and the band edges f_m G^(-1/(2b)) and f_m G^(+1/(2b)); for b = 1, G^(1/2) = 10^0.15 = 1.4125. These are
// IEC 61260-1:2014 Eqs. (1) to (5) as python-acoustics implements them (acoustics/standards/iec_61260_1_2014.py, tag
// v0.2.6: OCTAVE_FREQUENCY_RATIO on line 46, exact_center_frequency on lines 53 to 74, lower_frequency and
// upper_frequency on lines 77 to 110; BSD-3-Clause). The exact midbands run from 1000 x 10^-0.9 = 125.9 Hz to
// 1000 x 10^0.9 = 7943 Hz, the nominal 125 Hz and 8 kHz octaves. Each band is closed below and open above; the upper
// edge of one octave and the lower edge of the next are the same number, 1000 x 10^(0.3 m + 0.15), computed along
// two paths, so they agree to within the rounding of std::pow.
static int sti_octave_of(double f) {
    for (int m = -3; m <= 3; ++m) {
        const double fm = 1000.0 * std::pow(10.0, 0.3 * m);
        if (f >= fm * std::pow(10.0, -0.15) && f < fm * std::pow(10.0, 0.15)) return m + 3;
    }
    return -1;
}

static int periodic_noise(Generator* g, uint32_t channel_mask, uint32_t length, PeriodicShape shape, double f_lo,
                          double f_hi, double rms, uint64_t seed, uint64_t start_index, uint64_t stop_index,
                          uint32_t ramp_frames) {
    if (!power_of_two(length)) return -1;
    const double fs = g->sample_rate;
    int64_t k_lo = static_cast<int64_t>(std::ceil(f_lo * length / fs)), k_hi = static_cast<int64_t>(std::floor(f_hi * length / fs));
    if (k_lo < 1) k_lo = 1;
    if (k_hi > static_cast<int64_t>(length / 2) - 1) k_hi = length / 2 - 1;
    if (k_hi < k_lo) return kGenBandEmpty;  // no bin of the period in the band (generator.h)
    // The speech spectrum of IEC 60268-16: pink within each octave (power 1/f per bin, equal power per fraction of an
    // octave), each octave's bins scaled together so that its power is 10^(L/10) of Table A.4's level L exactly on
    // this period's bins; nothing outside the seven octaves (framework_plan.md, Section 106.9).
    // Derivation of octave_gain: bin k of octave o gets the amplitude a_k = g_o / sqrt(k), so the octave's power on
    // this period's bins is g_o^2 sum_{k in o} 1/k = g_o^2 sum[o]. Setting that equal to 10^(L_o / 10) gives
    // g_o = sqrt(10^(L_o / 10) / sum[o]), the line below. The levels are relative; the table is scaled to the
    // requested rms afterwards, which keeps the octaves' ratios.
    double octave_gain[7] = {0, 0, 0, 0, 0, 0, 0};
    if (shape == PS_STI_SPEECH) {
        double sum[7] = {0, 0, 0, 0, 0, 0, 0};
        for (int64_t k = k_lo; k <= k_hi; ++k) {
            const int o = sti_octave_of(k * fs / length);
            if (o >= 0) sum[o] += 1.0 / static_cast<double>(k);
        }
        bool any = false;
        for (int o = 0; o < 7; ++o)
            if (sum[o] > 0.0) {
                octave_gain[o] = std::sqrt(std::pow(10.0, kStiSpeechOctaveDb[o] / 10.0) / sum[o]);
                any = true;
            }
        if (!any) return kGenBandNoStiOctave;  // no bin of the band in the seven octaves (generator.h)
    }
    double* half = static_cast<double*>(std::calloc(static_cast<size_t>(length) + 2, sizeof(double)));
    if (!half) return -1;
    for (int64_t k = k_lo; k <= k_hi; ++k) {
        double a = shape == PS_PINK ? 1.0 / std::sqrt(static_cast<double>(k)) : 1.0;
        if (shape == PS_SPEECH_SHAPED) {
            // Simple 1st-order band-pass speech-band shaping: 150 Hz high-pass (+6 dB/oct below 150 Hz) cascaded with
            // 500 Hz low-pass (-6 dB/oct above 500 Hz, peaking at sqrt(150 * 500) ~= 274 Hz). Used as a general
            // speech-weighted FRA stimulus; STI level measurements use the distinct IEC 60268-16 Table A.4 octave
            // spectrum (PS_STI_SPEECH; see framework_plan.md, Section 106.2).
            const double f = k * fs / length;
            a = (f / std::hypot(f, 150.0)) / std::hypot(1.0, f / 500.0);
        } else if (shape == PS_STI_SPEECH) {
            const int o = sti_octave_of(k * fs / length);
            a = o >= 0 ? octave_gain[o] / std::sqrt(static_cast<double>(k)) : 0.0;
        }
        // an independent phase per bin, uniform on (0, 2 pi): the bin number hashed with the seed, so the same seed
        // gives the same table on any computer (a random-phase multisine)
        double ph = 2.0 * kPi * unit_open(mix64(seed ^ mix64(static_cast<uint64_t>(k))));
        half[2 * k] = a * std::cos(ph);
        half[2 * k + 1] = a * std::sin(ph);
    }
    float* tab = table_from_spectrum(half, length);
    std::free(half);
    if (!tab) return -1;
    // the rms of the table as rounded to float, so that the scaled table's own rms is the requested one (the bins'
    // amplitudes above are relative)
    double ss = 0.0;
    for (uint32_t i = 0; i < length; ++i) ss += static_cast<double>(tab[i]) * tab[i];
    const double scale = rms / std::sqrt(ss / length);
    for (uint32_t i = 0; i < length; ++i) tab[i] = static_cast<float>(tab[i] * scale);
    int r = gen_add_table(g, channel_mask, tab, length, TABLE_NATIVE, 0.0, 1.0, start_index, stop_index, ramp_frames);
    std::free(tab);
    return r;
}

int gen_add_periodic_noise(Generator* g, uint32_t channel_mask, uint32_t length, bool pink, double f_lo, double f_hi,
                           double rms, uint64_t seed, uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames,
                           bool speech) {
    return periodic_noise(g, channel_mask, length, speech ? PS_SPEECH_SHAPED : (pink ? PS_PINK : PS_WHITE), f_lo, f_hi,
                          rms, seed, start_index, stop_index, ramp_frames);
}

int gen_add_sti_speech_noise(Generator* g, uint32_t channel_mask, uint32_t length, double f_lo, double f_hi,
                             double rms, uint64_t seed, uint64_t start_index, uint64_t stop_index,
                             uint32_t ramp_frames) {
    return periodic_noise(g, channel_mask, length, PS_STI_SPEECH, f_lo, f_hi, rms, seed, start_index, stop_index,
                          ramp_frames);
}

int gen_add_multitone(Generator* g, uint32_t channel_mask, uint32_t length, const double* freqs, const double* amps,
                      uint32_t n, MultitonePhases phases, uint64_t seed, uint64_t start_index, uint64_t stop_index,
                      uint32_t ramp_frames, double* crest_factor) {
    if (!power_of_two(length) || n == 0) return -1;
    const double fs = g->sample_rate;
    double total = 0.0;
    for (uint32_t i = 0; i < n; ++i) total += amps[i] * amps[i];
    if (!(total > 0.0)) return -1;
    double* half = static_cast<double*>(std::calloc(static_cast<size_t>(length) + 2, sizeof(double)));
    if (!half) return -1;
    // Schroeder's phases. M. R. Schroeder's rule for a low peak factor,
    // Phi_k = Phi_1 - 2 pi sum_{l=1}^{k-1} (k - l) p_l
    // with p_l the l-th component's relative power, as J. Ojarand and M. Min state it ("Recent Advances in Crest
    // Factor Minimization of Multisine", Elektronika ir Elektrotechnika 23(2), 59-62, 2017,
    // https://doi.org/10.5755/j01.eie.23.2.18001, Eq. (2), p. 59, citing M. Schroeder, "Synthesis of low-peak-factor
    // signals and binary sequences with low autocorrelation", IEEE Trans. Inf. Theory 16(1), 85-89, 1970,
    // https://doi.org/10.1109/TIT.1970.1054411). Mapping: their 1-based k is i + 1 here, their sum over l = 1 .. k - 1
    // is the sum over the earlier tones l = 0 .. i - 1, p_l = amps[l]^2 / total, and Phi_1 = 0. Their components are
    // sines and these are cosines, which is their form with Phi_1 = pi / 2, a common rotation of all phases (their
    // "ad hoc addend"). For n equal powers the rule gives phi_i = -pi i (i + 1) / n, which differs from their
    // Eq. (3), -pi k^2 / n with k = i + 1, only by +pi (i + 1) / n, linear in the tone's index: for tones on
    // consecutive bins that is a shift in time and a common phase, which leave the crest factor unchanged. The phase
    // uses each tone's place in the list, not its bin number, so the rule assumes the list is in frequency order.
    double cum = 0.0, cum_weighted = 0.0;  // Schroeder: phi_k = -2 pi sum_{l<k} (k - l) p_l
    for (uint32_t i = 0; i < n; ++i) {
        int64_t k = static_cast<int64_t>(std::llround(freqs[i] * length / fs));
        double ph = 0.0;
        if (phases == PHASES_SCHROEDER) {
            // sum_{l<i} (i - l) p_l = i * cum - cum_weighted, with cum = sum p_l and cum_weighted = sum l p_l
            ph = -2.0 * kPi * (static_cast<double>(i) * cum - cum_weighted);
        } else if (phases == PHASES_RANDOM) {
            ph = 2.0 * kPi * unit_open(mix64(seed ^ mix64(static_cast<uint64_t>(i) + 1)));
        }
        double p = amps[i] * amps[i] / total;
        cum += p;
        cum_weighted += static_cast<double>(i) * p;
        if (k < 1 || k > static_cast<int64_t>(length / 2) - 1) continue;  // DC, Nyquist and beyond are left out
        // A cosine of amplitude a at bin k: X_k = (N / 2) a e^{i phi}; tones on the same bin add.
        half[2 * k] += 0.5 * length * amps[i] * std::cos(ph);
        half[2 * k + 1] += 0.5 * length * amps[i] * std::sin(ph);
    }
    float* tab = table_from_spectrum(half, length);
    std::free(half);
    if (!tab) return -1;
    if (crest_factor) {
        double peak = 0.0, ss = 0.0;
        for (uint32_t i = 0; i < length; ++i) {
            double v = std::fabs(static_cast<double>(tab[i]));
            if (v > peak) peak = v;
            ss += v * v;
        }
        *crest_factor = ss > 0.0 ? peak / std::sqrt(ss / length) : 0.0;
    }
    int r = gen_add_table(g, channel_mask, tab, length, TABLE_NATIVE, 0.0, 1.0, start_index, stop_index, ramp_frames);
    std::free(tab);
    return r;
}

// Feedback taps of maximum-length sequences, orders 2 to 20 (Xilinx XAPP052, Table 3); a Galois register with the mask
// sum 2^(t - 1) over the taps t steps through all 2^m - 1 non-zero states, which gen_add_mls verifies.
// Source: P. Alfke, "Efficient Shift Registers, LFSR Counters, and Long Pseudo-Random Sequence Generators", Xilinx
// application note XAPP 052, version 1.1, 7 July 1996, Table 3, "Taps for Maximum-Length LFSR Counters", p. 5 (read
// from the Internet Archive's copy of
// http://www.xilinx.com/support/documentation/application_notes/xapp052.pdf, snapshot 20131204030215). Every row for
// orders 3 to 20 equals that table's "XNOR from" column (for example 8: 8,6,5,4; 12: 12,6,4,1; 16: 16,15,13,4;
// 19: 19,6,2,1). The table starts at order 3; the row for order 2, taps 2 and 1, is the polynomial x^2 + x + 1, the
// only primitive one of degree 2, and is checked like the others.
// How the taps are used: XAPP052 lists taps for a shift register with XNOR feedback (Fibonacci form, bits numbered
// 1 to n); here the same tap numbers t set bit t - 1 of the mask of a Galois register with XOR feedback (shift right,
// and XOR the mask in when the bit shifted out is 1). Depending on the bit order the two forms realise the same
// feedback polynomial or its reciprocal, and the reciprocal of a primitive polynomial is again primitive, so the
// period stays 2^m - 1; the XOR form's lock-up state
// is all zeros (XNOR's is all ones), which a register started at 1 never reaches. Rather than rely on this argument,
// gen_add_mls runs the register through its period and refuses a table that returns to its start early; all nineteen
// rows were also checked off line to give period 2^m - 1.
static const uint8_t kMlsTaps[21][4] = {
    {0, 0, 0, 0},     {0, 0, 0, 0},     {2, 1, 0, 0},     {3, 2, 0, 0},     {4, 3, 0, 0},    {5, 3, 0, 0},
    {6, 5, 0, 0},     {7, 6, 0, 0},     {8, 6, 5, 4},     {9, 5, 0, 0},     {10, 7, 0, 0},   {11, 9, 0, 0},
    {12, 6, 4, 1},    {13, 4, 3, 1},    {14, 5, 3, 1},    {15, 14, 0, 0},   {16, 15, 13, 4}, {17, 14, 0, 0},
    {18, 11, 0, 0},   {19, 6, 2, 1},    {20, 17, 0, 0}};

int gen_add_mls(Generator* g, uint32_t channel_mask, uint32_t order, double amplitude, uint64_t start_index,
                uint64_t stop_index, uint32_t ramp_frames) {
    if (order < 2 || order > 20) return -1;
    uint32_t mask = 0;
    for (int i = 0; i < 4; ++i)
        if (kMlsTaps[order][i]) mask |= 1u << (kMlsTaps[order][i] - 1);
    const uint32_t length = (1u << order) - 1;
    float* tab = static_cast<float*>(std::malloc(static_cast<size_t>(length) * sizeof(float)));
    if (!tab) return -1;
    uint32_t state = 1;
    for (uint32_t i = 0; i < length; ++i) {
        uint32_t bit = state & 1u;
        tab[i] = bit ? 1.0f : -1.0f;
        state >>= 1;
        if (bit) state ^= mask;
        if (state == 1 && i + 1 < length) {  // came back too early: not a maximum-length register
            std::free(tab);
            return -1;
        }
    }
    if (state != 1) {
        std::free(tab);
        return -1;
    }
    int r = gen_add_table(g, channel_mask, tab, length, TABLE_NATIVE, 0.0, amplitude, start_index, stop_index,
                          ramp_frames);
    std::free(tab);
    return r;
}

bool gen_set_burst(Generator* g, int source, uint64_t period, uint64_t on) {
    if (source < 0 || static_cast<uint32_t>(source) >= g->n_sources || (period > 0 && (on == 0 || on > period)))
        return false;
    g->src[source].burst_period = period;
    g->src[source].burst_on = on;
    return true;
}

bool gen_retune(Generator* g, int source, double freq_hz, double phase_jump_rad, uint64_t at_index) {
    if (source < 0 || static_cast<uint32_t>(source) >= g->n_sources) return false;
    Source* s = &g->src[source];
    if (s->kind != SRC_TONE && s->kind != SRC_WAVE && !(s->kind == SRC_TABLE && s->table_play != TABLE_NATIVE))
        return false;
    ToneState* t = &s->tone;
    if (t->pending || at_index < t->index0) return false;
    t->pending = true;
    t->pending_index = at_index;
    t->pending_step = nco_step(freq_hz, g->sample_rate);
    t->pending_jump = phase_of(phase_jump_rad);
    return true;
}

// ---- rendering ------------------------------------------------------------------------------------------------------

// Raised-cosine envelope of a source with start, stop and ramp (1 between the ramps, 0 outside), times its burst gate.
// Each ramp is half a Hann window, 0.5 - 0.5 cos(pi u / ramp) rising and 0.5 + 0.5 cos(pi u / ramp) falling (Harris,
// Proc. IEEE 66(1), 1978, Section V-C, Eq. (27b), p. 60; see generator.h, "Ramps"). The burst gate repeats every
// burst_period frames from the start and puts a rising ramp at the start of each on time and a falling one at its
// end, both inside the burst_on frames.
static double envelope(const Source* s, uint64_t n) {
    const uint64_t start = s->start_index, stop = s->stop_index;
    const uint32_t ramp = s->ramp_frames;
    if (n < start) return 0.0;
    double e = 1.0;
    if (ramp > 0 && n - start < ramp) e = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(n - start) / ramp);
    if (stop != UINT64_MAX && n >= stop) {
        if (ramp == 0 || n - stop >= ramp) return 0.0;
        e *= 0.5 + 0.5 * std::cos(kPi * static_cast<double>(n - stop) / ramp);
    }
    if (s->burst_period > 0) {
        uint64_t u = (n - start) % s->burst_period;
        if (u >= s->burst_on) return 0.0;
        if (ramp > 0 && u < ramp) e *= 0.5 - 0.5 * std::cos(kPi * static_cast<double>(u) / ramp);
        if (ramp > 0 && s->burst_on - u < ramp)
            e *= 0.5 - 0.5 * std::cos(kPi * static_cast<double>(s->burst_on - u) / ramp);
    }
    return e;
}

// File-scope RMS normalisation constants computed once at startup (zero per-sample overhead in the audio loop):
// uniform on [-1, 1] has variance 1/3 -> multiply by sqrt(3) for unit RMS; Voss-McCartney sums 17 independent
// unit-RMS uniform rows -> variance 17 -> divide by sqrt(17) for unit RMS.
static const double kSqrt3 = std::sqrt(3.0);
static const double kInvSqrt17 = 1.0 / std::sqrt(17.0);

// The white noise of frame n: a counter-based generator, each sample the hash mix64(seed ^ mix64(n)) of the seed and
// the index, so no state is carried from frame to frame and any frame can be recomputed alone.
// Uniform: 2u - 1 is uniform on (-1, 1) with variance 1/3, so the factor sqrt 3 makes its rms 1.
// Gaussian: the Box-Muller transform, y1 = sqrt(-2 ln x1) cos(2 pi x2) for two independent uniform deviates x1, x2 on
// (0, 1) (W. H. Press, S. A. Teukolsky, W. T. Vetterling and B. P. Flannery, "Numerical Recipes in C", 2nd ed.,
// Cambridge University Press, 1992, ISBN 0-521-43108-5, Section 7.2, Eq. (7.2.10), p. 289, which names it after
// G. E. P. Box and M. E. Muller, "A Note on the Generation of Random Normal Deviates", Ann. Math. Statist. 29(2),
// 610-611, 1958, https://doi.org/10.1214/aoms/1177706645). The same formula is CPython's random.gauss
// (Lib/random.py, tag v3.13.1, Random.gauss, lines 555 to 591, the transform on lines 586 to 589; PSF licence), which
// keeps the sine partner y2 for its next call. Here only the cosine output is used, so that every sample stays a
// function of its own index; the price is one logarithm and two hashes per sample instead of per pair of samples.
// x1 must be strictly positive for the logarithm, which unit_open guarantees.
static double noise_value(const Source* s, uint64_t n) {
    uint64_t h = mix64(s->seed ^ mix64(n));
    if (!s->gaussian) return kSqrt3 * (2.0 * unit_open(h) - 1.0);  // uniform, rms 1
    // Box-Muller transform; odd 64-bit salt separates the second independent uniform draw u2 from u1.
    // The salt 0xD1B54A32D192ED03 is randomly picked: any fixed constant that makes the second hash differ from the
    // first serves.
    double u1 = unit_open(h), u2 = unit_open(mix64(h ^ 0xD1B54A32D192ED03ull));
    return std::sqrt(-2.0 * std::log(u1)) * std::cos(2.0 * kPi * u2);  // Gaussian, rms 1
}

double gen_noise_value(const Source* s, uint64_t n) { return noise_value(s, n); }

// Voss-McCartney pink noise: row k holds a random value that changes at the frames with exactly k trailing zeros, i.e.
// its value at frame n is a function of floor((n + 2^k) / 2^(k + 1)); 16 octave rows plus 1 white row = 17 independent
// uniform rows of RMS 1, separated by distinct 64-bit salts before mix64 ((k + 1) * 0xD6E8FEB86659FD93 for row k,
// even when k is odd, and 0xA0761D6478BD642F for the white row).
// The method: a sum of white-noise rows, row k updated half as often as row k - 1, approximates a 1/f spectrum with
// one row per octave (R. Whittle, "DSP generation of Pink (1/f) Noise", https://www.firstpr.com.au/dsp/pink-noise/,
// section "The Voss algorithm", which credits it to R. F. Voss as described in M. Gardner, "White and Brown Music,
// Fractal Curves and One-Over-f Fluctuations", Scientific American, 1978, and cites R. F. Voss and J. Clarke,
// "'1/f noise' in music: Music from 1/f noise", J. Acoust. Soc. Am. 63(1), 258-263, 1978,
// https://doi.org/10.1121/1.381721). J. McCartney's refinement, his Music-DSP post of 2 September 1999 quoted in the
// same page's section "The Voss-McCartney algorithm", updates exactly one row per sample, the row whose index is the
// number of trailing zeros of a running counter, and adds a white value every sample;
// open-source implementation: PortAudio, examples/paex_pink.c, tag v19.7.0, GeneratePinkNoise, lines 113 to 153
// (the trailing-zero count on lines 123 to 131, the extra white value on lines 142 to 144; MIT-style licence). Here
// the rows are not stored: row k's value is the hash of (seed, k, m) with m = floor((n + 2^k) / 2^(k + 1)), which
// increments exactly at the frames n with k trailing zeros (n + 2^k is then a multiple of 2^(k + 1)), so the noise
// stays a function of the frame index. At a frame with 16 or more trailing zeros no row of 0 to 15 changes, as
// PortAudio's counter skips its index 0. Row k holds each value for 2^(k + 1) frames. The sum of the 17 rows has
// variance 17 (each uniform row has variance 1 after the factor sqrt 3), hence the factor 1 / sqrt 17 for rms 1.
// The salts 0xD6E8FEB86659FD93 and 0xA0761D6478BD642F are randomly picked: any distinct constants that keep the
// rows' hashes apart serve.
static double pink_value(const Source* s, uint64_t n) {
    double sum = 0.0;
    for (uint32_t k = 0; k < 16; ++k) {
        uint64_t m = (n + (uint64_t{1} << k)) >> (k + 1);
        uint64_t h = mix64(mix64(s->seed ^ ((k + 1) * 0xD6E8FEB86659FD93ull)) ^ m);
        sum += kSqrt3 * (2.0 * unit_open(h) - 1.0);
    }
    sum += kSqrt3 * (2.0 * unit_open(mix64(mix64(s->seed ^ 0xA0761D6478BD642Full) ^ n)) - 1.0);
    return sum * kInvSqrt17;
}

// Exact sine of a 64-bit phase. The interpolated table of nco.h errs by up to 2.9e-7 (-131 dB), more than a
// 24-bit converter's step; std::sin of the phase in double errs by about 1e-16, and the float32 output then sets the
// floor (about -150 dB of the amplitude).
// (2.9e-7 = (2 pi / 4096)^2 / 8, the largest error of linear interpolation in the 4096-entry table, derived in nco.h;
// a 24-bit converter's step is 2^-23 = 1.2e-7 of full scale, -138.5 dB.)
static double tone_sin(const Generator* g, uint64_t phase) {
    (void)g;
    return std::sin(nco_radians(phase));
}

// Fold a pending retune into the tone once rendering has reached it.
// The phase at the change, phase0 + (at - index0) step + jump, is computed in 64-bit unsigned arithmetic, which wraps
// modulo 2^64, one cycle (nco.h); the product (at - index0) step may overflow many times over and still gives the
// exact phase, so a retune keeps the phase continuous to the last bit.
static void tone_fold(ToneState* t, uint64_t first) {
    if (!t->pending || first < t->pending_index) return;
    uint64_t at = t->pending_index;
    t->phase0 = t->phase0 + (at - t->index0) * t->step + t->pending_jump;
    t->index0 = at;
    t->step = t->pending_step;
    t->pending = false;
}

static uint64_t tone_phase_at(const ToneState* t, uint64_t n) {
    if (t->pending && n >= t->pending_index) {
        uint64_t at = t->pending_index;
        uint64_t p_at = t->phase0 + (at - t->index0) * t->step + t->pending_jump;
        return p_at + (n - at) * t->pending_step;
    }
    return t->phase0 + (n - t->index0) * t->step;
}

static uint64_t tone_step_at(const ToneState* t, uint64_t n) {
    return (t->pending && n >= t->pending_index) ? t->pending_step : t->step;
}

uint64_t gen_tone_phase(const Generator* g, int source, uint64_t n) { return tone_phase_at(&g->src[source].tone, n); }

bool gen_retune_now(Generator* g, int source, double freq_hz, uint64_t at_index) {
    if (source < 0 || static_cast<uint32_t>(source) >= g->n_sources) return false;
    Source* s = &g->src[source];
    if (s->kind != SRC_TONE && s->kind != SRC_WAVE && !(s->kind == SRC_TABLE && s->table_play != TABLE_NATIVE))
        return false;
    ToneState* t = &s->tone;
    if (t->pending && t->pending_index <= at_index) tone_fold(t, at_index);  // reached: the tone's own from now on
    if (at_index < t->index0) return false;
    t->pending = true;  // a change still waiting beyond at_index is replaced: this one comes first
    t->pending_index = at_index;
    t->pending_step = nco_step(freq_hz, g->sample_rate);
    t->pending_jump = 0;
    return true;
}

// A tone's sine at frame n, through its slot's filter when it has one (gen_filter.h, plan Eq. 87): the tone's own
// phase is unchanged, the filter adds its phase and scales by its magnitude. dphi is the row's phase term (gen_mod.h,
// plan Eq. 396) as a 64-bit phase, added after the filter's response at the tone's own step.
static double tone_value(const Generator* g, Source* s, uint64_t n, uint64_t dphi = 0) {
    const uint64_t p = tone_phase_at(&s->tone, n) + dphi;
    return s->gf.exact ? gf_tone_sin(&s->gf, n, p, tone_step_at(&s->tone, n)) : tone_sin(g, p);
}

// The corrections of all events of one kind (phase position theta, as a 64-bit phase) within the kernel around frame
// n, one event per cycle of `period` frames: `since` frames since the latest event and `until` frames until the next.
// Each is taken from the exact 64-bit difference that is the smaller of the two, phase - theta or theta - phase, so
// that its conversion to a double keeps its few significant bits. Converting phase - theta when it lies just under
// 2^64 rounded it up to 2^64, which put an event lying up to 1024 phase units after the frame exactly on it (until =
// 0, counted as after the event) while the naive level, from the exact comparison, still counted the frame as before
// it: a whole step off (framework_plan.md, Section 126.6).
static double blep_sum(uint64_t phase, uint64_t theta, double period, bool ramp) {
    const uint64_t x = phase - theta;  // phase units since the latest event
    double since, until;
    if (x < (uint64_t(1) << 63)) {
        since = static_cast<double>(x) / kTwoTo64 * period;
        until = period - since;
    } else {
        until = static_cast<double>(uint64_t(0) - x) / kTwoTo64 * period;  // 2^64 - x, exact
        since = period - until;
    }
    double sum = 0.0;
    for (double tau = since; tau < kZ; tau += period) sum += ramp ? blep_q(tau) : blep_r(tau);
    for (double tau = -until; tau > -kZ; tau -= period) sum += ramp ? blep_q(tau) : blep_r(tau);
    return sum;
}

// A band-limited wave at frame n: the naive waveform from the phase, plus the BLEP residual r at each jump of value
// and the BLAMP residual q at each jump of slope (see the top of this file).
// Square (pulse) of duty d and amplitude A: 2A (1 - d) for the first fraction d of the cycle and -2A d for the rest,
// whose mean d 2A (1 - d) - (1 - d) 2A d is 0; it jumps by +2A at phase 0 and by -2A at phase d.
// Triangle of symmetry d: from -A to +A over the rising fraction d, slope 2A / d per cycle, then back over 1 - d,
// slope -2A / (1 - d) per cycle. In frames, with delta = step / 2^64 cycles per frame, the slopes are 2A delta / d and
// -2A delta / (1 - d), so at phase 0 the slope rises by S = 2A delta (1 / d + 1 / (1 - d)) = 2A delta / (d (1 - d))
// and at phase d it falls by the same S.
// Sawtooth: A (2 phi - 1), rising from -A to +A, with a jump of -2A at phase 0.
// The duty's phase D = d 2^64 is the same edge position that gf_wave_harmonics (gen_filter.cpp) uses, so the
// band-limited and the harmonic renderings of one wave agree.
static double wave_value(const Source* s, uint64_t n) {
    const uint64_t P = tone_phase_at(&s->tone, n), step = tone_step_at(&s->tone, n);
    if (step == 0) return 0.0;
    const double A = s->amplitude, d = s->duty;
    const double delta = static_cast<double>(step) / kTwoTo64;  // cycles per frame
    const double period = 1.0 / delta;                           // frames per cycle
    const double phi = static_cast<double>(P) / kTwoTo64;
    const uint64_t D = static_cast<uint64_t>(d * kTwoTo64);
    switch (s->shape) {
    case WAVE_SQUARE: {
        double v = (P < D) ? 2.0 * A * (1.0 - d) : -2.0 * A * d;
        v += 2.0 * A * blep_sum(P, 0, period, false);  // rising edge at phase 0
        v -= 2.0 * A * blep_sum(P, D, period, false);  // falling edge at phase duty
        return v;
    }
    case WAVE_TRIANGLE: {
        double v = (phi < d) ? -A + 2.0 * A * phi / d : A - 2.0 * A * (phi - d) / (1.0 - d);
        const double S = 2.0 * A * delta / (d * (1.0 - d));  // change of slope per frame at the corners
        v += S * blep_sum(P, 0, period, true);
        v -= S * blep_sum(P, D, period, true);
        return v;
    }
    case WAVE_SAWTOOTH: {
        double v = A * (2.0 * phi - 1.0);
        v -= 2.0 * A * blep_sum(P, 0, period, false);  // the step down at phase 0
        return v;
    }
    }
    return 0.0;
}

static double sweep_value(const Generator* g, const Source* s, uint64_t n) {
    const SweepState* sw = &s->sweep;
    uint64_t rel = n - s->start_index;
    if (sw->period > 0) rel %= sw->period;
    if (rel >= sw->frames) return 0.0;
    double e = 1.0;
    if (sw->fade > 0) {
        if (rel < sw->fade) e = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(rel) / sw->fade);
        if (sw->frames - rel < sw->fade) e = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(sw->frames - rel) / sw->fade);
    }
    const double fs = g->sample_rate;
    return s->amplitude * e * std::sin(gen_sweep_phase(sw, static_cast<double>(rel) / fs, fs));
}

// The frequency at which harmonic k is counted and faded, cycles per frame: k f, and for the harmonics above the
// fundamental k f + cut, cut being the row's amplitude part's top line B_m / fs (gen_mod.h; plan Section 129), so that
// they stay below 0.45 fs - B_m and the product's sidebands below 0.45 fs. The fundamental is kept as without a cut.
// The band edges of the harmonic playback, 0.40 fs (fade starts) and 0.45 fs (last harmonic), are design choices of
// the plan (framework_plan.md, Section 31, the text after Eq. (88): w_k is 1 up to 0.40 fs and falls to 0 at
// 0.45 fs, "which keeps the synthesis free of aliases"); 0.40 fs is also the passband edge of the band-limited waves'
// kernel at the top of this file.
static inline double counted_at(uint32_t k, double f, double cut) { return k > 1 ? k * f + cut : k * f; }

// The most harmonics played at f with the cut, given K, those below 0.45 fs at f.
// Harmonic k > 1 is counted at k f + cut, so k f + cut <= 0.45 gives k <= (0.45 - cut) / f; the fundamental is kept
// even when that bound falls below 1.
static inline uint32_t harmonics_with_cut(uint32_t K, double f, double cut) {
    if (!(cut > 0.0) || K <= 1) return K;
    const double kc = (0.45 - cut) / f;
    return kc < static_cast<double>(K) ? (kc < 1.0 ? 1u : static_cast<uint32_t>(kc)) : K;
}

// The raised-cosine weights of the harmonics faded at one step and cut, k0 to k0 + n - 1 (those counted above 0.40 up
// to the most harmonic_value plays there), kept for the frames that follow: at a fixed frequency they are the same
// every frame (performance_review.md, "Suggested optimizations", C14). Per thread; a new step or cut fills them afresh.
// Without a cut at most 0.05 x 2047 / 0.45 + 3 = 230 are faded; with a cut, amplitude modulation's or the harmonics'
// budget's, up to all the harmonics played, so the weights hold kMaxCycleHarmonics (framework_plan.md, Section 133.4).
// (Derivation of 230: the most harmonics are played when all 2047 fit below 0.45 fs, at f = 0.45 / 2047 cycles per
// frame; the fade band 0.40 to 0.45 fs is 0.05 wide and holds 0.05 / f = 0.05 x 2047 / 0.45 = 227.4 harmonics, and
// 3 more cover the rounding at its two ends.)
// Each weight is the falling half of a raised cosine (Hann) across the fade band,
// w = 1/2 + (1/2) cos(pi (f_k - 0.40) / 0.05), 1 at 0.40 fs and 0 at 0.45 fs, so a harmonic that crosses the band
// as the frequency changes enters or leaves with a continuous level and slope.
struct FadeWeights {
    uint64_t step;  // 0: none kept (a step of 0 plays nothing)
    double cut;
    uint32_t k0, n;
    double w[kMaxCycleHarmonics];
};
static thread_local FadeWeights t_fade;

static const FadeWeights* fade_weights(uint64_t step, double f, double cut) {
    FadeWeights& c = t_fade;
    if (c.step == step && c.cut == cut) return &c;
    c.step = step;
    c.cut = cut;
    c.n = 0;
    c.k0 = UINT32_MAX;  // no harmonic faded
    const double kmax = 0.45 / f;
    const uint32_t k1 = harmonics_with_cut(
        kmax >= kMaxCycleHarmonics ? kMaxCycleHarmonics : static_cast<uint32_t>(kmax), f, cut);
    const double kf = (0.40 - cut) / f;
    if (!(kf < static_cast<double>(k1))) return &c;
    uint32_t k = kf < 1.0 ? 1u : static_cast<uint32_t>(kf);  // the first k counted above 0.40, as the loop tests it
    while (k > 1 && counted_at(k - 1, f, cut) > 0.40) --k;
    while (k <= k1 && !(counted_at(k, f, cut) > 0.40)) ++k;
    if (k > k1) return &c;
    c.k0 = k;
    c.n = k1 - k + 1;
    for (uint32_t j = 0; j < c.n; ++j) {
        const double fk = counted_at(k + j, f, cut);
        c.w[j] = 0.5 + 0.5 * std::cos(kPi * (fk - 0.40) / 0.05);
    }
    return &c;
}

// Harmonic playback: Re(sum_k w_k C_k z^k) with z = exp(i 2 pi phi), by Horner's rule in double, over the harmonics
// below 0.45 fs at the current frequency; harmonics between 0.40 fs and 0.45 fs are faded by a raised cosine so that
// a change of frequency moves none in or out abruptly. The result is the table's band-limited waveform, without
// aliasing and with the precision of double arithmetic (about K * 1e-16 for K harmonics).
// dphi: the row's phase term as a 64-bit phase (gen_mod.h), which harmonic k takes k times; peak: the step of the row's
// largest frequency deviation, by which the harmonics are counted and faded at the highest instantaneous frequency;
// cut: the row's amplitude part's top line over fs, which the harmonics above the fundamental leave room for.
static double harmonic_value(const Generator* g, const Source* s, uint64_t n, uint64_t dphi = 0, uint64_t peak = 0,
                             double cut = 0.0) {
    const uint64_t P = tone_phase_at(&s->tone, n) + dphi, step = tone_step_at(&s->tone, n) + peak;
    const double f = static_cast<double>(step) / kTwoTo64;  // cycles per frame
    if (!(f > 0.0)) return 0.0;
    // at most the harmonics below 0.45 fs, and kMaxCycleHarmonics a frame (the render thread's budget; plan Section 57)
    uint32_t K = s->n_coef < kMaxCycleHarmonics ? s->n_coef : kMaxCycleHarmonics;
    const double kmax = 0.45 / f;
    if (kmax < K) K = static_cast<uint32_t>(kmax);
    if (K == 0) return 0.0;
    K = harmonics_with_cut(K, f, cut);  // below 0.45 fs - B_m (plan Section 129)
    double zr, zi;
    nco_cos_sin_exact(P, &zr, &zi);
    const FadeWeights* fw = fade_weights(step, f, cut);
    (void)g;
    // the faded harmonics with their kept weights, the rest with 1, by four interleaved chains, the AVX2 and FMA copy
    // on the processors that have them (harmonic_sum.h; framework_plan.md, Section 133.4)
    return harmonic_sum(s->coef, K, fw->n != 0 ? fw->k0 : UINT32_MAX, fw->w, zr, zi);
}

static double table_value(const Generator* g, const Source* s, uint64_t n, uint64_t dphi = 0, uint64_t peak = 0,
                          double cut = 0.0) {
    const float* t = s->table;
    const uint32_t L = s->table_len;
    if (s->table_play == TABLE_NATIVE) return t[(s->coherent ? n : n - s->start_index) % L];
    if (s->table_play == TABLE_HARMONIC) return harmonic_value(g, s, n, dphi, peak, cut);
    double x = static_cast<double>(tone_phase_at(&s->tone, n)) / kTwoTo64 * L;
    uint32_t i = static_cast<uint32_t>(x);
    if (i >= L) i = L - 1;
    double f = x - i;
    double y1 = t[i], y2 = t[(i + 1) % L];
    if (s->table_play == TABLE_LINEAR) return y1 + f * (y2 - y1);
    // Catmull-Rom, the 4-point, 3rd-order Hermite interpolator in Niemitalo's x-form ("Polynomial Interpolators for
    // High-Quality Resampling of Oversampled Audio", 2001, Section 6, p. 43): with his y[-1], y[0], y[1], y[2] =
    // y0, y1, y2, y3 and x = f, c0 = y1, c1 = (y2 - y0) / 2, c2 = y0 - 5 y1 / 2 + 2 y2 - y3 / 2,
    // c3 = (y3 - y0) / 2 + 3 (y1 - y2) / 2 and ((c3 x + c2) x + c1) x + c0. The line below is the same polynomial with
    // the factor 1/2 taken out: 2 c1 = y2 - y0, 2 c2 = 2 y0 - 5 y1 + 4 y2 - y3, 2 c3 = 3 (y1 - y2) + y3 - y0. The
    // indices wrap modulo L because the table is one period.
    double y0 = t[(i + L - 1) % L], y3 = t[(i + 2) % L];  // Catmull-Rom
    return y1 + 0.5 * f * (y2 - y0 + f * (2.0 * y0 - 5.0 * y1 + 4.0 * y2 - y3 + f * (3.0 * (y1 - y2) + y3 - y0)));
}

static void add_to_channels(float* frame, uint32_t channels, uint32_t mask, double v) {
    for (uint32_t c = 0; c < channels; ++c)
        if (mask & (1u << c)) frame[c] += static_cast<float>(v);
}

// A stream (SRC_STREAM; playback.h): this block's frames from the playback ring, read once, at most one ring frame per
// output frame. The client's pause and flush and a ring that runs low (fewer frames than the block and a ramp, while
// the end of the file has not been written) ramp the stream out over the source's ramp time with a raised cosine; a
// paused or starved stream reads nothing, so the file's position holds. A starved one resumes, ramping in, once the
// ring holds the block, the ramp and a low-water mark of 50 ms more (framework_plan.md, Section 48, Eq. 181); running
// low while it plays counts an underrun, waiting for the first frames after a flush does not. A flush empties the
// ring once silent and says so. Each
// channel plays on the outputs and with the gain the header gives it: a changed gain moves linearly over the block, and
// a changed routing fades out on the outputs it leaves and in on those it reaches over the block. A one-channel ring
// passes through the slot's streaming filter (gen_filter.h); a ring of more channels plays unfiltered. Once the end of
// the file has been played, the source ends (its stop index is set, so the generator removes it after the ramp).
// With a row's modulation (gen_mod.h): gain[i] multiplies what it plays (after its filter), and what it plays on its
// first channel is added to record[i]. blk_off and blk_frames place these frames within the render block, whose gain
// and routing moves span the whole block; the moves end with the block's last frame.
static void stream_render(Source* s, uint64_t first, uint32_t frames, float* out, uint32_t ch,
                          const double* gain = nullptr, double* record = nullptr, uint32_t blk_off = 0,
                          uint32_t blk_frames = 0) {
    if (blk_frames == 0) blk_frames = frames;
    const bool block_end = blk_off + frames >= blk_frames;
    PlaybackView* view = s->play;
    if (view == nullptr || frames == 0) return;
    PlaybackHeader* h = view->hdr;
    Ring* r = &view->ring;
    const uint32_t C = s->play_channels;
    uint64_t rd = r->counts->read_count.load(std::memory_order_relaxed);  // this thread's own count
    uint64_t avail = r->counts->write_count.load(std::memory_order_acquire) - rd;
    // The end of file counts only if it was written after the last flush this source has done, the flush whose frames
    // the ring holds: one written before a seek would otherwise end the playback as soon as the seek's flush has
    // emptied the ring (playback.h, playback_eof_mark; race_audit.md, RACE-1).
    const bool eof = playback_eof_holds(h->eof.load(std::memory_order_acquire), s->play_flush_seen);
    const uint64_t request = h->flush_request.load(std::memory_order_acquire);
    const bool flushing = request != s->play_flush_seen;
    const bool paused = h->command.load(std::memory_order_relaxed) != PLAY_RUN;
    const bool run = !paused && !flushing;
    const uint32_t ramp = s->play_ramp;
    if (run && !eof) {
        if (!s->play_starving && avail < static_cast<uint64_t>(frames) + ramp) {
            s->play_starving = 1;
            if (s->play_pos > 0)  // it was playing: the client fell behind
                h->underruns.store(h->underruns.load(std::memory_order_relaxed) + 1, std::memory_order_relaxed);
        } else if (s->play_starving && avail >= static_cast<uint64_t>(frames) + ramp + s->play_low_water) {
            s->play_starving = 0;
        }
    } else if (eof) {
        s->play_starving = 0;
    }
    const bool on = run && !s->play_starving;
    double g0[kPlaybackMaxChannels], g1[kPlaybackMaxChannels];
    uint32_t both[kPlaybackMaxChannels], gone[kPlaybackMaxChannels], added[kPlaybackMaxChannels];
    for (uint32_t c = 0; c < C; ++c) {
        const float gc = playback_gain(h, c);
        g0[c] = s->play_gain[c];
        g1[c] = std::isfinite(gc) && gc >= 0.0f ? gc : s->play_gain[c];
        const uint32_t was = s->play_out[c], now = playback_mask(h, c);
        both[c] = was & now;
        gone[c] = was & ~now;
        added[c] = now & ~was;
    }
    const bool filtered = C == 1 && (s->gf.stream != nullptr || s->gf.fade_frames != 0);
    // With the streaming filter (one channel), the values wait in xb, with their frame's weight and whether it was
    // silent, for gf_stream_block over up to kGfBlock frames, and are then added (plan Section 71).
    double xb[kGfBlock], yb[kGfBlock], wb[kGfBlock];
    bool silent_b[kGfBlock];
    uint32_t nb = 0, ib = 0;
    auto flush = [&]() {
        gf_stream_block(&s->gf, s, first + ib, nb, xb, yb);
        for (uint32_t j = 0; j < nb; ++j) {
            double v = yb[j];
            if (gain != nullptr) v *= gain[ib + j];
            if (record != nullptr) record[ib + j] += v;
            if (v == 0.0) continue;
            float* row = out + static_cast<size_t>(ib + j) * ch;
            if (silent_b[j]) {
                add_to_channels(row, ch, both[0] | added[0], v);
                continue;
            }
            const double w = wb[j];
            if (both[0]) add_to_channels(row, ch, both[0], v);
            if (gone[0]) add_to_channels(row, ch, gone[0], v * (1.0 - w));
            if (added[0]) add_to_channels(row, ch, added[0], v * w);
        }
        nb = 0;
    };
    auto push = [&](uint32_t i, double v, double w, bool silent) {
        if (nb == 0) ib = i;
        xb[nb] = v;
        wb[nb] = w;
        silent_b[nb] = silent;
        if (++nb == kGfBlock) flush();
    };
    uint64_t starved = 0, first_read = UINT64_MAX;
    for (uint32_t i = 0; i < frames; ++i) {
        const uint64_t n = first + i;
        if (n < s->start_index) continue;
        if (s->play_pos == 0 && !on) {  // silent: nothing read
            if (filtered) push(i, 0.0, 0.0, true);  // the filter's own response still plays out
            continue;
        }
        const float* f = nullptr;
        if (avail > 0) {
            f = ring_frame(r, rd);
            if (first_read == UINT64_MAX) first_read = n;
            ++rd;
            --avail;
        } else if (!eof) {
            ++starved;
        }
        if (on && s->play_pos < ramp) ++s->play_pos;
        else if (!on && s->play_pos > 0) --s->play_pos;
        const double shape = s->play_pos >= ramp ? 1.0
                             : 0.5 - 0.5 * std::cos(kPi * static_cast<double>(s->play_pos) / ramp);
        const double w = static_cast<double>(blk_off + i + 1) / blk_frames;
        const double a = s->amplitude * shape * envelope(s, n);
        float* row = out + static_cast<size_t>(i) * ch;
        for (uint32_t c = 0; c < C; ++c) {
            double v = f != nullptr ? a * (g0[c] + (g1[c] - g0[c]) * w) * f[c] : 0.0;
            if (filtered) {  // C == 1
                push(i, v, w, false);
                continue;
            }
            if (gain != nullptr) v *= gain[i];
            if (record != nullptr && c == 0) record[i] += v;
            if (v == 0.0) continue;
            if (both[c]) add_to_channels(row, ch, both[c], v);
            if (gone[c]) add_to_channels(row, ch, gone[c], v * (1.0 - w));
            if (added[c]) add_to_channels(row, ch, added[c], v * w);
        }
    }
    if (nb > 0) flush();
    r->counts->read_count.store(rd, std::memory_order_release);
    for (uint32_t c = 0; c < C && block_end; ++c) {
        s->play_gain[c] = static_cast<float>(g1[c]);
        s->play_out[c] = both[c] | added[c];
    }
    if (starved > 0)
        h->starved_frames.store(h->starved_frames.load(std::memory_order_relaxed) + starved, std::memory_order_relaxed);
    if (first_read != UINT64_MAX && h->start_index.load(std::memory_order_relaxed) == UINT64_MAX)
        h->start_index.store(first_read, std::memory_order_relaxed);
    if (flushing && s->play_pos == 0) {  // silent: drop every frame written for the old position
        rd = r->counts->write_count.load(std::memory_order_acquire);
        r->counts->read_count.store(rd, std::memory_order_release);
        avail = 0;
        s->play_flush_seen = request;
        s->play_starving = 1;  // waits, silent and without an underrun, for the new position's frames
        h->flush_done.store(request, std::memory_order_release);
    }
    PlaybackState state;
    if (eof && !flushing && r->counts->write_count.load(std::memory_order_acquire) == rd) {
        state = PLAY_ENDED;
        if (s->stop_index == UINT64_MAX) s->stop_index = first + frames;
    } else if (first + frames <= s->start_index) {
        state = PLAY_WAITING;
    } else if (s->play_pos > 0) {
        state = PLAY_PLAYING;
    } else if (paused || flushing) {
        state = PLAY_PAUSED;
    } else {
        state = s->play_starving ? PLAY_STARVED : PLAY_PLAYING;
    }
    h->state.store(state, std::memory_order_release);
}

// One source's frames first .. first + frames - 1, added to out (interleaved). With its row's modulation (gen_mod.h):
// gain[i] multiplies what it plays after its filter, phi[i] (rad) is added to a carrier's phase after its filter's
// response at the carrier, peak_hz is the row's largest frequency deviation, by which a harmonic table counts its
// harmonics, and am_top_hz the top line of the row's amplitude part, which a harmonic table's harmonics above the
// fundamental leave room for (plan Section 129); what it plays is added to record[i]. pass_off is the first frame's
// place in the pass block (PassBlock), and blk_off and blk_frames place the frames within the render block, over
// which a control output moves to its newest value and a stream moves its gains.
static void render_source(Generator* g, Source* s, uint64_t first, uint32_t frames, float* out, uint32_t pass_off,
                          uint32_t blk_off, uint32_t blk_frames, const double* gain, const double* phi, double peak_hz,
                          double am_top_hz, double* record) {
    const uint32_t ch = g->channels;
    if (s->kind == SRC_STREAM) {
        stream_render(s, first, frames, out, ch, gain, record, blk_off, blk_frames);
        return;
    }
    // neither a DC source nor a measurement's stepped sine is modulated; only a carrier takes the phase term (plan
    // Section 100.5, Table 233)
    if (s->kind == SRC_DC || s->kind == SRC_STEPPED_SINE) gain = phi = nullptr;
    if (!(s->kind == SRC_TONE || (s->kind == SRC_TABLE && s->table_play == TABLE_HARMONIC))) phi = nullptr;
    const double fs = static_cast<double>(g->sample_rate);
    // the deviation is clamped to 0.49 fs because nco_step requires f < fs / 2 (nco.h); a deviation above 0.45 fs
    // plays no harmonic anyway, since every harmonic is then counted above 0.45 fs. The AM top line is clamped to
    // 0.45 fs, the top of the harmonic band, beyond which a larger cut changes nothing.
    const uint64_t peak = phi != nullptr && peak_hz > 0.0 ? nco_step(peak_hz < 0.49 * fs ? peak_hz : 0.49 * fs, fs) : 0;
    double cut = gain != nullptr && am_top_hz > 0.0 ? (am_top_hz < 0.45 * fs ? am_top_hz : 0.45 * fs) / fs : 0.0;
    if (s->budget_cut > cut) cut = s->budget_cut;  // the harmonics' budget lowers the band further (Section 133.4)
    if (s->kind == SRC_TONE || s->kind == SRC_WAVE || (s->kind == SRC_TABLE && s->table_play != TABLE_NATIVE))
        tone_fold(&s->tone, first);
    // a kind without a period through its slot's streaming filter, its envelope included (gen_filter.h): its values
    // wait in xb for gf_stream_block over up to kGfBlock frames, then go to the channels (plan Section 71)
    const bool filtered = s->gf.stream != nullptr || s->gf.fade_frames != 0;
    double xb[kGfBlock], yb[kGfBlock];
    uint32_t nb = 0, ib = 0;
    auto flush = [&]() {
        gf_stream_block(&s->gf, s, first + ib, nb, xb, yb);
        for (uint32_t j = 0; j < nb; ++j) {
            double v = yb[j];
            if (gain != nullptr) v *= gain[ib + j];  // the row's factor after its filter (gen_mod.h)
            if (record != nullptr) record[ib + j] += v;
            if (v != 0.0) add_to_channels(out + static_cast<size_t>(ib + j) * ch, ch, s->channel_mask, v);
        }
        nb = 0;
    };
    for (uint32_t i = 0; i < frames; ++i) {
        const uint64_t n = first + i;
        if (n < s->start_index) continue;
        const uint64_t dphi = phi != nullptr ? gen_mod_phase64(phi[i]) : 0;
        double v = 0.0;
        switch (s->kind) {
        case SRC_TONE: {
            double e = envelope(s, n);
            if (e != 0.0) v = s->amplitude * e * tone_value(g, s, n, dphi);
            break;
        }
        case SRC_NOISE: {
            double e = envelope(s, n);
            if (e != 0.0) v = s->amplitude * e * noise_value(s, n);
            break;
        }
        case SRC_PINK: {
            double e = envelope(s, n);
            if (e != 0.0) v = s->amplitude * e * pink_value(s, n);
            break;
        }
        case SRC_WAVE: {
            double e = envelope(s, n);
            if (e != 0.0) v = e * wave_value(s, n);
            break;
        }
        case SRC_DC: {
            double e = envelope(s, n);
            v = s->amplitude * e * (s->gf.exact ? gf_dc_gain(&s->gf, n) : 1.0);  // H(0) of the slot's filter
            break;
        }
        case SRC_SWEEP:
            v = sweep_value(g, s, n);
            if (s->ramp_frames > 0 || s->stop_index != UINT64_MAX) v *= envelope(s, n);
            break;
        case SRC_TABLE: {
            double e = envelope(s, n);
            if (e != 0.0) v = s->amplitude * e * table_value(g, s, n, dphi, peak, cut);
            break;
        }
        case SRC_PASS: {
            const PassBlock& p = g->pass;
            const uint32_t r = s->pass_ring;
            const uint32_t k = pass_off + i;  // its place in the pass block
            if (p.data[r] == nullptr || k >= p.frames || s->pass_input >= p.channels) break;
            const double e = envelope(s, n) * p.gate[r][k];
            if (e != 0.0) v = s->amplitude * e * p.data[r][static_cast<size_t>(k) * p.channels + s->pass_input];
            break;
        }
        case SRC_CONTROL: {
            if (!s->ctl_have) break;
            const double e = envelope(s, n);
            // linearly from the value at the block's start to the newest one at its last frame
            const double w = static_cast<double>(blk_off + i + 1) / blk_frames;
            const double x = s->ctl_from + (s->ctl_to - s->ctl_from) * w;
            v = e * (s->amplitude * x + s->ctl_offset);
            break;
        }
        case SRC_STEPPED_SINE: {
            const StepSchedule* st = s->steps;
            uint64_t rel = n - s->start_index;
            if (rel < st->prelude) {
                if (rel < st->pilot) {
                    const uint64_t edge = std::min(rel, st->pilot - 1 - rel);
                    const double fade = edge < st->ramp
                        ? 0.5 - 0.5 * std::cos(kPi * static_cast<double>(edge) / st->ramp) : 1.0;
                    v = s->gf.steps != nullptr  // filtered as a periodic sequence of its own length
                        ? s->amplitude * gf_pilot_value(&s->gf, rel) * envelope(s, n)
                        : s->amplitude * fade * noise_value(s, rel) / std::sqrt(3.0) * envelope(s, n);
                }
                break;
            }
            rel -= st->prelude;
            const uint32_t k = gen_step_at(st, rel);  // the steps may differ in length (plan Section 90)
            if (k >= st->n) break;
            uint64_t u = rel - st->begin[k];
            uint64_t down = st->settle + st->dwell[k];
            if (u >= down + st->ramp) break;  // in the gap
            double e = 1.0;
            if (st->ramp > 0 && u < st->ramp) e = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(u) / st->ramp);
            if (st->ramp > 0 && u >= down)
                e = 0.5 + 0.5 * std::cos(kPi * static_cast<double>(u - down) / st->ramp);
            const double sn = s->gf.steps != nullptr  // |H(f_k)| sin(phi + arg H(f_k))
                ? gf_step_sin(&s->gf, static_cast<uint32_t>(k), u * st->step[k]) : tone_sin(g, u * st->step[k]);
            v = s->amplitude * e * sn * envelope(s, n);
            break;
        }
        default: break;
        }
        if (filtered) {
            if (nb == 0) ib = i;
            xb[nb] = v;
            if (++nb == kGfBlock) flush();
            continue;
        }
        if (gain != nullptr) v *= gain[i];
        if (record != nullptr) record[i] += v;
        if (v != 0.0) add_to_channels(out + static_cast<size_t>(i) * ch, ch, s->channel_mask, v);
    }
    if (nb > 0) flush();
}

// The harmonics all the sources play in a frame stay within kHarmonicsPerSecond / fs, 2047 a frame at 192 kHz (the
// user's choice; framework_plan.md, Section 133.4). When the harmonic sources together would play more, each plays its
// share K r, r being the budget over their sum, its band lowered through the cut that amplitude modulation uses (plan
// Section 129), so that its top harmonics are faded as at 0.45 fs. Counted at the block's first frame, at a modulated
// row's highest frequency and with its sidebands' room, as harmonic_value counts them; a change of the sources moves
// the shares at the next block. g->harmonics_frame keeps the total, for the render thread's timing (output.cpp).
static void harmonic_budget(Generator* g, uint64_t first, uint32_t frames) {
    const double fs = static_cast<double>(g->sample_rate);
    const GenMod* gm = g->mod;
    uint32_t K[kMaxSources] = {};
    double f[kMaxSources] = {}, cut0[kMaxSources] = {};
    uint64_t total = 0;
    for (uint32_t si = 0; si < g->n_sources; ++si) {
        Source* s = &g->src[si];
        s->budget_cut = 0.0;
        if (s->kind != SRC_TABLE || s->table_play != TABLE_HARMONIC || s->n_coef == 0) continue;
        if (s->start_index >= first + frames) continue;  // not playing yet in this block
        uint64_t step = tone_step_at(&s->tone, first);
        double cut = 0.0;
        if (gm != nullptr && gm->on && s->slot < kModRows && gm->row[s->slot].on) {
            const double peak_hz = gen_mod_peak_hz(g, s->slot), am_top_hz = gen_mod_am_top_hz(g, s->slot);
            if (peak_hz > 0.0) step += nco_step(peak_hz < 0.49 * fs ? peak_hz : 0.49 * fs, fs);
            if (am_top_hz > 0.0) cut = (am_top_hz < 0.45 * fs ? am_top_hz : 0.45 * fs) / fs;
        }
        const double fk = static_cast<double>(step) / kTwoTo64;
        if (!(fk > 0.0)) continue;
        uint32_t k = s->n_coef < kMaxCycleHarmonics ? s->n_coef : kMaxCycleHarmonics;
        if (0.45 / fk < static_cast<double>(k)) k = static_cast<uint32_t>(0.45 / fk);
        k = harmonics_with_cut(k, fk, cut);
        K[si] = k;
        f[si] = fk;
        cut0[si] = cut;
        total += k;
    }
    const double budget = kHarmonicsPerSecond / fs;
    if (static_cast<double>(total) <= budget) {
        g->harmonics_frame = static_cast<uint32_t>(total);
        return;
    }
    const double r = budget / static_cast<double>(total);
    uint64_t played = 0;
    for (uint32_t si = 0; si < g->n_sources; ++si) {
        if (K[si] == 0) continue;
        uint32_t share = static_cast<uint32_t>(static_cast<double>(K[si]) * r);
        if (share < 1) share = 1;
        // the cut that leaves `share` harmonics: harmonics_with_cut keeps those up to (0.45 - cut) / f = share + 1/2
        // (it keeps floor((0.45 - cut) / f) of them; aiming at share + 1/2 rather than share puts the bound half a
        // harmonic away from an integer, so rounding in the division cannot drop the last one; solving for the cut
        // gives cut = 0.45 - (share + 1/2) f, the line below)
        const double cut = 0.45 - (static_cast<double>(share) + 0.5) * f[si];
        if (cut > cut0[si]) g->src[si].budget_cut = cut;
        played += share < K[si] ? share : K[si];
    }
    g->harmonics_frame = static_cast<uint32_t>(played);
}

void gen_render(Generator* g, uint64_t first, uint32_t frames, float* out) {
    const uint32_t ch = g->channels;
    std::memset(out, 0, static_cast<size_t>(frames) * ch * sizeof(float));
    harmonic_budget(g, first, frames);
    GenMod* gm = g->mod;
    if (gm == nullptr || !gm->on) {  // no row modulated: every source over the whole block
        for (uint32_t si = 0; si < g->n_sources; ++si)
            render_source(g, &g->src[si], first, frames, out, 0, 0, frames, nullptr, nullptr, 0.0, 0.0, nullptr);
        return;
    }
    // Some row is modulated (gen_mod.h): chunks of kGfBlock frames, in each the rows in the order of gen_mod_order (a
    // row after those that modulate it), each row's factor and phase term computed before its first source, and what
    // each row plays kept for the rows it modulates; then the sources that play in no row.
    uint32_t order[kGfSlots];
    const uint32_t nr = gen_mod_order(g, order);
    for (uint32_t c0 = 0; c0 < frames; c0 += kGfBlock) {
        const uint32_t n = frames - c0 < kGfBlock ? frames - c0 : kGfBlock;
        float* o = out + static_cast<size_t>(c0) * ch;
        for (uint32_t r = 0; r < kGfSlots; ++r) std::memset(gm->out[r], 0, static_cast<size_t>(n) * sizeof(double));
        for (uint32_t r = 0; r < kModRows; ++r) gm->ready[r] = 0;
        for (uint32_t k = 0; k < nr; ++k) {
            const uint32_t r = order[k];
            const bool mod = r < kModRows && gm->row[r].on;
            for (uint32_t si = 0; si < g->n_sources; ++si) {
                Source* s = &g->src[si];
                if (s->slot != r) continue;
                if (mod && !gm->ready[r]) gen_mod_chunk(g, r, first + c0, n, c0);
                render_source(g, s, first + c0, n, o, c0, c0, frames, mod ? gm->gain[r] : nullptr,
                              mod ? gm->phi[r] : nullptr, mod ? gen_mod_peak_hz(g, r) : 0.0,
                              mod ? gen_mod_am_top_hz(g, r) : 0.0, gm->out[r]);
            }
            // a row that plays nothing keeps its integrals going, so that it continues where a new source takes it up
            if (mod && !gm->ready[r]) gen_mod_chunk(g, r, first + c0, n, c0);
        }
        for (uint32_t si = 0; si < g->n_sources; ++si) {
            Source* s = &g->src[si];
            if (s->slot >= kGfSlots)
                render_source(g, s, first + c0, n, o, c0, c0, frames, nullptr, nullptr, 0.0, 0.0, nullptr);
        }
    }
}

bool gen_step_info(const Generator* g, int source, uint32_t k, double* freq_hz, uint64_t* phase_step,
                   uint64_t* step_start, uint64_t* window_start, uint64_t* window_frames) {
    if (source < 0 || static_cast<uint32_t>(source) >= g->n_sources) return false;
    const Source* s = &g->src[source];
    if (s->kind != SRC_STEPPED_SINE || k >= s->steps->n) return false;
    const StepSchedule* st = s->steps;
    *freq_hz = st->freq[k];
    *phase_step = st->step[k];
    *step_start = s->start_index + st->prelude + st->begin[k];
    *window_start = *step_start + st->settle;
    *window_frames = st->dwell[k];
    return true;
}

uint64_t gen_end_index(const Generator* g) {
    uint64_t end = 0;
    for (uint32_t i = 0; i < g->n_sources; ++i) {
        const Source* s = &g->src[i];
        uint64_t e;
        if (s->kind == SRC_STEPPED_SINE)
            e = s->start_index + s->steps->prelude + s->steps->begin[s->steps->n];
        else if (s->kind == SRC_SWEEP)
            e = s->sweep.period > 0 ? UINT64_MAX : s->start_index + s->sweep.frames;
        else if (s->stop_index == UINT64_MAX)
            return UINT64_MAX;
        else
            e = s->stop_index + s->ramp_frames;
        if (e == UINT64_MAX) return UINT64_MAX;
        if (e > end) end = e;
    }
    return end;
}
