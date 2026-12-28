// Scope, spectrum and spectrogram from the frames a StreamReader returns: a port of frontend/scm_client/processing.py
// (see processing.h). The arithmetic is double precision as numpy's is; the scope's history and the traces and rows
// the pages get are float32, as in the Python code.
#include "processing.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>
#include <mutex>
#include <utility>

#include "db_levels.h"
#include "fft.h"

static const double kPi = 3.14159265358979323846;

// ---- windows and helpers ------------------------------------------------------------------------------------------------

// The windows, by the engine's window code, with engine/src/spectrum.cpp's coefficients (window_fill_d, where the
// convention, w = a0 - a1 cos x + a2 cos 2x - ..., a_k = (-1)^k c_k of a source's signed c_k, and the sources are
// given in full):
// [H] G. Heinzel, A. Ruediger, R. Schilling, "Spectrum and spectral density estimation by the Discrete Fourier
//     transform (DFT), including a comprehensive list of window functions and some new flat-top windows",
//     Max-Planck-Institut fuer Gravitationsphysik (Albert-Einstein-Institut), Teilinstitut Hannover, 15 February 2002;
//     no DOI, handle hdl:11858/00-001M-0000-0013-557A-5. Pages are the report's printed page numbers; a copy is kept
//     in notes/framework/sources/distortion/heinzel2/GH_FFT.pdf.
// [S] SciPy 1.18.1, scipy/signal/windows/_windows.py (BSD-3-Clause licence),
//     https://github.com/scipy/scipy/blob/v1.18.1/scipy/signal/windows/_windows.py; line numbers at that tag.
// [K] A. Kapitanov, https://github.com/hukenovs/blackman_harris_win (GPL-3.0 licence), README.md at commit
//     c40ce8078ebe962a15b3f82b6f933950a98685b7, lines 45 to 51.
// [A] H.-H. Albrecht, "A family of cosine-sum windows for high-resolution measurements", Proc. IEEE ICASSP 2001,
//     vol. 5, pp. 3081-3084, https://doi.org/10.1109/ICASSP.2001.940309 (a scan that prints no minus signs).
const char* const kWindowNames[kProcWindows] = {"rect",            "hann",   "blackmanharris", "flattop",
                                                "blackmanharris7", "hft90d", "hft116d",        "hft144d",
                                                "albrecht7"};
// The first zero of each window's response, in bins: rect [H] Section C.1, p. 30 (1.00); hann C.4, p. 31 (2.00);
// blackmanharris C.6, p. 33 (4.00); hft90d D.3.3, p. 46 (5.00); hft116d D.3.4, p. 47 (6.00); hft144d D.3.5, p. 47
// (7.00); flattop and blackmanharris7 the number of terms, 5 and 7: a K-term cosine sum's response vanishes at
// every whole bin from K on, and for these windows nowhere before (framework_plan.md, Section 63); albrecht7 the
// same, 7, as [A] states (zeros at every whole Q >= G + 1, Section 2, p. 3082).
const int kLobeHalfWidth[kProcWindows] = {1, 2, 4, 5, 7, 5, 6, 7, 7};

static const double kRect[] = {1.0};  // [H] Section C.1, p. 30, Eq. 55
static const double kHann[] = {0.5, 0.5};  // [H] Section C.4, p. 31, Eq. 70; [S] hann, line 876
// [H] Section C.6, p. 32, Eq. 80; [S] blackmanharris, line 613
static const double kBH4[] = {0.35875, 0.48829, 0.14128, 0.01168};
// SciPy's flat top: [S] flattop, line 682
static const double kFlattop[] = {0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368};
// The 7-term Blackman-Harris window: [K], lines 45 to 51
static const double kBH7[] = {0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,
                              0.01081174209837, 0.00077658482522, 0.00001388721735};
// Heinzel's flat tops: [H] Section D.3.3, p. 46, Eq. 170; D.3.4, p. 47, Eq. 174; D.3.5, p. 47, Eq. 178
static const double kHFT90D[] = {1.0, 1.942604, 1.340318, 0.440811, 0.043097};
static const double kHFT116D[] = {1.0, 1.9575375, 1.4780705, 0.6367431, 0.1228389, 0.0066288};
static const double kHFT144D[] = {1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360};
// Albrecht's minimum-sidelobe window, 7 terms: [A], Table 1, p. 3084, "7-term window", as printed
static const double kAlbrecht7[] = {2.712203605850388e-001, 4.334446123274422e-001, 2.180041228929303e-001,
                                    6.578534329560609e-002, 1.076186730534183e-002, 7.700127105808265e-004,
                                    1.368088305992921e-005};
static const double* const kCoefs[kProcWindows] = {kRect,   kHann,   kBH4,     kFlattop,  kBH7,
                                                   kHFT90D, kHFT116D, kHFT144D, kAlbrecht7};
// The number of coefficients in each array above (a K-term window has K coefficients a_0 .. a_{K-1}).
static const int kTerms[kProcWindows] = {1, 2, 4, 5, 7, 5, 6, 7, 7};

const char* const kAverageModes[4] = {"linear", "exponential", "peak", "none"};
const char* const kLengths[3] = {"unbounded", "count", "seconds"};
// the cross row's forms, their codes the engine's CrossForm (spectrum.h): the signed real part (Section 96) is the
// engine's only, and the gateway's own spectrum takes it as the real part in dB. The two correlations, codes 3 and 4,
// moved to the correlation page (framework_plan.md, Section 145.9): their names set nothing now.
const char* const kCrossKinds[4] = {"off", "magnitude", "real", "real_signed"};
static const int kCrossCodes[4] = {0, 1, 2, 5};
int cross_form_of(const std::string& name) {
    const int i = name_index(kCrossKinds, 4, name.c_str());
    return i < 0 ? -1 : kCrossCodes[i];
}
const char* cross_name_of(int form) {
    for (int i = 0; i < 4; ++i)
        if (kCrossCodes[i] == form) return kCrossKinds[i];
    return "off";
}

int name_index(const char* const* names, int n, const char* s) {
    if (s == nullptr) return -1;
    for (int i = 0; i < n; ++i)
        if (std::strcmp(names[i], s) == 0) return i;
    return -1;
}

int window_code(const char* name) { return name_index(kWindowNames, kProcWindows, name); }
int window_terms(int kind) { return kind >= 0 && kind < kProcWindows ? kTerms[kind] : 0; }
const double* window_coefs(int kind) { return kind >= 0 && kind < kProcWindows ? kCoefs[kind] : nullptr; }

// The equivalent noise bandwidth in bins of a periodic cosine sum, in closed form. Heinzel defines it as
// NENBW = N S2 / S1^2 with S1 = sum_i w[i] and S2 = sum_i w[i]^2 ([H] Section 8.2, Eq. 21, p. 14). For
// w[i] = sum_k (-1)^k a_k cos(2 pi k i / N), every cosine with 0 < k < N sums to zero over the N points, so S1 = N a0;
// the cosines are orthogonal over the period, sum_i cos(2 pi k i / N) cos(2 pi l i / N) = (N / 2) delta_kl for
// 0 < k, l < N / 2, so S2 = N (a0^2 + sum_{k>=1} a_k^2 / 2) as long as no two of the frequencies k, k + l or |k - l|
// alias, which holds for N > 2 (K - 1). Then NENBW = N S2 / S1^2 = (a0^2 + sum a_k^2 / 2) / a0^2
// = 1 + sum_{k>=1} a_k^2 / (2 a0^2), the expression below. Check: Hann, a = {0.5, 0.5}, gives 1 + 0.25 / 0.5 = 1.5
// bins, [H] Eq. 71, p. 31. (The same closed form is engine/src/spectrum.cpp's, plan Section 63.4, Eq. 249.)
double window_enbw_bins(int kind) {
    const double* a = window_coefs(kind);
    if (a == nullptr) return 0.0;
    double s = 0.0;
    for (int k = 1; k < kTerms[kind]; ++k) s += a[k] * a[k];
    return 1.0 + s / (2.0 * a[0] * a[0]);
}

// The periodic window, w[i] = sum_k (-1)^k a_k cos(k x), x = 2 pi i / n, i = 0 .. n - 1: the same arithmetic as
// engine/src/spectrum.cpp, cosine_sum, so that the gateway's spectra equal the engine's. It equals SciPy's
// get_window(..., fftbins=True): [S] _general_cosine_impl (lines 55-65) evaluates sum_k a_k cos(k fac) at
// fac = -pi + 2 pi i / n, and cos(k (x - pi)) = (-1)^k cos(k x) gives the alternating sign used here (the full
// derivation is in spectrum.cpp above cosine_sum). The cosine of k x is computed directly rather than by a
// recursion, so that its error does not grow with k.
void window_values(int kind, uint32_t n, std::vector<double>* out) {
    out->assign(n, 0.0);
    const double* a = window_coefs(kind);
    if (a == nullptr) return;
    for (uint32_t i = 0; i < n; ++i) {
        const double x = 2.0 * kPi * static_cast<double>(i) / static_cast<double>(n);
        double w = 0.0;
        for (int k = 0; k < kTerms[kind]; ++k) w += (k % 2 ? -1.0 : 1.0) * a[k] * std::cos(k * x);
        (*out)[i] = w;
    }
}

// Round half to even, as numpy.round and Python 3's round() (processing.h gives numpy's documentation): a value
// whose fraction is exactly 0.5 goes to the even neighbour, every other value to the nearer integer. fmod(r, 2) is
// 0 for an even r of either sign (fmod keeps the sign of r, so an odd negative r gives -1, not 0).
double round_half_even(double x) {
    double r = std::floor(x);
    double d = x - r;
    if (d > 0.5) return r + 1.0;
    if (d < 0.5) return r;
    return std::fmod(r, 2.0) == 0.0 ? r : r + 1.0;
}

int64_t hop_from_overlap(int64_t nfft, double overlap) {
    int64_t h = static_cast<int64_t>(round_half_even(static_cast<double>(nfft) * (1.0 - overlap)));
    return h > 1 ? h : 1;
}

int64_t segments_for_seconds(double seconds, double rate, int64_t nfft, int64_t hop) {
    int64_t k = static_cast<int64_t>(std::floor((seconds * rate - static_cast<double>(nfft)) / static_cast<double>(hop))) + 1;
    return k > 1 ? k : 1;
}

// Coherent sampling of a tone (IEEE Std 1241-2010, clause 3.1, Eq. (2), p. 12; processing.h): the nearest whole bin
// k = round(f nfft / fs), kept within 1 .. nfft / 2 - 1, and its frequency k fs / nfft.
double snap_to_fft_bin(double freq_hz, double fs, int64_t nfft, int64_t* bin) {
    if (fs <= 0 || nfft < 4 || !std::isfinite(freq_hz)) {
        *bin = -1;
        return freq_hz;
    }
    int64_t k = static_cast<int64_t>(round_half_even(freq_hz * static_cast<double>(nfft) / fs));
    k = std::max<int64_t>(1, std::min<int64_t>(k, nfft / 2 - 1));
    *bin = k;
    return static_cast<double>(k) * fs / static_cast<double>(nfft);
}

FftRealD* fft_plan_d(uint32_t n, bool reused) {
    static std::mutex mu;
    static std::vector<std::pair<uint64_t, FftRealD*>> plans;  // keyed by n and kind
    // the key packs the length and the kind into one number: n in the bits above bit 0, the kind (reused or not) in
    // bit 0, so that the two plans of one length are told apart
    const uint64_t key = (static_cast<uint64_t>(n) << 1) | (reused ? 1u : 0u);
    std::lock_guard<std::mutex> lock(mu);
    for (auto& p : plans)
        if (p.first == key) return p.second;
    FftRealD* f = reused ? fft_reald_create_reused(n) : fft_reald_create(n);
    if (f != nullptr) plans.push_back({key, f});
    return f;
}

// ---- the scope ----------------------------------------------------------------------------------------------------------

void history_init(ScopeHistory* h, uint32_t channels, uint64_t frames) {
    h->channels = channels;
    h->cap = frames;
    // the slack of a quarter (processing.h, ScopeHistory: a design choice), at least one frame for a tiny history
    h->room = frames + std::max<uint64_t>(frames / 4, 1);
    h->buf.assign(static_cast<size_t>(h->room * channels), 0.0f);
    h->w = 0;
    h->n = 0;
    h->end_index = 0;
    h->epoch = 0;
}

void history_reserve(ScopeHistory* h, uint64_t frames) {
    if (frames <= h->cap) return;
    const uint64_t ch = h->channels, keep = h->n;
    const uint64_t room = frames + std::max<uint64_t>(frames / 4, 1);  // history_init's slack
    std::vector<float> buf(static_cast<size_t>(room * ch), 0.0f);
    if (keep > 0)
        std::memcpy(buf.data(), h->buf.data() + (h->w - keep) * ch, static_cast<size_t>(keep * ch) * sizeof(float));
    h->buf.swap(buf);
    h->cap = frames;
    h->room = room;
    h->w = keep;
}

void history_clear(ScopeHistory* h) {
    h->n = 0;
    h->w = 0;
    h->epoch += 1;
}

void history_add(ScopeHistory* h, uint64_t first_index, const float* data, uint64_t m, bool after_break) {
    if (after_break || first_index != h->end_index) history_clear(h);
    const uint64_t cap = h->cap, ch = h->channels;
    if (m >= cap) {
        std::memcpy(h->buf.data(), data + (m - cap) * ch, static_cast<size_t>(cap * ch) * sizeof(float));
        h->w = cap;
        h->n = cap;
    } else if (m > 0) {
        if (h->w + m > h->room) {  // the slack is full: the frames that stay move to the start
            const uint64_t keep = std::min(h->n, cap - m);
            std::memmove(h->buf.data(), h->buf.data() + (h->w - keep) * ch,
                         static_cast<size_t>(keep * ch) * sizeof(float));
            h->w = keep;
        }
        std::memcpy(h->buf.data() + h->w * ch, data, static_cast<size_t>(m * ch) * sizeof(float));
        h->w += m;
        h->n = std::min(cap, h->n + m);
    }
    h->end_index = first_index + m;
}

const float* history_newest(const ScopeHistory* h, uint64_t frames, uint64_t* got) {
    frames = std::min(frames, h->n);
    *got = frames;
    return h->buf.data() + (h->w - frames) * h->channels;
}

void minmax(const float* y, uint64_t n, uint32_t ch, uint32_t pixels, std::vector<float>* out) {
    out->assign(static_cast<size_t>(ch) * 2 * pixels, 0.0f);
    for (uint32_t p = 0; p < pixels; ++p) {
        // numpy's reduceat: the values from this edge to the next, or the value at the edge if the next is not later.
        // processing.py takes the edges (np.arange(pixels + 1) * n) // pixels and calls np.minimum.reduceat and
        // np.maximum.reduceat with them; numpy 2.3.5, numpy/_core/_add_newdocs.py, ufunc.reduceat (lines 5331-5347,
        // BSD-3-Clause licence) defines the i-th result as the reduction of array[indices[i]:indices[i+1]], the last
        // running to the end of the array, and "if indices[i] >= indices[i + 1], the i-th generalized 'row' is simply
        // array[indices[i]]", which the b = a + 1 below reproduces (it happens when pixels > n).
        uint64_t a = static_cast<uint64_t>(p) * n / pixels;
        uint64_t b = p + 1 < pixels ? static_cast<uint64_t>(p + 1) * n / pixels : n;
        if (b <= a) b = a + 1;
        for (uint32_t c = 0; c < ch; ++c) {
            float lo = y[a * ch + c], hi = lo;
            for (uint64_t i = a + 1; i < b; ++i) {
                float v = y[i * ch + c];
                if (v < lo) lo = v;
                if (v > hi) hi = v;
            }
            (*out)[static_cast<size_t>(c) * 2 * pixels + 2 * p] = lo;
            (*out)[static_cast<size_t>(c) * 2 * pixels + 2 * p + 1] = hi;
        }
    }
}

const char* const kScopeModes[3] = {"auto", "normal", "free"};
const char* const kScopeSlopes[2] = {"rising", "falling"};
const char* const kScopeRuns[3] = {"running", "armed", "stopped"};

static void scope_reset_chain(Scope* s) {
    s->epoch = s->history.epoch;
    s->has_scanned = false;
    s->scanned_to = 0;
    s->accepted.clear();
    s->has_arm = false;
    s->arm_index = 0;
}

// The starting settings are processing.py's (Scope.__init__): a span of 10 ms, auto mode, a rising edge through 0
// on channel 0, a tenth of the span before the trigger and no holdoff; each is a design choice, which the pages
// replace with their own settings at once (the Generator page's preview passes its own, preview.cpp).
void scope_init(Scope* s, double rate, uint32_t channels) {
    s->rate = rate;
    s->channels = channels;
    s->span = 0.01;
    s->mode = SCOPE_AUTO;
    s->level = 0.0;
    s->channel = 0;
    s->slope = SCOPE_RISING;
    s->position = 0.1;
    s->holdoff = 0.0;
    s->run_state = SCOPE_RUNNING;
    // spans up to 1 s with 1.2 s of room for a trigger; a longer span (the preview's, up to 10 s) grows it
    // (scope_configure). Both numbers are design choices of processing.py: 1 s was the largest span then, and the
    // 1.2 s beyond it let a trigger be found that lies up to that long before the newest data while the whole span
    // after it is still held.
    history_init(&s->history, channels, static_cast<uint64_t>(rate * 2.2));
    s->has_last = false;
    s->last = RefScopeTrace{};
    s->last_id = 0;
    s->last_raw.clear();
    s->has_last_raw = false;
    s->last_first_index = -1;
    s->last_seq = 0;
    s->untriggered = 0;
    s->triggered = false;
    scope_reset_chain(s);
    s->has_ref = false;
    s->ref_index0 = s->ref_phase0 = s->ref_step = s->ref_phase = 0;
    s->gen_held = false;
    s->next_trace_s = std::numeric_limits<double>::quiet_NaN();
}

static double clampd(double v, double lo, double hi) { return std::min(std::max(v, lo), hi); }

void scope_configure(Scope* s, double span, int mode, double level, double channel, int slope, double position,
                     double holdoff) {
    const double old_level = s->level, old_holdoff = s->holdoff, old_span = s->span, old_position = s->position;
    const int old_channel = s->channel, old_slope = s->slope, old_mode = s->mode;
    // the span's range, 0.1 ms to 10 s: the scope's and the preview's (interfaces.md, Section 8, messages `scope` and
    // `preview`; framework_plan.md, Section 57, Table 118, "Scope span", 10 s, and Section 105 for the preview); the
    // 0.1 ms lower end is processing.py's, a design choice
    if (!std::isnan(span)) s->span = clampd(span, 1e-4, 10.0);
    // the history keeps the span and 1.2 s of room for a trigger, at least the 2.2 s scope_init gives it (the same
    // product, so that a span up to 1 s leaves it as it is)
    history_reserve(&s->history, static_cast<uint64_t>(s->rate * std::max(2.2, s->span + 1.2)));
    if (mode >= 0 && mode <= 3) s->mode = mode;
    // The level trigger's chain is not kept up while the generator mode is on: it starts again on a change to or from
    // that mode, as at a change of its settings.
    const bool gen_change = s->mode != old_mode && (s->mode == SCOPE_GENERATOR || old_mode == SCOPE_GENERATOR);
    // the level within full scale (-1 .. 1 FS: a sample cannot cross a level beyond it), the channel among the
    // stream's, the position as a fraction of the span; the holdoff's upper end of 1 s is processing.py's, a design
    // choice (the main page's scope, which the engine runs, takes any holdoff, framework_plan.md, Table 118)
    if (!std::isnan(level)) s->level = clampd(level, -1.0, 1.0);
    if (!std::isnan(channel)) s->channel = static_cast<int>(clampd(channel, 0.0, static_cast<double>(s->channels) - 1.0));
    if (slope == 0 || slope == 1) s->slope = slope;
    if (!std::isnan(position)) s->position = clampd(position, 0.0, 1.0);
    if (!std::isnan(holdoff)) s->holdoff = clampd(holdoff, 0.0, 1.0);
    // A slow tone's held trace has the old span and pre-trigger frames: a change of either lets it go, so that the
    // trace shown always has the present ones.
    if (s->span != old_span || s->position != old_position) s->gen_held = false;
    if (s->level != old_level || s->channel != old_channel || s->slope != old_slope || s->holdoff != old_holdoff ||
        gen_change) {
        bool has_arm = s->has_arm;
        int64_t arm = s->arm_index;
        scope_reset_chain(s);  // the accepted triggers depend on these settings
        s->has_arm = has_arm;
        s->arm_index = arm;
    }
}

void scope_set_reference(Scope* s, bool has, uint64_t index0, uint64_t phase0, uint64_t step, uint64_t phase) {
    // The same reference: the same step and chosen phase, and the new (index0, phase0) on the old phase line, as the
    // once-a-second reading of an unchanged tone gives it (uint64 arithmetic, modulo 2^64). Anything else is a new
    // reference, and the trace held for the old one is let go. The phase line: a phase accumulator that adds `step`
    // per frame holds phase0_old + (index0 - index0_old) step (mod 2^64) at frame index0, which is what the unsigned
    // overflow of the expression below computes exactly.
    const bool has_new = has && step != 0;
    if (has_new || s->has_ref) {
        const bool same = has_new && s->has_ref && step == s->ref_step && phase == s->ref_phase &&
                          s->ref_phase0 + (index0 - s->ref_index0) * step == phase0;
        if (!same) s->gen_held = false;
    }
    s->has_ref = has_new;
    s->ref_index0 = has ? index0 : 0;
    s->ref_phase0 = has ? phase0 : 0;
    s->ref_step = has ? step : 0;
    s->ref_phase = phase;
}

// The arithmetic of trig_generator_next (engine/src/trigger.cpp) with ref_delta = 0: one trigger time from the
// reference, then the multiple of the period that brings it to t or just after. Derivation: the phase is
// phi(n) = phase0 + (n - index0) step (mod 2^64), in units of 2^-64 cycle; it equals the chosen phase where
// (n - index0) step = (phase - phase0) mod 2^64 + m 2^64, that is at n = index0 + ((phase - phase0) mod 2^64) / step
// + m 2^64 / step, a fractional frame. 2^64 / step is the period in frames. The unsigned subtraction phase - phase0
// wraps modulo 2^64 by itself, and its conversion to double rounds to 53 bits (a relative error of 2^-53, far below a
// frame for any period the history can hold).
double scope_generator_next(uint64_t index0, uint64_t phase0, uint64_t step, uint64_t phase, double t) {
    if (step == 0) return -1.0;
    const double two64 = 18446744073709551616.0;  // 2^64
    const double period = two64 / static_cast<double>(step);  // frames per cycle
    const double a = static_cast<double>(phase - phase0) / static_cast<double>(step);  // the difference wraps mod 2^64
    const double base = static_cast<double>(index0) + a;  // one trigger time
    const double m = std::ceil((t - base) / period);
    double tt = base + m * period;
    if (tt < t) tt += period;  // rounding
    return tt;
}

void scope_run(Scope* s) {
    s->run_state = SCOPE_RUNNING;
    s->untriggered = 0;
}

void scope_stop(Scope* s) { s->run_state = SCOPE_STOPPED; }

void scope_single(Scope* s) {
    s->run_state = SCOPE_ARMED;
    s->has_arm = true;
    s->arm_index = static_cast<int64_t>(s->history.end_index);
}

void scope_forget_last(Scope* s) { s->has_last = false; }

void scope_feed(Scope* s, uint64_t first_index, const float* data, const DataPiece* pieces, uint32_t n_pieces) {
    for (uint32_t i = 0; i < n_pieces; ++i) {
        const uint64_t a = pieces[i].first_index - first_index;
        history_add(&s->history, pieces[i].first_index, data + a * s->channels, pieces[i].frames, pieces[i].after_break);
    }
}

// Crossings in channel `ch` of y (n frames, whose first has engine index `base`) not examined yet, accepted in time
// order with the holdoff (_crossings and _accept of processing.py). numpy compares the float32 samples with the level
// in float32 (NumPy 2 takes a Python float as float32 against a float32 array), so the comparison here does too.
// A rising crossing lies between frames k - 1 and k when y[k-1] < level <= y[k] (falling: y[k-1] > level >= y[k]);
// its time is placed between the two by linear interpolation, c = (k - 1) + (level - y[k-1]) / (y[k] - y[k-1]), as an
// oscilloscope places its trigger point between samples. The holdoff is an oscilloscope's: after an accepted trigger
// at c, a crossing before c + holdoff fs is not a trigger. The divisor cannot be zero for a crossing (the two samples
// lie on either side of the level); the 1.0 is only a guard.
static void scope_scan(Scope* s, const float* y, int64_t n, int64_t base) {
    int64_t start = s->has_scanned ? std::max<int64_t>(1, s->scanned_to - base) : 1;
    const uint32_t C = s->channels;
    const int ch = s->channel;
    const float lv = static_cast<float>(s->level);
    const double hold = s->holdoff * s->rate;
    for (int64_t k = start; k < n; ++k) {
        const float a = y[(k - 1) * C + ch], b = y[k * C + ch];
        bool hit = s->slope == SCOPE_RISING ? (a < lv && b >= lv) : (a > lv && b <= lv);
        if (!hit) continue;
        const double d = static_cast<double>(b - a);
        const double frac = d != 0 ? (s->level - static_cast<double>(a)) / d : 1.0;
        const double c = static_cast<double>(base + k - 1) + frac;
        if (s->accepted.empty() || c >= s->accepted.back().c + hold) s->accepted.push_back({base + k, c});
    }
    // A bound on the list of accepted triggers: past 4096 entries only the newest 1024 are kept. Both numbers are a
    // design choice; the trace needs only the triggers within the history (2.2 s or more), and dropping the old ones
    // in one block costs one move per 3072 triggers.
    if (s->accepted.size() > 4096) s->accepted.erase(s->accepted.begin(), s->accepted.end() - 1024);
}

const RefScopeTrace* scope_trace(Scope* s, uint32_t pixels) {
    const RefScopeTrace* prev = s->has_last ? &s->last : nullptr;
    if (s->run_state == SCOPE_STOPPED) return prev;
    s->next_trace_s = std::numeric_limits<double>::quiet_NaN();  // set below while the phase trigger waits
    ScopeHistory* h = &s->history;
    if (h->epoch != s->epoch) {  // a break: the triggers found before it no longer apply
        bool has_arm = s->has_arm;
        int64_t arm = s->arm_index;
        scope_reset_chain(s);
        s->has_arm = has_arm;
        s->arm_index = arm;
    }
    // the span in frames, at least 2 so that a trace has a slope and a sample interval; the frames before the trigger
    const int64_t n_span = std::max<int64_t>(2, static_cast<int64_t>(round_half_even(s->span * s->rate)));
    const int64_t n_pre = static_cast<int64_t>(round_half_even(s->position * static_cast<double>(n_span)));
    if (static_cast<int64_t>(h->n) < n_span) return prev;
    uint64_t got = 0;
    const float* y = history_newest(h, h->n, &got);
    const int64_t n = static_cast<int64_t>(got);
    const int64_t end = static_cast<int64_t>(h->end_index);
    const int64_t base = end - n;  // engine index of y[0]
    const uint32_t C = s->channels;
    int64_t s0 = 0;
    double x0 = -static_cast<double>(n_pre) / s->rate;
    if (s->mode == SCOPE_FREE) {
        if (s->run_state == SCOPE_ARMED) {  // single, free running: the first full span after the arming
            s0 = std::max(s->arm_index, base);
            if (s0 + n_span > end) return prev;
        } else {
            s0 = end - n_span;
        }
    } else if (s->mode == SCOPE_GENERATOR) {
        // The phase trigger: the trace starts at floor(t_m) + 1 - n_pre, which lies at or after base for t_m >= lo, and
        // ends within the history for t_m < lim. Running, the newest t_m below lim; with Single armed, the first at or
        // after the arming (its frame after the trigger then follows the arming, as for the level trigger).
        bool found = false;
        double tm = -1.0;
        if (s->has_ref) {
            const double lo = static_cast<double>(base + n_pre - 1), lim = static_cast<double>(end - n_span + n_pre);
            // frames per cycle, 2^64 / step (18446744073709551616 = 2^64, the phase's full cycle)
            const double period = 18446744073709551616.0 / static_cast<double>(s->ref_step);
            if (s->run_state == SCOPE_ARMED) {
                tm = scope_generator_next(s->ref_index0, s->ref_phase0, s->ref_step, s->ref_phase,
                                          std::max(lo, static_cast<double>(s->arm_index)));
            } else {
                tm = scope_generator_next(s->ref_index0, s->ref_phase0, s->ref_step, s->ref_phase, lim - period);
                if (tm >= lim) tm -= period;
            }
            if (tm >= lo && tm < lim) {
                s0 = static_cast<int64_t>(std::floor(tm)) + 1 - n_pre;
                found = s0 >= base && s0 + n_span <= end;  // also against the rounding of the doubles
            }
        }
        s->triggered = found;
        if (found) {
            x0 = (static_cast<double>(s0) - tm) / s->rate;
            s->untriggered = 0;
            s->gen_held = true;  // a phase-triggered trace for the present reference
        } else {
            if (s->has_ref) {
                // The next trace: the first t_m at or after lim; its trace ends at floor(t_m) + 1 - n_pre + n_span,
                // which the history reaches that many frames after its present end.
                const double lim = static_cast<double>(end - n_span + n_pre);
                const double tn = scope_generator_next(s->ref_index0, s->ref_phase0, s->ref_step, s->ref_phase, lim);
                const double done = std::floor(tn) + 1.0 - static_cast<double>(n_pre) + static_cast<double>(n_span);
                s->next_trace_s = std::max(0.0, done - static_cast<double>(end)) / s->rate;
            }
            // A slow tone (a period longer than the history less the span): once a phase-triggered trace was taken for
            // the present reference, it stays until the next t_m gives a full trace, rather than running free.
            if (s->gen_held && prev != nullptr) return prev;
            if (s->run_state == SCOPE_ARMED) return prev;
            s->untriggered += 1;
            if (s->untriggered < 10) return prev;  // as auto: keep the last trace for a third of a second
                                                   // (10 passes at the default 30 a second; processing.h, Scope)
            s0 = end - n_span;
            x0 = -static_cast<double>(n_pre) / s->rate;
        }
    } else {
        scope_scan(s, y, n, base);
        s->has_scanned = true;
        s->scanned_to = end;
        // Accepted triggers with n_pre frames of data before them and a full span after their start.
        const ScopeAccepted* pick = nullptr;
        for (const ScopeAccepted& t : s->accepted) {
            if (!(t.k - n_pre >= base && t.k - n_pre + n_span <= end)) continue;
            if (s->run_state == SCOPE_ARMED) {
                if (t.k > s->arm_index) {
                    pick = &t;  // the first trigger after the arming
                    break;
                }
            } else {
                pick = &t;  // the newest
            }
        }
        s->triggered = pick != nullptr;
        if (pick != nullptr) {
            s0 = pick->k - n_pre;
            x0 = (static_cast<double>(s0) - pick->c) / s->rate;
            s->untriggered = 0;
        } else {
            if (s->mode == SCOPE_NORMAL || s->run_state == SCOPE_ARMED) return prev;
            s->untriggered += 1;
            if (s->untriggered < 10) return prev;  // auto: keep the last trace for a third of a second
                                                   // (10 passes at the default 30 a second; processing.h, Scope)
            s0 = end - n_span;
            x0 = -static_cast<double>(n_pre) / s->rate;
        }
    }
    if (s->run_state == SCOPE_ARMED) s->run_state = SCOPE_STOPPED;
    const float* seg = y + (s0 - base) * C;
    s->last_raw.assign(seg, seg + n_span * C);  // the raw frames of the trace, for the waveform measurements
    s->has_last_raw = true;
    s->last_first_index = s0;
    s->last_seq += 1;
    const double dx = 1.0 / s->rate;
    RefScopeTrace& t = s->last;
    t.x0 = x0;
    t.channels = C;
    // Above two values per pixel the trace goes as minimum-maximum pairs, one pair per pixel column (interfaces.md,
    // Section 8, message `scope`, `pixels`): a pair holds two values, so below that the raw samples are no more.
    if (n_span > 2 * static_cast<int64_t>(pixels)) {
        t.dx = static_cast<double>(n_span) * dx / pixels;
        t.minmax = true;
        t.points = 2 * pixels;
        minmax(seg, static_cast<uint64_t>(n_span), C, pixels, &t.values);
    } else {
        t.dx = dx;
        t.minmax = false;
        t.points = static_cast<uint32_t>(n_span);
        t.values.resize(static_cast<size_t>(C) * n_span);
        for (uint32_t c = 0; c < C; ++c)
            for (int64_t i = 0; i < n_span; ++i) t.values[static_cast<size_t>(c) * n_span + i] = seg[i * C + c];
    }
    s->has_last = true;
    s->last_id += 1;
    return &s->last;
}

// ---- the spectrogram ----------------------------------------------------------------------------------------------------

const double kSgramOverlaps[4] = {0.0, 0.5, 0.75, 0.875};
const uint32_t kSgramMaxRows[5] = {100, 50, 25, 10, 5};

static void sgram_setup(Spectrogram* g) {
    window_values(g->window_kind, g->nfft, &g->w);
    g->sum_w = 0.0;
    for (double v : g->w) g->sum_w += v;
    // the hop of the offered overlaps (0 to 0.875 of a length of 16 or more) is at least 2 frames, so no guard of 1
    g->hop = static_cast<uint32_t>(round_half_even(g->nfft * (1.0 - g->overlap)));
    // Segments come rate / hop times a second; combining ceil((rate / hop) / max_rows) of them into one row keeps the
    // rows at or below max_rows a second (framework_plan.md, Section 156.7).
    g->average = std::max<uint32_t>(1, static_cast<uint32_t>(std::ceil(g->rate / g->hop / g->max_rows)));
    g->seg.assign(g->nfft, 0.0);
    g->fill = 0;
    g->has_next = false;
    g->next_index = 0;
    g->acc.assign(g->nfft / 2 + 1, 0.0);
    g->db.assign(g->nfft / 2 + 1, 0.0);
    g->acc_n = 0;
    g->after_break = true;
    g->rows.clear();
    g->flags.clear();
    g->times.clear();
    g->plan = fft_plan_d(g->nfft, true);
    g->x.assign(g->nfft, 0.0);
    g->X.assign(2 * (g->nfft / 2 + 1), 0.0);
    g->work.assign(g->nfft, 0.0);
    g->version += 1;
}

// The starting settings are processing.py's (Spectrogram: 2048 points, Hann, an overlap of 0.75, channel 0), design
// choices that the main page replaces with its own.
void spectrogram_init(Spectrogram* g, double rate, uint32_t channels) {
    g->rate = rate;
    g->channels = channels;
    g->version = 0;
    g->nfft = 2048;
    g->window_kind = 1;  // hann
    g->overlap = 0.75;
    g->channel = 0;
    g->max_rows = kSgramMaxRowsPerS;
    g->peak = false;
    sgram_setup(g);
}

void spectrogram_free(Spectrogram* g) {
    g->w.clear();
    g->seg.clear();
    g->acc.clear();
    g->rows.clear();
    g->x.clear();
    g->X.clear();
    g->work.clear();
    g->plan = nullptr;  // plans are shared (fft_plan_d)
}

void spectrogram_configure(Spectrogram* g, double nfft, const char* window, double overlap, double channel,
                           double max_rows, const char* combine) {
    uint32_t n_nfft = g->nfft, n_ch = g->channel, n_max = g->max_rows;
    int n_win = g->window_kind;
    double n_ov = g->overlap;
    bool n_peak = g->peak;
    if (!std::isnan(max_rows))
        for (uint32_t r : kSgramMaxRows)
            if (max_rows == r) n_max = r;
    if (combine != nullptr) {
        if (std::strcmp(combine, "mean") == 0) n_peak = false;
        if (std::strcmp(combine, "peak") == 0) n_peak = true;
    }
    if (!std::isnan(nfft)) {
        int64_t n = static_cast<int64_t>(nfft);
        // any power of two from 16 (plan Section 57, Table 118, "Spectrogram FFT", 16 to 2^24); a row's bytes times
        // the rows a second stay the same at any length, and 2^24 keeps the transform's buffers in reason (a design
        // choice: 2^24 doubles are 128 MiB per buffer)
        if (n > 0 && (n & (n - 1)) == 0 && n >= 16 && n <= (1 << 24)) n_nfft = static_cast<uint32_t>(n);
    }
    int wk = window_code(window);
    if (wk >= 0) n_win = wk;
    if (!std::isnan(overlap))
        for (double o : kSgramOverlaps)
            if (overlap == o) n_ov = o;
    if (!std::isnan(channel)) {
        double c = std::trunc(channel);
        n_ch = static_cast<uint32_t>(clampd(c, 0.0, static_cast<double>(g->channels) - 1.0));
    }
    if (n_nfft != g->nfft || n_win != g->window_kind || n_ov != g->overlap || n_ch != g->channel ||
        n_max != g->max_rows || n_peak != g->peak) {
        g->nfft = n_nfft;
        g->window_kind = n_win;
        g->overlap = n_ov;
        g->channel = n_ch;
        g->max_rows = n_max;
        g->peak = n_peak;
        sgram_setup(g);
    }
}

double spectrogram_row_interval(const Spectrogram* g) { return static_cast<double>(g->average) * g->hop / g->rate; }

uint32_t spectrogram_bins(const Spectrogram* g) { return g->nfft / 2 + 1; }

static void sgram_segment_done(Spectrogram* g, uint64_t end_index) {
    const uint32_t N = g->nfft, B = N / 2 + 1;
    double mean = 0.0;
    for (uint32_t i = 0; i < N; ++i) mean += g->seg[i];
    mean /= N;
    // the segment's mean removed before the window: SciPy's detrend='constant' (processing.h)
    for (uint32_t i = 0; i < N; ++i) g->x[i] = (g->seg[i] - mean) * g->w[i];
    fft_reald_forward(g->plan, g->x.data(), g->X.data(), g->work.data());
    // An isolated sine at an interior bin has |X| = A sum(w)/2. Folding its negative bin gives
    // A^2/2 after the coherent-gain correction. Combine that linear power (the mean, or with peak each bin's largest)
    // before converting to dBFS.
    // In formulas: p_k = |X_k|^2 / S1^2, doubled for 0 < k < nfft / 2, S1 = sum(w): SciPy's scaling='spectrum'
    // (scipy/signal/_spectral_py.py at v1.18.1, _spectral_helper, lines 2276-2277 and 2316-2322) and Heinzel's Eq. 23,
    // p. 15, except at DC and Nyquist (processing.h). scipy.signal.spectrogram gives this power for each segment;
    // combining several segments into one row is this program's (framework_plan.md, Section 156.7). The dB floor of
    // 0.5e-30 FS^2 below is 10 log10(0.5e-30 / 0.5)
    // = -300 dBFS, a design choice far below any signal, which keeps the logarithm finite for an empty bin.
    const double s2 = g->sum_w * g->sum_w;
    for (uint32_t k = 0; k < B; ++k) {
        double p = (g->X[2 * k] * g->X[2 * k] + g->X[2 * k + 1] * g->X[2 * k + 1]) / s2;
        if (k > 0 && k < B - 1) p *= 2.0;
        if (!g->peak) g->acc[k] += p;
        else if (p > g->acc[k]) g->acc[k] = p;
    }
    g->acc_n += 1;
    if (g->acc_n == g->average) {
        size_t at = g->rows.size();
        g->rows.resize(at + B);
        // The row's powers, then 10 log10(p / 0.5) = 10 log10(2 p) of all of them at once through the compiler's vector
        // log10 (engine/src/db_levels.h; performance_review.md, "The dB conversion timed"), floored where 2 p is not
        // above 1e-30 as std::max(p, 0.5e-30) floored it; a NaN, which std::max passed through, is put back as NaN.
        for (uint32_t k = 0; k < B; ++k) g->db[k] = g->peak ? g->acc[k] : g->acc[k] / g->average;
        db_levels(g->db.data(), 2.0, B, &g->rows[at], g->db.data());
        for (uint32_t k = 0; k < B; ++k)
            if (std::isnan(g->acc[k])) g->rows[at + k] = std::numeric_limits<float>::quiet_NaN();
        g->flags.push_back(g->after_break ? 1 : 0);
        g->times.push_back(static_cast<double>(end_index) / g->rate);
        g->after_break = false;
        std::fill(g->acc.begin(), g->acc.end(), 0.0);
        g->acc_n = 0;
        // past kSgramPendingMax + kSgramPendingSlack waiting rows the oldest go in one move, down to kSgramPendingMax
        // (processing.h)
        if (g->flags.size() > static_cast<size_t>(kSgramPendingMax + kSgramPendingSlack)) {
            const size_t drop = g->flags.size() - static_cast<size_t>(kSgramPendingMax);
            g->rows.erase(g->rows.begin(), g->rows.begin() + static_cast<std::ptrdiff_t>(drop * B));
            g->flags.erase(g->flags.begin(), g->flags.begin() + static_cast<std::ptrdiff_t>(drop));
            g->times.erase(g->times.begin(), g->times.begin() + static_cast<std::ptrdiff_t>(drop));
        }
    }
    // the next segment starts hop frames later: its first N - hop frames are this one's last, moved to the front
    const uint32_t keep = N - g->hop;
    if (keep > 0) std::memmove(g->seg.data(), g->seg.data() + g->hop, keep * sizeof(double));
    g->fill = keep;
}

void spectrogram_feed(Spectrogram* g, uint64_t first_index, const float* data, const DataPiece* pieces,
                      uint32_t n_pieces) {
    const uint32_t ch = g->channel, C = g->channels;
    for (uint32_t p = 0; p < n_pieces; ++p) {
        const uint64_t p_first = pieces[p].first_index, p_frames = pieces[p].frames;
        if (pieces[p].after_break || !g->has_next || p_first != g->next_index) {
            g->fill = 0;
            std::fill(g->acc.begin(), g->acc.end(), 0.0);
            g->acc_n = 0;
            g->after_break = true;
        }
        const float* d = data + (p_first - first_index) * C;
        uint64_t i = 0;
        while (i < p_frames) {
            uint64_t m = std::min<uint64_t>(p_frames - i, g->nfft - g->fill);
            for (uint64_t j = 0; j < m; ++j) g->seg[g->fill + j] = d[(i + j) * C + ch];
            g->fill += static_cast<uint32_t>(m);
            i += m;
            if (g->fill == g->nfft) sgram_segment_done(g, p_first + i);
        }
        g->has_next = true;
        g->next_index = p_first + p_frames;
    }
}

bool spectrogram_take(Spectrogram* g, std::vector<float>* rows, std::vector<uint8_t>* flags, double* t0) {
    if (g->flags.empty()) return false;
    rows->swap(g->rows);
    flags->swap(g->flags);
    *t0 = g->times[0];
    g->rows.clear();
    g->flags.clear();
    g->times.clear();
    return true;
}

// ---- the spectrum -------------------------------------------------------------------------------------------------------

static void spec_setup(Spectrum* s) {
    window_values(s->window_kind, s->nfft, &s->w);
    s->sum_w = 0.0;
    double sw2 = 0.0;
    for (double v : s->w) {
        s->sum_w += v;
        sw2 += v * v;
    }
    // NENBW = N S2 / S1^2 ([H] Section 8.2, Eq. 21, p. 14), from the window's own sums: the closed form of
    // window_enbw_bins up to rounding
    s->enbw_bins = s->nfft * sw2 / (s->sum_w * s->sum_w);
    s->hop = hop_from_overlap(s->nfft, s->overlap);
    s->seg.clear();
    s->seg.shrink_to_fit();
    s->fill = 0;
    s->has_next = false;
    s->next_index = 0;
    const uint32_t B = s->nfft / 2 + 1;
    s->scale.assign(B, 2.0 / (s->sum_w * s->sum_w));
    s->scale[0] = s->scale[B - 1] = 1.0 / (s->sum_w * s->sum_w);  // DC and Nyquist are not doubled
    s->plan = fft_plan_d(s->nfft, true);
    s->x.clear();
    s->X.clear();
    s->work.clear();
    spectrum_clear(s);
}

// The starting settings: 8192 points, SciPy's flat top, an overlap of a half, a linear average without a bound,
// 100 segments or 1 s when a length is chosen, no cross-spectrum. Each is a design choice; processing.py's Spectrum
// starts with the same values except the window, hft144d there. The Generator page's preview, the one user of this
// spectrum, sets its own (preview.cpp, monitor_configure).
void spectrum_init(Spectrum* s, double rate, uint32_t channels) {
    s->rate = rate;
    s->channels = channels;
    s->nfft = 8192;
    s->window_kind = 3;  // flattop
    s->overlap = 0.5;
    s->mode = SPEC_LINEAR;
    s->length_by = LEN_UNBOUNDED;
    s->count = 100;
    s->seconds = 1.0;
    s->cross = XS_OFF;
    s->pair[0] = 0;
    s->pair[1] = channels > 1 ? 1 : static_cast<int>(channels) - 1;
    s->invert = false;
    s->hold = false;
    s->version = 0;
    spec_setup(s);
}

void spectrum_free(Spectrum* s) {
    s->w.clear();
    s->seg.clear();
    s->scale.clear();
    s->acc.clear();
    s->accx.clear();
    s->x.clear();
    s->X.clear();
    s->work.clear();
    s->plan = nullptr;
}

void spectrum_configure(Spectrum* s, double nfft, int window_kind, int mode, int length_by, double count,
                        double seconds, int cross, bool has_pair, double pair_a, double pair_b, double overlap) {
    bool setup = false, clear = false;
    // the ranges of the main page's message (plan Section 57): overlap below 1, count 32 bits, time above 0
    if (!std::isnan(overlap) && overlap >= 0.0 && overlap < 1.0 && overlap != s->overlap) {
        s->overlap = overlap;
        setup = true;
    }
    if (!std::isnan(nfft)) {
        int64_t n = static_cast<int64_t>(nfft);
        // a power of two from 256 to 2^19 = 524288, the engine's spectrum slot (kMaxNfft; framework_plan.md, Section
        // 57, Table 118, "Spectrum FFT"); the lower end of 256 is processing.py's, a design choice
        if ((n & (n - 1)) == 0 && n >= 256 && n <= (1 << 19) && n != s->nfft) {  // the engine's 524288
            s->nfft = static_cast<uint32_t>(n);
            setup = true;
        }
    }
    if (window_kind >= 0 && window_kind < kProcWindows && window_kind != s->window_kind) {
        s->window_kind = window_kind;
        setup = true;
    }
    if (mode >= 0 && mode <= 3 && mode != s->mode) {
        s->mode = mode;
        clear = true;
    }
    if (length_by >= 0 && length_by <= 2) s->length_by = length_by;
    // the count up to 2^32 - 1 = 4294967295, the engine's 32-bit count (Table 118, "Average count / time"); the time
    // above 0 (Table 118), here from 1e-9 s to 1e12 s, both ends a design choice
    if (!std::isnan(count)) s->count = static_cast<int64_t>(clampd(std::trunc(count), 1.0, 4294967295.0));
    if (!std::isnan(seconds)) s->seconds = clampd(seconds, 1e-9, 1e12);
    if (cross >= 0 && cross <= 2 && cross != s->cross) {
        s->cross = cross;
        clear = true;
    }
    if (has_pair) {
        const int64_t a = static_cast<int64_t>(pair_a), b = static_cast<int64_t>(pair_b);
        const int64_t C = s->channels;
        if (a >= 0 && a < C && b >= 0 && b < C && a != b && (a != s->pair[0] || b != s->pair[1])) {
            s->pair[0] = static_cast<int>(a);
            s->pair[1] = static_cast<int>(b);
            clear = true;
        }
    }
    if (s->channels < 2) s->cross = XS_OFF;  // a cross-spectrum needs two channels
    if (setup)
        spec_setup(s);
    else if (clear)
        spectrum_clear(s);
}

void spectrum_set_invert(Spectrum* s, bool invert) {
    if (invert == s->invert) return;
    s->invert = invert;
    spectrum_clear(s);
}

void spectrum_clear(Spectrum* s) {
    s->has_acc = false;
    s->acc.clear();
    s->has_accx = false;
    s->accx.clear();
    s->segments = 0;
    s->total = 0;
    s->hold = false;
    s->version += 1;
}

int64_t spectrum_target(const Spectrum* s) {
    if (s->length_by == LEN_SECONDS) return segments_for_seconds(s->seconds, s->rate, s->nfft, s->hop);
    if (s->length_by == LEN_UNBOUNDED && s->mode == SPEC_LINEAR) return 0;
    return s->count;
}

bool spectrum_complete(const Spectrum* s) {
    int64_t t = spectrum_target(s);
    return s->mode == SPEC_LINEAR && t > 0 && s->segments >= t;
}

double spectrum_equivalent_segments(const Spectrum* s) {
    const int64_t m = s->segments, n = spectrum_target(s);
    if (s->mode != SPEC_EXPONENTIAL || n <= 0 || m <= n) return static_cast<double>(m);
    const double a = 1.0 / static_cast<double>(n);
    const double steady = a / (2.0 - a);
    // For independent segments the equivalent count is 1/sum(weights^2). After the arithmetic mean
    // of n frames, each EMA update scales that squared sum by (1-a)^2 and adds a^2.
    // Derivation: an average sum_j c_j x_j of independent segments of equal variance sigma^2, with sum_j c_j = 1, has
    // the variance sigma^2 sum_j c_j^2, the variance of a plain mean of 1 / sum_j c_j^2 segments. After the mean of
    // n segments the weights are 1/n each, so S_0 = n (1/n)^2 = 1/n = a. Each exponential update, acc += (p - acc) a,
    // multiplies every old weight by (1 - a) and gives the new segment the weight a: S_{k+1} = (1 - a)^2 S_k + a^2.
    // Its fixed point is S* = a^2 / (1 - (1 - a)^2) = a / (2 - a) ("steady"), and S_k = S* + (S_0 - S*) (1 - a)^(2k)
    // with k = m - n updates, so the count is 1 / S_k, which tends to (2 - a) / a = 2N - 1 segments.
    return 1.0 / (steady + (a - steady) * std::pow(1.0 - a, static_cast<double>(2 * (m - n))));
}

// m segments of nfft frames started hop frames apart span (m - 1) hop + nfft frames of continuous data.
double spectrum_data_seconds(const Spectrum* s) {
    return s->segments == 0 ? 0.0 : (static_cast<double>(s->segments - 1) * s->hop + s->nfft) / s->rate;
}

static void spec_segment_done(Spectrum* s) {
    const uint32_t N = s->nfft, B = N / 2 + 1, C = s->channels;
    if (!(spectrum_complete(s) || s->hold)) {
        s->x.resize(N);
        s->work.resize(N);
        s->X.resize(static_cast<size_t>(C) * 2 * B);
        std::vector<double> p(static_cast<size_t>(C) * B);
        for (uint32_t c = 0; c < C; ++c) {
            double mean = 0.0;
            for (uint32_t i = 0; i < N; ++i) mean += s->seg[static_cast<size_t>(i) * C + c];
            mean /= N;
            for (uint32_t i = 0; i < N; ++i) s->x[i] = (s->seg[static_cast<size_t>(i) * C + c] - mean) * s->w[i];
            double* X = s->X.data() + static_cast<size_t>(c) * 2 * B;
            fft_reald_forward(s->plan, s->x.data(), X, s->work.data());
            for (uint32_t k = 0; k < B; ++k) p[static_cast<size_t>(c) * B + k] = X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1];
        }
        const int64_t m = s->segments, n = spectrum_target(s);
        // The running mean: acc_{m+1} = acc_m + (p - acc_m) / (m + 1) is the mean of m + 1 segments without their sum,
        // the on-line recurrence for a mean of P. Pebay, "Formulas for robust, one-pass parallel computation of
        // covariances and arbitrary-order statistical moments", Sandia report SAND2008-6212 (2008),
        // https://doi.org/10.2172/1028931, Eq. (1.1), p. 7, where it is credited to B. P. Welford, "Note on a method
        // for calculating corrected sums of squares and products", Technometrics 4(3), 419-420 (1962),
        // https://doi.org/10.1080/00401706.1962.10490022. The exponential average keeps that mean until n segments and
        // then the fixed weight 1/n, a time constant of n segments (processing.h).
        double w = 1.0 / static_cast<double>(m + 1);  // the mean of m + 1 segments
        if (s->mode == SPEC_EXPONENTIAL && n > 0 && m + 1 > n) w = 1.0 / static_cast<double>(n);
        const bool replace = s->mode == SPEC_NONE || m == 0 || !s->has_acc;
        if (replace) {
            s->acc = p;
            s->has_acc = true;
        } else if (s->mode == SPEC_PEAK) {
            for (size_t i = 0; i < p.size(); ++i) s->acc[i] = std::max(s->acc[i], p[i]);
        } else {
            for (size_t i = 0; i < p.size(); ++i) s->acc[i] += (p[i] - s->acc[i]) * w;
        }
        if (s->cross != XS_OFF) {
            const double* Xa = s->X.data() + static_cast<size_t>(s->pair[0]) * 2 * B;
            const double* Xb = s->X.data() + static_cast<size_t>(s->pair[1]) * 2 * B;
            if (replace || !s->has_accx) s->accx.assign(2 * B, 0.0);
            for (uint32_t k = 0; k < B; ++k) {
                const double ar = Xa[2 * k], ai = Xa[2 * k + 1], br = Xb[2 * k], bi = Xb[2 * k + 1];
                const double sign = s->invert ? -1.0 : 1.0;  // channel b inverted: conj(X_a) (-X_b) (Section 85.6)
                const double cr = sign * (ar * br + ai * bi), ci = sign * (ar * bi - ai * br);  // conj(X_a) X_b
                if (replace || !s->has_accx) {
                    s->accx[2 * k] = cr;
                    s->accx[2 * k + 1] = ci;
                } else {
                    s->accx[2 * k] += (cr - s->accx[2 * k]) * w;
                    s->accx[2 * k + 1] += (ci - s->accx[2 * k + 1]) * w;
                }
            }
            s->has_accx = true;
        }
        s->segments = s->mode == SPEC_NONE ? 1 : m + 1;
        s->total += 1;
    }
    const int64_t keep = static_cast<int64_t>(N) - s->hop;
    if (keep > 0) std::memmove(s->seg.data(), s->seg.data() + s->hop * C, static_cast<size_t>(keep) * C * sizeof(double));
    s->fill = static_cast<uint32_t>(keep > 0 ? keep : 0);
}

static void spec_alloc(Spectrum* s) {
    const size_t n = static_cast<size_t>(s->nfft) * s->channels;
    if (s->seg.size() != n) s->seg.assign(n, 0.0);
}

void spectrum_feed(Spectrum* s, uint64_t first_index, const float* data, const DataPiece* pieces, uint32_t n_pieces) {
    spec_alloc(s);
    const uint32_t C = s->channels;
    for (uint32_t p = 0; p < n_pieces; ++p) {
        const uint64_t p_first = pieces[p].first_index, p_frames = pieces[p].frames;
        if (pieces[p].after_break || !s->has_next || p_first != s->next_index) s->fill = 0;
        const float* d = data + (p_first - first_index) * C;
        uint64_t i = 0;
        while (i < p_frames) {
            uint64_t m = std::min<uint64_t>(p_frames - i, s->nfft - s->fill);
            for (uint64_t j = 0; j < m * C; ++j) s->seg[static_cast<size_t>(s->fill) * C + j] = d[i * C + j];
            s->fill += static_cast<uint32_t>(m);
            i += m;
            if (s->fill == s->nfft) spec_segment_done(s);
        }
        s->has_next = true;
        s->next_index = p_first + p_frames;
    }
}

bool spectrum_feed_triggered(Spectrum* s, const float* frames, uint64_t n) {
    if (n < s->nfft) return false;
    spec_alloc(s);
    const size_t m = static_cast<size_t>(s->nfft) * s->channels;
    for (size_t j = 0; j < m; ++j) s->seg[j] = frames[j];
    s->fill = s->nfft;
    spec_segment_done(s);
    s->fill = 0;
    return true;
}

bool spectrum_power(const Spectrum* s, std::vector<double>* p) {
    if (!s->has_acc) return false;
    const uint32_t B = s->nfft / 2 + 1;
    p->resize(s->acc.size());
    for (size_t i = 0; i < s->acc.size(); ++i) (*p)[i] = s->acc[i] * s->scale[i % B];
    return true;
}

bool spectrum_cross_power(const Spectrum* s, std::vector<double>* g) {
    if (!s->has_accx || s->cross == XS_OFF) return false;
    const uint32_t B = s->nfft / 2 + 1;
    g->resize(2 * B);
    for (uint32_t k = 0; k < B; ++k) {
        (*g)[2 * k] = s->accx[2 * k] * s->scale[k];
        (*g)[2 * k + 1] = s->accx[2 * k + 1] * s->scale[k];
    }
    return true;
}

bool spectrum_dbfs(const Spectrum* s, std::vector<float>* db, uint32_t* rows, bool* cross) {
    std::vector<double> p, g;
    if (!spectrum_power(s, &p)) {
        *rows = 0;
        *cross = false;
        return false;
    }
    const uint32_t B = s->nfft / 2 + 1;
    *cross = spectrum_cross_power(s, &g);
    if (*cross) {
        for (uint32_t k = 0; k < B; ++k) {
            const double re = g[2 * k], im = g[2 * k + 1];
            p.push_back(s->cross == XS_MAGNITUDE ? std::hypot(re, im) : std::max(re, 0.0));
        }
    }
    *rows = static_cast<uint32_t>(p.size() / B);
    db->resize(p.size());
    // dBFS = 10 log10(P / 0.5), a full-scale sine's mean square being 1/2 (processing.h); the floor of 0.5e-30 FS^2
    // is -300 dBFS, a design choice, and is also where max(Re G_ab, 0) of a negative real part lands
    for (size_t i = 0; i < p.size(); ++i) (*db)[i] = static_cast<float>(10.0 * std::log10(std::max(p[i], 0.5e-30) / 0.5));
    return true;
}

bool spectrum_peak(const Spectrum* s, const std::vector<double>& p, uint32_t channel, double skip_hz, double* freq_hz,
                   double* level_dbfs) {
    const double df = s->rate / s->nfft;
    const int64_t B = s->nfft / 2 + 1;
    if (p.size() < static_cast<size_t>((channel + 1) * B)) return false;
    const double* row = p.data() + static_cast<size_t>(channel) * B;
    // The search starts at the first bin at or above skip_hz, at least bin 1. The tone's frequency is the
    // power-weighted centre of its main lobe, f = df sum_i i P_i / sum_i P_i over the 2 h + 1 bins around the largest,
    // and its power the lobe's sum over NENBW (processing.h gives the derivation). The level's floor of 1e-30 FS^2
    // (-297 dBFS) is a design choice; the other dB conversions of this file use 0.5e-30 (-300 dBFS).
    int64_t k0 = std::max<int64_t>(1, static_cast<int64_t>(std::ceil(skip_hz / df)));
    if (k0 >= B - 1) return false;
    int64_t k = k0;
    for (int64_t i = k0 + 1; i < B; ++i)
        if (row[i] > row[k]) k = i;
    const int h = kLobeHalfWidth[s->window_kind];
    const int64_t a = std::max<int64_t>(0, k - h), b = std::min<int64_t>(B, k + h + 1);
    double total = 0.0, moment = 0.0;
    for (int64_t i = a; i < b; ++i) {
        total += row[i];
        moment += static_cast<double>(i) * row[i];
    }
    *freq_hz = total > 0 ? moment / total * df : static_cast<double>(k) * df;
    *level_dbfs = 10.0 * std::log10(std::max(total / s->enbw_bins, 1e-30) / 0.5);
    return true;
}

void fractional_octave_bands(const double* p, uint32_t n_bins, double fs, int64_t nfft, double enbw_bins,
                             int bands_per_octave, double f_min, double f_max, std::vector<double>* fc,
                             std::vector<double>* f_lo, std::vector<double>* f_hi, std::vector<double>* level_dbfs) {
    fc->clear();
    f_lo->clear();
    f_hi->clear();
    level_dbfs->clear();
    const int b = bands_per_octave;
    if (b < 1 || fs <= 0 || nfft < 4 || enbw_bins <= 0) return;
    const double df = fs / static_cast<double>(nfft);
    // no band centred below one bin: below df the band would hold only the DC bin's leakage
    const double lo_lim = std::max(f_min, df);
    const double hi_lim = std::isnan(f_max) ? fs / 2.0 : std::min(f_max, fs / 2.0);
    if (lo_lim >= hi_lim) return;
    // IEC 61260-1:2014's base-ten octave ratio G = 10^(3/10) = 1.99526 (python-acoustics v0.2.6,
    // iec_61260_1_2014.py, OCTAVE_FREQUENCY_RATIO, line 46; processing.h), and the half-band ratio G^(1/(2b)) that
    // gives the edges f_1 = f_m / half and f_2 = f_m half (that file's lower_frequency and upper_frequency).
    const double g = std::pow(10.0, 0.3);  // IEC 61260-1 exact base-10 octave ratio (10^(3/10))
    const double half = std::pow(g, 0.5 / b);
    // For an even b the centres sit half a band off the reference, f_m = f_r G^((x + 1/2) / b) (that file's
    // exact_center_frequency, lines 53-74), so that no band is centred on 1 kHz; for an odd b, f_m = f_r G^(x / b).
    const double even_shift = b % 2 == 0 ? 0.5 : 0.0;
    // The band indices whose centres can lie in [lo_lim, hi_lim]: x = b log(f / 1000) / log G - shift, inverted from
    // f_m above, with one band more on each side against rounding; the test in the loop keeps only the bands that fit.
    const int64_t m_min = static_cast<int64_t>(std::floor(b * (std::log(lo_lim / 1000.0) / std::log(g)) - even_shift)) - 1;
    const int64_t m_max = static_cast<int64_t>(std::ceil(b * (std::log(hi_lim / 1000.0) / std::log(g)) - even_shift)) + 1;
    for (int64_t m = m_min; m <= m_max; ++m) {
        const double c = 1000.0 * std::pow(g, (static_cast<double>(m) + even_shift) / b);
        const double lo = c / half, hi = c * half;
        if (c < lo_lim || hi > hi_lim) continue;
        // Each bin k is taken to hold the power of the frequencies (k - 1/2) df .. (k + 1/2) df, and contributes the
        // fraction of that interval which lies inside the band: adjacent bands share an edge bin in proportion, so
        // their powers add up to the total. The range k0 .. k1 reaches half a bin beyond each edge to include those
        // edge bins; it starts at bin 1, since bin 0 holds the segment's mean (removed) and its leakage.
        const int64_t k0 = std::max<int64_t>(1, static_cast<int64_t>(std::floor(lo / df - 0.5)));
        const int64_t k1 = std::min<int64_t>(static_cast<int64_t>(n_bins) - 1, static_cast<int64_t>(std::ceil(hi / df + 0.5)));
        if (k0 > k1) continue;
        double power = 0.0;
        for (int64_t k = k0; k <= k1; ++k) {
            const double kd = static_cast<double>(k);
            const double ov = std::max(0.0, std::min((kd + 0.5) * df, hi) - std::max((kd - 0.5) * df, lo)) / df;
            power += ov * p[k];
        }
        // the summed bins over NENBW: a tone's lobe sum over NENBW is its power (processing.h, spectrum_peak), and the
        // same division turns a noise floor's bin sum into its power in the band (Heinzel, Eq. 24, p. 16: the power
        // spectral density is the power spectrum over ENBW)
        power /= enbw_bins;
        fc->push_back(c);
        f_lo->push_back(lo);
        f_hi->push_back(hi);
        level_dbfs->push_back(10.0 * std::log10(std::max(power, 0.5e-30) / 0.5));
    }
}
