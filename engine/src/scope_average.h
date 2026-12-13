// The scope's triggered (time, vector) average: the records of the scope's triggered traces, each resampled to its
// interpolated trigger time and averaged sample by sample, so that what is not locked to the trigger averages away
// while the waveform locked to it stays (framework_plan.md, Section 52; interfaces.md, Section 31).
//
// A record is the span's frames around one trigger: sample i of the average belongs to the fractional input index
// t_trig - pre + i. The input is read at whole frames, so each record is resampled to those times by a windowed sinc
// of kAvgHalf taps on either side (a Kaiser window, beta kAvgBeta), within 0.003 dB of flat up to 0.40 fs and at
// worst -0.39 dB at 0.45 fs, at any fractional shift. The weights are those of the spectrum's averages (spectrum.h):
// a linear mean of up to `count` records (0: until stopped), or an exponential average with time constant `count`
// records, which starts as the mean of the first `count`.
//
// One thread (the engine's processing thread) calls every function; nothing allocates after scope_average_init.
#pragma once

#include <cstdint>

#include "spectrum.h"

constexpr int kAvgHalf = 16;      // taps on either side of the interpolation point
constexpr double kAvgBeta = 7.0;  // the Kaiser window's beta

enum ScopeAverageMode : uint32_t { SAVG_OFF = 0, SAVG_LINEAR = 1, SAVG_EXPONENTIAL = 2 };

struct ScopeAverage {
    uint32_t channels;
    uint64_t max_frames;
    ScopeAverageMode mode;
    uint32_t count;     // linear: records in a complete average (0: until stopped); exponential: the time constant
    uint64_t span;      // frames in a record (the scope's span)
    uint64_t pre;       // frames before the trigger
    double* acc;        // channels * max_frames, channel c at acc + c * span
    uint64_t records;   // records in the average
    uint64_t skipped;   // records not added: a break in their frames, or their frames overwritten
    bool held;          // stopped by the user: records are not added
    uint64_t generation;  // incremented at every setting and clear
};

bool scope_average_init(ScopeAverage* a, uint32_t channels, uint64_t max_frames);
void scope_average_free(ScopeAverage* a);
// New settings (the average starts again). span at most max_frames, pre at most span.
bool scope_average_set(ScopeAverage* a, ScopeAverageMode mode, uint32_t count, uint64_t span, uint64_t pre);
void scope_average_clear(ScopeAverage* a);
inline bool scope_average_on(const ScopeAverage* a) { return a->mode != SAVG_OFF; }
// A linear average of `count` records is complete and takes no more.
inline bool scope_average_complete(const ScopeAverage* a) {
    return a->mode == SAVG_LINEAR && a->count > 0 && a->records >= a->count;
}
// The frames a record needs: first_frame(t) to first_frame(t) + record_frames() - 1, interleaved, for a trigger at
// fractional index t.
uint64_t scope_average_first_frame(const ScopeAverage* a, double trigger_time);
inline uint64_t scope_average_record_frames(const ScopeAverage* a) { return a->span + 2 * kAvgHalf; }
// Add one record: x holds record_frames() interleaved frames from first_frame(trigger_time). Returns false when the
// average takes no record now (held or complete).
bool scope_average_add(ScopeAverage* a, const float* x, double trigger_time);
// The average as interleaved 32-bit frames (span of them) into out.
void scope_average_frames(const ScopeAverage* a, float* out);
// The interpolation's response at frequency f (cycles per frame) for a shift mu in [0, 1): for the checks.
double scope_average_gain(double f, double mu);
