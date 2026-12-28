#include "gen_mod.h"

#include <cmath>
#include <cstring>
#include <new>

#include "generator.h"
#include "nco.h"

static const double kPi = 3.14159265358979323846;

// ---- the shapes -----------------------------------------------------------------------------------------------------

// The Fourier coefficient b_k of a shape's value, s(x) = sum_k b_k sin(2 pi k x), all in phase with a sine: the
// triangle 4x, 2 - 4x, 4x - 4 on the quarters; the square 1 then -1; the sawtooth 2x then 2x - 2, its step at x = 1/2.
// b_k = 2 integral_0^1 s(x) sin(2 pi k x) dx (all three shapes are odd about x = 0, so there are no cosine terms):
//   triangle: 8 / (pi^2 k^2) for odd k, the sign alternating (+ for k = 1, 5, 9, ..., - for k = 3, 7, ...), 0 for
//             even k;
//   square: 4 / (pi k) for odd k, 0 for even k;
//   sawtooth (step at 1/2): 2 (-1)^(k+1) / (pi k).
// These follow by integrating by parts over the pieces; they were checked off line by numerical integration
// (b_1 = 0.81057 = 8 / pi^2 for the triangle, 1.27324 = 4 / pi for the square, 0.63662 = 2 / pi for the sawtooth).
static double series_coef(uint32_t shape, uint32_t k) {
    switch (shape) {
    case MOD_SINE: return k == 1 ? 1.0 : 0.0;
    case MOD_TRIANGLE:
        if (k % 2 == 0) return 0.0;
        return (((k - 1) / 2) % 2 == 0 ? 8.0 : -8.0) / (kPi * kPi * k * k);
    case MOD_SQUARE: return k % 2 == 0 ? 0.0 : 4.0 / (kPi * k);
    case MOD_SAWTOOTH: return (k % 2 == 1 ? 2.0 : -2.0) / (kPi * k);
    default: return 0.0;
    }
}

// The series cut after K harmonics at the 64-bit phase P: the value sum b_k sin(2 pi k x), or the integral over a cycle
// with zero mean, sum -b_k cos(2 pi k x) / (2 pi k).
// (integral of sin(2 pi k x) dx = -cos(2 pi k x) / (2 pi k), which has zero mean over a cycle.) The harmonics' cosines
// and sines come from the powers z^k of z = exp(i 2 pi x), one complex product per harmonic from the exact z of the
// 64-bit phase; over at most kModSeriesMax - 1 = 31 products the rounding stays near 31 x 1e-16.
static double series(uint32_t shape, uint32_t K, uint64_t P, bool integral) {
    double zr, zi;
    nco_cos_sin_exact(P, &zr, &zi);  // cos and sin of 2 pi x
    double cr = zr, ci = zi, v = 0.0;
    for (uint32_t k = 1; k <= K; ++k) {
        const double b = series_coef(shape, k);
        if (b != 0.0) v += integral ? -b * cr / (2.0 * kPi * k) : b * ci;
        const double tr = cr * zr - ci * zi;
        ci = cr * zi + ci * zr;
        cr = tr;
    }
    return v;
}

// Frames since the latest event at the 64-bit phase e and until the next, for the phase P and `period` frames a
// cycle, each from the exact difference that is the smaller of the two (as blep_sum in generator.cpp): a double
// made of a difference just under 2^64 rounds up to 2^64 and puts an event lying just after the frame on it, while
// the level, from the exact comparison, still counts the frame as before it (framework_plan.md, Section 126.6).
static void since_until(uint64_t P, uint64_t e, double period, double* since, double* until) {
    const uint64_t d = P - e;
    if (d < (uint64_t(1) << 63)) {
        *since = static_cast<double>(d) / kTwoTo64 * period;
        *until = period - *since;
    } else {
        *until = static_cast<double>(uint64_t(0) - d) / kTwoTo64 * period;
        *since = period - *until;
    }
}

// The corrections of the events of one kind within the stretched edge kernel: the events at the 64-bit phase e, one
// per `period` frames, about the phase P; the kernel's time axis scaled by alpha (its cutoff 0.45 alpha fs). A step J
// gives J times the sum of r(alpha tau); a change D of slope per frame gives D times the sum of q(alpha tau) / alpha
// (generator.cpp).
// Why these scalings: the stretched kernel h_a(t) = alpha h(alpha t) keeps unit area and has its cutoff at alpha times
// the original's. Its step integral is H_a(t) = H(alpha t), so the step residual is r(alpha t); its ramp integral is
// Q_a(t) = integral H(alpha t') dt' = Q(alpha t) / alpha, so the ramp residual is q(alpha t) / alpha. The kernel's
// half-width grows to kZ / alpha frames (zt below), and every event within it on either side is summed.
static double edge_sum(uint64_t P, uint64_t e, double period, double alpha, bool ramp) {
    const double zt = static_cast<double>(kGenEdgeHalfWidth) / alpha;
    double since, until;
    since_until(P, e, period, &since, &until);
    double sum = 0.0;
    for (double tau = since; tau < zt; tau += period)
        sum += ramp ? gen_blep_ramp_residual(alpha * tau) / alpha : gen_blep_residual(alpha * tau);
    for (double tau = -until; tau > -zt; tau -= period)
        sum += ramp ? gen_blep_ramp_residual(alpha * tau) / alpha : gen_blep_residual(alpha * tau);
    return sum;
}

// The events' phases: a quarter, a half and three quarters of a cycle.
constexpr uint64_t kQuarter = uint64_t(1) << 62, kHalf = uint64_t(1) << 63, kThreeQuarters = kHalf + kQuarter;

// The shape's value s, or its integral S, at the 64-bit phase P, band-limited as the part is (gen_mod.h).
static double shape_eval(uint32_t shape, uint32_t K, double alpha, double period, uint64_t P, bool integral) {
    if (shape == MOD_SINE) {
        double c, s;
        nco_cos_sin_exact(P, &c, &s);
        return integral ? -c / (2.0 * kPi) : s;
    }
    if (alpha <= 0.0) return series(shape, K, P, integral);
    // the phase's top 53 bits, exact, so that x stays below 1 and compares with 1/4, 1/2 and 3/4 exactly as P does;
    // the edges' times come from P itself (edge_sum). Rounded to the nearest double, a phase within 1024 of 2^64
    // became 1.0 (framework_plan.md, Section 126.6).
    const double x = static_cast<double>(P >> 11) * (1.0 / 9007199254740992.0);  // 2^-53
    const double p = period;
    // Each shape: the naive piecewise value or integral from x, plus the band-limiting corrections at its corners
    // (edge_sum). With x = n / p cycles, d/dn = (1 / p) d/dx, so a jump of the shape's slope ds/dx by J is a change of
    // J / p per frame:
    //   triangle value: ds/dx falls by 8 (from +4 to -4) at x = 1/4 and rises by 8 at 3/4, hence -8 / p and +8 / p;
    //   triangle integral: S = 2x^2, 2x - 2x^2 - 1/4, 2 (1 - x)^2 on the pieces, minus its mean 1/8; S' = s has no
    //   jump, so S has no corner and its lines fall as 1 / k^3 without correction;
    //   square value: jumps of +2 at 0 and -2 at 1/2; square integral: S = x or 1 - x, minus its mean 1/4, whose slope
    //   jumps by +2 at 0 and -2 at 1/2, hence +-2 / p per frame;
    //   sawtooth value: a jump of -2 at 1/2; sawtooth integral: S = x^2 or (1 - x)^2, minus its mean 1/12, whose slope
    //   jumps by -2 at 1/2, hence -2 / p.
    // The means (1/8, 1/4, 1/12) make each S have zero mean over a cycle, as the series' integral has.
    switch (shape) {
    case MOD_TRIANGLE:
        if (integral) {  // no corners: its lines fall off as 1 / k^3
            double v = x <= 0.25 ? 2.0 * x * x : x <= 0.75 ? 2.0 * x - 2.0 * x * x - 0.25 : 2.0 * (1.0 - x) * (1.0 - x);
            return v - 0.125;
        } else {
            double v = x < 0.25 ? 4.0 * x : x < 0.75 ? 2.0 - 4.0 * x : 4.0 * x - 4.0;
            v += (-8.0 / p) * edge_sum(P, kQuarter, p, alpha, true);
            v += (8.0 / p) * edge_sum(P, kThreeQuarters, p, alpha, true);
            return v;
        }
    case MOD_SQUARE:
        if (integral) {
            double v = (x < 0.5 ? x : 1.0 - x) - 0.25;
            v += (2.0 / p) * edge_sum(P, 0, p, alpha, true);
            v -= (2.0 / p) * edge_sum(P, kHalf, p, alpha, true);
            return v;
        } else {
            double v = x < 0.5 ? 1.0 : -1.0;
            v += 2.0 * edge_sum(P, 0, p, alpha, false);
            v -= 2.0 * edge_sum(P, kHalf, p, alpha, false);
            return v;
        }
    case MOD_SAWTOOTH:
        if (integral) {
            double v = (x < 0.5 ? x * x : (1.0 - x) * (1.0 - x)) - 1.0 / 12.0;
            v -= (2.0 / p) * edge_sum(P, kHalf, p, alpha, true);
            return v;
        } else {
            double v = x < 0.5 ? 2.0 * x : 2.0 * x - 2.0;
            v -= 2.0 * edge_sum(P, kHalf, p, alpha, false);
            return v;
        }
    default: return 0.0;
    }
}

// How a part's own oscillator is band-limited at rate fs: the harmonics k f_m below the band, at least the fundamental;
// below kModSeriesMax of them the series (alpha 0), otherwise the kernel stretched to the band.
// The band is capped at 0.45 fs, the edge kernel's own cutoff (generator.cpp), so alpha = top / (0.45 fs) <= 1: the
// kernel is only ever stretched (narrowed in frequency), never compressed beyond its design.
static void band_limit(uint32_t shape, double freq, double band, double fs, uint32_t* K, double* alpha) {
    *K = 1;
    *alpha = 0.0;
    if (shape == MOD_SINE || !(freq > 0.0)) return;
    const double top = band < 0.45 * fs ? band : 0.45 * fs;
    const double kk = std::floor(top / freq);
    if (kk < static_cast<double>(kModSeriesMax)) {
        *K = kk < 1.0 ? 1u : static_cast<uint32_t>(kk);
        return;
    }
    *alpha = top / (0.45 * fs);
}

double gen_mod_shape_at(uint32_t shape, double freq, double band, double fs, double x, bool integral) {
    gen_blep_residual(0.0);  // the kernel's tables are made once
    uint32_t K;
    double alpha;
    band_limit(shape, freq, band, fs, &K, &alpha);
    const uint64_t P = gen_mod_phase64(2.0 * kPi * x);
    return shape_eval(shape, K, alpha, fs / freq, P, integral);
}

// ---- the command ----------------------------------------------------------------------------------------------------

// The packing of a part's integers (interfaces.md, Section 42.2, code 88): kind + 16 from + 256 shape + 65536 src
// + 2^24 ring, so kind in bits 0 to 3, from in bits 4 to 7, shape in bits 8 to 15, src in bits 16 to 23 and ring in
// bits 24 to 31, which the masks and shifts below take apart. The limits refused below (an AM depth above 1000, a PM
// deviation above 1e6 rad, an FM deviation over fs / 2, a modulating frequency outside 0 to fs / 2, an input channel
// from 64) are the interface's design choices, listed with code 88 there; fs / 2 is the highest frequency the output
// can carry, so a larger deviation or modulating frequency would only alias.
static const char* parse_part(uint32_t row, bool angle, const double* a, int64_t packed, double fs, ModPartSet* p) {
    std::memset(p, 0, sizeof(*p));
    if (packed < 0) return angle ? "angle part out of range" : "AM part out of range";
    const uint64_t v = static_cast<uint64_t>(packed);
    p->kind = static_cast<uint32_t>(v & 0xF);
    p->from = static_cast<uint32_t>((v >> 4) & 0xF);
    p->shape = static_cast<uint32_t>((v >> 8) & 0xFF);
    p->src = static_cast<uint32_t>((v >> 16) & 0xFF);
    p->ring = static_cast<uint32_t>((v >> 24) & 0xFF);
    if (p->kind > 2) return angle ? "angle kind out of range" : "AM kind out of range";
    if (p->kind == 0) {  // off: nothing else counts
        std::memset(p, 0, sizeof(*p));
        return nullptr;
    }
    p->depth = a[0];
    p->freq = a[1];
    p->phase = a[2];
    p->band = a[3];
    if (!(std::isfinite(p->depth) && p->depth >= 0.0)) return "depth not finite or negative";
    if (!angle && p->depth > 1000.0) return "AM depth above 1000";
    if (angle && p->kind == ANGLE_PM && p->depth > 1e6) return "PM deviation above 1e6 rad";
    if (angle && p->kind == ANGLE_FM && p->depth > 0.5 * fs) return "FM deviation over fs/2";
    switch (p->from) {
    case MOD_OWN:
        if (p->shape > MOD_SAWTOOTH) return "shape out of range";
        if (!(p->freq > 0.0 && p->freq < 0.5 * fs)) return "modulating freq out of range";
        if (!std::isfinite(p->phase)) return "phase not finite";
        if (!(std::isfinite(p->band) && p->band > 0.0)) p->band = 0.45 * fs;
        p->src = p->ring = 0;
        break;
    case MOD_ROW:
        if (p->src >= kModRows) return "modulating row out of range";
        if (p->src == row) return "a row cannot modulate itself";
        p->freq = p->phase = 0.0;
        p->shape = p->ring = 0;
        break;
    case MOD_INPUT:
        if (p->src >= 64) return "input channel out of range";
        if (p->ring > PASS_RAW) return "input ring out of range";
        p->freq = p->phase = 0.0;
        p->shape = 0;
        break;
    default: return "modulating source unknown";
    }
    // another row's or an input's band as the user states it, kept for the amplitude part only (plan Section 129)
    if (p->from != MOD_OWN && (angle || !(std::isfinite(p->band) && p->band > 0.0))) p->band = 0.0;
    return nullptr;
}

const char* gen_mod_parse(uint32_t row, const double* args, const int64_t* iargs, double fs, ModSet* out) {
    if (row >= kModRows) return "row out of range";
    ModSet s;
    if (const char* why = parse_part(row, false, args, iargs[0], fs, &s.am)) return why;
    if (const char* why = parse_part(row, true, args + 4, iargs[1], fs, &s.angle)) return why;
    *out = s;
    return nullptr;
}

// Cycle detection by depth-first search with three states per row: 0 not yet visited, 1 open (on the current path),
// 2 finished. A directed graph has a cycle exactly when the search meets an edge to an open row (a "back edge"),
// since the open rows form the path from the root to the current row. The search is iterative, with an explicit stack
// of at most kModRows rows and, for each, the next of its two parts to look at, so it needs no recursion and no
// allocation in the command thread.
bool gen_mod_loop(const ModSet* rows) {
    // a row's dependencies: the rows its parts take; a loop exists if a depth-first walk meets an open row again
    uint8_t state[kModRows] = {};
    for (uint32_t root = 0; root < kModRows; ++root) {
        if (state[root] != 0) continue;
        uint32_t stack[kModRows], next[kModRows], sp = 0;
        stack[sp] = root;
        next[sp++] = 0;
        state[root] = 1;
        while (sp > 0) {
            const uint32_t r = stack[sp - 1];
            const ModSet& m = rows[r];
            bool pushed = false;
            while (next[sp - 1] < 2) {
                const ModPartSet& p = next[sp - 1] == 0 ? m.am : m.angle;
                ++next[sp - 1];
                if (p.kind == 0 || p.from != MOD_ROW || p.src >= kModRows) continue;
                if (state[p.src] == 1) return true;
                if (state[p.src] == 0) {
                    state[p.src] = 1;
                    stack[sp] = p.src;
                    next[sp++] = 0;
                    pushed = true;
                    break;
                }
            }
            if (pushed) continue;
            state[r] = 2;
            --sp;
        }
    }
    return false;
}

// ---- parts and rows -------------------------------------------------------------------------------------------------

static void part_init(ModPart* p, const ModPartSet* set, double fs) {
    std::memset(p, 0, sizeof(*p));
    p->set = *set;
    if (set->kind == 0) return;
    if (set->from == MOD_OWN) {
        p->step = nco_step(set->freq, fs);
        p->phase0 = gen_mod_phase64(set->phase);
        p->period = fs / set->freq;
        band_limit(set->shape, set->freq, set->band, fs, &p->K, &p->alpha);
    }
}

static bool part_on(const ModPart* p) { return p->set.kind != 0; }

static bool fm_own(const ModPart* p) {
    return p->set.kind == ANGLE_FM && p->set.from == MOD_OWN;
}

// The fade of a change: the queue's ramp, and at least one period (at most 10 s) of a frequency modulation by the
// row's own oscillator on either side.
// (One period bounds the fade's own frequency term at (pi / 2) S_max of the deviation, as derived in gen_mod.h,
// "Changes"; a ramp of 0 frames is taken as 1 so that a fade always has a length.)
static uint32_t fade_length(const GenMod* gm, const ModSlot* ms) {
    double f = gm->ramp > 0 ? gm->ramp : 1.0;
    for (int i = 0; i < 2; ++i)
        if (fm_own(&ms->angle[i])) {
            double per = ms->angle[i].period;
            if (per > kModFadeMaxSeconds * gm->fs) per = kModFadeMaxSeconds * gm->fs;
            if (per > f) f = per;
        }
    return static_cast<uint32_t>(std::ceil(f));
}

// The top line B_m of an amplitude part, Hz (gen_mod.h): what a harmonic table in its row leaves room for.
// For the kernel-band-limited shapes alpha 0.45 fs is the band the kernel was stretched to (band_limit), the
// frequency where its lines start to fall towards the stopband.
static double am_top(const ModPart* p, double fs) {
    if (p->set.kind == AM_OFF) return 0.0;
    if (p->set.from != MOD_OWN) return p->set.band;  // as stated (0: none)
    if (p->set.shape == MOD_SINE) return p->set.freq;
    return p->alpha > 0.0 ? p->alpha * 0.45 * fs : p->K * p->set.freq;
}

static void row_flags(GenMod* gm, ModSlot* ms) {
    ms->on = 0;
    ms->links = 0;
    ms->peak_hz = 0.0;
    ms->am_top_hz = 0.0;
    const ModPart* parts[4] = {&ms->am[0], &ms->am[1], &ms->angle[0], &ms->angle[1]};
    for (const ModPart* p : parts) {
        if (!part_on(p)) continue;
        ms->on = 1;
        if (p->set.from == MOD_ROW) ms->links |= 1u;
        if (p->set.from == MOD_INPUT) ms->links |= 2u << (p->set.ring & 1u);
    }
    // The largest deviation of the instantaneous frequency. FM: delta f itself (for a row or an input, the deviation
    // at a signal of 1 FS). PM by an own oscillator: the phase beta s(f_m t) deviates the frequency
    // by (beta / 2 pi) f_m s'(x), with s' the shape's slope per cycle; for the sine s' = 2 pi cos, so the peak is
    // beta f_m, the value used here for every shape. For the triangle (|s'| = 4) the true peak is 4 / (2 pi) = 0.64
    // times that; for the square and the sawtooth the band-limited jumps make the slope, and so the deviation near
    // each edge, much larger than beta f_m, which this count does not include. PM by a row or an input has no known
    // deviation and counts 0.
    for (int i = 0; i < 2; ++i) {
        const ModPart* p = &ms->angle[i];
        double d = 0.0;
        if (p->set.kind == ANGLE_FM) d = std::fabs(p->set.depth);
        else if (p->set.kind == ANGLE_PM && p->set.from == MOD_OWN) d = std::fabs(p->set.depth) * p->set.freq;
        if (d > ms->peak_hz) ms->peak_hz = d;
        const double b = am_top(&ms->am[i], gm->fs);
        if (b > ms->am_top_hz) ms->am_top_hz = b;
    }
    gm->on = 0;
    for (uint32_t r = 0; r < kModRows; ++r)
        if (gm->row[r].on) gm->on = 1;
}

static void start_fade(GenMod* gm, ModSlot* ms, const ModSet* set, uint64_t n) {
    ms->am[1] = ms->am[0];
    ms->angle[1] = ms->angle[0];
    part_init(&ms->am[0], &set->am, gm->fs);
    part_init(&ms->angle[0], &set->angle, gm->fs);
    ms->fade_start = n;
    ms->fade_frames = fade_length(gm, ms);
    row_flags(gm, ms);
}

// The fade has ended at n: the parts faded from go, and a setting that waited starts its own fade.
static void end_fade(GenMod* gm, ModSlot* ms, uint64_t n) {
    ms->fade_frames = 0;
    std::memset(&ms->am[1], 0, sizeof(ModPart));
    std::memset(&ms->angle[1], 0, sizeof(ModPart));
    row_flags(gm, ms);
    if (ms->pending) {
        ms->pending = 0;
        start_fade(gm, ms, &ms->next, n);
    }
}

GenMod* gen_mod_attach(Generator* g, uint32_t ramp_frames) {
    GenMod* gm = new (std::nothrow) GenMod;
    if (gm == nullptr) return nullptr;
    std::memset(gm, 0, sizeof(*gm));
    gm->ramp = ramp_frames;
    gm->fs = static_cast<double>(g->sample_rate);
    gen_blep_residual(0.0);  // the kernel's tables, before the render thread needs them
    g->mod = gm;
    return gm;
}

void gen_mod_detach(Generator* g) {
    delete g->mod;
    g->mod = nullptr;
}

void gen_mod_set(Generator* g, uint32_t r, const ModSet* set, uint64_t n) {
    GenMod* gm = g->mod;
    if (gm == nullptr || r >= kModRows) return;
    ModSlot* ms = &gm->row[r];
    if (ms->fade_frames != 0) {  // waits for the fade under way; the last one waiting is kept
        ms->next = *set;
        ms->pending = 1;
        return;
    }
    start_fade(gm, ms, set, n);
}

bool gen_mod_reference(const Generator* g, uint32_t r, uint32_t part, uint64_t* phase0, uint64_t* step) {
    const GenMod* gm = g->mod;
    if (gm == nullptr || r >= kModRows || part > 1) return false;
    const ModSlot* ms = &gm->row[r];
    const ModPart* p = part == 0 ? &ms->am[0] : &ms->angle[0];
    if (!part_on(p) || p->set.from != MOD_OWN) return false;
    *phase0 = p->phase0;
    *step = p->step;
    return true;
}

uint32_t gen_mod_input_rings(const Generator* g) {
    const GenMod* gm = g->mod;
    if (gm == nullptr || !gm->on) return 0;
    uint32_t rings = 0;
    for (uint32_t r = 0; r < kModRows; ++r) rings |= gm->row[r].links >> 1;
    return rings;
}

double gen_mod_peak_hz(const Generator* g, uint32_t r) {
    const GenMod* gm = g->mod;
    if (gm == nullptr || r >= kModRows || !gm->row[r].on) return 0.0;
    return gm->row[r].peak_hz;
}

double gen_mod_am_top_hz(const Generator* g, uint32_t r) {
    const GenMod* gm = g->mod;
    if (gm == nullptr || r >= kModRows || !gm->row[r].on) return 0.0;
    return gm->row[r].am_top_hz;
}

// ---- the order of the rows ------------------------------------------------------------------------------------------

static bool row_takes(const ModSlot* ms, uint32_t q) {
    const ModPart* parts[4] = {&ms->am[0], &ms->am[1], &ms->angle[0], &ms->angle[1]};
    for (const ModPart* p : parts)
        if (part_on(p) && p->set.from == MOD_ROW && p->set.src == q) return true;
    if (ms->pending && ((ms->next.am.kind && ms->next.am.from == MOD_ROW && ms->next.am.src == q) ||
                        (ms->next.angle.kind && ms->next.angle.from == MOD_ROW && ms->next.angle.src == q)))
        return true;
    return false;
}

uint32_t gen_mod_order(Generator* g, uint32_t* order) {
    GenMod* gm = g->mod;
    uint32_t count = 0;
    if (gm == nullptr) {
        for (uint32_t r = 0; r < kGfSlots; ++r) order[count++] = r;
        return count;
    }
    // depth-first: a row after the rows it takes; a row met again while it is open closes a loop
    // (A row is appended to `order` when it finishes, after every row it takes has finished: the post-order of a
    // depth-first search, which is a topological order of the dependencies whenever there is no loop. A loop's rows
    // are marked in `broken`, their row inputs read as 0, and they still each appear once in the order.)
    uint8_t state[kGfSlots] = {};  // 0 new, 1 open, 2 done
    uint32_t broken = 0;
    struct Frame {
        uint32_t r, q;
    } stack[kGfSlots];
    for (uint32_t root = 0; root < kGfSlots; ++root) {
        if (state[root] != 0) continue;
        uint32_t sp = 0;
        stack[sp++] = {root, 0};
        state[root] = 1;
        while (sp > 0) {
            Frame& f = stack[sp - 1];
            bool pushed = false;
            if (f.r < kModRows) {
                for (; f.q < kGfSlots; ++f.q) {
                    if (!row_takes(&gm->row[f.r], f.q)) continue;
                    if (state[f.q] == 1) {  // a loop: every open row from f.q to f.r is in it
                        bool in = false;
                        for (uint32_t k = 0; k < sp; ++k) {
                            if (stack[k].r == f.q) in = true;
                            if (in) broken |= 1u << stack[k].r;
                        }
                        continue;
                    }
                    if (state[f.q] == 0) {
                        const uint32_t q = f.q++;
                        state[q] = 1;
                        stack[sp++] = {q, 0};
                        pushed = true;
                        break;
                    }
                }
            }
            if (pushed) continue;
            state[f.r] = 2;
            order[count++] = f.r;
            --sp;
        }
    }
    gm->broken = broken;
    return count;
}

// ---- the chunk ------------------------------------------------------------------------------------------------------

// A part's modulating signal at frame n (index i of the chunk).
static double signal(const Generator* g, const GenMod* gm, uint32_t r, const ModPart* p, uint64_t n, uint32_t i,
                     uint32_t pass_off, bool integral) {
    switch (p->set.from) {
    case MOD_OWN:
        return shape_eval(p->set.shape, p->K, p->alpha, p->period, p->phase0 + n * p->step, integral);
    case MOD_ROW:
        if (p->set.src >= kGfSlots || ((gm->broken >> r) & 1u)) return 0.0;
        return gm->out[p->set.src][i];
    case MOD_INPUT: {
        const PassBlock& pb = g->pass;
        const uint32_t ring = p->set.ring & 1u, k = pass_off + i;
        if (pb.data[ring] == nullptr || k >= pb.frames || p->set.src >= pb.channels) return 0.0;
        return static_cast<double>(pb.data[ring][static_cast<size_t>(k) * pb.channels + p->set.src]) * pb.gate[ring][k];
    }
    default: return 0.0;
    }
}

static double am_term(const Generator* g, const GenMod* gm, uint32_t r, const ModPart* p, uint64_t n, uint32_t i,
                      uint32_t pass_off) {
    if (p->set.kind == AM_OFF) return 1.0;
    const double ms = p->set.depth * signal(g, gm, r, p, n, i, pass_off, false);
    return p->set.kind == AM_SUPPRESSED ? ms : 1.0 + ms;
}

// The angle part's own phase term (rad), before its fade weight; an integrating part advances its integral.
static double angle_term(const Generator* g, GenMod* gm, uint32_t r, ModPart* p, uint64_t n, uint32_t i,
                         uint32_t pass_off, bool sole) {
    if (p->set.kind == ANGLE_OFF) return 0.0;
    if (p->set.kind == ANGLE_PM) return p->set.depth * signal(g, gm, r, p, n, i, pass_off, false);
    if (p->set.from == MOD_OWN)  // Eq. (392) as a closed form of the index: 2 pi (delta f / f_m) S(x)
        return 2.0 * kPi * (p->set.depth / p->set.freq) * signal(g, gm, r, p, n, i, pass_off, true);
    // by another row or an input: the running sum of the signal through the corrected integrator's FIR
    // (gen_mod.h: the FIR C of gen_mod_coeffs.h followed by the running sum integrates exactly up to 0.3 fs, 15 frames
    // late). hist is a circular buffer of the last kModFirTaps inputs, read newest first against kModFir; acc is the
    // integral in cycles, delta f y / fs per frame. Whole cycles are taken out of acc to keep its magnitude, and so
    // its rounding, small (2 pi acc changes by a multiple of 2 pi, which no sine can see); this is done only while
    // the part plays alone ("sole"), because during a fade acc is weighted by w < 1 and a whole cycle removed from it
    // would change the weighted phase by 2 pi w.
    p->hist[p->hpos] = signal(g, gm, r, p, n, i, pass_off, false);
    double y = 0.0;
    uint32_t j = p->hpos;
    for (int t = 0; t < kModFirTaps; ++t) {
        y += kModFir[t] * p->hist[j];
        j = j == 0 ? kModFirTaps - 1 : j - 1;
    }
    p->hpos = p->hpos + 1 == static_cast<uint32_t>(kModFirTaps) ? 0 : p->hpos + 1;
    p->acc += p->set.depth * y / gm->fs;
    if (sole && (p->acc > 0.5 || p->acc < -0.5)) p->acc -= std::nearbyint(p->acc);  // whole cycles, while unweighted
    return 2.0 * kPi * p->acc;
}

void gen_mod_chunk(Generator* g, uint32_t r, uint64_t n0, uint32_t count, uint32_t pass_off) {
    GenMod* gm = g->mod;
    if (gm == nullptr || r >= kModRows) return;
    ModSlot* ms = &gm->row[r];
    double* gain = gm->gain[r];
    double* phi = gm->phi[r];
    for (uint32_t i = 0; i < count; ++i) {
        const uint64_t n = n0 + i;
        if (ms->fade_frames != 0 && n >= ms->fade_start + ms->fade_frames) end_fade(gm, ms, n);
        if (ms->fade_frames == 0) {
            gain[i] = am_term(g, gm, r, &ms->am[0], n, i, pass_off);
            phi[i] = angle_term(g, gm, r, &ms->angle[0], n, i, pass_off, true);
            continue;
        }
        // the new setting's weight w rises along a raised cosine over the fade (generator.h, "Ramps"); the factor and
        // the phase term are the weighted sums of the two settings' (gen_mod.h, "Changes")
        const double u = static_cast<double>(n - ms->fade_start) / ms->fade_frames;
        const double w = n < ms->fade_start ? 0.0 : 0.5 - 0.5 * std::cos(kPi * u);
        gain[i] = w * am_term(g, gm, r, &ms->am[0], n, i, pass_off) +
                  (1.0 - w) * am_term(g, gm, r, &ms->am[1], n, i, pass_off);
        phi[i] = w * angle_term(g, gm, r, &ms->angle[0], n, i, pass_off, false) +
                 (1.0 - w) * angle_term(g, gm, r, &ms->angle[1], n, i, pass_off, false);
    }
    gm->ready[r] = 1;
}
