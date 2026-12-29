// One frequency-response measurement. A worker reads the rings without blocking capture, render or live analysis.
#pragma once

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <thread>
#include <vector>

#include "auto_level.h"
#include "gen_commands.h"
#include "gen_filter.h"
#include "output.h"
#include "refine.h"
#include "results_layout.h"
#include "shm_layout.h"

// The dwell of a stepped sine's step at f_hz, in seconds (framework_plan.md, Section 90, Eq. 335): the longer of the
// minimum dwell and 16 periods of the step's own frequency.
// The 16 periods: the stepped sine's floor before Section 90, a design choice the user kept when the rule became per
// point (Section 90.1; for the Sweeps page the user chose 16 over the sweeper's own floor of 4). It also lets the SNR
// estimate cut every window into at least four segments of at least four cycles each (fra_stepped_snr, plan Section
// 45.2). With the page's default minimum dwell of 240 ms the rule changes nothing above 16 / 0.240 s = 66.7 Hz
// (Section 90.2).
inline double fra_step_dwell_s(double min_dwell_s, double f_hz) { return std::max(min_dwell_s, 16.0 / f_hz); }

enum FraRunState : uint32_t {
    FRA_IDLE, FRA_ALIGNING, FRA_MEASURING, FRA_COMPLETE, FRA_CANCELLED, FRA_FAILED, FRA_ANALYZING
};

struct FraSettings {
    double low_hz, high_hz, level_dbfs, settle_s, dwell_s;
    int64_t points, output, response, reference;  // zero-based channels; reference -1 uses the generator
    bool normalize, swept;
    double sweep_s, tail_s;
    uint32_t excitation; // 0 log, 1 linear, 2 white, 3 pink, 4 MLS, 5 speech-shaped, 6 external
    uint32_t order;
    double trigger_level;
    uint32_t output_mask;  // the outputs the excitation plays on (0: `output` alone); `output` is its lowest channel,
                           // whose rendered samples are the reference (interfaces.md, Section 8.5)
    bool level_rms = false;  // the impulse methods: level_dbfs is the excitation's rms, dB re a full-scale sine's rms
                             // (AES17), not its peak; for a sine the two are the same number
                             // (the convention: 0 dB is the rms of a sine whose peak is full scale, 1 / sqrt(2) FS,
                             // so a signal of rms r FS reads 20 log10(r sqrt(2)) dB; a sine of peak A has rms
                             // A / sqrt(2) and reads 20 log10 A, its peak level)
    // The impulse methods' excitation beyond the analysis band (fra_impulse_review.md, finding 1, option B): the
    // octaves below low_hz and above high_hz that the excitation plays as well and the division regularises over,
    // 0 to 4 each (fra_excitation_band). The analysis band stays low_hz to high_hz; the external trigger, whose
    // excitation the engine does not play, ignores them.
    double excite_below_oct = 0.0, excite_above_oct = 0.0;
    // The external mode running free (framework_plan.md, Sections 176.9 and 176.10; fra_start_free; command 70's
    // args[6]). delay_s: how long, in seconds, the response input lags the reference input, for example the sound's
    // travel from a loudspeaker to the microphone, or a converter's latency on one input only. The run delays the
    // reference by as much before cutting both inputs into segments: the whole frames by a delay line, the fraction of
    // a frame left over as a phase shift of each bin (xspec_response). Each response segment is then paired with the
    // reference segment that excited it; a lag left in place would pair part of each response segment with reference
    // frames outside its segment and lower the coherence by about (1 - lag / segment length)^2 (plan Eq. 576). 0: the
    // inputs are taken as simultaneous. From 0 to below one segment.
    double delay_s = 0.0;
    // The External trigger averaged over hits (framework_plan.md, Sections 176.3 and 176.9; fra_start_external; command
    // 73's iargs[0] bits 37 to 52 for `hits`, args[7] for `tau_w_s`).
    // hits: how many hits are averaged into H1, H2 and the coherence, each hit being the record taken at one crossing
    // of the Trigger level on the reference input (the force of an impact hammer). 0 or 1: the single hit of before,
    // shown as its impulse response.
    uint32_t hits = 0;
    // tau_w_s: the time constant tau_w, in seconds, of the exponential window on the response of each hit's record.
    // From the trigger on, the response is multiplied by e^(-t / tau_w), t the time since the trigger (before the
    // trigger, by 1). Its purpose: a lightly damped structure still rings at the record's end, and a response cut off
    // there spreads its energy into the neighbouring bins (leakage); the window makes it die away within the record,
    // and the noise late in the record counts less (Herlufsen, p. 52). Its price: every mode seems more damped, its
    // decay rate raised by 1 / tau_w and its damping ratio by 1 / (2 pi f0 tau_w) (Herlufsen, pp. 52 and 53; plan
    // Eq. 577), which the page's curve fit takes out again. For example, tau_w a fifth of the Decay tail leaves the
    // response's weight at e^-5 = 0.7 % at the record's end. 0: no window, the response taken as recorded.
    double tau_w_s = 0.0;
};

// The generation and session of the input and output streams (StreamStatus): a stream reopened has another pair.
struct FraStreamKeys {
    uint32_t in_generation = 0, in_session = 0, out_generation = 0, out_session = 0;
    bool operator==(const FraStreamKeys& o) const {
        return in_generation == o.in_generation && in_session == o.in_session && out_generation == o.out_generation &&
               out_session == o.out_session;
    }
};

// A delay alignment kept for stepped runs without a reference input (framework_plan.md, Section 89; interfaces.md,
// Section 13.5): the offset between the input index and the output index of the same frame of the excitation, the
// random offset of the two streams' indices plus the delay of the path from the output to the response input. It
// holds while neither stream reopens (the keys); another output, response input or the filtered input do not drop it.
struct FraAlignment {
    bool have = false;
    double offset_frames = 0.0;
    double quality = 0.0;  // the pilot's correlation (DelayEstimate::quality)
    double seconds = 0.0;  // the pilot's length
    uint32_t output = 0, response = 0;
    bool filtered = false;  // taken on the filtered input
    bool by_run = false;    // a stepped run's own pilot (true) or code 79's alignment (false)
    FraStreamKeys keys = {};
    std::chrono::steady_clock::time_point at = {};
};

// A pilot is found when its correlation peak stands this many standard deviations of the correlation of unrelated
// noise, 1 / sqrt(N) for a pilot of N frames, above zero (framework_plan.md, Section 89; the user's choice): quality >=
// kFraPilotSigmas / sqrt(N).
// Derivation (plan Section 89.3, Eqs. 328 to 330): for a pilot x of variance sigma_x^2 against independent white noise
// w of variance sigma_w^2, sum_n x(n) w(n + l) over N frames has mean 0 and variance N sigma_x^2 sigma_w^2, while the
// normalisation is about N sigma_x sigma_w, so the correlation at one lag scatters by sqrt(N) / N = 1 / sqrt(N). Over
// L nearly independent lags noise passes k / sqrt(N) at about 2 L Q(k) of them, Q the Gaussian tail; the user chose
// k = 6 from 5, 6 and 7: Q(6) = 9.87e-10, so with L = 0.6 s of lags (28 800 at 48 kHz) noise passes in
// 2 * 28 800 * 9.87e-10 = 5.7e-5 of the alignments (2.3e-4 at 192 kHz). The former fixed limit 0.02 lay only 2.59
// standard deviations up for a 0.35 s pilot at 48 kHz and let about 275 noise lags pass it (Eq. 330).
constexpr double kFraPilotSigmas = 6.0;

// A pass of the automatic refinement (framework_plan.md, Section 108.10): the frequencies the rule chose, which the
// worker hands to the command thread, and the stepped sine the command thread built of them and posted in the FRA's
// slot, which it hands back. The schedule's fields are the source's own copies (gen_add_stepped_sine_dwells).
struct FraPass {
    std::vector<double> freq;                    // the worker's: the frequencies to measure, rising
    // The worker's, for a step of the automatic level (framework_plan.md, Section 143.7): one step at its own amplitude
    // (FS), with no prelude of silence, adding `counts` steps to the status's total (a point's first step was counted
    // at the start; a second try of a point is one more). A refinement's pass has auto_step false: the run's amplitude,
    // 0.10 s of silence, and its frequencies added to the total.
    bool auto_step = false;
    double amplitude = 0.0;
    uint32_t counts = 0;
    std::vector<uint64_t> step, dwell, begin;    // the command thread's: each step's phase step, window, start
    uint64_t prelude = 0, settle = 0;            // frames: the silence before the first step, each step's settle
    uint64_t ticket = 0;                         // the generator's ticket of the pass's source
    const char* why = nullptr;                   // why it was not posted
};

// A pilot is searched for over the run's search (fra_start's search_frames: the streams' buffering plus 0.5 s, the
// impulse methods' slack) widened by FraRun::pilot_search_extra_s, as far as the input ring holds it after the pilot,
// never less than the search itself (framework_plan.md, Sections 89.8 and 89.9). The engine's start option
// --pilot-search-s S sets it to S - 0.5 s; by default it is 0, the search alone (the user's choice), and a longer path,
// such as through a wireless or network link, needs the option.
// The 0.5 s is the slack that fra_start's caller adds to the streams' buffering for the search; the option's S
// counts from the buffering, so it adds S - 0.5 s beyond that slack (Section 89.9).

struct FraRun {
    std::thread worker;
    std::atomic<bool> stop{false};
    const std::atomic<uint64_t>* urgent_stop = nullptr;
    uint64_t stop_generation = 0;
    std::atomic<FraRunState> state{FRA_IDLE};
    std::atomic<uint32_t> done{0};
    uint64_t id = 0;
    uint32_t total = 0;
    uint32_t output_mask = 0;  // the excitation's outputs: clipping is judged on these channels only
    bool filtered_input = false;  // measured on the filtered input stream (input_filter.h): the result is flagged
    // The capture device's sample format (SampleFormat, sample.h), which the clip test of a measured window and the
    // automatic level's share of clipped samples need: a 16-bit input's positive rail reads 32767 / 32768, below the
    // threshold of the other formats (sample_at_full_scale). The caller sets it before fra_start, fra_align_start or
    // fra_start_external, as it sets filtered_input; FMT_UNKNOWN takes the other formats' threshold.
    uint32_t input_format = FMT_UNKNOWN;
    void* results = nullptr;      // the results mapping: the worker publishes partial results into the run's slot,
                                  // the command thread the complete one after joining it (never both at once)
    const char* message = "";
    FraResultInfo info = {};
    ImpulseResultInfo impulse_info = {};
    std::vector<float> impulse;
    // The noise impulse on the frames of `impulse` (plan Section 45): the same size as impulse when the run has a noise
    // estimate, empty otherwise; published as the impulse slot's second channel.
    std::vector<float> noise;
    // The unity path's impulse on the frames of `impulse` (fra_impulse_review.md, finding 1, option D): what the run's
    // division gives for its reference divided by itself, which the gateway gates as it gates the impulse to find the
    // gate's own error. Empty when the run has none (an external trigger with one input, which divides nothing).
    // Published as the impulse slot's last channel, flagged RESF_UNITY.
    std::vector<float> unity;
    // A swept or periodic run without a recorded reference input, with a filter on the FRA's slot: the excitation as
    // the generator plays it without that filter, one value per frame of the excitation, which the run divides by in
    // place of the rendered output (fra_start fills it; empty otherwise).
    std::vector<float> excitation;
    uint64_t first = 0, end = 0;
    uint32_t rate = 0;
    // The stepped table, one column of kFraRows values per point, H1 un-normalized (plan Section 57). Only the worker
    // appends while it measures; the command thread reads it after joining the worker.
    std::vector<std::array<float, kFraRows>> table;
    // The first column a gateway lacks (the FRA status command's iargs[0] - 1), -1 for none: the worker's next window
    // starts there and clears it (after the run the command thread publishes that window at once).
    std::atomic<int64_t> want_from{-1};
    // The delay alignment (framework_plan.md, Section 89). `keys` are the streams' of the run being started, set by
    // fra_start's and fra_align_start's caller. `kept` belongs to the command thread; a worker that finds an alignment
    // writes `found` and then sets found_ready, and the command thread moves it into `kept` (fra_alignment_now).
    FraStreamKeys keys = {};
    FraAlignment kept = {};
    FraAlignment found = {};
    std::atomic<bool> found_ready{false};
    bool align_only = false;  // the run is code 79's alignment: it publishes no result
    // Seconds by which a stepped run's or an alignment's pilot is searched for beyond search_frames (fra_pilot_search):
    // the engine's --pilot-search-s less 0.5 s, set once at start (framework_plan.md, Section 89.9).
    double pilot_search_extra_s = 0.0;
    // Where the engine runs on ASIO, the rings are tied (framework_plan.md, Section 110.19, design C): the input frame
    // taken while output frame n sounds has the index n + tied_offset, the rings' shift plus the driver's latencies.
    // The caller sets both before fra_start and fra_align_start; a run then maps the output onto the input by them
    // instead of through the time stamps (capture_origin).
    bool tied = false;
    int64_t tied_offset = 0;
    // The automatic refinement (framework_plan.md, Section 108.10; interfaces.md, Section 13.7). `refine_next` is code
    // 89's setting for the next stepped run, the command thread's: fra_start takes it into `refine` and clears it, so
    // that a run started without code 89 does not refine. A refining run measures in passes inside the run: after a
    // pass the worker applies the rule (refine.h) to the table in frequency order, writes the frequencies into `pass`
    // and sets pass_state 1; the command thread (fra_refine_poll) builds their stepped sine without a pilot, with the
    // run's settle, dwells and ramps and the FRA slot's filter, posts it, adds its steps to `total` and sets 2, or sets
    // 3 with pass.why; the worker measures it on the run's alignment. `cfg` and `amplitude` are the run's, for the
    // passes; `passes` counts those posted (the command thread's) and `added` the points they hold.
    RefineSettings refine_next = {};
    RefineSettings refine = {};
    // The automatic level (auto_level.h; framework_plan.md, Section 143.7; interfaces.md, Section 13.11): code 22's
    // setting for the next stepped run, the command thread's, which fra_start takes into `auto_level` and clears, as
    // the refinement's. A stepped run with it on plays one step at a time, each a pass of one step at its own drive.
    AutoLevelSettings auto_next = {};
    AutoLevelSettings auto_level = {};
    FraSettings cfg = {};
    double amplitude = 0.0;
    std::atomic<uint32_t> pass_state{0};
    FraPass pass;
    uint32_t passes = 0;
    uint32_t added = 0;
    // The external mode running free (framework_plan.md, Sections 176.9 and 176.10; fra_start_free), set by its start
    // and cleared by every other. Its result has a slot of its own (kXResponseSlot), which the worker alone writes: its
    // last result goes in before the run's state changes, so fra_poll and fra_want publish nothing for it. A stop
    // completes it with the average so far; `done` counts the segments averaged and `total` is 0, since it has no end.
    bool xmode = false;
};

inline bool fra_active(const FraRun& run) {
    const FraRunState state = run.state.load(std::memory_order_acquire);
    return state == FRA_ALIGNING || state == FRA_MEASURING || state == FRA_ANALYZING;
}

// The command thread owns the worker's lifetime and publishes its results after joining. Stop and join before
// closing either stream. The staging generator must be empty. The excitation plays through the filter of the FRA's
// slot in `filters` (gen_filter.h; null: none), which nothing divides out (interfaces.md, Section 25.3): the stepped
// sine's reference is the generator's phase, and a swept or periodic run without a recorded reference input divides
// by the excitation rendered without the filter (FraRun::excitation) instead of the rendered output.
const char* fra_start(FraRun& run, const FraSettings& cfg, Generator& staging, GenCommandQueue& queue,
                      StreamViews& input, StreamViews& output, const OutputCounters& counters, double limit,
                      uint64_t search_frames, const GfBank* filters = nullptr);
// The frames 0 .. frames - 1 of a source as the generator renders it alone on one channel from its start, without a
// filter, into `out` (the source's memory is only read). Every source is a function of the frames since its start, so
// these are the frames the output plays from the source's first frame on, less its filter and the other sources.
// False if out of memory.
bool fra_excitation_reference(const Source& unfiltered, uint32_t rate, uint64_t frames, std::vector<float>& out);
// The level of an impulse method's excitation (interfaces.md, Section 13): `level` = 10^(L/20) for the level L asked
// for, the peak or, with cfg.level_rms, the rms re a full-scale sine's (AES17). `noise` is the periodic noise's source
// (its table of `period` frames), or null for an MLS (cfg.excitation 4) or a sweep. Returns the amplitude to give the
// source; *peak (FS) and *rms_aes17 (FS re a full-scale sine's rms) receive what it plays.
double fra_excitation_amplitude(const FraSettings& cfg, const Source* noise, uint32_t period, double level,
                                double* peak, double* rms_aes17);
// The band an impulse method's excitation plays and its division regularises over (fra_impulse_review.md, finding 1,
// option B): from low_hz 2^-excite_below_oct to high_hz 2^excite_above_oct, the top at most 0.45 fs but never below
// high_hz. The external trigger (excitation 6), whose excitation the engine does not play, keeps the analysis band.
void fra_excitation_band(const FraSettings& cfg, double fs, double* f1, double* f2);
void fra_cancel(FraRun& run, GenCommandQueue* queue);
// The frames over which a stepped run or an alignment searches for its pilot of `pilot` frames (framework_plan.md,
// Sections 89.8 and 89.9): `search` widened by `extra_s` seconds (FraRun::pilot_search_extra_s; 0 or less: not
// widened), shortened to what the input ring holds after the pilot, and never below `search` (the caller then refuses a
// pilot and search that do not fit).
uint64_t fra_pilot_search(uint64_t search, uint64_t pilot, const StreamViews& input, double extra_s);
// The delay alignment alone (code 79; framework_plan.md, Section 89): the noise pilot of `seconds` at cfg.level_dbfs on
// cfg's outputs, found on cfg.response, kept as run.kept once the command thread collects it (fra_alignment_now). The
// run counts no steps (total 0) and publishes no result. cfg's frequencies, points and reference are not read.
const char* fra_align_start(FraRun& run, const FraSettings& cfg, double seconds, Generator& staging,
                            GenCommandQueue& queue, StreamViews& input, StreamViews& output,
                            const OutputCounters& counters, double limit, uint64_t search_frames,
                            const GfBank* filters = nullptr);
// Command thread: the alignment kept for the streams `keys`, after taking one a worker found; one kept for other
// streams is dropped (a stream reopened). Null when there is none.
const FraAlignment* fra_alignment_now(FraRun& run, const FraStreamKeys& keys);
// Command thread: drop the alignment kept, and one a worker found and the command thread has not taken yet.
void fra_alignment_forget(FraRun& run);
const char* fra_start_external(FraRun& run, const FraSettings& cfg, StreamViews& input);
// The external mode running free (framework_plan.md, Sections 176.9 and 176.10; interfaces.md, Section 13.14): nothing
// is played; the reference input cfg.reference, delayed by cfg.delay_s, and the response input cfg.response are cut
// into Hann segments of the power of two of frames at or above cfg.dwell_s (at most kXMaxSegment), half a segment
// apart, and their cross-spectral averages (xspectrum.h) give H1, H2, the coherence and the SNR of Eq. 575 for the bins
// from cfg.low_hz to cfg.high_hz, published into kXResponseSlot about every 0.25 s until the run is stopped. A break in
// the input drops the segment being filled, a segment with an input at or above 0.999 FS is left out, and both are
// counted; an input that delivers nothing for 3 s ends the run, its average kept.
const char* fra_start_free(FraRun& run, const FraSettings& cfg, StreamViews& input);
void fra_poll(FraRun& run, GenCommandQueue* queue, void* results);
// Command thread, at each turn of its loop: a refinement pass the worker asked for (FraRun::pass_state 1) built as a
// stepped sine of its frequencies in `staging` (which must be empty), through the filter of the FRA's slot in
// `filters`, and posted in the FRA's slot (framework_plan.md, Section 108.10).
void fra_refine_poll(FraRun& run, Generator& staging, GenCommandQueue& queue, const GfBank* filters);
// A gateway's request from the FRA status command: `from` the first column of the stepped table it lacks, or -1 for
// none, which leaves another gateway's request in place. While the run measures, the worker's next window starts
// there (once); after it, the command thread publishes that window now (complete, or partial for a cancelled or
// failed run). Call after fra_poll.
void fra_want(FraRun& run, int64_t from, void* results);
