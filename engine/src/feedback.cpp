#include "feedback.h"

#include <cmath>
#include <cstring>

#include "lockin.h"
#include "nco.h"

namespace {

const uint64_t kQuarter = uint64_t{1} << 62;  // a quarter cycle of a 64-bit phase
const double kPi = 3.14159265358979323846;
const double kSqrt2 = 1.41421356237309504880;

uint64_t phase_of_rad(double rad) {
    double turns = rad / (2.0 * kPi);
    turns -= std::floor(turns);
    return static_cast<uint64_t>(turns * 18446744073709551616.0);
}

// Settings handed over by a sequence counter: odd while the command thread writes them.
template <typename F>
void seq_write(std::atomic<uint64_t>* seq, F write) {
    const uint64_t s = seq->load(std::memory_order_relaxed);
    seq->store(s + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    write();
    seq->store(s + 2, std::memory_order_release);
}

template <typename T>
bool seq_read(const std::atomic<uint64_t>* seq, const T* from, T* to, uint64_t* seen) {
    for (int tries = 0; tries < 4; ++tries) {
        const uint64_t s1 = seq->load(std::memory_order_acquire);
        if (s1 & 1) continue;
        if (seen != nullptr && s1 == *seen) return false;
        std::memcpy(static_cast<void*>(to), static_cast<const void*>(from), sizeof(T));
        std::atomic_thread_fence(std::memory_order_acquire);
        if (seq->load(std::memory_order_relaxed) == s1) {
            if (seen != nullptr) *seen = s1;
            return true;
        }
    }
    return false;
}

}  // namespace

// ---- the history of a tone's reference ---------------------------------------------------------------------------

bool ref_phase_at(const RefHistory* h, uint64_t n, uint64_t* phase) {
    const uint64_t cnt = h->count.load(std::memory_order_acquire);
    const uint64_t avail = cnt < kRefHistory ? cnt : kRefHistory - 1;  // the oldest slot may be in rewrite
    for (uint64_t k = 0; k < avail; ++k) {
        const RefPoint p = h->p[(cnt - 1 - k) % kRefHistory];
        if (p.index0 <= n) {
            *phase = p.phase0 + p.step * (n - p.index0);
            return true;
        }
    }
    return false;
}

// ---- fast demodulators ---------------------------------------------------------------------------------------------

void fast_init(FastLockin* f, double fs, const RefHistory* refs) {
    std::memset(static_cast<void*>(f), 0, sizeof(*f));
    f->fs = fs;
    f->refs = refs;
    f->next = UINT64_MAX;
    for (uint32_t j = 0; j < kFastDemods; ++j) f->pending.cfg[j].harmonic = f->cfg[j].harmonic = 1;
}

const char* fast_problem(const FastLockin* f, uint32_t j, const FastConfig* c) {
    if (j >= kFastDemods) return "no such fast demodulator";
    if (c->poles < 1 || c->poles > 2) return "the fast filter must have 1 or 2 poles";
    if (!(c->tau > 0.0)) return "the time constant must be above 0";
    if (c->harmonic < 1) return "the harmonic must be 1 or more";
    if (c->ref > FAST_GENERATOR) return "the reference kind is out of range";
    if (c->tone >= kMaxTones) return "no such tone (tones 1 to 4)";
    if (!std::isfinite(c->phase_offset)) return "the phase offset is not a number";
    if (c->ref == FAST_OSCILLATOR && !(c->freq > 0.0 && c->freq * c->harmonic < 0.5 * f->fs))
        return "the oscillator frequency times the harmonic must lie above 0 and below half the sample rate";
    return nullptr;
}

bool fast_set(FastLockin* f, uint32_t j, const FastConfig* c) {
    if (fast_problem(f, j, c)) return false;
    seq_write(&f->cfg_seq, [&] {
        f->pending.cfg[j] = *c;
        f->pending.cfg[j].on = true;
    });
    return true;
}

void fast_off(FastLockin* f, uint32_t j) {
    if (j >= kFastDemods) return;
    seq_write(&f->cfg_seq, [&] { f->pending.cfg[j].on = false; });
}

void fast_set_delta(FastLockin* f, double delta) {
    seq_write(&f->cfg_seq, [&] { f->pending.delta = delta; });
}

void fast_restart(FastLockin* f, double fs) {
    f->fs = fs;
    for (uint32_t j = 0; j < kFastDemods; ++j) f->cfg[j].on = false;  // so that every setting counts as new
    f->cfg_seen = UINT64_MAX;  // odd: never a settled sequence count, so the settings are taken again
    f->next = UINT64_MAX;
}

static void fast_take_settings(FastLockin* f) {
    FastPending got;
    if (!seq_read(&f->cfg_seq, &f->pending, &got, &f->cfg_seen)) return;
    f->delta = got.delta;
    for (uint32_t j = 0; j < kFastDemods; ++j) {
        const FastConfig& n = got.cfg[j];
        const FastConfig& o = f->cfg[j];
        const bool changed = n.on != o.on || n.input != o.input || n.ref != o.ref || n.tone != o.tone ||
                             n.freq != o.freq || n.harmonic != o.harmonic || n.phase_offset != o.phase_offset ||
                             n.poles != o.poles || n.tau != o.tau;
        if (!changed) continue;
        f->cfg[j] = n;
        f->osc_phase[j] = 0;
        f->osc_step[j] = nco_step(n.freq, f->fs);
        // theta = h P - (quarter cycle for a sine reference) + phi_0, as the lock-in bank (lockin.cpp)
        f->offset_phase[j] = kQuarter - phase_of_rad(n.phase_offset);
        f->alpha[j] = 1.0 - std::exp(-1.0 / (f->fs * n.tau));
        std::memset(f->sr[j], 0, sizeof(f->sr[j]));
        std::memset(f->si[j], 0, sizeof(f->si[j]));
        f->frames_since_set[j] = 0;
        f->ref_missing[j] = false;
    }
}

void fast_feed(FastLockin* f, const Ring* ring, uint64_t end) {
    fast_take_settings(f);
    if (f->next == UINT64_MAX || end < f->next) {  // first call, or the ring started again
        f->next = end;
        return;
    }
    if (end - f->next > ring->capacity) f->next = end - ring->capacity;  // a long gap: the oldest frames are gone
    for (uint64_t idx = f->next; idx < end; ++idx) {
        const float* fr = ring_frame(ring, idx);
        for (uint32_t j = 0; j < kFastDemods; ++j) {
            const FastConfig& c = f->cfg[j];
            if (!c.on) continue;
            const double x = c.input < ring->channels ? fr[c.input] : 0.0;
            uint64_t P = 0;
            bool have = true;
            if (c.ref == FAST_OSCILLATOR) {
                P = f->osc_phase[j];
                f->osc_phase[j] += f->osc_step[j];
            } else {
                // the tone's phase at the output index n_in - Delta, between the two frames around it
                const double nd = static_cast<double>(idx) - f->delta;
                if (nd < 0.0 || f->refs == nullptr) {
                    have = false;
                } else {
                    const uint64_t ni = static_cast<uint64_t>(std::floor(nd));
                    uint64_t P1 = 0;
                    have = ref_phase_at(&f->refs[c.tone], ni, &P) && ref_phase_at(&f->refs[c.tone], ni + 1, &P1);
                    if (have) P += static_cast<uint64_t>((nd - static_cast<double>(ni)) * static_cast<double>(P1 - P));
                }
            }
            f->ref_missing[j] = !have;
            double ur = 0.0, ui = 0.0;
            if (have) {
                const uint64_t theta = P * c.harmonic - f->offset_phase[j];
                double cs, sn;
                nco_cos_sin_exact(theta, &cs, &sn);
                ur = kSqrt2 * x * cs;
                ui = -kSqrt2 * x * sn;
            }
            const double a = f->alpha[j];
            for (uint32_t p = 0; p < c.poles; ++p) {
                f->sr[j][p] += a * (ur - f->sr[j][p]);
                f->si[j][p] += a * (ui - f->si[j][p]);
                ur = f->sr[j][p];
                ui = f->si[j][p];
            }
            ++f->frames_since_set[j];
        }
    }
    f->next = end;
    // publish the newest outputs
    const uint64_t s = f->out_seq.load(std::memory_order_relaxed);
    f->out_seq.store(s + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    for (uint32_t j = 0; j < kFastDemods; ++j) {
        const FastConfig& c = f->cfg[j];
        double settle = 0.0;
        lockin_filter_figures(c.poles ? c.poles : 1, c.tau > 0 ? c.tau : 1.0, 0.0, nullptr, &settle);
        const uint32_t last = c.poles ? c.poles - 1 : 0;
        f->out[j].index = end ? end - 1 : 0;
        f->out[j].x = f->sr[j][last];
        f->out[j].y = f->si[j][last];
        f->out[j].valid = c.on && !f->ref_missing[j] && static_cast<double>(f->frames_since_set[j]) >= settle * f->fs;
    }
    f->out_seq.store(s + 2, std::memory_order_release);
}

bool fast_latest(const FastLockin* f, uint32_t j, FastOut* out) {
    if (j >= kFastDemods) return false;
    for (int tries = 0; tries < 8; ++tries) {
        const uint64_t s1 = f->out_seq.load(std::memory_order_acquire);
        if (s1 & 1) continue;
        *out = f->out[j];
        std::atomic_thread_fence(std::memory_order_acquire);
        if (f->out_seq.load(std::memory_order_relaxed) == s1) return true;
    }
    return false;
}

// ---- the controller -------------------------------------------------------------------------------------------------

void ctl_init(Controller* c, double fs, const FastLockin* fast, GenCommandQueue* queue) {
    std::memset(static_cast<void*>(c), 0, sizeof(*c));
    c->fs = fs;
    c->fast = fast;
    c->queue = queue;
}

const char* ctl_problem(const Controller* c, const CtlConfig* cfg) {
    if (cfg->demod >= kFastDemods) return "no such fast demodulator";
    if (cfg->quantity > CTL_PHASE) return "the quantity held is out of range";
    if (cfg->actuator > ACT_FREQUENCY) return "the actuator is out of range";
    if (cfg->tone >= kMaxTones) return "no such tone (tones 1 to 4)";
    if (!std::isfinite(cfg->setpoint)) return "the setpoint is not a number";
    if (!std::isfinite(cfg->kp) || !std::isfinite(cfg->ki)) return "a gain is not a number";
    if (!(cfg->out_min < cfg->out_max)) return "the minimum must lie below the maximum";
    if (!(cfg->slew >= 0.0)) return "the slew limit must be 0 or more";
    if (cfg->actuator == ACT_AMPLITUDE && (cfg->out_min < 0.0 || cfg->out_max > 1.0))
        return "the amplitude limits must lie within 0 to 1 FS peak";
    if (cfg->actuator == ACT_FREQUENCY && !(cfg->out_min > 0.0 && cfg->out_max < 0.5 * c->fs))
        return "the frequency limits must lie above 0 Hz and below half the sample rate";
    return nullptr;
}

bool ctl_set(Controller* c, const CtlConfig* cfg) {
    if (ctl_problem(c, cfg)) return false;
    seq_write(&c->cfg_seq, [&] {
        c->pending = *cfg;
        c->pending.on = true;
    });
    return true;
}

void ctl_off(Controller* c) {
    seq_write(&c->cfg_seq, [&] { c->pending.on = false; });
}

static void ctl_publish(Controller* c, const CtlState& st) {
    const uint64_t s = c->state_seq.load(std::memory_order_relaxed);
    c->state_seq.store(s + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    c->state = st;
    c->state_cfg = c->cfg;
    c->state_seq.store(s + 2, std::memory_order_release);
}

void ctl_render(Controller* c, Generator* g, uint64_t n0, uint32_t frames) {
    (void)frames;
    GenCommandQueue* q = c->queue;
    // 1. every tone's reference point, so that a fast demodulator finds the phase at n_in - Delta
    for (uint32_t t = 0; t < kMaxTones; ++t) {
        const int s = q ? q->source[t] : -1;
        if (s < 0) {
            c->has_ref[t] = false;
            continue;
        }
        const ToneState* ts = &g->src[s].tone;
        const RefPoint p = {ts->index0, ts->phase0, ts->step};
        const RefPoint& l = c->last_ref[t];
        if (c->has_ref[t] && p.index0 == l.index0 && p.phase0 == l.phase0 && p.step == l.step) continue;
        RefHistory* h = &c->refs[t];
        const uint64_t cnt = h->count.load(std::memory_order_relaxed);
        h->p[cnt % kRefHistory] = p;
        h->count.store(cnt + 1, std::memory_order_release);
        c->last_ref[t] = p;
        c->has_ref[t] = true;
    }
    // 2. new settings
    CtlConfig got;
    if (seq_read(&c->cfg_seq, &c->pending, &got, &c->cfg_seen)) {
        const bool restart = got.on && (!c->cfg.on || got.tone != c->cfg.tone || got.actuator != c->cfg.actuator);
        c->cfg = got;
        if (restart) c->started = false;
    }
    CtlState st = {};
    st.index = c->last_index;
    st.output = c->u;
    if (!c->cfg.on) {
        ctl_publish(c, st);
        return;
    }
    st.flags = 1;
    const uint32_t t = c->cfg.tone;
    const int s = q ? q->source[t] : -1;
    if (s < 0) {
        st.flags |= 16;
        c->started = false;
        ctl_publish(c, st);
        return;
    }
    Source* src = &g->src[s];
    if (!c->started) {  // the actuator starts from the tone's present value
        const double now = c->cfg.actuator == ACT_AMPLITUDE ? src->amplitude
                         : c->cfg.actuator == ACT_FREQUENCY ? q->freq[t] : 0.0;
        if (now < c->cfg.out_min || now > c->cfg.out_max) {
            // clamping would step the output at once: do not act, and say why; checked again at every block, so new
            // limits that hold the present value start the controller
            st.flags |= 32;
            st.output = now;
            ctl_publish(c, st);
            return;
        }
        c->u0 = now;
        c->u = c->u0;
        c->integ = 0.0;
        c->phase_applied = 0.0;
        c->last_index = 0;
        c->started = true;
    }
    FastOut o;
    if (!fast_latest(c->fast, c->cfg.demod, &o) || !o.valid) {
        st.flags |= 4;
        st.output = c->u;
        ctl_publish(c, st);
        return;
    }
    double m = 0.0;
    switch (c->cfg.quantity) {
        case CTL_X: m = o.x; break;
        case CTL_Y: m = o.y; break;
        case CTL_R: m = std::hypot(o.x, o.y); break;
        default: m = std::atan2(o.y, o.x); break;
    }
    double e = c->cfg.setpoint - m;
    if (c->cfg.quantity == CTL_PHASE) e = std::remainder(e, 2.0 * kPi);
    st.measured = m;
    st.error = e;
    st.index = o.index;
    if (o.index == c->last_index) {  // no new fast output since the last block
        st.flags |= 2;
        st.output = c->u;
        ctl_publish(c, st);
        return;
    }
    const double dt = c->last_index ? static_cast<double>(o.index - c->last_index) / c->fs : 0.0;
    c->last_index = o.index;
    c->integ += c->cfg.ki * e * dt;
    double target = c->u0 + c->cfg.kp * e + c->integ;
    bool limited = false;
    if (target > c->cfg.out_max || target < c->cfg.out_min) {  // at a limit: hold the integral where it reaches it
        const double lim = target > c->cfg.out_max ? c->cfg.out_max : c->cfg.out_min;
        c->integ = lim - c->u0 - c->cfg.kp * e;
        target = lim;
        limited = true;
    }
    if (c->cfg.slew > 0.0 && dt > 0.0) {
        const double step = c->cfg.slew * dt;
        if (target > c->u + step) { target = c->u + step; limited = true; }
        if (target < c->u - step) { target = c->u - step; limited = true; }
    }
    switch (c->cfg.actuator) {
        case ACT_AMPLITUDE:
            src->amplitude = target;
            q->amplitude[t] = target;
            break;
        case ACT_FREQUENCY:
            if (!src->tone.pending && gen_retune(g, s, target, 0.0, n0)) q->freq[t] = target;
            else target = c->u;  // a change is already pending: try again at the next block
            break;
        default: {
            const double jump = target - c->phase_applied;
            if (jump != 0.0) {
                if (!src->tone.pending && gen_retune(g, s, q->freq[t], jump, n0)) c->phase_applied = target;
                else target = c->u;
            }
            break;
        }
    }
    c->u = target;
    st.output = target;
    st.flags |= 2 | (limited ? 8u : 0u);
    ctl_publish(c, st);
}

bool ctl_latest(const Controller* c, CtlState* s, CtlConfig* cfg) {
    for (int tries = 0; tries < 8; ++tries) {
        const uint64_t s1 = c->state_seq.load(std::memory_order_acquire);
        if (s1 & 1) continue;
        *s = c->state;
        if (cfg != nullptr) *cfg = c->state_cfg;
        std::atomic_thread_fence(std::memory_order_acquire);
        if (c->state_seq.load(std::memory_order_relaxed) == s1) return true;
    }
    return false;
}
