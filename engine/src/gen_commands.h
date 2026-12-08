// Changes to the output while it plays (notes/framework/interfaces.md, Section 6). The engine's command thread posts
// tone changes into a single-producer, single-consumer queue; the render thread drains it at the first index of each
// block, in output_render, before gen_render, so that the generator is only ever touched by the render thread.
//
// A tone change works through the generator's own interface: a new tone starts with a ramp; a frequency change is the
// phase-continuous retune; an amplitude or channel change cross-fades the old tone's ramp-out into a new tone's ramp-in
// at the same frequency and phase, so that the output never steps; a tone that is switched off ramps out. Tone
// sources that have finished their ramp-out are removed from the generator, so their slots are used again.
#pragma once

#include <atomic>
#include <cstdint>

#include "generator.h"

constexpr uint32_t kMaxTones = 4;
constexpr uint32_t kGenQueue = 64;  // a power of two

enum GenCommandKind : uint32_t { GC_NONE = 0, GC_TONE_SET = 1, GC_TONE_OFF = 2 };

struct GenCommand {
    uint32_t kind;  // GenCommandKind
    uint32_t tone;  // 0 .. kMaxTones - 1
    uint32_t channel_mask;
    uint32_t reserved;
    double freq_hz;
    double amplitude;  // peak, full scale = 1
};

struct GenCommandQueue {
    GenCommand items[kGenQueue];
    std::atomic<uint64_t> head;  // written by the command thread
    std::atomic<uint64_t> tail;  // written by the render thread
    uint32_t ramp_frames;        // ramps of tone starts, stops and amplitude changes
    // Render thread only: the generator source that plays each tone (-1: off), and its settings.
    int source[kMaxTones];
    double freq[kMaxTones];
    double amplitude[kMaxTones];
    uint32_t mask[kMaxTones];
    std::atomic<uint64_t> applied_index;  // output index of the last change applied (for diagnostics)
};

void gen_commands_init(GenCommandQueue* q, uint32_t ramp_frames);

// Command thread: queue a change. Returns false if the queue is full.
bool gen_commands_post(GenCommandQueue* q, const GenCommand* c);

// Render thread, at the first index of a block, before gen_render: apply every queued change at `index`.
void gen_commands_apply(GenCommandQueue* q, Generator* g, uint64_t index);
