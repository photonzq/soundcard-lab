// Output signals as functions of the output index (framework plan, Section 18).
//
// A generator is a set of sources. Each source computes the frame of output index n from its settings alone, is
// added to the output channels in its channel mask, and has its own start and stop index with raised-cosine ramps.
// Because every frame is a function of its index, any client can recompute the stimulus of any frame from the
// settings, and the lock-in or frequency response computes its reference phase the same way.
//
// Sources now: a DDS tone (64-bit phase accumulator, frequency changes phase-continuous at a chosen index), a stepped
// sine (a schedule of tones with settling, measuring window, ramps and gaps) and white noise (counter-based, so any
// frame can be recomputed). The kinds still to come are listed in SourceKind: each is one more case in the per-source
// function of generator.cpp, so the render path, the output ring and the clients do not change when they are added.
//
// Threading: gen_render is called by the render thread only. Settings are made before the stream starts; changes
// while it runs will come through the render thread's command queue (plan, Section 7).
#pragma once

#include <cstdint>

#include "nco.h"

constexpr uint32_t kMaxSources = 16;
constexpr uint32_t kMaxSteps = 1024;

enum SourceKind : uint32_t {
    SRC_NONE = 0,
    SRC_TONE = 1,          // DDS tone: continuous sine (one tone; a multitone is several tone sources)
    SRC_STEPPED_SINE = 2,  // a schedule of tones, each with settling, a measuring window, ramps and a gap
    SRC_NOISE = 3,         // white noise, uniform or Gaussian, a function of the index
    // To come, as further cases computed here from the index: SRC_SWEEP (exponential sweep), SRC_MLS
    // (maximum-length sequence), SRC_ARB (a sampled table uploaded by a client, played by a DDS phase with linear or
    // higher-order interpolation). Signals computed by a client, such as Python functions and one-liners or files,
    // come through a playback ring in shared memory that the client fills ahead (SRC_STREAM).
};

struct ToneState {
    uint64_t index0;  // index at which phase0 holds
    uint64_t phase0;  // 64-bit phase at index0 (2^64 = one cycle)
    uint64_t step;    // phase step per frame, nco_step(f, fs)
    bool pending;     // a change of frequency or phase waits at pending_index
    uint64_t pending_index;
    uint64_t pending_step;
    uint64_t pending_jump;  // phase added at the change (0 for a phase-continuous retune)
};

struct StepSchedule {
    uint32_t n;
    double freq[kMaxSteps];
    uint64_t step[kMaxSteps];  // 64-bit phase steps
    uint64_t settle;           // frames from the step's start to its measuring window (includes the ramp-up)
    uint64_t dwell;            // frames of the measuring window
    uint64_t ramp;             // frames of each raised-cosine ramp
    uint64_t gap;              // frames of silence after the ramp-down
    uint64_t length;           // settle + dwell + ramp + gap
};

struct Source {
    SourceKind kind;
    uint32_t channel_mask;  // bit c: added to output channel c
    double amplitude;       // peak amplitude, full scale = 1 (noise: rms)
    uint64_t start_index;
    uint64_t stop_index;  // the ramp-out starts here; UINT64_MAX: never
    uint32_t ramp_frames;
    ToneState tone;
    StepSchedule* steps;  // stepped sine; owned by the generator
    uint64_t seed;        // noise
    uint32_t gaussian;    // noise: 1 Gaussian, 0 uniform
};

struct Generator {
    uint32_t channels;
    uint32_t sample_rate;
    uint32_t n_sources;
    Source src[kMaxSources];
    CosTable table;  // interpolated cosine table (nco.h)
};

void gen_init(Generator* g, uint32_t channels, uint32_t sample_rate);
void gen_free(Generator* g);

// Add a source; each returns the source's number or -1. Times are in frames of output index; ramp in frames.
int gen_add_tone(Generator* g, uint32_t channel_mask, double freq_hz, double amplitude, double phase_rad,
                 uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames);
int gen_add_stepped_sine(Generator* g, uint32_t channel_mask, const double* freqs, uint32_t n, double amplitude,
                         uint64_t settle, uint64_t dwell, uint64_t ramp, uint64_t gap, uint64_t start_index);
int gen_add_noise(Generator* g, uint32_t channel_mask, double rms, uint64_t seed, bool gaussian, uint64_t start_index,
                  uint64_t stop_index, uint32_t ramp_frames);

// DDS: change a tone's frequency at an output index, phase-continuous, optionally with a phase jump.
bool gen_retune(Generator* g, int source, double freq_hz, double phase_jump_rad, uint64_t at_index);

// Fill frames * channels interleaved samples for output indices first .. first + frames - 1 (the sum of all
// sources). Render thread only; indices must not go back.
void gen_render(Generator* g, uint64_t first, uint32_t frames, float* out);

// The 64-bit phase of a tone source at index n (for a reference), valid for indices after its last change.
uint64_t gen_tone_phase(const Generator* g, int source, uint64_t n);

// A stepped sine's step k: its frequency, its 64-bit phase step, its first frame and its measuring window
// [window_start, window_start + window_frames). The step's phase is 0 at its first frame. Returns false past the end.
bool gen_step_info(const Generator* g, int source, uint32_t k, double* freq_hz, uint64_t* phase_step,
                   uint64_t* step_start, uint64_t* window_start, uint64_t* window_frames);

// The index just after the last frame any source produces (UINT64_MAX if a source never stops).
uint64_t gen_end_index(const Generator* g);
