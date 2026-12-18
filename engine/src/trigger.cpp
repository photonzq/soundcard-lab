#include "trigger.h"

#include <cmath>
#include <cstring>

#include "nco.h"

// The fractional index at which the line from (t0, x0) to (t0 + 1, x1) passes `level`.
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
    if (d->cfg.hysteresis < 0.0) d->cfg.hysteresis = 0.0;
}

void trig_break(TriggerDetector* d) {
    d->have_prev = false;
    d->in_pulse = false;
}

// The first trigger time at or after t on one grid: the tone's phase phase0 at output index index0, its step per frame
// (0: no tone, no trigger), Delta, and the trigger phase.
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
            t = tt + 1e-6;
        }
        if (scanned) {  // full: go on after the frame of the last trigger (the next one lies a period later)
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
