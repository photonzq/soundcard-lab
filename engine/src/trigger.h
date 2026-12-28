// The oscilloscope's trigger and trace selection, on the 64-bit index of a capture stream.
//
// A trigger time is a fractional input index: the crossing is interpolated linearly between the two frames that
// straddle the level, so a trace placed with x0 = (first_index - trigger_time) / fs does not jitter by a frame.
// Without the interpolation every trace would be placed at a whole frame, and a periodic signal whose period is not a
// whole number of frames would jump by up to one frame from trace to trace, which on a short span is a visible
// smear and which, averaged (scope_average.h), lowers a component at f cycles per frame by sin(pi f) / (pi f)
// (framework_plan.md, Eq. 213). The straight line between the two frames is itself an approximation. Write the
// signal near its true crossing t_c as x(t) - level = x' (t - t_c) + x'' (t - t_c)^2 / 2, with x' and x'' its first and
// second derivatives per frame, and let the frames before and after the crossing lie a and b = 1 - a frames from it.
// The chord through x(t_c - a) and x(t_c + b) then crosses the level at t_c - (x'' / (2 x')) a b (first order in
// x''), so its error is at most |x''| / (8 |x'|) frames (at a = b = 1/2). For a sine A sin(w n) (w in rad per frame)
// crossing the level A sin(phi) this bound is w tan(phi) / 8 frames: for 1 kHz at 48 kHz (w = 0.1309) 0 at the zero
// crossing (where only a third-order error of about 3e-4 frames remains), 0.0094 frames at half the amplitude
// (phi = 30 deg) and 0.028 frames at phi = 60 deg (checked numerically against the exact crossing). The error depends
// on where the frames fall, so it is the residual jitter of the placement, far below the frame that the
// interpolation removes. The same chord interpolation is what the open-source oscilloscope library scopehal uses for
// its software edge finding: ngscopeclient/scopehal, tag v0.3 (commit e812615f), scopehal/Filter.h, lines 391-407,
// Filter::InterpolateTime(), which returns (voltage - fa) / (fb - fa) for the samples fa and fb that straddle the
// threshold, used by Filter::FindRisingEdges() in scopehal/Filter.cpp, lines 326-359 (BSD-3-Clause licence).
//
// Trigger types:
//   TRIG_EDGE         a crossing of `level` on `channel`, rising, falling or either. The trigger re-arms only after
//                     the signal has gone back beyond level -+ hysteresis, so noise around the level fires once.
//                     This is the noise rejection of a bench oscilloscope, which widens the trigger's hysteresis
//                     band so that noise is less likely to trigger it, at the cost of needing a slightly larger
//                     signal (Keysight, InfiniiVision 3000 X-Series Oscilloscopes User's Guide, part number
//                     75019-97126, 14th edition, June 2022, Chapter 11, "To enable or disable trigger noise
//                     rejection", p. 179). Here the band lies on one side of the level only: a rising edge is armed by
//                     a frame at or below level - hysteresis and fires at the crossing of `level` itself, so the
//                     hysteresis sets how far the signal must swing back before the next edge counts but does not
//                     move the trigger time. With hysteresis 0 every crossing fires, noise included.
//   TRIG_WINDOW       the signal leaves the band [low, high] (or enters it); arming needs the signal hysteresis
//                     inside the band (or outside it). The trigger time is the interpolated crossing of the boundary
//                     that the signal crossed (high or low).
//   TRIG_PULSE_WIDTH  a pulse above `level` (positive) or below it (negative), measured from its leading to its
//                     trailing crossing, that is shorter than width_min, longer than width_max, inside
//                     [width_min, width_max] or outside it; the trigger time is the trailing crossing. The first
//                     three conditions are the qualifiers "<", ">" and "><" of Keysight's pulse width trigger, which
//                     also fires on the pulse's trailing transition, the high-to-low one of a positive pulse, when
//                     the width qualifies (the same User's Guide, Chapter 10, "Pulse Width Trigger", pp. 147-149,
//                     the trailing-edge rule on p. 149). PULSE_OUTSIDE,
//                     the complement of the range, has no counterpart in that guide. Both widths are measured
//                     between interpolated crossings, so they are fractional frames.
//   TRIG_GENERATOR    no input is examined: the trigger times are the input indices at which the engine's own tone
//                     passes a chosen phase, n_in = n_out + Delta (plan Eq. 14), from the tone's 64-bit phase
//                     (index0, phase0, step) and the measured offset Delta. The trace then stands still on the
//                     stimulus, however noisy the response is. The tone is a phase accumulator (a numerically
//                     controlled oscillator, nco.h) that adds `step` to a 64-bit phase each frame, so it completes
//                     step / 2^64 cycles per frame: the direct digital synthesis relation f_o = M f_c / 2^n
//                     (Analog Devices, Tutorial MT-085, "Fundamentals of Direct Digital Synthesis (DDS)", Rev. 0,
//                     10/08, Figure 2, p. 2), with the tuning word M = step, the clock f_c = one update per frame and
//                     n = 64 bits. Its period is therefore 2^64 / step frames, which trigger.cpp's grid_next uses.
//
// Modes (ScopeState): TRIG_AUTO takes a triggered trace when one comes and an untriggered trace of the newest frames
// when none has come for auto_timeout frames; TRIG_NORMAL takes triggered traces only, so the last one stays;
// TRIG_SINGLE takes one triggered trace and then stops until scope_arm; TRIG_FREE takes the newest frames without a
// trigger. Holdoff: a trigger within holdoff frames of the previous one taken is ignored. The trace spans span
// frames, of which pre_frames lie before the trigger; a trigger with fewer than pre_frames frames before it in the
// stream is not taken. These are the modes of a bench oscilloscope (the same User's Guide, Chapter 11): Auto forces
// triggers and acquisitions when the trigger condition is not found, Normal acquires only when it is found (p. 176);
// an acquisition started with Single stops after its trigger (p. 176); the holdoff is the time the oscilloscope waits
// after a trigger before it re-arms (p. 180); and a trigger can be missed while the pre-trigger buffer is still being
// filled (p. 176), which is the rule on pre_frames here. The guide does not say how long Auto waits before it forces
// a trigger; here that wait is a setting (auto_timeout, frames), counted from the end of the last trace given
// (trigger.cpp, scope_feed).
#pragma once

#include <cstdint>

enum TriggerType : uint32_t { TRIG_EDGE = 0, TRIG_WINDOW = 1, TRIG_PULSE_WIDTH = 2, TRIG_GENERATOR = 3 };
enum TriggerSlope : uint32_t { SLOPE_RISING = 0, SLOPE_FALLING = 1, SLOPE_EITHER = 2 };
enum WindowWhen : uint32_t { WINDOW_EXIT = 0, WINDOW_ENTER = 1 };
enum PulseCondition : uint32_t { PULSE_SHORTER = 0, PULSE_LONGER = 1, PULSE_INSIDE = 2, PULSE_OUTSIDE = 3 };
enum TriggerMode : uint32_t { TRIG_AUTO = 0, TRIG_NORMAL = 1, TRIG_SINGLE = 2, TRIG_FREE = 3 };

struct TriggerConfig {
    TriggerType type;
    uint32_t channel;
    TriggerSlope slope;      // TRIG_EDGE
    double level;            // TRIG_EDGE, TRIG_PULSE_WIDTH; full scale = 1
    double hysteresis;       // >= 0, full scale = 1
    double low, high;        // TRIG_WINDOW
    WindowWhen window_when;  // TRIG_WINDOW
    uint32_t negative;       // TRIG_PULSE_WIDTH: 1 for a pulse below the level
    PulseCondition pulse;    // TRIG_PULSE_WIDTH
    double width_min;        // frames (fractional)
    double width_max;        // frames
    uint64_t ref_index0;     // TRIG_GENERATOR: the tone's phase0 holds at output index ref_index0
    uint64_t ref_phase0;
    uint64_t ref_step;       // phase step per frame (0: no tone)
    double ref_delta;        // Delta in frames, n_in = n_out + Delta
    uint64_t ref_phase;      // the trigger phase (0: the sine's rising zero crossing)
    // TRIG_GENERATOR: the grid above holds from input index switch_index on, where its change (made at output index
    // ref_index0) reaches the input; the frames before it still carry the tone as it was, on the grid below (prev_step
    // 0: the tone did not play, so no trigger before the switch). switch_index 0: the grid above holds throughout
    // (race_audit.md, RACE-8).
    uint64_t prev_index0;
    uint64_t prev_phase0;
    uint64_t prev_step;
    double prev_delta;
    double switch_index;
};

struct TriggerDetector {
    TriggerConfig cfg;
    bool have_prev;
    float prev;
    uint64_t prev_index;
    bool armed_up, armed_down;  // edge and window arming
    bool in_pulse;
    double pulse_start;         // fractional index of the leading crossing
};

void trig_init(TriggerDetector* d, const TriggerConfig* cfg);
// Forget the previous frame: the next frames do not follow on (a gap or a new session).
void trig_break(TriggerDetector* d);
// Scan frames first .. first + n - 1 of one channel, x[i * stride], and store up to max_out trigger times (fractional
// indices, ascending) in out; returns how many were stored. For TRIG_GENERATOR x may be null. When max_out is reached
// the scan stops there, and *scanned (if given) says how many of the n frames it took, so that the caller can go on
// from that frame without losing the triggers after it.
uint32_t trig_scan(TriggerDetector* d, const float* x, uint32_t stride, uint64_t first, uint64_t n, double* out,
                   uint32_t max_out, uint64_t* scanned = nullptr);
// TRIG_GENERATOR: the first trigger time at or after input index t (fractional), or a negative value without a tone;
// before switch_index on the previous grid, from it on the present one.
double trig_generator_next(const TriggerConfig* cfg, double t);

struct ScopeConfig {
    TriggerConfig trigger;
    TriggerMode mode;
    uint64_t span;          // frames in a trace
    uint64_t pre_frames;    // frames before the trigger, at most span
    uint64_t holdoff;       // frames after a trigger taken in which no trigger is taken
    uint64_t auto_timeout;  // TRIG_AUTO: frames without a trigger before an untriggered trace
};

struct ScopeTrace {
    uint64_t first_index;  // index of the trace's first frame
    uint64_t frames;       // span
    double trigger_time;   // fractional index of the trigger; for an untriggered trace the frame after the last
    bool triggered;
    uint64_t number;       // traces taken since the scope was set up
};

// Which triggers become traces depends on every_trace (notes/framework/interfaces.md, Section 24.1). With every_trace
// (the persistence on), a trigger is accepted when it lies outside the holdoff and its trace starts at or after the end
// of the trace of the trigger accepted before it: traces do not overlap, every frame belongs to at most one trace, and
// the persistence (persistence.h) counts each event once; accepted triggers wait in a queue for their post-trigger
// frames, and scope_feed returns them one per call in time order, so a caller that wants every trace calls it again
// until it returns false. Without it (the default, for a scope that shows the newest trace), one trigger waits at a
// time: the triggers that come while it waits are passed over, and the frames after its trace has been taken decide
// the next one, so a trace may start inside the one before it.
// kScopeQueue, the triggers that may wait at once, is a design choice (interfaces.md, Section 24.1: "a queue of
// 1024"). What it bounds: with every_trace the waiting triggers' traces do not overlap and every one of them
// started less than a span (plus the frames that arrived since the caller last took the ready traces) before the
// newest frame scanned, so about 2 + (frames arriving between two calls) / span of them wait at once: a few for long
// spans, and many only for spans of a few frames together with a processing thread that falls behind. A trigger
// accepted while the queue is full is dropped and counted in `dropped`, which the persistence publishes.
constexpr uint32_t kScopeQueue = 1024;

struct ScopeState {
    ScopeConfig cfg;
    TriggerDetector det;
    bool stopped;               // TRIG_SINGLE after accepting its trigger
    bool every_trace;           // queue every non-overlapping trigger (the persistence) rather than one at a time
    double queue[kScopeQueue];  // accepted trigger times waiting for their post-trigger frames, oldest first
    uint32_t q_head, q_count;
    double last_accepted;       // trigger time of the last trigger accepted (holdoff), or -1
    uint64_t accepted_end;      // index after the trace of the last trigger accepted
    uint64_t dropped;           // accepted triggers lost because the queue was full
    uint64_t scanned;           // frames up to this index have been scanned
    uint64_t last_trace_end;
    uint64_t number;
};

void scope_init(ScopeState* s, const ScopeConfig* cfg);
// Arm again: TRIG_SINGLE takes its next trace; any queued trigger is dropped.
void scope_arm(ScopeState* s);
// Every non-overlapping trigger (true, for the persistence) or one trigger at a time (false, as scope_init sets it).
void scope_every_trace(ScopeState* s, bool every);
// Feed new frames of the trigger channel (x[i * stride], frames first .. first + n - 1); `follows` is false when they
// do not follow on from the frames fed before. Then, given that the stream now holds frames up to newest - 1, decide
// whether a trace is ready; if so fill *out and return true. Call often (each block or display update); at most one
// trace is returned per call, the earliest ready one: to take every ready trace, call again with n = 0 until false.
bool scope_feed(ScopeState* s, const float* x, uint32_t stride, uint64_t first, uint64_t n, bool follows,
                uint64_t newest, ScopeTrace* out);
