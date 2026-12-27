#include "feedback.h"

#include <cmath>
#include <cstdlib>
#include <cstring>

#include "lockin.h"
#include "nco.h"

namespace {

const uint64_t kQuarter = uint64_t{1} << 62;  // a quarter cycle of a 64-bit phase
const double kPi = 3.14159265358979323846;
// Computed once at startup (file scope, zero per-sample overhead in the audio loop).
const double kSqrt2 = std::sqrt(2.0);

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

// The one-period mean's history for a sample rate: fs / kFastMeanMinHz frames per demodulator. Called only where no
// capture thread runs (fast_init, fast_restart).
static void mean_history(FastLockin* f, double fs) {
    const uint64_t cap = static_cast<uint64_t>(std::ceil(fs / kFastMeanMinHz));
    if (f->mbuf != nullptr && f->mcap == cap) return;
    std::free(f->mbuf);
    f->mbuf = static_cast<double*>(std::calloc(2 * kFastDemods * static_cast<size_t>(cap), sizeof(double)));
    f->mcap = f->mbuf != nullptr ? cap : 0;
}

uint64_t fast_mean_length(double fs, double fd) {
    // The L-point boxcar has zeros at m fs/L. A window of one demodulation period places the second zero
    // at the mixer's 2 f_d image when fs/f_d is an integer and the image is distinct from DC.
    const double cap = std::ceil(fs / kFastMeanMinHz);
    if (!(fd > 0.0)) return 1;
    const double L = std::floor(fs / fd + 0.5);  // halves upwards, as llround does for positive values
    return static_cast<uint64_t>(L < 1.0 ? 1.0 : L > cap ? cap : L);
}

void fast_figures(double fs, uint32_t poles, double tau, uint64_t L, double* enbw, double* settle) {
    if (poles == 2) lockin_chain_figures(fs, L, 1, tau, 1, 0, enbw, settle);
    else lockin_filter_figures(1, tau, 0.0, enbw, settle);
}

void fast_init(FastLockin* f, double fs, const RefHistory* refs) {
    std::memset(static_cast<void*>(f), 0, sizeof(*f));
    f->fs = fs;
    f->refs = refs;
    f->next = UINT64_MAX;
    for (uint32_t j = 0; j < kFastDemods; ++j) f->pending.cfg[j].harmonic = f->cfg[j].harmonic = 1;
    mean_history(f, fs);
}

const char* fast_problem(const FastLockin* f, uint32_t j, const FastConfig* c) {
    if (j >= kFastDemods) return "no such fast demodulator";
    if (c->poles < 1 || c->poles > 2) return "fast filter poles must be 1, 2";
    if (!(c->tau > 0.0)) return "time constant must be above 0";
    if (c->harmonic < 1) return "harmonic must be 1 or more";
    if (c->ref > FAST_GENERATOR) return "reference kind out of range";
    if (c->tone >= kMaxTones) return "no such tone (tones 1 to 4)";
    if (!std::isfinite(c->phase_offset)) return "phase offset is not a number";
    if (c->ref == FAST_OSCILLATOR && !(c->freq > 0.0 && c->freq * c->harmonic < 0.5 * f->fs))
        return "oscillator Hz not in 0 to fs/2";
    if (c->poles == 2 && c->ref == FAST_OSCILLATOR && c->freq * c->harmonic < kFastMeanMinHz)
        return "one-period mean needs >= 1 Hz";
    if (c->poles == 2 && f->mbuf == nullptr) return "no memory for the mean";
    return nullptr;
}

bool fast_set(FastLockin* f, uint32_t j, const FastConfig* c) {
    if (fast_problem(f, j, c)) return false;
    seq_write(&f->cfg_seq, [&] {
        f->pending.cfg[j] = *c;
        f->pending.cfg[j].on = true;
        f->pending.retune[j] = false;
        f->pending.rephase[j] = false;
    });
    return true;
}

const char* fast_retune(FastLockin* f, uint32_t j, double freq) {
    if (j >= kFastDemods) return "no such fast demodulator";
    FastConfig c = f->pending.cfg[j];  // the command thread is the only writer of the pending settings
    if (!c.on) return "fast demodulator is off";
    if (c.ref != FAST_OSCILLATOR) return "reference is not an oscillator";
    c.freq = freq;
    if (const char* problem = fast_problem(f, j, &c)) return problem;
    seq_write(&f->cfg_seq, [&] {
        f->pending.cfg[j].freq = freq;
        f->pending.retune[j] = true;
    });
    return nullptr;
}

const char* fast_rephase(FastLockin* f, uint32_t j, double phase) {
    if (j >= kFastDemods) return "no such fast demodulator";
    if (!f->pending.cfg[j].on) return "fast demodulator is off";  // the command thread is the pending's only writer
    if (!std::isfinite(phase)) return "phase offset is not a number";
    const double p = std::remainder(phase, 2.0 * kPi);
    seq_write(&f->cfg_seq, [&] {
        f->pending.cfg[j].phase_offset = p;
        f->pending.rephase[j] = true;
    });
    return nullptr;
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
    mean_history(f, fs);
    for (uint32_t j = 0; j < kFastDemods; ++j) f->cfg[j].on = false;  // so that every setting counts as new
    f->cfg_seen = UINT64_MAX;  // odd: never a settled sequence count, so the settings are taken again
    f->next = UINT64_MAX;
}

// A new phase offset taken live (fast_rephase): the section's states and the one-period mean's history and running sum
// turned by the change, as the lock-in bank turns its own (lockin_set_phase), so that the output goes on in the new
// phase without settling again.
static void fast_turn(FastLockin* f, uint32_t j, double phase) {
    const double extra = phase - f->cfg[j].phase_offset;
    const double c = std::cos(extra), s = std::sin(extra);
    auto rotate = [&](double* re, double* im) {
        const double r = *re, i = *im;
        *re = r * c + i * s;
        *im = i * c - r * s;
    };
    for (uint32_t p = 0; p < 2; ++p) rotate(&f->sr[j][p], &f->si[j][p]);
    if (f->mbuf != nullptr) {
        double* b = f->mbuf + 2 * static_cast<size_t>(j) * f->mcap;
        for (uint64_t q = 0; q < f->mcap; ++q) rotate(&b[2 * q], &b[2 * q + 1]);
    }
    rotate(&f->msum_r[j], &f->msum_i[j]);
    f->cfg[j].phase_offset = phase;
    f->offset_phase[j] = kQuarter - phase_of_rad(phase);
    nco_rotator_reset(&f->nco[j]);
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
        // a retune and a new phase are taken live, alone or together, the other settings as they were
        const bool rest_same = n.on && o.on && n.input == o.input && n.ref == o.ref && n.tone == o.tone &&
                               n.harmonic == o.harmonic && n.poles == o.poles && n.tau == o.tau;
        const bool freq_live = n.freq == o.freq || got.retune[j];
        const bool phase_live = n.phase_offset == o.phase_offset || got.rephase[j];
        if (rest_same && freq_live && phase_live) {
            if (n.freq != o.freq) {
                // a retune: the phase accumulator, the section and the mean go on; the step changes from this frame on
                f->cfg[j].freq = n.freq;
                f->osc_step[j] = nco_step(n.freq, f->fs);
                f->frames_since_set[j] = 0;  // not valid until the section has settled at the new frequency
            }
            if (n.phase_offset != o.phase_offset) fast_turn(f, j, n.phase_offset);
            continue;
        }
        f->cfg[j] = n;
        f->osc_phase[j] = 0;
        f->osc_step[j] = nco_step(n.freq, f->fs);
        nco_rotator_reset(&f->nco[j]);
        // theta = h P - (quarter cycle for a sine reference) + phi_0, as the lock-in bank (lockin.cpp)
        f->offset_phase[j] = kQuarter - phase_of_rad(n.phase_offset);
        f->alpha[j] = 1.0 - std::exp(-1.0 / (f->fs * n.tau));
        std::memset(f->sr[j], 0, sizeof(f->sr[j]));
        std::memset(f->si[j], 0, sizeof(f->si[j]));
        // the one-period mean starts empty; its length is taken from the first frame's frequency
        f->mL[j] = 1;
        f->mpos[j] = f->mfill[j] = f->mtick[j] = f->mstep[j] = 0;
        f->msum_r[j] = f->msum_i[j] = 0.0;
        double st = 0.0;
        lockin_filter_figures(1, n.tau, 0.0, nullptr, &st);
        f->sec_settle[j] = st * f->fs;
        f->frames_since_set[j] = 0;
        f->ref_missing[j] = false;
    }
}

// The sum of demodulator j's last min(L, filled) mixed values, from its history (once per L frames, and when L
// changes, so that rounding cannot accumulate in the running sum).
static void mean_sum(FastLockin* f, uint32_t j) {
    const double* b = f->mbuf + 2 * static_cast<size_t>(j) * f->mcap;
    const uint64_t L = f->mL[j], n = f->mfill[j] < L ? f->mfill[j] : L;
    double r = 0.0, i = 0.0;
    // At most one wrap: n <= mcap. Keep the same newest-to-oldest addition order.
    uint64_t s = f->mpos[j];
    for (uint64_t q = 0; q < n; ++q) {
        if (s == 0) s = f->mcap;
        --s;
        r += b[2 * s];
        i += b[2 * s + 1];
    }
    f->msum_r[j] = r;
    f->msum_i[j] = i;
    f->mtick[j] = 0;
}

void fast_feed(FastLockin* f, const Ring* ring, uint64_t end) {
    fast_take_settings(f);
    if (end < f->next || end - f->next > ring->capacity)
        for (auto& r : f->nco) nco_rotator_reset(&r);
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
            uint64_t P = 0, step = 0;  // the reference's phase, and its step per frame here
            bool have = true;
            if (c.ref == FAST_OSCILLATOR) {
                P = f->osc_phase[j];
                step = f->osc_step[j];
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
                    step = P1 - P;
                    if (have) P += static_cast<uint64_t>((nd - static_cast<double>(ni)) * static_cast<double>(step));
                }
            }
            if (!have && !f->ref_missing[j]) nco_rotator_reset(&f->nco[j]);
            f->ref_missing[j] = !have;
            double ur = 0.0, ui = 0.0;
            if (have) {
                const uint64_t theta = P * c.harmonic - f->offset_phase[j];
                double cs, sn;
                nco_cos_sin_rotating(&f->nco[j], theta, &cs, &sn);  // exact whenever the step changes (nco.h)
                ur = kSqrt2 * x * cs;
                ui = -kSqrt2 * x * sn;
            }
            if (c.poles == 2 && f->mbuf != nullptr) {
                // the mean over one period of f_d: L follows the reference's frequency, here and now
                if (have && step != f->mstep[j]) {
                    f->mstep[j] = step;
                    const double fd = static_cast<double>(step) / 18446744073709551616.0 * c.harmonic * f->fs;
                    const uint64_t L = fast_mean_length(f->fs, fd);
                    if (L != f->mL[j]) {
                        f->mL[j] = L;
                        mean_sum(f, j);
                    }
                }
                double* b = f->mbuf + 2 * static_cast<size_t>(j) * f->mcap;
                const uint64_t L = f->mL[j], pos = f->mpos[j];
                double old_r = 0.0, old_i = 0.0;  // the value that leaves the mean (none while it fills)
                if (f->mfill[j] >= L) {
                    const uint64_t q = pos >= L ? pos - L : pos + f->mcap - L;
                    old_r = b[2 * q];
                    old_i = b[2 * q + 1];
                }
                b[2 * pos] = ur;
                b[2 * pos + 1] = ui;
                f->mpos[j] = pos + 1 == f->mcap ? 0 : pos + 1;
                if (f->mfill[j] < f->mcap) ++f->mfill[j];
                f->msum_r[j] += ur - old_r;
                f->msum_i[j] += ui - old_i;
                if (++f->mtick[j] >= L) mean_sum(f, j);
                ur = f->msum_r[j] / static_cast<double>(L);
                ui = f->msum_i[j] / static_cast<double>(L);
            }
            const double a = f->alpha[j];
            const uint32_t sections = c.poles == 2 ? 1 : c.poles;  // poles 2: the mean, then one section
            for (uint32_t p = 0; p < sections; ++p) {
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
        // settled: the section's settling time after the mean has filled (an upper bound of the chain's)
        const double settle = f->sec_settle[j] + (c.poles == 2 ? static_cast<double>(f->mL[j]) : 0.0);
        f->out[j].index = end ? end - 1 : 0;
        f->out[j].x = f->sr[j][0];
        f->out[j].y = f->si[j][0];
        f->out[j].valid = c.on && !f->ref_missing[j] && static_cast<double>(f->frames_since_set[j]) >= settle;
        f->out[j].L = c.poles == 2 ? f->mL[j] : 0;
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
    if (cfg->quantity > CTL_PHASE) return "quantity out of range";
    if (cfg->actuator > ACT_FREQUENCY) return "actuator out of range";
    if (cfg->tone >= kMaxTones) return "no such tone (tones 1 to 4)";
    if (!std::isfinite(cfg->setpoint)) return "setpoint is not a number";
    if (!std::isfinite(cfg->kp) || !std::isfinite(cfg->ki)) return "a gain is not a number";
    if (!(cfg->out_min < cfg->out_max)) return "minimum must be below maximum";
    if (!(cfg->slew >= 0.0)) return "slew limit must be 0 or more";
    if (cfg->actuator == ACT_AMPLITUDE && (cfg->out_min < 0.0 || cfg->out_max > 1.0))
        return "amplitude limits: 0 to 1 FS";
    if (cfg->actuator == ACT_FREQUENCY && !(cfg->out_min > 0.0 && cfg->out_max < 0.5 * c->fs))
        return "frequency limits: 0 to fs/2";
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
        c->input_held = false;
        c->started = true;
    }
    FastOut o;
    if (!fast_latest(c->fast, c->cfg.demod, &o) || !o.valid) {
        c->input_held = true;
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
    if (c->input_held || o.index < c->last_index) {
        // Rebase after a hold or an input counter restart. Keep the actuator and integral at their
        // last values until a second valid measurement supplies a dt.
        c->input_held = false;
        c->last_index = o.index;
        st.flags |= 2;
        st.output = c->u;
        ctl_publish(c, st);
        return;
    }
    if (o.index == c->last_index) {  // no new fast output since the last block
        st.flags |= 2;
        st.output = c->u;
        ctl_publish(c, st);
        return;
    }
    // Integrate in capture-clock seconds between consecutive accepted observations.
    const double dt = c->last_index ? static_cast<double>(o.index - c->last_index) / c->fs : 0.0;
    c->last_index = o.index;
    c->integ += c->cfg.ki * e * dt;
    double target = c->u0 + c->cfg.kp * e + c->integ;
    bool limited = false;
    if (target > c->cfg.out_max || target < c->cfg.out_min) {
        // Back-calculate I from u = u0 + Kp e + I at the amplitude/phase/frequency bounds. Slew limiting
        // and delayed retunes below this step can still make the applied actuator differ from the PI target.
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
