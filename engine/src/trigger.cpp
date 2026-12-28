#include "trigger.h"

#include <cmath>
#include <cstring>

#include "nco.h"

// The fractional index at which the line from (t0, x0) to (t0 + 1, x1) passes `level`: the chord interpolation of
// trigger.h (the straight line x(t0 + f) = x0 + (x1 - x0) f set equal to the level gives f = (level - x0) / (x1 - x0)).
// Every caller has already found x0 and x1 on opposite sides of the level (or x1 on it), so f lies in [0, 1] in exact
// arithmetic; the clamp only catches a quotient that rounding pushes a hair outside, which would otherwise place the
// trigger before t0 or after t0 + 1, outside the two frames that straddle it. d == 0 cannot occur when the two frames
// straddle the level; the guard keeps a division by zero from producing a NaN trigger time if it ever did.
static inline double crossing(uint64_t t0, float x0, float x1, double level) {
    double d = static_cast<double>(x1) - x0;
    double f = d != 0.0 ? (level - x0) / d : 0.0;
    if (f < 0.0) f = 0.0;
    if (f > 1.0) f = 1.0;
    return static_cast<double>(t0) + f;
}

void trig_init(TriggerDetector* d, const TriggerConfig* cfg) {
    std::memset(d, 0, sizeof(*d));
    d->cfg = *cfg;
    // A negative hysteresis would arm the edge trigger on the far side of the level (level - h > level), so that a
    // frame already past the level would arm it and the next one fire it without any crossing: it is taken as 0.
    if (d->cfg.hysteresis < 0.0) d->cfg.hysteresis = 0.0;
}

void trig_break(TriggerDetector* d) {
    d->have_prev = false;
    d->in_pulse = false;
}

// The first trigger time at or after t on one grid: the tone's phase phase0 at output index index0, its step per frame
// (0: no tone, no trigger), Delta, and the trigger phase.
//
// The derivation. The phase accumulator (trigger.h, TRIG_GENERATOR) holds phi(n) = phase0 + step (n - index0) modulo
// 2^64 at output index n. It passes the trigger phase `phase` when step (n - index0) = (phase - phase0) mod 2^64 +
// k 2^64 for an integer k, that is at the output indices
//     n_k = index0 + a + k P,   a = ((phase - phase0) mod 2^64) / step,   P = 2^64 / step,
// which are fractional (the phase passes `phase` between two frames). The unsigned 64-bit subtraction phase - phase0
// is exactly the reduction modulo 2^64, so 0 <= a < P: n_0 is the first passage at or after index0. By plan Eq. 14
// the output frame n is at its jack together with the input frame n + Delta, so the trigger times on the input are
// base + k P with base = index0 + a + Delta. The first at or after t takes k = ceil((t - base) / P).
//
// Precision: the uint64 values converted to double keep 53 significant bits, so a and P carry relative errors of
// about 2^-53, an error of order P 2^-53 frames in a, and index0 is exact up to 2^53 frames (about 5900 years at
// 48 kHz: 2^53 / 48000 = 1.9e11 s).
// The last line covers the case in which rounding in (t - base) / P makes base + m P come out a hair below t.
static double grid_next(uint64_t index0, uint64_t phase0, uint64_t step, double delta, uint64_t phase, double t) {
    if (step == 0) return -1.0;
    const double period = kTwoTo64 / static_cast<double>(step);  // frames per cycle
    const double a = static_cast<double>(phase - phase0) / static_cast<double>(step);
    const double base = static_cast<double>(index0) + a + delta;  // one trigger time
    double m = std::ceil((t - base) / period);
    double tt = base + m * period;
    if (tt < t) tt += period;  // rounding
    return tt;
}

double trig_generator_next(const TriggerConfig* c, double t) {
    if (t < c->switch_index) {  // input that still carries the tone as it was before its last change (RACE-8)
        const double tp = grid_next(c->prev_index0, c->prev_phase0, c->prev_step, c->prev_delta, c->ref_phase, t);
        if (tp >= 0.0 && tp < c->switch_index) return tp;
        t = c->switch_index;
    }
    return grid_next(c->ref_index0, c->ref_phase0, c->ref_step, c->ref_delta, c->ref_phase, t);
}

// The arming half of the hysteresis (trigger.h, TRIG_EDGE): a frame at or below level - h arms the rising edge (and
// the start of a positive pulse), a frame at or above level + h arms the falling edge (and a negative pulse). An edge
// fires only while armed and disarms itself, so after one crossing the signal must swing back by h before the next
// crossing in the same direction counts: noise of peak-to-peak amplitude below h around the level fires once. The
// window trigger arms for an exit once a frame lies h inside the band, and for an entry once a frame lies more than
// h outside it. Called for every frame, after the frame has been tested for a trigger.
static void arm(TriggerDetector* d, float v) {
    const TriggerConfig* c = &d->cfg;
    const double h = c->hysteresis;
    switch (c->type) {
    case TRIG_EDGE:
    case TRIG_PULSE_WIDTH:
        if (v <= c->level - h) d->armed_up = true;
        if (v >= c->level + h) d->armed_down = true;
        break;
    case TRIG_WINDOW:
        if (c->window_when == WINDOW_EXIT) {
            if (v >= c->low + h && v <= c->high - h) d->armed_up = true;
        } else if (v < c->low - h || v > c->high + h) {
            d->armed_up = true;
        }
        break;
    default: break;
    }
}

// The pulse width condition (trigger.h, TRIG_PULSE_WIDTH) for a width w in fractional frames: shorter than width_min,
// longer than width_max, within [width_min, width_max] (both ends included) or outside it (both ends excluded, the
// exact complement of PULSE_INSIDE).
static bool pulse_accepted(const TriggerConfig* c, double w) {
    switch (c->pulse) {
    case PULSE_SHORTER: return w < c->width_min;
    case PULSE_LONGER: return w > c->width_max;
    case PULSE_INSIDE: return w >= c->width_min && w <= c->width_max;
    case PULSE_OUTSIDE: return w < c->width_min || w > c->width_max;
    }
    return false;
}

uint32_t trig_scan(TriggerDetector* d, const float* x, uint32_t stride, uint64_t first, uint64_t n, double* out,
                   uint32_t max_out, uint64_t* scanned) {
    const TriggerConfig* c = &d->cfg;
    uint32_t count = 0;
    if (c->type == TRIG_GENERATOR) {
        double t = static_cast<double>(first);
        const double end = static_cast<double>(first + n);
        while (count < max_out) {
            double tt = trig_generator_next(c, t);
            if (tt < 0.0 || tt >= end) break;
            out[count++] = tt;
            // The next search starts after the trigger found, since trig_generator_next returns the first trigger at or
            // after t and would otherwise return tt again. It starts at frame floor(tt) + 1, as the full-buffer path
            // below resumes: that frame lies after tt for any t (floor and the sum are exact for every frame index a
            // double holds, below 2^53), and no trigger lies between tt and it, since a tone below the Nyquist rate has
            // a period above 2 frames. A step of a fixed fraction of a frame, tt + 1e-6 as before, rounds back to tt
            // once t reaches 2^34 frames (4.1 days at 48 kHz: the spacing of doubles there is 2^-18 = 3.8e-6), and the
            // loop then stored the same trigger time again until max_out was reached, each copy counted in the
            // recording trigger's `triggers`.
            t = std::floor(tt) + 1.0;
        }
        // full: go on after the frame of the last trigger (the next one lies a period later). The trigger at tt lies
        // between frames floor(tt) and floor(tt) + 1, so the frames up to floor(tt) are done; the next scan starts at
        // frame floor(tt) + 1 > tt and therefore cannot find tt again, and, the period being above 2 frames (see
        // above), no trigger lies between tt and that frame.
        if (scanned) {
            const uint64_t past = count == max_out ? static_cast<uint64_t>(std::floor(out[count - 1])) + 1 - first : n;
            *scanned = past < n ? past : n;
        }
        return count;
    }
    const double L = c->level;
    uint64_t i = 0;
    for (; i < n && count < max_out; ++i) {
        const float v = x[i * stride];
        const uint64_t idx = first + i;
        // The first frame after trig_init or a break (trig_break) has no frame before it to form a crossing with: it
        // only sets the arming from its own level, so that a signal that is already beyond the level does not count
        // as a crossing at the break.
        if (!d->have_prev) {
            d->armed_up = d->armed_down = false;
            arm(d, v);
            d->have_prev = true;
            d->prev = v;
            d->prev_index = idx;
            continue;
        }
        const float p = d->prev;
        const uint64_t t0 = idx - 1;
        // The tests below use p < L <= v for a rising and p > L >= v for a falling crossing: a frame exactly on the
        // level counts as having reached it, and the frame before must lie strictly on the other side, so that a
        // signal that rests on the level does not fire at every frame. crossing() then returns f = 1 for v == L.
        switch (c->type) {
        case TRIG_EDGE:
            if ((c->slope == SLOPE_RISING || c->slope == SLOPE_EITHER) && d->armed_up && p < L && v >= L) {
                out[count++] = crossing(t0, p, v, L);
                d->armed_up = false;
            }
            if (count < max_out && (c->slope == SLOPE_FALLING || c->slope == SLOPE_EITHER) && d->armed_down && p > L &&
                v <= L) {
                out[count++] = crossing(t0, p, v, L);
                d->armed_down = false;
            }
            break;
        case TRIG_WINDOW: {
            // In the band means low <= x <= high, both boundaries included. An exit is interpolated on the boundary
            // the new frame lies beyond, an entry on the boundary the old frame lay beyond; a signal that jumps
            // across the whole band between two frames is neither an exit nor an entry, since one of the two frames
            // must lie in the band.
            const bool p_in = p >= c->low && p <= c->high, v_in = v >= c->low && v <= c->high;
            if (d->armed_up && c->window_when == WINDOW_EXIT && p_in && !v_in) {
                out[count++] = crossing(t0, p, v, v > c->high ? c->high : c->low);
                d->armed_up = false;
            } else if (d->armed_up && c->window_when == WINDOW_ENTER && !p_in && v_in) {
                out[count++] = crossing(t0, p, v, p > c->high ? c->high : c->low);
                d->armed_up = false;
            }
            break;
        }
        case TRIG_PULSE_WIDTH:
            // A pulse starts at an armed leading crossing (the hysteresis applies to the leading edge only) and ends
            // at the first crossing back through the level, whatever its depth; its width is the difference of the
            // two interpolated crossings. A break (trig_break) abandons a pulse in progress.
            if (!c->negative) {
                if (!d->in_pulse && d->armed_up && p < L && v >= L) {
                    d->in_pulse = true;
                    d->pulse_start = crossing(t0, p, v, L);
                    d->armed_up = false;
                } else if (d->in_pulse && p > L && v <= L) {
                    double t2 = crossing(t0, p, v, L);
                    d->in_pulse = false;
                    if (pulse_accepted(c, t2 - d->pulse_start)) out[count++] = t2;
                }
            } else {
                if (!d->in_pulse && d->armed_down && p > L && v <= L) {
                    d->in_pulse = true;
                    d->pulse_start = crossing(t0, p, v, L);
                    d->armed_down = false;
                } else if (d->in_pulse && p < L && v >= L) {
                    double t2 = crossing(t0, p, v, L);
                    d->in_pulse = false;
                    if (pulse_accepted(c, t2 - d->pulse_start)) out[count++] = t2;
                }
            }
            break;
        default: break;
        }
        arm(d, v);
        d->prev = v;
        d->prev_index = idx;
    }
    if (scanned) *scanned = i;  // the frames taken, all n unless max_out stopped the scan
    return count;
}

void scope_init(ScopeState* s, const ScopeConfig* cfg) {
    std::memset(s, 0, sizeof(*s));
    s->cfg = *cfg;
    if (s->cfg.pre_frames > s->cfg.span) s->cfg.pre_frames = s->cfg.span;
    trig_init(&s->det, &cfg->trigger);
    s->last_accepted = -1.0;
}

void scope_arm(ScopeState* s) {
    s->stopped = false;
    s->q_count = 0;
    s->accepted_end = 0;  // the next trigger may be taken at once (the holdoff still applies)
}

void scope_every_trace(ScopeState* s, bool every) { s->every_trace = every; }

// A trigger time t, in time order: accepted when it lies outside the holdoff and has pre_frames frames before it, and
// then, with every_trace, when its trace starts at or after the end of the previous accepted trace, or without it, when
// no trigger waits; then it waits in the queue.
//
// The trace of a trigger at t starts at s = floor(t) + 1 - pre_frames (interfaces.md, Section 24.1): the trigger lies
// between frames floor(t) and floor(t) + 1, and frame floor(t) + 1, the first frame after the trigger, is frame
// pre_frames of the trace, so exactly pre_frames frames of the trace precede the trigger. s >= 0 needs
// floor(t) + 1 >= pre_frames, which, pre_frames being a whole number, holds exactly when t + 1 >= pre_frames: the test
// below refuses the other triggers before the unsigned subtraction could wrap around. The holdoff is counted from the
// time of the trigger accepted before, as a bench oscilloscope counts it from its last trigger (trigger.h).
static void accept(ScopeState* s, double t) {
    const ScopeConfig* c = &s->cfg;
    if (s->stopped) return;
    if (!s->every_trace && s->q_count > 0) return;  // one trigger waits at a time
    if (s->last_accepted >= 0.0 && t < s->last_accepted + static_cast<double>(c->holdoff)) return;
    if (t + 1.0 < static_cast<double>(c->pre_frames)) return;  // not enough frames before it
    const uint64_t start = static_cast<uint64_t>(std::floor(t)) + 1 - c->pre_frames;
    if (s->every_trace && start < s->accepted_end) return;  // its trace would overlap the one before it
    if (s->q_count == kScopeQueue) {
        ++s->dropped;
        return;
    }
    s->queue[(s->q_head + s->q_count) % kScopeQueue] = t;
    ++s->q_count;
    s->last_accepted = t;
    s->accepted_end = start + c->span;
    if (c->mode == TRIG_SINGLE) s->stopped = true;
}

// An untriggered trace (auto mode's timeout, or free running): the newest span frames, with a nominal trigger time
// pre_frames into it, so that the page places it as it would place a triggered trace.
static void untriggered(ScopeState* s, uint64_t newest, ScopeTrace* out) {
    const uint64_t span = s->cfg.span;
    out->first_index = newest - span;
    out->frames = span;
    out->trigger_time = static_cast<double>(newest - span + s->cfg.pre_frames);
    out->triggered = false;
    out->number = ++s->number;
    s->last_trace_end = newest;
}

bool scope_feed(ScopeState* s, const float* x, uint32_t stride, uint64_t first, uint64_t n, bool follows,
                uint64_t newest, ScopeTrace* out) {
    const ScopeConfig* c = &s->cfg;
    if (!follows) trig_break(&s->det);
    if (n > 0 && c->mode != TRIG_FREE) {
        // Every trigger in the frames, in order, 64 at a time: a scan that fills its output stops there and says how
        // far it got, and the next scan goes on from that frame, so that no trigger is lost however many there are.
        // The 64 is a design choice (interfaces.md, Section 24.1): it is the size of a buffer on
        // the stack and sets only how many scans a piece with many triggers takes, not which triggers are found.
        // `took == 0` cannot follow a full scan (a full scan stops after its last trigger's frame); the break keeps
        // a scan that made no progress from looping for ever.
        double times[64];
        uint64_t done = 0;
        while (done < n) {
            uint64_t took = 0;
            const uint32_t k = trig_scan(&s->det, x ? x + done * stride : nullptr, stride, first + done, n - done,
                                         times, 64, &took);
            for (uint32_t i = 0; i < k; ++i) accept(s, times[i]);
            if (took == 0) break;
            done += took;
        }
    }
    if (first + n > s->scanned) s->scanned = first + n;
    if (s->q_count > 0) {  // the oldest accepted trigger, once its post-trigger frames have arrived
        const double t = s->queue[s->q_head];
        const uint64_t start = static_cast<uint64_t>(std::floor(t)) + 1 - c->pre_frames;  // fl + 1 >= pre_frames
        if (newest >= start + c->span) {
            out->first_index = start;
            out->frames = c->span;
            out->trigger_time = t;
            out->triggered = true;
            out->number = ++s->number;
            s->q_head = (s->q_head + 1) % kScopeQueue;
            --s->q_count;
            s->last_trace_end = start + c->span;
            return true;
        }
        return false;
    }
    // No trigger waits: an untriggered trace, once the stream holds a whole span. Free running gives one at every
    // call that brings new frames (its traces may overlap); auto mode gives one when auto_timeout frames have passed
    // since the end of the last trace given, triggered or not.
    if (newest < c->span) return false;
    if (c->mode == TRIG_FREE && newest > s->last_trace_end) {
        untriggered(s, newest, out);
        return true;
    }
    if (c->mode == TRIG_AUTO && newest - s->last_trace_end >= c->auto_timeout) {
        untriggered(s, newest, out);
        return true;
    }
    return false;
}
