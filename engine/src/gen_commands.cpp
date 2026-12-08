#include "gen_commands.h"

#include <cstring>

static const double kPiD = 3.14159265358979323846;

void gen_commands_init(GenCommandQueue* q, uint32_t ramp_frames) {
    std::memset(q->items, 0, sizeof(q->items));
    q->head.store(0, std::memory_order_relaxed);
    q->tail.store(0, std::memory_order_relaxed);
    q->ramp_frames = ramp_frames;
    for (uint32_t t = 0; t < kMaxTones; ++t) {
        q->source[t] = -1;
        q->freq[t] = 0.0;
        q->amplitude[t] = 0.0;
        q->mask[t] = 0;
    }
    q->applied_index.store(0, std::memory_order_relaxed);
}

bool gen_commands_post(GenCommandQueue* q, const GenCommand* c) {
    uint64_t h = q->head.load(std::memory_order_relaxed);
    if (h - q->tail.load(std::memory_order_acquire) >= kGenQueue) return false;
    q->items[h & (kGenQueue - 1)] = *c;
    q->head.store(h + 1, std::memory_order_release);
    return true;
}

// Remove tone sources whose ramp-out has ended before `index`, moving the last source into the freed place.
static void collect(GenCommandQueue* q, Generator* g, uint64_t index) {
    for (uint32_t si = 0; si < g->n_sources;) {
        const Source* s = &g->src[si];
        bool ended = s->kind == SRC_TONE && s->stop_index != UINT64_MAX && index >= s->stop_index + s->ramp_frames;
        bool playing = false;
        for (uint32_t t = 0; t < kMaxTones; ++t) playing = playing || q->source[t] == static_cast<int>(si);
        if (!ended || playing) {
            ++si;
            continue;
        }
        uint32_t last = g->n_sources - 1;
        if (si != last) {
            g->src[si] = g->src[last];
            for (uint32_t t = 0; t < kMaxTones; ++t)
                if (q->source[t] == static_cast<int>(last)) q->source[t] = static_cast<int>(si);
        }
        --g->n_sources;
    }
}

static void tone_set(GenCommandQueue* q, Generator* g, const GenCommand* c, uint64_t index) {
    const uint32_t t = c->tone;
    const int s = q->source[t];
    if (s < 0) {  // start with a ramp-in
        int n = gen_add_tone(g, c->channel_mask, c->freq_hz, c->amplitude, 0.0, index, UINT64_MAX, q->ramp_frames);
        if (n < 0) return;
        q->source[t] = n;
    } else {
        if (c->freq_hz != q->freq[t]) gen_retune(g, s, c->freq_hz, 0.0, index);  // phase-continuous
        if (c->amplitude != q->amplitude[t] || c->channel_mask != q->mask[t]) {
            // Cross-fade: the old tone ramps out from `index` while a new one, at the same frequency and phase, ramps
            // in; the two raised-cosine ramps add to one, so the amplitude moves smoothly from old to new.
            uint64_t phase = gen_tone_phase(g, s, index);
            double rad = static_cast<double>(phase) * (2.0 * kPiD / kTwoTo64);
            int n = gen_add_tone(g, c->channel_mask, c->freq_hz, c->amplitude, rad, index, UINT64_MAX,
                                 q->ramp_frames);
            if (n < 0) return;  // no free source: keep the old tone unchanged
            g->src[s].stop_index = index;
            q->source[t] = n;
        }
    }
    q->freq[t] = c->freq_hz;
    q->amplitude[t] = c->amplitude;
    q->mask[t] = c->channel_mask;
}

static void tone_off(GenCommandQueue* q, Generator* g, uint32_t t, uint64_t index) {
    const int s = q->source[t];
    if (s < 0) return;
    g->src[s].stop_index = index;  // ramp-out
    q->source[t] = -1;
}

void gen_commands_apply(GenCommandQueue* q, Generator* g, uint64_t index) {
    uint64_t tail = q->tail.load(std::memory_order_relaxed);
    const uint64_t head = q->head.load(std::memory_order_acquire);
    if (tail == head) {
        collect(q, g, index);
        return;
    }
    // The latest command per tone wins, so that several changes queued within one block become one change.
    GenCommand latest[kMaxTones];
    bool have[kMaxTones] = {};
    for (; tail != head; ++tail) {
        const GenCommand* c = &q->items[tail & (kGenQueue - 1)];
        if (c->tone < kMaxTones) {
            latest[c->tone] = *c;
            have[c->tone] = true;
        }
    }
    q->tail.store(tail, std::memory_order_release);
    collect(q, g, index);
    for (uint32_t t = 0; t < kMaxTones; ++t) {
        if (!have[t]) continue;
        if (latest[t].kind == GC_TONE_SET) tone_set(q, g, &latest[t], index);
        if (latest[t].kind == GC_TONE_OFF) tone_off(q, g, t, index);
    }
    q->applied_index.store(index, std::memory_order_release);
}
