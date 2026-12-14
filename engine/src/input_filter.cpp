#include "input_filter.h"

#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <thread>

#include "vector_kernels.h"

bool filter_init(InputFilter* f, StreamViews* out, uint32_t channels, double fs, uint64_t largest_write,
                 EventRing* events, uint32_t stream_id) {
    std::memset(static_cast<void*>(f), 0, sizeof(*f));
    if (channels == 0 || channels > kFilterMaxChannels || out == nullptr || out->ring.channels != channels) return false;
    f->out = out;
    f->channels = channels;
    f->fs = fs;
    f->largest_write = largest_write > 0 ? largest_write : 1;
    f->events = events;
    f->stream_id = stream_id;
    f->ch = static_cast<FilterChannelState*>(std::calloc(channels, sizeof(FilterChannelState)));
    f->pending = static_cast<FilterConfig*>(std::calloc(1, sizeof(FilterConfig)));
    f->settle_at = UINT64_MAX;
    f->start_index.store(UINT64_MAX, std::memory_order_relaxed);
    f->settled_index.store(UINT64_MAX, std::memory_order_relaxed);
    if (f->ch == nullptr || f->pending == nullptr) {
        filter_free(f);
        return false;
    }
    return true;
}

void filter_free(InputFilter* f) {
    std::free(f->ch);
    std::free(f->pending);
    f->ch = nullptr;
    f->pending = nullptr;
}

uint32_t filter_gaussian_taps(double sigma, double* taps) {
    if (!(sigma > 0.0) || !std::isfinite(sigma)) return 0;
    const int L = static_cast<int>(std::ceil(4.0 * sigma));
    const uint32_t n = static_cast<uint32_t>(2 * L + 1);
    if (n > kFilterMaxTaps) return 0;
    double sum = 0.0;
    for (int k = -L; k <= L; ++k) {
        const double v = std::exp(-0.5 * (static_cast<double>(k) / sigma) * (static_cast<double>(k) / sigma));
        taps[k + L] = v;
        sum += v;
    }
    for (uint32_t i = 0; i < n; ++i) taps[i] /= sum;
    return n;
}

double filter_section_pole(const double c[5]) {
    for (int i = 0; i < 5; ++i)
        if (!std::isfinite(c[i])) return 2.0;
    const double a1 = c[3], a2 = c[4];
    if (a2 == 0.0) return std::fabs(a1);  // first order: the pole is -a1 (and one at 0)
    const double disc = a1 * a1 - 4.0 * a2;
    if (disc < 0.0) return std::sqrt(a2);  // a complex pair of modulus sqrt(a2)
    const double q = -0.5 * (a1 + (a1 >= 0.0 ? 1.0 : -1.0) * std::sqrt(disc));
    const double r1 = std::fabs(q);
    const double r2 = q != 0.0 ? std::fabs(a2 / q) : 0.0;
    return r1 > r2 ? r1 : r2;
}

const char* filter_check(const FilterChannelConfig* c, double* max_pole) {
    double pm = 0.0;
    if (c->n_sections > kFilterMaxSections) return "more sections than the engine holds";
    if (c->n_parallel > c->n_sections) return "more parallel sections than sections";
    if (c->n_taps > kFilterMaxTaps) return "more FIR taps than the engine holds";
    for (uint32_t k = 0; k < c->n_sections; ++k) {
        const double p = filter_section_pole(c->sos[k]);
        if (!(p < 1.0)) return "a section is not finite or not stable";
        if (p > pm) pm = p;
    }
    // any finite taps (plan Section 64): the Gaussian's sum of 1 is not asked of others, a high-pass's sums to 0
    for (uint32_t i = 0; i < c->n_taps; ++i)
        if (!std::isfinite(c->taps[i])) return "an FIR tap is not finite";
    if (max_pole) *max_pole = pm;
    return nullptr;
}

uint64_t filter_settle_frames(const FilterChannelConfig* c) {
    double pm = 0.0;
    for (uint32_t k = 0; k < c->n_sections; ++k) {
        const double p = filter_section_pole(c->sos[k]);
        if (p > pm) pm = p;
    }
    double frames = 0.0;
    if (pm > 0.0 && pm < 1.0) frames = (kFilterSettleDb / 20.0) * std::log(10.0) / -std::log(pm);
    frames += c->n_taps;
    return static_cast<uint64_t>(std::ceil(frames));
}

void filter_response(const FilterChannelConfig* c, double f_hz, double fs, double* re, double* im) {
    const double w = 2.0 * 3.14159265358979323846 * f_hz / fs;
    const double c1 = std::cos(w), s1 = -std::sin(w), c2 = std::cos(2 * w), s2 = -std::sin(2 * w);  // z^-1, z^-2
    auto section = [&](const double* q, double* tr, double* ti) {
        const double nr = q[0] + q[1] * c1 + q[2] * c2, ni = q[1] * s1 + q[2] * s2;
        const double dr = 1.0 + q[3] * c1 + q[4] * c2, di = q[3] * s1 + q[4] * s2;
        const double dd = dr * dr + di * di;
        *tr = (nr * dr + ni * di) / dd;
        *ti = (ni * dr - nr * di) / dd;
    };
    double hr = 1.0, hi = 0.0;
    const uint32_t nc = c->n_sections - c->n_parallel;
    for (uint32_t k = 0; k < nc; ++k) {
        double tr, ti;
        section(c->sos[k], &tr, &ti);
        const double r = hr * tr - hi * ti, i = hr * ti + hi * tr;
        hr = r;
        hi = i;
    }
    if (c->n_parallel > 0) {
        double pr = 0.0, pi = 0.0;
        for (uint32_t k = nc; k < c->n_sections; ++k) {
            double tr, ti;
            section(c->sos[k], &tr, &ti);
            pr += tr;
            pi += ti;
        }
        const double r = hr * pr - hi * pi, i = hr * pi + hi * pr;
        hr = r;
        hi = i;
    }
    if (c->n_taps > 0) {
        double fr = 0.0, fi = 0.0;
        for (uint32_t k = 0; k < c->n_taps; ++k) {
            fr += c->taps[k] * std::cos(w * k);
            fi -= c->taps[k] * std::sin(w * k);
        }
        const double r = hr * fr - hi * fi, i = hr * fi + hi * fr;
        hr = r;
        hi = i;
    }
    *re = hr;
    *im = hi;
}

bool filter_submit(InputFilter* f, const FilterConfig* cfg, int wait_ms) {
    for (int waited = 0; f->pending_ready.load(std::memory_order_acquire) != 0; ++waited) {
        if (waited >= wait_ms) return false;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    std::memcpy(f->pending, cfg, sizeof(FilterConfig));
    f->pending_ready.store(1, std::memory_order_release);
    return true;
}

// ---- capture thread --------------------------------------------------------------------------------------------

static void take_pending(InputFilter* f) {
    if (f->pending_ready.load(std::memory_order_acquire) == 0) return;
    const FilterConfig* p = f->pending;
    for (uint32_t c = 0; c < f->channels; ++c) {
        if (!(p->mask >> c & 1u)) continue;
        FilterChannelState* s = &f->ch[c];
        const FilterChannelConfig* q = &p->ch[c];
        s->n_sections = q->n_sections;
        s->n_parallel = q->n_parallel;
        s->n_taps = q->n_taps;
        std::memcpy(s->sos, q->sos, sizeof(s->sos));
        std::memcpy(s->taps, q->taps, sizeof(s->taps));
        s->active = s->n_sections > 0 || s->n_taps > 0;
        s->needs_init = true;
        s->wpos = 0;
    }
    f->change_pending = true;
    f->change_generation = p->generation;
    f->change_settle = p->settle_frames;
    f->pending_ready.store(0, std::memory_order_release);
}

// The steady state of a channel's filter for a constant input x: each section's output is its dc gain times its
// input, and its states follow from Eq. (53); the FIR's history holds x.
static double steady_section(const double* q, double* st, double x) {
    const double den = 1.0 + q[3] + q[4];
    const double y = den != 0.0 ? x * (q[0] + q[1] + q[2]) / den : 0.0;
    st[0] = y - q[0] * x;
    st[1] = q[2] * x - q[4] * y;
    return y;
}

static void init_steady(FilterChannelState* s, double x) {
    const uint32_t nc = s->n_sections - s->n_parallel;
    for (uint32_t k = 0; k < nc; ++k) x = steady_section(s->sos[k], s->s[k], x);
    if (s->n_parallel > 0) {  // every parallel section takes the cascade's output; their outputs add
        double sum = 0.0;
        for (uint32_t k = nc; k < s->n_sections; ++k) sum += steady_section(s->sos[k], s->s[k], x);
        x = sum;
    }
    const uint32_t keep = s->n_taps > 0 ? s->n_taps - 1 : 0;
    for (uint32_t i = 0; i < keep; ++i) s->lin[i] = x;
    s->wpos = keep;
    s->needs_init = false;
}

static inline double run_section(const double* q, double* st, double x) {  // transposed direct form II, Eq. (53)
    const double y = q[0] * x + st[0];
    st[0] = q[1] * x - q[3] * y + st[1];
    st[1] = q[2] * x - q[4] * y;
    return y;
}

static inline double run_sections(FilterChannelState* s, double x) {
    const uint32_t nc = s->n_sections - s->n_parallel;
    for (uint32_t k = 0; k < nc; ++k) x = run_section(s->sos[k], s->s[k], x);
    if (s->n_parallel > 0) {
        double sum = 0.0;
        for (uint32_t k = nc; k < s->n_sections; ++k) sum += run_section(s->sos[k], s->s[k], x);
        x = sum;
    }
    return x;
}

// One channel over m <= kFilterBlock frames: the sections frame by frame, then the FIR over the piece at once with the
// processor's vector instructions (plan Section 72). Every output adds its terms in tap order, so how the frames are
// cut into pieces does not change them.
static void run_channel_block(FilterChannelState* s, const double* x, double* y, uint32_t m) {
    const uint32_t n = s->n_taps;
    if (n == 0) {
        for (uint32_t i = 0; i < m; ++i) y[i] = run_sections(s, x[i]);
        return;
    }
    const uint32_t keep = n - 1;
    if (s->wpos + m > keep + kFilterHistoryRoom) {  // the newest n - 1 inputs to the buffer's start
        std::memmove(s->lin, s->lin + (s->wpos - keep), static_cast<size_t>(keep) * sizeof(double));
        s->wpos = keep;
    }
    double* in = s->lin + s->wpos;
    for (uint32_t i = 0; i < m; ++i) in[i] = run_sections(s, x[i]);
    vk_fir_block(s->taps, n, in, y, m);
    s->wpos += m;
}

static void write_range(InputFilter* f, const Ring* raw, uint64_t first, uint64_t n, bool zeros) {
    Ring* out = &f->out->ring;
    const uint32_t C = f->channels;
    uint64_t idx = first;
    const uint64_t end = first + n;
    double x[kFilterBlock], y[kFilterBlock];
    while (idx < end) {
        uint64_t piece = end - idx;
        if (piece > f->largest_write) piece = f->largest_write;
        const uint64_t stop = idx + piece;
        if (zeros) {
            for (uint64_t t = idx; t < stop; ++t) std::memset(ring_frame(out, t), 0, C * sizeof(sample_t));
        } else {
            for (uint64_t t0 = idx; t0 < stop; t0 += kFilterBlock) {
                const uint32_t m = static_cast<uint32_t>(stop - t0 < kFilterBlock ? stop - t0 : kFilterBlock);
                for (uint32_t c = 0; c < C; ++c) {
                    FilterChannelState* s = &f->ch[c];
                    if (!s->active) {
                        for (uint32_t i = 0; i < m; ++i) ring_frame(out, t0 + i)[c] = ring_frame(raw, t0 + i)[c];
                        continue;
                    }
                    for (uint32_t i = 0; i < m; ++i) x[i] = ring_frame(raw, t0 + i)[c];
                    if (s->needs_init) init_steady(s, x[0]);
                    run_channel_block(s, x, y, m);
                    for (uint32_t i = 0; i < m; ++i) ring_frame(out, t0 + i)[c] = static_cast<sample_t>(y[i]);
                }
            }
        }
        idx = stop;
        ring_publish(out, stop);
    }
    f->fed_frames.fetch_add(n, std::memory_order_relaxed);
}

void filter_feed(InputFilter* f, const Ring* raw, const BlockRing* rb, uint64_t rec_from, uint64_t rec_to) {
    take_pending(f);
    Ring* out = &f->out->ring;
    for (uint64_t seq = rec_from; seq < rec_to; ++seq) {
        BlockRecord r = rb->recs[seq & rb->mask];
        // A break of the raw input starts the filter again; the filter's own breaks added below are only marks for
        // the readers of the filtered ring, and the filter runs on through them.
        const bool raw_break = (r.flags & kBreakFlags) != 0;
        if (r.frames > 0) {
            // The filtered ring follows the raw ring index for index; if it ever lags, catch up with zeros and a
            // break, so that the indices agree again.
            const uint64_t wc = ring_write_count(out);
            if (wc != r.first_index) {
                f->resyncs.fetch_add(1, std::memory_order_relaxed);
                if (wc < r.first_index) {
                    BlockRecord g = {wc, 0, 0, static_cast<uint32_t>(r.first_index - wc), BLK_GAP};
                    blocks_append(&f->out->blocks, &g);
                    write_range(f, raw, wc, r.first_index - wc, true);
                } else {
                    continue;  // frames the filtered ring has already: cannot happen with one writer
                }
                for (uint32_t c = 0; c < f->channels; ++c) f->ch[c].needs_init = true;
            }
            if (f->change_pending) {
                r.flags |= BLK_FILTER_BREAK;
                f->change_pending = false;
                f->settle_at = f->change_settle > 0 ? r.first_index + f->change_settle : UINT64_MAX;
                f->settled_index.store(f->change_settle > 0 ? UINT64_MAX : r.first_index, std::memory_order_relaxed);
                f->start_index.store(r.first_index, std::memory_order_relaxed);
                f->applied_generation.store(f->change_generation, std::memory_order_release);
                event_write(f->events, f->stream_id, EV_FILTER_CHANGE, r.first_index, r.qpc_100ns, 0,
                            f->change_generation, f->change_settle, "filter");
            } else if (f->settle_at != UINT64_MAX && r.first_index >= f->settle_at) {
                r.flags |= BLK_FILTER_BREAK;
                f->settle_at = UINT64_MAX;
                f->settled_index.store(r.first_index, std::memory_order_release);
            }
            if (raw_break)
                for (uint32_t c = 0; c < f->channels; ++c) f->ch[c].needs_init = true;
        }
        blocks_append(&f->out->blocks, &r);  // published before its frames, as ingest does
        if (r.frames == 0) continue;
        const bool zeros = (r.flags & (BLK_GAP | BLK_SILENT)) != 0;
        write_range(f, raw, r.first_index, r.frames, zeros);
        if (zeros)
            for (uint32_t c = 0; c < f->channels; ++c) f->ch[c].needs_init = true;
    }
}
