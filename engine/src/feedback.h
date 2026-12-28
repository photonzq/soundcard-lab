// Feedback from the lock-in (notes/framework/framework_plan.md, Sections 24.1 and 24.2; interfaces.md, Section 16.6):
//
//   - fast demodulators that run in the capture thread on every packet, right after the ingest has written it to the
//     input ring, with no statistics, publishing their newest X and Y through a sequence lock. Their filter is one
//     first-order section, or a mean over one period of the demodulation frequency f_d (L = round(fs / f_d) frames)
//     followed by one section (interfaces.md, Section 16.7): the mean's zeros at every harmonic of f_d keep the 2f term
//     from the controller's read wherever the reads fall. L follows a reference tone that is retuned;
//   - a history of each generator tone's reference points, written by the render thread, so that a fast demodulator
//     referenced to a tone finds the tone's phase at n_in - Delta even when the tone was retuned since;
//   - a proportional-integral controller that runs in the render thread when it fills the output, reads the newest fast
//     output and sets a tone's amplitude, phase or frequency from the first frame it writes.
//
// Threads: settings come from the command thread (fast_set, ctl_set), are handed over through a sequence counter and
// taken by the capture thread (fast_feed) or the render thread (ctl_render) at their next call. Nothing here allocates,
// waits or takes a lock in the capture or render thread.
//
// The demodulation is that of a dual-phase lock-in amplifier: the input is multiplied by the reference's cosine and
// sine (two phase-sensitive detectors 90 deg apart) and low-pass filtered, giving X = V cos(theta) and
// Y = V sin(theta), with R = (X^2 + Y^2)^(1/2) and theta = atan(Y / X) (Stanford Research Systems, "Model SR830 DSP
// Lock-In Amplifier" manual, Revision 2.5 (10/2011), Chapter 3, "What is a lock-in amplifier?", pp. 3-1 and 3-2).
// X and Y are reported in rms units, the convention the same manual states for lock-in amplifiers in general
// ("RMS or Peak?", p. 3-3); here in FS rms, hence the factor sqrt 2 in fast_feed (feedback.cpp).
// The sequence counter is a seqlock (H.-J. Boehm, "Can seqlocks get along with programming language memory
// models?", Proc. 2012 ACM SIGPLAN Workshop on Memory Systems Performance and Correctness (MSPC '12), 12-20,
// https://doi.org/10.1145/2247684.2247688; details at seq_read in feedback.cpp).
#pragma once
#include <atomic>
#include <cstdint>

#include "gen_commands.h"
#include "generator.h"
#include "nco.h"
#include "ring.h"

// Two fast demodulators: a design choice (framework_plan.md, Sections 24.1 and 24.2; interfaces.md, Section 16.6).
constexpr uint32_t kFastDemods = 2;
// The lowest demodulation frequency whose period the one-period mean holds: its history has fs / kFastMeanMinHz frames
// per demodulator, allocated before the capture thread starts. Below it the mean spans that history, 1 s.
// A design choice that sets the history's memory, 2 x 8 B x fs per demodulator (3 MB at 192 kHz), and the work of
// the mean's periodic re-summation, up to fs values once per period (framework_plan.md, Section 110.10, where
// L = 192 000 frames at 1 Hz and 192 kHz is the case that must be bounded).
constexpr double kFastMeanMinHz = 1.0;
// A design choice: the render thread writes at most one point per tone per render block (ctl_render, at a retune),
// so 64 points cover the last 64 blocks even if the tone was retuned in every one of them; a fast demodulator that
// looks back further than that (a delay Delta of more than 64 blocks while retuning every block) finds no point and
// marks its output not valid.
constexpr uint32_t kRefHistory = 64;  // reference points kept per tone; a retune per render block at most

// ---- the history of a tone's reference ---------------------------------------------------------------------------

struct RefPoint {
    uint64_t index0;  // output index from which this point holds
    uint64_t phase0;  // 64-bit phase at index0 (2^64 = one cycle)
    uint64_t step;    // phase step per frame
};

struct RefHistory {  // one writer (the render thread), any number of readers
    RefPoint p[kRefHistory];
    std::atomic<uint64_t> count;  // points written; p[(count - 1) % kRefHistory] is the newest
};

// The tone's phase at output index n from the newest point with index0 <= n; false if there is none (the tone was not
// playing then, or the point has been overwritten).
bool ref_phase_at(const RefHistory* h, uint64_t n, uint64_t* phase);

// ---- fast demodulators ---------------------------------------------------------------------------------------------

enum FastRef : uint32_t { FAST_OSCILLATOR = 0, FAST_GENERATOR = 1 };

struct FastConfig {
    bool on;
    uint32_t input;       // input channel
    uint32_t ref;         // FastRef
    uint32_t tone;        // FAST_GENERATOR: the tone number
    double freq;          // FAST_OSCILLATOR: Hz
    uint32_t harmonic;    // 1 or more
    double phase_offset;  // rad, subtracted from the measured phase
    uint32_t poles;       // 1: one section; 2: a mean over one period of f_d, then one section
    double tau;           // s
};

struct FastOut {
    uint64_t index;  // input index of the newest frame
    double x, y;     // FS rms
    bool valid;      // on, settled (the mean's length and the section's settling time), reference present
    uint64_t L;      // poles 2: the frames of the one-period mean now; 0 for one section
};

struct FastPending {  // the settings handed over in one piece
    FastConfig cfg[kFastDemods];
    double delta;
    bool retune[kFastDemods];  // the last change of cfg[j] was a retune (fast_retune), not a Set
    bool rephase[kFastDemods];  // its phase offset was set live (fast_rephase) since the last Set
};

struct FastLockin {
    double fs;
    // handover from the command thread
    FastPending pending;
    std::atomic<uint64_t> cfg_seq;
    uint64_t cfg_seen;
    // capture thread
    FastConfig cfg[kFastDemods];
    double delta;
    uint64_t osc_phase[kFastDemods];
    uint64_t osc_step[kFastDemods];
    uint64_t offset_phase[kFastDemods];
    double alpha[kFastDemods];
    double sr[kFastDemods][2], si[kFastDemods][2];  // filter states (the one section's in [0])
    // the one-period mean: a history of the mixed values (re, im), mcap frames per demodulator, and its running sum
    double* mbuf;
    uint64_t mcap;
    uint64_t mL[kFastDemods], mpos[kFastDemods], mfill[kFastDemods], mtick[kFastDemods];
    uint64_t mstep[kFastDemods];  // the phase step of f_d per frame from which mL was taken
    double msum_r[kFastDemods], msum_i[kFastDemods];
    double sec_settle[kFastDemods];  // frames for the section to settle to 99 %
    uint64_t frames_since_set[kFastDemods];
    bool ref_missing[kFastDemods];
    NcoRotator nco[kFastDemods];  // each reference's cosine and sine from frame to frame (nco.h)
    uint64_t next;  // next input index to process; UINT64_MAX: start at the next packet
    const RefHistory* refs;  // kMaxTones histories (the controller's), or null
    // output (sequence lock)
    std::atomic<uint64_t> out_seq;
    FastOut out[kFastDemods];
};

void fast_init(FastLockin* f, double fs, const RefHistory* refs);
// The one-period mean's length for a demodulation frequency fd (Hz): round(fs / fd), from 1 to fs / kFastMeanMinHz.
uint64_t fast_mean_length(double fs, double fd);
// Noise bandwidth (Hz) and settling time to 99 % (s) of a fast demodulator's filter: poles 1, one section of tau;
// poles 2, a mean over L frames and one section of tau (lockin_chain_figures).
void fast_figures(double fs, uint32_t poles, double tau, uint64_t L, double* enbw, double* settle);
// Command thread: set or switch off demodulator j (false if j or the settings are out of range), and the offset.
bool fast_set(FastLockin* f, uint32_t j, const FastConfig* c);
// Why fast_set would refuse a setting, naming the setting at fault; null when it accepts it (fast_set uses this).
const char* fast_problem(const FastLockin* f, uint32_t j, const FastConfig* c);
void fast_off(FastLockin* f, uint32_t j);
// Command thread: retune fast demodulator j's fixed oscillator to freq (Hz) (command 76; interfaces.md, Section 16.8).
// The capture thread takes it at its next packet as a retune: the oscillator's phase goes on, the section and the
// one-period mean keep their state (the mean's length follows the new frequency), and the output is not valid until
// the section has settled again. Returns null, or why it refused: j not on, not on a fixed oscillator, or the
// frequency out of range (fast_problem's reasons).
const char* fast_retune(FastLockin* f, uint32_t j, double freq);
// Command thread: set fast demodulator j's phase offset live to `phase` (rad, taken to -pi to pi; command 78;
// interfaces.md, Section 16.9). The capture thread takes it at its next packet: the section's states and the one-period
// mean's history turn with it, so that the output goes on in the new phase and stays valid. A retune and a new phase
// before the same packet are both taken live. Returns null, or why it refused: j not on, or the phase not a number.
const char* fast_rephase(FastLockin* f, uint32_t j, double phase);
void fast_set_delta(FastLockin* f, double delta);
// Before a capture thread starts on a new stream (no capture thread runs): its rate, and every setting applied again
// at the first packet.
void fast_restart(FastLockin* f, double fs);
// Capture thread: process the input ring's frames up to end (exclusive). The first call starts at end.
void fast_feed(FastLockin* f, const Ring* ring, uint64_t end);
// Any thread: the newest output of demodulator j; false if no consistent copy was had.
bool fast_latest(const FastLockin* f, uint32_t j, FastOut* out);

// ---- the controller -------------------------------------------------------------------------------------------------

enum CtlQuantity : uint32_t { CTL_X = 0, CTL_Y = 1, CTL_R = 2, CTL_PHASE = 3 };
enum CtlActuator : uint32_t { ACT_AMPLITUDE = 0, ACT_PHASE = 1, ACT_FREQUENCY = 2 };

struct CtlConfig {
    bool on;
    uint32_t demod;     // fast demodulator
    uint32_t quantity;  // CtlQuantity
    uint32_t actuator;  // CtlActuator
    uint32_t tone;      // the tone it acts on
    double setpoint;    // FS rms, or rad for the phase
    double kp;          // actuator units per unit of error
    double ki;          // actuator units per unit of error per second
                        // (u = u0 + kp e + integral of ki e dt: a PI controller in the parallel form, as in
                        // K. J. Astrom and R. M. Murray, "Feedback Systems", 2nd ed., v3.1.5, Chapter 11; see
                        // ctl_render in feedback.cpp)
    double out_min, out_max;  // limits of the actuator (amplitude FS peak; phase rad; frequency Hz)
    double slew;        // largest change of the actuator per second (0: no limit)
};

struct CtlState {
    uint64_t index;    // input index of the fast output used last
    double measured;   // the quantity
    double error;      // setpoint - measured (phase wrapped to +-pi)
    double output;     // the actuator's value
    uint32_t flags;    // 1 on, 2 acting, 4 held (no valid fast output), 8 at a limit, 16 no tone to act on,
                       // 32 not started: the actuator's present value lies outside the limits (output = that value)
};

struct Controller {
    double fs;
    // handover from the command thread
    CtlConfig pending;
    std::atomic<uint64_t> cfg_seq;
    uint64_t cfg_seen;
    // render thread
    CtlConfig cfg;
    bool started;      // the actuator's starting value has been taken from the tone
    double u0;         // the actuator's value when the controller was switched on
    double integ;      // integral term
    double u;          // the actuator's present value
    uint64_t last_index;
    bool input_held;   // the next valid observation re-establishes the integration clock
    double phase_applied;  // ACT_PHASE: the phase jumps applied so far
    const FastLockin* fast;
    GenCommandQueue* queue;  // tone number -> generator source
    // reference history of every tone (written here, read by the fast demodulators)
    RefHistory refs[kMaxTones];
    RefPoint last_ref[kMaxTones];
    bool has_ref[kMaxTones];
    // state and settings for the snapshot (sequence lock)
    std::atomic<uint64_t> state_seq;
    CtlState state;
    CtlConfig state_cfg;
};

void ctl_init(Controller* c, double fs, const FastLockin* fast, GenCommandQueue* queue);
// Command thread: set or switch off; false if the settings are out of range.
bool ctl_set(Controller* c, const CtlConfig* cfg);
// Why ctl_set would refuse a setting, naming the setting at fault; null when it accepts it (ctl_set uses this).
const char* ctl_problem(const Controller* c, const CtlConfig* cfg);
void ctl_off(Controller* c);
// Render thread, at each block before rendering (output_render): records the tones' reference points and, when on,
// acts on the tone from output index n0.
void ctl_render(Controller* c, Generator* g, uint64_t n0, uint32_t frames);
// Any thread: the controller's present state and settings; false if no consistent copy was had.
bool ctl_latest(const Controller* c, CtlState* s, CtlConfig* cfg);
