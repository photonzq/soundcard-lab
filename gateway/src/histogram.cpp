// The histogram of the samples (histogram.h; interfaces.md, Section 29; framework plan, Section 42).
#include "histogram.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>

#include "gw.h"
#include "modules.h"
#include "reply.h"
#include "server.h"
#include "stream_reader.h"

static const double kNaN = std::numeric_limits<double>::quiet_NaN();

// ---- the accumulator ----------------------------------------------------------------------------------------------------

void hist_moments_add(HistMoments* m, double x) {
    // Pébay's one-pass update of the central moment sums, M4 and M3 from the old M2 and M3 (SAND2008-6212, Eq. 3.1
    // with one sample on one side)
    const double n1 = m->n;
    m->n += 1.0;
    const double delta = x - m->mean, dn = delta / m->n, dn2 = dn * dn, t1 = delta * dn * n1;
    m->mean += dn;
    m->m4 += t1 * dn2 * (m->n * m->n - 3.0 * m->n + 3.0) + 6.0 * dn2 * m->m2 - 4.0 * dn * m->m3;
    m->m3 += t1 * dn * (m->n - 2.0) - 3.0 * dn * m->m2;
    m->m2 += t1;
    if (x < m->min) m->min = x;
    if (x > m->max) m->max = x;
}

void hist_moments_merge(HistMoments* a, const HistMoments& b) {
    if (b.n == 0) return;
    if (a->n == 0) {
        *a = b;
        return;
    }
    // the plan's Eqs. (138) and (139), every term from the two parts' values before the merge
    const double na = a->n, nb = b.n, n = na + nb, d = b.mean - a->mean, d2 = d * d;
    const double m2 = a->m2 + b.m2 + d2 * na * nb / n;
    const double m3 = a->m3 + b.m3 + d2 * d * na * nb * (na - nb) / (n * n) + 3.0 * d * (na * b.m2 - nb * a->m2) / n;
    const double m4 = a->m4 + b.m4 + d2 * d2 * na * nb * (na * na - na * nb + nb * nb) / (n * n * n) +
                      6.0 * d2 * (na * na * b.m2 + nb * nb * a->m2) / (n * n) + 4.0 * d * (na * b.m3 - nb * a->m3) / n;
    a->mean += d * nb / n;
    a->m2 = m2;
    a->m3 = m3;
    a->m4 = m4;
    a->n = n;
    a->min = std::min(a->min, b.min);
    a->max = std::max(a->max, b.max);
}

void hist_block_init(HistBlock* b, uint32_t channels, uint32_t bins) {
    b->channels = channels;
    b->bins = bins;
    b->counts.assign(static_cast<size_t>(channels) * bins, 0.0);
    b->below.assign(channels, 0.0);
    b->above.assign(channels, 0.0);
    b->full_scale.assign(channels, 0.0);
    b->mom.assign(channels, HistMoments());
    b->frames = 0;
}

void hist_block_clear(HistBlock* b) { hist_block_init(b, b->channels, b->bins); }

void hist_block_merge(HistBlock* a, const HistBlock& b) {
    for (size_t i = 0; i < a->counts.size() && i < b.counts.size(); ++i) a->counts[i] += b.counts[i];
    for (uint32_t c = 0; c < a->channels && c < b.channels; ++c) {
        a->below[c] += b.below[c];
        a->above[c] += b.above[c];
        a->full_scale[c] += b.full_scale[c];
        hist_moments_merge(&a->mom[c], b.mom[c]);
    }
    a->frames += b.frames;
}

uint32_t hist_bin(double x, double lo, double hi, uint32_t bins, int* where) {
    if (x < lo) {
        *where = -1;
        return 0;
    }
    if (x > hi) {
        *where = 1;
        return bins - 1;
    }
    *where = 0;
    const double k = std::floor((x - lo) * static_cast<double>(bins) / (hi - lo));
    return k >= static_cast<double>(bins) ? bins - 1 : static_cast<uint32_t>(k);  // x = hi: the last bin
}

// Any number of bins and any time (plan Section 57). Over a time of T seconds the histogram keeps blocks of
// max(0.1 s, T / 100), so that the time is followed to 1 % with at most 100 blocks; the blocks' counts must fit in
// kHistMemory bytes.
constexpr double kHistMemory = 512.0 * 1024 * 1024;
static double hist_block_seconds(double window_s) { return std::max(0.1, window_s / 100.0); }
static size_t hist_ring_blocks(double window_s) {
    return window_s > 0 ? static_cast<size_t>(std::ceil(window_s / hist_block_seconds(window_s) - 1e-9)) : 0;
}
static bool hist_fits(uint32_t channels, uint32_t bins, double window_s) {
    return (static_cast<double>(hist_ring_blocks(window_s)) + 2.0) * channels * (bins + 4.0) * 8.0 <= kHistMemory;
}

bool hist_init(HistAccum* h, uint32_t channels, uint32_t bins, double lo, double hi, double window_s, double rate) {
    if (channels == 0 || !(rate > 0) || bins < 1 || !(lo >= -1.0) || !(hi <= 1.0) || !(lo < hi) ||
        !(window_s >= 0.0 && window_s <= 1e12) || !hist_fits(channels, bins, window_s))
        return false;
    h->channels = channels;
    h->bins = bins;
    h->lo = lo;
    h->hi = hi;
    h->window_s = window_s;
    h->rate = rate;
    h->block_frames = std::max<uint64_t>(1, static_cast<uint64_t>(std::llround(hist_block_seconds(window_s) * rate)));
    hist_block_init(&h->total, channels, bins);
    hist_block_init(&h->current, channels, bins);
    const size_t cap = hist_ring_blocks(window_s);
    h->ring.assign(cap, HistBlock());
    for (HistBlock& b : h->ring) hist_block_init(&b, channels, bins);
    h->ring_next = h->ring_count = 0;
    h->missed = 0;
    return true;
}

void hist_clear(HistAccum* h) { hist_init(h, h->channels, h->bins, h->lo, h->hi, h->window_s, h->rate); }

static void finish_block(HistAccum* h) {
    if (h->window_s > 0) {
        HistBlock& slot = h->ring[h->ring_next];
        std::swap(slot, h->current);  // the oldest block, if the ring is full, is dropped here
        h->ring_next = (h->ring_next + 1) % h->ring.size();
        if (h->ring_count < h->ring.size()) ++h->ring_count;
    } else {
        hist_block_merge(&h->total, h->current);
    }
    hist_block_clear(&h->current);
}

void hist_add(HistAccum* h, const sample_t* frames, uint64_t n, uint32_t stride) {
    const uint32_t C = std::min(h->channels, stride);
    for (uint64_t i = 0; i < n; ++i) {
        const sample_t* f = frames + i * stride;
        HistBlock& b = h->current;
        for (uint32_t c = 0; c < C; ++c) {
            const double x = static_cast<double>(f[c]);
            if (x != x) continue;  // not a number: counted nowhere
            int where = 0;
            const uint32_t k = hist_bin(x, h->lo, h->hi, h->bins, &where);
            if (where < 0)
                b.below[c] += 1.0;
            else if (where > 0)
                b.above[c] += 1.0;
            else
                b.counts[static_cast<size_t>(c) * h->bins + k] += 1.0;
            if (std::fabs(x) >= 1.0) b.full_scale[c] += 1.0;
            hist_moments_add(&b.mom[c], x);
        }
        if (++b.frames >= h->block_frames) finish_block(h);
    }
}

void hist_snapshot(const HistAccum* h, HistBlock* out) {
    hist_block_init(out, h->channels, h->bins);
    if (h->window_s > 0) {
        for (size_t i = 0; i < h->ring_count; ++i) hist_block_merge(out, h->ring[i]);
    } else {
        hist_block_merge(out, h->total);
    }
    hist_block_merge(out, h->current);
}

HistStats hist_stats(const HistBlock& b, uint32_t ch) {
    HistStats s{};
    const HistMoments& m = b.mom[ch];
    s.n = m.n;
    s.below = b.below[ch];
    s.above = b.above[ch];
    s.full_scale = b.full_scale[ch];
    if (m.n == 0) {
        s.mean = s.sd = s.rms = s.min = s.max = s.skew = s.exkurt = kNaN;
        return s;
    }
    s.mean = m.mean;
    s.sd = std::sqrt(m.m2 / m.n);
    s.rms = std::sqrt(m.mean * m.mean + m.m2 / m.n);
    s.min = m.min;
    s.max = m.max;
    if (m.m2 > 0) {  // plan, Eq. (137)
        s.skew = std::sqrt(m.n) * m.m3 / std::pow(m.m2, 1.5);
        s.exkurt = m.n * m.m4 / (m.m2 * m.m2) - 3.0;
    } else {
        s.skew = s.exkurt = kNaN;
    }
    return s;
}

std::string hist_message(const HistAccum* h, const HistBlock& snap, double seq, bool held) {
    const double dx = (h->hi - h->lo) / static_cast<double>(h->bins);
    std::string out = bin_header(8, h->channels, h->bins, held ? 1u : 0u, h->lo, dx);
    bin_append_f64(&out, seq);
    bin_append_f64(&out, static_cast<double>(snap.frames) / h->rate);
    bin_append_f64(&out, h->rate);
    bin_append_f64(&out, h->window_s);
    bin_append_f64(&out, h->missed);
    bin_append_f64(&out, 0.0);
    for (uint32_t c = 0; c < h->channels; ++c) {
        const HistStats s = hist_stats(snap, c);
        for (double v : {s.n, s.mean, s.sd, s.rms, s.min, s.max, s.skew, s.exkurt, s.below, s.above, s.full_scale, 0.0})
            bin_append_f64(&out, v);
    }
    out.append(reinterpret_cast<const char*>(snap.counts.data()), snap.counts.size() * sizeof(double));
    return out;
}

// ---- the module ---------------------------------------------------------------------------------------------------------

namespace {

struct Settings {
    uint32_t bins = 256;
    double lo = -1.0, hi = 1.0, window_s = 0.0;
    bool hold = false;
    double seq = 0.0;
};

Settings g_set;
GwReply g_message;  // the reply to the last setting refused (reply.h)
HistAccum g_acc;
bool g_acc_ready = false;  // g_acc set for the stream attached
StreamReader g_reader;
bool g_reader_on = false;
double g_next_send = 0.0;
uint64_t g_sent_frames = UINT64_MAX;  // frames counted when the last message went, to send only when something came

void stop_reader() {
    if (g_reader_on) reader_free(&g_reader);
    g_reader_on = false;
}

// The accumulator for the stream attached and the settings in force, counted from now; false without a stream.
bool start_counting() {
    if (G->stream == nullptr) return false;
    g_acc_ready = hist_init(&g_acc, G->stream->channels, g_set.bins, g_set.lo, g_set.hi, g_set.window_s,
                            static_cast<double>(G->stream->rate));
    g_sent_frames = UINT64_MAX;
    return g_acc_ready;
}

void send_now() {
    HistBlock snap;
    hist_snapshot(&g_acc, &snap);
    gw_send_frame(V_HISTOGRAM, hist_message(&g_acc, snap, g_set.seq, g_set.hold));
    g_sent_frames = snap.frames + static_cast<uint64_t>(g_acc.missed);
}

}  // namespace

bool histogram_handle(const char* kind, const Msg* m) {
    // {type: "histogram", bins, lo, hi, window_s, hold, seq} sets it, {type: "histogram", action: "clear"} starts it
    // again (interfaces.md, Section 29).
    if (std::strcmp(kind, "histogram") != 0) return false;
    G->state_dirty = true;
    if (mstr_is(m, "action", "clear")) {
        if (g_acc_ready) hist_clear(&g_acc);
        g_sent_frames = UINT64_MAX;
        g_message = "";
        return true;
    }
    Settings s = g_set;
    if (mhas(m, "bins")) s.bins = static_cast<uint32_t>(std::max(0.0, mnum(m, "bins", s.bins)));
    if (mhas(m, "lo")) s.lo = mnum(m, "lo", s.lo);
    if (mhas(m, "hi")) s.hi = mnum(m, "hi", s.hi);
    if (mhas(m, "window_s")) s.window_s = mnum(m, "window_s", s.window_s);
    if (mhas(m, "hold")) s.hold = mbool(m, "hold", s.hold);
    if (mhas(m, "seq")) s.seq = mnum(m, "seq", s.seq);
    if (s.bins < 1) {
        g_message = "bins refused: at least 1";
        return true;
    }
    if (!(s.lo >= -1.0 && s.hi <= 1.0 && s.lo < s.hi)) {
        g_message = "range refused: from -1 to 1 FS, its low end below its high end";
        return true;
    }
    if (!(s.window_s >= 0.0 && s.window_s <= 1e12)) {
        g_message = "time refused: until cleared (0) or the last seconds (above 0)";
        return true;
    }
    if (G->stream != nullptr && !hist_fits(G->stream->channels, s.bins, s.window_s)) {
        g_message = "refused: these bins over this time need more than 512 MB; fewer bins or a shorter time";
        return true;
    }
    const bool restart = s.bins != g_set.bins || s.lo != g_set.lo || s.hi != g_set.hi || s.window_s != g_set.window_s;
    g_set = s;
    g_message = "";
    if (restart && g_acc_ready) start_counting();
    if (g_acc_ready) send_now();  // the held flag or the new settings at once
    return true;
}

void histogram_tick(double t) {
    if (G->stream == nullptr || !view_wanted(V_HISTOGRAM)) {
        stop_reader();  // nobody looks: nothing is counted, and the next look starts afresh
        g_acc_ready = false;
        return;
    }
    if (!g_reader_on) {
        g_reader_on = reader_init(&g_reader, &G->stream->v, G->stream->rate);
        if (!g_reader_on) return;
        if (!start_counting()) return;
    }
    for (int i = 0; i < 4; ++i) {  // catch up if more than a second is waiting
        ReadResult r = reader_poll(&g_reader);
        g_acc.missed += static_cast<double>(r.missed);
        if (!g_set.hold) {
            // the frames of the pieces only: a gap's frames are zeros the ring filled in, not samples
            for (uint32_t p = 0; p < r.n_pieces; ++p) {
                const DataPiece& pc = r.pieces[p];
                hist_add(&g_acc, g_reader.buf + (pc.first_index - r.first_index) * G->stream->channels, pc.frames,
                         G->stream->channels);
            }
        }
        if (r.frames < g_reader.buf_frames) break;
    }
    if (t < g_next_send) return;
    g_next_send = t + 0.25;  // four a second at most
    // until cleared, only when something was counted (or missed) since the last message; over the last seconds every
    // time, since the window moves on even when held
    const uint64_t counted = g_acc.current.frames + g_acc.total.frames + static_cast<uint64_t>(g_acc.missed);
    if (g_acc.window_s == 0.0 && counted == g_sent_frames) return;
    send_now();
}

void histogram_stream_attached() {
    stop_reader();  // the next pass starts on the new stream, with its channels and rate
    g_acc_ready = false;
}

void histogram_stream_closed() {
    stop_reader();
    g_acc_ready = false;
}

void histogram_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* h = yyjson_mut_obj(d);
    jset_int(d, h, "bins", static_cast<int64_t>(g_set.bins));
    jset_num(d, h, "lo", g_set.lo);
    jset_num(d, h, "hi", g_set.hi);
    jset_num(d, h, "window_s", g_set.window_s);
    jset_bool(d, h, "hold", g_set.hold);
    jset_num(d, h, "seq", g_set.seq);
    jset_reply(d, h, "message", g_message, "histogram.message");
    jset_val(d, m, "histogram", h);
}
