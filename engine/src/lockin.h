// The lock-in: a bank of demodulators on one capture stream (framework plan, Section 22; notes/framework/interfaces.md,
// Section 16).
//
// Each demodulator takes one input channel a, or the difference a - b, multiplies it by the phasor of its reference at
// harmonic h and phase offset phi_0, and filters:  Z = X + iY = sqrt(2) LP{ x exp(-i (h phi - phi_0')) },  so that |Z|
// is the rms amplitude of the component. The reference phase comes from
//   - a generator tone: its 64-bit phase at the output index n - Delta (Delta from lockin_set_delta);
//   - a fixed oscillator: a 64-bit phase on the input index at a set frequency;
//   - a PLL locked to a reference on an input channel (pll.h).
// Phase convention: the generator's tones and the oscillators are sines of their phase, so for them X > 0, Y = 0 means
// a component in phase with that sine; a PLL follows the cosine phase of its input, so X > 0, Y = 0 means a component
// in phase with the reference input.
//
// The convention of commercial lock-in amplifiers (plan Section 22, Eq. 25). For x = A cos(h phi + theta) the product
// x exp(-i (h phi + phi_0)) is (A / 2) exp(i (theta - phi_0)) + (A / 2) exp(-i (2 h phi + theta + phi_0)); the
// low-pass removes the second term, at twice the reference frequency, and the factor sqrt(2) makes
// |Z| = A / sqrt(2), the component's rms value. Stanford Research Systems, "Model SR830 DSP Lock-In Amplifier",
// manual Revision 2.5 (10/2011), https://www.thinksrs.com/downloads/pdfs/manuals/SR830m.pdf: p. 3-2, "Magnitude and
// phase", X = V_sig cos(theta), Y = V_sig sin(theta), R = (X^2 + Y^2)^(1/2), theta = tan^-1(Y / X); p. 3-3, "RMS or
// Peak?", "Lock-in amplifiers as a general rule display the input signal in Volts RMS". Zurich Instruments' manual
// writes the same demodulation with the reference sqrt(2) exp(-i omega_r t) and R = A_s / sqrt(2) (MFIA User Manual,
// chapter "Signal Processing Basics", section "Principles of Lock-in Detection", Eq. 2,
// https://docs.zhinst.com/mfia_user_manual/signal_processing_basics.html, online edition read in December 2026).
//
// The low-pass filter is 1 to 4 cascaded first-order sections of time constant tau (alpha = 1 - exp(-1 / (fs tau))),
// or a mean over a whole number of periods of h f_r, which has zeros at 2 h f_r. A demodulator can report its result
// divided by another's (the ratio: amplitude ratio and phase difference).
// Both filters are the lock-in makers' own. The sections: H(f) = (1 + i 2 pi f tau)^-n (plan Eq. 26), "simple
// 6 dB/oct roll off, RC type filters" whose time constant is 1 / (2 pi f_-3dB) of each stage alone, up to four stages
// for 24 dB/oct (SR830 manual, p. 3-11, "Time Constants" and "Digital Filters vs Analog Filters"); the same n-th
// order filter H_n = 1 / (1 + i omega tau)^n is Eqs. 5 and 6 of Zurich Instruments' "Signal Processing Basics",
// section "Discrete-Time Filters". y += alpha (u - y) with alpha = 1 - exp(-1 / (fs tau)) is the RC section sampled
// at fs with its pole at exp(-1 / (fs tau)) (impulse invariance), so tau is the same in seconds at any rate. The
// synchronous mean: "The PSD output is averaged over a complete cycle of the reference frequency. The result is that
// all components at multiples of the reference (2F included) are notched out completely" (SR830 manual, p. 3-11,
// "Synchronous Filters"); a mean over T = m / (h f_r) has |H(f)| = |sin(pi f T) / (pi f T)|, zero at every multiple
// of 1 / T, among them 2 h f_r.
//
// The bank decimates all demodulators by one factor D, a divisor of the sample rate so that the output rate fs / D is a
// whole number, chosen as the largest that gives at least the requested rate and, for every demodulator, at least the
// rate at which its filter is 40 dB down at half the output rate: sqrt(100^(2/n) - 1) / (pi tau) for n poles, 2 / T
// for a mean over T seconds. Outputs come at the capture indices that are multiples of D.
// (plan Section 22, Eq. 30: noise above half the output rate folds back, and requiring
// |H(r / 2)| = (1 + (pi r tau)^2)^(-n/2) = 10^(-40/20) = 1/100 gives r = sqrt(100^(2/n) - 1) / (pi tau), which is
// 31.8 / tau, 3.17 / tau, 1.44 / tau and 0.955 / tau for one to four sections. For the mean, r = 2 / T puts half the
// output rate at 1 / T, the first zero of its sinc response. The 40 dB is a design choice of the plan.)
//
// Each output is not the filter's value at that frame but K means over the D frames before it (interfaces.md, Section
// 16.7; framework_plan.md, Section 26, Eq. 55): K = 1, the mean of the filtered values of the D frames that end at the
// output; K = 2, the mean over D frames of that mean, which weights the last 2D - 1 frames as a triangle. Zeros of
// order K at every multiple of the output rate keep whatever the filter left there from landing on 0 Hz, and the gain
// at 0 Hz is exactly 1. The sums are fresh for each output and held in doubles (integrate and dump): S the plain sum
// of a block of D frames and P the sum weighted by each frame's position p = 0 .. D - 1 in it, so that K = 2 gives
// (D S_this - P_this + P_last) / D^2. K is one setting of the bank, 2 by default.
// Why that sum: the triangle gives the frame at position p of this block the weight D - p and the frame at position p
// of the last block the weight p (lockin.cpp, lockin_feed), so the output is
// [sum_this (D - p) y + sum_last p y] / D^2 = (D S_this - P_this + P_last) / D^2, and the D^2 in the denominator is
// the sum of all weights, which makes the gain at 0 Hz exactly 1. Each mean over D frames has the response
// sin(pi f D / fs) / (D sin(pi f / fs)), zero at every multiple of fs / D, the output rate; K of them make the zeros
// of order K.
//
// Threading: one thread (the engine's processing thread) calls every function. Memory is allocated by the set-up
// functions only.
#pragma once

#include <cstdint>

#include "nco.h"
#include "pll.h"

// 8 demodulators and 2 PLLs: plan Section 22 ("A bank of up to 8 demodulators on one capture stream"; Table 38 lists
// 4, 8 or 16 as cases) and interfaces.md Section 16.4 (PLL 0 or 1), design choices.
constexpr uint32_t kMaxDemods = 8;
constexpr uint32_t kMaxPlls = 2;
// The longest time constant of a demodulator's filter and the longest synchronous mean, the user's choices
// (notes/framework/framework_plan.md, Section 147.5, fix B): above about 2.86e307 s the noise bandwidth's sum starts
// at 0 Hz and never ends (Eq. 528), and a mean of more frames than an integer holds is sized as none (Eq. 529). A
// mean keeps 16 bytes a frame, so 2^26 frames take 1 GiB (23 min at 48 kHz).
constexpr double kMaxTau = 1.0e4;                       // s
constexpr uint64_t kMaxSyncFrames = uint64_t{1} << 26;  // frames

enum LockinInput : uint32_t { LI_SINGLE = 0, LI_DIFFERENCE = 1 };
enum LockinRef : uint32_t { REF_GENERATOR = 0, REF_OSCILLATOR = 1, REF_PLL = 2 };

struct DemodConfig {
    LockinInput input;
    uint32_t a, b;            // input channels
    LockinRef ref;
    uint32_t pll;             // REF_PLL: PLL number
    uint64_t gen_index0;      // REF_GENERATOR: the tone's phase gen_phase0 holds at output index gen_index0
    uint64_t gen_phase0;
    uint64_t gen_step;        // its 64-bit phase step per frame
    double freq;              // REF_OSCILLATOR: Hz
    uint32_t harmonic;        // h >= 1
    double phase_offset;      // phi_0, rad
    uint32_t poles;           // 1 to 4; 0: the synchronous mean
    double tau;               // s, for poles >= 1
    uint32_t sync_periods;    // m, for the synchronous mean over m periods of h f_r
    double stats_window;      // s
    int32_t ratio_to;         // -1, or the demodulator whose result divides this one's
};

// Auto phase (lockin_autophase): the mean phase of the newest kAutophaseTaus time constants of settled outputs (as
// many lengths of a synchronous mean), the user's choice, summed in kAutophaseBlocks blocks and one filling.
// (plan Section 58: 10 time constants reduce the phase error of the estimate to 0.42 to 0.71 of the immediate
// output's for one to four sections, Table 116. The 40 blocks are each 10 tau / 40 = tau / 4 long, so the newest
// whole blocks plus the one filling cover 10 tau to 10.25 tau: the block length sets that granularity.)
constexpr double kAutophaseTaus = 10.0;
constexpr uint32_t kAutophaseBlocks = 40;
enum LockinAutophase : uint32_t { LOCKIN_AP_NONE = 0, LOCKIN_AP_APPLIED = 1, LOCKIN_AP_WAITING = 2 };

// The statistics' history in blocks of this many outputs at fixed positions of its ring (framework_plan.md, Section
// 103): a snapshot merges at most 1024 blocks and sums at most one block's outputs, where two passes over the whole
// history read up to 2^20 pairs.
// (plan Section 103.3, Eq. 417: a snapshot costs C(B) = ceil(n_w / B) + B steps, least at B = sqrt(n_w); for the
// largest window, n_w = 2^20 outputs, B = 2^10 = 1024 gives 2048 steps against 2 x 2^20 reads for two passes.)
constexpr uint32_t kStatsBlock = 1024;

struct Demodulator {
    bool enabled;
    DemodConfig cfg;
    uint64_t osc_step;
    uint64_t osc_base;        // the fixed oscillator's phase at index 0: P(n) = osc_base + osc_step n (0 after a Set;
                              // a retune moves it so that the phase goes on without a jump)
    uint64_t offset_phase;    // phi_0 and, for sine references, a quarter cycle, as a 64-bit phase
    double alpha;
    double zr[4], zi[4];
    double* sbuf;             // synchronous mean: 2 * L values (re, im)
    uint64_t L, spos, sfilled;
    double sr, si;
    uint64_t reset_index;
    double settle_frames;     // the whole chain's: filter and means (lockin_chain_figures)
    double enbw;              // Hz, the whole chain's
    double settle_s;          // s, the same as settle_frames
    // the means before each output: this block's plain sum S and position-weighted sum P (re, im), the last block's P
    double ms_r, ms_i, mp_r, mp_i, mq_r, mq_i;
    uint64_t means_index;     // capture index from which the means hold only frames of the present block layout
    uint64_t means_whole_at;  // the first capture index at which an output's means are whole again after a new D
    double ref_hz;            // h f_r
    // 0.999 FS is 20 log10(0.999) = -0.0087 dBFS, the clip threshold of plan Eq. 196 as well; a design choice. The
    // hold of 7 tau is the user's choice (interfaces.md, Section 16.3): after 7 tau, 1 - P(n, 7) of a sample's effect
    // is still to come, the tail of the step response, 0.09 % for one section and 8.2 % for four (lockin.cpp).
    bool overload;            // an input sample reached |x| >= 0.999 within the hold before the latest output
    uint64_t overload_last;   // 1 + the capture index of the last such sample, 0 for none since the filter started
    double overload_hold;     // frames the flag holds after it: 7 tau for sections, T + K (D - 1) for the mean
    bool ref_missing;
    NcoRotator nco;           // the reference's cosine and sine from frame to frame (nco.h)
    double X, Y;              // the latest output
    uint64_t out_index;
    double* hist;             // stats_window of outputs (re, im)
    uint32_t nw, hpos, hcount;
    double* hblk;             // ceil(nw / kStatsBlock) blocks of seven: count, shift X and Y (the block's first
                              // output), the means of X and Y less the shift, and the sums of squared deviations of
                              // X and Y (Welford); the block holding hpos covers its outputs before hpos
    // Auto phase: the settled outputs' X and Y, each weighted by the D frames it stands for, summed in blocks of
    // ap_block frames, a ring of kAutophaseBlocks + 1 whose newest (ap_head) fills; ap_need frames are averaged
    double ap_r[kAutophaseBlocks + 1], ap_i[kAutophaseBlocks + 1], ap_n[kAutophaseBlocks + 1];
    uint32_t ap_head, ap_used;
    double ap_block, ap_need;
    uint32_t ap_state;        // LockinAutophase
};

// A frame of the lock-in stream (interfaces.md, Section 16.2; framework_plan.md, Section 92): X and Y of every
// demodulator, then for every PLL its frequency as two 32-bit floats, the frequency rounded and the rest (f - f_hi),
// whose sum keeps it to about 6e-11 Hz at 12 kHz where one float keeps 1e-3 Hz (plan Eq. 343), its lock (1 locked,
// 0 not) and its phase error rms (rad). A PLL that is off has NaN in all four; one that is on but not yet tracking has
// NaN as its frequency and phase error and 0 as its lock.
// (The arithmetic: a float has a 24-bit significand (sample.h), so at 12 kHz, between 2^13 and 2^14, its step is
// 2^(13 - 23) = 2^-10 Hz = 9.8e-4 Hz. f_lo = f - f_hi is at most half of that step, and a float of that size has a
// step of at most 2^-35 Hz = 2.9e-11 Hz, so f_hi + f_lo holds f to within about 1.5e-11 Hz, inside the plan's
// figure of about 6e-11 Hz.)
constexpr uint32_t kLockinPllColumns = 4;
constexpr uint32_t kLockinChannels = 2 * kMaxDemods + kLockinPllColumns * kMaxPlls;

struct LockinOutput {
    uint64_t index;               // capture index of the output
    float xy[kLockinChannels];    // X, Y of every demodulator (NaN for one off, or whose means are not whole after a
                                  // new D), then each PLL's f_hi, f_lo, lock and phase error
};

// The zoom spectrum's tap (zoom.h; framework_plan.md, Section 99.9): demodulator `demod`'s IQ product of Eq. (370),
// sqrt(2) x exp(-i (h phi - phi_0')), before its sections, for every frame of the latest lockin_feed, as (re, im) per
// frame in buf, NaN where its reference was missing. The zoom owns buf; lockin_feed only writes it, and sets n to 0
// when there is no tap, the demodulator is off or the feed brings more than cap frames.
struct LockinTap {
    int32_t demod;          // -1: no tap
    double* buf;            // 2 cap doubles
    uint64_t cap;
    uint64_t first, n;      // the latest feed's frames, n of them written into buf
    uint64_t offset_phase;  // the demodulator's offset_phase during that feed
    uint64_t reset_index;   // its reset_index then
    bool active;            // the demodulator was on during that feed
};

struct LockinBank {
    double fs;
    uint32_t channels;
    Demodulator d[kMaxDemods];
    Pll pll[kMaxPlls];
    bool pll_on[kMaxPlls];
    double delta;             // frames, n_in = n_out + delta
    bool delta_known;
    double requested_rate;
    uint32_t D;               // decimation
    uint32_t K;               // means before each output, 1 or 2
    bool have_prev;
    uint64_t next_index;
    LockinTap tap;            // the zoom spectrum's tap (demod -1: none)
};

// The reference frequency h f_r of demodulator j as far as it is known (a PLL's once it tracks, else its start
// frequency), Hz; 0 for a demodulator that is off.
double lockin_ref_hz(const LockinBank* k, uint32_t j);

void lockin_init(LockinBank* k, double fs, uint32_t channels);
void lockin_free(LockinBank* k);

// Set demodulator j and start its filter again; returns false for an invalid setting. *enbw (Hz) and *settle (s, to
// 99 %) receive the filter's noise bandwidth and settling time if not null. The bank's output rate is chosen again.
bool lockin_set_demod(LockinBank* k, uint32_t j, const DemodConfig* c, double* enbw, double* settle);
// Retune demodulator j's fixed oscillator to freq (Hz) from capture index `index` on (command 76, LOCKIN_RETUNE;
// interfaces.md, Section 16.8): the phase goes on without a jump, the first-order sections keep their state (the output
// moves to the new frequency's component as the filter follows), the settled flag waits a settling time again, and the
// statistics go on. A synchronous mean, a whole number of periods long, starts again at its new length (*restarted
// true), and the bank's output rate is chosen again. Returns null, or why it refused, changing nothing: j not a
// demodulator that is on, its reference not a fixed oscillator, or freq not above 0 and h freq not below fs / 2.
const char* lockin_retune(LockinBank* k, uint32_t j, double freq, uint64_t index, bool* restarted);
// Why lockin_set_demod and lockin_set_pll would refuse a setting, naming the setting at fault; null when they accept it.
// The setters use these checks themselves.
const char* lockin_demod_problem(const LockinBank* k, uint32_t j, const DemodConfig* c);
const char* lockin_pll_problem(const LockinBank* k, uint32_t p, const PllConfig* c);
void lockin_demod_off(LockinBank* k, uint32_t j);
bool lockin_set_pll(LockinBank* k, uint32_t p, const PllConfig* c);
void lockin_pll_off(LockinBank* k, uint32_t p);
void lockin_set_delta(LockinBank* k, double delta);
// The requested output rate (Hz); returns the rate used, fs / D.
double lockin_set_rate(LockinBank* k, double rate);
// The means before each output, K = 1 or 2 (other values are refused, returning false). A change of K starts every
// demodulator's filter again, as a change of the rate does through the command; the same K changes nothing.
bool lockin_set_means(LockinBank* k, uint32_t K);
inline double lockin_rate(const LockinBank* k) { return k->fs / k->D; }
// Start every filter again (a break in the capture stream, or a reset of all) at capture index `index`, and break
// every PLL's lock so that it finds its phase again (pll_break).
void lockin_restart(LockinBank* k, uint64_t index);
// Start demodulator j's filter again at capture index `index`: its sections or synchronous mean, its means before each
// output, its statistics and its overload hold, as a Set does. The other demodulators run on, and so does every PLL,
// the one that j follows included: a PLL is the reference of every demodulator set to it, not a part of j's filter.
// Returns false, changing nothing, when j is not a demodulator that is on.
bool lockin_restart_demod(LockinBank* k, uint32_t j, uint64_t index);
// Command 53 (LOCKIN_RESET; interfaces.md, Section 16.4) at capture index `index`: target -1 starts every filter again
// and breaks every PLL's lock (lockin_restart), target 0 to 7 that demodulator's filter only (lockin_restart_demod).
// Returns the reply, which says what was started again, or null for a target that is neither -1 nor a demodulator
// that is on.
const char* lockin_reset_command(LockinBank* k, int32_t target, uint64_t index);
// Process frames first .. first + n - 1 (interleaved, `channels` per frame) that follow on from the previous call (a
// jump in `first` restarts the filters); store up to max_out outputs in out and return how many.
uint32_t lockin_feed(LockinBank* k, const float* frames, uint64_t first, uint64_t n, LockinOutput* out, uint32_t max_out);
// Auto phase (command 52; interfaces.md, Section 16.4): set demodulator j's phase offset so that its mean phase over the
// newest kAutophaseTaus time constants of settled outputs (as many lengths of a synchronous mean; a ratio waits for its
// divisor to settle too) becomes 0. The filter's states, the means, the statistics' history and these sums turn with
// it, so that the output does not settle again. With that much in hand it applies at once and returns
// LOCKIN_AP_APPLIED; otherwise it waits (LOCKIN_AP_WAITING), and lockin_feed applies it as soon as the newest settled
// outputs cover the time (at the end of the packet that completes them). A Set, Off or Restart of j, a restart of every filter and a change of the means cancel a wait
// (LOCKIN_AP_NONE); a retune starts the sums again and the wait goes on. LOCKIN_AP_NONE for a demodulator that is off.
LockinAutophase lockin_autophase(LockinBank* k, uint32_t j);
// A phase offset set live (command 78; interfaces.md, Section 16.9): demodulator j's offset becomes `phase` (rad,
// taken to -pi to pi) at once, and the filter's states, the means, the latest output, the statistics' history and Auto
// phase's sums turn with it, so that the output goes on in the new phase without settling again. A waiting Auto phase
// is cancelled: the offset is the user's now. Returns null, or why it refused ("no such demodulator", "demodulator is
// off", "phase offset is not a number"), changing nothing.
const char* lockin_set_phase(LockinBank* k, uint32_t j, double phase);
// Auto phase's state for demodulator j: waiting, applied (since the last request, until a Set, Off or Restart), or none;
// *offset the phase offset in force (rad, -pi to pi after an Auto phase), *left_s while it waits the time still needed
// (s: the settling still to come and the settled outputs still missing; 0 otherwise). Either pointer may be null.
LockinAutophase lockin_autophase_state(const LockinBank* k, uint32_t j, double* offset, double* left_s);
// Mean and standard deviation of X and Y over the statistics window.
void lockin_stats(const LockinBank* k, uint32_t j, double* mx, double* my, double* sx, double* sy);
// The statistics window of every demodulator that is on (s; window <= 0 keeps it), keeping the newest outputs that
// fit the new window, and, if `reset`, the statistics started again of the demodulators in reset_mask (bit j:
// demodulator j; impedance_plan.md, Section 9.5). The filters are not touched.
void lockin_set_stats(LockinBank* k, double window, bool reset, uint32_t reset_mask = 0xFFu);
bool lockin_settled(const LockinBank* k, uint32_t j);
// Noise bandwidth (Hz) and settling time to 99 % (s) of a filter.
// The figures lock-in makers print for these filters: ENBW 1/(4T), 1/(8T), 3/(32T) and 5/(64T) for 6 to 24 dB/oct,
// with "Wait Time", "the time required to reach 99% of its final value", of 5T, 7T, 9T and 10T (SR830 manual,
// Revision 2.5, p. 3-21, the table under "Intrinsic (Random) Noise Sources"; lockin.h header for the manual), and
// the noise-equivalent power bandwidths 0.2500/TC, 0.1250/TC, 0.0937/TC and 0.0781/TC with 99 % settling times of
// 4.6, 6.6, 8.4 and 10.0 TC (Zurich Instruments, MFIA User Manual, "Signal Processing Basics", Table 2 in section
// "Signal Bandwidth" and Table 3 in "Filter Settling Time"). This function computes them exactly (lockin.cpp): the
// same bandwidths, and 4.605, 6.638, 8.406 and 10.045 tau, which the SR830 table rounds up to whole time constants.
void lockin_filter_figures(uint32_t poles, double tau, double sync_seconds, double* enbw, double* settle);
// The same for a chain at sample rate fs: a mean over L frames (L > 1; poles 0 or 1), then `poles` first-order
// sections of tau (0 to 4), then K means over D frames (D > 1, K = 1 or 2). The noise bandwidth is that of the filter
// times the integral of the chain's |H|^2 over that of the filter's alone, both over 0 to fs/2 on the frame rate; the
// settling time is the time at which the chain's step response reaches 99 %, from the filter's step response
// (continuous) and the means' frame weights. With L <= 1 and D <= 1 they are lockin_filter_figures' own.
void lockin_chain_figures(double fs, uint64_t L, uint32_t poles, double tau, uint32_t D, uint32_t K, double* enbw,
                          double* settle);
