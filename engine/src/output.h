// The render side's counterpart of the ingest (framework plan, Section 18): it renders frames from the generator at
// the next output index, holds them within the level limit, and publishes them, with a block record, into the output
// ring of the render stream's mapping, so that clients read the exact stimulus and a recording can include it.
//
// The output ring's index is the device's time line: when the device ran out of frames, output_skip writes the frames
// it played without new data as a gap of zeros and moves the index on by as many ("skip with the device", Table 24),
// so that a frame's index stays the number of frames the device has played before it since the stream started.
// (Table 24 of framework_plan.md, Section 18: the two ways to continue after the render thread was late by k frames.)
//
// Nothing here allocates after output_init; counters are atomics that the main thread copies into the state record.
#pragma once

#include <atomic>
#include <cstdint>

#include "block_log.h"
#include "events.h"
#include "generator.h"
#include "ring.h"

struct OutputCounters {
    std::atomic<uint64_t> packets;
    std::atomic<uint64_t> frames;
    std::atomic<uint64_t> underruns;
    std::atomic<uint64_t> skipped_frames;
    std::atomic<uint64_t> clipped_samples;
    // Samples held at the level limit on each of the first kClipChannels channels, so that a measurement on some
    // outputs is not failed by clipping on another (interfaces.md, Section 8.5). Reset with clipped_samples.
    // 32 = kClipChannels (below), the bits of the 32-bit channel masks the generator and output_clipped_on use.
    std::atomic<uint64_t> clipped_channel[32];
    // A reset of packets, underruns, skipped frames and clipped samples (CMD_COUNTERS_RESET), applied by the render
    // thread at its next block as for IngestCounters.
    std::atomic<uint32_t> reset_request;
    std::atomic<uint32_t> reset_done;
    // The generator's blocks that took longer to render than they last, the longest of them as millionths of its
    // block, and the harmonics a frame it played (framework_plan.md, Section 133.4): the render thread counts them, the
    // engine's main loop says so on the console, since the underrun that follows comes from the generator.
    std::atomic<uint64_t> slow_renders;
    std::atomic<uint32_t> slow_worst_ppm;
    std::atomic<uint32_t> slow_harmonics;
};

constexpr uint32_t kClipChannels = 32;

// Samples held at the level limit on the channels of a mask, so far.
inline uint64_t output_clipped_on(const OutputCounters& c, uint32_t mask) {
    uint64_t n = 0;
    for (uint32_t ch = 0; ch < kClipChannels; ++ch)
        if (mask >> ch & 1u) n += c.clipped_channel[ch].load(std::memory_order_relaxed);
    return n;
}

struct Output {
    Ring* ring;
    BlockRing* blocks;
    EventRing* events;  // may be null
    uint32_t stream_id;
    uint32_t channels;
    uint32_t sample_rate;
    uint64_t largest_write;  // K of the output ring: no single publication exceeds it
    Generator* gen;
    float limit;      // level limit, linear (full scale = 1)
                      // (10^(L / 20) for the limit L in dBFS, set by output_init)
    float* scratch;   // largest_write * channels samples, allocated by output_init
    bool clip_reported;
    uint32_t session;
    OutputCounters counters;
    // Changes while the stream plays (gen_commands.h): null unless the engine executable sets it; output_render applies
    // the queue at the first index of each block, before rendering (notes/framework/interfaces.md, Section 6).
    struct GenCommandQueue* commands;
    const std::atomic<uint64_t>* stop_requested;
    // The feedback controller (feedback.h): records the tones' reference points and acts on a tone, at the first
    // index of each block after the command queue; null when not used.
    struct Controller* feedback;
    const std::atomic<uint64_t>* stop_resumed;
    // The pass-through (passthrough.h): fills the generator's pass block at each block, after the command queue and
    // the controller and before gen_render; null when not used. The control outputs (SRC_CONTROL) take the newest
    // value of the fast demodulators or the controller from `feedback` at the same point.
    struct PassThrough* pass;
};

bool output_init(Output* o, Ring* ring, BlockRing* blocks, EventRing* events, uint32_t stream_id, uint32_t channels,
                 uint32_t sample_rate, uint64_t largest_write, Generator* gen, double level_limit_dbfs);
void output_free(Output* o);

// Output index of the next frame to be rendered.
inline uint64_t output_next_index(const Output* o) { return ring_write_count(o->ring); }

// Render `frames` frames (at most largest_write) at the next output index into o->scratch, within the level limit,
// publish them into the output ring with a block record carrying the device's play position (frames since the
// stream started) and its time, and return o->scratch for conversion into the device's buffer.
const float* output_render(Output* o, uint32_t frames, uint64_t play_position, uint64_t qpc_100ns, uint32_t flags);

// The device played `frames` frames without new data: record them as a gap of zeros and move the index on.
void output_skip(Output* o, uint64_t frames, uint64_t play_position, uint64_t qpc_100ns);

// The device counted `count` interruptions whose length nobody knows (AAudio's xrun count): the underrun counter, which
// FRA compares over a measurement, rises by them without a gap in the ring (android_aaudio_review.md, finding 1).
void output_note_interruptions(Output* o, uint64_t count);

// A new session starts (the render stream was started again): the next block record carries BLK_SESSION_START.
void output_new_session(Output* o);
