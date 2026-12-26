// The pass-through (framework plan, Section 30; interfaces.md, Section 23): the render thread plays input frames on
// the output. A pass-through source of the generator (SRC_PASS) plays output frame n_out from input frame
//
//     n_in = n_out - L,                                                         (framework plan, Eq. 84)
//
// with one offset L for all such sources. On one interface the input and the output share a clock, so a constant L is
// a constant latency, D = L + Delta frames from input jack to output jack (Delta of Eq. 14).
//
// Choosing L. When a pass-through source first plays on an input, the render thread measures, for one second, the
// largest gap between the last output frame of the block it writes and the newest input frame the capture thread has
// published (L must be at least n0 + frames - w_in for a block of `frames` frames from n0, with w_in the smallest
// write count among the rings read by sources and modulators). It then sets L to that least value plus the margin
// T_m, or, when the user set a latency, to round(latency * fs - Delta), refused if that is below the least plus the
// margin. The sources play silence while it measures. Switching between raw alone and a route using a separate
// filtered stream starts a new measurement. After idle we reuse L only if the first block still has the margin.
// An input ingested in the same driver callback as the output, before the output renders (an ASIO stream; framework
// plan, Section 160), meets no jitter between two threads: its least offset is the same in every callback, 0 where the
// rings and the output count from the same switch. The margin is then left out of L, of the check after idle and of
// the refusal of a latency set (the user's case C of Section 160.3); it still sets the ramps and the drift's limit.
// An offset larger than the rings hold (the frame n0 - L older than the oldest intact one, w + K - capacity) reads only
// overwritten frames: a latency set against a Delta gone stale, or a long drift between two clocks. It is refused when
// chosen, and a playing or resuming offset that reaches it is measured again (Section 160.6).
//
// Missing frames. Each block, the render thread copies the frames n0 - L ... n0 - L + frames - 1 of every ring that a
// source reads, plus up to R frames beyond (the lookahead), with the lossy reader (ring.h, Eq. 7), which never waits.
// A frame is missing if it has not arrived, was overwritten, lies in a gap or silent record of the block records, or
// is the first frame after a break (a discontinuity, a new session or a change of the input filter). Missing frames
// play as silence; the gate ramps down over the R frames before them (as far as the lookahead shows them) and up over
// the R frames after them, with R = min(T_m fs, the generator's ramp). The first missing frame of each run gives an
// event (EV_PASS_MISSING). A frame that has not arrived yet cannot be seen ahead, so a late capture thread gives a
// ramp-up after its gap but a step at its start.
//
// The clocks. The headroom, w_in + L - (n0 + frames), is the number of frames the input is ahead of what the block
// needs. On one clock it moves only with the jitter of the two threads (a packet's worth with timer-driven
// streams), so the drift is taken from its smallest value in each second of output, against that of the first
// second after L was chosen. A change beyond the margin gives one event (EV_PASS_DRIFT). A late packet can also
// lower a window's minimum on a shared clock.
//
// Threads. The main thread hands the render thread an input (pass_swap_input) and takes it back before the input
// closes. The render thread acknowledges a replacement after the generator has consumed or skipped the block.
// Settings come from the command thread under a sequence count. Nothing here allocates, waits or takes a lock
// in the render thread.
#pragma once

#include <atomic>
#include <cstdint>

#include "block_log.h"
#include "events.h"
#include "generator.h"
#include "ring.h"
#include "shm_layout.h"

constexpr double kPassMeasureSeconds = 1.0;  // the measurement of the least offset

// The input the pass-through reads, with buffers sized for it. Made and freed by the main thread.
struct PassInput {
    StreamViews* rings[2];  // [PASS_FILTERED] (null if there is no filtered stream: the raw one is read) and [PASS_RAW]
    uint32_t channels;
    uint32_t sample_rate;
    uint64_t largest_write;  // K of the input streams
    uint64_t cap;            // frames each buffer holds: a block and its lookahead
    float* data[2];          // cap frames of `channels` channels
    float* gate[2];          // cap factors
    uint8_t* status[2];      // cap entries: 0 missing, 1 data, 2 not arrived yet (lookahead only)
    BlockRecord* recs;
    uint64_t recs_cap;
    // Set by the main thread before the input is handed over: the input's frames are ingested in the same driver
    // callback as the output, before it renders (an ASIO stream), so that the margin is left out (Section 160).
    bool same_callback;
};

// Make an input of a capture stream (filtered may be null), with buffers for blocks of up to cap_frames frames.
PassInput* pass_input_make(StreamViews* raw, StreamViews* filtered, uint32_t channels, uint32_t sample_rate,
                           uint64_t cap_frames);
void pass_input_free(PassInput* in);

enum PassStateCode : uint32_t {
    PASS_OFF = 0,           // no pass-through source plays
    PASS_MEASURING = 1,     // measuring the least offset; the sources play silence
    PASS_PLAYING = 2,
    PASS_REFUSED = 3,       // the latency set is below the least the interface allows plus the margin (no margin
                            // for an input of the same callback), or beyond what the rings hold: silence
    PASS_NO_INPUT = 4,      // no input stream
    PASS_RATE_DIFFERS = 5,  // the input's sample rate differs from the output's: silence
};

struct PassConfig {
    double margin_s;    // T_m, s (0 < T_m <= 0.05)
    double latency_s;   // 0: the least offset plus the margin; > 0: the latency D from input jack to output jack, s
    double delta;       // Delta of Eq. 14, frames (n_in = n_out + delta)
    uint32_t ramp_max;  // frames: the ramps at missing frames last min(T_m fs, ramp_max)
};

struct PassStatus {
    uint32_t state;        // PassStateCode
    int64_t L;             // the offset in use (frames), valid when playing
    int64_t least;         // the least offset measured (frames)
    uint64_t missing;      // missing frames played as silence since L was chosen
    int64_t headroom;      // frames the input is ahead of the newest block's need
    int64_t headroom_min;  // its smallest value since L was chosen
    int64_t drift;         // the smallest headroom of the last whole second minus that of the first (frames)
    uint64_t index;        // output index of the block these figures belong to
};

struct PassThrough {
    // main thread -> render thread
    std::atomic<PassInput*> input;
    std::atomic<uint64_t> input_generation;      // published after exchanging input
    std::atomic<uint64_t> finished_generation;   // render thread -> main thread, after the last consumer
    PassConfig pending;
    std::atomic<uint64_t> cfg_seq;  // odd while the command thread writes `pending`
    // render thread
    uint64_t cfg_seen;
    PassConfig cfg;
    uint64_t block_generation;  // sampled before borrowing the input for this block
    const PassInput* seen_input;
    bool timed_filtered;  // the current offset measurement includes a separate filtered stream
    bool resume_pending;
    uint32_t state;
    int64_t L;
    int64_t least;
    uint64_t measure_end;
    uint64_t since_bad[2];
    bool in_missing_run;
    bool have_headroom0;
    bool drift_reported;
    int64_t headroom0;  // the smallest headroom of the first second
    int64_t win_min;    // the smallest headroom of the second in progress
    uint64_t win_end;   // output index at which that second ends
    int64_t drift;
    int64_t headroom_min;
    uint64_t missing;
    // status for other threads (sequence lock)
    std::atomic<uint64_t> st_seq;
    PassStatus st;
};

void pass_init(PassThrough* p);
// Command thread: new settings. The render thread measures the offset again.
void pass_configure(PassThrough* p, const PassConfig* c);
// Single main-thread writer, one serial renderer. True means *old can be reclaimed. With no renderer or no
// previous input this is immediate. Otherwise wait up to wait_ms for a block that observed the replacement
// to finish. On timeout the exchange still stands but *old may be in use. Keep its buffers and mappings alive.
bool pass_swap_input(PassThrough* p, PassInput* in, bool render_running, uint32_t wait_ms, PassInput** old);
// Render thread, before gen_render: fill g->pass for the frames n0 ... n0 + frames - 1. Pair every call with
// pass_finish_block, even if no data was available or an urgent stop skipped the generator.
void pass_block(PassThrough* p, Generator* g, uint64_t n0, uint32_t frames, EventRing* events, uint32_t stream_id,
                uint32_t session, uint64_t qpc_100ns);
void pass_finish_block(PassThrough* p, Generator* g);
// Render thread, when the output starts again (a new session): measure again at the next block.
void pass_render_restart(PassThrough* p);
// Any thread: the newest status; false if no consistent copy was had.
bool pass_status(const PassThrough* p, PassStatus* out);

// The raised-cosine weight of a frame d frames from the nearest missing one, for ramps of R frames (1 for d >= R).
double pass_ramp_weight(uint64_t d, uint32_t R);
